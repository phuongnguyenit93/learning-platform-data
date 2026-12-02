# STS AssumeRole và vòng đời thông tin xác thực tạm thời

## 1. Bài toán: ứng dụng cần gọi API cloud mà không giữ khóa dài hạn

Trong một ứng dụng triển khai trên Alibaba Cloud, backend có thể cần tải tệp lên Object Storage Service (OSS), tra cứu thông tin ECS, ghi thông điệp hoặc tự động hóa tài nguyên. Để gọi các API Alibaba Cloud được bảo vệ, ứng dụng phải chứng minh **danh tính** và **quyền**. Cách đơn giản nhưng rủi ro là tạo một AccessKey lâu dài, lưu trong file cấu hình và cấp nhiều quyền để khỏi gặp lỗi.

Nếu AccessKey đó lọt vào Git, image container, log hoặc máy phát triển, bên thứ ba có thể tiếp tục sử dụng cho đến khi khóa bị vô hiệu hóa. Quyền càng rộng và thời gian tồn tại càng dài thì phạm vi ảnh hưởng càng lớn. **Security Token Service (STS) với `AssumeRole`** giải quyết một phần quan trọng của vấn đề bằng cách phát hành **bộ thông tin xác thực tạm thời** cho một phiên sử dụng RAM role, với quyền và thời điểm hết hạn đã xác định.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học triển khai và vận hành ứng dụng Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless, sự kiện, giám sát và chi phí. Bài thuộc chương **Danh tính và phân quyền RAM** này tập trung vào cách một ứng dụng nhận, dùng, gia hạn và xử lý sự cố liên quan đến credential tạm thời; đây là thành phần nền tảng của kiến trúc an toàn khi mở rộng hoặc tự động triển khai.

Sau bài học, người học có thể:

- Giải thích khác nhau giữa **RAM role**, **trust policy**, **permission policy**, **STS AssumeRole** và **session credential**.
- Mô tả điều kiện để một principal được assume role, kể cả kịch bản liên account.
- Nhận biết ý nghĩa `AccessKeyId`, `AccessKeySecret`, `SecurityToken` và `Expiration` trong kết quả STS.
- Thiết kế vòng đời credential từ cấp phát, cache, sử dụng, refresh, hết hạn đến ứng cứu lộ thông tin.
- Chọn mô hình nhận quyền phù hợp cho ECS, container, serverless, CI/CD và luồng upload trình duyệt.
- Chẩn đoán lỗi `AccessDenied`, token hết hạn, clock skew, policy sai và lỗi làm mới credential.

## 2. Các khái niệm cốt lõi

| Thành phần | Vai trò | Lưu ý |
|---|---|---|
| **Alibaba Cloud account** | Phạm vi sở hữu tài nguyên và quản trị RAM | Có thể là account nguồn hoặc account đích trong liên account |
| **RAM user** | Danh tính thường dành cho người dùng hoặc một tác nhân cụ thể | Có thể có credential dài hạn, nhưng nên tránh dùng khi có cơ chế ngắn hạn phù hợp |
| **RAM role** | Danh tính có thể được principal hợp lệ đảm nhận trong một phiên | Role không tự có một cặp AccessKey cố định để phát cho ứng dụng |
| **Trust policy / AssumeRole policy** | Quy định **ai** được phép nhận vai trò | Áp dụng cho role ở account đích; cần kiểm tra principal và điều kiện |
| **Permission policy** | Quy định **role được làm gì** trên tài nguyên | Quyền hiệu lực còn chịu giới hạn bởi các chính sách liên quan |
| **STS `AssumeRole`** | API xin một phiên dùng RAM role | STS xác minh yêu cầu và trả credential ngắn hạn nếu được phép |
| **Session policy** | Chính sách giới hạn thêm quyền của một phiên, nếu truyền vào | Không thể mở rộng vượt quá quyền role có sẵn |
| **Temporary credentials** | `AccessKeyId` + `AccessKeySecret` + `SecurityToken` + hạn dùng | Phải sử dụng **đủ ba giá trị xác thực** khi ký/gọi API được hỗ trợ |

**Phân biệt rất quan trọng:** AssumeRole là một **thao tác nhận danh tính tạm thời**; role là **đối tượng IAM có sẵn**; token STS là **thành phần credential của phiên**, không phải mật khẩu database, token đăng nhập người dùng cuối hay một refresh token.

Ví dụ, backend cần `oss:PutObject` để ghi ảnh vào một bucket. RAM role mang quyền ghi object giới hạn; STS phát thông tin xác thực dùng role đó; Alibaba Cloud OSS kiểm tra chữ ký yêu cầu, session token và quyền khi backend gọi API. Việc dùng STS không thay thế xác thực người dùng đã đăng nhập vào website.

## 3. Điều kiện để AssumeRole thành công

Muốn principal A assume role B, phải xét **hai mặt**:

1. **Role B tin cậy A:** trust policy/assume-role policy của B nhận diện đúng principal và thỏa mọi điều kiện.
2. **A được quyền gọi `sts:AssumeRole` đối với B:** khi principal thuộc loại cần permission policy từ phía gọi, chính sách phải cho phép hành động trên role đích; các cơ chế chặn quyền ở tổ chức/account cũng phải cho phép.

Sau khi AssumeRole thành công, **permission policy gắn với B** quyết định các thao tác API mà phiên có thể thực hiện, kết hợp với session policy (nếu được hỗ trợ và cung cấp), resource policy và các giới hạn áp dụng khác. Được AssumeRole thành công **không có nghĩa** có quyền tùy ý truy cập tài nguyên.

```mermaid
flowchart LR
    A["Principal A: người dùng, ứng dụng hoặc pipeline"]
    Q["Gọi STS AssumeRole"]
    T{"Trust policy của role B cho phép?"}
    P{"Quyền sts:AssumeRole và điều kiện khác đạt?"}
    C["STS cấp credential tạm thời của role B"]
    E{"API tài nguyên có được phép?"}
    R["OSS / ECS / dịch vụ khác"]
    X["Từ chối"]
    A --> Q --> T
    T -- "Có" --> P
    T -- "Không" --> X
    P -- "Có" --> C --> E
    P -- "Không" --> X
    E -- "Có" --> R
    E -- "Không" --> X
```

### 3.1. Ví dụ policy phía caller

Giả sử pipeline trong account nguồn được phép assume đúng một role deploy thuộc account đích. Policy sau minh họa ý định giới hạn quyền của **principal gọi**:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["sts:AssumeRole"],
      "Resource": [
        "acs:ram::<TARGET_ACCOUNT_ID>:role/commerce-deploy-test"
      ]
    }
  ]
}
```

Các giá trị `<TARGET_ACCOUNT_ID>` là **placeholder**, phải thay bằng account/role thật. Đây là policy minh họa; cần xác minh ARN, tên action, điều kiện và cách áp policy theo tài liệu dịch vụ đang dùng. Không dùng ký tự `*` để mở quyền AssumeRole trên mọi role nếu không có nhu cầu thật.

### 3.2. Trust policy của role đích

Phía account đích cần cấu hình role chỉ tin cậy principal được chỉ định. Ví dụ dưới đây mô tả **hình dạng** của chính sách trust khi tin cậy một RAM user được định danh từ account nguồn:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "RAM": [
          "acs:ram::<SOURCE_ACCOUNT_ID>:user/ci-deploy"
        ]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

Trên thực tế principal có thể thuộc loại khác như RAM role, account hoặc một loại định danh liên kết được Alibaba Cloud hỗ trợ. Cú pháp, điều kiện trust và cách ủy quyền giữa loại principal khác nhau phải được kiểm chứng cho kịch bản cụ thể. Nếu trust cả một account, ví dụ bằng principal account-level, hãy nhận thức rằng phạm vi trust có thể rộng hơn một user; khi đó **kiểm tra policy phía caller** và các điều kiện bổ sung là thiết yếu.

### 3.3. Permission policy của role đích

Trust chỉ trả lời “ai được nhận role”. Role còn cần chính sách cho phép đúng thao tác nghiệp vụ, ví dụ upload object vào thư mục riêng của bucket:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:PutObject"],
      "Resource": [
        "acs:oss:*:*:commerce-media/uploads/*"
      ]
    }
  ]
}
```

Ví dụ này cấp quyền ghi object trong prefix `uploads/` của bucket `commerce-media`. Nó không có quyền liệt kê bucket, đọc object, xóa object hoặc thay đổi cấu hình bucket. Trước khi dùng thực tế, cần kiểm tra **action có hỗ trợ phạm vi Resource và điều kiện dự định hay không**, policy ở bucket, yêu cầu mã hóa và đặc điểm API OSS đang gọi. Nếu một SDK cần thêm thao tác phụ trợ, cấp bổ sung có kiểm soát sau khi xác minh bằng log.

## 4. Luồng AssumeRole từ lúc yêu cầu đến lúc gọi dịch vụ

```mermaid
sequenceDiagram
    autonumber
    participant App as Ứng dụng / CI
    participant Base as Nguồn identity hợp lệ
    participant STS as Alibaba Cloud STS
    participant RAM as RAM & chính sách
    participant OSS as Dịch vụ OSS

    App->>Base: Nhận credential nguồn qua provider
    Base-->>App: Identity/credential nguồn
    App->>STS: AssumeRole(RoleArn, RoleSessionName, DurationSeconds...)
    STS->>RAM: Kiểm tra trust, quyền và điều kiện
    RAM-->>STS: Cho phép / từ chối
    STS-->>App: AccessKeyId, AccessKeySecret, SecurityToken, Expiration
    App->>OSS: Yêu cầu API được ký kèm SecurityToken
    OSS-->>App: Kết quả hoặc AccessDenied
    Note over App,STS: Trước hạn dùng: xin phiên mới, thay credential đang dùng
```

Diễn giải:

1. Ứng dụng khởi tạo **nguồn danh tính ban đầu** đáng tin cậy, chẳng hạn RAM role gắn với tài nguyên tính toán, đăng nhập liên kết hoặc một principal cho hệ thống CI. Nếu platform đã cấp role mong muốn bằng credential provider tự động, có thể **không cần ứng dụng tự gọi AssumeRole**.
2. Principal gửi yêu cầu STS có chữ ký hợp lệ, chỉ rõ role đích và tên phiên.
3. STS kiểm tra trust, quyền và các điều kiện liên quan.
4. Nếu thành công, STS trả bộ credential tạm thời và `Expiration` theo UTC.
5. Client dùng credential đó để gọi API thuộc phạm vi role. Các API tiếp tục thực hiện kiểm tra quyền, bao gồm resource/bucket policy nếu liên quan.
6. Trước khi hết hạn, client/provider cần nhận phiên mới và chuyển sang credential mới. Bộ credential cũ tự hết hạn; không gia hạn trực tiếp các giá trị cũ bằng một “refresh token” riêng.

Tên phiên (`RoleSessionName`) có thể xuất hiện trong thông tin chủ thể giả định và audit. Chọn tên hỗ trợ truy vết như `commerce-api-prod` hoặc `deploy-build-1842`, **không** đặt email, token, số thẻ hoặc dữ liệu nhạy cảm vào đó.

## 5. Tham số và kết quả của AssumeRole

### 5.1. Các trường thường cần quan tâm

| Trường yêu cầu | Ý nghĩa | Cách dùng an toàn |
|---|---|---|
| `RoleArn` | ARN của RAM role cần nhận | Cố định/allowlist theo môi trường; không để người dùng tùy ý truyền ARN bất kỳ |
| `RoleSessionName` | Tên nhận diện phiên | Ngắn, có cấu trúc, hỗ trợ audit, không chứa bí mật |
| `DurationSeconds` | Thời gian mong muốn của phiên | Theo giới hạn STS/role và đặc điểm workload; không mặc định yêu cầu giá trị lớn nhất |
| `Policy` *(nếu dùng)* | Session policy giới hạn thêm quyền | Chỉ thu hẹp, không nâng quyền; kiểm tra kích thước/cú pháp/giới hạn áp dụng |
| `ExternalId` *(kịch bản thích hợp)* | Giá trị bổ sung theo ràng buộc trust để giảm nguy cơ confused deputy | Dùng trong tích hợp bên thứ ba khi thiết kế trust yêu cầu; không coi là credential độc lập |

Thời lượng phiên được cấp có thể bị giới hạn bởi cấu hình role, loại principal, endpoint/dịch vụ hoặc chính sách của Alibaba Cloud. Không hard-code quy tắc “luôn 1 giờ” hay “luôn 12 giờ”; phải đọc giá trị `Expiration` **thực tế trong response** và kiểm tra hạn mức phiên của dịch vụ đang dùng.

### 5.2. Hình dạng response minh họa

```json
{
  "Credentials": {
    "AccessKeyId": "<TEMP_ACCESS_KEY_ID>",
    "AccessKeySecret": "<TEMP_ACCESS_KEY_SECRET>",
    "SecurityToken": "<TEMP_SECURITY_TOKEN>",
    "Expiration": "<ISO_8601_UTC>"
  },
  "AssumedRoleUser": {
    "Arn": "<ASSUMED_ROLE_SESSION_ARN>"
  }
}
```

Đây là cấu trúc **rút gọn** để giải thích các trường quan trọng, không đại diện toàn bộ JSON thực tế của SDK/API. Response thật thường có thêm metadata và trường định danh phiên. Nếu ứng dụng ký request bằng `AccessKeyId` và `AccessKeySecret` tạm thời nhưng **quên `SecurityToken`**, xác thực có thể thất bại. Không log hoặc gửi bộ credential này vào hệ thống analytics, lỗi frontend, issue tracker hay trace.

### 5.3. Quyền hiệu lực của phiên

Có thể tư duy theo nguyên tắc tập hợp:

```text
Quyền mà phiên có thể sử dụng
  = quyền role cho phép
    ∩ session policy (nếu khai báo)
    ∩ các ràng buộc từ resource policy / guardrail liên quan
    - các quyền bị explicit deny hoặc cơ chế kiểm soát chặn
```

Đây là mô hình tư duy, **không phải công thức tính policy chính thức** cho mọi dịch vụ. Một session policy chỉ giới hạn thêm; không nên giả định nó có thể cấp thao tác mà permission policy của role không cấp. Khi phân quyền phức tạp, kiểm tra bằng request thực tế với role phiên và audit thay vì chỉ đọc tên policy.

## 6. Vòng đời credential: cấp phát, dùng, làm mới và hết hạn

Credential STS là một đối tượng có **thời hạn**. Ứng dụng có thể chạy hàng tháng, còn một phiên chỉ có hiệu lực trong khoảng được cấp; vì vậy chiến lược làm mới là yêu cầu vận hành bắt buộc.

```mermaid
stateDiagram-v2
    [*] --> Absent: Khởi động
    Absent --> Requesting: Cần quyền gọi API
    Requesting --> Active: STS cấp phiên thành công
    Requesting --> Backoff: STS lỗi tạm thời
    Backoff --> Requesting: Retry có giới hạn
    Active --> RefreshDue: Gần Expiration
    RefreshDue --> Requesting: Xin phiên mới
    Active --> Expired: Hết thời hạn
    Expired --> Requesting: Xin phiên mới
    Requesting --> Failed: Bị từ chối / hết retry
    Failed --> [*]: Báo lỗi và cảnh báo
```

Sơ đồ mô tả trạng thái logic. Khi làm mới thất bại nhưng credential cũ **chưa hết hạn**, ứng dụng có thể tiếp tục dùng phiên còn hợp lệ cho tới thời điểm cần thiết theo chính sách của ứng dụng; không nên vô điều kiện chuyển sang trạng thái hết quyền. Khi đã hết hạn, không sử dụng lại token cũ.

### 6.1. Các thời điểm cần quản lý

| Mốc | Việc nên làm | Lý do |
|---|---|---|
| Trước lần gọi đầu tiên | Lấy credential qua provider/STS | Tránh giả định file cấu hình luôn có key |
| Trong thời gian có hiệu lực | Tái sử dụng an toàn nếu role và scope không đổi | Tránh gọi STS cho từng request |
| Trước `Expiration` | Làm mới với khoảng đệm và jitter | Hạn chế hết hạn giữa một đợt tải hoặc khi mạng chập chờn |
| Sau refresh thành công | Thay credential atomically cho request mới | Tránh trộn AK của phiên cũ với SecurityToken phiên mới |
| Khi refresh thất bại tạm thời | Retry có backoff, cảnh báo khi sát hạn, vẫn tuân theo TTL | Tránh STS throttling và vòng lỗi liên tục |
| Khi hết hạn | Không dùng credential cũ; retry qua provider để nhận phiên hợp lệ | Request dùng token hết hạn sẽ bị từ chối |
| Khi bị nghi lộ | Dừng nguồn phát, đánh giá các phiên đang hoạt động, hạn chế quyền và xử lý theo hướng dẫn STS/RAM | Hạn chế thiệt hại; không giả định token vừa phát có thể “thu hồi” ngay theo một thao tác chung |

### 6.2. Thuật toán refresh an toàn

Giả sử phiên thực tế hết hạn vào `expiration`, ứng dụng đặt khoảng đệm `refreshWindow` theo thời gian sống của phiên và mức độ chấp nhận lỗi. Logic **giả mã**:

```text
current() -> TemporaryCredentials:
    snapshot = cache.read()
    now = clock.utcNow()
    if snapshot exists AND now + refreshWindow < snapshot.expiration:
        return snapshot

    acquire refreshLock
    try:
        snapshot = cache.read()          # kiểm tra lại sau khi lấy khóa
        if snapshot exists AND clock.utcNow() + refreshWindow < snapshot.expiration:
            return snapshot

        next = sts.assumeRole(configuredRoleArn, sessionName, requestedDuration)
        verify next has AccessKeyId, AccessKeySecret, SecurityToken, Expiration
        verify next.expiration > clock.utcNow() + minimumUsableWindow
        cache.publishAtomically(next)     # thay cả bộ 3 credential + expiry
        return next
    catch temporaryError:
        if snapshot exists AND clock.utcNow() < snapshot.expiration - safetyMargin:
            schedule bounded retry with jitter
            return snapshot               # chỉ khi chính sách và thời hạn cho phép
        raise CredentialUnavailable
    finally:
        release refreshLock
```

Các điểm thực hiện:

- **Đồng bộ refresh:** nhiều thread/request không nên đồng thời gọi AssumeRole khi cache gần hết hạn. Dùng single-flight hoặc lock; nếu có nhiều pod/instance, mỗi instance có thể tự quản lý credential ngắn hạn và giới hạn tốc độ tổng thể.
- **Không tính TTL bằng đồng hồ tự tăng thiếu kiểm chứng:** sử dụng timestamp `Expiration` từ STS, đồng hồ hệ thống được đồng bộ và khoảng đệm đủ cho network delay/clock skew.
- **Không ghép các trường credential:** thay nguyên tử cả bộ AccessKey ID, secret, security token và expiry; một cặp không đồng bộ sẽ gây lỗi chữ ký.
- **Không refresh sau mọi lỗi 403:** lỗi `AccessDenied` vì policy hoặc bucket policy không được chữa bằng AssumeRole lặp lại.
- **Ưu tiên credential provider có chức năng tự refresh** của SDK Alibaba Cloud khi tương thích runtime; viết cache thủ công chỉ khi có nhu cầu được kiểm chứng.

## 7. Sử dụng với ứng dụng Java / Spring Boot

Một backend Spring Boot thường có hai cách nhận credential:

**Cách A — Workload đã được gắn role:** khi chạy trên ECS (instance RAM role), trong container/orchestrator có cơ chế identity cho workload phù hợp, hoặc môi trường serverless hỗ trợ role, nên dùng **credential provider chain** của SDK để tự nhận và làm mới credential. Cần xác minh SDK, cấu hình role và phương thức lấy thông tin xác thực của runtime đang dùng. Không cần thêm tầng AssumeRole thủ công nếu role hiện tại đã có đúng quyền.

**Cách B — Cần role đích khác hoặc role liên account:** sử dụng credential nguồn từ provider được cấp sẵn, gọi STS AssumeRole để nhận phiên role đích. SDK client gọi OSS/ECS/nhà cung cấp khác phải được khởi tạo bằng **STS credentials provider có khả năng refresh** hoặc một lớp quản lý phiên tương đương.

Ví dụ cấu hình nghiệp vụ trong Spring Boot (không lưu secret):

```yaml
# application.yml: cấu hình ví dụ, tên thuộc tính do ứng dụng tự định nghĩa
cloud:
  alibaba:
    oss:
      bucket: commerce-media
      key-prefix: uploads/
    sts:
      target-role-arn: ${ALIYUN_TARGET_ROLE_ARN:}
      role-session-prefix: commerce-api
      refresh-skew-seconds: 180
```

Đoạn này **không phải cấu hình tự động có hiệu lực của Spring Cloud Alibaba**; ứng dụng phải ánh xạ các thuộc tính sang code hoặc provider đang dùng. Cũng không hard-code `AccessKeySecret` vào YAML, kể cả tách theo profile `prod` hoặc `test`.

### 7.1. Kiến trúc một lớp cấp credential

```text
Spring Boot service
  -> BusinessService (ví dụ upload ảnh)
     -> OSS client
        -> RefreshingCredentialsProvider
           -> runtime role credentials (nếu dùng trực tiếp)
           -> hoặc STS AssumeRole(role đích)
              -> source credentials provider
```

Đặt chính sách refresh trong một lớp credential provider chung; nghiệp vụ `uploadImage()` không cần biết token hết hạn lúc nào. Nếu SDK tự quản lý việc đổi credential, tránh tạo client mới cho mỗi HTTP request. Kiểm thử luồng refresh bằng clock giả lập, response STS ngắn hạn và lỗi tạm thời.

### 7.2. Giả mã sử dụng STS trong Java

```java
// Giả mã thể hiện thứ tự thao tác, KHÔNG phải API Java SDK chạy trực tiếp.
var source = credentialProviderChain.forCurrentRuntime();
var assumeRole = stsProvider(source)
    .roleArn(configuredRoleArn)
    .roleSessionName("commerce-api-prod")
    .refreshBeforeExpiry();

var oss = ossClient()
    .endpoint(configuredOssEndpoint)
    .credentialsProvider(assumeRole)
    .build();

oss.putObject(configuredBucket, "uploads/image-42.jpg", imageBytes);
```

Khi hiện thực thật, phải tra phiên bản SDK Alibaba Cloud và chữ ký của credential provider tương ứng. Trong ứng dụng production, endpoint và bucket phải trỏ đến môi trường đã định, role phải đúng trust/permissions, request tới OSS phải được ký kèm session token và upload phải có giới hạn loại/kích thước tệp.

**STS khác xác thực tới RDS:** token STS cho phép ký **API Alibaba Cloud** trong phạm vi role, chứ không tự động thay username/password hay cơ chế xác thực của giao thức MySQL/PostgreSQL. Nếu ứng dụng kết nối RDS, phải dùng hình thức xác thực database phù hợp và quản lý secret DB riêng.

## 8. Mẫu thiết kế 1: backend phát credential upload OSS giới hạn

Một ứng dụng thương mại điện tử muốn cho người dùng tải avatar/ảnh sản phẩm lên OSS mà không chuyển AccessKey dài hạn xuống trình duyệt.

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser/mobile
    participant API as Backend đã xác thực user
    participant STS as Alibaba Cloud STS
    participant OSS as OSS
    U->>API: Xin quyền upload tệp
    API->>API: Kiểm tra user, tenant, kích thước và prefix
    API->>STS: AssumeRole với scope và TTL giới hạn
    STS-->>API: Credential tạm thời
    API-->>U: Credential + bucket/endpoint/prefix được phép
    U->>OSS: Upload đã ký kèm SecurityToken
    OSS-->>U: Kết quả upload
    U->>API: Xác nhận object key
    API->>API: Xác minh metadata, quyền sở hữu và liên kết nghiệp vụ
```

Các nguyên tắc bắt buộc:

1. **User phải được xác thực và ủy quyền bởi backend trước khi xin token.** STS không tự hiểu quyền theo tenant/user của sản phẩm.
2. Token chỉ được ghi trong bucket và prefix phù hợp, ví dụ `uploads/tenant-42/user-17/`, không cấp quyền đọc/xóa toàn bộ bucket.
3. Giới hạn thời lượng, scope, kích thước file, kiểu nội dung và rate limit cấp token. Giới hạn kích thước/content type có thể cần policy, kỹ thuật upload hoặc xác minh phía backend tùy API OSS, không coi permission `PutObject` tự thực thi mọi ràng buộc.
4. Giao token chỉ qua HTTPS, không ghi vào localStorage lâu dài hoặc log. Trình duyệt vẫn có rủi ro XSS, nên giữ quyền và TTL ở mức nhỏ nhất.
5. Sử dụng CORS của OSS theo origin và phương thức thực sự cần; CORS **không phải** cơ chế cấp quyền truy cập.
6. Server xác minh object đã tải lên trước khi gắn nó vào tài khoản/đơn hàng, tránh giả mạo object key hoặc ghi đè dữ liệu không thuộc user.

**Lựa chọn thay thế:** backend có thể phát **presigned URL hoặc form POST có chính sách** để browser upload trực tiếp mà không thấy bộ STS credential. Chọn mô hình tùy tính năng, SDK, giới hạn security và trải nghiệm upload; URL ký cũng là một capability có thời hạn nên phải bảo vệ.

## 9. Mẫu thiết kế 2: AssumeRole liên account cho pipeline CI/CD

Giả sử account `build-platform` chạy pipeline, còn account `commerce-prod` sở hữu ứng dụng. Yêu cầu: pipeline không giữ AccessKey production dài hạn và chỉ triển khai tài nguyên cần thiết.

```mermaid
flowchart LR
    PIPE["CI/CD trong account build-platform"]
    SRC["Principal hoặc role nguồn"]
    STS["STS AssumeRole"]
    DST["RAM role deploy trong commerce-prod"]
    DEP["API triển khai / thay image, cấu hình cho phép"]
    AUDIT["Audit: ai nhận role, phiên nào, thay đổi gì"]
    PIPE --> SRC --> STS --> DST --> DEP
    STS -. "Log sự kiện khi được cấu hình" .-> AUDIT
    DEP -. "Log thao tác khi được cấu hình" .-> AUDIT
```

**Điều kiện cần kiểm chứng:**

- Role deploy production **tin cậy đúng** principal nguồn; tránh trust quá rộng tất cả principal từ account khác khi không cần.
- Principal nguồn được phép `sts:AssumeRole` vào đúng role prod. Nếu dùng OIDC/federated identity thì quy trình nhận role và trust khác với RAM credential truyền thống; cần cấu hình provider và xác minh claims.
- Role đích chỉ cấp quyền deploy ứng dụng và đọc trạng thái liên quan; không mặc nhiên cho phép sửa RAM, xóa RDS, mở public bucket hoặc thay mạng.
- Quy trình kiểm thử, phê duyệt, kiểm tra account ID/region, artifact digest và rollback nằm **trước** bước cấp quyền production.
- Session name chứa mã build/release an toàn để phục vụ điều tra; audit được bật theo account/region và lưu tại vị trí bảo vệ.

Nếu tích hợp với một nhà cung cấp bên thứ ba có nhiều khách hàng, cân nhắc `ExternalId` cùng trust condition để giảm nguy cơ **confused deputy** (bên được ủy quyền bị lừa sử dụng quyền sai khách hàng). ExternalId không thay thế quyền assume role, không phải token duy nhất đủ để truy cập account, và không phải lúc nào cũng cần cho pipeline nội bộ.

## 10. Mẫu thiết kế 3: role cho ECS, ACK và serverless

| Môi trường chạy | Cách nhận quyền thường nên ưu tiên | Điểm phải kiểm chứng |
|---|---|---|
| **ECS** | RAM role gắn với instance và credential provider tương thích | Role gắn đúng máy, metadata credential được bảo vệ, quyền tối thiểu |
| **ACK/Kubernetes** | Cơ chế identity gắn theo workload/service account, chẳng hạn RRSA nếu cluster/SDK hỗ trợ | Ánh xạ service account → role, token projection, trust và boundary theo namespace |
| **SAE hoặc dịch vụ quản lý ứng dụng** | Cơ chế cấp role/service identity do nền tảng hỗ trợ | Quyền của runtime, loại credential provider và cách refresh |
| **Function Compute** | Role dành cho function/resource với provider do runtime hỗ trợ | Phân biệt role thực thi nghiệp vụ và quyền quản lý function |
| **CI/CD ngoài Alibaba Cloud** | OIDC federation hoặc AssumeRole qua credential nguồn an toàn tùy tích hợp | Audience/issuer, trust, phiên ngắn, quyền deploy đúng đích |

Không mặc định tất cả nền tảng dùng cùng một endpoint metadata hoặc cùng API cấu hình role. Cần tra cơ chế identity chính xác theo runtime và phiên bản. Nếu role được gắn trực tiếp vào workload đáp ứng nhu cầu, thêm một bước AssumeRole trong code có thể chỉ tạo thêm độ phức tạp và điểm lỗi.

Trong Kubernetes, không đặt AccessKey dùng chung trong Secret cho tất cả namespace chỉ để đơn giản hóa việc deploy. Dùng phân quyền workload phù hợp; RBAC Kubernetes và RAM là **hai hệ phân quyền khác nhau**, cần kiểm tra cả hai.

## 11. Xử lý lỗi có hệ thống

| Triệu chứng | Nguyên nhân thường gặp | Cách điều tra |
|---|---|---|
| `AccessDenied` tại AssumeRole | Trust policy không nhận principal; thiếu `sts:AssumeRole`; điều kiện không đạt | Kiểm tra ARN principal nguồn, role ARN, trust, caller policy và các policy chặn |
| AssumeRole thành công nhưng OSS trả `AccessDenied` | Role/session thiếu `oss:PutObject`, bucket policy hoặc prefix không khớp | Kiểm tra action/resource/condition, key object và log request |
| Token hết hạn khi đang chạy | Không có refresh, refresh quá muộn, đồng hồ sai | So sánh UTC hiện tại với `Expiration`, kiểm tra provider và metric refresh |
| Request báo thiếu/không hợp lệ session token | Client chỉ dùng AK/SK mà quên `SecurityToken`, hoặc ghép nhầm phiên | Kiểm tra adapter credentials; luôn thay cả bộ |
| Lỗi signature | Sai secret/token, endpoint, cấu hình ký hoặc clock skew | Kiểm tra cấu hình client và đồng bộ thời gian, tuyệt đối không log secret |
| Nhiều lỗi STS khi tăng tải | Mỗi request gọi AssumeRole, hết quota hoặc throttling | Dùng cache/provider refresh và backoff với jitter |
| Role hoạt động ở dev nhưng lỗi ở prod | Trust, ARN, account ID, resource/bucket policy khác nhau | So sánh policy tối thiểu theo từng môi trường và chạy thử bằng identity thật |
| Quyền không thay đổi ngay như kỳ vọng | Phiên hiện hữu, cache policy hoặc độ trễ hiệu lực cấu hình | Đo hiệu lực, xem hướng dẫn chính thức, giới hạn TTL và xử lý theo quy trình sự cố |

**Phân loại lỗi trước khi retry:**

- Lỗi kết nối/throttling/tạm thời: retry có giới hạn, exponential backoff và jitter; cảnh báo nếu ảnh hưởng đến refresh.
- Lỗi ủy quyền/policy sai: dừng vòng retry vô ích, trả lỗi phù hợp cho người gọi và yêu cầu chỉnh quyền qua review.
- Credential đã hết hạn: làm mới qua provider; nếu không thể nhận phiên mới, fail closed cho thao tác cần quyền.
- Nghi ngờ rò rỉ: kích hoạt incident response; không xử lý bằng cách âm thầm tăng thời lượng token hoặc cấp role admin.

Các mã lỗi và ngữ nghĩa chi tiết có thể khác theo API, SDK và dịch vụ đích; tra `RequestId` và thông báo lỗi từ Alibaba Cloud khi điều tra. Ghi log tối thiểu `requestId`, loại thao tác, role/session identifier an toàn, thời gian hết hạn, account/region và kết quả. **Không ghi giá trị AccessKeySecret, SecurityToken hoặc header ký.**

## 12. Bảo mật vòng đời credential và phương án ứng cứu

### 12.1. Giảm rủi ro trước khi cấp

Đặt role theo chức năng và môi trường: `commerce-upload-prod`, `commerce-readonly-prod`, `ci-deploy-prod`. Chỉ cấp action/resource cần thiết, giới hạn thời gian phiên, bổ sung điều kiện trust và session policy khi phù hợp. Với upload đa tenant, prefix của tenant phải được quyết định từ identity đã xác thực trong backend, không dựa thuần vào chuỗi do client gửi.

Nguồn credential ban đầu cũng cần an toàn: role của instance/workload, federated identity hoặc secret manager; nếu buộc dùng key dài hạn cho một hệ thống cũ thì phải có quản lý vòng đời, rotation, phạm vi quyền và kế hoạch thay thế. Không đặt AccessKey nguồn của account prod vào environment variable trên máy dev.

### 12.2. Bảo vệ khi sử dụng

- Lưu credential tạm thời trong bộ nhớ runtime hoặc provider phù hợp, tránh ghi file, crash dump và log ngoài ý muốn.
- Hạn chế API debug, APM, exception serializer hoặc `toString()` làm lộ object credentials.
- Dùng HTTPS/TLS và endpoint phù hợp; bảo vệ metadata endpoint/identity token khỏi truy cập không mong muốn từ mã ứng dụng hoặc SSRF.
- Không truyền credential từ backend sang frontend trừ khi đó là kiến trúc cấp quyền trực tiếp đã được thiết kế, giới hạn và kiểm thử.
- Thu thập số đo **số lần refresh thành công/thất bại, độ trễ STS, thời gian còn lại đến expiration**, nhưng không thu thập nội dung token.

### 12.3. Khi credential bị lộ

1. Xác định loại credential bị lộ: STS tạm thời hay AccessKey nguồn dài hạn; role nào, môi trường nào, quyền nào.
2. Ngăn tiếp tục phát credential từ nguồn bị xâm phạm, thu hồi/chỉnh quyền đầu vào theo quy trình ứng cứu.
3. Hạn chế quyền truy cập rủi ro (role policy, trust policy hoặc chính sách tài nguyên) và xử lý phiên hiện hữu theo **cơ chế thu hồi/giảm thiểu được Alibaba Cloud hỗ trợ**. Không giả định xóa role hoặc đổi trust sẽ vô hiệu hóa tức thì mọi request từ token đã cấp.
4. Dựa vào audit log để xác định API đã gọi, tài nguyên bị truy cập, đường mạng và khoảng thời gian liên quan.
5. Khôi phục credential nguồn/identity an toàn, phát hành quyền tối thiểu mới, kiểm tra sự cố dữ liệu, bổ sung alert và bài kiểm thử chống tái diễn.

Giới hạn thời gian tồn tại giúp giảm cửa sổ khai thác, nhưng credential tạm thời **vẫn là bí mật có giá trị** cho tới khi hết hạn hoặc mất hiệu lực.

## 13. Giám sát, kiểm toán và chi phí vận hành

AssumeRole là điểm kiểm soát quan trọng của hệ thống danh tính. Cần kết nối nó với **ActionTrail**, log ứng dụng, CloudMonitor/SLS hoặc dịch vụ quan sát tương ứng theo kiến trúc đã chọn. Sự kiện có được ghi đủ hay không phụ thuộc việc bật audit, phạm vi account/region và chính sách lưu giữ.

Một dashboard vận hành có thể theo dõi:

| Metric hoặc dấu vết | Ý nghĩa | Cảnh báo ví dụ |
|---|---|---|
Tỷ lệ STS AssumeRole thành công/thất bại | Tính sẵn sàng của đường cấp quyền | Lỗi tăng nhanh trong 5 phút |
Độ trễ nhận credential | Ảnh hưởng cold start/refresh | p95 cao hơn mức nền đã đo |
Giây còn lại đến expiration | Phát hiện refresh không kịp | Token gần hết hạn mà không refresh được |
Số request STS mỗi giây | Phát hiện client gọi lặp hoặc lỗi stampede | Vọt bất thường so với lưu lượng ứng dụng |
Các lần AssumeRole vào role nhạy cảm | Điều tra truy cập đặc quyền | Role prod được dùng ngoài lịch deploy |
Số lần `AccessDenied` ở tài nguyên đích | Sai quyền hoặc bị khai thác | Tỷ lệ deny tăng theo role/prefix |

Về chi phí, request STS có thể chịu giới hạn/ràng buộc sử dụng và phát sinh chi phí gián tiếp vì retry, log hoặc API được credential cho phép; cần xem biểu phí hiện hành của từng dịch vụ, không mặc định chi phí bằng không. Việc gọi STS cho mỗi HTTP request làm tăng độ trễ và rủi ro throttling ngay cả khi số request thấp.

## 14. Bài thực hành: cấp quyền upload OSS ngắn hạn

**Bối cảnh:** ứng dụng Spring Boot lưu ảnh sản phẩm trong OSS. API chạy trong môi trường dev/test/prod tách biệt. Chỉ backend được phép yêu cầu STS. Trình duyệt có thể upload qua URL ký hoặc credential tạm thời giới hạn prefix; tuyệt đối không nhận RAM AccessKey dài hạn.

### 14.1. Nhiệm vụ

1. Xác định account, role nguồn và role đích của môi trường **test**. Viết rõ vì sao dev/prod không dùng chung role hoặc bucket.
2. Tạo role `commerce-upload-test` với permission policy chỉ cho `oss:PutObject` trong prefix upload thử nghiệm của bucket test. Ghi rõ principal tin cậy trong trust policy.
3. Cấu hình principal nguồn chỉ được `sts:AssumeRole` role này. Thử một request AssumeRole với tên phiên chứa mã test nhưng không chứa dữ liệu nhạy cảm.
4. Đọc giá trị expiration thực tế; thử upload một object trong prefix được cấp và thử thao tác ngoài phạm vi như ghi prefix khác hoặc xóa object.
5. Tích hợp credential provider vào Spring Boot hoặc một client thử nghiệm. Kiểm tra rằng token được làm mới trước khi hết hạn mà không log secret.
6. Mô phỏng lỗi mạng lúc refresh, token hết hạn và thiếu `SecurityToken`; kiểm tra hành vi retry và cảnh báo.
7. Bật audit phù hợp, xác nhận nhận diện được phiên và các thao tác; dọn object/role thử nghiệm qua quy trình được phép.

### 14.2. Bảng kết quả mong đợi

| Phép thử | Kỳ vọng |
|---|---|
Caller hợp lệ AssumeRole | STS trả đủ ba trường credential và expiration |
Caller không được trust hoặc thiếu quyền AssumeRole | Yêu cầu bị từ chối |
Upload đúng bucket và prefix | Thành công nếu các policy và cấu hình OSS liên quan cho phép |
Xóa object hoặc upload ngoài prefix | Bị từ chối khi không có quyền tương ứng |
Client bỏ `SecurityToken` | Xác thực tạm thời không hợp lệ |
Refresh trước expiration | Phiên mới có các giá trị và hạn dùng mới; request tiếp tục thành công |
STS lỗi tạm thời | Có retry giới hạn; không gọi vô hạn và không chuyển sang key admin |
Token hết hạn không refresh được | Request cần quyền thất bại an toàn, có thông báo/metric |

**Lưu ý khi kiểm thử:** sử dụng bucket và đối tượng thử nghiệm, tránh dùng dữ liệu người dùng thật; không công khai payload chứa credential trong ảnh chụp màn hình, log terminal hoặc báo cáo.

## 15. Những hiểu nhầm thường gặp

| Hiểu nhầm | Điều cần hiểu đúng |
|---|---|
“AssumeRole thành công là có toàn quyền.” | Quyền ở tài nguyên đích do role, session/resource policy và các guardrail quyết định. |
“STS chỉ cần AccessKeyId và AccessKeySecret.” | Với phiên tạm thời còn có `SecurityToken` và thời điểm hết hạn. |
“Temporary token giống refresh token của OAuth.” | STS credential tạm thời không có cơ chế refresh token như OAuth; client phải nhận phiên mới theo luồng được phép. |
“Role giống RAM user có AccessKey cố định.” | Role là danh tính có thể assume; credential của phiên được cấp động. |
“Nếu có role rồi thì ứng dụng luôn phải tự gọi AssumeRole.” | Nhiều runtime/SDK đã hỗ trợ workload role/provider tự cấp và làm mới credential. |
“Giới hạn TTL là đủ an toàn.” | Phải giới hạn cả quyền, trust, data scope, nơi lưu token và kiểm toán. |
“Session policy cho phép nâng quyền tạm thời.” | Session policy chỉ giới hạn trong quyền role đã được cấp. |
“Có thể dùng STS token làm mật khẩu kết nối MySQL trên RDS.” | STS dùng cho xác thực API cloud, không mặc định thay thế thông tin xác thực của giao thức database. |
“Đổi trust policy sẽ lập tức vô hiệu hóa mọi token cũ.” | Cần xác minh cơ chế hiệu lực/thu hồi phiên và xử lý sự cố theo hướng dẫn của Alibaba Cloud. |
“Lỗi AccessDenied nào cũng nên xin token mới.” | Phải phân biệt token hết hạn với sai policy, scope hoặc cấu hình tài nguyên. |

## 16. Câu hỏi ôn tập và quyết định thiết kế

1. Vì sao credential tạm thời với TTL ngắn vẫn cần scope quyền tối thiểu?
2. Trust policy và permission policy khác nhau như thế nào trong luồng AssumeRole liên account?
3. Vai trò của `RoleArn`, `RoleSessionName`, `DurationSeconds`, `Policy` và `ExternalId` là gì?
4. Nếu STS trả phiên có `Expiration`, ứng dụng chạy liên tục cần làm gì để không phát sinh lỗi khi phiên hết hạn?
5. Vì sao không nên gọi AssumeRole ở đầu mỗi request HTTP? Nên tổ chức cache và refresh ra sao?
6. Một client dùng AK/SK tạm thời nhưng bỏ `SecurityToken` có thể gặp lỗi gì?
7. Hãy thiết kế trust và permission policy cho pipeline account A chỉ deploy một ứng dụng trong account B.
8. Vì sao backend cần kiểm tra quyền user trước khi phát STS token upload OSS?
9. Trường hợp nào nên dùng role gắn ECS/ACK/Function Compute thay vì tự lưu AccessKey nguồn?
10. Khi nghi ngờ token bị lộ, cần kiểm tra phiên, nguồn cấp, log và các quyền nào trước khi khôi phục?

**Thông điệp thực hành:** STS AssumeRole là cơ chế nhận một phiên RAM role có thời hạn. Một thiết kế production tốt phải kết hợp **trust đúng principal, permission policy giới hạn, credential provider tự làm mới, phân tách môi trường, bảo vệ token và audit đủ để truy vết**. Nhờ đó ứng dụng Alibaba Cloud có thể gọi các dịch vụ như OSS, ECS và API quản trị bằng quyền cần thiết trong thời gian cần thiết, giảm rủi ro khi mở rộng, triển khai tự động và vận hành dài hạn.
