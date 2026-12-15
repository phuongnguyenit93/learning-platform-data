# Kết nối thông báo Slack và giảm thông báo không cần thiết

## 1. Mục tiêu và bối cảnh

Khi nhóm cùng phát triển sản phẩm trên **Bitbucket Cloud** và quản lý công việc bằng **Jira Cloud**, hoạt động diễn ra ở nhiều nơi: một pull request (PR) được mở, reviewer chấp thuận, build của Bitbucket Pipelines thất bại, ticket Jira được chuyển trạng thái và release được triển khai. **Slack** có thể giúp nhóm phát hiện thông tin quan trọng kịp thời, nhưng việc gửi **mọi sự kiện tới mọi thành viên** sẽ khiến kênh quá tải và những cảnh báo thật sự quan trọng bị bỏ qua.

Bài học thuộc chương **Jira và cộng tác** của module tổ chức cộng tác trên Bitbucket. Mục tiêu không chỉ là “cài app Slack” mà còn thiết kế **luồng thông tin đúng người, đúng kênh, đúng thời điểm và đủ hành động**; vẫn bảo vệ quyền xem repository/ticket, yêu cầu review, merge checks và thông tin nhạy cảm.

Sau bài học, bạn có thể:

1. Phân biệt **Bitbucket Cloud for Slack**, **Jira Cloud for Slack** và **kết nối Jira ↔ Bitbucket**; hiểu ba kết nối phục vụ các mục đích khác nhau.
2. Cài và kết nối ứng dụng Slack với repository Bitbucket, tạo **subscription** cho channel/DM và chọn nhóm sự kiện, nhánh hoặc pattern phù hợp.
3. Kết nối một Jira space/project với kênh Slack, dùng `/jira connect`, `/jira notify` và `/jira manage` để điều chỉnh thông báo công việc.
4. Thiết kế ma trận **sự kiện → mức ưu tiên → kênh → người nhận → hành động**; giảm thông báo lặp từ email, app cũ, webhook, channel và tin nhắn cá nhân.
5. Kiểm tra thông báo PR/Pipelines/Jira có đến đúng nơi, đúng nội dung và không vô tình tiết lộ thông tin riêng tư.
6. Vận hành khi thay đổi workspace/repository, quyền thành viên, app authorization hoặc cấu hình kênh.
7. Đánh giá hiệu quả dựa trên tín hiệu hữu ích, khả năng xử lý và mức độ nhiễu, không chỉ đếm số tin nhắn.

> **Phạm vi:** Các bước dành cho **Bitbucket Cloud, Jira Cloud và Slack**; không áp dụng nguyên xi cho Bitbucket Data Center/Jira Data Center. Atlassian có thể đổi tên `project` thành `space` trong một số giao diện Jira Cloud; trong bài, “Jira space/project” chỉ đơn vị chứa các work item/ticket. Tên repository, Jira key và kênh Slack dưới đây là **ví dụ**; chỉ cấu hình môi trường mà bạn được phép quản trị.

## 2. Ba kết nối cần phân biệt

~~~mermaid
flowchart LR
    B["Bitbucket Cloud: repo / PR / Pipelines"] -->|"Bitbucket for Slack: subscription"| S1["Slack: #dev-pr-review / #build-alerts"]
    J["Jira Cloud: work item / workflow"] -->|"Jira for Slack: space subscription"| S2["Slack: #jira-priority"]
    B <-->|"Kết nối development, work item key"| J
    S1 --> U["Người xử lý / reviewer"]
    S2 --> U
~~~

| Kết nối | Công cụ/khu vực cấu hình | Đối tượng và tín hiệu chính |
| --- | --- | --- |
| **Bitbucket Cloud for Slack** | `Repository settings → Slack → Settings` hoặc các lệnh `/bitbucket` trong Slack. | Sự kiện repository, branch, pull request, build/Pipelines, deployment và tag. |
| **Jira Cloud for Slack** | Ứng dụng **Jira Cloud** trong Slack, `/jira connect`, `/jira notify`, `/jira manage` hoặc **Jira space settings**. | Work item được giao, mention, comment, thay đổi trạng thái, ưu tiên, loại công việc hoặc điều kiện JQL phù hợp. |
| **Jira Cloud ↔ Bitbucket Cloud** | Kết nối công cụ phát triển do Jira/Bitbucket admin quản lý. | Liên kết **Jira work item key** trong branch, commit, PR; hiển thị thông tin phát triển trong Jira. Đây **không phải** một subscription Slack. |

**Nguyên tắc:** Jira có thể biết PR nhờ kết nối development, trong khi Slack vẫn nhận **hai tin riêng biệt**: “Bitbucket PR được merge” và “Jira work item chuyển Done”. Các app **không tự bảo đảm gộp hoặc khử trùng lặp** giữa hai luồng. Nhóm phải chủ động phân vai trò thông báo.

Ví dụ minh họa:

~~~text
Jira work item: APP-317 — Thêm bộ lọc tìm kiếm
Git branch:    feature/APP-317-search
Bitbucket PR:  #42 → develop
Slack kênh A:  Tin PR cần review / build lỗi
Slack kênh B:  Tin ticket ưu tiên cao thay đổi trạng thái
~~~

Nếu Jira chưa được kết nối với Bitbucket, việc thêm `APP-317` vào tên branch **không tự tạo kết nối**. Nếu các app Slack chưa được cài và cấp quyền, Bitbucket/Jira cũng không tự gửi thông báo vào kênh.

Nguồn: [Atlassian — Integrate Bitbucket Cloud with Slack](https://support.atlassian.com/bitbucket-cloud/docs/integrate-bitbucket-cloud-with-slack/), [Use Jira Cloud with Bitbucket](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/).

## 3. Thiết kế chính sách thông báo trước khi cài ứng dụng

Một subscription tốt trả lời được **ai phải làm gì khi nhận tin**. Trước khi chọn mọi checkbox có sẵn, tạo bảng chính sách cho nhóm.

### 3.1. Ví dụ ma trận tín hiệu của nhóm

Giả sử đội có workspace `engineering-demo`, repository `checkout-api`, Jira space/project `APP` và các kênh Slack giả định:

| Tình huống | Nguồn thông báo | Kênh/đối tượng gợi ý | Hành động mong đợi | Mức ưu tiên |
| --- | --- | --- | --- | --- |
| PR mới cần review | Bitbucket PR created | `#dev-pr-review` | Reviewer mở PR, nhận trách nhiệm. | Trung bình/cao theo nhánh. |
| PR approved và sẵn sàng xử lý | Bitbucket PR approved | `#dev-pr-review` hoặc kênh release | Kiểm tra checks và quyền merge, không tự merge. | Trung bình. |
| PR merge vào `main` | Bitbucket PR merged | `#release-status` | Release owner xác minh build/tag/deploy. | Cao khi liên quan release. |
| Pipeline thất bại trên `main` hoặc `release/*` | Bitbucket pipeline failed | `#build-alerts` | CI owner điều tra nguyên nhân. | Cao. |
| Pipeline khôi phục sau lỗi | Bitbucket pipeline fixed | `#build-alerts` | Xác nhận sự cố được xử lý. | Trung bình. |
| Mỗi push lên mọi `feature/*` | Bitbucket branch updated | **Không gửi kênh chung**, trừ nhu cầu cụ thể. | Dùng CI/PR view thay cho ping kênh. | Thấp. |
| Ticket khẩn cấp đổi trạng thái hoặc ưu tiên | Jira channel subscription | `#jira-priority` hoặc incident channel phù hợp | Người phụ trách Jira kiểm tra ticket. | Cao. |
| Ticket được giao riêng cho tôi | Jira personal notification | DM `@Jira` | Cá nhân mở và cập nhật công việc. | Theo người nhận. |
| Ticket thường có comment nhỏ | Jira personal/channel | Có thể chỉ DM người liên quan hoặc tắt channel. | Tránh cả nhóm bị ping vô ích. | Thấp. |

Đây là **đề xuất vận hành**, không phải cấu hình mặc định của Bitbucket/Jira. Một nhóm nhỏ có thể hợp nhất một số kênh, nhưng cần xác định rõ nơi nhận tin và tránh gửi cùng sự kiện đến nhiều kênh không cần thiết.

### 3.2. Phân loại theo khả năng hành động

Nên phân biệt:

- **Actionable alert:** người nhận có trách nhiệm xử lý, ví dụ build ở nhánh release thất bại.
- **Coordination update:** cần phối hợp, ví dụ PR mới chờ review hoặc hotfix đã merge.
- **Background activity:** chỉ hữu ích khi tra cứu, ví dụ hàng chục lần push trong một feature branch.

Nhóm thường nên để **actionable alerts** ở kênh ít nhiễu và có owner; **background activity** xem trong Bitbucket/Jira hoặc ở kênh chuyên theo dõi, không chen vào luồng incident.

### 3.3. Quy tắc đặt kênh

Đặt tên kênh phản ánh mục đích và phạm vi: `#dev-pr-review`, `#ci-failures`, `#release-status`, `#jira-priority`. Tránh đặt tên quá chung như `#everything-events`, vì chẳng ai biết khi nào cần phản hồi.

Mỗi subscription nên có:

1. **Owner** — ai được phép thay đổi cấu hình.
2. **Mục đích** — sự kiện nào quan trọng với nhóm.
3. **Nguồn** — Jira space hay Bitbucket repository nào.
4. **Bộ lọc** — branch/pattern, loại sự kiện, priority/work type.
5. **Người trực hoặc phản hồi** — ai chịu trách nhiệm khi có cảnh báo.
6. **Ngày rà soát** — khi đổi release process, thêm repo hoặc sau một giai đoạn đo nhiễu.

## 4. Điều kiện chuẩn bị và phân quyền

| Thành phần | Điều kiện cần |
| --- | --- |
| **Bitbucket Cloud** | Có repository hợp lệ và **repository administrator permission** để thêm/sửa subscription Slack trong repo. |
| **Slack** | Có Slack workspace và channel hợp lệ; Slack admin/owner có thể phải cho phép cài app tích hợp. |
| **Jira Cloud** | Có Jira site, space/project và tài khoản có quyền xem công việc hoặc cấu hình notification theo phạm vi được giao. |
| **Jira Cloud for Slack** | Ứng dụng được cài, tài khoản Slack được liên kết với Atlassian ID; Jira site admin có thể phải bật tích hợp Slack. |
| **Quyền riêng tư** | Kênh phải phù hợp tính nhạy cảm của tên branch, commit, PR, ticket, tác giả và trạng thái build. |
| **Môi trường thử** | Repo/PR/Pipeline và ticket Jira **lab**, không kích hoạt deploy production để kiểm tra thông báo. |

**Tách hai loại quyền:** Bitbucket repository admin cần để sửa subscription repo, nhưng không tự động là Slack workspace admin hay Jira site admin. Nếu nút Install/Connect không khả dụng do chính sách tổ chức, người phụ trách phải nhờ đúng quản trị viên phê duyệt; không dùng app cá nhân không được cấp phép hoặc webhook bí mật để đi đường vòng.

Jira Cloud hiện có cơ chế bật/tắt tích hợp Slack ở **cấp site**. Nếu gặp thông báo “Connecting with this Jira Cloud instance was disabled by administrator”, cần Jira site admin kiểm tra chính sách. Với channel private, ứng dụng Jira phải được mời vào channel trước khi cấu hình kết nối.

## 5. Kết nối Bitbucket Cloud với Slack

### 5.1. Bước 1 — Kết nối repository tới Slack workspace

Ví dụ nối repo private `engineering-demo/checkout-api` với Slack workspace được nhóm phê duyệt:

1. Đăng nhập Bitbucket Cloud bằng tài khoản có quyền **Repository admin**.
2. Mở đúng repository.
3. Bên cạnh tên repository ở thanh bên, chọn **More actions (⋯) → Settings**.
4. Trong khu vực tích hợp, chọn **Slack → Settings**.
5. Chọn **Connect** và đăng nhập Slack nếu được yêu cầu.
6. Xác nhận **Slack workspace đúng**; xem quyền ứng dụng được yêu cầu và hoàn tất ủy quyền theo chính sách tổ chức.
7. Quan sát thông báo chào mừng/khởi tạo từ Bitbucket bot trong Slack để xác nhận kết nối ban đầu.

Sau bước này, repository được liên kết với một Slack workspace; để có luồng tin hữu ích còn cần **subscription tới channel và chọn sự kiện**.

Nguồn: [Atlassian — Integrate Bitbucket Cloud with Slack](https://support.atlassian.com/bitbucket-cloud/docs/integrate-bitbucket-cloud-with-slack/).

### 5.2. Bước 2 — Tạo subscription cho kênh

Tại **Repository settings → Slack → Settings**:

1. Chọn **Add subscription** (nếu đã kết nối repo).
2. Nếu chưa có kết nối, chọn **Connect** trước; nếu cần thêm workspace khác, dùng lựa chọn thêm workspace ở luồng tạo subscription.
3. Chọn đúng **Slack workspace** và **Slack channel** nhận sự kiện.
4. Chọn **nhánh cụ thể**, **branch pattern** hoặc **toàn repository** theo nhu cầu.
5. Đánh dấu **event types** mong muốn, ví dụ PR created/approved/merged hoặc pipeline failed/fixed.
6. Lưu và mở lại cấu hình để xác nhận subscription đúng channel, branch/pattern và sự kiện.

**Ví dụ chọn lọc:**

| Subscription | Branch/phạm vi | Sự kiện gợi ý bật | Có thể tắt ban đầu |
| --- | --- | --- | --- |
| `checkout-api → #dev-pr-review` | Phạm vi repo hoặc loại phù hợp với PR | PR created, PR approved, PR comment nếu thật sự cần | Commit comment, branch created/deleted, mọi branch update |
| `checkout-api → #ci-failures` | `main`, `release/*` hoặc nhánh quan trọng | Pipeline failed, pipeline fixed | Pipeline succeed cho mọi push feature |
| `checkout-api → #release-status` | `main`/release branch theo thực tế | PR merged, deployment succeeded/stopped, tag created nếu cần | Mọi hoạt động PR comment |

Tên checkbox chính xác cần dựa trên **danh sách event thật của ứng dụng** và trạng thái subscription của workspace; đừng giả định mọi sự kiện đều có bộ lọc riêng theo người hoặc Jira key.

**Giới hạn:** Bitbucket app cho phép chọn sự kiện theo subscription và theo **branch/branch pattern/repository-wide**. Đây không phải ngôn ngữ truy vấn tùy ý theo reviewer, nội dung comment hay độ ưu tiên Jira. Khi cần lọc logic phức tạp, phải cân nhắc công cụ tích hợp được phê duyệt và các quyền/giới hạn tương ứng.

### 5.3. Branch pattern giúp giảm nhiễu

Trong màn hình subscription, chọn pattern phù hợp, chẳng hạn `release/*` hoặc `feature/*` nếu ứng dụng cho phép. Cần thử bằng branch mẫu để xác nhận hành vi thực tế:

- `main` — chỉ sự kiện liên quan nhánh quan trọng, thích hợp cho luồng phát hành.
- `release/*` — nhóm nhánh release theo quy ước tên đang dùng.
- `feature/*` — thường sinh nhiều hoạt động; nếu bật “branch updated” sẽ gây nhiều tin.
- **Repository wide** — chỉ nên dùng cho những sự kiện thực sự cần ở mọi nhánh.

Lưu ý ký tự `*` trong các glob/pattern không nhất thiết khớp qua dấu `/`; quy tắc cụ thể tùy chức năng và phiên bản. **Không coi việc nhập pattern là bằng chứng đã lọc đúng** trước khi chạy thử các tên nhánh nhiều cấp.

### 5.4. Kết nối từ Slack và kênh riêng tư

Khi ứng dụng Bitbucket Cloud for Slack đã được cho phép, có thể dùng:

~~~text
/bitbucket help
/bitbucket whoami
/bitbucket list
/bitbucket connect https://bitbucket.org/engineering-demo/checkout-api
~~~

Theo Atlassian, **private channel** có thể không xuất hiện trong hộp chọn channel ở Bitbucket. Khi đó người có quyền vào **chính private channel**, rồi chạy lệnh `/bitbucket connect <repository URL>` để tạo subscription. Có thể tạo subscription gửi thông báo **chỉ qua DM** bằng cách mở bot Bitbucket và dùng cùng lệnh.

**Không phải mọi người trong Slack channel đều có quyền repository.** Khi subscription gửi thông tin về private repo vào kênh chung, tên PR, commit message và nội dung thông báo có thể được nhiều người đọc. Trước khi kết nối private repo vào kênh rộng, phải rà soát thành viên/kênh và phê duyệt phạm vi dữ liệu được chia sẻ.

### 5.5. Tương tác với thông báo

Ứng dụng Bitbucket có thể cung cấp các hành động ngữ cảnh trong Slack, chẳng hạn:

- Mở PR hoặc commit để xem chi tiết.
- Trả lời một bình luận PR.
- Nhắc người review chưa phản hồi.
- Chạy lại một Pipelines build thất bại.
- Thực hiện thao tác merge từ thẻ thông báo **nếu được phép và đáp ứng các điều kiện phù hợp**.

Các hành động đó **không thay thế** quyền và kiểm soát của Bitbucket. Thẻ Slack có thể hiển thị nút Merge ngay cả khi một số check chưa đạt; thao tác có thể bị Bitbucket từ chối. Khi PR liên quan nhánh bảo vệ, tốt nhất mở PR để xác minh **source/destination, approvals, tasks và merge checks** trước khi merge.

Ngoài ra, người dùng có thể dùng chức năng Slack **Attach to pull request** để đưa một tin nhắn Slack vào comment PR. Chỉ thực hiện nếu người gửi và nội dung được phép lưu trong repository; không chuyển nguyên văn thảo luận riêng tư hoặc dữ liệu khách hàng mà chưa được đồng ý.

## 6. Kết nối Jira Cloud với Slack

Jira Cloud for Slack là **ứng dụng riêng** với Bitbucket Cloud for Slack. Các thiết lập Jira personal notifications, Jira space subscriptions và Jira admin đều được quản lý theo luồng Jira.

### 6.1. Bước 1 — Cài ứng dụng và liên kết Atlassian ID

1. Từ Slack App Directory, chọn **Jira Cloud** và yêu cầu cài theo chính sách Slack workspace.
2. Khi được phép, liên kết ứng dụng với **Atlassian account** đúng Jira Cloud site.
3. Quan sát tin nhắn từ bot `@Jira` trong Slack để kiểm tra trạng thái kết nối.
4. Nếu tổ chức có nhiều Jira Cloud sites, xác định đúng site sẽ dùng.
5. Nếu không thể kết nối do chính sách của site, nhờ **Jira site admin** kiểm tra cấu hình tích hợp Slack.

Jira Cloud có thể gọi một khu vực công việc là **space** trong giao diện mới; một số màn hình hoặc tài liệu cũ gọi là **project**. Quan trọng là chọn **đúng không gian công việc Jira** chứ không chỉ nhìn tên gần giống.

Nguồn: [Atlassian — Integrate Jira Cloud and Slack](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-for-slack/).

### 6.2. Bước 2 — Đăng ký Jira space vào một channel

Trong kênh Slack đích, chẳng hạn `#jira-priority`:

~~~text
/jira connect
~~~

Sau đó:

1. Chọn **Jira Cloud site** đúng.
2. Chọn **space/project** phù hợp, ví dụ `APP`.
3. Đặt bộ lọc theo **work item type, priority, event type** mà giao diện cung cấp.
4. Xem trước phạm vi và chọn **Confirm**.
5. Tạo hoặc chuyển trạng thái một ticket **lab** khớp điều kiện để kiểm tra thông báo tới channel.

Trong **private channel**, cần mời `@Jira` vào channel trước khi kết nối. Atlassian cũng hỗ trợ cấu hình từ **Jira space settings → Notifications → Connect to Slack**; tại đây space admin có thể lựa chọn bộ lọc, định dạng thông báo và, khi tính năng cho phép, bộ lọc nâng cao bằng **JQL**.

**Ví dụ JQL tham khảo** cho một kênh chỉ cần việc ưu tiên cao:

~~~jql
project = APP AND priority in (High, Highest) AND statusCategory != Done
~~~

JQL trên là ví dụ logic; **mã project, tên priority và quyền truy vấn** phải khớp site Jira thật. Bộ lọc JQL dùng để chọn **work item phù hợp**, không tự thay thế việc lựa chọn **event triggers**; kiểm tra cả hai trước khi lưu. Không giả định mọi menu Slack đều hỗ trợ nhập JQL; khả năng này thuộc các khu vực cấu hình cụ thể.

### 6.3. Bước 3 — Quản lý subscription Jira của kênh

Trong **channel đang nhận Jira notifications**:

~~~text
/jira manage
~~~

Tại đây có thể xem các kết nối đang hoạt động và, theo quyền/tùy chọn có sẵn:

- Sửa **Jira space/project** đã liên kết.
- Điều chỉnh **priority, loại công việc, loại sự kiện**.
- **Pause** thông báo trong trường hợp phù hợp hoặc ngắt kết nối không còn cần.
- Kiểm tra xem kênh có nhiều subscription chồng lấn cùng một Jira space hay không.

Để tắt một loại thông báo đang gây nhiễu, **điều chỉnh subscription** tốt hơn việc yêu cầu mọi người mute toàn bộ channel quan trọng. Nếu muốn tạo ticket Jira từ Slack, có thể dùng `/jira create` theo quyền Jira; nhưng đó là chức năng khác với cấu hình thông báo.

Nguồn: [Atlassian — Get Jira notifications in Slack](https://support.atlassian.com/jira-software-cloud/docs/get-jira-notifications-in-slack/).

## 7. Thông báo cá nhân Jira: giảm trùng DM và email

Jira Cloud for Slack hỗ trợ **personal notifications** trong DM từ `@Jira`. Sau khi kết nối tài khoản, thông báo cá nhân có thể được bật mặc định; nên kiểm tra trước khi bổ sung subscription kênh để tránh nghe cùng việc ở nhiều nơi.

### 7.1. Thiết lập bằng `/jira notify`

Trong DM với `@Jira` hoặc nơi ứng dụng cho phép:

~~~text
/jira notify
~~~

Chọn:

- **Essentials (gợi ý):** tập trung vào work item được giao cho bạn, mentions, comments trên work item của bạn và thay đổi trạng thái của work item bạn theo dõi.
- **All:** nhận phạm vi thông báo rộng hơn, chỉ nên dùng khi thật sự cần.
- Bộ lọc phụ nếu có: **space, work item type, priority**.

Sau đó chọn **Submit** và thử một sự kiện phù hợp trên ticket lab.

### 7.2. Tránh trùng thông báo giữa Jira email và Slack

Khi xác nhận Slack DM đã hoạt động và tổ chức đồng ý, người dùng có thể điều chỉnh email notification trong **Jira personal/notification settings**, ví dụ tắt email cho hoạt động work item không cần nhận hai lần.

Không nên tự động tắt **mọi email hệ thống** hoặc email bảo mật, đăng nhập, chính sách khẩn cấp nếu đây là những kênh bắt buộc. Mục tiêu là loại bỏ **cùng một thông tin công việc lặp lại**, không phải giảm khả năng phát hiện sự cố.

### 7.3. Khi nào dùng DM, khi nào dùng channel?

| Thông điệp | Nên đến đâu? | Vì sao? |
| --- | --- | --- |
| Bạn được giao ticket mới | DM cá nhân `@Jira` | Có người chịu trách nhiệm rõ; cả team không cần ping. |
| Bạn được mention trong ticket | DM cá nhân | Tránh biến một cuộc trao đổi cụ thể thành thông báo kênh rộng. |
| Incident ticket ưu tiên cao chuyển sang In Progress | Channel incident/ưu tiên | Nhiều vai trò cần phối hợp. |
| Ticket thường đổi label hoặc priority thấp | Không nhất thiết gửi channel | Có thể tra trong Jira; giảm nhiễu. |
| Ticket Done sau một PR merged | Cân nhắc chọn **một** nơi thông báo chủ đạo | Tránh tin Bitbucket merge và Jira Done cùng đẩy vào hai kênh giống nhau. |

## 8. Liên kết Jira issue với branch, commit và PR Bitbucket

Nếu nhóm dùng cả Jira và Bitbucket, nên có **kết nối development tools** để người đọc thông báo có thể đi từ work item tới code/PR. Việc này **khác** hai app Slack ở phần trên.

### 8.1. Bước kết nối do admin phụ trách

Jira admin cần liên kết **Bitbucket workspace** với Jira Cloud site qua phần development/tools phù hợp. Sau khi cấu hình đúng, người dùng có quyền có thể thấy branch, commit, PR và build liên quan trong Jira.

### 8.2. Dùng Jira key thật trong thay đổi

Ví dụ work item giả định `APP-317`:

~~~bash
git switch main
git pull --ff-only origin main
git switch -c feature/APP-317-search
# Sau khi chỉnh sửa và test:
git add src/search.js
git commit -m "APP-317 Add search filter"
git push -u origin feature/APP-317-search
~~~

Khi tạo PR, có thể đặt Title như:

~~~text
APP-317: Thêm bộ lọc tìm kiếm
Source: feature/APP-317-search
Destination: main hoặc develop theo workflow
~~~

Tài liệu Atlassian cho biết việc dùng **Jira work item key** trong branch name, commit message hoặc PR title có thể liên kết development information **khi Jira và Bitbucket đã kết nối**. Trường hợp pipelines/build/deploy có thể có điều kiện riêng về key trong branch/commit; phải thử trên site thực tế, không coi một tên branch là bảo đảm mọi liên kết đều xuất hiện.

### 8.3. Tránh thông báo nhân đôi khi Jira liên kết Bitbucket

Một chuỗi hoạt động:

~~~text
1. PR #42 được merged (Bitbucket)
2. Jira APP-317 được chuyển Done (thủ công hoặc Jira automation)
3. Pipeline build/deploy chạy (Bitbucket)
~~~

Có thể tạo **ba tín hiệu**, trong khi nhóm chỉ cần:

- Reviewer biết **PR merged** ở kênh PR.
- Release owner biết **pipeline/deploy thất bại hoặc hoàn thành** ở kênh release.
- Cá nhân phụ trách Jira biết **ticket chuyển Done** qua DM hoặc dashboard, không nhất thiết cần một tin rộng cho cả nhóm.

Không cấu hình Jira automation chuyển Done khi PR merge **chỉ để tạo thêm Slack notification**. Chuyển trạng thái Jira phải đúng workflow và điều kiện nghiệp vụ của tổ chức; PR merged không phải lúc nào cũng nghĩa là chức năng đã triển khai.

Nguồn: [Atlassian — Reference work items in development](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/).

## 9. Chiến lược giảm thông báo không cần thiết

### 9.1. Giảm từ nguồn trước khi mute người nhận

Thứ tự ưu tiên:

1. **Tắt sự kiện không có người xử lý**: ví dụ thông báo mọi lần push lên feature branch.
2. **Lọc theo nhánh quan trọng**: chỉ báo pipeline failed/fixed trên `main`, release branches hoặc nhánh có trách nhiệm trực.
3. **Lọc theo Jira work item**: priority, work item type, event type và JQL nếu được hỗ trợ ở nơi cấu hình.
4. **Phân kênh theo quyết định**: PR review, CI failures, incident/release, Jira priority.
5. **Ưu tiên DM cho việc cá nhân**: assignment và mentions.
6. **Gỡ subscription trùng**: cùng repo/event xuất hiện qua app cũ, webhook và app mới.
7. **Sau cùng mới dùng Slack mute/notification preferences** cho nhu cầu cá nhân, không thay thế sửa nguồn nhiễu.

Nếu muốn tổng hợp tin theo giờ/ngày, đó là **quy trình báo cáo hoặc ứng dụng hỗ trợ riêng** cần được phê duyệt; **không mặc định** Bitbucket Slack app có chế độ digest/batching cho mọi subscription.

### 9.2. Điều chỉnh từ mức sự kiện

| Loại sự kiện | Lợi ích | Rủi ro nhiễu | Gợi ý |
| --- | --- | --- | --- |
| PR created | Báo có việc cần review. | Nhiều PR Draft/WIP. | Chọn kênh reviewer, hướng dẫn author dùng Draft đúng lúc. |
| PR updated | Biết source có commit mới. | Một PR push nhiều lần. | Bật khi reviewer cần biết; nếu nhiễu, theo dõi trong PR/DM. |
| PR approved/unapproved | Theo dõi quyết định review. | Có thể nhiều lần thay đổi. | Ưu tiên nhóm review hoặc release owner. |
| PR merged | Biết thay đổi đã vào nhánh đích. | Nếu báo mọi merge của mọi feature. | Lọc/phân kênh theo phạm vi và mục tiêu release. |
| PR comment | Tiện trao đổi. | Luồng thảo luận nhiều reply. | Thường nên để trong PR hoặc DM người liên quan. |
| Pipeline succeed | Xác nhận build xanh. | Rất nhiều tin nếu CI chạy mỗi commit. | Bật cho nhánh release hoặc kênh riêng nếu cần. |
| Pipeline failed | Cần hành động. | Feature branch lỗi khi đang làm dở. | Ưu tiên nhánh quan trọng và người trực CI. |
| Pipeline fixed | Cảnh báo đã phục hồi. | Ít hơn fail/succeed, nhưng có thể lặp. | Gửi cùng nơi với failure để đóng vòng xử lý. |
| Branch created/updated | Theo dõi Git activity. | Push thường xuyên. | Tắt ở kênh chung trừ trường hợp đặc biệt. |
| Deployment succeeded/stopped | Hữu ích cho release/ops. | Nhiều môi trường dev/staging. | Phân luồng theo trách nhiệm môi trường khi cấu hình cho phép. |
| Jira work item updated/commented | Có thay đổi công việc. | Rất nhiều cập nhật nhỏ. | Ưu tiên ticket priority cao hoặc thông báo cá nhân. |

Không có bộ lọc hoàn hảo cho mọi loại event: **đọc các lựa chọn đang thực sự có trong UI** và thử event cần thiết. Một subscription theo branch có thể có ý nghĩa khác nhau giữa event PR, build và tag; test trên vài PR/branch cụ thể trước khi tuyên bố đã chặn được mọi tin ngoài phạm vi.

### 9.3. Chọn mức ưu tiên và số người nhận

Một **failed pipeline ở `main`** là tín hiệu có người cần xử lý. Một **failed pipeline ở `feature/APP-317-search`** có thể chỉ là tác giả đang làm dở. Nếu kênh `#ci-failures` bị tràn vì các branch thử nghiệm, thay filter theo branch, không cần đề nghị toàn team tắt Slack notification.

Một **PR được approve** không đồng nghĩa **đã được merge**. Một **PR merged** không đồng nghĩa **đã deploy**. Một **Jira ticket Done** không đồng nghĩa code đã nằm trên production. Tách thông báo theo **quyết định mà người nhận có thể thực hiện**.

### 9.4. Chỉ gửi nội dung vừa đủ

Thông báo chất lượng nên giúp nhận biết:

- **Nguồn**: Bitbucket repository hay Jira space nào.
- **Đối tượng**: PR ID, Jira key, build number, branch/version phù hợp.
- **Trạng thái**: failed, fixed, needs review, merged, high priority.
- **Link hành động**: mở PR, pipeline hoặc work item thật.
- **Người xử lý**: owner hoặc nhóm trực theo chính sách.

Không cần sao chép toàn bộ diff, log lỗi chứa token, mô tả issue nhạy cảm hoặc thông tin khách hàng vào Slack chỉ để người đọc thấy đủ ngữ cảnh.

## 10. Loại bỏ thông báo trùng từ app cũ và webhook

Atlassian cảnh báo rõ rằng nếu repository từng dùng **Slack integration cũ**, việc cài app mới mà không gỡ webhook/app cũ có thể gây **duplicate notifications**.

### 10.1. Checklist tìm nguồn phát trùng

Kiểm tra theo thứ tự:

1. **Bitbucket repository → Settings → Slack → Settings:** có bao nhiêu subscriptions đang gửi tới cùng channel?
2. **Repository settings → Webhooks:** có webhook cũ dùng cho Slack hoặc bridge nội bộ không?
3. **Slack App Directory → Manage:** có ứng dụng Bitbucket cũ (logo cũ) cùng hoạt động với app hiện hành?
4. **Jira channel → `/jira manage`:** có nhiều Jira space subscriptions hoặc bộ lọc trùng không?
5. **Jira personal `/jira notify` / email:** người dùng có nhận một việc ở DM, channel và email cùng lúc?
6. **Jira Automation hoặc external CI:** có custom Slack webhook/job tự gửi đúng event đã được app chính thức gửi?

Không xóa mọi webhook vì tên “Slack”: một webhook có thể phục vụ audit, incident hoặc automation hợp pháp. Cần xác định **endpoint, owner, event types và tác động** trước khi ngừng.

### 10.2. Gỡ cấu hình cũ theo quy trình có kiểm soát

Khi xác nhận webhook **thuộc tích hợp Slack cũ và đã được thay thế**:

- Ở **Repository settings → Webhooks**, vô hiệu hóa hoặc gỡ đúng webhook cũ được phê duyệt.
- Trong Slack, tại **App Directory → Manage**, gỡ ứng dụng Bitbucket **legacy** nếu không còn dùng và tổ chức cho phép.
- Giữ lại subscription chính thức mới với **event/filter tối thiểu**.
- Kích hoạt một event thử ở repo lab; xác nhận chỉ có **một thông báo theo nguồn/subscription mong muốn**.

Nếu một event cố ý gửi tới nhiều kênh cho nhiều nhóm độc lập, đó có thể là **routing theo chính sách**, không nhất thiết là lỗi trùng. Ghi rõ lý do và owner của từng subscription.

Nguồn: [Atlassian — Integrate Bitbucket Cloud with Slack: prior Slack integration](https://support.atlassian.com/bitbucket-cloud/docs/integrate-bitbucket-cloud-with-slack/).

## 11. Bảo mật và quyền riêng tư khi nối Slack

Slack là một **kênh phân phối thông tin**. Người vào Slack channel có thể nhìn thấy nội dung bot gửi tới channel, kể cả khi họ **không có quyền mở repository private** hoặc ticket cụ thể trong Bitbucket/Jira. Do đó cần thẩm định **người nhận** và **mức dữ liệu công bố** trước khi tạo subscription.

### 11.1. Nguyên tắc bảo mật

| Rủi ro | Biện pháp |
| --- | --- |
| Tin repo private vào channel công khai | Rà soát thành viên/channel và dùng private channel có quản trị phù hợp. |
| Tên branch/commit message chứa secret hoặc dữ liệu khách hàng | Đặt quy ước đặt tên an toàn, rà soát PR/title, không dùng Slack để phát tán lại dữ liệu nhạy cảm. |
| Jira work item nhạy cảm/giới hạn quyền | Kiểm tra Jira permissions và **work item security**; không tạo automation riêng vượt qua kiểm soát. |
| Người dùng thao tác Merge/Re-run từ Slack không đúng vai trò | Dùng đúng danh tính và quyền Bitbucket; xác minh merge checks/branch restrictions trong PR. |
| Webhook Slack incoming URL bị lộ | Xem webhook URL/token là **secret**; đặt trong secret manager, rotate khi lộ, không đưa vào Git/log. |
| Bot/ứng dụng được cài mà không có phê duyệt | Dùng cơ chế Slack App approval/Jira site admin và quy trình cấp quyền hiện có. |
| External bridge tự động forward mọi comment/diff | Giới hạn payload, xác thực event, xử lý replay/retry, log tối thiểu và chính sách lưu dữ liệu. |
| Thành viên rời nhóm vẫn còn channel access | Rà soát membership và thu hồi quyền Slack/Atlassian theo quy trình offboarding. |

Jira Cloud for Slack tôn trọng các quyền Jira khi người dùng truy vấn hoặc thực hiện hành động; theo tài liệu Atlassian, thông báo không được gửi cho một số work item có **work-item-level security restrictions**. Tuy nhiên không nên dựa vào giả định đó để gửi thông tin nhạy cảm qua một **custom webhook/automation ngoài ứng dụng chính thức**, vì nó có cơ chế quyền riêng.

### 11.2. Hành động trong Slack không phải phê duyệt bảo mật

Nhận nút Merge trong notification **không** thay thế việc đọc PR diff, xác minh source/destination, approvals, Pipelines latest commit và merge checks. Nhận nút transition/assign trong Jira cũng không có nghĩa mọi người có quyền thực hiện: Jira vẫn phải kiểm tra quyền.

Với công việc nhạy cảm, dùng **link dẫn về ứng dụng gốc** để hoàn tất kiểm chứng. Không đính kèm trực tiếp private key, API token hoặc log production chưa được lọc vào Slack thread.

## 12. Kiểm thử luồng thông báo trước khi sử dụng thật

### 12.1. Môi trường

Dùng **repository private lab** `training-team/notifications-lab`, Jira space `LAB` và Slack channel thử nghiệm `#integration-lab`. Cần một người có quyền quản trị subscription và ít nhất một thành viên nhận tin để xác minh thực tế.

Không dùng môi trường production để thử deployment succeeded/stopped hoặc đăng ký nhánh bảo vệ chỉ nhằm tạo thông báo. Các sự kiện cần rủi ro cao có thể được **mô phỏng và ghi NOT RUN** nếu lab không hỗ trợ.

### 12.2. Ma trận test

| ID | Thiết lập | Hành động thử | Expected |
| --- | --- | --- | --- |
| **B1** | Bitbucket subscription bật PR created | Tạo PR lab từ feature branch. | Một thông báo PR mới ở đúng channel được đăng ký. |
| **B2** | Bật PR comment khi nhóm thật sự dùng | Comment vô hại trên PR lab. | Tin có ID/link PR, không chứa secret. |
| **B3** | Bật pipeline failed trên nhánh lab được phép | Chạy pipeline test chủ ý thất bại trong repo lab. | Tin failed đến kênh CI đúng. |
| **B4** | Bật pipeline fixed | Sửa pipeline test rồi chạy lại thành công. | Tin fixed/khôi phục nếu ứng dụng/event thực sự hỗ trợ. |
| **B5** | Filter chỉ nhánh quan trọng | Push vào branch ngoài phạm vi subscription. | Không có tin của sự kiện đó ở channel kiểm thử. |
| **J1** | Jira channel subscription chỉ work item priority cao | Tạo/đổi trạng thái ticket lab ưu tiên cao. | Tin Jira đúng channel, link work item chính xác. |
| **J2** | Jira filter loại priority thấp | Cập nhật ticket lab priority thấp. | Không có notification channel nếu rule đã loại. |
| **J3** | Personal `/jira notify` Essentials | Giao ticket cho người kiểm thử/mention hợp lệ. | DM `@Jira` theo lựa chọn; không ping kênh không cần thiết. |
| **D1** | Đã gỡ legacy webhook/app trùng | Lặp event PR trên repo lab. | Không còn bản sao ngoài danh sách subscriptions đã chủ đích. |

**Quan trọng:** Expected là dự kiến; chỉ đánh dấu **PASS** sau khi quan sát. Một webhook có độ trễ hoặc job pipeline vẫn đang pending chưa đủ để kết luận Failed/Passed. Ghi thời gian gửi/nhận, event ID nếu công cụ cung cấp, nguồn subscription và channel cụ thể.

### 12.3. Kiểm tra theo cách “một thay đổi, một giả thuyết”

Khi subscription gửi quá nhiều tin:

1. Ghi baseline trong một khoảng thời gian và loại event gây ồn.
2. Thay **một nhóm filter**: ví dụ tắt branch updated ở kênh reviewer.
3. Lặp lại event test tương đương.
4. So sánh số thông báo **hữu ích** và số thông báo ngoài mong đợi.
5. Ghi kết luận, owner và ngày đánh giá lại.

Đừng cùng lúc xóa webhook, tắt Jira, đổi branch pattern và mute Slack rồi kết luận biết chính xác yếu tố nào đã giải quyết vấn đề.

## 13. Giảm nhiễu nhưng không bỏ lỡ sự cố

Giảm **số tin** không phải mục tiêu cuối; mục tiêu là giúp người nhận phản ứng tốt hơn.

### 13.1. Các chỉ số theo dõi

| Chỉ số | Dùng để hỏi điều gì? | Lưu ý |
| --- | --- | --- |
| **Thông báo/24 giờ theo channel** | Kênh nào đang quá tải? | Đếm theo event type và theo thời gian làm việc, không chỉ tổng. |
| **Tỷ lệ tin có hành động** | Bao nhiêu tin dẫn đến review/điều tra/ra quyết định? | Cần định nghĩa “có hành động” rõ; không chỉ xem reaction emoji. |
| **Số bản sao cùng sự kiện** | Có app/webhook/subscription trùng? | Phân biệt bản sao ngoài ý muốn với routing được duyệt. |
| **Thời gian nhận biết build lỗi quan trọng** | Alert CI có đến người trực đủ nhanh không? | Đo trên nhánh quan trọng và thời gian trực. |
| **Thời gian phản hồi PR cần review** | Người review có thấy và xử lý thông báo hữu ích? | Tách PR Draft và Ready, tính theo lịch làm việc. |
| **Số sự cố bị bỏ lỡ** | Việc giảm noise có tắt nhầm tín hiệu quan trọng không? | Không hạ tín hiệu incident chỉ để đẹp số liệu. |

### 13.2. Chu kỳ rà soát mẫu

- **Tuần đầu:** thử cấu hình trong kênh lab, kiểm tra quyền và các sự kiện âm tính/dương tính.
- **Sau một sprint:** đếm tin hữu ích/không hữu ích, hỏi reviewer và CI owner về việc bỏ lỡ thông báo.
- **Khi đổi workflow:** ví dụ đổi `develop` thành `main`, đổi tiền tố `release/*`, tách repository, đổi Jira priority hoặc thêm runner, cập nhật subscription tương ứng.
- **Khi một người rời nhóm:** kiểm tra owner subscription và quyền Slack/Jira/Bitbucket; nếu cần, chuyển quyền quản lý sang người còn phụ trách.

Đây là **nhịp vận hành gợi ý**, không phải lịch tự động do Bitbucket/Jira cung cấp.

## 14. Sự cố thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách chẩn đoán |
| --- | --- | --- |
| Không thấy `Slack → Settings` trong Bitbucket | Đang ở sai repository hoặc thiếu Repository admin permission. | Kiểm tra repo, quyền và khu vực tích hợp hiện hành. |
| Bấm Connect nhưng không cài được app | Slack workspace có chính sách duyệt ứng dụng hoặc thiếu quyền ủy quyền. | Nhờ Slack admin/owner xem app approval, không tạo webhook riêng trái chính sách. |
| Channel private không xuất hiện trong picker | Mặc định Bitbucket có thể không liệt kê private channels. | Trong private channel được phép, chạy `/bitbucket connect <repository URL>`. |
| Repo đã connected nhưng channel không có thông báo | Chưa tạo subscription, sai workspace/channel, chưa bật event hoặc branch filter không khớp. | Kiểm tra `Settings → Slack → Settings` và thử event lab đúng loại. |
| Nhận hai tin Bitbucket cho cùng PR | App cũ/webhook cũ và subscription mới cùng gửi, hoặc hai subscription chồng nhau. | Rà soát Webhooks, Slack App Directory và các subscription. |
| PR created đến nhưng pipeline failed không đến | Chưa bật pipeline failed hoặc branch pattern/phạm vi không phù hợp. | Kiểm tra event settings và chạy pipeline lỗi trong lab. |
| Thông báo sửa subscription báo “Something went wrong” | Authorization token giữa Bitbucket và Slack có vấn đề. | Theo KB Atlassian: đăng xuất `/bitbucket logout` ở kênh, tái ủy quyền qua Add subscription, kiểm tra lại quyền. |
| Jira bot không kết nối site | Jira site admin tắt tích hợp; app chưa được phê duyệt hoặc tài khoản chưa liên kết. | Kiểm tra Jira site settings, Slack app, Atlassian account. |
| `/jira connect` không hiện project/space | Sai Jira site, thiếu quyền xem space hoặc bot chưa được mời vào private channel. | Kiểm tra site, space permission, kênh và account. |
| Channel nhận quá nhiều Jira updates | Bộ lọc event/priority/work type quá rộng hoặc nhiều subscription. | Dùng `/jira manage` để chỉnh hoặc pause một subscription. |
| Jira cá nhân và email cùng báo một thay đổi | Personal notifications bật cả Slack DM và email. | Kiểm tra `/jira notify` và Jira email notification settings, giữ kênh bắt buộc. |
| Jira work item đặc biệt không gửi tin | Work-item-level security, bộ lọc hoặc quyền không cho phép. | Kiểm tra quyền/schema ở Jira; không tìm cách bỏ security để gửi tin. |
| PR có Jira key nhưng ticket không hiện development | Jira chưa kết nối Bitbucket hoặc key đặt sai/không đủ quyền view development. | Kiểm tra Jira development integration, issue key, branch/PR và quyền. |
| Tắt branch updated rồi vẫn thấy activity | Tin có thể do PR updated, push-related webhook khác hoặc Jira automation. | Xác định **loại event thật** và subscription gửi, không chỉ dựa vào nội dung trông giống nhau. |
| Không ai phản hồi cảnh báo build | Kênh không có người trực/owner hoặc bị mute do nhiễu. | Xác định trách nhiệm phản hồi và mức ưu tiên, giảm noise tại nguồn. |
| Trạng thái PR “approved” nhưng Merge từ Slack lỗi | Merge checks/branch permissions/PR state chưa đạt. | Mở PR trong Bitbucket, xác minh và sửa nguyên nhân theo quyền. |

Nguồn xử lý authorization: [Atlassian — Troubleshooting Slack notification settings update error](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-slack-notification-settings-update-error-in-bitbucket/).

## 15. Bài thực hành: Từ kênh ồn ào đến kênh có hành động

**Bối cảnh:** Đội có repo Bitbucket Cloud giả định `training-team/checkout-lab`, Jira space `LAB` và Slack workspace thử nghiệm. Ban đầu `#integration-lab` nhận gần như mọi event Git, PR, Pipelines và Jira work item; thành viên thường bỏ lỡ tin build lỗi vì kênh quá nhiều update.

**Yêu cầu:** Thực hiện trong môi trường lab do người hướng dẫn quản lý. Không cấp quyền admin ngoài phạm vi cần thiết, không chia sẻ secret và không tạo sự kiện deployment trên production.

### Phần A — Khảo sát và lập chính sách

1. Liệt kê các subscription Bitbucket, Jira và webhook đang gửi tới kênh lab.
2. Nhận diện 3 loại tin có giá trị hành động cao và 3 loại tin ít giá trị.
3. Chọn một channel chính cho **PR review**, một channel cho **CI failures** và một channel/DM cho **Jira priority/assignment**.
4. Viết ma trận event → channel → owner → expected action trước khi sửa setting.
5. Kiểm tra Slack membership của các kênh để bảo đảm không lộ metadata repo private/ticket.

### Phần B — Kết nối Bitbucket và chọn sự kiện

1. Với quyền repo admin, kết nối Bitbucket Cloud for Slack trong **Repository settings → Slack → Settings**.
2. Tạo subscription PR events tới kênh reviewer, hạn chế branch updated nếu nó không phục vụ hành động.
3. Tạo subscription pipeline failed/fixed tới kênh CI với nhánh/pattern phù hợp.
4. Kiểm tra một PR lab được tạo, một build lỗi lab và một build được sửa; ghi số thông báo và link.
5. Nếu có webhook Slack cũ trong lab, chỉ gỡ sau khi xác nhận nó thực sự đã được app mới thay thế.

### Phần C — Kết nối Jira

1. Cài/kết nối Jira Cloud for Slack với Atlassian account được cấp phép.
2. Dùng `/jira connect` trong channel Jira; chọn `LAB` và lọc ticket ưu tiên cao hoặc loại event cần thiết.
3. Dùng `/jira notify` để chọn Essentials cho tài khoản người thử; kiểm tra DM khi được giao ticket lab.
4. Dùng `/jira manage` để xác minh và thay đổi ít nhất một bộ lọc.
5. Tạo một ticket priority thấp, cập nhật nó và xác minh không có tin ở channel chỉ dành cho priority cao.

### Phần D — Đối chiếu Jira, PR và đánh giá noise

1. Tạo branch hoặc PR có chứa Jira key giả định đúng của ticket lab **khi Jira đã kết nối Bitbucket**.
2. Kiểm tra Jira development panel có liên kết PR/branch phù hợp và thông báo Slack đưa tới đúng nơi.
3. So sánh hai cấu hình **trước/sau** ở cùng tập sự kiện thử.
4. Xác nhận không có tin lặp ngoài chủ đích, kênh không nhận sự kiện đã loại và tin build failed quan trọng vẫn được gửi.
5. Viết quyết định vận hành: owner từng subscription, cách rà soát và kế hoạch ứng phó khi app mất kết nối.

### Mẫu báo cáo

~~~text
Bitbucket workspace / repository: ...
Jira site / space: ...
Slack workspace và các channel được phép: ...
Người quản trị subscription: ...
Kết nối Bitbucket Slack: PASS / FAIL / BLOCKED
Kết nối Jira Slack: PASS / FAIL / BLOCKED
Bitbucket subscription 1: channel / branch / event: ...
Bitbucket subscription 2: channel / branch / event: ...
Jira channel subscription: space / priority / event / JQL nếu có: ...
Jira personal notify: Essentials / All / Off
Webhook/app cũ đã xem xét: ...
Event PR created: Expected / Actual: ...
Event pipeline failed/fixed: Expected / Actual: ...
Event Jira priority cao: Expected / Actual: ...
Event ngoài bộ lọc không được gửi: PASS / FAIL / NOT RUN
Thông báo trùng ngoài chủ đích: ... trường hợp
Tín hiệu quan trọng bị mất: Có / Không / Chưa kiểm tra
Quyền riêng tư / Slack membership: ...
Nguồn lưu bằng chứng an toàn: ...
Owner phản hồi và ngày rà soát: ...
~~~

### Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| **Phân biệt ứng dụng** | Biết rõ hai Slack apps và kết nối Jira–Bitbucket là ba lớp khác nhau. |
| **Cấu hình chính xác** | Bitbucket subscription đúng repository/channel/nhánh/sự kiện; Jira subscription đúng space/priority/event. |
| **Tín hiệu hữu ích** | Có owner và hành động rõ cho PR cần review, build lỗi và ticket quan trọng. |
| **Giảm nhiễu** | Đã bỏ một nguồn thông báo ít giá trị hoặc trùng và chứng minh bằng test. |
| **Test âm tính** | Event ngoài bộ lọc không xuất hiện ở kênh mục tiêu, nếu đã thử thành công. |
| **Bảo mật** | Kênh và app được phê duyệt, không lộ repo/ticket/secret ngoài phạm vi. |
| **Vận hành** | Có quy trình kiểm tra khi app mất quyền, webhook cũ gửi trùng hoặc owner thay đổi. |

## 16. Ghi nhớ

- **Bitbucket Cloud for Slack** gửi tín hiệu repository, PR, Pipeline, build, tag và deployment; **Jira Cloud for Slack** gửi tín hiệu work item và hỗ trợ DM/channel theo bộ lọc.
- Cấu hình **Bitbucket ↔ Jira** giúp liên kết issue key với branch/commit/PR, nhưng **không tự khử trùng** mọi thông báo Slack của hai app.
- Với Bitbucket, chọn **channel subscription + event type + branch/pattern/repository scope**; với Jira, dùng **`/jira connect`**, **`/jira manage`**, **`/jira notify`** cùng bộ lọc priority, event và JQL tại nơi được hỗ trợ.
- Giảm nhiễu hiệu quả nhất là **lọc tại nguồn**, tắt sự kiện không có người xử lý và gỡ cấu hình legacy/webhook gửi trùng có kiểm chứng.
- Slack channel là nơi **phân phối metadata/nội dung**, không phải nơi tự động bảo toàn mọi quyền xem repository hoặc ticket; luôn rà soát người nhận và dữ liệu nhạy cảm.
- Thông báo **PR approved ≠ PR merged ≠ deploy thành công**; build xanh không thay thế code review và merge checks.
- Đo hiệu quả bằng **tin có thể hành động, sự cố được phát hiện, số tin trùng và tín hiệu bị bỏ lỡ** — không chỉ số lượng tin giảm đi.

## Tài liệu tham khảo chính thức

- [Atlassian — Integrate Bitbucket Cloud with Slack](https://support.atlassian.com/bitbucket-cloud/docs/integrate-bitbucket-cloud-with-slack/)
- [Atlassian — Integrate Slack with Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/integrate-slack-with-pipelines/)
- [Atlassian — Integrate Jira Cloud and Slack](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-for-slack/)
- [Atlassian — Get Jira notifications in Slack](https://support.atlassian.com/jira-software-cloud/docs/get-jira-notifications-in-slack/)
- [Atlassian — Use Jira Cloud with Bitbucket](https://support.atlassian.com/jira-software-cloud/docs/use-jira-cloud-with-bitbucket/)
- [Atlassian — Reference work items in your development spaces](https://support.atlassian.com/jira-software-cloud/docs/reference-issues-in-your-development-work/)
- [Atlassian — Connect Jira Cloud to Bitbucket](https://support.atlassian.com/jira-cloud-administration/docs/connect-jira-cloud-to-bitbucket/)
- [Atlassian — Troubleshooting Slack notification settings update error in Bitbucket](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-slack-notification-settings-update-error-in-bitbucket/)
- [Atlassian — Slack integration problems in Jira Cloud](https://support.atlassian.com/jira/kb/unable-to-integrate-slack-with-jira-project/)
