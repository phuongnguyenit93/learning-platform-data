# Tích hợp SAST, quét phụ thuộc và phát hiện bí mật theo khả năng nền tảng

Một pipeline CI/CD có thể build và kiểm thử thành công nhưng vẫn đưa mã nguồn dễ bị khai thác, thư viện có lỗ hổng hoặc thông tin xác thực vào repository. Kiểm tra chuỗi cung ứng phần mềm cần nhiều lớp quét vì mỗi lớp nhìn vào một loại rủi ro khác nhau: SAST phân tích mã nguồn do nhóm phát triển viết, Dependency Scanning kiểm tra thư viện và package bên ngoài, còn Secret Detection tìm token, mật khẩu hoặc khóa bị commit nhầm.

GitLab cung cấp các CI/CD template để thêm những job bảo mật này vào pipeline. Mức tích hợp phụ thuộc phiên bản GitLab, tier bản quyền, loại ngôn ngữ, cấu trúc dependency và cách project chạy pipeline. Một job quét hoàn tất thành công chỉ cho biết công cụ đã chạy; nó không chứng minh mã nguồn không có lỗ hổng và cũng không mặc nhiên chặn merge.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Trong chương Kiểm tra chuỗi cung ứng, người học sẽ tích hợp SAST, Dependency Scanning và Secret Detection theo khả năng nền tảng, đọc các báo cáo bảo mật, kiểm soát false positive, xử lý secret đã lộ và thiết kế điều kiện chặn phát hành phù hợp.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt mục tiêu và phạm vi của SAST, Dependency Scanning và Secret Detection.
- Thêm các GitLab security template vào .gitlab-ci.yml.
- Xác định điều kiện về GitLab version, tier, runner và file đầu vào của từng scanner.
- Hiểu vai trò của lockfile, dependency graph và CycloneDX SBOM.
- Đọc báo cáo bảo mật dưới dạng job artifact và trên giao diện GitLab khi tier hỗ trợ.
- Phân biệt trạng thái job với mức độ nghiêm trọng của security finding.
- Đưa security scan vào merge request pipeline và tránh pipeline trùng lặp.
- Quản lý exclusions, false positives và lịch sử quét bí mật.
- Xử lý đúng khi phát hiện token hoặc khóa đã bị commit.
- Thiết kế chính sách phê duyệt hoặc quality gate mà không bỏ qua phát hiện quan trọng.

## Ba lớp kiểm tra bổ sung cho nhau

SAST, Dependency Scanning và Secret Detection không thay thế nhau. Mỗi công cụ phân tích một nguồn dữ liệu và phát hiện một nhóm vấn đề riêng.

| Lớp kiểm tra | Dữ liệu đầu vào | Vấn đề có thể phát hiện | Ví dụ |
|---|---|---|---|
| SAST (Static Application Security Testing) | Source code và cấu trúc project | Lỗi bảo mật trong cách viết hoặc sử dụng API | SQL injection, command injection, path traversal, insecure deserialization |
| Dependency Scanning | Lockfile, dependency graph hoặc manifest được hỗ trợ | Package có lỗ hổng đã biết hoặc thành phần rủi ro | Một phiên bản thư viện HTTP có CVE; package bắc cầu kéo theo phiên bản dễ bị khai thác |
| Secret Detection | Nội dung file, commit và diff được scanner hỗ trợ | Bí mật bị đưa vào repository | Personal access token, cloud key, private key, password hoặc webhook token |

## Khả năng theo GitLab tier

Khả năng chạy scanner và khả năng quản lý finding trên giao diện là hai việc khác nhau. Ma trận dưới đây tóm tắt tài liệu GitLab hiện hành; cần đối chiếu lại với phiên bản instance, license và cấu hình Self-Managed/Dedicated trước khi thiết kế policy:

| Khả năng | Free | Premium | Ultimate |
|---|---:|---:|---:|
| SAST cơ bản bằng analyzer mã nguồn mở và tải JSON report | Có | Có | Có |
| GitLab Advanced SAST và phân tích sâu xuyên file/hàm | Không | Không | Có |
| SAST findings trong merge request và Vulnerability Management | Không | Không | Có |
| Dependency Scanning theo SBOM của GitLab | Không | Không | Có |
| Pipeline Secret Detection job và JSON report | Có | Có | Có |
| Secret Detection findings trong merge request, vulnerability report và approval workflow | Không | Không | Có |
| Secret Push Protection | Không | Không | Có |

Nếu tier chỉ cho phép tạo report, nhóm vẫn có thể tải artifact và xử lý bằng công cụ riêng. Không được giả định tính năng hiển thị finding, approval policy hoặc dashboard sẽ xuất hiện ở mọi tier.

Sơ đồ luồng tích hợp:

~~~mermaid
flowchart TD
    A[Commit hoặc Merge Request] --> B[GitLab CI pipeline]
    B --> C[SAST: phân tích source]
    B --> D[Dependency Scanning: phân tích dependency]
    B --> E[Secret Detection: tìm bí mật]
    C --> F[Security reports]
    D --> F
    E --> F
    F --> G[Review findings và xử lý]
    G --> H{Đạt chính sách phát hành?}
    H -->|Có| I[Merge hoặc deploy]
    H -->|Không| J[Sửa lỗi, cập nhật dependency hoặc thu hồi secret]
    J --> A
~~~

Kết quả của ba scanner cần được xem cùng nhau. Ví dụ, SAST có thể phát hiện code gọi một API nguy hiểm, Dependency Scanning tìm thư viện chứa implementation dễ bị khai thác, còn Secret Detection phát hiện token dùng để truy cập hệ thống bên ngoài. Một vấn đề có thể cần phối hợp cả ba lớp để đánh giá mức độ rủi ro thực tế.

## SAST: phân tích tĩnh mã nguồn

SAST kiểm tra source code mà không cần chạy ứng dụng như một người dùng cuối. Analyzer tìm các pattern, luồng dữ liệu và cách gọi API có thể dẫn đến lỗ hổng. Một số analyzer cần source code thuần; một số analyzer cần bytecode, dependency hoặc kết quả build để phân tích sâu hơn.

Ví dụ vấn đề SAST có thể phát hiện:

- Dữ liệu do người dùng kiểm soát được nối trực tiếp vào câu SQL.
- Tham số chưa được kiểm tra được truyền vào shell command.
- Đường dẫn file được tạo từ input mà không kiểm soát traversal.
- Mật khẩu hoặc thuật toán mã hóa yếu được sử dụng trong code.
- Dữ liệu không tin cậy được deserialize mà không có kiểm soát.
- API hoặc thư viện được dùng theo cách không an toàn.

### Bật SAST bằng template

GitLab cung cấp template SAST:

~~~yaml
include:
  - template: Jobs/SAST.gitlab-ci.yml
~~~

Khi pipeline chạy, template thêm các job analyzer phù hợp với ngôn ngữ và cấu trúc repository. Các job SAST thường nằm trong stage test. Nếu project định nghĩa danh sách stages riêng, cần bảo đảm stage test tồn tại hoặc cấu hình stage tương thích với template.

Ví dụ tích hợp vào pipeline có các bước kiểm tra, build và deploy:

~~~yaml
stages:
  - validate
  - build
  - test
  - deploy

include:
  - template: Jobs/SAST.gitlab-ci.yml

validate:
  stage: validate
  script:
    - ./ci/validate.sh

build:
  stage: build
  script:
    - ./ci/build.sh

unit_test:
  stage: test
  script:
    - ./ci/test.sh

deploy:
  stage: deploy
  script:
    - ./ci/deploy.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
~~~

Ví dụ cho thấy cách thêm template vào cấu hình hiện có; không nên sao chép một file stages mới vào project nếu project đã có quy ước stage riêng. Hãy hợp nhất danh sách stage và kiểm tra cấu hình đã merge từ các include.

### Analyzer và phạm vi ngôn ngữ

SAST template có thể chọn analyzer theo ngôn ngữ hoặc framework phát hiện được. Khả năng hỗ trợ không giống nhau giữa các analyzer và phiên bản GitLab. Trước khi coi kết quả là đầy đủ, hãy xác nhận:

- Ngôn ngữ và framework của repository có nằm trong danh sách hỗ trợ.
- Analyzer có cần build artifact, bytecode hoặc dependency cache không.
- Các thư mục source chính không bị loại khỏi phạm vi quét.
- Runner có thể tải image analyzer và truy cập dependency cần thiết.
- Job thực sự chạy trong loại pipeline mà nhóm muốn kiểm tra.

SAST tiêu chuẩn dùng các analyzer mã nguồn mở có thể được sử dụng ở nhiều tier. GitLab Advanced SAST với khả năng phân tích sâu hơn, chẳng hạn phân tích xuyên file và xuyên hàm, là tính năng thuộc Ultimate. Các tính năng quản lý lỗ hổng và hiển thị finding trong merge request cũng phụ thuộc tier. Cần kiểm tra ma trận tính năng của phiên bản GitLab đang vận hành.

### Tùy chỉnh đường dẫn và quy tắc

Có thể loại các thư mục không chứa source cần quét bằng biến cấu hình, ví dụ:

~~~yaml
include:
  - template: Jobs/SAST.gitlab-ci.yml

variables:
  SAST_EXCLUDED_PATHS: "spec,test,tests,tmp"
~~~

Chỉ loại những đường dẫn thực sự không cần phân tích. Nếu loại cả thư mục source hoặc cấu hình bảo mật quan trọng, pipeline có thể xanh nhưng bỏ sót vấn đề. Thay đổi exclusions hoặc ruleset nên được review trong merge request và có người chịu trách nhiệm phê duyệt.

Một số project cần precompile trước khi chạy analyzer. Trong trường hợp đó, kiểm tra tài liệu analyzer tương ứng để truyền bytecode hoặc dependency dưới dạng artifacts. Không giả định mọi analyzer đều tự build ứng dụng theo cùng một cách.

## Dependency Scanning: kiểm tra thư viện và package

Phần lớn ứng dụng phụ thuộc vào package do bên thứ ba phát hành. Một package có thể chứa lỗ hổng đã được công bố, dù code của project không trực tiếp viết phần đó. Dependency Scanning so sánh các thành phần được sử dụng với cơ sở dữ liệu advisory để tìm phiên bản có vấn đề.

Scanner có thể phát hiện:

- Dependency trực tiếp do project khai báo.
- Dependency bắc cầu được package khác kéo vào.
- Phiên bản package có CVE hoặc advisory bảo mật đã biết.
- Thành phần có rủi ro cần nâng cấp hoặc thay thế.

### Lockfile và dependency graph

Lockfile ghi lại phiên bản dependency được giải quyết cụ thể. Ví dụ:

| Hệ sinh thái | File thường gặp |
|---|---|
| JavaScript/npm | package-lock.json |
| JavaScript/pnpm | pnpm-lock.yaml |
| JavaScript/Yarn | yarn.lock |
| Python/Poetry | poetry.lock |
| Python/pip | requirements.txt dạng lock |
| Java/Maven | pom.xml cùng dependency resolution hoặc graph phù hợp |
| Java/Gradle | build.gradle, build.gradle.kts hoặc dependency graph export |
| Go | go.mod và graph được tạo bằng go mod graph khi cần |
| Rust | Cargo.lock |
| PHP/Composer | composer.lock |

Danh sách hỗ trợ thay đổi theo GitLab version và analyzer. Không giả định mọi file manifest đều đủ để xác định chính xác dependency đã cài. Lockfile hoặc dependency graph được tạo từ môi trường build thực tế thường phản ánh phiên bản resolved và dependency bắc cầu chính xác hơn.

Nếu repository không có file đầu vào được hỗ trợ, scanner có thể không tạo báo cáo dù job hoàn tất thành công. Đọc log để xác nhận có lockfile hoặc dependency graph được phát hiện. Một thông báo không tìm thấy file phù hợp không có nghĩa project không có dependency dễ bị tấn công.

### Bật Dependency Scanning theo SBOM

Với cấu hình GitLab hiện hành, hướng triển khai được khuyến nghị là Dependency Scanning dựa trên CycloneDX SBOM và template v2:

~~~yaml
include:
  - template: Jobs/Dependency-Scanning.v2.gitlab-ci.yml
~~~

Template v2 sử dụng analyzer mới để phát hiện thành phần từ lockfile hoặc dependency graph, tạo SBOM CycloneDX và tạo báo cáo dependency scanning. Khả năng sử dụng phụ thuộc phiên bản GitLab, tier và cấu hình instance. Trên instance cũ, template v2 hoặc API xử lý SBOM có thể chưa sẵn sàng; template legacy có thể vẫn chạy analyzer Gemnasium cũ. Việc đổi template không phải lúc nào cũng được thực hiện tự động.

Dependency Scanning tích hợp theo SBOM là tính năng GitLab Ultimate. Nếu project không có tier hoặc phiên bản hỗ trợ, nhóm có thể chạy công cụ kiểm tra dependency bên ngoài trong CI, lưu SBOM và báo cáo JSON làm artifacts. Tuy nhiên, không được mặc định các báo cáo đó sẽ xuất hiện trong Vulnerability Management hoặc merge request widget của GitLab nếu nền tảng không hỗ trợ tích hợp tương ứng.

### SBOM và báo cáo dependency

SBOM (Software Bill of Materials) là danh mục các thành phần phần mềm có trong sản phẩm. CycloneDX là một định dạng SBOM được GitLab sử dụng cho luồng Dependency Scanning mới.

Với template v2, analyzer có thể tạo:

- File SBOM CycloneDX cho mỗi lockfile hoặc dependency graph được phát hiện, thường có tên theo dạng gl-sbom-<package-type>-<package-manager>.cdx.json.
- Báo cáo lỗ hổng dependency tổng hợp có tên gl-dependency-scanning-report.json.

Các file này được upload dưới dạng job artifacts và báo cáo tương ứng để GitLab xử lý. SBOM cho biết thành phần nào có trong sản phẩm; dependency scanning report ghi nhận các finding được đối chiếu với advisory. Hai loại dữ liệu bổ sung cho nhau.

Nếu analyzer không tìm thấy file được hỗ trợ, job có thể kết thúc thành công kèm cảnh báo và không tạo SBOM hoặc dependency report. Vì vậy, cần xác nhận artifacts thực sự được tạo thay vì chỉ dựa vào màu xanh của job.

### Tạo dependency graph trong build job

Một số hệ sinh thái cần lệnh của package manager để xuất graph. Ví dụ với Go:

~~~yaml
build:
  stage: build
  image: golang:1.24
  script:
    - go mod download
    - go mod graph > go.graph
    - go build ./...
  artifacts:
    paths:
      - go.graph
~~~

Job Dependency Scanning cần nhận được graph artifact trước khi chạy. Tên file và định dạng cần tuân theo hướng dẫn của analyzer cho hệ sinh thái tương ứng. Với project Maven, Gradle hoặc Python có build tùy biến, có thể cần job resolution riêng hoặc tạo dependency graph ngay trong build job để dùng đúng phiên bản runtime, plugin và cấu hình registry.

### Dependency resolution và private registry

Template mới có thể tạo job resolution để sinh lockfile hoặc dependency graph từ manifest được hỗ trợ. Các job này có thể chạy công cụ hệ sinh thái như Maven, Gradle hoặc pip. Những công cụ này có thể thực thi plugin hoặc mã cấu hình trong repository, vì vậy:

- Không cấp credentials production cho job resolution.
- Chỉ cung cấp quyền đọc tối thiểu tới private package registry.
- Không cho pipeline từ fork hoặc mã nguồn chưa tin cậy nhận credentials nhạy cảm.
- Dùng lockfile đã được kiểm tra và pin phiên bản dependency.
- Xác nhận job resolution dùng đúng JDK, Python, Gradle hoặc công cụ cần thiết.
- Kiểm tra output graph để bảo đảm nó phản ánh đúng dependency của build.

Nếu project dùng private registry, cấu hình CA và credentials theo cơ chế CI/CD variable hoặc secret manager. Không commit token vào package manager config hoặc artifact. Sau khi scan, kiểm tra xem analyzer đã nhận được graph từ đúng job và đúng commit.

## Secret Detection: phát hiện bí mật bị commit

Secret là dữ liệu dùng để xác thực hoặc cấp quyền, chẳng hạn API token, mật khẩu, SSH private key, cloud access key, signing key và webhook secret. Nếu secret bị commit vào repository, người có quyền đọc repository có thể dùng nó để truy cập hệ thống bên ngoài.

Secret Detection tìm các pattern có khả năng là bí mật trong nội dung repository và commit. Công cụ có thể phát hiện:

- Token của GitLab hoặc dịch vụ bên ngoài.
- Cloud access key và credential theo định dạng được hỗ trợ.
- Private key hoặc certificate có dữ liệu bí mật.
- Password hoặc token trong file cấu hình.
- Webhook, database hoặc service credential bị ghi vào source.

Scanner chỉ phát hiện loại secret và pattern mà nó biết. Secret tùy biến, mã hóa, chia nhỏ hoặc được tạo theo định dạng riêng có thể không bị nhận diện. Vì vậy, Secret Detection cần kết hợp quy trình quản lý secrets và kiểm soát quyền truy cập.

### Bật Pipeline Secret Detection

GitLab cung cấp template:

~~~yaml
include:
  - template: Jobs/Secret-Detection.gitlab-ci.yml
~~~

Template thêm job secret_detection để quét nội dung repository trong pipeline. Job tạo báo cáo JSON có tên gl-secret-detection-report.json. Báo cáo có thể được tải xuống làm artifact; tùy tier, GitLab xử lý findings để hiển thị trong merge request, pipeline security report, Vulnerability Report hoặc Security Dashboard.

Pipeline Secret Detection có thể dùng ở các tier Free, Premium và Ultimate để tạo job và báo cáo JSON. Các khả năng quản lý finding trong giao diện, approval workflow và security dashboard phụ thuộc tier; nhiều khả năng này thuộc Ultimate.

### Quét lịch sử repository

Khi lần đầu bật Secret Detection, nên thực hiện một lần historical scan để tìm bí mật đã tồn tại trong lịch sử commit. Có thể cấu hình job:

~~~yaml
include:
  - template: Jobs/Secret-Detection.gitlab-ci.yml

secret_detection:
  variables:
    SECRET_DETECTION_HISTORIC_SCAN: "true"
~~~

Historical scan có thể mất nhiều thời gian hơn do phải phân tích nhiều commit. Chạy nó trong pipeline được kiểm soát, theo dõi thời gian và số lượng finding. Sau khi hoàn tất lần quét lịch sử ban đầu, bỏ cấu hình này nếu mục tiêu tiếp theo chỉ là quét theo thay đổi thông thường.

Đừng giả định GIT_DEPTH tự quyết định phạm vi commit mà analyzer quét. GitLab Secret Detection có logic chọn commit theo loại pipeline, branch context và các biến cấu hình riêng của analyzer. Nếu cần giới hạn phạm vi lịch sử, dùng tùy chọn được tài liệu Secret Detection hỗ trợ.

### Secret Push Protection

Secret Push Protection hoạt động ở bước pre-receive khi người dùng push commit lên GitLab. Nếu phát hiện secret trong phần thay đổi được quét, GitLab có thể chặn push và hiển thị file, dòng và loại secret cần xử lý.

Khác biệt chính:

| Cơ chế | Thời điểm | Tác dụng |
|---|---|---|
| Secret Push Protection | Khi push lên GitLab | Chặn secret trước khi commit được chấp nhận vào repository |
| Pipeline Secret Detection | Sau khi pipeline chạy | Tạo finding và báo cáo để điều tra, xử lý |

Secret Push Protection là tính năng Ultimate và cần được bật theo cấu hình instance/project. Trên GitLab Self-Managed hoặc Dedicated, quản trị viên instance có thể cần đặt tính năng ở trạng thái Available hoặc Enforced trước khi project bật được. Cơ chế này quét diff được hỗ trợ; nó không phải bảo đảm mọi secret trong toàn bộ repository đều bị phát hiện.

Nếu tier hoặc phiên bản không có Push Protection, vẫn có thể dùng local pre-commit hook, scanner trong CI hoặc công cụ kiểm tra secret độc lập. Những lớp này giảm nguy cơ nhưng không thay thế việc quét repository sau khi commit.

## Kết hợp ba scanner trong một pipeline

Có thể tích hợp cả ba template trong cùng một cấu hình:

~~~yaml
stages:
  - validate
  - build
  - test
  - deploy

include:
  - template: Jobs/SAST.gitlab-ci.yml
  - template: Jobs/Dependency-Scanning.v2.gitlab-ci.yml
  - template: Jobs/Secret-Detection.gitlab-ci.yml

validate:
  stage: validate
  script:
    - ./ci/validate.sh

build:
  stage: build
  script:
    - ./ci/build.sh

unit_test:
  stage: test
  script:
    - ./ci/test.sh

deploy_production:
  stage: deploy
  script:
    - ./ci/deploy.sh
  rules:
    - if: '$CI_COMMIT_TAG'
      when: manual
    - when: never
  environment:
    name: production
~~~

Đây là ví dụ khung. Cần kiểm tra GitLab instance có hỗ trợ từng template hay không, đặc biệt Dependency-Scanning.v2. Các template có thể định nghĩa job và rules riêng; pipeline thực tế cần được validate bằng Pipeline Editor hoặc CI Lint trước khi merge.

Nếu project đã có danh sách stages riêng, giữ nguyên các stage cần thiết và bổ sung test nếu template yêu cầu. Không ghi đè job analyzer bằng cách khai báo lại cùng tên nếu chưa hiểu cấu hình gốc; GitLab merge cấu hình include theo quy tắc ưu tiên, nên một override thiếu key có thể làm mất biến, rule hoặc artifacts cần thiết.

## Chạy security scan trong merge request pipeline

Quét trong merge request giúp phát hiện rủi ro trước khi code được merge vào branch chính. Tuy nhiên, mặc định của các template không hoàn toàn giống nhau:

- SAST mặc định có thể chạy trong branch pipeline; để có kết quả ở merge request pipeline, cần cấu hình theo hướng dẫn MR pipeline của SAST.
- Dependency Scanning v2 có tùy chọn điều khiển MR pipeline; cần kiểm tra giá trị mặc định và tránh chạy lặp cùng lúc branch pipeline và MR pipeline.
- Secret Detection cần được cấu hình để quét đúng loại pipeline và commit range mong muốn.

Pipeline workflow có thể tránh tạo hai pipeline cho cùng một thay đổi:

~~~yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'
~~~

Đoạn workflow trên chỉ là mẫu chọn pipeline source. Nó không tự đảm bảo mọi security job đều chạy trong MR pipeline. Job rules của từng template vẫn cần được kiểm tra riêng. Nếu một template loại MR pipeline, thêm workflow rule cho MR không thể buộc job đó chạy.

Khi triển khai, kiểm tra pipeline graph trên một merge request thử nghiệm và xác nhận:

1. Cả ba scanner có xuất hiện khi cần hay không.
2. Job có nhận đúng source branch và target branch không.
3. Report được tạo và upload thành công.
4. Finding mới được so sánh đúng với baseline nếu GitLab tier hỗ trợ.
5. Không có hai pipeline giống nhau chạy đồng thời ngoài dự kiến.

## Đọc báo cáo và hiểu trạng thái job

Kết quả bảo mật xuất hiện ở hai lớp:

- **Job status:** công cụ có chạy xong hay gặp lỗi kỹ thuật.
- **Security findings:** scanner phát hiện vấn đề trong source, dependency hoặc secret.

Job thành công không có nghĩa là không có finding. Scanner có thể chạy hoàn tất, tạo report hợp lệ và ghi nhận một hoặc nhiều lỗ hổng. Ngược lại, job thất bại do Runner, network, image pull hoặc lỗi analyzer không chứng minh code an toàn; khi đó cần sửa lỗi quét và chạy lại.

Các report thường gặp:

| Scanner | Report/artifact | Nội dung |
|---|---|---|
| SAST | SAST JSON report, thường là gl-sast-report.json | Vulnerability trong source code |
| Dependency Scanning v2 | gl-dependency-scanning-report.json | Lỗ hổng trong dependency |
| Dependency Scanning v2 | gl-sbom-*.cdx.json | Danh mục component theo CycloneDX |
| Secret Detection | gl-secret-detection-report.json | Secret hoặc credential có khả năng bị lộ |

Template GitLab thường tự khai báo report artifacts. Không cần tạo một artifact report giả bằng cách đổi tên log. Nếu tự chạy scanner bên ngoài, cần xuất đúng định dạng report mà GitLab hỗ trợ và khai báo đúng loại report; một file JSON tùy ý không tự trở thành security report.

### Đánh giá finding

Khi xem finding, cần kiểm tra:

- Scanner và loại lỗ hổng.
- Severity và confidence nếu có.
- File, dòng hoặc package liên quan.
- Dependency trực tiếp hay bắc cầu.
- Phiên bản package bị ảnh hưởng và phiên bản đã sửa.
- Mã nguồn hoặc đường thực thi có thật sự dùng thành phần dễ bị khai thác không.
- Finding mới xuất hiện trong merge request hay đã tồn tại từ trước.
- Biện pháp khắc phục và khả năng gây ảnh hưởng tương thích.

Không chỉ sắp xếp theo severity. Một dependency có CVE nghiêm trọng nhưng không được sử dụng trong đường chạy có thể có mức rủi ro khác với lỗ hổng injection trên endpoint công khai. Ngược lại, không được bỏ qua finding chỉ vì chưa tái hiện được exploit.

## Thiết kế quality gate và approval

Các scanner không mặc nhiên áp dụng cùng một chính sách chặn pipeline. Tùy template, tier và cấu hình, security job có thể hoàn tất thành công dù có finding. Nếu muốn ngăn merge hoặc deploy khi có vấn đề nghiêm trọng, cần thiết kế chính sách riêng.

Các cách triển khai:

- Dùng merge request approval policy hoặc scan result policy nếu GitLab tier hỗ trợ.
- Yêu cầu phê duyệt khi merge request thêm finding mới ở severity đã chọn.
- Dùng pipeline execution policy hoặc scan execution policy để áp dụng scanner nhất quán cho nhiều project nếu tính năng được hỗ trợ.
- Tạo job gate riêng đọc report JSON, áp dụng ngưỡng và trả mã lỗi khi có finding cần chặn.
- Giữ deploy production ở protected branch/tag và protected environment.

Không nhầm việc đặt allow_failure thành false với việc tự động chặn lỗ hổng. allow_failure chỉ quyết định cách pipeline xử lý trạng thái job. Nếu analyzer chạy thành công và report chứa vulnerability nhưng job vẫn exit 0, allow_failure false không tự biến finding thành job failure. Quality gate phải đọc report hoặc dùng policy engine hỗ trợ.

Ví dụ mô hình gate:

~~~yaml
security_gate:
  stage: test
  needs:
    - job: sast
      artifacts: true
    - job: dependency-scanning
      artifacts: true
    - job: secret_detection
      artifacts: true
  script:
    - ./ci/evaluate-security-reports.sh
~~~

Tên job và artifacts phải khớp với template/phiên bản thực tế. Một số template tạo nhiều job SAST thay vì một job tên sast. Đây là ví dụ về cấu trúc phụ thuộc, không phải cấu hình có thể dán nguyên xi cho mọi project.

Gate cần có quy tắc minh bạch:

- Severity nào chặn merge hoặc deploy.
- Finding mới hay cả finding cũ đều được xét.
- Ai có quyền tạo exception.
- Exception có lý do, người phê duyệt và thời hạn hay không.
- Khi scanner lỗi hoặc không tạo report, pipeline xử lý theo fail-closed hay quy trình điều tra riêng.

Không bỏ qua toàn bộ security scan chỉ vì một analyzer có false positive. Hãy xử lý finding theo từng rule hoặc từng trường hợp với lý do và thời hạn rõ ràng.

## False positive và exclusions

Scanner có thể báo finding không khai thác được trong bối cảnh thực tế hoặc phát hiện một chuỗi trông giống secret nhưng không phải credential. Cũng có thể xuất hiện false negative nếu code, package hoặc secret nằm ngoài phạm vi quét.

Quy trình xử lý:

1. Xác định finding và vị trí cụ thể.
2. Kiểm tra rule, analyzer, package version hoặc pattern phát hiện.
3. Tái hiện hoặc xác minh bằng review code và thông tin từ nhà cung cấp.
4. Nếu là false positive, tạo exception theo cơ chế được hỗ trợ, ghi rõ lý do và người phê duyệt.
5. Nếu là true positive, tạo công việc khắc phục và xác định thời hạn.
6. Định kỳ rà soát exclusions và exception đã hết hạn.

Exclusions nên giới hạn ở thư mục test fixture, generated code hoặc file không cần quét đã được xác nhận. Không loại toàn bộ vendor, src hoặc thư mục chứa dependency chỉ để pipeline xanh. Với Secret Detection, tránh đưa đường dẫn chứa file cấu hình thật vào exclusion nếu file đó có thể chứa token.

## Xử lý khi phát hiện secret đã bị commit

Khi Secret Detection phát hiện credential, không chỉ xóa dòng đó trong commit mới. Secret đã được push có thể còn trong lịch sử Git, fork, clone, cache, artifact, log hoặc bản sao của người khác.

Quy trình phản ứng:

1. Xác định loại secret, chủ sở hữu, dịch vụ được bảo vệ và phạm vi quyền.
2. Thu hồi hoặc rotate credential ngay theo quy trình của dịch vụ cấp secret.
3. Kiểm tra log truy cập và hoạt động đáng ngờ từ thời điểm secret có thể đã bị lộ.
4. Thay thế bằng credential mới có scope tối thiểu và thời hạn phù hợp.
5. Loại secret khỏi source hiện tại và lịch sử Git theo quy trình được phê duyệt nếu cần.
6. Rà soát fork, mirror, artifact, cache và log có thể chứa bản sao.
7. Chạy lại Secret Detection và ghi nhận việc xử lý.
8. Thêm secret push protection, pre-commit hook hoặc secret manager để giảm khả năng tái diễn.

Xóa secret khỏi file hiện tại không làm credential cũ mất hiệu lực. Nếu chưa thu hồi credential, người đã sao chép giá trị vẫn có thể dùng nó. Với private key hoặc signing key, cần xem xét thay khóa, thu hồi certificate và cập nhật hệ thống phụ thuộc.

### Bảo vệ báo cáo Secret Detection

Báo cáo secret detection có thể chứa giá trị bí mật thô cùng thông tin file và dòng. Vì vậy:

- Hạn chế quyền tải artifacts của job.
- Không in report JSON ra job log.
- Không đưa report vào cache hoặc artifact công khai.
- Dùng expire_in phù hợp và tuân thủ yêu cầu điều tra/audit.
- Không gửi report đầy đủ qua kênh chat hoặc ticket công khai.
- Nếu phải chia sẻ, che giá trị secret và chỉ giữ metadata cần xử lý.

Đây là một trường hợp đặc biệt: artifact bảo mật có thể tự chứa dữ liệu cần bảo vệ. Hãy coi report như dữ liệu nhạy cảm, kể cả khi scanner được dùng để tìm dữ liệu nhạy cảm.

## Runner, network và vận hành analyzer

Security template thường dùng container image của analyzer. Runner cần tải được image và cung cấp tài nguyên để scan. Với GitLab Self-Managed hoặc môi trường offline:

- Kiểm tra Runner có thể truy cập registry chứa analyzer image.
- Nếu dùng registry mirror, cấu hình image prefix theo hướng dẫn của template.
- Bảo đảm CA certificate và proxy được cấu hình cho analyzer khi cần.
- Cấp CPU, memory và disk phù hợp với kích thước repository.
- Không chạy scanner trên Runner có quyền production nếu không cần.
- Không cho job quét mã nguồn không tin cậy truy cập Docker socket hoặc host filesystem.
- Giữ analyzer image được cập nhật theo chính sách bảo mật và kiểm thử thay đổi trước khi triển khai rộng.

Khi analyzer image không tải được, lỗi đó là lỗi hạ tầng pipeline. Không đánh dấu project sạch hoặc miễn kiểm tra chỉ vì scan job không khởi động.

## Theo dõi coverage và duy trì chuỗi cung ứng

Thêm template vào YAML mới chỉ là bước đầu. Nhóm cần theo dõi xem scanner có thật sự quét đúng project và có duy trì kết quả qua các lần phát hành hay không.

Các chỉ số hữu ích:

- Tỷ lệ pipeline có SAST, Dependency Scanning và Secret Detection chạy thành công.
- Tỷ lệ repository có lockfile hoặc dependency graph được hỗ trợ.
- Số finding mới theo severity và scanner.
- Thời gian trung bình từ khi phát hiện đến khi xử lý.
- Số exception/exclusion đang có hiệu lực.
- Số secret bị phát hiện và thời gian từ phát hiện đến thu hồi.
- Tỷ lệ deployment production có báo cáo scan tương ứng.
- Tỷ lệ job thất bại do lỗi analyzer, Runner hoặc registry.

Đối với monorepo, xác định đường dẫn chứa từng package và giới hạn độ sâu quét theo cấu trúc thật. Với repository nhiều ngôn ngữ, kiểm tra mỗi hệ sinh thái có lockfile phù hợp và không bị bỏ sót bởi giới hạn analyzer.

## Lỗi thường gặp và cách khắc phục

### Pipeline không có job SAST

Kiểm tra template include, ngôn ngữ có được hỗ trợ và rules có loại pipeline hiện tại không. Kiểm tra merged configuration để xác nhận template không bị include khác hoặc job override ghi đè.

### SAST chạy nhưng không có finding

Xác nhận analyzer đã quét đúng file source và ngôn ngữ. Kiểm tra exclusions, analyzer được bật và log nhận diện project. Không suy ra code an toàn chỉ từ một report rỗng.

### Dependency Scanning thành công nhưng không có SBOM

Kiểm tra lockfile, dependency graph và package manager có được hỗ trợ không. Nếu job chỉ in cảnh báo không tìm thấy file, tạo lockfile hoặc graph theo hướng dẫn cho hệ sinh thái.

### Dependency report không phản ánh dependency bắc cầu

Kiểm tra đầu vào có phải lockfile/graph đầy đủ hay chỉ là manifest. Tạo graph từ môi trường build thực tế và bảo đảm analyzer nhận được artifact đó.

### Template v2 không hoạt động trên instance

Kiểm tra GitLab version, tier và trạng thái hỗ trợ SBOM scanning. Nếu instance dùng cấu hình legacy, đọc migration guide và chuyển đổi theo từng project; không include đồng thời các template dependency scanning xung đột.

### Secret Detection không quét lịch sử như mong đợi

Kiểm tra SECRET_DETECTION_HISTORIC_SCAN và log analyzer. GIT_DEPTH không tự quyết định scan range của analyzer. Thực hiện historical scan có kiểm soát và đánh giá thời gian.

### Pipeline xanh dù có vulnerability

Đây có thể là hành vi bình thường: job scan đã chạy thành công và report finding. Muốn chặn merge hoặc deploy, dùng approval policy, scan result policy hoặc quality gate đọc report theo ngưỡng đã thống nhất.

### Merge request không hiển thị finding

Kiểm tra tier, loại pipeline, rules của template và report artifact. Một số tính năng hiển thị finding trong merge request hoặc quản lý vulnerability chỉ có ở Ultimate.

### Push Protection không chặn secret

Kiểm tra tier, cấu hình instance/project và loại secret có nằm trong pattern hỗ trợ không. Push Protection quét diff được hỗ trợ, không phải mọi file/binary hoặc toàn bộ lịch sử. Vẫn cần Pipeline Secret Detection.

### Report Secret Detection bị lộ

Thu hồi hoặc rotate secret, giới hạn quyền artifact, rà soát log/cache/fork và xử lý sự cố theo chính sách. Xóa report không làm credential đã lộ mất hiệu lực.

## Quy trình triển khai theo khả năng nền tảng

Khi đưa các scanner vào project, thực hiện theo thứ tự:

1. Xác định GitLab version, tier, loại instance và tính năng bảo mật được bật.
2. Kiểm tra Runner, network, analyzer image và tài nguyên cho job scan.
3. Xác định ngôn ngữ, package manager, lockfile và thư mục source của repository.
4. Thêm SAST template và xác nhận analyzer phù hợp được tạo.
5. Nếu tier/version hỗ trợ, thêm Dependency-Scanning v2; chuẩn bị lockfile hoặc dependency graph.
6. Thêm Secret Detection template; thực hiện historical scan ban đầu nếu cần.
7. Cấu hình merge request pipeline và tránh tạo pipeline trùng lặp.
8. Chạy thử trên branch hoặc merge request có thay đổi đại diện.
9. Kiểm tra report artifacts, SBOM và finding trên giao diện GitLab theo tier.
10. Xác định severity/threshold cần chặn và triển khai approval policy hoặc quality gate.
11. Kiểm tra false positive, exclusions, quyền artifact và cách xử lý secret bị lộ.
12. Theo dõi coverage và cập nhật template/analyzer theo vòng đời bảo trì.

Nếu một tính năng không có trong tier hoặc phiên bản đang dùng, ghi rõ giới hạn và chọn công cụ thay thế phù hợp. Không mô tả một báo cáo JSON đã tải được như thể nó chắc chắn được tích hợp vào Vulnerability Management, Security Dashboard hoặc approval policy.

## Ghi nhớ

- SAST phân tích source code; Dependency Scanning kiểm tra package và dependency; Secret Detection tìm credential bị commit.
- Ba scanner bổ sung cho nhau và không thay thế việc review code, quản lý secrets hoặc kiểm thử runtime.
- SAST template dùng Jobs/SAST.gitlab-ci.yml; Secret Detection dùng Jobs/Secret-Detection.gitlab-ci.yml.
- Dependency Scanning theo SBOM hiện khuyến nghị template Jobs/Dependency-Scanning.v2.gitlab-ci.yml khi GitLab version và tier hỗ trợ.
- Lockfile hoặc dependency graph giúp xác định dependency đã được resolve, gồm cả thành phần bắc cầu.
- Dependency Scanning theo SBOM là tính năng Ultimate; SAST cơ bản và Pipeline Secret Detection có thể dùng ở nhiều tier, nhưng khả năng hiển thị/quản lý finding khác nhau.
- Secret Push Protection chặn một số secret trong diff khi push; Pipeline Secret Detection quét sau commit và tạo report.
- Job scan thành công không có nghĩa không có vulnerability; muốn chặn merge/deploy cần policy hoặc quality gate.
- Secret report có thể chứa giá trị bí mật thô; bảo vệ quyền artifact và không đưa report vào log/cache công khai.
- Khi secret đã bị commit, phải thu hồi hoặc rotate credential; chỉ xóa khỏi source là chưa đủ.

## Câu hỏi tự kiểm tra

1. SAST, Dependency Scanning và Secret Detection khác nhau ở loại dữ liệu đầu vào và vấn đề chúng tìm kiếm như thế nào?
2. Vì sao lockfile hoặc dependency graph thường cung cấp kết quả dependency chính xác hơn một manifest đơn thuần?
3. Dependency Scanning v2 tạo những loại đầu ra nào và mỗi loại có vai trò gì?
4. Secret Push Protection khác Pipeline Secret Detection ở thời điểm và tác dụng như thế nào?
5. Vì sao job security scan xanh vẫn có thể chứa finding nghiêm trọng?
6. Khi một token production bị commit vào repository, tại sao cần thu hồi hoặc rotate token ngay cả khi đã xóa nó khỏi file?
7. Những kiểm tra nào cần thực hiện trước khi kết luận repository đã được quét đầy đủ?

## Tài liệu tham khảo

- [GitLab: Static application security testing (SAST)](https://docs.gitlab.com/user/application_security/sast/)
- [GitLab: Dependency scanning](https://docs.gitlab.com/user/application_security/dependency_scanning/)
- [GitLab: Dependency scanning by using SBOM](https://docs.gitlab.com/user/application_security/dependency_scanning/dependency_scanning_sbom/)
- [GitLab: Pipeline secret detection](https://docs.gitlab.com/user/application_security/secret_detection/pipeline/)
- [GitLab: Secret push protection](https://docs.gitlab.com/user/application_security/secret_detection/secret_push_protection/)

