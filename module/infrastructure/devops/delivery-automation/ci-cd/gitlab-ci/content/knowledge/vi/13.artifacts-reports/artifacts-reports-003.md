# Tên artifact, thời hạn lưu và chính sách tải xuống

Bài học thuộc chương **Artifact và báo cáo** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Artifact là đầu ra mà job tạo ra và lưu lại sau khi thực thi, chẳng hạn gói build, file cài đặt, báo cáo kiểm thử hoặc log phục vụ điều tra. Trong GitLab CI/CD, cấu hình artifact cần trả lời ba câu hỏi: archive được đặt tên như thế nào, được giữ trong bao lâu và ai được phép tải xuống. Thiết kế đúng các chính sách này giúp job sau nhận đúng đầu ra, người dùng tìm được đúng bản build và dữ liệu không bị lưu hoặc chia sẻ lâu hơn mức cần thiết.

## 1. Phân biệt tên archive và nội dung artifact

Trong `.gitlab-ci.yml`, `artifacts:name` đặt tên cho file archive mà GitLab tạo từ các đường dẫn được chọn. `artifacts:paths` xác định những file hoặc thư mục được đưa vào archive. Hai thuộc tính này có vai trò khác nhau:

- `name` định danh archive hiển thị khi tải xuống.
- `paths` chọn nội dung cần lưu, với đường dẫn tương đối từ thư mục làm việc của project.
- `exclude` có thể loại một số đường dẫn khỏi nội dung đã chọn.
- `untracked` có thể đưa các file chưa được Git track vào artifact, nếu cấu hình phù hợp.

Ví dụ:

```yaml
build_app:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    name: "${CI_PROJECT_NAME}-${CI_COMMIT_REF_SLUG}-${CI_PIPELINE_ID}"
    paths:
      - dist/
      - build-info.txt
    expire_in: 1 week
```

Với cấu hình trên, GitLab tạo archive có tên gắn với project, ref và pipeline; nội dung gồm thư mục `dist/` và file `build-info.txt`. `CI_COMMIT_REF_SLUG` tạo chuỗi phù hợp để dùng trong tên file, kể cả khi tên nhánh gốc có dấu `/`. `CI_PIPELINE_ID` giúp phân biệt archive của các pipeline khác nhau trên cùng một nhánh.

`name` không đổi tên file bên trong archive và cũng không chọn file để lưu. Nếu muốn archive chứa thêm file, phải thêm đường dẫn vào `paths`. Nếu chỉ đổi `name`, nội dung được đóng gói vẫn giữ nguyên.

## 2. Đặt tên artifact dễ nhận biết và an toàn

Tên artifact nên giúp người dùng nhận ra nó được tạo từ project, nhánh hoặc tag, pipeline và loại job nào. Một số biến predefined thường hữu ích:

| Biến | Giá trị sử dụng | Khi nào hữu ích |
| --- | --- | --- |
| `CI_PROJECT_NAME` | Tên project | Phân biệt artifact giữa các project |
| `CI_COMMIT_REF_SLUG` | Tên ref đã chuẩn hóa cho slug | Đưa tên nhánh hoặc tag vào tên archive mà tránh dấu `/` |
| `CI_COMMIT_SHORT_SHA` | SHA commit dạng rút gọn | Truy vết artifact về commit nguồn |
| `CI_PIPELINE_ID` | ID pipeline | Phân biệt các lần chạy pipeline |
| `CI_JOB_NAME` | Tên job | Phân biệt artifact từ build, test hoặc package |

Ví dụ tên archive cho gói phát hành:

```yaml
artifacts:
  name: "${CI_PROJECT_NAME}-${CI_COMMIT_REF_SLUG}-${CI_COMMIT_SHORT_SHA}-package"
  paths:
    - dist/
```

Không nên đưa thông tin bí mật như token, mật khẩu, tên khách hàng hoặc dữ liệu cá nhân vào tên artifact. Tên archive xuất hiện trong giao diện và có thể được ghi vào log hoặc metadata của pipeline. Tên ngắn, có cấu trúc và không chứa thông tin nhạy cảm sẽ dễ tìm kiếm, tự động hóa và chia sẻ hơn.

## 3. Chọn chính xác file cần lưu bằng `paths`

`artifacts:paths` nhận danh sách file hoặc thư mục tương đối từ thư mục project. GitLab hỗ trợ pattern để chọn nhiều file; tuy nhiên, nên giới hạn đường dẫn vào đầu ra thực sự cần giữ.

```yaml
test_and_report:
  stage: test
  script:
    - mkdir -p reports
    - ./scripts/run-tests.sh --junit reports/junit.xml
    - ./scripts/create-summary.sh reports/summary.html
  artifacts:
    name: "test-${CI_COMMIT_REF_SLUG}-${CI_PIPELINE_ID}"
    paths:
      - reports/junit.xml
      - reports/summary.html
    expire_in: 14 days
```

Ở đây, chỉ hai báo cáo được lưu. Nếu khai báo cả thư mục chứa cache cục bộ, file tạm hoặc cấu hình phát triển, archive có thể phình to và vô tình chứa dữ liệu không cần thiết. Hãy xem lại danh sách file được đóng gói, đặc biệt với thư mục output do công cụ build tạo ra.

Một số lưu ý:

- Đường dẫn phải tồn tại tại thời điểm Runner thu thập artifact. Nếu script ghi file vào thư mục khác, hãy sửa `paths` hoặc chuyển file về đúng vị trí.
- Đường dẫn artifact được tính từ thư mục project, không phải thư mục hiện hành cuối cùng mà script `cd` tới.
- Có thể dùng `exclude` để loại các file không cần thiết khỏi thư mục đã chọn; pattern exclude cần được viết rõ để tránh loại nhầm đầu ra quan trọng.
- Không lưu secret, private key, file `.env` chứa credential hoặc dữ liệu cá nhân vào artifact trừ khi có yêu cầu hợp lệ và cơ chế bảo vệ tương ứng.

## 4. Kiểm soát thời hạn lưu bằng `expire_in`

`artifacts:expire_in` quy định khoảng thời gian artifact được giữ trước khi GitLab lên lịch xóa. Giá trị là một khoảng thời gian, ví dụ `30 minutes`, `2 hours`, `3 days`, `1 week` hoặc `1 month`.

```yaml
artifacts:
  paths:
    - dist/
  expire_in: 2 weeks
```

Ví dụ trên yêu cầu GitLab giữ artifact trong hai tuần. Khi hết hạn, artifact có thể bị xóa theo cơ chế dọn dẹp của GitLab; không nên coi `expire_in` là thời điểm xóa chính xác đến từng giây. Nếu job downstream cần tải artifact, hãy bảo đảm thời hạn lưu dài hơn khoảng thời gian dự kiến trước khi job đó chạy.

Nếu không khai báo `expire_in`, GitLab áp dụng thời hạn mặc định được cấu hình ở cấp instance hoặc project. Giá trị mặc định có thể khác nhau giữa các hệ thống GitLab, vì vậy không nên giả định mọi project đều giữ artifact trong cùng một khoảng thời gian.

### Chính sách giữ artifact của pipeline thành công mới nhất

GitLab có tùy chọn giữ artifact của pipeline thành công mới nhất trên mỗi ref. Khi tính năng này được bật (thường là mặc định), artifact của pipeline thành công mới nhất trên nhánh hoặc tag có thể được giữ lại ngay cả khi đã qua `expire_in`. Tùy chọn này có thể được quản trị viên hoặc project điều chỉnh trong cấu hình CI/CD.

Điều đó có nghĩa `expire_in` và chính sách giữ bản mới nhất cần được hiểu cùng nhau:

- `expire_in` đặt thời hạn lưu thông thường cho artifact.
- Tùy chọn giữ artifact mới nhất có thể kéo dài thời gian lưu artifact của pipeline thành công mới nhất trên một ref.
- Khi một pipeline thành công mới hơn thay thế pipeline trước trên cùng ref, artifact cũ có thể quay lại quy trình hết hạn.
- Việc giữ bản mới nhất không phải chiến lược lưu trữ lâu dài hoặc backup. Nếu cần lưu release lâu dài, hãy đẩy gói sang package registry, object storage hoặc hệ thống lưu trữ phát hành có chính sách riêng.

Đối với dữ liệu kiểm thử tạm, log hoặc file debug, nên đặt thời hạn ngắn. Với gói phát hành cần truy xuất lâu dài, hãy dùng nơi lưu trữ phù hợp thay vì dựa vào artifact tạm của job.

## 5. Quy định ai được tải artifact bằng `artifacts:access`

`artifacts:access` giới hạn người dùng có thể truy cập artifact thông qua giao diện GitLab và API. Ví dụ:

```yaml
package_release:
  stage: package
  script:
    - ./scripts/package.sh
  artifacts:
    name: "release-${CI_COMMIT_TAG}"
    paths:
      - release/
    expire_in: 30 days
    access: developer
```

Với `access: developer`, quyền truy cập artifact qua UI/API được giới hạn cho người dùng có vai trò Developer trở lên trong phạm vi project, theo quyền GitLab. Các lựa chọn và hành vi chi tiết có thể phụ thuộc phiên bản GitLab; hãy kiểm tra phiên bản đang triển khai khi cần mức hạn chế cụ thể.

Các giá trị thường gặp:

| Giá trị | Ý nghĩa khái quát |
| --- | --- |
| `all` | Cho phép mọi người dùng có thể truy cập project theo quyền hiện hành tải artifact qua UI/API. Đây là hành vi mặc định trong các phiên bản hỗ trợ thuộc tính này nếu không khai báo. |
| `developer` | Chỉ người dùng có vai trò Developer trở lên có thể truy cập artifact qua UI/API. |
| `none` | Không cho truy cập artifact qua UI/API. |

`artifacts:access` không thay thế quyền project và không phải cơ chế mã hóa nội dung artifact. Đặc biệt, hạn chế này không chặn việc job downstream tải artifact thông qua cơ chế CI/CD job token, chẳng hạn qua `needs` hoặc `dependencies`. Vì vậy, vẫn phải xem xét job nào có quyền nhận artifact và tránh đóng gói secrets vào đó.

Không nhầm `artifacts:access` với `artifacts:public` trong cấu hình cũ. Khi dùng cấu hình hiện hành, ưu tiên thuộc tính `access` và kiểm tra tài liệu GitLab đúng phiên bản.

## 6. Kiểm soát job nào nhận artifact từ job khác

Chính sách tải xuống không chỉ liên quan đến người dùng qua UI/API. Trong pipeline, job downstream cũng có thể tự động nhận artifact từ job trước.

### Dùng `needs:artifacts` để chọn đầu ra cần thiết

Khi dùng DAG với `needs`, có thể chỉ định rõ job nào cần truyền artifact:

```yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - ./scripts/build.sh
  artifacts:
    name: "build-${CI_COMMIT_SHORT_SHA}"
    paths:
      - dist/
    expire_in: 7 days

integration_test:
  stage: test
  needs:
    - job: build_app
      artifacts: true
  script:
    - ./scripts/test-dist.sh dist/

package_release:
  stage: package
  needs:
    - job: build_app
      artifacts: true
    - job: integration_test
      artifacts: false
  script:
    - ./scripts/package-release.sh dist/
```

`integration_test` và `package_release` tải artifact từ `build_app`. Job `package_release` không cần artifact của `integration_test`, nên khai báo `artifacts: false` cho dependency đó. Điều này làm rõ dữ liệu nào được truyền giữa các job và giảm việc tải các archive không cần thiết.

### Dùng `dependencies` khi không sử dụng `needs`

Trong pipeline theo thứ tự stage truyền thống, `dependencies` chọn artifact từ các job ở stage trước mà job hiện tại sẽ tải:

```yaml
test_app:
  stage: test
  dependencies:
    - build_app
  script:
    - ./scripts/test-dist.sh dist/
```

Nếu không muốn job tải artifact từ bất kỳ job trước nào, có thể dùng `dependencies: []` trong mô hình stage truyền thống. Không kết hợp `dependencies` và `needs` trong cùng một job để điều khiển cùng luồng artifact; khi đã dùng `needs`, hãy dùng thuộc tính `artifacts` trên từng mục `needs`.

## 7. Ví dụ kết hợp tên, thời hạn và quyền tải artifact

Ví dụ sau tạo gói phát hành từ nhánh mặc định. Archive có tên chứa project, commit và pipeline; thời hạn lưu là 30 ngày; người dùng cần quyền Developer trở lên để tải qua UI/API.

```yaml
stages:
  - build
  - verify

build_release:
  stage: build
  script:
    - ./scripts/build-release.sh
    - printf '%s\n' "$CI_COMMIT_SHA" > dist/commit.txt
  artifacts:
    name: "${CI_PROJECT_NAME}-${CI_COMMIT_SHORT_SHA}-${CI_PIPELINE_ID}"
    paths:
      - dist/
    expire_in: 30 days
    access: developer
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

verify_release:
  stage: verify
  needs:
    - job: build_release
      artifacts: true
  script:
    - test -s dist/commit.txt
    - ./scripts/verify-release.sh dist/
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Trong luồng này:

1. `build_release` chỉ chạy trên nhánh mặc định, build gói và ghi commit nguồn vào `dist/commit.txt`.
2. GitLab lưu thư mục `dist/` thành artifact có tên duy nhất theo commit và pipeline.
3. `expire_in: 30 days` đặt thời hạn lưu thông thường; chính sách giữ artifact mới nhất của ref có thể ảnh hưởng thời điểm xóa thực tế.
4. `access: developer` giới hạn tải qua UI/API theo vai trò người dùng.
5. `verify_release` nhận artifact từ `build_release` qua `needs` và xác minh đúng gói đã tạo.

Trong thực tế, nếu gói phát hành cần được giữ lâu hơn 30 ngày hoặc tải bởi hệ thống bên ngoài, hãy publish gói vào GitLab Package Registry hoặc container registry với quyền và retention riêng. Job artifact phù hợp để trao đổi đầu ra giữa các bước pipeline và lưu bằng chứng trong thời gian hữu hạn.

## 8. Chọn chính sách theo loại artifact

| Loại artifact | Tên gợi ý | Thời hạn tham khảo | Quyền tải gợi ý |
| --- | --- | --- | --- |
| Báo cáo unit test | `${CI_JOB_NAME}-${CI_PIPELINE_ID}` | Vài ngày đến hai tuần | Developer hoặc quyền phù hợp với nhóm phát triển |
| Log debug của pipeline | `${CI_JOB_NAME}-${CI_COMMIT_SHORT_SHA}` | Ngắn, ví dụ 1–3 ngày | Hạn chế theo vai trò; tránh chứa secret |
| Gói build phục vụ test | `${CI_PROJECT_NAME}-${CI_COMMIT_SHORT_SHA}` | Đủ dài để các job liên quan hoàn tất | Developer nếu không cần chia sẻ rộng |
| Gói release ứng viên | `${CI_PROJECT_NAME}-${CI_COMMIT_TAG}` | Theo thời gian kiểm thử và phê duyệt | Developer/Maintainer tùy chính sách phát hành |
| Gói phát hành lâu dài | Tên phiên bản trong package/registry | Theo chính sách release hoặc retention riêng | Quyền registry và quy trình phát hành |

Các khoảng thời gian trong bảng là ví dụ thiết kế, không phải giá trị mặc định của GitLab. Hãy căn cứ vào thời gian pipeline, nhu cầu điều tra, dung lượng lưu trữ và quy định của tổ chức để chọn thời hạn phù hợp.

## 9. Lỗi thường gặp và cách khắc phục

**Đặt tên archive nhưng quên `paths`.** `name` chỉ đổi tên archive; nếu không có file nào được chọn để lưu, archive có thể rỗng hoặc không được tạo như mong đợi. Khai báo rõ đầu ra cần giữ.

**Dùng tên nhánh trực tiếp có dấu `/`.** Tên nhánh như `feature/login` có thể tạo tên archive không phù hợp. Dùng `CI_COMMIT_REF_SLUG` để có chuỗi đã chuẩn hóa.

**Đặt `expire_in` ngắn hơn thời gian job downstream chạy.** Artifact có thể hết hạn trước khi job cần tải. Hãy tính cả thời gian chờ runner, lịch chạy và khả năng retry.

**Cho rằng `expire_in` luôn xóa artifact đúng hạn.** Tùy chọn giữ artifact của pipeline thành công mới nhất trên ref có thể giữ artifact lâu hơn. Kiểm tra cấu hình giữ bản mới nhất ở project/instance.

**Cho rằng `access: developer` ngăn mọi job khác tải artifact.** Thuộc tính này kiểm soát truy cập qua UI/API; luồng tải qua job token cần được xem xét riêng. Chỉ truyền artifact cần thiết bằng `needs:artifacts` hoặc `dependencies`.

**Lưu secrets trong artifact.** Artifact có thể được tải xuống bởi người dùng hoặc job có quyền. Không đóng gói `.env`, token, private key hoặc credential; nếu file đầu ra có thể chứa dữ liệu nhạy cảm, hãy lọc hoặc loại bỏ trước khi upload.

**Dùng artifact làm kho lưu trữ lâu dài.** Artifact có thời hạn và phục vụ luồng CI. Gói cần lưu trữ/phân phối lâu dài nên được publish vào package registry hoặc kho phát hành phù hợp.

## 10. Tình huống tự kiểm tra

**Tình huống 1:** Một job khai báo `artifacts:name: "release-${CI_COMMIT_REF_SLUG}"` nhưng chỉ muốn lưu thư mục `dist/`. Thuộc tính nào chọn nội dung archive?

**Trả lời:** `artifacts:paths` chọn nội dung. `name` chỉ đặt tên cho archive.

**Tình huống 2:** Nhánh `feature/login` có dấu `/`. Nên dùng biến nào để đưa tên ref vào tên artifact an toàn hơn?

**Trả lời:** Dùng `CI_COMMIT_REF_SLUG`, vì biến này chuẩn hóa ref thành slug phù hợp hơn cho tên archive.

**Tình huống 3:** Artifact có `expire_in: 3 days` nhưng artifact của pipeline thành công mới nhất trên nhánh vẫn còn sau ba ngày. Điều gì có thể giải thích hiện tượng này?

**Trả lời:** Tùy chọn giữ artifact của pipeline thành công mới nhất trên mỗi ref có thể giữ artifact lâu hơn thời hạn thông thường. Hãy kiểm tra thiết lập giữ bản mới nhất của project hoặc instance.

**Tình huống 4:** Nhóm đặt `access: developer` và kỳ vọng job downstream không thể tải artifact. Kỳ vọng này có chính xác không?

**Trả lời:** Không. `artifacts:access` giới hạn truy cập qua UI/API; việc truyền artifact qua CI/CD job token và `needs`/`dependencies` là luồng riêng cần kiểm soát bằng cấu hình job.

**Tình huống 5:** Gói phát hành cần được giữ và tải bởi hệ thống triển khai trong nhiều tháng. Có nên chỉ tăng `expire_in` của job artifact không?

**Trả lời:** Không nên dựa hoàn toàn vào artifact của job. Hãy publish gói vào Package Registry hoặc container registry, rồi áp dụng quyền và chính sách lưu trữ dành cho release.

## Kết luận

`artifacts:name` giúp định danh archive, `paths` chọn nội dung, `expire_in` đặt thời hạn lưu và `access` giới hạn người dùng tải qua UI/API. Chính sách giữ artifact mới nhất trên ref có thể kéo dài thời gian lưu, còn job downstream nhận artifact theo `needs:artifacts` hoặc `dependencies`. Hãy chọn tên có thể truy vết nhưng không chứa dữ liệu nhạy cảm, đặt thời hạn phù hợp với vòng đời pipeline và dùng registry chuyên dụng cho gói phát hành cần lưu lâu dài.
