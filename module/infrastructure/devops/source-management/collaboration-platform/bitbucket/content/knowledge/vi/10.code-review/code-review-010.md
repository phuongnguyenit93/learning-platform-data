# Tổ chức pull request nhỏ và thống nhất tiêu chí rà soát trong nhóm

## 1. Mục tiêu và phạm vi

Trong Bitbucket Cloud, pull request (PR) là nơi nhóm **so sánh thay đổi, trao đổi về thiết kế và mã nguồn, kiểm thử, phê duyệt và quyết định merge** từ một branch/fork vào nhánh đích. Chất lượng code review không chỉ phụ thuộc năng lực reviewer: một PR quá lớn, thiếu mô tả hoặc gộp nhiều việc không liên quan có thể làm mọi người bỏ sót lỗi, phản hồi chậm và khó rollback.

Bài thuộc chương **Rà soát mã** của module cộng tác phát triển trên Bitbucket. Trọng tâm là thiết kế **PR đủ nhỏ, tập trung vào một mục đích**, đồng thời có **bộ tiêu chí review chung** để thành viên biết khi nào PR đã sẵn sàng, phải kiểm tra gì, cần phản hồi ra sao và điều kiện nào phải thỏa trước khi merge.

Sau bài học, bạn có thể:

1. Giải thích vì sao PR nhỏ, độc lập và có ngữ cảnh giúp giảm chi phí review.
2. Phân biệt kích thước diff với **độ phức tạp và rủi ro** của thay đổi; không áp đặt một giới hạn dòng tuyệt đối cho mọi PR.
3. Chia tính năng lớn thành những PR có thể kiểm chứng riêng, kể cả khi có migration, feature flag hoặc quan hệ phụ thuộc.
4. Viết mô tả PR và tự review trước khi mời reviewer trên Bitbucket Cloud.
5. Thống nhất checklist về tính đúng đắn, test, bảo mật, khả năng bảo trì, hiệu năng, quan sát và ảnh hưởng vận hành.
6. Dùng comments, tasks, approval statuses, default reviewers, CODEOWNERS và merge checks theo quy trình nhóm.
7. Theo dõi phản hồi, xử lý PR lớn/bị chặn và đánh giá kết quả review bằng tiêu chí hợp lý.

> **Phạm vi kỹ thuật:** Bitbucket **Cloud** tại https://bitbucket.org, Git CLI và repository giả định. Các mục cấu hình của Bitbucket có thể đổi vị trí theo giao diện/gói dịch vụ. Hướng dẫn này không tự cấp quyền thao tác trên repo thật; chỉ thực hành các bước ghi/merge trong repository thử nghiệm được cho phép.

## 2. Thế nào là một PR nhỏ và có chất lượng?

Một PR tốt có thể được người khác trả lời bằng một câu ngắn: **“Thay đổi này giải quyết đúng vấn đề gì và có thể xác nhận ra sao?”** Tập trung vào một mục đích thường quan trọng hơn số file hoặc số dòng.

| Đặc tính | PR dễ review | PR khó review |
| --- | --- | --- |
| **Mục đích** | Một sửa lỗi, một bước refactor, một lát cắt chức năng. | Gộp feature, nâng cấp dependency, đổi format và sửa bug khác. |
| **Diff** | Có đường đi logic rõ; file thay đổi có quan hệ. | Hàng nghìn dòng trộn code thật với file sinh tự động. |
| **Độ an toàn** | Có test liên quan và phương án rollback phù hợp. | Code production phức tạp nhưng không có test hoặc bằng chứng. |
| **Ngữ cảnh** | Có issue/link thiết kế, trước–sau và lý do quyết định. | Chỉ ghi “update”, “fix”, “please review”. |
| **Rủi ro** | Nhận diện thay đổi public API, schema, auth và deploy. | Không nói tới migration, bảo mật hoặc tương thích. |
| **Tính độc lập** | Có thể review và merge mà không dựa vào thay đổi chưa được giải thích. | PR B cần PR A nhưng không ghi thứ tự merge hoặc đích PR. |

### 2.1. “Nhỏ” không đồng nghĩa “ít dòng bằng mọi giá”

Một PR chỉ **15 dòng** thay đổi cơ chế xác thực có thể rủi ro hơn PR **300 dòng** bổ sung test và tài liệu. Ngược lại, sửa whitespace ở 1.000 file có thể ít thay đổi hành vi nhưng tạo diff khó theo dõi. Nhóm cần đánh giá đồng thời:

- **Số dòng/file thực chất:** nguồn mã, test và tài liệu nào được chỉnh; các file generated/lockfile có thể đếm riêng.
- **Số mục đích:** chỉ một kết quả hành vi hay có nhiều yêu cầu không liên quan?
- **Mức rủi ro:** dữ liệu, giao dịch, auth, phân quyền, API, migration, production configuration.
- **Khả năng test:** reviewer có thể dựa vào test, ví dụ và bằng chứng chạy được không?
- **Chi phí hiểu ngữ cảnh:** cần đọc bao nhiêu module, quyết định thiết kế và tác động ngược?

Nếu đội muốn có cảnh báo sớm, có thể thử ngưỡng **tham khảo nội bộ** như “PR trên khoảng 300 dòng thay đổi logic hoặc hơn 10–15 file cần giải thích lý do và cân nhắc chia nhỏ”. Đây **không phải giới hạn bắt buộc của Bitbucket** hay một chuẩn chung được chứng minh cho mọi dự án. Sau vài sprint, điều chỉnh theo thời gian review, số lỗi và đặc thù repo.

### 2.2. PR quá nhỏ cũng có nhược điểm

Tránh tách một sửa lỗi thành “đổi một dòng code” và “thêm test” nếu PR code tạm thời làm test hiện hữu thất bại hoặc không có ngữ cảnh để xác minh. **Đơn vị nhỏ nên có thể review và kiểm thử như một thay đổi hợp lý**, không nhất thiết tự triển khai production ngay nhưng cần giải thích trạng thái an toàn khi merge.

**Quy tắc thực dụng:** Một PR có **một mục tiêu rõ**, **diff có thể đọc trong một phiên review hợp lý**, **test thích hợp** và **ảnh hưởng đã được nhận diện**. Nếu không đạt, chia tiếp hoặc nâng chất lượng mô tả.

## 3. Chia yêu cầu lớn thành các PR có thể review

### 3.1. Phân tách theo lát cắt chức năng

Giả sử ticket giả định `PAY-218: ngăn gửi thanh toán trùng`. Đừng đưa trong một PR: đổi API, refactor payment client, thêm retry, nâng thư viện, sửa giao diện và cập nhật tài liệu marketing. Có thể chia:

| PR | Mục đích | Đích và điều kiện an toàn |
| --- | --- | --- |
| **A – Refactor không đổi hành vi** | Tách hàm xử lý request trùng để dễ test. | PR vào `main`/`develop`, test hiện tại phải tiếp tục đạt. |
| **B – Bổ sung test tái hiện** | Test hiện hành vi lỗi, hoặc test kỳ vọng theo chiến lược được phê duyệt. | Nếu test đang đỏ, không merge vào nhánh yêu cầu xanh trừ khi có cách cách ly an toàn. |
| **C – Thêm cơ chế idempotency** | Sửa hành vi chính và test xác nhận. | Feature flag hoặc triển khai tương thích ngược nếu cần. |
| **D – Bổ sung log/metrics/tài liệu vận hành** | Cải thiện khả năng giám sát, hỗ trợ release. | Không đưa secret/payment data vào log. |

Không bắt buộc chính xác 4 PR. Nếu test và fix phải đi cùng để luôn giữ branch xanh, gộp B vào C. Nếu refactor có rủi ro, có thể để refactor sau khi giải quyết sự cố. **Thứ tự phụ thuộc quyết định bởi mức an toàn, không phải nhu cầu đạt chỉ tiêu số PR.**

### 3.2. Các kỹ thuật chia thường dùng

1. **Tách thay đổi cơ học khỏi thay đổi hành vi:** di chuyển/đổi tên file, chuẩn hóa tên hoặc tách hàm trong PR riêng có test giữ nguyên; PR tiếp theo thay logic.
2. **Thay đổi theo lớp có tương thích:** bổ sung API/schema theo kiểu “expand”, chuyển code sang dùng mới, rồi xóa đường cũ theo kiểu “contract” ở PR sau.
3. **Vertical slice nhỏ:** hoàn thành một đường đi của chức năng từ input đến kết quả có thể kiểm chứng, thay vì đẩy toàn bộ UI trước rồi toàn bộ backend sau khi không có điểm kiểm tra.
4. **Feature flag:** merge code mới nhưng chưa bật với người dùng cuối; có kế hoạch bật/tắt, xóa cờ và test cả hai trạng thái.
5. **Chia theo phạm vi lỗi:** xử lý một root cause và test hồi quy liên quan, không ghép những lỗi gần giống nhưng không chung nguyên nhân.
6. **Chia code và tài liệu khi hợp lý:** tài liệu review cho cùng hành vi có thể ở cùng PR; tài liệu dài không liên quan có thể đi sau.

**Cảnh báo migration:** Nếu phải thay schema dữ liệu, thứ tự phát hành phải giữ được tính tương thích giữa phiên bản ứng dụng cũ/mới; không áp dụng quy tắc “mỗi file một PR” khi điều đó tạo ra trạng thái database không an toàn. Cần sơ đồ phụ thuộc, kế hoạch rollback và thử migration trong môi trường phù hợp.

### 3.3. Sơ đồ chia PR theo phụ thuộc

~~~mermaid
flowchart TD
  I["PAY-218: yêu cầu lớn"] --> A["PR A: refactor giữ nguyên hành vi"]
  A --> C["PR C: thay đổi idempotency + tests"]
  C --> D["PR D: metrics + runbook"]
  I --> B["PR B: tài liệu hành vi hoặc test độc lập"]
  B --> Z["Có thể merge theo chính sách riêng"]
  D --> R["Review + CI + release"]
~~~

Đường nối thể hiện **quan hệ có thể phụ thuộc**, không phải Bitbucket tự tạo chuỗi PR. Khi reviewer nhận PR C trước A, phải có mô tả “Depends on PR A” và chỉ rõ branch đích để không review lẫn những commit của A.

## 4. Kiểm tra kích thước và phạm vi bằng Git trước khi tạo PR

Giả sử làm việc trên branch `feature/PAY-218-idempotency`, định mở PR vào `main`. Fetch trước để đối chiếu dữ liệu mới từ remote:

~~~bash
git fetch origin
git branch --show-current
git status
git log --oneline origin/main..HEAD
git diff --stat origin/main...HEAD
git diff --numstat origin/main...HEAD
git diff --check origin/main...HEAD
~~~

Giải thích:

- `origin/main..HEAD` với `git log` hiển thị những commit trên branch hiện tại chưa có ở `origin/main`.
- `origin/main...HEAD` với `git diff` so sánh theo **merge base** với branch hiện tại, gần với ý nghĩa “thay đổi PR đưa vào destination”; ký hiệu ba chấm có cách dùng riêng giữa `git diff` và `git log`.
- `--stat` cho hình dung file và dòng; `--numstat` cho số dòng thêm/xóa theo file; file nhị phân có thể hiển thị dấu `-` thay cho số dòng.
- `--check` kiểm tra một số lỗi whitespace trong diff, **không thay thế test/lint/security scan**.

Xem nội dung thật:

~~~bash
git diff origin/main...HEAD
git diff --name-only origin/main...HEAD
~~~

**Không bao giờ quyết định “PR nhỏ” chỉ bằng `--stat`.** Nếu PR gồm một file YAML ngắn nhưng vô tình thay đổi quyền production, độ rủi ro rất cao. Nếu diff có lockfile do nâng dependency, tách dòng thay đổi sinh tự động và đối chiếu nguyên nhân cập nhật.

### 4.1. Tự phát hiện thay đổi ngoài phạm vi

Trước khi push, author cần trả lời:

- Có file debug, code thử, formatter không liên quan, generated output hoặc secret bị stage nhầm?
- Có commit nào của branch khác xuất hiện do tạo nhánh từ sai điểm?
- Có thay đổi không đi cùng test/hướng dẫn cấu hình?
- Nếu PR đang nhắm vào `develop`, đang đối chiếu với **origin/develop** chứ không phải tự động lấy `main`?
- Có commit lớn chỉ đổi indentation làm che diff logic cần đọc?

Nếu phát hiện thay đổi chưa commit hoặc commit ngoài phạm vi, sửa tại branch được phép. Với nhánh đã chia sẻ, tránh rewrite lịch sử bằng force push tùy tiện; phối hợp reviewer khi phải sửa commit graph.

## 5. Vòng đời chuẩn: từ công việc nhỏ đến PR Ready

~~~mermaid
flowchart LR
  A["Chọn một mục tiêu"] --> B["Tạo branch nhỏ"]
  B --> C["Code + test + tự review"]
  C --> D["Push branch"]
  D --> E{"Đủ ngữ cảnh và test?"}
  E -- "Chưa" --> F["Create as draft"]
  F --> C
  E -- "Rồi" --> G["PR Ready + reviewer"]
  G --> H["Review + tasks + CI"]
  H --> I{"Đạt tiêu chí?"}
  I -- "Chưa" --> C
  I -- "Đạt" --> J["Merge theo quyền + checks"]
~~~

### 5.1. Nhánh và commit

Ví dụ với repository lab đã clone, nhánh mặc định là `main`:

~~~bash
git switch main
git pull --ff-only origin main
git switch -c feature/PAY-218-idempotency
# Chỉnh sửa source và test bằng editor.
git status
git diff --check
git add src/payment/idempotency.ts test/payment/idempotency.test.ts
git diff --cached
git commit -m "fix: prevent duplicate payment request (PAY-218)"
git push -u origin feature/PAY-218-idempotency
~~~

Tên file là ví dụ; thay bằng những file thật và không commit dữ liệu bí mật. Nếu team dùng `develop` làm nhánh tích hợp, thay `main` bằng `develop` ở bước tạo branch, cập nhật và PR đích.

### 5.2. Tạo PR trong Bitbucket Cloud

1. Mở đúng workspace và repository.
2. Chọn **Create → Pull request**.
3. Kiểm tra **Source repository/branch** và **Destination repository/branch**. Với ví dụ, source là `feature/PAY-218-idempotency`, destination là `main`.
4. Viết **Title** mô tả hành vi và mã issue nếu có; điền Description theo mẫu ở phần 6.
5. Chọn reviewer có chuyên môn và quyền truy cập; kiểm tra default reviewers/CODEOWNERS được gợi ý.
6. Xem trước **Diff** và **Commits**. Nếu chưa đủ điều kiện, chọn **Create as draft**; nếu đã Ready, chọn tạo PR thông thường.
7. Mở PR để xác minh branch đích, tài liệu, build và reviewer thực sự đã được gắn.

**Draft khác Ready:** Draft cho phép trao đổi sớm nhưng **không đủ điều kiện merge** cho đến khi chọn **Mark as ready**. Theo tài liệu Bitbucket Cloud, reviewer được thêm vào draft nhận thông báo khi PR chuyển Ready; họ vẫn có thể comment hoặc review draft trước đó. Không đổi Draft sang Ready chỉ để đạt KPI.

Nguồn: [Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/), [Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/).

## 6. Mẫu mô tả PR thống nhất cho nhóm

Không cần mô tả dài với PR 1–2 file đơn giản, nhưng phải đủ để reviewer biết **vì sao** thay đổi và **cách xác minh**. Nhóm có thể lưu mẫu trong quy ước nội bộ, hoặc sử dụng chức năng mô tả mặc định của Bitbucket nếu cấu hình có sẵn. Nội dung dưới đây là mẫu Markdown có thể copy vào Description:

~~~markdown
## Mục đích
- Vấn đề / Jira issue: PAY-218
- Kết quả mong muốn: một yêu cầu thanh toán có cùng idempotency key không tạo giao dịch trùng.

## Thay đổi
- Thêm xử lý idempotency cho đường gọi thanh toán.
- Thêm test lặp lại cùng request ID.
- Ngoài phạm vi: chưa thay đổi giao diện checkout.

## Cách kiểm thử
- [ ] Unit tests: tên lệnh + kết quả
- [ ] Integration test: kịch bản / môi trường đã dùng
- [ ] Trường hợp lỗi/edge case: mô tả

## Rủi ro / vận hành
- Ảnh hưởng API/schema/config/migration:
- Bảo mật hoặc dữ liệu nhạy cảm:
- Feature flag / rollout / rollback:
- Log/metric cần quan sát sau khi merge:

## Phụ thuộc
- PR/issue liên quan: ...
- Cần merge trước PR này: Không / Link + lý do

## Hướng dẫn cho reviewer
- Xem trước file/hàm:
- Câu hỏi thiết kế muốn trao đổi:
- Screenshot hoặc video đã ẩn dữ liệu riêng tư (nếu thay UI):
~~~

Trong thực tế, chỉ đánh dấu checkbox test khi **đã chạy thật**. Nếu test chưa thể thực hiện, ghi rõ “NOT RUN” và lý do; đừng biến ví dụ trong template thành tuyên bố build xanh.

### 6.1. Tiêu đề và nội dung nên cụ thể

| Chưa tốt | Tốt hơn | Vì sao? |
| --- | --- | --- |
| `fix bugs` | `fix: reject duplicate payments (PAY-218)` | Xác định hành vi và issue. |
| `update code` | `refactor: isolate token validation helper` | Nêu thay đổi không nhằm đổi hành vi. |
| `feature` | `feat: add filter by order status (APP-317)` | Reviewer biết phạm vi tính năng. |
| `tests` | `test: cover expired checkout session` | Cho biết kịch bản test. |

Không đặt dữ liệu khách hàng, credential hoặc sự cố bảo mật chưa được phép công khai vào tiêu đề/branch/ảnh chụp. Jira key chỉ dùng khi issue được phép liên kết và phản ánh đúng công việc.

## 7. Checklist tiêu chí code review của nhóm

Checklist thống nhất là **công cụ hỗ trợ suy xét**, không phải danh sách đánh dấu để “đạt đủ rồi thôi”. Các mục dưới đây nên được nhóm điều chỉnh theo loại ứng dụng và mức rủi ro.

### 7.1. Bảng tiêu chí cốt lõi

| Nhóm tiêu chí | Reviewer hỏi gì? | Bằng chứng mong muốn |
| --- | --- | --- |
| **Mục đích và phạm vi** | PR giải quyết đúng issue? Có thay đổi ngoài phạm vi không? | Mô tả, diff, liên kết issue, lý do thiết kế. |
| **Correctness** | Logic đúng với input bình thường, edge case và failure? | Test, mô tả hành vi, trường hợp lỗi. |
| **API/compatibility** | Có phá hợp đồng API, schema, client cũ, migration? | Contract tests, compatibility plan, tài liệu API. |
| **Security/privacy** | Có lộ secret/PII, sai authz/authn, injection, unsafe deserialization? | Review trust boundary, secret scan, test quyền. |
| **Reliability** | Retry, timeout, idempotency, transaction và rollback có hợp lý? | Test lỗi, load/concurrency nếu liên quan, thiết kế failure. |
| **Performance** | Có N+1 query, memory leak, blocking call, vòng lặp tốn tài nguyên? | Profiling/benchmark khi thay đổi nhạy hiệu năng. |
| **Maintainability** | Tên, cấu trúc, phức tạp và mức trùng lặp có chấp nhận được? | Code dễ hiểu, trách nhiệm rõ, ít hidden behavior. |
| **Testability** | Test mới bao phủ thay đổi? Test có ổn định và có thể tái hiện? | Unit/integration/e2e phù hợp, CI status. |
| **Observability** | Có đủ log/metric/trace để nhận biết lỗi, không ghi dữ liệu nhạy cảm? | Ví dụ log an toàn, dashboard và alert nếu cần. |
| **Operations** | Có feature flag, migration, deployment order, rollback, tài liệu vận hành? | Release plan, runbook, môi trường kiểm thử. |
| **Review hygiene** | PR nhỏ, mô tả đủ, diff không nhiễu và đúng branch đích? | `git diff`, mô tả, danh sách file. |

### 7.2. Tiêu chí theo loại PR

- **UI/frontend:** keyboard navigation, trạng thái loading/error, responsive, accessibility, i18n, screenshot đã che dữ liệu riêng.
- **Backend/API:** validation, authz, versioning, concurrency/idempotency, timeout, retry, observability.
- **Database/migration:** tương thích hai chiều khi rolling deploy, index, lock, dữ liệu lớn, kế hoạch khôi phục.
- **IaC/CI/CD:** phạm vi permission, secret scope, runner trust, artifact integrity, environment separation, rollback và chi phí.
- **Dependency update:** lý do version, CVE liên quan, lockfile, transitive dependencies, test compatibility.
- **Refactor:** xác nhận **không đổi hành vi** hoặc liệt kê ngoại lệ, tránh lẫn thay đổi chức năng khó review.
- **Docs/test:** đúng ví dụ, tính tái lập, link chính thức, không để token/host production thật trong tài liệu.

Không nên yêu cầu mọi PR chạy performance benchmark hay penetration test nếu không liên quan. Nhưng các PR thay đổi quyền truy cập, xử lý tiền hay dữ liệu riêng tư cần người có chuyên môn đánh giá **khắt khe hơn**, dù diff rất nhỏ.

### 7.3. Mức độ của phản hồi

Nhóm nên phân biệt:

| Nhãn nội bộ | Ý nghĩa | Cách ứng xử |
| --- | --- | --- |
| **BLOCKER** | Sai correctness, rủi ro bảo mật, làm hỏng tương thích, thiếu test quan trọng hoặc vi phạm yêu cầu bắt buộc. | Ghi rõ rủi ro và điều kiện cần sửa, tạo Task khi phù hợp. |
| **MAJOR** | Chưa đủ cơ sở bảo trì/hiệu năng/khả năng test, có thể gây lỗi đáng kể. | Thảo luận, yêu cầu sửa hoặc ghi nhận quyết định có lý do. |
| **SUGGESTION** | Cách cải thiện hữu ích nhưng không bắt buộc trước merge. | Dùng lời lẽ rõ “gợi ý, không chặn” và lý do. |
| **NIT** | Vấn đề trình bày nhỏ đã được formatter/linter hoặc chuẩn nhóm đề cập. | Ưu tiên công cụ tự động và không kéo dài review vì sở thích cá nhân. |
| **QUESTION** | Cần hiểu logic/quyết định, chưa phải khẳng định có lỗi. | Hỏi trung lập và dẫn ví dụ để author giải thích. |

Đây là **nhãn quy ước của nhóm**, không phải những trạng thái review mặc định mang tên như vậy trong Bitbucket. Trong Bitbucket, author/reviewer còn có các trạng thái review và Task riêng; chỉ khi cấu hình merge checks liên quan, chúng mới có ảnh hưởng tự động tới khả năng merge.

## 8. Cách reviewer thực hiện một phiên rà soát hiệu quả trên Bitbucket

### Bước 1 — Đọc câu chuyện trước khi đọc từng dòng

Mở PR từ **Your work → Pull requests to review** hoặc trang **Pull requests** của repo. Xem Title, Description, Jira/issue, source/destination, diff size và test report. Nếu thiếu thông tin để đánh giá, yêu cầu tác giả bổ sung trước khi review chi tiết.

### Bước 2 — Chọn đường đọc diff

Trên **Files changed**, Bitbucket Cloud cung cấp file tree, diff theo từng file, bộ lọc và các lựa chọn hiển thị. Reviewer có thể:

- Đọc thay đổi logic chính trước, test và tài liệu sau; hoặc đọc test trước nếu đó là cách hiểu requirement nhanh hơn.
- Chuyển giữa **unified/side-by-side**, syntax highlight và chế độ whitespace phù hợp.
- Xem **Commits** để hiểu lịch sử thay đổi; đối chiếu thay đổi sau lần review trước.
- Dùng **Mark as viewed** để đánh dấu file đã đọc. Khi commit mới thay đổi file đó, Bitbucket **reset trạng thái Viewed** để reviewer biết cần xem lại.
- Xem comment **resolved/unresolved/outdated** nếu diff đã thay đổi khiến comment cũ không còn nằm ở dòng hiện tại.

Đánh dấu Viewed **không tương đương phê duyệt PR**; cần kết luận review riêng.

### Bước 3 — Đưa phản hồi cụ thể, có thể hành động

Trong **Files changed**, chọn dòng/file để comment. Với nhiều góp ý, có thể dùng **Start review**, thêm các comment và Task rồi **Finish Review** để gửi một lượt review thay vì tạo nhiều thông báo rời rạc.

Ví dụ bình luận hữu ích:

> **BLOCKER —** Đường xử lý khi request timeout hiện retry nhưng chưa dùng idempotency key. Hai request đồng thời có thể tạo giao dịch trùng. Có thể bổ sung test gọi cùng key hai lần và đảm bảo chỉ một transaction được ghi không?

Ví dụ không hiệu quả:

> “Đoạn này dở. Viết lại đi.”

Mẫu bình luận tốt nêu **vị trí, quan sát, tác động, tình huống tái hiện và hành động cụ thể**. Khi chỉ là một ưu tiên về phong cách, ghi “Suggestion/Nit” thay vì tạo cảm giác chặn merge.

### Bước 4 — Dùng Task cho việc bắt buộc sửa

Bitbucket cho phép tạo **Tasks** từ comment hoặc ở mức PR. Với vấn đề bắt buộc, reviewer tạo task diễn đạt rõ **đầu ra cần đạt**; author sửa code rồi báo lại để xác nhận. Các comment trao đổi hoặc câu hỏi chưa chắc phải thành task.

Phải kiểm tra **unresolved tasks** trước merge nếu nhóm có điều kiện “No unresolved pull request tasks”. Không đánh dấu resolved chỉ để bỏ cảnh báo; người phụ trách cần xác nhận nội dung thực sự đã sửa.

### Bước 5 — Kết thúc review

Tùy trạng thái và UI:

- **Approve** khi đủ cơ sở tin rằng PR đáp ứng tiêu chí, kể cả khi còn một số gợi ý không chặn merge.
- **Request changes** khi có vấn đề cần sửa trước khi sẵn sàng; nêu Task và điều kiện cần xác minh lại.
- **Comment/trao đổi** khi chưa đủ thông tin kết luận hoặc đang muốn hỏi tác giả.

Khi author thêm commit mới, reviewer cần xem lại **các file liên quan và kết quả build trên commit mới nhất**. Approval cũ không tự bảo đảm nội dung mới an toàn. Nhóm cần quy định khi nào reviewer phải re-review hoặc approvals cũ bị reset theo cài đặt thực tế.

Nguồn: [Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/), [Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/).

## 9. Phân vai và chọn reviewer phù hợp

### 9.1. Trách nhiệm của tác giả, reviewer và người merge

| Vai trò | Trước review | Trong review | Trước merge |
| --- | --- | --- | --- |
| **Author** | Chia scope, tự review, mô tả, test, chọn đúng đích và người review. | Phản hồi, sửa code, giữ Task và tài liệu cập nhật. | Xác nhận nhánh đích, build, migration/rollback. |
| **Reviewer** | Kiểm tra ngữ cảnh, quyền và khối lượng PR. | Phân tích correctness, security, design; nêu phản hồi có thể hành động. | Chỉ approve khi đã xem thay đổi liên quan; thông báo rủi ro còn lại. |
| **Domain owner** | Xác định phần mã có yêu cầu chuyên biệt. | Review thay đổi trong phạm vi sở hữu. | Kiểm tra quyết định API/schema/auth/infra có đúng nguyên tắc. |
| **CI/DevOps owner** | Cấu hình kiểm tra phù hợp. | Chẩn đoán build lỗi, test flakiness, quyền runner. | Xác minh build/deploy gate, secret và release plan. |
| **Merge/release owner** | Biết branch policy và chiến lược merge. | Theo dõi checks, giải quyết blocker. | Merge theo quyền/strategy, đối chiếu SHA/release record khi cần. |

Tránh “review bởi ai cũng được” khi PR liên quan tới bảo mật, database hoặc hệ thống vận hành có rủi ro. Một reviewer biết toàn bộ ngữ cảnh đôi khi tốt hơn thêm nhiều reviewer không đủ chuyên môn; mặt khác, thay đổi lớn về kiến trúc nên có góc nhìn của owner phù hợp.

### 9.2. Default reviewers và CODEOWNERS trong Bitbucket Cloud

Theo Atlassian:

- **Default reviewers** có thể được đặt trong **Repository settings**, giúp tự gợi ý/thêm người thường xuyên review PR.
- **CODEOWNERS** được khai báo tại **`.bitbucket/CODEOWNERS` ở gốc repository** để gợi ý reviewer dựa vào đường dẫn file thay đổi. Quy tắc lấy từ **destination branch** của PR.
- Default reviewers và code owners có thể **cùng tham gia**, không phải một cơ chế thay thế tuyệt đối cho cơ chế kia.
- Người được gợi ý vẫn cần đúng quyền truy cập; tự động thêm reviewer không thay thế merge checks về approvals hoặc quyết định chuyên môn.

**Ví dụ ý tưởng:** Nhóm backend chịu trách nhiệm `src/payment/`, nhóm DevOps chịu trách nhiệm `infra/`. Một PR sửa đồng thời hai vùng cần được xem lại **phạm vi PR có nên tách** trước khi chỉ bổ sung cả hai nhóm vào reviewers.

Khi cấu hình CODEOWNERS thực tế, dùng cú pháp và định danh Bitbucket Cloud chính xác theo tài liệu; thứ tự quy tắc có thể ảnh hưởng rule cuối cùng khớp. Không tự sao chép nguyên file CODEOWNERS của nền tảng Git khác mà chưa kiểm tra cú pháp tương thích.

Nguồn: [Set up and use code owners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/).

## 10. Chuẩn hóa bằng branch restrictions, merge checks và Pipelines

Việc có checklist thủ công chưa bảo đảm ai cũng tuân thủ. Nhóm có thể đưa một phần các yêu cầu khách quan vào cấu hình Bitbucket.

### 10.1. Hai công cụ dễ nhầm

| Cơ chế | Mục đích | Ví dụ |
| --- | --- | --- |
| **Branch restrictions** | Giới hạn **ai có thể push, merge, xóa hoặc thay đổi** nhánh theo quyền và rule. | Không cho developer push trực tiếp vào `main`; chỉ maintainer được merge. |
| **Merge checks** | Xét **điều kiện trạng thái PR** trước merge. | Tối thiểu approvals, không còn Task, build thành công, không có request changes. |

Trong Bitbucket Cloud, vào **Repository settings → Branch restrictions** hoặc khu vực tương đương ở project để chọn nhánh/pattern, quyền và merge checks. Với nhiều repo dùng chung chuẩn, cân nhắc policy cấp project theo quyền admin phù hợp.

### 10.2. Một bộ merge checks phù hợp cho repo lab

| Check | Ý nghĩa | Giới hạn cần hiểu |
| --- | --- | --- |
| **Minimum number of approvals** | Yêu cầu số approvals tối thiểu từ reviewer. | Approval của **tác giả PR không được tính** vào số approvals để check đạt. |
| **Minimum approvals from default reviewers** | Có phản hồi từ người review mặc định. | Đảm bảo default reviewers được cấu hình đúng và đang có quyền. |
| **No changes requested** | Không còn reviewer ở trạng thái yêu cầu sửa. | Author phải giải quyết vấn đề, mời re-review khi cần. |
| **No unresolved tasks** | Không còn việc bắt buộc đang mở trên PR. | Không resolve task hình thức để cho qua. |
| **Successful builds for latest commit** | CI kiểm tra trạng thái mới nhất, không chỉ commit cũ. | Cần thiết lập Pipelines/CI và status thật; chú ý pending/failed builds. |
| **Maximum commits behind destination** | Giới hạn mức branch bị bỏ sau đích. | Đồng bộ phải xử lý conflict và chạy lại test. |

**Phân biệt recommend với enforce:** Atlassian mô tả merge checks có thể chỉ **cảnh báo** ở những gói/cấu hình không có cơ chế chặn bắt buộc. Với gói và tùy chọn phù hợp, chẳng hạn **Premium + Prevent a merge with unresolved merge checks**, chúng mới có thể ngăn merge chưa đạt. Do đó, không đánh dấu hệ thống “đã bảo vệ” chỉ vì thấy checkbox check được bật; phải kiểm thử hành vi trong repo lab.

Nguồn: [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/).

### 10.3. Pipeline và runner hỗ trợ chứ không thay review

Bitbucket Pipelines hoặc CI ngoài có thể chạy:

- **Lint/format/type check:** bắt lỗi cú pháp/quy ước mà reviewer không nên lặp lại thủ công.
- **Unit/integration tests:** xác minh logic, edge cases và thay đổi giao tiếp giữa module.
- **Security/dependency scan:** hỗ trợ phát hiện rủi ro, không thay review về trust boundary và nghiệp vụ.
- **Migration/contract tests:** xác minh tương thích dữ liệu/API khi thay đổi có rủi ro.
- **Build/container scan:** kiểm tra artifact và dependency theo chính sách.

Nếu có self-hosted runner, xác nhận runner đủ quyền và chạy trong môi trường tin cậy; mã PR từ fork hoặc contributor chưa được tin cậy có thể có rủi ro khi được chạy cùng secret hoặc credentials production. Không tạo pipeline chạy deployment production chỉ để chứng minh PR xanh.

**Webhook** có thể thông báo khi PR mở, cập nhật, approve hoặc merge tới công cụ ngoài, nhưng không nên để webhook đơn lẻ trở thành dấu hiệu “PR đã được review đúng”. Dashboard cần đối chiếu trạng thái từ Bitbucket và xử lý trùng lặp/retry của sự kiện.

## 11. Điều phối review: ưu tiên, thời gian phản hồi và giảm bottleneck

### 11.1. Đặt kỳ vọng phản hồi hợp lý

Nhóm nên tự định ra **service level objective** cho review. Ví dụ nội bộ, **không phải cam kết mặc định của Bitbucket**:

| Loại PR | Mức ưu tiên tham khảo | Cách xử lý |
| --- | --- | --- |
| Hotfix production | Khẩn cấp theo quy trình incident | Ưu tiên reviewer có chuyên môn; có backup; ghi lại ngoại lệ. |
| PR chặn release | Cao | Thông báo release owner; kiểm tra test và blocker sớm. |
| PR feature Ready nhỏ | Bình thường | Có phản hồi đầu tiên trong ngày làm việc kế tiếp nếu lịch nhóm cho phép. |
| PR Draft | Không tính backlog review chính thức | Author cập nhật tình trạng; reviewer có thể góp ý sớm khi được mời. |
| Refactor/docs không chặn | Theo kế hoạch sprint | Phân reviewer phù hợp và tránh làm gián đoạn hotfix. |

**Không nên đo thời gian bắt đầu review từ lúc PR Draft được tạo** rồi kết luận reviewer chậm. Cần biết thời điểm Ready và múi giờ/ngày làm việc, nghỉ phép, tải công việc của người review.

### 11.2. Quy tắc phối hợp khi reviewer bận

1. Mời **số người cần thiết** theo ownership và mức rủi ro, tránh tag cả nhóm theo thói quen.
2. Nếu reviewer được giao vắng mặt, nhờ maintainer thay người có chuyên môn tương đương.
3. Trước buổi review, author cung cấp ngữ cảnh, test và nơi nên xem trước; không yêu cầu reviewer tự đoán vấn đề.
4. Với PR khó, hẹn phiên thảo luận ngắn để làm rõ thiết kế, nhưng **ghi lại quyết định và test trong PR**.
5. Khi author phản hồi, đánh dấu rõ comment nào đã sửa, comment nào là lựa chọn thiết kế có giải thích.
6. Không spam mention hoặc tăng số reviewer chỉ để lấy đủ approval; cần đảm bảo người approve đã xem nội dung.

### 11.3. Những chỉ số nên theo dõi

| Chỉ số | Dùng để cải thiện điều gì? | Không nên suy ra |
| --- | --- | --- |
| **PR size distribution** | Phát hiện PR thường xuyên quá lớn hoặc dư file. | Không đánh giá chất lượng chỉ bằng số dòng. |
| **Time to first meaningful review** | Khả năng phản hồi sau khi PR Ready. | Không phê bình cá nhân dựa vào chỉ số thô. |
| **Review cycle count** | Có thiếu test/description khiến PR phải sửa đi sửa lại? | Nhiều vòng không nhất thiết nghĩa là reviewer khó tính. |
| **PR age / stale count** | Tìm PR bị bỏ quên hoặc chờ quyết định. | Không trộn PR Draft với Ready. |
| **Escaped defects** | Xem lỗi xuất hiện sau merge có thể được ngăn bằng test/review không. | Không quy mọi lỗi cho reviewer đã approve. |
| **Rework/rollback** | Cải thiện phạm vi, test và kế hoạch release. | Không dùng làm xếp hạng từng tác giả. |

Nhìn xu hướng **ở mức nhóm và bối cảnh thay đổi**, vì PR security/migration đương nhiên khác PR sửa tài liệu. Tốc độ review không được đánh đổi bằng approve hình thức.

## 12. PR phụ thuộc nhau (stacked PR) và cách tránh diff phình to

### 12.1. Stacked PR là gì?

Khi PR C cần code refactor trong PR A mà A chưa merge, author đôi khi tạo branch C **từ branch A**, thay vì từ `main`. Nếu PR C đặt destination là `main`, Bitbucket sẽ hiển thị **cả commit của A và C**, khiến reviewer đọc trùng hoặc nhầm phạm vi. Giải pháp là **xem trước quan hệ phụ thuộc và đặt destination phù hợp**.

Ví dụ:

~~~text
main
  └── feature/PAY-218-refactor          (PR #101 -> main)
          └── feature/PAY-218-idempotency  (PR #102 -> feature/PAY-218-refactor)
~~~

**PR #102 nên mô tả rõ “Depends on PR #101”**. Khi xem diff, reviewer chỉ thấy phần thay đổi từ branch C so với parent branch A nếu hai nhánh còn cùng quan hệ và destination đúng.

### 12.2. Quy trình Git minh họa

~~~bash
git switch main
git pull --ff-only origin main
git switch -c feature/PAY-218-refactor
# Sửa/commit phần refactor, sau đó:
git push -u origin feature/PAY-218-refactor

git switch -c feature/PAY-218-idempotency
# Sửa/commit phần hành vi và tests, sau đó:
git push -u origin feature/PAY-218-idempotency
~~~

Trên Bitbucket:

1. **PR #101:** Source `feature/PAY-218-refactor` → Destination `main`.
2. **PR #102:** Source `feature/PAY-218-idempotency` → Destination `feature/PAY-218-refactor`.
3. Trong PR #102, ghi rõ dependency và link PR #101; reviewer xem **chỉ phần tăng thêm**, vẫn kiểm tra hệ quả tổng thể.
4. Merge #101 trước; sau đó **cập nhật destination của #102 về `main` theo hướng dẫn và trạng thái Bitbucket thực tế**, rồi kiểm tra lại diff, commit và test.

### 12.3. Đặc biệt chú ý khi parent PR dùng Squash

Khi PR #101 được **Squash merge**, `main` có một commit mới khác với các commit gốc của branch A. Branch C vẫn có lịch sử chứa commit A cũ nên sau khi đổi destination, diff hoặc commit list có thể trông như đưa A lên lại. **Không tự động kết luận rằng C có thể merge sạch**.

Các hướng xử lý:

- Với parent merge không đổi commit gốc theo chiến lược thích hợp, thử cập nhật đích rồi đọc kỹ diff.
- Khi history lệch do squash, trong bản clone của **branch cá nhân**, cân nhắc dựng branch mới từ `main` và **cherry-pick chỉ commit riêng của C** sau khi xác định SHA; mở PR mới nếu việc cập nhật PR cũ gây rủi ro.
- Có thể rebase branch C trên `main` nếu team quen quản lý rewrite history, nhưng với branch đã được reviewer/đồng đội dùng cần phối hợp và không force push tùy tiện.
- Sau mọi thay đổi base, chạy lại test, xác minh source/destination, review lại các dòng đã thay đổi.

**Không xây một stack quá sâu** chỉ để mỗi PR có rất ít dòng. Nếu 5–6 PR phải merge theo một thứ tự phức tạp và reviewer khó hiểu bối cảnh, cân nhắc gộp một số PR thành một đơn vị có ý nghĩa hơn.

## 13. Ví dụ áp dụng đầy đủ: PR sửa thanh toán trùng

**Bối cảnh:** Nhóm sở hữu repository private `engineering-demo/checkout-api`. Một lỗi làm khách hàng có thể gửi hai request thanh toán cùng lúc. Developer muốn bổ sung idempotency nhưng phát hiện module thanh toán đang quá phức tạp.

### 13.1. Kế hoạch review của nhóm

| Giai đoạn | PR | Tiêu chí review | Người review |
| --- | --- | --- | --- |
| 1 | `refactor: isolate payment request handler` | Không đổi behavior; test cũ xanh; không đổi API/schema. | Backend owner. |
| 2 | `fix: deduplicate payment requests (PAY-218)` | Correctness, concurrency, idempotency, test 2 request đồng thời. | Backend owner + payment domain reviewer. |
| 3 (nếu cần) | `ops: add safe payment dedup metrics` | Không log PII/token, alert và rollback phù hợp. | Backend + DevOps owner. |

Nếu refactor chưa được review mà hotfix cần gấp, nhóm có thể ưu tiên **PR sửa tối thiểu không phụ thuộc refactor**. Chia PR là kỹ thuật hỗ trợ review, không phải lý do làm chậm xử lý incident.

### 13.2. Mẫu checklist review cho PR chính

~~~text
PR: fix: deduplicate payment requests (PAY-218)
Source: feature/PAY-218-idempotency
Destination: main

[ ] Mô tả giải thích các request có cùng key được xử lý ra sao.
[ ] Đã xem diff, commit, file config và các thay đổi ngoài phạm vi.
[ ] Có test cho request đầu, request lặp và hai request đồng thời.
[ ] Có đường xử lý lỗi DB/timeout/retry phù hợp; không nhân đôi side effect.
[ ] Không log payment secret, token hay dữ liệu cá nhân nhạy cảm.
[ ] Test CI trên commit cuối cùng đạt; không có task bắt buộc chưa giải quyết.
[ ] Reviewer được chỉ định có chuyên môn backend/payment.
[ ] Có kế hoạch rollout/rollback và quan sát lỗi sau release nếu cần.
[ ] Destination và merge strategy đúng chính sách repository.
~~~

### 13.3. Một cuộc trao đổi review hiệu quả

**Reviewer:** “Trong trường hợp hai request cùng khóa đi vào trước khi transaction đầu commit, đoạn check tồn tại rồi insert có thể đua nhau. Đây là blocker vì có thể ghi hai thanh toán. Đề xuất dùng ràng buộc unique và test concurrency.”

**Author:** “Đã thêm unique constraint theo khóa nghiệp vụ, bắt trường hợp duplicate key và test chạy đồng thời. Commit mới đã push; mời review lại phần SQL và service.”

**Reviewer:** “Đã xem commit mới và kết quả test; không còn blocker. Tôi approve; còn gợi ý đổi tên metric có thể để issue follow-up.”

Đây là **hội thoại minh họa**, không đại diện cho một giải pháp DB cụ thể; lựa chọn constraint, transaction và idempotency phải đúng theo stack và hệ thống thực tế.

## 14. Các tình huống sai thường gặp

| Tình huống | Dấu hiệu | Cách cải thiện |
| --- | --- | --- |
| PR có hàng nghìn dòng formatter xen logic | Reviewer khó phân biệt code quan trọng. | Tách thay đổi cơ học thành PR riêng, định dạng bằng tool tự động. |
| Một PR chứa ba Jira issue không liên quan | Mô tả dài, nhiều reviewer, khó rollback. | Chia theo mục đích và phụ thuộc; giữ test tương ứng. |
| PR cực nhỏ nhưng không chạy được | Test đỏ, schema mới không tương thích code cũ. | Gộp thành lát cắt hoạt động an toàn hoặc dùng expand/contract và feature flag. |
| PR mở với tiêu đề “update” | Reviewer phải tự suy mục tiêu. | Viết Description theo mẫu, link issue và test. |
| Reviewer chỉ comment style | Logic/rủi ro không được kiểm tra. | Đưa lint/format vào CI, dùng checklist correctness/security. |
| Task được resolve trước khi sửa code | Merge check có thể vượt qua dù lỗi còn tồn tại. | Đọc diff mới, kiểm chứng fix rồi mới resolve. |
| Approval cấp cho commit cũ | Author đã push thay đổi sau lần review. | Review các file thay đổi kể từ lần trước và xác nhận lại build. |
| Default reviewers quá nhiều | Chờ nhiều người, thiếu người thực sự chịu trách nhiệm. | Chọn owner phù hợp, điều chỉnh CODEOWNERS và tải review. |
| Draft bị đếm là PR chậm review | Báo cáo thời gian review sai. | Tách Draft/Ready, tính SLO từ thời điểm sẵn sàng. |
| PR phụ thuộc bị đổi đích sai | Diff có commit lặp hoặc file ngoài phạm vi. | Kiểm tra graph/diff, xử lý squash/rebase/cherry-pick có kiểm soát. |
| Build xanh nhưng vẫn có lỗi phân quyền | CI không test trust boundary/authorization. | Thêm test và reviewer đúng domain, không coi build là bảo chứng tuyệt đối. |
| Tắt branch restriction để merge gấp | Kiểm soát của nhóm bị suy yếu. | Dùng quy trình ngoại lệ incident có phê duyệt và bằng chứng. |
| Reviewer không có quyền truy cập repo | Không mở được PR hoặc comment. | Kiểm tra membership/permissions, không chia sẻ credential. |
| PR có hình ảnh/log chứa secret | Nguy cơ dữ liệu nhạy cảm bị lan truyền. | Thu hồi/rotate secret nếu lộ, xóa/chỉnh theo quy trình và kiểm tra lịch sử. |

## 15. Bài thực hành: Chuyển một PR lớn thành các PR review được

**Môi trường:** Một repository **lab** trong Bitbucket Cloud, ví dụ `training-team/payment-lab`, có nhánh `main` ổn định và một yêu cầu `PAY-218` giả định. Người hướng dẫn chuẩn bị một diff gồm ba nhóm: đổi tên hàm thanh toán, sửa logic chống thanh toán trùng và thêm metric/log.

### Phần A — Đánh giá scope

1. Xem `git diff --stat origin/main...HEAD` và `git diff origin/main...HEAD`.
2. Liệt kê những file/commit thuộc refactor, thay đổi hành vi và observability.
3. Mô tả rủi ro của từng nhóm thay đổi; chỉ rõ test nào cần đi cùng code.
4. Đề xuất hai hoặc ba PR có thể review riêng, có thứ tự phụ thuộc nếu cần.
5. Giải thích khi nào phải gộp test với code để nhánh đích luôn xanh.

### Phần B — Tạo PR nhỏ

1. Tạo branch cho **PR refactor** từ nhánh đúng, chỉ thay file liên quan và test bảo đảm không đổi hành vi.
2. Push branch, tạo PR trên Bitbucket, điền Description theo mẫu.
3. Tự review Files changed, ghi số file/dòng thay đổi và lập luận vì sao PR đủ nhỏ.
4. Nếu PR tiếp theo phụ thuộc refactor chưa merge, tạo branch tiếp theo từ branch refactor và mở PR hướng vào **branch refactor**; ghi dependency rõ.
5. Hoàn thành nội dung thay đổi hành vi và test; đưa PR vào trạng thái Ready khi đủ điều kiện.

### Phần C — Reviewer dùng checklist

1. Một thành viên được cấp quyền vào **Your work → Pull requests to review**, đọc Description và diff.
2. Đánh dấu file đã xem, tạo ít nhất một comment **QUESTION** và một Task **BLOCKER** hợp lý **chỉ khi bài lab có lỗi có thật**.
3. Author trả lời, thêm commit và chạy test; reviewer xem lại phần changed since last review.
4. Kiểm tra merge checks cho approvals, unresolved tasks và build. Phân biệt cảnh báo với enforcement.
5. Chỉ merge trong repo lab khi quyền và checks cho phép, hoặc ghi **NOT MERGED – thiếu điều kiện**.

### Phần D — Đánh giá và cải tiến quy ước

1. Ghi thời gian từ Ready tới phản hồi review đầu và số vòng review trong lab.
2. Xác định một điểm trong Description/checklist còn gây hỏi đi hỏi lại.
3. Đề xuất một cải tiến: template, lint, test, CODEOWNERS hoặc chia scope.
4. Không dùng dữ liệu một lần thực hành để xếp hạng năng lực reviewer/cá nhân.

**Mẫu báo cáo:**

~~~text
Workspace / Repository: ...
Issue / mục tiêu: ...
Branch nguồn / đích: ...
Danh sách PR và quan hệ phụ thuộc: ...
Thống kê file/dòng thực chất của từng PR: ...
Lý do chọn cách chia: ...
Test đã chạy và trạng thái thực tế: ...
Reviewer theo domain: ...
Các tiêu chí có rủi ro cao: ...
Comment / Task được tạo: ...
Kết quả sau khi author cập nhật: ...
Merge checks: recommend / enforce / không áp dụng
Ready time / first meaningful review: ...
Kết quả merge: Merged / Not merged / Blocked
Bài học hoặc quy ước cần cập nhật: ...
~~~

### Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| **Phạm vi** | PR có một mục tiêu, loại bỏ thay đổi không liên quan và có bối cảnh đủ hiểu. |
| **Kích thước** | Giải thích được vì sao diff có thể review, không chỉ nêu số dòng. |
| **Tính an toàn** | Test/hành vi/rollout phù hợp, không tạo trạng thái trung gian nguy hiểm. |
| **Mô tả** | Có mục đích, test, rủi ro, dependency, next steps cho reviewer. |
| **Review** | Dùng comment và Task có thể hành động, phân biệt blocker với suggestion. |
| **CI và quyền** | Kiểm tra đúng build/checks/branch restrictions; không bypass khi lỗi. |
| **Phụ thuộc** | Với stacked PR, đích so sánh hợp lý, tránh diff lẫn của parent. |
| **Hậu kiểm** | Ghi quyết định và cải tiến quy trình, không chia sẻ dữ liệu nhạy cảm. |

## 16. Tổng kết

- **PR nhỏ, đủ ngữ cảnh và có thể kiểm chứng** tốt hơn PR chỉ “ít dòng” nhưng thiếu test hoặc tách không an toàn.
- Chia yêu cầu theo **mục đích, rủi ro, lát cắt chức năng và quan hệ phụ thuộc**; tách refactor khỏi đổi hành vi nếu phù hợp.
- Author cần **tự review**, đưa test/rủi ro/rollback vào Description và dùng **Draft** khi chưa Ready.
- Reviewer cần thống nhất tiêu chí **correctness, bảo mật, compatibility, test, hiệu năng, maintainability và vận hành**; phản hồi cụ thể, lịch sự và có phân loại mức độ.
- Bitbucket cung cấp **Files changed, Viewed, comments/tasks, Start review/Finish Review, CODEOWNERS/default reviewers và merge checks** để hỗ trợ quy trình; chức năng nào được enforce phải kiểm tra theo gói/cấu hình thực tế.
- Với stacked PR, phải kiểm tra **destination branch, diff sau parent merge và chiến lược Squash** để không gộp nhầm thay đổi.
- Dùng dữ liệu review để **cải thiện quy trình nhóm**, không lấy số PR, số dòng hoặc thời gian phản hồi đơn lẻ làm thước đo cá nhân.

## Tài liệu tham khảo chính thức

- [Atlassian — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/)
- [Atlassian — Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Atlassian — Draft pull requests](https://support.atlassian.com/bitbucket-cloud/docs/draft-pull-requests/)
- [Atlassian — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/)
- [Atlassian — Set up and use code owners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Git — git-diff documentation](https://git-scm.com/docs/git-diff)
