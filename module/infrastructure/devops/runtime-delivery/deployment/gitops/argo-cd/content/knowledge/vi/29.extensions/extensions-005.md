# Quản lý thông tin xác thực và ngăn plugin truy cập repository ngoài phạm vi

Một Config Management Plugin có thể cần đọc dependency ngoài source repository. Nếu giải quyết bằng token dùng chung cho cả tổ chức, mount toàn bộ SSH home hoặc cho app tự chọn URL, quyền render có thể trở thành quyền đọc những repository không liên quan.

Bài này thiết kế phạm vi credential cho CMP, phân biệt chia sẻ credential của repo-server với credential dependency riêng và kết hợp kiểm soát đầu vào, quyền SCM, trust mạng cùng kiểm chứng dương/âm. Mục tiêu là để plugin chỉ có khả năng cần thiết cho nhóm nguồn đã được chấp nhận, với bằng chứng không làm lộ giá trị xác thực.

## 1. Phạm vi repository phải được định nghĩa ở nhiều lớp

| Lớp | Kiểm soát được | Không nên suy diễn |
| --- | --- | --- |
| AppProject sourceRepos | Nguồn mà Application được phép khai báo | Mọi Git URL do plugin/Helm/Kustomize gọi đều bị kiểm tra theo cùng danh sách |
| Credential ở SCM | Repository/action mà danh tính thực sự được cấp | Một token read-only chỉ đọc được repository của app hiện tại |
| Plugin code/config | Dependency ID, URL/ref và hành vi renderer | Marker discovery hoặc tên plugin là sandbox bảo mật |
| TLS/SSH trust | Đúng server/host key được kết nối | Đúng host đồng nghĩa mọi repo trên host đều được phép |
| NetworkPolicy/proxy/firewall | Đường ra tới endpoint/protocol | Policy TCP 443 biết đường dẫn repository trong HTTPS |
| Filesystem/process | Secret/credential/socket mà tiến trình có thể tiếp cận | Sidecar cùng Pod mặc nhiên tách mọi khả năng với repo-server |

Repo ngoài phạm vi có thể là private repo của nhóm khác, public repo chưa được phê duyệt hoặc endpoint dùng để nhận dữ liệu từ plugin. “Không có token đọc repo đó” chưa ngăn plugin tải public dependency; “chỉ được tới Git host” chưa giới hạn repository path trên cùng host.

Định nghĩa một hợp đồng đủ cụ thể: app/project nào, source nào, dependency nào, ref/content nào, credential nào, action đọc/ghi gì và nơi dữ liệu được đưa vào manifest. Sau đó đặt hàng rào phù hợp ở từng lớp.

## 2. Tách source reader, dependency reader và writer

```mermaid
flowchart LR
    A[Application source được cho phép] --> R[repo-server clone bằng source reader]
    R --> W[Workspace truyền tới CMP]
    W --> P[Plugin đã được quản trị]
    P --> G[Dependency mapping được kiểm tra]
    G --> D[Repo dependency được phép]
    C[Credential dependency chỉ đọc đúng repo] --> D
    P -. không được cấp .-> X[Credential ghi Git hoặc repo nhóm khác]
    P --> M[Manifest đầu ra được kiểm chứng]
```

Nguồn Git đã được repo-server lấy thường không cần plugin clone lại. Nếu chỉ cần render file local đã truyền tới workspace, chọn `provideGitCreds: false`, không mount credential dependency và không thêm socket ASKPASS.

Khi thật sự cần repo bổ sung, ưu tiên thu hẹp danh tính theo repository/action, tách khỏi writer của image updater/CI. Không dùng token push/merge/admin cho plugin chỉ đọc dependency. “Read-only” vẫn có thể lộ mã nguồn hoặc cấu hình nhạy cảm nếu token đọc quá nhiều repo.

Các danh tính thường nên độc lập:

| Danh tính | Nhu cầu minh họa |
| --- | --- |
| Source reader của Argo CD | Clone repo config A đã khai báo |
| Dependency reader của CMP | Đọc repo B đã duyệt để render |
| Bot cập nhật/promotion | Tạo nhánh/PR ở repo config theo workflow riêng |
| Người chấp nhận thay đổi | Review/merge theo branch policy |
| Kubernetes deploy identity | Áp đầu ra vào namespace/kind được phép |

GitHub deploy key là một ví dụ credential gắn một repository và có thể chỉ đọc; GitHub App/token cũng cần scope và installation/repository selection đúng. Mỗi SCM có mô hình khác, nên kiểm tra quyền hiệu lực thay vì chỉ tên loại token. Xem [GitHub deploy keys](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys).

## 3. Hiểu chính xác provideGitCreds và ASKPASS

### 3.1. Mặc định không tự chia sẻ credential clone

ConfigManagementPlugin có tùy chọn:

```yaml
spec:
  provideGitCreds: false
```

Nếu plugin cần Git repository bổ sung, nó phải có cơ chế credential phù hợp hoặc được chia sẻ theo thiết kế. False không có nghĩa tiến trình không có credential nào: Secret mount, env, SSH agent, cloud identity hoặc helper khác vẫn có thể cấp quyền.

### 3.2. Bật chia sẻ là tăng quyền của plugin

Khi `provideGitCreds: true` được hỗ trợ/cấu hình, credential repo-server dùng để clone source được cung cấp cho plugin trong thời gian thực thi qua cơ chế Git ASKPASS. Credential được lấy khi cần, không phải chủ động in vào môi trường hay output. Tài liệu mô tả tại [CMP: Provide Git Credentials](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/#provide-git-credentials).

Đây không phải lệnh cấp “mọi secret Argo CD”, cũng không phải ACL tự động giới hạn mọi thao tác Git do plugin thực hiện. Giới hạn thực tế vẫn phụ thuộc token/key, code sử dụng, URL/protocol và phiên bản triển khai.

Nếu token clone source A có quyền đọc cả nhóm repository, chia sẻ token đó làm plugin có một khả năng rộng hơn nhu cầu chỉ render A. Không coi phạm vi URL của Application là phạm vi quyền mật mã của token.

### 3.3. Socket chia sẻ phải được quản trị như một khả năng truy cập

ASKPASS cần socket giữa repo-server và sidecar. Tài liệu khuyến nghị volume riêng cho socket, với `ARGOCD_ASK_PASS_SOCK` được cấu hình nhất quán ở cả hai container khi đổi đường dẫn. Không dùng chung tmp volume của repo-server và plugin chỉ vì tiện đặt socket ở đó.

Người được mount/tiếp cận socket có thể có thêm khả năng liên quan credential trong luồng tương ứng. Chỉ mount cho plugin đã được tin cậy cần tính năng; không mount cho mọi sidecar. Kiểm tra file mode/UID/GID, Pod template và phiên bản hỗ trợ, không chmod socket/world-writable để chữa một lỗi quyền.

Nếu không cần chia sẻ, giữ provideGitCreds false và không thêm đường socket/helper này. Tắt cờ không tự gỡ Secret mount hoặc thu hồi token từng được cấp qua đường khác.

## 4. Credential templates và URL scope không thay thế SCM ACL

Argo CD có credential templates theo URL prefix; template có prefix khớp tốt nhất có thể được chọn cho repo không có credential riêng theo điều kiện công cụ. Nếu đặt prefix ở cấp host/organization quá rộng, nhiều source có thể cùng dùng danh tính ấy. Xem [Private Repositories: Credential templates](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#credential-templates).

Review cả:

- Prefix/template matching và repository credentials cụ thể đang được cấu hình.
- Repository/organization/installation mà token/key thực sự đọc/ghi được ở SCM.
- Plugin nào có thể nhận hoặc dùng credential đó.
- Ai sửa Application/Project/plugin/config/secret reference để thay nguồn hoặc danh tính.

Đặt một URL đầy đủ trong Secret là cấu hình để công cụ chọn credential, chưa chắc provider đã giới hạn credential vào repo đó. Ngược lại token đúng một repo vẫn cần verify đúng TLS/SSH host để không gửi dữ liệu xác thực cho endpoint ngoài ý định.

Không đưa token vào URL kiểu `https://user:token@host/repo.git`. Nó có thể đi vào command line, config remote, lỗi hoặc log. Không đặt `.netrc`, `.git-credentials` hay SSH private key dùng chung trong HOME của renderer phục vụ nhiều miền tin cậy.

## 5. Ngăn URL và dependency vượt phạm vi

### 5.1. Dùng ID được ánh xạ thay cho URL do app tùy ý nhập

Một hợp đồng hẹp có thể cho app chọn `common-base`, còn image/config do nền tảng quản trị ánh xạ ID đó thành repository/ref đã duyệt. Người sửa repo không tự chọn scheme, userinfo, host, port, query hoặc URL redirect.

```text
dependency ID: common-base
approved repository: https://git-lab.git-deps-lab.svc/team-a/common-base.git
approved ref/content: commit cụ thể đã được review
credential: cmp-common-base-reader, chỉ đọc repository này
allowed material: public/marker.txt của fixture lab
```

Đây là ví dụ của lab, không phải field CMP built-in. CMP không tự cung cấp một trường allowedRepositories có thể thay cho mọi cơ chế phía trên. Nếu viết guard, phải triển khai/test nó và phân biệt rõ guard hành vi với ranh giới provider/network.

### 5.2. Nếu bắt buộc nhận URL, parse và canonicalize đúng

Chỉ so substring/prefix thường bỏ sót hostname giống nhau, userinfo, port, scheme lạ, path encoding hoặc URL rewrite. Một allowlist URL cần dùng parser và quy tắc normalization đã định, reject cấu trúc ngoài hợp đồng, không sửa chuỗi mơ hồ rồi tiếp tục.

Ví dụ `https://git.example.com.evil.invalid/...` không phải git.example.com. `file://`, local path, SSH/SCP syntax và Git remote helper là những dạng khác HTTPS. Không đưa một giá trị user chọn làm command hoặc option Git mà chưa kiểm tra.

Git có protocol policies, credential helpers và URL rewriting qua config. Chạy công cụ trong môi trường/config được kiểm soát; không nạp `.gitconfig`/helper/hook/script tùy ý từ nguồn ứng dụng. Chỉ quote shell chưa xử lý toàn bộ semantics của URL hoặc Git options.

### 5.3. Dependency gián tiếp cũng nằm trong phạm vi

Submodule, Git LFS, Kustomize remote base, Helm dependency và plugin download có thể tạo truy cập ngoài repo ban đầu. Nếu không cần, không bật tự động theo chúng. Nếu cần, đưa toàn bộ graph vào inventory, pin/version/verify và cấp quyền cụ thể.

AppProject allowlist chỉ giới hạn nguồn Application ban đầu, không tự bao phủ mọi fetch mà công cụ render thực hiện; Argo CD lưu ý vấn đề này ở [Remote bases and Helm dependencies](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#remote-bases-and-helm-chart-dependencies).

## 6. Trust và transport khi cấp credential

HTTPS cần CA/hostname hợp lệ; SSH cần known_hosts đã được xác thực. Không dùng SSL_NO_VERIFY hoặc StrictHostKeyChecking=no để giải quyết một lỗi repo ngoài scope. Thêm CA đúng không sửa certificate hết hạn/SAN sai; phải sửa endpoint/certificate.

Nếu dùng Git HTTPS và không có nhu cầu redirect, có thể từ chối redirect trong client cấu hình. Nếu provider yêu cầu canonical URL, dùng URL canonical đã kiểm tra để tránh credential chạy qua một đường không dự kiến. Giới hạn protocol và không tự theo submodule là các phần của hợp đồng client.

`credential.useHttpPath` giúp Git phân biệt context có path theo thiết kế helper, nhưng không thu hồi quyền provider của token. Một helper lưu credential plaintext trên đĩa hoặc env chứa token vẫn cần đánh giá riêng. Tham khảo [Git credentials](https://git-scm.com/docs/gitcredentials) và [Git config](https://git-scm.com/docs/git-config).

SSH agent forwarding đưa khả năng ký/xác thực tới nơi nhận agent dù không copy private key. Không mount agent socket của người quản trị vào plugin dùng chung để “không cần lưu key”. Với token ngắn hạn/workload identity, vẫn kiểm tra identity được cấp vào Pod/container nào và quyền tại dịch vụ đích.

## 7. Giới hạn mạng là lớp bổ sung

NetworkPolicy chuẩn chọn Pod, không chọn riêng CMP container trong cùng Pod repo-server. Egress cho repo-server cũng có thể được sidecar dùng vì chúng chung network namespace. Tách tmp/filesystem không tách mạng.

Một policy TCP tới Git host chỉ giới hạn endpoint/port. Nó không đọc HTTPS path để quyết định common-base.git hay private-team-b.git. Nếu cả hai repo cùng host, cần SCM ACL, wrapper policy hoặc proxy hiểu đúng tầng ứng dụng theo thiết kế.

Khi cần giới hạn host/FQDN, dùng CNI/proxy/firewall đã được nền tảng hỗ trợ, tính đến DNS, TLS, redirects, IP thay đổi và source NAT. NetworkPolicy được cộng gộp theo các rule allow; thêm policy chặt không thu hẹp một allow-all đang tồn tại. Xem [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Nếu plugin có thể bị thay bằng code không tin cậy, một wrapper trong cùng tiến trình/image không phải sandbox chống chính code đó. Cần giảm khả năng credential/provider, giới hạn egress và tách renderer/instance theo miền tin cậy khi yêu cầu bảo mật đòi hỏi.

## 8. Lab: ba repository và hai danh tính chỉ đọc

### 8.1. Hợp đồng của lab

Dùng instance Argo CD riêng và ba repository canary do nền tảng lab quản lý, không thử đọc repository thật của người khác:

| Đối tượng | Phạm vi |
| --- | --- |
| Kubernetes / CLI context | `gitops-lab` / `cmp-scope-control` |
| Namespace Argo CD lab | `argocd-cmp-scope-lab` |
| Namespace workload | `cmp-scope-workload` |
| Git host | `https://git-lab.git-deps-lab.svc` |
| Repo A | `/team-a/app-config.git`, chứa cấu hình Application source |
| Repo B | `/team-a/common-base.git`, dependency được phép |
| Repo C | `/team-b/canary.git`, repo thử ngoài phạm vi, dữ liệu giả |
| Source reader | Argo CD chỉ được đọc A |
| Dependency reader | CMP chỉ được đọc B, không được ghi B/đọc A hoặc C |
| Plugin | `scoped-dependency-v1.0` |

Cả A/B/C ở cùng host để chứng minh cho phép kết nối host không tự cấp quyền repo path. Git server đã có TLS hợp lệ, audit xác thực, reader identities và repo canary. Các credential là của lab, có người quản lý rotation/revocation; không dùng PAT cá nhân có quyền toàn tổ chức.

Nền tảng chuẩn bị controller/CRD Argo CD, CMP runtime image và quyền SCM. Bài không tự cài server Git hoặc sửa identity/provider dùng chung. Nếu không tạo được token chỉ đọc B với mô hình provider hiện có, chọn danh tính/kiến trúc khác đã được kiểm chứng; không thay bằng token rộng rồi gọi lab đã đạt ranh giới quyền.

### 8.2. Dữ liệu fixture

Repo A có:

```text
apps/scope-demo/
├── .cmp-scope
└── dependency.txt
```

`.cmp-scope` là marker thường. `dependency.txt` chỉ có một dependency ID:

```text
common-base
```

Repo B có một file `public/marker.txt` chứa dữ liệu không nhạy cảm, chẳng hạn:

```text
approved-common-base-v1
```

Repo C có canary vô hại riêng. Pin một commit SHA-1 40 hex của B đã được review vào image/config nền tảng của plugin. Lab cố ý dùng object format SHA-1 cho cú pháp ví dụ; nếu Git host dùng object format khác, cập nhật validation/test tương ứng, không cắt ngắn digest/commit ID để ép pass.

Không đặt token/private key trong bất kỳ repo fixture nào. Plugin chỉ lấy một blob text từ B, không checkout/chạy script của dependency, không tự theo submodule/LFS và không kéo remote base bổ sung.

## 9. Renderer lab với URL mapping cố định

Các script dưới được bake trong image nền tảng theo digest đã kiểm tra, không nằm trong repo A/B để ứng dụng tự thay. Runtime cần `/bin/sh`, Git, jq, cat, mktemp, mkdir, rm và timeout của toolchain được duyệt; UID 999 phải dùng được các mounts cần thiết.

### 9.1. Guard kiểm tra source, destination và dependency ID

`/usr/local/bin/cmp-scope-check`:

```sh
#!/bin/sh
set -eu

if [ "${ARGOCD_APP_SOURCE_REPO_URL:-}" != \
     'https://git-lab.git-deps-lab.svc/team-a/app-config.git' ]; then
    printf '%s\n' 'cmp-scope: source repository is outside the lab contract' >&2
    exit 1
fi
if [ "${ARGOCD_APP_NAMESPACE:-}" != 'cmp-scope-workload' ]; then
    printf '%s\n' 'cmp-scope: unexpected destination namespace' >&2
    exit 1
fi
if [ ! -f .cmp-scope ] || [ ! -f dependency.txt ] || [ -L dependency.txt ]; then
    printf '%s\n' 'cmp-scope: required regular source files are missing' >&2
    exit 1
fi

requested="$(cat dependency.txt)"
case "$requested" in
    common-base) ;;
    *)
        printf '%s\n' 'cmp-scope: dependency ID is not allowed' >&2
        exit 1
        ;;
esac
```

Đây là grammar nhỏ cho fixture text do bạn kiểm soát. Không có eval hoặc một URL được nội suy từ nội dung file; ID ngoài allowlist bị chặn trước bước Git dùng credential. Nếu mở rộng schema, dùng parser có giới hạn kích thước/kiểu và normalization được định nghĩa thay vì thêm nhiều phép cắt chuỗi không rõ nghĩa.

`ARGOCD_APP_NAMESPACE` là destination namespace trong build environment. Env do Application tự đưa vào được prefix ARGOCD_ENV_; không cho app thay các đường credential/helper/CA hoặc executable mà script quản trị chọn.

### 9.2. ASKPASS riêng chỉ đọc file credential của dependency

Lab không dùng credential sharing của repo-server. Helper dưới là helper riêng do nền tảng cung cấp cho Git client của plugin, đọc Secret B ở path cố định:

```sh
#!/bin/sh
set -eu

case "${1:-}" in
    'Username for '*)
        cat /run/cmp-git/username
        ;;
    'Password for '*)
        cat /run/cmp-git/token
        ;;
    *)
        exit 1
        ;;
esac
```

Lưu trong image thành `/usr/local/bin/cmp-scope-askpass`, executable thuộc image quản trị. Prompt pattern phải được kiểm tra với Git version đã đóng gói; khi prompt không phù hợp, helper fail thay vì trả token cho mọi yêu cầu.

Stdout helper được Git dùng làm credential trong thao tác xác thực, không phải stdout manifest. Không gọi helper thủ công trong terminal/log để “test token”, không bật shell xtrace. Helper này không phải URL policy; URL/protocol/client config và provider ACL bên ngoài nó mới là các lớp giới hạn tương ứng.

### 9.3. Generate fetch đúng repo/ref, chỉ đọc blob đã chọn

`/usr/local/bin/cmp-scope-render`:

```sh
#!/bin/sh
set -eu

/usr/local/bin/cmp-scope-check

approved_url='https://git-lab.git-deps-lab.svc/team-a/common-base.git'
approved_commit='COMMIT_B_THUC_TE_40_HEX'
case "$approved_commit" in
    ''|*[!0-9a-f]*)
        printf '%s\n' 'cmp-scope: the platform must configure a real approved commit' >&2
        exit 1
        ;;
esac
if [ "${#approved_commit}" -ne 40 ]; then
    printf '%s\n' 'cmp-scope: invalid approved commit length' >&2
    exit 1
fi

workdir="$(mktemp -d /tmp/cmp-scope.XXXXXX)"
trap 'rm -rf "$workdir"' EXIT
trap 'exit 1' HUP INT TERM
mkdir "$workdir/home"

export HOME="$workdir/home"
export GIT_CONFIG_NOSYSTEM=1
export GIT_CONFIG_GLOBAL=/dev/null
export GIT_TERMINAL_PROMPT=0
export GIT_ASKPASS=/usr/local/bin/cmp-scope-askpass
export GIT_SSL_CAINFO=/run/cmp-trust/ca.crt
unset GIT_CONFIG_COUNT GIT_CONFIG_PARAMETERS GIT_DIR GIT_WORK_TREE
unset GIT_TRACE GIT_TRACE_PACKET GIT_TRACE_CURL GIT_CURL_VERBOSE GIT_SSL_NO_VERIFY

git_scoped() {
    timeout 15s git \
        -c credential.helper= \
        -c credential.useHttpPath=true \
        -c http.sslVerify=true \
        -c http.followRedirects=false \
        -c protocol.allow=never \
        -c protocol.https.allow=always \
        -c submodule.recurse=false \
        -c core.hooksPath=/opt/cmp/empty-hooks \
        "$@"
}

git_scoped clone --no-checkout --no-recurse-submodules -- \
    "$approved_url" "$workdir/dependency"
resolved="$(git_scoped -C "$workdir/dependency" \
    rev-parse --verify "$approved_commit^{commit}")"
if [ "$resolved" != "$approved_commit" ]; then
    printf '%s\n' 'cmp-scope: approved commit was not resolved exactly' >&2
    exit 1
fi

blob_size="$(git_scoped -C "$workdir/dependency" \
    cat-file -s "$approved_commit:public/marker.txt")"
if [ "$blob_size" -gt 1024 ]; then
    printf '%s\n' 'cmp-scope: lab marker is larger than allowed' >&2
    exit 1
fi
git_scoped -C "$workdir/dependency" show \
    "$approved_commit:public/marker.txt" > "$workdir/marker.txt"

jq -n --rawfile marker "$workdir/marker.txt" \
    '{apiVersion:"v1",kind:"ConfigMap",metadata:{name:"cmp-scope-result",namespace:"cmp-scope-workload"},data:{"dependency-marker":$marker}}'
```

Thay approved_commit thật khi build/phát hành plugin trước khi chạy. Guard placeholder làm ví dụ fail nếu nền tảng chưa điền ref. Nếu commit không có trong clone hoặc blob không có, script phải lỗi; không fallback sang HEAD/main khác vì sẽ dùng nội dung chưa được chấp nhận.

Clone không checkout nên không chạy nội dung dependency như một chương trình. Git show đọc blob tại path cố định, jq serialize dữ liệu vào JSON ConfigMap; nội dung file không trở thành shell command. Chỉ dùng file public lab vì dữ liệu sẽ đi vào manifest/cluster.

Git/timeout và các config cụ thể cần được kiểm tra với runtime đã đóng gói. Đoạn này minh họa một client được quản trị cho fixture hẹp, không phải sandbox chống plugin code đã bị thay thế. Không cho app tự chèn thêm `git -c`, env trace/helper, proxy hoặc URL rewrite ngoài hợp đồng image.

Config credential.helper rỗng tránh dùng helper lưu/chia sẻ mặc định; thư mục HOME riêng và config hệ thống/global bị tắt cho luồng lab. Provider ACL vẫn là ranh giới khi code có khả năng đọc token B; script không thể thu hồi quyền của chính token đó.

### 9.4. Cấu hình CMP

File plugin.yaml trong sidecar:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ConfigManagementPlugin
metadata:
  name: scoped-dependency
spec:
  version: v1.0
  discover:
    fileName: .cmp-scope
  init:
    command:
      - /usr/local/bin/cmp-scope-check
  generate:
    command:
      - /usr/local/bin/cmp-scope-render
  preserveFileMode: false
  provideGitCreds: false
```

Đây là file cấu hình, không phải CRD để apply. Init fail sớm; generate kiểm tra lại hợp đồng để script chạy độc lập trong test cũng không bỏ guard. Không có Git fetch trong discovery vì discovery có thể phục vụ nhiều lần đánh giá và chưa phải bước cần dùng token.

Image phải có thư mục `/opt/cmp/empty-hooks` rỗng do nền tảng tạo, scripts executable, HOME/config paths tương thích UID 999 và công cụ đã pin. Nguồn ứng dụng không được sửa image/config/scripts của plugin.

## 10. Cấp Secret đúng container, không tràn sang toàn Pod theo thói quen

Nền tảng tạo một Secret Opaque riêng `cmp-common-base-reader` trong argocd-cmp-scope-lab qua hệ thống quản lý bí mật, chứa key username/token. Không gắn secret-type repository chỉ để tiện dùng: nó là credential của dependency client trong lab, không phải cấu hình repository Argo CD cần tự khám phá.

Public CA bundle đặt trong ConfigMap `cmp-git-ca`, key ca.crt. Xác nhận token/key B chỉ đọc đúng repo B ở SCM, có expiry/rotation theo loại credential, không push/merge/đọc C. Kiểm tra metadata và identity ID qua kênh quản trị, không xuất Secret YAML để nhìn token.

Các mounts cần thêm cho sidecar đã được đăng ký đúng cơ chế CMP:

```yaml
spec:
  template:
    spec:
      securityContext:
        fsGroup: 999
      containers:
        - name: scoped-cmp
          image: registry.example.com/platform/scoped-cmp@sha256:DIGEST_IMAGE_THUC_TE
          command:
            - /var/run/argocd/argocd-cmp-server
          env:
            - name: ARGOCD_EXEC_TIMEOUT
              value: 60s
          securityContext:
            runAsNonRoot: true
            runAsUser: 999
            runAsGroup: 999
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: [ALL]
          volumeMounts:
            - name: cmp-dependency-reader
              mountPath: /run/cmp-git
              readOnly: true
            - name: cmp-git-trust
              mountPath: /run/cmp-trust
              readOnly: true
            - name: cmp-scope-tmp
              mountPath: /tmp
      volumes:
        - name: cmp-dependency-reader
          secret:
            secretName: cmp-common-base-reader
            defaultMode: 0440
            items:
              - key: username
                path: username
              - key: token
                path: token
        - name: cmp-git-trust
          configMap:
            name: cmp-git-ca
        - name: cmp-scope-tmp
          emptyDir:
            sizeLimit: 256Mi
```

Đây là fragment về credential/trust/tmp để hợp nhất với cấu hình sidecar hoàn chỉnh của nền tảng. Vẫn cần var-files/binary, plugins socket và plugin.yaml tại đúng path CMP, resource limits và rollout/recovery theo release; không apply fragment như một Deployment đầy đủ.

Mount Secret chỉ vào container cần nó; không mount vào container repo-server hoặc mọi sidecar để “giữ nhất quán”. Kiểm tra quyền volume thực tế với UID/GID, không chmod 777. Không thêm shared ASKPASS socket vì lab đang dùng credential B riêng và provideGitCreds false.

Sidecar có quyền đọc file token thì code chạy trong sidecar có thể lấy token; file mount không tạo quyền chỉ cho một hàm Git. ReadOnly ngăn ghi qua mount, không ngăn đọc/exfiltration. Vì vậy image/script tin cậy, provider ACL, egress và quyền exec/debug vẫn bắt buộc trong threat model.