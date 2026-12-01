# Quan hệ giữa project, repository, pipeline, job và runner

GitLab CI/CD tổ chức quy trình tự động hóa quanh năm khái niệm có liên hệ chặt chẽ: **project**, **repository**, **pipeline**, **job** và **runner**. Project là không gian quản lý một sản phẩm hoặc dịch vụ; repository lưu mã nguồn và lịch sử thay đổi; pipeline mô tả một lần chạy quy trình CI/CD; job là công việc cụ thể trong lần chạy đó; runner nhận và thực thi job.

Khi hiểu rõ vai trò của từng thành phần, người học có thể lần theo một thay đổi từ lúc được commit vào Git đến khi mã nguồn được kiểm thử, đóng gói và triển khai. Đây cũng là nền tảng để đọc, viết và xử lý sự cố trong file `.gitlab-ci.yml`.

## 1. Nhìn toàn cảnh mối quan hệ

Các thành phần có thể được hình dung theo luồng sau:

```mermaid
flowchart TD
    P[GitLab project] --> R[Git repository]
    P --> C[CI/CD configuration<br/>.gitlab-ci.yml]
    R -->|Commit, push, merge request| T[Pipeline trigger]
    C -->|Defines workflow and jobs| PL[Pipeline instance]
    T --> PL
    PL --> J[Jobs grouped by stages and dependencies]
    J -->|Waits for an eligible runner| RUN[GitLab Runner]
    RUN --> EX[Executor and execution environment]
    EX --> OUT[Logs, status, artifacts]
    OUT --> PL
```

Project là phạm vi quản lý chung. Repository và file cấu hình CI/CD cung cấp mã nguồn cùng quy tắc tự động hóa. Khi một sự kiện phù hợp xảy ra, GitLab tạo một pipeline theo cấu hình. Pipeline chứa các job. Mỗi job được giao cho một runner phù hợp để thực thi. Kết quả chạy được gửi lại GitLab và góp phần xác định trạng thái của job cũng như toàn pipeline.

Một project có thể có nhiều pipeline theo thời gian. Mỗi pipeline có thể chứa nhiều job, và cùng một định nghĩa job có thể được thực thi nhiều lần trong các pipeline khác nhau. Một runner có thể phục vụ nhiều job hoặc nhiều project tùy phạm vi đăng ký và cấu hình quản trị.

## 2. Project và repository: phạm vi quản lý và nơi lưu mã nguồn

### Project là gì?

Trong GitLab, **project** là đơn vị quản lý một sản phẩm, dịch vụ hoặc thành phần phần mềm. Project thường chứa repository Git chính cùng các chức năng cộng tác và CI/CD liên quan, chẳng hạn:

- Branch, commit, tag và file mã nguồn trong repository.
- Merge request để đề xuất, thảo luận và xem xét thay đổi.
- Issue, milestone và thông tin lập kế hoạch công việc.
- Pipeline, job, log và artifact của các lần chạy CI/CD.
- Cấu hình CI/CD, biến môi trường, quyền truy cập, môi trường triển khai và các thiết lập khác.

Project thuộc một namespace của người dùng hoặc group. Namespace giúp tổ chức quyền sở hữu và đường dẫn của project. Trong bài này, project được xem là nơi tập hợp mã nguồn, cấu hình và hoạt động phát triển của một sản phẩm.

### Repository là gì?

**Repository** (kho mã nguồn) là nơi Git lưu các file được quản lý phiên bản cùng lịch sử thay đổi. Repository ghi nhận các commit, branch và tag để nhóm phát triển có thể theo dõi, so sánh, kết hợp hoặc khôi phục thay đổi.

Trong một project GitLab thông thường, repository chính chứa mã nguồn ứng dụng và các file cấu hình liên quan. File `.gitlab-ci.yml` thường nằm ở thư mục gốc của repository. File này được quản lý bằng Git như các file khác, vì vậy mỗi commit có thể mang theo một phiên bản cấu hình CI/CD tương ứng.

### Phân biệt project và repository

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Project | Nhóm phát triển quản lý sản phẩm và quy trình ở đâu? | Project `payment-service` trên GitLab, có merge request, issue, pipeline và thiết lập CI/CD. |
| Repository | Mã nguồn và lịch sử phiên bản được lưu ở đâu? | Repository của `payment-service`, có các branch `main`, `feature/refund` và những commit tương ứng. |

Repository là một phần quan trọng của project, còn project cung cấp phạm vi quản lý rộng hơn. Vì thế, khi nói “pipeline của project”, ta đang nói đến pipeline được GitLab quản lý trong project đó; khi nói “commit trong repository”, ta đang nói đến một thay đổi đã được ghi nhận trong lịch sử Git.

## 3. Pipeline: một lần thực thi quy trình CI/CD

**Pipeline** là một lần chạy quy trình được GitLab tạo ra dựa trên cấu hình CI/CD. Pipeline không phải là file `.gitlab-ci.yml`: file YAML mô tả cách tổ chức công việc, còn pipeline là một phiên thực thi cụ thể của mô tả đó.

Pipeline có thể được kích hoạt bởi nhiều sự kiện, ví dụ:

- Developer push commit lên branch.
- Một merge request được tạo hoặc cập nhật, nếu cấu hình cho phép chạy merge request pipeline.
- Một lịch chạy được thiết lập trước (schedule).
- Người dùng chủ động chạy pipeline từ giao diện GitLab hoặc thông qua API, trigger hay một pipeline khác.

Sự kiện kích hoạt cung cấp ngữ cảnh cho pipeline, chẳng hạn branch, commit, merge request hoặc loại nguồn chạy. GitLab đọc cấu hình CI/CD tương ứng và đánh giá các quy tắc để quyết định có tạo pipeline hay không, cũng như những job nào sẽ xuất hiện trong pipeline.

### Stage và thứ tự công việc

Pipeline thường chia job thành các **stage** để biểu diễn những chặng lớn của quy trình. Một luồng quen thuộc là:

1. `verify`: kiểm tra định dạng, phân tích tĩnh và chạy test.
2. `build`: biên dịch hoặc tạo gói ứng dụng.
3. `deploy`: đưa phiên bản đã kiểm tra đến môi trường đích.

Theo hành vi mặc định, các stage chạy theo thứ tự khai báo. Những job trong cùng một stage có thể chạy song song nếu có runner phù hợp và còn năng lực thực thi. Stage sau thường chỉ bắt đầu khi các job cần thiết ở stage trước hoàn tất thành công.

Với `needs`, một job có thể khai báo phụ thuộc trực tiếp vào job khác để tạo luồng thực thi dạng DAG (directed acyclic graph). Cách này cho phép một số job bắt đầu sớm hơn mà không phải chờ toàn bộ stage trước kết thúc. Khi dùng `needs`, cần thiết kế quan hệ phụ thuộc rõ ràng để pipeline dễ hiểu và không sử dụng đầu ra chưa sẵn sàng.

### Pipeline được tạo như thế nào?

Hai nhóm quy tắc thường bị nhầm lẫn:

- `workflow: rules` quyết định pipeline có được tạo cho một sự kiện hay không.
- `rules` ở cấp job quyết định job có được đưa vào pipeline đã tạo hay không, dựa trên ngữ cảnh như loại pipeline, branch hoặc thay đổi file.

Ví dụ, một cấu hình có thể chỉ tạo pipeline cho branch chính và merge request; bên trong pipeline, job triển khai có thể chỉ xuất hiện khi commit thuộc branch phát hành. Do đó, việc không thấy pipeline và việc có pipeline nhưng thiếu một job là hai tình huống khác nhau, cần kiểm tra ở hai cấp quy tắc khác nhau.

## 4. Job: một đơn vị công việc trong pipeline

**Job** là đơn vị công việc mà GitLab lên lịch và giao cho runner thực hiện. Một job thường chứa lệnh trong `script` và có thể khai báo thêm stage, image, tags, biến, điều kiện chạy, thời gian chờ, artifact hoặc quan hệ phụ thuộc.

Ví dụ về các job trong quy trình phát triển ứng dụng:

- `lint`: kiểm tra quy tắc định dạng và chất lượng mã nguồn.
- `unit_tests`: chạy kiểm thử đơn vị.
- `build_app`: biên dịch hoặc tạo thư mục đầu ra.
- `publish_image`: đóng gói và đẩy image lên registry.
- `deploy_staging`: triển khai phiên bản lên môi trường thử nghiệm.

Mỗi job có trạng thái riêng như pending, running, success, failed, canceled hoặc skipped. Pipeline tổng hợp kết quả của các job và quy tắc phụ thuộc để thể hiện trạng thái chung. Một job thất bại có thể làm pipeline thất bại và ngăn các công việc phụ thuộc tiếp tục, trừ khi cấu hình có quy tắc xử lý lỗi phù hợp.

### Job sử dụng runner như thế nào?

Khi một job sẵn sàng chạy, GitLab đưa job vào hàng đợi. Runner đang hoạt động, có quyền nhận job và đáp ứng các điều kiện của job có thể nhận công việc đó. Job không được gắn cố định với một máy cụ thể trong file YAML; GitLab chọn runner đủ điều kiện tại thời điểm lập lịch.

Một số thuộc tính thường ảnh hưởng đến cách job được thực thi:

- `script`: các lệnh runner phải chạy.
- `stage`: nhóm công việc và thứ tự mặc định trong pipeline.
- `image`: môi trường container dùng để chạy job với executor hỗ trợ image, chẳng hạn Docker hoặc Kubernetes.
- `tags`: nhãn dùng để khớp job với runner; runner phải có đủ các tag được khai báo trong job.
- `artifacts`: đầu ra job cần lưu lại để tải xuống hoặc chuyển cho công việc tiếp theo.
- `cache`: dữ liệu có thể tái sử dụng giữa các lần chạy để giảm thời gian tải hoặc chuẩn bị phụ thuộc.
- `needs`: các job mà công việc hiện tại phụ thuộc trực tiếp.

Artifact và cache phục vụ hai mục đích khác nhau. Artifact giữ lại kết quả do job tạo ra, chẳng hạn thư mục `dist/`, báo cáo test hoặc gói cài đặt. Cache hỗ trợ tăng tốc bằng cách tái sử dụng dữ liệu có thể tạo lại, chẳng hạn thư mục tải dependency. Không nên dựa vào cache như nơi lưu trữ duy nhất cho đầu ra bắt buộc của pipeline.

## 5. Runner: thành phần thực thi job

**GitLab Runner** là ứng dụng chạy trên máy chủ, máy ảo, máy cá nhân hoặc hạ tầng container để nhận và thực thi job từ GitLab. Runner được đăng ký với GitLab và liên hệ với GitLab để nhận công việc, gửi log, trạng thái và các đầu ra được cấu hình.

Runner là thành phần thực thi. Nó không định nghĩa pipeline, không quyết định nội dung kiểm thử cần chạy và không thay thế repository. Những quyết định đó đến từ cấu hình CI/CD, ngữ cảnh pipeline và job. Runner cung cấp năng lực tính toán cùng môi trường cần thiết để thực hiện các lệnh của job.

### Phạm vi runner

GitLab hỗ trợ các phạm vi runner phổ biến:

- **Instance runner**: được quản trị ở cấp GitLab instance và có thể phục vụ nhiều project theo chính sách của instance.
- **Group runner**: được gắn với group và có thể dùng bởi các project đủ điều kiện trong group đó.
- **Project runner**: được gắn với một project cụ thể.

Phạm vi runner giúp tổ chức năng lực thực thi, quyền truy cập và mức độ cô lập giữa các nhóm hoặc project. Quản trị viên cần chọn phạm vi phù hợp với yêu cầu bảo mật, chi phí và khả năng dùng chung hạ tầng.

### Executor và môi trường thực thi

Runner sử dụng một **executor** để xác định job chạy ở đâu và bằng cách nào. Một số executor thường gặp:

| Executor | Cách thực thi | Trường hợp sử dụng |
|---|---|---|
| Shell | Chạy lệnh trực tiếp trong môi trường hệ điều hành của máy cài runner. | Job cần công cụ có sẵn trên máy hoặc môi trường nội bộ được quản lý chặt. |
| Docker | Chạy job trong container dựa trên image được cấu hình. | Cần môi trường nhất quán, dễ tái tạo giữa các job. |
| Kubernetes | Tạo workload/pod để thực thi job trên Kubernetes. | Hạ tầng CI cần mở rộng linh hoạt trên cụm Kubernetes. |

Executor ảnh hưởng đến môi trường, cách cô lập và các tùy chọn mà job có thể sử dụng. Chẳng hạn, thuộc tính `image` trong job được hỗ trợ bởi một số executor như Docker và Kubernetes; Shell executor chạy trực tiếp trên máy nên không tạo môi trường container từ `image` theo cách đó.

### Tag và điều kiện nhận job

Job có thể khai báo `tags` để yêu cầu runner có những tag tương ứng. Ví dụ, job có tag `docker-linux` chỉ được runner được cấu hình tag phù hợp nhận. Tag giúp định tuyến công việc đến runner có hệ điều hành, công cụ hoặc năng lực mong muốn.

Ngoài tag, khả năng nhận job còn phụ thuộc vào phạm vi runner, trạng thái hoạt động, thiết lập có nhận job không gắn tag hay không, giới hạn concurrency và chính sách runner được bảo vệ đối với branch hoặc tag được bảo vệ. Vì vậy, một runner đang online vẫn có thể không đủ điều kiện chạy một job cụ thể.

## 6. Ví dụ: một commit đi qua pipeline

Giả sử project `web-store` lưu ứng dụng Node.js trong repository Git. Nhóm muốn kiểm tra mã nguồn trước, sau đó mới build ứng dụng. File `.gitlab-ci.yml` có thể khai báo:

```yaml
stages:
  - verify
  - build

lint:
  stage: verify
  image: node:22-alpine
  tags:
    - docker-linux
  script:
    - npm ci
    - npm run lint

unit_tests:
  stage: verify
  image: node:22-alpine
  tags:
    - docker-linux
  script:
    - npm ci
    - npm test

build_app:
  stage: build
  image: node:22-alpine
  tags:
    - docker-linux
  script:
    - npm ci
    - npm run build
  artifacts:
    paths:
      - dist/
    expire_in: 1 week
```

Ví dụ giả định repository có `package-lock.json`, các script `lint`, `test`, `build` đã được khai báo trong `package.json`, và project có runner dùng executor hỗ trợ Docker với tag `docker-linux`. Tag trong ví dụ phải được thay bằng tag thực tế đã cấu hình cho runner của môi trường.

Khi developer push commit lên branch và sự kiện đó được cấu hình cho phép tạo pipeline, luồng xử lý diễn ra như sau:

1. **Project và repository**: commit mới được lưu trong repository thuộc project `web-store`. File `.gitlab-ci.yml` ở phiên bản commit đó cung cấp cấu hình CI/CD.
2. **Pipeline**: GitLab tạo một pipeline cho sự kiện push và đánh giá cấu hình để xác định các job cần chạy.
3. **Jobs và stages**: pipeline có hai job `lint` và `unit_tests` trong stage `verify`, cùng job `build_app` trong stage `build`. Hai job kiểm tra có thể chạy đồng thời nếu có đủ runner.
4. **Runner**: từng job được đưa vào hàng đợi. Runner phù hợp với phạm vi, tag và các chính sách khác nhận job rồi dùng executor để tạo môi trường chạy.
5. **Kết quả**: runner thực thi các lệnh, gửi log và trạng thái về GitLab. Nếu các job ở stage `verify` thành công, `build_app` có thể chạy. Thư mục `dist/` được lưu thành artifact của job build trong thời hạn một tuần.

Qua ví dụ này, có thể thấy một project không tương đương với một pipeline. Project tồn tại lâu dài để quản lý sản phẩm; repository lưu nhiều phiên bản mã nguồn; mỗi sự kiện phù hợp có thể tạo một pipeline mới; pipeline tạo các job; runner thực thi từng job theo điều kiện phù hợp.

## 7. Cách xác định vấn đề theo từng thành phần

Khi pipeline không hoạt động như mong đợi, hãy xác định sự cố xuất hiện ở tầng nào:

| Hiện tượng | Thành phần cần kiểm tra | Hướng kiểm tra |
|---|---|---|
| Push code nhưng không thấy pipeline | Project, repository và quy tắc tạo pipeline | Kiểm tra file `.gitlab-ci.yml` trong commit, cú pháp cấu hình, sự kiện kích hoạt và `workflow: rules`. |
| Có pipeline nhưng thiếu một job | Cấu hình job | Kiểm tra `rules`, `only/except` trong cấu hình cũ, điều kiện branch hoặc thay đổi file và quan hệ phụ thuộc. |
| Job ở trạng thái pending lâu | Runner và điều kiện lập lịch | Kiểm tra runner có online, đúng phạm vi, có tag phù hợp, được phép nhận job và còn năng lực thực thi hay không. |
| Job chuyển sang failed | Nội dung job và môi trường executor | Đọc log để xác định lệnh lỗi, dependency, image, quyền truy cập, biến CI/CD hoặc dịch vụ bên ngoài. |
| Job build thành công nhưng job sau không có file đầu ra | Artifact và quan hệ giữa các job | Kiểm tra `artifacts.paths`, thời hạn lưu, `needs` hoặc cấu hình tải artifact của job nhận. |

Phân loại đúng thành phần giúp khoanh vùng nhanh hơn. Ví dụ, job pending thường cho thấy GitLab chưa tìm được runner đủ điều kiện; việc sửa câu lệnh `script` sẽ không giải quyết được nguyên nhân đó. Ngược lại, khi runner đã nhận job và log cho thấy lệnh kiểm thử thất bại, cần xem lại mã nguồn, dependency hoặc môi trường thực thi.

## 8. Những nhầm lẫn thường gặp

- **Nhầm project với repository**: repository lưu mã nguồn và lịch sử Git; project còn quản lý hoạt động cộng tác, cấu hình và kết quả CI/CD.
- **Nhầm `.gitlab-ci.yml` với pipeline**: YAML là bản mô tả quy trình; pipeline là một lần chạy được tạo từ bản mô tả đó.
- **Nhầm stage với job**: stage là nhóm hoặc chặng của quy trình; job là công việc cụ thể được thực thi.
- **Nhầm runner với executor**: runner là ứng dụng nhận và điều phối việc thực thi job; executor là cơ chế/môi trường mà runner dùng để chạy job.
- **Cho rằng một pipeline chỉ có một runner**: các job khác nhau có thể được thực thi bởi những runner khác nhau nếu chúng đáp ứng điều kiện và có năng lực phù hợp.
- **Cho rằng runner online luôn nhận được mọi job**: runner còn phải thỏa mãn phạm vi, tag, chính sách bảo vệ và giới hạn tài nguyên.

## 9. Ghi nhớ

Hãy đọc chuỗi quan hệ theo thứ tự: **project quản lý repository và cấu hình CI/CD; repository lưu commit làm phát sinh sự kiện; cấu hình và sự kiện tạo pipeline; pipeline tổ chức các job; runner nhận và thực thi job bằng executor; kết quả được gửi về GitLab**. Khi đọc một pipeline thực tế, hãy xác định project và commit trước, tìm cấu hình `.gitlab-ci.yml`, xem pipeline tạo những job nào, rồi kiểm tra runner phù hợp với từng job. Cách tiếp cận này giúp hiểu được cả luồng tự động hóa lẫn vị trí cần kiểm tra khi có lỗi.
