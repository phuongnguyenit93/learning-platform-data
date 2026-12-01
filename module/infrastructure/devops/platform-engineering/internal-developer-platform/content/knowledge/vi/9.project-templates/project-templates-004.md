# Tham chiếu thành phần dùng chung thay vì sao chép mọi nội dung vào dự án

Project template giúp lập trình viên khởi tạo một dự án mới với cấu trúc, cấu hình và quy trình làm việc đã được tổ chức chuẩn hóa. Tuy nhiên, một template tốt không nên biến mỗi dự án được tạo ra thành một bản sao độc lập của toàn bộ pipeline, chính sách bảo mật, cấu hình triển khai, thư viện nền tảng và tài liệu dùng chung. Khi những thành phần đó được sao chép vào hàng trăm repository, mỗi bản sao sẽ dần khác nhau và platform team phải sửa cùng một vấn đề ở nhiều nơi.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, project template là một phần của trải nghiệm self-service. Template cần tạo ra phần khung riêng của ứng dụng và kết nối dự án với những năng lực dùng chung do platform quản lý. Nhờ tham chiếu các thành phần có phiên bản, nhóm phát triển có thể nhận cải tiến chung, còn platform team duy trì một số nguồn chuẩn có thể tái sử dụng.

Điều này không có nghĩa mọi tệp đều phải nằm trong một repository trung tâm. Mã nguồn và quyết định đặc thù của ứng dụng vẫn thuộc dự án. Nguyên tắc là chọn đúng phần cần được chia sẻ, công bố hợp đồng và phiên bản rõ ràng, rồi thiết kế cách cập nhật để các dự án không bị bất ngờ.

## 1. Project template tạo điểm khởi đầu, không phải bản sao của cả platform

Project template là bộ mô tả và tài nguyên dùng để khởi tạo một dự án theo quy ước chung. Một template có thể tạo repository, cấu trúc thư mục, mã khởi đầu, file cấu hình, kiểm thử mẫu, tài liệu onboarding, metadata catalog và pipeline ban đầu.

Sau khi tạo dự án, cần phân biệt hai vai trò:

- **Template generator:** tạo bộ khung ban đầu, điền thông tin riêng của dự án và thiết lập các tham chiếu cần thiết.
- **Shared components:** những thành phần được nhiều dự án sử dụng và được quản lý theo vòng đời riêng, chẳng hạn workflow build, policy, IaC module, base image, thư viện, action hoặc cấu hình quan sát.

Template có thể được cập nhật và phát hành phiên bản mới cho các dự án được tạo sau này. Nhưng repository đã được sinh ra không nhất thiết phải phụ thuộc vào repository template mỗi khi build hoặc deploy. Các tham chiếu sau khởi tạo nên trỏ đến artifact hoặc giao diện dùng chung có hợp đồng và phiên bản ổn định.

Một dự án mới có thể nhận bộ khung từ template phiên bản 3.2, sau đó tham chiếu pipeline build phiên bản 2.8, policy bảo mật phiên bản 1.6 và module triển khai phiên bản 4.1. Các thành phần đó có thể được nâng cấp độc lập theo quy trình tương thích.

## 2. Phân biệt nội dung nên sao chép và thành phần nên tham chiếu

Không phải mọi nội dung lặp lại đều nên được tham chiếu. Quyết định phụ thuộc vào quyền sở hữu, tần suất thay đổi, mức độ dùng chung và yêu cầu tự chủ của dự án.

| Loại nội dung | Cách tổ chức thường phù hợp | Lý do |
|---|---|---|
| Mã nguồn khởi đầu của ứng dụng | Sinh vào repository dự án | Nhóm cần sở hữu và thay đổi theo domain |
| Tên service, owner, domain, mô tả | Lưu trong metadata dự án | Giá trị riêng và cần được review cùng dự án |
| Unit test và test nghiệp vụ mẫu | Sinh vào dự án rồi nhóm phát triển duy trì | Phản ánh hợp đồng và hành vi riêng |
| Pipeline build/deploy chuẩn | Tham chiếu reusable workflow hoặc pipeline template có version | Sửa một nơi và nhiều dự án có thể nhận bản cập nhật |
| Policy bảo mật dùng chung | Tham chiếu policy pack hoặc kiểm tra tập trung | Cần nhất quán và có owner chuyên trách |
| IaC module phổ biến | Tham chiếu module đã phát hành | Tái sử dụng, versioning và kiểm soát thay đổi |
| Base container image | Tham chiếu image theo tag và digest | Nhận bản vá theo quy trình có kiểm soát |
| Cấu hình logging/metrics chuẩn | Tham chiếu package, module hoặc preset | Tránh mỗi dự án định nghĩa khác nhau |
| Tài liệu hướng dẫn chung | Liên kết đến tài liệu trung tâm có version hoặc trang ổn định | Tránh bản sao nhanh chóng lỗi thời |
| Cấu hình đặc thù của service | Giữ trong dự án | Gắn với lựa chọn và trách nhiệm của owner |

Một tiêu chí thực dụng: nếu nội dung cần được thay đổi đồng bộ ở nhiều dự án vì một lý do chung, hãy xem xét quản lý nó như thành phần dùng chung. Nếu nội dung thể hiện hành vi, dữ liệu hoặc quyết định riêng của một ứng dụng, nó nên thuộc dự án đó.

### 2.1. Những gì nên được sinh vào dự án

Các tệp cần được tùy chỉnh ngay khi tạo dự án thường nên được sinh trực tiếp:

- Package hoặc module khởi đầu của ứng dụng.
- Tên service, domain, owner và mô tả.
- API contract ban đầu thuộc ứng dụng.
- Cấu trúc thư mục và test nghiệp vụ mẫu.
- File cấu hình riêng theo môi trường.
- README chứa hướng dẫn chạy cục bộ và thông tin riêng của repository.
- Metadata catalog mô tả service và các dependency đã khai báo.

Những nội dung này phải có thể chỉnh sửa độc lập. Việc cập nhật template sau đó không nên âm thầm ghi đè mã nguồn hoặc cấu hình đã được nhóm phát triển thay đổi.

### 2.2. Những gì nên được tham chiếu

Các thành phần có logic kỹ thuật dùng chung và cần được duy trì tập trung thường phù hợp với mô hình tham chiếu:

- Workflow build, scan, test và deploy.
- Reusable action hoặc task cho pipeline.
- Policy pack về bảo mật, compliance và chất lượng.
- Terraform/OpenTofu module hoặc module hạ tầng tương đương.
- Base image và runtime image đã được kiểm tra.
- Thư viện platform client, SDK hoặc package chuẩn.
- Cấu hình telemetry, dashboard và alert template.
- Tài liệu chuẩn, hướng dẫn vận hành và runbook dùng chung.

Tham chiếu giúp tránh phân nhánh không cần thiết, nhưng chỉ hiệu quả khi thành phần có API hoặc giao diện cấu hình ổn định, được phát hành phiên bản và có owner hỗ trợ.

## 3. Kiến trúc tham chiếu thành phần dùng chung

Một mô hình phổ biến gồm ba lớp:

1. **Template catalog:** công bố template, mô tả người dùng mục tiêu, đầu vào, phiên bản và capability mà template tạo ra.
2. **Shared component registry:** lưu workflow, package, policy, module, image và các artifact đã phát hành.
3. **Project repository:** giữ mã nguồn và cấu hình đặc thù, đồng thời khai báo phiên bản của thành phần dùng chung mà dự án sử dụng.

Khi lập trình viên chọn template, generator tạo dự án và ghi lại nguồn template cùng phiên bản. Những thành phần được chia sẻ được khai báo thành dependency. Pipeline tải đúng phiên bản, kiểm tra integrity và thực thi theo quyền được cấp.

~~~mermaid
flowchart TD
    DEV[Developer] --> PORTAL[Developer portal]
    PORTAL --> TEMPLATE[Project template catalog]
    TEMPLATE --> GEN[Template generator]
    GEN --> PROJECT[Project repository]
    GEN --> PROVENANCE[Template ID and version]

    REG[Shared component registry] --> PIPE[Project pipeline]
    PROJECT --> PIPE
    PROVENANCE --> PROJECT
    PIPE --> BUILD[Build and test]
    PIPE --> POLICY[Shared policy checks]
    PIPE --> DEPLOY[Deployment workflow]
    BUILD --> ARTIFACT[Application artifact]
    POLICY --> DEPLOY
    DEPLOY --> RUNTIME[Application runtime]
~~~

Sơ đồ cho thấy template generator chỉ cần tạo dự án và thiết lập các tham chiếu. Pipeline sử dụng những thành phần được phát hành trong registry. Mỗi dự án vẫn giữ quyền sở hữu mã nguồn và cấu hình riêng.

Không nhất thiết phải xây một registry mới. Có thể dùng package registry, artifact repository, source repository, OCI registry hoặc hệ thống quản lý pipeline hiện có. Điều quan trọng là có định danh, version, quyền truy cập, integrity và chính sách lưu giữ rõ ràng.

## 4. Chọn cơ chế tham chiếu phù hợp với từng thành phần

Mỗi loại thành phần có cách phân phối khác nhau. Không nên ép tất cả vào một cơ chế duy nhất.

| Thành phần | Cơ chế tham chiếu thường dùng | Điều cần kiểm soát |
|---|---|---|
| Reusable CI workflow | Gọi workflow trung tâm theo version hoặc commit | Quyền pipeline, version và tương thích |
| CI action/plugin | Khai báo dependency trong pipeline | Pin commit hoặc artifact đã xác minh |
| Package/thư viện | Package manager và lockfile | Version, checksum, nguồn registry |
| IaC module | Module registry với version constraint | Provider compatibility, state và migration |
| Container base image | Image reference theo digest | Provenance, scan và chính sách cập nhật |
| Policy pack | Policy registry hoặc pipeline policy reference | Version, enforcement mode và exception |
| Helm chart/deployment bundle | Chart registry với version | Values schema, compatibility và rollback |
| Tài liệu chung | Link hoặc documentation package có version | Tính ổn định của URL và phiên bản hướng dẫn |
| Template nguồn | Template catalog và generator | Template ID, release version và provenance |

### 4.1. Reusable workflow

Thay vì sao chép toàn bộ các bước build, scan và deploy vào từng repository, dự án có thể gọi workflow được quản lý tập trung. Repository ứng dụng chỉ cung cấp các đầu vào như đường dẫn source, runtime, environment và policy profile.

Ví dụ minh họa theo cú pháp workflow reusable:

~~~yaml
name: Build and deploy

on:
  push:
    branches: [main]
  workflow_dispatch:

jobs:
  delivery:
    uses: platform-engineering/workflows/.github/workflows/service-delivery.yml@<verified-commit-sha>
    with:
      service_name: checkout-api
      runtime_profile: standard-container
      deployment_environment: staging
~~~

Giá trị verified-commit-sha cần được thay bằng commit SHA đã kiểm tra của workflow được phê duyệt. Không nên dùng nhánh thay đổi liên tục làm tham chiếu cho pipeline production vì cùng một commit ứng dụng có thể chạy logic build khác nhau vào hai thời điểm. Nếu workflow thực sự cần secret, chỉ truyền các secret được chỉ định và cần thiết cho tác vụ; không kế thừa toàn bộ secret của repository theo mặc định.

### 4.2. Package và thư viện

Nếu nhiều service dùng chung client hoặc SDK, hãy phát hành thành package có version. Dự án khai báo dependency và lockfile ghi lại phiên bản thực tế đã phân giải.

Ví dụ:

~~~json
{
  "dependencies": {
    "@platform/service-client": "2.4.1",
    "@platform/telemetry": "3.1.0"
  }
}
~~~

Package manager cần lockfile tương ứng để tái lập cây dependency. Chỉ khai báo version range rộng mà không lưu lockfile có thể khiến hai lần build lấy các dependency bắc cầu khác nhau.

### 4.3. Infrastructure module

Module hạ tầng dùng chung nên được công bố qua registry hoặc nguồn có kiểm soát. Dự án truyền các biến có ý nghĩa như môi trường, kích thước workload, phân loại dữ liệu và profile availability. Module quyết định cách triển khai resource theo chuẩn đã công bố.

~~~hcl
module "service_runtime" {
  source  = "registry.example.internal/platform/service-runtime"
  version = "4.1.2"

  service_name = "checkout-api"
  environment = "production"
  profile     = "standard"
}
~~~

Version module cần tương thích với provider, toolchain và quy trình quản lý state. Một thay đổi có thể thay thế resource hoặc yêu cầu migration; vì vậy không thể coi nâng version module chỉ là thay một con số.

### 4.4. Base image

Container base image là một dependency có ảnh hưởng đến hệ điều hành, runtime, thư viện hệ thống và bề mặt lỗ hổng của ứng dụng. Dự án nên dùng image đã được phê duyệt và pin bằng digest cho build tái lập.

~~~dockerfile
FROM registry.example.internal/platform/node-runtime:22@sha256:<approved-image-digest>

WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
CMD ["node", "server.js"]
~~~

Digest trong ví dụ là placeholder. Image tag giúp con người nhận diện release; digest xác định nội dung image cụ thể. Platform có thể phát hành tag mới sau khi vá lỗi và tạo pull request để dự án nâng digest theo quy trình.

## 5. Versioning: tham chiếu phải xác định được phiên bản

Một tham chiếu chỉ hữu ích nếu người dùng biết chính xác thành phần nào sẽ được tải. Nếu một dự án tham chiếu nhánh main hoặc tag mutable, nội dung có thể thay đổi mà không có commit nào trong repository ứng dụng.

Các nguyên tắc nên áp dụng:

- Dùng version cụ thể cho package, module, chart và artifact.
- Pin commit SHA cho reusable workflow hoặc action khi hệ sinh thái hỗ trợ.
- Pin image bằng digest cho build cần tái lập.
- Dùng lockfile để cố định dependency đã phân giải.
- Ghi version của template đã tạo dự án.
- Lưu changelog và compatibility information cho mỗi release.
- Không tự động nâng dependency production lên phiên bản chưa được kiểm tra.

Semantic Versioning có thể giúp người dùng hiểu mức độ thay đổi khi nhà phát hành tuân thủ đúng quy ước:

- **PATCH:** sửa lỗi hoặc cập nhật tương thích, không đổi contract công khai.
- **MINOR:** bổ sung chức năng tương thích ngược.
- **MAJOR:** thay đổi có thể phá vỡ consumer hoặc cần migration.

Version number không tự chứng minh tính tương thích. Cần có contract test, compatibility matrix và tài liệu migration để xác nhận.

### 5.1. Pinning và floating reference

| Kiểu tham chiếu | Ví dụ | Khi phù hợp |
|---|---|---|
| Pin chính xác | Version 2.4.1 hoặc digest | Production, build tái lập, release cần audit |
| Version range có lockfile | ^2.4.0 cùng lockfile | Phát triển package khi có quy trình cập nhật lock |
| Floating tag | stable hoặc latest | Demo, thử nghiệm hoặc môi trường có kiểm soát chặt |
| Branch reference | main | Phát triển workflow nội bộ, không phù hợp làm mặc định production |
| Commit SHA | SHA đã xác minh | Workflow/action cần bất biến theo nội dung |

Không nên nhầm version range với version đã được cố định. Nếu không có lockfile hoặc cơ chế resolution được ghi lại, version range có thể cho kết quả khác nhau ở những lần build sau.

### 5.2. Reproducible build

Một build có thể tái lập khi cùng source, dependency và toolchain được phân giải về cùng đầu vào có thể xác định. Điều này đòi hỏi pinning dependency, lockfile, base image digest, toolchain version và cấu hình build.

Cần ghi lại provenance của artifact: commit source, workflow version, dependency versions, builder identity và thời điểm tạo. Khi điều tra một artifact production, nhóm cần biết nó được tạo bằng phiên bản thành phần dùng chung nào.

## 6. Cập nhật thành phần dùng chung mà không tạo bất ngờ

Tham chiếu giúp quản lý tập trung, nhưng không tự động cập nhật mọi dự án một cách an toàn. Cần có cơ chế phát hành, thông báo và migration.

Một vòng đời cập nhật điển hình:

1. Platform team thay đổi thành phần dùng chung trong repository nguồn.
2. Chạy unit test, integration test, policy test và contract test.
3. Phát hành phiên bản mới cùng changelog và compatibility notes.
4. Đưa phiên bản vào môi trường thử nghiệm hoặc một nhóm dự án pilot.
5. Tạo pull request tự động cho các dự án cần nâng cấp.
6. Chạy CI của từng consumer để kiểm tra tương thích.
7. Owner dự án review, merge và triển khai theo quy trình release.
8. Theo dõi lỗi sau nâng cấp và rollback hoặc phát hành bản sửa nếu cần.

Không nên thay đổi nội dung của version đã phát hành. Nếu phát hiện lỗi trong release, hãy phát hành version mới và thông báo rõ dự án nào cần nâng cấp.

### 6.1. Automated update pull request

Một bot như dependency update service có thể theo dõi version mới và mở pull request cho repository sử dụng shared component. Pull request nên có:

- Phiên bản cũ và phiên bản mới.
- Changelog và mức độ thay đổi.
- Dependency hoặc workflow bị ảnh hưởng.
- Kết quả compatibility test.
- Migration step nếu có.
- Hướng dẫn rollback.

Tự động tạo pull request thường an toàn hơn tự động merge mọi thay đổi. Các cập nhật patch đã được kiểm chứng có thể được xử lý nhanh theo chính sách tổ chức; thay đổi major hoặc policy ảnh hưởng production cần review phù hợp.

### 6.2. Staged rollout

Một thay đổi chung có thể ảnh hưởng hàng trăm dự án. Nên phát hành theo nhóm:

- Nhóm pilot gồm service nội bộ của platform team.
- Một số dự án đại diện cho các runtime và framework khác nhau.
- Nhóm dự án thông thường.
- Workload trọng yếu hoặc có yêu cầu tuân thủ riêng sau khi đã xác nhận tương thích.

Theo dõi tỷ lệ build thành công, lỗi triển khai, số consumer đã nâng cấp và phản hồi người dùng. Có thể tạm dừng rollout khi xuất hiện lỗi chung.

## 7. Xử lý breaking change và ngoại lệ

Một thành phần dùng chung có thể cần thay đổi API, input, output hoặc hành vi. Nếu thay đổi không tương thích, cần kế hoạch migration.

Kế hoạch nên xác định:

- Phiên bản hiện tại và phiên bản thay thế.
- Consumer bị ảnh hưởng.
- Lý do thay đổi và lợi ích.
- Các bước chỉnh sửa dự án.
- Thời hạn hỗ trợ phiên bản cũ.
- Kiểm thử cần chạy.
- Cách rollback nếu migration thất bại.
- Owner có thể hỗ trợ.

Không nên giữ vô thời hạn mọi version cũ vì platform team sẽ phải duy trì nhiều nhánh và bề mặt bảo mật. Nhưng cũng không nên ngừng hỗ trợ đột ngột khi consumer chưa có đường di chuyển khả thi.

### 7.1. Ngoại lệ có kiểm soát

Một dự án có thể cần phiên bản cũ hoặc một thành phần khác vì yêu cầu kỹ thuật, hợp đồng khách hàng hay ràng buộc migration. Ngoại lệ cần:

- Lý do rõ ràng và owner chịu trách nhiệm.
- Phạm vi áp dụng và thời hạn xem xét.
- Đánh giá rủi ro bảo mật và vận hành.
- Kế hoạch quay lại phiên bản chuẩn hoặc thay thế.
- Ghi nhận trong metadata để platform có thể theo dõi.

Ngoại lệ nên là một quyết định có thể kiểm tra, không phải một nhánh cấu hình không được ai quản lý.

## 8. Ownership: ai quản lý nguồn dùng chung và ai quản lý consumer?

Tham chiếu thành phần tạo quan hệ phụ thuộc. Cần xác định trách nhiệm ở cả phía provider và consumer.

| Trách nhiệm | Platform component owner | Application team |
|---|---|---|
| Thiết kế contract | Định nghĩa API, input, output và compatibility | Cung cấp nhu cầu và phản hồi |
| Phát hành version | Kiểm thử, publish, changelog và support policy | Chọn version và nâng cấp |
| Bảo mật nguồn | Bảo vệ repository, registry, pipeline và artifact | Dùng tham chiếu được phê duyệt và bảo vệ credential |
| Migration | Tài liệu hóa và cung cấp công cụ chuyển đổi | Điều chỉnh cấu hình và kiểm thử service |
| Vận hành | Theo dõi registry/workflow dùng chung và xử lý lỗi phía provider | Theo dõi consumer pipeline và hành vi ứng dụng |
| Deprecation | Thông báo, thời hạn và giải pháp thay thế | Lập kế hoạch di chuyển và xác nhận hoàn tất |
| Ngoại lệ | Review và ghi nhận quyết định | Đưa lý do, owner và thời hạn |

Platform team cần có owner cho từng shared component. Một thư viện hoặc workflow không có người chịu trách nhiệm sẽ nhanh chóng trở thành dependency không được duy trì.

## 9. Bảo mật chuỗi cung ứng của thành phần dùng chung

Một thành phần dùng chung có thể được tiêu thụ bởi rất nhiều dự án. Nếu nguồn bị xâm phạm hoặc một release độc hại được phát hành, tác động có thể lan rộng. Vì vậy, bảo vệ shared component có hiệu ứng nhân lên trên toàn tổ chức.

Các kiểm soát cần xem xét:

- Bảo vệ branch và yêu cầu review cho thay đổi quan trọng.
- Giới hạn quyền publish package, image, module và workflow.
- Dùng CI identity ngắn hạn thay cho credential dài hạn khi có thể.
- Quét dependency và artifact trước khi phát hành.
- Sinh SBOM cho artifact cần quản lý.
- Ký artifact hoặc phát hành provenance theo khả năng của hệ sinh thái.
- Xác minh nguồn, version và digest trước khi sử dụng.
- Giới hạn quyền pipeline được gọi từ dự án consumer.
- Không truyền secret rộng qua workflow reusable nếu không cần.
- Theo dõi lỗ hổng trong version đang được các dự án sử dụng.

### 9.1. Không để tham chiếu trở thành đường thực thi không kiểm soát

Một workflow trung tâm có thể chạy với quyền truy cập repository hoặc cloud. Nếu consumer truyền input tùy ý hoặc workflow nhận secret quá rộng, shared workflow có thể trở thành đường nâng quyền.

Cần xác định rõ input được phép, quyền token, môi trường được triển khai, cách phê duyệt và nguồn artifact. Workflow dùng chung nên chạy với quyền tối thiểu và tách bước build không tin cậy khỏi bước deploy có quyền production.

### 9.2. Registry và tính sẵn sàng

Build không nên phụ thuộc vào một repository cá nhân hoặc nguồn không có cam kết lưu trữ. Shared artifact cần registry có quyền truy cập, retention và backup phù hợp. Có thể dùng cache hoặc mirror để giảm phụ thuộc mạng và bảo vệ khả năng build khi upstream tạm thời không truy cập được.

Với artifact đã pin, cần giữ artifact đủ lâu để tái dựng release cũ hoặc thực hiện rollback. Xóa version đang được production consumer sử dụng có thể làm build và khôi phục thất bại.

## 10. Giữ khả năng build khi thành phần trung tâm gặp sự cố

Tham chiếu trung tâm tạo lợi ích tái sử dụng nhưng cũng tạo dependency. Cần quyết định phần nào phải tải ở mỗi lần build và phần nào có thể cache hoặc đóng gói.

Một số nguyên tắc:

- Cache artifact theo version hoặc digest, không cache bằng tên mutable.
- Mirror các dependency quan trọng nếu yêu cầu build liên tục.
- Không yêu cầu project template repository phải online trong lúc build ứng dụng nếu không cần thiết.
- Tách control plane quản lý template khỏi runtime path của ứng dụng.
- Định nghĩa thời gian lưu artifact và cách khôi phục registry.
- Có fallback được kiểm soát cho nguồn không khả dụng.
- Theo dõi availability và latency của registry/workflow trung tâm.

Nếu reusable workflow không tải được, pipeline nên báo rõ dependency nào lỗi và có thể retry theo giới hạn. Không nên âm thầm chuyển sang một bản workflow khác vì điều đó phá vỡ tính tái lập.

## 11. Ghi nhận dependency trong repository dự án

Mỗi dự án cần có một nơi dễ tìm để xem những shared component đang được sử dụng. Có thể dùng manifest, lockfile, pipeline configuration hoặc metadata catalog.

Ví dụ manifest minh họa:

~~~yaml
platform:
  template:
    id: backend-service
    version: 3.2.0
  components:
    build_workflow:
      ref: platform-workflows/service-delivery
      version: 2.8.1
      commit: <verified-commit-sha>
    security_policy:
      ref: platform-policies/service-baseline
      version: 1.6.0
    runtime_module:
      ref: platform-modules/service-runtime
      version: 4.1.2
    base_image:
      ref: registry.example.internal/platform/node-runtime
      digest: sha256:<approved-image-digest>
  owner:
    team: commerce
    service: checkout-api
~~~

Manifest này chỉ là ví dụ về cách ghi nhận dependency. Schema thực tế cần được xác định và kiểm tra tự động. Không đưa secret hoặc credential vào manifest. Nếu cùng thông tin đã có trong package lockfile hoặc pipeline config, tránh tạo nhiều nguồn có thể mâu thuẫn; manifest nên tập trung vào metadata quản trị và liên kết đến nơi lưu version chính xác.

### 11.1. Provenance của dự án được sinh ra

Ngay khi generator tạo repository, nên ghi nhận:

- Template ID.
- Template version.
- Thời điểm sinh dự án.
- Phiên bản generator nếu cần truy vết.
- Các lựa chọn capability/profile ban đầu.
- Các shared component được tham chiếu.

Thông tin này giúp platform team xác định dự án được tạo từ template nào khi cần gửi bản cập nhật hoặc xử lý migration. Nó cũng giúp nhóm ứng dụng hiểu nguồn gốc của các file khởi tạo.

## 12. Tránh hai cực đoan: sao chép mọi thứ và tham chiếu mọi thứ

Sao chép tất cả làm tăng số bản khác nhau cần duy trì. Nhưng tham chiếu mọi thứ cũng có thể khiến dự án phụ thuộc quá nhiều vào platform, khó hoạt động độc lập và khó phát triển riêng.

Một số nội dung có thể được sinh vào dự án rồi trở thành sở hữu của nhóm, ví dụ API skeleton hoặc cấu hình riêng. Một số nội dung cần luôn được dùng chung để bảo đảm kiểm soát, ví dụ policy bắt buộc hoặc quy trình ký artifact. Một số thành phần có thể kết hợp: template sinh file cấu hình mặc định, sau đó file đó tham chiếu module hoặc policy trung tâm.

### 12.1. Ma trận quyết định

| Câu hỏi | Nếu câu trả lời là có | Hướng tổ chức |
|---|---|---|
| Nội dung có khác nhau theo domain/service không? | Có | Giữ trong dự án hoặc sinh thành file riêng |
| Nhiều dự án cần cùng một logic và cùng cách cập nhật? | Có | Xem xét shared component |
| Thay đổi cần được áp dụng bắt buộc vì security/compliance? | Có | Policy hoặc enforcement tập trung |
| Người dùng cần tùy chỉnh sâu theo ứng dụng? | Có | Cung cấp input/extension point có giới hạn |
| Component có contract và version ổn định? | Không | Chuẩn hóa contract trước khi chia sẻ |
| Build cần tái lập và audit? | Có | Pin version, digest, commit và lockfile |
| Nguồn trung tâm có thể trở thành điểm lỗi? | Có | Cache, mirror, retention và fallback |
| Thành phần chỉ dùng một lần khi bootstrap? | Có | Sinh vào dự án và ghi provenance |

### 12.2. Ví dụ về một lựa chọn kết hợp

Template backend có thể sinh:

- Mã nguồn HTTP server tối thiểu.
- File khai báo owner, domain và mô tả service.
- Unit test mẫu.
- README riêng cho service.
- Workflow gọi pipeline chuẩn.
- Dependency đến thư viện logging dùng chung.
- Tham chiếu policy baseline.
- Module triển khai runtime theo profile.

Như vậy, phần mô tả và mã nguồn riêng nằm cùng repository; các quy trình và chính sách lặp lại được quản lý tập trung. Nhóm phát triển có thể thay đổi logic nghiệp vụ mà không fork pipeline hoặc policy.

## 13. Cập nhật template nguồn và cập nhật dự án đã được tạo là hai việc khác nhau

Khi platform team phát hành template phiên bản mới, những dự án tạo sau đó sẽ dùng template mới. Các dự án đã được tạo không tự động nhận thay đổi vì generator thường chỉ chạy lúc bootstrap.

Cần có chiến lược riêng:

- **New project path:** template mới được dùng mặc định cho dự án mới.
- **Existing project path:** bot hoặc workflow mở pull request nâng shared component; migration tool xử lý thay đổi cấu trúc khi cần.
- **Mandatory control path:** policy bắt buộc có thể được thực thi tập trung trong pipeline hoặc runtime, theo hợp đồng đã công bố.
- **Optional improvement path:** cải tiến trải nghiệm hoặc cấu hình có thể được nhóm ứng dụng áp dụng theo kế hoạch.

Không nên kỳ vọng việc phát hành template mới sẽ tự cập nhật tất cả repository cũ. Nếu một thay đổi cần áp dụng cho consumer hiện tại, phải có cơ chế phân phối và kiểm chứng rõ.

## 14. Đo lường hiệu quả của mô hình tham chiếu

Mục tiêu không chỉ là giảm số dòng YAML bị lặp. Cần đo xem mô hình có giúp platform team phát hành cải tiến an toàn và giúp nhóm ứng dụng duy trì dự án dễ hơn không.

| Chỉ số | Điều cần đánh giá |
|---|---|
| Shared component adoption | Bao nhiêu dự án sử dụng phiên bản chuẩn được hỗ trợ |
| Version drift | Bao nhiêu dự án đang dùng phiên bản cũ hoặc không còn hỗ trợ |
| Update lead time | Thời gian từ lúc release component đến khi consumer nâng cấp |
| Update success rate | Tỷ lệ pull request nâng cấp vượt CI và được triển khai thành công |
| Duplicate configuration | Mức giảm cấu hình/pipeline được sao chép giữa các repository |
| Maintenance effort | Công sức platform team dùng để sửa cùng một lỗi ở nhiều dự án |
| Build reproducibility | Tỷ lệ build có thể xác định lại cùng dependency và toolchain |
| Supply-chain findings | Lỗ hổng hoặc vi phạm provenance trong shared artifacts |
| Registry availability | Khả năng tải và sử dụng artifact dùng chung |
| Developer satisfaction | Mức dễ hiểu, dễ nâng cấp và mức tự chủ của nhóm ứng dụng |

Cần xem xét cả chi phí phối hợp. Một component tập trung có thể giảm trùng lặp nhưng tạo nhiều pull request nâng cấp cùng lúc. Nếu API thay đổi thường xuyên hoặc tài liệu kém, nhóm ứng dụng sẽ mất thời gian xử lý migration. Shared component chỉ tạo giá trị khi lợi ích tái sử dụng lớn hơn chi phí phụ thuộc và cập nhật.

## 15. Những sai lầm thường gặp

### 15.1. Sao chép pipeline vào mọi repository

Mỗi dự án có một bản pipeline riêng khiến bản vá bảo mật, cải tiến cache và thay đổi runner phải được thực hiện nhiều lần. Hãy đưa logic chung vào reusable workflow hoặc component có version.

### 15.2. Dùng tham chiếu mutable trong production

Tham chiếu branch hoặc tag có thể thay đổi làm cùng một commit ứng dụng chạy kết quả khác nhau. Pin version hoặc digest đã xác minh và ghi lại provenance.

### 15.3. Cho rằng template mới tự cập nhật dự án cũ

Template generator thường chỉ chạy lúc tạo dự án. Cần automated update, migration workflow hoặc policy enforcement riêng cho consumer hiện hữu.

### 15.4. Đưa logic nghiệp vụ vào shared component

Nếu workflow hoặc thư viện chung chứa quy tắc riêng của một domain, các dự án khác phải gánh cấu hình không liên quan. Hãy giữ domain behavior ở application và cung cấp extension point khi có nhu cầu dùng chung thực sự.

### 15.5. Tạo một repository trung tâm khổng lồ

Gom mọi thứ vào một kho duy nhất không tự động làm việc quản trị dễ hơn. Cần phân ranh giới theo loại component, owner, release cadence và contract. Có thể dùng nhiều repository nhưng công bố qua registry thống nhất.

### 15.6. Không kiểm thử consumer compatibility

Một workflow có thể chạy trong repository của platform nhưng thất bại ở dự án dùng runtime hoặc cấu hình khác. Cần có consumer fixture hoặc mẫu dự án đại diện để kiểm tra trước khi phát hành.

### 15.7. Không giữ artifact cũ

Nếu xóa image, package hoặc workflow version đang được production sử dụng, tổ chức có thể không build lại hoặc rollback được. Retention phải phù hợp với vòng đời consumer và yêu cầu audit.

### 15.8. Tự động nâng cấp không có giới hạn

Tự động merge mọi version mới có thể đưa breaking change hoặc thay đổi hành vi vào production. Cần policy theo mức độ thay đổi, kết quả kiểm thử và criticality của consumer.

## 16. Lộ trình triển khai

Có thể áp dụng theo các bước:

1. **Kiểm kê phần bị sao chép:** tìm pipeline, policy, IaC module, base image và cấu hình lặp lại trong các repository.
2. **Chọn một nhóm component có giá trị dùng chung cao:** thường là build/deploy workflow, security checks hoặc runtime module.
3. **Xác định owner và contract:** mô tả input/output, versioning, compatibility, support và deprecation.
4. **Đóng gói và phát hành:** đưa component vào registry hoặc nguồn có kiểm soát, có version bất biến và provenance.
5. **Cập nhật project template:** sinh mã nguồn riêng và khai báo tham chiếu đến component đã phát hành.
6. **Thử nghiệm với dự án đại diện:** kiểm tra nhiều runtime, framework, môi trường và mức criticality.
7. **Thiết lập update automation:** mở pull request nâng version, chạy consumer test và cung cấp migration notes.
8. **Theo dõi adoption và drift:** xác định dự án chưa nâng cấp, dependency lỗi thời và ngoại lệ cần xem xét.
9. **Mở rộng có kiểm soát:** chỉ chia sẻ thêm component khi có owner, nhu cầu lặp lại và contract đủ ổn định.

Bắt đầu từ một pipeline hoặc policy được nhiều dự án dùng thường tạo kết quả dễ đo. Sau khi quy trình phát hành và nâng cấp hoạt động tốt, có thể mở rộng sang module hạ tầng, package và base image.

## 17. Nguyên tắc thực hành

- Dùng template để tạo phần khung và thông tin riêng của dự án; dùng shared component cho logic kỹ thuật cần duy trì chung.
- Phân biệt nội dung được sinh vào repository với dependency được tham chiếu sau khi bootstrap.
- Mỗi shared component cần owner, contract, version, changelog và chính sách hỗ trợ.
- Pin version, commit SHA hoặc digest phù hợp; dùng lockfile và provenance để tái lập build.
- Không sửa nội dung của release đã phát hành; phát hành version mới khi có thay đổi.
- Tạo automated update pull request và kiểm tra consumer trước khi nâng cấp.
- Quản lý breaking change bằng migration plan, deprecation window và ngoại lệ có thời hạn.
- Bảo vệ repository, registry, pipeline và artifact vì một component dùng chung có thể ảnh hưởng nhiều dự án.
- Cache hoặc mirror dependency quan trọng và giữ artifact đủ lâu cho rollback, audit và tái dựng.
- Đo adoption, version drift, update success, maintenance effort và trải nghiệm lập trình viên.

Tham chiếu thành phần dùng chung giúp project template tạo ra những dự án nhất quán mà không nhân bản toàn bộ cách làm của platform vào từng repository. Mã nguồn, metadata và quyết định nghiệp vụ vẫn thuộc nhóm ứng dụng; pipeline, policy, module, package và artifact kỹ thuật được chia sẻ có thể phát hành, kiểm thử và cập nhật tập trung. Khi mỗi tham chiếu có version rõ ràng, owner và lộ trình nâng cấp, tổ chức vừa giảm công việc lặp lại vừa giữ được khả năng tái lập, kiểm soát bảo mật và quyền tự chủ của từng nhóm phát triển.

