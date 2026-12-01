# Đối chiếu manifest được render trước khi nâng phiên bản chart

## Mục tiêu bài học

Sau bài này, bạn có thể render hai phiên bản chart với đầu vào được xác định, phân biệt so sánh cấu hình cũ–mới với so sánh desired–live, và đọc diff theo tác động tài nguyên. Bạn cũng sẽ biết những gì một bản diff chưa chứng minh được trước khi nâng cấp.

Bài thuộc chương **Helm** của module `DEVOPS_ARGO_CD`. Trọng tâm là chuẩn bị bằng chứng cho quyết định nâng chart; không lấy việc template chạy thành công hoặc version tăng ít làm tiêu chí duy nhất để triển khai.

## 1. Nâng chart có thể thay đổi toàn bộ tập manifest

Một chart mới có thể thay đổi:

- Image, argument, biến môi trường hoặc giá trị mặc định.
- Tên và namespace tài nguyên.
- Label, selector và reference giữa các tài nguyên.
- Quyền RBAC, service account và security context.
- PVC, CRD, hook hoặc dependency.
- Điều kiện khiến tài nguyên xuất hiện hoặc biến mất.

Ví dụ, Git chỉ có diff một dòng từ `targetRevision: 1.4.2` sang `1.4.3`, nhưng manifest có thể thêm ClusterRole hoặc đổi tên Service. Review source cho biết **đã chọn gì**; review manifest cho biết **lựa chọn đó sinh cấu hình nào**.

Trong Argo CD, Helm tạo manifest để hệ thống so sánh và đồng bộ. Vì vậy, kết quả render là một điểm kiểm tra quan trọng giữa quyết định chọn version và thay đổi cluster. [Helm trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

## 2. Có ba bản trạng thái cần phân biệt

```mermaid
flowchart LR
    O[Manifest mong muốn từ bản cũ] --> S[So sánh nguồn cũ–mới]
    N[Manifest mong muốn từ bản mới] --> S
    N --> D[So sánh ứng viên–live]
    L[Tài nguyên live hiện tại] --> D
```

| So sánh | Trả lời câu hỏi |
| --- | --- |
| Render cũ với render mới | Nâng chart/values làm desired thay đổi gì? |
| Desired hiện tại với live | Cluster có drift hoặc thay đổi chưa đồng bộ gì? |
| Render ứng viên với live | Nếu chọn ứng viên, hiện cần thay đổi gì trên cluster? |

Ba kết quả có thể khác nhau. Live có thể chứa default do API thêm, thay đổi từ controller, drift thủ công hoặc một bản chưa trùng với revision mà spec đang yêu cầu.

Đừng lấy toàn bộ diff với live gán cho chart mới. Cũng đừng dùng hai file render giống nhau để kết luận live đã khớp hoặc workload đang hoạt động đúng.

## 3. Ghi lại tập đầu vào trước khi render

Một bản so sánh có ích cần chỉ rõ:

| Đầu vào | Điều cần giữ hoặc ghi nhận |
| --- | --- |
| Nguồn chart | Repository/registry/Git path chính xác |
| Version/revision | Bản cũ và ứng viên thật đã xác minh |
| Values | File, thứ tự file và revision của chúng |
| Override | valuesObject, values, parameters và đầu vào liên quan |
| Release name | Giữ nhất quán nếu không chủ đích đổi tên |
| Namespace | Namespace render và namespace đích thực tế |
| Dependency | Lock và nội dung dependency được chọn |
| Công cụ/ngữ cảnh | Helm, plugin, Kubernetes/API capabilities liên quan |

Đầu tiên có thể giữ nguyên values để thấy tác động riêng của chart. Nếu chart mới yêu cầu values mới, cần một lần render ứng viên với values đã điều chỉnh và một bản giải thích riêng cho phần thay đổi đó.

```text
R(chart cũ, values cũ)
R(chart mới, values cũ)  → quan sát tác động của chart khi khả thi
R(chart mới, values mới) → trạng thái ứng viên thực sự muốn triển khai
```

Nếu values cũ không còn hợp lệ, lỗi render/schema cũng là thông tin nâng cấp cần xử lý. Không bỏ validation chỉ để tạo được một file YAML cho đủ quy trình.

## 4. Xác nhận bản cũ thực sự là bản nào

Trước khi so sánh, đọc Application, source, operation và lịch sử phù hợp:

```bash
argocd app get catalog-lab --refresh
argocd app history catalog-lab
argocd app manifests catalog-lab
```

Các tên trong ví dụ cần khớp Application thật. Nếu source theo nhánh hoặc constraint di động, ghi nhận version/commit đã resolve. Nếu lần sync thành công trước khác target hiện tại, phải chọn baseline rõ ràng.

Ví dụ:

```text
Spec đang yêu cầu chart 1.4.3
Lần triển khai thành công trước là 1.4.2
Ứng viên cần review là 1.4.4
```

Khi đó, “bản cũ” có thể nghĩa là desired hiện tại 1.4.3 hoặc bản đã triển khai 1.4.2. Hãy ghi rõ điều bạn đang so, thay vì gọi chung là current.

Lịch sử không thay cho việc đọc các đầu vào ngoài chart version. Values và cấu hình Application cũng cần được đối chiếu để tái hiện đúng.

## 5. Render hai version từ Helm repository với cùng đầu vào

Giả sử repository `platform` đã được đăng ký trên môi trường kiểm tra, có chart `catalog` với hai version thật và file `environments/lab.yaml` đã được review. Chuẩn bị thư mục `review` trước khi ghi kết quả.

```bash
helm template catalog-lab platform/catalog --version 1.4.2 --namespace catalog-lab --values environments/lab.yaml --include-crds > review/catalog-1.4.2.yaml
helm template catalog-lab platform/catalog --version 1.4.3 --namespace catalog-lab --values environments/lab.yaml --include-crds > review/catalog-1.4.3.yaml
```

Tên repository, chart và version ở đây là giả định, phải thay theo nguồn thật. Với nguồn riêng tư, chuẩn bị quyền đọc bằng cơ chế được phép; không đặt credential thật vào các lệnh minh họa.

`helm template` render local; `--include-crds` đưa CRD vào đầu ra khi phù hợp. Không có bước apply trong các lệnh này. Đối chiếu option, công cụ và khả năng API với môi trường Argo CD để kết quả có ý nghĩa. [helm template](https://helm.sh/docs/helm/helm_template/).

Nếu chart nằm trong Git, chuẩn bị hai nội dung source đã chọn ở các thư mục riêng, dựng dependency theo lock phù hợp rồi render cùng release/namespace/values. Không render cùng một checkout hai lần và chỉ đổi tên file đầu ra rồi gọi đó là so hai version.

Các file manifest có thể chứa dữ liệu Secret. Lưu và chia sẻ chúng bằng cơ chế kiểm soát truy cập phù hợp, không đưa bản chứa bí mật vào repository công khai hoặc log rộng.

## 6. So hai file render và đọc theo tài nguyên

Có thể dùng Git để so file trên đĩa:

```bash
git diff --no-index -- review/catalog-1.4.2.yaml review/catalog-1.4.3.yaml
```

Chế độ no-index so hai đường dẫn, kể cả ngoài lịch sử Git. Mã thoát biểu thị có diff không đồng nghĩa lệnh render đã hỏng; cần phân biệt khác biệt nội dung với lỗi công cụ. [git diff](https://git-scm.com/docs/git-diff).

Diff dòng là điểm khởi đầu. Thứ tự YAML document, thứ tự key, comment hoặc định dạng có thể tạo nhiễu. Hãy nhóm tài nguyên theo loại/group, namespace và name, rồi xem tài nguyên nào:

1. Được thêm.
2. Bị loại khỏi desired.
3. Giữ định danh nhưng thay field.
4. Có thể được tạo lại vì định danh hoặc field bất biến thay đổi.

Không loại toàn bộ labels/annotations để làm diff ngắn hơn. Chúng có thể tham gia selector, tracking, checksum kích hoạt rollout hoặc cấu hình tích hợp. Chỉ giảm nhiễu khi hiểu field và giữ được thông tin có ý nghĩa.

## 7. Xem bản ứng viên qua cơ chế render của Argo CD

Với Application đơn nguồn, CLI hỗ trợ xem manifest tại revision cụ thể:

```bash
argocd app manifests catalog-lab --revision 1.4.2
argocd app manifests catalog-lab --revision 1.4.3
```

Hai lệnh có thể cung cấp hai đầu ra để so desired cũ–mới trong ngữ cảnh Application. [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Version ở đây dành cho ví dụ nguồn Helm repository. Với source Git, revision phải là reference/commit Git phù hợp. Lệnh vẫn dùng cấu hình Application liên quan, nên không tự giả lập mọi values mà một PR tương lai dự định thay.

Để xem ứng viên so với live:

```bash
argocd app diff catalog-lab --revision 1.4.3
```

Lệnh diff so target được chọn với live; nó không phải phép so trực tiếp 1.4.2 với 1.4.3 và không phải lệnh sync. Theo command reference, Kubernetes Secret bị bỏ qua trong diff này; mã thoát khi có khác biệt cũng cần phân biệt với lỗi chung. [app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Với multiple sources, dùng cách chọn revision đúng source theo CLI/phiên bản. Không lấy một revision đơn đại diện cho cả chart và repository values. Nếu cần đổi cả values, phải chuẩn bị preview/local render hoặc nguồn ứng viên chứa đúng tổ hợp đó.

## 8. Review thay đổi định danh và tài nguyên bị loại trước

Ví dụ diff mong muốn:

```diff
 kind: Service
 metadata:
-  name: catalog
+  name: catalog-api
```

Đây có thể là một Service mới và Service cũ không còn trong desired, không chỉ là đổi chữ hiển thị. Cần kiểm tra Ingress, client, DNS, endpoint reference và chính sách prune.

Các câu hỏi cần trả lời:

- Name/namespace hoặc loại tài nguyên có đổi không?
- Có tài nguyên tên cố định cấp cluster gây xung đột không?
- Tài nguyên cũ sẽ còn lại, được prune hay được bảo vệ theo cấu hình nào?
- Có Application hoặc controller khác quản lý cùng đối tượng không?
- Những reference nào phải chuyển đồng thời?

Prune quyết định xử lý tài nguyên đã không còn trong desired theo policy. Một file render mới không tự chứng minh tài nguyên cũ sẽ được giữ an toàn hoặc bị xóa đúng ý. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Đặc biệt, nếu namespace hoặc tài nguyên dùng chung thay vòng đời, phạm vi tác động có thể lớn hơn một workload.

## 9. Review spec theo tác động vận hành

| Nhóm thay đổi | Điểm cần đọc |
| --- | --- |
| Workload | Image, command/args, env, probes, resources và replica |
| Selector/nhãn | Selector có khớp Pod template; có field bất biến thay không? |
| Mạng | Service port/type, Ingress host/path/TLS và NetworkPolicy |
| Quyền | ServiceAccount, Role/ClusterRole, binding và security context |
| Dữ liệu | PVC, storageClass, access mode, mount và reference Secret |
| CRD/custom resource | Schema, API version, trình tự và tương thích controller |
| Hook/Job | Thao tác có tác dụng phụ, điều kiện chạy và tính lặp lại |
| Dependency | Chart con mới, version thực tế và điều kiện bật/tắt |

Ví dụ một thay đổi request CPU có thể tác động scheduling; một thay đổi readiness probe có thể khiến Pod không được đưa vào backend; một RoleBinding mới có thể mở rộng quyền. Hãy giải thích ý nghĩa thay vì chỉ đếm số dòng thêm/bớt.

Một số field có giới hạn cập nhật của Kubernetes. Với Deployment, selector không phải field có thể thay tùy ý sau khi tạo. [Deployment selector updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#label-selector-updates).

Đừng coi Force/Replace là bước chuẩn để vượt mọi lỗi nâng cấp. Nếu cần thay thế tài nguyên, phải đánh giá vòng đời, thời gian gián đoạn và dữ liệu trước.

## 10. Values cũ có thể che hoặc làm lộ thay đổi mặc định

Giả sử chart cũ có mặc định:

```yaml
mode: passive
```

Chart mới đổi thành:

```yaml
mode: active
```

Nếu file môi trường không đặt mode, manifest có thể đổi theo mặc định mới dù values của đội không có diff. Nếu file môi trường đã ghi đè mode, kết quả có thể giữ nguyên.

Ngược lại, một key values bị đổi tên có thể không còn được template đọc. Nếu schema không bắt lỗi, key cũ có thể tồn tại trong file nhưng không còn tác dụng. Vì vậy, cần xem schema, hướng dẫn migration và manifest cuối cùng.

Nếu chấp nhận values mới, hãy trình bày hai phần: chart thay đổi gì và đội chủ động thay cấu hình gì. Không trộn hai nguồn thay đổi rồi gọi tất cả là tác động không tránh khỏi của nâng version.

## 11. Thực hành hai chart chỉ sinh ConfigMap

Tạo hai nội dung chart ở thư mục riêng và một file values chung:

```text
lab/
├── old/catalog/
│   ├── Chart.yaml
│   ├── values.yaml
│   └── templates/configmap.yaml
├── new/catalog/
│   ├── Chart.yaml
│   ├── values.yaml
│   └── templates/configmap.yaml
├── values/lab.yaml
└── review/
```

Chart.yaml bản cũ:

```yaml
apiVersion: v2
name: catalog
version: 0.1.0
type: application
```

Bản mới có cùng name/type nhưng version `0.2.0`. Đây là hai chart tự tạo trong lab, không phải version của một gói công khai.

Values mặc định bản cũ:

```yaml
message: Default from old chart
mode: passive
```

Values mặc định bản mới:

```yaml
message: Default from new chart
mode: active
```

File dùng chung `lab/values/lab.yaml`:

```yaml
message: Configuration selected for lab
```

Template bản cũ:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-config
  namespace: {{ .Release.Namespace }}
data:
  message: {{ .Values.message | quote }}
  mode: {{ .Values.mode | quote }}
```

Template bản mới giống bản cũ và thêm một key trong data:

```yaml
  schemaVersion: "2"
```

Đặt key đúng thụt lề cùng message/mode. Chart chỉ sinh ConfigMap, chưa có ứng dụng nào sử dụng dữ liệu đó; bài tập tập trung vào cách đọc desired thay đổi.

## 12. Render lab và giải thích từng khác biệt

Từ thư mục chứa lab, chạy:

```bash
helm template catalog-lab ./lab/old/catalog --namespace catalog-lab --values ./lab/values/lab.yaml > ./lab/review/old.yaml
helm template catalog-lab ./lab/new/catalog --namespace catalog-lab --values ./lab/values/lab.yaml > ./lab/review/new.yaml
git diff --no-index -- ./lab/review/old.yaml ./lab/review/new.yaml
```

Kết quả về data dự kiến:

```diff
 data:
   message: "Configuration selected for lab"
-  mode: "passive"
+  mode: "active"
+  schemaVersion: "2"
```

Hãy giải thích:

- message không đổi vì file môi trường ghi đè mặc định của cả hai chart.
- mode đổi vì file môi trường chưa đặt key đó và mặc định chart mới khác.
- schemaVersion xuất hiện vì template mới chủ động sinh thêm field.
- Định danh ConfigMap vẫn giữ nguyên nếu template name/namespace không đổi.

Sau đó tạo một file values ứng viên có thêm `mode: passive`, render chart mới bằng file ấy và so lại. Bạn đã chủ động thay đầu vào để giữ hành vi mong muốn; chỉ kiểm tra thành công YAML chưa chứng minh một ứng dụng thật hỗ trợ schema mới.

Có thể dự đoán thêm: nếu template mới đổi name thành `{{ .Release.Name }}-v2-config`, danh sách tài nguyên sẽ thay thế nào? Chỉ render để quan sát; không cần apply hoặc xóa tài nguyên để hoàn thành bài tập.

## 13. Diff chưa thay thế kiểm chứng tương thích

Các giới hạn cần hiểu:

| Bằng chứng | Chưa tự chứng minh |
| --- | --- |
| Render thành công | Kubernetes chấp nhận mọi resource và quyền phù hợp |
| Diff nhỏ | Tác động vận hành nhỏ |
| Hai render giống nhau | Live đang khớp hoặc ứng dụng phục vụ đúng |
| app diff không có thay đổi | Secret và mọi dữ liệu bên ngoài đều đã được kiểm tra |
| Workload Healthy | Migration, chức năng và đường đi người dùng đều đúng |

Helm render local không thực hiện đầy đủ mọi kiểm tra server-side; template phụ thuộc API capabilities cũng cần ngữ cảnh phù hợp. Với chart có migration/hook, cần đọc hành vi của phiên bản Argo CD và chart thực tế, không giả định giống Helm CLI trong mọi chi tiết.

Tùy thay đổi, bổ sung kiểm tra schema/API, môi trường thử nghiệm, migration hoặc kiểm tra chức năng phù hợp. Độ sâu kiểm chứng nên theo tác động đã tìm được trong review.

## 14. Đưa kết quả review thành quyết định nâng cấp có thể truy vết

Một mô tả thay đổi hữu ích nên ghi:

```text
Chart: nguồn cụ thể, version cũ → version mới
Values: revision và các thay đổi chủ động
Dependency: những gói/version thay đổi
Manifest: tài nguyên thêm/bỏ và các field có tác động
Kiểm chứng: kết quả render, diff, tương thích/chức năng phù hợp
Thực hiện: policy sync, phạm vi và tiêu chí quan sát
Khôi phục: tổ hợp chart/values có thể chọn lại và giới hạn dữ liệu
```

Đưa thay đổi vào nguồn sở hữu Application hoặc dữ liệu ApplicationSet tương ứng. Với automated sync, thay desired đã được chấp nhận có thể dẫn tới triển khai theo policy; hoàn tất preview/review cần thiết trước bước đó.

Không sửa target production sang version mới chỉ để xem diff rồi hy vọng nó chưa sync. Dùng các cơ chế quan sát ứng viên hoặc môi trường kiểm tra được chuẩn bị đúng phạm vi.

Sau khi triển khai được cho phép theo quy trình, đọc operation, trạng thái tài nguyên và kiểm tra chức năng. Nếu có thay đổi dữ liệu không thể đảo ngược đơn giản, rollback chart cũ không tự bảo đảm khôi phục dữ liệu.

## 15. Những lỗi đối chiếu thường gặp

| Lỗi | Cách sửa cách tiếp cận |
| --- | --- |
| Chỉ review dòng chart version | Xem manifest của hai tổ hợp đầu vào |
| Render cũ/mới bằng values khác nhưng không ghi nhận | Tách tác động chart và values có chủ đích |
| Đổi releaseName trong một lệnh | Giữ tên/namespace nhất quán hoặc phân tích riêng đổi định danh |
| Gộp drift live vào thay đổi chart | Phân biệt ba phép so sánh |
| Bỏ labels/annotations hàng loạt | Đọc ý nghĩa từng nhóm field trước khi giảm nhiễu |
| Không thấy Secret trong app diff nên cho là không đổi | Dùng kênh kiểm tra Secret thích hợp với quyền bảo vệ |
| Không có diff nên bỏ qua migration | Đọc release notes, hành vi hook và dữ liệu |
| Dùng hard refresh để chữa values sai | Sửa nguồn/đầu vào gây lỗi, rồi render lại |

## 16. Tự kiểm tra

Một Application đã triển khai chart A. Git đang yêu cầu chart B nhưng chưa sync, đội muốn nâng lên C và đồng thời sửa values. Live còn có một thay đổi thủ công ở Deployment.

Hãy đề xuất:

1. Chọn những baseline nào để so và vì sao?
2. Làm sao tách thay đổi chart khỏi values và drift?
3. Những đầu vào nào phải cố định để render có thể đối chiếu?
4. Phải đọc gì khi Service đổi tên hoặc PVC biến mất khỏi desired?
5. Vì sao app diff không có thay đổi chưa đủ cho kết luận mọi Secret hoặc migration đều an toàn?

Hoàn thành bài khi bạn có thể trình bày **ứng viên sinh manifest gì khác, khác biệt nào có tác động và bằng chứng nào còn cần trước khi đưa nó vào cluster**. Khi đó review nâng chart dựa trên trạng thái cụ thể, không dựa vào độ dài số version.