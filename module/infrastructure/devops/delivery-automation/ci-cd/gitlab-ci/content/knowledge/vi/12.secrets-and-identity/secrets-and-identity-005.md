# Phân biệt job token, deploy token, project token và token cá nhân

GitLab cung cấp nhiều loại token để job CI/CD, hệ thống triển khai và người dùng xác thực khi truy cập repository, registry hoặc API. Các token này khác nhau ở danh tính đại diện, phạm vi tài nguyên, quyền được cấp và vòng đời. Chọn đúng loại token giúp pipeline có đủ quyền để làm việc nhưng giảm nguy cơ một thông tin xác thực bị lộ sẽ ảnh hưởng tới nhiều project hoặc tài khoản.

Bài học thuộc chương **Bí mật và danh tính** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml**. Người học sẽ phân biệt `CI_JOB_TOKEN`, deploy token, project access token và personal access token; hiểu mối quan hệ giữa role và scope; chọn token theo tác vụ; lưu trữ, luân chuyển và thu hồi token an toàn trong quy trình build, kiểm thử, đóng gói và triển khai.

## 1. Token đại diện cho ai hoặc thành phần nào?

Một token là thông tin xác thực được dùng thay cho việc gửi mật khẩu tài khoản trong mỗi lần truy cập. Tuy nhiên, token không chỉ khác nhau ở chuỗi ký tự. Điều quan trọng là **token đại diện cho danh tính nào** và **được phép làm gì**.

Bốn loại token thường gặp trong GitLab:

- **Job token (`CI_JOB_TOKEN`):** token ngắn hạn do GitLab cấp cho một job đang chạy. Nó đại diện cho ngữ cảnh của job và chỉ truy cập được những tài nguyên, API hoặc project được GitLab cho phép.
- **Deploy token:** thông tin xác thực dành cho hoạt động triển khai hoặc tích hợp máy móc, có thể được giới hạn ở project hoặc group. Nó có username và token riêng, cùng các scope như đọc repository, registry hoặc package registry.
- **Project access token:** token gắn với một project, được GitLab tạo cùng một bot user có quyền ở project đó. Token có role và scope được chọn khi tạo.
- **Personal access token (PAT):** token gắn với một người dùng GitLab. Nó sử dụng quyền mà người dùng đó có trong các project và phạm vi API được token cho phép.

Tên gọi “project token” trong giao tiếp thường chỉ **Project Access Token**. Hãy dùng tên đầy đủ này khi trao đổi để phân biệt với deploy token cũng có thể được tạo ở phạm vi project.

## 2. Bảng so sánh nhanh

| Tiêu chí | Job token | Deploy token | Project access token | Personal access token |
|---|---|---|---|---|
| Danh tính đại diện | Job CI/CD hiện tại | Một danh tính triển khai không gắn với user cá nhân | Bot user của project | Người dùng GitLab |
| Phạm vi | Job và các tài nguyên được GitLab cho phép | Project hoặc group nơi token được tạo | Project | Những project mà user có quyền truy cập |
| Vòng đời | Ngắn hạn, gắn với thời gian chạy job | Có thời hạn hoặc không thời hạn tùy cấu hình tạo token và chính sách | Có thời hạn; được quản lý ở cấp project | Có thời hạn; được quản lý theo tài khoản người dùng |
| Quyền | Tập quyền được GitLab hỗ trợ cho job token; có thể bị giới hạn thêm theo project | Scope đọc/ghi repository, registry hoặc package registry | Role của bot user kết hợp với scope token | Quyền của user kết hợp với scope token |
| API | Chỉ các endpoint được hỗ trợ cho job token | Không dùng như token xác thực GitLab API thông thường | Có thể gọi API theo scope và role | Có thể gọi API theo scope và quyền user |
| Phù hợp | Tác vụ CI/CD ngắn hạn, trao đổi giữa project được cho phép | Pull/push image hoặc package, đọc repository cho hệ thống triển khai | Automation cần API và danh tính riêng của một project | Tác vụ cá nhân hoặc tích hợp cần hành động dưới danh tính user |
| Rủi ro chính | Cấp quyền cross-project quá rộng hoặc để mã không tin cậy sử dụng token | Cấp scope ghi hoặc dùng token chung quá nhiều nơi | Bot user có role quá cao hoặc token tồn tại lâu | Token có thể truy cập nhiều project theo quyền user |

Không có một loại token phù hợp cho mọi tác vụ. Ví dụ, job chỉ cần tải package từ project khác thường không cần token cá nhân có quyền truy cập toàn bộ các project của người tạo token.

## 3. Job token: CI_JOB_TOKEN

GitLab tự tạo biến predefined `CI_JOB_TOKEN` khi một job bắt đầu. Job dùng token này để truy cập một số tài nguyên GitLab trong phạm vi được hỗ trợ. Token chỉ có hiệu lực trong vòng đời job và được thu hồi sau khi job kết thúc.

Job token có mức truy cập gắn với người dùng đã kích hoạt pipeline, nhưng chỉ được dùng cho ít tài nguyên hơn personal access token. Vì vậy, một user có quyền trong project không đồng nghĩa job token của user đó gọi được mọi endpoint API.

Điểm quan trọng của job token:

- Không cần tạo thủ công trong Settings > CI/CD > Variables.
- Không cần lưu một giá trị token lâu dài trong repository.
- Quyền truy cập bị giới hạn ở các chức năng và endpoint GitLab hỗ trợ job token.
- Truy cập project khác có thể cần project đích thêm project nguồn vào job token allowlist và cấu hình quyền tương ứng.
- Quyền của người khởi chạy pipeline và thiết lập bảo vệ của project vẫn có ảnh hưởng đến những tài nguyên job được phép sử dụng.

### Dùng job token trong job

Ví dụ gọi một endpoint API có hỗ trợ job token:

```yaml
list_project_releases:
  image: curlimages/curl:8.12.1
  script:
    - |
      curl --fail --silent --show-error \
        --header "JOB-TOKEN: $CI_JOB_TOKEN" \
        "$CI_API_V4_URL/projects/$CI_PROJECT_ID/releases"
```

Header `JOB-TOKEN` là cách truyền token cho những endpoint GitLab API chấp nhận job token. Ví dụ trên dùng `GET /projects/:id/releases`, endpoint thuộc Releases API được hỗ trợ. Không phải endpoint nào cũng hỗ trợ loại token này. Hãy kiểm tra tài liệu endpoint trước khi dùng; nếu endpoint không hỗ trợ job token, chọn loại token phù hợp với tác vụ và giới hạn quyền.

### Truy cập project khác

Một tình huống phổ biến là project ứng dụng cần đọc repository hoặc package từ project thư viện nội bộ. Job token của project nguồn không mặc nhiên truy cập được mọi project khác.

Quy trình thường gồm:

1. Xác định project đang chạy job (project nguồn).
2. Xác định project chứa repository hoặc package (project đích).
3. Trong project đích, cấu hình job token allowlist để cho phép project hoặc group nguồn.
4. Cấp quyền cần thiết cho user khởi chạy pipeline theo chính sách project đích.
5. Chỉ gọi endpoint hoặc tài nguyên mà job token được hỗ trợ.

Allowlist xác định project nào được phép yêu cầu truy cập bằng job token. Nó không biến job token thành token toàn quyền; endpoint và quyền của user vẫn được kiểm tra.

### Khi nào nên dùng?

Dùng `CI_JOB_TOKEN` khi một tác vụ phát sinh trong pipeline và GitLab hỗ trợ đúng thao tác đó. Đây thường là lựa chọn phù hợp để đọc package, truy cập artifact hoặc tương tác với project khác theo allowlist.

Không lưu `CI_JOB_TOKEN` vào một biến dài hạn để dùng ngoài job. Nếu một hệ thống bên ngoài cần credentials ổn định qua nhiều lần chạy, hãy tạo danh tính riêng phù hợp thay vì cố kéo dài vòng đời job token.

## 4. Deploy token: credentials dành cho tích hợp và triển khai

Deploy token được thiết kế cho các hệ thống hoặc công việc tự động cần xác thực với GitLab mà không dùng danh tính của một người dùng cụ thể. Token có username và giá trị bí mật riêng. Nó có thể được tạo ở phạm vi project hoặc group, tùy nhu cầu chia sẻ.

Các scope thường gặp:

| Scope | Quyền chính |
|---|---|
| `read_repository` | Đọc repository qua Git over HTTPS |
| `read_registry` | Tải image từ Container Registry |
| `write_registry` | Đẩy image lên Container Registry; deploy token cần cả scope `read_registry` và `write_registry` để push image |
| `read_package_registry` | Tải package từ Package Registry |
| `write_package_registry` | Đẩy package lên Package Registry |

Deploy token không cung cấp quyền gọi GitLab API như project access token hoặc PAT. Nó phù hợp với giao thức và tài nguyên mà các scope của deploy token hỗ trợ.

### Ví dụ đăng nhập Container Registry

Giả sử project đã tạo deploy token với scope `read_registry`, lưu username và token vào CI/CD variables `DEPLOY_USER` và `DEPLOY_TOKEN`:

```yaml
pull_base_image:
  image: docker:27-cli
  script:
    - echo "$DEPLOY_TOKEN" | docker login "$CI_REGISTRY" --username "$DEPLOY_USER" --password-stdin
    - docker pull "$CI_REGISTRY_IMAGE/base:stable"
```

Lệnh `--password-stdin` giúp tránh đặt token trực tiếp trong đối số dòng lệnh. Không in giá trị biến ra log. Nếu job cần đẩy image, deploy token phải có scope ghi phù hợp; chỉ cấp quyền ghi cho job thực sự cần xuất bản image.

Runner của ví dụ cần có Docker daemon mà Docker CLI có thể kết nối, chẳng hạn Docker executor với cấu hình phù hợp hoặc Docker-in-Docker theo chính sách của tổ chức.

### Khi nào nên dùng?

Deploy token phù hợp khi một máy chủ triển khai, runner hoặc hệ thống khác cần tải repository, image hoặc package theo một tập quyền xác định. Ví dụ:

- Máy chủ staging chỉ cần pull image đã phát hành.
- Một hệ thống build bên ngoài cần đọc package nội bộ.
- Một project cần cung cấp quyền đọc repository cho công cụ đồng bộ.

Không chọn deploy token nếu công việc cần gọi API quản trị project hoặc thao tác trên nhiều tài nguyên GitLab ngoài các scope được hỗ trợ.

## 5. Project access token: danh tính bot của một project

Project access token được tạo trong project và gắn với một bot user do GitLab quản lý. Bot user có role được chọn trong project; token có scope xác định những chức năng mà token được phép sử dụng.

Điều này tạo ra hai lớp quyền:

- **Role:** mức quyền của bot user trong project, chẳng hạn Guest, Reporter, Developer hoặc Maintainer, tùy tác vụ và chính sách.
- **Scope:** nhóm chức năng mà token được phép sử dụng, ví dụ `read_api`, `api`, `read_repository`, `write_repository`, `read_registry` hoặc `write_registry` nếu loại token và phiên bản hỗ trợ.

Quyền thực tế là phần giao giữa quyền của bot user và scope của token. Scope rộng không tự nâng role của bot user; role cao cũng không làm token có những scope chưa được cấp.

### Ví dụ gọi API bằng project access token

Giả sử project đã tạo token có scope `read_api`, role phù hợp và lưu giá trị vào biến `PROJECT_ACCESS_TOKEN`:

```yaml
read_project_metadata:
  image: curlimages/curl:8.12.1
  script:
    - |
      curl --fail --silent --show-error \
        --header "PRIVATE-TOKEN: $PROJECT_ACCESS_TOKEN" \
        "$CI_API_V4_URL/projects/$CI_PROJECT_ID"
```

Project access token thường phù hợp với automation thuộc sở hữu của một project: bot cập nhật metadata, tạo hoặc quản lý tài nguyên trong phạm vi project theo API và quyền được cấp.

### Khi nào nên dùng?

Dùng project access token khi automation cần:

- Danh tính bot ổn định, không gắn với nhân viên cụ thể.
- Gọi GitLab API bằng scope phù hợp.
- Thực hiện thao tác trong một project xác định.
- Có thể quản lý, luân chuyển và thu hồi token tại project đó khi quy trình thay đổi.

Không cấp role Maintainer chỉ vì một script cần gọi API đọc. Hãy chọn role thấp nhất đủ cho tác vụ và scope hẹp nhất có thể.

## 6. Personal access token: token gắn với người dùng

Personal access token (PAT) được tạo từ tài khoản của một người dùng GitLab. Token sử dụng quyền của người dùng đó trên những project mà người dùng có quyền truy cập, đồng thời bị giới hạn bởi scope đã chọn.

Ví dụ, một script chạy trên máy cá nhân cần đọc dữ liệu API có thể dùng PAT với scope đọc API. Tuy nhiên, nếu script được dùng chung trong pipeline hoặc chạy trên máy chủ của nhóm, PAT cá nhân có thể tạo ra phụ thuộc không phù hợp:

- Khi nhân viên đổi vai trò hoặc rời tổ chức, quyền của token có thể thay đổi hoặc bị thu hồi.
- Token có thể truy cập nhiều project hơn mức script cần.
- Khó xác định automation nào đang sử dụng token nếu token được chia sẻ.
- Hành động có thể được ghi nhận dưới danh tính cá nhân, làm giảm khả năng phân tách trách nhiệm.

### Ví dụ gọi API bằng PAT

```sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $PERSONAL_ACCESS_TOKEN" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID"
```

Header `PRIVATE-TOKEN` cũng được dùng với project access token, nhưng danh tính đại diện khác nhau. Không thể kết luận loại token chỉ từ header; cần xem token được tạo từ tài khoản user hay từ project.

PAT có scope rộng như `api` có thể cho phép nhiều thao tác đọc/ghi API. Hãy ưu tiên scope hẹp hơn như `read_api` nếu chỉ cần đọc. Nếu PAT dùng cho Git over HTTPS, chọn scope repository tương ứng và chỉ cấp quyền phù hợp với thao tác cần thực hiện.

### Khi nào nên dùng?

PAT phù hợp với công việc thực sự cần danh tính của người dùng, chẳng hạn script cá nhân hoặc tích hợp do một người quản lý. Với automation chạy dài hạn hoặc được nhiều thành viên cùng vận hành, hãy cân nhắc project access token hoặc deploy token để danh tính và phạm vi không phụ thuộc tài khoản cá nhân.

## 7. Role và scope là hai khái niệm khác nhau

Một lỗi thiết kế thường gặp là chọn scope rộng rồi cho rằng token có thể làm mọi việc, hoặc chọn role cao mà quên rằng token vẫn cần scope phù hợp.

- **Role** xác định quyền của một thành viên hoặc bot user trong project/group.
- **Scope** xác định loại thao tác token được phép thực hiện.
- **Phạm vi token** xác định token gắn với user, project, group hay job.
- **Allowlist và chính sách bảo vệ** có thể bổ sung điều kiện cho một số loại truy cập, đặc biệt là job token và protected resources.

Ví dụ, project access token có role Developer nhưng chỉ có scope `read_api` sẽ không thực hiện được thao tác API ghi cần quyền cao hơn. Ngược lại, token có scope `api` nhưng bot user chỉ có role Guest cũng không tự có quyền Maintainer.

Với deploy token, quyền không được mô hình hóa bằng role thành viên project như project access token. Deploy token dùng các scope riêng như đọc repository hoặc registry. Với job token, quyền được giới hạn theo tập chức năng GitLab hỗ trợ, quyền người khởi chạy và cấu hình job token của project.

## 8. Chọn token theo tác vụ

Bảng sau giúp xác định loại token phù hợp trước khi thêm biến vào pipeline:

| Tác vụ | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Job đọc artifact hoặc package được hỗ trợ trong cùng project | `CI_JOB_TOKEN` | Token ngắn hạn, không cần lưu secret dài hạn |
| Job đọc tài nguyên project khác | `CI_JOB_TOKEN` nếu endpoint được hỗ trợ và project đích allowlist; nếu không, chọn token hẹp hơn | Quyền cross-project được kiểm soát |
| Máy chủ staging chỉ pull image | Deploy token với `read_registry` | Danh tính triển khai riêng, scope đọc |
| Máy build bên ngoài tải package | Deploy token với `read_package_registry` | Phù hợp truy cập package registry |
| Bot cần gọi API trong một project | Project access token | Danh tính bot và quyền gắn với project |
| Script cá nhân cần gọi API theo quyền người dùng | PAT với scope tối thiểu | Hành động gắn với tài khoản cá nhân |
| Pipeline cần tạo tài nguyên API trong project | Project access token nếu API hỗ trợ; `CI_JOB_TOKEN` nếu endpoint cho phép | Tránh phụ thuộc PAT cá nhân |

Không nên lưu nhiều loại token cho cùng một tác vụ nếu một loại token đã đáp ứng yêu cầu. Mỗi secret bổ sung đều làm tăng công việc quản lý và số nơi có thể bị lộ.

## 9. Lưu trữ, bảo vệ và luân chuyển token trong CI/CD

Các token dài hạn như deploy token, project access token và PAT phải được lưu như secrets. Không commit token vào `.gitlab-ci.yml`, Dockerfile, script, file `.env` hoặc log.

Trong GitLab, có thể quản lý biến ở **Settings > CI/CD > Variables**. Khi tạo biến:

- Đặt tên thể hiện mục đích, ví dụ `PROJECT_ACCESS_TOKEN`, `DEPLOY_USER`, `DEPLOY_TOKEN`.
- Chọn Masked hoặc Masked and hidden nếu phù hợp với điều kiện của GitLab.
- Dùng Protected nếu token chỉ được phép xuất hiện trong pipeline chạy trên protected branch hoặc tag.
- Đặt Environment scope nếu token chỉ phục vụ một môi trường.
- Chọn loại biến phù hợp; file-type variable hữu ích khi công cụ cần đường dẫn tới file credentials.
- Hạn chế quyền người có thể sửa `.gitlab-ci.yml` hoặc thay đổi biến CI/CD, vì người có quyền sửa job có thể viết script để gửi secret ra ngoài.

Masked variable chỉ giúp che một số giá trị trong log theo quy tắc của GitLab; nó không ngăn mã độc đọc biến và gửi dữ liệu tới máy chủ khác. Protected variable cũng chỉ có tác dụng trong những ngữ cảnh được bảo vệ và cấu hình đúng. Không xem hai thuộc tính này là ranh giới bảo mật thay cho kiểm soát mã nguồn và runner.

### Luân chuyển và thu hồi

Một quy trình quản lý token nên có các bước:

1. Ghi nhận chủ sở hữu, mục đích, phạm vi và nơi sử dụng token.
2. Đặt ngày hết hạn theo chính sách và thời gian cần thiết.
3. Tạo token mới với scope tối thiểu trước khi token cũ hết hạn.
4. Cập nhật secret ở nơi sử dụng và xác minh pipeline hoặc hệ thống triển khai hoạt động.
5. Thu hồi token cũ sau khi xác nhận chuyển đổi.
6. Kiểm tra log, lịch sử thay đổi và các job liên quan nếu nghi ngờ token bị lộ.

Nếu token bị lộ, hãy thu hồi hoặc rotate ngay, xác định những tài nguyên token có thể truy cập và kiểm tra hoạt động đáng ngờ. Chỉ xóa dòng token khỏi repository không làm token đã bị lộ mất hiệu lực.

## 10. Ví dụ: dùng nhiều loại token trong một pipeline

Một pipeline có thể cần token khác nhau cho từng mục đích. Ví dụ, job kiểm tra metadata sử dụng `CI_JOB_TOKEN` nếu endpoint hỗ trợ; job tải image ở một môi trường triển khai có thể dùng deploy token. Không cần đưa token cá nhân vào pipeline nếu automation có thể dùng danh tính riêng của project.

```yaml
stages:
  - verify
  - package

list_project_releases:
  stage: verify
  image: curlimages/curl:8.12.1
  script:
    - |
      curl --fail --silent --show-error \
        --header "JOB-TOKEN: $CI_JOB_TOKEN" \
        "$CI_API_V4_URL/projects/$CI_PROJECT_ID/releases"

pull_release_base:
  stage: package
  image: docker:27-cli
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - echo "$DEPLOY_TOKEN" | docker login "$CI_REGISTRY" --username "$DEPLOY_USER" --password-stdin
    - docker pull "$CI_REGISTRY_IMAGE/base:stable"
```

Trong ví dụ:

- `list_project_releases` dùng token ngắn hạn của job để gọi endpoint Releases API được hỗ trợ cho `CI_JOB_TOKEN`.
- `pull_release_base` dùng deploy token có scope `read_registry`.
- `DEPLOY_USER` và `DEPLOY_TOKEN` được lưu trong GitLab CI/CD Variables, với phạm vi phù hợp.
- Không có token nào được in trực tiếp ra log.

Ví dụ minh họa hai kiểu xác thực; cần kiểm tra image, runner, endpoint và quyền thực tế của project trước khi sử dụng. Nếu job chỉ cần tải image từ registry cùng project và GitLab hỗ trợ xác thực bằng job token cho thao tác đó, có thể dùng `CI_JOB_TOKEN` thay deploy token để tránh quản lý một secret dài hạn.

## 11. Những nhầm lẫn thường gặp

- **Dùng PAT cho mọi automation.** PAT mang quyền của người dùng và có thể rộng hơn phạm vi cần thiết. Ưu tiên job token, deploy token hoặc project access token khi phù hợp.
- **Cho rằng deploy token gọi được mọi API.** Deploy token dành cho các scope repository, registry và package registry được hỗ trợ; nó không thay thế token API.
- **Cho rằng project access token là PAT của một project.** Project access token tạo bot user gắn với project; PAT gắn với người dùng.
- **Cho rằng scope rộng tự tạo quyền cao.** Scope và role là hai lớp khác nhau; token chỉ có thể thực hiện thao tác nằm trong cả hai phạm vi quyền.
- **Lưu `CI_JOB_TOKEN` như secret lâu dài.** Token này gắn với job và tự hết hiệu lực sau khi job kết thúc.
- **Cho rằng job token truy cập mọi project nội bộ.** Cross-project access phải đáp ứng allowlist, quyền người dùng và giới hạn endpoint.
- **Cho rằng masked variable chống được mã độc.** Mã chạy trong job có thể đọc secret được cấp cho nó; masking không ngăn việc gửi secret ra ngoài.
- **Không thu hồi token cũ sau khi rotate.** Token cũ vẫn có thể hoạt động cho tới khi hết hạn hoặc bị thu hồi.

Khi gặp lỗi xác thực, hãy kiểm tra lần lượt loại token, danh tính đại diện, phạm vi project/group, role, scope, thời hạn, trạng thái thu hồi, allowlist và endpoint có hỗ trợ loại token đó hay không. Thông báo `401` hoặc `403` chỉ cho biết yêu cầu không được xác thực hoặc không được phép; cần kiểm tra quyền cụ thể thay vì tự động cấp token rộng hơn.

## 12. Bài thực hành: chọn token đúng cho từng nhu cầu

Thực hiện trên project thử nghiệm, không sử dụng token production.

**Bước 1 — Dùng job token.**

Tạo job in `CI_PIPELINE_SOURCE` và gọi một endpoint GitLab API được tài liệu xác nhận hỗ trợ job token. Xác nhận job không cần lưu token riêng trong CI/CD Variables.

**Bước 2 — Kiểm tra quyền cross-project.**

Dùng job token từ project nguồn để truy cập tài nguyên thử nghiệm trong project đích. Thử khi project đích chưa có allowlist, sau đó thêm project nguồn vào allowlist và cấp quyền phù hợp. So sánh kết quả.

**Bước 3 — Tạo deploy token chỉ đọc.**

Tạo deploy token ở project thử nghiệm với scope đọc registry. Lưu username và token vào CI/CD Variables, sau đó đăng nhập và pull một image thử nghiệm. Xác nhận token không gọi được API quản trị project.

**Bước 4 — Tạo project access token.**

Tạo bot token với role và scope đọc API tối thiểu. Gọi endpoint đọc metadata project bằng header `PRIVATE-TOKEN`. Thử một thao tác ghi để quan sát giới hạn quyền; không nâng role hoặc scope nếu không cần cho bài học.

**Bước 5 — So sánh với PAT.**

Dùng tài khoản thử nghiệm được cấp quyền phù hợp để tạo PAT có scope đọc API. Gọi cùng endpoint và so sánh danh tính, phạm vi project mà token có thể truy cập với project access token.

**Bước 6 — Thử luân chuyển.**

Tạo token mới, cập nhật biến CI/CD trong môi trường thử nghiệm, xác nhận job hoạt động rồi thu hồi token cũ. Kiểm tra pipeline sau khi token cũ bị thu hồi.

Khi hoàn thành, người học cần giải thích được:

1. Vì sao `CI_JOB_TOKEN` phù hợp với một job ngắn hạn?
2. Vì sao deploy token có thể pull image nhưng không thay thế project access token khi gọi API?
3. Project access token khác PAT ở danh tính đại diện như thế nào?
4. Role và scope cùng quyết định quyền thực tế ra sao?
5. Khi nào job token cần project đích thêm allowlist?
6. Vì sao masked variable không bảo vệ được secret trước mã độc chạy trong job?

## 13. Kết luận

`CI_JOB_TOKEN` là credentials ngắn hạn cho job; deploy token phục vụ truy cập repository, registry và package theo scope; project access token tạo danh tính bot gắn với project để automation gọi API hoặc thao tác trong phạm vi được cấp; PAT gắn với tài khoản người dùng và có thể kế thừa phạm vi truy cập rộng hơn của người đó.

Hãy chọn token theo tác vụ, danh tính cần đại diện và tài nguyên cần truy cập. Dùng role và scope tối thiểu, giới hạn cross-project access, lưu token dài hạn trong CI/CD Variables hoặc secret manager, đặt thời hạn, rotate và thu hồi khi không còn cần thiết. Cách quản lý này giúp pipeline GitLab CI/CD thực hiện đúng quyền và giảm rủi ro khi thông tin xác thực bị lộ.

## Tài liệu tham khảo

- [GitLab Docs: CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
- [GitLab Docs: Deploy tokens](https://docs.gitlab.com/user/project/deploy_tokens/)
- [GitLab Docs: Project access tokens](https://docs.gitlab.com/user/project/settings/project_access_tokens/)
- [GitLab Docs: Personal access tokens](https://docs.gitlab.com/user/profile/personal_access_tokens/)
- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)

