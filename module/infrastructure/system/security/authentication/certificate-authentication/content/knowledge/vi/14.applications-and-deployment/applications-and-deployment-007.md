# Chứng chỉ SSH, principal và khác biệt với chứng chỉ X.509

SSH thường xác thực máy chủ bằng host key và xác thực người dùng bằng public key. Khi số lượng máy chủ, người dùng và workload tăng lên, việc phân phối từng public key đến từng máy khách hoặc từng tài khoản có thể trở nên khó quản lý. Chứng chỉ SSH giải quyết bài toán phân phối niềm tin bằng cách cho phép một Certificate Authority (CA) ký chứng nhận cho public key, kèm theo danh tính, principal, thời hạn và các giới hạn sử dụng.

Chứng chỉ SSH có thể được dùng cho hai hướng xác thực:

- **User certificate:** chứng nhận public key của người dùng hoặc workload để máy chủ SSH xác minh khi đăng nhập.
- **Host certificate:** chứng nhận host key của máy chủ để máy khách SSH xác minh danh tính máy chủ.

Trong hệ sinh thái OpenSSH, chứng chỉ SSH có định dạng và quy tắc riêng. Nó không phải chứng chỉ X.509, không dùng cấu trúc ASN.1/DER của X.509 và không tự động tham gia vào PKI TLS. Hai loại chứng chỉ cùng dựa trên chữ ký số và khóa công khai, nhưng có mô hình tin cậy, trường dữ liệu, cách chọn principal, cơ chế thu hồi và nơi sử dụng khác nhau.

Bài học này trình bày cách CA SSH ký chứng chỉ, ý nghĩa của principal, cách xác thực user/host, quản lý thời hạn và thu hồi, cùng những khác biệt quan trọng so với X.509. Nội dung tập trung vào nguyên tắc bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Vì sao SSH cần chứng chỉ?

Trong xác thực public key truyền thống, máy chủ thường cần biết public key nào được phép đăng nhập vào tài khoản nào. Máy khách cũng cần lưu host key của máy chủ hoặc có cơ chế xác minh host key đáng tin cậy.

Ở quy mô nhỏ, quản lý từng public key có thể thực hiện thủ công. Nhưng trong môi trường có hàng trăm máy chủ, nhiều nhóm vận hành, tài khoản tự động và workload thay đổi liên tục, việc cập nhật từng danh sách key tạo ra nhiều vấn đề:

- Một người dùng đổi hoặc mất thiết bị, public key cũ cần được gỡ khỏi nhiều máy chủ.
- Một máy chủ được tạo mới cần được nhận diện bởi nhiều máy khách.
- Danh sách key có thể bị sao chép, bỏ quên hoặc cập nhật không đồng bộ.
- Khó xác định key thuộc về ai, được cấp cho mục đích nào và còn hiệu lực đến khi nào.
- Việc thu hồi một key có thể đòi hỏi thay đổi cấu hình ở nhiều nơi.

Chứng chỉ SSH cho phép máy chủ hoặc máy khách tin một CA SSH đã được cấu hình. CA ký chứng chỉ cho public key cùng các thuộc tính cần thiết. Bên xác thực kiểm tra chữ ký CA, thời hạn, principal và chính sách cục bộ. Khi một key hoặc chứng chỉ không còn được chấp nhận, tổ chức có thể thu hồi hoặc loại bỏ niềm tin theo cơ chế quản lý tập trung.

### Public key trực tiếp và chứng chỉ SSH

| Nội dung | Public key được cài trực tiếp | Chứng chỉ SSH |
|---|---|---|
| Bằng chứng tin cậy | Public key được liệt kê trong cấu hình hoặc tài khoản | Chữ ký của CA SSH được tin cậy |
| Phân phối | Cần phân phối key đến từng nơi cần tin | Phân phối chứng chỉ và cấu hình tin CA |
| Danh tính | Thường gắn với tài khoản hoặc bản ghi ngoài | Có thể mang key ID và danh sách principal |
| Thời hạn | Thường phụ thuộc việc quản trị xóa key | Có trường thời gian bắt đầu và kết thúc |
| Thu hồi | Gỡ key khỏi các nơi đã cài | Có thể dùng danh sách thu hồi tập trung, chẳng hạn KRL |
| Quy mô | Dễ phát sinh cấu hình phân tán | Hỗ trợ quản lý tập trung hơn qua CA |

Chứng chỉ không loại bỏ nhu cầu quản lý danh tính, khóa riêng và phân quyền. Nó tạo ra một cách phân phối bằng chứng tin cậy có cấu trúc hơn.

## 2. CA SSH và mô hình tin cậy

CA SSH là một cặp khóa được dùng để ký chứng chỉ. Public key của CA được cài đặt hoặc cấu hình như một trust anchor ở phía xác minh. Private key của CA phải được bảo vệ nghiêm ngặt vì ai kiểm soát được khóa này có thể phát hành chứng chỉ được các bên tin CA chấp nhận.

Mô hình khái quát:

~~~text
             Hệ thống cấp danh tính
                       |
             Xác minh người/workload
                       |
                       v
                 SSH CA
              (private key)
                       |
              Ký public key cùng
              principal và giới hạn
                       |
                       v
                SSH certificate
                       |
          +------------+------------+
          |                         |
          v                         v
    SSH client                 SSH server
  tin host CA                 tin user CA
          |                         |
  xác minh host cert        xác minh user cert
~~~

Trong triển khai, có thể dùng một CA riêng cho user certificate và một CA khác cho host certificate. Cách tách này giới hạn phạm vi ảnh hưởng: CA dành cho người dùng không nhất thiết được phép chứng nhận danh tính máy chủ, và ngược lại.

### CA SSH không đồng nghĩa với CA X.509

Public key của SSH CA được tin cậy trực tiếp theo cấu hình SSH. Chứng chỉ SSH không mặc định có một chuỗi issuer X.509 gồm root CA và intermediate CA. Tổ chức vẫn có thể xây dựng hệ thống phân cấp quản trị CA ở bên ngoài, nhưng định dạng chứng chỉ SSH tiêu chuẩn không cung cấp mô hình path validation X.509 tương đương.

Bên xác minh cần biết CA nào được tin cho mục đích cụ thể. Chỉ cài một CA công khai mà không giới hạn principal và phạm vi sử dụng có thể mở rộng quyền tin cậy quá mức.

## 3. Cấu trúc chứng chỉ SSH

Chứng chỉ SSH của OpenSSH là một cấu trúc dữ liệu nhị phân theo định dạng SSH. Nó mang public key của chủ thể, các trường mô tả chứng chỉ và chữ ký của CA.

Các trường quan trọng gồm:

| Trường | Ý nghĩa |
|---|---|
| Nonce | Giá trị ngẫu nhiên được đưa vào cấu trúc chứng chỉ |
| Public key | Khóa công khai của người dùng hoặc máy chủ được chứng nhận |
| Serial | Số định danh chứng chỉ trong phạm vi CA |
| Type | Phân biệt user certificate và host certificate |
| Key ID | Nhãn do bên cấp phát đặt để nhận diện hoặc kiểm toán |
| Valid principals | Danh sách principal mà chứng chỉ được cấp cho |
| Valid after | Thời điểm chứng chỉ bắt đầu có hiệu lực |
| Valid before | Thời điểm chứng chỉ hết hiệu lực |
| Critical options | Các điều kiện hoặc giới hạn bắt buộc phải được hiểu |
| Extensions | Các khả năng được cấp cho chứng chỉ theo định nghĩa SSH |
| Reserved | Trường dành riêng theo định dạng |
| Signature key | Public key của CA đã ký chứng chỉ |
| Signature | Chữ ký CA trên nội dung chứng chỉ |

Chứng chỉ SSH không có các trường Subject, Issuer, Subject Alternative Name, Basic Constraints hay Extended Key Usage theo cấu trúc X.509. Một số ý tưởng có vẻ tương tự, chẳng hạn principal hoặc loại chứng chỉ, nhưng ngữ nghĩa và cách xác minh khác nhau.

### Chữ ký chứng chỉ và bằng chứng sở hữu private key

Chữ ký CA xác nhận CA đã ký nội dung chứng chỉ. Nó không chứng minh người đang kết nối hiện tại có private key tương ứng.

Trong xác thực SSH, bên được xác thực vẫn phải chứng minh quyền kiểm soát private key tương ứng với public key trong chứng chỉ thông qua chữ ký của giao thức SSH. Bên xác minh kiểm tra chứng chỉ và sau đó kiểm tra bằng chứng sở hữu key trong phiên xác thực.

Vì vậy cần phân biệt:

- **CA signature:** chứng minh chứng chỉ được ký bởi CA được tin cậy.
- **Proof of possession:** chứng minh peer đang kết nối có thể sử dụng private key tương ứng.

Nếu chỉ kiểm tra chữ ký CA mà không kiểm tra bằng chứng sở hữu key, một bên chỉ có bản sao chứng chỉ có thể bị nhầm là chủ thể hợp lệ.

## 4. User certificate và principal

User certificate dùng để xác thực một người dùng hoặc workload khi kết nối tới máy chủ SSH. Trường valid principals chứa danh sách tên principal mà chứng chỉ được cấp cho.

Principal là tên định danh được dùng trong chính sách xác thực SSH. Nó có thể tương ứng với tên tài khoản đăng nhập, tên vai trò hoặc một định danh được quản trị thông qua danh sách principal được phép.

Ví dụ, một user certificate có thể mang các principal:

~~~text
ops-alex
release-operator
~~~

Máy chủ cần áp dụng chính sách để xác định principal nào được phép đăng nhập vào tài khoản đích. Tùy cấu hình, principal có thể được đối chiếu với tên tài khoản hoặc với một danh sách principal được phép cho tài khoản đó.

### Principal không tự động là tài khoản hệ điều hành

Principal là một giá trị trong chứng chỉ. Nó không tự tạo tài khoản, không tự cấp quyền quản trị và không thay thế chính sách phân quyền của máy chủ.

| Principal trong chứng chỉ | Tài khoản đích | Quyết định |
|---|---|---|
| build-agent | build-agent | Có thể cho phép nếu các kiểm tra khác đạt |
| release-operator | deploy | Chỉ cho phép nếu chính sách ánh xạ rõ ràng |
| auditor | root | Không tự động cho phép; cần chính sách riêng |

Một principal có tên giống tài khoản đặc quyền không có nghĩa người sở hữu chứng chỉ được quyền truy cập tài khoản đó. Bên xác thực phải kiểm tra CA, principal, thời hạn, tùy chọn chứng chỉ và chính sách tài khoản.

### Key ID và principal khác nhau

Key ID là nhãn do bên phát hành đặt để hỗ trợ nhận diện, theo dõi hoặc kiểm toán chứng chỉ. Principal là giá trị được dùng trong quá trình xác thực và đối chiếu quyền đăng nhập.

Không nên dùng Key ID làm bằng chứng duy nhất để cấp quyền. Key ID có thể là tên mô tả, mã yêu cầu hoặc giá trị quản trị; nó không thay thế principal và cũng không thay thế chữ ký CA.

## 5. Host certificate và principal của máy chủ

Host certificate chứng nhận public host key của một máy chủ SSH. Máy khách tin một host CA và kiểm tra chứng chỉ máy chủ được trình bày trong quá trình kết nối.

Principal của host certificate thường là tên máy chủ hoặc tên DNS mà máy khách dùng để kết nối. Ví dụ:

~~~text
ssh-gateway.example.net
db-primary.example.net
~~~

Khi máy khách kết nối tới một tên máy chủ, nó cần xác minh principal trong host certificate phù hợp với tên đích theo chính sách. Chứng chỉ được CA tin cậy ký nhưng chứa principal không khớp tên đích vẫn phải bị từ chối.

### Vì sao host certificate hữu ích?

- Máy chủ mới có thể được xác minh thông qua CA đã được cài ở máy khách.
- Khi host key được xoay vòng, CA có thể cấp chứng chỉ mới mà không cần phân phối từng host key mới tới mọi máy khách.
- Máy chủ có thể có nhiều tên DNS được quản lý trong principal list.
- Việc thay thế máy chủ không nhất thiết yêu cầu mọi máy khách chấp nhận một key mới thủ công.

### Host certificate không bỏ qua xác minh tên

CA signature xác nhận chứng chỉ được CA ký. Principal xác định tên máy chủ mà chứng chỉ được phép đại diện. Máy khách vẫn cần kiểm tra tên mà người dùng hoặc ứng dụng yêu cầu có nằm trong phạm vi principal hợp lệ hay không.

Không nên chấp nhận một host certificate chỉ vì chữ ký CA hợp lệ. Nếu mọi host certificate của CA đều được chấp nhận cho mọi hostname, một máy chủ bị cấp sai danh tính có thể giả mạo một máy chủ khác.

## 6. Thời hạn chứng chỉ SSH

Chứng chỉ SSH có hai mốc thời gian:

- valid after: thời điểm bắt đầu hiệu lực.
- valid before: thời điểm kết thúc hiệu lực.

Bên xác minh cần kiểm tra thời điểm hiện tại nằm trong khoảng được chứng chỉ cho phép. Chứng chỉ chưa có hiệu lực hoặc đã hết hạn phải bị từ chối theo chính sách.

Thời hạn ngắn giúp giảm cửa sổ sử dụng khi chứng chỉ hoặc private key bị lộ. Ví dụ, user certificate cấp cho phiên vận hành có thể có thời hạn ngắn hơn nhiều so với thời gian tồn tại của tài khoản người dùng.

### Cần quản lý đồng hồ

Nếu đồng hồ của máy chủ hoặc máy khách sai, chứng chỉ có thể bị coi là chưa có hiệu lực hoặc đã hết hạn dù thời điểm thực tế khác. Hệ thống cần đồng bộ thời gian, giám sát sai lệch và xác định rõ cách xử lý clock skew.

Không nên kéo dài thời hạn vô hạn chỉ để tránh lỗi đồng hồ. Nếu có khoảng dung sai, nó cần được giới hạn và áp dụng nhất quán.

## 7. Critical options và extensions

Chứng chỉ SSH có thể chứa critical options và extensions để giới hạn hoặc cấp các khả năng cho phiên xác thực.

### Critical options

Critical options mang các điều kiện mà bên xác minh phải hiểu và áp dụng. Nếu gặp một critical option không được hỗ trợ hoặc không thể diễn giải an toàn, bên xác minh cần từ chối chứng chỉ thay vì bỏ qua giới hạn đó.

Ví dụ các giới hạn thường gặp trong OpenSSH:

- source-address: giới hạn địa chỉ nguồn được phép sử dụng chứng chỉ.
- force-command: giới hạn phiên đăng nhập vào một lệnh được chỉ định.

Những tùy chọn này có thể giảm quyền của chứng chỉ. Chúng cần được kiểm tra ở phía xác thực và không nên bị vô hiệu hóa bởi cấu hình khác.

### Extensions

Extensions biểu diễn các khả năng được cấp cho chứng chỉ user. Một số ví dụ trong OpenSSH:

- permit-pty: cho phép cấp pseudo-terminal.
- permit-port-forwarding: cho phép chuyển tiếp cổng.
- permit-agent-forwarding: cho phép chuyển tiếp SSH agent.
- permit-X11-forwarding: cho phép chuyển tiếp X11.
- permit-user-rc: cho phép xử lý user-specific startup logic theo cơ chế tương ứng.

Các quyền này cần được cấp theo nguyên tắc tối thiểu. Nếu workload chỉ cần chạy một lệnh từ xa, không nên cấp thêm quyền mở terminal, chuyển tiếp agent hoặc tạo tunnel khi không cần.

### Không nhầm critical options và extensions

Critical options đặt ra điều kiện bắt buộc phải được hiểu. Extensions mô tả khả năng hoặc quyền được cấp theo định nghĩa của SSH. Chúng không phải các extension X.509, dù cùng dùng từ “extension”.

Hệ thống cần xác định rõ tập tùy chọn được hỗ trợ, cách xử lý giá trị không hợp lệ và hành vi khi gặp trường không nhận diện được. Không nên tự diễn giải một trường không rõ nghĩa thành quyền cho phép.

## 8. Cấu hình tin cậy CA cho user certificate

Máy chủ SSH cần biết CA nào được chấp nhận để xác minh user certificate. CA có thể được cấu hình trong trust store hoặc cấu hình xác thực SSH tương ứng.

Khi nhận user certificate, máy chủ cần kiểm tra:

1. Chứng chỉ được ký bởi user CA được tin cậy.
2. Loại chứng chỉ là user certificate.
3. Chứng chỉ còn trong thời hạn.
4. Principal phù hợp với tài khoản đích hoặc danh sách principal được phép.
5. Critical options được hiểu và áp dụng.
6. Extensions không cấp quyền vượt nhu cầu.
7. Chứng chỉ hoặc key chưa bị thu hồi.
8. Người kết nối chứng minh được quyền kiểm soát private key tương ứng.
9. Chính sách tài khoản và phân quyền cho phép hành động tiếp theo.

### Danh sách principal được phép

Máy chủ có thể dùng chính sách principal riêng để xác định principal nào được phép đăng nhập vào một tài khoản. Cách này tách danh tính được CA ký khỏi tên tài khoản cục bộ.

Ví dụ, một principal release-operator có thể được cho phép truy cập tài khoản triển khai nhưng không được truy cập tài khoản quản trị hệ thống. Việc ánh xạ cần được quản lý rõ ràng và kiểm toán.

Không nên dùng một danh sách principal rộng cho mọi tài khoản. Mỗi tài khoản hoặc nhóm tài khoản cần có phạm vi phù hợp với nhiệm vụ.

## 9. Cấu hình tin cậy CA cho host certificate

Máy khách SSH cần tin một host CA để xác minh host certificate. Khi kết nối, máy chủ trình host certificate và chứng minh quyền kiểm soát host private key.

Máy khách cần kiểm tra:

- CA ký host certificate có thuộc danh sách CA được tin cậy cho host authentication không.
- Chứng chỉ có đúng loại host certificate không.
- Principal có khớp hostname đích không.
- Chứng chỉ còn hiệu lực không.
- Chứng chỉ hoặc host key có bị thu hồi không.
- Chữ ký bắt tay có chứng minh quyền kiểm soát host private key không.

Host CA nên được phân phối qua kênh quản trị độc lập và có quy trình thay đổi. Không nên thêm CA mới chỉ dựa trên một thông báo nhận được qua chính kết nối SSH đang cần xác minh.

## 10. Thu hồi chứng chỉ SSH

Chứng chỉ SSH có thời hạn, nhưng thời hạn không giải quyết mọi sự cố. Nếu private key bị lộ, nhân sự rời tổ chức hoặc máy chủ bị xâm phạm, tổ chức có thể cần thu hồi chứng chỉ trước thời điểm hết hạn.

OpenSSH hỗ trợ Key Revocation List (KRL) để biểu diễn các key hoặc certificate bị thu hồi. KRL có thể được phân phối đến các máy chủ hoặc máy khách cần thực hiện kiểm tra thu hồi.

Quy trình thu hồi khái quát:

1. Xác định chứng chỉ hoặc key bị ảnh hưởng bằng CA, serial, key ID hoặc fingerprint theo dữ liệu quản trị.
2. Xác nhận sự cố và phạm vi ảnh hưởng.
3. Đưa chứng chỉ hoặc key vào cơ chế thu hồi được sử dụng.
4. Phân phối KRL hoặc cập nhật cấu hình thu hồi đến các bên xác minh.
5. Kiểm tra các điểm xác thực đã nhận bản cập nhật.
6. Thu hồi hoặc thay thế danh tính, khóa và chứng chỉ liên quan.
7. Ghi nhận thời điểm, lý do và kết quả xử lý.

### KRL không phải CRL X.509

KRL là cơ chế thu hồi trong hệ sinh thái OpenSSH. Nó không phải Certificate Revocation List (CRL) X.509 và không dùng cùng cấu trúc hay quy trình phân phối. Mô hình chứng chỉ SSH cũng không có cơ chế OCSP tương đương được tích hợp phổ quát như PKI X.509.

Do đó, không nên giả định hệ thống SSH tự động kiểm tra OCSP chỉ vì tổ chức đã triển khai OCSP cho chứng chỉ TLS. Cần cấu hình, phân phối và giám sát cơ chế thu hồi SSH riêng.

### Thu hồi CA

Nếu private key của CA SSH bị lộ, mọi chứng chỉ được ký bởi CA đó có thể bị nghi ngờ. Trong tình huống này, thu hồi từng chứng chỉ leaf có thể không đủ. Tổ chức cần loại bỏ CA bị ảnh hưởng khỏi các điểm tin cậy, tạo CA mới, cấp lại chứng chỉ và xác minh tất cả bên liên quan đã cập nhật.

## 11. So sánh chứng chỉ SSH và chứng chỉ X.509

Hai loại chứng chỉ đều dùng chữ ký số để gắn public key với thông tin nhận diện, nhưng khác nhau đáng kể về cấu trúc và hệ sinh thái.

| Tiêu chí | SSH certificate (OpenSSH) | X.509 certificate |
|---|---|---|
| Hệ sinh thái chính | Xác thực SSH | TLS, PKI, ký số và nhiều hệ thống định danh |
| Định dạng | Cấu trúc nhị phân SSH | ASN.1, thường mã hóa DER; có thể đóng gói PEM |
| CA trust | Public key CA SSH được tin cậy trực tiếp | Trust anchor và path validation qua issuer/intermediate |
| Danh tính | Principal list và key ID | Subject, SAN và các trường liên quan |
| Loại chứng chỉ | User hoặc host | Không có type user/host theo cùng mô hình; mục đích thường được ràng buộc qua extension và policy |
| Thời hạn | Valid after / valid before | Not Before / Not After |
| Ràng buộc sử dụng | Critical options và extensions của SSH | Key Usage, EKU, Basic Constraints, Name Constraints và policy |
| Thu hồi phổ biến | OpenSSH KRL và quản lý CA/key | CRL, OCSP và cơ chế trạng thái khác |
| Bằng chứng sở hữu key | SSH authentication/key exchange protocol | TLS CertificateVerify hoặc giao thức ký/xác thực tương ứng |
| Nơi sử dụng | SSH client/server | TLS endpoint, ứng dụng PKI, ký tài liệu và nhiều giao thức khác |

### Khác biệt về đường dẫn tin cậy

X.509 hỗ trợ xây dựng certification path từ chứng chỉ cuối qua một hoặc nhiều CA trung gian đến trust anchor. Việc xác minh có thể xét Basic Constraints, Name Constraints, policy, chữ ký và trạng thái.

SSH certificate theo mô hình OpenSSH thường được xác minh bằng public key CA được cấu hình trực tiếp. Chứng chỉ mang chữ ký CA và thông tin principal, nhưng không cung cấp một chuỗi X.509 issuer/intermediate để path validation theo cách tương tự.

### Khác biệt về định danh

X.509 thường dùng SAN để biểu diễn tên DNS, IP, email, URI và các định danh khác. SSH certificate dùng danh sách principal theo ngữ cảnh user hoặc host.

Principal SSH không phải SAN X.509. Không nên sao chép một quy tắc ánh xạ SAN sang principal rồi áp dụng trực tiếp cho SSH mà không xét ngữ nghĩa đăng nhập, hostname và chính sách tài khoản.

### Khác biệt về mục đích

SSH certificate chủ yếu hỗ trợ xác thực peer trong giao thức SSH. X.509 được dùng rộng hơn cho TLS và nhiều ứng dụng PKI khác. Một SSH certificate không thể được đưa vào TLS handshake như một X.509 certificate; tương tự, một X.509 certificate không tự động được SSH chấp nhận như SSH certificate.

## 12. Có thể dùng cùng một cặp khóa cho SSH và X.509 không?

Về mặt kỹ thuật, một số loại public key có thể được biểu diễn hoặc chuyển đổi giữa các định dạng lưu trữ. Tuy nhiên, khả năng biểu diễn cùng thuật toán hoặc cùng cặp khóa không có nghĩa hai chứng chỉ có cùng ngữ nghĩa hay nên dùng chung vòng đời.

Rủi ro khi dùng chung khóa:

- Sự cố ở một hệ thống có thể ảnh hưởng nhiều giao thức.
- Khó giới hạn mục đích và phạm vi sử dụng.
- Thu hồi hoặc xoay vòng có thể phải phối hợp nhiều hệ thống.
- Quyền truy cập tới private key có thể rộng hơn nhu cầu của từng giao thức.
- Log và điều tra khó xác định key được sử dụng trong ngữ cảnh nào.

Nên ưu tiên khóa riêng theo mục đích hoặc ranh giới bảo mật. Nếu có lý do đặc biệt để tái sử dụng khóa, cần đánh giá phạm vi ảnh hưởng, quyền truy cập, chính sách thuật toán và quy trình thu hồi trước khi phê duyệt.

## 13. Quản lý vòng đời user và host certificate

Chứng chỉ SSH cần được quản lý từ lúc tạo yêu cầu đến khi hết hạn hoặc bị thu hồi.

### Vòng đời user certificate

1. Xác minh danh tính người dùng hoặc workload.
2. Xác định tài khoản đích và principal được phép.
3. Tạo hoặc chọn key pair theo chính sách.
4. CA ký user certificate với thời hạn và quyền tối thiểu.
5. Phân phối chứng chỉ tới chủ thể được cấp.
6. Máy chủ xác minh CA, principal, thời hạn, tùy chọn và bằng chứng sở hữu key.
7. Gia hạn hoặc cấp lại trước khi hết hạn.
8. Thu hồi khi key bị lộ, người dùng rời tổ chức hoặc quyền thay đổi.

### Vòng đời host certificate

1. Đăng ký hostname và chủ sở hữu máy chủ.
2. Xác minh máy chủ hoặc workload có quyền nhận tên đó.
3. Tạo host key pair và bảo vệ private key.
4. CA ký host certificate với principal là tên máy chủ được phép đại diện.
5. Phân phối host certificate và cấu hình tin host CA tới máy khách.
6. Máy khách xác minh CA, hostname, thời hạn và bằng chứng sở hữu host key.
7. Xoay vòng key/certificate khi thay máy chủ hoặc theo lịch.
8. Thu hồi chứng chỉ hoặc CA khi có sự cố.

User và host certificate nên có profile, CA và chính sách cấp phát riêng khi ranh giới rủi ro khác nhau. Điều này giúp tránh một quy trình cấp chứng chỉ cho người dùng vô tình có quyền tạo host identity.

## 14. Bảo vệ SSH CA và private key

SSH CA là điểm tin cậy quan trọng. Nếu private key của CA bị lộ, kẻ tấn công có thể tạo chứng chỉ giả được các bên tin CA chấp nhận trong phạm vi cấu hình.

Biện pháp bảo vệ:

- Giữ private key CA trong vùng bảo vệ phù hợp và giới hạn người được phép sử dụng.
- Tách quyền yêu cầu chứng chỉ khỏi quyền phê duyệt và quyền ký.
- Yêu cầu kiểm tra danh tính và principal trước khi ký.
- Tách CA user và CA host nếu phạm vi sử dụng khác nhau.
- Dùng thời hạn chứng chỉ phù hợp, tránh cấp thời hạn quá dài.
- Ghi log serial, key ID, principal, thời hạn, người yêu cầu và người phê duyệt.
- Kiểm kê CA được tin cậy tại máy chủ và máy khách.
- Có quy trình khẩn cấp để thay CA, thu hồi chứng chỉ và phân phối cấu hình mới.

Không nên phân phối private key CA đến máy chủ hoặc máy khách cuối. Các bên cuối chỉ cần public key CA để xác minh chữ ký.

## 15. Phân quyền sau khi xác thực SSH

Chứng chỉ hợp lệ chỉ xác nhận key và principal đáp ứng điều kiện xác thực. Nó không tự cấp mọi quyền trên máy chủ.

Sau khi xác thực, cần áp dụng:

- Quyền của tài khoản đích.
- Quyền chạy lệnh hoặc shell.
- Quyền sử dụng terminal.
- Quyền chuyển tiếp cổng, agent hoặc X11.
- Giới hạn nguồn kết nối nếu được yêu cầu.
- Quyền truy cập tài nguyên và thao tác quản trị.

Ví dụ, một chứng chỉ user có principal backup-reader có thể được phép chạy tác vụ đọc bản sao lưu nhưng không được mở shell tương tác hoặc xóa dữ liệu. Các giới hạn cần được cấu hình ở phía máy chủ và kiểm tra cùng critical options/extensions của chứng chỉ.

Không nên dựa vào tên principal như admin hoặc operator để cấp quyền vô điều kiện. Quyền phải đến từ chính sách được quản lý và ràng buộc với tài khoản, hành động cùng tài nguyên.

## 16. Các lỗi thường gặp khi triển khai SSH certificate

| Anti-pattern | Rủi ro | Cách khắc phục |
|---|---|---|
| Cài một CA rộng cho mọi mục đích | CA có thể cấp cả user và host identity ngoài phạm vi | Tách CA và giới hạn nơi tin cậy |
| Không kiểm tra principal | Chứng chỉ hợp lệ có thể đăng nhập sai tài khoản | Đối chiếu principal với tài khoản/chính sách được phép |
| Coi Key ID là danh tính đã xác minh | Nhãn quản trị bị dùng làm căn cứ phân quyền | Dùng principal và bằng chứng xác thực đúng chuẩn |
| Bỏ qua thời hạn chứng chỉ | Chứng chỉ cũ tiếp tục được chấp nhận | Kiểm tra valid after/before và đồng bộ thời gian |
| Cấp chứng chỉ thời hạn quá dài | Tăng thời gian lạm dụng khi key bị lộ | Dùng thời hạn phù hợp và tự động gia hạn |
| Không phân biệt user và host certificate | Dùng chứng chỉ sai vai trò | Kiểm tra type và profile tương ứng |
| Tin host certificate mà không kiểm tra hostname | Máy chủ khác có thể giả mạo tên đích | So khớp principal với hostname yêu cầu |
| Cấp quyền chuyển tiếp không cần thiết | Mở rộng khả năng di chuyển ngang | Chỉ cấp extension cần thiết |
| Bỏ qua critical option không hiểu | Không áp dụng được ràng buộc bắt buộc | Từ chối chứng chỉ có critical option không hỗ trợ |
| Không phân phối KRL | Chứng chỉ bị thu hồi vẫn có thể được chấp nhận | Cập nhật và giám sát cơ chế thu hồi tại mọi điểm xác minh |
| Dùng SSH CA như X.509 root CA | Nhầm định dạng và cơ chế path validation | Dùng đúng trust configuration của từng giao thức |
| Dùng chung key SSH và TLS không đánh giá | Sự cố hoặc quyền truy cập lan giữa giao thức | Tách key theo mục đích và ranh giới bảo mật |
| Tin mọi chứng chỉ do CA ký đều có quyền quản trị | Xác thực bị nhầm thành phân quyền | Áp dụng chính sách tài khoản và hành động riêng |

## 17. Tình huống minh họa: cấp quyền truy cập SSH cho nhóm vận hành

Một tổ chức có nhóm vận hành cần truy cập nhiều máy chủ. Thay vì cài public key của từng người trên từng máy chủ, tổ chức thiết lập user CA và host CA riêng.

~~~text
Danh tính nhân sự
       |
       v
Quy trình xác minh và phê duyệt
       |
       v
User CA
       |
       | ký public key với principal,
       | thời hạn và giới hạn
       v
User certificate
       |
       v
Máy chủ SSH
       |
       +--> Xác minh CA và thời hạn
       +--> Đối chiếu principal với tài khoản
       +--> Kiểm tra KRL và critical options
       +--> Xác minh quyền sở hữu private key
       +--> Áp dụng quyền tài khoản
~~~

Quy trình:

1. Người dùng được xác minh qua hệ thống danh tính của tổ chức.
2. Hệ thống cấp chứng chỉ xác định principal ops-reader hoặc release-operator theo vai trò đã phê duyệt.
3. CA ký public key của người dùng với thời hạn ngắn và các quyền cần thiết.
4. Máy chủ SSH tin user CA và chỉ cho phép principal được cấu hình cho tài khoản đích.
5. Khi kết nối, máy chủ kiểm tra chứng chỉ, trạng thái thu hồi và bằng chứng sở hữu private key.
6. Quyền chạy lệnh hoặc truy cập tài nguyên được áp dụng theo tài khoản và chính sách.
7. Khi người dùng rời nhóm, tổ chức ngừng cấp chứng chỉ mới, thu hồi chứng chỉ hiện có theo cơ chế áp dụng và loại bỏ quyền liên quan.

Máy khách cũng có thể tin host CA để xác minh host certificate của các máy chủ. Nhờ đó, việc thay host key được quản lý qua CA mà không cần phân phối từng host key mới đến tất cả người dùng.

## 18. Checklist triển khai SSH certificate

**CA và trust**

- [ ] User CA và host CA có phạm vi sử dụng rõ ràng.
- [ ] Public key CA được phân phối qua kênh quản trị đáng tin cậy.
- [ ] Private key CA được bảo vệ và quyền ký được giới hạn.
- [ ] Có kiểm kê các máy chủ/máy khách đang tin từng CA.

**User certificate**

- [ ] Principal được cấp theo danh tính và vai trò đã xác minh.
- [ ] Tài khoản đích có chính sách principal rõ ràng.
- [ ] Chứng chỉ có thời hạn phù hợp.
- [ ] Critical options và extensions chỉ cấp quyền cần thiết.
- [ ] Máy chủ kiểm tra loại chứng chỉ, CA, principal, thời hạn và thu hồi.
- [ ] Máy chủ xác minh bằng chứng sở hữu private key.

**Host certificate**

- [ ] Principal chứa hostname được phép đại diện.
- [ ] Máy khách kiểm tra hostname đích với principal.
- [ ] Host CA được tin cậy độc lập với kết nối đang xác minh.
- [ ] Host key và private key được bảo vệ, xoay vòng có kiểm soát.

**Thu hồi và vận hành**

- [ ] Có quy trình tạo và phân phối KRL hoặc cơ chế thu hồi tương ứng.
- [ ] Mọi điểm xác minh nhận được cập nhật thu hồi.
- [ ] Đồng hồ hệ thống được đồng bộ.
- [ ] Log ghi serial, key ID, principal, CA và quyết định.
- [ ] Có quy trình ứng phó khi user key, host key hoặc CA key bị lộ.
- [ ] Có kế hoạch thay CA và cấp lại chứng chỉ khi trust anchor bị xâm phạm.

**Phân quyền**

- [ ] Principal không tự động được coi là tài khoản hoặc quyền quản trị.
- [ ] Quyền truy cập được giới hạn theo tài khoản, hành động và tài nguyên.
- [ ] Không cấp terminal, forwarding hoặc agent forwarding nếu không cần.
- [ ] Rà soát quyền khi người dùng hoặc workload đổi vai trò.

## 19. Nguyên tắc cần nhớ

Chứng chỉ SSH là chứng nhận do SSH CA ký cho public key, kèm principal, loại chứng chỉ, thời hạn và các giới hạn sử dụng. User certificate phục vụ xác thực người dùng hoặc workload với máy chủ; host certificate phục vụ xác thực máy chủ với máy khách. Principal là đầu vào quan trọng để đối chiếu danh tính, nhưng không tự cấp tài khoản hoặc quyền truy cập.

Chứng chỉ SSH và X.509 cùng dùng chữ ký số nhưng thuộc hai mô hình khác nhau. SSH certificate của OpenSSH dùng cấu trúc SSH, CA public key được tin cậy trực tiếp và cơ chế thu hồi như KRL; X.509 dùng ASN.1/DER, subject/SAN, certification path và các cơ chế trạng thái như CRL/OCSP. Hệ thống cần triển khai đúng cơ chế của từng giao thức, bảo vệ CA, xác minh principal và bằng chứng sở hữu private key, đồng thời áp dụng phân quyền tối thiểu sau xác thực.
