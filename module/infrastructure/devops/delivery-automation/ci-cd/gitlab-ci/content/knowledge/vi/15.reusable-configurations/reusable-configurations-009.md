# Thiết kế thư viện pipeline có hợp đồng đầu vào rõ ràng

Khi nhiều repository cùng dùng một quy trình kiểm thử, build hoặc triển khai, việc sao chép `.gitlab-ci.yml` sang từng dự án tạo ra nhiều bản cấu hình gần giống nhau. Khi quy trình thay đổi, nhóm phải sửa nhiều nơi; theo thời gian, các bản sao dễ lệch nhau về bảo mật, phiên bản công cụ và cách xử lý lỗi. Tái sử dụng cấu hình giúp tập trung logic chung, nhưng một thư viện chỉ thực sự dễ dùng khi người tích hợp biết rõ cần truyền những giá trị nào và mỗi giá trị có ý nghĩa gì.

Hợp đồng đầu vào (input contract) mô tả giao diện mà cấu hình tái sử dụng công khai cho dự án gọi nó. Hợp đồng cần nêu tên, kiểu dữ liệu, ý nghĩa, giá trị mặc định và các giới hạn hợp lệ của từng đầu vào. GitLab CI/CD hỗ trợ khai báo inputs trong cấu hình và CI/CD components, để người dùng truyền tham số rõ ràng thay vì sửa nội dung bên trong template.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Trong chương Tái sử dụng cấu hình, người học sẽ thiết kế thư viện pipeline có giao diện ổn định, dùng `spec:inputs`, tích hợp component vào dự án tiêu thụ và quản lý thay đổi tương thích.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao thư viện pipeline cần một hợp đồng đầu vào rõ ràng.
- Phân biệt template được include với CI/CD component có giao diện inputs.
- Khai báo inputs bằng `spec:inputs` và chèn giá trị bằng biểu thức `$[[ inputs.name ]]`.
- Chọn kiểu, giá trị mặc định và ràng buộc phù hợp cho từng input.
- Tích hợp component hoặc template vào `.gitlab-ci.yml` của dự án tiêu thụ.
- Phân biệt inputs với CI/CD variables và chọn cơ chế phù hợp cho dữ liệu nhạy cảm.
- Thiết kế tên job, stage, cache và artifact để tránh xung đột.
- Phiên bản hóa, kiểm thử và thay đổi thư viện mà không làm hỏng pipeline đang sử dụng.

## Vì sao cần hợp đồng đầu vào?

Giả sử nhóm nền tảng duy trì một job kiểm thử Node.js dùng chung. Các dự án cần chọn stage, phiên bản Node.js và thư mục làm việc. Nếu template yêu cầu người dùng mở file rồi sửa trực tiếp các dòng bên trong, mỗi dự án sẽ tạo một biến thể riêng. Khi nhóm nền tảng sửa cách cài dependency hoặc cập nhật công cụ, việc áp dụng thay đổi trở nên khó kiểm soát.

Một hợp đồng đầu vào chuyển các lựa chọn cần thiết thành giao diện công khai:

| Đầu vào | Ý nghĩa | Ví dụ |
|---|---|---|
| `stage` | Stage mà job sẽ tham gia | `test` |
| `node-version` | Phiên bản Node.js dùng trong image | `22` |
| `working-directory` | Thư mục chứa ứng dụng | `frontend` |
| `job-name` | Tên job trong pipeline của dự án gọi | `frontend-test` |
| `run-lint` | Có thêm bước lint hay không | `true` |

Người dùng truyền giá trị qua `inputs`; thư viện giữ phần triển khai bên trong. Khi hợp đồng được thiết kế tốt, người tích hợp không cần hiểu mọi chi tiết của job để sử dụng đúng.

Một hợp đồng rõ ràng giúp:

- **Giảm cấu hình lặp:** logic build và kiểm thử được duy trì tại một nơi.
- **Tăng tính nhất quán:** các repository dùng cùng quy tắc mặc định và cách xử lý lỗi.
- **Giới hạn lựa chọn:** chỉ cho phép những giá trị đã được hỗ trợ.
- **Dễ nâng cấp:** thay đổi triển khai nội bộ mà không buộc mọi dự án sửa cấu hình.
- **Dễ kiểm thử:** nhóm có thể kiểm tra từng đầu vào và tổ hợp đầu vào trước khi phát hành component.

## Các cách tái sử dụng cấu hình trong GitLab

GitLab có nhiều cơ chế để chia sẻ cấu hình pipeline. Chọn cơ chế theo phạm vi chia sẻ và mức độ cần một giao diện có phiên bản.

| Cơ chế | Cách sử dụng | Khi phù hợp |
|---|---|---|
| `include:local` | Include file YAML khác trong cùng repository | Chia sẻ cấu hình nội bộ trong một project |
| `include:project` | Include file từ repository GitLab khác | Dùng template được quản lý trong repository trung tâm |
| `include:remote` | Include file từ URL bên ngoài | Dùng cấu hình được lưu tại một địa chỉ truy cập được |
| `include:template` | Include template do GitLab cung cấp | Bắt đầu từ mẫu chuẩn có sẵn |
| CI/CD components | Include component theo project, tên và version | Phân phối thư viện pipeline có giao diện và phiên bản rõ ràng |

Các file được include được hợp nhất vào cấu hình pipeline của dự án gọi. Vì vậy, tên job, biến, stage, cache key và các phần cấu hình có thể tương tác với những nội dung khác trong cùng pipeline. Một thư viện cần thiết kế để được ghép vào cấu hình hiện có mà không vô tình ghi đè job của người dùng.

CI/CD component là đơn vị cấu hình có thể tái sử dụng và phân phối qua component catalog hoặc project GitLab. Component thường khai báo `spec:inputs` để mô tả giao diện, sau đó dùng các input đó trong phần job. Khi dự án gọi component theo version, nhóm nền tảng có thể phát hành bản mới mà không buộc mọi consumer cập nhật ngay.

## Khai báo hợp đồng bằng spec:inputs

`spec:inputs` định nghĩa các tham số mà một file cấu hình hoặc component chấp nhận. Phần khai báo nằm ở đầu file; dấu phân cách `---` kết thúc phần specification và bắt đầu cấu hình pipeline.

Ví dụ component kiểm thử Node.js:

~~~yaml
spec:
  inputs:
    job-name:
      description: "Tên job kiểm thử trong pipeline của dự án gọi"
      type: string
      default: node-test
    stage:
      description: "Stage chạy kiểm thử"
      type: string
      default: test
    node-version:
      description: "Phiên bản Node.js được hỗ trợ"
      type: string
      options:
        - "20"
        - "22"
      default: "22"
    working-directory:
      description: "Thư mục ứng dụng tính từ gốc repository"
      type: string
      default: "."
    allow-failure:
      description: "Cho phép pipeline tiếp tục nếu job thất bại"
      type: boolean
      default: false
---

"$[[ inputs.job-name ]]":
  stage: $[[ inputs.stage ]]
  image: "node:$[[ inputs.node-version ]]"
  allow_failure: $[[ inputs.allow-failure ]]
  script:
    - cd "$[[ inputs.working-directory ]]"
    - npm ci
    - npm test
~~~

Phần trước `---` mô tả hợp đồng. Phần sau là cấu hình job sử dụng giá trị đầu vào. Khi pipeline được tạo, GitLab thay các biểu thức `$[[ inputs.* ]]` bằng giá trị tương ứng rồi xử lý cấu hình đã được hợp nhất.

Trong ví dụ:

- `job-name` có mặc định `node-test`, nhưng consumer có thể đổi tên để tránh trùng với job khác.
- `stage` mặc định là `test`; consumer có thể truyền stage khác nếu stage đó đã được khai báo trong pipeline.
- `node-version` chỉ chấp nhận `20` hoặc `22`, nên người dùng không thể tùy ý chọn một giá trị ngoài danh sách hỗ trợ.
- `working-directory` xác định vị trí ứng dụng.
- `allow-failure` là boolean, không cần biểu diễn bằng chuỗi `"true"` hoặc `"false"`.

Input không có `default` là bắt buộc và consumer phải truyền giá trị khi include. Với input có default, người dùng có thể bỏ qua nếu chấp nhận hành vi mặc định.

## Chọn kiểu và ràng buộc cho từng input

Một hợp đồng tốt hạn chế sự mơ hồ. Hãy chọn kiểu dữ liệu và ràng buộc theo ý nghĩa thực tế, không chỉ theo cách dễ viết YAML.

### Các kiểu dữ liệu

GitLab hỗ trợ các kiểu input như `string`, `number`, `boolean` và `array`.

| Kiểu | Dùng cho | Ví dụ |
|---|---|---|
| `string` | Tên, đường dẫn, stage hoặc giá trị văn bản | `working-directory: frontend` |
| `number` | Số lượng hoặc giới hạn dạng số | `retry-count: 2` |
| `boolean` | Bật/tắt một hành vi | `run-lint: true` |
| `array` | Danh sách phần tử cần truyền vào cấu hình | Danh sách đường dẫn hoặc tags theo hợp đồng đã định nghĩa |

Chọn kiểu giúp GitLab xác thực đầu vào sớm và giúp người dùng hiểu cách truyền giá trị. Ví dụ, nếu `retry-count` là số, không nên khai báo như một chuỗi tùy ý rồi để script tự đoán cách chuyển đổi.

### Giá trị mặc định

Đặt `default` khi có một hành vi an toàn, phổ biến và có thể áp dụng cho phần lớn consumer. Ví dụ stage kiểm thử thường có thể mặc định là `test`; mức log thông thường có thể mặc định là `info`.

Không đặt mặc định cho thông tin mà thư viện không thể đoán đúng, chẳng hạn tên môi trường production, tên role cloud hoặc đường dẫn ứng dụng trong một monorepo cụ thể. Với trường hợp này, yêu cầu consumer truyền giá trị để tránh triển khai nhầm.

### Danh sách options

`options` giới hạn input vào một tập giá trị cho phép. Cách này hữu ích với phiên bản runtime, môi trường hoặc chế độ hoạt động đã được thư viện hỗ trợ.

~~~yaml
spec:
  inputs:
    deploy-environment:
      description: "Môi trường đích"
      type: string
      options:
        - staging
        - production
---
~~~

Không có default trong ví dụ nên consumer bắt buộc truyền `deploy-environment`. Nếu muốn mặc định staging, có thể thêm `default: staging`; production vẫn phải được chọn rõ ràng khi cần.

### Biểu thức chính quy

`regex` có thể giới hạn định dạng của một input kiểu chuỗi. Ví dụ, thư viện có thể yêu cầu tên ứng dụng chỉ chứa chữ thường, chữ số và dấu gạch ngang:

~~~yaml
spec:
  inputs:
    app-name:
      description: "Tên ứng dụng dùng trong tên tài nguyên"
      type: string
      regex: '^[a-z0-9-]+$'
---
~~~

Ràng buộc định dạng giúp loại bỏ một số giá trị sai trước khi cấu hình được dùng. Regex không thay thế việc kiểm tra ngữ nghĩa: tên hợp lệ về ký tự vẫn có thể không tồn tại trong hệ thống đích.

### Mô tả input

Mỗi input công khai nên có `description` nêu rõ:

- Giá trị dùng để điều khiển phần nào của component.
- Đơn vị hoặc định dạng mong đợi.
- Giá trị có được bỏ qua hay không.
- Có những giới hạn hoặc tác động nào khi chọn giá trị đó.

Ví dụ, mô tả `timeout` chỉ ghi "thời gian chờ" là chưa đủ. Nên ghi rõ đơn vị là phút, phạm vi hợp lệ và bước nào chịu ảnh hưởng.

## Truyền input khi include cấu hình

### Dùng component từ project khác

Consumer có thể include component theo địa chỉ gồm GitLab host, project path, tên component và version:

~~~yaml
include:
  - component: $CI_SERVER_FQDN/platform/ci-components/node-test@1.2.0
    inputs:
      job-name: frontend-test
      stage: test
      node-version: "22"
      working-directory: frontend
      allow-failure: false
~~~

Project `platform/ci-components` cung cấp component `node-test` tại version `1.2.0`. Consumer truyền các input theo đúng tên được khai báo trong `spec:inputs`. Nếu input có default, có thể bỏ qua; nếu input bắt buộc, thiếu giá trị sẽ khiến cấu hình không hợp lệ.

### Dùng template trong cùng repository

Với cấu hình nội bộ, có thể include file local và truyền inputs nếu file đó khai báo `spec:inputs`:

~~~yaml
include:
  - local: '/ci-templates/container-build.yml'
    inputs:
      image-name: web-app
      dockerfile: Dockerfile
      build-stage: build
~~~

Trong `container-build.yml`, thư viện định nghĩa các input tương ứng rồi sử dụng chúng trong job. Đường dẫn local được phân giải trong repository của dự án gọi; file cần tồn tại tại ref mà GitLab đang dùng để tạo pipeline.

### Định nghĩa input ở cấp pipeline

Pipeline cũng có thể công bố đầu vào cho người chạy pipeline. Phần `spec:inputs` ở đầu `.gitlab-ci.yml` định nghĩa những lựa chọn mà pipeline nhận khi tạo; phần cấu hình bên dưới dùng chúng trực tiếp hoặc chuyển tiếp cho component:

~~~yaml
spec:
  inputs:
    target-environment:
      description: "Môi trường triển khai"
      type: string
      options:
        - staging
        - production
      default: staging
---

include:
  - component: $CI_SERVER_FQDN/platform/ci-components/deploy@2.1.0
    inputs:
      environment: $[[ inputs.target-environment ]]
~~~

Pipeline công bố một lựa chọn có kiểm soát rồi chuyển giá trị đó cho component triển khai. Component vẫn có hợp đồng riêng của nó; pipeline gọi chịu trách nhiệm ánh xạ input bên ngoài sang input tương ứng của component.

## Inputs khác CI/CD variables như thế nào?

Inputs và variables đều truyền dữ liệu vào cấu hình, nhưng phục vụ các giai đoạn và mục đích khác nhau.

| Tiêu chí | Inputs | CI/CD variables |
|---|---|---|
| Thời điểm sử dụng | Được kiểm tra và nội suy khi tạo cấu hình pipeline | Được cung cấp cho job dưới dạng biến môi trường trong quá trình chạy |
| Kiểu dữ liệu | Có thể khai báo `string`, `number`, `boolean`, `array` | Thường được xử lý như chuỗi trong môi trường job |
| Kiểm tra giá trị | Có thể khai báo default, options, regex và type | Cần kiểm tra trong script hoặc qua cơ chế cấu hình tương ứng |
| Mục đích | Tham số hóa cấu hình và giao diện component | Cấu hình runtime, credentials và dữ liệu môi trường |
| Phạm vi | Gắn với cấu hình/pipeline nơi input được khai báo và truyền | Có thể đặt ở instance, group, project, pipeline hoặc job |
| Bí mật | Không phù hợp để truyền secrets | Có thể dùng CI/CD variables được bảo vệ/masked hoặc secret manager |

Inputs được nội suy khi GitLab tạo pipeline. Giá trị đã được chèn vào cấu hình và không hoạt động như một biến môi trường runtime có thể đọc bằng `$INPUT_NAME` trong shell. Nếu job cần giá trị khi chạy, component có thể ánh xạ input sang biến môi trường hoặc tham số script một cách có kiểm soát.

Không truyền password, token, private key hoặc nội dung bí mật qua inputs. Input là một phần của giao diện cấu hình và có thể xuất hiện trong cấu hình đã hợp nhất hoặc thông tin pipeline. Dùng CI/CD variables được bảo vệ, file variables hoặc secret manager/OIDC theo nhu cầu.

## Thiết kế component để không xung đột với consumer

Một component được include vào pipeline hiện có, nên tên và phạm vi tài nguyên của nó cần được thiết kế cẩn thận.

### Đặt tên job có thể tùy chỉnh

Nếu nhiều component cùng tạo job tên `test`, các định nghĩa có thể xung đột hoặc hợp nhất ngoài ý muốn. Cung cấp input như `job-name` hoặc `job-prefix` để consumer tạo tên riêng:

~~~yaml
spec:
  inputs:
    job-prefix:
      description: "Tiền tố tên job để phân biệt thành phần"
      type: string
      default: shared
---

"$[[ inputs.job-prefix ]]-lint":
  stage: test
  script:
    - ./scripts/lint.sh
~~~

Consumer có thể dùng `frontend-lint` và `backend-lint` khi include cùng một component cho hai thành phần. Hãy giữ tên mặc định dễ hiểu và tài liệu hóa trường hợp cần đổi.

### Không ghi đè biến chung của consumer

Tránh khai báo các biến toàn cục có tên quá phổ biến như `VERSION`, `ENV` hoặc `TOKEN` trong component. Nếu cần biến riêng, dùng tên có namespace, chẳng hạn `PLATFORM_NODE_TEST_CACHE_DIR`, và ưu tiên đặt biến trong phạm vi job thay vì cấp toàn pipeline.

Không ghi đè biến mà consumer có thể đang dùng. Nếu cần thay đổi hành vi qua input, ánh xạ input vào cấu hình riêng của job và ghi rõ quy tắc ưu tiên.

### Đặt cache key và artifact name có namespace

Cache key dùng chung không chủ ý có thể khiến các component ghi đè dữ liệu không tương thích. Thêm tên component, runtime hoặc lockfile vào key. Artifact name cũng nên thể hiện thành phần và phiên bản nếu nhiều job tạo cùng loại đầu ra.

### Giữ stage thuộc quyền điều khiển của consumer

Component không nên giả định mọi dự án đều có một danh sách stage giống nhau. Có thể cung cấp input `stage` với default phổ biến, đồng thời ghi rõ consumer phải khai báo stage đó trong `stages` nếu chưa tồn tại. Không thêm stage lạ hoặc thay đổi thứ tự stage của pipeline gọi một cách bất ngờ.

## Thiết kế input an toàn

Inputs có thể được chèn vào nhiều vị trí trong YAML, bao gồm tên job, image, stage, biến và lệnh script. Giá trị đầu vào không được xem là đoạn mã đáng tin cậy.

Một số nguyên tắc:

- Giới hạn các lựa chọn quan trọng bằng `options` hoặc `regex`.
- Dùng type phù hợp để tránh chuỗi biểu diễn boolean hoặc số không nhất quán.
- Không nhận input là nguyên đoạn shell command nếu component có thể cung cấp một lựa chọn có kiểm soát.
- Khi input được đưa vào lệnh shell, đặt trong dấu nháy phù hợp và kiểm tra ký tự được phép.
- Không đưa secrets vào input hoặc ghi input nhạy cảm ra log.
- Không để input tự do quyết định role production, project đích hoặc quyền vượt quá phạm vi đã phê duyệt.

Ví dụ, nếu component chỉ hỗ trợ hai phiên bản Node.js, dùng `options` thay vì cho phép người dùng truyền một chuỗi tùy ý để ghép vào image. Nếu cần tên môi trường, giới hạn trong danh sách staging và production thay vì nhận một chuỗi bất kỳ rồi dùng nó làm đích triển khai.

## Phiên bản hóa thư viện pipeline

Một thư viện dùng chung cần có quy tắc phát hành để consumer biết họ đang sử dụng hợp đồng nào. Với CI/CD components, version trong địa chỉ include xác định phiên bản component. Với template include từ project, có thể pin ref hoặc tag của repository nguồn.

Một chính sách phiên bản thường dùng:

| Thay đổi | Cách phát hành gợi ý |
|---|---|
| Sửa lỗi nội bộ, không đổi hợp đồng | Tăng patch version |
| Thêm input tùy chọn có default an toàn | Tăng minor version |
| Đổi tên input, xóa input, đổi kiểu hoặc thay đổi hành vi mặc định gây ảnh hưởng | Tăng major version |

Không nên trỏ pipeline production vào branch phát triển hoặc một ref luôn thay đổi nếu cần tái lập kết quả. Pin component vào version cụ thể để các lần chạy dùng cùng một giao diện và triển khai. Khi cần nâng cấp, consumer chủ động đổi version và kiểm thử.

Thay đổi tương thích ngược thường gồm thêm input tùy chọn có default hợp lý hoặc sửa triển khai nội bộ mà không đổi hành vi công khai. Thay đổi phá vỡ tương thích cần có phiên bản mới, hướng dẫn di chuyển và thời gian thông báo cho consumer.

## Kiểm thử thư viện trước khi phát hành

Không chỉ kiểm thử component trong repository nguồn. Cần kiểm tra nó khi được include từ một pipeline consumer thực tế.

Quy trình kiểm thử đề xuất:

1. **Kiểm tra hợp đồng:** xác nhận input bắt buộc, default, type, options, regex và description đúng.
2. **Kiểm tra cấu hình tối thiểu:** include component chỉ với các input bắt buộc và xác nhận default hoạt động.
3. **Kiểm tra giá trị biên:** thử input không hợp lệ, sai kiểu hoặc ngoài options; pipeline cần bị từ chối khi tạo cấu hình.
4. **Kiểm tra tổ hợp:** thử các lựa chọn stage, runtime, thư mục và cờ hành vi được hỗ trợ.
5. **Kiểm tra xung đột:** include nhiều lần hoặc kết hợp với job của consumer để phát hiện tên job, biến, cache key và artifact trùng.
6. **Kiểm tra hành vi:** chạy job trong project thử nghiệm với Runner và công cụ thực tế.
7. **Kiểm tra bảo mật:** xác nhận không có secret trong input, merged configuration, log, artifact hoặc cache.
8. **Kiểm tra tương thích:** chạy consumer mẫu với phiên bản mới và phiên bản hiện đang phát hành trước khi đổi tag.

CI Lint và chức năng xem cấu hình đã hợp nhất giúp phát hiện lỗi YAML, lỗi include và lỗi nội suy input. Tuy nhiên, cấu hình hợp lệ không chứng minh script chạy đúng; cần pipeline thử nghiệm để xác nhận hành vi thực tế.

## Ví dụ tổng hợp: component kiểm thử và consumer

Giả sử nhóm nền tảng duy trì component `node-test` trong project `platform/ci-components`. Component công khai các input cho tên job, stage, phiên bản Node.js và thư mục ứng dụng:

~~~yaml
spec:
  inputs:
    job-name:
      description: "Tên job kiểm thử"
      type: string
      default: node-test
    stage:
      description: "Stage kiểm thử"
      type: string
      default: test
    node-version:
      description: "Phiên bản Node.js"
      type: string
      options:
        - "20"
        - "22"
      default: "22"
    app-directory:
      description: "Thư mục ứng dụng"
      type: string
      default: "."
---

"$[[ inputs.job-name ]]":
  stage: $[[ inputs.stage ]]
  image: "node:$[[ inputs.node-version ]]"
  script:
    - cd "$[[ inputs.app-directory ]]"
    - npm ci
    - npm test
~~~

Một repository frontend tiêu thụ component:

~~~yaml
stages:
  - test
  - build

include:
  - component: $CI_SERVER_FQDN/platform/ci-components/node-test@1.2.0
    inputs:
      job-name: frontend-test
      stage: test
      node-version: "22"
      app-directory: frontend

build_frontend:
  stage: build
  script:
    - npm --prefix frontend run build
~~~

Pipeline consumer chịu trách nhiệm khai báo stage và job riêng của nó. Component bổ sung job `frontend-test` với Node.js 22 và thư mục `frontend`. Khi nhóm nền tảng phát hành `1.3.0`, repository consumer vẫn dùng `1.2.0` cho đến khi chủ động nâng cấp.

Nếu repository backend cần cùng component, nó có thể include cùng version nhưng truyền `job-name: backend-test` và `app-directory: backend`. Hợp đồng không buộc hai consumer phải có cùng cấu trúc thư mục hoặc cùng tên job.

## Lỗi thường gặp và cách khắc phục

### Input bắt buộc bị bỏ sót

Nếu input không có default, consumer phải truyền giá trị. Đọc thông báo xác thực cấu hình, đối chiếu tên input trong `spec:inputs` và phần `inputs` của include. Không tự thêm một biến CI/CD có tên tương tự rồi mong nó thay thế input.

### Tên input không khớp

Input name trong include phải trùng chính xác với tên được khai báo trong component. Dùng quy ước đặt tên nhất quán, chẳng hạn kebab-case, và mô tả rõ từng trường.

### Nhầm input với biến môi trường

Biểu thức `$[[ inputs.name ]]` được nội suy khi tạo cấu hình. Nó không tự tạo biến môi trường tên `name`. Nếu script cần biến runtime, hãy ánh xạ input vào `variables` của job hoặc truyền trực tiếp vào lệnh theo cách an toàn.

### Giá trị mặc định không phù hợp

Default sai có thể khiến component chạy ở sai stage, sai thư mục hoặc sai môi trường. Chỉ đặt default khi hành vi đó an toàn và hợp lý cho đa số consumer; với lựa chọn có tác động lớn, yêu cầu truyền rõ ràng.

### Job hoặc cache bị trùng tên

Hai component có thể tạo job trùng tên hoặc dùng chung cache key ngoài ý muốn. Thêm input `job-prefix`, namespace biến và key theo component/runtime; thử include nhiều component trong cùng consumer.

### Component thay đổi làm hỏng consumer

Đổi tên hoặc xóa input là thay đổi phá vỡ hợp đồng. Phát hành major version, giữ bản cũ trong thời gian di chuyển và cung cấp ví dụ cập nhật.

### Đưa secret vào inputs

Inputs không phải kho bí mật. Dùng CI/CD variables được bảo vệ, file variables, secret manager hoặc OIDC. Không đặt token trong input, cấu hình công khai hoặc log.

### Chỉ kiểm tra YAML mà không chạy job

CI Lint xác nhận cấu hình có thể được phân tích, nhưng không kiểm tra mọi lệnh shell, quyền Runner hoặc dịch vụ ngoài. Dùng project consumer thử nghiệm để xác nhận job thực sự hoạt động.

## Quy trình xây dựng thư viện pipeline

Khi bắt đầu một component mới, có thể thực hiện theo thứ tự:

1. Xác định quy trình nào cần dùng chung và phần nào phải thuộc quyền cấu hình của consumer.
2. Viết hợp đồng input trước khi triển khai job: tên, ý nghĩa, type, default và ràng buộc.
3. Tạo component hoặc template, khai báo `spec:inputs` và nội suy bằng `$[[ inputs.* ]]`.
4. Đặt tên job, biến, cache key và artifact theo namespace để tránh xung đột.
5. Không truyền secrets qua inputs; dùng cơ chế quản lý credentials phù hợp.
6. Tạo consumer mẫu và include component bằng version cụ thể.
7. Chạy CI Lint, kiểm tra merged configuration và thử các trường hợp input hợp lệ/không hợp lệ.
8. Chạy pipeline thực tế để kiểm tra hành vi với Runner và công cụ.
9. Phát hành version, ghi changelog và hướng dẫn consumer nâng cấp.
10. Theo dõi cách sử dụng, thông báo deprecation và chỉ loại bỏ input cũ theo chính sách tương thích.

## Ghi nhớ

- Hợp đồng đầu vào là giao diện công khai giữa thư viện pipeline và repository tiêu thụ.
- `spec:inputs` khai báo tên, mô tả, kiểu, default và các ràng buộc; `---` phân cách specification với cấu hình job.
- `$[[ inputs.name ]]` nội suy giá trị khi GitLab tạo pipeline.
- Inputs tham số hóa cấu hình; CI/CD variables cung cấp dữ liệu runtime và có thể quản lý secrets theo chính sách.
- Không truyền token, password hoặc private key qua inputs.
- Đặt tên job, biến, cache key và artifact có namespace để tránh xung đột khi include nhiều component.
- Pin component vào version cụ thể; thay đổi phá vỡ hợp đồng cần version mới và hướng dẫn di chuyển.
- CI Lint kiểm tra cấu hình; pipeline consumer thử nghiệm xác nhận hành vi thực tế.

## Câu hỏi tự kiểm tra

1. Hợp đồng đầu vào giúp thư viện pipeline và repository tiêu thụ phối hợp với nhau như thế nào?
2. `spec:inputs` và biểu thức `$[[ inputs.name ]]` được xử lý ở giai đoạn nào?
3. Khi nào nên dùng `options`, khi nào nên dùng `regex` để giới hạn input?
4. Vì sao không nên truyền access token hoặc private key qua inputs?
5. Nếu component đổi tên một input đang được nhiều repository sử dụng, cần phát hành và hỗ trợ di chuyển như thế nào?

