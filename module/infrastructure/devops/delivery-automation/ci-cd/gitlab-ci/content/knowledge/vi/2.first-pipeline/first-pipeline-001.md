# Chuẩn bị project, mã nguồn mẫu và runner có thể sử dụng

Một pipeline GitLab CI/CD cần có mã nguồn để xử lý và một runner có thể nhận, thực thi job. Trước khi viết nhiều job trong `.gitlab-ci.yml`, hãy chuẩn bị một project nhỏ có thể kiểm thử, đưa mã nguồn lên GitLab và xác nhận runner được phép chạy pipeline của project đó.

Trong chương **Pipeline đầu tiên**, bài học thuộc module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, tập trung vào thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`. Đây là bước chuẩn bị cho việc xây dựng job, stage và rule, sau đó mở rộng sang build, kiểm thử, đóng gói, quản lý artifact, cache và secrets, xử lý merge request cũng như triển khai lên các môi trường phát hành an toàn. Project mẫu dùng Node.js vì có thể chạy kiểm thử bằng công cụ tích hợp sẵn, không cần cài thư viện bên thứ ba. Bạn có thể thay bằng ngôn ngữ khác khi đã nắm được cách chuẩn bị project và runner.

## Mục tiêu

Sau bài học, bạn có thể:

- Tạo một GitLab project và đưa mã nguồn mẫu vào nhánh chính.
- Chuẩn bị cấu trúc thư mục, lệnh kiểm tra và file khóa phụ thuộc để pipeline chạy lặp lại được.
- Phân biệt GitLab project, GitLab Runner và executor.
- Kiểm tra runner có sẵn, trạng thái hoạt động, tag và quyền chạy trên nhánh cần dùng.
- Chọn cấu hình project phù hợp với runner dùng Docker executor hoặc Shell executor.

## 1. Các thành phần cần chuẩn bị

**GitLab project** là nơi lưu repository, lịch sử commit, cấu hình CI/CD và kết quả pipeline. Mỗi lần có sự kiện phù hợp, chẳng hạn push commit hoặc tạo merge request, GitLab có thể tạo pipeline từ file `.gitlab-ci.yml` trong repository.

**GitLab Runner** là ứng dụng nhận job từ GitLab và thực thi các lệnh được khai báo trong job. Runner có thể được quản lý ở cấp instance, group hoặc project. Một runner chỉ nhận job từ những project mà nó được phép phục vụ.

**Executor** xác định cách runner chạy job. Hai loại thường gặp khi bắt đầu là:

| Executor | Cách thực thi | Điều cần chuẩn bị |
| --- | --- | --- |
| Docker | Mỗi job chạy trong container dựa trên image được chỉ định | Máy chạy runner có Docker hoạt động; image có sẵn công cụ cần thiết |
| Shell | Lệnh chạy trực tiếp trên máy cài GitLab Runner | Máy runner phải cài sẵn Git, Node.js, npm và các công cụ mà job cần |

Với Docker executor, `image` trong `.gitlab-ci.yml` có thể chọn môi trường như `node:24-alpine`. Với Shell executor, thuộc tính `image` không tạo container và không cài Node.js giúp bạn; phiên bản Node.js trên máy runner sẽ được sử dụng. Hãy xác định executor trước khi viết job để tránh pipeline chờ mãi hoặc chạy trong môi trường thiếu công cụ.

## 2. Tạo GitLab project

1. Đăng nhập GitLab và tạo một project mới. Chọn **Create blank project** để bắt đầu với repository trống.
2. Đặt tên dễ nhận biết, ví dụ `first-pipeline-demo`, và chọn namespace phù hợp.
3. Chọn mức hiển thị theo chính sách của nhóm. Với bài thực hành có thể dùng project riêng tư.
4. Nếu muốn làm theo quy trình clone repository, hãy tạo project trống và không khởi tạo README trên GitLab. Nếu project đã có commit khởi tạo, hãy clone project đó thay vì tạo một repository local độc lập có lịch sử khác.
5. Sao chép URL clone HTTPS hoặc SSH của project để dùng ở bước đưa mã nguồn lên GitLab.

Bạn cần quyền đẩy commit vào repository và quyền xem cấu hình runner của project. Việc tạo hoặc đăng ký runner riêng có thể cần quyền cao hơn hoặc sự hỗ trợ của quản trị viên, tùy chính sách GitLab của tổ chức.

## 3. Tạo project mã nguồn mẫu

Ví dụ dưới đây xây dựng một module tính toán nhỏ và một nhóm kiểm thử. Cấu trúc thư mục:

```text
first-pipeline-demo/
├── .gitignore
├── README.md
├── package.json
├── package-lock.json       # được tạo sau khi chạy npm install
├── src/
│   └── calculator.js
└── test/
    └── calculator.test.js
```

### Khai báo project bằng `package.json`

```json
{
  "name": "first-pipeline-demo",
  "version": "1.0.0",
  "private": true,
  "type": "module",
  "engines": {
    "node": ">=22"
  },
  "scripts": {
    "test": "node --test"
  }
}
```

Project sử dụng ES modules và test runner tích hợp của Node.js. Trường `scripts.test` cung cấp một lệnh thống nhất để chạy cả trên máy lập trình viên lẫn runner. Trường `engines` nêu phiên bản Node.js tối thiểu mà project hỗ trợ; hãy điều chỉnh nó nếu ứng dụng thực tế có yêu cầu khác.

### Viết mã nguồn trong `src/calculator.js`

```javascript
export function add(left, right) {
  if (!Number.isFinite(left) || !Number.isFinite(right)) {
    throw new TypeError("Hai toán hạng phải là số hữu hạn.");
  }

  return left + right;
}

export function greeting(name = "GitLab CI") {
  if (typeof name !== "string" || name.trim() === "") {
    throw new TypeError("Tên phải là chuỗi không rỗng.");
  }

  return `Xin chào, ${name.trim()}!`;
}
```

Hai hàm nhỏ này đủ để minh họa việc pipeline lấy mã nguồn, thực thi kiểm thử và phát hiện lỗi. Kiểm tra đầu vào cũng tạo ra trường hợp kiểm thử thành công và thất bại rõ ràng.

### Viết kiểm thử trong `test/calculator.test.js`

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import { add, greeting } from "../src/calculator.js";

test("add cộng hai số", () => {
  assert.equal(add(2, 3), 5);
});

test("add từ chối toán hạng không phải số hữu hạn", () => {
  assert.throws(() => add(2, Number.NaN), TypeError);
});

test("greeting dùng tên mặc định", () => {
  assert.equal(greeting(), "Xin chào, GitLab CI!");
});

test("greeting loại bỏ khoảng trắng ở hai đầu tên", () => {
  assert.equal(greeting("  Lan  "), "Xin chào, Lan!");
});

test("greeting từ chối tên rỗng", () => {
  assert.throws(() => greeting("   "), TypeError);
});
```

`node:test` tìm và chạy các test được khai báo bằng `test()`. `node:assert/strict` cung cấp các phép so sánh và kiểm tra ngoại lệ. Vì đây là API tích hợp sẵn, project không cần cài thêm framework kiểm thử.

### Thêm `.gitignore` và `README.md`

Nội dung `.gitignore`:

```gitignore
node_modules/
.env
.env.*
!.env.example
coverage/
```

Không commit thư mục phụ thuộc được cài cục bộ hoặc file môi trường chứa thông tin riêng. File `.env.example` chỉ nên chứa tên biến và giá trị mẫu không nhạy cảm.

Nội dung `README.md`:

````markdown
# first-pipeline-demo

Project mẫu dùng để thực hành GitLab CI/CD.

## Yêu cầu

- Node.js 22 trở lên
- npm đi kèm với Node.js

## Cài đặt và kiểm thử

```sh
npm install
npm test
```
````

### Chạy thử trên máy phát triển

Trong thư mục project, kiểm tra phiên bản công cụ và chạy test:

```sh
node --version
npm --version
npm install
npm test
```

Lệnh `npm install` tạo `package-lock.json`. Hãy commit file này cùng `package.json`; pipeline có thể dùng `npm ci` để cài đúng cây phụ thuộc đã khóa. Với project hiện tại không có dependency bên ngoài, file khóa vẫn giúp các bước cài đặt sau này có cùng quy trình khi project được mở rộng.

Kết quả mong đợi là cả năm test đều thành công. Nếu test lỗi trên máy local, hãy sửa lỗi trước khi chuyển sang CI để dễ phân biệt lỗi của mã nguồn với lỗi môi trường runner.

## 4. Đưa mã nguồn lên GitLab

Nếu đã tạo project trống trên GitLab, clone project rồi thêm các file ở trên vào thư mục vừa clone:

```sh
git clone <PROJECT_URL>
cd first-pipeline-demo
```

Sau khi tạo file và chạy kiểm thử, xem lại những gì sẽ được commit:

```sh
git status
git add .
git commit -m "chore: add sample project for GitLab CI"
git push -u origin main
```

Thay `<PROJECT_URL>` bằng URL clone thực tế của project. Nếu nhánh mặc định của repository có tên khác `main`, hãy dùng đúng tên nhánh đó trong lệnh push. Sau khi push, mở repository trên GitLab và xác nhận các file `package.json`, `package-lock.json`, `src/` và `test/` đã xuất hiện.

Nếu bạn khởi tạo repository local trước rồi mới tạo project trên GitLab, thêm remote bằng URL project và push nhánh chính. Khi project GitLab đã có commit riêng, hãy đồng bộ lịch sử trước khi push; không ép push để ghi đè commit của repository dùng chung.

## 5. Kiểm tra runner có thể sử dụng

Mở trang cấu hình runner của project, thường nằm tại **Settings > CI/CD > Runners** hoặc mục **Build > Runners** tùy giao diện GitLab. Kiểm tra các điểm sau:

1. **Runner được gán cho project:** runner ở cấp instance hoặc group phải được phép phục vụ project; project runner phải thuộc project này.
2. **Trạng thái hoạt động:** runner đang online/active và dịch vụ GitLab Runner có thể kết nối tới GitLab. Trạng thái có thể thay đổi nếu máy runner dừng hoặc mất mạng.
3. **Tag:** nếu runner có tag, job phải khai báo các tag tương ứng để được runner nhận. Nếu job không có `tags`, runner phải được cấu hình cho phép nhận job không tag.
4. **Protected runner:** nếu runner chỉ chạy trên protected branch hoặc protected tag, nhánh/ tag kích hoạt pipeline phải đáp ứng điều kiện đó.
5. **Executor và công cụ:** Docker executor cần Docker hoạt động trên máy runner. Shell executor cần Node.js và npm được cài trực tiếp trên máy runner.

GitLab có thể cung cấp instance/shared runner cho một số namespace hoặc gói dịch vụ. Nếu project đã có runner phù hợp và được bật, bạn có thể dùng runner đó mà không cần cài một runner riêng. Nếu không thấy runner khả dụng, hãy hỏi quản trị viên hoặc đăng ký project runner theo quy trình của tổ chức.

### Đăng ký project runner tự quản lý

Chỉ thực hiện bước này khi bạn được phép quản lý máy runner và project cần runner riêng:

1. Trong trang runner của project, tạo project runner và cấu hình tag, ví dụ `node`. Chọn có nhận job không tag hay không dựa trên chính sách của nhóm.
2. GitLab hiển thị runner authentication token. Sao chép token để đăng ký runner trên máy đã cài GitLab Runner.
3. Với máy runner dùng Docker executor, bảo đảm Docker Engine đã cài và đang hoạt động. Chạy lệnh đăng ký dưới đây trên chính máy runner; thay URL bằng địa chỉ GitLab của tổ chức và thay chuỗi mẫu bằng token vừa tạo:

```sh
gitlab-runner register --non-interactive --url "https://gitlab.com" --token "glrt-REPLACE_WITH_RUNNER_AUTH_TOKEN" --executor "docker" --docker-image "node:24-alpine" --description "first-pipeline-node-runner"
```

Với GitLab Self-Managed, thay `https://gitlab.com` bằng URL instance của tổ chức. Nếu muốn dùng Shell executor, chọn `shell` làm executor và cài sẵn Node.js 22 trở lên cùng npm trên máy runner; không cần chỉ định Docker image.

Token runner là thông tin xác thực. Không ghi token vào repository, `.gitlab-ci.yml`, README, log hoặc ảnh chụp màn hình công khai. Lưu token trong nơi quản lý bí mật phù hợp và chỉ cấp quyền cho người quản trị runner cần thiết. Runner thực thi mã do repository cung cấp, vì vậy cần giới hạn project được phép sử dụng runner và không cấp quyền đặc biệt như privileged nếu job không cần.

Sau khi đăng ký, quay lại GitLab và xác nhận runner xuất hiện trong danh sách, được gán cho project và ở trạng thái hoạt động. Nếu runner có tag `node`, ghi lại chính xác tag đó để khai báo trong job.

## 6. Chạy một pipeline kiểm tra mức sẵn sàng

Sau khi repository và runner đã sẵn sàng, có thể thêm `.gitlab-ci.yml` ở thư mục gốc để xác nhận GitLab giao job cho runner và project chạy được test.

Với **Docker executor**, dùng image Node.js để job có môi trường nhất quán:

```yaml
stages:
  - verify

test:
  stage: verify
  image: node:24-alpine
  script:
    - node --version
    - npm ci
    - npm test
```

Nếu runner yêu cầu tag, thêm `tags` vào job và dùng đúng tag được cấu hình trên runner:

```yaml
  tags:
    - node
```

Với **Shell executor**, bỏ `image` và bảo đảm Node.js/npm đã được cài trên máy runner:

```yaml
stages:
  - verify

test:
  stage: verify
  script:
    - node --version
    - npm ci
    - npm test
```

Hai cấu hình trên là hai lựa chọn thay thế nhau, không ghép `image` của Docker vào cấu hình Shell. Nếu runner được cấu hình nhận job không tag, có thể bỏ `tags`; nếu runner chỉ nhận job có tag, phải khai báo tag phù hợp. Đẩy `.gitlab-ci.yml` lên nhánh đã chọn để GitLab tạo pipeline, sau đó mở **Build > Pipelines** và xem trạng thái job.

Job thành công khi runner lấy được mã nguồn, lệnh cài đặt hoàn tất và toàn bộ test pass. Đây là phép kiểm tra cơ bản để xác nhận project, cấu hình CI và runner có thể làm việc cùng nhau. Những nội dung như tách nhiều stage, cache, artifact, rules, biến CI/CD và triển khai sẽ được cấu hình khi pipeline phát triển thêm.

## 7. Xử lý các tình huống thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Job ở trạng thái `pending` | Không có runner phù hợp, tag không khớp, runner không nhận job không tag hoặc runner chỉ chạy protected branch | Kiểm tra runner được gán cho project, tag của job, tùy chọn nhận job không tag và trạng thái protected |
| Runner offline | Dịch vụ runner dừng, máy runner mất mạng hoặc không kết nối được tới GitLab | Kiểm tra dịch vụ GitLab Runner, kết nối mạng và cấu hình URL của runner |
| `node: command not found` | Node.js chưa có trên máy Shell executor hoặc job đang dùng executor khác với dự kiến | Xác nhận executor; cài Node.js trên máy Shell hoặc chuyển sang Docker executor có image Node.js |
| `npm ci` báo thiếu hoặc không đồng bộ lockfile | `package-lock.json` chưa được commit hoặc không khớp với `package.json` | Chạy `npm install` trên máy phát triển, commit lại cả hai file rồi chạy pipeline |
| Test thất bại trên CI nhưng thành công local | Phiên bản Node.js, hệ điều hành hoặc biến môi trường khác nhau | So sánh `node --version`, lệnh script và môi trường thực thi trong log job |

Khi cần xác minh cú pháp hoặc cấu trúc `.gitlab-ci.yml`, dùng CI Lint của GitLab trước khi điều tra runner. CI Lint phát hiện lỗi cấu hình YAML/CI; nó không chứng minh runner đang online hay job sẽ thành công.

## 8. Checklist hoàn thành

- [ ] GitLab project đã được tạo và có nhánh chính xác định.
- [ ] Repository có mã nguồn, test, `package.json` và `package-lock.json`.
- [ ] `npm test` chạy thành công trên máy phát triển.
- [ ] Các file cần thiết đã được commit và push lên GitLab.
- [ ] Project có ít nhất một runner phù hợp, đang hoạt động và được phép nhận job.
- [ ] Tag, protected branch và executor đã được đối chiếu với cách cấu hình job.
- [ ] Pipeline kiểm tra chạy thành công trên GitLab.

Khi hoàn thành checklist, bạn đã có một project có thể kiểm thử và một runner sẵn sàng thực thi job. Đây là nền tảng để tiếp tục thiết kế pipeline với job, stage, rule, artifact và cache trong các bước tiếp theo.
