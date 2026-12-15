# Thiết kế README hỗ trợ người mới sử dụng repository trên Bitbucket Cloud

Một repository có thể chứa mã nguồn rất tốt nhưng vẫn khó sử dụng nếu người mới không biết **dự án làm gì, cần quyền gì, cài môi trường ra sao, chạy lệnh nào và hỏi ai khi gặp lỗi**. Tệp **`README.md`** là điểm khởi đầu để trả lời những câu hỏi đó ngay khi người đọc mở repository trên Bitbucket Cloud hoặc vừa clone mã về máy.

Bài thuộc chương **Tài liệu dự án** của mô-đun **COLLABORATION_BITBUCKET**. Thiết kế README tốt giúp các thành viên nhanh chóng tham gia quy trình cộng tác trên workspace/repository Git, tạo branch, mở pull request (PR), code review và tuân theo merge checks. README cũng nên hướng người đọc đến tài liệu Bitbucket Pipelines, runner, webhook, bảo mật và phát hành **khi thực sự cần**, thay vì dồn toàn bộ tài liệu vận hành vào một trang dài.

> **Phạm vi:** Hướng dẫn dành cho **Bitbucket Cloud** và repository Git. Ví dụ `acme-dev/order-api` chỉ là dự án giả định; lệnh, file và phiên bản công cụ trong ví dụ cần được điều chỉnh theo repository thực. Không sao chép cấu hình minh họa vào sản xuất khi chưa được nhóm xác nhận.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định **đối tượng đọc** README và các câu hỏi người mới phải được giải đáp.
2. Thiết kế cấu trúc README gồm giới thiệu, điều kiện tiên quyết, quickstart, cấu hình, kiểm thử, cộng tác và hỗ trợ.
3. Viết các lệnh clone/cài đặt/chạy thử **cụ thể, có thể kiểm chứng** thay vì chỉ ghi “cài dependencies”.
4. Phân biệt thông tin **bắt buộc ở README** với tài liệu chi tiết nên chuyển sang `docs/`, `CONTRIBUTING.md` hoặc trang vận hành.
5. Trình bày thông tin truy cập repository private và biến môi trường mà **không để lộ secret**.
6. Tạo và cập nhật README trên Bitbucket Cloud bằng giao diện hoặc thông qua branch/PR.
7. Kiểm tra README bằng cách thực hiện lại các bước trên một môi trường sạch.
8. Lập checklist và quy trình duy trì README khi mã, công cụ và cách phát hành thay đổi.

## 2. README là “cửa vào” của repository, không phải kho lưu trữ mọi thứ

Atlassian mô tả README là tài liệu tham chiếu cho người ghé repository và các bước giúp họ đưa ứng dụng vào hoạt động. Trong Bitbucket Cloud, README có thể được tạo ngay khi lập repository; tệp **`README.md`** được diễn giải như Markdown và có thể được chỉnh sửa từ giao diện Source. Bitbucket còn hỗ trợ một số định dạng README khác, nhưng Markdown phù hợp với phần lớn nhóm phát triển do dễ đọc trong Git và có thể review qua diff.

### Ba nhóm người đọc thường gặp

| Người đọc | Họ cần biết trong vài phút đầu | Họ thường cần sau đó |
| --- | --- | --- |
| **Developer mới vào dự án** | Repo này làm gì, quyền clone, phiên bản công cụ, lệnh chạy và test. | Cấu trúc mã, cách tạo branch/PR, style và quy trình review. |
| **Reviewer hoặc developer nhóm khác** | Mục đích dịch vụ, cách xác minh thay đổi, API/hợp đồng liên quan. | Tài liệu kiến trúc, quy ước kiểm thử và tác động tích hợp. |
| **QA, DevOps hoặc người trực hỗ trợ** | Môi trường, dependencies, endpoint kiểm tra sức khỏe, link CI/CD. | Hướng dẫn triển khai, sự cố, log, rollback và liên hệ phụ trách. |

README tốt tạo **một đường đi ngắn nhất cho trường hợp phổ biến**, sau đó cung cấp liên kết tới hướng dẫn chi tiết. Người mới không nên phải đọc toàn bộ kiến trúc chỉ để chạy một unit test.

### Tiêu chí thành công quan sát được

Một người được cấp quyền phù hợp và có kiến thức nền cần thiết có thể:

- Nhận ra repository này thuộc dịch vụ/sản phẩm nào và **không** thuộc phạm vi nào.
- Clone đúng repo và đúng branch mặc định, biết liên hệ ai nếu không có quyền.
- Xác định prerequisites, cài dependencies và cấu hình tối thiểu.
- Chạy dịch vụ hoặc ít nhất chạy bộ kiểm thử được hỗ trợ; hiểu kết quả thành công mong đợi.
- Tìm đúng tài liệu nếu cần thêm secret, dịch vụ phụ trợ, quyền CI/CD hoặc thông tin nghiệp vụ.
- Biết cách đề xuất sửa mã/tài liệu qua branch và pull request.

README không thể thay thế quyền truy cập thật: một đường link tới repository private không giúp người không được phân quyền đọc mã. README cũng không nên phát tán credential để “giúp người mới vào nhanh”.

## 3. Nguyên tắc thiết kế: ngắn ở đầu, sâu khi cần

| Nguyên tắc | Cách áp dụng | Tránh |
| --- | --- | --- |
| **Nói rõ mục đích** | Mô tả dự án trong 2–4 câu, có người dùng và bài toán. | “Đây là repo của team A” mà không nói ứng dụng làm gì. |
| **Quickstart trước chi tiết** | Đặt đường đi nhanh có thể sao chép gần đầu README. | Để 20 trang thiết kế phía trước lệnh chạy đầu tiên. |
| **Mỗi bước có điều kiện và kết quả** | Ghi “cần Node LTS theo `.nvmrc`”, lệnh, nơi kiểm tra thành công. | “Cài Node mới nhất rồi chạy như bình thường”. |
| **Tách yêu cầu bắt buộc và tùy chọn** | Đánh dấu “chạy unit test không cần DB”, “integration test cần Docker”. | Buộc mọi người cài cả hệ thống production cho tác vụ đơn giản. |
| **Liên kết chi tiết đúng nơi** | Dùng `docs/setup.md`, `docs/architecture.md`, `CONTRIBUTING.md` khi các tệp tồn tại. | Copy cùng một nội dung dài ra nhiều chỗ dễ sai lệch. |
| **An toàn mặc định** | Dùng giá trị giả và `.env.example`; dẫn tới quy trình cấp secret. | Dán token, mật khẩu hoặc URL nội bộ nhạy cảm vào README. |
| **Được kiểm tra như code** | Thử lại lệnh trên môi trường sạch và review README trong PR. | Ghi lệnh từng đúng vào năm trước rồi không cập nhật. |

### Sơ đồ hành trình đọc README

```mermaid
flowchart TD
    A["Người mới mở repository"] --> B["README: Dự án là gì?"]
    B --> C["Quyền truy cập và prerequisites"]
    C --> D["Clone + cài dependencies"]
    D --> E["Cấu hình local bằng dữ liệu mẫu"]
    E --> F["Chạy ứng dụng / chạy test"]
    F --> G{"Đúng kết quả mong đợi?"}
    G -->|"Có"| H["Làm việc trên feature branch và PR"]
    G -->|"Không"| I["Troubleshooting + kênh hỗ trợ"]
    I --> E
    H --> J["Tài liệu sâu: docs/, CI/CD, kiến trúc"]
```

Sơ đồ này dành cho mục đích học tập; **không mặc định Bitbucket Cloud sẽ render mọi loại sơ đồ Mermaid bên trong README**. Trong README thực tế, dùng liên kết hoặc sơ đồ/ảnh có khả năng hiển thị đã kiểm chứng.

## 4. Những phần nên có trong README của một repository

Không có mẫu duy nhất áp dụng cho mọi dự án. Với ứng dụng hay dịch vụ mà người khác cần chạy trên máy, cấu trúc sau thường đủ rõ:

| Thứ tự | Mục | Nội dung cần thiết |
| --- | --- | --- |
| 1 | **Tên và giới thiệu** | Tên chính thức, mục đích, giá trị, trạng thái hoặc phạm vi. |
| 2 | **Bắt đầu nhanh (Quickstart)** | Đường đi ngắn nhất từ clone tới kết quả thành công. |
| 3 | **Yêu cầu hệ thống** | Git, runtime, package manager, Docker/database nếu bắt buộc, quyền cần có. |
| 4 | **Cấu hình local** | Biến môi trường, file mẫu, cách nhận secret qua kênh được phê duyệt. |
| 5 | **Lệnh thường dùng** | Run, test, lint, build, format; giải thích khi nào dùng. |
| 6 | **Tổng quan cấu trúc** | Các thư mục quan trọng và điểm bắt đầu đọc mã. |
| 7 | **Quy trình đóng góp** | Quy ước branch/commit, PR, reviewer, merge checks và CI. |
| 8 | **Troubleshooting** | Lỗi gặp nhiều nhất, nguyên nhân và bước kiểm tra an toàn. |
| 9 | **Tài liệu liên quan** | Kiến trúc, API, triển khai, bảo mật, vận hành, ADR khi có. |
| 10 | **Liên hệ và sở hữu** | Nhóm phụ trách, kênh hỗ trợ, cách báo lỗi hoặc đề nghị thay đổi. |

**Ưu tiên thông tin cần để thành công lần đầu**; chẳng hạn thư viện chỉ cung cấp SDK có thể thay “chạy server” bằng “cài thư viện và chạy ví dụ đầu tiên”. Repo chỉ chứa IaC không nên giả vờ có một `npm run dev`; thay bằng kế hoạch kiểm tra định dạng, quyền cloud và cách chạy môi trường an toàn.

### README không phải nơi phù hợp cho mọi chi tiết

| Tài liệu | Nên chứa nội dung gì? | Liên hệ với README |
| --- | --- | --- |
| `README.md` | Giới thiệu, quickstart, lệnh chính, liên kết tới chi tiết. | **Trang bắt đầu** cho người mới. |
| `CONTRIBUTING.md` | Quy ước branch, commit, PR, review, test và chất lượng mã. | README trỏ đến khi muốn đóng góp. |
| `docs/setup.md` | Hướng dẫn đầy đủ đa hệ điều hành, dịch vụ phụ trợ, dữ liệu mẫu. | README chỉ ghi quickstart và link tới setup nâng cao. |
| `docs/architecture.md` | Kiến trúc, thành phần, luồng dữ liệu, quyết định thiết kế. | README chỉ tóm tắt 1 đoạn và link. |
| `docs/runbook.md` | Triển khai, monitoring, alert, rollback, xử lý sự cố. | README ghi nơi tìm, không đặt dữ liệu nhạy cảm trong trang công khai. |
| `SECURITY.md` hoặc chính sách nội bộ | Cách báo cáo lỗ hổng và nguyên tắc bảo mật. | README chỉ hướng đúng kênh; không công bố lỗ hổng/secret. |
| `bitbucket-pipelines.yml` | Khai báo các bước CI/CD của Bitbucket Pipelines. | README giải thích lệnh local tương ứng, link build nếu có. |
| Jira / Confluence / Wiki | Yêu cầu nghiệp vụ, quyết định nhóm, tài liệu nhiều bộ phận. | README dẫn link có chủ sở hữu, không để thông tin cốt lõi rời rạc. |

Không nhất thiết tạo tất cả các tệp này cho một dự án nhỏ. **Chỉ dẫn đường dẫn thật sự tồn tại** hoặc ghi rõ tài liệu đang được xây dựng; link hỏng thường gây bối rối hơn việc chưa có mục đó.

## 5. Thiết kế quickstart: từ môi trường sạch tới kết quả đầu tiên

Đây là phần quan trọng nhất đối với người mới. Một quickstart hữu ích bao gồm **điều kiện đầu vào, lệnh cụ thể, kết quả mong đợi và vị trí xử lý lỗi**.

### Bước 1 — Ghi rõ prerequisites

Không nên chỉ ghi “đã cài môi trường”. Ví dụ tốt hơn:

```text
Yêu cầu cho môi trường phát triển:
- Git: để clone mã và gửi pull request.
- Node.js: dùng phiên bản được khai báo trong .nvmrc/package.json.
- npm: dùng với package-lock.json đã commit.
- Git Credential Manager (HTTPS) hoặc SSH key đã đăng ký trong Bitbucket.
- Quyền Read repository để clone; quyền Write nếu muốn push branch.
```

**Cần phân biệt:**

- **Phiên bản bắt buộc:** ghi nguồn quy định chính xác (`.nvmrc`, `engines`, file công cụ hoặc tài liệu project). Không viết “Node mới nhất” nếu dự án chỉ hỗ trợ một dòng phiên bản.
- **Phần mềm chỉ dùng cho test nâng cao:** đánh dấu tùy chọn; chẳng hạn Docker cần cho integration tests nhưng không cần chạy unit tests.
- **Tài khoản và quyền:** ai được mời vào workspace/repository, cần VPN/SSO hay không; tránh mô tả thao tác mở quyền public như một cách vượt lỗi.

### Bước 2 — Hướng dẫn clone đúng repository

Bitbucket Cloud có nút **Clone** trong repository. README nên chỉ rõ người đọc **sao chép URL từ nút Clone** hoặc cung cấp URL nhất quán với workspace/repo hiện tại:

```bash
# Ví dụ HTTPS: phù hợp khi đã thiết lập Git Credential Manager
git clone https://bitbucket.org/acme-dev/order-api.git
cd order-api

# Hoặc SSH: dùng thay HTTPS nếu máy đã cấu hình SSH key
# git clone git@bitbucket.org:acme-dev/order-api.git
```

Hai URL trên là **ví dụ**, không phải repository thực. Với repo private, người dùng cần được cấp quyền đọc. Đăng nhập trên trình duyệt Bitbucket **không tự bảo đảm Git CLI qua SSH/HTTPS đã xác thực**: HTTPS có thể dùng Git Credential Manager/API token; SSH cần private key tương ứng public key đã đăng ký.

### Bước 3 — Cài dependencies theo lockfile

Với **dự án Node.js dùng npm và có `package-lock.json`**:

```bash
node --version
npm --version
npm ci
```

`npm ci` dùng dependency tree theo lockfile và thường phù hợp để cài đặt có tính tái lập. Nếu dự án dùng pnpm, Yarn, Gradle, Maven, Python hoặc Go, README phải ghi đúng **công cụ và lệnh của dự án đó**. Không chép `npm ci` sang repository không dùng npm hoặc không có lockfile.

### Bước 4 — Cấu hình từ file mẫu

Nếu app cần biến môi trường, cung cấp file mẫu được phép commit, chẳng hạn `.env.example`, và ghi rõ đường đi:

```bash
# macOS/Linux/Git Bash
cp .env.example .env

# Windows PowerShell (chạy một trong hai lệnh, không chạy cả hai)
# Copy-Item .env.example .env
```

Mẫu cho ứng dụng demo **không cần secret**:

```dotenv
PORT=3000
LOG_LEVEL=info
```

Trong README thực, mỗi biến nên có bảng:

| Biến | Bắt buộc? | Ví dụ không nhạy cảm | Chức năng |
| --- | --- | --- | --- |
| `PORT` | Không, nếu có default | `3000` | Cổng HTTP của ứng dụng. |
| `LOG_LEVEL` | Không | `info` | Mức độ ghi log local. |
| `DATABASE_URL` | Tùy kiến trúc | `<local-db-connection-string>` | Chuỗi kết nối DB; không commit giá trị thật. |
| `API_TOKEN` | Chỉ khi tích hợp cần | `<provided-securely>` | Bí mật phải nhận qua cơ chế cấp quyền riêng. |

**Bảo mật:** Không đưa secret thật vào `.env.example`, README, commit message, screenshot, PR hoặc kết quả CI. `.env` chứa bí mật cần nằm ngoài Git (thường được bảo vệ bằng `.gitignore`); việc đổi `.gitignore` sau khi secret đã commit **không xóa secret khỏi lịch sử**, phải thu hồi/đổi bí mật theo quy trình.

### Bước 5 — Chạy ứng dụng và xác nhận kết quả

Trong **ví dụ ứng dụng Node.js giả định** có script `dev` trong `package.json` và endpoint `GET /health`:

```bash
npm run dev
```

Trong terminal khác:

```bash
curl http://localhost:3000/health
```

Kết quả mong đợi của ứng dụng **minh họa**:

```json
{"status":"ok"}
```

Để người đọc biết đã hoàn thành, README của repository thực phải mô tả **đúng kết quả có thể quan sát**: URL, log khởi động, code HTTP, endpoint hoặc câu lệnh kiểm tra. Nếu không có endpoint health, hãy thay bằng test/CLI output thật. Không ghi mẫu `{"status":"ok"}` khi hệ thống không triển khai nó.

### Bước 6 — Chạy kiểm thử tối thiểu

```bash
# Chỉ dùng khi package.json của repository có các script tương ứng
npm test
npm run lint
```

README nên nêu **những lệnh phải pass trước khi tạo PR**, lệnh chạy unit test nhanh, lệnh integration test cần dịch vụ phụ trợ và cách xem Pipeline trên Bitbucket. Nếu một lệnh có thể xóa dữ liệu, migrate schema hoặc tương tác production, **không** đưa vào quickstart như thao tác mặc định.

## 6. Ví dụ README hoàn chỉnh ở mức tối thiểu

Dưới đây là **mẫu `README.md` cho một ứng dụng Node.js giả định** tên `order-api`. Giả định repo thật có `package-lock.json`, `.env.example`, `package.json` chứa các script `dev`, `test`, `lint`, endpoint `/health` và các tệp trong `docs/`. Mẫu này là khung thiết kế, **không phải README đã được xác minh cho dự án đang tồn tại**.

````markdown
# Order API

Dịch vụ nội bộ xử lý và kiểm tra đơn hàng trước khi lưu vào hệ thống.
Repository này chứa API và unit tests; giao diện web nằm ở repository khác.

## Bắt đầu nhanh

Yêu cầu: Git; Node.js theo `.nvmrc`; npm; quyền Read trên repository.

1. Clone mã:

   ```bash
   git clone https://bitbucket.org/acme-dev/order-api.git
   cd order-api
   ```

2. Cài dependencies:

   ```bash
   npm ci
   ```

3. Tạo cấu hình local:

   ```bash
   cp .env.example .env
   # PowerShell: Copy-Item .env.example .env
   ```

   Không đưa secret thật vào `.env.example` hoặc Git.

4. Chạy dịch vụ:

   ```bash
   npm run dev
   ```

5. Trong terminal khác, kiểm tra:

   ```bash
   curl http://localhost:3000/health
   ```

   Kỳ vọng: HTTP 200 và `{"status":"ok"}`.

## Lệnh phát triển

| Lệnh | Tác dụng |
| --- | --- |
| `npm run dev` | Khởi động ứng dụng local. |
| `npm test` | Chạy unit tests. |
| `npm run lint` | Kiểm tra quy tắc style/static analysis. |

## Cấu hình

| Biến | Mặc định | Ghi chú |
| --- | --- | --- |
| `PORT` | `3000` | Cổng HTTP local. |
| `LOG_LEVEL` | `info` | Mức log khi phát triển. |

Xem thêm [hướng dẫn cài đặt](docs/setup.md) khi cần môi trường nâng cao.

## Cấu trúc

- `src/`: mã API và logic nghiệp vụ.
- `test/`: unit tests.
- `docs/`: kiến trúc và hướng dẫn chi tiết.
- `bitbucket-pipelines.yml`: cấu hình CI.

## Đóng góp

1. Tạo branch `feature/<jira-key>-mo-ta-ngan` từ nhánh tích hợp.
2. Commit đúng phạm vi và chạy `npm test` / `npm run lint`.
3. Push branch, mở PR trên Bitbucket vào đúng nhánh đích.
4. Mời reviewer, xử lý comment/task và chờ merge checks.

Xem [quy ước đóng góp](CONTRIBUTING.md).

## Xử lý lỗi

- `npm ci` lỗi: kiểm tra phiên bản Node và `package-lock.json`.
- Cổng 3000 đang được sử dụng: thay `PORT` hoặc dừng tiến trình cũ.
- Không clone được repository private: kiểm tra quyền Read và SSH/HTTPS credential.

## Hỗ trợ và tài liệu

- [Kiến trúc](docs/architecture.md)
- [Hướng dẫn chạy local nâng cao](docs/setup.md)
- [Runbook](docs/runbook.md) — chỉ người có quyền nội bộ.
- Chủ sở hữu: nhóm Order Platform; liên hệ qua kênh hỗ trợ đã công bố nội bộ.

Trước khi gửi yêu cầu hỗ trợ, cung cấp tên lệnh, lỗi đã che thông tin nhạy cảm,
phiên bản runtime và commit hash (không gửi token hoặc nội dung `.env`).
````

### Vì sao mẫu này dễ tiếp cận?

- Hai câu mở đầu trả lời **đây là dự án gì và không chứa gì**.
- Lệnh theo thứ tự thao tác thực tế; không yêu cầu người mới tự đoán lệnh.
- Mỗi bước có đầu vào và kết quả mong đợi để tự kiểm tra.
- Dùng biến môi trường mẫu, không cung cấp credential thật.
- Có lối đi tiếp theo để đóng góp bằng PR hoặc đọc kiến trúc/triển khai.
- Người mới biết nơi hỏi khi gặp lỗi và thông tin cần gửi khi nhờ hỗ trợ.

**Bước quan trọng trước khi dùng mẫu:** Kiểm tra tất cả script, tên branch, file, endpoint, quyền và link tài liệu trên repository thật. Nếu `docs/runbook.md` chưa tồn tại hoặc không dành cho mọi người có quyền Read, sửa link/cách diễn đạt; không dùng URL giả như tài liệu chính thức.

## 7. Cách viết Markdown dễ đọc trên Bitbucket

Bitbucket Cloud có thể phân tích và hiển thị `README.md` theo Markdown. Để khả năng đọc tốt trên trình duyệt lẫn trong Git, nên dùng cú pháp Markdown phổ biến:

### Heading rõ thứ bậc

```markdown
# Tên dịch vụ
## Bắt đầu nhanh
### Cấu hình Windows
### Cấu hình macOS/Linux
## Đóng góp
```

Chỉ dùng một tiêu đề cấp 1 cho tên dự án trong cấu trúc thông thường. Các phần theo nhu cầu độc lập dùng `##`, phần con dùng `###`. Tránh nhảy cấp hoặc dùng chữ in đậm thay toàn bộ heading, vì người đọc khó điều hướng.

### Khối lệnh có tên ngôn ngữ

````markdown
```bash
npm ci
npm test
```
````

Đánh dấu `bash`, `powershell`, `json`, `yaml`, `dotenv`... khi phù hợp để giúp đọc code dễ hơn. Không đưa dấu `$` của terminal prompt vào dòng lệnh cần copy nếu làm người dùng copy sai.

### Bảng và liên kết tương đối

Với tài liệu có trong cùng repository:

```markdown
[Hướng dẫn cài đặt](docs/setup.md)
[Quy ước đóng góp](CONTRIBUTING.md)
```

Liên kết tương đối thường giúp tài liệu đi theo các branch hoặc repository được fork; tuy nhiên hãy **bấm kiểm tra link trong giao diện Bitbucket** sau khi commit, nhất là liên kết có khoảng trắng, ký tự đặc biệt, đường dẫn thay đổi hoặc tệp chỉ có trên một branch.

Nếu link dẫn tới Jira, Confluence hoặc dashboard CI nội bộ, nói rõ đây là **tài nguyên cần đăng nhập/quyền truy cập**, tránh để người đọc nghĩ trang hỏng khi gặp thông báo 403. Không đưa token vào URL hoặc query string của link tài liệu.

### Hình ảnh, badge và sơ đồ

- Ảnh chỉ nên dùng khi giải thích có giá trị hơn văn bản; đặt tệp ảnh ở nơi được quản lý trong repo, có mô tả thay thế ngắn và không chứa credential.
- Badge build, coverage, release hữu ích **nếu liên kết/giá trị thực sự cập nhật**. Không dùng badge màu xanh tĩnh để tạo cảm giác Pipelines đã pass.
- Với sơ đồ kiến trúc phức tạp, cung cấp nguồn hình ảnh và lời giải thích bằng văn bản. Không mặc định mọi kiểu sơ đồ hoặc extension Markdown sẽ hiển thị giống GitHub trên Bitbucket.
- Giới hạn bảng quá rộng, ảnh kích thước lớn hoặc các đoạn log dài; đặt log chi tiết tại tài liệu phụ/CI nếu cần.

## 8. Tạo và cập nhật README trong Bitbucket Cloud

### Cách A — Tạo README khi lập repository

Theo hướng dẫn Atlassian, khi tạo một repository mới trong Bitbucket Cloud có trường **Include a README?**; bạn có thể chọn tạo README từ **tutorial/template** hoặc không tạo. Với repository mới chưa có mã, README giúp người ghé trang Source nhận được nội dung định hướng ban đầu.

**Nếu bạn đã có một repository Git local với commit sẵn**, cần xem kỹ lựa chọn tạo README từ xa: việc để Bitbucket tạo commit README ban đầu sẽ khiến lịch sử remote và local không cùng điểm xuất phát, có thể gây thêm bước đồng bộ trước push. Khi đó có thể tạo repository rỗng và thêm README qua nhánh/commit theo lịch sử hiện tại.

### Cách B — Thêm/sửa README ngay trên Bitbucket

1. Mở đúng workspace → repository → **Source**.
2. Nếu repository chưa có README, tìm thao tác **Create a README**.
3. Nếu đã có, chọn **Edit README** khi có quyền.
4. Viết hoặc chỉnh sửa `README.md` và xem phần hiển thị tương ứng.
5. Lưu/commit thay đổi theo quyền và giao diện hiện hành; kiểm tra nội dung sau khi hiển thị.

Sửa trực tiếp trên giao diện có thể thích hợp với nội dung nhỏ ở repository được cho phép. Nhưng với repository yêu cầu **PR, reviewer, merge checks hoặc branch restrictions**, hãy tuân thủ quy trình branch/PR; người có quyền Read không thể tùy ý sửa README, và nhánh bảo vệ có thể chặn ghi trực tiếp.

### Cách C — Cập nhật README qua Git và pull request

Đây thường là lựa chọn tốt cho nhóm nhiều người vì người review thấy chính xác dòng tài liệu được thay đổi:

```bash
# Trong clone đã được xác thực và có quyền ghi branch
git fetch origin
git switch main
git pull --ff-only origin main

# Tạo branch tài liệu; dùng đúng nhánh nền của repository thật
git switch -c docs/improve-readme-onboarding

# Chỉnh sửa README.md bằng editor, sau đó:
git diff -- README.md
git add README.md
git commit -m "docs: explain local setup for new contributors"
git push -u origin docs/improve-readme-onboarding
```

Sau khi push, tạo PR `docs/improve-readme-onboarding → main` **nếu `main` là nhánh tích hợp đúng**; ghi rõ README giúp giải quyết vấn đề gì, lệnh nào đã thử, hệ điều hành nào đã kiểm tra và có ảnh hưởng tới onboarding/Pipelines không.

Nếu `main` là nhánh được bảo vệ, việc mở PR không cho phép bạn tự merge khi thiếu quyền hoặc chưa đạt merge checks. Với tổ chức dùng Jira, có thể thêm issue key trong branch/commit/PR theo quy ước, nhưng không tự tạo key không tồn tại.

## 9. Cách kiểm chứng README bằng “lần đầu thiết lập”

**Không đánh giá README chỉ vì văn bản trông đẹp.** Hãy kiểm tra như một người chưa biết dự án.

### Kiểm tra ở ba mức

| Mức | Cách làm | Tiêu chí PASS |
| --- | --- | --- |
| **Tĩnh** | Đọc README, kiểm tra headings, các đường dẫn, lệnh và tên tệp có tồn tại. | Không có link hỏng, phiên bản/đường dẫn mâu thuẫn, secret hoặc placeholder chưa xử lý. |
| **Thực thi** | Clone lại trên thư mục/môi trường sạch, chạy từng bước theo đúng README. | Lệnh chạy được với prerequisites đã ghi, có kết quả có thể quan sát. |
| **Người mới** | Đưa README cho một thành viên chưa quen dự án làm theo, không hướng dẫn miệng. | Người đó hoàn thành quickstart hoặc chỉ ra vấn đề cụ thể trong tài liệu. |

### Checklist kiểm thử kỹ thuật

1. **Bắt đầu từ trạng thái sạch:** không phụ thuộc các package global hay file cấu hình cũ vô tình có trên máy tác giả.
2. **Quyền cần có:** với repo private, thử bằng vai trò developer mới được cấp quyền đúng, không dùng tài khoản Admin làm chuẩn duy nhất.
3. **Hệ điều hành:** nếu nhóm dùng cả Windows và macOS/Linux, thử lệnh khác biệt quan trọng (đặc biệt `cp`/PowerShell, shell script và path).
4. **Phiên bản:** so khớp runtime, package manager và lockfile thực; tránh chỉ thử trên máy có phiên bản khác với README.
5. **Ứng dụng và test:** chạy đúng script được hướng dẫn, ghi kết quả mong đợi và cách dừng ứng dụng.
6. **Link:** mở đường dẫn tới Jira, Confluence, docs/ và CI bằng tài khoản đúng vai trò để nhận biết yêu cầu quyền.
7. **Bảo mật:** kiểm tra `git status` sau bước cấu hình; file chứa secret không được hiển thị để chuẩn bị commit.

Nếu quickstart chỉ chạy được sau khi một đồng nghiệp gửi thêm hai lệnh qua chat, README còn thiếu hai lệnh đó hoặc thiếu thông tin dẫn tới hướng dẫn phù hợp. **Ghi lại khoảng trống** và tạo PR cập nhật README.

### Mẫu bảng kết quả kiểm tra README

| Bước | Môi trường | Kết quả mong đợi | Kết quả thực tế | Hành động |
| --- | --- | --- | --- | --- |
| Clone | Git + SSH trên Windows | Clone repo private được cấp quyền | PASS / FAIL | Kiểm tra quyền/SSH nếu lỗi. |
| Dependencies | Node theo `.nvmrc` | `npm ci` hoàn tất | PASS / FAIL | Kiểm tra lockfile/Node. |
| Local config | PowerShell | Tạo `.env` từ file mẫu | PASS / FAIL | Ghi lệnh `Copy-Item` rõ ràng. |
| Run | Local | Ứng dụng lắng nghe ở cổng tài liệu mô tả | PASS / FAIL | Kiểm tra `PORT`, dependency phụ trợ. |
| Test | Local/CI | Unit test chạy và pass | PASS / FAIL | Sửa test hoặc hướng dẫn chưa đúng. |

## 10. Lỗi onboarding phổ biến và cách README nên giúp xử lý

| Vấn đề của người mới | Nguyên nhân thường gặp | README nên chỉ dẫn |
| --- | --- | --- |
| Clone bị từ chối dù xem được Bitbucket trên trình duyệt. | Chưa cấu hình SSH key/GCM; thiếu quyền Read repo private; dùng sai workspace. | Link clone đúng, phương thức xác thực được hỗ trợ, nơi xin quyền; không bảo họ đổi repo thành public. |
| `npm ci` báo lỗi lockfile. | Thiếu `package-lock.json`, version npm sai, repo dùng package manager khác. | Công cụ và phiên bản chuẩn, cách nhận diện lockfile; không tùy tiện xóa lockfile. |
| `npm run dev` báo “Missing script”. | README ghi lệnh đã đổi hoặc repo không có script đó. | Đọc `package.json` và cập nhật README cùng code thay đổi. |
| Lệnh copy `.env.example` không chạy trên Windows. | Dùng cú pháp Bash trong PowerShell. | Ghi ví dụ `Copy-Item` hoặc script đa nền tảng đã được nhóm hỗ trợ. |
| Ứng dụng chạy nhưng lỗi kết nối DB. | Dịch vụ phụ trợ chưa khởi động, URL/secret không đúng. | Nêu dependency local, cách nhận giá trị cấu hình an toàn và lệnh kiểm tra kết nối không lộ bí mật. |
| Cổng 3000 bị chiếm. | Tiến trình khác đang sử dụng port. | Chỉ cách đổi `PORT` và xác định đúng cổng từ log. |
| Link tới Jira/Confluence báo 403. | Người mới chưa có quyền tài nguyên, không hẳn link sai. | Ghi rõ yêu cầu quyền, chủ sở hữu và kênh đề nghị cấp quyền. |
| README nêu nhánh `develop` nhưng repo chỉ có `main`. | Tài liệu lỗi thời hoặc copy từ repo khác. | Dùng đúng nhánh tích hợp hiện hành; cập nhật README qua PR. |
| Tests local pass nhưng Pipelines fail. | Khác biệt biến môi trường, lockfile, hệ điều hành hoặc công cụ. | Link Pipelines, lệnh test tương đương, nơi tìm log và thông tin cần gửi khi báo lỗi. |
| README có ảnh/badge hỏng sau khi di chuyển repo. | URL tuyệt đối cũ, thiếu quyền hoặc resource không còn. | Ưu tiên liên kết tương đối phù hợp; kiểm tra lại sau chuyển workspace/repo. |

README không cần mô tả mọi lỗi hiếm gặp. Với lỗi phổ biến, nên đưa **một hoặc hai bước chẩn đoán an toàn và liên kết tới troubleshooting chi tiết**. Nếu cần phân tích log, nhắc người dùng che thông tin nhạy cảm trước khi gửi.

## 11. Duy trì README cùng mã nguồn và quy trình phát hành

README nhanh chóng lỗi thời nếu chỉ được viết lúc tạo repo. Nhóm nên coi tài liệu onboarding là một phần của **Definition of Done** cho những thay đổi ảnh hưởng tới người dùng repository.

### Khi nào bắt buộc rà soát README?

- Đổi phiên bản runtime, package manager hoặc lockfile.
- Đổi tên script chạy/test, cấu trúc folder hoặc đường dẫn cấu hình.
- Thêm service phụ trợ, biến môi trường bắt buộc hoặc quy trình xin secret.
- Đổi nhánh mặc định, cách tạo PR, reviewer, merge checks hoặc quyền trên branch.
- Thay đổi setup Bitbucket Pipelines/runner ảnh hưởng lệnh kiểm tra local.
- Đổi API/endpoint kiểm tra sức khỏe hay chuyển repo sang workspace khác.
- Thay đổi chủ sở hữu nhóm, kênh hỗ trợ hoặc đường dẫn tài liệu.

### Quy trình tài liệu như code

```mermaid
flowchart LR
    A["PR thay đổi hành vi setup / build"] --> B["Cập nhật README / docs liên quan"]
    B --> C["Thử quickstart trên môi trường phù hợp"]
    C --> D["Reviewer kiểm tra code và tài liệu"]
    D --> E["Pipelines và merge checks"]
    E --> F["Merge PR"]
```

Ví dụ PR cập nhật `package.json` để đổi `npm run dev` thành `npm run start:dev` cần sửa đồng thời README. Nếu không, mọi người clone commit mới nhất sẽ gặp “Missing script”. Việc sửa tài liệu ở **cùng PR** thường giúp reviewer phát hiện không nhất quán dễ hơn.

### Ai chịu trách nhiệm?

Đặt **owner** cho README tương tự owner của thành phần mã: nhóm phát triển chịu trách nhiệm nội dung kỹ thuật, reviewer kiểm tra lệnh và bảo mật, người mới cung cấp phản hồi onboarding. Không nên chỉ giao cho một người “viết tài liệu” không trực tiếp sử dụng dự án.

Với dự án lớn có nhiều hệ điều hành, có thể định kỳ giao người khác với tác giả thử lại quickstart. Quan trọng là có **bằng chứng tài liệu còn dùng được**, không chỉ một dòng “Updated 2026” ít giá trị.

## 12. Những lỗi thiết kế README cần tránh

| Anti-pattern | Vì sao gây khó khăn | Cách cải thiện |
| --- | --- | --- |
| README chỉ có tên dự án và một câu “contact admin”. | Người mới không thể tự bắt đầu. | Thêm mục đích, prerequisites, clone, quickstart và kênh hỗ trợ. |
| Dán nguyên cả quy trình triển khai production lên đầu README. | Che mất bước bắt đầu; tăng rủi ro dùng nhầm lệnh. | Tóm tắt luồng phát hành, dẫn tới runbook có quyền phù hợp. |
| Dùng lệnh `curl ... | bash` không giải thích nguồn/kiểm tra. | Có thể thực thi mã không được thẩm định. | Ưu tiên lệnh package manager/script đã được nhóm review, giải thích nguồn. |
| Copy README dự án khác rồi quên sửa tên nhánh, file và endpoint. | Tài liệu có vẻ đầy đủ nhưng thực tế sai. | Thử từng lệnh, link và đường dẫn trên repository mới. |
| Cấp sẵn token dùng chung trong README để “đỡ mất thời gian”. | Lộ bí mật, khó truy vết ai sử dụng. | Hướng dẫn xin quyền và dùng secret manager/credential riêng. |
| Ghi “xem Confluence” mà không cung cấp trang/kênh cụ thể. | Người mới không biết tìm chỗ nào. | Dẫn link chính xác có quyền, mô tả tài liệu sẽ trả lời câu hỏi gì. |
| Tất cả thông tin nằm trong ảnh chụp màn hình. | Khó tìm kiếm/copy, nhanh lỗi thời, ảnh có thể lộ dữ liệu. | Dùng văn bản và code block; ảnh chỉ bổ sung ngữ cảnh. |
| Không phân biệt local, test và production. | Người mới dễ chạy lệnh nguy hiểm sai môi trường. | Ghi rõ phạm vi từng lệnh và điều kiện quyền. |
| README nói “build xanh” nhưng badge tĩnh không cập nhật. | Tạo sự tin tưởng sai vào CI/CD. | Chỉ dùng badge nguồn dữ liệu thật, hoặc link tới trang Pipelines. |
| Link không tồn tại trong branch mặc định. | Người đọc bị dẫn tới 404 hoặc trang cũ. | Kiểm tra sau merge và khi đổi tên/move file. |

## 13. Bài thực hành: thiết kế README cho người chưa biết dự án

**Bối cảnh:** Một repository Bitbucket Cloud giả định `acme-dev/inventory-service` chứa dịch vụ quản lý tồn kho. Nhóm có developer mới dùng Windows và macOS; hệ thống kiểm thử dùng Bitbucket Pipelines. Hiện README chỉ có tên dự án.

### Phần A — Xác định nhu cầu

Viết câu trả lời ngắn cho các câu hỏi:

1. Dịch vụ này làm gì, ai sử dụng và phạm vi **không** bao gồm những gì?
2. Người mới cần Git, runtime và công cụ nào? Phiên bản chuẩn được xác định ở đâu?
3. Repo là public hay private; người mới xin quyền Read/Write và cấu hình SSH/HTTPS bằng cách nào?
4. Bước tối thiểu để thấy dịch vụ hoạt động là gì? Có cần database không?
5. Kiểm thử nào phải chạy trước khi mở PR? Pipeline nào phản ánh điều đó?
6. Nếu kẹt ở bước cài đặt, ai là người/nhóm hỗ trợ và cần gửi thông tin gì?

### Phần B — Viết bản README đề xuất

Tạo bản Markdown giả định chứa: mô tả 2–4 câu; Quickstart; Prerequisites; Configuration; Run/Test; Contribution; Troubleshooting; Ownership. Bạn có thể dùng khung ở phần 6, **nhưng phải đổi lệnh/tên tệp để khớp đúng công nghệ bài thực hành** thay vì giữ nguyên Node.js nếu repository không dùng Node.js.

Chèn ít nhất:

- Một khối lệnh clone dùng URL từ Bitbucket giả định;
- Một hướng dẫn cấu hình không chứa secret;
- Một lệnh test với kết quả thành công mong đợi;
- Một liên kết tương đối đến tài liệu phụ **đã có** trong repository giả định;
- Một tình huống lỗi và cách kiểm tra an toàn.

### Phần C — Đánh giá bằng rubric

| Tiêu chí | 0 điểm | 1 điểm | 2 điểm |
| --- | --- | --- | --- |
| Mục đích | Không rõ | Có nhưng mơ hồ | Rõ dịch vụ, phạm vi và người dùng |
| Prerequisites | Không có | Có danh sách nhưng thiếu version/quyền | Có tool, version, quyền và môi trường |
| Quickstart | Không chạy được | Có bước nhưng thiếu kết quả | Có bước rõ, có kết quả kiểm chứng |
| Bảo mật | Lộ secret hoặc gợi ý bỏ qua quyền | Không lộ secret nhưng thiếu hướng dẫn | Có mẫu an toàn và chỉ nơi xin quyền/secret |
| Cộng tác | Không có | Chỉ ghi “gửi PR” | Có branch, test, reviewer và merge checks |
| Bảo trì | Không có | Có link nhưng chưa kiểm tra | Link đúng, owner và quy trình cập nhật |

Tổng tối đa **12 điểm**. Mục tiêu đạt từ **10 điểm** trở lên và **không có lỗi làm lộ secret**. Một README đạt điểm cao nhưng lệnh chạy sai vẫn cần sửa trước khi dùng để onboarding thật.

### Phần D — Tự trả lời

1. README nên trả lời câu hỏi nào trước: kiến trúc tổng thể hay cách chạy bước đầu tiên? Vì sao?
2. Khi nào nên chuyển nội dung khỏi README sang `docs/setup.md`?
3. Vì sao có `.env.example` không đồng nghĩa được phép commit `.env` thật?
4. Tại sao không nên dùng “Node mới nhất” thay cho phiên bản được project hỗ trợ?
5. Đăng nhập Bitbucket bằng browser đã đủ để clone repo private qua SSH chưa?
6. Đổi lệnh build trong `package.json` thì README có cần cập nhật trong cùng PR không?
7. Làm thế nào kiểm tra README thực sự hỗ trợ một người mới, thay vì chỉ có bố cục đẹp?

**Gợi ý:** (1) Mục đích ngắn rồi quickstart, kiến trúc sâu liên kết sau; (2) khi hướng dẫn dài/đa môi trường và không cần cho đường đi đầu tiên; (3) `.env` có thể chứa credential, còn file mẫu dùng placeholder; (4) nguy cơ không tương thích runtime/lockfile; (5) không, cần SSH key/credential phù hợp và quyền repo; (6) có, để tránh “Missing script”; (7) clone sạch, chạy thử, kiểm tra link và để người mới làm theo độc lập.

## 14. Checklist rà soát README trước khi merge

- [ ] Tên và mục đích repository chính xác, có phạm vi dễ hiểu.
- [ ] Người mới thấy Quickstart gần đầu trang.
- [ ] Clone URL là đúng workspace/repository, và hướng dẫn xác thực phù hợp.
- [ ] Prerequisites có runtime/package manager/version/lockfile đúng dự án.
- [ ] Mọi lệnh trong README tồn tại trong code/scripts và đã được chạy thử.
- [ ] Lệnh riêng cho Windows PowerShell hoặc Bash được giải thích nơi cần thiết.
- [ ] Biến môi trường, secrets và quyền truy cập được mô tả an toàn.
- [ ] Có kết quả mong đợi rõ ràng cho lần chạy/test đầu tiên.
- [ ] README trỏ tới `docs/`, `CONTRIBUTING.md`, runbook và công cụ nội bộ chỉ khi liên kết phù hợp.
- [ ] Nội dung phù hợp branch mặc định và chiến lược branch/PR đang dùng.
- [ ] Các quy tắc reviewer, Pipelines và merge checks được tóm tắt hoặc liên kết chính xác.
- [ ] Không có link hỏng, badge giả, hình ảnh lộ bí mật hay nội dung từ repo khác.
- [ ] Người/nhóm chịu trách nhiệm và kênh trợ giúp được chỉ rõ.
- [ ] Người chưa quen repo có thể làm theo mà không cần tác giả hướng dẫn miệng.

## 15. Tài liệu tham khảo

- [Atlassian Bitbucket Cloud — README content](https://support.atlassian.com/bitbucket-cloud/docs/readme-content/): tạo, chỉnh sửa, cách Bitbucket diễn giải README và các định dạng markup.
- [Atlassian Bitbucket Cloud — Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/): tùy chọn Include a README khi tạo repository.
- [Atlassian Bitbucket Cloud — Clone a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/): clone qua SSH/HTTPS và yêu cầu xác thực.
- [Atlassian Bitbucket Cloud — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/): đề xuất thay đổi README qua quy trình review.
- [Git — gitignore](https://git-scm.com/docs/gitignore): loại trừ file local/nhạy cảm khỏi Git tracking trước khi commit.

## Tổng kết

**README tốt là một hướng dẫn bắt đầu có thể kiểm chứng**, không chỉ là lời giới thiệu repository. Hãy giải thích **dự án dùng để làm gì**, cung cấp **quickstart với prerequisites, lệnh và kết quả mong đợi**, mô tả cấu hình an toàn, rồi dẫn đến tài liệu về đóng góp, kiến trúc, CI/CD và hỗ trợ. Trong Bitbucket Cloud, README nên được duy trì cùng mã qua branch/PR và được người mới thử lại trên môi trường phù hợp. Khi README giúp một thành viên có quyền truy cập hợp lệ đi từ “vừa mở repo” đến “chạy/test được và biết cách tạo PR” mà không phải hỏi các bước cơ bản, tài liệu đã đạt mục tiêu onboarding thực tế.
