# Quyền truy cập biến và runner khi merge request đến từ fork

Merge request (MR) từ một fork cho phép người đóng góp gửi thay đổi đến repository gốc mà không cần quyền ghi vào project đích. Tuy nhiên, pipeline của MR phải chạy mã do người đóng góp kiểm soát: file **.gitlab-ci.yml**, script build, Dockerfile, test và dependency đều có thể thay đổi. Vì vậy, quyền truy cập CI/CD variables và Runner cần được hiểu theo project nơi pipeline thực sự chạy.

GitLab có hai cách chạy pipeline cho MR từ fork. Mặc định, pipeline chạy trong project fork và dùng cấu hình, tài nguyên, biến của fork. Thành viên project gốc có thể chủ động chạy pipeline trong project đích; khi đó pipeline dùng cấu hình CI/CD từ nhánh của fork nhưng sử dụng tài nguyên, biến và quyền của người kích hoạt trong project gốc. Cách thứ hai hữu ích để xác nhận môi trường đích, nhưng có rủi ro đưa bí mật của project gốc vào mã chưa được tin cậy.

## 1. Fork, project nguồn và project đích

Fork là bản sao repository được tạo trong namespace khác. Khi người đóng góp tạo MR từ fork về project gốc, có ba đối tượng cần phân biệt:

| Đối tượng | Vai trò |
|---|---|
| Project nguồn (source project) | Project fork chứa branch và commit của người đóng góp. |
| Project đích (target/parent project) | Project gốc nhận MR và là nơi thay đổi sẽ được hợp nhất. |
| Project chạy pipeline | Project sở hữu pipeline, settings, CI/CD variables và tài nguyên Runner được dùng cho lần chạy đó. |

Project nguồn và project đích luôn mô tả hai đầu của MR. Project chạy pipeline có thể là project nguồn hoặc project đích, tùy cách pipeline được tạo.

~~~text
Người đóng góp
    |
    v
Fork: contributor/checkout-service
    |  branch: feature/payment
    |  .gitlab-ci.yml và mã nguồn do contributor kiểm soát
    |
    | Merge request
    v
Project gốc: platform/checkout-service
    |  target branch: main
    |
    +-- Pipeline mặc định: chạy trong fork
    |
    +-- Thành viên project gốc chọn Run pipeline:
        pipeline chạy trong project gốc nhưng dùng CI config của fork
~~~

Phân biệt đúng ba project context này giúp trả lời các câu hỏi quan trọng: biến nào có thể xuất hiện trong job, Runner nào nhận job và quyền API của job token được đánh giá theo danh tính nào.

## 2. Hành vi mặc định: pipeline chạy trong project fork

Khi MR từ fork được gửi đến project gốc, GitLab mặc định tạo pipeline trong project nguồn. Pipeline này:

- Chạy trong project fork, không chạy trong project đích.
- Dùng file **.gitlab-ci.yml** ở branch của fork.
- Dùng CI/CD settings và tài nguyên của fork.
- Dùng project CI/CD variables được cấu hình trong fork.
- Hiển thị nhãn fork trong danh sách pipeline của project gốc.

Do pipeline thuộc project fork, nó không tự nhận project CI/CD variables của project gốc. Đây là ranh giới quan trọng giúp contributor bên ngoài có thể chạy kiểm thử mà không mặc nhiên được đọc biến, token hoặc thông tin đăng nhập của upstream.

Ví dụ, project gốc có:

| Variable | Nơi khai báo | Giá trị minh họa |
|---|---|---|
| **REGISTRY_READ_TOKEN** | Project gốc | Token đọc registry riêng tư |
| **DEPLOY_PRODUCTION_KEY** | Project gốc, protected | Khóa triển khai production |
| **TEST_API_URL** | Project gốc | Endpoint kiểm thử nội bộ |

Khi pipeline chạy trong fork, các project variables trên không tự được cấp cho job. Nếu fork tự tạo variable cùng tên, job chỉ nhận giá trị được cấu hình trong phạm vi fork và các nguồn áp dụng cho pipeline đó.

Điều này không có nghĩa mã trong fork an toàn. Script của contributor vẫn có thể chạy lệnh tùy ý trong Runner mà fork được phép sử dụng. Nếu fork có CI/CD variables riêng, mã pipeline có thể đọc các biến đó. Hãy xem pipeline từ fork là mã không đáng tin cậy và giới hạn tài nguyên mà fork được phép dùng.

## 3. Chạy pipeline trong project gốc cho MR từ fork

Thành viên project gốc có thể chủ động khởi chạy pipeline của MR trong project đích. Pipeline khi đó:

- Được tạo và chạy trong project gốc.
- Vẫn sử dụng file CI/CD configuration trên branch của fork.
- Sử dụng CI/CD settings, tài nguyên, project variables và Runner của project gốc.
- Thực thi với quyền của thành viên project gốc đã kích hoạt pipeline.

Chế độ này giúp kiểm tra thay đổi trong môi trường Runner và cấu hình gần với pipeline sau khi merge. Tuy nhiên, **.gitlab-ci.yml** vẫn đến từ fork. Contributor có thể sửa file đó để chạy script đọc biến môi trường, truy cập file trong Runner hoặc gửi dữ liệu ra ngoài. Chỉ cần pipeline được chạy trong project gốc, các project variables sẵn có có thể trở thành mục tiêu của mã độc.

### Điều kiện để chạy trong project gốc

- **.gitlab-ci.yml** của project gốc phải được cấu hình để chạy merge request pipelines.
- Người kích hoạt phải là thành viên project gốc và có quyền chạy CI/CD pipeline; branch được bảo vệ có thể yêu cầu thêm quyền.
- Project fork phải hiển thị với người kích hoạt để tab Pipelines của MR xuất hiện.

Trong giao diện GitLab:

1. Mở MR trong project gốc.
2. Chọn tab **Pipelines**.
3. Chọn **Run pipeline**.
4. Đọc cảnh báo về việc chạy mã từ fork trong project gốc.
5. Chỉ chấp nhận và chạy khi đã review các thay đổi liên quan.

GitLab hiển thị cảnh báo trong luồng UI này để nhắc người review về rủi ro. Việc tạo pipeline qua API hoặc quick action **/rebase** không hiển thị cùng cảnh báo xác nhận; không dùng các cách đó để bỏ qua bước đánh giá an toàn.

### So sánh hai cách chạy

| Thuộc tính | Pipeline mặc định trong fork | Pipeline được kích hoạt trong project gốc |
|---|---|---|
| Project sở hữu pipeline | Fork/source project | Project gốc/target project |
| CI configuration | Branch của fork | Vẫn là branch của fork |
| Project CI/CD variables | Variables của fork | Variables của project gốc |
| CI/CD settings và tài nguyên | Fork | Project gốc |
| Runner | Runner được fork sử dụng | Runner được project gốc sử dụng |
| Danh tính thực thi | Người khởi chạy trong ngữ cảnh fork | Thành viên project gốc đã kích hoạt |
| Rủi ro chính | Mã fork tác động đến tài nguyên và biến của fork | Mã fork có thể tìm cách lấy bí mật hoặc lạm dụng Runner của project gốc |

Đừng nhầm việc pipeline chạy trong project gốc với việc CI configuration trở nên đáng tin cậy. Nguồn cấu hình vẫn là branch do contributor kiểm soát.

## 4. Biến nào có thể truy cập?

Phạm vi biến phụ thuộc project chạy pipeline:

| Loại biến | Pipeline mặc định trong fork | Pipeline chạy trong project gốc |
|---|---|---|
| Predefined variables | Có, theo ngữ cảnh fork | Có, theo ngữ cảnh project gốc và MR |
| Biến khai báo trong **.gitlab-ci.yml** của fork | Có | Có; cấu hình từ fork được dùng để tạo pipeline |
| Project variables của fork | Có nếu áp dụng với job | Không phải nguồn project variables của pipeline trong project gốc |
| Project variables của project gốc | Không | Có thể được cung cấp cho pipeline |
| Group/instance variables | Theo group/instance áp dụng cho fork | Theo group/instance áp dụng cho project gốc |
| Protected variables | Không nhận protected variables của project gốc | Vẫn chịu điều kiện riêng về protected resources; MR từ fork không đủ điều kiện của cơ chế protected MR pipelines |

GitLab ghi rõ rằng khi chạy MR pipeline của fork trong project gốc, các project variables của project gốc trở nên khả dụng cho pipeline. Vì pipeline vẫn chạy CI configuration từ fork, đây là một quyết định tin cậy có ảnh hưởng đến bí mật của project.

### Masked không có nghĩa là không thể bị lấy cắp

Thuộc tính **Masked** hoặc **Masked and hidden** giúp che giá trị khi GitLab ghi log theo các quy tắc masking. Nó không ngăn script đọc biến và gửi nội dung qua mạng. Ví dụ, mã độc có thể mã hóa biến trước khi in, gửi biến qua HTTP hoặc ghi vào artifact. Trong các trường hợp đó, masking không bảo vệ được bí mật.

Không đặt secret nhạy cảm trong biến YAML vì nội dung **.gitlab-ci.yml** được lưu cùng repository và có thể được contributor đọc. Dùng protected variables hoặc secret manager cho pipeline tin cậy, đồng thời giới hạn job được cấp quyền.

### Protected variables trong MR pipeline

GitLab có tùy chọn **Allow merge request pipelines to access protected variables and runners**, được giới thiệu từ GitLab 18.1. Khi bật, MR pipeline chỉ truy cập protected resources nếu đồng thời thỏa mãn:

1. Cả source branch và target branch đều là protected branches.
2. Người kích hoạt có quyền push hoặc merge vào target branch.
3. Source branch và target branch thuộc cùng một project.

MR từ fork không đáp ứng điều kiện cùng project, vì vậy không được truy cập protected variables và protected runners qua cơ chế này. Tùy chọn này không biến MR từ fork thành pipeline tin cậy.

Maintainer hoặc Owner có thể quản lý tùy chọn trong **Settings > CI/CD > Variables**, tại phần **Access protected resources in merge request pipelines**. Hãy giữ tùy chọn tắt nếu quy trình không có nhu cầu rõ ràng và không thể chứng minh các điều kiện bảo vệ đã được đáp ứng.

## 5. Runner nào thực thi job?

Runner là môi trường thực thi mã do pipeline khai báo. Quyền truy cập Runner gắn với project sở hữu pipeline và cấu hình Runner được áp dụng cho project đó.

### Pipeline mặc định trong fork

Job được xếp hàng theo Runner mà fork có thể sử dụng, ví dụ:

- Project Runner gắn với fork.
- Group Runner của namespace chứa fork, nếu được chia sẻ với project đó.
- Instance Runner được bật cho fork và phù hợp với tags của job.

Fork có thể không có Runner riêng, không được bật shared Runner hoặc không có Runner nào khớp tags. Khi đó job ở trạng thái pending cho đến khi có Runner phù hợp hoặc cấu hình được điều chỉnh.

### Pipeline chạy trong project gốc

Job dùng Runner và tài nguyên mà project gốc được phép sử dụng. Điều này có thể giúp kiểm tra trên Runner đã chuẩn hóa của tổ chức. Nhưng vì mã job vẫn đến từ fork, Runner của project gốc phải được bảo vệ khỏi mã không tin cậy.

Không cho pipeline từ fork chạy trên máy Runner dùng chung với deployment key, Docker socket, credential cloud hoặc workspace của project khác. Với Runner tự quản lý, một job có thể thực thi mã tùy ý; Runner không cô lập đúng cách có thể làm lộ dữ liệu của những job hoặc project khác.

### Protected runners

Protected Runner được cấu hình để chỉ nhận job từ protected refs theo chính sách Runner. Trong MR pipeline, việc sử dụng protected Runner chịu cùng điều kiện bảo vệ đã nêu: hai branch phải protected, người kích hoạt có quyền push/merge target và hai branch thuộc cùng project. MR từ fork không thể sử dụng protected runners thông qua cơ chế protected MR resources.

Nếu job không chạy được trên Runner dự kiến, hãy kiểm tra:

- Runner có được gán cho project sở hữu pipeline không?
- Runner có đang online và được phép chạy job không?
- Tags trong job có khớp tags của Runner không?
- Runner có được đánh dấu protected không?
- Pipeline đang chạy trong fork hay project gốc?
- Project hoặc group có bật Runner phù hợp không?

Không nên bỏ tags hoặc bỏ bảo vệ Runner chỉ để giải quyết trạng thái pending. Trước hết cần xác định project nào sở hữu pipeline và mức tin cậy của mã nguồn.

## 6. Xác định ngữ cảnh bằng predefined variables

Trong MR pipeline, GitLab cung cấp các biến mô tả project nguồn và project đích. Có thể dùng chúng để ghi nhận ngữ cảnh chạy mà không in secret:

~~~yaml
inspect_mr_context:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - printf 'Pipeline project: %s (%s)\n' "$CI_PROJECT_PATH" "$CI_PROJECT_ID"
    - printf 'MR source: %s (%s)\n' "$CI_MERGE_REQUEST_SOURCE_PROJECT_PATH" "$CI_MERGE_REQUEST_SOURCE_PROJECT_ID"
    - printf 'MR target: %s (%s)\n' "$CI_MERGE_REQUEST_TARGET_PROJECT_PATH" "$CI_MERGE_REQUEST_TARGET_PROJECT_ID"
    - printf 'Pipeline source: %s\n' "$CI_PIPELINE_SOURCE"
~~~

Các biến **CI_MERGE_REQUEST_SOURCE_PROJECT_ID** và **CI_MERGE_REQUEST_TARGET_PROJECT_ID** cho biết hai đầu của MR. **CI_PROJECT_ID** và **CI_PROJECT_PATH** mô tả project context đang sở hữu pipeline. Khi pipeline chạy mặc định trong fork, project context là fork; khi thành viên project gốc khởi chạy pipeline trong parent, project context là project gốc.

Có thể dùng phép so sánh source/target project ID để nhận diện MR chéo project:

~~~yaml
classify_mr:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - |
      if [ "$CI_MERGE_REQUEST_SOURCE_PROJECT_ID" != "$CI_MERGE_REQUEST_TARGET_PROJECT_ID" ]; then
        echo "Cross-project merge request"
      else
        echo "Merge request from a branch in the same project"
      fi
~~~

So sánh này giúp phân loại MR cùng project và MR từ fork. Nó không chứng minh mã nguồn đáng tin cậy, cũng không thay thế cài đặt quyền của GitLab. Không dùng điều kiện trong **.gitlab-ci.yml** như biện pháp duy nhất để bảo vệ secret, vì contributor có thể sửa chính file cấu hình đó.

## 7. Cấu hình merge request pipeline đúng cách

Để GitLab tạo MR pipeline, **.gitlab-ci.yml** của project cần có job **rules** hoặc **workflow:rules** khớp với **CI_PIPELINE_SOURCE == "merge_request_event"**. Điều kiện phải xuất hiện trực tiếp trong file **.gitlab-ci.yml** chính; chỉ đặt trong file được include không đáp ứng yêu cầu kích hoạt MR pipeline.

Ví dụ:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH'
    - if: '$CI_COMMIT_TAG'

stages:
  - verify

mr_checks:
  stage: verify
  script:
    - ./scripts/lint.sh
    - ./scripts/test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
~~~

Đây là cấu hình tối giản để chạy job kiểm tra trong MR pipeline và vẫn cho phép pipeline branch/tag. Trong repository thực tế, cần xem xét quy tắc tránh chạy đồng thời branch pipeline và MR pipeline cho cùng một lần push. Quan trọng hơn, không thêm các job triển khai production hoặc job có secret vào MR pipeline chỉ vì job kiểm thử đang chạy được.

Tách job theo mức tin cậy:

~~~yaml
stages:
  - verify
  - publish

mr_tests:
  stage: verify
  script:
    - ./scripts/test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'

publish_release:
  stage: publish
  script:
    - ./scripts/publish.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never
~~~

Job publish chỉ chạy trên default branch được bảo vệ hoặc protected tag. Quy tắc này giảm khả năng job phát hành chạy trong MR pipeline thông thường. Tuy vậy, cài đặt protected variables, protected Runner, quyền người dùng và review CI configuration vẫn là các lớp kiểm soát cần thiết; không xem **rules** là ranh giới bảo mật duy nhất.

## 8. Rủi ro khi chạy mã fork trong project gốc

Khi thành viên project gốc bấm **Run pipeline** cho MR từ fork, GitLab dùng CI configuration từ branch của fork nhưng cung cấp tài nguyên và biến của project gốc. Mã không tin cậy có thể khai thác sự kết hợp này theo nhiều cách:

- Sửa **script**, **before_script** hoặc **after_script** để đọc biến môi trường.
- Thay Dockerfile hoặc build tool để lấy credential trong lúc build.
- Thêm dependency có lifecycle script chạy khi cài đặt.
- Gửi token qua HTTP, DNS hoặc một kênh mạng khác.
- Ghi dữ liệu nhạy cảm vào artifact, cache hoặc log.
- Dùng quyền của người kích hoạt để gọi GitLab API hoặc truy cập tài nguyên được phép.
- Lạm dụng Runner tự quản lý để đọc file, socket, cache hoặc dữ liệu còn lại từ job khác nếu môi trường không được cô lập.

Trước khi chạy pipeline trong project gốc, review ít nhất:

1. **.gitlab-ci.yml** và mọi file include được thay đổi hoặc có thể bị thay đổi.
2. Shell script, Makefile, Dockerfile và build configuration.
3. Dependency manifest và lockfile, nhất là script tự chạy khi cài đặt.
4. Các lệnh có thể đọc environment, filesystem, Docker socket hoặc metadata service.
5. Job có quyền publish, deploy, truy cập cloud hoặc tạo downstream pipeline.

Nếu chưa thể xác minh mã nguồn, hãy để pipeline chạy trong fork với biến và Runner giới hạn, hoặc yêu cầu contributor cung cấp thêm bằng chứng kiểm thử. Chỉ dùng parent pipeline sau khi reviewer hiểu và chấp nhận rủi ro.

## 9. Giảm quyền và cô lập Runner

Một cấu hình an toàn nên phân chia môi trường theo mức tin cậy:

| Nhóm job | Mức tin cậy | Runner và quyền gợi ý |
|---|---|---|
| Lint, unit test từ fork | Không tin cậy | Runner dùng một lần hoặc được cô lập; không có secret; không có host socket hoặc quyền deploy. |
| Integration test cần dịch vụ nội bộ | Có điều kiện | Chỉ cấp endpoint và credential thử nghiệm; network allowlist; dữ liệu giả lập. |
| Build image để review | Có điều kiện | Runner cô lập, registry thử nghiệm riêng và token push giới hạn repository. |
| Publish release | Tin cậy | Protected branch/tag, protected Runner, quyền push tối thiểu và credential phát hành riêng. |
| Deploy production | Tin cậy cao | Protected environment, phê duyệt phù hợp, secrets manager và Runner chuyên biệt. |

Đối với Runner tự quản lý:

- Ưu tiên Runner ephemeral hoặc môi trường job bị hủy sau mỗi lần chạy.
- Không chia sẻ shell executor giữa project có mức tin cậy khác nhau.
- Không mount Docker socket của host vào job không tin cậy.
- Hạn chế privileged mode; chỉ bật cho job thực sự cần và trên Runner chuyên biệt.
- Không để credential cloud, SSH key hoặc file cấu hình production trên filesystem mà job có thể đọc.
- Xóa workspace, cache và dữ liệu tạm giữa các job theo chính sách Runner.
- Giới hạn egress network nếu job không cần truy cập Internet hoặc dịch vụ nội bộ.

Runner không phải một sandbox an toàn tuyệt đối. Quyền đọc/ghi trên host, executor, cache backend, network và cách dọn workspace quyết định mức cô lập thực tế.

## 10. Kiểm soát khả năng chạy pipeline fork trong project gốc

Nếu tổ chức không cho phép thành viên chạy pipeline của fork trong project gốc, có thể tắt khả năng này bằng Projects API qua thuộc tính **ci_allow_fork_pipelines_to_run_in_parent_project**.

Thiết lập này ngăn tạo pipeline mới cho MR từ fork trong project gốc. Pipeline đã được tạo trước khi tắt không bị ảnh hưởng; khi retry job cũ, job vẫn sử dụng context của pipeline ban đầu. Vì vậy, sau khi thay đổi chính sách, cần rà soát các pipeline cũ còn hoạt động và xử lý theo quy trình của project.

Việc tắt parent pipeline không ngăn pipeline mặc định chạy trong fork. Nó chỉ loại bỏ đường chạy mã fork với tài nguyên và biến của project gốc thông qua thao tác này.

## 11. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| MR từ fork không thấy biến của project gốc | Pipeline đang chạy trong fork theo mặc định. | Kiểm tra project sở hữu pipeline; không sao chép secret sang fork để khắc phục. |
| Job trong parent pipeline nhận biến của project gốc | Thành viên đã chạy pipeline trong project gốc; CI config vẫn lấy từ fork. | Xem lại việc chấp nhận cảnh báo và review cấu hình trước khi chạy. |
| Fork MR không dùng được protected variable | MR từ fork không đáp ứng điều kiện source/target cùng project. | Giữ protected resource riêng cho pipeline tin cậy; không hạ protection để làm job chạy. |
| Job pending dù project gốc có Runner | Pipeline thực tế chạy trong fork hoặc Runner không khớp tags/visibility. | Xác định project context, tags, trạng thái Runner và quyền chia sẻ. |
| Protected Runner không nhận MR job | Branch không được bảo vệ, người kích hoạt thiếu quyền hoặc MR đến từ fork. | Kiểm tra ba điều kiện protected MR resources; fork MR không đủ điều kiện. |
| Pipeline chạy trong parent bị từ chối | Người kích hoạt không phải thành viên hoặc không có quyền chạy pipeline. | Xác nhận membership, quyền pipeline và quyền với protected branch. |
| Không có cảnh báo khi chạy pipeline từ fork | Pipeline được tạo qua API hoặc quick action **/rebase**. | Không coi việc thiếu cảnh báo là dấu hiệu an toàn; review mã và kiểm soát API caller. |
| Pipeline hợp lệ nhưng job triển khai vẫn xuất hiện trong MR | **rules** của job cho phép nguồn pipeline không mong muốn hoặc config từ fork đã sửa rule. | Rà soát workflow/job rules và áp dụng bảo vệ bằng project settings, protected resources. |
| Tắt parent fork pipeline nhưng job cũ vẫn retry được | Pipeline đã được tạo trước khi setting bị tắt. | Xử lý pipeline cũ; setting chỉ áp dụng cho pipeline mới. |

Khi điều tra, ghi lại MR URL, source/target project ID, project sở hữu pipeline, pipeline source, người kích hoạt, Runner ID, job tags và tên biến liên quan. Không ghi giá trị secret vào log hoặc ticket.

## 12. Bài thực hành

Tạo một project gốc và một fork thử nghiệm không chứa dữ liệu thật. Thực hiện các nhiệm vụ:

1. Trong project gốc, tạo một CI/CD variable không nhạy cảm tên **PARENT_MARKER**.
2. Tạo fork và thêm job in **CI_PROJECT_PATH**, **CI_PROJECT_ID**, **CI_MERGE_REQUEST_SOURCE_PROJECT_PATH** và **CI_MERGE_REQUEST_TARGET_PROJECT_PATH**.
3. Tạo MR từ fork về project gốc và quan sát pipeline mặc định chạy trong project nào.
4. Xác nhận job không nhận **PARENT_MARKER** của project gốc khi pipeline chạy trong fork.
5. Tạo một variable thử nghiệm riêng trong fork và quan sát job nhận giá trị theo fork context.
6. Review file **.gitlab-ci.yml** trong MR. Chỉ khi hiểu các lệnh được chạy, một thành viên project gốc mới thử thao tác **Run pipeline** trong tab Pipelines.
7. Quan sát project sở hữu pipeline thay đổi sang project gốc và kiểm tra **CI_PROJECT_ID** cùng project variables trong context đó.
8. Không dùng secret thật trong thử nghiệm; tạo một variable marker không nhạy cảm để xác nhận ranh giới project.
9. Nếu có Runner tự quản lý, cấu hình một Runner thử nghiệm cô lập cho fork và một Runner tin cậy cho project gốc; so sánh Runner nào nhận job.
10. Bật protected branch cho source/target branch cùng project trong một MR nội bộ, kiểm tra điều kiện truy cập protected resources; sau đó so sánh với MR từ fork.
11. Tắt khả năng chạy fork pipeline trong parent qua Projects API ở project thử nghiệm và xác nhận thao tác tạo pipeline mới không còn khả dụng.

Ghi lại project context, biến có sẵn, Runner được chọn và người kích hoạt ở từng lần chạy. Không dùng production variables hoặc Runner đang phục vụ hệ thống thật.

## 13. Tự kiểm tra

- [ ] Tôi phân biệt được source project, target project và project sở hữu pipeline.
- [ ] Tôi hiểu pipeline mặc định của MR từ fork chạy trong fork và dùng biến/tài nguyên của fork.
- [ ] Tôi hiểu parent pipeline vẫn dùng CI configuration từ branch của fork.
- [ ] Tôi giải thích được vì sao chạy pipeline trong parent có thể làm lộ project variables.
- [ ] Tôi biết protected variables và protected runners có điều kiện riêng, và fork MR không truy cập được chúng.
- [ ] Tôi biết điều kiện của protected MR resources: hai branch protected, người kích hoạt có quyền push/merge target và hai branch cùng project.
- [ ] Tôi biết kiểm tra Runner theo project context, tags, protection và trạng thái.
- [ ] Tôi biết review **.gitlab-ci.yml**, script, Dockerfile và dependency trước khi chạy mã fork trong parent.
- [ ] Tôi không coi Masked là biện pháp ngăn script lấy cắp secret.
- [ ] Tôi biết giới hạn job deploy và publish vào protected refs cùng Runner tin cậy.
- [ ] Tôi biết cách ngăn tạo parent pipeline mới cho MR từ fork bằng Projects API.

## Tài liệu tham khảo

- [GitLab Docs: Merge request pipelines](https://docs.gitlab.com/ci/pipelines/merge_request_pipelines/)
- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)
- [GitLab Docs: Pipeline security](https://docs.gitlab.com/ci/pipeline_security/)
- [GitLab Docs: Configuring runners](https://docs.gitlab.com/ci/runners/configure_runners/)
- [GitLab Docs: Security for self-managed runners](https://docs.gitlab.com/runner/security/)
- [GitLab Docs: Projects API](https://docs.gitlab.com/api/projects/)
