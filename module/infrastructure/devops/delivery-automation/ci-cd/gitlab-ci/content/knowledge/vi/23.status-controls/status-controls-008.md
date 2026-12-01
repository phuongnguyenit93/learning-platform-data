# resource_group để tuần tự hóa thao tác dùng chung tài nguyên

Pipeline GitLab CI/CD thường chạy nhiều job và nhiều pipeline đồng thời để rút ngắn thời gian phản hồi. Tuy nhiên, có những thao tác cùng tác động đến một tài nguyên dùng chung: triển khai vào production, cập nhật một thiết bị kiểm thử, chạy migration trên cùng cơ sở dữ liệu hoặc thay đổi một môi trường staging. Nếu hai job cùng thực hiện các thao tác đó tại một thời điểm, chúng có thể ghi đè trạng thái của nhau hoặc làm hệ thống ở trạng thái không nhất quán.

Keyword **resource_group** tạo một khóa loại trừ tương hỗ cho job. Tại một thời điểm, chỉ một job trong cùng project được giữ một resource group cụ thể; các job khác dùng cùng key phải chờ. Các job không cần tài nguyên đó vẫn có thể chạy song song. Bài này hướng dẫn chọn resource group, kiểm soát thứ tự job chờ, áp dụng khóa cho pipeline triển khai và xử lý tình trạng job chờ tài nguyên.

## 1. Vì sao cần tuần tự hóa?

Giả sử hai commit được push gần nhau. Mỗi commit tạo một pipeline với job deploy production:

~~~text
Pipeline A                         Pipeline B
-----------                        -----------
build image                        build image
test                               test
deploy production  -----------     deploy production
                    cùng lúc
~~~

Nếu hai lệnh deploy chạy đồng thời, chúng có thể:

- Cùng cập nhật deployment hoặc service và ghi đè cấu hình của nhau.
- Chạy migration hoặc thay đổi schema theo thứ tự không dự đoán được.
- Cùng ghi vào một thiết bị, thư mục chia sẻ hoặc tài khoản cloud.
- Tạo ra trạng thái trung gian mà lệnh deploy còn lại không mong đợi.
- Làm cho log và kết quả release không còn phản ánh chính xác phiên bản đang chạy.

Có thể khóa toàn bộ pipeline, nhưng cách đó làm giảm mức song song không cần thiết. Thông thường chỉ bước thao tác tài nguyên cần được tuần tự hóa. Build, lint và test vẫn nên chạy đồng thời.

## 2. Khai báo resource_group cho job

Để tuần tự hóa job deploy production, thêm cùng một key vào các job có thể thay đổi production:

~~~yaml
stages:
  - build
  - test
  - deploy

build_app:
  stage: build
  script:
    - ./scripts/build.sh

unit_tests:
  stage: test
  script:
    - ./scripts/test.sh

deploy_production:
  stage: deploy
  environment:
    name: production
  resource_group: production
  script:
    - ./scripts/deploy.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

Khi hai pipeline cùng có job sử dụng resource group tên **production**, GitLab chỉ cấp khóa cho một job tại một thời điểm. Job còn lại chuyển sang trạng thái chờ tài nguyên cho đến khi job đang giữ khóa hoàn tất hoặc được hủy.

Resource group hoạt động tương tự semaphore trong lập trình:

- Job yêu cầu khóa trước khi bắt đầu phần thực thi.
- Một job được cấp khóa cho mỗi resource group tại một thời điểm.
- Khi job kết thúc, khóa được giải phóng để job tiếp theo có thể chạy.
- Các job dùng key khác nhau không chặn nhau.

Ví dụ, job **deploy_staging** dùng key **staging** và job **deploy_production** dùng key **production**. Hai job có thể chạy song song vì chúng thao tác trên hai tài nguyên độc lập. Mọi job có thể cùng thay đổi production phải dùng chung key **production**.

## 3. Resource group và environment giải quyết hai việc khác nhau

Keyword **environment** ghi nhận môi trường mà job triển khai hoặc quản lý. Nó hỗ trợ lịch sử deployment, trạng thái môi trường, rollback và các chính sách bảo vệ môi trường. Environment tự nó không tuần tự hóa job.

Keyword **resource_group** kiểm soát quyền truy cập đồng thời vào tài nguyên dùng chung. Nó không tự tạo environment, không ghi nhận phiên bản đang triển khai và không thay thế các chính sách phê duyệt.

| Keyword | Trách nhiệm |
|---|---|
| **environment: name: production** | Gắn job với môi trường production và lịch sử deployment. |
| **resource_group: production** | Chỉ cho một job giữ khóa production tại một thời điểm trong project. |
| **protected environment** | Giới hạn ai được deploy hoặc phê duyệt deployment theo cấu hình project. |

Một job deploy thường cần cả environment và resource group:

~~~yaml
deploy_staging:
  stage: deploy
  environment:
    name: staging
  resource_group: staging
  script:
    - ./scripts/deploy.sh staging

deploy_production:
  stage: deploy
  environment:
    name: production
  resource_group: production
  script:
    - ./scripts/deploy.sh production
~~~

Đừng xem tên giống nhau giữa environment và resource group là liên kết tự động. GitLab chỉ tuần tự hóa những job khai báo cùng resource group key.

## 4. Phạm vi khóa và cách chọn key

Resource group được quản lý trong phạm vi một project GitLab. Các job trong những pipeline khác nhau của cùng project có cùng key sẽ tranh cùng một khóa. Một resource group không tự khóa job ở project khác, kể cả khi hai project cùng triển khai một máy chủ production.

Chọn key theo tài nguyên thật sự cần bảo vệ:

| Tài nguyên | Key gợi ý | Lý do |
|---|---|---|
| Môi trường production | **production** | Mọi deploy vào production phải chờ nhau. |
| Môi trường staging | **staging** | Deploy staging độc lập với production. |
| Cơ sở dữ liệu dùng chung | **shared-database-migration** | Tránh nhiều migration cùng sửa schema hoặc dữ liệu. |
| Thiết bị kiểm thử số 12 | **device-12** | Chỉ tuần tự hóa thao tác trên thiết bị đó. |
| Tài khoản hoặc namespace cloud | **cloud-account-main** | Tránh các thao tác thay đổi cùng trạng thái tài khoản. |

Không dùng một key chung như **deployment** cho mọi môi trường nếu staging và production có thể triển khai độc lập. Key quá rộng làm giảm concurrency. Ngược lại, key quá chi tiết khiến hai job cùng tác động một tài nguyên thực tế nhưng lại không tranh khóa.

### Một resource group cho từng thiết bị

Nếu nhiều thiết bị có thể được kiểm thử song song, nhưng mỗi thiết bị chỉ được một job sử dụng tại một thời điểm, hãy tạo key theo ID thiết bị:

~~~yaml
test_device:
  stage: test
  variables:
    DEVICE_ID: "device-12"
  resource_group: "device-12"
  script:
    - ./scripts/run-device-tests.sh "$DEVICE_ID"
~~~

Job kiểm thử **device-12** và **device-13** có thể chạy đồng thời nếu dùng key khác nhau. Hai job cùng dùng **device-12** sẽ chờ nhau.

Resource group chỉ nhận một tài nguyên cho mỗi job. Nếu một job cần khóa nhiều tài nguyên, hãy cân nhắc thiết kế một khóa đại diện cho tổ hợp tài nguyên hoặc tách thao tác thành các job có thứ tự rõ ràng. Không giả định khai báo nhiều resource group trong cùng một job sẽ tạo khóa đa tài nguyên.

## 5. Dùng biến để chọn resource group

Giá trị resource group có thể dùng CI/CD variables. Điều này hữu ích khi cùng một template triển khai nhiều môi trường hoặc nhiều thiết bị:

~~~yaml
deploy_environment:
  stage: deploy
  variables:
    TARGET_ENVIRONMENT: staging
  environment:
    name: "$TARGET_ENVIRONMENT"
  resource_group: "$TARGET_ENVIRONMENT"
  script:
    - ./scripts/deploy.sh "$TARGET_ENVIRONMENT"
~~~

Khi thay TARGET_ENVIRONMENT thành **production**, job dùng khóa **production**. Các pipeline triển khai cùng môi trường sẽ tranh cùng key.

Giá trị resource group chỉ hỗ trợ một tập ký tự nhất định: chữ cái, chữ số, dấu gạch ngang, gạch dưới, dấu gạch chéo, dấu chấm, dấu ngoặc nhọn dùng cho biến và khoảng trắng. Key không được bắt đầu hoặc kết thúc bằng dấu gạch chéo. Hãy chuẩn hóa giá trị đầu vào trước khi dùng làm key, đặc biệt khi giá trị đến từ branch name, tên khách hàng hoặc dữ liệu bên ngoài.

Không lấy trực tiếp chuỗi tùy ý từ input không được kiểm tra làm resource group. Một lỗi chính tả hoặc cách viết khác nhau có thể tạo key khác và khiến hai job đáng lẽ phải tuần tự hóa lại chạy song song.

## 6. Process mode quyết định job chờ nào chạy trước

Resource group mặc định dùng process mode **unordered**. Khi khóa được giải phóng, GitLab chọn job đủ điều kiện theo cơ chế mặc định; không có cam kết rằng job thuộc pipeline cũ hơn sẽ chạy trước.

GitLab hỗ trợ bốn process mode:

| Process mode | Thứ tự xử lý | Khi phù hợp |
|---|---|---|
| **unordered** | Job được xử lý khi sẵn sàng; không bảo đảm thứ tự pipeline. Đây là mặc định. | Thứ tự không quan trọng, ưu tiên đơn giản và concurrency. |
| **oldest_first** | Job được chọn theo pipeline ID tăng dần, pipeline cũ hơn trước. | Cần xử lý lần lượt theo thứ tự pipeline được tạo. |
| **newest_first** | Job được chọn theo pipeline ID giảm dần, pipeline mới hơn trước. | Muốn ưu tiên yêu cầu mới; job cần idempotent và phải xử lý cẩn thận job cũ còn trong hàng đợi. |
| **newest_ready_first** | Ưu tiên pipeline mới hơn trong số các job đang chờ tài nguyên và đã sẵn sàng chạy. | Muốn ưu tiên công việc mới mà không để một pipeline mới chưa sẵn sàng chặn job khác. |

Ví dụ có ba pipeline cùng chờ khóa **production**:

~~~text
Pipeline 120: deploy A
Pipeline 121: deploy B
Pipeline 122: deploy C
~~~

- Với **oldest_first**, thứ tự là 120, 121, 122.
- Với **newest_first**, thứ tự ưu tiên là 122, 121, 120.
- Với **unordered**, không thể dự đoán chắc chắn thứ tự.

**newest_first** không phải cơ chế tự hủy mọi job cũ. Nó sắp xếp job chờ theo pipeline ID. Nếu job mới chạy trước và job cũ vẫn còn trong hàng đợi, job cũ có thể chạy sau. Hãy kết hợp kiểm tra phiên bản hoặc commit trước khi deploy nếu không được phép đưa một phiên bản cũ trở lại môi trường.

### Idempotency khi dùng newest_first

Job idempotent có thể chạy lặp lại mà không tạo thêm tác dụng phụ ngoài trạng thái đích đã định. Ví dụ, lệnh khai báo trạng thái deployment mong muốn có thể được chạy lại an toàn nếu công cụ và quy trình đã thiết kế theo hướng đó.

Ngược lại, các thao tác như tăng bộ đếm, tạo bản ghi mới không có khóa chống trùng, hoặc áp dụng migration chỉ chạy một lần có thể không idempotent. Không chọn **newest_first** hoặc **newest_ready_first** cho các job đó nếu chưa có cơ chế chống lặp và xử lý phiên bản cũ.

Nếu yêu cầu là chỉ triển khai phiên bản mới nhất, hãy thêm một kiểm tra freshness trước thao tác thay đổi tài nguyên. Ví dụ, job có thể so sánh commit SHA hoặc phiên bản phát hành dự kiến với phiên bản đã được chấp nhận trên môi trường; nếu pipeline đã lỗi thời, kết thúc thành công mà không deploy. Resource group chỉ tuần tự hóa, còn quyết định bỏ qua phiên bản cũ thuộc logic release.

## 7. Thay đổi process mode qua Resource Groups API

Process mode không được khai báo trong YAML của job. Resource group được tạo khi pipeline sử dụng key; để thay đổi thứ tự xử lý, dùng Resource Groups API.

Liệt kê resource group của project:

~~~sh
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/resource_groups"
~~~

Đọc một resource group:

~~~sh
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/resource_groups/production"
~~~

Đổi process mode sang **oldest_first**:

~~~sh
curl --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --data "process_mode=oldest_first" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/resource_groups/production"
~~~

Giá trị hợp lệ của process_mode là **unordered**, **oldest_first**, **newest_first** và **newest_ready_first**. API cập nhật một resource group đã tồn tại; hãy chạy pipeline có job khai báo key đó trước khi gọi API nếu group chưa được tạo.

Trong ví dụ, **GITLAB_API_TOKEN** là access token có quyền phù hợp để quản lý resource group; **PROJECT_ID** là ID hoặc đường dẫn URL-encode của project; **GITLAB_URL** là địa chỉ GitLab instance. Không đưa token vào repository hoặc log. Với key có ký tự cần escape trong URL, hãy URL-encode key trước khi gọi endpoint.

Thay đổi process mode ảnh hưởng các job đang chờ của resource group đó. Hãy thống nhất chính sách với nhóm phát hành trước khi đổi thứ tự, nhất là khi có pipeline production đang chạy.

## 8. Tuần tự hóa cả child pipeline bằng trigger job

Khi toàn bộ downstream pipeline là một thao tác dùng chung tài nguyên, có thể đặt resource group trên trigger job. Để khóa được giữ cho đến khi child pipeline kết thúc, cần chờ trạng thái downstream bằng **strategy: mirror**:

~~~yaml
deploy_production:
  stage: deploy
  trigger:
    include:
      - local: .gitlab/ci/deploy-production.yml
    strategy: mirror
  resource_group: production
~~~

Trong ví dụ, bridge job giữ khóa **production** trong khi child pipeline thực hiện các bước triển khai. Khi child pipeline hoàn tất, trigger job phản ánh trạng thái và giải phóng khóa.

Nếu trigger job không chờ downstream, khóa có thể được giải phóng ngay sau khi child pipeline được tạo, trong khi các job deploy bên trong child vẫn đang chạy. Điều đó làm mất mục tiêu tuần tự hóa toàn bộ thao tác.

Nếu parent và child cùng khai báo một resource group, đặc biệt khi process mode là **oldest_first**, có thể tạo deadlock. Ví dụ, parent chờ child bằng strategy mirror; child chờ khóa production; một job parent ở stage sau lại được xếp trước child và cũng chờ khóa đó. Job parent không thể chạy cho đến khi child hoàn tất, nhưng child không lấy được khóa trước parent.

Để tránh tình huống này, đặt resource group ở trigger job parent đại diện cho toàn bộ downstream workflow, rồi không yêu cầu child lấy lại cùng khóa. Giữ đồ thị phụ thuộc theo một chiều và kiểm tra thứ tự stage cùng process mode trước khi triển khai.

## 9. Giới hạn khi cần khóa giữa nhiều project

Resource group có phạm vi project. Nếu hai project riêng biệt cùng deploy vào một cụm Kubernetes hoặc cùng thay đổi một database, khai báo **resource_group: production** trong cả hai project không tạo một khóa chung. Mỗi project có resource group riêng.

Một số cách tổ chức khi cần phối hợp nhiều project:

- Tạo một project triển khai trung tâm; các project ứng dụng gọi downstream pipeline ở project đó. Resource group được đặt tại project trung tâm.
- Dùng hệ thống khóa bên ngoài có phạm vi dùng chung, chẳng hạn deployment controller hoặc distributed lock service.
- Chuyển các thao tác thay đổi tài nguyên về một dịch vụ duy nhất có quyền kiểm soát và lịch sử thực thi.

Không dùng tên key giống nhau ở nhiều project với giả định GitLab tự khóa xuyên project. Nếu có nhiều project cùng cập nhật một tài nguyên, cần một điểm điều phối hoặc cơ chế khóa ngoài có phạm vi tương ứng.

## 10. Kiểm tra job đang giữ khóa và hàng đợi

Khi job hiển thị **Waiting for resource: production**, trước tiên xác định job nào đang giữ khóa. Trong trang chi tiết job, GitLab có thể hiển thị hành động **View job currently using resource** để mở job hiện đang sở hữu resource group.

Có thể dùng Resource Groups API để kiểm tra:

~~~sh
curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/resource_groups/production/current_job"

curl --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/resource_groups/production/upcoming_jobs"
~~~

Endpoint **current_job** trả về job đang sử dụng tài nguyên; **upcoming_jobs** liệt kê các job đang chờ theo process mode. Dùng kết quả để kiểm tra:

- Job hiện tại có đang chạy hoặc pending trên Runner không?
- Pipeline chứa job đang giữ khóa có bị chặn bởi một stage hoặc manual job trước đó không?
- Hàng đợi có pipeline cũ không còn cần deploy không?
- Process mode có đang ưu tiên một job chưa thể chạy vì dependency khác không?
- Có job parent/child nào cùng tranh khóa theo thứ tự gây deadlock không?

Nếu job đang giữ khóa vẫn chạy bình thường, chờ job hoàn tất để khóa được giải phóng. Nếu job ở trạng thái created hoặc waiting nhưng pipeline bị chặn ở một bước upstream, mở pipeline tương ứng và xử lý dependency trước. Chỉ hủy job hoặc pipeline cũ khi xác nhận nó không còn cần thiết; hủy nhầm job có thể làm mất một lần phát hành đang được phê duyệt.

## 11. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Hai job deploy production vẫn chạy đồng thời | Một job không khai báo resource group hoặc dùng key khác. | Dùng cùng key cho tất cả job có thể thay đổi production trong project. |
| Job chờ dù môi trường đang rảnh | Một job khác vẫn giữ khóa, hoặc job được xếp trước đang bị chặn bởi dependency. | Kiểm tra current job và upcoming jobs; mở pipeline của job giữ khóa. |
| Deploy staging và production chặn nhau | Cả hai môi trường dùng chung một key quá rộng. | Tách key theo tài nguyên độc lập. |
| Pipeline mới chạy trước rồi pipeline cũ deploy lại | Process mode ưu tiên job mới nhưng không tự hủy job cũ. | Thêm kiểm tra freshness hoặc cơ chế bỏ qua phiên bản lỗi thời. |
| Job cũ chặn các job mới | Process mode oldest_first đang ưu tiên pipeline cũ bị kẹt. | Kiểm tra dependency và trạng thái job cũ; chỉ hủy khi không còn cần thiết. |
| Parent-child pipeline bị treo | Parent và child cùng tranh resource group; trigger parent chờ child. | Đặt khóa ở trigger job parent và bỏ yêu cầu khóa trùng trong child. |
| Hai project cùng deploy nhưng không bị tuần tự hóa | Resource group chỉ có phạm vi project. | Dùng project triển khai trung tâm hoặc distributed lock bên ngoài. |
| Job báo key không hợp lệ | Giá trị biến chứa ký tự không hỗ trợ hoặc bắt đầu/kết thúc bằng dấu gạch chéo. | Chuẩn hóa và kiểm tra giá trị resource group trước khi tạo pipeline. |
| Job thất bại giữa khi đang giữ khóa | Lệnh deploy dừng sau khi đã thay đổi một phần tài nguyên. | Xác định trạng thái thực tế, chạy reconciliation hoặc rollback; resource group không tự khôi phục tài nguyên. |
| Thứ tự chờ không như mong đợi | Process mode của group khác với giả định trong YAML. | Đọc process_mode qua API và cập nhật bằng Resource Groups API nếu cần. |

Resource group kiểm soát concurrency, không phải giao dịch nguyên tử. Nó không tự rollback, không bảo đảm deploy thành công và không xác minh trạng thái tài nguyên sau lỗi. Script triển khai vẫn cần logging, retry an toàn, kiểm tra trạng thái và quy trình phục hồi.

## 12. Bài thực hành

Trong một project thử nghiệm có môi trường staging và production:

1. Tạo hai pipeline gần nhau, mỗi pipeline có job deploy production với cùng resource group key.
2. Quan sát một job chạy và job còn lại chờ tài nguyên; xác nhận job build/test của hai pipeline vẫn có thể chạy song song.
3. Tạo job staging dùng key staging và xác nhận nó không chờ khóa production.
4. Dùng Resource Groups API để xem process mode hiện tại.
5. Chuyển mode sang **oldest_first**, tạo ba pipeline và ghi lại thứ tự deploy.
6. Chuyển mode sang **newest_first** hoặc **newest_ready_first**; so sánh thứ tự và xác nhận script có thể xử lý an toàn khi job chạy lại.
7. Cố ý tạo một job bị chặn trước deploy để quan sát hàng đợi và endpoint **current_job**/**upcoming_jobs**.
8. Tạo child pipeline triển khai; đặt resource group trên trigger job với strategy mirror và kiểm tra khóa được giữ đến khi child hoàn tất.
9. Thử cấu hình parent/child cùng giữ một khóa trong môi trường thử nghiệm để nhận diện nguy cơ deadlock, sau đó sửa bằng cách chỉ giữ khóa tại bridge job.
10. Ghi rõ tài nguyên được bảo vệ, key, process mode, chủ sở hữu khóa và cách phục hồi nếu deploy thất bại.

## 13. Tự kiểm tra

- [ ] Tôi giải thích được resource group ngăn hai job cùng key chạy đồng thời trong một project.
- [ ] Tôi phân biệt được environment và resource_group.
- [ ] Tôi chọn key theo tài nguyên thực sự cần khóa.
- [ ] Tôi biết các key khác nhau có thể chạy song song.
- [ ] Tôi phân biệt unordered, oldest_first, newest_first và newest_ready_first.
- [ ] Tôi hiểu newest_first không tự hủy job cũ và biết vì sao cần kiểm tra freshness.
- [ ] Tôi biết process mode được thay đổi qua Resource Groups API.
- [ ] Tôi biết đặt resource group trên trigger job và dùng strategy mirror để khóa cả child pipeline.
- [ ] Tôi nhận diện được deadlock khi parent và child cùng tranh một khóa.
- [ ] Tôi hiểu resource group không khóa xuyên nhiều project.
- [ ] Tôi biết kiểm tra current job và upcoming jobs khi job chờ tài nguyên.
- [ ] Tôi hiểu khóa concurrency không thay thế rollback, idempotency và reconciliation.

## Tài liệu tham khảo

- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [GitLab Docs: CI/CD YAML syntax reference — resource_group](https://docs.gitlab.com/ci/yaml/#resource_group)
- [GitLab Docs: Resource Groups API](https://docs.gitlab.com/api/resource_groups/)
- [GitLab Docs: Downstream pipelines and pipeline-level concurrency control](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
