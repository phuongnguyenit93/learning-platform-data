# Đăng nhập GitLab Container Registry bằng danh tính tự động hóa

Khi pipeline đóng gói ứng dụng thành container image, job cần xác thực với **GitLab Container Registry** trước khi tải image nền, push image mới hoặc pull image để kiểm thử và triển khai. Dùng tài khoản cá nhân cho công việc tự động khiến pipeline phụ thuộc vào một nhân viên, khó thu hồi đúng phạm vi và dễ gián đoạn khi người đó đổi vai trò hoặc rời nhóm.

GitLab cung cấp nhiều danh tính tự động hóa. Với job chạy ngay trong GitLab CI/CD, lựa chọn thuận tiện nhất thường là **CI_REGISTRY_USER** và **CI_REGISTRY_PASSWORD** được tạo riêng cho job. Với máy build bên ngoài hoặc hệ thống cần truy cập registry độc lập với vòng đời job, có thể dùng **Deploy Token** hoặc **Project Access Token** với quyền tối thiểu. Bài này hướng dẫn chọn danh tính, đăng nhập bằng Docker CLI, kiểm soát quyền push/pull và bảo vệ thông tin xác thực.

## 1. Các thành phần cần biết trước khi đăng nhập

GitLab Container Registry lưu image theo namespace và project. Khi project bật Container Registry, GitLab cung cấp các biến CI/CD dựng sẵn:

| Biến | Ý nghĩa |
|---|---|
| **CI_REGISTRY** | Địa chỉ máy chủ Container Registry, có thể kèm port. Đây là giá trị truyền cho lệnh đăng nhập. |
| **CI_REGISTRY_IMAGE** | Đường dẫn registry gắn với project hiện tại. Dùng làm tiền tố cho image repository. |
| **CI_REGISTRY_USER** | Username tự động được tạo riêng cho job, có quyền đọc và ghi registry của project. |
| **CI_REGISTRY_PASSWORD** | Mật khẩu tự động của username theo job. Có thời hạn theo vòng đời job. |
| **CI_JOB_TOKEN** | Token của job hiện tại; có quyền pull và push registry của chính project chạy job. |

Phân biệt địa chỉ đăng nhập và đường dẫn image:

~~~text
Registry host:  registry.example.com
Project image:  registry.example.com/platform/payments-api
Image tag:      registry.example.com/platform/payments-api:commit-sha
~~~

Lệnh **docker login** nhận hostname và port của registry, không nhận đường dẫn namespace/project hoặc tag. Sau khi đăng nhập, Docker dùng đường dẫn image đầy đủ trong lệnh build, pull hoặc push.

Nếu dùng GitLab.com, địa chỉ registry được GitLab cung cấp trong **CI_REGISTRY**. Với GitLab Self-Managed, hostname và port phụ thuộc cấu hình của instance. Dùng biến dựng sẵn thay vì tự ghép URL để tránh sai port hoặc sai domain.

## 2. Chọn danh tính tự động hóa phù hợp

Mỗi loại credential phù hợp với một vòng đời và phạm vi khác nhau:

| Danh tính | Trường hợp phù hợp | Quyền cần có để pull/push |
|---|---|---|
| **CI_REGISTRY_USER / CI_REGISTRY_PASSWORD** | Job build hoặc test chạy trong chính project GitLab. | Username theo job có quyền đọc và ghi registry của project chạy job. |
| **CI_JOB_TOKEN** | Job cần xác thực registry của chính project; có thể dùng cho một số truy cập chéo project theo allowlist. | Pull và push registry của project chạy job; quyền truy cập project khác chịu kiểm soát của allowlist và quyền người khởi chạy. |
| **Project Deploy Token** | Máy build bên ngoài hoặc automation cần truy cập registry của một project. | **read_registry** để pull; cả **read_registry** và **write_registry** để push. |
| **Group Deploy Token** | Automation cần truy cập registry của nhiều project trong cùng group. | Chọn scope tương ứng; phạm vi áp dụng rộng hơn project token. |
| **Project/Group Access Token** | Automation cần danh tính bot gắn với project hoặc group và có thể cần thêm API ngoài registry. | **read_registry** để pull; cả **read_registry** và **write_registry** để push, cùng role đủ quyền trên project. |
| **Personal Access Token (PAT)** | Trường hợp đặc biệt cần token gắn với tài khoản người dùng. | **read_registry** để pull; cả **read_registry** và **write_registry** để push. Không nên dùng làm credential mặc định cho automation. |

Với job GitLab CI/CD đang build image cho project của chính nó, dùng CI_REGISTRY_USER và CI_REGISTRY_PASSWORD thường là lựa chọn đơn giản nhất. Credential được tạo theo job, có quyền đọc/ghi registry của project đó và không cần tạo token dài hạn trong Settings.

Với hệ thống bên ngoài GitLab, Deploy Token thường phù hợp hơn PAT vì không gắn quyền vào tài khoản cá nhân. Nếu automation cần quyền API ngoài registry, cân nhắc Project Access Token với role và scope giới hạn theo đúng nhu cầu.

Fine-grained personal access token hiện hỗ trợ quyền đọc Container Repository, nhưng không hỗ trợ push image. Khi cần push bằng token, dùng loại token có scope **read_registry** và **write_registry** được hỗ trợ.

## 3. Đăng nhập trong GitLab CI/CD bằng credential theo job

GitLab tự cung cấp **CI_REGISTRY_USER** và **CI_REGISTRY_PASSWORD** khi Container Registry được bật. Dùng **--password-stdin** để truyền mật khẩu qua standard input thay vì đặt nó trong tham số dòng lệnh.

~~~yaml
build_container:
  stage: package
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
  script:
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    - docker build --pull --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
~~~

Job thực hiện ba bước:

1. Đăng nhập vào registry host bằng username/password riêng của job.
2. Build image từ Dockerfile và gắn tag theo commit SHA.
3. Push image vào repository của project.

**CI_REGISTRY_PASSWORD** được tạo tự động và chỉ dùng trong thời gian job. Không sao chép giá trị này vào project variable, file cấu hình hoặc artifact để dùng cho lần chạy sau. Mỗi job cần credential sẽ nhận thông tin xác thực của chính job đó.

Ví dụ dùng Docker-in-Docker (DinD), vì vậy Runner phải được cấu hình hỗ trợ DinD và chế độ **privileged**. Nếu tổ chức không cho phép privileged Runner, hãy dùng phương thức build image khác được nền tảng hỗ trợ, chẳng hạn BuildKit rootless hoặc Buildah, rồi truyền credential registry bằng cơ chế tương ứng của công cụ.

Trong một job chỉ cần pull image của project hiện tại, cũng có thể dùng CI_JOB_TOKEN:

~~~sh
printf '%s' "$CI_JOB_TOKEN" | docker login "$CI_REGISTRY" --username gitlab-ci-token --password-stdin
docker pull "$CI_REGISTRY_IMAGE:stable"
~~~

GitLab cũng hỗ trợ dùng **CI_REGISTRY_USER** làm username với **CI_JOB_TOKEN** làm password. Chọn một cặp theo đúng hướng dẫn GitLab và giữ nhất quán trong job.

## 4. Đăng nhập bằng Deploy Token cho automation độc lập

Deploy Token phù hợp khi máy build bên ngoài GitLab, máy chủ triển khai hoặc job cần credential tồn tại qua nhiều lần chạy. Token có username và password riêng, không phụ thuộc tài khoản của một nhân viên.

### Tạo Project Deploy Token

1. Mở project chứa Container Registry cần truy cập.
2. Vào **Settings > Repository**.
3. Mở phần **Deploy tokens**.
4. Chọn **Add token**, đặt tên dễ nhận biết, ví dụ **image-publisher-ci**.
5. Đặt ngày hết hạn phù hợp với chu kỳ xoay vòng credential.
6. Chọn scope theo nhu cầu:
   - Chỉ pull image: **read_registry**.
   - Push image: **read_registry** và **write_registry**.
7. Tạo token và lưu username/password trực tiếp vào secret manager. GitLab chỉ hiển thị giá trị token khi tạo; sau khi rời hoặc tải lại trang, bạn không thể xem lại giá trị cũ.

Deploy Token cấp ở project chỉ có quyền trong project đó. Group Deploy Token áp dụng cho các project trong group; chỉ dùng phạm vi group khi nhiều project thực sự cần chung credential.

### Lưu credential vào CI/CD Variables

Nếu một job GitLab cần dùng Deploy Token, tạo hai CI/CD variables:

| Key | Giá trị |
|---|---|
| **REGISTRY_USER** | Username của Deploy Token |
| **REGISTRY_PASSWORD** | Password/token của Deploy Token |

Đặt biến password ở chế độ **Masked** hoặc **Masked and hidden** nếu instance hỗ trợ, bật **Protected** nếu chỉ pipeline từ protected branch/tag được phép push, và chọn environment scope phù hợp. Không commit giá trị vào repository.

Đăng nhập:

~~~yaml
pull_private_image:
  stage: test
  image: docker:27.5.1-cli
  script:
    - printf '%s' "$REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$REGISTRY_USER" --password-stdin
    - docker pull "$CI_REGISTRY_IMAGE:stable"
~~~

Đối với máy build ngoài GitLab, dùng cùng lệnh với registry host, username và password lấy từ secret manager của hệ thống đó. Không ghi token trực tiếp vào script, file Dockerfile hoặc command history.

### Dùng tên đặc biệt gitlab-deploy-token

Nếu tạo Deploy Token có tên chính xác **gitlab-deploy-token**, GitLab tự đưa hai biến sau vào CI/CD jobs:

- **CI_DEPLOY_USER**: username của Deploy Token.
- **CI_DEPLOY_PASSWORD**: password của Deploy Token.

Ví dụ:

~~~sh
printf '%s' "$CI_DEPLOY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_DEPLOY_USER" --password-stdin
~~~

Nếu token này được tạo ở cấp group, GitLab cung cấp hai biến trên cho các project con trực tiếp của group đó. Không giả định chúng tự xuất hiện trong mọi project thuộc các subgroup sâu hơn.

Deploy Token mặc định không có ngày hết hạn nếu người tạo không đặt ngày. Hãy đặt expiry, theo dõi lịch xoay vòng và thu hồi token khi automation không còn sử dụng. GitLab có thể gửi thông báo trước ngày hết hạn khi tính năng thông báo tương ứng được bật trên instance.

## 5. Project Access Token và Group Access Token

Project Access Token và Group Access Token tạo danh tính bot gắn với project hoặc group. Chúng hữu ích khi automation cần registry cùng một số thao tác GitLab API khác. Mỗi token có role và scope; cả hai yếu tố đều ảnh hưởng quyền thực tế.

Để dùng token cho registry:

| Nhu cầu | Scope |
|---|---|
| Pull image | **read_registry** |
| Push image | **read_registry** và **write_registry** |

Ngoài scope, bot user phải có role đủ quyền trong project đích. Ví dụ, token có scope ghi nhưng bot không có quyền push theo role hoặc quy tắc bảo vệ repository thì thao tác vẫn bị từ chối.

Quy trình khái quát:

1. Tạo Project Access Token trong phần **Settings > Access tokens** của project đích, hoặc Group Access Token trong phần cài đặt group.
2. Chọn role tối thiểu đáp ứng thao tác cần thực hiện.
3. Chọn scope registry cần thiết.
4. Đặt ngày hết hạn và lưu token vào secret manager.
5. Dùng username của bot/token làm username Docker và giá trị access token làm password.

~~~sh
printf '%s' "$PROJECT_REGISTRY_TOKEN" | docker login "$REGISTRY_HOST" --username "$PROJECT_BOT_USERNAME" --password-stdin
docker pull "$IMAGE_REFERENCE"
~~~

Tên username cụ thể phụ thuộc danh tính bot mà GitLab tạo. Hãy dùng username hiển thị trong thông tin token hoặc hướng dẫn của instance, không tự đoán từ tên project.

Group Access Token có phạm vi rộng hơn project token. Nếu chỉ một project cần push image, Project Access Token hoặc Project Deploy Token giúp giới hạn tác động khi credential bị lộ. Chính sách cấp token và tính khả dụng của group token có thể phụ thuộc gói GitLab và cấu hình instance.

## 6. Truy cập registry của project khác

Một job có thể cần pull image nền hoặc image dùng chung được lưu trong project khác. Khi dùng CI_JOB_TOKEN, project đích kiểm soát truy cập chéo project bằng **CI/CD job token allowlist**.

Ví dụ:

~~~text
Project A: shared-base-images
  - Chứa image nền dùng chung
  - Là project đích cần bảo vệ
  - Allowlist cho phép Project B truy cập

Project B: payments-api
  - Chạy pipeline
  - Dùng CI_JOB_TOKEN để pull image từ Project A
~~~

Để cho phép hướng truy cập này, mở project đích **shared-base-images**, vào **Settings > CI/CD > Job token permissions**, rồi thêm project nguồn **payments-api** vào allowlist. Người khởi chạy pipeline vẫn cần quyền phù hợp ở project đích; allowlist không tự cấp role cho người dùng.

CI_JOB_TOKEN có quyền đọc và ghi registry của chính project chạy job. Allowlist kiểm soát việc token từ project khác truy cập tài nguyên của project đích. Với yêu cầu push image sang registry của project khác, nên tạo Deploy Token hoặc Project Access Token ngay tại project đích với scope và role ghi phù hợp, rồi lưu credential an toàn trong project nguồn.

Không đưa một Deploy Token cấp group vào nhiều project nếu chỉ một project cần truy cập. Nếu dùng chung credential ở nhiều nơi, cần có chủ sở hữu, danh sách project sử dụng và lịch thu hồi rõ ràng.

## 7. Đặt tag image và giới hạn job có quyền push

Đăng nhập thành công không có nghĩa job nên push image từ mọi pipeline. Một merge request từ mã nguồn không đáng tin cậy có thể sửa Dockerfile hoặc script để đọc credential và gửi ra ngoài. Hãy giới hạn job publish vào branch/tag tin cậy.

Ví dụ chỉ publish từ default branch hoặc protected tag:

~~~yaml
publish_image:
  stage: package
  image: docker:27.5.1-cli
  services:
    - name: docker:27.5.1-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2376
    DOCKER_TLS_CERTDIR: "/certs"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
  script:
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    - docker build --pull --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
~~~

Tag theo **CI_COMMIT_SHA** giúp nhận diện chính xác image được tạo từ commit nào và tránh nhiều pipeline ghi đè tag chung. Nếu cần tag theo branch, dùng **CI_COMMIT_REF_SLUG** vì tên branch gốc có thể chứa dấu gạch chéo, trong khi Docker image tag không chấp nhận dấu đó.

Không build trực tiếp vào tag **latest** trong các job chạy đồng thời. Có thể gắn thêm tag phát hành sau khi kiểm thử thành công, nhưng nên thực hiện ở job release được giới hạn theo protected branch hoặc tag. Bật **protected container repositories/tags** nếu project cần kiểm soát ai được push hoặc ghi đè đường dẫn/tag phát hành.

## 8. Bảo vệ thông tin xác thực của Docker client

Sau khi đăng nhập, Docker client lưu credential trong cấu hình, thường là file **config.json** dưới thư mục Docker của tài khoản chạy job. Nếu không có credential helper, thông tin đăng nhập trong file này được mã hóa dạng Base64, không phải mã hóa bảo mật. Vì vậy, hãy giới hạn thời gian tồn tại của file và quyền đọc.

Có thể dùng một thư mục cấu hình riêng cho job rồi xóa khi job kết thúc:

~~~yaml
script:
  - |
    set -eu
    export DOCKER_CONFIG="$CI_PROJECT_DIR/.docker"
    mkdir -p "$DOCKER_CONFIG"
    trap 'docker logout "$CI_REGISTRY" >/dev/null 2>&1 || true; rm -rf "$DOCKER_CONFIG"' EXIT
    printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    docker build --pull --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
~~~

Lệnh **docker logout** xóa thông tin đăng nhập đã lưu ở client; nó không thu hồi Deploy Token hoặc Access Token trên GitLab. Việc xóa thư mục cấu hình giúp tránh credential tồn tại trong workspace của Runner sau job. Không đưa thư mục **.docker/** vào cache hoặc artifact.

Các nguyên tắc bảo vệ khác:

- Không dùng tùy chọn **-p** hoặc **--password** để truyền password trực tiếp trên command line.
- Không in token bằng **echo**, **printenv**, **env** hoặc bật shell tracing khi xử lý credential.
- Dùng CI/CD variables masked và protected cho token dài hạn; giới hạn environment scope khi phù hợp.
- Không cấp biến push cho pipeline chạy mã nguồn từ fork hoặc merge request không tin cậy.
- Dùng Runner riêng hoặc môi trường thực thi cô lập cho job có quyền push.
- Tránh dùng shell executor trên máy chia sẻ nhiều project; tránh Docker privileged trên Runner tái sử dụng nếu không có biện pháp cô lập phù hợp.
- Xoay vòng hoặc thu hồi credential ngay khi nghi ngờ bị lộ.

Masking giúp giảm khả năng giá trị xuất hiện nguyên dạng trong log, nhưng không ngăn script độc hại đọc biến rồi gửi ra ngoài. Quyền sửa pipeline và quyền chạy job có thể đồng nghĩa với khả năng sử dụng credential được cấp cho job đó.

## 9. Thời hạn token đăng nhập và token của Registry

Cần phân biệt credential ban đầu với token xác thực mà Container Registry cấp cho Docker client:

1. Docker gửi username/password hoặc credential token đến dịch vụ xác thực của GitLab.
2. GitLab xác minh danh tính, scope và quyền.
3. Docker nhận một Registry JWT/bearer token cho thao tác được cấp như pull hoặc push.
4. Docker dùng token này khi trao đổi với Registry.

Registry JWT mặc định có thời hạn **5 phút trên GitLab Self-Managed** và **15 phút trên GitLab.com**. Thời hạn này khác với ngày hết hạn của Deploy Token hoặc Access Token. Một image lớn có thể mất nhiều thời gian upload; nếu token Registry hết hạn trước khi push hoàn tất, Docker có thể báo **unauthorized: authentication required**. Với Self-Managed, administrator có thể xem xét tăng thời lượng token theo hướng dẫn vận hành và đánh giá bảo mật.

Nếu push image lớn thường xuyên thất bại giữa chừng, kiểm tra thời lượng upload, kết nối mạng, proxy và thời hạn Registry JWT. Đừng vội tạo token dài hạn mới vì lỗi có thể nằm ở thời gian hiệu lực của bearer token được cấp sau bước đăng nhập.

## 10. Xử lý lỗi đăng nhập và push/pull

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| **unauthorized: authentication required** khi login | Username/password sai, token hết hạn hoặc token thiếu scope. | Kiểm tra đúng registry host, username, expiry và scope. Dùng **--password-stdin**. |
| **401 UNAUTHORIZED** khi pull hoặc push | Credential không hợp lệ hoặc Registry JWT hết hạn. | Đăng nhập lại trong job, kiểm tra token gốc và thử lại; với image lớn, xem thời lượng Registry JWT. |
| **403 DENIED / access forbidden** | Credential hợp lệ nhưng role hoặc scope không đủ. | Kiểm tra quyền project, scope token và quyền push/pull của người dùng hoặc bot. |
| **Pushing to protected repository path forbidden** | Đường dẫn hoặc tag bị quy tắc bảo vệ Container Registry chặn. | Kiểm tra protected container repositories/tags và quyền của danh tính push. |
| **no basic auth credentials** | Docker client không có credential cho đúng hostname/port. | Đăng nhập đúng giá trị **CI_REGISTRY**; không đăng nhập vào hostname khác với image path. |
| Pull project khác bị từ chối | Project nguồn chưa nằm trong allowlist của project đích hoặc người khởi chạy thiếu quyền. | Kiểm tra Job token permissions ở project đích và role của người khởi chạy. |
| **access forbidden** chỉ xảy ra qua proxy | Reverse proxy hoặc load balancer loại bỏ header **Authorization** khi chuyển yêu cầu đến endpoint xác thực. | Kiểm tra cấu hình proxy để header xác thực được chuyển tiếp đến GitLab. |
| **UNSUPPORTED / 404** khi xác thực | Registry token service hoặc địa chỉ Registry cấu hình sai. | Kiểm tra hostname, port, token realm và cấu hình Container Registry của instance. |

Khi điều tra, ghi lại project, registry host, loại token, scope, role, job ID, mã lỗi và thời điểm xảy ra. Không đính kèm token, file Docker config hoặc log có chứa credential vào ticket.

## 11. Bài thực hành

Tạo một project thử nghiệm có Container Registry được bật và một Runner có thể chạy Docker CLI. Thực hiện các nhiệm vụ:

1. Tạo job build image và đăng nhập bằng **CI_REGISTRY_USER** cùng **CI_REGISTRY_PASSWORD**.
2. Build image với tag theo commit SHA, push lên **CI_REGISTRY_IMAGE** và xác nhận image xuất hiện trong **Deploy > Container Registry**.
3. Tạo job khác dùng **CI_JOB_TOKEN** để pull image của chính project.
4. Tạo Project Deploy Token chỉ có **read_registry**, thử pull image và xác nhận thao tác push bị từ chối.
5. Tạo Deploy Token thứ hai có cả **read_registry** và **write_registry**, thử push image trong project thử nghiệm.
6. Thêm một project nguồn vào allowlist của project đích và kiểm tra pull image chéo project bằng CI_JOB_TOKEN.
7. Giới hạn job publish chỉ chạy trên default branch hoặc protected tag; kiểm tra job không chạy ở merge request không tin cậy.
8. Kiểm tra Docker config sau job, xác nhận thư mục credential tạm đã được xóa và không xuất hiện trong artifact/cache.
9. Thu hồi token thử nghiệm và xác nhận credential đã bị thu hồi không còn đăng nhập được.

## 12. Tự kiểm tra

- [ ] Tôi phân biệt được **CI_REGISTRY**, **CI_REGISTRY_IMAGE**, **CI_REGISTRY_USER** và **CI_REGISTRY_PASSWORD**.
- [ ] Tôi biết khi nào nên dùng credential theo job và khi nào cần Deploy Token hoặc Project Access Token.
- [ ] Tôi biết scope **read_registry** dùng để pull và push cần cả **read_registry** cùng **write_registry**.
- [ ] Tôi hiểu role của bot/người dùng và quy tắc bảo vệ registry vẫn ảnh hưởng quyền thực tế.
- [ ] Tôi đăng nhập bằng **docker login --password-stdin** và dùng đúng registry host.
- [ ] Tôi biết **gitlab-deploy-token** có thể cung cấp **CI_DEPLOY_USER** và **CI_DEPLOY_PASSWORD**.
- [ ] Tôi hiểu allowlist của CI_JOB_TOKEN kiểm soát truy cập registry chéo project.
- [ ] Tôi giới hạn job push vào branch/tag tin cậy và dùng tag image có thể truy vết.
- [ ] Tôi không lưu credential Docker trong artifact, cache hoặc repository.
- [ ] Tôi phân biệt expiry của credential ban đầu với thời hạn Registry JWT sau đăng nhập.

## Tài liệu tham khảo

- [GitLab Docs: Authenticate with the container registry](https://docs.gitlab.com/user/packages/container_registry/authenticate_with_container_registry/)
- [GitLab Docs: Build and push container images](https://docs.gitlab.com/user/packages/container_registry/build_and_push_images/)
- [GitLab Docs: Deploy tokens](https://docs.gitlab.com/user/project/deploy_tokens/)
- [GitLab Docs: CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
- [GitLab Docs: Access token scopes](https://docs.gitlab.com/security/tokens/access_token_scopes/)
