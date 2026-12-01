# Thiếu quyền khi truy cập repository, registry hoặc project khác

Trong pipeline GitLab CI/CD, một job có thể chạy thành công ở các bước đầu nhưng thất bại khi clone mã nguồn từ project khác, tải hoặc đẩy image lên Container Registry, gọi API hay tải artifact. Thông báo thường gặp là `401 Unauthorized`, `403 Forbidden`, `repository not found`, `HTTP Basic: Access denied` hoặc `denied: requested access to the resource`.

Những lỗi này thường xuất phát từ việc job dùng một danh tính hoặc credential không có quyền phù hợp với tài nguyên đích. Muốn xử lý đúng, cần xác định job đang dùng token nào, token đại diện cho ai, đang truy cập project nào và thực hiện thao tác đọc hay ghi. Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, tập trung vào vận hành pipeline được khai báo bằng `.gitlab-ci.yml`, quản lý secrets và quyền truy cập để quy trình build, kiểm thử, đóng gói và triển khai diễn ra an toàn.

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt danh tính chạy pipeline với credential mà script sử dụng.
- Chẩn đoán lỗi quyền khi truy cập repository, Container Registry, API hoặc tài nguyên của project khác.
- Cấu hình quyền cho `CI_JOB_TOKEN`, deploy token và project access token theo nguyên tắc đặc quyền tối thiểu.
- Nhận biết ảnh hưởng của protected branch, protected tag, protected environment và pipeline từ fork hoặc merge request.
- Kiểm tra quyền mà không làm lộ token trong log.

## Hiểu đúng nguồn gốc quyền của một job

Một job không tự động có toàn bộ quyền của project chứa pipeline. GitLab kiểm soát truy cập dựa trên nhiều yếu tố: người khởi chạy pipeline, credential được dùng, quyền của credential, cấu hình project đích và loại tài nguyên đang được truy cập.

### Danh tính khởi chạy pipeline

`CI_JOB_TOKEN` được GitLab tạo riêng cho từng job. Token có thời hạn ngắn và chỉ dùng được trong phạm vi các endpoint hoặc thao tác GitLab hỗ trợ. Quyền của token chịu ảnh hưởng bởi người khởi chạy pipeline. Vì vậy, cùng một `.gitlab-ci.yml` có thể chạy thành công khi một thành viên có quyền phù hợp khởi chạy, nhưng thất bại khi pipeline được khởi chạy bởi một người có quyền thấp hơn.

Hãy xác định nguồn pipeline trước khi thay đổi cấu hình:

- Pipeline từ push thường gắn với người thực hiện push.
- Pipeline chạy theo lịch sử dụng quyền gắn với chủ sở hữu schedule.
- Pipeline được kích hoạt bằng trigger hoặc API chịu ảnh hưởng của người sở hữu credential kích hoạt.
- Job thủ công và job retry vẫn thuộc pipeline hiện tại; thao tác bấm chạy lại không tự cấp thêm quyền cho job token.

Khi điều tra, kiểm tra người khởi chạy pipeline trong trang chi tiết pipeline và đối chiếu membership của người đó ở project đích. Đừng chỉ kiểm tra vai trò của người đang xem trang hoặc người viết file YAML.

### Các loại credential thường gặp

| Credential | Phạm vi sử dụng phù hợp | Điểm cần kiểm tra |
|---|---|---|
| `CI_JOB_TOKEN` | Job truy cập các tài nguyên GitLab được hỗ trợ, đặc biệt là artifact, API được cho phép và repository hoặc registry khi chính sách cho phép | Thời hạn job, endpoint được hỗ trợ, quyền người khởi chạy và job token allowlist của project đích |
| `CI_REGISTRY_USER` và `CI_REGISTRY_PASSWORD` | Đăng nhập Container Registry của project đang chạy pipeline | Dùng đúng registry host và image path; password chỉ có hiệu lực trong thời gian job |
| Deploy token | Truy cập repository hoặc registry theo scope được cấp, thường dùng cho tích hợp máy với project hoặc group | Scope như `read_repository`, `read_registry`, `write_registry`; ngày hết hạn và project/group sở hữu token |
| Project access token hoặc group access token | Gọi API hoặc thực hiện thao tác Git/registry theo scope và vai trò của bot user | Scope, vai trò tối thiểu, ngày hết hạn và nơi lưu secret |
| Personal access token (PAT) | Trường hợp đặc biệt cần danh tính người dùng và không có lựa chọn hẹp hơn | Token gắn với tài khoản cá nhân, phạm vi có thể rộng và dễ gây gián đoạn khi tài khoản thay đổi |
| Deploy key | Truy cập Git qua SSH từ một máy hoặc hệ thống tự động | Project đã thêm public key chưa, key chỉ đọc hay được bật quyền ghi |

Tên biến hoặc loại token không tự bảo đảm quyền. Ví dụ, `CI_JOB_TOKEN` không thể gọi mọi API endpoint như một access token có scope `api`; token hợp lệ vẫn có thể bị từ chối nếu endpoint không hỗ trợ job token hoặc project đích chưa cho phép nguồn truy cập.

## Quy trình chẩn đoán chung

Thực hiện các bước sau theo thứ tự. Mỗi bước giúp thu hẹp nguyên nhân trước khi thay đổi quyền.

1. **Xác định thao tác thất bại.** Job đang clone/fetch repository, pull image, push image, gọi API, tải artifact hay deploy vào environment? Ghi lại project đích, đường dẫn tài nguyên và thao tác đọc hay ghi.
2. **Xác định credential thực tế.** Kiểm tra script, biến CI/CD được tham chiếu và cấu hình runner. Không suy luận rằng mọi lệnh trong job đều dùng `CI_JOB_TOKEN`; lệnh `docker login`, Git HTTPS và `curl` có thể dùng credential khác nhau.
3. **Xác định người khởi chạy pipeline.** Đối chiếu user, pipeline source và quyền của user đó trên project đích.
4. **Kiểm tra chính sách của project đích.** Xem membership, role, visibility, job token allowlist, quyền registry và các quy tắc bảo vệ branch, tag hoặc environment.
5. **Đối chiếu quyền với thao tác.** Quyền đọc không đồng nghĩa quyền ghi. Quyền truy cập repository cũng không tự cấp quyền gọi mọi API hoặc triển khai production.
6. **Thử lại trong đúng ngữ cảnh.** Xác minh bằng cùng loại pipeline, branch/tag và danh tính dự kiến. Một lần thử thành công từ máy cá nhân không chứng minh job CI có cùng quyền.

### Đọc thông báo lỗi

| Dấu hiệu | Nguyên nhân có thể gặp | Hướng kiểm tra |
|---|---|---|
| `401 Unauthorized` hoặc `HTTP Basic: Access denied` | Thiếu credential, token sai/hết hạn, username không đúng với loại token hoặc token không được chấp nhận cho phương thức xác thực | Kiểm tra loại token, username, biến có được inject vào job và token còn hiệu lực không |
| `403 Forbidden` hoặc `insufficient_scope` | Đã xác thực nhưng thiếu role, scope, quyền thao tác hoặc bị chính sách project chặn | Kiểm tra role trên project đích, scope token, allowlist và quy tắc bảo vệ |
| `404 Not Found` hoặc `repository not found` | Sai namespace/path, project không tồn tại hoặc GitLab ẩn tài nguyên riêng tư với danh tính không có quyền xem | Kiểm tra URL, project ID và quyền đọc của danh tính đang dùng |
| `denied: requested access to the resource` | Credential không có quyền pull/push image hoặc image path không thuộc registry mà token được phép truy cập | Kiểm tra registry host, project sở hữu image, quyền registry và hướng pull/push |
| `manifest unknown` | Thường là image hoặc tag được yêu cầu không tồn tại | Kiểm tra tên image, tag và kết quả build/push trước đó; không vội cấp thêm quyền |
| Job lỗi trước khi dòng `script` đầu tiên chạy | Runner không tải được image dùng làm môi trường job hoặc không lấy được source code | Kiểm tra phần chuẩn bị job, cấu hình xác thực image của runner và quyền lấy repository |

Mã HTTP chỉ là dấu hiệu ban đầu. Một số project riêng tư có thể trả `404` để không tiết lộ tài nguyên cho người không có quyền. Hãy kết hợp mã lỗi với log của GitLab Runner và cấu hình project đích.

## Truy cập repository của project khác

### Dùng `CI_JOB_TOKEN` khi phù hợp

Nếu job trong project A cần đọc repository của project B, trước tiên kiểm tra cấu hình ở **project đích B**. Trong phần Settings → CI/CD, tìm khu vực Job token permissions hoặc tên tương đương theo phiên bản GitLab. Thêm project A hoặc group chứa A vào danh sách project/group được phép truy cập (job token allowlist) nếu chính sách yêu cầu.

Allowlist xác định nguồn project nào được phép dùng job token để yêu cầu tài nguyên. Nó không tự thêm người khởi chạy pipeline làm thành viên project B và không nâng role của người đó. Người khởi chạy vẫn phải có quyền cần thiết trên tài nguyên đích; endpoint hoặc thao tác cũng phải nằm trong phạm vi GitLab hỗ trợ cho job token.

Ví dụ, job cần clone một thư viện dùng chung:

```yaml
stages:
  - prepare

fetch_shared_library:
  stage: prepare
  image: alpine/git:latest
  script:
    - git clone --depth 1 "https://gitlab-ci-token:${CI_JOB_TOKEN}@${CI_SERVER_HOST}/platform/shared-library.git" shared-library
```

Trong ví dụ, `platform/shared-library` là project đích. Hãy thay bằng namespace và project thực tế. Project đích cần cho phép project nguồn theo chính sách job token; người khởi chạy pipeline cần có quyền đọc repository. Không bật shell trace hoặc in URL đã mở rộng ra log. GitLab thường che giá trị biến được đánh dấu mask, nhưng không nên dựa vào việc che log để bảo vệ một secret đã bị in ra.

Có thể kiểm tra khả năng đọc ref bằng `git ls-remote` với cùng URL và credential trong một job kiểm tra có kiểm soát. Nếu lệnh thất bại, kiểm tra lại namespace, allowlist, membership và danh tính pipeline trước khi tạo token mới.

### Chọn credential khác khi job token không đáp ứng

Nếu tích hợp cần quyền đọc repository ổn định hoặc không thể dùng job token, cân nhắc deploy token có scope `read_repository`. Lưu username và token thành CI/CD variables; đặt `Masked` và `Protected` khi phù hợp với mô hình branch/tag chạy job. Với thao tác ghi Git, dùng credential có scope ghi repository và bot user có role cần thiết, chẳng hạn project access token với `write_repository` nếu tính năng và chính sách của instance hỗ trợ.

Deploy key phù hợp với truy cập Git qua SSH. Chỉ bật quyền ghi khi pipeline thật sự cần push. Nếu chỉ đọc source, giữ key ở chế độ read-only. Đối với tích hợp mới, tránh dùng PAT cá nhân có scope rộng khi project hoặc group access token có thể giới hạn quyền và vòng đời tốt hơn.

## Truy cập Container Registry

### Đăng nhập registry của chính project

GitLab cung cấp các biến dựng sẵn cho Container Registry của project đang chạy pipeline. `CI_REGISTRY` là địa chỉ registry, `CI_REGISTRY_IMAGE` là đường dẫn image của project, còn `CI_REGISTRY_USER` và `CI_REGISTRY_PASSWORD` dùng để xác thực cho job hiện tại.

Ví dụ đăng nhập, build và push image:

```yaml
build_image:
  stage: build
  script:
    - printf '%s' "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" --username "$CI_REGISTRY_USER" --password-stdin
    - docker build --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
```

Runner cần có Docker daemon hoặc cơ chế build image tương thích. Ví dụ trên chỉ minh họa xác thực và đường dẫn image; cấu hình Docker-in-Docker, BuildKit hoặc runner executor phải phù hợp với hạ tầng thực tế. Dùng `--password-stdin` để tránh đưa password vào đối số hiển thị của tiến trình hoặc log lệnh.

Nếu đăng nhập thành công nhưng push bị từ chối, kiểm tra project sở hữu `CI_REGISTRY_IMAGE`, quyền ghi của danh tính job và trạng thái Container Registry của project. Nếu pull thất bại, kiểm tra image path, tag và quyền đọc.

### Pull image từ registry của project khác

Khi project A cần pull image riêng tư từ registry của project B, xác minh project A được phép truy cập bằng job token theo cấu hình ở project B và người khởi chạy có role phù hợp. Với một số tích hợp, deploy token có scope `read_registry` là lựa chọn rõ ràng hơn. Ví dụ dùng deploy token được lưu trong hai biến CI/CD:

```yaml
pull_shared_image:
  stage: prepare
  script:
    - printf '%s' "$SHARED_REGISTRY_PASSWORD" | docker login "$SHARED_REGISTRY_HOST" --username "$SHARED_REGISTRY_USER" --password-stdin
    - docker pull "$SHARED_REGISTRY_IMAGE:stable"
```

Các biến `SHARED_REGISTRY_PASSWORD`, `SHARED_REGISTRY_USER`, `SHARED_REGISTRY_HOST` và `SHARED_REGISTRY_IMAGE` cần được khai báo ở project hoặc group phù hợp. Token nên chỉ có scope đọc registry và chỉ được cung cấp cho pipeline đáng tin cậy.

Một trường hợp đặc biệt là job dùng image riêng tư trong trường `image:` của `.gitlab-ci.yml`. Runner phải tải image trước khi chạy `script`, nên lệnh `docker login` bên trong script không thể cấp credential cho bước pull image này. Hãy cấu hình xác thực image ở runner hoặc qua cơ chế `DOCKER_AUTH_CONFIG` phù hợp với GitLab Runner, đồng thời giới hạn nơi lưu và phạm vi sử dụng credential.

## Truy cập API, artifact và tài nguyên triển khai

`CI_JOB_TOKEN` chỉ được chấp nhận ở những API endpoint mà GitLab cho phép. Với endpoint hỗ trợ job token, dùng đúng cơ chế xác thực được tài liệu endpoint quy định, thường là header `JOB-TOKEN`. Không mặc định thay header này bằng `PRIVATE-TOKEN` hoặc `Authorization: Bearer` rồi kết luận token hỏng.

Khi tải artifact từ project khác, kiểm tra endpoint tải artifact có hỗ trợ job token, project nguồn có trong allowlist của project đích và người khởi chạy có quyền truy cập artifact. Nếu cần API rộng hơn, cân nhắc project/group access token với scope nhỏ nhất đáp ứng công việc. Không cấp scope `api` chỉ để giải quyết một thao tác đọc đơn lẻ nếu endpoint có thể được truy cập bằng job token hoặc scope hẹp hơn.

Quyền deploy cũng có lớp kiểm soát riêng. Một user có thể đọc repository và push image nhưng vẫn không được deploy vào production vì environment được bảo vệ hoặc chỉ cho phép một số role/group triển khai. Kiểm tra Protected environments, deployment approvals và rule liên quan đến branch/tag. Không giải quyết lỗi deploy bằng cách bỏ bảo vệ production nếu nguyên nhân chỉ là pipeline chạy dưới danh tính không nằm trong danh sách được phép.

## Branch, tag và pipeline từ merge request hoặc fork

Protected branch và protected tag có thể giới hạn ai được push, merge hoặc tạo release. Quyền đọc repository không đồng nghĩa quyền ghi vào branch được bảo vệ. Khi job cần push commit hoặc tạo tag, đối chiếu role của bot/user với danh sách được phép push và quy tắc của branch/tag đích.

Protected CI/CD variables chỉ được cung cấp trong các ngữ cảnh ref đáp ứng điều kiện bảo vệ. Vì vậy, biến token có thể tồn tại ở project settings nhưng không xuất hiện trong job chạy trên branch không được bảo vệ. Kiểm tra trạng thái protected của branch/tag và thuộc tính Protected của biến. Đồng thời kiểm tra environment scope của biến nếu biến chỉ áp dụng cho một environment cụ thể.

Pipeline từ fork cần được xem là ngữ cảnh có mức tin cậy khác. Job chạy trong fork thường không có quyền mặc định đối với secrets và tài nguyên riêng tư của project gốc. Không chuyển secret production hoặc token ghi vào project gốc cho pipeline từ mã nguồn chưa được tin cậy. Nếu cần chạy pipeline trong project gốc, chỉ người có quyền phù hợp mới nên kích hoạt sau khi xem xét thay đổi và hiểu rõ mã sẽ được thực thi.

## Bảo vệ credential trong lúc điều tra

Log CI thường được nhiều thành viên có quyền project xem. Vì vậy, mọi thao tác chẩn đoán phải tránh ghi credential ra log.

- Không dùng `echo "$TOKEN"`, `printenv`, `env` hoặc bật `set -x` trong job có secret.
- Tránh `curl -v` khi request chứa header xác thực; chế độ verbose có thể in header.
- Dùng `--password-stdin` cho `docker login` và tránh truyền password trực tiếp trên dòng lệnh.
- Đặt biến nhạy cảm là Masked; chỉ bật Protected khi pipeline cần secret chạy trên protected refs và thiết kế phát hành cho phép.
- Giới hạn environment scope, project/group scope và quyền của token theo nhu cầu thực tế.
- Đặt ngày hết hạn, luân chuyển token định kỳ và thu hồi token khi người sở hữu hoặc mục đích sử dụng thay đổi.
- Nếu token đã xuất hiện trong log, artifact hoặc commit, xem token là đã lộ: thu hồi hoặc rotate ngay, sau đó kiểm tra nơi lưu trữ và các lần sử dụng liên quan. Xóa dòng log không thay thế việc thu hồi credential.

## Tình huống minh họa: pipeline không clone được thư viện dùng chung

Project `apps/web` có job clone `platform/shared-library`. Pipeline thất bại với `HTTP Basic: Access denied`, trong khi cùng URL clone được từ máy của một developer.

Hãy xử lý theo trình tự:

1. Xác nhận lệnh clone trong job dùng `CI_JOB_TOKEN`, không dùng nhầm biến token đã hết hạn hoặc username không tương ứng.
2. Xác định người khởi chạy pipeline và kiểm tra người đó có quyền đọc repository `platform/shared-library` hay không.
3. Mở cấu hình Job token permissions ở project `platform/shared-library`; kiểm tra `apps/web` hoặc group chứa project này đã nằm trong allowlist theo chính sách chưa.
4. Xác nhận thao tác clone repository được hỗ trợ bởi job token trên phiên bản GitLab đang dùng.
5. Chạy lại một job kiểm tra có kiểm soát bằng cùng loại pipeline và branch. Nếu vẫn lỗi, kiểm tra chính xác namespace/path và log của bước lấy source.

Nếu chỉ thiếu allowlist, thêm đúng project nguồn vào allowlist. Nếu người khởi chạy không có quyền đọc project đích, cấp membership/role tối thiểu theo quy trình quản trị. Nếu cần một credential độc lập với người khởi chạy, tạo deploy token chỉ đọc repository, lưu bằng CI/CD variables được bảo vệ và giới hạn pipeline được phép sử dụng. Sau khi sửa, xác nhận job chỉ đọc được project cần thiết.

## Checklist trước khi kết luận đã sửa

- [ ] Đã xác định đúng project đích, tài nguyên và thao tác đọc/ghi.
- [ ] Đã xác định người khởi chạy pipeline và credential mà job thực sự dùng.
- [ ] Credential còn hiệu lực, đúng loại và có scope cần thiết.
- [ ] Project đích cho phép project nguồn truy cập bằng job token nếu đang dùng `CI_JOB_TOKEN`.
- [ ] Người khởi chạy hoặc bot user có role phù hợp trên project đích.
- [ ] Đã kiểm tra protected branch/tag, protected variables và protected environment nếu lỗi xảy ra ở các ngữ cảnh này.
- [ ] Registry host, project path, image name và tag chính xác.
- [ ] Không có token hoặc password bị in vào log, artifact hay repository.
- [ ] Pipeline được chạy lại trong đúng ngữ cảnh và chỉ có quyền tối thiểu cần thiết.

Một lỗi quyền chỉ được xem là xử lý xong khi pipeline thành công trong ngữ cảnh sử dụng thật, credential có đúng phạm vi và log không làm lộ bí mật. Việc cấp quyền rộng hơn có thể làm job chạy qua nhưng tăng rủi ro cho repository, registry và môi trường phát hành; hãy ghi nhận lý do cấp quyền và người chịu trách nhiệm rà soát khi nhu cầu thay đổi.
