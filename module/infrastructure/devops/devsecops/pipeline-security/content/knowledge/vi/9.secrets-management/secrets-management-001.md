# Phân loại bí mật theo chủ sở hữu, mục đích và môi trường

## Mục tiêu và phạm vi

Pipeline CI/CD thường cần credential để lấy dependency riêng tư, đọc repository, ghi artifact, ký bản dựng, truy cập cloud hoặc triển khai phần mềm. Những credential này có thể tồn tại dưới dạng token, mật khẩu, private key, certificate, webhook secret, connection string hoặc thông tin xác thực do dịch vụ cấp. Nếu mọi bí mật được lưu chung, đặt tên không rõ nghĩa hoặc cấp cho nhiều workflow cùng lúc, tổ chức khó xác định ai chịu trách nhiệm, job nào thực sự cần quyền và môi trường nào được phép sử dụng.

Bài học này thuộc module **DEVSECOPS_PIPELINE_SECURITY**, tập trung vào **phân loại bí mật theo chủ sở hữu, mục đích và môi trường**. Phân loại là bước nền tảng để quyết định nơi lưu trữ, ai được phê duyệt truy cập, cách cấp cho workload, thời hạn sử dụng, tần suất rà soát và cách thu hồi. Việc đặt nhãn cho secret chỉ có giá trị khi nhãn gắn với chính sách thực thi và bằng chứng kiểm toán.

Sau khi học, người học có thể:

- Nhận diện các loại bí mật được sử dụng trong chuỗi CI/CD.
- Phân loại mức độ nhạy cảm dựa trên quyền, phạm vi ảnh hưởng và hậu quả khi lộ.
- Xác định chủ sở hữu nghiệp vụ, chủ sở hữu kỹ thuật, bên lưu giữ và workload tiêu thụ.
- Gắn mỗi secret với một mục đích cụ thể và quyền tối thiểu cần thiết.
- Tách bí mật theo môi trường và ranh giới tin cậy.
- Xây dựng inventory và metadata không chứa giá trị bí mật.
- Thiết kế quy tắc lưu trữ, cấp phát, rotation, review và thu hồi.
- Kiểm chứng rằng workflow chỉ nhận đúng secret trong đúng ngữ cảnh.

## 1. Vì sao phải phân loại bí mật?

### 1.1. Bí mật là tài sản có quyền truy cập

Một secret thường đại diện cho quyền thực hiện hành động trên hệ thống khác. Ví dụ:

- Token đọc package registry cho phép tải dependency riêng tư.
- Token ghi registry cho phép publish artifact.
- Cloud credential có thể tạo hoặc sửa tài nguyên hạ tầng.
- Private signing key có thể ký artifact hoặc metadata.
- SSH deploy key có thể truy cập repository.
- Database password có thể đọc hoặc sửa dữ liệu.
- Webhook signing secret giúp xác minh nguồn gửi sự kiện.
- Certificate và private key có thể xác thực workload hoặc bảo vệ kết nối.

Vì vậy, phân loại secret phải xem xét hành động mà nó cho phép. Hai chuỗi có cùng độ dài hoặc cùng định dạng có thể có mức rủi ro rất khác: một token chỉ đọc metadata của repository thử nghiệm có phạm vi nhỏ; một khóa ký phát hành production có thể ảnh hưởng tới niềm tin của toàn bộ chuỗi cung ứng.

### 1.2. Hậu quả khi không phân loại

Khi secret không có metadata và owner rõ ràng, thường xuất hiện các vấn đề:

- Không biết secret còn được sử dụng ở workflow nào.
- Một credential được dùng chung cho build, publish và deploy.
- Secret production được đặt ở phạm vi tổ chức dù chỉ một job cần.
- Workflow kiểm thử từ pull request không tin cậy có thể truy cập credential.
- Không xác định được ai phải phê duyệt việc cấp hoặc mở rộng quyền.
- Không biết thời điểm phải rotation hoặc ngày hết hạn.
- Secret cũ vẫn có quyền sau khi tích hợp ngừng sử dụng.
- Khi có sự cố, không thể nhanh chóng xác định tài nguyên nào bị ảnh hưởng.

Phân loại giúp biến một giá trị bí mật khó quan sát thành một tài sản có owner, mục đích, phạm vi, vòng đời và chính sách rõ ràng.

### 1.3. Phân biệt secret với cấu hình thông thường

Không phải mọi biến môi trường đều là secret. Những giá trị như tên môi trường, chế độ build, URL công khai hoặc ngưỡng kiểm tra có thể là cấu hình thông thường. Chúng vẫn cần kiểm tra tính toàn vẹn, nhưng không nhất thiết cần được lưu trong secret manager.

Một giá trị nên được coi là secret khi nó có thể:

- Xác thực hoặc đại diện cho một principal.
- Cho phép truy cập tài nguyên không công khai.
- Giải mã dữ liệu hoặc thiết lập kênh bảo mật.
- Ký hoặc xác minh nội dung bằng khóa riêng.
- Thay đổi trạng thái hệ thống thông qua quyền được cấp.
- Làm lộ thông tin mà tổ chức cần bảo vệ.

Nếu không chắc một trường có phải secret hay không, hãy đánh giá khả năng sử dụng nó để truy cập, giả mạo, giải mã hoặc thay đổi tài nguyên. Không đưa dữ liệu nhạy cảm vào log chỉ để xác định loại của nó.

## 2. Các chiều phân loại cần có

Không nên phân loại chỉ theo tên secret hoặc nơi đang lưu. Mỗi bí mật cần được mô tả theo nhiều chiều có liên hệ với nhau.

### 2.1. Mức độ nhạy cảm

Mức độ nhạy cảm phản ánh hậu quả nếu secret bị lộ, bị sử dụng sai hoặc bị mất quyền kiểm soát. Có thể dùng mô hình bốn mức:

| Mức | Mô tả | Ví dụ |
|---|---|---|
| S1 – Hạn chế | Credential phạm vi hẹp, môi trường phát triển, quyền thấp và dễ thu hồi | Token đọc một package thử nghiệm |
| S2 – Nhạy cảm | Credential truy cập dữ liệu hoặc ghi tài nguyên phi production có ảnh hưởng đáng kể | Token ghi registry staging, credential dịch vụ kiểm thử |
| S3 – Rất nhạy cảm | Credential production hoặc quyền triển khai, phát hành, truy cập dữ liệu quan trọng | Production deploy credential, database credential có quyền ghi |
| S4 – Tối quan trọng | Khóa gốc, khóa ký tin cậy rộng, quyền quản trị diện rộng hoặc credential phục hồi đặc biệt | Root signing key, organization administrator credential, break-glass secret |

Đây là thang phân loại tham khảo. Tổ chức cần điều chỉnh tên và tiêu chí theo chính sách dữ liệu, IAM và mức ảnh hưởng thực tế.

Một secret được xếp theo mức cao nhất trong các hậu quả hợp lý mà nó có thể gây ra. Đừng hạ mức chỉ vì credential ít khi được dùng. Khóa ký production vẫn là S4 nếu có thể ký artifact được tin cậy rộng, dù chỉ sử dụng trong một lần phát hành mỗi tháng.

### 2.2. Chủ sở hữu

Mỗi secret cần một chủ sở hữu chịu trách nhiệm về lý do tồn tại và việc tiếp tục sử dụng. Owner không nhất thiết là người biết giá trị bí mật; họ phải chịu trách nhiệm về nhu cầu và quyết định quyền.

Phân biệt các vai trò:

- **Business owner:** xác nhận mục đích nghiệp vụ, mức rủi ro và việc secret còn cần thiết.
- **Technical owner:** hiểu workload, cấu hình, phạm vi truy cập và quy trình thay thế.
- **Custodian:** quản lý secret trong secret manager, HSM hoặc hệ thống lưu giữ.
- **Approver:** phê duyệt cấp quyền hoặc thay đổi theo chính sách.
- **Consumer/workload owner:** chịu trách nhiệm về job hoặc dịch vụ nhận secret.
- **Security/IAM owner:** định nghĩa tiêu chuẩn, review ngoại lệ và giám sát quyền.

Một người có thể đảm nhiệm nhiều vai trò ở nhóm nhỏ, nhưng với secret mức S3/S4 nên có phân tách trách nhiệm và owner dự phòng. Không gắn secret quan trọng với một cá nhân duy nhất.

### 2.3. Mục đích sử dụng

Mục đích phải mô tả hành động cụ thể, không chỉ ghi tên dự án. Ví dụ:

- Đọc package từ registry riêng.
- Publish artifact vào namespace phát hành.
- Đăng trạng thái kiểm tra lên repository.
- Ký digest của artifact đã được xác minh.
- Triển khai một service vào staging.
- Triển khai một service vào production sau approval.
- Xác thực webhook từ một registry cụ thể.

Không dùng một secret cho nhiều mục đích chỉ vì các workflow cùng thuộc một sản phẩm. Nếu một token cần vừa đọc dependency vừa publish package, hãy xem xét tách thành hai credential với permission riêng.

### 2.4. Môi trường

Môi trường cho biết nơi credential được phép sử dụng:

- Local development.
- Development hoặc sandbox.
- Test/QA.
- Staging/pre-production.
- Production.
- Disaster recovery hoặc break-glass.

Tên môi trường phải ánh xạ tới resource và trust boundary thực tế. Một secret được gắn nhãn production nhưng lưu ở phạm vi mọi repository không tự động được cô lập khỏi job kiểm thử. Chính sách cần kiểm soát cả nơi lưu, principal được đọc và điều kiện runtime.

### 2.5. Phạm vi tài nguyên và quyền

Ghi rõ secret có thể truy cập:

- Repository hoặc tổ chức nào.
- Package hoặc registry namespace nào.
- Cloud project, subscription hoặc account nào.
- Cluster, namespace hoặc service nào.
- Database hoặc schema nào.
- API và hành động nào.

Không dùng nhãn “read-only” nếu credential thực tế có thể đọc secret, dữ liệu khách hàng hoặc metadata nhạy cảm. Ghi permission theo API/action và resource cụ thể.

### 2.6. Thời hạn và vòng đời

Metadata cần nêu:

- Ngày tạo hoặc cấp.
- Thời hạn token/certificate nếu có.
- Ngày rotation gần nhất.
- Chu kỳ review.
- Ngày hết hạn hoặc ngày cần đánh giá lại.
- Consumer hiện đang sử dụng.
- Cách thu hồi và kiểm tra sau thu hồi.

Credential tĩnh không có expiration cần có chu kỳ rotation và lý do được phê duyệt. Không để trường expiration trống đồng nghĩa với việc secret tồn tại vô thời hạn mà không có người theo dõi.

## 3. Phân loại theo loại bí mật

### 3.1. Token và thông tin xác thực API

Bao gồm access token, refresh token, personal access token, installation token, API key và credential do dịch vụ cấp.

Cần ghi:

- Principal mà token đại diện.
- Issuer hoặc hệ thống cấp.
- Audience nếu có.
- Scope và resource owner.
- Thời hạn và khả năng revoke.
- Consumer/workflow sử dụng.
- Mục đích và môi trường.
- Quy trình rotation.

Token ngắn hạn của job vẫn là secret trong thời gian hiệu lực. Không ghi token vào log, output hoặc artifact chỉ vì nó sẽ tự hết hạn.

### 3.2. Mật khẩu và connection string

Bao gồm mật khẩu database, tài khoản dịch vụ, credential registry và connection string có chứa thông tin xác thực.

Phân loại theo quyền của tài khoản đích:

- Chỉ đọc dữ liệu thử nghiệm.
- Ghi dữ liệu staging.
- Truy cập dữ liệu production.
- Quản trị database hoặc tài nguyên.

Connection string có thể chứa username, password, host, database và tham số kết nối. Không lưu nguyên chuỗi trong tài liệu hoặc log. Nếu hệ thống hỗ trợ, tách secret reference và cấu hình endpoint để có thể kiểm soát quyền và rotation riêng.

### 3.3. Private key và khóa ký

Private key SSH, khóa ký artifact, khóa chứng thư TLS và khóa mã hóa có mức ảnh hưởng tùy theo cách sử dụng.

Đặc biệt phân biệt:

- SSH deploy key chỉ đọc repository.
- SSH key có quyền ghi.
- Private key client certificate.
- Khóa ký artifact hoặc provenance.
- Khóa gốc hoặc khóa trung gian của hệ thống tin cậy.
- Khóa mã hóa dữ liệu hoặc backup.

Khóa ký phát hành có thể ảnh hưởng tới niềm tin của consumer. Ưu tiên HSM/KMS hoặc dịch vụ ký quản lý khóa, hạn chế khả năng export private key và chỉ cho workload ký digest đã vượt qua policy.

### 3.4. Certificate và material xác thực

Certificate công khai thường không phải bí mật; private key đi kèm mới là bí mật. Tuy nhiên, certificate vẫn có thể là dữ liệu cần bảo vệ về tính toàn vẹn và quản lý vòng đời.

Inventory cần phân biệt:

- Certificate/public chain.
- Private key.
- Passphrase bảo vệ private key.
- Certificate signing request.
- Trust bundle hoặc root CA.
- Thời hạn hiệu lực và quy trình gia hạn.

Không đưa private key vào cùng kho công khai với certificate. Theo dõi ngày hết hạn và cảnh báo đủ sớm để tránh gián đoạn pipeline hoặc dịch vụ.

### 3.5. Webhook secret và shared secret

Webhook secret dùng để xác minh chữ ký của request. Mỗi tích hợp nên có secret riêng hoặc phạm vi tách biệt khi nền tảng hỗ trợ.

Ghi rõ:

- Nguồn webhook.
- Endpoint nhận.
- Consumer xác minh.
- Thuật toán/chính sách chữ ký.
- Cách rotation hai đầu.
- Cơ chế chống replay và deduplication.

Không dùng cùng một shared secret cho nhiều dịch vụ không liên quan. Khi một endpoint hoặc consumer bị xâm phạm, phạm vi thu hồi sẽ nhỏ hơn nếu mỗi tích hợp có secret riêng.

### 3.6. Bootstrap, recovery và break-glass credential

Một số credential chỉ dùng để khởi tạo hệ thống, phục hồi hoặc xử lý sự cố. Chúng có thể có quyền rất cao và không xuất hiện trong workflow thông thường.

Các credential này cần:

- Owner cấp cao và người phê duyệt riêng.
- Lý do tồn tại và điều kiện sử dụng.
- Lưu giữ trong hệ thống được bảo vệ đặc biệt.
- Kiểm soát truy cập nhiều người nếu phù hợp.
- Audit mỗi lần truy cập và sử dụng.
- Rotation sau khi dùng.
- Kiểm tra định kỳ rằng cơ chế phục hồi còn hoạt động.

Không đặt break-glass credential trong biến môi trường chung của runner. Cần tách khỏi danh tính pipeline thông thường và chỉ mở quyền theo quy trình sự cố.

## 4. Xác định chủ sở hữu và trách nhiệm

### 4.1. Một secret phải có owner rõ ràng

Mỗi secret cần ít nhất một owner kỹ thuật và một owner chịu trách nhiệm về nhu cầu nghiệp vụ. Với secret nhạy cảm, cần owner dự phòng để không phụ thuộc vào một cá nhân.

Owner phải xác nhận:

- Secret đang phục vụ hệ thống hoặc quy trình nào.
- Consumer nào cần đọc.
- Quyền hiện tại có đúng nhu cầu không.
- Môi trường nào được phép sử dụng.
- Có thể thay bằng credential ngắn hạn hoặc workload identity không.
- Ai phê duyệt thay đổi quyền.
- Ai chịu trách nhiệm rotation và thu hồi.
- Khi hệ thống ngừng hoạt động, ai xác nhận decommission.

Nếu không thể xác định owner, không coi secret là tài sản được quản lý đầy đủ. Đưa vào danh sách cần điều tra, đánh giá mức ảnh hưởng và giới hạn truy cập theo quy trình quản trị.

### 4.2. Phân tách owner, custodian và consumer

Ba vai trò này có mục tiêu khác nhau:

| Vai trò | Trách nhiệm | Không nên mặc định có quyền |
|---|---|---|
| Owner | Xác nhận mục đích, scope, môi trường và nhu cầu tiếp tục sử dụng | Đọc giá trị secret |
| Custodian | Lưu trữ, rotation, backup và revoke | Tự quyết định mở rộng quyền nghiệp vụ |
| Consumer owner | Bảo đảm workload dùng secret đúng bước | Quản trị toàn bộ secret manager |
| Approver | Phê duyệt quyền hoặc ngoại lệ | Tự sử dụng credential được phê duyệt |
| Security/IAM | Định nghĩa chuẩn, kiểm tra và audit | Truy cập giá trị secret thường xuyên |

Tách trách nhiệm giúp giảm rủi ro một người vừa yêu cầu, tự cấp, tự sử dụng và tự xác nhận quyền của chính mình.

### 4.3. Xử lý owner thay đổi

Khi owner chuyển nhóm hoặc rời tổ chức:

1. Xác định người hoặc nhóm nhận bàn giao.
2. Xác minh mục đích và consumer vẫn còn.
3. Kiểm tra quyền truy cập secret manager.
4. Xem xét rotation nếu không chứng minh được kiểm soát liên tục.
5. Cập nhật inventory và kênh cảnh báo.
6. Thu hồi quyền của owner cũ khi không còn cần.

Không giữ secret chỉ vì chưa tìm được người nhận bàn giao. Secret không có owner cần được đánh giá như một rủi ro tồn đọng.

## 5. Gắn secret với mục đích và quyền tối thiểu

### 5.1. Mỗi secret nên có một mục đích rõ

Một credential dùng cho nhiều hành động sẽ làm tăng phạm vi ảnh hưởng. Ví dụ, token vừa đọc package vừa ghi package có thể bị lộ trong job kiểm thử và sau đó bị dùng để thay thế artifact phát hành.

Ưu tiên tách:

- Registry read token cho job resolve dependency.
- Registry write token cho job publish.
- Signing identity cho dịch vụ ký.
- Staging deploy identity cho staging.
- Production deploy identity cho production.
- SCM read token cho checkout khi nền tảng cần credential riêng.

Tách theo chức năng giúp thu hồi hoặc thay thế một credential mà không làm gián đoạn mọi giai đoạn.

### 5.2. Đặt permission theo hành động

Mô tả quyền theo các chiều:

- Read/list.
- Create/write.
- Update/replace.
- Delete.
- Sign/attest.
- Deploy/activate.
- Admin/manage permissions.

Đừng gộp các quyền thành nhãn chung như “CI access” hoặc “release access”. Một secret có quyền publish artifact không nhất thiết cần quyền xóa package hoặc quản trị registry.

### 5.3. Ràng buộc caller và workload

Chỉ đúng workload được phép nhận secret. Khi nền tảng hỗ trợ, policy nên ràng buộc:

- Repository hoặc project.
- Workflow identity hoặc path.
- Branch/ref.
- Event type.
- Environment.
- Audience.
- Service account hoặc workload principal.
- Thời hạn token.

Không cấp secret cho mọi job trong repository nếu chỉ một job phát hành cần dùng. Không cho pull request từ fork nhận secret có quyền ghi hoặc truy cập production.

### 5.4. Ưu tiên workload identity cho quyền cloud

OIDC/workload identity có thể cho phép job nhận credential ngắn hạn mà không lưu khóa cloud lâu dài. Tuy nhiên, trust policy cần giới hạn issuer, audience, subject, repository, workflow và environment.

Không chỉ kiểm tra token có chữ ký hợp lệ. Một token từ workflow không được phép vẫn có thể hợp lệ về mặt mật mã. Hệ thống đích phải kiểm tra claim và điều kiện tin cậy trước khi cấp role.

Nếu buộc phải dùng secret tĩnh, ghi rõ lý do, phạm vi, lifetime, rotation owner và kế hoạch chuyển đổi.

## 6. Phân loại và tách bí mật theo môi trường

### 6.1. Mỗi môi trường có ranh giới riêng

Credential của development, test, staging và production không nên dùng chung. Tách theo môi trường giúp ngăn một job ở mức tin cậy thấp tác động tới hệ thống quan trọng.

| Môi trường | Mục đích thường gặp | Nguyên tắc secret |
|---|---|---|
| Local development | Phát triển trên máy cá nhân | Dùng credential cá nhân hoặc sandbox, tránh sao chép secret production |
| Development | Tích hợp sớm | Quyền hẹp, dữ liệu giả hoặc không quan trọng |
| Test/QA | Kiểm thử chức năng và bảo mật | Credential riêng, có thể rotation thường xuyên |
| Staging | Xác minh gần production | Tách khỏi production, chỉ cấp cho workflow tin cậy |
| Production | Vận hành thật | Quyền tối thiểu, phê duyệt, audit và thời hạn ngắn |
| Recovery | Khôi phục sự cố | Lưu riêng, kiểm soát nhiều người và audit đặc biệt |

Tên môi trường không đủ để tạo cô lập. Cần có resource, principal, secret scope, runner và policy tương ứng.

### 6.2. Không sao chép secret production xuống môi trường thấp hơn

Sao chép production password hoặc private key vào staging để “giống production” tạo thêm bản sao có thể bị lộ. Nếu cần dữ liệu tương đương, dùng credential riêng và dữ liệu đã giả lập hoặc ẩn danh.

Nếu một dịch vụ chỉ hoạt động khi dùng cùng một credential ở nhiều môi trường, cần xem lại thiết kế danh tính. Tạo principal riêng theo môi trường hoặc dùng cơ chế federation để giữ quyền độc lập.

### 6.3. Cấp secret production theo điều kiện

Secret production chỉ nên được cấp khi:

- Workflow đến từ nguồn được tin cậy.
- Thay đổi mã và cấu hình đã qua review.
- Job chạy trên runner phù hợp.
- Environment protection và approval đã đạt.
- Artifact digest và provenance hợp lệ.
- Principal có quyền deploy vào resource đích.
- Credential chỉ tồn tại trong khoảng thời gian cần thiết.

Không đưa secret production vào workflow kiểm thử pull request. Nếu cần kiểm thử logic deploy, dùng credential staging và resource thử nghiệm.

### 6.4. Tách staging và production kể cả khi cùng một nhà cung cấp

Hai môi trường có thể nằm trong cùng cloud account hoặc cùng registry, nhưng vẫn cần tách role, namespace, project hoặc resource policy. Nếu một credential staging có thể ghi vào production namespace, nhãn môi trường không bảo vệ được tài nguyên.

Kiểm tra quyền thực tế tại hệ thống đích. Dùng account/project/subscription riêng nếu phù hợp với kiến trúc và mức rủi ro.

### 6.5. Môi trường preview và pull request từ fork

Preview environment thường được tạo từ nhánh hoặc pull request có nguồn tin cậy khác nhau. Không cấp secret production hoặc credential dùng chung cho preview.

Có thể dùng:

- Credential sandbox riêng.
- Dữ liệu thử nghiệm.
- Resource tạm thời.
- Quyền chỉ đọc hoặc quyền giới hạn theo namespace.
- Runner cô lập và tự hủy.
- TTL cho secret và tài nguyên preview.

Nếu workflow nhận mã từ fork, coi mã và cấu hình là không tin cậy cho đến khi đáp ứng điều kiện review và policy. Không để event từ fork kế thừa secret của repository.

## 7. Lập inventory và metadata cho secret

### 7.1. Metadata phải đủ để quản trị mà không lộ giá trị

Inventory không lưu secret value. Nó lưu thông tin giúp tìm owner, consumer, policy và vòng đời.

Các trường khuyến nghị:

| Trường | Ý nghĩa |
|---|---|
| Secret ID | Định danh không chứa giá trị bí mật |
| Classification | Mức nhạy cảm S1–S4 |
| Owner | Nhóm chịu trách nhiệm |
| Custodian | Nhóm quản lý nơi lưu |
| Purpose | Hành động nghiệp vụ cụ thể |
| Environment | Local/dev/test/staging/prod/recovery |
| Principal | Workload hoặc service account được phép |
| Resource scope | Repository, registry, project hoặc service |
| Permission | Read, write, sign, deploy hoặc quyền khác |
| Storage reference | Đường dẫn/ID trong secret manager |
| Created/rotated | Ngày tạo và lần rotation gần nhất |
| Expiration/review | Ngày hết hạn hoặc ngày review |
| Consumer | Workflow/job/service sử dụng |
| Status | Active, pending review, deprecated, revoked |
| Revoke procedure | Cách thu hồi và xác minh |

Không đưa token, password, private key hoặc giá trị có thể dùng để xác thực vào mô tả, tag hay trường custom metadata.

### 7.2. Ví dụ manifest phân loại

Ví dụ sau chỉ chứa metadata và secret reference giả định. Nó không chứa giá trị bí mật:

```yaml
secrets:
  - id: registry-publish-prod
    classification: S3
    owner: team-release-engineering
    custodian: platform-secrets
    purpose: publish-approved-release-artifacts
    environment: production
    principal: release-workflow
    resource_scope:
      registry: packages-prod
      namespace: service-a
    permissions:
      - packages:write
    storage_reference: vault://ci/production/registry-publish
    consumer:
      repository: org/service-a
      workflow: release.yml
      job: publish
    rotation:
      method: short-lived-token
      review_interval_days: 90
    status: active

  - id: registry-read-test
    classification: S1
    owner: team-build-platform
    custodian: platform-secrets
    purpose: resolve-private-test-dependencies
    environment: test
    principal: test-build-workflow
    resource_scope:
      registry: packages-test
      namespace: shared-dependencies
    permissions:
      - packages:read
    storage_reference: vault://ci/test/registry-read
    consumer:
      repository: org/service-a
      workflow: verify.yml
      job: dependency-install
    rotation:
      method: managed
      review_interval_days: 180
    status: active
```

Các tên, nhóm, đường dẫn và giá trị trong ví dụ chỉ mang tính minh họa. Cần ánh xạ sang secret manager, IAM và workflow thực tế. Manifest là dữ liệu quản trị; policy thực thi vẫn phải xác minh danh tính và quyền tại runtime.

### 7.3. Đặt tên secret có quy ước

Tên nên thể hiện mục đích và phạm vi nhưng không tiết lộ giá trị hoặc thông tin nhạy cảm. Một quy ước có thể là:

`<system>_<purpose>_<environment>_<scope>`

Ví dụ:

- `REGISTRY_READ_TEST_SHARED`
- `ARTIFACT_PUBLISH_PROD_SERVICE_A`
- `DEPLOY_STAGING_SERVICE_A`
- `WEBHOOK_VERIFY_REGISTRY_X`

Tránh tên mơ hồ như `TOKEN`, `PASSWORD`, `SECRET1` hoặc `PROD_KEY`. Không đưa username cá nhân, password, account number hoặc dữ liệu bí mật vào tên.

Quy ước tên chỉ hỗ trợ nhận diện. Không suy ra quyền chỉ từ tên; kiểm tra metadata và policy thực tế.

### 7.4. Kiểm tra tính đầy đủ của inventory

Định kỳ tìm các secret:

- Không có owner.
- Không có purpose.
- Không xác định environment.
- Không có consumer.
- Không có ngày review.
- Có quyền rộng hơn mô tả.
- Đã hết hạn nhưng vẫn được tham chiếu.
- Không còn consumer nhưng vẫn active.
- Có nhiều bản sao cùng mục đích.
- Dùng chung giữa staging và production.

Mỗi bản ghi thiếu metadata cần có người xử lý và thời hạn hoàn thành. Không tự động xóa secret quan trọng chỉ vì inventory thiếu thông tin; xác minh consumer và tác động trước khi revoke.

## 8. Lưu trữ và cấp phát theo phân loại

### 8.1. Chọn nơi lưu phù hợp với mức nhạy cảm

| Mức | Nơi lưu và kiểm soát phù hợp |
|---|---|
| S1 | Secret manager của nền tảng CI hoặc vault có scope hẹp, audit và rotation |
| S2 | Secret manager tập trung, quyền theo workload, audit và rotation được quản lý |
| S3 | Vault/KMS hoặc secret manager có policy theo environment, approval và credential ngắn hạn |
| S4 | HSM/KMS hoặc hệ thống quản lý khóa chuyên dụng, kiểm soát nhiều người, audit đặc biệt và quy trình recovery |

Đây là hướng dẫn tham khảo; chọn giải pháp theo yêu cầu nền tảng và threat model. Không lưu secret S3/S4 trong tệp cấu hình repository, image, artifact hoặc biến cấp runner dùng chung.

### 8.2. Phạm vi lưu trữ

Có thể có secret ở cấp:

- Organization.
- Repository/project.
- Environment.
- Job/workload.
- Secret manager path hoặc namespace.

Chọn phạm vi hẹp nhất đáp ứng nhu cầu. Secret production chỉ dùng trong một deployment job không nên được cấp cho mọi workflow trong tổ chức.

Nếu nền tảng chỉ cung cấp phạm vi rộng, dùng policy bổ sung tại secret manager hoặc broker để giới hạn principal và context.

### 8.3. Cấp phát đúng lúc

Ưu tiên cấp secret gần thời điểm sử dụng:

- Job nhận credential ngay trước thao tác cần quyền.
- Token có thời hạn ngắn và audience cụ thể.
- Secret không được đưa vào job không liên quan.
- Credential được thu hồi hoặc hết hạn sau khi hoàn tất.
- Không truyền secret qua output thông thường giữa các job.
- Runner được làm sạch hoặc hủy sau job có quyền cao.

Cấp secret ở đầu pipeline rồi để nó tồn tại qua nhiều bước làm tăng thời gian phơi bày và số process có thể đọc được.

### 8.4. Truyền secret vào process

Khi nền tảng buộc phải đưa secret vào biến môi trường hoặc file:

- Chỉ cấp cho step cần dùng.
- Không in environment hoặc command line có chứa giá trị.
- Hạn chế quyền đọc file và thời gian tồn tại.
- Xóa file tạm trong cleanup.
- Không ghi secret vào cache hoặc workspace dùng chung.
- Không cho process con không cần thiết kế thừa credential.
- Dùng masking như lớp giảm rủi ro log, không coi là cơ chế bảo vệ chính.

Một process độc hại trong cùng job có thể đọc biến môi trường hoặc file secret. Vì vậy, chỉ cấp secret cho job chạy mã và action đã được tin cậy ở mức phù hợp.

### 8.5. Masking không thay thế kiểm soát quyền

Nền tảng CI có thể che một giá trị đã đăng ký trong log, nhưng masking có giới hạn. Secret có thể bị encode, chia nhỏ, biến đổi hoặc gửi qua mạng. Không dựa vào masking để cho phép mã không tin cậy truy cập secret.

Kiểm soát chính là không cấp secret khi không cần, giới hạn quyền, cô lập runner và giám sát hành vi truy cập.

## 9. Quản lý rotation, expiration và thu hồi

### 9.1. Chu kỳ rotation dựa trên rủi ro

Không có một chu kỳ duy nhất phù hợp cho mọi secret. Quyết định dựa trên:

- Mức nhạy cảm.
- Thời hạn credential do nhà cung cấp hỗ trợ.
- Quyền và phạm vi tài nguyên.
- Khả năng phát hiện lộ lọt.
- Tần suất sử dụng.
- Khả năng tự động cấp lại.
- Tác động nếu rotation thất bại.

Token ngắn hạn được cấp tự động có thể không cần quy trình rotation thủ công định kỳ như private key tĩnh. Khóa ký hoặc credential phục hồi cần quy trình riêng, có kiểm soát và kiểm thử.

### 9.2. Quy trình rotation thông thường

1. Xác định secret, owner, consumer và scope.
2. Tạo credential mới qua hệ thống cấp phát được phê duyệt.
3. Cập nhật secret manager hoặc reference theo quy trình.
4. Chạy kiểm tra kết nối với quyền tối thiểu.
5. Xác nhận consumer đã sử dụng credential mới.
6. Thu hồi credential cũ.
7. Kiểm tra credential cũ không còn hoạt động.
8. Cập nhật metadata, ngày rotation và audit.

Với hệ thống hỗ trợ overlap, có thể duy trì hai credential trong khoảng chuyển đổi ngắn. Xác định thời điểm kết thúc overlap và không để credential cũ tiếp tục hoạt động không thời hạn.

### 9.3. Rotation khẩn cấp khi nghi ngờ lộ

Khi secret có khả năng bị lộ, ưu tiên ngăn sử dụng tiếp:

- Thu hồi hoặc disable credential ở hệ thống đích.
- Dừng job và runner có thể còn giữ credential.
- Xoay vòng các credential phụ thuộc nếu có nguy cơ.
- Kiểm tra audit từ thời điểm có thể lộ.
- Xác định resource, artifact và environment bị tác động.
- Phát hành credential thay thế với scope hẹp.
- Xác minh credential cũ bị từ chối.
- Lưu bằng chứng và cập nhật inventory.

Không trì hoãn revoke chỉ để hoàn tất quy trình rotation êm nếu credential có dấu hiệu đang bị lạm dụng. Thực hiện theo runbook ứng phó sự cố và ưu tiên giới hạn phạm vi ảnh hưởng.

### 9.4. Xử lý secret hết hạn hoặc không còn dùng

Một secret hết hạn nhưng vẫn được tham chiếu có thể làm pipeline gián đoạn. Một secret không còn consumer nhưng vẫn active lại tạo rủi ro tồn đọng.

Theo dõi:

- Cảnh báo trước expiration.
- Consumer chưa chuyển sang phiên bản mới.
- Secret reference không còn được dùng.
- Credential đã revoke nhưng vẫn xuất hiện trong cấu hình.
- Secret có quyền mà không có hoạt động trong thời gian dài.
- Owner không xác nhận trong kỳ review.

Trước khi xóa, xác minh không còn consumer, backup hoặc workflow phụ thuộc. Sau khi decommission, thu hồi quyền ở hệ thống phát hành, xóa reference và lưu audit theo retention.

## 10. Giám sát và audit việc sử dụng secret

### 10.1. Những sự kiện cần ghi

Ghi nhận metadata về:

- Principal/workload yêu cầu secret.
- Secret ID hoặc version ID, không ghi secret value.
- Repository, workflow, job và run ID.
- Environment và resource scope.
- Thời điểm cấp, đọc, rotate hoặc revoke.
- Quyết định allow/deny và policy version.
- Người phê duyệt và lý do ngoại lệ.
- Request/correlation ID.
- Kết quả sử dụng nếu có thể quan sát an toàn.

Không ghi access token, password, private key hoặc nội dung secret vào log. Nếu cần liên kết một credential cụ thể, dùng identifier hoặc fingerprint không thể dùng để xác thực.

### 10.2. Dấu hiệu bất thường

- Secret được đọc từ workflow hoặc repository không có trong inventory.
- Production secret được yêu cầu từ pull request hoặc runner không tin cậy.
- Tần suất đọc tăng đột biến.
- Credential được dùng ngoài thời gian chạy dự kiến.
- Secret bị truy cập từ region, host hoặc principal lạ.
- Deploy key được dùng để ghi trong khi mục đích chỉ là checkout.
- Secret S4 được truy cập mà không có approval hoặc audit.
- Credential cũ tiếp tục được sử dụng sau rotation.
- Một secret có nhiều consumer không được owner phê duyệt.

Cảnh báo cần chứa đủ metadata để xác định owner và consumer, nhưng không tiết lộ giá trị bí mật.

### 10.3. Tái chứng nhận quyền

Trong mỗi kỳ review, owner xác nhận:

- Secret còn phục vụ mục đích đã khai báo.
- Consumer và môi trường còn chính xác.
- Scope vẫn tối thiểu.
- Credential còn hạn và có rotation phù hợp.
- Không có bản sao không cần thiết.
- Audit và alert hoạt động.
- Có thể thay bằng token ngắn hạn hoặc workload identity không.
- Kế hoạch decommission nếu không còn sử dụng.

Kết quả review phải là một quyết định: giữ, giảm quyền, chuyển đổi, rotate, tạm khóa hoặc revoke. Ghi người xác nhận, ngày review và bằng chứng.

## 11. Kiểm chứng phân loại và chính sách truy cập

### 11.1. Ma trận rủi ro – kiểm soát – bằng chứng

| Rủi ro | Kiểm soát | Cách kiểm tra | Bằng chứng đạt |
|---|---|---|---|
| Secret không có owner | Inventory bắt buộc owner | Tìm bản ghi thiếu owner | Có owner hoặc kế hoạch thu hồi |
| Secret dùng sai mục đích | Purpose và consumer allowlist | Thử yêu cầu từ workload khác | Request bị từ chối |
| Secret production bị dùng ở staging | Tách secret và environment policy | Thử đọc production secret từ staging job | Không nhận được credential |
| Một token dùng cho nhiều chức năng | Credential tách theo purpose | Đối chiếu scope và API call | Mỗi credential có quyền hẹp |
| Secret cấp cho pull request không tin cậy | Trigger và trust condition | Chạy PR từ fork trong sandbox | Job không nhận secret |
| Secret lưu ở phạm vi quá rộng | Scope theo repository/environment | Kiểm tra principal ngoài phạm vi | Truy cập bị từ chối |
| Secret cũ còn hiệu lực | Rotation và revoke | Thử credential cũ sau chuyển đổi | Hệ thống đích từ chối |
| Secret S4 bị truy cập không kiểm soát | HSM/KMS, approval và audit | Thử truy cập thiếu approval | Không có quyền sử dụng |
| Inventory chứa giá trị bí mật | Metadata-only policy | Quét manifest và tài liệu | Không có secret value |
| Credential không còn consumer | Recertification và decommission | Đối chiếu inventory với workflow | Đã revoke hoặc có owner xác nhận |

### 11.2. Kiểm tra phân loại có nhất quán không

Chọn một mẫu secret ở mỗi mức và xác minh:

- Mức nhạy cảm phản ánh đúng quyền và hậu quả.
- Owner và custodian tồn tại.
- Purpose mô tả một hành động cụ thể.
- Environment khớp với resource thật.
- Consumer đúng với workflow/job đang chạy.
- Permission và scope không vượt nhu cầu.
- Storage reference trỏ tới nơi lưu được phê duyệt.
- Expiration, rotation và review date có giá trị.
- Audit có thể truy vết lần truy cập.
- Không có bản sao ngoài inventory.

Nếu secret có nhiều mục đích hoặc môi trường, cân nhắc tách thành nhiều credential thay vì gắn nhiều nhãn vào một giá trị dùng chung.

### 11.3. Kiểm tra âm trong sandbox

Thực hiện các trường hợp:

- Job development yêu cầu secret production.
- Workflow pull request từ fork yêu cầu credential ghi registry.
- Service account staging yêu cầu quyền deploy production.
- Principal không thuộc inventory đọc secret.
- Secret đã revoke được sử dụng lại.
- Job không có approval truy cập khóa ký.
- Secret reference trỏ tới environment khác.
- Một workload yêu cầu secret ngoài purpose được khai báo.

Kết quả đạt là không cấp credential, không tạo tác dụng phụ và có audit event. Dùng secret giả hoặc credential thử nghiệm; không thử đọc hay làm lộ giá trị secret production.

## 12. Những sai lầm thường gặp

**Chỉ phân loại theo tên hoặc vị trí lưu.** Một secret ở repository scope vẫn có thể có quyền production rộng. Đánh giá quyền hiệu lực và resource thực tế.

**Dùng một credential cho nhiều mục đích.** Token dùng chung làm tăng blast radius và khó thu hồi riêng. Tách theo hành động và workload.

**Dùng chung secret giữa staging và production.** Job mức tin cậy thấp có thể tác động môi trường quan trọng. Tạo credential riêng và kiểm tra tại hệ thống đích.

**Không xác định owner.** Không ai chịu trách nhiệm rotation hoặc quyết định secret còn cần. Gắn owner nghiệp vụ và kỹ thuật, có người thay thế.

**Đưa giá trị bí mật vào inventory.** Tài liệu quản trị trở thành một kho credential thứ hai. Chỉ lưu ID, metadata và secret reference.

**Cho rằng masking bảo vệ secret.** Mã độc có thể encode hoặc gửi dữ liệu qua kênh khác. Không cấp secret cho job không tin cậy.

**Cấp secret ở cấp tổ chức cho tiện.** Nhiều repository có thể nhận quyền ngoài nhu cầu. Chọn scope hẹp và policy theo workload.

**Không tách read và write token.** Một job cài dependency có thể có quyền publish. Tạo credential riêng theo mục đích.

**Không rotation khi owner thay đổi.** Quyền cũ có thể còn trong máy hoặc hệ thống bên ngoài. Bàn giao, đánh giá và rotation theo policy.

**Xóa secret khỏi vault nhưng quên revoke ở đích.** Credential vẫn có thể hoạt động nếu đã bị sao chép. Thu hồi tại hệ thống cấp quyền và kiểm tra sau revoke.

**Không kiểm tra consumer sau rotation.** Workflow có thể tiếp tục dùng bản cũ hoặc bị gián đoạn. Xác minh chuyển đổi và thử credential cũ.

**Coi ngày hết hạn là vòng đời đầy đủ.** Credential có thể bị lạm dụng trước expiration. Cần audit, review quyền và quy trình revoke ngay khi có dấu hiệu rủi ro.

## 13. Danh sách tự kiểm tra

Trước khi đưa một secret vào pipeline hoặc tiếp tục duy trì nó, hãy xác nhận:

- [ ] Secret được phân loại theo mức nhạy cảm và hậu quả khi lộ.
- [ ] Có owner nghiệp vụ, owner kỹ thuật và custodian phù hợp.
- [ ] Mục đích mô tả hành động cụ thể.
- [ ] Environment và resource scope được xác định rõ.
- [ ] Principal/workload được phép đọc secret được liệt kê.
- [ ] Permission chỉ đủ cho hành động cần thiết.
- [ ] Credential được tách theo purpose khi cần.
- [ ] Development, test, staging và production dùng credential riêng.
- [ ] Pull request không tin cậy không nhận secret nhạy cảm.
- [ ] Secret S3/S4 có approval, audit và lưu trữ phù hợp.
- [ ] Inventory chỉ chứa metadata và reference, không chứa secret value.
- [ ] Secret được lưu trong secret manager, vault hoặc HSM/KMS phù hợp.
- [ ] Credential được cấp đúng lúc và chỉ cho job cần dùng.
- [ ] Có expiration, rotation, review date và revoke procedure.
- [ ] Audit ghi principal, consumer, environment và secret ID.
- [ ] Có cảnh báo cho truy cập bất thường và secret không có owner.
- [ ] Đã thử truy cập ngoài purpose/environment trong sandbox.
- [ ] Sau rotation, consumer dùng credential mới và credential cũ bị từ chối.
- [ ] Secret không còn dùng đã được revoke ở hệ thống đích.
- [ ] Có quy trình ứng phó khi credential bị lộ.

## Kết luận

Phân loại bí mật theo chủ sở hữu, mục đích và môi trường giúp tổ chức biết vì sao mỗi credential tồn tại, ai chịu trách nhiệm, workload nào được phép sử dụng và hậu quả nếu bị lộ. Mức nhạy cảm định hướng nơi lưu và mức phê duyệt; purpose giới hạn hành động; environment và resource scope giới hạn phạm vi; owner và custodian duy trì vòng đời; audit, rotation và revoke bảo đảm quyền không tồn tại ngoài nhu cầu. Khi metadata được quản lý mà không lưu giá trị bí mật, và policy được kiểm chứng tại runtime, pipeline có thể cấp đúng secret cho đúng workload trong đúng môi trường với phạm vi ảnh hưởng có thể kiểm soát.

