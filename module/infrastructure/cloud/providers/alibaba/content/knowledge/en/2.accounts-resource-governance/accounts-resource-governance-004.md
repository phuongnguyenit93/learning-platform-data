# Thiết kế tài khoản cho môi trường phát triển, kiểm thử và sản xuất

## 1. Vì sao cấu trúc tài khoản là quyết định kiến trúc?

Trên Alibaba Cloud, tài khoản không chỉ là nơi đăng nhập để tạo máy ảo. Tài khoản còn là một **ranh giới quản trị** liên quan đến quyền truy cập, tài nguyên, quota, hóa đơn, nhật ký hoạt động và phạm vi ảnh hưởng khi xảy ra lỗi. Nếu để ứng dụng thử nghiệm, kiểm thử và sản xuất dùng chung một tài khoản mà không có thiết kế chặt chẽ, một thao tác sai có thể ảnh hưởng đến dữ liệu hoặc hệ thống phục vụ khách hàng.

Ví dụ: lập trình viên chạy script dọn tài nguyên đã hết hạn. Nếu cùng credential có quyền xóa database ở mọi môi trường và script chọn nhầm region, sự cố có thể ảnh hưởng trực tiếp đến production. Tổ chức tài khoản hợp lý giúp hạn chế **blast radius** (phạm vi ảnh hưởng), làm rõ ai được làm gì, dễ phân bổ chi phí và giảm khả năng nhầm lẫn giữa môi trường.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud qua các dịch vụ tài khoản, phân quyền, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và tích hợp sự kiện. Bài thuộc chương **Tài khoản và quản trị tài nguyên** này tập trung vào cách phân chia tài khoản để hỗ trợ hạ tầng **an toàn, mở rộng được, quan sát được và kiểm soát chi phí được** trong cả chu kỳ phát triển phần mềm.

Sau bài học, người học có thể:

- Phân biệt **Alibaba Cloud account**, **RAM identity**, **Resource Directory**, **resource group** và **tag**.
- Đề xuất mô hình account cho development (dev), testing/staging (test) và production (prod), lý giải các đánh đổi.
- Thiết kế đường truy cập của con người và CI/CD vào đúng môi trường theo nguyên tắc ít quyền nhất.
- Tách mạng, dữ liệu, secret, nhật ký và hóa đơn theo ranh giới phù hợp.
- Mô tả quy trình mở tài khoản, đưa vào vận hành, rà soát và thu hồi tài nguyên.

## 2. Hiểu đúng các đơn vị quản trị

Các khái niệm dưới đây khác nhau về phạm vi. Không thể thay một ranh giới tài khoản bằng tag hoặc resource group rồi mặc định đạt mức cô lập tương đương.

| Khái niệm | Vai trò chính | Có tạo ranh giới tài khoản độc lập? | Ví dụ |
|---|---|---|---|
| **Alibaba Cloud account** | Chủ thể sở hữu/quản lý tài nguyên, cấu hình và quyền trong phạm vi account | **Có** | `app-prod` |
| **RAM user / RAM role / RAM policy** | Danh tính, ủy quyền và chính sách truy cập | Không; nằm trong cơ chế truy cập account | Role cho pipeline deploy production |
| **Resource Directory (RD)** | Tổ chức nhiều tài khoản theo cây quản trị, hỗ trợ kiểm soát tập trung | Quản lý các account độc lập, không gộp chúng thành một | Folder `Workloads/Production` |
| **Resource group** | Gom tài nguyên được hỗ trợ trong **một** account để quản lý, lọc, phân quyền hoặc phân bổ | Không | Nhóm `shop-payments` trong account prod |
| **Tag** | Gắn metadata dạng key/value vào tài nguyên hỗ trợ tag | Không | `environment=prod`, `owner=commerce` |
| **Region / zone** | Phạm vi địa lý và vị trí hạ tầng | Không thay thế ranh giới account | Chọn region gần người dùng, nhiều zone cho HA |
| **VPC / vSwitch** | Phân tách mạng, subnet và đường kết nối | Là ranh giới mạng, không tự tạo account mới | VPC riêng của production |

**RAM user** là danh tính được tạo bên trong account, không phải một Alibaba Cloud account độc lập. **RAM role** thường được dùng để nhận quyền tạm thời khi được assume bởi một chủ thể hợp lệ, chẳng hạn workload, nhân sự hoặc pipeline. Việc dùng role và token ngắn hạn có thể giảm nguy cơ lộ khóa truy cập cố định.

**Resource Directory** có vai trò tổ chức và quản lý nhiều account, thường có management account, các folder và member account. Một số năng lực quản trị tập trung như control policy, phân quyền truy cập tập trung, tài chính tập trung hay tổng hợp nhật ký phụ thuộc khả năng hỗ trợ, cấu hình, quyền và điều kiện sử dụng của tổ chức. **Control policy không tự cấp quyền truy cập**: một hành động vẫn cần được RAM cho phép và phải qua các lớp kiểm soát liên quan.

## 3. Phân biệt môi trường dev, test và prod

Mỗi môi trường phục vụ mục đích khác nhau; điều này phải thể hiện ở tài khoản, quyền, dữ liệu, ngân sách và quy trình thay đổi.

| Tiêu chí | Development (dev) | Testing/Staging (test) | Production (prod) |
|---|---|---|---|
| Mục tiêu | Phát triển tính năng, thử nghiệm nhanh | Kiểm thử tích hợp, hồi quy, hiệu năng và phát hành | Phục vụ người dùng và dữ liệu nghiệp vụ thật |
| Độ ổn định | Có thể reset theo kế hoạch | Cần ổn định trong đợt test | SLO và khả năng phục hồi rõ ràng |
| Dữ liệu | Giả lập hoặc dữ liệu đã loại thông tin nhạy cảm | Bộ dữ liệu kiểm thử đại diện, đã khử định danh khi lấy từ nguồn thật | Dữ liệu thật, chính sách bảo vệ và lưu giữ nghiêm ngặt |
| Quyền thao tác | Lập trình viên tương đối linh hoạt trong phạm vi dự án | Nhóm QA và pipeline theo vai trò | Deploy qua pipeline được kiểm soát; truy cập tay rất hạn chế |
| Thay đổi hạ tầng | Thường xuyên, tự động, có hạn mức | Theo kế hoạch test/release | Review, phê duyệt và có phương án rollback |
| Sao lưu, khôi phục | Theo giá trị dữ liệu thử nghiệm | Theo yêu cầu tái hiện lỗi và phép thử | RPO/RTO, backup, thử phục hồi và trách nhiệm trực vận hành |
| Chi phí | Giới hạn thấp, dọn tài nguyên ngắn hạn | Giới hạn theo chiến dịch test | Ngân sách, dự báo công suất, tối ưu có xét SLO |
| Quan sát | Lỗi ứng dụng và tiến độ phát triển | Tính đúng đắn, kết quả test, test performance | SLO, cảnh báo 24/7 theo mức độ cam kết và audit |

**Staging** có thể là một môi trường riêng với testing tổng hợp nếu sản phẩm đủ lớn. Với đội ngũ nhỏ, có thể dùng cùng account `test` nhưng chia VPC/resource group, dữ liệu và quy trình rõ ràng. Khi test tải lớn có khả năng ảnh hưởng đến kiểm thử chấp nhận, nên cân nhắc thêm account chuyên biệt.

## 4. Ba mô hình phân chia tài khoản

### 4.1. Một account cho tất cả môi trường

```text
alibaba-cloud-account
  ├── resource-group: dev
  ├── resource-group: test
  └── resource-group: prod
```

Mô hình này đơn giản khi thử nghiệm, dạy học hoặc làm POC ngắn hạn. Tuy nhiên, quota của nhiều dịch vụ, bối cảnh IAM, người quản trị, cách tra cứu tài nguyên và rủi ro cấu hình bị gom trong cùng account. Resource group và tag hỗ trợ tổ chức, nhưng **không ngăn một principal có quyền rộng thao tác xuyên các môi trường**. Nếu có dữ liệu người dùng hoặc workload sản xuất có yêu cầu độ tin cậy, tránh xem đây là cấu trúc mặc định.

### 4.2. Một account cho mỗi môi trường

```text
org-management-account
  ├── app-dev-account
  ├── app-test-account
  └── app-prod-account
```

Đây là **điểm khởi đầu đề xuất cho một ứng dụng kinh doanh**:

- Cách ly tài nguyên, IAM, cấu hình và chi phí tương đối rõ ràng.
- Tách credential và pipeline deploy theo từng account; giảm nguy cơ script trên dev sửa production.
- Có thể thiết lập bảo mật, quota, ngân sách và chính sách thay đổi khác nhau.
- Dễ theo dõi account nào đang chịu một lỗi hoặc phát sinh chi phí.

Đổi lại, cần quản trị nhiều account, thiết lập mạng/dịch vụ lặp lại có kiểm soát và tổ chức cơ chế truy cập tập trung. Account độc lập không bảo đảm cách ly tuyệt đối nếu vẫn cấp role rộng cho cùng một danh tính hoặc chủ động nối mạng giữa các môi trường.

### 4.3. Mô hình nhiều account theo chức năng và môi trường

Với hệ thống lớn hơn, bổ sung account chuyên dụng cho bảo mật, log và tài nguyên chia sẻ:

```text
Resource Directory
  ├── Management account  (quản trị tổ chức, quyền kiểm soát cao)
  ├── Security folder
  │   ├── security-operations-account
  │   └── audit-logs-account
  ├── Shared Services folder
  │   └── shared-tooling-account
  └── Workloads folder
      ├── NonProduction folder
      │   ├── shop-dev-account
      │   └── shop-test-account
      └── Production folder
          └── shop-prod-account
```

Không nhất thiết phải mở đủ số account như ví dụ. Chỉ bổ sung account khi có lý do cụ thể: đội bảo mật cần độc lập với đội ứng dụng, nhiều team cần dùng chung hệ thống build, hoặc cần tách chi phí và quyền theo sản phẩm. Mỗi account tăng công sức quản trị, kết nối, báo cáo và xử lý sự cố.

### 4.4. Quy tắc chọn mô hình

| Điều kiện | Gợi ý | Lý do |
|---|---|---|
Lớp học/POC không dùng dữ liệu thật | Có thể dùng một account sandbox có quota, ngân sách và thời hạn xóa | Đơn giản, rẻ, dễ dọn |
Sản phẩm thật, một team | Ít nhất tách account dev, test, prod | Ranh giới vận hành rõ hơn với độ phức tạp vừa phải |
Nhiều ứng dụng và nhiều nhóm phát triển | Account theo workload + môi trường; tổ chức bằng RD | Quyền sở hữu, cost center và blast radius minh bạch |
Cần quản lý log/an ninh độc lập | Bổ sung account bảo mật/audit | Hạn chế khả năng người vận hành workload xóa dấu vết |
Có nhiều region hoặc yêu cầu DR | Xem xét account, network và dữ liệu ở cấp region và kịch bản sự cố | Tách account không tự tạo phương án disaster recovery |

## 5. Thiết kế cây Resource Directory và quyền sở hữu

Một cấu trúc Resource Directory tốt phản ánh **ai chịu trách nhiệm, chính sách nào áp dụng và rủi ro nào cần tách**. Tên account nên ngắn, phân biệt được sản phẩm, môi trường và mục đích. Ví dụ: `commerce-dev`, `commerce-test`, `commerce-prod`, `platform-logging`.

Đối với mỗi account, cần có hồ sơ tối thiểu:

| Trường | Ví dụ minh họa | Ý nghĩa |
|---|---|---|
Account alias/ID | `commerce-prod` / ID lưu trong kho cấu hình được kiểm soát | Định danh đích của pipeline và báo cáo |
Business owner | Chủ sản phẩm Commerce | Người chấp nhận chi phí và mức rủi ro |
Technical owner | Nhóm Platform | Quản trị hạ tầng và xử lý sự cố |
Environment | `prod` | Quy tắc change/review và bảo vệ dữ liệu |
Cost center | `CC-COMMERCE` | Phân bổ chi phí |
Allowed regions | Danh sách region đã phê duyệt | Dữ liệu, latency và chi phí |
Recovery target | RPO/RTO đã thống nhất | Điều kiện lựa chọn dịch vụ/backup |
Logging destination | Account và nơi lưu log được kiểm soát | Điều tra sự cố và audit |
Escalation | Kênh trực ứng cứu có owner | Không bỏ sót cảnh báo |

Management account nên hạn chế chạy workload thường ngày. Người điều hành Resource Directory không cần đồng thời là người có quyền quản trị cơ sở dữ liệu production. Thiết lập phân công trách nhiệm trước khi cấp role, vì sửa quyền sau khi nhiều ứng dụng đã phụ thuộc sẽ khó hơn.

## 6. Mô hình truy cập: con người và máy

### 6.1. Xây dựng ma trận quyền

Một ví dụ phân quyền khởi đầu:

| Vai trò | Account dev | Account test | Account prod |
|---|---|---|---|
Developer | Deploy/đọc log trong phạm vi dự án | Đọc, hỗ trợ kiểm tra khi được cấp quyền | Read-only có giới hạn khi cần điều tra |
QA | Đọc log, dữ liệu test phù hợp | Chạy test, triển khai bản test theo quy trình | Không truy cập dữ liệu người dùng mặc định |
CI/CD role | Tạo/cập nhật resource được phép ở dev | Triển khai bản build qua pipeline test | Deploy theo đường phê duyệt, quyền giới hạn |
Platform SRE | Quản trị theo phạm vi được giao | Quản trị theo phạm vi được giao | Vận hành, khắc phục với kiểm toán; phân tách nhiệm vụ |
Security/Audit | Đọc cấu hình và log cần thiết | Đọc cấu hình và log cần thiết | Đọc sự kiện và audit; thay đổi chính sách theo quy trình |
Emergency role | Theo quy định | Theo quy định | Quyền khẩn cấp có kiểm soát, ghi log và rà soát sau sử dụng |

Quyền quản trị tài khoản gốc (root) rất nhạy cảm: bảo vệ thông tin đăng nhập, bật MFA và hạn chế dùng cho thao tác hàng ngày. Nhân sự nên truy cập qua định danh được quản lý, ví dụ cơ chế đăng nhập liên kết/CloudSSO khi tổ chức hỗ trợ, sau đó nhận role tới member account. Máy và pipeline nên nhận quyền ngắn hạn khi có thể; không dùng AccessKey của root hay gắn khóa bí mật vào source code.

### 6.2. Luồng truy cập liên account

```mermaid
flowchart LR
    DEV["Developer / QA"]
    ID["IdP / CloudSSO hoặc cơ chế đăng nhập tập trung"]
    CI["CI/CD pipeline"]
    DROLE["RAM role trong dev"]
    TROLE["RAM role trong test"]
    PROLE["RAM role trong prod"]
    GATE["Kiểm thử + phê duyệt release"]
    DEV --> ID
    ID --> DROLE
    ID --> TROLE
    CI --> DROLE
    CI --> TROLE
    CI --> GATE --> PROLE
```

Sơ đồ biểu diễn **ý định thiết kế**, không phải tự động tạo trust relationship hoặc xác nhận mọi môi trường hỗ trợ cùng cách liên kết định danh. Khi dùng RAM role xuyên account, phải cấu hình rõ principal được tin cậy, điều kiện assume role, chính sách quyền trong account đích, thời hạn credential và đường audit.

Ví dụ một **RAM policy đọc thông tin ECS** (nguyên tắc; cần đối chiếu API và danh sách hành động của dịch vụ thực tế):

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["ecs:DescribeInstances"],
      "Resource": ["*"]
    }
  ]
}
```

Hành động `DescribeInstances` mang tính đọc; ký tự `*` trong ví dụ thể hiện phạm vi tài nguyên của quyền đọc này, **không phải quyền quản trị toàn account**. Với thao tác thay đổi hoặc xóa tài nguyên, phải giới hạn action, resource/condition được dịch vụ hỗ trợ và kiểm thử policy bằng role cụ thể. Không sao chép policy minh họa thành role deploy production.

### 6.3. Quy tắc cấp quyền tối thiểu

1. Cấp quyền cho **role theo chức năng** thay vì giao trực tiếp quyền rộng cho từng nhân viên.
2. Tách quyền đọc log, quyền triển khai ứng dụng, quyền sửa hạ tầng và quyền quản trị danh tính.
3. Pipeline production chỉ truy cập tài khoản đích qua role/credential được xác minh, với bước phê duyệt khi thích hợp.
4. Kiểm tra cả **trust policy** (ai được assume role) và **permission policy** (role được làm gì).
5. Ưu tiên token ngắn hạn và cơ chế rotation; không đưa key vào repository, log hoặc artifact.
6. Rà soát định kỳ ai có quyền vào prod; thu hồi quyền khi thay đổi team hoặc nghỉ việc.
7. Dùng MFA và lưu vết cho thao tác đặc quyền; có quy trình truy cập khẩn cấp rõ chủ sở hữu.

## 7. Thiết kế tài nguyên và mạng giữa các môi trường

Mỗi account thường cần một **VPC riêng** cho workload tương ứng. Ranh giới account không có nghĩa các VPC tự thông nhau. Nếu ứng dụng cần đi từ account này sang account khác, phải có thiết kế kết nối (chẳng hạn các tùy chọn liên kết mạng được Alibaba Cloud hỗ trợ), routing, security group, ACL và quyền dịch vụ phù hợp.

```mermaid
flowchart TB
    subgraph DEV["Account: commerce-dev"]
        DVPC["VPC dev"]
        DAPP["API dev"]
        DDB[("RDS dev - dữ liệu giả lập")]
        DVPC --- DAPP --> DDB
    end
    subgraph TEST["Account: commerce-test"]
        TVPC["VPC test"]
        TAPP["API test"]
        TDB[("RDS test - dữ liệu kiểm thử")]
        TVPC --- TAPP --> TDB
    end
    subgraph PROD["Account: commerce-prod"]
        PVPC["VPC prod"]
        PAPP["API prod"]
        PDB[("RDS prod - dữ liệu thật")]
        PVPC --- PAPP --> PDB
    end
    BUILD["Build artifact đã kiểm thử"]
    BUILD -. "promote qua pipeline" .-> DAPP
    BUILD -. "promote qua pipeline" .-> TAPP
    BUILD -. "release được phê duyệt" .-> PAPP
```

Đường nét chấm từ artifact tới ứng dụng là **đường phát hành phần mềm**; không biểu thị kết nối mạng trực tiếp. Kiến trúc mặc định tránh kết nối mạng dev/test tới production và không cho môi trường thấp hơn đọc trực tiếp database production.

Thiết kế tài nguyên theo nguyên tắc:

- **VPC, vSwitch, security group**: định nghĩa riêng, gắn nhãn environment và giới hạn ingress/egress; database không cần public IP.
- **ECS/ACK/SAE/Function Compute**: chạy bằng role và cấu hình dành cho chính account đó. Workload ở dev không mặc nhiên nhận quyền ở prod.
- **OSS bucket**: tách dữ liệu theo account/environment; chính sách bucket và URL ký phải phù hợp. Không dùng bucket prod làm nơi test upload/xóa object.
- **RDS, cache, message queue, sự kiện**: endpoint, instance và credential riêng cho từng môi trường; tránh dùng chung để “tiết kiệm” rồi phát sinh rủi ro thao tác nhầm.
- **DNS/tên miền**: host riêng cho từng môi trường, ví dụ `api-dev.example.invalid`, `api-test.example.invalid`, `api.example.invalid`. Đây là tên **minh họa**, cần sử dụng tên miền thực tế đã được cấp quyền.
- **KMS/secret**: tách quyền và vòng đời khóa; không tái sử dụng secret sản xuất trong test. Chọn cơ chế mã hóa và quản lý bí mật dựa trên dịch vụ đang dùng.

Trường hợp cần dùng chung artifact registry, monitoring hoặc CI/CD, nên xem chúng là **shared service có hợp đồng truy cập rõ ràng**, cho phép các account pull hoặc gửi dữ liệu tối thiểu, thay vì mở quyền quản trị chéo.

## 8. Dữ liệu thật và dữ liệu kiểm thử

Cách thiết kế account phải gắn với chính sách dữ liệu. Ví dụ hệ thống thương mại điện tử có thông tin khách hàng, đơn hàng, thanh toán và ảnh sản phẩm:

| Dữ liệu | Dev | Test/Staging | Prod |
|---|---|---|---|
Thông tin khách hàng | Dữ liệu tổng hợp hoặc giả lập | Dataset khử định danh/giả lập | Dữ liệu thật với quyền chặt chẽ |
Đơn hàng | Factory/seed dữ liệu | Bộ kịch bản bao phủ trạng thái đặc biệt | Ghi nhận giao dịch thực tế |
Ảnh và file upload | Bucket riêng, vòng đời ngắn | Bucket riêng, dữ liệu an toàn để test | Bucket riêng, retention và kiểm soát truy cập |
Credentials | Secret dev | Secret test | Secret prod, xoay vòng và hạn chế truy cập |
Backup | Theo nhu cầu tái tạo dev | Backup để tái hiện test nếu cần | Lịch backup, restore drill, RPO/RTO |

Nếu phải lấy bản sao dữ liệu production để điều tra lỗi trong test, cần một quy trình được phê duyệt: xác định mục đích → sao chép an toàn qua kênh kiểm soát → **khử định danh/ẩn trường nhạy cảm trước khi cấp quyền truy cập thử nghiệm** → giới hạn người xem và thời gian lưu → xóa bản sao sau khi dùng. Không coi quyền truy cập account test là căn cứ để xem dữ liệu người dùng thật.

Một môi trường staging “giống production” nghĩa là **tương đồng hành vi và cấu hình quan trọng**, không có nghĩa sao chép toàn bộ danh tính, khóa, customer data hoặc quyền vận hành production.

## 9. Infrastructure as Code và cấu hình theo môi trường

Tài khoản được phân tách chỉ có ích khi nhóm triển khai đúng tài nguyên vào đúng đích. Thực hành tốt là mô tả hạ tầng bằng Terraform hoặc công cụ IaC phù hợp; review thay đổi trong Git và triển khai bằng identity dành cho từng account.

Ví dụ cấu trúc dự án **minh họa**:

```text
infrastructure/
  modules/
    app-network/
    app-compute/
    app-database/
    observability/
  environments/
    dev/
      main.tf
      variables.tf
      terraform.tfvars.example
    test/
      main.tf
      variables.tf
      terraform.tfvars.example
    prod/
      main.tf
      variables.tf
      terraform.tfvars.example
```

Các module hạ tầng tái sử dụng giúp giảm khác biệt vô ý giữa môi trường; nhưng **state, credential, tham số cấu hình và quyền triển khai phải tách riêng**. Ví dụ:

```hcl
# Ví dụ ý tưởng cấu hình theo environment; không phải file Terraform chạy độc lập.
module "app_network" {
  source      = "../../modules/app-network"
  environment = "prod"
  region      = var.region
  cidr_block  = var.prod_vpc_cidr
}
```

Các quy tắc triển khai an toàn:

- Tạo **state backend và quyền truy cập state độc lập** cho dev/test/prod, có locking/versioning/encryption tùy backend. Terraform state có thể chứa dữ liệu nhạy cảm.
- Xác minh account ID, region và environment ở bước preflight của pipeline; fail sớm nếu provider/context đang trỏ sai đích.
- Không lưu AccessKey hoặc mật khẩu RDS trong `tfvars` được commit. Dùng secret store và credential được cấp trong runtime.
- Production cần bước review `plan`, phê duyệt và lưu bằng chứng deploy. Không cấp pipeline khả năng xóa vượt phạm vi đã phê duyệt.
- Dùng chính sách kiểm soát xóa tài nguyên quan trọng phù hợp công cụ và dịch vụ, cùng backup/restore; **không chỉ dựa vào flag bảo vệ**.
- Chạy drift detection có kế hoạch để phát hiện thay đổi tay; rà soát trước khi tự động ghi đè các thay đổi bất thường.

**Phân biệt cấu hình và bí mật:** endpoint, giới hạn tài nguyên, feature flag có thể được quản lý theo môi trường; password/token/private key phải đi qua kênh quản lý secret với quyền và log truy cập thích hợp.

## 10. Luồng CI/CD qua dev → test → prod

Để giảm sai lệch giữa môi trường, nên build **một artifact không đổi** từ một commit, kiểm thử và promote cùng artifact qua các môi trường. Tránh build lại với dependency không cố định giữa staging và production.

```mermaid
flowchart LR
    SRC["Commit / pull request"]
    CI["Build + unit/security test"]
    AR["Artifact registry"]
    DEV["Deploy dev"]
    INT["Integration test"]
    TEST["Deploy test"]
    E2E["E2E / performance / smoke test"]
    APP{"Phê duyệt release"}
    PROD["Deploy prod"]
    OBS["Giám sát + rollback nếu lỗi"]
    SRC --> CI --> AR --> DEV --> INT --> TEST --> E2E --> APP
    APP -- "Đạt" --> PROD --> OBS
    APP -- "Chưa đạt" --> SRC
```

Trong từng bước deploy, pipeline sử dụng **role của account đích**:

1. Xác định commit/tag và digest artifact được phép phát hành.
2. Xác thực đích triển khai bằng account ID, region, application/environment identifier.
3. Nhận quyền thời hạn ngắn đủ để deploy, không cần quyền thay đổi RAM hoặc xóa database.
4. Áp dụng IaC/application deployment sau khi review, lưu change record và phiên bản.
5. Chạy smoke test và theo dõi metric; rollback theo runbook nếu không đạt.

Rollback code không phải rollback dữ liệu. Thay đổi schema phải tương thích ngược hoặc có kế hoạch migration rõ ràng; tuyệt đối không mặc định có thể hoàn tác transaction khách hàng bằng cách redeploy phiên bản cũ.

## 11. Governance: hàng rào bảo vệ, audit và tuân thủ

Trong Alibaba Cloud, quản trị đa tài khoản có thể kết hợp Resource Directory, RAM, ActionTrail, Cloud Config, CloudMonitor, SLS và các dịch vụ bảo mật thích hợp. Dịch vụ nào dùng để tập trung log, đánh giá cấu hình hoặc ủy quyền cần kiểm tra điều kiện hỗ trợ và cách cấu hình trong từng region/account.

| Mục tiêu quản trị | Cơ chế gợi ý | Điều cần kiểm chứng |
|---|---|---|
Ngăn thao tác vượt quyền | RAM policy tối thiểu; control policy theo folder khi khả dụng | Quyền thực tế sau mọi policy; thử bằng role đích |
Phát hiện thay đổi tài nguyên | ActionTrail và công cụ đánh giá cấu hình | Log nguồn nào đã bật, ai được xóa/sửa, thời gian lưu |
Quan sát vận hành | CloudMonitor, SLS, ARMS tùy workload | Account/region nào gửi metric/log và có cảnh báo |
Quản lý cấu hình | IaC, review, phát hiện drift | Resource ngoài IaC, exception được chấp thuận |
Đánh giá bảo mật | Security Center hoặc dịch vụ liên quan | Dịch vụ, nguồn dữ liệu, license, mức bao phủ |
Kiểm soát chi phí | Tag, resource group, báo cáo billing/budget | Độ phủ tag và chi phí chưa gắn tag |
Quản trị dữ liệu | Encryption, backup, retention, hạn chế export | Kiểm thử khôi phục, nơi lưu bản sao và quyền đọc |

**Tập trung log:** nếu có account riêng cho audit, thiết kế luồng xuất/gom log từ member accounts sang nơi lưu được bảo vệ. Tránh cấp cho đội vận hành workload quyền xóa hoặc sửa dấu vết kiểm toán ở đích. Bảo đảm audit account cũng có owner, chính sách lưu giữ, quản lý khóa và cảnh báo khi luồng log bị ngắt.

**Hàng rào bảo vệ cấp tổ chức:** có thể dùng tính năng chính sách quản trị của Resource Directory khi khả dụng để giới hạn tập hành động hoặc account/folder áp dụng. Kiểm tra kỹ tương tác với RAM, quyền đặc quyền và ngoại lệ. Không dùng control policy làm lý do bỏ nguyên tắc least privilege ở member account.

**Kiểm chứng hiệu lực:** tạo tài nguyên sandbox trong dev, thử các thao tác được cho phép/bị từ chối bằng role thử nghiệm và xác nhận sự kiện được ghi đúng. Chỉ đưa chính sách sang production sau khi hiểu tác động và có cách phục hồi cấu hình.

## 12. Quản lý ngân sách và phân bổ chi phí

Tách account theo môi trường tạo điều kiện nhìn thấy chi phí dev, test và prod. Tuy nhiên, một số hóa đơn, dịch vụ chia sẻ, mức chiết khấu hoặc cơ chế thanh toán có thể phụ thuộc cấu hình tài chính doanh nghiệp; không giả định mọi chi phí được tự động gộp hoặc phân bổ đúng team.

Gợi ý bộ tag tối thiểu cho các dịch vụ hỗ trợ:

| Key | Ví dụ | Mục đích |
|---|---|---|
`environment` | `dev`, `test`, `prod` | Phân biệt môi trường |
`application` | `commerce-api` | Nhóm theo sản phẩm |
`owner` | `team-commerce` | Trách nhiệm vận hành |
`cost-center` | `CC-042` | Phân bổ ngân sách |
`managed-by` | `terraform` | Theo dõi cơ chế cấu hình |
`data-classification` | `internal`, `restricted` | Gợi ý mức kiểm soát, không thay thế IAM |
`expiry` | `2027-01-15` | Dọn sandbox theo kế hoạch |

Không phải dịch vụ nào cũng hỗ trợ tag giống nhau. Cần báo cáo **tỷ lệ chi phí được gắn nhãn** và xử lý khoản chi phí không tag, thay vì xem tag là phương thức bảo đảm mọi dòng hóa đơn được phân loại.

Một chính sách thực dụng:

- Dev có ngân sách thấp và cảnh báo sớm; môi trường ephemeral tự dọn sau thời hạn đã khai báo.
- Test có khung ngân sách theo kỳ kiểm thử hiệu năng; lịch chạy rõ ràng để tránh hạ tầng tải lớn chạy 24/7.
- Prod theo dõi chi phí cùng SLO, doanh thu hoặc lượng giao dịch; không giảm tài nguyên tới mức làm mất khả năng đáp ứng.
- Shared services có cơ chế chargeback/showback rõ ràng (ví dụ phân bổ theo số lượng request hoặc mức sử dụng đo được).
- Báo cáo định kỳ các chi phí ECS/compute, RDS, OSS request/storage, outbound traffic, NAT, log ingestion, backup và dịch vụ dự phòng.

Ngân sách và cảnh báo **không mặc định khóa hóa đơn** khi vượt ngưỡng. Nếu muốn tự động dừng resource sandbox, phải xác định rõ tài nguyên được phép dừng, người sở hữu và hậu quả mất dữ liệu.

## 13. Thiết kế độ tin cậy và phản ứng sự cố theo account

Account tách biệt giúp giới hạn lỗi cấu hình nhưng không tự tạo HA. Trong prod, cần xác định các yêu cầu như nhiều zone cho backend, HA database, backup và restore, cảnh báo, dependency ngoài account và thứ tự phục hồi.

Ví dụ **mục tiêu giả định**, cần xác thực bằng kiểm thử:

| Hạng mục | Dev | Test | Prod |
|---|---|---|---|
Khôi phục ứng dụng sau lỗi instance | Có thể tái tạo qua IaC | Theo thời gian test | Đo theo SLO/RTO |
Mất dữ liệu tối đa | Có thể chấp nhận mất dataset giả lập | Theo bộ test cần giữ | Ví dụ RPO ≤ 15 phút, phải chứng minh |
Thời gian khôi phục | Theo ưu tiên team | Trước lịch test quan trọng | Ví dụ RTO ≤ 2 giờ, phải diễn tập |
Giám sát | Theo giờ làm việc | Theo lịch test | Trực và escalation theo cam kết |
Phân quyền khẩn cấp | Team owner | Team owner | Break-glass role, log, phê duyệt và hậu kiểm |

Giả sử production bị lỗi quyền do một thay đổi RAM:

1. Cảnh báo lỗi ứng dụng hoặc số lượt từ chối quyền đột tăng.
2. Dùng ActionTrail và log ứng dụng để xác định thay đổi, thời điểm, principal liên quan.
3. Nhóm có quyền khôi phục sử dụng quy trình emergency access được theo dõi.
4. Áp dụng rollback cấu hình theo bản đã review; đo lại tỷ lệ lỗi và quy trình nghiệp vụ.
5. Rà soát sau sự cố và bổ sung kiểm tra policy trong test để ngăn lặp lại.

Không thực hành sửa IAM của production bằng khóa root được chia sẻ hoặc bật quyền admin vĩnh viễn để “cho tiện”.

## 14. Bài tập tình huống: công ty bán hàng trực tuyến

Một nhóm 8 người phát triển hệ thống Spring Boot phục vụ catalog, giỏ hàng và đặt hàng. Hạ tầng dự kiến gồm API trên ECS hoặc SAE, dữ liệu giao dịch trong RDS, ảnh trong OSS, worker gửi thông báo thông qua queue/event service và dashboard giám sát. Công ty muốn thử nghiệm tính năng mỗi ngày, chạy test tích hợp trước release và bảo vệ dữ liệu khách hàng thật.

### 14.1. Thiết kế đề xuất

| Account | Tài nguyên chính | Quyền và quy trình |
|---|---|---|
`org-management` | Quản trị Resource Directory, policy và hệ thống cấp quyền tổ chức | Rất ít người vận hành; MFA, audit |
`commerce-dev` | VPC dev, API dev, DB dev, OSS dev, log dev | Developer tự deploy trong phạm vi đã cấp; ngân sách thấp |
`commerce-test` | VPC test, API test, DB test, OSS test, bộ test automation | QA/pipeline kiểm soát bản phát hành; dữ liệu giả lập/khử định danh |
`commerce-prod` | VPC prod, bản sao API, RDS HA phù hợp, OSS, monitoring | Pipeline deploy đã phê duyệt; tối thiểu quyền truy cập tay |
`security-audit` *(mở khi có nhu cầu)* | Nơi lưu các dấu vết tập trung, báo cáo cấu hình | Đội bảo mật đọc, hạn chế sửa/xóa log |

Một skeleton thiết kế **đủ để triển khai bước đầu**:

```text
identity/organization
  -> Resource Directory + account ownership
  -> role/permission model theo environment

environment account
  -> VPC + private network segmentation
  -> compute + DB + OSS + event/queue (khi cần)
  -> logging + monitoring + backup
  -> budget + tags + owner

release pipeline
  -> build một artifact
  -> role dev -> kiểm thử
  -> role test -> xác nhận release
  -> approval -> role prod -> smoke test / theo dõi
```

### 14.2. Danh sách kiểm tra trước go-live

- [ ] Xác nhận account IDs, alias, owner, allowed regions, cost center cho dev/test/prod.
- [ ] Production tách account và credential khỏi dev/test; kiểm tra không có role liên account vượt quyền.
- [ ] Bật MFA và cơ chế truy cập được quản lý; không có AccessKey gốc trong hệ thống build.
- [ ] Cấu hình VPC/security group, dữ liệu RDS/OSS và secret riêng cho từng môi trường.
- [ ] CI/CD kiểm tra account ID và chỉ promote artifact đã kiểm thử; production có bước kiểm soát release.
- [ ] Backup, restore drill, cảnh báo và audit của production đã có người phụ trách.
- [ ] Các tài nguyên có tag/owner; ngân sách có ngưỡng cảnh báo và quy trình xử lý.
- [ ] Dữ liệu thật không được sao chép sang môi trường thấp hơn khi chưa có kiểm soát và khử định danh.
- [ ] Có quy trình thu hồi quyền, dọn tài nguyên thử nghiệm và xử lý sự cố quyền truy cập.

### 14.3. Bài thực hành cá nhân hoặc nhóm

**Yêu cầu:** thiết kế mô hình cho một ứng dụng có bốn thành phần: frontend, backend Java, cơ sở dữ liệu giao dịch và lưu ảnh. Team cần hai dòng phát hành mỗi tuần, có một đợt load test lớn mỗi tháng và quy định chỉ người trực được truy cập dữ liệu production khi điều tra sự cố.

**Sản phẩm cần nộp:**

1. Sơ đồ Resource Directory với account/folder và lý do chọn số lượng account.
2. Ma trận quyền giữa developer, QA, CI/CD, SRE và security/audit cho từng account.
3. Sơ đồ mạng, data flow và giải thích không có đường đọc trực tiếp database prod từ dev/test.
4. Danh sách IaC state, phương án xác minh đích triển khai, quy trình promotion và rollback.
5. Kế hoạch log, ngân sách, tagging, sao lưu, thử restore và đóng tài khoản khi không còn dùng.

**Tiêu chí đánh giá:** giảm khả năng thao tác nhầm production; quyền truy cập có thể truy vết; tài nguyên và chi phí có owner; môi trường test tái tạo được hành vi quan trọng; đường phát hành có điểm kiểm soát; khôi phục được đo lường.

## 15. Sai lầm phổ biến và câu hỏi ôn tập

| Sai lầm | Hậu quả và hướng sửa |
|---|---|
Tách dev/test/prod bằng tag nhưng vẫn dùng tài khoản admin chung | Tag không phải hàng rào an ninh; tách account, cấp role theo phạm vi |
Mở mọi tài nguyên bằng root credential | Khó audit, hậu quả lớn khi lộ key; dùng RAM/đăng nhập liên kết và quyền ngắn hạn |
Tái dùng một DB hoặc OSS bucket cho nhiều môi trường | Rò dữ liệu, xóa nhầm; tách database/bucket/credential và cấu hình |
Cấp role CI/CD quyền quản trị toàn bộ production | Pipeline bị xâm phạm có thể thay đổi mọi thứ; giới hạn quyền và kiểm soát phê duyệt |
Sao chép dữ liệu khách hàng thật sang staging vô điều kiện | Lộ dữ liệu; xây dựng dataset test và quy trình khử định danh |
Gộp log kiểm toán trong account mà đội workload có thể xóa | Khó điều tra; thiết kế lưu trữ và quyền audit độc lập |
Cho rằng Resource Directory tự động áp tất cả policy, billing, logging | Phải cấu hình và kiểm chứng từng tính năng theo account/region |
Không kiểm tra đích triển khai trước khi apply IaC | Rủi ro deploy/xóa nhầm môi trường; kiểm tra account ID, region và state |
Cho rằng tách account đủ để có disaster recovery | DR còn cần backup, failover, network và restore drill |

**Tự trả lời:**

1. Vì sao resource group và tag không thể thay thế ranh giới account giữa dev và prod?
2. Khi nào mô hình ba account là đủ và khi nào nên bổ sung security/audit hoặc shared services account?
3. Resource Directory, RAM role và control policy giải quyết các bài toán khác nhau ra sao?
4. Vì sao pipeline cần xác thực account ID và sử dụng credential riêng cho từng môi trường?
5. Test gần production cần giống ở những điểm nào nhưng vẫn bảo vệ dữ liệu cá nhân như thế nào?
6. Nếu thay đổi RAM gây lỗi production, cần log, quyền khẩn cấp và bước khôi phục nào?
7. Hãy đề xuất tag, ngân sách và cách phân bổ chi phí của một account dùng chung cho nhiều team.

Thiết kế tài khoản là nền tảng của quản trị cloud. Với một ứng dụng Alibaba Cloud có người dùng thật, phân tách **dev/test/prod thành các account có chủ sở hữu, quyền, mạng, dữ liệu, nhật ký và quy trình phát hành riêng** là xuất phát điểm hợp lý. Từ cấu trúc đó, nhóm có thể mở rộng số account và chính sách quản trị khi sản phẩm, đội ngũ và yêu cầu vận hành phát triển.
