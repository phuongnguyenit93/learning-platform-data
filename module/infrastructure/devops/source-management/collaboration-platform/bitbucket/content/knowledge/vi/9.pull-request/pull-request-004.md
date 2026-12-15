# Viết tiêu đề và mô tả pull request với mục đích, phạm vi và bằng chứng kiểm tra

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết **tiêu đề pull request (PR)** ngắn gọn nhưng thể hiện rõ thay đổi có ý nghĩa với người đọc.
2. Soạn **mô tả PR** trả lời ba câu hỏi cốt lõi: **Vì sao cần thay đổi? Thay đổi những gì và đến đâu? Đã kiểm tra ra sao?**
3. Đính kèm bằng chứng kiểm tra đáng tin cậy: lệnh đã chạy, kết quả thực tế, trạng thái Bitbucket Pipelines, ảnh chụp hoặc liên kết kiểm thử phù hợp.
4. Nêu rõ phần **không nằm trong phạm vi**, rủi ro, ảnh hưởng tới API/dữ liệu/bảo mật và kế hoạch triển khai hoặc hoàn tác khi cần.
5. Tạo và cập nhật PR trên Bitbucket để người review có thể đối chiếu **source branch, destination branch, diff, commit, test và merge checks**.
6. Phân biệt một lời khẳng định “đã test” với bằng chứng kiểm tra có thể truy xuất lại.

Bài thuộc chương **Pull request** của mô-đun **COLLABORATION_BITBUCKET**. Bitbucket giúp các thành viên cộng tác thông qua workspace, repository Git, phân quyền, branch, PR và code review. Khi nhóm dùng merge checks, Bitbucket Pipelines, webhook và runner cho quy trình DevOps, tiêu đề và mô tả PR là nơi truyền đạt bối cảnh và bằng chứng để reviewer đưa ra quyết định có trách nhiệm.

> **Phạm vi:** Các bước minh họa dựa trên quy trình pull request phổ biến của **Bitbucket Cloud**. Tên nút, trường nhập, trạng thái kiểm tra và khả năng sử dụng template có thể thay đổi theo giao diện, gói dịch vụ và cấu hình tổ chức. Không giả định PR mô tả tốt có thể thay thế quyền truy cập, review hoặc kiểm tra bắt buộc.

## 1. Vì sao tiêu đề và mô tả PR quan trọng?

Một PR không chỉ là “đề nghị merge vài commit”. Đây là **đơn vị thảo luận và đánh giá một thay đổi mã nguồn**. Reviewer thường cần hiểu tác động của thay đổi mà không phải tự điều tra mọi commit hoặc hỏi lại tác giả nhiều lần.

So sánh hai PR cùng sửa lỗi số lượng sản phẩm:

| Thành phần | PR khó review | PR có thể review |
| --- | --- | --- |
| Tiêu đề | `Fix bug` | `fix(checkout): từ chối số lượng giỏ hàng âm` |
| Mục đích | “Sửa theo yêu cầu.” | “Đơn hàng nhận quantity âm, gây tính tổng sai; cần chặn ở lớp xác thực đầu vào.” |
| Phạm vi | “Update code.” | “Đổi validator đầu vào và bổ sung unit test; không đổi schema dữ liệu hay giao diện.” |
| Kiểm tra | “Test OK.” | “`npm test -- --runInBand`: 28/28 test pass trên commit …; pipeline PR … đạt.” |
| Rủi ro | Không nói | “Có thể ảnh hưởng client đang gửi quantity âm; cần kiểm tra thông báo lỗi.” |
| Cách review | Reviewer phải tự đoán | Reviewer biết **vì sao**, **nên đọc file nào**, **cần kiểm tra điều gì**. |

**Một mô tả PR tốt giảm chi phí suy đoán.** Nó giúp:

- Người review tập trung vào các quyết định quan trọng thay vì đoán mục tiêu.
- Người kiểm thử biết đường đi và trường hợp biên cần xác nhận.
- Người vận hành đánh giá tác động đến cấu hình, pipeline và phát hành.
- Người sau này tra cứu lịch sử hiểu lý do thay đổi qua liên kết PR.
- Người quản trị nhận diện yêu cầu bảo mật, phân quyền và dữ liệu trước khi merge.

### 1.1. Ba lớp thông tin trong một PR

```mermaid
flowchart TD
    A["Pull request"] --> B["Tiêu đề: thay đổi là gì?"]
    A --> C["Mô tả: vì sao và phạm vi?"]
    A --> D["Bằng chứng: đã kiểm tra thế nào?"]
    C --> E["Reviewer đối chiếu diff<br/>và quyết định thiết kế"]
    D --> F["CI / manual test<br/>liên kết với commit"]
    E --> G["Review, merge checks,<br/>quyết định merge"]
    F --> G
```

Các lớp này bổ sung cho nhau:

1. **Tiêu đề** phục vụ việc đọc nhanh danh sách PR, thông báo và lịch sử.
2. **Mô tả** cung cấp giả thuyết, lựa chọn kỹ thuật, ranh giới thay đổi và rủi ro.
3. **Bằng chứng** giúp người khác xác minh kết luận về kiểm thử.

**Không viết mô tả thay cho code:** PR vẫn phải có diff rõ ràng, test phù hợp và tuân thủ branch restrictions. Một đoạn mô tả dài nhưng không liên quan diff làm việc review khó hơn.

## 2. Chuẩn bị trước khi viết PR

Một mô tả chính xác bắt đầu từ **nhánh và diff chính xác**. Nếu chưa kiểm tra phạm vi commit, tác giả rất dễ mô tả thiếu hoặc mô tả nhầm phần thay đổi.

### 2.1. Xác nhận repository, nhánh nguồn và nhánh đích

Giả sử repository `checkout-api` thuộc workspace `acme-engineering`, với:

```text
Repository: acme-engineering/checkout-api
Destination branch: main
Source branch: fix/PAY-142-negative-quantity
```

Trong bản clone được cấp quyền, chạy:

```bash
git status -sb
git remote -v
git branch --show-current
git fetch origin
git log --oneline --left-right origin/main...HEAD
git diff --stat origin/main...HEAD
```

Ý nghĩa thực tế:

| Lệnh | Câu hỏi được trả lời |
| --- | --- |
| `git status -sb` | Nhánh nào đang checkout, có thay đổi chưa commit không? |
| `git remote -v` | Remote có trỏ đúng repo công việc trên Bitbucket không? |
| `git branch --show-current` | Nhánh local có đúng nhánh dự kiến mở PR không? |
| `git fetch origin` | Đã cập nhật thông tin về nhánh đích ở remote chưa? |
| `git log --oneline --left-right origin/main...HEAD` | Những commit nào chỉ có ở một trong hai phía? |
| `git diff --stat origin/main...HEAD` | Những file và lượng thay đổi nào sẽ xuất hiện trong diff theo base chung? |

Trong `git diff origin/main...HEAD`, cú pháp **ba dấu chấm** so sánh từ merge base giữa hai nhánh đến `HEAD`, thường phù hợp để xem những gì feature branch đề xuất. Còn `git log origin/main...HEAD` mô tả tập commit khác nhau giữa hai phía. Đừng coi hai lệnh này là phép tính giống hệt nhau.

**Lưu ý:** Các lệnh trên giả định PR nhắm `origin/main`. Với fork, destination có thể nằm ở remote `upstream`; với repository dùng `develop` hoặc một nhánh release, phải thay tham chiếu tương ứng. Luôn kiểm tra **source repository + source branch** và **destination repository + destination branch** khi tạo PR trên giao diện.

### 2.2. Kiểm tra working tree và thay đổi ngoài phạm vi

```bash
git status
git diff --check
git diff --name-status origin/main...HEAD
git log --oneline origin/main..HEAD
```

Các câu hỏi cần trả lời trước khi gửi review:

- Có tệp build, log, dữ liệu thật hoặc khóa bí mật vô tình nằm trong diff không?
- PR có trộn **sửa lỗi**, **refactor lớn** và **đổi cấu hình hạ tầng** không liên quan không?
- Có commit thử nghiệm hoặc file tạm cần xử lý không?
- Có migration, thay đổi API hoặc cấu hình deploy mà reviewer phải biết không?
- Diff và source branch có chứa đúng những thay đổi mà tiêu đề định mô tả không?

`git diff --check` giúp phát hiện một số lỗi whitespace trong diff; lệnh này **không thay thế** lint, test, kiểm tra bảo mật hay đánh giá logic nghiệp vụ.

### 2.3. Chọn một mục tiêu chính cho PR

Một PR nên có **một lý do đủ rõ** để mọi người biết khi nào nó đạt yêu cầu. Nếu thay đổi quá lớn, cân nhắc:

1. Tách refactor không thay đổi hành vi khỏi fix nghiệp vụ.
2. Tách migration dữ liệu/rà soát hạ tầng khi cần người phê duyệt khác.
3. Dùng các PR tuần tự có phụ thuộc được mô tả rõ, tránh merge thiếu thứ tự.
4. Giữ lại phần code chung cần thiết nếu tách thêm gây rủi ro và giải thích lý do.

Không có một ngưỡng dòng code “chuẩn” cho mọi đội; **mức dễ review** phụ thuộc độ phức tạp, phạm vi ảnh hưởng và sự quen thuộc của reviewer.

## 3. Viết tiêu đề: thay đổi cụ thể và có ý nghĩa

### 3.1. Công thức gợi ý

Một mẫu phổ biến:

```text
<loại>(<phạm-vi>): <hành-động hoặc kết quả>
```

Ví dụ:

```text
fix(checkout): từ chối số lượng sản phẩm âm
feat(catalog): bổ sung lọc sản phẩm theo trạng thái
docs(api): mô tả giới hạn phân trang của endpoint orders
refactor(auth): tách kiểm tra token khỏi controller
test(payment): bổ sung ca kiểm thử retry khi timeout
ci(pipelines): chạy unit test trên pull request
```

Đây là **quy ước nội bộ gợi ý**, không phải cú pháp bắt buộc của Bitbucket. Nếu nhóm dùng Conventional Commits hay mã issue tracker, áp dụng quy tắc đã được thống nhất; không đổi format riêng khi repository có chính sách khác.

Tiêu đề nên trả lời: **“Khi PR này được merge, điều gì sẽ thay đổi?”**

### 3.2. Đặc điểm một tiêu đề tốt

| Tiêu chí | Cách thực hiện | Ví dụ |
| --- | --- | --- |
| **Cụ thể** | Nêu đối tượng và hành vi | `fix(checkout): chặn quantity <= 0 trước khi tạo đơn` |
| **Đúng phạm vi** | Không hứa thêm chức năng ngoài diff | Chỉ nói validate quantity nếu PR chỉ sửa validator. |
| **Có động từ/kết quả** | Dùng “thêm”, “sửa”, “chặn”, “tách”, “giới hạn” | `feat(auth): thêm xác thực MFA cho trang admin` |
| **Ngắn dễ quét** | Tránh tiêu đề nhiều mệnh đề và thông tin lặp | `docs(runbook): cập nhật cách rollback staging` |
| **Dễ liên kết** | Gắn mã issue theo quy ước nhóm khi cần | `PAY-142 fix(checkout): từ chối quantity âm` |
| **Không lộ dữ liệu** | Không nhúng secret, email cá nhân, dữ liệu khách hàng | Dùng tên miền nghiệp vụ chung, không dùng token/đơn hàng thực. |

Tiêu đề không nhất thiết phải mô tả **cách triển khai**. “Từ chối quantity âm” dễ hiểu về tác động hơn “Sửa dòng 48 validator.ts”.

### 3.3. Ví dụ yếu và cách sửa

| Tiêu đề yếu | Vấn đề | Viết lại |
| --- | --- | --- |
| `Update` | Không biết thay đổi gì | `docs(checkout): bổ sung hướng dẫn xử lý mã lỗi` |
| `Fix bug` | Không biết lỗi nào | `fix(payment): tránh tạo hai giao dịch khi retry` |
| `Final changes v2` | Không gắn hành vi hoặc vấn đề | `refactor(cart): gom logic kiểm tra số lượng` |
| `Changes from yesterday` | Phụ thuộc thời điểm, khó tìm về sau | `test(auth): bổ sung ca refresh token hết hạn` |
| `Improve code and infra` | Trộn phạm vi quá rộng | Tách PR hoặc nêu rõ thành phần chính và phụ thuộc. |
| `Emergency! Customer 12345 password ...` | Lộ thông tin nhạy cảm | `fix(auth): ngăn ghi thông tin xác thực vào log` |

### 3.4. Tiêu đề PR khác thông điệp commit

Một PR có thể gồm nhiều commit như `test: add invalid quantity cases`, `fix: validate quantity` và `docs: update API errors`. Tiêu đề PR nên **tóm tắt mục tiêu chung** của toàn bộ diff, không đơn thuần chép tên commit cuối.

Trong nhóm dùng squash merge, tiêu đề PR đôi khi được dùng làm gợi ý thông điệp merge/squash; vì vậy cần chính xác. Cơ chế tạo commit sau merge tùy phương thức merge và cài đặt repository, không nên mặc định mọi PR tự tạo squash commit.

## 4. Mô tả PR: mục đích, phạm vi và bằng chứng

Một cấu trúc thực hành có thể theo **WHY – WHAT – HOW VERIFIED – RISK**.

| Khối | Câu hỏi cần trả lời | Độ sâu gợi ý |
| --- | --- | --- |
| **Mục đích (WHY)** | Vấn đề hoặc nhu cầu là gì? Tác động đến người dùng/hệ thống ra sao? | 2–5 câu, gắn ticket nếu có. |
| **Phạm vi (WHAT)** | File/khối chức năng nào thay đổi? Hành vi trước/sau là gì? | Gạch đầu dòng, nêu out-of-scope. |
| **Cách kiểm tra (HOW VERIFIED)** | Đã chạy test gì, ở đâu, trên commit nào, kết quả thế nào? | Lệnh cụ thể + kết quả + link CI/artifact được phép. |
| **Rủi ro và triển khai (RISK/OPS)** | Có migration, đổi API, cấu hình, secret, rollout/rollback không? | Ngắn nếu không có rủi ro lớn; chi tiết khi ảnh hưởng vận hành. |
| **Phụ thuộc và lưu ý reviewer** | Có PR khác, issue, giới hạn test hay điểm cần quyết định không? | Chỉ nêu khi thực sự liên quan. |

### 4.1. Mục đích: nói rõ vấn đề trước giải pháp

Thay vì:

> “Sửa validation.”

Viết:

> “API tạo đơn hiện cho phép `quantity = -1` và tính tổng giá trị âm trong một trường hợp đầu vào. PR này chặn quantity không hợp lệ tại lớp validation trước khi tạo đơn, để client nhận lỗi đầu vào thay vì ghi dữ liệu sai.”

Mục đích tốt có **tình huống hiện tại**, **tác động** và **kết quả mong đợi**. Nếu có mã issue, liên kết ticket giúp reviewer tra yêu cầu, nhưng mô tả PR vẫn nên **tự đủ bối cảnh** để không phải đọc ticket mới hiểu thay đổi.

Nếu PR chỉ cải thiện cấu trúc mà không đổi hành vi, hãy nói rõ:

```text
Mục đích: Tách hàm xác thực token khỏi controller để đơn giản hóa unit test.
Không thay đổi API contract hoặc hành vi trả lỗi.
```

Không dùng cụm “không thay đổi hành vi” khi PR thực sự thay response, đường triển khai hoặc logic kiểm tra.

### 4.2. Phạm vi: liệt kê cái có và cái không

Mô tả scope hữu ích gồm:

- **Thay đổi chính:** Ví dụ thêm ràng buộc `quantity > 0` trong `OrderValidator`.
- **Thay đổi hỗ trợ:** Bổ sung unit test cho `0`, `-1` và giá trị hợp lệ.
- **Tác động bề mặt:** Endpoint `POST /orders` trả `400` với đầu vào sai (ví dụ minh họa; tùy API hiện tại).
- **Không nằm trong phạm vi:** Không đổi schema database, logic kho hàng hoặc giao diện.
- **Phụ thuộc:** Có hoặc không có PR/library version, migration, feature flag liên quan.

Scope phải **khớp diff**, không chỉ phản ánh kế hoạch ban đầu. Nếu review phát hiện thêm thay đổi, cập nhật phần scope sau khi commit được push.

### 4.3. Bằng chứng kiểm tra: kiểm thử gì, kết quả gì?

Một dòng “Đã test” không cho biết **test nào đã chạy**, **trạng thái thực**, **phiên bản mã**, hoặc **điều gì chưa được kiểm tra**.

Nên ghi:

1. **Loại kiểm tra:** Unit, integration, API, end-to-end, lint, static analysis, security scan, manual smoke test...
2. **Lệnh/kịch bản:** Ví dụ `npm test -- --runInBand` hoặc bộ test của dự án.
3. **Môi trường:** Máy local, staging, CI runner; phiên bản/chạy trong container nếu quan trọng.
4. **Kết quả quan sát:** Pass/fail/skipped; số lượng test hoặc tình huống đã chạy nếu công cụ có báo cáo.
5. **Liên kết bằng chứng:** Build/Pipeline run, kết quả test, ảnh/video đối với thay đổi UI, link log đã được lọc thông tin nhạy cảm.
6. **Commit SHA:** Đảm bảo kết quả tương ứng với phiên bản PR mà reviewer đang xem.
7. **Giới hạn:** Chưa kiểm tra hiệu năng, chưa chạy E2E, pipeline đang chờ hoặc môi trường staging chưa sẵn sàng.

**Không tự ghi “PASS” nếu chưa chạy.** Nếu bài tập chỉ yêu cầu viết PR giả định, đánh dấu mọi kết quả như *minh họa*, không trình bày thành kiểm chứng thực tế.

### 4.4. Rủi ro và kế hoạch triển khai

Không phải PR nào cũng cần một kế hoạch rollback dài, nhưng tác giả nên chủ động trả lời:

- Có thay đổi **API contract** hoặc dữ liệu trả về cho client cũ không?
- Có thêm migration database, thao tác một chiều, đổi trạng thái dữ liệu không?
- Có cấu hình mới, secrets, quyền Bitbucket, branch restrictions hoặc deployment permissions không?
- Push/merge có kích hoạt Bitbucket Pipelines, webhook hoặc runner với quyền triển khai không?
- Có feature flag, rollout theo từng bước, khả năng quan sát và điều kiện dừng không?
- Nếu phát hành lỗi, có thể **revert commit**, vô hiệu hóa cờ tính năng hay phải chạy quy trình khôi phục dữ liệu riêng?

**Revert mã không tự đảo ngược mọi thay đổi dữ liệu**, nhất là migration phá hủy. Chỉ hứa “revert PR là đủ” nếu điều đó đã được xác minh với hệ thống thực tế.

## 5. Viết bằng chứng kiểm tra đủ để reviewer tin cậy

### 5.1. Phân biệt kết quả local và kết quả CI

| Bằng chứng | Chứng minh được | Không tự chứng minh được |
| --- | --- | --- |
| `npm test` trên máy tác giả | Một bộ test đã chạy ở môi trường local nếu có log/kết quả | Cùng bộ test sẽ pass trên CI hoặc production. |
| Build Bitbucket Pipelines xanh | Những bước được khai báo trong pipeline đó đã thành công cho một run cụ thể | Mọi trường hợp nghiệp vụ và bảo mật đều đúng. |
| Unit test mới | Trường hợp được viết test hoạt động theo kỳ vọng khi test pass | Mọi luồng tích hợp/triển khai đều đã được kiểm tra. |
| Smoke test staging | Một vài luồng chính hoạt động trong môi trường staging tại thời điểm kiểm tra | Toàn bộ người dùng, dữ liệu production và tải cao đều an toàn. |
| Screenshot UI | Giao diện quan sát được trông đúng trong bối cảnh chụp | Không có lỗi accessibility, responsive hoặc backend. |
| Security scan | Công cụ đã quét theo rule/scope và kết quả được ghi | Không còn lỗ hổng nào khác. |

Trên Bitbucket, pipeline có thể chạy khi push hoặc tạo/cập nhật PR theo cấu hình `bitbucket-pipelines.yml`. **Trạng thái build phải gắn với commit liên quan**; một run xanh của commit cũ không đủ nếu PR đã được push thêm commit mới.

### 5.2. Ghi lệnh và kết quả thực, không phóng đại

Ví dụ *minh họa cách trình bày*:

```text
Local (Node.js 22, môi trường phát triển):
- npm ci                        -> PASS
- npm run lint                  -> PASS
- npm test -- --runInBand       -> PASS (28/28)
- npm run build                 -> PASS

Manual:
- quantity = -1                 -> HTTP 400
- quantity = 0                  -> HTTP 400
- quantity = 2                  -> HTTP 201

Bitbucket Pipelines:
- PR build: xem liên kết run ứng với commit <SHA-thuc-te>.
- Trạng thái: PASS / FAIL / PENDING (điền đúng kết quả).
```

Các con số và HTTP status ở ví dụ này là **dữ liệu giả định cho bài học**. Khi viết PR thật, dùng đúng script của dự án, kết quả đầu ra đã quan sát và URL run thực tế; không sao chép kết quả giả định.

### 5.3. Khi test chưa chạy hoặc đang thất bại

Ghi trung thực:

```markdown
## Kiểm tra
- [x] Unit test cho đầu vào âm: pass trên local.
- [ ] Integration test: chưa chạy do môi trường sandbox chưa sẵn sàng.
- [ ] Pipeline PR: đang chờ runner.

## Rủi ro / cần hỗ trợ
- Không yêu cầu merge trước khi job tích hợp được chạy hoặc
  có quyết định ngoại lệ hợp lệ theo quy trình nhóm.
```

Một PR có thể được mở để review sớm **trước khi tất cả test hoàn thành**, nhưng phải đánh dấu giới hạn và cập nhật tình trạng. Nếu hệ thống hỗ trợ trạng thái draft, có thể dùng để báo hiệu chưa sẵn sàng; **draft không thay thế** merge checks và không phải bảo đảm kỹ thuật rằng mọi hành động bị chặn.

### 5.4. Bằng chứng thủ công nên có bước tái hiện

Đối với bugfix/API:

```markdown
## Cách kiểm tra thủ công
1. Chạy dịch vụ trong môi trường sandbox của nhóm.
2. Gửi POST /orders với quantity = -1.
3. Kỳ vọng nhận phản hồi lỗi xác thực đầu vào.
4. Gửi quantity = 2 và xác nhận request hợp lệ.
5. Kiểm tra không có đơn hàng được ghi cho request sai.
```

Nếu kết quả đã quan sát, ghi rõ status code/log phù hợp và link test run. Đừng ghi “đã test toàn bộ API” nếu chỉ thử hai request.

Đối với thay đổi UI, bổ sung ảnh **trước/sau**, thiết bị/trình duyệt và kịch bản cần kiểm. Che thông tin khách hàng, token và dữ liệu nội bộ trong ảnh. Không yêu cầu reviewer mở link công khai chứa thông tin nhạy cảm.

## 6. Mẫu PR ngắn cho thay đổi nhỏ

Với PR tài liệu hoặc sửa lỗi nhỏ, mẫu gọn có thể giúp reviewer không bị chìm trong phần trống:

```markdown
## Mục đích
Vấn đề/ngữ cảnh: ...
Kết quả mong muốn: ...

## Phạm vi
- Thay đổi: ...
- Không thay đổi: ...

## Kiểm tra
- Lệnh/kịch bản: ...
- Kết quả thực tế: ...
- CI/pipeline và commit (nếu có): ...

## Rủi ro / lưu ý reviewer
- ...
```

**Điều cần giữ lại:** Mục đích, scope và evidence. Nếu không có rủi ro triển khai đáng kể, có thể ghi “Chỉ sửa nội dung tài liệu; không đổi mã chạy hay cấu hình triển khai”, thay vì xóa hẳn phần này và buộc reviewer đoán.

### 6.1. Ví dụ PR tài liệu

```markdown
**Tiêu đề:** docs(checkout): bổ sung hướng dẫn lỗi đầu vào của POST /orders

## Mục đích
Hướng dẫn tích hợp hiện chưa mô tả trường hợp quantity không hợp lệ,
gây khó hiểu khi client nhận HTTP 400.

## Phạm vi
- Cập nhật docs/orders.md: ví dụ lỗi và giải thích cách xử lý.
- Không thay đổi endpoint, schema, logic chạy hoặc deployment.

## Kiểm tra
- Kiểm tra các liên kết nội bộ trong Markdown: PASS
  (ghi đúng lệnh/đầu ra nếu nhóm có script kiểm tra liên kết).
- Đối chiếu nội dung với API contract hiện tại: đã xác minh thủ công
  (đính kèm nguồn tham chiếu trong PR thật).

## Rủi ro
- Rủi ro vận hành thấp; cần reviewer xác nhận tài liệu đúng API hiện tại.
```

*Ví dụ chỉ minh họa hình thức nội dung; các kết quả PASS giả định không phải kết quả kiểm thử của một repository thật.*

## 7. Mẫu PR đầy đủ cho thay đổi có ảnh hưởng đến dịch vụ

Với sửa lỗi liên quan API, data, quyền, CI/CD hoặc phát hành, dùng mẫu có thêm thông tin dành cho maintainer và vận hành:

```markdown
## Mục đích / vấn đề
- Hiện trạng:
- Tác động đến người dùng hoặc hệ thống:
- Ticket/thiết kế liên quan:
- Kết quả mong muốn:

## Phạm vi thay đổi
- [ ] Logic nghiệp vụ:
- [ ] Test:
- [ ] Tài liệu:
- [ ] API/schema/config (nếu có):

## Ngoài phạm vi
- ...

## Trước và sau thay đổi
| Trường hợp | Trước | Sau |
| --- | --- | --- |
| ... | ... | ... |

## Bằng chứng kiểm tra
- [ ] Unit: lệnh + kết quả thực tế
- [ ] Integration/E2E: môi trường + kết quả thực tế
- [ ] Lint/build/scan: lệnh hoặc link run
- [ ] Manual: bước thử + kết quả quan sát
- [ ] Bitbucket Pipeline: link run + commit SHA + trạng thái
- Chưa kiểm tra / giới hạn: ...

## Rủi ro và vận hành
- Breaking change / tương thích ngược:
- Migration hoặc tác động dữ liệu:
- Config, permission, secret, webhook, runner:
- Feature flag/rollout/giám sát:
- Rollback hoặc phương án khắc phục:

## Điểm muốn reviewer chú ý
- Các quyết định thiết kế cần xem:
- File/hàm ưu tiên review:
- Dependency PR hoặc issue:
```

Các ô checkbox chỉ là gợi ý tổ chức thông tin. Tác giả **không đánh dấu hoàn thành** nếu chưa có bằng chứng. Không cần giữ nguyên những trường không liên quan trong mọi PR; các thay đổi nhỏ có thể dùng mẫu phần 6.

### 7.1. Mô tả PR có phải một bản thiết kế dài?

Không nhất thiết. Với thay đổi lớn, có thể liên kết ADR, tài liệu thiết kế hoặc issue đã phê duyệt; trong PR vẫn cần **tóm tắt điểm reviewer cần biết**:

- Quyết định nào được thực thi?
- Có điểm khác so với thiết kế không?
- Có tác động mới đến API, tính nhất quán dữ liệu hoặc bảo mật không?
- Test nào chứng minh hành vi quan trọng?
- Người nhận có đủ quyền đọc liên kết tài liệu hay không?

Không dán toàn bộ tài liệu thiết kế dài vào mô tả khi một liên kết và đoạn tóm tắt có thể truyền đạt rõ hơn.

## 8. Case study: viết PR sửa lỗi kiểm tra số lượng âm

### 8.1. Bối cảnh giả định

Repo: `acme-engineering/checkout-api`. Nhánh đích `main`, nhánh nguồn `fix/PAY-142-negative-quantity`.

**Vấn đề:** Dịch vụ có thể nhận `quantity = -1` từ API tạo đơn, dẫn đến tính tổng không hợp lệ. Mục tiêu là từ chối giá trị không lớn hơn 0 tại điểm kiểm tra đầu vào, đồng thời bổ sung test.

### 8.2. Minh họa diff tối giản

Giả sử mã trước khi sửa có logic minh họa:

```typescript
function isValidQuantity(quantity: number): boolean {
  return Number.isInteger(quantity);
}
```

Sau thay đổi:

```typescript
function isValidQuantity(quantity: number): boolean {
  return Number.isInteger(quantity) && quantity > 0;
}
```

Trường hợp kỳ vọng:

| Đầu vào | Trước (theo giả định) | Sau | Bài test cần có |
| --- | --- | --- | --- |
| `-1` | Được nhận | Bị từ chối | Test số âm |
| `0` | Được nhận | Bị từ chối | Test ranh giới bằng 0 |
| `1` | Được nhận | Được nhận | Test hợp lệ tối thiểu |
| `2.5` | Bị từ chối | Bị từ chối | Test số thập phân |
| Giá trị không phải số hợp lệ | Bị từ chối nếu API parse đúng | Bị từ chối | Test validation input/serialization |

Đây là ví dụ logic đơn giản hóa: hệ thống thực cần kiểm tra parsing, giới hạn trên, số lượng hàng tồn và cách API map lỗi. Không coi mẫu code này là thiết kế sản xuất đã kiểm chứng.

### 8.3. Tiêu đề và mô tả hoàn chỉnh mẫu

```markdown
**Tiêu đề:** fix(checkout): từ chối quantity không lớn hơn 0

## Mục đích
API POST /orders đang cho phép quantity âm hoặc bằng 0 đi qua bước
kiểm tra số nguyên. Điều này có thể tạo đơn với tổng tiền không hợp lệ.
PR bổ sung ràng buộc quantity > 0 trước khi xử lý nghiệp vụ.

Liên quan: PAY-142 (ticket minh họa).

## Phạm vi thay đổi
- Sửa OrderValidator để kiểm tra quantity là số nguyên dương.
- Bổ sung unit test cho -1, 0, 1 và số thập phân.
- Bổ sung mô tả lỗi đầu vào trong tài liệu API nếu contract cần cập nhật.

## Ngoài phạm vi
- Không đổi schema database hoặc logic tính tồn kho.
- Không thay đổi giao diện giỏ hàng.

## Hành vi trước / sau
| Trường hợp | Trước | Sau |
| --- | --- | --- |
| quantity = -1 | Được chấp nhận | Trả lỗi đầu vào |
| quantity = 0 | Được chấp nhận | Trả lỗi đầu vào |
| quantity = 1 | Hợp lệ | Vẫn hợp lệ |

## Bằng chứng kiểm tra
- Unit test validator: [ghi lệnh, số test và kết quả thật].
- Integration test API: [ghi môi trường và kết quả thật].
- Bitbucket Pipelines: [link run ứng với commit SHA].
- Thử thủ công: [bước tái hiện và phản hồi quan sát].
- Chưa kiểm tra: [các giới hạn nếu có].

## Rủi ro / rollout
- Client đang gửi quantity <= 0 sẽ nhận lỗi đầu vào thay vì được xử lý.
- Không có migration dữ liệu trong thay đổi này (cần kiểm chứng diff thật).
- Khi triển khai staging, theo dõi tỷ lệ lỗi validation.
- Nếu phát sinh tác động không mong muốn, dùng quy trình rollback mã
  và đánh giá riêng dữ liệu đã phát sinh trước đó.

## Reviewer vui lòng chú ý
- Ràng buộc quantity > 0 có khớp API contract không?
- Có còn điểm xử lý đơn hàng nào bỏ qua validator không?
- Unit/integration tests đã bao phủ luồng âm, 0 và hợp lệ chưa?
```

Trong **PR thật**, bỏ chữ “minh họa”, thay ticket, test và trạng thái bằng dữ kiện có thể kiểm chứng. Đặc biệt, không để các placeholder `[ghi ...]` tồn tại khi đánh dấu PR sẵn sàng merge.

### 8.4. Reviewer có thể làm gì với mô tả này?

Người review không cần đoán mục tiêu thay đổi:

1. Đối chiếu ticket/hành vi mong muốn.
2. Kiểm tra validator và tất cả điểm gọi.
3. Đọc test biên cho `-1`, `0`, `1` và giá trị không phải số nguyên.
4. Xem cách API trả lỗi và tính tương thích với client.
5. So pipeline run, commit SHA, giới hạn kiểm thử và việc triển khai staging.
6. Chỉ phê duyệt khi những điểm quan trọng đã được giải quyết theo quy trình nhóm.

## 9. Tạo PR trong Bitbucket và giữ mô tả đồng bộ với diff

### 9.1. Từ branch local đến PR

Quy trình phổ biến:

```bash
git switch -c fix/PAY-142-negative-quantity
# Chỉnh sửa và kiểm thử ở repo của bạn.
git status
git add src/ tests/
git diff --cached
git commit -m "fix(checkout): validate positive quantities"
git push -u origin fix/PAY-142-negative-quantity
```

**Chú ý:** `src/` và `tests/` chỉ là tên thư mục minh họa. Trước khi chạy `git add`, kiểm tra file thực và các thay đổi chưa liên quan. Nếu branch đã tồn tại, không chạy `git switch -c` với tên trùng; chọn branch có sẵn.

Sau push:

1. Mở đúng repository trên Bitbucket, chọn **Create pull request** (hoặc nút tạo PR tương ứng).
2. Kiểm tra **source** là branch vừa push; **destination** là nhánh tích hợp mong muốn (ví dụ `main`).
3. Với fork, đối chiếu **hai repository** nguồn và đích vì PR có thể vượt qua ranh giới repo.
4. Nhập **tiêu đề** đúng mục tiêu; dán mô tả theo mẫu và thay placeholder bằng dữ liệu thật.
5. Chọn **reviewer** phù hợp theo trách nhiệm/ownership; thêm issue liên quan nếu quy trình hỗ trợ.
6. Xem lại file changed/commit, trạng thái pipeline và quyền truy cập tới link đính kèm.
7. Tạo PR hoặc sử dụng trạng thái nháp nếu đang được hỗ trợ và thay đổi chưa sẵn sàng.

Đừng mặc định Bitbucket tự sinh mô tả hoàn chỉnh từ tên branch/ticket hoặc tự kiểm tra hết mọi điều kiện. Cần đọc nội dung PR sau khi tạo.

### 9.2. Đồng bộ mô tả với lần push mới

PR là một thực thể **sống** trong giai đoạn review. Sau feedback, tác giả có thể sửa code và push thêm commit lên source branch. Khi đó phải xem lại:

- Tiêu đề còn mô tả đúng mục tiêu không?
- File/phạm vi có thay đổi không?
- Bằng chứng test cũ còn tương ứng với commit SHA mới không?
- Có test mới thất bại hoặc cần chạy lại không?
- Có xuất hiện migration, cấu hình CI/CD, webhook, secret hoặc runner trong diff mới không?
- Những quyết định nào đã được reviewer thống nhất cần ghi lại?

Nếu PR đổi mục tiêu đáng kể, có thể cần **tách PR mới** thay vì chỉ sửa tiêu đề cho phù hợp.

### 9.3. Khi nào yêu cầu review lại?

Nên thông báo reviewer khi:

- Logic quan trọng, API contract hoặc hành vi dữ liệu đã đổi sau approval trước.
- Tác giả đã xử lý comment và cần người góp ý xác nhận.
- Có commit rebase/force-with-lease hợp lệ thay đổi diff/commit SHA.
- Pipeline vừa chuyển từ fail/pending sang pass trên commit mới.
- Rủi ro deployment đã thay đổi hoặc cần ý kiến người vận hành.

Không mặc định approval cũ chứng minh reviewer đã xem commit mới. Mức độ **reset approval**, merge checks và khả năng block phụ thuộc cấu hình/gói dịch vụ; hãy quan sát trạng thái PR thực tế.

## 10. Viết PR cho các loại thay đổi khác nhau

Mẫu ba phần mục đích–phạm vi–bằng chứng có thể dùng cho nhiều công việc, nhưng loại bằng chứng và rủi ro phải phù hợp:

| Loại PR | Mục đích cần nhấn mạnh | Phạm vi nên chỉ rõ | Bằng chứng phù hợp |
| --- | --- | --- | --- |
| **Feature** | Giá trị hoặc tình huống người dùng mới | Endpoint/UI/feature flag, out-of-scope | Unit + integration + manual/E2E, screenshot nếu UI |
| **Bugfix** | Lỗi quan sát, nguyên nhân và kết quả mong muốn | Vị trí sửa, testcase tái hiện | Test lỗi trước/sau, regression test, CI |
| **Refactor** | Cấu trúc khó bảo trì và tiêu chí giữ hành vi | Phần code tách/đổi tên; không đổi API | Unit/integration regression, static analysis |
| **Documentation** | Phần hướng dẫn thiếu/sai | Tệp và đối tượng đọc; không đổi runtime | Link check, review tính chính xác, preview |
| **Test-only** | Lỗ hổng coverage hoặc flaky test | File test/fixture; không đổi production code | Kết quả test và tính ổn định qua lần chạy |
| **CI/CD** | Pipeline thiếu bước, lỗi build/deploy | `bitbucket-pipelines.yml`, script, runner, secret reference | Link CI run, validation config, test staging |
| **Security** | Giảm quyền/lộ dữ liệu/vấn đề bảo mật | Những lớp bị ảnh hưởng, chính sách truy cập | Test bảo mật, rà soát quyền, quy trình xử lý kín |
| **Database migration** | Mô hình dữ liệu cần thay đổi | Migration, ứng dụng đọc/ghi, tương thích | Test migration trên dữ liệu mẫu, rollback/forward fix |
| **Dependency update** | Cập nhật lỗi/bảo mật/tính năng | Package/version/lockfile | Build, test, scan và đánh giá breaking change |

### 10.1. PR thay đổi Bitbucket Pipelines

Một PR chỉ sửa `bitbucket-pipelines.yml` không nên có mô tả “Update YAML”. Mô tả nên nêu:

- **Vì sao:** Ví dụ pipeline PR chưa chạy unit test.
- **Thay đổi gì:** Thêm bước unit test vào điều kiện trigger phù hợp; không tự động bật deployment production.
- **Cách xác minh:** PR build cụ thể, trạng thái step và commit SHA; lưu ý job cần runner nào.
- **Rủi ro:** Thời gian build, quyền truy cập secret, cache, chi phí runner, điều kiện triển khai hoặc tác động webhook.
- **Bảo mật:** Không đưa token hoặc giá trị secret vào diff/log; biến bí mật được lưu ở nơi quản lý được cho phép.

Điều này giúp reviewer phân biệt “YAML trông đúng” với “pipeline thực sự chạy đúng”.

### 10.2. PR liên quan webhook và runner

Khi mã có thể ảnh hưởng tích hợp:

```markdown
## Tác động tích hợp
- Webhook: thay đổi loại sự kiện payload dự kiến hoặc endpoint?
- Runner: job có chuyển sang runner tự quản lý không?
- Secret: có thêm quyền/biến nào? Ai quản lý vòng đời?
- Phân quyền: tài khoản dịch vụ/SSH key/token có cần scope mới?
- Kiểm tra: đã thử event/job nào trên môi trường an toàn?
```

Nếu thay đổi không liên quan tích hợp, có thể ghi “Không thay đổi cấu hình webhook/runner hoặc quyền triển khai” sau khi đã đối chiếu diff, thay vì đưa thông tin vận hành không cần thiết vào PR.

### 10.3. PR có nội dung bảo mật nhạy cảm

Không nên mô tả chi tiết cách khai thác, mật khẩu, token thật hoặc dữ liệu người dùng ngay trong PR nếu chính sách phân loại thông tin không cho phép. Dùng kênh phối hợp bảo mật phù hợp và giới hạn đối tượng nhận bằng chứng. Mô tả công khai trong repo nên đủ để reviewer được ủy quyền hiểu **loại rủi ro, biện pháp và kiểm tra**, không lan truyền bí mật.

## 11. Những lỗi phổ biến khi viết PR

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Tiêu đề `Update` hoặc `Fix` | Không thể đoán thay đổi ở danh sách PR | Nêu đối tượng và hành vi. |
| Mô tả chỉ chứa link ticket | Reviewer không thấy mục tiêu nếu ticket bị hạn chế quyền | Tóm tắt bối cảnh và yêu cầu ngay trong PR, dùng ticket làm nguồn bổ sung. |
| Không có phần ngoài phạm vi | Reviewer không biết thiếu sót là cố ý hay quên | Ghi rõ những tính năng/hệ thống chưa đụng tới. |
| Mô tả “Test OK” | Không biết test nào hoặc kết quả nào | Ghi lệnh, môi trường, kết quả và bằng chứng CI. |
| Copy kết quả PASS cũ | Tạo cảm giác an toàn sai với commit mới | Liên kết test run đúng SHA và cập nhật sau push. |
| Không nêu API breaking change | Client có thể lỗi sau merge/deploy | Mô tả tác động, versioning, rollout và rollback. |
| Ghi “Không rủi ro” cho migration | Bỏ sót rollback và tác động dữ liệu | Phân tích rủi ro cụ thể và phương án xử lý. |
| Đính kèm log/token thô | Có nguy cơ lộ bí mật, thông tin cá nhân | Lọc/redact, dùng link quản lý truy cập phù hợp. |
| Trộn đổi cấu hình production vào fix nhỏ | Khó review, rủi ro triển khai không được nhận diện | Tách PR hoặc làm rõ lý do phải thay cùng lúc. |
| Không kiểm tra source/destination | Có thể merge vào nhánh hoặc repo sai | Đọc tên repo + branch ở giao diện trước khi gửi review. |
| Chỉ nhắc reviewer ở chat, không cập nhật PR | Bối cảnh thất lạc về sau | Ghi các quyết định quan trọng vào mô tả/comment PR. |
| Merge khi build pending vì mô tả “đã test local” | Chưa đáp ứng chính sách chất lượng | Tôn trọng merge checks; xác minh build trên commit thực. |

### 11.1. Nhận biết câu diễn đạt cần sửa

- **“Làm theo task.”** → Task giải quyết vấn đề gì? Kết quả người dùng là gì?
- **“Chỉnh một ít code.”** → File/hàm nào và hành vi trước/sau?
- **“Đã test hết.”** → Những bộ test cụ thể nào, ở đâu, kết quả gì, giới hạn nào?
- **“Không ảnh hưởng production.”** → Đã kiểm tra deploy configuration, runtime behavior và migration chưa?
- **“Review nhanh giúp.”** → Reviewer cần tập trung vào quyết định hay rủi ro nào?

## 12. Checklist trước khi nhấn Create pull request

### 12.1. Checklist cho tác giả

- [ ] Đang ở **đúng workspace và repository**; source/destination branch được kiểm tra.
- [ ] Tiêu đề nêu rõ hành vi/đối tượng, không mơ hồ hoặc chứa thông tin nhạy cảm.
- [ ] Mô tả giải thích **vì sao**, **thay đổi gì** và **không thay đổi gì**.
- [ ] Diff chỉ gồm commit/file phù hợp mục tiêu; không có thay đổi ngoài ý muốn.
- [ ] Test/kiểm tra được liệt kê theo **lệnh, môi trường, kết quả thực tế**.
- [ ] Build/Pipeline link phù hợp **commit SHA hiện tại**, hoặc ghi rõ pending/fail.
- [ ] Có tái hiện lỗi và test hồi quy đối với bugfix quan trọng.
- [ ] Có ảnh/video trước/sau khi thay đổi UI và cần minh chứng trực quan.
- [ ] Ghi rủi ro API/data/permission/secret/CI/CD/deployment nếu có.
- [ ] Có cách rollout, giám sát và xử lý sự cố khi ảnh hưởng production.
- [ ] Đã chọn reviewer phù hợp; không chia sẻ log hoặc link có secret.
- [ ] Không yêu cầu bypass branch restrictions hoặc merge checks chỉ vì PR đã có mô tả.

### 12.2. Checklist cho reviewer

- [ ] Mục đích PR có khớp với vấn đề được báo và diff không?
- [ ] Scope có gói gọn thay đổi cần thiết, tránh trộn việc?
- [ ] Test có bao phủ trường hợp chính, trường hợp biên và hồi quy không?
- [ ] Trạng thái Pipelines/CI mới nhất có liên kết đúng commit/PR không?
- [ ] Có ảnh hưởng đến API, schema, dữ liệu, cấu hình, phân quyền hoặc pipeline không?
- [ ] Có thiếu test hoặc quyết định thiết kế cần thảo luận không?
- [ ] Các hạn chế chưa test đã được ghi nhận và xử lý theo chính sách không?
- [ ] Source/destination chính xác, đặc biệt với fork hoặc branch release?
- [ ] Mọi comment quan trọng đã được xử lý hoặc có quyết định chấp nhận rủi ro?

**Approval không phải phép kiểm thử.** Reviewer đánh giá thiết kế và thay đổi; Bitbucket Pipelines và kiểm tra thủ công cung cấp bằng chứng ở những phạm vi khác. Merge checks có thể cưỡng chế một số điều kiện tùy gói/cấu hình, nhưng không thay thế trách nhiệm đọc diff.

## 13. Bài thực hành: viết PR có thể review được

**Bối cảnh giả định:** Nhóm Checkout quản lý repo `checkout-api` trên Bitbucket. Ticket `PAY-142` nêu lỗi API nhận số lượng đơn hàng âm. Bạn có quyền tạo feature branch và PR đến `main` trên repository sandbox.

### Phần A — Chuẩn bị

1. Kiểm tra local branch, remote URL, nhánh đích và commit dự kiến.
2. Dùng `git diff --stat origin/main...HEAD` và `git diff --name-status origin/main...HEAD` để xác định các file được sửa.
3. Liệt kê ít nhất ba ca kiểm thử, gồm giá trị âm, bằng 0 và hợp lệ.
4. Xác định PR có đổi API contract, database hoặc pipeline không; nếu không biết, ghi rõ cần xác minh.

### Phần B — Viết tiêu đề

Viết hai phiên bản:

1. Tiêu đề không tốt (ví dụ `Fix`) để nêu điểm yếu.
2. Tiêu đề cải tiến nêu hành vi mới và phạm vi.

Giải thích vì sao tiêu đề thứ hai giúp reviewer hiểu mục đích ngay từ danh sách PR.

### Phần C — Viết mô tả hoàn chỉnh

Soạn một PR dựa theo mẫu phần 7, bắt buộc có:

- **Mục đích:** Lỗi hiện tại, tác động và kỳ vọng.
- **Phạm vi:** Logic/test/docs đã đổi; phần ngoài scope.
- **Trước/sau:** Ít nhất ba trường hợp đầu vào.
- **Bằng chứng:** Lệnh test đã chạy, kết quả thật hoặc ghi rõ đây là giả định khi chỉ mô phỏng.
- **Rủi ro:** Khả năng ảnh hưởng client gửi quantity sai, cần xem API contract.
- **Reviewer focus:** Hai câu hỏi muốn người review đánh giá.

Nếu bài lab chưa có code/test chạy thật, **không điền PASS giả**. Ghi “Chưa chạy – mô phỏng nội dung PR” và mô tả kế hoạch kiểm tra dự định.

### Phần D — Mô phỏng thay đổi sau review

Giả sử reviewer góp ý thêm testcase `quantity = null` và yêu cầu sửa response error. Hãy:

1. Cập nhật phạm vi thay đổi và hành vi trước/sau.
2. Bổ sung kịch bản test cần chạy, cập nhật kết quả theo commit mới.
3. Chỉ rõ liệu việc đổi response có ảnh hưởng tương thích ngược không.
4. Ghi nhận comment đã xử lý và hỏi reviewer xác nhận điểm liên quan.
5. Kiểm tra lại merge checks sau lần push mới nếu có môi trường Bitbucket thật.

### Tiêu chí nghiệm thu

| Tiêu chí | Đạt khi |
| --- | --- |
| **Tiêu đề** | Cụ thể, đúng mục tiêu, không chứa dữ liệu nhạy cảm. |
| **WHY** | Reviewer biết vấn đề hiện tại và giá trị của thay đổi. |
| **WHAT** | Phân biệt code/test/docs đã đổi và out-of-scope; khớp diff. |
| **Evidence** | Có lệnh/kịch bản, kết quả trung thực, link CI/SHA khi có. |
| **Rủi ro** | Nhắc API, dữ liệu, CI/CD/deployment nếu liên quan; không hứa rollback vô căn cứ. |
| **Reviewability** | Người khác biết cần đọc file nào, test nào và câu hỏi thiết kế nào. |
| **Cập nhật** | Sau feedback, mô tả được cập nhật cùng diff và trạng thái kiểm tra. |

## 14. Câu hỏi tự kiểm tra

**1. Tiêu đề `Fix bug` thiếu thông tin gì?**  
Thiếu thành phần và hành vi được sửa. Một tiêu đề như `fix(checkout): chặn số lượng giỏ hàng âm` cho biết cả phạm vi lẫn kết quả.

**2. Một PR có link ticket đầy đủ thì có cần mô tả mục đích không?**  
Có. Mục đích ngắn trong PR giúp reviewer hiểu ngay và giữ bối cảnh khi ticket bị đổi hoặc người đọc không có quyền xem.

**3. Vì sao cần ghi “ngoài phạm vi”?**  
Để reviewer phân biệt việc chưa làm có chủ ý với việc bị bỏ sót, tránh mở rộng scope vô hạn trong một PR.

**4. “`npm test` PASS” đã đủ bằng chứng chưa?**  
Chưa hẳn. Nên nêu môi trường, kết quả thật, bộ test và liên kết với commit hiện tại; cần kiểm tra thêm integration/manual nếu thay đổi đòi hỏi.

**5. Pipeline xanh có bảo đảm mọi hành vi đúng không?**  
Không. Nó cho biết các bước được cấu hình trong pipeline run đã thành công. Phạm vi test/scan có thể chưa bao phủ rủi ro ngoài bộ kiểm tra đó.

**6. Sau khi tác giả push thêm commit, có cần cập nhật phần kiểm thử không?**  
Có. Test và link CI phải tương ứng với phiên bản mới của PR; reviewer cần biết thay đổi nào đã được xác minh.

**7. Mô tả PR có thay thế branch restrictions hoặc merge checks không?**  
Không. Đây là thông tin giúp review; quyền push/merge và điều kiện bắt buộc do Bitbucket và chính sách nhóm kiểm soát.

**8. Vì sao phải xác minh source và destination của PR?**  
Vì PR có thể đến từ nhánh hoặc fork khác; chọn nhầm nơi merge có thể làm sai dòng tích hợp và quy trình phát hành.

**9. PR CI/CD nên ghi những bằng chứng nào?**  
Cấu hình/triggers đã đổi, job/run thực tế, trạng thái kiểm tra, commit SHA, rủi ro quyền secret, runner và deployment.

**10. Nếu chưa chạy integration test do thiếu staging, nên viết gì?**  
Ghi rõ chưa chạy, lý do, phần chưa được xác minh và kế hoạch xử lý; không đánh dấu pass hoặc yêu cầu merge vượt chính sách.

**11. Vì sao “revert PR” chưa đủ cho mọi migration?**  
Vì revert mã không tự khôi phục dữ liệu đã thay đổi hoặc xóa; cần phương án migration/khôi phục riêng.

**12. Nếu mô tả PR quá dài, nên làm gì?**  
Giữ phần mục tiêu, phạm vi và kiểm tra dễ quét; đưa chi tiết thiết kế vào liên kết/appendix có kiểm soát truy cập, đồng thời chỉ rõ điểm reviewer cần đánh giá.

## Tóm tắt

Một pull request có thể review tốt cần **tiêu đề nêu thay đổi cụ thể** và **mô tả trả lời rõ mục đích, phạm vi, bằng chứng kiểm tra**. Mục đích giải thích vì sao thay đổi cần thiết; phạm vi xác định phần được sửa và phần chủ ý chưa sửa; bằng chứng nêu cách kiểm thử, kết quả thật, môi trường và commit liên quan. Với thay đổi có rủi ro, cần bổ sung tương thích ngược, CI/CD, webhook, runner, deployment và phương án xử lý sự cố. Khi PR được cập nhật sau feedback, tác giả cũng phải cập nhật mô tả và trạng thái kiểm tra. Thói quen này giúp nhóm sử dụng Bitbucket để review, merge và phát hành có kiểm soát thay vì chỉ chuyển commit giữa các nhánh.
