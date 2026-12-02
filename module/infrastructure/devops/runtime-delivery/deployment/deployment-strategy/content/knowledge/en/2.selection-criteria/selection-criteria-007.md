# Phân tích yêu cầu tuân thủ, phê duyệt và cửa sổ bảo trì

Chọn Recreate, Rolling Update, Blue-Green hay Canary không chỉ là bài toán kỹ thuật. Trong production, một lần phát hành còn phải tuân thủ quy trình thay đổi của tổ chức, có người chịu trách nhiệm phê duyệt, diễn ra trong khoảng thời gian được phép và để lại bằng chứng đủ để kiểm tra sau này. Một chiến lược giảm downtime vẫn có thể không được phép nếu thay đổi chưa được duyệt; ngược lại, có phê duyệt đầy đủ cũng không làm một bản phát hành thiếu health check trở nên an toàn.

Bài học này tập trung vào cách phân tích yêu cầu tuân thủ, thiết kế cổng phê duyệt và chọn cửa sổ bảo trì phù hợp với mức độ rủi ro. Các ví dụ sử dụng Kubernetes và pipeline CI/CD, nhưng nguyên tắc cũng áp dụng cho nền tảng cloud và hệ thống triển khai khác. Yêu cầu pháp lý cụ thể phụ thuộc ngành, khu vực, hợp đồng và chính sách nội bộ; cần đối chiếu với bộ phận có thẩm quyền của tổ chức.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển yêu cầu tuân thủ và quản trị thay đổi thành các điều kiện kiểm soát có thể kiểm tra được.
2. Xác định ai cần đề xuất, thực hiện, phê duyệt và xác minh một lần phát hành; áp dụng nguyên tắc phân tách nhiệm vụ khi phù hợp.
3. Chọn cửa sổ bảo trì dựa trên tác động người dùng, phụ thuộc hệ thống, rủi ro và khả năng rollback.
4. So sánh Recreate, Rolling Update, Blue-Green và Canary trong bối cảnh có phê duyệt, giới hạn thời gian và yêu cầu lưu bằng chứng.
5. Thiết kế pipeline có kiểm tra trước phát hành, phê duyệt, giám sát trong phát hành và đóng hồ sơ sau phát hành.

## 1. Phân tích yêu cầu tuân thủ trước khi chọn chiến lược

### 1.1. Tuân thủ là tập hợp ràng buộc của tổ chức

Yêu cầu tuân thủ có thể đến từ luật và quy định, tiêu chuẩn ngành, hợp đồng với khách hàng, chính sách an toàn thông tin, quy trình vận hành hoặc cam kết SLA/SLO. Không nên mặc định mọi tổ chức đều có cùng một bộ yêu cầu. Hãy xác định nguồn yêu cầu và người có thẩm quyền giải thích nó trước khi biến thành quy tắc triển khai.

Các câu hỏi thường cần làm rõ:

- **Phạm vi thay đổi:** dịch vụ nào, môi trường nào, dữ liệu nào và nhóm người dùng nào bị ảnh hưởng?
- **Phân loại dữ liệu:** thay đổi có tác động tới dữ liệu cá nhân, dữ liệu tài chính, dữ liệu nhạy cảm, khóa/mật khẩu hay luồng xử lý được kiểm soát không?
- **Quyền truy cập:** ai được tạo artifact, ai được triển khai production, ai được thay đổi cấu hình định tuyến hoặc schema dữ liệu?
- **Phê duyệt:** có cần chủ dịch vụ, vận hành, bảo mật, quản trị dữ liệu hoặc khách hàng phê duyệt không? Có yêu cầu hai người độc lập không?
- **Thời gian:** có change window, thời gian cấm thay đổi (change freeze), giới hạn ngày/giờ hay nghĩa vụ thông báo trước không?
- **Bằng chứng:** phải lưu ticket, kết quả kiểm thử, danh tính người phê duyệt, image digest, log triển khai, kết quả giám sát và biên bản hậu kiểm trong bao lâu?
- **Khôi phục:** cần RTO/RPO nào, có yêu cầu backup/restore đã kiểm chứng, và ai được quyền kích hoạt rollback?

Phân biệt ba loại điều kiện:

| Loại điều kiện | Ý nghĩa | Ví dụ có thể kiểm tra |
| --- | --- | --- |
| **Bắt buộc trước phát hành** | Không đạt thì không được bắt đầu hoặc promote | Ticket đã duyệt; image được quét; kiểm thử bắt buộc đạt; migration có kế hoạch; nằm trong change window |
| **Kiểm soát trong phát hành** | Phải được duy trì khi rollout đang diễn ra | Người trực theo dõi; metrics trong ngưỡng; không vượt tỷ lệ Canary; không thay đổi ngoài phạm vi được duyệt |
| **Bằng chứng sau phát hành** | Chứng minh thay đổi diễn ra đúng quy trình và đạt kết quả | Phiên bản thực tế; thời gian; người thực hiện; kết quả health check; quyết định promote/rollback; liên kết incident nếu có |

Một yêu cầu chỉ viết trong tài liệu nhưng không có chủ sở hữu, cách kiểm tra hoặc nơi lưu kết quả sẽ khó thực thi nhất quán. Hãy diễn đạt nó thành điều kiện rõ ràng, ví dụ: “Production chỉ nhận image đã được phê duyệt theo digest và có ticket thay đổi hợp lệ”; sau đó xác định hệ thống nào kiểm tra điều kiện đó và bằng chứng nào được lưu.

### 1.2. Phân loại rủi ro thay đổi

Không phải mọi thay đổi đều cần cùng một cấp phê duyệt. Có thể dùng ma trận rủi ro nội bộ để phân loại, miễn là tiêu chí và thẩm quyền được thống nhất. Ví dụ:

| Mức rủi ro minh họa | Đặc điểm thay đổi | Kiểm soát thường cân nhắc |
| --- | --- | --- |
| **Thấp** | Thay đổi nhỏ, phạm vi hẹp, có kiểm thử tự động, không thay schema hoặc quyền truy cập | Pipeline gate, chủ dịch vụ xác nhận theo quy trình chuẩn, giám sát sau phát hành |
| **Trung bình** | Ảnh hưởng nhiều instance hoặc tích hợp, thay đổi cấu hình, cần kế hoạch phục hồi cụ thể | Ticket thay đổi, chủ dịch vụ và vận hành duyệt, triển khai trong khung giờ cho phép |
| **Cao** | Tác động dữ liệu nhạy cảm, bảo mật, thanh toán, migration khó đảo ngược, ảnh hưởng diện rộng hoặc rủi ro downtime lớn | Đánh giá chuyên môn, phê duyệt độc lập theo chính sách, kiểm tra backup/restore, kế hoạch truyền thông và rollback đã diễn tập |
| **Khẩn cấp** | Cần xử lý lỗ hổng nghiêm trọng hoặc sự cố đang ảnh hưởng dịch vụ | Quy trình emergency change được tổ chức định nghĩa, người có thẩm quyền trực, ghi nhận lý do và hậu kiểm theo thời hạn quy định |

Đây là ví dụ phân loại, không phải chuẩn pháp lý hay quy định chung cho mọi doanh nghiệp. Mức rủi ro nên xét cả **xác suất xảy ra lỗi** và **mức độ tác động**. Một thay đổi vài dòng cấu hình có thể rủi ro cao nếu làm lộ dữ liệu hoặc khóa toàn bộ khách hàng.

### 1.3. Biến yêu cầu thành bằng chứng

Một hồ sơ thay đổi có thể chứa các thông tin sau:

| Trường thông tin | Nội dung cần ghi |
| --- | --- |
| Change ID | Mã ticket hoặc yêu cầu thay đổi duy nhất |
| Mục đích và phạm vi | Lý do phát hành, dịch vụ, môi trường, khu vực và nhóm người dùng bị ảnh hưởng |
| Phiên bản | Artifact/image digest, commit hoặc release ID; tránh chỉ ghi tag có thể bị thay đổi |
| Phân loại rủi ro | Mức rủi ro, tác động dự kiến và căn cứ phân loại |
| Kết quả xác minh | Test, scan, smoke test, kiểm tra tương thích dữ liệu và kết quả staging |
| Kế hoạch thực hiện | Chiến lược triển khai, người trực, thời gian, bước chuyển traffic và tiêu chí dừng |
| Kế hoạch phục hồi | Điều kiện rollback, thao tác, thời gian dự kiến, người quyết định và giới hạn phục hồi dữ liệu |
| Phê duyệt | Người duyệt, vai trò, thời điểm, phạm vi phê duyệt và các ngoại lệ được chấp nhận |
| Kết quả | Thời gian bắt đầu/kết thúc, phiên bản cuối, metrics, lỗi phát sinh và quyết định rollback/promote |

Không đưa secret, token hoặc dữ liệu khách hàng nhạy cảm vào ticket/log chỉ để tạo bằng chứng. Dùng liên kết tới kho lưu trữ có kiểm soát truy cập và tuân theo chính sách lưu giữ của tổ chức.

## 2. Thiết kế quy trình phê duyệt

### 2.1. Ai đề xuất, ai phê duyệt, ai thực hiện?

Phân tách nhiệm vụ (separation of duties) giúp giảm nguy cơ một người tự tạo, tự phê duyệt và tự triển khai thay đổi có ảnh hưởng lớn. Mức độ phân tách phụ thuộc chính sách và quy mô đội ngũ; nhóm nhỏ có thể dùng cơ chế kiểm tra bù như phê duyệt sau bởi người độc lập, log không thể tự sửa hoặc review theo ca.

| Vai trò | Trách nhiệm thường gặp |
| --- | --- |
| Người đề xuất / kỹ sư phát triển | Mô tả thay đổi, bằng chứng kiểm thử, phạm vi, rủi ro và kế hoạch rollback |
| Chủ dịch vụ / Product owner | Xác nhận mục đích, tác động người dùng, thời gian phù hợp và tiêu chí chấp nhận |
| Vận hành / SRE | Xem xét capacity, health check, alert, phụ thuộc, change window và khả năng phục hồi |
| Bảo mật / quản trị dữ liệu | Đánh giá khi thay đổi liên quan quyền truy cập, dữ liệu nhạy cảm, ranh giới tin cậy hoặc yêu cầu kiểm soát chuyên biệt |
| Người phê duyệt thay đổi | Quyết định cho phép theo thẩm quyền; xác nhận điều kiện, phạm vi và thời gian |
| Người triển khai / release controller | Thực hiện đúng artifact và kế hoạch đã duyệt, ghi nhận kết quả, dừng khi vi phạm tiêu chí |
| Người xác minh sau phát hành | Kiểm tra sức khỏe, nghiệp vụ, bằng chứng và đóng hồ sơ |

Một người có thể giữ nhiều vai trò trong tổ chức nhỏ, nhưng cần nêu rõ xung đột quyền lợi và kiểm soát bù. Việc pipeline tự động triển khai không loại bỏ trách nhiệm phê duyệt: pipeline phải xác thực được quyết định cho phép và chỉ có quyền thực hiện đúng phạm vi.

### 2.2. Các cổng phê duyệt nên đặt ở đâu?

Một luồng có thể thiết kế như sau:

```mermaid
flowchart TD
    A[Đề xuất thay đổi và Change ID] --> B[Build artifact bất biến]
    B --> C[Test, scan, kiểm tra policy]
    C --> D{Các kiểm tra bắt buộc đạt?}
    D -- Không --> X[Chặn phát hành, lưu kết quả]
    D -- Có --> E[Đánh giá rủi ro và kế hoạch phục hồi]
    E --> F{Đủ phê duyệt theo thẩm quyền?}
    F -- Không --> X
    F -- Có --> G{Đang trong change window?}
    G -- Không --> H[Chờ khung giờ hợp lệ]
    H --> G
    G -- Có --> I[Triển khai theo chiến lược đã duyệt]
    I --> J[Health check và quan sát metrics]
    J --> K{Đạt tiêu chí promote?}
    K -- Không --> L[Dừng, rollback hoặc xử lý incident]
    K -- Có --> M[Hoàn tất phát hành và lưu bằng chứng]
```

Các cổng cần được đặt ở thời điểm phù hợp:

1. **Trước build hoặc trước khi tạo artifact production:** kiểm tra nguồn mã, dependency, secret, license và policy bảo mật theo quy trình.
2. **Trước production:** xác nhận artifact đã kiểm thử, đúng ticket, đủ phê duyệt, đúng môi trường và còn trong thời gian được phép.
3. **Trong rollout:** yêu cầu xác nhận hoặc tự động đánh giá trước mỗi lần tăng phạm vi nếu thay đổi có rủi ro cao.
4. **Sau rollout:** xác minh metrics, smoke test và phiên bản thực tế; đóng change record hoặc mở incident nếu không đạt.

Phê duyệt phải gắn với **đúng artifact, môi trường, phạm vi và thời gian**. Nếu image được thay sau khi duyệt, digest thay đổi, hoặc phạm vi mở rộng sang dịch vụ khác, cần đánh giá lại theo quy trình. Không nên dùng một nút “Approve” chung chung không cho biết người duyệt đang chấp thuận điều gì.

### 2.3. Kiểm soát quyền trong Kubernetes và cloud

Các cơ chế kỹ thuật có thể hỗ trợ quy trình:

- **RBAC:** cấp quyền tối thiểu cho người dùng và ServiceAccount; tách quyền đọc, sửa workload, sửa traffic routing và quản trị cluster khi phù hợp.
- **Identity và audit:** dùng danh tính cá nhân/dịch vụ có thể truy vết; lưu log API/control plane theo khả năng và cấu hình của nền tảng.
- **Admission/policy checks:** chặn manifest không đạt policy, ví dụ image không rõ nguồn, thiếu giới hạn tài nguyên hoặc cấu hình bảo mật bắt buộc.
- **Artifact integrity:** tham chiếu image digest, xác minh nguồn build/chữ ký nếu tổ chức áp dụng, hạn chế tag mutable cho phát hành được kiểm soát.
- **Secrets:** dùng secret manager và cơ chế cấp quyền; không nhúng credential vào manifest, pipeline output hay ticket.
- **GitOps hoặc pipeline:** lưu thay đổi cấu hình có review, liên kết commit với Change ID và giới hạn quyền deploy vào production.

Ví dụ, pipeline có thể dùng một tài khoản triển khai chỉ được cập nhật Deployment trong namespace của dịch vụ. Một quy trình riêng có thể cấp quyền thay đổi Gateway/Ingress cho nhóm vận hành. Cấu hình cụ thể phụ thuộc mô hình cluster, cloud provider và chính sách tổ chức; RBAC Kubernetes không tự thay thế kiểm soát phê duyệt của quy trình thay đổi.

## 3. Chọn cửa sổ bảo trì và cửa sổ phát hành

### 3.1. Phân biệt các loại thời gian

- **Maintenance window (cửa sổ bảo trì):** khoảng thời gian dịch vụ có thể bị gián đoạn hoặc chịu tác động vận hành đã được thông báo và chấp thuận.
- **Change window (cửa sổ thay đổi):** khoảng thời gian được phép thực hiện thay đổi production theo quy trình quản trị; không phải thay đổi nào cũng cần downtime.
- **Release window:** khung giờ đội phát hành có đủ người, công cụ và hỗ trợ để triển khai, quan sát và xử lý sự cố.
- **Change freeze:** khoảng thời gian hạn chế hoặc cấm thay đổi, thường áp dụng trong kỳ cao điểm, kiểm toán, sự kiện quan trọng hoặc khi hệ thống đang thiếu ổn định.

Các tổ chức có thể dùng tên gọi khác nhau. Hãy xác định rõ giờ bắt đầu/kết thúc, múi giờ, hệ thống liên quan, người trực và quy tắc ngoại lệ. Không mặc định “được triển khai” đồng nghĩa “được phép gây downtime”.

### 3.2. Cách xác định khung giờ phù hợp

Phân tích ít nhất các yếu tố sau:

1. **Mẫu sử dụng dịch vụ:** giờ cao điểm, ngày chốt sổ, batch, mùa bán hàng, lịch giao dịch hoặc sự kiện có tải đặc biệt.
2. **Phụ thuộc:** database, queue, identity provider, DNS, API bên thứ ba, hệ thống downstream và dịch vụ dùng chung.
3. **Tác động downtime:** có thể từ chối request, xếp hàng, chuyển sang read-only hay cần thông báo khách hàng trước?
4. **Khả năng phục hồi:** có đủ thời gian triển khai, quan sát, rollback và xác minh trong cửa sổ không? Có người trực xuyên suốt không?
5. **Ràng buộc bên ngoài:** SLA, hợp đồng, lịch khách hàng, quy định thông báo hoặc change freeze.
6. **Múi giờ và phạm vi:** người dùng, đội trực và hệ thống ở nhiều khu vực có thể có giờ cao điểm khác nhau.

Đừng chỉ chọn giờ có traffic thấp nhất. Nếu lúc đó không có người hiểu hệ thống trực, không thể liên hệ nhà cung cấp hoặc không đủ thời gian rollback trước khi hết cửa sổ, đó có thể là thời điểm rủi ro hơn.

### 3.3. Lập lịch ngược từ thời điểm kết thúc

Ví dụ tổ chức cho phép thay đổi từ 01:00 đến 03:00 theo giờ Việt Nam. Kế hoạch có thể dành thời gian như sau (chỉ là ví dụ, cần điều chỉnh theo dịch vụ):

| Thời gian | Hoạt động | Điều kiện để đi tiếp |
| --- | --- | --- |
| Trước 01:00 | Hoàn tất review, backup/restore check nếu cần, kiểm tra artifact, thông báo và xác nhận người trực | Ticket và approvals hợp lệ |
| 01:00–01:15 | Kiểm tra trước phát hành, health baseline, capacity và dependency | Baseline bình thường; đúng image digest |
| 01:15–02:00 | Thực hiện rollout hoặc cutover theo kế hoạch | Health/readiness đạt, không vượt ngưỡng lỗi |
| 02:00–02:30 | Smoke test, theo dõi metrics và luồng nghiệp vụ | Không có regression vượt ngưỡng |
| 02:30–02:45 | Dự phòng rollback hoặc xử lý sự cố | Có đủ thời gian khôi phục trước hạn |
| 02:45–03:00 | Xác minh trạng thái, ghi nhận và kết thúc change window | Owner chấp nhận kết quả; ticket được cập nhật |

Nếu rollout chưa hoàn tất khi đến **rollback decision deadline**, không nên cố tiếp tục chỉ vì đã bắt đầu. Kế hoạch phải nêu rõ điểm dừng an toàn, cách giữ dịch vụ ổn định và ai có quyền quyết định. Cửa sổ kết thúc không được dùng làm lý do bỏ qua kiểm tra.

## 4. So sánh bốn chiến lược trong bối cảnh tuân thủ

Các chiến lược đều cần ticket, kiểm tra, người chịu trách nhiệm và bằng chứng theo chính sách. Khác biệt nằm ở cách chuyển phiên bản, phạm vi tác động, tài nguyên, khả năng rollback và loại ràng buộc thời gian mà chúng phù hợp.

### 4.1. Recreate

Recreate dừng các instance cũ rồi khởi chạy instance mới. Đây là lựa chọn dễ hiểu khi hệ thống cho phép downtime và không thể chạy hai phiên bản cùng lúc.

- **Downtime:** thường có khoảng gián đoạn giữa lúc dừng bản cũ và khi bản mới đạt readiness.
- **Tài nguyên:** thấp hơn các chiến lược phải giữ hai phiên bản cùng lúc, nhưng vẫn cần capacity để khởi chạy bản mới.
- **Rủi ro:** người dùng có thể mất khả năng truy cập trong thời gian thay thế; nếu bản mới lỗi, khởi chạy lại bản cũ tiếp tục tốn thời gian.
- **Tuân thủ/phê duyệt:** thường cần xác nhận rõ downtime được phép, thông báo người dùng và change window nếu ảnh hưởng dịch vụ. Có thể phù hợp với ứng dụng nội bộ hoặc hệ thống có lịch bảo trì cố định.
- **Rollback:** khởi chạy lại artifact cũ; cần dành thời gian trong cửa sổ và xác nhận dữ liệu vẫn tương thích.

Recreate không tự động đơn giản hóa yêu cầu tuân thủ. Thay đổi dữ liệu, quyền truy cập hoặc thành phần bảo mật vẫn cần review tương ứng.

### 4.2. Rolling Update

Rolling Update thay instance theo từng đợt, giữ một phần workload phục vụ trong khi phiên bản mới được tạo.

- **Downtime:** có thể gần bằng 0 nếu có đủ replica, capacity, readiness, xử lý kết nối và ứng dụng tương thích giữa hai phiên bản. Không có bảo đảm tuyệt đối.
- **Tài nguyên:** có thể kiểm soát bằng `maxSurge` và `maxUnavailable`; cần tài nguyên bổ sung cho Pod mới trong lúc chuyển.
- **Rủi ro:** nhiều phiên bản cùng tồn tại; lỗi có thể lan rộng khi rollout tiến triển. Cần quan sát theo phiên bản và dừng sớm khi vượt ngưỡng.
- **Tuân thủ/phê duyệt:** phù hợp với release window khi hệ thống cần hoạt động liên tục; quy trình nên xác định rõ điều kiện pause/resume và người được quyền tiếp tục rollout.
- **Rollback:** quay lại revision hoặc image trước đó; thao tác thay workload không hoàn tác migration hay side effect.

### 4.3. Blue-Green

Blue-Green giữ môi trường Blue đang phục vụ và dựng Green với phiên bản mới. Sau khi kiểm tra Green, hệ thống đổi router, load balancer hoặc Service sang Green.

- **Downtime:** cutover có thể nhanh và ít gián đoạn nếu định tuyến, kết nối và capacity được chuẩn bị đúng.
- **Tài nguyên:** thường cao vì cần chạy hai môi trường hoặc hai nhóm workload song song.
- **Rủi ro:** phần lớn traffic có thể chuyển sang Green trong một lần; nếu lỗi lọt qua kiểm thử, phạm vi ảnh hưởng tăng nhanh.
- **Tuân thủ/phê duyệt:** hữu ích khi cần kiểm tra độc lập trước cutover và có điểm phê duyệt rõ ràng ngay trước khi đổi traffic. Hồ sơ cần ghi ai duyệt thời điểm cutover và bằng chứng Green đã đạt tiêu chí.
- **Rollback:** chuyển traffic về Blue nếu Blue còn hoạt động và tương thích với dữ liệu đã được Green ghi.

### 4.4. Canary

Canary đưa một phần nhỏ request hoặc người dùng đến bản mới, quan sát rồi tăng dần phạm vi.

- **Downtime:** có thể gần bằng 0 nếu định tuyến và capacity tốt; vẫn có thể xảy ra lỗi cho nhóm Canary.
- **Tài nguyên:** cần giữ Stable và Canary cùng hoạt động; có thể cần thêm service mesh, ingress/load balancer hoặc bộ điều khiển progressive delivery.
- **Rủi ro:** giới hạn phạm vi tác động lúc đầu và tăng theo từng bước; hiệu quả phụ thuộc metrics, lượng traffic và khả năng nhận diện nhóm phiên bản.
- **Tuân thủ/phê duyệt:** phù hợp với thay đổi rủi ro cao khi cần các điểm kiểm soát theo từng nấc. Chính sách có thể yêu cầu người duyệt xác nhận trước khi tăng tỷ lệ hoặc cho phép tự động promote trong ngưỡng đã phê duyệt.
- **Rollback:** đưa tỷ lệ Canary về 0 và giữ Stable; cần kiểm tra dữ liệu/side effect đã phát sinh trong giai đoạn Canary.

### 4.5. Bảng so sánh lựa chọn

| Tiêu chí | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Downtime | Thường có | Có thể rất thấp | Có thể rất thấp | Có thể rất thấp |
| Tài nguyên bổ sung | Thấp | Thấp đến vừa, theo surge | Cao, thường gần gấp đôi workload | Vừa đến cao, tùy tỷ lệ và hạ tầng routing |
| Phạm vi tác động ban đầu | Toàn dịch vụ trong thời gian thay | Tăng dần theo đợt | Thường chuyển phần lớn/toàn bộ tại cutover | Bắt đầu nhỏ, tăng dần |
| Điểm phê duyệt quan trọng | Trước khi dừng bản cũ | Trước rollout và khi resume nếu cần | Trước cutover sang Green | Trước mỗi lần promote hoặc theo policy đã duyệt |
| Phù hợp cửa sổ bảo trì | Khi downtime được chấp nhận | Khi cần giữ dịch vụ và có người theo dõi | Khi cần cutover rõ ràng, có capacity song song | Khi cần giảm rủi ro theo từng bước và đủ metrics |
| Khả năng quay lại | Chậm hơn, khởi động bản cũ | Quay revision/image cũ | Có thể nhanh bằng đổi traffic | Có thể nhanh bằng đưa Canary về 0% |
| Rủi ro dữ liệu | Phụ thuộc migration | Hai phiên bản có thể cùng ghi | Green có thể đã ghi dữ liệu trước khi quay Blue | Stable và Canary có thể cùng ghi |

Không chiến lược nào thay thế được change approval, kiểm thử, giám sát hoặc kế hoạch phục hồi. Một Canary không có metrics và tiêu chí dừng chỉ là phân luồng traffic; một Blue-Green không có kiểm tra dữ liệu vẫn có thể khiến rollback thất bại.

## 5. Thiết kế cổng phát hành và quan sát trên Kubernetes

### 5.1. Điều kiện trước khi triển khai

Với một dịch vụ Kubernetes, checklist trước phát hành có thể bao gồm:

- Change ID còn hiệu lực, phạm vi và cửa sổ đã được duyệt.
- Artifact đúng digest, nguồn build xác định được, scan và kiểm thử bắt buộc đã đạt.
- Manifest đã review; namespace, cluster và context đúng môi trường production.
- Replica, quota, node capacity và giới hạn tài nguyên đủ cho chiến lược đã chọn.
- Readiness/startup/liveness probe phù hợp; Service/Ingress/Gateway chọn đúng workload.
- Migration có tính tương thích ngược; backup/restore đã được kiểm tra nếu mức rủi ro yêu cầu.
- Dashboard, alert, log/trace, người trực, tiêu chí dừng và lệnh rollback sẵn sàng.

Các bước có thể được tự động hóa bằng pipeline, policy engine hoặc GitOps controller. Một người phê duyệt cần thấy các thông tin đủ để đưa ra quyết định; không nên chỉ nhận thông báo “deploy production?” mà không có change ID, digest, phạm vi và rủi ro.

### 5.2. Ví dụ Rolling Update có kiểm soát

Đoạn manifest rút gọn sau minh họa một Deployment có 4 replica, cho phép thêm tối đa một Pod và không chủ động giảm số Pod sẵn sàng dưới mức mong muốn trong quá trình rollout:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api@sha256:REPLACE_WITH_APPROVED_DIGEST
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

`REPLACE_WITH_APPROVED_DIGEST` là chỗ giữ chỗ; cần thay bằng digest thực đã được kiểm tra trước khi apply. Với cấu hình trên, cần tài nguyên cho Pod surge. Nếu cluster thiếu capacity hoặc Pod mới không đạt readiness, rollout có thể chờ vô thời hạn theo giới hạn progress deadline và cần được xử lý.

Các lệnh kiểm tra minh họa:

```bash
kubectl -n production rollout status deployment/orders-api --timeout=300s
kubectl -n production get deployment orders-api
kubectl -n production get pods -l app=orders-api
kubectl -n production rollout history deployment/orders-api
```

Nếu phát hiện lỗi và policy cho phép rollback:

```bash
kubectl -n production rollout undo deployment/orders-api
kubectl -n production rollout status deployment/orders-api --timeout=300s
```

Pipeline nên lưu command/result, người hoặc service identity đã thực hiện, timestamp, Change ID và digest. Không nên lưu credential trong log. `rollout status` chỉ phản ánh tiến độ rollout theo Deployment; vẫn cần smoke test và metrics nghiệp vụ.

### 5.3. Pause/resume và phê duyệt giữa rollout

Trong một quy trình cần kiểm tra sau một đợt cập nhật, người vận hành có thể pause Deployment rollout:

```bash
kubectl -n production rollout pause deployment/orders-api
```

Sau khi xác minh theo tiêu chí được duyệt, tiếp tục:

```bash
kubectl -n production rollout resume deployment/orders-api
```

Pause/resume là cơ chế điều khiển tiến độ Deployment, không phải hệ thống approval đầy đủ. Cần kiểm soát ai được phép gọi lệnh, lưu lại quyết định, xác nhận đang ở đúng Change ID và có timeout/escalation nếu rollout bị pause quá lâu. Đừng để một rollout bị pause trong trạng thái không ai chịu trách nhiệm.

### 5.4. Blue-Green và Canary cần kiểm soát routing

Với Blue-Green, có thể giữ hai Deployment và đổi selector của Service sau khi Green được kiểm tra. Cần ghi nhận cấu hình trước/sau, người duyệt cutover, thời điểm đổi tuyến và điều kiện chuyển lại Blue.

Với Canary, Kubernetes Service tiêu chuẩn không tự chia chính xác 5% request sang phiên bản mới. Cần thành phần routing hỗ trợ tỷ lệ hoặc nhóm người dùng, ví dụ Ingress/load balancer, service mesh hay controller progressive delivery tương thích. Việc chia số Pod không đảm bảo chia request đúng tỷ lệ do keep-alive, session affinity và tải xử lý không đồng đều.

Trong cả hai trường hợp, người phê duyệt cần hiểu rõ:

- Traffic được chia theo request, connection, header, cookie hay nhóm người dùng?
- Metrics có tách Stable và Candidate không?
- Điều kiện promote, pause và rollback được định nghĩa ở đâu?
- Ai được quyền thay đổi routing và ai xác minh thay đổi đó?
- Nếu pipeline hoặc controller mất kết nối giữa chừng, trạng thái traffic cuối cùng được kiểm tra bằng cách nào?

## 6. Health check, dữ liệu và bằng chứng phục hồi

### 6.1. Xác định tiêu chí dừng có thể đo

Trước khi mở change window, thống nhất baseline và ngưỡng dừng. Ví dụ minh họa (không phải ngưỡng áp dụng chung):

| Tín hiệu | Câu hỏi cần trả lời | Hành động nếu vượt ngưỡng đã duyệt |
| --- | --- | --- |
| Readiness | Pod mới có thể nhận request không? | Pause rollout, kiểm tra log và dependency |
| Tỷ lệ 5xx/timeout | Lỗi có tăng so với baseline hoặc Stable không? | Dừng promote; rollback nếu xác nhận regression |
| p95/p99 latency | Độ trễ có vượt SLO hoặc ngưỡng change plan? | Không tăng traffic, kiểm tra saturation và dependency |
| CPU/memory/restart | Có OOM, throttling hoặc restart bất thường không? | Dừng rollout, điều tra resource/config |
| KPI nghiệp vụ | Tạo đơn, thanh toán hoặc xử lý giao dịch có suy giảm không? | Kích hoạt tiêu chí dừng theo owner nghiệp vụ |
| Database/queue | Migration, replication lag hoặc backlog có bất thường không? | Dừng bước tiếp theo, xử lý dữ liệu theo runbook |

Ngưỡng phải có cửa sổ quan sát, baseline và cách xử lý khi thiếu dữ liệu. Không nên promote chỉ vì dashboard không có cảnh báo nếu pipeline mất telemetry hoặc không đủ request để kết luận.

### 6.2. Tương thích dữ liệu quyết định khả năng rollback

Rolling Update, Blue-Green và Canary thường khiến phiên bản cũ và mới cùng chạy. Hãy dùng lộ trình **expand → migrate → contract**:

1. **Expand:** thêm cấu trúc mới theo cách phiên bản cũ vẫn đọc/ghi được; tránh xóa hoặc đổi nghĩa cột đang dùng.
2. **Migrate:** triển khai phiên bản hỗ trợ hợp đồng dữ liệu mới, backfill/đối soát dữ liệu và kiểm tra consumer.
3. **Contract:** chỉ xóa cấu trúc cũ khi không còn instance/consumer dùng nó và thời hạn rollback đã kết thúc theo quyết định được duyệt.

Đối chiếu cả database, message/event schema, cache, session, token và API client. Rollback workload không tự đảo ngược dữ liệu đã ghi hoặc message đã phát ra. Nếu migration không thể đảo ngược, cần phương án forward-fix, restore hoặc xử lý bù được đánh giá và phê duyệt trước.

### 6.3. Hồ sơ đóng phát hành

Sau khi phát hành, cập nhật Change ID với:

- Phiên bản/digest thực tế và môi trường đã thay đổi.
- Thời điểm bắt đầu, kết thúc, các lần pause/resume/promote và danh tính thực hiện.
- Kết quả readiness, smoke test, metrics và xác minh nghiệp vụ.
- Quyết định cuối: thành công, rollback, forward-fix hay mở incident; người chịu trách nhiệm.
- Sai lệch so với kế hoạch, lý do và hành động tiếp theo.

Nếu rollback, ghi lại phiên bản quay về, thời gian khôi phục, dữ liệu hoặc request bị ảnh hưởng và xác minh sau phục hồi. Bằng chứng nên đủ để người không trực tiếp tham gia có thể tái dựng điều gì đã xảy ra.

## 7. Tình huống thực tế và cách ra quyết định

### Tình huống A — Dịch vụ nội bộ có lịch bảo trì

Một ứng dụng báo cáo nội bộ chỉ được sử dụng trong giờ hành chính. Chủ hệ thống cho phép gián đoạn 20 phút vào 22:00; cluster có ít tài nguyên và ứng dụng không hỗ trợ hai phiên bản cùng chạy.

**Phân tích:** Recreate có thể phù hợp nếu kiểm thử cho thấy dừng/khởi động và smoke test nằm trong giới hạn 20 phút. Cần phê duyệt cửa sổ, thông báo người dùng, chuẩn bị image cũ và dành thời gian rollback. Nếu không thể chứng minh khôi phục trong cửa sổ, cần chọn lịch khác hoặc thiết kế lại cách triển khai.

### Tình huống B — API giao dịch cần hoạt động liên tục

API có nhiều replica, không được phép chủ động ngắt dịch vụ, cluster còn capacity cho một Pod surge. Hai phiên bản có thể cùng hoạt động với schema hiện tại.

**Phân tích:** Rolling Update với `maxSurge: 1`, `maxUnavailable: 0` là ứng viên hợp lý. Cần kiểm tra readiness, xử lý graceful shutdown, connection draining, compatibility và khả năng cluster cấp phát Pod mới. Phê duyệt gắn với digest cụ thể; rollout có người trực, ngưỡng dừng và kế hoạch `rollout undo`. Không cam kết zero downtime chỉ dựa trên hai tham số này.

### Tình huống C — Dịch vụ thanh toán cần điểm cutover rõ ràng

Đội vận hành muốn kiểm tra toàn bộ phiên bản mới trên môi trường độc lập trước khi chuyển traffic; ngân sách cho phép giữ hai môi trường trong thời gian ngắn.

**Phân tích:** Blue-Green giúp tạo điểm phê duyệt rõ trước cutover. Cần xác minh Green đã đạt smoke test, capacity và security policy; xác định ai có quyền đổi routing; kiểm tra Blue có thể đọc dữ liệu do Green ghi trước khi dựa vào rollback. Change window phải bao gồm thời gian cutover, quan sát và quay lại nếu cần.

### Tình huống D — Thay đổi logic tính phí có rủi ro cao

Hệ thống có lượng request đủ lớn, metrics phân tách theo phiên bản và router hỗ trợ trọng số. Chủ nghiệp vụ yêu cầu giới hạn tác động ban đầu và xem xét kết quả trước khi mở rộng.

**Phân tích:** Canary phù hợp. Hồ sơ thay đổi cần ghi các nấc traffic, thời gian quan sát, ngưỡng 5xx/latency và KPI tính phí, người có quyền promote. Nếu chỉ số vượt ngưỡng, đưa Canary về 0 và xác minh Stable; đối soát các giao dịch đã xử lý bởi Canary trước khi đóng incident/change.

### Tình huống E — Lỗ hổng nghiêm trọng trong thời gian change freeze

Một thư viện có lỗ hổng nghiêm trọng ảnh hưởng production. Chính sách tổ chức đang trong kỳ change freeze.

**Phân tích:** Không tự ý bỏ qua freeze. Kích hoạt quy trình emergency change đã được tổ chức định nghĩa, đánh giá phạm vi ảnh hưởng, ghi nhận lý do, xin phê duyệt từ người có thẩm quyền trực và chọn chiến lược giảm rủi ro phù hợp. Có thể cần phát hành nhanh nhưng vẫn phải giữ bằng chứng, kiểm tra sau triển khai và hậu kiểm theo thời hạn chính sách. Quyền ngoại lệ phải được định nghĩa trước, không tạo ra sau khi đã triển khai.

## 8. Checklist trước, trong và sau phát hành

### Trước phát hành

- [ ] Xác định nguồn yêu cầu tuân thủ và phân loại rủi ro thay đổi.
- [ ] Change ID mô tả đúng dịch vụ, môi trường, phạm vi và artifact digest.
- [ ] Các kiểm thử, scan, review và kiểm tra policy bắt buộc đã đạt.
- [ ] Đúng người đã phê duyệt đúng phạm vi, thời gian và phiên bản.
- [ ] Change/maintenance window hợp lệ; không vi phạm change freeze hoặc nghĩa vụ thông báo.
- [ ] Chiến lược, capacity, health check, tiêu chí dừng và người trực đã sẵn sàng.
- [ ] Tương thích dữ liệu, backup/restore và rollback đã được đánh giá theo mức rủi ro.

### Trong phát hành

- [ ] Xác nhận cluster, namespace, image digest và Change ID trước thao tác.
- [ ] Ghi nhận thời điểm bắt đầu, người thực hiện và các thay đổi routing/replica.
- [ ] Theo dõi readiness, lỗi, latency, tài nguyên, dependency và KPI nghiệp vụ.
- [ ] Chỉ promote/resume khi đạt tiêu chí và có phê duyệt theo quy trình.
- [ ] Dừng hoặc rollback khi vượt ngưỡng; thông báo incident theo quy trình.
- [ ] Theo dõi thời gian còn lại của change window và rollback decision deadline.

### Sau phát hành

- [ ] Smoke test và xác minh nghiệp vụ đạt; phiên bản thực tế đúng với kế hoạch.
- [ ] Xác nhận không còn rollout hoặc thay đổi routing ở trạng thái ngoài dự kiến.
- [ ] Lưu approvals, logs, metrics, digest, kết quả và sai lệch vào hồ sơ.
- [ ] Nếu có rollback/incident, ghi lại thời gian phục hồi và tác động dữ liệu.
- [ ] Chủ dịch vụ xác nhận kết quả; đóng change record hoặc chuyển sang quy trình xử lý tiếp theo.

## 9. Những lỗi thiết kế quy trình thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Phê duyệt chung chung, không gắn digest hoặc phạm vi | Artifact sau cùng có thể khác artifact đã duyệt | Gắn approval với release ID, digest, môi trường và thời hạn |
| Người triển khai tự duyệt thay đổi rủi ro cao | Thiếu kiểm tra độc lập | Phân tách nhiệm vụ hoặc áp dụng kiểm soát bù có thể kiểm toán |
| Chọn giờ ít traffic nhưng không có người trực | Sự cố kéo dài, không đủ khả năng rollback | Lập lịch theo cả traffic, phụ thuộc và năng lực hỗ trợ |
| Bắt đầu quá muộn trong change window | Không còn thời gian quan sát hoặc phục hồi | Lập lịch ngược, đặt deadline dừng và dành buffer rollback |
| Coi `kubectl apply` thành công là phát hành thành công | Workload có thể chưa Ready hoặc nghiệp vụ vẫn lỗi | Kiểm tra rollout, smoke test, metrics và KPI |
| Canary không có routing/metrics theo phiên bản | Không biết bản mới thực sự nhận bao nhiêu traffic và có lỗi gì | Dùng router hỗ trợ và telemetry tách biệt |
| Rollback chỉ đổi image, bỏ qua schema | Bản cũ không đọc được dữ liệu mới | Thiết kế migration tương thích ngược và phương án phục hồi dữ liệu |
| Ngoại lệ emergency không được ghi nhận | Không chứng minh được ai cho phép và vì sao | Ghi nhận ngay, hậu kiểm theo quy trình đã định nghĩa |

## 10. Bài tập thực hành

### Bài tập 1 — Xác định điều kiện phê duyệt

Một bản phát hành thay đổi API và thêm cột database. Hãy viết tối thiểu năm điều kiện phải đạt trước production, chỉ rõ điều kiện nào do pipeline tự kiểm tra và điều kiện nào cần người phê duyệt.

**Gợi ý:** kiểm thử tương thích, migration plan, image digest, review quyền truy cập, ticket/change ID, chủ dịch vụ xác nhận, người duyệt theo phân loại rủi ro, cửa sổ hợp lệ và rollback plan.

### Bài tập 2 — Chọn cửa sổ bảo trì

Một dịch vụ phục vụ khách hàng ở Việt Nam và Singapore, có batch đối soát lúc 01:00 UTC. Đội triển khai chỉ có người trực tại Việt Nam. Hãy đề xuất cách xác định cửa sổ và những bên cần thông báo.

**Gợi ý:** đổi và ghi rõ múi giờ; phân tích giờ cao điểm ở cả hai khu vực; tránh batch và các dependency liên quan; xác nhận người trực có thể xử lý hệ thống downstream; kiểm tra SLA và nghĩa vụ thông báo trước khi chốt.

### Bài tập 3 — Chọn chiến lược với giới hạn tài nguyên

Cluster chỉ đủ thêm 1 Pod, API có 4 replica và cần duy trì phục vụ. Đội muốn dùng Canary 5% nhưng chưa có traffic router hỗ trợ trọng số. Hãy đề xuất phương án trước mắt và các năng lực cần bổ sung để thực hiện Canary.

**Gợi ý:** Rolling Update có thể phù hợp với `maxSurge: 1`, `maxUnavailable: 0` nếu đủ điều kiện readiness/capacity và dữ liệu tương thích. Muốn Canary theo tỷ lệ request cần router/controller hỗ trợ, metrics theo phiên bản và tiêu chí promote/rollback. Chia replica không bảo đảm đúng 5% request.

### Bài tập 4 — Quyết định trong change window

Trong cửa sổ 60 phút, Canary 5% cho thấy tỷ lệ lỗi thấp hơn ngưỡng nhưng p95 latency tăng 30% so với Stable. Dashboard nghiệp vụ chưa có đủ dữ liệu. Người phê duyệt đang offline.

Hãy quyết định có tăng lên 25% không, nêu bằng chứng cần có và hành động tiếp theo.

**Gợi ý:** không tăng khi một tín hiệu quan trọng đang suy giảm và KPI chưa đủ dữ liệu. Thực hiện pause theo runbook, kiểm tra nguyên nhân/telemetry, liên hệ người có thẩm quyền hoặc áp dụng tiêu chí dừng đã được duyệt. Theo dõi rollback decision deadline; không tự tạo quyền phê duyệt mới.

## Ghi nhớ

- Tuân thủ phải được chuyển thành **điều kiện kiểm tra, người chịu trách nhiệm và bằng chứng**.
- Phê duyệt cần gắn với đúng **artifact, môi trường, phạm vi và thời gian**; thay đổi rủi ro cao có thể cần phân tách nhiệm vụ.
- Cửa sổ bảo trì, cửa sổ thay đổi và cửa sổ phát hành có mục đích khác nhau; chọn giờ phải xét traffic, phụ thuộc, người trực và đủ thời gian rollback.
- Recreate phù hợp khi downtime được chấp nhận; Rolling Update thay theo đợt; Blue-Green tạo điểm cutover; Canary giới hạn traffic ban đầu và tăng dần theo metrics.
- Kubernetes và cloud cung cấp cơ chế thực thi, nhưng approval, policy, routing, giám sát và hồ sơ cần được thiết kế thành quy trình hoàn chỉnh.
- Rollback ứng dụng không tự hoàn tác dữ liệu. Tương thích schema và kế hoạch phục hồi phải được đánh giá trước phát hành.
