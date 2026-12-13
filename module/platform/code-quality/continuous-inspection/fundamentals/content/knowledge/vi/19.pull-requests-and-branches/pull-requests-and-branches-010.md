# Đổi tên nhánh, force push và các lần chạy bị thay thế

Trong quá trình phát triển, nhóm có thể cần đổi tên feature branch, rebase lịch sử commit hoặc force push để cập nhật nhánh nguồn của một pull request (PR). Những thao tác này làm thay đổi tên ref hoặc định danh commit mà CI đang theo dõi. Nếu pipeline, status check và artifact không được liên kết đúng, dashboard có thể hiển thị kết quả của commit cũ như thể đó là kết quả mới nhất, PR có thể bị kẹt ở trạng thái chờ hoặc một lần chạy đã bị thay thế vẫn được hiểu nhầm là đã đạt.

Vì vậy, quản lý nhánh cần xem cả Git và hệ thống kiểm tra chất lượng. Tên nhánh là một ref có thể đổi; commit SHA xác định nội dung cụ thể; mỗi lần chạy CI phải gắn với đúng ref và SHA. Đổi tên nhánh cần cập nhật các chính sách phụ thuộc tên. Force push cần bảo vệ công việc của người khác. Khi có commit mới, kết quả của lần chạy cũ phải được đánh dấu là cũ hoặc bị thay thế và không được dùng để phê duyệt phiên bản mới.

## Ba khái niệm cần phân biệt

| Khái niệm | Điều thay đổi | Ảnh hưởng đến CI/PR |
|---|---|---|
| **Đổi tên nhánh** | Tên ref thay đổi, nội dung commit có thể giữ nguyên. | Trigger, branch filter, PR source branch và branch protection có thể cần cập nhật. |
| **Force push** | Ref từ xa được cập nhật theo lịch sử khác; một hoặc nhiều commit cũ có thể không còn nằm trên nhánh. | SHA của head có thể đổi; CI cần chạy lại và kết quả gắn với SHA cũ trở nên stale. |
| **Run bị thay thế (superseded)** | Một lần chạy CI cũ không còn đại diện cho phiên bản mới nhất của PR/branch. | Không được dùng trạng thái hoặc artifact cũ để đánh giá commit mới. |

Đổi tên nhánh không nhất thiết thay đổi commit SHA. Force push không nhất thiết đổi tên nhánh nhưng có thể thay đổi toàn bộ chuỗi commit mà nhánh trỏ tới. Một lần chạy bị thay thế có thể xảy ra khi push commit mới, force push, rebase, cập nhật target branch hoặc khi hệ thống hủy run cũ để ưu tiên run mới.

## Đổi tên nhánh trong Git

Trong Git, nhánh là một tham chiếu tới commit. Đổi tên nhánh cục bộ chỉ thay tên ref trong repository hiện tại; nó không tự động đổi tên nhánh trên remote hoặc cập nhật cấu hình của dịch vụ quản lý mã nguồn.

### Đổi tên nhánh cục bộ

Nếu đang đứng trên nhánh cần đổi tên:

```bash
git branch -m new-name
```

Nếu đang ở nhánh khác, chỉ rõ tên cũ và tên mới:

```bash
git branch -m old-name new-name
```

Lệnh `-m` đổi tên nhánh cục bộ. Nếu tên mới đã tồn tại, Git sẽ từ chối để tránh ghi đè ngoài ý muốn. Không nên dùng tùy chọn ghi đè tên nhánh nếu chưa xác minh nhánh đích.

### Đẩy tên mới lên remote

Sau khi đổi tên local, đẩy nhánh mới và thiết lập upstream:

```bash
git push -u origin new-name
```

Lúc này remote có thể cùng lúc có cả `old-name` và `new-name`. Chỉ xóa nhánh cũ sau khi đã xác minh nhánh mới tồn tại, PR đã chuyển sang nhánh mới hoặc được tạo lại theo quy trình của nền tảng, và các job/policy đã được cập nhật:

```bash
git push origin --delete old-name
```

Không xóa nhánh cũ ngay nếu PR đang mở hoặc một nhóm khác còn dựa vào nó. Với nhánh dùng chung, cần thông báo trước và thống nhất thời điểm chuyển đổi.

### Cập nhật các bản clone khác

Sau khi remote đổi tên, người dùng khác có thể làm mới thông tin ref:

```bash
git fetch origin --prune
git branch -m old-name new-name
git branch --set-upstream-to=origin/new-name new-name
```

Các lệnh trên giả định người dùng đã có nhánh local `old-name` và remote đã có `origin/new-name`. Nếu nhánh local chưa tồn tại hoặc đã được đổi tên, chỉ thực hiện bước phù hợp. `git fetch --prune` dọn các remote-tracking ref không còn tồn tại; nó không tự xóa nhánh local.

## Trình tự đổi tên nhánh an toàn

Trước khi đổi tên, kiểm tra PR đang mở, người đang làm việc trên nhánh, workflow trigger và các chính sách repository. Một trình tự thường dùng:

1. **Thông báo và xác định phạm vi:** ghi nhận nhánh cũ, tên mới, PR liên quan và các nhóm đang sử dụng.
2. **Kiểm tra trạng thái hiện tại:** xác nhận remote, commit head, working tree và upstream.
3. **Đổi tên local:** dùng `git branch -m` và xác nhận nhánh mới trỏ tới đúng commit.
4. **Push nhánh mới:** dùng `git push -u` để tạo remote ref và upstream tracking.
5. **Cập nhật PR:** kiểm tra nền tảng có tự cập nhật head branch hay cần chỉnh sửa/tạo lại PR.
6. **Cập nhật policy và automation:** sửa branch filters, protection/rulesets, release rules, deployment conditions và scheduled scans.
7. **Kiểm tra CI:** xác nhận workflow chạy trên tên mới và status check gắn với đúng PR/head SHA.
8. **Xác nhận reviewer và owner:** kiểm tra CODEOWNERS, approvals, merge queue và người chịu trách nhiệm.
9. **Xóa remote branch cũ:** chỉ sau khi các tham chiếu đã được chuyển và không còn consumer cần tên cũ.
10. **Thông báo hoàn tất:** hướng dẫn người dùng khác fetch/prune và cập nhật upstream.

Không nên xóa nhánh cũ trước khi PR, workflow và người dùng khác được chuyển. Trong một khoảng chuyển tiếp ngắn, hai tên có thể cùng tồn tại; cần tránh để hai nhánh tiếp tục nhận commit độc lập.

## PR đang mở khi đổi tên nhánh

Hành vi của PR khi đổi tên head branch phụ thuộc nền tảng quản lý repository và cách tích hợp CI. Một số dịch vụ có thể tự cập nhật PR; một số tích hợp bên ngoài, webhook hoặc công cụ review có thể vẫn lưu tên cũ. Vì vậy, sau khi đổi tên, cần kiểm tra trực tiếp:

- PR còn mở và trỏ tới đúng repository, source branch và target branch không?
- Diff có còn đúng với thay đổi dự kiến không?
- Reviewer, approvals, conversations và liên kết ticket có được giữ không?
- Required status checks có xuất hiện cho head SHA hiện tại không?
- Merge queue hoặc quy tắc cập nhật target branch có hoạt động không?
- Automation tạo release note, preview environment hoặc deployment có nhận diện tên mới không?

Nếu nền tảng không hỗ trợ chuyển đổi tự động, nhóm có thể phải tạo PR mới và liên kết PR cũ để giữ lịch sử review. Không nên giả định đổi tên local hoặc push nhánh mới đã chuyển PR.

### Các cấu hình thường phụ thuộc tên nhánh

Tìm và cập nhật các cấu hình sau nếu chúng dùng tên cũ hoặc pattern chứa tên cũ:

- CI triggers và branch filters.
- Branch protection, rulesets và required status checks.
- Quy tắc merge queue và điều kiện cập nhật nhánh.
- Release branch pattern, tag/release automation và versioning scripts.
- Deployment environment, preview environment và điều kiện publish.
- Scheduled scan chỉ chạy trên một số nhánh.
- Dashboard, badge, webhook, bot và công cụ review ngoài.
- Script local, tài liệu onboarding và liên kết trong ticket.

Không cần thay đổi mọi cấu hình nếu chúng dùng pattern chung như `feature/*`. Hãy kiểm tra chính xác những nơi có tham chiếu cứng tới tên cũ. Với policy bảo vệ nhánh, cần xác minh tên mới thực sự nằm trong phạm vi được bảo vệ.

## Force push thay đổi lịch sử nhánh như thế nào?

Force push cập nhật ref trên remote bất kể lịch sử mới có phải là fast-forward từ ref cũ hay không. Nó thường được dùng sau khi rebase, squash hoặc chỉnh sửa chuỗi commit trên feature branch. Vì các commit cũ có thể bị thay bằng commit mới, SHA thay đổi dù nội dung cuối cùng có thể tương tự.

Ví dụ, trước rebase nhánh có lịch sử:

```text
A---B---C  origin/feature/payment
```

Sau khi rebase lên target branch mới, lịch sử có thể trở thành:

```text
A---D---E  feature/payment
```

Commit `B` và `C` đã được thay bằng `D` và `E`. Dù thay đổi nội dung tương đương, SHA không giống nhau vì commit chứa thông tin cha, metadata và nội dung. CI cần xem `E` là một head mới và chạy kiểm tra tương ứng.

### Ưu tiên `--force-with-lease`

Khi cần cập nhật non-fast-forward cho feature branch, ưu tiên:

```bash
git push --force-with-lease origin feature/payment
```

`--force-with-lease` yêu cầu remote ref vẫn ở trạng thái mà local dự kiến, giúp tránh ghi đè một cập nhật từ người khác mà local chưa biết. Nếu remote đã thay đổi ngoài dự kiến, push sẽ bị từ chối để người dùng fetch và xem xét.

Với quy trình cần xác nhận rõ SHA mong đợi, có thể dùng dạng chỉ định ref và expected object ID:

```bash
git push --force-with-lease=refs/heads/feature/payment:<expected-remote-sha> origin HEAD:refs/heads/feature/payment
```

Thay `<expected-remote-sha>` bằng SHA của remote branch đã kiểm tra trước đó. Cách chỉ định tường minh giúp xác định chính xác remote state mà thao tác được phép thay thế. Cần lấy SHA từ đúng remote và đúng thời điểm; không dùng một giá trị cũ tùy tiện.

Tránh dùng `git push --force` như thói quen. Nó có thể ghi đè commit mới của người khác nếu nhiều người cùng làm trên một nhánh. Nếu lệnh lease bị từ chối, đừng lập tức chuyển sang `--force`; hãy fetch, xem commit mới và phối hợp với người đang làm việc trên nhánh.

## Khi nào không nên force push?

Không force push các nhánh dùng chung hoặc nhánh đã được công bố như `main`, `develop`, release branch, trừ khi có quy trình quản trị đặc biệt và được phê duyệt rõ ràng. Viết lại lịch sử nhánh chính có thể làm mất commit mà các clone khác đã dựa vào, gây lệch trạng thái, làm hỏng audit trail và khiến CI/release automation khó truy vết.

Với nhánh feature do một người sở hữu, force push sau rebase thường có thể chấp nhận nếu nhóm đã thống nhất. Với nhánh feature dùng chung, hãy thông báo và xác nhận mọi contributor đã đồng bộ. Nếu cần sửa nội dung đã hợp nhất vào main, ưu tiên commit sửa tiếp theo hoặc revert có kiểm soát thay vì viết lại lịch sử đã công bố.

Branch protection thường có thể chặn force push. Không nên tắt bảo vệ chỉ để hoàn tất một thao tác cá nhân. Nếu có nhu cầu hợp lệ, dùng quyền và quy trình ngoại lệ có audit; khôi phục policy ngay sau đó theo quy trình quản trị.

## Ảnh hưởng của force push đến PR và CI

Sau force push, PR thường tiếp tục trỏ tới cùng tên nhánh nhưng head SHA thay đổi. Hệ thống quản lý PR có thể cập nhật diff, invalidates approvals hoặc yêu cầu review lại tùy policy. CI nhận event cập nhật nhánh/PR và có thể khởi chạy pipeline mới.

Các tác động cần kiểm tra:

- **Head SHA mới:** kết quả build, test, scanner và Quality Gate của SHA cũ không chứng minh SHA mới đạt.
- **Diff thay đổi:** rebase có thể làm thay đổi tập commit hiển thị hoặc cách nền tảng tính merge base.
- **Review stale:** approvals hoặc review thread có thể cần xác nhận lại nếu nội dung đã thay đổi đáng kể.
- **Status check:** status cũ cần được giữ đúng với SHA cũ; check cho SHA mới phải được tạo và hoàn tất.
- **Coverage/test artifact:** report phải được tạo từ source và test của snapshot mới.
- **Security scan:** kết quả cần gắn với commit mới và dependency state tương ứng.
- **Merge queue:** PR có thể bị loại khỏi queue hoặc cần kiểm tra lại sau khi head thay đổi.

Không nên dùng trạng thái xanh của commit trước rebase để cho phép merge commit sau rebase. Nếu nội dung cuối cùng giống nhau, vẫn cần xác nhận bằng lần chạy gắn với SHA mới theo chính sách repository.

## Run bị thay thế (superseded) là gì?

Một lần chạy CI bị thay thế khi một phiên bản mới hơn của cùng nhánh/PR trở thành đối tượng cần đánh giá. Ví dụ:

- Developer push commit `C2` khi pipeline cho `C1` vẫn đang chạy.
- Force push sau rebase tạo head SHA mới.
- PR được cập nhật sau khi target branch tiến lên.
- Merge queue tạo một ref thử nghiệm mới sau khi hàng đợi thay đổi.
- Người vận hành khởi chạy pipeline mới với cấu hình hoặc snapshot mới.

Hệ thống có thể tiếp tục để run cũ hoàn tất, hoặc hủy nó để tiết kiệm tài nguyên. Dù cách nào, trạng thái của run cũ phải thể hiện nó không còn là kết quả có thẩm quyền cho head hiện tại.

Các nhãn thường gặp gồm `cancelled`, `superseded`, `outdated` hoặc `stale`; tên cụ thể phụ thuộc nền tảng. Chúng không đồng nghĩa với `passed`. Run bị thay thế chưa đưa ra kết luận về chất lượng của commit mới.

## Quản lý concurrency và hủy run cũ

CI có thể dùng concurrency group để chỉ cho phép một pipeline đang hoạt động trên cùng PR hoặc branch. Khi có run mới, nền tảng có thể hủy run trước đó. Đây là cách giảm chi phí khi nhiều commit được push liên tiếp.

Ví dụ pseudocode:

```yaml
# Pseudocode trung lập nền tảng.
concurrency:
  group: quality-pr-<pull-request-id>
  cancel-in-progress: true
```

Đoạn trên minh họa ý tưởng gom các run theo PR và hủy run đang chạy khi có run mới. Cú pháp, phạm vi group và thứ tự hủy phụ thuộc CI provider. Không nên dùng chung một concurrency group cho PR, main branch và scheduled scan nếu việc hủy chéo có thể làm mất lần quét cần thiết.

Khi thiết kế cancellation:

- Dùng khóa theo PR ID hoặc branch/ref phù hợp, không chỉ theo tên job chung.
- Tách nhóm concurrency cho PR, main branch, release và scheduled scan.
- Đảm bảo run mới nhất không bị hủy bởi một event cũ đến trễ.
- Giữ log của run bị hủy để có thể chẩn đoán.
- Dọn artifact tạm nhưng giữ bằng chứng cần thiết theo retention policy.
- Bước tổng hợp trạng thái phải nhận diện cancellation và không chuyển nó thành success.

Hủy run cũ là tối ưu tài nguyên, không phải bằng chứng rằng kiểm tra đã đạt. Nếu run cũ đã gửi một status check hoặc comment trước khi bị hủy, hệ thống cần tránh để thông tin đó gây hiểu nhầm về head hiện tại.

## Tránh race condition khi publish kết quả

Một tình huống nguy hiểm xảy ra khi run cũ hoàn tất muộn hơn run mới. Ví dụ:

1. Run `R1` bắt đầu trên SHA `C1`.
2. Developer push SHA `C2`; run `R2` bắt đầu.
3. `R2` hoàn tất và Quality Gate pass.
4. `R1` hoàn tất sau đó và gửi một trạng thái hoặc comment cũ.

Nếu hệ thống chỉ ghi status theo tên check mà không kiểm tra commit, kết quả `R1` có thể làm giao diện PR khó hiểu hoặc ghi đè trạng thái tổng hợp. Mọi kết quả cần gắn với commit SHA và run ID. Trước khi công bố trạng thái tổng hợp cho PR, nên kiểm tra head SHA hiện tại vẫn bằng SHA mà run đã phân tích. Nếu không khớp, đánh dấu run là stale/superseded và không dùng nó để cập nhật trạng thái cho head mới.

Các nguyên tắc quan trọng:

- Lưu `repository`, `PR ID`, `head SHA`, `base SHA`, `run ID` và thời điểm chạy.
- Status check cần được công bố trên đúng SHA mà CI đã checkout.
- Không tái sử dụng kết quả của SHA cũ cho SHA mới chỉ vì branch name giống nhau.
- Artifact phải có đường dẫn hoặc metadata phân biệt run và commit.
- Comment bot cần chỉ rõ commit được phân tích và tránh đăng nhận xét lỗi thời như kết luận hiện tại.
- Khi run bị thay thế, cập nhật trạng thái cũ thành stale/cancelled nếu nền tảng hỗ trợ.

## Quản lý artifact và báo cáo của từng run

Coverage report, test result, scanner report và log cần gắn với một lần chạy cụ thể. Nếu nhiều run cùng ghi vào một đường dẫn như `reports/coverage.xml`, run mới có thể ghi đè report của run cũ hoặc scanner có thể đọc nhầm artifact.

Nên lưu metadata như:

| Trường | Mục đích |
|---|---|
| Run ID | Phân biệt lần chạy trong cùng PR/branch. |
| Source/head SHA | Xác định nội dung mã được kiểm tra. |
| Base SHA/target branch | Xác định phạm vi diff và baseline PR. |
| Trigger/event | Biết run đến từ push, PR update, merge queue hay lịch. |
| Tool/config version | Tái lập scanner, profile và tham số. |
| Artifact name/path | Tránh ghi đè và truy xuất đúng report. |
| Run status | Phân biệt pass, fail, cancelled và superseded. |

Khi một run bị hủy giữa chừng, artifact có thể không đầy đủ. Không nhập một report dở dang hoặc report được tạo từ commit khác. Scanner cần fail hoặc đánh dấu thiếu dữ liệu theo chính sách thay vì âm thầm sử dụng artifact cũ.

## Đổi tên nhánh và force push có thể kết hợp

Một quy trình rebase có thể đi cùng đổi tên nhánh, ví dụ đổi `feature/old-refund` thành `feature/refund-policy` rồi cập nhật lịch sử theo `main` mới nhất. Nên tách các thay đổi và xác minh từng bước:

1. Đổi tên local và push tên remote mới.
2. Cập nhật PR hoặc tạo PR mới theo hành vi của nền tảng.
3. Cập nhật branch filter, policy và automation.
4. Fetch target branch mới nhất và thực hiện rebase trên local.
5. Kiểm tra diff, commit list và test trước khi force push.
6. Dùng `--force-with-lease` để cập nhật remote branch đã thống nhất.
7. Xác nhận PR head SHA mới và các required checks chạy lại.
8. Xóa branch ref cũ sau khi không còn tham chiếu cần thiết.

Nếu thực hiện tất cả trong một lần mà không lưu trạng thái trung gian, khi PR hoặc CI bị lỗi sẽ khó xác định nguyên nhân đến từ đổi tên, rebase hay cấu hình trigger. Tách bước giúp dễ rollback và điều tra hơn.

## Ví dụ: run cũ bị hủy sau khi force push

Một PR `#248` đang chạy CI trên head SHA `a83f10c`. Pipeline thực hiện unit test, tạo coverage report và phân tích mã. Developer phát hiện commit history cần được rebase lên `main`, sau đó force push bằng `--force-with-lease`. Head mới của PR là `d41b6e2`.

Nền tảng phát sự kiện cập nhật PR và khởi chạy run mới. Run cũ bị hủy do concurrency policy. Hệ thống nên thể hiện:

| Run | Head SHA | Trạng thái | Có được dùng để phê duyệt head hiện tại? |
|---|---|---|---|
| `R-248-1` | `a83f10c` | Cancelled/Superseded | Không. Chỉ giữ làm lịch sử. |
| `R-248-2` | `d41b6e2` | Running rồi Passed | Có, sau khi mọi required checks hoàn tất. |

Coverage report của `R-248-1` không được dùng cho `d41b6e2`. Status check xanh trên SHA cũ cũng không chứng minh SHA mới đạt. Khi `R-248-2` hoàn tất, bot có thể cập nhật PR với kết quả của commit mới và liên kết tới report tương ứng.

Nếu `R-248-1` hoàn tất muộn và cố gửi comment, bot cần nhận ra head hiện tại không còn là `a83f10c`, đánh dấu kết quả cũ là stale và không thay đổi status tổng hợp của SHA mới.

## Quy trình xử lý khi PR bị kẹt sau đổi tên hoặc force push

Khi PR không nhận status check hoặc vẫn hiển thị kết quả cũ, hãy kiểm tra theo thứ tự:

1. **Xác nhận head:** lấy tên source branch và head SHA hiện tại từ PR.
2. **Xác nhận remote:** kiểm tra nhánh remote tồn tại, đúng repository và đúng upstream.
3. **Kiểm tra trigger:** workflow có chạy cho tên branch mới hoặc event force push/PR synchronize không?
4. **Kiểm tra run mới nhất:** run nào gắn với head SHA hiện tại; run cũ có bị cancelled/superseded không?
5. **Kiểm tra required check:** tên/context có khớp chính sách repository không; check tổng hợp có được phát ra không?
6. **Kiểm tra artifact:** test/coverage/scanner report có thuộc đúng run và SHA không?
7. **Kiểm tra branch freshness:** target branch có tiến lên và yêu cầu update/merge queue có khiến PR cần chạy lại không?
8. **Kiểm tra review:** approval có bị stale hoặc cần Code Owner review lại không?
9. **Chạy lại có kiểm soát:** nếu dữ liệu hoặc trigger bị lỗi, khởi chạy workflow phù hợp trên đúng SHA và ghi nhận nguyên nhân.

Không nên xóa PR hoặc tạo lại ngay khi status check bị kẹt. Trước hết hãy xác định nhánh, SHA, run ID và check nào đang thiếu. Tạo PR mới có thể làm mất lịch sử review hoặc gây thêm các bản ghi finding trùng lặp.

## Chính sách an toàn cho nhánh dùng chung

Đối với `main`, `develop` và release branch, nhóm nên:

- Hạn chế force push bằng branch protection/ruleset.
- Yêu cầu PR và review theo mức rủi ro.
- Dùng merge queue hoặc yêu cầu cập nhật target khi phù hợp.
- Bảo đảm CI kiểm tra đúng commit sẽ được hợp nhất.
- Giới hạn quyền bypass và lưu audit record.
- Có quy trình phục hồi nếu ref bị thay đổi ngoài dự kiến.

Nếu nhánh dùng chung bị force push ngoài quy trình, dừng các thao tác ghi tiếp theo, xác định SHA trước/sau và người thực hiện, thông báo owner repository, rồi khôi phục ref theo quyết định có kiểm soát. Không tự động push lại một SHA cũ khi chưa xác định các commit hợp lệ được thêm trong khoảng đó.

## Theo dõi sức khỏe của nhánh và các lần chạy

Các chỉ số sau giúp phát hiện vấn đề trong quản lý branch và CI:

- Số lần force push trên feature branch và nhánh được bảo vệ.
- Số lần đổi tên nhánh chưa cập nhật branch filter hoặc policy.
- Tỷ lệ PR có required checks gắn đúng head SHA.
- Số run bị cancelled/superseded và thời gian runner được tiết kiệm.
- Số lần run cũ publish trạng thái hoặc comment sau khi head đã đổi.
- Tỷ lệ report bị thiếu, sai SHA hoặc bị ghi đè giữa các run.
- Thời gian từ force push đến khi check mới nhất hoàn tất.
- Số PR bị kẹt do check name, branch filter hoặc merge queue không khớp.
- Số lần bypass branch protection và kết quả hậu kiểm.

Không nên đặt mục tiêu giảm force push bằng cách cấm mọi thao tác viết lại lịch sử trên feature branch nếu nhóm có quy trình rebase hợp lý. Mục tiêu là tránh mất công việc, giữ audit trail và bảo đảm kết quả CI luôn phản ánh đúng snapshot đang được xem xét.

## Checklist đổi tên nhánh, force push và run superseded

- [ ] Đã xác định nhánh local, remote, repository và PR liên quan.
- [ ] Đổi tên local và push nhánh mới trước khi xóa remote branch cũ.
- [ ] PR, reviewer, target branch và liên kết công việc vẫn trỏ đúng sau đổi tên.
- [ ] Branch filters, protection/rulesets, release và scheduled workflows đã được cập nhật.
- [ ] Các contributor khác đã đồng bộ remote-tracking branch và upstream.
- [ ] Force push chỉ áp dụng cho nhánh được phép viết lại lịch sử.
- [ ] Đã fetch và xem thay đổi remote trước khi force push.
- [ ] Dùng `--force-with-lease` hoặc expected SHA tường minh thay cho force push mù.
- [ ] Không force push nhánh dùng chung/nhánh được bảo vệ nếu không có phê duyệt đặc biệt.
- [ ] Run mới gắn với head SHA mới và đúng base SHA/target branch.
- [ ] Run cũ được đánh dấu cancelled/superseded/stale và không được xem là pass cho head mới.
- [ ] Artifact và report có run ID/SHA, không bị ghi đè hoặc tái sử dụng sai.
- [ ] Bot/status publisher kiểm tra head SHA trước khi cập nhật kết quả tổng hợp.
- [ ] Required checks, approvals và merge queue được xác nhận lại trước khi merge.

Đổi tên nhánh, force push và hủy run cũ đều có thể làm thay đổi mối liên hệ giữa PR, commit và kết quả CI. Hãy quản lý ref từ xa theo trình tự, dùng `--force-with-lease` để tránh ghi đè cập nhật chưa biết, và gắn mọi status/artifact với đúng SHA cùng run ID. Khi một run bị thay thế, giữ nó như lịch sử và loại khỏi quyết định cho head hiện tại. Nhờ vậy, PR chỉ được hợp nhất dựa trên kiểm tra của phiên bản mã thực sự sẽ đi vào nhánh đích.
