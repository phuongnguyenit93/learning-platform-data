# Trust level (mức độ tin cậy)

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích mức độ tin cậy của một nguồn, thành phần, dữ liệu hoặc luồng dữ liệu trong kiến trúc hệ thống.
- Phân biệt xác thực danh tính, kiểm tra tính toàn vẹn, xác thực dữ liệu và phân quyền.
- Gán mức tin cậy dựa trên bằng chứng và giới hạn sử dụng, thay vì dựa vào tên miền, vị trí mạng hoặc nhãn “nội bộ”.
- Xác định nơi mức tin cậy thay đổi khi dữ liệu đi qua ranh giới hoặc được xử lý bởi thành phần khác.
- Chọn biện pháp kiểm soát tương ứng và ghi nhận những giả định cần kiểm tra lại.

## 1. Mức độ tin cậy biểu thị điều gì?

Mức độ tin cậy (trust level) mô tả mức độ mà một thành phần có thể dựa vào một nguồn, một thông điệp hoặc một kết quả xử lý cho một mục đích cụ thể. Nó trả lời câu hỏi: **hệ thống có bằng chứng nào để tin điều gì, và được phép dựa vào bằng chứng đó đến đâu?**

Trong thiết kế bề mặt tấn công, việc gắn mức tin cậy cho các nguồn và luồng dữ liệu giúp nhận ra nơi dữ liệu đi từ vùng ít kiểm soát sang vùng có quyền hạn cao hơn. Đây là cơ sở để đặt kiểm tra tại đúng ranh giới, giới hạn quyền của thành phần nhận dữ liệu và ưu tiên kiểm thử những đường đi có thể làm tăng tác động của một đầu vào độc hại.

Tin cậy không phải thuộc tính tuyệt đối. Một dịch vụ có thể được xác thực tốt khi gọi API nội bộ nhưng vẫn gửi dữ liệu nghiệp vụ sai. Một người dùng đã đăng nhập vẫn có thể nhập nội dung độc hại. Một tệp được quét mã độc vẫn có thể chứa thông tin giả hoặc dữ liệu không phù hợp với quy trình. Vì vậy, luôn xác định rõ **tin cậy đối với đối tượng nào, trong ngữ cảnh nào và cho hành động nào**.

Mức tin cậy cũng không thay thế các phân loại khác:

| Khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| Mức độ tin cậy | Có bằng chứng nào để dựa vào nguồn hoặc dữ liệu này? | Webhook đã xác minh chữ ký và chống phát lại |
| Mức độ nhạy cảm | Nếu dữ liệu bị lộ thì hậu quả là gì? | Hồ sơ khách hàng, khóa bí mật |
| Xác thực (authentication) | Ai hoặc thành phần nào đang kết nối? | Token workload xác định dịch vụ gọi |
| Phân quyền (authorization) | Chủ thể đó được phép làm gì trên tài nguyên nào? | Dịch vụ chỉ được cập nhật đơn hàng thuộc phạm vi được giao |
| Tính toàn vẹn (integrity) | Dữ liệu có bị thay đổi trái phép không? | Chữ ký số hoặc MAC hợp lệ |

Một nguồn có thể đáng tin về danh tính nhưng không đáng tin về nội dung. Một dữ liệu có thể không bí mật nhưng vẫn cần kiểm tra tính toàn vẹn. Không dùng một nhãn “trusted” để gộp tất cả các câu hỏi này thành một.

## 2. Xây dựng thang mức tin cậy

Không có một thang mức duy nhất phù hợp với mọi tổ chức. Nhóm phát triển cần định nghĩa một quy ước nhất quán, nêu bằng chứng tối thiểu cho từng mức và gắn mức đó với các hành động được phép. Bảng sau là một mô hình tham khảo bốn mức; có thể điều chỉnh tên gọi, nhưng phải giữ được ý nghĩa và điều kiện kiểm chứng.

| Mức | Diễn giải | Ví dụ nguồn hoặc trạng thái dữ liệu | Cách sử dụng an toàn |
|---|---|---|---|
| **T0 – Chưa tin cậy** | Nguồn chưa được xác minh hoặc nội dung do bên ngoài kiểm soát. | Tham số URL, nội dung biểu mẫu, tệp tải lên, webhook chưa xác minh, dữ liệu từ Internet. | Xem là dữ liệu có thể bị kiểm soát bởi kẻ tấn công; giới hạn kích thước, phân tích an toàn, kiểm tra cấu trúc và không cấp quyền dựa trên nội dung. |
| **T1 – Đã nhận diện nguồn** | Có bằng chứng nhận diện chủ thể hoặc kênh gửi, nhưng nội dung và ý nghĩa nghiệp vụ vẫn cần kiểm tra. | Kết nối TLS tới đối tác, request có token hợp lệ, workload đã xác thực. | Áp dụng giới hạn theo danh tính, kiểm tra chữ ký hoặc tính toàn vẹn khi cần, xác minh dữ liệu và quyền đối với từng tài nguyên. |
| **T2 – Đã kiểm chứng theo hợp đồng** | Nguồn đã được nhận diện; dữ liệu đã qua kiểm tra cấu trúc, quy tắc nghiệp vụ và các kiểm tra toàn vẹn cần thiết cho mục đích cụ thể. | Sự kiện webhook có chữ ký hợp lệ, đúng schema, đúng thời hạn và qua kiểm tra trạng thái đơn hàng. | Chỉ cho phép các thao tác nằm trong hợp đồng dữ liệu và chính sách đã định nghĩa; vẫn giới hạn phạm vi và ghi nhật ký. |
| **T3 – Được kiểm soát và bảo đảm** | Quy trình tạo hoặc xử lý dữ liệu nằm trong vùng quản trị có kiểm soát, danh tính workload rõ ràng, nguồn gốc và tính toàn vẹn có thể truy vết. | Artifact phát hành được tạo từ pipeline được bảo vệ, ký và xác minh trước khi triển khai. | Có thể dùng cho quyết định nhạy cảm đã được chính sách cho phép; vẫn phải kiểm tra phân quyền, phạm vi, thời hạn và điều kiện vận hành. |

T3 không có nghĩa là “tin tuyệt đối”. Một pipeline được bảo vệ vẫn có thể chứa lỗi cấu hình hoặc bị xâm phạm. Mức cao chỉ cho biết các kiểm soát và bằng chứng đã đáp ứng tiêu chí đã định; nó không xóa bỏ nhu cầu phòng thủ nhiều lớp.

Khi gán mức, hãy ghi rõ ba yếu tố:

1. **Bằng chứng:** điều gì đã được kiểm tra, bởi thành phần nào, bằng cơ chế nào?
2. **Phạm vi:** bằng chứng áp dụng cho danh tính, kênh truyền, nội dung, trường dữ liệu hay toàn bộ quy trình?
3. **Giới hạn:** mức này cho phép hệ thống thực hiện hành động nào, trong thời gian bao lâu và trên tài nguyên nào?

Ví dụ, mTLS có thể cung cấp bằng chứng tốt về danh tính dịch vụ và bảo vệ kênh truyền. Nó không chứng minh rằng trường `account_id` trong request là hợp lệ, người gọi được quyền truy cập tài khoản đó, hoặc yêu cầu cập nhật số dư là hợp lý. Những điều này cần kiểm tra riêng.

## 3. Đánh giá tin cậy theo nhiều chiều

Một con số duy nhất dễ che khuất điểm yếu. Khi phân tích một luồng quan trọng, hãy xem xét ít nhất các chiều sau:

| Chiều đánh giá | Điều cần xác minh | Câu hỏi kiểm tra |
|---|---|---|
| Nguồn gốc | Ai tạo dữ liệu và dữ liệu đi qua đâu? | Có xác định được chủ thể gửi và nguồn ban đầu không? |
| Danh tính | Chủ thể kết nối có được nhận diện đáng tin cậy không? | Token, chứng thư hoặc workload identity có được kiểm tra và giới hạn phạm vi không? |
| Toàn vẹn | Dữ liệu có thể bị sửa đổi trên đường truyền hoặc tại nơi lưu trữ không? | Có TLS, MAC/chữ ký, kiểm tra hash hoặc kiểm soát ghi phù hợp không? |
| Hợp lệ | Nội dung có đúng cấu trúc và quy tắc nghiệp vụ không? | Có kiểm tra kiểu, miền giá trị, kích thước, quan hệ giữa trường và trạng thái nghiệp vụ không? |
| Tính mới | Dữ liệu có còn hiệu lực và có thể bị phát lại không? | Có timestamp, nonce, hạn dùng, số thứ tự hoặc cơ chế idempotency không? |
| Ngữ cảnh và quyền | Dữ liệu có phù hợp với người gọi, tài nguyên và hành động hiện tại không? | Có kiểm tra quyền ở phía máy chủ trên đúng đối tượng và đúng tenant không? |
| Khả năng truy vết | Có thể giải thích quyết định tin cậy sau sự cố không? | Có log về nguồn, kết quả kiểm tra, phiên bản chính sách và mã tương quan không? |

Không phải luồng nào cũng cần cùng một mức kiểm soát. Hãy chọn các chiều liên quan đến rủi ro và ghi nhận chiều nào chưa có bằng chứng. Với luồng có quyền cao, dữ liệu tài chính, danh tính hoặc triển khai phần mềm, thiếu bằng chứng về nguồn gốc, toàn vẹn hay phân quyền thường là khoảng trống đáng ưu tiên.

## 4. Ranh giới tin cậy và sự thay đổi mức tin cậy

Ranh giới tin cậy (trust boundary) xuất hiện khi dữ liệu hoặc quyền kiểm soát đi từ một miền có giả định bảo mật này sang miền có giả định khác. Ranh giới có thể nằm giữa Internet và API gateway, giữa hai microservice, giữa tenant, giữa tài khoản cloud, giữa pipeline CI và môi trường production, hoặc giữa ứng dụng và nhà cung cấp bên ngoài.

Một luồng thường có nhiều ranh giới. Ví dụ, trình duyệt gửi dữ liệu đến API; API chuyển sự kiện vào hàng đợi; worker đọc sự kiện và ghi vào cơ sở dữ liệu. Mỗi lần chuyển giao đều cần xác định danh tính bên gửi, quyền của bên nhận, tính toàn vẹn, hợp đồng dữ liệu và cách xử lý lỗi.

```mermaid
flowchart LR
    A[Trình duyệt / nguồn ngoài<br/>T0] --> B[API Gateway<br/>xác thực kênh và giới hạn request]
    B --> C[API nghiệp vụ<br/>kiểm tra schema và quyền]
    C --> D[Hàng đợi<br/>kiểm soát producer / consumer]
    D --> E[Worker<br/>xác minh trạng thái và phạm vi]
    E --> F[(Cơ sở dữ liệu)]
    B -.-> X[Log và cảnh báo]
    C -.-> X
    E -.-> X
```

Sơ đồ minh họa vị trí kiểm soát; mức T0–T3 phải được gán theo bằng chứng thực tế của từng luồng. Không tự động nâng mức tin cậy chỉ vì dữ liệu đã đi qua một gateway hoặc một dịch vụ nội bộ.

### Mức tin cậy không tự động được kế thừa

Khi dữ liệu đi qua một thành phần, mức tin cậy chỉ thay đổi nếu thành phần đó thực hiện kiểm tra cụ thể và lưu lại kết quả. Ví dụ:

- API xác thực token thành công có thể xác nhận danh tính người gọi. Nội dung trường `comment` vẫn là đầu vào do người dùng kiểm soát.
- Bộ phân tích tệp xác nhận tệp là PDF hợp lệ chỉ xác nhận cấu trúc theo bộ phân tích. Nó không chứng minh nội dung PDF là đúng sự thật hoặc an toàn để hiển thị trong mọi ngữ cảnh.
- Một dịch vụ nội bộ chuyển tiếp thông điệp không làm nguồn bên ngoài trở nên đáng tin hơn nếu dịch vụ không xác minh nguồn gốc và nội dung.
- Dữ liệu tổng hợp từ nhiều nguồn cần giữ được nguồn gốc của từng phần hoặc quy tắc tổng hợp. Một trường có nguồn không rõ không được “rửa sạch” bằng cách lưu vào cơ sở dữ liệu nội bộ.

Hãy duy trì provenance (thông tin nguồn gốc) như mã nguồn gửi, thời điểm nhận, định danh sự kiện, phiên bản schema, kết quả xác minh và các bước biến đổi quan trọng. Khi dữ liệu được chuẩn hóa, ghi rõ điều gì đã được xác nhận; không gắn nhãn “đáng tin” chung chung.

### Khi nào phải hạ mức tin cậy?

Hạ mức hoặc đưa dữ liệu về trạng thái cần kiểm tra lại khi chữ ký không hợp lệ, token hết hạn, nguồn thay đổi, schema không tương thích, dữ liệu quá cũ, chuỗi xử lý bị gián đoạn, kết quả quét không rõ ràng hoặc phát hiện sai lệch. Khi không thể chứng minh một điều kiện còn đúng, hãy xem điều kiện đó là chưa được đáp ứng.

## 5. Kiểm soát tại điểm chuyển vùng

Các kiểm soát nên được đặt tại nơi hệ thống nhận dữ liệu hoặc trao quyền cho một thành phần. Tùy luồng, có thể kết hợp:

1. **Nhận diện và xác thực nguồn:** dùng cơ chế phù hợp như OAuth/OIDC, workload identity, mTLS hoặc chữ ký webhook. Kiểm tra issuer, audience, thời hạn, phạm vi và trạng thái chứng thư/token.
2. **Bảo vệ tính toàn vẹn:** dùng TLS cho kênh truyền; dùng MAC hoặc chữ ký khi cần xác minh thông điệp độc lập với kênh. So sánh chữ ký theo cách chống timing attack và quản lý khóa trong kho bí mật.
3. **Kiểm tra dữ liệu:** giới hạn kích thước và độ sâu; xác thực schema; kiểm tra miền giá trị, định dạng, encoding, quan hệ trường và quy tắc nghiệp vụ. Chuẩn hóa dữ liệu trước khi so sánh hoặc áp dụng chính sách để tránh khác biệt biểu diễn.
4. **Chống phát lại:** kiểm tra timestamp hoặc nonce, đặt cửa sổ thời gian hợp lý, lưu mã sự kiện đã xử lý và bảo đảm thao tác idempotent. Chữ ký hợp lệ của một thông điệp cũ không làm thông điệp đó trở thành yêu cầu mới hợp lệ.
5. **Phân quyền theo tài nguyên:** kiểm tra quyền ở phía máy chủ trên từng tài nguyên, tenant và hành động. Không dùng một trường do client gửi làm bằng chứng quyền sở hữu.
6. **Giới hạn tác động:** dùng quyền tối thiểu, quota, rate limit, timeout, giới hạn số bản ghi và vùng xử lý cô lập. Tài khoản nhận dữ liệu không nên có quyền quản trị toàn hệ thống.
7. **Ghi nhận và phản ứng:** log quyết định cho phép/từ chối, nguồn, mã tương quan và lý do ở mức đủ điều tra; tránh ghi token, khóa bí mật hoặc dữ liệu nhạy cảm nguyên văn.

Kiểm tra phải diễn ra ở phía có quyền quyết định. Kiểm tra trên trình duyệt hữu ích cho trải nghiệm, nhưng API vẫn phải tự xác minh. API gateway có thể chặn request bất thường, nhưng dịch vụ nghiệp vụ vẫn cần kiểm tra quyền đối với tài nguyên mà nó quản lý.

## 6. Ví dụ thực tế: nhận webhook từ đối tác

Giả sử hệ thống thương mại điện tử nhận webhook báo trạng thái thanh toán. Đối tác gửi request đến endpoint công khai. Nếu ứng dụng chỉ tin vào địa chỉ IP hoặc trường `payment_status` trong JSON, kẻ tấn công có thể giả mạo thông báo hoặc phát lại một thông điệp cũ.

Luồng xử lý an toàn cần kiểm tra lần lượt:

1. Nhận raw body và header chữ ký; giới hạn kích thước request trước khi phân tích nội dung.
2. Kiểm tra timestamp nằm trong cửa sổ thời gian cho phép.
3. Tính lại HMAC trên đúng chuỗi dữ liệu mà đối tác quy định, rồi so sánh chữ ký bằng phép so sánh constant-time.
4. Chỉ sau khi chữ ký hợp lệ mới phân tích JSON và kiểm tra schema, kiểu dữ liệu, mã đối tác, mã giao dịch và miền giá trị.
5. Kiểm tra mã sự kiện đã được xử lý chưa; xử lý idempotent để webhook gửi lại không tạo giao dịch lặp.
6. Đối chiếu giao dịch với đơn hàng ở phía máy chủ, kiểm tra số tiền, đơn vị tiền tệ, người thụ hưởng và trạng thái hiện tại.
7. Chỉ thực hiện chuyển trạng thái nếu quy tắc nghiệp vụ cho phép; ghi lại quyết định và mã tương quan.

```mermaid
flowchart TD
    A[Webhook từ đối tác - T0] --> B[Giới hạn request và kiểm tra timestamp]
    B --> C{Chữ ký hợp lệ?}
    C -- Không --> R[Từ chối và ghi nhận]
    C -- Có --> D[Phân tích JSON và kiểm tra schema]
    D --> E{Sự kiện hợp lệ và chưa xử lý?}
    E -- Không --> R
    E -- Có --> F[Đối chiếu đơn hàng và quyền cập nhật]
    F --> G{Trạng thái hợp lệ?}
    G -- Không --> R
    G -- Có --> H[Cập nhật idempotent và ghi audit]
```

Ví dụ giả mã sau thể hiện thứ tự kiểm tra. Tên hàm chỉ mang tính minh họa; khi triển khai cần dùng thư viện mật mã và cách tạo chữ ký chính thức của nhà cung cấp.

```text
function handleWebhook(request):
    rawBody = request.rawBody
    if byteLength(rawBody) > MAX_WEBHOOK_BYTES:
        reject(413)

    timestamp = request.header("X-Webhook-Timestamp")
    signature = request.header("X-Webhook-Signature")
    if not timestampIsWithinWindow(timestamp, now(), allowedSkew):
        reject(401)

    expected = HMAC_SHA256(partnerSecret, timestamp + "." + rawBody)
    if not constantTimeEqual(expected, signature):
        reject(401)

    event = parseJson(rawBody)
    validateSchema(event)
    validatePartnerAndEventType(event)

    beginTransaction()
    if eventAlreadyProcessed(event.id):
        commit()
        return success()

    order = loadOrderFromDatabase(event.orderId)
    verifyAmountCurrencyAndAllowedTransition(order, event)
    updateOrderWithinPartnerScope(order, event)
    recordProcessedEvent(event.id)
    recordAuditDecision(event.id, order.id)
    commit()
    return success()
```

Sau bước xác minh chữ ký và schema, dữ liệu có thể được xem là đã kiểm chứng theo hợp đồng cho mục đích xử lý webhook. Quyền cập nhật đơn hàng vẫn phải được xác minh riêng. Chữ ký hợp lệ không cho phép đối tác thay đổi đơn hàng bất kỳ, thay đổi số tiền hoặc bỏ qua trạng thái hiện tại.

## 7. Ví dụ thực tế: tệp do người dùng tải lên

Một người dùng đã đăng nhập tải tệp CSV lên hệ thống. Danh tính phiên đăng nhập có thể ở mức T1, nhưng nội dung tệp vẫn là T0 vì người dùng kiểm soát dữ liệu bên trong. Quy trình có thể nâng mức tin cậy cho một số thuộc tính sau khi kiểm tra, nhưng không nên nâng toàn bộ tệp lên “đáng tin”.

- API xác thực người dùng và kiểm tra quyền tải tệp vào đúng không gian làm việc.
- Dịch vụ upload giới hạn kích thước, loại tệp, số dòng và tên tệp; lưu tệp ngoài vùng có thể thực thi.
- Worker cô lập kiểm tra encoding, schema, kiểu dữ liệu, giá trị và nội dung nguy hiểm trước khi xử lý.
- Khi nhập dữ liệu, hệ thống kiểm tra quyền đối với từng bản ghi và không cho phép trường trong tệp tự chọn tenant hoặc chủ sở hữu.
- Kết quả xử lý lưu nguồn gốc, phiên bản quy tắc và trạng thái kiểm tra; bản ghi lỗi được cách ly để xem xét.

Việc tệp vượt qua kiểm tra cú pháp chỉ chứng minh tệp phù hợp với một hợp đồng cấu trúc. Nó không chứng minh người dùng có quyền tạo mọi bản ghi trong đó, cũng không chứng minh các con số và tuyên bố là chính xác. Nếu nội dung được xuất ra HTML, truy vấn SQL hoặc lệnh hệ thống, vẫn phải mã hóa đầu ra hoặc dùng API tham số hóa phù hợp với ngữ cảnh.

## 8. Quy trình gán và quản lý mức tin cậy

Áp dụng quy trình sau khi lập bản đồ luồng dữ liệu hoặc rà soát một thay đổi kiến trúc:

1. **Liệt kê chủ thể và dữ liệu:** xác định người dùng, dịch vụ, nhà cung cấp, job nền, dữ liệu đầu vào, dữ liệu dẫn xuất và tài nguyên đích.
2. **Vẽ đường đi:** ghi nguồn, điểm vào, trung gian, nơi lưu trữ, consumer và các ranh giới quyền hạn. Đánh dấu luồng đồng bộ, hàng đợi, webhook, file transfer và kênh quản trị.
3. **Ghi giả định:** với mỗi chặng, nêu ai kiểm soát nguồn, danh tính được xác minh thế nào, nội dung được kiểm tra ở đâu và bằng chứng được giữ trong bao lâu.
4. **Gán mức theo bằng chứng:** dùng thang T0–T3 đã thống nhất. Nếu thiếu bằng chứng hoặc chưa rõ phạm vi, chọn mức thấp hơn và ghi rõ điều kiện cần bổ sung.
5. **Định nghĩa hành động được phép:** ánh xạ mức tin cậy với loại dữ liệu và thao tác. Không cho phép mức tin cậy tự động vượt qua kiểm tra phân quyền hoặc quy tắc nghiệp vụ.
6. **Đặt kiểm soát tại ranh giới:** xác thực nguồn, kiểm tra toàn vẹn, xác thực dữ liệu, chống phát lại, phân quyền và giới hạn tác động theo rủi ro.
7. **Kiểm thử đường đi:** thử nguồn giả mạo, token sai phạm vi, dữ liệu sai schema, payload quá lớn, thông điệp cũ, sự kiện lặp, sai tenant và trạng thái nghiệp vụ không hợp lệ.
8. **Theo dõi thay đổi:** đánh giá lại khi thêm endpoint, đối tác, queue, service account, trường dữ liệu, quyền IAM, vùng mạng hoặc bước biến đổi mới.

Một bản ghi luồng nên có tối thiểu: mã luồng, nguồn, đích, loại dữ liệu, ranh giới, mức trước và sau kiểm tra, bằng chứng nâng/hạ mức, chủ sở hữu, hành động được phép, kiểm soát, thời hạn hiệu lực và liên kết tới kiểm thử. Các trường này giúp đội ngũ khác hiểu lý do một luồng được xếp mức hiện tại.

## 9. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Coi mạng nội bộ là đáng tin | Máy nội bộ có thể bị xâm nhập; lateral movement vẫn xảy ra. | Xác thực từng workload, giới hạn quyền và kiểm tra request ở mỗi dịch vụ. |
| Đồng nhất đăng nhập thành dữ liệu đáng tin | Người dùng hợp lệ vẫn có thể gửi nội dung độc hại hoặc thao tác ngoài quyền. | Tách xác thực, kiểm tra nội dung và phân quyền theo tài nguyên. |
| Tin mọi dữ liệu đến từ dịch vụ nội bộ | Dịch vụ có thể chỉ chuyển tiếp dữ liệu bên ngoài hoặc bị cấu hình sai. | Giữ provenance và kiểm tra theo hợp đồng ở consumer. |
| Nâng mức sau khi “sanitize” chung chung | Làm sạch phụ thuộc ngữ cảnh; một chuỗi an toàn trong HTML có thể không an toàn trong SQL hoặc shell. | Nêu chính xác phép biến đổi, ngữ cảnh đích và bằng chứng kiểm tra. |
| Chỉ kiểm tra chữ ký | Chữ ký không bảo đảm thông điệp mới, đúng nghiệp vụ hoặc đúng tài nguyên. | Bổ sung timestamp, chống phát lại, idempotency và kiểm tra trạng thái. |
| Gắn nhãn tin cậy vĩnh viễn | Chứng thư, token, cấu hình và nhà cung cấp có thể thay đổi. | Đặt thời hạn, điều kiện thu hồi và cơ chế đánh giá lại. |
| Không ghi lý do từ chối | Khó điều tra sự cố và khó phân biệt tấn công với lỗi tích hợp. | Ghi mã lý do, nguồn và correlation ID; không ghi bí mật. |

## 10. Kiểm thử và giám sát

Mức tin cậy cần được kiểm chứng bằng hành vi của hệ thống. Các chỉ báo có ích gồm tỷ lệ luồng đã phân loại, số luồng không rõ nguồn gốc, số request bị từ chối do chữ ký hoặc schema, số sự kiện phát lại, số lần token sai audience/scope, số thay đổi quyền ngoài dự kiến và thời gian xử lý một cảnh báo ranh giới.

Không tối ưu chỉ số bằng cách giảm số lần từ chối. Tỷ lệ từ chối tăng có thể cho thấy đang có tấn công, lỗi cấu hình hoặc thay đổi hợp đồng từ đối tác. Hãy phân tích theo nguồn, endpoint, phiên bản ứng dụng và mã lý do để tìm nguyên nhân.

Trong kiểm thử bảo mật, nên có các ca âm tính cụ thể:

- Request có danh tính hợp lệ nhưng truy cập tài nguyên thuộc tenant khác.
- Chữ ký hợp lệ nhưng timestamp đã hết cửa sổ hoặc event ID đã được xử lý.
- JSON đúng schema nhưng số tiền, chủ thể hoặc trạng thái không khớp dữ liệu máy chủ.
- Thông điệp đi qua queue nhưng producer không có quyền gửi vào queue đó.
- Tệp có phần mở rộng hợp lệ nhưng nội dung sai định dạng, quá lớn hoặc chứa giá trị vượt giới hạn.
- Dịch vụ trung gian bị thay thế cấu hình hoặc mất khả năng xác minh nguồn; hệ thống phải từ chối an toàn hoặc chuyển sang quy trình xử lý có kiểm soát.

Khi một kiểm soát không thể xác minh, hành vi mặc định nên là từ chối, cách ly hoặc yêu cầu quy trình xác minh khác có kiểm soát. Không âm thầm hạ yêu cầu bảo mật để luồng nghiệp vụ tiếp tục.

## 11. Checklist rà soát một luồng dữ liệu

- [ ] Đã xác định nguồn ban đầu, chủ thể gửi, consumer và chủ sở hữu luồng.
- [ ] Đã đánh dấu tất cả ranh giới mạng, danh tính, tenant và quyền quản trị.
- [ ] Mức tin cậy có tiêu chí, bằng chứng, phạm vi và thời hạn rõ ràng.
- [ ] Danh tính nguồn được xác thực bằng cơ chế phù hợp và có giới hạn scope/audience.
- [ ] Tính toàn vẹn, schema, kích thước, encoding và quy tắc nghiệp vụ được kiểm tra ở phía có thẩm quyền.
- [ ] Có biện pháp chống phát lại và xử lý lặp khi luồng có thể được gửi lại.
- [ ] Quyền được kiểm tra theo tài nguyên, tenant và hành động ở phía máy chủ.
- [ ] Dữ liệu dẫn xuất giữ được nguồn gốc và không tự động kế thừa mức tin cậy.
- [ ] Thành phần xử lý có quyền tối thiểu và giới hạn tác động.
- [ ] Có log quyết định, cảnh báo, kiểm thử âm tính và quy trình đánh giá lại khi luồng thay đổi.

## 12. Tự kiểm tra

**Tình huống 1:** Một request đến từ dịch vụ nội bộ qua mTLS và chứa `user_id` cùng `role=admin`. Có thể xem toàn bộ nội dung là T3 không?

**Gợi ý trả lời:** Không. mTLS cung cấp bằng chứng về danh tính workload và bảo vệ kênh. `user_id` và `role` vẫn phải được xác minh theo nguồn có thẩm quyền; quyền thực hiện hành động cần được kiểm tra ở phía máy chủ. Dịch vụ nội bộ cũng có thể bị xâm phạm hoặc chỉ chuyển tiếp dữ liệu bên ngoài.

**Tình huống 2:** Webhook có chữ ký hợp lệ nhưng timestamp đã cũ và mã sự kiện đã được xử lý. Hệ thống nên làm gì?

**Gợi ý trả lời:** Từ chối hoặc xử lý theo quy tắc idempotency đã định nghĩa, không thực hiện lại tác động nghiệp vụ. Chữ ký chỉ chứng minh thông điệp được tạo bởi bên có khóa tương ứng và không bị sửa đổi theo cơ chế ký; nó không chứng minh thông điệp còn mới.

**Tình huống 3:** Một tệp CSV được kiểm tra đúng schema. Có thể dùng trường `owner_id` trong tệp để quyết định người sở hữu bản ghi không?

**Gợi ý trả lời:** Không. Schema chỉ kiểm tra cấu trúc. Chủ sở hữu phải được xác định từ danh tính và quyền đã xác thực ở phía máy chủ, hoặc từ quy tắc ánh xạ được kiểm soát. Trường do người tải lên cung cấp không phải bằng chứng phân quyền.

**Bài tập áp dụng:** Chọn một luồng trong hệ thống, chẳng hạn trình duyệt → API, đối tác → webhook, CI → production hoặc worker → cơ sở dữ liệu. Vẽ các chặng, gán T0–T3 cho từng điểm dựa trên bằng chứng hiện có, đánh dấu nơi mức tin cậy thay đổi và liệt kê ít nhất ba ca kiểm thử âm tính. Với mỗi mức được nâng, hãy ghi rõ kiểm tra nào tạo ra bằng chứng và giới hạn sử dụng của bằng chứng đó.

## Kết luận

Mức độ tin cậy là cách diễn đạt các giả định bảo mật bằng tiêu chí có thể kiểm chứng. Khi xác định rõ nguồn gốc, danh tính, tính toàn vẹn, tính hợp lệ, tính mới và quyền hạn ở từng ranh giới, đội ngũ có thể giới hạn nơi dữ liệu được phép đi tới và hành động mà thành phần nhận dữ liệu được phép thực hiện. Hãy xem mức tin cậy là kết quả của bằng chứng cụ thể, có phạm vi và có thời hạn; mọi thay đổi trong luồng dữ liệu hoặc quyền kiểm soát đều là lý do để đánh giá lại.
