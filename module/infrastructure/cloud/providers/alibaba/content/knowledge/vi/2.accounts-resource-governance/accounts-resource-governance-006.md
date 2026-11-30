# CloudSSO và quản lý truy cập tập trung trên Alibaba Cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và tích hợp sự kiện; đồng thời cần bảo đảm an toàn, khả năng mở rộng, giám sát và kiểm soát chi phí. Khi một tổ chức có nhiều tài khoản Alibaba Cloud cho các nhóm dự án và môi trường `dev`, `staging`, `production`, việc tạo riêng danh tính và gán quyền trong từng tài khoản sẽ trở nên khó quản lý. **CloudSSO** giải quyết bài toán quản lý danh tính người dùng và cấp quyền **tập trung trên nhiều tài khoản** thuộc **Resource Directory**.

Bài này tập trung vào **quyền truy cập của con người vào tài khoản và tài nguyên cloud**: ai được đăng nhập, vào tài khoản nào, với quyền gì, trong bao lâu và làm sao thu hồi quyền khi nhân sự thay đổi. Đối với quyền của workload như ECS, container hoặc function khi gọi API, cần tiếp tục dùng cơ chế định danh máy và RAM role phù hợp với từng dịch vụ.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

- Giải thích vai trò của **Resource Directory (RD)**, **CloudSSO** và **Resource Access Management (RAM)** trong môi trường nhiều tài khoản.
- Phân biệt **xác thực** (authentication), **cấp quyền** (authorization), **SSO bằng SAML 2.0** và **đồng bộ danh tính bằng SCIM 2.0**.
- Mô hình hóa một quyền truy cập bằng bộ ba **người dùng/nhóm – tài khoản RD – access configuration**.
- Thiết kế các nhóm và access configuration theo môi trường, vai trò công việc và nguyên tắc **đặc quyền tối thiểu** (least privilege).
- Thực hiện quy trình thiết lập, kiểm tra, thay đổi và thu hồi quyền; hiểu khi nào phải **re-provision** access configuration.
- Phân biệt quyền trong CloudSSO/RAM với các kiểm soát bổ sung như chính sách tài nguyên, VPC, security group, giám sát và nhật ký hoạt động.

## 2. Vì sao cần quản lý truy cập tập trung?

Hãy xem một doanh nghiệp có ba tài khoản RD:

| Tài khoản ví dụ | Mục đích | Người cần truy cập |
| --- | --- | --- |
| `dev-account` | Phát triển ECS, OSS và thử nghiệm tích hợp | Lập trình viên, vận hành |
| `prod-account` | Chạy API, dữ liệu khách hàng, hạ tầng production | Vận hành được ủy quyền; lập trình viên chủ yếu xem |
| `audit-account` | Tập trung việc kiểm tra và giám sát theo chính sách của tổ chức | Nhóm bảo mật, kiểm toán |

Nếu mỗi tài khoản tự có người dùng RAM riêng, một nhân viên chuyển bộ phận hoặc nghỉ việc có thể phải bị thu hồi quyền ở nhiều nơi. Quyền quá rộng tại một tài khoản dễ tồn tại mà không được phát hiện. Người dùng cũng khó biết mình được vào những tài khoản nào.

CloudSSO cung cấp một **thư mục danh tính** và một nơi quản lý việc cấp quyền lên các tài khoản trong Resource Directory. Người dùng vào **user portal**, xem danh sách các tài khoản và vai trò được phép dùng rồi truy cập tài nguyên theo quyền đã được cấp.

**Phân biệt trách nhiệm:**

- **Resource Directory** tổ chức các tài khoản thành cấu trúc quản trị, gồm **management account** và các **member account**.
- **CloudSSO** quản lý người dùng/nhóm và việc gán quyền truy cập đến nhiều tài khoản RD.
- **RAM** định nghĩa và thực thi các quyền thao tác với dịch vụ/tài nguyên trong tài khoản; CloudSSO tái sử dụng các chính sách RAM và có thể tạo RAM role phục vụ SSO.
- **Security group, network ACL, chính sách bucket OSS và cấu hình mạng** tiếp tục kiểm soát đường truyền hoặc truy cập tài nguyên theo chức năng của chúng. Được phép đăng nhập console không đồng nghĩa mọi kết nối mạng sẽ thành công.

## 3. Các thành phần và luồng hoạt động của CloudSSO

### 3.1. Những khái niệm cần nắm

| Khái niệm | Ý nghĩa | Điểm cần nhớ |
| --- | --- | --- |
| **CloudSSO directory** | Nơi chứa cấu hình và đối tượng CloudSSO như users, groups, access configurations | Cần tạo thư mục trước khi sử dụng; lúc tạo phải chọn Region lưu dữ liệu thư mục. Region này không quy định Region của mọi ECS/OSS mà người dùng được cấp quyền. |
| **CloudSSO user** | Danh tính cá nhân truy cập Alibaba Cloud qua CloudSSO | Có thể được quản lý thủ công hoặc đồng bộ từ hệ thống danh tính doanh nghiệp. |
| **CloudSSO group** | Tập hợp người dùng theo vai trò hoặc trách nhiệm | Nên ưu tiên gán quyền cho group để dễ tiếp nhận, chuyển nhóm và thu hồi. |
| **Identity provider (IdP)** | Hệ thống xác thực của doanh nghiệp, chẳng hạn Microsoft Entra ID hoặc Okta | Có thể liên kết với CloudSSO bằng SAML 2.0 để nhân viên dùng thông tin đăng nhập công ty. |
| **SAML 2.0 SSO** | Giao thức liên kết đăng nhập giữa IdP và CloudSSO | Xác thực người dùng; tự nó không cấp quyền vào từng tài khoản RD. |
| **SCIM 2.0** | Chuẩn đồng bộ vòng đời người dùng/nhóm từ IdP vào CloudSSO | Đồng bộ danh tính; không thay thế SAML SSO và không tự tạo mọi access assignment cần thiết. |
| **Access configuration** | Mẫu quyền truy cập và cấu hình phiên (session) | Gồm policy hệ thống, inline policy tùy chọn, thời lượng session và relay state. |
| **Access assignment** | Liên kết CloudSSO user/group với tài khoản RD và access configuration | Chính liên kết này xác định danh tính được dùng bộ quyền nào trong tài khoản nào. |
| **Provisioning** | Triển khai access configuration vào tài khoản đích | CloudSSO tạo/cấu hình các thành phần RAM cần thiết; quá trình có tác vụ bất đồng bộ. |
| **User portal** | Cổng để CloudSSO user đăng nhập và chọn tài khoản/quyền | Danh sách hiện ra dựa trên các assignment đã được cấp. |

### 3.2. Luồng đăng nhập và cấp quyền

~~~mermaid
flowchart LR
    I["IdP doanh nghiệp"] -->|"SAML 2.0: xác thực"| D["CloudSSO directory"]
    I -.->|"SCIM 2.0: đồng bộ user/group (tùy chọn)"| D
    A["Quản trị viên CloudSSO"] -->|"Tạo access configuration và assignment"| D
    D --> P["CloudSSO user portal"]
    P -->|"Chọn tài khoản và cấu hình quyền"| R["RAM role được CloudSSO provision trong tài khoản RD"]
    R --> X["API và tài nguyên ECS / OSS / RDS / ..."]
    RD["Resource Directory"] -.->|"Danh sách management/member accounts"| D
~~~

Diễn giải theo trình tự:

1. Quản trị viên chuẩn bị Resource Directory, CloudSSO directory, nhóm và mẫu quyền.
2. Nhân viên xác thực tại IdP (nếu dùng SSO SAML) hoặc qua phương thức đăng nhập CloudSSO được cấu hình.
3. CloudSSO đối chiếu các **access assignment** của user hoặc nhóm mà user tham gia.
4. Tại user portal, nhân viên chọn tài khoản RD và access configuration được phép sử dụng.
5. Trong luồng truy cập bằng **RAM role**, CloudSSO cho phép người dùng nhận phiên truy cập theo role mà CloudSSO đã provision vào tài khoản đích.
6. RAM policy và các điều kiện kiểm soát truy cập liên quan xác định hành động nào được phép trên dịch vụ/tài nguyên của tài khoản đó.

Một luồng khác là **RAM user provisioning**: CloudSSO có thể đồng bộ người dùng sang tài khoản RD thành RAM user, hữu ích với sản phẩm chưa hỗ trợ cách truy cập bằng RAM role. Cách này có đặc điểm vận hành và phạm vi sử dụng riêng; nên ưu tiên mô hình role-based SSO khi dịch vụ hỗ trợ.

### 3.3. SAML và SCIM làm hai việc khác nhau

| Tình huống | SAML SSO | SCIM synchronization |
| --- | --- | --- |
| Nhân viên đăng nhập bằng danh tính công ty | Có | Không |
| Nhập và đồng bộ user/group từ IdP sang CloudSSO | Không | Có |
| Nhân viên bị xóa khỏi group công ty và CloudSSO cần cập nhật group | Không trực tiếp | Có, nếu đồng bộ đúng và thành công |
| Cấp nhóm quyền `OpsReadOnly` lên `prod-account` | Không | Không; cần **access assignment** trong CloudSSO |
| Xác thực đa yếu tố | Do phương án đăng nhập/IdP quyết định | Không phải cơ chế xác thực |

**Ví dụ:** SCIM tạo user `minh.nguyen` và nhóm `PlatformOps` trong CloudSSO. SAML cho phép Minh đăng nhập qua IdP doanh nghiệp. Nhưng Minh chỉ thấy `prod-account` khi nhóm `PlatformOps` (hoặc bản thân Minh) đã được gán access configuration vào tài khoản đó. Có user và đăng nhập thành công **không tự động sinh quyền sử dụng ECS hay OSS**.

## 4. Mô hình cấp quyền: identity × account × access configuration

Một phép gán quyền gồm ba thành tố:

~~~text
CloudSSO user hoặc group
          +
Tài khoản trong Resource Directory
          +
Access configuration (permission set)
          =
Một access assignment cụ thể
~~~

Ví dụ quy hoạch cho nền tảng học tập trên Alibaba Cloud:

| CloudSSO group | RD account | Access configuration | Mục đích |
| --- | --- | --- | --- |
| `Developers` | `dev-account` | `DevOperator` | Phát triển và vận hành tài nguyên thử nghiệm có giới hạn |
| `Developers` | `prod-account` | `ProdReadOnly` | Xem tình trạng dịch vụ khi điều tra lỗi, không thay đổi cấu hình |
| `PlatformOps` | `prod-account` | `ProdOperator` | Thực hiện tác vụ vận hành đã được phê duyệt |
| `SecurityAudit` | `dev-account` và `prod-account` | `SecurityReadOnly` | Đọc cấu hình và dấu vết hoạt động phục vụ kiểm toán |
| `FinanceViewers` | Tài khoản/bộ phận có báo cáo phí phù hợp | `BillingViewer` | Xem dữ liệu chi phí trong phạm vi được ủy quyền |

Các tên trên chỉ là **ví dụ đặt tên**, không phải built-in roles hoặc chính sách mặc định được Alibaba Cloud bảo đảm tồn tại.

Một access configuration có thể được dùng ở nhiều tài khoản, nhưng **phải được gán và provision vào từng tài khoản mục tiêu**. Trong thực tế, cùng mẫu `ProdReadOnly` có thể tạo ra RAM role tương ứng tại nhiều member account. Điều này không có nghĩa quyền trên tài khoản A cho phép trực tiếp đọc tài nguyên tài khoản B.

### 4.1. Access configuration gồm những gì?

- **System policy**: policy có sẵn của RAM, ví dụ chính sách chỉ đọc thích hợp với mục đích.
- **Inline policy**: JSON theo ngữ pháp RAM để mô tả chính xác hành động, ARN tài nguyên và điều kiện; phù hợp với quyền chi tiết.
- **Session duration**: thời lượng phiên người dùng được phép truy cập tài khoản sau khi đăng nhập theo access configuration.
- **Relay state**: trang console đích sau khi vào tài khoản, giúp truy cập đúng khu vực làm việc.

Khi access configuration được provision lần đầu vào một tài khoản, CloudSSO tạo các thành phần RAM dành riêng cho CloudSSO, gồm một RAM role có dạng `AliyunReservedSSO-<AccessConfigurationName>` và policy/IdP cần thiết theo cấu hình. Các đối tượng **reserved** này do CloudSSO quản lý; không sửa hoặc xóa thủ công từ RAM console.

**Cảnh báo vận hành quan trọng:** Nếu thay đổi **system policy hoặc inline policy** của một access configuration **đã được provision**, phải **re-provision** access configuration đó trên các tài khoản liên quan để áp dụng quyền mới. Chỉ sửa JSON ở CloudSSO rồi giả định tất cả role đã đổi ngay có thể để lại quyền cũ trong tài khoản đích. Việc chỉnh session duration hoặc relay state có hành vi khác và không cần re-provision theo tài liệu CloudSSO hiện hành.

### 4.2. Cấp quyền theo vai trò và môi trường

Nên thiết kế access configuration từ câu hỏi **“Người này cần hành động gì trên tài nguyên nào, trong tài khoản nào?”**, thay vì bắt đầu bằng quyền quản trị toàn bộ:

- Với **development**, có thể cho phép tạo/xóa ECS của nhóm nhưng giới hạn tài nguyên, điều kiện và ngân sách theo quy định tổ chức.
- Với **production**, người hỗ trợ kỹ thuật nên bắt đầu từ quyền đọc cấu hình/trạng thái; các hành động sửa, xóa hoặc thay đổi mạng cần role được kiểm soát chặt.
- Với **kiểm toán**, ưu tiên chỉ đọc dữ liệu và nhật ký cần thiết; tránh quyền thay đổi cấu hình hoặc làm mất dấu vết.
- Với **dịch vụ tự động**, cấp role hoặc credential theo nguyên tắc dành cho workload, thay vì dùng phiên đăng nhập CloudSSO của một nhân viên làm mật khẩu chạy trong CI/CD.

Ngoài việc chọn policy, phải kiểm tra quy tắc **Deny** hiện hành, policy ở cấp tài nguyên, danh tính đang thực sự được dùng và các điều kiện khác của dịch vụ. Quyền thực tế không thể suy ra chỉ từ tên access configuration.

## 5. Quy trình thiết lập CloudSSO từng bước

### Bước 1 — Chuẩn bị Resource Directory và người quản trị

Trước khi dùng CloudSSO, doanh nghiệp cần bật Resource Directory và có các tài khoản thuộc cấu trúc quản trị. Quyền thiết lập ban đầu thuộc **management account** hoặc danh tính RAM được ủy quyền phù hợp từ management account. Với RAM user quản trị CloudSSO, tài liệu chính thức hướng dẫn quyền `AliyunCloudSSOFullAccess` khi cần thực hiện đầy đủ chức năng quản trị.

Kiểm tra các điều kiện: danh sách account ID và mục đích môi trường, người chịu trách nhiệm từng tài khoản, chính sách phân tách nhiệm vụ, hình thức xác thực và những tài nguyên cần cho phép truy cập. Hạn chế dùng danh tính chủ tài khoản cho công việc hằng ngày.

### Bước 2 — Bật CloudSSO và tạo directory

Mở CloudSSO console từ management account phù hợp, bật dịch vụ và tạo CloudSSO directory. Khi tạo directory, cần **chọn Region lưu dữ liệu danh tính CloudSSO** theo chính sách dữ liệu của tổ chức. Không nhầm lựa chọn này với Region đặt ECS hoặc OSS của member account. Ghi nhận directory ID, Region, user portal URL và người phụ trách vận hành.

Nếu tổ chức dùng tính năng **delegated administrator** của CloudSSO, management account phải thiết lập quyền ủy quyền phù hợp. Delegated administrator có thể phụ trách nhiều tác vụ quản trị danh tính, nhưng không có toàn bộ quyền quản trị vòng đời CloudSSO như management account.

### Bước 3 — Xác định nguồn danh tính

Có hai hướng tiếp cận thường gặp:

- **Tạo người dùng và nhóm trực tiếp trong CloudSSO**: phù hợp môi trường học tập hoặc tổ chức nhỏ. Cần có quy trình tạo/khóa tài khoản, quản lý mật khẩu, MFA và cập nhật group thủ công.
- **Liên kết IdP doanh nghiệp**: cấu hình đăng nhập **SAML 2.0**; nếu IdP hỗ trợ, dùng **SCIM 2.0** để đồng bộ user/group và thay đổi vòng đời nhân sự.

Khi bật SAML SSO, trao đổi metadata giữa CloudSSO và IdP, cấu hình chứng chỉ ký, URL/định danh liên quan và ánh xạ danh tính theo hướng dẫn của hai hệ thống. Thử bằng một nhóm nhỏ trước khi triển khai rộng. Kiểm tra phương án luân phiên chứng chỉ IdP để tránh lỗi đăng nhập khi chứng chỉ hết hạn.

Khi dùng SCIM, cấu hình endpoint và secret từ CloudSSO trong IdP. **SCIM credential phải được coi là bí mật nhạy cảm**, lưu trong kho bí mật, luân phiên khi cần và không đưa vào mã nguồn hoặc tài liệu công khai. Trong chế độ đang đồng bộ SCIM, việc chỉnh tay user/group đã đồng bộ trên CloudSSO bị hạn chế; thực hiện sửa từ IdP nguồn.

### Bước 4 — Tạo group theo chức năng và trách nhiệm

Ví dụ: `Developers`, `PlatformOps`, `SecurityAudit` và `FinanceViewers`. Mỗi group cần mô tả rõ đơn vị sở hữu, mục đích và cách phê duyệt thành viên. Tránh các nhóm tên mơ hồ như `AllStaffAdmin` vì khó rà soát quyền sau này.

Với SCIM, kiểm tra tên group và số thành viên đã đồng bộ đúng; với quản lý thủ công, kiểm tra cả người dùng mới, người rời nhóm và người đã nghỉ việc.

### Bước 5 — Tạo access configuration có quyền tối thiểu

Tạo từng access configuration theo nhu cầu: `DevOperator`, `ProdReadOnly`, `ProdOperator`, `SecurityReadOnly`. Gắn system policy và/hoặc thêm inline policy. Thiết lập thời lượng session và relay state phù hợp rủi ro của vai trò; phiên quản trị nhạy cảm nên được giới hạn và kiểm soát theo chính sách bảo mật của tổ chức.

Trước khi gán, hãy tự kiểm tra: policy có hành động `*` quá rộng không? ARN tài nguyên có trỏ nhầm bucket/tài khoản không? Quyền cho console có cần API đọc bổ trợ không? Có quyền ghi/xóa nào thực sự không cần thiết không?

### Bước 6 — Tạo access assignment theo tài khoản đích

Tại mục quản lý cấp quyền nhiều tài khoản của CloudSSO, chọn tài khoản RD, CloudSSO user/group và access configuration phù hợp. Có thể cấu hình trên một hoặc nhiều account theo tính năng hiện có. Xem lại tổ hợp **identity – account – access configuration** trước khi xác nhận.

CloudSSO thực hiện provisioning/assignment thông qua các **tác vụ bất đồng bộ**. Cần kiểm tra kết quả tác vụ và trạng thái provisioned, đặc biệt khi gán hàng loạt tài khoản; thao tác đã gửi không có nghĩa tất cả tài khoản đã cập nhật thành công ngay.

### Bước 7 — Xác minh trải nghiệm người dùng và quyền thực tế

Nhân viên truy cập **CloudSSO user portal** bằng phương thức được cấu hình, đăng nhập và chọn tài khoản/role. Kiểm tra ít nhất:

1. Người có assignment nhìn thấy đúng tài khoản và access configuration.
2. Người **không** có assignment không nhìn thấy hoặc không thể dùng quyền đó.
3. Một hành động được phép thành công và một hành động ngoài phạm vi quyền bị từ chối.
4. Các tác vụ bị lỗi trong quá trình provision được phát hiện và xử lý.
5. Phiên đăng nhập, MFA và nhật ký truy cập đáp ứng yêu cầu của tổ chức.

Sau khi chạy thử trên account không quan trọng, áp dụng quy trình tương tự cho production với phê duyệt phù hợp.

### Bước 8 — Thay đổi và thu hồi quyền

Khi nhân viên đổi nhóm, cập nhật thành viên group trong IdP (nếu đồng bộ SCIM) hoặc CloudSSO. Khi yêu cầu quyền thay đổi, sửa access assignment hoặc policy theo phê duyệt. Nếu **policy trong access configuration đã provision** thay đổi, thực hiện **re-provision** từng tài khoản áp dụng và xác nhận trạng thái.

Khi nhân viên nghỉ việc, thực hiện quy trình offboarding: khóa/vô hiệu hóa danh tính tại nguồn IdP, cập nhật đồng bộ, xóa assignment không còn cần, kiểm tra quyền RAM độc lập và credential tồn tại ngoài CloudSSO. **Thu hồi quyền hoặc vô hiệu hóa người dùng không nên được coi là bằng chứng rằng mọi phiên và token đã cấp trước đó đã bị hủy ngay lập tức**; đánh giá vòng đời credential và biện pháp ứng phó theo chính sách doanh nghiệp.

## 6. Ví dụ inline RAM policy: chỉ đọc một OSS bucket

Giả sử nhóm vận hành cần dùng OSS API hoặc CLI để liệt kê và tải object của một bucket minh họa có tên `training-access-logs-demo`, nhưng **không được upload, xóa hoặc chỉnh quyền bucket**. Có thể tạo một inline policy cho access configuration như sau:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:ListObjects",
      "Resource": "acs:oss:*:*:training-access-logs-demo"
    },
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:training-access-logs-demo/*"
    }
  ]
}
~~~

Giải thích:

- `Version: "1"` là phiên bản cú pháp RAM policy.
- `oss:ListObjects` cần ARN **bucket**; `oss:GetObject` cần ARN **object**, vì vậy hai statement dùng hai kiểu Resource khác nhau.
- Không có `oss:PutObject` hoặc `oss:DeleteObject`, nên policy này không tự cấp quyền ghi/xóa.
- ARN minh họa dùng dấu `*` tại vị trí Region/account theo cú pháp OSS; cần thay tên bucket bằng bucket thực tế và rà soát phạm vi ARN với yêu cầu an toàn.
- Đây là ví dụ cho **OSS API/SDK/CLI**. Duyệt tài nguyên bằng **OSS console** có thể cần các quyền đọc phụ trợ như liệt kê bucket hoặc xem metadata; việc bổ sung phải được đánh giá tối thiểu hóa quyền.
- Nếu access configuration được provision vào nhiều tài khoản, cần xác minh bucket đích thực sự thuộc phạm vi tài khoản mong muốn và chính sách tài nguyên không từ chối truy cập.
- Sau khi thêm hoặc sửa inline policy trên access configuration đã provision, nhớ **re-provision** các account liên quan rồi thử bằng danh tính phù hợp.

**Không sử dụng policy ví dụ để bảo đảm đọc mọi object trong mọi tình huống**: việc truy cập thực tế còn chịu ảnh hưởng của chính sách bucket, quyền liên quan, cấu hình mã hóa và các điều kiện truy cập khác.

## 7. Quản trị vòng đời, an toàn và kiểm toán

### 7.1. Tổ chức quy trình Joiner – Mover – Leaver

| Sự kiện | Thao tác danh tính | Thao tác quyền | Xác minh |
| --- | --- | --- | --- |
| **Joiner**: nhân viên mới | Tạo user tại IdP hoặc CloudSSO, đồng bộ nếu dùng SCIM | Đưa vào group được phê duyệt, gán account + access configuration cần thiết | Đăng nhập SSO/MFA thành công; không có tài khoản dư |
| **Mover**: chuyển nhóm | Chuyển thành viên sang group công việc mới | Bỏ assignment cũ, cấp quyền mới theo chức trách | Không còn quyền production không cần thiết |
| **Leaver**: nghỉ việc | Khóa danh tính, xử lý phiên và phương thức xác thực | Thu hồi group membership, assignment, rà soát RAM user/key độc lập | Kiểm tra quyền truy cập và dấu vết còn lại |
| **Access review**: định kỳ | Đối chiếu nhân sự và group thực tế | Soát các assignment có đặc quyền cao hoặc lâu không dùng | Có bằng chứng phê duyệt/thu hồi |

Dùng **group-based assignment** làm mặc định giúp giảm việc sửa từng cá nhân; ngoại lệ cấp trực tiếp cho user cần có lý do, thời hạn và người phê duyệt.

### 7.2. Các kiểm soát nên triển khai

1. **MFA và IdP**: yêu cầu MFA cho đăng nhập theo chính sách doanh nghiệp. Nếu dùng SAML, quản lý MFA và bảo vệ tài khoản tại IdP; nếu dùng đăng nhập CloudSSO nội bộ, cấu hình MFA và chính sách mật khẩu thích hợp.
2. **Least privilege**: chỉ cấp action và Resource cần thiết; tách quyền đọc và quyền thay đổi production. Hạn chế wildcard và role có đặc quyền toàn hệ thống.
3. **Separation of duties**: tách người phê duyệt quyền, người thực hiện thay đổi và người kiểm toán. Hạn chế số danh tính có thể sửa access configuration hoặc gán quyền quản trị.
4. **Session security**: đặt session duration phù hợp; quản lý thiết bị và quy trình thu hồi khi xảy ra sự cố.
5. **Quản lý bí mật**: bảo vệ SCIM secret, SAML signing certificate và các credential độc lập; có quy trình rotation.
6. **Giám sát và truy vết**: kiểm tra tính năng nhật ký và sự kiện Alibaba Cloud ActionTrail, CloudSSO historical tasks, RAM, IdP; lưu bằng chứng điều tra theo thời hạn cần thiết.
7. **Rà soát định kỳ**: đối chiếu group, access assignment, permission set đã provision, role RAM thủ công và tài khoản còn dùng; xử lý quyền mồ côi.
8. **Tài khoản khẩn cấp**: định nghĩa cơ chế truy cập khẩn cấp phù hợp chính sách tổ chức, lưu giữ và kiểm soát chặt, diễn tập khi IdP hoặc SSO không sẵn sàng.

CloudSSO giúp quản lý **ai** có quyền truy cập, nhưng không thay thế thiết kế **account isolation**, chính sách mạng, mã hóa, sao lưu dữ liệu, giám sát chi phí, hay kiểm tra tuân thủ của từng dịch vụ.

### 7.3. Ghi nhớ khi vận hành đa tài khoản

- Gán cùng một group vào nhiều account rất tiện, nhưng mọi lần mở rộng sang account mới đều cần kiểm tra xem group đó có thật sự cần quyền này không.
- Sửa policy của access configuration có thể ảnh hưởng nhiều account; lập danh sách account đã provision trước khi thay đổi.
- Xem trạng thái tác vụ cấp quyền, nhất là sau lệnh gán hoặc thu hồi hàng loạt; tác vụ bất đồng bộ có thể chưa hoàn tất hoặc thất bại.
- Không chỉnh các RAM role/policy `AliyunReservedSSO-*` do CloudSSO quản lý từ RAM console; cấu hình lại trong CloudSSO.
- CloudSSO có cơ chế dùng với Alibaba Cloud CLI cho người dùng tương tác. Với ứng dụng tự động chạy lâu dài, hãy thiết kế danh tính workload và cấp quyền riêng phù hợp.
- CloudSSO là dịch vụ không thu phí sử dụng theo giới thiệu chính thức; điều đó **không** loại bỏ chi phí tài nguyên cloud, IdP, vận hành và các dịch vụ bổ sung khác.

## 8. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Khả năng thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Người dùng SAML đăng nhập thất bại | Metadata/certificate IdP sai, mapping danh tính không khớp, user không hợp lệ | Kiểm tra cấu hình SAML SP/IdP, chứng chỉ, thời gian hiệu lực và log xác thực |
| SAML đăng nhập được nhưng không thấy tài khoản | Thiếu access assignment, user chưa thuộc đúng group, provisioning lỗi | Kiểm tra user/group, bộ ba assignment, task và tài khoản RD |
| User chưa xuất hiện ở CloudSSO | SCIM bị tắt, credential/endpoint sai, đồng bộ chưa hoàn tất | Kiểm tra đồng bộ tại IdP, lỗi SCIM và danh sách user/group |
| Sửa quyền trong access configuration nhưng quyền RAM thực tế vẫn cũ | Chưa re-provision vào tài khoản đã cấp phát | Chạy re-provision và kiểm tra trạng thái từng account |
| Dùng OSS API được nhưng OSS console báo thiếu quyền | Policy chỉ cấp quyền nghiệp vụ, thiếu quyền đọc phụ trợ cho console | Đối chiếu hành động phát sinh khi truy cập console, cấp bổ sung tối thiểu |
| Có assignment nhưng gặp `AccessDenied` khi thao tác | Role được chọn sai, ARN/action sai, policy hoặc giới hạn khác từ chối | Xác minh role/account đích, policy thực thi, ARN và điều kiện truy cập |
| Nhân viên nghỉ việc vẫn còn đường truy cập | RAM user/key hoặc assignment ngoài SCIM, token/phiên tồn tại | Đối chiếu nguồn định danh, assignment và credential độc lập; thực hiện quy trình ứng phó |
| Người dùng ở account dev chỉnh được tài nguyên prod | Assignment cấp quyền rộng hoặc bị gán sai tài khoản | Rà soát ma trận identity–account–access configuration và chính sách prod |

**Một quy trình xử lý sự cố có thứ tự:** kiểm tra đăng nhập (IdP/CloudSSO) → kiểm tra danh tính/group → kiểm tra account và assignment → kiểm tra provisioning → kiểm tra RAM role/policy và điều kiện tài nguyên → đối chiếu nhật ký. Cách tách lớp này giúp tìm nguyên nhân nhanh hơn việc liên tục thêm quyền quản trị.

## 9. Thực hành tình huống: tổ chức quản lý quyền cho nền tảng học tập

**Bối cảnh:** một nhóm phát triển nền tảng học tập sử dụng ECS, OSS, RDS, container và các tác vụ serverless trên Alibaba Cloud. Họ có ba tài khoản `learning-dev`, `learning-prod` và `learning-security` thuộc cùng RD. Nhân sự gồm 6 lập trình viên, 2 vận hành, 1 kiểm toán và 1 quản trị danh tính; doanh nghiệp đã có IdP hỗ trợ SAML 2.0 và SCIM 2.0.

**Nhiệm vụ:**

1. Vẽ sơ đồ quan hệ giữa IdP, CloudSSO directory, RD, user/group, access configuration và RAM role trong các member account.
2. Đề xuất tối thiểu ba CloudSSO group; xây dựng ma trận cấp quyền theo nguyên tắc: developer có thể vận hành môi trường dev nhưng chỉ đọc production; vận hành có quyền tác nghiệp trên production; kiểm toán chỉ đọc thông tin cần kiểm tra.
3. Mô tả trình tự thiết lập SAML, SCIM, access configuration và access assignment. Chỉ ra bước nào là xác thực, bước nào là đồng bộ danh tính và bước nào là ủy quyền.
4. Tạo một inline policy RAM giới hạn đọc OSS cho một bucket cụ thể, phân biệt Resource của `ListObjects` và `GetObject`.
5. Mô tả tình huống nhân viên developer chuyển sang đội vận hành. Những membership và assignment nào được thêm/bỏ? Làm thế nào để tránh quyền cũ vẫn còn?
6. Giả sử nhóm bảo mật vừa sửa một inline policy đã áp dụng cho 4 tài khoản. Trình bày quy trình xác định phạm vi ảnh hưởng, re-provision và kiểm tra quyền trên cả 4 tài khoản.
7. Đề xuất chỉ số giám sát và lịch rà soát cho tài khoản có quyền quản trị, task lỗi và tài khoản không còn chủ sở hữu.

**Tiêu chí hoàn thành:** sơ đồ đúng hai luồng SAML/SCIM; ma trận có đầy đủ danh tính, account và access configuration; phân quyền ít nhất theo dev/prod/security; không dùng quyền admin toàn cục khi không cần; kiểm tra tình huống cấp và từ chối quyền; có quy trình re-provision và offboarding.

### Câu hỏi tự kiểm tra

1. Một user được tạo bằng SCIM nhưng không có access assignment có thể tự vào mọi tài khoản RD không? Vì sao?
2. Nếu một access configuration được dùng ở 5 account, sửa inline policy trong CloudSSO đã đủ để toàn bộ RAM role nhận quyền mới chưa?
3. SAML SSO và SCIM synchronization khác nhau ở điểm nào?
4. CloudSSO có thay thế được RAM role của ECS khi ứng dụng cần gọi OSS API hay không?
5. Khi người dùng truy cập OSS console bị lỗi nhưng API `GetObject` đã thành công, nên kiểm tra điều gì trước khi cấp toàn quyền OSS?

**Định hướng đáp án:** (1) Không, cần assignment; (2) chưa, phải re-provision các account có liên quan; (3) SAML xác thực, SCIM đồng bộ người dùng/nhóm; (4) không, cần giải pháp quyền cho workload; (5) đối chiếu các API đọc phụ trợ, ARN và điều kiện policy trước khi tăng quyền.

## 10. Tổng kết kiến thức

CloudSSO là lớp **quản lý danh tính và quyền truy cập tập trung** trên các tài khoản trong Alibaba Cloud Resource Directory. Ba trục phải luôn được xác định cùng nhau là **ai** (user/group), **trong tài khoản nào** (RD account) và **với quyền gì** (access configuration). **SAML** phục vụ đăng nhập liên kết, **SCIM** phục vụ đồng bộ danh tính, còn **access assignment và provisioning** đưa quyền đến tài khoản đích. Sau khi đổi policy, kiểm tra **re-provision** và quyền hiệu lực; sau khi nhân sự thay đổi, kiểm tra cả nhóm, assignment, phiên và credential độc lập.

Nắm vững mô hình này giúp các bước triển khai VPC, ECS, OSS, RDS, container và serverless tiếp theo được thực hiện theo nguyên tắc phân tách tài khoản, đặc quyền tối thiểu và có thể kiểm toán.

### Tài liệu chính thức để tra cứu

- [Alibaba Cloud CloudSSO — What is CloudSSO?](https://www.alibabacloud.com/help/en/cloudsso/product-overview/what-is-cloudsso)
- [CloudSSO — Getting started](https://www.alibabacloud.com/help/en/cloudsso/getting-started/getting-started-with-cloudsso)
- [CloudSSO — Terms](https://www.alibabacloud.com/help/en/cloudsso/product-overview/terms)
- [CloudSSO — Access configuration overview](https://www.alibabacloud.com/help/en/cloudsso/user-guide/overview-1)
- [CloudSSO — Multi-account access assignment](https://www.alibabacloud.com/help/en/cloudsso/user-guide/overview-2)
- [CloudSSO — Configure SSO](https://www.alibabacloud.com/help/en/cloudsso/user-guide/configure-sso)
- [CloudSSO — SCIM synchronization](https://www.alibabacloud.com/help/en/cloudsso/user-guide/enable-or-disable-scim-synchronization)
- [CloudSSO — Re-provision an access configuration](https://www.alibabacloud.com/help/en/cloudsso/user-guide/re-provision-an-access-configuration)
- [RAM — List and read objects in an OSS bucket](https://www.alibabacloud.com/help/en/ram/list-and-read-resources-in-a-bucket)
