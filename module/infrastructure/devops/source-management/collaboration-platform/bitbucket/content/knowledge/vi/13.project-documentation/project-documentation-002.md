# Viết Markdown cho mô tả, bình luận và tài liệu trong Bitbucket

> **Mô-đun:** `COLLABORATION_BITBUCKET` — cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; sử dụng merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi và phát hành theo nhóm.  
> **Chương:** Tài liệu dự án  
> **Phạm vi:** **Bitbucket Cloud**, không áp dụng máy móc cho Bitbucket Data Center hoặc Markdown của GitHub/GitLab. Những phần mở rộng và cách hiển thị có thể khác giữa README, pull request, comment và Wiki.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận biết những vị trí sử dụng Markdown trong Bitbucket: `README.md`, `docs/*.md`, mô tả pull request (PR), comment code review và Wiki.
2. Viết heading, danh sách, code block, bảng, trích dẫn, liên kết và hình ảnh bằng cú pháp dễ review qua Git.
3. Tạo README hướng dẫn cài đặt, chạy thử, kiểm thử, đóng góp và liên kết tài liệu dự án.
4. Viết PR description giúp reviewer hiểu thay đổi, bằng chứng test, rủi ro và rollback.
5. Viết bình luận chính xác, sử dụng `@mention`, liên kết đối tượng Bitbucket và tạo PR task khi cần việc bắt buộc.
6. Phân biệt cú pháp Markdown thông thường với các phần mở rộng, giới hạn HTML và checkbox dạng văn bản.
7. Cập nhật tài liệu qua Git/PR, đọc lại bản render, xử lý lỗi và tránh rò rỉ bí mật.

## 1. Markdown được dùng ở đâu trong Bitbucket Cloud?

Markdown là văn bản thuần có cấu trúc. Người đọc có thể hiểu file thô, còn Bitbucket render thành tiêu đề, đoạn văn, danh sách, code và bảng. Tài liệu `.md` nằm trong repository nên có lịch sử Git, diff, người review và khả năng xem theo commit/branch.

**Không phải mọi ô nhập trong Bitbucket đều là trình dựng Markdown giống nhau.**

| Bề mặt | Nên viết gì? | Cách quản lý |
| --- | --- | --- |
| `README.md` | Giới thiệu, yêu cầu môi trường, cài đặt, chạy test, cách đóng góp | File Git trong repository, có thể review qua PR |
| `docs/*.md` | Kiến trúc, API, runbook, ADR, onboarding | File Git, phiên bản hóa cùng code |
| **PR Description** | Mục đích thay đổi, Jira key, test, ảnh hưởng, rollback | Nội dung PR, có thể dùng mẫu mặc định |
| **PR comment** | Câu hỏi, gợi ý sửa, nhận xét tại file hoặc dòng code | Lịch sử hội thoại và review |
| **Repository Wiki** | Tài liệu nhiều trang khi Wiki được bật | Vòng đời biên tập riêng |
| **Project/repository description** | Tóm tắt ngắn cho người tìm đúng dự án | Metadata; không giả định hỗ trợ Markdown đầy đủ |

Ví dụ, repository description có thể là “API xử lý thanh toán của Commerce”; README giải thích cách chạy ứng dụng; PR description giải thích vì sao sửa timeout; comment chỉ ra một đoạn retry cần kiểm tra.

Một repository private có thể chứa tài liệu private; **Markdown không tự tạo quyền truy cập**. Người dùng muốn mở tài liệu, PR hoặc Wiki vẫn cần quyền phù hợp.

### Luồng tài liệu đi cùng thay đổi code

```mermaid
flowchart LR
    J["Jira / yêu cầu"] --> B["Git branch"]
    B --> DOC["README + docs"]
    DOC --> P["Pull request Description"]
    P --> R["Comment / task / review"]
    R --> C["CI + merge checks"]
    C --> M["Merge"]
    M --> S["Tài liệu theo phiên bản code"]
```

Khi thay đổi API, biến môi trường hoặc quy trình triển khai, nên cập nhật tài liệu **trong cùng PR** để reviewer nhìn thấy cả code lẫn hướng dẫn liên quan.

## 2. Cú pháp cơ bản: tiêu đề, đoạn văn và nhấn mạnh

### 2.1. Heading

```markdown
# Checkout API
## Cài đặt
### Yêu cầu môi trường
### Chạy ứng dụng
## Kiểm thử
## Đóng góp
```

Dùng `#` với dấu cách, sau đó đến nội dung tiêu đề. Một README dài nên có một H1 cho tên tài liệu, tiếp theo là các H2, H3 theo phân cấp ý nghĩa. Không nhảy thẳng từ H2 sang H5 chỉ vì thích chữ nhỏ.

### 2.2. Đoạn văn

```markdown
Dịch vụ cung cấp API thanh toán cho hệ thống Commerce.

Môi trường local chỉ dùng thông tin thử nghiệm.
```

Để tách hai đoạn, **chèn một dòng trống**. Không dựa vào một lần Enter đơn lẻ để tạo xuống dòng ở mọi renderer. Viết câu ngắn và giữ một ý chính trong một đoạn.

### 2.3. Bold, italic và inline code

```markdown
**Quan trọng:** Không commit dữ liệu bí mật.

*Gợi ý:* Dùng môi trường thử nghiệm trước.

Chạy `git status` trước khi tạo commit.

File cấu hình nằm ở `bitbucket-pipelines.yml`.
```

Trong ví dụ Markdown thực tế, tên lệnh hoặc file được bao bằng **một dấu backtick ở mỗi đầu**, chẳng hạn `git status`. Phần mẫu ở trên đã hiển thị ký tự đó. Dùng inline code cho lệnh, nhánh, đường dẫn và tên biến; dùng bold có chọn lọc cho điều bắt buộc.

### 2.4. Escape ký tự

Các ký tự `*`, `#`, `[`, `]` và `_` có ý nghĩa đặc biệt trong Markdown. Khi cần hiển thị nguyên ký tự, có thể thêm dấu gạch chéo ngược theo cú pháp được hỗ trợ hoặc bọc trong inline code.

```markdown
# Đây là heading
\# Đây chỉ là chữ có dấu thăng
```

Đừng dựa vào HTML tùy ý để ép định dạng; Bitbucket Cloud có giới hạn HTML riêng.

## 3. Danh sách, checklist và cấu trúc thao tác

### 3.1. Danh sách bullet

```markdown
Trước khi chạy ứng dụng:

- Cài đúng phiên bản runtime.
- Clone repository.
- Chuẩn bị cấu hình thử nghiệm.
- Chạy unit test.
```

### 3.2. Danh sách theo thứ tự

```markdown
1. Tạo branch từ `main`.
2. Sửa mã và cập nhật tài liệu.
3. Chạy kiểm thử.
4. Push branch.
5. Mở pull request.
```

Với tài liệu hướng dẫn thao tác, danh sách đánh số làm rõ thứ tự. Với các điều kiện độc lập, dùng bullet.

### 3.3. Danh sách lồng

```markdown
- Môi trường
  - Local
  - Staging
- Kiểm thử
  - Unit
  - Integration
```

Dùng indent nhất quán, tránh trộn tab và space khiến parser nhận nhầm cấp. Một tài liệu quá nhiều tầng danh sách nên chia thành heading thay vì tăng indent mãi.

### 3.4. Checkbox viết bằng ký tự

```markdown
- [ ] Unit test đã chạy.
- [ ] Không lộ token.
- [x] Đã cập nhật tài liệu API.
```

**Giới hạn quan trọng:** kiểu `- [ ]` thường gặp trong hệ sinh thái Markdown nhưng Bitbucket Cloud dùng các extension cụ thể, nên không thể mặc nhiên coi nó là checkbox tương tác. Ở một số bề mặt, cú pháp có thể hiển thị như văn bản. Dù có render ô checkbox, **nó không phải PR task của Bitbucket** và không được tự tính là “unresolved task” cho merge checks. Muốn giao việc bắt buộc, sử dụng **Create task** trong pull request.

## 4. Inline code, fenced code và tính dễ sao chép

### 4.1. Lệnh ngắn

```markdown
Dùng `git fetch origin` để lấy trạng thái remote mới nhất.
```

Phần code inline không phải lệnh thực thi tự động: chỉ giúp người đọc nhận diện đúng chuỗi cần gõ.

### 4.2. Code block nhiều dòng

Bitbucket Cloud có extension `fenced_code`. Dùng ba dấu backtick, có thể thêm tên ngôn ngữ ngay sau dấu mở:

```bash
git fetch origin
git switch -c docs/COM-210-readme
git status
```

```yaml
pipelines:
  pull-requests:
    "**":
      - step:
          name: Test
          script:
            - npm ci
            - npm test
```

```json
{
  "service": "checkout-api",
  "environment": "development",
  "port": 8080
}
```

Các ví dụ chỉ phù hợp nếu repository có công cụ và script tương ứng. Tên ngôn ngữ như `bash`, `yaml` và `json` giúp tô màu cú pháp nếu renderer hỗ trợ. Tô màu không phải thông tin bắt buộc: nên kèm hướng dẫn bằng chữ.

### 4.3. Khi cần trình bày chính cú pháp Markdown

Để minh họa một block chứa ba dấu backtick, sử dụng **fence ngoài dài hơn**, hoặc dùng indentation và giải thích. Không lồng hai cặp ba-backtick cùng cấp vì parser có thể đóng block sớm.

### 4.4. Tài liệu lệnh an toàn

Không đưa `git reset --hard`, force push, lệnh xóa thư mục hoặc thao tác production vào đoạn “copy tất cả” nếu chưa ghi điều kiện, hậu quả và cách khôi phục. Các lệnh ảnh hưởng dữ liệu cần tiêu đề cảnh báo và chỉ dẫn kiểm tra môi trường trước.

## 5. Liên kết file, URL và mục trong tài liệu

### 5.1. Link Markdown

```markdown
[Tài liệu Git](https://git-scm.com/docs)

[Hướng dẫn cài đặt](docs/setup.md)

[Quay lại README](../README.md)
```

Mẫu chung là `[nội dung hiển thị](URL-hoặc-đường-dẫn)`. Link tuyệt đối hợp với trang bên ngoài; link tương đối hợp với file trong Git repository cùng nhánh.

### 5.2. Ví dụ link giữa các file

```text
checkout-api/
├── README.md
├── docs/
│   ├── setup.md
│   ├── api.md
│   └── architecture.md
└── images/
    └── payment-flow.png
```

Trong `README.md`:

```markdown
- [Cài đặt](docs/setup.md)
- [API contract](docs/api.md)
- [Kiến trúc](docs/architecture.md)
```

Trong `docs/setup.md`:

```markdown
[Trở về README](../README.md)
```

**Phải kiểm tra link trên Bitbucket sau push**, vì trang PR comment, Wiki và Source có URL nền khác nhau. Một đường dẫn tương đối hoạt động trong README không tự bảo đảm sẽ hoạt động khi paste vào PR description.

### 5.3. Link tới Jira và PR

```markdown
- [COM-142: Payment timeout](https://example.atlassian.net/browse/COM-142)
- [PR #58](https://bitbucket.org/acme-engineering/checkout-api/pull-requests/58)
```

Địa chỉ `example.atlassian.net` và `acme-engineering` là **giả định**; không dùng như link thật. Với Bitbucket repository private, link chỉ truy cập được nếu người đọc có quyền. Không đặt token trong URL.

### 5.4. Link tới heading

Link nội bộ có thể sử dụng fragment `#ten-muc`, nhưng cách tạo anchor có thể thay đổi với tiêu đề tiếng Việt và parser. Đừng tự đoán slug của heading quan trọng; mở bản render và copy link tới heading nếu giao diện cho phép, rồi kiểm tra.

## 6. Chèn hình ảnh và diễn giải bằng chữ

Cú pháp:

```markdown
![Sơ đồ luồng thanh toán](images/payment-flow.png)
```

Dấu `!` phân biệt ảnh với link. Alt text nên mô tả ý nghĩa, không chỉ ghi “screenshot”. Nếu lưu ảnh trong Git, dùng đường dẫn phù hợp và commit ảnh thật trước khi thử mở README.

**Không dùng** đường dẫn máy cá nhân như `C:\Users\Developer\Desktop\diagram.png` vì người khác không thể tải ảnh. Không dán screenshot còn token, email khách hàng hoặc dữ liệu production. Với ảnh lớn, tối ưu dung lượng và cân nhắc biểu diễn bằng bảng/list.

Nếu muốn sơ đồ Mermaid, đừng mặc nhiên cho rằng Bitbucket README/PR render Mermaid giống các nền tảng khác. Thử trên Bitbucket thực tế; nếu không được, dùng ảnh được phép hoặc mô tả bằng văn bản. Sơ đồ có ý nghĩa quan trọng nên có caption và tóm tắt bên ngoài ảnh.

## 7. Bảng, trích dẫn và phần mở rộng Markdown

### 7.1. Bảng

```markdown
| Lệnh | Mục đích |
| --- | --- |
| `git status` | Xem working tree |
| `git fetch origin` | Cập nhật remote-tracking |
| `git push` | Gửi commit/branch lên remote |
```

Trong Markdown thật, các chuỗi giữa `...` ở ví dụ được bao bằng dấu backtick. Bitbucket hỗ trợ extension `tables`; bảng cần dòng phân cách và số cột hợp lý. Với comment ngắn hoặc màn hình nhỏ, bảng quá rộng có thể khó đọc.

### 7.2. Blockquote

```markdown
> **Lưu ý:** Không dùng token cá nhân trong pipeline chung.
```

Dấu `>` có thể dùng trích dẫn hoặc ghi chú. Không lạm dụng vì mọi ghi chú đều nổi bật giống nhau sẽ làm giảm tính ưu tiên.

### 7.3. Horizontal rule

```markdown
Phần hướng dẫn.

---

Phần tham khảo.
```

Dấu `---` ở một dòng riêng tạo đường phân cách trong nhiều renderer. Tuy nhiên, heading có ý nghĩa thường là lựa chọn tốt hơn để chia mục lớn.

### 7.4. Extension và HTML

Tài liệu Bitbucket Cloud về Markdown liệt kê các extension Python-Markdown như `codehilite`, `tables`, `def_list`, `del`, `footnotes`, `headerid`, `sane_lists`, `abbr`, `fenced_code`, `toc` và `wikilinks`. Một số cú pháp mở rộng chỉ hoạt động trong bề mặt hỗ trợ parser tương ứng.

Atlassian nói rõ Markdown của Bitbucket Cloud **không hỗ trợ HTML tùy ý** như thẻ `<table>`. Vì vậy dùng Markdown table thay vì HTML table; không trông đợi `<script>`, `<iframe>` hoặc CSS tùy ý được chấp nhận.

Luôn kiểm tra nội dung **đã render trong đúng nơi sử dụng**, không chỉ xem ở editor local.

## 8. Tham chiếu đối tượng Bitbucket trong bình luận

Bitbucket Cloud nhận diện một số tham chiếu ngữ cảnh khi bạn viết comment hoặc commit message. Tài liệu Atlassian về **Markup comments** mô tả các dạng sau:

| Loại | Ví dụ trong comment | Hành vi mong đợi |
| --- | --- | --- |
| Issue trong repository | `issue #88` | Liên kết đến issue #88 của repository hiện tại |
| Pull request | `pull request #58` | Liên kết đến PR #58 của repository hiện tại |
| Commit hash | `9cc27f2` | Liên kết đến changeset/commit tương ứng |
| Người dùng | `@reviewer-a` | Mention tài khoản được nhận diện |
| Emoji | `:mask:` | Hiện emoji nếu mã được renderer hỗ trợ |

Các reference tới issue, PR và commit **thường mang ngữ cảnh repository hiện tại**; `pull request #58` trong repo A không có nghĩa là PR #58 của repo B. Khi nhắc tới repository khác, dùng URL đầy đủ đã xác minh. Khi cần link Jira, dùng work item key đúng và kết nối hợp lệ hoặc đặt URL Jira rõ ràng.

### Viết mention có mục đích

```text
@reviewer-a Nhờ xem logic retry tại src/payments/retry.ts.
Mình đã thêm test cho HTTP 429 ở commit mới nhất.
```

Mention đúng người có thể giúp họ được thông báo, nhưng không tự biến họ thành reviewer đã Approve. Không tag cả nhóm lớn cho một câu hỏi chỉ liên quan một owner. Dùng gợi ý account của editor để tránh nhắc nhầm người.

### Đối tượng khác với link tự tạo

- Tên file như `src/payments/retry.ts` chỉ là đoạn văn/code inline nếu bạn không tạo link.
- Commit hash được Bitbucket hỗ trợ tự liên kết trong các ngữ cảnh nhất định, nhưng phải là SHA hợp lệ có thể tra cứu.
- Link tới tài liệu bên ngoài nên sử dụng cú pháp Markdown chuẩn và tên link có ý nghĩa.
- Đừng dựa vào cú pháp của công cụ khác (ví dụ link tự động GitHub) mà không thử trong Bitbucket.

**Nguồn:** [Atlassian — Markup comments](https://support.atlassian.com/bitbucket-cloud/docs/markup-comments/).

## 9. Viết README.md cho repository

README là **cửa vào** cho người mới, QA, reviewer và người vận hành. Tài liệu chất lượng không chỉ nói “dự án làm gì” mà phải cho biết cách xác minh ứng dụng chạy đúng trong môi trường phù hợp.

### 9.1. Cấu trúc nên có

1. **Tên và mục đích:** dự án phục vụ ai, chức năng nào.
2. **Điều kiện tiên quyết:** runtime, công cụ và quyền cần thiết.
3. **Cài đặt:** cách lấy source và dependencies.
4. **Chạy local:** tên lệnh và biến môi trường mẫu.
5. **Kiểm thử:** unit/integration/lint/build, điều kiện pass.
6. **Cấu trúc repo:** nơi chứa code và tài liệu liên quan.
7. **Tài liệu bổ sung:** API, architecture, deployment, rollback.
8. **Đóng góp:** branch, PR, code review và merge checks.
9. **Owner/support:** nhóm chịu trách nhiệm và kênh hỗ trợ được phép.

### 9.2. Ví dụ README mẫu

````markdown
# Checkout API

Dịch vụ API xử lý giao dịch thanh toán cho Commerce.
Chỉ sử dụng dữ liệu giả lập khi phát triển tại local.

## Yêu cầu

- Git và quyền truy cập repository.
- Node.js theo phiên bản được dự án hỗ trợ.
- Biến môi trường thử nghiệm từ secret manager được phê duyệt.

## Chạy local

1. Clone repository và cài dependencies.
2. Tạo `.env` từ `.env.example` không chứa secret.
3. Điền giá trị thử nghiệm theo hướng dẫn môi trường.
4. Chạy ứng dụng.

```bash
npm ci
npm run dev
```

## Kiểm thử

```bash
npm test
npm run lint
```

## Tài liệu

- [Cài đặt](docs/setup.md)
- [API contract](docs/api.md)
- [Runbook triển khai](docs/runbooks/deploy.md)

## Đóng góp

Tạo branch theo Jira key, mở PR vào nhánh được quy định,
chạy CI và tuân thủ merge checks.
````

**Chú ý khi chép mẫu:** ví dụ Markdown bao ngoài dùng bốn dấu backtick để chứa được các code block Bash dùng ba dấu backtick bên trong. Đây là nội dung minh họa, không phải lệnh chạy được cho mọi ứng dụng. File `.env.example` chỉ chứa tên biến và giá trị không nhạy cảm; không commit `.env` có secret.

### 9.3. Tạo và chỉnh sửa README trên Bitbucket

Theo [Atlassian — README content](https://support.atlassian.com/bitbucket-cloud/docs/readme-content/):

1. Khi tạo repository, có thể chọn **Include a README?**.
2. Nếu repository chưa có README, trên trang **Source** có thể chọn **Create a README**.
3. Với README đã có, chọn **Edit README** hoặc mở file và dùng editor.
4. Sau khi sửa, lưu/commit và kiểm tra bản render.
5. Với repository có quy định review, nên tạo branch tài liệu, push và mở PR thay vì sửa trực tiếp nhánh bảo vệ.

Bitbucket nhận diện `README.md` là Markdown; các định dạng README khác có thể là reStructuredText, Textile hoặc plain text theo extension. Nếu repository có nhiều tệp README khác định dạng, Bitbucket có quy tắc ưu tiên tên/extension; dùng **một README chính dễ tìm**, các trang khác đặt trong `docs/`.

### 9.4. Link và ảnh trong README

Đặt tài liệu bổ sung ở `docs/` và tài nguyên ảnh ở `docs/assets/` hoặc `images/`. Trong README, dùng link tương đối rồi mở giao diện Bitbucket để kiểm tra trên branch thật.

Không lưu screenshot chứa thông tin tài khoản, token pipeline, địa chỉ hạ tầng nhạy cảm hoặc dữ liệu thanh toán. Khi hình ảnh cần quyền đặc biệt, sử dụng hệ thống nội bộ được phê duyệt và cân nhắc người đọc README có cùng quyền hay không.

## 10. Viết Markdown trong mô tả pull request

Mô tả PR giúp reviewer trả lời: **thay đổi gì, vì sao thay đổi, kiểm thử như thế nào, rủi ro ở đâu và rollback ra sao?**

### 10.1. Mẫu mô tả hiệu quả

```markdown
## Jira / Yêu cầu
- [COM-142: Payment timeout](https://example.atlassian.net/browse/COM-142)

## Thay đổi
- Thêm timeout cho outbound request.
- Giới hạn số lượt retry.
- Bổ sung unit test cho HTTP 429.

## Kiểm thử
- Unit test: PASS trên commit được review.
- Integration test: PASS trên môi trường thử.
- Link pipeline: xem kết quả CI thực tế.

## Rủi ro / Tương thích
- Provider chậm có thể nhận timeout sớm hơn.
- Không thay đổi public API contract.

## Triển khai / Rollback
- Kiểm tra staging trước.
- Dùng runbook rollback đã được duyệt.

## Reviewer cần lưu ý
- Logic retry trong `src/payments/retry.ts`.
- Không đưa payload thanh toán vào log.
```

Các kết quả PASS trong mẫu chỉ mang tính **minh họa**. Author phải thay bằng dữ liệu kiểm chứng từ pipeline/commit thực tế; một dòng “test pass” trong Markdown không phải bằng chứng CI thành công.

### 10.2. Tạo PR với Description

1. Vào repository → **Create → Pull request** hoặc mục **Pull requests**.
2. Kiểm tra **source repository/branch** và **destination branch**.
3. Đặt title có Jira key, ví dụ `COM-142: Add bounded timeout`.
4. Điền Description với các heading, danh sách, link và ảnh phù hợp.
5. Dùng công cụ soạn thảo/preview hoặc xem lại PR sau khi lưu để kiểm tra render.
6. Chọn reviewer, tạo PR; cập nhật Description khi phạm vi/test thay đổi.
7. Theo dõi approvals, unresolved tasks, merge checks và build status **riêng** với Markdown mô tả.

Tài liệu [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) nêu rõ Description là nơi trình bày screenshot, link, hướng dẫn reviewer và ngữ cảnh review; nội dung này cũng có thể xuất hiện trong thông báo gửi người khác.

### 10.3. Các lỗi thường thấy

| Mô tả yếu | Mô tả tốt hơn |
| --- | --- |
| “Fix bug.” | “COM-142: xử lý timeout gateway và thêm unit test HTTP 429.” |
| “Tested.” | Liệt kê lệnh, commit/build, kết quả và giới hạn test |
| “No risk.” | Giải thích rủi ro chính và vì sao mức rủi ro chấp nhận được |
| “Deploy immediately.” | Môi trường, thời điểm, người phê duyệt và rollback |
| “See chat.” | Link ticket/tài liệu bền vững có đủ quyền |

PR đã MERGED chưa đồng nghĩa đã deploy production. Documentation có mục deploy nên tách trạng thái merge, build và phát hành.

## 11. Bình luận code review: rõ vị trí, tác động và hành động

Bitbucket Cloud hỗ trợ comment ở ba cấp: **toàn PR**, **file**, và **dòng/đoạn code**.

### 11.1. Comment có chất lượng

Một mẫu dễ dùng gồm **Vị trí → Vấn đề → Hậu quả → Tiêu chí xử lý**:

```markdown
**Vị trí:** `src/payments/retry.ts`, nhánh xử lý HTTP 429.

**Vấn đề:** Vòng lặp retry chưa có giới hạn tối đa.

**Rủi ro:** Tăng tải lên provider và làm request chờ quá lâu.

**Đề nghị:** Giới hạn 3 lượt thử, dùng backoff phù hợp.

**Kiểm tra:** Bổ sung unit test khi provider tiếp tục trả 429.
```

Tốt hơn bình luận “Sửa chỗ này” vì author hiểu yêu cầu và có thể kiểm chứng.

### 11.2. Chọn đúng cấp bình luận

- **PR-level:** thiết kế tổng thể, câu hỏi về yêu cầu, rủi ro và release.
- **File-level:** cấu trúc file hoặc hành vi trên cả module.
- **Line-level:** logic cụ thể, điều kiện biên, security issue tại một vị trí.

Trong PR Diff, có thể chọn dấu **+** cạnh dòng, chọn một đoạn hoặc sử dụng thao tác comment của file. Khi review nhiều nhận xét, giao diện có thể hỗ trợ **Start review / Finish review** để gom phản hồi rồi gửi cùng lúc. Đọc diff trên commit mới nhất trước khi đánh giá.

### 11.3. Comment khác task

| Loại | Để làm gì? | Có được merge check unresolved tasks đếm? |
| --- | --- | --- |
| Comment | Hỏi, gợi ý, thảo luận | Không phải task riêng |
| Unresolved comment thread | Cuộc hội thoại chưa resolve | Không đồng nghĩa PR task |
| **PR task** | Việc phải sửa/xác nhận, có trạng thái open/resolved | Có, khi check được cấu hình |
| `- [ ]` trong Description | Checklist bằng văn bản Markdown | Không tự tạo task |
| Review approval | Quyết định reviewer | Merge check approvals đánh giá riêng |

Theo [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/), người có quyền phù hợp có thể **Create task** từ comment. Sau khi author sửa mã, người có trách nhiệm phải kiểm tra diff/test rồi **Resolve**. Trả lời “fixed” không tự đồng nghĩa task đã được đóng.

### 11.4. Mention và an toàn thông tin

Dùng `@reviewer-a` để gọi người có chuyên môn, không tag nhiều người khi không cần. Không paste credentials, access token, dữ liệu khách hàng, log chứa cookies hoặc cấu hình production vào comment; nội dung có thể được gửi email và tồn tại trong lịch sử review.

## 12. Tài liệu nhiều trang: docs/ và Wiki

README cung cấp tổng quan; hướng dẫn chi tiết nên đặt nơi dễ tìm và có người chịu trách nhiệm.

### 12.1. Cấu trúc docs/ tham khảo

```text
checkout-api/
├── README.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── docs/
│   ├── index.md
│   ├── setup.md
│   ├── api.md
│   ├── architecture.md
│   ├── runbooks/
│   │   ├── staging-deploy.md
│   │   └── rollback.md
│   └── adr/
│       ├── 0001-timeout-policy.md
│       └── 0002-retry-strategy.md
└── bitbucket-pipelines.yml
```

Các tên trên là **quy ước nhóm**, không phải toàn bộ file bắt buộc để Bitbucket hoạt động.

| Tài liệu | Owner đề xuất | Khi cập nhật |
| --- | --- | --- |
| `README.md` | Repo maintainer | Đổi cách cài đặt, khởi chạy |
| `docs/api.md` | API owner | Thay schema, endpoint, error code |
| `docs/architecture.md` | Tech lead | Thay thành phần, luồng dữ liệu |
| `docs/runbooks/rollback.md` | SRE/release owner | Thay quy trình triển khai, rollback |
| `CONTRIBUTING.md` | Maintainer | Đổi nhánh, PR, merge checks |
| `CHANGELOG.md` | Release owner | Công bố phiên bản hoặc thay đổi người dùng |
| `docs/adr/*.md` | Người quyết định kỹ thuật | Có quyết định kiến trúc mới |

### 12.2. Repository Wiki

Bitbucket Cloud có tính năng **Wiki** dành cho tài liệu nhiều trang khi repository đã bật Wiki.

Theo [Atlassian — Create or edit a wiki page](https://support.atlassian.com/bitbucket-cloud/docs/create-or-edit-a-wiki-page/):

1. Vào repository → **Wiki** trong sidebar.
2. Nếu không thấy Wiki, nhờ quản trị viên kiểm tra khả năng bật và quyền.
3. Chọn **Create page** để tạo trang.
4. Chọn trang → **Edit** để cập nhật.
5. Điền **Message** mô tả thay đổi rồi **Save**; message được lưu trong lịch sử chỉnh sửa trang.

Wiki có cơ chế lưu phiên bản và quyền riêng; nó **không phải** thư mục `docs/` của repository ứng dụng. Khi tài liệu thay đổi cùng code và cần qua PR, ưu tiên `docs/`; khi cần trang kiến thức chung nhiều mục và Wiki được quản trị phù hợp, cân nhắc Wiki.

### 12.3. Chọn cách lưu theo vòng đời

| Tiêu chí | `docs/*.md` | Wiki |
| --- | --- | --- |
| Đồng bộ cùng phiên bản code | Thuận lợi | Cần kiểm tra áp dụng theo version |
| Review qua PR/merge checks của code repo | Có thể dùng trực tiếp | Có luồng cập nhật riêng |
| Hướng dẫn release/rollback cần kiểm soát | Nên có bản theo commit/tag | Có thể liên kết bổ sung |
| Tri thức chung không gắn một release | Dùng được | Có thể phù hợp |
| Quyền truy cập | Theo repo/project permissions | Kiểm tra Wiki permissions |

## 13. Chuẩn hóa mô tả PR bằng mẫu

Để mọi PR có thông tin mục đích, test và rollback nhất quán, repository admin có thể thiết lập **Default pull request description** hoặc dùng template Markdown được lưu trong repository.

### 13.1. Default description tại Repository settings

Mở **Repository settings → Default description** (tên mục có thể khác theo giao diện). Tạo nội dung mặc định:

```markdown
## Jira / Mục tiêu
- Work item:
- Vấn đề cần giải quyết:

## Thay đổi
-

## Kiểm thử
- Unit:
- Integration:
- Build ở commit mới nhất:

## Rủi ro / Rollback
- Rủi ro:
- Điều kiện rollback:

## Reviewer cần lưu ý
-
```

Atlassian tài liệu hóa biến đặc biệt `{{commit_messages}}` trong default description để tạo danh sách các commit message của PR khi tạo. Đây là **placeholder thuộc tính năng Bitbucket**, **không** phải cú pháp Markdown chung để dùng trong README hoặc comment.

### 13.2. Template lưu trong Git

Bitbucket Cloud có hướng dẫn tạo file:

```text
.bitbucket/pull_request_template.md
```

Bên trong file là nội dung Markdown, ví dụ:

```markdown
## What
- Thay đổi:

## Why
- Jira key:
- Lý do:

## How to verify
- Unit/integration test:
- Link build:

## Risk / Rollback
- Rủi ro:
- Phương án rollback:
```

Commit thay đổi qua pull request để mọi người review. **Phân biệt cơ chế chọn nhánh:** theo tài liệu Atlassian, template `.bitbucket/pull_request_template.md` là **branch-dependent** và ưu tiên phiên bản từ **source branch** của PR khi có; nếu source không có template thì hành vi fallback phụ thuộc cấu hình còn lại. **Đây không phải CODEOWNERS**: CODEOWNERS của Bitbucket Cloud được đọc từ nhánh đích.

Nếu repo vừa thêm template vào `main`, một branch feature tách ra trước đó có thể chưa có template. Cập nhật branch theo quy trình rồi tạo PR thử; không nên đoán rằng giao diện luôn chọn bản template mới trên `main`.

### 13.3. Template giúp nhắc, không xác minh thay tác giả

- Một ô đã có chữ “PASS” chỉ là văn bản cho tới khi CI được kiểm tra.
- Một danh sách `- [ ]` không tự tạo PR task.
- Một link Jira không chứng minh acceptance criteria đã hoàn thành.
- Một mục “Rollback” trống là rủi ro cần bổ sung, không phải formal approval.
- Reviewer và merge checks vẫn phải kiểm tra trạng thái thực tế.

Nguồn: [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) và [Pull Request templates in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/pull-request-templates-in-bitbucket-cloud/).

## 14. Bảo trì tài liệu như mã nguồn và giữ an toàn

### 14.1. Viết cho người khác có thể làm theo

Mỗi hướng dẫn nên trả lời:

1. Ai là người dùng tài liệu: developer, reviewer, QA, SRE hay admin?
2. Cần công cụ, quyền hoặc dữ liệu thử nghiệm nào?
3. Bước thực hiện chính xác là gì?
4. Kết quả đúng được nhận diện bằng cách nào?
5. Nếu xảy ra lỗi, nơi chẩn đoán và owner là ai?
6. Tài liệu áp dụng cho phiên bản code/môi trường nào?

Câu “Chạy như bình thường” không giúp người mới. Cần nêu lệnh, phiên bản hỗ trợ, ví dụ đầu ra khi cần và giới hạn môi trường.

### 14.2. Quy trình thay đổi tài liệu

```mermaid
flowchart TD
    A["Thay đổi API / CI / config"] --> B["Cập nhật README/docs"]
    B --> C["Xem diff, test lệnh/link, kiểm tra secrets"]
    C --> D["PR có mô tả và người review phù hợp"]
    D --> E["Check Markdown / review kỹ thuật"]
    E --> F["Merge theo branch policy"]
    F --> G["Duy trì cùng release"]
```

Một thay đổi `bitbucket-pipelines.yml` hoặc runner nên cập nhật hướng dẫn CI tương ứng. Thay đổi public API nên cập nhật `docs/api.md` và ví dụ request/response. Một runbook rollback sai có thể gây hậu quả nghiêm trọng không kém một thay đổi code sai.

### 14.3. Bảo mật

**Không** đặt những dữ liệu sau trong Markdown, PR comment, ảnh hoặc template:

- Private SSH key, access token, API key, app passwords, cookies, mật khẩu.
- Nội dung file `.env` thật; dùng `.env.example` có placeholder không nhạy cảm.
- Dữ liệu thanh toán, PII, thông tin khách hàng chưa được phép chia sẻ.
- IP/đường dẫn hạ tầng bí mật hoặc chi tiết production vượt phạm vi quyền.
- Log chứa Authorization header và dữ liệu phiên đăng nhập.

Với code example, dùng `<TOKEN_PLACEHOLDER>` hoặc tên biến môi trường mô phỏng. **Không đặt token trong URL** vì URL có thể xuất hiện trong history, screenshot và logs. Nếu secret đã bị commit hoặc gửi trong PR, cần **thu hồi/rotate credential** và xử lý theo quy trình bảo mật; xóa một dòng khỏi bản Markdown mới **không xóa lịch sử Git, thông báo email hoặc bản sao đã được tạo**.

### 14.4. Khả năng truy cập và độ bền

- Headings theo thứ tự H1/H2/H3, không nhảy cấp tùy tiện.
- Link text nói rõ nơi đến, tránh “click here”.
- Hình ảnh có alt text, bảng có số cột vừa phải.
- Đừng chỉ dùng màu hoặc emoji để đánh dấu bước nguy hiểm.
- Dùng code block cho lệnh để đọc/copy, mô tả điều kiện trước lệnh.
- Ưu tiên tài liệu chuẩn ngay trong repository; ảnh và link ngoài có thể mất.
- Ghi người chịu trách nhiệm rà soát tài liệu quan trọng và phiên bản áp dụng.
- Với file `README.md` public, lưu ý toàn bộ lịch sử commit và ảnh có thể được người ngoài xem.

## 15. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| README chỉ hiển thị text thô | Sai extension hoặc cú pháp heading | Dùng `README.md` và `# Tiêu đề`; mở lại Source |
| Có hai README được nhận diện khác nhau | Nhiều tên/extension, Bitbucket có quy tắc ưu tiên | Dùng một README chính, chuyển trang phụ vào docs |
| Link file bị 404 | Sai đường dẫn tương đối hoặc file chưa push | Kiểm tra branch, vị trí file và URL render |
| Ảnh không hiện | Sai đường dẫn, chưa commit hoặc URL ảnh cần quyền | Kiểm tra tên file/chữ hoa-thường và quyền |
| Code block bị vỡ | Thiếu fence đóng hoặc lồng fence sai | Dùng ba dấu backtick cân đối, fence ngoài dài hơn nếu cần |
| Không có màu syntax | Thiếu tên ngôn ngữ hoặc renderer không hỗ trợ | Dùng `bash`/`yaml`/`json` sau fence mở và kiểm tra UI |
| Bảng không render | Thiếu dòng `| --- |` hoặc sai số cột | Chuẩn hóa hàng tiêu đề/dòng phân cách |
| HTML table không hiển thị | Bitbucket Markdown không hỗ trợ arbitrary HTML | Dùng bảng Markdown |
| Checklist `- [ ]` không click được | Không phải interactive task hoặc extension không hỗ trợ | Dùng PR task nếu cần trạng thái bắt buộc |
| Comment “Fixed” nhưng còn task | Chưa Resolve task thật | Xác minh diff và resolve từ giao diện PR |
| Mention không đúng người | Username/email sai hoặc không chọn từ gợi ý | Chọn account đúng, xác minh quyền repo |
| Link `pull request #58` sai repo | Tham chiếu ngắn chỉ có ngữ cảnh repository hiện tại | Dùng link tuyệt đối của repo/PR đích |
| Link Jira không hoạt động | Chưa kết nối Jira hoặc sai site/key | Dùng link Jira đầy đủ, kiểm tra quyền |
| Default PR description không khớp dự đoán | Template trong source branch được ưu tiên | Xem `.bitbucket/pull_request_template.md` ở source |
| README đã sửa local nhưng không xuất hiện | Chưa commit/push hoặc xem sai branch | Kiểm tra `git status`, push và branch đang chọn |
| Wiki không có trong sidebar | Wiki chưa bật hoặc không đủ quyền | Hỏi repository admin và kiểm tra settings |
| PR có mô tả “Build PASS” nhưng check đỏ | Văn bản không phản ánh build status commit cuối | Mở Pipelines/Builds và sửa CI |
| Copy Markdown từ nền tảng khác sai | Parser/extensions khác nhau | Dùng tính năng được Atlassian tài liệu hóa, test trong UI |
| Ảnh/lệnh chứa secret | Chưa redacted hoặc copy log thật | Ngừng chia sẻ, rotate secret, báo bộ phận bảo mật |

**Cách debug hiệu quả:** đọc raw Markdown, kiểm tra cú pháp/path, sau đó xem bản render tại **đúng bề mặt** (Source README, PR Description, comment hoặc Wiki). Không chỉ dựa vào preview của editor local.

## 16. Tình huống thực tế: tài liệu hóa COM-142

Nhóm Commerce triển khai thay đổi timeout/retry cho `checkout-api`. Trước đây README chỉ nói “Run npm start” và PR description ghi “Fix payment issue”. Reviewer không biết cần kiểm thử gì, còn QA và SRE không thấy đường rollback.

### 16.1. Kế hoạch cập nhật

| Vị trí | Nội dung cần thêm | Lợi ích |
| --- | --- | --- |
| `README.md` | Yêu cầu môi trường, cách chạy, link tới docs | Onboarding rõ ràng |
| `docs/setup.md` | Cấu hình thử nghiệm, lệnh test | Có thể tái hiện |
| `docs/api.md` | Timeout, lỗi 429/504, response contract | QA và reviewer đối chiếu |
| `docs/runbooks/rollback.md` | Điều kiện rollback, owner, kiểm tra hậu triển khai | SRE có runbook |
| PR Description | Ticket, phạm vi, test, rủi ro, rollback | Review đủ ngữ cảnh |
| PR Comment | Yêu cầu sửa đúng dòng retry | Author hiểu hành động |
| PR Task | “Thêm unit test HTTP 429” | Theo dõi đến resolved |

### 16.2. Tạo branch tài liệu

```bash
git fetch origin
git switch main
git pull --ff-only origin main

git switch -c docs/COM-142-payment-timeout

# Sửa README.md và những tài liệu được giao
git status
git diff --check
git add README.md docs/api.md docs/runbooks/rollback.md
git diff --cached
git commit -m "COM-142: document payment timeout and rollback"
git push -u origin docs/COM-142-payment-timeout
```

Chỉ dùng các đường dẫn trên khi file đã có/đã được tạo trong repository **thực hành**. Thay tên branch và remote theo repository thật. `git diff --check` giúp phát hiện lỗi whitespace cơ bản, **không** chứng minh link, CI hoặc nội dung kỹ thuật đã đúng.

### 16.3. PR Description minh họa

```markdown
## Jira
[COM-142 – Payment timeout](https://example.atlassian.net/browse/COM-142)

## What
- Giới hạn thời gian chờ provider.
- Thêm test cho retry HTTP 429.
- Cập nhật README và rollback runbook.

## How to verify
- Unit test: kiểm tra kết quả thật.
- Integration test: kiểm tra kết quả thật.
- Bitbucket Pipelines: link build cho commit hiện tại.

## Risk / Rollback
- Provider chậm có thể bị timeout sớm hơn.
- Rollback theo runbook đã được duyệt.

## Reviewer cần lưu ý
- Logic retry ở `src/payments/retry.ts`.
- Không log payload thanh toán.
```

Cần thay link demo bằng Jira thật; xem Markdown render, nhờ reviewer chuyên môn kiểm tra, tạo task cho yêu cầu bắt buộc và chỉ merge sau khi các merge checks theo chính sách đạt.

### 16.4. Kết quả mong đợi

Người mới đọc README hiểu cách chạy thử; reviewer biết phạm vi và test; QA có contract để nghiệm thu; SRE có runbook theo phiên bản. Jira và Bitbucket liên kết PR với yêu cầu, nhưng bản mô tả “test pass” không thay thế trạng thái pipeline thật.

## 17. Bài thực hành tổng hợp

**Môi trường:** repository Bitbucket Cloud thử nghiệm có quyền phù hợp; không sửa tài liệu production hoặc Wiki chứa dữ liệu nhạy cảm nếu chưa được phép.

### 17.1. Nhiệm vụ

1. Tạo branch `docs/TRAIN-301-markdown` từ nhánh nền được phép.
2. Tạo `README.md` với H1, ít nhất ba H2, đoạn văn, danh sách và inline code.
3. Viết `docs/setup.md` có lệnh Bash, bảng hai cột và link về `README.md`.
4. Thêm một ảnh không chứa thông tin nhạy cảm vào `docs/assets/` và chèn vào README với alt text có nghĩa.
5. Push branch và kiểm tra bản README, docs được render trong **Source** của Bitbucket.
6. Tạo PR với Description dạng Markdown: Jira link giả định, mục đích, test, rủi ro, rollback và người review.
7. Thêm comment vào diff file `README.md` với đề nghị cụ thể; dùng `@mention` đúng account lab khi phù hợp.
8. Tạo một **PR task** từ comment, sửa file, push commit và resolve sau khi kiểm tra.
9. Đối chiếu `- [ ]` trong Description với PR task thật để giải thích vì sao chúng khác nhau.
10. Nếu Wiki được bật, thử viết một trang lab và so sánh vòng đời với `docs/setup.md`.
11. Nếu admin lab cho phép, thử default PR description hoặc template `.bitbucket/pull_request_template.md` bằng một PR mới.
12. Kiểm tra link, ảnh, code block, bảng, quyền xem và secrets trước khi kết thúc.

### 17.2. Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng |
| --- | --- |
| Cấu trúc Markdown | Heading phân cấp, danh sách, code block và bảng đúng |
| Điều hướng | Link README ↔ docs hoạt động |
| Hình ảnh | Ảnh tải được, alt text có ý nghĩa |
| PR Description | Có mục tiêu, bằng chứng test, rủi ro, rollback |
| Bình luận review | Gắn đúng vị trí, nêu lỗi và tiêu chí xử lý |
| PR task | Open rồi resolved sau xác minh |
| Tính an toàn | Không có token, secret hoặc dữ liệu khách hàng |
| Kiểm chứng UI | Có bản render trên Bitbucket, không chỉ local editor |
| Lịch sử | Có branch, commit, PR và review phù hợp |

### 17.3. Câu hỏi tự kiểm tra

1. Vì sao metadata description của repository không thay thế README?
2. Với tài liệu gắn chặt một release, nên ưu tiên `docs/` trong Git hay Wiki? Vì sao?
3. Viết link Markdown và link ảnh khác nhau ở điểm nào?
4. Vì sao đường dẫn tương đối trong README có thể hỏng nếu dán nguyên vào PR comment?
5. Khi nào dùng inline code, khi nào dùng fenced code block?
6. Bảng Markdown cần dòng phân cách nào?
7. Vì sao không nên dùng thẻ HTML `<table>` trong Markdown Bitbucket Cloud?
8. Dòng `- [ ]` trong PR Description có tạo unresolved PR task thật không?
9. Reviewer tạo task từ comment và đóng task theo thứ tự nào?
10. `pull request #58` trong repo A có tự trỏ tới PR #58 trong repo B không?
11. Tại sao một `@mention` không đồng nghĩa reviewer đã Approve?
12. Vị trí chuẩn của template mô tả PR là gì?
13. Template PR và CODEOWNERS khác nhau ở việc chọn source/destination branch thế nào?
14. Vì sao `{{commit_messages}}` không hoạt động như một lệnh Markdown chung?
15. Cần xử lý gì nếu một screenshot đã công khai token?
16. Khi API timeout thay đổi, cần cập nhật những tài liệu nào cùng PR?
17. Vì sao Markdown ghi “CI pass” không thay cho build status trên commit cuối?
18. Tại sao cần xem bản render **trong đúng nơi sử dụng** trước khi kết thúc?

## 18. Tài liệu tham khảo chính thức

- [Atlassian — README content](https://support.atlassian.com/bitbucket-cloud/docs/readme-content/): tạo/chỉnh sửa README, extension Python-Markdown, bảng, fenced code và giới hạn HTML.
- [Atlassian — Markup comments](https://support.atlassian.com/bitbucket-cloud/docs/markup-comments/): Markdown trong comment, issue/PR references, commit SHA, mention, emoji.
- [Atlassian — Add, edit, and commit to source files](https://support.atlassian.com/bitbucket-cloud/docs/add-edit-and-commit-to-source-files/): sửa source file từ giao diện hoặc Git, commit tài liệu.
- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/): source/destination, title, description và reviewer.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): Default description, biến `{{commit_messages}}` và cài đặt PR.
- [Atlassian — Pull Request templates in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/pull-request-templates-in-bitbucket-cloud/): `.bitbucket/pull_request_template.md`, Markdown và ưu tiên source branch.
- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/): comment theo PR/file/dòng, toolbar, Create task và Resolve.
- [Atlassian — Create or edit a wiki page](https://support.atlassian.com/bitbucket-cloud/docs/create-or-edit-a-wiki-page/): tạo trang Wiki, edit, lưu message và lịch sử.
- [Atlassian — Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/): metadata mô tả project và phạm vi hiển thị.
- [Atlassian — Create a repository](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository/): tạo repo, quyền private/public và tùy chọn README.
- [Git — git-diff](https://git-scm.com/docs/git-diff): kiểm tra thay đổi trước commit.
- [Git — git-status](https://git-scm.com/docs/git-status): kiểm tra file mới, staged và chưa commit.

> **Ghi nhớ:** Markdown trong Bitbucket nên giúp người khác **đọc hiểu, thực hành, review và truy vết**. Dùng README/docs cho kiến thức theo phiên bản, PR Description cho ngữ cảnh thay đổi, comment và **PR task thật** cho công việc review, Wiki cho tài liệu nhiều trang khi phù hợp. Luôn xem bản render ở đúng bề mặt và không để lộ bí mật trong tài liệu, comment, screenshot hoặc lịch sử Git.
