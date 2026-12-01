# Kiểm soát bí mật trong manifest được render, cache và đầu ra chẩn đoán

Một repository không chứa plaintext credential vẫn có thể tạo ra manifest chứa giá trị thật khi render. Sau đó dữ liệu có thể đi vào cache, file tạm, lỗi plugin, log CI hoặc gói hỗ trợ. Vì vậy, kiểm soát bí mật phải bao phủ đường đi sau khi source được đọc, không dừng ở việc quét Git.

Trong module **DEVOPS_ARGO_CD**, Argo CD render desired manifests, đối soát với cluster và thực hiện sync theo cấu hình. Bài học tập trung vào ranh giới dữ liệu tại các bước này: giảm giá trị bí mật đi qua render, hiểu phạm vi redaction và tạo đầu ra chẩn đoán chỉ gồm thông tin cần thiết.

Ví dụ dùng tài liệu Argo CD stable hiện hành cùng lab local với marker giả lập. Marker không phải credential có quyền truy cập. Không thay marker bằng secret thật để thử bộ lọc, không apply fixture lên cluster và không truy cập Redis trực tiếp chỉ để tìm nội dung bí mật. Các lệnh là hướng dẫn thực hành cho môi trường lab đã chuẩn bị.

## 1. Kiểm kê dữ liệu từ source tới gói chẩn đoán

```mermaid
flowchart LR
    S[Source Git, chart và values] --> R[Helm, Kustomize hoặc CMP render]
    P[Provider hoặc khóa giải mã] --> R
    R --> M[Generated manifests]
    M --> C[Cache và trao đổi nội bộ]
    M --> A[Apply vào Kubernetes]
    R --> E[stderr, lỗi và log]
    C --> U[API, UI và công cụ hỗ trợ]
    E --> L[Log collector và artifact]
    U --> D[Gói chẩn đoán được chia sẻ]
    L --> D
```

Với mỗi khối cần biết: có chứa giá trị thật không, ai truy cập được, có bản sao/backup nào và tồn tại bao lâu. Một bộ lọc ở cuối đường không xóa dữ liệu đã đi qua các khối trước.

| Loại dữ liệu | Ví dụ | Cách xử lý khi chẩn đoán |
|---|---|---|
| Reference | Secret name, key name, provider path | Giữ theo nhu cầu; metadata vẫn cần phân loại |
| Giá trị credential | Token, password, private key | Không đưa vào log/báo cáo thông thường |
| Biểu diễn đảo ngược | Base64, URL chứa user/password | Vẫn xem là dữ liệu nhạy cảm |
| Ciphertext | Dữ liệu mã hóa bằng cơ chế được chọn | Bảo vệ theo policy và miền key |
| Dữ liệu kỹ thuật tối thiểu | Phiên bản, trạng thái, loại lỗi, số object | Ưu tiên dùng để trả lời câu hỏi chẩn đoán |
| Dump hỗn hợp | Manifest, environment, Secret YAML, archive workspace | Kiểm soát trước khi lưu hoặc chia sẻ |

“Raw” trong bài là dữ liệu đầy đủ ở bước xử lý; “bản chẩn đoán” là dữ liệu được chọn để phục vụ một câu hỏi cụ thể. Đặt tên sanitized.yaml hoặc support.zip không tự làm file an toàn để chia sẻ.

Base64 là biểu diễn có thể đảo ngược, không phải mã hóa bảo mật. Giá trị trong Secret.data vẫn là bí mật dù không trông giống password ban đầu. Tương tự, một bearer token được cắt vài ký tự hoặc URL chứa credential không trở thành dữ liệu công khai chỉ vì đã qua định dạng khác.

## 2. Phân biệt redaction ở API với manifest render nội bộ

Argo CD có cơ chế che dữ liệu nhạy cảm đã biết ở các đường API. Tài liệu security mô tả redaction đối với credential hệ thống và Kubernetes Secret values. Không suy ra mọi chuỗi bí mật trong một field bất kỳ đều được nhận diện. Xem [Argo CD Security: Sensitive Information](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#sensitive-information).

Triển khai server hiện hành có xử lý riêng cho core/v1 Secret khi trả manifest. Đây là xử lý ở đường trả dữ liệu, sau khi manifest đã được tạo; không chứng minh generated output trước đó không mang giá trị. Khi cần xác định hành vi chính xác, đối chiếu release đang cài với [GetManifests implementation](https://github.com/argoproj/argo-cd/blob/master/server/application/application.go), không coi nhánh master là hợp đồng cho mọi bản cũ.

Ba trường hợp cần tách:

- Secret.data/stringData có thể được che ở đường đọc nhận diện đúng loại Secret.
- Cùng giá trị nằm trong ConfigMap, annotation, Helm parameter, command hoặc lỗi plugin có thể không thuộc quy tắc che đó.
- Client render local, Kubernetes API trực tiếp và cache nội bộ là các đường dữ liệu khác với UI/API đã che.

Tài liệu lệnh `argocd app diff` hiện nêu Kubernetes Secrets bị bỏ qua khỏi diff đó. Không dùng diff không hiện dữ liệu làm bằng chứng giá trị chưa được lưu. Xem [app diff command reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

`argocd app manifests` có source git/live và chế độ local; kiểm tra từng đường đi theo phiên bản/quyền, không mặc định tất cả có cùng hợp đồng redaction. Xem [app manifests command reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Một màn hình hiện dấu sao có thể là tính năng đúng và hữu ích, nhưng nó không phải phép xác nhận toàn bộ cache, log collector và bản xuất của người vận hành đều không có dữ liệu thật.

## 3. Giảm giá trị đi qua render trước khi thêm bộ lọc

Nếu cluster đích có operator/CSI hoặc luồng cấp Secret riêng, Argo CD có thể chỉ render reference hoặc resource yêu cầu cấp dữ liệu. Không cần inject password vào chart chỉ để workload biết tên Secret/key.

Nếu plugin lấy dữ liệu từ vault hoặc giải mã ciphertext khi render, môi trường repo-server/CMP và các nơi nhận generated manifests trở thành một phần miền tin cậy. Git có thể chỉ giữ placeholder/ciphertext nhưng plaintext xuất hiện sau khi plugin xử lý.

Argo CD khuyến nghị quản lý bí mật tại destination cluster. Tài liệu cũng mô tả rủi ro generated manifests chứa giá trị trong Redis/cache và qua repo-server khi dùng injection trong manifest generation. Xem [Argo CD Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/).

| Câu hỏi kiến trúc | Bằng chứng cần có |
|---|---|
| App có cần Secret được render không? | Hợp đồng cấp dữ liệu workload/operator/CSI |
| Ai được lấy/decrypt giá trị? | Identity, provider policy và key policy |
| Output sau decrypt tới đâu? | Cache, API, file tạm, log và apply |
| Có thể bỏ quyền provider khỏi render không? | Thiết kế cấp dữ liệu ở đích và kế hoạch chuyển |
| Những bản sao cũ còn ở đâu? | Retention/cache/backup/artifact đã kiểm kê |

Nếu đang vận hành plugin injection, kiểm soát ranh giới và đầu ra trước rồi lập kế hoạch chuyển khi phù hợp. Không xóa plugin hoặc đổi phương thức cấp Secret giữa incident mà chưa biết workload sẽ nhận credential bằng gì.

Không nói “không có secret trong Argo CD” chỉ từ một manifest reference. Control plane vẫn có thể có credential quản trị của chính nó hoặc quyền Kubernetes đọc Secret runtime. Phải xét quyền thực và đường dữ liệu của từng loại credential.

## 4. Xem cache là dữ liệu có quyền truy cập

Nếu generated output chứa giá trị thật, cache giữ output đó cần cùng mức phân loại dữ liệu. Nén, serialize hoặc base64 không tạo confidentiality. TLS bảo vệ đường truyền theo cấu hình, không xóa dữ liệu ở hai đầu hoặc trong snapshot.

Các lớp kiểm soát cần phối hợp:

- Chỉ cho thành phần cần thiết truy cập Redis/repo-server; hạn chế truy cập trực tiếp từ workload hoặc người không liên quan.
- Kiểm tra Service, đường truy cập quản trị, quyền port-forward/exec và NetworkPolicy thực được thực thi.
- Xác nhận auth/TLS của Redis/repo-server và cấu hình client kiểm tra certificate phù hợp bản cài.
- Nếu có persistence, snapshot, backup hoặc dump, áp cùng phân loại, quyền và retention tương ứng.
- Quản lý identity/key của render và quyền sửa repository như các đầu vào có thể ảnh hưởng dữ liệu được sinh ra.

NetworkPolicy cần CNI hỗ trợ/thực thi; resource tồn tại chưa đủ chứng minh lưu lượng bị chặn. Kiểm tra pod labels, namespace và các kết nối cần cho bản standalone/HA. Xem [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Không chép một deny policy thiếu allow-list rồi chặn kết nối nội bộ cần cho Argo CD. Lập bảng nguồn/đích/port từ bản cài thực, thử luồng hợp lệ và luồng bị cấm trong phạm vi thay đổi được giao.

Encryption at rest của Kubernetes API không mặc nhiên mã hóa Redis hoặc file plugin. Mỗi nơi lưu cần cấu hình riêng. Bảo vệ Secret trong etcd không thay thế kiểm soát cache render và snapshot của cache.

Quyền UI/Argo CD RBAC cũng không thay cho Kubernetes RBAC hoặc network isolation của dịch vụ nội bộ. Một principal không đọc được app qua UI nhưng được exec vào Pod/cache vẫn có một đường truy cập khác cần đánh giá.

## 5. Hard refresh, restart và TTL không phải thu hồi credential

Hard refresh có ích khi cần lấy kết quả render/cache mới. Nó không bảo đảm xóa an toàn mọi manifest hoặc lỗi cũ ở log collector, artifact, backup và client đã tải về.

CMP errors có thể được cache ở Redis. Tài liệu lưu ý restart repo-server không tự xóa cache lỗi đó và hard refresh được dùng khi phát triển/chẩn đoán CMP. Xem [Debugging a CMP](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/#debugging-a-cmp).

| Hành động | Mục đích chính | Không tự bảo đảm |
|---|---|---|
| Refresh/hard refresh | Đánh giá lại trạng thái hoặc render | Credential lộ không còn hiệu lực |
| Restart một Pod | Khởi động lại process/runtime | Cache/log/backup ở nơi khác đã biến mất |
| Giảm TTL | Giảm thời gian giữ của lớp áp dụng | Mọi bản sao cũ đều bị thu hồi ngay |
| Xóa một artifact | Xử lý một bản sao cụ thể | Không còn bản tải về hoặc backup |
| Rotate/revoke credential | Thay/thu hồi quyền sử dụng giá trị | Xóa mọi dữ liệu lịch sử đã lộ |

Chọn hành động theo câu hỏi đang cần giải quyết. Không chạy Redis FLUSHALL, xóa dữ liệu dùng chung hoặc đổi TTL hàng loạt để “làm sạch secret” khi chưa có runbook, phạm vi và tác động rõ ràng.

Giảm thời gian lưu và phân quyền có giá trị, nhưng hàng rào mạnh hơn là không tạo giá trị trong generated output khi kiến trúc không cần và không phân phối bản raw ra kênh hỗ trợ thông thường.

Khi đã có khả năng lộ credential, cache hết hạn không thay việc thu hồi giá trị ở hệ thống cấp nó. Một bản sao bên ngoài cache vẫn dùng được credential nếu quyền đó chưa bị thay hoặc thu hồi.

## 6. Thiết kế log và lỗi plugin theo hợp đồng đầu ra

CMP generate phải trả Kubernetes YAML/JSON hợp lệ trên stdout. Log chẩn đoán không được trộn vào stream đó. Chuyển log sang stderr tách protocol nhưng stderr vẫn có thể đi tới UI/log, nên không phải nơi an toàn để in credential.

Tài liệu CMP nhắc error output được gửi tới UI và cần tránh dữ liệu nhạy cảm. Xem [CMP configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/config-management-plugins/).

Một schema log được chọn sẵn có thể là:

```json
{
  "event": "manifest_generation_failed",
  "stage": "provider_fetch",
  "errorCode": "ACCESS_DENIED",
  "application": "payments-dev",
  "sourceRevision": "<CONFIG_REVISION>",
  "correlationId": "render-request-0042",
  "durationMs": 250
}
```

Schema minh họa không chứa response body, header xác thực hoặc manifest. Metadata app/revision cũng phải được phân loại theo nơi chia sẻ. Correlation ID nối với bản ghi hạn chế quyền khi điều tra, không phải biến thể rút gọn của token.

Shell `set -x`, printenv/env, curl verbose, cat file giải mã, tee manifest, log toàn bộ command arguments hoặc archive workspace sau lỗi đều có thể tạo bản sao ngoài ý muốn. Masking CI không tự bao phủ mọi biến thể base64, URL-encoding, multiline hoặc response tool sinh ra.

Không nuốt lỗi để tránh in dữ liệu. Render thất bại phải trả nonzero; đừng trả stream rỗng như thành công. Khi prune được bật, xử lý sai kết quả rỗng/partial output có thể gây hậu quả ngoài rò rỉ. Giữ exit code đúng và lỗi tối thiểu; dữ liệu raw chỉ được giữ trong miền truy cập đã thiết kế.

Error text và status message cũng có thể chứa dữ liệu do hệ thống ngoài trả về. Không chọn một field message để công khai chỉ vì nó nằm trong status thay vì Secret.data. Ưu tiên mã lỗi chuẩn hóa, stage và thời điểm.

## 7. Lab local với marker giả lập trong Helm output

Lab chỉ render trên client, không tạo Application hoặc apply Secret. Dùng Bash, Helm, jq và **yq v4 của Mike Farah**, vì công cụ khác cùng tên yq có cú pháp khác. Tạo thư mục lab riêng:

```text
render-boundary-lab/
└── chart/
    ├── Chart.yaml
    ├── values.yaml
    └── templates/
        ├── secret.yaml
        └── configmap.yaml
```

`chart/Chart.yaml`:

```yaml
apiVersion: v2
name: render-boundary-lab
version: 0.1.0
type: application
```

`chart/values.yaml`:

```yaml
syntheticLab: true
includeWrongField: true
labCanary: ARGO_RENDER_LAB_004_CANARY_NOT_A_CREDENTIAL
```

Marker là chuỗi công khai không có quyền truy cập hệ thống. Không thay nó bằng token thật rồi commit values để thử scanner.

`chart/templates/secret.yaml`:

```yaml
{{- if not .Values.syntheticLab }}
{{- fail "syntheticLab must be true for this fixture" }}
{{- end }}
apiVersion: v1
kind: Secret
metadata:
  name: synthetic-render-secret
type: Opaque
data:
  token: {{ .Values.labCanary | b64enc | quote }}
```

`chart/templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: synthetic-render-config
data:
  publicMode: render-test
  {{- if .Values.includeWrongField }}
  diagnosticToken: {{ .Values.labCanary | quote }}
  {{- end }}
```

Secret mô phỏng giá trị ở field đúng loại nhưng vẫn xuất hiện trong output raw. ConfigMap cố ý chứa cùng marker ở field sai để chứng minh bộ lọc chỉ biết Secret không nhận diện hết dữ liệu nhạy cảm.

Fixture không phải mẫu nên triển khai. Chỉ dùng trên client lab, không dùng đường dẫn này làm source cho Argo CD hoặc upload cả thư mục lên hệ thống hỗ trợ. Các phần tiếp theo thu thập output trong thư mục tạm riêng và chỉ công khai báo cáo được chọn.

## 8. Thu thập raw riêng, parse có cấu trúc và chỉ xuất báo cáo tối thiểu

Trong root thư mục lab, lưu script dưới thành `collect-lab.sh`. Script chỉ đọc chart synthetic ở phần 7. Nó không gọi Argo CD, Kubernetes hoặc provider. Các file raw và stderr chỉ ở thư mục tạm có quyền hạn chế, được dọn khi process kết thúc bình thường qua trap.

```bash
#!/usr/bin/env bash
set -euo pipefail
set +x
umask 077

for tool in helm yq jq grep base64 tr mktemp; do
  command -v "$tool" >/dev/null
done

variant=${INCLUDE_WRONG_FIELD:-true}
[[ "$variant" == true || "$variant" == false ]]
readonly marker=ARGO_RENDER_LAB_004_CANARY_NOT_A_CREDENTIAL
marker_b64=$(printf '%s' "$marker" | base64 | tr -d '\n')
lab_tmp=$(mktemp -d)
cleanup() {
  rm -rf -- "$lab_tmp"
}
trap cleanup EXIT

if ! helm template render-lab ./chart \
  --set "includeWrongField=$variant" \
  > "$lab_tmp/raw.yaml" 2> "$lab_tmp/render.stderr"; then
  printf '%s\n' 'stage=render result=failed raw_output=withheld' >&2
  exit 10
fi

# Mike Farah yq v4: convert each YAML document to JSON.
if ! yq eval -o=json -I=0 '.' "$lab_tmp/raw.yaml" \
  > "$lab_tmp/objects.json" 2> "$lab_tmp/parse.stderr"; then
  printf '%s\n' 'stage=parse result=failed raw_output=withheld' >&2
  exit 11
fi

# Restrict this exercise to exactly the two known fixture kinds.
if ! jq -s '
  map(select(. != null)) |
  if length != 2 then error("unexpected fixture count")
  elif any(.[]; .apiVersion != "v1") then error("unexpected apiVersion")
  elif ([.[].kind] | sort) != ["ConfigMap", "Secret"]
    then error("unexpected fixture kinds")
  else . end
' "$lab_tmp/objects.json" \
  > "$lab_tmp/normalized.json" 2> "$lab_tmp/validate.stderr"; then
  printf '%s\n' 'stage=validate result=failed raw_output=withheld' >&2
  exit 12
fi

# Demonstration only: this masks known Secret data, keeps ConfigMaps unchanged.
if ! jq '
  map(
    if .apiVersion == "v1" and .kind == "Secret" then
      {
        apiVersion: .apiVersion,
        kind: .kind,
        metadata: {name: .metadata.name},
        type: .type,
        data: ((.data // {}) | with_entries(.value = "<redacted>"))
      }
    else . end
  )
' "$lab_tmp/normalized.json" \
  > "$lab_tmp/secret-only-redacted.json" \
  2> "$lab_tmp/filter.stderr"; then
  printf '%s\n' 'stage=filter result=failed raw_output=withheld' >&2
  exit 13
fi

candidate_result=not_detected
if grep -Fq -- "$marker" "$lab_tmp/secret-only-redacted.json" ||
   grep -Fq -- "$marker_b64" "$lab_tmp/secret-only-redacted.json"; then
  candidate_result=blocked
fi
printf 'secret_only_candidate_canary=%s\n' "$candidate_result"

# Build a new report, rather than sharing the filtered object dump.
if ! jq '
  {
    reportSchema: 1,
    resourceCount: length,
    kinds: (map(.kind) | unique | sort),
    secretObjectCount:
      (map(select(.apiVersion == "v1" and .kind == "Secret")) | length)
  }
' "$lab_tmp/normalized.json" \
  > "$lab_tmp/report.json" 2> "$lab_tmp/report.stderr"; then
  printf '%s\n' 'stage=report result=failed raw_output=withheld' >&2
  exit 14
fi

if grep -Fq -- "$marker" "$lab_tmp/report.json" ||
   grep -Fq -- "$marker_b64" "$lab_tmp/report.json"; then
  printf '%s\n' 'stage=report result=blocked' >&2
  exit 15
fi

cat "$lab_tmp/report.json"
if [[ "$candidate_result" == blocked ]]; then
  exit 20
fi
```

Trong script này, biến marker công khai có thể đi vào argument của grep vì nó không phải credential. Không sao chép mẫu argument như vậy cho token thật. Thư mục tạm không được đặt trong thư mục artifact CI hoặc đồng bộ cloud tự động.

yq đọc nhiều document YAML thành JSON stream, jq slurp thành array để kiểm tra và dựng báo cáo. Xem [yq JSON conversion](https://mikefarah.gitbook.io/yq/usage/convert) và [jq manual](https://jqlang.org/manual/). Parser/validator cũng có stderr riêng, vì lỗi parse có thể dẫn lại một phần input nhạy cảm.

Bộ lọc Secret ở script cố ý chưa đủ tốt để phát hành một object dump tổng quát. Nó là đối chứng cho phép thử: Secret data bị thay nhưng ConfigMap được giữ nguyên. Không apply `secret-only-redacted.json` hoặc dùng nó làm desired state; dấu `<redacted>` không phải giá trị thay thế để đưa vào cluster.

Bản report được xây từ tập field cho phép mới: schema, số object và loại object đã được giới hạn. Nó không chứa data, annotation, name, command, error text hoặc spec. Báo cáo này trả lời câu hỏi “render sinh loại/số object nào”, không trả lời mọi câu hỏi về tính đúng đắn của ứng dụng.

Trap dọn file là vệ sinh local, không phải secure erase hoặc chứng minh không có bản sao ở swap, snapshot hay filesystem khác. Trong lab chỉ có marker giả; với dữ liệu thật, môi trường thu thập phải được bảo vệ từ đầu theo phân loại và retention đã chấp nhận.

## 9. Chạy phép thử đúng/sai và diễn giải kết quả

Chạy với ConfigMap chứa marker. Exit code 20 là kết quả mong đợi của việc chặn candidate, không phải lỗi render:

```bash
set +e
INCLUDE_WRONG_FIELD=true bash ./collect-lab.sh
lab_status=$?
set -e
test "$lab_status" -eq 20
```

Kỳ vọng thấy `secret_only_candidate_canary=blocked`, cùng report resourceCount=2 và secretObjectCount=1. Không thấy giá trị marker/base64 trong report được xuất. Bản filtered object không được in, dù nó vẫn chứa marker ở ConfigMap.

Tiếp theo bỏ field ConfigMap cố ý sai nhưng vẫn có Secret chứa marker trong output raw:

```bash
INCLUDE_WRONG_FIELD=false bash ./collect-lab.sh
```

Kỳ vọng exit code 0 và `secret_only_candidate_canary=not_detected`. Kết quả này chỉ nói marker đã biết không xuất hiện trong candidate đã che, không chứng minh raw không có giá trị hoặc bộ lọc phát hiện được mọi secret. Raw Secret vẫn có dữ liệu base64 trước khi che.

Các kết quả học được:

| Quan sát | Kết luận có thể rút ra | Kết luận không được suy ra |
|---|---|---|
| Marker trong Secret raw | Render có thể tạo bản sao giá trị | Giá trị chỉ tồn tại trong Kubernetes API |
| Secret đã che nhưng ConfigMap còn marker | Quy tắc theo kind có phạm vi hẹp | Mọi field nhạy cảm sẽ được che tự động |
| Report không có marker | Field lựa chọn không mang marker fixture | Không có kiểu secret khác trong toàn pipeline |
| Parse/validate lỗi trả nonzero | Pipeline chặn báo cáo sai hợp đồng | stderr lỗi có thể công khai ngay |
| Thư mục tạm được dọn | Bản local theo trap đã được xử lý | Cache/snapshot/artifact khác cũng đã bị xóa |

Có thể thử thêm document kind ngoài fixture hoặc YAML lỗi trên bản sao lab để kiểm tra pipeline không fallback sang cat raw. Chỉ giữ thông báo stage/result; không sửa script thành “nếu parse lỗi thì upload toàn bộ file để debug”.

Phép thử marker là kiểm tra hồi quy cho một đường dữ liệu xác định. Nếu cần kiểm tra base64, URL-encoding, JSON escaping hoặc multiline ở hệ thống thật, định nghĩa từng fixture giả tương ứng. Không khẳng định một grep đơn lẻ là bộ phát hiện bí mật tổng quát.

Cũng không dùng credential thật để chứng minh log masking hoạt động. Một phép thử masking thất bại với credential thật đã là một lần lộ; fixture không có quyền giúp học và kiểm tra hành vi mà không tạo sự cố đó.

## 10. Tạo đầu ra chẩn đoán cho một câu hỏi cụ thể

Trước khi thu thập dữ liệu, xác định câu hỏi: app chưa resolve revision, render lỗi, sync lỗi hay Pod chưa Ready? Mỗi câu hỏi cần tập field khác nhau. Đừng bắt đầu bằng dump tất cả Application/Secret/Pod/environment.

| Câu hỏi | Đầu ra tối thiểu nên cân nhắc | Dữ liệu cần thận trọng khi bổ sung |
|---|---|---|
| Đang dùng revision nào? | App name, sync revision/status, thời điểm | Repo URL có credential, Helm parameters |
| Render hỏng ở bước nào? | Tool version, stage, error code, request ID | stderr đầy đủ, source files, provider response |
| Sync có chạy không? | Operation phase, thời điểm, loại resource lỗi | Operation message, resource manifest |
| Workload đã sẵn sàng chưa? | Replica counts, Pod phase, readiness | Env/command, logs và debug dump |
| Secret đã được cấp chưa? | Resource tồn tại, controller condition có chọn lọc | data/stringData, template output, provider payload |
| Lỗi cache hay source? | Config revision, lần refresh, trạng thái render | Dump Redis hoặc toàn bộ generated manifest |

Ví dụ chỉ lấy một số field của Application lab, với context/namespace/tên minh họa:

```bash
kubectl --context management -n argocd get application payments-dev \
  -o jsonpath='{.metadata.name}{"\t"}{.status.sync.revision}{"\t"}{.status.sync.status}{"\t"}{.status.health.status}{"\t"}{.status.operationState.phase}{"\n"}'
```

Client vẫn phải có quyền đọc Application và có thể nhận object đầy đủ trước khi định dạng; JSONPath chỉ hạn chế output, không hạ quyền truy cập của client. Giá trị status dạng enum thường phù hợp hơn message tự do, nhưng metadata vẫn phải thuộc phạm vi được phép chia sẻ.

Không thêm `.spec.source.helm.values`, toàn bộ parameters, plugin.env hoặc annotations vào báo cáo chỉ vì chúng nằm trên Application thay vì Secret. Nếu người triển khai từng đặt credential tại đó, output sẽ mang dữ liệu đó.

Đối với Secret, một lệnh get mặc định chỉ hiển thị thông tin tổng quan; thay `-o yaml/json` hoặc decode là đổi hẳn mức dữ liệu đang lấy. Tương tự `kubectl describe` không phải bộ khử bí mật cho mọi resource: literal environment, command, annotation hoặc event có thể chứa dữ liệu nhạy cảm.

Một allow-list có ích khi mỗi field có lý do giữ lại và không tự chứa object/string không kiểm soát. Đưa toàn bộ status/message/spec vào một field diagnostics rồi gọi nó là allow-list chỉ đổi chỗ dữ liệu raw.

## 11. Thu thập log khi cần giữ bằng chứng chi tiết

Có trường hợp report tối thiểu chưa đủ để điều tra. Khi đó tách bản raw hạn chế quyền khỏi bản tóm tắt được chia sẻ, ghi rõ owner, người được đọc, nơi lưu và thời gian giữ. Chỉ thu thập phạm vi thời gian/component cần thiết.

Một trình tự phù hợp:

1. Ghi thời điểm và correlation ID của lỗi, version/chart/config revision liên quan.
2. Dùng status tối thiểu xác định component/stage nghi vấn.
3. Thu thập log cần thiết vào nơi lưu đã kiểm soát, không vào stdout CI hoặc ticket.
4. Kiểm tra dữ liệu nhạy cảm và tạo bản tóm tắt từ field đã chọn.
5. Xác nhận quyền người nhận và retention của cả raw lẫn report trước khi phát hành.
6. Gỡ cấu hình debug tạm và xử lý bản sao theo kế hoạch sau điều tra.

Giới hạn `--since` hoặc `--tail` giảm dung lượng, không khử dữ liệu nhạy cảm trong các dòng còn lại. `--previous` có thể lấy log container trước; nó cũng là dữ liệu cần được kiểm soát như log hiện tại.

Không giả định mức info không chứa bí mật. CMP stderr có thể được ghi ngay cả lúc generate thành công; tool/provider có thể in raw response trước khi wrapper biết có lỗi. Kiểm tra cả đường thành công, lỗi xác thực, timeout và parse error bằng fixture.

Nếu plugin cần giữ thư mục debug tạm, chỉ giữ đúng dữ liệu tối thiểu, tránh dump environment và source/decrypted files mặc định. Tài liệu CMP mô tả file debug có thể còn trên volume và cần dọn sau khi xong. Việc thư mục làm việc một request được xóa không tự bao phủ thư mục debug tự tạo.

Debug container, exec, port-forward và quyền đọc log là các quyền dữ liệu thực. Người được phép điều tra repo-server/CMP có thể tiếp cận input hoặc identity có quyền decrypt; phải phân quyền theo nhu cầu, không chỉ gắn nhãn “read-only support”.

Khi cần gửi cho bên hỗ trợ, report nên mô tả trigger, lỗi đã chuẩn hóa, version, phạm vi ảnh hưởng và bằng chứng được chọn. Không đính kèm archive workspace, Redis snapshot, Secret export hoặc screenshot lộ credential để thay cho mô tả.

## 12. Thiết kế CI artifact và gói hỗ trợ theo danh sách cho phép

Một pipeline render thường tạo nhiều file trung gian hơn người viết workflow nhận ra: stdout/stderr, dependency cache, workspace snapshot, report scanner, shell trace và artifact lúc failure. Chính sách artifact phải chọn file cụ thể thay vì upload cả thư mục làm việc.

| Điểm kiểm soát | Thiết kế cần có |
|---|---|
| Trước render | Giảm quyền/giá trị không cần; dùng source và tool version đã chọn |
| Trong render | Stdout là protocol; stderr/log theo schema và exit code đúng |
| File trung gian | Quyền local, nơi lưu tách artifact công khai, thời gian giữ |
| Khi lỗi | Không fallback sang in raw hoặc archive toàn bộ workspace |
| Khi upload | Chọn file report cụ thể đã qua kiểm tra, đúng người nhận |
| Sau điều tra | Gỡ debug, xử lý artifact/log/snapshot theo retention và bằng chứng |

Một report scanner cũng có thể chứa đoạn source hoặc giá trị tìm thấy. Kiểm tra format và cấu hình scanner trước khi đưa report đó vào ticket/PR công khai. Scanner cần báo vị trí/quy tắc phù hợp; đừng biến sự phát hiện thành một bản sao credential mới được phân phối rộng hơn.

Chỉ bỏ Secret.data/stringData bằng regex không đủ cho YAML multiline, JSON, List object, template lỗi hoặc credential ở field tùy ý. Parser theo cấu trúc hỗ trợ xử lý loại dữ liệu, nhưng allow-list vẫn cần thiết nếu không thể phân loại mọi field tự do.

Nếu định dạng đầu vào không đúng hợp đồng, không phát hành báo cáo có nội dung raw để “giúp người dùng tự đọc”. Trả lỗi chuẩn hóa và giữ dữ liệu chi tiết trong miền quyền phù hợp. Không coi việc giữ nguyên mọi output là điều kiện bắt buộc để có khả năng quan sát.

Mã hóa artifact ở storage và đặt retention ngắn là các lớp bổ sung. Người có quyền tải/giải mã vẫn đọc được nội dung; một URL chia sẻ rộng có thể mở dữ liệu vượt khỏi quyền ban đầu dù file được mã hóa ở phía storage.

## 13. Xử lý sự cố có khả năng lộ bí mật qua đầu ra

Khi phát hiện giá trị thật trong manifest/log/artifact ngoài phạm vi, đừng tiếp tục paste nó vào một kênh mới để minh họa. Ghi nhận vị trí, thời gian, loại credential và phạm vi người có thể đọc bằng metadata cần thiết.

Các việc cần phối hợp theo runbook:

- Ngăn tạo/phân phối thêm bản sao: điều chỉnh luồng render/debug/upload hoặc phạm vi truy cập phù hợp, giữ đủ bằng chứng điều tra.
- Đánh giá credential có thể bị sử dụng ở đâu; thu hồi/rotate tại hệ thống cấp theo thứ tự giữ dịch vụ hoạt động.
- Kiểm kê các bản sao: cache, log collector, artifacts, ticket, backup, client tải về và output CI.
- Xử lý truy cập/retention và bản sao theo quyền/pháp quy nội bộ, không phá dữ liệu dùng chung bằng một thao tác cache hàng loạt.
- Sửa nguồn gây lộ, thêm fixture hồi quy và xác nhận lại cả đường thành công/lỗi.

Xóa output không làm credential tự mất hiệu lực. Ngược lại, rotate credential không xóa nội dung đã lộ; cả quản lý quyền sử dụng và xử lý dữ liệu lịch sử đều cần quyết định riêng.

Nếu debug key/identity render đã lộ, đánh giá phạm vi secret store mà identity đó có thể truy cập. Không chỉ xử lý một Secret được nhìn thấy trong ticket rồi bỏ qua quyền đọc nguồn rộng hơn.

Khôi phục quan sát sau sự cố không có nghĩa bật lại toàn bộ debug. Chọn event/stage/errorCode, metric và correlation ID đủ dùng; giữ cơ chế lấy chi tiết có kiểm soát cho những câu hỏi thật sự cần dữ liệu đó.

## 14. Các phép kiểm tra để duy trì ranh giới dữ liệu

Không cần liên tục dump cache để kiểm tra cache có bí mật hay không. Kiểm tra kiến trúc render, cấu hình luồng dữ liệu và quyền truy cập bằng dữ liệu synthetic; khi điều tra dữ liệu thật, dùng quy trình hạn chế quyền đã thiết kế.

| Phép kiểm tra lab | Kết quả cần thấy |
|---|---|
| Marker ở Secret.data | Raw có biểu diễn base64; đường che Secret xử lý field đúng phạm vi |
| Marker ở ConfigMap/annotation giả | Không dựa riêng vào kind Secret; candidate không được tự phát hành |
| Plugin lỗi chứa marker giả ở stderr | Kiểm tra đường UI/log, sửa wrapper không phát raw response |
| YAML/JSON đầu vào lỗi | Parser trả nonzero, không in lại source vào report |
| Loại resource ngoài fixture/policy | Chặn hoặc dùng xử lý đã định nghĩa, không tự pass |
| Luồng network không được phép ở lab | Kết nối bị từ chối đúng lớp; luồng Argo CD hợp lệ vẫn chạy |
| Hard refresh sau một lỗi synthetic | Có kết quả mới để chẩn đoán; không báo đã thu hồi mọi bản sao cũ |
| Artifact failure path | Chỉ report đã chọn được upload, raw/stderr không bị gom mặc định |

Ghi lại phạm vi kiểm tra: version component/CLI, tool render, đường API, policy, thời điểm và fixture. Sau upgrade, thay plugin hoặc đổi công cụ log/CI, lặp các phép thử liên quan vì đường dữ liệu hoặc redaction có thể đổi.

Test marker không thay review quyền repository. Người sửa source được Argo CD tin cậy có thể ảnh hưởng output render hoặc workload; cần giữ review/checks, provider scope và isolation tương ứng với identity đang có trong môi trường render.

## 15. Tiêu chí hoàn tất và bằng chứng vận hành

Bài thực hành hoàn tất khi người học có thể:

- Vẽ đường dữ liệu từ source/provider qua render, cache, API và output chẩn đoán, chỉ rõ nơi có thể chứa giá trị thật.
- Giải thích tại sao UI/API che Secret không chứng minh cache hoặc field tùy ý không chứa bí mật.
- Chạy fixture local, thấy bộ lọc Secret không xử lý marker ở ConfigMap và không xuất candidate đó.
- Tạo report mới chỉ gồm field đã chọn, không dùng object dump đã đổi tên làm báo cáo an toàn.
- Giữ lỗi/exit code đúng mà không in stderr/raw body trong đường failure.
- Chỉ ra quyền, network, retention và runbook cần cho dữ liệu cache/log/backup của bản cài thực.

Một hồ sơ kiểm tra hữu ích có thể ghi PASS/FAIL theo fixture, tool/component version, đường dữ liệu được thử, artifact report và owner xử lý lỗi. Không chép secret hoặc bản base64/hash tùy ý của nó vào bằng chứng kiểm tra.

Đối với hệ thống thật, cần xác minh nguồn cấp giá trị, phạm vi identity render, phương thức cache/TLS, quyền chẩn đoán và nơi phát hành artifact. Kết quả lab không được mở rộng thành tuyên bố mọi ứng dụng hoặc mọi phiên bản Argo CD đã an toàn.

Kiểm soát tốt bắt đầu từ việc giảm giá trị đi vào render, bảo vệ những bản sao phải tồn tại và chọn đầu ra chẩn đoán theo câu hỏi. Redaction là một lớp có phạm vi; khả năng quan sát đáng tin cần giữ cả tính hữu ích của bằng chứng lẫn ranh giới truy cập dữ liệu.