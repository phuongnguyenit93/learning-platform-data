# Phát lại chứng chỉ, chữ ký và vai trò của thử thách cùng ràng buộc phiên

Chứng chỉ số và chữ ký mật mã có thể được sao chép, lưu trữ và gửi lại. Điều đó tự nó không làm chứng chỉ hoặc chữ ký trở nên giả mạo: chứng chỉ vốn là dữ liệu công khai, còn chữ ký hợp lệ có thể được lưu để kiểm tra về sau. Rủi ro xuất hiện khi một hệ thống coi việc nhận lại dữ liệu mật mã cũ là bằng chứng rằng đối tác đang hiện diện, đang kiểm soát khóa riêng ở thời điểm hiện tại hoặc đang yêu cầu một hành động mới.

Đây là **tấn công phát lại (replay attack)**. Kẻ tấn công ghi lại một thông điệp xác thực hoặc một yêu cầu đã ký hợp lệ, rồi gửi lại thông điệp đó trong một ngữ cảnh khác hoặc vào thời điểm khác để được chấp nhận lần nữa. Cách phòng vệ cần phân biệt vai trò của chứng chỉ, chữ ký, thử thách mới (challenge), tính dùng một lần của nonce và ràng buộc thông điệp với đúng phiên hoặc kênh bảo mật.

Trong xác thực bằng chứng chỉ, chứng chỉ xác nhận mối liên hệ giữa khóa công khai và danh tính theo chính sách CA. Chữ ký do chủ thể tạo có thể chứng minh quyền kiểm soát khóa riêng, nhưng chỉ khi chữ ký được ràng buộc với dữ liệu mới và đúng ngữ cảnh. Một chứng chỉ được gửi lại không chứng minh người gửi hiện đang kiểm soát khóa riêng; một chữ ký cũ cũng không chứng minh người gửi đang thực hiện một yêu cầu mới.

## 1. Tấn công phát lại là gì?

Phát lại xảy ra khi kẻ tấn công ghi nhận một thông điệp hợp lệ rồi gửi lại nguyên trạng hoặc đưa nó vào một phiên giao tiếp khác. Kẻ tấn công có thể không cần biết khóa riêng, không cần phá thuật toán chữ ký và không cần giải mã nội dung. Nếu bên nhận không kiểm tra tính mới hoặc không ghi nhận thông điệp đã dùng, dữ liệu cũ có thể được chấp nhận lần nữa.

Ví dụ khái quát:

```text
Lần xác thực ban đầu:
  Chủ thể ── thông điệp đã ký hợp lệ ──> Bên xác minh
                                            │
                                            └─ Chấp nhận

Kẻ tấn công ghi lại thông điệp
                 │
                 ▼
Lần gửi lại:
  Kẻ tấn công ── thông điệp cũ ───────> Bên xác minh
                                            │
                                            └─ Nếu không kiểm tra tính mới:
                                               có thể chấp nhận lần nữa
```

Một hệ thống chống phát lại cần trả lời được các câu hỏi:

- Thông điệp này được tạo cho phiên hoặc yêu cầu nào?
- Nó có còn mới và còn trong thời hạn chấp nhận không?
- Thông điệp hoặc nonce này đã được sử dụng trước đó chưa?
- Nó có được gửi tới đúng dịch vụ, đúng principal và đúng hành động không?
- Nó có được ràng buộc với kênh hoặc transcript của phiên hiện tại không?

Nếu các câu hỏi này không được giải quyết, xác minh chữ ký thành công có thể chỉ chứng minh rằng dữ liệu từng được ký hợp lệ, chứ không chứng minh yêu cầu hiện tại là mới.

## 2. Phân biệt phát lại chứng chỉ với phát lại bằng chứng xác thực

Chứng chỉ X.509 thường chứa khóa công khai, Subject, Issuer, thời hạn, mục đích và chữ ký của CA. Chứng chỉ không chứa khóa riêng và thông thường không phải bí mật. Một chứng chỉ hợp lệ có thể được gửi trong nhiều lần bắt tay TLS cho tới khi hết hạn, bị thu hồi hoặc không còn được chính sách chấp nhận.

Vì vậy, cần phân biệt:

| Dữ liệu được gửi lại | Điều nó chứng minh | Điều nó không tự chứng minh |
|---|---|---|
| Chứng chỉ X.509 đã được phát hành | CA đã ký chứng nhận nội dung chứng chỉ theo chính sách của mình | Người gửi hiện kiểm soát khóa riêng tương ứng |
| Chữ ký của CA trên chứng chỉ | Nội dung chứng chỉ được CA ký và có thể kiểm tra tính toàn vẹn | Chủ thể đang hiện diện hoặc đang thực hiện yêu cầu mới |
| Chữ ký do chủ thể tạo trên dữ liệu tĩnh | Người tạo chữ ký từng kiểm soát khóa riêng hoặc có quyền dùng khóa tại thời điểm ký | Chữ ký được tạo cho phiên hiện tại hoặc chưa từng được dùng |
| Chữ ký trên một challenge mới | Người tạo chữ ký có thể sử dụng khóa riêng để ký challenge đó | Yêu cầu được cấp quyền; các điều kiện chính sách khác vẫn phải được kiểm tra |
| Chữ ký gắn với transcript phiên hiện tại | Bằng chứng mật mã được ràng buộc với dữ liệu của phiên cụ thể | Mọi hành động ở tầng ứng dụng đều được phép |

Một chứng chỉ công khai có thể được sao chép mà không cần sự cho phép của chủ thể. Bên xác minh không nên coi việc máy khách gửi đúng chứng chỉ là xác thực hoàn tất. Cần yêu cầu bằng chứng sở hữu khóa riêng (proof of possession) trong một giao thức có tính mới và có ràng buộc ngữ cảnh.

## 3. Chữ ký hợp lệ vẫn có thể bị phát lại

Chữ ký số xác minh rằng một giá trị dữ liệu đã được ký bằng khóa riêng tương ứng với khóa công khai được dùng để kiểm tra. Chữ ký bảo vệ tính toàn vẹn và hỗ trợ xác minh nguồn gốc mật mã, nhưng không tự cung cấp tính mới.

Giả sử một chủ thể ký thông điệp:

```text
"Tôi là service-A"
```

Nếu bên nhận chỉ kiểm tra chữ ký trên chuỗi cố định này, bất kỳ ai ghi lại chữ ký hợp lệ đều có thể gửi lại nó. Bên nhận không biết chữ ký được tạo cho phiên nào, thời điểm nào hoặc yêu cầu nào.

Vấn đề không nằm ở việc thuật toán chữ ký yếu. Ngay cả một chữ ký có độ an toàn mật mã cao vẫn có thể bị phát lại nếu nội dung được ký không chứa thông tin mới hoặc bên nhận không theo dõi việc sử dụng.

Để chống phát lại, dữ liệu được ký thường cần bao gồm một hoặc nhiều yếu tố:

- Nonce hoặc challenge mới do bên xác minh tạo.
- Mã định danh yêu cầu duy nhất.
- Thời điểm phát hành và thời hạn ngắn.
- Danh tính bên nhận hoặc audience.
- Loại giao thức và mục đích sử dụng.
- Hành động và tài nguyên cụ thể cần được xác nhận.
- Thông tin ràng buộc với phiên hoặc kênh bảo mật hiện tại.

Các trường này phải được đưa vào dữ liệu ký theo một cấu trúc rõ ràng và không mơ hồ. Chỉ thêm một giá trị vào header hoặc payload nhưng không đưa nó vào phần được ký thì không tạo ra ràng buộc mật mã.

## 4. Chữ ký của CA và proof of possession có vai trò khác nhau

Trong PKI, chữ ký của CA trên chứng chỉ cho phép bên nhận xác minh chứng chỉ được phát hành bởi CA có khóa công khai được tin cậy. Chữ ký đó không phải chữ ký của chủ thể trên một yêu cầu hiện tại.

Proof of possession chứng minh bên tham gia có khả năng sử dụng khóa riêng tương ứng với khóa công khai trong chứng chỉ. Một giao thức có thể yêu cầu chủ thể ký một challenge mới, ký transcript bắt tay hoặc thực hiện thao tác mật mã khác được quy định.

| Cơ chế | Bên ký | Dữ liệu được ký | Mục tiêu |
|---|---|---|---|
| Chữ ký chứng chỉ | CA | Nội dung chứng chỉ (phần được ký) | Xác nhận chứng chỉ do CA phát hành và không bị sửa đổi |
| Chữ ký challenge-response | Chủ thể chứng chỉ | Challenge và ngữ cảnh của yêu cầu | Chứng minh khả năng sử dụng khóa riêng trong phản hồi hiện tại |
| Chữ ký transcript bắt tay | Bên tham gia TLS | Transcript của quá trình bắt tay theo quy tắc giao thức | Ràng buộc proof of possession với phiên TLS cụ thể |
| Chữ ký yêu cầu ứng dụng | Chủ thể hoặc thành phần được ủy quyền | Phương thức, tài nguyên, nội dung và thông tin chống phát lại | Xác thực yêu cầu cụ thể và ngăn dùng lại ngoài ngữ cảnh |

Một hệ thống không được nhầm chữ ký CA với bằng chứng chủ thể đang kiểm soát khóa riêng. Tương tự, proof of possession không tự cấp quyền truy cập; authorization vẫn cần được thực hiện riêng.

## 5. Challenge-response chống phát lại

Challenge-response là một mẫu giao thức trong đó bên xác minh tạo một giá trị mới, gửi cho chủ thể và yêu cầu chủ thể chứng minh quyền kiểm soát khóa riêng bằng cách ký hoặc xử lý challenge theo quy tắc đã thống nhất.

Quy trình khái quát:

1. Bên xác minh tạo nonce ngẫu nhiên mới, đủ khó đoán.
2. Bên xác minh lưu nonce cùng principal hoặc yêu cầu đang chờ, thời hạn và ngữ cảnh.
3. Bên xác minh gửi challenge cho chủ thể.
4. Chủ thể tạo phản hồi có chữ ký trên challenge và các trường ngữ cảnh bắt buộc.
5. Bên xác minh kiểm tra chứng chỉ, đường dẫn tin cậy, chữ ký và sự khớp của ngữ cảnh.
6. Bên xác minh xác nhận nonce tồn tại, chưa hết hạn và chưa được sử dụng.
7. Bên xác minh đánh dấu nonce đã dùng một cách nguyên tử trước khi chấp nhận hành động.
8. Nếu bất kỳ điều kiện nào không đạt, phản hồi bị từ chối.

```text
Bên xác minh                         Chủ thể
     │                                 │
     │── Challenge mới + context ─────>│
     │                                 │
     │                       Ký challenge
     │                                 │
     │<── Chứng chỉ + chữ ký phản hồi ─│
     │                                 │
     │ Kiểm tra chứng chỉ              │
     │ Kiểm tra chữ ký                 │
     │ Kiểm tra nonce chưa dùng        │
     │ Kiểm tra context                │
     │ Đánh dấu nonce đã dùng          │
     │                                 │
     └──── Chấp nhận hoặc từ chối ─────┘
```

Kẻ tấn công có thể ghi lại phản hồi đã ký, nhưng khi gửi lại, nonce đã được đánh dấu sử dụng hoặc không còn gắn với yêu cầu đang chờ. Bên xác minh từ chối phản hồi cũ.

## 6. Yêu cầu đối với nonce hoặc challenge

Nonce là giá trị được dùng một lần trong một ngữ cảnh xác định. Một nonce tốt cần:

- **Khó đoán:** được tạo bằng nguồn ngẫu nhiên mật mã phù hợp, không dùng bộ đếm dễ dự đoán làm challenge duy nhất.
- **Đủ phân biệt:** không lặp trong phạm vi thời gian và tập yêu cầu có thể còn hiệu lực.
- **Có thời hạn:** chỉ được chấp nhận trong một khoảng thời gian ngắn, phù hợp với độ trễ và đặc tính hệ thống.
- **Dùng một lần:** sau khi chấp nhận, phải đánh dấu đã tiêu thụ và không cho dùng lại.
- **Gắn với yêu cầu:** lưu cùng principal, audience, hành động hoặc phiên tương ứng.
- **Được kiểm tra ở phía xác minh:** không tin trạng thái “nonce mới” do máy khách tự khai.

Nonce không cần giữ bí mật sau khi gửi cho chủ thể; điều quan trọng là kẻ tấn công không thể dự đoán trước giá trị mới và bên xác minh có thể phát hiện việc sử dụng lại. Challenge có thể được công khai trên kênh giao tiếp, nhưng phải được bảo vệ khỏi việc thay đổi ngữ cảnh và giả mạo phản hồi.

Một nonce ngẫu nhiên nhưng không được lưu trạng thái đã dùng vẫn có thể bị phát lại trong thời hạn chấp nhận. Ngược lại, một nonce có đánh dấu dùng một lần nhưng có thể đoán trước có thể bị kẻ tấn công lấy trước và làm gián đoạn hoặc chiếm quy trình. Cả tính khó đoán và tính dùng một lần đều quan trọng.

## 7. Ràng buộc chữ ký với đúng ngữ cảnh

Một challenge nên ràng buộc phản hồi với nhiều yếu tố hơn một chuỗi nonce đơn lẻ. Nếu cùng một chữ ký có thể được dùng ở nhiều dịch vụ hoặc nhiều giao thức, nó có thể bị chuyển từ ngữ cảnh này sang ngữ cảnh khác.

Thông điệp được ký có thể bao gồm:

| Trường | Mục đích |
|---|---|
| `protocol` | Xác định giao thức hoặc loại thông điệp để tránh dùng chữ ký chéo giao thức |
| `challenge` | Giá trị mới do bên xác minh tạo |
| `audience` | Bên nhận hoặc dịch vụ được phép xác minh phản hồi |
| `principal` | Danh tính mà chủ thể tuyên bố; phải được đối chiếu với chứng chỉ đã xác minh |
| `action` | Hành động mà phản hồi đang xác nhận |
| `resource` | Tài nguyên cụ thể liên quan tới yêu cầu |
| `session_binding` | Tham chiếu mật mã tới phiên hoặc kênh hiện tại nếu giao thức yêu cầu |
| `issued_at` / `expires_at` | Khoảng thời gian hiệu lực của thông điệp |
| `request_id` | Định danh duy nhất cho yêu cầu nghiệp vụ |

Không phải giao thức nào cũng cần tất cả trường. Tuy nhiên, trường nào được dùng để quyết định danh tính, phạm vi hoặc tính mới thì cần được bảo vệ toàn vẹn và kiểm tra ở phía nhận. `audience` đặc biệt hữu ích để ngăn phản hồi dành cho dịch vụ A được dùng tại dịch vụ B.

## 8. Ràng buộc với phiên và kênh bảo mật

Ràng buộc phiên (session binding) gắn bằng chứng xác thực với một phiên giao tiếp cụ thể. Mục tiêu là làm cho một thông điệp được ghi lại ở phiên trước không thể dùng lại trong phiên khác.

Các dạng ràng buộc có thể gồm:

- Hash của transcript bắt tay theo giao thức.
- Giá trị channel binding hoặc TLS exporter được sử dụng theo chuẩn và mục đích phù hợp.
- Một định danh phiên mật mã được tạo mới và không thể bị máy khách tùy ý chọn.
- Challenge được gửi trong phiên hiện tại và được ký cùng thông tin nhận diện phiên.
- Mã định danh yêu cầu được ràng buộc với khóa phiên hoặc token có audience cụ thể.

Không nên chỉ dựa vào một session ID dạng văn bản do máy khách tự gửi. Session ID chỉ có giá trị ràng buộc khi nó được tạo, xác minh và bảo vệ theo giao thức; một chuỗi có thể sao chép không tự tạo ra tính mới.

Nếu phản hồi được ràng buộc với transcript hoặc channel binding của phiên A, việc phát lại trong phiên B sẽ không khớp vì dữ liệu phiên khác nhau. Bên xác minh cần tính hoặc kiểm tra ràng buộc theo cùng một định nghĩa ở cả hai phía.

## 9. Proof of possession trong bắt tay TLS

TLS sử dụng cơ chế xác thực mật mã để ràng buộc chứng chỉ với một lần bắt tay cụ thể. Trong các bắt tay dựa trên chứng chỉ, thông điệp `CertificateVerify` chứng minh bên gửi kiểm soát khóa riêng tương ứng bằng cách ký dữ liệu bắt tay theo quy tắc phiên bản TLS. Thông điệp `Finished` tiếp tục xác nhận tính toàn vẹn của transcript và việc các bên nắm giữ bí mật phiên.

Ở mức khái niệm:

- Chứng chỉ cung cấp khóa công khai và thông tin danh tính đã được CA ký.
- `CertificateVerify` chứng minh quyền sử dụng khóa riêng và ràng buộc chữ ký với transcript của lần bắt tay.
- `Finished` xác nhận transcript và bí mật phiên theo giao thức.
- Nonce ngẫu nhiên, tham số trao đổi khóa và transcript mới làm cho bằng chứng của một lần bắt tay không thể đơn giản được phát lại như bằng chứng cho lần khác.

Vì vậy, gửi lại nguyên chứng chỉ máy chủ hoặc máy khách không đủ để giả mạo một lần bắt tay TLS mới. Kẻ tấn công cần đáp ứng các kiểm tra mật mã của phiên hiện tại. Tuy nhiên, triển khai vẫn cần dùng đúng phiên bản giao thức, kiểm tra chứng chỉ và tránh tự xây dựng giao thức challenge-response không theo chuẩn.

## 10. TLS 1.2 và TLS 1.3: ràng buộc bằng chứng với transcript

TLS 1.2 và TLS 1.3 có cấu trúc bắt tay và chi tiết chữ ký khác nhau, nhưng đều dùng transcript của bắt tay để liên kết bằng chứng xác thực với phiên.

Trong TLS 1.3, `CertificateVerify` ký transcript theo một context string được định nghĩa trong giao thức, giúp phân biệt mục đích chữ ký và ràng buộc chữ ký với quá trình bắt tay cụ thể. `Finished` dùng khóa dẫn xuất từ bí mật phiên để xác nhận transcript.

Trong TLS 1.2, chữ ký xác thực chứng chỉ cũng được tính trên dữ liệu bắt tay theo quy tắc giao thức, bao gồm các giá trị ngẫu nhiên và transcript liên quan. Việc thay đổi phiên sẽ làm dữ liệu xác thực khác đi.

Không nên tự thay thế các cơ chế này bằng việc ký riêng một chuỗi cố định như Subject DN, CN hoặc tên dịch vụ. Nếu ứng dụng cần xác thực ngoài TLS, cần dùng một giao thức challenge-response hoặc chữ ký yêu cầu được thiết kế và kiểm tra riêng, có nonce, audience và ràng buộc phiên khi cần.

## 11. Phát lại chữ ký trong yêu cầu ứng dụng

Một hệ thống có thể dùng chứng chỉ để ký yêu cầu nghiệp vụ, chẳng hạn lệnh thanh toán, thông điệp trao đổi giữa dịch vụ hoặc yêu cầu phê duyệt. Nếu chữ ký chỉ bao phủ nội dung nghiệp vụ mà không có mã yêu cầu duy nhất, thời hạn hoặc cơ chế chống dùng lại, một thông điệp hợp lệ có thể được gửi lại.

Ví dụ, một thông điệp đã ký:

```text
action = transfer
source = account-A
destination = account-B
amount = 100
signature = Sign(private_key, canonical_message)
```

Nếu bên nhận chấp nhận cùng `canonical_message` nhiều lần, thông điệp có thể gây ra nhiều giao dịch giống nhau. Chữ ký vẫn hợp lệ trong mỗi lần kiểm tra vì dữ liệu không đổi.

Để chống phát lại, yêu cầu đã ký có thể bao gồm:

```text
protocol = "payment-request-v1"
issuer = "service-A"
audience = "payment-service"
request_id = "unique-request-id"
nonce = "fresh-challenge"
issued_at = "creation-time"
expires_at = "short-expiry"
action = "transfer"
source = "account-A"
destination = "account-B"
amount = 100
```

Bên nhận xác minh chữ ký trên toàn bộ cấu trúc chuẩn hóa, kiểm tra audience, thời hạn, nonce và `request_id`, sau đó ghi nhận yêu cầu đã xử lý. Nếu cùng một yêu cầu được gửi lại, bên nhận phát hiện ID hoặc nonce đã dùng và không thực hiện giao dịch lần nữa.

## 12. Tại sao timestamp đơn lẻ chưa đủ?

Timestamp giúp giới hạn khoảng thời gian một thông điệp được chấp nhận. Tuy nhiên, nếu một thông điệp hợp lệ có timestamp nằm trong cửa sổ cho phép, kẻ tấn công có thể gửi lại nó nhiều lần trong cửa sổ đó.

Ví dụ, một chữ ký được chấp nhận trong khoảng vài phút kể từ `issued_at`. Kẻ tấn công ghi lại thông điệp và gửi lại ngay trong khoảng thời gian này. Nếu bên nhận chỉ kiểm tra đồng hồ mà không theo dõi `request_id`, nonce hoặc trạng thái đã xử lý, mọi lần gửi lại đều có thể vượt qua kiểm tra thời hạn.

Timestamp nên kết hợp với:

- Cửa sổ thời gian ngắn và quy tắc sai lệch đồng hồ được xác định.
- Nonce hoặc request ID duy nhất.
- Replay cache hoặc kho trạng thái đã xử lý.
- Audience và mục đích giao thức.
- Ràng buộc principal và tài nguyên.

Timestamp cũng cần được lấy từ dữ liệu đã ký. Nếu thời gian được truyền ở header hoặc trường ngoài chữ ký, kẻ tấn công có thể sửa nó để kéo dài thời hạn hoặc thay đổi ngữ cảnh.

## 13. Replay cache và đánh dấu sử dụng một lần

Replay cache lưu các nonce, request ID hoặc định danh thông điệp đã được chấp nhận trong khoảng thời gian cần thiết. Khi nhận yêu cầu mới, hệ thống kiểm tra giá trị đó đã xuất hiện chưa.

Một triển khai cần bảo đảm:

- Khóa cache đủ duy nhất, ví dụ kết hợp issuer/principal, audience, loại giao thức và nonce hoặc request ID.
- Việc kiểm tra chưa tồn tại và ghi nhận đã dùng phải là thao tác nguyên tử.
- Thời gian lưu giữ bao phủ toàn bộ cửa sổ mà thông điệp cũ có thể được chấp nhận.
- Cache được chia sẻ hoặc đồng bộ giữa các nút có thể xác minh cùng một thông điệp.
- Khi cache không khả dụng, hành vi từ chối hoặc dự phòng được quy định rõ; không tự động bỏ qua chống phát lại.
- Dữ liệu cache được giới hạn để tránh bị lấp đầy bằng yêu cầu giả.

Một lỗi thường gặp là kiểm tra nonce chưa dùng rồi mới thực hiện hành động, sau đó mới đánh dấu nonce. Hai yêu cầu đồng thời có thể cùng vượt qua bước kiểm tra trước khi một trong hai ghi trạng thái. Cần thao tác nguyên tử kiểu “chỉ tạo nếu chưa tồn tại” hoặc một giao dịch tương đương trước khi thực hiện tác động không thể đảo ngược.

## 14. Chống phát lại trong môi trường phân tán

Trong một cụm nhiều máy chủ, cùng một yêu cầu có thể được định tuyến tới các nút khác nhau. Nếu mỗi nút giữ replay cache cục bộ, một thông điệp được chấp nhận ở nút A vẫn có thể được phát lại tới nút B vì B chưa biết nonce đã dùng.

Các lựa chọn thiết kế:

- Dùng kho replay state dùng chung có tính nhất quán phù hợp.
- Phân vùng request ID theo một dịch vụ xác minh trung tâm.
- Định tuyến mọi lần kiểm tra cùng một nonce tới một chủ sở hữu trạng thái duy nhất.
- Dùng cơ chế idempotency ở tầng nghiệp vụ để ngăn tác động lặp, kết hợp với kiểm tra chữ ký và thời hạn.
- Đồng bộ thời gian và quy tắc hết hạn giữa các nút.

Không nên giả định bộ nhớ cục bộ của từng proxy hoặc backend đủ để chống phát lại toàn hệ thống. Phạm vi replay cache phải tương ứng với phạm vi mà một thông điệp có thể được gửi tới.

## 15. Ràng buộc audience và chống phát lại chéo giao thức

Một chữ ký hoặc challenge có thể bị dùng trong một dịch vụ khác nếu dữ liệu được ký không nêu rõ bên nhận và mục đích. Đây là dạng nhầm lẫn ngữ cảnh (cross-protocol hoặc cross-audience replay).

Ví dụ, cùng một khóa chứng chỉ được dùng cho hai dịch vụ. Nếu cả hai dịch vụ đều chấp nhận chữ ký trên chuỗi `approve`, chữ ký tạo cho dịch vụ A có thể bị gửi sang dịch vụ B.

Biện pháp:

- Đưa tên giao thức hoặc loại thông điệp vào dữ liệu được ký.
- Ràng buộc audience hoặc định danh dịch vụ đích.
- Ràng buộc action và resource cụ thể.
- Dùng context string hoặc domain separation theo thiết kế giao thức.
- Không tái sử dụng cùng một challenge cho nhiều dịch vụ hoặc nhiều mục đích.
- Kiểm tra chứng chỉ có mục đích sử dụng phù hợp, nhưng không dùng EKU thay cho audience của từng yêu cầu.

EKU và Key Usage giới hạn mục đích của khóa/chứng chỉ ở cấp chứng chỉ. Audience ràng buộc một thông điệp hoặc token với bên nhận cụ thể. Hai lớp này bổ sung cho nhau.

## 16. TLS 1.3 0-RTT và nguy cơ phát lại dữ liệu sớm

TLS 1.3 có thể cho phép máy khách gửi early data (0-RTT) khi đề xuất khôi phục phiên bằng PSK. Cơ chế này giảm độ trễ nhưng dữ liệu sớm có thể bị phát lại trong một số điều kiện triển khai và mạng. Nó dựa trên bí mật phiên trước đó, không phải một lần xác thực chứng chỉ mới đầy đủ cho từng yêu cầu early data.

Ứng dụng cần xem xét:

- Không gửi thao tác có tác động không thể lặp an toàn qua 0-RTT nếu không có biện pháp chống phát lại phù hợp.
- Ưu tiên thao tác idempotent hoặc thiết kế có request ID và kiểm soát trùng lặp.
- Dùng cơ chế anti-replay của TLS 1.3 theo cấu hình và khả năng triển khai, đặc biệt khi có nhiều máy chủ.
- Từ chối early data đối với endpoint nhạy cảm hoặc yêu cầu tính mới mạnh.
- Không suy luận rằng dữ liệu 0-RTT đã được xác minh lại bằng chứng chỉ mới nhất.
- Khi chứng chỉ hoặc chính sách tin cậy thay đổi khẩn cấp, cân nhắc vô hiệu hóa ticket/PSK cũ và yêu cầu full handshake.

0-RTT không làm TLS 1.3 mất an toàn nói chung; đây là lựa chọn hiệu năng có điều kiện. Ứng dụng phải hiểu rủi ro phát lại của early data và quyết định loại thao tác nào có thể chấp nhận.

## 17. Phát lại trong xác thực hai chiều bằng chứng chỉ

Trong mTLS, cả hai phía có thể trình chứng chỉ và chứng minh quyền kiểm soát khóa riêng. Việc gửi lại chứng chỉ máy khách hoặc máy chủ không tự tạo ra một phiên đã xác thực mới. Mỗi lần bắt tay đầy đủ cần có bằng chứng gắn với transcript và bí mật của phiên đó.

Các lưu ý:

- Máy chủ phải yêu cầu và xác minh proof of possession của máy khách theo giao thức TLS, không chỉ đọc Subject hoặc SAN.
- Máy khách cũng phải xác minh chứng chỉ máy chủ và bằng chứng tương ứng.
- Không chuyển một chữ ký `CertificateVerify` cũ sang một phiên khác; nó được ràng buộc với transcript của phiên ban đầu.
- Nếu dùng session resumption, cần hiểu danh tính và trạng thái xác thực được kế thừa từ phiên gốc theo cơ chế TLS và chính sách triển khai.
- Nếu cần xác minh lại chứng chỉ hoặc quyền ngay lập tức, có thể cần từ chối ticket cũ, buộc full handshake hoặc thực hiện kiểm tra authorization mới.
- Xác thực ở TLS không thay thế kiểm tra quyền nghiệp vụ cho từng yêu cầu.

## 18. Thử thách không được tái sử dụng hoặc ràng buộc sai

Challenge-response chỉ hiệu quả khi challenge thực sự gắn với một lần xác thực. Một số lỗi thiết kế có thể làm mất tác dụng:

- **Challenge cố định:** dùng một chuỗi không đổi cho mọi lần xác thực khiến phản hồi cũ dùng lại được.
- **Challenge có thể đoán:** kẻ tấn công có thể chuẩn bị phản hồi trước hoặc chiếm trước challenge.
- **Không lưu trạng thái đã dùng:** nonce hợp lệ có thể được gửi lại nhiều lần trong thời hạn.
- **Thời hạn quá dài:** tăng khoảng thời gian mà thông điệp cũ có thể bị chấp nhận.
- **Không ràng buộc principal:** phản hồi của một chứng chỉ có thể bị thử trong ngữ cảnh tài khoản khác.
- **Không ràng buộc audience:** phản hồi dành cho dịch vụ này có thể bị dùng tại dịch vụ khác.
- **Không ràng buộc phiên:** phản hồi ghi lại từ một kết nối có thể bị chuyển sang kết nối khác.
- **Đánh dấu đã dùng sau khi thực hiện hành động:** tạo cửa sổ cho hai yêu cầu đồng thời cùng được chấp nhận.
- **Replay cache cục bộ:** thông điệp đã dùng ở nút này vẫn được nút khác chấp nhận.
- **Chuẩn hóa dữ liệu ký không nhất quán:** hai bên diễn giải cùng thông điệp theo cách khác nhau hoặc bỏ qua trường quan trọng.

## 19. Thiết kế cấu trúc dữ liệu ký rõ ràng

Không nên ký một chuỗi ghép tùy tiện như `principal + nonce + action` nếu không có quy tắc phân tách và mã hóa duy nhất. Các giá trị có thể chứa dấu phân cách, khoảng trắng hoặc biểu diễn tương đương khác nhau.

Một giao thức nên xác định:

1. Cấu trúc dữ liệu có kiểu và phiên bản.
2. Quy tắc canonicalization hoặc encoding duy nhất.
3. Các trường bắt buộc và trường tùy chọn.
4. Phạm vi chữ ký: toàn bộ trường nào được bảo vệ.
5. Thuật toán chữ ký và tham số được phép.
6. Domain separation hoặc context string để tránh dùng chữ ký cho mục đích khác.
7. Cách kiểm tra nonce, timestamp, audience và request ID.
8. Hành vi khi trường bị thiếu, lặp, sai định dạng hoặc không hỗ trợ.

Ví dụ cấu trúc logic:

```text
SignedChallenge = {
    version,
    protocol_context,
    audience,
    principal_reference,
    nonce,
    session_binding,
    issued_at,
    expires_at,
    requested_action,
    requested_resource
}

signature = Sign(private_key, CanonicalEncode(SignedChallenge))
```

Bên xác minh phải kiểm tra chữ ký trên đúng biểu diễn chuẩn và xác nhận mọi trường ràng buộc. Nếu `audience`, `nonce` hoặc `session_binding` nằm ngoài phần được ký, chúng có thể bị thay đổi mà chữ ký vẫn hợp lệ trên phần còn lại.

## 20. Quy trình xác minh chống phát lại

Một quy trình kiểm tra phản hồi có chữ ký có thể thực hiện theo thứ tự:

1. Phân tích thông điệp theo định dạng và phiên bản được hỗ trợ.
2. Xác minh chứng chỉ, đường dẫn tin cậy, mục đích sử dụng và trạng thái theo chính sách.
3. Xác định khóa công khai được phép dùng để kiểm tra chữ ký.
4. Kiểm tra chữ ký trên toàn bộ dữ liệu đã canonicalize.
5. Kiểm tra protocol context, audience, principal, action và resource.
6. Kiểm tra thời điểm phát hành và hết hạn theo cửa sổ cho phép.
7. Kiểm tra nonce hoặc request ID chưa từng được chấp nhận trong phạm vi liên quan.
8. Kiểm tra ràng buộc phiên/kênh nếu giao thức yêu cầu.
9. Ghi nhận nonce/request ID đã dùng bằng thao tác nguyên tử.
10. Đánh giá quyền truy cập riêng và thực hiện hành động nếu được phép.

Nếu xác minh chữ ký thất bại, không tiếp tục dùng các trường trong thông điệp để ánh xạ danh tính hoặc cấp quyền. Nếu nonce đã dùng, hết hạn hoặc không thuộc yêu cầu đang chờ, từ chối phản hồi dù chữ ký vẫn hợp lệ.

## 21. Ma trận kiểm thử chống phát lại

Kiểm thử cần chứng minh cả tính hợp lệ mật mã và tính mới của thông điệp.

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Chứng chỉ hợp lệ được gửi lại trong một lần bắt tay mới và proof of possession mới hợp lệ | Có thể chấp nhận; gửi lại chứng chỉ công khai tự nó không phải lỗi |
| Chỉ gửi chứng chỉ mà không chứng minh quyền kiểm soát khóa riêng | Từ chối xác thực khi giao thức yêu cầu proof of possession |
| Gửi lại chữ ký challenge đã được chấp nhận | Từ chối vì nonce đã được dùng |
| Gửi chữ ký hợp lệ với nonce chưa từng được cấp | Từ chối vì không có challenge đang chờ tương ứng |
| Gửi chữ ký với nonce hết hạn | Từ chối |
| Thay audience sau khi ký | Chữ ký không hợp lệ hoặc audience không khớp; từ chối |
| Gửi phản hồi dành cho dịch vụ A tới dịch vụ B | Từ chối do audience/protocol context không khớp |
| Phát lại chữ ký từ phiên TLS cũ trong phiên mới | Từ chối do transcript hoặc session binding khác |
| Gửi lại signed request có request ID đã xử lý | Không thực hiện tác động lần hai; trả kết quả trùng lặp theo chính sách |
| Timestamp còn trong cửa sổ nhưng request ID đã dùng | Từ chối hoặc trả kết quả idempotent đã lưu; không thực hiện lại |
| Hai yêu cầu đồng thời dùng cùng nonce | Chỉ một yêu cầu có thể tiêu thụ nonce thành công |
| Cùng nonce được gửi tới hai nút khác nhau | Toàn cụm phát hiện việc dùng lại |
| Gửi dữ liệu 0-RTT có thao tác không idempotent | Bị từ chối hoặc được bảo vệ bằng cơ chế chống phát lại được thiết kế rõ |
| Chứng chỉ bị thu hồi nhưng thông điệp cũ có chữ ký hợp lệ | Từ chối theo chính sách trạng thái chứng chỉ và phiên |

## 22. Những lỗi thường gặp

- **Coi chứng chỉ là bí mật:** chứng chỉ là dữ liệu công khai; cần proof of possession để xác minh quyền kiểm soát khóa riêng.
- **Coi chữ ký hợp lệ là thông điệp mới:** chữ ký không tự chống phát lại.
- **Ký một chuỗi cố định:** phản hồi cũ có thể được dùng lại.
- **Dùng timestamp mà không có replay cache:** thông điệp có thể bị phát lại nhiều lần trong cửa sổ thời gian.
- **Dùng nonce nhưng không đánh dấu đã dùng:** nonce vẫn được chấp nhận lặp lại.
- **Đánh dấu nonce sau khi thực hiện hành động:** yêu cầu đồng thời có thể cùng vượt qua kiểm tra.
- **Không ràng buộc audience:** chữ ký hoặc challenge có thể bị chuyển sang dịch vụ khác.
- **Không ràng buộc phiên:** phản hồi của phiên trước có thể bị thử trong phiên mới.
- **Chỉ lưu replay cache ở một nút:** nút khác có thể chấp nhận cùng thông điệp.
- **Bỏ qua 0-RTT:** dữ liệu sớm có đặc tính phát lại riêng và cần chính sách ứng dụng.
- **Nhầm xác thực với cấp quyền:** proof of possession không chứng minh hành động được phép.
- **Tự thiết kế định dạng ký mơ hồ:** hai bên có thể diễn giải khác nhau hoặc bỏ sót trường quan trọng.

## 23. Danh sách rà soát cho giao thức xác thực bằng chứng chỉ

Trước khi chấp nhận một chữ ký hoặc phản hồi chứng chỉ, hãy xác nhận:

- Chứng chỉ đã được xác minh theo trust anchor, thời hạn, trạng thái thu hồi và mục đích phù hợp.
- Chữ ký được kiểm tra bằng khóa công khai trong chứng chỉ đã xác thực.
- Dữ liệu được ký chứng minh quyền kiểm soát khóa riêng trong ngữ cảnh hiện tại.
- Challenge/nonce được tạo mới bằng nguồn ngẫu nhiên phù hợp và đủ khó đoán.
- Nonce gắn với principal, audience, hành động, tài nguyên hoặc phiên theo yêu cầu.
- Nonce có thời hạn và chỉ được chấp nhận một lần.
- Việc kiểm tra và tiêu thụ nonce/request ID là nguyên tử.
- Replay cache bao phủ mọi nút có thể xác minh cùng một thông điệp.
- Timestamp được ký và kết hợp với cơ chế phát hiện dùng lại.
- Chữ ký được ràng buộc với đúng protocol context và audience.
- Session binding hoặc transcript binding được kiểm tra nếu cần ngăn phát lại chéo phiên.
- Signed request bao phủ action, resource và nội dung quan trọng trong phần được ký.
- 0-RTT chỉ được bật cho dữ liệu phù hợp với rủi ro phát lại và chính sách idempotency.
- Thay đổi chứng chỉ, thu hồi khóa và thay đổi quyền được áp dụng cho phiên/ticket cũ theo chính sách.
- Xác thực và authorization được thực hiện riêng; chữ ký hợp lệ không tự cấp quyền.
- Nhật ký ghi nhận nonce/request ID đã dùng và lý do từ chối mà không lưu bí mật mật mã.

## 24. Nguyên tắc cần ghi nhớ

Chứng chỉ công khai có thể được gửi lại; chữ ký hợp lệ cũng có thể bị phát lại nếu dữ liệu ký không gắn với một yêu cầu mới. Chữ ký của CA xác nhận chứng chỉ được phát hành, còn proof of possession chứng minh khả năng sử dụng khóa riêng. Để proof of possession có giá trị trong một lần xác thực cụ thể, phản hồi cần được ràng buộc với challenge mới, transcript hoặc phiên hiện tại và đúng audience.

Một cơ chế chống phát lại đầy đủ kết hợp nonce khó đoán, thời hạn phù hợp, trạng thái dùng một lần, replay cache nhất quán, ràng buộc principal/action/resource và kiểm tra phiên khi cần. Timestamp đơn lẻ hoặc một chữ ký trên dữ liệu tĩnh không đủ. Với TLS, các chữ ký trên transcript và cơ chế Finished ràng buộc bằng chứng vào phiên; với yêu cầu ứng dụng, cần thiết kế request ID, audience và idempotency phù hợp. Cuối cùng, dù xác thực và chống phát lại thành công, hệ thống vẫn phải kiểm tra quyền trước khi thực hiện hành động.

## Tài liệu chuẩn tham khảo

- RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and Certificate Revocation List (CRL) Profile.
- RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3, đặc biệt các phần CertificateVerify, Finished, PSK và 0-RTT.
- RFC 5246 — The Transport Layer Security (TLS) Protocol Version 1.2.
- RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP), tham khảo cách ràng buộc proof-of-possession với yêu cầu và thời gian.
