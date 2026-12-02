# Ứng phó khi token hoặc state bị lộ và kiểm tra phạm vi ảnh hưởng

## 1. Vì sao cần quy trình ứng phó riêng cho Terraform?

Một sự cố lộ token hoặc Terraform state có thể ảnh hưởng đồng thời đến bảo mật thông tin, quyền thay đổi hạ tầng và khả năng vận hành. Token có thể cho phép truy cập API, cloud account, hệ thống CI/CD hoặc secret manager. State có thể tiết lộ cấu trúc mạng, định danh tài nguyên, endpoint, output và các giá trị nhạy cảm mà provider lưu lại.

Khi phát hiện sự cố, cần nhanh chóng giới hạn khả năng tiếp tục truy cập, xác định dữ liệu và hệ thống bị ảnh hưởng, thu hồi credential có nguy cơ, bảo toàn bằng chứng và khôi phục quy trình triển khai an toàn. Xóa một file khỏi repository hoặc chạy lại `terraform apply` không đủ để kết thúc sự cố.

Bài học này tập trung vào hai trường hợp thường gặp:

- **Token bị lộ:** một credential có thể được sử dụng để gọi API hoặc assume role ngoài ý muốn.
- **State bị lộ hoặc bị sửa:** dữ liệu state bị người không có quyền đọc, hoặc tính toàn vẹn của state không còn đáng tin cậy.

Hai trường hợp có thể xảy ra cùng lúc. Ví dụ, một artifact CI chứa cả saved plan và log có thể làm lộ dữ liệu state-derived cùng token được in ra trong quá trình chạy. Cần đánh giá riêng từng loại dữ liệu và đường truy cập.

## 2. Phân biệt lộ token, lộ state và state bị can thiệp

| Sự cố | Điều có thể bị ảnh hưởng | Rủi ro chính |
| --- | --- | --- |
| Token/API key bị lộ | Danh tính và quyền API mà token đại diện | Kẻ khác có thể gọi API, đọc dữ liệu hoặc thay đổi tài nguyên trong phạm vi quyền |
| Terraform state bị lộ | Resource attributes, outputs, endpoint, metadata và giá trị nhạy cảm được lưu | Lộ thông tin nội bộ, secret ứng dụng hoặc cấu trúc hạ tầng |
| Backend credential bị lộ | Quyền truy cập storage/backend state | Đọc, tải, sửa hoặc xóa state và backup theo quyền được cấp |
| Saved plan/plan JSON bị lộ | Planned values, input và thông tin cần để thực hiện kế hoạch | Lộ dữ liệu nhạy cảm và thông tin triển khai; artifact có thể bị sử dụng sai quy trình |
| State bị sửa hoặc thay thế | Binding, resource address, metadata và nội dung state | Terraform có thể lập kế hoạch sai, bỏ sót hoặc đề xuất thay đổi nguy hiểm |
| Token và state cùng bị lộ | Dữ liệu hạ tầng và quyền truy cập API | Có thể vừa hiểu cấu trúc hệ thống vừa có quyền thao tác lên hệ thống đó |

Không nên mặc định state luôn chứa provider access key. Terraform state thường lưu dữ liệu resource, data source và output; backend/provider credential thường được cấp qua cơ chế xác thực riêng. Tuy nhiên, nếu credential được truyền vào resource, data source, output hoặc cấu hình khác được lưu, giá trị đó có thể xuất hiện trong state hoặc plan. Hãy xác định chính xác loại credential và đường đi của nó.

Lộ state là sự cố bảo mật ngay cả khi chưa phát hiện credential cloud bị lộ. Ngược lại, state không bị lộ không có nghĩa token trong log hoặc pipeline vẫn an toàn.

## 3. Nhận diện dấu hiệu sự cố

Các dấu hiệu thường gặp gồm:

- Secret scanner phát hiện token trong Git diff, commit history hoặc pull request.
- Token xuất hiện trong CI log, shell trace, crash log hoặc thông báo lỗi provider.
- Saved plan, plan JSON, state backup hoặc file `terraform.tfstate` được tải xuống bởi tài khoản không rõ.
- Backend ghi nhận thao tác đọc, ghi, xóa hoặc thay đổi quyền bất thường.
- Có API call từ IP, principal, runner hoặc thời điểm không thuộc lịch triển khai.
- Cloud audit log ghi nhận thay đổi IAM, network, storage hoặc resource không gắn với ticket/PR.
- State version/serial thay đổi ngoài pipeline được phê duyệt.
- Plan đột nhiên đề xuất destroy/replacement lớn dù không có thay đổi HCL tương ứng.
- Có resource bị import, bỏ quản lý, đổi địa chỉ hoặc biến mất khỏi state không rõ lý do.

Một plan bất thường chưa đủ chứng minh state bị tấn công; nó có thể do drift, provider upgrade hoặc thay đổi cấu hình. Tuy nhiên, khi kết hợp với dấu hiệu truy cập backend hoặc token bất thường, cần mở quy trình incident và xác minh trước khi apply.

## 4. Kích hoạt incident và phân công trách nhiệm

Khi có bằng chứng hợp lý về lộ token hoặc state, tạo incident theo quy trình bảo mật của tổ chức. Cần xác định một người điều phối để tránh nhiều nhóm cùng thay đổi credential hoặc state theo các hướng khác nhau.

Các vai trò thường cần tham gia:

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident commander | Điều phối quyết định, mức độ nghiêm trọng, phạm vi và thời gian xử lý |
| Security/IAM owner | Đánh giá token, danh tính, quyền, audit log và thu hồi credential |
| Terraform/platform owner | Dừng pipeline liên quan, bảo vệ backend, kiểm tra state và plan |
| Cloud/service owner | Xác minh tài nguyên thực tế, ảnh hưởng dịch vụ và dữ liệu |
| CI/CD owner | Kiểm tra runner, job, secret injection, artifact và quyền pipeline |
| Evidence custodian | Bảo toàn log/artifact cần điều tra, quản lý quyền truy cập bằng chứng |

Với sự cố production, dữ liệu khách hàng hoặc quyền quản trị, kích hoạt quy trình escalation tương ứng. Không gửi token, state đầy đủ hoặc plan JSON vào kênh chat/ticket có phạm vi truy cập rộng.

## 5. Các bước ứng phó theo thứ tự ưu tiên

Một quy trình tổng quát:

1. **Xác nhận và phân loại:** xác định loại token/state/artifact bị lộ, thời điểm và nguồn phát hiện.
2. **Giới hạn truy cập:** khóa quyền chia sẻ, thu hồi link public, hạn chế artifact/backend hoặc runner liên quan.
3. **Thu hồi credential có nguy cơ:** disable/revoke token hoặc access key bị lộ; thay credential backend nếu chính credential đó bị lộ.
4. **Bảo toàn bằng chứng:** lưu metadata, audit log, commit ID, artifact ID và bản sao điều tra được bảo vệ.
5. **Xác định phạm vi:** tìm mọi bản sao và mọi hệ thống/role mà credential hoặc state có thể truy cập.
6. **Kiểm tra hành vi đã xảy ra:** đối chiếu audit log, API call, state version và thay đổi resource.
7. **Khôi phục an toàn:** cấp credential mới, sửa nguồn lưu trữ, xác minh state và hạ tầng thực tế.
8. **Kiểm tra sau xử lý:** chạy plan có review, kiểm tra drift và xác nhận quyền truy cập đã được giới hạn.
9. **Đóng incident:** ghi nguyên nhân gốc, tác động, quyết định, bằng chứng và biện pháp ngăn tái diễn.

Nếu token còn hiệu lực và có thể bị sử dụng trái phép, ưu tiên revoke/disable ngay theo quy trình. Không trì hoãn thu hồi chỉ để hoàn tất việc thu thập log; hãy bảo toàn những bằng chứng sẵn có trước hoặc đồng thời khi containment cho phép.

## 6. Ứng phó khi token bị lộ

Token cần được xử lý theo loại credential và quyền thực tế, không chỉ theo tên biến. Ví dụ: cloud access key, session token, OIDC token, personal access token, API key của secret manager, Terraform platform token hoặc token của hệ thống CI.

Các bước chính:

1. Xác định issuer, principal, token ID hoặc key ID mà không sao chép giá trị secret vào ticket.
2. Kiểm tra scope, role, resource, account/project và thời hạn hiệu lực.
3. Disable hoặc revoke token/key bị lộ tại hệ thống cấp phát.
4. Nếu token tạo session hoặc credential con, kiểm tra khả năng thu hồi session và vô hiệu hóa các credential dẫn xuất theo cơ chế của nền tảng.
5. Tạo credential thay thế qua secret manager hoặc workload identity; cấp quyền tối thiểu.
6. Cập nhật nơi tiêu thụ token, kiểm tra pipeline/app và xác nhận không còn job dùng giá trị cũ.
7. Kiểm tra audit log từ thời điểm sớm nhất có thể bị lộ đến thời điểm revoke.
8. Theo dõi các lần xác thực thất bại hoặc sử dụng lại token cũ.

Không chỉ xóa token khỏi file hiện tại. Token có thể đã nằm trong Git history, fork, clone, cache, artifact, runner log hoặc shell history. Revoke làm giá trị cũ mất hiệu lực theo cơ chế issuer; việc dọn các bản sao vẫn cần thiết nhưng không thay thế revoke.

## 7. Xác định phạm vi ảnh hưởng của token

Để xác định blast radius, cần trả lời các câu hỏi:

- Token được cấp cho người dùng, workload, service principal hay runner nào?
- Token có quyền đọc, ghi, xóa, assume role hoặc tạo credential khác không?
- Token có thể truy cập account/project/subscription nào?
- Token có quyền đọc backend state, backup hoặc artifact không?
- Có thể truy cập secret manager, registry, repository hoặc hệ thống CI nào?
- Token có thời hạn bao lâu và có thể tạo session dài hơn không?
- Token xuất hiện lần đầu khi nào, ở đâu và có thể đã được tải xuống bởi ai?
- Audit log cho thấy API call nào đã được thực hiện trong khoảng thời gian nghi vấn?

Lập danh sách các resource, dịch vụ và dữ liệu mà principal có thể truy cập. Phân biệt quyền được cấp với hành động đã quan sát: một token có quyền destroy không chứng minh đã có destroy, nhưng vẫn là rủi ro cần xử lý.

Nếu audit log không đầy đủ hoặc retention không bao phủ toàn bộ khoảng thời gian, ghi rõ giới hạn điều tra. Không kết luận “không có truy cập” chỉ vì không tìm thấy log trong nguồn dữ liệu không đầy đủ.

## 8. Ứng phó khi Terraform state bị lộ

State bị lộ có thể tiết lộ nhiều thông tin hơn một danh sách resource. Tùy provider và module, state có thể chứa:

- Resource ID, ARN, project ID, account ID và tên dịch vụ.
- Địa chỉ IP, hostname, endpoint, port và cấu trúc mạng.
- Username, connection string, certificate hoặc thuộc tính xác thực được resource lưu.
- Output nhạy cảm hoặc giá trị data source.
- Tag, policy, role mapping và quan hệ phụ thuộc.
- Thông tin về môi trường, naming convention và cấu trúc triển khai.

Khi state bị lộ:

1. Xác định state file, backend, workspace, object key và version bị truy cập.
2. Hạn chế hoặc thu hồi quyền đọc của principal không được phép.
3. Kiểm tra backend access log, object access log, download event và link chia sẻ.
4. Xác định secret thực sự nằm trong state và hệ thống nào chấp nhận các secret đó.
5. Rotate/revoke những secret có bằng chứng hoặc khả năng hợp lý đã bị lộ.
6. Kiểm tra các bản sao state: versioning, backup, local download, artifact và cache.
7. Đánh giá thông tin hạ tầng bị lộ có yêu cầu thay đổi network, access policy hoặc giám sát không.
8. Cấp lại quyền backend theo least privilege và xác nhận encryption/versioning/locking.

Không cần rotate mọi mật khẩu trong tổ chức chỉ vì một state file bị tải xuống. Cần phân loại các giá trị thực sự có trong state, quyền mà chúng đại diện và khả năng sử dụng. Tuy nhiên, nếu không thể xác định state chứa những gì hoặc đã bị sao chép ở đâu, hãy nâng mức độ điều tra và phối hợp với security owner.

## 9. Ứng phó khi state có thể đã bị sửa

State bị sửa là vấn đề về tính toàn vẹn, khác với việc chỉ bị đọc. Người có quyền ghi trái phép có thể thay đổi binding, resource address, metadata hoặc giá trị state để khiến Terraform hiểu sai mối quan hệ với remote infrastructure.

Các dấu hiệu:

- State version hoặc serial thay đổi không gắn với run đã được phê duyệt.
- Backend audit log cho thấy thao tác Put/Write/Delete từ principal lạ.
- Resource address biến mất hoặc trỏ tới ID khác không có migration hợp lệ.
- Plan đề xuất tạo lại hoặc xóa nhiều tài nguyên không tương ứng với HCL.
- State lineage/metadata không khớp bản ghi trước đó.
- Có state push/import/mv/rm bất thường.

Khi nghi state bị sửa:

- Dừng apply và các job có thể ghi state liên quan.
- Giới hạn quyền ghi backend; không cho các pipeline khác tiếp tục cập nhật state.
- Bảo toàn state version hiện tại và các version trước trong kho bằng chứng có kiểm soát.
- Đối chiếu state với audit log, plan/apply run và cloud inventory/API.
- Xác định remote infrastructure thực tế trước khi quyết định khôi phục state.
- Chỉ phục hồi state từ version tin cậy theo quy trình có owner và approval.

Không tự động chạy `terraform state push` với một file backup cũ. State cũ có thể thiếu resource được tạo sau thời điểm backup hoặc chứa binding không còn đúng. Khôi phục state cần đối chiếu remote object, lineage, serial, resource address và các thay đổi hợp lệ sau backup.

## 10. Bảo toàn bằng chứng mà không làm lộ thêm dữ liệu

Bằng chứng giúp xác định nguyên nhân và phạm vi. Tuy nhiên, quá trình điều tra cũng có thể tạo thêm bản sao secret hoặc state.

Nên lưu:

- Incident ID, thời gian phát hiện và người phát hiện.
- Repository, commit SHA, PR ID và pipeline run ID liên quan.
- Tên artifact, object key, state version/serial và timestamp.
- Principal/role/token ID hoặc key ID; không lưu token value.
- Audit event, IP nguồn, API action và kết quả.
- Hash của file bằng chứng và vị trí lưu được kiểm soát.
- Danh sách hành động containment, người phê duyệt và thời gian.

Nếu cần giữ một bản state/plan để phân tích, lưu trong kho điều tra mã hóa, giới hạn người truy cập và ghi lại người tải xuống. Không paste nội dung state vào ticket, email hoặc chat. Khi cần trích một thuộc tính, chỉ lấy phần tối thiểu và loại bỏ secret trước khi chia sẻ.

Giữ nguyên bằng chứng theo chính sách incident/legal hold. Không xóa log hoặc artifact cần thiết để điều tra trước khi evidence custodian xác nhận đã bảo toàn bản phù hợp.

## 11. Tìm mọi nơi token hoặc state có thể đã bị sao chép

Một giá trị có thể tồn tại ở nhiều lớp sau lần lộ đầu tiên. Phạm vi tìm kiếm nên bao gồm:

| Nguồn | Ví dụ cần kiểm tra |
| --- | --- |
| Git repository | Working tree, commit history, tags, branches, pull request diff và fork |
| Máy phát triển | Shell history, editor backup, local `.terraform`, file tfvars và thư mục tải xuống |
| CI/CD | Job log, debug trace, environment dump, runner workspace và cache |
| Artifact store | Saved plan, plan JSON, state backup, crash log và file nén |
| Backend | Current state, object versions, snapshots, replication và access log |
| Secret manager | Version cũ, audit event, token access và secret replication |
| Hệ thống ticket/chat | Attachment, paste, link chia sẻ và comment |
| Hệ thống quan sát | Log aggregation, tracing, error report và crash dump |

Đối với mỗi bản sao, ghi nhận owner, quyền truy cập, thời gian retention và hành động xử lý. Xóa bản sao không có nghĩa credential đã bị vô hiệu hóa; revoke/rotate vẫn là bước cần thiết khi secret có thể sử dụng được.

## 12. Kiểm tra audit log và hành động đã xảy ra

Đối chiếu thời điểm secret/state có thể bị lộ với log từ các hệ thống liên quan:

- Cloud audit log: principal, API action, resource, source IP, user agent và kết quả.
- Backend/storage log: đọc, ghi, liệt kê, xóa object, thay đổi ACL/policy và version.
- CI/CD audit: job trigger, actor, runner, environment approval, artifact download và secret access.
- Git audit: clone, fetch, fork, token access và thay đổi quyền repository.
- Secret manager audit: secret read, version access, token creation và rotation.
- Terraform platform audit: workspace/run access, state download và thao tác token nếu nền tảng cung cấp.

Tìm các hành động nhạy cảm như tạo access key, assume role, sửa IAM policy, thay đổi network exposure, đọc database, tải state hoặc tạo token mới. Xác định liệu hành động có khớp với pipeline và change request được phê duyệt không.

Nếu log có khoảng trống, nêu rõ nguồn và khoảng thời gian bị thiếu. Kết luận blast radius cần ghi cả điều đã xác nhận và điều chưa thể loại trừ.

## 13. Khôi phục và xác minh Terraform state

Sau khi quyền truy cập được kiểm soát, cần xác định state hiện tại có đáng tin cậy không.

Quy trình tham khảo:

1. Xác nhận không còn tiến trình Terraform hợp lệ đang ghi state.
2. Xác định backend, state key, workspace và version hiện tại.
3. Bảo toàn bản hiện tại và các version trước.
4. Đối chiếu state với cloud inventory/API và các apply run đã được phê duyệt.
5. Xác định resource binding bị thiếu, thừa hoặc thay đổi không hợp lệ.
6. Chọn bản state tin cậy hoặc lập kế hoạch sửa binding theo hướng dẫn Terraform.
7. Thực hiện thao tác state trong cửa sổ thay đổi, có locking và approval.
8. Chạy plan để xem Terraform sẽ làm gì với state đã phục hồi.
9. Review mọi create/update/replace/destroy trước khi apply.
10. Xác nhận state và remote infrastructure nhất quán sau khôi phục.

Không dùng `terraform refresh` cũ như một cách sửa state. Dùng `terraform plan -refresh-only` để review các thay đổi state dự kiến; chỉ `terraform apply -refresh-only` khi quyết định là chấp nhận dữ liệu remote đã quan sát vào state.

Nếu không thể xác định bản state đáng tin cậy, dừng apply và nhờ Terraform/platform owner cùng cloud owner lập kế hoạch recovery. Không tự sửa JSON state bằng text editor hoặc ghi đè backend bằng backup chưa được xác minh.

## 14. Khôi phục sau khi token bị lộ

Sau khi revoke token cũ, cần xác nhận mọi workload đã chuyển sang credential mới:

- Cập nhật secret manager hoặc cấu hình workload identity.
- Cấp quyền mới đúng scope, resource và thời hạn.
- Cập nhật pipeline variable/secret reference nếu còn dùng cơ chế cũ.
- Restart hoặc redeploy workload nếu credential được nạp lúc khởi động.
- Xác minh job mới hoạt động bằng credential mới.
- Xác nhận token cũ bị từ chối hoặc đã hết hiệu lực theo issuer.
- Kiểm tra không có credential con hoặc session còn hiệu lực ngoài dự kiến.
- Theo dõi audit log sau rotation để phát hiện việc sử dụng lại.

Không đưa token mới vào commit để thay token cũ. Nếu có thể, chuyển từ long-lived key sang OIDC/workload identity hoặc credential ngắn hạn. Nếu buộc phải dùng secret tĩnh, dùng secret manager, giới hạn quyền đọc và đặt lịch rotation.

## 15. Phân loại mức độ nghiêm trọng và phạm vi ảnh hưởng

Mức độ incident cần dựa trên khả năng sử dụng, quyền, dữ liệu, môi trường và bằng chứng truy cập:

| Mức độ | Ví dụ | Hành động |
| --- | --- | --- |
| Critical | Token quản trị production bị lộ và có dấu hiệu sử dụng; state bị sửa gây sai lệch tài nguyên trọng yếu; secret dữ liệu nhạy cảm bị công khai | Incident response ngay, revoke/containment, escalation security và owner dịch vụ |
| High | Token có quyền ghi production bị lộ nhưng chưa thấy hành động; state production chứa secret nhạy cảm bị tải bởi principal không rõ | Thu hồi/hạn chế quyền khẩn, điều tra audit và xác minh state/hạ tầng |
| Medium | Token scope hẹp ở sandbox hoặc state test bị lộ nhưng có dữ liệu nội bộ cần bảo vệ | Rotate/revoke, kiểm tra bản sao, audit và xử lý theo SLA |
| Low | Artifact đã được giới hạn quyền, không có secret có thể sử dụng và chỉ lộ metadata ít nhạy cảm | Ghi nhận, đánh giá bằng chứng và khắc phục điểm yếu lưu trữ |

Đây là ví dụ phân loại; tổ chức cần áp dụng ma trận severity và yêu cầu báo cáo nội bộ. Không hạ mức độ chỉ vì chưa thấy API call bất thường nếu log không đầy đủ hoặc token vẫn còn hiệu lực.

## 16. Quy trình ứng phó mẫu: token xuất hiện trong CI log

Giả sử một API token được in ra trong log của pipeline chạy Terraform:

1. Dừng hoặc hạn chế job/runner có thể tiếp tục in hoặc sử dụng token.
2. Xác định issuer, token ID, scope và owner mà không sao chép token vào incident ticket.
3. Revoke token tại hệ thống cấp phát; nếu token đại diện cho session, xử lý session theo cơ chế issuer.
4. Hạn chế quyền truy cập log và artifact; bảo toàn bản bằng chứng trong kho điều tra.
5. Tìm log, artifact, cache và bản sao được chia sẻ trong khoảng thời gian liên quan.
6. Kiểm tra audit log của API để xác định token đã được sử dụng hay chưa.
7. Cấp credential mới hoặc chuyển sang OIDC/short-lived identity.
8. Cập nhật pipeline, tắt shell tracing và sửa bước log đã in secret.
9. Chạy lại pipeline trong môi trường được bảo vệ và xác nhận token mới hoạt động.
10. Xác nhận token cũ bị từ chối, đóng quyền truy cập log theo retention và ghi nhận incident.

Xóa hoặc redact log có thể cần thiết để giảm truy cập tiếp theo, nhưng chỉ thực hiện sau khi đã bảo toàn bằng chứng cần thiết theo quy trình incident.

## 17. Quy trình ứng phó mẫu: state production bị tải xuống

Giả sử audit log cho thấy state production được tải xuống bởi một principal không thuộc nhóm vận hành:

1. Xác nhận object key, version, principal, thời điểm và nguồn truy cập.
2. Thu hồi hoặc giới hạn quyền đọc backend của principal đó.
3. Kiểm tra principal có quyền tải backup, plan artifact hoặc state của workspace khác không.
4. Bảo toàn backend access log, object version và metadata tải xuống.
5. Xác định state version bị truy cập và các thuộc tính/outputs có thể chứa secret.
6. Đối chiếu secret trong state với secret manager và rotate các giá trị có khả năng bị lộ.
7. Kiểm tra cloud audit log để xác định có hành động sử dụng secret hoặc thông tin hạ tầng bị lộ không.
8. Xác minh state hiện tại có bị sửa hay chỉ bị đọc; so sánh version/serial và các run hợp lệ.
9. Kiểm tra backend encryption, RBAC, versioning, access logging và quyền của pipeline.
10. Chạy plan sau khi quyền được khôi phục để xác nhận state và remote infrastructure vẫn nhất quán.

Chỉ tải state phục vụ điều tra vào kho được kiểm soát. Không chia sẻ file state với toàn bộ nhóm hoặc đính kèm vào ticket thông thường.

## 18. Những việc không nên làm khi ứng phó

- Không chỉ xóa token khỏi file hiện tại rồi coi sự cố đã kết thúc.
- Không paste token, state hoặc plan JSON vào chat/ticket để nhờ người khác xem.
- Không tiếp tục dùng token bị nghi lộ trong lúc điều tra.
- Không rotate mọi secret không liên quan mà không đánh giá phụ thuộc; việc rotate thiếu phối hợp có thể gây outage.
- Không xóa audit log hoặc artifact bằng chứng trước khi bảo toàn theo quy trình.
- Không chạy `terraform apply` khi chưa biết state có đáng tin cậy không.
- Không `terraform state push` backup cũ một cách mù quáng.
- Không sửa trực tiếp JSON state bằng editor.
- Không tắt state locking để nhiều người cùng recovery.
- Không cho rằng state bị lộ đồng nghĩa provider credential chắc chắn nằm trong state.
- Không kết luận không có truy cập trái phép khi log không đầy đủ.
- Không dùng một lần plan thành công làm bằng chứng duy nhất rằng incident đã được xử lý.

## 19. Báo cáo incident và bằng chứng đóng sự cố

Bản ghi incident nên có:

| Trường | Nội dung |
| --- | --- |
| Incident ID | Mã sự cố duy nhất |
| Secret/state type | Token, backend credential, state, plan, output hoặc log |
| Exposure source | Git, CI log, artifact, backend, máy cá nhân hoặc hệ thống khác |
| First/last known exposure | Khoảng thời gian có thể bị lộ |
| Principal and scope | Danh tính, role, account/project và quyền liên quan |
| Containment | Thời điểm revoke, hạn chế quyền và khóa chia sẻ |
| Blast radius | Dữ liệu, state, resource, account và dịch vụ bị ảnh hưởng |
| Audit findings | API event, backend access, pipeline run và hành động xác nhận |
| Recovery | Credential mới, state recovery, policy và cấu hình đã sửa |
| Validation | Token cũ bị vô hiệu, state đáng tin cậy, plan/review và health check |
| Follow-up | Owner, due date, control mới và bài học rút ra |

Khi đóng incident, phải ghi rõ điều đã xác nhận, điều chưa thể loại trừ, nguồn log còn thiếu và ai chấp nhận rủi ro tồn dư. Không đưa giá trị secret vào báo cáo; chỉ ghi token ID/key ID hoặc tham chiếu tới kho bằng chứng bảo mật.

## 20. Checklist ứng phó khi token hoặc state bị lộ

- [ ] Đã mở incident và xác định người điều phối.
- [ ] Đã phân biệt token lộ, state lộ, backend credential lộ hay state bị sửa.
- [ ] Đã xác định issuer/principal, scope, backend, workspace và môi trường liên quan.
- [ ] Đã containment quyền truy cập và revoke token có nguy cơ.
- [ ] Đã bảo toàn audit log và metadata bằng chứng trong kho kiểm soát.
- [ ] Đã tìm bản sao trong Git, CI, artifact, backend, cache và ticket/chat.
- [ ] Đã kiểm tra API audit, backend access và CI/CD audit trong khoảng thời gian nghi vấn.
- [ ] Đã xác định secret nào thực sự nằm trong state/plan/log và cần rotate.
- [ ] Đã kiểm tra state version/serial và tính toàn vẹn của state.
- [ ] Đã đối chiếu state với remote infrastructure trước khi recovery.
- [ ] Đã cấp credential mới với quyền tối thiểu và xác nhận token cũ bị từ chối.
- [ ] Đã kiểm tra pipeline, runner, backend RBAC, encryption, locking và retention.
- [ ] Đã chạy plan có review sau recovery; không apply khi state chưa đáng tin.
- [ ] Đã ghi blast radius, giới hạn điều tra, owner và follow-up.

## 21. Kết luận

Khi token hoặc Terraform state bị lộ, cần phân biệt credential có thể cấp quyền API với state chứa dữ liệu mô tả hạ tầng và các giá trị nhạy cảm. State không mặc định chứa provider access key, nhưng vẫn có thể tiết lộ secret ứng dụng, endpoint, cấu trúc mạng và output. Nếu state bị sửa, rủi ro còn bao gồm việc Terraform lập kế hoạch sai hoặc mất liên kết với remote resource.

Hãy mở incident, giới hạn truy cập, revoke credential có nguy cơ, bảo toàn bằng chứng và kiểm tra mọi bản sao trong Git, CI, artifact, backend, backup và log. Xác định blast radius bằng cách đối chiếu quyền của principal với audit event thực tế. Trước khi tiếp tục triển khai, xác minh state bằng version history, cloud inventory và plan được review; không ghi đè state bằng backup cũ khi chưa đối chiếu. Incident chỉ nên đóng khi token cũ đã vô hiệu, state/hạ tầng đáng tin cậy, phạm vi ảnh hưởng được ghi nhận và các biện pháp khắc phục đã có owner.
