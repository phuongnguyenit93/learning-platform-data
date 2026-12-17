# Kiểm tra tên người hưởng và xử lý kết quả không khớp

Khi khách hàng chuyển tiền liên ngân hàng, ngân hàng gửi cần giúp người chuyển kiểm tra thông tin người hưởng trước khi xác nhận lệnh. Tên người hưởng do khách hàng nhập có thể khác tên đăng ký tại ngân hàng nhận vì lỗi gõ, thiếu tên đệm, thứ tự họ tên, cách viết tắt, tên pháp lý của tổ chức hoặc do khách hàng nhập nhầm tài khoản. Nếu ngân hàng bỏ qua sai lệch, tiền có thể được gửi tới đúng số tài khoản nhưng sai người mà khách hàng dự định chuyển.

Kiểm tra tên người hưởng (beneficiary name check/name inquiry) là bước đối chiếu thông tin trước khi thực hiện thanh toán. Kết quả có thể là khớp, gần khớp, không khớp, không tra cứu được hoặc dịch vụ không hỗ trợ. Kết quả này giúp khách hàng quyết định có tiếp tục hay sửa thông tin; nó không tự chứng minh người nhận đáng tin cậy, không thay thế kiểm soát AML/gian lận và không bảo đảm giao dịch sẽ được ngân hàng nhận ghi có.

Bài này tập trung vào chuyển tiền liên ngân hàng, đặc biệt là xác minh tên người hưởng và xử lý sai lệch trước/sau khi gửi lệnh. Quy tắc phản hồi, mức độ hiển thị tên, khả năng từ chối và cơ chế tra soát phụ thuộc hệ thống thanh toán, thỏa thuận giữa các ngân hàng, sản phẩm và quy định có hiệu lực. Không tự áp đặt một ngưỡng so khớp hoặc một cách xử lý duy nhất cho mọi kênh.

## 1. Mục tiêu và giới hạn của kiểm tra tên người hưởng

### 1.1. Kiểm tra tên nhằm giảm rủi ro chuyển nhầm

Người chuyển thường cung cấp ngân hàng nhận, số tài khoản hoặc định danh người hưởng, tên người hưởng, số tiền và nội dung. Ngân hàng gửi có thể gửi yêu cầu tra cứu đến ngân hàng nhận hoặc dịch vụ tra cứu tập trung để lấy tên đăng ký gắn với tài khoản/định danh đó.

Việc so sánh giúp phát hiện một số tình huống:

- Tên khách hàng nhập trùng với tên được trả về.
- Tên gần khớp do khác dấu, khoảng trắng, thứ tự hoặc viết tắt được chấp nhận theo quy tắc.
- Tên không khớp, có thể do nhập sai tài khoản hoặc nhập sai tên.
- Tài khoản không tồn tại, không đủ điều kiện tra cứu hoặc ngân hàng nhận không phản hồi.
- Tài khoản là tài khoản chung/tổ chức hoặc có tên hiển thị theo quy tắc đặc thù.

Nếu kết quả không khớp, khách hàng có cơ hội sửa thông tin trước khi tiền rời ngân hàng gửi. Điều này đặc biệt quan trọng vì sau khi lệnh đã được quyết toán, việc thu hồi thường cần quy trình tra soát và có thể phụ thuộc sự hợp tác của ngân hàng nhận/người hưởng.

### 1.2. Kiểm tra tên không phải xác minh danh tính người nhận

Kết quả khớp chỉ cho biết tên được nhập phù hợp với dữ liệu tên được tra cứu theo quy tắc dịch vụ. Nó không chứng minh:

- Người đang yêu cầu chuyển tiền có quan hệ hợp pháp với người hưởng.
- Người nhận là người khách hàng thực sự định chuyển.
- Tài khoản không bị chiếm đoạt, sử dụng làm tài khoản trung gian hoặc có dấu hiệu gian lận.
- Giao dịch đáp ứng mọi kiểm soát AML, cấm vận, hạn mức hoặc mục đích thanh toán.
- Tài khoản chắc chắn nhận được tiền hoặc ngân hàng nhận sẽ không từ chối ở bước sau.

Vì vậy, kết quả tên khớp không được thay thế kiểm tra tài khoản nguồn, xác thực người lập lệnh, hạn mức, sàng lọc và kiểm soát gian lận.

### 1.3. Phân biệt name check với AML name screening

Hai nghiệp vụ có tên gần giống nhưng mục đích khác nhau:

| Nội dung | Kiểm tra tên người hưởng | Sàng lọc tên AML/cấm vận |
|---|---|---|
| Mục đích | Xác nhận tên nhập có phù hợp với tên đăng ký của tài khoản nhận | Kiểm tra chủ thể có trùng/tiệm cận danh sách cảnh báo, cấm vận hoặc đối tượng cần rà soát |
| Dữ liệu đối chiếu | Tên người hưởng với tên gắn tài khoản/định danh | Tên, bí danh, ngày sinh, quốc tịch, tổ chức và dữ liệu nhận diện khác với danh sách |
| Kết quả thường gặp | Match, close match, no match, unavailable | Clear, potential match, confirmed match hoặc cần rà soát |
| Tác động giao dịch | Cảnh báo/xác nhận/sửa thông tin trước khi gửi | Có thể chuyển kiểm tra chuyên trách, trì hoãn hoặc từ chối theo căn cứ |
| Có thể thay thế nhau? | Không | Không |

Một tên khớp với tài khoản vẫn có thể trùng với một chủ thể trong danh sách AML. Ngược lại, một tên không khớp tài khoản không tự động là dấu hiệu rửa tiền.

## 2. Dữ liệu và thời điểm tra cứu

### 2.1. Thông tin gửi trong yêu cầu tra cứu

Yêu cầu name check cần có đủ dữ liệu để ngân hàng nhận xác định đúng tài khoản và trả kết quả phù hợp. Tùy kênh, tối thiểu có thể gồm:

- Ngân hàng nhận hoặc mã định tuyến của ngân hàng nhận.
- Số tài khoản/định danh người hưởng theo chuẩn kênh.
- Loại tài khoản hoặc loại chủ thể nếu dịch vụ yêu cầu.
- Tên người hưởng do khách hàng nhập.
- Loại tiền hoặc sản phẩm thanh toán nếu ảnh hưởng khả năng nhận tiền.
- Mã yêu cầu tra cứu duy nhất, ngân hàng gửi, kênh và thời điểm.
- Thông tin phiên giao dịch để liên kết kết quả tra cứu với lệnh chuyển dự kiến.

Không gửi dữ liệu cá nhân vượt quá mục đích và trường thông tin được phép. Nếu dịch vụ chỉ cần ngân hàng nhận và số tài khoản để trả tên, không tự gửi thêm ngày sinh, số giấy tờ hoặc thông tin nhạy cảm.

### 2.2. Kết quả tra cứu phải gắn với đúng tài khoản và phiên lệnh

Kết quả tên phải được liên kết với ngân hàng nhận, số tài khoản/định danh, mã yêu cầu tra cứu và thời điểm. Không dùng kết quả tra cứu của người hưởng trước cho một tài khoản khác chỉ vì khách hàng chọn lại người nhận trong danh sách gần đây.

Nếu khách hàng sửa số tài khoản, ngân hàng nhận hoặc loại tiền sau khi tra cứu, kết quả cũ mất hiệu lực đối với lệnh mới và cần tra cứu lại. Nếu khách hàng chỉ sửa lỗi chính tả tên nhập, ngân hàng có thể so sánh lại theo quy tắc dịch vụ; cần giữ lịch sử tên trước/sau.

### 2.3. Độ mới của dữ liệu

Tên đăng ký tài khoản có thể thay đổi do cập nhật giấy tờ, đổi tên cá nhân, thay đổi tên pháp lý tổ chức, sáp nhập hoặc sửa lỗi hồ sơ. Dịch vụ tra cứu cần công bố thời điểm dữ liệu hoặc quy tắc cập nhật. Ngân hàng gửi không nên lưu tên trả về vô thời hạn rồi dùng lại như dữ liệu hiện tại.

Nếu sử dụng bộ nhớ đệm để giảm độ trễ, cần giới hạn thời gian hiệu lực, liên kết với đúng số tài khoản/ngân hàng nhận và có cơ chế bỏ cache khi dữ liệu thay đổi hoặc kết quả không chắc chắn. Không dùng kết quả cũ để bỏ qua tra cứu bắt buộc của giao dịch mới nếu quy tắc kênh yêu cầu tra cứu thời gian thực.

### 2.4. Phân biệt tra cứu tên với kiểm tra khả năng nhận tiền

Một số dịch vụ trả cả tên đăng ký và trạng thái tài khoản; một số dịch vụ chỉ trả tên hoặc mức độ khớp. Không suy diễn rằng tên khớp nghĩa là tài khoản đang hoạt động, được phép nhận tiền, không bị phong tỏa hoặc sẽ ghi có thành công. Chỉ sử dụng những thuộc tính mà dịch vụ thực sự trả về và được phép sử dụng.

## 3. Các kết quả kiểm tra tên và ý nghĩa nghiệp vụ

Tên trạng thái có thể khác nhau theo nhà cung cấp. Ngân hàng cần ánh xạ kết quả kỹ thuật thành ý nghĩa nghiệp vụ rõ ràng.

| Kết quả | Ý nghĩa | Hướng xử lý gợi ý |
|---|---|---|
| `MATCH` | Tên nhập phù hợp theo quy tắc so khớp | Hiển thị kết quả xác nhận và cho khách hàng tiếp tục nếu các kiểm soát khác đạt |
| `CLOSE_MATCH` | Tên gần khớp, có khác biệt được thuật toán đánh giá là nhỏ | Hiển thị cảnh báo và tên được trả về ở mức được phép; yêu cầu khách hàng kiểm tra kỹ |
| `NO_MATCH` | Tên nhập không phù hợp với tên được tra cứu | Khuyến nghị sửa; chặn tiếp tục hoặc yêu cầu xác nhận ngoại lệ theo chính sách/kênh |
| `ACCOUNT_NOT_FOUND` | Không tìm thấy tài khoản/định danh | Yêu cầu kiểm tra lại ngân hàng và số tài khoản; không coi là lỗi chính tả tên đơn thuần |
| `UNAVAILABLE` | Dịch vụ tra cứu không phản hồi hoặc lỗi tạm thời | Thử lại theo giới hạn, chờ hoặc áp dụng chính sách khi dịch vụ gián đoạn |
| `NOT_SUPPORTED` | Ngân hàng nhận/tài khoản/loại giao dịch không hỗ trợ tra cứu | Thông báo rõ không thể kiểm tra; xử lý theo chính sách kênh |
| `INVALID_INPUT` | Dữ liệu tra cứu thiếu hoặc sai định dạng | Yêu cầu sửa trường cụ thể; không gửi lặp cùng dữ liệu lỗi |
| `MULTIPLE_POSSIBLE_MATCHES` | Có nhiều bản ghi có thể phù hợp hoặc kết quả chưa phân biệt được | Không tự chọn một người; yêu cầu thông tin/tra cứu bổ sung theo quy tắc |

Không gộp `NO_MATCH`, `ACCOUNT_NOT_FOUND` và `UNAVAILABLE` thành một trạng thái chung “sai tên”. Ba kết quả có nguyên nhân và hướng xử lý khác nhau.

### 3.1. Khớp chính xác

Khi tên nhập khớp theo tiêu chí của dịch vụ, ngân hàng hiển thị tên người hưởng được xác nhận theo phạm vi được phép và yêu cầu khách hàng kiểm tra trước khi xác thực lệnh. Khách hàng vẫn phải xác nhận số tiền, tài khoản và người nhận.

Ví dụ khách hàng nhập “NGUYEN THI LAN”, dịch vụ trả “Nguyen Thi Lan” và kết quả `MATCH`. Khác biệt chữ hoa/chữ thường không làm thay đổi kết quả nếu quy tắc chuẩn hóa cho phép.

### 3.2. Gần khớp

Gần khớp có thể do thiếu tên đệm, sai một ký tự, khác thứ tự, viết tắt hoặc biến thể được quy tắc cho phép. Cần cho khách hàng thấy cảnh báo đủ rõ để kiểm tra, nhưng không tiết lộ quá nhiều dữ liệu của người khác.

Ví dụ khách hàng nhập “Nguyen T Lan”, tên trả về là “Nguyen Thi Lan”. Dịch vụ có thể trả `CLOSE_MATCH`; ngân hàng không tự sửa dữ liệu khách hàng đã nhập mà không thông báo. Khách hàng cần xác nhận đúng người nhận hoặc sửa tên trước khi tiếp tục.

### 3.3. Không khớp

Khi tên nhập khác đáng kể với tên tra cứu, ngân hàng cần dừng hoặc cảnh báo mạnh theo chính sách. Ví dụ khách hàng nhập “Nguyen Thi Lam” nhưng dịch vụ trả tên “Nguyen Thi Lan”. Một ký tự khác có thể chỉ là lỗi gõ, nhưng cũng có thể là tài khoản của người khác. Không tự động thay tên hoặc coi đây là close match nếu quy tắc không phân loại như vậy.

Hướng xử lý thông thường là kiểm tra lại số tài khoản/ngân hàng nhận, sửa tên theo giấy tờ/thông tin người hưởng đã được xác nhận, sau đó tra cứu lại. Nếu khách hàng vẫn muốn tiếp tục với kết quả không khớp, chỉ cho phép khi kênh, quy định và chính sách ngân hàng có cơ chế ngoại lệ rõ ràng; lưu xác nhận, cảnh báo và người phê duyệt nếu cần.

### 3.4. Không tìm thấy tài khoản

Nếu dịch vụ trả `ACCOUNT_NOT_FOUND`, khách hàng cần kiểm tra số tài khoản, mã ngân hàng, loại định danh và thông tin người hưởng. Không yêu cầu khách hàng chỉ sửa tên vì vấn đề có thể nằm ở số tài khoản hoặc định tuyến. Không gửi lệnh chuyển tiền khi tài khoản đích chưa được xác định hợp lệ, trừ trường hợp kênh có quy tắc xử lý khác được phê duyệt.

### 3.5. Dịch vụ không khả dụng

`UNAVAILABLE` là lỗi kỹ thuật/khả dụng của dịch vụ tra cứu, không phải kết quả tên sai và cũng không phải kết quả tên khớp. Ngân hàng phải quyết định theo chính sách: thử lại, yêu cầu khách hàng quay lại sau, chuyển kênh khác hoặc cho phép tiếp tục với cảnh báo nếu quy định và sản phẩm cho phép.

Không được hiển thị “tên đã xác minh” khi không có kết quả. Nếu cho phép chuyển tiếp, phải nói rõ khách hàng chưa được kiểm tra tên và yêu cầu xác nhận thông tin nhận tiền; với giao dịch rủi ro cao hoặc kênh bắt buộc name check, phải chặn đến khi dịch vụ hoạt động.

## 4. Chuẩn hóa tên và các trường hợp hợp lệ

### 4.1. Chuẩn hóa kỹ thuật không đồng nghĩa sửa danh tính

Trước khi so sánh, dịch vụ có thể chuẩn hóa khoảng trắng, chữ hoa/thường, dấu câu, dấu tiếng Việt hoặc ký tự tương đương. Quy tắc chuẩn hóa phải được xác định rõ và nhất quán. Không xóa bỏ thành phần tên quan trọng hoặc biến đổi dữ liệu theo cách làm hai người khác nhau trở thành cùng một tên.

Ví dụ `NGUYỄN  THỊ  LAN` và `Nguyễn Thị Lan` có thể được chuẩn hóa về cùng dạng. Tuy nhiên, `Nguyễn Thị Lan` và `Nguyễn Thị Lam` vẫn khác nhau; không bỏ ký tự cuối để coi là trùng.

### 4.2. Tên cá nhân Việt Nam

Tên cá nhân có thể có họ, tên đệm, tên chính và thứ tự hiển thị khác nhau giữa ngân hàng hoặc hệ thống. Một số hệ thống có thể lưu không dấu; một số trường hợp có tên ghép, tên nước ngoài hoặc dữ liệu giấy tờ cập nhật khác với tên khách hàng thường dùng.

Ngân hàng cần xác định:

- Thành phần tên nào được dùng để so khớp và thứ tự nào được chuẩn hóa.
- Có cho phép bỏ dấu hoặc chuyển đổi ký tự không.
- Viết tắt tên đệm được phân loại là match, close match hay no match.
- Có xử lý tên thay đổi sau kết hôn/đổi giấy tờ hay không.
- Tên hiển thị cho khách hàng có bị che bớt theo chính sách bảo vệ dữ liệu không.

Không tự coi tên gọi thường dùng, biệt danh hoặc tên trên mạng xã hội là tên đăng ký tài khoản. Nếu dữ liệu tài khoản đã được cập nhật hợp lệ, tên tra cứu mới là căn cứ của dịch vụ.

### 4.3. Tên tổ chức

Tên tài khoản tổ chức có thể chứa loại hình pháp lý như “Công ty Cổ phần”, “Công ty TNHH”, “Doanh nghiệp tư nhân”, tên viết tắt hoặc tên giao dịch. Tên trên hóa đơn/hợp đồng có thể khác tên đăng ký tài khoản nhưng cùng một pháp nhân.

Ngân hàng cần có quy tắc riêng cho tổ chức: chuẩn hóa hậu tố pháp lý, chữ viết tắt được công nhận, tên giao dịch và tên pháp lý. Không tự loại bỏ từ phân biệt quan trọng hoặc coi hai tổ chức có tên gần giống là một. Nếu dịch vụ trả tên pháp lý dài, giao diện có thể hiển thị theo cách phù hợp nhưng phải giữ được khả năng khách hàng nhận diện đúng pháp nhân.

### 4.4. Tài khoản chung và tài khoản đại diện

Tài khoản có thể đứng tên hai hoặc nhiều cá nhân, tổ chức và người đại diện. Tên tra cứu có thể trả tên một chủ tài khoản, nhiều chủ tài khoản, tên đại diện hoặc tên rút gọn theo quy tắc ngân hàng nhận. Không giả định người nhập tên đầu tiên sẽ khớp với mọi tài khoản đồng sở hữu.

Nếu kết quả là nhiều chủ thể hoặc tên đại diện, giao diện cần nêu rõ loại kết quả và yêu cầu người chuyển xác nhận theo dữ liệu đã biết. Không tiết lộ thông tin cá nhân của các đồng chủ vượt quá phạm vi được phép.

### 4.5. Tên nước ngoài và chuyển tự

Tên nước ngoài có thể khác nhau do thứ tự họ/tên, dấu phụ, ký tự Latin hóa, phiên âm hoặc cách viết trên hộ chiếu. Quy tắc phải được xác định theo dữ liệu tài khoản và dịch vụ tra cứu. Không tự dịch tên hoặc chuyển tự theo cảm tính rồi coi là khớp.

Nếu dịch vụ không hỗ trợ ngôn ngữ/ký tự của tên, trả trạng thái không hỗ trợ hoặc cần xác minh thủ công; không chuyển thành `MATCH` giả định.

## 5. Luồng nghiệp vụ kiểm tra tên trước khi chuyển

### 5.1. Khởi tạo thông tin người hưởng

Khách hàng chọn ngân hàng nhận, nhập số tài khoản và tên người hưởng. Hệ thống kiểm tra định dạng ngân hàng, số tài khoản, loại tiền và các trường bắt buộc trước khi gửi name inquiry. Nếu số tài khoản không đúng định dạng, yêu cầu sửa ngay thay vì gọi dịch vụ tra cứu với dữ liệu không hợp lệ.

### 5.2. Gửi yêu cầu tra cứu

Ngân hàng gửi tạo mã yêu cầu tra cứu, gửi thông tin tối thiểu tới ngân hàng nhận/dịch vụ tra cứu và chờ phản hồi. Yêu cầu tra cứu phải tách biệt với lệnh chuyển tiền: tra cứu tên không được ghi Nợ tài khoản nguồn, ghi Có tài khoản đích hoặc thu phí chuyển tiền.

Nếu khách hàng nhấn tra cứu nhiều lần, cùng một yêu cầu tra cứu có thể được trả lại kết quả cũ theo mã tra cứu; không tạo lệnh chuyển tiền mới. Nếu khách hàng thay số tài khoản hoặc ngân hàng nhận, phải tạo yêu cầu tra cứu mới gắn với dữ liệu mới.

### 5.3. Nhận và ánh xạ kết quả

Ngân hàng gửi kiểm tra phản hồi có đúng mã yêu cầu, đúng tài khoản đích và còn trong thời hạn sử dụng không. Sau đó ánh xạ mã kỹ thuật sang kết quả nghiệp vụ: match, close match, no match, account not found, unavailable hoặc not supported.

Nếu phản hồi đến muộn sau khi khách hàng đã thay đổi tài khoản đích, không gắn kết quả cũ vào lệnh mới. Nếu có phản hồi trùng cùng mã, xử lý một kết quả; không hiển thị nhiều tên hoặc thay đổi trạng thái tùy thứ tự bản tin đến.

### 5.4. Hiển thị kết quả và xác nhận của khách hàng

Giao diện cần cho biết:

- Tên người hưởng được tra cứu hoặc tên đã che bớt theo chính sách.
- Kết quả khớp/gần khớp/không khớp/không tra cứu được.
- Cảnh báo và hành động tiếp theo.
- Số tài khoản/ngân hàng nhận mà kết quả áp dụng.
- Thời điểm tra cứu hoặc trạng thái dữ liệu nếu cần.

Khách hàng phải xác nhận đúng người nhận, số tiền, phí và thông tin giao dịch trước khi xác thực cuối. Không dùng một nút “Tiếp tục” mơ hồ để ngầm coi khách hàng đã đọc và hiểu cảnh báo không khớp.

### 5.5. Chốt thông tin và gửi lệnh thanh toán

Sau khi khách hàng xác nhận, ngân hàng kiểm tra lại thông tin lệnh, trạng thái tài khoản nguồn, số dư khả dụng, hạn mức, xác thực và cảnh báo. Kết quả name check phải gắn với đúng số tài khoản/ngân hàng nhận và phiên lệnh. Nếu dữ liệu nhận tiền thay đổi, phải tra cứu lại và xác nhận lại.

Tùy kênh, ngân hàng có thể đặt giữ số tiền chuyển và phí trước khi gửi lệnh. Việc đặt giữ phải diễn ra một lần cho mã lệnh. Name check không tự làm giảm số dư khả dụng; chỉ lệnh chuyển được chấp nhận mới có thể tạo hold hoặc bút toán theo quy tắc sản phẩm.

## 6. Quyết định khi tên không khớp

### 6.1. Sửa tên và tra cứu lại

Đây là hướng ưu tiên khi khách hàng phát hiện lỗi nhập liệu. Khách hàng sửa tên theo thông tin chính xác, hệ thống gửi yêu cầu tra cứu mới hoặc tra cứu lại theo quy tắc dịch vụ. Kết quả cũ vẫn được lưu để truy vết nhưng không được dùng cho nội dung lệnh đã sửa.

Nếu tên đã khớp sau sửa, khách hàng xác nhận lại toàn bộ người nhận và số tiền. Nếu vẫn không khớp, tiếp tục xử lý theo chính sách của kết quả hiện tại; không tự tăng mức chấp nhận chỉ vì khách hàng đã thử nhiều lần.

### 6.2. Sửa số tài khoản/ngân hàng nhận

Nếu tên trả về thuộc người khác hoặc không liên quan, có thể số tài khoản hoặc mã ngân hàng đã nhập sai. Khách hàng cần kiểm tra lại từ nguồn tin cậy như thông tin do người nhận cung cấp qua kênh xác thực. Không đề xuất tự chọn một tài khoản gần giống hoặc tự động thay tài khoản dựa trên tên.

Khi số tài khoản thay đổi, phải tạo phiên tra cứu mới. Không giữ kết quả name check cũ cho tài khoản mới.

### 6.3. Cho phép tiếp tục với cảnh báo

Chỉ cho phép tiếp tục khi quy định, kênh và chính sách ngân hàng cho phép. Cần xác định rõ trường hợp nào được override, ai có quyền, khách hàng phải xác nhận nội dung gì và có cần phê duyệt bổ sung không.

Ví dụ, dịch vụ trả `CLOSE_MATCH` do tên đệm viết tắt và khách hàng xác nhận đã kiểm tra với người nhận. Ngân hàng có thể cho tiếp tục nếu quy tắc sản phẩm cho phép. Với `NO_MATCH` hoặc `ACCOUNT_NOT_FOUND`, nhiều kênh có thể yêu cầu chặn; không tự mở ngoại lệ chỉ vì khách hàng muốn chuyển nhanh.

Nếu được override, hồ sơ phải lưu mã kết quả, tên đã nhập, tên trả về trong phạm vi được phép, cảnh báo hiển thị, xác nhận khách hàng, người phê duyệt và thời điểm. Việc khách hàng xác nhận không miễn trừ nghĩa vụ kiểm soát của ngân hàng.

### 6.4. Từ chối hoặc dừng giao dịch

Nếu kết quả không khớp thuộc trường hợp bắt buộc dừng, ngân hàng từ chối trước khi gửi lệnh thanh toán và không ghi Nợ tài khoản nguồn. Nếu đã đặt giữ trước khi nhận kết quả cuối, phải giải phóng hold đúng mã. Phí tra cứu (nếu có) và phí chuyển tiền phải được phân biệt; không thu phí chuyển tiền khi giao dịch chưa được thực hiện nếu biểu phí/thỏa thuận không cho phép.

### 6.5. Dịch vụ tra cứu gián đoạn

Khi dịch vụ không khả dụng, ngân hàng áp dụng chính sách theo kênh:

- Chặn giao dịch nếu name check là điều kiện bắt buộc.
- Cho phép khách hàng thử lại trong giới hạn và thông báo thời gian chờ.
- Chuyển sang kênh/quy trình thay thế đã được phê duyệt.
- Cho phép tiếp tục với cảnh báo chỉ khi có căn cứ, sản phẩm hỗ trợ và khách hàng xác nhận rõ.

Không coi `UNAVAILABLE` là `MATCH`, không tự điền tên từ danh sách người thụ hưởng cũ nếu không có xác minh còn hiệu lực và không gửi lệnh chuyển chỉ vì đã hết thời gian chờ.

## 7. Tác động đến số dư, khoản giữ và bút toán

### 7.1. Tra cứu tên không làm thay đổi tiền

Name inquiry là bước kiểm tra thông tin. Khi chỉ tra cứu, không có bút toán ghi Nợ tài khoản nguồn, ghi Có tài khoản đích hoặc thay đổi số dư tiền gửi. Nếu ngân hàng có thu phí tra cứu riêng theo biểu phí, khoản phí đó phải được ghi nhận như giao dịch riêng và công bố rõ.

### 7.2. Đặt giữ trước khi gửi lệnh

Giả sử tài khoản A có số dư sổ cái 20.000.000 VND. Sau khi tên người hưởng được xác nhận và khách hàng xác thực lệnh chuyển 5.000.000 VND, ngân hàng đặt giữ tiền trước khi gửi qua hệ thống thanh toán:

| Chỉ tiêu | Trước lệnh | Sau khi giữ, trước ghi Nợ |
|---|---:|---:|
| Số dư sổ cái A | 20.000.000 VND | 20.000.000 VND |
| Hold chuyển tiền | 0 VND | 5.000.000 VND |
| Số dư khả dụng A | 20.000.000 VND | 15.000.000 VND |

Nếu name check trả `NO_MATCH` và ngân hàng dừng trước khi đặt giữ, số dư không đổi. Nếu hold đã được đặt do thứ tự xử lý của kênh, phải giải phóng khi lệnh bị dừng và chưa có nghĩa vụ thanh toán.

### 7.3. Ghi Nợ và quyết toán liên ngân hàng

Khi ngân hàng gửi chấp nhận lệnh và thực hiện thanh toán theo kênh, bút toán khái niệm có thể gồm:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Tiền gửi phải trả khách hàng A | 5.000.000 VND | |
| Tài khoản thanh toán/clearing phải trả qua hệ thống thanh toán | | 5.000.000 VND |

Tên tài khoản đối ứng thực tế tùy cơ chế thanh toán và kế toán của ngân hàng. Khi giao dịch được quyết toán, tài khoản clearing được tất toán theo sao kê/hạch toán hệ thống. Ngân hàng nhận sau đó ghi Có tiền gửi người hưởng nếu tài khoản hợp lệ và đáp ứng điều kiện.

Không giả định ngân hàng gửi có thể trực tiếp ghi Có sổ tiền gửi tại ngân hàng nhận. Đây là hai ngân hàng và hai sổ cái khác nhau; trạng thái ghi Có người hưởng cần được xác nhận theo kênh hoặc tra soát.

### 7.4. Giao dịch bị từ chối trước quyết toán

Nếu ngân hàng nhận từ chối do tài khoản không hợp lệ hoặc dữ liệu người hưởng không đáp ứng điều kiện, ngân hàng gửi nhận kết quả từ chối và giải phóng hold hoặc ghi Có hoàn lại nguồn nếu đã ghi Nợ trước. Bút toán hoàn phải tham chiếu giao dịch gốc và được thực hiện đúng một lần.

### 7.5. Đã quyết toán nhưng phát hiện sai người hưởng

Nếu tiền đã được quyết toán và ngân hàng nhận đã ghi Có tài khoản, không thể xử lý như một lệnh bị từ chối trước thanh toán. Ngân hàng gửi cần lập tra soát/đề nghị thu hồi theo quy tắc kênh; ngân hàng nhận kiểm tra tình trạng tiền và thực hiện theo quy định, thỏa thuận và quyền của người hưởng. Không tự động ghi Nợ tài khoản người nhận chỉ vì tên không khớp hoặc người gửi yêu cầu.

## 8. Xử lý sau khi lệnh đã gửi

### 8.1. Ngân hàng nhận từ chối

Khi nhận mã từ chối, ngân hàng gửi đối chiếu mã tham chiếu và nguyên nhân. Nếu giao dịch chưa quyết toán, xử lý hoàn tiền/giải phóng hold theo quy tắc. Thông báo khách hàng rằng lệnh bị từ chối và nêu hành động tiếp theo phù hợp, ví dụ kiểm tra lại thông tin người hưởng.

Không yêu cầu khách hàng lập lệnh mới trước khi trạng thái lệnh cũ rõ ràng. Nếu khách hàng gửi lại cùng mã, trả trạng thái lệnh cũ. Nếu khách hàng sửa thông tin và lập lệnh mới, đó là chỉ thị mới, cần xác thực và kiểm tra lại.

### 8.2. Giao dịch đang tra soát

Nếu ngân hàng gửi không nhận được phản hồi cuối, trạng thái là chưa rõ kết quả. Cần tra cứu theo mã tham chiếu trong hệ thống thanh toán và sổ kế toán. Không coi timeout là thất bại để ghi Nợ/hoàn tiền lần nữa; cũng không coi timeout là thành công để thông báo người hưởng đã nhận.

### 8.3. Đề nghị thu hồi/recall

Khi người gửi báo chuyển nhầm, ngân hàng gửi lập yêu cầu thu hồi theo quy tắc của kênh, nêu lý do, mã giao dịch, số tiền và dữ liệu liên quan. Ngân hàng nhận kiểm tra tài khoản, số dư và quyền xử lý; có thể cần sự đồng ý của người hưởng hoặc căn cứ pháp lý. Kết quả có thể là thu hồi đủ, thu hồi một phần, từ chối thu hồi hoặc chờ xác minh.

Nếu người hưởng đã rút/chuyển tiền, khả năng thu hồi có thể bị hạn chế. Ngân hàng phải thông báo trạng thái thực tế, không cam kết chắc chắn hoàn tiền khi chưa có xác nhận.

### 8.4. Tài khoản đích đã đóng hoặc bị hạn chế

Tên tra cứu có thể khớp với hồ sơ tên trước đây nhưng tài khoản đã đóng hoặc bị chặn nhận tiền. Nếu dịch vụ name check không trả trạng thái hiệu lực tài khoản, ngân hàng không suy ra tài khoản đang hoạt động. Khi ngân hàng nhận từ chối sau khi nhận lệnh, xử lý theo mã từ chối và trạng thái quyết toán; nếu tiền đã quyết toán, theo dõi hoàn trả theo quy trình.

## 9. Phân biệt retry cùng giao dịch và hai lệnh hợp lệ

### 9.1. Một lệnh chuyển bị gửi lại

Nếu khách hàng nhấn xác nhận một lần nhưng ứng dụng timeout và gửi lại cùng mã lệnh, cùng số tiền, tài khoản nguồn, ngân hàng nhận và tài khoản đích, đó là một giao dịch. Ngân hàng phải tra cứu trạng thái của mã gốc và trả kết quả hiện tại.

Retry không được:

- Đặt hold lần thứ hai cho cùng số tiền.
- Ghi Nợ tài khoản nguồn lần thứ hai.
- Gửi một lệnh thanh toán độc lập thứ hai sang hệ thống liên ngân hàng.
- Thu phí chuyển tiền lần thứ hai.
- Tạo thêm một yêu cầu name check gắn nhầm với tài khoản khác.

Nếu cùng mã nhưng số tài khoản, ngân hàng nhận hoặc số tiền thay đổi, báo xung đột và yêu cầu tạo chỉ thị mới theo quy trình; không sửa dữ liệu lệnh gốc sau khi đã xác thực.

### 9.2. Hai lệnh độc lập cùng trừ tiền trên một tài khoản

Hai lệnh có hai mã khác nhau, được khách hàng lập và xác thực độc lập, là hai chỉ thị riêng dù cùng tài khoản nguồn, cùng người hưởng và cùng số tiền. Nếu cả hai đều hợp lệ, ngân hàng phải xử lý từng lệnh và kiểm tra tổng số tiền giữ/ghi Nợ so với số dư khả dụng và hạn mức.

Ví dụ A có 12.000.000 VND khả dụng. A lập hai lệnh độc lập, mỗi lệnh 5.000.000 VND, cùng chuyển cho B. Nếu cả hai được xác thực và nằm trong hạn mức, ngân hàng có thể giữ tổng cộng 10.000.000 VND; khả dụng còn 2.000.000 VND. Không loại lệnh thứ hai chỉ vì thông tin người nhận và số tiền giống lệnh thứ nhất.

### 9.3. Bảng phân biệt

| Tình huống | Nhận diện | Tác động |
|---|---|---|
| Cùng mã lệnh, cùng nội dung, gửi lại sau timeout | Một chỉ thị đã tồn tại | Một lần name check hợp lệ theo phiên, một hold, một lần ghi Nợ và một lệnh thanh toán |
| Cùng mã nhưng thay tài khoản/số tiền | Xung đột dữ liệu | Không cập nhật lệnh gốc; yêu cầu xác minh và mã mới |
| Hai mã lệnh riêng, hai lần xác nhận | Hai chỉ thị độc lập | Kiểm tra từng lệnh; có thể ghi Nợ hai lần nếu khách hàng thực sự ủy quyền cả hai |
| Hai lệnh độc lập cùng lúc vượt số dư | Hai mã riêng nhưng tổng tiền không đủ | Chấp nhận theo thứ tự/quy tắc; từ chối hoặc chờ lệnh không đủ điều kiện |
| Cùng lệnh nhưng name inquiry được gửi lại | Một yêu cầu tra cứu | Trả kết quả theo mã tra cứu; không tạo giao dịch thanh toán |

### 9.4. Giao dịch mới sau khi sửa thông tin người hưởng

Nếu khách hàng sửa số tài khoản hoặc ngân hàng nhận sau khi kết quả không khớp, lệnh mới phải có mã mới và được xác thực lại. Không coi đây là retry của lệnh cũ. Lệnh cũ phải ở trạng thái bị hủy/chưa gửi/từ chối rõ ràng; không để cả lệnh cũ và mới cùng ghi Nợ ngoài ý muốn.

## 10. Đối soát và xử lý trạng thái chưa rõ

### 10.1. Dữ liệu cần đối chiếu

Đối soát cần liên kết:

- Mã yêu cầu name inquiry và phản hồi từ dịch vụ tra cứu.
- Ngân hàng nhận, số tài khoản/định danh, tên khách hàng nhập và tên trả về trong phạm vi được phép.
- Kết quả match/close match/no match/unavailable và thời điểm tra cứu.
- Mã lệnh chuyển tiền, thông tin tài khoản nguồn/đích, số tiền và phí.
- Kết quả xác thực, xác nhận của khách hàng và phê duyệt ngoại lệ.
- Bản ghi hold, bút toán ghi Nợ, tài khoản clearing và trạng thái quyết toán.
- Mã từ chối, yêu cầu tra soát/thu hồi, khoản hoàn và phản hồi ngân hàng nhận.

Name inquiry và lệnh chuyển là hai đối tượng nghiệp vụ khác nhau nhưng phải liên kết với nhau. Một yêu cầu tra cứu không được tạo thành lệnh chuyển; một lệnh chuyển không được sử dụng kết quả tra cứu của tài khoản khác.

### 10.2. Các tình huống lệch

| Tình huống | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Tên khớp nhưng lệnh bị từ chối | Name inquiry `MATCH`, thanh toán `REJECTED` | Kiểm tra mã từ chối thực tế; name match không bảo đảm tài khoản nhận được tiền |
| Tên không khớp nhưng lệnh đã được gửi | Có `NO_MATCH` và mã thanh toán | Kiểm tra chính sách override và bằng chứng xác nhận; nếu đã gửi, mở tra soát theo trạng thái thanh toán |
| Phản hồi name inquiry đến muộn | Khách hàng đã sửa tài khoản đích | Không gắn kết quả cũ vào phiên lệnh mới |
| Dịch vụ trả `UNAVAILABLE` nhưng giao diện hiển thị match | Trạng thái hiển thị không đúng dữ liệu | Sửa trạng thái, rà soát lệnh đã gửi và kiểm tra chính sách cho phép tiếp tục |
| Đã ghi Nợ nguồn, chưa có kết quả quyết toán | Ledger giảm, lệnh pending/unknown | Tra cứu theo mã; không ghi Nợ lần nữa hoặc tự hoàn tiền |
| Cùng mã lệnh được gửi lại | Nhiều bản tin giống nhau | Chỉ một hold, một lần ghi Nợ và một lệnh thanh toán |
| Hai mã lệnh khác nhau cùng người nhận/số tiền | Có thể là hai lệnh hợp lệ | Kiểm tra từng xác thực; không tự gộp hoặc xóa một lệnh |
| Ngân hàng nhận đã ghi Có nhưng người gửi báo sai tên | Có bằng chứng thanh toán thành công | Thực hiện recall/tra soát; không tự ghi Nợ tài khoản người nhận |

### 10.3. Đối soát cuối ngày

Cuối ngày, tổng lệnh đã gửi phải khớp với bút toán ghi Nợ nguồn và dữ liệu thanh toán theo quy tắc cut-off. Lệnh bị từ chối phải khớp với hold đã giải phóng hoặc bút toán hoàn. Lệnh chưa rõ kết quả phải có mã tham chiếu, số tiền, tuổi khoản, ngân hàng đối tác, trạng thái cuối cùng nhận được và người phụ trách.

Các yêu cầu tra cứu tên cần đối soát riêng: số yêu cầu gửi, số phản hồi match/close/no match/unavailable, số lần timeout/retry và số lệnh chuyển được tạo sau mỗi kết quả. Điều này giúp phát hiện trường hợp hệ thống cho phép chuyển khi name check bắt buộc chưa hoàn tất hoặc tạo nhiều lệnh thanh toán từ một phiên xác nhận.

## 11. Yêu cầu khi tải cao

### 11.1. Độ trễ theo từng chặng

Không gộp toàn bộ thời gian name check và chuyển tiền thành một chỉ tiêu duy nhất. Cần đo riêng:

- Thời gian xác thực dữ liệu ngân hàng nhận và số tài khoản.
- Thời gian gửi yêu cầu name inquiry và nhận phản hồi.
- Thời gian phân loại kết quả và hiển thị cảnh báo.
- Thời gian khách hàng xác nhận/sửa người hưởng.
- Thời gian kiểm tra số dư, hạn mức, xác thực và đặt hold.
- Thời gian gửi lệnh, nhận phản hồi, quyết toán và cập nhật trạng thái.
- Thời gian tra soát/recall khi có sai lệch hoặc trạng thái chưa rõ.

Thông lượng đỉnh, p95/p99, tỷ lệ timeout, tỷ lệ phản hồi chậm và tỷ lệ khách hàng phải sửa thông tin cần được đo theo ngân hàng nhận, kênh và loại tài khoản. Ngưỡng cam kết phải theo thỏa thuận dịch vụ và chính sách được phê duyệt; không tự đặt một thời gian chung cho mọi ngân hàng.

### 11.2. Tính đúng của trạng thái và kết quả tra cứu

Khi nhiều yêu cầu tra cứu đồng thời, phản hồi phải gắn đúng mã yêu cầu, số tài khoản và phiên lệnh. Không để phản hồi của người hưởng A cập nhật giao dịch đang nhập người hưởng B. Nếu phản hồi đến sau khi phiên đã hết hạn hoặc dữ liệu đã thay đổi, đánh dấu hết hiệu lực và yêu cầu tra cứu lại.

Cache phải tuân theo thời hạn và quy tắc nguồn dữ liệu. Không dùng kết quả stale cho tài khoản vừa thay đổi tên hoặc cho một lệnh mới nếu quy tắc yêu cầu xác minh trực tiếp.

### 11.3. Tính đúng của số dư khi retry và lệnh độc lập

Khi khách hàng gửi lại cùng mã do timeout, số dư nguồn chỉ bị giữ/ghi Nợ một lần. Hai mã lệnh độc lập phải được kiểm tra riêng nhưng tổng hold/ghi Nợ không vượt số dư khả dụng cộng hạn mức được phép. Khi lệnh bị từ chối hoặc hủy, giải phóng đúng hold; khi lệnh hoàn tất, không giữ lại khoản đã chuyển thành bút toán.

### 11.4. Dịch vụ name check gián đoạn

Khi dịch vụ tra cứu quá tải, ngân hàng cần áp dụng chính sách theo mức độ bắt buộc của kênh. Có thể thử lại có giới hạn, xếp hàng, thông báo khách hàng hoặc chuyển kênh khác. Không tạo nhiều yêu cầu tra cứu không kiểm soát; không biến timeout thành kết quả khớp; không để khách hàng xác nhận một tên chưa được kiểm tra mà giao diện lại ghi “đã xác minh”.

### 11.5. Hàng đợi ngoại lệ

Theo dõi số lượng và tuổi yêu cầu name inquiry chưa có kết quả, lệnh đã gửi chưa có phản hồi, lệnh đã ghi Nợ nhưng chưa rõ quyết toán và yêu cầu recall chưa hoàn tất. Mỗi ngoại lệ phải có mã tham chiếu, số tiền, ngân hàng nhận, trạng thái, thời điểm và đơn vị phụ trách. Cảnh báo phải dẫn tới hành động tra cứu/đối soát cụ thể.

## 12. Hồ sơ và dấu vết kiểm toán

Mỗi phiên chuyển tiền liên ngân hàng cần lưu đủ dữ liệu để chứng minh khách hàng đã thấy và xử lý kết quả tên người hưởng như thế nào. Tối thiểu lưu:

| Nhóm dữ liệu | Nội dung |
|---|---|
| Người hưởng | Ngân hàng nhận, số tài khoản/định danh, tên nhập, loại chủ thể và dữ liệu hiển thị được phép |
| Tra cứu | Mã yêu cầu, thời điểm, nguồn dịch vụ, phiên bản quy tắc, trạng thái và tên trả về trong phạm vi cho phép |
| So khớp | Kết quả match/close/no match, lý do/mã phản hồi, cảnh báo và thời hạn hiệu lực |
| Xác nhận | Khách hàng đã xem tên/cảnh báo, lựa chọn sửa/tiếp tục/hủy, thời điểm và phương thức xác thực |
| Lệnh chuyển | Mã lệnh, tài khoản nguồn, tài khoản đích, số tiền, loại tiền, phí và ngày giá trị |
| Kiểm soát | Số dư khả dụng, hạn mức, AML/gian lận, phê duyệt override và người duyệt |
| Thanh toán | Hold, bút toán ghi Nợ, mã clearing/settlement, phản hồi ngân hàng nhận, từ chối/hoàn/recall |
| Lịch sử | Các lần retry, thay đổi người hưởng, yêu cầu tra cứu lại, trạng thái trước/sau và người xử lý |

Chỉ lưu tên và dữ liệu người hưởng ở mức cần thiết, theo thời hạn và quyền truy cập được phê duyệt. Không ghi log toàn bộ dữ liệu cá nhân không cần thiết hoặc hiển thị tên đầy đủ cho người không có quyền. Nếu tên được che bớt trên giao diện, vẫn cần mã tham chiếu để đối soát mà không mở rộng truy cập dữ liệu.

## 13. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí sau xác nhận name check được gắn đúng với lệnh chuyển và sai lệch được xử lý phù hợp. Danh sách trạng thái, mức độ cho phép override, thời gian hiệu lực kết quả và ngưỡng độ trễ phải theo kênh/dịch vụ được phê duyệt.

| Mã | Điều kiện kiểm tra | Kết quả mong đợi |
|---|---|---|
| BANK-IBN-NAME-01 | Khách hàng nhập ngân hàng nhận và số tài khoản hợp lệ | Tạo yêu cầu tra cứu tên có mã riêng; chưa phát sinh lệnh chuyển hoặc biến động số dư |
| BANK-IBN-NAME-02 | Số tài khoản sai định dạng hoặc thiếu ngân hàng nhận | Báo lỗi trường cụ thể; không gửi yêu cầu tra cứu không hợp lệ |
| BANK-IBN-NAME-03 | Dịch vụ trả `MATCH` | Hiển thị kết quả tên trong phạm vi được phép; yêu cầu khách hàng xác nhận trước khi chuyển |
| BANK-IBN-NAME-04 | Tên khác chữ hoa/thường hoặc khoảng trắng nhưng được quy tắc chuẩn hóa | Phân loại đúng theo quy tắc; không tạo cảnh báo sai |
| BANK-IBN-NAME-05 | Tên khác dấu tiếng Việt | Áp dụng quy tắc chuẩn hóa đã công bố; không tự suy diễn ngoài quy tắc |
| BANK-IBN-NAME-06 | Tên thiếu tên đệm/viết tắt và dịch vụ trả `CLOSE_MATCH` | Hiển thị cảnh báo gần khớp và tên trả về ở mức được phép; cần xác nhận rõ |
| BANK-IBN-NAME-07 | Tên khác đáng kể và dịch vụ trả `NO_MATCH` | Dừng hoặc yêu cầu xử lý ngoại lệ theo chính sách; không tự sửa tên |
| BANK-IBN-NAME-08 | Số tài khoản không tồn tại | Trả `ACCOUNT_NOT_FOUND`; yêu cầu kiểm tra tài khoản/ngân hàng, không coi là lỗi chính tả tên |
| BANK-IBN-NAME-09 | Dịch vụ tra cứu timeout | Trả `UNAVAILABLE`; không hiển thị tên đã xác minh hoặc coi như `MATCH` |
| BANK-IBN-NAME-10 | Ngân hàng nhận không hỗ trợ name inquiry | Trả `NOT_SUPPORTED`; xử lý theo chính sách kênh và thông báo rõ giới hạn |
| BANK-IBN-NAME-11 | Dịch vụ trả nhiều kết quả có thể phù hợp | Không tự chọn một người; yêu cầu tra cứu/bổ sung theo quy tắc |
| BANK-IBN-NAME-12 | Khách hàng sửa số tài khoản sau khi đã tra cứu | Kết quả cũ mất hiệu lực cho tài khoản mới; gửi yêu cầu tra cứu mới |
| BANK-IBN-NAME-13 | Khách hàng chỉ sửa tên nhập | Lưu giá trị trước/sau và tra cứu lại theo quy tắc; không ghi đè lịch sử |
| BANK-IBN-NAME-14 | Phản hồi tra cứu đến sau khi phiên đã thay đổi người hưởng | Không gắn phản hồi cũ vào lệnh mới |
| BANK-IBN-NAME-15 | Tên tổ chức có viết tắt/hậu tố pháp lý | Áp dụng bộ quy tắc tổ chức riêng; không coi hai pháp nhân gần tên là một |
| BANK-IBN-NAME-16 | Tài khoản đồng sở hữu trả tên nhiều người | Hiển thị theo chính sách; không tiết lộ dữ liệu vượt phạm vi và yêu cầu xác nhận đúng tài khoản |
| BANK-IBN-NAME-17 | Tên nước ngoài không được dịch vụ hỗ trợ | Trả trạng thái không hỗ trợ/cần xử lý; không tự chuyển tự để đánh dấu `MATCH` |
| BANK-IBN-NAME-18 | Tên khớp nhưng tài khoản bị đóng hoặc không được phép nhận | Không kết luận tài khoản có thể nhận chỉ từ `MATCH`; xử lý theo trạng thái tài khoản/kênh |
| BANK-IBN-NAME-19 | Name inquiry hoàn tất nhưng khách hàng chưa xác thực lệnh | Không đặt hold hoặc ghi Nợ chỉ vì tra cứu thành công |
| BANK-IBN-NAME-20 | Kết quả `NO_MATCH` và chính sách yêu cầu chặn | Không gửi lệnh thanh toán; không ghi Nợ; giải phóng hold nếu đã đặt |
| BANK-IBN-NAME-21 | `CLOSE_MATCH` được phép override theo chính sách | Lưu cảnh báo, xác nhận khách hàng, người phê duyệt nếu cần và kết quả tra cứu |
| BANK-IBN-NAME-22 | `NO_MATCH` không được phép override trên kênh | Từ chối/dừng; không có bút toán chuyển tiền |
| BANK-IBN-NAME-23 | Dịch vụ unavailable nhưng kênh bắt buộc name check | Chặn chuyển cho đến khi có kết quả hợp lệ hoặc chuyển quy trình thay thế được phê duyệt |
| BANK-IBN-NAME-24 | Tra cứu tên được thực hiện nhiều lần cùng mã | Trả cùng kết quả; không tạo lệnh chuyển, hold hoặc phí chuyển tiền trùng |
| BANK-IBN-NAME-25 | Cùng mã lệnh chuyển bị gửi lại sau timeout | Tra cứu trạng thái lệnh gốc; chỉ một lần hold, ghi Nợ và gửi thanh toán |
| BANK-IBN-NAME-26 | Hai lệnh chuyển độc lập có hai mã khác nhau, cùng người nhận và số tiền | Xử lý riêng nếu cả hai được xác thực; không tự động loại lệnh thứ hai |
| BANK-IBN-NAME-27 | Tài khoản A có 12.000.000 VND khả dụng, hai lệnh độc lập mỗi lệnh 5.000.000 VND | Có thể giữ tổng 10.000.000 VND; khả dụng còn 2.000.000 VND nếu hạn mức cho phép |
| BANK-IBN-NAME-28 | Lệnh đã đặt hold nhưng bị từ chối trước quyết toán | Giải phóng hold hoặc hoàn nguồn đúng một lần; không ghi Có người hưởng |
| BANK-IBN-NAME-29 | Đã quyết toán nhưng người gửi báo tên không đúng | Mở tra soát/recall theo kênh; không tự động ghi Nợ tài khoản người nhận |
| BANK-IBN-NAME-30 | Đã ghi Nợ nguồn nhưng phản hồi timeout | Tra cứu mã gốc và trạng thái settlement; không gửi lệnh mới hoặc ghi Nợ lần hai |
| BANK-IBN-NAME-31 | Dữ liệu tên tra cứu đã quá thời hạn hiệu lực | Yêu cầu tra cứu mới nếu quy tắc yêu cầu; không dùng kết quả stale |
| BANK-IBN-NAME-32 | Đối soát cuối ngày các yêu cầu tra cứu và lệnh chuyển | Số yêu cầu, kết quả, lệnh được tạo, hold, ghi Nợ, từ chối và recall liên kết được theo mã |
| BANK-IBN-NAME-33 | Dịch vụ tra cứu và thanh toán ở tải đỉnh đã thống nhất | Đạt p95/p99 theo từng chặng; phản hồi đúng tài khoản/phiên, không tạo lệnh trùng |
| BANK-IBN-NAME-34 | Tra cứu lịch sử một lệnh có kết quả không khớp | Tái dựng được tên nhập, kết quả, cảnh báo, lựa chọn khách hàng, quyết định và trạng thái thanh toán |

### Ví dụ kiểm tra tổng hợp

Khách hàng A có 12.000.000 VND khả dụng. A nhập tài khoản B tại ngân hàng nhận và tên “Nguyen T Lan”. Dịch vụ tra cứu trả tên “Nguyen Thi Lan” với kết quả `CLOSE_MATCH`. A xác nhận đúng người nhận và lập lệnh chuyển 5.000.000 VND. Ứng dụng bị timeout sau khi ngân hàng đã đặt giữ và gửi lệnh. A mở lại ứng dụng, gửi lại cùng mã lệnh. Sau đó A chủ động lập thêm một lệnh độc lập 5.000.000 VND tới cùng tài khoản B với mã mới. Giả định kênh cho phép close match sau xác nhận, tài khoản đích được phép nhận và hạn mức cho phép cả hai lệnh.

Kết quả cần quan sát:

1. Name inquiry trả `CLOSE_MATCH`; giao diện nêu rõ tên gần khớp và yêu cầu A xác nhận. Tra cứu không làm thay đổi số dư.
2. Sau khi A xác thực lệnh thứ nhất, ngân hàng đặt hold 5.000.000 VND một lần; khả dụng còn 7.000.000 VND.
3. Lần gửi lại cùng mã lệnh thứ nhất trả trạng thái gốc; không đặt thêm hold, không ghi Nợ lần hai và không gửi thêm lệnh thanh toán.
4. Lệnh thứ hai có mã khác và được A xác nhận độc lập; ngân hàng kiểm tra số dư khả dụng còn lại và có thể giữ thêm 5.000.000 VND. Khả dụng còn 2.000.000 VND.
5. Nếu cả hai lệnh quyết toán thành công, tài khoản A giảm tổng cộng 10.000.000 VND; mỗi lệnh có một lần ghi Nợ và một mã tham chiếu thanh toán riêng.
6. Nếu một lệnh bị từ chối trước quyết toán, chỉ giải phóng khoản hold của lệnh đó; lệnh còn lại tiếp tục theo trạng thái riêng.
7. Đối soát cuối ngày liên kết một kết quả name check được dùng cho từng phiên đúng người hưởng, hai mã lệnh độc lập, một lần retry của lệnh đầu, hai khoản hold/ghi Nợ tối đa và phản hồi settlement tương ứng.

Khi nghiệm thu, cần đối chiếu dữ liệu người hưởng đã nhập, kết quả tra cứu, cảnh báo và xác nhận của khách hàng, mã lệnh, số dư khả dụng, hold, bút toán ghi Nợ, dữ liệu thanh toán và kết quả ngân hàng nhận. Chỉ kiểm tra tên đã khớp hoặc màn hình báo đã gửi không đủ để kết luận tiền đã đến đúng người hưởng.
