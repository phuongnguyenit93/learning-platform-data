# Bật MFA và phân tách tài khoản quản trị với tài khoản làm việc

> **Chương:** Tài khoản và quản trị tài nguyên\
> **Module:** `CLOUD_PROVIDERS_ALIBABA`\
> **Bối cảnh:** Xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, phân quyền, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, giám sát, bảo mật và kiểm soát chi phí.

Một tài khoản Alibaba Cloud vừa là chủ sở hữu tài nguyên vừa là điểm kiểm soát những dịch vụ có thể phát sinh chi phí. Nếu cả nhóm dùng chung tài khoản này để đăng nhập hằng ngày, bất kỳ lần lộ mật khẩu, mở nhầm liên kết giả mạo hoặc cấp quyền quá rộng nào cũng có thể ảnh hưởng đến toàn bộ môi trường. Hai biện pháp nền tảng cần triển khai cùng nhau là **xác thực đa yếu tố (MFA)** và **tách danh tính quản trị khỏi danh tính làm việc**.

Bài học hướng dẫn bảo vệ Alibaba Cloud account (thường gọi là *root account* hoặc *tài khoản chủ*), tạo RAM administrator dành cho việc quản trị, tạo RAM user có quyền tối thiểu cho tác vụ thường ngày, rồi kiểm tra xem ranh giới quyền có hoạt động đúng hay không. Bài thực hành dùng một bucket OSS minh họa; có thể áp dụng cùng nguyên tắc cho ECS, VPC, RDS và các dịch vụ khác.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích được MFA xác minh **ai đang đăng nhập**, còn RAM policy quyết định **người đó được làm gì**.
2. Phân biệt Alibaba Cloud account, RAM administrator, RAM user làm việc và RAM role cho ứng dụng.
3. Cấu hình MFA cho tài khoản chủ và yêu cầu MFA đối với RAM user đăng nhập console.
4. Tạo danh tính quản trị riêng với `AdministratorAccess` và danh tính làm việc chỉ có những quyền cần thiết.
5. Kiểm thử quyền *được phép* và *bị từ chối*, nhận diện các trường hợp MFA không áp dụng cho truy cập bằng API.
6. Thiết lập quy trình khi mất thiết bị MFA, thu hồi quyền và theo dõi thao tác nhạy cảm bằng ActionTrail.

## 2. Vì sao cần cả MFA lẫn phân tách tài khoản?

Giả sử một nhóm đang vận hành ứng dụng Java/Spring Boot trên ECS. Dữ liệu tải lên nằm trong OSS, cơ sở dữ liệu nằm ở RDS. Một lập trình viên cần tải về các tệp từ bucket thử nghiệm để kiểm tra lỗi. Nếu lập trình viên dùng tài khoản chủ, phiên đăng nhập đó còn có thể thay đổi người dùng, cấp quyền, xóa máy chủ, thao tác dữ liệu khác và tác động đến chi phí của toàn bộ tài khoản.

Có hai rủi ro khác nhau:

- **Chiếm đoạt danh tính:** Mật khẩu bị lộ khiến người ngoài có thể đăng nhập. MFA giảm nguy cơ này bằng cách yêu cầu thêm một phương thức xác minh như ứng dụng sinh mã TOTP hoặc passkey.
- **Lạm dụng hoặc thao tác nhầm quyền:** Người đã đăng nhập hợp lệ nhưng có quyền quá lớn vẫn có thể xóa nhầm bucket hoặc cấp `AdministratorAccess` cho người khác. MFA không giải quyết vấn đề này; phải giới hạn quyền với RAM.

Ví dụ, một tài khoản đã bật MFA nhưng vẫn dùng `AdministratorAccess` để đọc tệp OSS mỗi ngày vẫn có rủi ro thao tác nhầm sau khi đăng nhập. Ngược lại, một RAM user chỉ có quyền đọc OSS nhưng không bật MFA có thể bị chiếm quyền khi lộ mật khẩu. Hai lớp kiểm soát bổ sung cho nhau.

### 2.1. Mô hình danh tính khuyến nghị

| Danh tính | Sở hữu tài nguyên / đặc quyền | Cách sử dụng hợp lý | Quy tắc bảo vệ |
|---|---|---|---|
| **Alibaba Cloud account** (tài khoản chủ, root) | Chủ sở hữu tài nguyên; có quyền cao nhất và không thể thu hẹp bằng RAM policy | Thiết lập ban đầu, tác vụ cấp tài khoản, khôi phục khi cần | Mật khẩu riêng mạnh, MFA, thông tin khôi phục chính xác; tránh dùng hằng ngày |
| **RAM administrator** | RAM user được gắn policy `AdministratorAccess`, có quyền quản trị rộng trên tài nguyên cloud | Quản trị quyền, cấu hình hạ tầng khi được phân công | Danh tính riêng theo cá nhân, MFA bắt buộc; dùng khi làm nhiệm vụ quản trị |
| **RAM user làm việc** | Không có quyền mặc định; được cấp policy hoặc quyền qua group/role | Phát triển, quan sát log, đọc OSS, vận hành đúng phạm vi | Danh tính riêng theo cá nhân, MFA, quyền tối thiểu |
| **RAM role cho tác vụ/ứng dụng** | Quyền theo policy và quan hệ tin cậy (trust policy); không có mật khẩu đăng nhập dài hạn | ECS hoặc dịch vụ Java nhận thông tin xác thực tạm thời qua STS | Giới hạn bên được phép assume role, giới hạn quyền và thời hạn token |

**Điểm quan trọng:** `AdministratorAccess` là quyền rất mạnh, chỉ phù hợp cho người thật sự cần quản trị. Việc tạo RAM administrator **không** biến tài khoản này thành chủ sở hữu tài nguyên hoặc thay thế hoàn toàn mọi thao tác cấp tài khoản. Một cá nhân có thể cần **hai danh tính RAM riêng biệt**: một danh tính làm việc hằng ngày và một danh tính quản trị chỉ dùng khi cần.

```mermaid
flowchart TD
    Owner["Alibaba Cloud account\nMFA + cất giữ an toàn"] -->|Tạo danh tính và cấp quyền| Admin["RAM administrator\nMFA + AdministratorAccess"]
    Admin -->|Cấp quyền tối thiểu| Work["RAM user làm việc\nMFA + quyền theo nhiệm vụ"]
    Work -->|Được cho phép assume role khi cần| Role["RAM role\nSTS credentials tạm thời"]
    Work -->|Đọc dữ liệu được cấp quyền| OSS["OSS / ECS / RDS"]
    Role -->|Gọi API trong phạm vi role| OSS
```

Sơ đồ mô tả luồng trách nhiệm và ủy quyền điển hình, không có nghĩa RAM administrator phải trực tiếp cấp mọi quyền trong từng thao tác. Trong tổ chức lớn, quản lý quyền có thể được phân công cho một nhóm chuyên trách với quyền hẹp hơn `AdministratorAccess`.

## 3. Hiểu đúng MFA trên Alibaba Cloud

**MFA (Multi-Factor Authentication)** yêu cầu thêm phương thức xác minh ngoài mật khẩu. Với thiết bị MFA ảo sử dụng TOTP, ứng dụng xác thực tạo mã sáu chữ số, thường thay đổi sau khoảng 30 giây. **Passkey** sử dụng xác thực dựa trên thiết bị và có thể kết hợp sinh trắc học hoặc PIN của thiết bị. Các phương thức được phép còn phụ thuộc vào loại danh tính và chính sách bảo mật.

Luồng đăng nhập console bằng mật khẩu và MFA có thể hiểu như sau:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Alibaba Cloud Console
    participant M as Thiết bị MFA
    participant R as RAM / Chính sách quyền
    U->>C: Nhập danh tính và mật khẩu
    C-->>U: Yêu cầu bước xác minh bổ sung
    U->>M: Mở ứng dụng xác thực hoặc passkey
    M-->>U: Xác minh / cung cấp mã hợp lệ
    U->>C: Hoàn tất MFA
    C->>R: Xác định quyền của danh tính
    R-->>C: Phạm vi thao tác được phép
    C-->>U: Cho truy cập theo quyền đã cấp
```

Phải phân biệt hai nơi cấu hình:

| Đối tượng | Nơi cấu hình | Điều cần nhớ |
|---|---|---|
| **Alibaba Cloud account** | **Account Center → Security Settings → Account Protection** | Bảo vệ chính tài khoản chủ; không bị thay thế bởi chính sách MFA của RAM |
| **RAM user** | **RAM console → Settings → MFA** và trang **Identities → Users** của từng user | Chính sách toàn cục có thể yêu cầu tất cả RAM user dùng MFA; mỗi người cần gắn phương thức phù hợp |
| **RAM user đăng nhập qua SSO** | Cấu hình SSO/nhà cung cấp danh tính (IdP), cùng chính sách có liên quan | Các thiết lập mật khẩu và MFA của RAM console login profile có thể không áp dụng cho phiên SSO |
| **Ứng dụng gọi OpenAPI bằng AccessKey** | IAM/RAM policy, thông tin xác thực, vai trò và STS | MFA khi đăng nhập console **không** tự bảo vệ một AccessKey bị lộ |

Theo tài liệu Alibaba Cloud, từ ngày **17/03/2025** nhà cung cấp triển khai dần yêu cầu MFA khi RAM user đăng nhập; chính sách **Force all users** là lựa chọn mặc định được tài liệu bảo mật RAM hiện hành mô tả. RAM user được gắn `AdministratorAccess` phải sử dụng MFA khi đăng nhập, kể cả trong các cấu hình cho phép giảm tần suất MFA ở các user khác. Vì chính sách và giao diện có thể thay đổi, hãy kiểm tra trạng thái thực tế của tài khoản thay vì giả định đã được bảo vệ đầy đủ.

### 3.1. Chọn phương thức MFA

- **Passkey:** phù hợp với danh tính con người cần mức bảo vệ cao, có thiết bị và trình duyệt tương thích; sử dụng cơ chế xác thực gắn với thiết bị, hỗ trợ đăng nhập không dùng mật khẩu ở những luồng được Alibaba Cloud cho phép.
- **Thiết bị MFA ảo (TOTP):** phù hợp để triển khai phổ biến; sử dụng ứng dụng tương thích như Alibaba Cloud app, Google Authenticator hoặc công cụ TOTP khác. Thiết bị cần đồng bộ giờ để mã hợp lệ.
- **Các phương thức khôi phục/backup được hỗ trợ:** thiết lập thêm một phương thức khác theo chính sách và loại tài khoản. Một số phương thức email bảo mật có phạm vi dùng khác nhau giữa xác minh đăng nhập và thao tác nhạy cảm; cần kiểm tra màn hình cấu hình cụ thể.

Không chụp, gửi qua chat, đưa vào Git hoặc lưu công khai **QR code/secret khởi tạo TOTP**: ai giữ secret này đều có thể sinh mã giống thiết bị thật. Không dùng chung một thiết bị MFA cá nhân cho nhiều người chỉ để thuận tiện quản trị.

## 4. Chuẩn bị môi trường thực hành

Thực hành trong tài khoản hoặc dự án cloud do bạn được phép quản lý. Chuẩn bị:

1. Quyền đăng nhập tài khoản chủ và quyền thực hiện thay đổi RAM; địa chỉ email, số điện thoại hoặc kênh khôi phục hợp lệ.
2. Ứng dụng xác thực TOTP hoặc thiết bị passkey. Có phương án truy cập dự phòng do tổ chức quản lý để tránh bị khóa tài khoản.
3. Ít nhất hai cửa sổ/trình duyệt phiên độc lập (ví dụ một phiên tài khoản chủ, một phiên RAM user) để kiểm thử mà không nhầm danh tính.
4. Một bucket OSS thử nghiệm, ví dụ `demo-alibaba-lab`, chứa tệp vô hại `readme.txt`. Thay tên mẫu bằng tên bucket thuộc tài khoản của bạn.
5. Bảng phân quyền mong muốn: người nào cần đọc, ghi, quản lý, trên tài nguyên nào và trong môi trường nào.

Trước khi thay đổi, ghi lại các thông tin **không nhạy cảm** như tên RAM user, tên policy, phạm vi tài nguyên và kết quả kiểm thử. Không ghi mật khẩu, AccessKey secret, mã TOTP hoặc session token vào biên bản.

## 5. Bước 1 — Bật MFA cho Alibaba Cloud account (tài khoản chủ)

Việc bảo vệ tài khoản chủ nên hoàn thành trước khi cấp quyền cho các tài khoản khác.

1. Đăng nhập **Account Center** bằng Alibaba Cloud account.
2. Mở **Security Settings**, tìm phần **Other Settings** và mục **Account Protection**, sau đó chọn **Set up** hoặc thao tác tương đương. Tên nút có thể khác theo phiên bản giao diện.
3. Chọn phạm vi bảo vệ và phương thức xác minh. Nếu sử dụng **virtual MFA**, tiến hành xác minh danh tính qua email hoặc số điện thoại đã đăng ký theo hướng dẫn trên màn hình.
4. Mở ứng dụng xác thực, quét QR code trên trang liên kết MFA, nhập mã TOTP hiện tại để hoàn thành gắn thiết bị. Không lưu QR code vào ảnh chụp màn hình hay hồ sơ chia sẻ.
5. Kiểm tra trạng thái Account Protection đã được bật. Đăng xuất, đăng nhập lại và xác nhận việc xác minh bổ sung hoạt động theo phương thức đã chọn.
6. Xác nhận tổ chức biết quy trình khôi phục tài khoản và đã duy trì thông tin liên hệ cập nhật.

**Tiêu chí hoàn thành:** tài khoản chủ có phương thức MFA hợp lệ, sử dụng được khi đăng nhập hoặc trong kịch bản bảo vệ đã chọn, và nhóm không còn cần chia sẻ mật khẩu chủ cho công việc thường ngày.

MFA không thay thế việc bảo vệ mật khẩu và thiết bị. Người dùng vẫn phải cảnh giác trước trang đăng nhập giả mạo, phiên đăng nhập bị chiếm hoặc yêu cầu phê duyệt MFA bất thường.

## 6. Bước 2 — Thiết lập chính sách MFA cho RAM

Tại **RAM console**, đăng nhập với tài khoản chủ hoặc người có quyền quản lý RAM:

1. Chọn **Settings** trong thanh điều hướng RAM.
2. Tại mục **MFA**, chọn **Modify**.
3. Kiểm tra **Allowed MFA devices** và lựa chọn **MFA for RAM user sign-in**.
4. Đối với bài thực hành, chọn **Force all users** và lưu. Nếu đã là mặc định, ghi nhận trạng thái thay vì thay đổi.
5. Kiểm tra tùy chọn ghi nhớ MFA trong 7 ngày và các lựa chọn chỉ yêu cầu MFA khi đăng nhập bất thường. Với môi trường cần bảo vệ cao, tránh vô tình tạo ngoại lệ làm yếu kiểm soát.
6. Đảm bảo các RAM user có thể đăng ký phương thức xác minh được chấp nhận, hoặc administrator đã lên kế hoạch hỗ trợ gắn thiết bị.

**Phạm vi của bước này:** thiết lập trên RAM áp dụng cho RAM user trong tài khoản, không bật MFA thay cho tài khoản chủ. Mỗi RAM user cần gắn phương thức MFA khi được yêu cầu. Trong hệ thống dùng **CloudSSO** hoặc liên kết SSO với IdP, phải kiểm tra riêng chính sách xác thực tại IdP và luồng liên kết danh tính.

Bảng đối chiếu các chế độ:

| Chính sách đăng nhập RAM | Ý nghĩa | Nhận xét cho bài thực hành |
|---|---|---|
| `Force all users` | Yêu cầu MFA khi RAM user đăng nhập bằng luồng chịu sự quản lý của chính sách này | **Nên dùng** làm đường cơ sở |
| `Depend on each user` | Dựa trên cấu hình MFA của từng RAM user | Chỉ phù hợp khi đã có cơ chế bảo đảm không bỏ sót user |
| `Required Only for Unusual Logon` | Chỉ thách thức MFA trong tình huống Alibaba Cloud coi là bất thường | Không thay thế yêu cầu MFA thường xuyên cho tài khoản nhạy cảm |

Tên tùy chọn có thể được dịch hoặc thay đổi nhẹ. Quy tắc quan trọng vẫn là có chính sách toàn cục và kiểm tra hiệu lực trên đúng loại đăng nhập.

## 7. Bước 3 — Tạo RAM administrator riêng

Một quản trị viên chuyên trách có thể vận hành hạ tầng mà không phải sử dụng tài khoản chủ mỗi ngày. Việc này còn giúp gắn thao tác vào danh tính cụ thể trong log.

1. Trong **RAM console → Identities → Users**, chọn **Create User**.
2. Điền tên đăng nhập rõ người sở hữu, ví dụ `ops-admin-anh`; bật **Console Access**. Không tạo AccessKey cho user nếu nhiệm vụ chỉ cần console.
3. Dùng mật khẩu khởi tạo đủ mạnh, bật **Password Reset on Next Logon**, đặt **MFA is required**.
4. Tại thao tác **Add Permissions** hoặc **Grant Permission**, cấp policy hệ thống **`AdministratorAccess`** ở phạm vi tài khoản nếu người này thực sự có trách nhiệm quản trị toàn tài nguyên.
5. Đăng xuất phiên chủ. Đăng nhập theo **RAM user logon** bằng tên user/định danh tài khoản phù hợp; đổi mật khẩu ban đầu và gắn thiết bị MFA theo hướng dẫn.
6. Xác minh quản trị viên có thể mở màn hình quản lý tài nguyên dự kiến (chẳng hạn ECS, OSS, RAM). Sau đó bảo quản thông tin tài khoản chủ và ngừng dùng nó cho thao tác thường ngày.

**Lưu ý quyền cao:** `AdministratorAccess` có thể quản lý lượng lớn tài nguyên và thay đổi phân quyền. Chỉ gắn policy này cho đúng số quản trị viên cần thiết, không dùng làm quyền mặc định cho tất cả nhân viên. Nếu tổ chức cho phép, sử dụng RAM role có quyền nâng cao tạm thời cho các nhiệm vụ đặc biệt thay vì giữ quyền quản trị rộng mọi lúc.

Không dùng một tên `administrator` và mật khẩu chung cho cả đội. Mỗi người thực hiện thao tác quản trị cần danh tính riêng để thu hồi và điều tra được.

## 8. Bước 4 — Tạo RAM user làm việc với quyền tối thiểu

Giả sử nhân viên Anh cần đọc ảnh trong bucket `demo-alibaba-lab` để điều tra lỗi ứng dụng, nhưng không được sửa hoặc xóa ảnh và không quản trị hạ tầng.

1. Tạo RAM user `dev-anh` với **Console Access** nếu Anh cần console, yêu cầu đổi mật khẩu ở lần đầu và bật MFA.
2. Không gắn `AdministratorAccess` cho `dev-anh`. RAM user mới chưa có quyền truy cập tài nguyên khi chưa được cấp.
3. Xác định cụ thể các thao tác cần làm: liệt kê các object trong bucket và đọc nội dung object. Việc cấp quyền theo **tên tác vụ và tài nguyên** sẽ dễ kiểm chứng hơn cấp rộng theo toàn dịch vụ.
4. Vào **RAM console → Permissions → Policies** (hoặc mục Policies trên giao diện hiện hành), chọn **Create Policy**, nhập chính sách JSON bên dưới; đặt tên gợi ý `ReadDemoAlibabaLabObjects`.
5. Gắn policy cho `dev-anh` tại trang quản lý quyền của user (hoặc qua một nhóm RAM user phù hợp).
6. Đăng nhập với `dev-anh` và kiểm tra kết quả theo ma trận ở phần 9.

### 8.1. Ví dụ RAM policy: chỉ liệt kê và đọc object trong một bucket OSS

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:ListObjects",
      "Resource": "acs:oss:*:*:demo-alibaba-lab"
    },
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:demo-alibaba-lab/*"
    }
  ]
}
```

Ý nghĩa:

- `Version: "1"` là phiên bản cú pháp RAM policy.
- `Effect: "Allow"` cho phép đúng hành động được liệt kê; policy này không thêm quyền ghi, xóa hoặc quản trị IAM.
- `oss:ListObjects` áp dụng cho **bucket ARN** `acs:oss:*:*:demo-alibaba-lab`.
- `oss:GetObject` áp dụng cho **object ARN** `acs:oss:*:*:demo-alibaba-lab/*`.
- Dấu `*` trong ARN là ký tự khớp theo quy tắc của Alibaba Cloud; trong bài này phạm vi được thu hẹp chủ yếu bằng **tên bucket**. Hãy thay tên bucket mẫu bằng tên thật.

**Giới hạn có chủ ý của ví dụ:** policy trên đủ cho các thao tác trực tiếp qua **OSS SDK/CLI** tương ứng; khi duyệt **OSS console**, giao diện còn gọi API phụ trợ như `oss:ListBuckets`, `oss:GetBucketInfo` hoặc `oss:GetBucketAcl`. Do đó giao diện có thể báo thiếu quyền dù `GetObject` qua API thành công. Chỉ bổ sung các hành động phụ trợ cần thiết sau khi đối chiếu tài liệu và yêu cầu sử dụng console; không mở `oss:*` hoặc `Resource: "*"` chỉ để xử lý lỗi giao diện.

Nếu nhân viên cần thao tác trên ECS thử nghiệm, hãy tạo policy riêng cho hành động và instance của môi trường thử nghiệm. Không tự động tái sử dụng policy đó trên ECS production. Khi nhóm lớn dần, có thể quản lý quyền theo **RAM user group** (ví dụ nhóm đọc log hoặc nhóm developer) để giảm lỗi cấp quyền thủ công.

### 8.2. Phân tách quyền theo việc thực tế

| Nhiệm vụ | Danh tính sử dụng | Ví dụ quyền |
|---|---|---|
| Đọc object của bucket lab để debug | `dev-anh` | `oss:ListObjects` và `oss:GetObject` trên đúng bucket |
| Cập nhật cấu hình RAM, tạo user và gán policy trong phạm vi được giao | `ops-admin-anh` hoặc vai trò quản trị có phạm vi phù hợp | Quyền quản lý RAM tương ứng; `AdministratorAccess` chỉ khi nhiệm vụ thực sự đòi hỏi |
| Triển khai dịch vụ lên môi trường test | Danh tính CI/CD hoặc vai trò triển khai tách biệt | Các quyền triển khai cho tài nguyên test, có thể thu hồi |
| Chương trình Spring Boot trên ECS đọc OSS | RAM role dành cho workload | Quyền đọc OSS giới hạn theo bucket; thông tin xác thực STS tạm thời |

**Không lấy AccessKey từ tài khoản chủ** để gắn vào ứng dụng. MFA của người đăng nhập console không yêu cầu mỗi lệnh API có mã OTP. Với chương trình Java trên ECS, ACK hoặc dịch vụ serverless, ưu tiên cơ chế gắn **RAM role** được hỗ trợ và dùng **STS temporary credentials**. Đọc/ghi AccessKey dài hạn trong `application.yml`, Git hoặc nhật ký sẽ tạo rủi ro lộ thông tin xác thực độc lập với MFA.

## 9. Bước 5 — Kiểm chứng bằng ma trận quyền

Đăng nhập từng danh tính bằng phiên riêng. Chỉ thử thao tác trên tài nguyên lab được cho phép; với ca kiểm tra ghi/xóa, có thể sử dụng chế độ kiểm tra quyền, hoặc thử tạo một object vô hại trong bucket thử nghiệm và kỳ vọng thao tác bị chặn trước khi thực thi.

| Ca kiểm thử | Danh tính | Hành động | Kết quả mong đợi |
|---|---|---|---|
| T1 | Alibaba Cloud account | Đăng nhập qua kịch bản bảo vệ đã cấu hình | Có bước xác minh bổ sung theo Account Protection |
| T2 | `ops-admin-anh` | Đăng nhập console | Được yêu cầu MFA; có quyền mở trang quản trị dự kiến |
| T3 | `dev-anh` | Đăng nhập console | Được yêu cầu MFA theo chính sách RAM |
| T4 | `dev-anh` | Gọi `ListObjects` và `GetObject` trên `demo-alibaba-lab` | **Được phép**, với đúng bucket/object đã có |
| T5 | `dev-anh` | Gọi `PutObject` hoặc `DeleteObject` trên bucket lab | **Bị từ chối** nếu không có policy nào khác cấp quyền |
| T6 | `dev-anh` | Đọc object của bucket ngoài phạm vi hoặc quản lý RAM user | **Bị từ chối** nếu không có quyền bổ sung |
| T7 | `dev-anh` | Vào OSS console để xem danh sách bucket | Có thể thiếu quyền API phụ trợ; kiểm tra nguyên nhân trước khi nới policy |

Nếu thao tác T5 hoặc T6 lại **được phép**, hãy kiểm tra tổng hợp policy từ user, group, role và các ủy quyền khác. Một policy cho phép hẹp không đủ giới hạn quyền nếu danh tính đồng thời đang có một policy khác cho phép rộng hơn.

Kết quả bài lab nên ghi theo cấu trúc:

```text
Tài khoản thử: dev-anh
Loại đăng nhập: RAM console, MFA yêu cầu và hoàn tất
Policy dự kiến: ReadDemoAlibabaLabObjects
T4 - OSS GetObject (bucket lab): ALLOW
T5 - OSS PutObject (bucket lab): DENY
T6 - Truy cập tài nguyên ngoài phạm vi: DENY
Bất thường và nguyên nhân: [để trống nếu không có]
```

Không ghi mật khẩu, mã MFA, token STS hay AccessKey vào file kết quả.

## 10. Vận hành an toàn sau khi cấu hình

### 10.1. Quy tắc vận hành hằng ngày

- Dùng **RAM user làm việc** cho đọc tài liệu hệ thống, quan sát log, phát triển và vận hành thường xuyên.
- Khi cần thực hiện thay đổi quản trị, sử dụng **danh tính quản trị riêng** hoặc một RAM role được cấp quyền có kiểm soát; hoàn tất công việc rồi quay lại danh tính thường ngày.
- Cấp đúng hành động và tài nguyên; đánh giá lại quyền sau khi kết thúc dự án, thay đổi vị trí hoặc nhân sự rời nhóm.
- Nếu không cần truy cập API, không tạo AccessKey. Nếu cần lập trình, ưu tiên RAM role và STS thay vì AccessKey dài hạn; không đặt secret trong mã nguồn.
- Rà soát chính sách MFA toàn cục và cách áp dụng với SSO. Không coi việc user đã gắn thiết bị MFA là bằng chứng chắc chắn chính sách yêu cầu MFA ở mọi lần đăng nhập.
- Giữ tài khoản chủ và các phương thức khôi phục ở nơi do người chịu trách nhiệm quản lý; tài liệu hóa quy trình xử lý sự cố nhưng không lưu secret trong tài liệu chia sẻ.

### 10.2. Giám sát và truy vết với ActionTrail

**ActionTrail** ghi lại nhiều sự kiện thao tác tài nguyên và RAM qua API/console, giúp xác định danh tính gọi lệnh, thời điểm và loại thao tác. Đặc biệt theo dõi các sự kiện liên quan:

- Tạo danh tính như `CreateUser`; thay đổi phương thức truy cập như `CreateLoginProfile` hoặc `CreateAccessKey`.
- Thay đổi quyền như `AttachPolicyToUser`, `AttachPolicyToGroup`, `AttachPolicyToRole`.
- Liên kết MFA như `BindMFADevice` và các thao tác thay đổi thông tin xác thực.

Khi điều tra, đối chiếu **ai làm gì, lúc nào, trên tài nguyên nào**. Việc mỗi cá nhân có RAM identity riêng làm tăng khả năng truy vết. Tổ chức có yêu cầu lưu giữ dài hạn nên cấu hình xuất sự kiện ActionTrail sang Log Service hoặc OSS theo chính sách nội bộ.

### 10.3. Quy trình thay đổi và bàn giao quyền

Ví dụ khi một nhân viên chuyển nhóm:

1. Xác nhận những quyền công việc mới thật sự cần.
2. Gỡ policy hoặc group cấp quyền của nhóm cũ.
3. Cấp policy mới có phạm vi giới hạn; kiểm tra lại bằng một thao tác được phép và một thao tác phải bị chặn.
4. Xem lại các AccessKey còn tồn tại, vai trò có thể assume, phiên đăng nhập và kênh MFA theo quy định.
5. Lưu vết việc thay đổi để có thể kiểm toán.

Với người nghỉ việc, thu hồi hoặc vô hiệu hóa danh tính và thông tin xác thực liên quan theo quy trình thu hồi quyền của tổ chức, đồng thời kiểm tra các phụ thuộc vận hành trước khi ngắt tài khoản.

## 11. Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Mã TOTP luôn sai | Thời gian thiết bị lệch; chọn nhầm tài khoản trong ứng dụng; mã vừa hết hiệu lực | Đồng bộ giờ tự động, kiểm tra đúng mục tài khoản và thử mã mới; không nhập mã liên tục không kiểm soát |
| RAM user mất điện thoại MFA | Thiết bị gắn MFA không còn sử dụng được | Liên hệ Alibaba Cloud account hoặc RAM administrator được ủy quyền để **unbind/rebind** thiết bị theo quy trình xác minh danh tính |
| Chủ tài khoản mất MFA, không thể đăng nhập | Mất thiết bị hoặc thông tin khôi phục không đủ | Dùng quy trình khôi phục chính thức của Alibaba Cloud Account Center/hỗ trợ; cần chứng minh quyền sở hữu tài khoản |
| Đã bật MFA trong RAM nhưng một số phiên không được hỏi mã | Phiên SSO, cơ chế ghi nhớ xác minh hoặc chính sách chỉ yêu cầu khi bất thường | Kiểm tra loại phiên, policy MFA, cấu hình logon profile và IdP; không kết luận chỉ từ một phiên đã đăng nhập |
| API bằng AccessKey vẫn hoạt động dù người dùng bị yêu cầu MFA khi đăng nhập | MFA console và xác thực API là hai cơ chế khác nhau | Xóa/khóa AccessKey không cần thiết, chuyển sang role/STS, kiểm tra policy và cách lưu trữ secret |
| RAM user đọc được OSS qua SDK nhưng console báo `AccessDenied` | OSS console cần thêm các quyền liệt kê/thông tin bucket | Kiểm tra API đang bị từ chối và cấp thêm quyền phụ trợ tối thiểu nếu thật sự cần console |
| User vẫn xóa được object dù policy đọc chỉ cho `GetObject` | User còn group/role/policy khác cấp quyền ghi/xóa | Kiểm tra toàn bộ nguồn cấp quyền và giảm quyền dư thừa; thử lại trong phiên đúng danh tính |
| Một nhân viên phải dùng tài khoản chủ mới làm được việc | Thiếu phân tích quyền theo nhiệm vụ, hoặc cần thao tác cấp tài khoản | Xác định hành động cần thiết, cấp cho danh tính phù hợp khi có thể; chỉ dùng tài khoản chủ cho phần thật sự yêu cầu |

**Đặc biệt:** việc **unbind thiết bị MFA** là thay đổi phương thức xác minh, không mặc nhiên tắt yêu cầu MFA trong chính sách đăng nhập. Sau khi khôi phục, phải gắn thiết bị mới và xác nhận MFA hoạt động trở lại.

## 12. Bài thực hành tổng hợp

**Tình huống:** Bạn phụ trách bảo mật tài khoản Alibaba Cloud của một dự án Spring Boot. Nhóm có một người vận hành hạ tầng, hai developer và một dịch vụ chạy trên ECS cần đọc file OSS. Mục tiêu là giảm rủi ro khi mật khẩu người dùng bị lộ hoặc developer thao tác nhầm.

**Yêu cầu thực hiện:**

1. Bật và kiểm tra MFA cho tài khoản chủ. Ghi lại trạng thái bảo vệ, không ghi mã xác thực.
2. Xác nhận RAM global MFA policy yêu cầu MFA khi đăng nhập; kiểm tra phương thức phù hợp đã được gắn cho user.
3. Thiết lập một RAM administrator cá nhân với quyền quản trị theo nhu cầu, khác danh tính chủ.
4. Tạo RAM user riêng cho từng developer; dùng policy hoặc group có phạm vi phù hợp. Một người chỉ được đọc bucket lab, người kia chỉ được thực hiện tác vụ riêng của mình.
5. Thiết kế RAM role cho workload ECS sử dụng STS để đọc bucket; mô tả vì sao ứng dụng không cần AccessKey của chủ tài khoản.
6. Thực hiện bảng kiểm thử T1–T7, ghi rõ ca nào ALLOW/DENY và cách giải thích nếu không đạt.
7. Chỉ ra cách tìm sự kiện tạo user, gắn policy và gắn MFA trong ActionTrail.

**Sản phẩm nộp:** sơ đồ các danh tính và luồng quyền; bảng danh tính–policy–tài nguyên; ảnh màn hình *trạng thái* MFA đã che thông tin nhạy cảm (nếu cần); bảng kiểm thử và các sai lệch được sửa.

**Tiêu chí đạt:** không chia sẻ tài khoản chủ; người vận hành và người làm việc có danh tính phân biệt; MFA áp dụng đúng luồng; developer đọc được dữ liệu được cấp nhưng không có quyền ghi/xóa hoặc cấp quyền trái phép; ứng dụng dùng thông tin xác thực tạm thời qua role.

### Câu hỏi tự kiểm tra

1. **Vì sao bật MFA cho tài khoản chủ chưa đủ bảo vệ các developer?** Vì RAM user có cơ chế đăng nhập và chính sách MFA riêng; mỗi user phải được quản lý đúng.
2. **Vì sao cấp `AdministratorAccess` cho `dev-anh` là sai dù user này đã dùng passkey?** Passkey giảm rủi ro chiếm đoạt danh tính, còn `AdministratorAccess` vẫn cho phép hành động quản trị không cần cho việc đọc OSS.
3. **MFA trên console có ngăn sử dụng một AccessKey đã lộ không?** Không. Phải xử lý AccessKey, quyền RAM và chuyển sang thông tin xác thực tạm thời khi phù hợp.
4. **Vì sao policy đọc OSS cho SDK có thể không dùng được trực tiếp trong OSS console?** Console gọi thêm các API hỗ trợ hiển thị bucket; cần phân tích chính xác quyền thiếu.
5. **Mất thiết bị MFA thì có nên tắt toàn bộ MFA cho RAM user không?** Không. Cần theo quy trình xác minh, gỡ thiết bị mất và gắn lại thiết bị hợp lệ, đồng thời giữ yêu cầu MFA.

## 13. Tài liệu tham khảo chính thức

Các đường dẫn dưới đây thuộc Alibaba Cloud Documentation Center; giao diện và tùy chọn có thể thay đổi theo thời điểm và phiên bản console.

1. [Account Center — Configure MFA for your account](https://www.alibabacloud.com/help/en/account/configure-account-mfa): cấu hình MFA và Account Protection cho tài khoản chủ.
2. [Account Center — Create a RAM user as an administrator](https://www.alibabacloud.com/help/en/account/create-ram-user-as-admin): tạo tài khoản quản trị chuyên trách và gắn `AdministratorAccess`.
3. [RAM — Manage RAM user security settings](https://www.alibabacloud.com/help/en/ram/user-guide/manage-security-settings-of-ram-users): chính sách MFA toàn cục, đăng nhập và thiết lập bảo mật RAM.
4. [RAM — Manage RAM user logon settings](https://www.alibabacloud.com/help/en/ram/manage-console-logon-settings-for-a-ram-user-1): mật khẩu, MFA và thiết lập đăng nhập console của RAM user.
5. [RAM — Multi-factor authentication](https://www.alibabacloud.com/help/en/ram/user-guide/what-is-multi-factor-authentication/): các phương thức MFA dành cho RAM user.
6. [RAM — List and read resources in an OSS bucket](https://www.alibabacloud.com/help/en/ram/list-and-read-resources-in-a-bucket): policy OSS cho SDK/CLI và các quyền bổ sung trên console.
7. [RAM — RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview): role và thông tin xác thực tạm thời STS.
8. [ActionTrail — Auditable events of RAM](https://www.alibabacloud.com/help/en/actiontrail/product-overview/auditable-events-of-ram): các sự kiện RAM có thể tra cứu khi kiểm toán.
9. [Account Center — Recover access when virtual MFA is unavailable](https://www.alibabacloud.com/help/en/account/virtual-mfa-not-available-or-ip-mask-restricted-login): quy trình hỗ trợ khôi phục quyền đăng nhập tài khoản chủ.

**Ghi nhớ khi áp dụng:** MFA là rào cản cho việc xác minh danh tính; RAM policy là rào cản cho phạm vi hành động. Bảo vệ tài khoản chủ, quản trị viên và người dùng hằng ngày bằng những danh tính thích hợp là điều kiện đầu tiên để xây dựng hạ tầng Alibaba Cloud an toàn và có khả năng kiểm toán.
