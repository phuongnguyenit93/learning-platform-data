# Thiết lập thông báo, theo dõi đối tượng và tùy chọn giao diện

## 1. Mục tiêu bài học

Trong Bitbucket Cloud, nhóm phát triển thường xử lý nhiều repository, pull request (PR), lần chạy Bitbucket Pipelines và bình luận code review cùng lúc. Nếu không cấu hình thông báo hợp lý, bạn có thể bỏ lỡ yêu cầu review hoặc kết quả build; nếu theo dõi mọi hoạt động ở mọi repository, hộp thư lại nhanh chóng trở nên quá tải.

Sau bài học này, bạn có thể:

- Phân biệt trung tâm thông báo trong Bitbucket với email thông báo và trạng thái theo dõi (watch).
- Bật hoặc tắt thông báo trong ứng dụng và email theo nhu cầu.
- Theo dõi repository, PR và các hoạt động liên quan; bỏ theo dõi khi không còn cần thiết.
- Chọn phạm vi thông báo phù hợp cho commit, PR, Pipelines và các đối tượng khác.
- Tùy chỉnh giao diện sáng/tối, ngôn ngữ, phím tắt và thông báo trên console.
- Xử lý các tình huống thiếu hoặc thừa thông báo mà không bỏ lỡ sự kiện quan trọng của nhóm.

> **Phạm vi:** Bài học hướng dẫn Bitbucket Cloud tại `https://bitbucket.org`. Tên mục hoặc vị trí nút có thể thay đổi theo đợt cập nhật giao diện. Bitbucket Data Center có cơ chế cấu hình thông báo riêng; hãy dùng tài liệu đúng phiên bản nếu tổ chức tự vận hành Data Center.

## 2. Hiểu ba khái niệm: thông báo, email và theo dõi

Thông báo trong Bitbucket có nhiều nguồn. Cần hiểu từng nguồn để biết nơi kiểm tra và cách điều chỉnh.

| Khái niệm | Nội dung | Nơi xem hoặc cấu hình |
| --- | --- | --- |
| **Notification center** | Các hoạt động trực tiếp liên quan đến bạn, đặc biệt là hoạt động trên PR như bình luận, yêu cầu thay đổi, phê duyệt, merge, thêm reviewer và mention. | Biểu tượng chuông trên thanh điều hướng Bitbucket. |
| **Email notifications** | Email về hoạt động tài khoản và những đối tượng bạn đang theo dõi, tùy loại sự kiện đã bật. | Email chính của Atlassian account và Personal Bitbucket settings → Notifications. |
| **Watch / Unwatch** | Đăng ký hoặc ngừng đăng ký nhận cập nhật về một đối tượng như repository hay PR. | Trang repository, trang PR và mục Notifications trong Personal Bitbucket settings. |
| **Tùy chọn giao diện** | Cách Bitbucket hiển thị và phản hồi trên trình duyệt của bạn. | Menu hồ sơ và Personal Bitbucket settings. |

### 2.1. Notification center

Chọn biểu tượng **Notifications** (hình chuông) trên thanh điều hướng trên cùng để mở trung tâm thông báo. Bitbucket có thể hiển thị thông báo khi người khác:

- Bình luận trên một pull request.
- Yêu cầu thay đổi hoặc phê duyệt pull request.
- Merge hoặc từ chối pull request.
- Thêm reviewer vào pull request.
- Nhắc đến bạn trong mô tả hoặc bình luận PR.
- Nhắc reviewer xử lý PR nếu tính năng nudge được bật.

Trung tâm này tập trung vào hoạt động có liên quan trực tiếp đến bạn. Email phát sinh vì bạn đang watch một PR không nhất thiết xuất hiện trong notification center. Vì vậy, nếu bạn đang theo dõi repository hoặc pipeline, hãy kiểm tra email và trạng thái watch tương ứng thay vì chỉ nhìn vào biểu tượng chuông.

Bạn có thể bật **Only show unread** để chỉ xem thông báo chưa đọc. Chọn dấu chấm bên cạnh một mục để đánh dấu đã đọc; chọn **Mark all as read** để đánh dấu toàn bộ thông báo hiện có là đã đọc. Thao tác đánh dấu đã đọc không xóa thông báo. Các mục trong notification center được tự động loại khỏi danh sách sau 30 ngày; email cũ vẫn có thể còn trong hộp thư.

### 2.2. Email notifications

Email thông báo được gửi đến **địa chỉ email chính** của Atlassian account. Nếu tài khoản có nhiều email alias, các thông báo Bitbucket vẫn gửi đến email chính, không mặc nhiên gửi đến mọi alias.

Email có thể thông báo về repository, PR, commit, issue/work item, snippet hoặc Pipelines tùy đối tượng đang được theo dõi và loại sự kiện được bật. Một số watch được Bitbucket thiết lập tự động, chẳng hạn:

- Repository do bạn tạo.
- Pull request do bạn tạo.
- Work item hoặc pull request mà bạn đã bình luận.

Bạn có thể ngừng watch một đối tượng để giảm email, nhưng đừng giả định rằng bỏ theo dõi sẽ chặn mọi thông báo. Ví dụ, thông báo khi người khác mention bạn trong bình luận hoặc khi quyền truy cập repository/workspace của bạn thay đổi có thể vẫn được gửi.

## 3. Bật và cấu hình thông báo cá nhân

### Bước 1 — Mở Personal Bitbucket settings

1. Đăng nhập đúng Atlassian account.
2. Trên thanh điều hướng, chọn biểu tượng **Settings** (bánh răng).
3. Chọn **Personal Bitbucket settings**.
4. Trong nhóm **General**, mở **Notifications**.

Đây là thiết lập cá nhân của tài khoản. Thay đổi của bạn không tự thay đổi cấu hình thông báo cho các thành viên khác hoặc chính sách workspace.

### Bước 2 — Bật thông báo trong ứng dụng

Trong trang **Notifications**, kiểm tra trạng thái in-app notifications. Chọn **Enable in-app notifications** nếu muốn bật hoặc **Disable in-app notifications** nếu muốn tắt theo nhu cầu.

Khi bật, bạn có thể mở chuông ở thanh điều hướng để đọc các hoạt động liên quan đến mình. Dùng **Only show unread** khi cần tập trung xử lý việc mới. Khi muốn xem lại cả thông báo đã đọc, tắt bộ lọc này.

### Bước 3 — Bật email notifications

Trong cùng trang **Notifications**, chọn **Enable email notifications** để nhận email hoặc **Disable email notifications** nếu không muốn nhận email Bitbucket theo thiết lập này.

Khi email bị tắt, các tùy chọn chi tiết **Email me about** sẽ không khả dụng. Khi email được bật, hãy kiểm tra email chính trong Atlassian account và chọn loại hoạt động thực sự cần theo dõi.

**Khuyến nghị:** Dùng notification center cho việc cần phản hồi trực tiếp như review và mention; dùng email cho các repository hoặc pipeline bạn chịu trách nhiệm theo dõi. Nếu nhóm có quy định phản hồi sự cố qua email, hãy giữ các loại thông báo bắt buộc theo quy trình vận hành.

## 4. Theo dõi repository và pull request

### 4.1. Watch repository

Watch repository phù hợp khi bạn cần biết những thay đổi đáng chú ý trong một kho mã nguồn, ví dụ repository của dịch vụ mà bạn đang trực vận hành.

1. Mở đúng repository trong workspace.
2. Mở menu thao tác của repository (thường là nút **…** ở khu vực tiêu đề).
3. Chọn **Watch repository** nếu mục này đang hiển thị.
4. Nếu giao diện cung cấp **Manage Notifications**, mở mục đó để chọn chi tiết loại hoạt động muốn nhận, chẳng hạn commits, pull requests, Pipelines hoặc issues.
5. Kiểm tra trạng thái watch trong phần Notifications của Personal Bitbucket settings hoặc ngay tại repository.

Tên mục và các loại thông báo có thể khác nhau theo giao diện, tính năng đang bật và loại repository. Chọn đúng repository trước khi bật watch; không bật theo dõi hàng loạt nếu bạn chỉ chịu trách nhiệm một dịch vụ.

### 4.2. Watch một pull request cụ thể

Bạn có thể theo dõi một PR khi được giao review, cần quan sát một thay đổi quan trọng hoặc muốn nhận cập nhật trong lúc chờ tác giả xử lý phản hồi.

1. Mở pull request cần theo dõi.
2. Mở menu **…** của PR.
3. Chọn **Watch** để theo dõi hoặc **Unwatch** để ngừng theo dõi nếu đang bật.
4. Khi cần xem lại các PR đang theo dõi, mở danh sách **Pull requests** và dùng bộ lọc **I'm watching** nếu bộ lọc này có trong giao diện workspace.

Để ngừng nhận cập nhật của một PR đã hoàn tất, hãy mở chính PR đó và chọn **Unwatch**. Cách này hữu ích khi PR đã merge hoặc không còn thuộc phạm vi công việc của bạn.

### 4.3. Quản lý danh sách đối tượng đang theo dõi

Trong **Personal Bitbucket settings → Notifications**, xem các nhóm đối tượng đang được theo dõi và dùng **Manage** khi tùy chọn này xuất hiện. Bỏ watch các repository hoặc đối tượng không còn liên quan.

Đối với pull request, cách quản lý đáng tin cậy là mở PR cụ thể và dùng **… → Watch/Unwatch**. Không phụ thuộc vào một trang tổng hợp PR đã theo dõi trong Personal settings vì giao diện quản lý tập trung này đã thay đổi; bộ lọc **I'm watching** trong danh sách PR có thể giúp tìm lại các PR đó.

### 4.4. Chọn phạm vi watch phù hợp

| Nhu cầu | Cấu hình gợi ý |
| --- | --- |
| Là thành viên phát triển của một dịch vụ | Watch repository của dịch vụ; bật loại cập nhật cần thiết như PR hoặc commit. |
| Được giao review một thay đổi | Watch PR cụ thể trong thời gian review và bỏ watch khi không còn cần cập nhật. |
| Chịu trách nhiệm theo dõi CI | Bật thông báo Pipelines ở repository hoặc theo dõi build cụ thể nếu giao diện cung cấp biểu tượng chuông. |
| Chỉ cần biết thay đổi ở một vài đầu việc | Watch work item/PR cụ thể thay vì watch mọi repository trong workspace. |
| Đã chuyển sang nhóm hoặc dịch vụ khác | Rà soát danh sách đang watch và bỏ các đối tượng cũ. |

Watch là đăng ký nhận cập nhật, không phải cấp quyền truy cập. Bạn vẫn cần quyền repository phù hợp để xem mã nguồn, PR hoặc pipeline.

## 5. Theo dõi thông báo Bitbucket Pipelines

Với vai trò phát triển hoặc vận hành, trạng thái build có thể quan trọng ngang với cập nhật PR. Bitbucket Cloud cho phép quản lý thông báo Pipelines ở phạm vi repository hoặc build cụ thể, tùy giao diện và cấu hình.

**Theo dõi hoạt động Pipelines của repository:**

1. Mở repository.
2. Mở menu thao tác **…** và chọn **Manage Notifications** nếu có.
3. Bật loại thông báo **Pipelines**.
4. Lưu hoặc xác nhận thay đổi nếu giao diện yêu cầu.

**Theo dõi một build cụ thể:** Mở trang build/run tương ứng và chọn biểu tượng chuông nếu có để bật thông báo cho lần chạy đó.

Hãy chọn phạm vi theo trách nhiệm thực tế. Người chịu trách nhiệm CI của một dịch vụ có thể cần theo dõi các build của repository; người chỉ review một PR thường chỉ cần quan sát trạng thái build liên quan đến PR đó. Thông báo Pipelines giúp bạn phát hiện kết quả build, nhưng không thay thế việc đọc log, xác định nguyên nhân lỗi và tuân thủ merge checks.

## 6. Tùy chỉnh giao diện Bitbucket

Các tùy chọn dưới đây chủ yếu ảnh hưởng đến trải nghiệm của tài khoản đang đăng nhập.

### 6.1. Chọn theme sáng hoặc tối

1. Chọn **Your profile** ở góc phải trên cùng của thanh điều hướng.
2. Chọn **Theme**.
3. Chọn một trong các chế độ:

| Chế độ | Cách hiển thị |
| --- | --- |
| **Light** | Nền sáng, chữ tối; thường là mặc định. |
| **Dark** | Nền tối, chữ sáng. |
| **Match browser** | Theo theme đang được đặt trong trình duyệt; nếu trình duyệt không đặt theme, Bitbucket dùng mặc định. |

Theme chỉ thay đổi cách giao diện hiển thị trên tài khoản của bạn. Nó không thay đổi mã nguồn, quyền repository, cấu hình branch, pipeline hoặc giao diện của đồng đội.

### 6.2. Chọn ngôn ngữ hồ sơ

1. Mở **Settings → Personal Bitbucket settings**.
2. Tìm phần **Bitbucket profile settings**.
3. Chọn **Language** mong muốn.
4. Chọn **Update** để lưu.

Một số phần của Bitbucket có thể chưa được dịch đầy đủ, vì vậy bạn vẫn có thể gặp nhãn hoặc nội dung tiếng Anh sau khi chọn ngôn ngữ khác. Ngôn ngữ hiển thị không ảnh hưởng đến tên branch, commit, nội dung PR hay cấu hình pipeline.

### 6.3. Bật hoặc tắt keyboard shortcuts

Trong **Personal Bitbucket settings**, phần **Preferences** có tùy chọn **Enable keyboard shortcuts**. Giữ đánh dấu nếu bạn thường xuyên dùng phím tắt để thao tác nhanh; bỏ đánh dấu nếu phím tắt gây xung đột với trình duyệt hoặc công cụ hỗ trợ. Chọn **Update** để lưu.

Khi dùng phím tắt, hãy đảm bảo con trỏ không đang ở trường nhập liệu nếu thao tác dự kiến dành cho trang. Nếu thao tác bất ngờ kích hoạt khi bạn soạn bình luận hoặc mô tả PR, kiểm tra tùy chọn này.

### 6.4. Tùy chọn console messages

Trong cùng phần **Preferences**, **Enable console messages** điều khiển việc hiển thị các thông điệp không khẩn cấp của Bitbucket trong console trình duyệt. Bỏ chọn nếu bạn không muốn các thông điệp này xuất hiện trong console; chọn **Update** để lưu.

Console messages không phải là thông báo email hay notification center. Khi điều tra lỗi giao diện hoặc tích hợp, quản trị viên hoặc kỹ sư hỗ trợ có thể yêu cầu bạn mở Developer Tools để xem lỗi; không chia sẻ cookie, token, header xác thực hoặc dữ liệu bí mật trong console.

## 7. Quy trình thiết lập mẫu cho một thành viên nhóm phát triển

**Bối cảnh:** An làm việc trong nhóm backend, chịu trách nhiệm repository `api-service`. An thường review PR của nhóm, theo dõi kết quả Pipelines của dịch vụ và muốn dùng giao diện tối.

1. An mở Personal Bitbucket settings và xác nhận email notifications đang bật, email chính là địa chỉ công việc.
2. An giữ notification center để nhận hoạt động PR trực tiếp như mention, bình luận và yêu cầu review.
3. An mở repository `api-service`, bật watch và chọn các loại cập nhật cần thiết cho vai trò của mình.
4. Khi được giao review PR `feature/cache`, An mở PR đó và chọn **… → Watch** để theo dõi các cập nhật của PR.
5. An bật thông báo Pipelines ở repository hoặc build cần theo dõi.
6. Sau khi PR được merge và không còn cần theo dõi, An chọn **… → Unwatch** trên PR.
7. An chọn **Dark** trong menu hồ sơ và giữ keyboard shortcuts nếu thường xuyên sử dụng.
8. An định kỳ rà soát các repository đang watch để bỏ những dự án đã chuyển giao.

**Kết quả mong đợi:** An nhận được tín hiệu về các hoạt động có liên quan đến công việc, biết nơi kiểm tra thông báo trực tiếp và email, giảm thông báo thừa, đồng thời có giao diện phù hợp với thói quen làm việc.

## 8. Xử lý sự cố thông báo và giao diện

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Không nhận email khi repository có commit mới | Email notifications đang tắt; repository chưa được watch; loại sự kiện commit chưa được chọn. | Mở Personal settings → Notifications, bật email, kiểm tra trạng thái watch và phạm vi thông báo của repository. |
| Có email nhưng không thấy mục tương ứng trong chuông | Email được tạo bởi hoạt động watch; notification center chủ yếu hiển thị hoạt động PR trực tiếp. | Kiểm tra email và đối tượng đang watch; không dùng notification center làm nơi duy nhất để kiểm tra. |
| Không thấy PR trong danh sách đang theo dõi | PR chưa được watch hoặc đang ở workspace khác. | Mở đúng workspace, dùng bộ lọc **I'm watching** nếu có; mở PR và kiểm tra menu **… → Watch/Unwatch**. |
| Nhận quá nhiều email | Đang watch cả repository hoặc nhiều đối tượng không còn liên quan; phạm vi thông báo quá rộng. | Dùng Manage Notifications để thu hẹp loại sự kiện; bỏ watch repository/PR đã hoàn tất. |
| Vẫn nhận thông báo sau khi bỏ watch | Có người mention bạn hoặc quyền truy cập workspace/repository thay đổi. | Kiểm tra nội dung thông báo và nguồn sự kiện; các thông báo liên quan trực tiếp đến tài khoản có thể vẫn được gửi. |
| Không nhận được email dù đã bật | Sai email chính, bộ lọc spam/quarantine, tùy chọn email Atlassian hoặc hệ thống mail chặn thư. | Kiểm tra email chính, thư rác, quy tắc lọc và nhờ quản trị viên mail kiểm tra việc nhận thư từ Atlassian/Bitbucket. |
| Một email thông báo không được gửi | Nội dung thông báo quá lớn hoặc bị hệ thống email lọc/chặn. | Kiểm tra kích thước nội dung PR/bình luận và bộ lọc mail; tài liệu Atlassian nêu email thông báo lớn hơn 6 MB có thể bị loại bỏ. |
| Theme không thay đổi như mong muốn | Đang chọn Match browser hoặc trình duyệt chưa đặt theme. | Chọn trực tiếp Light/Dark hoặc cập nhật theme của trình duyệt rồi tải lại Bitbucket. |
| Phím tắt kích hoạt ngoài ý muốn | Keyboard shortcuts đang bật và trùng thao tác nhập liệu. | Mở Personal settings → Preferences, bỏ chọn Enable keyboard shortcuts rồi chọn Update. |

Khi báo lỗi cho quản trị viên, hãy nêu workspace, repository hoặc PR liên quan, loại thông báo mong đợi, thời điểm xảy ra và trạng thái cài đặt. Không gửi mật khẩu, cookie, API token hoặc thông tin xác thực trong ảnh chụp màn hình và log.

## 9. Bài thực hành

Thực hiện trên một repository thử nghiệm hoặc repository mà nhóm đã cho phép bạn theo dõi.

1. Mở Personal Bitbucket settings → Notifications. Ghi lại trạng thái in-app notifications và email notifications.
2. Xác nhận email chính của Atlassian account là địa chỉ bạn có thể truy cập.
3. Mở repository được giao và bật watch. Nếu có Manage Notifications, chọn loại sự kiện cần thiết cho vai trò của bạn.
4. Mở một PR đang hoạt động, chọn **… → Watch**, sau đó kiểm tra PR có xuất hiện khi dùng bộ lọc **I'm watching** hay không.
5. Mở menu hồ sơ, chọn **Dark** hoặc **Match browser**.
6. Mở Personal Bitbucket settings → Preferences, kiểm tra keyboard shortcuts và console messages; lưu nếu bạn thay đổi.
7. Quay lại trang Notifications và bỏ watch PR thử nghiệm nếu không cần tiếp tục theo dõi.

**Câu hỏi tự kiểm tra**

1. Notification center và email notifications khác nhau ở điểm nào?
2. Vì sao bạn có thể nhận email về một repository nhưng không thấy sự kiện đó trong notification center?
3. Khi nào nên watch toàn bộ repository, khi nào chỉ nên watch một PR?
4. Nếu không nhận email về pipeline, bạn cần kiểm tra những thiết lập nào?
5. Theme Dark có làm thay đổi giao diện của đồng đội hoặc cấu hình repository không?
6. Vì sao bỏ watch không bảo đảm bạn sẽ ngừng nhận mọi thông báo liên quan đến tài khoản?

## 10. Checklist hoàn thành

- [ ] Tôi phân biệt được notification center, email notifications và trạng thái watch.
- [ ] Tôi biết cách bật/tắt thông báo trong ứng dụng và email ở Personal Bitbucket settings.
- [ ] Tôi đã kiểm tra email chính của Atlassian account.
- [ ] Tôi biết cách watch/unwatch repository và PR cụ thể.
- [ ] Tôi hiểu cách chọn phạm vi thông báo cho commits, PR, Pipelines và các đối tượng khác.
- [ ] Tôi biết cách lọc thông báo chưa đọc và đánh dấu đã đọc.
- [ ] Tôi đã chọn theme phù hợp và biết nơi thay đổi ngôn ngữ, keyboard shortcuts, console messages.
- [ ] Tôi biết cách kiểm tra spam/quarantine và cung cấp thông tin cần thiết khi báo lỗi thông báo.

Khi hoàn thành, bạn có thể theo dõi hoạt động của repository và PR theo trách nhiệm của mình. Cấu hình thông báo đúng giúp nhóm phản hồi code review, build và thay đổi mã kịp thời, đồng thời duy trì quy trình cộng tác rõ ràng khi áp dụng merge checks, Bitbucket Pipelines, webhook và runner.

## Tài liệu tham khảo chính thức

- [View your notifications — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/view-your-notifications/)
- [Manage email notifications for watched objects — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-email-notifications-for-watched-objects/)
- [Unwanted email notifications from an unwatched repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/unwanted-email-notifications-from-an-unwatched-repository/)
- [Email notifications not working in Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/email-notifications-not-working/)
- [Change your theme — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/change-your-theme/)
- [Access your personal settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/access-your-personal-settings/)
- [Manage Bitbucket and account settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-bitbucket-and-account-settings/)
