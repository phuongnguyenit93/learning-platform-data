# Bucket policy, ACL và ngăn truy cập công khai ngoài ý muốn trong Alibaba Cloud OSS

**Object Storage Service (OSS)** là dịch vụ lưu object theo mô hình **bucket → object key**, phù hợp cho hình ảnh, hợp đồng, file upload, log, backup, artifact và dữ liệu ứng dụng. Vấn đề bảo mật phổ biến không nằm ở việc tạo bucket, mà ở một cấu hình tưởng vô hại: bucket để **private** nhưng một object bị đặt **public-read**, hoặc bucket policy vô tình cho **Principal = "*"** đọc tất cả object. Chỉ một thay đổi nhỏ có thể làm lộ dữ liệu cho bất kỳ ai có URL và gây tăng phí lưu lượng Internet.

Bài thuộc chương **Object Storage Service** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Người học thực hành phân quyền truy cập OSS cho ứng dụng ECS/ACK/Function Compute, API Spring Boot, tích hợp upload/download với đối tác và kho dữ liệu an toàn, có khả năng giám sát, khôi phục và kiểm soát chi phí.

> **Nguyên tắc xuất phát:** dữ liệu OSS phải **private by default**. Dùng **RAM role, bucket policy theo danh tính cụ thể, STS hoặc presigned URL** để chia sẻ có điều kiện. Với dữ liệu không cần công khai, bật **Block Public Access** ở cấp account hoặc bucket. Các tên bucket, UID, IP, VPC và policy trong bài là ví dụ minh họa; không dán nguyên xi lên production.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **Bucket ACL, Object ACL, Bucket Policy, RAM Policy, Resource Directory Control Policy, Access Point Policy** và **Block Public Access**.
2. Phân biệt ba mức ACL **private**, **public-read**, **public-read-write**, cùng giá trị **default** của Object ACL.
3. Đọc được một Bucket Policy JSON với **Version, Statement, Effect, Action, Principal, Resource, Condition**, xác định đúng bucket-level hoặc object-level resource.
4. Giải thích nguyên tắc **explicit deny**, **implicit deny** và những tình huống dù Bucket ACL private vẫn có thể bị truy cập công khai.
5. Bật và kiểm chứng **Block Public Access** ở cấp account/bucket; phân tích hậu quả khi tắt cờ bảo vệ mà chưa xóa public permissions cũ.
6. Thiết kế luồng upload/download riêng tư bằng **RAM role + STS** hoặc **presigned URL thời hạn ngắn** thay cho public bucket.
7. Kiểm thử theo ma trận **anonymous / owner / application role / partner**, xây dựng checklist giám sát và quy trình ứng phó lộ dữ liệu.

## 2. Bức tranh tổng thể: quyền OSS có nhiều lớp

Một yêu cầu truy cập OSS có thể là:

- **Signed request:** request có chữ ký tạo bằng credentials của RAM user/role/STS hoặc thông qua presigned URL.
- **Anonymous request:** request không có chữ ký, ví dụ người dùng lấy link object public rồi mở trực tiếp.

OSS xét các cơ chế kiểm soát áp dụng cho request, gồm ACL, Bucket Policy, RAM Policy, policy của Resource Directory và Access Point nếu đi qua access point. **Block Public Access** là một lớp chặn quyền công khai. Không thể suy ra quyền cuối cùng chỉ bằng cách nhìn một cấu hình duy nhất.

~~~mermaid
flowchart TD
    REQ["Yêu cầu tới OSS"] --> TYPE{"Signed hay Anonymous?"}
    TYPE -->|Signed| SIGN["Kiểm tra chữ ký, danh tính, STS/session"]
    TYPE -->|Anonymous| ANON["Không có danh tính ký request"]
    SIGN --> CONTROL["Đánh giá control policy / RAM / bucket / ACL / AP policy nếu có"]
    ANON --> CONTROL
    CONTROL --> DENY{"Có Explicit Deny phù hợp?"}
    DENY -->|Có| REJECT["403 AccessDenied"]
    DENY -->|Không| PUBLIC{"Quyền truy cập là public?"}
    PUBLIC -->|Có| BPA{"Block Public Access đang bật?"}
    BPA -->|Có| REJECT
    BPA -->|Không| ALLOW["Allow nếu có quyền hợp lệ"]
    PUBLIC -->|Không| AUTH{"Có quyền Allow hợp lệ?"}
    AUTH -->|Có| ALLOW
    AUTH -->|Không| REJECT
~~~

Sơ đồ chỉ thể hiện **tư duy kiểm tra**, không thay thế toàn bộ thuật toán đánh giá policy của Alibaba Cloud. Trong một số cấu hình có permission boundary/control policy hoặc access point policy, **Allow từ một nơi chưa đủ** nếu lớp ranh giới khác không cho phép. Hãy dùng tài liệu **OSS authorization process** khi điều tra trường hợp quyền phức tạp.

### 2.1 So sánh nhanh các công cụ

| Cơ chế | Được gắn vào đâu? | Làm được gì? | Giới hạn chính |
| --- | --- | --- | --- |
| **Bucket ACL** | Bucket | Chọn private/public-read/public-read-write làm mức mặc định | Không chọn từng RAM user, IP hay prefix |
| **Object ACL** | Một object hoặc object version | Chọn private/public-read/public-read-write/default cho object | Có thể vô tình làm public một object của bucket private |
| **Bucket Policy** | Bucket | Cho phép/từ chối Principal + Action + Resource + Condition | JSON sai/mở quá rộng có thể lộ toàn bucket |
| **RAM Policy** | RAM user/group/role | Quy định identity có thể gọi API nào lên tài nguyên nào | Không thay thế chính sách bảo vệ dữ liệu ở bucket |
| **Resource Directory Control Policy** | Folder/member account | Đặt giới hạn quyền ở cấp tổ chức | Không tự cấp quyền truy cập dữ liệu |
| **Access Point Policy** | OSS Access Point | Chính sách riêng cho từng endpoint ứng dụng/đội | Phải xét thêm bucket/RAM policy; không thay thế mọi đường bucket endpoint |
| **Block Public Access** | Account, bucket, access point, Object FC access point | Chặn quyền truy cập **anonymous/public** từ ACL/policy | **Không chặn mọi signed request** có quyền hợp lệ |

**Kết luận:** dùng ACL để đặt private, RAM/Bucket Policy để cấp quyền theo danh tính, Block Public Access để phòng cấu hình public ngoài ý muốn. Với quy mô nhiều account, bổ sung kiểm soát tập trung và đánh giá quyền định kỳ.

## 3. ACL: ba mức quyền và một giá trị kế thừa

### 3.1 Bucket ACL

Bucket ACL có ba giá trị:

| Giá trị | Ai đọc được object theo ACL? | Ai ghi được? | Rủi ro |
| --- | --- | --- | --- |
| **private** (mặc định) | Chủ sở hữu và principal được cấp quyền hợp lệ | Chủ sở hữu và principal được cấp quyền | **Nên dùng** |
| **public-read** | Bất kỳ ai, kể cả anonymous | Chủ sở hữu và principal được cấp quyền ghi | Lộ dữ liệu, tải nội dung không kiểm soát, chi phí outbound |
| **public-read-write** | Bất kỳ ai | Bất kỳ ai | **Rủi ro cực cao:** sửa, ghi đè, chèn nội dung, tiêu tốn dung lượng/chi phí |

**Public-read-write không chỉ nguy hiểm vì người ngoài có thể tải file.** Họ có thể ghi/chèn/ghi đè dữ liệu trong phạm vi hành vi ACL cho phép, làm sai nội dung được phục vụ và tăng hóa đơn lưu trữ/traffic. **Không dùng public-read-write cho production**.

Bucket mới tạo trong OSS Console đặt **private** và bật **Block Public Access** mặc định. Từ 13/10/2025, Alibaba Cloud cũng bắt đầu triển khai dần việc mặc định bật Block Public Access cho bucket tạo bằng API/SDK/ossutil tại các region. **Dù có mặc định an toàn, automation vẫn phải đọc và xác minh trạng thái thực tế** vì thời điểm áp dụng và bucket cũ có thể khác nhau.

### 3.2 Object ACL có thể ghi đè Bucket ACL

Object ACL có thêm giá trị **default**:

- **default:** object kế thừa ACL bucket.
- **private:** object chỉ cho chủ sở hữu và người đã được ủy quyền.
- **public-read:** object cho anonymous đọc.
- **public-read-write:** object cho anonymous đọc/ghi, cần tránh.

**Object ACL có ưu tiên cao hơn Bucket ACL** đối với quyền ACL của chính object đó. Vì vậy:

| Bucket ACL | Object ACL | Block Public Access | Kết quả đối với anonymous |
| --- | --- | --- | --- |
| private | default | OFF | Bị từ chối nếu không có Bucket Policy Allow public khác |
| private | public-read | OFF | **Có thể đọc object** dù bucket private |
| public-read | private | OFF | Object private theo ACL; vẫn kiểm tra Bucket Policy |
| public-read | default | OFF | **Có thể đọc object** |
| private | public-read | ON | **Bị chặn** do Block Public Access |
| public-read-write | default | ON | **Bị chặn public**, nhưng vẫn phải xử lý ACL nguy hiểm tồn tại |

Các ô trên chỉ xét **ACL + Block Public Access**, chưa xét Bucket Policy, RAM và control policy; một **explicit Deny** có thể thay đổi kết quả. **Không xem Bucket ACL private là bằng chứng toàn bucket không thể bị public** nếu các object ACL hoặc policy chưa được kiểm toán.

### 3.3 Ai có quyền chỉnh ACL?

Quyền quản lý ACL là hành động OSS riêng, ví dụ **oss:GetBucketAcl**, **oss:PutBucketAcl**, **oss:GetObjectAcl**, **oss:PutObjectAcl**. Một ứng dụng chỉ cần upload/download **không nên được cấp PutBucketAcl/PutObjectAcl**, bởi nó có thể đổi độ công khai của dữ liệu.

Khi upload, API/SDK có thể cho phép đặt ACL bằng header; một lỗi mã nguồn hoặc thư viện đặt **public-read** mặc định có thể phơi bày cả object mới. Cách phòng thủ là **Block Public Access** cộng với việc giới hạn action và kiểm thử upload.

## 4. Bucket Policy: nguyên tắc và cú pháp

**Bucket Policy** là policy **resource-based** gắn với bucket. Một statement quy định **ai (Principal)** được **làm gì (Action)** trên **tài nguyên nào (Resource)** với **điều kiện nào (Condition)**.

| Field | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Version** | Phiên bản schema của OSS policy, cố định **"1"** | "1" |
| **Statement** | Danh sách rule | Một hoặc nhiều JSON objects |
| **Sid** | Tên rule dễ nhận biết, tùy chọn | AllowPartnerReadPrefix |
| **Effect** | Kết quả Allow hoặc Deny | Allow |
| **Principal** | UID/account/role/các principal hợp lệ | UID đối tác cụ thể thay vì "*" |
| **Action** | Các thao tác OSS cho phép hoặc chặn | oss:GetObject |
| **Resource** | ARN-style resource cho bucket hoặc object/prefix | acs:oss:*:UID:bucket-name/path/* |
| **Condition** | Điều kiện IP/VPC/HTTPS/prefix/time... | acs:SourceVpc hoặc oss:Prefix |

**Lưu ý khác nhau về Resource:**

~~~text
Bucket-level resource:
  acs:oss:*:<bucket-owner-uid>:orders-private-demo

Object-level resources:
  acs:oss:*:<bucket-owner-uid>:orders-private-demo/*
  acs:oss:*:<bucket-owner-uid>:orders-private-demo/exports/*

GetObject/PutObject -> thường yêu cầu object-level resource
ListObjects         -> thường yêu cầu bucket-level resource
~~~

Các dấu ngoặc nhọn ở đây là **placeholder**, không phải UID thực. Quyền liệt kê bucket và quyền tải một object cụ thể là **hai action khác nhau**; người dùng có thể tải object biết tên mà không có quyền ListObjects.

### 4.1 Ví dụ: cho một principal cố định đọc prefix báo cáo

Ví dụ sau giả định bucket **orders-private-demo** thuộc UID giả định **1234567890123456** và principal có UID giả định **2234567890123456**. Chỉ cấp **GetObject** với prefix **reports/partner-a/**.

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Sid": "AllowPartnerReadSpecificPrefix",
      "Effect": "Allow",
      "Principal": [
        "2234567890123456"
      ],
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:1234567890123456:orders-private-demo/reports/partner-a/*"
      ]
    }
  ]
}
~~~

**Tác dụng dự kiến:** principal được chỉ định có thể đọc các object khớp prefix sau khi đáp ứng các lớp kiểm soát truy cập áp dụng; **không tự được quyền PutObject, DeleteObject hoặc ListObjects**. Đây là **policy minh họa**, cần thay UID/principal bằng giá trị thực theo OSS console/API và rà soát cả RAM/control policy ở hai account trước khi dùng.

Một UID cấp account có thể rộng hơn một RAM role cụ thể. Khi cần giới hạn cho đúng ứng dụng/đối tác, dùng **RAM role/STS session** và chính sách tin cậy, hoặc cách chỉ rõ principal được Alibaba Cloud hỗ trợ thay vì cấp quyền cho toàn bộ account không cần thiết.

### 4.2 Nếu muốn chỉ liệt kê đúng prefix

Thao tác **oss:ListObjects** là bucket-level, còn đường prefix được kiểm soát qua Condition **oss:Prefix**. Ví dụ thêm statement riêng:

~~~json
{
  "Sid": "AllowListOnlyReportsPrefix",
  "Effect": "Allow",
  "Principal": [
    "2234567890123456"
  ],
  "Action": [
    "oss:ListObjects"
  ],
  "Resource": [
    "acs:oss:*:1234567890123456:orders-private-demo"
  ],
  "Condition": {
    "StringLike": {
      "oss:Prefix": [
        "reports/partner-a/*"
      ]
    }
  }
}
~~~

Đây là **một statement minh họa**, chỉ hợp lệ khi đặt **bên trong Statement array** của policy đầy đủ ở trên. Không phải tài liệu cấu hình độc lập. Kiểm tra thực tế các dạng prefix mà SDK gửi (có hoặc không dấu / cuối), tránh vô tình cho phép liệt kê rộng hơn dự tính.

### 4.3 Explicit Deny và nguyên tắc không vượt ranh giới

Ưu tiên đánh giá:

1. **Explicit Deny phù hợp:** chặn ngay, kể cả có Allow từ nơi khác.
2. **Không có Deny và có quyền Allow cần thiết:** request có thể được phép nếu các permission boundary khác cũng chấp nhận.
3. **Không có Allow:** bị từ chối theo **implicit deny**.

Ví dụ **RAM Policy Allow oss:GetObject** không vượt được **Bucket Policy Deny** đang khớp cùng request. Ngược lại, việc xóa một Allow không nhất thiết ngăn truy cập nếu còn Allow từ cơ chế khác.

**Cảnh báo quan trọng từ tài liệu Alibaba Cloud:** với Bucket Policy có **Principal "*" và Condition**, statement có thể tác động **cả bucket owner**. Một Deny viết sai có thể khóa cả chủ sở hữu khỏi dữ liệu. Trước khi thêm Deny diện rộng, tạo đường quản trị/rollback được ủy quyền, kiểm thử với principal cụ thể ở bucket lab, và không tự động áp policy vào nhiều bucket chưa kiểm chứng.

## 5. Những cấu hình gây public access ngoài ý muốn

### 5.1 Principal "*" + Allow đọc mọi object

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Sid": "UNSAFE_PUBLIC_READ_EXAMPLE",
      "Effect": "Allow",
      "Principal": "*",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:1234567890123456:orders-private-demo/*"
    }
  ]
}
~~~

**Đây là ví dụ KHÔNG AN TOÀN, chỉ để nhận diện; không áp dụng.** Khi Block Public Access tắt, policy này có thể cho phép bất kỳ người dùng Internet nào tải object. Bucket ACL private **không bảo vệ** được trước một Bucket Policy đã cấp Allow anonymous hợp lệ.

### 5.2 Nhầm hạn chế IP với hạn chế VPC

Điều kiện **acs:SourceIp** chỉ xem địa chỉ nguồn, **không tự phân biệt** IP công cộng và IP riêng từ VPC khác. Alibaba Cloud yêu cầu policy mới dùng SourceIp phải kết hợp **acs:SourceVpc** phù hợp để phân biệt đường mạng. Một công ty dùng CIDR nội bộ phổ biến như 10.0.0.0/8 không thể coi “IP nằm trong 10.0.0.0/8” là danh tính đáng tin cậy.

Tương tự, cấu hình **acs:SourceVpc = "vpc-*"** không đại diện cho **một VPC cố định**. Tài liệu Block Public Access xem wildcard này có thể là quyền public. Hãy dùng **VPC ID xác định** và **Principal được phép**, tránh wildcard theo thói quen.

### 5.3 CORS, Referer và CDN không thay thế authorization

- **CORS** điều khiển hành vi trình duyệt đối với các cross-origin requests; nó **không làm bucket private** và không chặn mọi client ngoài trình duyệt.
- **Referer-based hotlink protection** là biện pháp hạn chế sử dụng không mong muốn cho tài nguyên công khai nhưng Referer header **có thể giả mạo**; không dùng để bảo vệ tài liệu nhạy cảm.
- **CDN/WAF** có thể cache, phân phối hoặc kiểm soát request ở lớp khác; phải xác minh **origin OSS private**, quyền truy cập tới origin, cache invalidation và các URL đã chia sẻ. Bật CDN không xóa Bucket Policy công khai.
- **Tên object khó đoán** không phải bảo mật. Nếu object có thể truy cập anonymous thì URL rò qua email/log/referrer có thể dẫn đến mất dữ liệu.

## 6. Block Public Access: lớp bảo vệ chống public ACL và policy

**Block Public Access** vô hiệu hóa quyền public từ **bucket/object ACL và bucket policy**, đồng thời ngăn tạo quyền public mới trong phạm vi áp dụng. Tính năng có ở bốn tầng, thứ tự ưu tiên:

~~~text
Account > Bucket > Access Point > Object FC Access Point
~~~

Một tầng cao bật có hiệu lực chặn public ở các tầng bên dưới. Ví dụ **account-level ON** sẽ chặn public trên mọi bucket trong account, bất kể bucket-level hoặc access-point-level đang đặt gì.

### 6.1 Block Public Access KHÔNG phải gì?

- **Không phải công tắc “cấm mọi truy cập Internet”**. Một request đã ký hợp lệ từ ứng dụng hoặc presigned URL có quyền có thể vẫn thành công; để hạn chế theo mạng, cần policy/VPC conditions và kiến trúc network.
- **Không phải mã hóa dữ liệu**. Cần TLS và server-side encryption/KMS nếu yêu cầu.
- **Không phải công cụ xóa policy/ACL cũ**. Khi bật, những quyền public cũ bị **bỏ qua**, nhưng **không tự bị xóa**.
- **Không thay thế IAM least privilege**: RAM user/role được cấp quá rộng vẫn có thể đọc/xóa dữ liệu bằng signed request.

**Rủi ro nghiêm trọng:** nếu tắt Block Public Access mà **chưa xóa public-read ACL hoặc public Bucket Policy cũ**, các quyền công khai đó **có thể lập tức có hiệu lực trở lại**. Vì vậy trong incident response phải xử lý **cả cờ bảo vệ và nguyên nhân gốc**, không chỉ bật cờ rồi kết thúc.

### 6.2 Chọn cấp bảo vệ phù hợp

| Quy mô | Cấu hình khuyến nghị | Khi nào cân nhắc ngoại lệ |
| --- | --- | --- |
| Account chỉ chứa dữ liệu nội bộ | Bật **Account-level Block Public Access** | Không cần ngoại lệ public trong cùng account |
| Account có cả dữ liệu private và website public | Tách **account/bucket** theo ranh giới dữ liệu; bật BPA cho bucket riêng tư | Public cần phê duyệt và đánh giá chính sách account-level |
| Bucket chứa dữ liệu khách hàng/backup/log | Bật **Bucket-level BPA**, Bucket ACL private, object ACL private/default | Hầu như không nên mở public |
| Nhiều team dùng một bucket | Bucket private + **Access Points** với policy riêng, BPA theo ranh giới | Không dựa duy nhất vào endpoint để chặn đường truy cập bucket trực tiếp |
| Tài nguyên website public | Bucket/tầng public tách biệt, chỉ cấp public-read có giới hạn | Đánh giá CDN, origin protection, traffic billing và bảo mật |

**Quy hoạch account-level quan trọng:** Nếu bật Block Public Access ở cấp account, không thể đơn giản tắt ở một bucket nhỏ để có public; tầng account cao hơn vẫn chặn. Với nhu cầu public hợp lệ, nên thiết kế rõ vùng/tài khoản dành riêng cho nội dung công khai và có kiểm soát quản trị.

### 6.3 Bật từ OSS Console

**Cấp account:**

1. Đăng nhập OSS Console bằng danh tính có quyền phù hợp.
2. Vào **Data Service → Block Public Access**.
3. Bật tính năng, đọc xác nhận và kiểm tra không có ứng dụng public legacy bị ảnh hưởng.

**Cấp bucket:**

1. Vào **Buckets → chọn bucket**.
2. Chọn **Permission Control → Block Public Access**.
3. Bật tính năng; xác minh Bucket ACL, Object ACL và Bucket Policy đã được kiểm tra.

Tên màn hình có thể được chỉnh theo phiên bản Console. Đối với dữ liệu nhạy cảm, ưu tiên bật bảo vệ ngay khi tạo bucket.

### 6.4 Bật qua ossutil 2.0 (chỉ chạy khi đã được ủy quyền)

~~~bash
# Áp dụng ở cấp BUCKET, không thay đổi các bucket khác.
# examplebucket chỉ là placeholder; thay bằng bucket lab đã được phê duyệt.
ossutil api put-bucket-public-access-block \
  --bucket examplebucket \
  --public-access-block-configuration '{"BlockPublicAccess":"true"}'

# Chỉ khi có phê duyệt mức ACCOUNT: áp dụng bảo vệ cho toàn bộ account.
ossutil api put-public-access-block \
  --public-access-block-configuration '{"BlockPublicAccess":"true"}'
~~~

Hai lệnh trên **thay đổi cấu hình thực** và có thể ảnh hưởng website public. **Không chạy** vào account production như một bài test. Cú pháp quote có thể khác trên PowerShell/CMD; tham khảo lệnh tại tài liệu ossutil/API và kiểm tra JSON được gửi trước khi thao tác.

Quyền RAM tối thiểu cho việc bật/đọc/xóa cờ account gồm **oss:PutPublicAccessBlock**, **oss:GetPublicAccessBlock**, **oss:DeletePublicAccessBlock**; cấp bucket gồm **oss:PutBucketPublicAccessBlock**, **oss:GetBucketPublicAccessBlock**, **oss:DeleteBucketPublicAccessBlock**. Tách vai trò **người đọc trạng thái**, **người sửa Bucket Policy** và **người có thể tắt BPA** để giảm rủi ro.

## 7. Thiết kế ứng dụng private: ECS, ACK, FC, upload và download

Ví dụ hệ thống **orders-api** lưu hóa đơn PDF trong bucket **orders-private-demo** tại Singapore:

~~~mermaid
flowchart LR
  U["Người dùng đã đăng nhập"] --> API["API ECS / ACK / FC"]
  API --> AUTH["Xác thực + kiểm tra owner hóa đơn"]
  AUTH --> ROLE["RAM Role / STS"]
  ROLE --> OSS["OSS Bucket: Private + BPA ON"]
  API --> URL["Presigned URL ngắn hạn"]
  URL --> U
  U -. "HTTPS signed request đúng object" .-> OSS
  OSS --> AUDIT["OSS access logs / audit"]
~~~

**Không chuyển Bucket ACL thành public-read chỉ để browser tải PDF.** Quy trình an toàn hơn:

1. Client đăng nhập API; API kiểm tra người đó **được quyền xem đúng hóa đơn**.
2. Backend có RAM role/STS tối thiểu cấp **oss:GetObject** đúng bucket/prefix hoặc object.
3. Backend tạo **presigned URL OSS V4** cho một object, một phương thức và thời hạn ngắn; trả cho client qua HTTPS.
4. Client dùng URL trong thời hạn hiệu lực; OSS kiểm tra chữ ký và quyền tương ứng.
5. Đăng log audit **object ID, user ID nghiệp vụ, action và request ID** nhưng **không lưu toàn bộ presigned query string**.

**Presigned URL là bearer link:** ai có URL còn hiệu lực có thể sử dụng theo phương thức/tài nguyên đã ký. Không đặt TTL dài, không phát cho client chưa xác thực, không đưa URL vào tài liệu công cộng, log analytics hoặc referrer. Nếu credential ký là STS tạm thời, thời hạn URL thực tế không thể vượt thời hạn STS còn hiệu lực.

### 7.1 Upload trực tiếp từ browser mà bucket vẫn private

Lựa chọn:

- **Presigned PUT/POST** cho một object key và thao tác có giới hạn.
- **STS temporary credentials** có scope nhỏ theo bucket/prefix, thời hạn ngắn và chính sách server-side; phù hợp khi client cần nhiều thao tác upload được giới hạn.
- **Backend proxy upload** khi cần kiểm soát nội dung/trình tự chặt chẽ, nhưng sẽ tiêu thụ CPU/băng thông của API.

Đối với ảnh đại diện, nên quy hoạch prefix theo tenant/user do **server xác định**, giới hạn loại file và dung lượng, xác thực MIME thực tế, scan malware theo nhu cầu, không cho client đặt ACL public hoặc ghi đè file của người khác. CORS có thể cần cho browser upload nhưng **không được cấp quyền thay chữ ký**.

### 7.2 Vai trò của internal endpoint

Khi ECS/ACK hoặc dịch vụ được hỗ trợ nằm **cùng region** với OSS, sử dụng **OSS internal endpoint** theo tài liệu để hạn chế luồng Internet không cần thiết và tối ưu chi phí. Tuy nhiên:

- Internal endpoint **không thay thế Bucket Policy/RAM**.
- Việc một request đi qua Internet hay private network cần xác minh thực tế, nhất là khi dùng DNS, NAT, proxy hoặc ứng dụng đa vùng.
- Nếu dùng condition chặn request ngoài VPC, phải kiểm tra cả luồng quản trị, CI/CD, replication, CDN, cross-account và traffic khôi phục thảm họa trước khi áp rule.

## 8. Kiểm tra tư thế bảo mật OSS không sửa tài nguyên

Kiểm tra mỗi bucket phải gồm **ít nhất bốn câu hỏi**:

1. Bucket ACL đang **private**?
2. Có object nào đang đặt ACL **public-read/public-read-write**?
3. Bucket Policy có statement **Allow public** hoặc Deny không phù hợp?
4. Block Public Access đang bật ở **account**, **bucket** và các access point liên quan?

### 8.1 Lệnh ossutil 2.0 chỉ đọc

~~~bash
# Đọc Bucket ACL.
ossutil api get-bucket-acl --bucket examplebucket --output-format json

# Đọc trạng thái Block Public Access của bucket.
ossutil api get-bucket-public-access-block \
  --bucket examplebucket --output-format json

# OSS đánh giá bucket policy có grant public hay không.
ossutil api get-bucket-policy-status \
  --bucket examplebucket --output-format json

# Đọc bucket policy đầy đủ để review Effect/Principal/Action/Resource/Condition.
ossutil api get-bucket-policy --bucket examplebucket --output-format json

# Kiểm tra ACL của một object đã được chủ sở hữu chỉ định rõ.
ossutil api get-object-acl --bucket examplebucket \
  --key invoices/sample.pdf --output-format json
~~~

Các lệnh ở đây **không thay đổi tài nguyên**, nhưng cần role có quyền đọc thích hợp; công cụ có thể trả 403 nếu chưa được cấp quyền. Chạy đúng **region/endpoint**, thay tên bucket/key thật của lab; dùng credentials ngắn hạn và không ghi AccessKey vào lịch sử shell.

**GetBucketPolicyStatus** trả **IsPublic=true/false** theo **bucket policy**; **IsPublic=false không phải bằng chứng toàn bộ object private** nếu bucket/object ACL còn public và Block Public Access tắt. Tương tự, nếu Block Public Access bật, trạng thái **effective public access** bị chặn nhưng policy/ACL cũ vẫn cần review.

### 8.2 Kiểm chứng anonymous access

Trong bucket **lab do bạn sở hữu**, chuẩn bị một object thử không nhạy cảm và thực hiện request **không ký** từ client tách biệt:

~~~bash
# Chỉ minh họa: ví dụ yêu cầu HEAD không có chữ ký.
# Đổi URL thành URL object thử được ủy quyền trong lab.
curl -I https://examplebucket.oss-ap-southeast-1.aliyuncs.com/demo/test.txt
~~~

Khi object và policy đều private, request anonymous thường bị từ chối (**HTTP 403/AccessDenied**). **Không lấy HTTP 404 làm bằng chứng duy nhất là private**: object có thể không tồn tại, URL/endpoint sai, hoặc có chính sách ẩn sự tồn tại; hãy kết hợp kết quả signed request có quyền và trạng thái cấu hình.

**Không thử enumerate bucket của người khác**. Nếu phát hiện URL public của tổ chức, báo đội bảo mật theo quy trình thay vì tự quét dữ liệu chưa được phép.

### 8.3 Ma trận thử nghiệm quyền

| Người gọi | Get object invoice của mình | Get invoice người khác | Put object vào uploads của mình | PutBucketAcl |
| --- | --- | --- | --- | --- |
| Anonymous | Deny | Deny | Deny | Deny |
| RAM role của orders-api | Allow theo policy/logic ứng dụng | Chỉ khi role cần thật sự; business API phải chặn | Allow đúng prefix | Deny |
| STS upload của người dùng A | Không cấp nếu không cần | Deny | Allow prefix A, thời hạn ngắn | Deny |
| Partner role | Allow chỉ prefix được duyệt | Deny ngoài phạm vi | Deny nếu chỉ nhận tài liệu | Deny |
| Quản trị viên được ủy quyền | Theo nhiệm vụ và ranh giới | Theo nhiệm vụ kiểm toán | Theo nhiệm vụ | Thao tác thay ACL cần phê duyệt riêng |

**Phân biệt chính sách OSS và logic nghiệp vụ:** role ứng dụng đôi khi được phép đọc nhiều object để phục vụ nhiều user; khi đó backend **phải kiểm tra quyền của user** trước khi cấp link. Việc role có GetObject không làm cho mọi user đăng nhập đều được xem mọi hóa đơn.

## 9. Kiểm soát public access trong quy trình triển khai

### 9.1 Checklist khi tạo bucket mới

1. Chọn **region** đúng yêu cầu dữ liệu/tuân thủ.
2. Tạo bucket với **Bucket ACL private** và **Block Public Access ON**.
3. Thiết lập **encryption at rest** (SSE-OSS hoặc SSE-KMS theo yêu cầu), TLS cho truyền tải.
4. Chỉ cấp RAM role/STS tối thiểu; tránh cấp OSS FullAccess cho runtime.
5. Nếu nhiều team dùng chung, cân nhắc **Access Points** và policies theo team thay vì một Bucket Policy khổng lồ.
6. Bật **OSS access logging/real-time log**, ActionTrail và cảnh báo thay đổi policy/ACL/BPA theo dịch vụ được hỗ trợ.
7. Bật **versioning, backup/lifecycle hoặc object protection** theo độ quan trọng dữ liệu; kiểm thử restore.
8. Gắn tags cost center/owner/environment và tạo ngân sách traffic/storage/logging.

### 9.2 IaC/pipeline policy gate (pseudo-code)

~~~text
For every OSS bucket in a proposed change:
    REQUIRE bucket_acl == "private"
    REQUIRE bucket_public_access_block == true
    REJECT bucket_policy Allow with Principal "*" if not approved public workload
    REJECT object ACL public-read/public-read-write for sensitive datasets
    REQUIRE no runtime role has oss:PutBucketAcl or oss:PutObjectAcl by default
    REQUIRE resource prefixes and account IDs are known, not "*"

When policy changes:
    capture old state
    review deny/allow and owner lockout risk
    run permission matrix tests in staging
    require security approval for turning Block Public Access OFF
    record change and rollback
~~~

Đây là **pseudo-policy**, không phải mã của một linter hay Terraform rule cụ thể. Trong thực tế, công cụ CI phải tính đến quyền theo account/region/access point và những exception có phê duyệt; không nên tự động sửa mọi bucket thành private nếu có website public hợp lệ.

### 9.3 Trường hợp ngoại lệ: nội dung website public

Nếu doanh nghiệp thực sự cần phục vụ ảnh/JS/CSS công khai, hãy **tách bucket chứa tài nguyên công khai** khỏi bucket hợp đồng/backup/upload chưa kiểm duyệt. Với public bucket:

- Chỉ cấp **GetObject** trên prefix/object cần công khai, không cho Put/Delete public.
- Xem xét **CDN + origin protection**, hotlink protection và rate limiting để kiểm soát phí.
- Dùng review quyền và thử truy cập sau mỗi lần thay policy.
- Ghi rõ account-level BPA phải hỗ trợ ngoại lệ; không tắt bảo vệ toàn account đang chứa nhiều bucket nhạy cảm chỉ để công khai một thư mục.

## 10. Ứng phó khi phát hiện object hoặc bucket bị public

Giả sử hệ thống cảnh báo một object hóa đơn trả HTTP 200 khi truy vấn anonymous.

### Pha A — Xác nhận và khoanh vùng

1. Ghi **bucket name, region, object key, thời điểm và bằng chứng HTTP** ở phạm vi lab/được ủy quyền; tránh tải/lan truyền dữ liệu riêng tư.
2. Kiểm tra **Block Public Access** cấp account/bucket/access point, Bucket ACL, Object ACL và Bucket Policy.
3. Dùng **GetBucketPolicyStatus** kết hợp kiểm tra thủ công; xác định có wildcard Principal, public-read object hoặc quyền ghi public không.
4. Xem ActionTrail/access logs và việc thay đổi từ pipeline, user hay ứng dụng; xác định khoảng thời gian khả năng lộ.

### Pha B — Chặn truy cập, không làm mất bằng chứng

1. Với dữ liệu không nên public, ưu tiên **bật Block Public Access** ở phạm vi phù hợp để chặn quyền anonymous nhanh.
2. **Giữ bằng chứng audit cần thiết**; tránh xóa log hoặc data chưa qua quy trình ứng phó.
3. Thu hồi/sửa **Bucket Policy Allow public**, chỉnh **Bucket ACL private** và **Object ACL private/default** của các object liên quan.
4. Rà soát **presigned URLs đã phát**, RAM role/STS/AccessKey bị lộ hoặc quá rộng; tạm khóa/thu hồi/rotate theo khả năng và quy trình.
5. Kiểm tra lại anonymous access, signed access của ứng dụng đúng quyền, và các integration quan trọng.

### Pha C — Khắc phục nguyên nhân gốc

- Kiểm tra code upload có header ACL public hoặc CI template dùng cấu hình sai không.
- Nếu policy được tự động đồng bộ, sửa **nguồn IaC/pipeline** để không tự mở public trở lại.
- Đặt cảnh báo cho thay đổi **PutBucketAcl, PutObjectAcl, PutBucketPolicy, DeleteBucketPublicAccessBlock** và hành động quản trị tương ứng.
- Điều tra mức dữ liệu có thể bị truy cập qua access logs; thực hiện nghĩa vụ thông báo/ứng phó theo quy định nội bộ và pháp luật áp dụng.
- Kiểm tra chi phí bất thường: request, Internet outbound GB, replication, lưu trữ object ngoài ý muốn.

**Lưu ý đặc biệt:** bật Block Public Access **không xóa public policies/ACLs cũ**, nên nếu người khác tắt nó về sau, rủi ro có thể quay lại. Kết thúc incident chỉ khi đã xử lý **cờ bảo vệ, quyền gốc, tác nhân sửa cấu hình và giám sát tái phát**.

## 11. Những trường hợp 403 AccessDenied thường gặp

| Triệu chứng | Có thể do | Cách xác minh |
| --- | --- | --- |
| Browser tải object bị 403 | Object private, thiếu signed URL, URL hết hạn, BPA chặn public | Kiểm tra chữ ký/V4 expiry, TTL STS, ACL và BPA |
| RAM role có GetObject nhưng vẫn 403 | Bucket Policy Deny, Control Policy boundary, session policy hoặc access point policy | Kiểm tra hiệu lực theo cả các lớp |
| Không sửa được ACL thành public-read | Block Public Access đang ON ở account/bucket | Đây là **hành vi bảo vệ đúng**; không tắt BPA chỉ để sửa cho hết lỗi |
| Bucket private nhưng một file mở anonymous được | Object ACL public hoặc Bucket Policy public; BPA tắt | GetObjectAcl, GetBucketPolicyStatus, anonymous test |
| GetBucketPolicyStatus IsPublic=false nhưng object vẫn lộ | Công cụ chỉ xét bucket policy, object ACL có thể public | Kiểm tra ACL object và trạng thái BPA |
| Đã bật BPA nhưng app có signed URL vẫn tải được | Signed request với quyền hợp lệ không phải anonymous/public authorization | Nếu cần chặn signed request, sửa RAM/Bucket Policy hoặc thu hồi credentials |
| API nội bộ truy cập OSS bị 403 sau thêm Deny theo VPC | SourceVpc/SourceIp điều kiện sai, request đi public/NAT | Xem endpoint, request source và policy condition |
| Chỉ một partner bị 403 | Sai Principal UID/role, account policy hoặc STS hết hạn | Đối chiếu caller identity, request ID và role assumption |
| Browser CORS error dù backend download được | CORS thiếu origin/method/header; auth OSS có thể vẫn đúng | Kiểm tra preflight OPTIONS, CORS và signed request riêng |
| Public read đang có từ trước bỗng lỗi | Account/bucket BPA vừa bật | Xác nhận chính sách công khai có phê duyệt, không tự disable BPA |

**Không khắc phục 403 bằng cách đổi bucket thành public-read-write.** Hãy xác định chính xác **principal, action, resource, policy match, chữ ký, network path và thời điểm** gây lỗi.

## 12. Giám sát, kiểm toán và chi phí

| Nguồn | Quan sát gì? | Rủi ro phát hiện |
| --- | --- | --- |
| **OSS Console / APIs** | Bucket ACL, Object ACL, Bucket Policy, BPA account/bucket | Public exposure và cấu hình drift |
| **GetBucketPolicyStatus** | IsPublic của Bucket Policy | Rule Allow public |
| **ActionTrail** | Ai đổi ACL, policy, BPA, Access Point, RAM | Thay đổi không được phê duyệt |
| **OSS access logs / real-time log** | Thời điểm, source, object key, request, status, bytes | Tải dữ liệu bất thường, anonymous hits |
| **CloudMonitor / Cost Management** | Request count, Internet outbound traffic, storage growth | DDoS/hotlink tăng phí, file upload bất thường |
| **Resource Directory control policy** | Ranh giới quyền account/folder | Account con tự tắt cơ chế phòng thủ |
| **Application logs** | User/tenant truy cập object nào, link cấp cho ai | Lỗi authorization ở lớp nghiệp vụ |

**Chi phí của một bucket lộ public** không chỉ là dữ liệu bị lộ: có thể tăng **GET/PUT requests, Internet outbound transfer, storage, CDN cache miss, logging**. Một attacker có thể tải lặp file lớn hoặc upload nội dung ngoài ý muốn khi ACL quá rộng. Đặt **budget và alert theo bucket/account**, tách public/private workload để phân tích hóa đơn.

**Log cũng là dữ liệu nhạy cảm:** log access có thể chứa object keys, địa chỉ IP và request metadata. Hãy giới hạn quyền đọc log, thời gian giữ và tránh ghi **presigned URL có chữ ký** nguyên vẹn vào dashboard/chat.

## 13. Bài thực hành: cấu hình private bucket và kiểm chứng

**Bối cảnh:** ứng dụng orders-api tại Singapore lưu hóa đơn PDF cho khách hàng. Bucket **orders-private-demo** phải **không có anonymous read/write**, trong khi backend ECS hoặc ACK được phép ghi/tải đúng object. Người dùng tải hóa đơn qua presigned URL **hết hạn sau 5 phút**.

**Điều kiện an toàn:** chỉ thực hành với **account và bucket lab do bạn sở hữu**, dùng file thử không có dữ liệu cá nhân; không bật public-read/public-read-write trên bucket production để thử nghiệm.

### Phần A — Thiết kế quyền

1. Tạo bucket private và bật Block Public Access.
2. Tạo RAM role cho backend, chỉ cấp **oss:GetObject** và **oss:PutObject** trong prefix **invoices/**; không cấp PutBucketAcl, PutObjectAcl, DeleteBucketPublicAccessBlock.
3. Tạo một object thử trong prefix invoices và xác minh object ACL **default/private**.
4. Trả lời: vì sao **Bucket ACL private** chưa đủ nếu một Object ACL bị đặt **public-read** khi BPA tắt?
5. Viết Bucket Policy chỉ cho một principal đối tác đọc **reports/partner-a/**; nếu không có yêu cầu listing, không cấp ListObjects.

### Phần B — Kiểm chứng

| Phép thử | Cách kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| Bucket ACL | ossutil get-bucket-acl | private |
| Block Public Access | ossutil get-bucket-public-access-block | BlockPublicAccess=true |
| Policy public status | ossutil get-bucket-policy-status | IsPublic=false nếu policy không cấp public |
| Object ACL thử | ossutil get-object-acl | default/private |
| Anonymous GET | curl tới URL object thử không có chữ ký | 403 hoặc bị từ chối theo cấu hình |
| Backend signed GetObject | SDK với RAM role đúng | Thành công |
| Backend sửa Bucket ACL | Dùng identity role có phạm vi lab, không thực hiện write nếu chỉ kiểm tra policy | Bị từ chối theo thiết kế |
| Customer presigned URL | Backend sau khi auth cấp URL V4 ngắn hạn | Thành công trước hạn; hết hạn thì bị từ chối |
| Partner ngoài prefix | SDK với principal đối tác thử object khác | AccessDenied |

### Phần C — Sự cố giả lập qua review, không phải mở public thật

Một thành viên đề xuất policy:

~~~json
{
  "Effect": "Allow",
  "Principal": "*",
  "Action": "oss:GetObject",
  "Resource": "acs:oss:*:1234567890123456:orders-private-demo/*"
}
~~~

1. Giải thích vì sao **Bucket ACL private không chống được** Allow anonymous này khi BPA OFF.
2. Nếu BPA ON, request anonymous có tải được không? Nếu sau ba tháng ai đó tắt BPA thì sao?
3. Thiết kế policy thay thế dùng **Principal cố định + prefix**.
4. Nêu ba hành động kiểm toán cần làm sau thay đổi: kiểm tra **IsPublic**, thử anonymous access, xem **ActionTrail**.
5. Giải thích vì sao cần **xóa public policy gốc**, không chỉ bật BPA.

## 14. Bài tập tự đánh giá

### Tình huống 1 — Object ACL ghi đè Bucket ACL

Bucket **media-private** có Bucket ACL private, BPA OFF. Một SDK upload ảnh và gửi ACL **public-read** ở cấp object.

- Anonymous có đọc được object đó không? Vì sao?
- Bật BPA ON thì chuyện gì thay đổi?
- Tắt BPA sau một tháng mà không sửa ACL thì kết quả nào có thể xảy ra?
- Chính sách RAM nào nên bị giới hạn để giảm rủi ro lặp lại?

**Gợi ý:** Object ACL có ưu tiên đối với ACL bucket; BPA chặn quyền anonymous hiện hữu nhưng không tự xóa Object ACL. Giảm quyền PutObjectAcl của ứng dụng.

### Tình huống 2 — Explicit Deny

Backend role có RAM Policy Allow **oss:GetObject** trên prefix invoices, nhưng Bucket Policy có **Deny** cho role đó khi request không đến từ một VPC được chỉ định.

- Role có thể GetObject từ máy ngoài VPC không?
- Nếu request được ký hợp lệ nhưng đi qua public endpoint/NAT, điều kiện SourceVpc có còn phù hợp không?
- Cần kiểm tra các trường nào trước khi sửa Deny?

**Gợi ý:** Deny phù hợp thắng Allow. Không sửa bằng cách cấp thêm OSS FullAccess; kiểm tra đúng **Caller, Action, Resource, Condition, network path**.

### Tình huống 3 — Chia sẻ hóa đơn cho khách

Khách hàng cần tải hóa đơn một lần, API đã xác thực user nhưng bucket giữ private.

- Chọn public-read, STS hay presigned URL?
- TTL 5 phút có nghĩa link không thể bị sử dụng nếu bị lộ trong 5 phút không?
- Nếu dùng STS để ký URL, thời hạn URL hiệu lực bị giới hạn bởi những yếu tố nào?
- Vì sao business API vẫn phải kiểm tra user có quyền xem hóa đơn?

**Gợi ý:** presigned URL V4 ngắn hạn là lựa chọn phù hợp khi chỉ cần download một object; nó là bearer link, cần auth trước cấp và hạn chế lộ URL.

### Tình huống 4 — Public website và dữ liệu nhạy cảm trong cùng account

Đội frontend muốn công khai asset CDN; đội tài chính giữ hóa đơn private. Account-level BPA đang ON.

- Vì sao không thể chỉ tắt BPA ở bucket public để vượt account-level?
- Nên thiết kế bucket/account tách thế nào?
- Chi phí/giám sát nào cần bổ sung nếu mở public CDN/OSS?
- Vì sao Referer và CORS không giải quyết quyền truy cập hóa đơn?

**Gợi ý:** cần phê duyệt ranh giới account/bucket và ngoại lệ theo mức bảo mật; không tắt bảo vệ toàn account chỉ để công bố asset.

## 15. Checklist vận hành cuối cùng

- [ ] Bucket ACL **private** với dữ liệu nội bộ.
- [ ] Object ACL **private/default**; không có public object ngoài phạm vi đã phê duyệt.
- [ ] Bucket Policy không có Allow **Principal="*"** ngoài trường hợp public được duyệt.
- [ ] GetBucketPolicyStatus được kiểm tra nhưng **không dùng riêng** để kết luận bucket an toàn.
- [ ] Block Public Access ON ở cấp account/bucket phù hợp; quyền tắt được giới hạn.
- [ ] Không cấp quyền **PutBucketAcl/PutObjectAcl** cho role runtime không có nhu cầu.
- [ ] IAM/RAM chính sách theo principal, prefix và action tối thiểu; không lưu AccessKey dài hạn.
- [ ] Dùng presigned URL/STS thời hạn ngắn cho chia sẻ private; không log chữ ký/token.
- [ ] CORS/Referer/CDN không bị nhầm thành cơ chế xác thực.
- [ ] Có test anonymous và signed bằng object lab; có audit logs và budget alerts.
- [ ] Có versioning/backup và khả năng restore theo yêu cầu RPO/RTO.
- [ ] Có runbook xử lý lộ public, bao gồm **bật BPA + xóa quyền public gốc**.

## 16. Tài liệu Alibaba Cloud chính thức

Các liên kết dưới đây mô tả OSS theo tài liệu cập nhật đến **11/2026**; cần đối chiếu region, loại bucket và quyền API thực trước khi áp dụng:

- [OSS — Overview of permissions and access control](https://www.alibabacloud.com/help/en/oss/user-guide/permissions-and-access-control-overview) — lựa chọn ACL, RAM policy, bucket policy, access point, control policy và Block Public Access.
- [OSS — Authorization process](https://www.alibabacloud.com/help/en/oss/user-guide/authentication) — signed/anonymous request, deny-first và các lớp đánh giá.
- [OSS — Bucket ACL](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-acl) — private, public-read, public-read-write, tạo bucket.
- [OSS — Object ACL](https://www.alibabacloud.com/help/en/oss/user-guide/object-acl) — default, quyền ghi đè ở cấp object.
- [OSS — Bucket Policy](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-policy/) — JSON schema, Principal, Condition, SourceIp/SourceVpc, tình huống Deny.
- [OSS — RAM Policy](https://www.alibabacloud.com/help/en/oss/user-guide/ram-policy/) — quyền theo danh tính và xử lý xung đột với Bucket Policy.
- [OSS — Block Public Access](https://www.alibabacloud.com/help/en/oss/user-guide/block-public-access) — cơ chế, các cấp ưu tiên và cảnh báo quyền công khai cũ còn tồn tại.
- [OSS API — GetBucketPolicyStatus](https://www.alibabacloud.com/help/en/oss/developer-reference/getbucketpolicystatus) và [ossutil get-bucket-policy-status](https://www.alibabacloud.com/help/en/oss/developer-reference/get-bucket-policy-status) — kiểm tra IsPublic.
- [ossutil 2.0 — get-bucket-public-access-block](https://www.alibabacloud.com/help/en/oss/developer-reference/get-bucket-public-access-block) và [get-bucket-acl](https://www.alibabacloud.com/help/en/oss/developer-reference/get-bucket-acl) — kiểm toán cấu hình.
- [OSS — STS temporary credentials](https://www.alibabacloud.com/help/en/oss/developer-reference/use-temporary-access-credentials-provided-by-sts-to-access-oss) — cấp quyền tạm thời.
- [OSS — Presigned URLs for upload](https://www.alibabacloud.com/help/en/oss/user-guide/upload-files-using-presigned-urls) — chia sẻ quyền theo URL ký, thời hạn và ràng buộc chữ ký.
- [OSS — Create a bucket](https://www.alibabacloud.com/help/en/oss/user-guide/create-a-bucket-4) — mặc định ACL/BPA, encryption, versioning, logs và backup.
