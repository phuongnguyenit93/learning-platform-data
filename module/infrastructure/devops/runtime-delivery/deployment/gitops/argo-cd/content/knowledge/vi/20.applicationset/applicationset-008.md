# Kiểm tra tập Application dự kiến trước khi áp dụng thay đổi

## Mục tiêu và tình huống mở đầu

Một pull request chỉ đổi đường dẫn generator hoặc một trường trong template ApplicationSet. Diff của file parent có thể rất ngắn, nhưng đầu ra có thể khác hàng chục Application: ứng dụng mới được tạo, ứng dụng cũ không còn thuộc tập, revision thay đổi hoặc destination chuyển sang cluster khác.

Ngay cả khi số lượng trước và sau bằng nhau, thay đổi vẫn có thể có tác động lớn. Hai Application cũ bị thay bằng hai tên mới không tương đương với cập nhật tại chỗ. Một tên mới cũng có thể trùng với Application đang được một chủ thể khác quản lý.

Bài học thuộc phạm vi DEVOPS_ARGO_CD: Git làm nguồn trạng thái mong muốn, ApplicationSet sinh Application và Argo CD đối soát workload với Kubernetes. Mục tiêu là biến một thay đổi parent thành **tập tác động cụ thể có thể review trước khi áp dụng**.

Sau bài học, người học có thể:

- Sinh tập Application dự kiến bằng công cụ phù hợp với phiên bản.
- Phân biệt generate, ApplicationSet dry-run, Kubernetes dry-run và workload diff.
- So sánh đầu ra cũ, đầu ra đề xuất và trạng thái live.
- Phân loại tạo mới, cập nhật, không còn được sinh và xung đột ownership.
- Kiểm tra destination, source, policy và vòng đời ngoài việc đếm tên.
- Ghi lại nguồn dữ liệu động và thời điểm preview.
- Đưa ra quyết định triển khai dựa trên bằng chứng, không chỉ dòng “lệnh thành công”.

Các ca lab là kỳ vọng cần kiểm chứng trên môi trường của người học. Bài không khẳng định đã thực thi các lệnh trên cluster cụ thể.

## 1. Xác định thứ cần kiểm tra

### 1.1. Có ba trạng thái khác nhau

Gọi:

~~~text
G0 = tập Application được sinh từ khai báo cũ.
G1 = tập Application được sinh từ khai báo đề xuất.
L  = các Application live hiện do parent quản lý.
~~~

Ba phép so sánh phục vụ ba câu hỏi:

| So sánh | Câu hỏi |
|---|---|
| `G0 → G1` | Thay đổi khai báo dự kiến làm gì? |
| `G0 ↔ L` | Live có drift, ngoại lệ hoặc chưa theo kịp khai báo cũ không? |
| `G1 ↔ L` | Khi reconcile theo đề xuất, những gì có thể thay đổi trên live? |

Nếu chỉ so G0 với G1, có thể bỏ sót child live đang có revision ngoại lệ. Nếu chỉ so G1 với live, có thể nhầm drift cũ là thay đổi do pull request mới.

Khi parent chưa tồn tại, G0 và L có thể rỗng cho mục tiêu tạo mới. Tuy nhiên, vẫn phải kiểm tra Application khác trong namespace để phát hiện trùng tên.

### 1.2. Định danh Application

Ở Kubernetes, cần dùng namespace chứa Application CR cùng tên của nó làm định danh:

~~~text
<application-namespace>/<application-name>
~~~

Đừng nhầm namespace này với `spec.destination.namespace` của workload.

Trong mô hình lab đặt CR ở `argocd`, hai định danh có thể là:

~~~text
argocd/catalog-dev
argocd/catalog-test
~~~

Nếu hệ thống hỗ trợ ApplicationSet/Application ở namespace khác, phải giữ namespace trong toàn bộ phép so sánh. Chỉ so tên có thể ghép nhầm hai tài nguyên khác nhau.

### 1.3. Tập tên không phải toàn bộ cấu hình

Một Application giữ nguyên tên nhưng đổi project, source hoặc destination là một cập nhật đáng review.

Vì vậy, kiểm tra gồm hai phần:

- **Thành viên:** tên nào mới, tên nào không còn, có trùng không.
- **Nội dung:** spec và metadata quan trọng của từng định danh thay đổi thế nào.

Không coi “không có Application mới” là “không có tác động triển khai”.

## 2. Các lớp preview không thay thế nhau

| Công cụ hoặc phép kiểm tra | Kiểm tra chính | Chưa chứng minh |
|---|---|---|
| Parse/lint YAML | File có cấu trúc đọc được | Generator sinh đúng tập |
| Kubernetes server dry-run của ApplicationSet | API server nhận CR theo schema/admission tại thời điểm đó | Controller đã render toàn bộ child đúng ý định |
| `argocd appset generate` | Template/generator tạo các Application đầu ra | Workload sẽ triển khai thành công |
| `argocd appset create --dry-run` | Preview ApplicationSet qua đường API hỗ trợ | Mọi thao tác live/cleanup chắc chắn giống preview |
| Diff G0/G1/L | Tập thành viên và cấu hình có gì khác | Những thay đổi đều được phép về nghiệp vụ |
| Workload render/diff | Manifest mà Application sẽ triển khai | Rollout hay dữ liệu sẽ thành công |
| Lab hoặc phạm vi nhỏ | Hành vi thực tế của cơ chế triển khai | Toàn bộ production chắc chắn giống lab |

### 2.1. Generate trả Application đầu ra

Ví dụ:

~~~bash
argocd appset generate candidate-appset.yaml --argocd-context lab -o yaml
~~~

Lệnh sử dụng khả năng của CLI/server tương ứng. Nó có thể cần kết nối, credential và quyền phía Argo CD, không phải một renderer offline thuần túy. [Tham chiếu appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Lỗi authentication hoặc timeout khác với generator trả tập rỗng. Không thay mọi lỗi bằng output rỗng rồi tiếp tục so sánh.

### 2.2. Dry-run của create là một chế độ riêng

Ví dụ theo tài liệu:

~~~bash
argocd appset create --dry-run candidate-appset.yaml --argocd-context lab -o json
~~~

Đường này preview ApplicationSet qua API; status trả về có thể liệt kê các Application sẽ được quản lý. Trong phiên bản hỗ trợ định dạng được tài liệu mô tả:

~~~bash
argocd appset create --dry-run candidate-appset.yaml --argocd-context lab -o json | jq -r '.status.resources[].name'
~~~

Danh sách tên hữu ích để nhìn nhanh, nhưng không đủ để review source, destination hay vòng đời. Kiểm tra `--help` và hành vi với parent đã tồn tại; nếu cần lựa chọn upsert cho đúng phiên bản, giữ dry-run và xác nhận ý nghĩa trước khi dùng.

Đừng bỏ `--dry-run` chỉ để lệnh “chạy được”. [Tham chiếu appset create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/).

### 2.3. Kubernetes dry-run không chạy toàn bộ controller

~~~bash
kubectl --context platform-lab apply --dry-run=server -f candidate-appset.yaml
~~~

Lệnh này gửi yêu cầu dry-run tới Kubernetes API. Nó không lưu một parent rồi chờ ApplicationSet controller reconcile như một triển khai thật. Vì vậy, một CR vượt qua dry-run không tự chứng minh mọi Application đầu ra hợp lệ. [Kubernetes apply và dry-run](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/).

Tương tự, `kubectl diff` của parent chủ yếu cho thấy thay đổi CR parent; nó không tự mở rộng diff thành toàn bộ child và workload.

## 3. Chốt đầu vào để kết quả có thể tái hiện

### 3.1. Lưu revision và cấu hình môi trường

Trước preview, ghi lại:

~~~text
Argo CD client/server version:
Namespace và tên ApplicationSet:
Revision khai báo cũ:
Revision đề xuất:
Nguồn generator và revision của từng nguồn:
Cluster/SCM inventory liên quan:
Project và policy controller hiệu lực:
Thời điểm preview:
Danh tính dùng để preview:
~~~

Nếu parent được render bởi Helm hoặc Kustomize, đầu vào generate phải là manifest ApplicationSet sau tầng render đó. Review chart input mà không xem parent output có thể bỏ sót giá trị thực sự được sử dụng.

### 3.2. Nguồn generator và nguồn workload khác nhau

Ví dụ Git generator đọc một repository inventory, còn template Application trỏ tới repository chart hoặc workload khác.

Preview tập Application cần truy cập dữ liệu generator; nó không nhất thiết xác minh đầy đủ mọi repository workload, mọi chart dependency hoặc nội dung revision sẽ triển khai.

Cần ghi rõ:

~~~text
Nguồn quyết định Application nào tồn tại:
Nguồn workload của từng Application:
Revision được dùng ở mỗi tầng:
~~~

Không lấy revision parent làm đại diện cho tất cả source workload nếu chúng theo dõi các ref riêng.

### 3.3. Nguồn động có thể đổi sau preview

Cluster generator phụ thuộc tập cluster/label hiện tại. Git generator phụ thuộc revision được đọc. PR/SCM generator phụ thuộc trạng thái dịch vụ bên ngoài và dữ liệu mà credential nhìn thấy.

Một lần preview tại T0 có thể khác lần reconcile tại T1 nếu đầu vào thay đổi. Đó là lý do cần:

- Pin revision phù hợp khi thiết kế cho phép.
- Ghi lại inventory hoặc tập tham số cần thiết.
- Chạy lại preview sát thời điểm triển khai khi nguồn biến động.
- Kiểm tra live sau áp dụng và có tiêu chí dừng rõ ràng.

Không gọi output động là bản kế hoạch bất biến chỉ vì đã lưu thành file JSON.

## 4. Thu thập live đúng ownership

### 4.1. Nhãn là tiện ích, owner UID là bằng chứng quan trọng

Một label như `app.kubernetes.io/part-of` giúp tìm nhanh nhưng có thể thiếu, bị sửa hoặc được dùng lại. Không dùng nó làm tiêu chí duy nhất để xác định child của parent.

Lấy parent UID và các Application trong namespace:

~~~bash
kubectl --context platform-lab -n argocd get applicationset catalog-fleet -o json

kubectl --context platform-lab -n argocd get applications -o json
~~~

Đối chiếu `metadata.ownerReferences` của Application với UID parent. Cùng tên parent nhưng khác UID sau khi xóa/tạo lại là một quan hệ cần điều tra riêng.

Owner reference không phải toàn bộ quyền quản trị, nhưng là đầu vào quan trọng để biết controller đang sở hữu tài nguyên nào và vòng đời có thể tác động ra sao.

### 4.2. Ví dụ chụp snapshot bằng Bash và jq

Các lệnh phía dưới tạo file bằng chứng trên máy người học, không áp dụng thay đổi lên cluster. Dùng thư mục lab riêng, không ghi đè báo cáo cũ.

~~~bash
kubectl --context platform-lab -n argocd get applicationset catalog-fleet -o json > parent-live.json

kubectl --context platform-lab -n argocd get applications -o json > applications-all-live.json

APPSET_UID=$(jq -er '.metadata.uid | select(type == "string" and length > 0)' parent-live.json)
~~~

Chỉ tiếp tục khi các lệnh đọc thành công và UID hợp lệ. Trong script thực tế, phải xử lý exit code và tránh dùng file cũ còn sót khi lệnh mới lỗi.

Lọc child:

~~~bash
jq --arg uid "$APPSET_UID" '
  .items |= map(
    select(
      any(.metadata.ownerReferences[]?;
        .kind == "ApplicationSet" and .uid == $uid
      )
    )
  )
' applications-all-live.json > applications-owned-live.json
~~~

Giữ cả snapshot all-live để kiểm tra xung đột tên với Application không thuộc parent. Nếu chỉ giữ child đã lọc, sẽ bỏ sót Application độc lập đang chiếm một tên mà G1 muốn tạo.

### 4.3. Phân biệt mất ownership và không còn thành viên

Một Application không có trong snapshot owned có thể:

- Chưa được tạo.
- Đã bị xóa.
- Thuộc parent khác.
- Đã bị orphan.
- Có owner reference không còn khớp UID parent hiện tại.

Không tự “nhận lại” bằng cách sửa owner reference chỉ vì tên giống output. Cần quy trình chuyển ownership và kiểm tra cấu hình live.

## 5. Chuẩn hóa output mà không xóa mất ý nghĩa

### 5.1. Vì sao cần chuẩn hóa?

JSON/YAML live có status, resourceVersion, managedFields và metadata thay đổi theo thời gian. So toàn bộ file thô thường tạo nhiều nhiễu.

Tuy nhiên, xóa cả metadata hoặc syncPolicy để diff ngắn lại có thể che thay đổi quan trọng. Nên dùng hai báo cáo:

- Bản chiếu phục vụ so sánh khai báo: định danh, metadata được quản lý và spec.
- Bản kiểm tra vòng đời/ownership: owner reference, finalizer, deletionTimestamp, UID và policy liên quan.

Giữ bản snapshot gốc làm bằng chứng; bản chuẩn hóa không thay thế nó.

### 5.2. Chuẩn hóa định dạng trước khi tự động hóa

Tùy CLI/phiên bản, JSON có thể là một danh sách, List object hoặc một luồng các object. Kiểm tra output thực tế và lỗi trước khi chọn bộ lọc.

Một bộ lọc jq minh họa hỗ trợ các dạng thông dụng, lưu thành `normalize-applications.jq`:

~~~jq
def applications:
  if type == "array" then
    .[]
  elif type == "object" and .kind? == "Application" then
    .
  elif type == "object" and (.items? | type) == "array" then
    .items[]
  else
    error("unsupported Application JSON shape")
  end;

[
  .[]
  | applications
  | if .kind? == "Application" or has("spec") then .
    else error("input contains a non-Application object")
    end
  | {
      namespace:
        (if (.metadata.namespace // "") == ""
         then $app_namespace
         else .metadata.namespace
         end),
      name: .metadata.name,
      labels: (.metadata.labels // {}),
      annotations: (.metadata.annotations // {}),
      spec: .spec
    }
]
| sort_by(.namespace, .name)
~~~

Bộ lọc dùng `jq -s` để đọc đầu vào thành một mảng tài liệu rồi chuyển về mảng Application chuẩn hóa.

Giá trị fallback namespace chỉ được dùng khi đã xác nhận output bỏ namespace và môi trường lab sẽ tạo Application tại namespace đã khai báo. Không dùng fallback để đoán trong hệ thống nhiều namespace.

Bộ lọc là ví dụ kỹ thuật, không phải validator đầy đủ của mọi phiên bản. Cần kiểm tra name/spec, số lượng và định dạng trước khi dùng làm gate triển khai.

### 5.3. Không tự xóa khác biệt default nếu chưa hiểu

Một số field vắng mặt và field có giá trị mặc định có thể mang ý nghĩa tương đương hoặc khác nhau theo phiên bản. Trước khi thêm quy tắc normalize, cần chứng minh sự tương đương đó.

Không bỏ qua `automated.enabled`, `prune` hoặc toàn bộ `sources` chỉ vì chúng làm diff nhiều dòng. Đây có thể là chính những field cần review.

Thứ tự map key có thể được ổn định bằng `jq -S`. Đừng tùy tiện sắp xếp mọi list: thứ tự source, patch hoặc cấu hình có thể có ý nghĩa.

## 6. So sánh tạo mới, không còn được sinh và cập nhật

### 6.1. Phép toán tập theo định danh

Gọi K0, K1 là các định danh trong G0, G1:

~~~text
Tạo mới về mặt khai báo = K1 - K0
Không còn được sinh    = K0 - K1
Giữ nguyên định danh   = giao của K0 và K1
~~~

“Không còn được sinh” chưa đồng nghĩa “chắc chắn bị xóa ngay”. Policy ApplicationSet, owner reference và trạng thái live quyết định hành vi thực tế.

Trong nhóm giữ định danh, so spec và metadata để phát hiện cập nhật. Một destination mới cần review dù tên không đổi.

### 6.2. Tên trùng phải được phát hiện trước khi dùng set

Nếu chuyển ngay mảng tên thành set, các bản trùng sẽ bị mất trong phép so sánh.

Trước đó cần kiểm tra:

~~~text
Số Application đầu ra.
Số định danh namespace/name duy nhất.
Các nhóm định danh có nhiều hơn một bản.
~~~

Với mảng chuẩn hóa:

~~~bash
jq '
  group_by([.namespace, .name])
  | map(select(length > 1) | {
      identity: (.[0].namespace + "/" + .[0].name),
      count: length
    })
' candidate.normalized.json
~~~

Kết quả phải được xem xét ngay cả khi controller có cơ chế báo lỗi duplicate. Đừng đợi apply rồi mới tìm nguyên nhân thiếu Application.

### 6.3. Kiểm tra collision với live ngoài parent

Mỗi định danh tạo mới trong G1 cần được đối chiếu với all-live. Nếu tên đã tồn tại nhưng không thuộc parent UID hiện tại, đó là xung đột ownership cần dừng để điều tra.

Không tự gọi tài nguyên đó là child cũ chỉ vì label giống. Đừng tự patch owner hoặc overwrite spec để “giải quyết collision”.

### 6.4. Báo cáo nội dung thay đổi

Các field cần xem:

| Nhóm field | Câu hỏi review |
|---|---|
| Tên và namespace CR | Có đổi định danh hoặc tạo collision không? |
| Project | Có chuyển ranh giới quyền không? |
| Source/sources | Repo, revision, chart, path, ref, values có đổi không? |
| Destination | Có đổi cluster hoặc namespace workload không? |
| Sync policy | Auto-sync, prune, self-heal, retry hoặc sync option có đổi không? |
| Ignore/preserved | Có tạo hoặc đóng ngoại lệ không? |
| Metadata | Nhãn/annotation có ảnh hưởng selector, vận hành hoặc vòng đời không? |
| Finalizer/ownership | Nếu loại bỏ thành viên thì tài nguyên nào có thể bị dọn? |

Một report chỉ có tên create/delete chưa đủ để quyết định thay đổi source hoặc destination là an toàn.

## 7. Lab preview: số lượng không đổi nhưng tập khác

### 7.1. Phạm vi và dữ liệu

Bài lab có thể thực hiện ở bước preview, chưa cần áp dụng parent. Dùng Argo CD context `lab` đúng server và CLI hỗ trợ generate.

URL repository trong ví dụ là placeholder. Thay bằng nguồn phù hợp khi cần kiểm tra sâu hơn; generate của List không phải bằng chứng source workload đọc được hay project đã sẵn sàng.

Lưu `before-appset.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: catalog-fleet
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - env: dev
            namespace: catalog-dev
            revision: main
          - env: test
            namespace: catalog-test
            revision: main
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'catalog-{{.env}}'
      labels:
        app.kubernetes.io/part-of: catalog-fleet
    spec:
      project: catalog-lab
      source:
        repoURL: https://github.com/example/catalog-lab.git
        targetRevision: '{{.revision}}'
        path: demo/config
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
~~~

Chưa có child auto-sync. Tùy môi trường, quyền preview và validation có thể yêu cầu cấu hình project/namespace tương ứng; xử lý lỗi đúng lớp, không mở project rộng để bỏ qua.

### 7.2. Tạo đề xuất

Sao chép thành `candidate-appset.yaml` rồi chỉ thay dữ liệu List thành:

~~~yaml
elements:
  - env: dev
    namespace: catalog-dev
    revision: release-lab
  - env: stage
    namespace: catalog-stage
    revision: main
~~~

Số phần tử vẫn là hai, nhưng kết quả kỳ vọng:

| Nhóm | Application | Thay đổi |
|---|---|---|
| Giữ định danh và cập nhật | `argocd/catalog-dev` | Revision main → release-lab |
| Không còn được sinh | `argocd/catalog-test` | Thành viên test bị bỏ |
| Tạo mới về mặt khai báo | `argocd/catalog-stage` | Destination catalog-stage |

Đừng gọi test → stage là rename tại chỗ. Tên tài nguyên Kubernetes khác nhau tạo ra các định danh khác nhau.

### 7.3. Sinh output và kiểm tra lỗi

~~~bash
argocd appset generate before-appset.yaml --argocd-context lab -o json > before.generated.json

argocd appset generate candidate-appset.yaml --argocd-context lab -o json > candidate.generated.json
~~~

Chỉ tiếp tục khi cả hai lệnh thành công và file output có cấu trúc đúng. Trong tự động hóa, phải xử lý exit code; redirect có thể tạo file rỗng ngay cả khi lệnh phía sau thất bại.

Giữ stderr để điều tra nhưng không trộn thông báo lỗi vào JSON. Kiểm tra context/server để tránh so hai output từ hai môi trường khác nhau.

### 7.4. Chuẩn hóa và đọc diff

Với bộ lọc minh họa ở trên và namespace lab đã xác nhận:

~~~bash
jq -s -S --arg app_namespace argocd -f normalize-applications.jq before.generated.json > before.normalized.json

jq -s -S --arg app_namespace argocd -f normalize-applications.jq candidate.generated.json > candidate.normalized.json

diff -u before.normalized.json candidate.normalized.json
~~~

`diff` có thể trả mã 1 khi có khác biệt; đó không tự là lỗi công cụ. Phải phân biệt khác biệt dự kiến với không đọc được file hoặc lỗi parse.

Đọc cả tập tên và revision. Do mảng được sắp theo định danh, diff dễ nhìn hơn nhưng không tự phân loại đúng mọi tác động nghiệp vụ.

### 7.5. Tóm tắt tập tên bằng jq

~~~bash
jq -n \
  --slurpfile old before.normalized.json \
  --slurpfile new candidate.normalized.json '
  ($old[0] | map(.namespace + "/" + .name)) as $old_names
  | ($new[0] | map(.namespace + "/" + .name)) as $new_names
  | {
      added: ($new_names - $old_names),
      no_longer_generated: ($old_names - $new_names),
      retained_identity: ($old_names - ($old_names - $new_names))
    }
'
~~~

Kỳ vọng có catalog-stage ở added và catalog-test ở no_longer_generated. Nhóm retained_identity gồm catalog-dev, nhưng phải đọc diff nội dung để thấy revision thay đổi.

Không dùng báo cáo này thay bước duplicate: phép toán mảng/tập trên tên không phải kiểm tra duy nhất.

### 7.6. Các ca âm

Thử trên bản sao đề xuất, không áp dụng live:

| Thay đổi | Điều cần phát hiện |
|---|---|
| Bỏ namespace của một phần tử | Lỗi missing key khi template truy cập |
| Hai phần tử cùng env tạo cùng tên | Duplicate identity |
| Namespace đổi sang argocd | Destination quản trị ngoài phạm vi |
| Tất cả phần tử bị bỏ | Tập rỗng cần điều tra/approval theo quy trình |
| Tên template đổi tiền tố | Toàn bộ tập định danh có thể bị thay |
| Template bật auto-sync/prune | Phạm vi tác động workload tăng |
| Thêm phần tử tới cluster khác | Ranh giới cluster và credential cần review |
| Tên mới trùng Application ngoài parent | Collision ownership |

`missingkey=error` không tự chặn chuỗi namespace quản trị hợp lệ về cú pháp. Cần kiểm tra policy và AppProject riêng. [Go Template và missing key](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

Nếu chỉ chạy generate, không có parent/child live được tạo bởi bước preview để dọn. Không cần xóa tài nguyên cluster để kết thúc lab này.

## 8. Đối chiếu với live và policy hiệu lực

### 8.1. Không đồng nhất no-longer-generated với delete

Policy ApplicationSet có thể cho phép hoặc hạn chế create/update/delete. Ví dụ create-update cho phép cập nhật nhưng chặn xóa child do tập đầu ra thay đổi theo cơ chế tương ứng.

Khi đó G1 không còn test nhưng L vẫn có test có thể là kết quả policy, không phải generator sai. Báo cáo nên nêu:

~~~text
Không còn trong G1:
  catalog-test

Policy hiệu lực:
  Không cho ApplicationSet xóa child do thay đổi tập.

Hệ quả cần quản lý:
  Child có thể còn live và tiếp tục hoạt động theo cấu hình riêng.
~~~

Policy này không tự bảo vệ khỏi mọi đường xóa khi parent bị xóa qua owner reference. [Policy quản lý Application](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### 8.2. Ignore có thể làm live khác template có chủ đích

Nếu một child đang có ignore revision, candidate template có main chưa chắc sẽ đưa live về main. Ngược lại, đóng ignore có thể làm một thay đổi mà người review không thấy nếu chỉ nhìn generator.

Đọc `ignoreApplicationDifferences`, `preservedFields` và policy toàn cục liên quan. Với sources list, cần xét giới hạn MergePatch và nguy cơ một cập nhật list làm field ngoại lệ bị thay.

### 8.3. Finalizer quyết định tác động xóa workload

Một Application không còn được sinh có thể bị controller xóa nếu policy cho phép. Tác động tiếp theo lên workload phụ thuộc finalizer và cấu hình vòng đời.

`preserveResourcesOnDeletion` không phải nút tắt mọi đường xóa; cần kiểm tra child live và nguồn cấu hình. Đổi field trên parent không phải bằng chứng mọi finalizer cũ đã được gỡ. [ApplicationSet deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Với ứng dụng có dữ liệu, cần review namespace, PVC, PV và chính sách lưu trữ riêng. Preview Application không chứng minh dữ liệu có thể khôi phục.

### 8.4. Destination và project là kiểm tra bắt buộc

Đối chiếu project tồn tại và cho phép nguồn, cluster, namespace, loại tài nguyên theo cấu hình hiệu lực. Không chỉ đọc tên project rồi mặc định mọi thành viên đều hợp lệ. [AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Một candidate chuyển ứng dụng sang cluster quản trị cần được review như thay đổi quyền và môi trường. Không coi nó là trường string vô hại trong diff.

## 9. Generator động làm tăng yêu cầu kiểm tra

### 9.1. Git directory hoặc file

Đổi glob, exclude, revision hoặc cấu trúc thư mục có thể làm tập thành viên tăng/giảm. Cần xem đầu ra generator sau thay đổi, không chỉ so nội dung template.

Git generator cũng có polling/cache/refresh tùy cấu hình. Ghi lại revision và thời điểm được đọc; không dùng dữ liệu cũ mà không biết. [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

### 9.2. Cluster và selector

Đổi label selector có thể chọn thêm cluster production. Thêm label cho một cluster cũng có thể thay đổi tập dù manifest ApplicationSet không đổi.

Do đó, quyền sửa metadata cluster là một phần của quyền điều khiển đầu vào. Preview cần ghi danh sách cluster/label thực sự được chọn và đối chiếu destination được phép.

### 9.3. Matrix và tổ hợp

Nếu một chiều có N phần tử và chiều khác M phần tử độc lập, số tổ hợp có thể tăng theo N × M. Các điều kiện phụ thuộc hoặc lọc có thể làm số thực tế khác; luôn đếm đầu ra thực tế.

Một chiều tăng từ 5 lên 50 có thể nhân số Application của cả hệ thống. Cần có ngưỡng số lượng theo nhóm/môi trường cùng review tập đích, không chỉ ngưỡng tổng. [Matrix generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Matrix/).

### 9.4. PR và SCM

Một PR mới hoặc thay đổi metadata từ bên ngoài có thể làm preview thay đổi giữa hai thời điểm. Cần xác định credential nhìn thấy repository/PR nào, nguồn nào được tin cậy và ai có thể tác động dữ liệu.

Tài liệu bảo mật ApplicationSet yêu cầu kiểm soát nguồn quyết định đầu ra, đặc biệt khi project được template. Preview đúng tại một thời điểm không thay quyền kiểm soát nguồn đó. [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

## 10. Review workload sau khi tập Application đã rõ

Generate trả Application CR, không phải toàn bộ Deployment/Service đã render từ từng source.

Với mỗi nhóm Application có cấu hình khác nhau, cần kiểm tra tiếp:

~~~text
Source workload có truy cập được không?
Revision/chart/path có tồn tại không?
Helm values hoặc Kustomize overlay có đúng không?
Manifest cuối cùng thuộc namespace và loại tài nguyên được phép không?
Có hook, prune, replace/force hoặc migration không?
Ứng dụng có dữ liệu cần kế hoạch chuyển đổi không?
~~~

Không apply trực tiếp các Application output để “thử trước” nếu ApplicationSet là chủ thể sẽ quản lý chúng. Làm vậy có thể tạo ownership và thao tác triển khai ngoài kế hoạch.

Nếu cần lab live, áp dụng parent trong phạm vi đã chuẩn bị, tắt auto-sync khi mục tiêu chỉ là kiểm tra child, rồi kiểm chứng workload riêng theo bước được duyệt.

## 11. Đưa kết quả preview vào quy trình triển khai

### 11.1. Gắn bằng chứng với commit

Bản report nên ghi:

~~~text
Candidate commit:
Baseline commit:
Generator source revisions:
Preview timestamp:
Client/server versions:
Parent namespace/name/UID nếu đã tồn tại:

Application counts:
Added identities:
No-longer-generated identities:
Updated identities and fields:
Collisions:
Unexpected destinations/projects:
Lifecycle impact:
Policy/ignore/preserved exceptions:
Workload validation still required:
Reviewer conclusion:
~~~

Một approval cho commit A không tự chứng minh commit B thêm sau đó đã được review. Nếu generator dùng nguồn động, phải ghi cả phần không được khóa bởi commit parent.

### 11.2. Gate tự động cần tránh “xanh giả”

Các điều kiện cần phân biệt:

- Lệnh preview lỗi.
- Output không parse được.
- Output hợp lệ nhưng rỗng.
- Output không rỗng và có thay đổi dự kiến.
- Output có field/destination ngoài phạm vi.
- Chưa lấy được live đầy đủ do thiếu quyền.

Không biến các tình huống đầu thành mảng rỗng rồi báo “không có thay đổi”. Khi thiếu dữ liệu cần thiết, report phải nói chưa đủ bằng chứng.

Gate nên kiểm tra cả số lượng, định danh, nội dung và policy. Một thay đổi giữ nguyên count nhưng chuyển toàn bộ destination vẫn phải bị phát hiện.

### 11.3. Tránh thay đổi nguồn trong lúc đo

Nếu baseline file, candidate file hoặc inventory thay đổi giữa các bước, cần chạy lại phần liên quan. Hash hoặc commit giúp xác định chính xác artifact đã preview.

Đối với nguồn động, có thể cần một cửa sổ triển khai ngắn và lần kiểm tra ngay trước áp dụng. Không hứa tính nguyên tử khi hệ thống không cung cấp cơ chế đó.

## 12. Sau khi áp dụng vẫn cần đối soát lại

Preview giảm bất ngờ, nhưng không thay việc kiểm tra live:

1. Xác nhận parent live đúng revision/spec đã review.
2. Kiểm tra conditions/events của ApplicationSet.
3. Lấy lại child theo owner UID.
4. So tên và spec với G1 cùng các ngoại lệ hợp lệ.
5. Xác định Application không còn được sinh đã được xử lý theo policy.
6. Kiểm tra sync/health/workload của từng nhóm ứng dụng.
7. Đánh giá những thay đổi do nguồn động xuất hiện sau preview.

Một parent đã lưu thành công không chứng minh mọi child cập nhật thành công. Một child đúng spec chưa chứng minh rollout thành công.

Nếu kết quả lệch, cần phân loại: input thay đổi, policy ngăn update/delete, ignore, conflict ownership, lỗi generator hay lỗi workload. Không lập tức xóa child hoặc tăng quyền để ép đạt count.

## 13. Chẩn đoán các kết quả khó hiểu

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Count đúng nhưng ứng dụng khác | Định danh trước/sau và thuật toán tên |
| Preview rỗng | Nguồn thực sự rỗng hay lỗi đọc bị che? Selector/revision có đúng không? |
| Có Application thiếu trong live | Policy, errors, collision, namespace và quyền controller |
| No-longer-generated vẫn còn | Delete policy, reconcile, ownership |
| Tên mới đã tồn tại | Owner UID, nguồn quản lý khác, Application orphan |
| Generate thành công nhưng source lỗi | Preview chưa kiểm chứng đầy đủ workload source |
| Spec diff nhiều nhiễu | Normalization, defaulting, metadata; đừng xóa field nhạy cảm |
| Live revision không theo G1 | Ignore, policy update, override hoặc writer khác |
| Lần preview sau khác lần trước | Nguồn động/cache/ref thay đổi hoặc server khác |
| Child bị xóa kéo workload đi | Finalizer và vòng đời chưa được review |
| Kubectl dry-run pass nhưng generate fail | Hai bước kiểm tra khác nhau |
| CLI lỗi quyền | Danh tính preview chưa đủ; không diễn giải thành tập rỗng |

Khi cần log, bảo vệ thông tin source, credential và metadata nhạy cảm. Không đính kèm toàn bộ Secret để chứng minh lỗi repository.

## 14. Câu hỏi tự kiểm tra

1. Vì sao cần ba trạng thái G0, G1 và L thay vì chỉ so candidate với live?
2. Hai tập cùng số lượng có thể khác tác động như thế nào?
3. Vì sao namespace của Application phải có trong định danh?
4. Nhãn có đủ xác định ownership không? UID giúp giải quyết tình huống nào?
5. Tại sao cần kiểm tra duplicate trước khi dùng phép toán tập?
6. No-longer-generated có luôn đồng nghĩa bị xóa ngay không?
7. Kubernetes dry-run của parent có kiểm chứng đầy đủ generator không?
8. Generate có chứng minh chart hoặc path workload triển khai thành công không?
9. Vì sao phải lưu revision và thời điểm khi nguồn generator động?
10. Ngoại lệ ignore hoặc create-only làm phép so với live thay đổi ra sao?
11. Một tên mới trùng Application độc lập nên được xử lý thế nào?
12. Bằng chứng nào cần có để reviewer chấp thuận tác động lên destination hoặc vòng đời?

Bài thực hành đạt mục tiêu khi người học đưa ra được danh sách tạo, cập nhật, không còn được sinh và xung đột; giải thích tác động theo policy live; đồng thời nêu rõ những gì preview chưa kiểm chứng.

## Tài liệu đối chiếu

Đối chiếu đúng phiên bản CLI, server và CRD đang dùng. Các liên kết stable có thể cập nhật; định dạng output và tính năng preview cần được xác nhận trước khi tự động hóa.

- [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/) và [appset create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/)
- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/)
- [ApplicationSet deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/)
- [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/) và [Matrix generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Matrix/)
- [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/) và [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)
- [AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/) và [Kubernetes apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/)
