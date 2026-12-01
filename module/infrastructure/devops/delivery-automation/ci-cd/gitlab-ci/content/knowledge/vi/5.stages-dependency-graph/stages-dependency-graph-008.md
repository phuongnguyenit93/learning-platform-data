# Nhận diện đường găng và tránh tuần tự hóa không cần thiết

Một pipeline GitLab CI/CD có thể chứa nhiều job build, kiểm thử, phân tích mã nguồn, đóng gói và triển khai. Cấu hình stage quyết định thứ tự tổng quát giữa các nhóm job; quan hệ phụ thuộc quyết định job nào thực sự phải chờ job nào. Nếu mọi job đều bị buộc chờ toàn bộ stage trước dù chúng không phụ thuộc vào nhau, pipeline sẽ mất thời gian chờ không cần thiết.

Bài học thuộc chương **Stage và đồ thị phụ thuộc** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói, triển khai, quản lý artifact, cache, secrets, merge request và môi trường phát hành. Biết nhận diện đường găng giúp rút ngắn thời gian phản hồi mà vẫn giữ các điều kiện chất lượng và an toàn trước khi phát hành.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt thứ tự stage với quan hệ phụ thuộc thực tế giữa các job.
- Đọc pipeline như một đồ thị có hướng không chu trình (DAG).
- Tính đường găng và ước lượng thời gian tối thiểu của pipeline.
- Dùng `needs` để cho phép job bắt đầu ngay khi các prerequisite hoàn tất.
- Quản lý việc tải artifact khi dùng `needs` và tránh tạo phụ thuộc không cần thiết.
- Nhận diện trường hợp nên giữ stage barrier để bảo đảm chất lượng hoặc an toàn.

## 1. Stage tạo thứ tự tổng quát

Trong `.gitlab-ci.yml`, `stages` khai báo thứ tự các giai đoạn của pipeline. Nếu không có quan hệ DAG làm thay đổi thứ tự thực thi, GitLab chạy các stage theo thứ tự khai báo. Các job trong cùng một stage có thể chạy song song; stage kế tiếp chỉ bắt đầu sau khi các job cần thiết trong stage hiện tại hoàn tất.

Ví dụ:

```yaml
stages:
  - build
  - test
  - package
  - deploy

build_app:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/

unit_tests:
  stage: test
  script:
    - npm ci
    - npm test

lint:
  stage: test
  script:
    - npm ci
    - npm run lint

package_app:
  stage: package
  script:
    - ./scripts/package.sh

deploy_app:
  stage: deploy
  script:
    - ./scripts/deploy.sh
```

Trong cấu hình này, `unit_tests` và `lint` có thể chạy cùng lúc vì cùng thuộc stage `test`. Tuy nhiên, `package_app` phải chờ cả hai job trong stage `test` kết thúc, kể cả khi việc đóng gói chỉ cần đầu ra từ `build_app`. Đây là rào cản stage (stage barrier).

Stage giúp pipeline dễ đọc và thể hiện các giai đoạn nghiệp vụ, nhưng thứ tự stage không phải lúc nào cũng là toàn bộ quan hệ phụ thuộc thật. Khi một job chỉ cần một vài job cụ thể hoàn tất, có thể biểu diễn quan hệ đó trực tiếp bằng `needs`.

## 2. Mô hình pipeline dưới dạng đồ thị phụ thuộc

Đồ thị phụ thuộc là một đồ thị có hướng. Mỗi đỉnh đại diện cho một job; một cạnh từ job A đến job B có nghĩa B phải chờ A hoàn tất trước khi bắt đầu. Pipeline hợp lệ phải không có chu trình phụ thuộc, vì một chu trình khiến các job chờ lẫn nhau.

Ví dụ một ứng dụng có các công việc:

- `compile_app`: biên dịch mã nguồn.
- `unit_tests`: chạy kiểm thử đơn vị.
- `lint`: phân tích phong cách và lỗi tĩnh.
- `package_app`: đóng gói đầu ra build.
- `deploy_app`: triển khai khi gói đã sẵn sàng và các kiểm tra bắt buộc thành công.

Nếu các prerequisite thực tế là như vậy, đồ thị có thể biểu diễn như sau:

```mermaid
flowchart LR
    A["compile_app"] --> D["package_app"]
    B["unit_tests"] --> E["deploy_app"]
    C["lint"] --> E
    D --> E
```

Trong ví dụ này, `unit_tests` và `lint` kiểm tra mã nguồn nên độc lập với bước biên dịch. `package_app` cần đầu ra do `compile_app` tạo ra. `deploy_app` cần cả gói phát hành lẫn kết quả hai bước kiểm tra, vì đây là điểm kết hợp các điều kiện trước khi phát hành.

Không nên thêm một cạnh chỉ vì hai job được đặt ở hai stage liền nhau. Chỉ thêm phụ thuộc khi job sau thực sự cần đầu ra, trạng thái hoặc điều kiện do job trước tạo ra. Ngược lại, bỏ sót một prerequisite có thể khiến triển khai chạy trước khi kiểm thử hoặc kiểm tra bảo mật hoàn tất.

## 3. Đường găng là gì?

Đường găng (critical path) là đường đi có tổng thời lượng lớn nhất trong đồ thị phụ thuộc từ điểm bắt đầu đến khi pipeline hoàn tất. Với giả định các job có đủ runner để chạy song song ngay khi được phép, thời gian tối thiểu của pipeline bị giới hạn bởi tổng thời lượng trên đường găng.

Có thể tính thời điểm hoàn tất sớm nhất của từng job theo quy tắc: thời điểm bắt đầu sớm nhất của job bằng thời điểm hoàn tất muộn nhất trong các prerequisite; thời điểm hoàn tất bằng thời điểm bắt đầu cộng thời lượng job. Với job không có prerequisite, thời điểm bắt đầu sớm nhất là 0. Thời điểm hoàn tất của pipeline là thời điểm hoàn tất lớn nhất trong các job cuối.

Giả sử thời lượng trung bình của các job như sau:

| Job | Thời lượng giả định |
| --- | ---: |
| `compile_app` | 4 phút |
| `unit_tests` | 6 phút |
| `lint` | 2 phút |
| `package_app` | 3 phút |
| `deploy_app` | 2 phút |

Với stage barrier của ví dụ đầu tiên, thời gian gần đúng là:

\[
T_{stages} = 4 + \max(6, 2) + 3 + 2 = 15\text{ phút}
\]

Hai job kiểm thử và lint chạy song song, nên stage test mất khoảng 6 phút theo job lâu nhất. Dù `package_app` chỉ cần kết quả build, nó vẫn phải chờ stage test kết thúc.

Với đồ thị phụ thuộc ở trên, compile và hai bước kiểm tra có thể chạy song song ngay khi pipeline bắt đầu. Sau khi compile xong, đóng gói chạy; deploy đợi gói phát hành cùng hai bước kiểm tra hoàn tất:

\[
T_{DAG} = \max(4 + 3, 6, 2) + 2 = 9\text{ phút}
\]

Đường găng là `compile_app → package_app → deploy_app`, có tổng thời lượng 9 phút. Hai đường còn lại ngắn hơn: `unit_tests → deploy_app` mất 8 phút; `lint → deploy_app` mất 4 phút.

> Đây là phép ước lượng với thời lượng cố định, runner sẵn sàng và không có thời gian xếp hàng. Thời gian thực tế còn phụ thuộc số runner, giới hạn concurrency, thời gian tải image/dependency, cache, mạng và biến động thời lượng job.

Để rút ngắn pipeline, trước hết tìm job nằm trên đường găng. Tối ưu một job ngoài đường găng có thể cải thiện tài nguyên hoặc độ ổn định, nhưng không nhất thiết giảm thời gian hoàn tất toàn pipeline. Tối ưu một job trên đường găng thường có tác động trực tiếp hơn.

## 4. Dùng `needs` để mô tả prerequisite thật

Khóa `needs` cho phép một job được lên lịch khi các job được liệt kê đã hoàn tất, thay vì phải chờ mọi job ở stage trước. Nhờ đó, pipeline có thể chạy theo đồ thị DAG trong khi vẫn giữ tên stage để tổ chức và hiển thị các nhóm công việc.

Ví dụ sau triển khai đồ thị ở phần trên:

```yaml
stages:
  - build
  - test
  - package
  - deploy

default:
  image: node:22-alpine

compile_app:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week

unit_tests:
  stage: test
  needs: []
  script:
    - npm ci
    - npm test

lint:
  stage: test
  needs: []
  script:
    - npm ci
    - npm run lint

package_app:
  stage: package
  needs:
    - job: compile_app
      artifacts: true
  script:
    - tar -czf release.tar.gz dist/
  artifacts:
    paths:
      - release.tar.gz
    expire_in: 1 week

deploy_app:
  stage: deploy
  needs:
    - job: package_app
      artifacts: true
    - job: unit_tests
      artifacts: false
    - job: lint
      artifacts: false
  script:
    - ./scripts/deploy.sh release.tar.gz
```

Ví dụ giả định repository có các lệnh `npm run build`, `npm test`, `npm run lint` và script triển khai phù hợp. Các bước test và lint trong ví dụ kiểm tra mã nguồn nên dùng `needs: []` để chạy độc lập ngay từ đầu. Nếu integration test hoặc một bước kiểm tra khác cần đầu ra đã biên dịch, hãy thay `needs: []` bằng dependency tới `compile_app` và đặt `artifacts: true` để nhận thư mục `dist/`. Hãy thay image, lệnh và công cụ theo ứng dụng thực tế.

Các quan hệ quan trọng:

- `unit_tests` và `lint` không phụ thuộc đầu ra build, nên `needs: []` cho phép chúng bắt đầu ngay khi pipeline được tạo.
- `package_app` cần thư mục `dist/` do `compile_app` tạo ra, nên tải artifact bằng `artifacts: true`.
- `deploy_app` cần gói `release.tar.gz` từ `package_app`, đồng thời phải đợi `unit_tests` và `lint` thành công. Hai job kiểm tra không cần chuyển file, vì vậy đặt `artifacts: false`.

Ngay khi pipeline được tạo, `unit_tests` và `lint` có thể chạy cùng `compile_app`. Khi compile xong, `package_app` bắt đầu mà không cần chờ hai bước kiểm tra. `deploy_app` chỉ bắt đầu khi cả ba prerequisite đã hoàn tất. Điều này giảm thời gian chờ giữa các stage mà vẫn giữ điều kiện kiểm thử trước triển khai.

## 5. Quản lý artifact khi dùng `needs`

Artifact là đầu ra được một job lưu lại để tải xuống hoặc chuyển cho job khác. Khi một job dùng `needs`, GitLab mặc định tải artifact từ các job được liệt kê trong `needs`. Có thể điều khiển hành vi này bằng thuộc tính `artifacts` của từng mục:

```yaml
needs:
  - job: build_app
    artifacts: true
  - job: unit_tests
    artifacts: false
```

Trong ví dụ này, job nhận artifact từ `build_app`, nhưng chỉ chờ `unit_tests` hoàn tất và không tải artifact của job kiểm thử. Nếu không cần artifact từ một prerequisite, đặt `artifacts: false` để tránh truyền file thừa và giảm thời gian tải.

Khi một job dùng `needs`, hãy khai báo rõ tất cả job mà nó cần chờ và artifact cần nhận. Đừng dựa vào giả định rằng nó sẽ tự tải artifact từ mọi job ở stage trước như hành vi stage-based mặc định.

Không kết hợp `needs` và `dependencies` trong cùng một job. Dùng `needs` để biểu diễn quan hệ DAG và chọn artifact cần tải trong từng mục `needs`.

## 6. Các trường hợp đặc biệt của `needs`

### Job không có prerequisite: `needs: []`

Nếu một job hoàn toàn độc lập, có thể dùng danh sách rỗng:

```yaml
static_docs_check:
  stage: test
  needs: []
  script:
    - ./scripts/check-docs.sh
```

Job này có thể bắt đầu ngay khi pipeline được tạo, không phải chờ stage trước; nó cũng không tự tải artifact từ các job trước đó. Chỉ dùng cách này nếu công việc thực sự không cần đầu ra hoặc điều kiện từ job khác. Nếu script cần file do build tạo, phải khai báo prerequisite tương ứng trong `needs` và bật tải artifact cho job cung cấp file.

### Prerequisite chỉ xuất hiện trong một số pipeline: `optional`

Nếu một job được thêm vào pipeline theo `rules` và đôi khi không tồn tại, job phụ thuộc có thể dùng `optional: true`:

```yaml
deploy_preview:
  stage: deploy
  needs:
    - job: package_app
      artifacts: true
    - job: collect_preview_metadata
      optional: true
      artifacts: false
  script:
    - ./scripts/deploy-preview.sh release.tar.gz
```

`optional: true` cho phép pipeline được tạo khi `collect_preview_metadata` không được thêm vào pipeline. Nếu job đó có mặt, `deploy_preview` vẫn chờ nó. `package_app` vẫn là prerequisite bắt buộc và cung cấp gói phát hành. Chỉ đánh dấu optional khi việc thiếu job là một trường hợp hợp lệ theo thiết kế. Không dùng `optional` để bỏ qua kiểm thử hoặc kiểm tra bảo mật bắt buộc.

## 7. Khi nào nên giữ stage barrier?

Không phải mọi rào cản stage đều là lãng phí. Có những điểm kiểm soát cần đợi toàn bộ một nhóm kiểm tra hoàn thành trước khi tiếp tục, chẳng hạn:

- Chỉ đóng gói bản phát hành sau khi toàn bộ unit test và integration test đạt.
- Chỉ triển khai sau khi security scan, license check và kiểm thử chấp nhận hoàn tất.
- Chỉ chạy migration hoặc phát hành khi bước phê duyệt thủ công đã được thực hiện.
- Giới hạn tải trên hệ thống tích hợp hoặc môi trường dùng chung bằng cách chủ động chạy tuần tự.

Hãy giữ prerequisite thể hiện điều kiện nghiệp vụ hoặc kiểm soát rủi ro. Có thể dùng `needs` để bỏ qua việc chờ các job không liên quan, nhưng không bỏ các cạnh bảo vệ chất lượng chỉ để pipeline nhanh hơn.

## 8. Cách tìm điểm tuần tự hóa không cần thiết

Khi pipeline chạy lâu, hãy xem pipeline graph và thời lượng từng job để tìm các khoảng chờ:

1. Xác định job dài nhất và các job nằm trên chuỗi prerequisite dẫn đến deploy hoặc đầu ra cuối cùng.
2. So sánh thời điểm một job thực sự cần bắt đầu với thời điểm stage trước hoàn tất.
3. Kiểm tra job đang chờ toàn bộ stage hay chỉ chờ một vài prerequisite.
4. Nếu job chỉ cần một số kết quả cụ thể, cân nhắc khai báo `needs` cho đúng các job đó.
5. Đánh giá artifact: chỉ tải những file cần thiết và đặt `artifacts: false` cho prerequisite chỉ dùng để đồng bộ thứ tự.
6. Chạy lại pipeline và so sánh thời lượng, thời gian chờ runner, kết quả kiểm thử và tính đúng đắn của đầu ra.

Đừng chỉ so sánh tổng thời gian một lần chạy. Thời lượng job thay đổi theo cache, tải runner, mạng và kích thước thay đổi trong mã nguồn. Hãy xem nhiều lần chạy đại diện và so sánh cùng loại pipeline, chẳng hạn cùng nhánh và cùng loại runner.

### Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| Job vẫn chờ đến khi stage trước hoàn tất | Job chưa khai báo `needs`, hoặc dependency được khai báo vẫn chưa hoàn thành | Kiểm tra pipeline graph và danh sách prerequisite thực sự |
| Pipeline không tạo được vì `needs` tham chiếu job không tồn tại | Job được tham chiếu bị loại bởi `rules` hoặc chỉ được tạo trong một số loại pipeline | Đồng bộ điều kiện tạo job hoặc dùng `optional: true` khi việc vắng mặt là hợp lệ |
| File đầu ra không có trong job phụ thuộc | Artifact không được tạo, đường dẫn sai hoặc mục `needs` đặt `artifacts: false` | Kiểm tra `artifacts:paths`, log upload/download và đặt `artifacts: true` khi cần |
| Job chạy sớm trước khi kiểm thử bắt buộc hoàn tất | Thiếu cạnh `needs` từ job kiểm thử đến job phát hành | Thêm prerequisite bắt buộc vào `needs` của job phát hành |
| Pipeline có nhiều job song song nhưng không nhanh hơn | Runner không đủ concurrency hoặc thời gian xếp hàng/tải dependency chiếm ưu thế | Kiểm tra giới hạn runner, cache, image và thời gian chờ |
| Cấu hình phụ thuộc phức tạp, khó bảo trì | Khai báo nhiều cạnh không cần thiết hoặc dùng `needs` không theo quan hệ dữ liệu thực tế | Rút gọn đồ thị, đặt tên job rõ ràng và ghi nhận lý do của prerequisite quan trọng |

## Checklist hoàn thành

- [ ] Phân biệt được stage barrier với dependency giữa hai job.
- [ ] Đọc được một đồ thị DAG và xác định prerequisite của từng job.
- [ ] Tính được đường găng từ thời lượng các job.
- [ ] Dùng `needs` để cho phép công việc độc lập chạy sớm hơn.
- [ ] Chọn `artifacts: true` hoặc `artifacts: false` theo nhu cầu dữ liệu.
- [ ] Dùng `needs: []` và `optional: true` đúng trường hợp.
- [ ] Giữ đầy đủ các prerequisite cần thiết cho kiểm thử, bảo mật và phê duyệt trước phát hành.

Khi mô hình hóa được đường găng và prerequisite thật, bạn có thể tổ chức pipeline để các job độc lập chạy song song, các job phụ thuộc bắt đầu đúng thời điểm và các cổng kiểm soát chất lượng vẫn được giữ nguyên.
