# Xây dựng hợp đồng cho template hoặc component dùng chung

Trong một tổ chức có nhiều repository, các nhóm thường lặp lại cùng một cấu hình CI/CD: cài dependency, chạy lint, kiểm thử, quét bảo mật, build image, xuất báo cáo hoặc triển khai. Sao chép YAML giữa các project tạo ra nhiều biến thể gần giống nhau. Khi cần sửa một lỗi hoặc cập nhật công cụ, mỗi bản sao phải được tìm và sửa riêng; theo thời gian, các pipeline lệch nhau và hành vi khó dự đoán.

Template và CI/CD component giúp đóng gói quy trình dùng chung để nhiều project có thể tái sử dụng. Tuy nhiên, việc đặt một file YAML vào repository dùng chung chưa đủ để tạo ra một thành phần ổn định. Consumer cần biết cách cấu hình, component cần biết những gì nó có thể giả định, hai bên cần thống nhất job nào được tạo, stage nào được dùng, biến nào được đọc, artifacts nào được xuất và thay đổi phiên bản được quản lý ra sao.

Hợp đồng cho template hoặc component dùng chung mô tả giao diện và hành vi mà consumer có thể dựa vào. Hợp đồng tốt giúp component tái sử dụng được mà không gây xung đột với pipeline hiện có, không làm rò rỉ secrets, không áp đặt Runner hoặc quyền ngoài dự kiến và có thể nâng cấp theo quy trình tương thích.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Trong chương Thiết kế và bảo trì, người học sẽ xác định hợp đồng cho template hoặc component dùng chung, khai báo inputs có kiểu và mặc định, quy ước tên job/variables, tài liệu hóa phụ thuộc và outputs, kiểm thử với project tiêu thụ và quản lý phiên bản an toàn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt template CI/CD với CI/CD component và chọn cơ chế tái sử dụng phù hợp.
- Xác định consumer, provider, phạm vi trách nhiệm và giao diện của component.
- Khai báo spec:inputs với mô tả, kiểu dữ liệu, giá trị mặc định và tập giá trị hợp lệ.
- Phân biệt inputs với CI/CD variables và secrets.
- Thiết kế tên job, variables, cache key và artifact path tránh xung đột.
- Công bố yêu cầu về stage, Runner, image, network, quyền và phiên bản GitLab.
- Mô tả outputs, artifacts, reports, exit status và failure behavior.
- Kiểm thử component trong project cung cấp và project tiêu thụ.
- Áp dụng semantic versioning, deprecation và quy trình phát hành tương thích.

## Template, component và cấu hình được tái sử dụng

GitLab hỗ trợ nhiều cách đưa cấu hình từ nơi khác vào pipeline. Chúng có điểm chung là tái sử dụng YAML, nhưng khác nhau về cách phân phối và quản lý phiên bản.

| Cách tái sử dụng | Cách tham chiếu | Phạm vi thường dùng |
|---|---|---|
| Template do GitLab cung cấp | include:template | Quy trình chuẩn do GitLab duy trì, ví dụ security scan hoặc Auto DevOps |
| File trong cùng repository | include:local | Chia pipeline lớn thành các file nhỏ trong một project |
| File từ project khác | include:project với file và ref | Chia sẻ cấu hình nội bộ giữa các repository |
| CI/CD component | include:component với component path và version | Đơn vị cấu hình tái sử dụng có inputs và phiên bản được công bố |

Template thường là một file cấu hình được include. Component là đơn vị cấu hình được đóng gói và công bố theo giao diện, phiên bản, tài liệu và kiểm thử. Component có thể được đưa vào CI/CD Catalog để consumer tìm kiếm và sử dụng theo version.

Ví dụ include file từ project khác:

~~~yaml
include:
  - project: platform/ci-templates
    ref: v2.3.0
    file: /templates/node-test.yml
~~~

Ví dụ include component:

~~~yaml
include:
  - component: $CI_SERVER_FQDN/platform/ci-components/node-check@1.4.0
    inputs:
      job-prefix: api
      stage: test
      node-image: node:22
~~~

Consumer chỉ định component, version và các inputs cần thiết. Phần YAML của component chịu trách nhiệm tạo job theo hợp đồng đã công bố. Không nên để consumer phụ thuộc vào chi tiết nội bộ chưa được tài liệu hóa như tên biến tạm, thư mục workspace hoặc cách component tổ chức các job phụ.

## Hợp đồng là gì?

Hợp đồng là mô tả có thể kiểm tra được về cách component được sử dụng và những gì nó cam kết thực hiện. Hợp đồng không chỉ là danh sách input. Nó bao gồm các giả định, điều kiện tiên quyết, hành vi, đầu ra, quyền và giới hạn vận hành.

Một hợp đồng dùng chung nên trả lời các câu hỏi:

1. Component giải quyết nhiệm vụ nào và không giải quyết nhiệm vụ nào?
2. Consumer phải cung cấp những inputs nào?
3. Input có kiểu, định dạng, giá trị mặc định và giới hạn gì?
4. Component tạo job nào và sử dụng stage nào?
5. Cần Runner, image, executor, network hoặc dịch vụ nào?
6. Component đọc biến hoặc secret nào?
7. Component tạo artifacts, reports hoặc side effects nào?
8. Khi điều kiện không hợp lệ hoặc công cụ thất bại, job xử lý ra sao?
9. Phiên bản GitLab và Runner tối thiểu là bao nhiêu?
10. Thay đổi nào được xem là tương thích và cách nâng cấp phiên bản ra sao?

Có thể hình dung hợp đồng như ranh giới giữa consumer và provider:

~~~mermaid
flowchart LR
    A[Consumer project] -->|Inputs, variables, permissions| B[Component contract]
    B --> C[Reusable CI/CD component]
    C -->|Jobs, reports, artifacts, status| A
    D[GitLab version, Runner, network] --> C
    E[Version, tests, documentation] --> B
~~~

Consumer chịu trách nhiệm chọn version, cung cấp cấu hình và cấp quyền phù hợp. Provider chịu trách nhiệm duy trì giao diện đã công bố, kiểm tra component và mô tả các thay đổi. Cả hai cần thống nhất ai sở hữu secrets, artifacts và side effects.

## Xác định ranh giới trách nhiệm

Một component nên làm tốt một nhiệm vụ rõ ràng, chẳng hạn:

- Chạy lint và unit test cho ứng dụng Node.js.
- Build container image và xuất image digest.
- Chạy một nhóm kiểm tra bảo mật.
- Đóng gói release manifest.
- Triển khai một artifact đã được build tới environment.

Tránh gom lint, test, build, deploy, rollback và thông báo vào một component lớn nếu các consumer chỉ cần một phần. Component quá rộng thường có nhiều inputs, nhiều giả định và nhiều quyền. Nó khó kiểm thử và mỗi thay đổi nhỏ có thể ảnh hưởng tới mọi project.

### Consumer và provider

| Bên | Trách nhiệm |
|---|---|
| Provider | Định nghĩa giao diện, triển khai job, tài liệu hóa yêu cầu, kiểm thử, phát hành version và xử lý deprecation |
| Consumer | Chọn version, truyền inputs, cấu hình variables/secrets, bảo đảm stage/Runner và quyết định cách dùng outputs |
| Platform/DevOps owner | Thiết lập Catalog, quyền project, Runner, registry, policy và quy trình phát hành dùng chung |

Provider không nên giả định consumer có một biến bí mật hoặc Runner tag riêng nếu điều đó không được công bố. Consumer không nên override các chi tiết nội bộ không được bảo đảm bởi hợp đồng.

## Khai báo giao diện bằng spec:inputs

CI/CD component có thể công bố inputs trong phần spec ở đầu file. Inputs cho phép consumer truyền giá trị tại thời điểm pipeline được tạo. GitLab kiểm tra các giá trị theo kiểu và quy tắc đã khai báo, sau đó nội suy chúng vào cấu hình.

Ví dụ một component kiểm tra Node.js:

~~~yaml
spec:
  inputs:
    job-prefix:
      type: string
      default: node
      description: Prefix dùng để tạo tên job, giúp tránh trùng tên trong pipeline.
    stage:
      type: string
      default: test
      options:
        - build
        - test
      description: Stage mà job kiểm tra sẽ sử dụng.
    node-image:
      type: string
      default: node:22
      description: Container image chứa Node.js và công cụ package manager.
    package-manager:
      type: string
      default: npm
      options:
        - npm
        - pnpm
      description: Package manager được dùng để cài dependency và chạy lint.
---

"$[[ inputs.job-prefix ]]-lint":
  stage: $[[ inputs.stage ]]
  image: $[[ inputs.node-image ]]
  variables:
    COMPONENT_PACKAGE_MANAGER: $[[ inputs.package-manager ]]
  script:
    - |
      if [ "$COMPONENT_PACKAGE_MANAGER" = "pnpm" ]; then
        corepack pnpm install --frozen-lockfile
        corepack pnpm run lint
      else
        npm ci
        npm run lint
      fi
~~~

Phần spec đứng trước dấu phân cách YAML document ---; phần sau chứa job được tạo từ component. Trong ví dụ, consumer có thể đổi prefix, stage, image và package manager mà không phải sửa nội dung component.

Ví dụ consumer:

~~~yaml
include:
  - component: $CI_SERVER_FQDN/platform/ci-components/node-check@1.4.0
    inputs:
      job-prefix: api
      stage: test
      node-image: node:22
      package-manager: npm
~~~

Component tạo job api-lint trong stage test. Nếu include cùng component lần thứ hai cho frontend, consumer cần một prefix khác để tên job không xung đột.

### Các kiểu input

GitLab hỗ trợ các kiểu input như string, number, boolean và array. Chọn kiểu theo dữ liệu component thực sự cần:

| Kiểu | Ví dụ | Cách dùng |
|---|---|---|
| string | test, node:22, api | Tên stage, image, component hoặc profile |
| number | 3, 15 | Số lần retry hoặc ngưỡng số lượng |
| boolean | true, false | Bật/tắt một hành vi có phạm vi rõ |
| array | [lint, unit, integration] | Danh sách lệnh hoặc lựa chọn cấu hình có cấu trúc |

Không biến mọi input thành string nếu component cần phân biệt boolean, number hoặc array. Kiểu dữ liệu rõ ràng giúp phát hiện cấu hình sai trước khi job chạy.

### Default, options và regex

Một input có thể có giá trị mặc định để consumer không phải khai báo mọi tham số. Input không có default là bắt buộc. Có thể dùng options để giới hạn tập giá trị hoặc regex để xác thực định dạng string khi phù hợp với phiên bản GitLab.

Ví dụ:

~~~yaml
spec:
  inputs:
    deployment-tier:
      type: string
      default: staging
      options:
        - development
        - staging
        - production
    release-label:
      type: string
      regex: '^[a-zA-Z0-9][a-zA-Z0-9._-]{0,49}$'
      description: Nhãn release không chứa khoảng trắng hoặc ký tự shell.
---
~~~

options phù hợp khi tập giá trị nhỏ và cố định. regex phù hợp khi cần xác thực định dạng. Không dùng regex thay thế kiểm tra quyền: một chuỗi production hợp lệ về cú pháp không có nghĩa consumer được phép deploy production.

Khi chọn default, hãy chọn giá trị an toàn và phổ biến. Ví dụ, stage test và môi trường staging thường ít rủi ro hơn production. Không đặt default có thể kích hoạt deploy production, xóa tài nguyên hoặc cấp quyền rộng.

### Inputs được nội suy khi tạo pipeline

Inputs được xử lý khi GitLab tạo pipeline và nội suy vào cấu hình. Chúng không phải biến runtime có thể thay đổi trong lúc job đang chạy. Một input truyền vào image, stage, job name hoặc script sẽ trở thành một phần của cấu hình đã tạo.

Điều này có một số hệ quả:

- Giá trị input phải có sẵn khi pipeline được tạo.
- Không thể chờ một job chạy rồi mới thay đổi input của pipeline hiện tại.
- Dữ liệu input có thể xuất hiện trong merged configuration, job name hoặc log.
- Input phù hợp cho tham số cấu hình; không phù hợp cho password, token hoặc private key.
- Nếu cần dữ liệu được phát hiện ở runtime, dùng artifacts, dotenv report hoặc child pipeline được tạo từ dữ liệu đó theo thiết kế phù hợp.

## Inputs và CI/CD variables khác nhau

Inputs và CI/CD variables đều truyền giá trị vào job nhưng có vòng đời và mục đích khác nhau.

| Tiêu chí | CI/CD inputs | CI/CD variables |
|---|---|---|
| Thời điểm | Nội suy khi tạo pipeline | Có thể được dùng ở runtime của job; một số predefined variables cũng có sẵn khi tạo pipeline |
| Kiểm tra kiểu | Có thể khai báo type, options, regex, default | Chủ yếu là giá trị chuỗi trong môi trường job |
| Mục đích | Cấu hình giao diện component | Cấu hình job, môi trường và thông tin xác thực |
| Giá trị bí mật | Không phù hợp | Có thể lưu trong protected/masked variables hoặc secret manager |
| Phạm vi | Thường gắn với một include/component hoặc pipeline input | Project, group, instance, job hoặc environment scope tùy loại |
| Tái sử dụng | Consumer truyền rõ qua include inputs | Job nhận theo cơ chế biến của GitLab |

Ví dụ:

- INPUT stage chọn stage test hoặc build.
- INPUT node-image chọn image dùng để chạy job.
- VARIABLE REGISTRY_USER và REGISTRY_PASSWORD chứa thông tin đăng nhập registry.
- VARIABLE DEPLOY_HOST có environment scope staging hoặc production.

Không truyền secret qua inputs vì input có thể được nội suy vào cấu hình và xuất hiện trong merged YAML hoặc thông tin pipeline. Dùng CI/CD variables được bảo vệ, external secrets hoặc OIDC tùy nền tảng đích.

## Thiết kế tên job để tránh xung đột

Component được include cùng với nhiều cấu hình trong một pipeline. Nếu mọi lần include đều tạo job tên lint, build hoặc deploy, các job có thể trùng tên và GitLab sẽ merge hoặc ghi đè cấu hình theo quy tắc include. Hành vi này dễ gây lỗi khó nhận ra.

Cho phép consumer truyền prefix hoặc tên job:

~~~yaml
spec:
  inputs:
    job-prefix:
      type: string
      default: component
---

"$[[ inputs.job-prefix ]]-test":
  stage: test
  script:
    - ./ci/test.sh
~~~

Consumer có thể include hai lần:

~~~yaml
include:
  - component: $CI_SERVER_FQDN/platform/ci-components/test@1.2.0
    inputs:
      job-prefix: api
  - component: $CI_SERVER_FQDN/platform/ci-components/test@1.2.0
    inputs:
      job-prefix: web
~~~

Pipeline tạo api-test và web-test. Prefix phải được mô tả rõ trong hợp đồng; component nên kiểm tra định dạng nếu tên job được tạo từ input.

Không dùng tên job quá chung như test hoặc deploy nếu component có thể được include nhiều lần. Cũng không tạo quá nhiều job ẩn hoặc tên nội bộ mà consumer phải tham chiếu trực tiếp nếu chúng không phải API công khai.

## Namespace cho variables và cấu hình toàn cục

Component nên đặt tên variables có prefix riêng, ví dụ NODE_CHECK_CACHE_DIR hoặc RELEASE_COMPONENT_VERSION. Tránh các tên chung như VERSION, TOKEN, ENV hoặc IMAGE có thể trùng với biến của consumer hoặc component khác.

Không đặt global variables, default, workflow hoặc stages ở cấp cao nhất nếu component không thực sự cần. Các cấu hình toàn cục có thể ảnh hưởng tới toàn bộ pipeline của consumer và gây side effect ngoài phạm vi component.

Nếu component cần một variable, ưu tiên:

1. Input cho giá trị cấu hình công khai.
2. Job-level variable có namespace cho biến nội bộ.
3. CI/CD variable hoặc secret manager cho credentials.
4. Predefined variable của GitLab khi đó là thông tin pipeline chuẩn.

Không override predefined variables hoặc biến consumer đang dùng nếu không có lý do được tài liệu hóa. Nếu component cần một tên biến bắt buộc, mô tả rõ cách consumer khai báo và phạm vi variable.

## Hợp đồng về stage và thứ tự chạy

Một component có thể yêu cầu một stage cụ thể như build, test hoặc deploy. Nếu stage đó không tồn tại trong pipeline consumer, pipeline có thể không hợp lệ.

Các cách thiết kế:

- Dùng stage mặc định có sẵn trong pipeline chuẩn của GitLab như build, test hoặc deploy.
- Cho phép consumer truyền stage qua input khi component cần linh hoạt.
- Tài liệu hóa stage bắt buộc nếu component không thể hoạt động ở stage khác.
- Không tự ý khai báo hoặc ghi đè danh sách stages toàn cục nếu không cần.
- Nếu component cần nhiều job, mô tả thứ tự và dependency giữa chúng.

Ví dụ component có hai bước build và verify:

~~~yaml
spec:
  inputs:
    job-prefix:
      type: string
      default: component
    build-stage:
      default: build
    verify-stage:
      default: test
---

"$[[ inputs.job-prefix ]]-build":
  stage: $[[ inputs.build-stage ]]
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/

"$[[ inputs.job-prefix ]]-verify":
  stage: $[[ inputs.verify-stage ]]
  needs:
    - job: "$[[ inputs.job-prefix ]]-build"
      artifacts: true
  script:
    - ./ci/verify.sh dist/
~~~

Hợp đồng phải nêu rằng pipeline consumer cần có hai stage build và test, hoặc phải truyền stage phù hợp. Consumer cũng cần chọn job-prefix duy nhất. Artifact dist/ là đầu ra của job build và job verify phụ thuộc vào nó.

## Hợp đồng về Runner, image và môi trường thực thi

Một component có thể hoạt động trên một số executor hoặc image nhất định. Ví dụ, component build container có thể cần Docker-in-Docker, BuildKit hoặc quyền truy cập Container Registry; component chạy test browser có thể cần image có browser và shared memory phù hợp.

Tài liệu component cần công bố:

- Runner executor được hỗ trợ, ví dụ Docker, Kubernetes hoặc Shell.
- Runner tags bắt buộc nếu có; tránh ép tag riêng khi consumer cần tự chọn Runner.
- Image và phiên bản công cụ được dùng.
- Kiến trúc CPU và hệ điều hành được hỗ trợ.
- Network endpoint cần truy cập như package registry, container registry hoặc dịch vụ test.
- Service containers hoặc daemon cần thiết.
- CPU, memory, disk và timeout tối thiểu được khuyến nghị.
- Có yêu cầu privileged mode, mount, socket hoặc quyền đặc biệt hay không.

Không yêu cầu privileged Runner hoặc Docker socket chỉ vì tiện lợi. Nếu component cần quyền cao, nêu rõ lý do, rủi ro và cách triển khai thay thế ít quyền hơn.

### Pin image và công cụ

Tránh dùng image tag mutable như latest trong component phát hành. Chọn phiên bản toolchain rõ ràng và cân nhắc pin image bằng digest khi cần tái lập:

~~~yaml
component_scan:
  image: registry.example.com/ci/scanner:4.2.1
  script:
    - scanner --version
    - scanner run
~~~

Nếu component phụ thuộc một image nội bộ, ghi rõ registry, quyền pull và chính sách cập nhật image. Khi nâng image hoặc analyzer, chạy integration test và công bố thay đổi trong release notes.

## Hợp đồng về artifacts và reports

Artifacts là đầu ra có thể được job sau hoặc người review sử dụng. Component cần mô tả:

- Job nào tạo artifact.
- Đường dẫn và tên file.
- Định dạng và schema của file.
- Thời hạn lưu mặc định.
- Job nào tải artifact bằng needs hoặc dependencies.
- Artifact có chứa dữ liệu nhạy cảm không.
- Consumer có được phép override expire_in hoặc paths không.

Ví dụ:

~~~yaml
component_build:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    name: "component-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
      - release-manifest.yml
    expire_in: 1 week
~~~

Hợp đồng cần nói rõ dist/ và release-manifest.yml là output công khai của component. Nếu consumer cần giữ release lâu dài, provider nên khuyến nghị đẩy sản phẩm vào Package Registry hoặc Container Registry thay vì chỉ dựa vào job artifacts có thời hạn.

Với report có cấu trúc, khai báo đúng artifacts:reports như junit, coverage_report hoặc security report tương ứng. Không chỉ lưu JSON tùy ý trong paths rồi mô tả nó như thể GitLab tự hiểu loại báo cáo đó.

Tránh artifacts paths quá rộng như toàn bộ workspace. Không đưa .env, private key, token, thư mục .ssh hoặc file chứa thông tin cá nhân vào artifacts.

## Hợp đồng về cache

Nếu component dùng cache, tài liệu hóa:

- Cache paths được tạo hoặc khôi phục.
- Cache key và các thành phần tạo key.
- Runtime, OS hoặc architecture mà cache tương thích.
- Policy pull, push hoặc pull-push.
- Fallback keys nếu có.
- Dữ liệu có thể tái tạo khi cache miss hay không.
- Rủi ro cache poisoning và cách tách cache giữa pipeline tin cậy/không tin cậy.

Component nên có prefix riêng cho cache key để tránh ghi đè cache của component khác:

~~~yaml
component_test:
  cache:
    key:
      prefix: "node-check-node22"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

Cache là best-effort. Consumer phải có thể chạy lại khi cache rỗng hoặc bị xóa. Không dùng cache làm nguồn duy nhất cho binary, release manifest hoặc dữ liệu bắt buộc để deploy.

## Hợp đồng về secrets và quyền truy cập

Component cần quyền nào thì phải công bố quyền đó và giới hạn ở mức tối thiểu. Ví dụ:

- Job test chỉ cần quyền đọc package registry.
- Job build image cần quyền push vào registry của project.
- Job deploy cần quyền cập nhật một environment cụ thể.
- Job lấy dependency private cần token đọc có scope hẹp.
- Job dùng OIDC cần audience và claims được cấu hình trong trust policy.

Không hardcode secret trong component, không truyền secret bằng inputs và không in toàn bộ environment variables. Consumer chịu trách nhiệm tạo CI/CD variables hoặc kết nối secret manager theo hướng dẫn.

Nếu component sử dụng id_tokens, cần tài liệu hóa audience, issuer, subject claims dự kiến và dịch vụ đích phải tin cậy token đó. Không cấp một audience quá rộng hoặc yêu cầu quyền production cho component chỉ chạy test.

Với deployment component:

- Gắn job vào environment cụ thể.
- Tài liệu hóa protected environment và approval cần thiết.
- Không tự động triển khai production theo default.
- Dùng resource_group nếu nhiều job có thể thay đổi cùng một môi trường.
- Không nhận image reference tùy ý nếu chưa xác minh nguồn gốc và digest.
- Không yêu cầu token quản trị rộng nếu token có scope triển khai giới hạn là đủ.

## Hợp đồng về rules và failure behavior

Component cần mô tả khi nào job được tạo và cách nó phản ứng với lỗi:

- Job chạy trên branch, tag, merge request hay schedule?
- Có chạy trong fork pipeline không?
- Có skip nếu không có file thay đổi không?
- Có cho phép manual job không?
- Finding hoặc lỗi công cụ có làm job thất bại không?
- Job có allow_failure hay không?
- Có retry khi lỗi hạ tầng tạm thời không?
- Job có interruptible khi pipeline mới xuất hiện không?

Không đặt rules quá hẹp mà không thông báo cho consumer. Một component test có thể được kỳ vọng chạy trong MR pipeline, nhưng nếu rules chỉ cho default branch thì consumer sẽ không thấy kết quả trước khi merge.

Không đặt allow_failure: true mặc định cho security scan hoặc kiểm thử bắt buộc nếu điều đó làm consumer hiểu nhầm pipeline đã đạt quality gate. Nếu component cố ý không chặn pipeline, phải mô tả rõ và để consumer quyết định policy.

### Tránh thay đổi workflow của consumer

Không thêm workflow:rules toàn cục chỉ để component hoạt động nếu điều đó có thể ngăn pipeline của consumer được tạo. Nếu component chỉ hỗ trợ một loại pipeline, tài liệu hóa điều kiện hoặc cung cấp input có giới hạn để consumer chọn behavior.

Khi component cần một job manual, hãy nêu rõ nó là blocking hay non-blocking. Trạng thái manual và allow_failure có thể ảnh hưởng việc pipeline được xem là thành công hoặc chờ thao tác.

## Ví dụ hợp đồng hoàn chỉnh cho Node test component

Một component kiểm tra Node.js có thể công bố hợp đồng như sau:

~~~yaml
spec:
  inputs:
    job-prefix:
      type: string
      default: node
      description: Prefix duy nhất cho job do component tạo.
    stage:
      type: string
      default: test
      options:
        - build
        - test
    node-image:
      type: string
      default: node:22
    package-manager:
      type: string
      default: npm
      options:
        - npm
        - pnpm
---

"$[[ inputs.job-prefix ]]-lint":
  stage: $[[ inputs.stage ]]
  image: $[[ inputs.node-image ]]
  variables:
    NODE_CHECK_PACKAGE_MANAGER: $[[ inputs.package-manager ]]
  script:
    - |
      if [ "$NODE_CHECK_PACKAGE_MANAGER" = "pnpm" ]; then
        corepack pnpm install --frozen-lockfile
        corepack pnpm run lint
      else
        npm ci --cache .npm --prefer-offline
        npm run lint
      fi
~~~

Ví dụ consumer:

~~~yaml
stages:
  - validate
  - test
  - build
  - deploy

include:
  - component: $CI_SERVER_FQDN/platform/ci-components/node-check@1.4.0
    inputs:
      job-prefix: api
      stage: test
      node-image: node:22
      package-manager: npm
  - component: $CI_SERVER_FQDN/platform/ci-components/node-check@1.4.0
    inputs:
      job-prefix: web
      stage: test
      node-image: node:20
      package-manager: pnpm
~~~

Component tạo hai job api-lint và web-lint. Consumer cần bảo đảm lockfile tương ứng tồn tại tại working directory mà component sử dụng. Ví dụ minh họa giao diện và cách include; nếu monorepo có lockfile riêng trong từng thư mục, provider cần mở rộng hợp đồng bằng input working-directory hoặc tạo component chuyên biệt cho workspace đó.

### Tài liệu hợp đồng cho component

| Mục | Hợp đồng mẫu |
|---|---|
| Tên | node-check |
| Mục đích | Cài dependency theo lockfile và chạy lint |
| Inputs | job-prefix, stage, node-image, package-manager |
| Defaults | node, test, node:22, npm |
| Stage | Consumer phải có stage được chọn; mặc định test |
| Runner | Runner hỗ trợ Docker executor hoặc executor tương thích image |
| Network | Cần truy cập npm registry hoặc package registry được cấu hình |
| Variables | Tạo NODE_CHECK_PACKAGE_MANAGER ở phạm vi job |
| Secrets | Không cần secret mặc định; private registry credentials do consumer cung cấp |
| Cache | Không tạo cache mặc định; consumer có thể bổ sung cache theo package manager và lockfile |
| Artifacts | Không tạo artifact mặc định |
| Exit status | Lint lỗi làm job thất bại |
| Side effects | Không deploy, không thay đổi môi trường ngoài |
| Compatibility | Công bố GitLab/Runner version đã kiểm thử |
| Versioning | Semantic version; consumer pin version cụ thể |

Một bảng như vậy giúp consumer quyết định có thể dùng component trong project của mình hay không trước khi include.

## Template dùng chung trong project

Không phải mọi cấu hình tái sử dụng đều cần CI/CD Catalog. Một template nội bộ có thể phù hợp khi tổ chức chỉ cần chia sẻ YAML giữa các repository trong cùng group.

Ví dụ file template được include từ project khác:

~~~yaml
include:
  - project: platform/ci-templates
    ref: v2.3.0
    file: /templates/container-build.yml
~~~

Template có thể sử dụng spec:inputs để consumer truyền tham số nếu phiên bản GitLab hỗ trợ cú pháp inputs cho cấu hình được include. Cần công bố file path, ref, inputs, các biến bắt buộc và cách nâng cấp.

Với include:project, ref nên là tag hoặc commit đã kiểm thử thay vì branch đang thay đổi. Nếu ref là main, một thay đổi trong repository template có thể làm pipeline consumer thay đổi mà không có commit nào trong repository consumer.

Template phù hợp khi:

- Cấu hình chỉ phục vụ một tổ chức hoặc group.
- Consumer cần chia sẻ các đoạn YAML có mức trừu tượng vừa phải.
- Chưa cần công bố component trong Catalog.
- Provider có quy trình release và tài liệu nội bộ.

CI/CD component phù hợp khi:

- Muốn công bố đơn vị tái sử dụng có giao diện rõ.
- Nhiều nhóm cần tìm và sử dụng qua Catalog.
- Cần quản lý version, inputs và compatibility độc lập.
- Muốn kiểm thử consumer integration như một sản phẩm.

## Kiểm thử component trước khi phát hành

Component dùng chung cần được kiểm tra cả cấu hình lẫn hành vi. CI Lint xác nhận cú pháp và cấu hình hợp lệ, nhưng không chứng minh script chạy đúng hoặc component tương thích với mọi consumer.

Một chiến lược kiểm thử có thể gồm:

1. **Syntax validation:** kiểm tra YAML, spec:inputs, interpolation và merged configuration.
2. **Input validation:** thử default, input bắt buộc, giá trị hợp lệ và giá trị không hợp lệ.
3. **Job contract test:** xác nhận job names, stage, image, variables, rules và needs được tạo đúng.
4. **Runtime test:** chạy job trên Runner/executor được hỗ trợ.
5. **Artifact test:** xác nhận paths, reports, names và expire behavior.
6. **Security test:** xác nhận không in secrets, không yêu cầu quyền thừa và không lưu credential trong artifacts/cache.
7. **Consumer integration test:** include component trong một project mẫu có stage, Runner và variables gần với project thật.
8. **Compatibility test:** chạy với phiên bản GitLab và Runner được công bố hỗ trợ.
9. **Upgrade test:** xác nhận consumer dùng version mới có thể nâng cấp theo hướng dẫn.

### Kiểm tra inputs

Với component có bốn inputs, ít nhất cần thử:

- Không truyền input nào và xác nhận defaults.
- Truyền toàn bộ input hợp lệ.
- Truyền giá trị không nằm trong options.
- Truyền sai kiểu number/boolean/array.
- Truyền chuỗi rỗng nếu không được phép.
- Dùng prefix khác nhau khi include component nhiều lần.

Input validation cần xảy ra ở giai đoạn tạo pipeline nếu có thể. Đừng chờ script chạy mới phát hiện consumer truyền sai stage hoặc package manager.

### Kiểm tra trong project tiêu thụ

Tạo project fixture hoặc một pipeline integration test dùng component như consumer thật:

~~~yaml
stages:
  - test

include:
  - component: $CI_SERVER_FQDN/platform/ci-components/node-check@1.4.0
    inputs:
      job-prefix: fixture
      stage: test
      node-image: node:22
      package-manager: npm
~~~

Project fixture cần có lockfile và script lint phù hợp. Kiểm tra job fixture-lint được tạo, nhận đúng image, chạy đúng package manager và trả trạng thái đúng. Nếu component yêu cầu secret hoặc registry riêng, fixture cần dùng credential thử nghiệm có scope giới hạn.

Không chỉ test component trong repository của provider vì môi trường đó có thể có variables, stages hoặc Runner tags mà consumer khác không có.

## CI Lint và merged configuration

GitLab CI Lint giúp kiểm tra cấu hình pipeline và hiển thị các lỗi cú pháp hoặc cấu trúc. Khi dùng include hoặc component, hãy kiểm tra merged configuration để biết YAML cuối cùng sau khi GitLab kết hợp các file.

Các điểm cần rà soát:

- Component được include đúng version và đường dẫn.
- Inputs đã nội suy thành giá trị dự kiến.
- Không có job name trùng ngoài ý muốn.
- Stage được tham chiếu có tồn tại.
- Variables không ghi đè biến của consumer.
- Rules không loại job trong pipeline source cần hỗ trợ.
- Needs trỏ đúng job và artifacts.
- Workflow, default và stages toàn cục không bị thay đổi ngoài dự kiến.
- Image, tags và services phù hợp với Runner thực tế.

CI Lint có thể xác nhận cấu hình hợp lệ nhưng không chạy script. Cần runtime integration test để xác nhận package registry, network, Runner và các lệnh trong job hoạt động.

## Semantic versioning cho template và component

Consumer cần biết một bản cập nhật có thể làm pipeline thay đổi như thế nào. Semantic versioning giúp truyền đạt mức độ tương thích:

| Loại version | Thay đổi | Ví dụ |
|---|---|---|
| Patch | Sửa lỗi không làm thay đổi hợp đồng công khai | Sửa quoting trong script hoặc cập nhật tài liệu |
| Minor | Thêm chức năng tương thích ngược | Thêm input mới có default an toàn |
| Major | Thay đổi không tương thích | Xóa/đổi input, đổi job name công khai hoặc thay đổi output bắt buộc |

Một số thay đổi thường là breaking change:

- Xóa hoặc đổi tên input hiện có.
- Đổi kiểu input hoặc thu hẹp options khiến giá trị cũ không còn hợp lệ.
- Đổi job name mà consumer dùng trong needs.
- Đổi stage mặc định làm pipeline consumer không còn hợp lệ.
- Đổi artifact path hoặc report type mà job sau phụ thuộc.
- Thay đổi rules khiến job không chạy ở pipeline source trước đây được hỗ trợ.
- Thay đổi quyền cần thiết, Runner executor hoặc network prerequisite.
- Đổi failure behavior từ non-blocking sang blocking hoặc ngược lại.

Thêm input mới có default tương thích thường có thể là minor release. Sửa lỗi bảo mật có thể cần phát hành patch khẩn cấp; nếu thay đổi hành vi công khai, phải mô tả rõ tác động và cân nhắc major release.

### Pin version trong consumer

Consumer production nên pin một version cụ thể:

~~~yaml
include:
  - component: $CI_SERVER_FQDN/platform/ci-components/node-check@1.4.0
    inputs:
      job-prefix: api
~~~

Không dựa vào branch main hoặc một tham chiếu floating nếu muốn pipeline tái lập. Khi nâng version, tạo merge request thay đổi version và xem merged configuration cùng kết quả integration test.

### Quy trình deprecation

Khi cần loại bỏ input hoặc component:

1. Đánh dấu input/feature cũ là deprecated trong tài liệu và release notes.
2. Cung cấp cách thay thế và ví dụ chuyển đổi.
3. Duy trì tương thích trong khoảng thời gian đã công bố nếu có thể.
4. Theo dõi consumer còn dùng version cũ.
5. Phát hành major version khi loại bỏ.
6. Lưu tag cũ theo chính sách hỗ trợ và bảo mật.

Không âm thầm đổi một component version đã công bố. Consumer đang pin version cần nhận được cùng nội dung đã kiểm thử và phát hành.

## Tổ chức repository và CI/CD Catalog

Một project cung cấp component nên có cấu trúc dễ tìm:

- File component chứa spec:inputs và job configuration.
- README hoặc tài liệu mô tả mục đích, inputs, outputs và prerequisites.
- Ví dụ consumer có thể chạy được.
- Tests cho inputs và behavior.
- Release notes và changelog.
- Tags phiên bản được bảo vệ.

Khi công bố component vào CI/CD Catalog, kiểm tra metadata project, quyền truy cập và trạng thái catalog theo yêu cầu của GitLab instance. Component Catalog giúp consumer tìm và chọn component; catalog không thay thế kiểm thử, version pinning hoặc hợp đồng.

Nếu tổ chức chưa dùng Catalog, có thể duy trì template project nội bộ với tag release và tài liệu tương tự. Điều quan trọng là consumer có một ref ổn định và provider có quy trình phát hành có thể kiểm tra.

## Lỗi thường gặp và cách khắc phục

### Include component nhưng không tạo job

Kiểm tra component path, version, quyền đọc project và inputs. Xem merged configuration để xác nhận job được nội suy và rules có đưa job vào pipeline hay không.

### Job name bị trùng khi include nhiều lần

Thêm input prefix hoặc tên job riêng. Không để component tạo một tên chung mà mọi consumer đều phải dùng.

### Stage không tồn tại

Kiểm tra stage mặc định và stages của consumer. Cho phép stage input hoặc tài liệu hóa stage bắt buộc; không tự ý ghi đè stages toàn cục.

### Input hợp lệ về cú pháp nhưng không phù hợp

Dùng type, options hoặc regex để kiểm tra định dạng. Bổ sung runtime validation cho những điều kiện phụ thuộc môi trường, nhưng không dùng runtime check thay cho input validation có thể làm ở pipeline creation.

### Input bị dùng nhầm như secret

Chuyển credentials sang protected/masked CI/CD variables, external secrets hoặc OIDC. Không nội suy secret vào job name, image, script literal hoặc merged configuration.

### Component ghi đè biến của consumer

Dùng prefix cho variables nội bộ và giữ chúng ở job scope. Tránh khai báo global variables không cần thiết.

### Consumer không có Runner phù hợp

Tài liệu hóa executor, tags, image và quyền cần thiết. Đừng ép tag riêng nếu component có thể chạy trên Runner do consumer chọn.

### Component xanh nhưng output không dùng được

Kiểm tra artifact paths, schema, report type, retention và job dependency. Đưa output vào hợp đồng và kiểm tra trong consumer fixture.

### Nâng component làm pipeline consumer hỏng

Pin version, dùng semantic versioning và kiểm thử consumer fixture trước khi phát hành. Breaking change cần major version và hướng dẫn migration.

### Component thay đổi workflow toàn cục

Loại bỏ workflow/default/stages toàn cục nếu không cần. Component nên tạo job trong phạm vi của nó và để consumer sở hữu chính sách pipeline tổng thể.

## Quy trình xây dựng và phát hành hợp đồng

Khi tạo template hoặc component mới, thực hiện theo thứ tự:

1. Xác định consumer và vấn đề cụ thể cần tái sử dụng.
2. Chọn include:local, include:project, include:template hoặc CI/CD component.
3. Viết hợp đồng: mục đích, inputs, defaults, outputs, stage, Runner, network, quyền và giới hạn.
4. Khai báo spec:inputs với type, description, default, options hoặc regex phù hợp.
5. Đặt tên job, variables, cache và artifact paths có namespace.
6. Không đưa secrets vào inputs; xác định cách consumer cung cấp credentials an toàn.
7. Xác định rules, needs, allow_failure, retry, timeout và side effects.
8. Viết ví dụ consumer tối thiểu và consumer có nhiều lần include.
9. Chạy CI Lint, kiểm tra merged configuration và input validation.
10. Chạy integration test trên Runner và project fixture.
11. Đánh giá compatibility, performance, security và output retention.
12. Phát hành tag theo semantic versioning, viết release notes và cập nhật Catalog nếu dùng.
13. Yêu cầu consumer pin version và nâng cấp qua merge request có review.
14. Theo dõi lỗi sử dụng, deprecation và phản hồi từ project tiêu thụ.

## Ghi nhớ

- Template hoặc component dùng chung cần hợp đồng về inputs, behavior, prerequisites, outputs, quyền và versioning.
- CI/CD component có thể công bố spec:inputs với type, default, description, options và regex.
- Inputs được nội suy khi tạo pipeline; chúng là cấu hình, không phải kho secrets.
- CI/CD variables phù hợp với cấu hình runtime và credentials được bảo vệ.
- Dùng job prefix và variable namespace để tránh xung đột khi include nhiều component.
- Công bố stage, Runner, image, network, permissions, artifacts, reports và failure behavior.
- Tránh thay đổi workflow, stages, defaults hoặc variables toàn cục ngoài phạm vi component.
- Kiểm tra bằng CI Lint, merged configuration, input tests và consumer integration tests.
- Dùng semantic versioning, pin version cụ thể và không âm thầm thay đổi một release đã công bố.
- Deprecation cần thông báo, cách chuyển đổi, thời gian hỗ trợ và major release khi loại bỏ hợp đồng cũ.

## Câu hỏi tự kiểm tra

1. Template được include từ project khác khác CI/CD component ở cách công bố và quản lý giao diện như thế nào?
2. Vì sao component nên khai báo spec:inputs thay vì yêu cầu consumer sửa trực tiếp YAML nội bộ?
3. Inputs khác CI/CD variables ở thời điểm xử lý và khả năng chứa secrets như thế nào?
4. Vì sao job prefix và variable namespace quan trọng khi include component nhiều lần?
5. Hợp đồng cần mô tả những gì về Runner, artifacts, cache và failure behavior?
6. Những thay đổi nào nên được xem là breaking change và phát hành dưới major version?
7. Vì sao CI Lint chưa đủ để chứng minh component dùng được trong project tiêu thụ?

## Tài liệu tham khảo

- [GitLab: CI/CD components](https://docs.gitlab.com/ci/components/)
- [GitLab: CI/CD inputs](https://docs.gitlab.com/ci/inputs/)
- [GitLab: Include component](https://docs.gitlab.com/ci/yaml/#includecomponent)
- [GitLab: CI/CD Catalog](https://docs.gitlab.com/ci/components/#cicd-catalog)
- [GitLab: CI Lint](https://docs.gitlab.com/ci/yaml/lint/)

