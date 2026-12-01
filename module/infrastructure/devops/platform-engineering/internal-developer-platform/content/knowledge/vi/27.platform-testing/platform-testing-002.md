# Kiểm thử template bằng dự án sinh thực tế và kết quả build

Template trong Internal Developer Platform (IDP) thường tạo ra repository, cấu trúc mã nguồn, pipeline, cấu hình hạ tầng, tài liệu và policy ban đầu cho một dịch vụ. Một template có thể render đúng cú pháp nhưng vẫn tạo ra dự án không thể cài dependency, không chạy test, build thất bại hoặc thiếu cấu hình bảo mật. Vì vậy, kiểm thử template cần đi xa hơn việc so sánh vài file đầu ra với snapshot mong đợi.

Kiểm thử đáng tin cậy phải tạo một dự án thực từ template bằng các tham số đại diện, sau đó chạy những bước mà developer sẽ thực hiện: cài dependency, lint, test, build, đóng gói và khi phù hợp thì triển khai vào môi trường thử nghiệm. Kết quả cần chứng minh dự án sinh ra có thể được sử dụng theo golden path và đáp ứng các hợp đồng của nền tảng.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, template là một phần của sản phẩm nội bộ. Đội nền tảng cần kiểm tra cả nội dung template lẫn hành vi của dự án được sinh ra, bao gồm cấu hình pipeline, quyền, dependency, metadata catalog, khả năng build lặp lại và cleanup tài nguyên thử nghiệm. Bài học này trình bày cách thiết kế bộ kiểm thử end-to-end cho template bằng dự án sinh thực tế và kết quả build.

## 1. Vì sao cần kiểm thử dự án được sinh ra?

Template thường chứa nhiều thành phần có quan hệ với nhau: file cấu hình, mã nguồn mẫu, dependency manifest, pipeline, Dockerfile, IaC, policy và hướng dẫn. Một lỗi nhỏ có thể chỉ xuất hiện khi các thành phần được kết hợp trong dự án thật.

Ví dụ:

- Template đổi tên biến `service_slug` nhưng pipeline vẫn tham chiếu tên cũ.
- File package manifest được render đúng cú pháp nhưng dependency version không tồn tại.
- CI workflow gọi script chưa được copy vào repository.
- Dockerfile tham chiếu thư mục build sai sau khi tên service được thay thế.
- IaC template tạo resource nhưng thiếu tag owner hoặc policy bắt buộc.
- README hướng dẫn lệnh `make test` nhưng Makefile không có target đó.
- Template cho phép chọn database engine nhưng chỉ một nhánh cấu hình được kiểm thử.
- Dự án build được trên máy tạo template nhưng thất bại trong runner sạch vì phụ thuộc file cục bộ.

Nếu chỉ kiểm tra source template hoặc so sánh snapshot, các lỗi liên kết này có thể không bị phát hiện. Kiểm thử dự án sinh ra mô phỏng gần hơn trải nghiệm thực tế của developer và xác nhận các file đầu ra hoạt động cùng nhau.

## 2. Phân biệt các lớp kiểm thử template

Một bộ kiểm thử hoàn chỉnh thường có nhiều lớp. Mỗi lớp phát hiện một nhóm lỗi khác nhau.

| Lớp kiểm thử | Đối tượng | Mục tiêu |
|---|---|---|
| Template validation | Metadata, schema, biến và cấu trúc template | Phát hiện template thiếu trường, biến sai hoặc điều kiện không hợp lệ |
| Render test | Dự án được render với fixture | Xác nhận biến, điều kiện và file output được xử lý đúng |
| Generated project validation | Repository sau render | Kiểm tra file bắt buộc, đường dẫn, nội dung và metadata |
| Dependency install | Dự án sinh ra trong runner sạch | Xác nhận dependency có thể được giải quyết và cài đặt |
| Static checks | Source và config được sinh ra | Lint, format, type check, IaC validation và policy checks |
| Unit/integration tests | Mã nguồn được sinh ra | Xác nhận hành vi cơ bản và tích hợp giữa thành phần |
| Build/package test | Artifact đầu ra | Xác nhận dự án build và đóng gói được |
| Security/supply-chain checks | Dependency, image, workflow và secret | Phát hiện lỗ hổng, secret, license hoặc provenance không đạt |
| Runtime smoke test | Dự án đã triển khai thử | Xác nhận ứng dụng khởi động, health check và dependency hoạt động |
| Lifecycle test | Repository và tài nguyên được tạo | Xác nhận cleanup, ownership, catalog và quyền được xử lý đúng |

Không phải mọi template đều cần triển khai runtime thật. Template tạo thư viện có thể dừng ở build/package và publish vào registry thử nghiệm; template tạo API hoặc worker có thể cần smoke test trong môi trường ephemeral. Chọn lớp kiểm thử theo loại dự án và rủi ro.

## 3. Kiểm thử theo hợp đồng của template

Trước khi viết test, cần xác định template cam kết điều gì với người dùng và nền tảng.

Hợp đồng template có thể gồm:

- Tên, mô tả, owner và version của template.
- Các biến đầu vào, kiểu dữ liệu, giá trị mặc định và giới hạn.
- Những lựa chọn được hỗ trợ như runtime, database, deployment target hoặc environment.
- Cấu trúc repository và file bắt buộc.
- Metadata service catalog cần được tạo.
- Lệnh developer có thể chạy để cài dependency, test và build.
- Pipeline được sinh ra và điều kiện kích hoạt.
- Artifact dự kiến và quy tắc đặt tên.
- Policy bảo mật, identity, secret và resource tagging.
- Những bước cần thực hiện sau khi tạo dự án.

Hợp đồng cần đủ rõ để viết assertion. Ví dụ, nếu template API cam kết tạo `README.md`, `service.yaml`, pipeline CI và health endpoint, test phải kiểm tra từng phần đó. Nếu template chỉ hỗ trợ Node.js 22 và PostgreSQL, không nên để lựa chọn runtime hoặc database khác xuất hiện trong form.

### 3.1. Phân biệt bắt buộc và tùy chọn

File bắt buộc phải tồn tại trong mọi lần render. File tùy chọn chỉ xuất hiện khi điều kiện tương ứng được chọn. Test cần xác minh cả hai trường hợp: nhánh được bật và nhánh bị tắt.

### 3.2. Kiểm thử giá trị mặc định

Giá trị mặc định ảnh hưởng tới hầu hết người dùng mới. Hãy kiểm tra dự án tạo bằng cấu hình mặc định có build được và có security posture phù hợp. Không chỉ kiểm thử các cấu hình tối đa hoặc trường hợp tùy chỉnh hiếm gặp.

### 3.3. Kiểm thử validation đầu vào

Các trường như service name, owner, runtime, region và resource tier cần có validation. Test các trường hợp hợp lệ, thiếu, sai định dạng, vượt giới hạn và chứa ký tự đặc biệt. Input không hợp lệ nên bị từ chối rõ ràng trước khi tạo repository hoặc tài nguyên.

## 4. Xây dựng bộ fixture đại diện

Fixture là tập giá trị đầu vào dùng để tạo dự án thử nghiệm. Bộ fixture cần bao phủ các lựa chọn quan trọng và những trường hợp dễ làm hỏng việc render.

Ví dụ fixture cho một template API:

```yaml
template: service-api
fixtures:
  default:
    service_name: invoice-api
    service_slug: invoice-api
    owner_team: team-finance
    language: typescript
    runtime_version: "22"
    database: postgresql
    environment: development
  custom_name:
    service_name: "Invoice Reconciliation API"
    service_slug: invoice-reconciliation
    owner_team: team-finance
    language: typescript
    runtime_version: "22"
    database: none
    environment: staging
  minimal:
    service_name: catalog-worker
    service_slug: catalog-worker
    owner_team: team-catalog
    language: python
    runtime_version: "3.12"
    database: none
    environment: development
```

Đây là fixture minh họa; schema thực tế phải theo template được quản lý. Bộ fixture nên có:

- Cấu hình mặc định phổ biến.
- Mỗi nhánh điều kiện quan trọng.
- Tổ hợp tùy chọn có tương tác với nhau.
- Giá trị biên hợp lệ.
- Input sai cần bị từ chối.
- Tên có dấu gạch ngang, chữ hoa/thường hoặc độ dài gần giới hạn.
- Trường hợp không có dependency tùy chọn.

### 4.1. Pairwise thay vì mọi tổ hợp

Nếu template có nhiều biến, số tổ hợp đầy đủ có thể tăng rất nhanh. Có thể dùng pairwise testing để bảo đảm mỗi cặp lựa chọn quan trọng được kiểm tra ít nhất một lần, sau đó bổ sung các tổ hợp rủi ro cao bằng test riêng.

Ví dụ, template có 3 runtime, 3 database và 2 deployment target tạo ra 18 tổ hợp. Nếu chi phí test cao, pairwise có thể giảm số fixture nhưng vẫn cần giữ các tổ hợp production hoặc security-sensitive được kiểm thử trực tiếp.

### 4.2. Fixture phải có thể tái lập

Lưu fixture trong version control cùng template test. Không dùng thông tin bí mật hoặc tài nguyên production. Mọi fixture cần có owner hoặc mô tả mục đích để khi test thất bại có thể xác định nhánh bị ảnh hưởng.

## 5. Render dự án trong môi trường sạch

Render test cần chạy bằng đúng engine hoặc cơ chế mà IDP dùng khi tạo repository. Test nên thực hiện trong thư mục tạm hoặc workspace cô lập để không phụ thuộc file ngoài dự án.

Quy trình tổng quát:

1. Kiểm tra metadata và schema template.
2. Nạp fixture.
3. Render template thành thư mục dự án mới.
4. Ghi lại template ID, version, fixture ID và render result.
5. Kiểm tra cấu trúc file và nội dung được sinh.
6. Chuyển sang runner sạch để cài dependency và chạy build.

### 5.1. Không tái sử dụng workspace bẩn

Nếu test chạy trên thư mục đã có `node_modules`, cache hoặc file build từ lần trước, dự án có thể thành công nhờ artifact cũ. Mỗi fixture nên render vào thư mục mới và thực hiện install/build từ trạng thái sạch, hoặc dùng cache có key/version rõ ràng nhưng vẫn có test cold-cache định kỳ.

### 5.2. Kiểm tra path và tên file

Tên service hoặc biến đầu vào có thể được dùng trong tên file, package, namespace và resource. Kiểm tra path traversal, ký tự không hợp lệ, trùng tên và khác biệt chữ hoa/thường giữa hệ điều hành. Không để input tạo đường dẫn thoát khỏi thư mục output.

### 5.3. Kiểm tra file ẩn và file bị loại trừ

Đảm bảo `.gitignore`, cấu hình CI, file license, security policy và file dotfile được copy đúng. Một số engine template có quy tắc xử lý file ẩn hoặc tên file đặc biệt; cần kiểm tra output thực tế thay vì chỉ nhìn source template.

## 6. Xác thực cấu trúc và nội dung dự án được sinh

Sau render, kiểm tra các file và nội dung cần thiết.

Các assertion thường có:

- File bắt buộc tồn tại và không rỗng.
- File tùy chọn chỉ xuất hiện khi điều kiện bật.
- Placeholder đã được thay thế đầy đủ.
- Không còn token template như `{{service_name}}` hoặc marker tương đương.
- Tên package, service ID và đường dẫn nhất quán.
- README có lệnh đúng với script thực tế.
- Pipeline tham chiếu đúng file và script.
- Owner, catalog metadata và environment được render chính xác.
- Không có credential, private key hoặc secret mẫu có thể bị dùng thật.
- License, CODEOWNERS hoặc security file xuất hiện theo hợp đồng.

### 6.1. Snapshot test có giới hạn

Snapshot có ích để phát hiện thay đổi đầu ra ngoài dự kiến, nhưng không chứng minh dự án hoạt động. Snapshot cũng có thể gây nhiễu khi thứ tự field, timestamp hoặc nội dung generated metadata thay đổi hợp lệ. Dùng snapshot cho cấu trúc ổn định, kết hợp assertion theo ý nghĩa và build test thực tế.

### 6.2. Kiểm tra nội dung nhạy cảm

Quét secret trên toàn bộ dự án sinh ra, kể cả file ẩn, script và lịch sử Git nếu template tạo repository. Không đưa token thật vào fixture. Dùng giá trị giả có định dạng giống secret để kiểm tra scanner nếu cần.

### 6.3. Kiểm tra quyền và metadata

Nếu template tạo `service.yaml`, CODEOWNERS hoặc policy file, xác minh owner và permission theo fixture. Với resource manifest, kiểm tra tag service ID, team, environment và cost center. Một dự án build được nhưng thiếu metadata bắt buộc vẫn không đáp ứng hợp đồng nền tảng.

## 7. Cài dependency và kiểm tra tính tái lập

Dependency install là bước đầu tiên xác nhận dự án có thể được dựng trong môi trường developer/CI sạch.

Kiểm tra:

- Manifest và lockfile được sinh đúng.
- Package version tồn tại và tương thích runtime.
- Lockfile đồng bộ với manifest.
- Không phụ thuộc package registry cá nhân hoặc cấu hình máy local.
- Registry authentication dùng identity phù hợp.
- Dependency resolution không yêu cầu tương tác thủ công ngoài dự kiến.
- Install hoàn tất trong thời gian hợp lý.
- Không tải dependency không được khai báo hoặc không được phép.

### 7.1. Lockfile

Nếu hệ sinh thái yêu cầu lockfile, template nên tạo lockfile phù hợp hoặc hướng dẫn lệnh tạo nó. CI có thể dùng chế độ frozen/locked để phát hiện manifest và lockfile lệch nhau. Không tự động cập nhật dependency trong lúc test nếu mục tiêu là kiểm tra tính tái lập của template.

### 7.2. Registry và credential

Dùng registry thử nghiệm hoặc proxy được tổ chức phê duyệt. Credential phải ngắn hạn và chỉ có quyền đọc package cần thiết. Không lưu token registry vào file generated project hoặc log.

### 7.3. Cold-cache và warm-cache

Warm-cache test kiểm tra tốc độ trong điều kiện bình thường; cold-cache test xác minh dự án không phụ thuộc artifact cũ trong runner. Cần có ít nhất một đường kiểm thử cold-cache định kỳ hoặc với release template quan trọng.

## 8. Chạy lint, type check và unit test

Các bước này xác minh source code được sinh ra có chất lượng tối thiểu và đúng contract runtime.

### 8.1. Lint và format

Chạy linter và formatter check trên dự án mới. Không nên chỉ kiểm tra template source vì file sau render có thể chứa import sai, tên biến sai hoặc cấu hình lint không đầy đủ.

### 8.2. Type check

Với ngôn ngữ có hệ thống kiểu, chạy type checker để phát hiện lỗi signature, import hoặc cấu hình compiler. Đặc biệt kiểm tra những nhánh template tạo code khác nhau theo lựa chọn database, queue hoặc framework.

### 8.3. Unit test

Template nên tạo test mẫu có ý nghĩa và chạy được. Test không cần mô tả toàn bộ nghiệp vụ, nhưng phải chứng minh test runner, discovery pattern, fixture và script hoạt động.

### 8.4. Integration test

Nếu dự án phụ thuộc database, queue hoặc API, dùng service container hoặc môi trường ephemeral. Kiểm tra connection, migration, health endpoint và hành vi lỗi cơ bản. Không kết nối tới tài nguyên production.

### 8.5. Không để test luôn xanh giả tạo

Một template có thể tạo script `test` nhưng script chỉ in “TODO” rồi thoát với exit code 0. Test harness cần xác minh test runner thực sự phát hiện và chạy ít nhất một test mẫu, đồng thời có thể thử một test cố tình fail để xác nhận exit code được truyền đúng.

## 9. Build và đóng gói dự án sinh ra

Build test xác minh source có thể chuyển thành đầu ra được dùng bởi pipeline và runtime.

Tùy loại template, các bước có thể gồm:

- Compile hoặc transpile source.
- Bundle frontend hoặc package library.
- Build container image.
- Validate Helm chart hoặc Kubernetes manifest.
- Validate IaC plan ở chế độ an toàn.
- Tạo artifact với tên, version và metadata đúng.
- Kiểm tra output directory và file cần thiết.
- Kiểm tra build không đọc secret hoặc file ngoài workspace ngoài dự kiến.

### 9.1. Build trong runner sạch

Sử dụng runner tương tự môi trường CI thật: cùng hệ điều hành, runtime version, toolchain và quyền. Nếu developer có thể build trên Windows/macOS nhưng CI chạy Linux, cần kiểm tra khác biệt path, permission và line ending.

### 9.2. Container build

Với template tạo container, chạy build image và kiểm tra:

- Dockerfile/Containerfile tham chiếu đúng path.
- Build context không chứa `.git`, cache hoặc secret ngoài dự kiến.
- Base image được pin theo version/digest theo policy.
- User runtime không chạy root nếu không cần.
- Image có healthcheck hoặc cơ chế readiness phù hợp.
- Image size và package inventory nằm trong giới hạn hợp lý.
- Build không cần credential production.

### 9.3. Artifact contract

Xác minh artifact được tạo có loại, tên, version, digest và metadata theo quy ước. Nếu pipeline template dự kiến publish image hoặc package, test có thể publish vào repository thử nghiệm rồi pull lại bằng digest để kiểm tra tính toàn vẹn.

## 10. Kiểm tra pipeline được sinh ra

Template thường tạo CI workflow hoặc pipeline config. Cần xác minh file pipeline hợp lệ và có thể chạy trong môi trường thử nghiệm.

Kiểm tra:

- YAML/JSON syntax và schema của pipeline.
- Trigger đúng branch/event.
- Job dependency và artifact handoff chính xác.
- Script được tham chiếu có tồn tại và executable khi cần.
- Permission token ở mức tối thiểu.
- Secret được lấy từ secret manager hoặc workload identity.
- Không chạy deploy production từ pull request không tin cậy.
- Build/test/scan là prerequisite của publish/deploy.
- Artifact được định danh bằng version/digest.
- Cache key và artifact retention có quy tắc.
- Failure của step quan trọng làm pipeline thất bại.

### 10.1. Pipeline simulation

Nếu nền tảng CI hỗ trợ validation hoặc local runner, chạy pipeline với fixture repository. Khi không thể chạy toàn bộ provider integration, có thể kiểm tra schema và các step bằng mock; nhưng vẫn cần ít nhất một integration test với runner thật cho template quan trọng.

### 10.2. Quyền của workflow

Test cần xác minh workflow chỉ có quyền cần thiết: đọc source, ghi artifact vào repository tương ứng và deploy vào môi trường được phép. Không cấp quyền admin toàn tổ chức cho pipeline chỉ để test pass.

### 10.3. Kiểm tra đường đi thất bại

Chèn lỗi có kiểm soát ở một step quan trọng để xác minh pipeline dừng, không publish artifact nửa chừng và không báo trạng thái thành công giả. Kiểm tra cleanup step vẫn chạy khi job thất bại.

## 11. Kiểm tra bảo mật và policy của dự án sinh ra

Template là nguồn tạo ra nhiều repository; một cấu hình yếu có thể nhân rộng trên toàn tổ chức. Security checks cần chạy trên output thực tế.

Các kiểm tra thường gồm:

- Secret scanning trên source và generated files.
- Dependency vulnerability scan và license policy.
- Static analysis hoặc lint rule bảo mật.
- Container image scan.
- IaC misconfiguration scan.
- Kiểm tra base image, action và module được pin theo policy.
- Xác minh owner, CODEOWNERS hoặc branch protection được tạo.
- Kiểm tra workflow permission và token scope.
- Kiểm tra không có endpoint, credential hoặc project production hard-code.
- Kiểm tra SBOM/provenance được tạo khi policy yêu cầu.

### 11.1. Dùng dữ liệu giả an toàn

Fixture không chứa secret thật. Nếu cần kiểm tra secret scanner, dùng chuỗi test được scanner nhận diện nhưng không có quyền xác thực. Xóa hoặc làm sạch artifact test sau khi hoàn tất.

### 11.2. Policy cần kiểm tra trên output đã render

Template source có thể trông an toàn nhưng biến đầu vào có thể tạo ra cấu hình không hợp lệ. Ví dụ, một lựa chọn region hoặc runtime có thể khiến manifest được sinh ra với policy khác. Kiểm tra output cuối cùng bằng cùng policy engine hoặc admission rule được dùng trong production.

## 12. Smoke test trong môi trường ephemeral

Với template tạo service có thể chạy, nên triển khai dự án vào môi trường tạm để xác minh hành vi cơ bản.

Smoke test có thể kiểm tra:

- Ứng dụng khởi động thành công.
- Readiness và liveness endpoint phản hồi đúng.
- Service có thể truy cập qua network policy dự kiến.
- Dependency test được kết nối bằng identity riêng.
- Một request hoặc message mẫu được xử lý.
- Log/metric/trace được phát ra với service ID và environment đúng.
- Deployment status và catalog record được cập nhật.
- Không có secret hoặc endpoint production được sử dụng.

### 12.1. Ephemeral environment

Môi trường test cần có tên duy nhất, owner, TTL và cleanup tự động. Tạo namespace, database hoặc queue tạm theo fixture; sau test, xóa tài nguyên và xác minh chúng đã được thu hồi.

### 12.2. Không để test phụ thuộc production

Không dùng database, registry hoặc secret production trong test. Dùng mock, sandbox hoặc account thử nghiệm riêng. Nếu cần kiểm tra tích hợp provider, giới hạn quota và quyền của execution identity.

### 12.3. Test teardown

Teardown là một phần của test. Nếu test thất bại giữa chừng, cleanup vẫn cần chạy và ghi nhận tài nguyên còn sót. Một test pass nhưng để lại database hoặc load balancer không owner là test chưa hoàn tất.

## 13. Kiểm tra khả năng tái lập

Dự án sinh ra cần có khả năng build lại với cùng source và dependency lock trong điều kiện đã định nghĩa.

Kiểm tra:

- Runtime và toolchain version được pin hoặc constraint rõ.
- Dependency lockfile được commit khi cần.
- Build không phụ thuộc timestamp hoặc file ngoài workspace không khai báo.
- Artifact digest có thể được ghi nhận.
- Hai lần build độc lập cho kết quả tương đương theo tiêu chí đã chọn.
- Environment variables và build arguments được tài liệu hóa.
- Generated metadata không làm thay đổi nội dung ngoài dự kiến.

Không phải mọi build đều bit-for-bit reproducible, nhất là khi có timestamp hoặc compiler metadata. Nếu không thể đạt bit reproducibility, định nghĩa rõ mức tương đương cần kiểm tra: cùng source, dependency, package inventory, config và hành vi.

## 14. Ma trận tương thích và phạm vi test

Template có thể hỗ trợ nhiều runtime, region, database, CI runner hoặc deployment target. Cần xác định ma trận hỗ trợ và kiểm thử theo rủi ro.

| Chiều | Ví dụ giá trị | Kiểm thử cần có |
|---|---|---|
| Runtime | Node.js 22, Python 3.12 | Install, lint, test và build |
| OS/runner | Linux, Windows khi hỗ trợ | Path, permission, line ending và toolchain |
| Database | PostgreSQL, không database | Migration, connection config và nhánh conditional |
| Deployment target | Kubernetes, managed platform | Manifest validation và smoke test |
| Environment | Development, staging, production | Policy, secret source, resource sizing và approval |
| Architecture | amd64, arm64 nếu hỗ trợ | Container build và runtime compatibility |
| Template version | Current, supported previous | Render/build và migration compatibility |

Không cần chạy mọi tổ hợp ở mọi commit nếu chi phí quá lớn. Có thể phân tầng:

- Pull request: schema, render fixtures chính, static checks và build nhanh.
- Main branch: ma trận runtime/option quan trọng và security checks đầy đủ.
- Nightly: tổ hợp rộng hơn, cold-cache, ephemeral integration và compatibility.
- Release candidate: end-to-end golden path trên môi trường gần production.

## 15. Kiểm thử nâng cấp template và tính tương thích

Template được cập nhật theo thời gian. Cần kiểm tra cả việc tạo dự án mới lẫn tác động của version mới tới người dùng hiện hữu.

Các trường hợp cần kiểm tra:

- Version mới render dự án mới thành công.
- Giá trị mặc định và schema input không thay đổi ngoài dự kiến.
- File hoặc script bị đổi tên có migration note.
- Template version cũ còn được hỗ trợ theo policy.
- Repository đã tạo không bị sửa ngầm khi template source thay đổi.
- Migration script có thể chạy trên fixture repository cũ.
- Pipeline mới tương thích với runtime và artifact format được hỗ trợ.
- Template deprecated có thông báo và đường chuyển đổi.

### 15.1. Không đồng nhất update template với update repository

Sau khi scaffold, repository thuộc quyền sở hữu của team. Template source thay đổi không tự động thay đổi các repository đã tạo. Nếu cần cập nhật consumer, phải có workflow migration riêng, diff rõ ràng và review của owner.

### 15.2. Migration test

Giữ một số fixture repository được tạo từ version cũ. Chạy migration script trên bản sao, sau đó kiểm tra diff, lint, test và build. Test cả trường hợp repository đã có tùy chỉnh để phát hiện migration ghi đè nội dung của developer.

## 16. Kiến trúc pipeline kiểm thử template

Một pipeline tham khảo:

```mermaid
flowchart TD
    A[Template change] --> B[Validate metadata và schema]
    B --> C[Render fixtures]
    C --> D[Validate generated files]
    D --> E[Install dependencies]
    E --> F[Lint và type check]
    F --> G[Unit và integration tests]
    G --> H[Build và package]
    H --> I[Security và policy scans]
    I --> J[Ephemeral deploy và smoke test]
    J --> K[Verify catalog và cleanup]
    K --> L[Publish template version]
    B -->|Fail| X[Report failure]
    C -->|Fail| X
    D -->|Fail| X
    E -->|Fail| X
    F -->|Fail| X
    G -->|Fail| X
    H -->|Fail| X
    I -->|Fail| X
    J -->|Fail| X
    K -->|Fail| X
```

Pipeline cần dừng trước publish nếu bước bắt buộc thất bại. Nếu smoke test chỉ chạy nightly, release policy cần ghi rõ mức kiểm tra nào là prerequisite để publish template.

### 16.1. Tách nhanh và sâu

Render và build cơ bản nên đủ nhanh để chạy ở pull request. Test tích hợp provider có thể chạy ở nhánh chính hoặc nightly nếu tốn thời gian và tài nguyên. Dù phân tầng, release candidate vẫn cần một đường kiểm thử end-to-end trước khi được đánh dấu approved.

### 16.2. Artifact kiểm thử

Giữ test report, build log, generated project archive, artifact digest và template version. Không giữ secret hoặc dữ liệu nhạy cảm trong artifact report. Các bằng chứng này giúp xác định version template nào đã vượt qua bộ kiểm thử nào.

## 17. Ví dụ: kiểm thử template `service-api`

Giả sử IDP cung cấp template tạo `invoice-api` cho team Finance. Template tạo TypeScript service, pipeline, Dockerfile, manifest Kubernetes, health endpoint và metadata catalog.

**Render.** Test dùng fixture `invoice-api`, owner `team-finance`, runtime Node.js 22 và database PostgreSQL. Engine tạo repository mới trong workspace tạm.

**Validate.** Harness kiểm tra `package.json`, lockfile, source entrypoint, test folder, Dockerfile, workflow, deployment manifest, README và `service.yaml`. Kiểm tra không còn placeholder và service ID/owner khớp fixture.

**Install và test.** Runner sạch cài dependency theo lockfile, chạy lint, type check và unit test. Integration test khởi động PostgreSQL tạm, chạy migration và kiểm tra repository layer.

**Build.** Pipeline build application và container image. Image scan kiểm tra dependency/base image, đồng thời kiểm tra image không chứa secret và không chạy bằng root nếu policy không cho phép.

**Pipeline validation.** CI workflow được validate và chạy với quyền thử nghiệm. Publish chỉ được phép vào registry sandbox; token có scope repository riêng.

**Smoke deploy.** Image được deploy vào namespace ephemeral. Harness chờ readiness, gọi health endpoint, thực hiện một request mẫu và kiểm tra log/metric có service ID đúng.

**Catalog và cleanup.** Test xác minh catalog record được tạo với owner, environment và artifact digest. Sau đó teardown namespace, database và repository sandbox nếu phù hợp; kiểm tra không còn resource tạm.

**Kết quả.** Template chỉ được xem là đạt khi dự án sinh ra vượt qua các bước bắt buộc và cleanup được xác minh. Việc render thành công một mình không đủ để publish version mới.

## 18. Ví dụ lệnh kiểm thử dự án sinh ra

Các lệnh sau minh họa một dự án Node.js đã được render. Tên script và package manager cần khớp với template thực tế.

```bash
# Chạy trong thư mục dự án sinh ra
node --version
npm ci
npm run lint
npm run typecheck
npm test -- --runInBand
npm run build
```

Nếu template tạo container image:

```bash
docker build --pull -t invoice-api:template-test .
docker image inspect invoice-api:template-test
```

Nếu template tạo Helm chart:

```bash
helm lint ./deploy/chart
helm template invoice-api ./deploy/chart \
  --namespace template-test \
  --values ./deploy/chart/values-test.yaml
```

Các lệnh trên là ví dụ cho một hệ sinh thái cụ thể. Không nên thêm lệnh không được dự án sinh ra hỗ trợ. Test harness cần đọc contract hoặc manifest template để biết lệnh nào phải chạy.

## 19. Đánh giá kết quả build và báo lỗi

Build result không nên chỉ là pass/fail tổng quát. Cần lưu từng stage, exit code, thời gian và bằng chứng liên quan.

Một test report nên ghi:

- Template ID và version.
- Fixture ID và giá trị option không nhạy cảm.
- Generated project ID hoặc repository URL sandbox.
- Runtime, OS và toolchain version.
- Commit SHA của template source.
- Stage name, start/end time và exit code.
- Test count, pass/fail/skip nếu có.
- Artifact type, version và digest nếu build thành công.
- Security findings và policy decision.
- Smoke test result và deployment reference.
- Cleanup result và tài nguyên còn sót nếu có.

### 19.1. Phân loại lỗi

| Loại lỗi | Ví dụ | Owner xử lý thường gặp |
|---|---|---|
| Render failure | Biến không được thay thế hoặc template syntax sai | Template maintainer |
| Project validation failure | Thiếu file hoặc metadata sai | Template maintainer / platform team |
| Dependency failure | Lockfile lệch hoặc package không tồn tại | Service template owner |
| Build/test failure | Code mẫu không compile hoặc test không chạy | Template maintainer / language owner |
| Pipeline failure | Workflow syntax hoặc permission sai | CI/platform owner |
| Security failure | Secret, vulnerable dependency hoặc policy violation | Security và template owner |
| Runtime failure | Container không ready hoặc health check sai | Runtime/platform owner |
| Cleanup failure | Namespace hoặc resource tạm còn tồn tại | Test infrastructure owner |

### 19.2. Giữ log có thể chẩn đoán

Log cần chỉ ra command và stage thất bại, nhưng phải che token, password và thông tin nhạy cảm. Không in toàn bộ environment variables hoặc secret store response khi test fail.

### 19.3. Phân biệt lỗi template và lỗi hạ tầng test

Provider sandbox có thể bị gián đoạn. Pipeline nên phân biệt test assertion thất bại với lỗi môi trường, timeout provider hoặc quota test. Có thể retry lỗi hạ tầng có kiểm soát; không retry vô hạn một lỗi build xác định.

## 20. Quản lý tài nguyên và dữ liệu thử nghiệm

Kiểm thử end-to-end có thể tạo repository, image, namespace, database, IP hoặc log. Cần giới hạn tác động và bảo đảm cleanup.

- Dùng account/project/cluster sandbox.
- Gắn test run ID, owner và TTL cho resource.
- Đặt quota và budget cho test workload.
- Không dùng dữ liệu production.
- Tách credential test khỏi credential deploy thật.
- Cleanup trong `finally` hoặc cơ chế teardown tương đương.
- Chạy janitor để tìm resource hết TTL hoặc orphan.
- Ghi audit cho tạo và xóa resource.
- Xác minh resource đã bị xóa hoặc chuyển về trạng thái expected.
- Giữ report nhưng xóa payload/secret không cần thiết.

Nếu teardown thất bại, pipeline cần đánh dấu cleanup failure và tạo cảnh báo cho owner. Không được coi test là hoàn tất chỉ vì build đã pass.

## 21. Đo lường chất lượng kiểm thử template

Các chỉ số nên phản ánh cả chất lượng template và độ tin cậy của bộ kiểm thử.

| Chỉ số | Ý nghĩa |
|---|---|
| Template render success rate | Tỷ lệ fixture render thành công |
| Generated project build success rate | Tỷ lệ dự án sinh ra build thành công |
| Test pass rate by fixture | Nhánh cấu hình nào thường thất bại |
| First-build success rate | Tỷ lệ dự án mới build thành công ngay lần đầu |
| Time to validate template | Thời gian kiểm thử một version template |
| Security policy pass rate | Tỷ lệ output đạt các policy bắt buộc |
| Smoke test success rate | Tỷ lệ dự án triển khai thử đạt readiness và health check |
| Cleanup success rate | Tỷ lệ resource test được thu hồi đúng |
| Flaky test rate | Tỷ lệ test không ổn định giữa các lần chạy |
| Template regression count | Số lỗi được phát hiện sau khi phát hành template |
| Fixture coverage | Mức bao phủ biến và nhánh điều kiện quan trọng |
| Reproducible build rate | Tỷ lệ build đạt tiêu chí tái lập đã định nghĩa |

First-build success rate là chỉ số hữu ích cho trải nghiệm developer. Nếu template thường render thành công nhưng dự án mới build thất bại, golden path chưa thực sự giúp người dùng bắt đầu nhanh.

## 22. Những sai lầm thường gặp

**Chỉ test template source.** File đầu ra có thể sai sau khi render. Hãy tạo dự án thực và kiểm tra output.

**Chỉ dùng snapshot.** Snapshot không chứng minh dependency hoặc build hoạt động. Hãy kết hợp assertion với install, test và build.

**Chỉ test một fixture mặc định.** Nhánh tùy chọn có thể hỏng. Hãy bao phủ các lựa chọn và tổ hợp rủi ro.

**Build trên workspace đã có cache.** Dự án có thể dựa vào dependency cũ. Hãy test trong runner sạch và có cold-cache run.

**Script test không chạy test thật.** Pipeline xanh giả tạo. Hãy xác minh test runner phát hiện và thực thi test.

**Bỏ qua pipeline được sinh.** Source build được nhưng CI không chạy. Hãy validate và chạy workflow với quyền thử nghiệm.

**Dùng credential production trong test.** Một lỗi có thể ảnh hưởng môi trường thật. Hãy dùng sandbox và identity riêng.

**Không test output security.** Template source có vẻ an toàn nhưng output chứa secret hoặc permission rộng. Hãy scan và policy-check dự án sinh ra.

**Bỏ qua teardown.** Tài nguyên thử nghiệm tiếp tục tiêu thụ chi phí. Hãy xem cleanup là một assertion bắt buộc.

**Không giữ template version và fixture ID.** Khó tái hiện lỗi. Hãy gắn kết quả test với commit, version và fixture.

**Coi template mới tự cập nhật repository cũ.** Repository đã sinh ra thuộc team. Hãy có migration test và quy trình nâng cấp riêng.

## 23. Danh sách kiểm tra thiết kế

- [ ] Template có metadata, owner, version và schema input rõ.
- [ ] Fixture bao phủ default, nhánh tùy chọn, giá trị biên và input sai.
- [ ] Dự án được render vào workspace mới, cô lập.
- [ ] File bắt buộc, placeholder, path và metadata được xác minh.
- [ ] Secret scanning chạy trên toàn bộ output.
- [ ] Dependency install chạy trong runner sạch.
- [ ] Lockfile và runtime version được kiểm tra.
- [ ] Lint, type check và unit test thực sự được thực thi.
- [ ] Integration test dùng dependency sandbox/ephemeral khi cần.
- [ ] Build và package tạo artifact đúng contract.
- [ ] Container/IaC/manifest được validate theo policy.
- [ ] Pipeline được kiểm tra syntax, permission và failure behavior.
- [ ] Smoke test chạy với resource và credential thử nghiệm.
- [ ] Dashboard/catalog/metadata được kiểm tra nếu template tạo chúng.
- [ ] Tài nguyên test có owner, TTL, quota và cleanup.
- [ ] Cleanup được xác minh cả khi test thất bại.
- [ ] Kết quả gắn với template version, fixture và toolchain.
- [ ] Có test compatibility/migration cho version được hỗ trợ.
- [ ] Release template yêu cầu các gate bắt buộc đạt.

## 24. Bài tập áp dụng

Chọn một template tạo API hoặc worker trong IDP. Xác định hợp đồng đầu ra gồm file, metadata, dependency, pipeline, artifact và policy. Thiết kế ít nhất ba fixture: mặc định, có tùy chọn bổ sung và giá trị biên. Với mỗi fixture, mô tả assertion sau render và các lệnh cần chạy trong runner sạch.

Tiếp theo, thiết kế pipeline kiểm thử gồm render, validate, install, lint, test, build, security scan và smoke deploy. Xác định bước nào chạy trên pull request, main branch và nightly. Mô phỏng một lỗi pipeline, một lỗi build và một lỗi cleanup; chỉ ra report cần ghi gì và cách phân biệt lỗi template với lỗi hạ tầng test. Cuối cùng, đề xuất ba chỉ số đánh giá chất lượng template từ góc nhìn developer.

## Kết luận

Template chỉ thực sự đáng tin khi dự án được sinh ra có thể sử dụng trong điều kiện gần với môi trường developer và CI thực tế. IDP cần render fixture đại diện, xác minh file và metadata, cài dependency trong runner sạch, chạy lint/test/build, kiểm tra security và pipeline, rồi smoke test cùng cleanup khi phù hợp. Khi kết quả được gắn với template version, fixture, toolchain và artifact digest, đội nền tảng có bằng chứng để phát hành template an toàn và giúp nhóm phát triển bắt đầu dịch vụ với ít lỗi hơn.
