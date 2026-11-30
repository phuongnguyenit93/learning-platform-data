# Quản lý plugin cache, nguồn cài đặt và môi trường bị hạn chế mạng

## 1. Vì sao cần quản lý cách Terraform cài provider?

Terraform dùng provider để giao tiếp với nền tảng và dịch vụ bên ngoài. Khi chạy `terraform init`, Terraform xác định các provider mà cấu hình cần, tìm phiên bản phù hợp với yêu cầu và lock file, sau đó tải gói tương ứng cho hệ điều hành và kiến trúc CPU của môi trường chạy.

Theo mặc định, provider thường được tải từ Terraform Registry công khai. Cách này thuận tiện khi máy chạy có kết nối Internet, nhưng có thể gặp khó khăn trong các môi trường doanh nghiệp có proxy, firewall, mạng riêng hoặc chính sách không cho phép truy cập trực tiếp Internet. Nhiều runner CI/CD cũng cần cài cùng một provider lặp đi lặp lại, gây tốn băng thông và thời gian.

Terraform cung cấp các cơ chế để điều khiển quá trình cài provider:

- **Plugin cache:** giữ lại các gói provider đã tải để những lần khởi tạo sau có thể tái sử dụng.
- **Provider installation methods:** quy định Terraform tìm provider từ nguồn nào, ví dụ thư mục mirror trên filesystem, network mirror hoặc Registry trực tiếp.
- **Filesystem mirror:** lưu các gói provider trong một cấu trúc thư mục để máy khác có thể cài đặt mà không cần tải từ Registry công khai.
- **Network mirror:** cung cấp provider qua một máy chủ nội bộ hỗ trợ giao thức mirror của Terraform.

Các cơ chế này có vai trò khác nhau. Cache giảm tải việc tải lại; mirror là nguồn cài đặt được cấu hình rõ ràng. Trong môi trường bị hạn chế mạng, hiểu sự khác biệt này giúp thiết kế quy trình cài đặt ổn định, kiểm soát nguồn phát hành và bảo đảm các runner dùng đúng phiên bản provider.

## 2. Terraform tìm và cài provider như thế nào?

Trong block `required_providers`, module khai báo source address và version constraint. Ví dụ:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
```

Khi chạy `terraform init`, Terraform thực hiện các công việc chính:

1. Đọc cấu hình và xác định các provider cần thiết.
2. Xem xét version constraint và dependency lock file `.terraform.lock.hcl`.
3. Xác định phương thức cài đặt provider phù hợp theo CLI configuration.
4. Tìm phiên bản phù hợp từ nguồn cài đặt được cấu hình.
5. Chọn gói tương ứng với hệ điều hành và kiến trúc CPU.
6. Kiểm tra checksum và thông tin xác minh có liên quan.
7. Cài provider vào thư mục dữ liệu làm việc của Terraform để sử dụng trong các lần chạy tiếp theo.

Provider package phụ thuộc vào nền tảng. Ví dụ, runner Linux x86-64 thường dùng nền tảng `linux_amd64`, trong khi runner Windows x86-64 dùng `windows_amd64`. Một mirror chỉ chứa gói cho Linux sẽ không đủ nếu dự án còn chạy trên Windows hoặc kiến trúc khác.

Cấu hình module cho biết Terraform cần provider nào; CLI configuration quyết định cách tìm và cài các provider đó trên máy chạy. Đây là hai lớp cấu hình khác nhau.

## 3. Plugin cache là gì?

Plugin cache là thư mục trên máy chạy dùng để lưu các gói provider đã tải. Khi một thư mục làm việc khác cần cùng provider và phiên bản, Terraform có thể tái sử dụng gói trong cache thay vì tải lại từ nguồn cài đặt.

Cache hữu ích khi:

- Một máy phát triển thường xuyên làm việc với nhiều dự án Terraform.
- Runner CI/CD thực hiện nhiều lần `init` với cùng bộ provider.
- Nhiều root module dùng chung một tập provider và phiên bản.
- Muốn giảm thời gian tải và lượng dữ liệu truyền qua mạng.

Plugin cache không thay thế cấu hình nguồn cài đặt. Terraform vẫn dựa vào các phương thức cài đặt provider để xác định provider nào được phép sử dụng và lấy thông tin phiên bản. Cache giúp tái sử dụng gói đã có trong quá trình cài đặt; nó không tự tạo ra một nguồn phát hành đáng tin cậy hoặc thay thế Registry/mirror.

### Khai báo plugin_cache_dir

Plugin cache được cấu hình trong Terraform CLI configuration, không phải trong block `terraform` của tệp `.tf`.

Ví dụ trên Linux:

```hcl
# ~/.terraformrc hoặc tệp CLI config được chỉ định
plugin_cache_dir = "/home/terraform/.terraform.d/plugin-cache"
```

Ví dụ trên Windows:

```hcl
plugin_cache_dir = "C:/Users/terraform/AppData/Local/terraform.d/plugin-cache"
```

Thư mục cache phải tồn tại trước khi chạy Terraform và tài khoản thực thi cần có quyền đọc, ghi phù hợp. Terraform không tự tạo thư mục cache nếu đường dẫn chưa tồn tại.

Sau khi cấu hình, chạy lại:

```bash
terraform init
```

Ở lần đầu, Terraform vẫn cần lấy provider từ một nguồn cài đặt hợp lệ. Những lần khởi tạo tiếp theo có thể tái sử dụng gói đã lưu trong cache nếu provider và phiên bản tương ứng có sẵn.

### Giới hạn của plugin cache

Cần lưu ý một số giới hạn:

- Cache không phải kho mirror độc lập và không thay thế quy trình quản lý nguồn provider.
- Terraform không tự động dọn các phiên bản cũ trong plugin cache. Người quản trị cần có chính sách dọn dẹp phù hợp.
- Không nên để nhiều tiến trình Terraform đồng thời ghi vào cùng một plugin cache nếu chưa có cơ chế điều phối phù hợp; cache không được bảo đảm an toàn cho mọi tình huống truy cập đồng thời.
- Plugin cache không được dùng chung chính thư mục với filesystem mirror.
- Cache chỉ hữu ích khi máy chạy có thể truy cập được thư mục đó và có quyền phù hợp.

Trong CI/CD, nên cân nhắc cache riêng theo runner hoặc theo cơ chế chia sẻ đã được kiểm soát. Nếu nhiều job dùng chung cache, cần đánh giá nguy cơ xung đột và cách khóa truy cập trước khi triển khai.

## 4. Terraform CLI configuration

Terraform CLI configuration là tệp cấu hình dành cho chương trình Terraform CLI trên máy chạy. Tệp này điều khiển cách cài provider, cache, credentials helper và một số hành vi CLI khác.

Vị trí mặc định thường là:

| Hệ điều hành | Vị trí mặc định |
|---|---|
| Linux | `$HOME/.terraformrc` |
| macOS | `$HOME/.terraformrc` |
| Windows | `%APPDATA%/terraform.rc` |

Có thể chỉ định một tệp CLI configuration khác bằng biến môi trường `TF_CLI_CONFIG_FILE`. Ví dụ trên Linux:

```bash
export TF_CLI_CONFIG_FILE="/etc/terraform/terraform.rc"
```

Trên Windows PowerShell:

```powershell
$env:TF_CLI_CONFIG_FILE = "C:\terraform\terraform.rc"
```

Đường dẫn được truyền cho Terraform phải tồn tại và có thể đọc được bởi tài khoản chạy lệnh. Biến môi trường này giúp CI/CD sử dụng một cấu hình CLI được quản lý tập trung mà không cần thay đổi tệp cấu hình trong repository.

Không nên nhầm CLI configuration với các tệp `.tf` của module. CLI configuration thường thuộc môi trường thực thi, còn các tệp `.tf` mô tả hạ tầng của dự án.

## 5. Các phương thức cài đặt provider

Terraform hỗ trợ nhiều phương thức cài đặt provider. Có thể khai báo trong block `provider_installation` của CLI configuration.

### direct

Phương thức `direct` cho phép Terraform tìm provider trực tiếp từ nguồn gốc của provider, thường là Registry tương ứng với source address.

```hcl
provider_installation {
  direct {}
}
```

Đây là cách phù hợp khi máy chạy có thể truy cập Registry và chính sách mạng cho phép tải provider trực tiếp.

Có thể giới hạn provider nào được cài trực tiếp bằng `include` hoặc `exclude`:

```hcl
provider_installation {
  direct {
    exclude = ["registry.terraform.io/hashicorp/*"]
  }
}
```

Ví dụ trên loại trừ các provider thuộc namespace `hashicorp` khỏi phương thức direct. Nếu không có phương thức cài đặt nào khác phù hợp cho provider bị loại trừ, Terraform sẽ không thể cài provider đó.

### filesystem_mirror

Filesystem mirror là thư mục chứa các gói provider theo cấu trúc mà Terraform nhận diện. Có thể lưu mirror trên ổ đĩa cục bộ, ổ đĩa gắn vào máy hoặc một thư mục được đồng bộ từ kho nội bộ.

Ví dụ:

```hcl
provider_installation {
  filesystem_mirror {
    path = "/opt/terraform/provider-mirror"
  }

  direct {}
}
```

Terraform tìm các provider trong filesystem mirror trước, đồng thời có thể dùng direct cho provider không được mirror cung cấp. Trong môi trường cần chặn truy cập Internet, có thể giới hạn phương thức cài đặt chỉ ở mirror đã được phê duyệt.

Filesystem mirror phù hợp khi:

- Mạng triển khai không có Internet.
- Tổ chức muốn kiểm soát gói provider trước khi đưa vào môi trường nội bộ.
- Cần phân phối cùng một bộ provider cho nhiều runner.
- Muốn lưu trữ provider theo quy trình quản lý artifact của doanh nghiệp.

### network_mirror

Network mirror là máy chủ cung cấp provider thông qua giao thức mirror của Terraform. Máy chủ có thể đặt trong mạng nội bộ hoặc hạ tầng artifact của tổ chức nếu hỗ trợ đúng giao thức.

```hcl
provider_installation {
  network_mirror {
    url = "https://terraform-mirror.example.internal/"
  }

  direct {}
}
```

URL của network mirror cần dùng giao thức và cấu trúc endpoint theo yêu cầu của Terraform provider network mirror protocol. Trong môi trường thực tế, cần dùng HTTPS, chứng chỉ TLS hợp lệ và xác thực mạng phù hợp. Một máy chủ web chỉ chứa các file ZIP thông thường chưa chắc đã là network mirror hợp lệ.

### Kết hợp nhiều phương thức

Có thể khai báo nhiều phương thức và dùng include/exclude để điều khiển provider nào được phép cài từ nguồn nào:

```hcl
provider_installation {
  filesystem_mirror {
    path = "/opt/terraform/provider-mirror"
    include = [
      "registry.terraform.io/hashicorp/*"
    ]
  }

  network_mirror {
    url = "https://terraform-mirror.example.internal/"
    include = [
      "registry.terraform.io/acme/*"
    ]
  }

  direct {
    exclude = [
      "registry.terraform.io/hashicorp/*",
      "registry.terraform.io/acme/*"
    ]
  }
}
```

Trong ví dụ, provider HashiCorp được tìm từ filesystem mirror; provider thuộc namespace `acme` được tìm từ network mirror. Các provider này bị loại khỏi direct. Cách cấu hình cụ thể cần khớp với source address và chính sách của tổ chức.

Khi một provider có thể được cung cấp bởi nhiều phương thức cài đặt, Terraform áp dụng quy tắc lựa chọn phiên bản dựa trên các nguồn phù hợp. Không nên giả định rằng chỉ vì một mirror được khai báo trước thì mọi phiên bản từ mirror đó luôn được ưu tiên hơn mọi nguồn khác. Hãy thiết kế include/exclude để phạm vi nguồn rõ ràng và dễ kiểm tra.

## 6. Cấu trúc filesystem mirror

Filesystem mirror cần tổ chức thư mục theo hostname, namespace, type, version và nền tảng. Cấu trúc phổ biến có dạng:

```text
provider-mirror/
└── registry.terraform.io/
    └── hashicorp/
        └── aws/
            └── 5.50.0/
                ├── linux_amd64/
                │   └── terraform-provider-aws_5.50.0_linux_amd64.zip
                └── windows_amd64/
                    └── terraform-provider-aws_5.50.0_windows_amd64.zip
```

Terraform sử dụng metadata của mirror để tìm các phiên bản và gói nền tảng phù hợp. Khi tự tạo filesystem mirror, cần tuân thủ cấu trúc và metadata mà Terraform yêu cầu. Tránh đổi tên ZIP tùy tiện hoặc đặt gói vào một thư mục không đúng quy ước.

Cách đơn giản và an toàn hơn là dùng lệnh `terraform providers mirror` để tạo mirror từ các yêu cầu provider trong module:

```bash
terraform providers mirror ./provider-mirror
```

Có thể chỉ định thêm nền tảng cần đóng gói:

```bash
terraform providers mirror \
  -platform=linux_amd64 \
  -platform=windows_amd64 \
  ./provider-mirror
```

Lệnh này tạo cấu trúc mirror và metadata phù hợp cho các provider mà cấu hình yêu cầu. Nó có thể dùng lock file hiện có để xác định phiên bản đã chọn. Vì vậy, nên tạo và review `.terraform.lock.hcl` trước khi đóng gói provider cho môi trường bị hạn chế mạng.

Nếu runner sử dụng macOS ARM64 hoặc Linux ARM64, hãy thêm các nền tảng tương ứng, ví dụ `darwin_arm64` hoặc `linux_arm64`, nếu provider có phát hành gói cho nền tảng đó.

## 7. Tạo mirror trong môi trường có Internet

Một quy trình phổ biến là dùng một máy chuẩn bị có Internet để tải provider, sau đó chuyển mirror vào mạng nội bộ.

**Bước 1 — Chuẩn bị cấu hình và lock file**

Trong thư mục root module, khai báo đầy đủ provider và version constraint. Chạy:

```bash
terraform init
```

Terraform tải provider, chọn phiên bản và tạo hoặc cập nhật `.terraform.lock.hcl`. Review lock file và xác nhận các provider, phiên bản đúng với mục tiêu phát hành.

**Bước 2 — Tạo mirror cho các nền tảng mục tiêu**

```bash
terraform providers mirror \
  -platform=linux_amd64 \
  -platform=windows_amd64 \
  ./provider-mirror
```

Lệnh tạo các gói provider và metadata cần thiết. Kiểm tra thư mục đầu ra có đủ source address, phiên bản và platform mà các runner cần.

**Bước 3 — Kiểm tra và chuyển mirror**

Đóng gói thư mục mirror bằng quy trình artifact nội bộ. Có thể tính checksum cho gói mirror, lưu manifest, ký artifact hoặc đưa vào kho artifact được kiểm soát. Chuyển artifact qua kênh đã được tổ chức phê duyệt.

**Bước 4 — Cài đặt trên máy bị hạn chế mạng**

Giải nén mirror vào đường dẫn mà máy chạy có thể đọc. Cấu hình CLI để sử dụng filesystem mirror:

```hcl
provider_installation {
  filesystem_mirror {
    path = "/opt/terraform/provider-mirror"
  }
}
```

Với cấu hình chỉ có filesystem mirror, Terraform sẽ tìm provider trong mirror đó. Nếu provider hoặc nền tảng không có gói tương ứng, quá trình `init` sẽ thất bại thay vì tự chuyển sang Registry công khai.

**Bước 5 — Khởi tạo và xác minh**

Trong môi trường mục tiêu, chạy:

```bash
terraform init
terraform validate
terraform plan
```

Xác nhận Terraform cài đúng provider, đúng phiên bản đã khóa và không cần truy cập nguồn ngoài dự kiến. Review plan trước khi áp dụng.

## 8. Làm việc trong môi trường bị hạn chế mạng

Môi trường bị hạn chế mạng có thể có nhiều mức độ khác nhau:

- Chặn toàn bộ Internet.
- Chỉ cho phép truy cập một số hostname.
- Bắt buộc đi qua HTTP proxy.
- Chỉ cho phép truy cập Registry nội bộ.
- Chỉ cho phép cài binary đã được phê duyệt và kiểm tra trước.

Cần xác định chính sách mạng trước khi chọn phương thức cài provider. Nếu chỉ cần truy cập qua proxy, có thể cấu hình biến môi trường proxy cho tiến trình Terraform theo chính sách của tổ chức. Nếu không có đường kết nối đến Registry công khai, hãy sử dụng filesystem mirror hoặc network mirror nội bộ.

### Proxy

Trong môi trường dùng proxy, Terraform CLI thường nhận các biến môi trường proxy theo quy ước của công cụ HTTP, ví dụ:

```bash
export HTTPS_PROXY="http://proxy.example.internal:8080"
export HTTP_PROXY="http://proxy.example.internal:8080"
export NO_PROXY="localhost,127.0.0.1,.example.internal"
```

Tên biến và cách cấu hình có thể phụ thuộc hệ điều hành và môi trường chạy. Không ghi thông tin xác thực proxy trực tiếp vào repository. Nếu proxy sử dụng chứng chỉ CA nội bộ, cần cài đặt và cấu hình trust store theo chính sách hệ điều hành để TLS được xác minh đúng cách.

### Private registry hoặc network mirror

Nếu tổ chức vận hành private registry hoặc network mirror, hãy xác định rõ:

- Source address của provider được mirror.
- URL endpoint của mirror.
- Chứng chỉ TLS và cơ chế xác thực mạng.
- Quy trình đồng bộ phiên bản và checksum.
- Chính sách lưu giữ phiên bản và xử lý bản phát hành bị thu hồi.
- Cách runner được phép truy cập mirror.

Một private registry có thể quản lý provider riêng hoặc cung cấp các provider qua namespace của tổ chức. Cần khai báo source address đúng với hostname và namespace mà registry cung cấp.

### Không giả định cache đồng nghĩa offline

Nếu máy đã có provider trong cache, một số lần khởi tạo có thể nhanh hơn và giảm tải mạng. Tuy nhiên, không nên thiết kế môi trường air-gapped chỉ dựa trên plugin cache. Để cài provider mới, cài lại runner hoặc khôi phục môi trường sạch, cần có nguồn cài đặt truy cập được, thường là mirror nội bộ.

## 9. Kết hợp lock file với cache và mirror

Tệp `.terraform.lock.hcl` ghi nhận provider source, phiên bản đã chọn và các hash liên quan đến gói phát hành. Lock file giúp những lần khởi tạo tiếp theo dùng cùng lựa chọn provider, đồng thời hỗ trợ kiểm tra tính toàn vẹn của package.

Trong môi trường có mirror, nên quản lý lock file như một phần của mã nguồn:

1. Chạy `terraform init` trong môi trường được phép tải provider.
2. Review source address, version và hash trong `.terraform.lock.hcl`.
3. Commit lock file cùng thay đổi cấu hình.
4. Dùng `terraform providers mirror` để đóng gói provider cho các platform cần thiết.
5. Phân phối mirror và lock file qua kênh artifact nội bộ.
6. Trên runner bị hạn chế mạng, chạy `terraform init` và xác minh không có thay đổi ngoài dự kiến trong lock file.

Khi cần thêm nền tảng mới vào lock file, có thể dùng:

```bash
terraform providers lock \
  -platform=linux_amd64 \
  -platform=windows_amd64
```

Lệnh này yêu cầu Terraform tính và ghi nhận checksum cho các nền tảng được chỉ định theo các nguồn provider hiện có. Chỉ chạy khi môi trường có thể truy cập nguồn provider phù hợp hoặc nguồn mirror cần thiết.

Lock file và mirror bổ sung cho nhau: lock file ghi nhận phiên bản và hash mong đợi; mirror cung cấp gói provider để cài đặt. Cache giúp tái sử dụng gói đã tải. Cả ba không thay thế việc xác minh nguồn gốc và kiểm soát quyền truy cập.

## 10. Quản lý plugin cache và mirror trong CI/CD

Runner CI/CD thường tạo môi trường làm việc mới cho mỗi job. Nếu không có cache, mỗi job có thể tải lại các provider giống nhau. Có thể cấu hình cache trên runner hoặc dùng cache của hệ thống CI/CD để giảm thời gian khởi tạo.

Một quy trình nên làm rõ:

- Đường dẫn cache có tồn tại và runner có quyền ghi không.
- Cache được chia sẻ giữa job nào và có rủi ro truy cập đồng thời không.
- Nguồn provider được phép dùng là Registry, network mirror hay filesystem mirror.
- Lock file có được commit và review cùng thay đổi cấu hình không.
- Runner cần những nền tảng nào.
- Cách dọn dẹp cache cũ và cập nhật mirror.
- Cách xác minh nguồn và checksum của provider.

Nếu pipeline chạy trên nhiều loại runner, mirror cần chứa gói cho từng hệ điều hành và kiến trúc. Nếu pipeline chạy trong container, đường dẫn cache phải được mount đúng và có quyền phù hợp trong container. Không nên giả định cache trên host tự động xuất hiện trong container.

Một ví dụ về cấu hình CLI dành cho runner Linux:

```hcl
plugin_cache_dir = "/var/cache/terraform/providers"

provider_installation {
  filesystem_mirror {
    path = "/srv/terraform/provider-mirror"
  }
}
```

Đường dẫn cần được tạo và cấp quyền trước khi chạy Terraform. Có thể đưa tệp CLI config vào image runner đã được quản lý hoặc truyền đường dẫn qua `TF_CLI_CONFIG_FILE`.

Với môi trường production, nên giữ quy trình phê duyệt nâng cấp provider: cập nhật constraint khi cần, tạo mirror, review lock file, validate và plan trong pipeline, sau đó mới áp dụng theo quyền được cấp.

## 11. Bảo mật và quản trị nguồn provider

Provider là chương trình thực thi trong môi trường chạy Terraform và có thể gọi API với quyền mà credentials của runner được cấp. Vì vậy, việc kiểm soát nguồn provider là một phần của bảo mật chuỗi cung ứng phần mềm.

Một số nguyên tắc cần áp dụng:

- Chỉ cho phép source address và namespace đã được tổ chức phê duyệt.
- Dùng mirror hoặc private registry được kiểm soát khi cần giới hạn nguồn tải.
- Bảo vệ endpoint mirror bằng TLS và quyền truy cập phù hợp.
- Review checksum, lock file và thông tin phát hành trước khi phân phối.
- Hạn chế quyền IAM hoặc quyền API của runner theo nguyên tắc least privilege.
- Không để credentials trong CLI config, tệp HCL hoặc artifact mirror.
- Ghi log quá trình cập nhật mirror và phiên bản provider được đưa vào.
- Có quy trình loại bỏ phiên bản có lỗ hổng hoặc bị thu hồi.

Không nên coi việc một provider xuất hiện trên Registry là đủ để tự động tin cậy trong mọi môi trường. Cần đánh giá namespace, nhà phát hành, lịch sử phát hành, nguồn mã và chính sách tổ chức.

## 12. Sự cố thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `terraform init` không tìm thấy provider | Mirror thiếu provider, version hoặc platform | Kiểm tra source address, version và cấu trúc thư mục mirror |
| Không tải được provider từ Registry | Firewall, proxy hoặc DNS chặn kết nối | Kiểm tra chính sách mạng, proxy và endpoint |
| Lỗi quyền ghi plugin cache | Thư mục cache không tồn tại hoặc tài khoản thiếu quyền | Tạo thư mục và cấp quyền phù hợp |
| Cache không giảm thời gian tải | Cache khác đường dẫn, phiên bản khác hoặc nguồn không dùng lại được | Kiểm tra CLI config và phiên bản provider |
| Runner Linux hoạt động, Windows thất bại | Mirror thiếu gói `windows_amd64` | Tạo lại mirror với các platform cần thiết |
| Lock file thay đổi bất ngờ | Phiên bản provider thay đổi hoặc lệnh init nâng cấp | Review diff, constraint và lệnh init đã chạy |
| Cảnh báo checksum | Hash trong lock file không khớp hoặc nguồn gói khác | Dừng cài đặt, xác minh mirror và nguồn phát hành |
| Không truy cập được network mirror | Sai URL, TLS hoặc endpoint không hỗ trợ protocol | Kiểm tra endpoint, chứng chỉ và giao thức mirror |

Khi gặp lỗi, không nên xóa lock file hoặc bỏ qua xác minh checksum để thử lại một cách tùy tiện. Hãy xác định nguồn cài đặt nào được chọn, provider nào đang được yêu cầu và gói cho platform nào bị thiếu.

Có thể kiểm tra provider mà module phụ thuộc bằng:

```bash
terraform providers
```

Lệnh này hiển thị các provider được yêu cầu trong cấu hình và module. Kết hợp với thông báo của `terraform init`, lock file và cấu trúc mirror để khoanh vùng nguyên nhân.

## 13. Quy trình thực hành tổng hợp

Giả sử nhóm có một root module quản lý AWS. Developer có Internet, nhưng runner production chỉ được truy cập kho artifact nội bộ.

Một quy trình thực hành có thể gồm:

1. Khai báo provider AWS và version constraint trong `required_providers`.
2. Chạy `terraform init` trên máy chuẩn bị được phép truy cập Registry.
3. Review và commit `.terraform.lock.hcl`.
4. Chạy `terraform providers mirror` với các platform runner cần.
5. Đưa mirror vào kho artifact đã được kiểm tra và phê duyệt.
6. Đồng bộ mirror vào máy chủ nội bộ hoặc cung cấp qua network mirror.
7. Cấu hình Terraform CLI trên runner để chỉ dùng nguồn mirror đã phê duyệt.
8. Chạy `terraform init` trên runner và xác minh provider được cài từ mirror.
9. Chạy `terraform validate` và `terraform plan`.
10. Review kế hoạch và triển khai theo quy trình CI/CD.

Sơ đồ:

```mermaid
flowchart TD
    A[Root module và lock file] --> B[Máy chuẩn bị có Internet]
    B --> C[terraform init]
    C --> D[Review .terraform.lock.hcl]
    D --> E[terraform providers mirror]
    E --> F[Kho artifact được kiểm soát]
    F --> G[Filesystem hoặc network mirror nội bộ]
    G --> H[Runner bị hạn chế mạng]
    H --> I[terraform init]
    I --> J[terraform validate và plan]
    J --> K[Review và triển khai]
```

Quy trình này giúp provider được tải từ nguồn đã kiểm soát, đúng phiên bản và đúng nền tảng. Nếu có thay đổi provider, nhóm cần cập nhật lock file và mirror như một thay đổi dependency có thể review.

## 14. Ghi nhớ

Plugin cache lưu các gói provider đã tải để giảm tải việc cài đặt lặp lại. Provider installation methods xác định nguồn Terraform được phép dùng để cài provider: filesystem mirror, network mirror hoặc direct. Trong môi trường hạn chế mạng, mirror là thành phần quan trọng để cung cấp provider cho runner mà không phụ thuộc truy cập Registry công khai.

Để vận hành ổn định, hãy khai báo source và version constraint rõ ràng, quản lý `.terraform.lock.hcl`, tạo mirror cho đủ nền tảng, cấu hình CLI bằng tệp phù hợp và kiểm tra nguồn phát hành. Cache, mirror và lock file hỗ trợ các mục tiêu khác nhau; kết hợp đúng cách cùng quy trình review, validate và plan giúp triển khai Terraform có kiểm soát trong cả môi trường có Internet lẫn mạng nội bộ.
