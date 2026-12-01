# Tích hợp đăng nhập một lần qua OIDC hoặc Dex theo lựa chọn triển khai

Đăng nhập một lần giúp Argo CD dùng danh tính đã được tổ chức quản lý thay vì duy trì một bộ tài khoản người dùng riêng cho từng hệ thống phân phối. Tuy nhiên, đăng nhập thành công mới trả lời được người dùng là ai. Những gì người đó được xem hoặc thay đổi vẫn cần chính sách RBAC phù hợp.

Có hai phương án thường gặp: Argo CD kết nối trực tiếp tới một OIDC provider, hoặc Argo CD dùng Dex làm cầu nối tới hệ thống danh tính phía trên. Lựa chọn ảnh hưởng callback, client đăng ký ở IdP, đường mạng, secret và cách nhóm được chuyển thành claims.

Bài thuộc chương **Xác thực và RBAC** của module **DEVOPS_ARGO_CD**, tập trung vào lựa chọn triển khai, cấu hình có thể review và kiểm chứng đăng nhập cùng quyền tối thiểu trong môi trường lab.

## 1. Chọn đường danh tính trước khi sao chép cấu hình

| Phương án | Khi thường phù hợp | Phần cần vận hành thêm |
|---|---|---|
| OIDC trực tiếp | Tổ chức đã có OIDC provider đáp ứng yêu cầu client/claims | Client OIDC, secret, issuer, callback và mapping RBAC |
| Qua Dex | Cần connector hoặc cầu nối tới hệ thống danh tính được Dex hỗ trợ | Dex, connector, kết nối upstream và đường nội bộ Argo CD–Dex |

Dex là một dịch vụ danh tính dùng OIDC và có các connector tới những hệ thống khác. Vì vậy “OIDC hoặc Dex” là cách phân biệt đường triển khai trong bài; bản thân đường Dex cũng dùng OIDC giữa các thành phần tương ứng. [Dex Documentation](https://dexidp.io/docs/).

### OIDC trực tiếp

```mermaid
flowchart LR
    U[Người dùng và trình duyệt] --> A[Argo CD]
    A --> I[OIDC provider của tổ chức]
    I --> A
    A --> R[Đánh giá RBAC theo danh tính/claims]
```

### Qua Dex

```mermaid
flowchart LR
    U[Người dùng và trình duyệt] --> A[Argo CD]
    A --> D[Dex]
    D --> I[Hệ thống danh tính upstream]
    I --> D
    D --> A
    A --> R[Đánh giá RBAC]
```

Đây là sơ đồ trách nhiệm, không thay mô tả chi tiết mọi request giao thức.

### Quyết định nên được ghi lại

Nêu hệ thống nào là nơi quản lý tài khoản, MFA, membership và vòng đời người dùng. Nếu chọn Dex, ghi connector và lý do cần lớp cầu nối. Nếu chọn OIDC trực tiếp, ghi provider/client nào được Argo CD tin cậy.

Không ghép hai mẫu `oidc.config` và `dex.config` vào một lần thay đổi rồi kỳ vọng chúng tự trở thành hai phương án độc lập có hành vi giống nhau. Chọn đường sẽ kiểm chứng và xử lý cấu hình cũ theo cách triển khai/phiên bản thực tế.

## 2. Chuẩn bị URL, client và đường mạng

Trước cấu hình, lập một bảng thông tin:

| Thông tin | Ví dụ | Vai trò |
|---|---|---|
| URL bên ngoài của Argo CD | https://argocd.example.com | Nơi người dùng truy cập và cơ sở tạo redirect |
| Issuer OIDC upstream | https://idp.example.com/realms/platform | Danh tính provider, discovery và xác minh tương ứng |
| Client ID | argocd-lab-web | Client đã đăng ký tại IdP |
| Secret reference | argocd-sso-oidc:clientSecret | Nơi lấy client secret qua cơ chế được quản lý |
| Callback | Phụ thuộc phương án bên dưới | Đích trả kết quả xác thực đã đăng ký |
| Group claim cần dùng | groups với giá trị được thống nhất | Đầu vào phân quyền |

Giá trị là ví dụ. Không dùng một issuer chỉ vì nó là trang đăng nhập có giao diện quen thuộc; issuer phải là giá trị đúng theo cấu hình/discovery của provider.

### Phân biệt ba phía cần kết nối

- Trình duyệt phải đi tới được Argo CD và trang xác thực tương ứng.
- Argo CD server phải đi tới được những endpoint OIDC cần dùng trong phương án trực tiếp.
- Với Dex, Dex phải đi tới được upstream, và Argo CD phải dùng được đường tới Dex theo cách cài đặt.

Một lệnh discovery chạy được từ laptop chưa chứng minh Pod server/Dex có cùng DNS, proxy, route hoặc trust CA.

### Ingress, HTTPS và subpath

URL bên ngoài, ingress/proxy và callback phải thống nhất scheme, host, port và đường dẫn thực tế. Nếu Argo CD phục vụ dưới subpath, kiểm tra cấu hình root path/base href và các tùy chọn CLI tương ứng.

Không chữa vòng lặp redirect bằng cách đổi ngẫu nhiên hostname hoặc tắt kiểm tra TLS. Đọc luồng URL thật và cấu hình proxy của phương án đang dùng. [Ingress Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/ingress/).

## 3. Callback khác nhau theo phương án

Với URL mẫu `https://argocd.example.com`:

| Đường tích hợp | Callback mẫu cần đăng ký cho client upstream |
|---|---|
| OIDC trực tiếp vào Argo CD | https://argocd.example.com/auth/callback |
| Dex connector trong cấu hình Argo CD | https://argocd.example.com/api/dex/callback |

Các địa chỉ mẫu được mô tả trong hướng dẫn SSO của Argo CD. [User Management — SSO](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#sso).

Nếu có subpath hoặc kiến trúc Dex riêng ngoài mô hình tích hợp của bài, lấy callback từ cấu hình/flow thực tế rồi đối chiếu đăng ký IdP. Không lấy callback của một bản cài khác để thay thế.

### Callback không phải issuer

Issuer nói provider nào phát hành danh tính. Callback nói kết quả xác thực được trả về đâu. Hai giá trị khác nhiệm vụ và thường khác hostname/path.

Một lỗi `redirect_uri` thường cần so chuỗi URI được request với URI đã đăng ký. Kiểm tra cả dấu gạch cuối, scheme HTTPS và tiền tố path trước khi thay client secret.

### CLI có một bước nhận kết quả riêng

Web UI hoạt động chưa chứng minh CLI SSO đã được chuẩn bị đầy đủ. CLI có bước mở trình duyệt và nhận callback cục bộ; provider có thể yêu cầu client/callback riêng cho kiểu ứng dụng đó.

Cấu hình trực tiếp có tùy chọn `cliClientID` theo trường hợp provider cần client khác. Chỉ thêm khi đã chốt thiết kế client và audience tương ứng; không dùng một ID ngẫu nhiên để vượt lỗi callback.

## 4. Phương án A: OIDC trực tiếp

Một phần cấu hình `argocd-cm`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
  labels:
    app.kubernetes.io/name: argocd-cm
    app.kubernetes.io/part-of: argocd
data:
  url: https://argocd.example.com
  oidc.config: |
    name: Corporate SSO
    issuer: https://idp.example.com/realms/platform
    clientID: argocd-lab-web
    clientSecret: $argocd-sso-oidc:clientSecret
    requestedScopes: ["openid", "profile", "email"]
    allowedAudiences:
      - argocd-lab-web
    skipAudienceCheckWhenTokenHasNoAudience: false
```

Đây là mẫu những field liên quan; giữ các cấu hình khác của bản cài thật. Thay issuer/client/URL bằng giá trị của lab và kiểm tra những field được phiên bản đang cài hỗ trợ.

Cấu trúc `oidc.config` được thể hiện trong [argocd-cm.yaml example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/).

### Audience và issuer cần phản ánh client thật

OIDC dùng những kiểm tra như issuer, chữ ký, audience và thời hạn để đánh giá ID token. Không coi một JWT có thể giải mã được là token đã được xác minh hợp lệ. [OpenID Connect Core — ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

Trong ví dụ, audience được giới hạn theo client web lab. Nếu thiết kế thêm client CLI hoặc audience khác, cập nhật theo hợp đồng của provider và hành vi phiên bản; không mở rộng audience không có mục đích cụ thể.

### Kiểm tra discovery mà không cần in token

Ví dụ PowerShell từ một môi trường được phép:

```powershell
$discovery = Invoke-RestMethod `
    -Uri 'https://idp.example.com/realms/platform/.well-known/openid-configuration'
$discovery | Select-Object issuer, authorization_endpoint, token_endpoint, jwks_uri
```

Đây là ví dụ cho issuer dạng realm đã nêu. Dùng discovery URL do provider công bố. Xác nhận issuer khớp và những endpoint cần thiết có thể được thành phần thực thi truy cập.

Không thêm các cờ bỏ qua issuer/audience/TLS chỉ để biến một token sai thành token được chấp nhận. Sửa đúng registration, cấu hình trust hoặc đường mạng.

## 5. Tham chiếu client secret qua Kubernetes Secret

Mẫu cấu trúc của Secret riêng:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: argocd-sso-oidc
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: argocd
type: Opaque
stringData:
  clientSecret: "<GIÁ_TRỊ_DO_CƠ_CHẾ_QUẢN_LÝ_SECRET_CUNG_CẤP>"
```

Đây là minh họa hình dạng object, không phải chỉ dẫn lưu client secret rõ trong Git. Ở triển khai thật, dùng cơ chế secret được tổ chức quản lý để cung cấp key đúng tên.

Cấu hình tham chiếu tương ứng:

```yaml
clientSecret: $argocd-sso-oidc:clientSecret
```

Argo CD hỗ trợ cú pháp tham chiếu Secret khác với key và yêu cầu label phù hợp; tham chiếu ngắn như `$oidc.provider.clientSecret` thường nói tới key trong `argocd-secret` theo cơ chế được tài liệu mô tả. [Sensitive Data and SSO Client Secrets](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#sensitive-data-and-sso-client-secrets).

### Kiểm chứng cấu trúc mà không xuất dữ liệu secret

```powershell
$ssoSecret = kubectl get secret argocd-sso-oidc -n argocd -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được metadata Secret SSO' }
[PSCustomObject]@{
    Name = $ssoSecret.metadata.name
    Namespace = $ssoSecret.metadata.namespace
    PartOf = $ssoSecret.metadata.labels.'app.kubernetes.io/part-of'
    HasClientSecretKey = ($null -ne $ssoSecret.data.clientSecret)
}
```

Chỉ ghi nhận metadata/key tồn tại. Không in `$ssoSecret.data` hoặc giải mã giá trị vào log để chứng minh đã cấu hình.

Nếu dùng `argocd-secret`, giữ những key khác của bản cài như cấu hình/tài liệu yêu cầu; không thay toàn bộ Secret bằng một ví dụ rút gọn chỉ chứa SSO. [argocd-secret.yaml example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-secret-yaml/).

## 6. Phương án B: Dex với connector upstream

Ví dụ một connector GitHub dùng OAuth app đã đăng ký cho lab:

```yaml
data:
  url: https://argocd.example.com
  dex.config: |
    connectors:
      - type: github
        id: github-lab
        name: GitHub Lab
        config:
          clientID: CLIENT_ID_CUA_OAUTH_APP_LAB
          clientSecret: $argocd-sso-dex:clientSecret
          orgs:
            - name: training-example-org
              teams:
                - argocd-readers
          teamNameField: slug
```

Client upstream này dùng callback nhánh Dex đã nêu. Tên tổ chức/team và client ID chỉ là placeholder. Secret `argocd-sso-dex` cần được cung cấp đúng label/key theo cơ chế tham chiếu ở phần trước.

Dex GitHub connector có các điều kiện tổ chức/team và định dạng group claim tương ứng. Với team name dạng slug, giá trị được đưa sang RBAC cần được đối chiếu với output thật, chẳng hạn cấu trúc `org:team`. [Dex GitHub connector](https://dexidp.io/docs/connectors/github/).

### Cho phép đăng nhập chưa phải cho quyền quản trị

Connector có thể giới hạn tập người được xác thực. Nó không tự cấp mọi thành viên quyền admin Argo CD. Sau khi đi qua Dex, người dùng vẫn cần RBAC đúng phạm vi.

Nếu tổ chức yêu cầu phê duyệt OAuth app hoặc quyền truy cập thông tin membership, kiểm tra bước đó tại provider. Thiếu quyền đọc tổ chức/team có thể làm kết quả đăng nhập hoặc claims khác dự kiến; không giải quyết bằng cách bỏ mọi điều kiện tổ chức mà chưa review.

### Dex phải có mặt theo phương án cài đặt

Khai báo `dex.config` không tự bảo đảm Deployment/service Dex đã được triển khai và chạy đúng. Xác minh cách cài Helm/manifests/operator, phiên bản Dex và kết nối nội bộ của bản cài.

Nếu sử dụng Dex độc lập do tổ chức cung cấp như một OIDC provider sẵn có, kiến trúc client/callback có thể khác với Dex tích hợp trong ví dụ này. Ghi rõ thành phần nào được bản cài Argo CD quản lý.

## 7. Khi Dex dùng chính một OIDC provider làm upstream

Dex cũng có connector OIDC. Ví dụ phần cấu hình:

```yaml
data:
  dex.config: |
    connectors:
      - type: oidc
        id: corporate-oidc
        name: Corporate Identity
        config:
          issuer: https://idp.example.com/realms/platform
          clientID: CLIENT_ID_CUA_DEX_UPSTREAM
          clientSecret: $argocd-sso-dex:clientSecret
```

Ở đây Argo CD nhận danh tính qua Dex, còn Dex kết nối upstream. Đừng chuyển nguyên field `requestedScopes` của `oidc.config` trực tiếp sang connector rồi suy rằng hai schema giống nhau.

### Group claims ở connector cần cấu hình đúng loại

Với connector OIDC, Dex có các lựa chọn như scopes, group enablement và lấy UserInfo theo khả năng provider. Tên tùy chọn và giới hạn cập nhật group cần được đọc đúng phiên bản connector. [Dex OIDC connector](https://dexidp.io/docs/connectors/oidc/).

Các tùy chọn như `insecureEnableGroups` của connector có mục đích và giới hạn riêng; chúng không phải tên khác của việc bỏ kiểm tra TLS. Không bật nhiều cờ có chữ insecure để chữa mọi lỗi SSO.

Nếu không có nhu cầu connector/cầu nối, so sánh lại với phương án OIDC trực tiếp trước khi thêm một lớp vận hành. Nếu có nhu cầu, ghi rõ cách ánh xạ claims, trách nhiệm vận hành Dex và kết quả kiểm chứng membership.

## 8. Nối claims với RBAC tối thiểu

Một màn hình đăng nhập thành công chỉ chứng minh một phần đường xác thực. Để kiểm tra quyền, chuẩn bị một group đọc lab và một tài khoản không thuộc group đó.

Ví dụ chỉ dành cho instance lab, trong `argocd-rbac-cm`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
  labels:
    app.kubernetes.io/name: argocd-rbac-cm
    app.kubernetes.io/part-of: argocd
data:
  policy.default: role:sso-authenticated
  scopes: '[groups]'
  policy.csv: |
    p, role:sso-lab-reader, applications, get, sso-lab/*, allow
    g, platform:argo-readers, role:sso-lab-reader
```

Trong ví dụ, role mặc định không được bổ sung policy rộng; group mẫu mới được cấp đọc các app của project `sso-lab`. Đừng dùng bản rút gọn này để ghi đè toàn bộ RBAC của hệ thống dùng chung.

Với Dex GitHub mẫu, thay group bằng giá trị thật như `training-example-org:argocd-readers` nếu đó là claim thực tế đã xác minh.

### Group phải có trong dữ liệu mà RBAC đang xét

OIDC provider không phải lúc nào cũng hỗ trợ scope `groups`. Có provider cần cấu hình mapper/claim, có provider trả group qua UserInfo. Chỉ yêu cầu một scope không tự tạo membership trong ID token.

Bắt đầu từ hợp đồng provider: group nào, claim tên gì, thuộc ID token hay UserInfo, phạm vi/membership trả về ra sao. Sau đó cấu hình phương án trực tiếp hoặc Dex tương ứng.

### Tổng quyền hiệu lực vẫn cần được đọc

Global policy, project roles và default policy có thể cấp quyền từ nhiều đường. Không dùng một group mapping mới nhỏ hơn để suy rằng quyền rộng cũ đã bị thu hồi.

Cấu hình RBAC, claims scopes và default policy được mô tả tại [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

## 9. Đưa cấu hình qua đúng nguồn triển khai

Nếu Argo CD do Helm, Kustomize hoặc operator quản lý, sửa nguồn tạo `argocd-cm`, `argocd-rbac-cm` và tham chiếu Secret. Đọc kết quả render trước khi áp dụng.

Một hồ sơ thay đổi nên có:

```text
Phương án đã chọn: trực tiếp hoặc qua Dex
URL bên ngoài và callback đã đăng ký:
Issuer/client ID/allowed audience tương ứng:
Secret name/key và owner cung cấp:
Group/claim dùng để phân quyền:
Nguồn cấu hình và phiên bản:
Tài khoản lab cho phép và từ chối:
Đường quản trị phục hồi:
```

Không ghi giá trị client secret vào hồ sơ.

### Không thay mọi lớp cùng lúc nếu không cần

Đổi ingress hostname, IdP client, connector và policy admin trong một lần khiến việc xác định nguyên nhân khó hơn. Với rollout có kiểm soát, thiết lập URL/registration ổn định, kiểm chứng đăng nhập rồi mở quyền theo nhu cầu đã review.

Xác minh workload đã nạp cấu hình theo cơ chế của phiên bản/cách cài đặt. Nếu thay tham số cần rollout, làm theo hướng dẫn triển khai tương ứng; không coi mọi lỗi đăng nhập đều cần restart toàn bộ Argo CD.

### Giữ đường quản trị phục hồi cho tới khi kiểm chứng đủ

Đừng tắt hoặc thu hồi đường đăng nhập quản trị đang dùng trước khi xác nhận một danh tính quản trị thay thế và cách khôi phục cấu hình hoạt động.

Sau khi SSO và mô hình vận hành ổn định, quyết định vòng đời tài khoản khẩn cấp theo chính sách tổ chức. SSO thành công với một tài khoản chỉ đọc chưa chứng minh đường quản trị thay thế đã sẵn sàng.

## 10. Lab: kiểm chứng một phương án từ đăng nhập tới quyền đọc

Chuẩn bị instance riêng cho lab, HTTPS/hostname đã hoạt động, một project `sso-lab` có Application mẫu và hai tài khoản thử được quản trị danh tính cho phép sử dụng.

- Tài khoản A thuộc group đọc lab.
- Tài khoản B được phép xác thực nhưng không có group cấp quyền đọc lab.
- Với connector lọc chặt chỉ cho một team, có thể cần tài khoản C ngoài điều kiện connector để kiểm tra từ chối ngay tại lớp xác thực.

Không thử bằng tài khoản cá nhân ngoài phạm vi được chuẩn bị hoặc mở group admin chỉ để làm bài đi tiếp.

### 10.1. Chốt nhánh và callback

Chọn OIDC trực tiếp hoặc Dex connector theo hạ tầng lab. Đăng ký client đúng loại và callback đúng nhánh. Xác nhận issuer/discovery hoặc cấu hình connector trước khi đổi Argo CD.

Ghi tên client, URL và callback, không ghi client secret. Nếu client do nhóm IdP quản lý, dùng thông tin registration thực tế được cung cấp.

### 10.2. Cấp secret và áp dụng cấu hình

Cấp Secret qua cơ chế lab đã chốt. Đọc metadata/key tồn tại bằng mẫu kiểm tra ở phần trước.

Đưa cấu hình SSO và RBAC lab vào nguồn đúng chủ sở hữu, review manifest render và áp dụng. Nếu instance có cấu hình SSO cũ, xử lý nó như một thay đổi phương án có kế hoạch, không giữ nguyên hai mẫu chỉ vì chưa chắc mẫu nào sẽ được dùng.

### 10.3. Kiểm tra web login bằng tài khoản A

Dùng phiên trình duyệt riêng để tránh nhầm với phiên admin có sẵn. Đi từ URL Argo CD, chọn phương án SSO và theo dõi domain/đường callback.

Sau đăng nhập, xác minh:

| Kiểm tra | Bằng chứng |
|---|---|
| Danh tính đúng | Tên/subject hoặc thông tin người dùng phù hợp |
| Group mong muốn | Claim/group thực tế mà hệ thống cho xem an toàn |
| Quyền đọc | Nhìn được Application trong project sso-lab |
| Quyền thay đổi | Chưa có quyền sync/update từ role đọc lab |
| Đúng bản cài | Hostname, endpoint và môi trường đang dùng |

Không coi hình đại diện hoặc email đúng là bằng chứng group mapping đã hoạt động.

### 10.4. Kiểm tra CLI SSO

Trong một phiên shell không bị token automation khác ghi đè:

```bash
argocd login argocd.example.com --sso --name lab-sso-reader
argocd --argocd-context lab-sso-reader account get-user-info
argocd --argocd-context lab-sso-reader account can-i get applications sso-lab/sso-demo
argocd --argocd-context lab-sso-reader account can-i sync applications sso-lab/sso-demo
```

CLI có tùy chọn SSO, mở trình duyệt và cổng callback cục bộ theo phiên bản. [argocd login](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_login/).

Nếu proxy yêu cầu gRPC-Web hoặc subpath, thêm cấu hình phù hợp với ingress thật. Đây là vấn đề transport khác với việc provider có chấp nhận danh tính không.

Kết quả mong muốn của role đọc là get được phép và sync không được role đó cấp; nếu kết quả khác, đọc tổng quyền hiệu lực. Không dùng lệnh sync thật để kiểm tra quyền từ chối.

### 10.5. Kiểm tra tài khoản B và điều kiện connector

Đăng xuất/đổi sang phiên độc lập rồi đăng nhập B. Xác minh B có thể xác thực theo thiết kế nhưng không nhận quyền đọc lab từ group A.

Nếu B vẫn đọc được, kiểm tra default/global/project policy và claims thật. Nếu B bị chặn ngay ở IdP hoặc connector, ghi nhận đó là từ chối ở lớp xác thực; chưa thể dùng kết quả ấy để kết luận RBAC ứng dụng đã đúng.

Với tài khoản C dùng thử lọc connector, xác minh lỗi đúng lớp và không mở rộng điều kiện tổ chức/team để “sửa” một kết quả từ chối có chủ đích.

### 10.6. Lưu kết quả không chứa credential

```text
Phương án và phiên bản:
URL/callback/client đăng ký:
Tài khoản A: group, get, sync:
Tài khoản B: xác thực, quyền đọc:
Điều kiện connector đã thử:
CLI/web có cùng danh tính và quyền phù hợp:
Đường phục hồi đã xác minh:
Các điểm chưa được bao phủ:
```

Không lưu access token, ID token, authorization code hoặc client secret vào bài báo cáo. Khi chụp log/URL lỗi, loại dữ liệu credential hoặc tham số nhạy cảm trước khi chia sẻ.

## 11. Session, membership và logout cần được vận hành riêng

SSO không làm mọi trạng thái tài khoản được đồng bộ tức thì giữa IdP, Dex, Argo CD và những phiên đã phát hành.

Khi bỏ một người khỏi group, kiểm thử theo cơ chế thực tế: nhóm cập nhật ở đâu, token/session nào còn hiệu lực và khi nào claims được nạp lại. Hành vi có thể khác theo provider/connector và phiên bản.

### Không dùng một lần logout làm bằng chứng thu hồi mọi phiên

Phân biệt logout cục bộ CLI/browser, xử lý session ở Argo CD và session upstream tại IdP. Nếu có logout URL hoặc cơ chế revocation server-side, kiểm chứng nó theo cấu hình/phiên bản.

Khi server không thể truy cập, một công cụ có thể chỉ hoàn tất phần logout cục bộ. Vì vậy quy trình offboarding phải có bằng chứng phù hợp, không chỉ thông báo “đã logout” trên một máy.

### Dex và direct OIDC có thể khác cách refresh

Không chép một tùy chọn refresh ở `oidc.config` rồi kỳ vọng nó tác động giống hệt web flow qua Dex. Token lifetime, refresh và thời điểm cập nhật group cần được xác minh trên đường đã chọn.

Mục tiêu vận hành là biết người dùng cần đăng nhập lại khi nào, quyền mới có hiệu lực ra sao và cách xử lý phiên còn hiệu lực khi tài khoản bị thu hồi.

## 12. Điều tra lỗi theo vị trí trong luồng

| Quan sát | Kiểm tra đầu tiên |
|---|---|
| Không thấy lựa chọn SSO như dự kiến | ConfigMap live, cấu hình đã nạp, phương án đang được chọn |
| redirect_uri mismatch | Callback request so với registration, scheme/host/path |
| Không tải được discovery | Issuer, DNS/route/proxy và trust TLS từ thành phần thực thi |
| invalid client hoặc lỗi đổi code | Client ID, secret reference/value và loại client đã đăng ký |
| Issuer/audience không hợp lệ | Registration và token dành cho client nào, không mở cờ bỏ kiểm tra |
| Web login được nhưng không thấy app | Claims/group, default/global/project RBAC và phạm vi object |
| Có email đúng nhưng không có group | Mapper/scopes/ID token hoặc UserInfo theo provider |
| Dex không trả team/group mong muốn | Connector, org/team, quyền membership và format claim |
| Web được, CLI lỗi callback | Client CLI, callback cục bộ và yêu cầu provider |
| CLI lỗi transport qua proxy | gRPC-Web/subpath/TLS của đường CLI |
| Quyền không đổi ngay sau sửa membership | Phiên/token/claim refresh và cơ chế connector |
| Sửa live rồi cấu hình quay về | Nguồn Helm/Kustomize/operator/GitOps đang sở hữu cấu hình |

### Kiểm tra TLS đúng trust chain

Nếu IdP dùng CA riêng, cấu hình trust phù hợp, ví dụ cơ chế root CA được provider integration/phiên bản hỗ trợ. Đừng biến việc bỏ xác minh certificate thành cấu hình vận hành lâu dài để né lỗi trust.

Cần kiểm tra cả trust tới URL Argo CD mà người dùng/CLI truy cập và trust từ server/Dex tới upstream. Hai đường này không nhất thiết dùng cùng chứng chỉ.

### Thu thập log đủ ngữ cảnh

Ghi thời điểm, thành phần, endpoint không chứa credential, loại lỗi và bước của flow. Log server và Dex cần được đối chiếu cùng khoảng thời gian khi đi qua nhánh Dex.

Tránh tăng log rồi chia sẻ nguyên payload token. Một lỗi callback thường được giải thích bằng URL/path và registration; không cần bearer token thật để người khác review.

## 13. Thay đổi và phục hồi cấu hình SSO

Có ba phần trạng thái cần phối hợp:

| Phần | Ví dụ thay đổi |
|---|---|
| IdP registration | Callback, client type, client secret, claims mapper |
| Argo CD/Dex config | URL, issuer, connector, secret reference, trust CA |
| RBAC | Scope xét claims, group mapping, default/global/project policy |

Phục hồi một commit Argo CD chưa chắc phục hồi secret hoặc client registration đã đổi tại IdP. Ghi rõ phần nào cần đảo, phần nào vẫn còn hiệu lực và ai có trách nhiệm ở từng hệ thống.

### Rotation client secret

Chuẩn bị secret mới theo khả năng provider, cập nhật đường cung cấp secret, xác minh cấu hình được nạp và thử đăng nhập mới. Chỉ thu hồi secret cũ khi điều kiện chuyển tiếp của provider và kế hoạch đã đáp ứng.

Đừng dùng một phiên đang còn sống làm kiểm chứng duy nhất; phiên đó có thể không đi lại bước đổi authorization code bằng secret mới.

### Đổi phương án OIDC trực tiếp sang Dex hoặc ngược lại

Đây là đổi đường tin cậy danh tính. Cần kiểm tra callback/client, subject/group format, thời hạn phiên, đường CLI và RBAC nhận danh tính mới.

Một người có cùng email ở hai đường chưa tự là cùng object quyền theo mọi policy. Kiểm tra mapping thật trước khi bỏ phương án cũ và đường quản trị phục hồi.

## 14. Kết quả cần đạt

Bạn cần chọn được đường OIDC trực tiếp hoặc Dex theo nhu cầu triển khai, đăng ký đúng callback, cung cấp secret qua tham chiếu và đọc được claims mà RBAC thực sự dùng.

Một tích hợp đạt yêu cầu cần có bằng chứng đăng nhập đúng danh tính, quyền cần giữ hoạt động và quyền ngoài phạm vi bị từ chối. Khi URL, trust, session và nguồn cấu hình đều có owner rõ ràng, SSO trở thành một phần vận hành có thể kiểm chứng của hệ thống GitOps.