# Multi-project pipeline cho quy trình liên repository

Một sản phẩm có thể được chia thành nhiều repository: frontend, backend, thư viện dùng chung, hạ tầng và bộ kiểm thử tích hợp. Mỗi repository có pipeline riêng để kiểm thử và phát hành phần việc của mình. Khi một thay đổi cần phối hợp nhiều repository, nhóm cần một cách khởi chạy pipeline ở project khác, truyền thông tin phiên bản và theo dõi kết quả của toàn bộ quy trình.

GitLab CI/CD hỗ trợ multi-project pipeline để một pipeline trong project nguồn kích hoạt pipeline ở project đích. Cơ chế này tạo quan hệ upstream/downstream giữa các project độc lập. Pipeline nguồn có thể điều phối các bước liên repository, còn mỗi project đích vẫn quản lý mã nguồn, runner, biến, secrets và quy tắc phát hành của chính nó.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Trong chương Pipeline phân cấp, người học sẽ dùng trigger:project để kết nối repository, kiểm soát ref và biến truyền sang downstream, chờ kết quả theo chính sách phù hợp, bàn giao đầu ra và bảo vệ quyền truy cập giữa các project.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích quan hệ upstream/downstream trong multi-project pipeline.
- Phân biệt multi-project pipeline với parent-child pipeline.
- Cấu hình bridge job bằng trigger:project để khởi chạy project đích.
- Chọn branch hoặc tag của downstream một cách có chủ đích.
- Dùng strategy mirror hoặc depend để kiểm soát việc chờ và truyền trạng thái.
- Truyền tham số cần thiết mà không làm lộ secrets hoặc ghi đè cấu hình ngoài ý muốn.
- Thiết kế cách bàn giao package, image và artifacts giữa repository.
- Kiểm soát quyền khởi chạy, protected refs và chu trình pipeline liên project.

## Multi-project pipeline là gì?

Multi-project pipeline là một pipeline downstream được khởi chạy từ một pipeline upstream ở project khác. Ví dụ, repository điều phối bản phát hành có thể kích hoạt pipeline của frontend và backend sau khi tích hợp nguồn đã hoàn tất. Mỗi downstream pipeline chạy trong project của nó, trên ref được chọn và theo cấu hình riêng của project đó.

Các thành phần chính:

- **Upstream project:** project chứa pipeline khởi tạo quy trình liên repository.
- **Downstream project:** project nhận yêu cầu và chạy pipeline của chính nó.
- **Trigger job (bridge job):** job khai báo project đích và ref cần chạy; GitLab hiển thị nó như cầu nối tới pipeline downstream.
- **Downstream pipeline:** pipeline mới được tạo trong project đích.
- **Pipeline graph:** giao diện GitLab thể hiện mối quan hệ giữa pipeline nguồn và pipeline được kích hoạt.

Sơ đồ luồng cơ bản:

~~~mermaid
flowchart TD
    A[Pipeline upstream: release coordinator] --> B[Bridge job: trigger frontend]
    A --> C[Bridge job: trigger backend]
    B --> D[Pipeline downstream: frontend]
    C --> E[Pipeline downstream: backend]
    D --> F[Frontend image/package]
    E --> G[Backend image/package]
    F --> H[Release integration]
    G --> H
~~~

Upstream có thể kích hoạt nhiều downstream pipeline độc lập. Nếu các bridge job nằm trong cùng một stage, chúng có thể khởi chạy song song. Các stage phía sau chỉ bắt đầu khi những bridge job trước đó đạt trạng thái cho phép theo cấu hình strategy.

## Multi-project và parent-child khác nhau thế nào?

Cả hai cơ chế đều tạo pipeline downstream, nhưng phạm vi sở hữu khác nhau:

| Tiêu chí | Parent-child pipeline | Multi-project pipeline |
|---|---|---|
| Vị trí cấu hình | Cùng project với pipeline cha | Project khác với pipeline nguồn |
| Repository | Dùng cùng repository | Mỗi project có repository riêng |
| Mã nguồn/ref | Thường dùng cùng commit/ref của pipeline cha | Dùng branch hoặc tag được chọn ở project đích |
| Mục đích | Chia pipeline lớn thành các phần nhỏ theo thư mục hoặc thành phần | Điều phối quy trình giữa các repository và nhóm sở hữu |
| Quyền truy cập | Theo quyền của project hiện tại | Cần quyền khởi chạy pipeline ở project đích |
| Cách khai báo | trigger:include | trigger:project |

Chọn parent-child khi các phần việc thuộc cùng một repository và cùng vòng đời mã nguồn. Chọn multi-project khi frontend, backend, hạ tầng hoặc thư viện được quản lý độc lập, có lịch phát hành và quyền truy cập riêng.

## Kích hoạt downstream bằng trigger:project

Một bridge job dùng từ khóa trigger và trường project để chỉ định project đích. Trường branch chọn ref mà downstream pipeline sẽ chạy:

~~~yaml
stages:
  - validate
  - components
  - release

validate_release:
  stage: validate
  script:
    - ./ci/validate-release.sh

trigger_frontend:
  stage: components
  trigger:
    project: acme/product/frontend
    branch: main

trigger_backend:
  stage: components
  trigger:
    project: acme/product/backend
    branch: main

release_summary:
  stage: release
  script:
    - ./ci/create-release-summary.sh
~~~

Trong ví dụ:

1. Pipeline upstream kiểm tra điều kiện phát hành.
2. Hai bridge job kích hoạt pipeline trong project frontend và backend trên branch main.
3. GitLab tạo downstream pipeline cho từng project.
4. Nếu không cấu hình strategy để chờ downstream, bridge job mặc định có thể hoàn tất sau khi downstream pipeline được tạo; stage tiếp theo không nhất thiết đợi toàn bộ downstream chạy xong.

Project có thể được chỉ định bằng đường dẫn đầy đủ như group/subgroup/project. Với GitLab instance khác, cần bảo đảm project path đúng và project đích có thể được truy cập theo quyền của người kích hoạt.

### Chọn ref downstream

Ref xác định phiên bản cấu hình và mã nguồn mà downstream pipeline sẽ chạy. Hãy chọn ref theo quy ước phát hành của repository đích:

- Dùng branch mặc định hoặc branch tích hợp khi kiểm thử liên tục.
- Dùng protected branch khi chỉ cho phép pipeline từ nhánh đã kiểm soát.
- Dùng tag phát hành khi cần tái lập phiên bản component hoặc dịch vụ.
- Dùng tên branch từ upstream chỉ khi repository đích bảo đảm có branch tương ứng.

Không giả định branch của upstream luôn tồn tại trong downstream. Ví dụ, branch feature/new-checkout ở repository điều phối có thể không tồn tại trong repository backend. Nếu cần thử nghiệm đồng bộ nhiều nhánh, hãy định nghĩa quy ước đặt tên và kiểm tra ref tồn tại trước khi trigger.

Đối với phát hành production, pin downstream vào tag hoặc ref phát hành đã được kiểm duyệt thường dễ tái lập hơn việc luôn chạy branch đang thay đổi. Nếu sử dụng tag, bảo vệ tag và giới hạn ai có thể tạo hoặc sửa ref phát hành theo chính sách project.

## Chờ downstream và truyền trạng thái

Bridge job có thể chỉ khởi chạy downstream hoặc chờ downstream hoàn tất. Chọn strategy phù hợp với ý nghĩa của pipeline upstream.

### Không chỉ định strategy

Khi không chỉ định strategy, bridge job có thể thành công ngay sau khi GitLab tạo downstream pipeline. Pipeline upstream có thể tiếp tục stage kế tiếp trong khi downstream vẫn đang chạy. Cách này phù hợp khi upstream chỉ phát lệnh khởi chạy và không cần kết quả downstream quyết định trạng thái của mình.

Không dùng hành vi này nếu stage release phía sau phải đợi mọi project hoàn tất kiểm thử hoặc triển khai.

### strategy: mirror

GitLab hỗ trợ strategy mirror từ phiên bản 18.2. Bridge job chờ downstream pipeline hoàn tất và phản ánh trạng thái của pipeline đó. Đây là lựa chọn nên cân nhắc khi upstream cần biểu diễn kết quả tổng thể của quy trình liên repository:

~~~yaml
trigger_frontend:
  stage: components
  trigger:
    project: acme/product/frontend
    branch: main
    strategy: mirror
~~~

Nếu downstream thất bại, bridge job phản ánh trạng thái thất bại và upstream không thể coi stage đó là thành công. Nếu downstream thành công, bridge job hoàn tất thành công. Trạng thái downstream được phản ánh trong pipeline graph để người xem lần theo project gây lỗi.

### strategy: depend

Strategy depend cũng chờ downstream hoàn tất và truyền kết quả về bridge job. Đây là lựa chọn tương thích với các cấu hình GitLab cũ hơn; tài liệu GitLab hiện khuyến nghị mirror khi phiên bản instance hỗ trợ. depend có một số khác biệt trong cách phản ánh trạng thái, đặc biệt với trạng thái manual, nên không nên coi hai strategy hoàn toàn giống nhau.

~~~yaml
trigger_backend:
  stage: components
  trigger:
    project: acme/product/backend
    branch: main
    strategy: depend
~~~

Kiểm tra phiên bản GitLab của instance trước khi dùng mirror. Nếu instance chưa hỗ trợ mirror, dùng depend theo tài liệu phiên bản đó và kiểm thử cách pipeline xử lý job manual, skipped và failed.

## Điều phối nhiều project trong một pipeline

Một pipeline điều phối có thể kích hoạt nhiều downstream song song rồi chỉ chạy bước tổng hợp khi tất cả bridge job đạt yêu cầu:

~~~yaml
stages:
  - validate
  - components
  - integration

validate_release:
  stage: validate
  script:
    - ./ci/validate-release.sh

trigger_frontend:
  stage: components
  variables:
    UPSTREAM_PROJECT_PATH: "$CI_PROJECT_PATH"
    UPSTREAM_PIPELINE_ID: "$CI_PIPELINE_ID"
    RELEASE_VERSION: "$CI_COMMIT_TAG"
  trigger:
    project: acme/product/frontend
    branch: main
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
  rules:
    - if: '$CI_COMMIT_TAG'
    - when: never

trigger_backend:
  stage: components
  variables:
    UPSTREAM_PROJECT_PATH: "$CI_PROJECT_PATH"
    UPSTREAM_PIPELINE_ID: "$CI_PIPELINE_ID"
    RELEASE_VERSION: "$CI_COMMIT_TAG"
  trigger:
    project: acme/product/backend
    branch: main
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
  rules:
    - if: '$CI_COMMIT_TAG'
    - when: never

integration_check:
  stage: integration
  script:
    - ./ci/check-release-components.sh "$RELEASE_VERSION"
~~~

Hai bridge job nằm trong cùng stage nên có thể chạy đồng thời. Với strategy mirror, mỗi bridge job chờ downstream tương ứng hoàn tất. Stage integration chỉ được thực hiện sau khi các bridge job trong stage components hoàn tất thành công theo quy tắc pipeline.

Ví dụ giới hạn trigger vào tag giúp tránh việc mọi lần push branch đều khởi chạy quy trình phát hành. Trong dự án thực tế, cần bổ sung điều kiện tag hợp lệ, protected tag và quy tắc workflow phù hợp. Đừng chỉ dựa vào tên tag do người dùng tự đặt để cấp quyền production.

## Truyền biến và tham số sang downstream

Downstream pipeline có thể cần biết phiên bản phát hành, project nguồn hoặc pipeline upstream để ghi log và lấy package. Có thể khai báo biến trong bridge job:

~~~yaml
trigger_service:
  stage: components
  variables:
    UPSTREAM_PROJECT_PATH: "$CI_PROJECT_PATH"
    UPSTREAM_PIPELINE_URL: "$CI_PIPELINE_URL"
    RELEASE_VERSION: "$CI_COMMIT_TAG"
  trigger:
    project: acme/product/service
    branch: main
    strategy: mirror
~~~

Các biến khai báo cho bridge job có thể được chuyển sang downstream như pipeline variables. Dùng tiền tố rõ ràng như UPSTREAM_ hoặc RELEASE_ để tránh trùng tên với biến riêng của project đích.

### Điều khiển forward

Trường forward xác định loại biến upstream nào được chuyển tiếp:

~~~yaml
trigger_service:
  stage: components
  variables:
    RELEASE_VERSION: "$CI_COMMIT_TAG"
  trigger:
    project: acme/product/service
    branch: main
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
~~~

- yaml_variables điều khiển việc chuyển tiếp các biến được định nghĩa trong cấu hình YAML upstream.
- pipeline_variables điều khiển việc chuyển tiếp các pipeline variables được cung cấp khi tạo pipeline upstream, ví dụ từ giao diện, API hoặc schedule.
- Có thể tắt loại biến không cần thiết để tránh đưa tham số ngoài dự kiến sang project đích.

Các biến được forward có thể có độ ưu tiên cao và ghi đè biến cùng tên trong downstream. Vì vậy:

- Dùng tên biến có namespace, không dùng tên chung như ENV, TOKEN hoặc VERSION nếu project đích đã dùng.
- Chỉ truyền các tham số cần thiết cho hợp đồng downstream.
- Không forward toàn bộ pipeline variables nếu upstream nhận dữ liệu từ người dùng hoặc nguồn không tin cậy.
- Không truyền mật khẩu, private key hoặc token dài hạn bằng trigger variables.
- Để downstream tự lấy secrets từ CI/CD settings, secret manager hoặc OIDC theo danh tính của chính job downstream.

Nếu downstream cần một giá trị bắt buộc, hãy mô tả rõ tên biến, kiểu và ý nghĩa trong hợp đồng giữa hai project. Kiểm tra merged configuration và log để xác nhận biến được nhận đúng mà không lộ nội dung bí mật.

## Bàn giao package và artifacts giữa repository

Multi-project pipeline không tự động chia sẻ workspace hoặc toàn bộ artifacts giữa hai project. Mỗi job chạy trong workspace riêng của project và pipeline tương ứng. Vì vậy, hãy thiết kế một cơ chế bàn giao rõ ràng.

Các lựa chọn thường dùng:

| Cơ chế | Khi phù hợp | Lưu ý |
|---|---|---|
| Container Registry | Bàn giao container image | Dùng tag bất biến hoặc digest; downstream kéo đúng image |
| Package Registry | Bàn giao package hoặc thư viện đã build | Dùng version rõ ràng và quyền đọc/ghi phù hợp |
| Generic package hoặc object storage | Bàn giao file build, manifest hoặc bundle | Định danh theo release version và kiểm tra checksum |
| Job artifacts qua API hoặc cơ chế needs:project phù hợp | Lấy file do job của project khác tạo | Xác định rõ project, ref, job và chính sách quyền; không giả định tự động dùng đúng pipeline hiện tại |

Với phát hành liên repository, nên xuất package/image có version hoặc digest bất biến. Upstream truyền định danh đó cho downstream; downstream tải đúng đầu ra, kiểm tra checksum hoặc chữ ký rồi tiếp tục triển khai.

Tránh chỉ truyền tên branch rồi để downstream tự tải latest vì nội dung branch có thể thay đổi giữa hai lần chạy. Một release manifest có thể ghi:

~~~yaml
release:
  version: "2.4.0"
  frontend_image: "registry.example.com/acme/frontend@sha256:..."
  backend_image: "registry.example.com/acme/backend@sha256:..."
  source_pipeline: "https://gitlab.example.com/acme/release/-/pipelines/12345"
~~~

Manifest cần được tạo từ đầu ra đã kiểm thử và lưu trong nơi có quyền truy cập phù hợp. Không đưa credentials vào manifest.

### Dùng needs:project khi cần artifact từ project khác

GitLab hỗ trợ needs:project để job lấy artifacts từ job của project khác theo ref được chỉ định, khi cấu hình và quyền truy cập cho phép. Cơ chế này lấy artifacts từ pipeline thành công mới nhất phù hợp với project/ref/job; nó không chờ pipeline upstream hiện tại hoàn tất. Vì vậy, nếu cần đúng artifact của một lần phát hành cụ thể, hãy dùng version bất biến hoặc cơ chế định danh chính xác thay vì giả định latest luôn thuộc pipeline vừa trigger.

Trước khi dùng, kiểm tra quyền đọc artifacts, job name, ref và project path. Nếu downstream cần gọi API hoặc tải artifacts bằng CI_JOB_TOKEN, cấu hình job token permissions/allowlist của project đích theo yêu cầu; chỉ cấp quyền cần thiết.

## Quyền truy cập và bảo vệ project đích

Multi-project pipeline là một hành động liên project, nên quyền của người kích hoạt và chính sách của project đích đều quan trọng. Downstream pipeline chạy theo quyền của người đã kích hoạt pipeline upstream. Người đó phải có quyền khởi chạy pipeline trong project đích; protected branch, protected tag, protected variables và environment approvals vẫn áp dụng theo cấu hình project đích.

Trước khi kết nối hai project, hãy xác nhận:

- Người hoặc tài khoản khởi chạy upstream có quyền tạo pipeline ở downstream.
- Project đích cho phép ref được chọn và ref đó không bị hạn chế ngoài dự kiến.
- Protected variables chỉ được cấp trên ref được bảo vệ.
- Runner gắn với project đích có quyền và network access cần thiết.
- Job token allowlist chỉ được mở rộng nếu downstream thật sự cần gọi API hoặc đọc tài nguyên project nguồn.
- Người dùng không thể dùng một pipeline ít tin cậy để kích hoạt deploy job có quyền production.

Không nhúng personal access token hoặc pipeline trigger token vào .gitlab-ci.yml. Với trigger:project, dùng bridge job và cơ chế quyền GitLab sẵn có. Nếu có yêu cầu tích hợp ngoài GitLab qua API, hãy quản lý token riêng trong secret store, giới hạn scope và thời hạn.

## Điều phối phát hành an toàn

Một pipeline điều phối tốt cần xác định rõ thứ tự và điều kiện:

1. Kiểm tra phiên bản phát hành và trạng thái repository nguồn.
2. Xác định ref hoặc version cụ thể của từng project đích.
3. Kích hoạt downstream với tham số có namespace.
4. Chờ kết quả nếu phát hành phụ thuộc vào kiểm thử hoặc build của downstream.
5. Thu thập package/image theo digest hoặc version bất biến.
6. Kiểm tra tương thích và manifest của các thành phần.
7. Chỉ chạy bước phát hành hoặc triển khai khi mọi downstream bắt buộc đã thành công.
8. Ghi lại pipeline URL, commit, package version và image digest để audit.

Nếu một downstream không bắt buộc, thể hiện rõ bằng rules hoặc allow_failure theo thiết kế. Không để lỗi một thành phần tùy chọn vô tình chặn toàn bộ release; cũng không đánh dấu release thành công khi thành phần bắt buộc chưa hoàn tất.

## Tránh vòng lặp và kích hoạt ngoài ý muốn

Một project có thể kích hoạt project khác; nếu downstream lại trigger ngược upstream mà không có điều kiện dừng, hệ thống có thể tạo vòng lặp pipeline. Ví dụ:

~~~text
Project A -> Project B -> Project A -> Project B -> ...
~~~

Để tránh:

- Xác định một project điều phối hoặc một hướng phụ thuộc rõ ràng.
- Không để downstream tự trigger upstream cho cùng một sự kiện phát hành.
- Dùng rules theo pipeline source, ref và biến điều phối để ngăn kích hoạt lặp.
- Truyền một correlation ID hoặc release version để nhận diện cùng một đợt điều phối.
- Kiểm tra pipeline graph khi thêm một kết nối mới.
- Không dùng biến do người dùng tùy ý nhập làm cơ chế duy nhất để bỏ qua kiểm soát.

Ngoài vòng lặp, một thay đổi trong project thư viện có thể kích hoạt nhiều consumer. Cần kiểm soát số lượng pipeline, giới hạn concurrency và quy tắc phát hành để tránh tải quá mức lên Runner hoặc registry.

## Theo dõi và xử lý lỗi downstream

Khi downstream pipeline không được tạo, kiểm tra project path, ref, quyền của người kích hoạt và chính sách project đích. Khi downstream được tạo nhưng thất bại, mở bridge job trong pipeline upstream rồi theo liên kết đến project và job downstream.

Các tình huống thường gặp:

- **Bridge job không tạo được pipeline:** project path sai, ref không tồn tại hoặc người kích hoạt thiếu quyền.
- **Downstream bị chặn bởi workflow/rules:** cấu hình project đích không cho phép loại pipeline hoặc ref đó.
- **Downstream pipeline thành công nhưng upstream đã tiếp tục:** bridge job không dùng strategy chờ.
- **Downstream thất bại nhưng upstream vẫn xanh:** kiểm tra strategy và cách pipeline nguồn xử lý trạng thái bridge job.
- **Biến không có ở downstream:** kiểm tra khai báo job variables, forward và tên biến.
- **Downstream dùng sai package:** kiểm tra version/digest được truyền, ref và nguồn artifacts.
- **Job token bị từ chối:** kiểm tra allowlist, quyền đọc tài nguyên và chính sách token của project nguồn/đích.

Khi dùng strategy mirror, trạng thái downstream được phản ánh trong bridge job. Khi dùng depend, kiểm tra các trường hợp manual/skipped theo phiên bản GitLab. Khi không dùng strategy, upstream chỉ biết downstream đã được tạo; muốn theo dõi kết quả cần một cơ chế riêng.

## Ví dụ hoàn chỉnh: release coordinator

Giả sử project acme/release điều phối phát hành frontend và backend. Hai project đích có branch release và nhận biến RELEASE_VERSION. Pipeline điều phối:

~~~yaml
stages:
  - validate
  - downstream
  - finalize

validate_tag:
  stage: validate
  rules:
    - if: '$CI_COMMIT_TAG'
    - when: never
  script:
    - ./ci/validate-version.sh "$CI_COMMIT_TAG"

frontend_release:
  stage: downstream
  variables:
    RELEASE_VERSION: "$CI_COMMIT_TAG"
    UPSTREAM_PROJECT_PATH: "$CI_PROJECT_PATH"
    UPSTREAM_PIPELINE_URL: "$CI_PIPELINE_URL"
  trigger:
    project: acme/product/frontend
    branch: release
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
  rules:
    - if: '$CI_COMMIT_TAG'
    - when: never

backend_release:
  stage: downstream
  variables:
    RELEASE_VERSION: "$CI_COMMIT_TAG"
    UPSTREAM_PROJECT_PATH: "$CI_PROJECT_PATH"
    UPSTREAM_PIPELINE_URL: "$CI_PIPELINE_URL"
  trigger:
    project: acme/product/backend
    branch: release
    strategy: mirror
    forward:
      yaml_variables: true
      pipeline_variables: false
  rules:
    - if: '$CI_COMMIT_TAG'
    - when: never

finalize_release:
  stage: finalize
  rules:
    - if: '$CI_COMMIT_TAG'
    - when: never
  script:
    - ./ci/verify-release-manifest.sh "$CI_COMMIT_TAG"
    - ./ci/publish-release-record.sh "$CI_COMMIT_TAG"
~~~

Trong mỗi project đích, pipeline có thể kiểm tra biến được truyền và thực hiện phát hành:

~~~yaml
stages:
  - validate
  - build
  - publish

validate_release_input:
  stage: validate
  script:
    - test -n "$RELEASE_VERSION"
    - test -n "$UPSTREAM_PROJECT_PATH"
    - ./ci/validate-release-input.sh "$RELEASE_VERSION"

build_image:
  stage: build
  needs:
    - validate_release_input
  script:
    - ./ci/build-image.sh "$RELEASE_VERSION"

publish_image:
  stage: publish
  needs:
    - build_image
  script:
    - ./ci/publish-image.sh "$RELEASE_VERSION"
~~~

Đây là mẫu minh họa: các script và branch cần tồn tại trong repository thực tế. Project đích vẫn phải có credentials riêng để push image; upstream chỉ truyền phiên bản và thông tin truy vết. Protected tag ở project release và quyền khởi chạy downstream phải được cấu hình phù hợp.

## Ghi nhớ

- Multi-project pipeline dùng bridge job với trigger:project để khởi chạy pipeline ở repository khác.
- Downstream chạy trên ref của project đích; branch của upstream không tự động tồn tại trong project đích.
- Parent-child phù hợp khi chia pipeline trong cùng project; multi-project phù hợp khi phối hợp repository độc lập.
- Không có strategy thì bridge job có thể hoàn tất sau khi downstream được tạo; dùng mirror hoặc depend nếu upstream cần chờ.
- mirror được hỗ trợ từ GitLab 18.2 và là lựa chọn khuyến nghị khi cần phản ánh trạng thái downstream.
- Chỉ forward biến cần thiết, dùng tên có namespace và không truyền secrets bằng trigger variables.
- Workspace và artifacts không tự động chia sẻ giữa project; dùng registry, package hoặc cơ chế artifact có định danh rõ.
- Quyền của người kích hoạt, protected refs, variables và Runner ở project đích quyết định downstream có thể chạy và làm gì.
- Thiết kế hướng phụ thuộc một chiều, tránh vòng lặp pipeline và lưu thông tin truy vết cho mỗi release.

## Câu hỏi tự kiểm tra

1. Multi-project pipeline khác parent-child pipeline ở repository và quyền truy cập như thế nào?
2. Một bridge job dùng trigger:project nhưng không khai báo strategy sẽ có hành vi chờ downstream ra sao?
3. Khi nào nên dùng strategy mirror và cần lưu ý gì với GitLab instance cũ hơn?
4. Vì sao không nên forward toàn bộ pipeline variables hoặc secrets sang downstream?
5. Nếu downstream cần package do upstream tạo, vì sao nên truyền version hoặc digest bất biến thay vì chỉ truyền tên branch?
6. Một pipeline A trigger B và B trigger lại A. Những cách nào giúp ngăn vòng lặp?

