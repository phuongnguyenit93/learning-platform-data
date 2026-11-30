# Phân biệt mã hóa, mã hóa biểu diễn, băm và nén

## 1. Vì sao cần phân biệt các phép biến đổi dữ liệu?

Khi gửi dữ liệu qua mạng hoặc lưu dữ liệu trên thiết bị, ta thường gặp những thao tác có vẻ giống nhau. Chúng đều tạo ra dạng biểu diễn khác của dữ liệu ban đầu, nhưng mục đích và tính chất rất khác nhau.

Trong bài này, **mã hóa** là encryption; **mã hóa biểu diễn** là encoding; **băm** là hashing; **nén** là compression.

Phân biệt rõ bốn khái niệm giúp chọn đúng công cụ cho từng yêu cầu:

- Muốn giữ bí mật nội dung: dùng mã hóa mật mã.
- Muốn biểu diễn byte theo một định dạng tương thích: dùng encoding.
- Muốn tạo dấu vân tay có độ dài cố định để kiểm tra hoặc tra cứu: dùng hàm băm phù hợp.
- Muốn giảm dung lượng lưu trữ hoặc truyền tải: dùng nén.

Không thể thay thế lẫn nhau các phép biến đổi này. Base64 không bảo vệ bí mật; SHA-256 không thể giải mã để lấy lại thông điệp; gzip không xác thực người gửi; và mã hóa mật mã thường không làm dữ liệu nhỏ đi.

Trong chương Mật mã và kênh an toàn, chủ đề này là nền tảng để hiểu TLS, chứng thư số, xác thực thông điệp, lưu trữ mật khẩu và trao đổi dữ liệu an toàn giữa các máy tính.

## 2. Nhìn nhanh bốn phép biến đổi

| Phép biến đổi | Mục đích chính | Có khôi phục dữ liệu gốc không? | Có cần bí mật không? | Ví dụ |
|---|---|---|---|---|
| Mã hóa mật mã (encryption) | Bảo mật nội dung | Có, nếu có khóa phù hợp | Có khóa bí mật hoặc khóa riêng | AES-GCM, ChaCha20-Poly1305 |
| Mã hóa biểu diễn (encoding) | Chuyển đổi cách biểu diễn dữ liệu | Có, bằng quy tắc công khai | Không | UTF-8, Base64, hexadecimal |
| Băm (hashing) | Tạo giá trị đại diện có độ dài cố định | Không thể đảo ngược thực tế với hàm băm mật mã | Không cần khóa đối với hash thông thường | SHA-256, SHA-3 |
| Nén (compression) | Giảm dung lượng dữ liệu | Có với nén không mất dữ liệu; không đầy đủ với nén mất dữ liệu | Không | gzip, zstd, JPEG |

Một cách đặt câu hỏi hữu ích là: **Ta cần dữ liệu bí mật, dễ truyền, dễ so sánh hay nhỏ hơn?** Câu trả lời xác định phép biến đổi cần dùng.

## 3. Mã hóa mật mã (encryption)

**Mã hóa mật mã** biến bản rõ (plaintext) thành bản mã (ciphertext) bằng thuật toán và khóa. Người không có khóa phù hợp không thể khôi phục nội dung trong điều kiện thuật toán và cách triển khai an toàn.

~~~text
Bản rõ + khóa mã hóa
        |
        v
     Thuật toán
        |
        v
Bản mã

Bản mã + khóa giải mã
        |
        v
     Thuật toán
        |
        v
Bản rõ
~~~

Mã hóa nhằm bảo đảm **tính bí mật** (confidentiality). Một người có thể nhìn thấy bản mã nhưng không đọc được nội dung nếu không có khóa. Tuy nhiên, chỉ mã hóa chưa chắc bảo đảm dữ liệu không bị sửa đổi hoặc xác thực đúng nguồn gửi; cần chọn cơ chế có xác thực khi yêu cầu an toàn đầy đủ.

### 3.1. Mã hóa đối xứng

Trong **mã hóa đối xứng** (symmetric encryption), hai phía dùng cùng một khóa bí mật để mã hóa và giải mã, hoặc dùng các khóa liên hệ chặt chẽ được suy ra từ cùng bí mật.

Các thuật toán thường gặp:

- **AES**: thuật toán mã hóa khối được dùng rộng rãi; AES có kích thước khối 128 bit và hỗ trợ khóa 128, 192 hoặc 256 bit.
- **ChaCha20**: thuật toán mã hóa dòng thường được sử dụng cùng Poly1305 để tạo cơ chế mã hóa có xác thực.

Mã hóa đối xứng thường hiệu quả với lượng dữ liệu lớn. Khó khăn quan trọng là phân phối và quản lý khóa: hai bên phải có được khóa bí mật một cách an toàn trước khi trao đổi dữ liệu.

Không nên tự thiết kế thuật toán mã hóa hoặc chế độ hoạt động. Hãy dùng thư viện đã được kiểm chứng và chế độ mã hóa có xác thực (AEAD) khi có thể.

### 3.2. Mã hóa bất đối xứng

Trong **mật mã khóa công khai** (public-key cryptography), mỗi bên có một cặp khóa:

- **Khóa công khai** (public key) có thể chia sẻ.
- **Khóa riêng** (private key) phải được giữ bí mật.

Với cơ chế mã hóa khóa công khai, người gửi dùng khóa công khai của người nhận để bảo vệ dữ liệu; người nhận dùng khóa riêng tương ứng để giải mã. Cơ chế này giúp giải quyết một phần bài toán trao đổi bí mật mà không cần chia sẻ trước cùng một khóa đối xứng.

Các phép toán khóa công khai thường tốn tài nguyên hơn mã hóa đối xứng và có giới hạn về kích thước dữ liệu. Vì vậy, hệ thống thực tế thường dùng **mã hóa lai** (hybrid encryption): cơ chế khóa công khai giúp thiết lập hoặc bảo vệ khóa phiên, còn mã hóa đối xứng bảo vệ phần lớn dữ liệu.

Chữ ký số cũng dùng cặp khóa công khai/riêng, nhưng mục đích là xác thực nguồn gốc và phát hiện thay đổi, không phải mã hóa thông điệp. Không được đồng nhất “mã hóa bằng khóa công khai” với “ký bằng khóa riêng”.

### 3.3. Mã hóa có xác thực (AEAD)

Một kênh an toàn thường cần cả bí mật và khả năng phát hiện sửa đổi. **AEAD** (Authenticated Encryption with Associated Data) kết hợp mã hóa và xác thực để bảo vệ:

- **Dữ liệu bí mật** (plaintext): được mã hóa thành ciphertext.
- **Tính toàn vẹn và xác thực**: bên nhận kiểm tra thẻ xác thực (authentication tag) để phát hiện bản mã hoặc dữ liệu liên quan đã bị sửa.
- **Dữ liệu liên kết bổ sung** (associated data, AAD): không được mã hóa nhưng được xác thực, ví dụ phiên bản giao thức hoặc một số trường header.

Các lựa chọn AEAD phổ biến gồm AES-GCM và ChaCha20-Poly1305. Khi giải mã, ứng dụng chỉ nên sử dụng bản rõ sau khi xác thực thành công; nếu tag sai, thao tác giải mã phải thất bại.

Một nonce (number used once) thường được truyền cùng ciphertext và không cần giữ bí mật, nhưng phải tuân thủ quy tắc của thuật toán. Đặc biệt, với AES-GCM, không được tái sử dụng nonce với cùng khóa. Việc lặp nonce có thể làm hỏng nghiêm trọng bảo đảm an toàn.

~~~text
Khóa + nonce + bản rõ + AAD
              |
              v
             AEAD
              |
              v
       Ciphertext + tag

Khóa + nonce + ciphertext + tag + AAD
              |
              v
         AEAD decrypt
              |
       +------+------+
       |             |
    Tag hợp lệ    Tag không hợp lệ
       |             |
    Bản rõ       Từ chối dữ liệu
~~~

### 3.4. Mã hóa không đồng nghĩa với xác thực danh tính

Nếu một ứng dụng chỉ mã hóa dữ liệu bằng khóa mà nhiều người cùng biết, người nhận có thể đọc dữ liệu nhưng chưa chắc biết ai đã gửi. AEAD xác thực dữ liệu theo khóa, còn xác thực danh tính người hoặc máy cần thêm cơ chế quản lý khóa và danh tính, chẳng hạn chứng thư số và chữ ký trong TLS.

Mã hóa cũng không tự bảo vệ metadata như địa chỉ IP, thời điểm, kích thước gói tin hoặc một số trường giao thức bên ngoài. Kẻ quan sát có thể vẫn suy luận thông tin từ lưu lượng dù không đọc được nội dung.

## 4. Mã hóa biểu diễn (encoding)

**Encoding** chuyển dữ liệu từ dạng biểu diễn này sang dạng khác theo một quy tắc công khai. Nó phục vụ khả năng tương thích, lưu trữ hoặc truyền tải, không nhằm che giấu nội dung.

Một phép encoding thông thường có thể đảo ngược nếu người nhận biết đúng quy tắc và có đủ dữ liệu. Không cần khóa bí mật để giải mã biểu diễn.

### 4.1. Mã hóa ký tự: Unicode và UTF-8

Máy tính lưu trữ byte, trong khi con người làm việc với ký tự. Một bộ mã hóa ký tự quy định cách chuyển các ký tự thành byte và ngược lại.

**Unicode** định nghĩa các mã điểm (code point) cho ký tự. **UTF-8** là một cách mã hóa các mã điểm Unicode thành chuỗi byte có độ dài từ 1 đến 4 byte cho mỗi mã điểm. UTF-8 tương thích với ASCII ở vùng ký tự ASCII.

Ví dụ, ký tự `A` có mã ASCII/Unicode U+0041 và được biểu diễn bằng byte `0x41` trong UTF-8. Một ký tự tiếng Việt có dấu có thể cần nhiều byte. Nếu hai hệ thống dùng sai encoding khi đọc cùng một chuỗi byte, văn bản có thể bị lỗi hiển thị (mojibake).

### 4.2. Base64 và hexadecimal

**Base64** chuyển dữ liệu nhị phân thành một chuỗi ký tự thuộc bảng chữ cái Base64. Nó thường dùng khi cần đặt byte vào định dạng văn bản, chẳng hạn nội dung email, JSON hoặc một số trường giao thức.

Base64 không phải mã hóa mật mã. Bất kỳ ai có chuỗi Base64 đều có thể giải mã bằng thuật toán công khai mà không cần khóa. Dữ liệu Base64 thường dài hơn dữ liệu gốc khoảng một phần ba, chưa tính các ký tự xuống dòng hoặc quy tắc padding.

**Hexadecimal** (hex, hệ thập lục phân) biểu diễn mỗi byte bằng hai chữ số hex. Ví dụ, byte `0x4A` được viết thành chuỗi `4A`. Cách biểu diễn này dễ đọc khi kiểm tra dữ liệu nhị phân, nhưng thường làm độ dài tăng gấp đôi.

~~~text
Byte gốc:       48 65 6C 6C 6F
ASCII:          Hello
Hex:            48656C6C6F
Base64:         SGVsbG8=
~~~

Các chuỗi trong ví dụ đều biểu diễn cùng dãy byte của từ `Hello`. Chúng không cung cấp mức độ bí mật khác nhau.

### 4.3. URL encoding và serialization

URL percent-encoding biểu diễn một số byte bằng ký hiệu phần trăm theo sau là hai chữ số hex. Ví dụ, dấu cách có thể được biểu diễn bằng mã byte hex 20 trong một URI. Mục đích là giúp dữ liệu phù hợp với cú pháp URI, không phải che giấu thông tin.

**Serialization** (tuần tự hóa) chuyển cấu trúc dữ liệu trong chương trình thành một dạng có thể lưu hoặc truyền, ví dụ JSON, Protocol Buffers hoặc CBOR. Serialization và encoding có liên quan nhưng không hoàn toàn đồng nghĩa: serialization xác định cách tổ chức một đối tượng thành dữ liệu, còn encoding quy định cách biểu diễn dữ liệu đó thành byte hoặc ký tự.

Khi nhận dữ liệu, ứng dụng cần kiểm tra cú pháp, kích thước, kiểu và giới hạn trước khi giải tuần tự hóa. Việc dữ liệu được Base64 hoặc UTF-8 hợp lệ không có nghĩa nội dung đã an toàn để xử lý.

## 5. Băm (hashing)

**Hàm băm mật mã** (cryptographic hash function) nhận đầu vào có độ dài bất kỳ và tạo ra một giá trị băm (digest) có độ dài cố định. Ví dụ, SHA-256 tạo digest 256 bit, thường được viết thành 64 chữ số hex.

~~~text
Thông điệp có độ dài bất kỳ
           |
           v
    Hàm băm mật mã
           |
           v
   Digest độ dài cố định
~~~

Hàm băm mật mã được thiết kế để việc tìm ngược đầu vào từ digest là không khả thi về mặt tính toán, và để khó tìm hai đầu vào khác nhau có cùng digest theo các tiêu chí an toàn của hàm.

### 5.1. Các tính chất quan trọng

Một hàm băm mật mã tốt thường cần ba tính chất:

1. **Kháng tiền ảnh (preimage resistance)**: khi biết digest, rất khó tìm một thông điệp bất kỳ tạo ra digest đó.
2. **Kháng tiền ảnh thứ hai (second-preimage resistance)**: khi đã có một thông điệp, rất khó tìm thông điệp khác có cùng digest.
3. **Kháng va chạm (collision resistance)**: rất khó tìm bất kỳ hai thông điệp khác nhau có cùng digest.

Digest có độ dài cố định nên về mặt toán học luôn tồn tại va chạm nếu đầu vào có vô hạn khả năng. Mục tiêu là làm cho việc tìm va chạm trở nên không khả thi với tài nguyên thực tế.

Các hàm băm mật mã phổ biến gồm SHA-256 và SHA-3. MD5 và SHA-1 không còn phù hợp cho các mục đích cần kháng va chạm. Không nên dùng chúng để thiết kế giao thức mới cần bảo đảm an toàn.

### 5.2. Hash không phải mã hóa

Mã hóa có thể đảo ngược khi có khóa giải mã. Hash thông thường không có thao tác giải mã để khôi phục dữ liệu gốc. Nếu đầu vào có không gian nhỏ, kẻ tấn công vẫn có thể thử lần lượt các khả năng rồi so sánh digest. Vì vậy, hash không bảo vệ được một giá trị đơn giản như mã PIN hoặc mật khẩu ngắn nếu dùng trực tiếp.

Hash cũng không tự xác thực nguồn gửi. Nếu Alice gửi thông điệp cùng SHA-256 của thông điệp, kẻ tấn công có thể sửa cả hai rồi gửi tiếp. Người nhận cần một bí mật chung hoặc khóa công khai đáng tin cậy để xác thực nguồn và tính toàn vẹn.

### 5.3. Hash dùng để làm gì?

Hash có thể được dùng cho:

- Kiểm tra dữ liệu có thay đổi so với một digest đáng tin cậy hay không.
- Tạo định danh nội dung trong hệ thống lưu trữ hoặc phân phối tệp.
- Xây dựng cấu trúc dữ liệu như hash table, Merkle tree hoặc content-addressed storage.
- Làm thành phần trong HMAC, chữ ký số và các giao thức mật mã.

Khi tải một tệp, nếu nhà cung cấp công bố SHA-256, người nhận có thể tính digest của tệp rồi so sánh. Việc so sánh chỉ có ý nghĩa xác thực nguồn gốc nếu digest tham chiếu được lấy từ một kênh đáng tin cậy. Nếu kẻ tấn công có thể thay cả tệp lẫn digest, phép kiểm tra không ngăn được việc giả mạo.

### 5.4. HMAC và chữ ký số

**HMAC** (Hash-based Message Authentication Code) kết hợp hàm băm với một khóa bí mật để tạo mã xác thực thông điệp. Người nhận có cùng khóa có thể tính lại HMAC và kiểm tra xem thông điệp có bị sửa đổi hay không, đồng thời xác nhận người gửi thuộc nhóm nắm giữ khóa.

**Chữ ký số** dùng khóa riêng để ký và khóa công khai tương ứng để kiểm tra. Chữ ký giúp xác thực nguồn gốc theo danh tính gắn với khóa và phát hiện thay đổi nội dung. Chữ ký số thường được xây dựng trên hàm băm, nhưng chữ ký và digest là hai khái niệm khác nhau.

| Cơ chế | Có khóa? | Bảo vệ tính toàn vẹn? | Có thể xác thực bên tạo? |
|---|---|---|---|
| Hash thông thường | Không | Chỉ hỗ trợ phát hiện thay đổi nếu digest tham chiếu đáng tin cậy | Không |
| HMAC | Khóa bí mật chung | Có | Xác thực bên nắm khóa chung |
| Chữ ký số | Khóa riêng để ký, khóa công khai để xác minh | Có | Có thể xác thực chủ thể gắn với khóa công khai |
| AEAD | Khóa bí mật | Có | Xác thực dữ liệu theo khóa; danh tính cụ thể cần quản lý khóa phù hợp |

### 5.5. Băm mật khẩu

Mật khẩu không nên được lưu dưới dạng bản rõ hoặc chỉ băm một lần bằng SHA-256. Kẻ tấn công có thể dùng từ điển và GPU để thử rất nhiều mật khẩu nhanh chóng.

Hệ thống xác thực nên dùng **password hashing function** hoặc KDF chuyên dụng có chi phí tính toán/bộ nhớ được điều chỉnh, chẳng hạn Argon2id, scrypt, bcrypt hoặc PBKDF2 theo cấu hình phù hợp.

Mỗi mật khẩu cần một **salt** ngẫu nhiên, riêng biệt. Salt được lưu cùng kết quả băm và không cần giữ bí mật; nó khiến cùng một mật khẩu ở hai tài khoản tạo kết quả khác nhau, đồng thời ngăn việc dùng lại trực tiếp bảng rainbow có sẵn. Một số hệ thống còn dùng pepper như bí mật bổ sung được lưu tách khỏi cơ sở dữ liệu.

Khi người dùng đăng nhập, hệ thống lấy salt và tham số đã lưu, chạy lại password hashing function với mật khẩu vừa nhập rồi so sánh kết quả theo cách an toàn. Việc chọn thuật toán và tham số cần cân nhắc khả năng chống đoán mật khẩu cùng tải xác thực của máy chủ.

## 6. Nén (compression)

**Nén dữ liệu** làm giảm số byte cần để biểu diễn hoặc truyền một nội dung. Thuật toán nén khai thác tính lặp lại, cấu trúc hoặc quy luật thống kê trong dữ liệu.

Nén phù hợp với các câu hỏi:

- Có thể giảm dung lượng tệp hoặc lưu lượng mạng không?
- Dữ liệu có nhiều mẫu lặp hoặc cấu trúc dễ nén không?
- Chi phí CPU để nén và giải nén có đáng so với dung lượng tiết kiệm không?

### 6.1. Nén không mất dữ liệu

**Lossless compression** cho phép khôi phục chính xác từng byte của dữ liệu ban đầu sau khi giải nén. Nó phù hợp với văn bản, mã nguồn, nhật ký, dữ liệu cấu hình và nhiều loại dữ liệu cần bảo toàn chính xác.

Ví dụ:

- gzip/DEFLATE.
- zstd.
- Brotli.
- ZIP với các phương pháp nén không mất dữ liệu.

Không phải dữ liệu nào cũng nén được hiệu quả. Tệp đã nén, dữ liệu ngẫu nhiên hoặc ciphertext thường không còn nhiều mẫu lặp để thuật toán khai thác. Với dữ liệu rất nhỏ, header và metadata của định dạng nén thậm chí có thể làm kết quả lớn hơn đầu vào.

### 6.2. Nén mất dữ liệu

**Lossy compression** loại bỏ một phần thông tin để đạt mức giảm dung lượng lớn hơn. Dữ liệu sau giải nén gần giống dữ liệu gốc theo một tiêu chí cảm nhận hoặc chất lượng, nhưng không thể khôi phục chính xác từng byte.

Ví dụ:

- JPEG thường dùng cho ảnh.
- MP3 hoặc AAC thường dùng cho âm thanh.
- Một số codec video như H.264 hoặc AV1 có chế độ nén mất dữ liệu.

Nén mất dữ liệu phù hợp khi mức sai khác được chấp nhận, chẳng hạn ảnh hiển thị hoặc âm thanh phát trực tuyến. Nó không phù hợp cho dữ liệu cần chính xác tuyệt đối như mã nguồn, khóa mật mã, tệp thực thi hoặc dữ liệu giao dịch.

### 6.3. Tỷ lệ nén và chi phí

Tỷ lệ nén có thể được biểu diễn bằng:

~~~text
Tỷ lệ kích thước = Kích thước sau nén / Kích thước trước nén
~~~

Ví dụ, tệp 10 MB sau nén còn 2 MB có tỷ lệ kích thước 0,2, tức giảm 80% dung lượng. Cần phân biệt tỷ lệ kích thước với cách gọi “compression ratio” của từng công cụ, vì một số công cụ dùng quy ước lấy kích thước trước chia cho kích thước sau.

Nén mạnh hơn thường cần nhiều CPU hoặc bộ nhớ hơn. Hệ thống truyền tải thời gian thực phải cân bằng dung lượng, độ trễ, thông lượng và chi phí tính toán.

## 7. So sánh khả năng đảo ngược và mục tiêu

Một cách phân biệt rõ là xét điều gì xảy ra sau khi nhận dữ liệu đã biến đổi:

| Phép biến đổi | Người nhận cần gì để khôi phục hoặc sử dụng? | Điều gì được bảo đảm? |
|---|---|---|
| Encryption | Khóa giải mã phù hợp và thuật toán | Bí mật; AEAD còn xác thực dữ liệu theo khóa |
| Encoding | Quy tắc giải mã biểu diễn | Khôi phục byte hoặc ký tự theo quy tắc |
| Hashing | Không có thao tác khôi phục; chỉ có thể tính lại để so sánh | Tính chất một chiều và kháng va chạm theo thiết kế |
| Lossless compression | Thuật toán/định dạng giải nén | Khôi phục chính xác dữ liệu |
| Lossy compression | Bộ giải mã tương thích | Khôi phục gần đúng theo đặc tính codec |

Các phép biến đổi cũng có thể kết hợp. Ví dụ, một ứng dụng có thể tuần tự hóa đối tượng thành byte, nén byte, mã hóa có xác thực rồi Base64 nếu cần đưa ciphertext vào một trường chỉ chấp nhận văn bản.

## 8. Kết hợp các phép biến đổi trong một hệ thống

Giả sử một ứng dụng cần gửi một tài liệu JSON qua một kênh hoặc hệ thống trung gian chỉ hỗ trợ trường văn bản. Một chuỗi xử lý có thể là:

1. **Serialization**: chuyển đối tượng thành byte theo UTF-8/JSON.
2. **Compression**: nén byte bằng gzip hoặc zstd nếu có lợi.
3. **Encryption**: mã hóa bằng AEAD với khóa phiên, nonce duy nhất và AAD phù hợp.
4. **Encoding**: Base64 hóa ciphertext, nonce và tag để đặt vào trường văn bản.
5. **Truyền tải**: gửi dữ liệu cùng metadata cần thiết.
6. **Xử lý ở bên nhận**: Base64 decode, xác thực và giải mã AEAD, giải nén, rồi giải tuần tự hóa.

~~~mermaid
flowchart LR
    A["Đối tượng ứng dụng"] --> B["Serialization / UTF-8"]
    B --> C["Compression"]
    C --> D["AEAD Encryption"]
    D --> E["Base64 Encoding"]
    E --> F["Truyền tải"]
    F --> G["Base64 Decoding"]
    G --> H["AEAD Verify / Decrypt"]
    H --> I["Decompression"]
    I --> J["Deserialize"]
    J --> K["Đối tượng ban đầu"]
~~~

Thứ tự có ý nghĩa:

- Thường nén trước khi mã hóa, vì ciphertext có vẻ gần ngẫu nhiên và khó nén hiệu quả.
- Mã hóa có xác thực trước khi truyền qua môi trường không tin cậy.
- Encoding chỉ dùng khi định dạng truyền tải cần biểu diễn byte bằng ký tự.
- Giải nén và giải tuần tự hóa chỉ thực hiện sau khi đã xác thực dữ liệu, đồng thời phải giới hạn kích thước và tài nguyên để tránh dữ liệu nén gây tiêu thụ bộ nhớ quá mức.

Không phải mọi hệ thống đều cần cả bốn phép biến đổi. Nếu giao thức đã hỗ trợ byte nhị phân, có thể không cần Base64. Nếu dữ liệu rất nhỏ hoặc không nén được, có thể bỏ qua bước nén.

### 8.1. Vì sao không nén ciphertext?

Thuật toán mã hóa an toàn được thiết kế để ciphertext không để lộ các mẫu thống kê hữu ích của plaintext. Do đó, dữ liệu đã mã hóa thường không nén được đáng kể. Nén ciphertext thường chỉ tốn CPU và có thể làm dữ liệu lớn hơn do overhead.

Trong một số giao thức, nén trước mã hóa có thể tạo rủi ro side-channel nếu dữ liệu bí mật và dữ liệu do kẻ tấn công kiểm soát cùng được nén trong một ngữ cảnh, rồi kích thước bản mã bị quan sát. Các tấn công kiểu CRIME/BREACH khai thác chênh lệch kích thước để suy luận bí mật trong những điều kiện cụ thể. Vì vậy, cần tránh nén chung bí mật với đầu vào không tin cậy trong các ngữ cảnh dễ bị quan sát kích thước.

## 9. Ví dụ thực hành với Python

Ví dụ dưới đây minh họa encoding, hashing và nén không mất dữ liệu bằng thư viện chuẩn. Ba phép biến đổi có thể được đảo ngược hoặc sử dụng theo cách khác nhau:

~~~python
import base64
import hashlib
import zlib

message = "Xin chào".encode("utf-8")

# Encoding: chuyển byte sang Base64 và khôi phục lại byte.
encoded = base64.b64encode(message)
decoded = base64.b64decode(encoded)
assert decoded == message

# Hashing: tạo digest cố định; không có thao tác giải mã digest.
digest = hashlib.sha256(message).hexdigest()

# Compression: nén lossless và khôi phục chính xác byte gốc.
compressed = zlib.compress(message)
restored = zlib.decompress(compressed)
assert restored == message

print("Base64:", encoded.decode("ascii"))
print("SHA-256:", digest)
print("Kích thước gốc:", len(message))
print("Kích thước nén:", len(compressed))
~~~

Kết quả kích thước nén phụ thuộc nội dung và overhead của định dạng. Với một thông điệp ngắn như ví dụ, dữ liệu sau nén có thể lớn hơn dữ liệu ban đầu.

### 9.1. Ví dụ mã hóa có xác thực

Ví dụ khái niệm sau dùng thư viện `cryptography` và AES-GCM. Trong ứng dụng thực tế, khóa cần được quản lý an toàn; nonce phải duy nhất với cùng khóa; AAD phải được hai phía thống nhất.

~~~python
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

key = AESGCM.generate_key(bit_length=256)
aead = AESGCM(key)

plaintext = b"system foundations"
aad = b"message-version:1"
nonce = os.urandom(12)

# encrypt() trả về ciphertext kèm authentication tag.
ciphertext_and_tag = aead.encrypt(nonce, plaintext, aad)

# Bên nhận cần đúng key, nonce và AAD để xác thực rồi giải mã.
recovered = aead.decrypt(nonce, ciphertext_and_tag, aad)
assert recovered == plaintext
~~~

Nonce trong ví dụ được tạo ngẫu nhiên 96 bit theo cách dùng phổ biến với AES-GCM. Trong hệ thống có lưu lượng lớn hoặc vòng đời khóa dài, cần thiết kế cách cấp nonce để bảo đảm không trùng dưới cùng một khóa. Nếu xác thực thất bại, thư viện phải báo lỗi và ứng dụng không được sử dụng dữ liệu chưa xác thực.

## 10. Ứng dụng trong kênh an toàn TLS

TLS là giao thức bảo vệ dữ liệu trao đổi giữa các đầu cuối. Trong một phiên TLS hiện đại, các phép biến đổi có vai trò riêng:

- Chứng thư số và chữ ký giúp máy khách kiểm tra danh tính máy chủ theo chuỗi tin cậy và tên miền.
- Quá trình bắt tay thiết lập bí mật phiên và các khóa cần thiết.
- AEAD như AES-GCM hoặc ChaCha20-Poly1305 bảo vệ dữ liệu bản ghi (record) về tính bí mật và toàn vẹn.
- Encoding được dùng cho những cấu trúc biểu diễn cần dạng byte hoặc văn bản; nó không phải lớp bảo mật.
- Hash được dùng bên trong các phép toán bắt tay, dẫn xuất khóa, chữ ký hoặc xác minh transcript theo quy tắc TLS.

TLS không dùng Base64 để làm nội dung bí mật và cũng không dựa vào hash thông thường để thay thế mã hóa. Chứng thư số không phải là bản mã của toàn bộ phiên; nó giúp xác thực khóa công khai và danh tính theo cơ chế PKI. Dữ liệu ứng dụng sau khi thiết lập phiên được bảo vệ bằng các khóa phiên đối xứng.

TLS 1.3 loại bỏ tính năng nén ở tầng TLS record. Điều này cũng giúp tránh một số rủi ro phát sinh khi nén dữ liệu bí mật trước khi mã hóa trong cùng ngữ cảnh quan sát được.

## 11. Các lỗi thiết kế thường gặp

| Cách làm sai | Vì sao sai | Cách làm phù hợp |
|---|---|---|
| Dùng Base64 để “mã hóa mật khẩu” | Base64 công khai và đảo ngược được | Dùng password hashing function chuyên dụng để lưu mật khẩu |
| Dùng SHA-256 trực tiếp để lưu mật khẩu | Hash quá nhanh, dễ bị thử đoán hàng loạt | Dùng Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt và tham số phù hợp |
| Dùng hash thường để xác thực người gửi | Kẻ tấn công có thể thay cả dữ liệu và digest | Dùng HMAC, chữ ký số hoặc AEAD phù hợp |
| Dùng mã hóa không xác thực cho thông điệp cần toàn vẹn | Bản mã có thể bị sửa mà ứng dụng không phát hiện đúng cách | Ưu tiên AEAD và kiểm tra tag trước khi dùng bản rõ |
| Tái sử dụng nonce với cùng khóa AES-GCM | Có thể phá vỡ bảo đảm an toàn của chế độ mã hóa | Quản lý nonce theo quy tắc của thuật toán |
| Nén sau khi mã hóa | Ciphertext khó nén và có thể tăng overhead | Nén trước mã hóa nếu thực sự cần, đồng thời đánh giá rủi ro side-channel |
| Nghĩ rằng dữ liệu đã mã hóa không cần kiểm tra kích thước | Bản rõ sau giải mã hoặc giải nén vẫn có thể rất lớn | Giới hạn kích thước, thời gian và tài nguyên xử lý |
| Dùng nén mất dữ liệu cho nội dung cần chính xác | Không thể khôi phục byte ban đầu | Dùng nén lossless |

## 12. Chọn phép biến đổi theo yêu cầu

Khi thiết kế một luồng dữ liệu, hãy bắt đầu từ yêu cầu cần đạt:

| Yêu cầu | Lựa chọn phù hợp | Lưu ý |
|---|---|---|
| Giữ bí mật dữ liệu khi truyền/lưu | Mã hóa mật mã | Quản lý khóa; ưu tiên AEAD |
| Biểu diễn byte trong trường chỉ nhận văn bản | Base64 hoặc hex | Đây không phải biện pháp bảo mật |
| Chuyển văn bản Unicode thành byte | UTF-8 | Hai phía phải thống nhất encoding |
| Kiểm tra nội dung có khớp digest tin cậy | SHA-256 hoặc hàm hash hiện đại tương đương | Digest phải đến từ nguồn đáng tin cậy |
| Xác thực thông điệp bằng bí mật chung | HMAC | Hai phía phải quản lý khóa chung |
| Xác minh người ký và tính toàn vẹn | Chữ ký số | Cần xác minh chứng thư/khóa công khai |
| Lưu mật khẩu | Argon2id hoặc password hashing function phù hợp | Salt riêng cho mỗi mật khẩu |
| Giảm dung lượng dữ liệu có thể khôi phục chính xác | gzip, zstd, Brotli hoặc lossless tương đương | Đo tỷ lệ nén trên dữ liệu thực |
| Giảm dung lượng ảnh/âm thanh chấp nhận sai khác | JPEG, AV1, AAC hoặc codec phù hợp | Chọn mức chất lượng theo yêu cầu |

## 13. Tự kiểm tra

1. Base64 và AES-GCM khác nhau thế nào về mục đích và yêu cầu khóa?
2. Vì sao không thể giải mã một digest SHA-256 để lấy lại thông điệp gốc?
3. Hash thông thường có đủ để chứng minh người gửi là ai không? Vì sao?
4. HMAC và chữ ký số khác nhau thế nào về cách dùng khóa?
5. Vì sao lưu mật khẩu bằng SHA-256 trực tiếp là lựa chọn không phù hợp?
6. Nén lossless khác nén lossy ở khả năng khôi phục dữ liệu ra sao?
7. Vì sao trong một pipeline thông thường nên nén trước rồi mới mã hóa?
8. AEAD bảo vệ AAD như thế nào và AAD có được giữ bí mật không?
9. Vì sao tái sử dụng nonce với cùng khóa AES-GCM là nguy hiểm?

**Gợi ý trả lời:** Base64 là encoding công khai còn AES-GCM là mã hóa có khóa và xác thực; hash được thiết kế một chiều; digest không khóa không xác thực nguồn gửi; HMAC dùng khóa bí mật chung còn chữ ký số dùng khóa riêng/công khai; SHA-256 quá nhanh cho lưu mật khẩu nên cần KDF chậm có salt; lossless khôi phục chính xác còn lossy bỏ thông tin; ciphertext khó nén nên nén trước mã hóa hiệu quả hơn; AAD không được mã hóa nhưng được xác thực; lặp nonce với cùng khóa AES-GCM có thể làm suy yếu nghiêm trọng tính bí mật và xác thực.

## 14. Kết luận

Mã hóa mật mã, encoding, hashing và compression đều biến đổi dữ liệu nhưng giải quyết các vấn đề khác nhau. Encryption bảo vệ bí mật bằng khóa; encoding thay đổi cách biểu diễn theo quy tắc công khai; hashing tạo digest một chiều; compression giảm dung lượng, có thể không mất hoặc mất dữ liệu. Hệ thống an toàn thường kết hợp chúng theo đúng thứ tự và mục tiêu: tuần tự hóa, nén khi cần, mã hóa có xác thực, rồi encoding nếu định dạng truyền tải yêu cầu. Phân biệt đúng từng cơ chế giúp tránh những lỗi như xem Base64 là bảo mật, dùng hash thường để xác thực hoặc lưu mật khẩu, và tái sử dụng nonce trong mã hóa có xác thực.
