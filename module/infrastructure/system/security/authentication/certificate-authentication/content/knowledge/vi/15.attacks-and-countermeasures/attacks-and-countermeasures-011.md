# Phát lại thông điệp ngoài TLS khi thiếu thử thách và ràng buộc giao dịch

TLS bảo vệ dữ liệu trên một kết nối bằng mã hóa, xác thực tính toàn vẹn và cơ chế phát hiện bản ghi bị lặp hoặc sai thứ tự trong phiên. Tuy nhiên, một thông điệp ứng dụng có thể được gửi lại qua kết nối TLS mới, được chuyển tiếp qua hàng đợi, được xử lý lại sau timeout hoặc được xác minh ở một hệ thống khác không còn giữ ngữ cảnh của phiên TLS ban đầu. Nếu ứng dụng chỉ kiểm tra chữ ký hoặc chứng chỉ mà không kiểm tra tính mới và ngữ cảnh của thông điệp, một bằng chứng hợp lệ trước đó có thể bị phát lại để yêu cầu thao tác lần nữa.

**Chứng minh quyền kiểm soát khóa không tự chứng minh thông điệp là mới, giao dịch vẫn còn hiệu lực hoặc chủ thể muốn thực hiện thao tác lần thứ hai.** Để chống phát lại ngoài ranh giới TLS, hệ thống cần thử thách dùng một lần, dữ liệu freshness, ràng buộc thông điệp với đúng giao dịch và cơ chế chống xử lý trùng ở nơi thực thi.

Bài học này trình bày phạm vi bảo vệ của TLS, các kiểu phát lại ở tầng ứng dụng, cách thiết kế challenge-response, nonce, timestamp và transaction binding, cách phối hợp với chữ ký số và chứng chỉ, cùng các vấn đề phân tán, retry và kiểm thử. Nội dung thuộc phạm vi security chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Phát lại thông điệp là gì?

Phát lại (replay) xảy ra khi một bên gửi lại một thông điệp hoặc bằng chứng xác thực đã được tạo trước đó, với mục đích khiến hệ thống nhận và xử lý nó như một yêu cầu mới. Kẻ tấn công không nhất thiết phải giải mã hoặc sửa nội dung. Nếu thông điệp cũ vẫn hợp lệ về chữ ký, token hoặc cấu trúc, hệ thống thiếu kiểm tra freshness có thể chấp nhận lại.

Ví dụ:

- Một request ký số yêu cầu chuyển một khoản giá trị được gửi lại sau khi giao dịch đầu tiên đã thành công.
- Một thông điệp xác thực được ghi lại rồi gửi lại qua một kết nối TLS khác.
- Một callback hoặc message trong hàng đợi được gửi lại nhiều lần vì bên gửi không nhận được phản hồi.
- Một chữ ký hợp lệ của giao dịch A bị đưa vào endpoint xử lý giao dịch B do thông điệp không ràng buộc audience hoặc transaction ID.
- Một challenge đã được trả lời thành công được gửi lại sau khi hệ thống không đánh dấu challenge là đã sử dụng.
- Một request đã được gateway xác thực được chuyển tiếp lần nữa đến backend do retry hoặc cấu hình proxy.

Phát lại có thể là hành vi độc hại hoặc là hệ quả vận hành vô tình. Trong cả hai trường hợp, hệ thống cần phân biệt một yêu cầu mới với một lần gửi lại cùng bằng chứng.

### Mục tiêu của biện pháp chống replay

Một thiết kế chống replay cần bảo đảm:

1. Thông điệp gắn với đúng chủ thể hoặc khóa đã được xác minh.
2. Thông điệp gắn với đúng dịch vụ, endpoint và mục đích.
3. Thông điệp gắn với đúng giao dịch hoặc thao tác được chấp thuận.
4. Bằng chứng có tính mới trong một cửa sổ thời gian xác định.
5. Thử thách hoặc mã định danh dùng một lần không thể được chấp nhận lần thứ hai.
6. Việc kiểm tra và tiêu thụ bằng chứng được thực hiện nhất quán trước khi thao tác nhạy cảm xảy ra.

Chỉ thêm một timestamp hoặc nonce vào payload chưa đủ nếu hệ thống không xác minh và lưu trạng thái sử dụng của chúng.

## 2. TLS bảo vệ gì và không bảo vệ gì?

TLS cung cấp một kênh truyền được bảo vệ giữa hai đầu TLS. Với TLS hiện đại, các bản ghi được xác thực mật mã, có cơ chế quản lý sequence và trạng thái phiên để phát hiện việc sửa đổi, lặp hoặc sắp xếp sai bản ghi trong kết nối.

Phạm vi này khác với việc ứng dụng nhận một thông điệp hợp lệ lần nữa qua một kết nối khác.

| Tình huống | TLS thường bảo vệ được? | Ứng dụng vẫn cần kiểm soát? |
|---|---|---|
| Sửa dữ liệu bản ghi trong kết nối | Có, qua xác thực toàn vẹn | Vẫn cần xác thực ý nghĩa nghiệp vụ |
| Phát lại bản ghi TLS cũ vào cùng phiên | Cơ chế record sequence và xác thực phát hiện | Không nên tự xây cơ chế sửa sequence của TLS |
| Gửi lại cùng request qua kết nối TLS mới | Không tự biết request đã được xử lý trước đó | Có, cần chống replay và xử lý idempotency |
| Chuyển thông điệp đã ký qua hàng đợi | TLS chỉ bảo vệ từng chặng truyền | Có, cần freshness và transaction binding end-to-end |
| Proxy kết thúc TLS rồi tạo kết nối mới | Mỗi chặng có bảo vệ riêng | Có, cần giữ danh tính, ngữ cảnh và chống xử lý trùng |
| Lưu request rồi gửi lại sau nhiều phút | Kênh TLS cũ không còn là ngữ cảnh của request mới | Có, cần kiểm tra thời hạn và trạng thái giao dịch |
| TLS 1.3 early data (0-RTT) | Có bảo vệ mật mã nhưng có rủi ro replay đặc thù | Có, cần hạn chế thao tác hoặc dùng cơ chế chống replay phù hợp |

TLS không phải một kho trạng thái nghiệp vụ. Nó không biết một giao dịch đã được ghi sổ, một lệnh đã được thực hiện hay một callback đã được xử lý. Ứng dụng phải giữ trạng thái cần thiết để đưa ra quyết định đó.

### TLS 1.3 early data

TLS 1.3 có thể cho phép client gửi early data trong quá trình resumption trước khi handshake hoàn tất theo cách thông thường. Early data có đặc tính replay khác với dữ liệu gửi sau khi handshake hoàn tất; cùng dữ liệu có thể được phát lại trong một số điều kiện nếu server hoặc hạ tầng không có biện pháp chống replay phù hợp.

Không nên giả định mọi server, load balancer hoặc nhiều node dùng chung có một kho chống replay toàn cục. Với thao tác có tác động như chuyển tiền, thay đổi quyền, tạo tài khoản hoặc ghi dữ liệu không idempotent, cách an toàn thường là không cho phép xử lý bằng early data, hoặc chỉ cho phép những request được thiết kế chịu replay và có cơ chế kiểm soát riêng.

## 3. Vì sao chữ ký số và chứng chỉ không tự chống replay?

Chữ ký số cho phép bên xác minh kiểm tra rằng dữ liệu được ký bằng khóa riêng tương ứng và nội dung không bị thay đổi sau khi ký. Chứng chỉ liên kết khóa công khai với danh tính hoặc thuộc tính theo chính sách CA.

Nếu cùng một thông điệp được gửi lại nguyên vẹn, chữ ký trên thông điệp đó vẫn có thể hợp lệ. Chứng chỉ cũng có thể vẫn còn hạn và chưa bị thu hồi. Vì vậy:

- Chữ ký hợp lệ không chứng minh thông điệp vừa được tạo.
- Chứng chỉ hợp lệ không chứng minh chủ thể đang yêu cầu thao tác mới.
- Bằng chứng kiểm soát khóa không chứng minh chủ thể muốn lặp lại giao dịch.
- TLS handshake mới không tự làm cho một payload cũ trở thành mới.
- Timestamp trong payload không có tác dụng nếu không được kiểm tra theo cửa sổ thời gian và chính sách.

Ví dụ, một chủ thể ký thông điệp “chấp thuận giao dịch T-104”. Hệ thống xác minh chữ ký thành công và thực hiện giao dịch. Nếu cùng thông điệp được gửi lại nhưng hệ thống không lưu transaction ID đã xử lý, nó có thể thực hiện lần nữa.

Do đó, chữ ký phải bao phủ các trường cần thiết để xác định chính xác thông điệp, còn hệ thống phải kiểm tra tính mới và trạng thái giao dịch.

## 4. Challenge-response và thử thách dùng một lần

Challenge-response là cách yêu cầu bên chứng minh tạo bằng chứng gắn với một giá trị mới do bên xác minh cấp. Giá trị thử thách (challenge) thường là một nonce ngẫu nhiên, không dễ đoán và chỉ có thể được sử dụng trong một phạm vi cùng thời hạn nhất định.

Luồng tổng quát:

~~~mermaid
sequenceDiagram
    participant V as Bên xác minh
    participant P as Chủ thể / client

    V->>P: Cấp challenge ngẫu nhiên và transaction context
    P->>P: Tạo proof gắn challenge với giao dịch
    P->>V: Gửi proof và credential reference
    V->>V: Xác minh chữ ký hoặc proof
    V->>V: Kiểm tra challenge, thời hạn và transaction binding
    V->>V: Tiêu thụ challenge theo thao tác nguyên tử
    V->>V: Thực thi hoặc từ chối giao dịch
~~~

Các bước quan trọng:

1. Bên xác minh tạo challenge bằng nguồn ngẫu nhiên an toàn.
2. Challenge được gắn với principal, mục đích, endpoint hoặc giao dịch cụ thể.
3. Bên chứng minh tạo chữ ký hoặc proof bao phủ challenge và ngữ cảnh đã được quy định.
4. Bên xác minh kiểm tra chữ ký, chứng chỉ, challenge, thời hạn và mọi trường ràng buộc.
5. Bên xác minh đánh dấu challenge đã sử dụng một cách nguyên tử.
6. Chỉ sau khi các kiểm tra thành công, hệ thống mới thực hiện thao tác.

Nếu cùng proof được gửi lại, challenge đã tiêu thụ phải khiến lần gửi sau bị từ chối hoặc được xử lý theo chính sách idempotency đã định nghĩa.

### Yêu cầu đối với challenge

Challenge nên:

- Được tạo bằng bộ sinh số ngẫu nhiên mật mã phù hợp.
- Có độ dài và entropy đủ để không thể đoán thực tế.
- Có định danh duy nhất trong phạm vi hệ thống.
- Gắn với principal hoặc phiên xác thực cần thiết.
- Gắn với action, audience và transaction context.
- Có thời hạn ngắn, phù hợp với quy trình.
- Chỉ được tiêu thụ một lần, trừ khi giao thức định nghĩa khác.
- Không được chấp nhận lại sau khi hết hạn hoặc bị hủy.

Challenge không phải bí mật dài hạn. Tuy vậy, nó cần được bảo vệ khỏi sửa đổi, thay thế và sử dụng sai ngữ cảnh.

## 5. Nonce, timestamp và sequence number

Ba cơ chế thường được dùng để kiểm soát tính mới nhưng giải quyết các vấn đề khác nhau.

| Cơ chế | Chức năng | Giới hạn |
|---|---|---|
| Nonce | Giá trị duy nhất hoặc ngẫu nhiên để phân biệt một lần yêu cầu | Cần lưu trạng thái đã sử dụng hoặc cơ chế xác minh duy nhất |
| Timestamp | Giới hạn tuổi của thông điệp | Không ngăn được gửi lại nhiều lần trong cửa sổ hợp lệ |
| Sequence number | Phát hiện thiếu, lặp hoặc sai thứ tự trong một luồng có trạng thái | Cần quản lý đồng bộ và trạng thái theo chủ thể/luồng |

### Nonce

Nonce (number used once) cần được kiểm tra để bảo đảm chưa từng được tiêu thụ trong phạm vi áp dụng. Nếu hệ thống chỉ xác minh nonce có định dạng đúng mà không lưu hoặc kiểm tra tính duy nhất, cùng nonce có thể được phát lại.

Nonce có thể do server cấp trước hoặc do client tạo. Với challenge-response, server cấp nonce giúp kiểm soát mục đích và thời hạn. Với request tự chứa, client có thể tạo nonce nhưng server vẫn phải kiểm tra uniqueness và gắn nó với principal, audience và request.

### Timestamp

Timestamp giúp loại bỏ thông điệp quá cũ hoặc nằm quá xa trong tương lai. Nó cần có quy tắc về:
- Múi giờ và cách biểu diễn thống nhất.
- Sai lệch đồng hồ tối đa.
- Cửa sổ chấp nhận.
- Nguồn thời gian và giám sát clock drift.
- Hành vi khi timestamp thiếu hoặc sai định dạng.

Timestamp đơn lẻ không ngăn replay trong cửa sổ chấp nhận. Kẻ tấn công có thể gửi cùng thông điệp nhiều lần trong vài giây nếu hệ thống không lưu trạng thái nonce hoặc transaction.

### Sequence number

Sequence number phù hợp với giao thức có luồng thông điệp được đánh số. Bên nhận lưu số tiếp theo mong đợi hoặc trạng thái cao nhất đã chấp nhận. Nó phải được gắn với đúng principal và luồng; nếu dùng chung hoặc có thể reset không kiểm soát, kẻ tấn công có thể khai thác việc đồng bộ sai.

Không nên tự tạo sequence number thay thế cơ chế record protection của TLS. Sequence ở đây là trạng thái nghiệp vụ hoặc giao thức ứng dụng.

## 6. Ràng buộc thông điệp với giao dịch (transaction binding)

Transaction binding bảo đảm bằng chứng được tạo cho đúng giao dịch mà hệ thống sẽ thực hiện. Một chữ ký hoặc challenge chỉ bao phủ một nonce chung có thể chưa đủ nếu nó không ràng buộc nội dung nghiệp vụ.

Với một thao tác tài chính, dữ liệu cần được ràng buộc có thể gồm:

- Transaction ID duy nhất.
- Tài khoản hoặc nguồn thực hiện.
- Người nhận hoặc đích đến.
- Số tiền và đơn vị tiền tệ.
- Loại thao tác.
- Thời điểm hoặc thời hạn.
- Audience hoặc dịch vụ đích.
- Nonce/challenge.
- Phiên bản dữ liệu hoặc digest của payload.

Với thao tác không phải tài chính, có thể cần ràng buộc resource ID, action, nội dung thay đổi, tenant, phiên bản đối tượng hoặc phạm vi được phê duyệt.

Ví dụ:

~~~text
transaction_id: TX-2048
principal: partner-a/approval-agent
action: approve
resource: invoice/INV-901
amount: 125000
currency: VND
audience: approval.example
challenge: 8f...c2
expires_at: 2026-12-12T05:10:00Z
~~~

Đây là cấu trúc minh họa. Thông điệp thực tế cần dùng một định dạng được đặc tả rõ và biểu diễn dữ liệu nhất quán.

### Tại sao binding quan trọng?

Nếu chữ ký chỉ bao phủ “approve” mà không bao phủ transaction ID hoặc resource, một proof được tạo cho hóa đơn A có thể bị đưa sang endpoint xử lý hóa đơn B. Nếu chữ ký chỉ bao phủ số tiền mà không bao phủ người nhận, một thông điệp có thể bị chuyển sang người nhận khác.

Bên xác minh phải tái tạo hoặc kiểm tra đúng tập trường đã được ký. Không được tin các trường quan trọng được gửi ngoài chữ ký hoặc được backend tự ghép sau khi proof đã được xác minh.

## 7. Ràng buộc với audience, endpoint và mục đích

Một thông điệp hợp lệ cho một dịch vụ không nên được tái sử dụng ở dịch vụ khác. Audience binding giới hạn nơi thông điệp có thể được chấp nhận.

Thông điệp hoặc proof có thể cần bao gồm:
- Audience/service ID.
- Operation hoặc API action.
- Endpoint hoặc resource scope theo profile.
- Protocol/context identifier.
- Issuer và subject/principal.
- Transaction ID và challenge.

Ví dụ, proof được tạo cho dịch vụ phê duyệt không được chấp nhận tại dịch vụ thay đổi thông tin tài khoản chỉ vì cùng một khóa công khai có thể xác minh chữ ký.

### Domain separation

Khi dùng chữ ký số, dữ liệu được ký nên có dấu phân cách ngữ cảnh rõ ràng (domain separation). Nhờ vậy, một chữ ký được tạo cho một giao thức hoặc mục đích không thể bị hiểu nhầm là chữ ký cho một giao thức khác.

Có thể dùng một context string hoặc cấu trúc có version và loại thông điệp được quy định. Điều quan trọng là hai bên phải thống nhất cách mã hóa và xác minh; không tự thêm hoặc bỏ trường sau khi ký.

## 8. Ký chính xác nội dung nào?

Chữ ký chỉ bảo vệ những dữ liệu nằm trong đầu vào được ký. Nếu hệ thống ký một phần payload rồi lấy các trường còn lại từ nguồn không được bảo vệ, kẻ tấn công có thể thay đổi ngữ cảnh mà chữ ký không phát hiện.

Một cấu trúc proof có thể chứa:

- Phiên bản schema.
- Loại thông điệp.
- Principal hoặc định danh khóa.
- Audience.
- Action.
- Resource/transaction ID.
- Digest của payload nghiệp vụ.
- Challenge hoặc nonce.
- Timestamp và expiry.
- Idempotency key nếu được dùng theo thiết kế.

### Canonicalization

Nếu payload là JSON, XML hoặc một định dạng có nhiều cách biểu diễn tương đương, hai bên phải thống nhất cách tạo bytes được ký. Nếu bên ký và bên xác minh chuẩn hóa khác nhau, có thể xuất hiện lỗi xác minh hoặc trường hợp nội dung được diễn giải khác với nội dung đã ký.

Nguyên tắc:

- Dùng schema và serialization được đặc tả.
- Xác định rõ thứ tự, kiểu dữ liệu và cách biểu diễn giá trị.
- Không loại bỏ trường quan trọng khi tạo digest.
- Xử lý duplicate fields và giá trị không hợp lệ theo quy tắc từ chối rõ ràng.
- Không để một bên ký bytes nhưng bên kia thực thi một cách diễn giải khác.
- Dùng digest mật mã phù hợp với profile và thuật toán chữ ký đã được phê duyệt.

Không nên ký một chuỗi hiển thị tùy tiện rồi để backend tự suy ra giao dịch từ nhiều nguồn khác nhau.

## 9. Kiểm tra và tiêu thụ nonce một cách nguyên tử

Một lỗi phổ biến là kiểm tra nonce chưa tồn tại rồi thực hiện thao tác, sau đó mới ghi nonce vào kho. Hai request đồng thời có thể cùng kiểm tra trước khi request nào ghi trạng thái, dẫn đến cả hai đều được chấp nhận.

Quy trình cần có thao tác nguyên tử tương đương với “chỉ chèn nếu chưa tồn tại” hoặc một cơ chế compare-and-set có bảo đảm nhất quán.

~~~text
Nhận proof
   |
   v
Xác minh chữ ký và transaction binding
   |
   v
Kiểm tra nonce còn hạn
   |
   v
Thử tiêu thụ nonce nguyên tử
   |
   +-- Đã tồn tại / đã dùng --> Từ chối replay
   |
   +-- Tiêu thụ thành công
             |
             v
       Thực hiện giao dịch
~~~

Cần tránh tình huống đánh dấu nonce đã dùng sau khi thực hiện thao tác. Nếu hai request song song đến, cả hai có thể lọt qua.

### Xử lý lỗi giữa consume và commit

Nếu nonce được tiêu thụ nhưng giao dịch thất bại trước khi commit, lần thử lại hợp lệ có thể bị từ chối. Đây là vấn đề thiết kế giao dịch cần giải quyết bằng trạng thái processing, idempotency record hoặc một transaction store có thể phối hợp việc nhận request và thay đổi nghiệp vụ.

Không nên xóa nonce ngay khi thao tác lỗi một cách tự động nếu không biết lỗi xảy ra trước hay sau khi side effect đã được thực hiện. Có thể cần trạng thái:
- received
- processing
- committed
- failed-before-effect
- outcome-unknown

Các trạng thái phải có ngữ nghĩa rõ và quy trình phục hồi.

## 10. Phân biệt chống replay với idempotency

Chống replay và idempotency liên quan nhưng không giống nhau.

- **Anti-replay:** ngăn một bằng chứng hoặc thông điệp đã được chấp nhận bị dùng lại như một yêu cầu mới.
- **Idempotency:** bảo đảm nhiều lần gửi cùng một yêu cầu logic không tạo ra nhiều side effect ngoài dự kiến; hệ thống có thể trả lại kết quả đã lưu.

Ví dụ, client gửi lệnh tạo giao dịch nhưng bị timeout trước khi nhận phản hồi. Client không biết server đã commit hay chưa. Nếu server từ chối mọi retry vì nonce đã dùng mà không cung cấp kết quả trước đó, client có thể không biết trạng thái giao dịch. Idempotency key cho phép client gửi lại cùng thao tác logic và nhận kết quả đã ghi nhận, thay vì thực hiện side effect lần nữa.

| Thuộc tính | Anti-replay | Idempotency |
|---|---|---|
| Mục tiêu | Không chấp nhận lại proof đã dùng | Không tạo side effect trùng cho cùng thao tác logic |
| Dữ liệu thường dùng | Nonce, challenge, timestamp, sequence | Idempotency key, transaction ID |
| Hành vi khi gửi lại | Từ chối hoặc nhận diện replay | Trả lại trạng thái/kết quả đã lưu theo policy |
| Phạm vi | Tính mới và tính duy nhất của bằng chứng | Tính duy nhất của thao tác nghiệp vụ |
| Yêu cầu trạng thái | Theo dõi proof đã tiêu thụ | Lưu trạng thái và kết quả thao tác |

Một hệ thống có thể cần cả hai. Không nên dùng idempotency key làm bằng chứng xác thực; cũng không nên dùng nonce một lần thay cho quản lý kết quả giao dịch.

### Quy tắc cho retry

Nếu cùng transaction ID và idempotency key được gửi lại:
- Xác minh lại danh tính và quyền theo chính sách.
- Kiểm tra payload có giống request ban đầu không.
- Nếu giao dịch đã commit, trả lại kết quả đã lưu mà không lặp side effect.
- Nếu request đang xử lý, trả trạng thái đang xử lý hoặc hướng dẫn retry.
- Nếu cùng key nhưng payload khác, từ chối vì xung đột.
- Không cho phép thay đổi người nhận, số tiền hoặc resource trong retry.

## 11. Phát lại qua proxy, gateway và nhiều hop

TLS thường kết thúc tại gateway hoặc reverse proxy, sau đó gateway tạo một kết nối mới đến backend. Vì vậy, backend không thể mặc định dựa vào trạng thái TLS client ban đầu.

Các trường hợp cần xem xét:

- Gateway retry request sau timeout.
- Load balancer gửi lại request đến node khác.
- Message broker giao lại message chưa được acknowledge.
- Webhook sender gửi lại callback.
- Một request đã xác minh được lưu trong hàng đợi rồi xử lý sau.
- Backend nhận cùng assertion qua hai đường mạng khác nhau.

Nếu mỗi hop chỉ kiểm tra TLS riêng, hệ thống vẫn có thể xử lý cùng một thông điệp nghiệp vụ nhiều lần. Cần có transaction ID, nonce hoặc idempotency key end-to-end, được bảo vệ và kiểm tra tại nơi thực hiện side effect.

### Không tạo transaction mới khi retry cùng thao tác

Gateway không nên tạo một transaction ID mới mỗi khi retry một request logic đã nhận. Nếu tạo mới, backend có thể coi mỗi lần retry là một giao dịch độc lập. ID nghiệp vụ phải được giữ xuyên suốt các hop và các lần retry cho cùng một thao tác.

### Kiểm tra tại nơi có side effect

Nếu gateway tiêu thụ nonce nhưng backend mới là nơi ghi dữ liệu hoặc chuyển tiền, cần xác định rõ nơi nào là nguồn sự thật cho trạng thái giao dịch. Cơ chế anti-replay ở gateway không đủ nếu backend có thể được gọi trực tiếp hoặc nhận message lặp qua một đường khác.

Nơi thực hiện side effect phải có khả năng phát hiện transaction đã xử lý hoặc nhận một quyết định đã được xác minh từ một thành phần có thẩm quyền qua kênh được bảo vệ.

## 12. Đồng bộ chống replay trong hệ thống phân tán

Nhiều node có thể xử lý request cho cùng một principal hoặc transaction. Nếu mỗi node giữ nonce cache riêng, cùng một proof có thể được gửi đến node A rồi node B và được cả hai chấp nhận.

Ví dụ:

~~~text
Request proof P
    |
    +----> Node A: nonce chưa thấy -> chấp nhận
    |
    +----> Node B: nonce chưa thấy -> chấp nhận
~~~

Để tránh điều này, các node cần dùng một nguồn trạng thái chung hoặc cơ chế phân vùng bảo đảm request cùng phạm vi được xử lý nhất quán.

Các lựa chọn:
- Kho nonce dùng chung có thao tác insert-if-absent nguyên tử.
- Phân vùng theo principal hoặc transaction để mọi request cùng khóa đi đến một nơi có thẩm quyền.
- Transaction store có unique constraint trên challenge/transaction ID.
- Cơ chế consensus hoặc khóa phân tán nếu mô hình cần và đã đánh giá.
- Một cửa sổ chấp nhận với replay cache có đồng bộ rõ ràng.

Cần đánh giá:
- Độ trễ đồng bộ.
- Tính nhất quán khi node mất kết nối.
- Hành vi khi kho trạng thái không sẵn sàng.
- Khả năng failover và phục hồi.
- Thời gian lưu nonce và dọn dữ liệu hết hạn.
- Chống ghi đè hoặc rollback trạng thái đã tiêu thụ.

Với thao tác nhạy cảm, không nên cho phép từng node tự chấp nhận nonce khi không truy cập được nguồn trạng thái chung nếu điều đó tạo ra khả năng chấp nhận cùng proof nhiều lần.

## 13. Cửa sổ thời gian, clock skew và lưu trạng thái

Timestamp thường được kết hợp với nonce để giới hạn lượng trạng thái cần lưu. Bên xác minh chỉ chấp nhận timestamp nằm trong một cửa sổ phù hợp, rồi kiểm tra nonce chưa được sử dụng.

Ví dụ, một hệ thống có thể chấp nhận proof được tạo trong một khoảng thời gian ngắn quanh thời điểm hiện tại. Giá trị cụ thể phải dựa trên độ trễ mạng, đồng bộ thời gian, mức rủi ro và quy trình nghiệp vụ; không có cửa sổ chung cho mọi hệ thống.

### Clock skew

Nếu đồng hồ client và server lệch nhau, request hợp lệ có thể bị từ chối hoặc request cũ có thể được chấp nhận lâu hơn dự kiến. Cần:
- Đồng bộ thời gian từ nguồn đáng tin.
- Giám sát sai lệch đồng hồ.
- Đặt giới hạn skew rõ.
- Không chấp nhận timestamp quá xa trong tương lai.
- Không kéo dài cửa sổ chỉ để che lỗi đồng hồ.
- Dùng nonce hoặc challenge để chống lặp trong cửa sổ.

### Thời gian lưu nonce

Nonce cần được giữ ít nhất đủ lâu để bao phủ toàn bộ cửa sổ mà proof có thể được chấp nhận, cộng với biên an toàn cho độ trễ và đồng bộ. Nếu xóa nonce trước khi cửa sổ kết thúc, proof cũ có thể được chấp nhận lại.

Thời gian lưu cần được tính từ chính sách chấp nhận và thời hạn của proof, không chỉ từ thời điểm server nhận request.

## 14. Challenge phải gắn với đúng principal và đúng phiên giao dịch

Nếu challenge chỉ là một giá trị ngẫu nhiên chung mà không gắn với người dùng hoặc giao dịch, nó có thể bị chuyển giữa các phiên hoặc chủ thể.

Một challenge record có thể lưu:
- Challenge ID và nonce.
- Principal hoặc credential được yêu cầu chứng minh.
- Audience hoặc dịch vụ đích.
- Action và resource.
- Transaction ID hoặc digest của nội dung giao dịch.
- Thời điểm tạo và hết hạn.
- Trạng thái: issued, consumed, expired hoặc cancelled.
- Số lần thử và trạng thái xử lý nếu policy cần.

Khi nhận proof, server cần so khớp toàn bộ ngữ cảnh. Nếu principal khác, transaction khác, audience khác hoặc challenge đã hết hạn, proof phải bị từ chối.

### Chống thay thế giao dịch sau challenge

Một lỗi nguy hiểm là server cấp challenge sau khi người dùng xem giao dịch A, nhưng khi nhận proof lại lấy thông tin giao dịch B từ request hiện tại mà không so sánh với nội dung đã ràng buộc. Người dùng có thể đã ký hoặc xác nhận A nhưng hệ thống thực hiện B.

Cần ràng buộc challenge với digest hoặc bản tóm tắt giao dịch đã được hiển thị và phê duyệt. Bất kỳ thay đổi nào ở trường quan trọng đều phải tạo một transaction context mới và yêu cầu xác nhận mới.

## 15. Chữ ký số và thông điệp chống replay

Với thông điệp được ký số, đầu vào chữ ký nên chứa đủ trường để xác minh cả nguồn gốc lẫn ngữ cảnh. Ví dụ một cấu trúc logic:

~~~text
message_type
protocol_version
issuer_or_trust_domain
principal_id
credential_or_key_id
audience
action
resource_id
transaction_id
payload_digest
challenge_nonce
issued_at
expires_at
~~~

Bên xác minh:
1. Xác minh chứng chỉ và đường dẫn tin cậy.
2. Kiểm tra mục đích và định danh của credential.
3. Xác minh chữ ký trên đúng canonical representation.
4. Kiểm tra principal và credential còn hoạt động.
5. So khớp audience, action, resource và transaction.
6. Kiểm tra issued_at, expires_at và challenge.
7. Tiêu thụ nonce hoặc transaction proof nguyên tử.
8. Thực thi authorization và nghiệp vụ.
9. Lưu kết quả để xử lý retry idempotent.

Nếu chữ ký chỉ bao phủ payload mà không bao phủ audience hoặc transaction ID, proof có thể được sử dụng trong ngữ cảnh khác. Nếu chữ ký bao phủ mọi trường nhưng backend thực thi giá trị từ một nguồn khác, binding vẫn bị phá vỡ.

## 16. Replay trong webhook, message queue và callback

Các hệ thống webhook và message queue thường phải hỗ trợ retry. Việc giao lại message là một phần bình thường của mô hình vận hành, nên không thể chỉ từ chối mọi bản sao mà không có quy tắc xử lý.

### Webhook

Một webhook nên có:
- Event ID duy nhất.
- Issuer hoặc sender identity đã xác minh.
- Timestamp hoặc expiry.
- Chữ ký bao phủ event ID và payload.
- Audience/endpoint đích.
- Cơ chế lưu event ID đã xử lý.
- Idempotent handler để retry không lặp side effect.

### Message queue

Queue có thể giao message nhiều lần nếu consumer xử lý xong nhưng chưa acknowledge, hoặc ack bị mất. Consumer nên:
- Xác minh nguồn và chữ ký nếu message cần bằng chứng end-to-end.
- Dùng message ID hoặc transaction ID ổn định.
- Ghi nhận trạng thái xử lý bền vững.
- Dùng transaction hoặc inbox/outbox pattern khi cần phối hợp lưu message và side effect.
- Không dựa vào việc queue tuyên bố “exactly once” như bảo đảm duy nhất cho mọi side effect bên ngoài.

### Callback

Callback có thể được gửi lại hoặc đến trễ. Hệ thống nhận cần xác minh event còn hợp lệ, đúng đối tượng, đúng trạng thái giao dịch và chưa được xử lý. Một callback cũ không nên làm giao dịch đã hoàn tất quay lại trạng thái trước đó.

## 17. Trạng thái giao dịch và thứ tự chuyển trạng thái

Anti-replay cần phối hợp với state machine nghiệp vụ. Một transaction ID duy nhất không đủ nếu hệ thống cho phép trạng thái chuyển ngược hoặc nhận thông điệp không đúng thứ tự.

Ví dụ, giao dịch có các trạng thái:
- created
- pending_approval
- approved
- executed
- cancelled

Một thông điệp “approve” hợp lệ về chữ ký nhưng đến sau khi giao dịch đã cancelled phải bị từ chối theo state machine. Tương tự, thông điệp “execute” không được chấp nhận trước khi trạng thái cho phép.

### Kiểm tra trạng thái trước side effect

Trước khi thực hiện:
- Kiểm tra transaction ID tồn tại và thuộc principal đúng.
- Kiểm tra trạng thái hiện tại cho phép action.
- Kiểm tra version hoặc expected state.
- Ghi nhận proof đã tiêu thụ.
- Thực hiện thay đổi trạng thái và side effect theo một transaction hoặc quy trình phục hồi có kiểm soát.

Nếu hai request đồng thời cùng cố chuyển trạng thái, cần khóa hoặc compare-and-set để chỉ một request thành công.

## 18. Khi nào nên từ chối, khi nào trả kết quả cũ?

Khi nhận một proof đã dùng, có hai trường hợp khác nhau:

- **Replay không được phép:** cùng proof được gửi lại để thực hiện lại một thao tác nhạy cảm. Từ chối và ghi nhận sự kiện.
- **Retry hợp lệ của cùng giao dịch:** client gửi lại vì không nhận được phản hồi. Hệ thống có thể trả lại kết quả đã lưu mà không lặp side effect.

Không nên tiết lộ quá nhiều thông tin cho một bên không đủ quyền. Trả kết quả cũ cũng cần xác minh lại danh tính và quyền xem kết quả theo policy hiện tại.

Một quy tắc có thể là:
- Cùng idempotency key, cùng payload digest, cùng principal và transaction đã commit: trả lại kết quả đã lưu.
- Cùng key nhưng payload khác: từ chối xung đột.
- Nonce đã tiêu thụ nhưng không có transaction record hợp lệ: từ chối và điều tra.
- Transaction đang xử lý: trả trạng thái pending hoặc hướng dẫn retry.
- Transaction đã bị huỷ hoặc hết hạn: từ chối.
- Principal hoặc credential bị vô hiệu hóa: từ chối ngay cả khi transaction record cũ tồn tại, trừ khi có quy trình đọc kết quả riêng được cho phép.

## 19. Bảo vệ dữ liệu và log chống replay

Replay cache và transaction registry có thể chứa định danh, thời gian, trạng thái và digest của thông điệp. Cần bảo vệ chúng như dữ liệu an ninh.

Nguyên tắc:
- Không lưu khóa riêng hoặc bí mật xác thực trong replay cache.
- Hạn chế quyền đọc/ghi nonce và transaction records.
- Dùng unique constraint hoặc thao tác nguyên tử.
- Bảo vệ khỏi sửa, xóa hoặc rollback trái phép.
- Ghi log proof bị phát lại và transaction conflict.
- Không ghi toàn bộ payload nhạy cảm nếu digest hoặc mã tham chiếu là đủ.
- Có thời hạn lưu và quy trình dọn dữ liệu.
- Giữ khả năng điều tra các sự kiện quan trọng.

Log hữu ích có thể bao gồm:
- Principal ID và credential/key reference.
- Transaction ID hoặc event ID.
- Challenge ID hoặc nonce reference (không cần ghi bí mật khác).
- Audience và action.
- Thời điểm nhận và kết quả freshness.
- Kết quả consume nonce.
- Kết quả idempotency lookup.
- Policy version và quyết định cuối cùng.
- Node hoặc service đã xử lý.

Không nên ghi thông tin có thể dùng lại để giả mạo proof. Nếu nonce được coi là dữ liệu không bí mật sau khi tiêu thụ, vẫn cần cân nhắc liệu log có làm lộ cấu trúc hoặc trạng thái giao dịch không.

## 20. Ma trận kiểm thử chống replay

Kiểm thử cần bao gồm phát lại cùng kết nối, qua kết nối mới, qua node khác, qua proxy và trong các tình huống retry.

| Tình huống | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Challenge mới, proof hợp lệ | Nonce chưa dùng, transaction context khớp | Chấp nhận một lần |
| Gửi lại cùng proof | Nonce đã tiêu thụ | Từ chối replay hoặc trả kết quả idempotent theo policy mà không lặp side effect |
| Proof hết hạn | expires_at hoặc challenge expiry đã qua | Từ chối |
| Timestamp quá cũ | Nằm ngoài cửa sổ freshness | Từ chối |
| Timestamp tương lai bất hợp lý | Đồng hồ hoặc dữ liệu bị sai | Từ chối |
| Nonce đoán được hoặc trùng | Nonce không duy nhất | Thiết kế phải phát hiện; không phát hành challenge yếu |
| Đổi transaction ID | Proof được ký cho giao dịch A nhưng request yêu cầu B | Từ chối vì transaction binding sai |
| Đổi người nhận hoặc số tiền | Trường nghiệp vụ khác payload đã ký | Từ chối |
| Đổi audience | Proof dành cho dịch vụ A gửi đến dịch vụ B | Từ chối |
| Đổi action | Proof approve được dùng cho execute | Từ chối |
| Đổi principal | Proof của chủ thể A gửi trong ngữ cảnh B | Từ chối |
| Sai credential hoặc issuer | Chữ ký có thể đúng nhưng credential không được tin | Từ chối |
| Hai request đồng thời | Cùng nonce đến hai node | Chỉ một lần consume thành công |
| Hai node không đồng bộ | Replay đến node khác | Hệ thống không được chấp nhận lần thứ hai |
| Retry sau timeout | Giao dịch đã commit nhưng client chưa nhận phản hồi | Trả kết quả cũ theo idempotency, không thực hiện lại |
| Cùng idempotency key, payload khác | Client thay nội dung khi retry | Từ chối xung đột |
| Queue redelivery | Message được giao lại | Consumer không lặp side effect |
| Webhook gửi lại | Event ID đã xử lý | Không thực hiện lại thao tác |
| Gateway retry | Cùng request được chuyển tiếp nhiều lần | Backend áp dụng transaction/idempotency guard |
| TLS 1.3 early data | Request có thể bị replay trong điều kiện resumption | Chỉ chấp nhận thao tác chịu replay hoặc từ chối early data |
| Clock skew | Đồng hồ client lệch trong giới hạn | Xử lý theo cửa sổ đã quy định |
| Clock skew vượt giới hạn | Timestamp quá xa | Từ chối |
| Nonce store không sẵn sàng | Không thể xác minh đã dùng hay chưa | Fail-safe theo rủi ro; không mặc định chấp nhận |
| Transaction đã cancelled | Proof cũ vẫn có chữ ký hợp lệ | Từ chối theo state machine |

### Kiểm thử cạnh tranh

Cần tạo nhiều request đồng thời với cùng proof và cùng transaction ID. Kết quả phải chứng minh chỉ một request được quyền tạo side effect. Nếu các request đến nhiều vùng hoặc node khác nhau, cơ chế uniqueness vẫn phải có hiệu lực trên toàn phạm vi giao dịch.

## 21. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Cho rằng TLS tự chống mọi replay ứng dụng | Request cũ qua kết nối mới vẫn có thể được xử lý | Thiết kế freshness và transaction state ở tầng ứng dụng |
| Chỉ xác minh chữ ký | Chữ ký cũ vẫn hợp lệ khi bị gửi lại | Ký challenge, nonce, timestamp và transaction context |
| Chỉ dùng timestamp | Replay vẫn có thể xảy ra trong cửa sổ hợp lệ | Kết hợp nonce một lần hoặc transaction uniqueness |
| Dùng nonce nhưng không lưu trạng thái | Cùng nonce có thể được chấp nhận nhiều lần | Consume nguyên tử và giữ đủ lâu |
| Tiêu thụ nonce sau side effect | Hai request đồng thời có thể cùng thực hiện | Tiêu thụ hoặc khóa trạng thái trước side effect theo giao dịch nhất quán |
| Không ràng buộc audience | Proof có thể được dùng ở dịch vụ khác | Ký audience và protocol context |
| Không ràng buộc transaction | Proof của giao dịch A có thể áp dụng cho B | Ký transaction ID và digest nội dung |
| Không chuẩn hóa dữ liệu ký | Bên ký và bên thực thi diễn giải khác nhau | Đặc tả canonicalization và schema |
| Cache nonce riêng từng node | Replay có thể đi qua node khác | Dùng trạng thái dùng chung hoặc phân vùng có nhất quán |
| Nhầm anti-replay với idempotency | Retry hợp lệ bị xử lý sai hoặc side effect bị lặp | Thiết kế hai cơ chế với mục tiêu riêng |
| Cho early data thực hiện thao tác nhạy cảm | Request có thể bị replay theo mô hình 0-RTT | Tắt early data cho thao tác không chịu replay |
| Chỉ chống replay ở gateway | Backend hoặc queue có thể nhận message lặp qua đường khác | Kiểm tra tại nơi thực hiện side effect |
| Xóa nonce quá sớm | Proof cũ có thể được chấp nhận lại | Lưu theo toàn bộ cửa sổ freshness |
| Bỏ qua state machine | Thông điệp cũ có thể làm giao dịch chuyển sai trạng thái | Kiểm tra trạng thái và version trước commit |

## 22. Checklist thiết kế và vận hành

Trước khi chấp nhận thông điệp có thể được gửi lại ngoài TLS, hãy xác nhận:

1. Đã xác định ranh giới TLS và các điểm thông điệp có thể được lưu, chuyển tiếp hoặc retry.
2. Đã phân biệt bảo vệ record của TLS với chống replay ở tầng ứng dụng.
3. Chứng chỉ và chữ ký được xác minh theo đúng trust, mục đích và định danh.
4. Proof gắn với principal hoặc credential phù hợp.
5. Challenge/nonce có entropy, thời hạn và phạm vi sử dụng rõ.
6. Nonce được tiêu thụ một lần bằng thao tác nguyên tử.
7. Timestamp có cửa sổ freshness và giới hạn clock skew.
8. Chữ ký bao phủ audience, action, resource và transaction context cần thiết.
9. Payload có schema và canonicalization thống nhất.
10. Transaction ID và trạng thái nghiệp vụ được kiểm tra trước side effect.
11. Anti-replay được thực thi tại nơi thực hiện side effect.
12. Idempotency key được quản lý riêng để xử lý retry an toàn.
13. Nhiều node dùng trạng thái chống replay có tính nhất quán phù hợp.
14. Hệ thống có hành vi fail-safe khi nonce store hoặc policy store không sẵn sàng.
15. TLS 1.3 early data không được dùng cho thao tác không chịu replay.
16. Gateway, proxy, queue và webhook giữ transaction identity xuyên suốt các lần chuyển tiếp.
17. Log phân biệt proof replay, retry hợp lệ, transaction conflict và lỗi freshness.
18. Có kiểm thử đồng thời, multi-node, multi-region và clock skew.
19. Có thời hạn lưu nonce, event ID và transaction record phù hợp.
20. Có quy trình điều tra khi phát hiện cùng proof hoặc transaction được gửi nhiều lần.

## Kết luận

TLS bảo vệ kênh truyền và trạng thái bản ghi của phiên, nhưng không tự ngăn một thông điệp ứng dụng hợp lệ bị gửi lại qua kết nối mới, proxy, hàng đợi hoặc quy trình retry. Chữ ký số và chứng chỉ chứng minh nguồn gốc hoặc quyền kiểm soát khóa; chúng không tự chứng minh thông điệp mới hay giao dịch chưa được thực hiện.

Một thiết kế chống replay cần kết hợp challenge/nonce dùng một lần, timestamp và freshness, ràng buộc audience cùng transaction context, kiểm tra trạng thái giao dịch và tiêu thụ nonce nguyên tử. Idempotency xử lý retry hợp lệ mà không lặp side effect, còn anti-replay ngăn bằng chứng cũ được chấp nhận như một yêu cầu mới. Khi các kiểm soát được thực thi xuyên suốt gateway, backend và nơi ghi nhận side effect, hệ thống có thể bảo vệ giao dịch ngay cả khi thông điệp rời khỏi phiên TLS ban đầu.
