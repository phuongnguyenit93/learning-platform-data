# Kiểm tra manifest được render trong pull request

Một pull request GitOps có thể chỉ đổi một dòng trong `values.yaml` hoặc một patch Kustomize nhưng làm thay đổi hàng chục tài nguyên ở nhiều môi trường. Review dòng Git cho biết tác giả sửa gì; review manifest sau render cho biết cấu hình Kubernetes nào sẽ được tạo ra từ thay đổi đó.

Trong mô hình dùng Argo CD, CI nên tạo bằng chứng để quyết định có đưa cấu hình vào nhánh được triển khai hay không. Sau khi thay đổi được chấp nhận vào nguồn Git mà Application theo dõi, Argo CD mới thực hiện đối soát và đồng bộ theo chính sách của ứng dụng. Kiểm tra PR không cần đồng nghĩa với việc cấp cho job quyền triển khai. Cách phân chia này phù hợp với luồng cập nhật cấu hình trong Git mà [tài liệu CI của Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/) mô tả.

Bài học xây dựng quy trình kiểm tra hai trạng thái Git, render những đích chịu ảnh hưởng, xác thực đầu ra và cung cấp diff đủ rõ để người review đánh giá tác động. Ví dụ chính dùng Kustomize; các nguyên tắc cũng áp dụng cho Helm và các nguồn mà Argo CD hỗ trợ.

## 1. Kết quả cần có từ một lần kiểm tra PR

Một báo cáo hữu ích phải trả lời được các câu hỏi sau:

- Base và candidate là những commit nào? Candidate là đầu nhánh PR hay kết quả merge thử?
- Những Application, cluster, namespace và render root nào đã được kiểm tra?
- CI dùng renderer, phiên bản, tham số và dependency nào?
- Candidate sinh thêm, đổi hoặc loại bỏ những tài nguyên nào?
- Kiểm tra schema và policy nào đã chạy, kiểm tra nào thất bại hoặc chưa được thực hiện?
- Có thay đổi vượt phạm vi dự kiến, chẳng hạn sửa production trong PR chỉ dành cho development, hay không?

Một dòng “YAML valid” không chứa đủ thông tin này. Ngược lại, một diff rất dài nhưng không có định danh target cũng khiến người review không biết thay đổi sẽ áp dụng ở đâu.

Giả sử repository có cấu trúc:

~~~text
apps/
  catalog/
    base/
      kustomization.yaml
      settings.yaml
    overlays/
      dev/
        kustomization.yaml
      prod/
        kustomization.yaml
~~~

Nếu PR sửa `base/settings.yaml`, cả overlay dev và prod đều có thể đổi. Một pipeline chỉ tìm thư mục có tên `prod` trong danh sách file thay đổi sẽ bỏ sót tác động này.

Bằng chứng cần review là:

~~~text
base Git + cấu hình render  → desired manifests trước PR
candidate Git + cấu hình render → desired manifests sau PR
                               ↓
                schema, policy, phạm vi, diff
~~~

Đây là so sánh hai trạng thái mong muốn. Nó khác với so sánh desired state với live state trong cluster. Một PR có thể không thay đổi cấu hình đang xét nhưng cluster vẫn có drift; cũng có thể PR làm thay đổi cấu hình trong khi cluster hiện tại hoàn toàn đồng bộ với Git cũ.

## 2. Phân biệt các lớp kiểm tra

Không nên gộp mọi kết quả thành một nhãn “deploy được”.

| Lớp | Câu hỏi được trả lời | Ví dụ lỗi | Giới hạn |
|---|---|---|---|
| Cú pháp nguồn | File có đọc được theo định dạng không? | YAML sai thụt lề | Chưa áp dụng template hoặc patch |
| Render | Renderer có tạo được tập manifest không? | Patch không tìm thấy đối tượng, thiếu values | Có thể tạo ra cấu hình không phù hợp |
| Cấu trúc đầu ra | Có đối tượng và định danh hợp lệ không? | Rỗng ngoài dự kiến, trùng tài nguyên | Chưa chứng minh API server chấp nhận |
| Schema | Field và kiểu dữ liệu có khớp schema đã chọn không? | `replicas` là chuỗi | Schema có thể khác cluster thực |
| Policy | Cấu hình có tuân thủ quy ước của tổ chức không? | Namespace sai, image không được phép | Chỉ kiểm được quy tắc đã viết |
| Server dry-run | API server kiểm tra request ra sao trong môi trường xác định? | Admission từ chối, CRD chưa có | Không chạy workload |
| Sau triển khai | Controller và ứng dụng có đạt yêu cầu vận hành không? | ImagePullBackOff, lỗi kết nối DB | Xảy ra ở giai đoạn triển khai và quan sát runtime |

Ví dụ một Deployment dùng image không tồn tại vẫn có thể render và qua schema. Một Service có selector không khớp Pod cũng có thể là một đối tượng hợp lệ về cấu trúc. Những lỗi này cần kiểm tra bổ sung, không thể suy ra chỉ từ exit code của renderer.

Theo [tài liệu Helm template](https://helm.sh/docs/helm/helm_template/), render cục bộ không thực hiện đầy đủ kiểm tra phía server, chẳng hạn xác minh API có được cluster hỗ trợ. Vì vậy, `helm template` trả về thành công là bằng chứng về bước render, chưa phải bằng chứng về triển khai.

## 3. Chốt định danh base và candidate trước khi render

### 3.1. Chọn loại so sánh có chủ đích

Có hai cách thường gặp:

| Cách chọn | Ý nghĩa | Điều cần lưu ý |
|---|---|---|
| Base commit so với PR head commit | Xem nội dung mà nhánh PR đề xuất so với một mốc xác định | Có thể chưa bao gồm thay đổi mới của nhánh đích |
| Base commit so với merge candidate | Kiểm tra kết quả giả định khi tích hợp PR vào nhánh đích | Phải tạo lại khi base hoặc head thay đổi |

Đối với gate trước merge, merge candidate thường hữu ích vì phát hiện tương tác với thay đổi vừa có trên nhánh đích. Nếu hệ thống chọn PR head để kiểm tra, báo cáo phải nói rõ điều đó; không gọi nó là kiểm tra kết quả merge.

Trong GitHub Actions, với sự kiện `pull_request` của PR mở có thể merge, checkout mặc định thường lấy nhánh merge thử và `GITHUB_SHA` là SHA của merge commit đó. SHA của đầu nhánh PR nằm ở `github.event.pull_request.head.sha`. Không dùng hai giá trị này thay thế nhau trong báo cáo. Xem [mô tả sự kiện pull_request của GitHub](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request).

Một record tối thiểu có thể là:

~~~text
pull_request: 184
comparison_mode: merge-candidate
base_commit: <full-base-commit>
pull_request_head: <full-head-commit>
candidate_commit: <full-merge-candidate-commit>
checked_targets:
  - catalog-dev
  - catalog-prod
~~~

Các chuỗi trong ngoặc nhọn là chỗ phải thay bằng giá trị thực, không phải SHA hợp lệ.

### 3.2. Gắn kết quả vào đúng revision

Đừng bắt đầu job với `main` rồi đến cuối job lại đọc `main` để ghi báo cáo. Nhánh có thể đã dịch chuyển trong lúc job chạy. Resolve commit một lần, checkout vào thư mục riêng và dùng cùng snapshot cho toàn bộ các bước.

Khi head PR, base, dependency dùng chung hoặc cấu hình render thay đổi, bằng chứng cũ cần được đánh giá lại. Một approval trên diff của candidate A không tự động chứng minh candidate B có cùng tác động.

Với hàng đợi merge, kiểm tra kết quả tích hợp mà hàng đợi thực sự dự định đưa vào nhánh đích. Cấu hình sự kiện CI phải phù hợp với cơ chế hàng đợi của nền tảng; không giả định job trên PR head đã bao phủ mọi tổ hợp merge sau đó.

### 3.3. Tạo hai checkout, không đổi qua lại một thư mục

CI có thể dùng hai checkout sạch hoặc hai Git worktree đã checkout tại commit cụ thể:

~~~text
workspace/
  base/          # một snapshot Git cố định
  candidate/     # một snapshot Git cố định khác
  trusted-ci/    # chương trình kiểm tra đã được tin cậy
  artifacts/     # đầu ra của lần chạy
~~~

Đặt công cụ kiểm tra và artifact ngoài cây nguồn đang được so sánh giúp tránh vô tình dùng đầu ra cũ làm đầu vào. Không đặt artifact vào thư mục đang được Kustomize đọc qua một cấu hình thu thập file rộng.

Các job song song nên có thư mục đầu ra riêng. File `prod.yaml` do job trước để lại không được coi là output của job hiện tại.

## 4. Xác định đầy đủ các render root chịu ảnh hưởng

### 4.1. Render root là điểm vào của renderer

Với Kustomize, render root thường là một overlay có `kustomization.yaml`. Với Helm, một root cần thêm chart, release name và bộ values của một target. Một thư mục Git không phải lúc nào cũng tương ứng với một target triển khai.

Định nghĩa inventory rõ ràng, chẳng hạn:

| Target | Application dự kiến | Cluster logic | Namespace | Root |
|---|---|---|---|---|
| `catalog-dev` | `catalog-dev` | `lab-west` | `catalog-dev` | `apps/catalog/overlays/dev` |
| `catalog-prod` | `catalog-prod` | `prod-west` | `catalog-prod` | `apps/catalog/overlays/prod` |

Cluster logic là khóa trong inventory, không cần đưa credential của cluster đó vào job render.

Một root có thể triển khai tới nhiều cluster với capability khác nhau. Khi đó cần nhiều cấu hình target dù đường dẫn Git giống nhau.

### 4.2. Danh sách file đổi chỉ là đầu vào của tính toán ảnh hưởng

Quy tắc phạm vi nên xét ít nhất:

- Overlay thay đổi: kiểm tra target sử dụng overlay đó.
- Base hoặc component dùng chung thay đổi: kiểm tra mọi root phụ thuộc vào nó.
- Chart dependency hoặc values dùng chung thay đổi: kiểm tra mọi bộ render liên quan.
- Application, ApplicationSet, inventory hoặc cấu hình toolchain thay đổi: xét lại cách chọn target và cách render.
- Policy, schema snapshot hoặc chương trình kiểm tra thay đổi: không được âm thầm bỏ gate bằng chính thay đổi đó.

Với repository nhỏ, render toàn bộ inventory thường dễ kiểm soát hơn một bộ lọc thông minh nhưng bỏ sót dependency. Khi repository lớn, có thể dùng đồ thị phụ thuộc; một dependency chưa phân loại nên dẫn tới phạm vi rộng hơn hoặc lỗi cần xử lý, không tự chuyển thành “không ảnh hưởng”.

Inventory cũng cần được review. Nếu PR xóa target `catalog-prod` khỏi inventory rồi pipeline chỉ đọc inventory của candidate, việc mất kiểm tra production có thể bị che giấu. Một cách thiết kế là xét hợp của target ở base và candidate, đồng thời báo riêng target thêm hoặc bị loại bỏ.

### 4.3. ApplicationSet cần thêm một tầng kiểm tra

Render ra một ApplicationSet CR chỉ chứng minh manifest của ApplicationSet đã được tạo. Nó chưa chứng minh danh sách Application mà generator sẽ sinh, càng chưa chứng minh workload của từng Application.

Nếu generator phụ thuộc Git, danh sách cluster đăng ký hoặc API của nhà cung cấp, báo cáo phải phân biệt đầu vào nào đã có snapshot và đầu vào nào chưa được mô phỏng. Không đánh dấu “toàn bộ ứng dụng hợp lệ” khi job mới chỉ kiểm tra schema của ApplicationSet.

Một thay đổi template có thể ảnh hưởng nhiều Application. Review cần đánh giá cả thay đổi số lượng/đích Application và manifest của các workload đại diện hoặc toàn bộ tập target phù hợp với quy mô hệ thống.

## 5. Làm cho môi trường render gần với Argo CD

Cùng một commit không bảo đảm cùng một output nếu renderer hoặc dependency khác nhau.

### 5.1. Kustomize

Đối chiếu phiên bản Kustomize và các tùy chọn build mà Argo CD thực sự dùng. Argo CD có cấu hình build options và có thể đăng ký nhiều phiên bản Kustomize; Application còn có thể chọn phiên bản cụ thể. Các khả năng này được mô tả trong [tài liệu Kustomize của Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Ngoài source trong Git, chú ý các biến đổi do `spec.source.kustomize` của Application cung cấp, chẳng hạn image override, namespace, prefix, suffix hoặc patch. Chạy `kustomize build` trực tiếp trên overlay nhưng bỏ qua các override đang tồn tại sẽ tạo một phép kiểm tra khác với phép render của Argo CD.

Không mặc định thêm `--enable-alpha-plugins`, plugin thực thi hoặc nới load restriction chỉ để PR qua được. Nếu tổ chức cần những khả năng đó, chúng trở thành một phần của hợp đồng render và cần một môi trường thực thi được kiểm soát.

### 5.2. Helm

Ghi rõ:

- Chart và phiên bản hoặc gói chart đã resolve.
- Phiên bản Helm.
- Release name và namespace.
- Thứ tự values files, values inline, `valuesObject` và parameters.
- Các capability như Kubernetes version và API versions.
- Cách xử lý CRD, test manifest và các tùy chọn bổ sung đang dùng.

Trong Argo CD, thứ tự ưu tiên values từ thấp lên cao là values mặc định của chart, `valueFiles`, `values`, `valuesObject`, rồi `parameters`. Khi có nhiều values files, file đứng sau có thể ghi đè file trước. Vì vậy chỉ kiểm tra một file production mà quên parameters ở Application có thể đưa ra kết luận sai. Xem [Helm values trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Ví dụ lệnh render cho một cấu hình đã được xác định:

~~~bash
helm template catalog ./charts/catalog \
  --namespace catalog-prod \
  --kube-version 1.34.0 \
  --api-versions monitoring.coreos.com/v1 \
  --values ./values/common.yaml \
  --values ./values/prod.yaml \
  > catalog-prod.yaml
~~~

`1.34.0` ở đây là giá trị minh họa cho một target giả định, không phải chỉ dẫn dùng phiên bản đó cho mọi cluster. API version cần đưa vào danh sách phải phù hợp với môi trường đích và cách chart dùng `Capabilities`.

Lệnh này cũng chưa mô phỏng mọi cấu hình Argo CD. Nếu Application có thêm values hoặc tham số, phải đưa chúng vào hợp đồng render tương ứng. Với nhiều source, phải resolve đúng các revision của chart và repository values trong cùng một lần kiểm tra.

### 5.3. Dependency và tính ổn định

Pinning cần bao phủ cả đầu vào gián tiếp: remote Kustomize base, chart dependency, plugin, công cụ và dữ liệu được tải khi render. Pin source gốc vào commit nhưng để remote base theo một nhánh có thể thay đổi vẫn cho phép output đổi mà PR không đổi.

Không thực hiện “update lên dependency mới nhất” trong bước kiểm tra vốn được hiểu là tái tạo cấu hình của một commit. Nếu phải tải dependency, kiểm tra đúng version/nguồn và tính toàn vẹn theo cơ chế đã chọn; phân biệt thao tác khôi phục dependency với thao tác chủ động nâng cấp dependency.

Có thể render cùng candidate hai lần trong môi trường sạch rồi so sánh để phát hiện tính không ổn định. Đây là bằng chứng cho các đầu vào và điều kiện vừa kiểm tra, không phải chứng minh toán học rằng renderer luôn tất định.

Các hàm sinh ngẫu nhiên trong Helm là một nguồn output biến động. [Tài liệu Argo CD về random data](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#random-data) giải thích rằng giá trị sinh lại khi render có thể tạo chênh lệch lặp lại. Với CI, cần nhận diện và xử lý nguồn biến động thay vì che diff của toàn bộ Secret hay toàn bộ tài nguyên.

## 6. Ví dụ thực hành: một base ảnh hưởng dev và prod

Ví dụ dưới đây chỉ dùng ConfigMap không chứa bí mật. Nó giúp kiểm tra phạm vi và output mà không cần credential Kubernetes.

Chuẩn bị Git, Bash và một phiên bản Kustomize đã được chọn phù hợp với môi trường học. Khi đưa vào CI thật, cài công cụ từ một nguồn được kiểm soát và cố định phiên bản; không tải bản “latest” mỗi lần chạy.

Trong một repository thực hành mới, tạo các file sau.

### 6.1. Base

`apps/catalog/base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - settings.yaml
~~~

`apps/catalog/base/settings.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
data:
  LOG_LEVEL: info
  CACHE_TTL: "30"
~~~

### 6.2. Hai overlay

`apps/catalog/overlays/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: catalog-dev
resources:
  - ../../base
~~~

`apps/catalog/overlays/prod/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: catalog-prod
resources:
  - ../../base
~~~

Kustomize kết hợp tài nguyên và các biến đổi của kustomization tại điểm vào. Có thể xem thêm cách khai báo base, patch và namespace trong [hướng dẫn Kustomize của Kubernetes](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

Render kiểm tra bằng tay trước khi tạo PR:

~~~bash
kustomize build apps/catalog/overlays/dev
kustomize build apps/catalog/overlays/prod
~~~

Mỗi lần render phải tạo một ConfigMap tên `catalog-settings`, lần lượt trong namespace `catalog-dev` và `catalog-prod`. Đây là kỳ vọng cụ thể của bài thực hành; không dùng “có vài dòng YAML” làm điều kiện đạt.

Commit bộ file ban đầu để có base. Tạo nhánh PR và đổi `LOG_LEVEL: info` thành `LOG_LEVEL: debug` trong `base/settings.yaml`. Candidate phải làm đổi cả hai đầu ra, dù danh sách file sửa không chứa tên overlay nào.

Chuẩn bị hai checkout đã được cố định tại base và candidate. Các lệnh ở phần kế tiếp nhận đường dẫn hai checkout này; không tự checkout hay push nhánh, không gọi Argo CD sync.

## 7. Script render hai snapshot và giữ nguyên lỗi

Script dưới đây là bộ thu thập output cho hai target cố định của bài thực hành. Nó phải được lấy từ một nguồn CI đã được tin cậy. Không chạy một bản script do PR không tin cậy tự thay đổi rồi coi kết quả của nó là gate độc lập.

Lưu script trong hệ thống CI hoặc thư mục công cụ phù hợp với repository của bạn:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 3 ]; then
  echo "Usage: render-pair.sh BASE_DIR CANDIDATE_DIR OUTPUT_PARENT" >&2
  exit 2
fi

BASE_DIR=$(cd -- "$1" && pwd -P)
CANDIDATE_DIR=$(cd -- "$2" && pwd -P)
OUTPUT_PARENT=$(cd -- "$3" && pwd -P)

if [ "$BASE_DIR" = "$CANDIDATE_DIR" ]; then
  echo "Base and candidate must use different directories" >&2
  exit 2
fi

command -v git >/dev/null
command -v kustomize >/dev/null
command -v diff >/dev/null

OUTPUT_DIR=$(mktemp -d "$OUTPUT_PARENT/render.XXXXXX")
mkdir -p "$OUTPUT_DIR/base" "$OUTPUT_DIR/candidate" "$OUTPUT_DIR/diff"

git -C "$BASE_DIR" rev-parse --verify HEAD > "$OUTPUT_DIR/base.commit"
git -C "$CANDIDATE_DIR" rev-parse --verify HEAD > "$OUTPUT_DIR/candidate.commit"
kustomize version > "$OUTPUT_DIR/kustomize.version"

for target in dev prod; do
  root="apps/catalog/overlays/$target"

  for side in base candidate; do
    if [ "$side" = "base" ]; then
      source_dir="$BASE_DIR"
    else
      source_dir="$CANDIDATE_DIR"
    fi

    if [ ! -f "$source_dir/$root/kustomization.yaml" ]; then
      echo "Missing expected render root: $side/$target" >&2
      exit 1
    fi

    output="$OUTPUT_DIR/$side/$target.yaml"
    error_file="$OUTPUT_DIR/$side/$target.stderr"
    partial="$output.partial"

    if ! kustomize build "$source_dir/$root" \
      > "$partial" 2> "$error_file"; then
      echo "Render failed: $side/$target; inspect protected diagnostics" >&2
      exit 1
    fi

    if [ ! -s "$partial" ]; then
      echo "Unexpected empty render output: $side/$target" >&2
      exit 1
    fi

    mv -- "$partial" "$output"
  done

  if diff -u \
    "$OUTPUT_DIR/base/$target.yaml" \
    "$OUTPUT_DIR/candidate/$target.yaml" \
    > "$OUTPUT_DIR/diff/$target.diff"; then
    echo "$target: no text difference"
  else
    diff_status=$?
    if [ "$diff_status" -ne 1 ]; then
      echo "Diff failed for $target" >&2
      exit "$diff_status"
    fi
    echo "$target: text difference recorded"
  fi
done

echo "Collected render output: $OUTPUT_DIR"
~~~

Cách gọi:

~~~bash
bash /trusted-ci/render-pair.sh \
  /workspace/base \
  /workspace/candidate \
  /workspace/artifacts
~~~

Thay các đường dẫn bằng thư mục thực tế trong runner. `OUTPUT_PARENT` phải tồn tại; script tạo một thư mục con mới để tránh ghi đè output của lần chạy khác.

Một vài điểm đáng chú ý:

1. Renderer ghi vào file tạm. Chỉ sau khi lệnh thành công và file không rỗng mới chuyển thành manifest chính thức.
2. Lỗi render làm job dừng. Không dùng `|| true` để biến lỗi thành bộ manifest trống.
3. Script phân biệt “có khác biệt” của `diff` với lỗi chạy `diff`. Khác biệt là dữ liệu cần review, không mặc nhiên là lỗi.
4. Stderr và raw diff được giữ để chẩn đoán, nhưng không tự động in toàn bộ vào log công khai.
5. Hai target đều được kiểm tra, nên thay đổi base dùng chung không bị bỏ sót.

Script chưa phải một pipeline xác nhận manifest hoàn chỉnh. Điều kiện `-s` chỉ phát hiện file không có byte; bước phân tích YAML tiếp theo vẫn phải xác nhận số đối tượng thực, định danh và nội dung. Với renderer khác, output chỉ chứa comment hoặc tài liệu null cũng phải được coi là rỗng về mặt tài nguyên.

Script cũng cố ý từ chối việc mất một root cố định. Nếu PR thực sự ngừng triển khai một target, hãy dùng quy trình review thay đổi inventory và vòng đời tài nguyên; không sửa script để bỏ qua mọi root thiếu.

## 8. Kiểm tra cấu trúc và schema sau render

### 8.1. Phân tích toàn bộ stream YAML

Manifest Kubernetes thường là stream nhiều tài liệu, phân cách bằng `---`. Công cụ phân tích phải đọc hết stream, không chỉ đối tượng đầu tiên.

Một bước kiểm tra cấu trúc cần:

- Bỏ qua tài liệu null có chủ đích nhưng không bỏ qua lỗi parse.
- Xác nhận mỗi đối tượng có `apiVersion`, `kind` và định danh phù hợp.
- Đếm đối tượng thực và áp dụng kỳ vọng của target.
- Xử lý hoặc cấm cấu trúc `List` theo hợp đồng của pipeline.
- Phát hiện tài nguyên trùng khóa trong cùng target.
- Báo rõ đối tượng dùng `generateName` thay vì tên cố định nếu loại tài nguyên đó được cho phép.

Với bài thực hành, mỗi target phải có đúng một đối tượng `v1/ConfigMap` tên `catalog-settings` và đúng namespace. Số lượng này là assertion theo thiết kế của lab. Với ứng dụng thực, chọn assertion dựa trên inventory và loại workload, không ấn định “mọi ứng dụng phải có đúng một tài nguyên”.

Kết quả render rỗng là một thay đổi có ý nghĩa vận hành. Nó có thể là lỗi template, input generator không như dự kiến hoặc hành động chủ động loại bỏ tài nguyên. Pipeline cần một quy tắc rõ ràng cho trường hợp này; không coi rỗng là mặc định an toàn.

### 8.2. Ví dụ với kubeconform

Một lựa chọn cho bước schema là kubeconform. Theo [tài liệu của dự án](https://github.com/yannh/kubeconform), có thể chọn Kubernetes version, bật chế độ strict và chỉ định vị trí schema. Schema của custom resource cần được cung cấp phù hợp; schema mặc định không tự bao phủ mọi CR.

Ví dụ:

~~~bash
kubeconform \
  -strict \
  -summary \
  -kubernetes-version 1.34.0 \
  /workspace/artifacts/render.RUN_ID/candidate/dev.yaml \
  /workspace/artifacts/render.RUN_ID/candidate/prod.yaml
~~~

Thay `render.RUN_ID` bằng thư mục mà script thực sự tạo. Chọn version tương ứng với target, không giữ nguyên số minh họa khi môi trường khác.

Lệnh trên dùng cơ chế schema mặc định của công cụ. Với gate cần tái tạo ổn định, nên chuẩn bị một snapshot schema đã được xác định và cấu hình `-schema-location` trỏ vào snapshot đó. Schema lấy qua mạng cũng là dependency của lần chạy.

Không bật `-ignore-missing-schemas` cho toàn bộ repository rồi báo “mọi tài nguyên đã được validate”. Nếu cần ngoại lệ cho một loại CR chưa có schema, ghi rõ loại nào chưa được kiểm tra, lý do và cách bù đắp. Thiếu schema khác với tài nguyên hợp lệ.

Schema cũng không thay thế việc xác định API có đang được phục vụ trong cluster đích. Một CR có thể đúng schema nhưng cluster chưa cài CRD tương ứng. Một trường có thể đúng kiểu nhưng vi phạm quy tắc nghiệp vụ mà schema không thể hiện.

### 8.3. Base hỏng thì xử lý riêng

Nếu base cũng render lỗi, vẫn cần biết candidate có hợp lệ hay không. Có thể tách job “candidate validation” khỏi job “base/candidate diff”, để báo hai trạng thái khác nhau.

Không âm thầm bỏ lỗi base rồi so sánh candidate với một file trống: điều đó làm mọi tài nguyên trông như mới được thêm. Cũng không dùng lỗi tồn tại trước đó làm lý do cho phép candidate tiếp tục tạo manifest sai.

Một báo cáo rõ ràng có thể ghi:

~~~text
candidate_render: PASS
candidate_schema: PASS
base_render: FAIL
desired_diff: UNAVAILABLE
merge_gate: NEEDS_RESOLUTION
~~~

Chính sách ngoại lệ cho base hỏng phải do nhóm quy định và review; nó không phải một tùy chọn bỏ qua lỗi chung cho mọi PR.

## 9. Kiểm tra policy trên output thực tế

Schema kiểm tra hình dạng; policy kiểm tra điều tổ chức muốn cho phép. Một policy trên source Helm có thể không nhìn thấy trường đã được template tạo ra. Vì vậy các quy tắc về tài nguyên Kubernetes thường nên chạy trên manifest sau render.

Ví dụ dùng Conftest với cú pháp Rego hiện hành. [Tài liệu Conftest](https://www.conftest.dev/) mô tả cách đặt policy và chạy các luật `deny` trên dữ liệu cấu hình.

Tạo `policy/catalog.rego` trong bộ policy được kiểm soát:

~~~rego
package main

deny contains msg if {
    input.kind == "ConfigMap"
    input.metadata.name == "catalog-settings"
    object.get(input.metadata, "namespace", "") == ""
    msg := "catalog-settings must declare its target namespace"
}

deny contains msg if {
    input.kind == "ConfigMap"
    input.metadata.name == "catalog-settings"
    input.metadata.namespace == "catalog-prod"
    object.get(input.data, "LOG_LEVEL", "") == "debug"
    msg := "catalog-prod must not use LOG_LEVEL=debug"
}
~~~

Chạy riêng trên từng output:

~~~bash
conftest test \
  /workspace/artifacts/render.RUN_ID/candidate/dev.yaml \
  --policy /trusted-policy

conftest test \
  /workspace/artifacts/render.RUN_ID/candidate/prod.yaml \
  --policy /trusted-policy
~~~

Trong bài thực hành, thay đổi base sang `debug` phải làm prod thất bại ở policy, dù cả dev và prod đều render được và ConfigMap vẫn đúng schema.

Hai luật này chỉ phục vụ mục tiêu lab. Chúng không phải bộ bảo vệ đầy đủ: chưa kiểm tra mọi kind, chưa phát hiện mọi namespace sai và chưa xử lý định danh trùng. Báo cáo “policy PASS” phải đi cùng bộ policy và phiên bản đã dùng.

Một bộ policy thực tế có thể kiểm tra:

| Nhóm | Ví dụ |
|---|---|
| Phạm vi | Namespace và cluster phải thuộc target được khai báo |
| Workload | Cấm quyền đặc biệt ngoài ngoại lệ đã duyệt |
| Chuỗi cung ứng | Image thuộc registry được phép, dùng định danh artifact theo quy ước |
| Mạng | Kiểu Service hoặc Ingress cần được phép ở môi trường đó |
| Quyền | Phát hiện ClusterRole, ClusterRoleBinding hoặc quyền quá rộng |
| GitOps | Cảnh báo thay đổi project, destination, sync policy và finalizer |
| Vòng đời | Báo tài nguyên bị loại bỏ, rename hoặc thay đổi trường có thể gây tạo lại |

Bộ policy mà gate dùng cũng là một thành phần tin cậy. PR sửa `policy/` không nên tự làm yếu ngay chính gate kiểm tra PR đó mà không có một cơ chế review bảo vệ phần policy. Có thể kiểm tra ứng dụng bằng policy đã được duyệt và kiểm tra thay đổi policy bằng một luồng riêng có các ví dụ cho phép/từ chối.

## 10. So sánh theo tài nguyên để review đúng tác động

### 10.1. Text diff là bước khởi đầu

Trong lab, diff văn bản đủ cho thấy `LOG_LEVEL` đổi ở cả hai namespace. Trong repository lớn, thứ tự field hoặc thứ tự tài liệu thay đổi có thể tạo nhiều nhiễu.

Bổ sung một biểu diễn đã phân tích:

~~~text
target → resource identity → resource body
~~~

Khóa định danh nên bao gồm:

~~~text
cluster logic / API group / kind / namespace / name
~~~

`apiVersion` vẫn phải được giữ và kiểm tra; thay đổi version API không nên bị che khi nhận diện cùng một tài nguyên logic. Việc ánh xạ các version của một API hoặc xử lý tài nguyên đặc biệt cần quy tắc rõ ràng của công cụ so sánh.

Với tài nguyên cluster scoped, namespace không được xử lý như tài nguyên namespaced. Với tài nguyên namespaced chưa ghi namespace, cần áp dụng đúng quy tắc target và renderer. Không gán namespace mặc định cho mọi kind một cách mù quáng.

Tên file không phải khóa tài nguyên. Đổi từ `deployment.yaml` sang `workload.yaml` có thể không đổi tài nguyên nào; đổi `metadata.name` trong cùng file có thể là một tài nguyên biến mất và một tài nguyên mới xuất hiện.

### 10.2. Phân loại thay đổi

Báo cáo nên có các nhóm:

- Added: định danh chỉ có ở candidate.
- Modified: cùng định danh nhưng nội dung thay đổi.
- Removed: định danh chỉ có ở base.
- Unchanged: giữ nguyên theo quy tắc so sánh.
- Special handling: hook dùng `generateName`, dữ liệu nhạy cảm hoặc trường hợp không thể ghép cặp chắc chắn.

“Removed” trong desired diff chưa khẳng định tài nguyên đã bị xóa khỏi cluster. Điều đó còn phụ thuộc lịch sử quản lý, prune, chính sách đồng bộ và trạng thái thực tế. Tuy vậy, đây là dấu hiệu cần review tác động xóa.

Giữ nguyên ý nghĩa của các mảng khi chuẩn hóa. Không sắp xếp mọi mảng theo bảng chữ cái: một số danh sách có thứ tự ảnh hưởng tới ngữ nghĩa. Chỉ bỏ các khác biệt đã được xác định là nhiễu và ghi lại quy tắc bỏ qua.

Không loại bỏ mọi annotation, mọi label hoặc mọi phần `spec` để diff ngắn hơn. Những trường đó có thể thay đổi tracking, policy, routing hoặc hành vi workload.

### 10.3. Phát hiện xung đột giữa nhiều target

Trong cùng một cluster, hai Application có thể render cùng định danh tài nguyên. Mỗi output riêng lẻ hợp lệ nhưng hợp lại vẫn có xung đột quyền sở hữu hoặc cấu hình.

Khi inventory cho phép, bổ sung kiểm tra định danh giữa các Application có cùng đích. Tránh báo xung đột giả giữa hai cluster khác nhau chỉ vì chúng có cùng tên namespace và resource.

Một báo cáo “không trùng” chỉ có giá trị trong tập inventory đã xét. Nó không chứng minh không có một Application ngoài inventory hoặc một công cụ khác cũng đang quản lý tài nguyên đó.

## 11. Bảo vệ dữ liệu và quyền của job PR

PR là đầu vào cần được xử lý theo mức tin cậy thực tế. Một lệnh render có thể đọc file, tải dependency hoặc sử dụng plugin. Không vì job có tên “validation” mà cấp cho nó credential triển khai production.

Thiết kế đề xuất cho job render của PR:

- Chạy trên runner tạm thời với quyền tối thiểu.
- Chỉ cung cấp quyền đọc repository cần thiết; tránh token có quyền ghi.
- Không đưa kubeconfig production hoặc token Argo CD có quyền sync vào job render thông thường.
- Dùng renderer và wrapper đã được duyệt, cố định phiên bản.
- Kiểm soát dependency từ mạng và khả năng thực thi plugin.
- Tránh để cache từ PR không tin cậy trở thành dữ liệu thực thi cho job đặc quyền sau này.

Với GitHub Actions, cần thận trọng khi dùng `pull_request_target` hoặc `workflow_run` cùng nội dung không tin cậy. GitHub cảnh báo về checkout code không tin cậy trong các ngữ cảnh đặc quyền và khuyến nghị token có quyền tối thiểu. Tham khảo [hướng dẫn sử dụng Actions an toàn](https://docs.github.com/en/actions/reference/security/secure-use).

Các biện pháp trên là đề xuất kiến trúc cho pipeline của bài học; quyền cụ thể phải khớp với runner, nền tảng Git và nguồn dependency mà tổ chức dùng. Ví dụ này không yêu cầu tạo token hay gửi comment vào PR.

### 11.1. Manifest có thể chứa bí mật

Một Secret Kubernetes thường chứa dữ liệu base64; base64 không làm dữ liệu trở thành an toàn để công khai. Helm còn có thể tạo password hoặc đặt dữ liệu nhạy cảm trong annotation, ConfigMap hay field của custom resource.

Vì vậy:

- Không tự động in toàn bộ manifest và raw diff vào log hoặc comment PR.
- Không coi artifact CI là an toàn chỉ vì nó không xuất hiện trong log.
- Hạn chế người đọc, thời gian giữ và phạm vi tải xuống của artifact chẩn đoán.
- Trình bày diff nhạy cảm bằng định danh tài nguyên và thông tin trường thay đổi đã được kiểm soát.
- Không dùng một cơ chế che chuỗi đơn giản như bảo đảm duy nhất cho mọi dạng dữ liệu nhạy cảm.

Với Secret, một báo cáo thường chỉ cần cho biết key nào được thêm, bỏ hoặc đổi mà không lộ giá trị. Nếu cần lưu hash để đối chiếu, đánh giá cả nguy cơ đoán giá trị có entropy thấp; hash không tự động giải quyết bài toán bảo mật.

Trong lab ConfigMap, `LOG_LEVEL` và `CACHE_TTL` là dữ liệu không nhạy cảm nên có thể xem diff trực tiếp. Điều kiện đó không được suy rộng sang manifest production.

## 12. Khi nào bổ sung server-side dry-run

Một giai đoạn riêng có thể dùng cluster kiểm tra để xác thực gần với API server hơn:

~~~bash
kubectl --context validation-cluster \
  --namespace catalog-prod \
  apply --dry-run=server \
  --validate=strict \
  --filename candidate-prod.yaml \
  --output=name
~~~

Đây là lệnh minh họa cho môi trường kiểm tra đã được chuẩn bị và cho phép. Nó không thuộc job render không có credential ở các phần trước. Không thay `validation-cluster` bằng context production chỉ để làm PR check “giống thật” hơn.

[Tài liệu kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/) phân biệt dry-run phía client và server: chế độ server gửi request tới server nhưng không lưu tài nguyên. Request dry-run vẫn cần được cấp quyền tương ứng; nó không phải quyền “chỉ đọc”. [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/#dry-run) mô tả việc chạy admission, defaulting, validation và các yêu cầu về side effects của webhook.

Cần hiểu giới hạn:

- Cluster kiểm tra phải có các CRD, admission và cấu hình liên quan thích hợp.
- CRD và CR cùng có trong stream không có nghĩa dry-run sẽ cài CRD để request CR tiếp theo nhận ra nó.
- Namespace cần thiết phải có sẵn nếu request dựa vào namespace đó; dry-run tạo Namespace không làm Namespace tồn tại cho request tiếp theo.
- Dry-run không kéo image, lên lịch Pod, mount volume hay kiểm tra ứng dụng kết nối cơ sở dữ liệu.
- Kết quả có thể phụ thuộc các đối tượng đang có trong cluster kiểm tra.
- Lệnh apply minh họa không tái tạo toàn bộ sync strategy, hook và thứ tự thao tác của Argo CD.

Nếu dry-run bị từ chối do thiếu quyền hoặc webhook không hỗ trợ đúng, báo đúng loại lỗi. Không đổi sang context đặc quyền hoặc tắt kiểm tra để tạo kết quả xanh mà không review nguyên nhân.

## 13. Liên hệ với Argo CD và giới hạn của kiểm tra cục bộ

Mục tiêu là kiểm tra cấu hình mà Argo CD sẽ tạo, nên cần giữ hợp đồng giữa hai bên:

| Thành phần | Điều cần đối chiếu |
|---|---|
| Application source | Repo, revision, path hoặc chart |
| Renderer | Phiên bản và tùy chọn |
| Tham số | Values, patches, images, namespace, release name |
| Capability | Kubernetes version và API versions mà render dựa vào |
| Dependency | Các source khác, chart dependency, remote base |
| Destination | Cluster logic và namespace dự kiến |
| Nguồn quyền kiểm soát | Application được khai báo trực tiếp, App of Apps hay ApplicationSet |

Nếu PR chỉ render ứng dụng ở `overlays/prod` nhưng Application thực tế trỏ vào `overlays/prod-west`, check xanh không có giá trị cho đích đang triển khai.

Với Config Management Plugin, việc gọi Kustomize hay Helm trực tiếp có thể bỏ qua bước generate của plugin. Cần một phương thức kiểm tra tương ứng với plugin và mức tin cậy của code được chạy. Nếu chưa mô phỏng được, ghi rõ giới hạn thay vì gắn nhãn tương đương Argo CD.

Một job có quyền đọc Argo CD trong môi trường tin cậy có thể lấy thông tin bổ sung để đối chiếu cấu hình Application hoặc desired state. Tuy nhiên đó là một nguồn bằng chứng khác với phép so sánh hai snapshot Git; output của một Application đang theo dõi nhánh hiện tại không tự động là output của candidate PR.

PR check cũng không chứng minh rằng:

- Git đã được Argo CD fetch thành công.
- Application đã sync hoặc Healthy.
- Prune đã hoàn tất.
- Pod đang chạy đúng image mong muốn.
- Runtime đáp ứng SLO.

Những kết luận đó cần dữ liệu vận hành sau merge và sau triển khai. Không đặt tên check “deployment successful” cho một job mới hoàn thành offline render.

## 14. Báo cáo đủ để review và quyết định

Ví dụ báo cáo cho PR đổi `LOG_LEVEL` trong base:

~~~text
Comparison:
  mode: merge-candidate
  base: <full-base-commit>
  candidate: <full-candidate-commit>

Renderer:
  kustomize: <pinned-version>
  inventory: <trusted-inventory-revision>
  policy: <trusted-policy-revision>
  schemas: <schema-snapshot-id>

Target catalog-dev:
  render: PASS
  objects: 1
  schema: PASS
  policy: PASS
  modified: ConfigMap catalog-dev/catalog-settings
  public field change: data.LOG_LEVEL info -> debug

Target catalog-prod:
  render: PASS
  objects: 1
  schema: PASS
  policy: FAIL
  reason: catalog-prod must not use LOG_LEVEL=debug
  modified: ConfigMap catalog-prod/catalog-settings

Server validation:
  NOT_RUN: offline PR validation job

Overall:
  FAIL: production policy violation
~~~

Không cần đưa toàn bộ manifest vào phần mô tả để báo cáo có giá trị. Có thể lưu bản chi tiết trong artifact có quyền truy cập thích hợp và cung cấp tóm tắt theo resource identity.

Tên trạng thái nên chính xác:

- `PASS`: kiểm tra đã chạy và đạt trong phạm vi đã khai báo.
- `FAIL`: điều kiện kiểm tra không đạt.
- `ERROR`: công cụ hoặc hạ tầng kiểm tra không thực hiện được.
- `NOT_RUN`: chưa chạy; không trình bày như đạt.
- `EXCEPTION`: ngoại lệ có lý do, người chịu trách nhiệm và phạm vi cụ thể.

Đối với gate bắt buộc, lỗi hạ tầng hoặc không xác định được phạm vi không nên tự động trở thành PASS. Tách tên check ổn định cho render, schema và policy sẽ giúp người review thấy chính xác nguyên nhân bị chặn.

Nếu dùng bộ lọc đường dẫn trong cấu hình workflow, bảo đảm một thay đổi có thể ảnh hưởng triển khai không làm toàn bộ required check biến mất. Cách xử lý trạng thái skipped/pending tùy nền tảng; cần kiểm chứng cấu hình gate bằng chính các tình huống thay đổi đại diện.

## 15. Các tình huống thực hành và kết quả mong đợi

Thực hiện từng thay đổi độc lập trên một nhánh hoặc commit riêng. Sau mỗi lần, đọc báo cáo theo target, không chỉ nhìn trạng thái tổng.

| Tình huống | Thao tác | Kết quả cần quan sát |
|---|---|---|
| Base dùng chung | Đổi `LOG_LEVEL` sang `debug` trong base | Cả dev và prod đổi; policy prod thất bại |
| Chỉ dev | Giữ base `info`, thêm patch dev đổi log level | Dev đổi; prod giữ nguyên |
| Patch hỏng | Tham chiếu file patch không tồn tại | Render lỗi; không có diff giả từ file rỗng |
| Output rỗng | Làm root không còn sinh tài nguyên trong tình huống thử có kiểm soát | Bị chặn theo kỳ vọng target |
| Rename | Đổi tên ConfigMap | Báo một định danh bị loại bỏ và một định danh mới |
| Namespace sai | Đổi namespace overlay prod sang một namespace khác | Kiểm tra phạm vi target phải phát hiện |
| Root bị xóa | Bỏ overlay prod khỏi candidate | Không âm thầm bỏ target; yêu cầu review vòng đời/inventory |
| Gate bị sửa | PR sửa chương trình kiểm tra để luôn exit 0 | Không được tự vô hiệu hóa gate tin cậy |
| Base dịch chuyển | Cập nhật nhánh đích khi PR đang chờ | Bằng chứng cho candidate cũ phải được xem xét lại |

Ví dụ patch chỉ dành cho dev:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: catalog-dev
resources:
  - ../../base
patches:
  - target:
      version: v1
      kind: ConfigMap
      name: catalog-settings
    patch: |-
      - op: replace
        path: /data/LOG_LEVEL
        value: debug
~~~

Thay nội dung kustomization của overlay dev bằng ví dụ này, trong khi base giữ `LOG_LEVEL: info`. Candidate dev phải có `debug`; candidate prod vẫn `info`. Đây là một cách sửa phạm vi tác động rõ ràng hơn so với việc bỏ kiểm tra production.

Nếu kiểm tra namespace chưa được triển khai mà tình huống namespace sai vẫn xanh, ghi nhận đó là khoảng trống của bộ gate. Không tuyên bố hai luật policy lab đã bao phủ kiểm soát target hoàn chỉnh.

## 16. Chẩn đoán những kết quả dễ gây hiểu nhầm

### Render thành công nhưng không có resource

Kiểm tra root đã chọn, điều kiện template, danh sách resources và bộ values. Đếm tài liệu YAML thực sau parse. Đừng để công cụ schema với số tài nguyên kiểm tra bằng 0 trở thành bằng chứng “tất cả đều hợp lệ”.

### CI và Argo CD tạo output khác nhau

Đối chiếu commit, tool version, tham số ở Application, thứ tự values, capability, plugin và dependency. So sánh từng đầu vào đã resolve trước khi chỉnh bộ lọc diff.

Nếu thông tin render ở CI chưa mô phỏng đủ override của Application, sửa hợp đồng render. Bỏ qua trường khác biệt chỉ làm mất dấu nguyên nhân.

### Mỗi lần render có diff dù PR không đổi

Xem xét random data, thời gian, dữ liệu ngoài Git, dependency theo nhánh/tag mutable và phiên bản công cụ. Có thể render hai lần trong một môi trường sạch để thu hẹp nguồn biến động. Không dùng whitelist bỏ qua mọi thay đổi của cùng resource chỉ để báo cáo ngắn lại.

### Rất nhiều tài nguyên trông như được thêm mới

Kiểm tra base có checkout đúng không, base render có thất bại không, namespace hoặc tên có đổi không. Một file base rỗng do lỗi shell có thể tạo một diff đánh lừa người review.

### Schema báo thiếu định nghĩa custom resource

Xác định CRD và version tương ứng, chuẩn bị schema đúng nguồn rồi chạy lại. Nếu chọn ngoại lệ tạm thời, thể hiện rõ tài nguyên nào chưa được kiểm tra và ai chịu trách nhiệm. Không lẫn lỗi tải schema qua mạng với lỗi nội dung manifest.

### Candidate hợp lệ nhưng vẫn không triển khai được

Kiểm tra sự khác biệt giữa offline gate và môi trường đích: API phục vụ thực tế, admission, quota, quyền, image, network và dependency runtime. Kết quả này không nhất thiết làm bước render sai; nó cho biết cần bằng chứng ở lớp sau.

## 17. Tiêu chí hoàn thành cho một pipeline thực tế

Một quy trình có thể được xem là đạt mục tiêu bài học khi đội ngũ chứng minh được rằng:

1. Mỗi kết quả gắn với base, candidate và cấu hình render cụ thể.
2. Render root chịu ảnh hưởng được xác định đầy đủ, kể cả dependency dùng chung.
3. Lỗi renderer, output rỗng ngoài dự kiến và lỗi công cụ không bị chuyển thành thành công.
4. Output được parse đầy đủ; định danh, số lượng, trùng lặp, schema và policy được kiểm tra theo phạm vi đã công bố.
5. Diff cho thấy các tài nguyên thêm, sửa, loại bỏ và các thay đổi nhạy cảm.
6. Job PR dùng quyền phù hợp, không làm lộ dữ liệu trong log, comment hoặc artifact.
7. Người review biết phần nào đã kiểm tra offline, phần nào cần môi trường có API server và phần nào chỉ có thể xác nhận sau triển khai.
8. Thay đổi mới làm mất hiệu lực bằng chứng cũ sẽ kích hoạt việc kiểm tra lại theo cơ chế tích hợp của repository.

Kết quả mong muốn là một quyết định merge có căn cứ: người review nhìn thấy manifest mà candidate tạo ra, hiểu nó sẽ tác động tới các target nào và biết giới hạn của bằng chứng đang có. Sau merge, Argo CD và các bước quan sát vận hành tiếp tục xác nhận việc đưa desired state đó vào cluster.
