# Mã hóa assertion theo khả năng của đối tác

Mã hóa assertion SAML giúp giới hạn bên có thể đọc danh tính và thuộc tính được phát hành. Trong luồng Keycloak làm Identity Provider, viết tắt IdP, assertion được mã hóa cho Service Provider, viết tắt SP, bằng khóa công khai thuộc SP. SP sử dụng khóa riêng tương ứng để giải mã.

Việc bật mã hóa không chỉ là chọn một tùy chọn trong client. Hai bên phải thống nhất khóa, thuật toán, dạng thông điệp, chính sách chữ ký và quy trình thay khóa. Một cấu hình bảo mật tốt nhưng không tương thích sẽ khiến người dùng không đăng nhập được; một cấu hình tương thích bằng cách tự hạ chuẩn lại có thể làm lộ dữ liệu.

Bài học tập trung vào cách ra quyết định và triển khai mã hóa assertion trong Keycloak theo khả năng thực tế của đối tác, độc lập với công nghệ xây dựng ứng dụng.

## 1. Mã hóa, chữ ký và HTTPS có vai trò khác nhau

| Cơ chế | Mục tiêu chính | Điều không tự được bảo đảm |
|---|---|---|
| HTTPS | Bảo vệ kết nối giữa hai đầu TLS | Dữ liệu không bị đọc tại các đầu kết nối hoặc nơi TLS kết thúc |
| Chữ ký SAML | Cho phép xác minh bên phát hành và tính toàn vẹn của dữ liệu được ký | Bí mật của nội dung assertion |
| Mã hóa assertion | Giới hạn khả năng đọc assertion cho bên có khóa giải mã phù hợp | Bên phát hành assertion là ai hoặc người dùng có quyền gì |

Trong HTTP-POST binding, trình duyệt thường vận chuyển response từ IdP tới ACS của SP. HTTPS bảo vệ từng kết nối, nhưng assertion ở dạng không mã hóa vẫn có thể được nhìn thấy tại các thành phần xử lý dữ liệu sau khi kết thúc TLS hoặc trong công cụ chẩn đoán được cấp quyền.

Mã hóa assertion bổ sung một lớp bảo vệ nội dung trên đường vận chuyển đó. Nó không thay thế HTTPS, chữ ký, kiểm tra audience, recipient, thời hạn hoặc chống phát lại.

### 1.1. Không nhầm Base64 với mã hóa

Một `SAMLResponse` được Base64 hóa vẫn có thể được giải mã biểu diễn để đọc XML mà không cần khóa bí mật. Chỉ khi assertion thực sự nằm trong cấu trúc mã hóa phù hợp thì dữ liệu bên trong mới được bảo vệ bằng khóa.

Không dựa vào việc chuỗi dài và khó đọc để kết luận dữ liệu đã được mã hóa.

### 1.2. Phạm vi bảo vệ có giới hạn

Mã hóa toàn bộ assertion có thể che NameID, thuộc tính và các statement bên trong assertion đối với bên không có khóa giải mã. Những phần ở ngoài assertion, chẳng hạn một số trường của response hoặc tham số vận chuyển, vẫn có thể nhìn thấy.

Không đặt dữ liệu cá nhân hoặc bí mật vào `RelayState` rồi cho rằng mã hóa assertion sẽ bảo vệ chúng. Tương tự, SP có thể ghi log bản rõ sau giải mã; quyền truy cập log và chính sách lưu giữ vẫn cần được kiểm soát.

## 2. Mô hình mã hóa khi Keycloak làm IdP

SAML sử dụng các cơ chế XML Encryption để bảo vệ nội dung XML. Một mô hình phổ biến là mã hóa lai:

1. Bên gửi tạo một khóa đối xứng cho nội dung.
2. Assertion được mã hóa bằng khóa đối xứng đó.
3. Khóa đối xứng được bảo vệ bằng cơ chế vận chuyển khóa sử dụng khóa công khai của SP.
4. SP dùng khóa riêng để khôi phục khóa nội dung và giải mã assertion.

```mermaid
flowchart LR
    A[Assertion do Keycloak tạo] --> E[Mã hóa nội dung bằng khóa đối xứng]
    K[Khóa công khai mã hóa của SP] --> W[Bảo vệ khóa nội dung]
    E --> M[EncryptedAssertion]
    W --> M
    M --> S[SP nhận response]
    P[Khóa riêng giải mã của SP] --> D[Khôi phục khóa nội dung và giải mã]
    S --> D
    D --> V[Xác minh chữ ký và các điều kiện SAML theo hợp đồng]
```

Thứ tự kiểm tra cụ thể còn phụ thuộc chữ ký nằm trên response hay assertion. Sơ đồ nhấn mạnh rằng sau khi lấy được bản rõ vẫn phải hoàn thành các kiểm tra xác thực và ràng buộc giao thức.

### 2.1. Đúng khóa cho đúng mục đích

| Loại khóa | Ai giữ khóa riêng? | Bên nào dùng khóa công khai hoặc chứng thư? |
|---|---|---|
| Khóa ký assertion hoặc response của IdP | Keycloak | SP xác minh chữ ký |
| Khóa giải mã assertion của SP | SP | Keycloak mã hóa cho SP |
| Khóa ký AuthnRequest của SP nếu dùng | SP | Keycloak xác minh request |
| Khóa TLS của endpoint | Thành phần kết thúc TLS | Client TLS xác minh endpoint theo cơ chế tin cậy tương ứng |

Một sản phẩm có thể sử dụng chung chứng thư cho nhiều mục đích, nhưng không được suy ra rằng các vai trò này luôn dùng chung khóa. Cần biết khả năng cùng chính sách của hai bên.

Khi Keycloak phát hành assertion mã hóa cho SP, Keycloak cần thông tin công khai của khóa mã hóa SP. Không yêu cầu đối tác gửi khóa riêng giải mã lên Keycloak.

Cũng không dùng chứng thư ký của realm Keycloak thay cho chứng thư mã hóa của SP chỉ vì đó là chứng thư dễ tìm nhất trong giao diện.

## 3. Xác định đối tác thực sự hỗ trợ những gì

Trước khi cấu hình, thu thập thông tin từ tài liệu, metadata và môi trường thử nghiệm của SP.

| Nội dung cần biết | Vì sao cần |
|---|---|
| Có hỗ trợ `EncryptedAssertion` không? | Một SP chỉ hỗ trợ assertion bản rõ sẽ không xử lý được response mới |
| Có hỗ trợ mã hóa toàn assertion hay chỉ một số phần tử? | Hai khả năng này không đồng nghĩa |
| Thuật toán mã hóa nội dung | Cả hai bên phải có tập tương thích đáp ứng chính sách |
| Thuật toán vận chuyển khóa và tham số | Cùng dùng RSA chưa đủ để đảm bảo tương thích |
| Loại cùng kích thước khóa được hỗ trợ | Chứng thư phù hợp mục đích và thuật toán |
| Chính sách chữ ký | SP yêu cầu ký response, assertion hay một kết hợp cụ thể |
| Cách nhận và cập nhật chứng thư | Nhập thủ công, nhập metadata hay cập nhật qua cơ chế riêng |
| Có giữ nhiều khóa giải mã cùng lúc không? | Quyết định khả năng xoay khóa không gián đoạn |
| Các binding và luồng đăng nhập được hỗ trợ | Không suy từ một luồng thành công sang mọi luồng |
| Hành vi khi giải mã thất bại | Cần từ chối an toàn và chẩn đoán đủ rõ |

“Hỗ trợ SAML 2.0” không phải câu trả lời đủ cho bảng này. Ngay cả hai phiên bản của cùng một sản phẩm có thể khác khả năng thuật toán hoặc cách nhập chứng thư.

### 3.1. Lập bảng tương thích thay vì thử ngẫu nhiên

Ví dụ bảng khảo sát:

| Hạng mục | Chính sách tổ chức | Keycloak triển khai | SP triển khai | Quyết định |
|---|---|---|---|---|
| Mã hóa toàn assertion | Bắt buộc cho tích hợp này | Đã xác minh | Đã xác minh | Cho phép |
| Thuật toán nội dung A | Được phê duyệt | Hỗ trợ | Hỗ trợ | Chọn |
| Thuật toán nội dung B | Được phê duyệt | Hỗ trợ | Không hỗ trợ | Không dùng |
| Cơ chế vận chuyển khóa C | Được phê duyệt | Hỗ trợ với tham số cụ thể | Đã thử cùng tham số | Chọn |
| Giữ khóa cũ khi xoay | Cần có thời gian chuyển tiếp | Chuyển khóa gửi có kiểm soát | Hỗ trợ hai khóa giải mã | Xoay theo giai đoạn |

Các chữ A, B, C là chỗ điền kết quả thực tế. Không dùng bảng minh họa này như cấu hình thuật toán sẵn có của một phiên bản Keycloak.

## 4. Lựa chọn thuật toán theo chính sách và khả năng tương thích

XML Encryption có nhiều cơ chế mã hóa nội dung và vận chuyển khóa. Cấu hình phải chọn từ phần giao nhau của ba tập:

```text
Khả năng Keycloak
∩ Khả năng SP
∩ Thuật toán và tham số được tổ chức cho phép
```

Nếu không có phần giao nhau đáp ứng chính sách, tích hợp chưa sẵn sàng để vận hành theo yêu cầu mã hóa. Giải pháp có thể là nâng cấp SP, bổ sung khả năng hỗ trợ hoặc điều chỉnh kiến trúc được đánh giá rõ ràng.

### 4.1. Thuật toán nội dung

Các triển khai có thể hỗ trợ những chế độ AES khác nhau. Khi hai bên và chính sách đều cho phép, một chế độ mã hóa có xác thực như AES-GCM là lựa chọn cần được xem xét để có bảo vệ toàn vẹn ở lớp mã hóa.

Tuy nhiên, sự có mặt của AES-GCM không thay thế chữ ký SAML: chữ ký còn chứng minh bên phát hành trong quan hệ tin cậy và bảo vệ phạm vi dữ liệu theo cấu hình.

Không chọn thuật toán chỉ theo con số độ dài khóa. Cần xét cả chế độ, hỗ trợ thực tế, tham số, chính sách mật mã và cách bên nhận xử lý lỗi.

### 4.2. Vận chuyển khóa

Đối với cơ chế RSA, RSA-OAEP và các biến thể tham số có thể khác với cơ chế RSA PKCS#1 v1.5 cũ. Chính sách hiện đại thường ưu tiên cơ chế phù hợp hơn để giảm những rủi ro liên quan đến cách xử lý padding, nhưng phải xác minh đúng những gì hai bên hỗ trợ.

Tên OAEP chưa đủ để kết luận tương thích. Cần kiểm tra URI thuật toán, hàm băm, MGF và các tham số liên quan mà thông điệp thực tế sử dụng. Đừng cho rằng việc hai giao diện cùng hiển thị “RSA-OAEP” bảo đảm chúng sử dụng cùng cấu hình.

Không hạ xuống một cơ chế bị chính sách cấm chỉ để xử lý lỗi đăng nhập. Nếu SP chỉ hỗ trợ lựa chọn không đáp ứng yêu cầu, ghi nhận giới hạn và giải quyết khả năng sản phẩm trước khi vận hành.

### 4.3. Không tự triển khai mật mã

Để thư viện SAML và XML Encryption được duy trì thực hiện sinh khóa nội dung, quản lý nonce hoặc IV, mã hóa, giải mã cùng xử lý lỗi. Không viết thêm một lớp mã hóa tùy ý quanh chuỗi assertion và gọi đó là hỗ trợ SAML encryption.

Cũng không tự sửa XML sau khi ký hoặc mã hóa để “làm cho tương thích”. Những thay đổi về nội dung hay cấu trúc có thể làm chữ ký không còn hợp lệ hoặc làm bên nhận diễn giải sai dữ liệu được bảo vệ.

## 5. Thu thập và tin cậy chứng thư mã hóa của SP

SP có thể công bố chứng thư trong metadata với `KeyDescriptor` dành cho mã hóa. Khóa ký và khóa mã hóa có thể là những descriptor khác nhau.

Cần kiểm tra:

1. Metadata thuộc đúng SP và đúng môi trường.
2. Nguồn metadata được xác thực theo quy trình tin cậy.
3. Khóa được chọn phù hợp mục đích mã hóa và thuật toán dự kiến.
4. Fingerprint và thời hạn được đối chiếu với đầu mối đối tác.
5. Có kế hoạch cập nhật khi chứng thư hoặc khóa thay đổi.

Nếu metadata có nhiều descriptor hoặc không ghi rõ mục đích sử dụng, phải hiểu quy tắc của chuẩn và cách sản phẩm lựa chọn trong trường hợp đó. Không tự lấy chứng thư đầu tiên trong tài liệu mà bỏ qua mục đích và khả năng client.

### 5.1. Metadata không tự tạo niềm tin

Một tài liệu metadata chứa khóa công khai không chứng minh tài liệu đến từ SP hợp pháp. Nếu kẻ tấn công thay chứng thư mã hóa bằng khóa của mình, Keycloak có thể phát hành nội dung bí mật cho bên sai dù chữ ký IdP vẫn được tạo đúng.

Vì vậy, cần bảo vệ quá trình nhận metadata: nguồn cấu hình được phê duyệt, kênh vận chuyển phù hợp, đối chiếu thông tin và chữ ký metadata nếu quy trình sử dụng nó. Một chữ ký trên metadata cũng chỉ có giá trị khi khóa ký metadata đã được tin cậy bằng cơ chế hợp lệ.

### 5.2. Đừng giả định chứng thư SAML được kiểm tra giống chứng thư HTTPS

Nhiều quan hệ SAML tin cậy khóa được trao đổi qua metadata hoặc cấu hình đối tác. Cách đánh giá chuỗi CA, thời hạn và thu hồi có thể khác việc trình duyệt xác minh endpoint HTTPS.

Phải xác minh hành vi thật của Keycloak và SP, đồng thời có chính sách vòng đời chứng thư riêng. Không coi việc một chứng thư vẫn được phần mềm chấp nhận là bằng chứng rằng nó chưa hết hạn hoặc còn được tổ chức cho phép sử dụng.

## 6. Cấu hình phía Keycloak theo từng client

Tên và vị trí các tùy chọn có thể thay đổi theo phiên bản. Với một SAML client, cần xác định đúng các nhóm cấu hình sau:

- Yêu cầu mã hóa assertion cho client đó.
- Chứng thư hoặc khóa công khai mã hóa thuộc SP.
- Thuật toán và tham số liên quan được phiên bản hỗ trợ.
- Chính sách ký response và assertion theo hợp đồng.
- ACS, entity ID và các thông tin liên quan đến bên nhận.

Thực hiện theo từng client vì khả năng của các đối tác có thể khác nhau. Không thay cấu hình ký toàn realm hoặc áp dụng cùng một chứng thư SP cho nhiều đối tác chỉ để tiện vận hành.

### 6.1. Cách kiểm tra sau khi nhập metadata

Sau khi nhập metadata, đọc lại cấu hình client và response thử nghiệm. Việc import thành công chưa chứng minh:

- Đúng khóa mã hóa đã được chọn.
- Mã hóa đã được bật theo yêu cầu.
- Mọi thuật toán được SP quảng bá đều được Keycloak chọn theo mong đợi.
- Keycloak sẽ tự cập nhật metadata về sau.
- SP giữ khóa riêng tương ứng trong môi trường đang chạy.

Một số tích hợp cần cấu hình hoặc chuyển khóa thủ công. Quy trình phải phản ánh cơ chế thật, không dựa trên kỳ vọng rằng metadata URL luôn được làm mới tự động.

## 7. Chữ ký và mã hóa phải được phối hợp

Một mô hình thường dùng là ký assertion rồi mã hóa assertion đã ký; response bên ngoài cũng có thể được ký tùy hợp đồng và cấu hình. Không nên coi mô hình đó là duy nhất hoặc giả định mọi SP đều yêu cầu cùng một dạng.

Ví dụ về ý nghĩa các lớp:

```text
Assertion có dữ liệu người dùng
  → Ký assertion nếu hợp đồng yêu cầu
  → Mã hóa cho SP
  → Đặt vào response
  → Ký response nếu hợp đồng yêu cầu
```

SP phải xác minh đúng phần dữ liệu cần được bảo vệ theo chính sách. Với assertion đã mã hóa và ký ở bên trong, SP cần giải mã để truy cập chữ ký assertion. Với chữ ký trên response bên ngoài, có thể có bước xác minh ở phạm vi response trước khi sử dụng nội dung giải mã.

Không đánh đồng giải mã thành công với xác thực thành công. Bất kỳ bên nào có khóa công khai của SP đều có thể tạo dữ liệu mã hóa gửi cho SP; chỉ khả năng giải mã không chứng minh dữ liệu do Keycloak phát hành.

### 7.1. Phải dùng đúng assertion sau xác minh

Bên nhận cần dùng thư viện xử lý XML an toàn để xác minh chữ ký và trích xuất chính dữ liệu đã được xác thực. Không tìm một `Assertion` hoặc `NameID` khác trong tài liệu rồi sử dụng chỉ vì đã thấy một chữ ký hợp lệ ở đâu đó.

Sau giải mã và xác minh chữ ký theo hợp đồng, vẫn phải kiểm tra issuer, audience, destination hoặc recipient, thời hạn, tương quan request khi áp dụng và chống replay.

Mã hóa không làm một assertion phát cho SP A trở thành hợp lệ để sử dụng tại SP B.

## 8. Kiểm tra thông điệp mà không làm lộ dữ liệu

Với response đã mã hóa, công cụ quan sát có thể thấy cấu trúc khái quát:

```text
Response
├─ Issuer và các trường bên ngoài
├─ Chữ ký response nếu có
└─ EncryptedAssertion
   └─ EncryptedData
      ├─ Thuật toán mã hóa nội dung
      ├─ Thông tin khóa mã hóa theo cấu trúc được sử dụng
      └─ Dữ liệu assertion đã mã hóa
```

Cấu trúc cụ thể có thể khác theo cơ chế XML Encryption được sử dụng. Mục đích kiểm tra là xác nhận assertion không còn xuất hiện nguyên bản trong đường vận chuyển và các thuật toán thực tế đúng hợp đồng.

Việc không đọc được nội dung ở trình duyệt chưa đủ để kết luận cấu hình đã đúng. Cần xác nhận SP giải mã thành công, nhận đúng người dùng và hoàn tất các bước kiểm tra bảo mật.

Trong chẩn đoán:

- Chỉ dùng tài khoản thử nghiệm và tập thuộc tính tối thiểu.
- Không gửi private key cho công cụ giải mã trực tuyến.
- Không tải response thật lên dịch vụ công khai.
- Hạn chế thời gian lưu bản rõ sau giải mã.
- Khi báo lỗi, ưu tiên mã tương quan, fingerprint khóa và URI thuật toán thay cho nội dung người dùng.

## 9. Ma trận kiểm thử tương thích và bảo mật

| Tình huống | Kết quả cần kiểm tra |
|---|---|
| Khóa, thuật toán và chữ ký đúng hợp đồng | SP giải mã, xác minh và đăng nhập đúng tài khoản |
| SP không có khóa riêng tương ứng | Đăng nhập bị từ chối, không yêu cầu Keycloak tự gửi lại assertion bản rõ |
| Assertion được mã hóa cho khóa của SP khác | Không được giải mã hoặc sử dụng thành công |
| Nội dung mã hóa bị thay đổi | Thông điệp bị từ chối theo các kiểm tra mã hóa và chữ ký áp dụng |
| Chữ ký không đáp ứng hợp đồng | Bị từ chối dù giải mã được |
| Thuật toán ngoài danh sách cho phép | Bị từ chối, không tự thương lượng xuống mức bị cấm |
| Audience hoặc recipient sai | Bị từ chối sau các bước xử lý cần thiết |
| Assertion hết hạn hoặc bị phát lại | Bị từ chối theo điều kiện và cơ chế chống replay |
| SP-initiated và IdP-initiated nếu hỗ trợ | Cả hai luồng dùng cấu hình mã hóa đúng hợp đồng |
| Node SP khác nhau | Mọi node có khóa cùng khả năng giải mã phù hợp |
| Trong và sau quá trình xoay khóa | Thông điệp được xử lý đúng theo giai đoạn chuyển tiếp |

Đừng chỉ kiểm tra kết quả cuối là “có token phiên”. Cần xác minh tài khoản, thuộc tính và quyền được dùng ở SP đúng với assertion đã được xác thực.

### 9.1. Không tạo đường lui bản rõ ngoài ý muốn

Nếu hợp đồng bắt buộc mã hóa, việc giải mã thất bại phải tạo lỗi vận hành, không phải tự động chuyển sang gửi assertion bản rõ. Một đường thử nghiệm tắt mã hóa chỉ được dùng trong môi trường và mục đích đã kiểm soát, không trở thành phương án dự phòng ngầm trong sản xuất.

Nếu đối tác chưa có khả năng xử lý mã hóa, đây là một giới hạn tích hợp cần được giải quyết rõ ràng. Chữ ký và HTTPS vẫn cần thiết, nhưng không nên mô tả chúng như đã đáp ứng yêu cầu mã hóa assertion khi yêu cầu đó chưa được thực hiện.

## 10. Xoay khóa mã hóa không làm gián đoạn

Xoay khóa mã hóa khác với chỉ thay chứng thư ký của Keycloak. Bên giữ khóa giải mã là SP, nên hai bên phải phối hợp.

Một quy trình khi SP hỗ trợ giữ nhiều khóa giải mã có thể gồm:

1. SP tạo cặp khóa mới và đưa khóa riêng mới vào mọi node nhận SAML.
2. SP vẫn giữ khóa riêng cũ trong giai đoạn chuyển tiếp.
3. SP công bố hoặc cung cấp chứng thư công khai mới qua quy trình tin cậy.
4. Keycloak được cập nhật để mã hóa bằng khóa mới theo cơ chế thực tế của client.
5. Hai bên kiểm thử thông điệp mới trên mọi node và các luồng áp dụng.
6. Sau khi hết cửa sổ thông điệp cũ có thể còn hợp lệ cùng khoảng chuyển tiếp đã thống nhất, SP loại khóa cũ theo quy trình.

Không giả định Keycloak sẽ tự chọn khóa mới chỉ vì metadata đã xuất hiện thêm một chứng thư. Cần kiểm chứng cách chọn khóa hoặc chuyển cấu hình của phiên bản đang dùng.

### 10.1. Vì sao phải giữ khóa cũ trong một khoảng thời gian?

Một response có thể được tạo ngay trước thời điểm chuyển khóa nhưng đến SP sau đó. Nếu SP đã xóa khóa cũ, response vẫn còn hiệu lực về thời gian nhưng không giải mã được.

Khoảng chuyển tiếp cần dựa vào thời gian sống thông điệp, thời gian vận chuyển có thể chấp nhận và kế hoạch cập nhật giữa các node. Không giữ khóa cũ vô thời hạn chỉ vì có thể còn thông điệp cũ.

Nếu khóa riêng cũ bị lộ, quy trình ứng cứu phải ưu tiên giới hạn ảnh hưởng theo quyết định bảo mật. Không áp dụng máy móc một cửa sổ chồng lấp dài như khi xoay khóa có kế hoạch.

### 10.2. Khi SP chỉ hỗ trợ một khóa

Có thể cần cửa sổ bảo trì hoặc một phương án chuyển đổi được sản phẩm hỗ trợ. Lập kế hoạch cho những response đang trên đường, thứ tự cập nhật và cách quay lui.

Không chữa hạn chế một khóa bằng việc sao chép private key giữa các đối tác độc lập. Mỗi SP cần giữ ranh giới khóa của mình để một sự cố không làm lộ assertion của nhiều bên.

## 11. Vận hành trong hệ thống nhiều node

Lỗi giải mã xuất hiện một phần số lần đăng nhập thường liên quan đến cấu hình không đồng nhất:

```text
Keycloak gửi bằng khóa mới
  → SP node A có private key mới: thành công
  → SP node B chỉ có private key cũ: thất bại
```

Hoặc một node vẫn dùng phiên bản thư viện chỉ hỗ trợ thuật toán khác.

Cần kiểm tra:

- Mọi node Keycloak dùng cùng cấu hình client có hiệu lực.
- Mọi node SP có đúng khóa riêng và quyền sử dụng khóa.
- Kho khóa tập trung, KMS hoặc HSM nếu có sẵn sàng với tải thực tế.
- Thuật toán được hỗ trợ đồng nhất giữa các node.
- Cấu hình sau khởi động lại hoặc mở rộng node vẫn đầy đủ.

Mã hóa làm tăng chi phí xử lý và kích thước thông điệp. Đo độ trễ, tải CPU, giới hạn kích thước POST và đường qua proxy bằng dữ liệu thử nghiệm có số lượng thuộc tính tương đương thực tế.

Không dùng việc bỏ bớt kiểm tra chữ ký hoặc điều kiện giao thức để bù hiệu năng giải mã.

## 12. Chẩn đoán theo loại lỗi

| Biểu hiện | Điểm cần kiểm tra |
|---|---|
| SP báo không hỗ trợ encrypted assertion | Khả năng sản phẩm, phiên bản và dạng cấu trúc được nhận |
| Không tìm thấy khóa giải mã | Private key, alias, kho khóa và node xử lý |
| Giải mã khóa nội dung thất bại | Cặp khóa, cơ chế vận chuyển khóa và tham số OAEP nếu dùng |
| Không hỗ trợ thuật toán nội dung | URI thuật toán, thư viện và chính sách mật mã phía SP |
| Giải mã được nhưng chữ ký không hợp lệ | Chứng thư ký IdP, phạm vi chữ ký và cấu hình xử lý |
| Chữ ký hợp lệ nhưng assertion bị từ chối | Issuer, audience, recipient, thời hạn, request correlation hoặc replay |
| Chỉ lỗi sau xoay khóa | Thứ tự triển khai, cấu hình chưa nạp hoặc thông điệp dùng khóa cũ |
| Chỉ lỗi một phần số lần đăng nhập | Khác biệt node, key store hoặc đường cân bằng tải |
| Metadata mới nhưng vẫn dùng khóa cũ | Cơ chế cập nhật và lựa chọn khóa thực tế |

Không gộp mọi lỗi thành “chứng thư sai”. Chứng thư ký IdP và chứng thư mã hóa SP nằm ở hai phía khác nhau của luồng.

### 12.1. Hạn chế rò rỉ qua thông báo lỗi

Lỗi giải mã không nên trả cho bên ngoài những chi tiết có thể trở thành oracle về padding, khóa hoặc cấu trúc bản rõ. Dùng thư viện được duy trì, xử lý lỗi theo khuyến nghị sản phẩm và trả thông báo phù hợp cho người dùng.

Thông tin chẩn đoán chi tiết cần ở hệ thống log nội bộ được kiểm soát, gắn mã tương quan. Đồng thời giới hạn kích thước thông điệp, tài nguyên xử lý XML và tần suất yêu cầu theo khả năng nền tảng để tránh lạm dụng chi phí giải mã.

Không tự khẳng định mọi nhánh lỗi có thời gian hằng định chỉ vì giao diện hiển thị cùng một câu. Đánh giá dựa trên thiết kế và khả năng bảo vệ của thành phần xử lý mật mã.

## 13. Khi Keycloak là bên nhận assertion mã hóa

Nếu Keycloak làm broker nhận SAML từ IdP bên ngoài, chiều của khóa thay đổi:

```text
IdP bên ngoài mã hóa bằng khóa công khai dành cho Keycloak
Keycloak giữ khóa riêng tương ứng để giải mã
```

Trong trường hợp này, cần cấu hình khả năng nhận assertion mã hóa của identity provider cùng các khóa phù hợp được Keycloak sử dụng theo phiên bản triển khai. Metadata và chứng thư công bố cho IdP phải tương ứng với khóa mà Keycloak thực sự có thể dùng để giải mã.

Đây là cấu hình khác với việc nhập chứng thư SP vào một SAML client để Keycloak mã hóa response gửi đi. Không trộn hai chiều chỉ vì đều sử dụng chứng thư X.509.

Nếu Keycloak tiếp tục phát hành assertion cho một SP khác, thông điệp đầu ra là một quan hệ tin cậy mới, có khóa, thuật toán và chính sách riêng. Không mặc định nội dung mã hóa nhận vào được chuyển nguyên vẹn sang phía sau.

## 14. Tình huống thực tế

Một tổ chức tích hợp Keycloak với ba SP:

- SP A hỗ trợ mã hóa assertion và thuật toán đáp ứng chính sách hiện hành.
- SP B có hỗ trợ mã hóa nhưng chỉ tương thích với một tập thuật toán không còn được tổ chức cho phép.
- SP C hỗ trợ tập thuật toán cần thiết nhưng mỗi node đang giữ một phiên bản khóa khác nhau.

Với SP A, hai bên cấu hình theo hợp đồng, kiểm thử chữ ký, mã hóa, các điều kiện SAML và quy trình xoay khóa.

Với SP B, nhóm tích hợp không chỉ tắt mã hóa rồi coi yêu cầu đã hoàn thành. Họ xác định phương án nâng cấp hoặc thay đổi tích hợp đáp ứng yêu cầu trước khi đưa dữ liệu thuộc phạm vi bắt buộc mã hóa vào vận hành.

Với SP C, lỗi một phần số lần đăng nhập được truy đến khác biệt private key giữa các node. Sau khi triển khai khóa đồng nhất, họ kiểm tra lại bằng kết nối qua từng node và response được tạo ở cả hai phía của mốc chuyển khóa.

Cả ba trường hợp đều được đánh giá theo khả năng thực tế của đối tác, nhưng giữ cùng mục tiêu: chỉ đúng SP đọc được assertion, đúng IdP được tin và không phát sinh đường hạ cấp ngoài ý muốn.

## 15. Tiêu chí hoàn thành

Một tích hợp mã hóa assertion sẵn sàng vận hành cần có:

- Hợp đồng xác định rõ khi nào bắt buộc mã hóa và dạng assertion SP hỗ trợ.
- Tập thuật toán cùng tham số đáp ứng cả hai bên và chính sách tổ chức.
- Chứng thư mã hóa đúng SP, được nhận qua quy trình tin cậy.
- Private key chỉ ở phía cần giải mã và được quản lý như bí mật.
- Chính sách chữ ký cùng các kiểm tra SAML được kiểm chứng sau xử lý mã hóa.
- Kiểm thử âm về sai khóa, thuật toán, chữ ký, audience và replay.
- Cấu hình đồng nhất trên mọi node và quy trình xoay khóa đã thử.
- Cách chẩn đoán không làm lộ bản rõ, khóa riêng hoặc chi tiết có thể bị lạm dụng.

Mã hóa assertion hiệu quả khi được xem là một phần của hợp đồng SAML hoàn chỉnh. Khả năng tương thích, phân tách vai trò khóa và kiểm chứng phía nhận quyết định giá trị của nó trong vận hành.