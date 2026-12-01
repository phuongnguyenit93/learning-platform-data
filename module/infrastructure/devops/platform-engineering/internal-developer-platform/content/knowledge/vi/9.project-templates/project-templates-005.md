# Kiểm tra nội dung sinh ra bằng build, test và kiểm tra chính sách

## Template chỉ đáng tin khi đầu ra được kiểm chứng

Project template trong Internal Developer Platform (IDP) giúp lập trình viên bắt đầu một dịch vụ hoặc thành phần mới với cấu trúc, cấu hình và quy trình đã được chuẩn hóa. Một template có thể tạo repository, mã nguồn khởi đầu, pipeline, cấu hình triển khai, dashboard, tài liệu và metadata catalog. Tuy nhiên, việc công cụ tạo được các file không chứng minh dự án sinh ra có thể build, chạy đúng hoặc đáp ứng chính sách của tổ chức.

Template có thể chứa lỗi trong mã nguồn mẫu, dependency đã lỗi thời, cấu hình sai, đường dẫn không được thay thế, quyền quá rộng hoặc tài liệu không khớp với kết quả thực tế. Một thay đổi nhỏ trong biến đầu vào cũng có thể tạo ra một dự án không hợp lệ. Vì vậy, đội nền tảng cần kiểm tra cả template và nội dung được sinh ra trước khi phát hành phiên bản mới.

Một quy trình kiểm chứng đáng tin cậy thường kết hợp nhiều lớp:

1. Kiểm tra cấu trúc và metadata của chính template.
2. Sinh dự án từ các bộ đầu vào đại diện.
3. Kiểm tra nội dung, placeholder, file và cấu hình sau khi sinh.
4. Build và chạy test của dự án được sinh ra.
5. Quét dependency, mã nguồn, secret và cấu hình hạ tầng.
6. Đánh giá policy và guardrail của nền tảng.
7. Kiểm tra hành trình tạo dự án trong môi trường thử nghiệm.
8. Lưu kết quả, artifact và bằng chứng để quyết định phát hành.

Mục tiêu là phát hiện lỗi ở đúng lớp, đưa phản hồi dễ hiểu cho người duy trì template và bảo đảm mỗi phiên bản được công bố có thể tái tạo và kiểm chứng.

## Phân biệt kiểm tra template và kiểm tra dự án được sinh ra

Hai đối tượng cần kiểm tra có liên quan nhưng không giống nhau:

- **Template** là nguồn tạo dự án: metadata, schema đầu vào, template file, helper, hook, script và quy tắc sinh nội dung.
- **Generated project** là kết quả sau khi áp dụng template với một bộ tham số cụ thể: mã nguồn, cấu hình, manifest, pipeline, tài liệu và các file liên quan.

Một template có thể hợp lệ về cú pháp nhưng vẫn sinh ra dự án không build được. Ví dụ, template YAML có thể parse thành công nhưng thay thế biến `serviceName` thành một tên package không hợp lệ. Ngược lại, một bộ đầu vào cụ thể có thể sinh dự án chạy tốt trong khi một nhánh điều kiện khác của template tạo ra cấu hình sai.

Do đó, cần kiểm tra cả hai cấp:

| Đối tượng | Điều cần xác minh | Ví dụ kiểm tra |
|---|---|---|
| Template metadata | Schema, tên, phiên bản, owner và tham số | Parse YAML/JSON, kiểm tra trường bắt buộc |
| Template logic | Điều kiện, helper, placeholder và file sinh ra | Unit test helper, kiểm tra biểu thức và nhánh điều kiện |
| Generated files | Cấu trúc, nội dung, đường dẫn và quyền file | So sánh expected files, tìm placeholder còn sót |
| Generated configuration | Cấu hình có hợp lệ với runtime và công cụ đích không | Parse manifest, lint pipeline, validate IaC |
| Generated application | Có build và test thành công không | Compile, unit test, integration test, smoke test |
| Generated security posture | Có đáp ứng guardrail không | Secret scan, dependency scan, policy-as-code |
| User journey | Người dùng có thể tạo và tiếp tục sử dụng dự án không | Kiểm thử tạo repository, pipeline và catalog trong sandbox |

Không nên chỉ kiểm tra template bằng cách chạy build trên repository chứa template. Build đó thường kiểm tra công cụ tạo template hoặc mã nguồn của generator, không kiểm tra ứng dụng mà lập trình viên sẽ nhận được.

## Xác định hợp đồng đầu vào và đầu ra trước khi kiểm thử

### Đầu vào cần có schema rõ ràng

Mỗi template cần định nghĩa những tham số mà người dùng được phép cung cấp, gồm kiểu dữ liệu, tính bắt buộc, giá trị mặc định, miền giá trị và quy tắc tương tác. Ví dụ, template dịch vụ web có thể nhận:

- `serviceName`: tên dịch vụ theo quy ước đặt tên.
- `owner`: nhóm sở hữu phải tồn tại trong danh mục nhóm.
- `runtime`: runtime nằm trong danh sách được hỗ trợ.
- `region`: vùng triển khai được phép.
- `exposure`: phạm vi truy cập như `internal` hoặc `public`, nếu loại dịch vụ cho phép.
- `database`: lựa chọn có hoặc không tạo database đi kèm.

Không nên coi mọi chuỗi do người dùng nhập là an toàn để chèn vào tên file, package, URL hoặc cấu hình. Cần xác thực và chuẩn hóa theo ngữ cảnh sử dụng. Ví dụ, `serviceName` có thể hợp lệ theo DNS label nhưng chưa chắc hợp lệ với tên package Java hoặc module Go. Nếu một giá trị được dùng ở nhiều nơi, template cần chuyển đổi theo từng quy tắc thay vì chèn nguyên văn.

### Đầu ra cần có tiêu chí chấp nhận

Trước khi viết test, hãy xác định một dự án được sinh ra phải có những gì. Ví dụ:

- Có cấu trúc source và test theo quy ước.
- Có manifest build với dependency được quản lý.
- Có pipeline kiểm tra và build.
- Có cấu hình triển khai theo profile đã chọn.
- Có health check, logging và metadata owner.
- Có hướng dẫn chạy local và triển khai.
- Không còn placeholder chưa được thay thế.
- Không chứa secret, file tạm hoặc cấu hình môi trường của người tạo template.

Tiêu chí cần kiểm tra được bằng máy ở những nơi có thể. Những yêu cầu cần đánh giá bằng con người, chẳng hạn tài liệu có dễ hiểu hay không, vẫn cần review nhưng nên có checklist cụ thể.

## Lớp 1: Kiểm tra cấu trúc và metadata template

Trước khi sinh dự án, xác minh template có thể được hệ thống catalog hoặc scaffolder đọc đúng.

Các kiểm tra thường gồm:

- Metadata có ID, tên, mô tả, owner và phiên bản theo schema.
- Các trường đầu vào được khai báo đầy đủ và không trùng tên.
- Giá trị mặc định thuộc miền hợp lệ.
- Các lựa chọn có điều kiện tham chiếu tới trường tồn tại.
- Đường dẫn template nằm trong phạm vi được phép.
- Hook hoặc script được khai báo có file tương ứng.
- Phiên bản công cụ tạo template nằm trong phạm vi hỗ trợ.
- Tài liệu mô tả đúng các tham số và kết quả được sinh ra.

Ví dụ, nếu template khai báo `runtime` có các lựa chọn `java-21` và `node-22`, mọi điều kiện trong file template phải tham chiếu đúng hai giá trị đó. Nếu metadata mặc định là `python-3.12` nhưng lựa chọn này không được khai báo, template cần bị chặn trước khi phát hành.

Kiểm tra schema phát hiện lỗi cấu trúc sớm và rẻ. Tuy nhiên, nó không chứng minh logic sinh file đúng hoặc công cụ đích có thể sử dụng cấu hình được tạo ra.

## Lớp 2: Sinh dự án với bộ đầu vào có chủ đích

### Kiểm thử bộ đầu vào đại diện

Không nên chỉ sinh dự án với một bộ tham số mặc định. Hãy chọn các trường hợp đại diện cho những nhánh quan trọng:

| Trường hợp | Bộ đầu vào minh họa | Mục tiêu |
|---|---|---|
| Mặc định | Runtime và profile mặc định | Xác minh hành trình phổ biến |
| Runtime thay thế | `node-22` thay cho `java-21` | Kiểm tra nhánh sinh file theo runtime |
| Có database | `database: true` | Kiểm tra file migration, secret reference và dependency |
| Không có database | `database: false` | Bảo đảm file liên quan được bỏ qua sạch sẽ |
| Public exposure | `exposure: public` | Kiểm tra gateway, TLS và policy bổ sung |
| Tên biên hợp lệ | Tên ngắn hoặc gần giới hạn cho phép | Phát hiện lỗi chuẩn hóa và độ dài |
| Giá trị không hợp lệ | Tên có ký tự cấm hoặc runtime không hỗ trợ | Bảo đảm request bị từ chối với lỗi rõ ràng |

Ma trận test nên dựa trên các nhánh logic và rủi ro, không nhất thiết thử mọi tổ hợp tham số. Nếu có nhiều trường độc lập, số tổ hợp tăng rất nhanh. Có thể dùng equivalence partitioning, boundary testing và pairwise testing để chọn tập đầu vào đủ đại diện.

### Kiểm tra đường dẫn và placeholder

Sau khi sinh dự án, kiểm tra:

- Các file bắt buộc có mặt.
- File chỉ dành cho một lựa chọn không xuất hiện khi lựa chọn đó bị tắt.
- Tên file và thư mục phản ánh đúng tham số.
- Placeholder như `{{serviceName}}`, `${OWNER}` hoặc marker của template không còn sót trong file cần hoàn chỉnh.
- Không có file tạm, log generator hoặc metadata nội bộ không được phép phát hành.
- Không có đường dẫn bất thường thoát khỏi thư mục đích.
- Quyền file và bit thực thi của script đúng với mục đích.

Một số placeholder có thể được giữ lại có chủ đích trong file mẫu mà người dùng cần điền sau này. Khi đó, cần có allowlist rõ ràng cho placeholder được phép tồn tại; không nên bỏ qua mọi chuỗi có dạng `${...}` vì có thể che giấu lỗi thay thế.

### Kiểm tra nội dung sinh ra

Kiểm tra nội dung theo từng loại file. Ví dụ:

- `package.json` có tên package hợp lệ và dependency đúng runtime.
- `pom.xml` hoặc `build.gradle` có group, artifact và version phù hợp.
- `go.mod` có module path hợp lệ.
- Manifest Kubernetes có namespace, label và resource request phù hợp.
- Pipeline dùng đúng đường dẫn build và test.
- File catalog có owner và system hợp lệ.
- README có lệnh chạy local khớp với dự án được tạo.

Nên parse bằng công cụ hiểu định dạng thay vì chỉ tìm chuỗi. Một file YAML có thể chứa từ khóa mong đợi nhưng vẫn sai cấu trúc hoặc kiểu dữ liệu.

## Lớp 3: Build dự án được sinh ra

Build xác minh mã nguồn và cấu hình đủ nhất quán để công cụ build tạo artifact. Tùy runtime, bước này có thể gồm:

- Cài dependency từ lockfile hoặc phiên bản đã khóa.
- Compile hoặc transpile mã nguồn.
- Kiểm tra type và lint.
- Tạo binary, package hoặc container image.
- Kiểm tra artifact có thể được đóng gói và truy xuất.

Ví dụ, một dự án Node.js có thể chạy `npm ci`, `npm run lint`, `npm test` và `npm run build`. Dự án Java có thể chạy build tool với dependency cache sạch. Dự án Go có thể chạy `go test ./...` và `go build ./...`.

Build nên chạy trong môi trường CI sạch và có phiên bản công cụ được xác định. Nếu build chỉ thành công vì máy của người tạo template có package hoặc file cấu hình cục bộ, dự án sinh ra có thể thất bại ở môi trường của nhóm khác.

### Tái lập build

Một kết quả build có thể tin cậy cần tái lập được. Để đạt điều đó:

- Khóa phiên bản dependency bằng lockfile hoặc cơ chế tương đương.
- Xác định phiên bản runtime và build tool.
- Tránh phụ thuộc vào file hoặc biến môi trường chỉ có trên máy cá nhân.
- Dùng nguồn package được phê duyệt và kiểm soát checksum khi phù hợp.
- Không tải dependency không giới hạn phiên bản trong lúc build.
- Ghi nhận commit template, tham số test và phiên bản generator.

Nếu dependency được cập nhật tự động, cần có quy trình kiểm tra và cập nhật lockfile. Mục tiêu không phải giữ mọi dependency bất biến mãi mãi mà là biết chính xác phiên bản nào đã được kiểm thử và có thể tái tạo kết quả.

## Lớp 4: Chạy test trên dự án được sinh ra

### Unit test và kiểm tra logic cơ bản

Unit test kiểm tra các đơn vị mã nguồn mà template tạo ra. Template nên có test mẫu có ý nghĩa, không chỉ một test luôn trả về thành công. Ví dụ, service có thể kiểm tra validation đầu vào, xử lý lỗi, mapping dữ liệu và logic nghiệp vụ mẫu.

Nếu template có helper hoặc script sinh file, cần kiểm tra riêng các helper đó. Ví dụ, hàm chuẩn hóa tên dịch vụ cần test với chữ hoa, dấu gạch, chuỗi rỗng, ký tự không hợp lệ và giới hạn độ dài.

### Integration test

Integration test kiểm tra các thành phần làm việc cùng nhau. Tùy template, có thể kiểm tra:

- Service kết nối tới database thử nghiệm.
- API gọi được dependency giả lập hoặc test service.
- Message producer gửi được event và consumer xử lý được.
- Authentication middleware từ chối request không hợp lệ.
- Health endpoint phản ánh trạng thái ứng dụng.
- Cấu hình migration chạy được trên database tạm.

Ưu tiên dependency ephemeral hoặc mock có ranh giới rõ. Không dùng database production, tài khoản cloud thật hoặc secret của người dùng trong quá trình test template. Nếu cần kiểm tra tích hợp với cloud, hãy dùng account sandbox và giới hạn quota, quyền cùng thời gian tồn tại.

### Smoke test và kiểm tra khởi động

Sau khi build artifact, có thể khởi động service trong môi trường thử nghiệm rồi kiểm tra:

- Process khởi động thành công.
- Health endpoint trả kết quả mong đợi.
- Cấu hình bắt buộc được nạp.
- Service không thoát ngay sau khi khởi động.
- Log không chứa secret hoặc thông tin nhạy cảm.
- Một request cơ bản có thể đi qua luồng chính.

Smoke test không thay thế integration test hoặc kiểm thử hiệu năng. Nó xác nhận một số điều kiện tối thiểu để biết artifact có thể khởi động và phản hồi.

### Test theo lựa chọn của template

Nếu template sinh ra nhiều biến thể, cần chạy test trên những nhánh quan trọng. Ví dụ, biến thể có database phải build và test với migration; biến thể không có database phải không tham chiếu tới cấu hình hoặc secret database. Biến thể public cần có cấu hình TLS và policy phù hợp; biến thể internal không nên vô tình tạo endpoint public.

Không nên giả định rằng test của biến thể mặc định chứng minh mọi biến thể khác đều đúng.

## Lớp 5: Kiểm tra chính sách và bảo mật

Build thành công không có nghĩa dự án an toàn. Generated project cần được đánh giá theo các guardrail mà Platform cam kết.

### Kiểm tra dependency và supply chain

Các bước thường gặp:

- Quét dependency để phát hiện lỗ hổng đã biết.
- Kiểm tra dependency có nguồn từ registry được phép.
- Phát hiện package không còn duy trì hoặc license không phù hợp với chính sách tổ chức.
- Kiểm tra lockfile và tính nhất quán giữa manifest với dependency thực tế.
- Quét container base image và artifact nếu template tạo image.
- Tạo hoặc lưu Software Bill of Materials (SBOM) nếu quy trình yêu cầu.
- Kiểm tra provenance hoặc chữ ký artifact khi hệ thống build hỗ trợ.

Kết quả scan cần được đánh giá theo mức độ nghiêm trọng và policy hiện hành. Không nên chỉ hiển thị số lượng lỗ hổng mà không cho biết điều kiện nào chặn phát hành, điều kiện nào cần theo dõi và cách cập nhật dependency.

### Secret scanning

Template không được chứa token, mật khẩu, private key hoặc credential thật. Generated project cần được quét để phát hiện:

- Secret vô tình được đưa vào file cấu hình.
- Credential mẫu có hình dạng giống secret thực.
- File `.env` cá nhân hoặc file cấu hình local bị sinh ra ngoài ý muốn.
- Giá trị nhạy cảm bị ghi vào README, pipeline hoặc log.

Nếu cần cung cấp cấu hình bí mật, template nên tạo secret reference hoặc hướng dẫn người dùng lấy secret từ hệ thống quản lý bí mật. Không đưa giá trị secret vào tham số template hoặc output của generator.

### Static analysis và kiểm tra mã nguồn

Static analysis có thể phát hiện lỗi bảo mật, cấu hình không an toàn và vấn đề chất lượng trước khi chạy ứng dụng. Các kiểm tra có thể gồm:

- Quy tắc phân tích mã theo ngôn ngữ.
- Kiểm tra injection, xử lý dữ liệu và xác thực.
- Kiểm tra cấu hình CORS, TLS, authentication và authorization.
- Kiểm tra Dockerfile và container configuration.
- Kiểm tra quyền file, user chạy container và capability.
- Kiểm tra dependency được khai báo nhưng không dùng hoặc bị bỏ quên.

Template nên tạo ra cấu hình an toàn theo mặc định. Những lựa chọn yếu như tắt authentication hoặc chạy container bằng root không nên xuất hiện như mặc định thuận tiện.

### Policy-as-code cho cấu hình hạ tầng

Nếu template sinh Kubernetes manifest, Terraform, Helm hoặc cấu hình hạ tầng khác, cần chạy policy-as-code trên output thực tế. Ví dụ, policy có thể kiểm tra:

- Container khai báo CPU và memory requests/limits.
- Image dùng registry được phép và không dùng tag `latest` nếu chính sách cấm.
- Workload không chạy privileged và không dùng host namespace ngoài phạm vi cho phép.
- Secret không được nhúng trực tiếp vào manifest.
- Ingress public phải có TLS và cơ chế bảo vệ bắt buộc.
- Storage hoặc database dùng mã hóa và cấu hình backup phù hợp.
- Tài nguyên có owner, environment và cost allocation metadata.
- Region và loại tài nguyên nằm trong allowlist.

Policy cần được áp dụng trên file được sinh ra sau khi tham số đã được thay thế. Kiểm tra template nguồn có chứa chuỗi `readOnlyRootFilesystem: true` không đủ; giá trị cuối cùng có thể bị một nhánh điều kiện hoặc overlay ghi đè.

### Phân biệt lỗi chặn và cảnh báo

Không phải mọi phát hiện đều cần chặn quá trình phát hành. Có thể phân loại:

| Kết quả | Hành vi | Ví dụ |
|---|---|---|
| Blocker | Dừng phát hành template hoặc generated project | Secret thật, policy bắt buộc bị vi phạm, build thất bại |
| Error | Không đạt hợp đồng hoặc chức năng chính | Thiếu file bắt buộc, test thất bại, manifest sai schema |
| Warning | Có rủi ro hoặc khuyến nghị cần xử lý | Dependency sắp hết hỗ trợ, thiếu một dashboard tùy chọn |
| Info | Ghi nhận thông tin phục vụ theo dõi | Phiên bản runtime hoặc danh sách artifact được tạo |

Ngưỡng chặn cần được công bố và áp dụng nhất quán. Nếu mọi cảnh báo đều làm pipeline thất bại, người duy trì có thể tìm cách tắt kiểm tra. Nếu lỗi nghiêm trọng chỉ được ghi nhận như cảnh báo, template có thể phát hành một dự án không an toàn.

## Lớp 6: Kiểm tra hành trình tạo dự án trong môi trường thử nghiệm

Unit test và build không xác minh toàn bộ trải nghiệm từ Portal tới repository. Một kiểm thử end-to-end có thể chạy quy trình scaffolding trong sandbox:

1. Gửi yêu cầu tạo dự án với một bộ tham số đã định.
2. Kiểm tra generator tạo đúng repository hoặc thư mục output.
3. Xác nhận metadata catalog và owner được đăng ký đúng.
4. Kiểm tra pipeline được tạo và nhận diện đúng project.
5. Chạy pipeline hoặc các bước build/test tương đương.
6. Xác minh trạng thái và liên kết được hiển thị cho người dùng.
7. Thu hồi tài nguyên thử nghiệm sau khi hoàn tất.

Kiểm thử end-to-end cần dùng tenant, repository, namespace và credential sandbox. Đặt giới hạn thời gian và quota để tránh rò rỉ tài nguyên hoặc tạo chi phí ngoài dự kiến. Không dùng repository production hay gửi thông báo tới nhóm thật khi chỉ đang kiểm tra template.

Nếu không thể tạo tài nguyên cloud thật trong mọi lần test, có thể chia thành hai cấp: kiểm tra adapter bằng mock hoặc fake service trong CI thường xuyên, và kiểm thử tích hợp trên môi trường sandbox theo lịch hoặc trước phiên bản quan trọng.

## Tổ chức pipeline kiểm chứng template

Một pipeline tham khảo có thể được tổ chức theo thứ tự từ nhanh tới tốn kém:

```mermaid
flowchart TD
    A[Pull request thay đổi template] --> B[Kiểm tra metadata và schema]
    B --> C[Unit test helper và template logic]
    C --> D[Sinh project theo ma trận đầu vào]
    D --> E[Kiểm tra file, placeholder và nội dung]
    E --> F[Lint và validate cấu hình]
    F --> G[Build và unit test generated project]
    G --> H[Integration test và smoke test]
    H --> I[Security scan và policy-as-code]
    I --> J[End-to-end sandbox nếu cần]
    J --> K[Tổng hợp bằng chứng và kết quả]
    K --> L{Đạt release gate?}
    L -->|Có| M[Đưa template vào kênh phát hành]
    L -->|Không| N[Trả lỗi cho owner và sửa]
```

Các bước có thể chạy song song sau khi project được sinh ra, chẳng hạn build và quét dependency. Tuy nhiên, nên giữ thứ tự phụ thuộc: chưa thể kiểm tra output trước khi sinh, và chưa thể chạy test ứng dụng nếu build chưa tạo được artifact cần thiết.

Ví dụ một pipeline CI tổng quát:

```yaml
stages:
  - validate-template
  - generate
  - verify-output
  - build-and-test
  - security-and-policy
  - publish

validate-template:
  script:
    - platform-template validate ./templates/web-service
    - platform-template test ./templates/web-service

generate:
  script:
    - platform-template render ./templates/web-service --values ./tests/fixtures/default.yml --output ./generated/default
    - platform-template render ./templates/web-service --values ./tests/fixtures/with-database.yml --output ./generated/with-database

verify-output:
  script:
    - ./scripts/check-generated-files.ps1 ./generated/default
    - ./scripts/check-generated-files.ps1 ./generated/with-database

build-and-test:
  script:
    - ./scripts/verify-generated-projects.ps1 ./generated

security-and-policy:
  script:
    - ./scripts/scan-generated-projects.ps1 ./generated
    - ./scripts/check-policies.ps1 ./generated

publish:
  script:
    - platform-template publish ./templates/web-service
  only:
    - protected-branch
```

Đây là ví dụ minh họa cấu trúc pipeline, không phải cú pháp bắt buộc của một CI provider cụ thể. Lệnh thực tế cần được thay bằng công cụ và script của tổ chức. Bước publish chỉ chạy sau khi các gate bắt buộc đạt và theo quyền phát hành đã quy định.

## Quản lý fixture, ma trận và tính tái lập

### Lưu bộ đầu vào test cùng template

Fixture là các bộ tham số đại diện được lưu trong repository để mọi lần chạy có thể tái tạo. Ví dụ:

```yaml
# tests/fixtures/default.yml
serviceName: orders-api
owner: team-commerce
runtime: java-21
resourceProfile: standard
database: false
exposure: internal
```

```yaml
# tests/fixtures/with-database.yml
serviceName: inventory-api
owner: team-commerce
runtime: java-21
resourceProfile: standard
database: true
exposure: internal
```

Fixture không nên chứa secret thật. Nếu cần kiểm tra secret reference, dùng giá trị giả có định dạng rõ hoặc ID tham chiếu sandbox. Không dùng fixture để lưu token của pipeline hay mật khẩu của môi trường thử nghiệm.

### Chọn test theo rủi ro

Có thể chia ma trận thành:

- **Happy path**: các cấu hình phổ biến và được khuyến nghị.
- **Boundary**: tên dài nhất, số replica tối thiểu/tối đa, thời hạn nhỏ nhất/lớn nhất.
- **Conditional**: bật/tắt database, public/internal, loại runtime hoặc profile.
- **Invalid input**: enum không tồn tại, trường bắt buộc thiếu, ký tự không được phép.
- **Compatibility**: phiên bản generator và runtime còn được hỗ trợ.
- **Security-sensitive**: lựa chọn có thể ảnh hưởng quyền, mạng, secret hoặc dữ liệu.

Nếu mỗi nhánh điều kiện tạo ra nhiều file khác nhau, cần ít nhất một fixture kiểm tra từng nhánh quan trọng. Nếu có thể, dùng test property hoặc invariant để kiểm tra những quy tắc phải luôn đúng với mọi đầu vào hợp lệ, chẳng hạn mọi workload đều phải có owner và resource limits.

### Ghi nhận nguồn gốc kết quả

Mỗi lần kiểm chứng nên ghi lại:

- Commit hoặc version của template.
- Phiên bản generator và toolchain.
- Fixture hoặc bộ tham số đã dùng.
- Image hoặc môi trường chạy test.
- Kết quả build, test, scan và policy.
- Artifact hoặc báo cáo được tạo.
- Thời điểm và pipeline run ID.

Những thông tin này giúp đội nền tảng tái tạo lỗi và chứng minh phiên bản được phát hành đã qua các gate nào. Không đưa dữ liệu nhạy cảm của môi trường thử nghiệm vào artifact báo cáo.

## Xử lý lỗi và phản hồi cho người duy trì template

Một pipeline chỉ hữu ích khi lỗi chỉ ra được vấn đề và nơi cần sửa. Thay vì chỉ báo “template failed”, kết quả nên nêu:

- Giai đoạn thất bại: render, validation, build, test, scan hay policy.
- Fixture hoặc bộ tham số gây lỗi.
- File và dòng liên quan nếu có thể.
- Mã lỗi ổn định và thông điệp có thể hành động.
- Quy tắc policy bị vi phạm và cách khắc phục.
- Liên kết tới log hoặc artifact với quyền truy cập phù hợp.

Ví dụ:

```text
GATE: policy
FIXTURE: with-public-exposure.yml
FILE: generated/with-public/k8s/ingress.yaml
RULE: PUBLIC_INGRESS_REQUIRES_TLS
RESULT: BLOCKED
DETAIL: Ingress public chưa khai báo cấu hình TLS.
ACTION: Bổ sung cấu hình TLS từ profile được hỗ trợ rồi chạy lại validation.
```

Thông báo không nên đưa secret, token, toàn bộ environment variables hoặc dữ liệu nhạy cảm vào log. Nếu test thất bại do dependency bên ngoài không khả dụng, pipeline cần phân biệt lỗi hạ tầng kiểm thử với lỗi của template. Có thể retry có giới hạn đối với lỗi tạm thời, nhưng không nên tự động retry vô hạn hoặc biến mọi lỗi thành pass.

## Quản lý artifact và môi trường kiểm thử an toàn

Generated project có thể chứa mã nguồn, cấu hình và metadata nhạy cảm. Artifact test cần được lưu ở nơi có quyền truy cập phù hợp, thời hạn lưu giữ rõ và quy trình xóa sau khi hết nhu cầu.

Một môi trường kiểm thử an toàn nên:

- Chạy trong container hoặc runner cô lập với quyền tối thiểu.
- Không dùng credential production.
- Giới hạn network egress nếu template hoặc script không cần truy cập mạng rộng.
- Không chạy hook hoặc script không đáng tin cậy trên runner có quyền quản trị.
- Dùng filesystem và workspace riêng cho từng lần chạy.
- Giới hạn CPU, memory, thời gian và dung lượng artifact.
- Thu hồi repository, namespace, database và resource sandbox sau kiểm thử.
- Giữ log đủ để điều tra nhưng loại bỏ secret và dữ liệu không cần thiết.

Template có thể chứa script tùy biến do người duy trì viết. Các script này cần được review và chạy trong sandbox vì khi thực thi chúng có thể đọc file, truy cập mạng hoặc gọi công cụ trên runner. Không nên chạy mã template chưa được kiểm tra với quyền của tài khoản phát hành.

## Release gate và chính sách phát hành

Không nên phát hành template chỉ vì pipeline có màu xanh ở một bước. Cần xác định gate tối thiểu theo mức rủi ro và loại template.

Ví dụ gate cho template dịch vụ web:

| Gate | Điều kiện đạt | Hành vi khi không đạt |
|---|---|---|
| Metadata/schema | Parse được và đáp ứng schema | Chặn phát hành |
| Render matrix | Tất cả fixture bắt buộc sinh được output | Chặn phát hành |
| Output validation | File bắt buộc đúng, không còn placeholder ngoài allowlist | Chặn phát hành |
| Build | Generated project build thành công | Chặn phát hành |
| Tests | Unit và integration tests bắt buộc đạt | Chặn phát hành |
| Security | Không có phát hiện vượt ngưỡng chặn | Chặn hoặc yêu cầu xử lý theo policy |
| Policy | Generated manifest đáp ứng guardrail bắt buộc | Chặn phát hành |
| Documentation | README và hướng dẫn khớp với output | Chặn hoặc yêu cầu review tùy mức ảnh hưởng |
| Provenance | Có commit, phiên bản tool và báo cáo kiểm chứng | Không đưa vào kênh phát hành chính thức |

Với template thử nghiệm nội bộ, tổ chức có thể dùng gate nhẹ hơn nhưng phải ghi rõ trạng thái và phạm vi người dùng. Với template production hoặc tạo tài nguyên nhạy cảm, cần kiểm tra sâu hơn về bảo mật, quyền, khả năng rollback và vận hành.

Phát hành cũng cần quản lý phiên bản và deprecation. Khi sửa lỗi template, không nên âm thầm thay đổi kết quả cho những dự án đã được sinh trước đó. Cần xác định thay đổi áp dụng cho dự án mới hay có migration cho dự án hiện hữu.

## Ví dụ xuyên suốt: kiểm chứng template `web-service`

Đội nền tảng duy trì template `web-service` để tạo dịch vụ HTTP. Template hỗ trợ runtime Java hoặc Node.js, profile `small` hoặc `standard`, và lựa chọn database.

**Bước 1 – Kiểm tra metadata:** pipeline xác minh schema, runtime và profile được khai báo đúng, owner của template hợp lệ và các script hook tồn tại.

**Bước 2 – Sinh các biến thể:** pipeline tạo dự án mặc định Java, dự án Node.js và dự án Java có database. Một fixture dùng exposure public để kiểm tra nhánh cấu hình TLS.

**Bước 3 – Kiểm tra output:** pipeline xác nhận tên package, cấu trúc thư mục, pipeline, README và metadata catalog. Nó tìm placeholder chưa được thay thế, file không được phép và secret giả có thể bị đưa vào output.

**Bước 4 – Build và test:** mỗi dự án được build trong runner sạch. Unit test chạy trên mã nguồn được sinh. Integration test dùng database ephemeral cho biến thể có database. Smoke test khởi động service và gọi health endpoint.

**Bước 5 – Security và policy:** dependency scan kiểm tra lỗ hổng, secret scan kiểm tra credential, container scan đánh giá image base và policy-as-code xác minh resource limits, non-root user, network exposure và TLS.

**Bước 6 – End-to-end:** một lần chạy sandbox tạo repository thử nghiệm, xác nhận pipeline được liên kết và catalog ghi đúng owner. Sau khi kiểm tra, tài nguyên sandbox được thu hồi.

**Bước 7 – Phát hành:** nếu các gate bắt buộc đạt, báo cáo được lưu cùng commit template và phiên bản generator. Owner phát hành phiên bản mới theo quy trình được bảo vệ.

Nếu fixture public tạo ingress thiếu TLS, policy gate phải chặn và chỉ ra file cùng rule vi phạm. Nếu build Java thất bại do dependency không tương thích, pipeline phải báo fixture và log build để người duy trì sửa template hoặc cập nhật phiên bản dependency. Nếu database sandbox tạm thời không khả dụng, lỗi cần được phân loại là lỗi môi trường test và xử lý theo retry policy riêng.

## Những sai lầm thường gặp

- **Chỉ kiểm tra template nguồn**: generator có thể parse nhưng output sai. Hãy sinh dự án và kiểm tra các file thực tế.
- **Chỉ test bộ tham số mặc định**: nhánh runtime hoặc điều kiện tùy chọn có thể bị hỏng. Hãy tạo fixture cho các nhánh quan trọng.
- **Build repository template thay vì generated project**: không chứng minh ứng dụng mới build được. Hãy chạy toolchain trên output.
- **Dùng môi trường cá nhân để test**: kết quả phụ thuộc cache và file cục bộ. Hãy dùng runner sạch và toolchain được khóa phiên bản.
- **Chỉ kiểm tra cú pháp cấu hình**: manifest hợp lệ vẫn có thể vi phạm policy. Hãy chạy policy-as-code trên output sau render.
- **Bỏ qua test âm**: giá trị sai có thể tạo file hoặc resource ngoài ý muốn. Hãy xác minh đầu vào không hợp lệ bị từ chối an toàn.
- **Đưa secret thật vào fixture**: artifact và log có thể làm lộ credential. Hãy dùng dữ liệu giả và secret reference sandbox.
- **Tắt gate khi pipeline lỗi**: lỗi môi trường và lỗi sản phẩm bị trộn lẫn. Hãy phân loại nguyên nhân và xử lý đúng lớp.
- **Không kiểm tra tài liệu**: người dùng nhận dự án nhưng lệnh chạy hoặc mô tả không khớp. Hãy kiểm tra ví dụ và hướng dẫn trên output thật.
- **Không lưu bằng chứng phát hành**: khó tái tạo kết quả sau này. Hãy lưu version, commit, fixture và báo cáo gate.

## Checklist trước khi phát hành project template

- [ ] Metadata và schema của template hợp lệ.
- [ ] Đầu vào có kiểu, miền giá trị, giá trị mặc định và quy tắc xác thực rõ ràng.
- [ ] Có fixture cho happy path, nhánh điều kiện, biên và đầu vào không hợp lệ.
- [ ] Generated project có đúng file, đường dẫn và nội dung cần thiết.
- [ ] Placeholder còn lại được kiểm tra theo allowlist.
- [ ] Build chạy trong môi trường sạch và có thể tái lập.
- [ ] Unit, integration và smoke tests phù hợp với loại dự án.
- [ ] Dependency, secret, source code và container được quét theo policy.
- [ ] Manifest và cấu hình hạ tầng được kiểm tra bằng policy-as-code.
- [ ] Kiểm thử end-to-end dùng sandbox, quyền tối thiểu và có bước thu hồi tài nguyên.
- [ ] Lỗi chỉ rõ fixture, file, rule và hành động khắc phục.
- [ ] Artifact và báo cáo có provenance, quyền truy cập và thời hạn lưu giữ.
- [ ] Release gate, owner, version và kế hoạch deprecation được công bố.

Kiểm tra build, test và policy trên nội dung sinh ra biến project template thành một sản phẩm có thể tin cậy. Khi mỗi thay đổi được kiểm chứng qua các bộ đầu vào đại diện, môi trường sạch và guardrail thực tế, đội nền tảng có thể phát hành template với bằng chứng rõ ràng. Lập trình viên nhận được dự án có khả năng build, kiểm thử và vận hành theo lộ trình chuẩn ngay từ bước khởi đầu.
