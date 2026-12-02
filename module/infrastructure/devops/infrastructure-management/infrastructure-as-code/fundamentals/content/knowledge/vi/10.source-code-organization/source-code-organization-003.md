# Tệp nào đưa vào Git và tệp nào phải loại khỏi quản lý phiên bản

Một repository Infrastructure as Code (IaC) cần lưu đủ thông tin để nhóm hiểu, review, kiểm thử và tái tạo hạ tầng. Tuy nhiên, trong quá trình làm việc, công cụ IaC còn tạo ra nhiều tệp cục bộ như state, plan, cache, log và tệp chứa thông tin xác thực. Nếu commit tất cả những tệp này, repository có thể làm lộ bí mật, lưu trạng thái môi trường không phù hợp hoặc trở nên khó bảo trì.

Nguyên tắc tổ chức là đưa vào Git những đầu vào có chủ đích để mô tả và kiểm tra hạ tầng; loại khỏi Git dữ liệu bí mật, trạng thái vận hành, tệp tạm và artifact có thể tạo lại. Cần phân loại theo nội dung và mục đích của từng tệp, thay vì chỉ dựa vào phần mở rộng.

## 1. Vai trò của Git trong dự án IaC

Git lưu lịch sử thay đổi của mã hạ tầng. Mỗi commit có thể cho biết ai thay đổi cấu hình, thay đổi nào được đưa vào, vì sao thay đổi được thực hiện và thay đổi đã được review ra sao.

Trong một dự án IaC, repository thường chứa:

- Mã khai báo tài nguyên và module.
- Các tệp đầu vào không nhạy cảm, ví dụ giá trị mặc định hoặc cấu hình mẫu.
- Khóa phiên bản dependency và công cụ cần thiết để tái lập môi trường làm việc.
- Template, policy, script kiểm tra và pipeline CI/CD.
- Tài liệu về cách khởi tạo, kiểm tra, triển khai và khôi phục.
- Test, fixture và dữ liệu mẫu đã được làm sạch.

Repository không nên trở thành nơi lưu toàn bộ trạng thái thực tế của hạ tầng hoặc thông tin xác thực dùng để truy cập cloud. Những dữ liệu đó cần cơ chế lưu trữ, phân quyền, mã hóa và vòng đời riêng.

Một cách phân loại nhanh:

| Nhóm tệp | Quyết định thông thường | Lý do |
|---|---|---|
| Mã IaC như `.tf`, module, template YAML/JSON | Đưa vào Git | Là nguồn mô tả hạ tầng cần review |
| Tệp khóa dependency | Đưa vào Git | Giúp tái lập phiên bản provider hoặc package |
| Tệp biến mẫu không chứa bí mật | Đưa vào Git | Cho biết đầu vào cần thiết và định dạng mong đợi |
| Tệp biến môi trường có dữ liệu nhạy cảm | Loại khỏi Git | Có thể chứa mật khẩu, token, ID nhạy cảm hoặc dữ liệu nội bộ |
| State và bản sao state | Loại khỏi Git | Phản ánh trạng thái vận hành, có thể chứa bí mật |
| Plan đã tạo | Loại khỏi Git | Là artifact triển khai, có thể chứa dữ liệu nhạy cảm và gắn với một trạng thái cụ thể |
| Credentials, private key, secret | Loại khỏi Git | Là thông tin cho phép truy cập hệ thống |
| Cache, plugin, binary và tệp build tạm | Loại khỏi Git | Có thể tạo lại từ mã và dependency đã khóa |
| Log và crash dump | Thường loại khỏi Git | Có thể chứa thông tin nhạy cảm hoặc dữ liệu môi trường |

## 2. Những tệp nên đưa vào Git

### 2.1. Mã khai báo hạ tầng

Các tệp mô tả tài nguyên là phần cốt lõi của repository. Với Terraform hoặc OpenTofu, đây thường là các tệp `.tf`; với Pulumi, là mã chương trình và cấu hình dự án; với CloudFormation, là template YAML hoặc JSON.

Ví dụ cấu trúc đơn giản:

```text
infrastructure/
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   └── application/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
├── environments/
│   ├── dev/
│   │   └── main.tf
│   ├── staging/
│   │   └── main.tf
│   └── production/
│       └── main.tf
├── policies/
├── tests/
├── scripts/
├── .gitignore
└── README.md
```

Đây là một cách tổ chức tham khảo. Nhóm có thể chọn cấu trúc khác tùy quy mô, nhưng cần bảo đảm module, môi trường và điểm khởi chạy được nhận diện rõ ràng.

Mã IaC nên được review như mã ứng dụng: tên tài nguyên dễ hiểu, module có giao diện đầu vào/đầu ra rõ, không ghi cứng credentials và không chứa các giá trị môi trường có thể được truyền an toàn qua biến hoặc secret manager.

### 2.2. Tệp khóa dependency

Các tệp khóa giúp giữ lựa chọn dependency nhất quán giữa máy phát triển và runner CI/CD.

Với Terraform, `.terraform.lock.hcl` ghi lại phiên bản provider đã chọn và thông tin checksum để xác minh gói provider. Tệp này thường nên được commit. Nó giúp các lần khởi tạo tiếp theo sử dụng cùng phiên bản provider đã được nhóm chấp nhận, thay vì tự chọn phiên bản mới trong giới hạn cấu hình.

Với OpenTofu, cần quản lý tệp khóa tương ứng theo quy trình của dự án và phiên bản công cụ đang dùng. Không xóa hoặc bỏ qua tệp khóa chỉ để tránh xung đột khi merge; cần giải quyết xung đột và review việc thay đổi phiên bản provider.

Với Pulumi, nên commit các tệp manifest và lock file của package manager mà dự án sử dụng, chẳng hạn `package.json` cùng `package-lock.json`, `pnpm-lock.yaml`, hoặc `requirements.txt` và lock file Python tương ứng. Tệp khóa cần phù hợp với cách dự án cài dependency và chạy CI.

Với CloudFormation, template, nested template và các tệp policy hoặc tham số không nhạy cảm là đầu vào cần quản lý phiên bản. Nếu sử dụng công cụ build hoặc đóng gói bổ sung, hãy commit mã nguồn và cấu hình để tái tạo artifact, đồng thời xác định riêng artifact nào cần lưu trong registry hoặc hệ thống phát hành.

### 2.3. Tệp cấu hình mẫu và tài liệu

Tệp mẫu cho biết người triển khai cần cung cấp những giá trị nào mà không tiết lộ giá trị thật. Ví dụ:

```hcl
# staging.example.tfvars
aws_region   = "ap-southeast-1"
environment  = "staging"
instance_size = "t3.small"
```

Tệp này có thể được commit nếu chỉ chứa dữ liệu mẫu an toàn. Nhóm có thể cung cấp `staging.tfvars` thực tế từ hệ thống quản lý cấu hình của pipeline hoặc từ nơi lưu trữ được kiểm soát.

README nên mô tả:

- Phiên bản CLI và yêu cầu môi trường.
- Cách cài dependency và khởi tạo backend.
- Những biến đầu vào bắt buộc và cách cung cấp chúng.
- Các lệnh format, validate, test, plan hoặc preview.
- Quy trình review, phê duyệt và triển khai.
- Cách xử lý state, drift và sự cố.
- Những tệp nào được phép commit và những tệp nào phải giữ ngoài repository.

Tài liệu cần hướng dẫn cách lấy bí mật từ secret manager hoặc cơ chế cấp phát của CI, không đưa giá trị bí mật mẫu có thể bị nhầm là credentials thật.

## 3. Những tệp phải loại khỏi Git

### 3.1. State và bản sao state

State của Terraform hoặc OpenTofu liên kết địa chỉ tài nguyên trong mã với tài nguyên thực tế. State có thể chứa thuộc tính nhạy cảm, dữ liệu đầu ra và thông tin nội bộ của hạ tầng. Với nhóm làm việc chung, state nên được lưu ở remote backend có phân quyền, mã hóa, khóa cập nhật và sao lưu phù hợp.

Không commit các tệp như:

- `terraform.tfstate`
- `terraform.tfstate.backup`
- Các tệp state theo workspace.
- Bản sao state được tạo trong quá trình backup hoặc xử lý sự cố.
- State export từ công cụ khác nếu có thông tin nội bộ hoặc nhạy cảm.

Không nên hiểu rằng đánh dấu một output hoặc variable là `sensitive` sẽ loại dữ liệu khỏi state. Cờ này chủ yếu kiểm soát cách hiển thị trong một số đầu ra; dữ liệu vẫn có thể được lưu trong state hoặc xuất hiện trong artifact khác.

Nếu cần chia sẻ trạng thái để điều tra, hãy dùng backend hoặc kho lưu trữ được phê duyệt với quyền truy cập giới hạn, thời hạn lưu giữ và cơ chế mã hóa. Không đưa state vào pull request hoặc issue công khai.

### 3.2. Plan và artifact triển khai

Terraform có thể tạo plan đã lưu bằng `terraform plan -out=tfplan`. Plan lưu lại các thay đổi dự kiến tại một thời điểm và có thể chứa giá trị nhạy cảm. Nó cũng gắn với cấu hình, state và đầu vào cụ thể; nếu các yếu tố này thay đổi, plan cũ có thể không còn phù hợp.

Vì vậy, không commit các tệp plan như `tfplan`, `*.tfplan` hoặc `plan.out`. Trong CI/CD, nếu cần chuyển plan giữa job review và job apply, hãy lưu artifact trong hệ thống CI có kiểm soát quyền truy cập, thời gian tồn tại và liên kết với commit tương ứng.

Các gói build, tệp nhị phân, bundle và thư mục cache cũng thường không cần nằm trong Git nếu có thể tái tạo từ mã và lock file. Ví dụ, không commit thư mục build cục bộ của Pulumi, thư mục package cài đặt hoặc plugin đã tải xuống.

### 3.3. Bí mật và thông tin xác thực

Không commit:

- Access key, secret key và token.
- Mật khẩu, client secret và chuỗi kết nối chứa credentials.
- Private key, certificate private key và tệp PEM/PFX chứa khóa riêng.
- Tệp `.env` chứa giá trị thật.
- Tệp cấu hình CLI lưu thông tin đăng nhập.
- Secret được sao chép vào biến, output, log hoặc tệp biến.
- Tệp plan, state hoặc crash dump có thể chứa giá trị bí mật.

Thay vào đó, dùng secret manager, workload identity, OIDC hoặc cơ chế cấp credentials ngắn hạn của nền tảng CI/CD. Cấp quyền tối thiểu theo môi trường và không dùng cùng một credentials cho dev, staging và production nếu có thể tách biệt.

Nếu một secret đã được commit, xóa tệp trong commit mới là chưa đủ: giá trị vẫn có thể còn trong lịch sử Git, fork, cache hoặc bản clone. Cần thu hồi hoặc xoay vòng secret ngay, đánh giá phạm vi lộ lọt và xử lý lịch sử repository theo quy trình ứng phó của tổ chức.

## 4. Phân loại tệp Terraform và OpenTofu

Bảng sau tóm tắt các loại tệp thường gặp:

| Tệp hoặc thư mục | Git? | Ghi chú |
|---|---|---|
| `*.tf`, `*.tf.json` | Có | Mã cấu hình hạ tầng |
| `*.tftest.hcl` | Có | Test cấu hình nếu dự án sử dụng |
| `*.example.tfvars`, `*.sample.tfvars` | Có | Chỉ chứa giá trị mẫu an toàn |
| `*.tfvars` chứa giá trị môi trường thật | Tùy nội dung; thường loại nếu có dữ liệu riêng tư | Chỉ commit nếu đã rà soát và không có bí mật |
| `.terraform.lock.hcl` | Có | Khóa provider đã chọn |
| `.terraform/` | Không | Plugin, module đã tải và dữ liệu làm việc cục bộ |
| `*.tfstate`, `*.tfstate.*` | Không | State và bản sao |
| `*.tfplan`, `tfplan`, `plan.out` | Không | Plan đã tạo |
| `crash.log`, `crash.*.log` | Không | Log sự cố có thể chứa dữ liệu nhạy cảm |
| `.terraformrc`, `credentials.tfrc.json` | Không nếu chứa cấu hình hoặc credentials cá nhân | Thường thuộc cấu hình máy người dùng |
| `*.pem`, `*.key`, `.env` | Không | Khóa riêng và bí mật |

Tệp `.terraform.lock.hcl` nằm ở thư mục gốc cấu hình và không nên bị nhầm với thư mục `.terraform/`. Tệp khóa được quản lý trong Git; thư mục làm việc chứa plugin và module tải về thì không.

## 5. Ví dụ .gitignore cho repository IaC

Một tệp `.gitignore` cơ bản có thể bắt đầu như sau:

```gitignore
# Terraform / OpenTofu local working directory
.terraform/

# Terraform / OpenTofu state and backups
*.tfstate
*.tfstate.*
*.tfstate.backup

# Saved plans
*.tfplan
tfplan
plan.out

# Crash logs
crash.log
crash.*.log

# Local variable files: keep only sanitized examples
*.tfvars
!*.example.tfvars
!*.sample.tfvars

# Local environment and credentials
.env
.env.*
!.env.example
*.pem
*.key
credentials.tfrc.json

# Local build and cache outputs
.pulumi/
node_modules/
.venv/
__pycache__/
dist/
build/
```

Đây là điểm khởi đầu, không phải chính sách đầy đủ cho mọi dự án. Nhóm cần điều chỉnh theo công cụ, package manager và quy ước repository.

Lưu ý:

- Không thêm `.terraform.lock.hcl` vào danh sách loại trừ.
- Nếu dự án cần commit một tệp `.tfvars` không nhạy cảm, hãy dùng ngoại lệ rõ ràng và review nội dung trước khi thêm.
- Không bỏ qua toàn bộ `Pulumi.*.yaml` một cách máy móc. Stack configuration có thể chứa giá trị đã mã hóa; chỉ commit khi nhóm xác minh secrets provider và quy trình bảo vệ khóa mã hóa. Không commit passphrase hoặc khóa giải mã.
- Không phải mọi thư mục `build/` hay `dist/` đều có thể loại khỏi Git trong mọi repository; hãy kiểm tra vai trò của chúng trong quy trình phát hành.
- `.gitignore` chỉ ảnh hưởng đến tệp chưa được Git theo dõi. Nếu tệp bí mật đã được commit, thêm quy tắc ignore không tự xóa nó khỏi lịch sử.

## 6. Tệp Pulumi và CloudFormation cần được xử lý ra sao?

### 6.1. Pulumi

Repository Pulumi thường nên chứa mã chương trình, `Pulumi.yaml`, manifest package và lock file, test, tài liệu cùng cấu hình stack cần thiết cho nhóm.

Tệp `Pulumi.<stack>.yaml` có thể chứa cấu hình của stack. Nếu giá trị bí mật được mã hóa bằng secrets provider được tổ chức chấp thuận và khóa giải mã được quản lý bên ngoài repository, tệp cấu hình mã hóa có thể được commit theo chính sách của nhóm. Cần kiểm tra nội dung thực tế trước khi commit; không phải mọi giá trị trong tệp đều tự động an toàn chỉ vì tên tệp có chữ Pulumi.

State của Pulumi cần được quản lý qua backend được hỗ trợ và có phân quyền. Không commit export state, tệp làm việc cục bộ, cache, credentials hoặc secret chưa mã hóa.

### 6.2. AWS CloudFormation

Với CloudFormation, template YAML/JSON, nested template, policy, script triển khai và tệp tham số không nhạy cảm là đầu vào nên được quản lý phiên bản.

Không đưa vào Git các giá trị bí mật trong parameter file, tệp credentials AWS, private key, log triển khai hoặc artifact tạm có thể chứa dữ liệu nội bộ. Với thông tin nhạy cảm, nên dùng dynamic reference đến AWS Secrets Manager hoặc Systems Manager Parameter Store theo khả năng của dịch vụ, hoặc cấp giá trị qua cơ chế bảo mật của pipeline.

Nếu dùng AWS SAM hoặc công cụ đóng gói, commit template và mã nguồn; thư mục build cục bộ, cache và gói tạm nên được tạo lại trong CI hoặc lưu ở kho artifact phù hợp.

## 7. Kiểm tra trước khi commit và trong CI/CD

Quy tắc Git cần được hỗ trợ bằng kiểm tra tự động. Một quy trình có thể thực hiện:

1. Kiểm tra trạng thái repository và xác định tệp mới, tệp sửa đổi, tệp bị xóa.
2. Xem danh sách tệp được stage trước khi commit.
3. Chạy secret scanning để tìm token, private key, mật khẩu và chuỗi credentials.
4. Chạy format, validate, lint và kiểm tra policy cho mã IaC.
5. Xác nhận tệp khóa dependency được cập nhật có chủ đích.
6. Tạo plan hoặc preview trong CI với quyền phù hợp; lưu artifact ở nơi bảo vệ.
7. Review nội dung thay đổi và phê duyệt trước khi apply.

Có thể kiểm tra nhanh những tệp đã được Git theo dõi bằng:

```bash
git status --short
git diff --cached --name-only
git diff --cached
```

Để sàng lọc tên tệp đã stage có vẻ liên quan đến state, plan hoặc credentials:

```bash
git diff --cached --name-only | grep -Ei '(^|/)(\.env|credentials)|\.tfstate|\.tfplan|\.pem$|\.key$'
```

Lệnh này chỉ tìm tên tệp khớp một số mẫu phổ biến; nếu không có kết quả, điều đó không chứng minh phần đã stage an toàn. Một tệp có tên bình thường vẫn có thể chứa secret, và secret có thể nằm trong mã nguồn, tài liệu, JSON, YAML hoặc log. Vì vậy, cần secret scanning dựa trên nội dung và review thực tế.

Trước khi đưa một tệp vào Git, người tạo commit nên tự hỏi:

- Tệp có phải đầu vào nguồn cần review và tái tạo không?
- Tệp có thể được tạo lại từ mã hoặc dependency đã khóa không?
- Tệp có chứa credentials, dữ liệu khách hàng hoặc thuộc tính hạ tầng nhạy cảm không?
- Tệp có phụ thuộc vào một môi trường hoặc một lần triển khai cụ thể không?
- Tệp có cần lưu trong artifact registry hoặc secret manager thay vì Git không?

## 8. Nếu đã commit nhầm tệp không được phép

Nếu state, plan, credentials hoặc secret đã bị commit, cần xử lý theo mức độ nhạy cảm:

1. **Dừng phát tán:** hạn chế quyền truy cập repository và artifact liên quan nếu cần.
2. **Thu hồi hoặc xoay vòng bí mật:** vô hiệu hóa access key, token, mật khẩu hoặc chứng thư bị lộ. Thực hiện bước này ngay cả khi tệp đã bị xóa khỏi nhánh hiện tại.
3. **Đánh giá tác động:** xác định commit, branch, tag, fork, bản clone, cache và log có thể chứa dữ liệu.
4. **Làm sạch lịch sử khi phù hợp:** phối hợp với quản trị repository để viết lại lịch sử và thông báo cho người dùng cần cập nhật bản clone. Việc này cần kế hoạch vì có thể ảnh hưởng đến commit hash và nhánh đang làm việc.
5. **Khôi phục quy trình:** đưa dữ liệu state vào backend phù hợp, chuyển secret sang secret manager, cập nhật `.gitignore` và bổ sung secret scanning.
6. **Xác minh:** kiểm tra repository, lịch sử, artifact và pipeline để chắc chắn dữ liệu không còn bị phát tán theo những đường đã xác định.

Không nên coi việc xóa tệp trong commit mới là biện pháp xử lý đầy đủ. Git lưu lịch sử; một secret đã lộ cần được xem là đã bị lộ cho đến khi được thu hồi hoặc thay thế.

## 9. Ví dụ quy trình làm việc an toàn

Giả sử một pull request thêm module mạng mới cho môi trường staging. Nhà phát triển sửa `main.tf`, `variables.tf`, thêm test và cập nhật `.terraform.lock.hcl`. Các thay đổi này được commit vì chúng mô tả cấu hình nguồn và dependency đã chọn.

Nhà phát triển dùng `staging.example.tfvars` để minh họa các đầu vào không nhạy cảm. Giá trị thực tế được cấp từ pipeline hoặc secret manager. Tệp `staging.tfvars` cục bộ, state, plan, thư mục `.terraform/` và log không được đưa vào commit.

Khi pull request được mở, CI kiểm tra format, validate, secret scanning và policy. Pipeline tạo plan bằng credentials staging, lưu plan ở artifact được bảo vệ và hiển thị thay đổi cho reviewer. Sau khi được phê duyệt, job triển khai áp dụng plan phù hợp. Kết quả, commit và người phê duyệt được lưu để truy vết.

Nếu pull request vô tình thêm một file chứa access key, secret scanning phải làm CI thất bại. Nếu key đã được commit, nhóm cần thu hồi key và xử lý lịch sử theo quy trình ứng phó, kể cả khi file sau đó đã bị xóa.

## Kết luận

Repository IaC nên lưu mã cấu hình, module, template, test, tài liệu, cấu hình mẫu an toàn và lock file để nhóm review và tái tạo môi trường nhất quán. State, plan, credentials, secret, cache, log và artifact tạm cần được quản lý ở nơi phù hợp và loại khỏi Git. Một `.gitignore` được thiết kế đúng, kết hợp secret scanning, kiểm tra nội dung đã stage, CI/CD và review thay đổi sẽ giúp repository giữ được lịch sử hữu ích mà không biến Git thành nơi lưu dữ liệu vận hành hoặc bí mật.
