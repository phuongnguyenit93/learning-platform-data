# Định dạng PEM, DER và gói chứng chỉ kèm khóa PKCS#12

Chứng chỉ số X.509 và khóa mật mã có thể được lưu trong nhiều định dạng tệp. Ba tên thường gặp là PEM, DER và PKCS#12 (thường có phần mở rộng `.p12` hoặc `.pfx`). Chúng không phải ba cách gọi tương đương cho cùng một thứ: DER là quy tắc mã hóa dữ liệu ASN.1 ở dạng nhị phân; PEM là cách biểu diễn dữ liệu mã hóa bằng Base64 kèm nhãn văn bản; còn PKCS#12 là một cấu trúc gói có thể chứa khóa riêng, chứng chỉ và các thuộc tính liên quan.

Phân biệt đúng các định dạng giúp chọn cách trao đổi phù hợp, tránh nhầm chứng chỉ công khai với khóa riêng, kiểm tra được nội dung gói và bảo vệ bí mật trong toàn bộ vòng đời. Nội dung dưới đây trình bày ở mức kiến thức bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Phân biệt định dạng mã hóa và cấu trúc đóng gói

Một chứng chỉ X.509 mô tả danh tính hoặc thuộc tính của chủ thể cùng khóa công khai và chữ ký của bên phát hành. Chứng chỉ thường là dữ liệu công khai, nhưng khóa riêng tương ứng phải được giữ bí mật. Khi trao đổi hoặc lưu trữ, cùng một đối tượng chứng chỉ có thể được biểu diễn theo nhiều cách.

| Tên | Bản chất | Dạng thường gặp | Có thể chứa khóa riêng? |
|---|---|---|---|
| DER | Quy tắc mã hóa ASN.1 theo dạng nhị phân chuẩn tắc | Tệp nhị phân `.der`, `.cer` hoặc phần dữ liệu nhị phân bên trong cấu trúc khác | Bản thân DER không quy định đó là chứng chỉ hay khóa; đối tượng ASN.1 được mã hóa có thể là khóa riêng nếu cấu trúc tương ứng được dùng |
| PEM | Biểu diễn văn bản dùng Base64 và các dòng nhãn BEGIN/END | Tệp văn bản `.pem`, `.crt`, `.cer`, `.key`, hoặc tệp chứa nhiều khối | Có, nếu khối PEM chứa cấu trúc khóa riêng; PEM không đồng nghĩa với dữ liệu công khai |
| PKCS#12 / PFX | Cấu trúc container để đóng gói một hoặc nhiều khóa, chứng chỉ và thuộc tính | Tệp nhị phân `.p12` hoặc `.pfx`, thường được bảo vệ bằng mật khẩu | Có; đây là lý do gói PKCS#12 cần được bảo vệ như tài liệu chứa bí mật |

Một cách ghi nhớ hữu ích: PEM và DER nói về cách biểu diễn dữ liệu; PKCS#12 nói về cách đóng gói nhiều thành phần có liên quan. Một chứng chỉ X.509 có thể được mã hóa DER rồi biểu diễn thành PEM. Một gói PKCS#12 có thể chứa chứng chỉ và khóa riêng trong cùng một container.

## 2. DER: dữ liệu ASN.1 ở dạng nhị phân

X.509 định nghĩa cấu trúc chứng chỉ bằng ASN.1. Distinguished Encoding Rules (DER) là tập quy tắc mã hóa ASN.1 theo dạng nhị phân chuẩn tắc. Với cùng một giá trị ASN.1, DER quy định một cách mã hóa duy nhất, nhờ đó các bên có thể phân tích và xác minh dữ liệu nhất quán.

Một chứng chỉ X.509 DER thường là một tệp nhị phân chứa cấu trúc `Certificate`, bao gồm:

- `tbsCertificate`: phần nội dung chứng chỉ được CA ký, trong đó có số sê-ri, thuật toán chữ ký, issuer, thời hạn, subject, khóa công khai của subject và các phần mở rộng.
- `signatureAlgorithm`: thuật toán chữ ký được dùng để ký chứng chỉ.
- `signatureValue`: giá trị chữ ký của bên phát hành trên phần nội dung tương ứng.

DER không tự nói lên dữ liệu đó là chứng chỉ, khóa riêng hay một cấu trúc khác. Kiểu đối tượng phụ thuộc cấu trúc ASN.1 được mã hóa. Vì vậy, đổi tên một tệp `.key` thành `.der` không làm cho nội dung trở thành khóa riêng ở định dạng DER; nội dung phải thực sự tuân theo cấu trúc ASN.1 tương ứng.

Đặc điểm thường gặp của DER:

- Là dữ liệu nhị phân, không thể đọc trực tiếp bằng trình soạn thảo văn bản thông thường.
- Phù hợp với hệ thống hoặc giao thức yêu cầu đối tượng ASN.1 được mã hóa theo DER.
- Có biểu diễn chuẩn tắc, hữu ích khi cần so sánh, băm hoặc xác minh dữ liệu đã mã hóa.
- Không có nhãn văn bản để con người nhận biết loại đối tượng; cần biết trước cấu trúc dự kiến hoặc dùng công cụ phân tích phù hợp.

DER thường được dùng cho chứng chỉ đơn lẻ hoặc khóa được mã hóa theo một cấu trúc cụ thể. Nó không phải container tiện dụng để gói tùy ý một chuỗi chứng chỉ và khóa riêng với các thuộc tính liên kết như PKCS#12.

## 3. PEM: biểu diễn Base64 có nhãn

PEM là cách biểu diễn dữ liệu mã hóa dưới dạng văn bản. Nội dung nhị phân thường được mã hóa Base64 và đặt giữa hai dòng phân cách có nhãn. Một khối PEM chứng chỉ có hình dạng khái quát:

```text
-----BEGIN CERTIFICATE-----
MIIB... (nội dung Base64 được rút gọn để minh họa)
...phần Base64 tiếp theo...
-----END CERTIFICATE-----
```

Các dòng `BEGIN` và `END` giúp nhận diện loại đối tượng. Phần Base64 ở giữa là dữ liệu được mã hóa; với chứng chỉ X.509 thông thường, phần này là biểu diễn Base64 của dữ liệu chứng chỉ DER. Khi giải mã Base64, bên nhận thu được dữ liệu nhị phân để phân tích như một chứng chỉ X.509.

Một số nhãn thường gặp:

| Nhãn PEM | Loại nội dung thường biểu diễn | Lưu ý |
|---|---|---|
| `CERTIFICATE` | Chứng chỉ X.509 | Chứa khóa công khai và thông tin chứng chỉ, không chứa khóa riêng |
| `PRIVATE KEY` | Khóa riêng theo cấu trúc PKCS#8 không mã hóa | Đây là bí mật; tệp cần được bảo vệ chặt |
| `ENCRYPTED PRIVATE KEY` | Khóa riêng PKCS#8 được mã hóa | Cần mật khẩu hoặc thông tin giải mã tương ứng |
| `RSA PRIVATE KEY` | Khóa riêng RSA theo cấu trúc PKCS#1 truyền thống | Định dạng khóa riêng cụ thể; không phải chứng chỉ |
| `CERTIFICATE REQUEST` | Yêu cầu cấp chứng chỉ (CSR) | Chứa khóa công khai và thông tin yêu cầu; thường có chữ ký chứng minh quyền kiểm soát khóa riêng |

PEM là một cách biểu diễn, không phải cam kết rằng tệp chỉ chứa chứng chỉ. Một tệp PEM có thể có nhiều khối nối tiếp nhau, chẳng hạn một chứng chỉ chủ thể và các chứng chỉ CA trung gian. Tệp cũng có thể chứa cả chứng chỉ lẫn khóa riêng nếu người tạo gộp chúng; khi đó phải xử lý tệp như tài liệu có chứa bí mật.

Ví dụ một tệp PEM chứa nhiều chứng chỉ:

```text
-----BEGIN CERTIFICATE-----
(chứng chỉ của chủ thể)
-----END CERTIFICATE-----
-----BEGIN CERTIFICATE-----
(chứng chỉ CA trung gian)
-----END CERTIFICATE-----
```

Thứ tự và cách sử dụng các khối cần theo yêu cầu của bên nhận. Thông thường, chứng chỉ chủ thể được đặt trước chứng chỉ CA trung gian, nhưng bên xác minh vẫn phải xây dựng và kiểm tra đường dẫn tin cậy. Chỉ có mặt trong cùng một tệp không làm các chứng chỉ trở thành đáng tin.

## 4. PKCS#12 và PFX: container chứa khóa và chứng chỉ

PKCS#12 là định dạng container được thiết kế để trao đổi thông tin nhận dạng cá nhân hoặc hệ thống. Tệp thường có phần mở rộng `.p12` hoặc `.pfx`; hai phần mở rộng này thường chỉ cùng họ định dạng PFX/PKCS#12. Một gói có thể chứa:

- Một hoặc nhiều khóa riêng.
- Chứng chỉ tương ứng với khóa riêng.
- Chứng chỉ CA trung gian hoặc chứng chỉ liên quan khác.
- Thuộc tính mô tả hoặc liên kết các thành phần, chẳng hạn nhãn thân thiện (friendly name) và định danh cục bộ (local key identifier).
- Các vùng dữ liệu được bảo vệ bằng cơ chế mã hóa và cơ chế kiểm tra tính toàn vẹn.

Ở mức cấu trúc, PFX là một container ASN.1. Các thành phần được tổ chức thành các vùng nội dung an toàn (safe contents) và các gói dữ liệu (bags). Có thể gặp các loại như `keyBag` cho khóa riêng, `pkcs8ShroudedKeyBag` cho khóa riêng được bảo vệ bằng mật mã, và `certBag` cho chứng chỉ. Thuộc tính đi kèm có thể giúp một bên nhận liên kết khóa riêng với chứng chỉ tương ứng.

Mật khẩu PKCS#12 thường tham gia vào việc bảo vệ nội dung và/hoặc kiểm tra tính toàn vẹn của gói. Cơ chế cụ thể phụ thuộc cấu hình và thuật toán được dùng. Vì vậy, không nên giả định mọi tệp `.p12` đều có cùng mức bảo vệ, hoặc chỉ dựa vào phần mở rộng tệp để kết luận gói đã được mã hóa an toàn.

PKCS#12 đặc biệt hữu ích khi cần chuyển một danh tính hoàn chỉnh giữa các miền quản trị: bên nhận có thể nhập khóa riêng, chứng chỉ chủ thể và chuỗi chứng chỉ liên quan như một đơn vị. Nhưng tính tiện dụng này cũng làm tăng rủi ro: ai có tệp và mật khẩu có thể có khả năng sử dụng danh tính đó.

## 5. Khóa riêng, chứng chỉ và chuỗi chứng chỉ trong một gói

Một gói PKCS#12 có thể gom các thành phần sau:

```text
Gói PKCS#12 / PFX
  ├─ Khóa riêng của chủ thể (có thể được mã hóa)
  ├─ Chứng chỉ chủ thể chứa khóa công khai tương ứng
  ├─ Chứng chỉ CA trung gian (nếu cần)
  └─ Thuộc tính liên kết và mô tả các thành phần
```

Khóa riêng và chứng chỉ phải thuộc cùng một cặp khóa. Chứng chỉ chứa khóa công khai; khóa riêng tương ứng được dùng để tạo chữ ký hoặc thực hiện thao tác xác thực mà giao thức yêu cầu. Nếu gói chứa khóa riêng không khớp với chứng chỉ chủ thể, bên nhập có thể cài đặt một danh tính không hoạt động hoặc sử dụng nhầm khóa.

Thuộc tính như `localKeyId` có thể giúp liên kết khóa với chứng chỉ trong gói; `friendlyName` có thể giúp con người nhận biết thành phần. Tuy nhiên, không nên coi các thuộc tính mô tả này là bằng chứng mật mã rằng khóa và chứng chỉ khớp nhau. Bên nhận cần xác minh rằng khóa công khai rút ra từ khóa riêng tương ứng với khóa công khai trong chứng chỉ.

Chuỗi chứng chỉ trong gói thường bao gồm chứng chỉ chủ thể và một hoặc nhiều CA trung gian để hỗ trợ xây dựng đường dẫn. Chứng chỉ gốc có thể được bỏ qua vì bên nhận cần có trust anchor được cấu hình độc lập và kiểm soát. Nếu gói có chứa một chứng chỉ CA gốc, điều đó không có nghĩa bên nhận phải tự động tin cậy nó. Việc cài đặt trust anchor là một quyết định quản trị riêng.

## 6. So sánh theo mục đích sử dụng

| Nhu cầu | Lựa chọn thường phù hợp | Lý do và điểm cần kiểm tra |
|---|---|---|
| Trao đổi một chứng chỉ công khai dưới dạng dễ đọc và dễ kiểm tra bằng mắt | PEM với khối `CERTIFICATE` | Có nhãn rõ ràng; vẫn cần xác minh nội dung và chuỗi tin cậy |
| Cung cấp chứng chỉ cho nơi yêu cầu dữ liệu nhị phân ASN.1 | DER | Biểu diễn nhị phân chuẩn tắc; bên nhận cần biết loại cấu trúc dự kiến |
| Gửi một danh tính có cả khóa riêng và chứng chỉ để nhập vào miền quản trị khác | PKCS#12/PFX | Có thể đóng gói khóa, chứng chỉ và thuộc tính; cần bảo vệ tệp và mật khẩu |
| Lưu hoặc phân phối chuỗi chứng chỉ dưới dạng văn bản | Một hoặc nhiều khối PEM `CERTIFICATE` | Thuận tiện khi trao đổi; không chứa khóa riêng nếu chỉ có các khối chứng chỉ |
| Lưu khóa riêng riêng biệt | Cấu trúc khóa phù hợp, chẳng hạn PKCS#8 được mã hóa và biểu diễn PEM hoặc dạng nhị phân phù hợp | Khóa riêng cần được bảo vệ độc lập với chứng chỉ công khai |

Không có định dạng nào tự làm cho chứng chỉ đáng tin hoặc khóa riêng an toàn. Định dạng chỉ quyết định cách dữ liệu được biểu diễn và đóng gói. Quyết định tin cậy vẫn phụ thuộc vào chữ ký CA, đường dẫn tới trust anchor, danh tính mong đợi, mục đích sử dụng, thời hạn, trạng thái thu hồi và bằng chứng sở hữu khóa.

## 7. Chuyển đổi giữa PEM và DER

Với cùng một chứng chỉ X.509, chuyển đổi PEM sang DER thường là giải mã Base64 và lấy dữ liệu nhị phân bên trong; chuyển đổi DER sang PEM là mã hóa dữ liệu nhị phân bằng Base64 và thêm nhãn phù hợp. Nếu chỉ chuyển đổi cách biểu diễn, nội dung chứng chỉ về mặt logic không thay đổi:

```text
Chứng chỉ X.509
      │
      ├── mã hóa DER ──> dữ liệu nhị phân
      │
      └── biểu diễn PEM ──> nhãn + Base64 của dữ liệu
```

Sau chuyển đổi, chữ ký trên chứng chỉ vẫn xác minh được vì đối tượng chứng chỉ không bị thay đổi. Tuy nhiên, cần phân biệt chuyển đổi biểu diễn với chỉnh sửa nội dung: thay đổi subject, SAN, thời hạn hoặc khóa công khai sẽ tạo ra một chứng chỉ khác và chữ ký CA cũ không còn hợp lệ.

Một số điểm cần kiểm tra khi chuyển đổi:

- Nhãn PEM phải phù hợp với loại đối tượng được mã hóa. Không dùng nhãn `CERTIFICATE` cho dữ liệu khóa riêng.
- Không nhầm một tệp DER chứa chứng chỉ với một tệp DER chứa khóa riêng; cả hai đều là nhị phân nhưng có cấu trúc ASN.1 khác nhau.
- Nếu tệp PEM có nhiều khối, cần xác định rõ đang chuyển đổi khối nào và có cần giữ chuỗi chứng chỉ hay không.
- Sau chuyển đổi, phân tích lại tệp và xác minh chữ ký chứng chỉ, số sê-ri, chủ thể, issuer, thời hạn và khóa công khai để bảo đảm đúng đối tượng.
- Việc đổi phần mở rộng `.pem`, `.der`, `.cer` hoặc `.crt` không tự chuyển đổi nội dung tệp.

## 8. Chuyển đổi và nhập xuất PKCS#12

Chuyển một cặp khóa và chứng chỉ rời thành PKCS#12 là thao tác đóng gói, không đơn thuần là đổi Base64 sang nhị phân. Trước khi tạo gói, cần xác định:

1. Khóa riêng nào sẽ được đưa vào gói và ai có quyền sử dụng khóa đó.
2. Chứng chỉ chủ thể nào chứa khóa công khai tương ứng.
3. Có cần kèm chứng chỉ CA trung gian để bên nhận xây dựng đường dẫn hay không.
4. Thuộc tính liên kết nào cần được duy trì để bên nhận nhận diện đúng khóa và chứng chỉ.
5. Cơ chế mã hóa nội dung và kiểm tra tính toàn vẹn nào được môi trường nhận hỗ trợ và chấp nhận.
6. Mật khẩu gói sẽ được tạo, truyền, lưu và hủy như thế nào.

Khi nhập gói PKCS#12, không nên chỉ xem thao tác nhập thành công là bằng chứng mọi thứ đã đúng. Cần xác minh:

- Gói có thể được giải mã và kiểm tra tính toàn vẹn bằng thông tin xác thực dự kiến.
- Chứng chỉ chủ thể đúng với danh tính và mục đích cần dùng.
- Khóa riêng thực sự khớp với khóa công khai trong chứng chỉ.
- Chuỗi chứng chỉ cần thiết có mặt và có thể xây dựng tới trust anchor được bên nhận tin cậy.
- Chứng chỉ còn hiệu lực, chưa bị thu hồi và phù hợp với chính sách sử dụng.
- Khóa riêng được nhập vào nơi lưu trữ được bảo vệ với quyền truy cập phù hợp.

Không nên gửi tệp PKCS#12 và mật khẩu của nó trong cùng một kênh. Nếu phải chuyển qua mạng hoặc hệ thống lưu trữ trung gian, cần dùng kênh bảo mật, giới hạn người nhận, thời hạn lưu và quy trình xóa bản tạm sau khi hoàn tất.

## 9. Bảo vệ khóa riêng và tệp chứa khóa

Tệp chứng chỉ công khai thường có thể phân phối rộng, nhưng tệp PEM chứa khóa riêng hoặc gói PKCS#12 có khóa riêng là bí mật có giá trị cao. Việc kiểm soát cần bao phủ cả tệp chính, bản sao lưu, tệp tạm, nhật ký và kênh truyền.

Các nguyên tắc bảo vệ cơ bản:

- **Giới hạn quyền truy cập:** chỉ cá nhân hoặc dịch vụ cần sử dụng khóa mới được đọc hoặc sử dụng khóa. Quyền truy cập nên được cấp tối thiểu và có thể kiểm toán.
- **Mã hóa khi lưu trữ:** khóa riêng trong PEM có thể được lưu ở dạng mã hóa; PKCS#12 thường có cơ chế bảo vệ bằng mật khẩu. Cần chọn thuật toán và tham số phù hợp với chính sách hiện hành.
- **Dùng mật khẩu đủ mạnh:** mật khẩu yếu có thể bị dò ngoại tuyến nếu kẻ tấn công lấy được tệp. Mật khẩu gói không thay thế việc bảo vệ quyền truy cập và lưu trữ khóa.
- **Truyền mật khẩu qua kênh khác:** không đặt mật khẩu trong cùng email, thông điệp hoặc thư mục chia sẻ với gói khóa.
- **Hạn chế bản sao:** tránh tạo nhiều bản PKCS#12 hoặc khóa riêng không cần thiết; theo dõi nơi lưu và thời hạn tồn tại của từng bản.
- **Không đưa bí mật vào nhật ký:** không ghi nội dung khóa, mật khẩu hoặc toàn bộ tệp chứa khóa vào log, báo cáo lỗi hay hệ thống theo dõi.
- **Xóa bản tạm an toàn:** tệp xuất tạm, bản giải mã và bản sao lưu cần được xử lý theo chính sách xóa dữ liệu nhạy cảm.
- **Xoay vòng và thu hồi:** khi nghi ngờ khóa bị lộ, phải đánh giá ảnh hưởng, thu hồi chứng chỉ liên quan, tạo khóa mới và cấp chứng chỉ thay thế.

Với hệ thống có yêu cầu bảo vệ cao, khóa riêng có thể được giữ trong phần cứng bảo mật hoặc dịch vụ quản lý khóa để hạn chế việc xuất khóa thành tệp. PKCS#12 khi đó có thể không phải cách phân phối phù hợp, dù nó vẫn hữu ích cho một số quy trình nhập xuất được kiểm soát.

## 10. Các lỗi thường gặp khi làm việc với PEM, DER và PKCS#12

- **Coi PEM là định dạng chỉ chứa chứng chỉ:** PEM có thể biểu diễn chứng chỉ, CSR, khóa công khai hoặc khóa riêng. Luôn đọc nhãn khối và xác định nội dung thực.
- **Coi DER là một loại chứng chỉ:** DER chỉ là quy tắc mã hóa ASN.1. Cấu trúc được mã hóa mới quyết định dữ liệu là chứng chỉ, khóa hay đối tượng khác.
- **Đổi phần mở rộng thay cho chuyển đổi:** đổi tên `.pem` thành `.der` không giải mã Base64 và không tạo dữ liệu DER.
- **Coi `.p12` và `.pfx` là bằng chứng gói đã được bảo vệ mạnh:** cần kiểm tra cơ chế bảo vệ, thuật toán, tham số và chính sách tương thích thực tế.
- **Gửi khóa riêng cùng chứng chỉ công khai:** chứng chỉ công khai không cần đi kèm khóa riêng trong mọi lần phân phối. Chỉ đưa khóa riêng vào gói khi quy trình nhập xuất thực sự yêu cầu.
- **Tin mọi chứng chỉ có trong PKCS#12:** chứng chỉ CA đi kèm không tự trở thành trust anchor. Bên nhận phải xác minh đường dẫn theo kho tin cậy của mình.
- **Giả định thứ tự chứng chỉ luôn đúng:** cần kiểm tra quan hệ issuer/subject và chữ ký để xây dựng chuỗi, không dựa riêng vào thứ tự khối trong tệp.
- **Không kiểm tra khóa có khớp chứng chỉ:** thuộc tính liên kết trong gói hỗ trợ nhận diện nhưng không thay thế việc xác minh quan hệ mật mã.
- **Dùng mật khẩu yếu hoặc dùng chung kênh truyền:** kẻ lấy được tệp có thể dò mật khẩu hoặc lấy cả tệp lẫn mật khẩu.
- **Cho rằng chuyển đổi định dạng làm thay đổi mức tin cậy:** PEM, DER và PKCS#12 không tự cấp hoặc tăng độ tin cậy cho chứng chỉ.

## 11. Quy trình rà soát trước khi trao đổi hoặc nhập tệp

Trước khi gửi, nhận hoặc nhập chứng chỉ và khóa, hãy trả lời các câu hỏi sau:

1. Đối tượng cần trao đổi là chứng chỉ công khai, khóa riêng, chuỗi chứng chỉ hay một danh tính đầy đủ?
2. Định dạng được yêu cầu là PEM, DER hay PKCS#12? Bên nhận yêu cầu loại đối tượng và nhãn cụ thể nào?
3. Nếu là PEM, tệp có những khối nào? Có khối khóa riêng ngoài dự kiến không?
4. Nếu là DER, cấu trúc ASN.1 bên trong có đúng kiểu đối tượng mong đợi không?
5. Nếu là PKCS#12, có khóa riêng nào, chứng chỉ chủ thể nào và chứng chỉ trung gian nào? Khóa và chứng chỉ có khớp nhau không?
6. Gói có cơ chế bảo vệ nội dung và tính toàn vẹn phù hợp không? Mật khẩu có đủ mạnh và được truyền riêng không?
7. Bên nhận có trust anchor phù hợp và có thể xác minh chuỗi, thời hạn, mục đích, trạng thái thu hồi không?
8. Tệp được lưu ở đâu, ai có quyền truy cập, có bản sao hoặc tệp tạm nào cần xóa không?
9. Có quy trình thu hồi, thay khóa và xử lý sự cố nếu tệp hoặc mật khẩu bị lộ không?

## 12. Nguyên tắc cần ghi nhớ

PEM là biểu diễn văn bản có nhãn và Base64; DER là cách mã hóa ASN.1 ở dạng nhị phân; PKCS#12/PFX là container có thể gom khóa riêng, chứng chỉ và thuộc tính liên quan. Chúng giải quyết những nhu cầu khác nhau và có thể xuất hiện cùng nhau trong một quy trình: chứng chỉ X.509 có thể được mã hóa DER, biểu diễn PEM để trao đổi, hoặc được đóng gói cùng khóa riêng trong PKCS#12 để chuyển một danh tính.

Khi chọn định dạng, hãy bắt đầu từ loại dữ liệu cần trao đổi và yêu cầu của bên nhận. Khi xử lý tệp, hãy xác định nội dung thực thay vì chỉ dựa vào phần mở rộng. Khi tệp chứa khóa riêng, hãy coi nó là bí mật, bảo vệ cả nội dung lẫn mật khẩu và xác minh khóa khớp chứng chỉ trước khi sử dụng. Dù định dạng nào được chọn, quyết định tin cậy vẫn phải dựa trên việc xác minh chứng chỉ và chính sách bảo mật của bên nhận.

## Tài liệu chuẩn tham khảo

- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
- RFC 7468 — Textual Encodings of PKIX, PKCS, and CMS Structures.
- RFC 7292 — PKCS #12: Personal Information Exchange Syntax v1.1.
