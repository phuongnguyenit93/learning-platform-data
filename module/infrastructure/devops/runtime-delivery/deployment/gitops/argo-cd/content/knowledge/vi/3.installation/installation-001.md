# Chọn phiên bản Argo CD và kiểm tra ma trận Kubernetes hỗ trợ

Chọn phiên bản Argo CD là quyết định về một **tổ hợp vận hành**: bản Argo CD, các cluster Kubernetes, CLI, gói cài đặt, CRD và công cụ dựng manifest. Một số phiên bản mới hơn không tự chứng minh tổ hợp đó phù hợp với hệ thống của bạn.

Bài học mở đầu chương **Cài đặt** của module `DEVOPS_ARGO_CD`. Bạn sẽ xây dựng được hồ sơ lựa chọn phiên bản có nguồn kiểm chứng trước khi cài đặt, rồi dùng hồ sơ đó khi thực hành Application, ApplicationSet, Helm/Kustomize và nâng cấp.

## 1. Kết quả cần có trước khi chạy lệnh cài đặt

Một quyết định đủ rõ phải trả lời:

| Dữ kiện | Câu hỏi cần chốt |
|---|---|
| Argo CD | Chọn chính xác tag phát hành nào và vì sao? |
| Kubernetes | Cluster chạy Argo CD và các cluster đích dùng phiên bản nào? |
| Vòng hỗ trợ | Nhánh Argo CD còn được nhận bản vá không? |
| Ma trận kiểm thử | Các Kubernetes minor liên quan có nằm trong hàng của Argo CD đã chọn không? |
| Phương thức cài | Dùng manifest, Kustomize, Helm chart hay cơ chế do nhà cung cấp quản lý? |
| Phụ thuộc | CLI, chart, CRD, Helm/Kustomize/plugin và tích hợp nào cần kiểm tra? |
| Xác minh | Dùng lab nào và kiểm tra những hành vi nào trước khi đưa vào môi trường chính? |

Đầu ra không chỉ là câu “dùng bản stable”. Nó là một phiên bản cụ thể, nguồn tài liệu, ngày kiểm tra và danh sách điều kiện đã đạt/chưa đạt.

## 2. Phân biệt các loại phiên bản và nhãn

### 2.1. Phiên bản sản phẩm, chart và CLI

| Loại | Ví dụ | Ý nghĩa |
|---|---|---|
| Argo CD release | `v3.6.3` | Phiên bản phần mềm Argo CD |
| Nhánh minor | `3.6` | Nhóm các bản vá thuộc cùng một minor |
| Helm chart version | `10.20.0` | Phiên bản gói chart dùng để cài Argo CD |
| Chart `appVersion` | `v3.6.3` | Metadata về phiên bản ứng dụng mà chart chứa |
| Kubernetes server | `v1.35.x` | Phiên bản API server của cluster |
| Argo CD CLI | Kết quả `argocd version --client` | Binary client trên máy vận hành/CI |

Helm định nghĩa `version` cho chart và `appVersion` cho ứng dụng là hai trường khác nhau. `kubeVersion` nếu có là khoảng phiên bản Kubernetes mà chart khai báo tương thích. Không được lấy số phiên bản chart làm số phiên bản Argo CD. [Helm Charts](https://helm.sh/docs/topics/charts/)

### 2.2. Stable/latest là tham chiếu theo thời gian

Một đường dẫn chứa `stable`, trang tài liệu `en/stable` hoặc liên kết release `latest` có thể trỏ đến nội dung mới trong tương lai. Chúng thuận tiện để tìm ứng viên, nhưng khi ghi hồ sơ cài đặt cần lưu tag/phiên bản cụ thể.

Ví dụ:

```text
Tìm ứng viên: trang Releases và tài liệu stable
      -> đối chiếu điều kiện môi trường
        -> chọn vX.Y.Z cụ thể
          -> pin manifest/chart/image và lưu nguồn kiểm chứng
```

Một tag phát hành cụ thể giúp việc tái hiện rõ hơn một nhánh di động. Trong môi trường yêu cầu kiểm chứng artifact chặt hơn, bổ sung digest/chữ ký/provenance theo cơ chế phát hành và quy trình của tổ chức.

### 2.3. GA và prerelease phục vụ mục tiêu khác nhau

Release candidate có thể phù hợp để thử tính năng trước phát hành trong lab. Đối với bản nền của một khóa thực hành hoặc hệ thống sản xuất, bắt đầu từ bản GA đang được duy trì rồi đánh giá bản vá và thay đổi liên quan.

Đừng chỉ nhìn thứ tự số để coi một bản `rc` là lựa chọn vận hành tốt hơn bản GA đã được kiểm chứng. Cần biết mục tiêu của bài thử là đánh giá tính năng mới hay xây dựng môi trường ổn định.

## 3. Ba khái niệm tương thích cần đọc riêng

### 3.1. Nhánh Argo CD còn được hỗ trợ

Chính sách phát hành hiện hành cho biết chỉ ba minor mới nhất đủ điều kiện nhận patch; các minor cũ hơn được coi là EOL và không tiếp tục nhận sửa lỗi/bảo mật theo chính sách đó. Vì vậy, việc một bản cũ “vẫn chạy” chưa đủ để chọn làm nền mới. [Argo CD Release Process and Cadence](https://argo-cd.readthedocs.io/en/stable/developer-guide/release-process-and-cadence/)

Danh sách nhánh còn trong cửa sổ hỗ trợ thay đổi khi minor mới phát hành. Cần kiểm tra lại vào thời điểm ra quyết định, không suy ra trạng thái hỗ trợ từ ngày viết một hướng dẫn cũ.

### 3.2. Các Kubernetes version đã được kiểm thử

Tài liệu Installation đặt tên bảng là **Tested versions**. Hãy đọc đúng: đó là bằng chứng các phiên bản Kubernetes được dự án kiểm thử với từng Argo CD minor. Một phiên bản ngoài bảng không tự trở thành tương thích chỉ vì cài thành công trong một lần thử; cũng không nên kết luận tuyệt đối “không thể chạy” chỉ từ việc nó không có trong bảng. [Argo CD Installation](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/#tested-versions)

Nếu môi trường ngoài phạm vi kiểm thử được công bố, cần đánh giá riêng và giải quyết khoảng trống bằng chứng trước khi chọn tổ hợp vận hành.

### 3.3. Tương thích workload và vòng đời Kubernetes

Ma trận Argo CD không bảo đảm mọi chart, CRD, operator hoặc API của ứng dụng sẽ hoạt động trên cluster đó. Kubernetes cũng có vòng hỗ trợ và chính sách lệch phiên bản giữa các thành phần riêng; ví dụ, quy tắc cho `kubectl` không phải ma trận Argo CD. [Kubernetes Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/)

Một tổ hợp có thể nằm trong bảng Argo CD nhưng vẫn cần nâng cấp vì Kubernetes đã hết hỗ trợ theo chính sách upstream hoặc nhà cung cấp của bạn. Ngược lại, nhà cung cấp giữ một bản Kubernetes trong chương trình hỗ trợ riêng không tự chứng minh mọi phiên bản Argo CD đều đã được kiểm thử với nó.

## 4. Ví dụ ma trận đã đối chiếu tại một thời điểm

**Mốc đối chiếu: 30/11/2026.** Trang GitHub Releases chính thức tại thời điểm này đánh dấu `v3.6.3` là Latest. Đây là dữ kiện theo ngày, không phải chỉ dẫn luôn cài đúng tag này ở mọi thời điểm đọc bài. [Argo CD v3.6.3](https://github.com/argoproj/argo-cd/releases/tag/v3.6.3)

Tệp ma trận trong chính tag `v3.6.3` ghi:

| Argo CD minor | Kubernetes minor được kiểm thử |
|---|---|
| `3.6` | `1.37`, `1.36`, `1.35`, `1.34` |
| `3.5` | `1.36`, `1.35`, `1.34`, `1.33` |
| `3.4` | `1.35`, `1.34`, `1.33`, `1.32` |

Nguồn cố định theo release: [tested-kubernetes-versions.md tại v3.6.3](https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/docs/operator-manual/tested-kubernetes-versions.md).

Cách dùng bảng:

1. Chọn hàng theo Argo CD minor ứng viên.
2. Đối chiếu từng Kubernetes minor trong môi trường cần vận hành.
3. Kiểm tra patch cụ thể, release notes và các điều kiện còn lại.
4. Lưu phiên bản nguồn tài liệu và ngày kiểm tra.

Không dùng bảng này để suy “Argo CD 3.6 hỗ trợ mọi Kubernetes từ 1.34 trở lên” hoặc “Kubernetes 1.33 có thể dùng 3.6 vì chỉ lệch một minor”. Bảng liệt kê các phiên bản cụ thể; quy tắc lệch một minor của một công cụ khác không mở rộng bảng.

## 5. Lập inventory trước khi chọn ứng viên

### 5.1. Phân biệt cluster quản lý và cluster đích

Cluster quản lý là nơi chạy thành phần Argo CD và lưu Application/AppProject. Cluster đích là nơi Argo CD triển khai workload. Hai vai trò có thể cùng một cluster hoặc tách rời.

Một inventory tối thiểu:

| Cluster | Vai trò | Kubernetes API server | Bản phân phối/nhà cung cấp | Thay đổi dự kiến |
|---|---|---|---|---|
| `mgmt-lab` | Chạy Argo CD | Điền phiên bản thực | Điền thông tin | Điền lộ trình |
| `dev-apps` | Cluster đích | Điền phiên bản thực | Điền thông tin | Điền lộ trình |
| `prod-apps` | Cluster đích | Điền phiên bản thực | Điền thông tin | Điền lộ trình |

Đối chiếu cả nhóm cluster cần quản lý giúp tránh chọn một bản chỉ phù hợp cluster cài Argo CD nhưng thiếu bằng chứng cho một cluster đích cũ hơn.

### 5.2. Đọc phiên bản API server từ đúng context

```bash
kubectl config get-contexts
kubectl --context mgmt-lab version -o yaml
kubectl --context dev-apps version -o yaml
kubectl --context prod-apps version -o yaml
```

Tên context ở đây là ví dụ; thay bằng tên đã xác minh trong kubeconfig. Lệnh `kubectl version` có thể in thông tin client và server; cần lấy đúng server version để điền inventory. [kubectl version](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_version/)

Không lấy riêng `kubectl version --client` rồi kết luận đó là phiên bản cluster. Khi xem `kubectl get nodes`, thông tin kubelet cũng không thay thế việc xác minh API server. Trong giai đoạn nâng cấp cluster, cần hiểu lệch phiên bản control plane/node và điều kiện của công cụ quản lý cluster.

### 5.3. Ghi bản Argo CD đang có nếu là nâng cấp

```bash
argocd version --client
argocd version
```

Lệnh thứ nhất chỉ đọc client; lệnh thứ hai đọc thông tin client/server khi có kết nối phù hợp. Ghi cả hai để không nhầm binary vừa tải với phiên bản server đang chạy. [argocd version](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_version/)

Với một hệ thống đang vận hành, bổ sung cách cài hiện tại, chart/manifests, image override, CRD, plugin và các tùy biến. Chỉ thay image của một thành phần không chứng minh toàn bộ bộ cài đã được nâng cấp đồng bộ.

## 6. Chọn phiên bản theo giao của các điều kiện

Một mô hình ra quyết định:

```text
Ứng viên phát hành
  ∩ còn được duy trì
  ∩ có bằng chứng tương thích với các Kubernetes liên quan
  ∩ có tính năng/bản vá cần thiết
  ∩ phù hợp chart, CRD, plugin và tích hợp
  ∩ vượt qua kiểm chứng trong môi trường đại diện
```

### Ví dụ A — Có cluster đích cũ hơn cluster quản lý

Dựa vào bảng ở mục 4, giả sử cluster quản lý dùng Kubernetes `1.36`, một cluster đích dùng `1.33`:

| Ứng viên minor | `1.36` nằm trong hàng? | `1.33` nằm trong hàng? | Kết luận từ riêng ma trận |
|---|---|---|---|
| `3.6` | Có | Không | Chưa có phạm vi kiểm thử bao phủ cả hai |
| `3.5` | Có | Có | Có thể tiếp tục đánh giá ứng viên thuộc minor này |
| `3.4` | Không | Có | Chưa có phạm vi kiểm thử bao phủ cả hai |

Đây là phép suy luận từ snapshot ma trận, chưa phải quyết định cài một patch `3.5.x` cụ thể. Cần đọc các bản vá hiện hành, vòng hỗ trợ của Kubernetes, và cân nhắc lộ trình nâng cluster đích.

### Ví dụ B — Chuẩn bị nâng Kubernetes

Giả sử toàn bộ cluster hiện dùng `1.35`, sắp nâng một nhóm lên `1.37`. Theo snapshot, Argo CD `3.6` có hàng kiểm thử chứa cả hai minor đó. Điều này tạo một ứng viên để kiểm chứng cho giai đoạn chuyển tiếp; không thay thế thử nghiệm ứng dụng trên Kubernetes mới.

Từ hai ví dụ, lựa chọn phiên bản là bài toán theo fleet và lộ trình, không chỉ “bản nào mới nhất hôm nay”.

## 7. Đọc release notes ở cấp patch và minor

Argo CD dùng cách đánh phiên bản gần SemVer và có hướng dẫn nâng cấp theo các bước minor/major. Khi đi qua nhiều minor, đọc đầy đủ các trang thay đổi trung gian. Ví dụ, từ `3.4` sang `3.6` cần xem các thay đổi `3.4 → 3.5` và `3.5 → 3.6`; thứ tự thao tác cụ thể phải theo hướng dẫn và kết quả thử nghiệm. [Argo CD Upgrading Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/)

Ngay cả patch cũng phải đọc release notes thực tế. Ví dụ, release `v3.6.3` có phần thay đổi có thể ảnh hưởng tương thích liên quan đến Helm release name: giá trị được truyền theo nghĩa literal và phải là tên hợp lệ. Một Application trước đó dựa vào cú pháp template trong tên có thể render lỗi sau thay đổi này. [Release notes v3.6.3](https://github.com/argoproj/argo-cd/releases/tag/v3.6.3)

Ví dụ đó cho thấy không nên suy mọi thay đổi hành vi chỉ có thể xuất hiện ở major. Bản vá bảo mật có thể yêu cầu kiểm tra cấu hình đang dựa vào hành vi cũ.

Nhóm những nội dung cần đọc:

| Nội dung trong release/upgrade notes | Câu hỏi cho môi trường |
|---|---|
| Bảo mật và bản sửa lỗi | Môi trường có dùng tính năng hoặc bề mặt bị ảnh hưởng không? |
| CRD/schema/default | Application hiện tại có trường bị đổi, bỏ hoặc mặc định khác không? |
| RBAC/SSO/credential | Vai trò người dùng, project và tích hợp có thay đổi hành vi không? |
| Health/diff/tracking | Kết quả quan sát hoặc phạm vi quản lý có thay đổi không? |
| Helm/Kustomize/plugin | Cùng nguồn có thể dựng ra manifest khác không? |
| Topology/tham số | Bộ cài và các override hiện có còn phù hợp không? |

Đánh dấu kết quả bằng cấu hình cụ thể của hệ thống. “Đã đọc release notes” nhưng chưa biết dòng nào ảnh hưởng ứng dụng nào là bằng chứng còn yếu.

## 8. Khi cài bằng Helm, cần khóa nhiều lớp phiên bản

### 8.1. Chart có thông tin tương thích riêng

Tại tag chart `argo-cd-10.20.0`, metadata ghi:

```yaml
version: 10.20.0
appVersion: v3.6.3
kubeVersion: ">=1.25.0-0"
```

Nguồn: [Chart.yaml tại argo-cd-10.20.0](https://raw.githubusercontent.com/argoproj/argo-helm/argo-cd-10.20.0/charts/argo-cd/Chart.yaml).

Khoảng `kubeVersion` của chart không biến thành ma trận kiểm thử Argo CD. Ví dụ, metadata trên không phải bằng chứng Argo CD `3.6` được dự án kiểm thử trên Kubernetes `1.25`. Phải đọc cả metadata chart lẫn ma trận sản phẩm.

Ngoài ra, image tag override trong values có thể làm image thực tế khác phiên bản ứng dụng dự kiến từ chart. Sau render/cài đặt, cần xác nhận image của các thành phần và bộ CRD phù hợp với tổ hợp đã chọn.

### 8.2. Kiểm tra metadata trước khi triển khai

Ví dụ dùng repository chart chính thức của cộng đồng Argo:

```bash
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update argo
helm search repo argo/argo-cd --versions
helm show chart argo/argo-cd --version 10.20.0
```

Đây là bước đọc/lấy metadata, chưa cài Argo CD vào cluster. `10.20.0` là chart cụ thể để tái hiện ví dụ; khi học ở thời điểm khác, chọn chart theo hồ sơ phiên bản mới được đối chiếu.

Cần lưu cả chart version, values và image override. Một hồ sơ chỉ ghi “Argo CD 3.6.3” chưa cho biết chart nào đã sinh RBAC, Service, Redis và CRD cho bản cài đó.

## 9. Khi cài bằng manifest hoặc Kustomize, pin cùng một release

Ví dụ cấu hình dựng bộ cài từ tag đã đối chiếu:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: argocd
resources:
  - https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/manifests/install.yaml
```

Lưu dưới thư mục lab, chẳng hạn `argocd-install/kustomization.yaml`, rồi dựng để xem:

```bash
kubectl kustomize ./argocd-install
```

Bước này chỉ minh họa pin nguồn và xem manifest; lựa chọn HA, namespace, quyền, nguồn image và lệnh apply thuộc kế hoạch cài đặt cụ thể. Nếu thay namespace hoặc tùy biến RBAC, cần đánh giá các tham chiếu liên quan.

Khi nâng cấp, hướng dẫn Argo CD khuyến nghị áp dụng toàn bộ bộ manifest tương ứng vì thay đổi có thể gồm tham số và tài nguyên khác ngoài image. Hãy quản lý cùng release cho các thành phần/CRD và ghi rõ mọi ngoại lệ. [Argo CD Upgrading](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/)

## 10. Kiểm chứng tổ hợp trước khi chốt phiên bản

Ma trận giúp sàng lọc. Lab đại diện giúp đánh giá cấu hình và workload thực tế.

| Nhóm kiểm tra | Bằng chứng cần thu |
|---|---|
| Bộ cài | Thành phần lên Ready, CRD hợp lệ, image đúng bản đã chọn |
| Truy cập | UI/CLI, TLS, SSO và vai trò người dùng hoạt động theo cấu hình |
| Nguồn triển khai | Repo private, chart registry, credential và CA được xử lý đúng |
| Manifest | YAML/Helm/Kustomize/plugin dựng được, diff được hiểu rõ |
| Application/ApplicationSet | Tạo/quản lý ứng dụng đúng template, project và destination |
| Vòng điều khiển | Sync, health, drift/self-heal và prune theo chính sách thử nghiệm |
| Cluster đích | Quan sát và triển khai mẫu trên từng Kubernetes minor liên quan |
| Vận hành | Log/metrics, backup/khôi phục và phương án xử lý lỗi đã được chuẩn bị |

Chọn workload nhỏ nhưng đại diện: một nguồn YAML, một chart Helm, một overlay Kustomize, một ApplicationSet và một tài nguyên/operator đặc thù đang dùng. Kiểm thử đúng phụ thuộc của hệ thống có giá trị hơn chỉ mở được trang đăng nhập.

Với nâng cấp, so sánh đầu ra manifest và kết quả health/diff trước–sau. Nếu thay đổi công cụ dựng khiến manifest khác, phải giải thích được đó là thay đổi dự kiến, cần migration hay lỗi hồi quy.

## 11. Mẫu hồ sơ lựa chọn phiên bản

Mẫu dưới đây là dữ liệu ghi nhận quyết định, không phải manifest Kubernetes:

```yaml
checkedAt: "2026-11-30"
purpose: "Môi trường thực hành mới"
argoCDCandidate: "v3.6.3"
installMethod: "Điền manifest / Kustomize / Helm"
chartVersion: "Điền phiên bản nếu dùng Helm"
kubernetesInventory:
  management: "Điền server version thực tế"
  destinations:
    - "Điền từng cluster và server version"
matrixEvidence: "Link/tệp theo release đã đối chiếu"
supportPolicyEvidence: "Link và ngày kiểm tra chính sách"
releaseNotesReviewed: "Điền bản patch và các bước minor liên quan"
overridesReviewed: "Điền image, CRD, plugin, values và tích hợp"
validationEvidence: "Điền môi trường/lần chạy và kết quả"
decision: "Chưa chốt cho đến khi điền và đánh giá đầy đủ"
```

Trong mẫu, `v3.6.3` chỉ là ứng viên minh họa theo mốc nguồn của bài. Người học phải điền inventory thật và đánh giá giao điều kiện trước khi biến ứng viên thành quyết định cài đặt.

### Bài tập ngắn

1. Thu thập server version của cluster lab bằng đúng context.
2. Mở trang Releases, ghi một tag GA cụ thể và ngày kiểm tra.
3. Tìm ma trận của nhánh/release đó, đối chiếu Kubernetes lab và các cluster đích dự kiến.
4. Nếu dùng Helm, đọc chart version, `appVersion`, `kubeVersion` và image override.
5. Đọc release notes, ghi ít nhất một thay đổi cần kiểm tra trong môi trường.
6. Hoàn thành hồ sơ với kết luận “phù hợp để thử nghiệm”, “cần đổi ứng viên” hoặc “còn thiếu bằng chứng”, kèm lý do.

## 12. Tự kiểm tra cách hiểu

Bạn cần giải thích được:

- Vì sao `kubectl version --client` chưa cho biết Kubernetes server version?
- Vì sao chart chấp nhận một Kubernetes version không đồng nghĩa tổ hợp Argo CD đã được kiểm thử ở version đó?
- Vì sao một cluster đích cũ hơn có thể làm thay đổi minor Argo CD ứng viên?
- Vì sao phải kiểm tra release notes dù chỉ nâng patch?
- Vì sao URL chứa `stable` chưa đủ để tái hiện chính xác một bản cài trong tương lai?
- Vì sao cài thành công và UI lên được chưa đủ chứng minh toàn bộ tổ hợp phù hợp vận hành?

Quyết định phiên bản có căn cứ bắt đầu từ inventory, dùng đúng ma trận và vòng hỗ trợ, đọc thay đổi của release rồi kiểm chứng trên môi trường đại diện. Sau khi chốt, pin đầy đủ bộ cài và lưu bằng chứng để việc cài đặt, nâng cấp và xử lý sự cố có thể tái hiện.
