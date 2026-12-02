# Vai trò của repository server trong lấy nguồn và sinh manifest

## Mục tiêu bài học

Sau bài này, bạn có thể lần theo yêu cầu sinh manifest qua `argocd-repo-server`, giải thích các đầu vào ảnh hưởng tới kết quả render, phân biệt lỗi lấy nguồn với lỗi render và lỗi triển khai, đồng thời xác định những yếu tố ảnh hưởng đến cache, hiệu năng và độ tin cậy.

Bài thuộc chương **Kiến trúc** của module `DEVOPS_ARGO_CD`. Trong mô hình GitOps, Git lưu trạng thái mong muốn nhưng thường chưa chứa trực tiếp toàn bộ YAML cuối cùng. Repository server là thành phần đưa nguồn cấu hình về dạng manifest để các thành phần khác của Argo CD đối soát với cluster.

## 1. Repository server giải quyết vấn đề gì?

Một Application có thể trỏ tới YAML thuần, một Helm chart hoặc một overlay Kustomize. Application controller cần một biểu diễn thống nhất của trạng thái đích để so sánh với tài nguyên Kubernetes. Nó không nên tự gánh mọi chi tiết tải source, checkout revision, gọi Helm, chạy Kustomize hoặc tích hợp công cụ tùy biến.

Repository server là dịch vụ nội bộ đảm nhiệm việc truy cập nguồn và tạo manifest. Đối với Git, nó duy trì cache repository và sinh manifest từ các thông tin như URL, revision, đường dẫn và thiết lập công cụ. [Kiến trúc Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/).

Một mô tả ngắn về trách nhiệm:

```text
Nguồn + revision + đường dẫn + tham số render
                      ↓
              argocd-repo-server
                      ↓
       Manifest mong muốn hoặc lỗi sinh manifest
```

Repository server không trực tiếp quyết định rollout có thành công về nghiệp vụ hay không. Nó cũng không phải thành phần thực hiện apply workload lên cluster, build container image hoặc tự chọn image mới trong registry. Nhiệm vụ của nó là cung cấp đúng đầu vào manifest cho luồng quản lý ứng dụng.

## 2. Vị trí trong vòng đối soát

```mermaid
sequenceDiagram
    participant C as Application controller
    participant R as Repository server
    participant S as Git hoặc nguồn cấu hình
    participant T as Helm/Kustomize/CMP
    participant K as Kubernetes API
    C->>R: Yêu cầu manifest với source và thiết lập render
    R->>S: Lấy revision và dữ liệu cần thiết khi không dùng được cache
    S-->>R: Source tại revision được chọn
    R->>T: Tạo manifest khi cần
    T-->>R: Manifest hoặc lỗi
    R-->>C: Kết quả sinh manifest
    C->>K: Quan sát tài nguyên live
    K-->>C: Trạng thái thực tế
    C->>C: So sánh và cập nhật trạng thái Application
    opt Có yêu cầu và chính sách cho phép sync
        C->>K: Tạo hoặc cập nhật tài nguyên theo luồng sync
    end
```

Sơ đồ mô tả luồng logic, không khẳng định mỗi vòng đều tải source và chạy lại renderer. Cache giúp tái sử dụng kết quả khi thích hợp.

Application controller sử dụng repository server để lấy manifest mong muốn và sử dụng Kubernetes API để quan sát trạng thái cluster. Vì vậy, lỗi sinh manifest và lỗi ghi tài nguyên vào cluster thuộc các chặng khác nhau. [Phân chia công việc giữa controller và repo-server](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/).

API server của Argo CD phục vụ UI/CLI và các thao tác người dùng. Xem diff hoặc xem manifest có thể cần dữ liệu liên quan đến bước render, nhưng UI không phải nơi chạy Helm trên máy người dùng. Một lần `helm template` thành công trên laptop không chứng minh repo-server cũng có đủ công cụ, quyền và đầu vào để thành công.

## 3. Những đầu vào nào xác định manifest?

Xét trích đoạn Application:

```yaml
spec:
  source:
    repoURL: https://git.example.com/platform/catalog-deploy.git
    targetRevision: main
    path: charts/catalog
    helm:
      valueFiles:
        - values-prod.yaml
      parameters:
        - name: image.tag
          value: 1.4.2
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-prod
```

Đây là cấu hình minh họa chart nằm trong Git; cần thay địa chỉ mẫu khi thực hành. Để hiểu kết quả render, cần xét nhiều hơn nội dung `values-prod.yaml`:

| Nhóm đầu vào | Ví dụ | Ảnh hưởng |
| --- | --- | --- |
| Nguồn | Repository hoặc chart source | Chọn tập dữ liệu đầu vào |
| Revision | Commit, nhánh, tag hoặc phiên bản chart | Chọn phiên bản nguồn |
| Đường dẫn | `charts/catalog` | Chọn ứng dụng trong repository |
| Cấu hình công cụ | Values, parameters, patches | Thay đổi nội dung manifest |
| Ngữ cảnh đích | Namespace, khả năng API và phiên bản Kubernetes liên quan | Có thể ảnh hưởng cách template được render |
| Công cụ và phụ thuộc | Helm/Kustomize/plugin, chart dependency hoặc remote base | Có thể ảnh hưởng kết quả hoặc khả năng sinh manifest |

Tham chiếu các trường này trong [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Một công thức tư duy hữu ích là:

```text
manifest = render(source@revision, path, cấu hình Application,
                  phiên bản công cụ, các đầu vào phụ thuộc)
```

Cùng một repository không có nghĩa hai Application phải sinh cùng manifest. Nếu chúng dùng values, overlay, namespace hoặc revision khác nhau thì kết quả có thể khác nhau một cách hợp lệ.

## 4. Chặng lấy nguồn: từ URL tới dữ liệu đúng revision

Đối với nguồn Git, repo-server cần giải quyết một chuỗi câu hỏi:

1. URL có đúng loại nguồn và đúng repository không?
2. Có kết nối được tới máy chủ nguồn không?
3. Có xác thực và kiểm tra danh tính máy chủ được không?
4. Git reference được chọn có tồn tại và trỏ tới commit nào?
5. Dữ liệu source tại revision đó đã sẵn sàng cho bước render chưa?
6. Đường dẫn Application yêu cầu có tồn tại trong source không?

Các bước thực tế có thể tận dụng bản clone hoặc dữ liệu đã cache. Với nhánh hay tag cần resolve, hoạt động truy vấn Git vẫn có thể diễn ra dù không cần tải lại toàn bộ repository.

### Phân biệt mạng, xác thực và trust

| Hiện tượng | Câu hỏi cần kiểm tra |
| --- | --- |
| Không resolve được hostname | DNS và cấu hình mạng từ môi trường repo-server có đúng không? |
| Kết nối timeout | Egress, proxy, firewall và máy chủ nguồn có hoạt động không? |
| Authentication failed | Credential có đúng loại, còn hiệu lực và có quyền repository không? |
| Chứng chỉ TLS không được tin cậy | CA hoặc cấu hình trust có phù hợp máy chủ nguồn không? |
| SSH host key không được chấp nhận | Dữ liệu known hosts đã được quản lý đúng chưa? |
| Revision không tìm thấy | Application có dùng đúng nhánh, tag hoặc commit không? |

Argo CD hỗ trợ các cách cấu hình credential cho repository riêng tư, cũng như trust cho TLS và SSH. Cần kiểm tra đúng cấu hình mà Argo CD sử dụng; việc tài khoản cá nhân clone được repository ở máy khác chỉ xác nhận môi trường đó hoạt động. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Quyền đọc Git và quyền ghi lên cluster là hai lớp riêng. Cấp thêm quyền Kubernetes cho controller không sửa được token Git hết hạn. Ngược lại, kết nối Git thành công không chứng minh controller được phép tạo mọi loại tài nguyên ở đích.

## 5. Chặng sinh manifest theo loại nguồn

### 5.1. YAML trực tiếp

Với nguồn dạng directory, đầu vào đã gần với manifest cuối cùng. Repository server vẫn phải đọc đúng tập file, phân tích dữ liệu và trả về những tài nguyên phù hợp với cấu hình nguồn. Một thư mục chứa cả YAML tài liệu, template chưa render và manifest Kubernetes cần được tổ chức hoặc chọn lọc rõ ràng.

Tự động nhận diện công cụ dựa trên nội dung nguồn không thay thế việc hiểu loại source. Nếu có nhiều dấu hiệu công cụ hoặc cấu hình không phù hợp, hãy kiểm tra loại nguồn Application thực sự chọn. [Tool Detection](https://argo-cd.readthedocs.io/en/stable/user-guide/tool_detection/).

### 5.2. Helm

Với Helm, repository server phối hợp gọi công cụ render chart bằng `helm template` cùng đầu vào của Application. Helm được dùng để tạo manifest, còn vòng đời triển khai do Argo CD quản lý. [Tích hợp Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

Các nguyên nhân render khác kỳ vọng thường gặp:

- Đọc nhầm values file hoặc nhầm thứ tự values.
- Có tham số override làm thay đổi giá trị cuối cùng.
- Chart dependency không tải được hoặc không đúng phiên bản.
- Template yêu cầu giá trị còn thiếu hoặc tạo YAML sai cấu trúc.
- Dùng ngẫu nhiên hoặc đầu vào thay đổi trong lúc render, làm kết quả khó ổn định.

Container registry chứa image ứng dụng và repository chứa chart là những nguồn có vai trò khác nhau. Repo-server đọc dòng `image: ...` trong manifest nhưng không vì vậy phải tải các lớp image của workload như kubelet.

### 5.3. Kustomize

Với Kustomize, đường dẫn Application thường trỏ tới overlay cần triển khai. Kustomize đọc `kustomization.yaml`, kết hợp resources, patches và các biến đổi để tạo manifest. [Tích hợp Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Ví dụ:

```text
apps/catalog/base/          → Deployment và Service dùng chung
apps/catalog/overlays/dev/  → namespace dev, hai replica
apps/catalog/overlays/prod/ → namespace prod, bốn replica
```

Application trỏ tới overlay prod cần nhận manifest sau biến đổi của prod. Khi số replica thực tế trong manifest đích là bốn, việc base còn ghi một không phải lỗi repo-server.

Remote base và dependency bổ sung thêm nguồn dữ liệu. Kết nối thành công tới repository chính chưa chứng minh tất cả nguồn phụ đều truy cập được hoặc bất biến theo thời gian.

### 5.4. Config Management Plugin

Nếu cần công cụ tùy biến, Argo CD hỗ trợ Config Management Plugin, thường được triển khai bằng sidecar trong Pod repo-server. Plugin cần có executable, cấu hình và đầu vào cần thiết; bước generate trả về manifest hợp lệ. [Config Management Plugins](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

Một hợp đồng vận hành quan trọng của plugin là:

```text
stdout   → manifest để Argo CD đọc
stderr   → thông tin chẩn đoán thích hợp
exit code khác 0 → báo bước thực thi thất bại
```

Không trộn thông báo tùy ý vào stdout chứa manifest. Cũng không được biến lỗi renderer thành kết quả rỗng nhưng thành công: tập manifest rỗng có ý nghĩa vận hành khác với lỗi sinh manifest, đặc biệt khi có chính sách xóa tài nguyên.

## 6. Cache giúp gì và không chứng minh điều gì?

Có thể phân biệt hai loại dữ liệu để hiểu hành vi:

| Dữ liệu được tái sử dụng | Mục đích |
| --- | --- |
| Dữ liệu repository và working files | Giảm chi phí tải nguồn và chuẩn bị nội dung |
| Kết quả manifest hoặc thông tin liên quan đã cache | Giảm số lần chạy renderer và truy vấn lặp lại |

Argo CD dùng cache để giảm công việc; cache không phải nguồn trạng thái mong muốn thay thế Git. Những thay đổi như remote base không pin hoặc chart bị sửa mà không đổi phiên bản có thể khiến đầu vào thực tế thay đổi mà source chính trông như vẫn giữ nguyên. [Cache và hiệu năng repo-server](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/).

Ví dụ: repository chính vẫn ở commit A nhưng Kustomize tham chiếu một nhánh remote đang tiếp tục đổi. Cùng commit A không đủ mô tả mọi đầu vào render. Cách cải thiện khả năng tái tạo là quản lý phiên bản của dependency, thay vì chỉ thường xuyên xóa cache.

### Refresh và hard refresh

Có thể yêu cầu cập nhật thông tin Application bằng CLI:

```bash
argocd app get catalog-prod --refresh
argocd app get catalog-prod --hard-refresh
```

`--hard-refresh` bao gồm cập nhật dữ liệu Application và target manifests cache. Đây là công cụ hữu ích khi cần kiểm tra lại kết quả sinh manifest sau khi xử lý lỗi hoặc thay đổi đầu vào ngoài Git chính. [Lệnh argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

Lệnh refresh không trực tiếp là yêu cầu sync. Tuy nhiên, nếu việc so sánh mới phát hiện khác biệt và automated sync được bật, controller có thể tiếp tục đồng bộ theo policy. Hard refresh cũng có thể làm hệ thống phải thực hiện thêm công việc; không nên dùng thao tác lặp liên tục để che nguyên nhân render không ổn định.

## 7. Vì sao repo-server có thể trở thành nút thắt?

Sinh manifest có thể tốn CPU, bộ nhớ, I/O, số tiến trình và kết nối mạng. Nhiều Application cùng render, một monorepo lớn, chart phức tạp hoặc plugin tải nhiều dependency đều có thể làm thời gian phản hồi tăng.

Một số điểm cấu hình cần nhận diện trong tài liệu vận hành:

- `--parallelismlimit` giới hạn số lần sinh manifest chạy đồng thời.
- `TMPDIR` liên quan vị trí dữ liệu tạm; cần theo dõi dung lượng thực tế của volume chứa dữ liệu làm việc.
- `ARGOCD_EXEC_TIMEOUT` giới hạn thời gian thực thi công cụ; với CMP cần xét cấu hình ở sidecar.
- Timeout phía thành phần gọi repo-server cũng cần phù hợp với thời gian xử lý.

Tên và giá trị triển khai phải đối chiếu theo phiên bản và cách cài đặt, thay vì sao chép một bộ giá trị chung. [Hướng dẫn mở rộng Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/), [timeout của CMP](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

Ví dụ: renderer cần thời gian lâu hơn giới hạn chờ phía controller. Chỉ tăng timeout của tiến trình render chưa đủ nếu bên gọi đã hủy yêu cầu trước khi kết quả trả về. Ngược lại, tăng mọi timeout không giúp một command bị treo hoặc một dependency không truy cập được.

Khi cân nhắc tăng concurrency hoặc replica, hãy kiểm tra giới hạn thật. Nhiều render đồng thời có thể giảm thời gian chờ nhưng làm tăng đỉnh bộ nhớ, tải lên Git và I/O. Tăng replica cũng không sửa được một template sai cú pháp.

## 8. Quan sát và chẩn đoán theo chặng

Một trình tự điều tra có ích:

1. Ghi nhận Application, thời điểm, revision, source path và lỗi đầy đủ.
2. Phân loại lỗi xảy ra ở resolve revision, fetch source, đọc dependency, render hay giao tiếp nội bộ.
3. Kiểm tra logs và sự kiện của repo-server; nếu có CMP, kiểm tra đúng sidecar liên quan.
4. Đối chiếu cấu hình Application với kết quả manifest hoặc lỗi thực tế.
5. Tái hiện với cùng đầu vào và công cụ khi cần.
6. Sau khi sửa nguyên nhân, cập nhật phép so sánh và kiểm tra lại.

Các lệnh quan sát dưới đây giả định tên Deployment và label theo cài đặt thông dụng; cần điều chỉnh nếu hệ thống đổi tên hoặc namespace:

```bash
argocd app get catalog-prod
argocd app manifests catalog-prod
kubectl -n argocd get pods -l app.kubernetes.io/name=argocd-repo-server
kubectl -n argocd logs deployment/argocd-repo-server -c argocd-repo-server --since=10m
kubectl -n argocd describe pod <repo-server-pod>
```

CLI và `kubectl` cần kết nối đúng Argo CD và cluster quản lý. Khi có nhiều replica, phải đối chiếu logs của những Pod xử lý yêu cầu liên quan; log của một Pod bất kỳ có thể chưa chứa lỗi cần tìm.

| Dấu hiệu | Hướng điều tra ban đầu |
| --- | --- |
| `authentication required` hoặc tương tự | Credential và quyền đọc source |
| Không resolve được revision | Nhánh/tag/commit, URL và trạng thái remote |
| Không tìm thấy path | Đường dẫn tại đúng revision, chữ hoa/thường và cấu trúc repository |
| Template hoặc patch thất bại | Đầu vào render, tool version, selector và cú pháp |
| `context deadline exceeded` | Thời gian chờ, hàng đợi, network, render chậm hoặc bị treo |
| Pod repo-server bị OOMKilled | Đỉnh bộ nhớ, số render song song và kích thước đầu vào |
| Dữ liệu tạm không ghi được | Dung lượng, quyền volume và tình trạng node/storage |
| Render thành công nhưng apply bị từ chối | Chuyển sang điều tra sync, API và quyền cluster |

Đây là định hướng phân loại, không phải ánh xạ một lỗi với duy nhất một nguyên nhân. Chẳng hạn timeout có thể bắt nguồn từ mạng chứ không phải CPU.

## 9. So sánh render local với render của Argo CD

Để kiểm tra cấu hình Kustomize tại repository local:

```bash
kubectl kustomize apps/catalog/overlays/prod
```

Để minh họa render chart nằm trong Git:

```bash
helm template catalog-prod ./charts/catalog \
  --namespace catalog-prod \
  -f ./charts/catalog/values-prod.yaml \
  --set image.tag=1.4.2
```

Các lệnh này giúp tái hiện phần render, không đồng nghĩa đang tạo chính xác mọi tham số Argo CD sử dụng. Khi local thành công nhưng repo-server thất bại, hãy so sánh:

- Cùng commit và đủ những file dependency chưa?
- Cùng tool version và build options chưa?
- Có cùng values, parameters, namespace và ngữ cảnh API cần thiết chưa?
- Network và credential của môi trường repo-server có truy cập được nguồn phụ không?
- Plugin có cùng executable, biến môi trường và quyền đọc file không?

Ví dụ, laptop dùng file values chưa commit sẽ sinh cấu hình mà repo-server không thể thấy. Sửa lỗi cần đưa đầu vào hợp lệ vào nguồn quản lý hoặc cấu hình thích hợp, thay vì sửa tạm working files bên trong Pod repo-server.

## 10. Ranh giới tin cậy của bước render

Repository không chỉ chứa dữ liệu thụ động: chart, Kustomize và plugin có thể khiến công cụ thực thi hoặc đọc các đầu vào khác trong quá trình sinh manifest. Quyền ghi vào source được Argo CD tin cậy vì thế có ảnh hưởng tới cả nội dung triển khai và môi trường render. [Bảo mật Git/Helm và tool invocation](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/).

Đối với repo-server, các quyết định thực tế gồm giới hạn nguồn được chấp nhận, quản lý credential đọc nguồn, kiểm soát plugin và các công cụ được cung cấp, cùng chính sách mạng cho những dependency cần thiết. Credential của plugin hoặc dữ liệu Secret sau render cũng cần được xem là thông tin nhạy cảm trong logs và công cụ quan sát.

Không cần đưa quyền cluster rộng vào plugin chỉ để nó render YAML. Nếu công cụ render cần truy cập bên ngoài, phải hiểu đó là dependency nào và vì sao cần quyền đó. Việc chia rõ bước tạo manifest với bước apply giúp đánh giá quyền dễ hơn.

## 11. Repo-server ngừng hoạt động ảnh hưởng thế nào?

Workload đã được tạo trong cluster tiếp tục do Kubernetes quản lý. Một lần repo-server lỗi không tự làm các Pod ứng dụng bị xóa hoặc ngừng chạy. Tuy nhiên, những thao tác cần lấy mới hoặc tạo manifest có thể thất bại, khiến việc đối soát và phân phối thay đổi bị cản trở.

Không nên suy luận rằng Git đang khả dụng thì mọi chức năng CD vẫn hoạt động: các chặng lấy nguồn, render và giao tiếp nội bộ cũng phải hoạt động. Ngược lại, không nên xử lý một lỗi render bằng cách can thiệp ngay vào Pod ứng dụng khi chưa có bằng chứng workload là nguồn lỗi.

Với vận hành thực tế, cần quan sát cả thời gian yêu cầu, lỗi Git/render, tải hệ thống và tài nguyên Pod. Argo CD có các metrics liên quan đến repo-server và Git để hỗ trợ việc này. [Tài liệu Metrics](https://argo-cd.readthedocs.io/en/stable/operator-manual/metrics/).

## 12. Tình huống thực hành tư duy

Application `catalog-prod` dùng chart trong Git. Người phát triển báo rằng `helm template` trên laptop thành công, nhưng Argo CD trả lỗi sinh manifest sau một thay đổi dependency.

Hãy trả lời:

1. Vì sao chưa thể kết luận repo-server bị lỗi phần mềm?
2. Cần ghi nhận revision và bộ values nào để tái hiện?
3. Vì sao clone được repository chính chưa chứng minh dependency cũng tải được?
4. Nếu tăng timeout nhưng controller vẫn hết thời gian chờ, cần kiểm tra lớp nào?
5. Có nên sửa file trực tiếp trong working directory của repo-server để giữ cấu hình lâu dài không?

Gợi ý: môi trường local có thể khác commit, tool, credential hoặc dữ liệu chưa commit; source phụ có kết nối và quyền riêng; timeout của renderer và bên gọi là hai lớp; working directory là dữ liệu phục vụ xử lý, còn thay đổi bền vững cần được lưu trong nguồn hoặc cấu hình quản lý thích hợp.

Khi nhìn vào repo-server, hãy theo dõi chuỗi **đầu vào Application → lấy đúng nguồn → render đúng công cụ → trả manifest hoặc lỗi rõ ràng**. Chuỗi này là cơ sở để tách vấn đề cấu hình nguồn khỏi vấn đề đồng bộ và vận hành workload Kubernetes.