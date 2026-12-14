# Phân loại sự kiện push, pull request, tag, lịch chạy và kích hoạt thủ công

Trigger là điều kiện khiến pipeline bắt đầu chạy. Trong CI/CD, cùng một workflow có thể được kích hoạt bởi thay đổi mã nguồn, yêu cầu hợp nhất, tạo tag phát hành, lịch định kỳ hoặc thao tác của người vận hành. Mỗi loại sự kiện có nguồn gốc, ngữ cảnh, danh tính khởi tạo và mức độ tin cậy khác nhau. Nếu pipeline coi mọi lần chạy là tương đương, một sự kiện ít tin cậy có thể vô tình nhận quyền hoặc secret vốn chỉ dành cho quy trình phát hành.

Phân loại trigger giúp xác định chính xác vì sao pipeline chạy, mã nào sẽ được kiểm tra, quyền nào được cấp và bước nào được phép tiếp tục. Cần phân biệt ba khái niệm:

- **Sự kiện (event):** điều đã xảy ra, chẳng hạn một commit được đẩy lên nhánh hoặc một pull request được mở.
- **Trigger:** quy tắc chọn sự kiện nào sẽ khởi chạy workflow và trong ngữ cảnh nào.
- **Quyết định cấp quyền:** chính sách xác định job được đọc dữ liệu, dùng secret, publish artifact hoặc deploy đến môi trường nào.

Việc một workflow được kích hoạt thành công không có nghĩa sự kiện đó đáng tin cậy hoặc được phép phát hành. Pipeline cần đánh giá nguồn sự kiện, actor, repository, ref, commit, trạng thái review và điều kiện bảo vệ trước khi cấp quyền.

## 1. Phân loại năm loại trigger chính

| Loại trigger | Sự kiện điển hình | Mục đích thường gặp | Điểm cần kiểm soát |
|---|---|---|---|
| Push | Commit được đẩy lên branch hoặc tag | Chạy test, build, kiểm tra thay đổi sau khi cập nhật repository | Branch/ref, commit, người đẩy, force push, quyền của job |
| Pull request | Mở, cập nhật, đồng bộ hoặc thay đổi trạng thái yêu cầu hợp nhất | Kiểm tra mã trước khi merge | Repository nguồn, fork, head/base ref, quyền token, secret và trạng thái review |
| Tag | Tag được tạo hoặc đẩy lên repository | Xác định phiên bản, tạo release và artifact phát hành | Quyền tạo tag, quy tắc bảo vệ tag, commit đích, chữ ký và tính bất biến |
| Schedule | Đến thời điểm theo lịch | Quét định kỳ, cập nhật báo cáo, kiểm tra drift hoặc bảo trì | Quyền của job tự động, workflow trên nhánh mặc định, trùng lịch và độ tin cậy của đầu vào |
| Manual | Người vận hành chủ động yêu cầu chạy workflow | Chạy tác vụ bảo trì, phát hành có kiểm soát hoặc xử lý sự cố | Danh tính người chạy, quyền truy cập, ref được chọn, input và phê duyệt môi trường |

Một repository có thể dùng nhiều loại trigger cho các giai đoạn khác nhau. Ví dụ, push lên nhánh tính năng chỉ chạy kiểm tra; pull request chạy test và security scan; push lên nhánh chính sau khi merge tạo artifact ứng viên; tag được bảo vệ kích hoạt quy trình release; deploy production yêu cầu xác minh artifact và approval. Lịch chạy có thể thực hiện quét dependency hàng đêm, còn manual trigger hỗ trợ tác vụ vận hành có kiểm soát.

Không nên dùng tên trigger làm bằng chứng duy nhất về độ tin cậy. Một push lên nhánh chính có thể đến từ tài khoản bị chiếm; một tag có tên phiên bản hợp lệ có thể trỏ đến commit chưa được review; một lần chạy thủ công có thể được khởi tạo bởi người không có thẩm quyền phê duyệt production.

## 2. Mô hình ngữ cảnh của một sự kiện

Khi pipeline nhận sự kiện, cần xác định các trường ngữ cảnh ảnh hưởng đến quyết định bảo mật. Tên trường cụ thể tùy nền tảng, nhưng thường bao gồm:

| Trường ngữ cảnh | Ý nghĩa | Câu hỏi cần xác minh |
|---|---|---|
| Event type | Loại sự kiện kích hoạt | Push, pull request, tag, schedule hay manual? |
| Actor | Người dùng hoặc danh tính khởi tạo | Danh tính này có được phép thực hiện hành động không? |
| Repository | Kho mã nguồn liên quan | Đây có phải repository được phép chạy workflow không? |
| Source repository | Repository gửi thay đổi, đặc biệt với fork | Nguồn có nằm trong tổ chức và miền tin cậy không? |
| Base ref | Nhánh hoặc ref đích | Thay đổi sẽ được hợp nhất vào nhánh nào? |
| Head ref | Nhánh hoặc ref chứa thay đổi | Mã được kiểm tra đến từ đâu? |
| Commit SHA | Định danh nội dung cụ thể | Job có checkout đúng commit của sự kiện không? |
| Tag/ref | Tên ref được tạo hoặc cập nhật | Ref có được bảo vệ và trỏ đến commit hợp lệ không? |
| Workflow identity | Workflow và phiên bản định nghĩa được thực thi | Workflow có đến từ nhánh hoặc commit được tin cậy không? |
| Inputs | Tham số do người dùng hoặc sự kiện cung cấp | Dữ liệu đã được xác thực, giới hạn và mã hóa đúng cách chưa? |
| Environment | Môi trường đích của job | Có yêu cầu approval và danh tính riêng không? |

Cần lưu lại tối thiểu event type, actor, repository, ref, commit SHA, workflow run ID và môi trường liên quan để có thể truy ngược quyết định. Với pull request, cần lưu cả source repository, head SHA và base SHA. Với tag, cần ghi tên tag và commit mà tag trỏ tới. Với manual trigger, cần ghi người chạy và các input đã được chấp nhận.

Không dùng tên branch hoặc tag làm định danh nội dung. Tên ref có thể di chuyển theo thời gian; commit SHA hoặc digest mới là định danh cụ thể cần được liên kết với kết quả kiểm tra và artifact. Nếu job chạy lại sau khi ref đã thay đổi, phải xác định rõ pipeline đang kiểm tra commit nào.

## 3. Push: xử lý thay đổi được đẩy lên repository

Push xảy ra khi một hoặc nhiều commit được cập nhật lên branch hoặc tag. Đây là trigger phổ biến để chạy build và test sau khi repository thay đổi.

### 3.1 Phân biệt push lên branch và push lên tag

Push lên branch thường phục vụ kiểm tra liên tục. Push lên tag thường gắn với việc xác định phiên bản hoặc phát hành. Dù cùng có thể xuất hiện dưới dạng sự kiện push ở nền tảng, hai luồng có mục đích và quyền khác nhau.

- **Branch push:** chạy lint, unit test, SAST, secret scanning và các kiểm tra cần thiết. Push lên nhánh tính năng không nên tự động nhận secret phát hành hoặc quyền deploy production.
- **Protected branch push:** có thể kích hoạt build ứng viên sau khi thay đổi đã đáp ứng review và branch protection. Cần xác minh commit và trạng thái kiểm tra trước khi publish.
- **Tag push:** nên đi qua chính sách release riêng, kiểm tra tag, commit đích và quyền tạo tag trước khi cấp quyền publish.

Branch filter giúp giảm số lần chạy và giới hạn workflow theo ref. Tuy nhiên, filter không thay thế branch protection hoặc kiểm soát quyền. Một workflow chỉ chạy trên nhánh chính vẫn có thể không an toàn nếu bất kỳ ai có thể push trực tiếp vào nhánh đó hoặc sửa workflow.

### 3.2 Kiểm soát push

- Checkout commit SHA cụ thể của sự kiện và ghi lại SHA đó trong metadata build.
- Giới hạn nhánh được phép kích hoạt job publish hoặc deploy.
- Bảo vệ nhánh chính bằng review bắt buộc, kiểm tra trạng thái và giới hạn quyền push.
- Xem xét force push, xóa branch và các cập nhật ref bất thường; không phát hành khi ref đã bị xóa hoặc trạng thái không đáp ứng chính sách.
- Không cấp secret phát hành cho job kiểm tra branch không tin cậy.
- Dùng quyền token theo job và chỉ cho phép ghi tại bước thực sự cần.
- Tách build ứng viên khỏi publish chính thức; artifact cần có digest và provenance.

### 3.3 Ví dụ

Một push lên nhánh feature/payment-timeout chỉ chạy kiểm tra mã và test. Sau khi pull request được review và merge vào nhánh chính, push tương ứng có thể kích hoạt build từ commit trên nhánh được bảo vệ. Job build tạo artifact và kết quả kiểm tra. Job publish chỉ tiếp tục khi các gate đạt và danh tính publish có quyền ghi vào đúng registry.

Không được suy luận rằng mọi push lên nhánh chính đều đã được review chỉ từ tên nhánh. Hãy kiểm tra chính sách bảo vệ repository và audit của thao tác merge hoặc push.

## 4. Pull request: kiểm tra mã trước khi hợp nhất

Pull request là yêu cầu đưa thay đổi từ một head ref vào một base ref. Đây là điểm quan trọng để phát hiện lỗi và rủi ro trước khi mã đi vào nhánh được bảo vệ. Đồng thời, mã trong pull request phải được xem là đầu vào chưa tin cậy cho đến khi được review và chấp nhận.

Pull request có thể đến từ cùng repository hoặc từ fork. Với fork, người gửi thường không có quyền ghi vào repository đích, nhưng workflow của repository đích có thể thực thi script và dependency do họ cung cấp. Vì vậy, ranh giới tin cậy nằm ở mã được kiểm tra và các lệnh mà mã đó có thể kích hoạt.

### 4.1 Các giai đoạn của pull request

| Sự kiện hoặc trạng thái | Ý nghĩa | Kiểm tra phù hợp |
|---|---|---|
| Opened | Pull request được tạo | Kiểm tra cấu hình, test, scan mã và dependency |
| Synchronize/updated | Head commit thay đổi | Chạy lại các kiểm tra trên commit mới |
| Reopened | Pull request được mở lại | Xác minh trạng thái và chạy kiểm tra cần thiết |
| Ready for review | Tác giả yêu cầu review | Đảm bảo kiểm tra bắt buộc đã chạy |
| Review submitted | Có quyết định review | Kiểm tra số lượng và vai trò reviewer theo policy |
| Closed/merged | Pull request đóng hoặc được merge | Ghi nhận kết quả; chỉ luồng merge hợp lệ mới có thể mở giai đoạn phát hành |

Tên sự kiện và trạng thái có thể khác nhau giữa nền tảng. Cần ánh xạ sự kiện thực tế vào quy trình review của tổ chức.

### 4.2 Pull request từ fork

Với pull request từ fork, cần áp dụng các kiểm soát:

- Chỉ cấp quyền đọc cần thiết cho token của job.
- Không cấp secret repository, credential cloud, khóa ký hoặc token publish cho job chạy mã chưa tin cậy.
- Dùng runner tạm thời và cô lập, không chia sẻ workspace hoặc cache ghi được với job phát hành.
- Giới hạn network egress để giảm khả năng gửi dữ liệu ra ngoài.
- Xem script build, test, package manager hook và action như mã có thể thực thi.
- Không để job từ fork sửa trạng thái phát hành hoặc ghi artifact chính thức.
- Chỉ chuyển sang giai đoạn có quyền cao sau khi thay đổi được review và merge vào ref được bảo vệ.

Không nên cho rằng một pull request an toàn chỉ vì người gửi đã có tài khoản hoặc mã đến từ một repository công khai.

### 4.3 Cẩn trọng với trigger có ngữ cảnh quyền cao

Một số nền tảng cung cấp trigger chạy workflow trong ngữ cảnh repository đích, có thể có quyền và secret cao hơn workflow pull request thông thường. Ví dụ, trong GitHub Actions, pull_request_target chạy workflow theo ngữ cảnh của nhánh cơ sở. Nếu workflow checkout rồi thực thi mã từ pull request chưa tin cậy, mã đó có thể tiếp cận token hoặc secret có quyền cao.

Nếu cần dùng trigger loại này để gắn nhãn, phản hồi hoặc quản lý metadata, hãy giữ công việc trong phạm vi thao tác an toàn trên dữ liệu sự kiện. Không checkout và chạy script, package hook hoặc binary được cung cấp bởi pull request trong job có quyền của repository gốc. Nếu cần kiểm tra mã pull request, hãy dùng luồng pull_request với quyền hạn chế và môi trường cô lập.

### 4.4 Chọn commit và ref chính xác

Một pull request có ít nhất hai phía: base và head. Pipeline cần ghi lại source repository, head SHA và base SHA. Nền tảng có thể tạo merge ref tạm thời để kiểm tra kết quả hợp nhất; cần biết job đang kiểm tra head commit hay merge result.

Không checkout theo tên branch có thể thay đổi giữa lúc sự kiện được tạo và lúc job chạy. Dùng SHA cụ thể giúp kết quả test, scan và artifact liên kết với cùng một nội dung. Khi pull request được cập nhật, kết quả của commit cũ không được xem là bằng chứng cho commit mới.

## 5. Tag: xác định phiên bản và kích hoạt release

Tag thường được dùng để đánh dấu phiên bản như v2.4.0 hoặc một mốc phát hành. Một tag có thể kích hoạt build, đóng gói, ký artifact, publish vào registry và tạo release. Do tác động của luồng này cao, quyền tạo và thay đổi tag cần được bảo vệ.

### 5.1 Vì sao tag cần chính sách riêng?

Tên tag là một ref có thể được tạo, cập nhật hoặc xóa tùy quyền nền tảng. Nếu pipeline chỉ kiểm tra tên tag theo mẫu phiên bản rồi publish, một người có quyền tạo tag có thể trỏ tag đến commit chưa được review hoặc commit cũ có mã không an toàn.

Không coi tên tag là bằng chứng rằng commit đã được phê duyệt. Cần xác minh:

- Tag được tạo bởi danh tính có quyền phát hành.
- Tag thuộc mẫu tên được phép và không trùng hoặc thay thế phiên bản đã phát hành.
- Tag trỏ đến commit cụ thể đã được review và nằm trong lịch sử nhánh phát hành được bảo vệ.
- Commit và tag đáp ứng yêu cầu chữ ký nếu tổ chức áp dụng signed commits hoặc signed tags.
- Các security gate bắt buộc đã hoàn tất trên đúng commit.
- Artifact được định danh bằng digest và provenance liên kết với commit, tag, builder và workflow.

### 5.2 Bảo vệ tag

- Dùng ruleset hoặc tag protection tương đương để giới hạn ai được tạo, cập nhật hoặc xóa tag phát hành.
- Tách quyền tạo tag khỏi quyền quản trị repository khi nền tảng hỗ trợ.
- Cấm hoặc hạn chế force update và xóa tag phát hành đã được publish.
- Kiểm tra commit đích của tag trước khi build hoặc publish.
- Không cho phép tag bất kỳ kích hoạt job có quyền ký hoặc deploy production.
- Ghi audit về người tạo tag, thời điểm, commit đích và lần phát hành.
- Lưu artifact theo digest; không chỉ dựa vào tag hoặc tên package có thể bị di chuyển.

### 5.3 Quy trình release tham chiếu

1. Thay đổi được review và merge vào nhánh phát hành được bảo vệ.
2. Người có thẩm quyền tạo tag theo quy tắc phiên bản.
3. Trigger tag bắt đầu pipeline release.
4. Pipeline xác minh danh tính tạo tag, quy tắc bảo vệ, commit đích và gate.
5. Build từ commit được xác định, tạo SBOM và provenance.
6. Artifact được ký và publish bằng job có quyền giới hạn.
7. Release được ghi nhận với tag, commit SHA, digest và audit.
8. Bước deploy xác minh lại artifact và approval theo môi trường.

Nếu tag được tạo sai hoặc phát hiện vấn đề sau phát hành, cần có quy trình thu hồi hoặc đánh dấu release không hợp lệ. Không nên âm thầm di chuyển tag để thay đổi nội dung của phiên bản đã được phân phối.

## 6. Schedule: chạy workflow theo lịch

Schedule kích hoạt pipeline theo thời gian, thường dùng cho công việc định kỳ như quét dependency, kiểm tra secret, rà soát cấu hình, xác minh chứng thư, kiểm tra drift hoặc tạo báo cáo tuân thủ.

Khác với push và pull request, schedule có thể chạy khi không có thay đổi mã nguồn. Vì vậy, nó là một nguồn kích hoạt tự động cần được quản lý như một workload độc lập.

### 6.1 Đặc điểm và rủi ro

- Workflow định kỳ có thể chạy trên phiên bản workflow ở nhánh mặc định của repository, tùy nền tảng.
- Một thay đổi workflow trên nhánh mặc định có thể tác động đến tất cả lần chạy sau.
- Job chạy theo lịch có thể nhận secret và credential nếu cấu hình cấp quyền.
- Nhiều lần chạy có thể chồng lấn nếu tác vụ kéo dài hoặc lịch quá dày.
- Đầu vào bên ngoài như advisory, package metadata hoặc API có thể thay đổi giữa các lần chạy.
- Một job tự động có thể tiếp tục hoạt động sau khi người tạo hoặc chủ sở hữu chuyển nhóm.

### 6.2 Kiểm soát schedule

- Bảo vệ workflow định kỳ bằng review và quyền sửa hạn chế.
- Dùng danh tính riêng và quyền tối thiểu; chỉ cấp secret nếu tác vụ thực sự cần.
- Dùng OIDC hoặc credential ngắn hạn cho truy cập cloud và registry.
- Giới hạn concurrency để tránh hai lần chạy cùng tác vụ ghi đè dữ liệu hoặc triển khai đồng thời.
- Đặt timeout, retry và giới hạn tài nguyên phù hợp.
- Ghi lại commit SHA của workflow và đầu vào được xử lý.
- Pin phiên bản công cụ, action và dependency; không dùng nguồn hoặc tag di động không được kiểm soát.
- Có cảnh báo khi lịch chạy thất bại liên tiếp hoặc không chạy trong khoảng thời gian dự kiến.
- Rà soát lịch, chủ sở hữu và quyền khi tác vụ không còn cần thiết.

Lịch chạy nên được thiết kế để có thể chạy lại an toàn. Nếu job tạo báo cáo hoặc cập nhật metadata, cần xử lý idempotency. Nếu job có thể publish hoặc deploy, cần có điều kiện rõ ràng và phê duyệt tương ứng; thời điểm đến lịch không phải là phê duyệt.

### 6.3 Ví dụ

Một workflow chạy quét dependency vào mỗi sáng. Job dùng runner tạm thời, checkout commit của nhánh mặc định, lấy dependency từ registry được cho phép và tạo báo cáo. Job có quyền đọc repository và ghi kết quả vào hệ thống báo cáo. Nó không có quyền publish package hoặc deploy production. Nếu phát hiện dependency nghiêm trọng, workflow tạo cảnh báo hoặc ticket qua integration có quyền giới hạn.

## 7. Manual: kích hoạt theo yêu cầu của người vận hành

Manual trigger cho phép người có quyền yêu cầu workflow chạy khi cần. Đây có thể là thao tác bảo trì, chạy lại kiểm tra, tạo release hoặc triển khai có kiểm soát. Vì có người khởi tạo, manual trigger thường tạo cảm giác đáng tin hơn, nhưng danh tính người chạy và dữ liệu input vẫn phải được xác minh.

### 7.1 Xác minh người khởi tạo

- Xác định vai trò cần có để chạy workflow.
- Giới hạn quyền chạy workflow nhạy cảm cho nhóm phù hợp.
- Ghi nhận actor, thời điểm, repository, ref, workflow run ID và input.
- Với production, yêu cầu approval từ môi trường hoặc quy trình độc lập theo chính sách.
- Không coi việc người dùng bấm nút chạy là bằng chứng họ có quyền phê duyệt release.

### 7.2 Kiểm soát ref được chọn

Một số nền tảng cho phép người dùng chọn branch hoặc ref khi chạy workflow thủ công. Nếu workflow có thể chạy từ branch không được bảo vệ, định nghĩa workflow và mã được thực thi có thể khác với phiên bản đã review.

Với tác vụ nhạy cảm:

- Chỉ chấp nhận ref nằm trong allowlist, chẳng hạn nhánh phát hành được bảo vệ hoặc tag hợp lệ.
- Xác minh commit SHA và trạng thái review trước khi cấp quyền cao.
- Không cho phép người dùng nhập một tên ref tùy ý rồi tự động deploy production.
- Nếu cần thử nghiệm trên branch khác, chạy trong môi trường cô lập và không có quyền production.
- Ghi rõ ref và SHA đã được chấp nhận trong audit.

### 7.3 Xác thực input

Input của manual trigger là dữ liệu đầu vào, kể cả khi người chạy là nhân viên nội bộ. Cần:

- Định nghĩa kiểu dữ liệu, độ dài tối đa, giá trị mặc định và tập giá trị cho phép.
- Dùng allowlist cho môi trường, region, service hoặc action.
- Kiểm tra input ở phía workflow trước khi dùng trong shell, câu lệnh, đường dẫn hoặc truy vấn.
- Tránh nối trực tiếp chuỗi input vào lệnh shell; truyền dữ liệu qua biến đã được quote đúng hoặc dùng API có tham số.
- Không nhận secret trực tiếp qua input hiển thị hoặc được ghi vào lịch sử workflow.
- Không cho phép input tùy ý thay đổi permission, endpoint tin cậy hoặc chính sách bảo mật.
- Ghi input đã được chấp nhận vào audit, loại bỏ hoặc che dữ liệu nhạy cảm.

Ví dụ, nếu workflow cho phép chọn môi trường, tập giá trị nên giới hạn ở staging hoặc production. Chọn production cần đi qua approval và policy môi trường; không chỉ dựa vào input mà người dùng đã nhập.

## 8. So sánh mức tin cậy và quyền giữa các trigger

Bảng dưới đây là định hướng thiết kế. Quyền cụ thể còn phụ thuộc nền tảng, repository, cấu hình workflow và chính sách tổ chức.

| Trigger | Mức tin cậy đầu vào mặc định | Quyền mặc định nên hướng tới | Có thể publish/deploy? |
|---|---|---|---|
| Push lên branch tính năng | Thấp đến trung bình; mã có thể chưa review | Đọc source, chạy test, scan | Không |
| Push lên branch được bảo vệ | Cao hơn nếu branch protection được thực thi | Build và tạo artifact ứng viên với quyền giới hạn | Publish có điều kiện sau gate; deploy theo policy riêng |
| Pull request từ fork | Không tin cậy | Read-only, runner cô lập, không có secret phát hành | Không |
| Pull request nội bộ | Vẫn cần xem mã là chưa được chấp nhận cho đến khi review | Quyền kiểm tra tối thiểu | Không tự động chỉ vì cùng tổ chức |
| Tag phát hành được bảo vệ | Có thể được tin cậy sau khi xác minh actor, tag và commit | Job release riêng, quyền ký/publish giới hạn | Có, sau khi xác minh và gate |
| Schedule | Tin cậy theo workflow và đầu vào được kiểm soát; chạy tự động | Quyền theo tác vụ định kỳ | Chỉ nếu tác vụ và policy cho phép |
| Manual | Phụ thuộc actor, ref, input và approval | Quyền theo vai trò và môi trường | Có điều kiện, thường cần approval độc lập |

Một nguyên tắc hữu ích là phân tách **được phép chạy kiểm tra**, **được phép tạo artifact**, **được phép publish** và **được phép deploy** thành các quyết định riêng. Một trigger có thể được phép khởi chạy test nhưng không được quyền xuất bản artifact. Quyền cao chỉ nên được cấp tại job cần thiết sau khi các điều kiện tin cậy đã được xác minh.

## 9. Thiết kế bộ lọc branch, tag và loại sự kiện

Bộ lọc trigger giúp tránh chạy workflow không cần thiết và thu hẹp đường kích hoạt. Tuy nhiên, bộ lọc là điều kiện định tuyến, không phải ranh giới xác thực hoặc phân quyền.

Khi thiết kế bộ lọc, cần:

- Khai báo rõ branch hoặc tag nào kích hoạt workflow.
- Kiểm tra cách nền tảng diễn giải wildcard, pattern và thứ tự ưu tiên.
- Xác định hành vi khi một ref bị xóa hoặc force update.
- Không giả định branch filter đồng thời bảo vệ tag; nhiều nền tảng có cấu hình filter branch và tag riêng.
- Tránh pattern quá rộng như mọi tag hoặc mọi branch cho job có quyền phát hành.
- Kiểm tra trường hợp tên branch/tag có ký tự đặc biệt hoặc trùng với quy ước khác.
- Đảm bảo thay đổi bộ lọc workflow được review như thay đổi bảo mật.
- Có kiểm tra policy để phát hiện trigger mới làm mở rộng phạm vi chạy hoặc quyền.

Ví dụ minh họa cấu hình GitHub Actions:

~~~yaml
name: Verify changes

on:
  push:
    branches:
      - main
      - "release/**"
  pull_request:
    branches:
      - main

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout exact event revision
        uses: actions/checkout@<PINNED_COMMIT_SHA>
      - name: Run tests
        run: ./scripts/test.sh
~~~

Đây là cấu hình minh họa. Giá trị <PINNED_COMMIT_SHA> cần được thay bằng commit hash đầy đủ đã được tổ chức kiểm tra và phê duyệt. Cấu hình thực tế cần bổ sung phiên bản runner, kiểm soát dependency, timeout, cache và security gate theo dự án. Việc khai báo contents: read giới hạn token do nền tảng cấp theo permission này, nhưng không tự giới hạn các credential khác mà job có thể nhận.

## 10. Tránh cấp quyền theo nhầm ngữ cảnh sự kiện

Nhiều lỗi bảo mật xảy ra khi workflow chỉ kiểm tra tên event mà không kiểm tra ngữ cảnh. Ví dụ, điều kiện "chỉ chạy khi event là push" chưa đủ để chứng minh commit đến từ nhánh được bảo vệ. Điều kiện "chỉ chạy khi tag bắt đầu bằng v" chưa đủ để chứng minh tag do người có thẩm quyền tạo. Điều kiện "chỉ chạy khi manual" chưa đủ để chứng minh actor được phép deploy.

Trước khi cấp quyền, cần xác minh một tập điều kiện:

1. Event type đúng với tác vụ.
2. Repository và source repository nằm trong phạm vi được phép.
3. Actor có quyền thực hiện hành động hoặc chỉ khởi chạy phần kiểm tra ít quyền.
4. Ref và commit đáp ứng chính sách.
5. Workflow definition đến từ phiên bản được review.
6. Security gate bắt buộc đã đạt.
7. Credential chỉ được cấp cho job và thời điểm cần thiết.
8. Environment approval được đáp ứng nếu tác vụ có tác động cao.

Không đặt logic cấp quyền quan trọng chỉ trong một biểu thức điều kiện dễ bị thay đổi bởi cùng người có thể sửa workflow. Với các quyết định nhạy cảm, dùng branch protection, ruleset, environment protection hoặc policy ở lớp quản trị độc lập khi nền tảng hỗ trợ.

## 11. Ngăn chạy lặp, chạy đồng thời và phát lại sự kiện

Một trigger có thể được gửi nhiều lần, workflow có thể chạy lại thủ công hoặc hai sự kiện gần nhau có thể tạo các job đồng thời. Điều này ảnh hưởng cả tính sẵn sàng lẫn tính toàn vẹn.

Các kiểm soát:

- Dùng concurrency group theo repository, workflow, branch hoặc môi trường để tránh hai lần deploy đồng thời.
- Thiết kế job có tính idempotent khi có thể; chạy lại không được tạo release trùng hoặc ghi đè artifact khác.
- Dùng commit SHA và digest để xác định nội dung, không dựa vào tag hoặc branch có thể thay đổi.
- Kiểm tra delivery ID hoặc nonce nếu tích hợp webhook có hỗ trợ cơ chế chống phát lại.
- Đặt timeout, retry có giới hạn và backoff phù hợp.
- Không tự động retry thao tác không an toàn như xóa tài nguyên hoặc triển khai production nếu chưa xác minh trạng thái hiện tại.
- Ghi nhận lần chạy lại, actor và lý do để phục vụ kiểm toán.

Với release, cần ngăn một tag hoặc phiên bản đã publish bị phát hành lại với nội dung khác. Có thể dùng registry bất biến, quy tắc từ chối ghi đè hoặc quy trình phát hành yêu cầu version mới.

## 12. Liên kết trigger với security gate

Trigger xác định khi nào workflow bắt đầu; security gate xác định điều kiện để workflow tiếp tục. Hai cơ chế phải được thiết kế cùng nhau.

| Giai đoạn | Trigger thường dùng | Gate cần đáp ứng |
|---|---|---|
| Kiểm tra thay đổi | Pull request hoặc push branch | Review theo policy, test, SAST, secret scanning, kiểm tra workflow |
| Build ứng viên | Push vào nhánh được bảo vệ | Commit hợp lệ, dependency được xác minh, build thành công |
| Release | Tag được bảo vệ hoặc workflow phát hành có kiểm soát | Tag/commit hợp lệ, scan artifact, SBOM, provenance và chữ ký |
| Deploy staging | Artifact ứng viên đã publish | Digest và provenance hợp lệ, policy staging đạt |
| Deploy production | Release được phê duyệt hoặc manual trigger có kiểm soát | Xác minh signer/builder, approval độc lập, policy môi trường |
| Quét định kỳ | Schedule | Đầu vào và công cụ đáng tin, kết quả được lưu và cảnh báo được xử lý |
| Tác vụ bảo trì | Manual trigger | Actor hợp lệ, input allowlist, quyền tối thiểu và audit |

Một job không nên được phép bỏ qua gate chỉ vì trigger đến từ nhánh chính hoặc người dùng đã chọn production. Gate phải kiểm tra bằng chứng thực tế của artifact và kết quả kiểm tra. Nếu gate được bỏ qua theo ngoại lệ, cần người chịu trách nhiệm, lý do, phạm vi và thời hạn.

## 13. Ghi audit cho trigger và quyết định cấp quyền

Audit cần giúp điều tra được cả việc workflow chạy và lý do nó được phép thực hiện hành động. Các trường nên lưu gồm:

- Event type và thời điểm nhận sự kiện.
- Actor hoặc danh tính dịch vụ khởi tạo.
- Repository nguồn và repository đích.
- Base ref, head ref, tag hoặc branch.
- Commit SHA hoặc digest liên quan.
- Workflow file, revision và run ID.
- Input được chấp nhận, loại bỏ hoặc đã được chuẩn hóa.
- Permission hoặc danh tính workload được cấp cho từng job.
- Secret/credential được tham chiếu theo tên định danh, không ghi giá trị.
- Kết quả security gate, approval và policy.
- Artifact digest, provenance và chữ ký nếu có.
- Môi trường triển khai, người phê duyệt, kết quả và hành động rollback.

Log cần được bảo vệ khỏi sửa đổi bởi danh tính có quyền chạy workflow hoặc deploy. Đồng bộ thời gian và liên kết ID giữa hệ thống repository, CI/CD, registry và cloud giúp truy ngược một lần triển khai về trigger ban đầu.

Không ghi token, private key, webhook secret hoặc giá trị input nhạy cảm vào log. Nếu input có thể chứa dữ liệu bí mật, chỉ lưu metadata cần thiết hoặc giá trị đã được che theo chính sách.

## 14. Kiểm thử cấu hình trigger

Cấu hình trigger cần được kiểm thử khi tạo mới và mỗi khi thay đổi. Có thể xây dựng ma trận thử nghiệm:

| Trường hợp thử | Kết quả mong muốn |
|---|---|
| Push lên branch tính năng | Chạy kiểm tra, không có secret phát hành |
| Push lên branch được bảo vệ sau merge hợp lệ | Chạy build ứng viên và gate theo policy |
| Push lên branch không nằm trong allowlist | Không kích hoạt job nhạy cảm |
| Pull request từ fork | Chạy kiểm tra với quyền hạn chế và runner cô lập |
| Pull request cập nhật head SHA | Chạy lại kiểm tra cho commit mới |
| Pull request chưa được review | Không publish hoặc deploy |
| Trigger có ngữ cảnh quyền cao | Không thực thi mã pull request chưa tin cậy |
| Tag không được bảo vệ hoặc trỏ đến commit không hợp lệ | Từ chối release |
| Tag hợp lệ nhưng gate chưa đạt | Không publish artifact chính thức |
| Schedule chạy trùng | Concurrency và idempotency ngăn tác động không mong muốn |
| Manual trigger từ actor không đủ quyền | Từ chối hoặc chỉ cho phép tác vụ ít quyền |
| Manual input ngoài allowlist | Từ chối trước khi chạy thao tác nhạy cảm |
| Manual deploy production không có approval | Không triển khai |
| Workflow được chạy lại | Ghi audit và tránh phát hành trùng hoặc thay artifact |

Nên thử cả đường được phép và đường phải bị từ chối. Chỉ chứng minh rằng pipeline chạy thành công không đủ để xác minh bảo mật; cần chứng minh rằng sự kiện sai ngữ cảnh không nhận được quyền cao.

## 15. Quy trình thiết kế trigger an toàn

Có thể áp dụng trình tự sau cho mỗi workflow:

1. **Xác định mục đích:** workflow kiểm tra, build, release, deploy, quét định kỳ hay bảo trì?
2. **Chọn event phù hợp:** push, pull request, tag, schedule hoặc manual.
3. **Mô tả nguồn tin cậy:** ai có thể tạo sự kiện, repository/ref nào được phép và dữ liệu nào chưa tin cậy?
4. **Xác định quyền tối thiểu:** job cần đọc, ghi, secret, registry hay environment nào?
5. **Thiết kế bộ lọc:** branch, tag, event type và input allowlist.
6. **Tách job theo mức tin cậy:** kiểm tra mã không tin cậy tách khỏi publish và deploy.
7. **Đặt gate:** review, scan, provenance, signature, approval và policy môi trường.
8. **Bảo vệ chống lặp:** concurrency, idempotency, timeout và retry.
9. **Ghi audit:** actor, ref, SHA, workflow revision, quyền, gate và kết quả.
10. **Kiểm thử:** xác minh cả sự kiện hợp lệ lẫn sự kiện bị từ chối.
11. **Rà soát lại:** cập nhật khi thay đổi repository, quyền, workflow hoặc quy trình phát hành.

Luồng tham chiếu:

~~~mermaid
flowchart TD
    A["Nhận sự kiện"] --> B["Phân loại event và actor"]
    B --> C["Xác minh repository, ref, SHA và input"]
    C --> D{"Ngữ cảnh được phép?"}
    D -->|Không| E["Từ chối và ghi audit"]
    D -->|Có| F["Chạy job với quyền tối thiểu"]
    F --> G["Thực hiện security gate"]
    G --> H{"Gate đạt?"}
    H -->|Không| I["Dừng, báo cáo và ghi audit"]
    H -->|Có| J["Đánh giá quyền publish/deploy"]
    J --> K{"Cần approval?"}
    K -->|Có| L["Chờ phê duyệt môi trường"]
    K -->|Không| M["Tiếp tục theo policy"]
    L --> N["Thực hiện tác vụ được phép"]
    M --> N
    N --> O["Ghi artifact, digest và kết quả"]
~~~

Sơ đồ là mô hình tổng quát. Trong triển khai thực tế, kiểm tra ngữ cảnh và quyền nên được thực hiện ở cả cấp workflow và job; bước có tác động cao cần policy được bảo vệ độc lập nếu nền tảng hỗ trợ.

## 16. Những sai lầm thường gặp

- **Coi mọi trigger có mức tin cậy như nhau:** cấp secret hoặc quyền publish cho job chỉ cần chạy test.
- **Coi push lên nhánh chính là bằng chứng review:** bỏ qua branch protection và audit thao tác merge.
- **Chạy mã fork trong job có quyền cao:** cho phép script hoặc dependency không tin cậy tiếp cận credential.
- **Dùng trigger quyền cao để kiểm tra pull request:** checkout và thực thi head code trong ngữ cảnh có secret.
- **Tin tên tag:** không xác minh actor, commit đích, tag protection hoặc gate.
- **Cho schedule quyền quá rộng:** job định kỳ chạy tự động nhưng giữ credential quản trị lâu dài.
- **Coi manual là approval:** người khởi chạy có thể không phải người có thẩm quyền phê duyệt.
- **Không xác thực input:** đưa chuỗi do người dùng nhập vào shell, path hoặc API mà không kiểm tra.
- **Dùng ref di động:** kết quả kiểm tra và artifact không gắn với commit cụ thể.
- **Bỏ qua concurrency:** hai lần chạy có thể cùng publish hoặc deploy và ghi đè trạng thái.
- **Chỉ kiểm thử đường thành công:** không chứng minh sự kiện không hợp lệ bị từ chối.
- **Không ghi lại ngữ cảnh:** sau sự cố không thể xác định actor, ref, SHA hoặc lý do job được cấp quyền.

## 17. Tiêu chí hoàn thành một vòng phân loại trigger

Một workflow có thể được xem là có thiết kế trigger đủ rõ khi:

1. Loại sự kiện và mục đích của từng lần chạy được xác định.
2. Actor, repository, source repository, ref, commit và input được kiểm tra phù hợp.
3. Mức tin cậy của từng nguồn mã được mô tả.
4. Job xử lý mã chưa tin cậy không nhận secret hoặc quyền phát hành.
5. Tag và branch phát hành được bảo vệ và liên kết với commit đã xác minh.
6. Schedule có chủ sở hữu, quyền riêng, concurrency và cơ chế giám sát.
7. Manual trigger kiểm tra actor, ref, input và approval theo môi trường.
8. Security gate tách biệt với điều kiện khởi chạy.
9. Audit đủ để truy ngược từ trigger đến artifact và lần deploy.
10. Có kiểm thử cho cả trường hợp được phép và bị từ chối.

Nếu không thể xác minh nguồn sự kiện hoặc quyền hiệu lực, hãy ghi nhận khoảng trống và giữ job ở mức quyền thấp cho đến khi có bằng chứng. Không nâng quyền chỉ để khắc phục việc workflow thất bại khi chưa hiểu nguyên nhân.

## 18. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ thiết kế trigger và bảo vệ workflow:

- **GitHub Actions – Events that trigger workflows:** mô tả các loại sự kiện và cách cấu hình trigger.
- **GitHub Actions – Secure use reference:** hướng dẫn bảo vệ workflow, action, token và dữ liệu đầu vào.
- **GitHub Actions – Workflow syntax:** tham chiếu cấu hình event, branch/tag filter, schedule, workflow dispatch và permission.
- **GitHub Docs – About protected branches and rulesets:** cơ chế bảo vệ branch và tag.
- **OWASP CI/CD Security Cheat Sheet:** rủi ro và biện pháp bảo vệ pipeline CI/CD.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** thực hành bảo vệ quy trình phát triển và phát hành phần mềm.

Tên trường và hành vi cụ thể có thể thay đổi giữa các nền tảng CI/CD. Hãy đối chiếu tài liệu phiên bản hiện hành và kiểm thử cấu hình thực tế. Mục tiêu là bảo đảm mỗi trigger chỉ khởi chạy công việc phù hợp với nguồn sự kiện, chỉ nhận quyền cần thiết và để lại bằng chứng kiểm toán đầy đủ.
