# Certificate Transparency

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích Certificate Transparency (CT), vai trò của certificate authority (CA), log operator, monitor và auditor.
- Mô tả cách Signed Certificate Timestamp (SCT) và cấu trúc Merkle tree hỗ trợ kiểm chứng việc ghi nhận chứng thư.
- Hiểu những loại thông tin tên miền có thể xuất hiện công khai trong CT log và giới hạn của dữ liệu này.
- Thực hiện discovery thụ động cho các tên miền thuộc phạm vi được phép, chuẩn hóa và liên kết kết quả với inventory tài sản.
- Phân biệt chứng thư đã được ghi log với hostname đang hoạt động hoặc dịch vụ đang được triển khai.
- Phân loại cảnh báo, xác minh chứng thư bất thường và xây dựng quy trình theo dõi liên tục.

## 1. Certificate Transparency là gì?

**Certificate Transparency (CT)** là cơ chế công khai và kiểm chứng việc phát hành chứng thư số TLS. Các chứng thư và precertificate được gửi tới những CT log có thể được kiểm tra công khai. Log được thiết kế theo cấu trúc append-only: các mục đã ghi nhận không được âm thầm thay đổi hoặc xóa mà không làm lộ sự không nhất quán khi kiểm tra bằng chứng mật mã.

CT giúp người vận hành, chủ sở hữu tên miền, trình duyệt và bên giám sát phát hiện những chứng thư được cấp cho tên miền của họ, kể cả khi họ không trực tiếp yêu cầu cấp chứng thư đó. Cơ chế này tăng tính minh bạch của hệ sinh thái cấp phát chứng thư công khai.

Trước CT, chủ sở hữu tên miền khó có thể biết đầy đủ một CA đã cấp những chứng thư nào cho tên miền của mình. Một chứng thư cấp nhầm hoặc cấp trái phép có thể tồn tại mà chủ sở hữu không phát hiện ngay. CT tạo ra nguồn dữ liệu công khai để kiểm tra và cảnh báo.

CT không thay thế CA, TLS, xác thực hostname hay quy trình quản lý khóa. Nó bổ sung khả năng quan sát và kiểm chứng việc phát hành chứng thư. Một chứng thư có mặt trong log không tự động chứng minh website an toàn, hostname đang hoạt động hay chứng thư đã được triển khai.

### 1.1. Vì sao CT quan trọng với attack surface?

Chứng thư TLS thường chứa tên miền trong Subject Alternative Name (SAN). Khi chứng thư được ghi vào CT log, các tên miền đó có thể trở thành thông tin công khai. Một tổ chức có thể tìm thấy tên miền của API, môi trường thử nghiệm, cổng quản trị hoặc dịch vụ mới được tạo mà chưa có trong danh mục tài sản.

CT vì vậy là một nguồn discovery thụ động hữu ích:

- Phát hiện hostname mới được đưa vào chứng thư.
- Tìm các subdomain chưa được cập nhật vào inventory.
- Nhận biết chứng thư mới cấp cho tên miền nhạy cảm.
- Phát hiện dấu hiệu cấp chứng thư ngoài quy trình hoặc không được phê duyệt.
- Theo dõi thay đổi của bề mặt tấn công mà không cần gửi request tới máy chủ đích.

Tên miền xuất hiện trong CT log chỉ là một đầu mối. Cần xác minh quyền sở hữu, trạng thái DNS, môi trường, owner và mục đích trước khi xem nó là tài sản đang hoạt động.

## 2. Các thành phần trong hệ sinh thái CT

| Thành phần | Vai trò | Điều cần hiểu |
|---|---|---|
| Certificate Authority (CA) | Xác minh yêu cầu và phát hành chứng thư | CA có trách nhiệm tuân thủ quy trình phát hành và gửi chứng thư hoặc precertificate tới log theo chính sách áp dụng |
| CT log | Nhận và ghi nhận chứng thư hoặc precertificate | Log công khai các mục đã nhận, cung cấp timestamp và bằng chứng mật mã |
| Signed Certificate Timestamp (SCT) | Cam kết có chữ ký rằng log đã nhận một mục để đưa vào log trong thời hạn quy định | SCT là bằng chứng về cam kết ghi nhận, không nhất thiết là bằng chứng mục đã được tích hợp vào cây log |
| Monitor | Theo dõi log để tìm chứng thư liên quan tới tên miền hoặc tổ chức | Chủ sở hữu tên miền dùng monitor để nhận biết chứng thư mới và bất thường |
| Auditor | Kiểm tra log và bằng chứng nhất quán | Auditor có thể xác minh inclusion proof và consistency proof |
| Browser / relying party | Áp dụng chính sách tin cậy và kiểm tra chứng thư theo hệ sinh thái | Một số trình duyệt yêu cầu chứng thư công khai đáp ứng chính sách CT tương ứng |

CT log thường được vận hành bởi các tổ chức độc lập. Một log có thể có chính sách vận hành, trạng thái chấp nhận và thời gian duy trì khác nhau. Khi xây dựng quy trình giám sát, cần biết nguồn log nào được sử dụng, log nào đang hoạt động và monitor có độ bao phủ ra sao.

## 3. Chứng thư, precertificate và SCT

### 3.1. Chứng thư TLS

Chứng thư X.509 xác nhận một khóa công khai gắn với danh tính hoặc tên máy chủ theo quy trình của CA. Các trường quan trọng khi rà soát gồm:

- Subject và Subject Alternative Name (SAN).
- Issuer, tức CA đã ký chứng thư.
- Serial number và fingerprint.
- Thời điểm bắt đầu và kết thúc hiệu lực.
- Public key và thuật toán chữ ký.
- Key Usage và Extended Key Usage.
- Các extension liên quan tới CT nếu có.

Đối với discovery hostname, SAN thường là trường quan trọng nhất. Một chứng thư có thể chứa nhiều tên DNS. Vì vậy, một lần phát hành có thể làm xuất hiện nhiều tên miền mới trong dữ liệu CT.

### 3.2. Precertificate

Trong quy trình CT, CA có thể gửi một precertificate tới log trước khi phát hành chứng thư cuối cùng. Precertificate là dạng chứng thư đặc biệt dùng để ghi nhận ý định phát hành. Nó có cấu trúc và extension phục vụ quy trình CT, bao gồm CT poison extension theo cơ chế CT tương ứng.

Sau khi nhận được SCT phù hợp, CA có thể hoàn tất chứng thư theo quy trình phát hành. Precertificate và chứng thư cuối cùng có thể cùng xuất hiện trong dữ liệu công khai. Khi thống kê, cần tránh đếm chúng như hai hostname độc lập nếu chúng đại diện cho cùng một lần phát hành.

### 3.3. Signed Certificate Timestamp (SCT)

SCT là một thông điệp có chữ ký của log, chứa thông tin như log ID, timestamp và dữ liệu cần thiết để xác định mục được cam kết ghi nhận. SCT thể hiện log đã nhận mục và cam kết đưa mục đó vào log trong Maximum Merge Delay (MMD) được áp dụng.

SCT có thể được chuyển tới client hoặc được nhúng theo các phương thức được hỗ trợ, ví dụ:

- Nhúng trong extension của chứng thư.
- Được gửi trong TLS handshake qua extension tương ứng.
- Được cung cấp qua OCSP stapling trong những cấu hình hỗ trợ.

Cách phân phối cụ thể phụ thuộc phiên bản giao thức và hệ sinh thái triển khai. Khi kiểm tra, cần đọc đúng vị trí SCT và xác minh chữ ký bằng khóa công khai tương ứng của log.

**Điểm cần nhớ:** SCT là bằng chứng về cam kết của log, không phải bằng chứng độc lập rằng chứng thư đã được triển khai trên một máy chủ hoặc hostname đang hoạt động.

## 4. Merkle tree và khả năng kiểm chứng log

CT log dùng cấu trúc Merkle tree để hỗ trợ kiểm chứng tính toàn vẹn và tính nhất quán của dữ liệu.

Trong mô hình này:

1. Mỗi mục được chuyển thành một leaf hash.
2. Các leaf hash được kết hợp theo cấu trúc cây để tạo root hash.
3. Log ký vào thông tin về trạng thái cây, thường được gọi là Signed Tree Head (STH).
4. Auditor có thể yêu cầu inclusion proof để xác minh một mục nằm trong cây.
5. Consistency proof giúp xác minh cây mới được mở rộng từ cây cũ mà không thay đổi các mục đã ghi trước đó.

~~~text
Certificate / Precertificate
          |
          v
      CT Log Entry
          |
          v
        Leaf hash
          |
          v
     Merkle tree
       /     \
   Hash      Hash
    |          |
   ...        ...
       \     /
        Root hash
            |
            v
       Signed Tree Head
            |
      +-----+------+
      |            |
      v            v
 Inclusion     Consistency
   proof          proof
~~~

Inclusion proof trả lời câu hỏi “mục này có nằm trong cây log tại trạng thái được nêu không?”. Consistency proof trả lời câu hỏi “cây ở trạng thái mới có giữ nguyên toàn bộ mục của cây cũ không?”.

Cơ chế này giúp phát hiện log đưa ra các góc nhìn không nhất quán cho những bên khác nhau hoặc âm thầm sửa lịch sử. Tuy vậy, người giám sát vẫn cần lấy dữ liệu từ log đáng tin cậy, kiểm tra chữ ký và lưu bằng chứng theo quy trình.

## 5. CT log công khai những thông tin nào?

Một CT entry có thể cung cấp dữ liệu về chứng thư hoặc precertificate, gồm:

- Các DNS name trong SAN.
- Subject và issuer.
- Serial number, thời gian phát hành và thời gian hiệu lực.
- Public key và thông tin thuật toán.
- Dấu hiệu precertificate hoặc chứng thư cuối cùng.
- SCT, log ID và timestamp liên quan.
- Một số extension khác có trong chứng thư.

CT log không phải cơ sở dữ liệu quản lý tài sản hoàn chỉnh. Nó không nhất thiết cho biết hostname đang trỏ tới địa chỉ IP nào, máy chủ nằm ở cloud account nào, dịch vụ có đang chạy hay ai là owner.

### 5.1. Tên miền nhạy cảm có thể bị lộ

Tên trong SAN có thể tiết lộ cách tổ chức đặt tên và phân vùng hệ thống, ví dụ:

- `api.example.com`
- `admin.example.com`
- `staging.example.com`
- `vpn.example.com`
- `internal-portal.example.com`

Các tên trên chỉ là ví dụ minh họa. Tên chứa từ “admin”, “staging” hoặc “internal” không chứng minh dịch vụ có thể truy cập từ Internet hay có lỗ hổng. Chúng chỉ là tín hiệu để owner xác minh.

Tổ chức nên xem hostname đưa vào chứng thư công khai là thông tin có thể bị quan sát. Không đưa bí mật, token, mã khách hàng, tên dự án nhạy cảm hoặc thông tin cá nhân vào tên miền và trường chứng thư.

### 5.2. Wildcard certificate

Chứng thư wildcard như `*.example.com` có thể bao phủ nhiều hostname con ở một cấp theo quy tắc xác thực hostname của TLS. Wildcard này không mặc nhiên bao phủ `example.com` và cũng không bao phủ tên nhiều cấp như `a.b.example.com`.

Một wildcard entry có giá trị cho discovery nhưng không cho biết tất cả hostname nào đang được sử dụng. Cần kiểm tra DNS và inventory để xác định các hostname cụ thể.

### 5.3. CT không chứa toàn bộ attack surface

CT chủ yếu phản ánh chứng thư được đưa vào log. Nó không bao gồm mọi tài sản hoặc endpoint của tổ chức. Những tài sản sau có thể không xuất hiện:

- Hostname chỉ dùng chứng thư nội bộ hoặc PKI riêng.
- Dịch vụ không dùng chứng thư TLS công khai.
- Tên miền chưa từng được cấp chứng thư.
- Tài nguyên cloud chỉ có địa chỉ private hoặc chỉ dùng service discovery nội bộ.
- Endpoint hoặc API chạy dưới hostname đã biết nhưng không có chứng thư mới.

Không tìm thấy hostname trong CT không chứng minh hostname đó không tồn tại. CT là một nguồn dữ liệu trong quy trình kiểm kê nhiều nguồn.

## 6. Phạm vi discovery có kiểm soát

Trước khi tìm kiếm CT log, xác định rõ những tên miền tổ chức có quyền giám sát. Đây là bước bắt buộc để tránh thu thập hoặc xử lý thông tin ngoài phạm vi.

Phạm vi nên ghi rõ:

- Tên miền gốc được tổ chức sở hữu hoặc được ủy quyền quản lý.
- Các domain phụ, thương hiệu, công ty con hoặc tên miền sau sáp nhập thuộc trách nhiệm giám sát.
- Tên miền của nhà cung cấp hoặc đối tác chỉ khi có ủy quyền rõ ràng.
- Những domain loại trừ hoặc đang tranh chấp quyền sở hữu.
- Owner chịu trách nhiệm xác minh từng kết quả.
- Nguồn dữ liệu và thời gian lưu kết quả theo chính sách tổ chức.

Không suy ra quyền kiểm tra chỉ từ việc tên miền xuất hiện trong CT log. Dữ liệu công khai không đồng nghĩa với quyền kiểm thử hệ thống tương ứng.

### 6.1. Tạo danh sách domain gốc

Bắt đầu bằng danh sách domain đã được xác nhận từ inventory, DNS ownership, registrar hoặc hồ sơ quản lý tên miền của tổ chức. Với mỗi domain, ghi:

| Trường | Ví dụ nội dung |
|---|---|
| Root domain | `example.com` |
| Legal / business owner | Đơn vị sở hữu tên miền |
| Technical owner | Nhóm DNS hoặc platform |
| Scope status | In scope / excluded / pending verification |
| Delegated zones | Các zone được ủy quyền quản lý |
| Approved sources | CT log hoặc dịch vụ monitor được phép |
| Last verified | Ngày xác minh quyền sở hữu gần nhất |

### 6.2. Phân biệt domain gốc và chuỗi có cùng hậu tố

Khi kiểm tra một hostname có thuộc domain hay không, phải so sánh theo ranh giới nhãn DNS. Ví dụ, `api.example.com` thuộc `example.com`; `example.com.attacker.invalid` và `notexample.com` không thuộc `example.com`.

Không dùng phép tìm chuỗi con đơn giản để kết luận quyền sở hữu. Nếu cần tự động hóa, hãy dùng thư viện phân tích hostname hoặc kiểm tra hậu tố có dấu chấm phân cách và xử lý Public Suffix List khi phù hợp.

### 6.3. Discovery thụ động

CT discovery có thể được thực hiện bằng giao diện tra cứu hoặc API của dịch vụ cung cấp dữ liệu CT. Truy vấn chỉ nên nhắm tới domain nằm trong danh sách được phê duyệt.

Ví dụ dưới đây minh họa truy vấn domain do tổ chức sở hữu qua dịch vụ tra cứu công khai. Hãy thay `example.com` bằng domain đã được xác nhận thuộc phạm vi:

~~~bash
curl -fsS 'https://crt.sh/?q=%25.example.com&output=json' \
  | jq -r '.[].name_value' \
  | tr '\r' '\n' \
  | awk 'NF' \
  | sort -fu
~~~

Lệnh chỉ truy vấn dữ liệu công khai của CT. Nó không gửi request tới các hostname được trả về và không xác minh dịch vụ có đang hoạt động hay không. Dịch vụ tra cứu có thể giới hạn tốc độ, thay đổi định dạng hoặc có độ trễ lập chỉ mục; cần tuân thủ điều khoản sử dụng và không gửi truy vấn hàng loạt ngoài nhu cầu.

Với hệ thống doanh nghiệp, nên ưu tiên monitor hoặc API được tổ chức phê duyệt, có khả năng lưu nguồn, timestamp và lịch sử truy vấn. Kết quả cần được giữ trong kho kiểm kê có kiểm soát truy cập.

## 7. Chuẩn hóa và làm sạch kết quả CT

Dữ liệu CT có thể chứa nhiều tên trong một trường SAN, dòng lặp, wildcard, tên viết hoa, dấu chấm cuối hoặc tên quốc tế hóa. Cần chuẩn hóa trước khi so sánh và liên kết.

### 7.1. Chuẩn hóa hostname

Các bước thường dùng:

1. Tách từng DNS name trong SAN, kể cả khi một trường chứa nhiều dòng.
2. Loại bỏ khoảng trắng ở đầu/cuối và ký tự xuống dòng.
3. Chuyển phần chữ ASCII sang chữ thường.
4. Xử lý dấu chấm cuối của FQDN nhất quán.
5. Giữ lại thông tin wildcard thay vì xóa ngay.
6. Chuyển đổi hoặc ghi nhận IDN ở dạng Unicode và Punycode để tránh so sánh sai.
7. Xác minh hostname đúng cú pháp DNS trước khi đưa vào inventory.
8. Kiểm tra domain có thuộc phạm vi đã phê duyệt hay không.

Nên giữ cả giá trị gốc và giá trị chuẩn hóa. Giá trị gốc giúp điều tra dữ liệu nguồn; giá trị chuẩn hóa hỗ trợ đối chiếu và khử trùng lặp.

### 7.2. Xử lý wildcard

Giữ wildcard như một loại bản ghi riêng. Không tự mở rộng `*.example.com` thành danh sách hostname cụ thể vì CT không cho biết các hostname nào thực sự tồn tại.

Wildcard certificate có thể được dùng hợp lệ cho nhiều dịch vụ. Owner cần xác định phạm vi sử dụng, nơi lưu khóa riêng và cách phân phối chứng thư. Nếu cùng một private key được chia sẻ giữa nhiều workload, sự cố ở một workload có thể ảnh hưởng các dịch vụ khác.

### 7.3. IDN và Punycode

Tên miền quốc tế hóa có thể xuất hiện dưới dạng Unicode hoặc Punycode bắt đầu bằng `xn--`. Hai biểu diễn có thể đại diện cho cùng một hostname. Khi chuẩn hóa, cần dùng quy tắc IDNA phù hợp và lưu cả hai dạng để hỗ trợ người vận hành.

Tên Unicode có thể chứa ký tự nhìn giống chữ Latin nhưng khác mã ký tự. Không nên tự đánh giá bằng mắt. Nếu hostname có ký tự bất thường hoặc gây nhầm lẫn, chuyển owner xác minh và ghi lại dạng mã hóa.

### 7.4. Khử trùng lặp

Một hostname có thể xuất hiện trong nhiều chứng thư, nhiều CT log hoặc cả precertificate lẫn chứng thư cuối cùng. Khử trùng lặp hostname không có nghĩa xóa lịch sử phát hành.

Nên duy trì hai lớp dữ liệu:

- **Asset view:** mỗi hostname chuẩn hóa là một tài sản hoặc candidate asset, có owner và trạng thái.
- **Certificate event view:** mỗi lần phát hành hoặc ghi nhận chứng thư là một sự kiện riêng, có serial, issuer, fingerprint, timestamp và log source.

Có thể liên kết sự kiện precertificate và certificate cuối cùng dựa trên các trường phù hợp như issuer, serial, SAN, public key và thời điểm. Không giả định mọi nguồn đều có cùng cách biểu diễn.

## 8. Từ CT entry tới inventory tài sản

CT chỉ tạo candidate asset. Cần đối chiếu với nguồn khác để xác định hostname có thuộc tổ chức, đang hoạt động và có owner hay không.

### 8.1. Liên kết với nguồn dữ liệu khác

Có thể đối chiếu với:

- Danh mục domain và DNS zone được tổ chức quản lý.
- DNS record và lịch sử thay đổi DNS.
- Cloud inventory, load balancer, CDN và ingress controller.
- API gateway, service catalog và application inventory.
- CMDB, owner registry và hồ sơ thay đổi.
- Certificate management platform hoặc kho chứng thư nội bộ.
- Hồ sơ phát hành, ticket và quy trình phê duyệt CA.

Chỉ sử dụng nguồn dữ liệu và quyền truy cập đã được phê duyệt. Nếu cần xác minh hoạt động mạng, thực hiện theo quy trình kiểm thử và phạm vi riêng; CT discovery tự nó không yêu cầu quét cổng hoặc truy cập hostname.

### 8.2. Trạng thái tài sản đề xuất

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Confirmed | Owner xác nhận hostname thuộc tổ chức và đang được quản lý | Gắn owner, môi trường và hệ thống liên quan |
| Approved new | Hostname mới có thay đổi hoặc yêu cầu cấp chứng thư được phê duyệt | Theo dõi sau phát hành và cập nhật inventory |
| Pending verification | Chưa xác định owner hoặc trạng thái sử dụng | Chuyển owner/domain team xác minh |
| Unknown issuance | Chưa tìm thấy yêu cầu hoặc phê duyệt tương ứng | Mở điều tra, xác minh CA và pipeline |
| Retired | Tài sản đã ngừng sử dụng nhưng chứng thư còn xuất hiện trong lịch sử | Kiểm tra DNS, thu hồi chứng thư nếu cần và đóng inventory theo quy trình |
| Third-party | Tên miền thuộc nhà cung cấp hoặc đối tác | Ghi quan hệ và căn cứ ủy quyền; không tự kiểm thử |

### 8.3. Trường dữ liệu nên lưu

| Trường | Mục đích |
|---|---|
| Normalized hostname | Khóa đối chiếu tài sản |
| Original SAN value | Bằng chứng nguyên gốc |
| Root domain / scope ID | Liên kết với phạm vi đã phê duyệt |
| First seen / last seen | Theo dõi lần đầu và lần gần nhất xuất hiện |
| Certificate fingerprint | Định danh chứng thư |
| Serial number | Đối chiếu với CA và hồ sơ phát hành |
| Issuer | Xác định CA |
| Not before / not after | Thời gian hiệu lực |
| SCT timestamp / log ID | Nguồn và thời điểm CT |
| Entry type | Precertificate hoặc certificate |
| Owner / environment | Trách nhiệm và ngữ cảnh tài sản |
| Verification status | Trạng thái xác minh |
| Change / ticket reference | Liên kết quy trình thay đổi |

Giữ nguồn và thời điểm thu thập để có thể tái tạo kết luận. Không chỉ lưu danh sách hostname cuối cùng rồi bỏ dữ liệu chứng thư gốc.

## 9. Phân tích và phân loại cảnh báo

Một monitor CT có thể tạo cảnh báo khi xuất hiện chứng thư mới cho domain được giám sát. Cảnh báo cần được phân loại dựa trên bằng chứng, không dựa vào tên hostname đơn lẻ.

### 9.1. Các trường hợp hợp lệ thường gặp

- Nhóm platform cấp chứng thư cho dịch vụ mới theo ticket đã duyệt.
- CA phát hành lại chứng thư do gia hạn hoặc thay đổi thuật toán.
- Wildcard certificate được cấp theo quy trình quản lý chứng thư.
- Chứng thư của CDN hoặc nhà cung cấp được cấp cho custom domain đã đăng ký.
- Precertificate và certificate cuối cùng cùng xuất hiện trong CT log.
- Chứng thư cũ vẫn còn trong log sau khi hostname hoặc dịch vụ đã ngừng.

Những trường hợp này vẫn cần đối chiếu issuer, SAN, thời gian và ticket để xác nhận.

### 9.2. Dấu hiệu cần xác minh sớm

- Chứng thư mới cho hostname nhạy cảm chưa có trong inventory.
- Issuer không nằm trong danh sách CA được tổ chức sử dụng.
- SAN chứa domain của tổ chức nhưng không có yêu cầu cấp chứng thư tương ứng.
- Chứng thư có thời gian hoặc thông tin phát hành không khớp quy trình nội bộ.
- Nhiều hostname mới xuất hiện trong cùng một đợt mà không có thay đổi được phê duyệt.
- Chứng thư được cấp cho hostname đã retired hoặc thuộc zone đã chuyển giao.
- Chứng thư có thể liên quan tới domain bị chiếm quyền hoặc quy trình xác minh domain bị cấu hình sai.

Một issuer lạ không tự động chứng minh misissuance. Có thể tổ chức đang dùng CA mới, CDN hoặc dịch vụ quản lý chứng thư của nhà cung cấp. Cần kiểm tra hợp đồng, cấu hình và hồ sơ cấp phát.

### 9.3. Phân biệt ba tình huống

| Tình huống | Ý nghĩa | Cách xử lý |
|---|---|---|
| Chứng thư được log nhưng chưa triển khai | CT có dữ liệu về chứng thư; không có bằng chứng dịch vụ đang sử dụng nó | Kiểm tra ticket, CA và certificate inventory |
| Chứng thư đang được triển khai hợp lệ | Hostname, issuer, owner và thời gian phù hợp quy trình | Ghi nhận và đóng cảnh báo theo chính sách |
| Chứng thư không được tổ chức phê duyệt | Có thể là misissuance, lỗi quy trình hoặc domain ownership bị ảnh hưởng | Điều tra ngay với domain owner và CA; đánh giá thu hồi và ứng phó |

CT không cho biết chắc chắn chứng thư có được cài trên máy chủ hay không. Việc xác minh triển khai cần nguồn dữ liệu khác, chẳng hạn certificate management platform, load balancer inventory hoặc hồ sơ vận hành.

## 10. Quy trình xử lý chứng thư bất thường

Khi phát hiện chứng thư chưa được nhận diện, nên xử lý theo các bước:

1. **Giữ bằng chứng:** lưu CT entry, SCT, log ID, timestamp, SAN, issuer, serial và fingerprint.
2. **Xác định phạm vi:** kiểm tra domain có thuộc quyền quản lý của tổ chức hay không; xác định owner và mức độ nhạy cảm.
3. **Đối chiếu phát hành:** tìm ticket, pipeline, CA request, certificate manager và thay đổi DNS liên quan.
4. **Xác minh CA:** liên hệ đầu mối CA hoặc nhà cung cấp qua kênh đã xác thực để kiểm tra yêu cầu cấp phát.
5. **Đánh giá khả năng sử dụng:** kiểm tra nguồn inventory được phê duyệt để xác định chứng thư có được triển khai, khóa riêng có bị lộ hoặc hostname có bị chiếm quyền không.
6. **Giảm thiểu:** nếu xác nhận cấp sai hoặc không được phép, phối hợp CA và domain owner để thu hồi chứng thư, cấp chứng thư thay thế hợp lệ và xử lý khóa liên quan.
7. **Điều tra nguyên nhân:** rà soát domain validation, DNS control, tài khoản registrar, API credential, quy trình CA và pipeline.
8. **Cập nhật inventory:** ghi owner, kết luận, hành động, thời gian và bằng chứng đóng sự cố.

Thu hồi chứng thư không xóa mục lịch sử khỏi CT log. CT được thiết kế để duy trì tính minh bạch của lịch sử phát hành. Sau khi thu hồi, cần cập nhật trạng thái trong inventory và theo dõi việc triển khai chứng thư thay thế.

Nếu có dấu hiệu domain hoặc tài khoản quản lý DNS bị chiếm quyền, cần kích hoạt quy trình ứng cứu tương ứng. Thu hồi chứng thư mà không khôi phục quyền kiểm soát domain có thể không giải quyết được nguyên nhân gốc.

## 11. Xây dựng CT monitoring liên tục

Giám sát định kỳ giúp phát hiện hostname và chứng thư mới sớm hơn so với việc chỉ truy vấn thủ công.

### 11.1. Thành phần của quy trình monitor

Một quy trình cơ bản có thể gồm:

~~~text
Approved domain inventory
          |
          v
CT log sources / monitor
          |
          v
Certificate event collection
          |
          v
Normalize SAN and deduplicate
          |
          v
Scope and owner matching
          |
          v
Approved issuance check
          |
     +----+----+
     |         |
     v         v
  Expected   Unknown
     |         |
     v         v
 Update      Triage and
 inventory   investigation
                |
                v
        Remediation / close
~~~

### 11.2. Lựa chọn nguồn và tần suất

Có thể dùng monitor CT chuyên dụng, API của nhà cung cấp hoặc truy vấn log công khai. Khi lựa chọn, đánh giá:

- Phạm vi log được giám sát và cách xử lý log mới.
- Độ trễ từ lúc log nhận entry tới lúc monitor phát hiện.
- Khả năng tìm kiếm wildcard, SAN nhiều dòng và IDN.
- Cơ chế chống trùng lặp và liên kết precertificate với certificate.
- API quota, giới hạn tốc độ và điều khoản sử dụng.
- Khả năng lưu bằng chứng, xuất dữ liệu và tích hợp ticket/alert.
- Kiểm soát truy cập, retention và bảo vệ dữ liệu thu thập.

Tần suất cần dựa trên mức độ quan trọng của domain và năng lực vận hành. Domain production, authentication hoặc thanh toán có thể cần cảnh báo gần thời gian thực qua monitor phù hợp; domain ít quan trọng có thể được rà soát theo lịch. Không giả định mọi log đều cập nhật đồng thời.

### 11.3. Quy tắc cảnh báo

Có thể tạo cảnh báo khi:

- Một hostname mới xuất hiện trong phạm vi domain.
- Issuer hoặc CA không nằm trong danh sách đã phê duyệt.
- Một hostname nhạy cảm có chứng thư mới.
- Chứng thư mới không liên kết được với change ticket hoặc owner.
- Một wildcard certificate mới xuất hiện hoặc được thay thế.
- Chứng thư mới xuất hiện cho domain đã retired hoặc chuyển giao.

Để giảm false positive, so sánh với certificate inventory, lịch gia hạn, nhà cung cấp CDN, thay đổi DNS và ticket phát hành. Cảnh báo cần chỉ rõ dữ liệu nào chưa khớp để analyst biết bước xác minh tiếp theo.

### 11.4. Chỉ số vận hành

Các chỉ số hữu ích gồm:

- Tỷ lệ domain trong scope được CT monitor bao phủ.
- Số hostname mới được phát hiện theo tuần hoặc tháng.
- Tỷ lệ hostname mới có owner và trạng thái xác minh.
- Thời gian trung bình từ SCT/log event tới khi triage.
- Số sự kiện chưa liên kết với change ticket.
- Số trường hợp misissuance hoặc cấp phát ngoài quy trình đã xác nhận.
- Tỷ lệ cảnh báo sai và nguyên nhân lặp lại.

Không dùng số lượng hostname tìm thấy làm chỉ số duy nhất của chất lượng bảo mật. Số lượng tăng có thể phản ánh mở rộng hợp lệ, cải thiện khả năng quan sát hoặc một thay đổi chưa được kiểm soát.

## 12. Ví dụ: phát hiện hostname mới qua CT

Giả sử tổ chức quản lý `example.com` và có inventory gồm `www.example.com`, `api.example.com` và `login.example.com`.

Monitor phát hiện một CT entry mới có các SAN:

~~~text
staging-api.example.com
admin-console.example.com
*.services.example.com
~~~

Đây là dữ liệu minh họa.

### Bước 1: Chuẩn hóa

Tách ba giá trị SAN, chuẩn hóa chữ thường, giữ wildcard riêng và liên kết chúng với root domain `example.com`.

### Bước 2: Đối chiếu inventory

- `staging-api.example.com`: chưa có trong inventory.
- `admin-console.example.com`: chưa có owner được ghi nhận.
- `*.services.example.com`: wildcard chưa có hồ sơ quản lý chứng thư.

### Bước 3: Kiểm tra nguồn thay đổi

Domain owner tra cứu change ticket, CA request, cấu hình CDN và certificate manager. Nếu staging API thuộc một dự án mới đã phê duyệt, owner bổ sung inventory. Nếu admin console không có yêu cầu phát hành, chuyển thành cảnh báo cần điều tra.

### Bước 4: Đánh giá tác động

Tên `admin-console` gợi ý chức năng quản trị nhưng không chứng minh hostname có thể truy cập từ Internet. Owner cần xác minh vị trí triển khai, quyền truy cập và mức độ nhạy cảm bằng các nguồn nội bộ được phép.

### Bước 5: Đóng hoặc ứng cứu

Nếu chứng thư hợp lệ, liên kết với ticket và cập nhật trạng thái. Nếu CA xác nhận cấp nhầm, phối hợp thu hồi, cấp lại khi cần và kiểm tra nguyên nhân domain validation. Ghi lại bằng chứng để monitor nhận diện các sự kiện tương tự trong tương lai.

## 13. Giới hạn và sai lầm thường gặp

### 13.1. Coi CT là bản đồ đầy đủ của domain

CT chỉ cho biết chứng thư được log. Nó không thể hiện mọi hostname, DNS record, IP, endpoint, tài nguyên cloud hay dịch vụ nội bộ. Cần kết hợp với inventory, DNS, cloud discovery và các nguồn khác.

### 13.2. Coi mọi CT entry là hostname đang hoạt động

Chứng thư có thể được ghi log nhưng không triển khai, hostname có thể đã retired hoặc DNS không còn tồn tại. Cần xác minh trạng thái qua nguồn có thẩm quyền.

### 13.3. Đếm precertificate và certificate như hai tài sản

Một lần phát hành có thể tạo nhiều entry. Cần giữ lịch sử certificate event nhưng khử trùng lặp ở asset view.

### 13.4. Chỉ tìm tên miền chính xác

Nếu chỉ tìm `example.com`, có thể bỏ sót subdomain. Ngược lại, truy vấn quá rộng có thể thu thập kết quả ngoài phạm vi. Hãy dùng danh sách domain gốc đã xác nhận và kiểm tra ranh giới DNS.

### 13.5. Coi hostname có từ nhạy cảm là lỗ hổng

Tên chứa `admin`, `dev` hoặc `internal` chỉ là gợi ý để owner xác minh. Mức rủi ro phụ thuộc khả năng tiếp cận, xác thực, phân quyền, dữ liệu và trạng thái triển khai.

### 13.6. Không lưu bằng chứng nguồn

Nếu chỉ giữ hostname cuối cùng, nhóm điều tra có thể mất thông tin issuer, serial, fingerprint, SCT timestamp và log ID. Hãy lưu sự kiện gốc cùng kết luận đã chuẩn hóa.

### 13.7. Không giám sát liên tục

Truy vấn một lần chỉ phản ánh dữ liệu tại thời điểm đó. Domain mới, chứng thư gia hạn hoặc thay đổi CA có thể xuất hiện sau đó. Cần monitor và quy trình triage có owner.

### 13.8. Bỏ qua thông tin bị công khai trong SAN

CT log có thể làm lộ cách đặt tên nội bộ hoặc các môi trường mà tổ chức không muốn công khai. Cần có naming policy, rà soát hostname trước khi yêu cầu chứng thư công khai và tránh đặt dữ liệu nhạy cảm trong tên.

## 14. Checklist triển khai CT discovery

- [ ] Danh sách root domain và delegated zone được xác nhận thuộc phạm vi.
- [ ] Có owner cho từng domain và quy trình xử lý domain chưa rõ chủ.
- [ ] Nguồn CT log hoặc monitor được phê duyệt và có ghi nhận nguồn.
- [ ] Truy vấn chỉ nhắm tới domain trong phạm vi được phép.
- [ ] SAN được tách, chuẩn hóa, xử lý wildcard và IDN nhất quán.
- [ ] Dữ liệu gốc được giữ cùng timestamp, issuer, serial, fingerprint và log ID.
- [ ] Precertificate và certificate cuối cùng được liên kết để tránh đếm trùng tài sản.
- [ ] Hostname mới được đối chiếu với DNS, cloud inventory, certificate manager và change ticket.
- [ ] CT entry được phân biệt với hostname đang hoạt động hoặc chứng thư đang triển khai.
- [ ] Cảnh báo không được phê duyệt có owner, mức ưu tiên và thời hạn triage.
- [ ] Quy trình liên hệ CA, thu hồi chứng thư và xử lý credential đã được xác định.
- [ ] Monitor có cơ chế theo dõi liên tục, kiểm tra độ bao phủ và xử lý lỗi nguồn dữ liệu.
- [ ] Dữ liệu CT được lưu trữ và chia sẻ theo chính sách nội bộ.
- [ ] Các hostname nhạy cảm được xem xét trong naming policy và quy trình cấp chứng thư.

## Kết luận

Certificate Transparency cung cấp nguồn dữ liệu công khai để quan sát và kiểm chứng việc phát hành chứng thư TLS. Với discovery có kiểm soát, CT giúp phát hiện hostname mới, theo dõi thay đổi chứng thư và nhận biết dấu hiệu cấp phát ngoài quy trình. Giá trị của CT đến từ việc liên kết log event với domain scope, owner, inventory, change record và quy trình ứng cứu. CT entry là bằng chứng về một sự kiện chứng thư; cần xác minh thêm trước khi kết luận hostname đang hoạt động hoặc có rủi ro. Khi được giám sát liên tục và xử lý có trách nhiệm, CT trở thành một nguồn quan trọng để quản lý attack surface của tổ chức.

