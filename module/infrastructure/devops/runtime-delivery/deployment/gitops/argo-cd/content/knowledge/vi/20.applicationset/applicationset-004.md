# Sử dụng Go Template và kiểm tra tham số bị thiếu

## Mục tiêu và tình huống mở đầu

Một ApplicationSet có thể sinh nhiều Application từ dữ liệu môi trường, repository hoặc cluster. Khi một dòng dữ liệu thiếu namespace hay revision, người vận hành cần phát hiện lỗi trước khi một Application sai được đưa vào quản lý.

Ví dụ, template dùng `{{.namespace}}` nhưng một phần tử generator chỉ có `namesapce` do gõ nhầm. Nếu thiếu kiểm tra, lỗi có thể xuất hiện muộn dưới dạng giá trị không hợp lệ, destination sai hoặc khác biệt khó giải thích. Go Template cùng `missingkey=error` giúp phát hiện một phần quan trọng của vấn đề này ngay khi render.

Tuy nhiên, bật tùy chọn đó không tự tạo một schema dữ liệu hoàn chỉnh. Key tồn tại nhưng rỗng, sai kiểu hoặc chứa namespace ngoài phạm vi vẫn cần kiểm tra riêng.

Bài học thuộc phạm vi DEVOPS_ARGO_CD: dùng Git làm nguồn trạng thái mong muốn, Argo CD sinh và đối soát Application để triển khai Kubernetes. Mục tiêu là làm cho hợp đồng giữa generator và template rõ ràng, có thể kiểm chứng và không âm thầm mở rộng quyền khi dữ liệu sai.

Sau bài học, người học có thể:

- Bật Go Template đúng vị trí trong ApplicationSet.
- Đọc cú pháp dot, pipeline, biến và thao tác map cơ bản.
- Giải thích chính xác giới hạn của `missingkey=error`.
- Chọn cách xử lý tham số bắt buộc và tham số tùy chọn.
- Phân biệt thiếu key với rỗng, null, sai kiểu và giá trị không hợp lệ.
- Preview Application đầu ra và thiết kế các ca thử âm.
- Chuyển từ cú pháp template cũ mà không chỉ thêm dấu chấm một cách máy móc.

Các kết quả lab là kỳ vọng cần kiểm chứng trên phiên bản của môi trường. Bài không khẳng định đã thực thi các lệnh trên một cluster cụ thể.

## 1. Go Template nằm ở đâu trong chuỗi xử lý?

### 1.1. Generator tạo dữ liệu, template tạo Application

~~~mermaid
flowchart LR
    A[Dữ liệu generator] --> B[Bộ tham số]
    B --> C[Go Template trên từng field]
    C --> D[Application đầu ra]
    D --> E[Kiểm tra project và cấu hình]
    E --> F[Argo CD render và sync workload]
~~~

Go Template trong bài này nằm ở bước tạo Application. Nó không thay Helm hoặc Kustomize dùng để render workload từ source của Application.

Một ApplicationSet render thành công vẫn có thể trỏ tới repository không đọc được, path không tồn tại hoặc destination bị project từ chối. Ngược lại, thiếu tham số ở template có thể ngăn việc tạo đầu ra trước khi Argo CD đọc source workload.

Khi chẩn đoán, cần biết lỗi thuộc bước nào. Không gọi mọi lỗi có ký tự `{{ }}` là lỗi Helm.

### 1.2. Bật rõ chế độ và tùy chọn

~~~yaml
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
~~~

Hai trường nằm trong `ApplicationSet.spec`. `goTemplate` là boolean YAML thật, không phải chuỗi `"true"`.

Theo tài liệu, Go Template sử dụng Go Text Template cùng các hàm được ApplicationSet cung cấp; `missingkey=error` là lựa chọn được khuyến nghị để phát hiện lookup tới key chưa có. Nó không phải hành vi mặc định được bảo đảm chỉ vì đã bật Go Template. [Go Template trong ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

### 1.3. Mỗi field chuỗi được xử lý độc lập

Template không chạy trên toàn bộ YAML như một chương trình duy nhất. Các field chuỗi được render theo cơ chế của ApplicationSet; biến hoặc khối điều khiển trong field này không tự kéo dài sang field khác.

Ví dụ không hợp lệ về ý tưởng:

~~~yaml
parameters:
  - name: '{{range .parameters}}'
  - name: '{{.name}}'
    value: '{{.value}}'
  - name: '{{end}}'
~~~

Không thể mở `range` ở một field rồi đóng ở field khác để sinh nhiều phần tử YAML.

Tương tự, không đặt một chuỗi template vào field boolean hoặc object rồi kỳ vọng nó tự đổi kiểu:

~~~yaml
# Ví dụ sai: useCredentials là boolean
useCredentials: '{{.useCredentials}}'

# Ví dụ sai: syncPolicy là object
syncPolicy: '{{.syncPolicy}}'
~~~

Khi cần tạo cấu trúc động, có thể phải dùng cơ chế khác như templatePatch hoặc thiết kế lại dữ liệu. Tính năng đó có giới hạn và yêu cầu kiểm tra riêng; không giải quyết bằng cách bỏ kiểm tra kiểu.

## 2. Cú pháp cần dùng trong thực tế

### 2.1. Dot là ngữ cảnh hiện tại

Với dữ liệu:

~~~yaml
app: settings
env: dev
namespace: settings-dev
revision: main
~~~

Các biểu thức:

~~~text
{{.app}}        → settings
{{.env}}        → dev
{{.namespace}}  → settings-dev
~~~

Trong một `range` hoặc `with`, dot có thể đổi thành phần tử hoặc object đang được xử lý. Khi cần ngữ cảnh gốc trong cùng field, dùng biến lưu root hoặc biến `$` theo quy tắc Go Template.

Đừng dùng `.env` bên trong một vòng lặp rồi mặc định nó vẫn là env của bộ tham số gốc.

### 2.2. Hàm và pipeline

~~~yaml
metadata:
  name: '{{ printf "%s-%s" .app .env | normalize }}'
~~~

`printf` tạo chuỗi từ các tham số, sau đó kết quả đi vào `normalize`. Pipeline đưa kết quả trước đó vào lời gọi hàm sau theo quy tắc Go Template.

Ví dụ một field annotation có biến cục bộ:

~~~yaml
annotations:
  lab.example.com/summary: >-
    {{- $root := . -}}
    {{- printf "%s in %s" $root.app $root.env -}}
~~~

Biến `$root` chỉ có phạm vi trong template của field đó. Nó không tồn tại sẵn ở field `destination.namespace` khác.

Dấu `-` cạnh delimiter điều khiển khoảng trắng của output template. Nó có thể hữu ích với YAML block scalar, nhưng dùng quá mức có thể nối các phần chuỗi ngoài ý định. Luôn đọc giá trị đầu ra sau render.

Các quy tắc ngữ cảnh, pipeline, biến và hàm chuẩn được mô tả trong tài liệu Go Text Template. [Tham chiếu text/template](https://pkg.go.dev/text/template).

### 2.3. Map key có dấu gạch hoặc dấu chéo

Với metadata của cluster generator, một key như `team-name` không nên được truy cập bằng cú pháp field thông thường.

Ví dụ:

~~~yaml
annotations:
  lab.example.com/team: '{{ index .metadata.labels "team-name" }}'
~~~

Dùng `index` giúp truy cập key đặc biệt. Tuy nhiên, nó không có nghĩa key đó đã được kiểm tra bắt buộc. Cần hiểu hành vi lookup của hàm, đặc biệt khi muốn thiếu key phải gây lỗi.

Một dạng kiểm tra rõ hơn khi `metadata.labels` được kỳ vọng là map:

~~~yaml
annotations:
  lab.example.com/team: >-
    {{- if not (hasKey .metadata.labels "team-name") -}}
    {{- fail "required cluster label team-name is missing" -}}
    {{- end -}}
    {{- index .metadata.labels "team-name" -}}
~~~

Nếu chính `metadata` hoặc `labels` có thể thiếu hoặc sai kiểu, cần xử lý hợp đồng của những lớp đó nữa. Kiểm tra một key con không tự chứng minh toàn bộ cấu trúc cha hợp lệ.

### 2.4. Chuẩn hóa tên không phải validate toàn bộ dữ liệu

`normalize` giúp biến chuỗi thành tên phù hợp với quy tắc DNS name theo hàm ApplicationSet. Những hàm như `slugify` hoặc hàm chuyển YAML có thể phụ thuộc phiên bản; không giả định mọi bản Argo CD đều có cùng danh sách hàm.

Một chuỗi phù hợp làm tên Application chưa chắc phù hợp làm label value. Label có giới hạn và quy tắc riêng; không dùng cùng một hàm rồi mặc định mọi field metadata đều hợp lệ.

Chuẩn hóa cũng không bảo đảm duy nhất. Hai giá trị nguồn khác nhau có thể thành cùng một tên sau thay thế ký tự hoặc cắt độ dài. Cần kiểm tra tập tên sau render.

## 3. Chính xác missingkey=error kiểm tra điều gì?

### 3.1. Lỗi xảy ra khi lookup không tìm thấy key

Ví dụ template:

~~~yaml
destination:
  namespace: '{{.namespace}}'
~~~

Nếu bộ tham số không có `namespace`, lookup trực tiếp có thể báo lỗi dạng:

~~~text
map has no entry for key "namespace"
~~~

Thông báo cụ thể có thể gồm tên field, vị trí hoặc template tùy phiên bản. Điều cần kết luận là template đã yêu cầu một key không có trong dữ liệu, không phải cluster từ chối namespace.

### 3.2. Nó không validate toàn bộ map

Nếu dữ liệu có một key sai chính tả nhưng template không dùng tới, tùy chọn này không tự phát hiện “key lạ”.

Ví dụ:

~~~yaml
app: settings
env: dev
namespace: settings-dev
revision: main
namesapce: unexpected-extra-key
~~~

Template dùng đúng `namespace` vẫn có thể render. Muốn cấm key thừa phải có schema hoặc bộ kiểm tra dữ liệu riêng.

Tương tự, nếu template không tham chiếu `revision`, thiếu revision trong dữ liệu không nhất thiết tạo lỗi. Tùy chọn kiểm tra lookup thực sự được thực hiện, không đọc một danh sách field bắt buộc do người vận hành nghĩ ra.

### 3.3. Thiếu, rỗng, null và sai kiểu khác nhau

| Dữ liệu | Ý nghĩa | missingkey=error có đủ không? |
|---|---|---|
| Không có key `namespace` | Thiếu key | Có thể phát hiện khi lookup trực tiếp |
| `namespace: ""` | Key có nhưng chuỗi rỗng | Không tự coi là thiếu key |
| `namespace: "   "` | Có khoảng trắng | Cần trim/kiểm tra giá trị |
| `namespace: null` | Có giá trị null theo nguồn dữ liệu | Cần kiểm tra kiểu và xử lý rõ |
| `namespace: 123` | Có thể sai kiểu so với hợp đồng | Tùy parser/hàm/schema; cần kiểm tra kiểu |
| `namespace: argocd` | Chuỗi hợp lệ nhưng ngoài phạm vi | Cần ràng buộc chính sách |
| `namespace: settings-dev` | Có thể hợp lệ | Vẫn cần kiểm tra destination/project |

Đừng xử lý mọi trường hợp bằng cách thay thành một default chung. Đối với trường nhạy cảm như project, server hoặc namespace, fallback không phù hợp có thể đưa ứng dụng tới phạm vi ngoài ý định.

### 3.4. Không phải mọi hàm lookup đều có cùng hành vi

`missingkey=error` không biến tất cả các hàm nhận map thành phép kiểm tra bắt buộc. Các hàm như `get`, `dig` hoặc `index` có quy tắc riêng.

Vì vậy, quy ước của nhóm nên nêu rõ:

- Field bắt buộc được truy cập và validate theo cách nào.
- Field tùy chọn dùng lookup an toàn nào.
- Thiếu và rỗng có được xem là giống nhau không.
- Lỗi kiểu được phát hiện ở schema hay ở template.

Việc hiểu quy tắc lookup quan trọng hơn việc thêm cờ rồi cho rằng mọi đường đọc dữ liệu đều đã chặt chẽ.

## 4. Bẫy default sau lookup bị thiếu

### 4.1. Biểu thức dễ viết nhưng không đạt ý định

~~~yaml
metadata:
  annotations:
    lab.example.com/suffix: '{{ .nameSuffix | default "" }}'
~~~

Người viết thường mong “không có nameSuffix thì dùng chuỗi rỗng”. Nhưng với `missingkey=error`, việc đánh giá `.nameSuffix` có thể lỗi trước khi `default` nhận được giá trị.

`default` xử lý giá trị đầu vào rỗng theo định nghĩa của hàm; nó không phải cơ chế bắt exception từ một lookup đã thất bại.

### 4.2. Dùng dig cho tham số tùy chọn

~~~yaml
metadata:
  name: '{{ printf "%s-%s%s" .app .env (dig "nameSuffix" "" .) | normalize }}'
~~~

Với key `nameSuffix` không có, `dig` trả default được chỉ định. Nếu key có giá trị, nó trả giá trị đó theo cơ chế của hàm.

Ví dụ:

| Dữ liệu | Kết quả phần suffix |
|---|---|
| Không có `nameSuffix` | Chuỗi rỗng |
| `nameSuffix: "-canary"` | `-canary` |
| `nameSuffix: ""` | Chuỗi rỗng hiện có |
| `nameSuffix: null` | Không nên coi là tương đương thiếu; cần hợp đồng kiểu |

`dig` có thể duyệt nhiều lớp map:

~~~text
{{ dig "service" "subPath" "default-path" . }}
~~~

Đây không phải cách tự sửa mọi cấu trúc sai. Nếu một lớp cha tồn tại nhưng có kiểu không phù hợp, lời gọi có thể lỗi. [Các hàm dictionary của Sprig](https://masterminds.github.io/sprig/dicts.html).

### 4.3. Default vẫn hữu ích khi đã lấy giá trị an toàn

Nếu hợp đồng quy định owner tùy chọn và chuỗi rỗng cũng phải dùng giá trị mặc định:

~~~yaml
annotations:
  lab.example.com/owner: '{{ dig "owner" "" . | default "platform" }}'
~~~

Ở đây việc đọc key tùy chọn do `dig` xử lý, sau đó `default` xử lý giá trị rỗng.

Cần lưu ý `default` coi nhiều kiểu giá trị là empty, gồm chuỗi rỗng, số 0 và boolean false. Không dùng nó để bảo toàn một giá trị false có ý nghĩa nếu chưa thiết kế rõ. [Định nghĩa empty và default của Sprig](https://masterminds.github.io/sprig/defaults.html).

### 4.4. hasKey cho điều kiện dựa vào sự hiện diện

Khi “key có tồn tại không?” khác với “giá trị có rỗng không?”, dùng kiểm tra hiện diện:

~~~yaml
annotations:
  lab.example.com/owner: >-
    {{- if hasKey . "owner" -}}
    {{- index . "owner" -}}
    {{- else -}}
    platform
    {{- end -}}
~~~

Trong mẫu này, owner có chuỗi rỗng không giống owner không có. Nếu muốn cấm rỗng, thêm kiểm tra riêng.

Không thay bằng `if .owner` rồi cho rằng đã bảo vệ lookup: dưới `missingkey=error`, chính biểu thức điều kiện có thể lỗi khi owner thiếu.

## 5. Tham số bắt buộc cần được kiểm tra nội dung

### 5.1. Dừng render với thông báo rõ

Ví dụ field namespace bắt buộc, phải là chuỗi và không rỗng:

~~~yaml
destination:
  namespace: >-
    {{- $ns := .namespace -}}
    {{- if not (kindIs "string" $ns) -}}
    {{- fail "namespace must be a string" -}}
    {{- end -}}
    {{- if eq (trim $ns) "" -}}
    {{- fail "namespace must be non-empty" -}}
    {{- end -}}
    {{- trim $ns -}}
~~~

Ba tình huống được phân biệt:

- Key thiếu: lookup trực tiếp `.namespace` báo lỗi.
- Key có nhưng không phải chuỗi: kiểm tra kiểu báo lỗi có chủ đích.
- Chuỗi rỗng hoặc chỉ có khoảng trắng: kiểm tra nội dung báo lỗi.

`fail` là hàm trả lỗi để dừng render theo điều kiện do người viết định nghĩa. Không cần giả định mọi hàm quen thuộc từ Helm đều tồn tại trong ApplicationSet. [Hàm fail của Sprig](https://masterminds.github.io/sprig/flow_control.html).

### 5.2. Kiểm tra tập giá trị cho phép

Với lab chỉ có hai namespace:

~~~yaml
destination:
  namespace: >-
    {{- $ns := .namespace -}}
    {{- if not (kindIs "string" $ns) -}}
    {{- fail "namespace must be a string" -}}
    {{- end -}}
    {{- if not (has $ns (list "template-dev" "template-test")) -}}
    {{- fail "namespace is outside the lab allowlist" -}}
    {{- end -}}
    {{- $ns -}}
~~~

Ví dụ này kiểm tra giá trị gốc, không tự trim để chấp nhận dữ liệu có khoảng trắng ngoài ý định. Có nên trim hay từ chối là một quyết định của hợp đồng dữ liệu; cần thống nhất thay vì để mỗi field xử lý khác nhau.

Kiểm tra trong template giúp báo lỗi sớm, nhưng AppProject và admission vẫn là lớp bảo vệ độc lập. Người sửa được template có thể sửa cả phép kiểm tra của nó.

### 5.3. Đừng fallback quyền nhạy cảm một cách rộng rãi

Tránh mẫu:

~~~yaml
# Ví dụ cần tránh trong một thiết kế tự phục vụ
project: '{{ dig "project" "default" . }}'
~~~

Một record thiếu project có thể rơi vào project mang quyền rộng hơn ý định. Cách phù hợp thường là cố định project, hoặc yêu cầu dữ liệu có giá trị được duyệt và kiểm chứng phạm vi ở các lớp sau.

Tương tự, fallback server về cluster quản trị hoặc revision về nhánh phát triển có thể thay đổi hành vi triển khai. Default là quyết định sản phẩm/vận hành, không chỉ kỹ thuật tránh lỗi.

## 6. Lab: template chặt với đầu vào tùy chọn rõ ràng

### 6.1. Phạm vi lab

Bài lab tập trung vào việc sinh Application. Không bật auto-sync và không cần tạo workload để kiểm tra thiếu tham số.

Chuẩn bị:

- Argo CD và CLI tương thích, có ApplicationSet.
- Context Argo CD `lab` được đăng nhập đúng server.
- Nếu áp dụng live, Kubernetes context `platform-lab` và namespace `argocd` theo cài đặt lab.
- Repository thật mà Argo CD có thể đọc khi cần so sánh Application.
- AppProject `template-lab` cho phép repository và hai destination namespace lab.

URL example bên dưới là placeholder. Phải thay bằng nguồn thực tế nếu dùng live. Preview không tự chứng minh repo, project và destination đã sẵn sàng.

Không đặt token hoặc secret vào generator để xem nó render ra đâu. Annotation và output preview không phải nơi an toàn để kiểm tra giá trị bí mật.

### 6.2. Hợp đồng dữ liệu

| Key | Bắt buộc? | Kiểu và ý nghĩa |
|---|---|---|
| `app` | Có | Chuỗi không rỗng, thành phần của tên |
| `env` | Có | Chuỗi thuộc tập môi trường đã chọn |
| `namespace` | Có | Chuỗi thuộc destination lab |
| `revision` | Có | Chuỗi revision được chấp thuận |
| `nameSuffix` | Không | Chuỗi suffix, thiếu thì rỗng |
| `owner` | Không | Chuỗi owner, thiếu/rỗng thì platform |

Trong mẫu đầu tiên, một số điều kiện được minh họa bằng lookup trực tiếp và một số bằng validation rõ ràng. Phần bài tập sẽ bổ sung kiểm tra env/app theo cùng nguyên tắc.

### 6.3. ApplicationSet mẫu

Lưu thành `go-template-lab.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: go-template-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - app: settings
            env: dev
            namespace: template-dev
            revision: main
          - app: settings
            env: test
            namespace: template-test
            revision: main
            nameSuffix: "-canary"
            owner: team-a
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: '{{ printf "%s-%s%s" .app .env (dig "nameSuffix" "" .) | normalize }}'
      labels:
        app.kubernetes.io/part-of: go-template-lab
      annotations:
        lab.example.com/owner: '{{ dig "owner" "" . | default "platform" }}'
    spec:
      project: template-lab
      source:
        repoURL: https://github.com/example/argocd-template-lab.git
        targetRevision: >-
          {{- $revision := .revision -}}
          {{- if not (kindIs "string" $revision) -}}
          {{- fail "revision must be a string" -}}
          {{- end -}}
          {{- if eq (trim $revision) "" -}}
          {{- fail "revision must be non-empty" -}}
          {{- end -}}
          {{- $revision -}}
        path: demo/config
      destination:
        server: https://kubernetes.default.svc
        namespace: >-
          {{- $ns := .namespace -}}
          {{- if not (kindIs "string" $ns) -}}
          {{- fail "namespace must be a string" -}}
          {{- end -}}
          {{- if not (has $ns (list "template-dev" "template-test")) -}}
          {{- fail "namespace is outside the lab allowlist" -}}
          {{- end -}}
          {{- $ns -}}
~~~

Mẫu giữ project, repo, path và server cố định. Nó minh họa hai field quan trọng được kiểm tra riêng trong mỗi field chuỗi.

Chưa có validation toàn diện cho `app`, `env`, suffix hay owner. Điều này được nêu rõ để tránh hiểu rằng một template dài hơn đã tự trở thành schema hoàn chỉnh.

### 6.4. Preview đầu ra

~~~bash
argocd appset generate go-template-lab.yaml --argocd-context lab -o yaml
~~~

Kỳ vọng có hai Application:

| Tên | Destination namespace | Revision | Owner annotation |
|---|---|---|---|
| `settings-dev` | `template-dev` | `main` | `platform` |
| `settings-test-canary` | `template-test` | `main` | `team-a` |

Cần đọc output thực tế, không chỉ nhìn exit code. Kiểm tra không còn biểu thức ngoài ý định, không có tên trùng và project/source/destination đúng phạm vi.

Lệnh generate có thể dùng kết nối và quyền phía Argo CD; không xem nó như công cụ offline thuần túy. Lỗi network hoặc authentication khác với lỗi template. [Tham chiếu appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

### 6.5. Ca thiếu key bắt buộc

Tạo bản sao file để thử, bỏ `revision` ở phần tử test, giữ nguyên field sử dụng `.revision`.

Chạy generate trên bản sao. Kỳ vọng báo lỗi lookup thiếu revision. Không cần áp dụng bản lỗi vào cluster để chứng minh hành vi này.

Tiếp theo đổi `namespace` thành `namesapce` ở một phần tử. Kỳ vọng lookup namespace bị lỗi. Đây là ca thiếu key bắt buộc, không phải Kubernetes nói namespace không tồn tại.

### 6.6. Ca rỗng và ngoài allowlist

Lần lượt thử trên các bản sao riêng:

~~~yaml
revision: ""
~~~

Kỳ vọng lỗi `revision must be non-empty` từ `fail`.

~~~yaml
namespace: argocd
~~~

Kỳ vọng lỗi allowlist do template định nghĩa. Một chuỗi namespace có cú pháp hợp lệ vẫn không phù hợp phạm vi lab.

~~~yaml
namespace: " template-dev "
~~~

Kỳ vọng bị từ chối vì mẫu namespace chọn đối chiếu chính xác, không trim.

Không thay ba trường cùng lúc. Mỗi ca chỉ thay một điều kiện giúp biết kiểm tra nào đang hoạt động.

### 6.7. Ca optional và bẫy default

Trên bản sao khác, bỏ `nameSuffix` ở phần tử test. Với biểu thức `dig` của mẫu, render vẫn thành công; tên chuyển thành `settings-test`.

Đây cũng là một thay đổi định danh. Nếu áp dụng lên một tập live, cần đánh giá việc Application cũ `settings-test-canary` không còn được sinh và Application tên mới xuất hiện.

Để thấy bẫy, tạm thay lookup optional bằng:

~~~yaml
name: '{{ printf "%s-%s%s" .app .env (.nameSuffix | default "") | normalize }}'
~~~

Khi một phần tử thiếu `nameSuffix`, kỳ vọng lookup trực tiếp lỗi trước khi fallback xử lý. Sau phép thử, quay về bản dùng `dig`.

Không tắt `missingkey=error` để che lỗi của một field tùy chọn. Chọn cách lookup phù hợp với ý nghĩa optional.

### 6.8. Ca sai kiểu và key thừa

Thử giá trị số, null hoặc object ở field cần chuỗi trong một bản sao. Tùy nguồn generator và schema phiên bản, dữ liệu có thể bị từ chối trước render hoặc tới kiểm tra kiểu trong template.

Ghi đúng giai đoạn lỗi. Không khẳng định mọi generator chuyển kiểu dữ liệu giống nhau.

Thêm key `unusedField` vào một record hợp lệ rồi generate lại. Kỳ vọng nó không tự gây lỗi chỉ vì không được sử dụng. Ca này chứng minh cần schema riêng nếu hợp đồng cấm key thừa.

## 7. Kiểm tra live khi cần quan sát controller

Chỉ thực hiện trên lab khi nguồn/project đã chuẩn bị và không có Application trùng tên từ bài khác.

Áp dụng bản hợp lệ:

~~~bash
kubectl --context platform-lab apply -f go-template-lab.yaml

kubectl --context platform-lab -n argocd get applicationset go-template-lab -o yaml

kubectl --context platform-lab -n argocd get applications -l app.kubernetes.io/part-of=go-template-lab
~~~

Kiểm tra từng Application có đúng owner reference, spec và annotation như preview. Không bật auto-sync chỉ để kiểm tra quá trình thay chuỗi.

Nếu có chủ đích thử bản lỗi live, đọc conditions/events và các Application đã có trước đó. Một lỗi render không phải cơ chế rollback giao dịch cho mọi Application đang chạy. Không giả định các ứng dụng cũ đã bị xóa, bị dừng hoặc đã khôi phục chỉ vì parent báo lỗi.

Nguồn có lỗi và nguồn trả về tập rỗng cũng là hai tình huống khác nhau. Cơ chế xử lý, policy controller và vòng đời cần được đối chiếu theo phiên bản.

Kết thúc lab, kiểm kê parent, Application con và finalizer trước khi xóa. `preserveResourcesOnDeletion` của mẫu hỗ trợ lựa chọn vòng đời từ lúc tạo mới; nó không thay mọi chính sách xóa hoặc tự loại bỏ mọi finalizer cũ.

Không xóa namespace dùng chung để dọn ví dụ. Nếu chỉ chạy generate, không có CR live được tạo bởi phép preview đó để dọn.

## 8. Map lồng và hợp đồng với generator

### 8.1. Không đoán cấu trúc tham số

Git directory generator, Git file generator và cluster generator cung cấp các dạng dữ liệu khác nhau. Khi bật Go Template, một số giá trị trước kia được biểu diễn bằng cú pháp phẳng trở thành object.

Ví dụ thường gặp với Git generator:

| Cú pháp cũ | Go Template |
|---|---|
| `{{path}}` | `{{.path.path}}` |
| `{{path.basename}}` | `{{.path.basename}}` |
| `{{path.basenameNormalized}}` | `{{.path.basenameNormalized}}` |
| `{{path[n]}}` | `{{index .path.segments n}}` |

Không thay `{{path}}` thành `{{.path}}` rồi mặc định source path vẫn là chuỗi đúng. Cần hiểu object `path` và trường con của nó theo generator. [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

### 8.2. Dig xử lý thiếu, không sửa kiểu sai

Với dữ liệu map:

~~~yaml
service:
  name: orders
  subPath: services/orders
~~~

Có thể dùng:

~~~text
{{ dig "service" "subPath" "services/default" . }}
~~~

Nhưng nếu `service` thành một chuỗi hoặc null, không nên kỳ vọng dig tự biến nó thành map. Dữ liệu cần có kiểu phù hợp với đường duyệt.

Nếu field là bắt buộc, fallback mặc định có thể che lỗi nguồn. Chỉ dùng dig với default khi việc thiếu field đã được quy định là hợp lệ.

### 8.3. Haskey không có nghĩa non-empty

Một map có `owner: ""` vẫn có key owner. Kiểm tra hasKey chỉ chứng minh sự hiện diện, không chứng minh chất lượng nội dung.

Một hợp đồng tốt ghi rõ cả ba:

~~~text
Presence: key có bắt buộc tồn tại không?
Type: giá trị phải thuộc kiểu nào?
Value: giá trị được phép là gì, có chấp nhận rỗng không?
~~~

Các điều kiện này nên được kiểm tra càng gần nguồn dữ liệu càng tốt, rồi được bảo vệ tiếp ở template và lớp policy phù hợp.

## 9. Khi cần cấu trúc động

### 9.1. Đừng ép boolean thành chuỗi

Một field như `automated.prune` hoặc `helm.useCredentials` cần giá trị boolean. Việc đặt `'{{.prune}}'` không làm template per-string-field biến nó thành boolean đúng schema.

Có thể chọn template cố định cho các nhóm policy khác nhau, hoặc sử dụng cơ chế patch được hỗ trợ theo phiên bản khi thật sự cần. Quan trọng là kiểm tra kiểu của YAML đầu ra và tác động vận hành, không chỉ xem giá trị nhìn giống true/false.

### 9.2. TemplatePatch có bề mặt tác động rộng hơn

TemplatePatch có thể áp dụng thay đổi cấu trúc theo dữ liệu và Go Template. Nó cần được review như một patch, đặc biệt khi đưa dữ liệu không tin cậy vào YAML.

Escaping hoặc `toJson` có thể giúp tránh một số dạng chèn chuỗi, nhưng không tự kiểm tra ý nghĩa bảo mật của giá trị. Một server URL được escape đúng vẫn có thể là destination không được phép.

Tài liệu hiện tại nêu giới hạn với `spec.project` trong templatePatch và cảnh báo patch rỗng có thể xóa field ngoài ý định. Đọc đúng phần hỗ trợ của phiên bản trước khi dùng. [ApplicationSet template và templatePatch](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/).

Bài học này ưu tiên template field chuỗi và hợp đồng dữ liệu rõ ràng; không cần patch để giải quyết một optional string.

## 10. Hai tầng template khi ApplicationSet nằm trong Helm chart

Nếu một Helm chart chứa manifest ApplicationSet, có thể có hai lần xử lý `{{ }}`:

1. Helm render chart.
2. ApplicationSet controller render template của nó.

Nếu không escape, Helm có thể cố đánh giá biểu thức thuộc ApplicationSet hoặc báo không có hàm tương ứng.

Một mẫu giữ literal cho tầng sau:

~~~yaml
metadata:
  name: '{{`{{ .app }}-{{ .env }}`}}'
~~~

Trong mẫu này, delimiter ngoài thuộc Helm, phần chuỗi raw bên trong được giữ lại để ApplicationSet xử lý sau. Đây là ví dụ cho trường hợp **manifest được render bởi Helm trước**, không dùng nguyên văn nó trong ApplicationSet YAML được áp dụng trực tiếp.

Cần đọc output của từng tầng:

~~~text
Chart input
  ↓ Helm render
ApplicationSet YAML còn biểu thức Go Template đúng ý định
  ↓ ApplicationSet generate
Application YAML không còn biểu thức ngoài ý định
~~~

Một lần render thành công ở tầng Helm chưa chứng minh template ApplicationSet đúng; ngược lại, file YAML trực tiếp đúng không có nghĩa có thể chép vào chart mà không escape.

## 11. Chuyển đổi từ template cũ

Một quy trình chuyển đổi có kiểm soát:

1. Chụp tập Application và spec hiện tại.
2. Xác định generator và cấu trúc dữ liệu thật.
3. Bật Go Template trong bản đề xuất riêng.
4. Chuyển cú pháp lookup theo object và map.
5. Bật `missingkey=error`.
6. Phân loại field bắt buộc, optional và các giá trị default.
7. Preview rồi so sánh tên, source, destination, policy trước/sau.
8. Thử các ca thiếu key, rỗng, sai kiểu và key đặc biệt.
9. Triển khai lab hoặc phạm vi nhỏ trước khi mở rộng.

Đặc biệt kiểm tra tên. Một chuyển đổi cú pháp vô tình đổi tên đầu ra có thể trở thành tạo Application mới và loại bỏ thành viên cũ, tùy policy.

Không giải quyết mọi lỗi chuyển đổi bằng cách đổi option thành `missingkey=invalid`. Cách đó thay cách xử lý missing key mà chưa giải thích dữ liệu nào thực sự optional.

Cũng không chuyển mọi lookup sang dig với default rộng. Điều đó có thể làm preview “xanh” trong khi ranh giới quyền hoặc revision đã thay đổi ngoài ý định.

## 12. Chẩn đoán theo loại lỗi

| Dạng lỗi | Nguyên nhân thường gặp | Điều cần kiểm tra |
|---|---|---|
| Parse template | Delimiter, cú pháp if/range, hàm không tồn tại | Chuỗi template đúng field và phiên bản hàm |
| Missing key | Lookup trực tiếp tới key không có | Dữ liệu generator và tên key |
| Type error | Map/chuỗi/null không theo hợp đồng | Schema nguồn, kiểu trước khi gọi hàm |
| Fail có chủ đích | Điều kiện validate do người viết đặt | Thông báo lỗi và dữ liệu vi phạm |
| Kubernetes schema | Template đưa chuỗi vào field boolean/object | Kiểu CRD và phương pháp tạo cấu trúc |
| Tên trùng hoặc không hợp lệ | Chuẩn hóa/cắt tên, dữ liệu trùng | Toàn bộ tập tên sau render |
| Source hoặc destination lỗi | Application đã sinh nhưng cấu hình chưa hợp lệ | Project, repository, path, cluster |
| Network/authentication của generate | CLI chưa truy cập được dịch vụ | Context, endpoint và credential |
| Biểu thức còn nguyên sau render | Sai engine, escape sai tầng hoặc nguồn không được xử lý như dự kiến | goTemplate và từng tầng render |

Thông báo lỗi có thể chứa template hoặc dữ liệu field. Không đặt secret vào những field dễ xuất hiện trong log để rồi phải dựa vào redaction.

Khi template nhiều dòng, lỗi có thể nằm ở một field khác field được kiểm tra đầu tiên trong sổ ghi chép. Chọn từng ca thay một điều kiện và ghi cả field bị lỗi để tránh đoán.

Một lỗi render không chứng minh mọi Application đã ngừng tác động. Luôn quan sát trạng thái live của các Application hiện có khi điều tra sự cố.

## 13. Bộ ca kiểm tra nên giữ cùng cấu hình

| Ca | Kết quả kỳ vọng |
|---|---|
| Mọi key bắt buộc hợp lệ | Sinh đúng số lượng và spec |
| Thiếu revision | Lookup báo lỗi |
| Revision rỗng | Fail nội dung rõ ràng |
| Namespace ngoài allowlist | Bị từ chối trước khi tạo output hợp lệ |
| Thiếu optional suffix | Render dùng default đã quy định |
| Optional có chuỗi rỗng | Hành vi đúng hợp đồng, không đánh đồng với mọi kiểu null |
| Sai kiểu map/chuỗi | Bị schema hoặc validation chặn đúng giai đoạn |
| Key có dấu gạch/chéo | Truy cập đúng và kiểm tra thiếu theo thiết kế |
| Key thừa | Bị schema chặn nếu hợp đồng yêu cầu; không trông chờ missingkey |
| Hai đầu vào cùng tên sau normalize | Bộ kiểm tra tập phát hiện trùng |
| Render qua Helm | Hai tầng cho cùng ApplicationSet/Application mong muốn |
| Đổi cú pháp engine | Không đổi định danh/source/destination ngoài ý định |

Không cần viết test lặp lại mọi ký tự YAML. Cần kiểm tra các ranh giới và hành vi mà một thay đổi template có thể làm sai.

Một bằng chứng hữu ích gồm version, file/revision nguồn, loại generator, bộ tham số đã làm sạch, kết quả mong đợi, output hoặc lỗi thực tế và trạng thái live nếu đã áp dụng.

## 14. Câu hỏi tự kiểm tra

1. `goTemplate: true` có tự bật `missingkey=error` không?
2. Vì sao một key thừa không được dùng có thể không gây lỗi?
3. Khác biệt giữa key thiếu và chuỗi rỗng là gì?
4. Tại sao `.optional | default "x"` có thể vẫn lỗi khi optional không tồn tại?
5. Dig có tự sửa một object cha sai kiểu không?
6. Haskey có chứng minh giá trị không rỗng không?
7. Vì sao không thể mở range ở field này rồi đóng ở field khác?
8. Khi nào một chuỗi đã normalize vẫn chưa phù hợp làm label value?
9. Vì sao fallback project về default có thể gây rủi ro?
10. Chuyển `{{path}}` sang Go Template cần chú ý cấu trúc nào?
11. Khi ApplicationSet nằm trong Helm chart, cần kiểm tra mấy tầng render?
12. Một lỗi template có bảo đảm mọi Application live đã rollback không?

Bài thực hành đạt mục tiêu khi người học mô tả được hợp đồng dữ liệu, phân biệt lỗi thiếu với lỗi giá trị và chứng minh cả trường hợp thành công lẫn từ chối trước khi đưa template vào quản lý nhiều Application.

## Tài liệu đối chiếu

Các hàm và hành vi cần được kiểm tra theo release Argo CD đang dùng. Tài liệu `stable` và thư viện có thể cập nhật; một hàm có trong tài liệu hiện tại chưa chắc có trong bản triển khai cũ.

- [ApplicationSet Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/)
- [Go Text Template](https://pkg.go.dev/text/template)
- [Sprig dictionary functions](https://masterminds.github.io/sprig/dicts.html), [default functions](https://masterminds.github.io/sprig/defaults.html) và [flow control](https://masterminds.github.io/sprig/flow_control.html)
- [ApplicationSet templates](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/)
- [List generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-List/) và [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/)
- [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/)
- [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)
