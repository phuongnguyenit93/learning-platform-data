# Loại bỏ header nhận dạng chứng chỉ do máy khách ngoài tự gửi qua proxy

Khi một proxy kết thúc kết nối TLS thay cho dịch vụ phía sau, proxy có thể xác minh chứng chỉ máy khách rồi chuyển thông tin danh tính đã xác thực tới dịch vụ nội bộ qua HTTP header. Cách làm này hữu ích vì dịch vụ phía sau không trực tiếp nhìn thấy bắt tay TLS ban đầu. Tuy nhiên, nếu proxy giữ nguyên header nhận dạng do máy khách gửi từ Internet, kẻ gọi có thể tự khai một danh tính khác và đánh lừa dịch vụ phía sau.

Nguyên tắc cốt lõi là **mọi header mang danh tính chứng chỉ từ phía máy khách bên ngoài đều phải được coi là dữ liệu không tin cậy**. Proxy tại ranh giới tin cậy phải loại bỏ các header đó trước khi xử lý yêu cầu, xác minh chứng chỉ thực sự trên kết nối TLS, rồi tự tạo một assertion danh tính mới theo định dạng được quy định. Dịch vụ phía sau chỉ được tin assertion nhận từ proxy đã xác thực qua một kênh được bảo vệ.

Bài học này giải thích rủi ro giả mạo header, quy trình loại bỏ và tạo lại header, cách bảo vệ đường truyền proxy–backend, xử lý nhiều proxy và kiểm thử. Nội dung thuộc phạm vi security chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Vì sao proxy chuyển thông tin chứng chỉ qua header?

Trong kiến trúc reverse proxy, load balancer hoặc API gateway, TLS thường kết thúc tại thành phần biên. Thành phần này nhận kết nối từ máy khách, thực hiện bắt tay TLS, xác minh chứng chỉ nếu mTLS được yêu cầu, sau đó chuyển yêu cầu HTTP tới dịch vụ nội bộ.

Dịch vụ phía sau chỉ nhận kết nối từ proxy. Nó không trực tiếp thấy chứng chỉ máy khách trong bắt tay TLS gốc. Để dịch vụ có thể biết principal nào đã được proxy xác thực, proxy có thể chuyển một số thuộc tính qua header, ví dụ:

- Một header chứa thông tin chứng chỉ đã xác minh, chẳng hạn `X-Client-Cert`.
- Một header chứa danh tính hoặc thuộc tính được trích xuất, chẳng hạn `X-Client-Subject` hoặc `X-Client-Verify`.
- Một header theo quy ước phổ biến như `X-Forwarded-Client-Cert` (XFCC), nếu hai bên đã thống nhất định dạng và chính sách.

Các tên trên chỉ là ví dụ. Không có tên header nào tự làm cho giá trị trở nên đáng tin. Header là dữ liệu HTTP; độ tin cậy đến từ thành phần tạo nó, cách loại bỏ dữ liệu đầu vào, xác thực proxy gửi và bảo vệ kênh tới backend.

```text
Máy khách bên ngoài
       │
       │ TLS / mTLS
       ▼
┌───────────────────────────────┐
│ Proxy tại ranh giới tin cậy    │
│                               │
│ 1. Xóa header danh tính đầu vào│
│ 2. Xác minh chứng chỉ TLS      │
│ 3. Tạo assertion mới           │
└───────────────┬───────────────┘
                │
                │ Kênh proxy–backend được xác thực
                │ Header do proxy tự tạo
                ▼
       Dịch vụ phía sau
                │
                ▼
       Ánh xạ principal
       và kiểm tra quyền
```

Nếu proxy không yêu cầu chứng chỉ máy khách, nó không được tự tạo một assertion nói rằng máy khách đã được xác thực bằng chứng chỉ. Nếu mTLS là bắt buộc, kết nối thiếu chứng chỉ hoặc có chứng chỉ không hợp lệ phải bị xử lý theo chính sách từ chối.

## 2. Rủi ro khi giữ nguyên header do máy khách gửi

HTTP cho phép máy khách gửi các header tùy ý trong yêu cầu. Vì vậy, một máy khách có thể tự thêm header trông giống thông tin do proxy tạo:

```http
GET /private/report HTTP/1.1
Host: service.example
X-Client-Verify: SUCCESS
X-Client-Subject: CN=trusted-operator
X-Forwarded-Client-Cert: Subject="CN=trusted-operator";URI=spiffe://example.org/admin
```

Nếu proxy chuyển nguyên các header này tới backend, dịch vụ có thể hiểu nhầm rằng proxy đã xác minh chứng chỉ và xác nhận danh tính `trusted-operator`. Kẻ gọi không cần sở hữu chứng chỉ tương ứng; chỉ cần tự gửi chuỗi header.

Những hậu quả có thể xảy ra:

- **Giả mạo principal:** máy khách tự nhận là một dịch vụ hoặc người dùng khác.
- **Vượt qua mTLS:** backend tin một header `SUCCESS` dù proxy không hề xác minh chứng chỉ.
- **Nâng quyền:** máy khách khai một Subject, SAN hoặc nhóm đặc quyền để được ánh xạ vào principal có quyền cao.
- **Nhầm lẫn giữa các lớp proxy:** một proxy phía sau không biết header đến từ proxy tin cậy hay từ máy khách ban đầu.
- **Lỗi khi xử lý header trùng:** một thành phần đọc giá trị đầu tiên, thành phần khác đọc giá trị cuối hoặc ghép nhiều giá trị, dẫn tới quyết định không nhất quán.
- **Rò rỉ dữ liệu định danh:** chứng chỉ hoặc Subject DN chứa thông tin cá nhân bị chuyển tới nơi không cần biết.

Đây là lỗi ranh giới tin cậy. Một dịch vụ có thể xác minh đúng chuỗi chứng chỉ của proxy nhưng vẫn bị giả mạo danh tính máy khách nếu nó tin header mà proxy chuyển tiếp không an toàn.

## 3. Quy tắc bắt buộc: xóa header không tin cậy trước khi tạo header tin cậy

Proxy biên phải loại bỏ các header nhận dạng chứng chỉ do máy khách gửi trước khi chuyển yêu cầu vào miền nội bộ. Sau đó, nếu và chỉ nếu chứng chỉ trên kết nối TLS đã được xác minh thành công theo chính sách, proxy mới tạo header chuẩn của riêng nó.

Trình tự an toàn:

1. Nhận yêu cầu từ kết nối bên ngoài.
2. Xóa mọi header dành riêng cho danh tính chứng chỉ hoặc trạng thái xác minh mà máy khách có thể tự cung cấp.
3. Thực hiện xác thực TLS/mTLS trên kết nối thực tế.
4. Kiểm tra kết quả xác minh chứng chỉ và chính sách: chuỗi, trust anchor, thời hạn, thu hồi, mục đích, định danh và bằng chứng sở hữu khóa.
5. Nếu hợp lệ, tạo một tập header mới từ kết quả xác minh của chính proxy.
6. Nếu không hợp lệ hoặc không có chứng chỉ trong chế độ bắt buộc, từ chối kết nối hoặc yêu cầu theo chính sách; không chuyển tiếp giá trị do máy khách tự khai.
7. Gửi yêu cầu tới backend qua kênh chỉ cho phép proxy tin cậy.

```text
Yêu cầu từ bên ngoài
        │
        ▼
Xóa toàn bộ header danh tính có thể bị giả mạo
        │
        ▼
Xác minh chứng chỉ trên kết nối TLS thực tế
        │
        ├─ Không đạt ──> Từ chối / không tạo assertion
        │
        └─ Đạt
             │
             ▼
      Tạo header chuẩn từ kết quả xác minh
             │
             ▼
      Chuyển tiếp qua kênh tin cậy
```

Không nên chỉ xóa header khi giá trị của nó có vẻ đáng ngờ. Máy khách có thể gửi tên header khác chữ hoa/chữ thường, nhiều header cùng tên hoặc các biến thể được thành phần trung gian chuẩn hóa. Hãy dùng danh sách header được quản trị và quy tắc xử lý HTTP nhất quán.

## 4. Xác định header nào phải bị loại bỏ

Tổ chức cần lập danh sách đầy đủ các header có thể mang danh tính chứng chỉ hoặc trạng thái xác thực. Danh sách này phải khớp với cấu hình của proxy và backend.

Những tên có thể gặp gồm:

| Header ví dụ | Nội dung có thể biểu diễn | Rủi ro nếu tin từ máy khách |
|---|---|---|
| `X-Client-Cert` | Chứng chỉ PEM, DER được mã hóa hoặc biểu diễn khác | Máy khách tự gửi chứng chỉ của người khác hoặc chứng chỉ giả |
| `X-Client-Subject` | Subject DN hoặc CN | Giả mạo tên principal |
| `X-Client-Issuer` | Issuer DN hoặc CA | Giả mạo miền tin cậy hoặc CA phát hành |
| `X-Client-Verify` | Trạng thái như `SUCCESS`, `FAILED` | Tự khai rằng proxy đã xác minh thành công |
| `X-Client-Fingerprint` | Fingerprint chứng chỉ | Tự nhận một chứng chỉ đã đăng ký |
| `X-Forwarded-Client-Cert` | Thông tin chứng chỉ theo định dạng chuyển tiếp | Giả mạo thông tin XFCC hoặc chèn giá trị bổ sung |
| Header riêng của tổ chức | Principal ID, SAN, nhóm hoặc thuộc tính đã xác minh | Giả mạo principal hoặc thuộc tính cấp quyền |

Danh sách thực tế cần dựa trên mọi header mà backend hoặc thư viện phía sau đang đọc. Không được chỉ xóa các tên được ghi trong tài liệu nếu còn alias, header cũ hoặc header tùy biến đang được ứng dụng sử dụng.

HTTP không phân biệt chữ hoa/chữ thường trong tên field. Việc lọc cần áp dụng theo quy tắc không phân biệt chữ hoa/chữ thường, kể cả khi proxy chuyển header sang dạng chuẩn hóa khác. Cần xử lý cả header lặp và cách ghép nhiều giá trị.

## 5. Không chỉ xóa một giá trị: xử lý header trùng và biến thể

Một số proxy, máy chủ HTTP hoặc thư viện có thể giữ nhiều field cùng tên, ghép chúng thành một chuỗi phân tách bằng dấu phẩy, hoặc chọn một giá trị theo thứ tự. Nếu lớp biên xóa một biến thể nhưng lớp sau vẫn nhìn thấy giá trị khác, danh tính giả mạo có thể lọt qua.

Các trường hợp cần kiểm soát:

- Header cùng tên xuất hiện nhiều lần.
- Header có khác biệt chữ hoa/chữ thường.
- Các alias hoặc tên cũ cùng biểu diễn một thuộc tính.
- Giá trị chứa dấu phẩy, dấu chấm phẩy hoặc ký tự escape có thể bị hiểu khác nhau.
- Proxy đầu tiên xóa header nhưng proxy kế tiếp nối thêm giá trị từ một nguồn khác.
- HTTP/2 hoặc HTTP/3 được chuyển đổi sang HTTP/1.1 và cách biểu diễn field thay đổi.
- Một thành phần chuẩn hóa tên header trước khi lọc, thành phần khác lọc trước khi chuẩn hóa.

Thiết kế an toàn nên có một quy tắc chuẩn duy nhất:

1. Phân tích header theo đúng giao thức HTTP tại ranh giới.
2. Xác định header danh tính theo phép so sánh tên không phân biệt chữ hoa/chữ thường.
3. Loại bỏ tất cả lần xuất hiện và mọi alias được quy định.
4. Không ghép giá trị không tin cậy vào header do proxy tạo.
5. Chỉ thêm đúng một giá trị chuẩn theo định dạng đã định nghĩa.
6. Backend từ chối header trùng, sai định dạng hoặc không đúng nguồn thay vì tự chọn một giá trị.

Nếu một proxy không thể bảo đảm việc xóa tất cả biến thể trước khi chuyển tiếp, không nên dùng header đó làm căn cứ xác thực ở backend.

## 6. Chỉ tạo assertion sau khi proxy xác minh chứng chỉ thật

Proxy chỉ được tạo thông tin danh tính từ kết quả bắt tay TLS của chính kết nối đang xử lý. Không lấy giá trị từ header bên ngoài, query parameter, cookie hoặc trường trong payload làm bằng chứng rằng chứng chỉ đã được xác minh.

Khi mTLS được yêu cầu, proxy cần kiểm tra theo chính sách:

- Chứng chỉ máy khách có được gửi trong bắt tay không?
- Đường dẫn có nối tới trust anchor được chấp nhận không?
- Chữ ký, thời hạn và các ràng buộc CA có hợp lệ không?
- Chứng chỉ có bị thu hồi theo chính sách không?
- EKU và Key Usage có phù hợp với xác thực máy khách không?
- Định danh được chọn từ SAN hoặc hồ sơ được phê duyệt có khớp principal mong đợi không?
- Máy khách có chứng minh quyền kiểm soát khóa riêng tương ứng trong phiên bắt tay không?

Chỉ sau khi các điều kiện bắt buộc đạt, proxy mới đánh dấu trạng thái xác minh thành công hoặc tạo assertion principal. Nếu proxy cho phép kết nối không có chứng chỉ, nó phải phân biệt rõ trạng thái không xác thực bằng chứng chỉ với trạng thái đã xác thực. Không được đặt `X-Client-Verify: SUCCESS` cho một kết nối chỉ vì TLS mã hóa đã thiết lập thành công.

TLS có thể mã hóa kết nối mà không dùng chứng chỉ máy khách. Vì vậy, “TLS handshake thành công” và “client certificate được xác minh thành công” là hai trạng thái khác nhau.

## 7. Chuyển tiếp danh tính tối thiểu cần thiết

Proxy không nhất thiết phải chuyển toàn bộ chứng chỉ PEM hoặc Subject DN tới backend. Nên chỉ chuyển những thuộc tính mà dịch vụ cần cho ánh xạ principal và quyết định quyền.

Một assertion nội bộ có thể gồm:

| Thuộc tính | Mục đích |
|---|---|
| `principal_id` | Định danh ổn định đã được proxy hoặc hệ thống danh tính ánh xạ |
| `issuer_id` | Namespace CA hoặc issuer đã được xác minh |
| `certificate_fingerprint` | Tham chiếu tới chứng chỉ cụ thể khi cần kiểm toán hoặc thu hồi |
| `spki_fingerprint` | Tham chiếu khóa công khai nếu chính sách cần theo dõi thay khóa |
| `auth_method` | Cho biết danh tính được xác minh bằng client certificate/mTLS |
| `auth_time` | Thời điểm xác thực chứng chỉ |
| `verification_status` | Kết quả xác minh theo trạng thái được định nghĩa rõ |
| `audience` hoặc service target | Dịch vụ hoặc miền mà assertion được phép sử dụng |

Đây là ví dụ về nội dung, không phải định dạng bắt buộc. Cần tránh chuyển thuộc tính nhạy cảm không cần thiết, đặc biệt khi Subject DN chứa tên cá nhân, địa chỉ email hoặc thông tin nội bộ. Không bao giờ chuyển khóa riêng qua header.

Nếu backend cần toàn bộ chứng chỉ để thực hiện một kiểm tra bổ sung, proxy có thể chuyển chứng chỉ công khai đã xác minh theo một định dạng chuẩn hóa và giới hạn kích thước. Backend vẫn phải xác minh rằng request đến từ proxy tin cậy và chứng chỉ đó gắn với kết quả xác thực của kết nối gốc; chỉ parse được chứng chỉ không chứng minh máy khách đã sở hữu khóa riêng.

## 8. Bảo vệ kênh từ proxy tới backend

Xóa header đầu vào và tạo header mới chỉ giải quyết một nửa vấn đề. Backend còn phải xác minh rằng bên gửi header thực sự là proxy được phép tạo assertion.

Các biện pháp cần phối hợp:

- **mTLS giữa proxy và backend:** backend xác minh chứng chỉ của proxy; proxy xác minh chứng chỉ backend theo chính sách.
- **Giới hạn đường mạng:** backend chỉ nhận kết nối từ proxy hoặc mạng dịch vụ được phép; không công khai trực tiếp cổng backend nếu thiết kế yêu cầu đi qua proxy.
- **Danh tính proxy riêng:** chỉ cấp quyền tạo assertion cho các proxy được quản trị; không dùng một danh tính chung cho mọi thành phần không liên quan.
- **Phân quyền tại backend:** backend chỉ tin header danh tính trên kết nối có principal proxy phù hợp.
- **Bảo vệ tính toàn vẹn:** nếu assertion đi qua nhiều miền hoặc không thể dựa hoàn toàn vào kênh TLS, cân nhắc assertion có chữ ký hoặc cơ chế token ràng buộc audience, thời hạn và issuer.
- **Quản lý chứng chỉ proxy:** gia hạn, thay khóa, thu hồi và cập nhật trust store theo vòng đời.

Nếu backend có thể được truy cập trực tiếp bởi máy khách, kẻ tấn công có thể bỏ qua proxy và gửi header giả trực tiếp. Vì vậy, chỉ lọc header ở proxy không đủ nếu backend không xác thực nguồn kết nối và không giới hạn đường truy cập.

## 9. Khi có nhiều proxy hoặc nhiều tầng gateway

Một yêu cầu có thể đi qua CDN, load balancer, reverse proxy, API gateway và dịch vụ nội bộ. Mỗi tầng cần biết header nào được phép nhận, header nào phải xóa và proxy nào được tin cậy.

Ví dụ:

```text
Máy khách
   │
   ▼
Proxy biên (kết thúc mTLS)
   │  xóa header ngoài, xác minh chứng chỉ,
   │  tạo assertion nội bộ
   ▼
Gateway nội bộ
   │  xác minh proxy trước, chỉ giữ assertion
   │  nếu nguồn nằm trong trust chain cấu hình
   ▼
Backend
      xác minh gateway và kiểm tra assertion
```

Các quy tắc cho chuỗi proxy:

1. Xác định rõ proxy nào kết thúc TLS và thực hiện xác minh chứng chỉ máy khách.
2. Chỉ proxy đó hoặc một dịch vụ danh tính được ủy quyền mới được tạo assertion gốc.
3. Mỗi proxy kế tiếp phải xác thực proxy gửi trước khi tin assertion được chuyển tiếp.
4. Không coi mọi địa chỉ IP nội bộ là nguồn đáng tin nếu mạng nội bộ có nhiều workload hoặc người dùng khác nhau.
5. Quy định rõ proxy nào được phép thêm, xóa hoặc chuyển tiếp từng header.
6. Tránh để một proxy không tin cậy nối thêm giá trị vào assertion đã có.
7. Giới hạn số hop và xác định cách diễn giải chuỗi proxy; không dùng chuỗi `X-Forwarded-*` tùy ý làm bằng chứng duy nhất.

Nếu không thể xác minh nguồn của assertion qua từng hop, cần loại bỏ assertion đó và yêu cầu xác thực lại tại ranh giới có thẩm quyền.

## 10. Phân biệt header danh tính với header địa chỉ chuyển tiếp

Các header như `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host` hoặc `X-Forwarded-Proto` thường mô tả thông tin đường đi của yêu cầu. Chúng cũng có thể bị máy khách giả mạo nếu proxy không xóa và tạo lại theo quy tắc tin cậy.

Header địa chỉ chuyển tiếp và header danh tính chứng chỉ có mục đích khác nhau:

| Nhóm header | Ví dụ | Ý nghĩa | Cách tin cậy |
|---|---|---|---|
| Địa chỉ nguồn chuyển tiếp | `X-Forwarded-For`, `Forwarded` | Địa chỉ hoặc hop của yêu cầu | Chỉ tin các giá trị do proxy được cấu hình thêm theo số hop/chuỗi tin cậy |
| Host/giao thức bên ngoài | `X-Forwarded-Host`, `X-Forwarded-Proto` | Host hoặc scheme mà máy khách ban đầu dùng | Proxy biên phải chuẩn hóa và ghi đè theo kết nối thực tế |
| Danh tính chứng chỉ | `X-Forwarded-Client-Cert`, `X-Client-Subject` | Danh tính hoặc chứng chỉ đã xác minh | Chỉ tin khi được proxy có thẩm quyền tạo sau xác minh mTLS và backend xác thực proxy |
| Trạng thái xác minh | `X-Client-Verify` | Kết quả xác minh chứng chỉ | Không nhận giá trị từ máy khách; chỉ do thành phần xác minh tạo |

Không nên dùng `X-Forwarded-For` để xác định danh tính người dùng hoặc dịch vụ. Địa chỉ IP có thể thay đổi, dùng chung hoặc đi qua NAT; nó không thay thế bằng chứng sở hữu khóa riêng của chứng chỉ.

## 11. Chuẩn hóa và phân tích giá trị header an toàn

Sau khi proxy tạo header, backend vẫn cần parse giá trị theo một định dạng được tài liệu hóa. Các chuỗi Subject DN, PEM hoặc XFCC có thể chứa ký tự đặc biệt, dấu phân tách và giá trị được escape. Nếu hai thành phần diễn giải khác nhau, cùng một header có thể tạo ra hai principal khác nhau.

Các nguyên tắc:

- Chọn một định dạng duy nhất và quy định rõ encoding, escape, thứ tự trường và cách biểu diễn giá trị trống.
- Không phân tích DN bằng cách tách chuỗi theo dấu phẩy đơn giản; dùng bộ xử lý X.509/X.500 phù hợp nếu thực sự cần DN.
- Không tin CN đơn lẻ làm principal nếu chính sách định danh yêu cầu SAN URI hoặc định danh khác.
- Giới hạn kích thước header và số lượng thuộc tính để tránh tiêu tốn tài nguyên.
- Từ chối giá trị trùng lặp, sai cấu trúc, bị cắt ngắn hoặc có nhiều cách diễn giải.
- Không ghép nhiều giá trị từ các nguồn khác nhau thành một danh tính tổng hợp.
- Nếu dùng fingerprint, xác định rõ thuật toán băm và dữ liệu được băm, ví dụ toàn bộ chứng chỉ DER hay SPKI.
- Nếu dùng principal ID, xác minh nó thuộc issuer và miền dịch vụ được phép.

Backend không nên tự quyết định rằng một header “trông giống XFCC” là đáng tin. Nó cần xác minh peer proxy, định dạng assertion và phạm vi audience trước khi dùng giá trị để ánh xạ principal.

## 12. Khi nào nên để backend tự xác minh chứng chỉ?

Chuyển danh tính qua header không phải lựa chọn duy nhất. Có hai kiến trúc thường gặp:

### 12.1. TLS passthrough hoặc xác minh TLS tại backend

Proxy chuyển tiếp kết nối TLS tới backend mà không kết thúc TLS. Backend trực tiếp thực hiện bắt tay và xác minh chứng chỉ máy khách. Trong mô hình này, backend nhận bằng chứng từ chính kết nối TLS và không cần tin một header mô tả chứng chỉ.

Ưu điểm là ranh giới xác thực nằm tại dịch vụ cần dùng danh tính. Hạn chế là proxy khó đọc nội dung HTTP, áp dụng một số chính sách lớp ứng dụng hoặc chia sẻ một điểm kết thúc TLS chung. Kiến trúc còn phụ thuộc khả năng passthrough và yêu cầu vận hành.

### 12.2. TLS termination tại proxy và chuyển assertion

Proxy kết thúc TLS, xác minh chứng chỉ rồi chuyển một assertion danh tính qua kênh proxy–backend được bảo vệ. Mô hình này phù hợp khi cần tập trung TLS hoặc dùng gateway chung, nhưng yêu cầu quản lý chặt việc xóa header, tạo assertion, xác thực proxy và bảo vệ đường truyền nội bộ.

| Tiêu chí | Backend tự xác minh TLS | Proxy xác minh rồi chuyển assertion |
|---|---|---|
| Thành phần xác minh chứng chỉ máy khách | Backend | Proxy biên |
| Bằng chứng danh tính tới backend | Bắt tay TLS trực tiếp | Assertion do proxy tạo |
| Rủi ro giả mạo header | Thấp hơn vì không dùng header làm bằng chứng gốc | Cần loại bỏ header ngoài và xác thực proxy |
| Quản lý TLS | Có thể phân tán tới nhiều backend | Tập trung tại proxy/gateway |
| Yêu cầu bảo vệ nội bộ | Bảo vệ kết nối TLS trực tiếp | Bảo vệ proxy–backend và assertion |

Không có lựa chọn nào tự động an toàn nếu cấu hình sai. Cần đặt ranh giới xác minh tại nơi có thể bảo đảm nguồn gốc, toàn vẹn và chính sách của danh tính.

## 13. Xử lý kết nối không có chứng chỉ hoặc xác minh thất bại

Một số proxy cho phép TLS mà không yêu cầu chứng chỉ máy khách, hoặc có chế độ xác minh tùy chọn. Điều này cần được thể hiện rõ trong assertion và chính sách backend.

Các trạng thái nên phân biệt:

- `authenticated`: chứng chỉ máy khách đã được xác minh theo chính sách.
- `no-client-certificate`: kết nối không cung cấp chứng chỉ máy khách.
- `verification-failed`: có chứng chỉ nhưng xác minh thất bại.
- `not-required`: endpoint không yêu cầu xác thực máy khách bằng chứng chỉ.

Tên trạng thái thực tế có thể khác, nhưng không nên gộp các trường hợp này thành một giá trị chung như `SUCCESS` hoặc để header vắng mặt mang nhiều nghĩa không rõ ràng.

Nếu endpoint yêu cầu mTLS, `no-client-certificate` và `verification-failed` phải dẫn tới từ chối theo chính sách. Nếu endpoint cho phép truy cập không có chứng chỉ, backend phải coi principal là chưa được xác thực bằng chứng chỉ và chỉ cấp những quyền công khai hoặc quyền được quy định riêng. Không được giữ lại header danh tính do máy khách gửi để lấp chỗ trống.

## 14. Ràng buộc assertion với đúng dịch vụ và thời điểm

Một assertion danh tính không nên được tái sử dụng tùy ý giữa các dịch vụ. Nếu header do proxy tạo cho backend A bị chuyển sang backend B, backend B có thể hiểu nhầm assertion đó được cấp cho mình.

Để giảm rủi ro:

- Ràng buộc assertion với audience hoặc tên dịch vụ đích.
- Bao gồm thời điểm xác thực hoặc thời hạn ngắn nếu assertion được lưu hoặc tái sử dụng.
- Giới hạn assertion trong một request hoặc một kết nối nội bộ theo thiết kế.
- Không cho phép máy khách chuyển assertion giữa tenant, môi trường hoặc endpoint.
- Nếu dùng token/assertion có chữ ký, xác minh issuer, audience, thời hạn, thuật toán và trạng thái khóa ký.
- Nếu chỉ dùng header trên kênh mTLS nội bộ, bảo đảm backend kiểm tra danh tính peer proxy và proxy chỉ có quyền gửi tới đúng dịch vụ.

Thay chứng chỉ máy khách, thu hồi chứng chỉ hoặc thay đổi principal cần được phản ánh vào chính sách assertion. Không nên để một header cache hoặc token nội bộ tồn tại lâu hơn mức mà chính sách danh tính cho phép.

## 15. Xử lý dữ liệu chứng chỉ và quyền riêng tư

Toàn bộ chứng chỉ công khai không phải bí mật như khóa riêng, nhưng có thể chứa dữ liệu nhận diện cá nhân, tên nội bộ, email, cấu trúc tổ chức hoặc thông tin hệ thống. Chuyển nguyên chứng chỉ trong header tới nhiều dịch vụ làm tăng phạm vi lộ thông tin và kích thước yêu cầu.

Nên áp dụng nguyên tắc tối thiểu:

- Chỉ chuyển principal ID hoặc thuộc tính cần cho backend.
- Không chuyển Subject DN đầy đủ nếu backend chỉ cần một định danh ổn định.
- Không chuyển khóa riêng, mật khẩu, token bí mật hoặc dữ liệu xác thực có thể tái sử dụng.
- Hạn chế log giá trị header đầy đủ; ưu tiên ghi principal ID, issuer ID và fingerprint khi cần điều tra.
- Giới hạn quyền đọc log vì thông tin chứng chỉ có thể tiết lộ cấu trúc nội bộ.
- Đặt giới hạn kích thước header và từ chối chứng chỉ/giá trị vượt giới hạn theo chính sách.
- Xác định thời hạn lưu giữ và mục đích xử lý dữ liệu định danh.

## 16. Kiểm thử khả năng chống giả mạo header

Kiểm thử cần chứng minh rằng máy khách không thể tự quyết định danh tính mà backend nhìn thấy. Không chỉ kiểm tra trường hợp thành công với một chứng chỉ hợp lệ.

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Máy khách gửi `X-Client-Verify: SUCCESS` nhưng không có chứng chỉ | Proxy xóa header; backend không coi là đã xác thực |
| Máy khách gửi Subject DN của principal quản trị | Header bị xóa; principal chỉ được tạo từ chứng chỉ đã xác minh |
| Máy khách gửi XFCC giả | Proxy loại bỏ mọi giá trị đầu vào và tạo assertion mới nếu mTLS đạt |
| Máy khách gửi nhiều header cùng tên | Tất cả giá trị đầu vào bị loại bỏ; không có chọn first/last tùy tiện |
| Tên header khác chữ hoa/chữ thường | Vẫn được nhận diện và loại bỏ |
| Máy khách gửi cả alias cũ và alias mới | Tất cả alias không tin cậy đều bị xóa |
| Chứng chỉ không hợp lệ hoặc sai CA | Không tạo assertion thành công; từ chối theo chính sách |
| Endpoint yêu cầu mTLS nhưng máy khách không gửi chứng chỉ | Kết nối/yêu cầu bị từ chối |
| Máy khách gửi header trực tiếp tới backend | Backend không thể truy cập trực tiếp hoặc từ chối vì peer không phải proxy tin cậy |
| Một proxy trung gian không nằm trong trust chain thêm header | Thành phần kế tiếp từ chối assertion hoặc proxy đó |
| Header assertion sai định dạng hoặc vượt kích thước | Backend từ chối an toàn và ghi nhận lỗi phù hợp |
| Assertion có audience của dịch vụ khác | Backend từ chối |
| Chứng chỉ bị thu hồi sau khi cấp assertion | Hệ thống áp dụng chính sách hết hạn/vô hiệu hóa assertion và phiên liên quan |
| Proxy–backend dùng chứng chỉ không được tin cậy | Backend từ chối kết nối proxy |

Nên kiểm thử trên toàn bộ đường đi thực tế: CDN, load balancer, reverse proxy, gateway và backend. Kiểm thử một proxy riêng lẻ không chứng minh các tầng khác không nối thêm hoặc khôi phục header không tin cậy.

## 17. Vận hành, xoay vòng và ứng phó sự cố

Header danh tính là một phần của hợp đồng bảo mật giữa proxy và backend. Khi thay đổi proxy, cấu hình header hoặc CA, cần cập nhật và kiểm thử đồng bộ.

Các công việc vận hành:

1. Duy trì danh mục header danh tính được phép và alias cần xóa.
2. Quản lý phiên bản định dạng assertion và phối hợp nâng cấp proxy/backend.
3. Xoay vòng chứng chỉ proxy và cập nhật trust store backend có kế hoạch.
4. Giám sát kết nối backend từ nguồn không mong đợi hoặc assertion có issuer/audience bất thường.
5. Theo dõi lỗi xác minh chứng chỉ máy khách, tỷ lệ thiếu chứng chỉ và số yêu cầu bị từ chối.
6. Khi phát hiện header giả mạo, xác định backend nào đã tin giá trị, phạm vi principal bị ảnh hưởng và các thao tác được thực hiện.
7. Thu hồi hoặc vô hiệu hóa assertion, token hay phiên nội bộ liên quan nếu cơ chế cho phép.
8. Rà soát log và cấu hình để bảo đảm không còn đường truy cập trực tiếp bỏ qua proxy.

Nếu một backend từng tin header từ mọi nguồn, cần xem xét lại các quyết định truy cập được đưa ra dựa trên header đó. Chỉ sửa cấu hình proxy hiện tại có thể không đủ nếu assertion giả đã được cache hoặc phiên nội bộ vẫn còn hiệu lực.

## 18. Những lỗi triển khai thường gặp

- **Chỉ ghi đè một header mà không xóa các alias:** một tên khác vẫn có thể được backend ưu tiên đọc.
- **Chỉ xóa header khi mTLS thành công:** header giả vẫn tồn tại trong nhánh không có chứng chỉ hoặc xác minh thất bại.
- **Tin `X-Client-Verify: SUCCESS` từ HTTP:** trạng thái phải do proxy xác minh tạo, không do máy khách khai.
- **Cho backend truy cập trực tiếp:** kẻ tấn công bỏ qua proxy và gửi assertion giả.
- **Tin mọi máy trong mạng nội bộ:** mạng nội bộ không tự là ranh giới danh tính; cần xác thực proxy.
- **Cho nhiều proxy cùng tạo assertion không kiểm soát:** khó xác định nguồn gốc và trách nhiệm của danh tính.
- **Ghép nhiều giá trị header:** backend có thể đọc giá trị khác với proxy hoặc thành phần trung gian.
- **Dùng Subject/CN thô làm quyền:** header đã được proxy tạo vẫn cần ánh xạ và cấp quyền theo chính sách.
- **Chuyển toàn bộ chứng chỉ không cần thiết:** tăng rò rỉ dữ liệu và nguy cơ lỗi parse.
- **Không kiểm tra audience hoặc dịch vụ đích:** assertion có thể bị dùng lại ở backend khác.
- **Không xử lý thu hồi và thay đổi quyền:** assertion cũ có thể tiếp tục được tin sau sự cố.
- **Nhầm TLS mã hóa với mTLS thành công:** kết nối TLS có thể không có xác thực chứng chỉ máy khách.

## 19. Danh sách rà soát trước khi đưa proxy vào vận hành

Trước khi cho phép backend tin header danh tính chứng chỉ, hãy xác nhận:

- Proxy biên là thành phần duy nhất hoặc thành phần được ủy quyền rõ ràng để xác minh chứng chỉ máy khách.
- Mọi header danh tính và trạng thái xác minh do máy khách gửi đều bị xóa trước khi chuyển tiếp.
- Quy tắc lọc xử lý không phân biệt chữ hoa/chữ thường, header trùng, alias và cách chuẩn hóa của giao thức.
- Proxy chỉ tạo assertion sau khi xác minh chứng chỉ trên kết nối TLS thực tế.
- Không tạo trạng thái xác thực thành công khi thiếu chứng chỉ hoặc xác minh thất bại.
- Assertion chứa đúng thuộc tính cần thiết, có nguồn gốc rõ ràng và không mang khóa riêng.
- Backend chỉ nhận kết nối từ proxy được xác thực, ưu tiên bằng mTLS và giới hạn mạng.
- Backend từ chối header khi peer không phải proxy tin cậy hoặc assertion sai định dạng/audience.
- Chuỗi nhiều proxy có quy tắc thêm, xóa và xác minh assertion cho từng hop.
- Backend ánh xạ principal và kiểm tra quyền riêng; không cấp quyền chỉ từ CN hoặc Subject thô.
- Có giới hạn kích thước, chính sách log và bảo vệ dữ liệu định danh.
- Có quy trình xoay vòng chứng chỉ proxy, thu hồi, vô hiệu hóa assertion và ứng phó sự cố.
- Kiểm thử giả mạo header, truy cập trực tiếp backend, header trùng và đường đi qua mọi tầng proxy.

## 20. Nguyên tắc cần ghi nhớ

Header nhận dạng chứng chỉ chỉ là một cách chuyển assertion từ proxy tới backend; bản thân header không phải bằng chứng xác thực. Máy khách bên ngoài có thể tự gửi bất kỳ tên header và giá trị nào, vì vậy proxy biên phải xóa mọi header danh tính không tin cậy trước khi tạo lại giá trị chuẩn từ kết quả xác minh mTLS thực tế. Backend chỉ được tin assertion khi kết nối đến từ proxy đã xác thực qua kênh được bảo vệ và assertion đúng định dạng, đúng audience, còn hiệu lực.

Một triển khai an toàn phải kiểm soát toàn bộ chuỗi proxy, xử lý header trùng và alias nhất quán, giới hạn dữ liệu được chuyển tiếp, tách xác thực khỏi cấp quyền và kiểm thử cả đường truy cập trực tiếp tới backend. Nếu không thể chứng minh nguồn gốc của header, hãy coi nó là dữ liệu không tin cậy và không dùng nó để xác định principal.

## Tài liệu tham khảo

- RFC 9110 — HTTP Semantics, phần field và cách xử lý header.
- RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3.
- RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens (tham khảo nguyên tắc ràng buộc danh tính với chứng chỉ).
- Envoy Proxy documentation — X-Forwarded-Client-Cert (XFCC) header processing and sanitization, nếu sử dụng định dạng XFCC.
