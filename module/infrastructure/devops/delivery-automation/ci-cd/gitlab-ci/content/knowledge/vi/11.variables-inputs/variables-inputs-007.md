# Đầu vào có kiểu bằng inputs trong phạm vi được phiên bản hỗ trợ

Bài học thuộc chương **Biến và đầu vào** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Khi một pipeline hoặc cấu hình dùng lại cần nhận tham số, ta thường dùng CI/CD variables. Tuy nhiên, biến là chuỗi môi trường có thể được ghi đè theo nhiều cấp và không tự mô tả kiểu hay tập giá trị hợp lệ. **CI/CD inputs** cung cấp một hợp đồng đầu vào rõ ràng hơn: khai báo tên, kiểu dữ liệu, giá trị mặc định và điều kiện kiểm tra ngay trong cấu hình. GitLab xác thực đầu vào khi tạo pipeline hoặc nạp cấu hình, sau đó nội suy giá trị vào YAML trước khi job chạy.

Sau bài học, bạn có thể:

- Khai báo đầu vào bằng **spec:inputs** trong header của cấu hình GitLab CI/CD.
- Dùng các kiểu **string**, **number**, **boolean** và **array**.
- Giới hạn giá trị bằng **default**, **options**, **regex** và **description**.
- Giải thích thời điểm nội suy **$[[ inputs.name ]]** và cách giá trị được đưa vào cấu hình.
- Truyền đầu vào cho cấu hình được include, pipeline thủ công, API và pipeline downstream.
- Phân biệt **spec:inputs** với CI/CD variables và job-level inputs theo phiên bản hỗ trợ.

## 1. Inputs là hợp đồng đầu vào của cấu hình

**spec:inputs** khai báo những tham số mà một file cấu hình CI/CD chấp nhận. Mỗi input có tên và có thể có các thuộc tính như kiểu dữ liệu, giá trị mặc định, danh sách lựa chọn, biểu thức kiểm tra và mô tả.

Ví dụ, một cấu hình triển khai có thể nhận:

- **environment**: môi trường đích, chỉ cho phép staging hoặc production.
- **replicas**: số bản sao cần triển khai, phải là số.
- **run-scan**: cờ bật/tắt một bước kiểm tra, phải là boolean.

Nếu đầu vào không đáp ứng hợp đồng, GitLab báo lỗi xác thực khi tạo pipeline hoặc nạp cấu hình. Điều này giúp phát hiện giá trị sai trước khi Runner thực thi script.

Inputs không phải biến môi trường. Giá trị được nội suy vào cấu hình khi GitLab xử lý YAML; nó không tự xuất hiện trong script dưới dạng biến $ENVIRONMENT. Nếu muốn truyền giá trị cho lệnh shell, hãy đặt biểu thức input trong lệnh hoặc ánh xạ nó vào một biến cấu hình phù hợp.

## 2. Khai báo spec:inputs và dấu phân cách ---

**spec** phải nằm ở đầu file cấu hình, trong phần header. Khi cùng file chứa cả khai báo input và job, đặt dấu phân cách YAML **---** sau header:

~~~yaml
spec:
  inputs:
    environment:
      description: "Môi trường triển khai"
      type: string
      default: staging
      options:
        - staging
        - production
---

deploy:
  stage: deploy
  script:
    - ./deploy.sh "$[[ inputs.environment ]]"
~~~

Phần trước dấu phân cách định nghĩa hợp đồng đầu vào. Phần sau là cấu hình pipeline sử dụng input. Biểu thức **$[[ inputs.environment ]]** được thay bằng giá trị đã xác thực khi GitLab tạo pipeline.

Nếu file chỉ là cấu hình được include, input vẫn được khai báo trong header của chính file đó. File gọi phải truyền giá trị bằng **include:inputs** nếu input không có mặc định hoặc nếu muốn ghi đè giá trị mặc định.

### Input bắt buộc và giá trị mặc định

Input không có **default** là bắt buộc. Người gọi phải truyền giá trị mỗi lần cấu hình đó được nạp. Nếu có default, input trở thành tùy chọn và GitLab dùng giá trị mặc định khi không nhận được giá trị khác.

~~~yaml
spec:
  inputs:
    version:
      description: "Phiên bản cần kiểm tra"
    environment:
      description: "Môi trường chạy"
      default: staging
---

verify_release:
  script:
    - ./verify.sh "$[[ inputs.version ]]" "$[[ inputs.environment ]]"
~~~

Trong ví dụ, version bắt buộc phải được cung cấp; environment mặc định là staging.

Với input cấp pipeline trong file .gitlab-ci.yml chính, nên khai báo default cho mọi input. Pipeline tự động có thể được tạo từ push, merge request, tag hoặc lịch chạy mà không có người nhập dữ liệu. Nếu một input cấp pipeline không có mặc định và nguồn kích hoạt không truyền giá trị, pipeline có thể thất bại ngay ở bước tạo cấu hình. Input bắt buộc không có mặc định phù hợp hơn với cấu hình dùng lại khi mọi nơi include đều chủ động truyền giá trị.

## 3. Các kiểu dữ liệu được hỗ trợ

Mặc định, input có kiểu **string**. Có thể khai báo kiểu rõ ràng bằng **type**:

| Kiểu | Giá trị được chấp nhận | Ví dụ sử dụng |
|---|---|---|
| string | Chuỗi ký tự; đây là kiểu mặc định. | Tên môi trường, tên stage, phiên bản ứng dụng. |
| number | Giá trị số. | Số replica, số lần thử, giới hạn song song. |
| boolean | true hoặc false. | Bật/tắt một bước hoặc chọn chính sách cho phép lỗi. |
| array | Danh sách giá trị. | Danh sách job phụ thuộc, tag hoặc thành phần cần xử lý. |

Ví dụ:

~~~yaml
spec:
  inputs:
    environment:
      type: string
      default: staging
    replicas:
      type: number
      default: 2
    allow-scan-failure:
      type: boolean
      default: false
    build-jobs:
      type: array
      default:
        - compile
---

compile:
  stage: build
  script:
    - ./compile.sh

test:
  stage: test
  needs: $[[ inputs.build-jobs ]]
  script:
    - ./test.sh

security_scan:
  stage: test
  allow_failure: $[[ inputs.allow-scan-failure ]]
  script:
    - ./security-scan.sh

deploy:
  stage: deploy
  script:
    - ./deploy.sh --environment "$[[ inputs.environment ]]" --replicas "$[[ inputs.replicas ]]"
~~~

Ở đây:

- **build-jobs** được nội suy vào toàn bộ giá trị YAML của needs, nên vẫn là một danh sách.
- **allow-scan-failure** được nội suy vào allow_failure dưới dạng boolean.
- **environment** và **replicas** nằm trong một chuỗi lệnh shell, vì vậy phần nội suy trở thành văn bản trong chuỗi lệnh.

Khi input thay thế toàn bộ một giá trị YAML, GitLab giữ kiểu dữ liệu đã khai báo. Khi input nằm bên trong một chuỗi lớn hơn, giá trị được nội suy thành chuỗi. Sự khác biệt này quan trọng với các trường YAML cần boolean, number hoặc array.

GitLab cũng đặt giới hạn kích thước cho nội suy: chuỗi có chứa input không được vượt quá 1 MB và phần biểu thức input bên trong dấu nội suy không được vượt quá 1 KB. Hãy dùng input cho tham số cấu hình gọn, có ý nghĩa; không truyền khối dữ liệu lớn qua biểu thức nội suy.

## 4. Xác thực giá trị với options, regex và default

Input có thể được giới hạn để pipeline chỉ nhận giá trị đã dự kiến.

### options: danh sách lựa chọn hợp lệ

~~~yaml
spec:
  inputs:
    environment:
      type: string
      description: "Môi trường đích"
      options:
        - development
        - staging
        - production
      default: staging
---

deploy:
  script:
    - ./deploy.sh "$[[ inputs.environment ]]"
~~~

Giá trị truyền vào phải khớp chính xác một lựa chọn, bao gồm cả chữ hoa/chữ thường. Nếu có default, giá trị mặc định cũng phải nằm trong danh sách options. Tài liệu GitLab hiện quy định tối đa 50 lựa chọn cho một input. Hỗ trợ options cho array input được bổ sung trong GitLab 19.0.

### regex: kiểm tra định dạng chuỗi

~~~yaml
spec:
  inputs:
    version:
      type: string
      description: "Phiên bản theo dạng vX.Y.Z"
      regex: '^v\d+\.\d+\.\d+$'
      default: v1.2.3
---

release:
  script:
    - ./release.sh "$[[ inputs.version ]]"
~~~

**regex** kiểm tra chuỗi theo biểu thức chính quy RE2. Không đặt dấu / bao quanh biểu thức. Thuộc tính này chỉ dùng cho input kiểu string; không dùng regex để kiểm tra number hoặc boolean. Nếu có default, giá trị mặc định phải khớp biểu thức.

### description: mô tả mục đích và định dạng

**description** giúp người dùng hiểu input dùng làm gì và nên nhập giá trị nào. Nó không thay đổi giá trị hoặc hành vi xác thực.

Một hợp đồng đầu vào tốt nên:

- Dùng tên ngắn, rõ ý nghĩa và nhất quán.
- Ghi description khi tên input chưa đủ giải thích.
- Chọn default an toàn cho pipeline tự động.
- Dùng options khi chỉ có một tập giá trị cho phép.
- Dùng regex khi cần kiểm tra định dạng như phiên bản hoặc mã phát hành.
- Chọn kiểu dữ liệu đúng với trường YAML sẽ nhận giá trị.

## 5. Nội suy input và thời điểm giá trị được xử lý

GitLab dùng cú pháp **$[[ inputs.input-name ]]** để đưa giá trị input vào cấu hình. Input được đánh giá khi GitLab lấy và xử lý cấu hình trong quá trình tạo pipeline, trước khi Runner thực thi job.

~~~mermaid
flowchart TD
    A[Người gọi cung cấp input] --> B[GitLab đọc spec:inputs]
    B --> C{Kiểu và ràng buộc hợp lệ?}
    C -->|Không| D[Báo lỗi xác thực, không tạo pipeline]
    C -->|Có| E["Nội suy $[[ inputs.name ]] vào YAML"]
    E --> F[GitLab hợp nhất và tạo pipeline]
    F --> G[Runner thực thi job]
~~~

Vì input được nội suy trước khi job chạy:

- Nó có thể thay thế tên job, stage, giá trị cấu hình, danh sách needs hoặc tham số trong script.
- Script không cần chờ một biến môi trường được gán lúc runtime để biết cấu hình input.
- Thay đổi biến môi trường trong job không làm thay đổi giá trị input đã nội suy.
- Input được định nghĩa trong một file chỉ khả dụng trong file có spec khai báo nó. File khác phải nhận giá trị qua cơ chế truyền input tương ứng.

Ví dụ input được dùng trong tên job:

~~~yaml
spec:
  inputs:
    job-prefix:
      type: string
      default: app
---

"$[[ inputs.job-prefix ]]-lint":
  stage: test
  script:
    - ./lint.sh
~~~

Với job-prefix=frontend, tên job được tạo là frontend-lint.

### Giữ đúng kiểu và trích dẫn giá trị

Khi input thay thế toàn bộ giá trị YAML, hãy để biểu thức đứng riêng:

~~~yaml
allow_failure: $[[ inputs.allow-scan-failure ]]
needs: $[[ inputs.build-jobs ]]
~~~

Khi đưa input vào chuỗi lệnh, hãy đặt biểu thức trong dấu nháy phù hợp với shell:

~~~yaml
script:
  - ./deploy.sh --environment "$[[ inputs.environment ]]"
~~~

Kiểu dữ liệu và ràng buộc input không tự động làm sạch mọi chuỗi để có thể ghép vào lệnh shell tùy ý. Nếu input đến từ người dùng hoặc hệ thống ngoài, hãy giới hạn bằng options/regex, trích dẫn đúng ngữ cảnh và tránh dựng lệnh shell bằng cách nối chuỗi không kiểm soát.

## 6. Truyền input cho cấu hình được include

Inputs đặc biệt hữu ích khi tạo cấu hình dùng lại. File được include khai báo hợp đồng bằng spec:inputs; file chính truyền giá trị qua include:inputs.

File ci/deploy.yml:

~~~yaml
spec:
  inputs:
    environment:
      type: string
      description: "Môi trường triển khai"
      options:
        - staging
        - production
      default: staging
---

deploy:
  stage: deploy
  script:
    - ./deploy.sh "$[[ inputs.environment ]]"
~~~

File .gitlab-ci.yml chính:

~~~yaml
include:
  - local: ci/deploy.yml
    inputs:
      environment: production
~~~

GitLab nạp ci/deploy.yml, kiểm tra giá trị production theo hợp đồng của file đó rồi nội suy giá trị vào job deploy.

Nếu cùng một file được include nhiều lần, mỗi mục include phải truyền input riêng cho lần include đó. Input của file được include không tự động trở thành input dùng chung trong file chính. Tương tự, file được include không thể tự đọc input khai báo ở file gọi; nếu cần giá trị, file gọi phải truyền nó qua include:inputs.

## 7. Inputs cấp pipeline: chạy thủ công, API và lịch chạy

Từ GitLab 17.11, có thể khai báo input cho toàn bộ pipeline trong header spec:inputs của file .gitlab-ci.yml chính. Người dùng có thể nhập giá trị khi chạy pipeline thủ công; các hệ thống khác có thể truyền giá trị qua API hoặc cơ chế kích hoạt được hỗ trợ.

Ví dụ:

~~~yaml
spec:
  inputs:
    environment:
      type: string
      description: "Môi trường triển khai"
      options: [staging, production]
      default: staging
    replicas:
      type: number
      description: "Số replica"
      default: 2
---

deploy:
  stage: deploy
  script:
    - ./deploy.sh "$[[ inputs.environment ]]" "$[[ inputs.replicas ]]"
~~~

Trong giao diện GitLab, mở **Build > Pipelines > New pipeline**, chọn branch hoặc tag rồi điền các input được khai báo. GitLab hiển thị giá trị mặc định và kiểm tra kiểu dữ liệu trước khi tạo pipeline.

Pipeline inputs phải được khai báo trong spec:inputs của file .gitlab-ci.yml chính. Inputs nằm trong file được include không thay thế định nghĩa input cấp pipeline. Một pipeline có giới hạn số input; tài liệu hiện tại quy định tối đa 20 pipeline inputs.

### Tạo pipeline qua Pipelines API

Từ GitLab 17.10, Pipelines API hỗ trợ thuộc tính inputs dưới feature flag; tính năng này được bật mặc định trong giai đoạn đầu và generally available từ GitLab 18.1.

Ví dụ request:

~~~http
POST /api/v4/projects/123/pipeline?ref=main
Content-Type: application/json
PRIVATE-TOKEN: <api-token>

{
  "inputs": {
    "environment": "staging",
    "replicas": 3
  }
}
~~~

ref chọn branch hoặc tag. inputs là object ánh xạ tên input với giá trị tương ứng; GitLab xác thực giá trị theo spec:inputs của pipeline. API access token vẫn phải có quyền phù hợp để tạo pipeline. Không đưa token thật vào ví dụ, repository hoặc log.

### Kích hoạt bằng Pipeline Trigger API

Pipeline Trigger API cũng hỗ trợ truyền inputs. Ví dụ:

~~~sh
curl --request POST \
  --form "token=$TRIGGER_TOKEN" \
  --form "ref=main" \
  --form "inputs[environment]=staging" \
  --form "inputs[replicas]=3" \
  "$GITLAB_URL/api/v4/projects/123/trigger/pipeline"
~~~

Trigger token phải được lưu trong secret store hoặc CI/CD variable được bảo vệ. Inputs giúp truyền tham số có kiểu và được xác thực; token chỉ dùng để xác thực yêu cầu kích hoạt pipeline. Không đặt token trong file cấu hình hoặc in nó ra log.

Inputs cấp pipeline cũng có thể được cung cấp qua pipeline schedule, push options và các cơ chế trigger/downstream được GitLab hỗ trợ. Với pipeline tự động, giá trị mặc định giúp pipeline vẫn tạo được khi nguồn kích hoạt không gửi input.

## 8. Truyền inputs cho child pipeline và multi-project pipeline

Pipeline cha có thể truyền input cho child pipeline hoặc pipeline ở dự án khác. Pipeline nhận phải khai báo các input trong spec:inputs của cấu hình mà nó chạy.

### Child pipeline

File cấu hình child pipeline ci/child.yml:

~~~yaml
spec:
  inputs:
    component:
      type: string
      options: [api, web]
      default: api
---

test_component:
  script:
    - ./test-component.sh "$[[ inputs.component ]]"
~~~

Job trong pipeline cha:

~~~yaml
test_web_child:
  stage: test
  trigger:
    include:
      - local: ci/child.yml
        inputs:
          component: web
~~~

trigger:include:inputs truyền component=web cho cấu hình child. Tùy chọn truyền input cho child pipeline được giới thiệu trong GitLab 17.11.

### Multi-project pipeline

Pipeline downstream trong dự án platform/deployment khai báo:

~~~yaml
spec:
  inputs:
    environment:
      type: string
      options: [staging, production]
      default: staging
---

deploy:
  script:
    - ./deploy.sh "$[[ inputs.environment ]]"
~~~

Pipeline upstream có thể truyền giá trị bằng trigger:inputs:

~~~yaml
deploy_downstream:
  stage: deploy
  trigger:
    project: platform/deployment
    branch: main
    inputs:
      environment: production
~~~

trigger:inputs được giới thiệu trong GitLab 17.11. Pipeline downstream phải khai báo input tương ứng; GitLab xác thực giá trị theo hợp đồng ở dự án đích. Quyền truy cập và chính sách protected branch/environment của dự án đích vẫn áp dụng.

## 9. Phân biệt spec:inputs với CI/CD variables

Inputs và variables đều có thể truyền tham số, nhưng chúng phục vụ mục đích khác nhau:

| Tiêu chí | CI/CD inputs | CI/CD variables |
|---|---|---|
| Mục đích | Khai báo tham số có hợp đồng, kiểu và xác thực. | Cung cấp biến cấu hình hoặc môi trường cho job và script. |
| Kiểu dữ liệu | string, number, boolean, array. | Chủ yếu được sử dụng như chuỗi môi trường; có các kiểu variable riêng như file. |
| Xác thực | Có thể dùng options, regex và type. | Không có hợp đồng kiểu/giá trị được khai báo tương tự cho mọi biến. |
| Thời điểm | Nội suy khi tạo pipeline hoặc nạp cấu hình. | Được cung cấp trong môi trường thực thi theo phạm vi và thứ tự ưu tiên biến. |
| Cách tham chiếu | $[[ inputs.name ]]. | $VARIABLE hoặc ${VARIABLE} trong shell; cách mở rộng ở YAML phụ thuộc trường. |
| Bí mật | Không phù hợp để lưu secrets; giá trị tham gia cấu hình pipeline. | Có thể được quản lý bằng masked/protected variables hoặc secret provider. |
| Khả năng ghi đè | Giá trị được chốt khi xử lý cấu hình của lần chạy. | Có thể bị ghi đè bởi biến ở cấp có ưu tiên cao hơn. |

Nên dùng inputs cho các tham số có tập giá trị hoặc kiểu rõ ràng, như môi trường, phiên bản, số replica, danh sách job phụ thuộc hoặc lựa chọn bộ kiểm thử. Dùng variables cho thông tin cần xuất hiện trong môi trường job, cấu hình runtime và dữ liệu bí mật được quản lý đúng cách.

Không dùng input để truyền password, token, private key hoặc credential. Input có thể được nội suy vào cấu hình và hiển thị cho người có quyền xem pipeline. Secrets cần nằm trong CI/CD variables được bảo vệ hoặc hệ thống quản lý bí mật bên ngoài.

### Inputs không thay thế kiểm soát quyền

Nếu production nằm trong danh sách options, điều đó chỉ xác nhận giá trị hợp lệ theo hợp đồng. Nó không chứng minh người gửi request được phép triển khai production. Hãy kết hợp inputs với protected branches, protected environments, quyền deploy, phê duyệt thủ công và quy tắc bảo vệ runner.

## 10. Phạm vi phiên bản và các tính năng liên quan

Các khả năng của inputs được bổ sung qua nhiều phiên bản. Với GitLab Self-Managed hoặc GitLab Dedicated, cần kiểm tra phiên bản thực tế và trạng thái feature flag trước khi sử dụng:

| Tính năng | Mốc hỗ trợ đáng chú ý | Ý nghĩa |
|---|---|---|
| spec:inputs | Giới thiệu beta ở 15.11; generally available ở 17.0. | Khai báo input cho file cấu hình dùng lại hoặc cấu hình pipeline. |
| include:inputs | Generally available ở 17.0. | Truyền giá trị cho input của file được include. |
| Pipeline-level inputs | Giới thiệu ở 17.11; generally available ở 18.1. | Nhận input khi chạy pipeline qua UI và các cơ chế/API được hỗ trợ. |
| Inputs trong Pipelines API và Trigger API | Có feature flag từ 17.10; generally available ở 18.1. | Truyền input có cấu trúc khi tạo hoặc kích hoạt pipeline qua API. |
| trigger:inputs và trigger:include:inputs | Giới thiệu ở 17.11. | Truyền input cho multi-project pipeline và child pipeline. |
| spec:inputs:rules | Giới thiệu ở 18.7. | Chọn options hoặc default theo giá trị input khác. |
| default: null trong input rules | Giới thiệu ở 18.9. | Cho phép người dùng nhập giá trị riêng trong trường hợp rule phù hợp. |
| spec:include cho định nghĩa input ngoài file | Giới thiệu ở 18.6 với feature flag; generally available ở 18.9. | Tái sử dụng định nghĩa inputs trong file riêng. |
| Job-level inputs | Giới thiệu ở 18.10. | Đầu vào riêng của job, có thể ghi đè khi chạy hoặc retry manual job; dùng cú pháp ${{ job.inputs.NAME }}. |
| options cho array input | Giới thiệu ở 19.0. | Giới hạn từng phần tử của array input bằng danh sách lựa chọn. |

Hai khả năng nâng cao cần lưu ý:

- Từ GitLab 18.7, **spec:inputs:rules** cho phép chọn options hoặc default của một input dựa trên giá trị input khác. Từ 18.9, có thể dùng default: null trong rule phù hợp để yêu cầu người dùng tự nhập giá trị.
- Từ GitLab 18.9, **spec:include** có thể nạp định nghĩa inputs từ file riêng. File ngoài chỉ chứa phần inputs; cấu hình chính khai báo đường dẫn trong header spec. Cách này hữu ích khi nhiều cấu hình cần dùng chung hợp đồng đầu vào.

### Phân biệt pipeline/configuration inputs với job-level inputs

spec:inputs khai báo đầu vào cho một file cấu hình hoặc toàn bộ pipeline. Cú pháp tham chiếu là:

~~~yaml
script:
  - echo "$[[ inputs.environment ]]"
~~~

Từ GitLab 18.10, job-level inputs là một cơ chế riêng, khai báo trực tiếp bên trong job và cho phép người dùng ghi đè khi chạy hoặc retry manual job:

~~~yaml
test_job:
  inputs:
    test_suite:
      default: unit
      description: "Bộ kiểm thử cần chạy"
      options: [unit, integration, e2e]
  script:
    - ./run-tests.sh "${{ job.inputs.test_suite }}"
~~~

Hai cú pháp không thể hoán đổi cho nhau. Khi cấu hình cần nhận tham số ở cấp pipeline hoặc cấu hình reusable, dùng spec:inputs. Khi cần tham số riêng cho một job manual/retry và phiên bản hỗ trợ, xem job-level inputs.

## 11. Lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân | Cách xử lý |
|---|---|---|
| Pipeline không được tạo vì thiếu input. | Input bắt buộc không có default, nguồn kích hoạt không truyền giá trị. | Thêm default cho pipeline input hoặc bảo đảm caller truyền đủ giá trị. |
| Giá trị bị từ chối dù nhìn có vẻ đúng. | Sai kiểu, không khớp options, hoặc không khớp regex. | Kiểm tra kiểu, chữ hoa/chữ thường, danh sách lựa chọn và biểu thức RE2. |
| Default value gây lỗi xác thực. | Giá trị mặc định không khớp kiểu, options hoặc regex. | Sửa default để thỏa mọi ràng buộc của input. |
| Input không có giá trị trong file được include. | Caller không truyền include:inputs, hoặc đang tham chiếu input được định nghĩa trong file khác. | Truyền input riêng cho mỗi include và tham chiếu trong đúng file khai báo spec. |
| Input array gây lỗi ở trường YAML. | Input được chèn vào một chuỗi thay vì thay thế toàn bộ giá trị hoặc cấu trúc không hợp lệ. | Dùng input array tại trường chấp nhận array, ví dụ needs: $[[ inputs.build-jobs ]]. |
| Input number/boolean trở thành chuỗi ngoài ý muốn. | Biểu thức nằm trong một chuỗi lớn hơn. | Đặt biểu thức ở vị trí thay thế toàn bộ giá trị YAML khi cần giữ kiểu. |
| Pipeline tự động lỗi dù chạy thủ công thành công. | Người chạy thủ công đã nhập input nhưng pipeline push/MR/tag không có giá trị. | Đặt default an toàn cho tất cả pipeline inputs. |
| Downstream pipeline không nhận input. | Pipeline nhận chưa khai báo spec:inputs, hoặc phiên bản chưa hỗ trợ trigger:inputs. | Kiểm tra cấu hình đích và phiên bản GitLab; truyền đúng qua trigger:include:inputs hoặc trigger:inputs. |
| Input bị dùng như secret. | Credential được truyền trong giá trị input hoặc nội suy vào cấu hình. | Chuyển secret sang protected/masked CI/CD variable hoặc secret provider. |

Khi debug, xác định đầu vào được khai báo ở cấp nào: file được include, pipeline chính, downstream hay job-level. Sau đó kiểm tra đúng cú pháp truyền và tham chiếu cho cấp đó. Không khắc phục lỗi bằng cách đổi tên input tùy tiện ở một phía vì caller và callee phải dùng cùng hợp đồng.

## 12. Quy trình thiết kế inputs

Khi tạo pipeline hoặc cấu hình dùng lại:

1. **Xác định tham số:** liệt kê các giá trị người gọi thực sự cần điều chỉnh.
2. **Chọn cấp đầu vào:** quyết định input thuộc file reusable, pipeline chính, child/multi-project pipeline hay một manual job.
3. **Khai báo kiểu:** chọn string, number, boolean hoặc array đúng với trường cấu hình nhận giá trị.
4. **Đặt ràng buộc:** thêm default, options, regex và description khi phù hợp.
5. **Nội suy đúng vị trí:** dùng $[[ inputs.name ]] và đặt biểu thức ở vị trí bảo toàn kiểu nếu trường YAML cần array, boolean hoặc number.
6. **Truyền từ caller:** dùng include:inputs, trigger:inputs, API hoặc giao diện phù hợp; mỗi cấu hình nhận input phải được truyền rõ ràng.
7. **Kiểm tra phiên bản:** đối chiếu lịch sử hỗ trợ của tính năng với GitLab instance đang chạy.
8. **Kiểm tra bảo mật:** không đưa secrets vào inputs; bảo vệ môi trường và quyền chạy các job có tác động bên ngoài.
9. **Thử cả trường hợp hợp lệ và không hợp lệ:** xác nhận giá trị đúng được chấp nhận, sai kiểu hoặc sai lựa chọn bị từ chối, và pipeline tự động vẫn chạy với default.

## 13. Tự kiểm tra

**Tình huống 1:** Một input khai báo type: number nhưng người gọi truyền three. GitLab xử lý thế nào?

Đáp án: xác thực kiểu thất bại và GitLab báo lỗi khi tạo pipeline hoặc nạp cấu hình. Job chưa được Runner thực thi.

**Tình huống 2:** Một pipeline input không có default được dùng trong merge request pipeline tự động. Vì sao có thể pipeline không được tạo?

Đáp án: merge request pipeline không có người nhập giá trị thủ công tại thời điểm tạo. Nếu nguồn kích hoạt không truyền input bắt buộc, GitLab không thể hoàn tất xác thực. Hãy đặt default hoặc dùng input bắt buộc trong cấu hình được include mà caller luôn truyền đủ.

**Tình huống 3:** Một file reusable khai báo input environment. File .gitlab-ci.yml chính có thể tham chiếu trực tiếp $[[ inputs.environment ]] của file reusable đó không?

Đáp án: không. Input chỉ khả dụng trong file có spec định nghĩa nó. File gọi truyền giá trị qua include:inputs; mỗi file dùng input trong phạm vi của chính nó.

**Tình huống 4:** Input kiểu boolean được dùng làm giá trị allow_failure. Nên nội suy như thế nào để giữ kiểu boolean?

Đáp án: đặt biểu thức thay thế toàn bộ giá trị YAML, ví dụ allow_failure: $[[ inputs.allow-scan-failure ]]. Nếu ghép vào chuỗi, giá trị được nội suy thành văn bản.

**Tình huống 5:** Một hệ thống ngoài cần tạo pipeline với environment=production và replicas=3. API có thể truyền những giá trị này dưới dạng inputs không?

Đáp án: có. Từ GitLab 18.1, Pipelines API và Pipeline Trigger API hỗ trợ inputs ở trạng thái generally available. Pipeline phải khai báo các input tương ứng trong spec:inputs; GitLab xác thực giá trị trước khi tạo pipeline.

**Tình huống 6:** Một job cần người dùng chọn bộ kiểm thử khi chạy manual job. Đây có phải cùng cơ chế với pipeline-level spec:inputs không?

Đáp án: không nhất thiết. Từ GitLab 18.10 có job-level inputs riêng cho tham số của job manual/retry, tham chiếu bằng ${{ job.inputs.NAME }}. Pipeline-level và reusable configuration inputs dùng spec:inputs với $[[ inputs.NAME ]].

Khi khai báo input có kiểu, mặc định và ràng buộc rõ ràng, pipeline có thể từ chối tham số sai trước khi chạy job. Phân biệt input của cấu hình, pipeline và job giúp truyền dữ liệu đúng phạm vi, tái sử dụng cấu hình có kiểm soát và giữ secrets trong cơ chế quản lý phù hợp.

## Tài liệu tham khảo

- [GitLab CI/CD inputs](https://docs.gitlab.com/ci/inputs/)
- [GitLab CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
- [Run a pipeline manually](https://docs.gitlab.com/ci/pipelines/)
- [Pipelines API](https://docs.gitlab.com/api/pipelines/)
- [Pipeline trigger tokens API](https://docs.gitlab.com/api/pipeline_triggers/)
- [Job inputs](https://docs.gitlab.com/ci/jobs/job_inputs/)
