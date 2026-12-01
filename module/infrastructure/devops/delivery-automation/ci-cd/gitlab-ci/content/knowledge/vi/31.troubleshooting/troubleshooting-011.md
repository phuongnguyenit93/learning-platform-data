# Pipeline xanh nhưng sản phẩm triển khai sai phiên bản

Bài học thuộc chương **Xử lý sự cố** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Một pipeline có thể hiển thị trạng thái xanh nhưng ứng dụng trên môi trường vẫn chạy phiên bản cũ, image khác với image vừa build hoặc package không thuộc commit mong muốn. Trạng thái thành công chỉ cho biết các job bắt buộc trong pipeline đã hoàn tất theo quy tắc của GitLab. Nó không tự chứng minh rằng đúng artifact đã được chọn, đúng digest đã được triển khai, controller đã cập nhật workload hoặc người dùng đang truy cập đúng môi trường.

Để xử lý, cần truy vết toàn bộ chuỗi phiên bản:

**Commit → Pipeline → Build job → Artifact/image digest → Deploy job → Environment → Workload đang chạy → Phiên bản ứng dụng được phục vụ.**

Ở mỗi bước, hãy so sánh định danh thực tế với định danh mong đợi. Dùng commit SHA để xác định source, pipeline/job ID để xác định lần build, checksum hoặc image digest để xác định nội dung, và kiểm tra trực tiếp workload/runtime để xác nhận phiên bản đang phục vụ.

Sau bài học, bạn có thể:

- Xác định commit, pipeline và build job đã tạo artifact đang triển khai.
- Phân biệt branch/tag, version label, checksum và image digest.
- Phát hiện deploy job tải nhầm artifact hoặc lấy artifact từ pipeline khác.
- Thiết kế luồng build once, promote the same artifact qua các môi trường.
- Kiểm tra image digest, pod/container và phiên bản ứng dụng thực tế.
- Chẩn đoán lỗi do mutable tags, cache, rules, child/downstream pipeline và biến truyền giữa pipeline.
- Ngăn deployment cũ ghi đè phiên bản mới bằng cơ chế tuần tự và kiểm tra stale release.
- Rollback về artifact đã biết và xác minh sau khi khôi phục.

## 1. Trạng thái xanh chưa chứng minh đúng phiên bản

Một pipeline có thể thành công dù sản phẩm triển khai sai phiên bản trong các trường hợp:

- Build job tạo image đúng, nhưng deploy job dùng tag cố định như latest hoặc stable.
- Deploy job tải artifact từ lần chạy thành công gần nhất trên branch thay vì từ pipeline hiện tại.
- Job deploy checkout một ref khác hoặc nhận biến version bị ghi đè.
- Một downstream pipeline build lại source hoặc dùng default branch thay vì commit đã được upstream kiểm tra.
- Hai deployment chạy gần nhau; job cũ hoàn tất sau và ghi đè bản mới.
- Cache hoặc thư mục workspace còn dữ liệu cũ khiến package được tạo từ đầu vào không như dự kiến.
- Deployment controller chưa hoàn tất rollout, hoặc một số pod vẫn chạy image cũ.
- Người dùng truy cập nhầm namespace, cluster, environment, hostname hoặc CDN cache.
- Job deploy có trạng thái thành công nhưng chỉ cập nhật manifest/desired state; runtime chưa hội tụ hoặc không pull được image mới.

Vì vậy, khi nhận báo cáo “pipeline xanh nhưng phiên bản sai”, không bắt đầu bằng cách chạy lại toàn bộ pipeline. Trước tiên cần xác định phiên bản mong muốn, phiên bản đang chạy và điểm đầu tiên trong chuỗi có định danh khác nhau.

### Phân biệt các định danh phiên bản

| Định danh | Ví dụ | Vai trò |
|---|---|---|
| Branch | main | Tên nhánh; nội dung thay đổi theo commit. |
| Git tag | v2.8.0 | Tên mốc phát hành; có thể bị di chuyển nếu không được bảo vệ. |
| Commit SHA | 40 ký tự hex | Xác định commit source cụ thể. |
| Pipeline ID | 84521 | Xác định một lần chạy pipeline. |
| Job ID | 921044 | Xác định lần thực thi job cụ thể. |
| Package version | 2.8.0 | Nhãn phiên bản do quy ước sản phẩm đặt ra. |
| SHA-256 | sha256:... | Định danh nội dung package theo checksum. |
| OCI image digest | registry/app@sha256:... | Định danh nội dung image đã push. |
| Runtime revision | commit SHA hoặc build ID trong ứng dụng | Cho biết workload đang phục vụ bản dựng nào. |

Branch, tag và version label giúp con người đọc. Chúng không thay thế digest bất biến. Khi deploy container, ưu tiên tham chiếu image theo repository và digest; khi deploy package, xác minh checksum hoặc chữ ký của đúng file.

## 2. Xác định phiên bản mong muốn và phiên bản đang chạy

Trước khi sửa pipeline, ghi lại hai phía:

**Phiên bản mong muốn**

- Commit SHA dự kiến phát hành.
- Pipeline ID và build job ID.
- Package version hoặc image digest vừa được kiểm tra.
- Environment/cluster/namespace đích.
- Deployment job và thời điểm dự kiến.

**Phiên bản thực tế**

- GitLab environment deployment gần nhất.
- Image reference trong Deployment/Pod hoặc package version trên máy chủ.
- Image digest thực tế của container.
- Build ID/commit SHA mà endpoint hoặc trang thông tin ứng dụng trả về.
- Thời điểm rollout hoàn tất và pod nào đang nhận traffic.

Nếu chưa biết phiên bản mong muốn, lấy nó từ release record, merge request đã được phê duyệt hoặc artifact provenance. Không suy ra chỉ từ tên branch hoặc thông báo “pipeline passed”.

### Bảng đối chiếu nhanh

| Điểm kiểm tra | Giá trị mong muốn | Giá trị quan sát | Kết quả |
|---|---|---|---|
| Source commit | Commit SHA được phê duyệt | SHA trong build manifest | Khớp/không khớp |
| Pipeline | Pipeline của release | Pipeline ID trong job/artifact | Khớp/không khớp |
| Build output | Artifact/image đã verify | Checksum/digest trong registry | Khớp/không khớp |
| Deploy input | Digest của build output | Biến/manifest deploy sử dụng | Khớp/không khớp |
| Environment | Production đúng cluster/namespace | Deployment target thực tế | Khớp/không khớp |
| Runtime | Commit/build ID mới | Pod imageID hoặc app version endpoint | Khớp/không khớp |

Điểm đầu tiên không khớp thường là nơi cần điều tra sâu nhất.

## 3. Truy vết commit, pipeline và job trong GitLab

GitLab cung cấp predefined variables giúp gắn build với đúng source và lần chạy:

| Variable | Ý nghĩa |
|---|---|
| CI_PROJECT_PATH | Namespace/project đã chạy pipeline. |
| CI_COMMIT_SHA | Commit mà pipeline đang xử lý. |
| CI_COMMIT_REF_NAME | Tên branch hoặc tag. |
| CI_COMMIT_TAG | Tên tag khi pipeline chạy theo tag. |
| CI_PIPELINE_ID | ID pipeline hiện tại. |
| CI_PIPELINE_URL | URL pipeline hiện tại. |
| CI_PIPELINE_SOURCE | Nguồn tạo pipeline, ví dụ push, merge_request_event, schedule hoặc trigger. |
| CI_JOB_ID | ID job hiện tại. |
| CI_JOB_URL | URL job hiện tại. |
| CI_DEFAULT_BRANCH | Tên default branch của project. |

Trong merge request pipeline, cần phân biệt commit của pipeline với source branch và target branch. Với merged results pipeline, commit được build có thể là merge commit tổng hợp. Nếu cần lưu riêng hai đầu vào, ghi thêm các biến MR source/target SHA phù hợp với loại pipeline. Không gán nhãn artifact là “commit source branch” nếu thực tế job build merge result.

Ví dụ tạo file build-info.json:

~~~sh
mkdir -p dist
jq -n \
  --arg project "$CI_PROJECT_PATH" \
  --arg commit "$CI_COMMIT_SHA" \
  --arg ref "$CI_COMMIT_REF_NAME" \
  --arg pipeline_id "$CI_PIPELINE_ID" \
  --arg pipeline_url "$CI_PIPELINE_URL" \
  --arg job_id "$CI_JOB_ID" \
  --arg job_url "$CI_JOB_URL" \
  --arg pipeline_source "$CI_PIPELINE_SOURCE" \
  '{
    project: $project,
    commit_sha: $commit,
    ref: $ref,
    pipeline_id: $pipeline_id,
    pipeline_url: $pipeline_url,
    build_job_id: $job_id,
    build_job_url: $job_url,
    pipeline_source: $pipeline_source
  }' > dist/build-info.json
~~~

Chỉ ghi các trường cần truy vết. Không dùng env hoặc printenv để dump toàn bộ biến môi trường vì job có thể chứa secrets.

### Kiểm tra GitLab deployment record

Mở project → **Operate → Environments**, chọn environment và xem deployment history. Kiểm tra:

- Deployment nào được ghi nhận gần nhất.
- Commit/ref và pipeline/job liên quan.
- Người hoặc job đã kích hoạt deployment.
- Thời gian bắt đầu/kết thúc và trạng thái deployment.
- Có deployment khác chạy sau đó hoặc đang chờ hay không.

Deployment record giúp truy ngược tới lần chạy GitLab. Nó chưa đủ để chứng minh pod hoặc server đang phục vụ đúng digest; cần kiểm tra workload và ứng dụng thực tế.

## 4. Nguyên nhân thường gặp: deploy bằng mutable tag

Một lỗi phổ biến là build image theo commit nhưng deploy bằng tag có thể thay đổi:

~~~yaml
build_image:
  stage: build
  script:
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"

deploy_production:
  stage: deploy
  script:
    - kubectl set image deployment/web web="$CI_REGISTRY_IMAGE:latest"
~~~

Build job push image theo commit SHA, nhưng deploy lại dùng latest. Tag latest có thể đang trỏ tới image từ pipeline khác. Cả hai job đều thành công nhưng workload nhận sai image.

### Dùng digest làm đầu vào deploy

Sau khi push image, lấy digest do registry trả về và lưu thành artifact:

~~~sh
docker buildx build \
  --push \
  --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" \
  --metadata-file image-metadata.json \
  .

IMAGE_DIGEST="$(jq -r '."containerimage.digest"' image-metadata.json)"
test -n "$IMAGE_DIGEST"
test "$IMAGE_DIGEST" != "null"
printf '%s@%s\n' "$CI_REGISTRY_IMAGE" "$IMAGE_DIGEST" > image-reference.txt
~~~

Job deploy sử dụng đúng file image-reference.txt được tạo bởi build job:

~~~sh
IMAGE_REF="$(cat image-reference.txt)"
kubectl set image deployment/web web="$IMAGE_REF"
kubectl rollout status deployment/web --timeout=5m
~~~

Image reference dạng repository@sha256:digest xác định nội dung image cụ thể. Có thể giữ tag theo commit để dễ tìm kiếm, nhưng deployment nên dùng digest đã được xác minh.

## 5. Deploy job lấy nhầm artifact từ pipeline khác

Một pipeline có thể xanh nhưng deploy job nhận package từ lần chạy khác nếu artifact selection không được chỉ rõ.

### Lỗi khi tải artifact mới nhất theo ref

needs:project có thể tải artifact của job thành công gần nhất cho project/ref được chỉ định. Nó không chờ pipeline của ref đó hoàn tất. Vì vậy, nếu deploy cần đúng artifact vừa được build trong pipeline hiện tại, cách lấy “latest successful job for ref” có thể trả về artifact cũ hoặc artifact của pipeline khác.

Ví dụ cần thận trọng:

~~~yaml
deploy:
  stage: deploy
  needs:
    - project: team/web
      job: build
      ref: main
      artifacts: true
  script:
    - ./ci/deploy.sh dist/
~~~

Đoạn này yêu cầu artifact từ job build thành công gần nhất trên main của project team/web. Nếu một pipeline khác đã hoàn tất trước đó, deploy có thể lấy đầu ra cũ. Cần kiểm tra xem đây có thực sự là ý định hay không.

### Dùng artifact từ job build trong cùng pipeline

Nếu build và deploy thuộc cùng pipeline, dùng needs để tải artifact từ đúng job:

~~~yaml
stages:
  - build
  - verify
  - deploy

build_package:
  stage: build
  script:
    - ./ci/build.sh
    - sha256sum dist/app.tar.gz > dist/app.tar.gz.sha256
  artifacts:
    name: "release-$CI_COMMIT_SHA"
    paths:
      - dist/app.tar.gz
      - dist/app.tar.gz.sha256
      - dist/build-info.json
    expire_in: 30 days

verify_package:
  stage: verify
  needs:
    - job: build_package
      artifacts: true
  script:
    - sha256sum -c dist/app.tar.gz.sha256

deploy_package:
  stage: deploy
  needs:
    - job: build_package
      artifacts: true
    - job: verify_package
      artifacts: false
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - ./ci/deploy.sh dist/app.tar.gz
~~~

needs làm rõ job nào cung cấp artifact. Deploy và verify cần cùng một đầu ra; không build lại trong deploy job nếu mục tiêu là phát hành đúng package đã kiểm thử.

### Với downstream/child pipeline

Khi dùng child pipeline hoặc multi-project pipeline, cần xác định rõ pipeline ID và nguồn artifact:

- needs:pipeline:job có thể lấy artifact từ job thuộc pipeline trong cùng hierarchy khi biết pipeline ID phù hợp.
- needs:project tải artifact của job thành công gần nhất theo project/ref đã nêu; cần cân nhắc rủi ro lấy artifact khác lần build dự kiến.
- Trigger job có thể truyền biến và chọn branch/ref cho downstream pipeline; phải kiểm tra ref thực tế mà downstream checkout.

Nếu pipeline release cần artifact từ một pipeline upstream cụ thể, truyền pipeline ID và artifact identity rõ ràng hoặc publish package/image theo digest bất biến rồi downstream xác minh digest đó. Không chọn artifact chỉ dựa trên tên file giống nhau.

## 6. Tránh build lại ở deploy job

Một pattern dễ gây lệch phiên bản là build trong nhiều job hoặc nhiều pipeline:

1. Pipeline A build và test commit X.
2. Pipeline B deploy bằng cách checkout branch main và build lại.
3. Trong khoảng thời gian đó, main đã tiến tới commit Y.
4. Pipeline B deploy Y dù pipeline A đã xác nhận X.

Nếu build phụ thuộc vào thời điểm tải dependency, base image hoặc toolchain, hai lần build từ cùng ref còn có thể tạo đầu ra khác nhau.

Nguyên tắc khuyến nghị:

**Build một lần → kiểm tra một đầu ra → publish/promote chính đầu ra đó.**

Luồng:

~~~mermaid
flowchart TD
    A[Commit SHA được chọn] --> B[Build một lần]
    B --> C[Artifact/image + digest]
    C --> D[Tests và scans trên cùng đầu ra]
    D --> E[Verify digest và provenance]
    E --> F[Publish immutable artifact]
    F --> G[Deploy staging theo digest]
    G --> H[Smoke test staging]
    H --> I[Deploy production cùng digest]
    I --> J[Verify runtime revision]
~~~

Nếu cần rebuild vì thay đổi cấu hình hoặc dependency, đó là một bản dựng mới và phải có pipeline, digest, test và provenance tương ứng.

## 7. Kiểm tra biến version và rules của deploy job

Một deploy job có thể chạy với biến version không đúng do:

- Biến project/group bị đặt lại hoặc override.
- Pipeline variable truyền từ UI/API có độ ưu tiên khác.
- Trigger/downstream pipeline truyền biến khác với biến upstream.
- rules:variables gán giá trị theo điều kiện không như mong đợi.
- Shell script dùng default value hoặc fallback sang latest.
- Tag pipeline và branch pipeline dùng logic version khác nhau.

### In định danh an toàn trước deploy

~~~sh
printf 'Project: %s\n' "$CI_PROJECT_PATH"
printf 'Commit: %s\n' "$CI_COMMIT_SHA"
printf 'Pipeline: %s\n' "$CI_PIPELINE_ID"
printf 'Ref: %s\n' "$CI_COMMIT_REF_NAME"
printf 'Target environment: %s\n' "$CI_ENVIRONMENT_NAME"
printf 'Image reference: %s\n' "$IMAGE_REF"

test -n "$IMAGE_REF"
case "$IMAGE_REF" in
  *@sha256:*) ;;
  *)
    echo "Deployment image must use an immutable digest" >&2
    exit 1
    ;;
esac
~~~

Không in token, password hoặc toàn bộ biến môi trường. Kiểm tra định dạng digest là bước guard đơn giản; bước xác minh tiếp theo vẫn phải so sánh digest với artifact/provenance mong đợi.

### Kiểm tra điều kiện tạo deploy job

~~~yaml
deploy_production:
  stage: deploy
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./ci/deploy-production.sh
~~~

Điều kiện này chỉ tạo deploy job cho protected tag. Nếu dự án dùng release branch hoặc pipeline trigger, cần thiết kế rules rõ ràng cho các nguồn đó. Kiểm tra CI_PIPELINE_SOURCE, ref và biến được downstream nhận thay vì giả định chúng giống pipeline upstream.

Manual job có thể là blocking hoặc optional tùy nơi khai báo và giá trị allow_failure. Manual job khai báo qua rules mặc định là blocking (allow_failure: false), trong khi when: manual ở ngoài rules mặc định optional (allow_failure: true). Nếu manual job optional hoặc gate có allow_failure: true, pipeline có thể vẫn xanh dù deployment chưa thực hiện hoặc kiểm tra không chặn pipeline. Hãy xem trạng thái từng job và deployment record, không chỉ nhìn badge của pipeline.

## 8. Race condition: deployment cũ ghi đè deployment mới

Hai pipeline có thể cùng deploy một môi trường. Ví dụ:

1. Pipeline 100 build commit A và chờ approval.
2. Pipeline 101 build commit B và deploy thành công.
3. Sau đó pipeline 100 được tiếp tục và deploy commit A.
4. Pipeline 101 vẫn xanh, nhưng production hiện chạy A.

### Dùng resource_group để tuần tự hóa

~~~yaml
deploy_production:
  stage: deploy
  resource_group: production
  environment:
    name: production
  script:
    - ./ci/deploy.sh "$IMAGE_REF"
~~~

resource_group bảo đảm các job dùng cùng resource group không thực thi đồng thời. Nó giảm ghi đè đồng thời nhưng không tự bảo đảm commit mới nhất luôn được deploy cuối cùng. Chế độ xử lý hàng đợi và thời điểm job được tạo/được phép chạy vẫn có ý nghĩa.

### Chặn deployment stale

Trước khi deploy, kiểm tra candidate có còn là phiên bản được phép phát hành hay không. Có thể dùng release pointer/record được quản lý ở hệ thống phát hành, kiểm tra commit/tag protected hoặc so sánh generation/revision theo chính sách của tổ chức.

Ví dụ logic trong script:

~~~sh
CURRENT_ALLOWED_SHA="$(./ci/get-approved-release-sha.sh)"
if [ "$CI_COMMIT_SHA" != "$CURRENT_ALLOWED_SHA" ]; then
  echo "This pipeline is no longer the approved release candidate" >&2
  exit 1
fi

./ci/deploy.sh "$IMAGE_REF"
~~~

Script trên minh họa kiểm tra một release pointer do dự án quản lý. Không dùng một biến môi trường có thể bị người chạy pipeline tùy ý ghi đè làm nguồn thẩm quyền duy nhất.

Nếu dùng resource group process mode như newest_first, newest_ready_first hoặc oldest_first, hãy chọn theo quy tắc phát hành và bảo đảm script idempotent. Với newest_first, job mới có thể chạy trước job cũ; job cũ vẫn có thể đến lượt sau nếu không có guard stale. Vì vậy cần kết hợp kiểm tra phiên bản trước khi thay đổi môi trường.

## 9. Kiểm tra đúng environment, cluster và namespace

Đôi khi pipeline deploy đúng artifact nhưng vào sai môi trường:

- Runner context trỏ tới cluster khác.
- Kubeconfig hoặc cloud account khác với dự kiến.
- Namespace bị đặt mặc định.
- Environment name trong GitLab khác với target thực tế.
- DNS/load balancer trỏ tới cluster cũ.
- Một project khác cũng quản lý cùng hostname hoặc deployment.

Trước khi deploy, ghi lại target rõ ràng:

~~~sh
kubectl config current-context
kubectl config view --minify -o jsonpath='{.clusters[0].name}'
kubectl get namespace "$KUBE_NAMESPACE"
kubectl get deployment web -n "$KUBE_NAMESPACE"
~~~

Không in toàn bộ kubeconfig hoặc token. Chỉ ghi tên context/cluster và namespace cần thiết để xác nhận đích.

Trong GitLab, khai báo environment rõ ràng:

~~~yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
    deployment_tier: staging
  script:
    - ./ci/deploy.sh "$IMAGE_REF" "$STAGING_NAMESPACE"

deploy_production:
  stage: deploy
  environment:
    name: production
    deployment_tier: production
  script:
    - ./ci/deploy.sh "$IMAGE_REF" "$PRODUCTION_NAMESPACE"
~~~

Tên environment giúp GitLab ghi nhận deployment. Nó không tự cấu hình cluster/namespace; script và credential phải chọn đúng target theo environment.

## 10. Xác minh image thực tế trên Kubernetes

Sau khi cập nhật Deployment, không dừng ở việc lệnh kubectl trả exit code 0. Cần đợi rollout và đọc lại image đang chạy.

~~~sh
kubectl rollout status deployment/web \
  --namespace "$KUBE_NAMESPACE" \
  --timeout=5m

kubectl get deployment web \
  --namespace "$KUBE_NAMESPACE" \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="web")].image}{"\n"}'

kubectl get pods \
  --namespace "$KUBE_NAMESPACE" \
  -l app=web \
  -o wide
~~~

Đầu tiên kiểm tra image trong pod template của Deployment, sau đó kiểm tra các pod mới đã sẵn sàng và nhận traffic. Với từng pod, có thể xem imageID:

~~~sh
kubectl get pods -n "$KUBE_NAMESPACE" -l app=web \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
~~~

image trong pod spec thể hiện reference được khai báo; imageID trong container status thể hiện image đã được runtime kéo/chạy. So sánh digest khi registry/runtime cung cấp digest tương ứng.

### Kiểm tra ReplicaSet và rollout

Nếu Deployment có nhiều ReplicaSet:

~~~sh
kubectl rollout history deployment/web -n "$KUBE_NAMESPACE"
kubectl get rs -n "$KUBE_NAMESPACE" -l app=web
kubectl describe deployment web -n "$KUBE_NAMESPACE"
~~~

Kiểm tra:

- Deployment generation và observed generation.
- ReplicaSet mới nhất có đúng pod template không.
- Số replica updated/available/ready.
- Pod cũ còn nhận traffic hay đang terminating.
- Events có lỗi pull image, crash loop hoặc readiness probe không.

Trong rolling update, một khoảng thời gian có thể tồn tại cả pod cũ và mới. Nếu yêu cầu tất cả replica cùng phiên bản, cần đợi rollout hoàn tất và kiểm tra lại toàn bộ pod sau đó.

## 11. Xác minh phiên bản ứng dụng đang phục vụ

Image digest đúng là bằng chứng mạnh về image, nhưng ứng dụng vẫn có thể hiển thị version sai nếu:

- Image chứa binary cũ do build context hoặc Dockerfile copy nhầm.
- Build script không cập nhật version metadata.
- Một số request được route tới pod cũ hoặc cluster khác.
- CDN, reverse proxy hoặc client cache response cũ.
- Ứng dụng lấy version từ biến môi trường không khớp nội dung binary.

Nên đưa build metadata vào ứng dụng khi build:

- Commit SHA.
- Build/pipeline ID.
- Version release.
- Build timestamp.

Ví dụ endpoint /version trả JSON:

~~~json
{
  "version": "2.8.0",
  "commit": "a1b2c3d4e5f6...",
  "pipeline_id": "84521",
  "build_id": "921044"
}
~~~

Gọi endpoint qua đúng hostname/environment:

~~~sh
curl --fail --silent --show-error \
  "https://app.example.com/version"
~~~

So sánh commit và build ID với manifest đã phát hành. Nếu có nhiều replica, truy vấn qua service nhiều lần hoặc kiểm tra trực tiếp từng pod để phát hiện rollout chưa đồng nhất. Không để endpoint version tiết lộ secrets, nội dung biến môi trường hoặc thông tin hạ tầng nhạy cảm.

## 12. Helm và GitOps: kiểm tra desired state và actual state

### Với Helm

Helm release có thể được cập nhật thành công nhưng values truyền vào vẫn chứa image tag cũ. Kiểm tra values và manifest render:

~~~sh
helm get values web -n "$KUBE_NAMESPACE"
helm get manifest web -n "$KUBE_NAMESPACE"
helm history web -n "$KUBE_NAMESPACE"
~~~

Nếu chart hỗ trợ image digest, cấu hình theo schema values của chart. Ví dụ một số chart dùng image.repository và image.digest, chart khác dùng image.tag; không giả định tên field giống nhau. Tránh đồng thời đặt tag cũ và digest theo cách chart ưu tiên tag.

### Với GitOps

Nếu Argo CD, Flux hoặc controller khác quản lý desired state, CI job có thể chỉ cập nhật Git manifest hoặc package version. Controller có thể reconcile sau đó và ghi đè thay đổi trực tiếp từ kubectl.

Khi đó cần kiểm tra:

- Commit GitOps repository đang được controller theo dõi.
- Image digest trong manifest của môi trường.
- Sync/reconcile status và thời điểm lần sync gần nhất.
- Có automation khác sửa manifest sau pipeline hay không.
- Runtime workload có khớp desired state sau reconcile không.

Không sửa trực tiếp workload nếu GitOps là nguồn sự thật mà không cập nhật repository quản lý. Nếu không, controller có thể khôi phục phiên bản cũ ngay sau khi job hoàn tất.

## 13. Kiểm tra cache, workspace và build context

Cache giúp tăng tốc nhưng không nên quyết định phiên bản phát hành. Nếu build dùng cache không đúng key, package có thể chứa dependency hoặc output cũ.

Kiểm tra:

- Cache key có phụ thuộc lockfile/toolchain cần thiết không?
- Job có xóa output cũ trước khi build không?
- Build có chạy incremental và vô tình giữ file không còn trong source không?
- Docker build context có copy nhầm thư mục output hoặc layer cũ không?
- Artifact có được tạo mới trong đúng job không?
- Deploy có dùng artifact mới nhất của pipeline hiện tại hay một file tồn tại sẵn trên Runner?

Ví dụ làm sạch thư mục output trước build:

~~~sh
rm -rf dist
mkdir -p dist
./ci/build.sh
test -s dist/app.tar.gz
sha256sum dist/app.tar.gz
~~~

Chỉ xóa thư mục build output đã xác định trong workspace job. Không dùng lệnh xóa rộng trên Runner dùng chung.

Build phải vẫn đúng khi cache trống. Nếu cache bị xóa làm nội dung package thay đổi không giải thích được, cần điều tra tính tái lập và dependency lock.

## 14. Rollback về phiên bản đã biết

Khi production chạy sai phiên bản, trước tiên xác định digest/release tốt gần nhất. Rollback nên dùng lại artifact/image đã lưu và đã xác minh, thay vì build lại source cũ theo môi trường hiện tại.

### Rollback Kubernetes

Nếu Deployment dùng rollout history:

~~~sh
kubectl rollout history deployment/web -n "$KUBE_NAMESPACE"
kubectl rollout undo deployment/web -n "$KUBE_NAMESPACE"
kubectl rollout status deployment/web -n "$KUBE_NAMESPACE" --timeout=5m
~~~

rollout undo quay về revision trước trong lịch sử Deployment. Trước khi dùng, xác định revision đó có đúng phiên bản mong muốn hay không; một revision trước có thể cũng đã sai hoặc bị thay đổi.

Với image digest đã biết, có thể deploy trực tiếp digest đã xác minh bằng quy trình release/rollback được kiểm soát. Sau rollback, kiểm tra lại imageID, endpoint version, readiness và traffic.

### Ghi nhận sự cố

Lưu lại:

- Digest/version sai và digest/version mong muốn.
- Pipeline/job ID đã tạo và triển khai bản sai.
- Environment/cluster/namespace bị ảnh hưởng.
- Thời điểm bắt đầu, thời điểm phát hiện và thời điểm khôi phục.
- Root cause: artifact selection, mutable tag, race, target mismatch hay runtime rollout.
- Hành động ngăn tái diễn và người phụ trách.

Nếu nghi ngờ package/image bị thay thế trái phép, giữ lại log, manifest, attestation và deployment history để điều tra; không xóa bằng chứng trước khi xác định phạm vi.

## 15. Quy trình xử lý sự cố từng bước

Khi pipeline xanh nhưng phiên bản đang chạy không đúng:

1. **Chốt mục tiêu:** lấy commit SHA, pipeline/job ID và digest dự kiến từ release record.
2. **Kiểm tra pipeline:** xác nhận pipeline source/ref, deploy job thực sự đã chạy và không bị skip/manual/allow_failure ngoài ý muốn.
3. **Kiểm tra build job:** xác nhận commit SHA, build-info manifest và job ID.
4. **Kiểm tra artifact:** xác nhận deploy lấy artifact từ đúng build job/pipeline; kiểm tra checksum.
5. **Kiểm tra image:** lấy digest registry và so với image-reference artifact.
6. **Kiểm tra deploy input:** đọc biến và manifest mà deploy job sử dụng; tìm fallback sang latest/tag cố định.
7. **Kiểm tra target:** xác nhận GitLab environment, cloud account, cluster, namespace và hostname.
8. **Kiểm tra rollout:** đợi controller hoàn tất; xem Deployment, ReplicaSet, Pod, image và imageID.
9. **Kiểm tra ứng dụng:** gọi endpoint version và so sánh commit/build ID.
10. **Kiểm tra concurrency:** tìm job cũ, deployment khác hoặc GitOps controller đã ghi đè.
11. **Rollback nếu cần:** dùng digest/revision đã biết và xác minh runtime sau rollback.
12. **Sửa pipeline:** chuyển sang build once/promote, artifact selection rõ ràng, immutable digest và stale deployment guard.

Không kết luận “đã sửa” chỉ vì job deploy chạy xanh lần nữa. Điều kiện đóng sự cố là workload đang phục vụ đúng phiên bản mong muốn trên đúng environment.

## 16. Bảng tra cứu nhanh

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra/khắc phục |
|---|---|---|
| Job build ghi commit mới nhưng pod dùng image cũ | Deploy dùng latest hoặc tag di động. | So sánh imageID; deploy theo digest artifact. |
| Deploy job thành công nhưng package version cũ | Artifact được tải từ pipeline/ref khác. | Kiểm tra needs/dependencies và pipeline/job ID nguồn. |
| Downstream pipeline deploy commit khác upstream | Downstream checkout ref mặc định hoặc biến truyền sai. | Truyền ref/SHA rõ ràng và xác minh CI_COMMIT_SHA trong downstream. |
| Pipeline mới deploy trước, pipeline cũ deploy sau | Race condition hoặc manual job cũ được tiếp tục. | resource_group, release pointer và stale deployment guard. |
| Deployment spec mới nhưng pod vẫn cũ | Rollout chưa hoàn tất hoặc pod không được thay. | rollout status, ReplicaSet, pod readiness và imageID. |
| Image digest đúng nhưng endpoint version cũ | Binary/build metadata sai hoặc traffic tới replica cũ. | Kiểm tra từng pod, build-info và routing/cache. |
| Helm upgrade xanh nhưng image cũ | Values field/tag không đúng hoặc chart ưu tiên tag. | helm get values/manifest và schema chart. |
| kubectl cập nhật xong rồi bị quay lại | GitOps controller reconcile desired state cũ. | Kiểm tra GitOps repo, sync status và commit được theo dõi. |
| Job deploy xanh nhưng production chưa đổi | Sai cluster/namespace/hostname hoặc job chỉ cập nhật desired state. | Xác minh target và runtime qua endpoint thực tế. |
| Pipeline badge xanh dù deploy chưa chạy | Deploy manual, optional hoặc allow_failure. | Xem trạng thái job và deployment record. |

## 17. Ví dụ pipeline: build một lần, verify và deploy cùng digest

Ví dụ sau minh họa luồng image. Script build phải tạo image, push registry và ghi image-reference.txt; script verify phải xác nhận digest và provenance; deploy nhận đúng artifact từ build job.

~~~yaml
stages:
  - build
  - verify
  - deploy

build_image:
  stage: build
  image: registry.example.com/ci/docker-buildx:stable
  script:
    - ./ci/build-and-push-image.sh
    - test -s image-reference.txt
    - test -s build-info.json
  artifacts:
    name: "image-$CI_COMMIT_SHA"
    paths:
      - image-reference.txt
      - build-info.json
    expire_in: 30 days

verify_image:
  stage: verify
  image: registry.example.com/ci/verify-tools:stable
  needs:
    - job: build_image
      artifacts: true
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - ./ci/verify-image-provenance.sh "$IMAGE_REF" build-info.json

deploy_staging:
  stage: deploy
  needs:
    - job: build_image
      artifacts: true
    - job: verify_image
      artifacts: false
  resource_group: staging
  environment:
    name: staging
    deployment_tier: staging
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - ./ci/assert-release-candidate.sh build-info.json
    - ./ci/deploy.sh "$IMAGE_REF" "$STAGING_NAMESPACE"
    - ./ci/verify-runtime-version.sh "$IMAGE_REF" "$STAGING_URL"

deploy_production:
  stage: deploy
  needs:
    - job: build_image
      artifacts: true
    - job: verify_image
      artifacts: false
  resource_group: production
  environment:
    name: production
    deployment_tier: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - ./ci/assert-release-candidate.sh build-info.json
    - ./ci/deploy.sh "$IMAGE_REF" "$PRODUCTION_NAMESPACE"
    - ./ci/verify-runtime-version.sh "$IMAGE_REF" "$PRODUCTION_URL"
~~~

Đây là skeleton cần điều chỉnh theo builder, registry, environment và công cụ triển khai của dự án. Không dùng image stable làm bằng chứng bất biến cho toolchain; trong triển khai thực tế hãy pin image CI bằng version/digest. Các script build-and-push-image.sh, verify-image-provenance.sh, assert-release-candidate.sh, deploy.sh và verify-runtime-version.sh cần được triển khai và review trong repository.

Điểm quan trọng của ví dụ:

- Build job tạo một image và lưu digest reference thành artifact.
- Verify job kiểm tra chính digest đó.
- Deploy job tải artifact từ build job trong cùng pipeline.
- Staging và production dùng cùng image reference.
- resource_group tuần tự hóa deployment tới từng môi trường.
- Script kiểm tra release candidate trước khi thay đổi môi trường.
- Sau deploy, script xác minh phiên bản runtime qua endpoint.

## 18. Tự kiểm tra

**Tình huống 1:** Build job push image theo commit SHA, nhưng production vẫn chạy bản cũ. Deploy script dùng tag latest. Nguyên nhân và cách sửa là gì?

Đáp án: latest có thể trỏ tới image khác với image của pipeline vừa build. Lưu digest registry trong artifact và deploy bằng repository@sha256:digest đã verify.

**Tình huống 2:** Deploy job dùng needs:project để lấy artifact từ project khác theo ref main. Vì sao có thể nhận package cũ?

Đáp án: needs:project lấy artifact từ job thành công gần nhất trên ref đó và không chờ pipeline hiện tại hoàn tất. Nếu cần đúng build upstream cụ thể, dùng định danh pipeline/job rõ ràng hoặc publish artifact immutable theo digest.

**Tình huống 3:** Pipeline 102 deploy phiên bản mới thành công, sau đó pipeline 101 deploy phiên bản cũ. resource_group có giải quyết triệt để không?

Đáp án: resource_group ngăn hai job cùng chạy đồng thời nhưng không tự loại job cũ khỏi hàng đợi. Cần kiểm tra release candidate/stale guard trước deploy và chọn queue process mode theo chính sách.

**Tình huống 4:** Deployment spec hiển thị image digest mới nhưng endpoint version vẫn trả commit cũ. Cần kiểm tra gì?

Đáp án: kiểm tra rollout status, ReplicaSet và từng pod imageID/readiness; sau đó kiểm tra service routing, replica cũ, CDN/proxy cache và build metadata bên trong image.

**Tình huống 5:** kubectl set image trả thành công nhưng sau vài phút Deployment lại dùng image cũ. Nguyên nhân có thể là gì?

Đáp án: GitOps controller hoặc automation khác đang reconcile desired state cũ. Kiểm tra repository manifest, controller sync status và cập nhật nguồn sự thật thay vì chỉ sửa trực tiếp workload.

**Tình huống 6:** Pipeline badge xanh nhưng deploy job đang manual và chưa được chạy. Có thể thông báo release đã lên production không?

Đáp án: không. Pipeline xanh không chứng minh manual deployment đã thực hiện. Nếu manual job là optional (ví dụ when: manual ở ngoài rules hoặc allow_failure: true), pipeline có thể xanh khi job chưa chạy; manual job tạo trong rules mặc định là blocking. Kiểm tra trạng thái deploy job, GitLab environment deployment record và runtime version qua đúng production endpoint.

Một pipeline xanh chỉ là tín hiệu các bước trong pipeline đã đạt điều kiện thành công. Để xác nhận phát hành đúng phiên bản, cần liên kết commit với pipeline/job, artifact với checksum hoặc image digest, deploy job với đúng environment và workload với phiên bản ứng dụng thực tế. Build một lần, promote cùng digest, ngăn deployment cũ và xác minh runtime sau rollout sẽ giúp loại bỏ phần lớn trường hợp pipeline thành công nhưng sản phẩm chạy sai phiên bản.

## Tài liệu tham khảo

- [GitLab: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab: needs keyword](https://docs.gitlab.com/ci/yaml/needs/)
- [GitLab: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [GitLab: Environments and deployments](https://docs.gitlab.com/ci/environments/)
- [GitLab: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes: kubectl rollout](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/)
