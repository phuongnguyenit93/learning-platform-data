# Tránh phụ thuộc vòng và che giấu quá nhiều bước sau trigger

Child pipeline giúp chia một quy trình CI/CD lớn thành các phần có cấu trúc riêng. Trong monorepo, pipeline cha có thể xác định thành phần nào thay đổi rồi kích hoạt pipeline con tương ứng; trong dự án lớn, từng pipeline con có thể phụ trách build, test hoặc triển khai một miền chức năng. Tuy nhiên, nếu các pipeline chờ lẫn nhau, kích hoạt ngược trở lại hoặc giữ chung tài nguyên khóa, quy trình có thể bị treo. Nếu mọi bước đều bị gom sau một trigger job chung, người review cũng khó nhìn thấy công việc nào thực sự chạy và lỗi nằm ở đâu.

Bài này hướng dẫn thiết kế quan hệ parent-child theo một chiều, truyền artifact từ job đã hoàn tất, đồng bộ trạng thái bằng trigger strategy và giữ pipeline graph đủ rõ để vận hành. Mục tiêu là tách quy trình theo ranh giới có ý nghĩa mà vẫn theo dõi được từng bước.

## 1. Trigger job là cầu nối điều phối

Trong GitLab, job có từ khóa **trigger** tạo một downstream pipeline. Với parent-child pipeline, trigger job dùng **trigger:include** để nạp cấu hình child pipeline trong cùng project. Job này còn được gọi là *bridge job*.

Trigger job khác job thực thi thông thường:

- Nó yêu cầu GitLab tạo pipeline con; bản thân nó không chạy script trên Runner.
- Nó không cần Runner, image hoặc shell để thực hiện công việc build/test.
- Nó hiển thị một nút trong pipeline graph để người dùng mở downstream pipeline.
- Nó có thể hoàn tất ngay khi pipeline con được tạo, hoặc chờ trạng thái pipeline con tùy **trigger:strategy**.

Ví dụ:

~~~yaml
stages:
  - verify

run_backend_checks:
  stage: verify
  trigger:
    include:
      - local: .gitlab/ci/backend.yml
~~~

Job **run_backend_checks** chỉ tạo child pipeline từ file **.gitlab/ci/backend.yml**. Các lệnh build và test phải nằm trong những job của file child đó. Vì vậy, khi xem pipeline graph, hãy đọc trigger job như một ranh giới điều phối, không phải bằng chứng rằng các bước bên trong đã hoàn thành.

## 2. Khi nào nên tách child pipeline?

Child pipeline phù hợp khi một phần quy trình có thể được mô tả như một đơn vị thực thi riêng, có stage, job, rules và kết quả riêng. Ví dụ:

- Monorepo có các dịch vụ backend, frontend và mobile với bộ lệnh khác nhau.
- Các thành phần độc lập cần chạy ma trận test hoặc build riêng.
- Pipeline cha chỉ cần xác định phần nào thay đổi, sau đó giao công việc cho pipeline con tương ứng.
- Cấu hình sinh động cần được tạo từ danh sách module hoặc thành phần thay đổi.

Nếu mục tiêu chỉ là tái sử dụng vài job hoặc một đoạn cấu hình, **include**, YAML anchor, **extends** hoặc CI/CD components thường dễ đọc hơn. Tạo child pipeline chỉ để bọc một lệnh đơn giản sẽ làm pipeline graph sâu hơn mà không đem lại ranh giới vận hành hữu ích.

| Nhu cầu | Cách tổ chức thường phù hợp |
|---|---|
| Chia sẻ một job hoặc template | **include**, **extends**, anchor hoặc component |
| Thêm một vài job vào cùng pipeline graph | Dùng trực tiếp job trong pipeline cha |
| Chia một miền công việc thành pipeline có graph và trạng thái riêng | Parent-child pipeline |
| Giao việc cho project khác có quyền, lịch phát hành và vòng đời riêng | Multi-project pipeline |
| Sinh danh sách job theo nội dung repository | Dynamic child pipeline, khi cấu hình tĩnh không đủ |

Một parent pipeline có thể kích hoạt nhiều child pipeline. GitLab cho phép tối đa hai cấp child pipeline lồng nhau: parent, child và grandchild. Pipeline hierarchy mặc định có giới hạn 1.000 downstream pipelines; quản trị viên có thể điều chỉnh giới hạn này. Không nên dùng chiều sâu hoặc số lượng pipeline lớn như một cách chia nhỏ tùy tiện.

## 3. Thiết kế đồ thị phụ thuộc một chiều

Hãy vẽ quan hệ phụ thuộc trước khi thêm trigger. Một thiết kế dễ hiểu thường đi theo hướng:

~~~mermaid
flowchart TD
    A["Parent: xác định thành phần thay đổi"] --> B["Build artifact dùng chung"]
    B --> C["Trigger child: backend"]
    B --> D["Trigger child: frontend"]
    C --> E["Backend: test và package"]
    D --> F["Frontend: test và package"]
    E --> G["Parent: release gate theo trạng thái child"]
    F --> G
    G --> H["Release hoặc deploy"]
~~~

Trong mô hình này, parent chịu trách nhiệm điều phối và chuẩn bị đầu vào dùng chung. Mỗi child chịu trách nhiệm cho các bước bên trong miền chức năng của nó. Hai trigger job dùng **strategy: mirror** để đưa trạng thái child về parent; job release ở parent chỉ chạy sau khi các child bắt buộc hoàn tất. Mũi tên từ child về release gate biểu diễn trạng thái pipeline, không hàm ý parent tự động nhận mọi artifact thông thường do child tạo ra.

Tránh thiết kế vòng như:

~~~text
Parent pipeline
  -> trigger Child A
       -> trigger lại Parent
            -> trigger Child A
                 -> ...
~~~

Một child pipeline không nên kích hoạt lại parent như một cách chờ hoặc trả kết quả. Nếu điều kiện trigger của pipeline được kích hoạt lại bởi chính pipeline vừa tạo, hệ thống có thể sinh chuỗi pipeline lặp cho đến khi chạm giới hạn hoặc bị dừng. GitLab không tự hiểu ý nghĩa nghiệp vụ để sửa một vòng lặp trigger như vậy.

Với workflow cần nhiều bước phối hợp, hãy chọn một pipeline làm orchestrator. Pipeline đó gọi các downstream pipeline theo một hướng và nhận kết quả qua trigger status, artifact hoặc API được thiết kế rõ ràng. Nếu thật sự cần khởi chạy một workflow mới, dùng một ref hoặc nguồn sự kiện riêng cùng điều kiện chống kích hoạt lặp; không dựa vào một điều kiện dễ bị thay đổi trong file YAML như ranh giới bảo mật.

## 4. Phân biệt thứ tự stage với quan hệ needs

Trong một pipeline, **stages** tạo thứ tự tổng quát: stage sau bắt đầu khi các job ở stage trước đạt điều kiện hoàn tất. **needs** tạo quan hệ phụ thuộc cụ thể giữa các job và cho phép job chạy sớm hơn khi các dependency của nó đã hoàn thành.

Khi có child pipeline, trigger job cũng nằm trong stage của parent. Nếu trigger dùng **strategy: mirror**, parent chờ child pipeline hoàn tất trước khi trigger job được đánh dấu hoàn tất. Các job ở stage sau của parent vì vậy sẽ chờ child.

Hãy kiểm tra cả hai loại quan hệ:

- Quan hệ trong parent: job build nào phải hoàn thành trước trigger?
- Quan hệ trong child: job test hoặc deploy cần artifact từ job nào?
- Quan hệ giữa hai pipeline: child cần artifact từ parent job đã thành công hay đang chờ một công việc khác?
- Quan hệ tài nguyên: parent và child có cùng giữ một **resource_group** hoặc lock không?

Một dependency hợp lệ trong cùng pipeline vẫn có thể tạo chu trình khi ghép thêm quan hệ giữa parent và child. Hãy mô hình hóa toàn bộ pipeline hierarchy như một đồ thị có hướng và kiểm tra xem có đường nào quay lại một bước đang chờ downstream hay không.

## 5. Truyền artifact từ parent sang child đúng thời điểm

Child pipeline có thể tải artifact từ một job đã hoàn tất trong parent hoặc một child pipeline khác thuộc cùng hierarchy bằng **needs:pipeline:job**. Job tạo artifact phải kết thúc thành công trước khi child dùng nó.

Ví dụ parent tạo gói trước khi trigger:

**.gitlab-ci.yml**

~~~yaml
stages:
  - build
  - verify

build_package:
  stage: build
  script:
    - mkdir -p dist
    - printf 'package for %s\n' "$CI_COMMIT_SHA" > dist/package.txt
  artifacts:
    paths:
      - dist/package.txt
    expire_in: 1 day

test_child:
  stage: verify
  variables:
    PARENT_PIPELINE_ID: "$CI_PIPELINE_ID"
  trigger:
    include:
      - local: .gitlab/ci/test-child.yml
    strategy: mirror
~~~

**.gitlab/ci/test-child.yml**

~~~yaml
stages:
  - test

test_parent_package:
  stage: test
  needs:
    - pipeline: "$PARENT_PIPELINE_ID"
      job: build_package
  script:
    - cat dist/package.txt
    - ./scripts/test-package.sh dist/package.txt
~~~

Job **build_package** nằm ở stage trước trigger nên artifact đã được tạo và upload khi **test_child** bắt đầu. Trigger job chuyển ID của parent pipeline sang child qua biến **PARENT_PIPELINE_ID**. Child dùng **needs:pipeline:job** để tải artifact từ job thành công đó.

Giữ pipeline ID dưới dạng chuỗi trong YAML, ví dụ **"$PARENT_PIPELINE_ID"**, để tránh bị YAML phân tích thành số. **needs:pipeline:job** chỉ lấy artifact từ job đã hoàn tất thành công trong cùng parent-child hierarchy; nó không phải cơ chế chờ một job tương lai hoặc lấy artifact tùy ý từ project khác.

Theo tài liệu GitLab hiện hành, tính năng lấy artifact từ upstream pipeline bằng **needs:pipeline:job** thuộc các gói Premium và Ultimate. Hãy kiểm tra tier của GitLab instance trước khi chọn cách truyền artifact cho quy trình cần triển khai trên nhiều gói.

## 6. Nhận diện chu trình chờ artifact

Một lỗi thiết kế phổ biến là trigger job chờ child hoàn tất, trong khi child lại cần artifact từ một job parent chỉ chạy sau trigger.

~~~text
Parent:
  build_package       (stage build)
       |
       v
  trigger_child      (stage verify, strategy: mirror)
       |
       | chờ child kết thúc
       v
  publish_manifest   (stage deploy)

Child:
  test_package
       |
       +-- chờ artifact từ publish_manifest
~~~

Đây là phụ thuộc vòng:

1. Child chờ **publish_manifest** tạo artifact.
2. **publish_manifest** ở stage sau trigger nên chờ trigger job hoàn tất.
3. Trigger job dùng **strategy: mirror**, nên chờ child hoàn tất.
4. Child không thể hoàn tất trước khi nhận artifact; parent không thể chạy job tạo artifact trước khi child hoàn tất.

Để sửa, đưa job tạo artifact lên stage trước trigger, hoặc để child tự tạo artifact mà nó cần. Nếu artifact chỉ được tạo sau child, hãy chuyển bước tiêu thụ artifact sang một job parent ở stage sau child thay vì yêu cầu child đọc ngược kết quả tương lai.

Trước khi thêm **needs:pipeline:job**, hãy xác nhận job được tham chiếu đã chạy trong cùng hierarchy và đã thành công trước khi child bắt đầu cần dữ liệu. Không dùng artifact từ job chưa chạy làm cơ chế đồng bộ.

## 7. Chọn trigger strategy để trạng thái không bị che khuất

Mặc định, trigger job được đánh dấu thành công ngay khi downstream pipeline được tạo thành công. Child pipeline vẫn có thể đang chạy hoặc thất bại sau đó. Nếu parent không chờ child, trạng thái tổng thể của parent có thể không phản ánh kết quả kiểm thử trong child.

GitLab hỗ trợ:

| Strategy | Hành vi |
|---|---|
| Không khai báo strategy | Trigger job hoàn tất khi downstream pipeline được tạo; không chờ toàn bộ child. |
| **mirror** | Trigger job chờ và phản ánh trạng thái downstream pipeline. |
| **depend** | Chờ downstream theo cơ chế cũ; GitLab không khuyến nghị dùng khi có thể dùng **mirror**. |

Ví dụ:

~~~yaml
test_backend:
  stage: verify
  trigger:
    include:
      - local: .gitlab/ci/backend-tests.yml
    strategy: mirror
~~~

Với **strategy: mirror**, lỗi trong child được phản ánh lên trigger job và parent pipeline. Các job ở stage sau của parent không chạy cho đến khi child đạt trạng thái cho phép tiếp tục.

**strategy: mirror** được hỗ trợ từ GitLab 18.2. Nếu instance đang chạy phiên bản cũ hơn, kiểm tra YAML reference đúng phiên bản trước khi dùng; không thay thế bằng **depend** mà không hiểu khác biệt trạng thái của hai cơ chế.

Nếu child tạo test report hoặc security report cần xuất hiện trong merge request widget, hãy dùng **strategy: mirror** để parent chờ child hoàn tất và nhận kết quả báo cáo. Không giả định report của child sẽ được hiển thị đầy đủ nếu parent kết thúc trước child.

Một số điểm về manual jobs:

- Manual job tùy chọn trong child không làm downstream pipeline hoặc trigger job bị giữ ở trạng thái chờ; child có thể được coi là thành công mà manual job đó chưa chạy.
- Manual job dạng blocking phải được xử lý trước khi trigger job mirror hoàn tất.
- Nếu bước phê duyệt là điều kiện bắt buộc để release, hãy khai báo rõ nó là blocking manual job và xác nhận trạng thái trong pipeline graph.

Không dùng trigger job mặc định như một quality gate nếu parent phải chờ kết quả test hoặc security scan ở child. Ngược lại, nếu downstream được chạy độc lập và parent không cần chờ, hãy ghi rõ mục đích đó để người review không nhầm trạng thái tạo pipeline với trạng thái hoàn thành công việc.

## 8. Tránh deadlock với resource_group

**resource_group** tuần tự hóa các job cùng truy cập một tài nguyên, chẳng hạn môi trường staging hoặc production. Khi parent trigger child bằng **strategy: mirror**, cần cẩn thận nếu cả parent và child cùng yêu cầu một resource group.

Ví dụ tình huống lỗi:

- Parent có trigger job chờ child bằng **strategy: mirror**.
- Child có job triển khai yêu cầu **resource_group: production**.
- Parent có job deploy ở stage sau cũng yêu cầu **resource_group: production**.
- Với process mode như **oldest_first**, job parent có thể được ưu tiên trước child nhưng lại không thể chạy cho đến khi trigger job kết thúc. Child thì đang chờ resource group.

Kết quả là parent chờ child, child chờ resource group và job parent giữ quyền ưu tiên cho đến khi trigger hoàn tất. Quy trình không thể tiến lên.

Khi cần tuần tự hóa cả một workflow parent-child, hãy đặt resource group ở trigger job của parent để khóa toàn bộ đoạn downstream trong thời gian child chạy; tránh để job child tiếp tục yêu cầu cùng resource group đang được parent giữ. Chọn đúng nơi sở hữu lock và kiểm tra process mode trước khi áp dụng.

~~~yaml
run_deployment_pipeline:
  stage: deploy
  trigger:
    include:
      - local: .gitlab/ci/deploy-child.yml
    strategy: mirror
  resource_group: production
~~~

Trong cấu hình này, trigger job đại diện cho toàn bộ thao tác triển khai child và giữ resource group cho đến khi downstream hoàn tất. Các job bên trong child không nên giành lại cùng resource group nếu nó đã bị giữ ở bridge job.

## 9. Giữ các bước sau trigger đủ minh bạch

Tách pipeline không có nghĩa là gom mọi chi tiết vào một trigger job tên chung chung. Người vận hành cần hiểu parent đang giao việc gì, child sẽ thực hiện các bước nào và lỗi xuất hiện ở đâu.

Áp dụng các nguyên tắc:

- Đặt tên trigger theo miền chức năng và kết quả, ví dụ **test_backend_service**, **build_mobile_app** hoặc **deploy_staging_child**.
- Đặt tên file child thể hiện mục đích, chẳng hạn **backend-tests.yml** hoặc **frontend-release.yml**.
- Trong child, giữ stage và job có tên mô tả hành động thực tế như **lint**, **unit_tests**, **package_image** và **publish_report**.
- Không tạo một chuỗi trigger lồng nhau chỉ để che các job nhỏ; dùng job bình thường hoặc include nếu không cần pipeline riêng.
- Giữ các quality gate, phê duyệt thủ công và bước release ở vị trí dễ tìm trong pipeline graph.
- Dùng **strategy: mirror** khi trạng thái child phải ảnh hưởng đến parent.
- Lưu artifact và report với tên rõ ràng, thời hạn phù hợp và đường dẫn ổn định.
- Khi dùng dynamic child pipeline, lưu file YAML sinh ra thành artifact để người review có thể kiểm tra cấu hình đã tạo.

Child pipeline được xem từ trang chi tiết của parent pipeline; nó không xuất hiện như một pipeline độc lập trong danh sách pipeline của project. Vì vậy, trigger job cần tên rõ ràng và người vận hành cần biết mở child pipeline từ parent graph để xem từng job.

Không nên tạo quá nhiều child pipeline chỉ để giảm số dòng trong file YAML. Nếu một bước cần được debug thường xuyên, hãy bảo đảm tên job, log, artifact và file cấu hình của nó dễ truy cập.

## 10. Phân biệt parent-child với multi-project pipeline

Multi-project pipeline cũng dùng trigger job nhưng kích hoạt pipeline ở project khác. Nó có ranh giới quyền và vòng đời khác parent-child:

| Thuộc tính | Parent-child | Multi-project |
|---|---|---|
| Project | Cùng project | Project khác |
| Ref và commit | Cùng ref và commit với parent | Chọn ref của downstream project |
| Cấu hình | File child được include | Cấu hình của project downstream |
| Trạng thái | Ảnh hưởng parent khi có trigger strategy | Ảnh hưởng project downstream; ảnh hưởng parent khi có trigger strategy |
| Hiển thị | Mở từ trang chi tiết parent | Xuất hiện trong danh sách pipeline của project downstream |
| Giới hạn lồng nhau | Tối đa hai cấp child | Không có giới hạn lồng nhau theo mô hình parent-child |
| Quyền | Cùng project context | Người kích hoạt phải có quyền tạo pipeline trong project đích |

Không dùng multi-project pipeline để mô phỏng một child pipeline nội bộ nếu các thành phần thực sự thuộc cùng project. Ngược lại, nếu một nhóm dịch vụ có quyền, lịch release và chủ sở hữu riêng, multi-project pipeline có thể tạo ranh giới rõ hơn.

Với multi-project pipeline, **needs:project** tải artifact từ job thành công gần nhất trên ref được chỉ định nhưng không chờ pipeline upstream hoàn tất. Nếu cần thứ tự, hãy thiết kế upstream hoàn tất trước hoặc dùng cơ chế đồng bộ phù hợp; đừng xem **needs:project** như một dependency chờ job ở project khác.

## 11. Nhận diện nguồn pipeline trong child

Trong child pipeline, **CI_PIPELINE_SOURCE** có giá trị **parent_pipeline**. Nó không phải **merge_request_event**, kể cả khi parent pipeline được tạo bởi một merge request. Vì vậy, child dùng rule theo nguồn parent pipeline hoặc kiểm tra các biến MR được truyền từ parent.

Ví dụ:

~~~yaml
child_checks:
  stage: test
  script:
    - ./scripts/test.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "parent_pipeline"'
~~~

Nếu chỉ muốn chạy một job trong child khi parent là MR pipeline:

~~~yaml
mr_child_checks:
  stage: test
  script:
    - ./scripts/test-changed-files.sh
  rules:
    - if: '$CI_MERGE_REQUEST_ID'
~~~

Các biến **CI_MERGE_REQUEST_*** từ parent được truyền cho child. Không dùng điều kiện **CI_PIPELINE_SOURCE == "merge_request_event"** bên trong child để nhận diện MR, vì giá trị source của child vẫn là **parent_pipeline**.

Điều kiện rules phải được đặt sao cho child thực sự tạo ra job cần chạy. Nếu child chỉ có job yêu cầu **merge_request_event**, pipeline có thể được tạo thành công nhưng không có job nào phù hợp.

## 12. Checklist thiết kế trước khi thêm trigger

Trước khi tạo một child pipeline mới, hãy trả lời:

1. **Ranh giới:** Phần công việc này có stage, artifact, quyền hoặc vòng đời riêng đủ để cần một pipeline con không?
2. **Chủ sở hữu:** Pipeline nào chịu trách nhiệm điều phối và quyết định khi nào child được tạo?
3. **Đầu vào:** Child cần biến, input hoặc artifact nào? Các dữ liệu đó đã sẵn sàng trước trigger chưa?
4. **Đầu ra:** Parent cần biết trạng thái, report, artifact hay chỉ cần biết downstream đã được tạo?
5. **Trạng thái:** Có cần **strategy: mirror** để lỗi child làm parent thất bại không?
6. **Chu trình:** Child có chờ job parent nằm sau trigger không? Child có thể kích hoạt lại parent hoặc một pipeline quay về nó không?
7. **Tài nguyên:** Parent và child có cùng yêu cầu resource group, deployment lock hoặc môi trường độc quyền không?
8. **Quan sát:** Người review có thể tìm được file child, trigger job, job lỗi và report trong vài thao tác không?
9. **Độ sâu:** Cấu trúc có vượt quá hai cấp child pipeline hoặc tạo quá nhiều downstream pipeline không?
10. **Thay thế:** Một include hoặc job bình thường có giải quyết được nhu cầu với ít lớp điều phối hơn không?

## 13. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Parent xanh nhưng child thất bại | Trigger job dùng hành vi mặc định và hoàn tất ngay sau khi child được tạo. | Dùng **strategy: mirror** nếu parent phải phản ánh trạng thái child. |
| Trigger job pending lâu nhưng không có Runner | Trigger job không dùng Runner; GitLab đang gặp vấn đề khi tạo downstream pipeline. | Kiểm tra cấu hình include, quyền tạo pipeline và lỗi bridge job. |
| Child không có job nào | Rules trong child không khớp; child dùng **merge_request_event** thay vì **parent_pipeline**. | Dùng **CI_PIPELINE_SOURCE == "parent_pipeline"** hoặc **CI_MERGE_REQUEST_ID** khi phù hợp. |
| Child không đọc được artifact của parent | Job tạo artifact chưa thành công, pipeline ID sai hoặc job không cùng hierarchy. | Dùng **needs:pipeline:job** với pipeline ID dạng chuỗi và job đã thành công. |
| Pipeline bị treo khi child chờ artifact | Child cần artifact từ job parent chỉ chạy sau trigger đang chờ child. | Chuyển producer lên trước trigger hoặc để child tự tạo dữ liệu. |
| Trigger lặp không dừng | Child hoặc downstream kích hoạt lại workflow ban đầu mà không có điều kiện chặn. | Chọn một orchestrator, thiết kế trigger một chiều và giới hạn nguồn/ref. |
| Deploy child bị deadlock | Parent và child cùng tranh một resource group với process mode tạo thứ tự chờ vòng. | Đặt lock ở bridge job parent cho toàn workflow và bỏ yêu cầu lock trùng ở child. |
| Không thấy chi tiết job child trong project pipeline list | Child pipeline được hiển thị từ trang chi tiết parent. | Mở pipeline graph của parent và chọn bridge job/downstream pipeline. |
| Parent tiếp tục release khi child có manual gate chưa chạy | Manual job trong child là tùy chọn nên không chặn trạng thái downstream. | Đặt manual gate thành blocking nếu đó là điều kiện release bắt buộc. |
| Pipeline graph có quá nhiều tầng | Tạo child pipeline cho từng bước nhỏ hoặc chain trigger không cần thiết. | Dùng job/include cho phần đơn giản; giữ child pipeline cho ranh giới chức năng thực sự. |

Khi điều tra một pipeline treo, hãy xác định job đang chờ điều gì: tạo downstream, child status, artifact, manual approval hay resource group. Ghi lại pipeline ID, bridge job, job producer, job consumer và resource group để thấy đường phụ thuộc đầy đủ.

## 14. Bài thực hành

Tạo một repository thử nghiệm với pipeline cha và child:

1. Tạo job **build_package** trong parent, sinh một file artifact có commit SHA và khai báo **artifacts:paths**.
2. Tạo trigger job **test_child** ở stage sau, truyền **CI_PIPELINE_ID** thành **PARENT_PIPELINE_ID** và dùng **strategy: mirror**.
3. Trong child, tạo job **test_parent_package** dùng **needs:pipeline:job** để tải artifact từ parent và kiểm tra nội dung.
4. Cố ý đổi child để tham chiếu một job parent ở stage sau trigger; quan sát dependency không thể hoàn tất và sửa lại bằng cách chuyển producer lên trước.
5. Tạo một job test thất bại trong child và xác nhận trigger job cùng parent pipeline phản ánh trạng thái thất bại.
6. Tạo manual job tùy chọn, sau đó chuyển thành blocking manual job để so sánh tác động đến trigger status.
7. Thêm **resource_group** cho job trong child và trigger job; thử nghiệm trong môi trường an toàn để nhận diện nguy cơ khóa vòng, sau đó chuyển lock về bridge job.
8. Đặt tên child job và stage theo hành động thực tế, mở child pipeline từ parent graph và kiểm tra có thể tìm thấy log, artifact, report mà không phải đoán.
9. Thử một child pipeline kích hoạt grandchild, sau đó xác định giới hạn chiều sâu trước khi thiết kế thêm tầng.

## 15. Tự kiểm tra

- [ ] Tôi phân biệt được trigger job với job thực thi trên Runner.
- [ ] Tôi biết khi nào dùng include/job và khi nào cần parent-child pipeline.
- [ ] Tôi thiết kế được đồ thị phụ thuộc một chiều từ producer đến consumer.
- [ ] Tôi biết **needs:pipeline:job** chỉ tải artifact từ job đã thành công trong cùng hierarchy.
- [ ] Tôi nhận diện được chu trình khi child chờ artifact từ job parent sau trigger.
- [ ] Tôi hiểu khác biệt giữa trigger mặc định, **strategy: mirror** và **strategy: depend**.
- [ ] Tôi biết manual job tùy chọn và blocking manual job ảnh hưởng trạng thái downstream khác nhau.
- [ ] Tôi nhận diện được deadlock khi parent-child cùng tranh một resource group.
- [ ] Tôi biết cách giữ trigger, child job, report và bước phê duyệt dễ quan sát.
- [ ] Tôi phân biệt parent-child pipeline và multi-project pipeline.
- [ ] Tôi biết **CI_PIPELINE_SOURCE** trong child là **parent_pipeline**.
- [ ] Tôi giới hạn độ sâu và số lượng downstream pipeline theo nhu cầu thực tế.

## Tài liệu tham khảo

- [GitLab Docs: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [GitLab Docs: CI/CD YAML reference — trigger:strategy và needs:pipeline:job](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Downstream pipeline troubleshooting](https://docs.gitlab.com/ci/pipelines/downstream_pipelines_troubleshooting/)
- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [GitLab Docs: CI/CD inputs for downstream pipelines](https://docs.gitlab.com/ci/inputs/)
