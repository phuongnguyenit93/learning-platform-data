# Thiết lập ngày hết hạn, luân chuyển và thu hồi thông tin xác thực trong Bitbucket Cloud

> **Chương:** Xác thực  
> **Module:** `COLLABORATION_BITBUCKET` — học tổ chức cộng tác trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Pipelines, webhook, runner và bảo mật.  
> **Phạm vi:** Quản lý vòng đời thông tin xác thực dùng cho **Bitbucket Cloud**: API token của tài khoản, access token của repository/project/workspace, khóa SSH và bí mật dùng trong CI/CD. Vị trí menu và chức năng có thể khác theo vai trò, gói dịch vụ hoặc cập nhật giao diện.

Một pipeline dùng token để lấy mã nguồn hôm nay có thể ngừng hoạt động sau khi token hết hạn ngày mai. Ngược lại, một token tồn tại nhiều năm mà không được kiểm kê có thể tiếp tục cấp quyền cho tích hợp đã ngừng sử dụng. Vì vậy, quản lý thông tin xác thực cần đủ ba hành động: **ấn định hạn sử dụng**, **luân chuyển trước khi hết hạn hoặc khi có rủi ro** và **thu hồi khi không còn được phép sử dụng**.

Bài học tập trung vào cách thực hiện an toàn trong môi trường có repository nhóm, pull request và Bitbucket Pipelines. Các ví dụ dùng tên giả định, không yêu cầu tạo hoặc cung cấp token thật.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **expiration**, **rotation** và **revocation**, cũng như nhận biết các loại credential thường dùng trong Bitbucket Cloud.
2. Chọn thời hạn và scope phù hợp khi tạo API token, repository access token hoặc khóa SSH; hiểu chính sách hết hạn cấp workspace.
3. Luân chuyển thông tin xác thực cho Git, REST API và CI/CD theo quy trình có kiểm tra, hạn chế gián đoạn.
4. Thu hồi token/khóa khi nhân viên nghỉ việc, tích hợp ngừng hoạt động hoặc nghi ngờ lộ bí mật.
5. Kiểm tra lại quyền và hoạt động Git/API sau khi thay credential mà không in hoặc đưa secret vào lịch sử lệnh, commit hay log.
6. Lập bảng theo dõi owner, nơi lưu, phạm vi quyền, thời hạn, hệ thống phụ thuộc và bằng chứng thu hồi.

**Điều kiện thực hành:** Có tài khoản Bitbucket Cloud và quyền xem repository thử nghiệm. Thao tác tạo, rotate hoặc revoke credential thật yêu cầu chủ sở hữu hoặc quyền quản trị tương ứng; bài tập có thể thực hiện với token/khóa dành riêng cho môi trường thử nghiệm.

## 2. Ba khái niệm quan trọng trong vòng đời credential

| Khái niệm | Ý nghĩa | Khi nào xảy ra | Hệ quả mong muốn |
| --- | --- | --- | --- |
| **Expiration — hết hạn** | Credential vượt quá thời điểm được phép sử dụng | Đến ngày hết hạn đã cấu hình | Yêu cầu xác thực mới bằng credential còn hiệu lực |
| **Rotation — luân chuyển** | Thay bí mật/khóa cũ bằng bí mật/khóa mới | Theo lịch, trước hạn hoặc sau thay đổi quyền | Ứng dụng chuyển sang credential mới mà vẫn thực hiện nhiệm vụ |
| **Revocation — thu hồi** | Chủ sở hữu hoặc quản trị viên chủ động vô hiệu hóa credential | Tích hợp không còn cần, mất thiết bị, nghi lộ secret | Credential cũ không còn được chấp nhận |

**Hết hạn không tương đương thu hồi:** token còn hai tháng mới hết hạn nhưng đã lộ cần được **thu hồi ngay**; không đợi đến ngày hết hạn. **Luân chuyển cũng không tự có nghĩa mọi bản sao token cũ đã bị thu hồi** nếu bạn tạo hai credential song song và chưa xóa credential cũ.

### 2.1. Trạng thái nghiệp vụ thường dùng

```mermaid
flowchart TD
    A[Đề xuất cấp credential] --> B[Tạo với scope và hạn dùng]
    B --> C[Hoạt động và được theo dõi]
    C --> D{Cần thay hoặc ngừng?}
    D -->|Sắp hết hạn / đổi hệ thống| E[Chuẩn bị credential mới]
    E --> F[Cập nhật nơi sử dụng và kiểm tra]
    F --> G[Thu hồi hoặc để credential cũ hết hạn theo kế hoạch]
    D -->|Ngừng sử dụng| G
    D -->|Nghi rò rỉ| H[Thu hồi khẩn và xử lý sự cố]
    G --> I[Xác nhận credential cũ không còn hoạt động]
    H --> I
```

Với sự cố lộ bí mật, ưu tiên **chặn truy cập không được phép** trước mục tiêu duy trì hoạt động liên tục. Khi luân chuyển theo lịch và không có dấu hiệu lộ secret, có thể chuẩn bị credential mới, chuyển hệ thống phụ thuộc và thu hồi credential cũ theo kế hoạch đã được phép.

## 3. Chọn đúng loại thông tin xác thực

Bitbucket Cloud hỗ trợ nhiều cách xác thực, nhưng cơ chế hết hạn và cách thu hồi **không giống nhau**.

| Loại credential | Gắn với | Mục đích tiêu biểu | Hạn dùng / cách thay |
| --- | --- | --- | --- |
| **Atlassian API token với scopes** | Tài khoản người dùng; có thể giới hạn phạm vi Bitbucket workspace | Git qua HTTPS, Bitbucket REST API, tích hợp được phép dùng danh tính người dùng | Chọn expiry khi tạo; thay token mới và revoke token cũ trong quản lý tài khoản |
| **Repository access token** | Một repository | Automation cần clone/push/API trên một kho mã | Có expiry; hỗ trợ **Rotate** hoặc revoke trong Repository settings |
| **Project access token** | Một project và repository thuộc project | Automation phục vụ một nhóm repo | Có expiry và Rotate/revoke; **tính năng Premium** |
| **Workspace access token** | Workspace và tài nguyên trong phạm vi của nó | Tích hợp cần phạm vi rộng hơn project | Có expiry và Rotate/revoke; **tính năng Premium** |
| **SSH key cá nhân** | Tài khoản người dùng | Git qua SSH từ máy phát triển | Có thể chọn ngày hết hạn khi thêm key; tạo keypair mới, thay public key và xóa key cũ |
| **Repository access key / deploy key** | Repository được cấp quyền truy cập | Hệ thống chỉ cần clone/pull repo qua SSH | Kiểm tra loại key, quyền và khả năng đặt expiry; luân chuyển bằng keypair mới và gỡ key cũ |
| **Pipeline SSH key / secret của dịch vụ ngoài** | Repository/runner hoặc hệ thống bên ngoài | Checkout repo khác, đăng nhập cloud/registry khi deploy | Theo cơ chế của nơi phát hành secret; thay giá trị cấu hình và thu hồi tại hệ thống phát hành |

**Không gộp tất cả thành “mật khẩu Bitbucket”.** API token cá nhân theo quyền tài khoản và scopes; access token ở repo/project/workspace có phạm vi tài nguyên cụ thể; SSH key xác thực bằng cặp khóa công khai/bí mật.

**Lưu ý thời điểm:** Atlassian ngừng cho tạo app password mới từ **09/09/2025** và đã vô hiệu hóa app password hiện có từ **09/06/2026**. Với Bitbucket Cloud hiện nay, hãy dùng **API token có scopes** hoặc cơ chế được hỗ trợ thay cho hướng dẫn cũ yêu cầu tạo app password. Việc này không ảnh hưởng nhu cầu sử dụng SSH key hợp lệ. Xem tài liệu [Revoke an App password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/) và [API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens).

### 3.1. Chọn phạm vi quyền nhỏ nhất

Ví dụ nhóm có ba hệ thống:

- **Developer laptop:** người dùng làm Git qua SSH hoặc API token theo quyền tài khoản.
- **Jenkins chỉ đọc `payment-api`:** nên dùng quyền đọc giới hạn vào đúng repository thay vì một token quản trị workspace.
- **Release automation đẩy tag của một project:** cần quyền ghi phù hợp, nhưng phải xét branch/tag restrictions và chỉ dùng project token khi phạm vi thực sự cần đến nhiều repo và gói dịch vụ hỗ trợ.

Với **API token có scopes** dùng Git, tài liệu Atlassian nêu scope `read:repository:bitbucket` để clone; để clone và push cần cả `read:repository:bitbucket` và `write:repository:bitbucket`. Scope không ghi đè quyền mà tài khoản/branch restrictions đã có. API token không dùng để đăng nhập giao diện Bitbucket Cloud. Xem [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/).

## 4. Kiểm kê credential trước khi đặt lịch

Không thể luân chuyển an toàn một token nếu không biết ứng dụng nào đang dùng. Hãy lập danh mục **metadata**, tránh ghi bí mật vào bảng.

| Thuộc tính | Ví dụ giả định | Lý do cần |
| --- | --- | --- |
| Tên/ID nhận diện | `jenkins-payment-read` | Tìm đúng credential, tránh xóa nhầm |
| Loại/phạm vi | `Repository access token` / `payment-api` | Xác định giới hạn tác động |
| Chủ sở hữu | `platform-ci-team` | Có người chịu trách nhiệm luân chuyển |
| Tác vụ được phép | `Clone repo cho Jenkins` | Chọn scope tối thiểu |
| Nơi dùng | Jenkins credential `bb-payment-read` | Biết vị trí cần thay |
| Nơi quản lý secret | Vault hoặc kho credential của CI | Không lưu giá trị vào manifest |
| Ngày tạo / ngày hết hạn | `2027-01-10` / `2027-04-10` | Lên lịch |
| Thời điểm nhắc thay | `2027-03-27` | Có thời gian thử nghiệm |
| Hậu quả nếu hết hạn | `Build không checkout được` | Xác định mức ưu tiên |
| Bằng chứng kiểm tra | Run CI / kết quả đọc repo | Xác thực sau thay |
| Trạng thái | `ACTIVE`, `ROTATING`, `REVOKED` | Theo dõi vòng đời |

Những ngày trên chỉ là ví dụ. Dùng múi giờ và định dạng ngày thống nhất trong hệ thống quản trị; khi UI chỉ hiển thị ngày, kiểm tra chính xác thời điểm token hết hiệu lực nếu workflow nhạy cảm với thời gian.

**Danh mục tuyệt đối không chứa:** plaintext token, private SSH key, mật khẩu tài khoản, file `.env` có secret hoặc URL HTTPS có token trong query/userinfo.

### 4.1. Tìm nguồn phụ thuộc

Kiểm tra đồng thời:

1. **Bitbucket account settings:** API tokens và SSH keys cá nhân.
2. **Repository / Project / Workspace settings → Access tokens:** credential dành riêng cho tài nguyên.
3. **Repository settings → Pipelines:** repository variables, deployment variables, SSH keys.
4. **Workspace settings → Pipelines:** workspace variables; nếu credential dùng chung thì phạm vi tác động lớn.
5. **Hệ thống ngoài Bitbucket:** Git credential manager, Jenkins, GitOps, GitHub Actions, runner tự quản, secret manager, webhook receiver, cron jobs.
6. **Service catalog và tài liệu vận hành:** tên owner, tình trạng sử dụng, lịch thay khóa.

Đừng chỉ tìm trong `bitbucket-pipelines.yml`: file YAML có thể **tham chiếu tên biến** nhưng bí mật nằm ở giao diện Bitbucket hoặc secret manager. Ngược lại, một key đã bị gỡ khỏi Bitbucket vẫn có thể tồn tại trong CI, máy tính và backup; thu hồi phía cấp quyền là bước bắt buộc.

## 5. Thiết lập ngày hết hạn: nguyên tắc và thời điểm

Chọn expiry dựa trên thời gian sử dụng thực tế, mức độ ảnh hưởng nếu lộ và mức tự động hóa thay credential.

### 5.1. Quy tắc ra quyết định

- Chọn **hạn ngắn có thể vận hành** cho token có quyền cao hoặc dùng ngắn hạn.
- Luôn gắn credential với **một tác vụ/một ứng dụng** rõ ràng, tránh một token dùng chung cho nhiều hệ thống không thể thay đồng thời.
- Tạo **lịch nhắc trước hạn** và người backup khi owner vắng mặt.
- Xác định **phương án hồi phục** trước khi đặt hạn quá ngắn khiến hệ thống phải dừng.
- Dù nền tảng cho phép **No expiry**, vẫn cân nhắc đặt hạn hoặc quy trình rà soát định kỳ. Không có ngày hết hạn không đồng nghĩa credential an toàn mãi mãi.
- Quyền và scopes cần xem lại **khi thay đổi công việc, chủ sở hữu hoặc tích hợp**, kể cả khi token chưa tới hạn.

### 5.2. Ví dụ chính sách nội bộ (không phải giá trị bắt buộc của Bitbucket)

| Loại/tình huống | Hạn ví dụ | Nhắc thay | Hành động khi đến hạn |
| --- | --- | --- | --- |
| API token thử nghiệm ngắn hạn | 7–30 ngày | Trước 3–7 ngày | Revoke khi kết thúc thử nghiệm |
| Token CI chỉ đọc | 90 ngày | Trước 14 và 7 ngày | Tạo/rotate, kiểm tra checkout |
| Token deploy có quyền ghi | 30–90 ngày | Trước 14 ngày, kiểm tra sớm | Thay theo cửa sổ release |
| SSH key của máy phát triển | 180–365 ngày | Trước 30 ngày | Tạo keypair mới, đổi public key |
| Credential cho sự cố tạm thời | Vài giờ/ngày | Theo ca trực | Thu hồi ngay khi xong |

Bảng là **đề xuất quy trình**. Đội phải điều chỉnh theo yêu cầu bảo mật, khả năng tự động hóa và chính sách công ty.

### 5.3. Thiết lập yêu cầu expiry cho access token ở cấp workspace

Bitbucket Cloud cho phép **workspace admin** thiết lập số ngày tối đa mà **access token** của workspace và các project/repository bên trong được phép sử dụng:

1. Mở đúng **Workspace**.
2. Chọn **Settings → Workspace settings**.
3. Trong **Security**, vào **Access tokens**.
4. Tìm **Access token expiry date range**.
5. Chọn khoảng ngày phù hợp; mặc định tài liệu hiện hành nêu **365 ngày**, và có thể có tùy chọn **No expiry**.
6. Chọn **Save**, sau đó thử tạo token ở repository thử nghiệm để xác nhận chính sách.

Chính sách này áp dụng cho **access token tạo trong workspace**, không nên mặc nhiên coi nó đang quản lý expiry của mọi **API token cá nhân** hay SSH key. Nếu policy yêu cầu expiry, giao diện tạo repository/project/workspace access token sẽ không cho chọn `No expiry`. Tham khảo [Require access token expiry](https://support.atlassian.com/bitbucket-cloud/docs/require-access-token-expiry/).

## 6. Tạo API token cá nhân với expiry và scopes

Trường hợp: một developer cần dùng Git HTTPS hoặc một công cụ API bằng danh tính cá nhân.

### 6.1. Các bước trên Atlassian Account

1. Mở avatar tài khoản ở Bitbucket Cloud → **Account settings**.
2. Tại trang Atlassian Account, chọn **Security**.
3. Mở **Create and manage API tokens**.
4. Chọn **Create API token with scopes**.
5. Nhập tên theo tác vụ, ví dụ `git-cli-work-laptop`, và **expiry date**.
6. Chọn ứng dụng **Bitbucket**.
7. Chọn đúng **scopes**. Với clone Git chỉ cần quyền đọc phù hợp; push cần scope đọc + ghi và quyền repository tương ứng.
8. Xem lại thông tin, chọn **Create token**.
9. Sao chép secret **một lần** vào credential manager hoặc kho bí mật được duyệt; giao diện không cho xem lại sau đó.
10. Ghi metadata (owner, phạm vi, expiry, nơi dùng) vào danh mục credential mà **không lưu giá trị token**.

Nếu có tùy chọn giới hạn workspace thì ưu tiên giới hạn vào workspace cần thiết. API token dùng Git HTTPS phải được dùng theo hướng dẫn của Atlassian cho luồng Git; **không đặt token vào Clone URL rồi commit URL đó vào README**.

### 6.2. Kiểm tra xác thực mà không làm lộ token

Ví dụ kiểm tra khả năng đọc repository bằng URL HTTPS:

```bash
# URL không chứa token; Git/credential manager sẽ hỏi thông tin khi cần.
git ls-remote https://bitbucket.org/commerce-team/payment-api.git HEAD
```

Nếu dùng API token, thiết lập Git credential manager được tổ chức hỗ trợ hoặc nhập theo lời nhắc tương tác. Tài liệu Atlassian yêu cầu **Bitbucket username đúng chữ hoa/thường** khi dùng API token cho lệnh Git; với REST API, xem yêu cầu tên đăng nhập của cách xác thực tương ứng. Không giả định Git và REST luôn sử dụng cùng tên đăng nhập.

**Không dùng mẫu lệnh như:**

```text
https://USERNAME:REAL_TOKEN@bitbucket.org/workspace/repo.git
```

Chuỗi này là mẫu **không an toàn**, được đưa ra để nhận biết và tránh sử dụng; nó có thể bị ghi vào lịch sử shell, log hoặc cấu hình remote. Nếu từng dùng, thay token và sửa nơi lưu.

### 6.3. API token bị quên hoặc đã mất giá trị

Không thể yêu cầu Bitbucket hiển thị lại secret của token cũ. Cách đúng là **tạo token mới**, cập nhật nơi dùng, kiểm tra và **revoke token cũ** tại:

**Account settings → Security → Create and manage API tokens → chọn token → Revoke → Confirm**.

Phải đảm bảo đang chọn đúng token: nhiều ứng dụng có thể dùng API token khác nhau của cùng một tài khoản. Tham khảo [Create an API token](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token) và [Revoke an API token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-api-token/).

## 7. Access token của repository, project và workspace

Loại token này thuộc phạm vi tài nguyên Bitbucket Cloud, phù hợp với một số tích hợp máy-máy hơn token gắn với tài khoản cá nhân.

### 7.1. Vị trí tạo và thu hồi

| Token | Trang quản lý | Phạm vi và điều kiện |
| --- | --- | --- |
| **Repository access token** | Mở repo → **… → Settings → Security → Access tokens** | Chỉ repository tương ứng |
| **Project access token** | Mở project → **… → Settings → Security → Access tokens** | Project và các repo thuộc nó; **Premium** |
| **Workspace access token** | Mở workspace → **Settings → Workspace settings → Security → Access tokens** | Phạm vi workspace; **Premium** |

Người có quyền quản trị tương ứng mới có thể tạo/rotate/revoke. Tên menu có thể thay đổi, nhưng hãy kiểm tra **phạm vi được ghi trên trang tạo token** trước khi chọn scopes và expiry.

### 7.2. Tạo repository access token có ngày hết hạn

Ví dụ Jenkins chỉ clone `payment-api`:

1. Mở repository `payment-api` trong đúng workspace.
2. Chọn **… → Settings → Security → Access tokens**.
3. Chọn **Create access token**.
4. Đặt tên rõ ràng, như `jenkins-payment-read`.
5. Ở **Expiry**, chọn **Expires on** và ngày trước hạn tối đa do workspace admin quy định.
6. Chọn **quyền đọc repository** cần thiết; không cấp write hoặc admin chỉ vì đang cấu hình CI.
7. Chọn **Create** và sao chép secret một lần vào kho credential của Jenkins.
8. Chạy một job đọc repository thử nghiệm; ghi bằng chứng mà không ghi secret.

Token không được lấy lại từ giao diện sau khi tạo. Khi cần đổi scope, thường phải tạo token mới đúng quyền thay vì mong tính năng Rotate tự chỉnh scopes.

### 7.3. Tính năng Rotate access token và cửa sổ chuyển tiếp

Bitbucket Cloud cung cấp mục **Rotate** cho repository, project và workspace access token ở các trang quản lý tương ứng. Khi rotate, bạn chọn **expiry mới** và nhận **secret mới**, trong khi **scopes được giữ theo token đang rotate**.

Theo tài liệu hiện hành, khả năng dùng token cũ sau khi rotate được giới hạn:

| Tình trạng token cũ lúc rotate | Token cũ sau khi Rotate |
| --- | --- |
| Đã hết hạn | Vẫn vô hiệu |
| Còn tối đa 30 phút | Chỉ còn dùng được đến thời điểm hết hạn cũ |
| Còn hơn 30 phút | Thời gian còn dùng được được rút xuống khoảng **30 phút** |

**Hệ quả thực tế:** Đừng chọn Rotate rồi dự kiến cập nhật Jenkins, runner và ứng dụng ngoài Bitbucket vào hôm sau. Phải có kế hoạch thay credential **ngay trong khoảng chuyển tiếp ngắn này**. Nếu cần giai đoạn chuyển tiếp dài hơn và gói/quota cho phép, cân nhắc **tạo token thứ hai** với phạm vi đúng, cập nhật hệ thống, xác minh rồi **revoke token cũ**. Đây là hai phương án khác nhau.

Tham khảo [Rotate a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/), [Rotate a project access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-project/) và [Rotate a workspace access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-workspace/).

## 8. Luân chuyển SSH key và những điểm khác token

SSH sử dụng **cặp khóa**:

- **Private key:** chỉ ở thiết bị, runner hoặc kho bí mật được phép; không gửi lên Bitbucket.
- **Public key:** thêm vào tài khoản/repository phù hợp để Bitbucket chấp nhận xác thực.

Không có thao tác biến public key cũ thành key mới mà vẫn giữ nguyên private key. Luân chuyển SSH key là **tạo một cặp khóa mới**, thêm public key mới, kiểm tra trên thiết bị/hệ thống sử dụng, rồi xóa public key cũ và xử lý private key cũ theo chính sách.

### 8.1. Thiết lập expiry cho SSH key cá nhân

Atlassian hỗ trợ trường **Expiry** khi thêm personal SSH key:

1. Mở **Personal Bitbucket settings → Security → SSH keys**.
2. Chọn **Add key**, đặt nhãn nhận diện thiết bị.
3. Dán **public key** (nội dung file `.pub`), không dán private key.
4. Ở **Expiry**, chọn **Expires on** và ngày hết hạn; giao diện cũng có thể cho **No expiry**.
5. Chọn **Add key** và xác minh xác thực SSH từ thiết bị.

Theo tài liệu SSH key cá nhân, khoảng expiry mặc định hiển thị là **365 ngày**. Người dùng nên chọn theo chính sách tổ chức, thay vì mặc nhiên dùng `No expiry`. Tham khảo [Set up personal SSH keys on Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-windows/).

### 8.2. Ví dụ luân chuyển key trên máy phát triển

Trên **máy của chính người sở hữu**, tạo khóa mới vào tên file riêng để giữ key cũ trong lúc thử nghiệm:

```bash
# Tạo một cặp khóa mới; không ghi đè khóa cá nhân đang sử dụng.
ssh-keygen -t ed25519 -C "work-laptop-rotation" -f "$HOME/.ssh/id_ed25519_bitbucket_new"

# Hiển thị public key để đăng ký tại Bitbucket; đây không phải private key.
cat "$HOME/.ssh/id_ed25519_bitbucket_new.pub"

# Kiểm tra đăng nhập bằng đúng private key mới.
ssh -i "$HOME/.ssh/id_ed25519_bitbucket_new" -o IdentitiesOnly=yes -T git@ssh.bitbucket.org
```

Trước bước kiểm tra SSH, hãy thêm **public key mới** vào Bitbucket và xác nhận host key theo quy trình SSH chuẩn của tổ chức. Sau khi kiểm tra thành công, cập nhật `~/.ssh/config` hoặc cấu hình SSH của ứng dụng để dùng khóa mới.

Chỉ xóa **public key cũ** trong Bitbucket và hủy bản private key cũ theo chính sách sau khi đã xác nhận các Git clone/push cần thiết hoạt động bằng key mới. Đừng xóa nhầm key dùng chung cho nhiều máy. Với repository access key và Pipeline SSH key, quy trình và tùy chọn expiry có thể khác personal SSH key; cần kiểm tra đúng trang thiết lập và hệ thống phát hành.

### 8.3. Key của máy chạy CI/CD

Không dùng **private SSH key cá nhân của developer** làm key chung cho một runner. Hãy tạo khóa riêng cho từng automation, quyền tối thiểu, ghi owner và lịch thay. Khi runner bị thay hoặc nghỉ hoạt động, gỡ public key tại nơi cho phép truy cập và vô hiệu hóa secret ở môi trường runner.

## 9. Quy trình luân chuyển không làm gián đoạn CI/CD

Tình huống: Jenkins `payment-build` dùng repository access token để clone `commerce-team/payment-api`. Token sắp hết hạn, nhưng branch protection và các PR cần CI hoạt động liên tục.

### 9.1. Phương án tạo credential mới rồi thu hồi cũ

Đây là phương án nên cân nhắc nếu cần kiểm tra nhiều hệ thống và được phép có **hai token cùng tồn tại tạm thời**.

1. **Kiểm kê:** xác định `payment-build`, nơi lưu token, quyền Read và ngày hết hạn. Xác nhận không có service nào khác đang dùng chung token.
2. **Tạo token mới:** cùng repository, scope đủ dùng, expiry phù hợp; ghi metadata không chứa secret.
3. **Cập nhật secret store:** thêm giá trị mới vào Jenkins credential hoặc secret manager. Không gửi token qua chat/email.
4. **Kiểm tra đường chạy mới:** chạy job thử với credential mới; xác minh Git checkout và các lệnh API cần dùng.
5. **Chuyển chính thức:** thay tham chiếu của job production; xác minh ít nhất một run của luồng quan trọng đã thành công.
6. **Revoke token cũ:** vào Bitbucket **Repository settings → Security → Access tokens** và thu hồi đúng token cũ.
7. **Xác minh hậu kiểm:** kiểm tra credential mới còn hoạt động, credential cũ bị từ chối trong một phiên xác thực riêng, không có job còn trỏ tới secret cũ.
8. **Cập nhật manifest:** ngày luân chuyển, hạn mới, owner, bằng chứng kiểm tra và trạng thái `REVOKED` của credential cũ.

**Lưu ý:** Tạo token mới **không có nghĩa Bitbucket tự vô hiệu hóa token cũ**. Phải thực hiện thu hồi riêng.

### 9.2. Phương án dùng nút Rotate

Nếu nhóm chọn nút **Rotate** của access token:

1. Liệt kê mọi nơi sử dụng trước; chuẩn bị quyền cập nhật secret và chạy job kiểm tra.
2. Chọn **Rotate** trong Access tokens và chọn expiry mới.
3. Ghi secret mới ngay vào secret manager/Jenkins.
4. Chuyển các consumer và chạy kiểm tra trong **khoảng chuyển tiếp tối đa khoảng 30 phút**.
5. Xác nhận các consumer đã dùng token mới; nếu sự cố xảy ra sau khi token cũ đã hết hiệu lực, cần xử lý bằng secret mới hoặc phát hành một token thay thế, không dựa vào rollback bằng token cũ.
6. Ghi hoàn tất và bằng chứng; nếu token vẫn bị nghi lộ, xử lý theo playbook thu hồi khẩn thay vì chờ lịch.

### 9.3. Ví dụ Bitbucket Pipelines dùng secured variable

Trong một repository, Pipeline có thể tham chiếu token qua **Repository variables**, **Deployment variables** hoặc **Workspace variables**. Ví dụ:

```yaml
# bitbucket-pipelines.yml minh họa cách tham chiếu tên biến.
# BB_REPO_TOKEN phải được tạo tại Settings và đánh dấu Secured.
image: alpine:3.20

pipelines:
  custom:
    credential-check:
      - step:
          name: Check configured credential
          script:
            - test -n "${BB_REPO_TOKEN:-}"
            - echo "Credential variable is configured"
```

**Giới hạn của ví dụ:** Step trên chỉ kiểm tra **biến có giá trị**, chưa kiểm tra token có được Bitbucket chấp nhận hoặc có scope cần thiết. Để kiểm tra thực sự, job cần gọi Git/API đến tài nguyên thử nghiệm qua cơ chế xác thực được duyệt và phải ngăn xuất bí mật ra log; không đưa token vào URL hoặc `echo`.

Khi luân chuyển, cập nhật đúng biến được cấp cho job. Một biến cùng tên có thể tồn tại ở nhiều cấp; thứ tự ưu tiên trong Pipelines là **Pipeline > Deployment > Repository > Workspace**. Nếu bạn thay `Workspace variable` nhưng step đang dùng `Deployment variable` cùng tên, job vẫn có thể lấy giá trị cũ.

**Secured variables** giúp che giá trị trên giao diện/log, nhưng không phải biện pháp ngăn mọi hình thức lộ bí mật. Script hoặc người có quyền chạy/sửa pipeline có thể cố ý gửi dữ liệu ra ngoài; đừng in token, ghi token vào artifact hoặc bật shell tracing khi xử lý secret. Tham khảo [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/).

## 10. Thu hồi credential: quy trình bình thường và khẩn cấp

### 10.1. Thu hồi có kế hoạch

Ví dụ: ứng dụng tích hợp không còn sử dụng, developer chuyển thiết bị, job Jenkins bị thay thế.

1. Xác nhận đúng credential, owner và các consumer phụ thuộc.
2. Nếu consumer còn cần chức năng, chuyển sang credential mới và kiểm tra trước.
3. Ở đúng trang quản lý, chọn **Revoke** cho token hoặc **Remove/Delete** public SSH key.
4. Kiểm tra xác thực lại bằng credential cũ qua kết nối mới; phải không còn truy cập được.
5. Thu hồi/loại bỏ bản sao secret còn trong Jenkins, runner, vault path, Git credential manager hoặc máy cũ.
6. Cập nhật manifest và các ticket vận hành; tránh giữ quyền dư thừa.

| Loại | Vị trí thu hồi thường dùng | Sau thu hồi |
| --- | --- | --- |
| API token cá nhân | Atlassian Account → Security → Create and manage API tokens → Revoke | Ứng dụng dùng token đó mất quyền API/Git HTTPS |
| Repository access token | Repository settings → Security → Access tokens → Revoke | Ứng dụng dùng token mất quyền repository |
| Project access token | Project settings → Security → Access tokens → Revoke | Ứng dụng dùng token mất quyền trong project |
| Workspace access token | Workspace settings → Security → Access tokens → Revoke | Ứng dụng dùng token mất quyền trong workspace |
| Personal SSH key | Personal Bitbucket settings → Security → SSH keys → Remove/Delete | Thiết bị dùng key đó không còn xác thực bằng public key bị gỡ |
| Pipeline key / external secret | Nơi phát hành credential + cấu hình Pipelines/runner | Không còn quyền ở hệ thống đích, nếu đã thu hồi tại nơi cấp |

Không dùng việc **xóa biến trong Pipelines** như bằng chứng rằng token đã được thu hồi tại Bitbucket hoặc cloud provider. Xóa biến chỉ xóa nơi lưu/tham chiếu đó; token vẫn có thể hợp lệ ở nơi phát hành.

### 10.2. Khi nghi ngờ token hoặc private key bị lộ

Trong sự cố, thứ tự khác với rotation theo lịch:

1. **Xác định phạm vi:** token/key nào, scopes, repo/project/workspace nào và hệ thống nào có thể bị truy cập.
2. **Revoke hoặc disable ngay** credential bị nghi lộ tại nơi cấp; không chờ consumer chuyển xong khi có nguy cơ bị lợi dụng.
3. **Cấp credential thay thế** từ môi trường đáng tin cậy, quyền tối thiểu, expiry phù hợp.
4. **Kiểm tra dấu vết:** thao tác Git/PR, thay đổi cấu hình repo, webhook, variables, Pipeline runs và log truy cập từ các hệ thống liên quan theo khả năng audit hiện có.
5. **Xử lý hệ quả:** nếu secret từng được commit, cần đánh giá lịch sử Git và mức độ rò rỉ; thu hồi là bước đầu, không coi xóa dòng chứa secret là đủ.
6. **Khôi phục vận hành:** cập nhật các consumer được phép; xác nhận credential mới hoạt động và credential cũ đã vô hiệu.
7. **Ghi nhận sự cố:** thời gian, người xử lý, tài nguyên bị ảnh hưởng, bằng chứng và biện pháp phòng lặp lại theo quy trình tổ chức.

**Phân biệt:** Revoke token có tác dụng đối với **lần xác thực/tác vụ sử dụng credential đó về sau**; nó không tự xóa các commit đã push, artifact đã phát hành hoặc dữ liệu đã bị đọc trước khi thu hồi.

### 10.3. Khi thành viên rời nhóm

Offboarding cần nhiều lớp:

- Thu hồi **API token cá nhân và SSH key cá nhân** theo quyền/quy trình tài khoản.
- Gỡ quyền người dùng khỏi workspace/project/repository theo chính sách.
- Luân chuyển **shared token**, deploy key hoặc credential dùng chung nếu người đó từng có quyền biết hoặc xuất chúng.
- Kiểm tra quyền của bot/service account để tránh xóa nhầm các tích hợp hợp pháp.
- Rà soát access token còn hoạt động nhưng không có owner; giao người mới chịu trách nhiệm hoặc thu hồi.

Không dựa vào giả định “xóa thành viên khỏi workspace là đủ” để xử lý mọi secret đã được sao chép trước đó.

## 11. Kiểm chứng sau rotation/revocation và vận hành theo lịch

Một thay đổi credential chỉ được xem là hoàn thành khi có **bằng chứng rõ ràng**.

| Phép thử | Trạng thái kỳ vọng | Bằng chứng nên lưu |
| --- | --- | --- |
| Git clone/`ls-remote` bằng credential mới | Thành công | Exit code/commit SHA, không chứa token |
| Git hoặc API bằng credential cũ trong phiên mới | Bị từ chối sau revoke/hết hạn | HTTP 401/403 hoặc lỗi xác thực phù hợp |
| Pipeline dùng token mới | Job kiểm tra thành công | Link build/run, kết quả test |
| Webhook/deployment liên quan | Không gián đoạn ngoài kế hoạch | Health check hoặc run triển khai |
| Scopes của credential mới | Đủ dùng, không vượt nhu cầu | Danh sách scopes đã phê duyệt |
| Secret store/runner | Không còn tham chiếu credential cũ | Ticket và kiểm tra cấu hình |
| Danh mục credential | Owner, expiry, trạng thái, ngày xử lý cập nhật | Bản ghi quản trị |

**Tránh kết luận sai:** `git ls-remote` thành công sau khi thu hồi token cũ có thể do Git đang dùng **SSH key hoặc credential được cache khác**. Muốn kiểm chứng token cũ bị từ chối, thử trong một phiên xác thực **tách biệt và được kiểm soát**, tránh làm hỏng máy/CI đang sử dụng. Đừng in credential vào log để “xem đang dùng token nào”.

### 11.1. Lịch nhắc và báo cáo định kỳ

Mỗi tuần/tháng, hoặc theo mức độ rủi ro của nhóm, rà soát:

- Credential sắp hết hạn trong 30/14/7 ngày (ví dụ ngưỡng nội bộ).
- Token/khóa không có owner hoặc chưa xác định được nơi dùng.
- Credential quyền cao, expiry quá dài hoặc `No expiry`.
- Credential của người đã đổi nhóm/nghỉ việc.
- Rotation trước đó chưa có bằng chứng revoke token cũ.
- CI/Pipelines và runner còn tham chiếu tên biến hoặc credential đã ngừng dùng.

Lịch nhắc **không thay thế** bước thu hồi. Một alert chỉ nói “sắp hết hạn”, cần owner chịu trách nhiệm phát hành mới, kiểm thử và kết thúc vòng đời cũ.

### 11.2. Mẫu manifest không chứa secret

```yaml
credential_id: jenkins-payment-read
type: repository_access_token
scope_resource: commerce-team/payment-api
permissions:
  - repository_read
owner: platform-ci-team
consumer:
  - jenkins-payment-build
secret_location: managed-ci-credential-store
created_on: 2027-01-10
expires_on: 2027-04-10
rotation_due_on: 2027-03-27
status: ACTIVE
last_verified: 2027-02-05
```

Đây là mẫu **minh họa để học**, không phải tệp YAML metadata của chương. Giá trị trong manifest không cấp quyền truy cập; `secret_location` chỉ mô tả **vị trí quản lý** chứ không chứa bí mật hoặc URL có credential.

## 12. Các lỗi thường gặp và cách xác định nguyên nhân

| Hiện tượng | Nguyên nhân có thể | Kiểm tra phù hợp |
| --- | --- | --- |
| API token dùng Git HTTPS bị 401 | Token hết hạn/thu hồi, username sai hoặc scopes chưa đủ | Kiểm tra expiry, Bitbucket username và scopes |
| API token clone được nhưng không push | Thiếu write scope, Write permission hoặc branch restriction | Xem scopes, quyền repo và nhánh đích |
| Sau Rotate, Jenkins ngừng chạy trong vòng 30 phút | Chưa cập nhật secret mới trước khi token cũ hết hiệu lực | Cập nhật secret mới, chạy test; không dựa vào token cũ |
| Đã thay Workspace variable nhưng job vẫn dùng giá trị cũ | Có Deployment/Repository variable cùng tên | Kiểm tra thứ tự override và job thực tế |
| SSH mới đăng nhập thất bại | Chưa đăng ký public key, đang dùng private key khác hoặc host key bị sai | Kiểm tra keypair, `ssh -i ... -T`, agent/config |
| Repo access token bị revoke nhưng build vẫn thành công | Build dùng credential khác hoặc cache | Xác nhận credential thực, thử riêng token cũ |
| Không có mục Project/Workspace access token | Chưa đủ quyền hoặc gói không hỗ trợ | Kiểm tra quyền admin và điều kiện Premium |
| Không có tùy chọn `No expiry` khi tạo token | Workspace admin bắt buộc đặt thời hạn | Xem Access token expiry date range |
| Không nhìn lại được secret của token đã tạo | Token chỉ hiển thị một lần theo thiết kế | Tạo/rotate token mới, cập nhật consumer |
| Token xuất hiện trong log/artifact | Script in biến hoặc ghi dữ liệu ra file | Thu hồi khẩn, điều tra log/artifact và sửa script |
| Sau offboarding, một bot vẫn có thể clone repo | Bot dùng token/SSH key riêng hoặc quyền khác | Rà soát bot, service account, shared secret |

Không khắc phục bằng cách cấp Admin toàn workspace hoặc tắt branch restrictions. Xác định đúng nguồn lỗi xác thực/quyền trước khi chỉnh scope hoặc chính sách.

## 13. Tình huống thực tế: luân chuyển token cho Jenkins trước phát hành

Đội Payment chuẩn bị phát hành `payment-api` vào cuối tháng. Jenkins dùng repository access token `jenkins-payment-read`; token hết hạn sau 10 ngày và build cần quyền clone repository.

**Giả định kiểm kê ban đầu:**

```text
Repository: commerce-team/payment-api
Token: jenkins-payment-read (giá trị secret không được ghi)
Loại: Repository access token
Quyền: Read repository
Owner: Platform CI
Consumer: Jenkins payment-build
Hết hạn: còn 10 ngày
Nguy cơ: không checkout được mã, PR bị thiếu build status
```

### Phương án có thời gian chuyển tiếp

1. Owner chọn thời điểm không có release đang diễn ra.
2. Tạo **token thứ hai** chỉ Read với expiry theo chính sách; giữ token cũ hoạt động tạm thời.
3. Cập nhật Jenkins credential và chạy build trên nhánh thử nghiệm.
4. Xác nhận Jenkins hiển thị build status cho PR thử, không lộ credential trong log.
5. Chuyển job chính sang token mới và chạy kiểm tra trên nhánh cần phát hành.
6. Revoke **token cũ** và xác minh token cũ bị từ chối trong phiên tách biệt.
7. Cập nhật manifest, log thay đổi và lịch expiry mới.

Nếu đội chọn **Rotate** ngay trên token cũ, cần bố trí việc cập nhật Jenkins trong **cửa sổ tối đa khoảng 30 phút** và có người theo dõi sự cố. Không lên kế hoạch “Rotate hôm nay, sửa CI ngày mai”.

### Kết luận từ tình huống

Kết quả đạt khi **CI vẫn chạy bằng token mới** và **token cũ không còn truy cập được**, đồng thời ngày hết hạn mới và người chịu trách nhiệm đã được ghi nhận. Chỉ “đã tạo token mới” chưa đủ để hoàn thành rotation.

## 14. Thực hành và tự đánh giá

### Thực hành A — Xác định chính sách hết hạn

Trên workspace/repository thực hành mà bạn được phép đọc:

1. Xác định các loại credential đang được sử dụng theo **tên và phạm vi**, không xem hoặc sao chép secret.
2. Nếu có quyền workspace admin, tìm trang **Access token expiry date range**, ghi nhận chính sách. Nếu không có quyền, ghi `UNKNOWN`.
3. Chọn một automation giả định và đề xuất scope, expiry, owner, nơi lưu và ngày nhắc thay.
4. Giải thích vì sao không nên dùng token cá nhân có quyền rộng cho job chỉ cần clone một repository.

### Thực hành B — Luân chuyển credential thử nghiệm

Trong môi trường **thử nghiệm**:

1. Tạo repository access token chỉ đọc với expiry ngắn phù hợp quy định; sao chép secret một lần vào credential manager.
2. Kiểm tra đọc repo bằng một client có quyền tương ứng.
3. Tạo token thứ hai hoặc dùng Rotate theo kế hoạch thử nghiệm; chuyển client dùng token mới.
4. Chạy phép thử với token mới; xác nhận thành công.
5. Revoke token cũ, thử xác thực cũ trong phiên riêng; xác nhận bị từ chối.
6. Ghi bằng chứng chỉ gồm thời gian, credential ID, kết quả và người thực hiện.

Không đưa token thật vào tài liệu nộp bài, README, ảnh chụp màn hình hoặc log. Không thực hành revoke trên credential sản xuất.

### Câu hỏi tự kiểm tra

1. Khác biệt giữa expiration, rotation và revocation là gì?
2. Vì sao không nên đợi hết hạn mới thu hồi token bị nghi lộ?
3. Tính năng **Rotate** của repository access token cho token cũ tiếp tục dùng trong bao lâu?
4. Một **API token cá nhân** và **repository access token** khác nhau ở chủ sở hữu/phạm vi nào?
5. Cấu hình `No expiry` có thể bị chính sách nào chặn khi tạo access token?
6. Vì sao thay Workspace variable chưa chắc thay được token job đang dùng?
7. Cần kiểm tra điều gì trước khi xóa public SSH key cũ?
8. Vì sao một job thành công không tự chứng minh credential cũ đã bị thu hồi?
9. Những dữ liệu nào nên có trong manifest, và dữ liệu nào tuyệt đối không lưu?
10. Nếu token chỉ Read không push được, có nên cấp Workspace Admin để khắc phục không?

**Tiêu chí đạt:** Người học chọn được loại credential và expiry phù hợp, mô tả quy trình thay có kiểm tra, xác minh revoke bằng một phiên xác thực riêng và biết xử lý trường hợp nghi lộ secret.

## 15. Tài liệu tham khảo chính thức

Tài liệu chính thức dành cho **Bitbucket Cloud**, được kiểm tra theo giao diện/tính năng công bố đến tháng **12/2026**:

- [API tokens](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens)
- [Create an API token](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token)
- [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/)
- [Revoke an API token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-api-token/)
- [Revoke an App password — mốc ngừng app passwords](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/)
- [Access tokens](https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/)
- [Create a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-access-token/)
- [Rotate a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-repository/)
- [Revoke a repository access token](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-repository-access-token/)
- [Rotate a project access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-project/)
- [Rotate a workspace access token](https://support.atlassian.com/bitbucket-cloud/docs/rotate-an-access-token-for-a-workspace/)
- [Require access token expiry](https://support.atlassian.com/bitbucket-cloud/docs/require-access-token-expiry/)
- [Set up personal SSH keys on Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-windows/)
- [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Recommended practices for secrets in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/kb/recommended-practices-for-managing-secret-data-in-bitbucket-pipelines/)

Tính năng, phạm vi gói và giao diện có thể thay đổi. Khi thiết lập chính sách xác thực cho repository sản xuất, đối chiếu tài liệu Atlassian cập nhật và yêu cầu bảo mật của tổ chức.
