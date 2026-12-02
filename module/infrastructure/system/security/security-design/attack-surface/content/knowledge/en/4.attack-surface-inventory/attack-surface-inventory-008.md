# Identity inventory: kiểm kê danh tính và quyền truy cập

**Identity inventory** là danh mục có cấu trúc về các danh tính có thể truy cập hệ thống, dữ liệu hoặc tài nguyên của tổ chức. Danh tính ở đây bao gồm con người, tài khoản quản trị, tài khoản dịch vụ, workload identity, ứng dụng, bot, khóa truy cập và danh tính liên kết từ đối tác hoặc nhà cung cấp. Danh mục cần cho biết danh tính thuộc về ai hoặc thành phần nào, được xác thực bằng cách nào, có quyền gì, truy cập tài sản nào và còn cần tồn tại hay không.

Trong quản lý bề mặt tấn công, danh tính là một loại tài sản và đồng thời là con đường để tiếp cận những tài sản khác. Một API có thể không mở quyền truy cập trực tiếp cho Internet nhưng vẫn có thể bị tác động nếu token của ứng dụng bị lộ. Một tài khoản nhân viên có thể có quyền truy cập qua SSO vào nhiều ứng dụng SaaS. Một service account có quyền rộng có thể cho phép workload truy cập database hoặc thay đổi tài nguyên cloud. Vì vậy, kiểm kê máy chủ, endpoint và ứng dụng mà không kiểm kê danh tính cùng quyền sẽ bỏ sót nhiều đường tấn công quan trọng.

Mục tiêu của identity inventory là trả lời được: có những danh tính nào; danh tính nào đang hoạt động; ai chịu trách nhiệm; chúng được cấp quyền ở đâu và theo phạm vi nào; thông tin xác thực được quản lý ra sao; và điều gì xảy ra khi danh tính không còn cần thiết. Inventory tốt giúp phát hiện tài khoản mồ côi, quyền dư thừa, thông tin xác thực tồn tại quá lâu và quan hệ tin cậy có thể mở rộng phạm vi truy cập.

## Danh tính trong phạm vi kiểm kê

Không nên giới hạn inventory ở tài khoản người dùng trong hệ thống đăng nhập tập trung. Mỗi loại danh tính có mục đích, vòng đời và cách kiểm soát riêng.

| Loại danh tính | Ví dụ | Nội dung cần chú ý |
|---|---|---|
| Danh tính con người | Nhân viên, quản trị viên, nhà thầu, cộng tác viên | Chủ thể, trạng thái công việc, MFA, nhóm, quyền, lần đăng nhập gần nhất |
| Danh tính đặc quyền | Tài khoản quản trị hệ điều hành, cloud, database hoặc nền tảng | Phạm vi quyền, cơ chế cấp quyền tạm thời, phê duyệt và nhật ký thao tác |
| Tài khoản dịch vụ | Service account dùng bởi ứng dụng hoặc tiến trình | Chủ sở hữu kỹ thuật, workload sử dụng, quyền, secret và lịch luân chuyển |
| Workload identity | Danh tính gắn với VM, container, pod, function hoặc workload cloud | Cách cấp danh tính tự động, audience, scope, thời hạn token và tài nguyên đích |
| Danh tính ứng dụng | OAuth client, service principal, ứng dụng tích hợp SaaS | Người đăng ký, quyền API, redirect URI, secret/certificate và consent |
| Bot và tài khoản tự động hóa | Bot cập nhật mã, agent CI/CD, tài khoản đồng bộ | Repository hoặc workflow được phép, quyền ghi, token và điều kiện kích hoạt |
| Danh tính liên kết | Người dùng hoặc workload từ tổ chức đối tác qua federation | Issuer, subject mapping, trust policy, audience và điều kiện chấp nhận |
| Khóa và thông tin xác thực | SSH key, API key, access key, certificate, refresh token | Chủ sở hữu, nơi sử dụng, phạm vi, thời hạn, trạng thái và quy trình thu hồi |

Một tài khoản dịch vụ không phải lúc nào cũng là một người dùng trong thư mục danh tính. Nó có thể tồn tại trong IAM của cloud, Kubernetes, database, CI/CD hoặc một ứng dụng riêng. Do đó, cần kết hợp nhiều nguồn để có bức tranh đầy đủ.

## Phân biệt danh tính, thông tin xác thực và quyền

Ba khái niệm này liên quan chặt chẽ nhưng không thể dùng thay thế cho nhau:

- **Danh tính (identity/principal):** chủ thể mà hệ thống nhận diện, chẳng hạn một nhân viên, ứng dụng hoặc workload.
- **Thông tin xác thực (credential):** bằng chứng được dùng để chứng minh danh tính, chẳng hạn mật khẩu, khóa, chứng thư, token hoặc cơ chế xác thực liên kết.
- **Quyền (permission/entitlement):** hành động hoặc tài nguyên mà danh tính được phép sử dụng, chẳng hạn đọc một bucket, triển khai một dịch vụ hoặc quản trị một tenant.

Một danh tính có thể có nhiều thông tin xác thực và nhiều tập quyền ở các hệ thống khác nhau. Thu hồi một API key không nhất thiết vô hiệu hóa các phiên đăng nhập khác của cùng ứng dụng. Xóa tài khoản khỏi một nhóm cũng chưa chắc thu hồi quyền được cấp trực tiếp trong một ứng dụng SaaS. Inventory cần thể hiện các mối quan hệ này để tránh đánh giá thiếu.

Không lưu mật khẩu, private key, access token hoặc giá trị secret nguyên văn trong identity inventory. Chỉ lưu metadata cần thiết như định danh credential, loại, nơi lưu, chủ sở hữu, phạm vi, thời điểm tạo/hết hạn, dấu vân tay hoặc tham chiếu an toàn đến secret manager. Giá trị bí mật phải được bảo vệ trong hệ thống chuyên dụng.

## Vì sao identity inventory là một phần của attack surface?

Danh tính có thể tạo đường truy cập xuyên qua nhiều lớp hạ tầng. Một danh tính bị chiếm quyền có thể cho phép tác nhân:

- Đăng nhập vào cổng quản trị hoặc ứng dụng nội bộ.
- Đọc, sửa hoặc xuất dữ liệu qua API và ứng dụng SaaS.
- Truy cập cloud resource bằng IAM role hoặc access key.
- Thực thi workflow, đọc secret hoặc xuất bản artifact qua CI/CD.
- Di chuyển giữa các hệ thống nhờ nhóm dùng chung, quyền kế thừa hoặc quan hệ federation.
- Duy trì quyền truy cập sau khi người dùng rời tổ chức nếu tài khoản, token hoặc phiên không được thu hồi đầy đủ.

Các tình huống cần chú ý gồm:

- **Tài khoản mồ côi:** nhân viên, nhà thầu hoặc ứng dụng đã ngừng hoạt động nhưng danh tính vẫn tồn tại.
- **Quyền dư thừa:** danh tính có quyền cao hơn nhu cầu, quyền được cấp trực tiếp ngoài quy trình hoặc thành viên của nhóm đặc quyền không còn cần thiết.
- **Credential tồn tại lâu:** API key, access key hoặc token không có thời hạn phù hợp, không rõ chủ sở hữu hoặc không được luân chuyển.
- **Danh tính dùng chung:** nhiều người hoặc nhiều tiến trình dùng cùng một tài khoản khiến khó quy trách nhiệm và thu hồi quyền riêng lẻ.
- **Ứng dụng được cấp consent rộng:** OAuth client hoặc tích hợp SaaS có quyền đọc dữ liệu hay thao tác trên nhiều tài nguyên.
- **Trust relationship quá rộng:** một tổ chức, tenant hoặc workload bên ngoài được chấp nhận mà thiếu điều kiện giới hạn issuer, subject, audience hoặc scope.
- **Tài khoản đặc quyền thường trực:** quyền quản trị luôn được giữ dù chỉ cần cho một nhiệm vụ ngắn hạn.

Không phải mọi quyền rộng hoặc tài khoản lâu năm đều là lỗ hổng. Cần xác minh mục đích, khả năng sử dụng, kiểm soát bù trừ và tác động nếu danh tính bị xâm phạm.

## Thiết kế bản ghi identity inventory

Trước khi tổng hợp dữ liệu, cần thống nhất các trường chung và trường riêng theo loại danh tính. Định danh ổn định giúp liên kết cùng một principal qua nhiều nguồn mà không nhầm với tên hiển thị.

| Trường | Nội dung cần ghi | Mục đích |
|---|---|---|
| Identity ID | ID nội bộ hoặc ID gốc từ hệ thống cấp | Định danh và đối soát bản ghi |
| Tên hiển thị | Tên tài khoản, ứng dụng hoặc workload | Giúp người vận hành nhận biết |
| Loại principal | Human, admin, service, workload, application, bot, federated | Chọn quy trình và kiểm soát phù hợp |
| Issuer / directory | IdP, tenant, cloud account hoặc hệ thống phát hành danh tính | Xác định nơi quản lý danh tính |
| Chủ sở hữu | Người, nhóm hoặc nhóm kỹ thuật chịu trách nhiệm | Xác nhận mục đích và xử lý khi có vấn đề |
| Mục đích | Công việc hoặc workload cần danh tính này | Phát hiện danh tính không còn nhu cầu |
| Trạng thái vòng đời | Đề xuất, hoạt động, tạm khóa, hết hạn, thu hồi | Theo dõi trạng thái sử dụng |
| Phương thức xác thực | SSO, MFA, certificate, workload federation, key hoặc token | Hiểu cách danh tính được xác minh |
| Credential metadata | Loại, ID tham chiếu, nơi lưu, thời hạn, lần luân chuyển gần nhất | Quản lý credential mà không lưu bí mật |
| Nhóm và vai trò | Nhóm, role, policy, entitlement và quyền trực tiếp | Hiểu quyền được cấp |
| Phạm vi tài nguyên | Ứng dụng, API, project, subscription, database hoặc dữ liệu có thể truy cập | Xác định tác động và đường truy cập |
| Quan hệ tin cậy | Federation, delegated access, consent, role assumption hoặc service binding | Xác định danh tính nào có thể đại diện cho danh tính khác |
| Hoạt động gần nhất | Lần đăng nhập hoặc lần sử dụng gần nhất theo nguồn có sẵn | Phát hiện danh tính không hoạt động |
| Nguồn và độ tin cậy | Hệ thống nguồn, thời điểm đồng bộ, trạng thái xác minh | Đánh giá độ mới và độ chính xác |
| Ngày rà soát tiếp theo | Hạn xác nhận quyền và mục đích | Duy trì vòng đời |

Các trường chuyên biệt có thể bổ sung cho từng loại. Danh tính con người có thể cần mã nhân sự, trạng thái hợp đồng và người quản lý; service account cần workload sử dụng; OAuth application cần client ID, redirect URI và consent; federated identity cần issuer, subject và audience. Chỉ lưu thông tin cần thiết cho quản trị và bảo mật.

## Nguồn dữ liệu để khám phá danh tính

Không có một hệ thống nào luôn chứa mọi danh tính và mọi quyền. Cần chọn nguồn theo loại thông tin cần xác minh.

| Nguồn | Dữ liệu thường cung cấp | Giới hạn cần xem xét |
|---|---|---|
| HR và hệ thống quản lý nhà thầu | Trạng thái nhân sự, bộ phận, quản lý, ngày bắt đầu/kết thúc | Không thể hiện đầy đủ quyền kỹ thuật đã cấp |
| Identity Provider / directory | Người dùng, nhóm, đăng nhập, MFA, federation, ứng dụng | Có thể không phản ánh quyền cấp trực tiếp trong từng SaaS hoặc cloud |
| Cloud IAM | User, role, service principal, policy, access key, workload identity | Chỉ bao phủ tài khoản, project hoặc tenant được kết nối |
| SaaS administration | Tài khoản, nhóm, role, API token, ứng dụng tích hợp | Mỗi nền tảng có mô hình quyền và cách xuất dữ liệu khác nhau |
| Kubernetes và nền tảng container | Service account, role binding, workload và quyền API | Có thể không phản ánh đầy đủ quyền cloud bên ngoài cluster |
| CI/CD và repository | Bot, deploy key, runner identity, token và quyền workflow | Một số credential được lưu trong secret store hoặc hệ thống ngoài |
| Secret manager / PKI | Metadata secret, certificate, key, thời hạn và lần luân chuyển | Không nên xuất giá trị bí mật vào inventory |
| API gateway và log | Client identity, token issuer, scope, hoạt động truy cập | Log có thể thiếu hoặc đã hết thời hạn lưu |
| Database và hệ thống dữ liệu | User, role, grant, account và quyền truy cập dữ liệu | Có thể tồn tại tài khoản cục bộ không đồng bộ với IdP |
| Hồ sơ nhà cung cấp và dự án | Đầu mối đối tác, mục đích tích hợp, thời hạn hợp đồng | Cần đối chiếu với tài khoản và quyền thực tế |

Ưu tiên API quản trị hoặc báo cáo có thẩm quyền từ hệ thống nguồn. Nhật ký hoạt động giúp xác nhận việc sử dụng nhưng không thay thế danh sách quyền đã cấp. Ngược lại, danh sách quyền không cho biết chắc danh tính có còn được sử dụng hay không. Kết hợp cấu hình, hoạt động và xác nhận của chủ sở hữu để đưa ra kết luận.

## Quy trình xây dựng identity inventory

### 1. Xác định phạm vi

Ghi rõ tổ chức, tenant, cloud account, ứng dụng, môi trường, nhóm người dùng, nhà cung cấp và hệ thống thuộc phạm vi. Xác định loại danh tính cần kiểm kê: con người, đặc quyền, workload, ứng dụng, bot, khóa và quan hệ federation. Ghi lại hệ thống nằm ngoài phạm vi cùng lý do và người chịu trách nhiệm.

### 2. Thu thập danh tính và quyền từ nguồn gốc

Lấy danh sách principal, nhóm, role, policy, credential metadata và quan hệ tin cậy từ các nguồn phù hợp. Ghi thời điểm đồng bộ, phạm vi tài khoản, quyền truy vấn và lỗi kết nối. Nếu một nguồn không thể đọc được quyền hiệu lực, ghi rõ giới hạn đó thay vì giả định rằng dữ liệu nhóm đã bao quát toàn bộ quyền.

### 3. Chuẩn hóa và liên kết

Chuẩn hóa loại principal, issuer, tenant, trạng thái và định dạng định danh. Liên kết tài khoản với hồ sơ nhân sự, ứng dụng với chủ sở hữu kỹ thuật, workload với tài nguyên chạy và credential với secret manager. Tránh hợp nhất hai danh tính chỉ vì tên hiển thị giống nhau; dùng ID gốc, issuer và tenant để phân biệt.

### 4. Xác định quyền hiệu lực

Tổng hợp quyền trực tiếp, quyền qua nhóm, role kế thừa, policy, scope token và quyền được ủy quyền. Xác định tài nguyên mà principal có thể truy cập và hành động có thể thực hiện. Khi hệ thống không hỗ trợ tính toán quyền hiệu lực đầy đủ, ghi nhận phần đã biết và đánh dấu phần chưa xác minh.

### 5. Gắn chủ sở hữu và mục đích

Mỗi danh tính cần có người hoặc nhóm chịu trách nhiệm. Với tài khoản con người, đối chiếu trạng thái công việc và quản lý. Với service account, xác định ứng dụng hoặc workload sử dụng. Với ứng dụng bên thứ ba, xác định người đăng ký, chủ sở hữu tích hợp và lý do cấp consent. Danh tính không rõ chủ sở hữu phải được đưa vào hàng đợi xác minh.

### 6. Đánh giá hoạt động và vòng đời

Đối chiếu thời điểm đăng nhập hoặc sử dụng, thời hạn credential, ngày hết hạn hợp đồng và trạng thái workload. Không tự động xóa chỉ vì không thấy hoạt động trong một khoảng thời gian: có tài khoản dùng theo mùa vụ, tác vụ định kỳ hoặc quy trình khẩn cấp. Xác minh với chủ sở hữu trước khi khóa hoặc thu hồi.

### 7. Phân tích quan hệ tin cậy và đường truy cập

Nối principal với ứng dụng, API, tài nguyên, dữ liệu và danh tính khác mà nó có thể đại diện. Xem xét federation, delegated consent, role assumption, group nesting và quyền truy cập chéo tenant. Những quan hệ này có thể tạo đường từ một tài khoản ít quan trọng đến tài nguyên có tác động lớn.

### 8. Xác minh, ưu tiên và cập nhật

Xác nhận các danh tính có quyền cao, quyền truy cập dữ liệu nhạy cảm hoặc trust relationship rộng với chủ sở hữu. Ghi lại bằng chứng, độ tin cậy, người xử lý và thời hạn. Cập nhật inventory khi có thay đổi nhân sự, ứng dụng, workload, quyền, credential hoặc nhà cung cấp.

## Mô hình quan hệ danh tính và tài sản

Identity inventory có giá trị hơn khi thể hiện được danh tính kết nối với tài sản nào và thông qua quan hệ gì. Có thể biểu diễn các quan hệ này bằng đồ thị:

```mermaid
flowchart TD
    HUMAN[Nhân viên] -->|SSO / MFA| IDP[Identity Provider]
    IDP -->|Token / claim| APP[Ứng dụng SaaS]
    APP -->|API permission| DATA[(Dữ liệu khách hàng)]
    DEV[Nhà phát triển] -->|Commit| REPO[Repository]
    REPO -->|Workflow| CI[CI runner identity]
    CI -->|Federated role| CLOUD[Cloud deployment role]
    CLOUD -->|Deploy permission| PROD[Production workload]
    PROD -->|Workload identity| DB[(Database)]
    VENDOR[Đối tác] -->|Federation| EXT[External principal]
    EXT -->|Scoped access| API[Partner API]
```

Mỗi cạnh cần được hiểu rõ: ai khởi tạo, danh tính nào được xác minh, quyền nào được sử dụng, tài nguyên đích là gì và bằng chứng nằm ở đâu. Ví dụ, quan hệ “CI runner sử dụng cloud role” cần ghi issuer, subject condition, audience, policy và tài nguyên có thể thay đổi. Chỉ ghi “CI có quyền cloud” sẽ không đủ để đánh giá mức tác động.

Các quan hệ quan trọng thường gồm:

- Người dùng là thành viên của nhóm hoặc vai trò nào.
- Ứng dụng nhận consent hoặc delegated permission từ ai.
- Workload sử dụng service account hoặc cloud role nào.
- Danh tính ngoài tổ chức được federation vào tenant nào.
- Credential được lưu trong secret manager nào và được workload nào tham chiếu.
- Principal có quyền truy cập ứng dụng, API, database, storage hoặc môi trường nào.

## Ví dụ: kiểm kê danh tính của pipeline triển khai

Một nhóm phát triển có repository mã nguồn, CI runner và workload chạy trên cloud. Pipeline cần tạo artifact và triển khai phiên bản mới lên production. Thay vì dùng access key cố định có quyền quản trị rộng, tổ chức sử dụng danh tính liên kết để CI nhận một role trong thời gian ngắn.

Inventory nên ghi nhận các principal và quyền liên quan:

| Principal | Loại | Chủ sở hữu | Quyền / phạm vi | Câu hỏi cần xác minh |
|---|---|---|---|---|
| Dev user | Human | Nhóm phát triển | Đọc repository, tạo pull request | Có MFA và quyền ghi phù hợp vai trò không? |
| Repository bot | Automation | Nhóm DevOps | Cập nhật dependency hoặc tạo release theo workflow | Token có giới hạn repository và thời hạn không? |
| CI runner identity | Workload | Nhóm DevOps | Chạy job build và yêu cầu role liên kết | Job từ nguồn chưa tin cậy có bị tách khỏi job phát hành không? |
| Cloud deploy role | Federated role | Nhóm Platform | Cập nhật workload trong phạm vi production được chỉ định | Điều kiện issuer, subject và audience có giới hạn đúng không? |
| Runtime service account | Workload | Nhóm ứng dụng | Truy cập database và secret cần cho ứng dụng | Có quyền đọc/ghi đúng phạm vi không? |

Một luồng truy cập có thể diễn ra như sau:

1. Nhà phát triển gửi thay đổi vào repository.
2. Workflow được kích hoạt theo điều kiện nhánh và quy tắc phê duyệt.
3. CI runner nhận danh tính workload phù hợp với job.
4. Hệ thống liên kết danh tính xác minh issuer, subject và audience trước khi cấp role tạm thời.
5. Role chỉ cho phép triển khai các workload được chỉ định.
6. Ứng dụng đang chạy sử dụng service account riêng để truy cập database.

Nếu CI runner bị chiếm quyền, mức tác động phụ thuộc vào điều kiện cấp role và quyền của job. Vì vậy, inventory cần nối workflow với principal, principal với role, role với tài nguyên và tài nguyên với dữ liệu. Việc chỉ ghi nhận tên tài khoản cloud sẽ bỏ qua phần lớn đường truy cập.

## Ưu tiên rủi ro danh tính

Không nên xếp hạng chỉ dựa vào loại tài khoản hoặc số lượng quyền. Cần xét khả năng bị chiếm quyền, phạm vi tài nguyên có thể truy cập và hậu quả nếu quyền bị lạm dụng.

Các yếu tố nên xem xét:

- **Mức đặc quyền:** quyền quản trị tenant, cloud, danh tính, mạng, dữ liệu hoặc triển khai.
- **Phạm vi truy cập:** một tài nguyên cụ thể hay nhiều ứng dụng, tài khoản và môi trường.
- **Độ nhạy tài sản đích:** dữ liệu cá nhân, tài chính, bí mật, khóa ký hoặc hệ thống trọng yếu.
- **Khả năng tiếp cận credential:** credential có nằm trên thiết bị người dùng, trong pipeline, trong log hay trong secret store được kiểm soát.
- **Cơ chế xác thực:** MFA, phishing-resistant authentication, certificate hoặc federation có điều kiện.
- **Thời hạn và hoạt động:** credential lâu không luân chuyển, principal không hoạt động hoặc phiên còn hiệu lực.
- **Quan hệ tin cậy:** quyền đại diện, federation hoặc consent có thể mở rộng sang tenant hay dịch vụ khác.
- **Khả năng giám sát:** có log đăng nhập, cấp quyền, sử dụng credential và thao tác đặc quyền hay không.
- **Chủ sở hữu và mục đích:** danh tính có người chịu trách nhiệm và lý do sử dụng còn hợp lệ không.

Một service account không đăng nhập tương tác vẫn có thể có rủi ro cao nếu nó có quyền quản trị rộng và credential lâu dài. Một tài khoản nhân viên có quyền cơ bản có thể có mức rủi ro thấp hơn, trừ khi tài khoản đó là thành viên của nhóm đặc quyền hoặc có quyền truy cập dữ liệu nhạy cảm.

| Mức ưu tiên | Dấu hiệu gợi ý | Hướng xử lý |
|---|---|---|
| Khẩn cấp | Credential có dấu hiệu bị lộ hoặc sử dụng trái phép; principal có quyền lớn tới tài sản trọng yếu | Kích hoạt quy trình ứng phó, xác minh phiên và thu hồi quyền/credential theo kế hoạch |
| Cao | Quyền quản trị rộng, trust relationship rộng, thiếu MFA hoặc không rõ chủ sở hữu | Rà soát ngay, giới hạn quyền và gán người chịu trách nhiệm |
| Trung bình | Quyền vượt nhu cầu ở phạm vi hẹp, credential hoặc review đã quá hạn | Lập kế hoạch giảm quyền, luân chuyển và xác minh |
| Thấp | Danh tính có mục đích rõ, quyền giới hạn và kiểm soát phù hợp | Duy trì giám sát và rà soát theo chu kỳ |

Các mức trên là hướng dẫn tham khảo. Khi có dấu hiệu xâm nhập, cần theo quy trình ứng phó sự cố của tổ chức; không chờ đến kỳ rà soát inventory.

## Quản lý vòng đời danh tính

Identity inventory phải phản ánh vòng đời từ lúc tạo đến khi thu hồi. Quy trình cần khác nhau giữa con người và danh tính máy.

### Danh tính con người

- **Tiếp nhận:** tạo tài khoản từ nguồn nhân sự có thẩm quyền, xác định người quản lý, nhóm và quyền theo vai trò.
- **Thay đổi công việc:** rà soát quyền cũ khi chuyển nhóm, thay nhiệm vụ hoặc nhận trách nhiệm mới; tránh tích lũy quyền qua nhiều vị trí.
- **Truy cập đặc quyền:** cấp quyền theo nhiệm vụ, có phê duyệt, thời hạn và ghi nhận hoạt động; ưu tiên quyền tạm thời khi phù hợp.
- **Nghỉ việc hoặc kết thúc hợp đồng:** khóa hoặc thu hồi danh tính theo thời điểm hiệu lực, thu hồi phiên, token, khóa và quyền ở các hệ thống liên quan.
- **Tài khoản khẩn cấp:** lưu riêng, giới hạn người được sử dụng, giám sát và kiểm tra định kỳ.

### Danh tính phi con người

- Tạo danh tính cho một ứng dụng hoặc workload cụ thể, tránh dùng chung giữa nhiều hệ thống.
- Ưu tiên workload identity hoặc federation thay cho secret tĩnh khi nền tảng hỗ trợ.
- Giới hạn quyền theo nhiệm vụ, tài nguyên, môi trường và thời hạn.
- Ghi rõ workload, repository, pipeline hoặc dịch vụ sử dụng principal.
- Luân chuyển credential theo chính sách và thu hồi khi workload ngừng hoạt động.
- Xóa role, key, token, certificate và trust policy không còn cần thiết sau khi xác minh phụ thuộc.

### Kiểm soát thay đổi quyền

Mỗi yêu cầu cấp hoặc thay đổi quyền nên có người yêu cầu, chủ sở hữu tài sản, mục đích, phạm vi, thời hạn và người phê duyệt phù hợp. Các quyền đặc quyền hoặc quyền truy cập dữ liệu nhạy cảm cần có bằng chứng và rà soát độc lập. Khi quyền được cấp qua nhóm, policy hoặc federation, cần đánh giá cả đường cấp quyền gián tiếp.

## Kiểm soát bảo mật cho identity inventory

Inventory là dữ liệu nhạy cảm vì nó mô tả ai có thể truy cập tài sản nào. Cần bảo vệ cả hệ thống lưu danh mục và quy trình đồng bộ:

- Giới hạn quyền đọc và sửa theo vai trò; không công khai danh sách tài khoản, quyền và quan hệ tin cậy cho người không có nhiệm vụ.
- Bảo vệ API kết nối nguồn bằng danh tính riêng và quyền đọc tối thiểu.
- Không lưu giá trị secret, private key, mật khẩu hoặc token nguyên văn trong danh mục.
- Ghi log việc truy cập, xuất, sửa, hợp nhất và xóa bản ghi.
- Bảo vệ tính toàn vẹn của dữ liệu chủ sở hữu, quyền, trạng thái và quan hệ federation.
- Mã hóa dữ liệu khi truyền và khi lưu theo chính sách của tổ chức.
- Theo dõi lỗi đồng bộ, phạm vi nguồn bị mất kết nối và thời điểm dữ liệu cuối cùng được xác nhận.
- Dùng kênh xử lý riêng cho các phát hiện liên quan đến credential bị lộ hoặc nghi ngờ xâm nhập.

Khi inventory được dùng để tự động thu hồi quyền, cần có kiểm tra và xác nhận phù hợp trước thao tác có tác động lớn. Dữ liệu lỗi thời hoặc ghép nhầm danh tính có thể khiến hệ thống khóa nhầm tài khoản đang phục vụ nghiệp vụ.

## Chỉ số quản lý identity inventory

Các chỉ số nên đo cả độ bao phủ, chất lượng dữ liệu và mức độ rủi ro:

- Tỷ lệ danh tính có chủ sở hữu và mục đích đã xác minh.
- Tỷ lệ tài khoản con người thuộc phạm vi có MFA hoặc phương thức xác thực mạnh theo chính sách.
- Số danh tính đặc quyền thường trực và số quyền đặc quyền được cấp tạm thời.
- Số service account, application identity hoặc bot không có chủ sở hữu rõ ràng.
- Số credential quá hạn, không rõ nơi lưu hoặc chưa luân chuyển theo chính sách.
- Số principal không hoạt động vượt ngưỡng cần rà soát.
- Số quyền trực tiếp hoặc quyền kế thừa chưa được xác nhận.
- Số trust relationship, consent hoặc federation có phạm vi rộng cần đánh giá.
- Thời gian từ khi nhân sự kết thúc hoặc workload ngừng hoạt động đến khi thu hồi quyền liên quan.
- Tỷ lệ nguồn danh tính được đồng bộ thành công và thời gian từ lần đồng bộ gần nhất.

Chỉ số phải có định nghĩa và mẫu số rõ ràng. Ví dụ, “tỷ lệ MFA” cần nêu rõ nhóm tài khoản nằm trong phạm vi, cách xử lý tài khoản dịch vụ và nguồn xác nhận. Không nên so sánh các nhóm nếu cách tính khác nhau.

## Những nhầm lẫn thường gặp

- **Chỉ tài khoản con người mới là danh tính.** Workload, bot, ứng dụng, service account và danh tính liên kết cũng có thể truy cập tài nguyên.
- **Có tài khoản trong IdP nghĩa là đã kiểm kê đủ quyền.** Ứng dụng SaaS, cloud, database và repository có thể cấp quyền trực tiếp hoặc qua cơ chế riêng.
- **Một danh tính chỉ có một credential.** Một principal có thể có nhiều key, token, certificate hoặc phiên; thu hồi một credential không nhất thiết kết thúc mọi đường truy cập.
- **Không đăng nhập gần đây nghĩa là có thể xóa ngay.** Tài khoản có thể phục vụ tác vụ định kỳ hoặc quy trình khẩn cấp; cần xác minh mục đích và phụ thuộc.
- **Tên service account cho biết chủ sở hữu.** Tên có thể cũ hoặc không rõ nghĩa; cần gắn nhóm chịu trách nhiệm và workload sử dụng.
- **Quyền qua nhóm không cần kiểm kê riêng.** Quyền kế thừa, lồng nhóm, role assumption và delegated consent có thể làm phạm vi truy cập rộng hơn dự kiến.
- **Inventory nên lưu cả secret để dễ tra cứu.** Giá trị bí mật phải nằm trong secret manager hoặc hệ thống chuyên dụng; inventory chỉ lưu metadata và tham chiếu an toàn.
- **Rà soát danh tính mỗi năm là đủ.** Nhân sự, workload, quyền và credential có thể thay đổi liên tục; cần cập nhật theo sự kiện và theo mức rủi ro.

## Tự kiểm tra

1. Phân biệt identity, credential và permission. Vì sao inventory cần thể hiện cả ba?
2. Những loại danh tính phi con người nào thường xuất hiện trong CI/CD và cloud?
3. Vì sao danh sách người dùng từ IdP chưa đủ để xác định quyền hiệu lực trên một ứng dụng SaaS?
4. Cần ghi nhận những thuộc tính nào của một quan hệ federation để đánh giá phạm vi tin cậy?
5. Vì sao không nên lưu giá trị API key hoặc private key trong identity inventory?
6. Những sự kiện nào cần kích hoạt rà soát hoặc thu hồi danh tính và quyền?

## Kết luận

Identity inventory ghi nhận danh tính con người và phi con người, credential metadata, quyền hiệu lực, tài nguyên có thể truy cập, chủ sở hữu và quan hệ tin cậy. Để danh mục phản ánh đúng bề mặt tấn công, cần tổng hợp dữ liệu từ IdP, cloud IAM, SaaS, CI/CD, secret manager và hệ thống vận hành; sau đó chuẩn hóa, liên kết, xác minh và duy trì theo vòng đời. Khi hiểu rõ principal nào có thể làm gì, ở đâu và thông qua đường tin cậy nào, tổ chức có thể giảm quyền dư thừa, thu hồi danh tính không còn cần thiết và ưu tiên bảo vệ những đường truy cập có tác động lớn.
