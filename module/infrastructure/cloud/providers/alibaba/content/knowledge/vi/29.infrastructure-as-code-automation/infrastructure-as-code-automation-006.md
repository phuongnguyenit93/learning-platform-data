# Quản lý Terraform state, locking và quyền truy cập backend

> **Chương:** IaC và tự động hóa  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh ứng dụng:** Xây dựng và vận hành hạ tầng Alibaba Cloud bằng Infrastructure as Code (IaC), từ RAM, VPC, ECS, OSS, RDS đến container, triển khai tự động, giám sát, bảo mật và kiểm soát chi phí.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của **Terraform state** trong việc ánh xạ cấu hình IaC với tài nguyên thực trên Alibaba Cloud.
2. Phân biệt **local state**, **remote state**, **backend**, **state locking**, **workspace**, **state file version** và **drift**.
3. Thiết kế backend **Alibaba Cloud OSS** có mã hóa, bucket private, **Tablestore lock** và phân tách key cho nhiều môi trường.
4. Xác định quyền RAM tối thiểu cho người quản trị backend, runner CI/CD và người kiểm toán; tránh rò credential qua mã nguồn, plan artifact hoặc state.
5. Khởi tạo, di chuyển và kiểm tra state bằng các lệnh Terraform thích hợp mà không làm hai tiến trình ghi đè nhau.
6. Chẩn đoán lỗi lock, lỗi quyền, đường dẫn state sai, trạng thái bị mất và phối hợp khôi phục an toàn.
7. Đề xuất quy trình kiểm thử và bảo vệ backend cho ứng dụng Spring Boot chạy trên ECS/ACK với VPC, ALB, OSS và RDS.

**Tình huống xuyên suốt:** Nhóm phát triển triển khai cửa hàng trực tuyến trên Alibaba Cloud bằng Terraform. Kỹ sư A cập nhật security group, kỹ sư B triển khai RDS cùng lúc và CI/CD cũng chạy `terraform apply`. Nếu mỗi người dùng state khác nhau hoặc không có lock, Terraform có thể diễn giải sai tài nguyên đã tồn tại và gây thao tác không mong muốn.

## 2. Terraform state là gì và vì sao quan trọng?

Terraform mô tả hạ tầng mong muốn bằng các file `.tf`. Khi quản lý một tài nguyên, Terraform giữ **state** để ghi nhận liên kết giữa **resource address** trong cấu hình và **resource ID/attributes** phía nhà cung cấp.

Ví dụ mô tả:

| Cấu hình Terraform | Đối tượng trên Alibaba Cloud | Thông tin Terraform cần biết |
| --- | --- | --- |
| `alicloud_vpc.shop` | Một VPC cụ thể | VPC ID, CIDR và các thuộc tính được provider trả về |
| `alicloud_vswitch.app` | Một vSwitch trong VPC | vSwitch ID, VPC ID, zone và quan hệ phụ thuộc |
| `alicloud_security_group.web` | Nhóm bảo mật | Security Group ID, rule và kết quả quản lý |
| `alicloud_instance.app` | Máy ECS | Instance ID, cấu hình và thuộc tính đọc từ API |

Terraform cần state để xác định tài nguyên nào cần **tạo, cập nhật, thay thế hoặc xóa**, đồng thời phát hiện khác biệt sau khi lấy dữ liệu từ API. State thường chứa JSON, có thể gồm `lineage`, `serial`, địa chỉ resource, ID, attributes và outputs.

**State không phải bản sao nguồn chân lý duy nhất về thế giới thực:** hệ thống thực có thể bị thay đổi thủ công ngoài Terraform, gọi là **drift**. Terraform sử dụng cấu hình, state và kết quả đọc hệ thống từ xa để tạo plan; state hỏng hoặc bị thay sai có thể khiến kết quả plan nguy hiểm.

### 2.1. Vì sao không đưa `terraform.tfstate` lên Git?

- Có thể chứa **mật khẩu, token, connection string, thuộc tính database và network** dưới dạng đọc được sau khi giải mã.
- Người clone repository có thể truy cập thông tin nhạy cảm mà họ không cần.
- Hai người cùng commit state gây xung đột, state cũ có thể ghi đè state mới.
- Git không cung cấp cơ chế state lock thích hợp cho thao tác Terraform trực tiếp; lịch sử Git giữ lại secret dù đã xóa file trong commit mới.

**`sensitive = true`** cho variable hoặc output giúp ẩn một số giá trị trên CLI, **không bảo đảm xóa dữ liệu nhạy cảm khỏi state**. Phải bảo vệ toàn bộ tệp state như dữ liệu nhạy cảm.

### 2.2. Local state so với remote state

| Tiêu chí | Local state | Remote state trên OSS |
| --- | --- | --- |
| Nơi lưu | Máy người chạy, mặc định `terraform.tfstate` | Object trong bucket OSS |
| Phù hợp | Học thử nghiệm độc lập, ít người | Làm việc nhóm và CI/CD |
| Chia sẻ | Phải chuyển tệp thủ công | Mọi runner được cấp quyền dùng cùng backend |
| Lock | Khóa local nếu được hệ thống hỗ trợ, không bảo vệ nhiều máy chia sẻ file bản sao | Lock dùng Tablestore **nếu đã cấu hình** |
| Khả năng hồi phục | Phụ thuộc ổ máy và backup | Có thể bật OSS versioning và quản trị quyền/retention |
| Bảo mật | Phụ thuộc bảo vệ máy và tệp | IAM/RAM, bucket private, SSE, TLS, audit |

Remote state giúp giảm nguy cơ xung đột, nhưng **không tự bật khóa, không tự cấp quyền đúng và không tự đảm bảo sao lưu**. Các phần đó phải thiết kế rõ.

## 3. Phân biệt state, backend, locking và workspace

| Khái niệm | Vai trò | Sai lầm cần tránh |
| --- | --- | --- |
| **State** | Snapshot ánh xạ tài nguyên đang quản lý | Coi state như file cấu hình có thể sửa tay tùy ý |
| **Backend** | Nơi Terraform đọc/ghi state; một số backend hỗ trợ lock | Coi OSS bucket đủ để có lock dù chưa cấu hình Tablestore |
| **Lock** | Ngăn tiến trình khác cùng ghi state đang được thao tác | Bỏ lock khi pipeline báo chờ |
| **State key/path** | Địa chỉ object state trong OSS | Cho dev/staging/prod trỏ cùng một object |
| **Workspace** | Tách các state trong một cấu hình/backend | Coi workspace tự tạo ranh giới quyền IAM/tài khoản |
| **Root module** | Đơn vị Terraform thực thi và thường có state riêng | Để cả tổ chức phụ thuộc một state khổng lồ |
| **Provider** | Gọi API Alibaba Cloud để quản lý tài nguyên | Nhầm quyền provider với quyền backend |
| **Plan artifact** | Kết quả kế hoạch triển khai | Đưa file plan có dữ liệu nhạy cảm lên artifact công khai |

### 3.1. State và lock hoạt động cùng nhau thế nào?

~~~mermaid
sequenceDiagram
    participant DevA as Runner A
    participant DevB as Runner B
    participant OTS as Tablestore Lock Table
    participant OSS as OSS State Object
    participant Cloud as Alibaba Cloud APIs
    DevA->>OTS: Yêu cầu khóa state S
    OTS-->>DevA: LockID được cấp
    DevB->>OTS: Yêu cầu khóa state S
    OTS-->>DevB: Đã có lock / chờ hoặc lỗi
    DevA->>OSS: Đọc state S
    DevA->>Cloud: Đọc/áp dụng thay đổi
    Cloud-->>DevA: Kết quả tài nguyên
    DevA->>OSS: Ghi state S mới
    DevA->>OTS: Giải phóng lock S
    OTS-->>DevB: Có thể thử lấy lock lại
~~~

Khi backend có cơ chế lock, Terraform tự khóa cho những thao tác có thể ghi state. Các lệnh thường vẫn chạy **tại máy/runner** và gọi API đến Alibaba Cloud; OSS backend không tự biến Terraform thành dịch vụ thực thi từ xa.

**Không dùng lock để thay thế quy trình review:** một plan đã duyệt trước đó có thể trở nên lỗi thời khi tài nguyên bị thay đổi, kể cả khi từng lần thao tác có lock.

## 4. Kiến trúc backend OSS + Tablestore

Alibaba Cloud OSS backend dùng:

- **OSS bucket:** giữ object `.tfstate`, có thể bật versioning, server-side encryption và audit.
- **Tablestore instance/table:** giữ bản ghi lock của backend theo state, ngăn nhiều tiến trình ghi cùng lúc khi có `tablestore_table`.
- **RAM role/STS:** cấp quyền truy cập backend và quyền quản lý hạ tầng cho runner/người được phép.
- **Terraform CLI hoặc CI/CD runner:** gọi OSS/Tablestore để quản lý state và provider API để tạo VPC/ECS/RDS/OSS/ALB.
- **KMS/OSS SSE:** bảo vệ state khi lưu trữ; TLS bảo vệ kênh truy cập.

~~~mermaid
flowchart TB
    A["Lập trình viên đã xác thực"] --> CI["CI/CD: plan → duyệt → apply"]
    B["Runner qua RAM Role / STS"] --> CI
    CI --> TF["Terraform OSS backend"]
    TF --> OTS["Tablestore: LockID, lock state"]
    TF --> OSS["OSS private bucket: state object"]
    CI --> API["Alibaba Cloud APIs: VPC, ECS, RDS, ALB, OSS"]
    OSS --> V["OSS Versioning / Encryption / Logging"]
    CI --> Audit["Audit log + pipeline log đã che thông tin nhạy cảm"]
~~~

**Yêu cầu khởi tạo:** OSS bucket và Tablestore lock table phải **tồn tại trước** khi Terraform của ứng dụng `init` backend. Cần bootstrap bằng thao tác quản trị được phê duyệt hoặc một root module/tài khoản bootstrap độc lập. Không đặt toàn bộ tài nguyên để tạo chính backend trong state mà backend đó chưa tồn tại.

## 5. Chuẩn bị hạ tầng backend

### 5.1. Tạo OSS bucket riêng cho state

Chọn region được phép sử dụng, ví dụ Singapore `ap-southeast-1` nếu phù hợp với yêu cầu dữ liệu, chi phí và mạng của tổ chức. **Tên bucket phải duy nhất theo phạm vi đặt tên của OSS**; các tên ví dụ trong bài là placeholder, cần thay trước khi dùng.

Checklist khi tạo bucket:

1. Đặt tên dễ nhận diện, ví dụ `org-tfstate-example`.
2. Chọn **bucket ACL: private** và bật **Block Public Access**.
3. Bật **server-side encryption** (SSE-OSS/AES256 hoặc SSE-KMS theo chính sách). Nếu sử dụng KMS, đảm bảo vai trò vận hành có quyền cần thiết.
4. Bật **versioning** để có thể khôi phục phiên bản state trước khi bị ghi đè hoặc xóa nhầm.
5. Chỉ cấp quyền RAM/bucket policy cho những principal thực sự cần đọc/ghi state.
6. Cân nhắc **logging, cảnh báo truy cập bất thường và retention**; không để hệ thống dọn phiên bản cũ xóa sạch lịch sử khôi phục ngay.
7. Tách bucket hoặc prefix hợp lý theo **tài khoản, đội, môi trường**, nhưng nhớ rằng **prefix không tự là ranh giới bảo mật** nếu RAM policy cho phép đọc toàn bucket.

**Versioning không phải lock.** Bật versioning giúp có bản cũ để khôi phục, còn locking tránh hai người cập nhật đồng thời. Cần cả hai nếu yêu cầu vận hành cao.

### 5.2. Tạo Tablestore lock table

Theo tài liệu Terraform OSS backend, bảng khóa phải có **primary key tên chính xác `LockID` và kiểu `String`**.

Checklist:

1. Chuẩn bị Tablestore instance ở region/đường mạng mà Terraform runner truy cập được.
2. Tạo bảng khóa, ví dụ `terraform_locks`, với primary key `LockID` kiểu String.
3. Lấy **đúng Tablestore endpoint** từ console; endpoint Internet/VPC có thể khác nhau.
4. Xác minh các vai trò CI/CD có quyền đọc/ghi/xóa bản ghi khóa theo API cần thiết.
5. Tránh đặt chính sách TTL/lifecycle làm lock bị mất khi một Terraform job vẫn đang chạy; cần kiểm chứng trước nếu tổ chức dùng tính năng tự dọn.
6. Bảo vệ bảng khóa khỏi xóa/sửa trực tiếp bởi người dùng thông thường và khỏi cấu hình áp dụng rộng gây va chạm.

Nhiều state có thể dùng một bảng khóa nếu backend tạo bản ghi theo từng **state path/LockID**. Tuy vậy, phân chia lock table theo nhóm bảo mật hoặc tài khoản có thể thuận tiện hơn khi quản trị quyền và khôi phục.

### 5.3. Tách quyền quản trị backend khỏi quyền triển khai

| Vai trò | OSS state bucket | Tablestore lock table | Alibaba Cloud hạ tầng |
| --- | --- | --- | --- |
| **Bootstrap admin** | Tạo/cấu hình bucket, versioning, policy | Tạo instance/table | Tạo tài nguyên bootstrap |
| **CI plan runner** | Đọc state, các quyền backend yêu cầu cho lock/metadata | Quyền thao tác lock phù hợp | Đọc tài nguyên và quyền cần để lập plan |
| **CI apply runner** | Đọc/ghi state theo path được giao | Lấy/ghi/xóa lock của state | Tạo/sửa/xóa các tài nguyên đã phê duyệt |
| **Developer** | Thường không cần quyền ghi trực tiếp production state | Không trực tiếp can thiệp lock prod | Quyền dev/test theo vai trò |
| **Auditor** | Quyền xem metadata/nhật ký khi cần, tránh tải nguyên state | Xem dấu vết thay đổi khi cần | Xem tài nguyên/audit |
| **Break-glass responder** | Truy cập có điều kiện/duyệt riêng | Quyền xử lý lock bị kẹt | Quyền ứng cứu theo quy trình |

**Lưu ý:** `terraform plan` có thể cần lấy state lock và gọi API đọc/refresh; không mặc định cấp cho plan runner đúng một quyền `GetObject` rồi kỳ vọng mọi lệnh chạy. Xác định quyền backend cần dựa trên **loại thao tác và phiên bản Terraform**, sau đó kiểm thử bằng tài khoản giới hạn.

## 6. Cấu hình backend OSS và Tablestore trong Terraform

Một ví dụ `backend.tf` cho **state riêng của ứng dụng shop trên production**:

~~~hcl
terraform {
  required_version = ">= 1.6.0"

  backend "oss" {
    bucket              = "org-tfstate-example"
    prefix              = "apps/shop/prod"
    key                 = "terraform.tfstate"
    region              = "ap-southeast-1"

    # Tên instance và endpoint chỉ là ví dụ.
    tablestore_endpoint = "https://shop-state-lock.ap-southeast-1.ots.aliyuncs.com"
    tablestore_table    = "terraform_locks"

    acl     = "private"
    encrypt = true
  }
}
~~~

**Giải thích từng trường:**

| Trường | Ý nghĩa | Rủi ro khi cấu hình sai |
| --- | --- | --- |
| `bucket` | Bucket OSS đã được tạo trước | Đọc/ghi vào bucket không tồn tại hoặc bucket khác |
| `prefix` | Phần đường dẫn của state | Môi trường trỏ nhầm prefix |
| `key` | Tên file state | Dev/prod cùng khóa có thể quản lý nhầm tài nguyên |
| `region` | Region của bucket OSS | Lỗi endpoint hoặc truy cập tài nguyên sai vùng |
| `tablestore_endpoint` | Endpoint đến instance Tablestore | Runner không kết nối được hoặc sai instance |
| `tablestore_table` | Bảng chứa thông tin lock | Không có lock hoặc lỗi không thể tạo lock |
| `acl` | Object ACL áp dụng cho state | State bị mở quyền đọc ngoài ý muốn |
| `encrypt` | Backend yêu cầu SSE AES256 với OSS | State có thể không đạt chính sách mã hóa mong muốn |

Với workspace mặc định và ví dụ trên, state thường nằm tại object path tương ứng `apps/shop/prod/terraform.tfstate`. Các workspace khác có quy ước đường dẫn riêng của backend; phải **kiểm tra trên OSS console hoặc qua công cụ được phép**, không tự đoán mọi đường dẫn có định dạng giống nhau.

**Điểm quan trọng:** `encrypt = true` trong Terraform OSS backend sử dụng cơ chế mã hóa server-side **AES256** của OSS. Nếu chính sách yêu cầu **SSE-KMS với customer-managed key**, cần thiết kế thêm cấu hình mã hóa bucket/KMS và xác minh object thực tế, quyền giải mã, hỗ trợ phiên bản; không coi tham số `encrypt = true` tự động chọn một KMS key cụ thể.

### 6.1. Backend được cấu hình trước provider

Backend nằm trong khối `terraform` và được khởi tạo bởi `terraform init`. Khối backend **không được tham chiếu** `var.*`, `local.*`, data source hoặc output của resource cùng configuration. Ví dụ **không hợp lệ**:

~~~hcl
# Sai: backend không hỗ trợ dùng input variable như thế này.
terraform {
  backend "oss" {
    bucket = var.state_bucket
  }
}
~~~

Nếu cần cấu hình theo môi trường, dùng **partial backend configuration** với file `.tfbackend` chứa các tham số không bí mật, hoặc sinh file tĩnh bằng pipeline trước khi chạy `init`. Không đưa AccessKey vào cấu hình backend.

~~~hcl
# Trong root module, chỉ khai báo loại backend:
terraform {
  backend "oss" {}
}
~~~

~~~hcl
# File prod.oss.tfbackend (không chứa secret):
bucket              = "org-tfstate-example"
prefix              = "apps/shop/prod"
key                 = "terraform.tfstate"
region              = "ap-southeast-1"
tablestore_endpoint = "https://shop-state-lock.ap-southeast-1.ots.aliyuncs.com"
tablestore_table    = "terraform_locks"
acl                 = "private"
encrypt             = true
~~~

~~~bash
terraform init -backend-config=prod.oss.tfbackend
~~~

**Cẩn thận với cấu hình backend:** Terraform lưu cấu hình đã hợp nhất trong thư mục `.terraform/` và có thể nhúng backend config vào plan file. Kể cả dùng `-backend-config`, bí mật nhập trực tiếp vẫn có thể được ghi lại. Không commit `.terraform/`, `*.tfplan` hoặc bất kỳ file chứa credential.

### 6.2. Phân biệt xác thực backend và provider

Backend cần đọc/ghi **OSS + Tablestore**. Provider `alicloud` cần gọi API **ECS, VPC, RDS, RAM, ALB, OSS...** theo tài nguyên muốn quản lý. Hai nhóm quyền phục vụ mục đích khác nhau, dù có thể do cùng một RAM role thực hiện trong lab.

- Trên máy cá nhân: dùng profile hoặc STS credential tạm thời có phạm vi dev/test.
- Trong CI: ưu tiên **RAM role / STS temporary credentials** được cấp cho runner theo cơ chế hỗ trợ; hạn chế AccessKey lâu dài.
- Khi chuyển role: backend `oss` hỗ trợ tham số `assume_role_role_arn` và các biến môi trường liên quan; kiểm tra phiên bản Terraform và thời hạn phiên.
- **Provider authentication** được cấu hình độc lập theo Alibaba Cloud provider; không giả định khai báo `assume_role_role_arn` ở backend tự động làm provider nhận cùng credential.

Các biến môi trường được tài liệu backend hỗ trợ gồm `ALIBABA_CLOUD_ACCESS_KEY_ID`, `ALIBABA_CLOUD_ACCESS_KEY_SECRET` và `ALIBABA_CLOUD_SECURITY_TOKEN`, tùy cơ chế xác thực. Không in biến môi trường chứa secret trong log, output shell hoặc artifact.

## 7. Phân quyền RAM cho backend theo nguyên tắc tối thiểu

Mục tiêu bảo vệ state gồm **ngăn đọc trái phép**, **ngăn ghi/xóa trái phép** và **ngăn phá cơ chế lock**.

### 7.1. Quyền OSS cần rà soát

Đối với state path đã xác định, một vai trò vận hành thường cần những nhóm quyền sau tùy lệnh:

| Nhu cầu | API/quyền thường xem xét | Phạm vi |
| --- | --- | --- |
| Kiểm tra bucket/prefix và đối tượng | `oss:ListObjects` hoặc nhóm liệt kê cần thiết | Bucket/đường dẫn phù hợp |
| Đọc state | `oss:GetObject` | Object/prefix state được cấp |
| Ghi phiên bản state mới | `oss:PutObject` | Object/prefix state được cấp |
| Quản lý/xóa object khi quy trình cần | `oss:DeleteObject`, quyền versioning nếu thực sự cần | Cấp đặc biệt, tránh cho runner mặc định |
| Kiểm tra metadata/cấu hình bucket | API đọc metadata khi backend yêu cầu | Bucket cụ thể, tránh tất cả bucket |

**Đây là danh sách định hướng để thiết kế policy**, không phải JSON RAM policy có thể dán thẳng. Quyền chính xác, mức resource và condition phải theo API Terraform thật sự sử dụng và tài liệu OSS/RAM. Một số lệnh backend không cần xóa state; tránh cho `DeleteObject` theo thói quen. Đồng thời không bỏ qua các quyền đọc bucket/list mà phiên bản backend có thể yêu cầu.

**Ví dụ cấu trúc ARN OSS** cần thay bằng thông tin thực tế và kiểm chứng cú pháp:

~~~text
Bucket: acs:oss:*:*:org-tfstate-example
Object: acs:oss:*:*:org-tfstate-example/apps/shop/prod/*
~~~

Dùng **bucket riêng cho production** hoặc policy giới hạn theo prefix nếu có nhiều nhóm; không cấp `oss:*` trên toàn tài khoản cho một CI job ứng dụng.

### 7.2. Quyền Tablestore cho lock

Tablestore dùng tiền tố quyền `ots:`. Các hành động điển hình khi thao tác lock là:

- `ots:GetRow`: đọc bản ghi lock nếu cần.
- `ots:PutRow`: ghi lock có điều kiện.
- `ots:DeleteRow`: giải phóng lock.
- Những quyền mô tả instance/table khác nếu backend hoặc cơ chế xác thực thực sự yêu cầu.

Có thể giới hạn quyền ở **instance/table** cụ thể khi API hỗ trợ. Tuy nhiên, đừng chỉ cấp `ots:GetRow`: runner có thể đọc nhưng không tạo hoặc giải phóng lock. **Không được cấp quyền xóa cả table hoặc instance cho người chỉ chạy Terraform apply.**

Ví dụ đối tượng chính sách ở mức khái niệm:

~~~text
Service: Tablestore
Resource: đúng lock table của tổ chức
Actions: GetRow, PutRow, DeleteRow (+ API đọc metadata cần thiết)
Identity: shop-production-ci-apply-role
Conditions: phù hợp mạng và thời gian nếu được hỗ trợ
~~~

Không dùng `ots:*` trên mọi instance chỉ để sửa lỗi `AccessDenied`. Khi xảy ra lỗi, đọc mã lỗi/Action trong audit trước rồi chỉnh tối thiểu.

### 7.3. Bucket policy, Block Public Access và audit

- **Bucket ACL private** và **Block Public Access** phải luôn được kiểm tra sau tạo, không chỉ dựa vào giả định mặc định.
- **RAM policy + bucket policy** cần tương thích, vì explicit deny có thể chặn quyền dù vai trò có allow.
- Chỉ cấp quyền đọc state production cho các vai trò thật sự cần; **đọc state có thể đồng nghĩa xem toàn bộ bí mật bên trong**.
- Bật logging/audit thích hợp với OSS, Tablestore và các thao tác thay đổi policy; kiểm soát quyền truy cập chính nhật ký.
- Mọi đặc quyền khẩn cấp cần có người phê duyệt, ghi lại thời gian cấp/thu hồi và kiểm tra lại sau sự cố.

## 8. Tách state cho môi trường và vòng đời dự án

Một nguyên tắc thực dụng: **mỗi tập tài nguyên có người chịu trách nhiệm, tần suất thay đổi và quyền riêng nên cân nhắc state riêng**.

| Root module | State key gợi ý | Quyền triển khai |
| --- | --- | --- |
| `foundation/network` | `foundation/network/prod/terraform.tfstate` | Platform team |
| `applications/shop` | `apps/shop/prod/terraform.tfstate` | Shop CI apply role |
| `applications/shop` ở staging | `apps/shop/staging/terraform.tfstate` | Shop staging CI role |
| `data/rds` | `data/orders/prod/terraform.tfstate` | Database/platform team |
| `observability` | `shared/monitoring/prod/terraform.tfstate` | SRE role |

Tên là ví dụ. Có thể dùng bucket khác nhau thay vì prefix nếu cần **cách ly quyền mạnh hơn**, khác account hoặc khác chính sách backup/retention.

### 8.1. State riêng không đồng nghĩa không có phụ thuộc

Ứng dụng cần VPC ID hoặc vSwitch ID của module networking. Các cách trao đổi có kiểm soát:

1. Xuất output **không nhạy cảm** đã phê duyệt từ root module foundation.
2. Dùng data source đọc tài nguyên theo định danh/tag khi phù hợp.
3. Dùng kho tham số hoặc hợp đồng cấu hình riêng có quyền rõ ràng.

Có `terraform_remote_state` để đọc root outputs của state khác, nhưng truy cập theo cách này thường yêu cầu quyền **đọc toàn bộ state snapshot gốc**, kể cả trường nhạy cảm không nằm trong output. Do đó, việc chỉ expose một output `vpc_id` **không giới hạn dữ liệu mà credential backend có thể tải về**. Ưu tiên cơ chế publish giá trị không nhạy cảm nếu hai team không nên có quyền đọc state của nhau.

### 8.2. Workspaces và cách ly production

Terraform CLI workspace giúp giữ nhiều state theo cùng cấu hình. Tuy nhiên:

- Workspace không tự tạo **RAM role, bucket policy hoặc tài khoản Alibaba Cloud** riêng.
- Chọn nhầm workspace trước `apply` có thể chỉnh nhầm môi trường.
- Nếu staging và production khác quyền, tài khoản, quy trình duyệt hoặc cấu hình sống còn, nên cân nhắc **root module/backend riêng** thay vì chỉ trông chờ workspace.

Sử dụng naming convention có kiểm tra trong CI: xác định workspace, key, account ID và region trước khi plan/apply. Mỗi job phải xác nhận backend thực tế bằng log metadata đã loại thông tin bí mật.

## 9. Quy trình khởi tạo backend an toàn

### 9.1. Chuẩn bị bootstrap

**Thứ tự thao tác có tính đến phụ thuộc:**

1. Platform team tạo bucket OSS private có encryption/versioning.
2. Tạo Tablestore instance/table `LockID: String`.
3. Cấp role/policy cho runner và xác minh kết nối tới OSS/Tablestore endpoint.
4. Xác định state key duy nhất cho root module và môi trường.
5. Thêm backend block vào root module, không chứa credentials.
6. Thiết lập credential tạm thời từ kênh bảo mật.
7. Chạy `terraform init` trong workspace được phép.
8. Chạy `terraform validate`, `terraform plan` và kiểm tra số liệu state theo quy trình.

Ví dụ lệnh cho môi trường **dev/test** được ủy quyền:

~~~bash
terraform init -backend-config=dev.oss.tfbackend
terraform validate
terraform workspace show
terraform state list
terraform plan -lock-timeout=5m
~~~

`terraform state list` trả về danh sách resource address, giúp kiểm tra đã truy cập đúng state nhưng **không chứng minh đúng account/region** nếu module trống hoặc state từng bị di chuyển. Dùng thêm thông tin provider và danh tính runner theo quy trình bảo mật.

**Không chạy `terraform apply` chỉ để “xem backend có hoạt động không” trên production.** Xác minh bằng môi trường thử hoặc thay đổi có kiểm soát.

### 9.2. Cấu trúc repository đề xuất

~~~text
infra/
  bootstrap-backend/         # root module/quy trình riêng của platform
  shop/
    backend.tf               # chỉ định backend "oss" {}
    main.tf
    variables.tf
    outputs.tf
    env/
      dev.oss.tfbackend      # không chứa secret
      staging.oss.tfbackend
      prod.oss.tfbackend
  .gitignore
~~~

Một mẫu `.gitignore`:

~~~gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
*.tfplan.*
crash.log
crash.*.log
override.tf
override.tf.json
*_override.tf
*_override.tf.json
*.tfvars
*.tfvars.json
~~~

**Lưu ý:** Nếu tổ chức dùng file `*.tfvars` chứa cấu hình **không bí mật** và muốn version-control có chủ đích, có thể điều chỉnh `.gitignore`. Đừng dùng ignore thay thế secret scanning, quản lý quyền repository và policy review.

## 10. Di chuyển từ local state sang OSS backend

Di chuyển state là thay đổi trọng yếu vì cùng một tài nguyên thực có thể bị quản lý trùng nếu mất trạng thái đã có.

### 10.1. Điều kiện trước khi di chuyển

- Xác nhận **root module, workspace, account, region** và state hiện tại đang đúng.
- Tạm dừng **apply/destroy** ở mọi runner có thể sử dụng state cũ hoặc state mới.
- Chụp/backup state có kiểm soát; giới hạn quyền đọc file backup.
- Tạo OSS backend + Tablestore lock trước; cấp role cần thiết.
- Đảm bảo không còn job CI cũ tạo thay đổi song song.
- Kiểm tra tính sẵn có của endpoint, versioning, encryption và policy.

### 10.2. Di chuyển có kiểm soát

~~~bash
# Thực hiện trong đúng root module và workspace được phê duyệt.
terraform init -migrate-state -backend-config=prod.oss.tfbackend

# Sau khi hoàn tất migration, kiểm tra:
terraform workspace show
terraform state list
terraform plan -lock-timeout=5m
~~~

Khi phát hiện backend thay đổi, `terraform init -migrate-state` được dùng để **cố gắng chuyển state đang có**. Terraform có thể yêu cầu xác nhận và xử lý nhiều workspace. Không chấp nhận prompt nếu chưa kiểm tra nguồn/đích; không chạy tự động với tham số ép xác nhận trên production khi chưa có quy trình.

**`terraform init -reconfigure` khác `-migrate-state`:** `-reconfigure` bỏ qua backend cũ và khởi tạo lại cấu hình backend hiện tại, **không thực hiện migration state**. Chạy nhầm có thể dẫn tới backend mới trống và plan tạo lại tài nguyên. Nếu gặp trường hợp này, dừng áp dụng, xác nhận state nguồn, và thực hiện đúng quy trình phục hồi.

### 10.3. Backup state mà không đưa secret vào log

Lệnh `terraform state pull` có thể lấy state và **ghi JSON ra stdout**. Nếu cần backup, chuyển đến nơi lưu tạm có ACL chặt, mã hóa và retention đã duyệt; **không hiển thị nội dung vào CI logs**.

Ví dụ ở máy quản trị an toàn:

~~~bash
# Đường dẫn là ví dụ: chỉ dùng thư mục được bảo vệ, không commit Git.
terraform state pull > /secure-backups/shop-prod-before-migration.tfstate
~~~

Sau khi kiểm chứng migration, có thể tiếp tục giữ bản sao theo chính sách retention và xóa an toàn các file tạm không còn dùng. **Bản backup có thể chứa secret** và phải được phân loại tương đương production state.

### 10.4. Xác nhận thành công

- `terraform state list` thấy các resource address dự kiến.
- `terraform plan` không đề xuất tạo lại toàn bộ tài nguyên vốn đang có.
- Object state xuất hiện ở **đúng bucket/key**, ACL private và server-side encryption.
- Kiểm tra thao tác lock từ hai runner trong **dev/test** cho thấy không đồng thời ghi.
- CI job cũ được thay cấu hình; không còn người ghi vào local state đã cũ.
- Đối chiếu `lineage`/`serial` và phiên bản object nếu cần, không tải state thô vào kênh không kiểm soát.

## 11. Quy tắc dùng state locking trong nhóm

### 11.1. Khóa tự động

Terraform áp dụng state lock cho những thao tác có thể ghi state nếu backend hỗ trợ. Với OSS, **có cấu hình Tablestore lock table mới có locking qua Tablestore**.

Một pipeline an toàn có thể chạy:

~~~text
Commit / Pull request
    ↓
Lint / validate / security scan
    ↓
terraform init
    ↓
terraform plan (chờ lock trong giới hạn)
    ↓
Review plan + phê duyệt prod
    ↓
terraform apply (tự lấy lock để cập nhật state)
    ↓
Ghi nhận kết quả, giám sát drift
~~~

Không để hai job **apply** cùng state cùng chạy dù có lock: lock giúp tránh ghi song song nhưng pipeline thứ hai sau khi lấy khóa vẫn có thể áp một plan đã cũ. Dùng thêm **CI concurrency group/queue theo state key** để đảm bảo thứ tự và xem lại kế hoạch khi có commit mới.

### 11.2. Khi gặp lỗi `Error acquiring the state lock`

Tình huống bình thường:

~~~text
Runner A: đang terraform apply, giữ lock cho apps/shop/prod
Runner B: chạy terraform plan, không lấy được lock
Kết quả: Runner B chờ theo -lock-timeout hoặc thất bại
~~~

Cách xử lý:

1. Xác định **state key, workspace, account** thực tế của hai runner.
2. Xem job CI đang chạy, Terraform process và thời điểm tạo lock.
3. Nếu job A hoạt động bình thường, **chờ** hoặc dùng `-lock-timeout` phù hợp.
4. Nếu job A đã dừng bất thường, điều tra nó có còn chạy hay API provider còn đang tạo tài nguyên không.
5. Chỉ sau khi chắc chắn **không có tiến trình hợp lệ giữ lock**, mới tính đến `terraform force-unlock` theo quy trình khẩn cấp.
6. Sau unlock, kiểm tra lại `plan` và trạng thái tài nguyên thực trước khi `apply`.

Ví dụ cách chờ:

~~~bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
~~~

**Không dùng `-lock=false` để vượt lỗi** ở môi trường có nhiều người hoặc CI runner. Thao tác này loại bỏ cơ chế tránh ghi chồng state, có thể làm mất cập nhật hoặc phá consistency.

### 11.3. Force unlock khi nào?

Khi một tiến trình Terraform chết sau khi tạo lock, backend có thể còn giữ lock. Terraform có lệnh:

~~~bash
# Chỉ thao tác khi đã điều tra và xác nhận lock không còn owner hoạt động.
terraform force-unlock LOCK_ID
~~~

`LOCK_ID` là giá trị chính xác từ thông báo lock; không tự đoán. Lệnh này **gỡ khóa trên state** và không trực tiếp thay đổi tài nguyên cloud. Tuy nhiên, nó **không hủy tiến trình đang chạy ở nơi khác**. Nếu job cũ còn hoạt động, sau unlock có thể có hai writer.

**Không xóa thẳng row Tablestore** hoặc sửa OSS object bằng tay khi chưa có kế hoạch ứng cứu được phê duyệt. Không dùng `-force` trên `force-unlock` để bỏ xác nhận chỉ vì tiện; nếu cần tự động hóa khẩn cấp phải có kiểm soát chặt và bằng chứng không còn writer.

## 12. Phân biệt lỗi backend và lỗi provider

Khi `terraform init`/`plan` không hoạt động, xác định lỗi tại **lớp nào** trước khi thay policy hoặc resource.

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra phù hợp |
| --- | --- | --- |
| `NoSuchBucket` hoặc 404 OSS | Sai bucket/key, bucket không tồn tại, region sai | Tên, region, OSS endpoint, đường dẫn state |
| OSS `AccessDenied` | RAM/bucket policy, Block Public Access, KMS, STS hết hạn | Principal thực, Action, Resource và log OSS |
| Tablestore `OTSNoPermissionAccess` | Role thiếu quyền lock table | `ots:GetRow/PutRow/DeleteRow` và policy instance/table |
| Không kết nối OTS endpoint | Sai URL, mạng VPC/Internet, DNS/TLS | Endpoint chính thức, route, network ACL |
| `Error acquiring the state lock` | Job khác giữ lock hoặc lock chưa được giải phóng | CI jobs, lock info, thời điểm phát sinh |
| Plan tạo lại toàn bộ VPC/ECS | Backend trống/sai path hoặc state chưa migration | Dừng apply, so sánh backend key và state nguồn |
| Provider báo `Forbidden.RAM` | Role không được phép gọi ECS/RDS/... | Phân quyền **provider** và account mục tiêu |
| `InvalidAccessKeyId` / token hết hạn | Credentials backend/provider sai hoặc STS hết hạn | Credential source, thời hạn session, role assume |
| Backend config thay đổi liên tục | Runner dùng file `.tfbackend` khác hoặc cache `.terraform` cũ | Kiểm tra config xác nhận, `init` lại theo đúng chế độ |
| State có resource nhưng cloud đã bị sửa | Drift, xóa tay hoặc import sai | `plan`, API cloud, lịch sử thay đổi/ActionTrail |

### 12.1. Chẩn đoán theo thứ tự

1. Đọc **thông báo lỗi đầu tiên** và phân loại OSS, OTS, STS hay provider.
2. Xác nhận runner đang dùng **đúng backend config và identity**; không in credential.
3. Kiểm tra quyền tối thiểu theo hành động bị từ chối. Xem policy explicit deny.
4. Kiểm tra bucket/key, endpoint, region và cấu trúc `LockID`.
5. Kiểm tra process/CI job, timeouts và kết nối nếu lock không giải phóng.
6. Thử lại **lệnh không phá huỷ** trên dev/test hoặc kế hoạch đã phê duyệt.
7. Chỉ sau khi có evidence, thay đổi RAM, backend hoặc lock; ghi lại diễn tiến.

### 12.2. Vì sao “cấp FullAccess cho xong” nguy hiểm?

Cấp `AliyunOSSFullAccess` hoặc `AliyunOTSFullAccess` trên production cho mọi runner có thể làm lộ cả state các đội khác, cho phép xóa bucket/lock table hoặc thay policy. Khi cần gỡ lỗi, dùng log/trace hành động bị từ chối để viết policy hẹp và kiểm thử lại; quyền khẩn cấp cần có thời hạn và audit.

## 13. Khôi phục state khi bị mất hoặc hỏng

### 13.1. Mô hình phòng thủ nhiều lớp

1. **Bảo vệ trước:** bucket private, Block Public Access, policy hẹp, MFA/STS, encrypted transport/storage.
2. **Ngăn ghi chồng:** Tablestore lock và hàng đợi CI theo state key.
3. **Khôi phục phiên bản:** OSS versioning, backup trước migration và kiểm soát xóa version.
4. **Phát hiện:** audit thao tác Put/DeleteObject, lock lỗi bất thường, pipeline fail, plan thay đổi lớn.
5. **Khôi phục có kiểm chứng:** chạy plan đọc trước apply, đối chiếu tài nguyên và state lineage/serial.

OSS versioning ghi lịch sử object khi bị overwrite hoặc delete marker khi xóa với điều kiện versioning tương ứng. Nó không thay thế bản backup độc lập nếu toàn bộ bucket/key hoặc tài khoản có nguy cơ bị xóa/chiếm quyền. Các phiên bản cũng tiêu thụ chi phí và cần retention phù hợp.

### 13.2. Khi state bị ghi đè sai

Một playbook đề xuất:

1. **Dừng mọi apply/destroy** liên quan, mở incident và xác định state key bị ảnh hưởng.
2. Bảo vệ bằng chứng: thời điểm lỗi, logs, object versions, các thay đổi cloud thực và danh tính writer.
3. Đối chiếu phiên bản OSS trước sự cố và **lineage/serial**; xác định đây đúng state tương ứng root module.
4. Kiểm tra sự khác biệt giữa phiên bản state dự kiến và tài nguyên thực; mọi thao tác có thể đã chạy được một phần.
5. Khôi phục bản state được phê duyệt theo quy trình chính thức, tránh tự copy/overwrite khi chưa biết tác động.
6. Chạy `terraform plan` đọc để xác nhận không đòi tạo/xóa ngoài ý muốn; chỉ mở lại CI sau khi xác minh.

**`terraform state push` là công cụ nguy hiểm**: có thể ghi đè remote state. Terraform có các kiểm tra `lineage` và `serial` để giảm rủi ro, nhưng không nên dựa vào `-force` để vượt bảo vệ khi chưa có khôi phục đã kiểm duyệt. Trong đa số trường hợp, nên ưu tiên khôi phục theo quy trình có backup, audit và kiểm tra plan.

### 13.3. Khi resource tồn tại nhưng không còn trong state

- Nếu resource thật tồn tại nhưng **chưa được Terraform quản lý**, cân nhắc `terraform import` theo resource address đúng.
- Nếu đổi cấu trúc module/resource address, cân nhắc **`moved` block**, `terraform state mv` hoặc quá trình migration được kiểm soát.
- Nếu muốn Terraform **ngừng quản lý** resource nhưng giữ resource trên cloud, có cơ chế remove/state rm tương ứng; hành động này thay liên kết quản lý, **không xóa tài nguyên cloud ngay**.
- Nếu plan muốn xóa tài nguyên quan trọng sau đổi module, **dừng apply**, kiểm tra state/history và nguyên nhân.

Không dùng import/state rm/mv hàng loạt trên production để “làm plan xanh” mà chưa chứng minh tài nguyên thực khớp địa chỉ.

## 14. Tình huống lỗi thực tế

### 14.1. Hai lập trình viên áp dụng đồng thời

**Bối cảnh:** Engineer A chạy apply thay route table VPC, CI job B chạy apply thay security group. Cả hai dùng cùng root module của cửa hàng.

**Nếu không có Tablestore lock:** A và B có thể đọc cùng một phiên bản state, sau đó ghi hai kết quả khác nhau; trạng thái cuối có thể thiếu thay đổi hoặc hiển thị không nhất quán. Mức độ lỗi cụ thể tùy lệnh và thời điểm.

**Nếu có lock:** B bị chặn/chờ trong khi A giữ lock. Sau khi A giải phóng, B lấy state mới và cần **re-plan** nếu kế hoạch cũ không còn phù hợp.

**Bài học:** dùng lock + kiểm soát hàng đợi CI + review plan, không chỉ một trong ba.

### 14.2. Staging và production bị trỏ cùng backend key

**Triệu chứng:** chạy `terraform plan` ở staging nhưng đề xuất thay đổi/tạo lại RDS production và ECS. Kỹ sư mới phát hiện file `prod.oss.tfbackend` được dùng bởi staging.

**Cách xử lý:** dừng apply; xác minh workspace, region, account, key và state resource IDs; khôi phục pipeline config đúng; chỉ chạy lại plan sau khi chắc chắn không có state bị ghi sai. **Không dùng `terraform state rm` để xóa các resource “lạ”** vì đó có thể là resource production.

**Biện pháp phòng ngừa:** state keys tách biệt, RAM role tách theo tài khoản, bảo vệ môi trường CI, xác nhận account ID trước deploy.

### 14.3. CI job bị hủy nhưng lock còn tồn tại

**Triệu chứng:** apply mới trả `Error acquiring the state lock`, không có job nào được hiển thị đang chạy.

**Cách xử lý:** kiểm tra runners khác, timeouts, lock info và trạng thái Alibaba Cloud API; nếu không còn writer, người được phê duyệt thực hiện `terraform force-unlock LOCK_ID`. Sau đó chạy plan mới để đối chiếu state và hạ tầng thực, vì job bị hủy có thể đã thay một phần tài nguyên.

**Sai lầm:** ngay lập tức chạy `terraform apply -lock=false` khi gặp lỗi.

### 14.4. Backend state bị tải về qua `terraform_remote_state`

**Triệu chứng:** Team ứng dụng chỉ cần VPC ID, nhưng đã được cấp `GetObject` vào state network chứa thông tin nhạy cảm khác. Họ không nhìn thấy các trường ấy trong output, nhưng về mặt quyền vẫn có thể tải object.

**Cách cải thiện:** publish VPC ID, vSwitch ID qua output/parameter store/data source được ủy quyền, không cấp quyền truy cập toàn state cho team không cần thiết.

## 15. Quy trình CI/CD triển khai production

Một pipeline tham khảo:

| Giai đoạn | Người thực thi | Kiểm tra bắt buộc |
| --- | --- | --- |
| PR / review | Developer + reviewer | HCL, change intent, dữ liệu nhạy cảm, tagging |
| `terraform fmt`/`validate` | CI validate role | Cấu trúc và cú pháp |
| `terraform init` | CI plan role | Đúng backend account/region/key, quyền và lock |
| `terraform plan` | CI plan role | Thay đổi dự kiến, cảnh báo create/delete/replace |
| Phê duyệt | Owner/Platform/Security khi cần | Duyệt kế hoạch, rollback và tác động |
| `terraform apply` | CI apply role | Job riêng theo state key, lock, re-plan khi kế hoạch hết hiệu lực |
| Sau áp dụng | CI + SRE | Kết quả, health check, metric, audit, drift |
| Lưu hồ sơ | Hệ thống quản trị | SHA commit, approver, state key metadata, không lưu secret |

### 15.1. Các điều kiện kỹ thuật cần thiết

- **Concurrency:** cho phép tối đa một job apply cho mỗi state key; khác state có thể áp dụng song song nếu phụ thuộc được quản lý đúng.
- **Identity:** CI role ngắn hạn, phân quyền theo account/môi trường, không dùng tài khoản root của Alibaba Cloud.
- **Review:** plan là căn cứ chính; đừng áp saved plan đã quá cũ. Có thể cần chạy lại plan sau khi CI job khác hoàn thành.
- **Approval:** `destroy`, thay RDS/SLB/VPC hoặc tài nguyên quan trọng cần quy trình duyệt phù hợp.
- **Artifacts:** state, plan, `.terraform` và logs có thể chứa dữ liệu nhạy cảm; không xuất bản công khai.
- **Telemetry:** giám sát mã lỗi Terraform, thời gian chờ lock, số lần apply thất bại và sự kiện thay IAM/OSS policy.

### 15.2. Chi phí backend

Backend OSS + Tablestore có thể phát sinh chi phí:

- Dung lượng state, **nhiều phiên bản OSS** khi bật versioning.
- Số request GET/PUT, phí truy xuất, log và đường truyền nếu runner đi qua vùng/mạng khác.
- Tablestore instance/table và hoạt động đọc/ghi lock.
- KMS key, SSE-KMS operations, logging/audit nếu có phí tương ứng.
- CI runner, thời gian chờ lock và vận hành incident.

State thường không lớn như dữ liệu ứng dụng, nhưng **độ quan trọng cao**. Không tối ưu bằng cách tắt lock hoặc mở quyền đọc công khai để giảm chi phí/quy trình.

## 16. Alibaba Cloud IaC Service quản lý state khác custom backend thế nào?

Ngoài Terraform CLI tự vận hành, Alibaba Cloud có **IaC Service** cho tasks, jobs và resource stacks. Theo tài liệu “Storage and security of Terraform state files” cập nhật **20/08/2026**:

- **Không có `backend` trong template:** IaC Service có thể quản lý state trong hạ tầng của dịch vụ; quyền truy cập thông qua RAM và giao diện/API IaC Service, không tải trực tiếp bucket nội bộ.
- **Có `backend` tùy chỉnh:** Terraform dùng nơi lưu do bạn cấu hình, ví dụ OSS bucket của tổ chức; bạn chịu trách nhiệm **quyền, mã hóa, locking và khôi phục**.
- Cơ chế state của IaC Service có thể phù hợp với tổ chức không muốn tự bootstrap/duy trì backend, nhưng phải đánh giá tính năng, giới hạn, kiểm soát dữ liệu, chi phí và quy trình thay đổi so với yêu cầu nhóm.

**Không mặc định hai mô hình có cùng đường truy cập state, quyền hoặc cách force-unlock.** Khi chuyển từ service-managed state sang custom backend, cần có kế hoạch migration theo đúng công cụ và quyền của IaC Service đang sử dụng.

## 17. Bài thực hành: backend OSS có locking cho môi trường lab

**Mục tiêu:** Xây dựng một backend chia sẻ cho Terraform quản lý vài tài nguyên học tập nhỏ, xác minh rằng lock hoạt động và thực hành xử lý lỗi mà không đụng vào production.

**Điều kiện:** Tài khoản lab có quyền tạo OSS bucket/Tablestore và tài nguyên thử, quyền RAM phù hợp; Terraform CLI đã cài và có cơ chế cấp credential tạm thời. Xác nhận chi phí dịch vụ trước khi tạo.

### Phần A — Thiết kế và bootstrap

1. Vẽ sơ đồ **Runner → Tablestore lock → OSS state → Alibaba Cloud provider**.
2. Tạo bucket `org-tfstate-lab-example` trong region cho phép; private, Block Public Access, encryption và versioning.
3. Tạo Tablestore instance và table `terraform_locks` với khóa chính `LockID` (String).
4. Cấp role CI lab quyền tối thiểu trên đúng OSS bucket/object path và Tablestore table.
5. Tạo root module `shop-lab` cùng `backend.tf` (hoặc partial backend file), dùng một `key` duy nhất.
6. Thực hiện `terraform init` và `terraform validate`, xác minh **backend init thành công** mà không in secret.

### Phần B — Kiểm tra state có chủ đích

1. Dùng một cấu hình lab đơn giản và xác nhận `terraform plan` trước khi `apply`.
2. Nếu đã được cấp quyền tạo tài nguyên, `apply` một tài nguyên thử chi phí thấp trong thời gian ngắn; sau đó xem `terraform state list`.
3. Trên OSS console, xác nhận object state ở **đúng prefix/key**, bucket private và encryption/versioning theo chính sách.
4. Kiểm tra TableStore có cấu hình LockID, và xem lịch sử/metric nếu sản phẩm hỗ trợ.
5. Sửa một thuộc tính vô hại trong lab, chạy plan và ghi thay đổi dự kiến. Không sửa state JSON trực tiếp.
6. Ghi phiên bản OSS object sau thay đổi, giải thích vì sao có thêm version.

### Phần C — Mô phỏng tranh chấp mà không gây thay đổi ngoài ý muốn

Có thể trình bày trên giấy hoặc phối hợp **hai runner lab** đã được cấp quyền. Mục tiêu là xác nhận một runner không thể cùng ghi vào một state khi runner kia đang giữ lock. Nếu tổ chức không có môi trường an toàn để tạo tranh chấp, chỉ diễn tập trên giấy với thông báo lỗi giả lập.

- Runner A đang thao tác state; Runner B thử lệnh có yêu cầu lock.
- Ghi các thông tin **state key, lock ID, owner, operation, thời gian**, không ghi secret.
- Runner B nhận thông báo chờ/thất bại và dùng `-lock-timeout` thay vì `-lock=false`.
- Chỉ thảo luận thủ tục force-unlock; **không force-unlock một job đang hoạt động**.
- Sau khi thao tác A kết thúc, B có thể lấy lock và cần đọc state mới.

### Phần D — Báo cáo bài thực hành

| Hạng mục | Bằng chứng |
| --- | --- |
| Backend | Bucket, region, prefix, key đã che thông tin nhạy cảm |
| Locking | Tablestore instance/table và khóa `LockID` kiểu String |
| Security | Bucket private, Block Public Access, encryption, RAM role |
| State | `terraform state list` khớp tài nguyên lab |
| Collaboration | Minh họa hai runner không ghi đồng thời |
| Recovery | Versioning, backup và cách xử lý lock bị kẹt |
| Cleanup | Xóa tài nguyên lab qua kế hoạch được duyệt, xử lý bucket/OTS sau khi không còn state cần giữ |

**Tiêu chí đạt:** Người học giải thích được state và lock riêng biệt, cấu hình được backend OSS + Tablestore, kiểm chứng quyền backend khác quyền provider, biết dùng `init -migrate-state` và xác định quy trình xử lý lỗi lock mà không dùng `-lock=false`.

## 18. Lỗi thường gặp và checklist vận hành

| Sai lầm | Rủi ro | Điều chỉnh |
| --- | --- | --- |
| Commit `terraform.tfstate` hoặc `.terraform/` | Rò thông tin cấu hình và secret | Git ignore, secret scan, kiểm soát artifact |
| Lưu secret trong backend block | Secret nằm trong cấu hình cache/plan | RAM role, STS/env/profile phù hợp |
| Có OSS nhưng không có Tablestore lock | Hai tiến trình ghi chồng state | Cấu hình `tablestore_table` và LockID hợp lệ |
| Dùng cùng key cho dev/prod | Hủy/sửa sai môi trường | Tách state key, account, IAM và pipeline |
| Cho phép `oss:*`/`ots:*` toàn bộ runner | Nguy cơ đọc/xóa state/lock của đội khác | Quyền theo resource và action |
| Force-unlock khi job còn chạy | Hai writer cùng ghi | Xác minh owner và process trước unlock |
| Bỏ lock bằng `-lock=false` | Ghi đè và sai consistency | Chờ khóa, CI concurrency queue |
| Dùng `init -reconfigure` để chuyển state | Backend mới trống hoặc thiếu resource | Dùng migration có backup và kiểm chứng |
| Tắt versioning hoặc lifecycle xóa quá sớm | Không khôi phục state bị ghi sai | Retention và kiểm thử restore |
| Lưu state chung với assets public | Nguy cơ sai ACL/bucket policy | Bucket private chuyên dụng |
| Dùng remote_state cho mọi nhóm | Mở quyền đọc toàn state nhạy cảm | Publish output an toàn qua kênh khác |
| Tin rằng `sensitive=true` xóa secret khỏi state | Lộ secret qua state JSON | Không đưa secret vào state nếu tránh được, mã hóa và hạn quyền |
| Có lock rồi bỏ review plan | Thay đổi ngoài ý muốn vẫn có thể xảy ra | Review, approval, identity và drift checks |
| Chỉ backup OSS, không kiểm tra khôi phục | Backup không dùng được trong incident | Diễn tập restore và xác thực lineage/serial |

**Checklist trước khi deploy production:** đúng account/region/workspace/key → đúng RAM role → backend có lock → `init` thành công → review plan → CI queue không có writer khác → áp dụng có phê duyệt → kiểm tra health/monitoring → lưu audit an toàn.

## 19. Câu hỏi tự kiểm tra

1. Terraform state lưu thông tin gì? Tại sao state có thể chứa secret dù variable được đánh dấu `sensitive = true`?
2. Vì sao OSS remote state **chưa đủ** để bảo đảm hai người không đồng thời ghi state?
3. Tablestore lock table cần primary key nào, kiểu gì?
4. `encrypt = true` trong backend `oss` có ý nghĩa gì? Có đồng nghĩa đã bật SSE-KMS với key do doanh nghiệp quản lý không?
5. Tại sao CI plan runner có thể cần quyền truy cập lock table dù chủ yếu chạy plan?
6. Dùng một backend key cho staging và production có thể gây hậu quả gì?
7. Khi di chuyển từ local state, vì sao `terraform init -migrate-state` khác `terraform init -reconfigure`?
8. Vì sao không nên dùng `terraform apply -lock=false` trong production?
9. Trước `terraform force-unlock`, cần kiểm tra bằng chứng gì?
10. Tại sao `terraform_remote_state` có thể tạo rủi ro lộ dữ liệu cho một team chỉ cần VPC ID?
11. Versioning giúp khôi phục state như thế nào? Vì sao versioning vẫn không thay thế backup độc lập?
12. Trong Alibaba Cloud IaC Service, ai quản lý state nếu template có backend tùy chỉnh?

**Gợi ý:** (1) State lưu resource attributes/IDs, có thể chứa bí mật dạng đọc được. (2) Lock yêu cầu Tablestore. (3) `LockID` / `String`. (4) Bật SSE AES256 qua backend, KMS key cần xác minh riêng. (5) Plan/refresh thao tác với state và backend có thể thực hiện lock. (6) Nguy cơ quản lý sai tài nguyên. (7) Một lệnh chuyển state, một lệnh cấu hình lại backend. (8) Có thể ghi chồng state. (9) Owner, job còn chạy, lock ID, hiệu ứng API chưa hoàn tất. (10) Quyền đọc cả snapshot state. (11) Có phiên bản cũ; vẫn cần phòng lỗi toàn bucket/account. (12) Người cấu hình custom backend chịu trách nhiệm storage/quyền/locking.

## 20. Tài liệu tham khảo chính thức

Tài liệu Alibaba Cloud và HashiCorp cần được đối chiếu với **phiên bản Terraform, backend OSS, region, policy RAM và IaC Service đang sử dụng**. Tham số hoặc đường dẫn giao diện có thể thay đổi theo thời gian.

1. [Terraform — OSS backend](https://developer.hashicorp.com/terraform/language/backend/oss) — cú pháp `bucket/prefix/key`, `tablestore_table`, STS và `encrypt`.
2. [Terraform — State locking](https://developer.hashicorp.com/terraform/language/state/locking) — lock tự động, `-lock=false` và force unlock.
3. [Terraform — Backends: state storage and locking](https://developer.hashicorp.com/terraform/language/state/backends) — đặc điểm remote state và nguy cơ `state push`.
4. [Terraform — Backend block configuration](https://developer.hashicorp.com/terraform/language/backend) — hạn chế tham chiếu variable, partial configuration và rủi ro bí mật trong backend cache/plan.
5. [Terraform — `terraform init` command](https://developer.hashicorp.com/terraform/cli/commands/init) — `-migrate-state`, `-reconfigure`, `-lock-timeout`.
6. [Terraform — `terraform force-unlock` command](https://developer.hashicorp.com/terraform/cli/commands/force-unlock) — yêu cầu lock ID và cơ chế gỡ lock.
7. [Terraform — CLI Workspaces](https://developer.hashicorp.com/terraform/language/state/workspaces) — phạm vi, giới hạn cách ly credentials và môi trường.
8. [Alibaba Cloud — Quick start for Alibaba Cloud OSS Backend for Terraform](https://www.alibabacloud.com/help/en/terraform/five-minute-introduction-to-alibaba-cloud-terraform-oss-backend) — OSS state và Tablestore lock.
9. [Alibaba Cloud — Storage and security of Terraform state files](https://www.alibabacloud.com/help/en/terraform/storage-and-security-of-terraform-state-file) — khác biệt IaC Service managed state và custom backend; bảo vệ state.
10. [Alibaba Cloud — Introduction to Terraform state](https://help.aliyun.com/en/terraform/introduction-to-terraform-state) — cách dùng remote state cho cộng tác.
11. [Alibaba Cloud OSS — Create a bucket](https://www.alibabacloud.com/help/en/oss/user-guide/create-a-bucket-4) — private ACL, encryption và versioning.
12. [Alibaba Cloud OSS — Block Public Access](https://www.alibabacloud.com/help/en/oss/user-guide/block-public-access) — chặn truy cập public không mong muốn.
13. [Alibaba Cloud OSS — RAM Policy](https://www.alibabacloud.com/help/en/oss/user-guide/ram-policy/) — action/resource/condition cho OSS.
14. [Alibaba Cloud Tablestore — RAM Policy](https://www.alibabacloud.com/help/en/tablestore/tablestore-ram-policy/) — phân quyền Tablestore.
15. [Alibaba Cloud Tablestore — Authorization policy syntax](https://www.alibabacloud.com/help/en/tablestore/table-store-service/authorization-policy-syntax-and-elements) — các action `ots:GetRow`, `ots:PutRow`, `ots:DeleteRow`.

---

**Ghi nhớ:** Terraform state là dữ liệu vận hành **quan trọng và nhạy cảm**. Muốn dùng Terraform an toàn trong nhóm trên Alibaba Cloud, phải thiết kế **OSS remote backend với quyền tối thiểu, mã hóa và versioning**, **Tablestore locking**, **state key độc lập theo phạm vi**, **CI/CD không chạy ghi đồng thời**, cùng quy trình **backup, migration và khôi phục có kiểm chứng**.
