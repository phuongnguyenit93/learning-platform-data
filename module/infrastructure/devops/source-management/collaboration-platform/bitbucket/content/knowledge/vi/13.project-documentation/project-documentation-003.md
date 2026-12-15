# Sử dụng wiki khi workspace và repository hỗ trợ

**Wiki** là nơi tập hợp tri thức sống của một dự án: hướng dẫn bắt đầu, kiến trúc, quy ước làm việc, API, runbook vận hành và câu hỏi thường gặp. Khi được kết nối hợp lý với repository Git, wiki giúp lập trình viên hiểu *vì sao* mã được tổ chức theo cách hiện tại, reviewer có chuẩn để đánh giá pull request (PR), còn người vận hành có quy trình xử lý sự cố mà không phải tìm kiếm trong các cuộc trò chuyện cũ.

Bài học thuộc chương **Tài liệu dự án** của mô-đun **`COLLABORATION_BITBUCKET`**. Người học sẽ lựa chọn cách duy trì tài liệu theo khả năng thực tế của workspace/repository, sử dụng quyền truy cập, branch và PR để quản lý thay đổi tài liệu, rồi liên kết tài liệu với Jira, Bitbucket Pipelines, webhook, runner và chính sách bảo mật của nhóm.

> **Cập nhật sản phẩm quan trọng — tháng 12/2026:** Atlassian đã **ngừng cung cấp tính năng Wiki tích hợp của Bitbucket Cloud từ ngày 20/08/2026**. Giao diện và API của native Wiki đã bị gỡ bỏ; người dùng không thể bật hoặc chỉnh sửa Wiki Cloud như các tài liệu hướng dẫn lịch sử. Bài học vì thế phân biệt **quy trình wiki lịch sử**, **wiki do hệ thống/ứng dụng khác hỗ trợ**, và **hai phương án còn phù hợp: Confluence hoặc tài liệu Markdown lưu trong Git**. Đừng hiểu cụm “khi workspace và repository hỗ trợ” thành lời khẳng định Bitbucket Cloud hiện vẫn có nút Enable Wiki.

Nguồn xác nhận: [Atlassian công bố ngừng Bitbucket Issues và Wikis, cập nhật 20/08/2026](https://community.atlassian.com/forums/discussion/3193882/announcing-sunset-of-bitbucket-issues-and-wikis) và [Atlassian Cloud changes, tháng 09/2026](https://confluence.atlassian.com/cloud/blog/2026/09/atlassian-cloud-changes-sep-14-to-sep-21-2026).

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích wiki phục vụ những loại tài liệu nào, khác README và comment trong mã ra sao.
2. Xác minh **wiki có thật sự khả dụng** tại nền tảng đang dùng thay vì dựa vào tài liệu giao diện lỗi thời.
3. Nhận biết cách wiki repository trong Bitbucket Cloud **từng** hoạt động trước khi ngừng hỗ trợ.
4. Chọn phương án thay thế phù hợp: **Confluence** hoặc **docs-as-code** bằng Markdown trong repository.
5. Thiết kế cấu trúc tài liệu, quyền xem/sửa, người sở hữu, vòng review và liên kết từ Jira/PR.
6. Chuyển nội dung wiki cũ từ bản sao đã bảo quản sang hệ thống mới, kiểm tra liên kết và tệp đính kèm.
7. Áp dụng branch restrictions, merge checks, CI, bảo vệ secret và quy trình cập nhật để tài liệu không lạc hậu.
8. Xây checklist xác minh tài liệu có thể sử dụng trong onboarding, code review và ứng phó sự cố.

## 2. Wiki là gì và đặt ở đâu trong hệ sinh thái Bitbucket?

Một wiki là tập hợp các **trang tri thức có liên kết tới nhau** và có cấu trúc điều hướng, lịch sử chỉnh sửa, quyền truy cập theo nền tảng lưu trữ. Nội dung wiki thường gồm văn bản, hình, sơ đồ, ví dụ lệnh, checklist, liên kết và quyết định kỹ thuật.

Không phải mọi sản phẩm dùng từ **wiki** đều có cùng tính năng:

| Thành phần | Nội dung thích hợp | Nơi lưu/kiểm soát |
| --- | --- | --- |
| **README.md** | Điểm vào: mô tả dự án, cài đặt nhanh, liên kết tài liệu. | Repository Git, theo branch và PR. |
| **`docs/` trong Git** | Thiết kế, cấu hình, hướng dẫn build, runbook, ADR và API. | File Markdown; version theo commit/release và bảo vệ bằng quyền Git. |
| **Confluence** | Tài liệu nhóm, wiki sản phẩm, quy trình, kiến thức xuyên repository và người không viết mã. | Space/page; phân quyền và lịch sử trang theo Confluence. |
| **Wiki native của Bitbucket Cloud (lịch sử)** | Trang wiki gắn với từng repository, hỗ trợ tạo/sửa trang ở giao diện cũ. | Đã bị gỡ trong Bitbucket Cloud từ 20/08/2026; không dùng cho dự án mới. |
| **Wiki của công cụ khác/plugin** | Tùy công cụ triển khai, ví dụ wiki nội bộ, portal hoặc plugin tài liệu. | Chỉ dùng nếu quản trị viên xác nhận có hỗ trợ, quyền và chính sách sao lưu rõ ràng. |

**Phân biệt phạm vi:** Wiki Bitbucket Cloud trước đây gắn với **repository**, chứ không phải một wiki thống nhất mặc định của cả workspace. Workspace là cấp tổ chức repository và thành viên; mỗi tài liệu có thể cần cấp quyền riêng ở công cụ wiki hoặc kho chứa nó. Đừng suy ra một người có quyền xem mọi trang nội bộ chỉ vì họ là thành viên workspace.

### 2.1. Trường hợp nào wiki mang lại giá trị?

- **Onboarding:** thành viên mới tìm được cách clone, cấu hình môi trường, chạy test và mở PR.
- **Kiến trúc:** nguyên lý phân chia service, contract API, luồng dữ liệu, ranh giới bảo mật.
- **Quy trình:** tiêu chuẩn tên branch, review tasks, merge checks, hotfix, release.
- **Vận hành:** runbook khi pipeline thất bại, runner offline, webhook không hoạt động.
- **Tri thức lịch sử:** tại sao một quyết định được chọn, những phương án đã cân nhắc.
- **Cộng tác với Jira:** link tới tiêu chí chấp nhận và tài liệu liên quan của issue.

Không biến wiki thành kho chứa **password, access token, private key, recovery code**, dữ liệu khách hàng thô hoặc bản sao lịch sử bí mật trong Git.

## 3. Kiểm tra khả năng hỗ trợ trước khi hướng dẫn sử dụng

Điều kiện tiên quyết không phải “đã đăng nhập Bitbucket”, mà là **nền tảng hiện tại thật sự có cơ chế wiki được quản trị**.

### 3.1. Cây quyết định lựa chọn

~~~mermaid
flowchart TD
    A["Nhóm cần nơi lưu tài liệu dự án"] --> B{"Bitbucket Cloud hiện nay?"}
    B -->|"Có, sau 20/08/2026"| C["Native Wiki đã ngừng: KHÔNG tìm Enable Wiki"]
    B -->|"Không / triển khai khác"| D{"Admin xác nhận wiki/plugin còn hỗ trợ?"}
    D -->|"Có"| E["Kiểm tra phiên bản, quyền, backup và hướng dẫn riêng"]
    D -->|"Không"| C
    C --> F{"Nội dung gắn chặt với code và release?"}
    F -->|"Có"| G["README + docs/*.md trong Git, qua PR"]
    F -->|"Không, tài liệu đa nhóm"| H["Confluence hoặc portal tri thức có phân quyền"]
    E --> I["Dùng wiki được hỗ trợ theo chính sách hệ thống"]
    G --> J["Phân công owner, review và kiểm tra liên kết"]
    H --> J
    I --> J
~~~

Cây trên là hướng **quản trị**, không phải cơ chế dò tính năng tự động. Nếu đang dùng Bitbucket Data Center hoặc wiki của plugin, xem tài liệu và quản trị viên **đúng sản phẩm/phiên bản**. Không áp dụng URL hoặc quyền của Wiki Bitbucket Cloud lịch sử cho Data Center nếu chưa xác nhận.

### 3.2. Bảng kiểm tra tối thiểu

| Câu hỏi | Điều cần xác minh | Hành động |
| --- | --- | --- |
| Đang dùng **Bitbucket Cloud** hay **Data Center**? | URL triển khai, phiên bản và chủ thể vận hành. | Chọn hướng dẫn tương ứng, không trộn menu. |
| Có wiki chính thức ở sản phẩm đó **hiện nay** không? | Thông báo nhà cung cấp, UI hiện tại, tài liệu phiên bản. | Nếu không, chọn docs-as-code hoặc Confluence. |
| Tài liệu dùng chung cho **một repo** hay **nhiều repo**? | Người đọc, owner, phạm vi cập nhật. | Repo docs cho một codebase; space tài liệu cho đa nhóm khi phù hợp. |
| Ai được xem/sửa? | Repo access, Confluence space/page restrictions hoặc ACL của công cụ thay thế. | Cấp quyền tối thiểu, kiểm tra với tài khoản đại diện. |
| Có cần version theo release không? | Yêu cầu đối chiếu tài liệu với commit chạy production. | Ưu tiên tài liệu Git gắn tag/SHA, hoặc ghi rõ phiên bản trong trang. |
| Có bản wiki cũ cần bảo tồn không? | Bản clone/export đã lưu, file ảnh, lịch sử Git, quyền sử dụng. | Lập kế hoạch chuyển đổi và kiểm chứng trước khi công bố. |

**Kết luận thực hành:** Với một repository mới trong **Bitbucket Cloud tại tháng 12/2026**, không đi tìm `Repository settings → Wiki → Enable`. Đó là quy trình cũ đã mất hiệu lực. Nên bắt đầu từ README + thư mục `docs/` hoặc Confluence.

## 4. Hiểu wiki Bitbucket Cloud **lịch sử** để đọc tài liệu và hỗ trợ chuyển đổi

Trước khi bị ngừng, wiki native trong Bitbucket Cloud cung cấp mục **Wiki** ở điều hướng repository. Tài liệu Atlassian cũ mô tả màn hình **Home**, **Create page** và **Edit**; người sửa trang nhập nội dung, thêm **Message** và **Save** để lưu thay đổi. Nội dung wiki được lưu dưới dạng Git repository riêng trong mô hình cũ.

Quy trình cũ có thể được diễn tả:

1. Mở repository có wiki đã được bật trước đây.
2. Chọn **Wiki** trong thanh điều hướng.
3. Dùng **Create page** để tạo trang mới hoặc chọn **Edit** trang hiện có.
4. Viết nội dung bằng định dạng được trình soạn thảo hỗ trợ.
5. Nhập mô tả thay đổi (Message), lưu và kiểm tra lịch sử.
6. Dẫn liên kết đến các trang wiki khác theo cú pháp và URL phiên bản đó.

**Các bước này là thông tin lịch sử, không phải hướng dẫn có thể thực hiện trên Bitbucket Cloud hiện tại.** Tài liệu hỗ trợ cũ vẫn có thể xuất hiện trên công cụ tìm kiếm, khiến người học tưởng chức năng còn hoạt động. Khi gặp tài liệu như [Create or edit a wiki page — tài liệu cũ của Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/create-or-edit-a-wiki-page/), phải đối chiếu thông báo sunset 2026 ở đầu bài.

### 4.1. Điều gì xảy ra với wiki cũ?

Theo thông báo của Atlassian:
- Từ **tháng 04/2026**, không thể bật mới tính năng wiki/issue tracker cho repository chưa dùng.
- Từ **20/08/2026**, native Wiki và Issue tracker đã bị loại bỏ khỏi giao diện/API Bitbucket Cloud.
- Atlassian khuyến nghị **clone wiki cục bộ trước thời điểm ngừng** để bảo toàn nội dung, đồng thời hướng người dùng sang Confluence và Jira.

Vì đã qua mốc này, **không hứa rằng vẫn clone được Wiki Cloud trực tiếp**. Nếu chưa lưu bản sao, kiểm tra các bản backup nội bộ hoặc liên hệ Atlassian Support để biết lựa chọn khả thi; không giả định có công cụ khôi phục hay endpoint cũ. Cần bảo toàn bằng chứng hiện có trước khi thử thao tác với dữ liệu lịch sử.

### 4.2. Wiki không phải repository mã nguồn

Trong cơ chế cũ, wiki được quản lý như kho dữ liệu **riêng** với mã nguồn. Việc clone repository `payments-api.git` thông thường không mặc nhiên bao gồm nội dung wiki lịch sử. Khi lập danh sách tài sản cần di chuyển, phải kiểm kê **wiki, attachment, link và lịch sử** độc lập với repo chứa code.

Không tự thử đoán đường dẫn clone wiki như `/<workspace>/<repo>/wiki` rồi đưa vào pipeline hiện tại: sau sunset, UI/API đã bị gỡ. Chỉ dùng URL clone chính thức đã lưu tại thời điểm còn hỗ trợ, nếu đó là một bản backup/remote vẫn được tổ chức xác minh và được phép truy cập.

## 5. Phương án hiện tại A: Tài liệu Markdown ngay trong repository (docs-as-code)

**Docs-as-code** nghĩa là tài liệu được lưu như mã nguồn: viết Markdown, version bằng Git, đề xuất thay đổi qua branch và PR, review theo quy trình, kiểm thử liên kết trước merge.

Phương án này phù hợp khi:
- Tài liệu phải **đi cùng phiên bản code** của từng release.
- Developer là người bảo trì chính.
- Nội dung gồm quy trình build/test, cấu hình API và hướng dẫn sửa lỗi kỹ thuật.
- Nhóm đã sử dụng branch restrictions, review tasks, Bitbucket Pipelines.

### 5.1. Cấu trúc đề xuất cho repository Payments

~~~text
payments-api/
├── README.md
├── docs/
│   ├── README.md
│   ├── getting-started.md
│   ├── architecture/
│   │   ├── overview.md
│   │   └── refund-flow.md
│   ├── api/
│   │   └── refund.md
│   ├── decisions/
│   │   └── ADR-0001-refund-authorization.md
│   ├── operations/
│   │   ├── pipelines.md
│   │   ├── runner-recovery.md
│   │   └── webhook-troubleshooting.md
│   └── contributing.md
└── src/
    └── ...
~~~

Mục đích từng nhóm:
- **`README.md` gốc:** điểm vào ngắn, chạy thử nhanh và link đến `docs/README.md`.
- **`getting-started.md`:** hướng dẫn clone, cấu hình môi trường và chạy test.
- **`architecture/`:** sơ đồ, data flow, quyết định phân tách service.
- **`api/`:** contract, ví dụ request/response đã khử thông tin nhạy cảm.
- **`decisions/`:** Architecture Decision Records (ADR), giữ bối cảnh và lý do.
- **`operations/`:** runbook CI, branch/release, sự cố runner/webhook.
- **`contributing.md`:** tiêu chuẩn branch, PR, reviewer, merge checks và cách đề xuất sửa tài liệu.

Đây là **một đề xuất**, không phải cấu trúc bắt buộc của Bitbucket. Đội có thể đơn giản hóa theo quy mô dự án nhưng nên có **một mục lục và owner** rõ ràng.

### 5.2. README như trang chủ của “wiki trong Git”

Ví dụ `docs/README.md`:

~~~markdown
# Tài liệu Payments API

## Bắt đầu
- [Cài đặt môi trường](getting-started.md)
- [Quy ước đóng góp](contributing.md)

## Thiết kế
- [Tổng quan kiến trúc](architecture/overview.md)
- [Luồng hoàn tiền](architecture/refund-flow.md)
- [Quyết định xác thực](decisions/ADR-0001-refund-authorization.md)

## Vận hành
- [Bitbucket Pipelines](operations/pipelines.md)
- [Khôi phục runner](operations/runner-recovery.md)
- [Khắc phục sự cố webhook](operations/webhook-troubleshooting.md)

## Đầu mối
- Nhóm sở hữu: Payments Platform.
- Các vấn đề nghiệp vụ: theo dõi bằng Jira project PAY.
~~~

Các liên kết tương đối như `(architecture/overview.md)` giúp tài liệu theo đường dẫn trong repo khi chuyển branch/tag, miễn là cấu trúc tệp giữ nguyên. Đặt đường dẫn tương đối theo vị trí của file chứa link; link tuyệt đối tới `main` có thể hiển thị phiên bản mới nhất thay vì phiên bản release.

### 5.3. Viết một runbook có thể thực thi

Runbook có ích hơn đoạn mô tả “nếu CI lỗi hãy thử lại”. Nó cần mô tả:
1. **Triệu chứng:** pipeline nào, log nào và ngưỡng ảnh hưởng.
2. **Phạm vi:** repository, nhánh, môi trường và tác động khách hàng.
3. **Quyền:** ai được phép đọc log, restart runner hoặc re-run pipeline.
4. **Chẩn đoán:** bước đọc-only trước; cách phân biệt Git authentication, runner offline, network và lỗi test.
5. **Khắc phục:** bước thao tác có kiểm soát, điều kiện dừng và phương án rollback.
6. **Xác minh:** pipeline/build và chức năng nghiệp vụ đạt lại.
7. **Escalation:** owner, on-call và ticket Jira.
8. **Lần rà soát:** ngày cập nhật và commit/phiên bản có hiệu lực.

Không để runbook chứa secret “để đỡ phải đi tìm”; dùng **đường dẫn đến secret manager hoặc quy trình được phân quyền** thay vì giá trị secret.

### 5.4. Ví dụ tạo tài liệu qua Git và pull request

Các lệnh minh họa dưới đây chỉ áp dụng khi bạn **được cấp quyền** làm việc trong repo thử nghiệm:

~~~bash
git clone git@bitbucket.org:acme-engineering/payments-api.git
cd payments-api
git fetch origin
git switch -c docs/PAY-142-refund-runbook origin/main

# Tạo/sửa tài liệu bằng editor của bạn, ví dụ docs/operations/refund-runbook.md.
git status
git diff --check
git add README.md docs/
git commit -m "PAY-142 Document refund runbook and security checks"
git push -u origin docs/PAY-142-refund-runbook
~~~

Sau đó vào **Bitbucket → Pull requests → Create pull request**, chọn source `docs/PAY-142-refund-runbook` và destination `main`. PR nên được một reviewer kỹ thuật và người sở hữu vận hành kiểm tra. Không push thẳng `main` chỉ vì thay đổi là tài liệu: một lệnh sai trong runbook hoặc một liên kết lộ dữ liệu có thể gây sự cố thật.

### 5.5. Review tài liệu như review mã

Một PR cập nhật tài liệu nên trả lời:

| Câu hỏi review | Cách kiểm tra |
| --- | --- |
| Nội dung có **đúng revision phần mềm** không? | So với commit/release và config thực tế. |
| Các lệnh có **an toàn** không? | Phân loại đọc-only, thay đổi và phá hủy; tránh đặt ví dụ nguy hiểm không có cảnh báo. |
| Có thiếu điều kiện quyền không? | Mô tả role được chạy lệnh và yêu cầu phê duyệt. |
| Các liên kết và hình ảnh còn mở được không? | Link check và thử bằng tài khoản đúng vai trò. |
| Có lộ dữ liệu nhạy cảm không? | Review diff, scan secret, kiểm tra ảnh/log. |
| Tài liệu phục vụ đúng người đọc không? | Thử bước onboarding hoặc diễn tập runbook. |
| Thay đổi cần phản ánh trên Jira/Confluence không? | Cập nhật chỉ mục và link tương ứng. |

Khi reviewer tìm thấy lỗi, tạo **review task** có tiêu chí kiểm chứng thay vì ghi “docs chưa ổn”. Ví dụ: “`refund-runbook.md` thiếu bước xác minh dữ liệu chưa bị hoàn tiền hai lần; thêm kiểm tra idempotency và tình huống rollback, sau đó chạy thử trên staging.”

## 6. Tự động kiểm tra tài liệu bằng Bitbucket Pipelines

Markdown được lưu trong Git có thể đưa vào CI để phát hiện vấn đề trước khi merge. Các loại kiểm tra nên cân nhắc:

- **Markdown lint:** heading, danh sách, code fence, khoảng trắng, quy ước văn bản.
- **Link check:** đường dẫn tương đối, link ngoài, link ảnh; với link private cần chính sách credential phù hợp.
- **Secret scan:** phòng ngừa commit token, mật khẩu, private key và dữ liệu nhạy cảm.
- **Build preview:** dựng trang tài liệu tĩnh nếu dùng MkDocs/Docusaurus hoặc hệ thống tương đương.
- **Review task/merge checks:** chặn việc bỏ qua lỗi quan trọng khi gói Bitbucket hỗ trợ cưỡng chế.

Ví dụ cấu hình minh họa trong `bitbucket-pipelines.yml` **chỉ khi dự án đã có sẵn script kiểm tra tài liệu**:

~~~yaml
image: node:20

pipelines:
  pull-requests:
    '**':
      - step:
          name: Validate Markdown documentation
          script:
            - npm ci
            - npm run docs:lint
            - npm run docs:links
~~~

Hai script `docs:lint` và `docs:links` là **quy ước do đội định nghĩa trong package.json**, không phải lệnh dựng sẵn của Bitbucket. Nếu dự án không dùng Node, thay bằng bước kiểm tra phù hợp. Không giả định việc đặt YAML này sẽ tự tạo script hoặc kiểm tra thành công.

**Bảo mật CI:** PR từ fork hoặc nhánh chưa tin cậy không nên nhận secret deployment production. Runner tự quản có thể có quyền mạng/file/cloud IAM rộng hơn quyền Git; cần cô lập và giới hạn job tài liệu như mọi job khác.

## 7. Phương án hiện tại B: Confluence như wiki cộng tác

**Confluence** là lựa chọn phù hợp khi tài liệu phục vụ nhiều nhóm, yêu cầu biên tập trực tiếp trên web, xem lịch sử trang, phân quyền người đọc ngoài nhóm phát triển hoặc liên kết với Jira.

### 7.1. Thiết kế một space tài liệu sản phẩm

Ví dụ space `PAY — Payments Engineering`:

~~~text
Payments Engineering (Confluence space)
├── Trang chủ / Start here
├── Hướng dẫn người mới
├── Kiến trúc hệ thống
│   ├── Sơ đồ các service
│   ├── Luồng hoàn tiền
│   └── Quyết định kiến trúc (ADR)
├── Tiêu chuẩn phát triển
│   ├── Quy ước Git và branch
│   ├── PR, review task và merge checks
│   └── CI/CD, runners và deployment
├── Runbooks
│   ├── Pipeline thất bại
│   └── Xử lý webhook
└── Chỉ mục Jira / Bitbucket repositories
~~~

Mỗi trang quan trọng cần có:
- **Owner** và người thay thế khi owner vắng mặt.
- **Phạm vi áp dụng** (service, repo, môi trường, version).
- **Ngày/commit đã xác minh** gần nhất.
- **Liên kết ngược** đến Jira issue, Bitbucket PR hoặc commit liên quan.
- **Phương thức đề xuất chỉnh sửa** và người phê duyệt nội dung nhạy cảm.

Có thể thêm template để các nhóm tạo runbook/ADR nhất quán. Đừng mặc định mọi người trong tổ chức đều được xem mọi space; Confluence có **space permissions/page restrictions** cần cấu hình rõ.

### 7.2. Dẫn link giữa Confluence, Jira và Bitbucket

Một trang “Quy tắc PR Payments” có thể dẫn:
- Repository `payments-api` và các kho liên quan.
- Trang Jira chứa yêu cầu phát triển, ví dụ issue `PAY-142`.
- Hướng dẫn tạo PR, reviewer, merge checks và branch restrictions.
- Permalink tệp `docs/contributing.md` theo commit SHA hoặc theo `main` có chú thích “phiên bản mới nhất”.
- Pipeline build, dashboard hoặc runbook sự cố liên quan.

**Chọn link theo nhu cầu:** Link `main` tiện cho tài liệu sống luôn cập nhật; permalink theo **commit SHA** phù hợp với hậu kiểm release và bằng chứng đã được review. Người dùng có link từ Confluence vẫn cần **quyền Bitbucket** để mở repository private.

### 7.3. Tránh hai nguồn sự thật mâu thuẫn

Nếu Confluence và `docs/` đều chứa toàn bộ hướng dẫn triển khai, chúng có thể khác nhau sau vài release. Hãy đặt quy tắc:

| Loại nội dung | Nguồn chính đề xuất | Cách liên kết |
| --- | --- | --- |
| Cài đặt nhanh, lệnh build/test, cấu hình chính xác theo version | **Repository `docs/`** | Confluence đặt link đến tài liệu Git. |
| Danh bạ nhóm, onboarding xuyên hệ thống, chính sách cộng tác | **Confluence** | README link đến trang Confluence tương ứng. |
| Tiến độ, nhiệm vụ, lỗi và yêu cầu nghiệm thu | **Jira** | Trang tài liệu dẫn issue/ticket. |
| Thay đổi mã, review, kết quả merge | **Bitbucket** | Runbook/ADR dẫn PR/commit. |
| Trạng thái test và artifact triển khai | **Pipelines / hệ thống CI/CD** | Jira/Confluence chỉ liên kết metadata phù hợp. |

Không bắt buộc phải dùng đúng cách phân chia này, nhưng **mỗi loại dữ liệu nên có một nơi chịu trách nhiệm cập nhật chính** để tránh “trang wiki nói một đằng, code làm một nẻo”.

## 8. Di chuyển từ wiki legacy đã lưu sang Git hoặc Confluence

Do tính năng native Wiki Cloud đã bị ngừng, đây là quy trình dành cho **dữ liệu wiki mà tổ chức đã sao lưu từ trước** hoặc trích xuất hợp lệ từ hệ thống khác còn hỗ trợ. Không giả định URL/wiki API cũ vẫn truy cập được.

### 8.1. Kiểm kê tài liệu nguồn

Trước khi chuyển, lập bảng:

| Đầu mục | Điều cần ghi |
| --- | --- |
| Nguồn | Repository/wiki cũ, thời điểm sao lưu, người giữ bản lưu. |
| Nội dung | Danh sách trang, tệp Markdown, hình ảnh, tệp đính kèm, sơ đồ. |
| Liên kết | Liên kết tương đối, link chéo wiki, permalink cũ và link Jira/Bitbucket. |
| Trạng thái | Trang đang dùng, trang lỗi thời, trang trùng, trang cần phân loại mật. |
| Quyền | Ai được xem/sửa trước đây; có dữ liệu hạn chế quyền không. |
| Đích đến | Confluence space/page hoặc vị trí `docs/` và owner tương ứng. |
| Bằng chứng | Commit/backup hash, ngày chuyển đổi và kết quả kiểm tra. |

Đừng import nguyên xi mọi trang đã lỗi thời rồi coi là tài liệu mới. Hãy phân loại thành **đang sử dụng**, **cần cập nhật**, **lưu trữ** và **nhạy cảm cần xử lý riêng**.

### 8.2. Đọc bản sao wiki Git đã có

Nếu wiki cũ từng được clone riêng, có thể kiểm kê **trên bản sao cục bộ đã lưu**:

~~~bash
# Các đường dẫn sau là vị trí backup đã được tổ chức xác minh.
cd /path/to/archived-wiki

# Kiểm tra trạng thái kho và lịch sử, không ghi thay đổi.
git status
git log --oneline -n 10

# Liệt kê tệp ở phiên bản đã lưu.
git ls-tree -r --name-only HEAD

# Xem nội dung một trang đã tồn tại trong backup.
git show HEAD:Home.md
~~~

Đây là các lệnh **chỉ đọc** trên một backup Git wiki đã có. `Home.md` chỉ là tên minh họa; kiểm tra tên tệp thực bằng `git ls-tree`. Không dùng `git push` lên Wiki Bitbucket Cloud đã sunset và không thử kích hoạt lại feature bằng API không được hỗ trợ.

### 8.3. Chuyển sang Markdown trong repository

1. Tạo branch tài liệu ở repository đích (được phép) và cấu trúc `docs/`.
2. Chọn các trang còn đúng, chuyển thành tên file ổn định như `docs/architecture/refund-flow.md`.
3. Cập nhật internal link tương đối, đường dẫn hình ảnh và các tài liệu đính kèm.
4. Thay link wiki cũ bằng liên kết đến vị trí mới hoặc permalink ở commit/release phù hợp.
5. Kiểm tra quyền với dữ liệu nhạy cảm trước khi đưa vào repository, vì người có quyền repo có thể xem toàn bộ nội dung được commit.
6. Tạo `docs/README.md` làm mục lục, chỉ rõ những trang đã lưu trữ hoặc không còn hiệu lực.
7. Mở PR, nhờ owner nghiệp vụ/kỹ thuật review và chạy Markdown/link/secret checks.
8. Sau merge, kiểm tra từ trang README gốc, Jira/Confluence và người dùng mới để đảm bảo điều hướng hoàn chỉnh.

**Không sao chép secret trong wiki cũ vào Git** chỉ vì kho mới là private. Git history có tính lâu dài; nếu backup chứa secret, cần thu hồi credential và quyết định phương án lưu trữ riêng.

### 8.4. Chuyển sang Confluence

1. Tạo/chọn đúng space có quyền tương ứng với wiki nguồn.
2. Chuyển từng nhóm trang theo cấu trúc đã thống nhất; định dạng Markdown, bảng, code block, hình ảnh có thể cần chỉnh thủ công.
3. Giữ tiêu đề, thông tin owner, trạng thái hiệu lực và ngữ cảnh từ bản gốc.
4. Kiểm tra ảnh/attachment, link chéo và quyền page-level.
5. Đưa link từ README/Jira đến trang Confluence mới; tránh phát tán link cũ đã hỏng.
6. Kiểm thử hành vi xem/sửa bằng tài khoản developer, reviewer, support theo phân quyền.
7. Ghi lại chỗ không chuyển được, lỗi định dạng và những trang phải viết lại.

Atlassian từng lưu ý **không có một công cụ tự động một bước** chuyển wiki native Bitbucket Cloud sang Confluence; việc copy/chuyển đổi nội dung cần được tổ chức thực hiện và kiểm tra. Tránh hứa rằng Confluence sẽ giữ nguyên toàn bộ Git history của wiki khi dán nội dung vào trang.

### 8.5. Tiêu chí di chuyển hoàn tất

- [ ] Đã kiểm kê trang, hình ảnh và tệp đính kèm từ nguồn đã bảo quản.
- [ ] Có một mục lục đích với liên kết hoạt động.
- [ ] Nội dung quan trọng đã được owner xác nhận còn đúng.
- [ ] Không có credential hoặc dữ liệu hạn chế quyền bị phát tán.
- [ ] Người dùng có quyền phù hợp mở được trang đích, người không có quyền bị chặn.
- [ ] Link từ Jira, PR templates, README và onboarding được cập nhật.
- [ ] Bản backup nguồn được giữ theo chính sách retention, có người chịu trách nhiệm.
- [ ] Đã ghi rõ ngày và cách kiểm tra, không coi những link wiki legacy còn mở được.

## 9. Chính sách phân quyền và bảo mật cho tài liệu

### 9.1. Quyền xem khác quyền chỉnh sửa

| Đối tượng | Nhu cầu phổ biến | Kiểm soát phù hợp |
| --- | --- | --- |
| Developer | Đọc kiến trúc, sửa docs kỹ thuật qua PR. | Read/write repository theo vai trò, branch restrictions. |
| Reviewer/Tech Lead | Phê duyệt tài liệu thiết kế và quy trình. | Quyền review và tiêu chí PR. |
| SRE/Operations | Đọc runbook, đề xuất sửa và kiểm tra thao tác. | Quyền theo repo/Confluence space, owner vận hành. |
| PM/QA | Đọc hướng dẫn nghiệp vụ, API và checklist test. | Confluence hoặc trang đọc phù hợp; không nhất thiết cần Git write. |
| Người bên ngoài | Đọc phần tài liệu được phép chia sẻ. | Tài liệu public riêng được duyệt; không công khai kho private. |
| CI bot | Kiểm tra Markdown/link/secret hoặc dựng preview. | Credential chỉ đọc khi có thể; không cần workspace admin. |

**Quan trọng:** Quyền **Jira issue**, **Confluence page** và **Bitbucket repository** không tự kế thừa lẫn nhau. Một người được xem Jira ticket `PAY-142` không có nghĩa được xem `payments-api` private; người có quyền đọc `payments-api` cũng không mặc nhiên được xem space Confluence bảo mật.

### 9.2. Tránh công khai thông tin bí mật

Không lưu trong wiki/docs:
- Access token, API token, SSH private key, password và secret webhook.
- Dữ liệu khách hàng thật, số thẻ, khóa mã hóa hoặc thông tin định danh không cần thiết.
- Sơ đồ mạng, endpoint quản trị nội bộ, chính sách bypass hoặc lệnh cấp quyền cao trong trang public.
- Log CI chứa biến môi trường hoặc header Authorization.

Thay bằng placeholder không dùng được như `<TOKEN_FROM_SECRET_MANAGER>`, hoặc mô tả cách người được cấp quyền tìm credential trong hệ thống bí mật của tổ chức. Nếu phát hiện secret đã commit hoặc xuất bản, cần **thu hồi/xoay vòng**, đánh giá tác động và xử lý lịch sử/log theo quy trình; chỉ xóa secret ở bản mới chưa đủ.

### 9.3. Xác minh liên kết ngoài và dữ liệu được render

Trang tài liệu có thể dẫn link đến dashboard, webhook endpoint, PR, artifact hoặc công cụ bên ngoài:
- Kiểm tra domain thật, không trộn domain test/production.
- Không đưa token vào query string URL.
- Không gắn link tới tài liệu chỉ còn hiệu lực ở branch thử nghiệm nếu người đọc cần bản release.
- Xem các hình/attachment có chứa dữ liệu nhạy cảm hoặc metadata không.
- Khi mở link Git theo commit SHA, xác nhận người nhận có quyền repo.
- Nếu hệ thống hỗ trợ nhúng nội dung/HTML, tuân thủ chính sách an toàn nội dung và quyền quản trị trang.

## 10. Duy trì tài liệu đúng theo vòng đời mã và release

Một wiki hay thư mục docs chỉ hữu ích khi được cập nhật cùng hệ thống.

### 10.1. Quy tắc “code thay đổi thì docs cũng được xem xét”

Khi tạo PR, checklist có thể yêu cầu:
- API/CLI thay đổi? Cập nhật hướng dẫn và ví dụ.
- Thêm/đổi biến môi trường? Cập nhật tài liệu cấu hình **không chứa giá trị secret**.
- Thay đổi branch restrictions/merge checks? Cập nhật quy trình đóng góp.
- Đổi cách chạy Pipelines hoặc runner? Cập nhật runbook phục hồi.
- Thêm webhook/tích hợp Jira? Cập nhật sơ đồ tích hợp, owner và cách xác minh sự kiện.
- Thay đổi hành vi lỗi? Cập nhật FAQ/tài liệu vận hành và kịch bản test.

Không phải PR nào cũng cần thay đổi docs, nhưng **mỗi PR nên đánh giá ảnh hưởng tới docs**. Reviewer có thể đặt task nếu thiếu tài liệu quan trọng.

### 10.2. Gắn phiên bản tài liệu với phiên bản phần mềm

Với docs-as-code, có thể dùng:
- **`main`:** tài liệu cho mã mới nhất trên nhánh tích hợp.
- **Release tag/commit SHA:** tài liệu ứng với phiên bản phát hành đã biết.
- **Release branch:** tài liệu cho nhánh bảo trì khi tổ chức sử dụng.
- **Confluence:** ghi rõ phạm vi phiên bản và link permalink đến commit/tag liên quan.

Ví dụ trong báo cáo hậu kiểm:
`PAY-142` → PR sửa lỗi → commit SHA đã merge → pipeline build → runbook tại cùng SHA. Việc chỉ dẫn đến `docs/operations/refund-runbook.md` trên `main` hiện tại có thể làm báo cáo sai nếu runbook đã sửa sau sự cố.

### 10.3. Chu kỳ rà soát

| Tài liệu | Khi nào nên rà soát? | Người kiểm tra |
| --- | --- | --- |
| Getting started | Khi thay đổi build tool, runtime hoặc cấu hình. | Developer + người mới thử onboarding. |
| API contract | Khi thay đổi endpoint/request/response. | API owner + QA/client integration. |
| Architecture | Khi thêm service, queue hoặc luồng dữ liệu. | Tech Lead/Architect. |
| CI/CD, runner, webhook runbook | Khi sửa pipeline, runner, quyền hoặc tích hợp. | DevOps/SRE. |
| Branch/PR/review policy | Khi đổi merge checks, roles hoặc strategy. | Maintainer/repository admin. |
| Security/incident runbook | Sau diễn tập hoặc sự cố thực. | Security + owner vận hành. |

“Ngày cập nhật” không thay cho “ngày xác minh”: có thể chỉnh lỗi chính tả hôm nay trong khi các bước kỹ thuật đã lỗi thời nhiều tháng. Ưu tiên thêm nhãn **đã kiểm chứng với phiên bản nào** cho những hướng dẫn có rủi ro.

## 11. Bài tập thực hành: dựng cổng tài liệu Payments khi không còn native Wiki

### 11.1. Bối cảnh

Workspace minh họa `acme-engineering` có repository `payments-api`, Jira project `PAY` và nhóm developer, reviewer, SRE. Tổ chức từng có một số trang wiki nội bộ, nhưng Bitbucket Cloud hiện không còn native Wiki. Nhóm được yêu cầu giữ onboarding, kiến trúc hoàn tiền và runbook CI/CD dễ tìm, có review và không lộ secret.

### 11.2. Nhiệm vụ

1. **Kiểm tra nền tảng:** Ghi nhận Bitbucket Cloud không còn Wiki native từ 20/08/2026; xác định rõ nhóm dùng Confluence hay docs-as-code.
2. **Lập danh sách tri thức:** Tối thiểu có Getting started, Architecture, Refund API, Branch/PR policy, Pipelines/Runner, Webhook troubleshooting.
3. **Chọn nguồn chính:** Các hướng dẫn lệ thuộc version code đặt ở `docs/`; các quy trình xuyên nhóm đặt ở Confluence nếu có và được phép.
4. **Tạo mục lục:** Viết `docs/README.md` liên kết tương đối đến các trang tài liệu và thêm link từ README gốc.
5. **Viết runbook:** Mô tả một sự cố Bitbucket Pipelines không chạy do runner offline, với bước nhận biết, chẩn đoán, phục hồi và xác minh an toàn.
6. **Bổ sung liên kết Jira:** Tham chiếu issue `PAY-142` và PR liên quan, tránh nhầm liên kết Jira với quyền xem repository.
7. **Mở PR cập nhật docs:** Branch `docs/PAY-142-runbook`, reviewer gồm developer và SRE, có task rõ tiêu chí chấp nhận.
8. **Kiểm tra CI:** Chạy lint/link check và secret scan theo công cụ nhóm đã cấu hình; không dùng production secret trong job PR.
9. **Kiểm tra phân quyền:** User không có quyền repo private không mở được code chỉ nhờ link từ Confluence.
10. **Nếu có backup wiki:** Di chuyển thử một trang đã được phê duyệt, kiểm tra ảnh và link; lưu báo cáo nguồn/đích.
11. **Đánh giá định kỳ:** Ghi owner của mỗi nhóm trang và thời điểm phải cập nhật khi release/runner thay đổi.

### 11.3. Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Hiểu trạng thái tính năng** | Không yêu cầu bật Wiki native Bitbucket Cloud đã sunset. |
| **Có nguồn tài liệu chính** | Repo docs hoặc Confluence được chọn có lý do và owner. |
| **Dễ tìm** | README/chỉ mục dẫn đến đúng tài liệu. |
| **Có review** | Thay đổi docs-as-code đi qua PR với phản hồi/kiểm tra. |
| **Theo phiên bản** | Tài liệu kỹ thuật có commit/tag hoặc phạm vi release rõ. |
| **An toàn** | Không lưu secret, không mở quyền ngoài nhu cầu. |
| **Có thể kiểm chứng** | Runbook được diễn tập hoặc rà soát với người dùng đại diện. |
| **Di chuyển có bằng chứng** | Trang legacy từ backup được đối chiếu nội dung/ảnh/link trước khi công bố. |

## 12. Sự cố thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy mục **Wiki** trong Bitbucket Cloud. | Tính năng native đã bị loại bỏ từ 20/08/2026. | Chuyển sang docs-as-code/Confluence; không tìm nút Enable. |
| Hướng dẫn trên mạng bảo vào Repository settings bật Wiki. | Tài liệu đã lỗi thời theo vòng đời sản phẩm. | Đối chiếu thông báo sunset chính thức. |
| Không tải được wiki cũ qua UI/API. | Tính năng đã sunset; endpoint cũ không còn khả dụng. | Tìm bản backup/clone đã lưu và liên hệ support khi cần; không giả định có restore. |
| Repo đã clone nhưng không có tài liệu wiki cũ. | Wiki legacy từng là kho dữ liệu riêng. | Kiểm kê backup wiki riêng, không nhầm repo mã với repo wiki. |
| Link từ README đến trang `docs/` bị 404. | Đường dẫn tương đối sai hoặc file chưa merge. | Đối chiếu vị trí file, branch, case-sensitivity; chạy link check. |
| QA xem Confluence nhưng không mở được mã private. | Quyền Confluence/Jira khác quyền Bitbucket. | Cấp quyền repo đúng phạm vi nếu thực sự cần, không công khai kho. |
| Runbook trong Confluence và Git mâu thuẫn. | Không có một nguồn chịu trách nhiệm cập nhật. | Xác lập source of truth; dùng link thay vì copy nội dung ở nhiều nơi. |
| Trang docs chứa password hoặc token. | Dùng log/config thật trong ví dụ. | Thu hồi credential, xử lý lịch sử và thay bằng placeholder. |
| CI báo lỗi tài liệu nhưng người viết cho rằng “chỉ docs”. | Markdown/link/secret check hoặc script docs lỗi. | Đọc log trên commit PR, sửa đúng lỗi; không bypass merge check tùy tiện. |
| Trang vận hành đúng trên `main` nhưng sai với release cũ. | Link động trỏ phiên bản hiện tại. | Dẫn tới tag/commit SHA của release, bổ sung version note. |
| Người ngoài chỉnh sửa trang wiki thay thế. | Confluence/page permissions hoặc tài khoản bot quá rộng. | Rà soát group, restrictions, tài khoản dịch vụ và audit. |
| Runbook có lệnh gây mất dữ liệu. | Thiếu review chuyên môn và bước cảnh báo/rollback. | Yêu cầu reviewer vận hành, diễn tập trên staging, phân quyền thao tác. |

## 13. Checklist trước khi xuất bản tài liệu dự án

**Tính phù hợp của nền tảng**
- [ ] Đã xác minh loại Bitbucket đang dùng và tình trạng Wiki hiện tại.
- [ ] Đã ghi nhận native Wiki Bitbucket Cloud **không còn được hỗ trợ từ 20/08/2026**.
- [ ] Nếu dùng wiki bên ngoài/plugin, đã xác minh phiên bản, chủ sở hữu và tính năng thật sự có.
- [ ] Đã chọn Confluence, Markdown trong Git hoặc một công cụ được phê duyệt, không phụ thuộc UI cũ.

**Cấu trúc và chất lượng**
- [ ] Có README/trang chủ làm điểm vào.
- [ ] Trang có mục tiêu, người đọc, owner, phạm vi version và liên kết cần thiết.
- [ ] Hướng dẫn kỹ thuật có lệnh an toàn, điều kiện quyền và phương pháp xác minh.
- [ ] Hình, tệp đính kèm, link tương đối/ngoài được kiểm tra.
- [ ] Những quyết định quan trọng có bối cảnh hoặc ADR, không chỉ là “thông lệ”.

**Cộng tác và bảo mật**
- [ ] Người sửa tài liệu có quyền cần thiết và thay đổi được review.
- [ ] Không có token, mật khẩu, private key hoặc dữ liệu khách hàng.
- [ ] Link Jira/Confluence không được nhầm với quyền xem repo private.
- [ ] Bitbucket Pipelines/runbook/runner/webhook có owner và được rà soát theo thay đổi mã.
- [ ] Có cách lưu trữ và chuyển đổi tài liệu cũ, không giả định Wiki Cloud sẽ quay lại.

**Vận hành**
- [ ] Tài liệu được kiểm tra theo release hoặc khi thay đổi quy trình.
- [ ] Có trách nhiệm xử lý phản hồi và cập nhật nội dung lỗi thời.
- [ ] Có đường dẫn từ onboarding và các template PR/issue khi cần.
- [ ] Nhóm đã thử thực hành một runbook hoặc quy trình onboarding.
- [ ] Việc backup/retention và khôi phục được phân công rõ ràng.

## 14. Tài liệu tham khảo

1. [Atlassian — Announcing sunset of Bitbucket Issues and Wikis (cập nhật 20/08/2026)](https://community.atlassian.com/forums/discussion/3193882/announcing-sunset-of-bitbucket-issues-and-wikis). Xác nhận native Wiki/Issue tracker Bitbucket Cloud đã bị gỡ, hướng người dùng tới Confluence/Jira; khuyến nghị backup wiki trước thời hạn.
2. [Atlassian Cloud changes — Sep 14 to Sep 21, 2026](https://confluence.atlassian.com/cloud/blog/2026/09/atlassian-cloud-changes-sep-14-to-sep-21-2026). Ghi nhận các điểm vào Wiki bị xóa khỏi điều hướng và settings.
3. [Atlassian — Create or edit a wiki page](https://support.atlassian.com/bitbucket-cloud/docs/create-or-edit-a-wiki-page/). **Tài liệu lịch sử, đã lỗi thời đối với Bitbucket Cloud hiện tại**; chỉ dùng để hiểu định dạng/trang trong bản backup.
4. [Atlassian — Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/). Tạo repository Git để lưu README và tài liệu Markdown.
5. [Atlassian — Configure repository settings](https://support.atlassian.com/bitbucket-cloud/docs/configure-repository-settings/). Quyền truy cập, branch restrictions và merge checks phục vụ quy trình review tài liệu.
6. [Atlassian — Migration Assistant: What gets migrated](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/). Những giới hạn của dữ liệu/wiki khi chuyển môi trường; cần kiểm tra nguồn backup riêng.
7. [Atlassian Confluence Support](https://support.atlassian.com/confluence-cloud/). Hướng dẫn mới nhất về quản trị space, trang, quyền và xuất dữ liệu.

## 15. Ghi nhớ

**Wiki hữu ích khi có nơi lưu trữ đang được hỗ trợ, người sở hữu và quy trình kiểm tra nội dung.** Với **Bitbucket Cloud từ 20/08/2026**, wiki native đã ngừng hoạt động; không còn thao tác bật wiki như trong hướng dẫn cũ. Với một công cụ wiki khác đang được tổ chức sử dụng, cần xác minh đúng phiên bản và quyền trước khi thao tác. Hai hướng phổ biến hiện nay là **Markdown trong Git (docs-as-code)** để tài liệu theo branch/commit và đi qua PR, hoặc **Confluence** để chia sẻ kiến thức nhiều nhóm. Dù chọn cách nào, hãy có **mục lục, owner, quyền tối thiểu, liên kết Jira/Bitbucket, review, kiểm tra CI và chu kỳ cập nhật**. Tài liệu tốt không chỉ được viết xong mà còn phải tìm được, đúng với phiên bản phần mềm và an toàn khi người khác làm theo.
