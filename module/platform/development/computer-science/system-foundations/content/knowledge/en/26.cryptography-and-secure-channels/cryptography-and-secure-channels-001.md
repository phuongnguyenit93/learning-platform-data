# Mục tiêu bảo mật: bí mật, toàn vẹn, xác thực và chống phát lại

## 1. Vì sao hệ thống cần các mục tiêu bảo mật?

Dữ liệu trong một hệ thống máy tính liên tục được tạo, lưu trữ, xử lý và truyền qua mạng. Một ứng dụng có thể lưu hồ sơ trong ổ đĩa, gửi yêu cầu đến máy chủ, nhận dữ liệu từ dịch vụ khác rồi cập nhật cơ sở dữ liệu. Trong suốt quá trình đó, dữ liệu có thể bị đọc trộm, sửa đổi, giả mạo nguồn gửi hoặc gửi lại một thông điệp cũ để tạo ra hành động ngoài ý muốn.

**Mật mã học (cryptography)** cung cấp các thuật toán và giao thức để bảo vệ dữ liệu trước những kiểu đe dọa này. Tuy nhiên, một thuật toán riêng lẻ hiếm khi giải quyết toàn bộ bài toán. Hệ thống cần xác định mục tiêu bảo mật, chọn cơ chế phù hợp, quản lý khóa và áp dụng cơ chế đó đúng cách trong giao thức.

Bài học này tập trung vào bốn mục tiêu thường gặp:

1. **Bí mật (confidentiality):** chỉ chủ thể được phép mới có thể hiểu dữ liệu.
2. **Toàn vẹn (integrity):** phát hiện được dữ liệu bị thay đổi trái phép.
3. **Xác thực (authentication):** kiểm tra danh tính của chủ thể hoặc nguồn gốc thông điệp.
4. **Chống phát lại (replay protection):** ngăn thông điệp hợp lệ đã ghi nhận trước đó bị gửi lại để lặp lại một hành động.

Bốn mục tiêu có liên quan nhưng không đồng nghĩa. Mã hóa có thể giữ bí mật mà không phát hiện việc sửa dữ liệu; một mã kiểm tra toàn vẹn có thể phát hiện sửa đổi nhưng không chứng minh người gửi là ai; xác thực nguồn gửi cũng không tự động ngăn một thông điệp cũ bị gửi lại.

## 2. Bốn mục tiêu bảo mật

| Mục tiêu | Câu hỏi cần trả lời | Đe dọa điển hình | Cơ chế thường dùng |
|---|---|---|---|
| Bí mật | Người không có quyền có đọc được nội dung không? | Nghe lén, đánh cắp bản sao dữ liệu | Mã hóa và quản lý khóa |
| Toàn vẹn | Dữ liệu có bị sửa mà không bị phát hiện không? | Sửa nội dung, thay tham số, làm hỏng thông điệp | MAC, chữ ký số, AEAD; hàm băm khi giá trị băm được bảo vệ |
| Xác thực | Ta đang giao tiếp với ai, hoặc dữ liệu đến từ nguồn nào? | Giả mạo máy chủ, giả mạo người gửi, giả mạo thông điệp | Mật khẩu, giao thức thử thách-đáp ứng, MAC, chữ ký số, chứng thư số |
| Chống phát lại | Một yêu cầu cũ có thể được chấp nhận lần nữa không? | Ghi lại rồi gửi lại thông điệp hợp lệ | Nonce, số thứ tự, dấu thời gian, bộ nhớ chống trùng lặp |

Một hệ thống thực tế thường kết hợp nhiều cơ chế. Ví dụ, một kênh mạng an toàn có thể dùng mật mã khóa công khai để xác thực máy chủ và thiết lập khóa phiên, sau đó dùng mã hóa đối xứng có xác thực để bảo vệ từng bản tin.

### 2.1. Bí mật: giới hạn người có thể đọc dữ liệu

Bí mật có nghĩa là nội dung chỉ có thể được hiểu bởi chủ thể nắm giữ quyền hoặc khóa cần thiết. Cơ chế mật mã chủ yếu để đạt mục tiêu này là **mã hóa (encryption)**.

Một thuật toán mã hóa nhận bản rõ và khóa, tạo ra bản mã. Người không có khóa phù hợp chỉ nhìn thấy bản mã, còn người được cấp khóa có thể giải mã để lấy lại nội dung.

    Bản rõ + khóa mã hóa
             |
             v
          Mã hóa
             |
             v
           Bản mã
             |
             | lưu trữ hoặc truyền qua mạng
             v
      Người nhận có khóa phù hợp
             |
             v
          Giải mã
             |
             v
           Bản rõ

Có hai nhóm cơ chế thường gặp:

- **Mã hóa đối xứng:** bên gửi và bên nhận dùng cùng một khóa bí mật hoặc các khóa suy ra từ cùng bí mật. Các thuật toán như AES và ChaCha20 thường được dùng để bảo vệ lượng dữ liệu lớn vì hiệu quả cao.
- **Mật mã khóa công khai:** dùng một cặp khóa có quan hệ toán học, gồm khóa công khai và khóa riêng. Cơ chế này thường hỗ trợ xác thực, chữ ký số hoặc thiết lập bí mật chung; trong các giao thức hiện đại, nó thường không dùng để mã hóa trực tiếp toàn bộ luồng dữ liệu lớn.

Trong một giao thức lai, hai bên dùng cơ chế khóa công khai để xác thực hoặc thỏa thuận bí mật phiên, sau đó dùng khóa đối xứng được dẫn xuất để mã hóa dữ liệu. Cách này kết hợp khả năng thiết lập khóa giữa các bên chưa chia sẻ bí mật từ trước với hiệu năng của mã hóa đối xứng.

**Mã hóa dữ liệu khi truyền** bảo vệ nội dung trên đường đi giữa các điểm cuối của kênh. **Mã hóa dữ liệu khi lưu trữ** bảo vệ bản sao dữ liệu trên thiết bị hoặc hệ thống lưu trữ khi kẻ tấn công lấy được phương tiện lưu trữ hay bản sao mà không có khóa. Hai tình huống có rủi ro khác nhau: mã hóa ổ đĩa không tự bảo vệ dữ liệu khỏi một ứng dụng đã được cấp quyền đọc khi hệ thống đang mở khóa.

Mã hóa cũng không che giấu mọi thông tin. Kích thước gói tin, thời điểm truyền, địa chỉ mạng và tần suất liên lạc có thể vẫn quan sát được. Đây là **siêu dữ liệu (metadata)**; muốn giảm lộ lọt siêu dữ liệu cần thêm các kỹ thuật và thiết kế riêng.

### 2.2. Toàn vẹn: phát hiện thay đổi trái phép

Toàn vẹn đảm bảo bên nhận có thể phát hiện dữ liệu đã bị thay đổi trong quá trình lưu trữ hoặc truyền tải. Thay đổi có thể là sửa một bit, thay số tiền, đổi người nhận hoặc chèn thêm trường vào một thông điệp.

Một **hàm băm mật mã (cryptographic hash function)** nhận dữ liệu có độ dài bất kỳ và tạo ra giá trị băm có độ dài cố định. Hàm băm tốt được thiết kế để rất khó tìm hai đầu vào khác nhau có cùng giá trị băm hoặc tìm đầu vào phù hợp với một giá trị băm cho trước.

Ví dụ, hệ thống có thể tính giá trị băm của một tệp sau khi tải xuống rồi so sánh với giá trị băm được công bố qua một kênh đáng tin cậy. Nếu hai giá trị khác nhau, tệp đã bị thay đổi hoặc hư hỏng. Nhưng nếu kẻ tấn công có thể thay cả tệp lẫn giá trị băm đi kèm, phép so sánh đó không chứng minh được nguồn gốc hay tính xác thực.

Để chống sửa đổi bởi đối thủ, hệ thống cần bảo vệ giá trị kiểm tra bằng một bí mật hoặc một khóa riêng:

- **Mã xác thực thông điệp (MAC):** bên gửi và bên nhận chia sẻ khóa bí mật. Bên gửi tính mã từ thông điệp và khóa; bên nhận dùng khóa đó kiểm tra. HMAC là một cách xây dựng MAC phổ biến dựa trên hàm băm.
- **Chữ ký số (digital signature):** người ký dùng khóa riêng để ký dữ liệu; người nhận dùng khóa công khai tương ứng để kiểm tra. Chữ ký có thể hỗ trợ xác minh nguồn gốc và phát hiện thay đổi, với điều kiện khóa công khai được gắn đúng với danh tính cần tin cậy.
- **Mã hóa có xác thực (authenticated encryption):** kết hợp bảo vệ bí mật và kiểm tra tính toàn vẹn/xác thực của bản mã. Các cơ chế AEAD như AES-GCM và ChaCha20-Poly1305 được dùng rộng rãi trong các giao thức hiện đại.

Một giá trị băm đơn thuần không phải là MAC và cũng không phải chữ ký số. Nếu không có khóa bí mật hoặc chữ ký được xác minh bằng khóa đáng tin cậy, kẻ tấn công có thể sửa dữ liệu rồi tính lại giá trị băm.

### 2.3. Xác thực: kiểm tra danh tính và nguồn gốc

**Xác thực (authentication)** trả lời câu hỏi “chủ thể đang giao tiếp là ai?” hoặc “thông điệp này có thực sự đến từ nguồn có thẩm quyền không?”. Cần phân biệt ít nhất hai dạng:

- **Xác thực thực thể (entity authentication):** kiểm tra người dùng, máy chủ hoặc thiết bị đang tham gia phiên giao tiếp.
- **Xác thực nguồn gốc dữ liệu (data-origin authentication):** kiểm tra thông điệp được tạo bởi một chủ thể nắm giữ khóa hoặc thông tin xác thực phù hợp và chưa bị thay đổi.

Các cách xác thực phổ biến gồm:

**Mật khẩu.** Người dùng chứng minh quyền truy cập bằng một bí mật đã đăng ký. Máy chủ nên lưu giá trị băm mật khẩu bằng thuật toán chuyên dụng cho mật khẩu, có salt riêng cho từng tài khoản và cấu hình chi phí đủ lớn, thay vì lưu mật khẩu dạng rõ hoặc dùng một hàm băm nhanh thông thường. Xác thực bằng mật khẩu vẫn có thể bị lừa đảo, dò đoán hoặc đánh cắp.

**Thử thách-đáp ứng (challenge-response).** Bên xác thực gửi một giá trị thử thách mới; bên được xác thực tạo câu trả lời phụ thuộc vào thử thách và bí mật của mình. Nếu thử thách mới được tạo và kiểm tra đúng cách, bản ghi câu trả lời cũ không thể được dùng lại như một bằng chứng mới.

**MAC.** Bên nhận xác minh thông điệp có mã MAC hợp lệ. Điều này chứng minh thông điệp được tạo bởi một bên biết khóa dùng chung, nhưng nếu nhiều bên cùng giữ khóa thì MAC không phân biệt được chính xác bên nào đã tạo thông điệp.

**Chữ ký số.** Bên nhận xác minh chữ ký bằng khóa công khai. Chữ ký giúp kiểm tra dữ liệu được ký và việc người ký nắm giữ khóa riêng tương ứng. Tuy nhiên, chữ ký chỉ gắn với một danh tính cụ thể khi có cơ chế tin cậy để xác nhận khóa công khai thuộc về danh tính đó, chẳng hạn chứng thư số và hạ tầng khóa công khai (PKI), hoặc một quy trình xác minh khóa độc lập.

Trong giao tiếp mạng, **chứng thư số (digital certificate)** thường liên kết tên máy chủ hoặc danh tính với khóa công khai. Trình khách phải kiểm tra chuỗi chứng thư, tên máy chủ, thời hạn, mục đích sử dụng và trạng thái tin cậy theo chính sách. Chỉ nhận được một chứng thư không có nghĩa máy chủ đã được xác thực.

Xác thực máy chủ cũng không đồng nghĩa với xác thực người dùng của ứng dụng. Một kết nối HTTPS có thể xác thực đúng máy chủ ngân hàng, nhưng ngân hàng vẫn cần quy trình đăng nhập, xác thực bổ sung và phân quyền để xác định khách hàng nào đang sử dụng dịch vụ.

### 2.4. Chống phát lại: bảo vệ tính mới của thông điệp

**Tấn công phát lại (replay attack)** xảy ra khi kẻ tấn công ghi lại một thông điệp hợp lệ rồi gửi lại nó vào thời điểm khác. Kẻ tấn công có thể không cần giải mã hoặc sửa nội dung. Nếu hệ thống chấp nhận thông điệp cũ như một yêu cầu mới, hành động có thể bị thực hiện lặp lại.

Ví dụ, một yêu cầu chuyển tiền đã được ký hoặc xác thực có thể vẫn là thông điệp hợp lệ về mặt mật mã. Nếu máy chủ không kiểm tra tính mới và trạng thái giao dịch, việc gửi lại cùng yêu cầu có thể dẫn đến xử lý hai lần.

Các cơ chế chống phát lại thường gồm:

- **Nonce:** giá trị dùng một lần. Bên nhận lưu hoặc kiểm tra nonce đã dùng để từ chối yêu cầu lặp lại. Trong thử thách-đáp ứng, nonce mới giúp chứng minh bên kia đang phản hồi một phiên thử thách hiện tại.
- **Số thứ tự (sequence number):** mỗi thông điệp có số tăng dần hoặc bộ đếm theo phiên. Bên nhận chỉ chấp nhận số thứ tự nằm trong phạm vi hợp lệ và chưa được xử lý.
- **Dấu thời gian (timestamp):** thông điệp mang thời điểm tạo; bên nhận chỉ chấp nhận thông điệp trong một cửa sổ thời gian cho phép. Cách này phụ thuộc đồng hồ đủ đồng bộ và thường vẫn cần lưu mã định danh để loại trùng trong cửa sổ.
- **Mã định danh giao dịch và trạng thái đã xử lý:** máy chủ lưu các yêu cầu đã hoàn tất hoặc đang xử lý. Khi nhận lại cùng mã định danh, máy chủ trả kết quả đã có hoặc từ chối thực hiện lần nữa.

Cần phân biệt **nonce của thuật toán mã hóa** với **cơ chế chống phát lại ở tầng giao thức**. Với AEAD, nonce thường phải duy nhất theo khóa để bảo đảm an toàn của thuật toán. Nhưng việc một bản mã cũ được gửi lại nguyên vẹn vẫn có thể vượt qua kiểm tra xác thực nếu bên nhận không có trạng thái hoặc số thứ tự để nhận ra bản tin đã được chấp nhận trước đó. Vì vậy, chỉ tạo nonce khi mã hóa chưa đủ để chống phát lại.

Chống phát lại cũng liên quan đến thiết kế nghiệp vụ. Một API có thể dùng khóa idempotency hoặc mã giao dịch duy nhất để cùng một yêu cầu được gửi lại do lỗi mạng mà không tạo thêm giao dịch. Đây là cơ chế xử lý trùng ở tầng ứng dụng; nó bổ sung cho các bảo vệ mật mã ở tầng kênh.

## 3. Cơ chế mật mã thường kết hợp như thế nào?

Không có một thuật toán duy nhất đáp ứng mọi mục tiêu. Bảng sau tóm tắt vai trò của các cơ chế quan trọng:

| Cơ chế | Bí mật | Toàn vẹn | Xác thực | Chống phát lại |
|---|---|---|---|---|
| Mã hóa đối xứng thông thường | Có, nếu khóa được giữ bí mật | Không tự bảo đảm | Không tự xác thực người gửi | Không tự ngăn phát lại |
| Hàm băm mật mã | Không | Chỉ giúp so sánh nếu giá trị băm được bảo vệ | Không tự xác thực nguồn | Không |
| MAC / HMAC | Không | Có | Có theo nghĩa bên tạo biết khóa dùng chung | Không tự ngăn phát lại |
| Chữ ký số | Không | Có với dữ liệu được ký | Có nếu khóa công khai được gắn đúng danh tính | Không tự ngăn phát lại |
| AEAD | Có | Có | Xác thực dữ liệu theo khóa phiên | Cần số thứ tự hoặc trạng thái giao thức |
| Nonce, bộ đếm, dấu thời gian | Không | Không tự bảo vệ nội dung | Không tự xác thực danh tính | Có thể hỗ trợ khi được gắn với thông điệp đã xác thực và được kiểm tra đúng |

### 3.1. Mã hóa có xác thực và dữ liệu liên quan

AEAD là viết tắt của **Authenticated Encryption with Associated Data**. Cơ chế này nhận bản rõ, khóa, nonce và có thể thêm dữ liệu liên quan (associated data, AAD). Kết quả gồm bản mã và thẻ xác thực. Bên nhận cần xác minh thẻ trước khi sử dụng bản rõ.

AAD không nhất thiết phải được mã hóa, nhưng được bảo vệ toàn vẹn. Ví dụ, một giao thức có thể mã hóa phần thân thông điệp nhưng đưa phiên bản giao thức, loại bản tin hoặc một số trường tiêu đề vào AAD để ngăn kẻ tấn công sửa các trường đó.

Một yêu cầu quan trọng là **không được tái sử dụng nonce theo cách bị cấm với cùng khóa**. Với AES-GCM, việc lặp nonce dưới cùng một khóa có thể làm suy giảm nghiêm trọng tính bí mật và toàn vẹn. Giao thức cần thiết kế cách tạo, phân phối và theo dõi nonce hoặc bộ đếm một cách nhất quán.

AEAD bảo vệ một bản tin trong phạm vi khóa và tham số của nó. Nó không tự quyết định người dùng có quyền chuyển tiền, không tự quản lý vòng đời tài khoản và không tự ngăn một yêu cầu hợp lệ được gửi lại ở cấp nghiệp vụ.

### 3.2. Quản lý khóa là điều kiện nền tảng

Độ an toàn của hệ thống phụ thuộc nhiều vào cách tạo, lưu trữ, phân phối, sử dụng, luân chuyển và thu hồi khóa. Một thuật toán tốt không thể bù cho khóa bị lộ hoặc dùng sai.

Các nguyên tắc quan trọng gồm:

- Tạo khóa bằng bộ sinh số ngẫu nhiên mật mã phù hợp, không dùng giá trị dễ đoán như ngày sinh hoặc chuỗi cố định.
- Giới hạn quyền truy cập khóa; chỉ thành phần cần dùng mới được phép lấy hoặc sử dụng khóa.
- Tách khóa theo mục đích và ngữ cảnh, tránh dùng một khóa cho nhiều chức năng không liên quan.
- Có quy trình luân chuyển và thu hồi khi khóa hết hạn, bị lộ hoặc không còn được tin cậy.
- Không ghi khóa bí mật vào mã nguồn, nhật ký, ảnh chụp màn hình hoặc kho lưu trữ không phù hợp.
- Dùng giao thức và thư viện đã được kiểm chứng thay vì tự thiết kế thuật toán mật mã.

**Dẫn xuất khóa (key derivation)** biến một bí mật đầu vào thành các khóa có mục đích cụ thể. Ví dụ, một giao thức có thể dùng hàm dẫn xuất khóa như HKDF để tạo khóa gửi, khóa nhận và các khóa phụ từ bí mật phiên. Việc tách khóa theo hướng và mục đích giúp giảm nguy cơ dùng nhầm cùng một khóa cho nhiều vai trò.

## 4. Kênh truyền an toàn: kết hợp các mục tiêu trong giao tiếp mạng

Một **kênh an toàn (secure channel)** là cơ chế giao tiếp giúp hai đầu cuối trao đổi dữ liệu với các thuộc tính bảo mật đã xác định. Một kênh điển hình cần thiết lập danh tính hoặc niềm tin, tạo khóa phiên, bảo vệ từng bản tin và quản lý trạng thái phiên.

TLS (Transport Layer Security) là giao thức phổ biến để bảo vệ kết nối giữa ứng dụng khách và máy chủ, chẳng hạn HTTPS sử dụng TLS bên dưới HTTP. Ở mức khái quát, một phiên TLS hiện đại có các bước:

1. **Thương lượng tham số:** hai bên thống nhất phiên bản và bộ thuật toán được hỗ trợ.
2. **Xác thực và thiết lập bí mật phiên:** máy chủ có thể gửi chứng thư và chứng minh quyền sở hữu khóa riêng; hai bên thực hiện trao đổi khóa để có bí mật chung.
3. **Dẫn xuất khóa:** hai bên dẫn xuất các khóa phiên từ bí mật chung và dữ liệu bắt tay.
4. **Bảo vệ dữ liệu ứng dụng:** các bản ghi được mã hóa và xác thực bằng cơ chế AEAD cùng trạng thái phiên.
5. **Kết thúc phiên:** giao thức quản lý việc kết thúc để các bên không hiểu nhầm trạng thái kết nối.

Có thể hình dung luồng bảo vệ như sau:

    Ứng dụng khách                              Máy chủ
          |                                         |
          |---- thương lượng và trao đổi khóa ---->|
          |<--- chứng thư / bằng chứng cần thiết --|
          |                                         |
          |       xác minh danh tính,               |
          |       dẫn xuất khóa phiên               |
          |                                         |
          |==== bản tin AEAD có trạng thái ========>|
          |<=== bản tin AEAD có trạng thái =========|
          |                                         |
          |          kết thúc phiên                |

Trong một kết nối TLS, các bản ghi được bảo vệ bằng khóa phiên và trạng thái của kết nối. Số thứ tự bản ghi được dùng trong quá trình tạo và kiểm tra dữ liệu xác thực, giúp phát hiện bản ghi bị lặp, bỏ qua hoặc sắp xếp sai trong phiên. Đây là ví dụ về việc kết hợp toàn vẹn, xác thực dữ liệu và chống phát lại ở tầng giao thức.

TLS 1.3 có chế độ dữ liệu sớm 0-RTT để giảm độ trễ khi nối lại phiên. Dữ liệu 0-RTT có thể bị phát lại trong một số mô hình triển khai, vì vậy máy chủ và ứng dụng phải hạn chế loại thao tác được phép thực hiện ở chế độ này hoặc có biện pháp chống phát lại phù hợp. Đây là ví dụ cho thấy một giao thức có nhiều cơ chế bảo vệ vẫn cần hiểu rõ điều kiện áp dụng của từng chế độ.

### 4.1. Kênh an toàn bảo vệ đoạn đường nào?

TLS thường bảo vệ dữ liệu giữa hai điểm kết thúc TLS. Nếu kết nối đi qua một proxy hoặc bộ cân bằng tải kết thúc TLS, dữ liệu có thể được giải mã tại điểm đó rồi mã hóa lại trên chặng tiếp theo. Vì vậy, cần xác định rõ ai là hai đầu cuối thực sự của từng kênh.

Khi TLS kết thúc tại máy chủ ứng dụng, nó không tự bảo vệ dữ liệu sau khi ứng dụng giải mã, dữ liệu trong bộ nhớ, ảnh chụp màn hình, nhật ký hoặc bản sao trong cơ sở dữ liệu. Các lớp bảo vệ bổ sung như phân quyền, mã hóa lưu trữ, kiểm soát nhật ký và bảo vệ thiết bị đầu cuối vẫn cần thiết.

Tương tự, một kênh xác thực máy chủ không tự xác thực người dùng cuối. Ứng dụng thường cần xác thực riêng người dùng và kiểm tra quyền của người dùng đối với từng tài nguyên.

## 5. Ví dụ tổng hợp: bảo vệ yêu cầu chuyển tiền qua API

Giả sử ứng dụng ngân hàng gửi yêu cầu chuyển một khoản tiền từ tài khoản A sang tài khoản B. Một yêu cầu có thể chứa danh tính phiên, số tiền, tài khoản nhận và mã định danh giao dịch. Hệ thống cần xem xét cả bốn mục tiêu:

| Mục tiêu | Cách áp dụng trong tình huống |
|---|---|
| Bí mật | Dùng kênh TLS để người quan sát trên mạng không đọc được nội dung yêu cầu và phản hồi. |
| Toàn vẹn | Dùng bảo vệ AEAD của kênh để phát hiện sửa đổi dữ liệu trên đường truyền; máy chủ còn kiểm tra quy tắc và tính hợp lệ của các trường nghiệp vụ. |
| Xác thực | Ứng dụng xác minh đúng máy chủ; máy chủ xác thực người dùng hoặc phiên ứng dụng trước khi xử lý giao dịch. |
| Chống phát lại | Dùng mã giao dịch duy nhất, trạng thái xử lý hoặc khóa idempotency để yêu cầu gửi lại không tạo giao dịch thứ hai; kênh cũng kiểm tra thứ tự bản ghi. |

Một quy trình có thể diễn ra như sau:

1. Ứng dụng thiết lập kết nối TLS và xác minh chứng thư máy chủ.
2. Người dùng đăng nhập; máy chủ xác thực thông tin và tạo phiên hoặc cấp thông tin xác thực cho yêu cầu.
3. Ứng dụng gửi yêu cầu chuyển tiền qua kênh đã bảo vệ, kèm mã định danh giao dịch duy nhất.
4. Máy chủ xác thực phiên, kiểm tra quyền, kiểm tra dữ liệu và kiểm tra mã giao dịch đã được xử lý hay chưa.
5. Máy chủ ghi nhận giao dịch theo cơ chế bảo đảm nhất quán và trả kết quả gắn với mã giao dịch.
6. Nếu ứng dụng mất kết nối rồi gửi lại cùng yêu cầu, máy chủ nhận ra mã đã xử lý và trả kết quả phù hợp thay vì tạo giao dịch mới.

TLS giúp bảo vệ thông điệp trên chặng truyền, nhưng quyết định chuyển tiền có hợp lệ hay không vẫn thuộc logic nghiệp vụ của máy chủ. Một thông điệp có chữ ký hoặc thẻ xác thực hợp lệ không chứng minh rằng số dư đủ, người dùng có quyền với tài khoản hay giao dịch đáp ứng chính sách ngân hàng.

## 6. Những nhầm lẫn thường gặp

**“Đã mã hóa thì dữ liệu chắc chắn không thể bị sửa.”** Mã hóa thông thường chỉ hướng đến bí mật. Cần MAC, chữ ký số hoặc AEAD để phát hiện sửa đổi theo mô hình đe dọa tương ứng.

**“Có hàm băm là có toàn vẹn và xác thực.”** Hàm băm không dùng khóa. Nếu kẻ tấn công thay được cả dữ liệu và giá trị băm, phép kiểm tra vẫn có thể thành công. Muốn xác thực nguồn cần MAC, chữ ký hoặc một kênh tin cậy bảo vệ giá trị băm.

**“Có chữ ký số là người nhận biết chắc danh tính người ký.”** Chữ ký xác minh việc nắm giữ khóa riêng tương ứng. Danh tính chỉ được xác nhận khi có niềm tin phù hợp vào cách khóa công khai được gắn với người hoặc tổ chức đó.

**“Thông điệp đã xác thực thì không thể bị phát lại.”** Một thông điệp cũ có thể vẫn có MAC hoặc chữ ký hợp lệ. Bên nhận cần kiểm tra nonce, số thứ tự, thời gian hoặc trạng thái giao dịch để nhận ra việc gửi lại.

**“Nonce trong mã hóa tự động ngăn mọi cuộc phát lại.”** Nonce giúp thuật toán hoạt động an toàn theo yêu cầu của nó; bên nhận vẫn cần trạng thái giao thức để từ chối một bản tin cũ được gửi lại nguyên vẹn.

**“HTTPS bảo vệ toàn bộ dữ liệu của ứng dụng.”** HTTPS bảo vệ chặng truyền giữa hai điểm kết thúc TLS. Dữ liệu sau khi giải mã, dữ liệu lưu trữ, quyền truy cập và các chặng mạng khác cần được bảo vệ riêng.

**“Xác thực đồng nghĩa với phân quyền.”** Xác thực xác định chủ thể; phân quyền quyết định chủ thể đó được phép làm gì. Một người dùng hợp lệ vẫn có thể không được phép truy cập một tài khoản hoặc thao tác cụ thể.

## 7. Đánh giá thiết kế bảo mật

Khi xem xét một hệ thống, hãy đặt các câu hỏi theo từng mục tiêu:

- **Bí mật:** dữ liệu nào cần giữ kín, trong thời gian nào, trước ai? Khóa được lưu và phân phối ra sao?
- **Toàn vẹn:** những trường nào cần được bảo vệ? Cơ chế kiểm tra có bao phủ cả tiêu đề, dữ liệu liên quan và ngữ cảnh phiên không?
- **Xác thực:** cần xác thực máy chủ, người dùng, thiết bị hay nguồn dữ liệu? Cách liên kết khóa với danh tính có đáng tin cậy không?
- **Chống phát lại:** thông điệp nào có thể gây tác dụng phụ nếu được gửi hai lần? Hệ thống dùng nonce, bộ đếm, dấu thời gian hay mã giao dịch nào để phát hiện trùng?
- **Quản lý khóa:** khóa được tạo, cấp quyền, luân chuyển và thu hồi như thế nào? Có khóa dùng chung quá rộng hoặc bị ghi vào log không?
- **Phạm vi bảo vệ:** dữ liệu được bảo vệ từ điểm nào đến điểm nào? Có proxy, dịch vụ trung gian hoặc bản sao lưu nào nằm ngoài phạm vi đó không?

Các mục tiêu bảo mật có thể làm tăng chi phí tính toán, độ trễ và độ phức tạp vận hành. Mã hóa và xác thực bản tin tiêu tốn CPU; xác minh chứng thư và thiết lập phiên có chi phí bắt tay; theo dõi chống phát lại cần lưu trạng thái và đồng bộ giữa các máy chủ. Trong hệ phân tán, nhiều máy chủ phải thống nhất cách kiểm tra mã giao dịch và trạng thái phiên để tránh một yêu cầu bị xử lý hai lần ở hai nút khác nhau.

Thiết kế tốt xác định rõ mô hình đe dọa và mức bảo vệ cần thiết, dùng giao thức đã được kiểm chứng, quản lý khóa nghiêm túc và kiểm tra cả các đường đi ngoại lệ như mất kết nối, gửi lại yêu cầu, đổi máy chủ hoặc thu hồi chứng thư.

## 8. Kết nối với nền tảng hệ thống máy tính

Bốn mục tiêu bảo mật gắn trực tiếp với các chủ đề khác của hệ thống máy tính:

- **Biểu diễn nhị phân và logic số:** dữ liệu mật mã cuối cùng vẫn được biểu diễn thành bit; thuật toán xử lý các phép toán trên bit, khối và số học hữu hạn.
- **CPU và bộ nhớ:** mã hóa, băm và xác minh chữ ký tiêu tốn chu kỳ CPU, bộ nhớ và đôi khi tận dụng chỉ thị tăng tốc mật mã của bộ xử lý.
- **Hệ điều hành và tiến trình:** hệ điều hành kiểm soát quyền truy cập khóa, bộ nhớ tiến trình, tệp, thiết bị và giao diện mạng.
- **Mạng máy tính:** giao thức kênh an toàn bảo vệ bản tin khi chúng đi qua các mạng không hoàn toàn đáng tin cậy.
- **Lưu trữ:** mã hóa dữ liệu lưu trữ, kiểm tra tính toàn vẹn của bản sao và quản lý khóa khôi phục.
- **Ảo hóa và container:** nhiều workload có thể chia sẻ nhân, máy chủ và kho bí mật; cấu hình quyền, phân tách namespace và quản lý secret ảnh hưởng đến phạm vi lộ lọt khóa.
- **Hệ phân tán:** xác thực giữa dịch vụ, chống phát lại, xử lý yêu cầu trùng và đồng bộ trạng thái là điều kiện để giao dịch đáng tin cậy.

Khi phân tích một sự cố, hãy xác định dữ liệu bị lộ, bị sửa, bị giả mạo hay bị gửi lại; sau đó tìm cơ chế nào chịu trách nhiệm bảo vệ dữ liệu ở đúng tầng. Cách phân tích này giúp phân biệt lỗi thuật toán, lỗi giao thức, lỗi quản lý khóa và lỗi logic ứng dụng.

