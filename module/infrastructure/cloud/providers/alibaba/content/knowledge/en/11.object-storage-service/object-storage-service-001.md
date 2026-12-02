# OSS bucket, object, key và endpoint truy cập trên Alibaba Cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng Alibaba Cloud từ tài khoản, phân quyền, VPC, ECS, OSS và cơ sở dữ liệu tới container, serverless và tích hợp sự kiện. Bài thuộc chương **Object Storage Service** này xây dựng nền tảng quan trọng nhất khi dùng **Alibaba Cloud Object Storage Service (OSS)**: hiểu **bucket**, **object**, **object key** và **endpoint**, sau đó kết hợp chúng thành đúng địa chỉ truy cập một tệp.

Ví dụ một nền tảng học tập lưu video bài giảng, ảnh đại diện, tệp PDF và bản nộp bài của học viên. Hệ thống không cần thêm một ổ đĩa ECS cho mỗi tệp; thay vào đó, ứng dụng tải object lên OSS qua API. Mỗi object nằm trong một bucket có Region, quyền truy cập, chính sách bảo vệ và tên miền endpoint. Một tệp có thể được người dùng xem qua domain public/CDN, còn tài liệu riêng tư chỉ được tải bằng quyền RAM hoặc **signed URL có thời hạn**.

> **Ý tưởng then chốt:** OSS không phải filesystem POSIX của ECS. Một object được xác định bởi **bucket + key** (và **version ID** nếu quản lý phiên bản). **Endpoint** cho biết đường mạng và địa chỉ dịch vụ để thực hiện API; **endpoint không phải thông tin xác thực** và **biết URL không có nghĩa có quyền tải object private**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **object storage** với **block storage** và **file storage**, chọn đúng loại lưu trữ cho ứng dụng.
2. Giải thích các thuộc tính của **bucket**: tên, Region, storage class, access control, redundancy, versioning và lifecycle.
3. Mô tả thành phần của **object**: key, data, metadata và version ID; biết key **phân biệt chữ hoa/chữ thường**.
4. Giải thích tại sao các chuỗi như `courses/2026/lesson-01.mp4` là **object key phẳng** chứ không phải ba thư mục Linux thật.
5. Phân biệt **Region ID**, **OSS service endpoint**, **bucket domain** và các kiểu endpoint **public, internal, transfer acceleration, dual-stack, custom domain**.
6. Viết đúng URL **virtual-hosted style** và phân biệt URL HTTP với cú pháp `oss://bucket/key` của công cụ quản trị.
7. Truy cập object theo nguyên tắc quyền tối thiểu: bucket private, RAM, bucket policy, STS, presigned URL, CORS và HTTPS.
8. Dùng **ossutil 2.0** để tạo bucket thử nghiệm, upload, list, xem metadata, download và phát signed URL; đọc được mã lỗi thường gặp.
9. Thiết kế cấu trúc key, tên bucket và endpoint phù hợp cho ứng dụng có nhiều môi trường, Region và mức bảo mật.

## 2. OSS giải quyết bài toán gì?

**OSS** là dịch vụ **object storage** được quản lý. Ứng dụng làm việc với object qua API/SDK, không trực tiếp quản lý block, filesystem hoặc RAID của cụm lưu trữ bên dưới. OSS có thể lưu ảnh, tài liệu, video, file backup, log và artifact với dung lượng mở rộng theo nhu cầu.

So sánh nhanh:

| Loại lưu trữ | Mô hình | Ví dụ Alibaba Cloud | Cách ứng dụng dùng | Kịch bản phù hợp |
| --- | --- | --- | --- | --- |
| **Object storage** | Bucket chứa object, đọc/ghi theo key | **OSS** | HTTP REST API, SDK, ossutil, presigned URL | Tệp tải lên, ảnh, media, backup, log, tài nguyên tĩnh |
| **Block storage** | Ổ block gắn vào máy | **ECS cloud disk** | Format ext4/XFS, mount vào Linux | System disk, data disk, DB filesystem trên ECS |
| **File storage** | Thư mục/tệp chia sẻ qua mạng | **Apsara File Storage NAS** | Mount qua NFS/SMB tùy dịch vụ | Nhiều ECS/container cần cùng namespace POSIX |
| **Database storage** | Bản ghi và truy vấn | **RDS / PolarDB** | SQL, transaction, index | Trạng thái nghiệp vụ, quan hệ, giao dịch |

**Không đặt cơ sở dữ liệu giao dịch trực tiếp lên một object OSS như một data disk ext4.** OSS không cung cấp các thao tác filesystem POSIX cần cho một số ứng dụng (ví dụ random write trực tiếp, locking và fsync cùng ngữ nghĩa như block disk). Những hệ thống cần sử dụng OSS như một đường dẫn mount phải đánh giá **ossfs/OSS Connector** và hạn chế của tầng mô phỏng, không đồng nhất với filesystem cục bộ.

### 2.1. Vị trí của OSS trong kiến trúc ứng dụng

~~~mermaid
flowchart TB
  B["Browser/Mobile client"] --> API["API / Spring Boot trên ECS hoặc ACK"]
  API --> DB["RDS: thông tin tệp, owner, object key"]
  API --> AUTH["RAM role / STS / ký URL"]
  B -->|"Upload hoặc GET có quyền"| OSS["OSS Bucket trong Region"]
  API -->|"PutObject / GetObject / ListObjects"| OSS
  OSS --> CDN["Tùy chọn CDN và custom domain"]
  CDN --> B
  OBS["ActionTrail, OSS logs, CloudMonitor, billing"] -.-> OSS
~~~

Database thường lưu **ID tệp, người sở hữu, bucket, key, trạng thái kiểm duyệt, MIME và ngày tạo**, trong khi bytes thực của video/PDF nằm ở OSS. Backend xác thực người dùng, kiểm tra quyền và phát đường truy cập phù hợp. Việc tách **metadata** khỏi **nội dung object** giúp ứng dụng mở rộng mà không buộc ECS giữ hàng triệu file trên local disk.

## 3. Bucket: không gian chứa và ranh giới quản trị

**Bucket** là container cơ bản chứa object của OSS. Tài nguyên này thuộc một tài khoản Alibaba Cloud và được tạo ở một **Region**. Các object đều thuộc một bucket; bucket có thể cấu hình ACL, storage class, versioning, lifecycle, mã hóa, logging và domain.

~~~mermaid
flowchart TD
  AC["Alibaba Cloud Account"] --> B1["Bucket: learning-public-assets"]
  AC --> B2["Bucket: learning-private-submissions"]
  B1 --> O1["Key: images/course-17/cover.webp"]
  B1 --> O2["Key: videos/course-17/intro.mp4"]
  B2 --> O3["Key: tenant-01/submissions/1234/answer.pdf"]
  O1 --> M1["Data + metadata + optional version ID"]
  O2 --> M2["Data + metadata + optional version ID"]
  O3 --> M3["Data + metadata + optional version ID"]
~~~

### 3.1. Quy tắc đặt tên bucket

Theo tài liệu OSS cập nhật năm 2026:

- Tên bucket phải **duy nhất trên toàn bộ OSS**, không chỉ trong tài khoản hoặc Region hiện tại.
- Chỉ gồm **chữ thường `a-z`, chữ số `0-9` và dấu gạch ngang `-`**.
- Phải **bắt đầu và kết thúc** bằng chữ thường hoặc số; không kết thúc bằng `-`.
- Độ dài từ **3 đến 63 ký tự**.
- **Không đổi tên bucket sau khi tạo**. Khi cần tên khác, phải tạo bucket mới và di chuyển/copy dữ liệu theo quy trình phù hợp.

| Tên ví dụ | Hợp lệ? | Lý do |
| --- | --- | --- |
| `learning-lab-2026-01` | Có về cú pháp | Chữ thường/số/gạch ngang; vẫn cần kiểm tra tên chưa tồn tại |
| `coursefiles01` | Có về cú pháp | Bắt đầu/kết thúc hợp lệ |
| `Learning-Files` | Không | Có chữ hoa |
| `learning_files` | Không | Dùng dấu gạch dưới |
| `learning-files-` | Không | Kết thúc bằng dấu gạch ngang |
| `ab` | Không | Ngắn hơn 3 ký tự |

**Tên ví dụ không được bảo đảm còn trống.** Với lab, dùng hậu tố ngẫu nhiên/dự án để giảm khả năng trùng và tránh để lộ email, số điện thoại, mã bí mật hoặc thông tin cá nhân trong tên bucket. Alibaba Cloud có quota số bucket theo tài khoản/Region; kiểm tra hạn mức hiện hành trước khi tạo nhiều bucket tự động.

### 3.2. Region không thay đổi sau khi tạo

Chọn Region dựa trên:

1. **Vị trí dữ liệu và tuân thủ**: dữ liệu khách hàng phải được lưu tại khu vực được phép.
2. **Độ trễ đến ứng dụng**: ECS và OSS cùng Region thường có thể dùng internal endpoint, giảm đường truyền công cộng.
3. **Vị trí người dùng**: nội dung phân phối toàn cầu có thể cần CDN hoặc transfer acceleration.
4. **Tính năng và quota**: storage class, redundancy, IPv6, service integration không nhất thiết có ở mọi Region.
5. **Giá**: storage, request, retrieval và Internet egress có thể khác theo Region.

**Region của bucket là thuộc tính không sửa trực tiếp được sau khi tạo.** Nếu chuyển từ Singapore sang khu vực khác, phải tạo bucket mới ở Region đích, sao chép dữ liệu và metadata cần thiết, cấu hình lại quyền/domain, cập nhật endpoint trong ứng dụng rồi xác minh tính toàn vẹn.

### 3.3. Những thiết lập quan trọng của bucket

| Thuộc tính | Mục đích | Quyết định cần cân nhắc |
| --- | --- | --- |
| **Region** | Vị trí lưu dữ liệu và endpoint | Chọn theo compliance, latency, ECS gần nhất |
| **Storage class** | Cách lưu và cơ chế tính phí | Standard, Infrequent Access, Archive, Cold/Deep Cold tùy Region |
| **Redundancy** | Mức sao chép dữ liệu | LRS hoặc ZRS theo loại bucket/Region; ZRS không tương đương backup độc lập |
| **ACL** | Quyền đọc/ghi sơ cấp | **Private** là mặc định khuyến nghị |
| **Block Public Access** | Chặn cấu hình/tác động công khai ngoài ý muốn | Bật với bucket lưu dữ liệu riêng |
| **Versioning** | Giữ bản lịch sử khi overwrite/delete | Giảm rủi ro xóa nhầm; tăng storage billing |
| **Lifecycle** | Chuyển class/xóa object theo thời gian | Dọn log, bản lịch sử và unfinished multipart uploads |
| **Encryption** | Bảo vệ dữ liệu lưu trữ | SSE-OSS hoặc SSE-KMS theo yêu cầu, kiểm tra key permissions |
| **Logging/audit** | Truy vết thao tác | OSS access logs, ActionTrail, CloudMonitor theo phạm vi |
| **Custom domain** | Địa chỉ cho website/ảnh và HTTPS | CNAME, certificate, CDN, cache và quyền truy cập |

Chọn **storage class** không chỉ dựa vào đơn giá lưu trữ. Loại truy cập không thường xuyên và archive có thể có phí retrieval, thời gian restore, thời gian lưu tối thiểu hoặc ràng buộc khác. Bucket nên có nhãn `owner`/`environment` và chính sách giữ/xóa rõ ràng.

## 4. Object: dữ liệu, key, metadata và phiên bản

Một **object** gồm những phần chính:

| Thành phần | Ví dụ | Tác dụng |
| --- | --- | --- |
| **Key** | `courses/17/intro.mp4` | Tên duy nhất của object **trong bucket** |
| **Data** | Bytes file MP4 | Nội dung được lưu |
| **Metadata hệ thống** | `Content-Type: video/mp4`, kích thước, Last-Modified | HTTP/client hiểu và quản lý object |
| **Metadata người dùng** | `x-oss-meta-owner: course-17` | Nhãn tùy biến theo quy tắc OSS |
| **Version ID (tùy chọn)** | Một ID OSS trả về khi versioning bật | Chỉ định bản lịch sử của cùng key |
| **ETag** | Giá trị phản hồi từ OSS | Nhận diện phiên bản nội dung/đối chiếu theo điều kiện; **không luôn là MD5** |

Một object lưu bằng key `courses/17/intro.mp4` được phân biệt với object cùng key trong một bucket khác:

~~~text
oss://learning-lab-a/courses/17/intro.mp4
oss://learning-lab-b/courses/17/intro.mp4

Hai object khác nhau vì bucket khác nhau.
Nếu cùng bucket + key, hành vi overwrite phụ thuộc versioning.
~~~

### 4.1. Quy tắc đặt tên object key

Theo tài liệu OSS hiện hành:

- Key phải được mã hóa **UTF-8**, độ dài **1–1.023 byte** (đếm **byte**, không phải số ký tự hiển thị).
- Không bắt đầu bằng dấu **`/`** hoặc **`\`**.
- **Phân biệt chữ hoa/thường**: `images/Avatar.PNG` khác `images/avatar.png`.
- Key là tên **trong phạm vi một bucket**. Cùng key có thể được dùng ở bucket khác.
- Dấu **`/`** trong key thường chỉ để **mô phỏng thư mục** và phân nhóm prefix.
- Khi dùng key trong URL phải **percent-encode** những ký tự cần thiết; API/SDK thường cung cấp cơ chế encode đúng.

Các key an toàn, dễ vận hành:

~~~text
avatars/user-5f2a/profile-v3.webp
courses/2026/course-017/lesson-001/intro.mp4
tenants/t-001/submissions/s-8824/answer.pdf
logs/2026/11/29/service-a/part-0001.jsonl
backups/db-cluster-1/2026-11-29/full.dump.gz
~~~

**Khuyến nghị thiết kế:**

- Dùng ID bất biến/UUID để chống trùng tên tệp do người dùng tải lên; không tin tưởng original filename làm key duy nhất.
- Tránh key chứa token, email, tên thật hoặc dữ liệu nhạy cảm vì key có thể xuất hiện trong URL, log, metrics và thông báo lỗi.
- Tránh ký tự điều khiển, khoảng trắng đầu/cuối, chuỗi `../` hoặc dấu `?`/`#` dễ gây lỗi encode/routing.
- Nếu đổi một file đã được cache, cân nhắc **key mới hoặc version trong key** thay vì ghi đè cùng URL rồi khó purge CDN.
- Chuẩn hóa convention rõ trong hệ thống nhiều tenant, nhưng **prefix không tự tạo ranh giới quyền** nếu RAM/bucket policy chưa giới hạn tương ứng.

### 4.2. “Thư mục” trong OSS không giống Linux

Trong mô hình OSS object namespace thông thường, object được lưu trong **không gian key phẳng**. Ví dụ:

~~~text
Bucket: learning-lab-a
Object key:  courses/17/intro.mp4
Object key:  courses/17/slides.pdf
Object key:  courses/18/intro.mp4
Object key:  images/cover.png
~~~

Giao diện Console sẽ hiển thị cây:

~~~text
courses/
  17/
    intro.mp4
    slides.pdf
  18/
    intro.mp4
images/
  cover.png
~~~

Nhưng không cần tạo `courses` và `17` thành thư mục thật trước khi upload `courses/17/intro.mp4`. Khi liệt kê với **`prefix=courses/17/`**, OSS trả những object có key bắt đầu bằng chuỗi đó; tham số **delimiter=/** cho phép client nhóm kết quả thành **CommonPrefixes** như thư mục ảo. Một số công cụ như ossutil `mkdir` tạo object **0 byte có key kết thúc bằng `/`** để mô phỏng thư mục rỗng.

**Lưu ý phiên bản mới:** OSS có tính năng **hierarchical namespace (HNS)** ở những kiểu bucket/chế độ được hỗ trợ, với ngữ nghĩa quản lý thư mục riêng. Bài này mô tả **mô hình object key phẳng phổ biến**. Không áp dụng giả định rename/move folder là thao tác metadata rẻ tương đương trên mọi loại bucket; kiểm tra HNS và tài liệu API tương ứng.

### 4.3. Upload đè và versioning

| Tình trạng bucket | Upload cùng key | Delete không chỉ định version |
| --- | --- | --- |
| **Versioning disabled** (mặc định) | Object mới **ghi đè** object cũ | Xóa object, muốn phục hồi cần backup khác nếu có |
| **Versioning enabled** | Tạo **version ID mới**, giữ các bản trước | Tạo **delete marker**, phiên bản cũ còn lưu |
| **Versioning suspended** | Hành vi với version `null` theo quy định | Có thể thêm delete marker `null`; lịch sử đã có vẫn được giữ |

Nếu bucket bật versioning, `GET` thông thường trả **current version**, còn `GET` kèm `versionId` được phép có thể trả bản lịch sử. Nếu current version là **delete marker**, GET thông thường có thể trả **404**, dù bản cũ vẫn tồn tại.

**Versioning không miễn phí về lưu trữ**: mỗi phiên bản cũ có thể bị tính phí. Xóa một key mà không xóa các version cũ cũng chưa chắc ngừng phí. Cần lifecycle và chính sách retention phù hợp; đối với backup quan trọng phải thêm kiểm tra khả năng restore.

### 4.4. Metadata ảnh hưởng trực tiếp client

| Header/metadata | Tác dụng | Lỗi dễ gặp |
| --- | --- | --- |
| `Content-Type` | MIME như `image/png`, `application/pdf`, `video/mp4` | Upload PDF với `application/octet-stream` khiến trình duyệt tải thay vì preview |
| `Content-Disposition` | `inline` hoặc `attachment`, tên tệp gợi ý | File bị download không theo mong muốn |
| `Cache-Control` | Chỉ dẫn cache browser/CDN | Nội dung thay đổi mà vẫn bị cache |
| `Content-Encoding` | Nén/encoding trên wire | Sai gzip làm client không đọc đúng |
| `x-oss-meta-*` | Metadata người dùng | Không nên chứa secret hoặc dữ liệu cá nhân |
| `ETag` | ID phản hồi/conditional HTTP | Không luôn là MD5 cho Multipart/processing/encryption |

Với object có metadata sai, cần dùng API/công cụ hỗ trợ **thay đổi metadata** hoặc copy/replace theo quy trình; không thể sửa nội dung object theo từng byte như chỉnh file Linux. Trong OSS tồn tại các object type như Normal, Multipart, Appendable và Symlink, nhưng ứng dụng upload thông thường chủ yếu dùng **PutObject** hoặc **MultipartUpload**.

## 5. Endpoint, Region ID và bucket domain: ba khái niệm khác nhau

Để truy cập object qua HTTP, phải phân biệt:

| Khái niệm | Ví dụ Singapore | Nghĩa |
| --- | --- | --- |
| **Region ID** | `ap-southeast-1` | Định danh vị trí Region, thường dùng cho cấu hình SDK và **Signature V4** |
| **OSS dedicated Region ID** | `oss-ap-southeast-1` | Dạng định danh OSS dùng khi tạo endpoint |
| **Public endpoint** | `oss-ap-southeast-1.aliyuncs.com` | Domain cấp **dịch vụ OSS của Region**, chưa chỉ bucket |
| **Bucket domain** | `learning-lab-a.oss-ap-southeast-1.aliyuncs.com` | Domain chứa **bucket + endpoint** |
| **Object key** | `courses/17/intro.mp4` | Phần đường dẫn phía sau domain, phải encode đúng |
| **Object URL** | `https://learning-lab-a.oss-ap-southeast-1.aliyuncs.com/courses/17/intro.mp4` | Một URL hoàn chỉnh để GET object **nếu được ủy quyền** |

**Cách truy cập chuẩn là virtual-hosted style**, tức bucket trong hostname:

~~~http
GET /courses/17/intro.mp4 HTTP/1.1
Host: learning-lab-a.oss-ap-southeast-1.aliyuncs.com
~~~

Không tự ghép URL theo dạng path-style cũ `https://oss-ap-southeast-1.aliyuncs.com/learning-lab-a/courses/17/intro.mp4` rồi xem đây là cách gọi REST tương đương. Tài liệu REST API OSS hiện hành nêu **chỉ hỗ trợ virtual-hosted style** cho các yêu cầu OSS bucket/object thông thường. SDK/ossutil biết cách dùng endpoint và bucket; **đừng truyền bucket vào cả cấu hình endpoint lẫn bucket name** một cách máy móc.

### 5.1. Bảng kiểu endpoint

| Kiểu | Endpoint / bucket domain ví dụ | Khi sử dụng | Điều kiện và chi phí |
| --- | --- | --- | --- |
| **Public network** | `oss-ap-southeast-1.aliyuncs.com` / `<bucket>.oss-ap-southeast-1.aliyuncs.com` | Browser/mobile, ứng dụng ngoài cloud, truy cập liên Region | Công khai đường mạng, có thể phát sinh **Internet outbound traffic** |
| **Internal network** | `oss-ap-southeast-1-internal.aliyuncs.com` / `<bucket>.oss-ap-southeast-1-internal.aliyuncs.com` | ECS/ACK/Function Compute tương ứng ở **cùng Region** | Lưu lượng nội bộ OSS theo chính sách sản phẩm, không dùng như endpoint public Internet |
| **Transfer acceleration** | `oss-accelerate.aliyuncs.com` / `<bucket>.oss-accelerate.aliyuncs.com` | Upload/download đường dài qua mạng tăng tốc | **Phải bật tính năng**; tính phí tăng tốc, giới hạn theo Region |
| **Dual-stack IPv4/IPv6** | `ap-southeast-1.oss.aliyuncs.com` / `<bucket>.ap-southeast-1.oss.aliyuncs.com` | Client ở môi trường IPv6 khi Region hỗ trợ | Không có ở mọi Region; kiểm tra DNS/routing/giá |
| **Custom domain (CNAME)** | `media.example.com` | Static assets, image preview, branding và HTTPS | Map domain với bucket, CNAME đúng, cấu hình TLS; có thể dùng CDN |
| **PrivateLink** | Endpoint riêng được thiết lập trong VPC | Tăng mức cô lập đường truy cập private | Cần cấu hình endpoint, policy/quota/chi phí theo dịch vụ |

**Chú ý Region:** nếu ECS nằm Singapore mà bucket ở Region khác, không được tự thêm `-internal` rồi cho rằng traffic đi qua một đường nội bộ miễn phí. Kết nối liên Region hoặc từ on-premises cần kiểm tra CEN/Peering, VIP CIDR và route; **internal endpoint không tự mở một kết nối từ bất kỳ VPC/Region nào**.

### 5.2. Public endpoint và internal endpoint

~~~mermaid
flowchart LR
  EXT["Laptop/Internet"] -->|"Public endpoint + TLS"| PUB["OSS public service endpoint"]
  ECS["ECS cùng Region với OSS"] -->|"Internal OSS endpoint"| INT["OSS internal service endpoint"]
  PUB --> B["Bucket + object key"]
  INT --> B
  CDN["CDN / custom domain"] -->|"Origin fetch, policy phù hợp"| PUB
~~~

Một ứng dụng chạy trên ECS **cùng Region** nên cân nhắc dùng **internal endpoint** khi gọi OSS để tránh chi phí public Internet traffic và giảm độ trễ. Tuy nhiên **internal endpoint không biến bucket private thành public**: vẫn cần RAM/STS/signature và quyền của object.

Ứng dụng ở máy người dùng ngoài Alibaba Cloud thường dùng public endpoint hoặc custom domain. Không đưa endpoint `-internal` vào frontend browser chạy ngoài cloud.

### 5.3. Transfer acceleration và dual-stack

**Transfer acceleration** định tuyến upload/download qua hệ thống tăng tốc của Alibaba Cloud; phù hợp client phân tán địa lý hoặc trao đổi dữ liệu liên vùng. Endpoint phổ biến là `oss-accelerate.aliyuncs.com`, khác endpoint vùng. Phải bật theo bucket trước khi sử dụng và đánh giá chi phí/băng thông thực tế.

**Dual-stack** cung cấp địa chỉ hỗ trợ IPv4/IPv6 ở Region tương ứng. Cú pháp endpoint khác với dạng `oss-<region>.aliyuncs.com`. Không tự suy ra có hỗ trợ dual-stack nếu chỉ thấy VPC bật IPv6; phải tra danh sách Region và loại endpoint hiện có.

### 5.4. Ngoại lệ chính sách endpoint công cộng tại Trung Quốc đại lục

Từ **20/03/2025**, theo thông báo Alibaba Cloud, **người dùng OSS mới** thực hiện các **data API operations** được xác định trong chính sách trên bucket ở **Region Trung Quốc đại lục** có thể bị chặn khi dùng **default public endpoint**; cần dùng **custom domain (CNAME)**. Một lỗi đặc trưng là `PublicEndpointForbidden`.

Quy định này **không có nghĩa mọi public endpoint toàn cầu bị tắt**, cũng không có nghĩa phải mở public-read. Kiểm tra **Region, tài khoản thuộc nhóm bị áp dụng và loại API bị ảnh hưởng**, rồi dùng domain tùy chỉnh đúng hướng dẫn trước khi thiết kế hệ thống.

## 6. Custom domain, CNAME, HTTPS và hành vi hiển thị của trình duyệt

Khi cần phát hình ảnh hoặc PDF cho người dùng, hệ thống thường dùng tên miền do doanh nghiệp sở hữu, ví dụ `media.example.com`, thay vì đưa domain mặc định dài của OSS vào mọi trang.

### 6.1. Các bước cấu hình custom domain

1. Tạo bucket ở Region thích hợp; xác định bucket này phục vụ **public assets** hay tài nguyên **private**.
2. Sở hữu tên miền, ví dụ `media.example.com`. Nếu bucket đặt tại Trung Quốc đại lục, kiểm tra điều kiện **ICP filing** và quy định vùng tương ứng.
3. Trong **OSS Console → Buckets → [bucket] → Bucket Settings → Domain Names**, **Map Custom Domain Name** với bucket đích.
4. Tạo bản ghi **DNS CNAME** cho `media.example.com` trỏ đến **CNAME domain** do OSS cung cấp (được khuyến nghị), hoặc đích theo tài liệu tùy cấu hình.
5. Cấu hình **TLS certificate** khớp tên miền. Nếu phân phối trực tiếp từ OSS, cấu hình trên OSS; nếu đi qua CDN, cấu hình HTTPS ở **CDN**.
6. Thử lấy một object thật qua `https://media.example.com/<object-key>` và xác nhận DNS, TLS, ACL và response headers.
7. Nếu dùng CDN, cấu hình origin, cache key, caching headers, access log và cơ chế bảo vệ dữ liệu private phù hợp.

**CNAME không cấp quyền đọc object.** Bucket vẫn có bucket/object ACL và policy. Một object private vẫn phải được ký URL hoặc được một tầng phân phối ủy quyền hợp lệ; việc gắn tên miền đẹp không tự công khai dữ liệu.

### 6.2. Tại sao HTML/ảnh bị download thay vì preview?

Alibaba Cloud áp dụng các chính sách **forced download** trên domain OSS mặc định và một số endpoint tăng tốc. Với một số loại file và điều kiện ngày kích hoạt/bucket/Region, response có thể có:

~~~http
HTTP/1.1 200 OK
Content-Type: image/jpeg
Content-Disposition: attachment
x-oss-force-download: true
~~~

Trình duyệt sẽ tải file xuống thay vì hiển thị inline. Đây không nhất thiết là lỗi upload hay `Content-Type`; đôi khi là **chính sách bảo vệ khi dùng tên miền OSS mặc định**. Muốn hiển thị ảnh/HTML, theo hướng dẫn OSS hãy **map custom domain đúng**, cấu hình HTTPS rồi thử từ custom domain.

Nếu response **không có** `x-oss-force-download` nhưng vẫn tải xuống, kiểm tra:

- Metadata `Content-Disposition` có phải `attachment` không.
- `Content-Type` có đúng MIME của file không.
- Trình duyệt hỗ trợ định dạng đó không, ví dụ PDF, SVG, AVIF và dữ liệu lạ.
- CDN có cache header cũ không.

**Không tắt bảo mật bucket hoặc đặt public-read-write để “sửa lỗi preview”.** Vấn đề hiển thị và vấn đề phân quyền là hai lớp khác nhau.

### 6.3. Custom domain không thay cho internal endpoint

Tên miền tùy chỉnh được map bằng DNS CNAME tới OSS chủ yếu phục vụ **đường truy cập công cộng** và CDN. Với ứng dụng ECS cần giao tiếp nội bộ cùng Region, dùng **internal endpoint** phù hợp để tránh đường Internet public. Đừng tạo DNS CNAME công cộng tới `oss-...-internal.aliyuncs.com` rồi mong thiết bị ngoài cloud kết nối được.

## 7. Cấu trúc URL, object key encoding và cách xây đường dẫn an toàn

### 7.1. Một URL hoàn chỉnh gồm những gì?

~~~text
https://learning-lab-a.oss-ap-southeast-1.aliyuncs.com/courses/17/intro.mp4
|----| |-------------------------------------------------| |------------------|
scheme                 bucket + OSS endpoint                         object key

https://media.example.com/courses/17/intro.mp4
|----| |---------------| |------------------|
scheme   custom domain        object key
~~~

Cả hai URL chỉ cùng object **nếu** `media.example.com` đã map tới đúng bucket và endpoint. Một số tham số query như `versionId` hoặc `x-oss-process` có thể chọn phiên bản hoặc phép xử lý ảnh. Khi URL có chữ ký, **query parameters tham gia quy trình signature** và không được sửa tùy ý sau khi ký.

**Cú pháp `oss://bucket/key` không phải URL trình duyệt.** Đây là URI ngắn gọn của OSS SDK/ossutil hoặc một số ứng dụng tích hợp. Không thể dán `oss://...` vào browser rồi kết luận đường public OSS lỗi.

### 7.2. Encode key trong URL

Giả sử object key thực được lưu là:

~~~text
courses/2026/Bài học 01.pdf
~~~

Khi xây URL, đoạn Unicode và khoảng trắng phải được **UTF-8 percent-encode**. Không nên tự chuyển thành `courses/2026/B%C3%A0i...` bằng xử lý thủ công vì dễ double encode hoặc vô tình thay đổi dấu `/`.

Ví dụ bằng Python **chỉ tạo chuỗi URL, không truy cập tài nguyên hay ký URL**:

~~~python
from urllib.parse import quote

bucket = "learning-lab-a"  # Ví dụ, tên bucket có thể không tồn tại.
region = "ap-southeast-1"
key = "courses/2026/Bài học 01.pdf"

# Encode từng segment, giữ / để mô phỏng prefix.
encoded_key = quote(key, safe="/")
url = f"https://{bucket}.oss-{region}.aliyuncs.com/{encoded_key}"
print(url)
~~~

Dùng **OSS SDK hoặc hàm tạo presigned URL** để xây URL có chữ ký, thay vì lấy kết quả `quote` rồi tự nối `Signature`. SDK xử lý canonical request, region, credential và query encoding theo phiên bản ký (khuyến nghị **Signature V4**).

### 7.3. Quy ước tránh lỗi đường dẫn

| Biến thể | Có cùng object không? | Giải thích |
| --- | --- | --- |
| `docs/Guide.pdf` vs `docs/guide.pdf` | **Không** | Key phân biệt hoa/thường |
| `images/a.png` vs `/images/a.png` | **Không hợp lệ theo quy tắc key** | Key không bắt đầu bằng `/` |
| `images/a.png` vs `images/a.png/` | **Không** | Ký tự `/` cuối cùng là một phần key |
| `a//b.txt` vs `a/b.txt` | **Không nên xem là một** | Chuỗi key khác; tool/frontend có thể chuẩn hóa không nhất quán |
| `reports/2026/a.pdf` vs `reports/2027/a.pdf` | **Không** | Key khác vì prefix khác |
| `oss://bucket/docs/a.pdf` vs HTTPS URL cùng bucket/key | **Cùng đối tượng logic nếu mapping đúng** | URI công cụ và URL HTTP khác cách truy cập |

Không dùng **string prefix match** lỏng lẻo để kiểm tra quyền nhiều tenant. Ví dụ chỉ kiểm tra key bắt đầu bằng `tenant-1` có thể vô tình bao gồm `tenant-10`. Hãy dùng prefix có ranh giới, ví dụ `tenants/tenant-1/` và chính sách RAM/bucket policy giới hạn tài nguyên tương ứng.

## 8. Truy cập OSS: endpoint, identity và permission là ba lớp

Để tải hoặc upload object, yêu cầu phải có cả:

1. **Network path/endpoint đúng:** domain, Region, DNS, VPC routing và TLS cho phép kết nối.
2. **Authentication hợp lệ:** RAM/STS, signature hoặc anonymous khi tài nguyên cho phép.
3. **Authorization phù hợp:** ACL/policy không từ chối thao tác `GetObject`, `PutObject` hoặc `ListObjects`.

~~~mermaid
flowchart TD
  REQ["Client yêu cầu object URL"] --> NET{"Endpoint + DNS + TLS hợp lệ?"}
  NET -->|"Không"| NETERR["Lỗi DNS/network/TLS/Region"]
  NET -->|"Có"| AUTH{"Có chứng thực hợp lệ hoặc public-read?"}
  AUTH -->|"Không"| UNAUTH["AccessDenied / Signature lỗi"]
  AUTH -->|"Có"| IAM{"RAM/bucket/object policy cho phép?"}
  IAM -->|"Không"| DENY["403 hoặc lỗi quyền tương ứng"]
  IAM -->|"Có"| KEY{"Key/version tồn tại và có thể đọc?"}
  KEY -->|"Không"| NOTFOUND["NoSuchKey / Not Found / delete marker"]
  KEY -->|"Có"| OK["Trả object + metadata"]
~~~

### 8.1. Bucket ACL và object ACL

| ACL | Tác động | Khuyến nghị |
| --- | --- | --- |
| **Private** | Chỉ owner và principal được ủy quyền mới đọc/ghi | **Mặc định nên chọn** |
| **Public-read** | Anonymous có thể đọc; chỉ principal được ủy quyền mới ghi | Chỉ dùng khi dữ liệu **thực sự công khai** |
| **Public-read-write** | Anonymous có thể đọc **và ghi** | **Không dùng** cho website/app thông thường |
| **Default** (chỉ object ACL) | Object kế thừa ACL của bucket | Hợp lý nếu chính sách chung của bucket phù hợp |

Theo tài liệu hiện hành, **Block Public Access được bật mặc định khi tạo bucket**, và **bucket ACL mặc định là private**. Muốn công khai dữ liệu phải đánh giá và cấu hình chính sách một cách có chủ đích. Đừng tắt Block Public Access chỉ để khiến một lệnh `curl` không ký thành công.

**RAM policy** kiểm soát danh tính trong tài khoản, còn **bucket policy** là resource-based policy có thể kiểm soát principal, action, resource và điều kiện. **Object ACL** áp dụng riêng từng object. Với hệ thống có dữ liệu riêng tư, ưu tiên **bucket private + policy tối thiểu + signed URLs khi cần**, hơn là công khai toàn bộ bucket.

### 8.2. Quyền cho những thao tác cơ bản

| Thao tác | Ví dụ OSS action | Khi nào cần |
| --- | --- | --- |
| Tạo bucket | `oss:PutBucket` | Admin/provisioning |
| Liệt kê bucket trong tài khoản | `oss:ListBuckets` | Console, inventory |
| Liệt kê object trong bucket | `oss:ListObjects` | Browse theo prefix |
| Tải nội dung object | `oss:GetObject` | Backend, người dùng được phép |
| Upload/tạo object | `oss:PutObject` | Upload service, client có STS |
| Xóa object | `oss:DeleteObject` | Dọn dữ liệu theo quyền và retention |
| Đọc thông tin bucket | `oss:GetBucketInfo` | Troubleshooting/monitoring |
| Chỉnh ACL/policy | Quyền quản trị OSS tương ứng | Chỉ admin có kiểm soát |

**Quyền đọc một object không luôn đồng nghĩa quyền liệt kê bucket.** Backend có `oss:GetObject` trên `acs:oss:*:*:bucket/prefix/*` có thể đọc một key đã biết nhưng không nhất thiết dùng được lệnh list nếu thiếu `oss:ListObjects` đối với bucket. Ngược lại, list được danh sách file không tự cấp quyền tải tất cả object.

Ví dụ **custom RAM policy chỉ đọc** một prefix cụ thể, dành cho dịch vụ có quyền đọc tài liệu bài giảng:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": [
        "acs:oss:*:*:learning-lab-a/courses/public/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["oss:ListObjects"],
      "Resource": [
        "acs:oss:*:*:learning-lab-a"
      ],
      "Condition": {
        "StringLike": {
          "oss:Prefix": ["courses/public/*"]
        }
      }
    }
  ]
}
~~~

Policy trên chỉ là **mẫu minh họa**: đổi tên bucket, điều kiện prefix và danh tính gắn policy theo nhu cầu thực tế. Không áp dụng trực tiếp trong production nếu chưa kiểm thử cú pháp và đánh giá những API hỗ trợ khác. Nếu ứng dụng chỉ cần đọc key đã biết, có thể **không cấp `ListObjects`**, giảm khả năng liệt kê tên object.

### 8.3. Presigned URL cho bucket private

Với ảnh hoặc PDF riêng tư, backend kiểm tra quyền ứng dụng trước rồi tạo **presigned GET URL** ngắn hạn. Người nhận URL có thể sử dụng nó trong thời gian hiệu lực theo quyền đã ký, nhưng **không được truyền AccessKey Secret** cho browser.

~~~mermaid
sequenceDiagram
  participant U as "Browser học viên"
  participant API as "Backend kiểm tra owner"
  participant OSS as "OSS private bucket"
  U->>API: GET /api/files/123/download
  API->>API: Xác minh auth, tenant, ACL ứng dụng
  API-->>U: Presigned URL TTL 5 phút
  U->>OSS: GET bucket-domain/key + signed query
  OSS-->>U: Dữ liệu object nếu signature/policy hợp lệ
~~~

**Chữ ký URL là quyền truy cập tạm thời theo URL**, không phải một “login session” riêng của người dùng. Ai có URL trong thời hạn có thể tải, nên hạn chế log URL đầy đủ, không chèn nó vào analytics bên thứ ba và tránh chia sẻ ngoài phạm vi được phép. Khi cần thu hồi sớm, phải thiết kế biện pháp thích hợp (thời hạn ngắn, đổi key/quyền, CDN token control, quy trình revoke) thay vì giả định có thể thu lại mọi URL đã phát.

Dùng **RAM role/STS** cho ECS, ACK, Function Compute và hệ thống backend khi có thể. Không hardcode AccessKey của tài khoản gốc hoặc RAM user dài hạn vào frontend/source code.

### 8.4. CORS không phải cơ chế phân quyền

Nếu SPA ở `https://app.example.com` gọi `https://media.example.com` hoặc OSS domain, browser sẽ kiểm tra **CORS**. Backend cần thiết lập AllowedOrigin/AllowedMethod/AllowedHeader phù hợp trên bucket hoặc tầng CDN.

- CORS cho phép hay chặn **browser JavaScript đọc response cross-origin**; nó **không thay thế** OSS authorization.
- `AllowedOrigin=*` không tự cho phép người ngoài tải object private nếu IAM/bucket policy vẫn yêu cầu chữ ký.
- Không cấu hình `*` bừa bãi cho các yêu cầu có credential; cần khai báo origin cụ thể và test preflight `OPTIONS` khi upload trực tiếp.
- Khi upload bằng signed POST/PUT hoặc STS, CORS, quyền `PutObject` và điều kiện trên object key phải **đồng thời** hợp lệ.

### 8.5. Bảo vệ transport và dữ liệu

- Ưu tiên **HTTPS**. Domain OSS mặc định hỗ trợ HTTPS; custom domain phải có TLS certificate ở OSS hoặc CDN tùy đường đi.
- Cân nhắc **bucket policy từ chối HTTP** nếu yêu cầu bảo mật cần ép HTTPS.
- Bật **server-side encryption** theo nhu cầu dữ liệu; xem quyền KMS khi dùng customer-managed keys.
- Theo dõi thay đổi bucket ACL, policy, KMS, domain và lifecycle qua ActionTrail/log.
- Không dùng một bucket public cho dữ liệu riêng của học viên chỉ vì frontend khó lấy URL; tách **public media** và **private submissions** ngay từ thiết kế.

## 9. Thực hành với OSS Console và ossutil 2.0

### 9.1. Điều kiện và phạm vi

Bài lab sử dụng:

| Hạng mục | Giá trị minh họa |
| --- | --- |
| Region | `ap-southeast-1` (Singapore) |
| Bucket | Một tên ngẫu nhiên hợp lệ như `learning-lab-oss-2026-a7f3` |
| Object key | `courses/17/notes.txt` |
| Nội dung | Tệp văn bản **không nhạy cảm** |
| ACL | **private** |
| Endpoint public | `oss-ap-southeast-1.aliyuncs.com` |
| Endpoint internal | `oss-ap-southeast-1-internal.aliyuncs.com` |
| Công cụ | **Alibaba Cloud CLI V3.0.304+ với `aliyun ossutil`**, hoặc ossutil 2.0 standalone |

Cần quyền RAM tạo bucket và thao tác object trong **tài khoản lab**. Chỉ tạo bucket trong môi trường được ủy quyền, theo dõi hóa đơn và không đưa dữ liệu khách hàng thật vào lab. **Không bật public-read chỉ để thử tải anonymous**.

### 9.2. Tạo bucket qua Console

1. Vào **OSS Console → Buckets → Create Bucket**.
2. Đặt tên duy nhất toàn hệ thống, chọn Region. Lưu ý **Region không thể đổi** sau khi tạo.
3. Dùng **Standard storage** cho lab; chọn redundancy theo Region và mục đích, tránh tự giả định mặc định LRS/ZRS của mọi trường hợp.
4. Đặt **ACL = Private** và giữ **Block Public Access = Enabled**.
5. Xem tính năng **Versioning**, lifecycle và encryption. Nếu không cần thử lịch sử object, để versioning theo thiết kế lab.
6. Tạo bucket, kiểm tra **Bucket Name**, **Region ID**, **Internet Access Domain Name** và **Internal Access Domain Name** trên trang Overview.
7. Ghi lại tên bucket thực sự đã được tạo; đừng sao chép bucket giả định vào lệnh khác.

### 9.3. Ví dụ CLI: upload, liệt kê, xem thông tin và download

Nếu dùng Alibaba Cloud CLI tích hợp ossutil 2.0, cần cấu hình profile/Region và credential hợp lệ theo hướng dẫn CLI. Trong hệ thống thực, ưu tiên RAM role hoặc STS; với lab chỉ dùng credential được ủy quyền và không in secret ra terminal/log.

Các lệnh sau dành cho **Bash trên Linux/macOS**. Hãy thay `BUCKET` bằng **tên bucket vừa tạo**:

~~~bash
# Ví dụ: sửa giá trị cho bucket THẬT trong môi trường được phép.
BUCKET="learning-lab-oss-2026-a7f3"

# Kiểm tra phiên bản CLI; lệnh sau yêu cầu CLI hỗ trợ 'aliyun ossutil'.
aliyun version

# Tạo file test cục bộ, không có dữ liệu cá nhân.
printf 'OSS bucket/object/key/endpoint lab\n' > oss-lab-note.txt

# Tải file lên với object key có prefix.
aliyun ossutil cp ./oss-lab-note.txt "oss://$BUCKET/courses/17/notes.txt"

# Liệt kê object trong prefix.
aliyun ossutil ls "oss://$BUCKET/courses/17/" --recursive

# Đọc metadata và loại object.
aliyun ossutil stat "oss://$BUCKET/courses/17/notes.txt"

# Tải object về bản local khác để so byte.
aliyun ossutil cp "oss://$BUCKET/courses/17/notes.txt" ./notes-from-oss.txt

# So sánh bằng công cụ local; nếu giống nhau sẽ không có output.
cmp oss-lab-note.txt notes-from-oss.txt
~~~

**Không chạy lại `cp` vào một object key đang dùng ở production** chỉ để thử: upload cùng key có thể **ghi đè current object** nếu versioning không bật. Đối với ứng dụng thực, tạo key bất biến hoặc kiểm soát overwrite và phiên bản theo yêu cầu.

**Cú pháp khác nhau theo công cụ:** nếu cài ossutil standalone, dùng `ossutil cp ...` thay cho `aliyun ossutil cp ...`. Alibaba Cloud CLI đời cũ có `aliyun oss` (ossutil 1.0), một số tham số, default signature và lệnh khác; không trộn script giữa hai phiên bản mà không kiểm thử.

### 9.4. Kiểm tra private URL và tạo signed URL

Từ máy có thể kết nối Internet, kiểm tra URL **không ký**:

~~~bash
# Thay bucket bằng bucket thực, object đã upload; KHÔNG đổi ACL.
curl -I "https://$BUCKET.oss-ap-southeast-1.aliyuncs.com/courses/17/notes.txt"
~~~

Với object **private**, request anonymous thường bị từ chối. Không coi `403 AccessDenied` là lỗi network nếu tên bucket và endpoint đã phân giải đúng; đây có thể là **kết quả bảo mật mong đợi**.

Tạo **presigned GET URL** với hiệu lực ngắn, bằng **ossutil 2.0**:

~~~bash
# Xuất URL có chữ ký; không công khai output trong log hoặc ticket.
aliyun ossutil presign "oss://$BUCKET/courses/17/notes.txt" --expires-duration 5m
~~~

Sao chép URL do công cụ trả về và thử tải trong giới hạn hợp lệ. Khi hết hạn, cùng URL có thể bị từ chối dù object vẫn tồn tại. **Không sửa key, Region, HTTP method hoặc tham số query sau khi ký**; những thay đổi đó có thể dẫn đến `SignatureDoesNotMatch` hoặc lỗi signature khác.

Lưu ý khác biệt giữa `GET` và `HEAD`: URL được ký cho phương thức GET **không nhất thiết hợp lệ cho HEAD**. Đừng chỉ dùng `curl -I` (HEAD) để phán đoán một presigned **GET** URL hỏng; thử GET đúng method bằng công cụ phù hợp.

### 9.5. Kiểm thử internal endpoint từ ECS cùng Region

Chỉ khi có ECS trong Alibaba Cloud cùng Region và quyền hợp lệ:

1. Xác định **OSS internal endpoint** ở phần Overview của bucket.
2. Cấu hình SDK/ossutil sử dụng endpoint `https://oss-ap-southeast-1-internal.aliyuncs.com` theo cách của phiên bản SDK/CLI đó.
3. Đọc cùng key bằng SDK/ossutil với credential có quyền `GetObject`.
4. Ghi nhận kết nối, thời gian và traffic, đối chiếu với public endpoint.
5. Từ **laptop ngoài Alibaba Cloud**, không mong `-internal` truy cập công khai như public domain.

Một endpoint private **không tự cho phép** máy on-premises đi đến OSS; muốn dùng qua CEN/peering phải xem yêu cầu route/VIP CIDR và DNS của sản phẩm.

### 9.6. Khi kết thúc lab

Dọn dữ liệu có kiểm soát; không xóa bucket dùng chung. Chỉ khi xác nhận đây là **bucket riêng của lab** và không có dependency:

~~~bash
# THAO TÁC XÓA: chỉ áp dụng cho bucket lab do chính bạn tạo.
aliyun ossutil rm "oss://$BUCKET/courses/17/notes.txt"

# Xác minh bucket không còn object, incomplete multipart parts,
# các version cũ/delete markers và tài nguyên phụ thuộc.
aliyun ossutil ls "oss://$BUCKET" --recursive

# Chỉ xóa bucket nếu thật sự rỗng và không còn người dùng khác.
# aliyun ossutil rb "oss://$BUCKET"
~~~

Việc xóa object trong bucket bật **versioning** có thể chỉ tạo delete marker; **các version lịch sử vẫn tiếp tục phát sinh phí**. Kiểm tra Billing, lifecycle, multipart parts và resource retention trước khi kết thúc. Không tự xóa bucket production theo hướng dẫn của một bài lab.

## 10. Thiết kế bucket, key và endpoint cho nền tảng học tập

### 10.1. Tách phạm vi truy cập bằng bucket

Một mô hình minh họa:

| Bucket | Dữ liệu | ACL | Cách truy cập |
| --- | --- | --- | --- |
| `learning-public-assets-prod` | Thumbnail, cover, CSS/JS công khai | Private hoặc public-read có kiểm soát theo kiến trúc CDN | Custom domain/CDN, policy phù hợp |
| `learning-lesson-content-prod` | Video bài giảng có bản quyền, PDF khóa học | Private | Backend kiểm tra license; phát URL có chữ ký hoặc CDN token |
| `learning-submissions-prod` | Bài tập và tệp riêng của học viên | **Private + Block Public Access** | Backend/worker có RAM role; signed GET/PUT theo quyền |
| `learning-backups-prod` | Backup database và nội dung quan trọng | **Private + encryption + retention** | Chỉ automation/khôi phục được phê duyệt |
| `learning-oss-lab-*` | File thử nghiệm | Private | Console/ossutil trong tài khoản lab |

Không nhất thiết tạo bucket riêng cho từng người dùng; điều đó gây khó quản lý quota và policy. Thường dùng **một số bucket theo loại dữ liệu/Region/môi trường**, rồi chia bằng prefix/tenant ID và RAM/bucket policy. Khi yêu cầu cô lập pháp lý hoặc quản trị rất cao, có thể tách bucket hoặc tài khoản theo tenant.

### 10.2. Mẫu quy ước key

~~~text
courses/
  {courseId}/
    lessons/{lessonId}/
      originals/{assetId}-{version}.mp4
      thumbnails/{assetId}-320.webp
      captions/{language}/{assetId}.vtt

tenants/
  {tenantId}/
    submissions/{submissionId}/
      {objectId}.pdf

system/
  exports/{date}/{jobId}.csv
  audit/{yyyy}/{mm}/{dd}/{eventId}.jsonl
~~~

Những dấu `{...}` là placeholder nghiệp vụ do ứng dụng sinh ra; không để người dùng gửi trực tiếp `tenantId` tùy ý mà không kiểm tra quyền. Nên lưu **bucket + key + owner + object version** vào bảng metadata thay vì chỉ lưu một URL có chữ ký rồi không thể sử dụng sau khi TTL hết.

Khi upload trực tiếp từ browser:

1. Browser đăng nhập vào backend và yêu cầu quyền upload.
2. Backend xác minh tenant, loại file, giới hạn dung lượng và sinh **object key server-side**.
3. Backend cấp STS hoặc signed upload request được giới hạn **bucket/key, TTL, content-type/size** theo cơ chế được chọn.
4. Browser upload đến OSS; nếu cross-origin thì CORS phải đúng.
5. Backend kiểm tra object đã upload, scan/validate theo chính sách, rồi chuyển trạng thái `PENDING → READY` và phát URL đọc phù hợp.
6. Không dùng original filename làm khóa quyền, không tin Content-Type do client tự gửi.

### 10.3. Chọn endpoint theo tác vụ

| Luồng | Endpoint/đường phân phối nên cân nhắc | Ghi chú |
| --- | --- | --- |
| ECS Spring Boot cùng Region đọc/ghi object | **OSS internal endpoint** | IAM vẫn cần; không tự miễn phí mọi API và request |
| Người dùng xem ảnh công khai | **Custom domain + CDN** | HTTPS, cache key, object visibility và forced-download policy |
| Học viên tải tài liệu private | **Signed URL** trên OSS/custom domain hoặc token CDN phù hợp | Kiểm tra quyền trước, TTL ngắn, không log URL |
| User upload trực tiếp | Public OSS endpoint/custom domain phù hợp, signed POST/PUT hoặc STS | CORS, policy key prefix, kiểm soát file |
| Người dùng xa Region upload video lớn | **Transfer acceleration** nếu thực sự hiệu quả | Phải bật; có chi phí thêm, benchmark trước |
| Ứng dụng có IPv6-only connectivity | **Dual-stack endpoint** nếu Region hỗ trợ | Kiểm tra DNS, route và SDK |
| Hạ tầng cần private network isolation | **PrivateLink** theo hỗ trợ | Endpoint/policy và phí riêng |

## 11. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách điều tra |
| --- | --- | --- |
| Tạo bucket báo tên đã tồn tại | Tên trùng bucket của tài khoản khác trên OSS | Đổi tên thêm hậu tố duy nhất |
| Tạo bucket báo invalid name | Dùng chữ hoa, dấu gạch dưới, ký tự đặc biệt, sai độ dài | Quy tắc `a-z`, số, `-`, 3–63 ký tự |
| SDK gọi sai Region | Endpoint không khớp Region bucket hoặc V4 signing region | Xem Region ID và endpoint từ OSS Console, cấu hình lại client |
| URL trả `NoSuchBucket` | Hostname gõ sai hoặc bucket không tồn tại | Kiểm tra bucket name, domain, Region |
| URL trả `NoSuchKey` / 404 | Object key khác ký tự hoa/thường, prefix/key sai, current version là delete marker | List đúng prefix/versions với quyền phù hợp |
| `AccessDenied` / 403 | Bucket private, Block Public Access, thiếu RAM/bucket policy, sai phương thức yêu cầu | Xác minh auth + policy, không bật public bừa bãi |
| `SignatureDoesNotMatch` | Sai secret/region/canonical path, URL bị encode lại, thay query sau khi ký | Sinh lại bằng SDK/ossutil V4, giữ nguyên URL/method |
| `PublicEndpointForbidden` | Chính sách default public endpoint trên bucket ở Region Trung Quốc đại lục đối với nhóm người dùng bị ảnh hưởng | Dùng custom domain/CNAME theo tài liệu |
| Trình duyệt download ảnh thay vì hiển thị | `x-oss-force-download`, `Content-Disposition: attachment` hoặc MIME sai | Kiểm tra response headers, map custom domain cho preview |
| DNS custom domain đã trỏ nhưng truy cập lỗi | Chưa map domain với bucket, sai CNAME target, TLS cert lỗi hoặc DNS TTL | Map trước, kiểm tra DNS, HTTPS và host |
| HTTPS lỗi chứng chỉ | Custom domain không có cert hoặc cert không khớp | Cấu hình certificate tại OSS/CDN tương ứng |
| ECS không kết nối `-internal` | ECS ở Region khác, DNS/route/VIP CIDR sai | Kiểm tra Region, private DNS, route, security group |
| Browser báo CORS nhưng cURL/signed URL dùng được | CORS origin/method/header/preflight chưa đúng | Kiểm tra preflight OPTIONS, AllowedOrigin/Methods/Headers |
| List thấy key nhưng không tải object | Có `ListObjects` nhưng thiếu `GetObject`, key riêng bị deny | Kiểm tra hành động, resource ARN và condition |
| Upload làm file cũ biến mất | Ghi đè cùng key khi versioning disabled | Dùng key bất biến, bật versioning/backup phù hợp |
| Đã xóa key nhưng phí storage còn | Bucket bật versioning, noncurrent versions hoặc multipart parts tồn tại | Kiểm tra versions/delete markers/lifecycle |
| Thông số ETag không khớp MD5 local | Multipart upload, encryption hoặc xử lý ảnh | Dùng checksum thích hợp, không xem ETag luôn là MD5 |
| CDN vẫn trả file cũ | URL không đổi, TTL cache chưa hết | Key/version mới hoặc purge theo kế hoạch |
| Lỗi download object ở Archive/Cold Archive | Object cần restore và có latency/chi phí retrieval | Kiểm tra storage class, yêu cầu restore phù hợp |
| AccessKey bị lộ qua frontend | Đưa AK/SK vào JavaScript hoặc signed URL vào log analytics | Thu hồi credential, dùng STS/signed URL ngắn hạn, audit |

**Thứ tự chẩn đoán nên dùng:** **bucket tồn tại? → key và version đúng? → Region/endpoint đúng? → DNS/TLS kết nối được? → authentication và permissions? → storage class/restore? → CORS/browser headers? → CDN cache?**. Luôn ghi nhận **HTTP status, OSS error code và Request ID** khi có để tìm lỗi chính xác; không chỉ nhìn thông báo “file không mở được”.

## 12. Giám sát, chi phí và nguyên tắc vận hành

### 12.1. Chi phí OSS đến từ những đâu?

Tùy loại bucket/storage class và Region, chi phí có thể bao gồm:

- **Storage capacity**: bytes lưu trữ theo thời gian, kể cả **historical versions**.
- **Requests**: PUT, GET, LIST, multipart và các API liên quan theo chính sách.
- **Data transfer**: outbound Internet/đường truyền liên Region/CDN theo luồng.
- **Retrieval/restore**: với Infrequent Access/Archive/Cold Archive có thể có phí và thời gian xử lý khác Standard.
- **Transfer acceleration/CDN**: chi phí riêng khi bật.
- **Snapshots/logging/KMS/monitoring**: dịch vụ bổ sung theo cấu hình.
- **Incomplete multipart uploads**: các part chưa complete có thể vẫn lưu và phát sinh phí.

**Internal OSS traffic** trong điều kiện hỗ trợ thường không tính phí outbound như Internet traffic, nhưng **không có nghĩa mọi thao tác OSS nội bộ miễn phí**: phí storage và request vẫn có thể áp dụng. Giá và quota phải kiểm tra trên Billing/OSS Console theo Region và loại tài nguyên đang dùng.

### 12.2. Các metric/kiểm tra nên có

| Nhóm | Câu hỏi cần theo dõi |
| --- | --- |
| **Storage** | Tổng bytes, số object, loại storage class, tỷ lệ version cũ |
| **Traffic** | Outbound Internet, CDN cache hit, cross-region transfer, download spikes |
| **Request volume** | GET/PUT/LIST và tỷ lệ 4xx/5xx, retry storms |
| **Security** | Bucket nào thay ACL/policy, Block Public Access có bị tắt không? |
| **Domain/TLS** | Custom domain/CNAME hợp lệ, certificate sắp hết hạn? |
| **Data integrity** | Checksum có đúng, restore kiểm thử có thành công? |
| **Lifecycle** | Object cũ, noncurrent versions, incomplete multipart upload đã được dọn chưa? |
| **Cost** | Storage/egress/request/acceleration/CDN tăng đột biến ở bucket nào? |
| **Application** | Key mapping trong database, uploads đang PENDING lâu, signed URL lỗi? |

Dùng **CloudMonitor/OSS logging/ActionTrail** và hệ thống application metrics phù hợp; đặt cảnh báo theo bucket/đường phân phối. Tránh ghi toàn bộ signed URL, AccessKey hoặc dữ liệu riêng tư vào log tập trung.

### 12.3. Checklist bảo mật khi bàn giao OSS

- Bucket có **owner, Region và purpose** rõ ràng.
- Bucket private mặc định; public-read chỉ cho dữ liệu đã phân loại công khai.
- Không dùng `public-read-write`; Block Public Access chỉ được chỉnh sau review.
- RAM role/STS với quyền tối thiểu theo bucket/prefix và hành động.
- HTTPS và custom domain certificate hợp lệ.
- CORS chỉ mở origin/method cần thiết, không dùng nó làm cơ chế auth.
- KMS/at-rest encryption, lifecycle/retention phù hợp.
- Versioning/backup được chọn theo yêu cầu khôi phục, có thử restore.
- Trước khi đổi tên bucket/Region, có kế hoạch **migrate**, DNS cutover và đối soát object.
- Billing alert, log retention và quy trình thu hồi credential.

## 13. Bài tập tình huống và câu hỏi tự kiểm tra

### Tình huống: hệ thống quản lý bài giảng và bài nộp

Một nền tảng giáo dục triển khai Spring Boot trên ECS Singapore. Hệ thống có:

- **100.000 tệp ảnh/thumbnail** được phép hiển thị công khai trên web và mobile.
- **20.000 video bài giảng** chỉ dành cho người đã mua khóa học.
- **Bài nộp và hồ sơ học viên** tuyệt đối không được truy cập anonymous.
- ECS và backend cùng Region với OSS; học viên ở nhiều quốc gia.
- Yêu cầu: tối ưu hiệu năng, có CDN khi phù hợp, có audit và hạn chế chi phí.

**Nhiệm vụ thực hiện:**

1. Đề xuất **số bucket** và mục đích mỗi bucket: public assets, paid content, private submissions, backup; giải thích vì sao không cần một bucket cho từng user.
2. Chọn Region và lý do; nêu những việc cần làm nếu phải chuyển bucket sang Region khác.
3. Thiết kế quy tắc tên bucket hợp lệ và ví dụ ba key: avatar, video bài học, bài nộp của tenant.
4. Giải thích **`courses/2026/17/intro.mp4`** là key hay một cấu trúc thư mục vật lý.
5. Viết **public endpoint, internal endpoint, bucket domain và URL object** cho bucket mẫu tại `ap-southeast-1`.
6. Đề xuất luồng **ECS → OSS internal endpoint** và **mobile → CDN/custom domain**; trình bày cách kiểm tra chênh lệch băng thông và chi phí.
7. Tạo sơ đồ xác thực cho video trả phí: backend kiểm tra quyền mua khóa học, phát signed URL hạn ngắn, client tải object private.
8. Chọn policy/RAM scope chỉ cho phép backend đọc prefix `courses/paid/*`; phân biệt quyền `ListObjects` và `GetObject`.
9. Nêu cách browser upload thẳng vào OSS mà không đưa AccessKey dài hạn vào JavaScript; cần CORS và kiểm tra file ra sao.
10. Thử lỗi `403` khi GET object private không ký và chứng minh không cần đổi ACL để khắc phục.
11. Phân tích sự khác biệt giữa **object metadata Content-Type**, **Content-Disposition** và **chính sách forced download của domain OSS mặc định**.
12. Lập kế hoạch lifecycle/versioning để phòng xóa nhầm mà vẫn không để các bản cũ tích lũy chi phí vô hạn.

### Tiêu chí đạt

| Tiêu chí | Bằng chứng |
| --- | --- |
| **Kiến trúc đúng** | Phân biệt OSS object, ECS disk, NAS; dùng bucket cho đúng phạm vi |
| **Key** | Chuỗi UTF-8 có phân biệt hoa/thường, không nhầm thư mục ảo với Linux folder |
| **Endpoint** | Tách Region ID, public/internal service endpoint, bucket hostname và URL |
| **Bảo mật** | Private bucket, RAM least privilege, signed URL ngắn hạn, không AK/SK ở browser |
| **Tích hợp** | ossutil upload/list/stat/download, CORS, DNS/CNAME và HTTPS |
| **Vận hành** | Có versioning, lifecycle, cost monitoring, handling 403/404, khôi phục |
| **Tính đúng** | Không nhầm domain công cộng với quyền public; hiểu forced download |

### Câu hỏi tự kiểm tra

1. Bucket có thể đổi tên và Region trực tiếp sau khi tạo không?
2. Bucket name có phân biệt chữ hoa chữ thường không, và cho phép dấu `_` không?
3. OSS có lưu object thực sự trong folder `courses/17/` như Linux không?
4. `notes/Guide.pdf` có bằng `notes/guide.pdf` không?
5. Một object được xác định bởi những phần nào?
6. Điểm khác nhau giữa service endpoint và bucket domain là gì?
7. Laptop ngoài Alibaba Cloud có nên gọi OSS `-internal` endpoint không?
8. Public endpoint có nghĩa tất cả object đọc không cần auth không?
9. Bật CORS có cấp quyền `GetObject` cho một RAM principal không?
10. Vì sao không nên dùng presigned URL làm định danh tệp lâu dài trong database?
11. Nếu cùng key được upload khi versioning disabled, chuyện gì xảy ra?
12. Versioning enabled và xóa object không chỉ định version có luôn xóa bytes vĩnh viễn không?
13. Vì sao ảnh có `Content-Type: image/jpeg` vẫn có thể bị tải về khi dùng domain OSS mặc định?
14. Hệ thống cần phục vụ ảnh trực tiếp trên trình duyệt bằng domain riêng, những bước DNS/TLS nào phải có?
15. Tại sao `oss://bucket/key` không phải URL web hợp lệ?
16. Vì sao nên lưu byte checksum riêng nếu tải object qua multipart upload?

**Định hướng đáp án:** (1) không, tạo bucket mới và migrate; (2) chỉ chữ thường/số/gạch ngang, không dùng `_`; (3) namespace object thường phẳng, slash là prefix; (4) không, key case-sensitive; (5) bucket + key, thêm version nếu cần; (6) endpoint định vị dịch vụ vùng, bucket domain thêm tên bucket; (7) không; (8) không; (9) không; (10) URL hết hạn và chứa chữ ký; (11) ghi đè; (12) thường tạo delete marker, lịch sử vẫn giữ; (13) policy forced download; (14) map domain, CNAME, certificate phù hợp; (15) là URI của SDK/tool; (16) ETag không phải lúc nào là MD5.

## 14. Tổng kết và tài liệu tham khảo

**Bucket** là ranh giới lưu trữ/quản trị có tên và Region; **object** chứa bytes, key và metadata; **key** định danh object trong bucket và có thể dùng `/` để mô phỏng prefix; **endpoint** định tuyến request đến OSS qua mạng public, internal, tăng tốc hoặc domain tùy chỉnh. Một URL đúng vẫn cần quyền truy cập phù hợp. Trong ứng dụng thật, sử dụng bucket private, RAM/STS, signed URL có TTL hợp lý, CORS đúng, custom domain/CDN khi phát file công khai, và quản lý versioning/lifecycle để cân bằng an toàn, hiệu năng, chi phí.

### Tài liệu chính thức Alibaba Cloud (đối chiếu theo phiên bản hiện hành)

- [OSS — What is OSS?](https://www.alibabacloud.com/help/en/oss/user-guide/what-is-oss)
- [OSS — Bucket overview](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-overview)
- [OSS — Bucket naming conventions](https://www.alibabacloud.com/help/en/oss/user-guide/bucket-naming-conventions)
- [OSS — Create a bucket](https://www.alibabacloud.com/help/en/oss/user-guide/create-a-bucket-4)
- [OSS — Object overview and object key rules](https://www.alibabacloud.com/help/en/oss/user-guide/object-overview)
- [OSS — Regions and endpoints](https://www.alibabacloud.com/help/en/oss/user-guide/regions-and-endpoints)
- [OSS — Access OSS using endpoints and bucket domain names](https://www.alibabacloud.com/help/en/oss/user-guide/access-oss-via-bucket-domain-name)
- [OSS — Initiate RESTful API requests](https://www.alibabacloud.com/help/en/oss/developer-reference/overview-24)
- [OSS — Access OSS using a custom domain name](https://www.alibabacloud.com/help/en/oss/user-guide/access-buckets-via-custom-domain-names)
- [OSS — Access OSS over HTTPS](https://www.alibabacloud.com/help/en/oss/user-guide/access-oss-by-https-protocol)
- [OSS — Bucket ACL](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-acl)
- [OSS — Object ACL](https://www.alibabacloud.com/help/en/oss/user-guide/object-acl)
- [OSS — Access control overview](https://www.alibabacloud.com/help/en/oss/user-guide/permissions-and-access-control-overview)
- [OSS — Enable bucket versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78)
- [OSS — Manage versioned objects](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket)
- [Alibaba Cloud CLI — Manage OSS resources with ossutil 2.0](https://www.alibabacloud.com/help/en/cli/use-alibaba-cloud-cli-to-manage-oss-data)
- [OSS — ossutil cp upload/download](https://www.alibabacloud.com/help/en/oss/developer-reference/cp-upload-download-and-copy-files/)
- [OSS — ossutil presign](https://www.alibabacloud.com/help/en/oss/developer-reference/presign-generate-presigned-url)
- [OSS — OSS default domain forced downloads](https://www.alibabacloud.com/help/en/oss/how-to-ensure-an-object-is-previewed-when-you-access-the-object)
- [OSS — Delete buckets and stop billing](https://www.alibabacloud.com/help/en/oss/user-guide/delete-buckets)
