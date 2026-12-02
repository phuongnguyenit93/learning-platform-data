# Phân biệt ghim phiên bản với khả năng tái lập hoàn toàn

Trong Infrastructure as Code (IaC), ghim phiên bản (version pinning) giúp xác định chính xác phiên bản của công cụ hoặc thành phần phụ thuộc mà một lần triển khai sử dụng. Đây là bước quan trọng để giảm thay đổi bất ngờ giữa các lần chạy. Tuy nhiên, một cấu hình đã ghim phiên bản vẫn chưa chắc có thể tái tạo toàn bộ môi trường giống lần trước.

Khả năng tái lập (reproducibility) đòi hỏi kiểm soát toàn bộ đầu vào có ảnh hưởng đến kết quả: mã IaC, provider, module, image, gói phần mềm, hệ điều hành, runner, biến môi trường, dữ liệu bên ngoài, cấu hình nền tảng và cách cung cấp secret. Nếu một thành phần vẫn thay đổi theo thời gian hoặc phụ thuộc vào môi trường chạy, cùng một mã có thể tạo ra kết quả khác nhau.

Bài học này phân biệt hai mức kiểm soát, giải thích những nguồn biến động thường bị bỏ sót và trình bày cách thiết kế quy trình để có thể dựng lại một môi trường với kết quả nhất quán.

## 1. Ghim phiên bản là gì?

Ghim phiên bản là chỉ định rõ phiên bản cần sử dụng của một công cụ, thư viện, provider, module, image hoặc artifact. Thay vì để hệ thống tự chọn phiên bản mới nhất, nhóm xác định phiên bản cụ thể hoặc một khoảng phiên bản được chấp nhận.

Ví dụ:

- Dùng một phiên bản Terraform đã được kiểm thử trong pipeline.
- Khóa phiên bản provider cloud để thay đổi hành vi không xảy ra ngoài dự kiến.
- Tham chiếu module IaC bằng release tag hoặc commit cụ thể.
- Dùng container image theo digest thay vì một tag có thể được cập nhật.
- Cài gói hệ điều hành theo phiên bản đã xác định.

Ghim phiên bản giúp giới hạn một nguồn biến động. Khi một dependency được nâng cấp, thay đổi trở thành quyết định có chủ đích: nhóm cập nhật ràng buộc phiên bản, tạo plan hoặc build mới, kiểm thử rồi phát hành.

### Ví dụ về ràng buộc phiên bản

Một cấu hình Terraform có thể khai báo phiên bản Terraform và provider:

~~~hcl
terraform {
  required_version = "= 1.9.8"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 5.80.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}
~~~

Ví dụ này yêu cầu một phiên bản Terraform và provider cụ thể. Nhóm vẫn cần tạo và quản lý file lock của provider để ghi nhận phiên bản package đã chọn cùng checksum. Ràng buộc trong mã và lock file có vai trò bổ sung cho nhau: ràng buộc thể hiện phiên bản được chấp nhận, còn lock file ghi nhận lựa chọn cụ thể mà quá trình khởi tạo đã giải quyết.

Ghim phiên bản không có nghĩa là không bao giờ nâng cấp. Nó có nghĩa là nâng cấp phải được thực hiện có kiểm soát, có kiểm thử và có thể truy vết.

## 2. Khả năng tái lập hoàn toàn là gì?

Khả năng tái lập là khả năng dựng lại một môi trường hoặc tạo lại một artifact từ các đầu vào đã được xác định, kiểm soát và lưu giữ đủ để kết quả có thể dự đoán và xác minh.

Tùy mục tiêu, tái lập có thể mang các mức khác nhau:

- **Tái lập chức năng:** môi trường mới có hành vi và cấu hình cần thiết tương đương với môi trường ban đầu.
- **Tái lập cấu trúc:** các resource, quan hệ, phiên bản và tham số hạ tầng được dựng lại theo cùng mô tả.
- **Tái lập artifact:** quá trình build tạo ra cùng artifact hoặc cùng digest từ cùng đầu vào.
- **Tái lập bit-for-bit:** đầu ra nhị phân giống hệt từng byte. Mức này đòi hỏi kiểm soát chặt timestamp, thứ tự file, metadata, kiến trúc, compiler và nhiều chi tiết của build.

Không phải mọi hệ thống đều cần tái lập bit-for-bit. Với IaC, mục tiêu thường là dựng lại hạ tầng có cấu trúc, phiên bản và hành vi tương đương; với image hoặc binary có yêu cầu kiểm chứng nguồn gốc, tái lập artifact ở mức byte có thể rất quan trọng.

Một môi trường tái lập được cần có đủ thông tin để trả lời:

- Mã IaC và module nào đã được sử dụng?
- Phiên bản công cụ và provider nào đã chạy?
- Artifact, image và gói phần mềm nào đã được cài?
- Runner chạy trên hệ điều hành và kiến trúc nào?
- Giá trị đầu vào và cấu hình môi trường nào đã ảnh hưởng đến kết quả?
- Dữ liệu bên ngoài được đọc từ đâu và tại thời điểm nào?
- Secret được cấp theo phiên bản hoặc chính sách nào?
- Những tài nguyên nền tảng và state nào cần được khôi phục hoặc tạo lại?

Nếu thiếu một đầu vào quan trọng, nhóm có thể chỉ dựng được một môi trường gần giống chứ không tái lập được môi trường đã chạy trước đó.

## 3. Ghim phiên bản và tái lập là hai mức kiểm soát khác nhau

Ghim phiên bản là một kỹ thuật cụ thể; tái lập là thuộc tính của toàn bộ quy trình. Ghim phiên bản giúp giảm biến động nhưng không bao phủ tất cả nguồn đầu vào.

| Khía cạnh | Chỉ ghim phiên bản | Hướng tới tái lập |
|---|---|---|
| Terraform/CLI | Cố định phiên bản công cụ | Cố định phiên bản, checksum hoặc nguồn phân phối; ghi nhận cách cài đặt |
| Provider | Ghim phiên bản provider | Ghim phiên bản và checksum bằng lock file; kiểm soát nguồn tải |
| Module | Dùng version tag | Dùng release bất biến hoặc commit đầy đủ; giữ nguồn và nội dung đã dùng |
| Container | Dùng tag như 2.4.1 | Tham chiếu digest bất biến và giữ artifact trong registry |
| OS package | Chỉ định một số package version | Dùng repository snapshot hoặc package artifact có checksum |
| Runner | Chọn loại runner chung | Cố định image, hệ điều hành, kiến trúc và các công cụ cài thêm |
| Đầu vào | Khai báo biến chính | Lưu cấu hình, kiểu dữ liệu, giá trị được phép và nguồn cấp |
| Dữ liệu bên ngoài | Không kiểm soát đầy đủ | Khóa phiên bản, snapshot hoặc ghi nhận dữ liệu và thời điểm truy xuất |
| Secret | Dùng secret manager | Kiểm soát cách tham chiếu, quyền, phiên bản và chính sách rotation |
| Kết quả | Ít thay đổi ngoài ý muốn hơn | Có thể dựng lại và xác minh kết quả theo tiêu chí đã định |

Ví dụ, pipeline đã ghim Terraform 1.9.8 và provider AWS 5.80.0. Tuy nhiên, cấu hình vẫn tham chiếu container image bằng tag latest, cài gói từ repository đang thay đổi và lấy danh sách subnet từ một nguồn dữ liệu không cố định. Lần chạy sau có thể tạo môi trường khác dù phiên bản Terraform và provider không đổi.

## 4. Những lớp đầu vào cần kiểm soát

Muốn tái lập một môi trường IaC, cần xem xét toàn bộ chuỗi đầu vào thay vì chỉ kiểm tra file cấu hình chính.

### Mã nguồn IaC và module

Mã nguồn cần được quản lý phiên bản, review và gắn với một commit xác định. Nếu module được tham chiếu bằng nhánh Git như main, nội dung module có thể thay đổi mà không cần sửa mã gọi module.

Ví dụ một tham chiếu Git không cố định:

~~~hcl
module "network" {
  source = "git::https://example.invalid/platform/network.git?ref=main"
}
~~~

Nhánh main là một tham chiếu có thể di chuyển. Để tăng khả năng tái lập, hãy dùng release tag bất biến theo quy ước của nhóm hoặc commit đầy đủ:

~~~hcl
module "network" {
  source = "git::https://example.invalid/platform/network.git?ref=4d7c9a2f8b1e6c0a5d3f9e7b2c1a8d6e4f0b1234"
}
~~~

Một tag Git vẫn có thể bị di chuyển nếu kho cho phép sửa tag. Commit hash xác định nội dung cụ thể hơn. Nhóm cũng cần giữ quyền truy cập vào kho và đảm bảo commit đó vẫn có thể tải được khi cần dựng lại.

### Công cụ IaC và provider

Cần kiểm soát phiên bản của:

- CLI hoặc runtime dùng để chạy IaC.
- Provider và plugin.
- Module dùng chung.
- Công cụ định dạng, validate, policy và test.
- Runtime hoặc SDK mà các plugin phụ thuộc.

Với Terraform, file .terraform.lock.hcl ghi nhận lựa chọn provider và checksum package. Nên đưa lock file vào hệ thống quản lý phiên bản và dùng chế độ chỉ đọc lock file trong pipeline khi mục tiêu là tái sử dụng lựa chọn đã được kiểm duyệt:

~~~text
terraform init -lockfile=readonly
~~~

Lock file không khóa mọi thứ. Nó không tự cố định module Git, API của cloud, giá trị data source, dữ liệu ngoài hoặc phiên bản Terraform CLI. Những thành phần này cần được quản lý riêng.

### Image và artifact

Container tag như stable hoặc latest có thể trỏ tới nội dung khác ở thời điểm sau. Ngay cả tag có vẻ mang số phiên bản cũng có thể bị ghi đè nếu registry không ngăn việc cập nhật tag.

Tham chiếu digest giúp xác định nội dung image:

~~~text
registry.example.invalid/platform/web@sha256:9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08
~~~

Digest xác định nội dung image theo cơ chế hash của registry. Để tái lập, artifact tương ứng cũng cần được giữ lại trong registry hoặc kho lưu trữ có chính sách retention phù hợp.

### Hệ điều hành và package repository

Cấu hình cài đặt package có thể thay đổi kết quả nếu repository cập nhật phiên bản mới, bỏ package cũ hoặc thay đổi metadata.

Ví dụ, lệnh cài gói mà không khóa phiên bản có thể cài một bản mới hơn trong lần chạy sau. Ngay cả khi đã chỉ định version, package có thể không còn trong repository công khai sau một thời gian.

Các biện pháp kiểm soát gồm:

- Chỉ định phiên bản package rõ ràng.
- Sử dụng repository snapshot hoặc mirror nội bộ có retention.
- Lưu checksum và nguồn artifact.
- Cố định phiên bản image hệ điều hành.
- Ghi nhận kiến trúc CPU và các repository được sử dụng.

### Runner và môi trường thực thi

Cùng một mã có thể chạy khác nhau trên máy Windows, Linux, container hoặc runner có kiến trúc CPU khác nhau. Khác biệt có thể đến từ shell, đường dẫn, biến môi trường, locale, timezone, phiên bản runtime, chứng chỉ CA hoặc công cụ được cài sẵn.

Một pipeline tái lập cần ghi nhận hoặc cố định:

- Hệ điều hành và phiên bản.
- Kiến trúc CPU.
- Runner image hoặc container image theo digest.
- Shell và phiên bản runtime.
- Công cụ phụ trợ và package.
- Locale, timezone và các biến môi trường có ảnh hưởng.
- Cấu hình mạng, proxy và chứng chỉ tin cậy khi truy cập nguồn phụ thuộc.

Runner tự quản lý có thể giúp kiểm soát môi trường tốt hơn, nhưng nhóm phải duy trì bản vá và cập nhật bảo mật. Runner được quản lý có thể tiện hơn, nhưng cần cố định image hoặc ghi nhận phiên bản môi trường thực tế theo khả năng nền tảng.

## 5. Đầu vào động và dữ liệu bên ngoài

Một nguồn gây khác biệt thường bị bỏ sót là dữ liệu được truy vấn tại thời điểm chạy.

Ví dụ:

- Lấy image mới nhất từ một image catalog.
- Truy vấn danh sách subnet hoặc địa chỉ IP hiện tại.
- Đọc giá trị từ secret manager mà không xác định phiên bản.
- Lấy phiên bản package mới nhất từ repository.
- Truy vấn DNS hoặc API của một hệ thống bên ngoài.
- Dùng thời gian hiện tại để tạo tên resource hoặc tính hạn sử dụng.
- Chọn vùng hoặc tài nguyên dựa trên điều kiện môi trường.

Những giá trị này có thể thay đổi dù mã nguồn không đổi. Khi cần tái lập, hãy phân loại từng đầu vào:

1. Giá trị nào cần cố định theo phiên bản?
2. Giá trị nào cần ghi nhận tại thời điểm chạy?
3. Giá trị nào phải được phép thay đổi theo chính sách vận hành?
4. Giá trị nào không thể hoặc không nên cố định vì lý do bảo mật hoặc tính sẵn sàng?

### Data source không đồng nghĩa với dữ liệu bất biến

Một data source trong IaC thường đọc thông tin từ nền tảng hoặc hệ thống bên ngoài. Nó không nhất thiết tạo ra tài nguyên và cũng không đảm bảo giá trị trả về luôn giống nhau.

Ví dụ, một data source tìm image theo tên và chọn bản mới nhất. Khi catalog có image mới, cùng một cấu hình có thể trả về ID khác. Nếu muốn tái lập, hãy lưu ID hoặc phiên bản image đã được phê duyệt và kiểm tra nguồn gốc của nó.

### Timestamp và giá trị ngẫu nhiên

Nếu tên resource chứa timestamp hoặc số ngẫu nhiên, mỗi lần dựng lại có thể tạo tên khác. Điều này có thể cần thiết để tránh xung đột, nhưng làm cho kết quả không hoàn toàn giống lần trước.

Hãy dùng giá trị xác định từ đầu vào đã quản lý khi cần tên ổn định. Nếu cần giá trị ngẫu nhiên để bảo mật hoặc phân biệt instance, hãy lưu nó ở nơi phù hợp và xác định rõ cách khôi phục. Không nên dùng tính ngẫu nhiên như một cách tạo tính duy nhất mà không có quy tắc vòng đời.

## 6. Secret và khả năng tái lập

Secret như mật khẩu, token, private key và chứng chỉ thường được cấp từ secret manager hoặc hệ thống danh tính. Không nên đưa giá trị bí mật trực tiếp vào mã IaC, file lock, image hoặc log.

Tuy nhiên, chỉ tham chiếu tên secret chưa đủ để tái lập. Nếu secret manager trả về phiên bản mới nhất, hai lần chạy có thể nhận giá trị khác nhau sau khi secret được rotation.

Cần xác định mục tiêu:

- **Tái lập an toàn:** dùng secret hiện hành theo chính sách, chấp nhận giá trị thay đổi nhưng vẫn đảm bảo dịch vụ hoạt động.
- **Khôi phục một phiên bản môi trường:** tham chiếu phiên bản secret đã được quản lý nếu nền tảng hỗ trợ, đồng thời giới hạn người có quyền truy cập.
- **Phục hồi sau sự cố:** dùng quy trình cấp lại credential hoặc key theo chính sách, không phụ thuộc vào việc lưu bản sao plaintext trong mã nguồn.

Không phải lúc nào cũng nên cố định secret lâu dài. Credential có thể cần rotation, thu hồi hoặc cấp lại. Khả năng tái lập phải kết hợp với yêu cầu bảo mật và vòng đời credential.

Những thông tin cần ghi nhận có thể gồm định danh secret, hệ thống cấp, phiên bản hoặc thời điểm rotation, quyền truy cập và quy trình cấp lại. Giá trị bí mật thực tế phải được bảo vệ theo chính sách của tổ chức.

## 7. State và backend cũng là một phần của môi trường thực thi

State của công cụ IaC liên kết địa chỉ logic trong mã với tài nguyên thực tế. Backend lưu state, có thể cung cấp khóa đồng thời, lịch sử phiên bản và cơ chế kiểm soát truy cập.

Cần phân biệt:

- **Tái tạo hạ tầng:** dùng mã và đầu vào để tạo lại tài nguyên.
- **Khôi phục state:** khôi phục dữ liệu theo dõi để công cụ tiếp tục quản lý tài nguyên hiện có.
- **Tái lập quy trình thực thi:** dựng lại môi trường runner, dependency, quyền và cấu hình cần để chạy IaC.

Ba việc này liên quan nhưng không thay thế nhau. Một bản sao state không tự tạo lại tài nguyên đã mất; mã IaC không chứa toàn bộ thông tin cần để khôi phục state; và có state cũng không bảo đảm runner hiện tại có đúng công cụ và quyền truy cập.

Khi lưu trữ state dùng chung, cần quản lý quyền truy cập, mã hóa, khóa đồng thời, versioning và backup. State có thể chứa dữ liệu nhạy cảm, kể cả khi đầu ra của công cụ đã che một số giá trị.

## 8. Một pipeline có thể tái lập

Một pipeline nên xác định rõ các đầu vào trước khi chạy và giữ lại bằng chứng đủ để giải thích kết quả.

~~~mermaid
flowchart TD
    A["Commit IaC và cấu hình"] --> B["Chọn runner image cố định"]
    B --> C["Cài công cụ theo phiên bản và checksum"]
    C --> D["Khởi tạo provider/module theo lock"]
    D --> E["Nạp đầu vào đã kiểm soát"]
    E --> F["Lấy secret theo quyền runtime"]
    F --> G["Validate, test và policy checks"]
    G --> H["Tạo plan"]
    H --> I["Review / approval"]
    I --> J["Apply bằng cùng bộ đầu vào"]
    J --> K["Kiểm tra trạng thái và lưu bằng chứng"]
~~~

Các bước nên được tổ chức như sau:

1. **Chọn commit:** pipeline chạy từ một commit cụ thể của mã IaC.
2. **Chọn runner:** dùng môi trường thực thi đã xác định, chẳng hạn container image theo digest.
3. **Cài công cụ:** kiểm tra phiên bản và checksum của CLI, runtime và công cụ phụ trợ.
4. **Khóa dependency:** dùng provider lock file, module reference bất biến và package snapshot.
5. **Nạp đầu vào:** lấy biến môi trường và file cấu hình theo môi trường đã chọn; ghi nhận giá trị không nhạy cảm.
6. **Cấp secret:** dùng workload identity hoặc cơ chế cấp credential ngắn hạn với quyền tối thiểu.
7. **Kiểm tra:** format, validate, unit test, policy check và các kiểm thử cần thiết.
8. **Tạo plan:** lưu plan cùng commit, phiên bản công cụ và thông tin đầu vào có thể công khai.
9. **Review:** người có trách nhiệm xem các hành động create, update, replace và destroy.
10. **Apply:** áp dụng đúng plan đã được chấp thuận, trong cùng điều kiện đầu vào và quyền phù hợp.
11. **Xác minh:** kiểm tra resource, endpoint, health check, state và kết quả vận hành.
12. **Lưu bằng chứng:** giữ log đã loại bỏ secret, metadata build, checksum, phiên bản và kết quả kiểm thử.

Nếu giữa plan và apply có thay đổi ở mã, state, biến đầu vào hoặc actual state, cần tính toán lại và review plan mới. Không nên giả định một plan cũ luôn an toàn để áp dụng sau một khoảng thời gian dài.

## 9. Ví dụ: vì sao ghim provider vẫn chưa đủ?

Giả sử nhóm có cấu hình sau:

~~~hcl
terraform {
  required_version = "= 1.9.8"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 5.80.0"
    }
  }
}

data "aws_ami" "web" {
  most_recent = true
  owners      = ["123456789012"]

  filter {
    name   = "name"
    values = ["web-base-*"]
  }
}

resource "aws_instance" "web" {
  ami           = data.aws_ami.web.id
  instance_type = var.instance_type
}
~~~

Terraform và provider đã được ghim. Nhưng data source vẫn tìm AMI mới nhất khớp điều kiện. Nếu chủ sở hữu phát hành AMI mới, lần chạy sau có thể chọn AMI khác và tạo lại máy chủ.

Để tăng khả năng tái lập, nhóm có thể:

- Xác định AMI ID đã được kiểm thử và phê duyệt cho lần phát hành.
- Lưu ID trong file biến theo môi trường hoặc metadata release.
- Ghi nhận nguồn build, commit và checksum của image nếu có.
- Cập nhật AMI qua một thay đổi có review thay vì tự chọn latest trong mỗi lần chạy.

Ví dụ đầu vào:

~~~hcl
variable "web_ami_id" {
  type        = string
  description = "AMI đã được kiểm thử và phê duyệt"
}

resource "aws_instance" "web" {
  ami           = var.web_ami_id
  instance_type = var.instance_type
}
~~~

Khi dựng lại, nhóm cung cấp cùng AMI ID và các giá trị đầu vào đã lưu. Điều này làm cho lựa chọn image có thể truy vết. Tuy nhiên, môi trường vẫn còn phụ thuộc vào API cloud, quota, vùng triển khai, quyền truy cập và các dịch vụ nền tảng. Tái lập không đồng nghĩa với đảm bảo mọi dịch vụ bên ngoài luôn trả về kết quả giống hệt.

## 10. Kiểm chứng khả năng tái lập

Không thể xác nhận khả năng tái lập chỉ bằng cách đọc cấu hình. Cần thực hiện kiểm chứng bằng một môi trường thử nghiệm hoặc quy trình dựng lại có kiểm soát.

Một cách kiểm tra:

1. Chọn một commit và ghi nhận toàn bộ phiên bản dependency.
2. Dựng môi trường thử nghiệm từ đầu bằng runner đã xác định.
3. Lưu metadata, checksum artifact, plan và kết quả kiểm tra.
4. Hủy môi trường thử nghiệm theo quy trình an toàn.
5. Dựng lại từ cùng commit và bộ đầu vào.
6. So sánh cấu trúc resource, thuộc tính quan trọng, phiên bản artifact và kết quả kiểm thử.
7. Điều tra những khác biệt không giải thích được.

Không nhất thiết mọi ID resource hoặc địa chỉ IP phải giống nhau. Một lần dựng mới có thể nhận ID khác nhưng vẫn có cấu trúc và hành vi tương đương. Nhóm cần xác định tiêu chí so sánh trước khi thử nghiệm.

### Các tiêu chí có thể so sánh

| Nhóm | Tiêu chí kiểm chứng |
|---|---|
| Mã nguồn | Commit và checksum của các tệp cấu hình |
| Toolchain | Phiên bản CLI, provider, module và runtime |
| Artifact | Image digest, package version và checksum |
| Cấu trúc hạ tầng | Loại resource, quan hệ dependency, số lượng và cấu hình |
| Bảo mật | IAM/policy, firewall rule, mã hóa và cách cấp secret |
| Runtime | Health check, endpoint, log và hành vi ứng dụng |
| Dữ liệu | Snapshot, schema hoặc dữ liệu kiểm thử đã xác định |
| Kết quả build | Digest hoặc manifest artifact nếu yêu cầu tái lập build |

Nếu lần dựng thứ hai khác lần đầu, hãy phân loại nguyên nhân: đầu vào chưa cố định, dữ liệu bên ngoài thay đổi, runner khác, resource do nền tảng sinh ra, hoặc hành vi không xác định trong quá trình build.

## 11. Những giới hạn cần hiểu rõ

Một số dịch vụ cloud là dịch vụ được quản lý. Nhà cung cấp có thể cập nhật phần cứng, control plane hoặc phiên bản dịch vụ mà người dùng không thể cố định hoàn toàn. API cũng có thể thay đổi hành vi theo thời gian.

Do đó, cần phân biệt giữa:

- **Phần nhóm kiểm soát:** mã IaC, module, provider package, runner, image, package, đầu vào, policy và secret reference.
- **Phần nền tảng kiểm soát:** hạ tầng vật lý, control plane, dịch vụ quản lý, quota, lịch bảo trì và một số hành vi API.
- **Phần phụ thuộc bên ngoài:** DNS, registry, repository, dịch vụ xác thực, hệ thống dữ liệu và endpoint của bên thứ ba.

Với những phần không thể cố định, nhóm nên ghi nhận giả định, phiên bản hoặc thời điểm quan sát, giới hạn tương thích và phương án phục hồi. Mục tiêu là tạo ra môi trường tương đương trong phạm vi có thể kiểm soát, đồng thời biết rõ những khác biệt còn phụ thuộc nền tảng.

## 12. Những hiểu lầm thường gặp

**“Ghim mọi phiên bản là đã tái lập được.”** Phiên bản công cụ và provider chỉ là một phần của đầu vào. Module, image, package, runner, data source và secret vẫn có thể thay đổi.

**“Tag có số phiên bản luôn bất biến.”** Registry hoặc kho Git có thể cho phép di chuyển tag. Digest hoặc commit hash xác định nội dung cụ thể hơn.

**“Lock file khóa toàn bộ môi trường.”** Lock file của Terraform chủ yếu ghi nhận provider selection và checksum. Nó không tự khóa CLI, module, API cloud, data source hay package OS.

**“Cùng mã luôn tạo cùng kết quả.”** Kết quả còn phụ thuộc đầu vào, trạng thái nền tảng, dữ liệu động, thời gian, kiến trúc và quyền truy cập.

**“Muốn tái lập phải lưu secret plaintext.”** Có thể tái lập quy trình bằng cách tham chiếu secret manager, danh tính workload và chính sách cấp lại credential. Bảo mật và tái lập cần được thiết kế cùng nhau.

**“Hai lần dựng phải có cùng ID tài nguyên.”** ID thường được nền tảng cấp mới. Tiêu chí quan trọng có thể là cấu trúc, thuộc tính, dependency và hành vi tương đương.

**“Tái lập đồng nghĩa với không bao giờ nâng cấp.”** Nâng cấp có kiểm soát là một phần của vòng đời. Nhóm cần lưu phiên bản trước, phiên bản mới, kết quả kiểm thử và cách quay lui.

## 13. Câu hỏi tự kiểm tra

Khi đánh giá một pipeline IaC, hãy thử trả lời:

- Công cụ IaC, provider và module đã được ghim như thế nào?
- Lock file có được lưu trong hệ thống quản lý phiên bản và dùng ở chế độ phù hợp không?
- Module Git đang tham chiếu branch, tag hay commit bất biến?
- Container image được tham chiếu bằng tag hay digest?
- Package repository có thể thay đổi phiên bản giữa hai lần dựng không?
- Runner có cùng hệ điều hành, kiến trúc, shell và runtime không?
- Data source có chọn giá trị mới nhất hoặc truy vấn dữ liệu động không?
- Timestamp, số ngẫu nhiên hoặc biến môi trường nào ảnh hưởng đến kết quả?
- Secret được cấp theo phiên bản hoặc chính sách nào?
- State và backend có backup, versioning và khóa đồng thời không?
- Có thể dựng lại môi trường từ commit đã lưu trong một runner sạch không?
- Tiêu chí nào xác nhận hai môi trường là tương đương?

Ghim phiên bản tạo nền tảng kiểm soát dependency; khả năng tái lập đòi hỏi kiểm soát và lưu giữ toàn bộ đầu vào có ảnh hưởng đến kết quả. Khi mã, công cụ, module, artifact, runner, dữ liệu và cấu hình được quản lý có chủ đích, nhóm có thể dựng lại môi trường đáng tin cậy hơn, điều tra khác biệt và phục hồi sau sự cố.

