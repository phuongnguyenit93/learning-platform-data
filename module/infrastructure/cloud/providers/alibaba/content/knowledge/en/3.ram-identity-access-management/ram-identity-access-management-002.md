# Policy hệ thống và policy tùy chỉnh trong Alibaba Cloud RAM

> **Chương:** Danh tính và phân quyền RAM  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Bối cảnh:** Trong quá trình xây dựng và vận hành ứng dụng Java/Spring Boot trên Alibaba Cloud, nhóm phát triển cần cấp quyền cho con người, máy chủ ECS, container, tác vụ serverless và pipeline CI/CD để dùng các dịch vụ như OSS, RDS và hệ thống giám sát. Bài này tập trung vào cách chọn, đọc, tạo, gắn và kiểm tra **system policy** cùng **custom policy** của Resource Access Management (RAM).

## 1. Sau bài học cần làm được gì?

RAM (Resource Access Management) là dịch vụ quản lý danh tính và phân quyền truy cập tài nguyên của Alibaba Cloud. Khi một danh tính gửi yêu cầu tới một API cloud, hệ thống cần xác định danh tính đó được phép thực hiện **hành động nào** trên **tài nguyên nào**, trong **điều kiện nào**. Chính sách phân quyền (*permission policy*) là một phần cốt lõi của quyết định đó.

Hoàn thành bài học, bạn có thể:

1. Phân biệt **policy hệ thống** do Alibaba Cloud cung cấp với **policy tùy chỉnh** do tổ chức tự định nghĩa.
2. Đọc cấu trúc policy JSON gồm `Version`, `Statement`, `Effect`, `Action`, `Resource` và `Condition` khi có.
3. Giải thích nguyên tắc **mặc định không được cấp quyền** và **Deny tường minh ưu tiên Allow** trong đánh giá quyền.
4. Thiết kế quyền tối thiểu cho hai tình huống: nhân viên chỉ xem tài nguyên và ứng dụng Spring Boot chỉ đọc object trong một prefix của bucket OSS.
5. Phân biệt **permission policy**, **trust policy** của RAM role, cấu hình mạng VPC/Security Group và cơ chế phân quyền bên trong ứng dụng.
6. Kiểm chứng kết quả bằng API thực tế, sửa lỗi `AccessDenied` và quản lý vòng đời quyền khi triển khai lên ECS, container hoặc serverless.

Giả định bạn đã biết tài khoản Alibaba Cloud, RAM user, RAM group, RAM role và các khái niệm VPC, ECS, OSS ở mức cơ bản. Nếu chưa, hãy đọc song song định nghĩa ở mục 2 trước khi thực hành. Tên API, loại điều kiện và mức hỗ trợ phân quyền theo tài nguyên phụ thuộc vào dịch vụ; cần đối chiếu tài liệu RAM và dịch vụ tương ứng khi áp dụng vào môi trường thật.

## 2. Vị trí của policy trong mô hình truy cập

Một yêu cầu từ Java SDK hoặc Alibaba Cloud Console cần trả lời bốn câu hỏi:

- **Ai?** RAM user, phiên của RAM role hoặc danh tính được dịch vụ hỗ trợ.
- **Làm gì?** Hành động API, ví dụ `oss:GetObject` hoặc `oss:PutObject`.
- **Trên cái gì?** Bucket, object, ECS instance hoặc tài nguyên có định danh phù hợp.
- **Trong bối cảnh nào?** Các điều kiện được dịch vụ và RAM hỗ trợ: nguồn truy cập, thời gian, nhãn tài nguyên, v.v.

```mermaid
flowchart TD
    Caller["Người dùng / Ứng dụng Java"] --> Identity["Xác định danh tính RAM"]
    Identity --> Policy["Tập policy có hiệu lực"]
    Policy --> Evaluate{"Hành động + tài nguyên + điều kiện"}
    Evaluate -->|Được phép theo RAM| Service["Dịch vụ Alibaba Cloud"]
    Evaluate -->|Bị từ chối| Denied["AccessDenied / lỗi ủy quyền"]
    Service --> Other["Kiểm tra riêng của dịch vụ\n(bucket policy, cấu hình dữ liệu, v.v.)"]
    Other --> Result["Kết quả API"]
```

Ví dụ, một backend xử lý đơn hàng có RAM role cho phép `oss:GetObject` trên object `orders/2026/abc.pdf`. Khi gọi OSS, hệ thống đánh giá quyền của principal và các policy liên quan. Sau bước phân quyền, yêu cầu còn có thể thất bại vì object không tồn tại, sai Region/endpoint, đường mạng lỗi, chữ ký không hợp lệ hoặc quy tắc bổ sung ở dịch vụ.

**Cần phân biệt:** RAM policy quyết định quyền với **API cloud**. Nó không thay thế phân quyền nghiệp vụ của `order-service`. Khách hàng A có được xem hóa đơn của khách hàng B hay không phải do API Java kiểm tra. Một RAM role có quyền đọc object từ OSS chỉ cho phép *ứng dụng* thực hiện thao tác đó, không tự động bảo đảm *người dùng cuối* được phép xem từng hóa đơn.

## 3. Hai loại policy: hệ thống và tùy chỉnh

| Tiêu chí | Policy hệ thống (*system policy*) | Policy tùy chỉnh (*custom policy*) |
| --- | --- | --- |
| Ai tạo và duy trì? | Alibaba Cloud định nghĩa và quản lý | Người quản trị của tài khoản/tổ chức tạo và quản lý |
| Khả năng sửa nội dung? | Không sửa nội dung policy hệ thống | Có thể cập nhật nội dung theo quy trình và khả năng phiên bản do RAM hỗ trợ |
| Mục đích điển hình | Gán nhanh nhóm quyền thông dụng cho một dịch vụ/chức năng | Định nghĩa chính xác hành động, tài nguyên, điều kiện cần dùng |
| Phạm vi | Thường tương đối rộng; phải đọc nội dung thật | Có thể giới hạn theo API, bucket, prefix, instance hoặc điều kiện được hỗ trợ |
| Rủi ro khi dùng sai | Cấp quyền vượt nhu cầu; quyền có thể thay đổi theo cập nhật của nhà cung cấp | Policy viết sai khiến cấp thừa quyền hoặc chặn thao tác hợp lệ |
| Cách kiểm chứng | Xem nội dung policy hệ thống và thử thao tác | Xem JSON, xác thực cú pháp, phân tích scope và thử thao tác |
| Tình huống thường gặp | Người vận hành cần quyền đọc dữ liệu vận hành trên nhiều tài nguyên | Một dịch vụ Spring Boot chỉ cần đọc một prefix của bucket OSS |

Cả hai đều là **permission policies**. Cả hai cần được **gắn (attach)** vào danh tính thích hợp hoặc áp dụng theo cơ chế được RAM hỗ trợ; bản thân việc tạo một policy không đồng nghĩa quyền đã có hiệu lực.

Một tài khoản có thể quản lý RAM user, RAM group và RAM role:

- **RAM user:** đại diện cho danh tính sử dụng lâu dài trong tài khoản; có thể nhận policy trực tiếp hoặc qua group.
- **RAM group:** tập hợp các RAM user; policy gắn với group giúp quản lý một nhóm người có cùng nhiệm vụ.
- **RAM role:** danh tính được một principal tin cậy **assume** để sử dụng quyền trong phiên; thường phù hợp hơn thông tin đăng nhập dài hạn cho workload ECS/container và tích hợp giữa dịch vụ.

**Permission policy** mô tả *role được làm gì*. **Trust policy** của role mô tả *ai có thể assume role đó* theo các điều kiện áp dụng. Một role có policy OSS đúng nhưng trust policy sai vẫn có thể không được ứng dụng sử dụng; ngược lại, assume role thành công không tự động cấp quyền ngoài permission policies của role.

## 4. Policy hệ thống: dùng nhanh nhưng phải hiểu phạm vi

Alibaba Cloud cung cấp các policy quản lý sẵn cho các nhóm quyền thông dụng. Ví dụ tên thường gặp:

- `AliyunOSSReadOnlyAccess`: nhóm quyền chỉ đọc phục vụ thao tác với OSS theo định nghĩa hiện hành.
- `AliyunOSSFullAccess`: nhóm quyền thao tác rộng với OSS.
- `AliyunECSReadOnlyAccess`: nhóm quyền đọc thông tin ECS theo định nghĩa hiện hành.
- `AdministratorAccess`: quyền quản trị rất rộng, chỉ cân nhắc cho vai trò quản trị thực sự cần thiết.

Danh sách này là **ví dụ tên policy**. Trước khi gắn, hãy mở phần chi tiết policy trong RAM Console và đọc chính xác `Action`, `Resource`, `Condition`. Không kết luận scope chỉ từ hậu tố `ReadOnlyAccess` hoặc `FullAccess`: quyền “chỉ đọc” vẫn có thể tiết lộ cấu hình hoặc dữ liệu nhạy cảm trên rất nhiều tài nguyên, còn “full access” thường vượt nhu cầu của một ứng dụng Java.

### 4.1. Khi nào nên chọn policy hệ thống?

Policy hệ thống hợp lý cho:

1. Một bài lab mới cần xem danh sách tài nguyên, đối chiếu topology hoặc trạng thái dịch vụ.
2. Vai trò quản trị/vận hành có trách nhiệm rộng tương ứng với phạm vi policy.
3. Giai đoạn khảo sát trước khi thiết kế policy tùy chỉnh và thử các API cần thiết.

Tuy nhiên, nên thu hẹp khi chuyển sang ứng dụng sản xuất hoặc CI/CD. Chẳng hạn `order-service` chỉ đọc hóa đơn trong `oss://company-files-prod/invoices/` không cần quyền đọc tất cả object của mọi bucket trong tài khoản.

### 4.2. Chi phí bảo mật của việc gắn policy rộng

Giả sử một RAM user chạy script để kiểm tra dung lượng OSS nhưng được gắn `AliyunOSSFullAccess`. Nếu credential của user bị lộ, đối tượng tấn công có thể có khả năng thao tác trên nhiều bucket hơn nhiệm vụ ban đầu. Rủi ro phát sinh từ **quyền không cần thiết** chứ không phụ thuộc script có dùng hết quyền đó hay không.

Hãy đánh giá cả **phạm vi tài nguyên** và **mức độ nguy hiểm của hành động**: `List`, `Get`, `Put`, `Delete`, `ModifyPolicy` hoặc `ManageCredentials` có mức tác động khác nhau. Ngay cả “read-only” cũng cần xét dữ liệu có thể đọc được.

### 4.3. Có thể sao chép policy hệ thống để chỉnh sửa không?

Không chỉnh sửa trực tiếp system policy. Nếu muốn điều chỉnh, hãy **tạo custom policy** với những statement cần thiết, dùng system policy làm tài liệu tham khảo để hiểu nhóm action, sau đó giảm quyền. Chú ý tránh sao chép một danh sách action quá rộng rồi chỉ đổi tên: như vậy không đạt nguyên tắc least privilege.

## 5. Đọc cấu trúc JSON của custom policy

Một custom policy có thể biểu diễn bằng JSON. Cấu trúc minh họa:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:company-files-dev/invoices/*"
      ]
    }
  ]
}
```

Policy ví dụ có ý nghĩa: cho phép danh tính đã được gắn policy **đọc object** trong prefix `invoices/` của bucket `company-files-dev` khi yêu cầu khớp hành động và resource.

| Trường | Ý nghĩa | Lưu ý khi soạn |
| --- | --- | --- |
| `Version` | Phiên bản **ngôn ngữ policy** | `"1"` là giá trị thường dùng trong ví dụ RAM; không nhầm với số revision của một custom policy |
| `Statement` | Danh sách các quy tắc | Một policy có thể có nhiều statement |
| `Effect` | `Allow` hoặc `Deny` | `Deny` tường minh ưu tiên `Allow` khi khớp |
| `Action` | Tên API/hành động được kiểm soát | Dùng action có trong danh sách quyền chính thức của dịch vụ |
| `Resource` | Tài nguyên mà action áp dụng | Dùng định dạng định danh tài nguyên (`acs:...`) và giới hạn tối đa khi action hỗ trợ |
| `Condition` | Điều kiện tùy chọn | Chỉ dùng key/operator mà hành động và dịch vụ thực sự hỗ trợ |

### 5.1. Action: cấp đúng thao tác

Với OSS, bạn có thể gặp các action như:

- `oss:GetObject`: đọc nội dung object.
- `oss:PutObject`: ghi/upload object.
- `oss:DeleteObject`: xóa object.
- `oss:ListObjects`: liệt kê object theo thao tác/dịch vụ hỗ trợ.

Đừng gán các action không dùng đến với giả định “chắc sẽ cần sau”. Trong một endpoint tạo URL tải xuống, quyền `GetObject` có thể đủ cho thao tác ký/đọc tùy SDK và luồng sử dụng; quyền `DeleteObject` hoặc quản lý policy của bucket rõ ràng không thuộc nhu cầu đó.

Một số API có tên giống nhau nhưng scope khác nhau, hoặc yêu cầu quyền bổ sung. Khi xảy ra `AccessDenied`, hãy tìm **tên action tương ứng với request thực tế** trong tài liệu dịch vụ, rồi bổ sung theo bằng chứng thay vì cấp `oss:*` hay `*` để thử.

### 5.2. Resource: giới hạn nơi thao tác

Định dạng định danh tài nguyên Alibaba Cloud là dạng `acs:<service>:<region>:<account>:<resource>`, nhưng các trường áp dụng cụ thể phụ thuộc dịch vụ. Với OSS, ví dụ:

```text
acs:oss:*:*:company-files-dev/invoices/*
```

Định danh trên biểu đạt phạm vi object có key bắt đầu bằng `invoices/` trong bucket ví dụ. Các dấu `*` ở trường Region/account là thành phần của định dạng được OSS hỗ trợ trong tình huống minh họa; không đồng nghĩa mọi dịch vụ đều chấp nhận wildcard ở những vị trí đó. Hãy dùng định dạng resource chuẩn của **action** cần cấp.

**Điểm dễ nhầm:** Quyền trên **bucket** và quyền trên **object** có thể là các loại resource khác nhau. Nếu ứng dụng cần liệt kê object hoặc truy vấn bucket-level settings, một policy chỉ có `bucket/prefix/*` có thể không đủ; ngược lại, không cấp `bucket` hoặc `*` chỉ vì một API thất bại mà chưa xác định action.

Một số action chỉ hỗ trợ resource là `*` ở cấp policy hoặc không hỗ trợ giới hạn resource chi tiết. Khi đó, có thể cần dùng cơ chế giảm rủi ro khác như phân tách tài khoản/môi trường, điều kiện hỗ trợ, role chuyên biệt và kiểm tra vận hành.

### 5.3. Condition: kiểm soát thêm bối cảnh

`Condition` dùng để hạn chế khi nào một statement được áp dụng: có thể dựa trên nguồn IP, thời gian, tag hoặc context key tùy action/dịch vụ. Condition **không thay thế** `Action` hoặc `Resource`; cả ba phải phù hợp với request để statement Allow có hiệu lực.

Ví dụ yêu cầu nghiệp vụ “chỉ thao tác từ hệ thống kiểm soát IP” có thể dẫn đến một policy điều kiện nguồn IP. Trước khi viết, cần xác minh: (a) dịch vụ/API có hỗ trợ condition key đó không, (b) nguồn IP thực tế khi qua NAT/proxy, (c) điều gì xảy ra khi request đến từ mạng khác và (d) việc giới hạn IP có làm hỏng tác vụ tự động hay không.

Với workload đặt trong cloud, **RAM role + mạng riêng + policy tài nguyên cụ thể** thường là nền tảng quan trọng hơn việc phụ thuộc đơn lẻ vào một whitelist IP tĩnh.

## 6. Nguyên tắc đánh giá quyền và xung đột policy

Một cách tư duy bảo thủ khi đọc RAM permission policies:

1. Xác định principal đã đăng nhập hoặc phiên role thực sự đang gửi request.
2. Gom các policy có hiệu lực đối với principal đó và xác định statement có khớp action, resource, condition không.
3. Nếu có **Deny tường minh** phù hợp, yêu cầu bị từ chối theo quy tắc ưu tiên từ chối.
4. Nếu không có Deny và có **Allow** phù hợp, yêu cầu có thể qua bước ủy quyền RAM.
5. Nếu không tìm thấy Allow hợp lệ, mặc định yêu cầu không được cấp quyền trong mô hình permission policy cơ bản.
6. Dịch vụ vẫn có thể kiểm tra thêm bucket policy, cấu hình bảo mật, quyền đối tượng, cơ chế resource policy hay ràng buộc khác; quyền RAM không bảo đảm API luôn thành công.

### 6.1. Ma trận kiểm chứng

| Policy có hiệu lực với request | Kết quả ủy quyền RAM dự kiến |
| --- | --- |
| Không có Allow phù hợp | Từ chối theo mặc định |
| Có Allow phù hợp, không có Deny phù hợp | Có thể được phép |
| Một policy Allow, policy khác Deny cùng action/resource | Từ chối do Deny tường minh |
| Policy có action đúng nhưng resource khác | Không khớp statement đó |
| Policy có action/resource đúng nhưng condition không đạt | Statement đó không cấp quyền |

Đây là mô hình cho **permission policies trong bài học**. Với truy cập chéo tài khoản, resource policy, role session và các lớp kiểm soát quyền khác, cần kiểm tra quy tắc kết hợp của trường hợp cụ thể thay vì suy diễn chỉ từ một policy.

### 6.2. Minh họa Deny tường minh

Giả sử một custom policy cho phép ứng dụng đọc/ghi object trong thư mục hóa đơn nhưng muốn ngăn xóa:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject",
        "oss:PutObject"
      ],
      "Resource": [
        "acs:oss:*:*:company-files-dev/invoices/*"
      ]
    },
    {
      "Effect": "Deny",
      "Action": [
        "oss:DeleteObject"
      ],
      "Resource": [
        "acs:oss:*:*:company-files-dev/invoices/*"
      ]
    }
  ]
}
```

Với chỉ policy này, `DeleteObject` đã không được Allow nên vẫn bị từ chối. Statement `Deny` giúp biểu đạt **rào chắn chủ động**: nếu về sau principal nhận thêm một policy Allow rộng cho cùng thao tác, Deny phù hợp vẫn có tác dụng ưu tiên theo luật đánh giá tương ứng.

Cần thận trọng với Deny rộng: một statement Deny cho `oss:*` trên `*` có thể chặn cả hoạt động phục hồi mà nhóm vận hành dự kiến được phép. Khi có lỗi, đọc **tất cả policy có hiệu lực**, không chỉ policy vừa chỉnh sửa.

## 7. Ví dụ thiết kế quyền tối thiểu cho ứng dụng Java/Spring Boot

Giả sử `order-service` chạy trên ECS, dùng RDS để lưu dữ liệu đơn hàng và một bucket OSS riêng `company-files-dev` để lưu hóa đơn trong `invoices/`. Nhu cầu của ứng dụng:

- Có thể tải lên file PDF hóa đơn.
- Có thể tải lại file để tạo URL trả cho người đã được API xác thực.
- Không cần xóa object.
- Không cần liệt kê toàn bộ bucket hoặc thay cấu hình bucket.
- Không cần quyền quản trị ECS, RAM hay RDS chỉ để gọi OSS.

Custom policy khởi điểm:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:PutObject",
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:company-files-dev/invoices/*"
      ]
    }
  ]
}
```

Policy trên chưa tự động giải quyết các nhu cầu đặc biệt như multipart upload, ký URL với cơ chế SDK cụ thể, mã hóa bằng khóa do khách hàng quản lý, truy vấn metadata bucket hoặc cross-account. Nếu flow thực tế dùng những tính năng đó, hãy bổ sung **action cần thiết theo log và tài liệu** rồi kiểm chứng từng trường hợp.

### 7.1. Gắn policy cho RAM role của workload

Thay vì nhúng AccessKey vào `application.yml`, luồng triển khai thường được thiết kế:

```mermaid
sequenceDiagram
    actor Client as Người dùng cuối
    participant API as Spring Boot trên ECS
    participant Role as RAM role / credential provider
    participant OSS as OSS bucket
    Client->>API: GET /orders/{id}/invoice
    API->>API: Xác thực và kiểm tra quyền đơn hàng
    API->>Role: Nhận credential tạm theo cơ chế runtime
    Role-->>API: Credential hợp lệ cho role
    API->>OSS: GetObject (API dùng credential của role)
    OSS->>OSS: Đánh giá quyền và cấu hình bucket
    OSS-->>API: Object / lỗi
    API-->>Client: Nội dung được phép / phản hồi lỗi
```

Trong thực tế, **SDK credential provider** thường xử lý việc nhận và làm mới credential thay cho từng HTTP request; sơ đồ chỉ minh họa ranh giới trách nhiệm, không buộc ứng dụng gọi STS thủ công mỗi lần. Cần cấu hình cơ chế gắn/assume RAM role đúng với runtime ECS, SAE, ACK hoặc Function Compute đang dùng. Không mặc định rằng cùng một cấu hình role hoạt động giống nhau ở mọi runtime.

### 7.2. Ranh giới của ứng dụng Spring Boot

Ví dụ mã nghiệp vụ, chủ ý tách quyền của người dùng cuối với quyền cloud:

```java
@Service
public class InvoiceService {

    private final OrderRepository orders;
    private final InvoiceObjectStorage storage;

    public InvoiceService(OrderRepository orders, InvoiceObjectStorage storage) {
        this.orders = orders;
        this.storage = storage;
    }

    public InputStream downloadInvoice(String userId, String orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        if (!order.belongsTo(userId)) {
            throw new AccessDeniedException("Not allowed to read this order");
        }

        return storage.getObject(order.getInvoiceObjectKey());
    }
}
```

Đoạn mã là **mẫu ý tưởng** để trình bày thứ tự kiểm tra quyền, không phải class hoàn chỉnh có thể biên dịch độc lập: `OrderRepository`, `InvoiceObjectStorage` và exception cần được định nghĩa trong dự án. Tầng `storage` dùng OSS SDK và credential provider phù hợp; tầng service đảm bảo quyền của người dùng trước khi gọi cloud. Ngoài ra cần kiểm tra đối tượng lưu trữ có thuộc namespace hợp lệ và các quy tắc nghiệp vụ bổ sung.

Một custom policy cho role ở ECS chỉ là **một trong các điều kiện** của hệ thống an toàn. VPC/Security Group bảo vệ đường mạng; RDS có cơ chế account/permission riêng; OSS bucket policy kiểm soát thêm theo thiết kế; authentication và authorization Spring Security chịu trách nhiệm người dùng cuối.

### 7.3. Tách quyền giữa ứng dụng và người vận hành

| Principal | Nhu cầu | Loại policy gợi ý |
| --- | --- | --- |
| Runtime `order-service` | `GetObject` / `PutObject` trong prefix ứng dụng | Custom policy trên RAM role |
| Kỹ sư hỗ trợ chỉ xem tài nguyên OSS | Đọc metadata/đối tượng trong phạm vi được phép | System read-only **nếu** phạm vi phù hợp, nếu không dùng custom |
| Pipeline CI/CD | Đẩy image, triển khai phiên bản ứng dụng | Custom policy giới hạn đúng tác vụ và môi trường |
| Quản trị viên tài khoản | Quản lý RAM, tài nguyên và bảo mật khi có trách nhiệm được giao | Quyền quản trị theo chức năng; kiểm soát danh tính đặc quyền |
| Người dùng web/mobile | Đọc hóa đơn thuộc đơn hàng của mình | Phân quyền nghiệp vụ tại API; không cấp RAM user cho mỗi khách hàng |

Tách role cho runtime, pipeline và con người giúp giảm tác động nếu một credential hoặc một thành phần bị xâm nhập.

## 8. Quy trình tạo và gắn custom policy

Tên menu trên Alibaba Cloud Console có thể thay đổi theo bản giao diện, nhưng quy trình cốt lõi là:

1. **Mô tả yêu cầu quyền:** ai cần quyền, hành động nào, tài nguyên nào, trong môi trường nào; ghi lại thao tác không được phép.
2. **Xác minh action và resource:** đối chiếu danh sách quyền của dịch vụ trong tài liệu RAM; chú ý bucket-level so với object-level.
3. **Viết policy JSON:** tạo một hoặc nhiều statement `Allow` rõ ràng, dùng `Deny` có chủ đích nếu cần rào chắn.
4. **Tạo custom policy trong RAM:** đặt tên, mô tả mục đích, owner và môi trường; dùng công cụ kiểm tra cú pháp/chính sách nếu có.
5. **Gắn vào đúng principal:** user/group khi dùng cho con người, role khi dùng cho workload hoặc tích hợp được tin cậy.
6. **Kiểm tra trust policy của role:** xác thực nguồn assume role và thời hạn credential theo cơ chế hỗ trợ.
7. **Thử cả Allow và Deny:** chạy các thao tác hợp lệ và không hợp lệ với **đúng credential của principal**.
8. **Ghi nhận bằng chứng:** policy version, kết quả API, người phê duyệt quyền, ngày cần rà soát.
9. **Triển khai theo môi trường:** tạo policy và binding bằng IaC hoặc quy trình kiểm soát; tránh sửa tay lệch giữa staging và production.

Một policy tùy chỉnh có thể được cập nhật theo yêu cầu mới. Thay đổi nhỏ ở action/resource/condition cũng có thể làm hỏng nhiều ứng dụng nếu cùng policy đang gắn cho nhiều role. Vì vậy, nên ưu tiên **policy theo nhiệm vụ và môi trường**, theo dõi phụ thuộc trước khi chỉnh sửa, và kiểm thử lại sau khi cập nhật.

## 9. Lab thực hành: So sánh system policy và custom policy

**Bối cảnh:** Bạn đang quản lý môi trường development của `order-service`, muốn kiểm tra sự khác biệt giữa system policy đọc OSS và custom policy chỉ đọc hóa đơn.

### 9.1. Chuẩn bị lab

Cần một môi trường Alibaba Cloud thử nghiệm được phép sử dụng và ngân sách được giới hạn, một bucket riêng tư ví dụ `company-files-dev` và một số object giả lập:

```text
company-files-dev/
├── invoices/
│   ├── invoice-a.pdf
│   └── invoice-b.pdf
└── confidential/
    └── internal-plan.txt
```

Tệp đều là dữ liệu giả lập, không chứa thông tin cá nhân/khách hàng thật. Dùng bucket riêng cho lab để thử quyền không ảnh hưởng hệ thống đang chạy. Có thể gắn tag tài nguyên như `environment=lab` để dễ theo dõi chi phí và dọn dẹp sau bài học.

Tạo hai danh tính test theo mô hình được môi trường hỗ trợ, hoặc hai role độc lập có phiên được cấp chính xác. Mục tiêu là **mỗi lần thử phải biết credential thuộc principal nào**. Không thử nghiệm bằng access key của chủ tài khoản vì quyền quản trị của chủ tài khoản sẽ làm sai kết luận.

### 9.2. Phần A — System policy

1. Xem nội dung `AliyunOSSReadOnlyAccess` hoặc system read-only policy phù hợp ở RAM Console.
2. Gắn system policy cho principal thử nghiệm A theo đúng phạm vi cho phép.
3. Truy cập object `invoices/invoice-a.pdf` bằng API/SDK OSS phù hợp.
4. Thử đọc object `confidential/internal-plan.txt`.
5. Thử `PutObject` hoặc `DeleteObject` tới một object lab.
6. Ghi lại kết quả và giải thích sự khác nhau giữa **quyền chỉ đọc** và **quyền chỉ đọc trong một prefix**.

**Chú ý:** quyền đọc có thể chịu thêm các ràng buộc bucket policy, loại bucket hoặc cấu hình tài khoản; nếu một thử nghiệm thất bại, kiểm tra nguyên nhân thay vì mặc định system policy không cấp action đó.

### 9.3. Phần B — Custom policy

Tạo custom policy chỉ có:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": ["acs:oss:*:*:company-files-dev/invoices/*"]
    }
  ]
}
```

Gắn policy cho principal B, bảo đảm principal B **không có policy khác vô tình cấp quyền rộng**, rồi tiến hành kiểm tra:

| Thao tác thử với principal B | Kỳ vọng khi chỉ xét policy này | Điều cần quan sát |
| --- | --- | --- |
| `GetObject`: `invoices/invoice-a.pdf` | Allow | Object được tải thành công nếu không bị rào chắn khác |
| `GetObject`: `confidential/internal-plan.txt` | Deny (không có Allow khớp) | `AccessDenied` hoặc lỗi ủy quyền tương ứng |
| `PutObject`: `invoices/new.pdf` | Deny | Không được upload vì thiếu `PutObject` |
| `DeleteObject`: `invoices/invoice-a.pdf` | Deny | Không được xóa vì thiếu `DeleteObject` |
| Liệt kê toàn bộ bucket | Không tự được cấp chỉ từ `GetObject` | Xác minh action liệt kê object cần quyền riêng |
| Đọc object từ bucket khác | Deny | Resource không khớp |

Trong lab thực tế, kết quả phụ thuộc tổng quyền của principal và các chính sách liên quan; nếu khác kỳ vọng, xem mục 10 trước khi thêm quyền.

### 9.4. Phần C — Thay đổi yêu cầu

Giả sử `order-service` cần thêm chức năng upload hóa đơn. Hãy cập nhật policy B để thêm **duy nhất** `oss:PutObject` trên `invoices/*`, không mở thêm quyền đọc thư mục `confidential/` hoặc xóa file.

Thử lại ma trận và trả lời:

- Quyền mới có tác động gì tới luồng tải lên và tải xuống?
- Nếu frontend tải tệp trực tiếp lên OSS qua URL ký, backend có cần toàn bộ quyền quản trị bucket không?
- Nếu role được thêm system policy `AliyunOSSFullAccess`, còn cơ sở nào để khẳng định phạm vi chỉ nằm trong `invoices/`?
- Phải làm gì nếu một đồng nghiệp đề nghị dùng `Action: "*"` và `Resource: "*"` để “khắc phục nhanh” lỗi 403?

**Đầu ra lab:** hai file policy JSON được trình bày trong báo cáo/lưu trữ theo quy trình của nhóm; bảng test Allow/Deny; giải thích rủi ro cấp thừa quyền; danh sách policy và role đã tạo cần được dọn dẹp sau khi kết thúc thực hành. Những file này là sản phẩm học tập trong dự án lab của học viên, không phải yêu cầu tự sinh file phụ trong bước biên soạn tài liệu này.

## 10. Phân tích lỗi AccessDenied theo bằng chứng

Khi Java SDK trả lỗi phân quyền, tránh thay policy liên tục bằng cách thêm wildcard. Thay vào đó, xác định năm thông tin: **principal**, **action**, **resource**, **condition/context** và **cơ chế bảo vệ bổ sung**.

| Triệu chứng | Khả năng thường gặp | Hướng xử lý |
| --- | --- | --- |
| Principal A đọc được, principal B bị 403 | B thiếu policy hoặc role khác | Kiểm tra danh tính/role đang được SDK sử dụng |
| `GetObject` trong `invoices/` được, ngoài prefix bị 403 | Resource scope khớp thiết kế | Xác nhận đây là deny mong đợi |
| Chỉ gắn Allow nhưng vẫn bị từ chối | Có Deny hiệu lực hoặc rào chắn khác | Kiểm tra toàn bộ policy, bucket policy, session và context |
| Tạo policy xong không có quyền | Policy chưa attach hoặc gắn sai principal | Kiểm tra binding RAM user/group/role |
| ECS dùng key của developer thay vì role | Credential provider ưu tiên nguồn cấu hình khác | Kiểm tra biến môi trường, profile, instance role |
| Role không assume được | Trust policy hoặc nguồn assume không phù hợp | Kiểm tra trust principal, runtime binding, cơ chế credential |
| Chỉ lỗi khi gọi action liệt kê bucket | Thiếu quyền cấp bucket hoặc action riêng | Đối chiếu action và resource type của API |
| Thao tác cloud báo network timeout | VPC, endpoint, DNS, egress, TLS | Phân biệt lỗi kết nối với lỗi ủy quyền |
| Có quyền RAM nhưng object vẫn không tải được | Bucket policy, object, endpoint, encryption hoặc service setting | Đọc error code/request ID và tài liệu OSS |

### 10.1. Quy trình điều tra tuần tự

1. **Chứng minh danh tính thật:** runtime đang dùng RAM role nào, SDK lấy credential từ đâu, có đang dùng AccessKey cũ không?
2. **Lấy request ID và error code:** ghi nhận action, method và resource bị lỗi; tránh log bí mật.
3. **Kiểm tra statement hiệu lực:** có Allow khớp? Có Deny? Condition có thỏa? Có policy từ group/role khác?
4. **Kiểm tra lớp service:** bucket policy, địa chỉ endpoint/Region, object key, ACL và cơ chế khác được bật.
5. **Thử lại ở phạm vi hẹp:** sửa đúng action/resource/condition, chạy test Allow và Deny để bảo đảm không cấp vượt quyền.
6. **Rà soát hậu quả:** có cần cập nhật IaC, tài liệu vận hành, cảnh báo hoặc runbook không?

Ví dụ, khi thông báo lỗi cho biết `oss:GetObject` bị từ chối trên `company-files-dev/confidential/internal-plan.txt` thì đây có thể là **kết quả đúng** của policy chỉ cho phép `invoices/*`. Một lỗi 403 không nhất thiết là sự cố cần “mở quyền”.

## 11. Các thiết kế dễ sai và cách cải thiện

### 11.1. Gắn policy rộng vào ứng dụng vì tiện triển khai

**Không nên:**

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "*",
      "Resource": "*"
    }
  ]
}
```

Nội dung trên minh họa **một quyền Allow cực rộng**, không phải mẫu áp dụng. Một backend xử lý đơn hàng chỉ cần vài thao tác OSS mà có quyền quản trị tất cả dịch vụ sẽ làm tăng đáng kể tác động nếu process bị lộ credential hoặc có lỗ hổng RCE/SSRF.

**Cách cải thiện:** tách policy cho từng nhiệm vụ; lấy action từ luồng API thực tế; dùng resource scope cụ thể; dùng RAM role cho workload và kiểm tra truy cập ngoài phạm vi.

### 11.2. Chỉ hạn chế UI nhưng giữ API có quyền rộng

Ẩn nút “Xóa file” trên giao diện không làm giảm quyền của RAM role. Nếu role vẫn có `oss:DeleteObject`, bất kỳ code/SDK nào sử dụng đúng credential đó có thể thử action. Ngược lại, policy tối thiểu không thay thế kiểm tra quyền người dùng ở tầng Spring Security.

**Cách cải thiện:** kiểm soát cả phía API nghiệp vụ lẫn RAM. Áp dụng principle of least privilege với tài khoản cloud và nguyên tắc object-level authorization với người dùng ứng dụng.

### 11.3. Dùng AccessKey tĩnh cho ECS hoặc container

Một AccessKey lưu trong source, image, CI variable dùng chung hoặc log có thể bị sao chép và tồn tại quá lâu. Việc gắn thêm custom policy cho role cũng vô nghĩa nếu SDK thực tế vẫn ưu tiên access key tĩnh khác.

**Cách cải thiện:** tận dụng RAM role và cơ chế credential tạm thời của môi trường chạy; dùng credential provider thích hợp với SDK Java, hạn chế quyền của pipeline và theo dõi việc thay đổi credential.

### 11.4. Cấp quyền một lần rồi không rà soát

Hệ thống phát triển thêm chức năng mới, bucket thay đổi, môi trường tách ra và system policy của nhà cung cấp có thể được cập nhật. Policy tạo cho lab có thể tồn tại mãi nếu không có chủ sở hữu và thời hạn rà soát.

**Cách cải thiện:** đặt owner, ghi mục đích, tách dev/prod, review quyền theo kỳ hoặc khi có thay đổi lớn, thu hồi policy không còn cần thiết, phát hiện role không sử dụng, ghi log thay đổi cấu hình và kiểm soát thay đổi qua IaC.

### 11.5. Bỏ qua đường cấp quyền khác

Một principal có thể nhận quyền trực tiếp, qua RAM group hoặc role; một tài nguyên như OSS còn có cơ chế chính sách riêng. Vì vậy, xóa một Allow từ một custom policy chưa đủ chứng minh request đã bị chặn nếu các quyền khác vẫn có hiệu lực.

**Cách cải thiện:** kiểm tra tổng quyền của principal và tài nguyên; đừng đánh giá security chỉ bằng cách mở một file JSON.

## 12. Cách lựa chọn policy theo tình huống

```mermaid
flowchart TD
    Need["Xác định tác vụ và principal"] --> Narrow{"Có cần giới hạn\nAPI/tài nguyên/điều kiện?"}
    Narrow -->|Có| Custom["Thiết kế custom policy tối thiểu"]
    Narrow -->|Chưa, vai trò vận hành rộng| System{"System policy hiện có\nđúng phạm vi không?"}
    System -->|Có| AttachSystem["Gắn system policy có kiểm soát"]
    System -->|Không| Custom
    Custom --> Verify["Thử request được phép và bị từ chối"]
    AttachSystem --> Verify
    Verify --> Result{"Kết quả đúng?"}
    Result -->|Không| Diagnose["Kiểm tra principal, action,\nresource, condition và chính sách khác"]
    Diagnose --> Verify
    Result -->|Có| Release["Ghi nhận owner, môi trường,\nquy trình review và thu hồi"]
```

Bảng chọn nhanh:

| Tình huống | Khuyến nghị ban đầu | Lý do |
| --- | --- | --- |
| Người hỗ trợ cần xem thông tin ECS trong lab | Xem nội dung system read-only, dùng nếu đúng nhu cầu | Ít công soạn policy, phạm vi rộng có thể chấp nhận trong lab |
| Runtime Java chỉ đọc hóa đơn OSS | Custom policy `oss:GetObject` theo prefix | Giảm tối đa quyền của workload |
| Backend cần upload và đọc object | Custom policy `PutObject` + `GetObject` trên prefix | Rõ thao tác và tài nguyên |
| Pipeline cần triển khai vào môi trường staging | Custom policy theo công việc và môi trường | Không đồng nhất quyền deploy với quyền quản trị tài khoản |
| Đội vận hành cần quyền quản trị nhiều dịch vụ | Xác định chức năng/nhóm, chỉ gán quyền rộng khi thực sự cần | Hạn chế tài khoản đặc quyền và khả năng sai sót |
| Có yêu cầu truy cập xuyên tài khoản | RAM role + trust policy + permission policy và chính sách tài nguyên tương ứng | Phải xác minh cả khả năng assume lẫn quyền thực thi |

Không dùng cùng một policy chỉ vì các thành phần cùng thuộc hệ thống `order-service`. Runtime web, worker xử lý ảnh, migration DB và pipeline deploy có nhiệm vụ khác nhau; khi cần, mỗi thành phần nên có role riêng.

## 13. Checklist rà soát policy trước khi đưa vào production

- [ ] **Principal rõ ràng:** policy gắn cho RAM user/group/role nào? Có thực sự cần credential dài hạn không?
- [ ] **Action tối thiểu:** từng action phục vụ use case nào? Có action phá hủy hoặc quản trị ngoài nhu cầu không?
- [ ] **Resource chặt chẽ:** wildcard được dùng vì lý do gì? Action có hỗ trợ resource-level permission không?
- [ ] **Condition hợp lệ:** key và operator có được API hỗ trợ? Đã thử khi điều kiện đúng và sai?
- [ ] **Không có Deny ngoài ý muốn:** policy khác có Deny làm hỏng thao tác không? Đã xét quyền gán qua group/role?
- [ ] **Trust policy đúng:** ai được assume role, và nguồn assume có phù hợp môi trường ECS/SAE/ACK/FC?
- [ ] **Dịch vụ liên quan đúng phạm vi:** bucket policy, bảo mật RDS, cấu hình mạng/VPC và data access được kiểm tra độc lập.
- [ ] **Credential an toàn:** không chứa AccessKey, secret hay token thật trong Git, Docker image, log hoặc ví dụ tài liệu.
- [ ] **Kiểm thử dương và âm:** có bằng chứng API được phép thành công và API cấm bị từ chối.
- [ ] **Vận hành có thể kiểm soát:** biết ai sở hữu policy, cách rollback, ngày review và cách thu hồi; thay đổi được quản lý bằng quy trình/IaC.
- [ ] **Quan sát được sự cố:** log và audit trail đủ để xác định principal, action, request ID mà không tiết lộ dữ liệu nhạy cảm.
- [ ] **Chi phí và môi trường:** bài thử quyền chỉ tác động tài nguyên lab; không để lại ECS/bucket/role ngoài nhu cầu.

## 14. Câu hỏi tự luyện và bài tập mở rộng

**Câu 1.** Một kỹ sư chỉ cần xem cấu hình ECS để điều tra hiệu năng. Có nên gắn `AdministratorAccess`? Hãy đề xuất system policy hoặc custom policy phù hợp và giải thích điều cần kiểm tra trong nội dung quyền.

**Câu 2.** RAM role `invoice-reader` có custom policy Allow `oss:GetObject` trên `invoices/*`. Một policy khác có Deny `oss:GetObject` trên cùng prefix. Request đọc file có được phép không? Tại sao?

**Câu 3.** Một ứng dụng Java đã gắn role đúng nhưng vẫn bị lỗi `AccessDenied`. Hãy mô tả cách xác minh SDK đang dùng **credential của role** thay vì một AccessKey cũ trong biến môi trường.

**Câu 4.** Tại sao `Resource: "*"` đôi khi là bắt buộc cho một action nhưng vẫn cần được đánh giá rủi ro? Nêu biện pháp hạn chế tác động khi action không hỗ trợ resource-level restriction.

**Câu 5.** Khách hàng A đăng nhập vào ứng dụng và gọi `GET /orders/B/invoice`. RAM role của backend có `oss:GetObject` hợp lệ. Yêu cầu có nên thành công không? Nêu trách nhiệm kiểm tra của Spring Boot.

**Bài tập mở rộng:** Thiết kế ba RAM role cho `order-service`: `api-runtime` chỉ đọc/ghi object trong `invoices/*`, `report-worker` chỉ đọc object trong `reports/*`, `deploy-pipeline` chỉ được làm những thao tác triển khai đã xác định. Ghi rõ trust principal và nhu cầu action của mỗi role. Đối với từng role, lập ít nhất ba thử nghiệm bị từ chối; tránh tạo role hoặc policy ngoài môi trường thực hành.

**Tiêu chí đạt bài:** Bạn phân biệt được system/custom policy, đọc được nội dung JSON, giải thích đúng quan hệ Allow/Deny, chọn được phạm vi thấp nhất cho một workload Java và chứng minh quyền bằng kiểm thử cả chiều được phép lẫn bị từ chối.

## 15. Hướng đọc tài liệu chính thức

Khi áp dụng vào hệ thống thật, cần kiểm tra phiên bản hiện tại của tài liệu Alibaba Cloud thay vì sao chép policy không rõ nguồn:

1. **RAM — Overview, Policy elements và Policy syntax:** cấu trúc chính sách, loại policy, quyền cấp qua user/group/role.
2. **RAM — System policies và Custom policies:** nội dung policy hệ thống, tạo/gắn/cập nhật custom policy.
3. **RAM — Permission evaluation và Role trust policies:** quy tắc kết hợp, AssumeRole, giới hạn của role session và quyền chéo tài khoản.
4. **OSS — Actions/Resources/Condition keys for RAM:** các tên action OSS và dạng định danh resource chính xác theo API sử dụng.
5. **SDK Java — Credential providers và RAM roles:** cách dùng credential tạm cho ECS, container hoặc serverless.
6. **OSS/RDS/ECS security best practices:** các lớp kiểm soát ngoài RAM như network, bucket policy, database account, mã hóa và audit.

Tài liệu chính thức là nguồn quyết định cho action, condition, quota và behavior đang hỗ trợ tại thời điểm triển khai. Các JSON trong bài dùng bucket và dữ liệu giả để học nguyên tắc, không phải cấu hình đã được phê duyệt cho production.

---

Một policy tốt trả lời được bốn câu hỏi cụ thể: **ai đang gọi, gọi API nào, thao tác trên tài nguyên nào, và tại sao quyền đó cần tồn tại?** Policy hệ thống cho phép bắt đầu nhanh khi phạm vi phù hợp; policy tùy chỉnh giúp thể hiện ranh giới quyền sát với chức năng của người dùng và workload. Với ứng dụng Java trên Alibaba Cloud, hãy đặt ranh giới đó cùng với bảo vệ mạng, dữ liệu và phân quyền nghiệp vụ để tránh biến một lỗi của ứng dụng thành quyền truy cập rộng trên tài khoản cloud.
