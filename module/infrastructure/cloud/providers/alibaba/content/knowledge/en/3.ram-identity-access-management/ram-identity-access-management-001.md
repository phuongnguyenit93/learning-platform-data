# RAM user, RAM group và RAM role trên Alibaba Cloud

## 1. Vì sao cần phân biệt ba loại danh tính?

Khi triển khai ứng dụng trên Alibaba Cloud, tài nguyên như VPC, ECS, OSS, cơ sở dữ liệu, container hay dịch vụ serverless cần được truy cập bởi **người dùng, chương trình và dịch vụ**. Nếu mọi người và mọi ứng dụng đều dùng tài khoản Alibaba Cloud chính với quyền quản trị toàn bộ, một thông tin đăng nhập bị lộ hoặc một thao tác nhầm có thể ảnh hưởng đến nhiều tài nguyên.

**Resource Access Management (RAM)** là dịch vụ quản lý danh tính và quyền truy cập trên Alibaba Cloud. RAM giúp xác định **ai hoặc thành phần nào được phép thực hiện hành động gì trên tài nguyên nào, trong điều kiện nào**. Ba đối tượng nền tảng là:

- **RAM user:** danh tính có thể được cấp thông tin xác thực riêng cho một người hoặc một trường hợp sử dụng cụ thể.
- **RAM group:** tập hợp các RAM user để quản lý quyền chung; bản thân nhóm không đăng nhập hay gọi API.
- **RAM role:** danh tính được một chủ thể đáng tin cậy **assume (nhận vai trò)** trong một khoảng thời gian để có quyền của role, thường thông qua thông tin xác thực tạm thời.

Trong học phần **CLOUD_PROVIDERS_ALIBABA**, nắm vững ba đối tượng này là bước đầu để triển khai hạ tầng Alibaba Cloud an toàn, từ ECS, OSS, VPC và cơ sở dữ liệu đến ACK, serverless, giám sát và tự động hóa. Sau bài học, người học có thể chọn loại danh tính phù hợp, gán chính sách quyền tối thiểu, giải thích luồng assume role và kiểm tra quyền truy cập bằng các trường hợp cho phép/từ chối.

## 2. Mô hình danh tính và quyền trong RAM

### 2.1. Tài khoản Alibaba Cloud và các danh tính RAM

**Tài khoản Alibaba Cloud (Alibaba Cloud account)** là chủ sở hữu của tài nguyên và có phạm vi quyền rộng. Từ tài khoản này, người quản trị có thể tạo danh tính RAM và phân quyền để thực hiện công việc thường ngày. Không nên dùng tài khoản chính cho hoạt động vận hành thông thường; cần bảo vệ thông tin đăng nhập và thiết lập xác thực mạnh, bao gồm MFA khi khả dụng.

Ba đối tượng RAM giải quyết các câu hỏi khác nhau:

| Đối tượng | Đại diện cho | Có danh tính riêng? | Có thể đăng nhập/gọi API trực tiếp? | Cách nhận quyền |
| --- | --- | --- | --- | --- |
| RAM user | Người dùng hoặc tác nhân được cấp danh tính lâu dài | Có | Có thể, nếu được cấp cơ chế xác thực tương ứng | Policy gán trực tiếp và policy qua RAM group |
| RAM group | Tập hợp nhiều RAM user | Là đối tượng quản trị nhóm | Không | Policy gán cho group có hiệu lực với RAM user thuộc nhóm |
| RAM role | Một bộ quyền được sử dụng qua cơ chế assume role | Có | Không dùng kiểu đăng nhập cố định như user; phải được assume qua cơ chế được hỗ trợ | Policy gán cho role, trong phạm vi phiên đã assume |

**Lưu ý:** RAM user có thể tồn tại mà không được cấp mật khẩu console hoặc AccessKey. Việc tạo user không tự động có nghĩa user đã được phép truy cập tài nguyên. Tương tự, role cần cấu hình **ai được assume** và **role được phép làm gì**; hai câu hỏi này được giải quyết bằng các chính sách khác nhau.

### 2.2. Authentication, authorization và policy

- **Authentication (xác thực)**: xác định ai đang đăng nhập hoặc đang gọi API, ví dụ xác thực thông qua console, AccessKey, liên kết định danh hoặc token tạm thời.
- **Authorization (ủy quyền/phân quyền)**: quyết định hành động có được thực hiện trên tài nguyên mục tiêu hay không.
- **Policy (chính sách)**: tài liệu mô tả tập hợp quyền, thường chứa Effect, Action, Resource và khi cần là Condition.
- **Principal (chủ thể)**: danh tính hoặc thực thể thực hiện yêu cầu, ví dụ một RAM user hoặc phiên RAM role.
- **Resource (tài nguyên)**: đối tượng được truy cập, ví dụ bucket OSS, object, instance ECS hoặc một resource ARN phù hợp.

Một policy có thể được gán cho RAM user, RAM group hoặc RAM role theo cơ chế RAM hỗ trợ. Cần phân biệt **policy cấp quyền** với **trust policy** của role, được trình bày ở phần sau.

### 2.3. Quan hệ tổng quan

~~~mermaid
flowchart TB
    OWNER[Tài khoản Alibaba Cloud]
    OWNER --> U1[RAM user: An]
    OWNER --> U2[RAM user: Bình]
    OWNER --> G[RAM group: Developers]
    U1 --> G
    U2 --> G
    G --> GP[Permission policy: quyền nhóm]
    OWNER --> R[RAM role: LessonReadRole]
    SERVICE[ECS / chủ thể đáng tin cậy] -->|"Assume role qua STS"| R
    R --> RP[Permission policy: đọc object cho phép]
    GP --> API[Alibaba Cloud API / tài nguyên]
    RP --> API
~~~

*Sơ đồ thể hiện quan hệ logic. Group chỉ gồm RAM user; role không phải thành viên của group. Quyền thực tế còn phụ thuộc điều kiện chính sách và các cơ chế kiểm soát khác áp dụng cho tài nguyên.*

## 3. RAM user: danh tính riêng để thao tác

### 3.1. Đặc điểm và vòng đời

**RAM user** được tạo trong phạm vi một tài khoản Alibaba Cloud và có danh tính riêng. Tùy mục đích, người quản trị có thể cấu hình:

1. **Truy cập console:** phương thức đăng nhập vào giao diện quản trị, có thể đi kèm MFA.
2. **Truy cập API:** cơ chế xác thực phù hợp cho công cụ hoặc chương trình, trong đó AccessKey là một dạng thông tin xác thực dài hạn cần được bảo vệ kỹ.
3. **Phân quyền:** gắn policy trực tiếp vào user hoặc thông qua một hay nhiều RAM group.
4. **Thu hồi quyền:** xóa khỏi group, tháo policy, vô hiệu hóa/thu hồi thông tin xác thực và cuối cùng xóa danh tính khi không còn cần thiết.

Một RAM user không có quyền mặc định để tùy ý quản lý toàn bộ ECS, VPC hay OSS. Quyền có hiệu lực từ các chính sách được gán và các cơ chế áp dụng tại thời điểm gọi API.

### 3.2. Khi nào nên sử dụng RAM user?

Các tình huống có thể dùng RAM user gồm:

- Nhân sự quản trị hoặc kỹ thuật cần một danh tính riêng, có thể truy vết, trong khi chưa sử dụng cơ chế đăng nhập liên kết hoặc SSO.
- Một hệ thống cũ cần cơ chế xác thực tương thích với RAM user, sau khi đã xem xét khả năng chuyển sang role và token tạm thời.
- Tài khoản tác vụ có phạm vi hẹp và được quản lý chặt chẽ trong trường hợp nền tảng tích hợp chưa hỗ trợ cơ chế phù hợp hơn.

Với môi trường doanh nghiệp có hệ thống quản lý danh tính tập trung, cần **ưu tiên đánh giá SSO/federation và role** trước khi tạo nhiều RAM user dành cho con người. Với ứng dụng chạy trên ECS hoặc nền tảng cloud hỗ trợ vai trò workload, **ưu tiên RAM role và credentials tạm thời** hơn lưu AccessKey dài hạn trong mã nguồn.

### 3.3. Những rủi ro thường gặp

**Dùng chung một user cho cả đội.** Không xác định được người chịu trách nhiệm cho thao tác, khó thu hồi quyền của một cá nhân và tăng nguy cơ lộ credential.

**Cấp quản trị rộng cho user mới.** Khi user chỉ cần đọc object từ một thư mục OSS, không cần cấp quyền quản trị tài khoản hoặc quyền đối với mọi bucket.

**Đưa AccessKey vào Git, biến build không bảo vệ hoặc log.** AccessKey có thể bị sao chép và sử dụng ngoài ý muốn. Nếu đã lộ, phải thu hồi/luân chuyển theo quy trình và điều tra các hành động liên quan.

**Không xử lý vòng đời nhân sự.** Khi đổi vị trí hoặc rời tổ chức, cần thu hồi nhóm/quyền, phiên truy cập và credential tương ứng theo quy trình.

## 4. RAM group: quản lý quyền theo nhóm người dùng

### 4.1. Cách hoạt động

**RAM group** là tập hợp RAM user. Người quản trị gán policy cho group để các thành viên nhận quyền chung. Group không có mật khẩu, AccessKey hay token đại diện cho chính nhóm và không phải chủ thể đăng nhập.

Giả sử có nhóm phát triển nền tảng học trực tuyến:

| RAM group | Thành viên ví dụ | Nhu cầu quyền |
| --- | --- | --- |
| Developers | An, Bình | Xem log và trạng thái tài nguyên trong môi trường phát triển |
| Operators | Chi, Dũng | Thao tác vận hành trên tài nguyên được giao |
| Auditors | Hà | Chỉ đọc cấu hình và dữ liệu audit được cho phép |

Khi Bình gia nhập nhóm Developers, policy của nhóm có thể áp dụng cho Bình mà không phải gán lại từng policy. Khi Bình chuyển sang vận hành, quản trị viên có thể thay đổi membership theo vai trò công việc.

### 4.2. Quyền trực tiếp và quyền qua group

Một RAM user có thể có:

- Các policy **gán trực tiếp** cho user.
- Các policy **gán thông qua group** mà user là thành viên.
- Các giới hạn hoặc điều kiện khác liên quan đến yêu cầu cụ thể.

Theo nguyên tắc đánh giá cơ bản, một hành động cần được cho phép bởi chính sách có hiệu lực, còn chính sách **Deny** tường minh phù hợp có thể chặn hành động ngay cả khi ở nơi khác có **Allow**. Không nên suy rằng các policy Allow gộp lại luôn cho phép nếu còn ràng buộc ở cấp tài nguyên, điều kiện hay quản trị khác.

Ví dụ: group Developers có quyền đọc log của môi trường phát triển, trong khi user An được giao thêm quyền xem cấu hình một bucket chuyên biệt. Quyền riêng nên có lý do và thời điểm rà soát, tránh tích lũy vô hạn.

### 4.3. Thiết kế group dễ quản trị

- Tạo group theo **chức năng công việc và phạm vi quyền**, thay vì theo tên từng dự án nhỏ không ổn định.
- Phân biệt **development, staging, production** bằng policy và tài nguyên; không mặc định quyền môi trường thử nghiệm cũng áp dụng ở production.
- Dùng policy gắn group cho các quyền phổ biến; hạn chế ngoại lệ gán trực tiếp quá nhiều.
- Định kỳ kiểm tra thành viên, nhu cầu tiếp tục sử dụng quyền và các trường hợp xung đột nhiệm vụ.
- Không coi group là cơ chế cấp quyền cho ECS hay pod Kubernetes: các workload cần danh tính và cơ chế assume role thích hợp.

## 5. RAM role: quyền được nhận qua phiên tạm thời

### 5.1. RAM role khác RAM user ở đâu?

**RAM role** là một danh tính có tên và bộ policy quyền hạn nhưng được sử dụng sau khi một **chủ thể đã được tin cậy** thực hiện thao tác assume role. Thay vì phát một AccessKey dài hạn riêng cho từng ứng dụng, hệ thống có thể sử dụng **Security Token Service (STS)** hoặc cơ chế được hỗ trợ để nhận credentials tạm thời cho phiên role.

Một bộ credentials tạm thời thường bao gồm:

- AccessKey ID.
- AccessKey Secret.
- Security Token.
- Thời điểm hết hạn của phiên.

Ứng dụng phải sử dụng token trong thời hạn và làm mới khi cần. Không được ghi chúng vào log hoặc xem chúng là dữ liệu công khai chỉ vì có thời hạn ngắn.

### 5.2. Hai lớp quyết định quyền của role

Để một role có thể được sử dụng an toàn, phải trả lời **hai câu hỏi độc lập**:

1. **Ai được phép assume role?** Trust policy (chính sách tin cậy) quy định các principal được tin cậy và phương thức giả định vai trò tương ứng. Với một số kiểu principal, bên gọi cũng cần quyền thực hiện hành động assume role.
2. **Role được thực hiện những hành động nào sau khi assume?** Permission policy (chính sách quyền) gắn vào role quy định Action, Resource, Effect và các điều kiện áp dụng.

Cần cả **điều kiện được nhận vai trò** lẫn **quyền của vai trò**. Một trust policy cho phép một principal assume role không có nghĩa role được truy cập tất cả dịch vụ; ngược lại, permission policy rộng không giúp một principal bất kỳ tự nhận được role.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng Spring Boot trên ECS
    participant Runtime as Cơ chế danh tính ECS
    participant STS as Cơ chế cấp credentials tạm thời
    participant OSS as Alibaba Cloud OSS
    App->>Runtime: Yêu cầu danh tính workload
    Runtime->>STS: Áp dụng role đã liên kết
    STS-->>Runtime: Credentials có thời hạn
    Runtime-->>App: Credentials / cơ chế refresh
    App->>OSS: GetObject với credentials tạm thời
    OSS->>OSS: Đánh giá quyền có hiệu lực
    OSS-->>App: Object hoặc lỗi AccessDenied
~~~

*Sơ đồ mang tính khái niệm. API lấy credential cụ thể, cách làm mới token và đường đi nội bộ phụ thuộc SDK/runtime và cấu hình dịch vụ.*

### 5.3. Các kiểu sử dụng RAM role

**Role cho dịch vụ Alibaba Cloud.** Ví dụ ECS instance được gắn role phù hợp để ứng dụng trên instance gọi OSS, giảm nhu cầu lưu AccessKey dài hạn trên máy. Chỉ gắn role có quyền tối thiểu cho đúng workload.

**Role cho người dùng hoặc ứng dụng được ủy quyền.** Một RAM user hoặc principal được hỗ trợ có thể được phép assume role nhằm thực hiện tác vụ trong phạm vi đã định.

**Role truy cập liên tài khoản.** Doanh nghiệp có thể thiết lập role ở tài khoản tài nguyên và tin cậy chủ thể thuộc tài khoản khác, qua một cấu hình trust và permission thích hợp. Cần phân biệt tài khoản giữ role và tài khoản nơi người dùng/chương trình ban đầu xác thực.

**Role qua liên kết danh tính.** Một số mô hình federation có thể dùng IdP, SAML hoặc OIDC để cho phép phiên truy cập nhận role, tùy cơ chế và sản phẩm tích hợp. Không nên giả định mọi loại token hoặc mọi provider đều được chấp nhận mà không cấu hình trust.

**Service-linked role.** Một số sản phẩm tạo hoặc yêu cầu role liên kết dịch vụ để thực hiện tác vụ thay mặt tài khoản. Loại role này có quy tắc quản trị riêng; không nên sửa hoặc xóa tùy tiện khi dịch vụ đang sử dụng.

### 5.4. Lợi ích và giới hạn của credential tạm thời

Credential tạm thời giúp giảm thời gian hữu dụng khi thông tin bị lộ, hỗ trợ cô lập quyền theo workload và thuận tiện thu hồi bằng thay đổi trust/quyền hoặc cơ chế quản lý phiên được hỗ trợ. Tuy nhiên, role không tự động bảo vệ ứng dụng nếu:

- Role cho phép truy cập toàn bộ OSS hoặc quản lý tất cả ECS.
- Ứng dụng làm lộ credentials trong log hoặc endpoint debug.
- Nhiều ứng dụng trên cùng máy cùng dùng một danh tính quá rộng.
- Quyền assume role cho phép một principal ít tin cậy chuyển sang role đặc quyền cao.
- Không giám sát những API nhạy cảm được thực hiện bởi phiên role.

Hãy xem **role là ranh giới phân quyền cần kiểm soát**, không phải cách biến một ứng dụng thành an toàn chỉ bằng việc gắn role.

## 6. Policy gắn với user, group và role

### 6.1. Thành phần chính của một policy

RAM sử dụng chính sách dạng JSON để mô tả quyền, với các trường thường gặp:

| Trường | Vai trò | Ví dụ |
| --- | --- | --- |
| Version | Phiên bản cú pháp policy | "1" |
| Statement | Một hoặc nhiều phát biểu phân quyền | Danh sách đối tượng JSON |
| Effect | Cho phép hoặc từ chối | "Allow", "Deny" |
| Action | Hành động API được áp dụng | "oss:GetObject" |
| Resource | Phạm vi tài nguyên | ARN của bucket/object |
| Condition | Điều kiện bổ sung, khi được dịch vụ hỗ trợ | Ràng buộc theo ngữ cảnh thích hợp |

**System policy** do Alibaba Cloud cung cấp sẵn để quản trị thuận tiện trong các tình huống phổ biến. **Custom policy** do tổ chức định nghĩa để giới hạn đúng hành động và tài nguyên cần thiết. Các policy hệ thống rộng như quyền quản trị chỉ nên cấp cho danh tính thực sự cần, với kiểm soát và rà soát tương ứng.

### 6.2. Ví dụ permission policy: chỉ đọc một nhánh object trong OSS

Giả sử ứng dụng chỉ cần tải tài liệu từ nhánh **lessons/** của một bucket OSS riêng tư có tên minh họa **edu-materials-private**. Một custom policy cho phép thao tác đọc object được biểu diễn như sau:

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
        "acs:oss:*:*:edu-materials-private/lessons/*"
      ]
    }
  ]
}
~~~

Ý nghĩa:

- **Action** chỉ chứa thao tác đọc nội dung object; không tự cấp quyền ghi, xóa object hay quản trị bucket.
- **Resource** giới hạn đường dẫn object bên trong một bucket; ký tự đại diện và định dạng ARN cần kiểm tra theo tài liệu dịch vụ khi áp dụng.
- Policy này có thể gắn vào RAM role phục vụ ứng dụng. Nếu chỉ gắn quyền này, một API khác như liệt kê tất cả bucket có thể vẫn bị từ chối.
- Muốn ứng dụng liệt kê object hoặc truy cập thêm metadata, cần xác định **hành động API cụ thể** và phạm vi quyền phù hợp, không tự động thêm quyền rộng.
- Bucket policy, chính sách tài nguyên và cấu hình bảo mật khác có thể tiếp tục ảnh hưởng đến kết quả. Ví dụ chỉ minh họa quyền IAM, không thay thế thiết kế quyền OSS hoàn chỉnh.

**Cảnh báo vận hành:** tên bucket và ARN trên là dữ liệu ví dụ. Khi triển khai thực tế, tạo policy dựa trên đúng account, bucket, đối tượng và thao tác mà ứng dụng sử dụng, sau đó kiểm thử một request được phép và một request phải bị từ chối.

### 6.3. Ví dụ trust policy: chỉ dịch vụ ECS được assume role

Để role dùng cho ECS, tài liệu trust policy có thể có cấu trúc minh họa:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": [
          "ecs.aliyuncs.com"
        ]
      },
      "Action": [
        "sts:AssumeRole"
      ]
    }
  ]
}
~~~

Đây là **policy tin cậy**, nhằm xác định chủ thể dịch vụ được phép sử dụng role. Nó **không** trực tiếp cấp quyền đọc OSS. Quyền đọc OSS phải nằm trong permission policy gắn vào role. Để ECS thực sự dùng được role, quản trị viên còn cần **liên kết role với instance** theo cơ chế hỗ trợ và kiểm tra luồng credentials của ứng dụng.

Ví dụ trust policy là mẫu khái niệm cho loại role dịch vụ ECS; chính sách chính xác có thể khác theo loại principal, sản phẩm và cách triển khai.

### 6.4. Cách tư duy khi đánh giá quyền

Giả sử RAM user Mai thuộc group Developers:

- Group Developers được cấp **Allow** xem một số tài nguyên phát triển.
- User Mai có policy **Deny** thao tác xóa một tập tài nguyên.
- Một request xóa trùng phạm vi Deny phải bị từ chối, kể cả khi có policy Allow phù hợp ở nơi khác.
- Nếu không có Allow hợp lệ cho một thao tác và tài nguyên, yêu cầu bị từ chối theo nguyên tắc mặc định.

Với RAM role, trước khi xét quyền thao tác tài nguyên, phải xét thêm **khả năng assume role**. Sau khi assume, quyền có hiệu lực của phiên role chịu sự chi phối của các policy, giới hạn phiên và ràng buộc liên quan. Các tình huống phức tạp có thể còn liên quan đến chính sách ở cấp tổ chức hoặc chính sách của dịch vụ đích; cần đọc kết quả thực tế và log khi gỡ lỗi.

## 7. Chọn RAM user, RAM group hay RAM role theo tình huống

| Tình huống | Lựa chọn trọng tâm | Giải thích |
| --- | --- | --- |
| Kỹ sư cần truy cập console với danh tính riêng | RAM user hoặc federation/SSO phù hợp | Cần biết người nào thực hiện thao tác; cấp quyền qua group hoặc role theo mô hình |
| Nhiều kỹ sư có cùng quyền xem log dev | RAM group | Một policy áp cho nhiều RAM user, dễ thêm/bớt thành viên |
| API Spring Boot trên ECS cần tải file từ OSS | RAM role liên kết ECS | Ứng dụng dùng credentials tạm thời, tránh ghi AccessKey cố định trong mã |
| Job tự động quản trị một nhóm tài nguyên giới hạn | RAM role cho workload được hỗ trợ | Tách quyền tác vụ và giới hạn session/thao tác |
| Đội kiểm toán cần xem cấu hình nhưng không sửa | RAM group hoặc role theo cơ chế truy cập | Tách quyền xem với quyền thay đổi |
| Nhà cung cấp đối tác cần truy cập tài nguyên tài khoản khác trong thời hạn hạn chế | Cross-account role với trust và permission tối thiểu | Giới hạn người được nhận vai trò, hành động, tài nguyên và thời gian |
| Ứng dụng chạy trong Kubernetes | Cơ chế danh tính workload/role thích hợp của môi trường | Không phát RAM user AccessKey cho từng pod nếu có phương án token tạm thời |
| Thành viên nghỉ việc | Vô hiệu hóa danh tính và thu hồi quyền/phiên theo quy trình | Group chỉ là một phần; phải xử lý tài khoản, credential và đường truy cập còn lại |

### 7.1. Ba nguyên tắc thực tế

**Quyền đi theo công việc.** Người cần xem log chỉ được xem đúng loại log và môi trường. Workload cần tải tài liệu chỉ được đọc nhánh object liên quan.

**Danh tính đi theo chủ thể.** Mỗi cá nhân, workload và tích hợp có phạm vi trách nhiệm riêng. Không dùng chung user hay role mạnh cho tất cả dịch vụ.

**Thông tin xác thực càng ít tồn tại lâu càng tốt.** Ưu tiên cơ chế danh tính liên kết và role với token tạm thời khi có hỗ trợ; quản lý và luân chuyển khóa dài hạn khi bắt buộc sử dụng.

## 8. Thực hành: phân quyền ứng dụng học tập Spring Boot

### 8.1. Yêu cầu và thiết kế

Một nhóm xây dựng nền tảng học trực tuyến trên Alibaba Cloud:

- **An** và **Bình** là lập trình viên, cần xem môi trường phát triển.
- **Chi** vận hành production, cần quyền trên tài nguyên sản xuất đã được ủy quyền.
- Một dịch vụ **Spring Boot** chạy trên ECS cần tải bài giảng từ OSS, không được xóa tài liệu.
- Tài khoản chính chỉ dùng cho các hoạt động quản trị cấp cao được kiểm soát.

Mô hình đề xuất:

~~~mermaid
flowchart TB
    ACCT[Alibaba Cloud account]
    ACCT --> USERS[RAM users: An, Bình, Chi]
    USERS --> DEV[Group: DevReaders]
    USERS --> OPS[Group: ProdOperators]
    DEV --> DP[Policy chỉ đọc tài nguyên dev]
    OPS --> OP[Policy vận hành có giới hạn]
    ACCT --> ROLE[Role: LessonReaderEcsRole]
    ECS[ECS chạy Spring Boot] -->|"Gắn instance role"| ROLE
    ROLE --> RP[Policy: oss:GetObject trên lessons/*]
    RP --> OSS[(OSS bucket: edu-materials-private)]
~~~

*Sơ đồ lược giản quan hệ; membership của từng user phải được khai báo cụ thể. Không cấp đồng thời quyền production và development cho tất cả user nếu công việc không đòi hỏi.*

### 8.2. Các bước triển khai qua RAM console

Tên menu và màn hình console có thể thay đổi theo giao diện; hãy tìm các khu vực quản trị RAM tương ứng với **Users, Groups, Roles và Policies**.

**Bước 1 — Tạo danh tính con người.** Tạo RAM user riêng cho An, Bình và Chi nếu tổ chức sử dụng mô hình user. Cấu hình đăng nhập và MFA theo chính sách tổ chức; tránh tạo AccessKey API cho người chỉ cần console.

**Bước 2 — Tạo group.** Tạo DevReaders và ProdOperators. Gán user theo nhiệm vụ và xác nhận một người không vô tình nằm trong nhóm đặc quyền không cần thiết.

**Bước 3 — Tạo policy cho group.** Dùng custom policy giới hạn môi trường, thao tác và tài nguyên, chẳng hạn quyền quan sát tài nguyên dev; không sử dụng quyền quản trị toàn tài khoản làm phương án mặc định.

**Bước 4 — Tạo role cho ứng dụng.** Tạo role có trust policy phù hợp với ECS, gắn custom permission policy chỉ cho phép đọc object trong nhánh lessons/ của bucket OSS mục tiêu.

**Bước 5 — Liên kết role với ECS.** Gán instance RAM role vào đúng ECS và kiểm tra ứng dụng có khả năng lấy credentials tạm thời bằng cơ chế được SDK hỗ trợ. Không nhúng AccessKey vào cấu hình ứng dụng.

**Bước 6 — Kiểm thử và quan sát.** Gọi API đọc object hợp lệ; thử đọc ngoài prefix và xóa object để xác minh các thao tác không được phép bị từ chối; kiểm tra audit/log phù hợp mà không ghi credentials.

### 8.3. Ứng dụng Java nhận credentials thế nào?

Với mã Java/Spring Boot, mục tiêu là để SDK Alibaba Cloud dùng **credential provider** được hỗ trợ trong môi trường chạy. Provider có thể lấy credentials tạm thời từ role đã gắn cho ECS hoặc cơ chế danh tính workload tương ứng. Khi hết hạn, provider cần hỗ trợ làm mới token theo cấu hình thực tế.

~~~text
Spring Boot service
  -> Alibaba Cloud credential provider phù hợp
  -> Danh tính workload / role đã gắn với ECS
  -> STS credentials tạm thời
  -> OSS SDK: GetObject(bucket, key)
  -> RAM permission policy + kiểm soát tài nguyên
  -> Nội dung object hoặc AccessDenied
~~~

Đây là **luồng khái niệm**, không phải đoạn Java có thể biên dịch. Tên class và cách cấu hình provider khác nhau theo thế hệ SDK OSS/Credentials đang sử dụng. Khi triển khai, chọn SDK và provider được nhà cung cấp hỗ trợ, bật TLS, dùng endpoint phù hợp, xử lý token hết hạn và không in toàn bộ đối tượng credentials ra log.

### 8.4. Ma trận kiểm thử quyền

| Chủ thể / phiên | Thao tác | Kết quả mong đợi | Vì sao |
| --- | --- | --- | --- |
| An qua group DevReaders | Xem tài nguyên dev được chỉ định | Allow | Có policy Allow đúng phạm vi |
| An qua group DevReaders | Xóa tài nguyên production | Deny | Không được cấp quyền phù hợp |
| Chi qua group ProdOperators | Thực hiện thao tác vận hành trong phạm vi ủy quyền | Allow | Có policy phù hợp với hành động/tài nguyên |
| ECS qua LessonReaderEcsRole | Đọc lessons/chapter-01.pdf | Allow | Phù hợp action và prefix policy ví dụ |
| ECS qua LessonReaderEcsRole | Đọc private/admin.csv ngoài prefix | Deny | Resource không nằm trong phạm vi cấp quyền |
| ECS qua LessonReaderEcsRole | Xóa lessons/chapter-01.pdf | Deny | Không có quyền DeleteObject |
| Chủ thể không được tin cậy | Assume LessonReaderEcsRole | Deny | Không đáp ứng trust policy và các điều kiện liên quan |

**Điều kiện của bảng:** Các kết quả được suy ra trong mô hình phân quyền minh họa, giả định không có policy khác cấp hoặc chặn quyền, đồng thời các điều kiện liên quan đều thỏa mãn. Kiểm thử triển khai thật phải xác nhận cả quyền của RAM và các chính sách dịch vụ đích.

### 8.5. Xử lý lỗi AccessDenied theo thứ tự

Khi ứng dụng Spring Boot gọi OSS bị lỗi truy cập:

1. **Xác định chủ thể thực tế.** Ứng dụng đang dùng credential provider nào? Nó nhận role đúng dự kiến hay vô tình dùng AccessKey cũ từ biến môi trường?
2. **Kiểm tra trust và cơ chế assume role.** Role có được gắn cho instance? Principal có được phép assume role? Token có còn hiệu lực?
3. **Kiểm tra action.** API thật yêu cầu GetObject, ListObjects hay một hành động khác?
4. **Kiểm tra resource.** Bucket, prefix, object key và ARN có đúng phạm vi được cấp quyền?
5. **Kiểm tra quyền khác.** Có Deny tường minh, giới hạn liên quan hoặc bucket policy ngăn truy cập không?
6. **Kiểm tra vùng, endpoint và dữ liệu.** Lỗi kết nối, tên bucket, region hoặc TLS có thể gây triệu chứng khác AccessDenied; phân biệt chính xác mã lỗi trước khi sửa.
7. **Kiểm tra audit.** Đọc bản ghi cần thiết theo chính sách bảo mật để khẳng định principal, action và thời điểm; tránh in secret hoặc token.

Không giải quyết lỗi bằng cách lập tức gán policy toàn quyền. Hành động đó có thể che nguyên nhân thật và tạo đường leo thang đặc quyền.

## 9. Bảo mật nâng cao và quản trị vòng đời

### 9.1. Phân quyền tối thiểu và tách nhiệm vụ

Một mô hình tốt nên tách các nhiệm vụ có rủi ro xung đột:

| Vai trò công việc | Quyền nên có | Quyền cần tránh khi không có yêu cầu |
| --- | --- | --- |
| Lập trình viên | Xem log, triển khai vào dev hoặc staging theo quy trình | Quản lý toàn bộ production và RAM |
| Vận hành | Sửa tài nguyên production được chỉ định, đọc cảnh báo | Tùy ý thay đổi chính sách RAM toàn tài khoản |
| Kiểm toán | Đọc cấu hình và bản ghi audit theo phân loại | Xóa log hoặc sửa cấu hình bảo mật |
| Dịch vụ đọc bài giảng | Đọc object OSS đúng prefix | Xóa bucket, cập nhật RAM, tạo AccessKey |

Nếu một người buộc phải làm nhiệm vụ đặc quyền, nên sử dụng cơ chế nhận quyền riêng có thời hạn hoặc quy trình kiểm soát tương ứng; không giữ quyền cao thường trực vô thời hạn chỉ để thuận tiện.

### 9.2. Phòng tránh leo thang quyền

Quyền quản lý RAM, thay đổi trust policy, gán role đặc quyền hoặc tạo credentials có thể gián tiếp làm tăng phạm vi truy cập. Vì vậy:

- Giới hạn ai có thể tạo/sửa RAM user, group, role, policy và thông tin xác thực.
- Kiểm tra thay đổi policy, trust principal và quyền assume role như các thay đổi bảo mật nhạy cảm.
- Không gắn policy quản trị rộng cho role được workload tự động assume.
- Với ứng dụng đa thành phần, cân nhắc role riêng theo chức năng thay vì một role dùng chung cho mọi instance.
- Khi dùng CI/CD hoặc hạ tầng dưới dạng mã (IaC), lưu cấu hình role/policy trong quy trình review, kiểm soát môi trường áp dụng và không commit secret.

### 9.3. Thu hồi và giám sát

Thu hồi quyền có thể gồm: tháo policy, đưa user ra khỏi group, vô hiệu hóa tài khoản, thu hồi AccessKey, thay đổi trust policy, gỡ role khỏi tài nguyên và áp dụng các cơ chế vô hiệu hóa phiên theo khả năng của dịch vụ. **Credentials tạm thời đã cấp có thể vẫn tồn tại đến khi hết hạn hoặc bị chặn bởi các cơ chế có hiệu lực**, vì vậy cần thiết kế thời lượng phiên và quy trình ứng cứu phù hợp.

Về giám sát, nên theo dõi các sự kiện tạo/sửa policy, role trust, AccessKey, đăng nhập bất thường và thay đổi quyền quan trọng bằng dịch vụ audit và cảnh báo được tổ chức lựa chọn. Dịch vụ như **ActionTrail** có thể hỗ trợ ghi nhận các sự kiện API liên quan; phạm vi log, thời gian lưu và chi phí phải được cấu hình theo yêu cầu.

### 9.4. Phân quyền cloud và phân quyền ứng dụng không thay thế nhau

RAM kiểm soát truy cập tài nguyên/dịch vụ Alibaba Cloud. Nếu API Spring Boot có chức năng cho học viên xem điểm, xem tài liệu, hoặc cho giáo viên sửa khóa học, ứng dụng **vẫn phải tự thực hiện xác thực và phân quyền nghiệp vụ** ở tầng API, service và dữ liệu.

Ví dụ, ECS role có quyền tải object OSS để backend phục vụ tài liệu. Điều đó **không có nghĩa mọi học viên được phép tải mọi tài liệu**. Backend cần kiểm tra người dùng thuộc khóa học nào trước khi trả nội dung hoặc cấp một URL truy cập có thời hạn theo chính sách.

## 10. Những nhầm lẫn phổ biến

**“Group là một loại user có nhiều người đăng nhập.”** Sai. Group gom RAM user và policy, không đại diện cho thông tin đăng nhập.

**“Role giống user nhưng đổi tên.”** Sai. RAM role được nhận qua trust/assume role; RAM user có danh tính lâu dài và có thể được cấp phương thức xác thực trực tiếp.

**“Trust policy cho ECS đã cấp luôn quyền OSS.”** Sai. Trust policy xác định ECS được assume role; permission policy riêng xác định quyền thao tác OSS.

**“Role tạm thời không cần giới hạn quyền.”** Sai. Một phiên tạm thời vẫn có thể gây thiệt hại lớn nếu role có quyền quản trị rộng.

**“Chỉ cần một policy Allow, request chắc chắn thành công.”** Sai. Có thể còn điều kiện policy, Deny, cấu hình bucket hoặc kiểm soát dịch vụ khác.

**“Mọi RAM user phải có AccessKey.”** Sai. Với người chỉ cần console hoặc có federation, tạo khóa API khi không cần sẽ làm tăng rủi ro.

**“Ứng dụng ở cùng VPC thì mặc nhiên đọc được OSS hoặc RDS.”** Sai. Mạng kết nối và IAM/authorization giải quyết các điều kiện khác nhau; cần đồng thời đáp ứng bảo mật mạng và quyền tài nguyên.

## 11. Checklist triển khai và câu hỏi ôn tập

Trước khi đưa cấu hình RAM vào môi trường thật:

- [ ] Đã nhận diện đầy đủ người dùng, ứng dụng, dịch vụ và tài khoản cần truy cập.
- [ ] Không dùng tài khoản Alibaba Cloud chính cho hoạt động thường ngày.
- [ ] RAM user có xác thực thích hợp, MFA khi áp dụng và không có AccessKey dư thừa.
- [ ] RAM group phản ánh chức năng công việc, được rà soát thành viên định kỳ.
- [ ] RAM role có trust principal rõ ràng, chỉ các workload/chủ thể cần thiết được assume.
- [ ] Permission policy giới hạn Action, Resource, Condition theo nhu cầu thực tế.
- [ ] Không còn quyền wildcard hoặc policy quản trị rộng thiếu lý do.
- [ ] Ứng dụng sử dụng credentials tạm thời khi có khả năng hỗ trợ, đồng thời xử lý refresh an toàn.
- [ ] Đã thử ít nhất một hành động phải được phép và một hành động phải bị từ chối.
- [ ] Có quy trình cấp mới, thay đổi, thu hồi, audit và ứng cứu lộ credentials.
- [ ] Quyền truy cập OSS/RDS và phân quyền nghiệp vụ Spring Boot được kiểm tra riêng.

**Câu hỏi tự đánh giá**

1. RAM user, RAM group và RAM role khác nhau ở cách xác thực và nhận quyền ra sao?
2. Nếu có 20 lập trình viên cùng cần đọc log dev, group giúp giảm công việc quản trị như thế nào?
3. Vì sao ứng dụng Spring Boot chạy trên ECS nên cân nhắc instance RAM role thay cho một AccessKey cố định?
4. Trust policy và permission policy trả lời hai câu hỏi nào khác nhau? Tại sao cần cả hai?
5. Nếu role chỉ có quyền **oss:GetObject** cho đường dẫn **lessons/**, ứng dụng có xóa object trong đường dẫn đó được không? Vì sao?
6. Một principal có đủ quyền assume role nhưng role không có quyền OSS mong muốn. Hành vi nào nên xảy ra khi gọi OSS?
7. Tại sao việc cấp RAM role đọc tài liệu cho backend không đủ để phân quyền học viên ở tầng Spring Boot?
8. Khi gặp lỗi AccessDenied, tại sao gán toàn quyền không phải bước xử lý đầu tiên?

**Gợi ý trả lời**

1. User là danh tính lâu dài; group gom user và policy; role được sử dụng sau khi assume qua cơ chế được tin cậy với phiên thích hợp.
2. Gán policy một lần vào group và quản lý membership; giảm các policy gán riêng không nhất quán.
3. Hạn chế lưu khóa dài hạn, tách quyền theo workload và dùng credentials có thời hạn.
4. Trust xác định ai được nhận role; permission xác định role có thể làm gì.
5. Không. GetObject chỉ cho đọc object trong phạm vi đó; DeleteObject là quyền khác.
6. STS có thể cấp phiên role phù hợp nhưng API OSS sẽ từ chối hành động chưa được cho phép.
7. RAM phân quyền tài nguyên cloud, còn nghiệp vụ phải xác định học viên nào được phép lấy tài liệu nào.
8. Cần xác định đúng principal, action, resource, trust, các policy và lỗi thực tế để giữ nguyên tắc quyền tối thiểu.

Khi đã phân biệt đúng **RAM user, RAM group và RAM role**, người học có nền tảng để bảo vệ tài nguyên Alibaba Cloud, tổ chức nhân sự vận hành, cấp danh tính cho ứng dụng, quản lý quyền trên VPC/ECS/OSS và mở rộng sang bảo mật container, serverless, giám sát cũng như kiểm soát chi phí.
