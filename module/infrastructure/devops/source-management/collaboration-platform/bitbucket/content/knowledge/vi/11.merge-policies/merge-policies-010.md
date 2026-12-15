# Sử dụng merge queue và xử lý pull request rời hàng đợi khi được hỗ trợ

Trong repository có nhiều nhóm cùng đưa thay đổi vào `main`, một pull request (PR) có thể đã được review và kiểm thử thành công nhưng vẫn gặp lỗi ngay sau khi merge. Nguyên nhân là các PR được kiểm tra riêng lẻ trên những trạng thái mã khác nhau; khi hai thay đổi được tích hợp liên tiếp, chúng có thể xung đột về logic hoặc làm hỏng build. **Merge queue** giải quyết vấn đề này bằng cách xếp PR theo thứ tự, tạo kết quả hợp nhất dự kiến và chạy kiểm thử trên trạng thái mã mà nhánh đích thực sự sẽ nhận.

Bài học thuộc mô-đun **COLLABORATION_BITBUCKET**, nơi nhóm quản lý workspace, repository Git, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và quy trình phát hành. Nội dung tập trung vào **Bitbucket Cloud** và có phần riêng về **Bitbucket Data Center** khi phiên bản hỗ trợ merge queue. Tên menu và khả năng có thể thay đổi theo sản phẩm, phiên bản và gói dịch vụ; luôn kiểm tra tài liệu tương ứng với môi trường đang vận hành.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao một PR đã pass kiểm thử riêng vẫn có thể làm hỏng nhánh đích sau merge.
2. Mô tả cách merge queue xếp hàng, tạo merge result commit và kiểm thử trạng thái tích hợp dự kiến.
3. Phân biệt kiểm thử PR, kiểm thử merge queue và thao tác merge thông thường.
4. Cấu hình merge queue trên Bitbucket Cloud với đúng target branch, queue name, build concurrency và `merge-queues` pipeline.
5. Theo dõi thứ tự, trạng thái và kết quả của PR trong queue; xử lý PR bị loại khỏi queue do build lỗi hoặc conflict.
6. Phân biệt thao tác loại một PR khỏi queue với drain, clear, deactivate và delete toàn bộ queue.
7. Nhận biết giới hạn khi dùng fork, runner, branch restrictions và deployment permissions.
8. Đối chiếu khác biệt quan trọng giữa merge queue của Bitbucket Cloud và Data Center.

## 2. Vì sao cần merge queue?

Giả sử hai PR được tạo từ cùng trạng thái `main`:

- **PR A** thay đổi cách tính phí vận chuyển.
- **PR B** thay đổi cách tính tổng đơn hàng và cũng đọc giá trị phí vận chuyển.

Khi kiểm thử riêng, mỗi PR đều có thể pass vì chưa chứa thay đổi của PR còn lại. Nếu merge A trước rồi merge B mà không kiểm tra lại B trên trạng thái mới, tương tác giữa hai thay đổi có thể làm build hỏng hoặc kết quả tính tiền sai.

Merge queue đưa các PR sẵn sàng merge vào một hàng đợi theo thứ tự. Bitbucket tạo **merge result commit** cho từng PR, đại diện cho trạng thái nhánh đích nếu PR đó được hợp nhất sau những thay đổi đang đứng trước nó trong queue. Pipeline chạy trên commit kết quả này. Chỉ khi kiểm tra đạt và không có conflict, Bitbucket mới cập nhật nhánh đích và đánh dấu PR là Merged.

| Cách merge | Nội dung được kiểm tra | Rủi ro còn lại |
| --- | --- | --- |
| Merge PR ngay sau khi PR riêng pass | Commit của PR so với trạng thái đích tại lúc kiểm thử riêng | Nhánh đích có thể đã thay đổi hoặc PR khác vừa merge; tổ hợp thay đổi có thể chưa được kiểm tra. |
| Merge qua queue | Merge result commit phản ánh trạng thái dự kiến sẽ vào nhánh đích, gồm các thay đổi đứng trước PR trong queue | Vẫn cần test đủ tốt, cấu hình pipeline đúng và quản lý thứ tự/ngoại lệ. |

### 2.1. Luồng xử lý ở mức khái niệm

```mermaid
flowchart TD
    A["PR được tạo<br/>target = main"]
    B["Review và merge checks đạt"]
    C["Add to Merge Queue"]
    D["Xếp theo thứ tự queue"]
    E["Tạo merge result commit"]
    F["Chạy merge-queue pipeline"]
    G{"Build pass và không conflict?"}
    H["Cập nhật main<br/>PR = Merged"]
    I["Loại PR khỏi queue<br/>PR vẫn Open"]
    J["Sửa lỗi / cập nhật PR<br/>đủ điều kiện thì queue lại"]
    A --> B --> C --> D --> E --> F --> G
    G -->|"Có"| H
    G -->|"Không"| I --> J --> B
```

Điểm quan trọng: **queue kiểm tra phần tích hợp dự kiến**, không chỉ chạy lại đúng bộ test trên source branch. Đây là lý do merge queue hữu ích với nhánh có nhiều PR liên tục hoặc nhiều thay đổi có thể tương tác.

## 3. Thuật ngữ cần phân biệt

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Target branch** | Nhánh nhận thay đổi sau khi merge, ví dụ `main`. |
| **Merge queue** | Hàng đợi PR được cấu hình cho một target branch. |
| **Queue position/rank** | Vị trí PR trong thứ tự chờ xử lý. |
| **Merge result commit** | Commit tạm mô phỏng kết quả hợp nhất PR vào trạng thái target hiện tại và các thay đổi đứng trước nó trong queue. |
| **Merge queue pipeline** | Pipeline được kích hoạt khi PR vào queue và kiểm tra merge result commit. |
| **Build concurrency** | Số lượt kiểm thử queue có thể chạy đồng thời; không làm thay đổi thứ tự merge cuối cùng. |
| **Queued PR** | PR đang là một mục trong merge queue; bản thân PR vẫn có vòng đời Open cho tới khi được merge hoặc có quyết định khác. |
| **Drain** | Ngừng nhận PR mới; các mục hiện có tiếp tục được xử lý. |
| **Clear** | Xóa các mục đang xếp hàng và dừng build queue đang chạy, theo điều kiện trạng thái được hỗ trợ. |
| **Deactivate** | Tắt queue; các PR hiện có bị đưa ra khỏi queue và queue chuyển Inactive. |

Merge queue **không thay thế** pull request, review, branch restrictions hay merge checks. Nó bổ sung một bước kiểm thử tích hợp có thứ tự trước khi cập nhật target branch.

## 4. Điều kiện sử dụng trên Bitbucket Cloud

Theo tài liệu Bitbucket Cloud hiện hành, trước khi tạo merge queue cần đáp ứng:

1. Workspace dùng gói trả phí **Standard hoặc Premium**.
2. **Bitbucket Pipelines** đã được bật cho repository.
3. Repository đã có cấu hình merge queue.
4. File `bitbucket-pipelines.yml` ở target branch có selector `merge-queues` với key trùng chính xác tên queue đã cấu hình.
5. Người tạo/quản lý queue có quyền **Repository Admin**.

Nếu thiếu cấu hình `merge-queues` tương ứng, PR nhắm tới target branch đó có thể ở trạng thái không thể merge và vẫn Open với thông báo chưa đáp ứng yêu cầu merge queue. Vì vậy, nên chuẩn bị và kiểm tra pipeline trước khi kích hoạt queue cho nhánh quan trọng.

**Phạm vi fork:** Merge queue của Bitbucket Cloud hiện không hỗ trợ repository fork. Nếu repository là fork, không thể dùng merge queue để hợp nhất PR từ fork về repository cha. Với luồng cộng tác này, hãy kiểm tra đúng loại repository trước khi thiết kế quy trình.

## 5. Cấu hình merge queue trên Bitbucket Cloud

### 5.1. Chuẩn bị repository và pipeline

Ví dụ: workspace `acme-eng` có repository `checkout-api`, nhánh đích `main`. Nhóm muốn đặt queue tên `mergequeue-main`.

Trước khi cấu hình:

- Xác nhận `main` là target branch đúng; PR sẽ có **destination branch = main**.
- Kiểm tra Pipelines đã bật và pipeline PR hiện tại chạy đúng.
- Xác định những bước cần kiểm tra trước khi merge: unit test, integration test, lint, kiểm tra bảo mật hoặc các điều kiện khác.
- Chọn concurrency phù hợp với năng lực runner, thời gian test và mức độ thay đổi đồng thời.
- Kiểm tra branch restrictions không chặn các nhánh tạm mà Bitbucket tạo cho queue.

### 5.2. Tạo queue trong giao diện

1. Mở repository trong Bitbucket Cloud.
2. Bên cạnh tên repository trong thanh điều hướng, chọn **More actions (…) → Settings**.
3. Trong phần **Workflow**, mở **Merge queues**.
4. Chọn **Create a merge queue**.
5. Điền các trường:
   - **Name:** `mergequeue-main`. Tên này phải trùng với key bên dưới `merge-queues` trong `bitbucket-pipelines.yml`.
   - **Target branch:** `main`. Đây phải là nhánh đích của PR, không phải nhánh nguồn.
   - **Build concurrency:** số merge-queue builds tối đa có thể chạy đồng thời.
   - **Merge strategy:** chọn một trong các chiến lược được hỗ trợ: **Merge commit**, **Squash** hoặc **Rebase + merge**.
6. Chọn **Save**.

Queue mới tạo ở trạng thái **INACTIVE**. Nó chưa nhận PR cho đến khi cấu hình pipeline phù hợp và được kích hoạt.

### 5.3. Thêm selector merge-queues vào Pipelines

Trong `bitbucket-pipelines.yml` trên **target branch**, thêm selector `merge-queues` có key đúng tên queue. Ví dụ với ứng dụng Node.js đã có `package-lock.json` và script `npm test`:

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Pull request checks
          script:
            - npm ci
            - npm test

  merge-queues:
    mergequeue-main:
      - step:
          name: Validate merge result for main
          script:
            - npm ci
            - npm test
```

Các lệnh là ví dụ, chỉ phù hợp nếu repository thật sự dùng Node.js, có lockfile và khai báo script tương ứng. Dự án Java, .NET, Python hoặc monorepo cần dùng lệnh và image phù hợp. Pipeline queue nên bao gồm các kiểm tra cần thiết để đánh giá **kết quả tích hợp**, không chỉ sao chép một bước placeholder.

Lưu ý:

- Key `mergequeue-main` phải trùng chính xác với **Name** đã nhập ở giao diện.
- Selector `merge-queues` được kích hoạt khi PR được thêm vào queue.
- Cấu hình nằm trên target branch. Nếu key không tồn tại hoặc sai tên, PR có thể không đáp ứng yêu cầu queue.
- Có thể sử dụng dynamic pipelines theo cơ chế hỗ trợ tương ứng.

### 5.4. Kích hoạt queue

1. Commit và push cấu hình `bitbucket-pipelines.yml` lên target branch.
2. Mở lại **Settings → Workflow → Merge queues**.
3. Chọn queue `mergequeue-main`, mở menu **More options (…)**.
4. Chọn **Activate**.
5. Xác nhận trạng thái queue là **ACTIVE**.
6. Mở một PR thử nghiệm hướng tới `main` và kiểm tra nút hành động.

Khi queue đã hoạt động và merge checks của PR đạt, giao diện PR sẽ hiển thị **Add to Merge Queue** thay cho thao tác Merge thông thường. Đây là dấu hiệu dễ nhận biết PR cần đi qua queue.

## 6. Điều gì xảy ra khi PR vào queue?

Giả sử có ba PR đã qua review và nhắm tới `main`:

| Thứ tự | PR | Thay đổi |
| --- | --- | --- |
| 1 | PR #41 | Cập nhật cách tính phí vận chuyển |
| 2 | PR #42 | Sửa logic tổng đơn hàng |
| 3 | PR #43 | Cập nhật kiểm tra mã giảm giá |

Bitbucket xử lý theo thứ tự đã xếp:

1. PR #41 được thêm vào queue. Bitbucket tạo merge result commit đại diện cho việc hợp nhất #41 vào trạng thái target.
2. Merge queue pipeline chạy trên merge result commit của #41.
3. Nếu pass, Bitbucket cập nhật `main` và đánh dấu #41 là Merged.
4. PR #42 được đánh giá với trạng thái target mới sau #41 (và các mục đứng trước nó theo logic queue).
5. Tiếp tục với PR #43.

### 6.1. Build concurrency không thay đổi thứ tự merge

Nếu queue có concurrency lớn hơn 1 và tài nguyên build đủ, Bitbucket có thể chạy validation của nhiều PR trong queue song song. Tuy nhiên, **merge cuối cùng vẫn theo thứ tự queue**. Các kết quả build cần phản ánh đúng những thay đổi đứng trước PR trong hàng đợi; nếu một PR trước đó thất bại, các build phía sau có chứa thay đổi của PR lỗi sẽ bị hủy và đánh giá lại mà không có thay đổi đó.

| Concurrency | Tác động | Đánh đổi |
| --- | --- | --- |
| `1` | Xử lý validation lần lượt, một build queue tại một thời điểm. | Dễ hiểu, tải CI thấp hơn nhưng throughput thấp hơn. |
| `2` hoặc lớn hơn | Có thể kiểm tra nhiều PR cùng lúc. | Tăng tốc khi build độc lập đủ điều kiện, nhưng tiêu thụ runner/phút build cao hơn. |

Chọn concurrency dựa trên thời gian build, tải runner và độ ổn định của test. Concurrency cao không có nghĩa Bitbucket merge PR theo thứ tự hoàn thành build; thứ tự queue vẫn được giữ.

### 6.2. Merge result commit khác commit source branch

PR có thể có commit source cuối cùng `S1`. Khi thêm vào queue, Bitbucket tạo merge result commit `M1` phản ánh `S1` kết hợp với target và các thay đổi queue đứng trước. Pipeline merge queue kiểm tra `M1`.

Vì vậy:

- Build xanh trên source commit `S1` chưa chứng minh merge result `M1` sẽ pass.
- Merge queue build pass cung cấp bằng chứng cho tổ hợp mã được chuẩn bị để vào target tại thời điểm đó.
- Nếu target hoặc các PR phía trước thay đổi, merge result có thể cần được tính lại và kiểm tra lại.
- Khi điều tra lỗi, ghi lại **PR ID, source commit, merge result/build liên quan và target commit** nếu thông tin có sẵn.

## 7. Khi merge-queue build thành công hoặc thất bại

### 7.1. Build pass và không có conflict

Khi merge-queue pipeline thành công và Bitbucket có thể tích hợp sạch:

1. Queue cập nhật target branch bằng kết quả hợp nhất đã được kiểm tra.
2. PR chuyển sang **Merged**.
3. Queue tiếp tục xử lý PR tiếp theo.
4. Các PR sau được đánh giá với trạng thái target mới.

Đây là điểm khác biệt lớn so với chỉ kiểm thử source branch: queue xác nhận commit hợp nhất dự kiến trước khi đưa nó vào nhánh quan trọng.

### 7.2. Build fail hoặc không thể tích hợp

Nếu merge-queue build thất bại hoặc Bitbucket phát hiện conflict/không thể tạo kết quả hợp nhất sạch:

- PR gây lỗi được **loại khỏi queue**.
- PR đó vẫn ở trạng thái **Open**, không tự động Merged hoặc Declined.
- Các merge-queue builds phía sau có chứa thay đổi của PR thất bại bị hủy.
- Những PR phía sau được xây dựng/kiểm tra lại mà không có thay đổi của PR đã bị loại.

Điều này giúp queue tiếp tục xử lý phần công việc còn hợp lệ, thay vì để một PR lỗi chặn vĩnh viễn tất cả PR phía sau.

### 7.3. Phân biệt các nguyên nhân bị loại

| Nguyên nhân | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| Unit/integration test fail | Merge queue pipeline đỏ, log chỉ ra assertion hoặc test lỗi. | Sửa lỗi trên source branch, push commit mới, chạy lại test PR và thêm lại vào queue khi đủ điều kiện. |
| Conflict với target hoặc thay đổi trước đó trong queue | Không thể tạo/kiểm tra merge result commit sạch. | Cập nhật source branch với target theo chiến lược nhóm, giải quyết conflict, push và thử queue lại. |
| Pipeline queue thiếu hoặc sai key | PR báo thiếu cấu hình queue hoặc không thể đáp ứng queue requirement. | Kiểm tra `merge-queues` selector trên target branch và tên queue chính xác. |
| Runner hết tài nguyên hoặc job timeout | Build bị timeout, chờ runner hoặc lỗi môi trường. | Kiểm tra runner, concurrency, timeout và log; xác định lỗi hạ tầng hay lỗi mã trước khi queue lại. |
| Restriction chặn nhánh tạm | Build không tạo/cập nhật được nhánh merge queue. | Rà soát branch restrictions cho pattern `bitbucket-merge-queue-*`. |

Không nên tự động coi mọi PR rời queue là lỗi code. Cần đọc trạng thái và log để phân biệt **lỗi test, conflict, cấu hình, quyền hoặc hạ tầng**.

## 8. Theo dõi và quản lý queue trên Bitbucket Cloud

### 8.1. Xem danh sách PR đang chờ

Để xem queue:

1. Mở repository.
2. Chọn **More actions (…) → Settings**.
3. Mở **Workflow → Merge queues**.
4. Chọn queue cần kiểm tra.
5. Xem các PR đang chờ, thứ tự, trạng thái queue và thông tin build.

REST API của Bitbucket Cloud cũng cung cấp endpoint để:

- Liệt kê queue của repository và lọc theo target branch.
- Lấy thông tin một queue theo UUID.
- Liệt kê PR đang nằm trong queue.
- Lấy một PR cụ thể trong queue.
- Gửi yêu cầu loại một PR khỏi queue.

Các API đọc queue/PR cần scopes đọc tương ứng; thao tác loại PR cần quyền ghi PR. Luôn dùng API token/OAuth phù hợp, lưu credential trong secret manager và không ghi token vào log.

### 8.2. Loại một PR cụ thể khỏi queue bằng REST API khi cần

Tài liệu REST API Cloud hiện hành có thao tác **Remove a pullrequest from a merge queue**. Endpoint:

```http
DELETE /2.0/repositories/{workspace}/{repo_slug}/merge-queues/{merge_queue_uuid}/queue/{pullrequest_id}
```

Yêu cầu:

- Xác định đúng `workspace`, `repo_slug`, `merge_queue_uuid` và `pullrequest_id`.
- API token cần scope `write:pullrequest:bitbucket` (OAuth dùng scope `pullrequest:write`).
- API trả **202 Accepted** vì yêu cầu loại PR được xử lý bất đồng bộ; `202` chỉ xác nhận đã nhận yêu cầu, không chứng minh PR đã rời queue hoàn tất.
- Sau khi gửi, đọc lại queue và trạng thái PR để xác minh kết quả.

Ví dụ minh họa với `curl` và Bearer token lấy từ secret store:

```bash
curl --request DELETE \
  --url "https://api.bitbucket.org/2.0/repositories/acme-eng/checkout-api/merge-queues/{merge_queue_uuid}/queue/42" \
  --header "Authorization: Bearer $BITBUCKET_API_TOKEN" \
  --header "Accept: application/json"
```

Thay `{merge_queue_uuid}` bằng UUID thực của queue và `42` bằng PR ID thực. Biến môi trường trong ví dụ phải được cấp từ kho bí mật của công cụ chạy; không commit token hoặc in header Authorization ra log. API xóa **mục PR khỏi queue**, không phải endpoint decline PR hay xóa branch.

**Lưu ý giao diện Cloud:** Tài liệu quản lý queue Cloud mô tả các thao tác cấp queue như Drain, Clear, Activate, Deactivate và Delete; việc loại một PR cụ thể được tài liệu REST API mô tả riêng. Không suy ra rằng nút quản lý queue cấp repository có cùng ý nghĩa với việc rút một PR đơn lẻ.

### 8.3. Các thao tác quản trị toàn queue

Người quản lý queue cần quyền **Repository Admin**. Tại **Settings → Workflow → Merge queues**, menu More options cung cấp các thao tác:

| Thao tác | Ý nghĩa | Tác động tới PR đang nằm trong queue |
| --- | --- | --- |
| **Drain** | Ngừng nhận PR mới; tiếp tục xử lý các PR hiện có. | PR hiện có tiếp tục được kiểm tra/merge theo queue. |
| **Clear** | Xóa toàn bộ PR khỏi queue và dừng merge-queue builds đang chạy. Chỉ dùng khi queue ở trạng thái **Draining** hoặc **Inactive**. | Các PR trở về **Open** và phải được thêm lại nếu muốn dùng queue. |
| **Deactivate** | Tắt queue và chuyển sang trạng thái **Inactive**. | Tất cả PR đang nằm trong queue bị loại khỏi queue; PR có thể được merge theo luồng bình thường khi queue không hoạt động. |
| **Activate** | Bật queue đã cấu hình. | Queue tiếp tục nhận PR mới theo target branch. |
| **Delete** | Xóa cấu hình queue. Chỉ khả dụng khi queue **Inactive hoặc Drained và rỗng**. | Không còn queue cấu hình để nhận PR. |

**Phân biệt:** Drain là dừng nhận mới nhưng cho các mục hiện tại chạy tiếp. Deactivate đưa các PR hiện có ra khỏi queue và tắt queue. Clear xóa các mục hiện có và dừng các build đang chạy trong điều kiện trạng thái được hỗ trợ. Không dùng Clear hoặc Deactivate chỉ để xử lý một PR lỗi nếu có thể loại đúng PR đó.

## 9. Khi nào cần rút PR khỏi queue?

Một PR có thể cần rời queue vì nhiều lý do:

- Build merge queue thất bại và tác giả cần sửa source branch.
- Phát hiện lỗi nghiệp vụ hoặc bảo mật, cần dừng đề xuất trước khi merge.
- PR không còn cần thiết hoặc bị thay thế bởi một PR khác.
- Có conflict với target branch hoặc thay đổi đứng trước trong queue.
- Pipeline/runner bị cấu hình sai và cần tạm dừng để sửa môi trường.
- Nhóm cần điều chỉnh thứ tự hoặc tạm dừng merge để xử lý release/incident.

### 9.1. Quy trình xử lý PR bị loại tự động do build fail

1. Mở PR đang ở trạng thái **Open** và kiểm tra Activity/build status.
2. Xác định merge-queue build nào thất bại và commit merge result mà job đã kiểm tra.
3. Đọc log để phân biệt lỗi code, test flaky, thiếu secret, runner hoặc cấu hình.
4. Nếu lỗi code, sửa trên source branch và push commit mới.
5. Nếu lỗi cấu hình/hạ tầng, sửa pipeline hoặc runner trước khi thử lại.
6. Chạy lại kiểm thử PR thông thường nếu cần.
7. Khi merge checks đạt và PR sẵn sàng, chọn **Add to Merge Queue** lần nữa.
8. Theo dõi build mới và xác minh PR đã Merged hoặc tiếp tục Open.

PR bị loại khỏi queue **không đồng nghĩa bị Declined**. Source branch và nội dung PR vẫn có thể được tiếp tục sửa, trừ khi nhóm đã có thao tác riêng để decline hoặc đóng PR.

### 9.2. Quy trình chủ động loại một PR

1. Xác nhận PR ID và queue UUID đúng repository/target branch.
2. Kiểm tra PR không vừa được merge hoặc thay đổi trạng thái trong lúc thao tác.
3. Nếu dùng API Cloud, gửi DELETE tới endpoint remove queue entry với scope ghi phù hợp.
4. Chờ xử lý bất đồng bộ; kiểm tra lại danh sách queue và trạng thái PR.
5. Ghi lý do rút, người thực hiện và quyết định tiếp theo: sửa, chờ, tạo PR thay thế hay decline.

Không dùng API remove queue để thay cho thao tác **Decline**. Remove queue chỉ loại mục khỏi hàng đợi; Decline là quyết định đóng PR. Nếu mục tiêu là không tiếp tục đề xuất thay đổi, cần thực hiện trạng thái PR phù hợp theo quy trình review.

### 9.3. Khi nào cần Drain hoặc Deactivate?

| Tình huống | Hành động phù hợp |
| --- | --- |
| Cần ngừng nhận PR mới trong khi queue hiện tại vẫn có thể hoàn tất. | **Drain**. |
| Pipeline queue bị lỗi nghiêm trọng, cần đưa tất cả PR đang chờ về Open và tạm dừng queue. | Cân nhắc **Deactivate** sau khi thông báo cho nhóm. |
| Queue đang Draining/Inactive và muốn xóa toàn bộ mục còn lại, dừng build queue. | **Clear** nếu điều kiện trạng thái cho phép. |
| Đã dừng queue, đã rỗng và không còn nhu cầu cấu hình. | **Delete** khi trạng thái Inactive hoặc Drained và queue rỗng. |
| Chỉ một PR có test lỗi. | Sửa/loại PR đó; không Clear toàn queue. |

Trước thao tác toàn queue, thông báo cho các tác giả và maintainer vì các PR sẽ trở lại Open hoặc bị dừng build, làm thay đổi trạng thái tích hợp dự kiến.

## 10. Cấu hình và giới hạn cần chú ý

### 10.1. Nhánh tạm của merge queue

Bitbucket Cloud tạo các nhánh tạm có pattern:

```text
bitbucket-merge-queue-*
```

Các nhánh này phục vụ việc chạy merge-queue builds. Nếu branch restrictions chặn tạo commit hoặc cập nhật branch khớp pattern trên, queue có thể không tạo được kết quả kiểm tra. Khi điều tra, rà soát các quy tắc branch restrictions, pattern tổng quát như `*` và quyền của pipeline.

Không xóa hoặc thêm quyền rộng cho mọi nhánh chỉ để khắc phục. Hãy tạo ngoại lệ hẹp cho pattern queue đúng theo hướng dẫn và kiểm chứng tác động.

### 10.2. OIDC/JWT và chính sách target branch

Với merge-queue builds, Bitbucket Cloud tạo OIDC/JWT tokens bằng cách kế thừa thiết lập compliance và security từ **target branch** mà queue được cấu hình, không phải từ nhánh tạm `bitbucket-merge-queue-*` nơi build thực sự chạy. Khi pipeline truy cập resource server hoặc cloud provider, cần kiểm tra trust policy và điều kiện nhánh theo target branch.

### 10.3. Deployment permissions có thể ảnh hưởng pipeline sau merge

Atlassian ghi nhận một giới hạn: nếu môi trường deploy đặt quy tắc kiểu **Only allow admins to deploy to this environment**, post-merge pipeline có thể thất bại vì job được khởi chạy bởi tài khoản hệ thống `bitbucket-pipelines`, không phải người dùng thực có thể được cấp quyền admin. Khi dùng merge queue, cần thử nghiệm luồng post-merge/deploy thực tế và xem xét mô hình quyền môi trường phù hợp.

Không nên mở quyền deploy cho mọi người để né lỗi này. Cần xác định pipeline nào thực hiện deployment, danh tính hệ thống nào chạy, môi trường nào được bảo vệ và cách cấp quyền theo khả năng sản phẩm.

### 10.4. Forked repository không được hỗ trợ

Merge queue Cloud không hỗ trợ repository fork. Nếu PR đến từ fork, nút Add to Merge Queue hoặc khả năng merge queue tương ứng sẽ không hoạt động như luồng repository gốc. Hãy xác nhận repository nguồn và target thuộc mô hình được hỗ trợ trước khi xây dựng quy trình.

## 11. Khác biệt với Bitbucket Data Center

Bitbucket Data Center có tài liệu merge queue riêng (ví dụ phiên bản 10.4). Không nên trộn các thao tác quản trị Cloud và Data Center:

| Khía cạnh | Bitbucket Cloud | Bitbucket Data Center 10.4 |
| --- | --- | --- |
| Điều kiện nền tảng | Gói Standard hoặc Premium; Pipelines được bật. | Phụ thuộc phiên bản Data Center và cấu hình instance. |
| Cấu hình queue | Repository **Settings → Workflow → Merge queues**. | **Project settings → Pull requests → Merge queue**, cấu hình cấp project hoặc repository. |
| Pipeline/check | Selector `merge-queues` trong `bitbucket-pipelines.yml`. | Required builds và merge queue checks theo cấu hình Data Center. |
| Target scope | Target branch được chọn trong cấu hình queue của repository. | Có thể chọn Any branch, Default branch, tên branch hoặc pattern. |
| Concurrency | Build concurrency của queue. | Concurrent builds và merge timeout. |
| Thêm PR | Khi merge checks đạt, chọn **Add to Merge Queue**. | Chọn **Add to merge queue** trong PR. |
| Rút một PR | REST API có endpoint remove queue entry bất đồng bộ; kiểm tra UI theo phiên bản. | PR UI có thao tác **Remove from merge queue** theo tài liệu 10.4. |
| Bypass | Tuân theo quyền và thiết lập Cloud; không giả định hành vi Data Center. | Repository admin có thể thấy tùy chọn bypass; system admin có thể tắt toàn cục bằng `mergequeue.bypass=false` trong `bitbucket.properties`. |

Trong Data Center, có thể cấu hình **Required builds** để chạy trên:

- **Pull request and merge queue:** yêu cầu build thành công trên cả commit mới nhất của PR và merge result commit.
- **Pull request:** chỉ yêu cầu build trên commit mới nhất của PR.
- **Merge queue:** chỉ yêu cầu build trên merge result commit của queue.

Data Center cũng có **merge timeout**: PR chờ quá thời gian quy định sẽ bị loại khỏi queue. Tài liệu Data Center nêu PR có thể được push commit mới trong khi đang ở queue; việc thay đổi này cần được xác thực lại theo quy trình build/required checks. Hãy kiểm tra phiên bản instance cụ thể trước khi áp dụng vì khả năng và menu có thể thay đổi.

## 12. Thực hành: xử lý ba PR trong queue main

### 12.1. Bối cảnh

Repository giả định `acme-eng/checkout-api` có queue `mergequeue-main` cho `main`:

- PR #41 thay đổi tính phí vận chuyển.
- PR #42 thay đổi tổng đơn hàng.
- PR #43 cập nhật xử lý mã giảm giá.

Pipeline queue chạy unit test và integration test trên merge result commit. Build concurrency được đặt là `2`.

### 12.2. Diễn biến

1. Cả ba PR đều qua review và merge checks, sau đó được thêm vào queue theo thứ tự #41, #42, #43.
2. Bitbucket chuẩn bị merge result cho #41 và #42; build có thể chạy song song do concurrency là 2.
3. Build #41 pass, #41 được merge vào `main`.
4. Build của #42 fail do thay đổi phí vận chuyển mới làm test tổng đơn hàng sai. PR #42 bị loại khỏi queue và vẫn Open.
5. Build của #43 đã chứa thay đổi #42 nên bị hủy và được chạy lại trên trạng thái không còn #42.
6. Nếu build mới của #43 pass, #43 có thể được merge theo thứ tự queue; #42 tiếp tục chờ tác giả sửa.
7. An sửa #42, push commit mới, chạy lại test và thêm PR vào queue khi đủ điều kiện.

### 12.3. Bảng quyết định

| PR | Trạng thái sau lần chạy đầu | Hành động |
| --- | --- | --- |
| #41 | Build pass, Merged | Xác nhận commit đích và tiếp tục queue. |
| #42 | Build fail, bị loại khỏi queue, Open | Đọc log, sửa logic tính tổng, push và queue lại. |
| #43 | Build cũ bị abort vì phụ thuộc #42; được build lại không có #42 | Theo dõi kết quả mới, không kết luận thất bại chỉ từ build đã abort. |

### 12.4. Kết quả cần ghi nhận

- Queue name và target branch.
- Thứ tự PR tại thời điểm xử lý.
- PR ID, source commit và trạng thái queue.
- Build number/log của merge-queue pipeline.
- PR nào bị loại, lý do (fail/conflict/configuration).
- PR phía sau nào phải build lại.
- SHA trên target branch sau mỗi lần merge thành công.
- Người chịu trách nhiệm sửa và thời điểm PR được thêm lại.

Thực hành đạt yêu cầu khi người học giải thích được vì sao PR #43 cần chạy lại, vì sao #42 vẫn Open và vì sao một build pass trên source branch không thay thế build merge result.

## 13. Sự cố thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy **Add to Merge Queue** | Queue chưa Active, PR chưa đạt merge checks, sai target branch hoặc repository fork. | Kiểm tra target branch, queue state, PR checks và loại repository. |
| PR báo thiếu merge-queue pipeline | Key dưới `merge-queues` không trùng queue name hoặc cấu hình chưa nằm trên target branch. | Kiểm tra `bitbucket-pipelines.yml`, tên queue và commit target. |
| Queue tạo xong nhưng vẫn INACTIVE | Chưa thêm pipeline phù hợp hoặc chưa chọn Activate. | Hoàn thiện selector, push lên target branch rồi kích hoạt queue. |
| Merge queue build không tạo được branch tạm | Branch restriction chặn `bitbucket-merge-queue-*`. | Rà soát rule và tạo ngoại lệ hẹp phù hợp. |
| PR bị loại dù source branch test pass | Merge result commit khác source commit và test tổ hợp thay đổi thất bại. | Đọc merge-queue build; sửa logic hoặc test trên trạng thái tích hợp. |
| PR phía sau bị abort | Build của PR trước thất bại và PR phía sau phụ thuộc thay đổi đó. | Chờ Bitbucket re-evaluate/rebuild; đọc kết quả mới. |
| Queue dừng xử lý PR mới | Queue đang Draining/Inactive hoặc có cấu hình không hợp lệ. | Kiểm tra queue state và quyền admin; Activate khi đã sẵn sàng. |
| PR biến mất khỏi queue sau Deactivate | Deactivate đưa tất cả PR ra khỏi queue. | Queue lại từng PR sau khi Activate và kiểm tra điều kiện. |
| Clear không khả dụng | Queue không ở Draining hoặc Inactive. | Drain hoặc Deactivate theo mục tiêu rồi mới Clear. |
| Không thể Delete queue | Queue chưa Inactive/Drained hoặc còn PR trong queue. | Đưa queue về trạng thái phù hợp, xử lý hết mục rồi mới Delete. |
| API remove trả 202 nhưng PR vẫn hiện trong danh sách | Xử lý bất đồng bộ chưa hoàn tất hoặc sai UUID/PR ID. | Poll/read lại queue entry và PR state; không gửi lặp vô hạn. |
| Post-merge deployment bị từ chối | Environment chỉ cho admin deploy nhưng job chạy dưới system user. | Kiểm tra deployment permissions và danh tính pipeline; thiết kế lại quyền theo chính sách. |
| Queue chạy chậm dù concurrency cao | Runner thiếu tài nguyên, test dài hoặc build phụ thuộc tuần tự. | Đo thời gian từng step, xem runner capacity và chọn concurrency thực tế. |

## 14. Vận hành an toàn và bảo mật

- **Không coi queue là bảo đảm chất lượng tuyệt đối.** Test chỉ phát hiện điều được kiểm tra; cần test đúng hành vi nghiệp vụ, dữ liệu và tương tác giữa PR.
- **Bảo vệ `bitbucket-pipelines.yml`.** Thay đổi pipeline có thể thay đổi điều kiện merge; review file cấu hình như mã nguồn quan trọng.
- **Giới hạn Repository Admin.** Chỉ người có trách nhiệm mới được tạo, sửa, drain, deactivate hoặc delete queue.
- **Bảo vệ secret và runner.** Không in token, key hoặc biến bí mật vào log; runner tự quản cần được cập nhật, giới hạn mạng và quyền.
- **Kiểm tra branch restrictions cho nhánh tạm.** Đừng mở quyền rộng cho tất cả nhánh chỉ để queue build chạy.
- **Theo dõi post-merge deployment.** Merge queue xác thực tích hợp; nó không tự chứng minh deployment thành công.
- **Thông báo trước thao tác toàn queue.** Drain, Clear hoặc Deactivate ảnh hưởng nhiều PR và build đang chạy; phối hợp với tác giả và release owner.
- **Lưu dấu vết xử lý.** Ghi PR ID, queue, build, lý do loại, người xử lý và commit SHA; tránh chỉ ghi “queue fail”.

## 15. Checklist triển khai merge queue

**Trước khi bật:**

- [ ] Repository dùng gói Cloud Standard/Premium hoặc phiên bản Data Center có hỗ trợ.
- [ ] Target branch được xác định chính xác.
- [ ] Pipelines/required builds được cấu hình và chạy ổn định.
- [ ] Merge queue name trùng selector `merge-queues` trong file cấu hình.
- [ ] Build concurrency phù hợp năng lực runner và thời gian test.
- [ ] Merge strategy đã được thống nhất.
- [ ] Branch restrictions không chặn `bitbucket-merge-queue-*`.
- [ ] Deployment permissions và OIDC/JWT trust được kiểm tra.
- [ ] Queue đã được Activate sau khi pipeline sẵn sàng.

**Khi vận hành:**

- [ ] PR đã qua review/merge checks trước khi thêm queue.
- [ ] Build đang kiểm tra đúng merge result commit.
- [ ] Thứ tự queue và trạng thái build được theo dõi.
- [ ] PR bị loại vẫn được giữ Open và có owner xử lý.
- [ ] Build phía sau bị abort được chờ re-evaluate/rebuild.
- [ ] API remove được xác minh sau phản hồi 202.
- [ ] Chỉ Drain/Clear/Deactivate khi hiểu tác động lên toàn queue.
- [ ] PR đã merge được đối chiếu với target commit và deployment riêng.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao một PR đã pass pipeline riêng vẫn có thể fail khi vào merge queue?  
**Đáp án:** Queue kiểm thử merge result commit, gồm trạng thái target và những thay đổi đứng trước PR. Tổ hợp mã này có thể khác source branch đã test riêng.

**Câu 2.** Merge queue Cloud yêu cầu những điều kiện chính nào?  
**Đáp án:** Gói Standard hoặc Premium, Pipelines được bật, queue đã cấu hình và `merge-queues` pipeline key khớp tên queue trên target branch.

**Câu 3.** Khi tạo queue `mergequeue-main`, key trong `bitbucket-pipelines.yml` cần là gì?  
**Đáp án:** `mergequeue-main`, trùng chính xác với queue name.

**Câu 4.** Build concurrency bằng 3 có nghĩa ba PR chắc chắn được merge theo thứ tự build hoàn thành không?  
**Đáp án:** Không. Build có thể chạy song song, nhưng merge vẫn theo thứ tự queue.

**Câu 5.** Merge-queue build fail thì PR chuyển sang Declined hay Merged?  
**Đáp án:** Không. PR bị loại khỏi queue và vẫn Open để tác giả sửa hoặc quyết định tiếp theo.

**Câu 6.** Vì sao PR phía sau có thể bị abort rồi chạy lại?  
**Đáp án:** Build của nó có thể chứa thay đổi của PR đứng trước đã fail. Khi PR lỗi bị loại, Bitbucket cần build lại PR phía sau trên trạng thái không còn thay đổi đó.

**Câu 7.** Có thể dùng queue Cloud để merge PR từ fork về repository cha không?  
**Đáp án:** Không. Merge queue Cloud hiện không hỗ trợ forked repositories.

**Câu 8.** Drain và Deactivate khác nhau thế nào?  
**Đáp án:** Drain ngừng nhận PR mới nhưng các PR đang chờ tiếp tục xử lý. Deactivate tắt queue và đưa tất cả PR hiện có ra khỏi queue.

**Câu 9.** Clear có thể dùng khi queue đang Active không?  
**Đáp án:** Không. Trên Cloud, Clear chỉ khả dụng khi queue Draining hoặc Inactive; nó loại toàn bộ PR và dừng build queue đang chạy.

**Câu 10.** API remove một PR khỏi queue trả 202. Đã chắc chắn PR rời queue chưa?  
**Đáp án:** Chưa. 202 chỉ xác nhận yêu cầu được chấp nhận; cần đọc lại queue và trạng thái PR vì thao tác bất đồng bộ.

**Câu 11.** Trong Bitbucket Data Center 10.4, có thể loại PR khỏi queue từ giao diện PR không?  
**Đáp án:** Có. Tài liệu Data Center mô tả thao tác **Remove from merge queue** trên PR; cần kiểm tra đúng phiên bản instance.

**Câu 12.** Merge queue đã merge PR thành công. Có thể kết luận ứng dụng đã chạy trên production không?  
**Đáp án:** Không. Merge chỉ cập nhật target branch; phải kiểm tra pipeline sau merge, artifact và deployment record.

## 17. Ghi nhớ

Merge queue giúp giữ nhánh quan trọng ổn định bằng cách **xếp PR theo thứ tự, kiểm thử merge result commit và chỉ cập nhật target branch khi validation đạt**. Trên Bitbucket Cloud, cần gói Standard/Premium, Pipelines và selector `merge-queues` trùng tên queue; queue phải được kích hoạt sau khi cấu hình. Khi build fail hoặc có conflict, PR bị loại khỏi queue và vẫn Open; các PR phía sau có thể được build lại. Hãy phân biệt **loại một PR** với **Drain/Clear/Deactivate/Delete toàn queue**, kiểm tra bất đồng bộ khi dùng REST API và không nhầm merge thành công với deployment.

### Tài liệu tham khảo chính thức

- [Atlassian — Manage pull requests with merge queues (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/manage-pull-requests-with-merge-queues/): điều kiện, luồng queue, merge-queues pipeline, tạo và quản lý queue, giới hạn fork và nhánh tạm.
- [Atlassian — Bitbucket Cloud REST API: Merge queues](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-merge-queues/): liệt kê queue, xem PR trong queue và API loại một PR khỏi queue.
- [Atlassian — Merge queue APIs now available in Bitbucket Cloud](https://www.atlassian.com/blog/bitbucket/merge-queue-apis-now-available-in-bitbucket-cloud): khả năng theo dõi tiến trình API và trạng thái xử lý bất đồng bộ.
- [Atlassian — Manage pull requests with merge queues (Bitbucket Data Center 10.4)](https://confluence.atlassian.com/bitbucketserver104/manage-pull-requests-with-merge-queues-1822591199.html): cấu hình cấp project/repository, required builds, timeout, concurrency và thao tác remove PR.
- [Atlassian — Merge queue checks guide (Bitbucket Data Center)](https://developer.atlassian.com/server/bitbucket/how-tos/merge-queue-check-guide/): merge result commit và cơ chế check trong Data Center.
- [Atlassian — Configure your first pipeline](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-first-pipeline/): nền tảng cấu hình Bitbucket Pipelines.
