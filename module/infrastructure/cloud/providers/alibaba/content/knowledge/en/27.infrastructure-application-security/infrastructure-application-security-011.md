# Ứng phó khi AccessKey hoặc tài khoản bị lộ

Trong hệ thống vận hành trên Alibaba Cloud, **AccessKey** thường được dùng để ứng dụng gọi API quản lý ECS, OSS, ApsaraDB RDS, các dịch vụ container hoặc dịch vụ tích hợp. Nếu cặp <code>AccessKey ID</code> và <code>AccessKey Secret</code> (AK/SK) bị lộ, người có được cặp khóa có thể gọi API trong phạm vi quyền của danh tính sở hữu khóa. Với khóa thuộc **tài khoản Alibaba Cloud chính (root account)** hoặc RAM user có quyền quá rộng, hậu quả có thể là tạo tài nguyên trái phép, leo thang đặc quyền, thay đổi cấu hình mạng, xóa tài nguyên hoặc truy cập dữ liệu.

Sự cố này cần được xử lý như một **incident an ninh**, gồm phát hiện, ngăn chặn sử dụng thông tin xác thực, điều tra hành vi đã diễn ra, khôi phục vận hành và phòng ngừa tái diễn. Chỉ xóa chuỗi khóa khỏi GitHub hay đổi mật khẩu rồi kết luận hệ thống đã an toàn là chưa đủ.

Bài học thuộc chương **Bảo vệ hạ tầng và ứng dụng** của module <code>CLOUD_PROVIDERS_ALIBABA</code>. Ví dụ xuyên suốt là nền tảng thương mại điện tử dùng VPC, ECS/ACK, OSS, RDS, RAM, ActionTrail, Security Center và Simple Log Service (SLS). Mục tiêu là giữ dịch vụ an toàn, có khả năng phục hồi, đồng thời nhận diện tác động vận hành và chi phí sau một sự cố lộ thông tin xác thực.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận biết khác biệt giữa lộ AccessKey, lộ mật khẩu console, chiếm quyền tài khoản và lộ token STS tạm thời.
2. Thực hiện các bước ứng phó theo thứ tự ưu tiên: **xác minh → cô lập → lưu chứng cứ → điều tra → phục hồi → giám sát**.
3. Vô hiệu hóa, thay thế và xóa AccessKey bị lộ trong RAM mà vẫn kiểm soát tác động tới ứng dụng.
4. Sử dụng **ActionTrail, Security Center, RAM và Expenses and Costs** để đánh giá phạm vi sự cố trên Alibaba Cloud.
5. Nhận diện và loại bỏ quyền truy cập tồn lưu, khôi phục cấu hình an toàn, chuyển ứng dụng sang RAM role/STS và thiết lập cảnh báo.

## 1. Nhận diện sự cố và mức độ nghiêm trọng

### 1.1. Loại thông tin xác thực nào đã bị lộ?

| Loại thông tin | Điểm bị xâm phạm | Hành động ưu tiên |
|---|---|---|
| **AccessKey ID** đơn lẻ | Định danh khóa; chưa đủ để ký API nếu không có Secret. | Xác minh xem Secret, token hoặc quyền truy cập khác có cùng bị lộ hay không; truy vấn lịch sử và cảnh báo. |
| **AccessKey ID + AccessKey Secret của RAM user** | Credential dài hạn, quyền phụ thuộc RAM policy và quyền assume role. | Hạn chế hoặc vô hiệu hóa khóa; xoay khóa; điều tra API, RAM role, tài nguyên liên quan. |
| **AccessKey của tài khoản chính** | Quyền kiểm soát tài nguyên ở cấp tài khoản rất lớn. | Đánh dấu sự cố nghiêm trọng; chặn khóa cũ; kiểm tra toàn tài khoản và mọi danh tính đã tạo. |
| **Mật khẩu đăng nhập console / mã MFA / phiên đăng nhập** | Có nguy cơ kiểm soát phiên console và các cấu hình bảo mật. | Khôi phục quyền quản trị từ thiết bị tin cậy, đổi mật khẩu, thiết lập MFA lại nếu bị xâm phạm, rà soát phiên và danh tính. |
| **Credential tạm thời STS** | Token được cấp khi assume RAM role hoặc cấp cho workload; có hạn dùng. | Xác định role, quyền và thời hạn token; thu hồi quyền của role khi cần vô hiệu hóa các token còn hiệu lực. |
| **Secret trong CI/CD, image, ACK Secret, máy ECS** | Nguồn lộ có thể tiếp tục cấp phát hoặc xuất lại khóa mới. | Cô lập nơi phát tán, kiểm tra host/pipeline, thay credential liên quan trước khi khôi phục. |

**Phân biệt quan trọng:** nếu chỉ thấy AccessKey ID thì chưa kết luận người khác có thể ký request API; nhưng nếu đã lộ **cả ID và Secret**, phải xem khóa là không còn bí mật, kể cả khi chưa tìm thấy hành vi bất thường. Các API đã chạy bằng khóa trước khi vô hiệu hóa **không được hoàn tác tự động**.

Token STS khác AccessKey dài hạn: đổi AccessKey dùng để gọi <code>AssumeRole</code> không đồng nghĩa với việc mọi STS token được cấp trước đó đã bị vô hiệu. Cần điều tra role và phiên tạm thời riêng.

### 1.2. Tín hiệu phát hiện

- Security Center cảnh báo **AccessKey pair leak detection**; Alibaba Cloud thông báo qua email, tin nhắn hoặc console.
- Nhà phát triển phát hiện chuỗi AccessKey Secret trong source code, lịch sử Git, log ứng dụng, artifact CI/CD, file <code>.env</code>, container image hoặc ảnh chụp màn hình.
- ActionTrail có API bất thường: <code>CreateAccessKey</code>, <code>CreateUser</code>, <code>AttachPolicyToUser</code>, <code>CreateInstance</code>, thay đổi Security Group hoặc cài đặt quyền OSS.
- Hóa đơn tăng đột biến, ECS instance mới ở region không dùng, tài nguyên bị tạo/xóa hoặc bucket bị đổi quyền truy cập.
- Xuất hiện đăng nhập console từ thiết bị hoặc địa chỉ IP lạ, thay đổi số điện thoại/email bảo mật, MFA hoặc RAM policy.
- API trả lỗi <code>Forbidden: There is a risk of leakage of this AccessKey.</code> do cơ chế bảo vệ hạn chế quyền gọi API của Alibaba Cloud.

**Giới hạn của cảnh báo:** theo phạm vi phát hiện được công bố tháng 9/2026, tính năng Security Center dò rò rỉ AccessKey trên **mã nguồn GitHub công khai**; cảnh báo không thay thế việc quét secret ở các nguồn khác. Việc **không có cảnh báo** không chứng minh khóa còn an toàn. Cơ chế restrictive protection cũng chỉ chặn một số API rủi ro cao, không thay thế bước xoay/vô hiệu hóa khóa.

### 1.3. Xác định mức ưu tiên

| Tình huống | Đánh giá ban đầu | Ưu tiên |
|---|---|---|
| AK/SK của tài khoản chính xuất hiện công khai. | Nguy cơ toàn tài khoản, có khả năng chiếm quyền hoàn toàn. | **Khẩn cấp**: dùng quyền quản trị sạch, cô lập credential ngay; điều tra đa region/đa dịch vụ. |
| RAM AccessKey có quyền rộng, đã thấy API lạ. | Có dấu hiệu bị khai thác và mở rộng quyền. | **Khẩn cấp**: chặn tiếp tục sử dụng, rà soát tài nguyên và persistence. |
| AK/SK dùng bởi ứng dụng production bị lộ nhưng chưa thấy bất thường. | Khóa đã có thể bị sử dụng bất cứ lúc nào; chặn ngay có thể làm gián đoạn dịch vụ. | **Cao**: chọn phương án cô lập/rotation với thời gian rất ngắn; giám sát đồng thời. |
| Chỉ lộ AccessKey ID, chưa có chứng cứ về Secret. | Chưa xác định đủ điều kiện khai thác bằng cặp khóa. | **Điều tra ngay**: xác minh nguồn lộ, quyền và lịch sử; tăng cảnh giác. |
| Mất quyền đăng nhập tài khoản chính, thông tin recovery bị đổi. | Có nguy cơ không còn danh tính quản trị đáng tin cậy. | **Khẩn cấp**: kích hoạt quy trình khôi phục tài khoản với Alibaba Cloud Support và đội quản trị. |

Mức độ trên là hướng dẫn phân loại nội bộ phục vụ học tập, **không phải** bảng cấp độ chính thức của Alibaba Cloud. Đội ứng cứu phải xét thêm dữ liệu cá nhân, hệ thống trọng yếu, quyền truy cập xuyên tài khoản và yêu cầu thông báo theo quy định hiện hành.

## 2. Luồng ứng cứu và nguyên tắc hành động

~~~mermaid
flowchart TD
    A[Nhận tín hiệu lộ tài khoản/AccessKey] --> B[Xác minh loại credential, owner, bằng chứng]
    B --> C{Đã có dấu hiệu bị lợi dụng<br/>hoặc khóa có đặc quyền cao?}
    C -->|Có| D[Chặn ngay khóa/phiên rủi ro<br/>bằng quyền quản trị sạch]
    C -->|Chưa xác định| E[Chọn cô lập hoặc xoay khóa gấp<br/>theo phụ thuộc production]
    D --> F[Thu chứng cứ, truy vết ActionTrail]
    E --> F
    F --> G[Rà soát persistence, tài nguyên,<br/>dữ liệu, hóa đơn]
    G --> H[Xoay credential và vá điểm rò rỉ]
    H --> I[Kiểm thử dịch vụ và giám sát lại]
    I --> J[Lập báo cáo sự cố và phòng ngừa]
~~~

Thực tế, **cô lập** và **thu thập chứng cứ** thường chạy song song, không phải chờ điều tra xong mới chặn kẻ tấn công. Nếu khóa đang bị dùng để gây hại, ưu tiên hạn chế hoặc vô hiệu hóa quyền gọi API; thông tin về thời gian, AK ID và dấu vết có thể thu thập từ log sau đó. Không tiếp tục giữ khóa bị lộ hoạt động chỉ để xem kẻ tấn công làm gì.

### 2.1. Phân vai trong quá trình xử lý

| Vai trò | Việc phải làm |
|---|---|
| **Incident commander** | Quyết định mức độ ưu tiên, chốt thời gian các bước, điều phối chủ sở hữu hệ thống và báo cáo. |
| **Cloud security/IAM** | Xác định RAM identity, vô hiệu hóa/thu hồi quyền, kiểm tra MFA, role trust và backdoor. |
| **SRE/Platform** | Kiểm tra ECS, ACK, VPC, security group, thay credential trong runtime/CI/CD, khôi phục chức năng. |
| **Ứng dụng & dữ liệu** | Đánh giá OSS/RDS/SLS, log truy cập, dữ liệu có thể bị đọc/xóa/sửa và ảnh hưởng người dùng. |
| **FinOps/Owner tài khoản** | Đối chiếu chi phí, tài nguyên tạo trái phép, hạn mức/quota và mở ticket hỗ trợ khi cần. |

Ghi lại ai là người phê duyệt thay đổi, thời điểm bắt đầu/kết thúc, hệ thống ảnh hưởng và kết quả kiểm chứng. Không gửi AccessKey Secret, mật khẩu hoặc STS token thật trong ticket, chat nhóm hay biên bản.

## 3. Trong những phút đầu: xác minh và cô lập

### 3.1. Mở incident record an toàn

Tối thiểu ghi các trường sau (giá trị bên dưới chỉ minh họa):

~~~yaml
incident_id: INC-2026-011
detected_at_utc: "2026-11-29T05:00:00Z"
source: "Security Center alert / secret scan"
suspected_credential_type: "RAM AccessKey"
accesskey_id: "<REDACTED_ACCESSKEY_ID>"
principal: "ram-user-ci-deploy"
first_known_exposure: "repository/build log"
suspicious_events_detected: "unknown"
affected_regions: ["<region-to-check>"]
containment_status: "not-yet-verified"
decision_owner: "security-oncall"
~~~

AccessKey ID không phải Secret nhưng vẫn là thông tin định danh cần hạn chế chia sẻ. Nếu phải lưu screenshot thông báo hoặc JSON sự kiện, cất trong kho chứng cứ có phân quyền và dấu thời gian; che giá trị nhạy cảm khi chuyển tới các bên không cần biết.

### 3.2. Xác định credential thuộc ai và đang được dùng ở đâu

1. Truy cập **RAM console** bằng danh tính quản trị **không có dấu hiệu bị xâm phạm**. Với AK của RAM user, tìm theo user và AccessKey ID. Với AK của tài khoản chính, dùng khu vực quản lý AccessKey của tài khoản chính.
2. Kiểm tra trạng thái khóa, thời gian sử dụng gần nhất, quyền của RAM user, group và chính sách gắn trực tiếp; kiểm tra user có quyền <code>sts:AssumeRole</code> hay không.
3. Trong **ActionTrail → AccessKey Pair Audit → AccessKey Event Query**, nhập **AccessKey ID** để xem dịch vụ, event, IP và resource từng xuất hiện. Những thông tin này giúp xác định phạm vi, nhưng có độ trễ và không bao phủ mọi thao tác trên data plane.
4. Xác định nơi đang dùng khóa hợp lệ: ECS service, pod ACK, serverless, CLI, Terraform, Jenkins/GitHub Actions, scheduled jobs, hệ thống đối tác, container image, ứng dụng nội bộ. Liên hệ owner trước các bước làm gián đoạn nếu có thời gian an toàn để kiểm tra.
5. Nếu có dấu hiệu bị lợi dụng, **không chờ lập xong toàn bộ danh sách ứng dụng**: thực hiện biện pháp cô lập phù hợp ngay và tổ chức khôi phục sau.

### 3.3. Cô lập AccessKey bị lộ

**RAM user AccessKey:**

- Mở RAM console → Identities / Users → chọn RAM user → khu vực AccessKeys → chọn khóa theo AccessKey ID → **Disable** hoặc **Delete** khi điều kiện cho phép. Giao diện có thể thay đổi theo thời điểm; xác nhận lại ID trước thao tác.
- Khi bị lộ cả AK/SK hoặc có API bất thường, vô hiệu hóa càng sớm càng tốt; sau khi xác minh ứng dụng đã dùng credential mới, xóa khóa cũ.
- Thao tác **Disable** làm các API call mới bằng AccessKey đó không còn thành công. Nó không tự xóa tài nguyên đã tạo và có thể làm job/ứng dụng đang dùng khóa lỗi xác thực.
- Theo hướng dẫn RAM, một số thao tác vô hiệu hóa yêu cầu MFA và có cảnh báo nếu khóa đã được dùng gần đây. Đảm bảo tài khoản điều hành incident có thể hoàn thành xác minh bảo mật.

**AccessKey của tài khoản chính (root account):**

- Tới trang quản lý AccessKey của tài khoản Alibaba Cloud chính. Nếu không còn dùng thì **disable/delete**. Nếu đang được dùng, chuyển ngay sang AccessKey của RAM user ít quyền hoặc RAM role/STS, thay cấu hình ở các ứng dụng, rồi vô hiệu hóa/xóa khóa cũ.
- Do khóa tài khoản chính có phạm vi ảnh hưởng rất lớn, đánh giá toàn bộ các region, RAM identities và tài nguyên kể cả khi báo động chỉ nhắc đến một ứng dụng.
- Về lâu dài, tránh tạo hoặc duy trì root AccessKey cho ứng dụng thường ngày.

**Khóa nghi bị lộ nhưng chưa thể thay ngay trong production:**

- Alibaba Cloud hướng dẫn có thể giảm quyền của RAM user bằng **deny policy** cho API nguy hiểm (tạo RAM user/key/role, gắn quyền, xóa tài nguyên, thay đổi ACL), hoặc dùng **AccessKey network ACL/IP whitelist** theo nhu cầu; đây chỉ là cách giảm rủi ro tạm thời.
- Chọn giới hạn hẹp nhất còn cho phép tác vụ thiết yếu, theo dõi việc sử dụng khóa và hoàn tất rotation thật sớm. Dùng IP whitelist không đủ nếu kẻ tấn công đã chiếm máy/runner có IP được phép.
- Một deny policy gắn cho **RAM user** có thể ảnh hưởng các AccessKey khác của cùng user; phải xác định đúng principal và tác động trước khi áp dụng. Không giả định chính sách của RAM user giới hạn được AccessKey của tài khoản chính.
- Trường hợp có dấu hiệu đối tượng đang tạo tài nguyên, sửa IAM hoặc đánh cắp dữ liệu, rủi ro tiếp tục duy trì khóa có thể lớn hơn gián đoạn dịch vụ; ưu tiên ngắt khả năng gọi API.

### 3.4. Nếu tài khoản console bị chiếm quyền

Mật khẩu console, MFA và phiên đăng nhập thuộc cơ chế khác với AccessKey. Việc vô hiệu hóa một AccessKey **không tự đảm bảo** attacker đã mất quyền truy cập console.

1. Từ thiết bị và mạng quản trị đáng tin cậy, khôi phục quyền sở hữu tài khoản, **đổi mật khẩu** tài khoản chính/RAM user liên quan, xem lại MFA và các kênh email/điện thoại bảo mật. Nếu nghi lộ cả yếu tố MFA thì hủy liên kết và đăng ký lại theo quy trình xác minh của Alibaba Cloud.
2. Kiểm tra danh tính mới tạo, AccessKey mới, quyền Admin, cấu hình federation/SSO, RAM role trust, điều kiện đăng nhập và danh sách thiết bị/phiên đăng nhập nếu console cung cấp khả năng quản lý tương ứng.
3. Xác minh và kết thúc các phiên khả nghi thông qua chức năng quản lý phiên được hỗ trợ (nếu có); không suy đoán rằng chỉ đổi mật khẩu đã hủy toàn bộ phiên cũ. Tiếp tục kiểm tra ActionTrail.
4. Nếu không còn truy cập tài khoản, không tự ý dùng danh tính lạ làm phương án phục hồi; liên hệ **Alibaba Cloud Support** qua kênh chính thức để thực hiện quy trình xác minh quyền sở hữu. Chuẩn bị thông tin hóa đơn, tài nguyên và người liên hệ nhưng không gửi mật khẩu/Secret.
5. Nếu RAM user bị khóa vì bảo vệ AccessKey và xuất hiện <code>Authentication.Block.AccountFrozen</code>, xử lý khóa rủi ro bằng tài khoản chính trước; nếu vẫn bị hạn chế thì mở ticket đề nghị gỡ hạn chế sau khi đã giảm rủi ro.

### 3.5. Trường hợp bị lộ STS token hoặc role credential

STS token được cấp cho RAM role có thời hạn sử dụng; cấp token mới không vô hiệu hóa token cũ. Nếu chỉ nghi lộ một token nhưng rủi ro còn hoạt động, xác định chính xác role và dịch vụ đang dùng token đó. Theo tài liệu RAM về xử lý token STS bị lộ, có thể **thu hồi các policy gắn trên role hoặc xóa role** để làm vô hiệu toàn bộ token chưa hết hạn của role; đây là biện pháp mạnh, có thể làm gián đoạn mọi workload dùng role. Sau đó tạo role sạch và phục hồi từng quyền cần thiết, đồng thời siết trust policy và quyền <code>sts:AssumeRole</code>.

**Không đánh đồng:** đổi khóa gốc của người đã gọi <code>AssumeRole</code> chỉ ngăn lần dùng khóa đó tiếp theo; không nên dùng làm bằng chứng đã chặn tất cả các STS session trước đó. Kiểm tra log sự kiện liên quan STS và service data plane tương ứng.

## 4. Xoay AccessKey an toàn và kiểm chứng sau cô lập

**Rotation** là quá trình thay credential cũ bằng credential mới và cập nhật mọi nơi sử dụng. Với khóa đã thực sự bị lộ, mục tiêu cuối cùng phải là khóa cũ **không còn khả năng sử dụng**. Việc dùng hai khóa luân phiên của cùng RAM user giúp triển khai thay thế có kiểm soát, nhưng nếu **cả RAM user hoặc môi trường chạy bị xâm phạm**, cần thay cả danh tính/quyền và xử lý điểm xâm nhập.

### 4.1. Quy trình trong tình huống có thể thay khóa có kiểm soát

1. **Lập danh sách consumer:** dịch vụ ECS, pod ACK, job CronJob, pipeline CI/CD, công cụ Terraform, ứng dụng desktop, thư viện dùng AK/SK cứng trong code, đối tác và script chạy theo lịch. Xác định owner, môi trường, nơi secret được cấp phát và lịch rollout.
2. **Tạo credential thay thế:** ưu tiên chuyển workload sang **RAM role/STS**. Nếu thực sự cần AccessKey dài hạn, tạo AccessKey mới cho RAM user có quyền tối thiểu; lưu Secret trong kho bí mật an toàn. Theo hướng dẫn RAM, một RAM user được phép có tối đa **hai AccessKeys**, nên cần giải quyết tình huống đã đủ hai khóa trước khi tạo thêm.
3. **Cập nhật từng consumer:** thay secret trong secret manager hoặc CI/CD secret store, deploy lại dịch vụ, restart pod/process nếu ứng dụng chỉ đọc secret lúc khởi động, xác nhận việc gọi API bằng danh tính mới.
4. **Đối chiếu hệ thống quan trọng:** kiểm tra 2xx của các tác vụ hợp lệ, lỗi <code>InvalidAccessKeyId</code>/<code>SignatureDoesNotMatch</code> và tác vụ định kỳ có đủ thời gian chạy thử. Với nhiều region, kiểm tra endpoint đúng region.
5. **Vô hiệu hóa khóa cũ:** khi an toàn để cắt chuyển, chọn **Disable** cho đúng AccessKey ID. Kiểm tra các request mới bằng khóa cũ không còn thành công; giám sát hệ thống có phụ thuộc bị bỏ sót không.
6. **Xóa khóa cũ:** sau khi xác nhận mọi consumer hoạt động bằng danh tính mới, **Delete** khóa cũ. Việc xóa khỏi RAM không tự xóa các bản Secret đã từng lộ trong Git, log, artifact hoặc thiết bị; phải xử lý nguồn rò rỉ riêng.

> **Thứ tự ứng cứu theo rủi ro:** quy trình trên thích hợp khi có thể thay khóa trong khoảng thời gian được kiểm soát. Nếu khóa đang bị khai thác hoặc có đặc quyền nguy hiểm, chặn/vô hiệu hóa khóa ngay, sau đó khôi phục những ứng dụng bị tác động. Tuyệt đối không dùng quy trình rotation thông thường làm lý do giữ khóa bị xâm phạm hoạt động lâu dài.

### 4.2. Kiểm tra phụ thuộc ở nhiều lớp

| Lớp | Nơi AccessKey thường bị bỏ sót | Dấu hiệu xác nhận thay thành công |
|---|---|---|
| **Application** | Env vars, file properties YAML, Spring Boot config, SDK credential provider. | Log ứng dụng không phát sinh lỗi xác thực, API kiểm thử thành công. |
| **ACK/Kubernetes** | Secret của namespace, Helm values, GitOps repo, Job/CronJob, image layer. | Pod sử dụng revision mới; Job chạy lại thành công, không còn mount secret cũ. |
| **ECS/VM** | Systemd environment, crontab, máy bastion, file <code>~/.aliyun/config.json</code>, ứng dụng chạy nền. | Service reload/restart đúng và các tác vụ scheduled chạy được. |
| **CI/CD** | Protected variables, external secrets, runner cache, pipeline artifact/log. | Pipeline chạy bằng identity mới; không xuất hiện AK/SK cũ trong log/artifact mới. |
| **Đối tác** | Credential đã cấp cho SaaS, webhook process, third-party deployment platform. | Bên tích hợp xác nhận dừng khóa cũ và hoàn thành smoke test có chứng cứ. |
| **IaC** | Terraform provider state/config, automation script, job quản lý tài nguyên. | Lệnh đọc/truy vấn trạng thái bằng credential mới thành công, không có diff bất thường do quyền thiếu. |

**Ví dụ dấu hiệu thành công:** pipeline triển khai chạy lại bằng RAM role, ứng dụng từ ACK vẫn có thể đọc đúng OSS bucket, ActionTrail ghi nhận caller mới theo dự kiến, AccessKey cũ có trạng thái <code>Disabled</code> hoặc đã xóa. Không coi một request health check trả HTTP 200 là đủ nếu dịch vụ còn nhiều job nền hoặc chỉ lỗi sau giờ xử lý theo lịch.

### 4.3. Dùng quyền tối thiểu thay khóa có quyền rộng

Giả sử <code>order-service</code> chỉ cần đọc cấu hình từ một bucket OSS. Không cấp <code>AdministratorAccess</code> hoặc <code>oss:*</code> trên toàn account vì tiện triển khai. Cần RAM policy cho đúng bucket/prefix và đúng hành động đọc, kèm các quyền cần thiết để ứng dụng chạy. Với ECS, chọn **instance RAM role** và trình cấp credential tạm thời thay vì nhúng AK/SK trong tệp cấu hình. Với ACK, áp dụng cơ chế workload identity/RAM role phù hợp với phiên bản và cấu hình cluster.

Nếu một RAM user phải đảm nhận nhiều ứng dụng không liên quan, tách danh tính theo chức năng để một lần lộ không kéo theo mọi hệ thống. Nếu secret của user quản trị đã bị lộ, tạo một danh tính mới có quyền hạn được đánh giá lại thường an toàn hơn tiếp tục tin vào user và workstation chưa kiểm tra.

## 5. Điều tra: kẻ tấn công đã làm gì?

Chặn credential ngăn lần sử dụng tiếp theo, nhưng **không xác định được hành vi đã xảy ra trước đó**. Phạm vi sự cố cần dựa trên log, cấu hình tài nguyên và bằng chứng phụ trợ.

### 5.1. Những câu hỏi phải trả lời

- **Ai?** Danh tính nào đã gọi API: Alibaba Cloud account, RAM user, RAM role hay STS session? Có nhiều AccessKey/role tham gia không?
- **Khi nào?** Thời điểm sớm nhất có khả năng lộ, lần gọi API bất thường đầu tiên và lần cuối; sai số múi giờ/log ingestion là bao nhiêu?
- **Từ đâu?** Source IP, user agent, client type, region, VPC, runner và tài nguyên tạo ra request. IP không tự chứng minh người thực hiện.
- **Đã làm gì?** API nào được gọi, thành công hay bị từ chối, target resource là gì, quyền nào mới được cấp, dữ liệu nào bị tác động?
- **Còn đường vào không?** Có user/key/role mới, policy sửa đổi, endpoint mở, credential bị lộ thêm hoặc malware trong ECS/container không?
- **Thiệt hại là gì?** Có thay đổi cấu hình trái phép, downtime, chi phí bất thường, mất/sửa/xóa dữ liệu hoặc nghi vấn xuất dữ liệu không?

### 5.2. Dùng ActionTrail truy xuất theo AccessKey ID

Với một AccessKey ID nghi bị lộ:

1. Vào **ActionTrail console → AccessKey Pair Audit → AccessKey Event Query**.
2. Tìm đúng AccessKey ID, ghi nhận user/account, vùng, dịch vụ đã truy cập và thời điểm được sử dụng gần nhất.
3. Mở **Event List**, **IP Address List** và **Resource List** cho những dịch vụ có dấu hiệu bất thường; đối chiếu với thời gian triển khai, IP egress của ứng dụng hợp lệ và lịch thay đổi có phê duyệt.
4. Vào **Events → Event Query**, lọc theo **AccessKey ID** và khoảng thời gian; chọn đúng region. Nếu tổ chức có advanced query/trail đưa log đến SLS, mở rộng điều tra theo nhiều region và thời gian dài hơn.
5. Xuất hoặc lưu bản ghi đầy đủ của sự kiện liên quan trong kho chứng cứ có kiểm soát; giữ <code>eventTime</code>, <code>eventName</code>, <code>eventSource</code>, <code>sourceIpAddress</code>, <code>userIdentity</code>, <code>requestParameters</code>, <code>responseElements</code> khi trường được ghi nhận. Không chia sẻ các trường nhạy cảm không cần thiết.

ActionTrail lưu sự kiện **management plane** (tạo, đổi, xóa cấu hình) và có thể thu thập một số **data events** nếu trail đã được bật đúng phạm vi. Các thao tác đọc/ghi đối tượng OSS hoặc dữ liệu SLS **không tự có đầy đủ** trong default management events; để điều tra rò rỉ dữ liệu phải xem access log/data-plane log của từng dịch vụ nếu đã cấu hình. Việc tìm kiếm không có kết quả **không đủ để khẳng định không có truy cập trái phép**.

Theo hướng dẫn ActionTrail (2026), truy vấn sự kiện mặc định hỗ trợ cửa sổ **90 ngày**; muốn lưu lâu hơn phải chủ động cấu hình trail chuyển sự kiện đến **SLS hoặc OSS**. Dữ liệu AccessKey Audit có thể cập nhật chậm; một số lệnh gọi bằng **STS temporary credential** có AccessKey ID tạm thời riêng nên không nằm trong kết quả truy vấn khóa dài hạn. Vì vậy phải điều tra thêm sự kiện <code>AssumeRole</code> và các log liên quan role khi cần.

### 5.3. Sự kiện rủi ro cao cần ưu tiên

| Dấu vết trong ActionTrail hoặc cấu hình | Điều cần kiểm tra |
|---|---|
| <code>CreateUser</code>, <code>CreateAccessKey</code> | Người dùng/khóa mới có phải do team IAM phê duyệt không? Có bị dùng làm backdoor sau khi khóa ban đầu bị vô hiệu hóa không? |
| <code>CreatePolicy</code>, <code>AttachPolicyToUser</code>, <code>AttachPolicyToRole</code> | Có gắn <code>AdministratorAccess</code> hoặc mở rộng quyền IAM, <code>sts:AssumeRole</code> trái phép không? |
| <code>AssumeRole</code>, sửa trust policy RAM role | Có quyền đi xuyên sang account khác hoặc phát hành STS tokens từ danh tính mới không? |
| <code>CreateInstance</code> / tạo resource hàng loạt | Region, instance type, EIP mới, metadata khởi tạo và hóa đơn; nguy cơ khai thác điện toán hoặc tạo máy trung chuyển. |
| <code>AuthorizeSecurityGroup</code> hoặc đổi VPC/SG | Có mở cổng SSH/RDP, database, Kubernetes API hay dải <code>0.0.0.0/0</code> không? |
| Thay bucket policy/ACL của OSS | Bucket/object nào có thể bị công khai, sao chép, sửa/xóa? Cần bổ sung OSS access logs/data events. |
| Thay snapshot, backup, database, log pipeline | Có khả năng xóa chứng cứ, phá backup, làm gián đoạn khôi phục hoặc làm lộ dữ liệu? |
| Sử dụng Short Message Service, ECS và tài nguyên tính phí khác | Có lưu lượng bất thường, gửi SMS trái phép hoặc chi phí đột biến không? |

**Không đánh giá IP đơn lẻ theo cảm tính.** Cloud NAT, CI runner, proxy và nhiều người dùng có thể chia sẻ cùng egress IP. Một địa chỉ IP ở quốc gia khác có thể hợp lệ với dịch vụ đối tác. Cần đối chiếu với event, owner, khung giờ, định danh service và bằng chứng triển khai.

### 5.4. Tìm và tổng hợp dấu vết trong SLS

Nếu đã tạo ActionTrail trail chuyển sự kiện đến **Simple Log Service**, có thể tra theo AccessKey ID trong Logstore của trail. Cú pháp minh họa theo hướng dẫn Alibaba Cloud:

~~~text
event.userIdentity.accessKeyId: "REDACTED_ACCESSKEY_ID"
| select count(1) as api_call_count
~~~

Để khảo sát chi tiết, bắt đầu bằng phần tìm kiếm <code>event.userIdentity.accessKeyId</code> tương ứng rồi xem raw event/field được index trong Logstore thực tế. Nếu cần lọc theo IP hoặc bảng thời gian, dùng cú pháp truy vấn được hỗ trợ tại Logstore hiện hành; các key có dấu chấm và kiểu dữ liệu của event JSON phải được kiểm tra trước khi viết SQL phân tích.

**Ví dụ bản ghi sự kiện đã ẩn định danh** (đây là dữ liệu giả lập, không phải bản ghi trả về nguyên dạng từ Alibaba Cloud):

~~~json
{
  "eventTime": "2026-11-29T05:11:00Z",
  "eventName": "CreateInstance",
  "eventSource": "ecs.aliyuncs.com",
  "sourceIpAddress": "203.0.113.25",
  "userIdentity": {
    "type": "ram-user",
    "accessKeyId": "<REDACTED_ACCESSKEY_ID>"
  },
  "requestParameters": {
    "regionId": "<unexpected-region>"
  }
}
~~~

Địa chỉ <code>203.0.113.25</code> thuộc dải IP dành cho tài liệu minh họa, không đại diện cho nguồn tấn công thật. Khi lập timeline, đối chiếu thời điểm với hoạt động của pipeline và owner. Mọi kết luận như “đã bị khai thác” hoặc “đã lấy cắp dữ liệu” phải dựa trên evidence cụ thể và chỉ rõ khoảng trống quan sát.

### 5.5. Đối chiếu Security Center và console tài nguyên

- **Security Center:** xác minh alert AK leak, Security Alerts, trạng thái các host ECS, dấu hiệu malware, web shell, reverse shell hoặc thay đổi bất thường.
- **RAM:** xem user/role, AccessKey và policies có thay đổi; đối chiếu danh sách được phép với hệ thống quản lý danh tính nội bộ.
- **ECS / ACK / SAE:** rà instance, pod, image, service account, namespace, egress, container env, job/cronjob và dấu vết truy cập bất thường.
- **VPC / Security Group:** tìm rule công khai mới, thay đổi route, EIP hay NAT. Khôi phục rule theo cấu hình được duyệt thay vì xóa đại trà.
- **OSS / RDS / SLS:** xem quyền bucket, đối tượng nhạy cảm, backup, tài khoản database, access log và sự kiện dữ liệu (nếu có).
- **Expenses and Costs:** lọc bất thường theo dịch vụ, region và thời gian; dự toán khoản phát sinh còn tiếp tục khi tài nguyên không bị thu hồi.

Nếu thiếu quyền truy cập log hoặc xảy ra gian lận/chi phí lớn, báo đội chịu trách nhiệm và gửi ticket cho Alibaba Cloud theo quy trình hỗ trợ; không cam kết nhà cung cấp sẽ tự đảo ngược giao dịch đã thành công hay tự hoàn tiền.

## 6. Khôi phục hệ thống và đóng các đường truy cập tồn lưu

Một AccessKey bị vô hiệu hóa không làm mất hiệu lực các thay đổi mà kẻ tấn công đã thực hiện. Ví dụ: attacker có thể dùng khóa để tạo RAM user mới, gắn quyền cao, mở Security Group hoặc thêm public bucket policy. Sau khi đã chặn AK ban đầu, những cấu hình đó vẫn có thể tiếp tục gây hại. Giai đoạn **eradication** cần loại bỏ đường truy cập trái phép và đưa hệ thống về trạng thái đã được phê duyệt.

### 6.1. Điều tra trước khi xóa hoặc rollback

1. **Chụp trạng thái và lưu chứng cứ:** xuất cấu hình RAM/role, policy, danh sách ECS/ACK và các sự kiện liên quan; ghi lại resource ID, region, timestamp, creator, tag, owner. Nếu phát hiện instance bị xâm nhập, phối hợp đội IR thu log, snapshot/forensic image theo chính sách trước khi phá hủy hiện trạng khi có thể.
2. **Chặn persistence:** thu hồi AccessKey lạ, vô hiệu hóa RAM user không được cấp phép, loại policy/role/trust bất thường, thu hồi quyền AssumeRole trái phép. Với STS token của role bị lộ cần áp dụng biện pháp thu hồi quyền role phù hợp; kiểm tra lại sự kiện sau containment.
3. **Sửa cấu hình mạng và dữ liệu:** đóng rule Security Group tạo trái phép, thu hồi chính sách OSS công khai, reset secret/database account liên quan, điều chỉnh route/EIP, khôi phục bucket policy hoặc snapshot theo bản cấu hình đáng tin cậy.
4. **Xử lý máy và workload bị nghi xâm nhập:** không chỉ đổi credential trên máy đã có dấu hiệu malware/RCE. Cô lập host, điều tra entry point, cập nhật bản vá, rebuild image sạch và deploy lại từ nguồn tin cậy; thay mọi secret từng có thể truy cập từ host đó.
5. **Khôi phục dịch vụ:** đối chiếu Infrastructure as Code, cấu hình backup, quy trình deploy, quyền tối thiểu và chỉ số hoạt động. Kiểm thử API, message processing, database migration, object read/write và job định kỳ theo đường đi thực tế.
6. **Kiểm tra hậu khôi phục:** truy vấn thêm sự kiện quản lý mới, cảnh báo Security Center, chi phí theo vùng và permission diff. Không đóng incident ngay khi trang chủ ứng dụng hoạt động trở lại.

Trong các tác vụ rollback, chú ý **tài nguyên có chủ sở hữu hợp lệ**. Ví dụ, một instance ECS xuất hiện ở region không quen chưa chắc là máy được tạo trái phép; xác thực lịch deploy và metadata trước khi xóa. Với tài nguyên bị nghi tham gia khai thác, nên cô lập network và giữ bằng chứng cần thiết trước thao tác không thể khôi phục.

### 6.2. Ma trận khôi phục theo loại ảnh hưởng

| Ảnh hưởng đã xác nhận | Hành động khắc phục | Điều kiện kiểm chứng |
|---|---|---|
| RAM user/AccessKey lạ được tạo | Thu hồi quyền; vô hiệu hóa/xóa key và user trái phép; điều tra ai tạo. | Không còn principal/credential ngoài danh sách cho phép. |
| Policy hoặc role trust bị mở rộng | Khôi phục policy đã phê duyệt; rà quyền <code>ram:*</code> và <code>sts:AssumeRole</code>. | Access review chứng minh chỉ principal được phép có thể assume role/truy cập resource. |
| ECS/ACK workload lạ | Cô lập network, lưu bằng chứng, gỡ workload trái phép; rebuild máy nhiễm. | Inventory và workload runtime khớp IaC/baseline; không có job lạ hoạt động. |
| SG/OSS public access bị thay | Khôi phục quy tắc chuẩn, bucket ACL/policy và hạn chế truy cập. | Test từ mạng ngoài/identity không được phép không truy cập được; workload hợp lệ vẫn hoạt động. |
| Dữ liệu bị sửa/xóa | Đánh giá tính toàn vẹn; chọn bản backup sạch; khôi phục theo RPO/RTO thực tế. | Kiểm tra checksum, dữ liệu nghiệp vụ và ứng dụng sau restore. |
| Nghi rò rỉ dữ liệu | Tổng hợp access log/data events nếu có, phân loại mức ảnh hưởng và yêu cầu thông báo. | Có đánh giá evidence, giới hạn điều tra và quyết định thông báo được ghi nhận. |
| Chi phí tăng bất thường | Xác định instance/băng thông/SMS/region phát sinh, ngừng nguồn chi phí trái phép. | Hóa đơn và usage trend ổn định; có ticket/đối soát nếu phát sinh tranh chấp. |

**Cách xử lý thận trọng với backup:** đừng mặc định bản backup gần nhất là sạch. Dựa vào thời điểm xâm nhập ước tính và log backup để chọn điểm khôi phục, đối chiếu thay đổi dữ liệu nghiệp vụ hợp lệ và kiểm tra khả năng khôi phục trước khi thao tác production.

## 7. Tìm nguyên nhân lộ và ngăn tái diễn

### 7.1. Tìm đúng nguồn rò rỉ

Một AccessKey cũ có thể bị lộ từ nhiều bản sao:

- Repository công khai hoặc private đã từng được public; Git history, fork, pull request, release tarball và gói package.
- Secrets trong CI/CD environment, log job, artifact build, file cache, cấu hình runner dùng chung, hệ thống quản lý deployment.
- Dockerfile, OCI image layer, Helm chart values, K8s Secret thiếu giới hạn RBAC, manifest được đưa lên registry.
- Tệp cấu hình của ECS, backup/snapshot máy, Nacos/config center, hệ thống quản lý cấu hình, file chia sẻ.
- Lỗ hổng đọc tệp, RCE, SSRF, máy quản trị bị cài malware, extension browser hoặc thiết bị thất lạc.
- Log debug in nguyên header/credential, ticket hỗ trợ hoặc trao đổi qua chat.

Sau khi chặn khóa, xóa credential khỏi mã nguồn **hiện tại và những bản lịch sử có thể truy cập**, artifact và cache liên quan. Với một secret đã lộ, **việc viết lại Git history không khiến secret cũ trở lại an toàn**. Luôn rotation trước hoặc song song với xử lý bản sao. Tham khảo chính sách nội bộ về việc rewrite Git history và thông báo cho collaborator trước khi force-push vì có thể làm sai lệch commit refs.

### 7.2. Thiết kế lại cơ chế xác thực

~~~mermaid
flowchart LR
    X[Ứng dụng trên ECS/ACK] --> R[RAM role của workload]
    R --> S[STS credential tạm thời]
    S --> A[Alibaba Cloud API / OSS]
    P[CI/CD hoặc quản trị] --> I[SSO / danh tính được xác thực]
    I --> T[RAM role được cấp quyền hẹp]
    T --> A
    Q[ActionTrail + Security Center] -. Giám sát .-> A
~~~

**Ưu tiên credentials tạm thời** cho workload:

1. Với **ECS**, sử dụng **Instance RAM Role** có quyền tối thiểu để ứng dụng lấy credential tạm thời; tăng cường an toàn instance metadata theo cơ chế được Alibaba Cloud hỗ trợ.
2. Với **ACK**, dùng cơ chế RAM role cho workload/pod được nền tảng hỗ trợ ở phiên bản cluster hiện tại; kiểm soát service account, namespace, IAM trust và RBAC.
3. Với CI/CD hỗ trợ federation, dùng role có trust policy giới hạn đúng dự án, môi trường và người được phép thay cho AccessKey dài hạn khi triển khai được.
4. Với tích hợp bắt buộc AccessKey dài hạn, tạo RAM user chuyên biệt ít quyền, lưu Secret trong secret manager, đặt thời gian xoay định kỳ, dùng AccessKey network ACL/IP allowlist khi phù hợp và audit sử dụng.

Tránh dùng **root account** cho triển khai ứng dụng và tác vụ định kỳ. Tài khoản chính cần MFA mạnh, thông tin liên hệ khôi phục chính xác và quy trình truy cập quản trị khẩn cấp có kiểm soát.

### 7.3. Bảo vệ secret và cấu hình cảnh báo

| Biện pháp | Mục tiêu | Cách kiểm chứng định kỳ |
|---|---|---|
| **Secret scanning** trước commit và trên CI | Phát hiện AK/SK trong Git, artifact và cấu hình. | Pipeline từ chối fixture mô phỏng secret theo bộ quy tắc scanner; không dùng secret thật để thử. |
| **Managed secrets / KMS phù hợp** | Tập trung phân quyền đọc, versioning/rotation và audit truy cập secret. | Chỉ workload được phép lấy secret; log không chứa Secret. |
| **RAM least privilege** | Hạn chế thiệt hại nếu một principal bị lộ. | So sánh policy với API thực sự cần, rà permission định kỳ. |
| **MFA và đăng nhập qua SSO** | Giảm nguy cơ chiếm quyền console. | Kiểm tra trạng thái MFA với các danh tính quản trị và thủ tục khôi phục. |
| **ActionTrail trail → SLS/OSS** | Giữ bằng chứng về API management và những data events đã bật. | Có bản ghi ở Logstore/bucket, đủ retention và cảnh báo khi trail bị sửa. |
| **Security Center alert** | Nhận thông báo rò rỉ khóa, hành vi host bất thường. | Đường gửi SMS/email/console được thử; on-call nhận được alert. |
| **Cảnh báo chi phí/quota** | Phát hiện ECS, băng thông, SMS hoặc resource mới bất thường. | Cảnh báo đến đúng người chịu trách nhiệm; ngưỡng theo workload. |
| **IaC và drift detection** | Phát hiện thay đổi RAM/SG/OSS ngoài phê duyệt. | So sánh runtime config với nguồn cấu hình chuẩn. |

Đừng đánh giá bảo mật chỉ dựa vào số lượng khóa được xoay. Cần biết **có bao nhiêu khóa còn tồn tại, gắn với principal nào, quyền gì, do workload nào dùng, ai chịu trách nhiệm và có được ghi nhận sử dụng thực tế không**. Những khóa không có owner cần được điều tra và loại bỏ có kiểm soát.

### 7.4. Liên lạc và đóng sự cố

Biên bản kết thúc cần đủ để một người không trực tiếp tham gia vẫn hiểu được phạm vi, hành động và giới hạn bằng chứng.

| Trường | Nội dung cần ghi |
|---|---|
| Thời điểm | Phát hiện, lần lộ ước tính, dấu hiệu bị khai thác đầu tiên, khóa bị vô hiệu hóa, khôi phục. |
| Hệ thống | Account/region, các RAM principal, ECS/ACK/OSS/RDS/SLS và pipeline ảnh hưởng. |
| Chứng cứ | Event IDs, link an toàn đến log/timeline, screenshot đã che Secret, bản cấu hình diff. |
| Hành động | Credential nào đã xoay/xóa, quyền và resource nào đã sửa, ai phê duyệt. |
| Ảnh hưởng | Downtime, dữ liệu, chi phí, service degradation, đối tác/người dùng bị tác động. |
| Khoảng trống | Mốc thời gian không có log, data events chưa bật, nguồn IP chưa xác minh. |
| Theo dõi | Owner, hạn xử lý hậu kiểm, cảnh báo, biện pháp phòng ngừa được giao. |

Khi có khả năng ảnh hưởng tới dữ liệu khách hàng, pháp lý hoặc yêu cầu thông báo đối tác, chuyển cho bộ phận chịu trách nhiệm đánh giá theo chính sách và quy định áp dụng; không tùy tiện xác nhận “không có rò rỉ” chỉ vì ActionTrail không hiện sự kiện đọc dữ liệu.

## 8. Bài thực hành tình huống

### 8.1. Tình huống giả lập

Nền tảng <code>shop-platform</code> chạy order API trên ACK, báo cáo trên ECS, dữ liệu đơn hàng trong RDS và ảnh sản phẩm trong OSS. Một scanner báo file build log của CI/CD có **AccessKey ID và Secret** của RAM user <code>shop-deployer</code>, đang gắn quyền tạo ECS và thao tác một số bucket. Dùng account lab và **dữ liệu giả lập** để thực hành; không đưa AccessKey thật lên GitHub hoặc log.

Các sự kiện giả lập:

| Thời điểm UTC | Tín hiệu | Diễn giải ban đầu |
|---|---|---|
| 05:00 | Secret scanner phát hiện AK/SK trong artifact. | Credential được coi đã lộ, chưa rõ có bị khai thác hay không. |
| 05:08 | ActionTrail ghi nhận <code>CreateInstance</code> tại region lạ. | Có dấu hiệu sử dụng bất thường, cần xác nhận owner và sự kiện thành công. |
| 05:09 | Xuất hiện <code>CreateAccessKey</code> liên quan một RAM principal. | Có thể là persistence; xác minh trước khi kết luận. |
| 05:12 | Incident commander chỉ đạo vô hiệu hóa AK nghi lộ. | Ngăn các API call mới bằng AK cũ. |
| 05:18 | SRE phát hiện job deploy đang dùng AK đã tắt. | Cần cấp credential thay thế và chạy kiểm thử. |
| 06:00 | Rà soát IAM, resource, chi phí và log bổ sung. | Xác định thiệt hại và khả năng còn đường vào khác. |

### 8.2. Các bước học viên cần thực hiện

1. **Phân loại:** xác định loại credential, quyền đi kèm, độ nghiêm trọng và các hệ thống có thể bị ảnh hưởng. Viết ba giả thuyết cần kiểm chứng: tạo resource trái phép, tăng quyền và rò dữ liệu.
2. **Containment:** trình bày thứ tự vô hiệu hóa/rotation của AK đã lộ, phương án giảm gián đoạn cho ACK, và kế hoạch ứng phó nếu đã thấy hành vi bất thường. Phân biệt việc tắt AK với đổi mật khẩu console.
3. **Investigation:** trong một tập event mẫu hoặc log lab, lọc <code>AccessKey ID</code>, <code>CreateInstance</code>, <code>CreateAccessKey</code>, IP, resource và region; đánh dấu sự kiện cần xác minh owner.
4. **Persistence:** lập danh sách RAM users/keys/roles, SG, ECS mới và policies phải kiểm tra. Giải thích vì sao chỉ xóa ECS instance lạ hoặc đổi key cũ chưa đủ.
5. **Recovery:** mô tả cách cấp RAM role hoặc AK mới ít quyền cho CI/CD, kiểm thử pipeline, bảo vệ artifact và ứng dụng, khôi phục cấu hình SG/OSS nếu phát hiện thay đổi.
6. **Post-incident:** thiết kế ít nhất ba detection rules/cảnh báo và một biên bản gồm ảnh hưởng, chứng cứ, gaps và owner.

### 8.3. Tiêu chí đánh giá bài làm

Một bài làm đạt yêu cầu phải:

- Coi một cặp AK/SK đã lộ là credential không đáng tin cậy; lựa chọn cô lập theo **mức rủi ro thực tế**, có đánh giá phụ thuộc production.
- Mô tả được nơi tìm thông tin **AccessKey ID, event, IP, region** trong ActionTrail và nêu giới hạn của management events so với data-plane logs.
- Phân biệt RAM AccessKey dài hạn, mật khẩu console và STS temporary token khi chọn cách thu hồi.
- Đánh giá được **persistence**: RAM identity/AccessKey mới, role trust, security group và workload do attacker tạo.
- Có xác nhận sau khôi phục bằng kiểm thử chức năng, quyền truy cập, alert và chi phí; nêu rõ các khoảng trống chưa kết luận được.

## 9. Những sai lầm cần tránh

**“Chỉ cần xóa file secret khỏi Git là xong.”** Secret có thể còn trong Git history, fork, cache hoặc đã được sao chép. Việc xóa file không làm khóa bị lộ trở nên an toàn; phải chặn và thay credential.

**“Disable AK nghĩa là xóa mọi quyền truy cập của kẻ tấn công.”** API đã thực hiện, RAM users/roles/key mới, SG mở, ECS lạ và STS token đã cấp có thể vẫn tạo đường truy cập độc lập.

**“Không có event lạ nên không có dữ liệu bị lấy.”** ActionTrail quản lý sự kiện control plane; các hoạt động data plane cần bật log tương ứng. Cũng phải tính độ trễ cập nhật và khoảng thời gian retention.

**“Có Security Center là không cần quét secret.”** Phạm vi phát hiện leak công khai được nhà cung cấp mô tả cụ thể; repository khác, công cụ CI/CD, thiết bị phát triển và log ứng dụng có thể không được quét bởi cùng tính năng.

**“IP whitelist giải quyết triệt để.”** IP được phép có thể là NAT, runner chia sẻ hoặc máy đã bị xâm nhập. Network ACL là lớp hạn chế bổ sung, không thể thay rotation và kiểm soát danh tính.

**“Thay khóa ngay cho mọi hệ thống không cần đo tác động.”** Nếu vô hiệu hóa một AK đang dùng rộng rãi, hệ thống production có thể lỗi API. Cần kiểm soát phục hồi và test. Ngược lại, khi có tấn công đang diễn ra, không để lo ngại downtime trì hoãn containment vô thời hạn.

**“Đóng incident sau khi giao diện ứng dụng trả 200.”** Cần xác minh job nền, pipeline, xử lý hàng đợi, IAM, cấu hình tài nguyên, rò dữ liệu và chi phí.

## 10. Checklist ứng cứu tham khảo

Sử dụng checklist sau cho một tình huống thật; ghi người thực hiện và bằng chứng riêng cho từng mục.

- [ ] Xác minh nguồn cảnh báo, loại credential, owner, thời điểm và hệ thống liên quan.
- [ ] Mở incident và dùng danh tính quản trị sạch để kiểm tra RAM/console.
- [ ] Cô lập/vô hiệu hóa credential bị lộ hoặc áp dụng biện pháp giảm rủi ro rất ngắn khi rotation chưa hoàn tất.
- [ ] Lưu AccessKey ID đã che phù hợp, ActionTrail event IDs, log và cấu hình liên quan vào kho chứng cứ.
- [ ] Kiểm tra root account, RAM users/keys/roles/trust, MFA và STS sessions liên quan.
- [ ] Rà ECS, ACK, VPC/Security Group, OSS, RDS, SLS và mọi region/account có thể bị ảnh hưởng.
- [ ] Thay credential cho ứng dụng, pipeline và đối tác; ưu tiên RAM role/STS và quyền tối thiểu.
- [ ] Vô hiệu hóa/xóa credential cũ; sửa cấu hình trái phép và điểm rò rỉ ban đầu.
- [ ] Đánh giá dữ liệu, backup, chi phí bất thường và yêu cầu báo cáo/thông báo.
- [ ] Kiểm thử chức năng, đối chiếu log/alerts, phân công hậu kiểm và chốt incident report.

## Tài liệu tham khảo chính thức

Các tài liệu dưới đây được dùng để đối chiếu thao tác và giới hạn của dịch vụ. Khi áp dụng, xem lại phiên bản console, loại tài khoản, region và cập nhật hướng dẫn hiện hành.

1. [Alibaba Cloud RAM — AccessKey leak response plan](https://www.alibabacloud.com/help/en/ram/user-guide/solution-to-accesskey-leakage) (cập nhật 13/10/2026): quy trình cô lập/rotation, đánh giá consumer và rủi ro hóa đơn.
2. [Alibaba Cloud RAM — Disable a RAM user's AccessKey](https://www.alibabacloud.com/help/en/ram/user-guide/disable-an-accesskey-pair-of-a-ram-user) (cập nhật 28/09/2026): tác động khi tắt khóa và kiểm tra quyền.
3. [Alibaba Cloud RAM — Rotate an AccessKey for a RAM user](https://www.alibabacloud.com/help/en/ram/user-guide/rotate-accesskey-pairs-of-ram-users) (cập nhật 10/07/2026): hai khóa, đổi consumer, disable và delete.
4. [Alibaba Cloud ActionTrail — Query AccessKey logs](https://www.alibabacloud.com/help/en/actiontrail/user-guide/query-the-logs-of-an-accesskey-pair) (cập nhật 08/09/2026): AccessKey Event Query, IP/Resource List, high-risk events và giới hạn STS/data events.
5. [Alibaba Cloud ActionTrail — Overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): management events, data events, lịch sử 90 ngày và log delivery.
6. [Alibaba Cloud Security Center — AccessKey leak detection](https://www.alibabacloud.com/help/en/security-center/user-guide/detection-of-accesskey-pair-leaks) (cập nhật 23/09/2026): phạm vi GitHub public, trạng thái cảnh báo và thao tác thủ công.
7. [Alibaba Cloud RAM — FAQ about RAM roles and STS tokens](https://www.alibabacloud.com/help/en/ram/support/faq-about-ram-roles-and-sts-tokens) (cập nhật 18/09/2026): thời hạn, quyền và cách thu hồi role token đã bị lộ.
8. [Alibaba Cloud ECS — Protect accounts and prevent credential leaks](https://www.alibabacloud.com/help/en/ecs/user-guide/protect-alibaba-cloud-accounts-and-prevent-credential-leakage): MFA, RAM role, instance metadata và trách nhiệm bảo vệ workload.
