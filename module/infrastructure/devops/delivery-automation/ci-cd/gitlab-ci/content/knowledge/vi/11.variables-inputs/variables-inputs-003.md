# Thứ tự ưu tiên và cách tìm nguồn của giá trị thực tế

Trong GitLab CI/CD, cùng một tên biến có thể được khai báo ở nhiều nơi: trong file **.gitlab-ci.yml**, phần Settings của project, group, instance, lịch chạy pipeline hoặc lúc người dùng khởi chạy job. Khi job thực thi, GitLab phải chọn một giá trị để đưa vào môi trường. Nếu không hiểu thứ tự ưu tiên, bạn có thể thấy job dùng **production** dù YAML ghi **staging**, hoặc một biến không xuất hiện vì điều kiện bảo vệ và phạm vi môi trường không phù hợp.

Bài này trình bày thứ tự ưu tiên biến CI/CD, phân biệt nguồn khai báo với điều kiện khiến biến có mặt, và đưa ra quy trình truy vết giá trị thực tế mà không làm lộ secrets.

## 1. Vì sao cùng một tên biến có thể cho nhiều giá trị?

Giả sử pipeline khai báo giá trị mặc định:

~~~yaml
variables:
  DEPLOY_TARGET: "staging"

deploy:
  stage: deploy
  script:
    - printf 'Deploy target: %s\n' "$DEPLOY_TARGET"
~~~

Trong project, Maintainer có thể đã tạo một CI/CD variable tên **DEPLOY_TARGET** với giá trị **production**. Khi job chạy, GitLab chọn giá trị từ project vì project variable có độ ưu tiên cao hơn biến mặc định ở cấp cao nhất của **.gitlab-ci.yml**. Log vì thế hiển thị **production**.

Điều này không có nghĩa GitLab ngẫu nhiên thay đổi biến. Nhiều nguồn được hợp nhất vào môi trường job, sau đó nguồn có độ ưu tiên cao hơn sẽ thắng khi các nguồn cùng khai báo một tên. Vì vậy, để tìm nguyên nhân, cần kiểm tra cả tên biến, nguồn khai báo, phạm vi áp dụng và thứ tự ưu tiên.

## 2. Thứ tự ưu tiên của CI/CD variables

Theo tài liệu GitLab hiện hành, thứ tự từ cao xuống thấp như sau:

| Thứ tự | Nguồn | Phạm vi và lưu ý |
|---:|---|---|
| 1 | Biến từ pipeline execution policy hoặc scan execution policy | Chỉ áp dụng cho các job được policy thêm vào pipeline. |
| 2 | Biến nhập khi chạy manual job | Giá trị người dùng nhập khi kích hoạt job thủ công. |
| 3 | Pipeline variables | Bao gồm giá trị từ Run new pipeline, pipeline schedule, Pipelines API, Triggers API, push option ci.variable và pipeline upstream. |
| 4 | Project variables | Biến được cấu hình trong Settings của project. |
| 5 | Group variables | Biến của group và các subgroup; nếu trùng tên, subgroup gần project nhất được ưu tiên. |
| 6 | Instance variables | Biến cấu hình ở cấp GitLab instance Self-Managed hoặc Dedicated. |
| 7 | Dotenv report variables | Biến xuất từ job khác và được chuyển qua quan hệ needs hoặc dependencies. |
| 8.1 | rules:variables trong job | Giá trị khai báo trong rule khớp của job. |
| 8.2 | variables trong job | Biến riêng của job trong .gitlab-ci.yml. |
| 8.3 | workflow:rules:variables | Biến được thiết lập bởi rule workflow khớp. |
| 8.4 | variables ở cấp cao nhất của file | Giá trị mặc định dùng chung cho các job, trừ khi nguồn có ưu tiên cao hơn ghi đè. |
| 9 | Deployment variables | Biến được GitLab cung cấp cho job gắn với deployment environment. |
| 10 | Predefined variables | Biến dựng sẵn như CI_COMMIT_SHA, CI_JOB_ID và CI_PIPELINE_SOURCE. |

Các mục 8.1 đến 8.4 là thứ tự bên trong nhóm biến được khai báo trong **.gitlab-ci.yml**. Khi cùng tên xuất hiện ở nhiều nguồn, giá trị có ưu tiên cao hơn sẽ thay thế giá trị thấp hơn. Một số predefined variables đặc biệt như **CI_ENVIRONMENT_ID**, **CI_ENVIRONMENT_SLUG**, **CI_ENVIRONMENT_URL** và **CI_PAGES_URL** không thể bị ghi đè.

Hãy nhớ ba điểm khi đọc bảng:

- **Nguồn có ưu tiên cao hơn thắng.** Ví dụ, pipeline variable có thể ghi đè project variable; project variable có thể ghi đè group variable và biến khai báo trong YAML.
- **Nguồn phải thực sự áp dụng cho job.** Một biến protected không có mặt trong pipeline chạy trên branch không được bảo vệ; biến có environment scope không khớp environment cũng không cung cấp giá trị mong đợi.
- **Không phải mọi giá trị đầu vào đều là CI/CD variable.** GitLab inputs và secrets từ external secrets manager có cơ chế riêng, không tham gia cùng bảng ưu tiên này.

## 3. Phân biệt các cấp biến trong YAML

Trong **.gitlab-ci.yml**, bạn có thể khai báo biến ở cấp cao nhất, trong job, trong **workflow:rules** hoặc trong **rules** của job. Ví dụ:

~~~yaml
workflow:
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      variables:
        DEPLOY_TARGET: "production"
    - if: '$CI_COMMIT_BRANCH'
      variables:
        DEPLOY_TARGET: "review"
    - when: never

variables:
  DEPLOY_TARGET: "staging"

deploy:
  stage: deploy
  variables:
    DEPLOY_TARGET: "job-default"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      variables:
        DEPLOY_TARGET: "main-release"
    - if: '$CI_COMMIT_BRANCH'
      when: manual
    - when: never
  script:
    - printf 'Target selected for this job: %s\n' "$DEPLOY_TARGET"
~~~

Trong ví dụ, **workflow:rules** đặt giá trị theo nhánh. Job **deploy** có biến riêng và rule đầu tiên có thể đặt biến cho trường hợp nhánh mặc định. Khi rule của job khớp, **rules:variables** có ưu tiên cao hơn **variables** trong job; cả hai đều cao hơn **workflow:rules:variables** và biến mặc định ở cấp cao nhất.

Nếu project có CI/CD variable tên **DEPLOY_TARGET**, project variable vẫn có ưu tiên cao hơn toàn bộ các nguồn YAML trong ví dụ. Vì vậy, chỉ đọc file **.gitlab-ci.yml** không đủ để kết luận giá trị cuối cùng.

**rules:variables** chỉ được áp dụng khi rule tương ứng khớp. Danh sách rules được xét từ trên xuống và dừng ở rule đầu tiên khớp; nếu rule đó không đặt biến, GitLab không tiếp tục tìm biến trong các rule phía sau. Hãy đặt điều kiện cụ thể trước điều kiện tổng quát và tránh khai báo cùng một tên biến trong nhiều rule nếu không cần thiết.

## 4. Project, group và instance variables

Các biến lưu trong giao diện GitLab phù hợp với cấu hình cần quản lý tập trung. Chúng cũng có các thuộc tính ảnh hưởng đến việc biến có xuất hiện trong job hay không:

| Thuộc tính | Ý nghĩa khi truy vết |
|---|---|
| Key | Tên biến. Kiểm tra chính xác chữ hoa, chữ thường và ký tự gạch dưới. |
| Type: Variable hoặc File | Variable đưa giá trị thành biến môi trường. File ghi giá trị vào file tạm và biến môi trường chứa đường dẫn tới file đó. |
| Environment scope | Chỉ cung cấp biến cho environment khớp tên hoặc mẫu đã chọn. |
| Protect variable | Chỉ cung cấp biến cho pipeline trên protected branch hoặc protected tag, cùng các trường hợp merge request được cấu hình cho phép. |
| Visibility | Visible, Masked hoặc Masked and hidden quyết định khả năng xem giá trị và che giá trị trong log. |
| Expand variable reference | Quyết định giá trị có tham chiếu và mở rộng biến khác hay không, nếu cấu hình và visibility cho phép. |

### Thứ tự giữa các cấp

Khi trùng tên, project variable thắng group variable; group variable thắng instance variable. Nếu cùng tên được đặt ở group cha và nhiều subgroup, biến của subgroup gần project nhất được chọn. Ví dụ:

~~~text
Platform group:       API_ENDPOINT = https://api.platform.example
  Payments subgroup: API_ENDPOINT = https://api.payments.example
    Checkout project: (không khai báo API_ENDPOINT)
~~~

Job của project Checkout nhận giá trị từ Payments subgroup vì đây là subgroup gần project nhất. Nếu project Checkout tự khai báo biến cùng tên, project variable sẽ thắng.

### Phạm vi môi trường và nhánh được bảo vệ

Một biến có thể có giá trị trong Settings nhưng không xuất hiện trong job:

- Biến **PROD_TOKEN** được đánh dấu Protect variable, nhưng pipeline chạy trên nhánh feature chưa được bảo vệ.
- Biến **API_ENDPOINT** có environment scope là **production**, nhưng job không khai báo environment tương ứng hoặc tên environment không khớp.
- Biến được tạo ở group khác không nằm trong cây kế thừa của project.
- Job đang chạy trong fork hoặc merge request có chính sách không cấp quyền truy cập biến của project gốc.

Khi điều tra, đừng chỉ tìm biến theo tên. Hãy kiểm tra cả group chứa project, protected branch/tag, environment của job và loại pipeline đang chạy.

## 5. Pipeline variables và giá trị nhập lúc chạy

Pipeline variables có ưu tiên cao. Chúng có thể được truyền qua giao diện **Build > Pipelines > New pipeline**, schedule, API, trigger, push option hoặc từ pipeline upstream. Điều này hữu ích khi cần thay đổi một tham số chạy mà không sửa commit, nhưng cũng có thể làm giá trị khác với mặc định trong YAML hoặc Settings.

Ví dụ, project có **DEPLOY_TARGET=production**, YAML có **DEPLOY_TARGET=staging**, nhưng người dùng khởi chạy pipeline và nhập **DEPLOY_TARGET=canary**. Job sẽ nhận **canary** vì pipeline variable có ưu tiên cao hơn project và YAML variables.

Từ GitLab 17.7, GitLab khuyến nghị dùng **pipeline inputs** thay cho việc truyền pipeline variables khi phù hợp. Inputs là tham số có kiểu và hợp đồng khai báo; chúng không phải CI/CD variables và không tham gia bảng precedence. GitLab thay thế input bằng giá trị của nó khi tạo pipeline, nên project, group hoặc instance variable không thể ghi đè input. Với pipeline cần đầu vào có kiểm soát, hãy định nghĩa inputs rõ ràng và giới hạn quyền sử dụng pipeline variables theo chính sách project.

Không dùng pipeline variables để cho phép người dùng tùy ý ghi đè tên biến quan trọng như **CI_COMMIT_SHA**, **CI_PIPELINE_SOURCE** hoặc các biến môi trường triển khai nhạy cảm. Việc ghi đè predefined variables có thể khiến pipeline hoạt động ngoài dự kiến.

## 6. Dotenv report truyền giá trị từ job trước

Một job có thể ghi các cặp **KEY=value** vào file dotenv rồi xuất file đó thành report. Job sau nhận các biến này khi khai báo quan hệ **needs** hoặc **dependencies** phù hợp.

~~~yaml
stages:
  - build
  - deploy

build_package:
  stage: build
  script:
    - echo "APP_VERSION=2.4.0" > build.env
    - echo "PACKAGE_CHANNEL=beta" >> build.env
  artifacts:
    reports:
      dotenv: build.env

deploy_package:
  stage: deploy
  needs:
    - job: build_package
      artifacts: true
  script:
    - printf 'Deploy version %s from channel %s\n' "$APP_VERSION" "$PACKAGE_CHANNEL"
~~~

Job **deploy_package** nhận **APP_VERSION** và **PACKAGE_CHANNEL** từ dotenv report của **build_package**. Dotenv variables có ưu tiên cao hơn biến khai báo trong YAML, nhưng thấp hơn instance, group, project và pipeline variables. Vì thế, nếu project đã có **APP_VERSION=2.3.0**, giá trị project sẽ thắng giá trị **2.4.0** từ dotenv report.

Chỉ các job có quan hệ truyền artifact phù hợp mới nhận được dotenv variables. Nếu job sau không khai báo **needs** hoặc **dependencies** để lấy report, biến có thể không xuất hiện. Dotenv report phù hợp để truyền metadata tạo ra trong pipeline; không dùng nó làm kho secrets hoặc truyền dữ liệu nhạy cảm.

## 7. Secrets và inputs không cùng bảng precedence

GitLab có hai cơ chế cần phân biệt với CI/CD variables:

**External secrets** được Runner lấy từ secret manager khi job chạy. Giá trị của chúng không thuộc thứ tự ưu tiên trong bảng CI/CD variables. Hãy quản lý quyền truy cập và vòng đời của secret trong hệ thống lưu trữ bí mật; không dựa vào việc đặt cùng tên biến để điều khiển thứ tự giữa secret và CI/CD variable.

**Inputs** là tham số cấu hình được thay thế khi GitLab tạo pipeline hoặc component. Chúng có kiểu, mô tả và có thể có giá trị mặc định hoặc lựa chọn hợp lệ. Input không phải biến môi trường cho tới khi được dùng trong cấu hình; muốn đưa giá trị vào job, cấu hình cần chuyển nó sang một biến hoặc vị trí sử dụng phù hợp. Một CI/CD variable cùng tên không thay đổi giá trị input.

Nếu một giá trị nhạy cảm cần được cung cấp cho job, ưu tiên secrets manager hoặc CI/CD variable có bảo vệ, visibility và environment scope phù hợp. Không ghi secret trực tiếp trong **.gitlab-ci.yml**, file dotenv hoặc giá trị mặc định của input.

## 8. Quy trình tìm nguồn của giá trị thực tế

Khi job nhận một giá trị khác dự kiến, hãy truy vết theo trình tự sau:

1. **Ghi lại ngữ cảnh của job.** Xác định project, branch hoặc tag, nguồn pipeline, environment, job name và thời điểm chạy. Những thông tin này quyết định các biến protected, environment-scoped và pipeline variables nào có thể áp dụng.
2. **Tìm mọi khai báo cùng tên.** Tìm trong **.gitlab-ci.yml** và các file được include: biến cấp cao nhất, **workflow:rules:variables**, **variables** của job và **rules:variables**. Kiểm tra cả cấu hình kế thừa nếu job dùng **extends** hoặc template.
3. **Kiểm tra nguồn giao diện.** Mở Settings > CI/CD > Variables của project. Nếu không thấy biến hoặc cần xác định giá trị group, kiểm tra Settings > CI/CD > Variables của group cha và subgroup; với Self-Managed, administrator có thể kiểm tra instance variables.
4. **Kiểm tra đầu vào lúc tạo pipeline.** Xem lịch chạy, thao tác Run pipeline, API, trigger, push options và pipeline upstream có truyền cùng tên biến không. Với manual job, kiểm tra biến được nhập lúc kích hoạt.
5. **Kiểm tra dotenv và quan hệ job.** Xem artifact report của job tạo dotenv và xác nhận job hiện tại có **needs** hoặc **dependencies** phù hợp.
6. **Áp dụng thứ tự ưu tiên.** Loại các nguồn không áp dụng do scope hoặc quyền, sau đó chọn nguồn còn lại có độ ưu tiên cao nhất.
7. **Kiểm tra giá trị trong môi trường job một cách an toàn.** Chỉ in các biến cấu hình không nhạy cảm. Với secret, kiểm tra biến có được cung cấp hay không mà không hiển thị nội dung.

Một checklist nhanh:

| Câu hỏi | Nơi cần kiểm tra |
|---|---|
| Tên biến có bị viết khác chữ hoa/thường không? | YAML, Settings và script |
| Có giá trị nhập lúc chạy pipeline hoặc manual job không? | Trang pipeline, schedule, API hoặc trigger |
| Có biến cùng tên ở project/group/instance không? | Settings > CI/CD > Variables |
| Có biến từ dotenv không? | Job tạo report, needs và dependencies |
| Rule nào khớp và đặt rules:variables nào? | rules của job và workflow:rules |
| Protected hoặc environment scope có cho phép biến xuất hiện không? | Cấu hình biến, protected refs và environment của job |
| Giá trị có đến từ external secret hoặc input không? | Cấu hình secrets hoặc khai báo spec:inputs |

## 9. Gỡ lỗi mà không làm lộ bí mật

Với biến không nhạy cảm như **DEPLOY_TARGET**, có thể in giá trị để xác nhận:

~~~yaml
inspect_deploy_target:
  stage: test
  script:
    - printf 'DEPLOY_TARGET=%s\n' "$DEPLOY_TARGET"
    - printf 'PIPELINE_SOURCE=%s\n' "$CI_PIPELINE_SOURCE"
    - printf 'COMMIT_REF=%s\n' "$CI_COMMIT_REF_NAME"
~~~

Với secret, chỉ kiểm tra sự hiện diện:

~~~yaml
check_deploy_credentials:
  stage: test
  script:
    - |
      if [ -n "$DEPLOY_TOKEN" ]; then
        echo "DEPLOY_TOKEN is available"
      else
        echo "DEPLOY_TOKEN is missing"
        exit 1
      fi
~~~

Không dùng **env**, **printenv**, **set -x** hoặc **echo "$DEPLOY_TOKEN"** để chẩn đoán. Masking giúp che giá trị trong log theo một số điều kiện, nhưng không ngăn mã độc đọc biến rồi gửi ra ngoài. Người có quyền sửa **.gitlab-ci.yml** hoặc script được chạy có thể làm lộ cả biến masked và protected nếu pipeline được cấp quyền sử dụng chúng. Review thay đổi pipeline và giới hạn Runner, branch, environment có quyền truy cập secret.

Nếu biến là kiểu **File**, biến môi trường chứa đường dẫn tới file tạm, không phải nội dung file. Khi công cụ cần file, truyền đường dẫn biến đó cho công cụ; không in nội dung file vào log.

## 10. Một số lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| YAML ghi staging nhưng job nhận production | Project hoặc nguồn có ưu tiên cao hơn đang đặt cùng tên. | Kiểm tra pipeline variables, project, group và instance theo thứ tự. |
| Job nhận giá trị khác giữa các nhánh | Có rules:variables, biến protected hoặc điều kiện scope khác nhau. | Xác định rule khớp, branch/tag và trạng thái protected. |
| Biến có trong Settings nhưng job báo rỗng | Environment scope không khớp, biến protected không được cấp hoặc pipeline fork không được truy cập biến gốc. | Kiểm tra environment, protected refs và nguồn pipeline. |
| Dotenv tạo giá trị mới nhưng job vẫn nhận giá trị cũ | Project, group, instance hoặc pipeline variable có ưu tiên cao hơn dotenv. | Tìm biến trùng tên ở các nguồn ưu tiên cao. |
| Job manual dùng giá trị không có trong YAML | Người kích hoạt đã nhập biến cho manual job. | Kiểm tra biến được nhập lúc chạy manual job. |
| Biến File không dùng được như nội dung chuỗi | Giá trị môi trường là đường dẫn file tạm. | Đọc file qua đường dẫn trong biến và truyền đường dẫn cho công cụ. |
| Giá trị có số 0 ở đầu bị đổi | YAML phân tích giá trị không được quote thành kiểu số theo quy tắc YAML. | Đặt giá trị chuỗi trong dấu nháy, ví dụ BUILD_CODE: "00125". |
| Secret không xuất hiện trong pipeline merge request | Biến protected hoặc chính sách fork/MR không cho phép truy cập. | Kiểm tra quyền, protected refs và chính sách bảo mật trước khi thay đổi phạm vi. |

Khi cần thay đổi hành vi, ưu tiên xóa khai báo trùng không cần thiết hoặc đổi tên biến để mỗi nguồn có trách nhiệm rõ ràng. Đừng cố giải quyết mọi xung đột bằng cách nâng độ ưu tiên của một biến; điều đó có thể khiến một job khác nhận giá trị ngoài dự kiến.

## 11. Bài thực hành

Tạo một project thử nghiệm và làm theo các bước:

1. Đặt **DEPLOY_TARGET: "staging"** ở cấp cao nhất trong **.gitlab-ci.yml**.
2. Tạo biến cùng tên ở cấp project với giá trị **production**, sau đó chạy pipeline và ghi lại kết quả.
3. Chạy pipeline thủ công và truyền **DEPLOY_TARGET=canary**; so sánh giá trị với hai nguồn trước.
4. Xóa pipeline variable, thêm biến cùng tên ở group rồi project để quan sát cấp nào thắng. Nếu có subgroup, đặt thêm một giá trị tại subgroup gần project nhất.
5. Tạo dotenv report chứa **BUILD_VERSION**, chuyển qua **needs** và thử khai báo cùng tên ở project để xác nhận thứ tự.
6. Tạo biến có environment scope **production**, sau đó chạy job với environment khác và quan sát biến có sẵn hay không.
7. Tạo một secret thử nghiệm, chỉ kiểm tra trạng thái có/không trong log và xác nhận nội dung bí mật không được in ra.

Sau mỗi lần chạy, hãy ghi lại nguồn có ưu tiên cao nhất đang áp dụng và giải thích vì sao các nguồn thấp hơn không quyết định giá trị cuối.

## 12. Tự kiểm tra

- [ ] Tôi mô tả được thứ tự ưu tiên từ policy variables đến predefined variables.
- [ ] Tôi phân biệt được pipeline variables, project, group, instance và dotenv variables.
- [ ] Tôi hiểu thứ tự bên trong YAML: rules:variables, job variables, workflow:rules:variables, rồi biến cấp cao nhất.
- [ ] Tôi biết subgroup gần project nhất thắng khi trùng tên group variable.
- [ ] Tôi kiểm tra protected, environment scope và nguồn pipeline trước khi kết luận biến bị thiếu.
- [ ] Tôi phân biệt CI/CD variables với inputs và external secrets.
- [ ] Tôi biết truy vết một biến qua YAML, Settings, pipeline inputs, dotenv và manual job.
- [ ] Tôi có thể chẩn đoán secret mà không in giá trị hoặc toàn bộ môi trường ra log.

## Tài liệu tham khảo

- [GitLab Docs: CI/CD variables và thứ tự ưu tiên](https://docs.gitlab.com/ci/variables/)
- [GitLab Docs: Predefined CI/CD variables](https://docs.gitlab.com/ci/variables/predefined_variables/)
- [GitLab Docs: Dotenv variables](https://docs.gitlab.com/ci/variables/dotenv_variables/)
- [GitLab Docs: CI/CD inputs](https://docs.gitlab.com/ci/inputs/)
- [GitLab Docs: External secrets](https://docs.gitlab.com/ci/secrets/)
