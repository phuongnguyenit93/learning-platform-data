# Đưa trạng thái cần chia sẻ ra khỏi bản sao ứng dụng khi phù hợp

Khi chuyển một ứng dụng từ một máy chủ sang nhiều bản sao chạy trong container, một thay đổi kiến trúc quan trọng là xác định dữ liệu nào phải tồn tại độc lập với từng bản sao. Một tiến trình có thể lưu phiên đăng nhập trong RAM hoặc ghi tệp tải lên vào ổ đĩa cục bộ và vẫn hoạt động tốt khi chỉ có một máy chủ. Nhưng khi bộ cân bằng tải gửi hai yêu cầu liên tiếp đến hai bản sao khác nhau, hoặc nền tảng thay một bản sao bị lỗi, dữ liệu cục bộ có thể không còn ở nơi yêu cầu tiếp theo tìm đến.

Vì vậy, ứng dụng cần đưa những trạng thái phải được nhiều bản sao nhìn thấy hoặc phải tồn tại qua vòng đời của bản sao vào một dịch vụ lưu trữ hay phối hợp dùng chung. Việc này giúp các bản sao có thể được tạo, thay thế và mở rộng độc lập. Tuy nhiên, không phải mọi dữ liệu đều cần chuyển ra ngoài: trạng thái tạm thời, có thể tạo lại và chỉ phục vụ một yêu cầu thường vẫn nên nằm trong bộ nhớ hoặc vùng tạm của tiến trình.

## Vì sao trạng thái cục bộ trở thành vấn đề

Trong một triển khai đơn bản sao, ứng dụng thường vô tình dựa vào hai giả định: cùng một tiến trình sẽ nhận các yêu cầu tiếp theo, và dữ liệu trên máy chủ sẽ còn nguyên sau khi tiến trình khởi động lại. Hai giả định này không còn đáng tin cậy trong môi trường điều phối container.

- **Bộ nhớ của tiến trình là riêng biệt.** Mỗi bản sao có vùng RAM riêng. Một phiên đăng nhập được lưu trong RAM của bản sao A không tự xuất hiện trong RAM của bản sao B.
- **Hệ thống tệp của container có vòng đời ngắn.** Tệp ghi vào lớp ghi của container thường mất khi container bị thay thế. Nếu bản sao chạy trên các nút khác nhau, đường dẫn cục bộ của chúng cũng không trỏ đến cùng một dữ liệu.
- **Bộ cân bằng tải có thể phân phối yêu cầu khác nhau.** Một người dùng có thể gửi yêu cầu đầu tiên đến A và yêu cầu kế tiếp đến B. Sticky session có thể giảm hiện tượng này, nhưng không làm dữ liệu cục bộ trở nên bền vững hoặc dùng chung.
- **Bản sao có thể bị dừng bất kỳ lúc nào.** Rollout, autoscaling, lỗi nút hoặc tự phục hồi đều có thể làm một bản sao biến mất. Dữ liệu quan trọng chỉ nằm trong bản sao đó có nguy cơ mất theo.
- **Số lượng bản sao thay đổi theo tải.** Khi tăng từ hai lên sáu bản sao, mọi bản sao cần truy cập được cùng dữ liệu nghiệp vụ và trạng thái phối hợp cần thiết.

Một ứng dụng được gọi là stateless ở cấp bản sao khi bản sao không giữ dữ liệu độc quyền cần thiết để xử lý các yêu cầu tương lai. Điều đó không có nghĩa toàn hệ thống không có trạng thái. Trạng thái vẫn tồn tại trong cơ sở dữ liệu, kho đối tượng, bộ lưu phiên hoặc hàng đợi; chỉ có ranh giới lưu giữ trạng thái được đặt bên ngoài vòng đời của từng bản sao ứng dụng.

## Phân loại trạng thái trước khi di chuyển

Không nên chuyển mọi biến trong chương trình vào một dịch vụ dùng chung. Trước tiên, hãy hỏi ba câu hỏi cho từng loại dữ liệu:

1. Bản sao khác có cần đọc hoặc cập nhật dữ liệu này không?
2. Dữ liệu có phải tồn tại sau khi yêu cầu kết thúc, tiến trình khởi động lại hoặc bản sao bị thay thế không?
3. Nếu dữ liệu tạm thời bị mất hoặc được tạo lại, người dùng hay nghiệp vụ có bị sai lệch không?

Các câu trả lời giúp chọn đúng nơi lưu trữ và mức độ bảo vệ. Bảng sau đưa ra những lựa chọn thường gặp.

| Loại trạng thái | Ví dụ | Nơi lưu trữ phù hợp | Lưu ý thiết kế |
|---|---|---|---|
| Dữ liệu nghiệp vụ | Tài khoản, đơn hàng, thanh toán | Cơ sở dữ liệu dùng chung | Giao dịch, ràng buộc dữ liệu, sao lưu và phục hồi |
| Phiên người dùng | Đăng nhập, giỏ hàng tạm, bước trong quy trình | Kho phiên dùng chung hoặc token có chữ ký | Thời hạn, thu hồi, bảo vệ thông tin nhạy cảm |
| Tệp do người dùng tạo | Ảnh, tài liệu, tệp xuất báo cáo | Object storage hoặc hệ thống tệp dùng chung phù hợp | Quyền truy cập, tính bền vững, vòng đời và liên kết metadata |
| Dữ liệu có thể tạo lại | Kết quả truy vấn được cache | Cache dùng chung hoặc cache cục bộ | TTL, chính sách loại bỏ và khả năng chấp nhận cache miss |
| Công việc nền | Gửi email, xử lý ảnh, tạo hóa đơn | Hàng đợi hoặc hệ thống điều phối tác vụ | Retry, xác nhận xử lý, chống thực thi trùng |
| Điều phối đồng thời | Khóa tài nguyên, giới hạn tác vụ | Cơ chế khóa/lease dùng chung khi thật sự cần | Hạn thuê, xử lý chủ sở hữu hết hạn và fencing token |
| Dữ liệu tạm của một yêu cầu | Tệp trung gian, buffer, biến tính toán | RAM hoặc vùng tạm của bản sao | Có thể xóa sau yêu cầu; không dùng làm nguồn dữ liệu chính |

Điểm phân biệt quan trọng là **nguồn dữ liệu chính** và **bản sao tăng tốc**. Cơ sở dữ liệu nghiệp vụ thường là nguồn dữ liệu chính. Cache chỉ là bản sao có thể làm mới từ nguồn đó. Nếu cache bị xóa mà hệ thống không thể khôi phục dữ liệu, có thể ứng dụng đang dùng cache sai vai trò.

## Các cách đưa trạng thái ra khỏi bản sao

### Lưu dữ liệu nghiệp vụ trong cơ sở dữ liệu dùng chung

Đây là trường hợp phổ biến nhất. Mọi bản sao ứng dụng kết nối đến cùng một cơ sở dữ liệu hoặc một cụm cơ sở dữ liệu được quản lý. Một bản sao nhận yêu cầu tạo đơn hàng có thể ghi đơn hàng vào cơ sở dữ liệu; bản sao khác nhận yêu cầu tra cứu sẽ đọc được bản ghi đó.

Ứng dụng cần quản lý kết nối hợp lý. Mỗi bản sao thường có connection pool riêng, vì vậy tăng số bản sao cũng làm tăng tổng số kết nối tiềm năng. Cần đặt giới hạn pool, timeout, retry có kiểm soát và theo dõi số kết nối để tránh làm quá tải cơ sở dữ liệu khi autoscaling.

Giao dịch vẫn phải được xử lý ở tầng lưu trữ. Không nên giả định rằng hai yêu cầu được gửi đến hai bản sao khác nhau sẽ tự đồng bộ. Nếu một thao tác gồm nhiều cập nhật cần thành công hoặc thất bại cùng nhau, hãy dùng transaction hoặc cơ chế nhất quán phù hợp của hệ thống dữ liệu.

### Lưu phiên người dùng bên ngoài tiến trình

Một ứng dụng cũ có thể lưu `sessionId -> userId` trong map của tiến trình. Khi yêu cầu tiếp theo đến bản sao khác, bản sao đó không tìm thấy phiên. Có hai hướng thường dùng:

- **Kho phiên dùng chung:** các bản sao đọc và ghi phiên trong Redis hoặc một kho dữ liệu phù hợp. Phiên có TTL để tự hết hạn; cần xác định hành vi khi kho phiên tạm thời không truy cập được.
- **Token tự chứa:** máy chủ xác minh chữ ký của token để đọc các thông tin cần thiết mà không phải tra cứu một bản ghi phiên cho mỗi yêu cầu. Cần tránh đưa bí mật hoặc dữ liệu nhạy cảm vào token, đặt thời hạn ngắn hợp lý và có chiến lược thu hồi khi cần đăng xuất hoặc vô hiệu hóa tài khoản.

Token tự chứa không tự giải quyết mọi nhu cầu phiên. Nếu ứng dụng cần thu hồi ngay, theo dõi thiết bị, cập nhật giỏ hàng hoặc lưu tiến trình nhiều bước, vẫn có thể cần một kho trạng thái dùng chung. Có thể kết hợp token xác thực với dữ liệu phiên được lưu bên ngoài.

### Lưu tệp trong object storage hoặc hệ thống tệp dùng chung

Nếu bản sao A nhận ảnh tải lên và ghi vào `/app/uploads/avatar.png`, bản sao B có thể không đọc được tệp đó. Khi A bị thay thế, tệp cũng có thể mất. Thay vào đó, ứng dụng có thể ghi nội dung vào object storage và lưu khóa đối tượng cùng metadata trong cơ sở dữ liệu. Bất kỳ bản sao nào có quyền phù hợp đều có thể lấy tệp theo khóa.

Hệ thống tệp dùng chung hoặc persistent volume cũng có thể phù hợp khi ứng dụng cần ngữ nghĩa thư mục, thao tác tệp hoặc phần mềm cũ phụ thuộc vào đường dẫn. Cần kiểm tra chế độ truy cập đồng thời, độ trễ, khả năng mount trên nhiều nút và chính sách sao lưu. Một volume chỉ gắn được cho một nút hoặc một pod tại một thời điểm không tự động trở thành kho dùng chung cho mọi bản sao.

### Dùng cache dùng chung đúng vai trò

Cache dùng chung giúp các bản sao chia sẻ kết quả đã tính hoặc dữ liệu đọc thường xuyên. Tuy nhiên, cache có thể hết hạn, bị loại bỏ hoặc mất khi dịch vụ khởi động lại. Ứng dụng phải có cách lấy lại dữ liệu từ nguồn chính khi cache miss.

Hãy xác định rõ khóa cache, TTL, chính sách invalidation và hành vi khi cache lỗi. Với dữ liệu có thể thay đổi, cần cân nhắc cửa sổ dữ liệu cũ mà nghiệp vụ chấp nhận. Không nên coi cache là cơ sở dữ liệu duy nhất cho đơn hàng, số dư hoặc trạng thái quan trọng nếu không có cơ chế bảo đảm độ bền và nhất quán tương ứng.

### Đưa công việc nền vào hàng đợi

Một bản sao web có thể nhận yêu cầu và ghi một thông điệp vào hàng đợi; worker bất kỳ lấy thông điệp để xử lý. Nhờ đó, công việc không phụ thuộc vào bản sao web đã nhận yêu cầu. Hàng đợi cũng hấp thụ tải đột biến và cho phép mở rộng số worker riêng.

Thiết kế consumer theo hướng có thể nhận lại thông điệp. Một thông điệp có thể được giao lại nếu worker lỗi sau khi thực hiện tác động nhưng trước khi xác nhận hoàn tất. Vì vậy, thao tác xử lý nên idempotent hoặc có khóa chống trùng, đồng thời cần chính sách retry, dead-letter và giám sát độ dài hàng đợi.

### Chỉ dùng khóa phân tán khi cần

Nếu nhiều bản sao có thể cùng thực hiện một thao tác mà chỉ một bản được phép tiến hành, có thể cần một cơ chế khóa hoặc lease dùng chung. Ví dụ: chỉ một worker được cấp quyền xử lý một phân đoạn dữ liệu tại một thời điểm. Khóa phân tán làm tăng độ phức tạp và có thể tạo điểm nghẽn; trước khi dùng, hãy xem có thể thiết kế thao tác idempotent, dùng transaction, hoặc phân vùng công việc để tránh tranh chấp hay không.

Lease cần thời hạn và cơ chế xử lý khi chủ sở hữu bị treo. Trong các thao tác nhạy cảm, fencing token hoặc số phiên tăng dần giúp hệ thống lưu trữ từ chối thao tác muộn của một chủ sở hữu đã hết quyền.

## Trạng thái nào có thể giữ trong bản sao

Một bản sao vẫn có thể giữ dữ liệu cục bộ nếu dữ liệu đó không phải nguồn duy nhất cho nghiệp vụ và có thể mất mà không làm sai trạng thái dùng chung. Ví dụ:

- Cache trong RAM để giảm độ trễ, miễn là có thể tải lại và dữ liệu cũ được giới hạn ở mức chấp nhận được.
- Biến, buffer và cấu trúc dữ liệu phục vụ riêng một yêu cầu đang xử lý.
- Tệp tạm dùng trong quá trình xử lý, được xóa sau khi hoàn tất và có thể tạo lại nếu tiến trình lỗi.
- Pool kết nối, bộ đếm nội bộ hoặc thông tin tối ưu hóa của riêng tiến trình, miễn là không dùng chúng làm cơ chế phối hợp toàn cụm.

Không nên giữ trong bản sao dữ liệu mà yêu cầu tiếp theo có thể cần nhưng không có cách khôi phục, chẳng hạn tệp người dùng duy nhất, trạng thái thanh toán chưa ghi bền vững hoặc phiên đăng nhập duy nhất. Sticky session chỉ là một kỹ thuật định tuyến; nó không thay thế lưu trữ bền vững và không bảo đảm yêu cầu luôn quay lại đúng bản sao.

## Minh họa khi chuyển ứng dụng sang nhiều bản sao

Giả sử một ứng dụng bán hàng ban đầu chạy trên một máy ảo. Ứng dụng lưu tài khoản và đơn hàng trong cơ sở dữ liệu, lưu phiên trong RAM, và ghi ảnh sản phẩm do người dùng tải lên vào ổ đĩa cục bộ. Khi triển khai ba bản sao phía sau bộ cân bằng tải, các bản sao sẽ có thể xử lý những yêu cầu khác nhau.

```mermaid
flowchart TB
    U[Người dùng] --> LB[Bộ cân bằng tải]
    LB --> A[Bản sao A]
    LB --> B[Bản sao B]
    LB --> C[Bản sao C]
    A --> DB[(Cơ sở dữ liệu dùng chung)]
    B --> DB
    C --> DB
    A --> S[(Kho phiên dùng chung)]
    B --> S
    C --> S
    A --> O[(Object storage)]
    B --> O
    C --> O
```

Trong thiết kế này, cơ sở dữ liệu tiếp tục giữ dữ liệu nghiệp vụ; phiên được chuyển vào kho phiên dùng chung; ảnh được ghi vào object storage và cơ sở dữ liệu chỉ lưu khóa cùng metadata. Mỗi bản sao vẫn có thể giữ cache cục bộ để tăng tốc, nhưng cache có thể bị xóa mà không làm mất dữ liệu chính.

Nếu người dùng đăng nhập qua bản sao A rồi yêu cầu tiếp theo đến C, C có thể đọc phiên từ kho chung. Nếu A bị thay thế ngay sau khi tải ảnh lên, ảnh vẫn tồn tại trong object storage. Nếu C cần thông tin đơn hàng, C đọc từ cơ sở dữ liệu dùng chung. Nhờ đó, bộ cân bằng tải có thể phân phối yêu cầu đến bất kỳ bản sao khỏe mạnh nào.

## Quy trình di chuyển có kiểm soát

1. **Kiểm kê trạng thái.** Tìm các biến toàn cục, session store trong bộ nhớ, thư mục upload, tệp cấu hình được ghi lúc chạy, hàng đợi nội bộ và cơ chế khóa. Ghi rõ ai đọc, ai ghi và dữ liệu cần tồn tại bao lâu.
2. **Phân loại mức độ quan trọng.** Với từng loại, xác định tính bền vững, phạm vi chia sẻ, yêu cầu nhất quán, độ trễ chấp nhận được và hậu quả khi mất dữ liệu.
3. **Chọn dịch vụ đích.** Chọn cơ sở dữ liệu, kho phiên, object storage, cache, hàng đợi hoặc volume theo ngữ nghĩa truy cập. Không chọn chỉ vì dịch vụ đó đã có sẵn trong cluster.
4. **Xác định mô hình lỗi.** Quyết định ứng dụng làm gì khi dịch vụ dùng chung không truy cập được: từ chối yêu cầu, thử lại có giới hạn, dùng dữ liệu cache cũ hay đưa công việc vào hàng đợi. Quyết định phải phù hợp với nghiệp vụ.
5. **Thay đổi mã và dữ liệu.** Đưa thao tác đọc/ghi qua lớp truy cập rõ ràng; triển khai schema hoặc bucket cần thiết; chuyển dữ liệu hiện có và kiểm tra số lượng, quyền truy cập, tính toàn vẹn.
6. **Kiểm thử nhiều bản sao.** Chạy ít nhất hai bản sao và luân phiên gửi yêu cầu giữa chúng. Kiểm tra đăng nhập, cập nhật dữ liệu, tải tệp, xử lý nền và khởi động lại hoặc xóa một bản sao trong lúc có tải.
7. **Chuyển lưu lượng theo từng bước.** Có thể chạy song song phiên bản cũ và mới, dùng cơ chế chuyển đổi dữ liệu có kiểm soát, sau đó tăng dần tỷ lệ lưu lượng. Chuẩn bị cách quay lui và tránh để hai phiên bản ghi dữ liệu theo hai quy tắc không tương thích.
8. **Theo dõi sau chuyển đổi.** Quan sát lỗi kết nối, độ trễ, số kết nối, cache hit/miss, tuổi thông điệp, retry, lỗi truy cập tệp và các chỉ số nghiệp vụ. Chỉ tăng số bản sao khi dịch vụ dùng chung chịu được tải bổ sung.

## Những đánh đổi cần tính đến

Đưa trạng thái ra khỏi bản sao giúp mở rộng và thay thế bản sao dễ hơn, nhưng làm phát sinh giao tiếp qua mạng. Một yêu cầu có thể phải gọi cơ sở dữ liệu, kho phiên và object storage; mỗi dịch vụ đều có độ trễ, giới hạn kết nối và khả năng lỗi riêng. Thiết kế cần đặt timeout, giới hạn retry và circuit breaker phù hợp để một dịch vụ chậm không giữ vô hạn tài nguyên của mọi bản sao.

Các dịch vụ dùng chung cũng trở thành thành phần quan trọng của hệ thống. Cần cấu hình xác thực, mã hóa khi truyền và khi lưu, quyền truy cập tối thiểu, quản lý secret, sao lưu, phục hồi và giám sát. Nếu mọi bản sao cùng dùng một thông tin xác thực quá rộng hoặc cùng tạo quá nhiều kết nối, việc mở rộng ứng dụng có thể làm tăng rủi ro và tải lên dịch vụ dữ liệu.

Đặc biệt, “dùng chung” không đồng nghĩa với “luôn nhất quán tức thì”. Cache có thể trả dữ liệu cũ; replica đọc của cơ sở dữ liệu có thể trễ; hàng đợi xử lý bất đồng bộ có thể hoàn tất sau phản hồi HTTP. Hãy xác định rõ điểm nào cần nhất quán mạnh, điểm nào chấp nhận eventual consistency, và thông báo cho người dùng theo đúng trạng thái thực tế.

## Kiểm tra mức độ sẵn sàng

Trước khi coi ứng dụng đã sẵn sàng chạy nhiều bản sao, hãy thử trả lời các câu hỏi sau:

- Một yêu cầu bất kỳ có thể được xử lý bởi bất kỳ bản sao khỏe mạnh nào không?
- Nếu xóa ngay một bản sao sau khi nó trả lời yêu cầu, dữ liệu nghiệp vụ và tệp đã xác nhận có còn không?
- Nếu một bản sao khởi động mới, nó có cần khôi phục trạng thái bí mật từ ổ đĩa cũ hay có thể bắt đầu từ cấu hình và dịch vụ dùng chung?
- Nếu cache hoặc kho phiên tạm thời lỗi, ứng dụng có hành vi dự phòng rõ ràng và giới hạn thời gian chờ không?
- Nếu worker nhận cùng một thông điệp hai lần, nghiệp vụ có tránh được tác động trùng không?
- Khi tăng số bản sao, tổng số kết nối và tải lên các dịch vụ dùng chung có nằm trong giới hạn đã kiểm chứng không?

Một phép thử thực tế là tạo phiên đăng nhập trên bản sao A, gửi yêu cầu tiếp theo đến B, tải tệp qua C, rồi xóa A và tiếp tục đọc dữ liệu qua B hoặc C. Nếu quy trình vẫn đúng và dữ liệu cần bền vững còn nguyên, ứng dụng đã xử lý được những phụ thuộc trạng thái quan trọng nhất giữa các bản sao.

## Kết luận

Khi di chuyển ứng dụng sang môi trường có nhiều bản sao, hãy đặt dữ liệu cần chia sẻ hoặc cần tồn tại lâu dài vào dịch vụ có vòng đời độc lập với bản sao. Cơ sở dữ liệu giữ dữ liệu nghiệp vụ, kho phiên giữ trạng thái đăng nhập, object storage giữ tệp, cache tăng tốc dữ liệu có thể tạo lại, và hàng đợi tách công việc nền khỏi tiến trình nhận yêu cầu. Giữ dữ liệu tạm trong bản sao khi nó chỉ phục vụ bản sao đó và có thể mất an toàn. Cách phân định này cho phép nền tảng thay thế, mở rộng và tự phục hồi bản sao mà không làm mất trạng thái quan trọng của ứng dụng.
