# Xác minh chữ ký nguồn Git theo phạm vi tính năng hỗ trợ

Xác minh chữ ký nguồn Git giúp Argo CD kiểm tra rằng một commit hoặc đối tượng tag được ký bằng khóa mà hệ thống chấp nhận. Đây là một lớp kiểm soát nguồn trước khi triển khai, bổ sung cho quyền truy cập Git, review pull request và giới hạn của AppProject.

Để sử dụng đúng, cần xác định ba điều: phiên bản Argo CD hỗ trợ cách khai báo nào, đối tượng Git nào thực sự được xác minh và repository nào nằm trong phạm vi policy. Một dòng “Verified” trên dịch vụ Git hoặc một khóa đã được import chưa đủ để chứng minh Argo CD đang cưỡng chế chính sách mong muốn.

Bài học dùng Argo CD `v3.5.8` làm mốc đối chiếu cho cơ chế `sourceIntegrity` và nêu riêng cách khai báo legacy. Với release khác, cần kiểm tra schema, tài liệu và kết quả thử nghiệm tương ứng trước khi áp dụng.

## 1. Xác minh chữ ký giải quyết điều gì?

Một nguồn có thể được mô tả bằng:

~~~text
repository URL
+ revision được chọn
+ đối tượng Git đã resolve
+ chữ ký
+ khóa công khai được tin cậy
+ policy áp dụng
~~~

Phép xác minh liên kết dữ liệu được ký với một khóa. Việc tổ chức tin khóa đó đại diện cho ai và được phép phê duyệt phạm vi nào là một quyết định quản trị riêng.

Ví dụ:

~~~text
Commit C có chữ ký hợp lệ của khóa K.
K đã được import vào Argo CD.
Policy cho repository R cho phép K.
Application dùng đúng R và revision C.
~~~

Đây mới là chuỗi điều kiện gần với mục tiêu triển khai từ nguồn được chấp nhận.

Chữ ký không tự chứng minh:

- Manifest không có lỗi hoặc không có hành vi nguy hiểm.
- Người ký đã review toàn bộ thay đổi theo quy trình tổ chức.
- Image container có chữ ký hoặc không có lỗ hổng.
- Secret trong manifest được lưu an toàn.
- Cluster đích và Application destination đúng.
- Runtime sau triển khai sẽ đạt SLO.

Vì vậy xác minh nguồn cần đi cùng review, kiểm tra manifest, quyền triển khai và quan sát runtime.

## 2. Phân biệt các loại khóa và chữ ký

| Thành phần | Công việc | Không nên nhầm với |
|---|---|---|
| SSH key truy cập Git | Xác thực kết nối clone/fetch/push | Chữ ký OpenPGP của commit |
| TLS/known hosts | Xác thực endpoint trên đường kết nối | Người phê duyệt nội dung commit |
| OpenPGP signing key | Ký commit hoặc annotated tag | Credential đọc repository |
| Public key trong Argo CD | Vật liệu xác minh | Private key dùng để tạo chữ ký |
| Signed-off-by trailer | Ghi nhận sign-off theo quy trình | Chữ ký mật mã |
| Chữ ký image/chart | Kiểm tra artifact tương ứng | Chữ ký nguồn Git |

Git có thể dùng nhiều định dạng chữ ký. [Tài liệu Git về gpg.format](https://git-scm.com/docs/git-config#Documentation/git-config.txt-gpgformat) phân biệt OpenPGP, SSH và các kiểu liên quan. Khả năng của Git client không đồng nghĩa Argo CD hỗ trợ mọi kiểu đó trong cùng một policy.

Một repository truy cập bằng SSH vẫn có thể chứa commit ký OpenPGP. Đường truy cập repository và định dạng chữ ký là hai lựa chọn độc lập.

## 3. Giới hạn theo phiên bản Argo CD

### 3.1. Cơ chế legacy signatureKeys

Các phiên bản trước dùng danh sách khóa ở AppProject:

~~~yaml
spec:
  signatureKeys:
    - keyID: "<LONG_GPG_KEY_ID>"
~~~

Danh sách không rỗng biểu diễn yêu cầu chữ ký theo cơ chế legacy của project. Đây không phải nơi đặt một SSH public key hoặc một chuỗi fingerprint tùy ý chưa được kiểm tra với release.

[Tài liệu tại tag v3.4.5](https://github.com/argoproj/argo-cd/blob/v3.4.5/docs/user-guide/gpg-verification.md) mô tả mô hình này cùng việc kiểm đối tượng commit/tag được chọn. Nó không cung cấp chế độ kiểm toàn bộ lịch sử giống cấu hình mới.

### 3.2. Source Integrity Verification từ dòng 3.5

Ở mốc v3.5.8, có thể khai báo:

~~~yaml
spec:
  sourceIntegrity:
    git:
      policies:
        - repos:
            - url: "<repository-url-or-pattern>"
          gpg:
            mode: head
            keys:
              - "<LONG_GPG_KEY_ID>"
~~~

Đây là fragment. Cần thay placeholder và đặt trong AppProject đầy đủ.

[Tổng quan Source Integrity tại v3.5.8](https://github.com/argoproj/argo-cd/blob/v3.5.8/docs/user-guide/source-integrity.md) mô tả policy nguồn và việc ngăn sync khi điều kiện không đạt. Phương thức được mô tả cho mốc này là Git GnuPG verification.

Không suy từ tên `sourceIntegrity` rằng đã có mọi kiểu xác minh Helm provenance, OCI, Sigstore hoặc SSH signing. Tính năng nào chưa được release đang dùng hỗ trợ cần một cơ chế khác đã được kiểm chứng.

### 3.3. Không trộn hai kiểu khai báo

Khi chuyển sang `sourceIntegrity.git.policies`, loại bỏ cấu hình `signatureKeys` legacy theo kế hoạch migration. Không dùng đồng thời rồi kỳ vọng hai allowlist tự động cộng lại hoặc cái chặt hơn tự thắng.

Trong [mô hình AppProject v3.5.8](https://github.com/argoproj/argo-cd/blob/v3.5.8/pkg/apis/application/v1alpha1/types.go), có logic tương thích với cấu hình cũ và xử lý khi cả hai cùng tồn tại. Một cấu hình rõ ràng, chỉ dùng cơ chế đã chọn, dễ đánh giá hơn việc dựa vào nhánh tương thích.

Việc đường hướng dẫn GPG cũ được đánh dấu deprecated không có nghĩa mọi xác minh GnuPG đã biến mất. Cần phân biệt cách khai báo legacy với phương thức Git/GPG trong cơ chế mới.

## 4. Đối tượng nào thực sự được xác minh?

Một revision có thể là branch, commit SHA, lightweight tag hoặc annotated tag. Chúng không luôn dẫn tới cùng đối tượng xác minh.

Ở chế độ `head` của mốc tham chiếu:

| targetRevision | Đối tượng kiểm tra chính |
|---|---|
| Tên branch, chẳng hạn `main` | Commit mà branch resolve tới |
| `HEAD` hoặc ref tương ứng | Commit được resolve |
| Commit SHA | Commit đó |
| Lightweight tag | Commit mà tag trỏ tới |
| Annotated tag | Chữ ký trên đối tượng tag |

Vì vậy một annotated tag không được ký có thể không đạt dù commit bên dưới có chữ ký. Ngược lại, một tag được ký ở chế độ head không tự chứng minh tất cả commit trong lịch sử đã được ký.

Các lệnh Git phục vụ hai đối tượng khác nhau:

~~~bash
git verify-commit <commit-sha>

git verify-tag <annotated-tag>
~~~

[git verify-commit](https://git-scm.com/docs/git-verify-commit) và [git verify-tag](https://git-scm.com/docs/git-verify-tag) là hai bước chẩn đoán cục bộ hữu ích. Chúng vẫn cần được kết hợp với allowlist và keyring thực của Argo CD.

### 4.1. HEAD của chế độ không luôn là branch HEAD

Tên `head` ở đây chỉ mức độ kiểm tra revision được chọn. Nếu Application pin commit cũ, nó không có nghĩa “kiểm commit mới nhất của main”.

Ghi lại revision resolve thực tế khi kiểm thử. Không dùng một badge của nhánh main để báo cáo cho Application đang theo dõi một tag khác.

### 4.2. Ký commit và ký tag là hai hành động riêng

Ví dụ với khóa OpenPGP đã được cấp cho lab:

~~~bash
git -c gpg.format=openpgp \
  -c user.signingkey="$SIGNING_FINGERPRINT" \
  commit -S -m "Update catalog configuration"

git -c gpg.format=openpgp \
  -c user.signingkey="$SIGNING_FINGERPRINT" \
  tag -s catalog-v1.0.0 -m "Approve catalog release"
~~~

`SIGNING_FINGERPRINT` phải là fingerprint của khóa mà người thực hành được phép sử dụng. Hai lệnh minh họa tạo hai chữ ký trên hai đối tượng khác nhau, không thay thế cho nhau.

## 5. Chọn chế độ none, head hoặc strict

### 5.1. none

`mode: none` là một cấu hình không thực hiện xác minh theo strategy đó. Không dùng nó như chế độ “quan sát nhưng vẫn cưỡng chế” hoặc “không cho sync”.

Nếu mục tiêu là mọi nguồn Git của production phải được kiểm, một policy none hoặc một nguồn không khớp policy đều phải được xem là một ngoại lệ cần đánh giá.

### 5.2. head

Chỉ kiểm revision hiện được chọn theo loại đối tượng đã nêu. Đây là mức tương ứng gần với hành vi legacy.

Ví dụ lịch sử:

~~~text
A signed → B unsigned → C signed
~~~

Nếu Application chọn C, head có thể đạt khi C được ký bằng khóa được chấp nhận. Nó không tự từ chối chỉ vì B là unsigned.

Ký C vẫn gắn với snapshot và quan hệ cha của commit đó, nhưng khác với việc công cụ tự kiểm chữ ký của mọi ancestor. Đừng trình bày hai mức bảo đảm như nhau.

### 5.3. strict

Chế độ strict kiểm revision và lịch sử tổ tiên theo cơ chế của bản hỗ trợ. Với annotated tag, nó kiểm cả tag và phần lịch sử commit tương ứng.

Lịch sử có commit unsigned hoặc signer không còn được chấp nhận có thể làm kiểm tra thất bại. Merge graph có nhiều nhánh tổ tiên cũng cần được xét, không chỉ một chuỗi first-parent mà người review đang nhìn.

Mức strict phù hợp khi tổ chức thật sự muốn quy tắc lịch sử đó và có quy trình chuyển đổi repository cũ.

### 5.4. Seal commit là một quyết định chấp nhận lịch sử

Bản tham chiếu hỗ trợ seal commit để xác lập một ranh giới review lịch sử trong chế độ strict. Đây là một commit có chữ ký và trailer đặc biệt.

Nó không sửa chữ ký của các ancestor và không tự thực hiện review thay người ký. Nếu tổ chức dùng seal, cần ghi rõ ai được phép tạo, phạm vi lịch sử đã kiểm và lý do chấp nhận.

Không thêm trailer chỉ để làm kiểm tra xanh khi chưa hiểu lịch sử đang được bỏ qua. Chỉ `--signoff` cũng không tạo chữ ký mật mã; sign-off và ký commit vẫn là hai việc khác nhau.

## 6. Hai lớp cấu hình khóa: keyring và policy

Một luồng thiết lập cần cả:

~~~text
Public key được Argo CD biết
  + policy của nguồn cho phép signer tương ứng
~~~

Import public key là cấu hình ở cấp hệ thống Argo CD. Danh sách key trong policy xác định signer được chấp nhận cho repository thuộc phạm vi đó.

### 6.1. Chỉ nhập public key

Không cần đưa private signing key của lập trình viên hoặc CI vào repo-server chỉ để xác minh nguồn.

Ví dụ xuất public key ở máy đang quản lý khóa lab:

~~~bash
gpg --armor --export "$SIGNING_FINGERPRINT" > lab-signer.pub.asc

gpg --show-keys --with-fingerprint lab-signer.pub.asc
~~~

Đối chiếu fingerprint với một kênh hoặc record đã được tin cậy trước khi import. Không chỉ tin vào tên/email bên trong public key hoặc một key file được gửi cùng PR đang cần xác minh.

[Tài liệu GnuPG quản lý khóa](https://www.gnupg.org/documentation/manuals/gnupg/OpenPGP-Key-Management.html) mô tả các thao tác public key. Quy trình xác nhận danh tính chủ khóa là trách nhiệm của tổ chức.

### 6.2. Import và xem keyring Argo CD

Trong môi trường lab được phép quản trị keyring:

~~~bash
argocd gpg add --from lab-signer.pub.asc

argocd gpg list

argocd gpg get <long-key-id>
~~~

Tham khảo [argocd gpg add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_gpg_add/) cho CLI đúng release.

Public keys được quản lý qua `argocd-gpg-keys-cm` và keyring của repo-server theo cơ chế đồng bộ. Không sửa keyring trong Pod như một nguồn cấu hình lâu dài; Pod có thể được tạo lại.

### 6.3. Fingerprint và key ID không nên được dùng lẫn

Fingerprint đầy đủ dùng để đối chiếu danh tính khóa. Field key ID của Argo CD cần đúng định dạng và signer ID mà phiên bản dùng để kiểm tra.

Lấy long key ID từ thông tin khóa và kết quả chữ ký thực, đặc biệt khi dùng signing subkey. Không mặc định một ID tám ký tự, fingerprint hoặc primary-key ID bất kỳ sẽ tương đương với signer ID mà policy yêu cầu.

Trong ví dụ YAML, `<LONG_GPG_KEY_ID>` là placeholder phải thay bằng ID thực đã được kiểm chứng. Không dùng nguyên chuỗi đó để triển khai.

## 7. Khai báo AppProject cho một repository lab

Ví dụ dành cho cơ chế sourceIntegrity của mốc v3.5.8:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: signed-source-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/lab/signed-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: signed-source-lab
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  sourceIntegrity:
    git:
      policies:
        - repos:
            - url: https://git.example.com/lab/signed-config.git
          gpg:
            mode: head
            keys:
              - "<LONG_GPG_KEY_ID>"
~~~

Namespace đích, repository và khóa cần được chuẩn bị riêng. Ví dụ chỉ cho phép ConfigMap để giữ phạm vi lab hẹp.

Hai loại danh sách có mục tiêu khác nhau:

- `sourceRepos` quy định nguồn được phép sử dụng theo AppProject.
- `sourceIntegrity.git.policies[].repos` chọn nguồn chịu policy xác minh cụ thể.

Một repository được phép trong sourceRepos nhưng không khớp integrity policy có thể vẫn không được kiểm chữ ký theo cơ chế này. Việc có một integrity policy trong project không tự tạo coverage cho mọi nguồn.

### 7.1. URL pattern phải khớp nguồn thực

Xét các dạng repository URL mà hệ thống đang dùng, chẳng hạn HTTPS hoặc SSH. Đừng coi chúng tự động khớp mọi glob bạn đã viết.

Khi cần tránh bỏ sót, có thể thiết kế một policy bắt mọi nguồn Git bằng `url: "*"` trong một project có phạm vi sourceRepos hẹp. Nếu có nhiều nhóm signer, chia policy với phạm vi không chồng lấn rõ ràng.

Không suy rằng một pattern phủ rộng là biện pháp giới hạn quyền đọc Git. Đây vẫn là lựa chọn policy, không phải repository credential hoặc quyền provider.

### 7.2. Pattern phủ định không phải lệnh cấm repository

Một pattern bắt đầu bằng `!` loại repository khỏi tập chọn của policy. Nó không tự cấm nguồn theo sourceRepos.

Nếu kết quả là repository không match policy nào, kiểm chữ ký có thể không xảy ra. Vì vậy không dùng một exclusion để diễn đạt “nguồn này phải bị từ chối” nếu chưa có lớp chặn thực sự.

### 7.3. Không trông đợi first-match khi policy chồng lấn

Ở [bộ chọn policy v3.5.8](https://github.com/argoproj/argo-cd/blob/v3.5.8/util/sourceintegrity/source_integrity.go), không có policy phù hợp đồng nghĩa không có kiểm tra cho nguồn đó; nhiều policy cùng khớp tạo lỗi.

Không xếp một wildcard rộng và một policy riêng bên dưới rồi kỳ vọng policy riêng tự thắng. Thiết kế phạm vi không chồng lấn hoặc dùng các điều kiện include/exclude đã được kiểm chứng.

## 8. Kiểm tra cơ chế có thực sự được bật

Schema nhận field và public key đã import chưa đủ nếu runtime feature bị tắt hoặc thành phần chưa được nâng đúng.

Inventory cần gồm:

~~~text
Argo CD server/controller/repo-server version:
AppProject CRD schema:
policy live:
Application project/source:
keyring đã đồng bộ:
cấu hình ARGOCD_GPG_ENABLED nếu có:
kết quả negative test:
~~~

Mốc tham chiếu có cấu hình runtime liên quan `ARGOCD_GPG_ENABLED`. Không để một override vô hiệu hóa chức năng rồi báo rằng integrity được cưỡng chế chỉ vì AppProject chứa policy.

Không hướng dẫn sửa một flag toàn hệ thống để “chữa lỗi chữ ký” mà chưa hiểu tác động tới các project khác. Chẩn đoán phải xác định đối tượng, key và policy trước.

### 8.1. Kiểm tra schema

~~~bash
kubectl explain appproject.spec.sourceIntegrity --recursive

kubectl -n argocd get appproject signed-source-lab -o yaml
~~~

Nếu schema chưa có field, đối chiếu controller và CRD theo release đã chọn. Không dùng tắt validation để ép một field mới vào một hệ thống cũ rồi coi nó đã có tác dụng.

Các môi trường GitOps quản lý AppProject hoặc ConfigMap keyring cần sửa tại nguồn canonical. Sửa live có thể bị khôi phục sau đó.

### 8.2. Kiểm tra trạng thái Application sau refresh mới

~~~bash
argocd app get signed-source-lab \
  --app-namespace argocd \
  --hard-refresh
~~~

[Tham chiếu app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/) phân biệt refresh và hard refresh. Trong lab, giữ automated sync tắt để việc yêu cầu so sánh không tự trở thành triển khai ngoài dự kiến.

Xem condition:

~~~bash
kubectl -n argocd get application signed-source-lab \
  -o jsonpath='{range .status.conditions[*]}{.type}{": "}{.message}{"\n"}{end}'
~~~

Khi chữ ký không đạt, cần quan sát lỗi so sánh hoặc generate và việc sync bị chặn cho revision đó. Không chỉ đọc trạng thái runtime Healthy của workload từ lần triển khai trước.

## 9. Bài thực hành với commit signed và unsigned

Dùng repository mới và một project lab riêng. Không thay policy production để tạo lỗi thử.

Chuẩn bị Git, GnuPG, khóa OpenPGP lab đã được cấp, public key và một Argo CD hỗ trợ cấu hình của bài. Không xuất private key vào repository hoặc CI artifact.

### 9.1. Cấu hình ký chỉ trong repository lab

Trong repository lab:

~~~bash
git config user.name "GitOps Signing Lab"
git config user.email "gitops-signing-lab@example.invalid"
git config gpg.format openpgp
git config user.signingkey "$SIGNING_FINGERPRINT"
git config commit.gpgsign true
~~~

Biến fingerprint phải có giá trị thật của khóa lab được phép dùng. Cấu hình local tránh thay quy tắc ký của mọi repository trên máy.

Tạo `configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: signed-source-demo
  namespace: signed-source-lab
data:
  RELEASE: "A"
~~~

Tạo commit A:

~~~bash
git add configmap.yaml
git commit -S -m "Add signed lab release A"
git verify-commit HEAD
git rev-parse HEAD
~~~

Đưa commit lên repository lab theo quy trình của bạn. Full SHA là mốc bằng chứng; không cần in private key hoặc passphrase.

### 9.2. Application theo dõi nguồn lab

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: signed-source-lab
  namespace: argocd
spec:
  project: signed-source-lab
  source:
    repoURL: https://git.example.com/lab/signed-config.git
    targetRevision: main
    path: .
  destination:
    server: https://kubernetes.default.svc
    namespace: signed-source-lab
~~~

Thay URL và nhánh thực. Chưa khai báo automated sync; chỉ manual sync commit A sau khi policy head và keyring đã được xác nhận.

### 9.3. Tạo commit B không ký

Đổi `RELEASE` thành `B` rồi:

~~~bash
git add configmap.yaml
git -c commit.gpgsign=false commit -m "Unsigned lab release B"
git rev-parse HEAD
~~~

Sau khi nguồn lab được cập nhật, yêu cầu refresh mới và thử kiểm tra theo quyền lab.

Kết quả mong muốn:

~~~text
Revision B bị từ chối bởi policy head yêu cầu signer hợp lệ.
Runtime từ A có thể vẫn hoạt động.
Không có triển khai B qua đường kiểm tra đó.
~~~

Nếu B vẫn được triển khai, dừng mở rộng cấu hình và kiểm tra coverage, project, feature flag, revision thực cùng đường thao tác. Không giải thích kết quả bằng việc “GPG đôi khi chỉ cảnh báo”.

### 9.4. Tạo commit C được ký trên B

Đổi `RELEASE` thành `C`, commit có chữ ký:

~~~bash
git add configmap.yaml
git commit -S -m "Signed lab release C"
git verify-commit HEAD
git rev-parse HEAD
~~~

Ở head, C có thể được chấp nhận dù B không ký. Chuyển policy lab sang strict qua nguồn quản lý rồi kiểm tra lại: lịch sử có B cần bị phát hiện theo yêu cầu strict, trừ khi đã chủ động áp dụng một cơ chế seal phù hợp.

Thử nghiệm này chứng minh khác biệt phạm vi xác minh, không phải chứng minh một chế độ luôn tốt hơn chế độ kia cho mọi tổ chức.

## 10. Kiểm thử tag và signer khác

Một bộ kiểm thử đầy đủ cần thêm các trường hợp:

| Trường hợp | Kỳ vọng ở head của mốc tham chiếu |
|---|---|
| Commit ký bằng khóa được phép | Đạt nếu keyring và điều kiện khác đúng |
| Commit unsigned | Không đạt |
| Commit ký bằng khóa chưa biết | Không đạt |
| Commit ký bằng khóa biết nhưng không được policy cho phép | Không đạt |
| Annotated tag unsigned trên commit signed | Không đạt ở đối tượng tag |
| Annotated tag signed phù hợp trên commit unsigned | Có thể đạt kiểm tag head; chưa đạt bảo đảm lịch sử |
| Lightweight tag trỏ commit unsigned | Không đạt kiểm commit |
| Repository ngoài coverage policy | Không được coi là đã xác minh |

Để kiểm annotated tag:

~~~bash
git -c gpg.format=openpgp \
  -c user.signingkey="$SIGNING_FINGERPRINT" \
  tag -s signed-lab-tag -m "Signed lab tag"

git verify-tag signed-lab-tag
~~~

Muốn thử tag unsigned, tạo một tag lab riêng theo đúng kiểu cần thử và ghi rõ loại object. Không di chuyển một tag release dùng chung để thực hiện phép thử.

Với key không được phép, dùng khóa lab thứ hai và một cấu hình tách biệt. Không import một khóa không xác nhận được vào keyring production chỉ để thử phản hồi.

## 11. GitHub Verified và quy trình merge không thay Argo CD policy

[GitHub hỗ trợ nhiều định dạng chữ ký](https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification), gồm GPG, SSH và S/MIME. Một badge Verified có thể thuộc một kiểu mà policy Git/GPG đang dùng không hỗ trợ.

Ngoài ra, khóa được GitHub chấp nhận không tự xuất hiện trong keyring hoặc allowlist của Argo CD.

Các điểm cần kiểm tra với PR:

- Commit trên nhánh tác giả có chữ ký gì?
- Merge commit hoặc squash commit cuối cùng do ai tạo và ký?
- Application sẽ deploy commit nào sau merge?
- CI/bot tạo commit bằng loại khóa nào?
- Dịch vụ Git ký bằng khóa của dịch vụ hay khóa riêng của tổ chức?

Một squash hoặc merge có thể tạo object mới. Kết quả kiểm tra trên PR head không tự là kết quả cho commit cuối cùng mà Argo CD đọc.

### 11.1. Sign-off không thay chữ ký

Một trailer:

~~~text
Signed-off-by: GitOps Bot <bot@example.invalid>
~~~

là dữ liệu trong commit message. Nó không tự chứng minh private key đã được dùng để ký object.

Ngay cả khi policy tổ chức cần cả sign-off và chữ ký, đó là hai yêu cầu phải kiểm tra riêng.

### 11.2. Bot cập nhật image cần tham gia cùng chuỗi ký

Nếu Image Updater hoặc bot promotion ghi Git, commit do bot tạo cũng phải phù hợp policy của nguồn.

[Tài liệu write-back của Image Updater](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/#enabling-commit-signature-signing-using-an-ssh-or-gpg-key) mô tả các lựa chọn ký ở phía bot. Phải chọn định dạng phù hợp với verifier của Argo CD; bot có thể ký SSH không có nghĩa Git/GPG policy chấp nhận nó.

Quyền push Git, quyền ký và quyền đổi trust policy nên được quản lý rõ ràng. Không đưa private signing key của bot vào repo-server xác minh chỉ để dễ dùng chung.

## 12. Nhiều source và dependency ngoài repository

Một Application có thể kết hợp:

~~~text
Git chứa values
+ Git chứa manifest bổ sung
+ Helm chart từ registry
+ remote base hoặc plugin dependency
~~~

Không được kết luận toàn bộ đầu vào đã xác minh chỉ vì một Git repository có policy.

Cần lập bảng coverage:

| Đầu vào | Revision/artifact | Cơ chế xác minh | Phạm vi đã chứng minh |
|---|---|---|---|
| Git manifest | Commit hoặc tag | Git/GPG policy | Nguồn khớp policy |
| Git values | Commit hoặc tag | Policy tương ứng | Nguồn values đó |
| Helm repository | Chart/version | Cơ chế phù hợp nếu có | Chưa được Git/GPG bao phủ |
| OCI source | Digest/tag | Cơ chế phù hợp nếu có | Chưa được Git/GPG bao phủ |
| Remote base/plugin dependency | Đầu vào riêng | Pin và kiểm riêng | Không tự kế thừa chữ ký source gốc |

Một commit ký hợp lệ có thể chứa một reference tới nhánh remote mutable. Chữ ký bảo vệ reference trong commit, không tự xác minh nội dung mà remote sẽ trả ở một thời điểm khác.

Tương tự, ký manifest chứa `image: ...:latest` không ký nội dung image. Nếu cần bảo đảm artifact, bổ sung pinning, provenance hoặc policy artifact ở đúng lớp.

### 12.1. ApplicationSet Git generator

Tài liệu mốc tham chiếu nêu giới hạn với Git generator khi field `project` được template. Không coi việc child Application thuộc một project đã kiểm chữ ký là bằng chứng mọi bước generator đều được bảo vệ theo cùng cách.

Chọn project cố định hoặc một thiết kế khác đã được kiểm chứng cho yêu cầu đó. Quyền tạo/sửa ApplicationSet và quyền chọn project cũng cần được bảo vệ.

### 12.2. Local sync

Khi source integrity được cưỡng chế, đường `argocd app sync --local` bị hạn chế theo tính năng. Không dùng một thao tác local để thay thế nguồn đã ký rồi tiếp tục báo rằng release đã đi qua cùng chuỗi xác minh.

CI offline render vẫn có thể là một bước kiểm tra hữu ích, nhưng bằng chứng render không thay thế verifier của nguồn được Argo CD triển khai.

## 13. Quản lý trust policy và vòng đời khóa

Public key không cần bí mật như private key, nhưng tính toàn vẹn của cấu hình trust rất quan trọng.

Những quyền có thể thay đổi điều kiện chấp nhận nguồn:

- Import hoặc xóa GPG key.
- Sửa AppProject sourceIntegrity/signatureKeys.
- Chuyển Application sang project khác.
- Thay source URL hoặc revision để ra ngoài coverage.
- Sửa runtime flag của các thành phần.
- Sửa pipeline/bot đang giữ private signing key.

Một danh sách signer chặt không giúp nhiều nếu tác giả ứng dụng có thể tự thêm khóa của mình vào policy mà không qua kiểm soát phù hợp.

### 13.1. Rotation có giai đoạn chuyển tiếp

Một quy trình có thể gồm:

1. Xác nhận fingerprint và chủ sở hữu khóa mới.
2. Import public key mới vào nguồn quản lý trust.
3. Bổ sung key ID mới vào đúng policy.
4. Chuyển signer/bot sang khóa mới.
5. Kiểm tra commit/tag mới qua Argo CD.
6. Đánh giá lịch sử và rollback còn cần khóa cũ.
7. Loại bỏ chấp nhận khóa cũ theo kế hoạch.
8. Xác nhận negative test và các repo-server đã nhận cấu hình.

Không xóa khóa cũ ngay trước khi thử rollback một revision chỉ ký bằng khóa đó mà chưa có kế hoạch phục hồi tương ứng.

### 13.2. Thu hồi và hết hạn cần được thử theo verifier thực

Đừng chỉ nhìn badge được provider lưu trước đây. Một verifier cục bộ có thể có dữ liệu revocation/expiration và trust khác.

Cần đưa thông tin public key phù hợp tới hệ thống xác minh, kiểm tra thời gian của môi trường và thử trạng thái đúng release. Không mặc định Argo CD tự truy vấn mọi keyserver hoặc biết một khóa vừa bị thu hồi ở nơi khác.

Nếu private key bị lộ, việc ký lại một commit mới không tự làm mọi commit cũ trở nên đáng tin. Điều tra phạm vi, thay trust và đánh giá các release liên quan theo quy trình sự cố.

## 14. Chẩn đoán thất bại theo lớp

| Dấu hiệu | Điều cần kiểm tra |
|---|---|
| Không thấy field sourceIntegrity | CRD/controller hoặc tài liệu lệch phiên bản |
| Nguồn unsigned vẫn qua | Project, URL coverage, mode none, feature flag, revision thực |
| Signed nhưng unknown key | Keyring chưa có hoặc chưa đồng bộ đúng public key |
| Keyring có khóa nhưng không được chấp nhận | Key ID policy, signing subkey, signer ngoài allowlist |
| Commit signed nhưng tag fail | Annotated tag cần chữ ký riêng theo mode |
| Head đạt, strict fail | Ancestor unsigned/untrusted hoặc ranh giới seal |
| Nhiều policy cùng match | Phạm vi policy chồng lấn |
| Local Git verify đạt, Argo CD fail | Khác object, keyring, allowlist, định dạng hoặc lịch sử |
| Bot push thành công nhưng app fail | Commit cuối của bot không đáp ứng verifier |
| Repository fetch lỗi | Credential/network trước khi tới bước kiểm chữ ký |

### 14.1. Ghi object ID cùng lỗi

Một record chẩn đoán nên có:

~~~text
Argo CD version:
Application/project:
source URL:
configured targetRevision:
resolved commit hoặc tag object:
mode:
policy matching result:
key ID được kỳ vọng:
signer ID quan sát được:
keyring source revision:
fresh refresh result:
~~~

Không cần private key hoặc passphrase trong record.

Khi branch chuyển nhanh, resolve và ghi SHA ngay tại phép thử. Nếu bạn kiểm một SHA trên laptop nhưng Argo CD đã so sánh SHA khác, hai kết quả không mâu thuẫn.

### 14.2. Không bỏ kiểm tra để tạo trạng thái xanh

Các thao tác như chuyển mode sang none, bỏ integrity policy hoặc chuyển Application sang project khác thay đổi điều kiện bảo vệ. Chúng không sửa chữ ký.

Nếu có ngoại lệ vận hành, xác định artifact/revision được chấp nhận, phạm vi, thời hạn và người chịu trách nhiệm theo quy trình. Sau ngoại lệ, kiểm tra cấu hình cưỡng chế đã trở lại đúng trạng thái.

Không dùng một lỗi chữ ký để tạo lý do mở rộng signer list bằng mọi public key trong repository.

## 15. Tiêu chí hoàn thành cho một triển khai xác minh nguồn

Một cấu hình đạt mục tiêu khi bạn chứng minh được:

1. Binary và CRD hỗ trợ đúng cách khai báo đang dùng.
2. Mọi repository cần bảo vệ nằm trong một policy hiệu lực rõ ràng.
3. Public key được đối chiếu bằng fingerprint và policy dùng đúng signer ID.
4. Mode phản ánh mức bảo đảm cần có: revision hiện tại hay lịch sử theo cơ chế hỗ trợ.
5. Commit/tag không ký hoặc signer không được phép bị chặn trong negative test.
6. Quy trình merge và bot tạo ra object cuối cùng đáp ứng verifier.
7. Helm/OCI, image và dependency ngoài Git được ghi nhận là các phạm vi riêng.
8. Người sửa trust policy và người giữ private signing key được quản lý phù hợp.
9. Rotation, rollback và ngoại lệ có bằng chứng kiểm tra sau thay đổi.

Kết quả cần hướng tới là một release có thể truy nguyên: Argo CD dùng đúng nguồn, đúng object và đúng policy đã được chấp nhận. Chữ ký là một bằng chứng cụ thể trong chuỗi đó; tính hữu ích của nó phụ thuộc việc cấu hình đúng phạm vi và kiểm chứng cả những trường hợp phải bị từ chối.
