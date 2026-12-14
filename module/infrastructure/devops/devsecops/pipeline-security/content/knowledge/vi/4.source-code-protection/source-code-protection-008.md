# Giới hạn tài khoản máy, khóa truy cập và tích hợp cài vào kho mã

Kho mã nguồn là điểm kiểm soát quan trọng của chuỗi cung ứng phần mềm. Từ repository, người dùng và hệ thống tự động có thể sửa mã, thay đổi workflow, đọc cấu hình, tạo bản phát hành hoặc kích hoạt triển khai. Vì vậy, bảo vệ kho mã không chỉ là quản lý quyền của tài khoản con người. Tổ chức còn phải kiểm soát tài khoản máy, khóa truy cập và các ứng dụng hoặc tích hợp được cài vào repository hay tổ chức.

Tài khoản máy và tích hợp thường được tạo để tự động hóa công việc lặp lại như đồng bộ mã, cập nhật dependency, kiểm tra chất lượng, tạo release hoặc triển khai. Chúng có thể hoạt động liên tục và được cấp quyền truy cập rộng. Nếu danh tính hoặc khóa của chúng bị lộ, kẻ tấn công có thể sử dụng quyền hợp lệ để đọc mã, sửa workflow, tạo commit, ghi tag hoặc thay đổi cấu hình repository. Một ứng dụng bên thứ ba bị xâm nhập cũng có thể tác động đến nhiều repository nếu được cài đặt ở phạm vi tổ chức.

Mục tiêu của bài học là thiết kế quyền truy cập cho các danh tính phi con người theo nguyên tắc đặc quyền tối thiểu, giới hạn phạm vi cài đặt, quản lý vòng đời credential và duy trì bằng chứng kiểm toán. Mỗi tài khoản máy, khóa và tích hợp cần có chủ sở hữu, mục đích, phạm vi quyền, thời hạn và quy trình thu hồi rõ ràng.

## 1. Phân biệt các loại danh tính và cơ chế truy cập

Không phải mọi kết nối tự động đều cần một tài khoản người dùng riêng. Nên chọn cơ chế phù hợp với tác vụ và khả năng kiểm soát của nền tảng.

| Loại danh tính hoặc credential | Cách hoạt động | Trường hợp sử dụng phù hợp | Điểm cần kiểm soát |
|---|---|---|---|
| Tài khoản máy (machine user/bot user) | Tài khoản người dùng chuyên dụng được dùng cho tự động hóa | Công cụ cũ chỉ hỗ trợ đăng nhập người dùng hoặc quy trình cần danh tính repository riêng | Quyền thành viên, MFA, chủ sở hữu, phiên đăng nhập, token và hoạt động tương tác |
| Personal access token (PAT) | Token đại diện cho tài khoản người dùng | Tích hợp đơn giản hoặc tác vụ thủ công có phạm vi giới hạn khi không có cơ chế tốt hơn | Người sở hữu, scope, repository được phép, thời hạn, nơi lưu và thu hồi |
| Deploy key hoặc SSH key | Cặp khóa dùng để xác thực truy cập repository qua SSH | Máy build hoặc hệ thống cần đọc một repository cụ thể | Phạm vi repository, quyền đọc/ghi, private key, host key và quy trình xoay vòng |
| Ứng dụng tích hợp (GitHub App hoặc ứng dụng tương đương) | Danh tính ứng dụng được cài vào tổ chức hoặc repository; cấp token theo quyền cài đặt | Tự động hóa cần quyền rõ ràng, token ngắn hạn và danh tính tách khỏi người dùng | Quyền ứng dụng, phạm vi cài đặt, private key hoặc cơ chế xác thực ứng dụng, token cài đặt và webhook |
| OAuth app hoặc ứng dụng bên thứ ba | Người dùng hoặc quản trị viên ủy quyền cho ứng dụng truy cập tài nguyên | Dịch vụ cần truy cập thay mặt người dùng hoặc tích hợp theo mô hình OAuth | Scope, người cấp quyền, token refresh, chính sách tổ chức và khả năng thu hồi |
| Workload identity/OIDC | Job chứng minh danh tính với nhà cung cấp đích để nhận credential ngắn hạn | CI/CD truy cập cloud, registry hoặc secret manager | Trust policy, issuer, audience, subject, repository, ref, workflow và môi trường |
| Webhook secret | Bí mật dùng xác minh rằng sự kiện webhook đến từ nguồn hợp lệ | Tích hợp nhận sự kiện repository | Chữ ký payload, lưu trữ secret, xoay vòng và chống phát lại theo khả năng nền tảng |

Tài khoản máy là một danh tính có thể được cấp quyền như người dùng. Ứng dụng tích hợp có danh tính và quyền riêng, thường có thể được giới hạn ở cấp repository và cấp token theo thời hạn ngắn. PAT là credential gắn với tài khoản người dùng; nếu người dùng rời tổ chức hoặc thay đổi vai trò, token có thể trở thành một điểm truy cập khó nhận diện nếu không có kiểm kê.

Khi nền tảng hỗ trợ danh tính ứng dụng hoặc workload identity, hãy ưu tiên cơ chế cho phép cấp quyền theo tác vụ, phạm vi tài nguyên và thời hạn. Chỉ duy trì tài khoản máy hoặc token dài hạn khi có yêu cầu tương thích được ghi nhận và có biện pháp bù trừ.

## 2. Xây dựng nguyên tắc quản lý danh tính phi con người

Mọi danh tính tự động có thể truy cập kho mã cần tuân theo các nguyên tắc sau:

1. **Một danh tính cho một mục đích rõ ràng.** Tránh dùng chung một bot hoặc token cho nhiều quy trình không liên quan. Danh tính riêng giúp xác định hành động và thu hồi quyền mà không làm gián đoạn hệ thống khác.
2. **Chỉ cấp quyền cần thiết.** Một bot cập nhật tài liệu không cần quyền quản trị repository; một công cụ quét mã thường chỉ cần quyền đọc source và ghi kết quả vào nơi được chỉ định.
3. **Giới hạn phạm vi tài nguyên.** Cài ứng dụng hoặc cấp token cho repository cụ thể khi tác vụ không cần toàn tổ chức.
4. **Giới hạn thời gian.** Ưu tiên token ngắn hạn và tự động cấp theo phiên. Credential dài hạn cần có ngày hết hạn, lịch xoay vòng và chủ sở hữu.
5. **Không dùng danh tính cá nhân làm hạ tầng tự động lâu dài.** PAT của nhân viên có thể mất hiệu lực khi nhân viên đổi vai trò hoặc rời tổ chức; hoạt động cũng khó phân biệt giữa người và máy.
6. **Bảo vệ credential như secret.** Không đưa private key, PAT, app private key hoặc webhook secret vào source, log, artifact hay biến môi trường không cần thiết.
7. **Ghi nhận và giám sát.** Mỗi danh tính cần xuất hiện trong kiểm kê, audit log và quy trình rà soát quyền.
8. **Có khả năng thu hồi độc lập.** Tổ chức phải biết nơi thu hồi token, key, app installation hoặc OAuth grant khi tác vụ kết thúc hay có sự cố.

Nguyên tắc "một danh tính cho một mục đích" không nhất thiết có nghĩa tạo một tài khoản mới cho từng lệnh. Mục tiêu là tạo ranh giới quyền có thể quản lý. Có thể dùng cùng một ứng dụng cho một nhóm repository nếu quyền và phạm vi cài đặt phù hợp, nhưng không nên dùng một credential duy nhất cho các quy trình có mức tin cậy khác nhau như kiểm tra pull request và triển khai production.

## 3. Kiểm kê tài khoản máy và chủ sở hữu

Tài khoản máy thường tồn tại lâu hơn người tạo ra nó. Nếu không có kiểm kê, tổ chức khó biết tài khoản nào còn cần thiết, token nào đang hoạt động hoặc hệ thống nào sẽ bị ảnh hưởng khi thu hồi.

Mỗi tài khoản máy nên có hồ sơ gồm:

| Trường | Nội dung cần ghi |
|---|---|
| Tên và định danh | Tên tài khoản, ID nền tảng, email hoặc principal |
| Mục đích | Tác vụ tự động cụ thể và lý do cần danh tính riêng |
| Chủ sở hữu nghiệp vụ | Nhóm chịu trách nhiệm về quy trình tự động |
| Chủ sở hữu kỹ thuật | Người hoặc nhóm quản lý cấu hình, credential và vận hành |
| Repository/phạm vi | Repository, tổ chức, nhóm hoặc môi trường được phép truy cập |
| Quyền hiệu lực | Đọc, ghi, tạo pull request, quản lý workflow, publish hoặc deploy |
| Credential | PAT, SSH key, app credential hoặc cơ chế xác thực liên quan |
| Thời hạn | Ngày tạo, ngày hết hạn, lần xoay vòng gần nhất và ngày rà soát |
| Phụ thuộc | Pipeline, scheduler, integration hoặc dịch vụ đang sử dụng |
| Audit | Nguồn log, danh tính sự kiện và cảnh báo liên quan |
| Trạng thái | Đang hoạt động, tạm khóa, chờ thay thế hoặc đã thu hồi |

Không nên dùng trường "owner" chỉ để ghi tên người tạo tài khoản. Chủ sở hữu cần là nhóm có trách nhiệm duy trì tác vụ và xử lý sự cố. Nếu người phụ trách nghỉ việc hoặc chuyển nhóm, quyền sở hữu phải được chuyển giao.

Cần rà soát tài khoản máy định kỳ và khi có thay đổi như repository được lưu trữ, pipeline được thay thế, nhóm vận hành thay đổi hoặc ứng dụng ngừng sử dụng. Tài khoản không có chủ sở hữu, không có hoạt động hợp lệ hoặc không còn lý do nghiệp vụ nên được vô hiệu hóa sau khi xác minh phụ thuộc.

## 4. Giới hạn quyền của tài khoản máy

Quyền tài khoản máy nên được mô tả theo hành động thực tế, không chỉ theo nhãn vai trò. Một tài khoản có quyền "write" có thể sửa mã, tạo nhánh hoặc thay đổi workflow tùy nền tảng. Một tài khoản có quyền quản trị có thể thay đổi thành viên, bảo vệ nhánh hoặc cài ứng dụng, do đó tác động lớn hơn nhiều so với việc chỉ cập nhật một file.

Bảng gợi ý:

| Tác vụ tự động | Quyền tối thiểu thường cần | Quyền cần tránh nếu không có lý do |
|---|---|---|
| Đọc source để quét bảo mật | Contents read | Contents write, administration |
| Mở pull request cập nhật dependency | Contents read/write theo phạm vi cần, pull request write | Administration, secrets write, environments write |
| Ghi kết quả kiểm tra | Checks hoặc status write; quyền đọc source | Contents write nếu không cần sửa mã |
| Tạo release hoặc tag | Contents hoặc release write theo nền tảng | Quản trị repository, quyền thành viên |
| Đồng bộ mirror | Contents read ở nguồn, contents write ở đích | Quyền tổ chức rộng hơn các repository cần đồng bộ |
| Triển khai artifact | Quyền truy cập môi trường đích hoặc registry được chỉ định | Quyền quản trị source repository hoặc quyền publish toàn tổ chức |
| Quản lý webhook | Quyền quản lý webhook nếu tác vụ thực sự cần | Administration toàn repository hoặc organization |

Cần tách quyền theo từng giai đoạn:

- Job kiểm tra pull request chỉ có quyền đọc và ghi kết quả kiểm tra cần thiết.
- Job build có quyền lấy source và dependency nhưng không có quyền publish production.
- Job publish có quyền ghi đúng repository hoặc package được chỉ định.
- Job deploy dùng danh tính riêng cho môi trường đích và chỉ nhận quyền sau khi policy được đáp ứng.
- Job quản trị tích hợp cần approval và audit riêng, không dùng credential của job build thông thường.

Nếu nền tảng cung cấp permission theo từng nhóm API hoặc tài nguyên, hãy chọn đúng các permission cần thiết. Không cấp toàn bộ scope chỉ để giải quyết lỗi xác thực tạm thời. Khi một công cụ báo thiếu quyền, cần xác định API nào thất bại và thêm quyền hẹp nhất có thể.

## 5. Quản lý PAT và token truy cập

PAT thuận tiện nhưng dễ trở thành credential dài hạn, gắn với người dùng và có phạm vi rộng. Cần kiểm soát cả việc tạo, lưu trữ, sử dụng và thu hồi.

### 5.1 Chọn loại token phù hợp

Ưu tiên token có phạm vi hẹp, thời hạn ngắn và quyền được giới hạn theo repository. Nếu nền tảng hỗ trợ fine-grained PAT, hãy chọn repository cụ thể và permission cụ thể thay vì token có scope rộng trên toàn tài khoản. Token cổ điển hoặc token không giới hạn repository chỉ nên được sử dụng khi có yêu cầu tương thích rõ ràng và được phê duyệt.

Không dùng PAT cá nhân của nhân viên làm credential mặc định cho pipeline production. Nếu buộc phải dùng, cần ghi nhận chủ sở hữu, cơ chế thay thế khi nhân viên rời tổ chức, thời hạn, quyền và quy trình thu hồi.

### 5.2 Lưu và truyền token an toàn

- Lưu token trong secret manager hoặc kho secret của nền tảng CI/CD.
- Chỉ cấp secret cho job và môi trường cần sử dụng.
- Không đặt token trong URL remote, command line có thể xuất hiện trong process listing hoặc log.
- Tránh bật shell tracing hoặc debug output có thể in biến môi trường.
- Không ghi token vào file cấu hình trong workspace nếu file có thể được đóng gói hoặc cache.
- Không chuyển token qua output giữa các job nếu có thể cấp danh tính riêng tại job đích.
- Hạn chế quyền mạng ra ngoài của job để giảm nguy cơ exfiltration.
- Xử lý lỗi log và crash dump như nguồn có thể làm lộ credential.

Việc che chuỗi token trong log không phải biện pháp bảo vệ đầy đủ. Mã độc có thể mã hóa token, chia nhỏ dữ liệu hoặc gửi qua một endpoint khác. Cách phòng ngừa chính là không cấp token cho mã không tin cậy và giảm quyền, thời hạn, phạm vi của token.

### 5.3 Xoay vòng và thu hồi

Token cần có ngày hết hạn phù hợp với mục đích. Khi xoay vòng, nên tạo token mới, cập nhật secret manager, kiểm tra tác vụ sử dụng token mới và sau đó thu hồi token cũ. Với token bị nghi lộ, cần thu hồi ngay theo quy trình ứng phó; không chờ lịch xoay vòng.

Sau khi thu hồi, kiểm tra các job thất bại, integration còn tham chiếu credential cũ và audit log để xác định hành động bất thường. Không tạo token thay thế có quyền rộng hơn chỉ để khôi phục pipeline nhanh chóng.

## 6. Quản lý SSH key và deploy key

SSH key thường được dùng cho clone, fetch, push hoặc đồng bộ repository. Cần phân biệt private key, public key và host key:

- **Private key** là bí mật dùng để chứng minh danh tính. Nó phải được lưu trong secret manager hoặc thiết bị bảo vệ khóa phù hợp, giới hạn quyền đọc và không được commit vào repository.
- **Public key** được đăng ký với nền tảng để xác định quyền của khóa. Công khai public key không làm lộ private key, nhưng cần kiểm kê nơi khóa được đăng ký.
- **Host key** xác minh máy chủ SSH mà client đang kết nối. Không nên tắt kiểm tra host key hoặc tự động tin mọi fingerprint nhận được từ kết nối không xác minh.

Deploy key thường gắn với một repository. Nếu tác vụ chỉ cần clone, hãy dùng quyền read-only. Quyền write chỉ nên được cấp khi máy thực sự cần push và có kiểm soát bổ sung. Nếu cùng một hệ thống cần truy cập nhiều repository, cân nhắc ứng dụng tích hợp có quyền theo repository thay vì tái sử dụng một private key rộng.

Các biện pháp cần áp dụng:

1. Tạo key riêng cho từng tác vụ hoặc nhóm tài nguyên có cùng mức tin cậy.
2. Dùng thuật toán và độ dài khóa được nền tảng, chính sách tổ chức chấp nhận.
3. Đặt passphrase hoặc dùng cơ chế quản lý khóa phù hợp khi có thể; với job tự động, bảo vệ key bằng secret manager và giới hạn job truy cập.
4. Ghim và xác minh host key của máy chủ; cập nhật fingerprint theo quy trình tin cậy.
5. Theo dõi ngày tạo, nơi đăng ký, quyền và lần sử dụng gần nhất.
6. Xoay vòng hoặc thu hồi key khi người sở hữu, runner, repository hoặc mục đích thay đổi.
7. Kiểm tra các bản sao private key trong backup, workspace, cache và log.

Không nên dùng một SSH key cho nhiều repository nếu nền tảng hỗ trợ deploy key riêng hoặc ứng dụng có quyền giới hạn. Nếu một key bị lộ, phạm vi ảnh hưởng của khóa dùng chung sẽ lớn hơn và việc thu hồi có thể gây gián đoạn nhiều pipeline.

## 7. Cài đặt và quản lý ứng dụng tích hợp vào kho mã

Ứng dụng được cài đặt vào tổ chức hoặc repository có thể đọc nội dung, nhận sự kiện, ghi trạng thái, tạo pull request hoặc thay đổi tài nguyên tùy quyền được cấp. Cài một ứng dụng đồng nghĩa với việc cho một danh tính bên ngoài hoặc nội bộ truy cập tài nguyên theo permission và phạm vi cài đặt.

Trước khi cài, cần trả lời:

- Ứng dụng do nhà cung cấp nào phát triển và ai chịu trách nhiệm hỗ trợ?
- Mục đích nghiệp vụ và tác vụ cụ thể là gì?
- Ứng dụng cần những quyền API nào, trên dữ liệu nào?
- Có thể cài ở một số repository thay vì toàn tổ chức không?
- Ứng dụng có lưu source, metadata, log hoặc secret ở hệ thống bên ngoài không?
- Token được cấp theo thời hạn nào và có thể thu hồi bằng cách nào?
- Ứng dụng nhận webhook nào và xác minh chữ ký ra sao?
- Có audit log cho việc cài đặt, thay đổi quyền, truy cập và gỡ cài đặt không?
- Ai là chủ sở hữu và ai phê duyệt việc cài đặt?

### 7.1 Phạm vi cài đặt

Ưu tiên cài ở repository cần thiết. Nếu ứng dụng cần quyền tổ chức hoặc toàn bộ repository, phải có lý do và người phê duyệt. Không chọn "all repositories" chỉ vì thao tác cấu hình thuận tiện.

Với ứng dụng quản lý nhiều repository, hãy phân nhóm theo mức độ nhạy cảm. Repository chứa workflow phát hành, khóa ký, mã nguồn quan trọng hoặc triển khai production cần được xem xét riêng. Một ứng dụng có quyền đọc source trên toàn tổ chức có thể làm tăng rủi ro lộ sở hữu trí tuệ; quyền ghi workflow hoặc quản trị có thể tạo đường phát hành trái phép.

### 7.2 Đánh giá permission

Phân biệt quyền đọc và quyền ghi. Quyền đọc nội dung có thể làm lộ mã nguồn; quyền ghi nội dung hoặc workflow có thể thay đổi logic build. Quyền quản lý webhook, secrets, environments, members hoặc branch protection có thể tác động đến kiểm soát bảo mật.

Chỉ cấp permission cần cho chức năng đã xác nhận. Nếu một ứng dụng yêu cầu quyền quản trị rộng nhưng tác vụ chỉ cần đọc source và tạo check run, cần xem xét lựa chọn khác hoặc yêu cầu nhà cung cấp giải thích vì sao cần quyền đó.

### 7.3 Quản lý cài đặt và thay đổi quyền

Cài đặt mới, mở rộng repository được truy cập hoặc tăng permission phải được review và phê duyệt. Khi ứng dụng yêu cầu quyền mới sau một bản cập nhật, hãy đánh giá thay đổi như một yêu cầu quyền mới, không tự động chấp thuận.

Cần lưu trạng thái cài đặt, danh sách repository, permission, người phê duyệt, ngày xem xét và phiên bản điều khoản hoặc tài liệu bảo mật có liên quan. Khi gỡ ứng dụng, xác minh token và webhook liên quan đã bị vô hiệu hóa, quyền truy cập bên ngoài đã bị thu hồi và dữ liệu lưu ở nhà cung cấp được xử lý theo chính sách.

## 8. Bảo vệ credential của ứng dụng và token cài đặt

Một ứng dụng tích hợp có thể sử dụng private key hoặc cơ chế xác thực ứng dụng để tạo token cài đặt. Private key ứng dụng thường có giá trị cao vì có thể cho phép ứng dụng tạo token theo quyền của các installation được cấp.

Các biện pháp:

- Lưu private key trong secret manager hoặc KMS/HSM phù hợp; giới hạn người và workload có thể sử dụng.
- Không nhúng private key vào source, image runner hoặc file cấu hình được commit.
- Tách khóa theo môi trường hoặc ứng dụng khi mức độ tin cậy khác nhau.
- Ưu tiên tạo installation token ngắn hạn ngay trước tác vụ và không lưu token lâu hơn cần thiết.
- Giới hạn token theo repository và permission nếu nền tảng hỗ trợ.
- Tránh truyền token qua job không liên quan hoặc lưu trong artifact/cache.
- Ghi log metadata cần thiết như app ID, installation ID, repository và thời điểm; không ghi token hoặc private key.
- Xoay vòng private key theo chính sách và khi có dấu hiệu lộ; kiểm tra các runner hoặc dịch vụ đang sử dụng khóa cũ.

Token ngắn hạn giảm cửa sổ sử dụng nếu bị lộ nhưng không làm cho quyền quá rộng trở nên an toàn. Nếu một token chỉ tồn tại trong thời gian ngắn nhưng có thể ghi workflow hoặc truy cập nhiều repository, nó vẫn có thể gây thiệt hại lớn trong khoảng thời gian đó.

## 9. Bảo vệ webhook và sự kiện từ repository

Webhook giúp nền tảng gửi sự kiện đến dịch vụ tích hợp khi có push, pull request, release hoặc thay đổi khác. Endpoint nhận webhook là một ranh giới tin cậy: dịch vụ không được thực thi hành động chỉ vì nhận một HTTP request có cấu trúc giống sự kiện repository.

Các kiểm soát cần có:

1. Xác minh chữ ký hoặc cơ chế xác thực payload theo tài liệu nền tảng, dùng secret được lưu an toàn.
2. So sánh chữ ký theo cách chống timing attack nếu tự triển khai xác minh mật mã.
3. Giới hạn loại sự kiện và repository được chấp nhận; bỏ qua event không liên quan.
4. Kiểm tra delivery ID hoặc cơ chế chống phát lại nếu nền tảng cung cấp.
5. Xử lý payload như dữ liệu đầu vào không tin cậy; xác thực kiểu, kích thước, trường và giá trị trước khi sử dụng.
6. Không thực thi trực tiếp lệnh, đường dẫn hoặc tên branch lấy từ payload nếu chưa kiểm tra và mã hóa phù hợp.
7. Đặt rate limit, giới hạn kích thước request và theo dõi lỗi xác minh.
8. Xoay webhook secret khi có dấu hiệu lộ và cập nhật đầu nhận theo quy trình có kiểm soát.

Một webhook có chữ ký hợp lệ chỉ chứng minh payload được tạo bởi bên nắm secret theo cơ chế ký đó; nó không chứng minh nội dung sự kiện an toàn để thực thi. Ví dụ, pull request hợp lệ vẫn có thể chứa mã độc. Dịch vụ nhận webhook cần xác minh nguồn và xử lý mã nguồn theo chính sách tin cậy của pipeline.

## 10. Kiểm soát tích hợp bên thứ ba và chuỗi phụ thuộc

Ứng dụng cài vào repository có thể phụ thuộc vào dịch vụ, thư viện, action hoặc hệ thống xử lý dữ liệu khác. Việc đánh giá cần bao quát cả nhà cung cấp và cách tích hợp được cấu hình.

Trước khi chấp thuận, hãy xem xét:

- Nguồn gốc, danh tính nhà cung cấp và lịch sử bảo mật có thể xác minh.
- Quyền truy cập source, metadata, issue, pull request, secret hoặc môi trường.
- Dữ liệu được lưu, vị trí xử lý, thời hạn lưu và khả năng xóa.
- Cơ chế xác thực, mã hóa khi truyền và bảo vệ credential.
- Quy trình thông báo sự cố và thu hồi quyền.
- Các nhà thầu hoặc dịch vụ phụ thuộc có thể tiếp cận dữ liệu.
- Cơ chế cập nhật ứng dụng và cách tổ chức được thông báo khi permission thay đổi.
- Khả năng xuất log và bằng chứng cho kiểm toán.

Không nên mặc định ứng dụng phổ biến hoặc có nhiều lượt cài đặt là an toàn cho mọi repository. Cần đánh giá quyền thực tế, dữ liệu được chia sẻ và hậu quả nếu tài khoản nhà cung cấp bị xâm nhập. Nếu ứng dụng không còn được sử dụng, hãy gỡ cài đặt và thu hồi các credential liên quan thay vì để quyền tồn tại vô thời hạn.

Với action hoặc workflow tái sử dụng chạy trong pipeline, cần kiểm soát riêng nguồn, phiên bản, quyền của job và nội dung được thực thi. Việc cài một ứng dụng repository và việc tham chiếu một action trong workflow là hai cơ chế khác nhau, nhưng cả hai đều có thể mở rộng bề mặt tấn công.

## 11. Giám sát và kiểm toán hoạt động của danh tính máy

Audit log giúp xác định danh tính nào đã đọc, sửa hoặc cấu hình repository. Với tài khoản máy và ứng dụng, log nên cho phép liên kết sự kiện với mục đích và chủ sở hữu.

Các sự kiện nên theo dõi:

- Tạo, xóa, đổi tên, khóa hoặc mở khóa tài khoản máy.
- Tạo, thay đổi scope, sử dụng, hết hạn và thu hồi PAT.
- Thêm, sửa hoặc xóa SSH key và deploy key.
- Cài, gỡ, chuyển phạm vi repository hoặc thay đổi permission của ứng dụng.
- Cấp và thu hồi token cài đặt hoặc OAuth grant khi nền tảng ghi nhận.
- Thay đổi webhook, secret, endpoint và loại sự kiện được gửi.
- Hoạt động ghi mã, sửa workflow, tạo tag/release và thay đổi branch protection.
- Đăng nhập, xác thực thất bại hoặc hoạt động từ vị trí, thời điểm bất thường nếu nền tảng cung cấp dữ liệu phù hợp.

Nên tập trung log ở nơi danh tính máy và người vận hành repository không thể tùy ý sửa hoặc xóa. Log cần có thời gian đồng bộ, quyền truy cập hạn chế và thời hạn lưu phù hợp. Không ghi giá trị token, private key hoặc webhook secret vào audit; chỉ ghi định danh, sự kiện và metadata đủ để điều tra.

Cảnh báo nên dựa trên hành vi có ý nghĩa, chẳng hạn bot chỉ đọc source nhưng đột ngột ghi workflow, ứng dụng được cài vào toàn bộ repository, PAT được tạo với quyền quản trị, deploy key được chuyển từ read-only sang write hoặc webhook endpoint thay đổi ngoài lịch bảo trì.

## 12. Quy trình cấp, thay đổi và thu hồi quyền

Một quy trình chuẩn giúp ngăn credential cũ và tích hợp không còn cần thiết tiếp tục tồn tại.

### Cấp mới

1. Nhóm yêu cầu nêu tác vụ tự động, repository cần truy cập và lý do cần danh tính riêng.
2. Chủ sở hữu repository hoặc tổ chức đánh giá quyền tối thiểu và phạm vi cài đặt.
3. Security hoặc vai trò được ủy quyền rà soát rủi ro đối với quyền nhạy cảm như ghi workflow, quản lý secrets, members hoặc deploy.
4. Tạo danh tính và credential trong hệ thống được phê duyệt.
5. Lưu credential vào secret manager và cấp cho đúng job hoặc dịch vụ.
6. Kiểm thử quyền: thao tác cần thiết thành công, thao tác ngoài phạm vi bị từ chối.
7. Ghi hồ sơ chủ sở hữu, thời hạn, phụ thuộc và bằng chứng phê duyệt.

### Thay đổi quyền

Mọi yêu cầu mở rộng repository hoặc permission cần được đánh giá như một thay đổi truy cập mới. Cần xác định tác vụ nào yêu cầu quyền bổ sung, có thể dùng quyền hẹp hơn không và ảnh hưởng tới các repository đang cài ứng dụng. Sau thay đổi, kiểm tra audit và thử lại cả thao tác được phép lẫn thao tác phải bị từ chối.

### Thu hồi

Thu hồi khi tác vụ kết thúc, credential hết hạn, chủ sở hữu không còn trách nhiệm, ứng dụng bị thay thế hoặc có dấu hiệu xâm nhập. Trình tự tham khảo:

1. Xác định tất cả repository, job, runner và dịch vụ đang sử dụng danh tính.
2. Tạm dừng hoặc chuyển tác vụ sang danh tính thay thế nếu cần duy trì dịch vụ.
3. Thu hồi PAT, SSH key, app key, installation, OAuth grant hoặc webhook secret tương ứng.
4. Kiểm tra các bản sao credential trong secret manager, workspace, cache và backup.
5. Rà soát log trước và sau thời điểm thu hồi để tìm hoạt động bất thường.
6. Xác nhận các API hoặc thao tác từng được cấp quyền nay bị từ chối.
7. Cập nhật kiểm kê, phụ thuộc và chủ sở hữu.

Khi nghi credential bị lộ, ưu tiên thu hồi hoặc giới hạn quyền theo quy trình ứng phó. Bảo toàn audit và bằng chứng liên quan trước khi xóa runner hoặc workspace nếu việc đó không làm kéo dài nguy cơ. Sau khi xử lý, tạo credential mới với phạm vi tối thiểu và kiểm tra nguyên nhân làm lộ credential.

## 13. Ví dụ: thay PAT cá nhân bằng ứng dụng repository có quyền hẹp

Một công cụ cập nhật dependency đang sử dụng PAT của một nhân viên để đọc và ghi vào nhiều repository. Nhân viên đó đổi nhóm, nhưng token vẫn tồn tại trong secret manager. Công cụ cần mở pull request cập nhật manifest và lockfile, không cần quyền quản trị repository hoặc triển khai production.

Cách đánh giá và cải thiện:

**Hiện trạng cần xác minh**

- PAT thuộc về tài khoản cá nhân và có thể truy cập nhiều repository.
- Token được cấp cho job cập nhật dependency.
- Không có chủ sở hữu rõ ràng cho credential ngoài người tạo.
- Không có bằng chứng gần đây về phạm vi quyền thực tế hoặc lần sử dụng.
- Job chỉ cần đọc source và tạo pull request, nhưng quyền token rộng hơn tác vụ.

**Thiết kế quyền mới**

- Dùng ứng dụng tích hợp có danh tính riêng cho công cụ cập nhật.
- Cài ứng dụng chỉ vào các repository được quản lý.
- Cấp quyền đọc nội dung và quyền tạo pull request theo yêu cầu nền tảng.
- Không cấp quyền quản trị, secrets, environments hoặc publish package.
- Dùng installation token ngắn hạn cho mỗi lần chạy.
- Chỉ cấp token cho job cập nhật trên runner phù hợp.
- Ghi audit về repository, app identity và pull request được tạo.

**Chuyển đổi**

1. Tạo ứng dụng và đăng ký permission tối thiểu.
2. Cài vào một repository thử nghiệm.
3. Chạy job và xác minh nó đọc được source, mở được pull request.
4. Thử thao tác ghi workflow, quản lý secrets hoặc publish để xác nhận bị từ chối.
5. Mở rộng cài đặt theo từng nhóm repository sau khi kiểm tra.
6. Thu hồi PAT cũ và xác minh không còn job nào phụ thuộc.
7. Cập nhật kiểm kê, chủ sở hữu và quy trình rà soát.

Kết quả mong muốn là tác vụ tự động có danh tính riêng, phạm vi repository giới hạn, token ngắn hạn và quyền phù hợp với chức năng. Việc thay đổi không làm cho mã cập nhật dependency trở nên đáng tin tự động; pull request do bot tạo vẫn cần được kiểm tra, chạy test và áp dụng security gate như thay đổi khác.

## 14. Kiểm tra định kỳ và chỉ số quản lý

Quyền truy cập của danh tính máy thay đổi theo thời gian. Cần rà soát theo lịch và theo sự kiện, đặc biệt khi tổ chức thêm repository, thay nền tảng CI/CD hoặc thay nhà cung cấp tích hợp.

Một số chỉ số có thể theo dõi:

- Tỷ lệ tài khoản máy và ứng dụng có chủ sở hữu được xác nhận.
- Số PAT dài hạn, token không hết hạn hoặc token có quyền rộng.
- Số SSH key không rõ chủ sở hữu hoặc không có ngày rà soát.
- Tỷ lệ ứng dụng chỉ được cài ở repository cần thiết.
- Số tích hợp có permission quản trị hoặc quyền ghi workflow.
- Tỷ lệ credential được lưu trong secret manager và có quy trình xoay vòng.
- Số danh tính không hoạt động hoặc quá hạn nhưng vẫn còn quyền.
- Thời gian từ khi phát hiện credential bị lộ đến khi thu hồi.
- Tỷ lệ danh tính máy có audit log đủ để xác định chủ sở hữu và mục đích.

Chỉ số phải được diễn giải cùng bối cảnh. Ví dụ, số lượng PAT giảm không có nghĩa quyền truy cập đã an toàn nếu thay bằng một ứng dụng có quyền toàn tổ chức. Tỷ lệ ứng dụng có chủ sở hữu cao cũng không chứng minh permission tối thiểu. Cần kiểm tra mẫu cấu hình và thử nghiệm quyền hiệu lực.

Lịch rà soát nên dựa trên mức độ rủi ro: danh tính có quyền ghi workflow, quản trị, ký hoặc deploy cần được xem xét thường xuyên hơn danh tính chỉ đọc một repository. Ngoài lịch định kỳ, cần rà soát ngay khi có sự cố, thay đổi nhà cung cấp, thay đổi quyền hoặc chấm dứt tác vụ.

## 15. Những sai lầm thường gặp

- **Dùng PAT cá nhân cho tự động hóa lâu dài:** tạo phụ thuộc vào tài khoản nhân viên và khó quản lý vòng đời.
- **Dùng chung một bot cho mọi pipeline:** làm mờ trách nhiệm và tăng phạm vi ảnh hưởng khi credential bị lộ.
- **Cấp quyền toàn tổ chức cho ứng dụng:** cho phép truy cập nhiều repository hơn tác vụ cần.
- **Cấp quyền write vì công cụ báo thiếu quyền:** không xác định API và permission tối thiểu trước khi mở rộng.
- **Không đặt thời hạn cho token:** credential tồn tại lâu hơn nhu cầu và khó nhận diện khi bị bỏ quên.
- **Dùng một SSH key cho nhiều repository:** tăng tác động và độ phức tạp thu hồi.
- **Tắt xác minh host key:** làm suy yếu khả năng xác nhận máy chủ SSH đang kết nối.
- **Tin webhook chỉ vì payload có định dạng hợp lệ:** cho phép request giả mạo kích hoạt hành động.
- **Không xem xét lại permission sau khi ứng dụng cập nhật:** quyền mới có thể mở rộng phạm vi truy cập ngoài dự kiến.
- **Không thu hồi quyền khi ngừng sử dụng:** để lại tài khoản, token, key và integration không còn chủ sở hữu.
- **Chỉ kiểm tra quyền trên giao diện:** không xác minh quyền hiệu lực qua API hoặc hành động thực tế.
- **Cho rằng token ngắn hạn tự động an toàn:** bỏ qua phạm vi quyền mà token có thể sử dụng trong thời gian còn hiệu lực.

## 16. Tiêu chí hoàn thành một vòng bảo vệ tài khoản máy và tích hợp

Một danh tính máy hoặc tích hợp có thể được xem là quản lý đầy đủ khi:

1. Có mục đích, chủ sở hữu nghiệp vụ và chủ sở hữu kỹ thuật rõ ràng.
2. Loại danh tính được chọn phù hợp với tác vụ và nền tảng.
3. Phạm vi repository, permission và môi trường được giới hạn.
4. Credential được lưu trữ an toàn, có thời hạn và quy trình xoay vòng/thu hồi.
5. Tác vụ tự động không nhận quyền vượt nhu cầu.
6. Webhook hoặc sự kiện đầu vào được xác minh và xử lý như dữ liệu không tin cậy.
7. Hoạt động cài đặt, thay đổi quyền và sử dụng được ghi nhận, giám sát.
8. Có quy trình chuyển giao chủ sở hữu, ngừng sử dụng và ứng phó khi credential bị lộ.
9. Các quyền được kiểm tra bằng thử nghiệm cho cả hành động được phép và bị từ chối.

Nếu thiếu bằng chứng về quyền thực tế, chủ sở hữu hoặc vị trí credential, hãy ghi nhận khoảng trống và tạo công việc xác minh. Không nên xem một integration là an toàn chỉ vì nó đã hoạt động ổn định trong thời gian dài.

## 17. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ thiết kế và vận hành quyền truy cập vào kho mã:

- **GitHub Docs – About authentication to GitHub:** phân biệt các cơ chế xác thực và lựa chọn danh tính cho truy cập tự động.
- **GitHub Docs – About permissions for GitHub Apps:** mô tả quyền ứng dụng và cách quyền được áp dụng theo installation.
- **GitHub Docs – Managing deploy keys:** hướng dẫn quản lý khóa triển khai gắn với repository.
- **GitHub Docs – Managing personal access tokens:** hướng dẫn quản lý và giới hạn PAT.
- **OWASP Secrets Management Cheat Sheet:** nguyên tắc lưu trữ, cấp phát, xoay vòng và thu hồi secret.
- **NIST SP 800-53 Rev. 5:** các kiểm soát về quản lý tài khoản, xác thực, phân quyền, audit và giám sát.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** thực hành bảo vệ môi trường và quy trình phát triển phần mềm.

Tài liệu tham chiếu cung cấp nguyên tắc và cách cấu hình theo nền tảng. Khi triển khai, cần kiểm tra tài liệu hiện hành của nhà cung cấp, permission thực tế và audit trong tổ chức. Mục tiêu cuối cùng là bảo đảm mỗi danh tính tự động chỉ có quyền cần thiết, trên đúng repository và trong đúng khoảng thời gian, đồng thời mọi hành động đều có thể truy vết.
