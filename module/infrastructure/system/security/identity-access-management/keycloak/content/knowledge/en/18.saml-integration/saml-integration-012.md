# Kiểm tra lỗi metadata, chữ ký hoặc sai thời gian

Một luồng SAML có thể dừng trước khi người dùng thấy trang đăng nhập, sau khi họ đã xác thực thành công hoặc chỉ trên một số node của hệ thống. Cùng một thông báo tổng quát như “invalid response” có thể bắt nguồn từ metadata cũ, sai khóa ký, sai binding, lệch đồng hồ hoặc endpoint công khai không nhất quán.

Cách xử lý hiệu quả là xác định nơi thất bại, thu thập bằng chứng vừa đủ và kiểm tra từng lớp theo thứ tự. Không nên thay nhiều cấu hình cùng lúc hoặc bỏ xác minh chữ ký và thời gian để làm đăng nhập hoạt động trở lại.

Bài học trình bày một quy trình chẩn đoán cho Keycloak trong cả vai trò IdP lẫn SP khi làm identity broker. Các thao tác và nguyên tắc áp dụng cho hệ thống SAML nói chung, không phụ thuộc ngôn ngữ hay framework ứng dụng.

## 1. Xác định đúng quan hệ và bên đang từ chối

Trước khi đọc một thông báo lỗi, hãy vẽ quan hệ tin cậy đang kiểm tra.

```text
Trường hợp A:
Ứng dụng SP → Keycloak IdP → Ứng dụng SP

Trường hợp B:
Keycloak SP/broker → IdP bên ngoài → Keycloak SP/broker
```

Một realm có thể tham gia cả hai quan hệ. Trong đó, client SAML cho ứng dụng và identity provider SAML bên ngoài là hai cấu hình khác nhau.

| Câu hỏi | Lý do cần biết |
|---|---|
| Ai phát hành thông điệp bị từ chối? | Xác định khóa ký và metadata cần đối chiếu |
| Ai xác minh thông điệp? | Xác định nơi cấu hình trust, thuật toán và clock skew |
| Lỗi xảy ra ở request, response hay logout? | Những loại thông điệp có thể dùng endpoint và binding khác nhau |
| Keycloak là IdP hay SP trong bước đó? | Tránh sửa nhầm client hoặc broker |
| Lỗi ở mọi người dùng hay một nhóm nhỏ? | Phân biệt lỗi cấu hình chung với dữ liệu hoặc ánh xạ riêng |
| Lỗi ở mọi node hay xuất hiện ngẫu nhiên? | Hướng đến đồng hồ, cache, khóa hoặc cấu hình không nhất quán trong cụm |

Ví dụ, Keycloak từ chối AuthnRequest có chữ ký sai thường cần kiểm tra khóa công khai của SP trong cấu hình client. Nếu ứng dụng từ chối Response do Keycloak ký, cần kiểm tra khóa IdP mà ứng dụng đang tin cậy. Hai tình huống không dùng cùng một bộ khóa chỉ vì đều liên quan Keycloak.

## 2. Khoanh vùng theo thời điểm thất bại

```mermaid
flowchart TD
    A[Tích hợp SAML thất bại] --> B{Thất bại ở đâu?}
    B -->|Không tải hoặc import được metadata| C[Kiểm tra mạng, TLS, XML và đúng vai trò]
    B -->|Chưa xử lý được yêu cầu đăng nhập| D[Kiểm tra Issuer, binding, endpoint và chữ ký request]
    B -->|Đã xác thực nhưng không có phiên SP| E[Kiểm tra response, trust, điều kiện và thời gian]
    B -->|Chỉ một số lần hoặc node| F[Kiểm tra đồng hồ, cache, khóa và proxy trong cụm]
    C --> G[Đổi một nguyên nhân đã xác minh]
    D --> G
    E --> G
    F --> G
    G --> H[Thử luồng mới và kiểm tra từ chối]
```

Không phải mọi lỗi sau trang đăng nhập đều là lỗi mật khẩu hoặc MFA. IdP có thể xác thực người dùng hoàn toàn thành công rồi SP mới từ chối response.

Tương tự, metadata tải được bằng trình duyệt cá nhân không chứng minh máy chủ Keycloak có thể tải nó. Đường mạng, DNS, CA tin cậy hoặc proxy của hai môi trường có thể khác nhau.

## 3. Thu thập bằng chứng mà không làm lộ dữ liệu xác thực

Một hồ sơ chẩn đoán nên có:

- Thời điểm xảy ra theo UTC và múi giờ hiển thị nếu khác.
- Realm, client hoặc identity provider alias liên quan.
- Phiên bản các thành phần và node xử lý.
- Giai đoạn lỗi, binding và endpoint thực tế.
- Thông báo lỗi gốc cùng correlation ID nếu hệ thống cung cấp.
- Entity ID, fingerprint khóa công khai và thời điểm cập nhật metadata.
- Request ID, Response ID hoặc Assertion ID cần thiết để đối chiếu, trong phạm vi được bảo vệ.
- Các mốc thời gian trong thông điệp thử.

Không đưa vào ticket hoặc kênh trao đổi công khai:

- Mật khẩu, private key hoặc credential quản trị.
- Toàn bộ cookie phiên hoặc token.
- SAML Response thật còn hiệu lực nếu chưa có biện pháp bảo vệ phù hợp.
- Dữ liệu cá nhân vượt nhu cầu chẩn đoán.

SAML Response có thể chứa thông tin danh tính và tham gia tạo phiên trong thời gian hiệu lực. Công cụ giải mã công khai không được phê duyệt không phải nơi thích hợp để tải thông điệp thật lên.

Nếu cần tăng mức log, giới hạn phạm vi và thời gian, bảo vệ quyền truy cập và kiểm tra log có ghi dữ liệu nhạy cảm hay không. Sau khi xong, đưa mức log về chính sách vận hành bình thường.

### 3.1. Giữ bản gốc riêng với bản đã che dữ liệu

Việc che tên, sửa timestamp hoặc định dạng lại XML có thể làm thay đổi phần được ký. Bản đã chỉnh sửa phù hợp để thảo luận cấu trúc nhưng không dùng để kết luận chữ ký gốc hợp lệ hay không.

Nếu cần xác minh chữ ký, dùng bản gốc được lưu ở nơi kiểm soát truy cập, theo quy trình dữ liệu của tổ chức. Bản chia sẻ cần ghi rõ những phần đã được thay thế.

## 4. Kiểm tra metadata theo năm lớp

### 4.1. Lớp mạng và TLS

Trước hết xác minh máy chủ tiêu thụ metadata truy cập được URL công bố:

- DNS có phân giải đúng không?
- Endpoint có thể kết nối từ môi trường thực sự chạy Keycloak hoặc SP không?
- Firewall, egress proxy hoặc chính sách mạng có chặn không?
- Chuỗi chứng chỉ TLS có được tin cậy không?
- Tên endpoint có phù hợp với chứng chỉ không?
- Có redirect sang một hostname khác hoặc một trang đăng nhập không?

Ví dụ kiểm tra bằng công cụ dòng lệnh trong một môi trường có `curl`:

```sh
curl --fail --show-error --silent --max-time 15 \
  'https://sso.example.org/realms/workforce/protocol/saml/descriptor'
```

Lệnh minh họa không tắt xác minh TLS. Không thêm tùy chọn bỏ kiểm tra chứng chỉ để biến một lỗi trust thành kết quả thành công giả.

Cần đọc response thật. HTTP thành công nhưng body là trang HTML đăng nhập, thông báo proxy hoặc trang lỗi thương hiệu vẫn không phải metadata SAML hợp lệ.

### 4.2. Lớp XML và cấu trúc metadata

Kiểm tra tài liệu có phải XML metadata SAML đúng cấu trúc không. Root có thể là một `EntityDescriptor` hoặc một tập `EntitiesDescriptor` tùy loại tài liệu.

Những lỗi thường gặp:

- Dán một đoạn XML không đầy đủ.
- Sai namespace.
- Dùng metadata SP tại vị trí đang cần metadata IdP.
- Nhập một tập metadata nhưng chọn sai thực thể bên trong.
- Tài liệu bị proxy chèn HTML hoặc bị cắt nội dung.
- Công cụ không hỗ trợ một phần tử hoặc kiểu tài liệu mà đối tác cung cấp.

Bộ đọc XML phải được cấu hình an toàn, bao gồm cách xử lý external entity và giới hạn tài nguyên theo sản phẩm. Không tự bật những cơ chế mở rộng XML chỉ để vượt qua lỗi import.

### 4.3. Lớp định danh và endpoint

Đối chiếu ít nhất:

| Trường metadata | Cần xác nhận |
|---|---|
| `EntityDescriptor/@entityID` | Đúng đối tác và đúng môi trường |
| `IDPSSODescriptor` hoặc `SPSSODescriptor` | Đúng vai trò trong quan hệ |
| `SingleSignOnService` | Đúng SSO endpoint và binding |
| `AssertionConsumerService` | Đúng ACS, binding và lựa chọn endpoint |
| `SingleLogoutService`, nếu dùng | Đúng endpoint logout và binding riêng |
| `KeyDescriptor` | Khóa phục vụ đúng mục đích theo metadata và chính sách |

Không dùng metadata URL làm Entity ID hoặc ACS chỉ vì chúng cùng thuộc một hostname.

Cũng cần kiểm tra scheme, context path và dấu gạch chéo cuối. Nếu metadata công bố địa chỉ nội bộ trong khi đối tác dùng địa chỉ công khai, phải sửa cấu hình hostname hoặc proxy theo nền tảng thay vì nới lỏng kiểm tra thông điệp.

### 4.4. Lớp khóa và nền tảng tin cậy

Metadata có thể chứa chứng chỉ công khai để xác minh chữ ký SAML. Cần biết tài liệu đó được tin bằng cách nào.

Một chứng chỉ xuất hiện trong metadata chưa được xác thực không tự trở thành khóa tin cậy. Nếu metadata có chữ ký, khóa xác minh chữ ký metadata cũng phải được xác lập qua một nền tảng tin cậy phù hợp.

Cần đối chiếu fingerprint hoặc khóa công khai với đối tác qua kênh đã được xác thực khi quy trình yêu cầu. Không chọn tin một khóa mới chỉ vì đăng nhập đang thất bại sau khi khóa thay đổi.

### 4.5. Lớp hiệu lực và cache của metadata

Metadata có thể có thông tin như `validUntil` hoặc `cacheDuration`. Chúng liên quan đến hiệu lực hoặc việc lưu metadata, không phải thời hạn của assertion người dùng.

Hãy kiểm tra tích hợp đang dùng:

- Một file được import một lần.
- Một bản sao cấu hình đã lưu từ lần nhập trước.
- Một URL được làm mới theo cơ chế được phiên bản hỗ trợ.
- Hay một quy trình cập nhật thủ công.

Không mặc định mọi sản phẩm tự tải lại metadata và khóa sau khi URL nguồn thay đổi nội dung. Metadata mới trên máy chủ và khóa mà bên nhận đang thực sự dùng có thể chưa giống nhau.

## 5. Phân biệt các lỗi có chữ “certificate” hoặc “signature”

| Loại vấn đề | Thành phần liên quan | Ví dụ nguyên nhân |
|---|---|---|
| Lỗi chứng chỉ HTTPS | Kênh TLS đến endpoint | CA không tin cậy, hostname không khớp, chứng chỉ hết hạn |
| Lỗi chữ ký metadata | Tài liệu mô tả đối tác | Không có khóa tin cậy đúng hoặc tài liệu bị thay đổi |
| Lỗi chữ ký AuthnRequest | Thông điệp SP gửi tới IdP | Sai khóa SP, sai binding hoặc chữ ký bị biến đổi |
| Lỗi chữ ký Response/Assertion | Kết quả IdP gửi cho SP | SP còn tin khóa cũ, ký sai thành phần hoặc nội dung bị sửa |
| Lỗi giải mã assertion | Dữ liệu được mã hóa cho bên nhận | Sai private key giải mã hoặc thuật toán không tương thích |

Chứng chỉ TLS và chứng chỉ ký SAML có vai trò khác nhau. Một khóa ký SAML được cấu hình tin trực tiếp hoặc lấy từ metadata đáng tin không nhất thiết sử dụng cùng cơ chế trust chain với trình duyệt HTTPS.

Tương tự, khóa ký và khóa mã hóa có thể khác nhau. Nếu thông điệp không giải mã được, cập nhật khóa xác minh chữ ký chưa chắc giải quyết được nguyên nhân.

Chính sách về thời hạn chứng chỉ SAML còn phụ thuộc sản phẩm và cấu hình. Không mặc định mọi thư viện xử lý giống trình duyệt, cũng không coi điều đó là lý do bỏ quản lý vòng đời chứng chỉ. Cần kiểm tra hành vi thực tế và thay khóa theo kế hoạch.

## 6. Chẩn đoán chữ ký theo binding

### 6.1. HTTP-Redirect

Với Redirect binding, chữ ký query được kiểm tra theo chuỗi tham số quy định bởi binding. Những thành phần như `SAMLRequest`, `RelayState` nếu có và `SigAlg` phải được xử lý đúng biểu diễn và thứ tự.

Các nguyên nhân điển hình:

- Proxy thay đổi cách mã hóa query.
- Công cụ trung gian giải mã rồi dựng lại URL theo cách khác.
- Một tham số bị mất hoặc bị cắt.
- SP ký bằng khóa khác với khóa Keycloak tin cậy.
- Thuật toán không nằm trong chính sách được phép.
- Hệ thống đang kiểm tra như XML Signature thay vì chữ ký query của binding.

Việc giải mã được XML không chứng minh chữ ký query đúng. Hai URL có thể cho XML trông giống nhau nhưng không tạo cùng chuỗi byte để xác minh chữ ký.

### 6.2. HTTP-POST

Trong POST binding thông thường, cần kiểm tra chữ ký XML theo cấu hình của thông điệp.

Các câu hỏi quan trọng:

1. Chính sách yêu cầu ký Response, Assertion hay thành phần nào khác?
2. Thành phần được ký có phải thành phần mà ứng dụng dùng để xác thực không?
3. Tham chiếu chữ ký có trỏ đúng ID không?
4. Khóa xác minh có đúng đối tác và đúng đợt luân chuyển không?
5. Thuật toán chữ ký, digest và canonicalization có được hai bên hỗ trợ không?
6. XML có bị sửa, thêm namespace hoặc thay đổi nội dung trên đường đi không?

Không dùng XML đã được chỉnh hoặc định dạng lại để tái hiện chữ ký mà không hiểu tác động. XML canonicalization có quy tắc cụ thể; không phải mọi thay đổi “chỉ để dễ đọc” đều vô hại.

Nếu có thông báo chi tiết về digest hoặc xác minh chữ ký, dùng nó để khoanh vùng. Tuy vậy, không suy ra một nguyên nhân duy nhất chỉ từ một thông báo tổng quát; cần đối chiếu dữ liệu gốc, khóa và cấu hình.

### 6.3. Không tin khóa tự khai báo trong thông điệp

Một phần tử `KeyInfo` có thể giúp lựa chọn khóa hoặc cung cấp thông tin, nhưng không được tự biến mọi khóa có mặt trong thông điệp thành trust anchor.

Bên nhận phải xác minh dựa trên khóa của đối tác đã được tin theo cấu hình hoặc mô hình metadata phù hợp. Nếu không, kẻ gửi có thể tự ký bằng khóa của mình rồi đính kèm khóa đó.

## 7. Kiểm tra sau một lần luân chuyển khóa

Lỗi chữ ký bắt đầu ngay sau rollover thường cần đối chiếu ba trạng thái:

```text
Khóa mà bên phát hành đang thật sự dùng để ký
        ↕
Khóa được metadata hiện tại công bố
        ↕
Khóa mà bên nhận đang thật sự dùng để xác minh
```

Ba trạng thái này có thể lệch nhau vì cache hoặc cập nhật không đồng bộ.

Một quy trình đối chiếu gồm:

1. Xác định fingerprint hoặc public key của thông điệp thử vừa được ký.
2. Đọc metadata mới từ nguồn được tin cậy.
3. Kiểm tra cấu hình và cache thực tế của bên nhận.
4. Xác nhận node khác có cùng trạng thái không.
5. Kiểm tra giai đoạn chồng lấn khóa cũ và mới theo kế hoạch.
6. Thử một lần đăng nhập mới và một thông điệp cũ trong phạm vi kiểm thử để đánh giá chính sách đã định.

Với Keycloak là IdP, cần xem cấu hình khóa của realm và khóa mà SAML thực tế đang sử dụng. Không suy ra chỉ từ tên một khóa trên giao diện.

Với Keycloak là broker SP, cần kiểm tra khóa xác minh IdP ngoài đã được nhập hoặc làm mới như thế nào. Việc đổi khóa tại IdP không tự chứng minh broker đã biết khóa mới.

Nếu khóa cũ bị lộ, không khôi phục khả năng tin khóa đó chỉ để đăng nhập hoạt động lại. Đây là tình huống xử lý sự cố khóa, cần thu hồi và cập nhật trust theo quy trình tương ứng.

## 8. Kiểm tra sai thời gian theo các mốc riêng biệt

Một thông điệp có thể chứa nhiều thời gian:

| Trường | Cần đọc với ý nghĩa nào? |
|---|---|
| `IssueInstant` | Thời điểm phát hành thông điệp tương ứng |
| Conditions `NotBefore` | Assertion chưa được dùng trước mốc này theo điều kiện đó |
| Conditions `NotOnOrAfter` | Từ mốc này assertion không còn hợp lệ theo điều kiện đó |
| SubjectConfirmationData `NotOnOrAfter` | Hạn của confirmation tương ứng |
| `AuthnInstant` | Thời điểm sự kiện xác thực được mô tả |
| `SessionNotOnOrAfter` | Giới hạn liên quan phiên được mô tả khi áp dụng |

Không lấy `SessionNotOnOrAfter` còn ở tương lai để chấp nhận một bearer confirmation đã hết hạn.

Nếu không xét dung sai, khoảng thời gian Conditions có ý nghĩa:

```text
NotBefore <= thời gian hiện tại < NotOnOrAfter
```

Tại đúng `NotOnOrAfter`, khoảng đó đã kết thúc.

### 8.1. Ghi đủ dữ liệu để tính lại

Một bản ghi chẩn đoán đã che dữ liệu có thể là:

```text
Node xác minh:                    kc-node-02
Thời gian nhận tại node, UTC:     2026-11-30T06:05:40Z
Conditions NotBefore:             2026-11-30T06:00:00Z
Conditions NotOnOrAfter:          2026-11-30T06:05:00Z
Confirmation NotOnOrAfter:        2026-11-30T06:05:00Z
Clock skew được cấu hình:         30 giây
```

Theo mô hình dung sai thông thường, thông điệp này vẫn nằm ngoài cửa sổ hết hạn đã được nới 30 giây. Cần xác minh đồng hồ và độ trễ, không kết luận rằng cứ có clock skew là response sẽ được chấp nhận.

Cách áp dụng skew cụ thể phải được kiểm tra với sản phẩm và phiên bản đang dùng.

### 8.2. Kiểm tra đồng hồ tại cả nơi phát hành và xác minh

Cần xác nhận:

- Các node dùng dịch vụ đồng bộ thời gian phù hợp.
- Không có một node lệch đáng kể so với các node còn lại.
- Log đang hiển thị UTC hay giờ địa phương.
- Công cụ không diễn giải `Z` thành giờ địa phương không có chuyển đổi.
- Máy chủ hoặc máy ảo không có vấn đề sau tạm dừng, khôi phục hoặc chuyển host.

Không chỉnh đồng hồ production để “khớp” một assertion. Sửa nguồn đồng bộ thời gian và quy trình hạ tầng theo thiết kế.

### 8.3. Kiểm tra độ trễ và thông điệp bị dùng lại

Thông điệp có thể trở nên quá cũ vì người dùng giữ trang trung gian lâu, mạng chậm, hàng đợi hoặc công cụ đang phát lại response cũ.

Hãy bắt đầu một luồng đăng nhập mới với dữ liệu thử. Không dùng lại một Response đã được xử lý rồi để đánh giá việc cấu hình thời gian vừa được sửa.

Nếu cần tăng clock skew, phải có số đo sai lệch và giới hạn được chấp thuận. Dung sai lớn mở rộng cửa sổ chấp nhận, không phải giải pháp thay thế đồng hồ chính xác.

## 9. Những lỗi trông giống chữ ký hoặc thời gian nhưng có nguyên nhân khác

### 9.1. Audience, Recipient hoặc Destination sai

Một SP có thể gói nhiều lỗi xác minh thành cùng một thông báo chung. Cần đọc thêm:

```text
Issuer      ↔ IdP Entity ID tin cậy
Audience    ↔ SP Entity ID
Recipient   ↔ ACS được phép cho confirmation
Destination ↔ endpoint nhận theo thông điệp
```

Đổi hostname, reverse proxy hoặc metadata có thể làm các giá trị sai dù khóa ký và đồng hồ đều đúng.

### 9.2. Không liên hệ được AuthnRequest

`InResponseTo` không khớp, request đã hết thời gian chờ hoặc trạng thái trình duyệt bị mất có thể dẫn đến lỗi sau xác thực.

Cần kiểm tra pending request, phiên trình duyệt, cookie, điều phối node và chính sách correlation. Không sửa bằng cách mặc định chấp nhận mọi response không có request tương ứng.

### 9.3. Replay protection

Một response được gửi lại có thể bị từ chối dù vẫn còn trong thời hạn. Đây có thể là hành vi đúng của cơ chế chống phát lại.

Hãy phân biệt một lỗi trong luồng mới với việc người kiểm thử bấm gửi lại cùng form hoặc dùng bản capture cũ. Với cụm, xác nhận cơ chế chống replay và trạng thái request hoạt động đúng giữa các node.

### 9.4. Sai cách giải mã binding

Redirect thường dùng chuỗi DEFLATE, Base64 và URL encoding. POST thông thường mang Base64 XML trong form mà không dùng bước DEFLATE của Redirect.

Nếu công cụ chẩn đoán áp dụng sai chuỗi giải mã, nó có thể báo dữ liệu hỏng trong khi thông điệp gốc hợp lệ. Giải mã vận chuyển và xác minh chữ ký là hai công đoạn khác nhau.

## 10. Sửa lỗi bằng một thay đổi có căn cứ

Một chu kỳ xử lý nên có cấu trúc:

```text
Giả thuyết cụ thể
  → bằng chứng xác nhận hoặc bác bỏ
  → một thay đổi cấu hình phù hợp
  → luồng đăng nhập mới
  → kiểm tra thành công và từ chối
  → ghi lại kết quả
```

Ví dụ:

```text
Giả thuyết:
SP vẫn dùng khóa ký cũ sau rollover Keycloak.

Bằng chứng:
Thông điệp thử được ký bằng khóa mới; metadata hiện tại có khóa mới;
SP chỉ đang tin fingerprint khóa cũ.

Thay đổi:
Cập nhật trust theo metadata được xác thực và kế hoạch rollover.

Xác minh:
Thông điệp mới hợp lệ được chấp nhận;
thông điệp ký bằng khóa không được tin vẫn bị từ chối.
```

Không cần đồng thời đổi ACS, đổi binding, tăng skew và tắt kiểm tra chữ ký khi bằng chứng chỉ ra một vấn đề khóa. Thay nhiều yếu tố sẽ làm mất khả năng xác định điều gì đã giải quyết nguyên nhân.

Với thay đổi có tác động nhiều SP, cần phối hợp chủ sở hữu và kiểm tra nhóm đại diện trước khi triển khai rộng.

## 11. Bộ kiểm tra sau khi khắc phục

Đăng nhập thành công một lần là điều kiện cần nhưng chưa đủ. Cần xác nhận hệ thống còn từ chối đúng những trường hợp không hợp lệ.

| Nhóm | Kiểm tra cần thực hiện |
|---|---|
| Metadata | Nguồn đúng, Entity ID đúng, endpoint đúng, khóa đúng và cơ chế cập nhật rõ ràng |
| Chữ ký | Thông điệp hợp lệ được nhận; khóa không tin hoặc chữ ký sai bị từ chối |
| Thuật toán | Thuật toán được phép hoạt động; thuật toán ngoài chính sách không được chấp nhận |
| Thời gian | Còn hạn được nhận; trước hạn hoặc hết hạn ngoài dung sai bị từ chối |
| Endpoint | ACS, Recipient và Destination đúng; đích ngoài phạm vi không được dùng |
| Correlation | Response khớp request đang chờ theo luồng; request sai hoặc đã dùng không tạo phiên ngoài chính sách |
| Cụm | Các node có cùng trust, thời gian phù hợp và trạng thái liên quan được điều phối đúng |
| Vận hành | Log không lộ bí mật; mức debug tạm thời đã được đưa về chính sách |

Khi thử điều kiện không hợp lệ, sử dụng môi trường và công cụ được phép. Sửa XML đã ký rồi thấy bị từ chối chỉ có thể đang kiểm tra chữ ký hỏng; chưa chứng minh một ràng buộc khác như Audience hoặc thời gian được kiểm thử độc lập.

Không đưa private key thật cho người chẩn đoán chỉ để họ “thử ký lại”. Môi trường thử cần có khóa và tài khoản riêng theo phạm vi cho phép.

## 12. Quy tắc phục hồi và kết thúc sự cố

Nếu thay đổi không đạt mục tiêu, phục hồi theo trạng thái đã biết và được kiểm tra. Bản phục hồi phải xét cả cấu hình, metadata hoặc cache liên quan; chỉ trả lại một trường trên giao diện có thể chưa khôi phục toàn bộ trạng thái.

Phương án quay lại chỉ phù hợp khi trạng thái cũ vẫn đáp ứng yêu cầu an ninh. Không quay lại tin khóa bị lộ hoặc mở một ACS không còn được kiểm soát.

Khi kết thúc, ghi nhận:

- Nguyên nhân được xác nhận và phạm vi ảnh hưởng.
- Giá trị hoặc thành phần đã thay đổi.
- Bằng chứng kiểm tra sau sửa, bao gồm từ chối thông điệp không hợp lệ.
- Ảnh hưởng đến người dùng và phiên nếu có.
- Việc thu hồi quyền tạm thời, dọn dữ liệu chẩn đoán và khôi phục mức log.
- Thay đổi theo dõi cần thiết để phát hiện sớm lần sau.

Các cảnh báo có thể tập trung vào lỗi tải metadata, lỗi chữ ký tăng đột biến, lỗi thời gian theo node hoặc khóa sắp đến hạn trong kế hoạch vòng đời. Không ghi toàn bộ response vào hệ thống giám sát chỉ để có nhiều dữ liệu hơn.

## 13. Bảng tra nhanh theo biểu hiện

| Biểu hiện | Kiểm tra đầu tiên | Điều không nên làm |
|---|---|---|
| Metadata URL mở được nhưng import lỗi | Body thực tế, XML, vai trò và EntityDescriptor đúng | Tin rằng HTTP 200 đồng nghĩa metadata hợp lệ |
| Lỗi TLS khi tải metadata | CA, hostname, thời hạn và đường mạng từ máy tiêu thụ | Bỏ xác minh TLS |
| Lỗi chữ ký ngay sau đổi khóa | Khóa đang ký, metadata hiện tại, trust hoặc cache bên nhận | Tin mọi khóa do thông điệp tự cung cấp |
| Redirect đọc XML được nhưng signature sai | Chuỗi query gốc, encoding và proxy | Chỉ kiểm tra nội dung XML đã giải mã |
| POST signature sai sau xử lý trung gian | XML gốc, phần được ký và biến đổi nội dung | Dùng bản XML đã chỉnh để kết luận chữ ký gốc sai |
| Assertion not yet valid | NotBefore, thời gian UTC tại các node và skew | Tăng tuổi thọ tùy ý |
| Assertion expired | NotOnOrAfter của cả Conditions và confirmation | Dùng SessionNotOnOrAfter để bỏ qua hạn assertion |
| Lỗi ngẫu nhiên qua load balancer | Node, đồng hồ, trust, cache và correlation | Cho rằng hệ thống chung cấu hình thì mọi node giống nhau |
| Chỉ lỗi khi gửi lại response | Replay và request đã tiêu thụ | Tắt chống replay |

## 14. Bài tập điều tra

Sau khi Keycloak đổi khóa ký SAML, một SP bắt đầu báo “invalid response”. Metadata trên URL công khai đã có khóa mới. Người vận hành SP nói đã nhập metadata từ sáu tháng trước. Đồng thời, log cho thấy chỉ một node SP có lỗi “assertion expired”; đồng hồ node đó đi trước 95 giây so với nguồn thời gian của tổ chức.

Hãy xây dựng kế hoạch xử lý với các nội dung:

1. Tách ít nhất hai giả thuyết độc lập thay vì gộp thành một lỗi chung.
2. Nêu bằng chứng cần có để xác nhận khóa mà SP thực sự đang dùng.
3. Giải thích vì sao metadata mới trên URL chưa chứng minh SP đã cập nhật trust.
4. Nêu cách kiểm tra thời gian mà không tăng skew tùy ý.
5. Xác định những kiểm thử cần chạy trên mọi node sau sửa.
6. Mô tả cách chứng minh chữ ký sai và assertion hết hạn vẫn bị từ chối.
7. Nêu dữ liệu nào không nên đưa vào ticket và cách kết thúc mức debug tạm thời.

Một quy trình đạt yêu cầu phải chỉ ra được nguyên nhân bằng bằng chứng và giữ nguyên các ràng buộc an toàn trong suốt quá trình khắc phục. Mục tiêu là khôi phục một luồng SAML đúng và có thể quan sát, chứ không chỉ làm thông báo lỗi biến mất.