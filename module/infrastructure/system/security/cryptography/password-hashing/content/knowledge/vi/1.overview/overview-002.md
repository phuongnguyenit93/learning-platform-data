# Vì sao không lưu mật khẩu dạng rõ

Một hệ thống đăng nhập cần xác minh **người dùng biết mật khẩu**, chứ không cần lưu lại chính mật khẩu để đọc được. Nếu cơ sở dữ liệu chứa mật khẩu dạng rõ (*plaintext password*), chỉ một lần lộ dữ liệu cũng có thể biến thành việc lộ trực tiếp thông tin đăng nhập của tất cả tài khoản liên quan. Người dùng còn có thể dùng lại mật khẩu đó ở email, công cụ làm việc hoặc dịch vụ khác, khiến hậu quả vượt ra ngoài ứng dụng bị tấn công.

Đây là điểm xuất phát của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`: hiểu sự khác biệt giữa **password hashing** và mã hóa có thể giải mã, lý do cần **salt** và **chi phí tính toán**, cách lựa chọn giữa **Argon2id, bcrypt, scrypt, PBKDF2**, cũng như việc nâng cấp hash và bảo vệ luồng đăng nhập. Bài này tập trung vào câu hỏi nền tảng: *Vì sao tuyệt đối không nên lưu mật khẩu ở dạng đọc lại được, và hệ thống có thể xác thực mà không cần làm điều đó như thế nào?*

## 1. Mật khẩu dạng rõ là gì, và nó xuất hiện ở đâu?

**Mật khẩu dạng rõ** là giá trị mật khẩu nguyên bản mà người dùng nhập, trước khi được biến đổi bằng cơ chế bảo vệ phù hợp. Ví dụ dưới đây chỉ là dữ liệu giả định để minh họa một thiết kế **không an toàn**:

```text
users
--------------------------------------------------------
id     email                  password
42     alice@example.test     mat-khau-vi-du-123
43     bob@example.test       mat-khau-khac-456
```

Một truy vấn cơ sở dữ liệu, tệp sao lưu hay bản xuất CSV chứa bảng này sẽ tiết lộ mật khẩu ngay lập tức. Tình trạng đó không chỉ xảy ra với cột tên `password`. Giá trị rõ còn có thể vô tình xuất hiện trong log HTTP, log lỗi, công cụ quan sát truy vết, sự kiện phân tích, hàng đợi thông điệp, email hỗ trợ, ảnh chụp màn hình, dữ liệu thử nghiệm hoặc tệp dump bộ nhớ.

Cần phân biệt **xử lý mật khẩu tạm thời** với **lưu trữ mật khẩu dạng rõ**. Máy chủ phải nhận mật khẩu người dùng gửi qua kết nối bảo vệ (chẳng hạn HTTPS/TLS) và xử lý giá trị đó trong bộ nhớ để xác minh. Điều phải tránh là ghi nó xuống nơi lưu trữ bền vững hoặc sao chép vào các hệ thống phụ trợ không cần thiết. Mã hóa đường truyền bằng TLS không tự động khiến cột `password` trong cơ sở dữ liệu trở nên an toàn.

## 2. Vì sao một lần lộ dữ liệu có thể trở thành sự cố dây chuyền?

Hãy xét tình huống ứng dụng có 50.000 tài khoản. Kẻ tấn công không cần kiểm soát giao diện đăng nhập: chỉ cần đọc được một bản sao lưu cũ, tận dụng một lỗ hổng truy vấn, chiếm quyền một tài khoản quản trị hoặc lấy được tệp dữ liệu ở môi trường thử nghiệm.

Nếu bản sao chứa **mật khẩu dạng rõ**, kẻ tấn công có ngay cặp định danh–mật khẩu để thử đăng nhập. Họ có thể truy cập ứng dụng, giả danh người dùng, lợi dụng việc **dùng lại mật khẩu** để thử trên các dịch vụ khác (*credential stuffing*), hoặc tìm tài khoản nhân viên có quyền cao hơn. Mật khẩu là bí mật có thể dùng lại; vì vậy việc lộ một hàng dữ liệu có thể gây thiệt hại ở nhiều hệ thống.

Ngay cả khi ứng dụng xóa bảng gốc sau sự cố, bản sao lưu, log và các bản xuất trước đó có thể vẫn tồn tại. Không có cách đáng tin cậy để “thu hồi” một mật khẩu đã bị người khác đọc. Khi nghi ngờ đã lộ mật khẩu dạng rõ, hệ thống cần đánh giá phạm vi ảnh hưởng và buộc thay đổi mật khẩu ở những tài khoản liên quan; chỉ sửa mã nguồn để hash từ nay về sau là chưa đủ.

Các điểm xâm nhập thường gặp gồm:

- **Lỗ hổng ứng dụng hoặc cấu hình:** ví dụ SQL injection, phân quyền cơ sở dữ liệu quá rộng, kho lưu trữ sao lưu công khai.
- **Rò rỉ nội bộ hoặc qua bên thứ ba:** bản xuất cho phân tích, hỗ trợ khách hàng, hệ thống giám sát, môi trường kiểm thử có dữ liệu thật.
- **Mất quyền kiểm soát thiết bị hoặc thông tin truy cập:** tài khoản quản trị bị chiếm, tệp backup rơi vào tay người khác.
- **Lan truyền thông tin xác thực:** người dùng dùng cùng mật khẩu ở nhiều nơi; một dịch vụ bị lộ kéo theo nguy cơ xâm nhập những dịch vụ còn lại.

Vì vậy, thiết kế an toàn cần giả định rằng **dữ liệu lưu trữ có thể bị đọc trái phép** vào một thời điểm nào đó. Cách phòng vệ đúng là giảm giá trị mà kẻ tấn công nhận được từ bản sao dữ liệu bị lấy đi.

## 3. Đăng nhập trực tuyến khác với dò đoán ngoại tuyến như thế nào?

Có hai bối cảnh tấn công rất khác nhau:

| Khía cạnh | Dò mật khẩu qua màn hình đăng nhập (*online*) | Dò mật khẩu từ dữ liệu đã đánh cắp (*offline*) |
| --- | --- | --- |
| Kẻ tấn công có gì? | Một giao diện đăng nhập và danh sách mật khẩu muốn thử | Hash mật khẩu, salt và tham số thuật toán trong bản sao dữ liệu |
| Mỗi lần thử diễn ra ở đâu? | Trên máy chủ của ứng dụng | Trên máy do kẻ tấn công kiểm soát |
| Phòng vệ trực tiếp | Giới hạn tốc độ, phát hiện bất thường, MFA, khóa/tạm hoãn phù hợp | Password hashing có salt riêng và chi phí tính toán được điều chỉnh hợp lý |
| Điều hệ thống không kiểm soát được | Kẻ tấn công có thể tìm cách phân tán các yêu cầu | Số lần thử và tốc độ phần cứng của kẻ tấn công sau khi đã lấy được dữ liệu |

Trong tấn công **offline**, kẻ tấn công chọn một mật khẩu đoán thử, chạy đúng thuật toán với salt và tham số đã lưu, rồi so sánh kết quả với hash đánh cắp. Họ có thể lặp lại trên rất nhiều ứng viên mà **không gọi API đăng nhập**. Vì thế giới hạn số lần đăng nhập sai, CAPTCHA hoặc MFA không trực tiếp làm chậm việc tính thử hash ở máy của họ. MFA vẫn rất hữu ích để giảm khả năng chiếm tài khoản khi mật khẩu đã bị đoán ra, nhưng không thay thế cách lưu mật khẩu đúng.

```mermaid
flowchart TD
    A[Đánh cắp bản sao dữ liệu tài khoản] --> B{Mật khẩu được lưu thế nào?}
    B -->|Dạng rõ| C[Đọc được mật khẩu ngay]
    B -->|Hash chuyên dụng có salt| D[Chọn một mật khẩu dự đoán]
    D --> E[Tính lại hash với salt và tham số đã lưu]
    E --> F{Trùng hash đã lấy?}
    F -->|Không| D
    F -->|Có| G[Đã đoán được mật khẩu]
```

**Password hashing không biến mật khẩu yếu thành không thể đoán.** Nó buộc kẻ tấn công phải trả chi phí cho từng phép thử. Nếu người dùng chọn mật khẩu quá phổ biến, mật khẩu đó vẫn có thể bị tìm ra; đó là lý do hệ thống cũng cần chính sách mật khẩu phù hợp, kiểm tra mật khẩu phổ biến hoặc từng bị lộ, và những lớp phòng vệ khác.

## 4. Vì sao không chỉ mã hóa hoặc gọi SHA-256 một lần?

Bốn cách lưu trữ thường bị nhầm với nhau:

| Cách lưu | Có thể lấy lại giá trị ban đầu không? | Khi chỉ lộ cơ sở dữ liệu | Đánh giá |
| --- | --- | --- | --- |
| **Dạng rõ**: lưu trực tiếp mật khẩu | Có, đọc ngay | Mật khẩu lộ trực tiếp | Không chấp nhận được |
| **Mã hóa đối xứng**: lưu ciphertext và giữ khóa giải mã | Có, nếu có khóa | Chưa đọc được ngay khi khóa vẫn bí mật; nếu khóa cũng lộ hoặc máy chủ bị chiếm, có thể giải mã hàng loạt | Không phải lựa chọn chuẩn để xác minh mật khẩu |
| **Hash nhanh thông thường**: `SHA-256(password)` | Không có thao tác giải mã trực tiếp | Có thể thử cực nhiều ứng viên với chi phí thấp; mật khẩu trùng nhau cho kết quả trùng nhau khi không có salt | Không phù hợp để lưu mật khẩu |
| **Password hash chuyên dụng**: Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt và cấu hình phù hợp | Không có thao tác giải mã trực tiếp | Vẫn có thể thử đoán, nhưng từng phép thử tốn tài nguyên hơn và salt khiến việc dùng chung kết quả đoán khó hơn | Cách tiếp cận phù hợp |

### Mã hóa giải được khác với password hashing

Mã hóa phục vụ dữ liệu mà ứng dụng **cần khôi phục lại**: ví dụ một trường thông tin phải hiển thị nguyên bản cho người được phép. Hệ thống xác thực **không cần biết mật khẩu cũ là gì**; nó chỉ cần kết luận mật khẩu nhập vào có khớp với bản ghi đã lưu hay không. Vì vậy, việc giữ khóa để giải mã mật khẩu tạo thêm bí mật phải bảo vệ và thêm nguy cơ lộ hàng loạt, trong khi không mang lại lợi ích cần thiết cho xác thực.

Tính “một chiều” của hàm hash **không có nghĩa là không thể đoán được mật khẩu**. Kẻ tấn công có thể thử những mật khẩu dự đoán, hash từng giá trị, rồi so sánh. Điểm khác biệt thực tế là một thuật toán lưu mật khẩu tốt khiến việc đoán thử **đắt hơn đáng kể** so với SHA-256 hoặc MD5 chạy trực tiếp.

### Base64, che bằng dấu sao và “hash hai lần” không giải quyết vấn đề

`Base64(password)` chỉ là **mã hóa biểu diễn** có thể đảo ngược dễ dàng, không phải biện pháp bảo vệ mật khẩu. Việc giao diện hiển thị dấu `••••` chỉ che ký tự khỏi người nhìn màn hình. Còn tự ghép vài lần SHA-256, thêm chuỗi cố định hay tự thiết kế một thuật toán “bí mật” không thay thế thư viện password hashing đã được kiểm chứng và điều chỉnh chi phí.

## 5. Salt và chi phí tính toán thay đổi điều gì?

Một hệ thống an toàn thường lưu một bản ghi có hình thức như sau (giá trị dưới đây là **minh họa cấu trúc**, không phải hash thật để dùng trong ứng dụng):

```text
id: 42
email: alice@example.test
password_hash: "$argon2id$v=19$m=<memory>,t=<iterations>,p=<parallelism>$<salt>$<hash>"
```

Thông tin này cho phép thư viện xác minh mật khẩu mới nhập mà không lưu bản rõ. Phần mã hóa kết quả thường chứa **tên thuật toán, phiên bản hoặc tham số, salt và hash**; định dạng cụ thể phụ thuộc thư viện. Mục tiêu của hệ thống là lưu *password verifier*, không lưu bí mật có thể đọc lại.

**Salt** là giá trị ngẫu nhiên riêng cho mỗi lần tạo password hash, thường được thư viện uy tín sinh tự động. Hai người cùng đặt một mật khẩu vẫn nhận các hash khác nhau khi salt khác nhau. Salt ngăn việc áp dụng trực tiếp một bảng hash tính sẵn cho tất cả người dùng và làm giảm hiệu quả của các cuộc tấn công dùng chung kết quả giữa nhiều tài khoản. **Salt không cần giữ bí mật** và có thể lưu cạnh hash. Nó không tự làm mật khẩu mạnh hơn, cũng không thay thế thuật toán hash đủ chậm.

**Chi phí tính toán** (*work factor/cost parameters*) làm mỗi lần kiểm tra mật khẩu tốn thêm thời gian xử lý, bộ nhớ hoặc cả hai. Điều này tạo chi phí cho cả ứng dụng hợp lệ lẫn kẻ tấn công. Hệ thống phải chọn tham số dựa trên việc đo hiệu năng thực tế, năng lực hạ tầng và tải đăng nhập dự kiến; đặt chi phí quá thấp tạo lợi thế cho kẻ tấn công, còn đặt quá cao có thể gây nghẽn hoặc bị lợi dụng để làm cạn tài nguyên máy chủ.

Ở mức định hướng, những lựa chọn phổ biến là:

| Thuật toán | Đặc điểm liên quan đến nguy cơ dò đoán ngoại tuyến | Ghi nhớ khi lựa chọn |
| --- | --- | --- |
| **Argon2id** | Có cấu hình chi phí bộ nhớ, thời gian và mức song song; được thiết kế để gây tốn kém cho tấn công dùng phần cứng chuyên dụng | Thường là lựa chọn ưu tiên cho hệ thống mới nếu nền tảng hỗ trợ tốt |
| **scrypt** | Dùng nhiều bộ nhớ theo tham số cấu hình | Phương án mạnh khi chưa thể dùng Argon2id |
| **bcrypt** | Có work factor và salt; đã phổ biến lâu năm | Cần hiểu giới hạn độ dài đầu vào (thường là 72 byte) và cách thư viện xử lý giới hạn đó |
| **PBKDF2** | Lặp nhiều vòng dựa trên hàm mật mã; chi phí chủ yếu theo tính toán | Có thể phù hợp khi cần hệ sinh thái triển khai hoặc yêu cầu tuân thủ cụ thể |

Không có một giá trị work factor phù hợp mãi mãi cho mọi hệ thống. Cần đo đạc, theo dõi tải, cập nhật thư viện và nâng cấp tham số khi sức mạnh phần cứng thay đổi. Nếu tổ chức có yêu cầu chuẩn hóa hoặc tuân thủ, cần kiểm tra thuật toán và triển khai được chấp nhận trong bối cảnh đó.

**Pepper** là một lớp phòng vệ bổ sung tùy chọn: một bí mật dùng ở phía máy chủ và lưu tách khỏi cơ sở dữ liệu, chẳng hạn trong kho quản lý bí mật hoặc HSM. Không nhầm pepper với salt: salt có thể công khai, pepper phải được bảo vệ như khóa bí mật. Pepper không thể thay thế salt, password hashing hay thiết kế luồng xác thực đúng.

## 6. Luồng đăng ký và đăng nhập nên trông như thế nào?

Luồng tối thiểu ở mức khái niệm:

```mermaid
flowchart LR
    A[Người dùng gửi mật khẩu qua TLS] --> B[Máy chủ xác thực]
    B -->|Đăng ký / đổi mật khẩu| C[Password hasher tạo salt và hash]
    C --> D[(Cơ sở dữ liệu: hash + tham số + salt)]
    B -->|Đăng nhập| E[Lấy bản ghi hash]
    D --> E
    E --> F[Thư viện verify với mật khẩu vừa nhập]
    F --> G[Thành công hoặc thất bại]
```

Ví dụ **mã giả**, không gắn với một ngôn ngữ hay API cụ thể:

```text
đăng_ký(định_danh, mật_khẩu):
    kiểm_tra_mật_khẩu_phù_hợp_chính_sách(mật_khẩu)
    password_hash = passwordHasher.hash(mật_khẩu)
    # Thư viện đáng tin cậy tự sinh salt ngẫu nhiên và ghi thông số cần thiết.
    database.save(định_danh, password_hash)
    # Không ghi mật_khẩu vào log, analytics, sự kiện lỗi hoặc database.

đăng_nhập(định_danh, mật_khẩu_nhập):
    bản_ghi = database.find(định_danh)
    hợp_lệ = bản_ghi_tồn_tại_và_xác_minh_an_toàn(
        bản_ghi, mật_khẩu_nhập, passwordHasher.verify
    )
    nếu không hợp_lệ:
        trả_về_thông_báo_chung("Thông tin đăng nhập không hợp lệ")

    nếu passwordHasher.needsRehash(bản_ghi.password_hash):
        database.updateHash(định_danh, passwordHasher.hash(mật_khẩu_nhập))
    tạo_phiên_đăng_nhập_an_toàn()
```

Trong triển khai thực tế, phần `bản_ghi_tồn_tại_và_xác_minh_an_toàn` cần xử lý ngoại lệ của thư viện và giảm rò rỉ thông tin về tài khoản có tồn tại hay không, kể cả qua thông báo và chênh lệch thời gian. Nên sử dụng API `hash`, `verify`, `needsRehash` tương đương của thư viện đáng tin cậy, không tự ghép hoặc tự so sánh chuỗi hash theo một giao thức tự thiết kế.

Những biện pháp hỗ trợ cần được thực hiện đồng thời:

1. **Bảo vệ khi truyền:** nhận mật khẩu qua TLS; không đặt mật khẩu trong URL, query string hay nơi dễ bị ghi lịch sử; hạn chế lưu thông tin nhạy cảm trong log và công cụ theo dõi.
2. **Kiểm soát đăng nhập trực tuyến:** giới hạn số lần thử có cân nhắc theo tài khoản và nguồn truy cập, phát hiện hành vi bất thường, hỗ trợ MFA; không để lộ tài khoản có tồn tại qua thông báo lỗi.
3. **Quản lý vòng đời:** khi người dùng quên mật khẩu, cung cấp quy trình đặt lại bằng token ngẫu nhiên, một lần và có thời hạn; **không** dùng tính năng “gửi lại mật khẩu cũ”.
4. **Nâng cấp thuật toán và tham số:** lưu đủ metadata để phân biệt các hash đời cũ; sau một lần xác minh thành công có thể tạo hash mới bằng cấu hình hiện tại. Tài khoản không đăng nhập lâu cần có kế hoạch xử lý phù hợp, có thể yêu cầu đặt lại mật khẩu.
5. **Giảm phạm vi sự cố:** kiểm soát quyền truy cập DB và backup, hạn chế dữ liệu sản xuất trong môi trường thử nghiệm, tránh ghi mật khẩu vào log, theo dõi truy cập bất thường và xây dựng quy trình ứng phó sự cố.

## 7. Những hiểu nhầm dễ dẫn tới thiết kế sai

**“Cơ sở dữ liệu đã mã hóa ổ đĩa nên lưu mật khẩu rõ cũng được.”** Mã hóa ổ đĩa hỗ trợ chống lộ dữ liệu khi thiết bị lưu trữ bị mất. Nó không ngăn một tài khoản ứng dụng, truy vấn DB, bản xuất CSV hoặc một log có quyền đọc hàng dữ liệu đã giải mã. Password hashing giải quyết một lớp rủi ro khác.

**“Có giới hạn 5 lần đăng nhập sai nên kẻ tấn công không thể đoán mật khẩu.”** Giới hạn số lần thử có giá trị cho luồng online. Nếu kẻ tấn công lấy được hash, họ có thể thử offline trên máy của mình. Vì vậy phải có cả cơ chế lưu mật khẩu phù hợp.

**“Hash là một chiều nên dữ liệu bị lộ cũng hoàn toàn vô hại.”** Một chiều nghĩa là không có hàm giải mã trực tiếp. Kẻ tấn công vẫn có thể tìm ra mật khẩu bằng cách đoán những ứng viên có khả năng cao. Mật khẩu phổ biến và chi phí hash quá thấp làm rủi ro tăng mạnh.

**“Chỉ cần thêm salt, dùng SHA-256 là đủ.”** Salt giải quyết vấn đề trùng hash và bảng tra cứu tính sẵn; nó không biến SHA-256 thành thuật toán lưu mật khẩu có chi phí cao. Cần một cơ chế như Argon2id, scrypt, bcrypt hoặc PBKDF2 với tham số phù hợp.

**“Muốn hỗ trợ người dùng thì hệ thống phải xem được mật khẩu cũ.”** Bộ phận hỗ trợ không cần và không nên biết mật khẩu. Quy trình đúng là xác minh yêu cầu đặt lại mật khẩu và cho người dùng tạo mật khẩu mới, đồng thời kiểm soát token đặt lại và phiên đăng nhập.

**“Đã hash rồi thì không cần nâng cấp.”** Phần cứng ngày càng mạnh và các thư viện thay đổi. Tổ chức phải có chiến lược chuyển đổi từ cấu hình cũ sang cấu hình tốt hơn, theo dõi lỗi tương thích và tránh buộc người dùng nhập mật khẩu vào kênh không an toàn để “nâng cấp”.

## 8. Tình huống thực hành: đánh giá một thiết kế đăng nhập

Giả sử đội phát triển đề xuất ba cách xử lý cho bảng `users`:

| Phương án | Khi nhân viên vận hành vô tình xuất bản một bản sao lưu DB | Quyết định |
| --- | --- | --- |
| A. Lưu `password` ở dạng rõ, bật TLS và giới hạn đăng nhập sai | Bản sao lưu đã có toàn bộ mật khẩu; TLS và giới hạn đăng nhập không ngăn người khác đọc chúng | **Bác bỏ** |
| B. Lưu `SHA-256(password)`, không dùng salt | Không lộ trực tiếp bản rõ, nhưng có thể dò offline rất nhanh; người dùng trùng mật khẩu cho hash trùng nhau | **Bác bỏ** |
| C. Lưu hash Argon2id với salt ngẫu nhiên và chi phí đã đo đạc; quản lý log/backup và luồng đăng nhập an toàn | Kẻ tấn công phải thử đoán trên từng bản ghi với chi phí đáng kể; vẫn cần ứng phó sự cố và đánh giá mật khẩu yếu | **Ưu tiên** |

Nếu hệ thống hiện đang lưu mật khẩu dạng rõ, cần ngừng việc ghi mới theo cách cũ, chuyển sang password hashing được triển khai bằng thư viện đáng tin cậy, loại bỏ những bản sao không cần thiết và rà soát nơi từng tiếp nhận giá trị rõ. Khi có dấu hiệu dữ liệu cũ đã bị tiếp cận trái phép, phải xử lý như nguy cơ lộ mật khẩu thực sự: xác định tài khoản bị ảnh hưởng, vô hiệu hóa/đặt lại thông tin xác thực theo mức độ rủi ro và thông báo theo quy trình ứng phó sự cố. Chỉ chuyển cột dữ liệu hiện có thành hash **không** xóa được tác hại của những bản sao plaintext đã lộ trước đó.

## 9. Ghi nhớ khi thiết kế hệ thống

- **Không cần khôi phục mật khẩu cũ để xác thực.** Hệ thống chỉ cần so sánh an toàn giá trị người dùng vừa nhập với password hash đã lưu.
- **Giả định bản sao dữ liệu có thể bị lộ.** Password hashing với salt riêng và chi phí tính toán phù hợp giúp giảm tốc độ dò đoán ngoại tuyến; không bảo đảm mọi mật khẩu đều không thể bị đoán.
- **Không đánh đồng các lớp bảo vệ.** TLS bảo vệ đường truyền, kiểm soát truy cập bảo vệ DB, rate limiting/MFA hỗ trợ đăng nhập, còn password hashing bảo vệ giá trị mật khẩu khi dữ liệu xác minh bị đánh cắp.
- **Bảo vệ toàn bộ vòng đời.** Chọn thuật toán phù hợp, chỉnh chi phí dựa trên đo đạc, tránh log dữ liệu nhạy cảm, dùng quy trình đặt lại mật khẩu an toàn và nâng cấp hash theo thời gian.

### Tài liệu tham khảo

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): phân biệt hashing và encryption, salt/pepper, lựa chọn Argon2id, scrypt, bcrypt, PBKDF2 và điều chỉnh chi phí.
- [NIST SP 800-63B-4 — Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): yêu cầu lưu password verifier theo dạng salt + hash chống dò đoán ngoại tuyến, lưu tham số để hỗ trợ nâng cấp và giới hạn đăng nhập sai.
