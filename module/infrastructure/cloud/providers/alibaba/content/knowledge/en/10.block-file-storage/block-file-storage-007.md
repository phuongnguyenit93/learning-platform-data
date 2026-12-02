# Mã hóa cloud disk và quyền sử dụng khóa trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu bài học

Một ứng dụng Spring Boot trên **Elastic Compute Service (ECS)** có thể lưu log, tệp tạm, dữ liệu cấu hình hoặc dữ liệu nghiệp vụ trên **cloud disk**. Những dữ liệu này tồn tại sau khi request HTTP kết thúc và thường được đưa vào **snapshot, custom image hoặc bản sao phục hồi**. Nếu không kiểm soát đúng quyền và mã hóa, rủi ro không chỉ nằm ở ECS đang chạy mà còn ở dữ liệu được lưu và sao chép trong vòng đời của hạ tầng.

**Mã hóa cloud disk (disk encryption)** trên Alibaba Cloud là cơ chế mã hóa dữ liệu tại tầng lưu trữ khối bằng khóa do **Key Management Service (KMS)** quản lý. Cơ chế này được tích hợp với ECS, nhằm giảm rủi ro lộ dữ liệu khi có sự cố tại tầng lưu trữ vật lý hoặc hạ tầng. Tuy nhiên, **mã hóa dữ liệu tại nơi lưu trữ không thay cho phân quyền hệ điều hành, bảo vệ API, mạng riêng, TLS, backup hay giám sát**.

Bài học thuộc chương **Lưu trữ khối và tệp** của module **CLOUD_PROVIDERS_ALIBABA**. Kiến thức này hỗ trợ xây dựng và vận hành ứng dụng qua ECS, VPC, RAM, OSS, cơ sở dữ liệu, container, serverless và các dịch vụ khác theo hướng **an toàn, mở rộng được, có khả năng quan sát và kiểm soát chi phí**.

Sau bài học, người học có thể:

1. Giải thích **encryption at rest** và mô hình **envelope encryption** với KMS key và data key.
2. Phân biệt **service key** do Alibaba Cloud quản lý với **customer master key (CMK)** do khách hàng quản lý.
3. Hiểu ai được phép **tạo disk mã hóa, sử dụng key, quản trị key và đọc dữ liệu trong guest OS**.
4. Thiết kế quyền RAM, vai trò dịch vụ ECS, quản trị vòng đời KMS key và các guardrail ngăn tạo disk không mã hóa.
5. Mã hóa system disk và data disk đúng thời điểm; chuyển đổi disk cũ thông qua snapshot/custom image thay vì tìm một nút bật mã hóa trực tiếp.
6. Kiểm tra sự kế thừa mã hóa của snapshots, bản sao liên vùng, chia sẻ liên tài khoản và quy trình khôi phục.
7. Thiết lập audit, kiểm thử, cảnh báo và dự toán chi phí; tránh thao tác vô hiệu hóa hoặc xóa key đang được dùng.

## 2. Phạm vi bảo vệ: mã hóa làm được gì và không làm được gì?

### 2.1. Threat model

Mã hóa cloud disk được thiết kế để bảo vệ **dữ liệu lưu trên tài nguyên block storage**. Cơ chế này có ý nghĩa trước các rủi ro ở tầng thiết bị lưu trữ, ổ đĩa vật lý, hypervisor hoặc quy trình vận hành phần cứng không được kiểm soát.

**Trong một ECS đang chạy**, ứng dụng có quyền phù hợp vẫn thấy dữ liệu ở dạng rõ khi đọc filesystem. Vì vậy, nếu hacker chiếm quyền root trong máy hoặc đánh cắp credential của dịch vụ đang được phép đọc dữ liệu, disk encryption **không tự ngăn** hành vi đọc ở tầng guest OS.

| Vùng cần bảo vệ | Disk encryption có giải quyết trực tiếp? | Kiểm soát bổ sung cần thiết |
| --- | --- | --- |
| Block dữ liệu đang lưu trên cloud disk | Có, khi disk được tạo với encryption | KMS key và chính sách quản lý khóa |
| Snapshot tạo từ disk đã mã hóa | Snapshot kế thừa mã hóa theo cơ chế ECS | Quyền đọc/chia sẻ snapshot, quản lý key, backup |
| Dữ liệu đi giữa ECS và cloud disk | Alibaba Cloud mô tả cơ chế mã hóa trong đường truyền của disk | Giới hạn truy cập hạ tầng, mã hóa tầng ứng dụng khi cần |
| File mà tiến trình Spring Boot đọc bên trong OS | Không ngăn ứng dụng hợp lệ nhìn thấy plaintext | OS permission, hardening, application authorization |
| Kết nối ECS → RDS/OSS/API | Không thay TLS/VPN/cơ chế kết nối riêng | TLS, VPC, Security Group, IAM/RAM |
| Nội dung hiển thị trong log, core dump hoặc memory | Không | Log redaction, bảo vệ RAM/process, quyền quản trị |
| Dữ liệu bị xóa nhầm hoặc ransomware có quyền OS | Không thay được backup/DR | Snapshot/backup, versioning, hạn chế xóa, khôi phục |
| AccessKey, secret hoặc token trong ứng dụng | Không thay quản lý credential | RAM role, STS, Secrets Manager, MFA, audit |

**Nguyên tắc:** disk encryption giải quyết **một lớp** trong chiến lược bảo vệ dữ liệu; không đồng nghĩa ứng dụng đạt Zero Trust hoặc đã đáp ứng mọi yêu cầu tuân thủ.

### 2.2. System disk, data disk và local disk

- **System disk** chứa hệ điều hành, package, cấu hình khởi động và có thể có log hoặc tệp tạm. Nó có vòng đời gắn với instance theo chính sách tạo/quản trị.
- **Data disk** dùng để lưu dữ liệu ứng dụng, file xử lý hoặc database nếu kiến trúc yêu cầu; có thể gắn/tháo theo các điều kiện được hỗ trợ.
- **Local disk** của một số dòng ECS là loại lưu trữ gắn với máy vật lý, có đặc tính khác cloud disk. Không mặc định chức năng mã hóa cloud disk của ECS áp dụng cho local disk.

Theo tài liệu ECS cập nhật **tháng 10/2026**, tính năng disk encryption trong phạm vi hướng dẫn chính hỗ trợ **các loại ESSD tương thích**, bao gồm ESSD, ESSD Entry, ESSD AutoPL và regional ESSD. Khả năng theo instance family, region, loại disk và sản phẩm có thể khác; hãy kiểm tra danh sách hỗ trợ thật ở region triển khai.

### 2.3. Khác với mã hóa ứng dụng và mã hóa filesystem

| Cách mã hóa | Vị trí thực hiện | Ai quản lý khóa | Khi nào cần |
| --- | --- | --- | --- |
| Cloud disk encryption | Tầng block storage/ECS | KMS service key hoặc CMK | Bảo vệ dữ liệu at rest của ECS |
| LUKS/dm-crypt, BitLocker | Guest OS | Khách hàng qua OS, KMS/secret store tùy kiến trúc | Bảo vệ bổ sung tại filesystem/OS, có yêu cầu riêng |
| Application/field encryption | Spring Boot hoặc tầng dữ liệu | Ứng dụng/KMS/HSM theo thiết kế | Cô lập dữ liệu nhạy cảm, trường dữ liệu hoặc tenant |
| TLS | Luồng mạng | Certificate và private key của endpoint | Bảo vệ truyền dữ liệu giữa các hệ thống |
| OSS server-side encryption | Dịch vụ object storage | OSS/KMS theo cấu hình | Bảo vệ object, không phải block device của ECS |

Không nhầm **KMS được dùng để bảo vệ cloud disk** với việc mọi chương trình trên ECS đều có quyền gọi API **kms:Decrypt**. Vai trò và đường truy cập là khác nhau.

## 3. Cơ chế envelope encryption: KMS key và data key

### 3.1. Hai lớp khóa

Alibaba Cloud ECS dùng cơ chế **envelope encryption**:

1. **Data key (DK):** khóa dữ liệu dùng để mã hóa/giải mã block trên cloud disk.
2. **KMS key:** khóa trong KMS dùng để **mã hóa/giải mã data key**, thay vì tự mã hóa từng block lớn bằng một lời gọi KMS.

Khi tạo encrypted disk, hệ thống tạo hoặc lấy data key phù hợp, lưu **data key đã được mã hóa** với metadata của disk. Khi khởi động hoặc cần truy cập disk, ECS sử dụng tích hợp KMS để giải mã data key theo cơ chế dịch vụ; data key ở dạng rõ chỉ được giữ tại vùng bộ nhớ được quản lý cho xử lý I/O, không lưu thành một file khóa rõ trên disk.

~~~mermaid
sequenceDiagram
    participant Admin as Quản trị / ECS Console
    participant ECS as ECS & Block Storage
    participant KMS as Alibaba Cloud KMS
    participant Disk as Encrypted Cloud Disk
    Admin->>ECS: Tạo disk với Encryption + key
    ECS->>KMS: Yêu cầu data key theo cơ chế tích hợp
    KMS-->>ECS: Data key và ciphertext data key
    ECS->>Disk: Lưu metadata chứa ciphertext DK
    ECS->>Disk: Ghi dữ liệu đã mã hóa
    Note over ECS,Disk: Guest OS làm việc với filesystem như bình thường
    ECS->>KMS: Giải mã ciphertext DK khi cần
    KMS-->>ECS: Quyền truy cập hợp lệ / data key
    Disk-->>ECS: Block được giải mã khi đọc hợp lệ
~~~

Đây là **mô hình khái niệm**, không phải giao thức API chính xác của từng lần đọc/ghi: ECS không cần gửi từng block tới KMS để mã hóa.

### 3.2. Tại sao không nên gọi KMS ở mỗi lần ghi file?

- Block I/O cần độ trễ thấp và thông lượng cao.
- Data key cục bộ cho phép mã hóa/giải mã dữ liệu hiệu quả tại tầng lưu trữ.
- KMS tập trung bảo vệ **khóa bọc (wrapping key)** và quyền sử dụng chúng.
- Việc thay đổi quyền/lifecycle của KMS key có thể ảnh hưởng **khả năng giải mã data key trong tương lai**, do đó tác động đến khả năng gắn disk, boot, restore và hoạt động I/O.

**Mấu chốt:** quyền KMS quan trọng không chỉ lúc tạo disk mà xuyên suốt vòng đời của **disk, image, snapshot và bản sao**.

### 3.3. Mã hóa có “trong suốt” với ứng dụng không?

Sau khi disk được mã hóa và gắn vào ECS đúng cách, Linux/Windows và Spring Boot thường dùng filesystem như trước. Ứng dụng không phải đổi từng lệnh đọc file thành API KMS.

Ví dụ:

~~~text
Spring Boot ghi file tạm /data/work/export-001.csv
        |
        v
Guest OS / filesystem
        |
        v
ECS cloud disk encryption
        |
        v
Ciphertext block trên cloud disk
~~~

Nhưng sự “trong suốt” đó **không có nghĩa key management không quan trọng**: nếu CMK không sẵn sàng hoặc không được cấp quyền, một disk được mã hóa có thể gặp lỗi truy cập, khởi động hoặc phục hồi.

## 4. Chọn khóa: service key hay customer master key?

### 4.1. Service key của ECS

Alibaba Cloud ECS cung cấp **service key** được quản lý tự động, với alias:

~~~text
alias/acs/ecs
~~~

Đặc điểm:

- Do dịch vụ Alibaba Cloud quản lý; người sử dụng không cần tự tạo hoặc cấp quyền KMS thủ công khi dùng key này.
- Phù hợp yêu cầu mã hóa tại nơi lưu trữ cơ bản.
- Không có quyền tùy chỉnh đầy đủ lifecycle như một CMK.
- Theo tài liệu, người dùng không thể tự vô hiệu hóa hoặc xóa service key của ECS.
- Không yêu cầu mua KMS instance chỉ để sử dụng service key mặc định.

Không dùng prefix **alias/acs/** để đặt alias tùy ý: đây là namespace được dành cho các service key do Alibaba Cloud quản lý.

### 4.2. Customer master key (CMK)

**CMK** là khóa do khách hàng tạo hoặc nhập vào KMS theo loại khóa được hỗ trợ. Với CMK, doanh nghiệp có quyền kiểm soát lớn hơn đối với:

- Phân chia key theo môi trường, hệ thống hoặc ranh giới bảo mật.
- RAM/key authorization và quản trị ai được sử dụng key.
- Rotation policy và vòng đời key.
- Disable, schedule deletion theo quy trình kiểm soát chặt.
- Yêu cầu kiểm toán và quy định đặc thù.

Đổi lại, khách hàng chịu trách nhiệm đảm bảo **CMK tồn tại, hoạt động, có thể sử dụng được và không bị thu hồi ngoài ý muốn**. Khi dùng CMK cho ECS disk encryption lần đầu, có bước **ủy quyền cho ECS service RAM role** để ECS có thể truy cập KMS thay mặt tài khoản.

### 4.3. Bảng quyết định

| Tiêu chí | ECS service key | CMK |
| --- | --- | --- |
| Quản lý vòng đời | Alibaba Cloud | Khách hàng |
| Alias điển hình | alias/acs/ecs | Alias khách hàng tự đặt, ví dụ alias/learning-prod-disk |
| Thiết lập quyền dịch vụ ECS | Không cần cấp riêng theo luồng mặc định | Cần xác nhận role/authorization cho ECS sử dụng KMS |
| Có thể tự disable/delete | Không, theo loại service key | Có, nhưng gây rủi ro mất khả năng giải mã |
| Phân tách quản lý từng hệ thống | Ít quyền điều khiển lifecycle | Linh hoạt hơn theo key/owner |
| Chi phí key | Service key dùng cho ECS không yêu cầu phí key riêng | KMS instance, CMK và một số hoạt động có thể phát sinh phí |
| Phù hợp | Bảo vệ at-rest phổ thông | Tuân thủ, phân tách trách nhiệm, kiểm toán/lifecycle riêng |

CMK **không tự làm dữ liệu an toàn hơn mọi mặt** nếu người quản trị có quá nhiều quyền hoặc key bị disable nhầm. Giá trị của CMK đến từ **mô hình quản trị và phân quyền**.

### 4.4. Region, thuật toán và giới hạn

KMS key có phạm vi sử dụng theo tài khoản, region và các điều kiện dịch vụ; không tự coi một CMK ở region A có thể được chỉ định cho disk ở region B.

Tài liệu ECS nêu các thuật toán/loại khóa tương thích khi dùng CMK do khách hàng tạo, ví dụ **Aliyun_AES_256** hoặc **Aliyun_SM4** theo khả năng sản phẩm. Không chọn một loại key bất kỳ rồi giả định ECS hỗ trợ.

Cũng cần xác minh giới hạn hiện hành: tài liệu ECS tháng 10/2026 có liệt kê **South Korea (Seoul)** chưa hỗ trợ tạo encrypted disk, và **Thailand (Bangkok)** có giới hạn sử dụng CMK cho tính năng này. Những hạn chế theo region/instance family có thể thay đổi; hãy xác nhận trên console và trang giới hạn trước khi thiết kế production.

## 5. Mô hình quyền: ai được tạo disk, ai được sử dụng khóa?

### 5.1. Bốn vai trò không nên đánh đồng

| Chủ thể | Ví dụ | Quyền thực sự cần |
| --- | --- | --- |
| ECS platform operator | Nhóm vận hành hạ tầng | Tạo/quản lý ECS disk, snapshot, image trong phạm vi được giao |
| ECS encryption service role | AliyunECSDiskEncryptDefaultRole | ECS truy cập tài nguyên KMS được ủy quyền để mã hóa disk bằng CMK |
| KMS key administrator | Nhóm an toàn hoặc phụ trách KMS | Quản lý key lifecycle/policy theo kiểm soát thay đổi |
| Application instance RAM role | Role của Spring Boot chạy trên ECS | Chỉ gọi OSS, Secrets Manager hoặc API ứng dụng cần; không cần mặc định quyền quản trị CMK của disk |

**Quyền đọc dữ liệu trong filesystem** do hệ điều hành và ứng dụng kiểm soát; không phải cứ có quyền kms:Decrypt là đọc được file /data/private trên một ECS khác.

### 5.2. Service role cho ECS dùng CMK

Theo tài liệu Alibaba Cloud **Grant encryption permissions for ECS resources**:

1. Người có quyền phù hợp tạo một disk có chọn **CMK**.
2. Nếu chưa được ủy quyền, console yêu cầu xác nhận **Authorize**.
3. Alibaba Cloud tạo/quản lý RAM role hệ thống **AliyunECSDiskEncryptDefaultRole** với quyền truy cập KMS tương ứng.
4. ECS sử dụng role này để truy cập CMK phục vụ mã hóa disk, snapshot hoặc image.

**Không nhầm role này với instance RAM role** cấp cho ứng dụng Spring Boot. Một role là danh tính dịch vụ tích hợp ECS–KMS, role kia là danh tính workload chạy bên trong VM.

### 5.3. Các loại quyền KMS điển hình

Một số KMS API permission thường gặp khi thiết kế quyền sử dụng CMK:

- **kms:DescribeKey:** đọc thông tin và trạng thái key.
- **kms:GenerateDataKey:** hỗ trợ sinh data key theo cơ chế KMS.
- **kms:Encrypt / kms:Decrypt:** thao tác mật mã với key theo phân quyền.
- **kms:List***: thao tác liệt kê trong phạm vi mà nền tảng yêu cầu.
- **kms:TagResource / kms:UntagResource:** gắn và quản lý metadata nếu workflow cần.

Không phải mọi người vận hành ECS đều cần tất cả hành động trên. Đặc biệt, **quản lý key lifecycle** như disable, delete, thay đổi quyền phải được tách khỏi quyền sử dụng và triển khai ứng dụng.

Ví dụ **khung permission policy minh họa**, dành cho người học nhận diện Action/Resource; chưa phải policy production đầy đủ:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "kms:DescribeKey",
        "kms:GenerateDataKey",
        "kms:Decrypt"
      ],
      "Resource": "acs:kms:<region-id>:<account-id>:key/<cmk-id>"
    }
  ]
}
~~~

Các trường trong dấu nhọn phải được thay bằng region, account ID và CMK ID thật, đồng thời phải đối chiếu với **ECS service-role integration, key policy, điều kiện RAM, loại KMS instance và tài liệu chính thức**. Không lấy ví dụ này rồi gắn cho mọi user hoặc instance role.

### 5.4. Phân quyền quản trị theo nguyên tắc tối thiểu

Một mô hình trách nhiệm:

- **Security/KMS team:** tạo CMK, gán owner, thiết lập rotation, backup/DR key và kiểm soát change request.
- **Infrastructure team:** tạo encrypted ECS disk với key đã được phê duyệt; không có quyền tự xóa CMK.
- **Application team:** triển khai ứng dụng và gắn data disk; không cần key plaintext hoặc đặc quyền KMS quản trị.
- **Audit/Compliance:** xem cấu hình, lịch sử hành động và báo cáo Cloud Config; không cần quyền sửa key.
- **Incident commander:** điều phối phản ứng sự cố và đánh giá tác động trước khi thu hồi quyền/key.

Với một key đang bảo vệ hàng chục production disks, **một quyền kms:DisableKey có thể gây tác động lớn hơn rất nhiều so với tắt một ECS instance**. Cần phê duyệt, bảo vệ tài khoản và theo dõi thao tác quản trị nhạy cảm.

## 6. Tạo system disk và data disk được mã hóa

### 6.1. Bật mã hóa lúc tạo ECS

Khi tạo ECS qua console, trong cấu hình **System Disk** và **Data Disk**, nếu disk type/region hỗ trợ:

1. Chọn loại cloud disk tương thích (ví dụ ESSD theo danh sách hỗ trợ).
2. Bật **Encryption/Encrypt** cho disk cần bảo vệ.
3. Chọn **service key alias/acs/ecs** hoặc CMK được phê duyệt.
4. Nếu lần đầu chọn CMK, hoàn thành bước **Authorize** để ECS service role sử dụng KMS.
5. Kiểm tra VPC/vSwitch, Security Group, RAM role của workload, image, backup policy và chi phí.
6. Tạo instance rồi kiểm tra **Encryption Status** cùng **KMS Key ID** ở chi tiết disk.

Không dựa hoàn toàn vào tên disk hoặc tên image như “encrypted-prod” để khẳng định nó đã mã hóa: phải kiểm tra **thuộc tính Encrypted và key association** thực tế.

### 6.2. Tạo data disk riêng rồi gắn vào ECS

Một hướng thực hiện:

1. Vào ECS console → **Disks → Create Disk**, chọn đúng region và zone.
2. Chọn disk type, dung lượng, performance level và bật **Encryption**.
3. Chọn service key hoặc CMK hợp lệ, kiểm tra authorization.
4. Tạo disk, gắn vào ECS có zone và điều kiện tương thích.
5. Với disk Linux trống, xác định đúng device, partition/format/mount rồi cấu hình mount bền vững theo UUID.
6. Đọc/ghi tệp thử nghiệm, xác minh disk có trạng thái mã hóa trên ECS console.
7. Kiểm tra snapshot/backup policy và quyền key trước khi đưa dữ liệu thật vào.

**Rất quan trọng:** không chạy mkfs, parted hoặc thao tác ghi lên thiết bị đang chứa dữ liệu. Việc tạo filesystem có thể phá hủy dữ liệu ngay lập tức. Trong lab, chỉ dùng **disk mới hoàn toàn và đã xác minh đúng device**.

### 6.3. Kiểm tra read-only trên Linux

Các lệnh sau chỉ để quan sát disk và mount, không bật mã hóa:

~~~bash
# Liệt kê thiết bị, filesystem, UUID và mount point.
lsblk -o NAME,TYPE,SIZE,FSTYPE,UUID,MOUNTPOINTS

# Kiểm tra dung lượng và filesystem đang mount.
df -hT

# Chỉ đọc thông tin filesystem/block device; không định dạng hay ghi dữ liệu.
blkid
~~~

Thông tin từ guest OS **không đủ để chứng minh** disk sử dụng KMS encryption: Linux thấy block device đã được giải mã để sử dụng. Phải đối chiếu **disk metadata** trong ECS console/API và Cloud Config.

### 6.4. API tạo disk mã hóa

Tài liệu ECS liệt kê:

- **RunInstances**: có các tham số mã hóa cho system disk và data disks khi tạo instance.
- **CreateDisk**: có các tham số **Encrypted** và **KMSKeyId** khi tạo data disk.

Ví dụ **ý định request**, không phải CLI hoàn chỉnh:

~~~yaml
# Mô tả logic, không phải payload API có thể dùng trực tiếp.
createDisk:
  region: "region-id"
  zone: "zone-id"
  category: "ESSD-supported-category"
  sizeGiB: 80
  encrypted: true
  kmsKeyId: "key-id-allowed-by-security-team"
  owner: "learning-platform"
  environment: "production"
~~~

Cần đối chiếu cú pháp tham số, disk category, dimension và đặc tính từng API ở phiên bản đang triển khai. Nếu dùng Infrastructure as Code, hãy đặt thuộc tính encryption thành cấu hình có thể review và kiểm tra drift.

### 6.5. Tùy chọn account-level default encryption

Alibaba Cloud hỗ trợ **default encryption cho Elastic Block Storage ở cấp tài khoản/region** trong các điều kiện hiện hành. Khi được bật, disk mới có thể mặc định dùng key được chỉ định, đồng thời người tạo disk có thể chọn key khác nếu được phép.

Hãy xác minh:

- Region và tài khoản đã bật default encryption chưa?
- Default key là service key hay CMK?
- Policy có buộc tất cả nhóm dự án sử dụng CMK riêng hay không?
- Nếu yêu cầu một key cố định, IAM/RAM có hạn chế người tạo tự chọn key khác không?
- Resource tạo bởi Auto Scaling/ACK/automation có tuân theo chính sách không?

Default encryption giảm rủi ro quên thao tác trong console, nhưng **không thay thế guardrail và kiểm toán**.

## 7. Ngăn tạo cloud disk không mã hóa bằng RAM policy

### 7.1. Tại sao chỉ có hướng dẫn vận hành chưa đủ?

Một kỹ sư có thể tạo disk thủ công mà quên chọn Encryption. Một launch template cũ có thể vẫn sinh ra disk không mã hóa. Cách phòng ngừa gồm hai tầng:

1. **Preventive control:** RAM policy **Deny** thao tác tạo disk không đáp ứng điều kiện encryption.
2. **Detective control:** Cloud Config kiểm tra disk đã tồn tại và thông báo non-compliance.

Alibaba Cloud cung cấp điều kiện chính sách **ecs:IsDiskEncrypted** và **ecs:IsSystemDiskEncrypted** cho những trường hợp tạo disk/instance được hỗ trợ.

### 7.2. Ví dụ Deny cho disk độc lập

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": "ecs:CreateDisk",
      "Resource": "*",
      "Condition": {
        "StringLike": {
          "ecs:IsDiskEncrypted": "*false*"
        }
      }
    }
  ]
}
~~~

Đây là **ví dụ rút gọn** của một guardrail cho CreateDisk. Nó **không bao phủ đầy đủ** mọi đường tạo disk, chẳng hạn disk được tạo cùng ECS. Để áp dụng bắt buộc mã hóa cả system disk và data disk, cần bổ sung các điều kiện tương ứng cho **ecs:RunInstances** và **ecs:CreateInstance**, như chính sách hoàn chỉnh trong tài liệu Alibaba Cloud.

Nếu doanh nghiệp bắt buộc dùng **CMK** chứ không chỉ bất kỳ disk encryption nào, cần đánh giá các condition keys khác như **ecs:IsDiskByokEncrypted** và **ecs:IsSystemDiskByokEncrypted** theo tài liệu chính thức, không tự suy diễn chúng có cùng ngữ nghĩa với ecs:IsDiskEncrypted.

### 7.3. Thử chính sách trong phạm vi an toàn

| Bài kiểm tra | Người thao tác | Kỳ vọng |
| --- | --- | --- |
| Tạo disk ESSD có Encryption bật | RAM user được phép tạo disk | Thành công nếu đủ các quyền khác |
| Tạo disk ESSD không bật Encryption | Cùng RAM user | Denied bởi guardrail |
| Tạo ECS có system disk không mã hóa | RAM user chịu cả rule system disk | Denied |
| Tạo ECS có system + data disk đều mã hóa | RAM user được cấp quyền thích hợp | Thành công |
| RAM user thử disable CMK | User không phải key administrator | Denied |
| User xem trạng thái key/disk | User audit/read-only | Thành công, không sửa được |

Các bước thử nên dùng **tài khoản test, chi phí giới hạn và resource không có dữ liệu thật**. Quyền **Deny tường minh** có thể thắng các Allow khác, nên rollout policy cần đánh giá ảnh hưởng tới automation.

### 7.4. Cloud Config làm lớp kiểm tra

Theo Cloud Config, rule:

~~~text
ecs-disk-all-encrypted-by-kms
~~~

đánh giá các ECS disk, gồm system disk và data disk. Disk không bật mã hóa bị đánh dấu **Non-compliant**. Đây là **kiểm tra cấu hình**, không tự chuyển một disk đang không mã hóa sang mã hóa; tài liệu ghi nhận rule này **không có automatic remediation**.

Một rule khác chỉ kiểm tra **data disks**. Chọn rule đúng theo phạm vi yêu cầu; đừng đưa báo cáo “data disk compliant” rồi kết luận system disk của tất cả ECS cũng đã mã hóa.

## 8. Mã hóa disk đang tồn tại: tại sao cần copy/replace?

### 8.1. Không có thao tác bật mã hóa trực tiếp cho disk cũ

Tài liệu ECS cập nhật **23/10/2026** khẳng định **không thể mã hóa trực tiếp một existing unencrypted cloud disk**. Thay vào đó phải tạo bản mã hóa mới thông qua **encrypted snapshot copy hoặc encrypted custom image**, rồi thay thế disk hoặc tạo instance mới.

Tương tự, một disk đã mã hóa **không thể trực tiếp đổi thành disk không mã hóa**. Không tìm một thao tác “tắt Encrypted” cho disk có dữ liệu thật.

### 8.2. Chuyển data disk không mã hóa

~~~mermaid
flowchart LR
    OLD["Data disk cũ<br/>Unencrypted"] --> SNAP["Tạo snapshot nhất quán"]
    SNAP --> COPY["Copy Snapshot<br/>Copy and Encrypt + KMS key"]
    COPY --> NEW["Tạo data disk mới<br/>từ encrypted snapshot"]
    NEW --> MOUNT["Gắn vào ECS<br/>mount và kiểm thử"]
    MOUNT --> SWITCH["Chuyển workload sang disk mới"]
    SWITCH --> ARCHIVE["Giữ bản cũ theo rollback policy<br/>sau đó hủy có kiểm soát"]
~~~

Quy trình:

1. Kiểm kê filesystem, mount point, application owner, backup, dung lượng và key mục tiêu.
2. Đảm bảo **application-consistent snapshot**: tạm dừng ghi, flush filesystem hoặc dùng phương pháp snapshot-aware của ứng dụng/DB khi cần. Snapshot không tự bảo đảm một transaction database đang mở được phục hồi nhất quán.
3. Tạo snapshot của data disk chưa mã hóa.
4. **Copy Snapshot → Copy and Encrypt**, chọn service key hoặc CMK đã được phê duyệt.
5. Chờ snapshot copy đạt Available và kiểm tra trạng thái **Encrypted** cùng key.
6. Tạo disk mới từ bản snapshot mã hóa, gắn vào một ECS test hoặc đích thích hợp.
7. Kiểm tra filesystem, checksum/file mẫu, quyền, mount path và application behavior.
8. Đặt lịch chuyển đổi, ngừng ghi vào disk cũ, chuyển ứng dụng sang disk mới, cập nhật fstab/UUID và giám sát.
9. Chỉ xóa tài nguyên cũ sau khi đủ bằng chứng dữ liệu, backup, rollback và tuân thủ.

**Đổi UUID hoặc đường device** có thể làm mount fail khi boot nếu cấu hình cũ không được cập nhật. Không chạy lệnh định dạng trên disk tạo từ snapshot chứa dữ liệu.

### 8.3. Chuyển system disk không mã hóa

1. Lập backup và runbook phục hồi cho ECS gốc.
2. Tạo **custom image** từ instance thích hợp.
3. **Copy custom image** và chọn tùy chọn mã hóa cho bản copy.
4. Dùng image được mã hóa để tạo **ECS mới** hoặc thực hiện workflow **Replace OS** khi điều kiện cho phép.
5. Kiểm tra disk mã hóa, hostname/IP, service discovery, Security Group, RAM instance role, data disks, bootstrap và quyền ứng dụng.
6. Kiểm thử Spring Boot, OSS/RDS, log, health check, TLS và rollback trước khi chuyển traffic.

**Thay OS hoặc di chuyển instance có thể gây gián đoạn** và ràng buộc dữ liệu. Nên ưu tiên blue/green khi hệ thống cho phép, thay vì đổi tại chỗ trên máy đang phục vụ request quan trọng.

## 9. Snapshot, image, khôi phục và chia sẻ liên tài khoản

### 9.1. Snapshot của encrypted disk

**Snapshot tạo từ encrypted cloud disk tự động được mã hóa.** Khi dùng snapshot để tạo disk hoặc restore, phải xét khả năng truy cập KMS key và tùy chọn key của disk đích.

Một sai lầm nghiêm trọng là **xóa CMK của disk production nhưng vẫn tin snapshot đã mã hóa sẽ cứu được dữ liệu**. Snapshot được mã hóa cũng phụ thuộc vào key phù hợp; nếu key bị xóa không thể phục hồi, bản sao liên quan có thể không còn giải mã được.

### 9.2. Copy snapshot để đổi key hoặc liên vùng

Alibaba Cloud hỗ trợ **Copy and Encrypt** cho snapshot theo điều kiện sản phẩm:

- Tạo encrypted copy từ snapshot chưa mã hóa.
- Copy encrypted snapshot sang bản mới sử dụng **KMS key khác**.
- Tạo encrypted copy liên vùng phục vụ backup/DR.
- Đổi KMS key khi copy snapshot liên vùng.

Quy trình này cho phép **re-key một bản sao**, nhưng không đồng nghĩa đã thay key của disk gốc đang hoạt động.

~~~mermaid
flowchart TB
    D1["Encrypted disk - CMK A"] --> S1["Encrypted snapshot - CMK A"]
    S1 -->|"Copy and Encrypt"| S2["Encrypted snapshot copy - CMK B"]
    S2 --> D2["New disk - CMK B"]
    D2 --> TEST["Mount / Verify / Cutover"]
    TEST --> DECOM["Decommission bản dùng CMK A<br/>chỉ khi đã loại bỏ phụ thuộc"]
~~~

Khi thay key hoặc region, có thể phát sinh **full copy** mới, phí snapshot storage, data transfer và KMS. Bản snapshot copy có ID mới và quy tắc retention/tag riêng; không mặc định mọi metadata được kế thừa.

### 9.3. Chia sẻ snapshot/image đã mã hóa sang tài khoản khác

Để chia sẻ encrypted snapshot hoặc image, ngoài quyền tài nguyên ECS phải có **cơ chế cấp quyền sử dụng KMS key cho account nhận**.

Tài liệu ECS mô tả những RAM role phục vụ chia sẻ:

- **AliyunECSShareEncryptSnapshotDefaultRole:** cho tình huống chia sẻ encrypted snapshot.
- **AliyunECSShareEncryptImageDefaultRole:** cho tình huống chia sẻ encrypted image.

Bên chia sẻ cấu hình trust policy cho account nhận hoặc phạm vi resource directory phù hợp và gắn permission policy KMS có phạm vi cần thiết. Không dùng wildcard principal toàn bộ Internet/cloud khi chỉ chia sẻ cho một đối tác.

Đối với **encrypted image dùng service key**, cần thực hiện bản sao với **CMK** theo quy trình được hỗ trợ trước khi chia sẻ trong trường hợp tài liệu yêu cầu; service key không trao đầy đủ cơ chế chia sẻ xuyên account như CMK.

### 9.4. Khôi phục xuyên vùng phải bao gồm khả năng sử dụng key

Một bài DR thành công cần thỏa mãn **hai** điều kiện:

1. Snapshot/image/data đã được sao chép và tồn tại ở region dự phòng.
2. Region/tài khoản đích có thể **sử dụng KMS key cần thiết** và tạo/khởi động ECS với tài nguyên đã mã hóa.

Nếu chỉ copy snapshot mà quên quyền key, kế hoạch có thể thất bại ở thời điểm khôi phục. Tương tự, RPO/RTO không thể xác định chỉ dựa trên lịch snapshot: cần diễn tập khôi phục filesystem, application dependency và IAM/KMS.

## 10. Vòng đời CMK: rotation, disable và delete

### 10.1. Phân biệt rotate key với re-encrypt disk

**KMS key rotation** là cơ chế thay đổi vật liệu khóa hoặc phiên bản khóa theo khả năng của loại key và dịch vụ KMS. Nó **không đồng nghĩa** mọi cloud disk hay snapshot đã mã hóa lập tức được viết lại toàn bộ bằng một key ID khác.

**Re-encryption/re-key của một bản sao disk** có thể thực hiện bằng snapshot copy/image copy với CMK mới theo quy trình ECS. Khi muốn chuyển toàn bộ tài nguyên từ CMK A sang CMK B, cần lập **inventory** disk/snapshot/image và cutover; không chỉ tạo alias mới hoặc bật rotation rồi xóa CMK A.

**Alias** chỉ là tên trỏ tới key theo cơ chế KMS. Chuyển alias sang key khác không tự làm ciphertext data key đang gắn với disk cũ chuyển sang key mới.

### 10.2. Vì sao vô hiệu hóa hoặc xóa CMK nguy hiểm?

CMK có thể được dùng để giải mã data key cho:

- System disk: cần để boot hoặc truy cập dữ liệu OS.
- Data disk: cần cho I/O và ứng dụng.
- Encrypted snapshot: cần khi restore hoặc tạo disk mới.
- Encrypted custom image: cần khi tạo/khởi động ECS từ image.

**Vô hiệu hóa key đang dùng có thể làm hỏng I/O hoặc ngăn khởi động; xóa key có thể gây mất dữ liệu không thể khôi phục.** Alibaba Cloud cảnh báo rõ khách hàng chịu trách nhiệm về thiệt hại dữ liệu do disable/delete key.

Không tiến hành “thử vô hiệu hóa CMK production để chứng minh disk đã mã hóa”. Với đánh giá thông thường, hãy dùng **console/API metadata, Cloud Config và audit**. Nếu tổ chức cần diễn tập hành vi key failure, chỉ thực hiện trên **ECS và key test hoàn toàn tách biệt**, với tài nguyên có thể bỏ đi và quy trình rollback được duyệt.

### 10.3. Runbook kiểm kê trước khi thu hồi key

1. Xác định **CMK ID, region, owner, các alias** và mục đích sử dụng.
2. Lập danh sách tất cả **encrypted disks, snapshots, custom images và bản sao liên quan**, kể cả tài nguyên đã chia sẻ.
3. Kiểm tra tài nguyên nào đang production, dormant, dự phòng và DR.
4. Kiểm tra các deployment templates, autoscaling configurations, automation và default encryption settings đang tham chiếu key.
5. Tạo/copy **bản thay thế sử dụng key mới** theo khả năng sản phẩm; đảm bảo snapshot/restore độc lập theo chính sách.
6. Thử tạo ECS/disk từ bản thay thế và phục hồi dữ liệu, ứng dụng, quyền và networking.
7. Chuyển traffic, dừng mọi workflow tạo tài nguyên mới bằng CMK cũ; theo dõi audit.
8. Xác nhận không còn tài nguyên hoặc dữ liệu cần thiết phụ thuộc CMK cũ.
9. Chỉ thực hiện disable/deletion theo phê duyệt nhiều người và chính sách giữ lại dữ liệu.

**Key deletion là quyết định về khả năng phục hồi dữ liệu**, không phải thao tác dọn tài nguyên thông thường.

### 10.4. Khi key bị disable nhầm

- Xác định thời gian xảy ra thay đổi, key ID và tài nguyên ảnh hưởng; mở quy trình sự cố.
- Dừng các thay đổi disk/restore khác có thể làm khó điều tra.
- Nếu key còn tồn tại và chính sách cho phép, người có thẩm quyền đánh giá việc **enable lại key** để khôi phục đường truy cập.
- Kiểm tra tình trạng disk/OS sau khi key sẵn sàng, nhất là những ECS gặp lỗi boot/I/O.
- Nếu key đã bị xóa vĩnh viễn và không còn cách phục hồi được hỗ trợ, phải đánh giá **backup độc lập dùng key khác hoặc nguồn dữ liệu khác**; không hứa rằng khôi phục từ snapshot cũ sẽ thành công.
- Tổng hợp nguyên nhân, điều chỉnh quyền quản trị, alert và phê duyệt thay đổi.

## 11. Bài thực hành: Spring Boot trên ECS với data disk mã hóa

### 11.1. Đề bài và ranh giới an toàn

Một hệ thống **learning-report** trên ECS cần lưu các file CSV tạm của báo cáo trước khi đưa kết quả lên OSS. Dữ liệu có thể chứa thông tin học viên, do đó cloud disk cần encryption at rest.

Môi trường thực hành:

- Một ECS Linux **thử nghiệm**, không có dữ liệu production.
- Một **data disk ESSD mới**, ví dụ 40–80 GiB tùy giới hạn region/quota.
- Một **service key** hoặc **CMK test** đã được phê duyệt.
- VPC/vSwitch, Security Group và IAM tối thiểu.
- Spring Boot app có thể ghi một file test vào mount point.
- Một RAM instance role chỉ được cấp quyền OSS phù hợp nếu bài tập có bước upload object.
- Cloud Config hoặc quy trình truy vấn disk metadata để xác nhận Encrypted.

**Không dùng các lệnh format, delete, detach hay disable key trên tài nguyên ngoài môi trường thử nghiệm.**

### 11.2. Kiến trúc

~~~mermaid
flowchart LR
    USER["Người kiểm thử"] -->|"HTTPS qua LB / đường được phép"| APP["Spring Boot trên ECS"]
    subgraph STORAGE["ECS block storage"]
       APP --> FS["Filesystem /data/reports"]
       FS --> DISK["Encrypted ESSD data disk"]
       DISK -. "Encrypted DK metadata" .-> KMS["KMS service key hoặc CMK"]
    end
    APP -->|"STS từ instance role"| OSS["OSS reports/*"]
    AUDIT["Cloud Config / ActionTrail / Metrics"] -. "Đánh giá và audit" .-> DISK
    AUDIT -. "Key operations" .-> KMS
~~~

**Lưu ý:** role của ứng dụng đọc/ghi OSS độc lập với **AliyunECSDiskEncryptDefaultRole** của ECS dùng CMK để mã hóa disk.

### 11.3. Quy trình từng bước

**Bước 1 — Chuẩn bị KMS và quyền.** Nếu chỉ cần yêu cầu encryption at rest, dùng service key. Nếu cần kiểm soát lifecycle, tạo CMK test hợp lệ tại cùng region theo điều kiện sản phẩm, chỉ định owner và ủy quyền ECS service role khi console yêu cầu.

**Bước 2 — Tạo data disk.** Mở ECS console → Disks → Create Disk. Chọn đúng region/zone, loại ESSD hỗ trợ và bật Encryption. Chọn key đã được phê duyệt, tạo disk.

**Bước 3 — Xác minh metadata trước khi dùng.** Kiểm tra chi tiết disk cho trạng thái Encrypted và key ID/alias. Ghi lại disk ID (không lưu khóa mật mã rõ trong tài liệu).

**Bước 4 — Gắn vào ECS test.** Gắn disk với instance tương thích. Trên Linux dùng lệnh read-only **lsblk** và **blkid** để nhận diện device. Chỉ format filesystem nếu chắc chắn đây là disk mới trống, theo runbook quản trị hệ điều hành riêng.

**Bước 5 — Mount và ghi test.** Tạo mount point an toàn, cấp quyền hệ điều hành cho process Spring Boot và cho ứng dụng ghi file dữ liệu giả. Không nhầm encryption của cloud disk với quyền đọc/ghi Linux.

**Bước 6 — Kiểm tra ứng dụng.** Đọc lại file, tính checksum và restart Spring Boot để xác nhận dữ liệu còn đúng. Dùng TLS và auth nếu bài lab có endpoint HTTP.

**Bước 7 — Tạo snapshot.** Tạm dừng ghi hoặc tạo snapshot nhất quán theo khả năng ứng dụng. Xác minh snapshot kế thừa Encryption và key.

**Bước 8 — Thử phục hồi.** Tạo **disk thử nghiệm thứ hai từ encrypted snapshot**, gắn vào một máy test và kiểm tra file/checksum. Tránh gắn đồng thời cùng filesystem theo cơ chế có thể làm hỏng dữ liệu.

**Bước 9 — Kiểm tra quyền.** RAM user có quyền tạo disk mã hóa nhưng không được tạo disk không mã hóa khi guardrail có hiệu lực; user vận hành không được disable/delete CMK.

**Bước 10 — Thu dọn.** Sau khi sao lưu log/bằng chứng bài lab và kiểm tra phụ thuộc, hủy disk/snapshot test theo quy trình. **Không xóa CMK test trước khi xác nhận không còn tài nguyên cần giải mã**.

### 11.4. Bảng kiểm thử

| Bài kiểm tra | Thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| Disk mới có encryption | Xem ECS disk metadata | Encrypted = true; key đúng |
| Guest OS hoạt động bình thường | Đọc/ghi file thử nghiệm | File và checksum đúng |
| Snapshot kế thừa encryption | Tạo snapshot từ encrypted disk | Snapshot encrypted và khôi phục được |
| Restore từ snapshot | Tạo disk khác, mount trên ECS test | Đọc lại file thành công |
| RAM guardrail | Tạo disk không mã hóa bằng RAM user bị hạn chế | Bị từ chối |
| Tách nhiệm vụ | Application role thử kms:DisableKey | Bị từ chối |
| KMS key availability | Xác minh key status qua KMS metadata | Key Enabled/usable theo thiết kế |
| Audit | Tạo disk, thay quyền, yêu cầu KMS phù hợp | Có dấu vết theo log được bật |
| Spring Boot → OSS | Dùng instance role với quyền OSS được cấp | Upload/đọc object test thành công |
| DR readiness | Thử restore snapshot/copy với key tại region phù hợp | Hoàn tất nếu đủ quyền và hỗ trợ |

Không bao gồm bài test **disable CMK thật** trong kịch bản học cơ bản; cách thử đó có thể gây lỗi I/O và mất dữ liệu ngay cả khi người thực hiện có ý định “bật lại sau”.

### 11.5. Hồ sơ kết quả thực hành

~~~yaml
labResult:
  project: "learning-report-test"
  disk:
    diskId: "d-example-only"
    category: "ESSD-supported"
    encrypted: true
    keyType: "service-key-or-cmk"
    keyIdRecordedSecurely: true
  roleSeparation:
    ecsKmsServiceRole: "authorized-if-cmk"
    springBootInstanceRole: "oss-scoped-only"
  verified:
    - "filesystem-write-and-read"
    - "encrypted-snapshot-metadata"
    - "restore-from-snapshot"
    - "unauthorized-create-disk-denied"
    - "kms-key-admin-denied-for-app"
  cleanup:
    backupChecked: true
    keyDependenciesChecked: true
~~~

Hồ sơ này chỉ là mẫu báo cáo, **không phải tệp cấu hình thực thi**, và không chứa dữ liệu học viên hay secret thật.

## 12. Xử lý sự cố mã hóa và quyền sử dụng khóa

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| Không thấy tùy chọn Encryption | Disk category/instance type/region không hỗ trợ | Kiểm tra tính năng theo ECS family, ESSD, region |
| Không chọn được CMK | Sai region, CMK không đúng trạng thái/thuật toán, chưa có quyền | KMS key state, key type, role authorization |
| Tạo disk với CMK báo lỗi quyền | AliyunECSDiskEncryptDefaultRole chưa được ủy quyền hoặc policy không đủ | ECS console Authorize, RAM role và KMS access |
| RAM user không tạo được disk | Guardrail Deny tạo unencrypted disk, thiếu quyền ECS | Xem RAM policy và condition key |
| Linux không thấy data disk mới | Chưa attach, nhầm zone, OS chưa refresh thiết bị | ECS disk state, ENI/instance, lsblk |
| Disk có trên Linux nhưng chưa mount | Chưa partition/format hoặc fstab chưa đúng | Chỉ kiểm tra read-only trước khi chỉnh sửa |
| Snapshot không khôi phục được | CMK bị disable/xóa, thiếu quyền, snapshot/copy chưa sẵn sàng | Key state, IAM, status snapshot |
| ECS system disk không boot | Key không dùng được, cấu hình image/disk, lỗi OS | KMS & ECS audit, console, backup/DR |
| Copy snapshot liên vùng thất bại | Region/key/permission không phù hợp, phí/quota, trạng thái snapshot | Copy requirements, KMS region, billing |
| Tạo disk từ snapshot có key lạ | Quy tắc kế thừa hoặc re-key khi tạo/copy | Disk encryption details và snapshot origin |
| Spring Boot đọc file bị Permission denied | OS file ownership/mount permission | Linux UID/GID, mode, không nhầm với KMS |
| Spring Boot gọi OSS AccessDenied | RAM instance role/bucket policy thiếu quyền | STS principal, oss Action/Resource |
| Cloud Config báo non-compliant | Disk hiện có chưa mã hóa | Lập kế hoạch migrate, không bật mã hóa trực tiếp |
| Phí KMS/snapshot cao | CMK/KMS instance hoặc copy/re-key tạo full copy | Billing KMS, copy snapshot, retention |

### 12.1. Trình tự chẩn đoán

1. **Xác định tài nguyên:** ECS instance ID, disk ID, snapshot/image ID, region, account, CMK ID.
2. **Kiểm tra cấu hình:** disk có Encrypted không, key nào, key status và loại KMS instance.
3. **Kiểm tra quyền:** RAM user/operator, ECS service role, share role và key access theo từng thao tác.
4. **Kiểm tra trạng thái:** disk Available/In Use, ECS Running/Stopped, snapshot Available.
5. **Tách lỗi KMS khỏi lỗi hệ điều hành:** key/ciphertext issue khác với ext4/xfs mount hoặc Linux permission.
6. **Thu thập audit:** Cloud Config, ActionTrail và log được cấu hình; lọc dữ liệu nhạy cảm.
7. **Không thực hiện thao tác phá hủy để thử lỗi:** tránh format, xóa snapshot hoặc disable/delete key.
8. **Khôi phục qua bản sao đã kiểm thử** nếu cần, ghi lại tác động và cập nhật runbook.

## 13. Giám sát, tuân thủ và chi phí

### 13.1. Những gì cần quan sát

| Lớp | Tín hiệu | Nguồn gợi ý |
| --- | --- | --- |
| ECS cloud disk | Encrypted flag, key ID, disk type, attach state | ECS console/API |
| Compliance | System/data disk encrypted hay không | Cloud Config |
| Key management | Enabled/Disabled, thay đổi policy, lifecycle actions | KMS console và audit được bật |
| Identity | Ai tạo disk, ai đổi quyền key, ai chia sẻ snapshot | RAM và ActionTrail |
| Availability | ECS boot success, disk I/O errors, restart thất bại | CloudMonitor, ECS/OS logs |
| Backup | Snapshot success, copy/restore state, retention | ECS Snapshots và báo cáo DR |
| Billing | Disk, KMS instance, KMS operations, snapshot copy, cross-region traffic | Billing/Cost Center |

Một alert nên chỉ rõ **key ID, owner và danh sách tài nguyên liên quan**, không chỉ ghi “KMS error”. Khi key phục vụ nhiều ứng dụng, thay đổi trạng thái của nó là sự kiện có tác động rộng.

### 13.2. Chi phí cần phân biệt

Theo tài liệu ECS tháng 10/2026:

- **Disk encryption** không có phụ phí riêng so với billing disk cùng loại/dung lượng.
- **ECS service key** dùng cho mã hóa disk không cần phí key riêng.
- **CMK/KMS instance và các tính năng KMS được tính phí theo dịch vụ/gói** có thể phát sinh chi phí tùy phương án quản lý khóa.
- **Snapshot storage** được tính phí; **snapshot copy**, nhất là **cross-region** hoặc đổi KMS key, có thể phát sinh full copy, KMS charges và data transfer.
- **Việc chuyển disk cũ thành disk mã hóa** có thể cần tạo disk/snapshot song song, tăng chi phí tạm thời trong giai đoạn migration.

Mẫu dự toán:

~~~text
Total monthly cost
  = ECS instance + encrypted disk capacity/IO performance
  + CMK / KMS instance or operations (nếu dùng)
  + snapshot storage and retention
  + snapshot copy / cross-region data transfer
  + temporary disks used for migration
  + logging/monitoring/audit
~~~

Không lấy dòng “Key fees are free” của hướng dẫn service-key ECS để suy ra **mọi CMK, KMS instance và snapshot copy đều miễn phí**. Kiểm tra biểu phí hiện hành tại region, gói và phương thức billing của tài khoản.

### 13.3. Chính sách vận hành gợi ý

- Bật default encryption trong các tài khoản/region có khả năng hỗ trợ theo chính sách tổ chức.
- Có RAM guardrail ngăn tạo disk không mã hóa và kiểm tra Cloud Config định kỳ.
- Tách quyền **KMS key administrator** khỏi quyền **ECS operator** và application role.
- Theo dõi key không rõ owner, key sắp hết nhu cầu và tài nguyên vẫn phụ thuộc key cũ.
- Rà soát quyền chia sẻ image/snapshot, đặc biệt giữa các tài khoản.
- Diễn tập khôi phục từ encrypted snapshot với key có thể sử dụng được.
- Thiết kế retention/backup giữ bản độc lập theo yêu cầu RPO/RTO.
- Giữ log audit về thay đổi key policy, disable, deletion scheduling và resource sharing theo quy định.
- Lập kế hoạch migration trước khi phát hiện non-compliance trên hệ thống đang chạy.

## 14. Những hiểu nhầm thường gặp

**“Mã hóa disk thì hacker có quyền root cũng không đọc được file.”** Sai. Disk encryption minh bạch với guest OS; dữ liệu hợp lệ được giải mã cho tiến trình trong máy.

**“CMK và data key là một.”** Sai. Data key mã hóa block; KMS key bảo vệ data key theo envelope encryption.

**“Chỉ cần gắn RAM instance role có kms:Decrypt là cloud disk được mã hóa.”** Sai. Mã hóa phải bật khi tạo disk; ECS dùng tích hợp service-role riêng cho CMK.

**“Bật mã hóa trực tiếp trên mọi disk cũ không cần thay.”** Sai. Tài liệu ECS yêu cầu snapshot/image copy rồi tạo disk/instance thay thế.

**“Snapshot của encrypted disk là plaintext.”** Sai. Snapshot kế thừa trạng thái encrypted.

**“Key rotation và thay CMK của mọi disk đang chạy là cùng thao tác.”** Sai. Rotation trong KMS không tự re-encrypt toàn bộ mọi disk/snapshot gắn key cũ thành key ID mới.

**“Có snapshot thì có thể xóa CMK.”** Sai. Snapshot encrypted cũng cần key hợp lệ khi giải mã.

**“Disable key chỉ chặn lần tạo disk mới.”** Sai. Nó có thể khiến data disk/system disk đã tồn tại không hoạt động hoặc không phục hồi được.

**“Service key có cùng quyền lifecycle như CMK.”** Sai. Service key được Alibaba Cloud quản lý, không phải khóa khách hàng có thể tùy ý vô hiệu hóa/xóa.

**“Chỉ có cloud disk encryption là đủ cho đường truyền HTTPS.”** Sai. Kênh kết nối giữa các dịch vụ và ứng dụng cần cơ chế bảo vệ riêng.

**“Cloud Config sẽ tự mã hóa disk cũ.”** Sai. Rule kiểm tra compliance; việc chuyển đổi cần kế hoạch riêng.

**“Tạo encrypted snapshot ở region A là tự động DR ở region B.”** Sai. Phải copy/khôi phục tài nguyên và kiểm tra quyền KMS ở vùng đích.

**“Mã hóa miễn phí nghĩa là không có bất kỳ phí KMS hay backup nào.”** Sai. Service key và disk-encryption fee khác với chi phí CMK/KMS instance, snapshot copy và data transfer.

## 15. Checklist triển khai và câu hỏi ôn tập

### 15.1. Checklist

- [ ] Đã phân loại dữ liệu trên system disk, data disk, local disk và object storage.
- [ ] Đã xác nhận disk category, ECS family, region và KMS key type hỗ trợ mã hóa.
- [ ] Đã xác định chọn ECS service key hay CMK theo yêu cầu quản trị/tuân thủ.
- [ ] Đã bật Encryption khi tạo disk; xác nhận Encrypted flag và key association sau tạo.
- [ ] Với CMK, đã hoàn thành ủy quyền ECS service role và kiểm tra key Enabled.
- [ ] Đã tách quyền ECS operator, KMS admin, audit và RAM instance role của ứng dụng.
- [ ] Đã cấu hình RAM guardrail Deny tạo disk không mã hóa nếu chính sách yêu cầu.
- [ ] Cloud Config đánh giá cả system disk và data disk, có owner cho non-compliance.
- [ ] Không có lệnh format hoặc chuyển disk gây mất dữ liệu trên tài nguyên thật.
- [ ] Khi migrate disk cũ, đã thử encrypted snapshot/image copy và restore.
- [ ] Snapshot từ encrypted disk được kiểm tra mã hóa và key ở bản sao.
- [ ] Nếu share encrypted image/snapshot, đã giới hạn account và quyền key tương ứng.
- [ ] Có bản kiểm kê disk, snapshot, image, autoscaling template và DR còn dùng từng CMK.
- [ ] Không disable/delete key đang có tài nguyên cần giải mã.
- [ ] Đã có quy trình phê duyệt hai lớp cho thao tác KMS key lifecycle nhạy cảm.
- [ ] Có audit cảnh báo key policy/status, ECS disk creation và cross-account sharing.
- [ ] Có kiểm thử phục hồi từ encrypted snapshot với quyền key thực tế.
- [ ] Có dự toán chi phí disk, KMS/CMK, snapshots, cross-region copy và migration.
- [ ] Đã bảo vệ OS file permissions, credential ứng dụng, TLS và backend, không chỉ encryption at rest.

### 15.2. Câu hỏi tự đánh giá

1. Envelope encryption gồm những loại khóa nào? Data key và KMS key khác nhau về nhiệm vụ ra sao?
2. Mã hóa cloud disk có ngăn được một tiến trình root trong ECS đang chạy đọc file không? Vì sao?
3. Khi nào nên chọn service key, khi nào cần CMK?
4. RAM role **AliyunECSDiskEncryptDefaultRole** có khác RAM instance role cho Spring Boot không?
5. Vì sao ECS operator không nên mặc định có quyền kms:DisableKey hoặc xóa key?
6. Có thể bật Encrypted trực tiếp trên data disk không mã hóa đang dùng không?
7. Để chuyển data disk cũ sang CMK mới, quy trình snapshot nào cần thực hiện?
8. Snapshot tạo từ encrypted disk có cần KMS key khi restore không?
9. Key alias đổi mục tiêu có tự làm mọi bản mã cũ sử dụng key mới không?
10. Khi chia sẻ encrypted snapshot sang account khác, ngoài quyền ECS còn phải quan tâm quyền nào?
11. Guardrail RAM nào giúp chặn tạo disk không mã hóa? Nó có tự sửa disk cũ không?
12. Cloud Config rule nào kiểm tra cả system disk và data disk?
13. Điều gì có thể xảy ra khi CMK của system disk bị disable?
14. Vì sao chỉ có backup encrypted snapshot nhưng không có key hợp lệ vẫn không đủ bảo đảm DR?
15. Những chi phí bổ sung nào cần xét khi re-key snapshot liên vùng?

**Gợi ý:** (1) DK mã hóa dữ liệu, KMS key mã hóa/bảo vệ DK. (2) Không; guest OS vẫn nhận dữ liệu đã giải mã khi truy cập hợp lệ. (3) Service key cho nhu cầu cơ bản, CMK khi cần lifecycle/quyền/kiểm toán riêng. (4) Có; role hệ thống cho ECS–KMS khác với role workload gọi OSS. (5) Một lỗi key có thể làm nhiều disk/snapshot không thể giải mã. (6) Không; cần bản encrypted copy và disk mới. (7) Snapshot → Copy and Encrypt → disk mới → test/cutover. (8) Có. (9) Không. (10) KMS key permissions/trust role của account nhận. (11) Điều kiện ecs:IsDiskEncrypted và tương ứng system disk; không sửa tài nguyên cũ. (12) ecs-disk-all-encrypted-by-kms. (13) Boot/I/O có thể lỗi; cần quy trình sự cố. (14) Khôi phục cần cả dữ liệu và khả năng giải mã. (15) Snapshot storage, full copy, KMS và data transfer.

## 16. Tài liệu Alibaba Cloud tham khảo

Những khả năng, hạn chế và biểu phí có thể thay đổi theo region và phiên bản. Các tài liệu chính thức được sử dụng để xây dựng bài học:

- [ECS: Disk Encryption](https://www.alibabacloud.com/help/en/ecs/user-guide/encryption-overview) — envelope encryption, loại key, disk lifecycle và chuyển đổi disk cũ (cập nhật 23/10/2026).
- [ECS: Grant encryption permissions for ECS resources](https://www.alibabacloud.com/help/en/ecs/user-guide/encryption-related-permissions) — service key, AliyunECSDiskEncryptDefaultRole và chia sẻ encrypted resources (cập nhật 17/08/2026).
- [ECS: Use encrypted disks](https://www.alibabacloud.com/help/en/ecs/user-guide/use-encrypted-cloud-disks) — lựa chọn cloud disk encryption và CMK.
- [ECS: Encrypt ECS data](https://www.alibabacloud.com/help/en/ecs/user-guide/encrypt-data-stored-on-ecs-resources) — system disk, data disk, snapshot, image và các giới hạn.
- [ECS: Copy a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/copy-a-snapshot) — Copy and Encrypt, đổi KMS key, cross-region và chi phí (cập nhật 23/10/2026).
- [ECS: Enforce disk encryption with a custom RAM policy](https://www.alibabacloud.com/help/en/ecs/user-guide/prohibit-ram-users-from-creating-unencrypted-cloud-disks) — policy Deny dựa trên ecs:IsDiskEncrypted.
- [Cloud Config: KMS encryption is enabled for ECS disks](https://www.alibabacloud.com/help/en/cloud-config/latest/enable-kms-encryption-for-ecs-disks) — rule kiểm tra system và data disk, không có automatic remediation.
- [KMS: Cloud services integrated with KMS](https://www.alibabacloud.com/help/en/kms/key-management-service/alibaba-cloud-services-that-can-be-integrated-with-kms) — mô hình tích hợp ECS và KMS.
- [KMS: Manage a key alias](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-a-key-alias) — alias là tài nguyên trỏ đến key, không tự thay ciphertext.
- [RAM documentation](https://www.alibabacloud.com/help/en/ram/) — quản lý danh tính, quyền truy cập và kiểm toán.

**Mã hóa cloud disk chỉ đáng tin cậy khi dữ liệu và khóa được quản lý xuyên suốt vòng đời.** Hệ thống ECS an toàn cần bật encryption đúng từ lúc tạo disk, ủy quyền ECS–KMS ở phạm vi cần thiết, tách quyền quản trị khỏi quyền sử dụng, kiểm thử snapshot/restore, quản lý key lifecycle có phê duyệt và theo dõi chi phí lẫn khả năng khôi phục. Khi đó, ứng dụng Spring Boot và các dịch vụ học tập trên Alibaba Cloud có thể mở rộng mà vẫn bảo vệ dữ liệu lưu trữ một cách có kiểm chứng.
