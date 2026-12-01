# Ghim phiên bản hoặc commit của cấu hình dùng chung

## Mục tiêu

Sau bài này, bạn có thể sử dụng cấu hình GitLab CI/CD dùng chung mà vẫn kiểm soát được phiên bản được nạp vào pipeline. Bạn sẽ biết cách ghim cấu hình từ project khác bằng commit SHA, chọn phiên bản cụ thể của CI/CD component, xác minh nội dung cấu hình remote và cập nhật dependency dùng chung qua quy trình review.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline bằng `.gitlab-ci.yml`. Khi nhiều repository dùng chung job, stage, rule hoặc quy trình triển khai, việc sao chép cấu hình làm tăng chi phí bảo trì và dễ tạo khác biệt. GitLab hỗ trợ tái sử dụng cấu hình qua `include`, component và các cơ chế mở rộng như `extends`. Tuy nhiên, cấu hình dùng chung cũng là một dependency của pipeline: nếu nội dung thay đổi, hành vi build và deploy có thể thay đổi theo.

## Vì sao cần ghim cấu hình dùng chung?

Giả sử nhiều project cùng nạp một file `node.yml` từ repository CI templates. Nếu các project tham chiếu branch `main`, một thay đổi trên branch đó có thể làm pipeline của tất cả project thay đổi ở lần tạo pipeline tiếp theo, dù repository ứng dụng không có commit mới.

Việc ghim phiên bản tạo ra một mốc rõ ràng để xác định cấu hình pipeline sử dụng:

- Pipeline chỉ nạp đúng commit hoặc phiên bản đã chọn.
- Reviewer có thể biết thay đổi cấu hình dùng chung nào được đưa vào qua một merge request.
- Có thể tái tạo hoặc điều tra pipeline cũ bằng cách đối chiếu ref đã ghim.
- Việc nâng cấp trở thành thay đổi có chủ đích, có thể kiểm thử và rollback.

Branch như `main`, `develop` hoặc `stable` là ref có thể di chuyển. Tag phiên bản dễ đọc hơn nhưng vẫn có thể bị di chuyển nếu quyền repository cho phép. Commit SHA xác định một revision cụ thể của repository và phù hợp khi cần ghim chính xác nội dung.

## Ghim cấu hình từ project khác bằng commit SHA

Với `include:project`, bạn chỉ định repository chứa cấu hình, ref và đường dẫn file. Nếu bỏ `ref`, GitLab sử dụng ref mặc định của project được include; hành vi này có thể khiến pipeline nhận cấu hình mới khi default branch thay đổi.

Ví dụ, repository ứng dụng nạp template Node.js từ project dùng chung:

```yaml
include:
  - project: 'platform/ci-templates'
    ref: '0123456789abcdef0123456789abcdef01234567'
    file: '/templates/node-test.yml'

stages:
  - test

unit_tests:
  extends: .node-test
  variables:
    NODE_ENV: test
```

Chuỗi SHA trong ví dụ là placeholder minh họa; hãy thay bằng commit SHA đầy đủ đã được review trong repository `platform/ci-templates`. Đường dẫn `file` được tính từ root của project được include.

Trong template dùng chung, job có thể được khai báo ẩn bằng tên bắt đầu với dấu chấm để job ứng dụng kế thừa qua `extends`:

```yaml
.node-test:
  image: node:22-alpine
  script:
    - npm ci
    - npm test
```

Job `unit_tests` kế thừa cấu hình từ `.node-test`. Các thuộc tính được khai báo trực tiếp trong job ứng dụng có thể ghi đè hoặc hợp nhất với cấu hình được kế thừa theo quy tắc GitLab. Vì vậy, khi review thay đổi ở template, hãy xem cả những giá trị được kế thừa lẫn phần override tại repository gọi template.

**Nên dùng commit SHA khi cần pin nội dung chính xác.** Nếu muốn dùng tag phiên bản, hãy bảo vệ tag release trong repository template và kiểm soát quyền tạo, sửa hoặc xóa tag. Một tag có tên `v2.3.0` chỉ đáng tin cậy như một mốc ổn định nếu chính sách repository ngăn việc di chuyển tag sau khi phát hành.

## Dùng tag phiên bản khi repository có quy trình release

Tag phiên bản giúp người dùng hiểu cấu hình đang dùng thuộc dòng release nào. Ví dụ:

```yaml
include:
  - project: 'platform/ci-templates'
    ref: 'v2.3.0'
    file: '/templates/node-test.yml'
```

Cách này dễ đọc và thuận tiện nâng cấp từ `v2.3.0` lên `v2.4.0`. Tuy nhiên, tag Git không tự bất biến. Để giảm rủi ro:

1. Chỉ phát hành tag sau khi cấu hình đã được review và kiểm tra.
2. Bật bảo vệ tag release để giới hạn ai có thể tạo hoặc thay đổi tag.
3. Không tái sử dụng tên tag cho nội dung khác.
4. Ghi nhận commit SHA mà tag trỏ tới tại thời điểm phát hành.
5. Nếu cần mức bảo đảm cao nhất, dùng commit SHA trong `ref` thay vì chỉ dựa vào tag.

Tag là tên phiên bản dễ quản lý; SHA là định danh revision cụ thể. Có thể dùng tag trong quy trình release và lưu SHA tương ứng trong release notes hoặc tài liệu thay đổi để phục vụ truy vết.

## Ghim CI/CD component theo phiên bản

GitLab CI/CD component đóng gói một phần cấu hình có thể tái sử dụng và được tham chiếu bằng địa chỉ component cùng phiên bản. Ví dụ:

```yaml
include:
  - component: '$CI_SERVER_FQDN/platform/ci-components/node-test@1.4.2'
    inputs:
      stage: test
      node_version: '22'
```

Địa chỉ component có dạng `<GitLab host>/<project path>/<component name>@<version>`. Ví dụ dùng phiên bản chính xác `1.4.2`, thay vì tham chiếu một nhãn động như `~latest` hoặc một dải phiên bản tự cập nhật.

Component có thể công bố inputs để project gọi truyền tham số. Kiểu dữ liệu và tên input phải khớp với component đã phát hành. Việc pin version giúp kiểm soát thay đổi của component; khi nâng cấp, thay phiên bản trong một merge request và kiểm tra pipeline như một dependency update.

Không giả định mọi component đều có sẵn trên mọi GitLab instance. Component cần được publish vào GitLab CI/CD Catalog hoặc được cung cấp theo cơ chế mà instance hỗ trợ. Hãy xác nhận đường dẫn, quyền truy cập và phiên bản component trong project nguồn.

## Kiểm tra nội dung của remote include

`include:remote` nạp file YAML từ URL. URL có thể trỏ tới nội dung thay đổi theo thời gian, đặc biệt khi URL dùng branch hoặc đường dẫn không có phiên bản. Với GitLab hỗ trợ thuộc tính `integrity`, bạn có thể yêu cầu kiểm tra SHA-256 của nội dung tải về:

```yaml
include:
  - remote: 'https://ci.example.com/templates/security.yml'
    integrity: 'sha256-<base64-sha256-of-file-content>'
```

Giá trị `integrity` phải là chuỗi `sha256-` theo sau bởi digest SHA-256 được mã hóa Base64 của đúng nội dung file. Phần trong dấu ngoặc nhọn là placeholder, không phải giá trị hợp lệ để đưa vào pipeline. Tạo digest từ nội dung đã tải và xác minh qua kênh tin cậy; nếu file thay đổi, digest không còn khớp và GitLab sẽ từ chối include.

`integrity` bảo đảm nội dung nhận được khớp với digest đã khai báo. Nó không tự chứng minh người phát hành URL đáng tin cậy, cũng không bảo đảm file không chứa lệnh nguy hiểm. Hãy review nguồn, xác minh nội dung và cập nhật URL cùng digest qua merge request.

Thuộc tính này phụ thuộc phiên bản GitLab hỗ trợ `include:remote:integrity`. Nếu instance chưa hỗ trợ, hãy dùng một repository GitLab có quyền kiểm soát và ghim bằng `include:project` cùng commit SHA, hoặc nâng cấp instance theo quy trình vận hành.

## `include:local` và template đi kèm GitLab

`include:local` nạp file từ cùng repository với `.gitlab-ci.yml` chính:

```yaml
include:
  - local: '/.gitlab/ci/common-jobs.yml'
```

Vì file local thuộc cùng repository revision, pipeline dùng nội dung của file tại commit đang tạo pipeline. Khi commit ứng dụng thay đổi cả `.gitlab-ci.yml` và file include, hai phần được version control cùng nhau. Đây là lựa chọn phù hợp khi muốn chia cấu hình trong một repository mà không tạo dependency đến project khác.

GitLab cũng cung cấp `include:template` để dùng các mẫu cấu hình đi kèm sản phẩm. Template được cung cấp theo phiên bản GitLab instance đang chạy; khi instance được nâng cấp, nội dung template có thể thay đổi theo bản phân phối. Nếu cần kiểm soát chặt nội dung qua nhiều lần nâng cấp GitLab, hãy đưa cấu hình cần thiết vào repository dùng chung do tổ chức quản lý và ghim ref cụ thể.

## Các kiểu include và mức kiểm soát phiên bản

| Cơ chế | Cách chọn nội dung | Cách kiểm soát thay đổi |
| --- | --- | --- |
| `include:local` | File trong cùng repository revision. | Được ghim theo commit của repository gọi include. |
| `include:project` | File trong project khác, chọn qua `ref`. | Dùng commit SHA; hoặc tag release được bảo vệ. |
| `include:component` | Component đã publish, chọn qua version. | Dùng phiên bản cụ thể và nâng cấp có review. |
| `include:remote` | File qua URL. | Dùng URL phiên bản cố định và `integrity` nếu GitLab hỗ trợ. |
| `include:template` | Template đi kèm GitLab instance. | Theo dõi phiên bản GitLab; copy vào project quản lý nếu cần pin độc lập. |

Không phải mọi kiểu include đều có cùng cú pháp `ref`. Chọn cơ chế phù hợp với nguồn cấu hình và dùng phương thức pinning mà cơ chế đó hỗ trợ.

## Include được hợp nhất với cấu hình của project gọi

GitLab nạp các file include rồi hợp nhất chúng với cấu hình gốc theo quy tắc merge của CI/CD configuration. Thứ tự include và nội dung khai báo tại file gốc có thể ảnh hưởng cấu hình cuối cùng. Job hoặc biến trong project gọi có thể bổ sung hay ghi đè một phần cấu hình dùng chung.

Ví dụ, template dùng chung khai báo job ẩn:

```yaml
.deploy-base:
  image: alpine:3.20
  before_script:
    - ./ci/login-registry.sh
  script:
    - ./ci/deploy.sh
```

Project gọi có thể kế thừa và thêm environment:

```yaml
deploy_staging:
  extends: .deploy-base
  environment:
    name: staging
  variables:
    DEPLOY_TARGET: staging
```

Khi nâng cấp template, không chỉ xem file nguồn đã thay đổi. Hãy kiểm tra cấu hình đã hợp nhất, đặc biệt các trường `script`, `before_script`, `after_script`, `rules`, `variables`, `image`, `services`, `tags`, `environment` và `artifacts`. Một thay đổi ở cấu hình dùng chung có thể ảnh hưởng mọi project gọi nó.

## Quy trình nâng cấp dependency cấu hình

Đừng cập nhật ref dùng chung trực tiếp trên default branch của ứng dụng mà không review. Một quy trình nâng cấp an toàn có thể gồm:

1. **Xác định phiên bản hiện tại:** ghi lại project, file, ref/tag/commit SHA hoặc component version đang được dùng.
2. **Đọc thay đổi nguồn:** xem merge request, release notes hoặc diff từ revision hiện tại đến revision đích.
3. **Kiểm tra tác động:** xác định job, variables, rules, runner tags, permissions, artifacts và môi trường triển khai bị ảnh hưởng.
4. **Tạo merge request nâng cấp:** thay `ref` hoặc component version trong một thay đổi riêng, kèm lý do và revision đích.
5. **Chạy pipeline thử:** kiểm tra pipeline trên branch thử nghiệm và các loại nguồn quan trọng như push, merge request hoặc schedule.
6. **Review cấu hình cuối:** xác minh file include thực tế, các job được tạo, điều kiện rules và lệnh có thể chạy.
7. **Merge và theo dõi:** sau khi merge, theo dõi pipeline đầu tiên và giữ thông tin revision cũ để rollback.

Ví dụ nâng cấp project template từ một commit SHA cũ sang commit SHA mới:

```diff
 include:
   - project: 'platform/ci-templates'
-    ref: '0123456789abcdef0123456789abcdef01234567'
+    ref: '89abcdef0123456789abcdef0123456789abcdef'
     file: '/templates/node-test.yml'
```

Đây là hai placeholder SHA minh họa. Trong thay đổi thực tế, hãy lấy SHA từ repository template sau khi review commit, không tự tạo hoặc đoán giá trị.

## Rủi ro bảo mật của cấu hình dùng chung

CI configuration là mã thực thi. Một include có thể thay đổi lệnh script, image, service, runner tags, biến môi trường, artifact và điều kiện deploy. Nếu nguồn cấu hình bị chiếm quyền hoặc ref bị di chuyển, project gọi có thể thực thi hành vi ngoài dự kiến ở lần tạo pipeline tiếp theo.

Áp dụng các nguyên tắc sau:

- Chỉ include từ project, registry hoặc URL thuộc nguồn tin cậy và có owner rõ ràng.
- Giới hạn quyền ghi vào repository template và quyền phát hành component.
- Bảo vệ branch/tag release; tránh để người không có trách nhiệm sửa ref được pin.
- Review mọi thay đổi có thể chạy lệnh, truy cập secret, chọn runner hoặc triển khai môi trường.
- Dùng protected variables và protected environments; không cung cấp secret production cho job từ ref không tin cậy.
- Không cho cấu hình dùng chung quyền rộng hơn mức cần thiết; tách template build thông thường khỏi template deploy production.
- Theo dõi lịch sử thay đổi và giữ khả năng quay về revision đã biết là tốt.

Pin commit SHA giúp cố định nội dung nhưng không thay thế việc review nội dung đó. Một commit độc hại vẫn độc hại dù SHA không thay đổi.

## Chẩn đoán khi cấu hình dùng chung không được nạp như mong muốn

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Pipeline nhận cấu hình mới dù project không đổi | Include trỏ tới branch hoặc ref động. | Xem `include` và ghim commit SHA hoặc release tag được bảo vệ. |
| Không tìm thấy file include | Sai project path, file path hoặc ref không tồn tại. | Kiểm tra quyền truy cập project nguồn, tên file và revision. |
| Component không được tìm thấy | Sai component address/version hoặc component chưa được publish cho instance. | Kiểm tra Catalog, project path, tên component và version đã phát hành. |
| Remote include bị từ chối | Digest `integrity` không khớp nội dung tải về hoặc URL thay đổi. | Lấy nội dung từ nguồn tin cậy, xác minh lại digest rồi cập nhật cùng URL qua review. |
| Job kế thừa hành vi khác dự kiến | Cấu hình include được merge với file gốc hoặc job override. | Kiểm tra cấu hình đã hợp nhất, `extends`, thứ tự include và khai báo tại project gọi. |
| Nâng cấp template làm job không chạy | Thay đổi `rules`, `workflow`, `needs`, `tags` hoặc biến. | So sánh diff, đọc pipeline graph và kiểm tra nguồn pipeline thực tế. |

GitLab có trang xem cấu hình pipeline đã mở rộng/merged YAML trong giao diện CI/CD Editor hoặc Pipeline Editor tùy phiên bản. Dùng cấu hình đã hợp nhất để điều tra kết quả cuối thay vì chỉ đọc riêng một file include.

## Bài thực hành

1. Tạo hoặc chọn một repository CI templates chứa job ẩn `.node-test`.
2. Trong project ứng dụng, dùng `include:project` với commit SHA đầy đủ và `extends` để tạo job kiểm thử.
3. Tạo một tag release được bảo vệ cho template; so sánh cách gọi theo tag với cách gọi theo commit SHA.
4. Nếu GitLab instance hỗ trợ CI/CD components, publish một component thử nghiệm và gọi bằng phiên bản cụ thể.
5. Thử thay đổi ref sang branch động trong môi trường thử nghiệm; quan sát pipeline mới có thể nhận nội dung mới khi branch di chuyển.
6. Tạo merge request nâng cấp SHA hoặc component version; review diff, merged configuration, pipeline graph và kết quả test trước khi merge.
7. Ghi lại revision cũ và thực hành rollback bằng cách khôi phục ref đã ghim trước đó.

Khi hoàn thành, bạn có thể tái sử dụng cấu hình giữa nhiều repository mà vẫn kiểm soát được phiên bản thực thi. Ghim commit SHA hoặc component version, review thay đổi và bảo vệ nguồn cấu hình giúp pipeline ổn định, truy vết được và giảm rủi ro khi template dùng chung được cập nhật.
