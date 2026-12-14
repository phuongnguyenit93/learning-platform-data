# Thời hạn thông tin xác thực và khả năng thu hồi

Thông tin xác thực (credential) cho phép người hoặc workload chứng minh danh tính và truy cập tài nguyên. Trong pipeline CI/CD, credential có thể là access token, personal access token (PAT), SSH key, khóa ứng dụng, khóa ký, mật khẩu dịch vụ, webhook secret, chứng thư hoặc token do nền tảng cấp cho một job. Mỗi loại có thời gian hiệu lực và cơ chế thu hồi khác nhau. Nếu credential tồn tại lâu hơn nhu cầu, được chia sẻ giữa nhiều job hoặc không thể thu hồi nhanh, một lần lộ lọt có thể trở thành quyền truy cập kéo dài vào repository, registry, cloud hoặc môi trường production.

Quản lý vòng đời credential cần trả lời bốn câu hỏi: credential được cấp cho ai hoặc workload nào; cần tồn tại trong bao lâu; làm thế nào để thay thế mà không gây gián đoạn; và làm thế nào chứng minh credential cũ đã mất hiệu lực ở mọi nơi có thể sử dụng nó. Ngày hết hạn chỉ là một lớp bảo vệ. Một credential có thời hạn ngắn vẫn nguy hiểm nếu quyền quá rộng; một credential đã bị thu hồi ở hệ thống gốc vẫn có thể còn được chấp nhận bởi cache, session hoặc dịch vụ chưa cập nhật trạng thái.

Trong bảo vệ pipeline, mục tiêu là cấp credential đúng thời điểm, đúng phạm vi, tự động hết hạn khi không còn cần thiết và có thể thu hồi khi tác vụ kết thúc hoặc xảy ra sự cố. Quy trình phải bao quát cả credential do nền tảng CI/CD cấp và credential của các hệ thống bên ngoài mà job truy cập.

## 1. Phân biệt thời hạn, hết hạn, xoay vòng và thu hồi

Các khái niệm này liên quan nhưng không thay thế nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Thời hạn hiệu lực (lifetime) | Khoảng thời gian credential được phép sử dụng | Token workload có hiệu lực trong vài phút |
| Hết hạn (expiration) | Thời điểm credential tự động không còn hợp lệ theo cơ chế xác minh | Chứng thư hoặc token vượt thời điểm exp |
| Xoay vòng (rotation) | Thay credential hiện tại bằng credential mới theo quy trình có kiểm soát | Tạo key mới, cập nhật dịch vụ rồi vô hiệu hóa key cũ |
| Thu hồi (revocation) | Chủ động làm credential không còn được chấp nhận trước hoặc sau thời điểm hết hạn | Thu hồi PAT, xóa deploy key hoặc vô hiệu hóa chứng thư |
| Vô hiệu hóa (disable) | Chặn một danh tính hoặc credential khỏi hoạt động theo cơ chế của hệ thống | Khóa tài khoản máy hoặc tắt app installation |
| Hủy bỏ quyền (deauthorization) | Loại bỏ quyền truy cập đã cấp cho ứng dụng hoặc workload | Gỡ OAuth grant hoặc thu hồi quyền cài đặt ứng dụng |

Hết hạn thường được kiểm tra khi credential được sử dụng. Thu hồi đòi hỏi hệ thống có cách nhận biết credential không còn được phép, chẳng hạn danh sách thu hồi, introspection, trạng thái key, xóa public key đã đăng ký hoặc vô hiệu hóa principal. Một số loại token tự chứa thông tin xác thực và không truy vấn trạng thái trung tâm ở mỗi lần sử dụng; trong trường hợp đó, thu hồi có thể không có hiệu lực tức thì nếu hệ thống tiêu thụ không kiểm tra trạng thái hoặc không hỗ trợ denylist.

Xoay vòng là quy trình thay thế credential, còn thu hồi là hành động làm credential cũ mất hiệu lực. Một lần xoay vòng chỉ hoàn tất khi credential mới hoạt động đúng và credential cũ đã bị vô hiệu hóa hoặc hết hạn theo kế hoạch. Tạo một key mới mà vẫn để key cũ hoạt động vô thời hạn không phải là xoay vòng hoàn chỉnh.

## 2. Lập kiểm kê credential theo mục đích và quyền

Không thể quản lý thời hạn nếu không biết credential nào đang tồn tại và nơi nào sử dụng chúng. Hãy duy trì kiểm kê tập trung, liên kết mỗi credential với danh tính, tác vụ, tài nguyên và chủ sở hữu.

| Trường kiểm kê | Nội dung cần ghi |
|---|---|
| Credential ID | Định danh hoặc tên tham chiếu; không ghi giá trị bí mật |
| Loại credential | Token, PAT, SSH key, app key, signing key, certificate, password hoặc webhook secret |
| Danh tính | User, service account, application, runner hoặc workload |
| Mục đích | Tác vụ tự động cụ thể cần credential |
| Chủ sở hữu | Nhóm chịu trách nhiệm nghiệp vụ và kỹ thuật |
| Issuer/source | Hệ thống cấp credential hoặc nơi đăng ký public key |
| Consumer | Job, service, runner, registry, cloud role hoặc môi trường sử dụng |
| Scope và quyền | Repository, API, resource, hành động đọc/ghi/ký/deploy |
| Thời điểm cấp | Ngày tạo hoặc lần phát hành gần nhất |
| Thời điểm hết hạn | Expiration hoặc thời hạn rà soát bắt buộc |
| Cơ chế xoay vòng | Tự động, định kỳ, theo sự kiện hoặc thủ công có kiểm soát |
| Cơ chế thu hồi | API, console, key deletion, denylist, identity disable hoặc quy trình nhà cung cấp |
| Phụ thuộc | Secret store, pipeline, cache, runner, deployment controller và dịch vụ downstream |
| Bằng chứng | Audit event, lần sử dụng gần nhất, kết quả kiểm thử thu hồi |

Không lưu giá trị token, private key hoặc mật khẩu trong kiểm kê. Có thể lưu fingerprint, key ID, version ID hoặc định danh do secret manager cung cấp để đối chiếu mà không làm lộ bí mật.

Kiểm kê cần được cập nhật tự động khi credential được tạo, thay thế, thu hồi hoặc thay đổi scope. Với credential không thể phát hiện tự động, cần quy trình đăng ký trước khi sử dụng. Credential không có chủ sở hữu, không có mục đích hoặc không xác định được nơi sử dụng phải được xem là khoản nợ bảo mật cần điều tra và xử lý.

## 3. Chọn thời hạn theo rủi ro và nhu cầu thực tế

Không có một thời hạn duy nhất phù hợp cho mọi credential. Thời hạn nên ngắn nhất có thể mà vẫn đáp ứng tác vụ và khả năng vận hành. Khi chọn TTL (time to live), hãy cân nhắc:

- Mức độ nhạy cảm của tài nguyên mà credential truy cập.
- Quyền hiệu lực: chỉ đọc hay có thể ghi source, ký artifact, publish hoặc deploy.
- Mức độ tin cậy của workload và runner.
- Khả năng cấp credential mới tự động.
- Khả năng thu hồi và thời gian lan truyền trạng thái thu hồi.
- Thời lượng công việc, retry và thời gian xử lý sự cố.
- Hậu quả nếu credential bị lộ ngay sau khi được cấp.
- Yêu cầu tương thích của hệ thống đích.

Một nguyên tắc thực hành là credential chỉ nên tồn tại trong khoảng thời gian cần thiết cho tác vụ và phần đệm vận hành có lý do. Job kiểm tra ngắn thường không cần token tồn tại nhiều ngày. Job deploy dài có thể cần credential sống đủ lâu để hoàn tất rollout, nhưng nên dùng cơ chế gia hạn có kiểm soát hoặc cấp lại theo phiên thay vì một khóa dài hạn không giới hạn.

| Loại credential | Hướng quản lý thời hạn |
|---|---|
| Token CI do nền tảng cấp | Dùng TTL mặc định ngắn của nền tảng; không sao chép hoặc lưu để dùng lại ngoài job |
| OIDC workload token | Chỉ phát hành khi job cần; giới hạn audience, subject và thời hạn |
| Cloud STS/session credential | Cấp theo role và tác vụ; TTL đủ cho job, có thể cấp lại theo phiên nếu policy cho phép |
| PAT | Chọn thời hạn ngắn nhất được hỗ trợ; giới hạn repository và permission; đặt ngày rà soát |
| SSH deploy key | Dùng riêng theo repository/tác vụ; quản lý như credential dài hạn, xoay vòng và kiểm tra lần dùng |
| App private key | Bảo vệ nghiêm ngặt; dùng để tạo token cài đặt ngắn hạn; có kế hoạch xoay vòng khóa |
| Signing key | Theo chính sách khóa và hệ thống ký; ưu tiên KMS/HSM hoặc dịch vụ ký với quyền theo workload |
| Webhook secret | Xoay vòng theo chính sách và khi nghi lộ; hỗ trợ giai đoạn chuyển đổi secret cũ/mới |
| Certificate | Theo thời hạn chứng thư và khả năng tự động gia hạn; theo dõi trước khi hết hạn |
| Mật khẩu dịch vụ | Tránh nếu có danh tính workload; nếu bắt buộc, đặt thời hạn và xoay vòng có kiểm thử |

Thời hạn ngắn giảm cửa sổ sử dụng sau khi lộ, nhưng không tự động giảm quyền hoặc ngăn hành động trong thời gian token còn hiệu lực. Kết hợp TTL ngắn với scope hẹp, runner cô lập, audit và giới hạn mạng để giảm cả khả năng lạm dụng lẫn phạm vi tác động.

## 4. Ưu tiên credential ngắn hạn và danh tính workload

Credential ngắn hạn được cấp cho một phiên hoặc một tác vụ rồi tự hết hạn. Cơ chế này phù hợp với pipeline vì mỗi job thường có thể chứng minh danh tính của mình với nền tảng CI/CD hoặc identity provider.

Một luồng điển hình:

~~~mermaid
sequenceDiagram
    participant J as CI Job
    participant I as Identity Provider
    participant S as Secret hoặc Cloud Service
    J->>I: Yêu cầu token bằng danh tính workload
    I->>I: Kiểm tra issuer, subject, audience và policy
    I-->>J: Cấp credential ngắn hạn
    J->>S: Truy cập tài nguyên theo scope
    S-->>J: Kết quả tác vụ
    J->>J: Kết thúc và hủy môi trường
    Note over J,S: Credential hết hạn theo TTL
~~~

Các kiểm soát quan trọng:

- Xác minh issuer của token đến từ nền tảng CI/CD được tin cậy.
- Giới hạn audience để token chỉ dùng được cho dịch vụ dự kiến.
- Giới hạn subject hoặc điều kiện tương đương theo tổ chức, repository, workflow, ref và environment.
- Không cho phép mọi repository hoặc mọi branch cùng nhận một role nhạy cảm.
- Cấp quyền ở cấp tài nguyên và hành động cần thiết.
- Chỉ yêu cầu token khi job cần thực hiện thao tác; không phát hành từ đầu workflow nếu chưa cần.
- Không lưu token vào artifact, cache hoặc output giữa các job.
- Dùng credential riêng cho publish và deploy; không chia sẻ session của job build.
- Theo dõi việc cấp và sử dụng token bằng log của identity provider và hệ thống đích.

OIDC không có nghĩa là mọi job đều đáng tin. Identity provider chỉ xác minh các claim và điều kiện đã cấu hình; nếu trust policy quá rộng, workload không tin cậy vẫn có thể nhận credential. Cần kiểm thử các trường hợp sai repository, sai branch, sai workflow hoặc sai environment để chứng minh việc cấp token bị từ chối.

## 5. Quản lý credential dài hạn khi chưa thể thay thế

Một số hệ thống cũ hoặc dịch vụ bên ngoài chỉ hỗ trợ PAT, SSH key, API key hoặc mật khẩu tĩnh. Khi chưa thể chuyển sang credential ngắn hạn, cần giới hạn rủi ro bằng các biện pháp bổ sung:

- Ghi nhận lý do kỹ thuật khiến credential dài hạn vẫn cần thiết.
- Gắn credential với một danh tính và một mục đích cụ thể.
- Giới hạn scope, repository, IP/network path hoặc resource khi hệ thống hỗ trợ.
- Lưu trong secret manager có kiểm soát truy cập và audit.
- Không cấp credential cho job xử lý mã chưa tin cậy.
- Đặt ngày hết hạn hoặc ngày bắt buộc xem xét lại.
- Xoay vòng theo lịch và khi có sự kiện thay đổi chủ sở hữu, runner hoặc nhà cung cấp.
- Giám sát lần sử dụng bất thường, vị trí truy cập và hành động vượt mục đích.
- Chuẩn bị credential thay thế và quy trình thu hồi đã được kiểm thử.
- Lập kế hoạch loại bỏ credential tĩnh khi dịch vụ hỗ trợ cơ chế hiện đại hơn.

Không nên để credential dài hạn trở thành giải pháp mặc định chỉ vì dễ cấu hình. Nếu buộc phải dùng, rủi ro và biện pháp bù trừ cần được ghi nhận, có chủ sở hữu và được rà soát định kỳ.

## 6. Xoay vòng credential mà không gây gián đoạn

Xoay vòng an toàn cần quản lý cả phía cấp credential và tất cả consumer. Một quy trình vội vàng có thể khiến job đang chạy thất bại, service mất kết nối hoặc credential cũ tiếp tục hoạt động ngoài dự kiến.

Quy trình tham chiếu:

1. **Khám phá phụ thuộc:** xác định mọi job, runner, service, secret store và hệ thống đang sử dụng credential.
2. **Kiểm tra khả năng thay thế:** xác nhận consumer hỗ trợ nhiều key cùng lúc hoặc có cơ chế cập nhật không gián đoạn.
3. **Tạo credential mới:** tạo key/token mới với cùng hoặc hẹp hơn scope cần thiết; tránh tăng quyền trong lúc xoay vòng.
4. **Lưu phiên bản mới:** cập nhật secret manager hoặc hệ thống phân phối secret, ghi version ID và thời điểm.
5. **Chuyển consumer:** triển khai cập nhật theo nhóm, khởi động lại hoặc làm mới session theo yêu cầu.
6. **Kiểm tra hoạt động:** xác nhận tác vụ hợp lệ hoạt động bằng credential mới và log không còn cho thấy consumer dùng credential cũ.
7. **Thu hồi credential cũ:** vô hiệu hóa key/token cũ tại issuer hoặc resource server.
8. **Xác minh thu hồi:** thử truy cập bằng credential cũ phải bị từ chối; kiểm tra consumer và log.
9. **Cập nhật kiểm kê:** ghi thời điểm xoay vòng, người thực hiện, phiên bản mới và bằng chứng.
10. **Theo dõi sau thay đổi:** giám sát lỗi xác thực và hoạt động bất thường trong khoảng thời gian phù hợp.

Với hệ thống hỗ trợ hai credential đồng thời, có thể dùng giai đoạn overlap ngắn: credential mới được kích hoạt, consumer chuyển sang dùng credential mới, sau đó credential cũ bị thu hồi. Giai đoạn overlap cần có thời hạn và điều kiện kết thúc; không để hai khóa cùng hoạt động vô thời hạn.

Với hệ thống chỉ cho phép một key, cần có cửa sổ bảo trì hoặc cơ chế chuyển đổi được nhà cung cấp hỗ trợ. Không xóa key cũ trước khi xác nhận phương án thay thế, trừ khi key cũ bị lộ và việc duy trì nó tạo nguy cơ lớn hơn. Trong sự cố, ưu tiên containment và chấp nhận gián đoạn có kiểm soát nếu cần.

## 7. Thu hồi credential và vô hiệu hóa quyền truy cập

Thu hồi cần được thiết kế trước khi credential được cấp. Mỗi loại credential cần có nơi quản lý trạng thái và một quy trình thực hiện rõ ràng.

| Loại credential | Hành động thu hồi thường dùng | Bằng chứng cần xác minh |
|---|---|---|
| PAT | Revoke token hoặc vô hiệu hóa token tại tài khoản/nhà cung cấp | API sử dụng token cũ bị từ chối |
| SSH/deploy key | Xóa public key hoặc deploy key khỏi repository/service | Kết nối bằng private key cũ thất bại |
| App private key | Thu hồi hoặc xóa key trong cấu hình ứng dụng; thay key ở consumer | Không thể tạo token mới bằng key cũ |
| Installation/OAuth token | Gỡ installation, revoke grant hoặc token theo API nhà cung cấp | Quyền ứng dụng không còn được chấp nhận |
| OIDC/STS credential | Hết hạn session, thay trust policy, disable role hoặc principal | Không cấp được session mới; session cũ hết hiệu lực theo giới hạn |
| Webhook secret | Thay secret xác minh và loại bỏ secret cũ | Payload ký bằng secret cũ bị từ chối sau giai đoạn chuyển đổi |
| Certificate | Revoke certificate, cập nhật trust store hoặc denylist theo hệ thống | Chứng thư cũ không được chấp nhận ở điểm xác minh |
| Signing key | Disable key/version hoặc ngừng cho phép ký; cập nhật policy xác minh | Không thể tạo chữ ký mới bằng key cũ; trạng thái key được ghi nhận |
| Mật khẩu dịch vụ | Đổi mật khẩu, khóa tài khoản hoặc disable principal | Đăng nhập bằng mật khẩu cũ bị từ chối |

Thu hồi credential không nhất thiết đồng nghĩa xóa danh tính. Nếu service account vẫn cần tồn tại, có thể giữ principal nhưng loại bỏ credential hoặc quyền cụ thể. Ngược lại, nếu danh tính không còn được sử dụng, cần disable principal và kiểm tra các credential khác gắn với nó.

Không chỉ xóa secret trong CI/CD. Nếu token vẫn còn hợp lệ tại API đích, người đã lấy được token vẫn có thể sử dụng nó từ bên ngoài. Thu hồi phải diễn ra ở nơi xác minh credential hoặc tại hệ thống cấp phát có khả năng làm credential mất hiệu lực.

## 8. Hiểu độ trễ và giới hạn của thu hồi

Một yêu cầu revoke thành công ở hệ thống quản lý chưa chắc làm mọi request đang hoạt động bị chặn ngay lập tức. Các hệ thống phân tán có thể lưu trạng thái trong cache, xác minh JWT cục bộ hoặc duy trì session đã được cấp.

Các nguồn độ trễ thường gặp:

- Token tự chứa (self-contained token) được xác minh bằng chữ ký và claim mà không gọi issuer.
- Resource server cache trạng thái token, key hoặc policy.
- Session đã được thiết lập trước thời điểm thu hồi vẫn còn hiệu lực.
- Runner giữ token trong biến môi trường hoặc tiến trình đang chạy.
- Secret manager đã cập nhật nhưng consumer chưa tải phiên bản mới.
- Certificate revocation information chưa được phân phối hoặc điểm xác minh không kiểm tra trạng thái thu hồi.
- Dịch vụ downstream có cache credential hoặc connection pool.
- Job đang chạy có thể tiếp tục thao tác nếu quyền đã được xác thực lúc bắt đầu.

Vì vậy, mỗi loại credential cần có một mục tiêu thời gian thu hồi (revocation objective) và cách kiểm tra. Ví dụ, tổ chức có thể đặt mục tiêu khóa PAT trong vài phút, nhưng cần xác minh nền tảng và API thực sự áp dụng trạng thái revoke nhanh đến đâu. Không được cam kết thu hồi tức thì nếu cơ chế kỹ thuật không bảo đảm điều đó.

Các biện pháp giảm độ trễ:

- Dùng TTL ngắn để giới hạn tuổi tối đa của token tự chứa.
- Dùng introspection hoặc kiểm tra trạng thái trung tâm khi phù hợp.
- Giảm thời gian cache trạng thái và hỗ trợ invalidation.
- Thu hồi refresh token để ngăn tạo session mới.
- Kết thúc job và hủy runner đang giữ credential.
- Disable principal hoặc role nếu cần chặn toàn bộ phiên mới.
- Thu hồi quyền ở resource server và kiểm tra các session đã mở.
- Chặn network path hoặc cô lập service trong giai đoạn containment nếu chưa thể thu hồi hoàn toàn.

Khi đánh giá, hãy phân biệt **không thể tạo credential mới**, **không thể xác thực request mới** và **các session đang hoạt động đã bị chấm dứt**. Đây là ba kết quả khác nhau và có thể cần các hành động riêng.

## 9. Ứng phó khi credential bị lộ hoặc nghi bị lạm dụng

Khi credential có dấu hiệu bị lộ, thời gian xử lý rất quan trọng. Cần có runbook cho từng loại credential và xác định ai có quyền thực hiện revoke khẩn cấp.

Trình tự tham khảo:

1. **Xác định phạm vi:** loại credential, ID/version, principal, quyền, tài nguyên và consumer bị ảnh hưởng.
2. **Bảo toàn bằng chứng:** lưu audit, log xác thực, workflow run, metadata runner và thời điểm phát hiện. Không sao chép giá trị bí mật vào ticket hoặc log.
3. **Chặn sử dụng:** revoke token/key, disable principal hoặc role, thu hồi grant và chặn session theo khả năng hệ thống.
4. **Cô lập workload:** dừng job, hủy runner hoặc cô lập network nếu credential có thể đang được dùng từ môi trường bị xâm nhập.
5. **Kiểm tra hoạt động:** truy vấn log từ issuer, resource server, repository, registry và cloud để tìm hành động bất thường.
6. **Đánh giá tác động:** xác định dữ liệu đã đọc, thay đổi đã ghi, artifact đã publish và môi trường đã triển khai.
7. **Thay credential:** cấp credential mới với scope tối thiểu sau khi nguyên nhân lộ lọt được xử lý.
8. **Khôi phục dịch vụ:** cập nhật consumer, kiểm tra tác vụ hợp lệ và khôi phục pipeline theo thứ tự an toàn.
9. **Xác minh không còn truy cập:** thử credential cũ, rà soát bản sao và kiểm tra session.
10. **Ghi nhận và cải thiện:** cập nhật kiểm kê, nguyên nhân gốc, thời gian revoke và biện pháp phòng ngừa.

Nếu chưa thể thu hồi ngay, có thể giảm quyền hoặc chặn đường mạng đến resource server trong lúc xử lý. Biện pháp tạm thời cần có chủ sở hữu và thời hạn. Không để credential bị nghi lộ tiếp tục hoạt động chỉ vì chưa chuẩn bị xong credential thay thế.

Không đưa giá trị token hoặc private key vào báo cáo sự cố. Dùng ID, fingerprint hoặc version ID để đối chiếu. Nếu bí mật đã xuất hiện trong repository, log hoặc artifact, cần xử lý bản sao và lịch sử liên quan; xóa dòng hiện tại không làm credential cũ mất hiệu lực.

## 10. Quản lý secret version và phân phối đến consumer

Secret manager thường lưu nhiều phiên bản secret. Cần có quy ước rõ về phiên bản đang hoạt động, phiên bản sắp thay thế và phiên bản đã thu hồi.

Một trạng thái tham khảo:

| Trạng thái | Ý nghĩa | Consumer được phép sử dụng? |
|---|---|---|
| Pending | Đã tạo nhưng chưa được triển khai | Không |
| Active | Phiên bản đang được sử dụng hợp lệ | Có |
| Staged | Phiên bản mới được phân phối thử nghiệm | Chỉ consumer được chỉ định |
| Retiring | Đang chuyển khỏi phiên bản cũ | Chỉ trong cửa sổ overlap được phê duyệt |
| Revoked | Đã vô hiệu hóa | Không |
| Destroyed | Bí mật đã bị xóa theo chính sách | Không |

Consumer cần lấy secret theo danh tính workload và chỉ đọc đúng secret/version được phép. Tránh gắn mọi job vào alias "latest" nếu việc đổi phiên bản có thể làm thay đổi credential bất ngờ giữa các lần chạy. Khi dùng alias động, cần kiểm soát ai được chuyển alias, audit thay đổi và có thể rollback phiên bản phân phối khi lỗi.

Sau khi secret được cập nhật, xác minh consumer đã nạp phiên bản mới. Một số service chỉ đọc secret khi khởi động; số khác có thể tự refresh. Cần biết hành vi thực tế để lập kế hoạch restart hoặc reload. Nếu consumer giữ credential trong bộ nhớ, xóa secret trong kho không tự động xóa bản đang được tiến trình sử dụng.

Không tạo log chứa giá trị secret khi kiểm tra phiên bản. Có thể so sánh version ID hoặc fingerprint an toàn, và dùng phép thử xác thực đến resource server để chứng minh consumer đang dùng credential mới.

## 11. Xử lý credential theo từng lớp của pipeline

Credential trong CI/CD xuất hiện ở nhiều lớp, do đó việc thu hồi cần xem xét chuỗi phụ thuộc.

| Lớp | Credential thường gặp | Kiểm soát vòng đời |
|---|---|---|
| Repository | PAT, deploy key, app installation token | Scope theo repository, expiration, audit, revoke |
| CI control plane | Workflow token, runner registration token, app credential | TTL ngắn, quyền job, xoay vòng key và thu hồi runner |
| Runner | Cloud token, secret runtime, SSH key | Cấp theo job, không lưu workspace, hủy runner sau khi chạy |
| Dependency registry | Registry token, package publish credential | Read-only cho build, write riêng cho publish, scope package |
| Signing service | KMS/HSM key, signing identity | Policy theo workload, key version, audit ký và disable |
| Artifact registry | Token push/pull, robot account | Tách pull/push, scope repository, expiration và revoke |
| Cloud/environment | STS session, deployment identity, certificate | OIDC, role theo môi trường, TTL và approval |
| Webhook/integration | Webhook secret, OAuth token | Xác minh chữ ký, rotate, revoke grant và theo dõi event |

Cần phân biệt credential dùng để xác thực runner với credential mà job nhận khi thực thi. Thu hồi runner registration token không nhất thiết thu hồi token cloud đã được cấp cho job trước đó. Tương tự, xóa một app installation không tự động kết thúc mọi session hoặc credential downstream nếu hệ thống đích không kiểm tra trạng thái installation.

Mỗi đường truy cập nên có một bản đồ: issuer, consumer, tài nguyên, quyền, thời hạn, nơi cache và hành động revoke. Bản đồ này giúp xử lý sự cố theo toàn bộ đường đi thay vì chỉ thay secret ở một vị trí.

## 12. Tự động hóa hết hạn, xoay vòng và thu hồi

Quy trình thủ công dễ bị bỏ sót khi số lượng repository, runner và dịch vụ tăng. Nên tự động hóa các bước có thể dự đoán:

- Tạo credential ngắn hạn khi job cần và không phát hành trước thời điểm đó.
- Đặt expiration bắt buộc khi tạo credential dài hạn.
- Cảnh báo trước ngày hết hạn đủ lâu để consumer chuyển đổi.
- Mở yêu cầu xử lý khi credential không có owner hoặc quá hạn rà soát.
- Xoay vòng theo lịch cho các key tĩnh có hỗ trợ.
- Thu hồi credential khi integration bị gỡ hoặc tác vụ ngừng hoạt động.
- Phát hiện token không sử dụng trong thời gian dài và yêu cầu xác nhận mục đích.
- Tự động dừng job hoặc disable credential khi phát hiện sự kiện rủi ro theo policy.
- Ghi audit cho tạo, phân phối, sử dụng, rotate và revoke.
- Kiểm thử định kỳ rằng quy trình thu hồi vẫn hoạt động.

Tự động hóa phải có cơ chế chống lỗi. Ví dụ, không tự thu hồi một key production chỉ dựa trên tín hiệu "không sử dụng gần đây" nếu log có thể thiếu hoặc consumer chạy rất hiếm. Thay vào đó, tạo cảnh báo, xác minh phụ thuộc và thực hiện thu hồi theo quy trình có phê duyệt. Với credential bị xác định là lộ, có thể dùng chính sách revoke khẩn cấp đã được ủy quyền trước.

Cần bảo vệ quyền của hệ thống tự động quản lý credential. Một bot xoay vòng có quyền quản trị secret trên toàn tổ chức cũng là tài sản nhạy cảm; giới hạn scope, audit và tách quyền quản trị khỏi quyền sử dụng secret.

## 13. Thiết kế thời gian xoay vòng và cửa sổ chuyển đổi

Lịch xoay vòng cần dựa trên loại credential và rủi ro. Không nên đặt một chu kỳ chung cho tất cả key, cũng không nên kéo dài thời hạn chỉ vì quy trình thay thế chưa được tự động hóa.

Các yếu tố quyết định lịch:

- Credential có thể được cấp mới tự động hay phải tạo thủ công.
- Hệ thống hỗ trợ nhiều key đồng thời hay chỉ một key.
- Có thể xác định mọi consumer đang sử dụng key không.
- Thời gian triển khai consumer và restart service.
- Thời gian cache hoặc session tối đa.
- Hậu quả nếu key mới lỗi hoặc key cũ bị thu hồi sớm.
- Khả năng thu hồi khẩn cấp nếu có dấu hiệu lộ lọt.

Một kế hoạch xoay vòng nên nêu:

- Thời điểm tạo credential mới.
- Thời gian tối đa cho consumer chuyển đổi.
- Điều kiện xác nhận không còn consumer dùng key cũ.
- Thời điểm thu hồi key cũ.
- Thời gian theo dõi sau khi thu hồi.
- Điều kiện rollback hoặc phương án khôi phục.
- Người có quyền quyết định nếu có lỗi hoặc nguy cơ sự cố.

Không kéo dài cửa sổ overlap vô thời hạn. Nếu consumer chưa chuyển đổi đúng hạn, cần xác định nguyên nhân và quyết định có kiểm soát: sửa consumer, gia hạn có thời hạn và được phê duyệt, hoặc chặn tác vụ cũ. Mỗi lần gia hạn phải được ghi nhận như một ngoại lệ có rủi ro.

## 14. Đo lường hiệu quả quản lý vòng đời credential

Một số chỉ số có thể dùng để đánh giá:

- Tỷ lệ credential có owner, mục đích, scope và ngày hết hạn.
- Số credential dài hạn không có lý do hoặc quá hạn rà soát.
- Tỷ lệ workload dùng token ngắn hạn hoặc workload identity.
- Số PAT, SSH key hoặc app key không rõ consumer.
- Tỷ lệ credential được xoay vòng đúng hạn.
- Thời gian trung bình từ phát hiện lộ lọt đến revoke tại issuer.
- Thời gian từ revoke đến khi resource server từ chối credential cũ.
- Tỷ lệ consumer đã chuyển sang secret version mới.
- Số credential cũ vẫn được sử dụng sau thời hạn chuyển đổi.
- Tỷ lệ quy trình revoke được kiểm thử thành công.
- Số ngoại lệ overlap hoặc gia hạn đang mở và đã quá hạn.

Cần đo cả thời gian xử lý ở issuer và thời gian để toàn bộ consumer ngừng chấp nhận credential cũ. Một dashboard chỉ cho thấy thao tác revoke thành công có thể che giấu việc session hoặc cache vẫn hoạt động. Hãy thực hiện thử nghiệm định kỳ trên credential thử nghiệm có scope an toàn để đo hiệu lực thực tế.

Chỉ số không nên tạo động lực xấu. Ví dụ, tỷ lệ credential có ngày hết hạn cao không có ý nghĩa nếu mọi credential đều có thời hạn rất dài; số lần xoay vòng nhiều không chứng minh quy trình an toàn nếu key cũ không bị thu hồi. Đánh giá chất lượng dựa trên quyền, thời hạn, khả năng phát hiện, thời gian revoke và bằng chứng từ hệ thống tiêu thụ.

## 15. Ví dụ: thu hồi credential deploy bị lộ

Giả sử một token deploy có quyền cập nhật production bị phát hiện trong log của một job. Token được lưu trong secret manager và được sử dụng bởi nhiều workflow triển khai.

**Đánh giá ban đầu**

- Xác định token ID/version, principal, scope, môi trường và thời hạn.
- Xác định các workflow, runner và service có thể đã nhận token.
- Kiểm tra log job, audit của cloud và deployment controller để tìm lần sử dụng.
- Bảo toàn log và metadata liên quan; không sao chép giá trị token vào ticket.

**Containment**

- Thu hồi token tại issuer hoặc vô hiệu hóa role/principal nếu cần.
- Dừng các job đang chạy có thể giữ token và hủy runner bị nghi xâm nhập.
- Nếu session cũ vẫn có thể hoạt động, chấm dứt session hoặc chặn đường truy cập đến tài nguyên.
- Tạm dừng deploy tự động trong phạm vi bị ảnh hưởng cho đến khi danh tính mới sẵn sàng.

**Khôi phục**

- Tạo danh tính deploy riêng theo môi trường, ưu tiên OIDC và credential ngắn hạn.
- Giới hạn trust policy theo repository, workflow, ref và environment.
- Cấp quyền đúng tài nguyên cần deploy; không dùng lại token có quyền toàn bộ tài khoản cloud.
- Cập nhật workflow, kiểm tra staging và xác minh production approval.
- Chạy thử tác vụ hợp lệ và kiểm tra credential cũ bị từ chối.

**Xác minh và kết thúc**

- Kiểm tra log xác thực và deployment sau thời điểm revoke.
- Xác nhận không còn consumer dùng secret version cũ.
- Rà soát artifact và cấu hình production có thể đã bị thay đổi.
- Cập nhật kiểm kê, thời gian revoke và thời gian chấm dứt session.
- Ghi nguyên nhân gốc và bổ sung kiểm soát ngăn secret xuất hiện trong log.

Ví dụ này cho thấy thu hồi là một chuỗi hành động trên issuer, consumer, runner và tài nguyên đích. Chỉ xóa token khỏi secret manager sẽ không chứng minh rằng token đã mất hiệu lực.

## 16. Những sai lầm thường gặp

- **Dùng credential dài hạn cho job ngắn:** tăng thời gian có thể bị lạm dụng nếu token bị lộ.
- **Chỉ đặt expiration mà không có revoke:** không xử lý được credential bị lộ trước ngày hết hạn.
- **Xoay vòng nhưng giữ key cũ:** tạo nhiều credential hợp lệ và tăng phạm vi tấn công.
- **Thu hồi ở secret manager nhưng không ở issuer:** token cũ vẫn có thể được dùng trực tiếp.
- **Bỏ qua session và cache:** request hoặc job đang chạy tiếp tục sử dụng credential sau khi revoke.
- **Dùng một key cho nhiều consumer:** khó xác định phạm vi ảnh hưởng và thu hồi có chọn lọc.
- **Không kiểm kê phụ thuộc:** thay credential làm hỏng job hoặc để sót consumer dùng key cũ.
- **Overlap không có ngày kết thúc:** credential cũ tiếp tục hoạt động vì quy trình chuyển đổi bị trì hoãn.
- **Log giá trị credential để debug:** tạo thêm bản sao bí mật và tăng nguy cơ lộ lọt.
- **Tin token ngắn hạn luôn an toàn:** bỏ qua scope và quyền của token trong thời gian hiệu lực.
- **Không thử thu hồi:** không biết resource server có thực sự từ chối credential cũ hay không.
- **Tự động thu hồi thiếu kiểm soát:** có thể làm gián đoạn hệ thống nếu phụ thuộc chưa được xác minh.

## 17. Tiêu chí hoàn thành một vòng quản lý vòng đời credential

Một credential có thể được xem là quản lý đầy đủ khi:

1. Có định danh, loại, issuer, consumer, mục đích và chủ sở hữu rõ ràng.
2. Scope và quyền được giới hạn theo tác vụ và tài nguyên.
3. Thời hạn phù hợp với nhu cầu, ưu tiên cấp ngắn hạn theo phiên hoặc job.
4. Credential được lưu và phân phối qua cơ chế bảo vệ phù hợp.
5. Có quy trình xoay vòng, thời gian chuyển đổi và điều kiện thu hồi rõ ràng.
6. Thu hồi được thực hiện tại issuer hoặc hệ thống xác minh có thẩm quyền.
7. Session, cache, runner và consumer downstream được xem xét khi thu hồi.
8. Có bằng chứng rằng credential cũ bị từ chối sau khi revoke.
9. Audit ghi nhận cấp, sử dụng, thay đổi, rotate và revoke mà không làm lộ giá trị bí mật.
10. Có runbook xử lý credential bị lộ và kiểm thử định kỳ.
11. Ngoại lệ về credential dài hạn hoặc overlap có owner, lý do và ngày hết hạn.
12. Kiểm kê được cập nhật sau mọi thay đổi vòng đời.

Nếu chưa xác định được consumer hoặc cơ chế revoke, hãy ghi nhận khoảng trống và giới hạn quyền sử dụng cho đến khi hoàn tất xác minh. Không đánh dấu credential đã thu hồi chỉ dựa vào việc xóa bản sao khỏi pipeline.

## 18. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ thiết kế và vận hành vòng đời credential:

- **NIST SP 800-57, Recommendation for Key Management:** nguyên tắc quản lý vòng đời khóa mật mã.
- **NIST SP 800-63B, Digital Identity Guidelines – Authentication and Authenticator Management:** hướng dẫn quản lý authenticator và xác thực.
- **NIST SP 800-53 Rev. 5:** các kiểm soát về quản lý tài khoản, xác thực, phân quyền, audit và thu hồi.
- **OWASP Secrets Management Cheat Sheet:** hướng dẫn lưu trữ, cấp phát, xoay vòng và thu hồi secret.
- **OWASP Key Management Cheat Sheet:** thực hành quản lý khóa mật mã.
- **OAuth 2.0 Token Revocation (RFC 7009):** giao thức thu hồi token OAuth.
- **OAuth 2.0 Token Introspection (RFC 7662):** cơ chế kiểm tra trạng thái token tại authorization server.
- **OpenID Connect Core:** các claim và cơ chế xác thực dựa trên OpenID Connect.
- **SLSA và tài liệu nền tảng CI/CD:** tham chiếu cách dùng danh tính workload và bảo vệ chuỗi cung ứng build.

Các chuẩn và nền tảng có hành vi thu hồi khác nhau. Hãy kiểm tra tài liệu hiện hành của issuer và resource server, sau đó thử nghiệm bằng credential có phạm vi an toàn. Mục tiêu là biết chính xác credential còn hiệu lực ở đâu, mất bao lâu để bị chặn và có thể chứng minh điều đó bằng audit hay không.
