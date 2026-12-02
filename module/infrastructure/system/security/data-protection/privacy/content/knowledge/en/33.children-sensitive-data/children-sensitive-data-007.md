# Sự đồng ý của phụ huynh

## 1. Vì sao sự đồng ý của phụ huynh cần được thiết kế riêng?

Trẻ em có thể chưa có đủ khả năng nhận biết hậu quả của việc chia sẻ thông tin, đặc biệt khi dữ liệu được phân tích trong thời gian dài, kết hợp với nguồn khác hoặc chuyển cho bên thứ ba. Ứng dụng học tập, trò chơi, dịch vụ chăm sóc sức khỏe, thiết bị thông minh và mạng xã hội có thể xử lý tên, hình ảnh, vị trí, hồ sơ học tập, lịch sử tương tác, thông tin sức khỏe hoặc dấu hiệu nhận diện thiết bị của trẻ.

Trong nhiều bối cảnh pháp lý, một số hoạt động xử lý dữ liệu trẻ em cần **sự đồng ý của cha, mẹ hoặc người giám hộ hợp pháp**. Tuy nhiên, việc bấm nút “Tôi là phụ huynh” chưa chứng minh người bấm có thẩm quyền đại diện. Và ngay cả khi người đại diện đã đồng ý hợp lệ, tổ chức vẫn phải thực hiện **giảm thiểu dữ liệu, giới hạn mục đích, bảo mật, lưu giữ/xóa phù hợp và tôn trọng quyền lợi của trẻ**.

Bài học thuộc chương **Trẻ em và dữ liệu nhạy cảm** của module **SECURITY_DATA_PROTECTION_PRIVACY**, gắn với việc bảo vệ quyền riêng tư suốt vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, minh bạch và quyền của chủ thể dữ liệu đến **Privacy by Design**, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

Sau bài học, người học có thể:

1. Phân biệt **sự đồng ý của phụ huynh/người giám hộ** với **sự tham gia, ý kiến và quyền của trẻ**, cũng như với các căn cứ xử lý khác.
2. Thiết kế thông báo và lựa chọn theo **từng mục đích**, phù hợp với người đại diện và trẻ ở các độ tuổi khác nhau.
3. Đánh giá cơ chế xác minh người đại diện sao cho đủ tin cậy mà **không thu thập quá mức** hồ sơ định danh.
4. Quản lý trạng thái đồng ý trong ứng dụng, API, SDK và bên xử lý; ghi bằng chứng, rút lại, thay đổi quyền đại diện và chuyển giai đoạn tuổi.
5. Kiểm thử các tình huống như chưa đồng ý, rút lại khi offline, đổi người giám hộ, thay đổi chính sách và dữ liệu đã gửi sang bên thứ ba.

## 2. Hiểu đúng các khái niệm

### 2.1. Sự đồng ý của phụ huynh là gì?

Trong bài này, **sự đồng ý của phụ huynh** là hành động chấp thuận của người có **thẩm quyền đại diện hợp pháp** cho một hoạt động xử lý dữ liệu của trẻ, ở những tình huống mà pháp luật và chính sách xử lý yêu cầu sự chấp thuận đó. Người có thẩm quyền có thể là cha, mẹ hoặc người giám hộ hợp pháp tùy hoàn cảnh; không nên giả định mọi người tự nhận là “phụ huynh” đều có quyền quyết định.

**Sự đồng ý hợp lệ** cần gắn với mục đích, thông tin được cung cấp, phạm vi dữ liệu, bên nhận, lựa chọn thực tế và cách ghi nhận theo quy định áp dụng. Việc một người đại diện được xác minh cho mục đích A không tự động cho phép sử dụng dữ liệu trẻ cho mục đích B.

### 2.2. Đồng ý của phụ huynh, ý kiến của trẻ và quyền của trẻ

| Khía cạnh | Nội dung cần xem xét | Sai lầm thường gặp |
| --- | --- | --- |
| **Người đại diện hợp pháp** | Ai có quyền thay mặt trẻ trong hoạt động xử lý được đề xuất? Quyền đó còn hiệu lực không? | Chỉ dựa vào ô “Tôi là cha/mẹ” hoặc email bất kỳ. |
| **Ý kiến của trẻ (assent)** | Có thể giải thích bằng ngôn ngữ phù hợp và ghi nhận ý muốn của trẻ ở mức độ thích hợp không? | Coi đồng ý của người lớn là lý do bỏ qua mọi phản đối của trẻ. |
| **Sự đồng ý của chính trẻ** | Theo độ tuổi, năng lực, loại xử lý và luật áp dụng, có trường hợp cần ý kiến/sự đồng ý của trẻ cùng với hoặc thay cho người đại diện. | Dùng một ngưỡng tuổi chung cho mọi quốc gia, mọi hoạt động xử lý. |
| **Quyền riêng tư của trẻ** | Quyền được biết, tiếp cận, sửa, xóa, phản đối hoặc các quyền khác theo quy định áp dụng, với cơ chế hỗ trợ phù hợp. | Cho phép người đại diện xem vô hạn mọi nội dung nhạy cảm của trẻ chỉ vì họ có một bản ghi consent. |
| **Lợi ích tốt nhất của trẻ** | Thiết kế cần giảm rủi ro, ưu tiên an toàn và khả năng phát triển của trẻ. | Xem sự đồng ý là giấy phép khai thác dữ liệu không giới hạn. |

**Assent** ở đây là sự tham gia/đồng thuận ở mức phù hợp của trẻ, không mặc nhiên là thuật ngữ pháp lý thay thế consent. Cần phân biệt rõ khi viết chính sách và đặc tả kỹ thuật.

### 2.3. Không có một ngưỡng tuổi phổ quát

Quy định về “trẻ em”, ngưỡng tuổi có thể tự đồng ý, trường hợp cần người đại diện, yêu cầu xác minh và thời điểm phải xin đồng ý lại **thay đổi theo quốc gia, loại dịch vụ và mục đích xử lý**. Một sản phẩm phục vụ nhiều thị trường không nên hard-code một mốc tuổi duy nhất rồi áp dụng toàn cầu.

Trước khi triển khai, đội pháp lý/quyền riêng tư cần xác định:

- Các thị trường và quy định áp dụng cho trẻ, người đại diện, dịch vụ trực tuyến, dữ liệu nhạy cảm và theo dõi hành vi.
- Khi nào phải có sự đồng ý của người đại diện, của chính trẻ, hoặc các điều kiện bổ sung.
- Căn cứ xử lý và nghĩa vụ riêng cho xử lý thiết yếu, an ninh, chăm sóc sức khỏe, dịch vụ giáo dục, marketing hoặc nghiên cứu.
- Trường hợp quyền đại diện có hạn chế, thay đổi hoặc phát sinh tranh chấp và quy trình xử lý an toàn.

Các ví dụ kỹ thuật trong bài dùng **chính sách giả định do hệ thống quản trị cung cấp**, không đưa ra ngưỡng tuổi hay kết luận pháp lý cho một quốc gia cụ thể.

## 3. Xác định mục đích và dữ liệu trước khi yêu cầu đồng ý

Không nên bắt đầu bằng câu hỏi “làm thế nào lấy được nút chấp thuận?”. Trước hết, hãy xác định **vì sao xử lý dữ liệu, cần trường gì, cần giữ bao lâu và có cách nào ít xâm phạm hơn**.

| Hoạt động giả định | Dữ liệu có thể cần | Câu hỏi quyền riêng tư trước khi xử lý |
| --- | --- | --- |
| Tạo tài khoản học tập | Mã học sinh, lớp/nhóm, thông tin liên hệ tối thiểu của người đại diện nếu cần | Có thật sự cần ngày sinh chính xác, ảnh hoặc địa chỉ nhà? |
| Gửi thông báo tiến độ học | Mã lớp, trạng thái bài tập và kênh liên hệ được chọn | Có thể gửi báo cáo tổng hợp thay vì hồ sơ hành vi chi tiết? |
| Hỗ trợ kỹ thuật | Loại thiết bị, phiên bản app, mã lỗi chuẩn hóa | Crash log có vô tình chứa bài làm, ảnh, vị trí hoặc tên trẻ không? |
| Cá nhân hóa nội dung | Trình độ theo nhóm, lựa chọn học tập phù hợp | Có cần hồ sơ hành vi dài hạn hoặc dữ liệu nhạy cảm không? |
| Phân tích sản phẩm tùy chọn | Số lượt dùng tính năng ở mức tổng hợp | Có thể đo ở mức nhóm và không dùng ID ổn định? |
| Quảng cáo/đo lường tiếp thị | ID hoặc sự kiện theo dõi, tương tác chiến dịch | Có phù hợp quy định và lợi ích trẻ không; có nên tránh hoàn toàn hoạt động này? |
| Chia sẻ dữ liệu với nhà nghiên cứu | Thống kê hoặc dữ liệu được giảm chi tiết | Có thật sự cần bản ghi từng trẻ; ai có khả năng tái định danh? |

**Sự đồng ý không tự làm cho một việc xử lý quá mức trở nên phù hợp.** Dù người đại diện đồng ý, tổ chức vẫn phải áp dụng giới hạn mục đích, giảm thiểu thu thập, bảo mật, thời hạn lưu giữ và những giới hạn riêng đối với dữ liệu trẻ em.

### 3.1. Consent không phải căn cứ duy nhất cho mọi thao tác

Tùy quy định áp dụng, một số hoạt động thật sự cần thiết để cung cấp dịch vụ, bảo mật tài khoản hoặc thực hiện nghĩa vụ có thể được xem xét theo căn cứ xử lý khác và các điều kiện tương ứng. Không tự “gộp” các hoạt động này vào sự đồng ý marketing, cũng không giả định sự đồng ý có thể thay thế mọi điều kiện pháp lý.

Nếu hệ thống dựa trên **consent cho một mục đích cụ thể**, việc từ chối hoặc rút lại phải có tác dụng thực tế đối với mục đích đó. Đối với xử lý dựa trên căn cứ khác, cần mô tả rõ và quản lý riêng, tránh thông báo sai rằng người dùng có thể tắt một hoạt động bắt buộc chỉ bằng công tắc marketing.

## 4. Thiết kế thông báo dễ hiểu cho phụ huynh và trẻ

### 4.1. Thông báo cho người đại diện

Một lời mời đồng ý nên giúp người đọc trả lời được:

1. **Ai** thu thập và chịu trách nhiệm xử lý dữ liệu?
2. Dữ liệu **nào** của trẻ được thu hoặc suy ra, kể cả thông tin từ thiết bị/SDK?
3. Dữ liệu được dùng vào **mục đích cụ thể nào** và mục đích nào là tùy chọn?
4. Có **bên xử lý hoặc bên nhận nào**, và dữ liệu có chuyển ra ngoài phạm vi tổ chức không?
5. Dữ liệu được **giữ bao lâu**, có thể bị liên kết/đánh giá tự động hay không?
6. Làm thế nào **từ chối, thay đổi, rút lại, xem hoặc yêu cầu xử lý dữ liệu** theo quyền áp dụng?
7. Trẻ có thể sử dụng những tính năng nào nếu không đồng ý cho mục đích tùy chọn?

Thông tin cần nổi bật, ngắn gọn, có liên kết đến giải thích đầy đủ. Một văn bản dài giấu mọi mục đích vào một ô “Tôi đồng ý tất cả” có thể không thể hiện lựa chọn rõ ràng, đặc biệt nếu các mục đích độc lập bị gộp và bị đặt ở trạng thái bật sẵn.

### 4.2. Giao diện minh họa theo mục đích

Ví dụ hiển thị cho người đại diện của một ứng dụng học tập giả lập:

> **Quản lý dữ liệu của trẻ trong ứng dụng học tập**  
> Chúng tôi dùng thông tin tối thiểu để quản lý tài khoản và lưu bài học của trẻ theo điều kiện dịch vụ và quy định áp dụng.  
> **Tùy chọn 1 — Thống kê sử dụng:** Gửi sự kiện đã giới hạn thuộc tính để đo tính năng nào được dùng. Tắt tùy chọn không ảnh hưởng việc học.  
> **Tùy chọn 2 — Gợi ý nội dung cá nhân hóa:** Dùng lịch sử bài học để đề xuất tài liệu phù hợp. Nếu tắt, trẻ vẫn xem nội dung chung.  
> Bạn có thể xem lại hoặc rút lại các tùy chọn này trong phần Quyền riêng tư của tài khoản, theo quy trình áp dụng.

Ví dụ trên là **mẫu nội dung sản phẩm**, không phải mẫu pháp lý dùng nguyên văn trong mọi thị trường. Khi triển khai cần điều chỉnh tuổi, mục đích, bên nhận, các quyền và căn cứ xử lý thực tế. Nút đồng ý nên có phương án từ chối dễ nhận thấy, không bị đánh lừa bằng màu sắc hoặc nhiều bước gây khó khăn.

### 4.3. Thông báo phù hợp với độ tuổi của trẻ

Với trẻ có thể đọc hiểu, nên có lời giải thích riêng: “Ứng dụng có thể ghi lại lần con mở bài học để xem tính năng nào có ích. Con có thể nhờ người lớn xem hoặc thay đổi lựa chọn.” Sử dụng câu ngắn, hình minh họa dễ hiểu, giải thích tác động thực tế và cung cấp cách đặt câu hỏi.

Không dùng sự đồng ý của người lớn để hợp thức hóa giao diện gây áp lực hoặc khuyến khích trẻ chia sẻ dữ liệu nhạy cảm. Trẻ có thể cần một lộ trình để bày tỏ không đồng ý hoặc cần hỗ trợ, ngay cả khi quyền quyết định pháp lý thuộc người đại diện trong một bối cảnh cụ thể.

## 5. Xác minh người đại diện: đủ tin cậy và ít dữ liệu nhất

Một email xác nhận hoặc mã OTP gửi tới địa chỉ do người dùng tự nhập có thể chứng minh **người đó kiểm soát kênh liên hệ**, nhưng **không tự chứng minh** họ là cha/mẹ hoặc người giám hộ hợp pháp. Mặt khác, yêu cầu ảnh giấy tờ tùy thân của tất cả phụ huynh có thể tạo ra một kho dữ liệu định danh rất nhạy cảm không cần thiết.

### 5.1. Quy trình đánh giá mức xác minh

| Mức và cơ chế minh họa | Có thể chứng minh gì? | Giới hạn phải cân nhắc |
| --- | --- | --- |
| Khai báo quan hệ trên biểu mẫu | Người gửi **tự tuyên bố** có thẩm quyền | Không đủ với những tình huống cần xác thực mạnh; có thể khai báo sai. |
| Xác nhận email/OTP | Quyền kiểm soát kênh liên hệ tại thời điểm xác nhận | Không xác nhận quan hệ pháp lý với trẻ. |
| Tài khoản người đại diện đã xác minh bằng quy trình đáng tin cậy | Có thể hỗ trợ xác minh danh tính/quan hệ tùy quy trình ban đầu | Phải đánh giá mức tin cậy, tính cập nhật và phạm vi thẩm quyền. |
| Xác nhận qua hồ sơ của cơ sở có thẩm quyền hoặc bên xác minh thích hợp | Có thể hỗ trợ xác minh quan hệ theo nguồn dữ liệu hợp lệ | Không tự động cho phép dùng hồ sơ vào mục đích khác; cần giới hạn chia sẻ. |
| Kiểm tra giấy tờ trong trường hợp rủi ro cao hoặc tranh chấp | Có thể bổ sung bằng chứng về danh tính, quan hệ hoặc quyết định giám hộ | Tăng rủi ro thu thập hồ sơ nhạy cảm; cần cơ chế bảo vệ và xóa phù hợp. |

Không có một phương pháp xác minh phù hợp mọi trường hợp. Mức đảm bảo cần tương xứng với **tính nhạy cảm, loại dịch vụ, hậu quả nếu giả mạo quyền và nghĩa vụ cụ thể**. Ví dụ đổi cài đặt phân tích học tập có thể khác việc cấp quyền chia sẻ dữ liệu sức khỏe dài hạn cho bên thứ ba.

### 5.2. Giảm thiểu dữ liệu trong khâu xác minh

- Ưu tiên lưu **kết quả xác minh và mức đảm bảo** thay vì giữ bản sao giấy tờ gốc nếu không cần.
- Hạn chế truy cập bằng vai trò phù hợp, tách thông tin định danh khỏi hồ sơ analytics và kiểm toán mọi thao tác nhạy cảm.
- Có thời hạn lưu riêng cho dữ liệu xác minh và bằng chứng đồng ý; không mặc định lưu vô thời hạn.
- Không cho nhân viên hỗ trợ tùy ý gửi lại hồ sơ giấy tờ của trẻ/người đại diện qua chat hoặc email.
- Xem xét tình huống **người giám hộ thay đổi, mất quyền đại diện, tranh chấp hoặc yêu cầu bảo vệ an toàn**; quy trình hỗ trợ có thể cần người chịu trách nhiệm xử lý riêng.

### 5.3. Xử lý khi có tranh chấp hoặc lo ngại an toàn

Không giả định “người có email đầu tiên” có quyền kiểm soát vĩnh viễn. Quyền của cha/mẹ, người giám hộ hoặc người được giao chăm sóc có thể khác nhau theo tình huống và quy định áp dụng. Khi có dấu hiệu tranh chấp, giả mạo, quấy rối hoặc nguy cơ gây hại cho trẻ, cần **giới hạn truy cập/tiết lộ nhạy cảm và chuyển cho quy trình kiểm tra có thẩm quyền**.

Đặc biệt, không mặc nhiên chia sẻ mọi nội dung sức khỏe, vị trí hoặc liên lạc riêng tư của trẻ cho bất kỳ tài khoản nào có nhãn “phụ huynh”. Cơ chế thực hiện quyền phải xét lợi ích của trẻ, thẩm quyền thực tế và yêu cầu bảo vệ an toàn.

## 6. Vòng đời của sự đồng ý

Sự đồng ý là **một trạng thái có thể thay đổi**, gắn với người đại diện được xác minh, trẻ, mục đích, phiên bản thông báo và thời điểm. Hệ thống cần xử lý không chỉ việc “bật” mà cả **chưa quyết định, từ chối, rút lại, hết hiệu lực, thay đổi chính sách và chuyển quyền quyết định**.

~~~mermaid
flowchart TD
    A[Phân loại mục đích và chính sách theo thị trường] --> B[Hiển thị thông báo phù hợp]
    B --> C{Cần đồng ý đại diện?}
    C -- Có --> D[Kiểm tra danh tính và thẩm quyền đại diện]
    D --> E{Thẩm quyền hợp lệ?}
    E -- Không hoặc chưa rõ --> Z[Không bật xử lý cần consent; hỗ trợ bổ sung]
    E -- Có --> F[Thu lựa chọn riêng theo mục đích]
    C -- Không --> G[Xác định cơ chế hợp lệ khác hoặc đồng ý của chủ thể]
    F --> H[Đối chiếu chính sách; ghi bằng chứng]
    G --> H
    H --> I[Thực thi chính sách trong API, SDK và pipeline]
    I --> J[Theo dõi rút lại, hết hiệu lực, tuổi và quyền đại diện]
    J --> K{Có thay đổi cần đánh giá lại?}
    K -- Có --> B
    K -- Không --> I
~~~

### 6.1. Trạng thái cần mô hình hóa

| Trạng thái | Ý nghĩa | Hành vi với mục đích phụ thuộc consent |
| --- | --- | --- |
| **UNKNOWN** | Chưa xác nhận có bản đồng ý hợp lệ | Không bắt đầu xử lý dựa trên consent đó. |
| **PENDING_VERIFICATION** | Đã có yêu cầu nhưng chưa xác minh thẩm quyền | Chưa bật mục đích cần sự đồng ý đã xác minh. |
| **DENIED** | Người có quyền đã từ chối | Không xử lý cho mục đích đó. |
| **GRANTED** | Đã có bằng chứng phù hợp, đúng mục đích/phiên bản và còn hiệu lực | Chỉ xử lý trong phạm vi được chấp thuận. |
| **WITHDRAWN** | Đã rút lại sự đồng ý | Dừng xử lý dựa trên consent đó; thực hiện các hệ quả tiếp theo theo chính sách/quy định. |
| **EXPIRED / REVIEW_REQUIRED** | Điều kiện hoặc thẩm quyền thay đổi, cần đánh giá lại | Không tiếp tục dựa vào bản đồng ý không còn đủ hiệu lực. |

Một bản ghi trạng thái “GRANTED” không thể được dùng vô điều kiện: phải xét **mục đích, phạm vi dữ liệu, người đại diện, thời điểm, điều kiện áp dụng và phiên bản thông tin đã được chấp thuận**.

### 6.2. Từ chối và rút lại

Với mục đích tùy chọn, từ chối không nên vô lý chặn những tính năng không phụ thuộc mục đích đó. Nên cho phép người đại diện xem và điều chỉnh lựa chọn qua cùng một đường dễ tìm, với cơ chế xác minh thích hợp.

Khi rút lại, hệ thống cần kiểm soát các bản sao: **mobile queue, SDK, event bus, backend, data warehouse, vendor và export**. Việc dừng gửi sự kiện mới không tự xóa dữ liệu đã gửi. Cần xem dữ liệu đã thu có phải xóa, ẩn, ngừng sử dụng hoặc giữ theo căn cứ khác được áp dụng hợp lệ hay không. Không hứa “xóa hoàn toàn ngay lập tức” nếu kiến trúc và nghĩa vụ chưa cho phép.

### 6.3. Thay đổi mục đích, bên nhận hoặc chính sách

Một bản đồng ý dùng dữ liệu để **cá nhân hóa học tập** không tự mở rộng sang **chia sẻ với nhà quảng cáo** hoặc **huấn luyện mô hình mới**. Khi mục đích hoặc thông tin quan trọng thay đổi, cần đánh giá xem có phải cung cấp thông báo mới và xin lại sự đồng ý phù hợp hay không; xử lý thay đổi theo quy định áp dụng.

### 6.4. Trẻ lớn lên và thay đổi người đại diện

Đến giai đoạn pháp luật cho phép trẻ tự quyết định đối với một số xử lý, hệ thống phải có cơ chế **xem xét lại ai là chủ thể có quyền quyết định**, truyền đạt thông tin phù hợp và điều chỉnh luồng lựa chọn. Không mặc định sự đồng ý cũ của phụ huynh có hiệu lực vô thời hạn hoặc tự động chuyển thành sự đồng ý của trẻ.

Trường hợp người đại diện mất thẩm quyền, cần cập nhật quan hệ được xác minh, quyền truy cập và quyền nhận thông báo. Các thay đổi nên có dấu vết kiểm toán được bảo vệ nhưng không làm lộ thêm thông tin nhạy cảm của trẻ.

## 7. Thiết kế consent receipt và dữ liệu bằng chứng

**Consent receipt** là bản ghi chứng minh ai đã đồng ý, khi nào, cho mục đích và phạm vi gì, với nội dung thông báo nào và bằng phương thức nào. Có bằng chứng phù hợp giúp xử lý tranh chấp, quyền dữ liệu và kiểm toán; tuy nhiên không vì cần bằng chứng mà thu thập bản chụp toàn bộ giấy tờ của gia đình trong mọi trường hợp.

### 7.1. Những trường nên cân nhắc

| Trường logic | Ví dụ giả lập | Lý do |
| --- | --- | --- |
| **child_ref** | child-token-42 | Mã nội bộ có kiểm soát; tránh email/họ tên ở event công khai. |
| **guardian_ref** | guardian-token-9 | Liên kết tới người đại diện đã kiểm tra qua hệ thống quản trị riêng. |
| **authority_check_ref** | verify-record-301 | Trỏ đến bằng chứng xác minh thẩm quyền, không lưu giấy tờ gốc vào event. |
| **purpose_id** | optional_learning_analytics | Mục đích cụ thể có danh mục và owner. |
| **notice_version** | notice-2026-11-v2 | Xác định nội dung thực sự được cung cấp khi lựa chọn. |
| **decision** | GRANTED / DENIED / WITHDRAWN | Ghi hành động rõ ràng, không suy từ việc mở màn hình. |
| **recorded_at** | Timestamp UTC | Đối chiếu thời điểm quyết định và xử lý. |
| **verification_level** | mức đã kiểm tra theo chính sách | Cho biết điều kiện xác minh phù hợp mà không phơi lộ hồ sơ định danh. |
| **market / policy_version** | policy-VN-example-v1 | Xác định quy tắc được áp dụng tại thời điểm đó. |
| **source / evidence_ref** | parental-portal, proof-token | Phục vụ kiểm toán qua kênh đã được cấp quyền. |

Ví dụ **dữ liệu hoàn toàn giả lập**:

~~~json
{
  "consent_event_id": "ce-example-1001",
  "child_ref": "child-token-42",
  "guardian_ref": "guardian-token-9",
  "authority_check_ref": "verify-record-301",
  "purpose_id": "optional_learning_analytics",
  "notice_version": "notice-2026-11-v2",
  "policy_version": "policy-example-v1",
  "decision": "GRANTED",
  "recorded_at": "2026-11-30T03:00:00Z",
  "source": "parental-portal"
}
~~~

Trong hệ thống thật, các mã liên kết vẫn có thể là dữ liệu cá nhân; phải phân quyền, bảo vệ và giới hạn lưu giữ. Nếu sử dụng lịch sử sự kiện không thể sửa trực tiếp để kiểm toán, cần **thêm sự kiện mới** khi rút lại hoặc thay đổi lựa chọn, đồng thời có cơ chế cập nhật trạng thái hiệu lực cho các dịch vụ. Lịch sử audit không được dùng để tiếp tục xử lý mục đích đã bị rút lại.

### 7.2. Tách bằng chứng khỏi dữ liệu phân tích

Sơ đồ đơn giản:

~~~text
Hồ sơ người đại diện và xác minh ──> Consent service / audit bảo vệ
                                            │
                             Trạng thái mục đích đang hiệu lực
                                            │
                                      API / Mobile SDK
                                            │
                      Chỉ event và thuộc tính đã được cho phép
                                            │
                                      Kho phân tích
~~~

Hệ thống analytics không cần bản scan giấy tờ, địa chỉ nhà hay toàn bộ lịch sử tranh chấp giám hộ. Những chi tiết đó chỉ nên được quản lý ở nơi thực sự có nhiệm vụ xử lý, với người truy cập và thời hạn phù hợp.

## 8. Triển khai kiểm tra sự đồng ý tại API và SDK

### 8.1. Nguyên tắc fail closed cho mục đích cần consent

Nếu một hoạt động **phải dựa trên sự đồng ý của người đại diện đã xác minh**, hãy coi trạng thái chưa rõ, bản ghi sai mục đích, hết hiệu lực hoặc chưa có bằng chứng đạt yêu cầu là **chưa được phép xử lý**. Điều này không có nghĩa phải chặn mọi thao tác cần thiết theo căn cứ xử lý khác; mỗi mục đích phải được phân loại trước trong chính sách.

Ví dụ mã TypeScript sau giả định consent service trả một bản ghi hiệu lực đã được xác minh từ nguồn tin cậy. Tất cả ngưỡng tuổi, thị trường và cách xác minh được cấu hình bên ngoài theo chính sách đã phê duyệt:

~~~typescript
type ConsentStatus =
  | "UNKNOWN"
  | "PENDING_VERIFICATION"
  | "DENIED"
  | "GRANTED"
  | "WITHDRAWN"
  | "REVIEW_REQUIRED";

type ConsentRecord = {
  childRef: string;
  purposeId: string;
  noticeVersion: string;
  policyVersion: string;
  status: ConsentStatus;
  guardianAuthorityVerified: boolean;
  validUntil?: number;
};

type RequiredConsentPolicy = {
  purposeId: string;
  noticeVersion: string;
  policyVersion: string;
};

function mayProcessForConsentPurpose(
  record: ConsentRecord | null,
  childRef: string,
  policy: RequiredConsentPolicy,
  nowMs: number
): boolean {
  if (!record) return false;
  if (record.childRef !== childRef) return false;
  if (record.purposeId !== policy.purposeId) return false;
  if (record.noticeVersion !== policy.noticeVersion) return false;
  if (record.policyVersion !== policy.policyVersion) return false;
  if (record.status !== "GRANTED") return false;
  if (!record.guardianAuthorityVerified) return false;
  if (record.validUntil !== undefined && nowMs >= record.validUntil) {
    return false;
  }
  return true;
}

// Dữ liệu đến từ consent service nội bộ, đã được phân quyền.
// Không lấy guardianAuthorityVerified hoặc status từ request của client.
~~~

**Giới hạn quan trọng:** Mã này chỉ minh họa **cổng kiểm tra cho một mục đích đã được xác định phải có consent đại diện**. Nó không xác minh danh tính hay thẩm quyền, không quyết định khi nào cần consent theo pháp luật, không lưu bằng chứng và không xử lý đầy đủ việc thu hồi trên hệ thống phân tán. Việc yêu cầu noticeVersion khớp hoàn toàn là chính sách nghiêm ngặt nhằm minh họa; trong sản phẩm thật, việc một phiên bản thay đổi có bắt buộc xin lại đồng ý hay không phải được quyết định theo mức thay đổi và quy định áp dụng.

### 8.2. Đừng tin trạng thái từ client

Trường hợp sai:

~~~text
POST /track-child
X-Guardian-Approved: true
body: { childId: "...", activity: "..." }
~~~

Header hoặc cờ do ứng dụng tự gửi **không phải bằng chứng đồng ý**. Server cần tra cứu trạng thái tin cậy, xác định đúng trẻ và mục đích, kiểm tra thời hạn và thẩm quyền liên quan, đồng thời giới hạn event schema. Không cấp phép nhờ một biến được lưu tùy ý trên thiết bị hoặc thông số query.

### 8.3. Trạng thái thay đổi khi thiết bị offline

Một ứng dụng có thể queue sự kiện analytics khi offline rồi gửi sau. Nếu người đại diện rút lại đồng ý lúc thiết bị khác đang trực tuyến, các sự kiện cũ không được tự động gửi chỉ vì client chưa biết thay đổi.

Thiết kế cần có:

- Chặn thu thập mục đích tùy chọn khi chưa có trạng thái hợp lệ.
- Phân loại và giới hạn thời gian lưu queue theo mục đích; xóa sự kiện đang chờ gửi theo chính sách rút lại.
- **Kiểm tra lại ở server** khi nhận batch, vì client có thể lỗi thời hoặc bị can thiệp.
- Cơ chế cập nhật/thu hồi trạng thái tới nhiều thiết bị và nhà cung cấp, với cách xử lý race condition.
- Phân biệt sự kiện đã gửi trước khi rút lại và sự kiện cố gửi sau khi rút lại; xử lý dữ liệu lịch sử theo quy định/quy trình áp dụng.

Nếu consent service tạm thời không truy cập được, hệ thống phải có chính sách xác định rõ cho **hoạt động phụ thuộc consent**; không tự động chuyển sang “đã đồng ý” để tránh gián đoạn analytics.

## 9. Xử lý theo nhóm dữ liệu và mục đích

### 9.1. Dữ liệu sức khỏe, vị trí và dữ liệu đặc biệt nhạy cảm

Dữ liệu sức khỏe, vị trí chính xác, hình ảnh riêng tư, thông tin gia đình và một số loại dữ liệu trẻ em có thể gây tổn hại lớn khi bị rò rỉ. Có thể cần điều kiện bảo vệ và căn cứ xử lý bổ sung ngoài sự đồng ý đại diện. Trước khi thu thập, hãy hỏi liệu **bản tổng hợp hoặc độ chính xác thấp hơn** có đủ cho mục đích không.

Ví dụ một ứng dụng gợi ý vận động không nhất thiết cần lưu GPS chính xác của trẻ liên tục nếu mục tiêu chỉ là tính số phút vận động. Sự đồng ý với tính năng bản đồ không tự cho phép chuyển lịch sử GPS sang đối tác quảng cáo.

### 9.2. Dữ liệu học tập và nền tảng giáo dục

Học bạ, bài làm, đánh giá học tập, nội dung trao đổi với giáo viên hoặc dấu hiệu khó khăn của trẻ có thể rất riêng tư. Khi cơ sở giáo dục, phụ huynh và nhà cung cấp cùng tham gia, cần xác định **vai trò và trách nhiệm của từng bên**, không suy ra rằng tài khoản của giáo viên hoặc nhà trường mặc nhiên có quyền chấp thuận cho mọi hoạt động marketing, profiling hay chia sẻ.

Giải thích rõ việc nào cần cho chương trình học và việc nào là tính năng tùy chọn. Giới hạn quyền của từng vai trò: trẻ, người đại diện, giáo viên, hỗ trợ kỹ thuật và quản trị. Những bản xuất thống kê cần tránh nhóm quá nhỏ có thể tiết lộ kết quả của một học sinh.

### 9.3. Truyền thông, ảnh và nội dung do trẻ tạo

Ảnh, video, giọng nói, nội dung chat, bài đăng và metadata (thời gian, vị trí, tên tệp) có thể có rủi ro lan truyền hoặc khó thu hồi sau khi công bố. Cần phân biệt rõ việc **lưu nội dung để cung cấp tính năng** với **công khai, chia sẻ rộng hoặc dùng để huấn luyện mô hình**.

Ngay cả khi người đại diện đồng ý cho một hoạt động, nên có biện pháp bảo vệ riêng đối với công bố công khai, khả năng tìm kiếm, gợi ý kết bạn, tải xuống hoặc liên kết từ bên ngoài. Không dựa chỉ vào một checkbox chung cho các mục đích có mức độ ảnh hưởng rất khác nhau.

### 9.4. Analytics, quảng cáo và profiling

Theo dõi dài hạn qua thiết bị hoặc nền tảng có thể tạo hồ sơ chi tiết của trẻ. Khi đánh giá mục đích này, cần xem quy định hạn chế quảng cáo nhắm mục tiêu, theo dõi hoặc xây hồ sơ trẻ em tại thị trường liên quan. Không dùng điểm thưởng, tiến độ học hay cơ chế gây áp lực để thúc ép trẻ hoặc người đại diện chấp thuận việc xử lý tùy chọn.

Việc dùng SDK bên thứ ba phải được kiểm kê: SDK có thu ID, IP, dấu hiệu thiết bị, sự kiện khi khởi tạo hoặc dữ liệu trước khi có lựa chọn không? Nếu có, chỉ đặt nút consent ở giao diện mà không cấu hình SDK tương ứng sẽ không đạt mục tiêu kỹ thuật.

## 10. Chia sẻ cho bên xử lý và kiểm soát vòng đời

Người đại diện có thể đồng ý cho một mục đích cụ thể nhưng không nhất thiết đồng ý cho **mọi nhà cung cấp, mọi mục đích tiếp theo và mọi thời hạn lưu giữ**. Cần xây dựng bản đồ luồng dữ liệu:

~~~mermaid
flowchart TD
    A[Trẻ dùng dịch vụ] --> B[Ứng dụng / API]
    C[Người đại diện và lựa chọn đã xác minh] --> D[Consent service]
    D --> B
    B --> E[Kho dữ liệu nghiệp vụ]
    B --> F[Analytics có kiểm soát]
    B --> G[Bên xử lý theo mục đích]
    E --> H[Truy cập, chỉnh sửa, xóa]
    F --> H
    G --> H
    I[Thay đổi consent, quyền, độ tuổi] --> D
    D --> J[Thông báo và thực thi thay đổi]
    J --> E
    J --> F
    J --> G
~~~

Với mỗi điểm đến, xác định loại dữ liệu, mục đích, quyền truy cập, vị trí xử lý, trách nhiệm bên nhận, thời hạn lưu và cách xóa. Hạn chế sao chép dữ liệu của trẻ sang môi trường kiểm thử, log, dashboard, ticket hoặc công cụ hỗ trợ không cần thiết.

### 10.1. Quyền của chủ thể dữ liệu và người đại diện

Quy trình yêu cầu dữ liệu cần xác minh người yêu cầu có thẩm quyền thực hiện quyền tương ứng. Không mặc nhiên cho mọi tài khoản gắn nhãn người đại diện tải toàn bộ nội dung cá nhân của trẻ. Một yêu cầu hợp lệ có thể liên quan đến **xem, chỉnh sửa, xóa, hạn chế sử dụng, rút lại đồng ý hoặc các quyền khác** tùy quy định.

Đối với dữ liệu đã chia sẻ cho nhà cung cấp, cần cơ chế chuyển yêu cầu theo hợp đồng và theo dõi tình trạng xử lý. Nếu một số dữ liệu buộc phải giữ theo nghĩa vụ khác, phải phân loại, giới hạn việc sử dụng tiếp và giải thích phù hợp; không nói sai rằng mọi dữ liệu đã biến mất ngay lập tức.

### 10.2. Log, bằng chứng và thời hạn lưu

Hệ thống consent cần đủ bằng chứng để chứng minh quyết định nhưng không nên ghi vào log **ảnh giấy tờ, ngày sinh đầy đủ, mã định danh, thông tin sức khỏe hoặc mã xác thực**. Audit có thể ghi mã yêu cầu, hành động, người thực hiện được kiểm soát, kết quả và thời điểm. Phân quyền rõ giữa nhân viên hỗ trợ, nhà phát triển, bộ phận quyền riêng tư và kiểm toán.

Thiết kế **retention riêng** cho hồ sơ dịch vụ, dữ liệu analytics tùy chọn, bản ghi xác minh và bằng chứng consent, sau đó rà soát backup, archive, export và dữ liệu tại bên thứ ba. Thời hạn không nên chỉ dựa trên một con số mặc định cho mọi loại dữ liệu.

## 11. Rủi ro vận hành và lỗi triển khai thường gặp

| Lỗi | Vì sao có vấn đề | Cách xử lý |
| --- | --- | --- |
| Checkbox “Tôi là phụ huynh” là bước xác minh duy nhất | Người tự khai có thể không có thẩm quyền | Chọn cách xác minh tương xứng với pháp luật và mức rủi ro. |
| Một nút “Đồng ý mọi thứ” bao gồm học tập, quảng cáo và chia sẻ nghiên cứu | Không thể hiện lựa chọn cụ thể cho mục đích độc lập | Tách mục đích, hiển thị tác động và lựa chọn rõ ràng. |
| SDK analytics tự gửi trước màn hình consent | Dữ liệu đã được thu trước khi có căn cứ phù hợp | Cấu hình chặn ở nguồn, kiểm tra cold start/network, chỉ bật theo chính sách. |
| Client gửi cờ approved = true và backend tin luôn | Có thể giả mạo hoặc dùng trạng thái cũ | Kiểm tra từ consent service tin cậy với purpose, phiên bản và thẩm quyền. |
| Rút lại chỉ tắt UI, queue vẫn gửi sự kiện | Dữ liệu tiếp tục truyền sau thay đổi lựa chọn | Dọn/chặn queue và kiểm tra lại ở server, vendor. |
| Người đại diện cũ còn xem hồ sơ sau thay đổi giám hộ | Truy cập sai thẩm quyền, tăng nguy cơ cho trẻ | Quản lý quan hệ và quy trình xử lý thay đổi/tranh chấp. |
| Consent cũ được dùng cho tính năng mới | Mở rộng mục đích ngoài phạm vi quyết định | Đánh giá thay đổi, thông báo và xin lại khi được yêu cầu. |
| Trẻ lớn lên nhưng hệ thống không đánh giá lại | Quyền quyết định có thể thay đổi theo luật áp dụng | Thiết kế chuyển trạng thái theo chính sách thị trường. |
| Nhân viên xuất toàn bộ chứng minh người giám hộ để làm báo cáo | Nhân bản dữ liệu nhạy cảm không cần thiết | Dùng kết quả xác minh và số liệu tổng hợp, kiểm soát truy cập. |
| Xóa bản ghi chính nhưng còn dữ liệu tại vendor | Không xử lý đầy đủ vòng đời và yêu cầu dữ liệu | Theo dõi yêu cầu tới nơi nhận và chính sách bản sao. |

## 12. Kiểm thử bằng dữ liệu giả lập

Không sử dụng hồ sơ thật của trẻ hoặc giấy tờ thật của phụ huynh để “thử” khả năng từ chối hay vượt quyền. Tạo bộ fixture giả lập, tài khoản thử với vai trò trẻ/người đại diện và các trạng thái khác nhau, cùng một dịch vụ analytics thử có thể quan sát luồng gửi.

### 12.1. Ma trận kiểm thử quan trọng

| Kịch bản | Điều kiện mô phỏng | Kết quả mong đợi |
| --- | --- | --- |
| Chưa có đồng ý | Trẻ tạo tài khoản thử; mục đích analytics yêu cầu consent | Mục đích analytics không được bật trước khi có quyết định hợp lệ. |
| Người xác minh chưa hoàn tất | Một người khai là phụ huynh nhưng còn PENDING_VERIFICATION | Không cấp quyền quyết định cho mục đích cần xác minh. |
| Đồng ý cho A, từ chối B | Người đại diện chỉ bật cá nhân hóa, tắt marketing | B chỉ được xử lý cho A trong phạm vi được phép; B vẫn bị chặn. |
| Đồng ý nhưng sai phiên bản mục đích | Policy đã thay đổi quan trọng và yêu cầu đánh giá/xin lại | Không dùng nhầm bản ghi cũ cho mục đích mới. |
| Rút lại khi thiết bị offline | Queue giữ sự kiện tùy chọn, người đại diện rút lại | Không gửi tiếp sự kiện bị chặn khi kết nối lại. |
| Client giả mạo cờ consent | Gửi approved = true trong request | Server không chấp nhận cờ chưa được xác minh. |
| Thay đổi quyền đại diện | Guardian cũ mất thẩm quyền, tài khoản thử mới có quyền | Guardian cũ không xem/đổi consent ngoài phạm vi hợp lệ. |
| Chuyển giai đoạn tuổi | Trẻ đến mốc quyền quyết định thay đổi theo policy giả lập | Hệ thống chuyển luồng và đánh giá lại theo cấu hình chính sách. |
| Chia sẻ bên thứ ba | Thêm SDK hoặc đối tác mới cho mục đích tùy chọn | Có đánh giá phạm vi, điều kiện chia sẻ và thay đổi consent nếu cần. |
| Quyền xem/xóa dữ liệu | Người đại diện/thực thể có thẩm quyền gửi yêu cầu | Xác minh quyền, xử lý bản chính và bên nhận phù hợp, ghi bằng chứng. |
| Tranh chấp quyền đại diện | Hai tài khoản đưa thông tin thẩm quyền mâu thuẫn | Không tự ý tiết lộ dữ liệu nhạy cảm; chuyển quy trình xác minh riêng. |
| Phục hồi hệ thống | Khôi phục từ backup hoặc cache có consent cũ | Trạng thái mới/thu hồi được áp dụng, không tự động bật mục đích cũ. |

### 12.2. Kiểm thử từ mobile đến backend và vendor

1. **Frontend:** kiểm tra thông báo rõ mục đích, trạng thái không bật sẵn, từ chối và rút lại dễ thao tác, lời giải thích phù hợp với độ tuổi.
2. **Consent service:** thử xác minh vai trò, phạm vi và phiên bản; kiểm tra quyền với trạng thái chưa rõ hoặc sai thẩm quyền.
3. **API nghiệp vụ:** xác minh server không tin cờ consent từ client và không cho xử lý mục đích bị từ chối.
4. **Mobile SDK / queue:** quan sát network của bản build thử tại cold start, offline, opt-out và khi đăng xuất.
5. **Data pipeline:** xác minh event không được đẩy tới warehouse, export hoặc vendor ngoài phạm vi quyền.
6. **Retention/quyền dữ liệu:** kiểm tra đường dừng xử lý, cập nhật và xóa theo quy trình áp dụng.

Khi ghi bằng chứng, ưu tiên trạng thái pass/fail, định danh thử, tên sự kiện, policy version và cấu hình; không chép hồ sơ gia đình, giấy tờ hay nội dung nhạy cảm vào ticket.

## 13. Ba tình huống cần quyết định

### Tình huống A — Nền tảng học tập muốn mở analytics

Một ứng dụng học tập cần biết bài học nào gây lỗi và muốn thống kê hành vi để ưu tiên sản phẩm. Nhà phát triển đề xuất gửi **email của trẻ + toàn bộ lần nhấn màn hình** sang SDK bên ngoài ngay khi cài đặt.

**Phân tích:** Cần phân biệt telemetry vận hành tối thiểu với analytics tùy chọn. Câu hỏi hiệu năng có thể được trả lời bằng mã lỗi, mã bài học được kiểm soát, phiên bản app và số liệu tổng hợp. Không nên gửi email và chuỗi hành vi chi tiết chỉ vì SDK hỗ trợ. Mục đích tùy chọn phải được đánh giá riêng về căn cứ xử lý, sự đồng ý phù hợp, bên nhận và retention.

### Tình huống B — Người đại diện cho phép chia sẻ ảnh cho lớp học

Phụ huynh đồng ý để giáo viên xem ảnh hoạt động trong nhóm lớp. Sau đó nhóm phát triển muốn đăng cùng ảnh lên trang marketing công khai.

**Phân tích:** Phạm vi người nhận và mục đích đã thay đổi đáng kể. Đồng ý chia sẻ **trong lớp** không tự mở rộng thành **công khai cho marketing**. Cần xem lại điều kiện xử lý, sự tham gia của trẻ, hạn chế công khai, lựa chọn và quyền thu hồi theo quy định.

### Tình huống C — Người giám hộ cũ yêu cầu bản sao lịch sử riêng tư

Sau khi quan hệ chăm sóc thay đổi, một tài khoản từng được xác minh là người giám hộ gửi yêu cầu tải **toàn bộ trò chuyện và nhật ký vị trí** của trẻ.

**Phân tích:** Không tự động chấp nhận vì tài khoản từng có consent hợp lệ. Cần xác minh thẩm quyền **hiện tại**, loại dữ liệu, quyền tương ứng, nguy cơ an toàn và cách xử lý tranh chấp. Có thể phải giới hạn tiết lộ và chuyển yêu cầu cho quy trình hỗ trợ chuyên trách.

## 14. Checklist triển khai

Trước khi ra mắt chức năng xử lý dữ liệu trẻ em cần sự đồng ý của người đại diện:

- [ ] Đã xác định thị trường áp dụng, độ tuổi, quy định, mục đích và khi nào cần sự đồng ý từ ai.
- [ ] Có phân loại căn cứ xử lý; không dùng consent chung cho mọi thao tác của hệ thống.
- [ ] Thu thập dữ liệu tối thiểu; các mục đích tùy chọn không bị gộp cưỡng ép với chức năng thiết yếu.
- [ ] Thông báo cho người đại diện rõ dữ liệu, bên nhận, mục đích, thời hạn, quyền và cách rút lại.
- [ ] Có giải thích phù hợp độ tuổi và kênh để trẻ bày tỏ ý kiến/yêu cầu hỗ trợ.
- [ ] Quy trình xác minh người đại diện phù hợp mức rủi ro, hạn chế dữ liệu giấy tờ thu thập.
- [ ] Có xử lý thay đổi, mất hiệu lực hoặc tranh chấp thẩm quyền giám hộ.
- [ ] Consent receipt lưu đúng mục đích, phiên bản, thời điểm, quyết định và tham chiếu bằng chứng.
- [ ] API/SDK kiểm tra trạng thái tin cậy; default deny cho mục đích phụ thuộc consent nhưng trạng thái không hợp lệ.
- [ ] Rút lại có hiệu lực với thu thập mới, queue, backend, vendor và dữ liệu lịch sử theo quy trình áp dụng.
- [ ] Có cơ chế đánh giá lại khi thay đổi mục đích, thông báo, luật áp dụng hoặc giai đoạn tuổi.
- [ ] Xác định retention và xóa cho hồ sơ, bằng chứng consent, bản sao, backup và bên thứ ba.
- [ ] Quyền truy cập và xuất dữ liệu của trẻ/cha mẹ/người giám hộ được giới hạn đúng thẩm quyền.
- [ ] Có kiểm thử bằng dữ liệu giả lập cho chưa đồng ý, từ chối, rút lại, offline, tranh chấp, đổi tuổi và khôi phục backup.
- [ ] Đánh giá tác động quyền riêng tư khi quy mô, loại dữ liệu hoặc mục đích tạo rủi ro cao và quy định yêu cầu.

## 15. Câu hỏi tự kiểm tra

1. Vì sao OTP gửi tới email do người dùng tự nhập chưa đủ để chứng minh họ có quyền đại diện cho trẻ?
2. Người đại diện đã đồng ý cho thống kê học tập. Có thể dùng lịch sử học để cá nhân hóa quảng cáo không?
3. Khi rút lại consent, vì sao việc chỉ xóa sự kiện trên điện thoại có thể chưa đủ?
4. Một trẻ đạt mốc tuổi có thể tự quyết định theo chính sách áp dụng. Có nên mặc định tiếp tục sử dụng consent cũ của phụ huynh mãi mãi không?
5. Khi có hai tài khoản người đại diện tranh chấp quyền truy cập nội dung riêng tư, hệ thống nên tự trao quyền cho tài khoản tạo đầu tiên hay cần quy trình khác?

**Gợi ý đáp án:**

1. OTP chỉ chứng minh quyền kiểm soát kênh liên hệ, không tự chứng minh quan hệ hay thẩm quyền pháp lý.
2. Không mặc nhiên; đó là mục đích khác, cần đánh giá mới về dữ liệu, bên nhận, căn cứ và sự đồng ý phù hợp.
3. Dữ liệu có thể đã đến backend, nhà cung cấp, kho phân tích hoặc bản sao; phải xét đường xử lý tiếp theo theo quy trình và nghĩa vụ áp dụng.
4. Không; cần đánh giá lại ai có quyền quyết định và cách thông báo/lấy lựa chọn phù hợp với giai đoạn mới.
5. Cần hạn chế tiết lộ nhạy cảm và chuyển sang quy trình xác minh thẩm quyền, cân nhắc an toàn và lợi ích của trẻ.

## 16. Ghi nhớ

**Sự đồng ý của phụ huynh là một cơ chế kiểm soát có điều kiện, gắn với người đại diện hợp pháp, mục đích, phạm vi dữ liệu và thời điểm**, chứ không phải dấu tick vĩnh viễn cho toàn bộ hành vi xử lý. Sự đồng ý không thay thế giảm thiểu dữ liệu, bảo mật, giới hạn chia sẻ, quản lý lưu giữ/xóa hoặc các nghĩa vụ bảo vệ trẻ.

Thiết kế theo **Privacy by Design** nghĩa là xác định mục đích và căn cứ xử lý trước khi thu thập, giải thích phù hợp với cả trẻ và người đại diện, xác minh thẩm quyền ở mức tương xứng, ghi bằng chứng tối thiểu, áp dụng lựa chọn ở **backend, SDK và mọi nơi nhận**, đồng thời hỗ trợ rút lại, thay đổi quyền đại diện và chuyển giai đoạn tuổi. Khi còn nghi ngờ về thẩm quyền hoặc quyền được tiết lộ nội dung nhạy cảm của trẻ, hãy đưa yêu cầu vào quy trình xác minh và bảo vệ an toàn phù hợp.
