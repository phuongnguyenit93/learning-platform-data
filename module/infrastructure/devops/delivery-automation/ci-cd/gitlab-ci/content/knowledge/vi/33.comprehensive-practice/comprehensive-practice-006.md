# Triển khai môi trường thử nghiệm bằng đúng sản phẩm đã kiểm tra

Trong một quy trình CI/CD đáng tin cậy, sản phẩm được triển khai lên môi trường thử nghiệm phải chính là sản phẩm đã vượt qua các bước kiểm tra. Nếu job test kiểm tra một image theo tag nhưng job deploy lại tải tag đó sau khi tag đã bị ghi đè, kết quả kiểm thử không còn chứng minh cho image đang chạy. Tương tự, nếu build lại ở staging, sản phẩm đưa lên môi trường có thể khác binary đã được test.

Bài thực hành này kết nối các phần quan trọng của GitLab CI/CD thành một luồng có thể kiểm chứng: build một lần, định danh image bằng digest, kiểm tra image theo digest, ghi lại bằng chứng test, triển khai đúng digest lên staging và xác minh phiên bản thực tế đang chạy. Người học hoàn thành bài khi có thể truy vết từ commit đến artifact, từ artifact đến test result và từ test result đến deployment của môi trường staging.

## 1. Kịch bản và mục tiêu thực hành

Bạn được giao triển khai một dịch vụ web **catalog-api** lên namespace Kubernetes dành cho staging. Nhóm đã có repository, GitLab project, Container Registry và một Kubernetes cluster thử nghiệm.

Pipeline cần đáp ứng các yêu cầu:

1. Chỉ build sản phẩm một lần cho commit được chọn.
2. Push image lên GitLab Container Registry và lấy digest của image vừa tạo.
3. Kiểm tra đúng image digest đó bằng smoke test và kiểm tra ứng dụng.
4. Lưu reference của image đã build và reference đã test thành artifact để các job sau đối chiếu.
5. Chỉ cho phép deploy khi build và test đều thành công, đồng thời hai reference khớp nhau.
6. Triển khai image theo digest lên staging; không build lại và không pull theo tag có thể thay đổi.
7. Xác minh Kubernetes Deployment đã nhận đúng image reference, rollout hoàn tất và smoke test staging thành công.
8. Lưu lại commit, pipeline/job ID, image digest, test evidence và deployment record.

Phạm vi bài thực hành là môi trường staging. Pipeline mẫu không tự động triển khai production; production cần protected environment, phê duyệt và chính sách phát hành riêng.

## 2. Mô hình luồng triển khai

~~~mermaid
flowchart TD
    A["Commit trên protected default branch"] --> B["Build image một lần"]
    B --> C["Push image lên Container Registry"]
    C --> D["Lấy digest và tạo release manifest"]
    D --> E["Pull đúng image theo digest"]
    E --> F["Smoke test và kiểm tra ứng dụng"]
    F --> G["Lưu tested-image.txt và test report"]
    G --> H{"Build reference = tested reference?"}
    H -->|Không| X["Chặn deployment"]
    H -->|Có| I["Deploy image digest lên staging"]
    I --> J["Kiểm tra image trong Deployment"]
    J --> K["Chờ Kubernetes rollout"]
    K --> L["Smoke test staging"]
    L --> M["Lưu deployment evidence"]
~~~

Luồng có hai lần xác nhận:

- **Trước deploy:** image reference mà job test đã kiểm tra phải giống reference do job build tạo.
- **Sau deploy:** Kubernetes Deployment phải khai báo đúng image reference, rollout phải hoàn tất và ứng dụng staging phải đáp ứng smoke test.

Chỉ kiểm tra pipeline xanh là chưa đủ. Cần đối chiếu dữ liệu ở mỗi ranh giới để biết đúng sản phẩm đã được chuyển tiếp.

## 3. Chuẩn bị repository thử nghiệm

Repository mẫu có cấu trúc:

~~~text
catalog-api/
├── .gitlab-ci.yml
├── Dockerfile
├── package.json
├── package-lock.json
├── src/
│   └── server.js
└── ci/
    ├── smoke-test-local.sh
    ├── smoke-test-staging.sh
    └── collect-deployment-evidence.sh
~~~

Ứng dụng cần có endpoint health check, ví dụ **GET /healthz**, trả HTTP 200 khi ứng dụng sẵn sàng. Trong bài mẫu, container lắng nghe cổng **8080**; Deployment Kubernetes có container tên **catalog-api**.

Các script trong thư mục **ci/** thuộc repository và phải được review như source code:

| Script | Trách nhiệm |
|---|---|
| **smoke-test-local.sh** | Gọi ứng dụng đang chạy trong container thử nghiệm, kiểm tra health và một vài endpoint quan trọng. |
| **smoke-test-staging.sh** | Gọi URL staging sau rollout và xác nhận luồng nghiệp vụ cơ bản. |
| **collect-deployment-evidence.sh** | Thu thập image trong Deployment, rollout status và metadata cần lưu. |

Không đưa token, kubeconfig hoặc dữ liệu production vào repository. Các script chỉ nhận secret qua CI/CD variables hoặc identity được cấp cho job.

## 4. Chuẩn bị GitLab project và Runner

Trước khi tạo pipeline, xác nhận các điều kiện sau:

| Thành phần | Điều kiện cần |
|---|---|
| GitLab project | Bật Container Registry và có quyền push/pull image. |
| Default branch | Được bảo vệ; thay đổi **.gitlab-ci.yml**, Dockerfile và script triển khai phải qua review. |
| Docker Runner | Hỗ trợ Docker-in-Docker (DinD), TLS và cấu hình privileged theo chính sách của tổ chức. |
| Deploy Runner | Có network đến Kubernetes API và dùng image công cụ deploy đã được pin phiên bản/digest. |
| Kubernetes namespace | Namespace staging và Deployment **catalog-api** đã được tạo. |
| Image pull | Kubernetes có imagePullSecret hoặc workload identity chỉ có quyền đọc image trong registry. |
| Secrets | Kubeconfig hoặc identity của staging được giới hạn phạm vi và chỉ cấp cho job staging. |

Ví dụ dưới đây dùng Docker CLI và Docker-in-Docker để build/test. Runner phải được cấu hình phù hợp để DinD hoạt động. Không bật privileged mode cho Runner dùng chung với job không tin cậy; hãy dùng Runner riêng hoặc executor được cô lập cho workload này.

Với Docker executor, cấu hình Runner cần mount volume chứng chỉ dùng chung cho DinD, thường là **/certs/client**, ví dụ **volumes = ["/certs/client", "/cache"]** trong phần **[runners.docker]** của **config.toml**. Docker CLI và DinD service nên dùng cùng phiên bản đã được tổ chức kiểm duyệt; trong pipeline phát hành quan trọng, pin image công cụ theo digest để tránh tag bị thay đổi.

## 5. Khai báo CI/CD variables cho staging

Trong **Settings > CI/CD > Variables**, cấu hình các giá trị sau:

| Variable | Loại | Ví dụ/ý nghĩa | Bảo vệ |
|---|---|---|---|
| **KUBECONFIG** | File | Kubeconfig dành riêng cho cluster/namespace staging. | Protected, environment scope **staging**. |
| **KUBE_NAMESPACE** | Variable | Namespace, ví dụ **catalog-staging**. | Environment scope **staging**. |
| **STAGING_URL** | Variable | URL ứng dụng staging, ví dụ **https://catalog-staging.example.net**. | Environment scope **staging**. |
| **KUBECTL_IMAGE** | Variable | Image nội bộ có **kubectl**, **curl**, **jq**, được pin bằng digest. | Protected. |

GitLab cung cấp sẵn các biến registry như **CI_REGISTRY**, **CI_REGISTRY_IMAGE**, **CI_REGISTRY_USER** và **CI_REGISTRY_PASSWORD** khi Container Registry được bật. Job build/test dùng credential của job để push hoặc pull image. Credential đó không được ghi vào image, manifest hoặc log.

**KUBECONFIG** dạng file variable chứa đường dẫn tới file tạm do GitLab tạo trong job. Job deploy sử dụng đường dẫn đó qua biến môi trường **KUBECONFIG**. Không in nội dung file hoặc đưa file vào artifacts.

Đặt biến cần thiết ở đúng phạm vi. Vì job deploy khai báo **environment: name: staging**, GitLab có thể áp dụng biến có environment scope **staging**. Protected variables chỉ được cấp trong điều kiện protected ref phù hợp; vì vậy default branch dùng để deploy phải được bảo vệ.

## 6. Pipeline hoàn chỉnh

Ví dụ sau minh họa một pipeline chạy trên protected default branch. Thay cổng, endpoint, tên Deployment và công cụ triển khai theo ứng dụng thực tế.

~~~yaml
stages:
  - build
  - verify
  - staging

build_image:
  stage: build
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "$DOCKER_TLS_CERTDIR/client"
  before_script:
    - apk add --no-cache jq
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - docker buildx create --name ci-builder --driver docker-container --use
    - docker buildx inspect --bootstrap
    - docker buildx build --push --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" --metadata-file build-metadata.json .
    - IMAGE_DIGEST="$(jq -er '."containerimage.digest"' build-metadata.json)"
    - case "$IMAGE_DIGEST" in sha256:*) ;; *) echo "Invalid image digest"; exit 1 ;; esac
    - IMAGE_REF="$CI_REGISTRY_IMAGE@$IMAGE_DIGEST"
    - printf '%s\n' "$IMAGE_REF" > image-reference.txt
    - jq -n --arg project "$CI_PROJECT_PATH" --arg commit "$CI_COMMIT_SHA" --arg ref "$CI_COMMIT_REF_NAME" --arg pipeline "$CI_PIPELINE_ID" --arg job "$CI_JOB_ID" --arg image "$IMAGE_REF" '{project:$project,source_commit:$commit,source_ref:$ref,pipeline_id:$pipeline,build_job_id:$job,image:$image}' > release-manifest.json
  artifacts:
    paths:
      - image-reference.txt
      - build-metadata.json
      - release-manifest.json
    expire_in: 30 days
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'

test_image:
  stage: verify
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
    DOCKER_TLS_VERIFY: "1"
    DOCKER_CERT_PATH: "$DOCKER_TLS_CERTDIR/client"
  needs:
    - job: build_image
      artifacts: true
  before_script:
    - apk add --no-cache curl
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - test -n "$IMAGE_REF"
    - docker pull "$IMAGE_REF"
    - docker run --detach --name catalog-api-under-test --publish 18080:8080 "$IMAGE_REF"
    - |
      READY=0
      for attempt in $(seq 1 30); do
        if curl --fail --silent http://docker:18080/healthz; then
          READY=1
          break
        fi
        sleep 2
      done
      if [ "$READY" -ne 1 ]; then
        docker logs catalog-api-under-test
        exit 1
      fi
    - ./ci/smoke-test-local.sh http://docker:18080
    - printf '%s\n' "$IMAGE_REF" > tested-image.txt
    - printf 'SOURCE_COMMIT=%s\n' "$CI_COMMIT_SHA" > test-evidence.env
    - printf 'TEST_PIPELINE_ID=%s\n' "$CI_PIPELINE_ID" >> test-evidence.env
    - printf 'TEST_JOB_ID=%s\n' "$CI_JOB_ID" >> test-evidence.env
  after_script:
    - docker rm --force catalog-api-under-test || true
  artifacts:
    when: always
    paths:
      - tested-image.txt
      - test-evidence.env
    expire_in: 30 days
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'

deploy_staging:
  stage: staging
  image: "$KUBECTL_IMAGE"
  needs:
    - job: build_image
      artifacts: true
    - job: test_image
      artifacts: true
  environment:
    name: staging
    deployment_tier: staging
    url: "$STAGING_URL"
  resource_group: staging
  script:
    - IMAGE_REF="$(cat image-reference.txt)"
    - TESTED_REF="$(cat tested-image.txt)"
    - test -n "$IMAGE_REF"
    - test "$IMAGE_REF" = "$TESTED_REF"
    - jq -e --arg commit "$CI_COMMIT_SHA" --arg image "$IMAGE_REF" '.source_commit == $commit and .image == $image' release-manifest.json
    - kubectl config current-context
    - kubectl set image deployment/catalog-api catalog-api="$IMAGE_REF" --namespace "$KUBE_NAMESPACE"
    - kubectl rollout status deployment/catalog-api --namespace "$KUBE_NAMESPACE" --timeout=180s
    - DEPLOYED_IMAGE="$(kubectl get deployment catalog-api --namespace "$KUBE_NAMESPACE" -o jsonpath='{.spec.template.spec.containers[?(@.name=="catalog-api")].image}')"
    - test "$DEPLOYED_IMAGE" = "$IMAGE_REF"
    - ./ci/smoke-test-staging.sh "$STAGING_URL"
    - printf 'IMAGE_REF=%s\n' "$IMAGE_REF" > staging-deployment-evidence.txt
    - printf 'DEPLOYED_IMAGE=%s\n' "$DEPLOYED_IMAGE" >> staging-deployment-evidence.txt
    - printf 'SOURCE_COMMIT=%s\n' "$CI_COMMIT_SHA" >> staging-deployment-evidence.txt
    - printf 'PIPELINE_ID=%s\n' "$CI_PIPELINE_ID" >> staging-deployment-evidence.txt
    - printf 'DEPLOY_JOB_ID=%s\n' "$CI_JOB_ID" >> staging-deployment-evidence.txt
  artifacts:
    when: always
    paths:
      - staging-deployment-evidence.txt
    expire_in: 30 days
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
~~~

Các lệnh trong ví dụ là khung thực hành; cần điều chỉnh theo Dockerfile, cổng ứng dụng, Deployment và script của repository. Image deploy tools được truyền qua **KUBECTL_IMAGE** và nên là image nội bộ đã được kiểm tra, pin bằng digest, có sẵn **kubectl**, **curl** và **jq**.

## 7. Hiểu từng job và luồng artifact

### 7.1. build_image: tạo sản phẩm và lấy digest

Job build:

1. Đăng nhập Container Registry bằng credential của job.
2. Tạo Buildx builder.
3. Build image và push bằng tag commit SHA.
4. Đọc digest từ metadata do Buildx tạo.
5. Tạo reference bất biến dạng **registry/project/image@sha256:...**.
6. Tạo release manifest gồm project, commit, ref, pipeline ID, job ID và image reference.

Tag commit SHA giúp tìm image trong registry, nhưng tag vẫn có thể bị ghi đè nếu quyền và chính sách registry cho phép. Digest mới là định danh nội dung được sử dụng ở các bước sau.

### 7.2. test_image: kiểm tra đúng digest

Job test nhận **image-reference.txt** từ build job qua **needs:artifacts**. Job pull image bằng digest, chạy container trong môi trường thử nghiệm của Runner, gọi health endpoint và script smoke test.

Sau khi test thành công, job ghi chính reference đã kiểm tra vào **tested-image.txt**. File này là bằng chứng đầu vào cho deploy job. Nếu test thất bại, job không tạo bằng chứng thành công và deploy job bị chặn do dependency thất bại.

### 7.3. deploy_staging: đối chiếu trước khi triển khai

Deploy job tải artifact từ cả build và test:

- **image-reference.txt** do build job tạo.
- **tested-image.txt** do test job tạo.
- **release-manifest.json** mô tả source và build.

Job so sánh hai reference trước khi gọi Kubernetes. Nếu khác nhau hoặc file bị thiếu, lệnh **test** trả mã khác 0 và deployment dừng. Đây là cổng kiểm soát trực tiếp cho yêu cầu “triển khai đúng sản phẩm đã kiểm tra”.

Sau đó job dùng **kubectl set image** để cập nhật Deployment, chờ rollout, đọc image reference trong pod template và chạy smoke test trên URL staging.

## 8. Vì sao phải đối chiếu cả manifest?

File **tested-image.txt** chứng minh test job đã xử lý reference nào; release manifest liên kết image với source commit và pipeline đã tạo nó. Deploy job kiểm tra:

~~~sh
IMAGE_REF="$(cat image-reference.txt)"
TESTED_REF="$(cat tested-image.txt)"

test "$IMAGE_REF" = "$TESTED_REF"
jq -e --arg commit "$CI_COMMIT_SHA" --arg image "$IMAGE_REF" \
  '.source_commit == $commit and .image == $image' release-manifest.json
~~~

Lệnh đầu tiên so sánh chính xác reference build và test. Lệnh thứ hai yêu cầu manifest có source commit đúng commit hiện tại và image đúng reference đã build. Có thể bổ sung kiểm tra project, pipeline ID và build job ID nếu quy trình cần xác minh đầy đủ.

Không parse manifest bằng cách **source** file JSON như shell script. Dùng JSON parser để tránh thực thi dữ liệu đầu vào dưới dạng lệnh.

## 9. Cấu hình Kubernetes để pull đúng image

Job deploy có thể cập nhật Deployment bằng digest, nhưng Kubernetes node cần quyền pull image từ GitLab Container Registry.

Có hai cách thường gặp:

- Tạo Kubernetes imagePullSecret với Deploy Token chỉ có quyền **read_registry**, rồi gắn vào ServiceAccount hoặc Pod template của namespace staging.
- Dùng cơ chế workload identity/credential provider được cluster hỗ trợ để cấp quyền đọc registry ngắn hạn.

Không dùng **CI_REGISTRY_PASSWORD** của job làm imagePullSecret lâu dài. Credential này phục vụ job hiện tại và không nên được đưa vào cluster. Credential pull image phải có scope đọc tối thiểu và được quản lý theo chính sách Kubernetes.

Pod template cần tham chiếu imagePullSecret nếu cluster không có credential provider:

~~~yaml
spec:
  template:
    spec:
      imagePullSecrets:
        - name: gitlab-registry-read
      containers:
        - name: catalog-api
          image: registry.example.com/group/catalog-api@sha256:...
          ports:
            - name: http
              containerPort: 8080
~~~

Namespace staging nên có ServiceAccount và quyền riêng. Kubeconfig của CI chỉ nên được phép cập nhật Deployment trong namespace staging; không cấp quyền cluster-admin nếu job chỉ cần thay image và đọc trạng thái rollout.

## 10. Xác minh image thực tế trong Kubernetes

Sau **kubectl set image**, cần kiểm tra cả cấu hình Deployment lẫn trạng thái rollout:

~~~sh
IMAGE_REF="$(cat image-reference.txt)"

kubectl rollout status deployment/catalog-api \
  --namespace "$KUBE_NAMESPACE" \
  --timeout=180s

DEPLOYED_IMAGE="$(kubectl get deployment catalog-api \
  --namespace "$KUBE_NAMESPACE" \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="catalog-api")].image}')"

test "$DEPLOYED_IMAGE" = "$IMAGE_REF"
~~~

So sánh image trong Deployment spec xác nhận Kubernetes đã nhận đúng reference mà pipeline yêu cầu. **kubectl rollout status** xác nhận rollout hoàn tất theo điều kiện Kubernetes.

Có thể kiểm tra thêm image ID thực tế của Pod:

~~~sh
kubectl get pods \
  --namespace "$KUBE_NAMESPACE" \
  -l app=catalog-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[?(@.name=="catalog-api")].imageID}{"\n"}{end}'
~~~

Với image đơn kiến trúc, imageID thường có thể đối chiếu digest đã pull. Với image đa kiến trúc (manifest list/index), runtime có thể báo digest manifest dành cho nền tảng cụ thể thay vì digest index được ghi trong image reference. Khi đó, kiểm tra Deployment spec theo digest index và đối chiếu manifest con tương ứng; không kết luận sai rằng image khác chỉ vì hai loại digest ở hai cấp khác nhau.

## 11. Smoke test sau triển khai

Smoke test staging xác nhận sản phẩm hoạt động trong môi trường đích. Nó cần kiểm tra tối thiểu:

- DNS và TLS của URL staging hoạt động.
- Health endpoint trả trạng thái thành công.
- Một endpoint nghiệp vụ chính trả dữ liệu đúng cấu trúc.
- Ứng dụng kết nối được dependency bắt buộc như database hoặc queue.
- Phiên bản hoặc build metadata mà ứng dụng công bố khớp với commit dự kiến, nếu ứng dụng hỗ trợ.

Ví dụ script:

~~~sh
#!/bin/sh
set -eu

BASE_URL="$1"
test -n "$BASE_URL"

curl --fail --silent --show-error "$BASE_URL/healthz"
curl --fail --silent --show-error "$BASE_URL/api/catalog"
~~~

Đây chỉ là smoke test tối thiểu. Với ứng dụng thực tế, kiểm tra schema response, mã trạng thái, một vài trường nghiệp vụ và quyền truy cập. Không đưa dữ liệu nhạy cảm vào request test.

Nếu staging cần đăng nhập, dùng một tài khoản test có quyền tối thiểu và secret riêng cho staging. Không dùng tài khoản quản trị hoặc dữ liệu thật của khách hàng.

## 12. Bằng chứng cần lưu sau pipeline

Khi deploy staging hoàn tất, người review cần có thể trả lời: commit nào đã build image, digest nào đã test, test job nào tạo bằng chứng, và deployment nào đang chạy digest đó.

| Bằng chứng | Nguồn | Điều cần xác nhận |
|---|---|---|
| Source commit và ref | Pipeline metadata, release manifest | Đúng commit được review và đúng protected default branch. |
| Image digest | **build-metadata.json**, **image-reference.txt** | Digest được Buildx trả về sau khi push. |
| Test reference | **tested-image.txt** | Khớp chính xác với image reference từ build. |
| Test result | Job log, test report | Smoke test và kiểm tra ứng dụng đã thành công. |
| Release manifest | **release-manifest.json** | Commit, project, pipeline, job và image reference cùng một bản build. |
| Deployment image | Kubernetes Deployment spec | Image reference bằng digest đã test. |
| Rollout result | **kubectl rollout status** và job log | Kubernetes đã hoàn tất rollout. |
| Staging smoke test | Test log và deployment job | URL staging phản hồi đúng. |
| Deployment record | GitLab Environments | GitLab ghi nhận deployment vào environment **staging**. |

Giữ artifact đủ lâu cho thời gian review và điều tra. Với quy trình cần lưu release lâu dài, lưu manifest trong Package Registry hoặc release store; job artifact 30 ngày chỉ là cấu hình minh họa.

## 13. Thử nghiệm lỗi để chứng minh cổng kiểm soát hoạt động

Một bài thực hành tích hợp cần kiểm tra cả đường thành công lẫn đường thất bại. Trong project sandbox, thực hiện:

### Thử nghiệm A: test thất bại

1. Sửa **smoke-test-local.sh** để kiểm tra một endpoint không tồn tại.
2. Tạo pipeline mới.
3. Xác nhận **test_image** thất bại.
4. Xác nhận **deploy_staging** không chạy vì **needs** phụ thuộc vào test job.
5. Khôi phục script và chạy lại.

### Thử nghiệm B: image reference không khớp

1. Trong project thử nghiệm, sửa **tested-image.txt** thành một reference khác sau khi test job tạo artifact (chỉ làm trong môi trường lab).
2. Chạy hoặc mô phỏng bước đối chiếu trong deploy job.
3. Xác nhận **test "$IMAGE_REF" = "$TESTED_REF"** thất bại.
4. Xác nhận không có lệnh **kubectl set image** nào được thực thi.

### Thử nghiệm C: Kubernetes rollout thất bại

1. Dùng một image thử nghiệm không khởi động được hoặc cố ý cấu hình readiness probe sai trong namespace lab.
2. Xác nhận **kubectl rollout status** hết thời gian hoặc trả lỗi.
3. Xem Pod events và container logs để xác định nguyên nhân.
4. Khôi phục Deployment và chạy lại bằng image digest hợp lệ.

### Thử nghiệm D: staging smoke test thất bại

1. Triển khai image có health endpoint hoạt động nhưng endpoint nghiệp vụ trả lỗi trong namespace lab.
2. Xác nhận rollout có thể thành công nhưng smoke test làm deployment job thất bại.
3. Ghi lại deployment record và bằng chứng lỗi.
4. Triển khai lại digest đã được xác nhận ổn định.

Các thử nghiệm này cho thấy build/test/deploy là những cổng riêng. Rollout thành công không thay thế smoke test, và image reference giống nhau không tự bảo đảm cấu hình runtime đúng.

## 14. Troubleshooting

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Docker job không kết nối được daemon | DinD service không sẵn sàng, sai **DOCKER_HOST**, TLS hoặc Runner chưa cấu hình hỗ trợ. | Kiểm tra alias **docker**, cổng 2376, cert path và cấu hình Runner. |
| Build push bị từ chối | Registry chưa bật, job thiếu quyền hoặc login sai. | Kiểm tra biến registry, credential job và quyền push. |
| Không lấy được digest | Metadata file không được tạo hoặc trường **containerimage.digest** không tồn tại. | Kiểm tra Buildx output, phiên bản CLI và nội dung metadata; dừng pipeline nếu digest rỗng. |
| Test job không tải được image | Job thiếu login registry hoặc image reference sai. | Đăng nhập bằng credential read phù hợp và xác nhận digest tồn tại trong registry. |
| Test job chạy tag thay vì digest | Script dùng tag commit thay cho **image-reference.txt**. | Chỉ pull và chạy image theo reference **repository@sha256:...**. |
| Deploy job không nhận artifact | **needs** thiếu job build/test hoặc **artifacts: true** không được bật. | Khai báo dependency và tải đúng artifacts từ hai job. |
| Hai reference không khớp | Test job kiểm tra image khác, artifact bị thay thế hoặc reference được ghi sai. | Chặn deploy; kiểm tra build metadata, test log và artifact trước khi tạo pipeline mới. |
| Kubernetes báo ImagePullBackOff | Namespace không có imagePullSecret, token hết hạn hoặc thiếu **read_registry**. | Kiểm tra ServiceAccount, imagePullSecret, registry path và quyền pull. |
| Kubeconfig không có trong job | Variable không phải File, environment scope sai hoặc protected ref không thỏa điều kiện. | Kiểm tra kiểu variable, scope **staging**, protected branch và quyền người chạy pipeline. |
| **kubectl set image** không tìm thấy Deployment | Sai namespace, tên Deployment hoặc container name. | Kiểm tra Deployment và Pod template trước khi cập nhật. |
| Deployment spec đúng nhưng Pod chưa sẵn sàng | Ứng dụng lỗi, readiness probe sai, thiếu config/secret hoặc dependency không hoạt động. | Kiểm tra rollout status, Pod events, logs và runtime configuration. |
| Image ID khác digest ghi trong manifest | Runtime báo digest manifest con của image đa kiến trúc. | So sánh Deployment spec với index digest và xác minh manifest con theo kiến trúc node. |
| Rollout xanh nhưng smoke test thất bại | Ứng dụng khởi động được nhưng luồng nghiệp vụ hoặc dependency lỗi. | Kiểm tra URL, TLS, DNS, database, service dependency và test response. |
| Staging deploy chạy đồng thời | Nhiều pipeline cùng cập nhật namespace. | Dùng **resource_group: staging** và kiểm tra thứ tự deployment. |

Khi điều tra, ghi pipeline ID, build/test/deploy job ID, commit SHA, image digest, namespace và thời điểm. Không đưa registry password hoặc kubeconfig vào log/ticket.

## 15. Tiêu chí hoàn thành

Bài thực hành được xem là hoàn thành khi có đủ bằng chứng sau:

- [ ] Pipeline build image một lần và push vào Container Registry.
- [ ] Build job tạo được image digest và release manifest.
- [ ] Test job pull image bằng digest, không dùng tag thay thế.
- [ ] Test job hoàn tất smoke test và ghi **tested-image.txt**.
- [ ] Deploy job tải artifacts từ build và test.
- [ ] Deploy job chặn khi **image-reference.txt** và **tested-image.txt** khác nhau.
- [ ] Deploy job chỉ chạy trên protected default branch.
- [ ] Kubernetes nhận đúng image reference theo digest.
- [ ] Rollout hoàn tất trong namespace staging.
- [ ] Smoke test staging thành công.
- [ ] GitLab tạo deployment record cho environment **staging**.
- [ ] Có thể truy vết source commit, pipeline/job ID, digest, test evidence và deployment record.
- [ ] Không có secret trong repository, image, manifest hoặc artifacts.

## 16. Mở rộng sau bài thực hành

Khi luồng staging hoạt động ổn định, có thể mở rộng:

- Sinh SBOM từ chính image digest đã build và lưu report cùng release manifest.
- Ký image và provenance bằng Cosign; xác minh signer identity trước khi deploy.
- Thêm dependency/container scanning và release policy gate.
- Dùng protected environment và deployment approvals cho production.
- Thăng hạng cùng digest từ staging sang production, không build lại.
- Dùng **resource_group** và Prevent outdated deployment jobs để tránh release cũ ghi đè phiên bản mới.
- Lưu manifest và artifact trong Package Registry để phục vụ audit/rollback dài hạn.
- Thêm health monitoring và progressive rollout sau staging.

Các kiểm soát mở rộng không thay thế bước xác minh cốt lõi: image được triển khai phải có cùng digest với image đã kiểm tra.

## Tài liệu tham khảo

- [GitLab Docs: Container Registry](https://docs.gitlab.com/user/packages/container_registry/)
- [GitLab Docs: CI/CD job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)
- [GitLab Docs: Docker-in-Docker](https://docs.gitlab.com/ci/docker/using_docker_build/)
- [GitLab Docs: Environments and deployments](https://docs.gitlab.com/ci/environments/)
- [GitLab Docs: Kubernetes executor](https://docs.gitlab.com/runner/executors/kubernetes/)
- [Docker Docs: Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/)
- [Kubernetes Docs: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes Docs: Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/)
