# Khởi tạo README, .gitignore và cấu trúc tài liệu

> **Mô-đun:** `COLLABORATION_BITBUCKET` — học tổ chức cộng tác phát triển trên Bitbucket thông qua workspace, repository Git, phân quyền, branch, pull request và code review; sử dụng merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để kiểm soát thay đổi và phát hành theo nhóm.  
> **Chương:** Kho mã  
> **Phạm vi:** Repository Git trên **Bitbucket Cloud**, minh họa bằng ứng dụng Node.js tên `checkout-api`. Cấu trúc và lệnh cần điều chỉnh theo ngôn ngữ, công cụ và chính sách repository thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một repository nên có `README.md`, `.gitignore` và tài liệu tối thiểu ngay từ đầu.
2. Chọn cách khởi tạo phù hợp khi **repo mới hoàn toàn** hoặc **đã có mã nguồn/lịch sử Git ở máy**.
3. Viết README giúp đồng đội hiểu mục đích, chạy ứng dụng, kiểm thử và đóng góp.
4. Viết quy tắc `.gitignore` đúng cú pháp, giữ lại file cấu hình mẫu và tránh đưa dữ liệu nhạy cảm vào Git.
5. Tổ chức thư mục tài liệu để hỗ trợ code review, vận hành, bảo mật và CI/CD.
6. Commit, push, mở pull request và kiểm tra kết quả hiển thị trên Bitbucket.

## 1. Vì sao ba thành phần này nên xuất hiện từ ngày đầu?

Một repository mới có thể chỉ chứa vài file mã. Khi nhiều người cùng phát triển, ba loại thông tin giúp giảm thao tác hỏi nhau và giảm sai sót:

- **`README.md`** là điểm vào của repository: dự án giải quyết việc gì, dùng công nghệ nào, chạy thế nào và liên hệ ai.
- **`.gitignore`** khai báo những tệp *chưa được Git theo dõi* cần bỏ qua: dependency được cài lại, thư mục build, log, cấu hình máy cá nhân, dữ liệu bí mật cục bộ.
- **Thư mục `docs/` và các file hướng dẫn cộng tác** chứa nội dung dài hơn README: kiến trúc, quyết định thiết kế, hướng dẫn API, vận hành, bảo mật, quy trình đóng góp.

```mermaid
flowchart TD
  W["Bitbucket workspace"] --> P["Project sản phẩm"]
  P --> R["Repository: checkout-api"]
  R --> A["README.md: bắt đầu và điều hướng"]
  R --> B[".gitignore: quy tắc file không đưa vào Git"]
  R --> C["docs/: kiến trúc, API, vận hành"]
  R --> D["src/, tests/: mã và kiểm thử"]
  R --> E["bitbucket-pipelines.yml: CI/CD khi được cấu hình"]
  A --> F["Người mới chạy dự án"]
  C --> G["Reviewer, developer, vận hành"]
  B --> H["Git status/commit gọn, giảm nguy cơ lộ dữ liệu"]
```

**Ba điều cần phân biệt:**

1. Bitbucket lưu trữ **Git repository**, còn `.gitignore` được **Git** xử lý trên máy và trong quy trình chuẩn bị commit. Bitbucket không tự suy ra mọi tệp cần bỏ qua.
2. `.gitignore` **không phải cơ chế bảo mật**: file từng commit vẫn nằm trong lịch sử Git, và kẻ có quyền đọc repository có thể thấy nội dung đó.
3. README và tài liệu là hướng dẫn cho con người; chúng không thay thế quyền repository, branch restrictions, merge checks, code review, kiểm thử hoặc bảo vệ secrets trong Pipelines.

## 2. Chọn cách khởi tạo repository trên Bitbucket

Trước khi viết file, xác định nguồn sự thật của mã và lịch sử commit.

| Tình huống | Cách nên bắt đầu | Lý do |
| --- | --- | --- |
| Chưa có mã nguồn hay Git history | Tạo repository Bitbucket, chọn **Include a README? → Yes**, sau đó clone | Bitbucket có commit khởi tạo để nhóm làm tiếp |
| Đã có một folder mã **chưa dùng Git** | Tạo remote trống (`Include a README? → No`), thêm README và `.gitignore` tại máy rồi `git init`/commit/push | Dễ tạo một lịch sử ban đầu nhất quán |
| Đã có repository Git và lịch sử local | Tạo remote trống (`Include a README? → No`), thêm remote và push nhánh hiện có | Không sinh commit khởi tạo độc lập gây lỗi non-fast-forward |
| Đã có repository Bitbucket đang sử dụng | Clone/`git pull` đúng nhánh, tạo nhánh tài liệu rồi mở PR | Bảo toàn lịch sử và tôn trọng quy trình review |

Theo hướng dẫn của Atlassian, khi tạo Bitbucket Cloud repository có thể chọn các tùy chọn tạo README; nếu đã có tệp muốn đưa lên thì chọn **No** tại mục **Include a README?**. Các lựa chọn thường gồm mẫu và hướng dẫn README, nhưng vị trí và nhãn giao diện có thể đổi theo phiên bản.

### Khởi tạo repository hoàn toàn mới

1. Vào Bitbucket Cloud → **Create** → **Repository**.
2. Chọn đúng **Workspace** và **Project** của nhóm; điền tên repository, ví dụ `checkout-api`.
3. Đặt mức truy cập **Private** cho mã nội bộ. Việc public repository phải theo chính sách tổ chức.
4. Trong **Include a README?**, chọn một tùy chọn **Yes** để có file ban đầu.
5. Chọn **Git** nếu giao diện có trường Version control system, sau đó bấm **Create**.
6. Từ trang repository, sao chép URL clone **thực tế** được Bitbucket hiển thị (HTTPS hoặc SSH phù hợp cách xác thực của bạn).

Ví dụ lệnh clone qua SSH (URL chỉ để minh họa):

```bash
git clone git@bitbucket.org:acme-engineering/checkout-api.git
cd checkout-api
git status
git log --oneline -3
```

Để clone/push, máy cần có Git và phương thức xác thực phù hợp (chẳng hạn SSH key hoặc Git Credential Manager/token theo chính sách tài khoản). Không sao chép token vào URL đưa lên tài liệu hay lịch sử shell.

Nếu đã có code Git local, **không tạo README tự động trên remote trống mới**. Xem quy trình riêng ở mục 7.

## 3. Thiết kế README như một trang bắt đầu dự án

README nên trả lời nhanh các câu hỏi: dự án là gì, ai dùng, chạy ở đâu, cần cài gì, chạy/test ra sao, cấu hình an toàn thế nào và tìm tài liệu chi tiết ở đâu.

| Nội dung | Cần trả lời | Mức ưu tiên |
| --- | --- | --- |
| Tên và mục đích | Repo này chịu trách nhiệm phần nào? | Bắt buộc |
| Yêu cầu môi trường | Runtime, công cụ và phiên bản hỗ trợ? | Bắt buộc |
| Cách bắt đầu | Cài dependency, tạo config cục bộ, chạy dịch vụ? | Bắt buộc |
| Test và lint | Lệnh kiểm chứng trước khi mở PR? | Bắt buộc |
| Cấu hình | Biến nào cần đặt và lấy giá trị an toàn ở đâu? | Bắt buộc |
| Kiến trúc/API | Thành phần chính, tài liệu liên quan? | Nên có |
| CI/CD | Pipeline kiểm tra PR/build/deploy hoạt động ra sao? | Nên có khi sử dụng |
| Đóng góp | Quy ước branch, commit, reviewer, PR? | Nên có |
| Chủ sở hữu và hỗ trợ | Nhóm nào xử lý sự cố/câu hỏi? | Nên có |

### 3.1. Mẫu README cho `checkout-api`

Đây là **mẫu minh họa**. Chỉ giữ những lệnh và đường dẫn có tồn tại trong repository thật; không để các lệnh giả định trở thành tài liệu sai.

```markdown
# Checkout API

Dịch vụ xử lý tạo đơn hàng và phối hợp yêu cầu thanh toán.
Repository thuộc project Commerce trong workspace acme-engineering.

## Chức năng chính
- Xác thực dữ liệu đơn hàng.
- Gọi dịch vụ thanh toán qua adapter.
- Ghi nhận trạng thái xử lý và mã truy vết request.

## Yêu cầu môi trường
- Git
- Node.js phiên bản được dự án hỗ trợ (xem .nvmrc hoặc package.json)
- Quyền truy cập các dịch vụ phát triển theo hướng dẫn nội bộ

## Chạy trên máy phát triển
git clone <URL-CLONE-THỰC-TẾ-CỦA-REPO>
cd checkout-api
npm ci
cp .env.example .env
npm run dev

Windows PowerShell: Copy-Item .env.example .env

Không commit .env. Nhận cấu hình bí mật qua công cụ quản lý secrets.

## Kiểm thử
npm run lint
npm test
npm run build

## Cấu hình
Xem .env.example để biết tên biến.
Không đưa mật khẩu, API token hoặc secret thật vào file ví dụ.

## Cấu trúc
- src/: mã ứng dụng
- tests/: kiểm thử
- docs/architecture.md: kiến trúc và phụ thuộc
- docs/api.md: hợp đồng API
- docs/runbook.md: vận hành và phục hồi

## Quy trình đóng góp
Tạo branch từ nhánh tích hợp, mở pull request, chạy CI,
yêu cầu code review và tuân thủ merge checks của repository.
Xem CONTRIBUTING.md.

## Sở hữu và hỗ trợ
Nhóm sở hữu: Commerce Backend.
Liên hệ: kênh hỗ trợ kỹ thuật nội bộ của nhóm.
```

**Lưu ý về mẫu:** `npm ci` cần lockfile tương ứng; `npm run dev`, `lint`, `test` và `build` chỉ dùng nếu có script tương ứng trong `package.json`. Lệnh `cp` trong ví dụ dành cho môi trường Unix; người dùng PowerShell dùng `Copy-Item` như gợi ý. Nếu dự án dùng Java, Go, Python hoặc .NET, hãy thay khối lệnh cho đúng hệ sinh thái.

### 3.2. Viết README đủ ngắn để dễ dùng

- Bắt đầu bằng mục đích cụ thể; tránh mô tả chung chung như “API repository”.
- Đặt hướng dẫn cài/chạy trước phần kiến trúc dài; người mới cần có ứng dụng chạy được.
- Giữ các lệnh trong code block với ngôn ngữ phù hợp (`bash`, `powershell`); kiểm tra chúng khi cập nhật dependency hoặc runtime.
- Đưa nội dung dài về `docs/` rồi liên kết từ README để người đọc không phải cuộn qua hàng trăm dòng.
- Dùng đường dẫn tương đối cho các tài liệu trong repo, ví dụ `[Kiến trúc](docs/architecture.md)`.
- Không công khai URL nội bộ nhạy cảm, credentials, tài khoản vận hành hoặc dữ liệu mẫu có thông tin cá nhân trong README.
- Có thể dùng badge pipeline nếu có giá trị thực tế; trạng thái badge không thay thế kiểm tra build và commit cụ thể.

Bitbucket Cloud hỗ trợ hiển thị nội dung README với Markdown và một số định dạng khác. Tên file `README.md` tại gốc repository là cách phổ biến giúp người xem thấy nội dung ở trang mã nguồn.

## 4. Hiểu đúng cách Git xử lý .gitignore

File `.gitignore` thường nằm tại **gốc repository** và bản thân nó phải được **commit** để các thành viên áp dụng cùng quy tắc. Có thể đặt `.gitignore` bên trong thư mục con nếu cần quy tắc riêng; pattern khi đó được hiểu tương đối với vị trí file đó.

`.gitignore` chỉ ảnh hưởng tới những đường dẫn **chưa được Git theo dõi**. Nó **không tự xóa** file đã commit và **không chặn** người dùng cố tình thêm file bằng các cơ chế khác (ví dụ `git add -f`).

### 4.1. Cú pháp quan trọng

| Pattern | Ý nghĩa ở mức `.gitignore` gốc |
| --- | --- |
| `# ghi chú` | Dòng chú thích |
| `*.log` | Bỏ qua file kết thúc bằng `.log` ở các cấp thư mục |
| `node_modules/` | Bỏ qua thư mục tên `node_modules` ở các cấp |
| `/dist/` | Chỉ bỏ qua thư mục `dist` ngay tại gốc repo |
| `.env` | Bỏ qua file tên `.env` |
| `.env.*` | Bỏ qua các file có tiền tố `.env.`, ví dụ `.env.local` |
| `!.env.example` | Ngoại lệ: cho phép đưa `.env.example` trở lại danh sách theo dõi |
| `docs/generated/` | Bỏ qua thư mục `generated` bên trong `docs`, tương đối với file ignore gốc |

Hai điểm dễ nhầm:

1. `node_modules/` và `/node_modules/` không hoàn toàn giống nhau: dấu `/` ở **đầu** giúp giới hạn vị trí tương đối với `.gitignore`; dấu `/` ở **cuối** biểu thị thư mục.
2. Dấu `!` có thể đưa một đường dẫn trở lại, **nhưng không thể cứu file bên trong một thư mục cha đang bị ignore hoàn toàn** nếu cha chưa được mở lại. Vì vậy, để version một file mẫu bên trong một thư mục bị loại trừ, cần thiết kế lại pattern hoặc mở lại đúng thư mục cha.

Các pattern được đánh giá theo quy tắc Git; quy tắc tương ứng cuối cùng có thể quyết định trạng thái trong cùng cấp ưu tiên. Tài liệu chuẩn: [gitignore — Git reference](https://git-scm.com/docs/gitignore).

### 4.2. Mẫu .gitignore cho dự án Node.js

```gitignore
# Dependency cài lại được từ package.json và lockfile
node_modules/

# Kết quả build / test / cache
dist/
build/
coverage/
.nyc_output/
.cache/

# Log và file tạm
*.log
*.tmp

# Cấu hình cục bộ chứa secret hoặc khác theo máy
.env
.env.*
!.env.example

# IDE và hệ điều hành
.idea/
.vscode/
.DS_Store
Thumbs.db
```

**Điều chỉnh theo thực tế:** repository phát hành static site có thể cần commit `dist/`; dự án VS Code có thể chủ động version một số file trong `.vscode/` như `extensions.json`; dự án đa ngôn ngữ phải thêm quy tắc phù hợp. Đừng sao chép một mẫu ignore khổng lồ mà không biết nó sẽ bỏ qua gì.

**Những file thường nên theo dõi:** `README.md`, `.gitignore`, `package.json`, `package-lock.json` (hoặc lockfile được chọn), mã nguồn, test, `docs/`, `.env.example` đã bỏ secrets, và `bitbucket-pipelines.yml` nếu dùng CI/CD. Lockfile là thành phần quan trọng để CI cài dependency nhất quán, không nên tự động ignore.

### 4.3. .env.example khác .env

Để cho đồng đội biết cấu hình nào cần có, tạo **`.env.example` chứa giá trị giả**:

```dotenv
PORT=3000
PAYMENT_API_URL=https://example.invalid
PAYMENT_API_TOKEN=replace-with-value-from-secret-manager
LOG_LEVEL=info
```

Người học sao chép file mẫu thành `.env` rồi điền thông số thật qua kênh an toàn. `.env` bị ignore; `.env.example` được commit nhờ ngoại lệ `!.env.example`.

**Không dùng dữ liệu thật ở file mẫu.** URL `example.invalid` được dành cho ví dụ không truy cập, giúp tránh vô tình trỏ vào hệ thống thật. Trong Bitbucket Pipelines, cấu hình bí mật nên đặt qua các biến bảo vệ hoặc hệ thống secret manager với phạm vi repo/deployment phù hợp. Không in token ra build log hoặc PR comment.

### 4.4. Cách xác minh quy tắc ignore

Sau khi tạo file, chạy tại gốc repository:

```bash
git status --short
git status --ignored --short

# Cho biết rule nào đang bỏ qua những file này, nếu có
git check-ignore -v .env
git check-ignore -v node_modules/example.js

# .env.example cần tiếp tục là file có thể được theo dõi
git check-ignore -v .env.example
```

Với `.env.example` được đưa trở lại bằng ngoại lệ, `git check-ignore -v` có thể hiển thị cả quy tắc phủ định; muốn biết nó sẽ được stage hay không, hãy kiểm tra `git status` và `git add -n .env.example` (dry-run). Lệnh kiểm tra với đường dẫn chưa tồn tại vẫn có thể hữu ích, nhưng một số kết quả tùy trạng thái file/đường dẫn; có thể dùng `git check-ignore -v --no-index <path>` để kiểm tra pattern mà không xét file đã được theo dõi.

**Kiểm tra bắt buộc trước commit:** `git diff --cached --name-only` phải chỉ hiển thị file thực sự định đưa lên repository.

### 4.5. File đã được Git theo dõi thì làm sao?

Giả sử `config/local.json` đã bị commit trước đó. Thêm pattern vào `.gitignore` **không khiến Git ngừng theo dõi**. Nếu chỉ muốn bỏ theo dõi file mà vẫn giữ bản cục bộ:

```bash
# Trước hết bổ sung "config/local.json" vào .gitignore
git rm --cached -- config/local.json
git add .gitignore
git status
git commit -m "chore: stop tracking local configuration"
```

`git rm --cached` gỡ file khỏi **Git index** để commit tiếp theo xóa file khỏi nhánh, nhưng giữ file trong working directory của người thực hiện. Nó **không xóa lịch sử**.

Nếu file từng chứa **secret thật**, cần coi như đã lộ đối với mọi người có quyền xem lịch sử: thu hồi/đổi secret ngay, đánh giá log và nơi sử dụng, áp dụng quy trình xử lý sự cố. Việc xóa file khỏi commit mới không khiến secret biến mất khỏi commit cũ. Viết lại lịch sử chỉ nên tiến hành có phối hợp với chủ repository và quy trình bảo mật, vì có thể tác động đến branch, clone và pull request.

## 5. Cấu trúc tài liệu cho repository có nhiều người cộng tác

Một cấu trúc ban đầu nên đủ nhỏ để duy trì, nhưng đủ thông tin cho phát triển, kiểm thử và vận hành.

```text
checkout-api/
├── README.md
├── .gitignore
├── .env.example
├── package.json
├── package-lock.json
├── bitbucket-pipelines.yml       # khi đã cấu hình Bitbucket Pipelines
├── CONTRIBUTING.md               # quy trình đóng góp và pull request
├── SECURITY.md                   # kênh báo cáo vấn đề bảo mật, không chứa secret
├── src/
│   └── ...
├── tests/
│   └── ...
└── docs/
    ├── README.md                 # mục lục tài liệu (tùy chọn)
    ├── architecture.md           # thành phần, phụ thuộc, luồng dữ liệu
    ├── api.md                    # hợp đồng API và ví dụ an toàn
    ├── runbook.md                # vận hành, giám sát, phục hồi
    └── adr/
        └── 0001-api-versioning.md # quyết định kiến trúc (ADR)
```

Dòng có `...` là phần minh họa; không tạo file giả chỉ để điền đầy cây thư mục. Không nhất thiết mọi dự án đều cần tất cả file trong ngày đầu. Một thư viện nhỏ có thể bắt đầu với README, `.gitignore` và `CONTRIBUTING.md`; hệ thống có production nên sớm có runbook và hướng dẫn sự cố.

### Vai trò từng tài liệu

| File | Nội dung nên có | Người hưởng lợi |
| --- | --- | --- |
| `README.md` | Giới thiệu, cài/chạy/test, link docs, nhóm sở hữu | Người mới, reviewer, kỹ sư hỗ trợ |
| `CONTRIBUTING.md` | Quy ước branch, commit, test trước PR, reviewer và merge checks | Người đóng góp |
| `docs/architecture.md` | Thành phần, luồng request, dependency, giới hạn hệ thống | Developer, kiến trúc sư, reviewer |
| `docs/api.md` | Endpoint, auth, request/response, lỗi, phiên bản | Nhóm tích hợp, QA |
| `docs/runbook.md` | Môi trường, lệnh chẩn đoán an toàn, metric, cảnh báo, rollback | Vận hành, on-call |
| `docs/adr/*.md` | Bối cảnh, quyết định, lựa chọn cân nhắc, hệ quả | Người cần hiểu lý do thiết kế |
| `SECURITY.md` | Cách báo lỗi bảo mật và phạm vi hỗ trợ, không có credentials | Người phát hiện vấn đề bảo mật |

**Quy ước tài liệu:** dùng tên file ổn định, chữ thường có dấu gạch nối khi tiện; có một điểm vào ở `README.md`; liên kết tương đối giữa các file; kiểm tra link sau mỗi lần đổi tên hoặc di chuyển. Nếu có tài liệu nội bộ nhạy cảm, lưu ở không gian có quyền truy cập phù hợp thay vì copy nguyên dữ liệu bảo mật vào repository.

Ví dụ một mục lục `docs/README.md` ngắn:

```markdown
# Tài liệu Checkout API

- [Kiến trúc và luồng dữ liệu](architecture.md)
- [Hợp đồng API](api.md)
- [Vận hành và khôi phục](runbook.md)
- [Các quyết định kiến trúc](adr/)
```

Đường dẫn tới **thư mục** `adr/` có thể chưa cung cấp mục lục rõ ở mọi trình xem; tốt hơn nên tạo `docs/adr/README.md` nếu có nhiều ADR, rồi liên kết tới file đó.

### Mẫu quyết định kiến trúc (ADR)

```markdown
# ADR 0001 — Quy ước phiên bản API

- Trạng thái: Được chấp nhận
- Ngày: 2026-12-15
- Bối cảnh: Nhiều client cần tương thích khi API thay đổi.
- Quyết định: Duy trì thay đổi tương thích ngược trên /v1.
- Lựa chọn khác: Tạo /v2 cho mọi thay đổi.
- Hệ quả: Cần kiểm thử tương thích; chỉ nâng major khi phá hợp đồng.
```

Ngày và bối cảnh trên là ví dụ, không phải quyết định có thật của dự án. Khi tạo tài liệu thật, người có trách nhiệm kiến trúc phải xác nhận nội dung.

## 6. Gắn tài liệu vào quy trình Bitbucket của nhóm

Thay đổi README, `.gitignore` và docs ảnh hưởng trực tiếp đến người khác, nên tuân theo workflow Git thông thường:

```mermaid
flowchart LR
  A["Tạo/cập nhật tài liệu"] --> B["Kiểm tra ignore, link, lệnh"]
  B --> C["Commit vào branch"]
  C --> D["Push, mở pull request"]
  D --> E["Code review + CI/merge checks"]
  E --> F["Merge vào nhánh chính"]
  F --> G["Người mới dùng README; đội vận hành dùng docs"]
```

Đề xuất branch `docs/BOOT-001-repo-baseline` và PR có tiêu đề **BOOT-001: Khởi tạo README, .gitignore và tài liệu nền tảng**. Người review nên xác minh:

- Lệnh trong README phù hợp script và phiên bản runtime của ứng dụng.
- `.gitignore` không vô tình bỏ qua file quan trọng như lockfile, test fixture đã phê duyệt hoặc cấu hình cần version.
- `.env.example` không chứa secret thật, dữ liệu production hoặc thông tin cá nhân.
- Các link trong README và `docs/` hoạt động.
- Cấu trúc tài liệu có người sở hữu để cập nhật khi API/quy trình thay đổi.
- Pipeline trên PR, branch restrictions và các merge checks (nếu được cấu hình) đạt yêu cầu.

**Tài liệu là một phần của thay đổi mã:** khi cập nhật API, cách build hoặc hành vi triển khai, nên sửa tài liệu liên quan **trong cùng PR** để tránh code và hướng dẫn lệch nhau.

## 7. Thao tác Git theo từng trường hợp

### 7.1. Trường hợp A — Repository Bitbucket đã có README khởi tạo

Sau khi clone theo mục 2, tạo branch để cập nhật README và thêm files:

```bash
git switch -c docs/BOOT-001-repo-baseline

# Tạo/sửa README.md, .gitignore, .env.example và docs/ bằng editor
git status
git diff --check

# Trước khi stage, rà soát tên file và dữ liệu nhạy cảm
git add README.md .gitignore .env.example docs/
git diff --cached --stat
git diff --cached

git commit -m "docs: establish repository README and contribution guide"
git push -u origin docs/BOOT-001-repo-baseline
```

Các đường dẫn `docs/`/`.env.example` cần đã được tạo thật trước khi `git add`. Nếu không có `.env.example` hay chưa tạo `docs/`, bỏ đường dẫn đó khỏi lệnh; Git không quản lý **thư mục rỗng**, chỉ theo dõi file.

Tạo PR từ `docs/BOOT-001-repo-baseline` vào nhánh đích thực tế (ví dụ `main`), gắn reviewer, xem diff và CI. Không giả định repo nào cũng cho phép push hoặc merge trực tiếp vào `main`.

### 7.2. Trường hợp B — Code ở máy chưa dùng Git

Tạo **repository trống** trên Bitbucket (`Include a README? → No`). Tại thư mục chứa mã hiện tại, trước khi chạy `git add`:

```bash
git init
git branch -M main

# Tạo README.md, .gitignore, .env.example trước khi stage
git status --short
git add README.md .gitignore .env.example src/ tests/ package.json package-lock.json
git diff --cached --stat
git diff --cached
git commit -m "chore: initialize checkout API repository"

git remote add origin git@bitbucket.org:acme-engineering/checkout-api.git
git push -u origin main
```

Đây là **lệnh minh họa**, các folder/files và URL phải thay theo repository thật. `git branch -M main` đặt lại **tên nhánh hiện tại**; không xóa lịch sử commit. Nếu repository remote đã có branch protection/chính sách không cho push `main`, làm theo hướng dẫn của admin để thiết lập nhánh đầu tiên hoặc push branch được phép. Không tự bỏ qua quyền để chạy được ví dụ.

### 7.3. Trường hợp C — Code local đã là Git repository

Giữ lại lịch sử local và chuẩn bị README/ignore bằng commit thông thường. Tạo remote **trống** trên Bitbucket, sau đó:

```bash
git status
git log --oneline -3

# Đảm bảo file README, .gitignore và docs đã được review
git add README.md .gitignore
git diff --cached
git commit -m "docs: add repository overview and ignore rules"

# Chỉ chạy khi chưa có remote tên origin
git remote add origin git@bitbucket.org:acme-engineering/checkout-api.git
git remote -v
git push -u origin HEAD
```

`git push -u origin HEAD` đẩy **nhánh hiện tại** lên nhánh cùng tên trên remote, không bắt buộc đổi lịch sử hay đổi tên nhánh. Nếu `origin` đã tồn tại, kiểm tra URL và cấu hình thay vì thêm lại. Nếu `git commit` báo “nothing to commit”, có thể file đã được theo dõi hoặc không có thay đổi; kiểm tra `git status` trước khi quyết định bước tiếp theo.

**Khi remote vô tình đã có README commit:** push local có thể bị từ chối do lịch sử hai bên khác nhau. Không dùng `--force` để ghi đè commit của người khác. Cách an toàn là phối hợp với người quản trị, clone remote và nhập code bằng commit/PR có kiểm soát, hoặc thống nhất phương án merge các lịch sử trước khi tiếp tục.

## 8. Kiểm tra chất lượng trước khi mở pull request

Bạn có thể dùng bảng kiểm sau trong PR khởi tạo:

| Kiểm tra | Cách xác minh | Kết quả cần đạt |
| --- | --- | --- |
| README có mục đích và chủ sở hữu | Người mới đọc README trong Bitbucket | Biết repo phục vụ gì, hỏi ai |
| Cài đặt/chạy/test thực hiện được | Chạy lệnh trên máy sạch phù hợp điều kiện | Không thiếu bước hoặc file |
| File ignore đúng | `git status --ignored --short`, `git check-ignore -v` | Dependency/log/env riêng không bị stage |
| Cấu hình mẫu an toàn | Review `.env.example` và diff staged | Không có mật khẩu/token thật |
| File cần thiết được version | `git diff --cached --name-only` | Có README, .gitignore, lockfile, docs cần thiết |
| Link tài liệu hợp lệ | Bấm link tương đối từ README/Bitbucket | Không có link sai |
| PR chỉ thay đổi nền tảng tài liệu | Xem diff trong Bitbucket | Không trộn tính năng không liên quan |
| Cổng chất lượng nhóm | CI + reviewer + merge checks | Đạt chính sách repository |
| Sau merge | Xem trang Source và clone lại nếu cần | README render, tài liệu có thể truy cập |

**Lệnh kiểm tra cuối cùng:**

```bash
git status
git diff --check
git diff --cached --check
git diff --cached --name-only
git log -1 --oneline
```

Nếu dự án đã có kiểm tra Markdown, định dạng hay link, chạy các lệnh đó trong CI của PR. Với thay đổi tài liệu thuần túy và repository chưa có CI, tối thiểu kiểm tra thủ công các lệnh, đường dẫn và việc bỏ qua file nhạy cảm. Không tự kết luận an toàn chỉ vì pipeline xanh.

## 9. Lỗi thường gặp và cách xử lý

| Hiện tượng | Vì sao xảy ra | Hướng xử lý |
| --- | --- | --- |
| README hiển thị hướng dẫn mẫu của Bitbucket, không đúng dự án | Chưa thay nội dung khởi tạo | Viết lại README theo đặc thù repository, review qua PR |
| `.env` vẫn xuất hiện trong `git status` | Pattern thiếu, file nằm ngoài phạm vi hoặc đã tracked | Dùng `git check-ignore -v`; nếu đã tracked, xem `git rm --cached` và rà soát lịch sử |
| `.env.example` bị ignore | Pattern `.env.*` không có ngoại lệ hoặc cha bị ignore | Thêm ngoại lệ phù hợp, kiểm tra với `git add -n` |
| Build hoặc test mất file quan trọng | `.gitignore` quá rộng, bỏ nhầm config/fixture | Thu hẹp pattern, commit file cần version, kiểm tra lại CI |
| `git push` báo non-fast-forward ngay lần đầu | Remote đã được tạo README/commit riêng | Xác minh lịch sử remote, tích hợp bằng hướng an toàn; không force-push |
| Repo mới không có folder `docs/` trên Bitbucket | Folder chưa chứa file được theo dõi | Thêm README hoặc tài liệu thật trong `docs/` |
| README có lệnh `npm run dev` nhưng chạy lỗi | Script/runtime/dependency không đúng thực tế | Đồng bộ README với `package.json` và lockfile; thử trên máy sạch |
| Link tài liệu 404 | Đổi tên file, sai chữ hoa/thường hoặc đường dẫn | Kiểm tra link tương đối và đường dẫn trên Bitbucket |
| Token từng commit đã bị xóa khỏi working tree | Secret vẫn nằm trong commit cũ | Thu hồi/rotate ngay, báo nhóm bảo mật, xử lý lịch sử theo quy trình |
| Nhân sự mới không biết gửi PR cho ai | Thiếu owner/CONTRIBUTING và default reviewers | Bổ sung đầu mối, quy tắc review và cấu hình reviewer phù hợp |

## 10. Bài thực hành tổng hợp

**Bối cảnh:** Nhóm phát triển `checkout-api` trong workspace `acme-engineering`, project `COMMERCE`. Repository dùng Node.js, có `src/` và `tests/` nhưng chưa có tài liệu chuẩn. Nhóm muốn onboarding nhanh, bảo vệ cấu hình cục bộ và đưa tài liệu qua review.

### Yêu cầu

1. Tạo hoặc sửa `README.md`, có các phần mục đích, yêu cầu môi trường, chạy cục bộ, test, cấu hình, đóng góp và đầu mối hỗ trợ.
2. Tạo `.gitignore`, ít nhất bỏ qua `node_modules/`, `dist/`, `coverage/`, `.env` và `*.log`; vẫn cho phép theo dõi `.env.example`.
3. Tạo `docs/architecture.md` (thành phần và sơ đồ đơn giản), `docs/api.md` (ít nhất một endpoint giả định) và `docs/runbook.md` (health check, nơi xem log, cách xử lý sự cố).
4. Dùng `git status`, `git check-ignore` và `git diff --cached` kiểm tra file trước commit.
5. Đưa thay đổi vào branch riêng, mở PR mô tả mục đích, test tài liệu và rủi ro.
6. Sau merge, mở trang **Source** trên Bitbucket, đọc README và đi tới ba file docs qua link.

**Gợi ý một đoạn trong `docs/architecture.md`:**

```markdown
# Kiến trúc Checkout API

## Thành phần
- HTTP API: nhận yêu cầu checkout.
- Payment adapter: gọi cổng thanh toán.
- Order store: lưu trạng thái đơn hàng.

## Luồng chính
Client → Checkout API → Payment adapter
                     → Order store

## Phụ thuộc
- Cổng thanh toán: timeout, retry và idempotency cần có chính sách.
- Kho dữ liệu: cần migration tương thích với phiên bản đang chạy.

## Liên hệ
Commerce Backend chịu trách nhiệm review thay đổi kiến trúc.
```

### Tiêu chí đạt

- Người ngoài nhóm thực hiện được các bước khởi động theo README trên môi trường đã định nghĩa.
- File `.env` không bị thêm nhầm vào staging, `.env.example` có thể commit và không có secret thật.
- Có đường dẫn từ README tới tài liệu chuyên sâu phù hợp.
- Mọi thay đổi nằm trong PR rõ mục đích; reviewer kiểm tra nội dung và pipeline/merge checks nếu có.
- Nhóm giải thích được vì sao `.gitignore` không xóa secret khỏi lịch sử Git.

### Tự kiểm tra

1. Vì sao nên chọn **Include a README? → No** nếu đã có một Git repository trên máy và chuẩn bị push cả lịch sử?
2. `.gitignore` khác gì `README.md` về đối tượng sử dụng và chức năng?
3. Pattern `.env.*` có thể gây vấn đề gì cho `.env.example`, và xử lý ra sao?
4. Tại sao không nên ignore `package-lock.json` trong một dự án Node.js thông thường?
5. Xóa `.env` khỏi commit mới có khiến token từng xuất hiện ở commit cũ trở nên an toàn không?
6. Khi cấu hình lệnh build thay đổi, những phần tài liệu nào cần được cập nhật?
7. Vì sao một file `docs/runbook.md` cần được reviewer vận hành xác nhận trước khi dùng khi có sự cố?

## 11. Tài liệu tham khảo

- [Atlassian Support — Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/): chọn workspace/project, repository, private và tùy chọn tạo README.
- [Atlassian Support — README content](https://support.atlassian.com/bitbucket-cloud/docs/readme-content/): thêm, sửa và hiển thị README trong giao diện Bitbucket.
- [Atlassian Support — Add unversioned code to a repository](https://support.atlassian.com/bitbucket-cloud/docs/add-unversioned-code-to-a-repository/): khởi tạo Git local và push lên Bitbucket.
- [Atlassian Support — Reduce repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/): tránh commit build artifact, dependency và file không cần thiết.
- [Git Documentation — gitignore](https://git-scm.com/docs/gitignore): cú pháp pattern, ưu tiên và giới hạn với file đã tracked.
- [Git Documentation — git rm](https://git-scm.com/docs/git-rm): ngừng theo dõi tệp bằng tùy chọn `--cached`.

> **Ghi nhớ:** README giúp đồng đội **bắt đầu**, `.gitignore` giúp Git **theo dõi đúng những gì cần version**, và `docs/` giúp cả nhóm **hiểu, thay đổi và vận hành** dự án. Cả ba cần được duy trì cùng mã nguồn qua pull request và code review.
