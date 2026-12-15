# Luồng công việc từ yêu cầu thay đổi đến pull request và triển khai

> **Mô-đun:** COLLABORATION_BITBUCKET — tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; kết hợp merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi và phát hành theo nhóm.  
> **Phạm vi ví dụ:** Bitbucket Cloud, một dịch vụ ứng dụng có nhánh chính `main` và môi trường `staging`/`production`. Tên màn hình, tính năng và giới hạn có thể khác giữa Bitbucket Cloud và Bitbucket Data Center hoặc giữa các gói dịch vụ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Mô tả chuỗi hoạt động từ yêu cầu nghiệp vụ đến thay đổi Git được triển khai và kiểm chứng.
2. Phân biệt vai trò của workspace, repository, branch, pull request (PR), merge check, pipeline và môi trường triển khai.
3. Thực hành tạo nhánh theo yêu cầu, commit, push, mở PR, xử lý review và hợp nhất an toàn.
4. Thiết kế cổng kiểm soát tự động và thủ công trước khi đưa phiên bản lên production.
5. Xác định đầu ra, người chịu trách nhiệm, cách truy vết và phương án phục hồi khi phát hành gặp lỗi.

## 1. Toàn cảnh một thay đổi được kiểm soát

Một yêu cầu như “API trả thông báo rõ ràng khi dịch vụ thanh toán hết thời gian chờ” chỉ hoàn tất khi mã nguồn được kiểm tra, đưa vào nhánh tích hợp, triển khai và hành vi thực tế được xác nhận. Commit thành công không đồng nghĩa với phát hành thành công.

Trong Bitbucket, quy trình điển hình gồm:

```mermaid
flowchart TD
    A["Yêu cầu thay đổi / ticket"] --> B["Làm rõ tiêu chí chấp nhận và rủi ro"]
    B --> C["Tạo branch từ main"]
    C --> D["Sửa mã, kiểm thử cục bộ, commit"]
    D --> E["Push branch, mở pull request"]
    E --> F["Pipelines kiểm tra PR"]
    E --> G["Đồng đội code review"]
    F --> H{"CI đạt, review đạt, merge checks đạt?"}
    G --> H
    H -- "Chưa" --> I["Sửa lỗi / giải quyết nhận xét"]
    I --> D
    H -- "Đạt" --> J["Merge vào main"]
    J --> K["Pipeline trên main: build, test, tạo artifact"]
    K --> L["Triển khai staging, chạy smoke test"]
    L --> M{"Được phê duyệt phát hành?"}
    M -- "Không" --> N["Chặn phát hành và xử lý"]
    M -- "Có" --> O["Triển khai production"]
    O --> P["Theo dõi, kiểm chứng, đóng ticket"]
    P --> Q{"Có sự cố?"}
    Q -- "Có" --> R["Rollback / khắc phục và báo cáo"]
    Q -- "Không" --> S["Hoàn thành"]
```

Ở mỗi điểm chuyển trạng thái cần có **bằng chứng**: ticket có tiêu chí chấp nhận, commit gắn mã ticket, PR có người review, pipeline có kết quả, môi trường có lịch sử triển khai và release có kết quả giám sát.

| Giai đoạn | Người/nhóm phụ trách | Đầu ra cần có | Điều kiện để đi tiếp |
| --- | --- | --- | --- |
| Tiếp nhận | Product owner, người yêu cầu | Ticket, mức ưu tiên, tiêu chí chấp nhận | Phạm vi rõ, có người nhận |
| Thực hiện | Developer | Branch, commit, test cục bộ | Thay đổi đúng yêu cầu, không lộ bí mật |
| Review | Developer, reviewer | PR, thảo luận, approvals, CI status | Không còn blocker, đạt chính sách merge |
| Tích hợp | Người có quyền merge | Commit trên `main` | Nhánh đích bảo vệ, CI phù hợp |
| Triển khai | Pipeline, release owner | Artifact, deployment record | Kiểm tra staging và quyền production đạt |
| Xác nhận | QA, vận hành, người yêu cầu | Smoke test, log/metrics, ticket cập nhật | Chức năng đúng, có phương án phục hồi |

### Các thành phần Bitbucket nằm ở đâu?

- **Workspace** là không gian làm việc và quản lý thành viên, nhóm, nguồn lực.
- **Project** gom các repository có liên quan, có thể dùng để quản lý quyền theo nhóm.
- **Repository Git** chứa mã nguồn, lịch sử commit, nhánh, PR và cấu hình Pipelines.
- **Branch** tách công việc đang phát triển khỏi nhánh đã tích hợp.
- **Pull request** là nơi so sánh mã giữa nhánh nguồn và nhánh đích, trao đổi, yêu cầu sửa và quyết định merge.
- **Branch restrictions/merge checks** điều chỉnh ai được push/merge và điều kiện để merge.
- **Bitbucket Pipelines** tự động chạy build/test, tạo gói và triển khai theo cấu hình trong `bitbucket-pipelines.yml`.
- **Deployment environment** gắn bước triển khai với môi trường, biến cấu hình và lịch sử triển khai.
- **Webhook** gửi sự kiện từ Bitbucket sang hệ thống khác; **runner** thực thi job Pipelines trên hạ tầng do nhóm quản lý khi cần.

## 2. Chuẩn bị một repository cho làm việc nhóm

Giả sử nhóm sở hữu repository `checkout-api` trong workspace `acme-dev`. Nhánh `main` chứa mã đã được tích hợp; mỗi thay đổi được phát triển trên một nhánh ngắn hạn như `feature/BIT-142-timeout-response` hoặc `fix/BIT-142-timeout-response`. Có thể dùng mô hình khác, nhưng các ví dụ phía dưới theo mô hình này.

Trước khi bắt đầu, người quản trị và nhóm nên thống nhất:

1. **Quyền truy cập:** cấp quyền theo nhóm và nguyên tắc tối thiểu. Người chỉ đọc không cần quyền Write; không chia sẻ tài khoản hoặc khóa xác thực.
2. **Nhánh bảo vệ:** hạn chế push trực tiếp vào `main`, giới hạn người được merge và yêu cầu thay đổi phải đi qua PR.
3. **Người review:** đặt default reviewers hoặc quy tắc sở hữu mã nếu phù hợp; người review phải có đủ ngữ cảnh và thời gian đánh giá.
4. **Merge checks:** ví dụ tối thiểu một hoặc hai phê duyệt, không còn task mở, build thành công trên commit mới nhất. **Lưu ý:** việc *chặn* merge khi chưa đạt một số merge checks phụ thuộc gói/tùy chọn Bitbucket Cloud; có cấu hình chỉ hiển thị cảnh báo. Quản trị viên phải kiểm tra chế độ thực thi thực tế.
5. **CI/CD và môi trường:** kích hoạt Pipelines, cấu hình `staging`/`production`, quyền deploy và nơi lưu bí mật. Bảo vệ môi trường production riêng với quyền merge.

Cấu hình branch restrictions/merge checks thường nằm trong phần thiết lập repository hoặc project. Quyền Write vào repository **không tự động** đồng nghĩa với quyền triển khai production.

### Quy ước nhánh và commit

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Ticket | `BIT-142` | Mã truy vết yêu cầu/thảo luận |
| Nhánh | `fix/BIT-142-timeout-response` | Loại và mục đích thay đổi |
| Commit | `fix(api): return 504 on upstream timeout (BIT-142)` | Mô tả một thay đổi có thể kiểm tra |
| PR | `BIT-142: Xử lý timeout của cổng thanh toán` | Đề nghị tích hợp mã |
| Nhánh đích | `main` | Nơi tổng hợp thay đổi đã duyệt |
| Artifact | `checkout-api:<commit-sha>` | Bản build có thể định danh và tái triển khai |

Không cần áp dụng đúng một kiểu tên. Điều cần giữ là liên kết nhất quán giữa **yêu cầu → mã → PR → bản phát hành**.

## 3. Bước 1 — Tiếp nhận và làm rõ yêu cầu

Tình huống xuyên suốt bài học:

> **BIT-142 — Xử lý khi cổng thanh toán không phản hồi:** Hiện tại, khi dịch vụ thanh toán vượt quá thời gian chờ, API trả lỗi 500 chung chung. Nhóm cần trả mã HTTP 504 phù hợp, ghi `requestId` để truy vết và tránh ghi token thanh toán vào log.

Một ticket có thể được quản lý trên Jira hoặc công cụ theo dõi công việc khác; Bitbucket cung cấp PR và lịch sử Git để liên kết quá trình thực hiện. Mã ticket dùng trong ví dụ chỉ mang tính minh họa.

**Thông tin tối thiểu của ticket:**

- **Vấn đề và tác động:** người dùng khó phân biệt lỗi tạm thời với lỗi hệ thống; vận hành khó tìm log.
- **Tiêu chí chấp nhận:** khi dependency timeout, endpoint trả 504 và mã lỗi chuẩn; log có `requestId` nhưng không có token; tình huống thành công vẫn hoạt động.
- **Phạm vi:** thay đổi handler và test; không sửa giao diện hoặc hợp đồng thanh toán khác.
- **Rủi ro:** xử lý sai nhóm lỗi có thể che giấu lỗi nội bộ; thao tác thanh toán có thể cần biện pháp chống thực hiện lại.
- **Cách xác minh:** unit test, integration test mô phỏng timeout, smoke test trên staging.
- **Hướng quay lại:** có bản artifact trước đó, biết cách redeploy; thay đổi cơ sở dữ liệu (nếu có) phải tương thích khi rollback.

Trước khi viết code, developer nên hỏi “Khi nào yêu cầu được coi là hoàn tất?”, “Ai xác nhận tiêu chí?”, “Có tác động đến API client, dữ liệu hoặc bảo mật không?”. Nếu câu trả lời chưa rõ, cập nhật ticket trước khi viết phần phức tạp.

## 4. Bước 2 — Tạo branch từ nhánh chuẩn

Những lệnh sau giả định người học đã clone repository, Git được cấu hình và có quyền push lên repository.

```bash
# Đồng bộ thông tin từ remote và bảo đảm main đang ở trạng thái mới nhất
git fetch origin
git switch main
git pull --ff-only origin main

# Tạo nhánh riêng cho BIT-142
git switch -c fix/BIT-142-timeout-response

# Xác nhận nhánh và điểm bắt đầu
git branch --show-current
git status
```

Ý nghĩa: `git fetch` lấy thông tin mới; `git pull --ff-only` tránh tự tạo merge commit bất ngờ trên nhánh `main` ở máy cá nhân; `git switch -c` tạo và chuyển sang branch làm việc. Nếu working tree có thay đổi chưa lưu, cần xử lý đúng những thay đổi đó trước khi chuyển nhánh; không dùng lệnh phá hủy nội dung chỉ để tiếp tục ví dụ.

**Không làm việc trực tiếp trên `main`:** khi mọi tính năng đều commit lên nhánh chung, việc cô lập thay đổi, review hoặc rollback trở nên khó hơn.

## 5. Bước 3 — Thay đổi nhỏ, kiểm thử cục bộ và commit

Developer cập nhật xử lý timeout, thêm test âm tính/dương tính và kiểm tra diff. Với dự án Node.js, lệnh tham khảo có thể là:

```bash
# Phụ thuộc vào các script thực tế trong package.json
npm ci
npm run lint
npm test

# Kiểm tra các file bị thay đổi và lỗi khoảng trắng
git status
git diff --check
git diff

# Chỉ thêm những phần thực sự thuộc BIT-142
git add -p
git commit -m "fix(api): return 504 on upstream timeout (BIT-142)"
git push -u origin fix/BIT-142-timeout-response
```

`npm ci` dùng lockfile hiện có và phù hợp cho cài đặt lặp lại trong CI. Các lệnh `lint`/`test` chỉ chạy khi repository có các script tương ứng; với ngôn ngữ khác, thay bằng công cụ của dự án.

**Chất lượng commit:** nên tách riêng thay đổi hành vi, test và cấu hình nếu điều đó giúp reviewer hiểu; không đưa file tạm, secret, log chứa dữ liệu thật hoặc mã không liên quan vào commit. Nếu phải sửa nhiều lần, có thể bổ sung commit; nhóm có thể squash khi merge theo chính sách đã chọn.

Khi có thay đổi mới trên `main` trong lúc đang làm, đồng bộ nhánh làm việc:

```bash
git fetch origin
git switch fix/BIT-142-timeout-response
git merge origin/main

# Giải quyết conflict (nếu có), chạy lại test, rồi push
git push
```

Đây là cách cập nhật bằng merge. `rebase` cũng hợp lệ nếu nhóm thống nhất giữ lịch sử tuyến tính, nhưng nó viết lại commit trên nhánh và có thể cần `git push --force-with-lease`; không tự ý viết lại lịch sử một nhánh đang được nhiều người cùng sửa.

## 6. Bước 4 — Tạo pull request có đủ ngữ cảnh

Trong giao diện Bitbucket, mở repository, chọn **Create → Pull request** (tùy bố cục giao diện), rồi xác nhận:

- **Source:** `fix/BIT-142-timeout-response`.
- **Destination:** `main`.
- **Title:** `BIT-142: Xử lý timeout khi gọi cổng thanh toán`.
- **Reviewers:** ít nhất một người hiểu hợp đồng API và, khi phù hợp, người phụ trách bảo mật/vận hành.
- **Diff/commits:** chỉ chứa thay đổi thuộc ticket.

Một mô tả PR tốt trả lời “vì sao thay đổi?”, “thay đổi những gì?”, “đã kiểm tra thế nào?” và “nếu lỗi thì xử lý ra sao?”. Có thể dùng mẫu:

```markdown
## Bối cảnh
BIT-142: API đang trả HTTP 500 khi payment gateway timeout.

## Thay đổi
- Phân loại timeout của dịch vụ ngoài và trả HTTP 504.
- Gắn requestId vào log, loại bỏ token nhạy cảm.
- Bổ sung unit/integration test cho timeout và happy path.

## Kiểm chứng
- [x] Lint, unit test trên máy phát triển
- [x] Integration test giả lập upstream timeout
- [ ] CI trên PR đã chạy thành công
- [ ] QA xác nhận trên staging (sau merge)

## Rủi ro và rollback
Thay đổi mã xử lý HTTP, không đổi schema.
Nếu có hồi quy: redeploy artifact ổn định trước đó.
```

Hộp kiểm về CI trong mô tả chỉ là thông tin do tác giả cập nhật; **trạng thái pipeline của Bitbucket** mới là nguồn kiểm chứng kết quả chạy CI. Link ticket, kết quả test, ảnh/chỉ số hoặc ví dụ request–response nên thêm khi giúp reviewer kiểm tra nhanh.

### Review như thế nào?

Reviewer đọc diff theo hành vi và rủi ro, không chỉ so cú pháp. Với BIT-142, câu hỏi quan trọng gồm: mã 504 có bị trả cho mọi lỗi không; test timeout có ổn định không; request có thể bị xử lý hai lần không; log có lộ thông tin thanh toán không; client có cần thay đổi hợp đồng API không?

Một vòng review thực tế:

1. Reviewer để comment hoặc task cụ thể trên dòng code và có thể yêu cầu thay đổi.
2. Tác giả trả lời bằng giải thích, sửa code hoặc bổ sung test, rồi push commit mới vào branch.
3. Pipeline chạy lại theo trigger tương ứng; reviewer kiểm tra **phiên bản commit mới nhất** trước khi approve.
4. Task tồn đọng được giải quyết; approvals và các merge checks phải đáp ứng chính sách repository.

Không dùng approval như thao tác hình thức. Với logic thanh toán, auth, cơ sở dữ liệu hay hạ tầng, có thể cần thêm người chịu trách nhiệm miền kiến thức tương ứng.

## 7. Bước 5 — Dùng Bitbucket Pipelines làm cổng kỹ thuật

Cấu hình Pipelines đặt tại gốc repository trong file `bitbucket-pipelines.yml`. Ví dụ dưới đây giả định ứng dụng Node.js có `package-lock.json`, scripts `lint`/`test`/`build`, tạo thư mục `dist/`, và repository đã có `scripts/deploy.sh` triển khai từ bản build. **Đây là mẫu cần điều chỉnh theo dự án, không phải pipeline có thể chạy nguyên xi trên mọi repository.**

```yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Kiểm tra pull request
          caches:
            - node
          script:
            - npm ci
            - npm run lint
            - npm test
            - npm run build

  branches:
    main:
      - step:
          name: Build và kiểm thử main
          caches:
            - node
          script:
            - npm ci
            - npm run lint
            - npm test
            - npm run build
          artifacts:
            - dist/**
      - step:
          name: Triển khai staging
          deployment: staging
          script:
            - sh scripts/deploy.sh staging dist
      - step:
          name: Triển khai production
          deployment: production
          trigger: manual
          script:
            - sh scripts/deploy.sh production dist
```

**Cách đọc cấu hình:**

- `pull-requests: '**'` chạy bước xác minh khi PR phù hợp được tạo/cập nhật. Pipeline PR có thể chạy **đồng thời** với pipeline theo nhánh nếu quy tắc trùng nhau; tránh lãng phí bằng cách xem lại các trigger.
- `branches: main` định nghĩa chuỗi công việc khi có commit mới trên `main`, thông thường sau merge.
- `npm ci`, lint, test và build giúp phát hiện lỗi trước khi phát hành. Có thể thêm kiểm thử tích hợp, quét dependency/secret, kiểm tra kiểu, quality gate theo yêu cầu.
- `artifacts: dist/**` truyền sản phẩm build từ bước đầu sang các bước sau trong **cùng pipeline**. Artifact của Pipelines có thời hạn lưu giữ; với quy trình phê duyệt kéo dài, nên đưa artifact bất biến đã đánh phiên bản vào registry/object storage để có thể tái triển khai sau này.
- `deployment: staging` và `deployment: production` liên kết bước chạy với môi trường trong Bitbucket Deployments; các biến theo môi trường được cung cấp theo cấu hình của repository.
- `trigger: manual` yêu cầu người có quyền chủ động kích hoạt bước triển khai production. Bước đầu tiên của pipeline thông thường không thể đặt thành manual; ví dụ này đã có bước tự động phía trước.

**Phân biệt hai cổng kiểm soát:** *merge check* quyết định có được hợp nhất PR không, còn *deployment gate* quyết định có được đưa bản đã tích hợp lên môi trường hay không. Pipeline thành công không thay thế review về yêu cầu, nguy cơ an ninh hoặc quyết định phát hành.

Để thực thi merge check trong Bitbucket Cloud, quản trị viên cấu hình branch restrictions/merge checks như số approvals tối thiểu, không còn task chưa xử lý và số build thành công. Có thể cần gói Premium để **bắt buộc chặn merge**, thay vì chỉ cảnh báo; hãy kiểm tra quyền và gói thực tế.

## 8. Bước 6 — Merge PR một cách có kiểm soát

Khi CI đạt, review hoàn tất và nhánh không xung đột, người có quyền merge kiểm tra lần cuối:

- Ticket và tiêu chí chấp nhận vẫn đúng với nội dung đã sửa.
- Diff không chứa thay đổi không liên quan hoặc secret.
- Kết quả build gắn với **commit mới nhất**, không chỉ commit cũ từng thành công.
- Số người duyệt, task còn mở và branch restrictions đã đạt.
- Release owner biết thời điểm phát hành, thay đổi cấu hình và lộ trình rollback.

Bitbucket có thể cung cấp các chiến lược **merge commit**, **squash** hoặc **fast-forward**, tùy cấu hình repository. Merge commit giữ ranh giới merge trong lịch sử; squash gom nhiều commit PR thành một commit; fast-forward làm lịch sử tuyến tính khi đủ điều kiện. Nhóm cần chọn chiến lược thống nhất để vừa dễ truy vết vừa dễ rollback.

Sau merge, có thể xóa branch ngắn hạn khi không còn dùng. Không sử dụng `git push --force` hoặc `git reset --hard` trên nhánh chia sẻ để “sửa” lịch sử đã phát hành. Nếu PR bị từ chối, ghi lại lý do và xử lý theo quy trình, không cố vượt cổng kiểm soát.

## 9. Bước 7 — Triển khai staging, rồi mới production

### Trên staging

Pipeline của `main` tạo bản build, triển khai staging và cung cấp bản để QA kiểm tra. Với BIT-142, smoke test nên thử ba trường hợp:

1. Gọi upstream thành công → API vẫn trả phản hồi thành công đúng hợp đồng.
2. Giả lập upstream timeout → API trả 504 và mã lỗi thống nhất.
3. Tra cứu log bằng `requestId` → tìm được sự kiện; không chứa token, mật khẩu, dữ liệu thanh toán nhạy cảm.

Kèm theo đó là kiểm thử tương thích với client, độ trễ, health check và migration nếu có. Nếu staging thất bại, dừng đường phát hành, sửa bằng một PR mới hoặc thay đổi đã kiểm soát rồi chạy lại.

### Cổng lên production

Một release owner xem kết quả staging, phạm vi tác động và kế hoạch phục hồi. Bước production `trigger: manual` là một lựa chọn kiểm soát vận hành; với hệ thống yêu cầu chặt hơn, cấu hình quyền deploy theo môi trường và phê duyệt ngoài pipeline. Bitbucket Cloud có các khả năng giới hạn người/nhánh được deploy tùy gói; không nhầm nút manual với cơ chế phê duyệt nhiều cấp.

Trong triển khai, ưu tiên:

- **Một artifact có định danh duy nhất** theo commit SHA hoặc digest; triển khai cùng phiên bản đã kiểm trên staging.
- **Biến môi trường tách biệt:** URL, tài nguyên, credentials staging/production không dùng lẫn. Lưu bí mật trong cơ chế quản lý secret/secured variables, không commit vào Git, không in ra log.
- **Thay đổi tương thích ngược:** migration dữ liệu và thay đổi API cần chiến lược mở rộng/thu hẹp hoặc feature flag khi rollback có nguy cơ.
- **Quan sát sau triển khai:** kiểm tra health endpoint, tỷ lệ 5xx, độ trễ, log và cảnh báo trong một khoảng giám sát phù hợp mức rủi ro.

Ví dụ trên dùng pipeline artifacts để minh họa việc truyền build giữa các bước; trong sản xuất, registry với phiên bản bất biến thường giúp việc phát hành lại/rollback và truy vết bền vững hơn.

### Kết thúc ticket

Chỉ đánh dấu “Done” sau khi có bằng chứng hành vi production đạt tiêu chí chấp nhận hoặc theo quy tắc nghiệm thu đã thống nhất. Ghi lại PR/merge commit, phiên bản artifact, deployment, kết quả smoke test và quyết định release. Nếu có sự cố, liên kết incident và hành động khắc phục vào ticket.

## 10. Khi có lỗi: dừng, khôi phục và điều tra

| Dấu hiệu | Hành động ưu tiên | Điều cần xác minh |
| --- | --- | --- |
| CI trên PR đỏ | Xem log bước thất bại, sửa code/test, push lại | Build mới gắn commit mới nhất |
| PR có conflict | Cập nhật branch từ nhánh đích, giải quyết conflict, test lại | Không làm mất thay đổi của đồng đội |
| Thiếu approval | Mời đúng reviewer, cung cấp bối cảnh, xử lý task | Không vượt chính sách merge |
| Staging sai hành vi | Dừng phát hành, thu thập log, sửa qua PR | Không có thay đổi môi trường chưa ghi nhận |
| Production tăng lỗi | Kích hoạt xử lý sự cố, cân nhắc redeploy artifact ổn định trước đó | Tình trạng cơ sở dữ liệu/API có cho phép rollback |
| Đã merge sai logic | Tạo PR sửa hoặc revert commit theo loại merge | CI, review và pipeline lại được kiểm chứng |

**Rollback không luôn đơn giản là hoàn tác Git.** Revert làm xuất hiện commit mới để đảo thay đổi mã; redeploy trả môi trường về bản artifact cũ; cả hai đều có giới hạn nếu schema dữ liệu, event hoặc tác động bên ngoài đã thay đổi. Không chạy lệnh đảo lịch sử trên `main`. Trong trường hợp merge commit, quy trình revert khác squash commit; cần xác định đúng commit và parent trước khi thao tác.

Sau khi ổn định, ghi lại nguyên nhân, khoảng ảnh hưởng, cách phát hiện và hành động phòng ngừa (test mới, cảnh báo, merge check, runbook) để sự cố cải thiện quy trình.

## 11. Webhook, runner và bảo mật trong cùng luồng

### Webhook: kết nối hệ thống khác

Nếu doanh nghiệp dùng dịch vụ thông báo, hệ thống change management hoặc CI ngoài Bitbucket, webhook có thể gửi sự kiện như push, PR được tạo/cập nhật/merge đến endpoint của hệ thống đó. Webhook là **thông báo về sự kiện**, không tự chứng minh code đã an toàn hoặc triển khai thành công.

Khi nhận webhook:

1. Chọn đúng sự kiện và endpoint HTTPS; giới hạn quyền cấu hình webhook.
2. Sử dụng webhook secret, xác thực chữ ký HMAC trên **nội dung request gốc** trước khi xử lý.
3. Thiết kế xử lý lặp an toàn (idempotent), ghi log mã sự kiện và tránh chạy lại deploy do nhận sự kiện trùng.
4. Không để webhook từ nhánh tùy ý tự triển khai production nếu thiếu xác thực, điều kiện branch và quyền tương ứng.

### Runner: chạy pipeline trên hạ tầng nhóm

Bitbucket Pipelines có thể dùng môi trường thực thi do Bitbucket quản lý hoặc **self-hosted runner** trên máy/hạ tầng của doanh nghiệp. Runner hữu ích khi bước build cần tài nguyên nội bộ, mạng riêng hoặc công cụ đặc thù. Tuy nhiên, runner thực thi mã từ repository: cần cô lập job, giới hạn quyền hệ thống và network, cập nhật runner, không cho code PR chưa tin cậy tiếp cận bí mật production. Linux Shell runner và runner dựa trên container có đặc điểm cô lập khác nhau; không giả định chúng bảo mật giống nhau.

### Nguyên tắc bảo mật xuyên suốt

- Cấp quyền theo vai trò: người review/merge/deploy có trách nhiệm khác nhau; tách quyền deploy production khi cần.
- Bảo vệ `main` và branch phát hành bằng branch restrictions và kiểm tra quyền thực tế.
- Lưu secrets ở nơi quản lý chuyên dụng hoặc secured/deployment variables; giới hạn phạm vi và vòng đời token.
- Không tiết lộ secrets trong commit, PR description, build log, comment hoặc webhook payload.
- Ưu tiên định danh có vòng đời ngắn và phạm vi quyền nhỏ khi tích hợp cloud; quản lý, xoay vòng credentials.
- Bảo đảm khả năng truy vết: ai yêu cầu, ai duyệt, commit nào, pipeline nào, artifact nào, môi trường nào.

## 12. Thực hành tổng hợp theo vai trò

**Bài thực hành:** tạo một thay đổi nhỏ mang mã `BIT-142` trong repository thử nghiệm; không cần triển khai lên hạ tầng thật nếu chưa có môi trường. Chia vai trò Developer, Reviewer và Release owner (một người có thể mô phỏng nhiều vai trong phòng thực hành, nhưng phải phân biệt trách nhiệm).

| Bước | Việc phải làm | Bằng chứng để nộp |
| --- | --- | --- |
| 1 | Viết ticket với mô tả lỗi, ba tiêu chí chấp nhận và rủi ro | URL hoặc nội dung ticket |
| 2 | Tạo nhánh từ `main` và thêm code/test minh họa | Tên branch, hash commit, kết quả test |
| 3 | Push, mở PR với đúng source/destination và mô tả theo mẫu | URL PR, ảnh hoặc nội dung mô tả |
| 4 | Reviewer để ít nhất một nhận xét có lý do; developer xử lý | Thảo luận và commit cập nhật |
| 5 | Kích hoạt CI, kiểm tra trạng thái, cấu hình policy theo quyền cho phép | Kết quả pipeline và checklist merge |
| 6 | Merge rồi mô phỏng/staging deployment | Commit trên main, bản build, deployment record |
| 7 | Chạy smoke test và mô tả cách rollback | Bảng kết quả test, phiên bản khôi phục |

**Tự đánh giá:**

1. Vì sao build xanh trước khi có commit sửa review chưa đủ để merge?
2. Nhóm có một approval và pipeline thành công nhưng còn một task mở; có nên merge không, và policy nào quyết định?
3. Vì sao không lưu password production trong `bitbucket-pipelines.yml`?
4. Khác biệt giữa merge thành công, deploy thành công và người dùng xác nhận tính năng chạy đúng là gì?
5. Khi production lỗi sau một thay đổi schema không tương thích ngược, tại sao redeploy artifact cũ có thể không đủ?

**Tiêu chí hoàn thành:** có thể truy từ ticket tới commit, PR, CI và deployment; giải thích được ai phê duyệt từng cổng; biết dừng phát hành khi một điều kiện chưa đạt; và chỉ ra được phương án rollback phù hợp với rủi ro của thay đổi.

## 13. Tài liệu tham khảo chính thức

Tài liệu và tính năng bên dưới mô tả **Bitbucket Cloud**; trước khi cấu hình trên Bitbucket Data Center, cần tra cứu tài liệu đúng sản phẩm và phiên bản.

- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Atlassian — Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Atlassian — Runners](https://support.atlassian.com/bitbucket-cloud/docs/runners/)
