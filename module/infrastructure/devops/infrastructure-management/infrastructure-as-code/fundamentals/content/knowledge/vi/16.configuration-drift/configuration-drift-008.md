# Theo dõi sai lệch định kỳ và giảm cảnh báo lặp không có ý nghĩa

Hạ tầng được quản lý bằng Infrastructure as Code (IaC) vẫn có thể thay đổi ngoài mã. Một kỹ sư có thể sửa security group trên cloud console, autoscaler có thể điều chỉnh số lượng máy, một dịch vụ nền tảng có thể thêm nhãn hoặc một pipeline khác có thể cập nhật cấu hình. Nếu những thay đổi này không được phản ánh vào nguồn cấu hình có thẩm quyền, trạng thái thực tế có thể lệch khỏi trạng thái mong muốn.

**Theo dõi configuration drift định kỳ là việc chạy kiểm tra có lịch để so sánh mã IaC, state và hạ tầng thực tế, ghi nhận những khác biệt cần điều tra, rồi gửi cảnh báo theo mức độ tác động.** Một hệ thống theo dõi tốt phải phân biệt thay đổi ngoài dự kiến với thay đổi đã được chấp thuận, gom các cảnh báo cùng nguyên nhân và hạn chế gửi lại một thông báo giống nhau ở mỗi lần quét.

Trong module DEVOPS_IAC_FUNDAMENTALS, mục tiêu là mô tả trạng thái hạ tầng mong muốn, quản lý state và sai lệch cấu hình để môi trường có thể tái tạo. Việc theo dõi drift định kỳ giúp nhóm biết khi nào hạ tầng đã rời khỏi định nghĩa trong mã. Chất lượng của quy trình phụ thuộc vào tính nhất quán của mã và đầu vào, khả năng đọc trạng thái của provider, quyền của runner và cách xử lý cảnh báo sau khi phát hiện.

## Configuration drift và lý do cần theo dõi định kỳ

Configuration drift là sự khác biệt giữa trạng thái hạ tầng thực tế và trạng thái được mô tả hoặc quản lý trong mã IaC. Drift có thể xuất hiện do:

- Thao tác thủ công qua console, CLI hoặc API.
- Một pipeline hoặc công cụ tự động hóa khác thay đổi cùng tài nguyên.
- Autoscaler, controller hoặc dịch vụ được quản lý điều chỉnh thuộc tính trong thời gian chạy.
- Thay đổi khẩn cấp để khôi phục dịch vụ nhưng chưa được cập nhật vào Git.
- Provider hoặc API trả về giá trị khác sau khi dịch vụ chuẩn hóa cấu hình.
- Tài nguyên được tạo ngoài IaC hoặc bị sửa sau khi được import vào state.

Không phải mọi khác biệt đều là sự cố. Một số thay đổi là hành vi được thiết kế, chẳng hạn autoscaler tăng số node theo tải. Một số khác là thay đổi đã được phê duyệt nhưng chưa cập nhật vào mã. Ngược lại, một thay đổi nhỏ như mở cổng quản trị ra Internet có thể tạo rủi ro lớn dù chỉ ảnh hưởng một thuộc tính.

Theo dõi định kỳ giúp:

- Phát hiện thay đổi ngoài quy trình trước khi chúng tồn tại quá lâu.
- Xác định tài nguyên, môi trường và thuộc tính bị ảnh hưởng.
- Phân biệt thay đổi dự kiến với thay đổi cần điều tra.
- Cập nhật mã hoặc khôi phục trạng thái chuẩn một cách có kiểm soát.
- Đo thời gian tồn tại của drift và đánh giá hiệu quả của quy trình IaC.
- Tìm ra những nhóm tài nguyên thường xuyên bị sửa thủ công hoặc có quyền sở hữu chưa rõ ràng.

Một lần plan không có thay đổi không chứng minh toàn bộ hệ thống không drift. Công cụ chỉ có thể kiểm tra tài nguyên nằm trong phạm vi state và những thuộc tính mà provider/API đọc được. Những hệ thống không được IaC quản lý cần cơ chế kiểm kê hoặc giám sát riêng.

## Ba nguồn dữ liệu cần đối chiếu

Khi tìm drift, cần hiểu rõ ba nguồn dữ liệu mà công cụ IaC sử dụng:

| Nguồn | Nội dung | Câu hỏi cần trả lời |
|---|---|---|
| Mã IaC và đầu vào | Trạng thái mong muốn, biến, phiên bản module/provider | Phiên bản cấu hình nào là nguồn sự thật cho môi trường này? |
| State | Ánh xạ địa chỉ resource với tài nguyên được quản lý và các thuộc tính đã ghi nhận | State đang nằm ở backend nào, có mới và nhất quán không? |
| Hạ tầng thực tế | Thuộc tính provider/API đọc được từ nền tảng | Có thay đổi nào xảy ra ngoài mã hoặc ngoài lần apply gần nhất? |

Terraform có thể làm mới thông tin từ provider trong lúc lập plan, sau đó so sánh trạng thái thực tế với cấu hình. Vì vậy, một plan định kỳ có thể phát hiện khác biệt ngay cả khi không có commit mới. Tuy nhiên, nếu pipeline lấy nhầm branch, biến hoặc phiên bản module, kết quả có thể phản ánh thay đổi mã chưa triển khai thay vì drift ngoài luồng.

Để cô lập drift, nên chạy kiểm tra từ đúng commit đã triển khai gần nhất và cùng bộ biến, workspace, backend, account, project và region. Nếu mã nguồn đã thay đổi nhưng chưa apply, đó là thay đổi mong muốn đang chờ triển khai; cần phân biệt nó với thay đổi trực tiếp trên hạ tầng.

## Dùng Terraform plan để phát hiện drift

Có hai cách kiểm tra liên quan nhưng phục vụ mục đích khác nhau: plan thông thường và refresh-only plan.

### Plan thông thường

```bash
terraform init -lockfile=readonly
terraform plan -detailed-exitcode -no-color
```

Plan thông thường làm mới trạng thái từ provider theo mặc định, rồi so sánh kết quả với cấu hình mong muốn. Đầu ra có thể đề xuất tạo, cập nhật, thay thế hoặc xóa tài nguyên. Nếu mã IaC phản ánh phiên bản đã triển khai, các hành động bất ngờ có thể là dấu hiệu drift cần điều tra.

Tuy nhiên, plan thông thường cũng có thể hiển thị thay đổi do mã hoặc biến đã thay đổi sau lần apply gần nhất. Để dùng nó như một phép kiểm tra drift, cần cố định commit và đầu vào theo lần triển khai, hoặc phân loại rõ thay đổi mã đang chờ apply.

### Refresh-only plan

```bash
terraform plan -refresh-only -detailed-exitcode -no-color
```

Refresh-only plan tập trung vào những khác biệt giữa state và đối tượng thực tế mà provider đọc được. Nó trình bày những thay đổi sẽ được ghi nhận vào state và output nếu kế hoạch được áp dụng. Chế độ này không lập kế hoạch sửa hạ tầng thực tế để đưa nó về cấu hình mong muốn.

Điều đó hữu ích khi nhóm muốn nhận biết thay đổi ngoài luồng hoặc xem xét việc chấp nhận một thay đổi đã được phê duyệt. Nếu apply refresh-only, Terraform cập nhật state theo giá trị thực tế được đọc. Sau đó, một plan thông thường vẫn có thể đề xuất đưa hạ tầng về mã nếu giá trị mới không được phản ánh trong cấu hình.

Không nên tự động apply refresh-only chỉ để làm cảnh báo biến mất. Trước tiên cần xác định thay đổi có được chấp thuận hay không và quyết định cập nhật mã hoặc khôi phục hạ tầng.

### Hiểu mã thoát khi dùng `-detailed-exitcode`

Với Terraform, `-detailed-exitcode` giúp pipeline phân biệt trạng thái của plan:

| Mã thoát | Ý nghĩa | Hành động theo dõi |
|---|---|---|
| `0` | Plan thành công và không có thay đổi được đề xuất | Ghi nhận lần quét sạch |
| `1` | Có lỗi khi chạy plan | Tạo cảnh báo lỗi kiểm tra; không phân loại thành drift |
| `2` | Plan thành công và có thay đổi được đề xuất | Phân tích nội dung plan, phân loại drift hoặc thay đổi đang chờ apply |

Pipeline cần xử lý mã thoát `2` như một kết quả có thay đổi, không phải lỗi lệnh. Nếu dùng shell có chế độ dừng khi gặp mã khác 0, cần xử lý rõ mã thoát trước khi kết thúc job.

Ví dụ Bash:

```bash
set +e
terraform plan -refresh-only -detailed-exitcode -no-color
plan_rc=$?
set -e

case "$plan_rc" in
  0)
    echo "No remote changes detected"
    ;;
  1)
    echo "Terraform plan failed"
    exit 1
    ;;
  2)
    echo "Remote changes detected; classify and notify"
    ;;
  *)
    echo "Unexpected Terraform exit code: $plan_rc"
    exit 1
    ;;
esac
```

Đây là ví dụ xử lý mã thoát. Trong pipeline thực tế, nên chuyển kết quả qua bước phân tích và cảnh báo có cấu trúc thay vì chỉ in thông điệp ra log. Không nên đưa toàn bộ plan có thể chứa dữ liệu nhạy cảm vào log công khai.

## Thiết kế lịch quét drift

Không có một tần suất duy nhất phù hợp cho mọi loại tài nguyên. Lịch quét cần cân bằng giữa thời gian phát hiện, chi phí API, thời gian chạy, khả năng locking state và mức độ quan trọng của tài nguyên.

Một cách phân nhóm tham khảo:

| Nhóm tài nguyên | Tần suất tham khảo | Lý do |
|---|---|---|
| IAM, security group, firewall, public endpoint và cấu hình mã hóa | Nhiều lần trong ngày hoặc kết hợp event-driven | Thay đổi có thể ảnh hưởng trực tiếp tới bảo mật |
| Mạng lõi, route, DNS, load balancer và kết nối liên vùng | Hàng ngày hoặc thường xuyên hơn theo mức độ quan trọng | Drift có thể gây mất kết nối hoặc định tuyến sai |
| Database, storage, backup và retention policy | Hàng ngày hoặc theo yêu cầu kiểm soát dữ liệu | Thay đổi có thể ảnh hưởng tính toàn vẹn và khả năng phục hồi |
| Compute, node pool và tài nguyên ứng dụng ổn định | Hàng ngày hoặc vài lần mỗi tuần | Cần phát hiện thay đổi nhưng có thể có biến động vận hành được kiểm soát |
| Tài nguyên thử nghiệm ngắn hạn | Theo vòng đời hoặc khi có thay đổi quan trọng | Quét quá dày có thể tạo tải và cảnh báo ít giá trị |

Các khoảng thời gian trên chỉ là điểm bắt đầu để thiết kế. Nhóm cần điều chỉnh dựa trên yêu cầu phát hiện, giới hạn API, thời gian chạy và lịch thay đổi thực tế. Tài nguyên có rủi ro cao có thể cần kiểm tra theo sự kiện bên cạnh lịch quét.

### Lên lịch mà không tạo xung đột

Job drift nên được điều phối theo backend, state hoặc workspace. Không chạy nhiều lần plan đồng thời trên cùng state nếu điều đó tạo tranh chấp lock hoặc đọc trạng thái không nhất quán với lần apply đang diễn ra.

Các biện pháp:

- Dùng concurrency group hoặc distributed lock theo state key.
- Tránh chạy drift scan trong lúc pipeline apply cùng state đang hoạt động.
- Đặt timeout hợp lý và ghi nhận job bị timeout là lỗi kiểm tra, không phải drift.
- Dùng jitter hoặc chia lịch để tránh hàng loạt workspace gọi API cùng thời điểm.
- Xác định retry có giới hạn cho lỗi mạng hoặc API tạm thời.
- Lưu commit, thời gian, backend, workspace, account và region của từng lần quét.

State backend có thể cần quyền đọc, ghi metadata khóa và giải phóng khóa ngay cả khi job chỉ lập plan. Danh tính của job nên có quyền đọc tài nguyên từ provider ở mức cần thiết và quyền backend tối thiểu để thực hiện quy trình plan. Không cấp quyền apply tài nguyên nếu job chỉ dùng để phát hiện drift.

## Chuẩn hóa đầu vào để tránh cảnh báo giả

Một lần quét chỉ có ý nghĩa khi sử dụng đúng bộ đầu vào. Nếu biến, provider, module hoặc danh tính thay đổi giữa các lần chạy, kết quả có thể khác dù hạ tầng không bị sửa trực tiếp.

Trước khi lập plan, cần cố định hoặc ghi nhận:

- Commit hoặc revision IaC đang được xem là phiên bản đã triển khai.
- Phiên bản Terraform/OpenTofu CLI và lock file provider.
- Phiên bản module, nguồn module và revision Git.
- Tệp biến hoặc biến môi trường được dùng cho workspace.
- Backend, state key, workspace, account/project, region và provider alias.
- Danh tính thực thi và quyền đọc API.
- Cấu hình mạng, proxy, CA và endpoint API.

Không dùng image `latest`, module từ nhánh Git thay đổi liên tục hoặc provider không có constraint trong một job cần kết quả ổn định. Nếu một lần quét dùng bộ đầu vào khác lần apply, plan có thể đề xuất thay đổi do khác biệt cấu hình chứ không phải do drift.

## Phân loại kết quả trước khi gửi cảnh báo

Không nên gửi một thông báo giống nhau cho mọi plan có thay đổi. Cần phân loại nguyên nhân và mức độ tác động trước khi chọn kênh cảnh báo.

Một mô hình phân loại tham khảo:

| Loại kết quả | Dấu hiệu | Xử lý |
|---|---|---|
| Drift ngoài dự kiến | Tài nguyên thực tế khác mã đã triển khai, không có change record tương ứng | Mở cảnh báo cho chủ sở hữu và điều tra |
| Thay đổi đã được phê duyệt | Có ticket, change window hoặc thao tác khẩn cấp hợp lệ | Liên kết bằng chứng; cập nhật mã hoặc state theo quy trình |
| Thay đổi mong muốn đang chờ apply | Commit hoặc biến mới chưa được triển khai | Chuyển sang trạng thái pending deployment, không báo drift ngoài luồng |
| Thay đổi do controller | Autoscaler, Kubernetes controller hoặc dịch vụ quản lý tự điều chỉnh | Xác nhận thuộc tính và quyền sở hữu; theo dõi giới hạn an toàn |
| Khác biệt do provider/API | Giá trị được chuẩn hóa, computed field hoặc dữ liệu chưa nhất quán | Kiểm tra provider, schema và lần đọc tiếp theo |
| Lỗi kiểm tra | API timeout, credential hết hạn, backend lỗi hoặc provider không tải được | Tạo cảnh báo monitoring failure riêng |

Phân loại cần dựa trên bằng chứng như commit đã triển khai, lịch thay đổi, audit log, chủ sở hữu resource và lịch sử plan/apply. Không nên tự động kết luận mọi thay đổi là trái phép.

## Giảm cảnh báo lặp bằng deduplication

Nếu cùng một drift tồn tại qua mười lần quét, hệ thống không nên gửi mười cảnh báo mới giống nhau. Deduplication nhận diện các sự kiện cùng một vấn đề và cập nhật một incident hoặc alert đang mở.

Một fingerprint cảnh báo có thể kết hợp:

- Mã module, môi trường, workspace hoặc state key.
- Địa chỉ resource trong Terraform.
- Thuộc tính hoặc nhóm thuộc tính bị thay đổi.
- Loại hành động dự kiến như update, replace hoặc destroy.
- Dấu nhận diện nguyên nhân hoặc change signature đã chuẩn hóa.

Không nên đưa giá trị bí mật hoặc toàn bộ plan vào fingerprint. Với thuộc tính nhạy cảm, chỉ lưu tên thuộc tính và dấu nhận diện đã được xử lý an toàn, không lưu giá trị thô.

Một bản ghi cảnh báo nên lưu các mốc:

| Trường | Ý nghĩa |
|---|---|
| `first_seen` | Thời điểm drift được phát hiện lần đầu |
| `last_seen` | Lần gần nhất drift vẫn còn tồn tại |
| `occurrences` | Số lần quét liên tiếp hoặc tổng số lần phát hiện |
| `fingerprint` | Khóa nhận diện vấn đề để gom sự kiện trùng |
| `severity` | Mức độ tác động đã phân loại |
| `owner` | Nhóm hoặc người chịu trách nhiệm xử lý |
| `status` | Open, acknowledged, investigating, suppressed hoặc resolved |
| `change_reference` | Ticket hoặc yêu cầu thay đổi liên quan nếu có |
| `resolved_at` | Thời điểm drift không còn được phát hiện hoặc đã xử lý |

Khi một lần quét tiếp theo phát hiện cùng fingerprint, cập nhật `last_seen` và `occurrences` thay vì tạo incident mới. Khi drift biến mất, đánh dấu resolved và lưu thời gian xử lý để có thể đo thời gian tồn tại.

### Gom nhóm theo nguyên nhân gốc

Một thay đổi mạng có thể làm nhiều resource xuất hiện trong plan: route, subnet, firewall rule và load balancer. Nếu gửi riêng từng cảnh báo, người trực có thể nhận hàng chục thông báo cho một nguyên nhân.

Có thể gom nhóm theo:

- Cùng pull request hoặc change ticket.
- Cùng module hoặc stack nền tảng.
- Cùng API hoặc thao tác từ một danh tính.
- Cùng thời điểm phát hiện và dependency graph.
- Cùng nhóm resource bị ảnh hưởng bởi một thay đổi gốc.

Gom nhóm không được làm mất chi tiết cần thiết. Incident tổng hợp nên liên kết tới danh sách resource và plan artifact được bảo vệ, đồng thời chỉ rõ tác động lớn nhất.

## Giảm cảnh báo nhiễu mà không che giấu rủi ro

Một số khác biệt xuất hiện thường xuyên nhưng không nhất thiết cần tạo incident mới. Tuy nhiên, tắt cảnh báo vô thời hạn hoặc bỏ qua rộng các thuộc tính quan trọng có thể khiến drift nguy hiểm bị che khuất.

### Nhận diện thuộc tính biến động có chủ đích

Các ví dụ thường gặp:

- Số lượng máy hoặc replica do autoscaler điều chỉnh.
- Nhãn do hệ thống quản lý tài sản bổ sung.
- Timestamp hoặc metadata được nền tảng tự sinh.
- Trường computed được API chuẩn hóa.
- Giá trị runtime được controller chuyên dụng duy trì.

Với mỗi thuộc tính, hãy xác định ai là chủ sở hữu và hệ thống nào có trách nhiệm duy trì giới hạn. Nếu Terraform không nên hội tụ một thuộc tính sau khi tạo, có thể xem xét `lifecycle.ignore_changes` cho đúng thuộc tính. Không dùng `ignore_changes = all` chỉ để làm cảnh báo biến mất.

`ignore_changes` ảnh hưởng tới việc lập kế hoạch cập nhật thuộc tính được chỉ định; nó không phải hệ thống cảnh báo. Hãy kiểm tra riêng cách refresh-only plan, provider và công cụ giám sát bên ngoài biểu diễn thuộc tính đó. Những thuộc tính liên quan IAM, public access, encryption, backup hoặc network không nên bị loại khỏi quan sát chỉ vì chúng thường xuyên thay đổi.

### Dùng ngưỡng thời gian và mức độ tác động

Không phải drift nào cũng cần gửi cảnh báo ngay lập tức. Có thể áp dụng ngưỡng dựa trên loại tài nguyên và mức độ rủi ro:

- Cảnh báo ngay khi có thay đổi mở public access, mở rộng IAM privilege, tắt encryption hoặc xóa policy bảo vệ dữ liệu.
- Gom theo batch những thay đổi nhãn không nhạy cảm hoặc metadata đã biết.
- Chờ lần quét xác nhận thứ hai đối với khác biệt có khả năng do eventual consistency hoặc API trả dữ liệu tạm thời.
- Nâng mức độ khi drift tồn tại quá thời gian cho phép hoặc xuất hiện lặp lại sau khi đã đóng.

Không nên dùng cùng một khoảng chờ cho mọi loại tài nguyên. Một rule firewall mở rộng quyền truy cập có thể cần cảnh báo ngay; một nhãn báo cáo bị thiếu có thể được gom nhóm trong báo cáo hàng ngày.

### Suppression và maintenance window

Suppression có thể cần thiết trong cửa sổ bảo trì hoặc khi một thay đổi đã được phê duyệt đang diễn ra. Mỗi suppression nên có:

- Chủ sở hữu và lý do.
- Phạm vi resource hoặc fingerprint cụ thể.
- Ticket/change reference.
- Thời điểm bắt đầu và thời điểm hết hạn.
- Người phê duyệt nếu chính sách yêu cầu.

Khi hết hạn, hệ thống tự kiểm tra lại và gửi cảnh báo nếu drift vẫn còn. Tránh suppression vô thời hạn hoặc tắt toàn bộ workspace vì một thay đổi nhỏ. Nếu một cảnh báo bị suppress, sự kiện vẫn cần được ghi nhận để kiểm toán và phân tích xu hướng.

## Thiết kế mức độ nghiêm trọng và định tuyến cảnh báo

Mức độ nghiêm trọng nên phản ánh tác động thực tế, không chỉ số lượng resource thay đổi.

| Mức | Ví dụ | Cách phản hồi tham khảo |
|---|---|---|
| Critical | Mở public access ngoài dự kiến, cấp quyền quản trị rộng, tắt encryption hoặc xóa backup quan trọng | Thông báo ngay cho nhóm on-call/security; điều tra khẩn cấp |
| High | Thay đổi route, firewall, database configuration hoặc resource replace có thể gây gián đoạn | Gửi tới owner trong thời gian ngắn; yêu cầu xác nhận và kế hoạch xử lý |
| Medium | Sai lệch cấu hình ứng dụng hoặc tài nguyên có tác động giới hạn | Tạo ticket và xử lý theo SLA nhóm |
| Low/Info | Metadata hoặc nhãn không nhạy cảm, khác biệt đã biết | Ghi nhận, tổng hợp báo cáo và theo dõi xu hướng |

Định tuyến theo ownership giúp cảnh báo tới đúng nhóm: network, security, platform, database hoặc application. Nếu không xác định được owner, cần có hàng đợi chung và thời hạn phân công. Cảnh báo không có người nhận thường trở thành tiếng ồn kéo dài.

Một cảnh báo có ích nên trả lời:

1. Tài nguyên và môi trường nào bị ảnh hưởng?
2. Thuộc tính hoặc hành động nào khác với mong muốn?
3. Phát hiện lần đầu và lần gần nhất khi nào?
4. Có change request hoặc deployment nào liên quan không?
5. Mức độ tác động và chủ sở hữu là ai?
6. Người nhận cần làm gì tiếp theo và xem bằng chứng ở đâu?

## Kết hợp lịch quét với sự kiện thay đổi

Plan định kỳ là cách kiểm tra toàn diện theo chu kỳ, nhưng không phải lúc nào cũng phát hiện ngay khi thay đổi xảy ra. Cloud audit log, event bus hoặc hệ thống configuration monitoring có thể gửi sự kiện khi một API thay đổi tài nguyên.

Mô hình kết hợp:

```mermaid
flowchart TD
    A[Cloud audit events và change logs] --> C[Chuẩn hóa sự kiện]
    B[Terraform drift scan theo lịch] --> C
    C --> D[Đối chiếu commit, state và change record]
    D --> E[Phân loại và tính severity]
    E --> F[Deduplicate và group theo nguyên nhân]
    F --> G{Cần cảnh báo?}
    G -- Có --> H[Incident hoặc notification tới owner]
    G -- Không --> I[Ghi nhận hoặc suppression có hạn]
    H --> J[Điều tra và chọn hướng xử lý]
    I --> K[Theo dõi lần quét tiếp theo]
    J --> K
    K --> L[Resolved hoặc tiếp tục theo dõi]
```

Event log giúp phát hiện thao tác nhanh và xác định danh tính đã thực hiện thay đổi. Drift scan xác nhận trạng thái tài nguyên hiện tại so với mã và state. Hai nguồn bổ sung cho nhau: một event có thể không còn phản ánh trạng thái cuối nếu thay đổi đã được hoàn tác; một lần scan có thể phát hiện khác biệt nhưng không cho biết chính xác ai đã thay đổi.

Không nên coi event log là thay thế hoàn toàn cho drift scan. Event có thể bị thiếu, hết thời hạn lưu hoặc không bao phủ tất cả loại thay đổi. Ngược lại, scan định kỳ có độ trễ giữa hai lần chạy. Kết hợp cả hai giúp giảm khoảng trống quan sát.

## Quyền của runner và bảo vệ dữ liệu giám sát

Job drift detection thường cần đọc state và truy vấn provider để lấy thuộc tính thực tế. Nó không nên có quyền apply tài nguyên nếu chỉ làm nhiệm vụ giám sát.

Nên áp dụng:

- Danh tính riêng cho drift scan, tách khỏi danh tính triển khai.
- Quyền provider chủ yếu là read-only đối với tài nguyên được theo dõi.
- Quyền backend đủ để đọc state và thực hiện thao tác locking cần thiết; không cấp quyền ghi state nếu job không cần cập nhật state.
- Giới hạn phạm vi theo account, project, region và workspace.
- Credential ngắn hạn hoặc workload identity khi có thể.
- Bảo vệ log, plan và dữ liệu state vì chúng có thể chứa định danh nội bộ hoặc giá trị nhạy cảm.
- Không gửi nguyên văn plan hoặc giá trị secret vào kênh chat, email hay ticket công khai.
- Lưu audit trail về ai chạy scan, commit nào được dùng và kết quả được gửi tới đâu.

Một số backend yêu cầu quyền ghi metadata khóa dù job không apply. Điều này khác với quyền thay đổi tài nguyên cloud. Cần cấp đúng quyền backend theo giao thức locking, đồng thời giữ provider identity ở mức chỉ đọc.

## Quy trình xử lý một cảnh báo drift

Khi một cảnh báo được tạo, người xử lý không nên lập tức chạy apply chỉ để xóa khác biệt. Trước hết phải xác định thay đổi có hợp lệ hay không.

1. **Xác nhận cảnh báo:** kiểm tra fingerprint, môi trường, resource, thời điểm phát hiện và lần quét gần nhất.
2. **Tìm nguyên nhân:** đối chiếu audit log, commit, pull request, deployment record và change ticket.
3. **Đánh giá tác động:** xác định ảnh hưởng tới bảo mật, dữ liệu, kết nối, chi phí và tính sẵn sàng.
4. **Chọn hướng xử lý:** nếu thay đổi được chấp thuận, cập nhật mã để phản ánh trạng thái mới; nếu không được phép, khôi phục trạng thái mong muốn qua IaC hoặc quy trình ứng cứu.
5. **Review kế hoạch:** tạo plan mới từ mã và state hiện tại, đánh giá hành động trước khi apply.
6. **Xác minh:** kiểm tra tài nguyên và dịch vụ sau khi thay đổi, chạy scan lại và xác nhận drift đã được giải quyết.
7. **Đóng cảnh báo:** ghi người xử lý, quyết định, bằng chứng và thời gian giải quyết; cập nhật suppression nếu cần trong thời hạn rõ ràng.
8. **Ngăn tái diễn:** điều chỉnh quyền, quy trình hoặc công cụ nếu drift xuất phát từ thao tác lặp lại ngoài Git.

Nếu thay đổi được chấp thuận nhưng chưa cập nhật mã, không nên chỉ apply refresh-only rồi coi vấn đề đã kết thúc. Cần cập nhật nguồn sự thật và review thay đổi để các lần chạy sau tiếp tục phản ánh đúng ý định.

## Ví dụ: quét drift hằng ngày cho môi trường production

Giả sử nhóm quản lý mạng, máy chủ và IAM production bằng một root module Terraform. Mỗi ngày, runner chuyên dụng lấy commit đã triển khai, khởi tạo đúng backend và provider, sau đó chạy refresh-only plan để tìm thay đổi ngoài luồng.

Luồng tham khảo:

1. Scheduler kích hoạt job vào giờ ít tải.
2. Job lấy commit deployment record gần nhất và đúng tệp biến production.
3. Runner khởi tạo Terraform bằng lock file đã commit và backend production.
4. Job dùng danh tính đọc tài nguyên và quyền backend tối thiểu để lấy state/lock.
5. Terraform tạo refresh-only plan với `-detailed-exitcode`.
6. Nếu mã thoát là `0`, job ghi nhận lần quét sạch.
7. Nếu mã thoát là `2`, parser trích xuất resource và thuộc tính thay đổi; hệ thống đối chiếu change ticket và audit log.
8. Các drift cùng nguyên nhân được gom vào một incident; thay đổi liên quan public access hoặc IAM privilege được định tuyến mức critical/high.
9. Nếu mã thoát là `1`, job tạo cảnh báo monitoring failure và không báo rằng hạ tầng đã drift.
10. Chủ sở hữu điều tra, cập nhật mã hoặc khôi phục cấu hình, sau đó chạy plan xác minh.

Job này không apply kế hoạch. Việc sửa hạ tầng vẫn qua pull request, review plan và phê duyệt triển khai. Nếu nhóm quyết định chấp nhận một thay đổi ngoài mã, cần cập nhật cấu hình nguồn và thực hiện quy trình đồng bộ state phù hợp.

## Chỉ số đánh giá chất lượng theo dõi drift

Không chỉ đếm số cảnh báo. Một hệ thống tốt cần đo được khả năng phát hiện và xử lý:

| Chỉ số | Ý nghĩa |
|---|---|
| Detection coverage | Tỷ lệ tài nguyên hoặc state quan trọng được đưa vào lịch quét |
| Scan success rate | Tỷ lệ job hoàn tất thành công, tách riêng lỗi API/backend |
| Mean time to detect (MTTD) | Thời gian trung bình từ lúc drift xảy ra đến lúc được phát hiện |
| Mean time to acknowledge | Thời gian từ cảnh báo đến khi có owner xác nhận |
| Mean time to remediate (MTTR) | Thời gian từ phát hiện đến khi drift được xử lý và xác minh |
| Recurrence rate | Tỷ lệ drift tái xuất hiện sau khi đã đóng |
| Duplicate alert rate | Tỷ lệ cảnh báo lặp cho cùng fingerprint hoặc nguyên nhân |
| Suppression age | Thời gian suppression còn hiệu lực và số suppression quá hạn |
| Unowned drift | Số vấn đề chưa có nhóm chịu trách nhiệm |

Nếu cảnh báo giảm mạnh nhưng coverage cũng giảm hoặc nhiều tài nguyên bị loại khỏi scan, đó không phải cải thiện thực chất. Nếu duplicate alert rate cao, cần sửa fingerprint hoặc quy tắc gom nhóm. Nếu cùng drift lặp lại, cần xử lý nguyên nhân gốc thay vì chỉ tăng suppression.

## Những lỗi thường gặp

- **Quét bằng mã mới nhất thay vì mã đã triển khai:** plan có thể báo thay đổi mong muốn đang chờ apply như drift. Gắn scan với commit deployment record.
- **Coi mã thoát `2` là lỗi lệnh:** với `-detailed-exitcode`, mã `2` có nghĩa plan thành công nhưng có thay đổi. Xử lý nó như kết quả cần phân tích.
- **Nhầm refresh-only plan với remediation plan:** refresh-only đề xuất cập nhật state, không sửa hạ tầng. Dùng plan thông thường để xem hành động hội tụ về mã.
- **Tự động apply để xóa cảnh báo:** có thể ghi nhận thay đổi không được phép hoặc gây gián đoạn. Điều tra trước khi chọn hướng xử lý.
- **Gửi cảnh báo mới ở mỗi lần scan:** tạo alert fatigue. Dùng fingerprint, trạng thái incident và cập nhật `last_seen`.
- **Gộp mọi drift thành một cảnh báo chung:** làm mất thông tin về owner và mức độ tác động. Gom theo nguyên nhân nhưng vẫn giữ danh sách resource.
- **Suppression không có thời hạn:** drift nguy hiểm có thể bị che khuất lâu dài. Yêu cầu owner, lý do, phạm vi và thời điểm hết hạn.
- **Bỏ qua thuộc tính nhạy cảm để giảm nhiễu:** có thể che mất thay đổi IAM, firewall hoặc encryption. Chỉ bỏ qua thuộc tính có owner và cơ chế quan sát riêng.
- **Chạy nhiều scan cùng state:** gây tranh chấp lock hoặc kết quả không nhất quán. Điều phối concurrency theo state key.
- **Dùng quyền apply cho job chỉ giám sát:** mở rộng phạm vi ảnh hưởng khi runner hoặc workflow bị xâm phạm. Tách danh tính và quyền.
- **Không phân biệt lỗi kiểm tra với drift:** API timeout hoặc credential hết hạn không chứng minh cấu hình bị lệch. Tạo trạng thái monitoring failure riêng.
- **Đóng cảnh báo khi plan tạm thời sạch:** cần xác nhận nguyên nhân đã xử lý và drift không tái xuất hiện ngoài dự kiến.

## Checklist thiết kế hệ thống theo dõi drift

Trước khi đưa drift monitoring vào vận hành, hãy xác nhận:

- Danh sách state, workspace, môi trường và tài nguyên quan trọng đã được xác định.
- Lịch quét phù hợp với mức độ rủi ro và giới hạn API.
- Scan dùng đúng commit đã triển khai, biến, provider, module và backend.
- Job không chạy đồng thời với apply trên cùng state.
- Mã thoát `0`, `1`, `2` được phân biệt chính xác.
- Plan thông thường và refresh-only được dùng đúng mục đích.
- Danh tính scan có quyền đọc provider và quyền backend tối thiểu.
- Plan, state, log và giá trị nhạy cảm được bảo vệ.
- Alert fingerprint có thể deduplicate cùng một drift qua nhiều lần quét.
- Có quy tắc group theo nguyên nhân, severity và ownership.
- Suppression có lý do, người chịu trách nhiệm và thời hạn hết hiệu lực.
- Có quy trình điều tra, cập nhật mã hoặc khôi phục hạ tầng, xác minh và đóng cảnh báo.
- Có chỉ số coverage, scan success, MTTD, MTTR và duplicate rate.

## Kết luận

Theo dõi drift định kỳ giúp nhóm phát hiện những thay đổi ngoài mã trước khi chúng trở thành rủi ro kéo dài. Terraform plan thông thường cho thấy hành động dự kiến để đưa hạ tầng về cấu hình; refresh-only plan cho thấy khác biệt sẽ được ghi nhận vào state. Cần dùng đúng chế độ, đúng commit đã triển khai và đúng bộ đầu vào để tránh nhầm drift với thay đổi đang chờ apply.

Để cảnh báo có ý nghĩa, hệ thống phải phân loại nguyên nhân, đánh giá mức độ tác động, deduplicate theo fingerprint, gom nhóm theo nguyên nhân và áp dụng suppression có thời hạn. Job giám sát nên dùng quyền tối thiểu, không tự apply và lưu bằng chứng an toàn. Khi mỗi cảnh báo có owner, hướng xử lý và tiêu chí xác minh, drift monitoring trở thành một phần hữu ích của quy trình IaC thay vì nguồn tạo tiếng ồn liên tục.
