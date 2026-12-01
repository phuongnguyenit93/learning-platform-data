# Đánh giá hook Helm, dữ liệu sinh ngẫu nhiên và tính ổn định khi render

Một chart chạy được bằng Helm chưa chắc vận hành ổn định khi được Argo CD render và đối soát thường xuyên. Hai điểm cần đánh giá kỹ là hook có còn đúng ý nghĩa khi chuyển sang vòng đời sync của Argo CD hay không, và cùng một bộ đầu vào có tạo ra cùng manifest hay không.

Bài học thuộc chương **Helm** của module **DEVOPS_ARGO_CD**, giúp bạn xem xét chart trước khi đưa vào GitOps: nhận diện hook, phân tích tác dụng phụ, tìm nguồn ngẫu nhiên hoặc phụ thuộc thời gian và kiểm chứng trạng thái mong muốn có thể tái tạo.

## 1. Hai thuộc tính độc lập cần kiểm tra

**Render có tính xác định** nghĩa là cùng bộ đầu vào tạo ra cùng manifest mong muốn. Bộ đầu vào bao gồm chart, dependencies, values, release name, namespace, công cụ render và thông tin Kubernetes mà template sử dụng.

**Hook có tính lặp an toàn** nghĩa là khi thao tác được thực hiện lại, hệ thống vẫn đi tới trạng thái hợp lệ mà không gây tác dụng phụ ngoài ý định. Một hook có thể tạo manifest hoàn toàn ổn định nhưng mỗi lần chạy lại gửi một hóa đơn hoặc xóa thêm dữ liệu; render ổn định chưa chứng minh hook an toàn.

| Trường hợp | Render ổn định? | Chạy lại an toàn? | Đánh giá |
|---|---|---|---|
| Job migration có tên cố định, công cụ quản lý migration version | Có thể có | Cần kiểm chứng khóa và lịch sử migration | Có thể phù hợp sau khi đánh giá |
| Job gọi một API tạo giao dịch mới mỗi lần chạy | Có thể có | Không, nếu thiếu cơ chế chống lặp | Cần thiết kế lại tác dụng phụ |
| Secret dùng `randAlphaNum` mỗi lần render | Không | Có thể làm đổi credential ngoài ý định | Cần ổn định nguồn dữ liệu |
| Config checksum tính từ nội dung cố định | Có | Không phát sinh tác dụng phụ riêng khi chỉ render | Phù hợp với mục tiêu phát hiện đổi cấu hình |

GitOps cần cả hai thuộc tính. Trạng thái mong muốn phải giải thích được từ cấu hình, còn các bước triển khai phải chịu được refresh, sync lại, retry và phục hồi sự cố.

## 2. Argo CD dùng vòng đời sync thay cho vòng đời Helm release

Argo CD dùng Helm để render chart qua `helm template`; nó quản lý đồng bộ tài nguyên bằng cơ chế của Argo CD. Hook Helm được hỗ trợ bằng cách ánh xạ annotation, không phải bằng cách chạy nguyên vẹn một vòng `helm install`, `helm upgrade` hoặc `helm rollback`. [Helm trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

Helm hook thường là một tài nguyên Kubernetes có annotation:

```yaml
metadata:
  annotations:
    helm.sh/hook: pre-install,pre-upgrade
```

Với Helm trực tiếp, các sự kiện như install và upgrade có vòng đời riêng. Khi đánh giá cho Argo CD, cần chuyển câu hỏi từ “hook chạy lúc Helm upgrade?” sang “tài nguyên này chạy ở pha sync nào và những điều kiện gì đã sẵn sàng?”. [Helm Chart Hooks](https://helm.sh/docs/topics/charts_hooks/).

Không dựa vào giả định rằng Argo CD nhớ đây là lần cài đầu hay lần nâng cấp theo lịch sử release của Helm. Nếu chart có hai Job riêng, một `pre-install` và một `pre-upgrade`, cả hai có thể cùng được đưa vào `PreSync` trong một lần sync. Một Job tự khai báo cả hai sự kiện cũng cần được xem như một bước của pha sync, thay vì hai quy trình nghiệp vụ tách biệt.

## 3. Các ánh xạ hook quan trọng

Bảng dưới mô tả các ánh xạ đáng kiểm tra trong tài liệu stable hiện hành. Khi vận hành một bản Argo CD cụ thể, đối chiếu tài liệu đúng phiên bản, đặc biệt đối với các hook xóa ứng dụng.

| Annotation Helm | Hành vi tương ứng trong Argo CD |
|---|---|
| `helm.sh/hook: pre-install` | `PreSync` |
| `helm.sh/hook: pre-upgrade` | `PreSync` |
| `helm.sh/hook: post-install` | `PostSync` |
| `helm.sh/hook: post-upgrade` | `PostSync` |
| `helm.sh/hook: pre-delete` | `PreDelete` ở phiên bản hỗ trợ |
| `helm.sh/hook: post-delete` | `PostDelete` ở phiên bản hỗ trợ |
| `helm.sh/hook-weight` | Thứ tự qua sync wave |
| `helm.sh/hook-delete-policy` | Chính sách dọn hook theo semantics của Argo CD |
| `pre-rollback`, `post-rollback` | Không có ánh xạ được hỗ trợ |
| `test-success`, `test-failure` | Không có ánh xạ tương đương được hỗ trợ |

Không kết luận rằng một hook không được hỗ trợ vẫn sẽ thực hiện đúng tác dụng phụ như Helm. Việc có annotation trong chart chỉ chứng minh ý định của tác giả chart; cần xác minh Argo CD có thực thi ý định đó hay không. [Helm Hooks của Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-hooks).

### Tránh trộn hai hệ annotation một cách vô thức

Theo tài liệu Argo CD, khi ứng dụng có hook Argo CD riêng, các Helm hook sẽ bị bỏ qua. Vì vậy, thêm một `argocd.argoproj.io/hook` vào chart không phải là thay đổi cục bộ chắc chắn không ảnh hưởng hook còn lại. Nên thống nhất cơ chế hook cho ứng dụng hoặc chuyển đổi có kiểm soát, kiểm tra toàn bộ manifest sau render. [Quy tắc kết hợp hook Helm và Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-hooks).

## 4. Pha thực thi, thứ tự và điều kiện sẵn sàng

```mermaid
flowchart LR
    A[Render và xác định tài nguyên] --> B[PreSync]
    B --> C[Sync tài nguyên chính]
    C --> D[Chờ điều kiện Healthy]
    D --> E[PostSync]
    B -->|Lỗi| F[Sync thất bại]
    C -->|Lỗi| F
    E -->|Lỗi| F
```

`PreSync` chạy trước khi áp dụng manifest chính. `PostSync` chỉ chạy sau khi bước sync thành công và tài nguyên đạt trạng thái Healthy. Hook không được thực thi trong selective sync. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Ba hệ quả thiết kế:

1. Job `PreSync` không nên phụ thuộc vào một Secret hoặc Service chỉ được tạo trong pha `Sync` của chính lần triển khai đầu tiên. Tiền đề của Job phải có trước hoặc được sắp xếp vào bước phù hợp.
2. Job `PostSync` không thể là bước duy nhất tạo dữ liệu bắt buộc để workload đạt Healthy, nếu workload đang phải chờ dữ liệu đó. Đây là vòng phụ thuộc khiến `PostSync` không đến lượt chạy.
3. Không dùng selective sync của riêng Deployment để đánh giá quy trình phát hành cần migration hook; cách sync đó bỏ qua các hook.

Wave điều khiển thứ tự bên trong cơ chế triển khai. Pha được xét trước wave, nên một số wave âm của tài nguyên `Sync` không tự biến nó thành tài nguyên có trước `PreSync`. Khi có phụ thuộc, vẽ rõ pha và wave của cả bên cung cấp lẫn bên sử dụng.

## 5. Ví dụ đánh giá một migration hook

Ví dụ sau là một Job minh họa để đọc thiết kế. Image, lệnh migration và tên Secret cần được thay bằng triển khai thật; bài học không giả định mọi công cụ migration có cùng giao diện.

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: payments-migrate
  annotations:
    helm.sh/hook: pre-install,pre-upgrade
    helm.sh/hook-weight: "-1"
    helm.sh/hook-delete-policy: before-hook-creation,hook-succeeded
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 300
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: migrate
          image: registry.example.com/team/payments-migrations:2026.11.0
          args: ["migrate", "up"]
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: payments-migration-access
                  key: database-url
```

Đọc ví dụ theo các câu hỏi cụ thể:

- **Chạy lúc nào?** Ánh xạ install/upgrade sang `PreSync`.
- **Cần gì trước khi chạy?** Database truy cập được, Secret `payments-migration-access` đã tồn tại và quyền mạng phù hợp.
- **Chạy lại ra sao?** Công cụ phải nhận biết migration đã áp dụng và có cơ chế khóa hoặc kiểm soát cạnh tranh.
- **Chờ tối đa bao lâu?** Job có deadline thay vì có thể chờ vô hạn.
- **Dấu vết ở đâu?** Job thành công được dọn theo policy; Job lỗi cần được quan sát và log phải có nơi giữ phù hợp.

`before-hook-creation` giúp một hook có tên cố định được tạo lại trong lần chạy sau, thay vì dựa vào việc cập nhật một Job đã tồn tại. Tuy nhiên, xóa Job cũ không hoàn tác SQL đã chạy. Nếu một phần migration đã có tác dụng trước khi lỗi, logic migration phải xử lý được trạng thái đó.

Tương tự, dừng một operation Argo CD không nên được diễn giải thành đã hoàn tác toàn bộ công việc bên ngoài Kubernetes. Một database hoặc API từ xa có thể đã nhận tác động; quy trình phục hồi phải kiểm tra trạng thái thực tế của hệ thống đó.

### Kiểm tra tính lặp an toàn của migration

Trong môi trường thử nghiệm có dữ liệu phù hợp:

1. Chạy migration lần đầu và ghi lại version/schema sau khi hoàn thành.
2. Sync lại cùng cấu hình; xác minh không thêm bản ghi hoặc áp dụng lại thao tác không cần thiết.
3. Mô phỏng lỗi giữa chừng ở phạm vi kiểm soát, rồi thử lại theo runbook.
4. Kiểm tra khả năng hai lần thực thi cạnh tranh nếu quy trình có thể tạo tình huống đó.
5. Xác nhận ứng dụng phiên bản cũ còn tương thích trong khoảng migration diễn ra.

Không dùng tiêu chí “Job trả mã `0`” làm bằng chứng duy nhất cho tính an toàn của thay đổi dữ liệu.

## 6. Cleanup là một phần của thiết kế hook

Với hook Argo CD riêng, các chính sách thường gặp là:

| Chính sách Argo CD | Ý định |
|---|---|
| `BeforeHookCreation` | Xóa hook cũ trước khi tạo lại hook có tên cố định |
| `HookSucceeded` | Dọn hook theo điều kiện thành công của vòng sync |
| `HookFailed` | Dọn hook khi hook lỗi |

Đây là các giá trị của `argocd.argoproj.io/hook-delete-policy`; Helm dùng cách viết như `before-hook-creation` và `hook-succeeded` trong annotation tương ứng. Không trộn cách viết giữa hai hệ.

Semantics dọn hook của Argo CD có thể khác vòng đời sự kiện Helm. Đặc biệt, `ServiceAccount` hoặc `ConfigMap` không có trạng thái hoàn tất như Job; không gắn policy rồi suy ra chúng chắc chắn tồn tại đúng khoảng thời gian mà Job phụ thuộc. Với tài nguyên hỗ trợ cần sống ổn định, quản lý chúng như tài nguyên khai báo thông thường thường dễ giải thích hơn. [Hook lifecycle and cleanup](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/#hook-lifecycle-and-cleanup).

Một chính sách dọn quá nhanh cũng có thể làm mất bằng chứng lỗi. Tránh kết hợp nhiều cơ chế cleanup độc lập mà chưa thử toàn bộ vòng sync, chẳng hạn hook policy với TTL Job rất ngắn. Argo CD cần đọc kết quả Job để xác định bước triển khai đã hoàn thành.

Hook xóa ứng dụng là một vòng đời riêng. `PreDelete`/`PostDelete` ở phiên bản hỗ trợ không có nghĩa là sẽ chạy khi prune một tài nguyên trong lần sync bình thường. Một thao tác hủy dữ liệu đặt trong hook xóa phải được xét duyệt cùng quy trình xóa Application.

## 7. Dữ liệu sinh ngẫu nhiên làm trạng thái mong muốn thay đổi

Ví dụ template ConfigMap sau có vấn đề khi dùng làm trạng thái mong muốn lâu dài:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: payments-runtime-marker
data:
  nonce: {{ randAlphaNum 12 | quote }}
```

Hai lần render cùng chart và values có thể tạo hai chuỗi khác nhau. Cluster vừa được sync với chuỗi A, lần render tiếp theo tạo chuỗi B, nên Argo CD lại thấy khác biệt dù Git chưa thay đổi. [Random Data trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#random-data).

```mermaid
sequenceDiagram
    participant G as Git và values cố định
    participant R as Render chart
    participant A as Argo CD
    participant K as Cluster
    G->>R: Cùng bộ đầu vào
    R->>A: Manifest chứa giá trị A
    A->>K: Sync A
    G->>R: Vẫn bộ đầu vào đó
    R->>A: Manifest chứa giá trị B
    A->>K: So sánh B với A
    K-->>A: Có khác biệt
```

Nếu random nằm trong password của Secret, tác động có thể vượt quá một trạng thái `OutOfSync`: credential của ứng dụng và dịch vụ phụ thuộc có thể lệch nhau. Nếu random nằm trong annotation Pod template, mỗi lần sync còn có thể khởi tạo một rollout mới.

Không phải mọi giá trị khác nhau đều là drift do con người hoặc controller sửa cluster. Cần phân biệt **trạng thái mong muốn tự thay đổi khi render** với **trạng thái live bị thay đổi sau khi áp dụng**.

## 8. Chọn nguồn ổn định cho dữ liệu

Các phương án nên đánh giá theo khả năng của chart:

| Nhu cầu | Thiết kế nên xem xét |
|---|---|
| Mã nhận diện cấu hình công khai | Đặt giá trị rõ ràng trong values, thay đổi qua Git |
| Password hoặc token ứng dụng | Dùng Secret được cấp bởi cơ chế quản lý bí mật và tham chiếu nó |
| Credential cần tạo một lần | Tách việc cấp phát khỏi render; quy định chủ sở hữu và chu kỳ rotation |
| Muốn rollout khi cấu hình đổi | Tính checksum từ nội dung cấu hình có tính xác định |
| Muốn tạo đối tượng hook mới cho mỗi lần chạy | Thiết kế vòng đời hook bằng tên/policy hoặc `generateName` có chủ đích |

Ví dụ values minh họa khi chart có hỗ trợ Secret có sẵn:

```yaml
auth:
  existingSecret: payments-runtime-auth
```

`auth.existingSecret` chỉ là hợp đồng giả định của chart ví dụ. Cần xác minh chart thật hỗ trợ field nào, yêu cầu Secret có key gì và ai chịu trách nhiệm tạo, cập nhật, xóa Secret đó.

Với dữ liệu không nhạy cảm, có thể thay random bằng một input bắt buộc:

```yaml
# Values
runtimeMarker: "payments-staging-v1"
```

```yaml
# Trong template ConfigMap
nonce: {{ required "runtimeMarker is required" .Values.runtimeMarker | quote }}
```

Cùng giá trị `runtimeMarker` sẽ cho cùng nội dung field. Hàm `required` giúp thiếu input trở thành lỗi render có thể nhìn thấy, thay vì lặng lẽ tạo dữ liệu mới. [Helm Chart Development Tips and Tricks](https://helm.sh/docs/howto/charts_tips_and_tricks/).

Với credential, nguồn ổn định không có nghĩa là đưa plaintext vào Git. Mục tiêu là định danh và vòng đời cấp phát rõ ràng, đồng thời giữ cách cung cấp bí mật phù hợp với hệ thống. [Secret Management của Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/).

## 9. Những nguồn không ổn định khác cần tìm

Không dừng lại ở `randAlphaNum`. Khi đọc chart, rà soát cả dependency và helper template để tìm:

- Các hàm tạo ngẫu nhiên hoặc sinh khóa/chứng chỉ mới khi render.
- `now` hoặc timestamp hiện tại được chèn vào annotation hay dữ liệu.
- Một giá trị luôn thay đổi để ép rollout.
- Phụ thuộc vào thứ tự dữ liệu bên ngoài mà chưa chuẩn hóa.
- Artifact hoặc dependency có thể thay nội dung dù tham chiếu không đổi.
- Nhánh template phụ thuộc khả năng API, Kubernetes version hoặc phiên bản công cụ render.

Không phải mọi checksum đều là nguồn không ổn định. Một hash tính từ cùng nội dung cấu hình là có thể tái tạo; nó chỉ đổi khi đầu vào đổi. Ngược lại, hash của một đoạn chứa random hoặc thời gian cũng sẽ đổi dù bản thân hàm hash là xác định.

Kubernetes version và API capabilities là đầu vào có ý nghĩa. Nếu cluster vừa nâng cấp làm nhánh template thay đổi, đây là thay đổi của môi trường render cần được giải thích, khác với entropy vô tình được tạo trong cùng môi trường.

### lookup không phải cách mặc định để tái sử dụng dữ liệu live trong Argo CD

Một số chart dùng `lookup` để lấy Secret hiện có rồi chỉ tạo dữ liệu mới khi không tìm thấy. Hàm này phụ thuộc vào kết nối Kubernetes trong quá trình Helm render. Luồng render `helm template` thông thường không có cùng hành vi truy vấn cluster như một lệnh Helm cho phép liên hệ API server. [Hàm lookup của Helm](https://helm.sh/docs/chart_template_guide/functions_and_pipelines/#using-the-lookup-function).

Vì vậy, không dùng suy luận “chart có lookup nên password chắc chắn được giữ” để bỏ qua việc thử qua Argo CD. Nếu `lookup` không trả dữ liệu trong ngữ cảnh render đó, nhánh fallback sinh random vẫn có thể chạy. Ưu tiên hợp đồng đầu vào rõ ràng như tham chiếu Secret có sẵn khi chart hỗ trợ.

## 10. Kiểm chứng render ổn định

### 10.1. So sánh hai lần render cục bộ

Chuẩn bị một checkout riêng của đúng chart revision và bộ values thử nghiệm. Ví dụ lệnh minh họa từ gốc checkout:

```bash
helm template payments-lab ./charts/payments --namespace gitops-lab --values ./env/lab.yaml > render-a.yaml
helm template payments-lab ./charts/payments --namespace gitops-lab --values ./env/lab.yaml > render-b.yaml
git diff --no-index -- render-a.yaml render-b.yaml
```

Giữ release name, namespace, values, dependency và phiên bản Helm giống nhau. Nếu có khác biệt, đọc field thay đổi trước khi kết luận. Khác thứ tự trình bày YAML cần được phân biệt với khác giá trị tài nguyên.

`helm template` tạo manifest để xem xét; nó không chứng minh hook đã chạy, API server đã chấp nhận tài nguyên hoặc migration có tính lặp an toàn. [helm template](https://helm.sh/docs/helm/helm_template/).

Lệnh `git diff --no-index` trả mã khác `0` khi hai file khác nhau. Trong pipeline kiểm tra tính xác định, đây có thể chính là kết quả cần phát hiện, không phải lỗi chạy Git.

### 10.2. Kiểm tra qua Argo CD

Sau khi cấu hình ứng dụng lab trỏ đúng nguồn thử nghiệm:

```bash
argocd app get payments-lab --hard-refresh
argocd app manifests payments-lab > argocd-render-a.yaml
argocd app get payments-lab --hard-refresh
argocd app manifests payments-lab > argocd-render-b.yaml
git diff --no-index -- argocd-render-a.yaml argocd-render-b.yaml
```

Hard refresh giúp kiểm tra lại nguồn và manifest thay vì chỉ nhìn một kết quả cache đã có. Tuy nhiên, hai đầu ra giống nhau trong một lần thử chưa phải chứng minh toán học rằng chart luôn ổn định: cần kết hợp quan sát với việc đọc template và kiểm tra nhánh có điều kiện.

Đầu ra có thể chứa Secret hoặc cấu hình nhạy cảm. Lưu và so sánh trong phạm vi được phép; bằng chứng chia sẻ chỉ cần ghi field thay đổi hoặc hash phù hợp, không cần công khai giá trị bí mật.

### 10.3. Kiểm chứng vòng đời hook trong cluster lab

Trong namespace thử nghiệm, thực hiện full sync để hook được tham gia. Quan sát operation, Job, Pod và log, ví dụ:

```bash
argocd app get payments-lab
kubectl get jobs -n gitops-lab
kubectl describe job payments-migrate -n gitops-lab
kubectl logs job/payments-migrate -n gitops-lab
```

Tên Job phải khớp manifest thật. Với policy dọn sau thành công, Job có thể đã được xóa; nếu cần bằng chứng chi tiết, chuẩn bị thu thập log trước hoặc dùng hệ thống logging tập trung.

Thử các tình huống thành công, lỗi có chủ đích và chạy lại cùng cấu hình. Mỗi trường hợp cần xác định rõ hook có được tạo lại không, prerequisite còn tồn tại không, tác dụng phụ là gì và quá trình sync kết thúc như thế nào.

## 11. Chẩn đoán OutOfSync và hook bị kẹt

| Dấu hiệu | Giả thuyết cần kiểm tra | Bằng chứng cần lấy |
|---|---|---|
| Không có commit mới nhưng Secret data đổi sau mỗi render | Có nhánh sinh random | Diff manifest và vị trí template tạo field |
| Pod rollout lại dù cấu hình Git giữ nguyên | Annotation dùng thời gian/random | Diff `spec.template` của Deployment |
| Sync chờ migration mãi | Job chờ phụ thuộc, lỗi mạng hoặc chưa có deadline | Trạng thái Pod, sự kiện, log Job |
| Job tên cố định không chạy như mong đợi | Chính sách tạo lại và cleanup không đúng ý định | Annotation, tài nguyên Job hiện có, operation history |
| Hook test không chạy | Hook Helm không có ánh xạ hoặc đang selective sync | Loại annotation và cách sync thực tế |
| Thêm hook Argo CD làm hook Helm biến mất khỏi quy trình | Trộn hai cơ chế hook | Toàn bộ annotation trong manifest ứng dụng |
| Sau migration thất bại, sync lại gây lỗi dữ liệu | Tác dụng phụ chưa có tính lặp an toàn | Lịch sử migration và trạng thái database |
| Desired manifest ổn định nhưng live vẫn khác | Controller/webhook/API server sửa field | Diff desired-live, managed fields và tài liệu controller |

`ignoreDifferences` phục vụ những khác biệt có chủ sở hữu và lý do rõ ràng. Bỏ qua field random chỉ làm giảm tín hiệu so sánh, không tạo ra một nguồn dữ liệu ổn định và không tự giải quyết việc ghi đè khi sync. Trước khi dùng ngoại lệ diff, xác định field thuộc chart hay thuộc controller khác. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

## 12. Bài thực hành đánh giá một chart

Chọn chart thử nghiệm trong phạm vi bạn quản lý và ghi lại bản đánh giá gồm:

1. Danh sách hook cùng annotation, pha tương ứng và các dependency.
2. Chính sách tạo lại, cleanup, thời hạn và nơi giữ log.
3. Những tác dụng phụ bên ngoài Kubernetes và cơ chế chống lặp của chúng.
4. Kết quả hai lần render với cùng đầu vào, gồm các field khác nhau nếu có.
5. Cách chart tạo hoặc tham chiếu credential và quy trình rotation.
6. Kết quả full sync lần đầu, sync lại, lỗi có chủ đích và phục hồi.

Để quan sát vấn đề một cách rõ ràng, có thể thêm ConfigMap `randAlphaNum` vào chart lab rồi so sánh hai manifest. Sau đó thay nó bằng input xác định, render lại và giải thích vì sao khác biệt biến mất. Đây là thử nghiệm trên dữ liệu công khai; không dùng credential production.

Một chart phù hợp với Argo CD cần cho phép trả lời hai câu hỏi độc lập bằng bằng chứng: “cùng đầu vào có cho cùng trạng thái mong muốn?” và “các bước triển khai có chịu được việc chạy lại?”. Hai câu trả lời này là nền tảng để drift có ý nghĩa và quy trình GitOps có thể phục hồi.