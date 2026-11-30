# Quản lý vòng đời AccessKey và thu hồi quyền trên Alibaba Cloud

## 1. Mục tiêu bài học và bối cảnh

Trong hệ thống vận hành trên **Alibaba Cloud**, một dịch vụ Spring Boot có thể gọi OSS để tải tài liệu, công cụ triển khai có thể quản lý ECS/VPC và tác vụ định kỳ có thể truy cập cơ sở dữ liệu hoặc dịch vụ sự kiện. Mỗi yêu cầu API phải được xác thực bằng một danh tính và có quyền phù hợp. Nếu một ứng dụng lưu **AccessKey** trực tiếp trong mã nguồn hoặc dùng chung một khóa không được xoay vòng, việc lộ khóa có thể cho phép bên ngoài gọi API dưới danh tính của ứng dụng đó.

**Resource Access Management (RAM)** quản lý danh tính và phân quyền truy cập tài nguyên Alibaba Cloud. Trong phạm vi module **CLOUD_PROVIDERS_ALIBABA**, bài học này tập trung vào hai công việc vận hành thường xuyên:

1. **Quản lý vòng đời AccessKey:** kiểm soát từ khi xác định nhu cầu, cấp phát, lưu giữ, sử dụng, giám sát, xoay vòng đến vô hiệu hóa và xóa.
2. **Thu hồi quyền truy cập:** ngừng hiệu lực của một credential hoặc loại bỏ quyền mà một user, group, role hay phiên truy cập đang có; xác minh kết quả và xử lý rủi ro phiên còn tồn tại.

Sau bài học, người học có thể thiết kế quy trình xoay vòng có kiểm thử, xử lý khóa bị lộ, phân biệt vô hiệu hóa khóa với gỡ quyền RAM và lựa chọn credential tạm thời cho ECS, container, serverless, hệ thống CI/CD hay tích hợp sự kiện. Những kỹ năng này hỗ trợ xây dựng hạ tầng **an toàn, có khả năng mở rộng, giám sát được và kiểm soát chi phí**.

## 2. AccessKey là gì và vì sao cần quản lý vòng đời?

### 2.1. Thành phần của một credential API

Một **AccessKey pair** dài hạn thường có hai phần:

- **AccessKey ID:** định danh của cặp khóa, được gửi kèm yêu cầu để dịch vụ nhận biết credential đang được dùng.
- **AccessKey Secret:** bí mật dùng để tạo chữ ký xác thực yêu cầu API; phải bảo vệ như mật khẩu có quyền thao tác tài nguyên.

Cặp khóa thường gắn với một **RAM user** hoặc loại chủ thể được Alibaba Cloud hỗ trợ. Khóa chỉ chứng minh danh tính; thao tác có được thực hiện hay không còn tùy thuộc **RAM permission policies, giới hạn có hiệu lực và chính sách của dịch vụ đích**.

**Security Token Service (STS)** có thể cấp **temporary credentials**, thường gồm AccessKey ID, AccessKey Secret và Security Token kèm thời hạn. Credentials này không tương đương một AccessKey dài hạn cần xoay vòng thủ công: chúng được cấp theo phiên, có hạn sử dụng và cần cơ chế tự làm mới.

| Loại thông tin xác thực | Thời hạn và cách dùng | Rủi ro đặc trưng | Hướng ưu tiên |
| --- | --- | --- | --- |
| AccessKey dài hạn của tài khoản Alibaba Cloud chính | Gắn với tài khoản có phạm vi quyền rất lớn | Lộ khóa có thể ảnh hưởng rộng | Tránh tạo và sử dụng cho ứng dụng, công cụ tự động |
| AccessKey dài hạn của RAM user | Tồn tại cho đến khi bị vô hiệu hóa/xóa hoặc thay đổi theo quản trị | Dễ tồn tại lâu trong pipeline, máy chủ, biến môi trường | Chỉ dùng khi chưa có cơ chế danh tính tạm thời phù hợp; giới hạn quyền |
| Credentials STS của RAM role | Có hạn phiên, thường được SDK/runtime cấp mới khi cần | Token vẫn nhạy cảm trong thời gian còn hiệu lực; role quá rộng vẫn nguy hiểm | Ưu tiên cho workload, truy cập liên tài khoản và federation nếu được hỗ trợ |
| Mật khẩu console/MFA | Dùng cho xác thực đăng nhập người dùng | Bị đánh cắp phiên, lừa đảo đăng nhập | Quản lý riêng; không nhầm với AccessKey API |

**MFA cho đăng nhập console không tự động bảo vệ những API call đã ký bằng AccessKey bị lộ.** Việc ngừng rủi ro API phải được thực hiện trên credential, quyền hoặc các lớp kiểm soát phù hợp.

### 2.2. Phân biệt bốn hành động quan trọng

| Hành động | Tác động trực tiếp | Điểm cần nhớ |
| --- | --- | --- |
| Vô hiệu hóa AccessKey (Disable / Inactive) | Ngăn khóa dài hạn đó tiếp tục được dùng để xác thực yêu cầu mới khi trạng thái có hiệu lực | Danh tính RAM user và các quyền khác vẫn tồn tại |
| Xóa AccessKey | Loại bỏ vĩnh viễn cặp khóa khỏi cấu hình quản trị | Phải thay thế phụ thuộc trước khi xóa theo quy trình thường |
| Gỡ/sửa permission policy hoặc group membership | Thay đổi tập quyền của user, group hoặc role | AccessKey vẫn có thể hợp lệ cho các hành động khác còn được cho phép |
| Thay đổi trust policy/gỡ liên kết role | Hạn chế chủ thể hoặc workload có thể tiếp tục nhận role | Cần xét cả các temporary credentials đã cấp và thời gian hiệu lực |

Vì vậy, **vô hiệu hóa AccessKey** và **thu hồi quyền RAM** không phải cùng một thao tác. Nếu chỉ tháo policy đọc OSS, người sở hữu khóa có thể vẫn gọi những API khác mà danh tính còn quyền. Nếu chỉ xóa AccessKey, các cách truy cập còn lại của RAM user hoặc những phiên role đã cấp cần được đánh giá riêng.

## 3. Vòng đời chuẩn của một AccessKey

Một hệ thống quản trị credential nên nhìn AccessKey như tài sản có người chịu trách nhiệm, mục đích và thời hạn, không phải chuỗi bí mật được cấp một lần rồi quên.

~~~mermaid
flowchart LR
    A[Đề xuất nhu cầu] --> B[Phê duyệt phạm vi]
    B --> C[Tạo AccessKey]
    C --> D[Lưu giữ an toàn]
    D --> E[Sử dụng và giám sát]
    E --> F{Đến kỳ xoay vòng hoặc đổi nhu cầu?}
    F -- Xoay vòng --> G[Tạo credential thay thế]
    G --> H[Cập nhật các consumer]
    H --> I[Kiểm thử rồi vô hiệu hóa khóa cũ]
    I --> J[Xóa khóa cũ khi an toàn]
    F -- Không còn nhu cầu --> K[Ngừng consumer và thu hồi]
    K --> J
    J --> L[Cập nhật inventory / lưu bằng chứng]
~~~

Trong tình huống **nghi lộ khóa**, ưu tiên vô hiệu hóa credential bị ảnh hưởng ngay theo runbook ứng cứu, không chờ hoàn thành quy trình chuyển đổi thông thường.

### 3.1. Giai đoạn xác định nhu cầu

Trước khi tạo khóa, phải trả lời:

1. Chủ thể gọi API là **con người, ứng dụng, máy ảo, container, serverless hay công cụ CI/CD**?
2. Có hỗ trợ RAM role, STS, federation hoặc cơ chế **workload identity** thay cho khóa dài hạn không?
3. Cần những **Action/Resource** nào trong RAM; môi trường nào (**dev, staging, prod**) và tài khoản nào?
4. Người chịu trách nhiệm vận hành là ai; nơi nào lưu secret; ứng dụng nào phụ thuộc?
5. Có thể xác định **thời điểm đánh giá lại nhu cầu**, quy trình thu hồi và cách xử lý khi khóa mất hiệu lực không?

Nếu workload chạy trên ECS, nên đánh giá **instance RAM role** trước. Với ACK hoặc dịch vụ serverless, chọn cơ chế role/credential phù hợp sản phẩm và SDK đang dùng. Một khóa dài hạn chỉ nên là ngoại lệ đã được giải thích.

### 3.2. Giai đoạn cấp phát

Với một RAM user thực sự cần AccessKey:

- Tạo danh tính RAM user riêng cho phạm vi sử dụng có thể truy vết; tránh chia sẻ một user giữa nhiều hệ thống độc lập.
- Gán **custom policy** giới hạn hành động và tài nguyên, kiểm tra cả các quyền quản trị RAM và các đường leo thang đặc quyền.
- Tạo AccessKey bằng giao diện hoặc API quản lý được cấp quyền; ghi nhận **AccessKey ID, chủ sở hữu, mục đích, nơi dùng, thời điểm tạo và kỳ đánh giá** vào inventory an toàn.
- Lưu **AccessKey Secret** ngay khi được tạo vào cơ chế quản lý bí mật được chấp thuận. Không kỳ vọng có thể đọc lại bí mật từ console ở lần sau.
- Không gửi secret bằng chat, ticket, email, tệp chia sẻ công cộng, lệnh shell bị ghi lịch sử hoặc nhật ký pipeline.

Khả năng tạo đồng thời bao nhiêu cặp AccessKey, trạng thái và thao tác quản trị cụ thể có thể tùy loại danh tính và phiên bản dịch vụ. **Kiểm tra giới hạn hiện hành** trước khi thiết kế vòng xoay có thời gian tồn tại song song hai khóa.

### 3.3. Giai đoạn lưu trữ và phân phối

Lựa chọn điển hình là kho bí mật có kiểm soát truy cập, chẳng hạn **Secrets Manager** của Alibaba Cloud KMS khi phù hợp. Kho lưu trữ phải có quyền đọc giới hạn theo workload, ghi nhật ký truy cập, chính sách mã hóa, lịch đánh giá và cơ chế triển khai ứng dụng nhận giá trị mới.

Tránh các vị trí dễ lộ:

- File cấu hình đưa lên Git, image container, JAR hoặc Dockerfile.
- File môi trường được sao lưu, chia sẻ hoặc ghi vào artifact build mà không kiểm soát.
- Biến môi trường bị in ra khi bật chế độ debug hay xuất báo cáo sự cố.
- Tham số truy vấn URL, stdout/stderr, log exception và telemetry chứa nguyên secret.
- Một khóa chung cho nhiều dịch vụ làm khó khoanh vùng khi cần thu hồi.

**Biến môi trường** có thể là kênh truyền cấu hình trong một số nền tảng, nhưng không tự trở thành kho bí mật an toàn; cần đánh giá ai có quyền xem biến, bản sao tiến trình, bản ghi CI/CD và cơ chế thay đổi giá trị.

### 3.4. Giai đoạn sử dụng và giám sát

Ứng dụng dùng SDK/credential provider chính thức phù hợp, giao tiếp qua TLS, giới hạn quyền mạng và không xây dựng logic ký yêu cầu riêng nếu không cần. Cần quan sát:

- Hoạt động API của principal và AccessKey ID khi dịch vụ ghi nhận.
- Hành động nhạy cảm như tạo tài nguyên, thay đổi policy, gán role, đọc/xóa dữ liệu, tạo khóa khác.
- Đột biến số lượng yêu cầu, lỗi xác thực/ủy quyền, truy cập bất thường từ địa chỉ hoặc vùng không mong đợi.
- Credential cũ không rõ owner, khóa ít dùng hoặc không còn dùng nhưng vẫn Active.
- Ứng dụng còn phụ thuộc khóa cũ sau khi đã triển khai khóa mới.

**ActionTrail** và cơ chế audit liên quan có thể hỗ trợ điều tra thao tác API; khả năng hiển thị principal, AccessKey ID, log theo dịch vụ và thời gian lưu tùy cấu hình. Chỉ ghi metadata cần thiết; tuyệt đối không log AccessKey Secret hoặc STS Security Token.

## 4. Kiểm kê credential: điều kiện để thu hồi an toàn

Không thể xoay vòng chắc chắn nếu không biết khóa đang được ai sử dụng. Mỗi cặp khóa dài hạn nên có một bản ghi inventory tối thiểu:

| Trường | Ví dụ minh họa | Tại sao cần |
| --- | --- | --- |
| Credential ID | ID đã che bớt, chẳng hạn AKID-...-7X2 | Đối chiếu audit; không chứa secret |
| Principal | RAM user: svc-legacy-report | Xác định danh tính chịu quyền |
| Owner | Nhóm tích hợp báo cáo | Người nhận cảnh báo và quyết định |
| Môi trường | production | Tránh nhầm với dev |
| Hệ thống tiêu thụ | Job report trên máy chủ bên ngoài cloud | Biết nơi phải cập nhật khóa |
| Quyền | OSS GetObject với bucket/prefix cụ thể | Đánh giá quyền tối thiểu |
| Lưu trữ | Secrets Manager / kho bí mật được phê duyệt | Tìm nơi quản lý giá trị mới |
| Trạng thái | Active / Inactive / đã xóa | Theo dõi vòng đời |
| Ngày tạo, kỳ đánh giá | Theo hồ sơ thực tế | Lập lịch kiểm tra/xoay vòng |
| Quy trình thay thế | Runbook và người trực | Phục hồi khi deploy lỗi |
| Bằng chứng sử dụng | Log/audit và ngày kiểm tra cuối | Xác định khóa thực sự không còn dùng |

Inventory **không được chứa AccessKey Secret**. Nếu cần ghi AccessKey ID đầy đủ trong hệ thống quản trị nội bộ, cũng phải kiểm soát quyền xem và không chuyển nó thành nơi lưu credential hoàn chỉnh.

Một lỗi phổ biến là tạo khóa cho một script nhỏ rồi không ghi tên hệ thống sở hữu; vài tháng sau không ai dám vô hiệu hóa vì sợ gián đoạn. Ghi nhận consumer từ đầu giúp việc thu hồi có thể kiểm chứng.

## 5. Xoay vòng AccessKey khi hệ thống đang hoạt động

**Rotation** thay credential đang sử dụng bằng credential mới mà vẫn giữ chức năng nghiệp vụ. Với hệ thống production, hãy tách bạch **đưa khóa mới vào dùng** và **vô hiệu hóa/xóa khóa cũ**.

### 5.1. Chuẩn bị

1. Xác nhận khóa cũ thuộc RAM user nào, đang Active hay Inactive, có policy nào và có bao nhiêu consumer.
2. Kiểm tra giới hạn số AccessKey cùng tồn tại và khả năng tạo khóa thay thế trước khi vô hiệu hóa khóa hiện tại.
3. Lập danh sách máy chủ, bản sao ứng dụng, worker, cron job, CI/CD, tool quản trị và môi trường recovery.
4. Xác định cách ứng dụng **đọc lại secret**: tải cấu hình mỗi lần khởi động, refresh theo phiên hay cần restart/rollout.
5. Xác định bài kiểm thử API thành công, bài kiểm thử Deny, biểu đồ lỗi xác thực, người chịu trách nhiệm và rollback.
6. Chọn cửa sổ triển khai nếu hệ thống không có cơ chế thay đổi secret không gián đoạn.

### 5.2. Quy trình overlap có kiểm soát

~~~mermaid
sequenceDiagram
    participant A as Quản trị RAM
    participant S as Kho bí mật
    participant W as Workload / các consumer
    participant API as Dịch vụ Alibaba Cloud
    A->>A: Tạo AccessKey mới cho principal được phép
    A->>S: Lưu secret mới / phiên bản mới
    S-->>W: Phân phối theo cơ chế an toàn
    W->>API: Gọi thử API bằng credential mới
    API-->>W: Phản hồi thành công và đúng quyền
    W-->>A: Kết quả kiểm thử / xác nhận rollout
    A->>A: Vô hiệu hóa AccessKey cũ
    W->>API: Gọi lại sau vô hiệu hóa
    API-->>W: Ứng dụng tiếp tục dùng khóa mới
    A->>A: Kiểm tra audit, xóa khóa cũ theo runbook
~~~

**Các bước thực hiện:**

**Bước 1 — Tạo khóa mới.** Tạo AccessKey thứ hai cho danh tính hiện hữu nếu sản phẩm và giới hạn cho phép. Nếu không thể tồn tại song song, cần một phương án chuyển đổi khác đã kiểm thử (ví dụ chuyển consumer sang role hoặc danh tính thay thế) và kế hoạch gián đoạn có kiểm soát.

**Bước 2 — Lưu phiên bản secret mới.** Ghi vào kho bí mật; đánh dấu phiên bản hoặc alias rõ ràng. Không ghi giá trị vào issue tracker hoặc pipeline log.

**Bước 3 — Cập nhật từng consumer.** Triển khai cấu hình mới trên toàn bộ instance, worker, tác vụ theo lịch, môi trường standby và bước chạy CI/CD có liên quan. Nếu ứng dụng chỉ tải cấu hình khi khởi động thì phải restart/rollout đúng quy trình. Kiểm tra các process cũ và bản sao không còn giữ secret cũ trong bộ nhớ.

**Bước 4 — Kiểm thử quyền và tính ổn định.** Thực hiện API call hợp lệ, một API call ngoài phạm vi quyền và tác vụ nghiệp vụ end-to-end. Theo dõi lỗi xác thực, lỗi STS (nếu có), thời gian đáp ứng và thông tin audit có thể đối chiếu.

**Bước 5 — Vô hiệu hóa khóa cũ.** Chỉ khi các consumer đã được xác nhận dùng khóa mới và đã có rollback hợp lý, chuyển khóa cũ sang trạng thái Inactive/Disabled. Tiếp tục giám sát để phát hiện consumer bị bỏ sót.

**Bước 6 — Xóa khóa cũ.** Khi thời gian theo dõi và tiêu chí xác nhận an toàn theo runbook đã đạt, xóa khóa cũ để giảm số credential có hiệu lực và tránh vô tình kích hoạt lại.

**Bước 7 — Cập nhật inventory.** Ghi ngày thay thế, trạng thái cũ/mới, kết quả kiểm thử, hệ thống ảnh hưởng và người phê duyệt. Chuẩn bị kỳ kiểm tra tiếp theo.

### 5.3. Rollback khi triển khai khóa mới không thành công

Nếu ứng dụng lỗi **trước khi vô hiệu hóa** khóa cũ, có thể khôi phục consumer về phiên bản secret trước đó trong thời gian ngắn, điều tra và triển khai lại. Nếu đã vô hiệu hóa khóa cũ nhưng rollback cần dùng lại nó, **chỉ kích hoạt lại trong trường hợp khóa cũ không bị nghi xâm phạm**, sau khi người có trách nhiệm đánh giá rủi ro.

Nếu rotation phát sinh từ **sự cố lộ khóa**, không bật lại khóa cũ để khôi phục dịch vụ. Hãy sửa cấu hình, tạo khóa mới hoặc chuyển sang role và khôi phục theo kế hoạch ứng cứu.

Rollback phải xử lý cả biến môi trường, bộ nhớ tiến trình, container rollout, cache, tác vụ định kỳ và cấu hình standby. Chỉ đổi giá trị trong kho bí mật chưa đảm bảo mọi consumer đã nạp lại.

### 5.4. Các cơ chế rotation cần phân biệt

| Cơ chế | Ưu điểm | Điều cần xác minh |
| --- | --- | --- |
| Thay thủ công có runbook | Rõ người kiểm soát và kết quả kiểm thử | Dễ bỏ sót consumer, phụ thuộc lịch và con người |
| Tự động tạo/cập nhật secret theo workflow được phê duyệt | Giảm thao tác lặp lại | Phải có kiểm thử, đồng bộ nhiều consumer, cơ chế rollback và xử lý lỗi |
| Dùng RAM role + STS thay AccessKey dài hạn | Giảm nhu cầu quản trị khóa cố định trong ứng dụng | Trust policy, permission policy, SDK refresh, thời lượng phiên |
| Federation/SSO cho người dùng | Giảm số khóa API cấp cho nhân sự | Khả năng tích hợp IdP, lifecycle nhân sự và nhật ký audit |

Không mặc định một chức năng tự động rotation có sẵn cho mọi loại AccessKey hoặc mọi sản phẩm. Kiểm tra phiên bản dịch vụ, SDK và cách cấu hình thực tế.

## 6. Thu hồi quyền: chọn đúng đối tượng cần ngăn truy cập

"Thu hồi quyền" có thể có nhiều phạm vi. Phải xác định rõ yêu cầu là **chặn một khóa**, **chặn toàn bộ user**, **gỡ một loại hành động**, **ngăn cấp phiên role mới**, hay **chấm dứt truy cập một tài nguyên**.

### 6.1. Ma trận hành động và phạm vi

| Mục tiêu | Biện pháp điển hình | Cần kiểm tra thêm |
| --- | --- | --- |
| Ngừng một AccessKey bị lộ | Vô hiệu hóa/xóa đúng cặp khóa | Những khóa khác của user; audit các hành động đã xảy ra |
| Ngừng quyền OSS của một RAM user | Gỡ/sửa policy trực tiếp và group liên quan; xem xét resource policy | Khóa user có thể vẫn dùng cho quyền khác |
| Ngừng toàn bộ hoạt động của một RAM user | Vô hiệu hóa tất cả AccessKey, quyền console và đường truy cập khác; thu hồi/sửa quyền theo quy trình | Các phiên đã xác thực, vai trò có thể assume và tài nguyên còn liên kết |
| Nhân sự rời nhóm | Xóa membership, gỡ policy trực tiếp không còn phù hợp | Quyền từ group khác, role/federation và token hiện hữu |
| Ngừng ứng dụng ECS gọi OSS | Sửa quyền của role hoặc gỡ role khỏi ECS; đóng đường truy cập nếu cần | Temporary credentials đã cấp, ứng dụng dùng credential nguồn khác |
| Chặn đối tác nhận cross-account role mới | Sửa trust policy và quyền assume role liên quan | Các phiên đã được cấp, role khác cùng đối tác |
| Chặn ghi/xóa vào bucket | Dùng các lớp policy, cấu hình bảo vệ tài nguyên và quy trình bảo mật thích hợp | Những principal khác còn quyền và cơ chế truy cập ngoài ý muốn |

Đừng dựa vào **tên RAM user** hoặc tên máy chủ để suy diễn credential đang dùng. Cần kiểm tra principal thực sự trong request, môi trường SDK và lịch sử audit.

### 6.2. Đánh giá chính sách khi thu hồi

RAM áp dụng nguyên tắc **mặc định từ chối khi không có Allow phù hợp**, đồng thời một **Deny tường minh** có thể chặn quyền dù nơi khác có Allow. Ví dụ, user thuộc group Developers còn có policy đọc OSS gắn trực tiếp; chỉ xóa khỏi group chưa chắc thu hồi được quyền đọc đó.

Trước khi tuyên bố quyền đã được thu hồi:

1. Xác định các policy gán trực tiếp, qua group, trên role hoặc các giới hạn khác có liên quan.
2. Xem **Action** và **Resource** của request thực tế, không chỉ tên policy.
3. Xem policy tài nguyên (ví dụ bucket) và các quyền truy cập đặc biệt như URL được ký theo thời hạn nếu ứng dụng phát hành chúng.
4. Gửi một yêu cầu API thử nghiệm bằng đúng danh tính hoặc phiên đang đánh giá; kết quả mong đợi là bị từ chối.
5. Lưu lại bằng chứng và xác định có cần kiểm thử lại sau khi chính sách lan truyền đầy đủ hay không.

**Lưu ý về signed URL:** Nếu ứng dụng phát URL truy cập OSS đã ký và chưa hết hạn, việc gỡ quyền của người dùng trong ứng dụng chưa chắc lập tức làm URL đã phát mất hiệu lực. Cần thiết kế thời hạn URL, khóa ký, chính sách bucket và cơ chế chặn truy cập theo yêu cầu sản phẩm. Không coi thu hồi ở tầng ứng dụng là cơ chế tức thời cho mọi đường truy cập cloud.

### 6.3. Thu hồi RAM role và temporary credentials

Một RAM role có hai phần cần kiểm soát:

- **Trust policy:** ai được phép tiếp tục assume role.
- **Permission policy:** phiên role được làm gì sau khi assume.

Khi gỡ một principal khỏi trust policy hoặc gỡ role khỏi ECS, principal có thể không lấy được **phiên mới**. Tuy nhiên, **temporary credentials đã phát hành trước đó có thời hạn riêng**. Khả năng chặn ngay các phiên đã phát còn phụ thuộc cách đánh giá permission policy và cơ chế thu hồi/giới hạn phiên được dịch vụ hỗ trợ.

Vì vậy, khi cần dừng truy cập khẩn cấp:

- Chặn việc cấp phiên mới.
- Giảm hoặc thu hồi quyền của role theo phạm vi sự cố.
- Áp dụng các kiểm soát bổ sung ở tài nguyên hoặc mạng khi cần, cân nhắc tác động.
- Xác minh bằng yêu cầu API thực tế và audit đến hết cửa sổ rủi ro.
- Xem lại thời lượng phiên mặc định/tối đa khi thiết kế mới; phiên quá dài làm tăng thời gian phơi nhiễm.

Không cam kết rằng "xóa role" hoặc "xóa AccessKey" sẽ tức thì vô hiệu hóa mọi temporary token đã cấp trong mọi trường hợp.

### 6.4. Thu hồi khi nhân sự nghỉ việc hoặc đổi vai trò

Quy trình offboarding bao gồm nhiều lớp hơn thao tác xóa user:

1. Ghi nhận thời điểm ngừng truy cập, danh sách tài khoản và phạm vi hệ thống.
2. Vô hiệu hóa đường đăng nhập phù hợp; thu hồi các AccessKey do người đó sở hữu.
3. Loại bỏ group membership và policy trực tiếp không còn cần.
4. Kiểm tra các role mà danh tính được phép assume, cơ chế federation và phiên đã cấp.
5. Thu hồi quyền trên kho bí mật, CI/CD, máy quản lý, backup và công cụ khác có thể vẫn chứa credential.
6. Kiểm tra tác vụ tự động phụ thuộc danh tính cá nhân; chuyển sang service identity/role thuộc nhóm quản lý.
7. Xác minh login/API bị từ chối tại các ranh giới chính, theo dõi audit và lưu bằng chứng.

Giữ lại bản ghi audit theo chính sách tổ chức, không xóa log chỉ vì user đã bị thu hồi.

## 7. Runbook sự cố: AccessKey bị lộ hoặc bị nghi dùng trái phép

Giả sử khóa RAM user của một dịch vụ tạo báo cáo bị đưa lên repository. Đây là sự cố bảo mật cần **khoanh vùng và thu hồi nhanh**, khác với rotation định kỳ.

### 7.1. Thứ tự xử lý

~~~mermaid
flowchart TD
    A[Phát hiện nghi lộ khóa] --> B[Khoanh vùng principal và credential]
    B --> C[Vô hiệu hóa khóa bị ảnh hưởng]
    C --> D[Chặn đường cấp quyền/phiên khác nếu cần]
    D --> E[Kiểm tra audit và phạm vi tác động]
    E --> F[Tạo danh tính/credential an toàn thay thế]
    F --> G[Khôi phục consumer và kiểm thử]
    G --> H[Xóa secret lộ khỏi nguồn phân phối]
    H --> I[Rà soát hậu sự cố và kiểm soát ngăn tái diễn]
~~~

**Bước 1 — Xác định sự cố.** Từ cảnh báo quét secret, phản ánh của đối tác hoặc audit bất thường, xác nhận loại credential và chủ sở hữu. Tránh sao chép bí mật sang hệ thống ghi chép mới để "đối chiếu".

**Bước 2 — Khoanh vùng và vô hiệu hóa.** Xác định cặp AccessKey cụ thể, vô hiệu hóa ngay theo quyền hạn và playbook; nếu không chắc credential nào bị lộ, đánh giá các khóa còn lại của cùng principal. Cân nhắc tạm hạn chế quyền hoặc chủ thể liên quan khi có dấu hiệu lạm dụng đang diễn ra.

**Bước 3 — Kiểm tra truy cập còn lại.** Xem các API đã gọi, thay đổi policy, tạo AccessKey mới, cấp role, thay đổi tài nguyên, truy xuất dữ liệu, hoạt động bất thường và các temporary credentials có thể đã phát hành.

**Bước 4 — Phục hồi an toàn.** Cấp credential mới ở mức quyền tối thiểu hoặc chuyển workload sang role/STS, cập nhật kho bí mật và mọi consumer. Chỉ mở lại luồng nghiệp vụ sau khi thử chức năng và quyền từ chối.

**Bước 5 — Thu dọn đường lộ.** Loại bỏ secret khỏi mã/config/tài liệu, kiểm tra bản sao trong artifact, log, cache, pipeline và lịch sử commit theo khả năng, đồng thời xử lý bằng chứng đúng quy trình. **Xóa khỏi Git không làm khóa đã lộ trở nên an toàn**; vô hiệu hóa mới là biện pháp chính.

**Bước 6 — Hậu kiểm.** Tổng kết nguyên nhân, mức ảnh hưởng, thời điểm phát hiện và thu hồi, thiết kế cảnh báo, cải thiện quyền tối thiểu và tiêu chuẩn phân phối secret.

### 7.2. Ví dụ điều tra bằng dấu vết đã che

~~~text
2026-11-29T10:10:00Z  finding=secret-exposed
principal=ram-user:svc-report
accessKeyId=AKID-...-7X2
source=repository-scan
action=DisableAccessKey
result=success
evidence=incident-ticket-internal
~~~

Đây là log **minh họa**, không phải định dạng audit chuẩn của Alibaba Cloud; chỉ chứa thông tin đủ truy vết. Trong thực tế cần xác thực từ nguồn audit được cấu hình, giữ timestamp đúng múi giờ và kiểm soát quyền xem hồ sơ sự cố.

### 7.3. Tránh những phản ứng làm tình hình xấu hơn

- **Chỉ thay mật khẩu console:** không nhất thiết chặn API đã ký bằng AccessKey.
- **Chỉ xóa dòng secret khỏi Git:** lịch sử, fork, cache hoặc người đã sao chép vẫn có thể giữ giá trị.
- **Chỉ thay khóa cho một instance:** worker, cron job, image, hệ thống standby có thể vẫn dùng khóa cũ.
- **Tạo khóa mới nhưng để khóa cũ Active vô thời hạn:** credential đã lộ vẫn còn khả năng truy cập.
- **Cấp policy Administrator để ứng dụng chạy lại:** tăng đáng kể tác động nếu credential mới tiếp tục bị lộ.
- **Xóa chứng cứ audit trước khi điều tra:** làm mất khả năng xác định phạm vi sự cố.

## 8. Ví dụ chính sách quyền tối thiểu và điều kiện thu hồi

### 8.1. Quyền đọc tài liệu OSS cho một dịch vụ

Giả sử một ứng dụng Spring Boot trên ECS cần đọc object trong prefix **materials/** của bucket riêng **learning-oss-private**. Permission policy RAM được minh họa:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:learning-oss-private/materials/*"
      ]
    }
  ]
}
~~~

Policy này mô tả quyền đọc object theo prefix. Nó **không tự cấp** ListObjects, PutObject, DeleteObject, quản trị RAM hoặc truy cập bucket khác. Cấu trúc ARN và quyền bổ sung cần được đối chiếu với API/region/tài nguyên thực tế khi triển khai. Đối với ứng dụng ECS, nên gắn permission policy này vào **RAM role dành riêng cho ứng dụng**, sử dụng credentials tạm thời thay cho một AccessKey lưu trong JAR.

### 8.2. Trường hợp cần thu hồi ngay quyền xóa

Giả sử người vận hành tạm có quyền ghi để chạy migration. Sau khi hoàn tất, quy trình cần:

1. Kiểm tra job đã hoàn thành và không còn thao tác ghi đang chờ.
2. Tháo quyền ghi/xóa tương ứng từ policy hoặc group/role được ủy quyền.
3. Kiểm tra user/role không còn Allow từ nơi khác, và nếu cần áp dụng Deny phù hợp.
4. Thử yêu cầu **PutObject/DeleteObject** trong môi trường kiểm thử hoặc bằng công cụ kiểm tra quyền theo cơ chế hỗ trợ; mong đợi AccessDenied.
5. Tiếp tục theo dõi log đối với API nhạy cảm.

**Thu hồi permission** không nhất thiết đòi hỏi xóa AccessKey nếu credential còn được dùng hợp lệ cho thao tác đọc. Tuy nhiên, nếu chính credential đã bị lộ hoặc không còn chủ sở hữu, phải xử lý riêng vòng đời khóa.

## 9. Bài thực hành: xoay vòng credential cho dịch vụ Spring Boot

### 9.1. Đề bài

Một ứng dụng tên **lesson-exporter** xử lý yêu cầu xuất tài liệu bài học. Ứng dụng chạy trên một máy chủ bên ngoài Alibaba Cloud, hiện dùng RAM user **svc-lesson-exporter** và AccessKey dài hạn để đọc OSS. Nhóm đang chuẩn bị chuyển ứng dụng lên ECS/ACK nhưng cần xoay vòng khóa hiện tại an toàn trước.

Mục tiêu:

- Không làm lộ secret trong mã nguồn hay log.
- Duy trì tác vụ đọc tài liệu và giới hạn quyền ở đúng prefix.
- Vô hiệu hóa/xóa khóa cũ sau khi xác nhận mọi consumer đã chuyển.
- Xác minh thao tác ghi/xóa OSS vẫn bị từ chối.
- Ghi nhận phương án về sau chuyển sang role/STS khi môi trường triển khai hỗ trợ.

### 9.2. Thiết kế inventory và đường cấp secret

~~~mermaid
flowchart LR
    ADMIN[Quản trị RAM] -->|Tạo AccessKey mới| STORE[Kho bí mật có kiểm soát]
    STORE -->|Phân phối theo quyền| JOB1[lesson-exporter A]
    STORE -->|Phân phối theo quyền| JOB2[lesson-exporter B]
    JOB1 -->|oss:GetObject| OSS[(OSS: materials/*)]
    JOB2 -->|oss:GetObject| OSS
    AUDIT[Audit và cảnh báo] -. Theo dõi truy cập .-> JOB1
    AUDIT -. Theo dõi truy cập .-> JOB2
~~~

Ví dụ metadata inventory không chứa bí mật:

~~~yaml
credentialRecord:
  principal: "RAM user: svc-lesson-exporter"
  environment: production
  owner: "Nhom van hanh nen tang hoc tap"
  consumers:
    - lesson-exporter-A
    - lesson-exporter-B
    - scheduled-export-task
  allowedOperations:
    - "oss:GetObject"
  resourceScope: "learning-oss-private/materials/*"
  secretLocation: "approved-secrets-store/reference"
  state: "rotation-planned"
  rollbackContact: "on-call-owner"
~~~

Các tên, bucket, reference ở đây đều là dữ liệu mẫu. Trường **secretLocation** chỉ là tham chiếu đến kho bí mật; không chứa giá trị AccessKey Secret.

### 9.3. Thực hiện rotation theo kịch bản

| Thời điểm | Hành động | Bằng chứng cần thu |
| --- | --- | --- |
| T0 | Kiểm kê consumer và quyền, chọn kỳ triển khai | Inventory được xác nhận |
| T1 | Tạo khóa mới, lưu vào kho bí mật | Phiên bản bí mật và người thao tác; không lưu secret trong biên bản |
| T2 | Cập nhật job A và B, scheduled task; rollout/restart khi cần | Mọi consumer đã nạp phiên bản mới |
| T3 | Thử đọc object hợp lệ và thử xóa object trong môi trường kiểm soát | Đọc thành công, xóa bị từ chối |
| T4 | Vô hiệu hóa khóa cũ | Trạng thái khóa cũ Inactive/Disabled |
| T5 | Giám sát đủ thời gian bao phủ các job định kỳ | Không còn request lệ thuộc khóa cũ, tỷ lệ lỗi ổn định |
| T6 | Xóa khóa cũ, cập nhật hồ sơ | Bản ghi đóng rotation và kế hoạch kỳ tiếp theo |

Cần chọn khoảng thời gian theo dõi phù hợp **chu kỳ chạy của scheduled task**. Nếu job chạy mỗi tuần, việc chỉ quan sát vài phút sau rollout không chứng minh đã thay khóa ở nơi đó; có thể dùng bài chạy kiểm thử có kiểm soát.

### 9.4. Kiểm tra hành vi ứng dụng bằng SDK

Không nên minh họa bằng mã nguồn nhúng AccessKey Secret. Luồng triển khai Spring Boot được mô tả ở mức độc lập phiên bản SDK:

~~~text
1. Runtime nhận credential reference từ cấu hình đã cấp quyền.
2. Credential provider đọc bí mật hoặc lấy temporary credentials qua role.
3. OSS SDK ký yêu cầu bằng thông tin xác thực hiện hành.
4. Ứng dụng thực hiện GetObject trên object materials/chapter-01.pdf.
5. Thành công: xử lý nội dung; thất bại: phân biệt xác thực, quyền, mạng.
6. Nhật ký chỉ lưu request id, mã lỗi, tên thao tác và principal khi thích hợp.
7. Khi thay phiên bản secret: provider reload hoặc workload được rollout lại.
~~~

Việc cấp/refresh credentials tự động phụ thuộc thư viện, phiên bản SDK và loại môi trường. **Khi chuyển lên ECS/ACK**, nhóm nên loại bỏ AccessKey cố định khỏi cấu hình ứng dụng bằng role và provider tương thích, kiểm thử lại tương đương trước khi xóa khóa cũ.

### 9.5. Ma trận kiểm thử tích cực và tiêu cực

| Điều kiện | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Khóa mới Active, policy đúng | Đọc object trong materials/ | Thành công |
| Khóa mới Active, không có quyền ghi | PutObject hoặc DeleteObject | AccessDenied |
| Khóa mới Active, object ngoài prefix được cấp | GetObject ngoài materials/ | AccessDenied |
| Khóa cũ đã Inactive | Gửi yêu cầu mới đã ký bằng khóa cũ | Từ chối xác thực/quyền theo hành vi dịch vụ |
| Quyền đọc bị thu hồi khỏi principal | Gửi GetObject bằng khóa còn Active | Từ chối cấp quyền |
| Workload còn dùng credential cũ sau T4 | Chạy tác vụ định kỳ có kiểm soát | Phát hiện thất bại; rollback/sửa consumer theo runbook |
| Chuyển sang role/STS | Gọi API, làm mới phiên trước/sau khi hết hạn | Tiếp tục hoạt động không cần AccessKey dài hạn |

Chỉ thử các thao tác phá hủy (ghi/xóa) trên **bucket, prefix hoặc object kiểm thử** do nhóm kiểm soát. Không dùng tài liệu thật của học viên làm dữ liệu để thử lệnh xóa.

## 10. Lỗi thường gặp và cách điều tra

### 10.1. Xoay vòng xong nhưng hệ thống vẫn lỗi

Các nguyên nhân phổ biến:

- Secret mới đã vào kho nhưng process **chưa reload**.
- Một worker/cron job hoặc môi trường dự phòng chưa được cập nhật.
- Credential mới gắn với RAM user khác, không có policy tương ứng.
- AccessKey ID và Secret không phải cùng một cặp.
- Ứng dụng dùng provider khác (ví dụ biến môi trường ưu tiên hơn kho bí mật).
- Cấu hình token STS không đủ thành phần hoặc phiên đã hết hạn.
- Policy giới hạn resource khác với đường object thực tế.
- Lỗi endpoint, mạng, DNS hoặc đồng hồ hệ thống bị nhầm với lỗi quyền.

Khi điều tra, ghi **mã lỗi, request ID, Action, Resource, principal và phiên bản credential** đã che; không ghi secret, raw Authorization header hoặc token.

### 10.2. Khó phân biệt lỗi xác thực và lỗi phân quyền

- **Lỗi xác thực:** credential thiếu, sai, bị vô hiệu hóa, hết hạn hoặc chữ ký không hợp lệ. Thường xảy ra trước khi dịch vụ đánh giá quyền của tài nguyên.
- **Lỗi phân quyền:** danh tính được nhận diện nhưng không có Allow phù hợp, bị Deny hoặc không thỏa điều kiện tài nguyên.
- **Lỗi hạ tầng:** không kết nối đến endpoint, lỗi DNS/TLS, giới hạn dịch vụ, sai region hoặc timeout.

Tên/mã lỗi cụ thể phụ thuộc API và SDK. Không lấy một mã lỗi chung rồi kết luận chắc chắn do RAM policy mà không kiểm tra response và audit.

### 10.3. Những chống mẫu cần tránh

**Một cặp khóa cho toàn công ty.** Không thể phân tách trách nhiệm, khó thu hồi một ứng dụng và không biết dịch vụ nào gây truy cập bất thường.

**Chỉ xoay vòng khi có nhân sự nhớ tới.** Dẫn đến khóa tồn tại nhiều năm, mất owner và khó kiểm chứng phụ thuộc.

**Cấp quyền quản trị để sửa AccessDenied.** Che lỗi Action/Resource và tạo nguy cơ leo thang quyền.

**Giữ nhiều khóa Active vĩnh viễn để dự phòng.** Tăng số credential có thể bị lộ, đặc biệt nếu secret cũ nằm trong backup hay máy thử nghiệm.

**Tin rằng TTL ngắn là đủ.** Temporary credentials vẫn cần permission tối thiểu, trust đúng principal, bảo vệ token và audit.

**Không xác minh yêu cầu bị từ chối.** Một lần gọi API thành công chỉ chứng minh quyền được cấp; chưa chứng minh quyền ngoài phạm vi đã bị chặn.

## 11. Kiểm soát quy trình và chỉ số vận hành

### 11.1. Kiểm soát định kỳ

Đội vận hành nên có quy trình rà soát theo chu kỳ do tổ chức xác định, có thể tự động hóa các bước kiểm tra:

- Phát hiện AccessKey dài hạn không rõ owner, không còn consumer hoặc không được rà soát theo chính sách.
- Phát hiện quyền RAM rộng hơn nhu cầu thực tế, nhất là quản trị tài khoản, RAM, OSS dữ liệu và thao tác xóa.
- Xác nhận ứng dụng mới ưu tiên role/STS, không phát sinh AccessKey dài hạn không cần thiết.
- Theo dõi trạng thái rotation, thời gian dùng song song khóa mới/cũ và khóa cũ chưa vô hiệu hóa.
- Kiểm tra sự kiện bất thường trong audit và cảnh báo truy cập API nhạy cảm.
- Diễn tập thu hồi credential bị lộ trong môi trường thử nghiệm có phạm vi kiểm soát.
- Rà soát chi phí dịch vụ giám sát/log, lưu trữ bí mật và thời gian vận hành để thiết kế vừa an toàn vừa phù hợp ngân sách.

### 11.2. Các chỉ số có thể đo

| Chỉ số | Cách hiểu | Mục đích |
| --- | --- | --- |
| Tỷ lệ AccessKey có owner và consumer rõ ràng | Số khóa có inventory đầy đủ / tổng số khóa quản lý | Giảm khóa "mồ côi" |
| Tỷ lệ workload dùng role/temporary credentials | Số workload sử dụng cơ chế tạm thời / workload có nhu cầu API | Theo dõi quá trình giảm phụ thuộc khóa dài hạn |
| Tuổi credential | Thời gian từ khi cấp hoặc xoay vòng gần nhất | Ưu tiên rà soát theo chính sách tổ chức |
| Thời gian phát hiện đến vô hiệu hóa | Độ trễ xử lý tình huống nghi lộ khóa | Đánh giá năng lực ứng cứu |
| Số rotation còn giữ khóa cũ Active | Số đợt chuyển đổi chưa đóng | Phát hiện công việc bỏ dở |
| Số kiểm thử Deny thành công | Các trường hợp quyền ngoài phạm vi thực sự bị chặn | Chứng minh chính sách tối thiểu hoạt động |
| Số sự cố do credential hết hạn/thay khóa | Sự cố triển khai hoặc refresh credential | Cải thiện quy trình không gián đoạn |

Các chỉ số là **đề xuất quản trị**, không phải SLA mặc định của Alibaba Cloud. Ngưỡng cảnh báo và kỳ rotation cần dựa trên chính sách an toàn, quy định và tính chất ứng dụng.

## 12. Checklist triển khai và câu hỏi tự đánh giá

### 12.1. Checklist trước khi đưa vào production

- [ ] Mỗi credential có principal, owner, môi trường, consumer, phạm vi quyền và ngày đánh giá.
- [ ] Đã xác minh không thể dùng RAM role/STS hoặc federation trước khi cấp AccessKey dài hạn.
- [ ] Không sử dụng AccessKey tài khoản chính cho ứng dụng thường ngày.
- [ ] AccessKey Secret được lưu trong kho bí mật phù hợp và không xuất hiện trong Git, image, log hoặc ticket.
- [ ] Policy RAM gắn đúng Action và Resource, không cấp quyền quản trị rộng theo thói quen.
- [ ] Kịch bản rotation đã kiểm thử cả consumer chạy liên tục, scheduled task và môi trường standby.
- [ ] Có xác nhận workload đã nạp secret mới trước khi vô hiệu hóa khóa cũ.
- [ ] Khóa cũ được vô hiệu hóa rồi xóa khi đạt điều kiện an toàn; trạng thái được ghi lại.
- [ ] Có kịch bản xử lý khóa lộ và không kích hoạt lại khóa nghi bị xâm phạm.
- [ ] Khi thu hồi quyền đã rà soát cả direct policy, group, role, trust, bucket/resource policy và token còn hiệu lực.
- [ ] Có kiểm thử ít nhất một API được phép và một API phải bị từ chối.
- [ ] Audit, cảnh báo, retention và truy cập log được cấu hình phù hợp.
- [ ] Đã phân công người trực, người phê duyệt và liên hệ khôi phục khi đổi credential gây lỗi.

### 12.2. Câu hỏi ôn tập

1. Vì sao AccessKey ID không có cùng mức độ bí mật như AccessKey Secret, nhưng inventory vẫn cần kiểm soát quyền xem?
2. Vô hiệu hóa AccessKey và gỡ permission policy của RAM user khác nhau như thế nào?
3. Vì sao cần kiểm kê **mọi consumer** trước khi thực hiện rotation của một khóa dùng cho production?
4. Khi AccessKey bị nghi lộ trên Git, tại sao xóa commit hoặc thay mật khẩu console không đủ?
5. Thay trust policy của RAM role có đảm bảo mọi phiên STS đã cấp bị chặn tức thì không?
6. Nếu ứng dụng Spring Boot chỉ cần đọc prefix materials/ trên OSS, nên thiết kế policy và credential như thế nào?
7. Vì sao cần chạy cả kiểm thử Allow và kiểm thử Deny sau khi thay credential hoặc quyền?
8. Trong một hệ thống có job chạy mỗi tuần, tại sao vài phút giám sát sau rotation chưa đủ để xác nhận mọi phụ thuộc đã chuyển?
9. Khi API báo lỗi sau khi xoay khóa, cần phân biệt những nhóm nguyên nhân nào?
10. Làm thế nào đo được đội vận hành đang giảm phụ thuộc vào AccessKey dài hạn?

**Gợi ý trả lời:** (1) ID là định danh không phải secret ký yêu cầu, nhưng có thể hỗ trợ suy luận/đối chiếu và phải quản lý hợp lý. (2) Disable chặn một credential, sửa policy chặn hành động/tài nguyên với principal nhưng credential có thể vẫn hợp lệ. (3) Consumer bỏ sót sẽ lỗi khi khóa cũ bị vô hiệu hóa. (4) Bí mật đã có thể bị sao chép và AccessKey API không phụ thuộc trực tiếp mật khẩu console. (5) Không thể mặc định như vậy; phải xét thời hạn và cơ chế đánh giá/thu hồi phiên. (6) Dùng role/STS khi phù hợp và policy GetObject giới hạn bucket/prefix. (7) Cần chứng minh cả chức năng được phép lẫn ranh giới bị từ chối. (8) Job chưa chạy nên chưa thử credential mới. (9) Xác thực, phân quyền, cấu hình provider và hạ tầng. (10) Kiểm kê tỷ lệ workload dùng role, tuổi khóa và số AccessKey dài hạn còn hoạt động.

Quản lý tốt **vòng đời AccessKey và thu hồi quyền** giúp các ứng dụng và hạ tầng Alibaba Cloud giữ được khả năng kiểm soát danh tính, giảm rủi ro lộ bí mật, phản ứng nhanh khi có sự cố, duy trì vận hành ổn định và kiểm soát được công sức cũng như chi phí bảo mật theo quy mô.
