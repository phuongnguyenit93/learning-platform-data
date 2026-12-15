# Thiết lập custom merge checks bằng Forge trong Bitbucket Cloud

> **Chương:** Quy tắc hợp nhất  
> **Module:** `COLLABORATION_BITBUCKET` — tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật.  
> **Phạm vi:** Tạo, cài đặt, cấu hình và kiểm thử **custom merge check** bằng **Atlassian Forge** cho pull request trên **Bitbucket Cloud**. Ví dụ trong bài dùng tên app, workspace và repository giả định.

Bitbucket Cloud có các merge checks tích hợp sẵn như yêu cầu số approval, build thành công và không còn task chưa giải quyết. Tuy nhiên, mỗi tổ chức có thể cần một điều kiện riêng: tiêu đề PR phải có mã công việc, PR không được mang nhãn `DRAFT`, thay đổi ở thư mục nhạy cảm cần một xác nhận bổ sung, hoặc không cho merge vào thời gian đóng băng phát hành.

Khi các điều kiện này không thể diễn đạt bằng merge checks tích hợp, nhóm có thể xây dựng một **Forge app** với module `bitbucket:mergeCheck`. Bitbucket gọi hàm của app theo sự kiện trong vòng đời PR; app đánh giá điều kiện và trả kết quả **pass/fail** cùng thông điệp. Quản trị viên chọn nhánh áp dụng và có thể đặt check thành **Required** để chặn merge nếu gói Bitbucket hỗ trợ.

Bài học đi từ thiết kế điều kiện, cấu trúc Forge manifest, hàm kiểm tra, cài đặt và bật tính năng đến kiểm thử hành vi thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích custom merge check khác với merge checks tích hợp, build status của Pipelines và webhook như thế nào.
2. Nhận biết vai trò của Forge module `bitbucket:mergeCheck`, function handler, trigger, event payload và response payload.
3. Chọn trigger `on-code-pushed`, `on-reviewer-status-changed` hoặc `on-merge` phù hợp với điều kiện cần kiểm tra.
4. Tạo Forge app từ template `bitbucket-merge-check`, khai báo scope tối thiểu và viết hàm trả về kết quả đúng định dạng.
5. Deploy/cài app vào shared Bitbucket workspace, bật Custom merge checks và cấu hình check ở cấp repository, project hoặc workspace theo quyền và gói dịch vụ.
6. Phân biệt check **Required** với check chỉ mang tính thông tin; hiểu cơ chế kế thừa và kết quả độc lập ở nhiều cấp.
7. Thiết kế thông điệp lỗi, xử lý ngoại lệ, kiểm thử trường hợp đạt/không đạt và điều tra khi merge bị chặn.
8. Áp dụng các nguyên tắc bảo mật, độ tin cậy và vận hành cho app có quyền đọc dữ liệu pull request.

**Điều kiện học tập:** Có tài khoản Atlassian, một **shared Bitbucket team workspace** (Forge app không được hỗ trợ trên personal workspace), Node.js theo runtime Forge, Forge CLI và quyền truy cập workspace thử nghiệm. Việc cài app/bật tính năng cần workspace admin; cấu hình ở repository/project cần vai trò quản trị tương ứng. Tính năng đặt check thành Required và cấu hình ở cấp project/workspace phụ thuộc gói Bitbucket Cloud Premium.

## 2. Custom merge check giải quyết vấn đề gì?

### 2.1. Khi nào dùng check tích hợp, khi nào cần Forge?

| Yêu cầu | Cơ chế nên xem xét trước | Lý do |
| --- | --- | --- |
| PR cần tối thiểu 2 approvals | Merge check tích hợp | Điều kiện có sẵn |
| Không được còn task chưa giải quyết | Merge check tích hợp | Có sẵn điều kiện task |
| Phải có build xanh trên commit mới nhất | Merge check tích hợp + CI/Pipelines | Build status đã được Bitbucket hỗ trợ |
| PR title phải có mã Jira theo mẫu | **Custom merge check bằng Forge** | Quy tắc nội dung riêng |
| Chặn title chứa `DRAFT` khi merge | **Custom merge check bằng Forge** | Điều kiện do tổ chức định nghĩa |
| PR vào nhánh release chỉ được merge trong khung giờ cho phép | **Custom merge check bằng Forge** | Quy tắc lịch phát hành |
| Thư mục nhạy cảm thay đổi phải có phê duyệt bổ sung | Forge check kết hợp dữ liệu PR/reviewer | Cần logic theo chính sách nội bộ |
| Tự chạy unit test và tạo build artifact | Bitbucket Pipelines hoặc CI | Đây là công việc build/test, không phải chỉ đánh giá merge condition |
| Gửi thông báo khi có push | Webhook hoặc Forge event automation | Đây là sự kiện tích hợp, không phải merge gate |

**Nguyên tắc lựa chọn:** nếu Bitbucket đã có merge check phù hợp, hãy dùng nó. Custom check nên bổ sung điều kiện nghiệp vụ thật sự cần, tránh viết lại một check chuẩn bằng app chỉ làm tăng chi phí vận hành.

### 2.2. Kiến trúc tổng thể

```text
Developer / Reviewer
        │
        ▼
Pull request trong Bitbucket Cloud
        │
        ├── Commit mới được push
        ├── Reviewer đổi trạng thái
        └── Người dùng nhấn Merge
                  │
                  ▼
       Forge: bitbucket:mergeCheck
                  │
          Trigger phù hợp
                  │
                  ▼
        Forge function / endpoint
                  │
        Đọc PR hoặc dữ liệu cần thiết
                  │
        Áp dụng điều kiện của tổ chức
                  │
                  ▼
       { success: true/false, message }
                  │
                  ▼
       Bitbucket lưu và hiển thị kết quả
                  │
                  ▼
       Required? ── Có ──► Chặn merge nếu fail
                  │
                  └─ Không ─► Chỉ hiển thị kết quả
```

Forge là nơi thực thi logic. Bitbucket điều phối trigger, lưu kết quả và hiển thị check trên PR. App **không cần tự ghi kết quả vào một API merge-check riêng** sau khi hàm đã trả response đúng định dạng.

### 2.3. Những khái niệm không nên nhầm

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Built-in merge check** | Điều kiện có sẵn của Bitbucket | Minimum approvals |
| **Custom merge check** | Điều kiện riêng do Forge app cung cấp | PR title không chứa `DRAFT` |
| **Forge app** | Đóng gói manifest, function và quyền của check | `pr-policy-checker` |
| **Trigger** | Sự kiện làm Bitbucket gọi function | `on-code-pushed` |
| **Function handler** | Hàm xử lý event và trả kết quả | `index.run` |
| **Response payload** | Kết quả pass/fail cùng thông điệp | `{ success: false, message: "..." }` |
| **Required** | Cấu hình để check phải đạt trước khi merge | Required trên gói Premium |
| **Pipelines build** | Chạy lệnh build/test và phát hành build status | `npm test` |

Custom merge check không thay thế quyền repository, branch permissions, branch restrictions hoặc code review. Nó bổ sung một điều kiện trong luồng PR.

## 3. Vòng đời một custom merge check

### 3.1. Bitbucket gọi app theo trigger

Forge module khai báo một hoặc nhiều trigger. Khi PR phát sinh sự kiện tương ứng và check đã được bật cho repository/nhánh đích, Forge function được gọi với event payload.

Ba trigger hiện được tài liệu Bitbucket custom merge check mô tả:

| Trigger | Loại | Khi nào được gọi? | Ví dụ phù hợp |
| --- | --- | --- | --- |
| `on-code-pushed` | Pre-merge | Mỗi khi commit mới được push hoặc source branch được cập nhật | Kiểm tra PR title, metadata hoặc chính sách code sau cập nhật |
| `on-reviewer-status-changed` | Pre-merge | Khi trạng thái review của reviewer thay đổi (`Approved` hoặc `Changes Requested`) | Đánh giá lại điều kiện approval hoặc reviewer |
| `on-merge` | On-merge | Khi người dùng/API bắt đầu thao tác Merge, trước khi merge hoàn tất | Kiểm tra cửa sổ phát hành, title hoặc điều kiện cuối cùng |

Một module có thể đăng ký nhiều trigger, nên một check có thể chạy ở giai đoạn pre-merge, on-merge hoặc cả hai.

**Chi tiết của `on-reviewer-status-changed`:** trigger này phản ứng với việc trạng thái review đổi; nó không được gọi chỉ vì reviewer được thêm vào hoặc gỡ khỏi danh sách. Tài liệu cũng mô tả trường hợp trạng thái bị reset do source branch thay đổi trong một số cấu hình Premium.

### 3.2. Chọn trigger theo thời điểm cần bảo vệ

- Chọn **`on-code-pushed`** nếu điều kiện cần được cập nhật ngay sau khi source branch có commit mới. Ví dụ: kiểm tra PR title/metadata hoặc xác nhận PR không bị đánh dấu draft.
- Chọn **`on-reviewer-status-changed`** nếu kết quả phụ thuộc vào trạng thái approve/changes requested. Ví dụ: khi reviewer thay đổi quyết định, app đánh giá lại trạng thái review.
- Chọn **`on-merge`** nếu điều kiện phải được kiểm tra tại thời điểm người dùng thực sự yêu cầu merge. Ví dụ: không cho merge trong khung giờ đóng băng phát hành.
- Chọn **nhiều trigger** nếu có lý do rõ ràng. Một check đăng ký cả `on-code-pushed` và `on-merge` sẽ chạy ở hai thời điểm; phải chấp nhận chi phí và bảo đảm logic nhất quán.

**Không dùng trigger sai thời điểm:** một điều kiện chỉ cần kiểm tra cuối cùng không nhất thiết phải gọi API nhiều lần khi mỗi commit được push. Ngược lại, một điều kiện cần phản hồi sớm cho developer không nên chỉ chạy sau khi họ đã nhấn Merge.

### 3.3. Khác biệt giữa pre-merge và on-merge

```text
Pre-merge:
PR Open ── push / review status change ──► Forge check
                                            │
                                            ▼
                                       Pass / Fail
                                            │
                                  PR hiển thị kết quả

On-merge:
Người dùng nhấn Merge ──► Forge check ──► Pass?
                                            │
                              ┌─────────────┴─────────────┐
                              ▼                           ▼
                            Pass                         Fail
                              │                           │
                       Tiếp tục merge             Hủy merge nếu Required
```

- **Pre-merge:** được gọi trong quá trình PR còn mở. Nếu check được đặt Required, kết quả thành công phải có trước thao tác merge.
- **On-merge:** được gọi như một phần của quy trình merge. Nếu check thất bại và được đặt Required, thao tác merge thất bại. Người dùng phải thử merge lại để chạy lại check on-merge đã lỗi.

### 3.4. Trigger chỉ chạy khi check được bật

Forge không tự gọi mọi module merge check trên mọi PR trong workspace. Module được gọi khi repository của PR có check tương ứng được bật và sự kiện khớp trigger đã đăng ký. Điều này tránh chạy function không cần thiết.

Điều kiện target branch do quản trị viên cấu hình ở trang Custom merge checks. Ví dụ check chỉ áp dụng cho PR nhắm đến `main` hoặc `release/*`; PR vào nhánh khác không nhất thiết chạy check đó.

## 4. Event payload: dữ liệu Forge nhận được

Khi được gọi, hàm nhận một event payload với định danh workspace, repository, pull request và trigger.

| Thuộc tính | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `event.workspace` | Workspace chứa PR | Lấy `uuid` |
| `event.repository` | Repository chứa PR | Lấy `uuid` |
| `event.pullrequest` | PR đang được đánh giá | Lấy `id` |
| `event.trigger` | Trigger gây ra lần gọi | Kiểm tra `type` |
| `event.mergeProperties` | Thông tin về thao tác merge | Chỉ có ở trigger `on-merge` |

Ví dụ payload rút gọn của `on-code-pushed`:

```json
{
  "workspace": {
    "uuid": "{workspace-uuid}"
  },
  "repository": {
    "uuid": "{repository-uuid}"
  },
  "pullrequest": {
    "id": 123
  },
  "trigger": {
    "type": "on-code-pushed"
  }
}
```

Với `on-merge`, payload có thể bổ sung:

```json
{
  "mergeProperties": {
    "commitMessage": "Merge payment change",
    "commitMessageTruncated": false,
    "mergeStrategy": "merge_commit",
    "closeSourceBranch": true
  }
}
```

`mergeProperties` gồm thông điệp merge (có thể bị cắt ở giới hạn 1.000 ký tự), cờ cho biết thông điệp bị cắt hay không, merge strategy và lựa chọn đóng source branch. Trường này chỉ được cung cấp trong payload của `on-merge`.

### 4.1. Khi cần đọc thêm thông tin PR

Payload cung cấp định danh PR; nếu điều kiện cần tiêu đề, mô tả hoặc thông tin khác, app có thể gọi Bitbucket Cloud REST API bằng Forge API.

Ví dụ endpoint đọc một pull request:

```text
GET /2.0/repositories/{workspace_uuid}/{repository_uuid}/pullrequests/{pull_request_id}
```

Forge function có thể dùng:

```javascript
const response = await api
  .asApp()
  .requestBitbucket(
    route`/2.0/repositories/${workspaceUuid}/${repoUuid}/pullrequests/${prId}`
  );
```

`workspaceUuid`, `repoUuid` và `prId` được lấy từ event. Dùng API ở chế độ **asApp** theo scope của app, không nhúng token cá nhân của developer vào mã.

## 5. Response payload: cách Bitbucket nhận kết quả

Hàm của `bitbucket:mergeCheck` phải trả một object theo định dạng:

```typescript
interface MergeCheckResponse {
  success: boolean;
  message?: string;
}
```

| Trường | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| `success` | Có | `true` nếu điều kiện đạt; `false` nếu chưa đạt |
| `message` | Không | Giải thích kết quả, hướng dẫn sửa hoặc lý do thất bại |

Ví dụ đạt:

```json
{
  "success": true,
  "message": "PR title follows the required format."
}
```

Ví dụ không đạt:

```json
{
  "success": false,
  "message": "PR title must contain a work item key such as PAY-123."
}
```

**Không trả chuỗi hoặc boolean đơn lẻ.** Hãy trả object đúng cấu trúc. Bitbucket hiển thị tên check theo `name` trong manifest, trạng thái theo `success` và nội dung hướng dẫn theo `message`.

### 5.1. Forge lưu kết quả thay cho app

Sau mỗi lần function chạy, Forge infrastructure xử lý và lưu kết quả. App không cần tự lưu kết quả hoặc gọi một API khác để “submit merge check result”. Trách nhiệm của function là:

1. Nhận event.
2. Lấy dữ liệu cần thiết.
3. Đánh giá điều kiện.
4. Trả response hợp lệ.

Nếu function ném exception hoặc không trả kết quả đúng, lần chạy được coi là **failure**. Người dùng có thể chạy lại check lỗi riêng lẻ từ giao diện PR theo khả năng sản phẩm.

### 5.2. Required và Not required

- **Required:** nếu kết quả fail, Bitbucket chặn merge. Cấu hình Required cho custom merge check là tính năng **Premium**.
- **Not required:** check vẫn chạy và kết quả vẫn hiển thị trên PR, nhưng fail không ngăn merge.
- Nếu app lỗi, timeout hoặc function ném exception, check có thể hiển thị thất bại. Khi đặt Required, sự cố app có thể làm PR không merge được cho đến khi có kết quả đạt.

**Không đánh đồng “check đã chạy” với “check đang chặn merge”.** Hãy xác minh cả kết quả function và cờ Required tại nơi quản trị.

## 6. Thiết kế điều kiện trước khi viết Forge app

Một custom check tốt cần có quy tắc rõ, dữ liệu đầu vào xác định và thông điệp có thể hành động.

### 6.1. Mẫu mô tả chính sách

Trước khi tạo app, điền các ý sau trong tài liệu thiết kế của nhóm:

| Nội dung | Ví dụ |
| --- | --- |
| Tên check | `PR title policy` |
| Mục đích | Không cho merge PR còn tiêu đề `DRAFT` |
| Phạm vi | PR vào `main` và `release/*` |
| Thời điểm chạy | `on-merge` |
| Dữ liệu cần đọc | PR title |
| Điều kiện pass | Title không chứa từ `DRAFT` |
| Điều kiện fail | Title có `DRAFT` hoặc dữ liệu không đọc được |
| Thông điệp fail | `Remove DRAFT from the title before merging.` |
| Chủ sở hữu policy | Engineering governance |
| Chủ sở hữu app | Platform engineering |
| Mức enforcement | Required trên Premium, sau khi thử nghiệm |

Mô tả cần nêu rõ ngoại lệ hợp lệ. Ví dụ một PR thật sự là draft có thể không được phép merge; check title `DRAFT` có thể là cách đơn giản để ngăn merge. Nếu Bitbucket đã có trạng thái draft PR phù hợp với nhu cầu, hãy đánh giá chức năng có sẵn trước khi tự xây dựng logic.

### 6.2. Một số loại custom checks có ích

| Quy tắc | Dữ liệu cần | Trigger thường phù hợp |
| --- | --- | --- |
| Title theo mẫu `PAY-123: ...` | PR title | `on-code-pushed` hoặc `on-merge` |
| Không merge PR có `DRAFT` trong title | PR title | `on-merge` |
| Không merge ngoài giờ phát hành | Thời gian hiện tại, timezone và nhánh đích | `on-merge` |
| PR vào release phải có nhãn/chú giải phát hành | PR metadata | `on-merge` |
| Thay đổi đường dẫn nhạy cảm phải có review phù hợp | Danh sách file và reviewer status | `on-code-pushed`, `on-reviewer-status-changed`, có thể kiểm tra lại `on-merge` |
| PR không vượt quá số lượng file/độ lớn diff nội bộ | Diffstat hoặc danh sách file | `on-code-pushed` |
| PR phải liên kết issue hợp lệ | PR title/description và API của hệ thống quản lý công việc | `on-code-pushed` hoặc `on-merge` |

Ví dụ này là gợi ý thiết kế. Trước khi viết app, xác minh API thực tế có cung cấp dữ liệu cần thiết và scope phù hợp. Không mặc định mọi trường trong giao diện PR đều có sẵn trong event payload.

### 6.3. Viết thông điệp để người dùng biết cách sửa

Thông điệp `message` không nên chỉ nói “Failed”. Một kết quả tốt cho biết:

- Điều kiện nào chưa đạt.
- Người tạo PR cần sửa điều gì.
- Liên kết tới chính sách hoặc tài liệu hướng dẫn nếu cần.
- Trường hợp không thể kiểm tra do dịch vụ phụ thuộc lỗi, cách liên hệ hoặc thử lại.

Ví dụ:

```text
Không thể merge: tiêu đề PR phải có mã công việc theo mẫu PAY-123.
Hãy cập nhật title rồi chờ custom merge check chạy lại.
```

Không đưa token, dữ liệu cá nhân không cần thiết, nội dung bí mật hoặc stack trace vào thông điệp hiển thị cho toàn bộ người xem PR.

## 7. Tạo Forge app từ template custom merge check

### 7.1. Điều kiện chuẩn bị

- Dùng một **shared Bitbucket team workspace**; Forge app không hỗ trợ personal workspace.
- Cài Node.js phù hợp với runtime được khai báo trong manifest.
- Cài Forge CLI và đăng nhập tài khoản developer Atlassian.
- Tài khoản có quyền cài app vào workspace thử nghiệm.
- Xác định tên app, owner và môi trường development/production.
- Không dùng token hoặc secret production trong bài thực hành.

### 7.2. Tạo app bằng template chính thức

Trong thư mục làm việc dành cho app:

```bash
forge create --template bitbucket-merge-check
```

Đặt tên ví dụ `pr-title-validator`, sau đó vào thư mục được tạo:

```bash
cd pr-title-validator
```

Template cung cấp cấu trúc cơ bản cho Bitbucket custom merge check, bao gồm manifest, function handler và mã nguồn. Tên thư mục và đường dẫn có thể thay đổi theo lựa chọn khi tạo app.

### 7.3. Cấu trúc app minh họa

```text
pr-title-validator/
├── manifest.yml
├── package.json
├── src/
│   └── index.js
└── ...
```

- `manifest.yml`: khai báo module, trigger, function và scopes.
- `src/index.js`: chứa logic đánh giá PR.
- `package.json`: dependencies của app, trong đó có `@forge/api`.
- Các tệp khác được template tạo ra phục vụ build, deploy và cấu hình Forge.

Không cần tự tạo cấu trúc app từ đầu nếu template chính thức đã cung cấp; dùng template giúp tránh sai tên module hoặc handler.

## 8. Khai báo module `bitbucket:mergeCheck` trong manifest

Ví dụ `manifest.yml` tối giản cho check kiểm tra tiêu đề khi người dùng nhấn Merge:

```yaml
permissions:
  scopes:
    - read:pullrequest:bitbucket

modules:
  bitbucket:mergeCheck:
    - key: check-pr-title
      function: check-pr-title-function
      name: Validate pull request title
      description: Prevent merging a PR whose title contains DRAFT
      triggers:
        - on-merge

  function:
    - key: check-pr-title-function
      handler: index.run

app:
  runtime:
    name: nodejs24.x
  id: '<your-app-id>'
```

Thay `'<your-app-id>'` bằng ID Forge app thực tế do Forge CLI quản lý.

### 8.1. Giải thích từng thuộc tính

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `bitbucket:mergeCheck` | Module Forge dành riêng cho custom merge check trong Bitbucket |
| `key` | Khóa định danh module, duy nhất trong manifest và theo quy tắc ký tự của Forge |
| `function` | Tham chiếu đến `key` của function xử lý |
| `name` | Tên check hiển thị trong giao diện |
| `description` | Mô tả check tại phần cấu hình |
| `triggers` | Một hoặc nhiều trigger mà check đăng ký |
| `function.handler` | Đường dẫn handler dạng `file.export`, ví dụ `index.run` |
| `permissions.scopes` | Quyền app cần có để đọc dữ liệu PR |
| `app.runtime` | Runtime Forge, ví dụ `nodejs24.x` trong tutorial hiện hành |

### 8.2. Scope tối thiểu cho ví dụ

Custom merge check cần scope:

```yaml
permissions:
  scopes:
    - read:pullrequest:bitbucket
```

Scope `read:pullrequest:bitbucket` cho phép module đăng ký trigger và đọc dữ liệu PR qua API được cấp quyền. Ví dụ này chỉ đọc tiêu đề PR, nên không yêu cầu scope ghi repository hoặc thay đổi PR.

**Nguyên tắc đặc quyền tối thiểu:** chỉ khai báo scope mà app thật sự cần. Nếu check cần đọc thêm issue hoặc gọi dịch vụ ngoài, xác minh quyền riêng cho nguồn đó; không thêm scope quản trị rộng chỉ để tránh lỗi quyền.

### 8.3. Chọn trigger trong manifest

Nếu muốn kiểm tra mỗi khi có commit mới:

```yaml
triggers:
  - on-code-pushed
```

Nếu muốn đánh giá lại khi reviewer thay đổi trạng thái:

```yaml
triggers:
  - on-reviewer-status-changed
```

Nếu chỉ kiểm tra ngay trước khi merge:

```yaml
triggers:
  - on-merge
```

Có thể đăng ký nhiều trigger:

```yaml
triggers:
  - on-code-pushed
  - on-merge
```

Khi làm vậy, function sẽ được gọi ở cả hai thời điểm. Logic cần an toàn khi chạy lặp lại và không tạo side effect không cần thiết.

## 9. Viết function xử lý custom merge check

Ví dụ dưới đây kiểm tra PR title không chứa `DRAFT` (không phân biệt chữ hoa/thường). App lấy PR bằng API Bitbucket, sau đó trả response đúng cấu trúc.

### 9.1. Cài `@forge/api`

Trong thư mục app:

```bash
npm install @forge/api
```

Import API và route helper:

```javascript
import api, { route } from "@forge/api";
```

### 9.2. Ví dụ `src/index.js`

```javascript
import api, { route } from "@forge/api";

export const run = async (event) => {
  const workspaceUuid = event.workspace.uuid;
  const repoUuid = event.repository.uuid;
  const prId = event.pullrequest.id;

  const response = await api
    .asApp()
    .requestBitbucket(
      route`/2.0/repositories/${workspaceUuid}/${repoUuid}/pullrequests/${prId}`
    );

  if (!response.ok) {
    return {
      success: false,
      message: `Không thể đọc pull request (HTTP ${response.status}). Kiểm tra quyền app và thử lại.`
    };
  }

  const pr = await response.json();
  const title = String(pr.title ?? "");
  const valid = !/\bDRAFT\b/i.test(title);

  return {
    success: valid,
    message: valid
      ? "Tiêu đề pull request hợp lệ."
      : "Không thể merge khi tiêu đề còn chứa DRAFT. Hãy cập nhật tiêu đề."
  };
};
```

Đây là ví dụ học tập. Trong app thực tế, cần bổ sung kiểm tra kiểu dữ liệu, xử lý lỗi theo chính sách và unit test. Không ghi toàn bộ payload PR hoặc secret ra log.

### 9.3. Luồng thực thi trong function

1. Bitbucket gửi event tới `run`.
2. Hàm lấy workspace UUID, repository UUID và PR ID.
3. `api.asApp().requestBitbucket(...)` đọc thông tin PR bằng quyền app.
4. Hàm kiểm tra HTTP response; nếu API không trả thành công, kết quả là fail với thông điệp có thể hành động.
5. Hàm lấy `title` và đánh giá quy tắc.
6. Hàm trả `{ success, message }`.
7. Forge lưu kết quả và Bitbucket hiển thị trên PR.

**Không gọi một API tự chế để gửi kết quả:** Forge tự tiếp nhận object được function trả về.

### 9.4. Chọn cách xử lý khi API hoặc function lỗi

Một check có thể thất bại do:

- App thiếu scope hoặc chưa được cấp quyền.
- PR/repository không đọc được.
- Bitbucket REST API trả lỗi.
- Dữ liệu không có trường cần thiết.
- Function gặp exception hoặc lỗi runtime.
- Dịch vụ ngoài mà check phụ thuộc bị timeout.

Nếu check là **Required**, lỗi function có thể ngăn merge. Đây là hành vi phù hợp với chính sách cần bảo vệ chặt, nhưng có thể ảnh hưởng vận hành nếu app phụ thuộc dịch vụ không ổn định.

Vì vậy:

- Với chính sách bảo mật bắt buộc, thiết kế **fail closed**: không xác minh được thì không tuyên bố pass.
- Với check tư vấn, có thể đặt Not required để người dùng nhìn thấy lỗi nhưng không khóa merge.
- Thông điệp phải cho biết đây là lỗi dữ liệu/chính sách hay lỗi hệ thống.
- Người dùng có thể rerun check thất bại; không dùng thao tác rerun để che lỗi lặp lại.
- Theo dõi lỗi và có owner chịu trách nhiệm app.

## 10. Deploy, cài app và bật Custom merge checks

Tạo app và deploy thành công **chưa đủ** để check tự chạy. Cần cài app vào workspace, bật tính năng Custom merge checks và cấu hình check cho nhánh mục tiêu.

### 10.1. Deploy và cài app

Trong thư mục app:

```bash
# Kiểm tra manifest và cấu hình Forge.
forge lint

# Deploy phiên bản app.
forge deploy

# Cài app vào một Atlassian/Bitbucket site.
forge install
```

Trong bước `forge install`:

1. Chọn **Bitbucket** khi CLI hỏi sản phẩm.
2. Nhập URL workspace, ví dụ `https://bitbucket.org/commerce-team/`.
3. Xác nhận môi trường và hoàn tất cài đặt theo hướng dẫn CLI.

Forge app không được hỗ trợ trên personal workspace. Nếu cài vào personal workspace, có thể gặp lỗi quyền không đủ; hãy dùng shared team workspace.

Sau khi thay mã hoặc manifest, deploy phiên bản mới theo quy trình môi trường. Kiểm tra app đã được cài đúng workspace trước khi cấu hình check.

### 10.2. Bật tính năng tại workspace

Người có vai trò **Workspace admin**:

1. Mở Bitbucket Cloud và chọn đúng workspace.
2. Chọn **Settings → Workspace settings**.
3. Trong **Workflow**, mở **Custom merge checks**.
4. Chọn **Enable** để bật chức năng.
5. Xác nhận các check từ Forge app đã cài xuất hiện trong các trang cấu hình Custom merge checks.

Nếu trang không có bảng check, thường là chưa có Forge app được cài trong workspace cung cấp module `bitbucket:mergeCheck`. Kiểm tra app installation và manifest trước khi thay đổi quyền.

### 10.3. Thêm check tại repository

Người có quyền **Repository Admin**:

1. Mở repository cần áp dụng.
2. Chọn **More actions (…) → Settings**.
3. Trong **Workflow**, chọn **Custom merge checks**.
4. Tìm Forge app trong danh sách.
5. Chọn **Add check**.
6. Chọn check, ví dụ `Validate pull request title`.
7. Chọn **target branch** cần áp dụng, ví dụ `main`, `release/*` hoặc All branches nếu phù hợp.
8. Chọn Save.
9. Nếu dùng Bitbucket Premium, chọn **Required** khi cần chặn merge nếu check fail.

Ở cấp repository, check đã bật sẽ chạy cho các PR trong repository khi destination branch khớp cấu hình.

### 10.4. Cấu hình ở project và workspace

| Cấp | Ai cấu hình? | Phạm vi PR | Điều kiện gói |
| --- | --- | --- | --- |
| **Repository** | Repository Admin | PR trong repository, theo target branch | Có thể bật check; Required cần Premium |
| **Project** | Project Admin | PR trong mọi repository của project, theo target branch | Cấu hình project và Required cần Premium |
| **Workspace** | Workspace Admin | PR trong mọi repository thuộc mọi project của workspace, theo target branch | Cấu hình workspace và Required cần Premium |

Cách đi tới trang cấu hình ở project/workspace tương tự: mở Settings của đúng tài nguyên → **Workflow → Custom merge checks** → Add check → chọn tên check và target branch → chọn Required nếu gói hỗ trợ → Save.

**Phân biệt quyền:** Workspace admin bật tính năng tổng thể; Repository Admin quản lý check ở repo; Project Admin quản lý check ở project (Premium); Workspace Admin quản lý check ở workspace (Premium). Người phát triển Forge app không mặc nhiên có quyền thay đổi chính sách trên mọi workspace.

## 11. Kế thừa và kết quả khi cấu hình nhiều cấp

Custom merge checks có thể được cấu hình ở ba cấp tài nguyên. Các thiết lập có quan hệ **kế thừa** và kết quả của mỗi cấu hình được xử lý độc lập.

### 11.1. Required ở cấp cao không thể bị tắt ở cấp thấp

Nếu workspace đặt check là **Required**, project hoặc repository bên dưới không thể vô hiệu hóa yêu cầu đó. Đây là cơ chế giúp tổ chức áp chuẩn chung.

```text
Workspace: PR title policy = Required
       │
       ├── Project PAYMENTS
       │       └── Repo payment-api
       │             Không thể tắt Required kế thừa
       │
       └── Project STOREFRONT
               └── Repo storefront-web
                     Không thể tắt Required kế thừa
```

### 11.2. Cùng check ở nhiều cấp tạo kết quả độc lập

Một check có thể được cấu hình ở workspace và repository cùng lúc. Bitbucket chạy check cho từng cấu hình; mỗi kết quả độc lập. Nếu một cấu hình Required fail, merge bị chặn dù cấu hình khác của cùng check là Not required.

Vì vậy, tránh thêm cùng một check vào nhiều cấp nếu không có mục đích rõ. Việc lặp lại có thể tạo nhiều kết quả trên PR và tăng số lần gọi function.

### 11.3. Ví dụ chính sách theo phạm vi

| Cấp | Check | Branch | Required? | Mục đích |
| --- | --- | --- | --- | --- |
| Workspace | PR title policy | `main`, `release/*` | Required | Chuẩn tên PR toàn tổ chức |
| Project PAYMENTS | Payment release evidence | `release/*` | Required | Bắt buộc chứng cứ release cho sản phẩm thanh toán |
| Repository payment-api | No DRAFT title | `main` | Not required | Hiển thị nhắc nhở trong giai đoạn thử nghiệm |

Trong ví dụ, nếu workspace policy đã Required cho `main`, repository không thể làm cho yêu cầu đó trở thành Not required. Cần hiểu check theo từng cấu hình, không chỉ nhìn một hàng ở trang repository.

### 11.4. PR đã tồn tại trước khi bật check

Với PR được tạo **trước** khi custom merge check được bật, giao diện có thể chưa hiển thị kết quả check ngay. Theo tài liệu Atlassian, khi thử merge, thao tác có thể bị chặn vì kết quả tương ứng còn thiếu; lúc đó check được đưa vào hàng đợi và chạy. Từ đó PR sẽ được đồng bộ với check.

Do đó, sau khi triển khai policy, hãy rà PR đang mở và kiểm tra trạng thái check. Đừng kết luận app không hoạt động chỉ vì PR cũ chưa hiện kết quả ngay sau khi bật.

## 12. Kiểm thử custom merge check

Một check chỉ được coi là triển khai đạt khi đã thử cả đường **pass**, **fail**, lỗi hệ thống và tác động của Required.

### 12.1. Test chức năng title validator

Trong repository sandbox:

1. Tạo PR có tiêu đề `DRAFT: Add payment retry`.
2. Chờ check chạy theo trigger đã khai báo.
3. Xác nhận kết quả fail và thông điệp yêu cầu bỏ `DRAFT`.
4. Cập nhật title thành `PAY-123: Add payment retry`.
5. Nếu trigger chỉ là `on-merge`, nhấn Merge trong sandbox để check được gọi; nếu có `on-code-pushed`, tạo commit mới hoặc thực hiện sự kiện push theo thiết kế.
6. Xác nhận check pass.
7. Thử cả trường hợp Required và Not required nếu gói dịch vụ cho phép.

### 12.2. Ma trận test tối thiểu

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T1 | PR title bình thường | `success: true` |
| T2 | PR title có `DRAFT` | `success: false`, message hướng dẫn |
| T3 | PR title có `draft` chữ thường | Fail nếu quy tắc không phân biệt hoa/thường như ví dụ |
| T4 | API Get PR trả 401/403 | Không được tuyên bố pass; hiển thị lỗi quyền |
| T5 | API Get PR trả 404 | Fail có thông điệp phù hợp |
| T6 | Function ném exception | Check được ghi nhận thất bại |
| T7 | Check Not required bị fail | Kết quả hiển thị, merge vẫn có thể tiếp tục |
| T8 | Check Required bị fail | Merge bị chặn |
| T9 | PR target branch không khớp pattern | Check không được áp dụng theo cấu hình đó |
| T10 | PR cũ được tạo trước khi bật check | Xác minh lần merge đầu kích hoạt check còn thiếu |
| T11 | Trigger `on-reviewer-status-changed` nhưng chỉ thêm reviewer | Không gọi check chỉ vì thêm/gỡ reviewer |
| T12 | Trigger `on-merge` thất bại rồi người dùng thử merge lại | Check được chạy lại theo lần thử mới |

### 12.3. Kiểm tra trong giao diện PR

Trên PR sandbox, xem panel **Merge checks**:

- Tên check phải khớp `name` trong manifest.
- Kết quả hiển thị pass/fail theo `success`.
- Thông điệp hiển thị theo `message`.
- Thông tin branch và cấp tài nguyên cho biết check được cấu hình ở đâu.
- Nếu check Required fail, merge phải bị chặn.
- Nếu Not required fail, kết quả cảnh báo vẫn hiển thị nhưng không tự ngăn merge.

Nếu không thấy check, kiểm tra app installation, workspace feature enable, target branch pattern, trigger và quyền trước khi sửa code.

## 13. Bảo mật và độ tin cậy khi vận hành app

Custom merge check có thể trở thành một phần của chính sách phát hành. Nếu app lỗi hoặc bị thay đổi không đúng quy trình, tổ chức có thể chặn merge hợp lệ hoặc cho qua điều kiện không mong muốn.

### 13.1. Nguyên tắc đặc quyền tối thiểu

- Chỉ yêu cầu scope cần thiết, ví dụ `read:pullrequest:bitbucket` cho app đọc PR.
- Không cấp quyền write repository nếu check chỉ cần đọc.
- Quản lý người có quyền deploy/install Forge app và người có quyền bật/tắt Required.
- Dùng môi trường development để thử trước khi deploy production.
- Bảo vệ nguồn app và quy trình review của chính app.
- Không lưu access token, private key hoặc secret bên ngoài trong manifest/mã nguồn.

### 13.2. Khi check phụ thuộc dịch vụ ngoài

Một số điều kiện có thể cần đọc Jira, hệ thống quản lý thay đổi hoặc registry nội bộ. Khi đó:

1. Xác định API cần gọi và loại dữ liệu tối thiểu.
2. Thiết lập xác thực ngoài Forge theo cơ chế được hỗ trợ.
3. Quản lý secret trong cấu hình bảo mật, không commit vào repository.
4. Xác định hành vi khi dịch vụ ngoài timeout, rate limit hoặc không khả dụng.
5. Đưa timeout/retry vào thiết kế trong giới hạn runtime; không tạo vòng lặp gọi API không kiểm soát.
6. Ghi thông điệp lỗi rõ ràng mà không tiết lộ credential hoặc dữ liệu nhạy cảm.

Nếu check là Required, dịch vụ ngoài không khả dụng có thể ngăn merge. Phải có owner, cảnh báo và quy trình khôi phục; không âm thầm biến lỗi xác thực thành pass.

### 13.3. Thiết kế function an toàn khi chạy nhiều lần

Một PR có thể phát sinh nhiều trigger; người dùng có thể rerun check. Do đó function nên:

- Có tính **idempotent**: cùng input và dữ liệu tương đương thì trả kết quả nhất quán.
- Không tự merge PR, sửa title, thêm reviewer hoặc thay branch permission trong check.
- Không gửi thông báo trùng lặp nếu không cần.
- Không dựa vào biến global hoặc trạng thái cục bộ giữa các lần invocation.
- Không ghi dữ liệu PR đầy đủ vào log nếu không cần thiết.
- Xử lý response API lỗi và dữ liệu thiếu một cách tường minh.
- Dùng `message` ngắn, có hướng xử lý.

### 13.4. Fail closed và fail open

| Chính sách | Khi app không thể xác minh | Phù hợp khi |
| --- | --- | --- |
| **Fail closed** | Trả fail; Required sẽ chặn merge | Điều kiện pháp lý, bảo mật hoặc release bắt buộc |
| **Fail open** | Không chặn merge, ví dụ check Not required hoặc có quy trình ngoại lệ | Check tư vấn, không phải điều kiện an toàn cốt lõi |

Không nên tự động cho pass khi API timeout hoặc app ném exception nếu check đang bảo vệ một yêu cầu bắt buộc. Nếu nhóm cần cơ chế ngoại lệ, hãy quy định người phê duyệt, thời hạn và bằng chứng; không giấu ngoại lệ trong code.

## 14. Điều tra lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| Không thấy Custom merge checks trong Settings | Chưa cài Forge app có module `bitbucket:mergeCheck` | Kiểm tra app đã install vào workspace | Deploy/cài app đúng workspace |
| Forge install báo insufficient permissions | Đang cài vào personal workspace hoặc thiếu quyền | Xác nhận workspace là shared team workspace | Dùng shared workspace và admin phù hợp |
| App đã cài nhưng không thấy check | Workspace feature chưa Enable hoặc manifest sai module | Workspace settings → Workflow → Custom merge checks | Enable feature, kiểm tra manifest/deploy |
| Check không chạy khi PR được tạo | Target branch không khớp hoặc trigger không phù hợp | Kiểm tra cấu hình branch và `triggers` | Chọn đúng target branch và trigger |
| API Get PR trả 401/403 | Thiếu scope hoặc quyền app | `permissions.scopes`, app installation và response status | Thêm scope tối thiểu cần thiết rồi deploy/cấp quyền lại theo quy trình |
| Check luôn fail dù PR hợp lệ | Logic validation, trường dữ liệu hoặc case sensitivity | Xem function và dữ liệu test | Viết test cho điều kiện biên |
| PR merge bị chặn dù check Not required | Có một cấu hình Required khác ở project/workspace/repository | Rà cả ba cấp và các kết quả độc lập | Điều chỉnh policy tại đúng cấp có thẩm quyền |
| Repo admin không thấy Required | Không có Premium hoặc không đủ quyền | Kiểm tra gói và vai trò admin | Xác nhận điều kiện gói/quyền |
| PR cũ không hiện check | PR tạo trước khi check được bật | Thử kiểm tra luồng merge trong sandbox và quan sát lần chạy đầu | Cho check chạy/đồng bộ, không bỏ qua cảnh báo |
| Check on-merge fail nhưng function không hiện message | Exception hoặc response sai cấu trúc | Xem app logs và function response | Trả `{ success, message }`, xử lý lỗi rõ ràng |
| Người dùng rerun nhưng vẫn fail | Điều kiện thực tế chưa đạt hoặc phụ thuộc ngoài vẫn lỗi | Kiểm tra dữ liệu và log liên quan | Sửa nguyên nhân, không rerun liên tục |
| Check chạy nhiều lần trên một PR | Nhiều trigger hoặc cấu hình ở nhiều cấp | Manifest và workspace/project/repo settings | Giảm trigger hoặc gỡ cấu hình trùng |
| Check đã pass nhưng merge vẫn bị chặn | Built-in merge check, quyền, conflict hoặc custom check khác fail | Merge panel, branch restrictions và quyền | Xử lý tất cả điều kiện còn lại |
| Thay code app nhưng PR vẫn dùng logic cũ | Chưa deploy phiên bản mới vào môi trường đang cài | Forge deployment/environment | Deploy đúng môi trường và xác nhận app version |
| App lỗi làm toàn workspace không merge được | Check Required ở cấp rộng và function đang fail | Xem check nào Required, app health và scope tác động | Khôi phục app; ngoại lệ phải theo quy trình quản trị được phê duyệt |

## 15. Tình huống thực tế: bắt buộc mã công việc trong tiêu đề PR

Nhóm Platform muốn mọi PR vào `main` hoặc `release/*` phải có mã công việc theo mẫu `PAY-123: ...`. Nếu tiêu đề không có mã, reviewer dễ mất liên kết tới yêu cầu và bản ghi thay đổi.

### 15.1. Định nghĩa quy tắc

```text
Check name:       PR title contains work item key
Target branches:  main, release/*
Trigger:          on-merge
Pass condition:   title matches ^[A-Z][A-Z0-9]+-[0-9]+:
Fail message:     Add a work item key, e.g. PAY-123: Fix payment timeout
Required:         Yes (Premium)
Owner:            Platform engineering
```

### 15.2. Logic kiểm tra minh họa

```javascript
const title = String(pr.title ?? "");
const valid = /^[A-Z][A-Z0-9]+-\d+:\s+\S/.test(title);

return {
  success: valid,
  message: valid
    ? "PR title contains a valid work item key."
    : "Use the format PAY-123: Short description."
};
```

Đây chỉ là phần logic minh họa sau khi app đã đọc PR. Regex cần được nhóm thống nhất; nếu project dùng nhiều key như `PAY`, `WEB`, `OPS`, có thể mở rộng theo danh sách được duyệt.

### 15.3. Triển khai

1. Developer tạo Forge app bằng template `bitbucket-merge-check`.
2. Khai báo `read:pullrequest:bitbucket`, module `bitbucket:mergeCheck` và trigger `on-merge`.
3. Viết function lấy PR và kiểm tra title theo regex.
4. Chạy `forge lint`, `forge deploy`, cài app vào workspace sandbox.
5. Workspace admin bật **Workspace settings → Workflow → Custom merge checks**.
6. Repository admin thêm check cho `main` và `release/*`.
7. Nếu có Premium, bật Required sau khi đã thử pass/fail và được phê duyệt.
8. Tạo PR `DRAFT: Fix timeout` và xác nhận fail.
9. Đổi thành `PAY-123: Fix timeout` và xác nhận pass.
10. Xác minh các built-in checks, approvals và branch permissions vẫn được áp dụng.

### 15.4. Kết quả cần đạt

- PR title sai định dạng có thông điệp cụ thể.
- PR title đúng định dạng được check pass.
- Check chỉ chạy trên nhánh đích được cấu hình.
- Nếu Required, fail ngăn merge; nếu Not required, fail chỉ hiển thị thông tin.
- Không cần cấp quyền ghi repository cho app chỉ để kiểm tra tiêu đề.

## 16. Bài thực hành và câu hỏi tự đánh giá

### Bài A — Đọc và giải thích Forge manifest

Dùng manifest mẫu trong bài:

1. Xác định module `bitbucket:mergeCheck`.
2. Chỉ ra module key và function handler.
3. Giải thích scope `read:pullrequest:bitbucket`.
4. Nêu thời điểm function được gọi khi trigger là `on-merge`.
5. Giải thích ý nghĩa của `success` và `message`.

### Bài B — Xây custom merge check trên workspace sandbox

Tạo app `pr-title-validator` theo template chính thức và triển khai check không cho merge PR có `DRAFT` trong title.

- Tạo app và đọc cấu trúc template.
- Khai báo scope và trigger.
- Viết function lấy PR qua REST API.
- Trả kết quả theo `{ success, message }`.
- Deploy và install app.
- Enable Custom merge checks ở workspace.
- Add check cho `main` trong repository sandbox.
- Kiểm tra pass/fail với hai PR thử nghiệm.
- Nếu có Premium, bật Required và xác nhận hành vi chặn merge.

Không thực hiện trên repository sản xuất hoặc bật Required diện rộng khi chưa được owner phê duyệt.

### Bài C — Chọn trigger phù hợp

| Yêu cầu | Trigger đề xuất | Lý do |
| --- | --- | --- |
| Kiểm tra commit mới có tuân thủ quy ước metadata | `on-code-pushed` | Cần phản hồi sau mỗi lần push |
| Đánh giá lại khi reviewer đổi từ Approved sang Changes Requested | `on-reviewer-status-changed` | Điều kiện gắn với trạng thái review |
| Không merge trong khung giờ freeze | `on-merge` | Kiểm tra tại thời điểm merge |
| Kiểm tra sớm sau push và kiểm tra lại cuối cùng | `on-code-pushed` + `on-merge` | Hai thời điểm bảo vệ khác nhau |

Giải thích chi phí và lý do không nên đăng ký tất cả trigger cho mọi check.

### Bài D — Phân tích lỗi

Một check `release-policy` đã được bật ở workspace với trạng thái Required. Repository admin vào Settings và đặt cùng check thành Not required, nhưng PR vẫn bị chặn.

Hãy giải thích:

1. Vì sao cấu hình ở repository không thể tắt yêu cầu kế thừa từ workspace?
2. Tại sao cùng một check có thể xuất hiện nhiều kết quả độc lập?
3. Ai có quyền thay đổi policy ở cấp workspace?
4. Cần kiểm tra điều gì trước khi đề nghị thay đổi chính sách?

### Câu hỏi tự đánh giá

1. Custom merge check được khai báo bằng module Forge nào?
2. Vì sao Forge app phải cài vào shared team workspace?
3. Scope tối thiểu nào được dùng trong ví dụ đọc pull request?
4. Khác biệt giữa `on-code-pushed` và `on-merge` là gì?
5. Vì sao `on-reviewer-status-changed` không chạy chỉ vì thêm reviewer?
6. Event payload chứa những định danh nào?
7. Function phải trả response theo cấu trúc nào?
8. App có cần tự gọi API để lưu kết quả merge check không?
9. Khi nào check fail chỉ hiển thị cảnh báo, khi nào nó chặn merge?
10. Vì sao check Required ở workspace không thể bị vô hiệu hóa ở repository?
11. Cấu hình cùng check ở nhiều cấp ảnh hưởng kết quả PR như thế nào?
12. Nếu function ném exception, Bitbucket xử lý kết quả ra sao?
13. Vì sao cần kiểm tra target branch pattern khi không thấy check chạy?
14. Cần làm gì nếu PR cũ không hiện check ngay sau khi bật?
15. Tại sao app chỉ đọc PR không nên có scope write repository?

**Tiêu chí đạt:** Người học tạo được một Forge custom merge check trong workspace sandbox, cấu hình đúng trigger và target branch, kiểm tra pass/fail, phân biệt Required với Not required, và giải thích được cách kế thừa policy giữa workspace/project/repository.

## 17. Tài liệu tham khảo chính thức

Tài liệu chính thức của Atlassian cho **Bitbucket Cloud** và Forge:

- [Set up and use custom merge checks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/)
- [Bitbucket custom merge check — Forge manifest reference](https://developer.atlassian.com/platform/forge/manifest-reference/modules/bitbucket-merge-check/)
- [Build a pull request title validator with custom merge checks — Forge tutorial](https://developer.atlassian.com/platform/forge/build-a-pull-request-title-validator-with-custom-merge-checks/)
- [Bitbucket modules — Forge](https://developer.atlassian.com/platform/forge/manifest-reference/modules/index-bitbucket/)
- [Integrating with Bitbucket Cloud — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Merge a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Forge CLI — Atlassian Developer](https://developer.atlassian.com/platform/forge/cli-reference/)
- [Forge app security and scopes — Atlassian Developer](https://developer.atlassian.com/platform/forge/manifest-reference/permissions/)

**Ghi nhớ:** Forge app cung cấp **logic**; `bitbucket:mergeCheck` khai báo **trigger**; function trả `{ success, message }`; Bitbucket hiển thị kết quả và áp dụng **Required** theo cấu hình/gói. Hãy thử ở sandbox, kiểm tra cả lỗi app và quyền quản trị, rồi mới áp chính sách bắt buộc lên nhánh phát hành.
