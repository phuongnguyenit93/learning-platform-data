# Rà soát hai vòng với bình luận, nhiệm vụ và cập nhật commit

## Mục tiêu thực hành

Sau bài thực hành, người học có thể:

1. Tạo feature branch, commit thay đổi và mở pull request (PR) trên Bitbucket.
2. Chuẩn bị PR để reviewer hiểu mục tiêu, phạm vi, cách kiểm thử và rủi ro.
3. Thực hiện vòng review thứ nhất bằng inline comments, general comments và tasks.
4. Phân loại feedback theo mức độ ảnh hưởng, trả lời từng nhận xét và cập nhật code bằng commit mới.
5. Theo dõi cách commit mới được thêm vào PR hiện có và cách diff thay đổi giữa hai vòng review.
6. Thực hiện vòng review thứ hai để xác minh từng yêu cầu đã được xử lý.
7. Resolve tasks/comments đúng trách nhiệm, kiểm tra approvals, build status và merge checks.
8. Hoàn tất PR và lưu lại bằng chứng review có thể kiểm toán.

Bài thực hành thuộc chương **Thực hành** của mô-đun **COLLABORATION_BITBUCKET**. Bài tập mô phỏng quy trình cộng tác phát triển trên Bitbucket qua Git branch, pull request, code review, tasks, commit updates và merge checks.

## 1. Bối cảnh và yêu cầu

Một nhóm phát triển đang xây dựng dịch vụ đăng ký tài khoản. Developer A mở PR để thêm chức năng tạo tài khoản. Developer B và C được phân công review. Nhóm yêu cầu mỗi PR phải trải qua hai vòng review:

- **Vòng 1:** reviewer đọc diff, ghi inline comments, tạo tasks cho các vấn đề cần xử lý và thống nhất phạm vi sửa.
- **Vòng 2:** author push các commit sửa lỗi lên cùng source branch; reviewer kiểm tra diff mới, xác minh tasks và cập nhật trạng thái review trước khi merge.

Mục tiêu là luyện tập cách trao đổi có ngữ cảnh và để lại lịch sử thay đổi rõ ràng. Review không kết thúc chỉ vì author trả lời comment; mỗi yêu cầu phải có bằng chứng trong code, test hoặc quyết định kỹ thuật được nhóm chấp thuận.

### Luồng thực hành tổng thể

```mermaid
flowchart TD
    A[Author tạo branch, commit và mở PR] --> B[Reviewer đọc diff vòng 1]
    B --> C[Inline comments và tasks]
    C --> D[Author phản hồi, sửa code và thêm tests]
    D --> E[Push commits lên source branch]
    E --> F[Reviewer đọc diff mới ở vòng 2]
    F --> G{Acceptance criteria đạt?}
    G -- Chưa --> C
    G -- Đạt --> H[Resolve tasks và approve]
    H --> I[Pipeline và merge checks]
    I --> J{Mọi điều kiện đạt?}
    J -- Chưa --> D
    J -- Đạt --> K[Maintainer merge PR]
```

Mỗi lần quay lại vòng sửa, reviewer phải kiểm tra code hiện tại và commit mới. Việc tạo task hoặc reply không tự động chứng minh yêu cầu đã được xử lý.

### 1.1. Vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| Author — Developer A | Tạo branch/PR, mô tả thay đổi, phản hồi feedback, push commits sửa và cập nhật PR |
| Reviewer 1 — Developer B | Review logic, bảo mật, khả năng bảo trì; tạo inline comments/tasks |
| Reviewer 2 — Developer C | Review tests, API behavior và xác minh độc lập ở vòng 2 |
| Maintainer | Kiểm tra merge checks, approvals, pipeline và thực hiện merge theo chính sách |

Trong lớp học, có thể một người luân phiên nhiều vai trò, nhưng cần ghi rõ ai đang hành động trong từng bước. Nếu chỉ có hai học viên, một người làm author và người còn lại làm reviewer; maintainer có thể là giảng viên.

### 1.2. Giả định môi trường

- Một Bitbucket repository sandbox đã được tạo sẵn.
- Người học có quyền tạo branch và pull request.
- Reviewer có quyền đọc source code và comment trên PR.
- Author có quyền push vào source branch.
- Repository có thể chạy pipeline hoặc có một build check tương đương.
- Có thể bật PR tasks/merge checks theo phiên bản Bitbucket và cấu hình của instance.

Tên menu và khả năng task/merge check có thể khác giữa Bitbucket Cloud và Data Center, cũng như theo phiên bản. Dùng chức năng tương đương đang được administrator bật trên sandbox. Không thay đổi branch permissions hoặc merge policy của repository production để hoàn thành bài.

### 1.3. Quy ước branch và commit

| Thành phần | Quy ước dùng trong lab |
| --- | --- |
| Base branch | **main** |
| Feature branch | **feature/account-registration-review** |
| PR title | **Add account registration service** |
| Commit vòng đầu | **feat: add account registration flow** |
| Commit sửa vòng 1 | **fix: address account review feedback** |
| Commit bổ sung tests | **test: cover account registration validation** |

Tên branch và commit message là quy ước của bài tập. Nhóm thực tế có thể dùng Jira issue key, ticket ID hoặc naming convention khác.

## 2. Chuẩn bị repository và thay đổi cần review

### 2.1. Kiểm tra repository local

Author mở terminal trong bản clone của repository sandbox:

```bash
git status --short --branch
git remote -v
git fetch origin
git switch main
git pull --ff-only origin main
```

Kết quả mong đợi:

- Working tree sạch trước khi bắt đầu.
- Remote origin trỏ tới repository sandbox đúng.
- Local main đã cập nhật với origin/main.
- Không có thay đổi chưa commit từ bài tập trước.

Nếu working tree không sạch, kiểm tra từng file và commit/stash theo hướng dẫn của giảng viên. Không dùng git reset --hard hoặc git clean -fd để xóa thay đổi mà chưa xác định owner.

### 2.2. Tạo feature branch

```bash
git switch -c feature/account-registration-review
```

Kiểm tra branch:

```bash
git branch --show-current
```

Mọi thay đổi của bài thực hành được commit trên feature branch. Không commit trực tiếp lên main.

### 2.3. Code ban đầu của PR

Giảng viên cung cấp hoặc author tạo một thay đổi tương đương đoạn code sau trong file **src/account-service.js**:

```javascript
export async function registerAccount(input, dependencies) {
  const email = input.email.trim().toLowerCase();
  console.log("Registering account", email, input.password);

  const account = await dependencies.accountRepository.create({
    email,
    password: input.password
  });

  return account;
}
```

Đây là code cố ý để reviewer tìm ra một số vấn đề. Không dùng đoạn code này trong production. Các vấn đề được cài vào để tạo ngữ cảnh cho review:

- Không kiểm tra input, email hoặc password trước khi gọi trim().
- Password được ghi vào application log.
- Password thô được chuyển thẳng xuống repository.
- Hàm trả toàn bộ object từ persistence layer, có thể làm lộ trường nội bộ.
- Chưa có unit tests cho input hợp lệ và không hợp lệ.

Trong dự án thực tế, cách hash password, validation schema, API response và logging phải tuân theo kiến trúc và thư viện chuẩn của nhóm. Lab chỉ yêu cầu nhận diện và thảo luận các rủi ro, không bắt buộc dùng một thuật toán hoặc framework cụ thể.

### 2.4. Tạo commit đầu tiên

Sau khi thêm code:

```bash
git status --short
git diff --check
git diff
git add src/account-service.js
git commit -m "feat: add account registration flow"
git push -u origin feature/account-registration-review
```

Trước khi push, author phải tự kiểm tra diff và bảo đảm không đưa secret, .env, private key, file cấu hình local hoặc dữ liệu người dùng vào commit.

### 2.5. Tạo pull request

Trên Bitbucket:

1. Mở repository sandbox.
2. Chọn **Create pull request**.
3. Source branch: **feature/account-registration-review**.
4. Destination branch: **main**.
5. Đặt title **Add account registration service**.
6. Thêm reviewers Developer B và Developer C.
7. Điền mô tả PR theo mẫu ở phần tiếp theo.
8. Tạo PR và kiểm tra source/destination branch hiển thị chính xác.

Không tạo PR từ main sang chính main, và không chọn nhầm branch của một bài lab khác.

## 3. Chuẩn bị PR để review hiệu quả

### 3.1. Mẫu mô tả PR

Author điền nội dung tương tự:

```markdown
## Mục tiêu
Thêm luồng đăng ký tài khoản bằng email và password.

## Thay đổi
- Chuẩn hóa email.
- Gọi account repository để tạo tài khoản.
- Trả kết quả tạo tài khoản cho caller.

## Kiểm thử
- [ ] Unit tests
- [ ] Validation tests
- [ ] Kiểm tra không ghi password vào log
- [ ] Kiểm tra response không lộ trường nội bộ

## Rủi ro cần reviewer chú ý
- Validation input.
- Xử lý password và dữ liệu nhạy cảm.
- Hình dạng object trả về từ persistence layer.

## Liên kết
- Issue: <ISSUE_KEY>
```

Đây là mô tả khởi đầu. Vì code đầu tiên cố ý chưa hoàn chỉnh, author không được đánh dấu tests là đã chạy nếu chưa có kết quả.

### 3.2. Checklist trước khi yêu cầu review

- PR có đúng source và destination branch.
- Title mô tả thay đổi cụ thể.
- Description nêu mục tiêu, phạm vi, test và rủi ro.
- Diff không chứa file build, log, secret hoặc thay đổi ngoài phạm vi.
- Có reviewer phù hợp.
- Pipeline/build status được khởi chạy nếu repository cấu hình tự động.
- PR chưa được merge.

### 3.3. Phân biệt các vùng trao đổi trong PR

| Vùng trao đổi | Dùng khi nào | Ví dụ |
| --- | --- | --- |
| General PR comment | Trao đổi về mục tiêu, kiến trúc hoặc phạm vi toàn PR | “Response contract cần được thống nhất với API layer.” |
| Inline comment | Nhận xét gắn với dòng code cụ thể | “Không ghi password vào log tại dòng này.” |
| Task | Yêu cầu có hành động cần hoàn tất và theo dõi trạng thái | “Loại bỏ password khỏi log và thêm test bảo đảm không log credential.” |
| Review approval/request changes | Kết luận của reviewer theo quy trình nhóm | Approve hoặc yêu cầu sửa trước khi merge |

Không biến mọi câu hỏi thành task. Task nên đại diện cho một việc cần được thực hiện hoặc một quyết định phải được chốt. Một comment có thể chỉ nhằm làm rõ ý đồ và không nhất thiết chặn merge.

## 4. Vòng review thứ nhất — Reviewer đọc diff và tạo feedback

### 4.1. Reviewer mở PR và đọc tổng thể

Developer B:

1. Mở PR **Add account registration service**.
2. Kiểm tra source branch, destination branch và commit list.
3. Đọc description để hiểu mục tiêu.
4. Mở tab **Diff** hoặc **Files changed**.
5. Đọc code theo luồng input → validation → persistence → response.
6. Kiểm tra build/pipeline status và test evidence.
7. Ghi lại vấn đề trước khi bình luận để tránh comment rời rạc.

Reviewer nên đánh giá:

- Correctness: code xử lý input và lỗi như thế nào?
- Security: credential/PII có bị log hoặc trả ra ngoài không?
- Reliability: lỗi repository hoặc dependency được xử lý ra sao?
- Maintainability: code có tuân theo convention của dự án không?
- Testability: hành vi quan trọng đã có test chưa?
- Compatibility: response/API contract có thay đổi ngoài dự kiến không?

### 4.2. Bình luận inline số 1 — Không ghi password vào log

Tại dòng:

```javascript
console.log("Registering account", email, input.password);
```

Reviewer B thêm inline comment:

```text
Blocking / Security:
Không ghi password hoặc credential vào application log. Log có thể được
forward tới hệ thống tập trung và được nhiều người truy cập. Hãy chỉ log
event không nhạy cảm, ví dụ account registration started hoặc request ID.
Thêm test xác nhận password không xuất hiện trong log output.
```

Nếu giao diện hỗ trợ task từ comment, reviewer tạo task:

```text
Task: Remove password from registration logs
Priority: High
Acceptance criteria:
- Password và credential không được log.
- Log vẫn đủ thông tin correlation bằng request ID.
- Unit test chứng minh logger không nhận password.
```

Task này phải được theo dõi tới khi có commit sửa và test evidence.

Nếu giao diện của instance không có trường Priority/assignee riêng, ghi mức độ, owner và acceptance criteria ngay trong nội dung task. Không giả định mọi phiên bản Bitbucket đều có cùng cấu trúc task metadata.

### 4.3. Bình luận inline số 2 — Password không được lưu dạng plaintext

Tại dòng:

```javascript
password: input.password
```

Reviewer B thêm inline comment:

```text
Blocking / Security:
Không chuyển password thô vào persistence layer. Sử dụng password hashing
service đã được tổ chức phê duyệt và chỉ lưu password hash. Không tự viết
thuật toán hash trong PR này.
```

Tạo task:

```text
Task: Hash password before persistence
Priority: High
Acceptance criteria:
- Password hasher được inject từ dependency theo pattern của dự án.
- Repository chỉ nhận password hash.
- Không có password thô trong object lưu trữ.
- Có test kiểm tra hasher được gọi và raw password không được persist.
```

Task có thể được giao cho author của PR. Nếu tổ chức dùng task assignee, chọn đúng người chịu trách nhiệm; không gán task cho reviewer chỉ để làm task biến mất khỏi danh sách.

### 4.4. Bình luận inline số 3 — Validate input

Tại dòng:

```javascript
const email = input.email.trim().toLowerCase();
```

Reviewer C thêm comment:

```text
Medium:
Nếu input hoặc email bị thiếu/null, lời gọi trim() sẽ throw lỗi không có
ngữ cảnh. Hãy validate input trước khi chuẩn hóa và trả lỗi validation
nhất quán với API contract.
```

Tạo task:

```text
Task: Validate registration input
Priority: Medium
Acceptance criteria:
- Reject input null/undefined.
- Reject email rỗng hoặc sai định dạng theo validator của dự án.
- Reject password không đáp ứng policy.
- Unit tests bao phủ các trường hợp không hợp lệ.
```

### 4.5. Bình luận general — Response contract

Reviewer C thêm general PR comment:

```text
Hàm đang trả trực tiếp object từ accountRepository. Hãy xác nhận response
contract của API và chỉ trả các field được phép công khai (ví dụ id, email).
Không để hash, internal flags hoặc metadata persistence lọt ra ngoài.
```

Nếu đây là yêu cầu bắt buộc của API contract, có thể tạo task riêng. Nếu contract đã được xác định ở nơi khác, đính kèm issue/spec liên quan để author có thể đối chiếu.

### 4.6. Reviewer kết luận vòng 1

Reviewer B và C:

- Đánh dấu các comment đã đọc/đã gửi theo khả năng của giao diện.
- Tạo tasks cho các yêu cầu cần theo dõi.
- Chọn **Request changes** hoặc trạng thái tương đương theo workflow của nhóm.
- Không approve PR khi còn vấn đề blocking.
- Ghi rõ các vấn đề nào là blocking và vấn đề nào là suggestion.

Trạng thái mong đợi sau vòng 1:

| Hạng mục | Trạng thái |
| --- | --- |
| Password logging | Task mở — High |
| Plaintext password persistence | Task mở — High |
| Input validation | Task mở — Medium |
| Response contract | Cần author xác nhận/điều chỉnh |
| Review outcome | Changes requested |
| PR merge | Chưa được phép |

## 5. Author xử lý feedback sau vòng 1

### 5.1. Đọc và phân loại toàn bộ feedback

Developer A mở PR và đọc:

1. General comments.
2. Inline comments trong diff.
3. Tasks chưa hoàn tất.
4. Review status của từng reviewer.
5. Build/pipeline status.

Author lập bảng theo dõi:

| ID | Feedback | Loại | Mức độ | Hành động dự kiến |
| --- | --- | --- | --- | --- |
| R1 | Không log password | Inline + task | High | Bỏ credential khỏi log, dùng request ID |
| R2 | Hash password trước persistence | Inline + task | High | Inject password hasher, chỉ persist hash |
| R3 | Validate email/password | Inline + task | Medium | Thêm validation và tests |
| R4 | Không trả object persistence trực tiếp | General comment | Medium | Map sang public response DTO |

Nếu author không đồng ý một nhận xét, phải trả lời bằng lý do kỹ thuật, test hoặc liên kết spec. Không đóng task bằng cách chỉ reply “done”.

### 5.2. Phản hồi reviewer trong PR

Ví dụ phản hồi:

```text
R1: Đồng ý. Tôi đã bỏ password khỏi log và chỉ ghi request ID.
R2: Đồng ý. Tôi dùng passwordHasher được inject theo pattern của service.
R3: Đồng ý. Tôi bổ sung validation và test cho email/password không hợp lệ.
R4: Đồng ý. Tôi trả AccountResponse chỉ gồm id và email.
```

Nếu một yêu cầu không thể xử lý trong phạm vi PR, author nêu rõ:

- Vì sao không xử lý tại đây.
- Issue hoặc PR riêng sẽ giải quyết vấn đề.
- Reviewer/maintainer nào đã đồng ý với cách tách phạm vi.

### 5.3. Cập nhật code

Ví dụ code sau khi sửa (tên validator, error type và password hasher cần thay theo thư viện/pattern của dự án):

```javascript
export async function registerAccount(input, dependencies) {
  if (!input || typeof input.email !== "string" ||
      typeof input.password !== "string") {
    throw new ValidationError("Email and password are required");
  }

  const email = input.email.trim().toLowerCase();
  if (!dependencies.emailValidator.isValid(email)) {
    throw new ValidationError("Email is invalid");
  }

  if (!dependencies.passwordPolicy.isValid(input.password)) {
    throw new ValidationError("Password does not meet policy");
  }

  const passwordHash = await dependencies.passwordHasher.hash(input.password);
  const stored = await dependencies.accountRepository.create({
    email,
    passwordHash
  });

  dependencies.logger.info("Account registration completed", {
    requestId: input.requestId
  });

  return {
    id: stored.id,
    email: stored.email
  };
}
```

Điểm cần kiểm tra:

- Validator được dùng theo contract của dự án, không tự tạo regex email quá đơn giản nếu đã có thư viện chuẩn.
- Password policy được tái sử dụng từ identity/authentication module.
- passwordHasher là dependency được inject; không tự thiết kế cryptographic primitive.
- Repository chỉ nhận passwordHash.
- Logger không nhận input.password hoặc passwordHash.
- Response chỉ chứa field public.
- Error handling tuân theo API convention hiện tại.

### 5.4. Bổ sung unit tests

Các test cases tối thiểu:

| Test case | Kết quả mong đợi |
| --- | --- |
| Input là null | Validation error |
| Email không có | Validation error |
| Email chỉ có whitespace | Validation error |
| Email sai định dạng | Validation error |
| Password không đạt policy | Validation error |
| Input hợp lệ | Account được tạo |
| Password hợp lệ | Hasher được gọi |
| Persistence | Chỉ nhận password hash |
| Logging | Không log raw password hoặc hash |
| Response | Chỉ chứa id và email public |
| Repository throw error | Error được xử lý theo service convention |

Ví dụ test assertion dạng pseudocode:

```javascript
expect(accountRepository.create).toHaveBeenCalledWith(
  expect.objectContaining({
    email: "dev@example.com",
    passwordHash: "hashed-value"
  })
);

expect(logger.info).not.toHaveBeenCalledWith(
  expect.anything(),
  expect.objectContaining({ password: rawPassword })
);

expect(result).toEqual({
  id: "account-123",
  email: "dev@example.com"
});
```

Đây là minh họa về ý tưởng assertion. Học viên cần viết test theo framework thực tế và kiểm tra logger spy có bao phủ mọi log level được dùng trong code.

### 5.5. Chạy kiểm tra local

Ví dụ:

```bash
npm test -- --runInBand
npm run lint
git diff --check
git status --short
```

Thay lệnh theo package manager và scripts của repository. Không ghi PASS trong PR description nếu command chưa chạy thành công. Nếu test cần service phụ trợ, ghi rõ môi trường và cách chạy.

### 5.6. Tạo commit sửa vòng 1

```bash
git add src/account-service.js
git commit -m "fix: address account review feedback"
```

### 5.7. Tạo commit tests

```bash
git add test/account-service.test.js
git commit -m "test: cover account registration validation"
```

Tên test file chỉ là ví dụ; sử dụng đúng test structure của repository sandbox.

### 5.8. Push cập nhật lên source branch

```bash
git push origin feature/account-registration-review
```

Push lên đúng source branch của PR. Bitbucket sẽ cập nhật commit list và diff của PR hiện có. Author không cần tạo PR thứ hai cho cùng thay đổi.

Sau push:

1. Mở lại PR.
2. Xác nhận hai commit mới xuất hiện.
3. Xem diff mới và kiểm tra file thay đổi.
4. Cập nhật phần Testing trong description.
5. Trả lời từng comment/task bằng commit hoặc test evidence.
6. Giữ task ở trạng thái mở nếu reviewer chưa xác minh theo workflow nhóm.

## 6. Vòng review thứ hai — Reviewer xác minh commit mới

### 6.1. Reviewer không chỉ đọc lời phản hồi

Developer B/C mở lại PR và:

1. Kiểm tra commit mới trong source branch.
2. Xem diff giữa destination branch và source branch hiện tại.
3. Dùng commit list để xác định thay đổi nào được thêm sau vòng 1.
4. Mở từng inline comment/task trước đó.
5. Đối chiếu acceptance criteria với code và tests.
6. Chạy hoặc xem kết quả pipeline.
7. Kiểm tra xem commit mới có vô tình tạo regression hay thay đổi ngoài phạm vi không.

Reviewer cần nhớ: diff PR là trạng thái hiện tại của source branch so với destination branch. Một comment có thể được hiển thị ở vị trí cũ, outdated hoặc được chuyển sang diff mới tùy phiên bản và mức thay đổi của file. Hãy đọc code mới thay vì chỉ dựa vào vị trí comment cũ.

### 6.2. Xác minh task R1 — Password logging

Reviewer kiểm tra:

- Không có log argument chứa input.password.
- Không có log argument chứa passwordHash.
- Correlation vẫn có thể thực hiện bằng request ID hoặc identifier an toàn.
- Test kiểm tra log output đã được thêm và chạy thành công.

Nếu đạt, reviewer resolve task/comment theo quyền và quy trình của instance. Nếu chưa đạt, thêm comment mới gắn với dòng code hiện tại và để task mở.

### 6.3. Xác minh task R2 — Password hashing

Reviewer kiểm tra:

- Password hasher được inject từ dependency.
- Raw password chỉ tồn tại trong phạm vi xử lý cần thiết và không được persist/log.
- Repository nhận trường hash, không nhận password thô.
- Test xác nhận password hasher được gọi.
- Không có thuật toán hash tự viết hoặc cấu hình yếu được thêm vào PR.

Nếu ứng dụng đã có authentication module, kiểm tra PR tái sử dụng module đó thay vì thêm cơ chế hash thứ hai.

### 6.4. Xác minh task R3 — Validation

Reviewer kiểm tra:

- Null/undefined input được xử lý.
- Email được trim/normalize theo convention.
- Email rỗng/sai định dạng bị từ chối.
- Password policy được kiểm tra.
- Tests bao phủ boundary cases.
- Error trả về không làm lộ dữ liệu nhạy cảm.

Nếu validation phụ thuộc một thư viện hoặc service chuẩn, kiểm tra code dùng đúng shared component.

### 6.5. Xác minh comment R4 — Response contract

Reviewer xác minh response chỉ trả các field public được API contract cho phép. Không trả trực tiếp object persistence nếu object đó có thể chứa:

- Password hash.
- Internal status/flags.
- Database metadata.
- Audit fields không dành cho client.
- Secret hoặc dữ liệu cá nhân không cần thiết.

Nếu API contract yêu cầu thêm field, cập nhật spec/test hoặc dẫn tới issue đã được maintainer chấp thuận.

### 6.6. Comment vòng 2 và resolve tasks

Ví dụ reviewer trả lời:

```text
R1 — Verified: password và passwordHash không xuất hiện trong log.
Test account registration logger passed.

R2 — Verified: service dùng injected passwordHasher và repository nhận
passwordHash. Không thấy raw password được persist.

R3 — Verified: validation cases đã có unit tests và test suite passed.

R4 — Verified: response mapping chỉ trả id và email theo contract.
```

Khi mọi acceptance criteria đạt:

- Reviewer resolve task/comment nếu có quyền và trách nhiệm.
- Reviewer cập nhật review outcome theo quy trình của nhóm.
- Nếu có reviewer khác sở hữu task, phối hợp để người đó xác nhận/resolve.
- Không resolve task chỉ vì author đã reply.

### 6.7. Kết luận vòng 2

Reviewer chỉ approve khi:

- Các task blocking đã được xác minh và resolve.
- Comment cần hành động đã được giải quyết hoặc có quyết định kỹ thuật được ghi lại.
- Pipeline/build checks đạt.
- Không có regression mới trong diff.
- Reviewer có đủ quyền và thông tin để đưa ra approval.

Trạng thái mong đợi:

| Hạng mục | Kết quả vòng 2 |
| --- | --- |
| R1 — Không log credential | Verified, resolved |
| R2 — Hash password | Verified, resolved |
| R3 — Input validation | Verified, resolved |
| R4 — Public response contract | Verified |
| Unit tests | Passed |
| Pipeline/build | Passed |
| Review outcome | Approved theo policy |

## 7. Kiểm tra merge readiness và hoàn tất PR

### 7.1. Checklist trước merge

Maintainer kiểm tra:

- PR vẫn trỏ từ feature branch tới đúng base branch.
- Source branch chứa các commit đã review.
- Required reviewers đã approve theo chính sách.
- Không còn unresolved tasks bắt buộc.
- Required build/Pipeline status đã thành công.
- Merge checks khác (nếu có) đã đạt.
- Không có conflict với destination branch.
- PR description và issue link đầy đủ.
- Không có thay đổi ngoài phạm vi hoặc secret bị commit.

### 7.2. Merge checks

Tùy phiên bản/cấu hình Bitbucket, administrator có thể yêu cầu:

- Số lượng approvals tối thiểu.
- Không còn tasks chưa resolve.
- Build phải thành công.
- Không có merge conflicts.
- Các merge checks tùy chỉnh từ plugin hoặc policy của tổ chức.

Không giả định mọi instance có cùng tên check hoặc cùng UI. Maintainer cần đọc trạng thái merge checks trên PR và xác minh policy đang áp dụng cho repository/branch.

### 7.3. Merge PR

Khi mọi điều kiện đạt:

1. Maintainer xác nhận source branch là branch đã review.
2. Chọn merge strategy theo policy của nhóm (merge commit, squash hoặc fast-forward nếu được hỗ trợ).
3. Merge PR.
4. Kiểm tra PR chuyển sang trạng thái merged.
5. Xác minh commit/merge result xuất hiện trên destination branch.
6. Xóa feature branch nếu policy cho phép và không còn pipeline/release phụ thuộc.

Không xóa branch trước khi xác minh merge hoàn tất. Nếu PR không đủ điều kiện, ghi rõ check nào còn thiếu và giao owner xử lý.

### 7.4. Cập nhật sau merge

Author hoặc maintainer:

```bash
git switch main
git pull --ff-only origin main
git branch --show-current
```

Nếu repository dùng squash merge, commit hash trên main có thể khác các commit trên feature branch. Điều đó không có nghĩa PR mất lịch sử; kiểm tra merge result trên Bitbucket.

## 8. Theo dõi lịch sử review và bằng chứng

### 8.1. Bằng chứng cần lưu

| Bằng chứng | Điều cần chứng minh |
| --- | --- |
| PR URL/ID | Xác định chính xác pull request |
| Source/destination branch | PR review đúng phạm vi |
| Vòng 1 comments | Reviewer đã chỉ ra vấn đề và vị trí |
| Tasks tạo ở vòng 1 | Có action items theo dõi được |
| Author replies | Author phản hồi từng yêu cầu |
| Commit list | Có commit sửa sau vòng 1 |
| Vòng 2 review | Reviewer đã kiểm chứng thay đổi |
| Task resolution | Acceptance criteria đã đạt |
| Approvals | Reviewer đưa ra quyết định |
| Pipeline/build status | Chất lượng thay đổi được kiểm tra tự động |
| Merge result | Thay đổi được tích hợp theo policy |

Không chỉ chụp màn hình một trạng thái “Approved”. Cần bảo đảm có thể lần theo comment → task → commit → re-review → resolution.

### 8.2. Mẫu review log

```text
PR_ID:
PR_URL:
AUTHOR:
REVIEWERS:
SOURCE_BRANCH:
DESTINATION_BRANCH:

ROUND_1_STARTED_AT:
ROUND_1_REVIEWERS:
ROUND_1_COMMENTS:
ROUND_1_TASKS:
ROUND_1_OUTCOME:

AUTHOR_RESPONSE_AT:
FIX_COMMITS:
TEST_COMMANDS:
TEST_RESULTS:

ROUND_2_STARTED_AT:
ROUND_2_REVIEWERS:
TASKS_VERIFIED:
TASKS_RESOLVED:
ROUND_2_OUTCOME:

MERGE_CHECKS:
PIPELINE_STATUS:
MERGED_BY:
MERGED_AT:
MERGE_COMMIT:
FOLLOW_UP_ISSUES:
```

Ghi timestamp theo timezone thống nhất của tổ chức. Nếu lưu log vào ticket/wiki, không đưa private key, token hoặc nội dung nhạy cảm vào đó.

## 9. Quy tắc giao tiếp trong code review

### 9.1. Comment có thể hành động

Comment tốt:

- Chỉ ra vị trí và hành vi cụ thể.
- Giải thích tác động hoặc rủi ro.
- Đưa ra hướng xử lý hoặc tiêu chí chấp nhận.
- Phân biệt yêu cầu bắt buộc và gợi ý.
- Dùng ngôn ngữ tôn trọng, tập trung vào code.

Comment kém:

- “Code này sai.”
- “Sửa đi.”
- “Không thích cách viết này.”
- “Làm giống project khác” nhưng không dẫn ra pattern hoặc ví dụ.

### 9.2. Phân loại mức độ

| Mức độ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Blocking / High | Rủi ro bảo mật, mất dữ liệu, lỗi chức năng nghiêm trọng; phải xử lý trước merge | Log password, lưu password plaintext |
| Medium | Có thể gây lỗi hoặc làm API khó bảo trì; cần xử lý hoặc có quyết định chấp thuận | Thiếu validation, response contract chưa rõ |
| Low / Suggestion | Cải thiện readability hoặc consistency, không chặn merge trừ khi policy yêu cầu | Đặt tên biến rõ hơn |
| Question | Cần giải thích ý đồ hoặc xác nhận behavior | “Trường này có nullable theo API spec không?” |

Tên priority và review state có thể khác trong Bitbucket. Dùng mức độ theo convention của nhóm và ghi rõ trong nội dung comment.

### 9.3. Author phản hồi feedback

Author nên:

- Trả lời từng comment, không gộp nhiều vấn đề thành một câu chung chung.
- Nêu commit hash hoặc file/dòng đã sửa khi phù hợp.
- Dẫn test evidence.
- Giải thích nếu không đồng ý, kèm lý do và spec.
- Không tự đánh dấu task đã hoàn tất nếu workflow yêu cầu reviewer xác nhận.
- Yêu cầu reviewer re-review sau khi push commit mới.

### 9.4. Reviewer phản hồi vòng 2

Reviewer nên:

- Đọc diff hiện tại, không chỉ xem commit message.
- Kiểm tra thay đổi trong bối cảnh code xung quanh.
- Xác minh tests đã thực sự chạy.
- Re-open hoặc tạo comment mới nếu vấn đề cũ vẫn tồn tại.
- Resolve task khi acceptance criteria đạt.
- Thu hồi approval hoặc yêu cầu review lại nếu có commit mới làm thay đổi code sau khi approve, tùy policy của nhóm.

## 10. Xử lý tình huống phát sinh trong hai vòng review

### 10.1. Author push commit mới nhưng PR không đổi

Kiểm tra:

1. Commit được tạo trên đúng source branch?
2. Push thành công tới remote đúng?
3. PR đang theo dõi đúng source branch?
4. Commit có xuất hiện trong remote branch log không?
5. PR có đang bị giới hạn bởi quyền hoặc fork relationship không?

Lệnh kiểm tra:

```bash
git status --short --branch
git log --oneline --decorate -5
git push -u origin feature/account-registration-review
git ls-remote --heads origin feature/account-registration-review
```

### 10.2. Reviewer không thấy nút tạo task

Có thể:

- Phiên bản Bitbucket không hỗ trợ task theo cách minh họa.
- Tính năng task bị tắt hoặc giao diện khác.
- Reviewer không có quyền comment/review cần thiết.
- Comment được tạo ở vị trí không hỗ trợ task.

Dùng comment thường và ghi action item trong PR description hoặc issue liên kết nếu instance không có task feature. Không tạo một issue giả chỉ để thay thế task nếu nhóm không dùng workflow đó.

### 10.3. Task đã resolve nhưng reviewer chưa xác nhận

Không dựa vào trạng thái task đơn lẻ. Mở code diff và kiểm tra acceptance criteria. Nếu task được resolve nhầm, reviewer có thể mở lại hoặc tạo comment mới theo quyền và workflow của instance.

### 10.4. Commit mới làm thay đổi code đã approve

Approval có thể còn hiệu lực hoặc bị reset tùy merge checks và cấu hình. Maintainer phải kiểm tra trạng thái approval hiện tại và chính sách approval reset on source branch update nếu instance hỗ trợ. Nếu có thay đổi logic sau approval, yêu cầu re-review để bảo đảm reviewer đã xem code cuối cùng.

### 10.5. Pipeline đỏ sau khi author cập nhật

- Mở pipeline run mới nhất.
- Xác định lỗi nằm trong code, test, dependency hay môi trường runner.
- Không dựa vào pipeline xanh của commit cũ nếu source branch đã có commit mới.
- Sửa lỗi, push commit mới và đợi pipeline tương ứng hoàn tất.
- Ghi kết quả trong PR và yêu cầu reviewer xác minh lại khi cần.

### 10.6. Có merge conflict

Author cập nhật feature branch theo workflow của nhóm:

```bash
git fetch origin
git switch feature/account-registration-review
git merge origin/main
```

Giải quyết conflict, chạy tests, commit merge resolution và push. Nếu nhóm dùng rebase, thực hiện theo policy và phối hợp reviewer trước khi force-push. Không force-push branch dùng chung nếu chưa được cho phép.

## 11. Bài tập mở rộng

### 11.1. Thêm reviewer thứ ba

Giao reviewer thứ ba kiểm tra:

- API compatibility.
- Error response consistency.
- Observability và request correlation.
- Có vô tình log PII hoặc internal identifiers không?

Reviewer thứ ba phải đọc PR hiện tại và ghi feedback độc lập; không chỉ copy nhận xét của hai reviewer trước.

### 11.2. Mô phỏng comment outdated

1. Reviewer comment vào một dòng trong vòng 1.
2. Author sửa hoặc di chuyển đoạn code đó trong commit mới.
3. Reviewer mở lại comment cũ.
4. Kiểm tra giao diện hiển thị comment như outdated, relocated hoặc gắn với diff cũ.
5. Reviewer xác minh code mới và phản hồi bằng comment hiện tại nếu cần.

### 11.3. Thêm merge check

Nếu administrator cấp quyền trên sandbox:

- Yêu cầu ít nhất một approval.
- Yêu cầu build/pipeline thành công.
- Yêu cầu tất cả tasks phải được resolve nếu phiên bản/policy hỗ trợ.
- Tạo một PR thử không đạt một check để quan sát trạng thái blocked.
- Hoàn tất check còn thiếu và quan sát PR trở nên mergeable.

Chỉ cấu hình trên repository lab được phép. Nếu người học không có quyền administrator, ghi lại đề xuất cấu hình và nhờ giảng viên trình diễn.

## 12. Sản phẩm cần nộp

Mỗi nhóm nộp:

1. PR đã trải qua hai vòng review trên repository sandbox.
2. Link PR và tên author/reviewers.
3. Ít nhất ba inline comments có ngữ cảnh.
4. Ít nhất ba tasks (nếu instance hỗ trợ) với acceptance criteria.
5. Author replies cho từng comment/task.
6. Commit list thể hiện thay đổi sau vòng 1.
7. Test output hoặc pipeline run tương ứng với commit mới nhất.
8. Bằng chứng reviewer đã xác minh và resolve tasks.
9. Review log theo mẫu ở phần 8.
10. PR merged theo merge policy hoặc ghi rõ check còn thiếu và lý do chưa merge.

Nếu instance không hỗ trợ PR tasks, nộp comment/action-item log tương đương và ghi rõ giới hạn của phiên bản/cấu hình.

## 13. Rubric đánh giá

| Tiêu chí | Điểm | Mô tả đạt |
| --- | ---: | --- |
| PR setup | 10 | Đúng branch, title, description, reviewers |
| Chất lượng review vòng 1 | 20 | Inline comments cụ thể, đúng vị trí, phân loại mức độ |
| Tasks/action items | 15 | Task có owner, priority và acceptance criteria rõ |
| Author response | 10 | Phản hồi từng ý, giải thích quyết định, không bỏ sót feedback |
| Commit updates | 15 | Commit có phạm vi rõ, push đúng source branch, PR diff cập nhật |
| Review vòng 2 | 15 | Reviewer xác minh code/tests và resolve task đúng trách nhiệm |
| Merge readiness | 10 | Approvals, pipeline, merge checks và branch status đạt |
| Audit evidence | 5 | Review log đủ để truy vết comment → task → commit → resolution |
| **Tổng** | **100** | |

### Điều kiện không đạt

Không đạt bài thực hành nếu:

- Merge PR khi còn task blocking chưa xử lý.
- Reviewer approve mà không đọc diff cập nhật sau vòng 1.
- Author chỉ reply “fixed” nhưng không có commit/test evidence.
- Commit mới được push lên branch khác với source branch của PR.
- Pipeline xanh của commit cũ bị dùng làm bằng chứng cho commit mới.
- Private key, token hoặc secret được commit vào repository.
- Reviewer resolve task mà không xác minh acceptance criteria.

## 14. Câu hỏi tự kiểm tra

**1. Vì sao phải dùng feature branch trong bài thực hành?**  
Để cô lập thay đổi, tạo source branch cho PR và giữ destination branch ổn định trong quá trình review.

**2. Pull request kết nối những gì?**  
Nó đề xuất tích hợp thay đổi từ source branch vào destination branch và cung cấp nơi review, thảo luận, kiểm tra và quyết định merge.

**3. Inline comment khác general comment thế nào?**  
Inline comment gắn với dòng/diff cụ thể; general comment trao đổi về toàn PR hoặc chủ đề không gắn với một dòng.

**4. Khi nào nên tạo task từ comment?**  
Khi nhận xét cần một hành động có thể theo dõi và có tiêu chí hoàn tất.

**5. Comment hỏi làm rõ có nhất thiết phải là task không?**  
Không. Câu hỏi có thể được trả lời trực tiếp nếu không yêu cầu một thay đổi cần theo dõi.

**6. Vòng review thứ nhất cần tạo ra điều gì?**  
Danh sách feedback rõ vị trí, mức độ, task/acceptance criteria và kết luận review.

**7. Vì sao reviewer cần nêu mức độ blocking?**  
Để author biết vấn đề nào phải sửa trước merge và vấn đề nào là suggestion.

**8. Author có thể chỉ reply “fixed” để đóng task không?**  
Không. Cần có code/commit/test evidence và reviewer xác minh theo workflow.

**9. Commit mới được push lên source branch thì PR có cần tạo lại không?**  
Không. PR hiện có tự cập nhật commit list và diff của source branch.

**10. Vì sao phải kiểm tra branch trước khi push?**  
Để bảo đảm commit sửa được đưa vào đúng PR và không vô tình cập nhật branch khác.

**11. git diff --check giúp gì trước commit?**  
Phát hiện whitespace errors và một số lỗi định dạng diff cơ bản.

**12. Vì sao không ghi password vào log?**  
Log có thể được lưu lâu, forward hoặc cấp quyền cho nhiều người; credential trong log làm tăng nguy cơ lộ tài khoản.

**13. Vì sao không lưu password dạng plaintext?**  
Nếu database bị lộ, password thô có thể bị sử dụng trực tiếp; hệ thống phải dùng password hashing service được phê duyệt.

**14. Vì sao nên inject password hasher?**  
Để tái sử dụng implementation/policy bảo mật của hệ thống, dễ kiểm thử và tránh tự viết cryptographic primitive.

**15. Vì sao cần validate input trước khi gọi trim()?**  
Vì input/email có thể null hoặc không phải string, gây runtime exception thiếu ngữ cảnh.

**16. Vì sao không trả trực tiếp object từ repository?**  
Object persistence có thể chứa hash, flags, metadata hoặc dữ liệu nội bộ không được phép trả cho client.

**17. Test nào chứng minh không log credential?**  
Test kiểm tra logger không nhận raw password hoặc password hash trong arguments/log output.

**18. Vòng review thứ hai cần kiểm tra gì?**  
Commit mới, diff hiện tại, acceptance criteria của từng task, tests, pipeline và regression.

**19. Vì sao không chỉ đọc reply của author?**  
Reply là lời giải thích; reviewer cần kiểm tra thay đổi thực tế và bằng chứng kiểm thử.

**20. Khi nào reviewer nên resolve task?**  
Sau khi xác minh acceptance criteria đã đạt và có đủ bằng chứng.

**21. Ai nên resolve task?**  
Người được giao trách nhiệm xác minh theo workflow của nhóm; không mặc định author hoặc reviewer nào cũng có cùng quyền.

**22. Task đã resolve có bảo đảm PR đủ điều kiện merge không?**  
Không. Còn phải kiểm tra approvals, build status, conflicts và các merge checks khác.

**23. Vì sao pipeline xanh của commit cũ chưa đủ?**  
Vì source branch đã thay đổi; phải kiểm tra kết quả của pipeline gắn với commit mới nhất.

**24. Approval có luôn còn hiệu lực sau commit mới không?**  
Không nhất thiết. Điều này phụ thuộc cấu hình merge checks và approval reset policy của instance.

**25. Comment có thể trở thành outdated sau commit mới không?**  
Có. Khi diff thay đổi, comment có thể được đánh dấu outdated hoặc di chuyển tùy phiên bản; reviewer phải xem code mới.

**26. Nếu không có PR tasks thì xử lý thế nào?**  
Dùng comment/action-item log hoặc issue liên kết theo workflow của nhóm và ghi rõ giới hạn của instance.

**27. Merge checks thường kiểm tra những gì?**  
Approvals, unresolved tasks, successful builds, merge conflicts hoặc checks tùy chỉnh theo policy.

**28. Có nên thay đổi branch permissions production để hoàn thành lab không?**  
Không. Chỉ dùng repository sandbox được cấp phép.

**29. Nếu author không đồng ý một comment thì sao?**  
Trả lời bằng lý do kỹ thuật, test/spec hoặc issue liên quan; nếu cần, nhờ maintainer quyết định.

**30. Vì sao không force-push branch dùng chung tùy tiện?**  
Force-push có thể viết lại lịch sử mà reviewer hoặc đồng đội đang dựa vào; chỉ thực hiện theo policy và có phối hợp.

**31. git ls-remote có thể dùng làm bằng chứng gì?**  
Kiểm tra remote có refs/branch cần thiết và Git có thể đọc thông tin từ remote.

**32. Vì sao phải ghi review log?**  
Để truy vết ai review, yêu cầu nào được tạo, commit nào xử lý và khi nào task được xác minh.

**33. PR description nên nêu gì?**  
Mục tiêu, thay đổi, test evidence, rủi ro và issue liên quan.

**34. Khi nào maintainer được merge?**  
Khi source branch cuối cùng đã review, required approvals/build/merge checks đạt và không còn blocker.

**35. Sau merge cần xác minh gì?**  
PR chuyển sang merged, merge result xuất hiện trên destination branch và branch cleanup tuân theo policy.

## Tài liệu tham khảo

1. [Reviewing a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/reviewing-a-pull-request/) — Xem diff, comment, review và approvals.
2. [Create a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/) — Source/destination branch, reviewer và PR description.
3. [Add comments to a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/add-comments-to-a-pull-request/) — Inline/general comments và thảo luận.
4. [Resolve a task in a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/resolve-a-task-in-a-pull-request/) — Theo dõi và resolve tasks trên PR.
5. [Merge a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/) — Điều kiện và thao tác merge.
6. [Check merge conditions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/check-merge-conditions/) — Approvals, build status và các điều kiện merge.
7. [Using pull requests — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/using-pull-requests-776639954.html) — PR workflow trên Data Center.
8. [Review code in a pull request — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/review-code-in-a-pull-request-776640107.html) — Review, comments và approvals trên Data Center.
9. [Tasks in pull requests — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/tasks-in-pull-requests-776640108.html) — Task workflow và unresolved task handling.
10. [Git branching and merging — Atlassian Git tutorials](https://www.atlassian.com/git/tutorials/using-branches) — Branch, commit và tích hợp thay đổi.

## Tóm tắt

**Một vòng code review hoàn chỉnh cần nối được feedback với thay đổi và bằng chứng xác minh.** Ở vòng 1, reviewer đọc PR diff, tạo inline comments và tasks có acceptance criteria, phân loại blocker và yêu cầu sửa. Author phản hồi từng ý, cập nhật code/tests bằng commit mới và push lên đúng source branch để PR hiện tại cập nhật. Ở vòng 2, reviewer đọc lại diff mới, kiểm tra commit/test evidence, xác minh từng task và resolve theo trách nhiệm. Maintainer chỉ merge khi required approvals, pipeline/build status, tasks và các merge checks của repository đều đạt. Lịch sử PR cần cho phép truy vết **comment → task → commit → re-review → resolution → merge**; việc reply “fixed” hoặc thấy pipeline xanh của commit cũ không thay thế bước xác minh.
