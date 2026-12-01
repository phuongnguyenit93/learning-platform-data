# Thu hồi lịch hoặc token khi người sở hữu thay đổi

Bài học thuộc chương **Lịch chạy và kích hoạt** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Pipeline chạy theo lịch và pipeline được kích hoạt bằng token có thể phụ thuộc vào danh tính của người tạo. Khi người đó chuyển nhóm, đổi vai trò, rời dự án hoặc tài khoản bị khóa, pipeline có thể mất quyền truy cập tài nguyên hoặc ngừng chạy. Nếu không chuẩn bị bàn giao, các công việc định kỳ như quét bảo mật, đồng bộ dữ liệu, backup và triển khai có thể bị gián đoạn.

GitLab quản lý hai loại tài nguyên này theo cách khác nhau:

- **Pipeline Schedule** có chủ sở hữu và hỗ trợ chuyển quyền sở hữu bằng thao tác Take ownership. Pipeline định kỳ chạy với quyền của chủ sở hữu hiện tại.
- **Pipeline trigger token** gắn với danh tính người tạo token. Token mô phỏng quyền truy cập dự án của người đó; khi thay đổi người phụ trách, cần tạo token thay thế dưới danh tính mới, cập nhật hệ thống gọi và thu hồi token cũ.

Sau bài học, bạn có thể:

- Xác định chủ sở hữu và trạng thái của pipeline schedule và trigger token.
- Giải thích vì sao schedule có thể chuyển sang Inactive khi chủ sở hữu không còn quyền.
- Chuyển quyền sở hữu schedule bằng giao diện hoặc API.
- Tạm dừng, cập nhật hoặc xóa schedule khi công việc không còn cần chạy.
- Xoay vòng trigger token khi người tạo thay đổi hoặc tài khoản bị thu hồi.
- Kiểm tra CI/CD variables, inputs, protected refs và quyền deploy sau khi bàn giao.
- Lập quy trình offboarding để tránh lịch chạy mồ côi và credential không còn được quản lý.

## 1. Vì sao thay đổi người sở hữu ảnh hưởng đến pipeline?

GitLab không chỉ lưu cron expression hoặc một chuỗi token. Khi tạo pipeline, GitLab cần xác định danh tính có quyền thực hiện các hành động trong dự án.

Với pipeline schedule, người tạo trở thành schedule owner. Mỗi lần schedule chạy, pipeline sử dụng quyền của người sở hữu, bao gồm quyền truy cập tài nguyên dự án, protected environments và CI/CD job token theo mức quyền của người đó.

Với pipeline trigger token, token đại diện cho quyền dự án của người tạo token. Hệ thống bên ngoài có thể gửi yêu cầu kích hoạt pipeline, nhưng quyền mà pipeline nhận được phụ thuộc danh tính gắn với token.

Điều này có nghĩa là đổi người phụ trách công việc không tự động đổi danh tính thực thi của lịch hoặc token. Cần bàn giao quyền và credential rõ ràng trước khi thu hồi quyền của người cũ.

| Tài nguyên | Danh tính ảnh hưởng đến lần chạy | Cách bàn giao |
|---|---|---|
| Pipeline Schedule | Người sở hữu schedule | Take ownership để đổi owner; sau đó kiểm tra quyền và cấu hình lịch. |
| Pipeline trigger token | Người tạo token | Tạo token mới dưới người phụ trách mới, chuyển hệ thống gọi sang token mới rồi thu hồi token cũ. |
| CI/CD variable dùng chung | Quyền truy cập variable và ref/job được phép sử dụng | Rà soát phạm vi project/group, protected và masked; xoay vòng secret nếu cần. |
| Pipeline đã chạy | Danh tính và quyền tại thời điểm pipeline được tạo | Theo dõi hoặc hủy pipeline đang chạy theo quy trình xử lý sự cố; đổi owner/token không tự thay đổi pipeline đã tạo. |

## 2. Pipeline Schedule chạy bằng quyền của owner

Khi tạo schedule trong **Build → Pipeline schedules**, người tạo trở thành owner. Pipeline định kỳ sử dụng quyền của người này thay vì quyền của người đã sửa file YAML gần nhất hoặc người mở trang dự án.

Quyền của owner có thể ảnh hưởng đến:

- Khả năng tạo pipeline trên branch hoặc tag đích.
- Khả năng đọc repository và các project được include trong cấu hình.
- Khả năng truy cập protected environments.
- Quyền của CI_JOB_TOKEN khi job cần truy cập project hoặc API khác.
- Khả năng sử dụng tài nguyên và biến được bảo vệ theo chính sách dự án.

Một schedule có thể vẫn còn trong danh sách nhưng chuyển sang **Inactive** nếu owner bị khóa, bị xóa khỏi dự án hoặc không còn quyền tạo pipeline trên ref đích. Ví dụ, owner không còn quyền merge vào protected branch hoặc không còn quyền tạo protected tag.

### Kiểm tra owner và trạng thái

Mở **Build → Pipeline schedules** trong dự án. Kiểm tra các trường:

- **Description**: mục đích của lịch chạy và hệ thống phụ trách.
- **Owner**: tài khoản mà pipeline sẽ sử dụng quyền khi chạy định kỳ.
- **Target branch or tag**: ref đích của schedule.
- **Interval Pattern** và **Timezone**: tần suất và múi giờ.
- **Next run** và trạng thái Active/Inactive.
- **Inputs** và **Variables**: tham số hoặc cấu hình riêng của lịch.

Có thể xem danh sách bằng API:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules"
~~~

Để chỉ xem schedule đang active hoặc inactive, truyền tham số scope:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules?scope=inactive"
~~~

API trả về ID, mô tả, cron, timezone, ref, trạng thái, owner và thông tin lần chạy gần nhất. Với một schedule cụ thể, dùng:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules/$SCHEDULE_ID"
~~~

Thông tin inputs và variables trong response chỉ hiển thị cho người có vai trò Maintainer/Owner hoặc chính schedule owner. Không ghi response có thể chứa giá trị nhạy cảm vào log công khai.

## 3. Chuyển quyền sở hữu schedule bằng giao diện

Khi owner cũ không còn khả dụng và schedule trở thành Inactive, một thành viên có quyền phù hợp có thể nhận quyền sở hữu.

Điều kiện để Take ownership:

- Có vai trò **Maintainer** hoặc **Owner** trong dự án.
- Có quyền cần thiết trên branch/tag mà schedule nhắm tới.
- Có quyền truy cập các tài nguyên mà pipeline cần sau khi nhận ownership.

Thao tác:

1. Mở dự án và vào **Build → Pipeline schedules**.
2. Tìm schedule đang Inactive hoặc schedule cần bàn giao.
3. Chọn **Take ownership** ở dòng tương ứng.
4. Xác nhận **Take ownership** trong hộp thoại.
5. Kiểm tra Owner đã đổi sang tài khoản mới.
6. Kiểm tra schedule có hoạt động lại hay cần bật Active.
7. Rà soát ref, cron, timezone, inputs và variables trước lần chạy kế tiếp.

Sau khi nhận ownership, các lần chạy theo lịch sử dụng quyền của owner mới. Vì quyền thực thi đã thay đổi, schedule có thể cần được kiểm tra lại ngay cả khi cron và ref không đổi.

### Kiểm tra quyền với protected ref

Nếu schedule nhắm đến protected branch, owner mới cần quyền merge vào branch đó. Nếu schedule nhắm đến protected tag, owner mới cần được phép tạo protected tags theo chính sách dự án.

Nếu schedule gọi job deploy production, hãy xác nhận owner mới được phép triển khai vào protected environment. Việc Take ownership không tự cấp quyền deploy và không bỏ qua approval rules.

### API Take ownership

Có thể chuyển owner bằng Pipeline schedules API:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules/$SCHEDULE_ID/take_ownership"
~~~

Request không cần body. Token dùng để gọi API phải thuộc người dùng có quyền Maintainer hoặc Owner trong dự án. Response trả về schedule và owner mới; hãy kiểm tra trường owner thay vì chỉ dựa vào mã HTTP thành công.

## 4. Khi nào cần sửa, tạm dừng hoặc xóa schedule?

Không phải mọi thay đổi người phụ trách đều cần xóa rồi tạo lại schedule. Chọn hành động theo mục đích:

| Tình huống | Hành động phù hợp |
|---|---|
| Lịch vẫn cần chạy, owner cũ không còn khả dụng | Take ownership và xác minh quyền của owner mới. |
| Lịch vẫn cần chạy nhưng ref, cron hoặc timezone thay đổi | Chuyển quyền nếu cần, sau đó Edit schedule. |
| Cần dừng tạm thời trong khi điều tra | Đặt Active thành false; giữ lại cấu hình để khôi phục sau. |
| Công việc đã kết thúc hoặc lịch trùng lặp | Xóa schedule sau khi xác nhận không còn hệ thống phụ thuộc. |
| Owner cũ sắp rời dự án | Thực hiện bàn giao trước ngày offboarding; không đợi schedule chuyển Inactive. |

### Tạm dừng bằng giao diện

Trong **Build → Pipeline schedules**, mở Edit schedule, bỏ chọn Active rồi lưu. Schedule vẫn tồn tại nhưng không tạo pipeline theo cron cho đến khi được bật lại.

### Tạm dừng bằng API

~~~sh
curl --fail --silent --show-error \
  --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  --form "active=false" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules/$SCHEDULE_ID"
~~~

Muốn bật lại, gửi cùng endpoint với active=true sau khi đã xác minh owner và quyền:

~~~sh
curl --fail --silent --show-error \
  --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  --form "active=true" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules/$SCHEDULE_ID"
~~~

### Xóa schedule

Nếu lịch không còn cần thiết, xóa qua giao diện hoặc API:

~~~sh
curl --fail --silent --show-error \
  --request DELETE \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules/$SCHEDULE_ID"
~~~

Xóa schedule không xóa các pipeline đã được tạo trước đó. Nếu cần dừng một pipeline đang chạy, hãy kiểm tra pipeline riêng và hủy theo quy trình vận hành.

## 5. Trigger token gắn với người tạo

Pipeline trigger token được tạo trong **Settings → CI/CD → Pipeline trigger tokens**. Người tạo token cần vai trò Maintainer hoặc Owner trong dự án. Token mô phỏng quyền truy cập dự án của người tạo; pipeline được kích hoạt bằng token sử dụng danh tính owner của token, không phải danh tính của hệ thống bên ngoài gửi request.

Khi người tạo token:

- Rời dự án hoặc chuyển sang nhóm khác.
- Bị khóa hoặc tài khoản bị vô hiệu hóa.
- Bị hạ vai trò và không còn quyền cần thiết.
- Không còn chịu trách nhiệm cho tích hợp.
- Bị nghi ngờ lộ tài khoản hoặc credential.

cần rà soát token và pipeline đang phụ thuộc vào token đó.

Không có thao tác **Take ownership** tương đương cho pipeline trigger token. API quản lý token hỗ trợ liệt kê, tạo, cập nhật mô tả và xóa token; việc đổi người phụ trách được thực hiện bằng cách tạo token thay thế dưới danh tính mới, cập nhật bên gọi và thu hồi token cũ.

### Kiểm kê token trước khi bàn giao

Mở **Settings → CI/CD → Pipeline trigger tokens**. Với mỗi token, ghi nhận:

- ID và description.
- Người tạo/owner nếu được hiển thị.
- Hệ thống hoặc webhook đang lưu và sử dụng token.
- Project đích và ref mà hệ thống gọi.
- Thời điểm sử dụng gần nhất nếu có.
- Các inputs/variables mà bên gọi truyền vào.

Người khác chỉ nhìn thấy bốn ký tự đầu của token do thành viên khác tạo. Không cần và không nên sao chép giá trị token cũ để bàn giao; hãy tạo token mới và thay secret ở hệ thống gọi.

Có thể liệt kê trigger token bằng API:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/triggers"
~~~

Response có thể bao gồm ID, description, created_at, last_used, owner và token. Token đầy đủ chỉ hiển thị trong ngữ cảnh được phép, ví dụ với token do người gọi đã tạo. Tránh ghi toàn bộ response vào log vì có thể chứa secret.

## 6. Xoay vòng trigger token khi người phụ trách thay đổi

Quy trình thay thế token nên tránh khoảng thời gian mà cả hệ thống gọi lẫn GitLab đều không có credential hợp lệ.

Thực hiện theo thứ tự:

1. **Xác định token cũ:** ghi lại ID, description, owner và tất cả nơi đang sử dụng.
2. **Chọn owner mới:** người tạo token mới phải có vai trò Maintainer hoặc Owner trong dự án đích và có quyền cần thiết cho ref/job.
3. **Tạo token mới:** mở Settings → CI/CD → Pipeline trigger tokens, chọn Add new token và đặt description nhận diện hệ thống.
4. **Lưu token mới:** chuyển giá trị vào secret manager hoặc masked CI/CD variable của hệ thống gọi. Không commit token vào repository.
5. **Cập nhật bên gọi:** thay secret cũ bằng token mới; kiểm tra project ID, ref, inputs và variables.
6. **Kiểm thử có kiểm soát:** gửi một request tới ref thử nghiệm hoặc chạy pipeline kiểm tra được phê duyệt. Xác nhận pipeline được tạo bởi owner mới và job cần thiết chạy thành công.
7. **Thu hồi token cũ:** sau khi xác nhận hệ thống gọi đã chuyển hoàn toàn, revoke token cũ.
8. **Kiểm tra lại:** gọi API với token mới, xác nhận không còn request hợp lệ nào dùng token cũ và cập nhật tài liệu vận hành.

### Tạo token mới qua API

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  --form "description=release-orchestrator-2026" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/triggers"
~~~

API trả về giá trị token trong response tạo. Hãy chuyển giá trị đó vào secret manager ngay; không lưu response trong artifact, ticket hoặc log CI.

### Cập nhật mô tả hoặc thu hồi token qua API

Đổi description để thể hiện đúng hệ thống đang dùng:

~~~sh
curl --fail --silent --show-error \
  --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  --form "description=release-orchestrator-current" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/triggers/$TRIGGER_ID"
~~~

Thu hồi token cũ:

~~~sh
curl --fail --silent --show-error \
  --request DELETE \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/triggers/$TRIGGER_ID"
~~~

Sau khi revoke, token cũ không thể được thêm lại. Nếu hệ thống vẫn cần trigger pipeline, tạo token mới và cập nhật caller.

## 7. Lưu ý khi người dùng bị khóa hoặc rời tổ chức

Khi một tài khoản bị khóa hoặc bị loại khỏi dự án, những tài nguyên phụ thuộc vào danh tính đó có thể mất quyền:

- Schedule có thể chuyển sang Inactive nếu owner không còn khả năng tạo pipeline.
- Trigger token tiếp tục đại diện cho quyền của người tạo; các quyền truy cập cần thiết của pipeline có thể không còn đáp ứng.
- Các pipeline sử dụng protected branch, protected tag, protected environment hoặc project include có thể thất bại sau khi quyền owner thay đổi.
- Secret mà người đó biết hoặc quản lý có thể vẫn tồn tại trong hệ thống bên ngoài GitLab.

Không đợi đến khi pipeline thất bại mới bàn giao. Trong kế hoạch offboarding, cần lập danh sách schedule và trigger token của người sắp rời dự án, xác định owner mới và chuyển các tích hợp trước khi thu hồi membership hoặc khóa tài khoản.

### Nếu tài khoản bị nghi ngờ xâm nhập

Khi có dấu hiệu credential hoặc tài khoản bị lộ, ưu tiên ngăn truy cập trái phép:

1. Phối hợp với quản trị viên để khóa hoặc hạn chế tài khoản theo quy trình ứng phó sự cố.
2. Thu hồi trigger token có liên quan; không chờ hoàn thành quy trình chuyển giao thông thường nếu token có nguy cơ bị lạm dụng.
3. Rà soát schedule do tài khoản sở hữu và chuyển ownership cho Maintainer/Owner tin cậy.
4. Xoay vòng secrets mà tài khoản có thể truy cập, gồm project/group variables và credential của hệ thống ngoài.
5. Kiểm tra pipeline, job, deployment và API activity trong khoảng thời gian nghi vấn.
6. Tạo credential mới dưới danh tính được quản lý và thử nghiệm quyền tối thiểu cần thiết.

Việc thu hồi trigger token ngăn các request mới dùng token đó. Nó không tự hủy pipeline đã được tạo trước đó; kiểm tra và hủy pipeline đang chạy riêng nếu cần.

## 8. Rà soát inputs, variables và quyền sau khi bàn giao

Đổi owner không tự động làm mới mọi secret hoặc bảo đảm cấu hình schedule còn phù hợp. Sau khi nhận ownership hoặc xoay token, hãy kiểm tra:

| Thành phần | Câu hỏi cần xác minh |
|---|---|
| Target ref | Owner mới có quyền chạy branch/tag này không? |
| Protected branch/tag | Có quyền merge hoặc tạo protected tag theo chính sách không? |
| Protected environment | Owner mới có quyền deploy và đáp ứng approval rules không? |
| Schedule variables | Có giá trị nào chứa token, mật khẩu hoặc credential của owner cũ không? |
| Pipeline inputs | Giá trị input có hợp lệ và phù hợp với môi trường đích không? |
| CI/CD variables | Variable có protected/masked đúng cách và có phạm vi phù hợp không? |
| CI_JOB_TOKEN | Quyền và allowlist của job token có đủ cho các project mà job cần truy cập không? |
| Included configuration | Owner mới có quyền đọc các project được tham chiếu bằng include không? |
| Hệ thống gọi token | Secret mới đã được cập nhật ở tất cả caller, webhook và secret store chưa? |

Schedule có thể lưu variables riêng. Khi thay owner, các giá trị đó không nên được coi là đã tự động thay đổi theo người mới. Không dùng schedule-specific variables như kho lưu secret dài hạn; ưu tiên project/group CI/CD variables có masking/protection hoặc external secret provider. Nếu variable chứa secret cá nhân hoặc credential không còn được phép sử dụng, thay giá trị bằng secret được quản lý cho tích hợp. Với tham số cấu hình không nhạy cảm, cân nhắc dùng pipeline inputs có kiểu thay cho variables.

## 9. Kiểm tra lần chạy sau khi chuyển quyền

Không chỉ xác nhận nút Take ownership hoặc API trả thành công. Cần xác nhận pipeline định kỳ tiếp theo thực sự chạy với quyền mới.

Quy trình kiểm tra:

1. Đọc lại schedule và xác nhận trường owner là người mới.
2. Xác nhận schedule Active và next_run_at hợp lý.
3. Kiểm tra ref, cron, timezone, inputs và variables.
4. Xác nhận owner mới có quyền với protected ref và environment.
5. Nếu cần thử ngay, dùng Run scheduled pipeline và lưu ý lần chạy thủ công sử dụng quyền của người nhấn Run, không phải quyền owner của schedule.
6. Theo dõi lần chạy theo lịch kế tiếp để xác nhận pipeline dùng đúng danh tính owner.
7. Kiểm tra pipeline source là scheduled và xem log của các job truy cập tài nguyên được bảo vệ.

Với trigger token mới, gọi API từ hệ thống tích hợp hoặc một job kiểm thử được kiểm soát. Xác nhận pipeline được tạo trên đúng ref, rules chọn đúng job và các tài nguyên protected hoạt động theo quyền owner mới.

## 10. Ví dụ quy trình bàn giao trước ngày offboarding

Giả sử một Maintainer tên An đang sở hữu schedule quét dependency hàng đêm và tạo trigger token cho dịch vụ phát hành. An sẽ rời dự án vào cuối tuần; Bình là Maintainer nhận bàn giao.

| Thời điểm | Schedule quét dependency | Trigger token của dịch vụ phát hành |
|---|---|---|
| Trước bàn giao | Bình kiểm tra cron, ref, timezone, inputs, variables và quyền truy cập dependency registry. | Bình kiểm kê token ID, description, caller, ref, secret store và lần dùng gần nhất. |
| Chuẩn bị | Bình dùng Take ownership nếu khả dụng; nếu cần, xác minh quyền trên protected branch. | Bình tạo token mới dưới tài khoản của mình hoặc danh tính automation được tổ chức quản lý. |
| Chuyển đổi | Xác nhận owner mới và Active; chạy thử có kiểm soát. | Cập nhật secret ở dịch vụ phát hành và gửi một request thử. |
| Sau kiểm thử | Theo dõi lần schedule chạy theo cron tiếp theo. | Xác nhận caller không còn dùng token cũ; revoke token cũ. |
| Hoàn tất | Ghi owner mới và người chịu trách nhiệm vận hành. | Cập nhật mô tả, nơi lưu secret, người chịu trách nhiệm và quy trình rotate tiếp theo. |

Nếu không thể chuyển ownership schedule trước khi An rời dự án, Maintainer/Owner còn lại có thể Take ownership khi schedule trở thành Inactive. Nếu công việc không còn cần thiết, tạm dừng hoặc xóa schedule sau khi xác nhận không có hệ thống nào phụ thuộc.

## 11. Chẩn đoán sự cố sau khi owner thay đổi

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Schedule chuyển sang Inactive | Owner bị khóa, bị xóa khỏi project hoặc mất quyền trên ref. | Maintainer/Owner Take ownership, kiểm tra protected ref và bật Active nếu cần. |
| Nút Edit schedule không khả dụng | Người thao tác không phải owner hoặc không đủ role. | Owner hiện tại chỉnh sửa hoặc Maintainer/Owner nhận ownership trước. |
| Take ownership thành công nhưng job deploy thất bại | Owner mới không được phép deploy vào protected environment. | Cấp quyền theo chính sách hoặc chọn owner phù hợp; kiểm tra approval rules. |
| Schedule chạy trên branch nhưng không chạy tag | Owner mới không có quyền tạo protected tag hoặc ref cấu hình sai. | Kiểm tra tag protection và trường ref. |
| Trigger API trả 401 | Token cũ bị revoke, secret caller sai hoặc chưa cập nhật token mới. | Cập nhật secret store, kiểm tra token của đúng project và thử lại. |
| Trigger API trả 404 | Project ID/path hoặc trigger ID không đúng, token đã bị xóa. | Kiểm tra project đích và ID; tạo token mới nếu cần. |
| Pipeline được tạo nhưng thiếu job | rules/workflow hoặc quyền truy cập include thay đổi theo owner. | Kiểm tra CI_PIPELINE_SOURCE, workflow:rules, project include và quyền đọc. |
| Pipeline không truy cập được CI/CD variable | Variable được protected hoặc giới hạn environment/ref; owner mới không đủ quyền. | Kiểm tra phạm vi variable và quyền của ref; không hạ bảo vệ chỉ để làm pipeline chạy. |
| Pipeline chạy nhưng dùng credential cũ | Schedule variables hoặc secret store chưa được xoay vòng. | Thay credential, kiểm tra caller và rà soát nơi lưu secret. |
| Token mới hoạt động nhưng token cũ vẫn được gọi | Có caller hoặc webhook chưa cập nhật. | Tìm caller còn sót, cập nhật secret và revoke token cũ sau khi xác nhận. |

Khi debug, phân biệt lỗi tạo pipeline với lỗi trong job. Một schedule có thể được kích hoạt thành công nhưng job vẫn thất bại do quyền đọc repository, protected environment hoặc secret đã thay đổi.

## 12. Quy trình chuẩn cho quản lý vòng đời

### Bàn giao schedule

1. Kiểm kê schedule và owner hiện tại.
2. Xác định schedule còn cần thiết hay có thể xóa.
3. Chọn owner mới có vai trò Maintainer/Owner và quyền trên ref/environment.
4. Take ownership khi owner cũ không còn khả dụng hoặc lịch đã Inactive.
5. Nếu không thể chuyển quyền trong giai đoạn bàn giao, chuẩn bị schedule thay thế và xác minh cron, ref, timezone, inputs, variables trước khi vô hiệu hóa lịch cũ.
6. Chạy thử, theo dõi lần chạy định kỳ và cập nhật tài liệu.

### Bàn giao trigger token

1. Liệt kê token theo project và mô tả.
2. Xác định owner, caller, quyền và mức độ nhạy cảm của pipeline được trigger.
3. Tạo token mới dưới owner mới.
4. Lưu token mới trong secret manager hoặc masked/protected variable.
5. Cập nhật mọi caller và thử request.
6. Revoke token cũ sau khi xác nhận caller đã chuyển.
7. Rà soát log, pipeline và secret liên quan; cập nhật người chịu trách nhiệm.

### Kết thúc lịch hoặc tích hợp

- Tạm dừng schedule trước nếu cần thời gian xác minh phụ thuộc.
- Xóa schedule khi công việc định kỳ đã kết thúc và không có consumer.
- Revoke trigger token khi tích hợp không còn sử dụng.
- Xoay vòng secrets có thể đã được owner cũ truy cập.
- Giữ lại thông tin kiểm kê không nhạy cảm: ID, mô tả, owner, ref, cron, caller và ngày bàn giao.

## 13. Tự kiểm tra

**Tình huống 1:** Một schedule chuyển sang Inactive ngay sau khi owner bị xóa khỏi dự án. Maintainer mới cần làm gì?

Đáp án: kiểm tra ref và quyền cần thiết, chọn Take ownership, xác nhận owner mới, sau đó kiểm tra Active, cron, inputs và variables. Pipeline định kỳ tiếp theo sẽ chạy bằng quyền của owner mới.

**Tình huống 2:** Một Maintainer nhận ownership schedule nhưng job deploy production thất bại vì protected environment từ chối. Vì sao?

Đáp án: Take ownership đổi danh tính thực thi, không tự cấp quyền deploy. Cần kiểm tra quyền được phép deploy vào protected environment và approval rules.

**Tình huống 3:** Một trigger token do An tạo đang được hệ thống phát hành sử dụng. An rời công ty. Có thể chuyển token đó sang Bình bằng API Take ownership không?

Đáp án: không. Pipeline trigger token không có thao tác Take ownership tương tự schedule. Bình tạo token mới, cập nhật secret ở hệ thống phát hành, kiểm thử rồi revoke token cũ.

**Tình huống 4:** Sau khi Take ownership, schedule chạy thủ công thành công nhưng lần chạy theo cron vẫn thất bại. Điều gì cần kiểm tra?

Đáp án: lần chạy thủ công sử dụng quyền của người nhấn Run. Cần kiểm tra quyền của schedule owner, trạng thái Active, ref được bảo vệ và theo dõi lần chạy định kỳ thực tế.

**Tình huống 5:** Một schedule chứa biến API_KEY do owner cũ quản lý. Có cần thay biến khi đổi owner không?

Đáp án: cần xác minh nguồn gốc và quyền của credential. Nếu đó là secret cá nhân hoặc người cũ có thể tiếp tục sử dụng, hãy xoay vòng và cập nhật giá trị do hệ thống/nhóm quản lý; đổi owner không tự xoay secret.

**Tình huống 6:** Hệ thống bên ngoài đã dùng token mới thành công. Khi nào nên revoke token cũ?

Đáp án: sau khi xác nhận tất cả caller, webhook và secret store đã dùng token mới, đồng thời pipeline thử nghiệm chạy đúng. Nếu token cũ bị lộ hoặc tài khoản bị xâm nhập, thu hồi ngay và xử lý các pipeline đang chạy riêng.

Schedule và trigger token đều gắn hoạt động CI/CD với danh tính có quyền trong GitLab. Schedule có thể được chuyển owner; trigger token cần được thay thế và thu hồi theo quy trình xoay vòng. Khi bàn giao trước khi người phụ trách rời dự án, kiểm tra protected refs, environments, variables và caller, các pipeline định kỳ và tích hợp bên ngoài sẽ tiếp tục hoạt động với quyền được quản lý rõ ràng.

## Tài liệu tham khảo

- [GitLab: Scheduled pipelines](https://docs.gitlab.com/ci/pipelines/schedules/)
- [GitLab Pipeline schedules API](https://docs.gitlab.com/api/pipeline_schedules/)
- [GitLab: Trigger pipelines with the API](https://docs.gitlab.com/ci/triggers/)
- [GitLab Pipeline trigger tokens API](https://docs.gitlab.com/api/pipeline_triggers/)
- [GitLab CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
- [GitLab Security incident response](https://docs.gitlab.com/security/responding_to_security_incidents/)
