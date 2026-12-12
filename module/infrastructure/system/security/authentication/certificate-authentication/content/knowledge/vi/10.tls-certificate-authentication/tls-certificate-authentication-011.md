# Dữ liệu TLS 0-RTT và trách nhiệm chống phát lại ở tầng ứng dụng

TLS 1.3 hỗ trợ **early data**, thường được gọi là **0-RTT (zero round-trip time)**, để client gửi một phần dữ liệu ứng dụng ngay trong thông điệp mở đầu của một kết nối được tiếp tục bằng PSK (pre-shared key) từ phiên trước. Cách này có thể giảm độ trễ cho yêu cầu đầu tiên. Tuy nhiên, dữ liệu 0-RTT có đặc tính quan trọng: **có thể bị phát lại (replay)**. Một thông điệp đã được mã hóa và xác thực toàn vẹn vẫn có thể bị gửi lại nhiều lần, và máy chủ có thể xử lý nó như nhiều yêu cầu riêng nếu không có biện pháp phù hợp.

Vì vậy, bật 0-RTT là một quyết định về ngữ nghĩa ứng dụng, không chỉ là một tùy chọn tăng tốc TLS. Lớp TLS có thể áp dụng cơ chế chống phát lại, nhưng không thể bảo đảm mọi triển khai phân tán loại bỏ được mọi trường hợp phát lại. Ứng dụng phải xác định thao tác nào an toàn khi lặp lại, thao tác nào cần mã yêu cầu duy nhất và cách ngăn một yêu cầu đã xử lý tạo ra tác động lần thứ hai.

Nội dung này thuộc phạm vi xác thực chứng chỉ và bảo mật TLS nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. 0-RTT là gì và dữ liệu được gửi khi nào?

Trong một kết nối TLS 1.3 mới hoàn toàn, hai bên thực hiện bắt tay để thỏa thuận khóa và xác thực theo cấu hình. Với kết nối tiếp tục (resumption), client có thể sử dụng PSK được thiết lập từ một phiên trước, thường được biểu diễn qua session ticket. Nếu server cho phép early data, client có thể gửi dữ liệu ứng dụng được mã hóa bằng khóa early-data ngay trong ClientHello, trước khi bắt tay mới hoàn tất.

Điều này khác với dữ liệu ứng dụng thông thường được gửi sau khi bắt tay hoàn tất:

- **Dữ liệu 1-RTT:** được gửi sau khi các bên hoàn tất bắt tay và thiết lập khóa ứng dụng của kết nối hiện tại.
- **Dữ liệu 0-RTT:** được gửi sớm trong quá trình tiếp tục phiên, dựa trên PSK từ phiên trước; server có thể chấp nhận hoặc từ chối phần dữ liệu này.

0-RTT giúp giảm thời gian chờ một vòng trao đổi trước khi gửi yêu cầu đầu tiên. Đổi lại, early data không có đầy đủ các thuộc tính bảo mật giống dữ liệu 1-RTT. Đặc biệt, dữ liệu 0-RTT không có tính forward secrecy như dữ liệu ứng dụng sau bắt tay trong TLS 1.3 và có rủi ro phát lại.

```text
Client                                      Server
  |                                            |
  |--- ClientHello + PSK + early data ------->|
  |                                            | kiểm tra PSK và chính sách 0-RTT
  |                                            | quyết định chấp nhận / từ chối
  |<-------------- ServerHello ---------------|
  |<--------- phần còn lại của bắt tay --------|
  |                                            |
  |<========== dữ liệu ứng dụng 1-RTT =========>|
```

Sơ đồ chỉ minh họa luồng khái quát. Việc server có chấp nhận early data hay không phụ thuộc cấu hình, ticket, chính sách chống phát lại và khả năng của ứng dụng. Client cũng cần xử lý trường hợp early data bị từ chối và gửi lại yêu cầu sau khi bắt tay hoàn tất.

## 2. Vì sao dữ liệu 0-RTT có thể bị phát lại?

Mã hóa bảo vệ nội dung khỏi bị đọc trái phép; xác thực toàn vẹn giúp phát hiện dữ liệu bị sửa đổi. Nhưng hai thuộc tính này không tự chứng minh thông điệp chỉ được gửi một lần.

Kẻ tấn công có khả năng quan sát hoặc chuyển tiếp lưu lượng có thể ghi lại một thông điệp ClientHello chứa early data rồi gửi lại thông điệp đó. Nếu server hoặc một nút khác chấp nhận cùng dữ liệu lần nữa, thao tác ứng dụng có thể được thực hiện lặp lại. Kẻ tấn công không nhất thiết phải giải mã hoặc thay đổi nội dung để tạo ra tình huống này.

Ví dụ, một client gửi yêu cầu tạo giao dịch trong early data. Nếu server xử lý yêu cầu đầu tiên nhưng thông điệp bị phát lại tới cùng server hoặc một server khác, hệ thống có thể tạo hai giao dịch nếu không có cơ chế nhận diện yêu cầu trùng lặp. Kết quả là một yêu cầu hợp lệ về mật mã có thể gây ra tác động nghiệp vụ nhiều lần.

Phát lại có thể xuất hiện ở nhiều phạm vi:

- **Cùng một server:** cùng một early data được server nhận lại trong khoảng thời gian ticket còn được chấp nhận.
- **Nhiều server trong cụm:** hai nút khác nhau nhận cùng yêu cầu nhưng không chia sẻ trạng thái chống phát lại.
- **Nhiều vùng hoặc trung tâm dữ liệu:** trạng thái chống phát lại cục bộ không phát hiện bản sao được gửi tới vùng khác.
- **Client gửi lại sau lỗi:** client không biết server đã xử lý early data hay chưa, rồi gửi lại thao tác sau khi bắt tay hoàn tất.

Phải phân biệt phát lại ở tầng TLS với việc client chủ động retry do timeout. Cả hai đều có thể khiến ứng dụng nhận cùng một thao tác nhiều lần. Bởi vậy, tính đúng đắn của nghiệp vụ cần được bảo vệ ngay cả khi TLS có cơ chế chống phát lại.

## 3. Giới hạn của chống phát lại ở tầng TLS

TLS 1.3 định nghĩa các cơ chế và khuyến nghị để server giảm nguy cơ nhận early data bị phát lại. Ví dụ, server có thể theo dõi việc sử dụng ticket hoặc thông tin ClientHello, dùng trạng thái chống phát lại trong một cửa sổ thời gian, hoặc từ chối early data khi không thể đánh giá an toàn.

Tuy nhiên, các cơ chế này có giới hạn triển khai:

- **Trạng thái chỉ nằm trên một nút:** nếu server A đã ghi nhận ticket nhưng server B không biết điều đó, bản sao có thể được chấp nhận tại B.
- **Trạng thái không được cập nhật nguyên tử:** hai yêu cầu giống nhau đến đồng thời ở hai nút có thể cùng vượt qua kiểm tra trước khi một nút ghi nhận ticket đã dùng.
- **Bộ nhớ chống phát lại hết hạn quá sớm:** bản sao tới sau khi mục ghi bị xóa có thể được coi là mới.
- **Ticket có thể được chấp nhận ở nhiều vùng:** nếu các vùng không chia sẻ trạng thái hoặc không có quy tắc phân vùng ticket, cùng early data có thể được chấp nhận nhiều lần.
- **Khả năng sẵn sàng của kho trạng thái:** nếu hệ thống không thể truy cập kho chống phát lại, việc tiếp tục chấp nhận 0-RTT có thể làm mất bảo đảm dự kiến.

Ticket có thời hạn ngắn làm giảm cửa sổ sử dụng nhưng không tự biến ticket thành dùng một lần. Mã hóa ticket bằng khóa bí mật của server cũng không tự ngăn phát lại; một ticket hợp lệ vẫn có thể được gửi lại cho đến khi hết hạn hoặc bị chính sách từ chối.

Vì vậy, server cần chọn chính sách phù hợp với kiến trúc thực tế. Nếu không thể duy trì trạng thái chống phát lại nhất quán trên mọi nút có thể nhận cùng ticket, lựa chọn an toàn là từ chối early data trong phạm vi không bảo đảm được, rồi tiếp tục kết nối bằng dữ liệu 1-RTT.

## 4. Trách nhiệm của tầng ứng dụng

Ứng dụng biết một yêu cầu có tạo ra tác động hay không, dữ liệu nào cần duy nhất và điều kiện nghiệp vụ nào phải đúng. TLS không hiểu các ý nghĩa như “thu tiền”, “tạo đơn”, “xóa tài khoản” hoặc “đổi quyền”. Do đó, ứng dụng phải phân loại thao tác và quyết định có cho phép xử lý trong early data hay không.

Một cách phân loại hữu ích:

| Nhóm thao tác | Ví dụ | Cách xử lý với 0-RTT |
| --- | --- | --- |
| Đọc không gây tác động nghiệp vụ | Đọc thông tin công khai, lấy cấu hình không nhạy cảm | Có thể phù hợp nếu thực sự không tạo tác động và không làm lộ dữ liệu vượt quyền |
| Đọc có tác động hoặc phụ thuộc trạng thái mới | Truy vấn làm tiêu thụ hạn mức, đánh dấu đã xem, lấy mã dùng một lần | Cần đánh giá kỹ; thường không nên coi là thao tác đọc thuần túy |
| Ghi có thể lặp lại an toàn | Cập nhật một giá trị theo phép gán xác định, có kiểm soát phiên bản | Chỉ cho phép nếu tính idempotent được bảo đảm ở tầng nghiệp vụ |
| Ghi không idempotent | Tạo đơn, trừ tiền, chuyển khoản, cộng điểm, gửi thông báo | Không xử lý trong early data nếu không có chống trùng lặp nghiệp vụ mạnh |
| Thao tác nhạy cảm hoặc không thể đảo ngược | Đổi mật khẩu, thay quyền quản trị, xóa dữ liệu, phát hành hoặc thu hồi thông tin xác thực | Yêu cầu dữ liệu 1-RTT và kiểm tra bổ sung theo chính sách |

Không nên chỉ dựa vào tên HTTP method để kết luận yêu cầu an toàn. Theo ngữ nghĩa HTTP, `GET` và `HEAD` được thiết kế là phương thức an toàn, nhưng một ứng dụng có thể triển khai sai và gây tác động phụ khi xử lý chúng. Ngược lại, một yêu cầu `POST` có thể được thiết kế idempotent nếu ứng dụng thực thi cơ chế chống trùng lặp đúng cách. Phải đánh giá hành vi thực tế và hợp đồng nghiệp vụ.

## 5. Idempotency: cùng một yêu cầu không tạo tác động lặp lại

Một thao tác idempotent là thao tác mà việc thực hiện lặp lại với cùng đầu vào và cùng ngữ cảnh không làm thay đổi kết quả cuối nhiều lần so với thực hiện một lần. Đây là thuộc tính quan trọng khi client retry hoặc dữ liệu có thể bị phát lại.

Ví dụ:

- Đặt trạng thái tài nguyên thành `disabled` có thể idempotent nếu mọi lần gọi đều đặt cùng trạng thái và không kích hoạt tác động phụ lặp lại.
- Tạo một giao dịch mới thường không idempotent vì mỗi lần gọi có thể tạo một giao dịch riêng.
- Cộng thêm 100 điểm vào tài khoản không idempotent vì gọi hai lần sẽ cộng 200 điểm.
- Ghi đè một hồ sơ bằng cùng một phiên bản có thể idempotent về trạng thái, nhưng thông báo, sự kiện hoặc tác vụ phụ phát sinh cần được chống trùng lặp riêng.

Idempotency cần được định nghĩa ở cấp nghiệp vụ. Một API có thể trả cùng dữ liệu nhưng vẫn gửi hai email, tạo hai tác vụ nền hoặc ghi hai sự kiện thanh toán. Khi đó, nhìn từ trạng thái phản hồi chưa đủ để kết luận thao tác an toàn khi phát lại.

## 6. Idempotency key và xử lý yêu cầu trùng lặp

Với thao tác có tác động, ứng dụng có thể yêu cầu client gửi một **idempotency key** hoặc mã yêu cầu duy nhất. Server dùng mã này để nhận diện các lần gửi cùng một thao tác. Cơ chế cần được thiết kế sao cho kiểm tra và ghi nhận mã diễn ra nguyên tử, kể cả khi nhiều server xử lý đồng thời.

Một quy trình khái quát:

1. Client tạo mã yêu cầu có độ ngẫu nhiên và tính duy nhất phù hợp, rồi gửi cùng nội dung thao tác.
2. Server xác thực yêu cầu và xác định principal, hành động, tài nguyên cùng mã yêu cầu.
3. Server tạo khóa chống trùng lặp theo phạm vi thích hợp, ví dụ principal + endpoint/hành động + idempotency key.
4. Trong một giao dịch nguyên tử, server kiểm tra mã đã được xử lý chưa và ghi nhận trạng thái xử lý trước khi tạo tác động không thể đảo ngược.
5. Nếu mã chưa tồn tại, server thực hiện thao tác và lưu kết quả.
6. Nếu cùng mã và cùng nội dung được gửi lại, server trả kết quả đã lưu hoặc trạng thái đang xử lý, không thực hiện tác động lần nữa.
7. Nếu cùng mã được dùng với nội dung khác, server từ chối vì xung đột.

Ví dụ, dịch vụ thanh toán nhận yêu cầu tạo giao dịch với mã `request-unique-...`. Nếu cùng yêu cầu đến hai nút cùng lúc, kho dữ liệu phải bảo đảm chỉ một nút có thể giành quyền xử lý mã đó. Một kiểm tra kiểu “đọc trước, rồi ghi sau” không đủ nếu hai nút có thể cùng đọc thấy mã chưa tồn tại. Cần ràng buộc duy nhất, giao dịch hoặc cơ chế phối hợp tương đương.

Idempotency key không phải bí mật xác thực và không thay thế xác thực, phân quyền hoặc kiểm tra nội dung. Cần gắn mã với principal và nội dung yêu cầu để một người khác không thể dùng lại mã của chủ thể khác hoặc thay đổi nội dung dưới cùng một mã.

## 7. Nonce, timestamp và cửa sổ chống phát lại

Một số giao thức ứng dụng dùng nonce (giá trị chỉ dùng một lần) hoặc timestamp để kiểm tra tính mới của yêu cầu.

- **Nonce:** server hoặc hệ thống cấp phát tạo một giá trị khó đoán và duy nhất; khi nhận yêu cầu, server kiểm tra nonce chưa được sử dụng rồi đánh dấu đã dùng.
- **Timestamp:** yêu cầu mang thời điểm tạo; server chỉ chấp nhận trong một cửa sổ thời gian giới hạn.
- **Nonce kết hợp timestamp:** giúp giới hạn thời gian và phát hiện việc dùng lại một mã trong cửa sổ đó.

Timestamp đơn lẻ không bảo đảm chống phát lại. Một yêu cầu có timestamp còn mới vẫn có thể được gửi nhiều lần trong cửa sổ chấp nhận. Nonce chỉ hiệu quả nếu trạng thái đã sử dụng được lưu và kiểm tra nguyên tử trên toàn bộ phạm vi server có thể nhận yêu cầu.

Với early data, client gửi yêu cầu trước khi nhận phản hồi mới từ server trong kết nối hiện tại. Vì vậy, không thể giả định client luôn lấy được một challenge mới ngay trước yêu cầu 0-RTT. Nếu sử dụng nonce, cần có quy trình cấp trước, gắn nonce với đúng principal và thao tác, cùng kho chống phát lại đủ nhất quán. Với thao tác nhạy cảm, yêu cầu một challenge mới sau bắt tay và gửi dữ liệu ở 1-RTT thường dễ kiểm soát hơn.

## 8. Gắn 0-RTT với xác thực bằng chứng chỉ và danh tính phiên

Trong TLS có xác thực bằng chứng chỉ, chứng chỉ được dùng để xác minh danh tính peer trong một quá trình bắt tay theo cấu hình. Nhưng kết nối tiếp tục bằng PSK có thể không trao đổi lại toàn bộ chứng chỉ như một kết nối bắt tay đầy đủ. Vì vậy, server thường cần gắn session ticket hoặc trạng thái phiên với danh tính đã được xác thực trước đó.

Khi cho phép early data, cần xem xét:

- Ticket được cấp sau phiên xác thực nào và principal nào đã được gắn với phiên đó?
- Danh tính và quyền của principal còn hiệu lực không, hay người dùng/thiết bị đã bị khóa, thu hồi hoặc thay đổi vai trò?
- Ticket có thời hạn phù hợp và có thể bị vô hiệu hóa khi có sự cố không?
- Các server trong cụm có cùng hiểu ticket thuộc principal nào và chính sách nào áp dụng không?
- Chính sách có yêu cầu xác minh lại chứng chỉ hoặc trạng thái thu hồi trước thao tác nhạy cảm không?

Không nên coi việc PSK hợp lệ là bằng chứng rằng mọi quyền cũ vẫn còn hiệu lực. Danh tính được xác thực trong phiên trước có thể đã thay đổi; quyền truy cập cần được đánh giá theo chính sách hiện hành. Với thao tác nhạy cảm, có thể yêu cầu xác thực mới hoặc dữ liệu 1-RTT cùng kiểm tra quyền cập nhật.

## 9. Khi nào nên từ chối early data?

Server có thể từ chối early data và tiếp tục bắt tay để client gửi lại dữ liệu sau khi kết nối đã hoàn tất. Đây thường là lựa chọn phù hợp nếu:

- Ứng dụng không thể chứng minh thao tác an toàn khi bị phát lại.
- Server không có kho trạng thái chống phát lại đáng tin cậy hoặc kho đó tạm thời không khả dụng.
- Ticket hoặc ngữ cảnh xác thực không còn đáp ứng chính sách.
- Yêu cầu thay đổi trạng thái, tạo giao dịch hoặc thực hiện hành động không thể đảo ngược.
- Thao tác cần challenge mới, trạng thái mới hoặc quyền vừa được xác minh.
- Hệ thống đang trong quá trình xử lý sự cố hoặc thay đổi chính sách bảo mật.

Với HTTP, phản hồi `425 Too Early` được định nghĩa để server báo rằng yêu cầu có thể bị phát lại và chưa nên xử lý trong early data. Client có thể thử lại yêu cầu sau khi hoàn tất bắt tay, theo hành vi được giao thức quy định. Ứng dụng vẫn cần idempotency vì retry có thể xảy ra sau timeout hoặc khi kết quả xử lý trước đó chưa được client nhận.

## 10. Thiết kế triển khai phân tán

Một hệ thống nhiều nút cần bảo đảm quyết định chống phát lại không chỉ đúng trên một máy. Các lựa chọn thường gặp gồm:

### Kho chống phát lại dùng chung

Các nút kiểm tra và ghi nhận ticket hoặc request ID trong một kho trạng thái dùng chung. Thao tác “chưa dùng” và “đánh dấu đã dùng” phải nguyên tử. Cần đánh giá độ trễ, tính sẵn sàng, phân vùng mạng và khả năng nhất quán của kho.

### Phân vùng ticket theo cụm hoặc vùng

Ticket được giới hạn vào một cụm hoặc vùng xử lý cụ thể để tránh cùng ticket được chấp nhận ở nhiều nơi độc lập. Điều này cần định tuyến nhất quán và phương án khi vùng đó mất khả năng phục vụ. Không được để failover sang vùng khác vô tình mở lại cửa sổ phát lại.

### Chấp nhận early data có điều kiện

Chỉ một số endpoint hoặc thao tác được phép xử lý early data. Những yêu cầu còn lại bị từ chối early data và chờ 1-RTT. Cách này giới hạn phạm vi rủi ro và giúp chính sách dễ kiểm tra hơn.

### Từ chối early data khi trạng thái không chắc chắn

Nếu kho chống phát lại, dịch vụ xác minh ticket hoặc hệ thống ánh xạ principal không khả dụng, server nên từ chối 0-RTT theo chính sách. Không nên âm thầm bỏ qua kiểm tra chống phát lại chỉ để duy trì độ trễ thấp.

## 11. Ví dụ: yêu cầu tạo đơn hàng

Giả sử một cửa hàng trực tuyến nhận yêu cầu tạo đơn. Client gửi yêu cầu trong early data để giảm thời gian phản hồi. Nếu server xử lý lệnh tạo đơn ngay khi nhận, một bản sao được phát lại có thể tạo thêm đơn thứ hai.

Thiết kế an toàn hơn có thể gồm:

1. Endpoint tạo đơn không xử lý trong 0-RTT nếu chưa có cơ chế idempotency đủ mạnh.
2. Client tạo idempotency key duy nhất cho ý định tạo đơn và gửi key cùng dữ liệu đơn.
3. Server gắn key với principal đã xác thực và dấu băm nội dung đơn.
4. Server dùng giao dịch nguyên tử hoặc ràng buộc duy nhất để chỉ một yêu cầu có thể tạo đơn.
5. Các lần gửi lại với cùng key và cùng nội dung nhận lại kết quả đã lưu.
6. Cùng key nhưng nội dung khác bị từ chối.
7. Bản ghi chống trùng lặp được giữ ít nhất trong khoảng thời gian yêu cầu có thể bị phát lại hoặc retry, cộng thời gian dự phòng theo chính sách.

Nếu hệ thống không thể duy trì bản ghi chống trùng lặp bền vững trên các vùng, endpoint nên từ chối early data và xử lý sau khi bắt tay hoàn tất. Không nên đánh đổi tính đúng đắn của giao dịch chỉ để tiết kiệm một vòng trao đổi mạng.

## 12. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách kiểm soát |
| --- | --- | --- |
| Cho rằng dữ liệu đã mã hóa thì không thể phát lại | Yêu cầu hợp lệ về mật mã có thể được gửi lại và xử lý nhiều lần | Áp dụng chống phát lại ở TLS và idempotency ở ứng dụng |
| Cho phép mọi endpoint nhận 0-RTT | Thao tác ghi hoặc nhạy cảm có thể bị lặp | Phân loại endpoint và từ chối early data cho thao tác không an toàn |
| Chỉ dùng timestamp | Cùng yêu cầu có thể được phát lại trong cửa sổ thời gian | Dùng nonce có trạng thái hoặc idempotency key; kiểm tra nguyên tử |
| Kho chống phát lại chỉ cục bộ | Bản sao gửi tới nút khác có thể được chấp nhận | Chia sẻ trạng thái, phân vùng ticket rõ ràng hoặc tắt 0-RTT ở phạm vi không bảo đảm |
| Kiểm tra rồi ghi ID bằng hai thao tác rời rạc | Hai yêu cầu đồng thời cùng vượt qua kiểm tra | Dùng giao dịch, ràng buộc duy nhất hoặc thao tác nguyên tử |
| Xóa idempotency record quá sớm | Retry hoặc replay muộn có thể tạo tác động lần nữa | Đặt thời gian lưu theo cửa sổ replay và retry thực tế |
| Coi PSK ticket là danh tính và quyền vĩnh viễn | Phiên cũ có thể tiếp tục dùng quyền đã bị thu hồi | Gắn ticket với principal, thời hạn và chính sách vô hiệu hóa; đánh giá quyền hiện hành |
| Không xử lý trường hợp early data bị từ chối | Client có thể mất yêu cầu hoặc gửi lại không đúng cách | Xác định rõ hành vi retry sau bắt tay và kiểm thử duplicate |
| Dùng rollback hoặc retry mà không có mã yêu cầu ổn định | Một thao tác có thể được thực hiện nhiều lần | Duy trì cùng idempotency key cho cùng một ý định nghiệp vụ |

## 13. Trường hợp kiểm thử nên có

| Trường hợp | Kết quả cần xác nhận |
| --- | --- |
| Early data chỉ chứa thao tác đọc thực sự an toàn | Được xử lý theo chính sách 0-RTT và quyền truy cập |
| Cùng ClientHello/early data được gửi lại tới cùng nút | Bản sao bị phát hiện hoặc không tạo tác động nghiệp vụ lặp |
| Cùng early data tới hai nút khác nhau | Trạng thái chống phát lại dùng chung hoặc chính sách phân vùng ngăn chấp nhận hai lần |
| Hai bản sao đến đồng thời | Chỉ một yêu cầu giành được quyền thực hiện tác động |
| Kho chống phát lại không khả dụng | Early data bị từ chối theo chính sách; không bỏ qua kiểm tra |
| Ticket hết hạn hoặc không đúng phạm vi | Không chấp nhận early data dựa trên ticket đó |
| Client retry sau khi early data bị từ chối | Yêu cầu được xử lý sau bắt tay mà không tạo tác động trùng |
| Server đã xử lý nhưng phản hồi bị mất, client gửi lại | Idempotency key trả kết quả cũ hoặc trạng thái xử lý, không thực hiện lần hai |
| Cùng idempotency key nhưng payload khác | Từ chối xung đột |
| Principal bị khóa hoặc quyền bị thu hồi sau khi ticket được cấp | Chính sách hiện hành ngăn thao tác không còn được phép |
| Ticket được dùng tại vùng khác | Kiểm tra phạm vi ticket và chống phát lại liên vùng |
| Thao tác thanh toán hoặc xóa dữ liệu gửi trong 0-RTT | Bị từ chối early data hoặc được bảo vệ bằng cơ chế chống trùng lặp nghiệp vụ đã kiểm chứng |

Kiểm thử cần chạy cả tình huống tuần tự và đồng thời, trên một nút và nhiều nút. Không chỉ kiểm tra mã phản hồi; phải xác nhận trạng thái nghiệp vụ cuối cùng, số giao dịch được tạo, số lần tác động phụ và bản ghi idempotency.

## 14. Giám sát vận hành

Để phát hiện cấu hình sai và hành vi bất thường, nên theo dõi:

- Số lượng early data được chấp nhận và bị từ chối theo endpoint hoặc nhóm dịch vụ.
- Số lần phát hiện ticket hoặc ClientHello có dấu hiệu phát lại.
- Tỷ lệ yêu cầu trùng lặp bị chặn bởi idempotency key.
- Số lần kho chống phát lại không khả dụng hoặc cập nhật chậm.
- Các yêu cầu 0-RTT bị từ chối do cần 1-RTT hoặc xác thực mới.
- Số thao tác nghiệp vụ trùng lặp được phát hiện sau xử lý.
- Tuổi ticket, phạm vi vùng và thời gian lưu bản ghi chống trùng lặp.

Log cần hỗ trợ điều tra nhưng không nên ghi PSK, khóa bí mật, ticket nguyên vẹn hoặc dữ liệu xác thực nhạy cảm. Có thể ghi định danh sự kiện đã được làm mờ, endpoint, quyết định chấp nhận/từ chối và lý do theo chính sách.

## 15. Danh sách kiểm tra trước khi bật 0-RTT

- [ ] Đã xác định endpoint và thao tác nào được phép xử lý early data.
- [ ] Đã loại bỏ hoặc từ chối early data cho thao tác không idempotent và thao tác nhạy cảm nếu chưa có bảo vệ nghiệp vụ phù hợp.
- [ ] Đã đánh giá cơ chế chống phát lại ở tất cả server và vùng có thể nhận cùng ticket.
- [ ] Trạng thái ticket hoặc request ID được kiểm tra và ghi nhận nguyên tử.
- [ ] Đã quy định hành vi khi kho chống phát lại không khả dụng.
- [ ] Ticket được giới hạn về thời gian, phạm vi và danh tính phiên theo chính sách.
- [ ] Ứng dụng có idempotency key hoặc cơ chế tương đương cho thao tác cần chống trùng lặp.
- [ ] Idempotency record được lưu đủ lâu và ràng buộc với principal cùng nội dung yêu cầu.
- [ ] Đã kiểm thử replay cùng nút, khác nút, liên vùng và yêu cầu đồng thời.
- [ ] Đã kiểm thử client retry khi early data bị từ chối hoặc phản hồi bị mất.
- [ ] Đã đánh giá cách ticket tiếp tục gắn với danh tính chứng chỉ và quyền hiện hành.
- [ ] Có giám sát, cảnh báo và phương án tắt 0-RTT nhanh khi phát hiện rủi ro.

## Ghi nhớ

- TLS 1.3 0-RTT gửi early data trước khi bắt tay hoàn tất để giảm độ trễ, nhưng dữ liệu này có thể bị phát lại.
- Mã hóa và xác thực toàn vẹn không tự ngăn một thông điệp hợp lệ bị gửi lại.
- Chống phát lại ở TLS cần được triển khai nhất quán trên mọi nút; ticket có thời hạn không đồng nghĩa ticket dùng một lần.
- Ứng dụng phải phân loại thao tác, chỉ cho phép early data khi ngữ nghĩa và cơ chế chống trùng lặp đáp ứng yêu cầu.
- Idempotency key, nonce và lưu trạng thái nguyên tử giúp ngăn tác động nghiệp vụ lặp; timestamp đơn lẻ không đủ.
- PSK resumption cần được gắn với danh tính và quyền hiện hành; phiên xác thực cũ không cấp quyền vĩnh viễn.
- Khi không thể bảo đảm chống phát lại hoặc thao tác quá nhạy cảm, từ chối early data và xử lý sau bắt tay là lựa chọn phù hợp.
