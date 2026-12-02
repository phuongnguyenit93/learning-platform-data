# Ghim phiên bản chart và quản lý phụ thuộc của chart

## Mục tiêu bài học

Sau bài này, bạn có thể chọn đúng phiên bản chart cho Application, đọc khai báo dependency, giải thích vai trò của `Chart.yaml`, `Chart.lock` và thư mục `charts/`, đồng thời phân biệt cập nhật dependency với dựng lại dependency đã chọn. Bạn cũng sẽ xây dựng một quy trình nâng cấp có thể review và truy vết.

Bài thuộc chương **Helm** của module `DEVOPS_ARGO_CD`. Trọng tâm là kiểm soát đầu vào sinh manifest. Ghim chart giúp xác định nguồn cấu hình, nhưng chưa tự bảo đảm toàn bộ hệ thống, image hoặc dữ liệu đều bất biến.

## 1. Cần ghim những lớp nào?

Một Application có thể dùng chart cha, chart con và values từ những vị trí khác nhau:

```mermaid
flowchart TD
    A[Application chọn nguồn và revision] --> P[Chart cha]
    P --> D[Dependency: chart con]
    V[Values và override] --> R[Helm render]
    P --> R
    D --> R
    R --> M[Manifest mong muốn]
    M --> I[Image và tài nguyên được tham chiếu]
```

Nếu chỉ cố định chart cha nhưng dependency vẫn được resolve lại từ một khoảng phiên bản, nội dung render có thể đổi theo lần dựng. Nếu cả chart được giữ nguyên nhưng values hoặc image tag thay đổi, kết quả vận hành cũng có thể khác.

Vì vậy, hãy đánh giá từng lớp thay vì xem một chuỗi version là bảo đảm cho toàn bộ lần triển khai.

## 2. Phân biệt chart version, appVersion và image

| Thông tin | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Chart version | Phiên bản của gói chart | `catalog` chart `1.4.2` |
| appVersion | Metadata mô tả phiên bản ứng dụng theo cách chart khai báo | `3.8.0` |
| Image reference | Artifact container mà manifest thực sự yêu cầu | Image tag/digest trong Deployment |
| Git revision | Phiên bản repository khi chart/values lấy từ Git | Commit đã xác minh |

`appVersion` không tự ép image phải có cùng tag. Chart có thể dùng nó theo logic template, hoặc dùng một giá trị khác đã được override. Cần đọc manifest render để biết điều gì thực sự được triển khai. [Metadata và version của chart](https://helm.sh/docs/topics/charts/).

Tương tự, đổi chart từ `1.4.2` sang `1.4.3` không chứng minh chỉ image thay đổi. Template, quyền, tên tài nguyên, mặc định, hook hoặc dependency đều có thể đổi.

## 3. targetRevision có ý nghĩa theo nguồn chart

### Chart được phát hành vào Helm repository

```yaml
source:
  repoURL: https://charts.example.com/platform
  chart: catalog
  targetRevision: 1.4.2
```

Ở đây, Application chọn version chart `1.4.2`. Một ràng buộc như `1.4.*` là chiến lược theo các version phù hợp, không phải pin một version duy nhất. [Tracking Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

### Chart nằm trong repository Git

```yaml
source:
  repoURL: https://git.example.com/platform/gitops-demo.git
  targetRevision: main
  path: charts/catalog
```

Ở đây, targetRevision chọn Git revision. Field `version` bên trong Chart.yaml không tự làm Application ngừng theo đầu nhánh. Nếu cần giữ nội dung Git cụ thể, chọn commit thật đã kiểm tra theo quy trình của đội.

Các URL example trong bài là minh họa. Không có giả định rằng chart/version ở địa chỉ đó đã tồn tại. Với Helm OCI hoặc OCI source trực tiếp, cũng phải dùng đúng dạng định vị/version mà cơ chế nguồn đó hỗ trợ.

## 4. Chart cha khai báo những chart phụ thuộc

Một khai báo dependency trong Chart.yaml có thể như sau:

```yaml
apiVersion: v2
name: catalog
version: 1.4.2
type: application
dependencies:
  - name: sharedconfig
    version: "0.2.3"
    repository: https://charts.example.com/platform
    condition: sharedconfig.enabled
```

Các phần cần đọc:

- `name` là tên chart phụ thuộc.
- `version` là version hoặc constraint được chấp nhận.
- `repository` định vị nơi lấy chart.
- `condition` cho phép cấu hình bật/tắt dependency khi render.

Helm lưu các chart phụ thuộc trong thư mục `charts/`. [Quản lý dependency](https://helm.sh/docs/helm/helm_dependency/).

Dependency không phải dịch vụ đang chạy được Kubernetes tự tìm thấy. Nó là một phần đầu vào của chart, có thể đóng góp thêm manifest. Nếu chart con mô tả database, bật dependency có thể làm xuất hiện cả tài nguyên database trong desired state.

Các dependency lồng nhau làm phạm vi lớn hơn sơ đồ một tầng. Review cả cây gói thực tế, không chỉ một dòng trong chart cha.

## 5. Version chính xác và khoảng phiên bản phục vụ các mục tiêu khác nhau

| Khai báo | Ý nghĩa dự kiến |
| --- | --- |
| `"0.2.3"` | Chọn một version cụ thể |
| `"~0.2.3"` | Cho phép patch phù hợp từ 0.2.3 trước 0.3.0 |
| `">=0.2.3 <0.3.0"` | Một khoảng được diễn đạt rõ |

Khoảng phiên bản có thể hữu ích cho người phát triển chart muốn định nghĩa mức tương thích. Lock file ghi lại lựa chọn cụ thể của lần resolve được chấp thuận. Một constraint rộng không có nghĩa mọi lần triển khai nên tự chọn lại dependency mới nhất mà không review.

Quy tắc SemVer, gồm cách xử lý prerelease, cần được hiểu theo công cụ đang dùng. Đừng suy rằng một tag có thêm hậu tố prerelease luôn được chọn bởi constraint thông thường. [Helm dependency best practices](https://helm.sh/docs/chart_best_practices/dependencies/).

Câu hỏi vận hành là: “Lúc nào được phép resolve lại khoảng này, và kết quả đó được review ở đâu?” Chỉ thay dấu ngoặc trong YAML không tạo ra quy trình kiểm soát.

## 6. Chart.yaml, Chart.lock và charts/ giữ những vai trò khác nhau

| Thành phần | Trả lời câu hỏi |
| --- | --- |
| Chart.yaml dependencies | Chart yêu cầu những dependency nào, chấp nhận version nào? |
| Chart.lock | Lần resolve đã chọn các version cụ thể nào? |
| charts/ | Những gói/nội dung dependency nào đang có để render? |

Một cách ghi nhớ:

```text
Yêu cầu dependency
    → resolve được chấp thuận
        → lock và nội dung dependency
            → render manifest
```

Không coi ba thứ là thay thế cho nhau. Có lock nhưng gói chưa sẵn có vẫn có thể cần tải từ repository. Có các archive cũ trong charts/ cũng không chứng minh chúng khớp khai báo hiện tại.

Lock file do Helm sinh. Không tự bịa digest, copy lock từ chart khác hoặc sửa tay để làm mất một thông báo không đồng bộ. Khi yêu cầu dependency đổi, cập nhật bằng công cụ, rồi review kết quả.

## 7. dependency update và dependency build khác nhau ở đâu?

### Update: resolve lại yêu cầu

```bash
helm dependency update ./charts/catalog
```

Lệnh update dùng khai báo trong Chart.yaml, tìm các version phù hợp, cập nhật dependency trên đĩa và tạo lock file cho kết quả resolve. [helm dependency update](https://helm.sh/docs/helm/helm_dependency_update/).

Đây là thao tác phù hợp khi người phát triển chủ động chọn/cập nhật dependency, trong một nhánh thay đổi có review. Với constraint rộng và repository có version mới phù hợp, kết quả resolve có thể tiến lên.

### Build: dựng lại lựa chọn đã khóa

```bash
helm dependency build ./charts/catalog
```

Khi có Chart.lock, build dựng lại dependency theo lock mà không thương lượng lại như update. Nếu không có lock, build có hành vi tương tự update. [helm dependency build](https://helm.sh/docs/helm/helm_dependency_build/).

Điểm cuối đặc biệt quan trọng: một pipeline chỉ ghi chữ `build` chưa đủ để chứng minh dependency được giữ cố định. Phải kiểm tra lock thực sự tồn tại, phù hợp Chart.yaml và được đưa vào nguồn dùng để dựng.

Build cũng không phải lời hứa chạy offline. Nếu gói cần lấy chưa sẵn có, hệ thống vẫn có thể cần mạng, credential và artifact còn tồn tại.

## 8. Chọn cách cung cấp dependency cho môi trường render

### Tải theo lock khi dựng/render

Giữ Chart.yaml và Chart.lock trong nguồn được quản lý. Môi trường dựng lấy dependency theo lựa chọn đã khóa.

Ưu điểm là repository source nhẹ hơn. Đổi lại, lúc cần dựng phải có khả năng truy cập repository/registry cần thiết, đúng CA/TLS và credential. Một gói bị xóa hoặc token hết hạn vẫn có thể làm render thất bại dù commit cha không đổi.

### Đưa dependency vào source hoặc gói cha

Đội có thể lưu các dependency được kiểm soát trong charts/ hoặc đóng gói chúng vào artifact chart cha. Khi đó cần quy định rõ những archive/thư mục nào là đầu vào chính thức, ai cập nhật và chúng được kiểm chứng như thế nào.

Cách này có thể giảm nhu cầu tải lại trong lúc render nếu mọi dependency cần thiết đã hiện diện. Nó tăng dung lượng và trách nhiệm review nội dung gói. Đừng khẳng định hệ thống đã hoàn toàn offline chỉ vì có một thư mục tên charts; vẫn phải kiểm tra cả cây và các đầu vào khác.

Hai cách đều có thể phù hợp. Điều quan trọng là quy trình nhất quán, không để laptop dùng gói cũ đã cache trong khi repo-server phải resolve hoặc tải bộ khác.

## 9. Repo-server cần đọc được cả nguồn dependency

Nguồn chart cha đọc được không có nghĩa mọi dependency cũng đọc được. Ví dụ Git chứa chart cha, nhưng một dependency nằm trong registry riêng cần quyền pull khác.

Argo CD có thể chạy bước dependency build khi phát hiện thiếu dependency trong quá trình sinh manifest; hành vi cụ thể cần đối chiếu phiên bản đang dùng. [Luồng Helm trong repo-server](https://github.com/argoproj/argo-cd/blob/master/reposerver/repository/repository.go).

Khi chuẩn bị nguồn, hãy ghi rõ:

- Danh sách repository/registry của dependency và phạm vi cần truy cập.
- Credential đúng loại, URL và quyền đọc cần thiết.
- Mạng, DNS, proxy và trust TLS của repo-server.
- Các giới hạn AppProject áp dụng.
- Công cụ/plugin cần thiết nếu dùng scheme đặc biệt.

Không dựa vào `helm repo add` hoặc registry login trên laptop để kết luận repo-server đã có cùng cấu hình. Hai môi trường có filesystem, cache và identity khác nhau.

## 10. Thực hành dependency local để thấy rõ các file được tạo

Bài lab không cần một chart bên ngoài. Chuẩn bị hai chart trong repository thực hành:

```text
charts/
├── catalog/
│   ├── Chart.yaml
│   └── values.yaml
└── sharedconfig/
    ├── Chart.yaml
    ├── values.yaml
    └── templates/
        └── configmap.yaml
```

### Chart cha

File `charts/catalog/Chart.yaml`:

```yaml
apiVersion: v2
name: catalog
version: 0.1.0
type: application
dependencies:
  - name: sharedconfig
    version: "0.2.0"
    repository: file://../sharedconfig
    condition: sharedconfig.enabled
```

File `charts/catalog/values.yaml`:

```yaml
sharedconfig:
  enabled: true
  message: Configuration selected by parent
```

### Chart con

File `charts/sharedconfig/Chart.yaml`:

```yaml
apiVersion: v2
name: sharedconfig
version: 0.2.0
type: application
```

File `charts/sharedconfig/values.yaml`:

```yaml
message: Default child configuration
```

File `charts/sharedconfig/templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-shared
  namespace: {{ .Release.Namespace }}
data:
  message: {{ .Values.message | quote }}
  dependencyVersion: {{ .Chart.Version | quote }}
```

`file://../sharedconfig` được resolve từ vị trí chart cha. Cả hai thư mục phải có mặt trong môi trường dựng; không dùng đường dẫn chỉ tồn tại trên máy cá nhân. Helm hỗ trợ dependency từ thư mục local theo cú pháp file URL. [Dependency local](https://helm.sh/docs/helm/helm_dependency/).

## 11. Tạo lock, dựng và quan sát manifest của lab

Từ root repository, chủ động resolve lần đầu:

```bash
helm dependency update ./charts/catalog
helm dependency list ./charts/catalog
```

Quan sát Chart.lock mới sinh và dependency trong `charts/catalog/charts/`, thường dưới dạng archive của chart con. Lệnh list cho phép xem các dependency được khai báo mà không tự thay đổi chart. [helm dependency list](https://helm.sh/docs/helm/helm_dependency_list/).

Sau đó dựng theo lock và render:

```bash
helm dependency build ./charts/catalog
helm template catalog-deps-lab ./charts/catalog --namespace catalog-lab
```

Phần ConfigMap dự kiến chứa:

```yaml
data:
  message: "Configuration selected by parent"
  dependencyVersion: "0.2.0"
```

Hai field giúp phân biệt dữ liệu từ values cha và metadata của chart con. Bài chỉ render local; chưa có tài nguyên nào được tạo trong cluster bởi các lệnh trên.

Trước khi đưa vào nguồn quản lý, xem thay đổi:

```bash
git diff -- charts/catalog/Chart.yaml charts/catalog/Chart.lock charts/catalog/values.yaml charts/sharedconfig
```

File mới chưa được Git theo dõi có thể không hiện trong diff thông thường, nên kiểm tra thêm trạng thái workspace bằng quy trình đang dùng. Quyết định lưu các archive trong charts/ theo chính sách dependency của đội; đừng vô tình bỏ lock hoặc đưa gói không được review vào commit.

Không chép một Chart.lock minh họa từ tài liệu này: lock thật phải do công cụ sinh từ các file thực tế.

## 12. Thử một lần nâng dependency có chủ đích

Trong nhánh thực hành được review:

1. Đổi chart con sang version `0.2.1` và sửa một nội dung nhỏ có thể quan sát.
2. Đổi version dependency trong chart cha sang `"0.2.1"`.
3. Chạy dependency update để tạo kết quả resolve mới.
4. Review Chart.yaml, Chart.lock, nội dung chart con và dependency được lưu theo chính sách.
5. Chạy dependency build rồi render để đối chiếu thay đổi cuối cùng.

Nếu chỉ đổi Chart.yaml rồi giữ lock cũ không tương thích, build có thể báo lỗi không đồng bộ. Đừng xóa lock trong pipeline chỉ để bước đó đi qua; cần resolve lại có chủ đích và review lựa chọn mới.

Nếu dùng constraint thay vì exact version, việc update là thời điểm có thể chọn một version khác trong khoảng. Ghi rõ version thực tế trong kết quả review, không chỉ nói rằng “vẫn cùng constraint”.

Cũng thử thay `sharedconfig.enabled` thành false và render lại. Manifest từ dependency có thể biến mất dù version vẫn giữ nguyên. Điều đó cho thấy version không phải đầu vào duy nhất quyết định tập tài nguyên.

## 13. Đưa bài lab vào Argo CD với phạm vi rõ ràng

Giả định đã có repository thật chứa các file, namespace `catalog-lab`, AppProject `platform-lab` phù hợp và quyền truy cập được chuẩn bị. Application có thể trỏ tới chart cha:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-deps-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://git.example.com/platform/gitops-demo.git
    targetRevision: main
    path: charts/catalog
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Thay URL minh họa bằng nguồn thật. Với local dependency, xác nhận cấu trúc repository checkout và giới hạn đường dẫn của môi trường Argo CD cho phép cách dựng đã chọn. Một lựa chọn khác là chuẩn bị đầy đủ dependency trong chart cha theo quy trình đóng gói.

Để lần quan sát có thể lặp lại, ghi nhận commit đã resolve hoặc chọn commit thật đã kiểm tra. Không điền SHA giả. Ví dụ không bật automated sync để bạn có thể xem manifest và diff trước khi yêu cầu đồng bộ.

```bash
argocd app get catalog-deps-lab --refresh
argocd app manifests catalog-deps-lab
argocd app diff catalog-deps-lab
```

Tìm version chart con trong ConfigMap render và kiểm tra tập tài nguyên đúng mong đợi. Nếu bật/tắt dependency làm desired mất tài nguyên, xem kỹ chính sách prune trước khi sync; chart version giữ nguyên không ngăn tài nguyên bị loại khỏi desired.

## 14. Lock không thay thế danh tính nội dung và nguồn gốc gói

Chart.lock giúp giữ lại kết quả resolve dependency. Không xem digest trong lock như bằng chứng tự động rằng mọi byte của mọi artifact đã được xác minh hoặc người phát hành đã được tin cậy.

Nếu một repository cho phép phát hành lại nội dung dưới cùng version, chỉ ghi version chưa đủ để chứng minh lần tải sau có cùng gói. Cần chính sách phát hành bất biến và cơ chế kiểm tra nội dung/nguồn gốc phù hợp với hệ thống.

Helm có cơ chế provenance và kiểm tra integrity riêng. Việc có cơ chế trong Helm không đồng nghĩa Argo CD tự áp dụng mọi bước xác minh đó cho mọi source; phải kiểm tra cấu hình và khả năng phiên bản thực sự đang dùng. [Helm Provenance and Integrity](https://helm.sh/docs/topics/provenance/).

Với lần triển khai cần truy vết, ghi nhận cả nguồn gói, version/artifact đã chọn, revision values và danh tính image phù hợp. Không đánh đồng package locking, xác minh chữ ký và kiểm chứng ứng dụng đang chạy đúng.

## 15. Điều tra lỗi và lập kế hoạch khôi phục

| Dấu hiệu | Kiểm tra ưu tiên |
| --- | --- |
| Missing dependency | charts/ thực tế, Chart.lock, build và nguồn tải |
| Lock không khớp khai báo | Thay đổi Chart.yaml đã được resolve/review lại chưa? |
| Không có version phù hợp | Constraint, version thật đã phát hành và nguồn đúng |
| Unauthorized lúc build | Credential của dependency, khác với nguồn chart cha |
| Local được nhưng repo-server lỗi | Path, cache, mạng, identity và công cụ của hai môi trường |
| Version không đổi nhưng diff đổi | Values, artifact bị thay nội dung, dependency động hoặc môi trường render |
| Tài nguyên biến mất khỏi desired | condition/tags và các giá trị bật/tắt |

Khôi phục cần chọn lại tổ hợp chart, dependency và values tương thích. Đổi version chart cha về cũ nhưng giữ values/schema mới có thể không tái hiện bản trước. Cũng kiểm tra migration và dữ liệu hiện tại; manifest cũ không tự đảo ngược mọi tác dụng phụ đã xảy ra.

Một quy trình review nâng cấp nên chứng minh được:

```text
Phiên bản cũ và mới đã chọn
    → dependency thực tế thay đổi
        → manifest diff đã hiểu
            → kiểm tra tương thích phù hợp
                → sync và kiểm chứng theo môi trường
```

## 16. Tự kiểm tra

Một Application pin commit của chart cha. Chart.yaml dùng dependency `~0.2.3`, nhưng Chart.lock không có trong Git. Laptop đã có gói 0.2.3 trong cache, repo-server phải dựng lại sau khi 0.2.4 được phát hành.

Hãy trả lời:

1. Vì sao pin commit cha chưa đủ để khẳng định dependency không đổi?
2. Build khi thiếu lock có khác build với lock hợp lệ như thế nào?
3. Những file/kết quả nào phải được review khi chủ động nâng dependency?
4. Có lock thì còn cần kiểm tra mạng, quyền và khả năng lấy artifact không?
5. Nếu cùng version bị phát hành lại nội dung khác, cần kiểm soát gì ngoài version?

Hoàn thành bài khi bạn chỉ được **version nào là yêu cầu, version nào đã resolve và nội dung nào thực sự được đưa vào render**. Từ đó, ghim chart trở thành một quyết định phát hành có thể kiểm chứng thay vì chỉ là một con số trong YAML.