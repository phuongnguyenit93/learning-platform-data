# Phân biệt chạy lại job với tạo pipeline mới sau khi cấu hình thay đổi

Khi một job thất bại, GitLab cho phép chạy lại job đó. Khi file **.gitlab-ci.yml** hoặc một file được include thay đổi, bạn có thể cần tạo pipeline mới để GitLab đọc cấu hình mới. Hai thao tác này nhìn có vẻ giống nhau trong giao diện, nhưng tạo ra kết quả khác nhau: retry job tạo một job instance mới trong pipeline hiện có; tạo pipeline mới sẽ phân tích cấu hình và quyết định lại tập job cho lần chạy mới.

Hiểu đúng sự khác biệt giúp tránh tình trạng sửa YAML nhưng job vẫn chạy theo cấu hình cũ, hoặc tạo nhiều pipeline và vô tình triển khai cùng một phiên bản nhiều lần. Bài này hướng dẫn cách chọn thao tác, giải thích ngoại lệ với trigger job và manual job, đồng thời chỉ cách xác minh pipeline đang dùng cấu hình nào.

## 1. GitLab chốt cấu hình khi tạo pipeline

Khi một pipeline được tạo, GitLab đọc cấu hình CI/CD tại ref và commit được chọn, xử lý các file include, áp dụng workflow rules, job rules, biến và các quy tắc hợp nhất. Từ kết quả đó, GitLab tạo pipeline graph gồm các job và quan hệ phụ thuộc.

~~~text
Tạo pipeline
    |
    v
Đọc .gitlab-ci.yml và các file include
    |
    v
Hợp nhất cấu hình, đánh giá workflow:rules và rules
    |
    v
Tạo pipeline graph và các job
    |
    +--> Chạy job
    |
    +--> Retry job: tạo job instance mới trong pipeline hiện có
    |
    +--> Tạo pipeline mới: đọc và đánh giá cấu hình lại
~~~

Pipeline lưu cấu hình đã được phân giải tại thời điểm tạo. Khi bạn thay đổi file cấu hình sau đó, các job thuộc pipeline cũ không tự nhận cấu hình mới. Điều này áp dụng cả với file chính và các file được nạp qua **include**.

Ví dụ:

1. Commit A có job **unit_tests** chạy lệnh test cũ.
2. Pipeline 100 được tạo từ commit A; GitLab lưu cấu hình của lần chạy đó.
3. Commit B sửa lệnh test, thêm job **security_scan** và thay đổi một file include.
4. Nếu retry **unit_tests** trong pipeline 100, job vẫn dùng cấu hình của pipeline 100.
5. Nếu tạo pipeline mới từ branch đang trỏ đến commit B, GitLab đọc cấu hình mới và có thể tạo thêm job **security_scan**.

## 2. Phân biệt ba thao tác thường bị nhầm

| Thao tác | Điều gì được tạo lại? | Cấu hình được dùng | Khi nào nên chọn |
|---|---|---|---|
| Retry một job | Một job instance mới, có job ID mới. | Cấu hình pipeline ban đầu. | Job lỗi do sự cố tạm thời hoặc cần chạy lại một bước. |
| Retry tất cả job failed/canceled | Các job thất bại hoặc bị hủy được retry. | Cấu hình pipeline ban đầu. | Muốn chạy lại các bước chưa thành công trong cùng pipeline. |
| Tạo pipeline mới | Một pipeline mới với pipeline ID và graph mới. | Cấu hình tại ref/commit được chọn ở thời điểm tạo. | Đã sửa YAML, include, rules, workflow hoặc cần một lần chạy độc lập. |

Retry không tạo lại toàn bộ pipeline graph. Những job đã thành công không tự chạy lại khi bạn chọn retry các job thất bại hoặc bị hủy. Các job được retry có ID mới và có thể tạo artifact mới.

Tạo pipeline mới sẽ đánh giá lại cấu hình và điều kiện tạo job. Những job mới có thể xuất hiện, job cũ có thể không còn được tạo, và thứ tự phụ thuộc có thể thay đổi theo cấu hình hiện tại.

## 3. Retry một job trong pipeline hiện có

Bạn có thể retry job đã hoàn tất, bất kể trạng thái cuối là success, failed hoặc canceled, miễn là job chưa bị archive và người thao tác có quyền phù hợp. GitLab yêu cầu vai trò Developer, Maintainer hoặc Owner để retry job.

Khi retry một job thông thường:

- GitLab tạo một job instance mới với job ID mới.
- Job chạy lại với cùng tham số và biến của lần chạy ban đầu.
- Job vẫn thuộc pipeline cũ, giữ pipeline ID, ref và commit SHA của pipeline đó.
- Nếu job tạo artifact, lần chạy mới tạo và lưu artifact mới.
- Người dùng thực hiện retry trở thành người gắn với job instance mới.
- Các job tiếp theo trước đó bị skipped có thể được gán cho người khởi tạo retry khi chúng được chạy tiếp.

### Retry trong giao diện

1. Mở project và vào **Build > Pipelines**.
2. Mở pipeline có job cần chạy lại.
3. Trong pipeline graph, chọn **Run again** cạnh job.
4. Mở job instance mới để kiểm tra log, trạng thái và artifact.

Bạn cũng có thể retry từ trang log job hoặc từ tab Pipelines của merge request. Nếu nhiều job failed/canceled, dùng **Retry all failed or canceled jobs** để retry nhóm job đó.

### Retry bằng Jobs API

Endpoint retry một job:

~~~text
POST /api/v4/projects/:id/jobs/:job_id/retry
~~~

Ví dụ:

~~~sh
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID/retry"
~~~

API tạo job instance mới. Nó không tạo pipeline mới và không nạp lại file include của pipeline cũ. Nếu mục tiêu là áp dụng cấu hình mới, hãy dùng endpoint tạo pipeline thay vì retry job thông thường.

## 4. Retry tất cả job failed hoặc canceled

Trong trang Build > Pipelines, GitLab có hành động **Retry all failed or canceled jobs**. Hành động này hữu ích khi pipeline có nhiều job thất bại do cùng một sự cố tạm thời, chẳng hạn Runner gián đoạn hoặc dịch vụ kiểm thử không khả dụng.

Hành động này:

- Retry các job failed hoặc canceled trong pipeline được chọn.
- Giữ pipeline ID và cấu hình đã chốt của pipeline đó.
- Không tạo lại những job đã bị loại bởi rules lúc pipeline được tạo.
- Không tự thêm job mới được khai báo trong một phiên bản YAML sau đó.
- Không chạy lại các job đã thành công chỉ vì bạn retry nhóm job lỗi.

Ví dụ, pipeline 200 được tạo trước khi nhóm thêm job **license_scan**. Sau đó, hai job test bị failed và bạn cập nhật YAML để thêm **license_scan**. Retry tất cả job failed/canceled của pipeline 200 chỉ chạy lại các job lỗi; **license_scan** không xuất hiện trong pipeline 200. Tạo pipeline mới từ cấu hình đã cập nhật để có job này.

## 5. Tạo pipeline mới để nạp cấu hình hiện tại

Khi cần kiểm tra thay đổi trong CI configuration, tạo một pipeline mới trên ref phù hợp. GitLab sẽ đọc cấu hình ở commit hiện tại của ref, nạp lại các file include và đánh giá các điều kiện tạo pipeline.

Trong giao diện:

1. Commit thay đổi cấu hình vào branch hoặc tag dự kiến.
2. Mở **Build > Pipelines**.
3. Chọn **New pipeline**.
4. Chọn đúng branch hoặc tag.
5. Nhập pipeline variables hoặc inputs nếu cấu hình yêu cầu.
6. Tạo pipeline và kiểm tra graph mới.

Tạo pipeline mới sẽ có pipeline ID mới. Nếu branch đã có commit mới, pipeline chạy theo commit mới nhất của branch tại thời điểm tạo. Nếu muốn kiểm tra một phiên bản cấu hình cụ thể, hãy dùng branch hoặc tag trỏ đến commit đó và xác nhận SHA hiển thị trong pipeline.

### Tạo pipeline mới bằng Pipelines API

Endpoint tạo pipeline:

~~~text
POST /api/v4/projects/:id/pipeline
~~~

Ví dụ tạo pipeline cho branch main:

~~~sh
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --form "ref=main" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline"
~~~

Pipelines API cũng hỗ trợ truyền variables hoặc inputs. Với inputs, project phải khai báo schema tương ứng:

~~~sh
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"inputs":{"environment":"staging","run_smoke_tests":true}}' \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline?ref=main"
~~~

API tạo pipeline mới, không retry job của pipeline cũ. Inputs của Pipelines API được hỗ trợ chính thức từ GitLab 18.1; kiểm tra phiên bản instance nếu cần tương thích với GitLab cũ hơn.

## 6. File include được xử lý lại như thế nào?

GitLab xử lý include khi tạo pipeline. Hành vi khác nhau giữa retry job và tạo pipeline mới:

| Thay đổi | Retry job thông thường | Tạo pipeline mới |
|---|---|---|
| Sửa .gitlab-ci.yml trong commit khác | Không nhận cấu hình mới. | Đọc file ở commit của ref được chọn. |
| Sửa file include:local trong repository | Không đọc lại. | Đọc file trong commit được chọn. |
| Sửa file include:project ở ref thay đổi | Không đọc lại. | Nạp lại file theo ref include được khai báo. |
| Sửa file include:remote | Không đọc lại. | Nạp lại theo quy tắc cache remote include nếu có. |
| Thay đổi rules hoặc workflow:rules | Không đánh giá lại. | Đánh giá lại khi tạo pipeline mới. |

Mặc định, GitLab không tải lại các file include khi retry job. Khi tạo pipeline mới, include được nạp lại. Tuy nhiên, **include:remote** có thể dùng nội dung cache đến khi hết TTL nếu cấu hình cache remote include được bật. Nếu dùng **include:integrity**, GitLab kiểm tra integrity ở mỗi pipeline run kể cả khi nội dung được cache.

Đối với **include:project**, nên ghim ref vào branch/tag hoặc commit được quản lý thay vì phụ thuộc một nhánh thay đổi tự do. Với cấu hình release quan trọng, tag hoặc commit cố định giúp xác định chính xác phiên bản template đã dùng.

## 7. Ngoại lệ quan trọng: retry trigger job

Trigger job là job tạo downstream pipeline bằng **trigger:project** hoặc **trigger:include**. Khi retry trigger job, GitLab tạo một downstream pipeline mới.

Đây là ngoại lệ so với retry job thông thường:

- Trigger job được retry vẫn thuộc pipeline parent cũ.
- Downstream pipeline mới được tạo tại thời điểm retry.
- Downstream pipeline dùng cấu hình đang có tại thời điểm retry, có thể khác cấu hình downstream của lần chạy trước.
- Downstream pipeline mới gắn với người đã khởi tạo retry.

Ví dụ:

~~~text
Thời điểm T1
  Parent pipeline 300
    trigger_deploy
      -> Child pipeline 410 dùng deploy.yml phiên bản A

Sau đó deploy.yml được cập nhật thành phiên bản B

Thời điểm T2
  Retry trigger_deploy trong parent pipeline 300
    -> Child pipeline 411 dùng deploy.yml phiên bản B
~~~

Parent pipeline 300 vẫn giữ cấu hình đã tạo ban đầu. Việc retry bridge job chỉ tạo downstream mới; nó không thay đổi toàn bộ parent graph.

Điểm này hữu ích khi child pipeline thất bại do lỗi cấu hình ở project downstream và bạn đã sửa file child. Bạn có thể retry trigger job để tạo child mới với cấu hình hiện tại. Trước khi làm, kiểm tra branch/ref mà trigger job trỏ tới và xác nhận bản cấu hình mới đã được commit ở đúng nơi.

Nếu chỉ retry một job test bình thường trong parent, GitLab không tạo child pipeline mới và cũng không nạp lại cấu hình của parent. Hãy xác định đúng loại job trước khi chọn Run again.

## 8. Manual job, biến nhập thủ công và job inputs

Manual job có thêm một khác biệt: người dùng có thể nhập biến riêng khi chạy job. Khi retry manual job, bạn có thể dùng lại các giá trị đã nhập hoặc chọn **Retry job with modified values** để thay đổi chúng.

Giá trị nhập thủ công có thể ghi đè biến cùng tên được khai báo trong CI/CD settings hoặc YAML. GitLab mở rộng các biến được override và không áp dụng masking cho giá trị nhập theo cách này. Người có quyền xem và retry manual job cũng có thể xem các biến đã nhập trước đó. Vì vậy, không nhập password, token hoặc secret vào form manual job.

Với tham số có kiểu và cần validation, dùng **job inputs** nếu phiên bản GitLab hỗ trợ. Inputs giúp kiểm soát giá trị như environment, version hoặc số replica. Chúng phù hợp hơn biến tùy ý cho thao tác thủ công cần giới hạn lựa chọn.

Job inputs được giới thiệu trong GitLab 18.10 và yêu cầu GitLab Runner 18.9 trở lên. Chúng có kiểu **string**, **number**, **boolean** hoặc **array**; mỗi input phải có giá trị mặc định và có thể khai báo **options** hoặc **regex** để kiểm tra giá trị.

Ví dụ khai báo một manual job có input:

~~~yaml
deploy_staging:
  when: manual
  inputs:
    target_env:
      default: staging
      options: [staging, production]
    replicas:
      type: number
      default: 3
  script:
    - ./deploy.sh
~~~

Job inputs không phải environment variables. Tham chiếu chúng bằng cú pháp expression của job input trong các keyword được hỗ trợ; không đọc chúng bằng cú pháp biến shell như **$TARGET_ENV**. Khi retry, người dùng có thể giữ giá trị cũ hoặc chọn **Retry job with modified values** để nhập giá trị mới đã được GitLab kiểm tra.

### Phân biệt thay đổi tham số với thay đổi cấu hình

| Bạn muốn thay đổi | Cách xử lý |
|---|---|
| Chạy lại cùng job với cùng giá trị | Retry job. |
| Chạy lại manual job với giá trị nhập khác | Retry manual job với modified values hoặc job inputs. |
| Thay đổi script, image, stage hoặc rules | Commit cấu hình mới và tạo pipeline mới. |
| Thay đổi file include | Tạo pipeline mới để nạp lại include. |
| Thay đổi input mặc định hoặc schema | Tạo pipeline mới để dùng schema hiện tại. |

Manual job có thể là optional hoặc blocking. Nếu job là bước phê duyệt bắt buộc, hãy kiểm tra trạng thái blocked của pipeline và quyền người dùng trước khi retry hoặc tạo pipeline khác.

Jobs API hỗ trợ gửi **job_inputs** khi retry job từ GitLab 18.10:

~~~sh
curl --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"job_inputs":{"environment":"production","replicas":10}}' \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs/$JOB_ID/retry"
~~~

API retry vẫn tạo job instance mới trong pipeline hiện có; **job_inputs** chỉ thay đổi tham số của job được retry, không nạp lại pipeline configuration.

## 9. Retry job không bảo đảm mọi đầu vào bên ngoài giống hệt

GitLab giữ cấu hình pipeline và tham số/biến của job thông thường khi retry. Tuy nhiên, một job có thể phụ thuộc vào tài nguyên bên ngoài thay đổi theo thời gian:

- Docker image tag như **latest** có thể trỏ tới image khác.
- Package repository có thể phát hành phiên bản mới nếu dependency không được khóa.
- API, database hoặc dịch vụ kiểm thử có thể thay đổi dữ liệu.
- Secret manager có thể cấp phiên bản secret mới khi job chạy lại.
- Artifact của job upstream có thể đã hết hạn hoặc được tạo lại.

Nếu cần tái lập kết quả, hãy pin image theo digest hoặc version bất biến, commit lockfile, ghi nhận artifact version và giữ lại metadata đầu vào của release. Retry cùng cấu hình không đồng nghĩa với môi trường bên ngoài bất biến.

Một lần retry cũng có thể tạo artifact mới. Nếu job deploy tiêu thụ artifact từ job upstream, kiểm tra job nào đã được retry và artifact nào được dùng. Không giả định artifact của lần chạy trước luôn còn nguyên sau khi job được chạy lại.

## 10. Quy trình chọn thao tác khi cấu hình thay đổi

Sử dụng quy trình sau để tránh retry sai pipeline:

1. **Xác định lỗi.** Nếu lỗi do Runner, network hoặc dịch vụ tạm thời, cân nhắc retry job.
2. **Kiểm tra có thay đổi cấu hình không.** Xem commit của .gitlab-ci.yml, file include, rules, variables và job inputs.
3. **Xác định loại job.** Job thường, manual job hay trigger/bridge job có hành vi retry khác nhau.
4. **Kiểm tra ref và commit.** Xác nhận pipeline cũ đang dùng SHA nào và thay đổi cấu hình đã nằm trên ref nào.
5. **Chọn thao tác.** Retry job cho cùng cấu hình; tạo pipeline mới cho cấu hình mới; retry trigger job khi cần downstream pipeline mới.
6. **Kiểm tra quyền và tác dụng phụ.** Đặc biệt với job deploy, publish, migration hoặc job có resource group.
7. **Xác minh kết quả.** So sánh pipeline ID, job ID, commit SHA, trạng thái và graph sau thao tác.

### Ví dụ quyết định

| Tình huống | Thao tác nên chọn | Lý do |
|---|---|---|
| Test thất bại do Runner mất kết nối, YAML không đổi | Retry job | Cần chạy lại bước lỗi trong cùng pipeline. |
| Sửa lệnh test trong .gitlab-ci.yml | Tạo pipeline mới | Job retry vẫn dùng cấu hình cũ. |
| Thêm job security scan vào rules | Tạo pipeline mới | Pipeline cũ không tự thêm job mới. |
| File include:project đã được sửa ở ref mới | Tạo pipeline mới | Include được nạp lại khi tạo pipeline. |
| Child pipeline lỗi và file child đã được sửa | Retry trigger job | Tạo child pipeline mới với cấu hình downstream hiện tại. |
| Manual deploy cần đổi environment đã nhập | Retry manual job với giá trị mới hoặc job inputs | Tham số job thay đổi mà không cần sửa cấu hình graph. |
| Muốn chạy lại mọi test failed sau sự cố hạ tầng | Retry all failed/canceled jobs | Giữ nguyên pipeline graph và cấu hình ban đầu. |
| Muốn kiểm tra toàn bộ pipeline với rules mới | Tạo pipeline mới | GitLab phải đánh giá lại điều kiện và tạo graph mới. |

## 11. Kiểm tra pipeline và job sau khi chạy lại

Để xác nhận thao tác đã tạo đúng loại lần chạy, ghi nhận:

| Thông tin | Dùng để xác định |
|---|---|
| Pipeline ID | Phân biệt pipeline cũ và pipeline mới. |
| Job ID | Nhận diện job instance trước và sau retry. |
| Commit SHA | Xác nhận mã nguồn và cấu hình gắn với pipeline. |
| Ref | Xác nhận branch hoặc tag được chọn. |
| Pipeline source | Nhận biết push, web, API, schedule, trigger hoặc downstream pipeline. |
| Created at | Xác định thời điểm pipeline và job được tạo. |
| Job graph | Xem job nào có mặt, bị skipped hoặc không còn được tạo. |
| Include reference | Xác định ref/commit của template được nạp khi tạo pipeline. |

Trong trang pipeline, mở chi tiết job để xem log và metadata. Nếu tạo pipeline mới, xác nhận pipeline ID khác và commit SHA đúng. Nếu retry job thông thường, xác nhận pipeline ID giữ nguyên nhưng job ID mới. Nếu retry trigger job, xác nhận downstream pipeline ID mới xuất hiện trong graph của parent.

CI Lint giúp kiểm tra cấu hình hiện tại trước khi tạo pipeline mới. Nó không thay đổi cấu hình đã lưu của pipeline cũ và không chứng minh rằng một job retry đang dùng YAML mới.

## 12. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Sửa YAML nhưng retry job vẫn chạy lệnh cũ | Job thuộc pipeline được tạo trước khi cấu hình thay đổi. | Tạo pipeline mới từ ref có cấu hình đã cập nhật. |
| Job mới không xuất hiện sau Retry all failed/canceled | Retry chỉ chạy lại job lỗi, không đánh giá lại pipeline graph. | Tạo pipeline mới để GitLab áp dụng rules và job definitions hiện tại. |
| File include mới chưa được dùng | Retry job không tải lại include. | Tạo pipeline mới; kiểm tra remote include cache nếu dùng include:remote. |
| Retry trigger job tạo thêm child pipeline | Đây là hành vi dự kiến của trigger job. | Kiểm tra child pipeline ID mới, ref và cấu hình downstream tại thời điểm retry. |
| Pipeline mới vẫn dùng cấu hình không mong muốn | Pipeline được tạo từ ref khác hoặc include trỏ đến ref cũ. | Kiểm tra commit SHA, ref của include và version template. |
| Job retry chạy nhưng artifact khác | Job tạo artifact mới hoặc đầu vào bên ngoài đã thay đổi. | Pin dependency/image, kiểm tra artifact và metadata của lần chạy. |
| Manual job retry dùng giá trị khác dự kiến | Người dùng đã chọn modified values hoặc nhập biến override. | Kiểm tra lịch sử giá trị, dùng inputs có validation và không nhập secret thủ công. |
| API retry trả lỗi | Job ID sai, job đã archive hoặc token thiếu quyền. | Kiểm tra project ID, job ID, trạng thái archive và quyền Developer/Maintainer/Owner. |
| Pipeline mới chạy hai lần cho một commit | Push pipeline và MR pipeline cùng được tạo do workflow/rules. | Kiểm tra workflow:rules và điều kiện tránh duplicate pipelines. |
| Deploy lặp lại gây thay đổi môi trường | Retry hoặc pipeline mới chạy job deploy không idempotent. | Dùng environment protection, resource_group, freshness check và script deploy an toàn khi chạy lặp. |

## 13. Bài thực hành

Tạo repository thử nghiệm với hai phiên bản cấu hình:

**Phiên bản A**

~~~yaml
stages:
  - test

unit_tests:
  stage: test
  script:
    - echo "Configuration A"
~~~

**Phiên bản B**

~~~yaml
stages:
  - test

unit_tests:
  stage: test
  script:
    - echo "Configuration B"

security_scan:
  stage: test
  script:
    - echo "New security scan job"
~~~

Thực hiện:

1. Commit phiên bản A và tạo pipeline P1.
2. Retry job **unit_tests** trong P1; xác nhận log vẫn hiển thị **Configuration A**, pipeline ID không đổi và job ID mới.
3. Commit phiên bản B và tạo pipeline P2; xác nhận P2 có job **security_scan** và log **Configuration B**.
4. Trong P1, chọn retry tất cả job failed/canceled (có thể tạo một job test cố ý thất bại trong môi trường thử nghiệm); xác nhận P1 không tự thêm **security_scan**.
5. Tạo một file include trong project hoặc project thử nghiệm thứ hai. Tạo pipeline, thay đổi file include rồi retry job; xác nhận job thông thường không nạp lại include.
6. Tạo pipeline mới và xác nhận include được nạp lại theo ref hiện tại.
7. Tạo parent pipeline có trigger job gọi child pipeline. Chạy lần đầu, cập nhật file child, sau đó retry trigger job và xác nhận child pipeline mới dùng cấu hình hiện tại.
8. Tạo manual job có input môi trường staging/production; chạy và retry với input hợp lệ khác, quan sát lịch sử job.
9. Ghi lại pipeline ID, job ID, commit SHA, ref, cấu hình, artifact và người khởi tạo cho từng thao tác.

Không dùng job triển khai production thật trong bài thực hành. Nếu cần kiểm tra hành vi deploy, dùng một script chỉ in ra môi trường đích.

## 14. Tự kiểm tra

- [ ] Tôi giải thích được vì sao GitLab chốt cấu hình khi tạo pipeline.
- [ ] Tôi phân biệt retry một job, retry tất cả job failed/canceled và tạo pipeline mới.
- [ ] Tôi biết retry job thông thường giữ pipeline ID và tạo job ID mới.
- [ ] Tôi biết retry job thông thường không tải lại file include.
- [ ] Tôi biết tạo pipeline mới sẽ đánh giá lại cấu hình và rules.
- [ ] Tôi hiểu retry trigger job tạo downstream pipeline mới với cấu hình tại thời điểm retry.
- [ ] Tôi biết manual job có thể retry với giá trị nhập mới và hiểu rủi ro của biến không masked.
- [ ] Tôi biết khi nào dùng job inputs thay cho biến nhập thủ công.
- [ ] Tôi biết cách dùng Jobs API để retry job và Pipelines API để tạo pipeline mới.
- [ ] Tôi kiểm tra commit SHA, ref, pipeline ID, job ID và pipeline graph sau thao tác.
- [ ] Tôi cân nhắc artifact, dependency, image và tài nguyên bên ngoài có thể thay đổi giữa các lần retry.
- [ ] Tôi bảo vệ job deploy khỏi chạy lặp ngoài ý muốn khi retry hoặc tạo pipeline mới.

## Tài liệu tham khảo

- [GitLab Docs: CI/CD Jobs — Retry jobs](https://docs.gitlab.com/ci/jobs/#retry-jobs)
- [GitLab Docs: A CI/CD job does not use newer configuration when run again](https://docs.gitlab.com/ci/jobs/job_troubleshooting/)
- [GitLab Docs: CI/CD YAML syntax reference — include](https://docs.gitlab.com/ci/yaml/#include)
- [GitLab Docs: Jobs API — Retry a job](https://docs.gitlab.com/api/jobs/#retry-a-job)
- [GitLab Docs: Pipelines API — Create a new pipeline](https://docs.gitlab.com/api/pipelines/#create-a-new-pipeline)
- [GitLab Docs: Job inputs](https://docs.gitlab.com/ci/jobs/job_inputs/)
- [GitLab Docs: Control how jobs run](https://docs.gitlab.com/ci/jobs/job_control/)
