# CI_JOB_TOKEN: phạm vi quyền và thời hạn theo vòng đời job

Mỗi job đang chạy trong GitLab CI/CD có thể sử dụng một thông tin xác thực ngắn hạn mang tên **CI_JOB_TOKEN**. GitLab tự tạo token này ngay trước khi job thực thi và đưa nó vào môi trường dưới dạng predefined variable. Token cho phép job thực hiện một số thao tác được GitLab hỗ trợ, chẳng hạn đọc repository, tải artifact hoặc truy cập package registry mà không cần lưu một personal access token dài hạn trong project.

CI_JOB_TOKEN có quyền bị giới hạn theo cả hai phía: người khởi chạy pipeline phải có quyền thực hiện thao tác, và project đích phải cho phép project nguồn sử dụng job token khi truy cập tài nguyên chéo project. Token chỉ có hiệu lực trong lúc job chạy. Hiểu hai giới hạn này giúp thiết kế pipeline dùng đúng quyền và tránh biến token ngắn hạn thành một bí mật dài hạn khó kiểm soát.

## 1. CI_JOB_TOKEN được cấp khi nào?

Khi một job sắp bắt đầu, GitLab tạo một token riêng và cung cấp cho job qua biến predefined **CI_JOB_TOKEN**. Token hợp lệ trong thời gian job đang chạy. Khi job kết thúc, quyền truy cập của token bị thu hồi và token không thể tiếp tục sử dụng.

Vòng đời có thể hình dung như sau:

~~~mermaid
flowchart TD
    A["Job được xếp hàng"] --> B["Runner bắt đầu thực thi job"]
    B --> C["GitLab cấp CI_JOB_TOKEN riêng cho job"]
    C --> D["Script dùng token để gọi tài nguyên được phép"]
    D --> E{"Job còn đang chạy?"}
    E -->|Có| D
    E -->|Không: hoàn tất, thất bại hoặc bị hủy| F["GitLab thu hồi quyền của token"]
    F --> G["Token không còn dùng được"]
~~~

Một số hệ quả cần nhớ:

- Token không phải giá trị cố định của project hoặc pipeline; mỗi lần thực thi job nhận token riêng.
- Job đang chờ Runner chưa ở giai đoạn thực thi để dùng token.
- Job thủ công chỉ nhận token khi người dùng bắt đầu chạy job.
- Job được retry thực thi lại và nhận token của lần chạy đó; không nên lưu token từ lần trước để dùng lại.
- Job trong pipeline downstream cũng dùng token do GitLab cấp cho chính job đó khi nó chạy.
- Sau khi job kết thúc, lưu token vào artifact, cache, log hoặc file cấu hình không kéo dài thời hạn của token.

CI_JOB_TOKEN là credential dành cho một lần chạy job. Nếu một tác vụ cần truy cập GitLab sau khi job kết thúc, hãy thiết kế tác vụ đó chạy trong một job khác hoặc dùng cơ chế danh tính phù hợp với thời gian và quyền cần thiết.

## 2. Token đại diện cho ai và có quyền gì?

CI_JOB_TOKEN nhận mức truy cập tương ứng với người khởi chạy pipeline, nhưng chỉ truy cập được một tập tài nguyên GitLab nhỏ hơn personal access token. Người khởi chạy có thể là người push commit, người bấm chạy manual job hoặc chủ sở hữu của pipeline schedule. Người đó phải có role và quyền cần thiết đối với tài nguyên được yêu cầu.

Điều này có nghĩa CI_JOB_TOKEN không phải tài khoản dịch vụ có quyền cố định. Hai pipeline chạy cùng một commit nhưng được khởi chạy bởi hai người có vai trò khác nhau có thể nhận kết quả truy cập khác nhau.

| Tình huống | Danh tính ảnh hưởng đến quyền |
|---|---|
| Pipeline được tạo sau khi push commit | Người thực hiện hành động push |
| Người dùng bấm chạy manual job | Người kích hoạt job thủ công |
| Pipeline chạy theo schedule | Chủ sở hữu của schedule |
| Job gọi tài nguyên của project khác | Danh tính khởi chạy job, kết hợp với chính sách job token của project đích |

Ví dụ, một job gọi API để đọc danh sách merge request của project khác. Dù project nguồn đã được thêm vào allowlist của project đích, yêu cầu vẫn có thể bị từ chối nếu người khởi chạy không có quyền đọc merge request ở project đích.

Vì vậy, hãy kiểm tra cả project nguồn, project đích và người khởi chạy khi xử lý lỗi 401 hoặc 403. Chỉ nhìn vào nội dung token không đủ để xác định quyền thực tế.

## 3. Phạm vi thao tác được hỗ trợ

CI_JOB_TOKEN chỉ dùng được với các tính năng và endpoint mà GitLab cho phép. Một số nhóm tài nguyên thường gặp gồm:

| Tài nguyên | Ví dụ sử dụng |
|---|---|
| Repository | Clone repository riêng tư hoặc đọc một số endpoint repository được hỗ trợ. |
| Job artifacts | Tải artifact của job khác khi endpoint và quyền cho phép. |
| Package registry | Tải hoặc truy cập package qua các registry được hỗ trợ. |
| Container registry | Xác thực với registry gắn với project của job thông qua CI_REGISTRY_PASSWORD. |
| Releases và deployments | Truy cập một số API releases, deployments và environments được hỗ trợ. |
| Merge requests và commits | Đọc một số endpoint để lấy thông tin phục vụ pipeline. |

CI_JOB_TOKEN không thay thế personal access token cho mọi API. GitLab duy trì danh sách endpoint được hỗ trợ; endpoint không có trong danh sách không tự động trở nên khả dụng chỉ vì người khởi chạy có quyền Maintainer. Token cũng không dùng để xác thực yêu cầu GraphQL.

Khi cần gọi REST API, dùng header **JOB-TOKEN**:

~~~yaml
inspect_repository:
  stage: test
  image: curlimages/curl:8.12.1
  script:
    - |
      set -eu
      curl --fail --silent --show-error \
        --header "JOB-TOKEN: $CI_JOB_TOKEN" \
        "$CI_API_V4_URL/projects/$CI_PROJECT_ID/repository/branches"
~~~

Ví dụ đọc danh sách branch của project hiện tại. Endpoint phải nằm trong danh sách được hỗ trợ và người khởi chạy cần quyền đọc tương ứng. Không gửi token qua query string vì URL thường được lưu trong log proxy, lịch sử hoặc hệ thống quan sát; header JOB-TOKEN là phương thức được khuyến nghị.

Đối với Git clone qua HTTPS, GitLab hỗ trợ dùng username **gitlab-ci-token** và CI_JOB_TOKEN làm password:

~~~sh
git clone https://gitlab-ci-token:$CI_JOB_TOKEN@gitlab.example.com/group/project.git
~~~

Chỉ clone repository cần thiết và tránh bật shell tracing khi lệnh có chứa token. GitLab che token trong log job, nhưng việc che log không bảo vệ token khỏi script độc hại hoặc tiến trình khác có thể đọc môi trường của job.

## 4. Quyền truy cập trong cùng project và project khác

Trong cùng project, job token có thể dùng các tính năng được GitLab hỗ trợ, với điều kiện người khởi chạy có quyền thực hiện thao tác.

Khi truy cập project khác, cần xét thêm **CI/CD job token allowlist** của project đích. Allowlist là danh sách project hoặc group được phép dùng token từ pipeline của họ để xác thực với project đích.

Ví dụ:

~~~text
Project A: shared-library
  - Lưu package dùng chung
  - Là project đích, sở hữu tài nguyên cần đọc
  - Allowlist có Project B

Project B: checkout-service
  - Chạy pipeline
  - Job dùng CI_JOB_TOKEN để tải package từ Project A
  - Là project nguồn được thêm vào allowlist của Project A
~~~

Allowlist được cấu hình ở **project đích**, nơi lưu tài nguyên cần bảo vệ. Nếu Project B cần đọc package từ Project A, hãy thêm Project B vào allowlist của Project A. Đưa Project A vào allowlist của Project B sẽ không cấp quyền cho hướng truy cập đó.

Theo mặc định, allowlist của project chỉ bao gồm chính project đó. Khi cần truy cập chéo project, người có quyền Maintainer hoặc Owner ở project đích có thể mở **Settings > CI/CD > Job token permissions**, tìm phần **CI/CD job token allowlist** và thêm project hoặc group nguồn.

Thêm project hoặc group vào allowlist chỉ cho phép project nguồn được dùng job token để yêu cầu truy cập. Nó không cấp thêm role cho người khởi chạy pipeline. Người đó vẫn phải là thành viên project đích và có quyền cần thiết cho thao tác.

Với project public hoặc internal, một số tài nguyên công khai có thể truy cập bằng job token từ project không nằm trong allowlist, tùy cài đặt visibility của tài nguyên. Quản trị viên GitLab Self-Managed cũng có thể áp dụng chính sách bắt buộc giới hạn allowlist cho toàn instance.

## 5. Giới hạn quyền bằng fine-grained permissions

Allowlist xác định project hoặc group nào được phép gửi job token đến project đích. Với các endpoint REST API được hỗ trợ, GitLab còn cung cấp **fine-grained permissions** để giới hạn cụ thể tài nguyên và thao tác mà token được phép thực hiện.

Fine-grained permissions được đưa vào thử nghiệm ở GitLab 17.10, chuyển sang beta ở 18.0 và Generally Available từ GitLab 18.3. Khi project bật tính năng này, người quản trị có thể thêm project hoặc group vào allowlist rồi chọn các quyền API được cấp.

Ví dụ, nếu Project B chỉ cần tải package từ Project A, hãy cấp quyền đọc package phù hợp như **READ_PACKAGES** khi endpoint đó được hỗ trợ. Không cấp quyền quản trị package, repository hoặc deployment nếu job không cần các thao tác đó.

Quy trình cấu hình ở project đích:

1. Mở **Settings > CI/CD**.
2. Mở phần **Job token permissions**.
3. Trong **CI/CD job token allowlist**, chọn **Add**.
4. Chọn project hoặc group nguồn cần truy cập.
5. Nếu fine-grained permissions được bật, chọn quyền API cần thiết cho project/group đó.
6. Lưu thay đổi và kiểm tra lại bằng một job thử nghiệm có đúng danh tính người khởi chạy.

Fine-grained permissions chỉ áp dụng cho các REST API endpoint nằm trong danh sách GitLab hỗ trợ. Với tính năng không có fine-grained permission tương ứng, hãy xem tài liệu endpoint và chính sách job token hiện hành trước khi thiết kế pipeline.

## 6. Sử dụng token cho package và artifact

Một trường hợp phổ biến là job trong project dịch vụ cần tải package được tạo bởi project thư viện dùng chung. Job có thể gọi package registry bằng CI_JOB_TOKEN:

~~~yaml
download_shared_package:
  stage: test
  image: curlimages/curl:8.12.1
  variables:
    PACKAGE_PROJECT_ID: "2468"
  script:
    - |
      set -eu
      curl --fail --silent --show-error \
        --header "JOB-TOKEN: $CI_JOB_TOKEN" \
        "$CI_API_V4_URL/projects/$PACKAGE_PROJECT_ID/packages"
~~~

Project chứa package là project đích. Hãy thêm project chạy pipeline vào allowlist của project package, xác nhận người khởi chạy có quyền đọc package và kiểm tra endpoint được hỗ trợ. Nếu fine-grained permissions đang bật, cấp quyền đọc package phù hợp.

Đối với artifact, job có thể tải artifact của job khác bằng endpoint được GitLab cho phép. Hãy xác định đúng project, job hoặc ref và dùng header JOB-TOKEN. Token không mở quyền tải mọi artifact trong instance; project đích, visibility, allowlist và quyền của người khởi chạy vẫn được áp dụng.

Không lưu CI_JOB_TOKEN vào file dotenv để truyền cho job sau. Job sau sẽ nhận token mới của chính nó. Nếu cần truyền dữ liệu giữa job, hãy truyền artifact hoặc metadata; để mỗi job dùng token riêng khi cần xác thực.

## 7. Git push bằng CI_JOB_TOKEN

Theo mặc định, CI_JOB_TOKEN không được phép push commit vào repository. Project có thể bật tùy chọn **Allow Git push requests to the repository** trong phần Job token permissions. Với luồng push trong cùng project, token phải được tạo từ pipeline chạy trong chính project đó; quyền của token vẫn phụ thuộc người khởi chạy. Trường hợp push từ project khác cần bật thêm tùy chọn cross-project push và đáp ứng các điều kiện allowlist riêng.

Khi push thành công bằng CI_JOB_TOKEN, GitLab không kích hoạt pipeline CI/CD mới trong project đích. Hành vi này cần được tính đến nếu pipeline phát hành dựa vào một commit mới để khởi chạy quy trình tiếp theo.

GitLab cũng hỗ trợ cấu hình cross-project push trong các phiên bản có tính năng tương ứng. Trường hợp này cần các thiết lập riêng ở project đích, allowlist và quyền ghi repository cho project nguồn. Chỉ bật khi quy trình thực sự cần, vì một pipeline bị xâm nhập có thể dùng quyền ghi để thay đổi mã nguồn của project khác.

## 8. Token không phải secret dài hạn

CI_JOB_TOKEN có thời hạn ngắn nhưng vẫn là credential có thể bị lạm dụng trong lúc job chạy. GitLab che token trong log job và chỉ cấp quyền khi job đang thực thi; các biện pháp này giảm rủi ro nhưng không ngăn được mã độc đọc biến rồi gửi token ra ngoài.

Áp dụng các nguyên tắc sau:

- Không in token, không bật trace khi xử lý token và không đưa token vào URL nếu có thể dùng header.
- Không ghi token vào artifact, cache, dotenv report, file log hoặc commit.
- Không truyền token sang hệ thống bên ngoài nếu hệ thống đó không cần quyền truy cập GitLab.
- Giới hạn thời gian job và quyền của người khởi chạy.
- Dùng Runner tách biệt cho mã nguồn không tin cậy; tránh shell executor dùng chung máy và Docker privileged trên máy Runner tái sử dụng.
- Giới hạn allowlist vào đúng project cần truy cập, ưu tiên project cụ thể thay vì group rộng nếu chỉ một project cần quyền.
- Bật fine-grained permissions và cấp quyền tối thiểu khi endpoint hỗ trợ.
- Theo dõi job token authentication log để biết project nào đã dùng token truy cập project đích.

Nếu token bị lộ, kết thúc job đang giữ token và xử lý nguyên nhân khiến token bị lộ. Sau khi job kết thúc, token không còn hợp lệ; tuy nhiên, hãy kiểm tra log, Runner và tài nguyên đã bị truy cập trong thời gian token còn hiệu lực.

## 9. Theo dõi việc sử dụng job token

GitLab cung cấp **job token authentication log** ở project đích để theo dõi project khác đã dùng CI_JOB_TOKEN xác thực với project đó. Tính năng log này được giới thiệu từ GitLab 17.6.

Để xem log:

1. Mở project đích.
2. Vào **Settings > CI/CD**.
3. Mở **Job token permissions**.
4. Tìm phần **Authentication log**.
5. Xem danh sách project đã truy cập hoặc tải CSV để kiểm tra đầy đủ.

Log giúp xác định nguồn truy cập chéo project và phát hiện project không còn nhu cầu sử dụng token. Định kỳ rà soát allowlist, xóa project đã ngừng sử dụng và kiểm tra quyền của người khởi chạy pipeline.

## 10. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| API trả 401 Unauthorized | Token không còn hiệu lực, job đã kết thúc hoặc header xác thực sai. | Gọi API trong lúc job đang chạy và dùng header JOB-TOKEN. |
| API trả 403 Forbidden | Người khởi chạy thiếu quyền, project nguồn không nằm trong allowlist hoặc endpoint không hỗ trợ job token. | Kiểm tra danh tính người khởi chạy, quyền trên project đích, allowlist và danh sách endpoint. |
| Project nguồn đã có trong allowlist nhưng vẫn bị từ chối | Allowlist không cấp role cho người dùng; người khởi chạy không có quyền thao tác. | Cấp đúng quyền thành viên ở project đích và kiểm tra fine-grained permissions nếu bật. |
| Job tải được package nhưng không đọc được API khác | Job token chỉ hỗ trợ một tập endpoint nhất định. | Kiểm tra endpoint có hỗ trợ CI_JOB_TOKEN và quyền fine-grained tương ứng. |
| Job sau không dùng được token của job trước | Token chỉ hợp lệ trong vòng đời job đã tạo ra nó. | Job sau sử dụng CI_JOB_TOKEN riêng được cấp khi bắt đầu. |
| Pipeline schedule có quyền khác pipeline push | Danh tính chủ schedule khác người push commit. | Kiểm tra chủ sở hữu schedule và quyền của tài khoản đó. |
| Job không truy cập được tài nguyên internal | Người khởi chạy là external user hoặc không phải thành viên project đích. | Kiểm tra tư cách thành viên và chính sách visibility của project đích. |
| GraphQL trả lỗi xác thực | CI_JOB_TOKEN không dùng để xác thực GraphQL request. | Dùng REST API endpoint được hỗ trợ hoặc cơ chế xác thực khác phù hợp. |

Khi điều tra, hãy ghi lại project nguồn, project đích, job ID, pipeline source, người khởi chạy, endpoint, trạng thái allowlist và mã HTTP. Không đưa token thật vào ticket hoặc log chẩn đoán.

## 11. Bài thực hành

Tạo hai project thử nghiệm:

1. Project A chứa một package hoặc repository riêng tư dùng chung.
2. Project B chạy pipeline và cần đọc tài nguyên từ Project A.

Thực hiện các bước:

1. Tạo job trong Project B và dùng CI_JOB_TOKEN với header JOB-TOKEN để gọi một REST API được hỗ trợ trong Project B.
2. Gọi cùng endpoint trên Project A và quan sát kết quả khi Project B chưa có trong allowlist.
3. Thêm Project B vào CI/CD job token allowlist của Project A.
4. Chạy lại job bằng một người dùng có quyền đọc ở Project A; xác nhận yêu cầu thành công.
5. Thử chạy pipeline bằng người dùng không có quyền cần thiết và so sánh kết quả.
6. Nếu project hỗ trợ fine-grained permissions, giới hạn quyền của Project B vào endpoint đọc package cần thiết rồi thử một endpoint khác để quan sát sự khác biệt.
7. Ghi lại thời điểm job bắt đầu và kết thúc; thử dùng token sau khi job kết thúc trong một môi trường kiểm thử an toàn và xác nhận token không còn được chấp nhận.
8. Mở Authentication log của Project A và xác định Project B trong danh sách nguồn truy cập.

Không thử nghiệm bằng token production hoặc tài nguyên có dữ liệu thật. Dùng project và package giả lập để quan sát hành vi quyền mà không tạo rủi ro cho hệ thống đang vận hành.

## 12. Tự kiểm tra

- [ ] Tôi biết GitLab tạo một CI_JOB_TOKEN riêng khi mỗi job bắt đầu thực thi.
- [ ] Tôi giải thích được vì sao token hết hiệu lực sau khi job kết thúc.
- [ ] Tôi hiểu quyền token phụ thuộc người khởi chạy và tập endpoint GitLab hỗ trợ.
- [ ] Tôi phân biệt được project nguồn và project đích khi truy cập chéo project.
- [ ] Tôi biết allowlist không tự cấp thêm quyền cho người khởi chạy.
- [ ] Tôi biết fine-grained permissions giới hạn endpoint REST API khi tính năng được bật.
- [ ] Tôi biết xác thực REST API bằng header JOB-TOKEN và hiểu GraphQL không được hỗ trợ.
- [ ] Tôi không lưu token vào artifact, cache, dotenv hoặc log.
- [ ] Tôi biết kiểm tra Authentication log và xử lý lỗi 401/403.

## Tài liệu tham khảo

- [GitLab Docs: CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
- [GitLab Docs: Fine-grained permissions for CI/CD job tokens](https://docs.gitlab.com/ci/jobs/fine_grained_permissions/)
- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab Docs: Job token authentication log](https://docs.gitlab.com/ci/jobs/ci_job_token/#job-token-authentication-log)
