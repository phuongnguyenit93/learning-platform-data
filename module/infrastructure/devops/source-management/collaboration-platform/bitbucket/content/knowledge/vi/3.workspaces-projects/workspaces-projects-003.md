# Tạo project, đặt khóa định danh và mô tả phạm vi

> **Module:** `COLLABORATION_BITBUCKET`  
> **Chương:** Workspace và project  
> **Nền tảng minh họa:** Bitbucket **Cloud**. Tên nút và vị trí menu có thể thay đổi theo giao diện hoặc theo cách quản trị workspace. Bitbucket Data Center có cách tổ chức và quản trị khác.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích vị trí và mục đích của **project** trong cấu trúc workspace → project → repository Git của Bitbucket.
2. Tạo một project trong đúng workspace bằng giao diện Bitbucket Cloud.
3. Đặt **Name**, **Key**, **Description** và **Privacy** sao cho dễ tìm kiếm, dễ quản trị và phù hợp nhóm làm việc.
4. Phân định repository nào nên thuộc project, ai chịu trách nhiệm, nội dung nào nằm ngoài phạm vi.
5. Kiểm tra project sau khi tạo, biết cách chỉnh sửa metadata và nhận diện các lỗi thường gặp.

## 1. Project trong Bitbucket dùng để làm gì?

Một công ty có thể duy trì nhiều repository Git: dịch vụ backend, giao diện frontend, thư viện chung, cấu hình hạ tầng và công cụ tự động triển khai. Nếu đặt tất cả vào một danh sách không có cấu trúc, nhóm sẽ khó tìm mã, phân quyền nhất quán và biết ai sở hữu từng phần.

**Project** trong Bitbucket Cloud là đơn vị **nhóm các repository có liên quan** trong **một workspace**. Project giúp nhóm đặt tên cho một miền công việc và là nơi áp dụng một số cấu hình quản trị chung, chẳng hạn project permissions, default reviewers, branch restrictions và merge strategy nếu tổ chức sử dụng.

```mermaid
flowchart TB
  W["Workspace: acme-engineering"]
  P1["Project: Nền tảng DevOps (DEVOPS)"]
  P2["Project: Dịch vụ Thanh toán (PAY)"]
  R1["Repository: ci-templates"]
  R2["Repository: deploy-tools"]
  R3["Repository: infrastructure"]
  R4["Repository: checkout-api"]
  R5["Repository: payment-adapter"]
  W --> P1
  W --> P2
  P1 --> R1
  P1 --> R2
  P1 --> R3
  P2 --> R4
  P2 --> R5
```

| Khái niệm | Nhiệm vụ chính | Ví dụ |
| --- | --- | --- |
| **Workspace** | Không gian làm việc chung của tổ chức/nhóm, chứa các project và repository | `acme-engineering` |
| **Project** | Gom repository theo sản phẩm, miền nghiệp vụ, bộ phận hoặc mục tiêu chung | `Nền tảng DevOps` |
| **Repository** | Chứa Git history, branches, pull requests, code và cấu hình pipeline cho từng codebase | `ci-templates` |
| **Branch** | Đường phát triển thay đổi trong một repository | `feature/OPS-204-runner` |

**Cần phân biệt:** *Bitbucket project* dùng để nhóm repository; *Jira project* dùng để tổ chức issue hoặc công việc trên Jira. Cùng tên hoặc cùng mã key **không tự động** tạo liên kết Jira–Bitbucket. Khóa project cũng không phải tên workspace, URL slug của repository hay tên một Git branch.

Ví dụ, project `DEVOPS` có thể chứa ba repository `ci-templates`, `deploy-tools` và `infrastructure`. Một thay đổi vào `deploy-tools` vẫn diễn ra trong repository Git riêng, qua branch, pull request, code review và Bitbucket Pipelines của repository đó.

## 2. Chuẩn bị trước khi tạo project

Một project nên có **ranh giới đủ rõ** để các thành viên biết khi nào đặt repository vào project này và khi nào cần một project khác.

Trước khi mở giao diện Bitbucket, xác định:

- **Workspace đích:** chính xác workspace của nhóm sẽ sở hữu mã nguồn. Một người có thể là thành viên của nhiều workspace; tạo nhầm workspace dẫn đến sai phạm vi quản lý.
- **Mục tiêu chung:** project phục vụ sản phẩm, miền nghiệp vụ hay một năng lực kỹ thuật nào?
- **Các repository dự kiến:** danh sách ban đầu và tiêu chí để thêm repository sau này.
- **Người chịu trách nhiệm:** nhóm/đầu mối bảo trì, review thay đổi và tiếp nhận yêu cầu truy cập.
- **Độ riêng tư:** thông tin project và mã nguồn có được phép công khai không?
- **Cách đặt tên:** phải phù hợp quy ước của workspace, ít có khả năng gây nhầm với project khác.

### Khi nào tạo project mới?

| Tình huống | Cách tổ chức gợi ý | Lý do |
| --- | --- | --- |
| Nhiều repository cùng phục vụ một sản phẩm hoặc miền công việc | Một project chứa các repository đó | Dễ tìm kiếm và duy trì chính sách chung |
| Hai nhóm có người chịu trách nhiệm, quyền truy cập và vòng đời khác biệt rõ ràng | Cân nhắc tách project | Giảm nhầm lẫn về ownership và phân quyền |
| Một repo nhỏ mới thuộc đúng sản phẩm hiện có | Thêm vào project hiện tại | Không cần thêm project chỉ để chứa một repo |
| Muốn tách một thử nghiệm nhỏ trong cùng repo | Dùng branch/PR khi phù hợp | Project không thay thế branch hoặc repository |
| Đối tác ngoài phải có không gian quản lý hoàn toàn độc lập | Đánh giá project hoặc workspace riêng theo nhu cầu | Ranh giới bảo mật và quyền quản trị cần xét cụ thể |

**Không có quy tắc “mỗi repository một project”**. Nếu project chỉ tồn tại vì mỗi repo cần một nhãn riêng, nó sẽ tạo thêm chi phí quản trị và làm khó việc áp dụng chính sách chung.

## 3. Thiết kế Name, Key và Description

Bitbucket Cloud cho phép đặt **Name** (tên hiển thị), **Key** (khóa định danh) và **Description** (mô tả). Ba trường này phục vụ các mục đích khác nhau.

| Trường | Vai trò | Ví dụ đề xuất | Lỗi nên tránh |
| --- | --- | --- | --- |
| **Name** | Tên mà con người nhìn thấy trong danh sách, menu và dashboard | `Nền tảng DevOps` | Tên quá chung như “Project 1”, tên trùng ý nghĩa |
| **Key** | Định danh ngắn và duy nhất trong workspace; xuất hiện trong đường dẫn và API liên quan đến project | `DEVOPS` | Khóa khó đọc, dễ nhầm hoặc thay đổi tùy hứng |
| **Description** | Mô tả project làm gì, chứa những loại repository nào và giới hạn ở đâu | “Các repository phục vụ CI/CD, triển khai và hạ tầng dùng chung…” | Chỉ lặp lại tên, quá mơ hồ hoặc không nói phạm vi |
| **Privacy** | Điều chỉnh khả năng hiển thị project và các ràng buộc liên quan tới repository | **Private** cho hạ tầng nội bộ | Hiểu lầm rằng project public sẽ tự làm mọi repo public |

### 3.1. Đặt tên hiển thị (Name)

Tên nên ngắn, rõ ý và tồn tại lâu hơn một sprint. Ưu tiên **phạm vi sản phẩm hoặc trách nhiệm** thay vì tên một người hoặc tên nhiệm vụ tạm thời.

Ví dụ:

- Tốt: `Nền tảng DevOps`, `Thanh toán`, `Ứng dụng khách hàng`.
- Kém rõ: `Team A`, `Thử nghiệm tháng này`, `Misc`, `Repositories mới`.

Khi nhóm đổi nhân sự, project vẫn nên có ý nghĩa. Nếu project phục vụ nhiều sản phẩm, dùng tên mô tả năng lực chung, chẳng hạn “Nền tảng CI/CD”.

### 3.2. Đặt khóa định danh (Key)

Tại biểu mẫu tạo project, Bitbucket có thể đề xuất sẵn `Key` từ tên. Bạn cần **kiểm tra và chủ động chốt** giá trị trước khi tạo.

Quy ước nội bộ gợi ý:

1. Dùng khóa ngắn, dễ nhớ, viết hoa không dấu, ví dụ `DEVOPS`, `PAY`, `MOBILE`.
2. Chọn từ có ý nghĩa lâu dài; tránh số sprint, số năm hoặc tên cá nhân nếu không cần.
3. Kiểm tra **trùng key trong workspace** và tránh key quá giống nhau về nghĩa, ví dụ `PAY` và `PAYMENT` mà không có quy ước rõ.
4. Tránh ký tự đặc biệt trong quy ước nội bộ để thuận tiện khi trao đổi URL và tích hợp; **hạn chế ký tự hợp lệ do Bitbucket kiểm tra tại biểu mẫu/API**, không suy ra giới hạn kỹ thuật từ quy ước này.
5. Ghi key trong danh mục project hoặc tài liệu onboarding của nhóm để đồng nghiệp dùng thống nhất.

**Ví dụ phân biệt:**

```text
Workspace ID:  acme-engineering
Project Name:  Nền tảng DevOps
Project Key:   DEVOPS
Repository:    ci-templates
Branch:        feature/OPS-204-runner
Jira issue:    OPS-204
```

Key `DEVOPS` định danh **Bitbucket project**; `OPS-204` là ví dụ mã issue trên Jira, có key `OPS` riêng. Hai giá trị không buộc phải giống nhau.

Project key được dùng trong một số URL và REST API, ví dụ minh họa:

```text
https://bitbucket.org/acme-engineering/workspace/projects/DEVOPS
https://api.bitbucket.org/2.0/workspaces/acme-engineering/projects/DEVOPS
```

URL giao diện có thể thay đổi theo phiên bản, vì vậy khi chia sẻ hãy **sao chép link thực tế** từ Bitbucket. Với API, project key là tham số `{project_key}` trong endpoint. Không đoán Git clone URL từ project key: đường dẫn clone gắn với workspace và repository.

**Đổi key sau khi tạo:** Bitbucket Cloud hỗ trợ chỉnh sửa key tại Project settings. Vì key được dùng cho liên kết điều hướng và tích hợp API, nên ghi nhận thay đổi và kiểm tra link/bookmark/script liên quan. Đừng mặc định việc đổi key làm thay đổi Git remote của repository; hãy kiểm tra các liên kết thực tế trong hệ thống của bạn.

### 3.3. Viết mô tả phạm vi (Description)

Description không nên chỉ ghi “Project của team DevOps”. Mô tả cần giúp người mới trả lời được ba câu hỏi: “**Nó để làm gì?**”, “**Repo nào thuộc đây?**” và “**Repo nào không thuộc đây?**”.

Mẫu nội dung ngắn để dùng trực tiếp trong trường Description:

```text
Mục đích: Phát triển và duy trì hạ tầng, công cụ CI/CD và quy trình
triển khai dùng chung cho các nhóm sản phẩm.

Bao gồm: ci-templates, deploy-tools, infrastructure và các repository
phục vụ pipeline, runner, IaC hoặc release automation.

Ngoài phạm vi: mã nguồn nghiệp vụ thanh toán, giao diện người dùng
và repository sản phẩm do các nhóm sản phẩm trực tiếp sở hữu.

Phụ trách: Platform Engineering. Liên hệ: kênh hỗ trợ kỹ thuật nội bộ.
```

Nếu Description phải ngắn theo chuẩn của tổ chức, có thể rút gọn:

> Hạ tầng, CI/CD và công cụ triển khai dùng chung do Platform Engineering phụ trách; không chứa repository nghiệp vụ của từng sản phẩm.

**Gợi ý cấu trúc khi viết:**

| Thành phần | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| Mục đích | Project cung cấp giá trị gì? | Chuẩn hóa CI/CD đa nhóm |
| Bao gồm | Những repo nào được đưa vào? | Template pipeline, runner config, deployment scripts |
| Không bao gồm | Điều gì thuộc nhóm khác? | Checkout API, mobile app |
| Ownership | Ai bảo trì hoặc duyệt thay đổi? | Platform Engineering |
| Liên hệ | Ai xử lý yêu cầu thêm repo/quyền? | Kênh hỗ trợ kỹ thuật nội bộ |

Description là **metadata để định hướng**, không thay thế README, tài liệu kiến trúc hay chính sách phân quyền. Tránh đưa mật khẩu, token, endpoint nhạy cảm hoặc thông tin nội bộ không phù hợp với mức công khai của project vào mô tả.

## 4. Chọn quyền riêng tư của project

Khi tạo project, Bitbucket Cloud cung cấp tùy chọn **“This is a private project”**.

| Lựa chọn | Đặc điểm theo Bitbucket Cloud | Khi nào phù hợp |
| --- | --- | --- |
| **Private project** | Thông tin project chỉ hiển thị cho những người có quyền liên quan; project riêng tư chỉ chứa các repository riêng tư. | Ứng dụng nội bộ, hạ tầng, mã nguồn sản phẩm chưa công bố |
| **Public project** | Thông tin project công khai; project vẫn có thể chứa repository private, và nội dung repository đó tiếp tục chịu quyền truy cập riêng. | Tổ chức có project mã nguồn mở hoặc danh mục công khai |

**Điểm cần nhớ:** nhìn thấy tên project **không đồng nghĩa** với quyền đọc mọi mã nguồn bên trong. Ngược lại, đổi project sang private không phải cách duy nhất để triển khai kiểm soát truy cập: cần xem cả quyền tại workspace/project/repository và quy tắc quản trị hiện hành.

Đối với ví dụ `Nền tảng DevOps`, chọn **Private**, vì các repository có thể chứa cấu hình vận hành nội bộ. Dù private, không lưu credentials trực tiếp trong repository hoặc Description. Khi cần thiết, sử dụng các cơ chế secret/secured variables và cấp quyền phù hợp cho Bitbucket Pipelines.

## 5. Thao tác tạo project trong Bitbucket Cloud

**Điều kiện tiên quyết:** bạn đăng nhập Bitbucket Cloud, đang ở đúng workspace và có quyền quản trị workspace cho phép tạo project. Theo hướng dẫn tạo project hiện hành của Atlassian, **workspace administrators** là đối tượng được phép tạo project. Nếu không thấy lựa chọn hoặc gặp lỗi quyền, nhờ workspace admin thực hiện/cấp quyền theo quy trình của tổ chức.

### Thực hiện trên giao diện

1. **Xác nhận workspace:** chọn workspace đích và kiểm tra tên/ID workspace, ví dụ `acme-engineering`. Đừng tạo project vào workspace cá nhân hay workspace thử nghiệm do nhầm lựa chọn.
2. **Mở tạo project:** chọn **Create** → **Project** trong Bitbucket Cloud. Nếu giao diện được bố trí khác, vào khu vực **Projects** của workspace và tìm chức năng tạo project.
3. **Nhập Name:** `Nền tảng DevOps`.
4. **Kiểm tra và sửa Key:** chọn `DEVOPS` nếu giá trị này chưa được sử dụng và được biểu mẫu chấp nhận.
5. **Nhập Description:** dùng bản mô tả ở mục 3.3, điều chỉnh đầu mối và tên repo cho đúng tổ chức.
6. **Chọn Privacy:** đánh dấu **This is a private project** cho ví dụ nội bộ.
7. **Chọn avatar** nếu nhóm có bộ nhận diện hoặc muốn tăng khả năng phân biệt trên danh sách; đây là bước tùy chọn.
8. **Chọn Create project** để lưu. Quan sát thông báo và trang project vừa tạo.

Trước khi nhấn tạo, bảng kiểm có thể như sau:

| Thuộc tính | Giá trị của bài thực hành |
| --- | --- |
| Workspace | `acme-engineering` |
| Name | `Nền tảng DevOps` |
| Key | `DEVOPS` |
| Description | Mục đích + bao gồm + ngoài phạm vi + chủ sở hữu |
| Privacy | Private |
| Avatar | Tùy chọn |

**Kết quả mong đợi:** project mới có Name, Key, Description đúng; project xuất hiện trong danh sách của workspace và có thể bắt đầu nhận repository.

### Tạo repository mới hoặc thêm repository hiện có

Sau khi tạo, Bitbucket Cloud cho phép **Create repository** hoặc **Add existing repositories** vào project. Việc đặt repository trong project cần làm theo ranh giới đã viết.

Ví dụ ban đầu:

| Repository | Thuộc `DEVOPS`? | Giải thích |
| --- | --- | --- |
| `ci-templates` | Có | Mẫu pipeline dùng chung |
| `deploy-tools` | Có | Công cụ triển khai và release |
| `infrastructure` | Có | IaC và tài nguyên nền tảng |
| `checkout-api` | Không | Logic thanh toán/đơn hàng thuộc project sản phẩm |
| `customer-mobile` | Không | Ứng dụng sản phẩm do nhóm mobile sở hữu |

Khi di chuyển repository sẵn có giữa các project, cần rà soát quyền kế thừa/chính sách áp dụng và trao đổi với chủ sở hữu, vì cách tổ chức mới có thể làm thay đổi người truy cập hoặc kiểm soát merge. Đừng di chuyển repository chỉ để khớp với một bảng tên gọi nếu chưa xem xét quyền quản trị.

## 6. Tạo project bằng API (tùy chọn nâng cao)

Bitbucket Cloud có REST API cho project. API hữu ích khi tổ chức cần tự động tạo project với quy ước nhất quán, nhưng với người học lần đầu nên thực hành trên giao diện để nhìn thấy các trường trước.

Endpoint:

```http
POST https://api.bitbucket.org/2.0/workspaces/{workspace}/projects
Content-Type: application/json
Authorization: Bearer <token-co-quyen-phu-hop>
```

Ví dụ **body JSON minh họa**:

```json
{
  "key": "DEVOPS",
  "name": "Nền tảng DevOps",
  "description": "Repository hạ tầng, CI/CD và triển khai dùng chung do Platform Engineering phụ trách; không chứa mã nguồn nghiệp vụ sản phẩm.",
  "is_private": true
}
```

API token phải có phạm vi quyền phù hợp, ví dụ `admin:project:bitbucket` đối với API token mới, và tài khoản/ứng dụng phải được tổ chức cho phép tạo project. Không đặt token thật vào tài liệu, repository, lệnh đã commit hay ảnh chụp màn hình. Không chạy request tạo thật khi đang làm bài lý thuyết: JSON này minh họa cách trường giao diện tương ứng với dữ liệu API.

Một kết quả thành công khi tạo qua REST API trả về mã HTTP `201 Created` và thông tin project. Các lỗi `400`/`403` thường cần kiểm tra dữ liệu nhập và quyền. Khóa project còn được dùng trong endpoint để tra cứu/chỉnh sửa, chẳng hạn:

```http
GET https://api.bitbucket.org/2.0/workspaces/{workspace}/projects/{project_key}
```

Tham khảo API chính thức: [Bitbucket Cloud REST API — Projects](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-projects/).

## 7. Kiểm tra sau khi tạo

Sau khi tạo project, thực hiện một vòng kiểm tra ngắn:

1. **Đúng workspace:** từ danh sách project, xác nhận project không nằm ở workspace nhầm.
2. **Đúng Name/Key:** xem trang chi tiết, sao chép URL để kiểm tra định danh.
3. **Description dễ hiểu:** một người không tham gia tạo có thể đọc và quyết định một repository mẫu thuộc/không thuộc phạm vi.
4. **Privacy đúng:** thử xem qua tài khoản có quyền phù hợp hoặc nhờ admin xác nhận thiết lập quyền và khả năng hiển thị.
5. **Danh sách repository đúng:** chỉ thêm repo thuộc phạm vi; tránh di chuyển repo đang dùng mà thiếu đánh giá.
6. **Chủ sở hữu rõ:** cập nhật danh mục nội bộ và xác định ai được duyệt yêu cầu bổ sung repo.

### Chỉnh sửa Name, Key, Description

Trong Bitbucket Cloud, điều hướng tới project → menu **More actions (…)** bên cạnh tên project → **Settings** → **Project details**. Tại đó có thể chỉnh sửa các trường Name, Key, Description, Privacy và avatar; lưu thay đổi theo nút tương ứng trên giao diện.

Thay đổi metadata có thể ảnh hưởng tài liệu và link nội bộ, đặc biệt là **Key**. Trước khi đổi, ghi nhận lý do, thông báo nhóm, kiểm tra liên kết API/tích hợp và hướng dẫn tra cứu. **Không nên đổi key thường xuyên** chỉ vì thay đổi tên sprint hoặc người quản lý.

### Project settings dẫn tới bước nào tiếp theo?

Project vừa tạo chỉ mới có **cấu trúc tổ chức**. Để nhiều người cộng tác an toàn, nhóm cần tiếp tục cấu hình những phần phù hợp với nhu cầu:

- **Project permissions:** phân quyền người dùng/nhóm, rà soát quyền áp dụng lên repository.
- **Default reviewers:** đề xuất hoặc thiết lập người review PR theo chính sách.
- **Branch restrictions và merge checks:** bảo vệ nhánh quan trọng, kiểm soát merge.
- **Branching model/merge strategy:** thống nhất tên nhánh và cách hợp nhất.
- **Bitbucket Pipelines và runner:** cấu hình CI/CD ở repository, liên kết yêu cầu phát hành.
- **Webhook và secrets:** tích hợp công cụ ngoài và bảo vệ thông tin nhạy cảm.

Những bước trên **không tự động hoàn thành chỉ vì project đã được tạo**. Đây là điểm nối sang các bài học về phân quyền, branch, pull request, Pipelines và bảo mật của module.

## 8. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Không thấy chức năng Create Project | Chưa có quyền hoặc đang ở sai không gian | Xác nhận workspace, liên hệ workspace admin |
| Key bị từ chối | Key trùng, không đáp ứng định dạng hoặc ràng buộc từ hệ thống | Kiểm tra key hiện có; chọn khóa khác theo quy ước và theo phản hồi biểu mẫu |
| Project tạo được nhưng không thấy ở nơi mong muốn | Chọn nhầm workspace, bộ lọc danh sách hoặc thiếu quyền xem | Kiểm tra workspace, URL và quyền |
| Người mới không biết repo nào nên thêm | Description chung chung, thiếu ranh giới | Bổ sung mục đích, bao gồm, loại trừ và owner |
| Project công khai ngoài dự kiến | Chọn nhầm Privacy | Kiểm tra ngay Privacy và quyền; điều chỉnh theo quy trình tổ chức |
| Một repository không hiển thị hoặc người dùng không truy cập được | Quyền truy cập repository/project chưa phù hợp | Rà soát permission và trạng thái private/public; không tự mở public để khắc phục |
| Sau đổi Key, link tài liệu/API cũ hoạt động không đúng | Link hoặc cấu hình tích hợp còn dùng key trước | Cập nhật link, automation, bookmark và thông báo nhóm |
| Project mới được kỳ vọng tự áp dụng CI/CD | Project không tự tạo pipeline hoặc triển khai | Cấu hình repository và pipeline riêng, xem lại project settings |

## 9. Bài thực hành có đáp án gợi ý

**Bối cảnh:** Công ty ACME có workspace `acme-engineering`. Ba nhóm codebase đang phát triển:

- `ci-templates`: các mẫu CI/CD dùng chung.
- `deploy-tools`: công cụ tự động triển khai.
- `order-api`: dịch vụ xử lý đơn hàng.

Nhóm Platform Engineering muốn quản lý hai repository đầu và dự kiến sẽ thêm `runner-config`. Hệ thống là nội bộ, không công khai.

### Nhiệm vụ

1. Chọn **Name**, **Key**, **Description** và **Privacy** phù hợp.
2. Giải thích lý do `order-api` nên/không nên nằm trong project đó.
3. Tạo project trên workspace luyện tập nếu được cấp quyền; nếu không, mô tả trình tự thao tác và bản ghi dự kiến.
4. Kiểm tra project đã tạo: liệt kê bằng chứng cho Name, Key, Privacy, danh sách repository và người phụ trách.
5. Nêu hai rủi ro nếu chọn key tùy tiện và hai bước nên làm trước khi đổi key.

### Đáp án gợi ý

| Hạng mục | Một phương án hợp lý |
| --- | --- |
| Workspace | `acme-engineering` |
| Name | `Nền tảng DevOps` |
| Key | `DEVOPS` (nếu còn khả dụng) |
| Description | “Quản lý các repository CI/CD, tự động triển khai và runner dùng chung; do Platform Engineering phụ trách; không bao gồm mã nguồn nghiệp vụ của sản phẩm.” |
| Privacy | Private |
| Repo thuộc project | `ci-templates`, `deploy-tools` và `runner-config` khi được thêm |
| Repo ngoài phạm vi | `order-api` vì nhóm sản phẩm chịu trách nhiệm nghiệp vụ |

**Rủi ro key thiếu quy ước:** thành viên chọn nhầm project do key quá giống nhau; tài liệu/automation tham chiếu không thống nhất khi key bị thay đổi. **Trước khi đổi key:** đánh giá hệ thống/URL/API đang tham chiếu và thống nhất thông báo với nhóm quản trị, rồi kiểm tra lại sau chỉnh sửa.

### Tiêu chí đạt bài

- Tạo hoặc mô tả chính xác thao tác tạo project trong Bitbucket Cloud.
- Phân biệt được Name, Key, Description và Privacy.
- Viết Description có mục đích, đối tượng trong phạm vi, ngoài phạm vi và người phụ trách.
- Chọn đúng repository theo trách nhiệm/ranh giới đã nêu.
- Giải thích được quyền truy cập cần kiểm tra riêng và ý nghĩa của project key khi tích hợp.

## 10. Câu hỏi tự kiểm tra

1. Nếu công ty có 15 repository nhưng chỉ có ba miền công việc, tại sao không nhất thiết tạo 15 project?
2. Hai project có thể cùng tên hiển thị nhưng khác key không? Vì sao vẫn nên tránh tên gây nhầm?
3. Project key khác gì repository slug và key của Jira issue?
4. “Private project” và “private repository” quan hệ với nhau thế nào trên Bitbucket Cloud?
5. Tại sao Description nên có cả mục “ngoài phạm vi”?
6. Việc tạo project có đồng nghĩa rằng nhánh `main` của mọi repository đã được bảo vệ và có Pipelines hay chưa?
7. Trước khi chỉnh sửa project key đang dùng trong các script, nhóm cần kiểm tra những gì?

## 11. Nguồn tham khảo chính thức

- [Atlassian Support — Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/): quyền tạo project, trường Name/Key/Description, Privacy, thêm repository.
- [Atlassian Support — Manage and edit existing projects](https://support.atlassian.com/bitbucket-cloud/docs/manage-and-edit-existing-projects/): cập nhật Name, Key, Description, Privacy, avatar.
- [Atlassian Support — Configure project settings](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-settings/): tổng quan quyền và quy tắc làm việc ở project.
- [Atlassian Support — Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/): chọn workspace và project khi tạo repository.
- [Atlassian Developer — Bitbucket Cloud REST API: Projects](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-projects/): các endpoint và trường dữ liệu cho project.

> **Ghi nhớ:** Project là ranh giới tổ chức repository. Chọn workspace đúng, đặt key ổn định và viết mô tả rõ phạm vi ngay từ đầu sẽ giúp những bước phân quyền, review, bảo vệ nhánh và triển khai sau này dễ quản lý hơn.
