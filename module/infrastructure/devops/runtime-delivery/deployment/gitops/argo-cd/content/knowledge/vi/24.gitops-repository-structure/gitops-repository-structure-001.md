# Lựa chọn kho mã ứng dụng và kho cấu hình triển khai theo trách nhiệm

Một thay đổi logic nghiệp vụ, một lần tăng tài nguyên và một lần cho phép phiên bản mới vào production có thể do ba người khác nhau chịu trách nhiệm. Cấu trúc repository GitOps cần thể hiện được sự khác biệt đó. Chọn một hay nhiều repository chỉ có ý nghĩa khi ta biết ai được thay đổi nội dung nào, ai phê duyệt và hệ thống nào đọc nội dung ấy để triển khai.

Trong Argo CD, Git chứa trạng thái mong muốn của tài nguyên Kubernetes. Repository chứa mã ứng dụng có thể là đầu vào cho quá trình build, nhưng không mặc nhiên là nơi quyết định trạng thái của production. Bài này hướng dẫn chọn ranh giới repository theo trách nhiệm, nối hai phía bằng artifact và lịch sử phát hành, rồi thực hành một luồng tách source khỏi cấu hình.

## 1. Ba loại dữ liệu cần phân biệt

| Loại | Trả lời câu hỏi nào? | Ví dụ | Hệ thống sử dụng chính |
| --- | --- | --- | --- |
| Mã ứng dụng | Chương trình hoạt động như thế nào? | Source code, tests, Dockerfile | CI/build system |
| Artifact phát hành | Chính xác sản phẩm nào đã được tạo? | Container image theo digest, Helm chart theo version | Registry, công cụ triển khai |
| Cấu hình triển khai | Chạy artifact nào, ở đâu, với tham số nào? | Deployment, values, overlay, Application | Argo CD và Kubernetes |

Một commit mã nguồn có thể chưa được build. Một image đã build có thể chưa được cho phép vào production. Một thay đổi timeout hay resource request có thể cần triển khai lại cấu hình nhưng không cần build image mới.

Luồng thường dùng:

```mermaid
flowchart LR
    S[Repository mã ứng dụng] --> T[CI kiểm thử và build]
    T --> I[Registry chứa artifact]
    T --> P[PR vào repository cấu hình]
    I --> P
    P --> R[Review và merge]
    R --> A[Argo CD đọc desired state]
    A --> K[Kubernetes cluster]
    I --> K
```

Mũi tên từ registry tới cluster thể hiện nơi cluster lấy image. Argo CD không cần tải toàn bộ image rồi chuyển cho cluster. Với luồng này, CI tạo artifact và đề xuất thay đổi desired state; Argo CD đối soát tài nguyên từ cấu hình đã được chấp nhận. Xem [Automation from CI Pipelines](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/).

## 2. Bắt đầu bằng trách nhiệm, rồi mới đặt tên repository

### 2.1. Xác định chủ sở hữu cho từng quyết định

Một cách phân công tham khảo:

| Nội dung thay đổi | Người đề xuất thường gặp | Người phê duyệt cần tham gia | Nơi lưu phù hợp |
| --- | --- | --- | --- |
| Logic, tests, dependency ứng dụng | Nhóm phát triển | Chủ sở hữu ứng dụng | Repository source |
| Cách build và công bố image | Nhóm phát triển/nền tảng | Chủ sở hữu chuỗi build | Source hoặc repository build dùng chung |
| Chọn image cho dev | CI hoặc nhóm phát triển | Theo chính sách dev | Cấu hình môi trường dev |
| Chọn image cho production | Bot phát hành hoặc nhóm phát triển | Người có trách nhiệm phát hành | Cấu hình production |
| Timeout, replicas, requests/limits | Nhóm ứng dụng/vận hành | Chủ sở hữu dịch vụ và môi trường | Cấu hình triển khai |
| Destination, project, quyền deploy | Nhóm nền tảng | Chủ sở hữu nền tảng | Cấu hình điều khiển Argo CD được bảo vệ |
| Cluster-wide policy, CRD, ingress controller | Nhóm nền tảng | Chủ sở hữu cluster | Repository nền tảng |
| Giá trị bí mật | Hệ thống quản lý bí mật | Chủ sở hữu bí mật và truy cập | Kho bí mật, không phải plaintext Git |

Đây là mô hình để thảo luận, không phải quy định rằng lập trình viên không được sửa manifest. Nhóm phát triển có thể sở hữu cả manifest của dịch vụ. Điểm cần tách rõ là **quyền đề xuất thay đổi ứng dụng** và **quyền cho phép thay đổi chạy trong một môi trường cụ thể**.

Với mỗi thư mục dự định tạo, hãy trả lời:

1. Ai phải review thay đổi ở đây?
2. Thay đổi đã merge có thể tác động môi trường nào?
3. Pipeline/controller nào có quyền ghi hoặc triển khai nó?
4. Nếu người có quyền sửa nội dung này mắc lỗi, phạm vi ảnh hưởng là gì?
5. Khi rollback, cần quay phần mã, artifact hay cấu hình nào?

Nếu hai nhóm nội dung có câu trả lời rất khác nhau, đó là tín hiệu nên có ranh giới quyền và review rõ hơn; một repository riêng là một lựa chọn để tạo ranh giới ấy.

### 2.2. Vì sao thường tách source và cấu hình?

Argo CD khuyến nghị tách repository cấu hình khỏi source để giảm việc build khi chỉ sửa manifest, làm lịch sử triển khai dễ đọc, hỗ trợ sản phẩm ghép từ nhiều nguồn và phân tách quyền truy cập. Tách nguồn còn giúp tránh một số vòng lặp CI do bot ghi manifest vào chính repository kích hoạt build. Xem [Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/#separating-config-vs-source-code-repositories).

Tách repository không tự động giải quyết toàn bộ các vấn đề đó. Nếu bot vẫn có quyền ghi thẳng vào production, hoặc cấu hình deploy gọi dependency từ một nhánh không được kiểm soát, ranh giới mới có thể chỉ tồn tại về tên gọi.

## 3. Các phương án và khi nào phù hợp

### 3.1. Chung repository, tách thư mục

```text
shop-api/
├── src/
├── tests/
├── Dockerfile
└── deploy/
    ├── base/
    └── overlays/
        ├── dev/
        └── prod/
```

Phù hợp khi nhóm nhỏ, quyền phát triển và quyền phát hành tương đối thống nhất, ứng dụng đơn giản và cần thay source/manifest trong cùng một PR. Argo CD chỉ trỏ tới path deploy cụ thể.

Đổi lại, phải thiết kế pipeline để việc cập nhật cấu hình không kích hoạt build không cần thiết, đồng thời bảo vệ thay đổi ảnh hưởng production. Một commit có cả code lẫn manifest chỉ làm thay đổi Git trở nên nguyên tử; build, publish và deploy vẫn là các bước có thể thành công hoặc thất bại độc lập.

Đừng để Argo CD quét root repository chứa tests, tài liệu và nhiều loại YAML. Chọn path đầu ra triển khai hẹp, có cấu trúc rõ ràng.

### 3.2. Source riêng, cấu hình theo nhóm hoặc sản phẩm

```text
shop-api/                 # source của một dịch vụ
payment-worker/           # source của dịch vụ khác
commerce-deploy/          # desired state của sản phẩm commerce
```

Phù hợp khi một nhóm chịu trách nhiệm nhiều dịch vụ, muốn có một lịch sử cấu hình phát hành theo môi trường, trong khi mỗi dịch vụ có chu kỳ build riêng. CI của từng dịch vụ chỉ tạo đề xuất cập nhật phần cấu hình thuộc dịch vụ đó.

Đây là lựa chọn khởi đầu hợp lý cho nhiều đội: đủ rõ về trách nhiệm mà không tạo một repository cấu hình cho từng đối tượng nhỏ. Cần quản lý conflict, review và ảnh hưởng của base dùng chung vì một repository có thể chứa nhiều môi trường.

### 3.3. Cấu hình tách theo môi trường hoặc miền tin cậy

```text
commerce-deploy-nonprod/
commerce-deploy-prod/
```

Phù hợp khi production phải có quyền đọc/ghi, credential, reviewer hoặc vòng phê duyệt khác hẳn non-production. CI thông thường có thể tạo PR vào nonprod, còn production dùng bot hoặc người có phạm vi quyền riêng.

Chi phí là promotion qua nhiều repository, nhiều kết nối và khả năng cấu trúc diverge. Cần công cụ tạo PR và kiểm tra nhất quán; tránh copy cả cây thư mục rồi hy vọng mọi bản sao luôn giống nhau.

Tách mỗi môi trường thành repository riêng không bắt buộc cho mọi hệ thống. Chọn nó khi có yêu cầu sở hữu/quyền đủ cụ thể để bù chi phí vận hành.

### 3.4. Một repository GitOps lớn cho toàn tổ chức

```text
fleet-config/
├── teams/
│   ├── commerce/
│   └── analytics/
├── environments/
└── clusters/
```

Phù hợp khi nhiều đội chia sẻ mô hình quyền, công cụ kiểm tra và quy trình review đủ mạnh; thay đổi liên dịch vụ cần được nhìn thấy cùng nhau. Nó giúp tìm kiếm và chuẩn hóa, nhưng tăng lượng thay đổi, conflict và ảnh hưởng của lỗi ở thành phần dùng chung.

Thư mục của một team trong monorepo không tự tạo vùng cách ly quyền. Đặc biệt cần bảo vệ các file Application, ApplicationSet, AppProject và pipeline quản trị. Khi các nhóm không thể tin cậy lẫn nhau ở mức cần thiết, tách repository hoặc phạm vi quản lý có thể phù hợp hơn việc chỉ thêm thư mục.

### 3.5. Hai trục lựa chọn độc lập

“Monorepo hay nhiều repo” và “source có chung repo với desired state không” là hai câu hỏi khác nhau.

| Source | Cấu hình triển khai | Mô hình có thể dùng |
| --- | --- | --- |
| Một source monorepo | Một config repo riêng | Nhiều dịch vụ build chung hệ thống, desired state được review riêng |
| Nhiều source repo | Một config repo theo sản phẩm | Ghép các artifact đã build thành cấu hình sản phẩm |
| Nhiều source repo | Nhiều config repo theo team | Quyền và chu kỳ phát hành phân tán |
| Source và deploy chung | Một hoặc nhiều repo ứng dụng | Mỗi repo ứng dụng phải tự bảo vệ phần triển khai của nó |

Không có quy tắc “mỗi service phải có đúng hai repo”. Đơn vị tách nên đi theo quyền sở hữu, mức tin cậy và cách phối hợp phát hành.

## 4. Ranh giới quyền nằm ở đâu?

### 4.1. Path là lựa chọn nội dung, không phải toàn bộ cơ chế phân quyền

Application chọn `repoURL`, `targetRevision` và `path` để render tài nguyên. AppProject có thể hạn chế repository nguồn, destination và loại tài nguyên được triển khai. Danh sách `sourceRepos` kiểm soát URL repository, không phải một bảng ACL theo thư mục trong repository đó. Xem [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Vì vậy, câu “Application dev chỉ trỏ tới `overlays/dev`, nên người có quyền ghi repository chắc chắn không thể ảnh hưởng production” chưa đủ cơ sở. Còn phải xét quyền sửa file prod, base dùng chung, pipeline, Application và nguồn của Application cha.

Người không có quyền `sync` trong Argo CD vẫn có thể gián tiếp gây triển khai nếu họ được phép thay desired state mà một Application auto-sync đang theo dõi. Quyền Git và quyền Argo CD phải được xem cùng nhau.

### 4.2. Review bắt buộc cần cơ chế thực thi

Nếu dùng GitHub, `CODEOWNERS` có thể chỉ định reviewer cho từng vùng. Ví dụ cho một repository cấu hình giả định:

```text
# Các team minh họa phải được thay bằng team có quyền hợp lệ.
*                                      @example/platform
/apps/shop-api/                         @example/shop-team
/apps/shop-api/overlays/prod/            @example/release-team
/bootstrap/                             @example/platform
/.github/CODEOWNERS                     @example/platform
```

Pattern cụ thể phía sau có thể ghi đè pattern phía trước. Đây là ví dụ điều hướng review, không phải cơ chế tự cấm ghi theo path. Nếu thay đổi base ảnh hưởng prod nhưng chỉ yêu cầu shop-team review, quy trình còn thiếu một lớp kiểm soát.

Trên GitHub, muốn bắt buộc phê duyệt của code owner phải cấu hình yêu cầu review phù hợp và bảo vệ branch/ruleset; chỉ thêm file CODEOWNERS chưa làm mọi merge bị chặn. Bảo vệ cả file ownership và các đường bypass theo chính sách tổ chức. Xem [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners) và [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

Với nhà cung cấp Git khác, dùng cơ chế tương đương đã kiểm tra trên hệ thống đó. Không giả định một file CODEOWNERS có cùng hành vi ở mọi nơi.

### 4.3. Nguồn phụ cũng là một phần của ranh giới tin cậy

Một overlay được phép có thể tham chiếu remote base hoặc chart dependency từ nguồn khác. Repository allow-list của Argo CD không phải danh sách tự động bao phủ mọi repository mà công cụ render có thể theo tới. Kiểm tra cả dependencies, credential và đường truy cập mạng cần thiết. Xem [Security: remote bases and Helm dependencies](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#remote-bases-and-helm-chart-dependencies).

Tương tự, việc cho phép sửa AppProject hay một Application có quyền deploy vào namespace chứa Argo CD có thể mang ý nghĩa quản trị lớn. Nên giữ phần bootstrap và chính sách nền tảng trong luồng bảo vệ riêng, dù về mặt thư mục nó có thể nằm cùng một repository.

## 5. Một cấu trúc tham khảo theo nhóm sở hữu

Repository mã ứng dụng:

```text
shop-api/
├── src/
├── tests/
├── Dockerfile
├── version.txt
└── .ci/                  # quy trình kiểm thử/build của nền tảng đã chọn
```

Repository cấu hình:

```text
commerce-deploy/
├── apps/
│   └── shop-api/
│       ├── base/
│       └── overlays/
│           ├── dev/
│           └── prod/
├── bootstrap/            # Application và AppProject trong ví dụ lab
└── .github/
    └── CODEOWNERS
```

Repository nền tảng nếu có trách nhiệm riêng:

```text
platform-config/
├── argocd/
├── cluster-addons/
└── policies/
```

Các cây này là mẫu để lựa chọn. Không cần tạo file CI trống hoặc repository nền tảng riêng chỉ để giống sơ đồ. Với hệ thống thật, hãy chỉ ra chính xác ai sở hữu các file có thể tạo/sửa Application và ai sở hữu cấu hình workload.

Phần dùng chung nên giảm lặp cấu trúc, nhưng cần làm rõ phạm vi ảnh hưởng. Đổi base có thể tác động mọi overlay theo cùng revision. Nếu muốn nâng dev trước prod, lựa chọn artifact theo môi trường phải nằm ở lớp cho phép hai nơi thay đổi độc lập, hoặc các Application phải theo các snapshot khác nhau có kiểm soát.

Một lỗi thiết kế phổ biến là đặt image version duy nhất trong base, để cả dev/prod theo nhánh chính, rồi mong rằng chỉ dev được nâng sau khi merge thay đổi image. GitOps sẽ làm đúng những gì nguồn đã mô tả: cả hai desired state cùng thay đổi.

## 6. Giao kèo giữa CI và repository cấu hình

### 6.1. Tạo artifact một lần, promotion cùng artifact

CI nên công bố kết quả có thể nhận diện rõ: source commit, địa chỉ image, digest, kết quả kiểm thử và liên kết build. Với image, digest chỉ định nội dung cụ thể; tag có thể bị gán lại tùy chính sách registry. Xem [Container images của Kubernetes](https://kubernetes.io/docs/concepts/containers/images/).

Một đoạn Deployment của workload thật có thể dùng dạng:

```yaml
containers:
  - name: shop-api
    image: registry.example.com/commerce/shop-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
```

Đây là mẫu biểu diễn, phải thay bằng digest thật của image đã công bố. Không chép placeholder vào cluster. Ghim digest cũng không tự chứng minh image đã được kiểm thử hoặc đáng tin; điều đó cần bằng chứng của chuỗi build/phê duyệt.

Nếu muốn kiểm chứng “artifact đã qua dev được đưa sang prod”, dùng lại cùng digest. Build lại source commit cho production có thể tạo nội dung khác do dependency, base image hoặc môi trường build thay đổi.

### 6.2. Thay đổi tự động nên có phạm vi hẹp

Một giao kèo đề xuất:

```text
Đầu vào CI:
  source repository + commit được kiểm thử

Đầu ra build:
  artifact reference bất biến + bằng chứng kiểm thử/build

Thay đổi CI đề xuất:
  PR chỉ cập nhật artifact và metadata truy vết của ứng dụng/môi trường được phép

Điều kiện merge:
  kiểm tra cấu hình + review đúng người + chính sách môi trường

Sau merge:
  Argo CD đọc desired state mới; sync theo chính sách của Application
```

Bot build không cần quyền quản trị cluster để thực hiện phần đề xuất này. Nếu hệ thống dùng auto-sync, CI không cần gọi API Argo CD chỉ để kích hoạt mỗi lần deploy. Nếu quy trình có bước sync thủ công/automation riêng, cấp quyền đúng thao tác và môi trường cần thiết.

Không cho mã từ PR không tin cậy sử dụng credential ghi production. Tách job kiểm thử PR khỏi job có quyền công bố artifact hoặc tạo đề xuất phát hành, theo cơ chế bảo vệ của nền tảng CI đang dùng.

### 6.3. Tránh race và vòng lặp

Một bot cập nhật cấu hình cần xử lý các tình huống sau:

- Branch đích đã có commit mới: rebase/merge và kiểm tra lại diff, không force-push đè thay đổi khác.
- Hai build hoàn tất ngược thứ tự: không tự hạ phiên bản chỉ vì build cũ xong sau; áp dụng chính sách chọn release rõ ràng.
- Đã có PR cùng artifact: cập nhật hoặc tái sử dụng đề xuất theo khóa nhận diện, tránh tạo hàng loạt PR trùng.
- Thay đổi cấu hình kích hoạt pipeline: pipeline config nên kiểm tra/render, không mặc định build lại ứng dụng rồi lại ghi config.
- Không có diff: kết thúc mà không tạo commit rỗng để kích hoạt một vòng mới.

Path filter của CI giúp giảm công việc và vòng lặp, nhưng không phải cơ chế phân quyền nội dung repository. Cần kiểm tra chính sách ghi và merge một cách độc lập.

## 7. Lab: chứng minh source và desired state có vòng đời riêng

### 7.1. Mục tiêu và điều kiện

Lab dùng hai repository và một ConfigMap làm hồ sơ phiên bản. Nó chứng minh repository nào được Argo CD theo dõi, cách promotion một thay đổi giữa hai môi trường và cách sửa cấu hình mà không cần thay source.

Lab không build image, không chạy Pod và không xác nhận một bản phát hành ứng dụng đã đạt chất lượng production. Các tên `dev`/`prod` bên dưới đều là **namespace thử nghiệm** trong một cluster lab. Trường `artifactRef` chứa mã hồ sơ giả lập `lab-record-v1`, không phải image reference để cluster tải.

Cần chuẩn bị:

- Hai repository Git riêng đã tạo, có branch `main` và quy trình review phù hợp cho lab.
- `shop-api`: repository source, URL minh họa `https://git.example.com/commerce/shop-api.git`.
- `commerce-deploy`: repository cấu hình, URL minh họa `https://git.example.com/commerce/commerce-deploy.git`.
- Argo CD cài trong namespace `argocd` của cluster lab.
- Kubernetes context `gitops-lab` trỏ đúng cluster đó; Argo CD CLI context là `lab-control`.
- Argo CD đọc được repository cấu hình; bài không yêu cầu Argo CD đọc repository source.

Thay URL/context minh họa bằng giá trị thật. Dùng tên tài nguyên chưa thuộc ứng dụng khác và không thực hành trên production.

Các lệnh dùng PowerShell. `kubectl --context` chọn Kubernetes context; `argocd --argocd-context` chọn kết nối CLI Argo CD.

### 7.2. Tạo một commit source làm mốc S1

Clone hai repository vào thư mục làm lab của bạn:

```powershell
git clone https://git.example.com/commerce/shop-api.git
git clone https://git.example.com/commerce/commerce-deploy.git
```

Trong source repository `shop-api`, tạo file `src/message.txt`:

```text
hello from source version 1
```

Commit, review và merge file này theo quy trình source repository. Nó là dữ liệu nguồn tối thiểu dùng làm mốc quan sát, không phải ứng dụng hoàn chỉnh.

Lấy SHA của commit đã merge trên remote:

```powershell
git -C shop-api fetch origin
git -C shop-api rev-parse origin/main
```

Gọi SHA đầy đủ này là `S1`. Nếu quy trình merge có squash/rebase, dùng SHA sau merge đã xác nhận; không lấy nhầm SHA tạm trên feature branch rồi mô tả nó là commit source đã phát hành.

### 7.3. Tạo desired state trong repository cấu hình

Trong `commerce-deploy`, tạo:

```text
apps/shop-api/
├── base/
│   ├── kustomization.yaml
│   └── release-record.yaml
└── overlays/
    ├── dev/
    │   ├── kustomization.yaml
    │   └── environment-patch.yaml
    └── prod/
        ├── kustomization.yaml
        └── environment-patch.yaml
```

`apps/shop-api/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - release-record.yaml
```

`apps/shop-api/base/release-record.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-release-record
  labels:
    learning.example.com/lab: repo-boundary
data:
  application: shop-api
  sourceRepository: https://git.example.com/commerce/shop-api.git
  sourceCommit: REPLACE_WITH_SOURCE_COMMIT_S1
  artifactRef: lab-record-v1
  message: hello from source version 1
  environment: unset
  requestTimeout: "3s"
```

Thay `sourceRepository` bằng URL thật và `sourceCommit` bằng SHA `S1`. Các trường này là dữ liệu truy vết; Argo CD không tự build, clone hay đồng bộ repository chỉ vì URL của nó xuất hiện trong ConfigMap.

`apps/shop-api/overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: environment-patch.yaml
```

`apps/shop-api/overlays/dev/environment-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-release-record
data:
  environment: dev
  requestTimeout: "3s"
```

`apps/shop-api/overlays/prod/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: environment-patch.yaml
```

`apps/shop-api/overlays/prod/environment-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-release-record
data:
  environment: prod
  requestTimeout: "10s"
```

Không đặt namespace trong base/overlay ở lab này; namespace đích do Application chỉ định và sẽ được chuẩn bị riêng. Mỗi overlay render ra một ConfigMap. Argo CD hỗ trợ nhận diện Kustomize từ `kustomization.yaml`; xem [Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Ở thư mục `commerce-deploy`, xem đầu ra cục bộ:

```powershell
kubectl kustomize apps/shop-api/overlays/dev
kubectl kustomize apps/shop-api/overlays/prod
```

Kiểm tra đúng source SHA `S1`, `artifactRef=lab-record-v1`, environment khác nhau và timeout lần lượt `3s`/`10s`. Không còn `environment: unset`. Đây là render cục bộ, chưa triển khai lên cluster.

### 7.4. Thêm cấu hình điều khiển được review riêng

Tạo `bootstrap/repo-boundary-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: repo-boundary
  namespace: argocd
spec:
  description: Lab source va deploy repository rieng
  sourceRepos:
    - https://git.example.com/commerce/commerce-deploy.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: repo-boundary-dev
    - server: https://kubernetes.default.svc
      namespace: repo-boundary-prod
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

`https://kubernetes.default.svc` chọn cluster chứa Argo CD trong lab này. Nếu dùng cluster từ xa, thay bằng địa chỉ đã đăng ký và kiểm tra quyền/kết nối tương ứng.

Tạo `bootstrap/shop-api-dev.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: repo-boundary-shop-dev
  namespace: argocd
  labels:
    learning.example.com/lab: repo-boundary
spec:
  project: repo-boundary
  source:
    repoURL: https://git.example.com/commerce/commerce-deploy.git
    targetRevision: main
    path: apps/shop-api/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: repo-boundary-dev
  syncPolicy: {}
```

Tạo `bootstrap/shop-api-prod.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: repo-boundary-shop-prod
  namespace: argocd
  labels:
    learning.example.com/lab: repo-boundary
spec:
  project: repo-boundary
  source:
    repoURL: https://git.example.com/commerce/commerce-deploy.git
    targetRevision: main
    path: apps/shop-api/overlays/prod
  destination:
    server: https://kubernetes.default.svc
    namespace: repo-boundary-prod
  syncPolicy: {}
```

Thay cả ba repository URL bằng URL cấu hình thật. Project chỉ cho phép ConfigMap ở hai namespace lab; Application không được dùng để triển khai Namespace hay tạo Application khác.

Hai app theo branch cấu hình `main`, không theo branch source. `syncPolicy: {}` không bật automated sync, giúp quan sát diff trước mỗi lần đồng bộ. Theo dõi branch sẽ làm desired revision dịch chuyển khi branch có commit mới; ghim commit là lựa chọn khác khi cần cố định snapshot. Xem [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

Trong lab, file bootstrap được người vận hành review và apply riêng. Hai Application chỉ đọc overlay workload, không theo dõi `bootstrap/` và không quét root. Nếu hệ thống thật có Application cha quản lý bootstrap, phải bảo vệ chính nguồn của Application cha đó.

Commit, review, merge và push đầy đủ cấu hình. Gọi SHA cấu hình đầu tiên này là `C1`. Không cần chèn SHA `C1` vào chính file đang tạo commit; dữ liệu `sourceCommit` trong ConfigMap đang ghi `S1`, thuộc repository source khác.

### 7.5. Bootstrap trên cluster lab

Xác nhận context trước khi tạo tài nguyên:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab -n argocd get applications.argoproj.io
```

Kiểm tra các tên lab chưa thuộc bài khác rồi tạo namespace:

```powershell
kubectl --context gitops-lab create namespace repo-boundary-dev
kubectl --context gitops-lab create namespace repo-boundary-prod
```

Nếu namespace đã có, kiểm tra ownership và nội dung thay vì xóa để chạy lại lệnh mẫu. Project không cho phép Namespace nên không dùng Application trong bài để tạo chúng.

Từ thư mục `commerce-deploy`, áp dụng cấu hình bootstrap đã review:

```powershell
kubectl --context gitops-lab -n argocd apply -f bootstrap/repo-boundary-project.yaml
kubectl --context gitops-lab -n argocd apply -f bootstrap/shop-api-dev.yaml
kubectl --context gitops-lab -n argocd apply -f bootstrap/shop-api-prod.yaml
```

Với hệ thống đã có GitOps bootstrap, dùng luồng của Application cha thay cho việc tạo hai nguồn cùng sở hữu tài nguyên. Credential đọc repository riêng tư được cấu hình theo nền tảng; không đưa token vào manifest ví dụ hoặc ConfigMap.

Đọc Application live và xác nhận repository/path/destination đúng. Ví dụ dev:

```powershell
$devApp = kubectl --context gitops-lab -n argocd get application repo-boundary-shop-dev -o json | ConvertFrom-Json
[pscustomobject]@{
  Repository = $devApp.spec.source.repoURL
  TrackingRevision = $devApp.spec.source.targetRevision
  Path = $devApp.spec.source.path
  Namespace = $devApp.spec.destination.namespace
  Sync = $devApp.status.sync.status
  ObservedRevision = $devApp.status.sync.revision
}
```

Lặp lại với prod. Không app nào được trỏ tới source repo hoặc đọc path `bootstrap/`.

### 7.6. Sync cấu hình C1 và đọc kết quả

Giữ branch cấu hình ổn định trong lúc quan sát lab, lấy SHA `C1` thực tế sau merge:

```powershell
git fetch origin
git rev-parse origin/main
```

Làm mới và xem diff:

```powershell
argocd app get repo-boundary-shop-dev --refresh --argocd-context lab-control
argocd app diff repo-boundary-shop-dev --argocd-context lab-control
argocd app get repo-boundary-shop-prod --refresh --argocd-context lab-control
argocd app diff repo-boundary-shop-prod --argocd-context lab-control
```

Với namespace mới, diff chỉ được tạo ConfigMap `shop-release-record` tại đúng namespace. Khi có diff, lệnh diff có thể trả exit code khác 0 để báo khác biệt; đọc thông báo để phân biệt với lỗi truy cập/render.

Đặt biến bằng SHA `C1` thật đã kiểm tra rồi sync từng app:

```powershell
$configC1 = 'REPLACE_WITH_CONFIG_COMMIT_C1'
argocd app sync repo-boundary-shop-dev --revision $configC1 --argocd-context lab-control
argocd app wait repo-boundary-shop-dev --sync --timeout 120 --argocd-context lab-control
argocd app sync repo-boundary-shop-prod --revision $configC1 --argocd-context lab-control
argocd app wait repo-boundary-shop-prod --sync --timeout 120 --argocd-context lab-control
```

Dừng nếu biến còn placeholder hoặc nhánh đã thay đổi ngoài kế hoạch; đọc lại desired state và diff trước khi chọn revision được phép sync.

Kiểm chứng live:

```powershell
kubectl --context gitops-lab -n repo-boundary-dev get configmap shop-release-record -o jsonpath='{.data}'
kubectl --context gitops-lab -n repo-boundary-prod get configmap shop-release-record -o jsonpath='{.data}'
```

Hai bản ghi phải cùng ghi `sourceCommit=S1` và `artifactRef=lab-record-v1`, nhưng environment/timeout theo từng overlay. Sau refresh, cả hai Application cần `Synced` với revision cấu hình được xử lý là `C1`.

Lưu ý ba giá trị khác nhau:

| Giá trị | Ý nghĩa |
| --- | --- |
| `Application.spec.source.targetRevision = main` | Reference cấu hình được theo dõi |
| Revision resolve/observed `C1` | Commit repository cấu hình mà Argo CD so sánh/đồng bộ |
| `ConfigMap.data.sourceCommit = S1` | Metadata ghi nhận commit mã ứng dụng trong hồ sơ lab |

`S1` không tự trở thành revision của Application. Nhầm hai SHA này sẽ làm việc điều tra phát hành khó hơn, nhất là khi cấu hình thay đổi mà source không thay đổi.

## 8. Thực hành ba thay đổi có trách nhiệm khác nhau

### 8.1. Đổi source: không tự thay desired state cấu hình

Trong `shop-api`, đổi `src/message.txt` thành:

```text
hello from source version 2
```

Review, merge, push và ghi lại commit source mới `S2`. Chưa sửa `commerce-deploy`.

Refresh hai Application rồi đọc lại hai ConfigMap. Kết quả phải vẫn là hồ sơ `S1`/`lab-record-v1`, vì Argo CD đang theo repository cấu hình. Việc một source commit mới tồn tại không phải bằng chứng phiên bản đó đã được cho phép chạy ở bất kỳ môi trường nào.

Trong hệ thống thật, CI sẽ kiểm thử/build từ `S2`, công bố artifact và cung cấp digest. Lab bỏ qua build, chỉ tạo mã hồ sơ giả lập `lab-record-v2` cho bước tiếp theo.

### 8.2. Đề xuất đưa hồ sơ S2 vào dev

Trong `commerce-deploy`, sửa **chỉ** file `apps/shop-api/overlays/dev/environment-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-release-record
data:
  environment: dev
  requestTimeout: "3s"
  sourceCommit: REPLACE_WITH_SOURCE_COMMIT_S2
  artifactRef: lab-record-v2
  message: hello from source version 2
```

Thay placeholder bằng SHA `S2`. Không đổi source metadata của base, vì prod vẫn kế thừa hồ sơ v1 từ đó. Một PR dev nên thể hiện rõ source commit mới, mã hồ sơ/artifact mới và đường dẫn duy nhất bị thay đổi.

Render cả dev và prod, rồi kiểm tra diff Git trước khi commit:

```powershell
kubectl kustomize apps/shop-api/overlays/dev
kubectl kustomize apps/shop-api/overlays/prod
git diff -- apps/shop-api
```

Dev phải là `S2`/`lab-record-v2`; prod vẫn `S1`/`lab-record-v1`. Review, merge và push thay đổi cấu hình; gọi commit mới là `C2`.

Refresh/diff từng app. Dev cần có diff ba trường phiên bản trong ConfigMap. Prod không có diff tài nguyên nếu live state trước đó đúng. Vì hai app theo cùng repository và branch, **revision Git được quan sát của prod có thể chuyển sang C2 dù tài nguyên prod không đổi**. Đừng dùng một mình config SHA để kết luận artifact prod đã được nâng.

Sync riêng dev với SHA `C2` thật theo cùng cách ở bước trước, rồi đọc hai ConfigMap:

```text
dev:  sourceCommit=S2, artifactRef=lab-record-v2, environment=dev, timeout=3s
prod: sourceCommit=S1, artifactRef=lab-record-v1, environment=prod, timeout=10s
```

Đây là bằng chứng promotion dev có phạm vi đúng. Hai app có thể cùng `Synced` và cùng resolve config commit `C2`, trong khi dữ liệu hồ sơ phát hành của chúng khác nhau.

### 8.3. Promotion cùng hồ sơ vào prod

Sau khi chấp nhận kết quả dev, tạo PR riêng sửa `apps/shop-api/overlays/prod/environment-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-release-record
data:
  environment: prod
  requestTimeout: "10s"
  sourceCommit: REPLACE_WITH_SOURCE_COMMIT_S2
  artifactRef: lab-record-v2
  message: hello from source version 2
```

Dùng lại đúng SHA `S2` và hồ sơ `lab-record-v2` đã qua dev. Không copy nguyên patch dev khiến prod bị `environment=dev` hoặc timeout `3s`.

Review, merge, push thành commit `C3`, refresh/diff rồi sync prod với SHA cấu hình `C3` đã kiểm tra. Kết quả hai nơi cùng hồ sơ v2 nhưng cấu hình môi trường vẫn riêng. Với workload thật, dữ liệu phải ghi và triển khai đúng cùng digest đã được chấp nhận, không build lại một image khác ở bước promotion.

### 8.4. Thay cấu hình vận hành mà không thay source

Tạo PR chỉ đổi timeout của prod từ `10s` thành `15s` trong patch prod. Giữ nguyên `sourceCommit=S2` và `artifactRef=lab-record-v2`. Sau review/merge, config có commit mới `C4`; source không cần có commit mới và không cần build artifact mới chỉ để đổi dữ liệu này.

Render, diff và sync prod. ConfigMap prod phải chỉ đổi timeout. Lab chỉ chứng minh dữ liệu Kubernetes thay đổi; với ứng dụng thật, cách chương trình đọc lại ConfigMap hoặc cần restart phải được thiết kế riêng.

## 9. Hồ sơ truy vết và rollback

### 9.1. Ghi nhận cả source, artifact và cấu hình

Một bản ghi phát hành hữu ích có thể gồm:

| Trường | Ví dụ ký hiệu | Tác dụng |
| --- | --- | --- |
| Source repository + commit | `shop-api` tại `S2` | Truy ngược mã đã build |
| Artifact reference/digest | Digest image thực; lab dùng `lab-record-v2` | Nhận diện sản phẩm được chọn |
| Build/test evidence | Liên kết CI tương ứng | Kiểm tra artifact có đi qua quy trình yêu cầu |
| Config repository + commit | `commerce-deploy` tại `C3` | Tái dựng desired state phát hành |
| Application + destination | App prod, namespace/cluster cụ thể | Xác định nơi triển khai |
| Kết quả triển khai | Operation, observed revision và kiểm tra runtime | Phân biệt được chọn với đã chạy thành công |

Trong Git thật, thay ký hiệu bằng định danh đầy đủ và URL review/build. Không cần nhúng toàn bộ hồ sơ vào annotations hoặc ConfigMap nếu tổ chức đã có hệ thống truy vết; điều cần giữ là khả năng nối các định danh một cách chính xác.

### 9.2. Rollback đúng phần cần quay lại

Nếu hồ sơ v2 cần quay về v1 nhưng timeout prod mới `15s` vẫn đúng, tạo thay đổi cấu hình trả ba trường phiên bản về `S1`, `lab-record-v1`, message v1; giữ timeout `15s`. Review đầu ra, merge commit cấu hình mới, rồi sync đúng app.

Revert một commit Git là một công cụ tạo thay đổi, nhưng phạm vi revert phải được đọc lại. Nếu commit cũ đồng thời sửa image, timeout và policy, việc revert toàn bộ có thể hoàn tác cả phần bạn muốn giữ.

Không reset/force-push nhánh theo dõi chỉ để làm lịch sử trông như chưa từng phát hành. Lưu một thay đổi rollback có thể kiểm tra, và giữ artifact cũ còn truy xuất được trong thời gian cần thiết. Quay manifest về trước không tự hoàn tác migration database hoặc dữ liệu trên volume.

## 10. Khi manifest dùng chung nằm cạnh source thì sao?

Một nhóm có thể giữ Helm chart hoặc base Kustomize cạnh source để phát triển cùng ứng dụng, rồi xuất bản hoặc tham chiếu phiên bản đã kiểm soát từ repository cấu hình. Điều đó không mâu thuẫn với việc cấu hình production thuộc repository khác.

Cần phân biệt:

- **Cấu trúc triển khai dùng lại:** Deployment template, chart schema, base manifest.
- **Lựa chọn cho một môi trường:** Phiên bản template/chart, image digest, values/patches, destination và chính sách sync.

Ví dụ chart được công bố từ source repository, còn values theo môi trường nằm trong config repository. Argo CD hỗ trợ nhiều source cho một Application để dùng chart cùng values từ Git. Khi dùng `spec.sources`, trường `source` đơn bị bỏ qua; từng nguồn cần revision phù hợp. Xem [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Không biến `sources` thành một cách gom mọi microservice/repository vào một Application khổng lồ. Ranh giới Application nên tiếp tục phản ánh cách quản lý vòng đời và destination. ApplicationSet có thể sinh nhiều Application khi cần quản lý một tập ứng dụng.

Nếu dùng remote base/chart dependency, kiểm soát revision của nguồn phụ và khả năng truy cập của Argo CD. Ghim một config commit nhưng để base theo `HEAD` chưa chắc tái tạo được đầu ra cũ.

## 11. Bí mật và cấu hình nền tảng không nên bị lẫn vào source

Repository private không biến plaintext secret thành dữ liệu an toàn để commit. Người đọc Git, lịch sử, mirror hoặc log CI có thể tiếp cận nội dung đó. Không đặt kubeconfig, Git token, credential registry hay giá trị bí mật ứng dụng vào cây cấu hình mẫu.

Có thể lưu khai báo tham chiếu tới hệ thống quản lý bí mật được phê duyệt, hoặc nội dung mã hóa theo cơ chế có quản lý khóa phù hợp. Argo CD mô tả các phương án và khuyến nghị xử lý secret tại destination cluster để giảm việc Argo CD cần tiếp cận giá trị bí mật; xem [Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/).

Tương tự, credential đọc repo của Argo CD và credential ghi PR của CI là hai loại quyền khác nhau. Argo CD thường chỉ cần đọc nguồn cấu hình; bot build có thể chỉ cần tạo PR trong phạm vi được phép. Không dùng chung một token quản trị tổ chức để đơn giản hóa mọi bước.

## 12. Cách ra quyết định cho hệ thống của bạn

Dùng bảng sau như câu hỏi quyết định, không phải công thức đếm repository:

| Nhu cầu thực tế | Ưu tiên thiết kế |
| --- | --- |
| Một nhóm nhỏ sở hữu source và môi trường lab | Có thể dùng chung repo, tách path và trigger rõ ràng |
| Nhiều source repo ghép thành một sản phẩm | Config repo theo sản phẩm giúp nhìn tổ hợp artifact |
| Quyền production khác hẳn nonprod | Tăng ranh giới review/quyền; cân nhắc config repo prod riêng |
| Nhiều team không cùng mức tin cậy | Tách phạm vi quản lý/repository theo miền tin cậy |
| Nhiều dịch vụ cần thay đổi cấu hình cùng lúc | Config monorepo có thể hỗ trợ review chung, vẫn phải xét phạm vi deploy |
| Nhiều service độc lập, rất ít thay đổi liên quan | Config theo team/service có thể giảm conflict và quyền dư thừa |
| Nhiều nơi dùng chung một template | Phiên bản hóa template, giữ lựa chọn môi trường rõ ràng |
| Chỉ vì số lượng folder tăng | Chưa đủ lý do tách; xem lại trách nhiệm và quyền trước |

Một quyết định nên ghi ngắn gọn: chọn mô hình nào, ai sở hữu source/config/bootstrap, bot nào có quyền gì, cách artifact đi từ dev sang prod, cách truy vết/rollback và điều kiện nào sẽ khiến cần tách thêm. Điều này hữu ích hơn việc chỉ lưu một cây thư mục đẹp.

## 13. Lỗi thường gặp và dấu hiệu nhận biết

| Sai sót | Dấu hiệu | Điều chỉnh |
| --- | --- | --- |
| Argo CD trỏ nhầm source repo/path | Commit source làm app thay desired state ngoài ý muốn hoặc không render được | Trỏ đúng nguồn cấu hình và xác minh spec live |
| Image của mọi môi trường nằm ở base theo cùng branch | PR dev làm prod cũng có diff image | Tách lựa chọn release ở overlay/values hoặc snapshot được quản lý |
| CODEOWNERS chỉ là tài liệu | PR sửa prod vẫn merge mà thiếu review cần thiết | Bật chính sách review bắt buộc và kiểm soát bypass |
| Bot CI có quyền ghi thẳng production | Build hoàn tất là desired state prod đổi ngay | Giảm quyền, dùng PR và phê duyệt theo môi trường |
| Cấu hình được cập nhật trong source rồi kích hoạt build liên tục | Nhiều commit bot và build lặp không tạo giá trị mới | Tách workflow/repo, lọc trigger và xử lý không có diff |
| Dùng tag mutable làm định danh phát hành duy nhất | Cùng YAML nhưng image tải về có thể khác | Chọn artifact bất biến và chính sách registry phù hợp |
| Hai repo nhưng không có liên kết truy vết | Không xác định image thuộc source commit nào | Nối source SHA, artifact và config commit bằng bằng chứng build |
| Promotion bằng build lại | Dev và prod dùng image nội dung khác dù cùng source SHA | Promotion đúng artifact đã kiểm tra |
| Gộp bootstrap và workload trong path quét đệ quy | PR workload có thể sinh Application/AppProject ngoài dự kiến | Thu hẹp source.path, tách luồng sở hữu và quyền |
| Chỉ sửa live Application để chữa sự cố | Cấu hình quay lại sau reconcile | Sửa đúng nguồn Git đang sở hữu Application/desired state |

## 14. Tiêu chí hoàn thành và dọn lab

Bạn hoàn thành bài khi giải thích được vì sao chọn ranh giới repository của mình và chỉ ra được bằng chứng lab:

- Source `S2` tồn tại nhưng chưa sửa config thì hai môi trường vẫn ở hồ sơ `S1`.
- PR dev chỉ làm dev chuyển hồ sơ, prod giữ nguyên dù resolve cùng config commit mới.
- PR prod dùng lại hồ sơ/artifact đã được chấp nhận ở dev và giữ cấu hình prod riêng.
- Thay timeout chỉ cần một thay đổi config, không cần một build source mới.
- Có thể phân biệt source SHA, artifact reference và config SHA khi điều tra phát hành.
- Quyền sửa source không mặc nhiên đồng nghĩa quyền thay desired state production.

Nếu dọn lab, kiểm tra luồng đang sở hữu Application trước để tránh bị tạo lại. Đọc finalizer và hành vi cascade của thao tác xóa, xác minh ConfigMap nào còn lại sau khi bỏ Application, rồi chỉ dọn đúng tài nguyên có ownership của bài. Không xóa credential repository dùng chung hoặc namespace có tài nguyên khác. Project chỉ được bỏ khi không còn Application sử dụng.