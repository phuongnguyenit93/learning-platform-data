# Protected runner và ranh giới mã nguồn được phép thực thi

Bài học thuộc chương **Runner** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

GitLab Runner thực thi các lệnh được khai báo trong job. Vì pipeline có thể chạy mã do nhiều người đóng góp, nhóm cần kiểm soát mã nguồn nào được phép chạy trên runner có quyền truy cập mạng nội bộ, tài nguyên triển khai hoặc thông tin xác thực nhạy cảm. **Protected runner** là một cơ chế giới hạn runner chỉ nhận job từ ref được bảo vệ theo chính sách GitLab. Cơ chế này giúp tạo ranh giới giữa pipeline đáng tin cậy và pipeline đến từ nhánh hoặc nguồn chưa được tin cậy.

## 1. Vì sao cần protected runner?

Hãy hình dung một dự án có hai loại công việc:

- Job kiểm thử chạy trên mã từ nhánh feature hoặc merge request. Mã có thể do nhiều người đóng góp và cần được xem là đầu vào chưa tin cậy cho đến khi được review.
- Job phát hành production cần truy cập registry nội bộ, cluster production hoặc thông tin xác thực triển khai. Chỉ mã đã được chấp thuận và đưa vào ref được bảo vệ mới được phép thực hiện công việc này.

Nếu cả hai loại job có thể sử dụng cùng một runner đặc quyền, một thay đổi chưa được review có thể sửa `.gitlab-ci.yml` hoặc script để cố đọc biến CI/CD, gọi dịch vụ nội bộ hoặc tác động lên tài nguyên mà runner có quyền truy cập. Ngay cả khi người viết pipeline không chủ ý làm vậy, mã kiểm thử từ dependency hoặc script build cũng có thể bị khai thác.

Protected runner giúp giới hạn tập job được phép chạy trên runner đó. Nhóm có thể dành runner này cho các ref được bảo vệ, trong khi job từ nhánh thông thường dùng runner có phạm vi quyền thấp hơn.

## 2. Protected runner kiểm soát điều gì?

Khi bật tùy chọn **Protected** cho runner, GitLab giới hạn runner đó cho job chạy trên protected branch hoặc protected tag theo các quy tắc của phiên bản GitLab đang sử dụng. Một job từ nhánh feature chưa được bảo vệ sẽ không đủ điều kiện chạy trên protected runner chỉ vì `.gitlab-ci.yml` khai báo đúng tag của runner.

Protected runner kiểm soát khả năng job được phân công vào runner. Nó không tự kiểm tra nội dung script có an toàn hay không, không review mã nguồn, không thay thế quyền bảo vệ branch/tag và cũng không tự giới hạn mọi quyền mà job có sau khi đã được thực thi.

| Cơ chế | Câu hỏi mà cơ chế trả lời | Vai trò |
| --- | --- | --- |
| Protected branch | Ai được push hoặc merge vào nhánh? | Kiểm soát cách ref quan trọng được thay đổi. |
| Protected tag | Ai được tạo tag khớp mẫu được bảo vệ? | Kiểm soát ref phát hành dựa trên tag. |
| Protected runner | Job từ ref nào được phép sử dụng runner? | Giới hạn nơi mã pipeline được thực thi. |
| Protected CI/CD variable | Job trên ref nào được nhận biến được bảo vệ? | Hạn chế việc cung cấp secrets cho pipeline. |
| Protected environment | Ai được phép triển khai vào môi trường? | Kiểm soát quyền phát hành đến môi trường nhạy cảm. |

Các cơ chế này bổ sung cho nhau. Ví dụ, protected runner giới hạn nơi job có thể chạy, còn protected environment giới hạn ai có quyền triển khai vào production. Không nên coi một cơ chế đơn lẻ là toàn bộ chính sách bảo mật CI/CD.

## 3. Ranh giới tin cậy của mã nguồn

Khi thiết kế pipeline, hãy phân loại nguồn mã theo mức độ tin cậy và quyền mà job cần:

| Nguồn mã hoặc sự kiện | Mức độ tin cậy thường dùng | Cách bố trí runner và quyền |
| --- | --- | --- |
| Push lên nhánh feature chưa bảo vệ | Chưa được review đầy đủ | Dùng runner thông thường, quyền hạn chế, không cấp secrets production. |
| Merge request từ fork | Đầu vào bên ngoài project | Dùng runner cô lập, không cho truy cập secrets hoặc mạng nội bộ nhạy cảm. |
| Merge request trong cùng project | Phụ thuộc người đóng góp và chính sách review | Mặc định xử lý thận trọng; chỉ cho dùng tài nguyên được bảo vệ khi thỏa điều kiện bảo vệ và quyền của GitLab. |
| Push lên protected branch | Được kiểm soát bởi chính sách branch và quyền thành viên | Có thể đủ điều kiện dùng protected runner và protected variables. |
| Push tag phát hành được bảo vệ | Được kiểm soát bởi chính sách tag | Có thể dùng runner phát hành nếu tag và quyền tạo tag đáp ứng chính sách. |

Mã từ fork cần được xem là không tin cậy vì tác giả có thể kiểm soát nội dung commit và cấu hình pipeline trong fork. Nếu thành viên project chủ động chạy pipeline của merge request fork trong ngữ cảnh project đích, pipeline có thể sử dụng tài nguyên và cấu hình của project đích theo cách khác với pipeline chạy trong fork. Chỉ thực hiện điều này sau khi đã review mã và hiểu rõ quyền runner, biến và môi trường mà pipeline có thể nhận.

GitLab có các điều kiện riêng cho việc dùng protected resources trong merge request pipeline; các điều kiện này phụ thuộc phiên bản và cấu hình, chẳng hạn quan hệ giữa project nguồn/đích, trạng thái bảo vệ của hai nhánh và quyền của người chạy pipeline. Không giả định mọi merge request pipeline đều được hoặc đều không được dùng protected runner. Hãy kiểm tra tài liệu đúng phiên bản GitLab đang triển khai và thử với project mẫu trước khi bật quyền này.

## 4. Phân biệt runner scope, tag và thuộc tính Protected

Một runner có thể được đăng ký ở phạm vi instance, group hoặc project:

- **Instance runner** có thể được nhiều project sử dụng theo cấu hình instance. Đây là phạm vi rộng, nên cần kiểm soát tag, quyền và executor cẩn thận.
- **Group runner** được chia sẻ trong phạm vi group và các project được phép sử dụng.
- **Project runner** gắn với một project cụ thể, phù hợp khi job cần môi trường hoặc quyền riêng của project đó.

Runner tags dùng để chọn runner phù hợp với job. Nếu job khai báo nhiều tag, runner cần có đủ các tag tương ứng để nhận job. Tag như `linux`, `docker` hoặc `production-deploy` mô tả năng lực hoặc nhóm công việc; tag tự nó không phải ranh giới bảo mật. Một job không trở nên đáng tin cậy chỉ vì người viết YAML đặt tag tên `protected`.

Thuộc tính **Protected** mới là cài đặt giới hạn runner cho protected refs. Để runner phát hành có thể được chọn đúng cách, cần phối hợp cả ba yếu tố:

1. Runner có scope phù hợp, được bật Protected và có tag dành riêng cho công việc phát hành.
2. Job khai báo các tag khớp với runner.
3. Pipeline chạy trên protected branch hoặc protected tag đáp ứng chính sách của GitLab.

Nếu runner cho phép chạy job không có tag (*Run untagged jobs*), hãy xem xét tắt tùy chọn này với runner đặc quyền. Nếu không, job không tag có thể được xếp vào runner khi các điều kiện khác cho phép, làm giảm tính rõ ràng trong việc phân luồng công việc.

## 5. Cấu hình protected runner trong GitLab

Quy trình cấu hình tổng quát:

1. Chọn phạm vi runner phù hợp. Dùng project runner nếu runner chỉ phục vụ một project; dùng group hoặc instance runner khi có nhu cầu chia sẻ đã được quản trị.
2. Đăng ký runner và chọn executor phù hợp với yêu cầu cô lập. Không dùng quyền quản trị host hoặc mount nhạy cảm nếu job không cần.
3. Gắn các tag có ý nghĩa rõ ràng, ví dụ `linux-ci` cho runner kiểm thử và `linux-prod`, `production-deploy` cho runner phát hành.
4. Trong phần quản lý runner của project/group/instance, chỉnh sửa runner và bật **Protected**.
5. Với runner đặc quyền, cân nhắc tắt **Run untagged jobs** để mọi job cần runner phải khai báo tag rõ ràng.
6. Bảo vệ branch và tag phát hành. Chỉ cấp quyền push, merge hoặc tạo tag bảo vệ cho vai trò cần thiết.
7. Kiểm tra biến CI/CD nhạy cảm được đánh dấu **Protected** và chỉ có phạm vi cần thiết.
8. Thử một job trên nhánh feature và một job trên protected branch/tag để xác nhận runner được chọn đúng như chính sách.

Tên và vị trí menu có thể thay đổi theo phiên bản GitLab và phạm vi quản lý runner. Hãy tìm phần **Settings → CI/CD → Runners** trong project hoặc trang quản trị tương ứng, rồi kiểm tra thuộc tính Protected của runner.

## 6. Ví dụ: chỉ cho phép job phát hành trên protected ref

Giả sử project có runner phát hành với các tag `linux-prod` và `production-deploy`, đã được bật Protected. Runner kiểm thử thông thường dùng tag riêng `linux-ci`. Branch mặc định `main` và tag phát hành theo mẫu `v*` được bảo vệ. Job dưới đây chỉ xuất hiện cho push lên nhánh mặc định hoặc push tag phát hành được bảo vệ:

```yaml
stages:
  - test
  - deploy

unit_tests:
  stage: test
  tags:
    - linux-ci
  script:
    - npm ci
    - npm test

deploy_production:
  stage: deploy
  tags:
    - linux-prod
    - production-deploy
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
    - if: '$CI_COMMIT_REF_PROTECTED == "true" && $CI_COMMIT_TAG'
      when: manual
    - when: never
  script:
    - ./scripts/deploy-production.sh
```

Trong ví dụ:

- `unit_tests` dùng runner kiểm thử có tag `linux-ci`, tách biệt với runner phát hành.
- `deploy_production` yêu cầu cả hai tag `linux-prod` và `production-deploy`. Runner phải có đủ tag này mới có thể nhận job.
- `CI_COMMIT_REF_PROTECTED` giúp rule kiểm tra ref hiện tại được GitLab đánh dấu bảo vệ. Điều kiện này là lớp lọc job trong pipeline; nó không thay thế thuộc tính Protected trên runner.
- `when: manual` tạo bước xác nhận phát hành. Quyền bấm job nên được kiểm soát thêm bằng protected environment `production`.
- `resource_group: production` tránh các job phát hành cùng lúc vào cùng môi trường.

Ví dụ giả định nhánh mặc định và tag phát hành đã được bảo vệ trong GitLab. Nếu dùng tag, hãy cấu hình mẫu tag protected cụ thể và giới hạn người có thể tạo tag đó. Một tag có tên giống `v1.2.3` nhưng chưa được bảo vệ không đáp ứng ranh giới này.

## 7. Kiểm tra hành vi của runner theo từng nguồn pipeline

Sau khi cấu hình, hãy thử các trường hợp và quan sát job có được runner nhận hay không:

| Trường hợp thử | Kết quả mong đợi với protected runner |
| --- | --- |
| Push lên feature branch chưa bảo vệ, job có tag của runner phát hành | Runner không nhận job đó vì ref không được bảo vệ. Job có thể pending hoặc được runner khác nhận nếu cấu hình cho phép. |
| Push lên protected branch, job có đủ tag | Runner đủ điều kiện nhận job nếu scope và các điều kiện khác phù hợp. |
| Push tag phát hành đã được bảo vệ, job có đủ tag | Runner đủ điều kiện nhận job theo chính sách protected tag. |
| Push tag chưa được bảo vệ, job có tag phát hành | Runner không nhận job đó do ref không được bảo vệ. |
| Job không khai báo tag trong khi runner đặc quyền tắt Run untagged jobs | Job không được runner đó nhận. |
| Merge request từ fork | Không mặc định cấp protected runner; kiểm tra ngữ cảnh pipeline, phiên bản GitLab và điều kiện protected resources. |

Nếu job bị pending, kiểm tra lần lượt tag job, tag runner, trạng thái online/paused, scope runner, tùy chọn nhận untagged job, trạng thái protected của ref và giới hạn concurrency. Không gỡ thuộc tính Protected chỉ để làm job pending chạy được; hãy sửa điều kiện hoặc chọn runner có mức quyền phù hợp với nguồn mã.

## 8. Những giới hạn bảo mật cần hiểu rõ

**Protected runner không phải sandbox.** Sau khi runner nhận job, mã trong job vẫn có thể sử dụng quyền của executor và tài khoản mà job được cấp. Nếu runner dùng Docker privileged, mount Docker socket hoặc mount thư mục host, job có thể có quyền tác động rộng hơn dự kiến. Hãy giảm quyền executor, cô lập runner đặc quyền và tránh chia sẻ host với workload không tin cậy.

**Tag không phải cơ chế cấp quyền.** Tác giả có thể sửa `.gitlab-ci.yml` để thêm tag vào job. Việc job có được runner nhận hay không phải dựa vào thuộc tính Protected, scope và ref được bảo vệ, không dựa vào tên tag.

**Protected branch cần chính sách phù hợp.** Nếu quá nhiều người có quyền push trực tiếp vào protected branch, ranh giới tin cậy bị thu hẹp. Dùng merge request, review bắt buộc, status checks và giới hạn quyền push/merge để kiểm soát thay đổi đi vào ref quan trọng.

**Protected variable cần được cấu hình riêng.** Bật Protected cho runner không tự đánh dấu mọi CI/CD variable là protected. Secret triển khai cần được đánh dấu Protected, giới hạn environment nếu phù hợp, tránh in ra log và không lưu vào artifact.

**Protected environment kiểm soát quyền triển khai.** Nếu production cần phê duyệt, cấu hình protected environment và danh sách người được phép deploy. `when: manual` tạo nút bấm nhưng bản thân nó không xác định đầy đủ ai có quyền bấm.

**Runner dùng chung cần được quản trị như hạ tầng dùng chung.** Với instance/group runner, cân nhắc project nào được phép sử dụng, tag nào được cấp, executor có chia sẻ filesystem hoặc credential không và cách cập nhật runner. Với job nhạy cảm, runner tạm thời hoặc project runner cô lập thường dễ giới hạn rủi ro hơn.

## 9. Tình huống tự kiểm tra

**Tình huống 1:** Một job trên nhánh `feature/search` khai báo tag `linux` và `production-deploy`. Runner có đủ hai tag nhưng được bật Protected. Vì sao job không được runner nhận?

**Trả lời:** Nhánh feature chưa được bảo vệ nên job không đủ điều kiện sử dụng protected runner. Tag chỉ chọn runner theo năng lực; nó không vượt qua điều kiện ref được bảo vệ.

**Tình huống 2:** Một job trên nhánh `main` khai báo tag `production-deploy`, nhưng runner có hai tag `linux` và `production-deploy`. Job có được runner nhận không?

**Trả lời:** Không nếu job thiếu tag `linux`, vì job phải khớp đủ các tag mà runner yêu cầu. Ngoài tag, runner còn phải online, đúng scope và được phép chạy trên protected ref.

**Tình huống 3:** Nhóm bật Protected cho runner phát hành nhưng để CI/CD variable `PROD_TOKEN` ở trạng thái không protected. Chính sách đã hoàn chỉnh chưa?

**Trả lời:** Chưa. Runner và biến là hai cơ chế riêng. Cần đánh dấu secret là Protected, giới hạn phạm vi và tránh để job không tin cậy có thể đọc hoặc ghi giá trị đó.

**Tình huống 4:** Một merge request từ fork cần chạy integration test. Có nên chạy job đó trên runner production chỉ vì job cần truy cập cluster không?

**Trả lời:** Không nên mặc định làm vậy. Hãy dùng môi trường test cô lập với quyền tối thiểu. Nếu cân nhắc chạy pipeline trong project đích, phải review mã và xác minh rõ điều kiện truy cập protected resources cũng như quyền mà pipeline sẽ nhận.

**Tình huống 5:** Job phát hành có `when: manual` và chạy trên protected runner. Ai được phép bấm nút deploy production?

**Trả lời:** Cần cấu hình protected environment để giới hạn người được phép triển khai. Protected runner kiểm soát runner nhận job; nó không thay thế quyền phê duyệt môi trường.

## Kết luận

Protected runner giới hạn job được thực thi trên runner theo trạng thái bảo vệ của branch hoặc tag. Để thiết lập ranh giới mã nguồn đáng tin cậy, cần phối hợp runner scope, tag, thuộc tính Protected, protected branch/tag, protected variables và protected environment. Mã từ feature branch hoặc fork cần chạy trong môi trường cô lập với quyền tối thiểu. Ngay cả protected runner cũng không phải sandbox, vì vậy executor, credential và quyền truy cập tài nguyên phải được giới hạn và kiểm tra thường xuyên.
