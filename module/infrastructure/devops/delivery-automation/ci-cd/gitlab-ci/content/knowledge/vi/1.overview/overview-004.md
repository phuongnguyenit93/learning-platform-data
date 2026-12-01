# Phân biệt CI, continuous delivery và continuous deployment trong GitLab

Bài học này thuộc mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Sau bài học, bạn có thể giải thích ba khái niệm CI, continuous delivery và continuous deployment; nhận diện chúng trong một pipeline GitLab; và chọn cách kiểm soát bước phát hành production phù hợp với mức độ tin cậy của dự án.

## 1. Ba khái niệm mô tả ba mức độ tự động hóa khác nhau

CI là viết tắt của *Continuous Integration* (tích hợp liên tục). Continuous delivery (phân phối liên tục) và continuous deployment (triển khai liên tục) thường cùng được viết tắt là CD. Vì vậy, khi nói về CD, cần xác định đang nói đến delivery hay deployment.

### Continuous Integration — tích hợp liên tục

Tích hợp liên tục là thực hành đưa thay đổi mã nguồn vào nhánh dùng chung thường xuyên, sau đó tự động kiểm tra để phát hiện lỗi tích hợp sớm. Mỗi lần đẩy commit hoặc tạo/cập nhật merge request có thể kích hoạt pipeline.

Một pipeline CI thường thực hiện các công việc như:

- Cài đặt dependency và kiểm tra định dạng hoặc quy tắc mã nguồn.
- Biên dịch hoặc build ứng dụng.
- Chạy unit test, integration test và các kiểm tra chất lượng phù hợp.
- Trả kết quả về commit hoặc merge request để nhóm phát hiện lỗi trước khi hợp nhất.

Mục tiêu của CI là giữ cho nhánh tích hợp ở trạng thái có thể build và kiểm thử được, đồng thời rút ngắn thời gian phản hồi khi có thay đổi gây lỗi. CI không tự nó yêu cầu ứng dụng phải được triển khai lên production. Một dự án có thể thực hiện CI tốt dù mọi bước triển khai vẫn được tiến hành riêng.

### Continuous Delivery — phân phối liên tục

Phân phối liên tục mở rộng CI bằng cách tự động hóa các bước đưa thay đổi đã vượt qua kiểm tra đến trạng thái sẵn sàng phát hành. Pipeline có thể tạo gói phần mềm, lưu artifact, triển khai lên môi trường kiểm thử hoặc staging, rồi chạy smoke test và các kiểm tra sau triển khai.

Khi pipeline hoàn tất, phiên bản mới đã sẵn sàng để phát hành production. Tổ chức vẫn có thể yêu cầu người có thẩm quyền bấm nút triển khai, phê duyệt thay đổi hoặc chọn thời điểm phát hành. Điểm cốt lõi là việc chuẩn bị và xác minh bản phát hành đã được tự động hóa, còn quyết định đưa bản đó đến người dùng có thể vẫn do con người kiểm soát.

Ví dụ: mọi merge request đều chạy test; sau khi thay đổi được hợp nhất vào nhánh mặc định, GitLab build một artifact và tự động triển khai artifact đó lên staging. Nhóm phát hành kiểm tra kết quả rồi kích hoạt job triển khai production. Đây là một quy trình continuous delivery.

### Continuous Deployment — triển khai liên tục

Triển khai liên tục đi thêm một bước: mọi thay đổi vượt qua toàn bộ pipeline và các điều kiện phát hành đều được tự động triển khai lên production. Không có bước phê duyệt thủ công cho từng lần triển khai.

Điều này đòi hỏi hệ thống kiểm thử đủ tin cậy và khả năng quan sát production tốt. Nhóm cần có kiểm tra sức khỏe sau triển khai, theo dõi lỗi và độ trễ, cơ chế rollback hoặc roll-forward, cùng cách giảm tác động khi phát hành như canary deployment hay feature flag. Nếu thiếu các cơ chế này, việc tự động đưa mọi thay đổi lên production có thể làm tăng rủi ro vận hành.

Triển khai tự động lên staging chưa phải là continuous deployment. Thuật ngữ này nói đến việc tự động triển khai lên production sau khi thay đổi đáp ứng các điều kiện đã định.

### So sánh nhanh

| Khía cạnh | Continuous Integration | Continuous Delivery | Continuous Deployment |
| --- | --- | --- | --- |
| Trọng tâm | Tích hợp và kiểm tra thay đổi thường xuyên | Giữ phiên bản luôn sẵn sàng phát hành | Tự động đưa phiên bản đạt điều kiện lên production |
| Build và test | Tự động | Tự động | Tự động |
| Đóng gói artifact | Có thể có | Là một phần của luồng phát hành | Là một phần của luồng phát hành |
| Triển khai staging | Không bắt buộc | Thường được tự động hóa | Thường được tự động hóa |
| Triển khai production | Không được hàm ý | Có thể cần thao tác/phê duyệt thủ công | Tự động sau khi pipeline và chính sách cho phép |
| Vai trò của con người | Xem xét và hợp nhất thay đổi | Có thể quyết định thời điểm phát hành | Không phê duyệt thủ công từng lần triển khai |

## 2. GitLab CI/CD thể hiện các mức độ này như thế nào?

GitLab CI/CD cung cấp cơ chế chạy pipeline được định nghĩa trong `.gitlab-ci.yml`. Pipeline là tập hợp các job; mỗi job chứa những lệnh cần thực hiện và được GitLab Runner thực thi. Các job thường được nhóm vào stage để thể hiện thứ tự tổng quát của quy trình.

Một số thành phần thường dùng khi thiết kế pipeline:

| Thành phần | Vai trò trong pipeline |
| --- | --- |
| `workflow: rules` | Quyết định khi nào GitLab tạo pipeline, chẳng hạn với merge request hoặc nhánh mặc định. |
| `stages` | Khai báo các giai đoạn như kiểm tra, đóng gói và triển khai. Các stage chạy theo thứ tự khai báo; các job trong cùng stage có thể chạy song song. |
| `job` và `script` | Xác định công việc và các lệnh Runner cần thực thi. |
| `rules` | Quyết định job có được đưa vào pipeline hay không và có điều kiện chạy nào. |
| `needs` | Khai báo quan hệ phụ thuộc để job có thể bắt đầu khi các job cần thiết hoàn tất, kể cả khi không phải đợi toàn bộ stage trước. |
| `artifacts` | Lưu kết quả build hoặc báo cáo để job sau sử dụng và để nhóm truy xuất. |
| `environment` | Gắn job triển khai với môi trường như `staging` hoặc `production`, giúp theo dõi các lần triển khai. |
| `when: manual` | Tạo job cần người dùng kích hoạt thủ công, thường dùng làm cổng kiểm soát phát hành. |

Các thành phần này không tự quyết định dự án đang áp dụng CI, delivery hay deployment. Cách pipeline kết hợp chúng mới tạo nên quy trình tương ứng. Ví dụ, job test trên merge request thể hiện CI; tự động triển khai staging và giữ production ở trạng thái chờ phê duyệt thể hiện continuous delivery; tự động triển khai production sau khi mọi kiểm tra thành công thể hiện continuous deployment.

## 3. Ví dụ: pipeline continuous delivery có cổng production thủ công

> Ví dụ dưới đây minh họa một ứng dụng Node.js. Các lệnh triển khai và công cụ trong image cần được điều chỉnh theo hạ tầng thực tế của dự án.

```yaml
stages:
  - verify
  - package
  - deploy

workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never

unit_tests:
  stage: verify
  image: node:22
  script:
    - npm ci
    - npm test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

build_package:
  stage: package
  image: node:22
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 30 days
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_staging:
  stage: deploy
  image: alpine:3.21
  needs:
    - job: build_package
      artifacts: true
  script:
    - ./scripts/deploy.sh staging
  environment:
    name: staging
    url: https://staging.example.invalid
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_production:
  stage: deploy
  image: alpine:3.21
  needs:
    - job: build_package
      artifacts: true
    - job: deploy_staging
      artifacts: false
  script:
    - ./scripts/deploy.sh production
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

Luồng thực thi của ví dụ:

1. Khi có merge request, GitLab tạo pipeline và chạy `unit_tests`. Pipeline phản hồi sớm nếu kiểm thử thất bại.
2. Khi commit được đưa vào nhánh mặc định, pipeline chạy lại kiểm thử, sau đó `build_package` tạo thư mục `dist/` và lưu thành artifact.
3. `deploy_staging` nhận artifact từ job build và triển khai lên môi trường staging. Nhóm có thể bổ sung smoke test hoặc kiểm tra chấp nhận ngay sau bước này.
4. `deploy_production` chỉ xuất hiện dưới dạng job thủ công trên nhánh mặc định. `allow_failure: false` làm cho job thủ công trở thành cổng chặn pipeline cho đến khi được kích hoạt và hoàn tất. `resource_group: production` giúp tránh nhiều job cùng triển khai vào một môi trường production tại cùng thời điểm.

Đây là continuous delivery: build, kiểm tra và triển khai staging được tự động hóa; production đã có sẵn job phát hành nhưng vẫn cần người có thẩm quyền kích hoạt. `environment` giúp GitLab ghi nhận đích triển khai. Trong dự án thực tế, nên cấu hình protected environment, quyền triển khai và biến CI/CD được bảo vệ để giới hạn ai có thể phát hành.

Artifact được tạo một lần rồi chuyển tiếp qua các bước triển khai. Cách làm này giúp staging và production nhận cùng một phiên bản đã được kiểm thử. Không nên build lại một gói khác khi bấm triển khai production, vì gói mới có thể khác với gói đã được xác minh trên staging.

## 4. Chuyển từ continuous delivery sang continuous deployment

Nếu dự án đã có kiểm thử tự động đáng tin cậy, kiểm tra sau triển khai, giám sát và phương án khôi phục phù hợp, nhóm có thể tự động hóa job production. Trong ví dụ trên, thay điều kiện `when: manual` bằng `when: on_success`:

```yaml
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: on_success
```

Khi đó, sau khi `build_package` và `deploy_staging` hoàn tất thành công, GitLab tự chạy `deploy_production` mà không cần người dùng bấm nút. Đây là continuous deployment nếu không còn một bước phê duyệt thủ công khác cho từng lần phát hành và job thực sự triển khai lên production.

Việc đổi `when` không đủ để bảo đảm triển khai an toàn. Trước khi bật tự động production, cần xác minh ít nhất các điểm sau:

- Kiểm thử bao phủ các luồng nghiệp vụ quan trọng; pipeline có kiểm tra bảo mật và chất lượng phù hợp.
- Artifact có thể truy vết theo commit hoặc phiên bản, được lưu đủ lâu và được promote nhất quán giữa các môi trường.
- Secrets và thông tin xác thực triển khai được quản lý bằng CI/CD variables hoặc secret manager, có phạm vi và quyền truy cập phù hợp.
- Job triển khai có health check hoặc smoke test; nhóm theo dõi được lỗi, độ trễ và các chỉ số vận hành sau phát hành.
- Có phương án rollback hoặc roll-forward đã được kiểm chứng; có thể giới hạn phạm vi ảnh hưởng bằng canary hoặc feature flag.
- Quyền và chính sách của môi trường production phù hợp với mô hình phát hành tự động. Một quy trình còn yêu cầu phê duyệt thủ công cho mỗi lần triển khai vẫn là delivery có cổng phê duyệt.

## 5. Cách nhận diện quy trình trong một dự án

Khi đọc `.gitlab-ci.yml` hoặc xem pipeline trong GitLab, hãy lần theo thay đổi từ merge request đến production và trả lời ba câu hỏi:

1. Mỗi thay đổi có được tự động build và kiểm tra không? Nếu có, dự án đang thực hiện phần cốt lõi của CI.
2. Sau khi kiểm tra thành công, phiên bản có được đóng gói và đưa đến trạng thái sẵn sàng phát hành không? Nếu có, dự án đang tiến đến continuous delivery.
3. Job triển khai production có tự chạy khi mọi điều kiện thành công không, hay phải chờ người bấm nút/phê duyệt? Tự động triển khai production là continuous deployment; có cổng thủ công cho từng lần phát hành là continuous delivery.

Một số nhầm lẫn thường gặp cần tránh:

- Gọi mọi pipeline có chữ CI/CD là continuous deployment. Tên gọi không cho biết job production có tự chạy hay không; phải kiểm tra điều kiện thực tế.
- Cho rằng tự động deploy lên staging đồng nghĩa với continuous deployment. Continuous deployment đề cập đến production.
- Dùng job thủ công nhưng để pipeline không bị chặn ngoài ý muốn. Khi cần cổng phát hành bắt buộc, hãy khai báo rõ `allow_failure: false` và kiểm tra hành vi của job trong GitLab.
- Build lại artifact ở bước production. Hãy promote cùng artifact đã được kiểm thử để bảo đảm tính nhất quán và khả năng truy vết.
- Tự động deploy production mà thiếu giám sát và khôi phục. Pipeline xanh chỉ cho biết các bước đã khai báo thành công; hệ thống vẫn cần được kiểm tra sau triển khai.

## 6. Tình huống tự kiểm tra

**Tình huống 1:** Mỗi merge request chạy unit test và kiểm tra chất lượng. Khi merge vào nhánh mặc định, pipeline build ứng dụng, deploy staging tự động, sau đó chờ quản lý phát hành bấm job production. Quy trình này thuộc loại nào?

**Trả lời:** Đây là CI kết hợp continuous delivery. Production vẫn có cổng phát hành thủ công nên chưa phải continuous deployment.

**Tình huống 2:** Pipeline tự động chạy test, build, deploy staging, kiểm tra sức khỏe staging và deploy production ngay khi tất cả bước đều thành công. Không có phê duyệt thủ công cho từng lần phát hành. Quy trình này thuộc loại nào?

**Trả lời:** Đây là continuous deployment, với điều kiện job cuối thực sự triển khai lên production và các chính sách môi trường không thêm cổng phê duyệt thủ công.

**Tình huống 3:** Nhóm có job `deploy_production` với `when: manual`. Pipeline đã hoàn tất mọi bước kiểm tra nhưng bản phát hành chưa được đưa lên production. Điều gì đang được tự động hóa và điều gì còn do con người quyết định?

**Trả lời:** Nhóm đã tự động hóa việc tích hợp, kiểm tra và chuẩn bị bản phát hành; con người vẫn quyết định thời điểm triển khai production. Đây là mô hình continuous delivery.

## Kết luận

CI tập trung vào tích hợp và phản hồi kiểm thử sớm. Continuous delivery bảo đảm thay đổi đã kiểm tra có thể phát hành, trong khi continuous deployment tự động đưa thay đổi đạt điều kiện lên production. Trong GitLab, có thể nhận diện khác biệt này bằng cách xem pipeline kích hoạt từ đâu, job nào tạo artifact, job triển khai gắn với environment nào và job production chạy tự động hay cần thao tác thủ công. Chọn mức tự động hóa phù hợp với độ tin cậy của kiểm thử, khả năng giám sát và năng lực khôi phục của hệ thống.
