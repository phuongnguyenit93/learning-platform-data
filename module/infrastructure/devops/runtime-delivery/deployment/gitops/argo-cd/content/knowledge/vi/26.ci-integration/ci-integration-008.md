# Xử lý chạy lại và cập nhật đồng thời mà không làm mất thay đổi cấu hình

Một pipeline có thể push cấu hình thành công rồi mất kết nối trước khi nhận kết quả. Một pipeline khác có thể hoàn tất build nhanh hơn dù được kích hoạt sau. Trong lúc đó, người vận hành vừa tăng replica hoặc sửa giới hạn bộ nhớ trong repo GitOps. Nếu job chạy lại bằng cách chép nguyên file cũ lên branch, một lần retry có thể làm mất thay đổi hợp lệ hoặc đưa môi trường về image cũ.

Trong module **DEVOPS_ARGO_CD**, CI tạo artifact và đề xuất thay đổi desired state trong Git; Argo CD đối soát rồi đồng bộ với Kubernetes. Bài học này thiết kế bước cập nhật Git có nhận diện yêu cầu, kiểm tra trạng thái hiện tại và xử lý cạnh tranh. Tính đúng đắn cần được giữ cả khi CI chạy lại, nhiều writer cùng ghi và kết quả push chưa rõ.

Ví dụ dùng Helm values dạng JSON, Git, Bash và jq để quan sát rõ dữ liệu trước/sau. URL, image, SHA, request ID và tên đích là minh họa. Các lệnh chỉ dành cho repo/branch lab đã chuẩn bị; không chạy lên production hoặc sửa cluster để mô phỏng lỗi Git.

## 1. Phân biệt chạy lại, cạnh tranh và yêu cầu đã lỗi thời

| Tình huống | Rủi ro nếu xử lý đơn giản | Kết quả mong muốn |
|---|---|---|
| Cùng yêu cầu chạy lần hai | Tạo thêm commit hoặc lặp tác dụng phụ | Nhận ra yêu cầu đã ghi và trả lại kết quả |
| Hai job cùng đọc commit B | Job sau ghi đè snapshot cũ | Giữ cập nhật đã được chấp nhận ở remote |
| Job release cũ hoàn tất sau release mới | Image cũ trở thành desired state mới nhất | Dừng hoặc đánh dấu yêu cầu bị thay thế |
| Push mất kết nối | Không biết remote đã nhận chưa | Đọc lại remote trước khi quyết định retry |
| Người khác sửa replica/resources | Bot dựng lại file từ template cũ | Giữ nguyên những field ngoài phạm vi bot |
| Hai yêu cầu cùng thay image | Merge text có thể vẫn thành công | Kiểm tra xung đột về ý nghĩa trước khi ghi |

Retry là chạy lại một hành động, không tự biến hành động thành an toàn. Serial execution làm các job ít va chạm hơn, nhưng không tự xác định thứ tự release đúng. Git merge không có conflict cũng chưa chứng minh một release cũ vẫn nên được áp dụng.

Cần định nghĩa kết quả theo nghiệp vụ: yêu cầu nào, cho ứng dụng/môi trường nào, muốn chuyển từ trạng thái nào sang artifact nào. Mọi lần chạy lại của cùng yêu cầu phải dùng cùng dữ liệu này; số lần thử chỉ phục vụ quan sát.

## 2. Đặt bất biến trước khi chọn cơ chế khóa

Bước cập nhật cấu hình trong bài giữ các bất biến sau:

- Artifact được chọn bằng repository và digest đã kiểm chứng; không tự lấy lại tag mutable ở mỗi lần retry.
- Bot chỉ sửa image digest và metadata release thuộc quyền của nó, giữ các field khác từ snapshot remote mới nhất.
- Cùng request ID không được tái sử dụng với payload khác.
- Chỉ chuyển trạng thái khi release hiện tại vẫn khớp điều kiện mà yêu cầu đã được duyệt dựa trên đó.
- Cấu hình và biên nhận xử lý yêu cầu được ghi trong cùng một commit ở cùng branch.
- Không ép remote nhận một lịch sử làm mất commit đã được chấp nhận.

“Không làm mất thay đổi” bao gồm cả thay đổi còn tồn tại trong file và ý nghĩa release. Giữ lịch sử Git nhưng thêm commit mới quay image về bản cũ ngoài ý muốn vẫn là lỗi nghiệp vụ, dù không có commit nào bị xóa.

Giới hạn quyền writer theo repo, branch và đường dẫn là một phần của thiết kế. Các kiểm tra trong script giúp phát hiện sai sót; ruleset, review và kiểm tra phía server cần ngăn writer khác bỏ qua cùng policy. Một bot có quyền bypass mọi quy tắc vẫn có thể phá các bất biến nếu bị cấu hình sai.

## 3. Dùng request ID ổn định và biên nhận bền vững

Một yêu cầu release tối thiểu gồm:

```yaml
requestId: orders-dev-rel-0042
scope: orders-dev
imageRepository: registry.example.com/commerce/orders
expectedDigest: '<DIGEST_D0>'
expectedReleaseRequestId: bootstrap-0001
desiredDigest: '<DIGEST_D1>'
sourceRevision: '<FULL_SOURCE_SHA_CUA_D1>'
```

Đây là dữ liệu yêu cầu minh họa, không phải Kubernetes resource. Expected state được chốt khi chuẩn bị/duyệt yêu cầu; retry không được tự đổi nó thành “bất cứ thứ gì hiện đang ở remote”. Nếu cần chấp nhận một base release khác, đó là quyết định mới và cần được thể hiện bằng yêu cầu mới theo policy.

Request ID nhận diện một ý định đã xác định, khác attempt ID. Ví dụ GitHub giữ `GITHUB_RUN_ID` khi re-run, còn `GITHUB_RUN_ATTEMPT` tăng lên. Nếu dùng run làm định danh, phải kèm repo và scope; một release request riêng vẫn phù hợp khi có nhiều workflow cùng xử lý. Xem [GitHub Actions variables](https://docs.github.com/en/actions/reference/workflows-and-actions/variables).

Giữ payload cùng ID trong nơi lưu có kiểm soát. Không tạo ID ngẫu nhiên mới ở từng retry, không đưa số attempt vào khóa chống lặp. Lần chạy lại phải lấy artifact/payload đã xác định, thay vì rebuild rồi âm thầm dùng digest khác với cùng ID.

Biên nhận trong ví dụ nằm tại `.ci/receipts/orders-dev/<requestId>.json`. Khi tìm thấy:

| Nội dung biên nhận | Xử lý |
|---|---|
| Khớp đầy đủ scope, artifact, source và expected state | Báo yêu cầu đã được ghi; không ghi lại |
| Cùng ID nhưng khác payload | Dừng với xung đột định danh |
| Không có | Tiếp tục kiểm tra điều kiện hiện tại |

Biên nhận nói yêu cầu từng được commit vào branch, không nói image đó hiện vẫn được chọn hoặc đang chạy trên cluster. Nếu release R2 đã thay thế R1, chạy lại R1 phải trả kết quả “đã xử lý trước đó” và giữ R2, không cố khôi phục desired state của R1.

## 4. Kiểm tra xung đột theo field và theo release

Giả sử request R1 muốn đổi digest D0 thành D1. Người vận hành sửa `replicaCount: 2` thành 3 trong lúc job đang chạy. Khi đọc lại remote, image vẫn D0 và release ID vẫn như expected state; bot có thể cập nhật đúng các field release trên file mới, giữ replica 3.

Nếu một release R2 đã đổi D0 thành D2, R1 không còn quyền giả định base D0. Tự đổi D2 thành D1 vì “job R1 chỉ mới chạy xong” là ghi đè ý định mới. Bot cần dừng và báo xung đột về release; người hoặc bộ điều phối quyết định yêu cầu còn hợp lệ không.

Chỉ so digest có một lỗ hổng: trạng thái có thể đi từ D0 sang D2 rồi quay về D0. Request cũ nhìn thấy D0 lần nữa có thể tưởng chưa có gì xảy ra. Bài dùng thêm `expectedReleaseRequestId` để phân biệt các lần chuyển trạng thái. Một rollback về D0 phải có release ID mới, nên request cũ không vượt qua điều kiện chỉ vì digest giống.

Cách này đòi hỏi mọi writer thay release đều cập nhật ID đúng policy và không xóa ledger chống lặp. Nếu ai sửa image nhưng giữ metadata sai, các kiểm tra không còn đầy đủ bằng chứng. Có thể dùng generation/sequence do bộ điều phối cấp để mạnh hơn; không so sánh thứ tự release bằng thứ tự từ điển của Git SHA hoặc chuỗi digest.

## 5. Lặp lại thao tác từ remote mới nhất

```mermaid
flowchart TD
    A[Nhận payload bất biến] --> B[Fetch branch đích]
    B --> C{Có receipt đúng ID?}
    C -->|Khớp payload| D[Báo đã xử lý; không ghi]
    C -->|Khác payload| E[Dừng xung đột định danh]
    C -->|Chưa có| F{Expected release còn khớp?}
    F -->|Không| G[Dừng xung đột release]
    F -->|Có| H[Sửa field cho phép trên snapshot mới]
    H --> I[Kiểm tra diff và render]
    I --> J[Commit cấu hình cùng receipt]
    J --> K[Push bình thường]
    K -->|Thành công| L[Ghi nhận config commit]
    K -->|Thất bại hoặc chưa rõ| M[Đọc lại remote; retry có giới hạn]
    M --> B
```

Git mặc định từ chối push branch không phải fast-forward trong tình huống thông thường. Đây là hàng rào giữ lịch sử, không phải thuật toán chọn release. Không dùng `--force` để vượt qua cạnh tranh. Xem [git push và fast-forward](https://git-scm.com/docs/git-push).

Sau một push bị từ chối, dựng lại thay đổi từ snapshot remote mới nhất và kiểm tra lại expected state. Không chép lại toàn bộ file được tạo từ snapshot đầu. Rebase/merge có thể hợp lệ trong quy trình khác, nhưng không được thay bước đánh giá xung đột nghiệp vụ bằng việc tự chọn `ours` hoặc `theirs`.

Push lỗi cũng có thể do quyền, hook, branch protection hoặc network. Không phân loại mọi exit code khác 0 là cạnh tranh. Nếu remote không đọc được, kết quả là chưa xác định; cần đối soát trước thao tác tiếp theo. Nếu remote không đổi và không có receipt, sửa nguyên nhân lỗi thay vì tạo commit liên tục.

## 6. Chuẩn bị repo lab có phạm vi thay đổi nhỏ

Dùng một repo GitOps riêng và branch `ci-race-lab` tồn tại sẵn trên remote `origin`. Branch lab cho phép writer được giao push bình thường, không cho rewrite lịch sử. Không thay branch production bằng branch lab. Mỗi runner/terminal dùng clone riêng, có Git identity và quyền phù hợp.

```text
gitops-config/
├── charts/orders/
│   ├── Chart.yaml
│   └── templates/deployment.yaml
├── environments/dev/orders.values.json
└── .ci/receipts/orders-dev/
```

File `environments/dev/orders.values.json` ban đầu:

```json
{
  "replicaCount": 2,
  "image": {
    "repository": "registry.example.com/commerce/orders",
    "digest": "<DIGEST_D0_THUC>"
  },
  "resources": {
    "requests": {"cpu": "50m", "memory": "64Mi"},
    "limits": {"cpu": "250m", "memory": "256Mi"}
  },
  "trace": {
    "sourceRevision": "<FULL_SOURCE_SHA_CUA_D0>",
    "releaseRequestId": "bootstrap-0001"
  }
}
```

Thay placeholder bằng digest dạng `sha256:` cộng 64 ký tự hex và SHA thực trước khi chạy. JSON giúp jq sửa có cấu trúc và cũng dùng được làm values đầu vào trong lab Helm; không sửa JSON/YAML bằng thay chuỗi không kiểm soát.

`charts/orders/Chart.yaml`:

```yaml
apiVersion: v2
name: orders
version: 0.1.0
type: application
```

`charts/orders/templates/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}
  annotations:
    trace.example.com/release-request-id: {{ .Values.trace.releaseRequestId | quote }}
    trace.example.com/source-revision: {{ .Values.trace.sourceRevision | quote }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app: {{ .Release.Name }}
  template:
    metadata:
      labels:
        app: {{ .Release.Name }}
    spec:
      containers:
        - name: orders
          image: {{ printf "%s@%s" .Values.image.repository .Values.image.digest | quote }}
          resources:
            {{- toYaml .Values.resources | nindent 12 }}
```

Lab này kiểm tra Git và render, không yêu cầu deploy image mẫu lên cluster. Khi dùng chart cho workload thật, bổ sung các cấu hình vận hành phù hợp như port, probes, security context và policy image theo ứng dụng; không coi manifest tối giản là chuẩn production.

Commit nội dung bootstrap vào branch lab trước khi diễn tập. Không commit receipt giả cho yêu cầu chưa xử lý. Thư mục receipt rỗng có thể chưa xuất hiện trong Git; script sẽ tạo khi ghi yêu cầu đầu.

## 7. Hợp đồng của script cập nhật

Script ở phần sau chạy bằng Bash trong root của một clone sạch của repo lab. Runner cần Git có `switch`, jq, Helm và công cụ `cmp`. Lưu script bên ngoài clone để không tạo untracked file làm sai điều kiện workspace sạch. Không dùng workspace chung giữa hai job.

Các biến đầu vào bắt buộc:

| Biến | Nguồn và ý nghĩa |
|---|---|
| `REQUEST_ID` | ID yêu cầu ổn định qua các lần thử |
| `IMAGE_REPOSITORY` | Repository artifact đã được chọn |
| `EXPECTED_DIGEST` | Digest hiện hành khi chuẩn bị yêu cầu |
| `EXPECTED_REQUEST_ID` | Release request hiện hành khi chuẩn bị yêu cầu |
| `DESIRED_DIGEST` | Digest artifact muốn đưa vào môi trường |
| `SOURCE_REVISION` | Full source SHA gắn với artifact mới |

Branch, scope và đường dẫn được cố định trong script lab. Không nhận tùy ý đường dẫn từ nội dung PR hoặc event rồi cho bot ghi bằng credential có quyền. Dữ liệu build, approval và release request phải đến từ luồng đáng tin; kiểm tra regex chỉ kiểm tra định dạng.

Ví dụ thiết lập đầu vào sau khi đã có artifact thật:

```bash
export REQUEST_ID=orders-dev-rel-0042
export IMAGE_REPOSITORY=registry.example.com/commerce/orders
export EXPECTED_DIGEST='sha256:<64_HEX_CUA_D0>'
export EXPECTED_REQUEST_ID=bootstrap-0001
export DESIRED_DIGEST='sha256:<64_HEX_CUA_D1>'
export SOURCE_REVISION='<FULL_SOURCE_SHA_CUA_D1>'
bash /duong-dan-ngoai-clone/update-orders-release.sh
```

Thay toàn bộ placeholder. Script từ chối một yêu cầu có expected digest bằng desired digest để giữ lab tập trung vào chuyển release; một hệ thống thật có thể định nghĩa no-op riêng, nhưng vẫn cần phân biệt “đã xử lý yêu cầu” với “trùng artifact mà chưa có bằng chứng”.

Một receipt khớp sẽ kết thúc thành công mà không tạo commit. Nếu digest đã là desired nhưng không có receipt và expected state không khớp, script dừng thay vì suy đoán ai đã áp dụng yêu cầu. Đây là lựa chọn bảo thủ để không nhận nhầm kết quả của writer khác.

## 8. Script lab cập nhật từ snapshot mới và ghi receipt cùng commit

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${REQUEST_ID:?required}"
: "${IMAGE_REPOSITORY:?required}"
: "${EXPECTED_DIGEST:?required}"
: "${EXPECTED_REQUEST_ID:?required}"
: "${DESIRED_DIGEST:?required}"
: "${SOURCE_REVISION:?required}"

readonly TARGET_BRANCH=ci-race-lab
readonly SCOPE=orders-dev
readonly CONFIG_PATH=environments/dev/orders.values.json
readonly RECEIPT_DIR=.ci/receipts/orders-dev
readonly MAX_ATTEMPTS=4

[[ "$REQUEST_ID" =~ ^[a-z0-9][a-z0-9-]{0,79}$ ]]
[[ "$EXPECTED_REQUEST_ID" =~ ^[a-z0-9][a-z0-9-]{0,79}$ ]]
[[ "$EXPECTED_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]
[[ "$DESIRED_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]
[[ "$SOURCE_REVISION" =~ ^([0-9a-f]{40}|[0-9a-f]{64})$ ]]
[[ "$EXPECTED_DIGEST" != "$DESIRED_DIGEST" ]]

for tool in git jq helm cmp; do
  command -v "$tool" >/dev/null
done
[[ "$(git rev-parse --show-prefix)" == "" ]]
[[ -z "$(git status --porcelain)" ]]
git check-ref-format "refs/heads/$TARGET_BRANCH"

receipt="$RECEIPT_DIR/$REQUEST_ID.json"
attempt=0
failed_base=""

receipt_matches() {
  jq -e \
    --arg id "$REQUEST_ID" \
    --arg scope "$SCOPE" \
    --arg repo "$IMAGE_REPOSITORY" \
    --arg expected "$EXPECTED_DIGEST" \
    --arg expectedId "$EXPECTED_REQUEST_ID" \
    --arg desired "$DESIRED_DIGEST" \
    --arg source "$SOURCE_REVISION" \
    '.schemaVersion == 1 and .requestId == $id and
     .scope == $scope and .imageRepository == $repo and
     .expectedDigest == $expected and
     .expectedReleaseRequestId == $expectedId and
     .desiredDigest == $desired and .sourceRevision == $source' \
    "$receipt" >/dev/null
}

while :; do
  if ! git fetch --no-tags origin \
    "refs/heads/$TARGET_BRANCH:refs/remotes/origin/$TARGET_BRANCH"; then
    echo 'OUTCOME=UNKNOWN reason=cannot-read-remote' >&2
    exit 75
  fi
  base=$(git rev-parse --verify "refs/remotes/origin/$TARGET_BRANCH")
  git switch --detach "$base"

  if [[ -f "$receipt" ]]; then
    if receipt_matches; then
      echo "OUTCOME=ALREADY_APPLIED request=$REQUEST_ID observed_tip=$base"
      exit 0
    fi
    echo 'OUTCOME=IDEMPOTENCY_CONFLICT' >&2
    exit 42
  fi

  if [[ -n "$failed_base" && "$base" == "$failed_base" ]]; then
    echo 'OUTCOME=NOT_CONFIRMED reason=push-error-no-observed-advance' >&2
    exit 75
  fi
  if (( attempt >= MAX_ATTEMPTS )); then
    echo 'OUTCOME=RETRY_EXHAUSTED' >&2
    exit 75
  fi

  jq -e '(.image.repository | type == "string") and
         (.image.digest | type == "string") and
         (.trace.releaseRequestId | type == "string") and
         (.trace.sourceRevision | type == "string")' \
    "$CONFIG_PATH" >/dev/null
  current_repo=$(jq -er '.image.repository' "$CONFIG_PATH")
  current_digest=$(jq -er '.image.digest' "$CONFIG_PATH")
  current_request=$(jq -er '.trace.releaseRequestId' "$CONFIG_PATH")

  if [[ "$current_repo" != "$IMAGE_REPOSITORY" ||
        "$current_digest" != "$EXPECTED_DIGEST" ||
        "$current_request" != "$EXPECTED_REQUEST_ID" ]]; then
    echo "OUTCOME=SEMANTIC_CONFLICT observed_request=$current_request" >&2
    exit 43
  fi

  attempt=$((attempt + 1))
  values_tmp=$(mktemp)
  jq --arg digest "$DESIRED_DIGEST" \
     --arg source "$SOURCE_REVISION" \
     --arg id "$REQUEST_ID" \
     '.image.digest = $digest |
      .trace.sourceRevision = $source |
      .trace.releaseRequestId = $id' \
     "$CONFIG_PATH" > "$values_tmp"
  mv "$values_tmp" "$CONFIG_PATH"

  mkdir -p "$RECEIPT_DIR"
  receipt_tmp=$(mktemp)
  jq -n \
    --arg id "$REQUEST_ID" \
    --arg scope "$SCOPE" \
    --arg repo "$IMAGE_REPOSITORY" \
    --arg expected "$EXPECTED_DIGEST" \
    --arg expectedId "$EXPECTED_REQUEST_ID" \
    --arg desired "$DESIRED_DIGEST" \
    --arg source "$SOURCE_REVISION" \
    '{schemaVersion:1, requestId:$id, scope:$scope,
      imageRepository:$repo, expectedDigest:$expected,
      expectedReleaseRequestId:$expectedId,
      desiredDigest:$desired, sourceRevision:$source}' \
    > "$receipt_tmp"
  mv "$receipt_tmp" "$receipt"

  # Semantic equality outside the three permitted fields.
  cmp \
    <(git show "$base:$CONFIG_PATH" |
      jq -S 'del(.image.digest, .trace.sourceRevision, .trace.releaseRequestId)') \
    <(jq -S 'del(.image.digest, .trace.sourceRevision, .trace.releaseRequestId)' \
      "$CONFIG_PATH")

  helm template orders charts/orders --namespace orders-dev \
    -f "$CONFIG_PATH" >/dev/null
  git diff --check
  git add -- "$CONFIG_PATH" "$receipt"

  staged_count=0
  while IFS= read -r staged_path; do
    if [[ "$staged_path" != "$CONFIG_PATH" && "$staged_path" != "$receipt" ]]; then
      echo 'OUTCOME=UNEXPECTED_STAGED_PATH' >&2
      exit 44
    fi
    staged_count=$((staged_count + 1))
  done < <(git diff --cached --name-only)
  [[ "$staged_count" -eq 2 ]]

  git commit -m "chore(orders-dev): release $REQUEST_ID"
  candidate=$(git rev-parse HEAD)
  if git push origin "HEAD:refs/heads/$TARGET_BRANCH"; then
    echo "OUTCOME=COMMITTED request=$REQUEST_ID config_revision=$candidate"
    exit 0
  fi

  # Re-read remote on the next pass, including a possibly accepted receipt.
  failed_base="$base"
  sleep "$((1 + RANDOM % 3))"
done
```

Script dùng commit local chưa push làm bản thử. Khi có cạnh tranh, nó chuyển sang detached HEAD của snapshot remote mới và dựng lại bản thử; không sửa/cherry-pick mù commit cũ. `git fetch` được giới hạn vào branch đích, không ép cập nhật một ref đã bị rewrite; xem [git fetch refspec](https://git-scm.com/docs/git-fetch).

`cmp` so dữ liệu JSON đã chuẩn hóa sau khi loại đúng ba field được phép sửa. Nó bảo vệ replica, resources và các key khác đang tồn tại ở base mới. jq có thể đổi trình bày JSON, nên phép so này kiểm tra dữ liệu, không yêu cầu giữ byte-format. Với YAML cần giữ comment/format, chọn công cụ và kiểm tra phù hợp thay vì giả định jq làm được.

Render chỉ là một kiểm tra trong lab. Quy trình thật cần thêm schema/policy, kiểm chứng artifact và xác nhận diff đích; `helm template` thành công không chứng minh image an toàn hay workload chạy được.

Mã thoát 42/43/44 là quy ước riêng của script, không phải chuẩn Git hoặc Argo CD. Mã 75 biểu thị cần đối soát/khắc phục trước khi chạy lại. Khi push lỗi mà remote chưa thấy tiến lên, script không khẳng định giao dịch chắc chắn chưa xảy ra; lần xử lý sau vẫn phải đọc receipt từ remote trước.

## 9. Diễn tập hai writer và một thay đổi cấu hình hợp lệ

Tạo hai clone A và B của repo lab. Cùng đọc trạng thái ban đầu D0, request `bootstrap-0001`. Giữ input release của A là R1: D0 thành D1. Không chia sẻ thư mục `.git`, index hoặc working tree giữa hai terminal.

Trong clone B, sửa replica bằng công cụ có cấu trúc trên snapshot mới nhất rồi commit/push bình thường:

```bash
git fetch origin ci-race-lab
git switch --detach origin/ci-race-lab
values_tmp=$(mktemp)
jq '.replicaCount = 3' environments/dev/orders.values.json > "$values_tmp"
mv "$values_tmp" environments/dev/orders.values.json
git add -- environments/dev/orders.values.json
git commit -m 'scale orders dev to three replicas'
git push origin HEAD:refs/heads/ci-race-lab
```

Sau đó chạy script trong A với R1. Kỳ vọng remote cuối có replica 3, digest D1, request R1 và receipt R1. Nếu B push đúng giữa lần fetch và push của A, push đầu của A có thể bị từ chối; A phải đọc lại, giữ replica 3 rồi mới tạo bản thử mới.

Đối chiếu bằng một clone quan sát hoặc fetch lại branch:

```bash
git fetch origin ci-race-lab
git show origin/ci-race-lab:environments/dev/orders.values.json
git show origin/ci-race-lab:.ci/receipts/orders-dev/orders-dev-rel-0042.json
git log --oneline origin/ci-race-lab -5
```

Để tái hiện đúng khoảng đua một cách có kiểm soát, có thể đặt breakpoint thủ công ở trước push trong bản script lab, cho B push rồi tiếp tục A. Không đưa pause thử nghiệm vào pipeline thật. Điều cần đánh giá là remote cuối và các field được giữ, không chỉ số lần script in retry.

Tiếp theo, cho A và B gửi hai request khác ID, cùng expected D0/bootstrap nhưng muốn D1 và D2. Chỉ một chuyển release được nhận đầu tiên; request còn lại đọc thấy release ID/digest đã đổi và dừng xung đột. Nếu cả hai đều được áp dụng chỉ vì được xếp hàng nối tiếp, điều kiện expected state đã bị bỏ qua.

## 10. Kiểm tra chạy lại sau khi release đã bị thay thế

Sau khi R1 đã thành công, chạy lại đúng payload R1. Kỳ vọng `ALREADY_APPLIED`, không có commit mới cho cùng yêu cầu. Có thể ghi lại remote SHA trước/sau để xác nhận trong lúc không có writer khác.

Sau đó tạo R2 hợp lệ dựa trên D1/R1 và đổi sang D2. Chạy lại R1 thêm lần nữa: receipt R1 vẫn khớp nên script không làm D2 quay về D1. Kết quả “đã xử lý” cần hiển thị riêng với “đang là release hiện tại”.

Đổi `DESIRED_DIGEST` nhưng giữ ID R1 rồi chạy lại. Kỳ vọng `IDEMPOTENCY_CONFLICT`; không tự sửa receipt cũ. Nếu rebuild sinh artifact khác, cần giữ kết quả build cũ cho retry hoặc phát hành yêu cầu mới đã được kiểm chứng.

Thử một rollback hợp lệ về D0 bằng request R3, expected D2/R2. Sau đó gửi request cũ chưa từng xử lý có expected D0/bootstrap. Dù digest hiện lại là D0, ID hiện là R3; request cũ phải bị chặn. Đây là phép thử cho chuỗi đổi rồi quay lại cùng giá trị.

Không “dọn” receipt để làm phép thử chạy lại thành công. Nếu muốn một lab độc lập, chuẩn bị branch/repo lab mới và bootstrap mới. Trong hệ thống thật, retention hoặc cơ chế chống lặp thay thế phải giữ được thông tin các request vẫn có thể bị phát lại.

## 11. Đưa cơ chế vào quy trình PR và merge có kiểm soát

Script trực tiếp push branch lab để người học nhìn rõ cơ chế cạnh tranh. Với branch GitOps có yêu cầu review, bot nên tạo/cập nhật đề xuất theo policy, để branch protection/ruleset và cơ chế merge thực thi các điều kiện bắt buộc. GitHub hỗ trợ required reviews, status checks, merge queue và hạn chế force push; cần cấu hình đúng quyền bypass. Xem [Protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

Một luồng PR có thể tổ chức như sau:

1. Xác thực request và artifact, đọc receipt đã merge ở branch đích.
2. Tìm đề xuất hiện có bằng repo/scope/request ID và branch ổn định, thay vì tạo PR mới cho mỗi attempt.
3. Nếu proposal chưa có, tạo từ base mới; nếu đã có, kiểm tra payload và head trước khi cập nhật.
4. Chạy kiểm tra field ownership, expected release, render và policy trên kết quả sẽ merge với base hiện hành.
5. Khi merge được chấp nhận, giữ cấu hình và receipt cùng thay đổi được merge; ghi lại config revision thực sau merge.

Hai PR đều pass trên base D0 vẫn có thể xung đột về release khi merge lần lượt. Kiểm tra expected state cần được thực hiện lại theo base/kết quả merge được chấp nhận, bằng quy tắc cập nhật branch hoặc merge queue phù hợp; một status check cũ không đủ.

Squash merge có thể đổi commit SHA so với commit ở proposal. Nối request với commit cấu hình thực đã vào branch đích; không coi SHA đầu PR là config revision cuối. Receipt không cần chứa SHA của chính commit đang tạo ra nó, tránh vòng tự tham chiếu.

Nếu tìm thấy PR cùng request nhưng có chỉnh sửa thủ công ngoài payload, dừng để phân xử quyền sở hữu. Không force push branch đó chỉ vì bot từng tạo nó. Một PR bị đóng, bị thay thế hoặc bị từ chối cũng cần trạng thái rõ để retry không tự tái tạo một quyết định đã bị bác bỏ.

## 12. Dùng khóa CI đúng phạm vi và hiểu giới hạn hàng đợi

Khóa hữu ích khi nhiều job cùng ghi một branch. Có thể gom bước ghi cấu hình vào một workflow/bộ điều phối trong repo GitOps, để build các ứng dụng vẫn chạy song song còn bước thay đổi branch được kiểm soát.

Ví dụ phần cấu hình GitHub Actions cho bước ghi trong cùng repository:

```yaml
concurrency:
  group: gitops-config-ci-race-lab-writer
  cancel-in-progress: false
```

Nhóm dùng chung giới hạn writer đang chạy; mặc định GitHub chỉ giữ một pending và request mới có thể thay pending cũ. Tài liệu hiện có tùy chọn `queue: max` cho hàng chờ lớn hơn; kiểm tra bản dịch vụ đang dùng trước áp dụng. Xem [Control workflow concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency).

```yaml
concurrency:
  group: gitops-config-ci-race-lab-writer
  cancel-in-progress: false
  queue: max
```

Thứ tự chờ không thay thế thứ tự release nghiệp vụ. Nhóm GitHub nằm trong repository; các source repo khác đặt cùng chuỗi group không tạo một khóa chung xuyên repo. Cần tập trung writer hoặc dùng cơ chế điều phối chung. Xem [Workflow concurrency syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#concurrency).

Với GitLab, `resource_group` có thể tuần tự hóa job; các process mode lựa chọn cách lấy job khác nhau và mode ưu tiên job mới vẫn cần job idempotent. Xem [GitLab resource groups](https://docs.gitlab.com/ci/resource_groups/). Chọn cơ chế theo nơi thực sự có writer, không theo tên sản phẩm CI đơn thuần.

Nếu không được phép làm mất một yêu cầu pending, dùng hàng đợi bền vững và theo dõi trạng thái từng request. Hủy một runner không thu hồi commit mà nó đã push; runner sau vẫn phải đọc receipt và remote. Khóa hết hạn hoặc writer ngoài CI cũng là lý do cần giữ kiểm tra cạnh tranh tại Git.

## 13. Nối kết quả Git với Argo CD mà không lặp tác dụng phụ

Argo CD dùng cấu hình Git làm desired state; CI có thể cập nhật repo và để automated sync xử lý, thay vì mỗi lần retry đều gọi lệnh sửa cluster. Xem [Automation from CI Pipelines](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/).

Nếu nối lab với Argo CD, Application có thể tham chiếu chart cùng repo và values theo đường dẫn tương đối của chart:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: commerce-dev
  source:
    repoURL: https://git.example.com/platform/gitops-config.git
    targetRevision: ci-race-lab
    path: charts/orders
    helm:
      valueFiles:
        - ../../environments/dev/orders.values.json
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
```

Đây là cấu hình minh họa, chưa yêu cầu apply. Cần project đã cho phép đúng repo/đích/resource, repo credential, namespace và image pull quyền phù hợp trước khi triển khai workload thật. Không cho CI đổi project hoặc destination như một phần retry image.

`COMMITTED` hoặc `ALREADY_APPLIED` chưa đồng nghĩa deployed. Một bước quan sát riêng cần đối chiếu config revision, operation, health và image rollout thực. Khi Application theo branch và remote đã có R2, chạy lại R1 không được ép sync revision cũ chỉ để làm R1 hiện “thành công”.

Nếu dùng automated sync, hiểu policy retry/self-heal của bản Argo CD đã cài; đó là retry thao tác đồng bộ, khác retry ghi commit Git. Xem [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/). Không xử lý lỗi readiness bằng cách phát thêm commit image giống hệt để kích hoạt controller.

Các hook/migration hoặc tác vụ ngoài Git cần khóa chống lặp riêng và hợp đồng phục hồi phù hợp. Receipt Git chỉ giúp chống ghi lại yêu cầu cấu hình; nó không bảo đảm webhook, thông báo, database migration hoặc API bên ngoài chỉ chạy một lần.

## 14. Phân loại kết quả và quan sát trước khi retry tiếp

| Kết quả | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| `COMMITTED` | Push báo đã nhận commit cấu hình/receipt | Ghi config SHA, chuyển sang quan sát triển khai |
| `ALREADY_APPLIED` | Receipt đúng payload có trong branch đang đọc | Không ghi lại; kiểm tra release hiện tại nếu cần |
| `IDEMPOTENCY_CONFLICT` | Một ID gắn với dữ liệu khác | Điều tra nguồn phát request, không tự sửa ledger |
| `SEMANTIC_CONFLICT` | Base release không còn khớp | Đánh dấu bị thay thế hoặc xin quyết định release mới theo quy trình |
| `UNKNOWN` / `NOT_CONFIRMED` | Chưa xác nhận được kết quả từ remote | Đối soát receipt/ref và sửa kết nối/quyền trước retry |
| `RETRY_EXHAUSTED` | Cạnh tranh kéo dài vượt giới hạn | Chuyển cho điều phối/hàng đợi, giữ nguyên payload |
| Lỗi kiểm tra/render | Candidate chưa hợp lệ | Sửa nguyên nhân; không push bằng cách bỏ kiểm tra |

Log tối thiểu nên có request/scope, source SHA, image digest, attempt ID, base SHA, candidate SHA, remote tip quan sát và kết quả. Không log credential hoặc URL chứa token. Ghi attempt giúp điều tra timeout, nhưng khóa chống lặp vẫn dựa trên request.

Khi push đã có thể thành công rồi runner chết, một retry phải bắt đầu bằng đọc remote và receipt. Không dựa duy nhất vào local flag “push_done=false” hoặc trạng thái CI màu đỏ. Ngược lại, job CI màu xanh cũng không chứng minh Argo CD đã sync đúng revision.

Nếu một hệ thống ngoài Git nhận thông báo sau commit, dùng event/outbox hoặc cơ chế gửi lại có ID ổn định. Cần chấp nhận có thể gửi lại và để bên nhận xử lý lặp, hoặc có giao dịch riêng; không tuyên bố exactly-once cho toàn bộ pipeline chỉ nhờ một file receipt.

## 15. Tiêu chí hoàn tất và bài học vận hành

Một thiết kế đạt mục tiêu khi diễn tập được các trường hợp sau bằng bằng chứng ở remote:

- Retry cùng request không tạo thêm chuyển release và không đổi artifact.
- Chỉnh sửa replica/resources được giữ khi bot cập nhật image.
- Hai request cùng base nhưng khác artifact không âm thầm ghi đè nhau.
- Release cũ chạy lại sau release mới không đưa desired state quay lui.
- Payload khác cùng ID bị chặn, kể cả khi chỉ đổi digest sau một lần rebuild.
- Chuỗi đổi image rồi quay về digest cũ vẫn không làm request lỗi thời vượt điều kiện.
- Push chưa rõ kết quả dẫn tới đối soát, không force push hoặc suy đoán thành công.
- Config commit được nối riêng với trạng thái Argo CD/workload thực sau đó.

Vận hành lâu dài cần giữ quy tắc ownership, ledger chống lặp, kiểm tra tại merge và giới hạn retry khi thay CI provider hoặc cách quản lý repo. Nếu mọi writer đều có thể đổi tùy ý release ID hoặc xóa receipt, phải sửa quyền/policy thay vì kỳ vọng script tự khôi phục ý nghĩa đã mất.

Cốt lõi của cập nhật an toàn là nhận diện cùng yêu cầu qua các lần thử, đọc lại trạng thái được chấp nhận mới nhất, sửa đúng phạm vi và dừng khi điều kiện release không còn đúng. Khóa giảm va chạm; bằng chứng và điều kiện chuyển trạng thái mới quyết định một lần ghi còn hợp lệ hay không.