# Thử thách, số ngẫu nhiên dùng một lần và bằng chứng chống phát lại

Xác thực bằng chứng chỉ số không chỉ là kiểm tra chữ ký của tổ chức phát hành. Bên được xác thực còn phải chứng minh rằng mình đang nắm giữ khóa riêng tương ứng với khóa công khai trong chứng chỉ. Một cách phổ biến để tạo bằng chứng đó là cơ chế thử thách và phản hồi (challenge-response): bên xác minh tạo một giá trị mới, gửi cho bên cần xác thực, rồi kiểm tra phản hồi mật mã được tạo từ giá trị đó.

Giá trị dùng một lần trong giao thức thường được gọi là nonce (number used once). Nonce giúp phân biệt một phiên xác thực với những phiên trước đó. Khi phản hồi được ràng buộc đúng với nonce, một thông điệp xác thực cũ bị ghi lại khó có thể được dùng lại để hoàn thành một thử thách mới. Tuy vậy, chỉ thêm một nonce vào thông điệp không tự động chống phát lại. Giao thức còn phải tạo nonce đúng cách, ràng buộc phản hồi với đúng ngữ cảnh và bảo đảm nonce chỉ được chấp nhận một lần.

Các nguyên tắc trong bài học áp dụng ở mức khái niệm mật mã và giao thức, độc lập với ngôn ngữ lập trình, thư viện hoặc nền tảng triển khai.

## Phát lại là gì?

Tấn công phát lại (replay attack) xảy ra khi kẻ tấn công ghi lại một thông điệp hợp lệ rồi gửi lại thông điệp đó vào thời điểm khác hoặc trong một phiên khác để khiến hệ thống chấp nhận một hành động mà bên gửi hợp lệ không chủ động thực hiện ở thời điểm đó.

Ví dụ, một dịch vụ nhận thông điệp `AUTHENTICATE` kèm chữ ký hợp lệ. Nếu chữ ký chỉ bao phủ một nội dung cố định như “tôi là thiết bị A”, kẻ tấn công có thể ghi lại toàn bộ thông điệp rồi gửi lại. Chữ ký vẫn đúng vì nội dung chưa thay đổi. Chữ ký chứng minh thông điệp từng được tạo bởi người giữ khóa riêng, nhưng không chứng minh thông điệp vừa được tạo cho phiên hiện tại.

Phát lại có thể nhắm đến nhiều mục tiêu:

- Dùng lại bằng chứng xác thực để giả làm một người dùng, thiết bị hoặc workload.
- Gửi lại một yêu cầu nghiệp vụ như chuyển tiền, tạo đơn hoặc thay đổi cấu hình.
- Tái sử dụng một thông điệp hợp lệ ở dịch vụ, phiên hoặc vai trò khác.
- Đưa một phản hồi cũ vào một phiên mới để đánh lừa bên xác minh về tính mới của bằng chứng.

Tính toàn vẹn mật mã và tính mới (freshness) là hai thuộc tính khác nhau. Chữ ký số hoặc MAC có thể bảo đảm nội dung không bị sửa và có nguồn gốc từ bên nắm giữ khóa, nhưng nếu giao thức không kiểm tra tính mới, thông điệp hợp lệ vẫn có thể bị phát lại.

## Thử thách và phản hồi hoạt động như thế nào?

Trong challenge-response, bên xác minh (verifier) gửi một thử thách mới. Bên chứng minh (prover) tạo phản hồi mật mã phụ thuộc vào thử thách và gửi lại. Verifier chỉ chấp nhận nếu phản hồi hợp lệ, thử thách thuộc về phiên hiện tại và chưa được sử dụng.

```mermaid
sequenceDiagram
    participant V as Bên xác minh
    participant P as Bên chứng minh
    V->>V: Tạo nonce mới
    V->>P: Gửi challenge và ngữ cảnh
    P->>P: Tạo phản hồi bằng khóa riêng
    P-->>V: Gửi phản hồi và chứng chỉ
    V->>V: Kiểm tra chứng chỉ và chữ ký
    V->>V: Kiểm tra nonce, phiên và trạng thái đã dùng
    V-->>P: Chấp nhận hoặc từ chối
```

Một luồng khái niệm có thể gồm các bước:

1. Verifier tạo một nonce đủ mới và khó đoán đối với giao thức xác thực.
2. Verifier gắn nonce với thông tin ngữ cảnh như danh tính đích, vai trò, mục đích, phiên hoặc yêu cầu đang được xác thực.
3. Prover dùng khóa riêng để ký dữ liệu thử thách đã được mã hóa theo một định dạng xác định, hoặc dùng MAC nếu hai bên chia sẻ bí mật.
4. Verifier kiểm tra chứng chỉ và chuỗi tin cậy, mục đích sử dụng khóa, phản hồi mật mã và sự phù hợp của ngữ cảnh.
5. Verifier xác nhận nonce thuộc về thử thách đang chờ, còn hạn và chưa được tiêu thụ; sau đó đánh dấu nó đã dùng theo cách an toàn trước khi chấp nhận hành động.

Nonce thường không cần bí mật. Verifier có thể gửi nó công khai vì mục đích của nonce là tạo tính mới và gắn phản hồi với một thử thách cụ thể. Bí mật cần được bảo vệ là khóa riêng hoặc khóa dùng để tạo MAC. Nếu nonce bị lộ trước khi phản hồi được tạo, giao thức vẫn có thể an toàn khi nonce đủ khó đoán trước thời điểm phát hành và phản hồi được ràng buộc đúng với phiên.

## Nonce và bằng chứng sở hữu khóa riêng

Trong xác thực bằng chứng chỉ, chứng chỉ chứa khóa công khai và thông tin định danh đã được CA chứng thực. Bằng chứng sở hữu khóa riêng chứng minh đầu kết nối có khả năng sử dụng khóa tương ứng. Verifier có thể kiểm tra chữ ký trên thử thách bằng khóa công khai trong chứng chỉ.

Ví dụ về dữ liệu được ký ở mức khái niệm:

```text
protocol-purpose || verifier-identity || prover-identity || session-context || nonce
```

Các trường phải được mã hóa theo một định dạng không nhập nhằng và theo thứ tự đã thống nhất. Ký một chuỗi nối tùy tiện mà không xác định ranh giới trường có thể tạo ra cách diễn giải khác nhau ở hai phía. Dữ liệu ký cần bao gồm đủ thông tin để ngăn phản hồi bị chuyển sang giao thức, vai trò, dịch vụ hoặc phiên khác.

Quy trình xác minh thường cần tách các câu hỏi:

- **Chứng chỉ có đáng tin không?** Xác minh đường dẫn chứng chỉ tới trust anchor được chấp nhận, thời hạn, trạng thái thu hồi và các ràng buộc liên quan.
- **Chứng chỉ đại diện cho danh tính nào?** Đọc SAN hoặc thuộc tính định danh được chính sách quy định; không tự suy ra danh tính ứng dụng từ một trường hiển thị bất kỳ.
- **Bên gửi có khóa riêng không?** Kiểm tra chữ ký trên dữ liệu thử thách bằng khóa công khai trong chứng chỉ.
- **Bằng chứng có thuộc phiên này không?** Xác minh nonce, vai trò, đích, mục đích và ngữ cảnh phiên.
- **Danh tính có quyền thực hiện hành động không?** Áp dụng chính sách phân quyền sau xác thực.

Một chữ ký hợp lệ trên nonce không tự chứng minh mọi quyền của chủ thể. Nó chỉ là bằng chứng mật mã được tạo bằng khóa tương ứng. Verifier vẫn phải xác minh chứng chỉ và ánh xạ danh tính theo chính sách của hệ thống.

### Chữ ký số và MAC

Challenge-response có thể dùng cơ chế khóa công khai hoặc khóa bí mật dùng chung:

| Cơ chế | Cách tạo phản hồi | Cách verifier kiểm tra | Điểm cần quản lý |
|---|---|---|---|
| Chữ ký số | Prover ký dữ liệu thử thách bằng khóa riêng | Dùng khóa công khai trong chứng chỉ để xác minh chữ ký | Chuỗi chứng chỉ, mục đích sử dụng khóa, bảo vệ khóa riêng và định danh |
| MAC | Prover tạo mã xác thực thông điệp từ thử thách bằng bí mật chia sẻ | Tính lại MAC bằng bí mật tương ứng và so sánh an toàn | Phân phối, lưu trữ, xoay vòng và phân tách bí mật giữa các bên |

Chữ ký số thuận tiện khi verifier cần xác minh mà không giữ khóa bí mật của prover. MAC phù hợp khi các bên đã có bí mật chia sẻ và có mô hình quản lý khóa phù hợp. Cả hai đều cần nonce và ngữ cảnh được thiết kế đúng để chống phát lại; chọn thuật toán mật mã mạnh không bù được một giao thức thiếu tính mới.

## Tạo nonce an toàn

Nonce cho thử thách xác thực cần có các thuộc tính phù hợp với giao thức:

1. **Khó đoán trước:** kẻ tấn công không thể dự đoán thử thách tiếp theo trước khi verifier phát hành. Dùng bộ sinh số ngẫu nhiên an toàn về mật mã (CSPRNG) được nền tảng tin cậy cung cấp, không dùng nguồn ngẫu nhiên phục vụ mô phỏng hoặc giá trị dễ đoán như thời gian hiện tại.
2. **Đủ không gian giá trị:** số bit ngẫu nhiên phải đủ lớn để xác suất trùng lặp trong phạm vi và thời gian sử dụng có thể chấp nhận được. Kích thước cụ thể phụ thuộc tiêu chuẩn giao thức và mô hình rủi ro; không tự đặt một con số tùy tiện rồi coi đó là bảo đảm.
3. **Không tái sử dụng trong phạm vi liên quan:** một nonce không được gắn với hai thử thách đang hoạt động hoặc được chấp nhận lại sau khi đã tiêu thụ. Cần xét phạm vi toàn hệ thống, nhiều máy chủ và thời gian lưu trạng thái.
4. **Gắn với phiên và mục đích:** nonce phải được ràng buộc với verifier, prover, vai trò và hành động hoặc phiên dự kiến.
5. **Có thời hạn:** thử thách nên hết hiệu lực sau một khoảng thời gian phù hợp để giảm cơ hội sử dụng lại dữ liệu cũ.

Nonce không phải lúc nào cũng đồng nghĩa với một chuỗi ngẫu nhiên. Tùy giao thức, nonce có thể là bộ đếm đơn điệu, giá trị ngẫu nhiên hoặc một định danh duy nhất. Trong challenge-response xác thực, giá trị ngẫu nhiên khó đoán thường hữu ích để chống việc chuẩn bị trước phản hồi. Trong các chế độ mã hóa có yêu cầu nonce duy nhất dưới cùng một khóa, thuộc tính quan trọng có thể là không lặp lại; không được áp dụng máy móc quy tắc của nonce xác thực sang nonce mã hóa. Luôn tuân theo yêu cầu của giao thức và thuật toán cụ thể.

### Nonce, timestamp, counter và OTP không giống nhau

| Khái niệm | Ý nghĩa | Giới hạn chính |
|---|---|---|
| Nonce ngẫu nhiên | Giá trị mới dùng một lần trong một phạm vi giao thức | Cần nguồn ngẫu nhiên phù hợp và quản lý chống trùng/đã dùng |
| Timestamp | Thời điểm tạo thông điệp | Cần đồng hồ đồng bộ và cửa sổ chấp nhận; thông điệp trong cửa sổ vẫn có thể bị phát lại |
| Counter | Số thứ tự tăng theo trạng thái đã lưu | Cần đồng bộ trạng thái, xử lý mất/gửi lại và khôi phục sau sự cố |
| One-time password (OTP) | Mã dùng một lần mà người dùng hoặc thiết bị cung cấp để xác thực | Phải kiểm soát cửa sổ thời gian hoặc bộ đếm và đánh dấu mã đã dùng; không phải mọi OTP đều là nonce của giao thức |

Timestamp có thể giúp từ chối thông điệp quá cũ, nhưng nếu một thông điệp vẫn nằm trong cửa sổ thời gian hợp lệ thì kẻ tấn công có thể phát lại nó nhiều lần trừ khi có cơ chế phát hiện trùng. Counter có thể chống phát lại khi verifier lưu và kiểm tra đúng trạng thái, nhưng cần giải quyết các tình huống thiết bị khôi phục bản sao lưu cũ, mất đồng bộ hoặc gửi thông điệp không theo thứ tự. OTP là một loại thông tin xác thực dùng một lần trong quy trình đăng nhập; không nên dùng thuật ngữ OTP thay cho nonce một cách tùy tiện.

## Quản lý trạng thái thử thách đã phát hành

Verifier thường cần lưu trạng thái của thử thách đang chờ hoặc đã tiêu thụ. Một bản ghi thử thách có thể bao gồm:

- Giá trị nonce hoặc mã định danh thử thách.
- Danh tính verifier và prover dự kiến.
- Vai trò và mục đích của thử thách.
- Phiên hoặc yêu cầu mà thử thách gắn vào.
- Thời điểm phát hành và thời điểm hết hạn.
- Trạng thái: đang chờ, đã tiêu thụ, đã hết hạn hoặc bị hủy.

Khi phản hồi đến, verifier phải kiểm tra và chuyển trạng thái theo cách nguyên tử. Nếu hai yêu cầu đồng thời gửi cùng một phản hồi, chỉ một yêu cầu được phép tiêu thụ nonce thành công. Nếu việc kiểm tra “chưa dùng” và cập nhật “đã dùng” là hai thao tác tách rời không được bảo vệ, cả hai yêu cầu có thể cùng thấy nonce chưa dùng rồi cùng được chấp nhận.

Trong hệ thống phân tán, trạng thái chống phát lại cần được chia sẻ hoặc phân vùng sao cho mọi verifier có thể nhận cùng một phản hồi đều áp dụng chính sách nhất quán. Nếu mỗi máy chủ lưu danh sách nonce đã dùng riêng, một phản hồi có thể bị phát lại sang máy chủ khác chưa biết nonce đã được tiêu thụ. Có thể dùng kho trạng thái dùng chung, phân vùng theo định danh, hoặc thiết kế giao thức để mỗi thử thách được ràng buộc với một verifier cụ thể. Cần xem xét tính sẵn sàng của kho trạng thái, thời gian lưu bản ghi, khả năng phục hồi và xử lý khi nút mạng mất kết nối.

Không nên giữ mọi nonce vô thời hạn. Thử thách đã hết hạn có thể được dọn sau khoảng đệm phù hợp với thời gian chấp nhận và độ lệch đồng hồ. Tuy nhiên, bản ghi phải tồn tại đủ lâu để một phản hồi cũ không thể được chấp nhận trở lại. Chính sách lưu trạng thái là một phần của giao thức chống phát lại, không chỉ là tối ưu dung lượng.

## Ràng buộc phản hồi với đúng ngữ cảnh

Một nonce mới có thể chống phát lại trong cùng một luồng nhưng vẫn chưa đủ nếu phản hồi được chấp nhận ở nơi khác. Giao thức cần ràng buộc dữ liệu được ký hoặc MAC với ngữ cảnh sử dụng.

Các trường ngữ cảnh quan trọng có thể gồm:

- **Danh tính verifier:** phản hồi dành cho dịch vụ nào, tránh dùng lại chữ ký ở dịch vụ khác.
- **Danh tính prover:** thử thách được phát cho chủ thể nào, tránh chuyển phản hồi giữa các tài khoản hoặc thiết bị.
- **Vai trò và hướng xác thực:** phân biệt chữ ký của client với chữ ký của server để tránh tấn công phản chiếu (reflection attack).
- **Tên giao thức và mục đích:** ngăn dữ liệu được ký cho một giao thức bị diễn giải trong giao thức khác (cross-protocol attack).
- **Phiên hoặc kênh bảo mật:** gắn phản hồi với phiên hiện tại, ví dụ thông qua transcript hoặc channel binding mà giao thức hỗ trợ.
- **Hành động hoặc tài nguyên:** nếu thử thách xác nhận một yêu cầu cụ thể, ràng buộc phản hồi với nội dung yêu cầu và tài nguyên đích.

Nếu cùng một khóa được dùng ở nhiều vai trò, thêm nhãn vai trò và tên giao thức rõ ràng vào dữ liệu được ký/MAC giúp tách miền sử dụng (domain separation). Mã hóa dữ liệu theo định dạng chuẩn tắc, không nhập nhằng; tránh ký chuỗi có thể được phân tích theo nhiều cách khác nhau.

### Ngăn phản chiếu và chuyển tiếp thử thách

Tấn công phản chiếu có thể xảy ra khi một giao thức dùng cùng dạng thử thách ở cả hai hướng và kẻ tấn công khiến một bên phản hồi thử thách do chính bên đó tạo ra trong vai trò khác. Phân tách vai trò, nhãn giao thức và khóa theo mục đích giúp ngăn phản hồi của một hướng được chấp nhận ở hướng còn lại.

Tấn công chuyển tiếp (relay) khác với phát lại đơn thuần. Kẻ tấn công có thể chuyển thử thách trực tiếp đến một thiết bị hợp lệ và chuyển phản hồi thiết bị tạo ra về verifier trong thời gian thực. Nonce mới không tự ngăn được relay vì thiết bị hợp lệ đang ký đúng thử thách mới. Ràng buộc với kênh hoặc phiên, xác minh danh tính verifier, channel binding và các biện pháp xác nhận điểm cuối có thể giảm nguy cơ này. Trong một số môi trường, cần thêm xác minh hiện diện hoặc yếu tố gắn với người dùng; chữ ký của thiết bị không chứng minh người dùng chủ động đồng ý với giao dịch.

## Liên hệ với bắt tay TLS và mTLS

Trong TLS, bằng chứng sở hữu khóa không đơn giản là ký một nonce trần. Cơ chế bắt tay sử dụng dữ liệu phiên và transcript của quá trình thương lượng để ràng buộc bằng chứng với đúng kết nối và vai trò. Điều này giúp hạn chế việc chuyển một chữ ký hợp lệ từ phiên này sang phiên khác hoặc sang ngữ cảnh giao thức khác.

Trong mTLS, máy khách gửi chứng chỉ khi máy chủ yêu cầu. Máy khách còn phải chứng minh quyền sử dụng khóa riêng tương ứng theo cơ chế của TLS. Máy chủ xác minh chứng chỉ theo trust store và chính sách client authentication. Ở chiều ngược lại, máy khách xác minh chứng chỉ máy chủ và bằng chứng sở hữu khóa của máy chủ. Hai phía có thể dùng trust anchor khác nhau.

Khi thiết kế hệ thống, nên sử dụng cơ chế xác thực đã được chuẩn hóa của giao thức bảo mật thay vì tự tạo một giao thức challenge-response mới nếu không có nhu cầu và chuyên môn đánh giá phù hợp. Nếu cần thử thách ở tầng ứng dụng, phải bảo đảm nó không mâu thuẫn với xác thực kênh TLS và được ràng buộc với phiên, danh tính, mục đích cũng như hành động cần xác nhận.

## Các lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm | Cách khắc phục ở mức thiết kế |
|---|---|---|
| Ký một thông điệp cố định | Chữ ký cũ có thể được phát lại nguyên vẹn | Thêm thử thách mới và kiểm tra tính mới |
| Dùng nonce dễ đoán | Kẻ tấn công có thể chuẩn bị phản hồi trước khi thử thách được phát hành | Dùng nguồn ngẫu nhiên an toàn về mật mã |
| Tái sử dụng nonce | Phản hồi của phiên cũ có thể hợp lệ trong phiên mới | Không tái sử dụng trong phạm vi giao thức; quản lý trạng thái và không gian giá trị |
| Không đánh dấu nonce đã dùng | Cùng phản hồi có thể được chấp nhận nhiều lần | Tiêu thụ nonce nguyên tử và từ chối lần dùng sau |
| Chỉ kiểm tra timestamp | Thông điệp có thể bị phát lại trong cửa sổ thời gian | Kết hợp định danh duy nhất hoặc trạng thái chống trùng |
| Không ràng buộc danh tính đích/phiên/vai trò | Phản hồi có thể bị chuyển sang dịch vụ hoặc hướng xác thực khác | Ký/MAC cả ngữ cảnh và dùng domain separation |
| Chấp nhận chữ ký mà không xác minh chứng chỉ | Không biết khóa công khai thuộc danh tính nào hoặc có được tin cậy không | Xác minh chuỗi chứng chỉ và chính sách định danh trước khi cấp principal |
| Dùng một danh sách nonce cục bộ trong hệ thống nhiều nút | Nút khác có thể chấp nhận lại phản hồi đã dùng | Chia sẻ hoặc phân vùng trạng thái chống phát lại nhất quán |
| Cho rằng nonce ngăn được relay | Thử thách mới vẫn có thể được chuyển tiếp trực tiếp đến chủ thể hợp lệ | Ràng buộc phiên/kênh và xác minh đúng điểm cuối |
| Xem xác thực thành công là cấp quyền | Danh tính hợp lệ có thể không được phép thực hiện hành động | Thực hiện authorization riêng theo principal, tài nguyên và hành động |

## Kiểm thử cơ chế chống phát lại

Kiểm thử cần bao gồm cả trường hợp hợp lệ, trường hợp phát lại và các tình huống cạnh tranh. Một bộ kiểm thử ở mức giao thức nên xác minh:

1. **Thử thách mới:** phản hồi đúng cho nonce hiện tại được chấp nhận khi chứng chỉ và ngữ cảnh đều hợp lệ.
2. **Phản hồi cũ:** phản hồi đã dùng ở phiên trước bị từ chối khi gửi lại trong cùng verifier.
3. **Nonce hết hạn:** phản hồi đến sau thời hạn chấp nhận bị từ chối.
4. **Nonce không tồn tại:** phản hồi dùng giá trị chưa từng được phát hành bị từ chối.
5. **Sai ngữ cảnh:** phản hồi đúng chữ ký nhưng sai verifier, prover, vai trò, phiên, mục đích hoặc tài nguyên bị từ chối.
6. **Sai khóa hoặc chứng chỉ:** chữ ký không hợp lệ, khóa không khớp, chuỗi không tin cậy hoặc EKU không phù hợp bị từ chối.
7. **Gửi đồng thời:** hai bản sao của cùng phản hồi đến cùng lúc; tối đa một bản được chấp nhận.
8. **Nhiều verifier:** thử phát lại phản hồi đã dùng sang nút khác để xác nhận trạng thái chống phát lại được áp dụng trên toàn phạm vi dự kiến.
9. **Khôi phục và mất kết nối:** kiểm tra hành vi khi kho trạng thái khởi động lại, đồng bộ chậm hoặc một nút không truy cập được trạng thái dùng chung.
10. **Relay và phản chiếu:** kiểm tra phản hồi có bị chấp nhận ở sai vai trò, sai giao thức hoặc sai kênh hay không.
11. **Tác động nghiệp vụ:** gửi lại yêu cầu đã xác thực không làm phát sinh hành động trùng lặp; nếu hành động cần idempotency, kiểm tra khóa chống trùng ở tầng nghiệp vụ.

Không chỉ kiểm tra rằng một thông điệp bị từ chối. Cần xác nhận lý do từ chối đúng, nonce không bị tiêu thụ bởi yêu cầu sai nếu chính sách yêu cầu cho phép thử lại, và trạng thái sau lỗi không tạo cửa sổ chấp nhận phát lại. Chính sách tiêu thụ thử thách khi nhận phản hồi sai cần được quy định rõ để tránh cả việc thử đoán lẫn từ chối dịch vụ do kẻ tấn công cố ý làm cạn nonce.

## Tiêu chí review thiết kế

Khi review một giao thức challenge-response, hãy hỏi:

- Ai tạo nonce, bằng nguồn nào và trong phạm vi nào cần bảo đảm không trùng?
- Nonce khó đoán trước hay chỉ cần duy nhất? Thuộc tính nào được giao thức yêu cầu?
- Phản hồi mật mã bao phủ những trường nào ngoài nonce?
- Verifier kiểm tra chứng chỉ, danh tính, mục đích khóa và bằng chứng sở hữu khóa ra sao?
- Thử thách được ràng buộc với phiên, kênh, vai trò, đích và hành động như thế nào?
- Nonce được đánh dấu đã dùng ở đâu, theo thao tác nguyên tử nào và trong bao lâu?
- Các verifier khác nhau có thể chấp nhận cùng một phản hồi không? Nếu có, trạng thái chống phát lại được chia sẻ thế nào?
- Nếu phản hồi bị gửi lại sau khi một tác động nghiệp vụ đã xảy ra, hệ thống ngăn tác động trùng lặp ra sao?
- Giao thức có phân biệt phát lại với relay, và có biện pháp phù hợp cho từng loại không?

Một thiết kế vững chắc mô tả rõ cả bằng chứng mật mã lẫn trạng thái giao thức. Nonce tạo tính mới, chữ ký hoặc MAC chứng minh phản hồi được tạo bởi bên giữ khóa, kiểm tra chứng chỉ liên kết khóa với danh tính, còn bộ quản lý thử thách bảo đảm bằng chứng chỉ được chấp nhận một lần trong đúng ngữ cảnh.

## Kết luận

Challenge-response dùng nonce mới để buộc bên chứng minh tạo bằng chứng cho phiên hiện tại. Trong xác thực bằng chứng chỉ, chữ ký trên thử thách chứng minh khả năng sử dụng khóa riêng tương ứng; verifier vẫn phải kiểm tra chuỗi chứng chỉ, danh tính và chính sách. Chống phát lại đòi hỏi nonce khó đoán hoặc duy nhất theo yêu cầu giao thức, ràng buộc với đúng phiên/vai trò/đích, thời hạn hợp lý và cơ chế tiêu thụ một lần có tính nguyên tử. Những biện pháp này không tự ngăn relay, không thay thế bảo vệ khóa và không cấp quyền nghiệp vụ; chúng là một phần của thiết kế xác thực tổng thể.
