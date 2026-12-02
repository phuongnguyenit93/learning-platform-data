# Cấu trúc RAM policy: Action, Resource, Effect và Condition

## 1. Policy dùng để quyết định điều gì?

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học sẽ triển khai ứng dụng trên Alibaba Cloud với VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và dịch vụ sự kiện. Một yêu cầu nền tảng xuyên suốt là mỗi con người hoặc ứng dụng chỉ được thực hiện các thao tác cần thiết. **Resource Access Management (RAM)** cung cấp cơ chế quản lý danh tính và quyền truy cập phục vụ yêu cầu này.

Bài học nằm trong chương **Danh tính và phân quyền RAM**, tập trung vào **cấu trúc policy**: cách một câu lệnh cấp hoặc từ chối quyền mô tả *hành động nào*, *trên tài nguyên nào*, *với hiệu lực gì* và *trong điều kiện nào*.

Sau bài này, người học có thể:

- Đọc và tự viết tài liệu JSON của một RAM policy với các trường **Version**, **Statement**, **Action**, **Resource**, **Effect** và **Condition**.
- Phân biệt việc chính sách **cho phép** một hành động với việc chủ thể thực tế **có thể** thực hiện hành động đó.
- Chọn đúng phạm vi action và resource, tránh cấp quyền rộng hoặc tưởng rằng đã giới hạn quyền khi thực tế chưa giới hạn.
- Giải thích vì sao một yêu cầu được cho phép, bị từ chối tường minh hoặc bị từ chối do không có quyền phù hợp.
- Sử dụng điều kiện phù hợp với ngữ cảnh yêu cầu và nhận ra giới hạn của các policy chỉ chứa điều kiện cho phép.
- Kiểm tra policy bằng các tình huống mô phỏng trước khi gắn cho RAM user hoặc RAM role.

**Phạm vi:** Bài tập trung vào chính sách quyền của RAM. Việc tạo RAM user, cấu hình role trust policy, liên kết danh tính doanh nghiệp, xử lý AccessKey và các chính sách ở tầng dịch vụ được nhắc đến khi cần để hiểu luồng kiểm soát. Cú pháp cụ thể của action, resource và condition phải được đối chiếu với tài liệu ủy quyền của **từng dịch vụ và API** tại thời điểm áp dụng.

## 2. Đặt policy đúng vị trí trong mô hình quyền truy cập

Một **RAM user** là danh tính do tổ chức quản lý trong tài khoản Alibaba Cloud. **RAM role** là vai trò mà chủ thể được phép có thể đảm nhận để sử dụng quyền được gắn với vai trò. Một **permission policy** mô tả những thao tác được cho phép hoặc bị từ chối; tài liệu policy không tự trở thành một danh tính và không tự tạo ra phiên truy cập.

Ví dụ, một ứng dụng xử lý ảnh cần tải ảnh đầu vào từ OSS và ghi ảnh đã xử lý vào một prefix kết quả. Ứng dụng cần một danh tính/role thích hợp, policy được gắn đúng đối tượng, thông tin xác thực còn hợp lệ và các điều kiện truy cập khác của hệ thống đều được đáp ứng. Chỉ soạn một JSON hợp lệ chưa đủ để ứng dụng truy cập được tài nguyên.

~~~mermaid
flowchart TD
    A["Người dùng / ứng dụng"] --> B["Danh tính RAM hoặc phiên role"]
    B --> C["Gửi yêu cầu tới API Alibaba Cloud"]
    C --> D["Đối chiếu policy và các kiểm soát liên quan"]
    D --> E{"Yêu cầu có được cấp quyền?"}
    E -->|Có| F["Dịch vụ tiếp tục kiểm tra và xử lý"]
    E -->|Không| G["Từ chối truy cập"]
    F --> H["Thực hiện thao tác nếu các điều kiện dịch vụ thỏa mãn"]
~~~

**Từ vựng quan trọng:**

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Principal / chủ thể | Danh tính hoặc phiên đang yêu cầu truy cập | RAM user, phiên đảm nhận RAM role |
| Action / hành động | Thao tác API được yêu cầu | Đọc đối tượng OSS |
| Resource / tài nguyên | Đối tượng được thao tác | Một object trong bucket OSS |
| Request context / ngữ cảnh | Thuộc tính của yêu cầu để đối chiếu điều kiện | Địa chỉ IP nguồn |
| Permission policy | Tập các phát biểu cấp/từ chối quyền | Quy tắc chỉ đọc một prefix OSS |
| Policy attachment / gắn policy | Liên kết policy với đối tượng được hỗ trợ | Gắn custom policy cho RAM role |

Một policy do người quản trị tự định nghĩa thường được gọi là **custom policy**. Alibaba Cloud cũng có các **system policy** được nhà cung cấp quản lý. Bài này ưu tiên custom policy để thấy rõ tác động của từng trường. Khi đánh giá quyền thực tế, phải xét tất cả các chính sách và cơ chế kiểm soát áp dụng cho yêu cầu.

## 3. Khung JSON của một RAM permission policy

Ví dụ dưới đây cho phép đọc các object có tên khóa bắt đầu bằng **public/** trong bucket OSS **learning-materials**. Đây là ví dụ giảng dạy; bucket và các quyền truy cập phải tồn tại và phù hợp môi trường khi sử dụng thật.

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:learning-materials/public/*"
      ]
    }
  ]
}
~~~

Các phần chính:

| Trường | Kiểu và vai trò | Bắt buộc trong ví dụ cơ bản? |
| --- | --- | --- |
| **Version** | Chuỗi xác định phiên bản ngôn ngữ policy, thường là **"1"** trong tài liệu RAM hiện hành | Có |
| **Statement** | Danh sách các phát biểu quyền; mỗi phát biểu được xét theo hành động, tài nguyên và điều kiện | Có |
| **Effect** | **"Allow"** hoặc **"Deny"** cho phát biểu | Có trong mỗi phát biểu |
| **Action** | Tên API/hành động; thường là chuỗi hoặc danh sách chuỗi | Có trong phát biểu cơ bản |
| **Resource** | Định danh tài nguyên hoặc các tài nguyên; có thể là chuỗi hoặc danh sách chuỗi | Có trong phát biểu cơ bản |
| **Condition** | Các điều kiện bổ sung dựa vào thuộc tính của yêu cầu | Tùy chọn |

**Version** là phiên bản cú pháp policy, không phải phiên bản đang triển khai của tài nguyên và không phải số lần chỉnh sửa policy. **Statement** có thể chứa một hoặc nhiều phát biểu. Một phát biểu thiếu **Condition** sẽ không bị giới hạn bởi condition trong chính phát biểu đó; quyền thực tế vẫn có thể bị hạn chế bởi các chính sách hoặc quy tắc khác.

Tài liệu policy là **JSON**: tên trường và giá trị như **"Allow"** cần đúng chính tả; không được đặt chú thích bằng dấu gạch chéo, dùng dấu phẩy thừa hoặc để biến chưa thay thế trong JSON đưa vào hệ thống. Một mẫu có cấu trúc đẹp vẫn có thể không có tác dụng nếu tên action hoặc định dạng resource không được dịch vụ hỗ trợ.

## 4. Action — yêu cầu muốn thực hiện thao tác gì?

**Action** mô tả hành động mà request cần được cấp quyền, thường theo dạng:

~~~text
<tên-dịch-vụ>:<tên-hành-động>
~~~

Ví dụ với OSS:

| Action | Ý nghĩa khái quát | Điều cần cân nhắc |
| --- | --- | --- |
| **oss:GetObject** | Lấy nội dung object | Đọc object không mặc nhiên cho phép liệt kê bucket |
| **oss:PutObject** | Ghi object | Có thể tạo hoặc ghi đè key thuộc phạm vi được cấp, tùy điều kiện dịch vụ |
| **oss:DeleteObject** | Xóa object | Tác động phá hủy dữ liệu, cần giới hạn chặt |
| **oss:ListObjects** | Liệt kê các object trong bucket | Phạm vi tài nguyên cho hành động liệt kê có thể khác phạm vi của hành động trên object |

Phạm vi áp dụng của một action phải được tra ở tài liệu **RAM authorization** của dịch vụ. Tên operation trên SDK, giao diện quản trị và action cần cấp quyền không phải lúc nào cũng được suy ra bằng cách nối tên thủ công.

Một phát biểu có thể chứa nhiều action cùng cần quyền trên một tập tài nguyên:

~~~json
{
  "Effect": "Allow",
  "Action": [
    "oss:GetObject",
    "oss:PutObject"
  ],
  "Resource": [
    "acs:oss:*:*:learning-materials/uploads/*"
  ]
}
~~~

Phát biểu trên không cấp quyền xóa object vì không có **oss:DeleteObject**. Tuy nhiên, **PutObject** có thể ghi đè object đã tồn tại; vì vậy “không được xóa” không đồng nghĩa “không thể làm thay đổi dữ liệu”.

### 4.1. Wildcard trong Action

Ví dụ:

- **"oss:GetObject"**: chỉ một action cụ thể.
- **"oss:*"**: phạm vi rộng, biểu thị các action trong namespace OSS phù hợp với quy tắc khớp của hệ thống.
- **"*"**: biểu thức action rộng nhất, có thể bao phủ các dịch vụ/hành động ngoài dự kiến nếu các điều kiện khác cũng cho phép.

Wildcard thuận tiện cho thử nghiệm nhưng nguy hiểm nếu được gắn cho danh tính sản xuất. Hãy bắt đầu từ danh sách thao tác mà workflow thực sự cần và chỉ mở rộng khi có bằng chứng thiếu quyền. Không xem wildcard trong **Action** là “an toàn” chỉ vì **Resource** đang có vẻ hẹp: một số API không hỗ trợ giới hạn tài nguyên ở mức mong muốn.

### 4.2. Action là quyền kỹ thuật, không phải vai trò nghiệp vụ

Một RAM policy không hiểu trực tiếp các yêu cầu như “nhân viên chỉ xem báo cáo tháng này” hay “ứng dụng chỉ được ghi dữ liệu đã được phê duyệt”. Những yêu cầu đó cần được chuyển thành tập API, tài nguyên, điều kiện được hỗ trợ và kiểm soát bổ sung trong ứng dụng/quy trình.

**Ví dụ:** Nhu cầu “dịch vụ chỉ đọc ảnh đầu vào” tương ứng với **GetObject** trên prefix đầu vào. Nếu ứng dụng còn cần khám phá danh sách ảnh, thao tác liệt kê là quyền **riêng biệt** và phải được đánh giá theo mô hình resource/condition mà OSS hỗ trợ.

## 5. Resource — hành động được phép trên đối tượng nào?

**Resource** thu hẹp phạm vi tài nguyên mà một phát biểu áp dụng. Trong hệ thống RAM, nhiều tài nguyên dùng định danh **Alibaba Cloud Resource Name (ACS)**, với cấu trúc khái quát:

~~~text
acs:<service>:<region>:<account>:<resource>
~~~

Cấu trúc cụ thể của phần **resource** phụ thuộc dịch vụ. Không tự suy ra đường dẫn ACS từ URL Console hoặc từ tên hiển thị tài nguyên. Một số API hỗ trợ phân quyền đến bucket/object, instance hoặc các cấp cụ thể; một số thao tác chỉ hỗ trợ **Resource: "*"**.

Ví dụ OSS:

~~~text
acs:oss:*:*:learning-materials
acs:oss:*:*:learning-materials/public/*
acs:oss:*:*:learning-materials/uploads/*
~~~

Diễn giải:

- Định danh kết thúc ở **learning-materials** đại diện cho tài nguyên bucket theo quy tắc OSS.
- Định danh kết thúc ở **public/** kèm dấu **\*** biểu thị các object có key bắt đầu bằng **public/**.
- Định danh kết thúc ở **uploads/** kèm dấu **\*** biểu thị các object trong phạm vi key **uploads/**.

OSS là object storage. “Thư mục” trong Console chủ yếu phản ánh **tiền tố (prefix) của object key**; đừng mặc định đó là một đối tượng thư mục với quyền riêng như trong hệ thống tệp truyền thống.

### 5.1. Action và Resource phải tương thích

Một lỗi phổ biến là cấp action đúng nhưng dùng resource sai loại. Ví dụ, quyền lấy object thường cần tham chiếu đến **object ARN**, còn quyền liệt kê danh sách object thường áp dụng ở **bucket ARN**.

Ví dụ hai phát biểu được viết riêng để thể hiện hai cấp tài nguyên:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:ListObjects"
      ],
      "Resource": [
        "acs:oss:*:*:learning-materials"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:learning-materials/public/*"
      ]
    }
  ]
}
~~~

**Giới hạn của ví dụ:** Phát biểu **ListObjects** ở cấp bucket có thể cho phép liệt kê các key ngoài prefix **public/**, tùy action và điều kiện cụ thể được dịch vụ hỗ trợ. Phát biểu **GetObject** chỉ cấp đọc nội dung object trong prefix đã nêu. Không được hiểu rằng giới hạn của **GetObject** tự động thu hẹp kết quả **ListObjects**. Nếu yêu cầu nghiệp vụ là chỉ thấy tên object thuộc một prefix, phải nghiên cứu quyền và **Condition** dành cho API liệt kê hoặc chọn cơ chế thiết kế bucket tách biệt.

### 5.2. Dùng dấu sao có ý nghĩa gì?

Hai cặp sau khác nhau rất lớn:

| Action | Resource | Diễn giải sơ bộ |
| --- | --- | --- |
| `oss:GetObject` | `acs:oss:*:*:learning-materials/public/*` | Đọc object trong một prefix cụ thể |
| `oss:GetObject` | `acs:oss:*:*:learning-materials/*` | Đọc object khắp bucket |
| `oss:GetObject` | `*` | Có thể đọc object trên phạm vi rộng hơn nhiều nếu các kiểm soát khác cho phép |
| `oss:*` | `*` | Cấp quyền OSS rất rộng, không phù hợp để dùng mặc định trong sản xuất |

Dấu **\*** trong các phần region/account của ví dụ là wildcard theo cú pháp ACS tương ứng, không phải bằng chứng mọi loại tài nguyên đều hỗ trợ mọi kiểu wildcard. Hãy kiểm tra tài liệu ủy quyền của action và scope tài khoản thực tế.

### 5.3. Không phải mọi thao tác đều có resource chi tiết

Các thao tác kiểu **Describe**, **List**, khám phá metadata hoặc quản lý toàn cục của một số dịch vụ có thể yêu cầu **"Resource": "*"** vì API chưa hỗ trợ resource-level authorization. Khi đó, cần giảm phạm vi bằng **Action**, **Condition** được hỗ trợ, cách phân tách tài khoản, thiết kế vai trò và cơ chế kiểm soát khác.

Đừng “chữa” lỗi AccessDenied bằng cách đổi cả **Action** lẫn **Resource** thành **"*"** rồi giữ lại cấu hình đó. Trước hết hãy tìm hành động thực sự bị từ chối, xem tài liệu hỗ trợ resource của nó và kiểm tra sự tương thích.

## 6. Effect — Allow, Deny và từ chối ngầm định

**Effect** có hai giá trị cốt lõi:

- **"Allow"**: phát biểu có thể cấp quyền cho yêu cầu phù hợp với **Action**, **Resource** và **Condition**.
- **"Deny"**: phát biểu có thể từ chối tường minh yêu cầu phù hợp với **Action**, **Resource** và **Condition**.

Cách suy luận cơ bản cho một yêu cầu trong hệ thống phân quyền:

1. Nếu một phát biểu **Deny** áp dụng, yêu cầu bị từ chối tường minh.
2. Nếu không có Deny áp dụng và có ít nhất một phát biểu **Allow** phù hợp, yêu cầu có thể được cấp quyền ở tầng chính sách đang xét.
3. Nếu không có Allow phù hợp, yêu cầu bị **từ chối ngầm định** (*implicit deny*).

Đây là mô hình lý giải cốt lõi; quyền thực tế còn chịu tác động của các chính sách khác, loại danh tính, quan hệ tin cậy của role, chính sách tài nguyên, biện pháp bảo mật và quy tắc của từng dịch vụ. **Allow trong một phát biểu không phải lời hứa API sẽ luôn thành công.**

~~~mermaid
flowchart TD
    R["Yêu cầu: principal + action + resource + context"] --> D{"Có Deny áp dụng?"}
    D -->|Có| X["Từ chối tường minh"]
    D -->|Không| A{"Có Allow phù hợp?"}
    A -->|Không| I["Từ chối ngầm định"]
    A -->|Có| C["Tiếp tục các kiểm tra ủy quyền và điều kiện dịch vụ"]
    C --> S["Thành công nếu mọi kiểm tra cần thiết đều đạt"]
~~~

### 6.1. Ví dụ Deny có độ ưu tiên cao

Chính sách dưới đây cho phép đọc, ghi và xóa object trong **uploads/** nhưng từ chối xóa object trong **uploads/locked/**:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject",
        "oss:PutObject",
        "oss:DeleteObject"
      ],
      "Resource": [
        "acs:oss:*:*:learning-materials/uploads/*"
      ]
    },
    {
      "Effect": "Deny",
      "Action": [
        "oss:DeleteObject"
      ],
      "Resource": [
        "acs:oss:*:*:learning-materials/uploads/locked/*"
      ]
    }
  ]
}
~~~

| Yêu cầu | Phát biểu phù hợp | Kết quả ở mô hình policy trên |
| --- | --- | --- |
| Lấy object **uploads/a.jpg** | Allow GetObject | Được phép ở tầng policy |
| Xóa object **uploads/a.jpg** | Allow DeleteObject | Được phép ở tầng policy |
| Xóa object **uploads/locked/a.jpg** | Cả Allow và Deny | **Bị từ chối tường minh** |
| Ghi object **uploads/locked/a.jpg** | Allow PutObject, không có Deny tương ứng | Có thể được phép ghi/ghi đè |
| Xóa object **archive/a.jpg** | Không có Allow phù hợp | **Bị từ chối ngầm định** |

Bài học từ hàng thứ tư: **chặn xóa chưa đồng nghĩa chống sửa đổi dữ liệu**. Muốn bảo vệ nội dung trong khu vực **locked/** phải thiết kế thêm hạn chế **PutObject** và các thao tác khác có khả năng thay đổi dữ liệu. Các tính năng như versioning hoặc retention của OSS, nếu sử dụng, có thể đóng vai trò phòng vệ bổ sung nhưng cần cấu hình riêng.

### 6.2. Vì sao policy Deny cần được quản lý cẩn thận?

Một Deny quá rộng có thể chặn cả quản trị viên khỏi tác vụ cần thiết, kể cả khi có Allow ở policy khác. Trước khi triển khai Deny trên tài khoản quan trọng, phải hiểu đầy đủ action/resource bị ảnh hưởng, kịch bản phục hồi và cách kiểm thử không gây khóa quyền.

Deny phù hợp để mô tả rào chắn rõ ràng; không nên thêm Deny như phản xạ cho mọi action chưa cần dùng, vì **không cấp Allow** đã dẫn đến từ chối ngầm định trong mô hình thông thường.

## 7. Condition — quyền chỉ có hiệu lực khi nào?

**Condition** mô tả điều kiện mà ngữ cảnh của yêu cầu phải thỏa mãn thì phát biểu mới áp dụng. Một điều kiện thường có ba thành phần:

1. **Toán tử điều kiện**, ví dụ **IpAddress** cho kiểm tra dải địa chỉ IP.
2. **Condition key**, ví dụ **acs:SourceIp**, cung cấp thuộc tính của yêu cầu.
3. **Giá trị mong đợi**, ví dụ dải IP mà tổ chức kiểm soát.

Ví dụ chỉ cấp đọc object trong prefix **team/** khi yêu cầu xuất phát từ dải IP minh họa:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:learning-materials/team/*"
      ],
      "Condition": {
        "IpAddress": {
          "acs:SourceIp": [
            "203.0.113.0/24"
          ]
        }
      }
    }
  ]
}
~~~

**203.0.113.0/24** là dải địa chỉ dành cho ví dụ tài liệu; cần thay bằng dải nguồn thực tế đã xác nhận nếu áp dụng. Trong môi trường có NAT, VPN hoặc proxy, địa chỉ IP mà Alibaba Cloud nhìn thấy có thể là địa chỉ egress công khai, khác IP cục bộ của máy người dùng.

Ví dụ minh họa cách đọc kết hợp bốn thành phần:

> **Effect = Allow** thao tác **Action = oss:GetObject** trên **Resource = object thuộc team/**, nhưng chỉ khi **Condition = IP nguồn nằm trong dải được chỉ định**.

### 7.1. Condition là phép lọc cho một phát biểu

Nếu yêu cầu không thỏa mãn Condition trong phát biểu **Allow**, phát biểu đó **không cấp quyền**. Điều này rất khác với một phát biểu **Deny** được kích hoạt.

Giả sử cùng một RAM user còn có policy khác cho phép **oss:GetObject** trên toàn bộ bucket mà không có điều kiện IP. Khi đó policy **Allow + Condition** ở ví dụ **không tạo được giới hạn IP toàn cục**. Quyền có thể vẫn đến từ Allow còn lại. Nếu mục tiêu là ràng buộc toàn bộ đường truy cập, cần xem xét tổng thể các Allow, cơ chế Deny thích hợp và các kiểm soát đi kèm.

### 7.2. Condition key phụ thuộc dữ liệu và khả năng hỗ trợ

Không phải dịch vụ/API nào cũng cung cấp cùng một tập condition key hoặc áp dụng chúng giống nhau. Một condition key không tồn tại trong ngữ cảnh có thể làm kết quả so khớp khác dự tính, tùy toán tử và quy tắc đánh giá. Vì thế:

- Chọn condition key từ tài liệu của **RAM** hoặc tài liệu **authorization** chính thức cho action cụ thể.
- Kiểm tra loại giá trị: chuỗi, số, boolean, thời gian, IP và danh sách không thể thay thế nhau tùy tiện.
- Xác nhận cách hệ thống xử lý **nhiều giá trị**, **nhiều condition key**, key không có trong yêu cầu và toán tử phủ định trước khi triển khai.
- Kiểm thử cả tình huống điều kiện **đúng**, **sai** và **thiếu dữ liệu** nếu phù hợp.
- Xác nhận nguồn dữ liệu phản ánh điều định kiểm soát: IP public, tag, thời gian, thông tin MFA hoặc thuộc tính khác chỉ khi dịch vụ hỗ trợ.

Không nên tự phát minh tên condition key hay giả định điều kiện theo prefix, tag hoặc MFA đều được hỗ trợ cho mọi action.

### 7.3. So sánh các cách kiểm soát cùng mục tiêu

Mục tiêu “chỉ cho nhân sự trực ca tải báo cáo” có thể cần nhiều lớp:

| Yêu cầu | Công cụ phù hợp | Giới hạn cần nhận biết |
| --- | --- | --- |
| Chỉ được đọc | **Action: oss:GetObject** | Không tự hạn chế đường dẫn hoặc thời gian |
| Chỉ đọc object thuộc báo cáo | **Resource** theo bucket và prefix | Không tự hạn chế liệt kê thông tin |
| Chỉ đọc từ mạng doanh nghiệp | **Condition** dùng key IP phù hợp | Có thể bị Allow khác vượt qua nếu không thiết kế tổng thể |
| Chỉ nhân sự trực ca truy cập | RAM user/role, nhóm, quy trình cấp và thu hồi | Policy không tự biết lịch trực khi không có ngữ cảnh hỗ trợ |
| Ngăn công khai dữ liệu | OSS bucket policy/ACL, chặn public và các cấu hình liên quan | Cần kiểm tra cùng với chính sách RAM |

**Condition** giúp biểu đạt yêu cầu theo ngữ cảnh, nhưng không thể thay thế toàn bộ cơ chế quản trị danh tính, xác thực và quản lý vòng đời dữ liệu.

## 8. Cách hệ thống so khớp một request với policy

Để đọc hoặc rà lỗi policy, mô tả một request bằng bộ bốn:

~~~text
Request = (principal, action, resource, context)
~~~

Ví dụ:

~~~text
principal: RAM role mà worker xử lý ảnh đang sử dụng
action:    oss:GetObject
resource:  acs:oss:*:*:learning-materials/team/img-001.png
context:   acs:SourceIp = 203.0.113.42
~~~

Khi phân tích ví dụ ở mục 7, thực hiện từng bước:

1. **Chủ thể:** xác nhận ứng dụng đang dùng đúng RAM role hoặc phiên được ủy quyền, policy đã gắn đúng nơi.
2. **Action:** đối chiếu action của API với **oss:GetObject**.
3. **Resource:** object **team/img-001.png** phù hợp tiền tố **team/** của ARN được cấp.
4. **Condition:** địa chỉ **203.0.113.42** thuộc dải **203.0.113.0/24** của ví dụ.
5. **Effect:** phát biểu phù hợp cho phép yêu cầu trong phạm vi policy đó.
6. **Kiểm tra còn lại:** kiểm tra các policy/giới hạn áp dụng khác, xác thực, tồn tại của object và điều kiện hoạt động dịch vụ.

Nếu đổi **action** thành **oss:DeleteObject**, phát biểu không còn phù hợp. Nếu đổi **resource** sang **archive/img-001.png**, phát biểu cũng không phù hợp. Nếu giữ action và resource nhưng đổi IP nguồn ra ngoài dải, điều kiện không phù hợp.

### 8.1. Bảng quyết định của ví dụ theo IP

Giả định duy nhất policy ở mục 7 đang tạo Allow và không có các kiểm soát khác làm thay đổi kết quả:

| Action | Object key | IP nguồn | Kết luận |
| --- | --- | --- | --- |
| oss:GetObject | team/img-001.png | 203.0.113.42 | Allow phù hợp |
| oss:GetObject | team/img-001.png | 198.51.100.42 | Không có Allow phù hợp |
| oss:PutObject | team/img-001.png | 203.0.113.42 | Không có Allow phù hợp |
| oss:GetObject | private/img-001.png | 203.0.113.42 | Không có Allow phù hợp |

Các IP **198.51.100.0/24** và **203.0.113.0/24** ở đây chỉ là IP minh họa trong tài liệu kỹ thuật. Bảng dùng để học đánh giá policy, không phải minh chứng rằng một API thật đã được gọi thành công hoặc bị từ chối.

### 8.2. Ba kiểu kết quả cần tách bạch

- **Có Allow phù hợp:** Có thể đi tiếp các kiểm tra ủy quyền/điều kiện khác.
- **Không có Allow phù hợp:** Thiếu quyền ở tầng policy đang xem; thường dẫn tới AccessDenied.
- **Có Deny phù hợp:** Bị từ chối tường minh; một Allow thông thường khác không làm mất hiệu lực Deny.

Ngoài ra, API có thể thất bại vì object không tồn tại, sai region, endpoint không hợp lệ, thông tin xác thực hết hạn, bucket policy hoặc cấu hình dịch vụ khác. Không quy mọi lỗi API thành lỗi cú pháp RAM policy.

## 9. Thiết kế policy theo nguyên tắc quyền tối thiểu

Giả sử một hệ thống trên Alibaba Cloud có luồng:

~~~mermaid
flowchart LR
    U["Người dùng tải ảnh lên"] --> O1["OSS: incoming/"]
    O1 --> W["Worker xử lý ảnh"]
    W --> O2["OSS: processed/"]
    W --> L["Dịch vụ giám sát/log"]
~~~

Worker cần **đọc ảnh đầu vào** và **ghi ảnh đầu ra** trong cùng bucket **image-workflow**. Không có nhu cầu xóa ảnh, thay đổi chính sách bucket hay quản trị ECS.

Một custom RAM permission policy minh họa:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:image-workflow/incoming/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "oss:PutObject"
      ],
      "Resource": [
        "acs:oss:*:*:image-workflow/processed/*"
      ]
    }
  ]
}
~~~

**Quyền đã cấp:** đọc object trong prefix **incoming/**, ghi object trong prefix **processed/**. Quyền **không** được cấp trong chính sách này: xóa object, đọc object thuộc prefix ngoài **incoming/**, thay đổi bucket hoặc gọi các API ECS/VPC.

**Giới hạn phải đánh giá riêng:**

- Nếu worker cần duyệt danh sách object, policy này chưa có action liệt kê. Có thể thiết kế luồng sự kiện để worker nhận chính xác object key và tránh cần liệt kê, hoặc cấp quyền liệt kê theo cơ chế hỗ trợ.
- Nếu worker phải giải mã object bằng một dịch vụ quản lý khóa, có thể cần quyền bổ sung đối với dịch vụ đó.
- Nếu SDK dùng các API bổ sung, phải phân tích hành động thực sự được gọi thay vì mở rộng bừa.
- Nên gắn policy cho **RAM role** được workload đảm nhận theo cơ chế hỗ trợ; quản lý thông tin xác thực ngắn hạn và giới hạn truy cập phù hợp.
- Worker không nên cần mật khẩu hoặc AccessKey dài hạn của chủ tài khoản Alibaba Cloud.

### 9.1. Viết yêu cầu nghiệp vụ thành bảng quyền

| Thành phần | Nhu cầu | Action dự kiến | Resource dự kiến |
| --- | --- | --- | --- |
| Worker | Đọc ảnh mới | oss:GetObject | image-workflow/incoming/* |
| Worker | Lưu ảnh đã xử lý | oss:PutObject | image-workflow/processed/* |
| Worker | Xóa ảnh đầu vào | Không có nhu cầu | Không cấp |
| Worker | Xóa hoặc sửa bucket | Không có nhu cầu | Không cấp |
| Worker | Liệt kê tất cả bucket trong tài khoản | Không có nhu cầu | Không cấp |

Bảng này là một **hợp đồng quyền truy cập** để lập trình viên và người vận hành kiểm tra chéo. Nếu yêu cầu thay đổi, trước tiên cập nhật nhu cầu và bằng chứng kỹ thuật, sau đó mới sửa policy.

### 9.2. Tách policy theo trách nhiệm

Nếu một workload vừa xử lý object vừa tự quản trị quyền truy cập OSS, chính sách sẽ khó kiểm soát. Nên tách vai trò:

- **Runtime role:** chỉ quyền đọc/ghi dữ liệu cần cho ứng dụng.
- **Deployment role:** quyền triển khai tài nguyên trong phạm vi pipeline.
- **Security/operations role:** quyền xem cấu hình, kiểm tra nhật ký hoặc xử lý sự cố theo trách nhiệm.

Việc tách vai trò cần đi cùng quy trình assume role, giới hạn phiên, MFA nơi phù hợp và kiểm tra tích hợp. Không tự động cho rằng chỉ vì tên vai trò là **readonly** thì nó không có quyền ghi; nội dung policy gắn thực tế mới quyết định.

## 10. Quy trình tạo và kiểm tra custom policy

Khi thực hành trên tài khoản được phép sử dụng, có thể đi theo trình tự sau. Giao diện RAM Console và tên nút có thể thay đổi theo thời gian; hãy đối chiếu hướng dẫn sản phẩm hiện hành.

### Bước 1 — Xác định tài nguyên và thao tác

Mô tả đầu vào bằng câu nghiệp vụ, ví dụ “worker cần đọc object từ incoming/ và ghi object vào processed/”. Liệt kê bucket, prefix, region, chủ tài khoản, service và endpoint liên quan. Phân biệt các thao tác **cần ngay** với thao tác **có thể cần sau**.

### Bước 2 — Tra tài liệu ủy quyền

Với từng API, xác nhận:

- Tên RAM **Action** chính xác.
- Resource type, mẫu ACS và khả năng resource-level authorization.
- Condition key và toán tử được hỗ trợ.
- Các action bổ sung hoặc quyền phụ thuộc nếu API cần.
- Các hạn chế đặc thù của dịch vụ và hình thức xác thực.

Đây là bước quyết định để tránh mẫu policy nhìn hợp lý nhưng không thực thi như dự định.

### Bước 3 — Viết JSON nhỏ nhất

Bắt đầu bằng **Allow** với danh sách action cụ thể và resource hẹp. Gộp các action vào một statement khi chúng thực sự có cùng phạm vi resource/condition; tách statement khi khác nhau. Chỉ thêm Condition hoặc Deny khi đã xác định rõ mục tiêu và khả năng tương thích.

### Bước 4 — Xác minh cú pháp và giới hạn policy

Dùng trình soạn thảo JSON hoặc chức năng tạo/kiểm tra policy của RAM Console để kiểm tra định dạng. Một JSON parse được chưa chứng minh tên action, ARN hoặc condition đúng. Khi tạo policy trong Console/API, phân biệt **tên chính sách** với nội dung tài liệu **PolicyDocument**.

### Bước 5 — Gắn cho danh tính thử nghiệm

Ưu tiên môi trường dev/sandbox và RAM user/role chuyên dụng, có phạm vi giới hạn. Không thử với khóa truy cập chủ tài khoản. Kiểm tra role trust/việc đảm nhận role nếu dùng RAM role. Áp dụng cùng phương thức thông tin xác thực mà ứng dụng dự kiến sử dụng.

### Bước 6 — Kiểm thử cả trường hợp được và không được

Ví dụ với policy worker ở mục 9:

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Đọc incoming/a.png | Được phép nếu các kiểm soát khác không chặn |
| Ghi processed/a.png | Được phép nếu các kiểm soát khác không chặn |
| Đọc processed/a.png | Không được policy này cấp |
| Ghi incoming/a.png | Không được policy này cấp |
| Xóa incoming/a.png | Không được policy này cấp |
| Gọi thao tác quản trị bucket | Không được policy này cấp |

Lưu ý: khi tài khoản thử nghiệm còn các policy khác, kết quả có thể khác kỳ vọng từ **một** policy riêng lẻ. Trước khi kết luận policy đúng, đối chiếu toàn bộ quyền hiệu lực và log/diagnostic phù hợp.

### Bước 7 — Triển khai, theo dõi và rà soát

Ghi lại mục đích, người sở hữu, ứng dụng được dùng, những action/resource đã cấp và ngày rà soát. Khi workflow hoặc nhân sự đổi, thu hẹp hoặc thu hồi quyền không còn cần. Dịch vụ giám sát, nhật ký thao tác và cảnh báo có thể giúp phát hiện sử dụng quyền bất thường; phạm vi ghi nhận cần cấu hình theo dịch vụ và chính sách lưu trữ.

## 11. Những lỗi đọc policy dễ dẫn tới phân quyền sai

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng **oss:GetObject** và cho rằng đã được **ListObjects** | Giao diện/SDK không liệt kê được đối tượng | Xác định API liệt kê cần dùng và chính sách phù hợp |
| Dùng bucket ARN cho action thao tác trên object | Resource không khớp, AccessDenied | Dùng object ARN theo định dạng của OSS |
| Gộp action với resource không tương thích | Một phần hành động không được cấp đúng | Tách statement theo resource type |
| Dùng **Resource: "*"** để sửa lỗi vội | Mở rộng quyền ngoài phạm vi cần thiết | Tra API authorization, chỉ dùng wildcard khi bắt buộc |
| Tưởng **Allow + Condition** sẽ cấm mọi truy cập ngoài điều kiện | Allow khác vẫn có thể cấp quyền | Rà soát toàn bộ policy, thiết kế giới hạn tổng thể |
| Chặn **DeleteObject** nhưng vẫn cho **PutObject** mọi nơi | Vẫn có thể thay đổi nội dung object | Mô hình hóa cả ghi đè và các thao tác thay đổi dữ liệu |
| Chỉ đọc một policy của user | Bỏ sót quyền từ policy khác, nhóm, role hoặc tầng dịch vụ | Kiểm tra quyền hiệu lực trong toàn bộ ngữ cảnh |
| Dùng condition key không được hỗ trợ | Điều kiện không có hiệu lực như kỳ vọng | Xác minh tài liệu service authorization và kiểm thử |
| Cho RAM role quyền đúng nhưng cấu hình trust sai | Workload không đảm nhận được role | Tách kiểm tra trust policy và permission policy |
| Gắn policy rộng cho production để tiết kiệm thời gian | Tăng tác động khi thông tin xác thực bị lộ | Tách quyền theo công việc, ghi nhận và rà soát định kỳ |

Một số hành vi sai quyền không phát sinh lỗi ngay: ví dụ cho phép liệt kê bucket rộng hơn yêu cầu có thể vẫn chạy “thành công”, nhưng vô tình để lộ tên object nhạy cảm. Vì vậy kết quả kiểm thử phải bao gồm cả **điều không được phép xảy ra**, không chỉ các ca chạy thành công.

## 12. Phân biệt permission policy và role trust policy

Cả hai có thể dùng cấu trúc JSON và có từ **Statement**, **Effect**, **Action**, nhưng trả lời hai câu hỏi khác nhau:

- **Permission policy:** Sau khi có danh tính hoặc phiên hợp lệ, chủ thể được gọi API nào trên tài nguyên nào? Đây là loại chính sách chính của bài học.
- **Role trust policy:** Ai được phép đảm nhận vai trò? Phần này có thể sử dụng cấu trúc liên quan **Principal** và hành động như **sts:AssumeRole**, theo quy tắc RAM role.

Một role có permission policy cho **oss:GetObject** vẫn không sử dụng được nếu workload không thể đảm nhận role. Ngược lại, đảm nhận role thành công không có nghĩa role có quyền truy cập mọi bucket. Không sao chép nguyên xi mẫu permission policy vào trust policy hoặc ngược lại; hai loại policy có mục đích và trường cú pháp riêng.

## 13. Bài thực hành: phân tích và sửa policy

**Bối cảnh:** Nhóm phát triển quản lý bucket OSS **training-reports**. Ứng dụng báo cáo chỉ cần đọc các object trong prefix **daily/** và không được xóa hoặc sửa nội dung. Một thành viên đề xuất:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:*"
      ],
      "Resource": [
        "*"
      ]
    }
  ]
}
~~~

**Yêu cầu thực hành:**

1. Chỉ ra vì sao policy trên vượt xa nhu cầu nghiệp vụ.
2. Viết một policy giới hạn việc đọc object trong **training-reports/daily/**.
3. Giải thích ứng dụng có liệt kê được danh sách object từ policy vừa viết hay không.
4. Xét tình huống bổ sung: chỉ cho đọc từ một dải IP nguồn. Đặt **Condition** ở đâu, và vì sao phải rà soát các policy khác?
5. Nêu các ca kiểm thử tích cực và tiêu cực để bảo đảm yêu cầu chỉ đọc.

### Gợi ý lời giải

Policy quyền tối thiểu theo yêu cầu “biết chính xác object key và chỉ cần đọc”:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:training-reports/daily/*"
      ]
    }
  ]
}
~~~

Giải thích:

- **Action** chỉ có quyền đọc object; không có thao tác ghi, xóa hoặc quản trị.
- **Resource** chỉ khớp object key bắt đầu bằng **daily/** trong bucket được chọn.
- **Effect = Allow** xác lập quyền được cấp nếu request khớp.
- **Condition** vắng mặt vì yêu cầu cơ bản chưa có ràng buộc theo ngữ cảnh.

Policy này **không tự cấp quyền liệt kê object**. Nếu ứng dụng cần ListObjects, phải bổ sung action với bucket resource và kiểm tra liệu có thể giới hạn phạm vi liệt kê như yêu cầu hay không. Một lựa chọn kiến trúc khác là truyền object key trực tiếp từ luồng sự kiện thay vì cấp quyền liệt kê toàn bucket.

Khi thêm giới hạn IP, có thể bổ sung **Condition** dạng **IpAddress/acs:SourceIp** như ví dụ ở mục 7. Khi đó policy chỉ tạo **Allow có điều kiện**, không tự động thu hồi Allow mà RAM user/role nhận từ nơi khác.

**Ca thử tích cực:** lấy **daily/2026-11-29.json** bằng danh tính và thông tin xác thực thử nghiệm hợp lệ. **Ca thử tiêu cực:** thử đọc **private/summary.json**, ghi **daily/test.json**, xóa **daily/test.json**, và truy cập từ IP không thỏa Condition khi sử dụng biến thể có điều kiện. Chỉ kiểm thử trên dữ liệu thử nghiệm hoặc quyền đã được phê duyệt, tránh gây ảnh hưởng dữ liệu sản xuất.

## 14. Từ bài policy đến vận hành Alibaba Cloud

Một policy tốt nối kết trực tiếp thiết kế hệ thống với kiểm soát bảo mật và chi phí:

- **VPC và ECS:** xác định API tạo/sửa/xóa mạng và máy chủ, tránh cấp quyền quản trị hạ tầng cho runtime application.
- **OSS và cơ sở dữ liệu:** phân định quyền đọc, ghi, liệt kê và quản trị; không suy ra quyền của dịch vụ này từ cú pháp dịch vụ khác.
- **Container và serverless:** thiết kế quyền cho workload/role để runtime chỉ gọi các API cần thiết, ưu tiên thông tin xác thực tạm thời khi nền tảng hỗ trợ.
- **Tích hợp sự kiện:** phân biệt quyền tạo/cấu hình luồng sự kiện với quyền xử lý dữ liệu của consumer.
- **Giám sát và kiểm soát chi phí:** giới hạn ai có thể xem log, tạo tài nguyên hoặc điều chỉnh cấu hình tính phí; theo dõi quyền nhạy cảm và hoạt động bất thường.

Khi xem một policy bất kỳ, hãy đọc theo trình tự: **Ai được gắn policy? Action nào? Resource nào? Effect gì? Condition nào? Các policy và lớp kiểm soát khác là gì?**. Trả lời đủ các câu hỏi đó mới có thể đánh giá liệu RAM policy thực sự áp dụng nguyên tắc quyền tối thiểu cho ứng dụng Alibaba Cloud.
