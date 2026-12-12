# Sao lưu, khôi phục và giới hạn áp dụng đối với khóa ký

Khóa riêng dùng để ký số là tài sản bảo mật có giá trị cao. Nếu khóa bị mất, chủ thể có thể không tạo được chữ ký mới bằng danh tính mật mã đó; nếu khóa bị lộ, người khác có thể tạo chữ ký giả mạo như thể chủ thể đã ký. Vì vậy, quyết định sao lưu và khôi phục khóa ký phải cân bằng tính liên tục hoạt động với khả năng kiểm soát ai có thể sử dụng khóa.

Không phải khóa ký nào cũng nên được sao lưu. Một số khóa được thiết kế để chỉ tồn tại trong phần cứng bảo vệ và không thể xuất ra; khi thiết bị mất hoặc hỏng, tổ chức phải tạo khóa mới và cấp chứng chỉ mới. Với khóa được phép sao lưu, bản sao phải được bảo vệ theo mức nhạy cảm tương đương khóa đang hoạt động, có kiểm soát truy cập, phê duyệt và kiểm thử khôi phục. Việc có bản sao lưu không tự động làm khóa an toàn hơn: nó tạo thêm nơi lưu giữ và thêm đường có thể bị khai thác.

Bài học thuộc module `SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION`, chương `Bảo vệ khóa riêng`. Nội dung trình bày nguyên tắc quản trị khóa ký và khôi phục trong PKI ở mức bảo mật chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

Sau bài học, người học có thể:

- Giải thích mục tiêu và rủi ro của việc sao lưu khóa riêng dùng để ký.
- Phân biệt bản sao khóa với bản sao chứng chỉ và dữ liệu công khai.
- Xác định loại khóa nào có thể hoặc không nên sao lưu.
- Thiết kế cơ chế bảo vệ bản sao, quyền khôi phục và quy trình phê duyệt.
- Thực hiện khôi phục có kiểm soát và xác minh khóa được khôi phục đúng.
- Nhận biết giới hạn do phần cứng, chính sách, vòng đời chứng chỉ và yêu cầu chống chối bỏ.
- Xây dựng kế hoạch dự phòng, kiểm thử và ứng phó khi khóa bị mất hoặc bị xâm phạm.

## 1. Sao lưu khóa ký nhằm giải quyết vấn đề gì?

Khóa ký tạo ra chữ ký số để chứng minh dữ liệu đã được ký bằng khóa riêng tương ứng. Khóa công khai được phân phối để xác minh chữ ký. Nếu khóa riêng bị mất vĩnh viễn, các chữ ký đã tạo vẫn có thể được xác minh bằng khóa công khai, nhưng chủ thể không thể tiếp tục tạo chữ ký mới bằng khóa đó.

Sao lưu khóa ký có thể phục vụ một số mục tiêu:

- **Khôi phục sau sự cố:** khôi phục khả năng ký khi thiết bị lưu khóa bị hỏng, mất hoặc không thể truy cập.
- **Duy trì hoạt động:** giảm thời gian gián đoạn của dịch vụ ký quan trọng khi một thiết bị hoặc vị trí vận hành gặp sự cố.
- **Khôi phục thảm họa:** duy trì khả năng sử dụng khóa trong trường hợp trung tâm dữ liệu, thiết bị hoặc khu vực lưu trữ chính bị mất.
- **Chuyển đổi có kiểm soát:** hỗ trợ chuyển khóa giữa các thiết bị hoặc miền vận hành khi chính sách và cơ chế mật mã cho phép.
- **Đáp ứng yêu cầu lưu giữ:** giữ khả năng truy cập một số khóa theo yêu cầu nghiệp vụ hoặc pháp lý đã được đánh giá.

Tuy nhiên, sao lưu cũng làm tăng bề mặt tấn công. Mỗi bản sao khóa là một điểm cần bảo vệ. Nếu bản sao lưu bị truy cập trái phép, kẻ tấn công có thể lấy được khả năng ký mà không cần xâm nhập thiết bị đang hoạt động. Vì vậy, không nên sao lưu chỉ vì công cụ có chức năng xuất khóa hoặc vì tổ chức muốn có một bản dự phòng cho mọi tài sản.

Trước khi sao lưu, cần xác định hậu quả của cả hai tình huống: mất khóa và lộ khóa. Nếu mất khóa gây gián đoạn nhưng không làm mất dữ liệu, việc tạo khóa mới có thể an toàn và đơn giản hơn sao lưu. Nếu khóa bị lộ gây thiệt hại nghiêm trọng, việc giữ nhiều bản sao có thể làm rủi ro tăng đáng kể.

## 2. Phân biệt khóa ký, chứng chỉ và dữ liệu xác minh

Một chứng chỉ X.509 thường chứa khóa công khai, thông tin chủ thể, thời hạn, mục đích và chữ ký của CA. Chứng chỉ không chứa khóa riêng. Khóa riêng là vật liệu bí mật được dùng để tạo chữ ký.

| Thành phần | Có cần bảo mật như bí mật không? | Vai trò trong sao lưu và khôi phục |
|---|---|---|
| Khóa riêng ký | Có, mức bảo vệ rất cao | Có thể sao lưu nếu chính sách cho phép và có cơ chế bảo vệ phù hợp. |
| Khóa công khai | Không phải bí mật | Có thể lưu trữ và phân phối để xác minh chữ ký. |
| Chứng chỉ số | Thường là dữ liệu công khai | Nên lưu cùng hồ sơ khóa để nhận diện, xác minh và kiểm toán. |
| Chuỗi chứng chỉ | Thường là dữ liệu công khai | Hỗ trợ xây dựng đường dẫn tin cậy và xác minh chữ ký. |
| Dấu thời gian và bằng chứng trạng thái | Không phải khóa bí mật, nhưng cần bảo vệ tính toàn vẹn | Hỗ trợ đánh giá chữ ký lịch sử. |
| Chính sách và metadata khóa | Có thể nhạy cảm | Cần sao lưu để khôi phục đúng quyền, mục đích và cấu hình. |

Sao lưu chứng chỉ không thay thế sao lưu khóa riêng. Nếu chỉ còn chứng chỉ và khóa công khai, chủ thể vẫn có thể xác minh chữ ký cũ nhưng không thể tạo chữ ký mới bằng khóa đó.

Ngược lại, có khóa riêng mà thiếu hồ sơ chứng chỉ, định danh, mục đích và thông tin phát hành có thể gây khó khăn khi xác định khóa thuộc về ai, được phép dùng cho việc gì và bên xác thực cần tin cậy nó theo chính sách nào. Vì vậy, quy trình khôi phục cần quản lý cả vật liệu khóa và metadata liên quan, nhưng phải tách bí mật khóa khỏi dữ liệu công khai.

Một điểm thường bị hiểu sai: để xác minh chữ ký số lịch sử, thông thường chỉ cần khóa công khai và dữ liệu chứng minh liên quan. Không cần giữ khóa riêng chỉ với mục đích xác minh chữ ký đã tạo. Việc giữ khóa riêng cũ có thể mở rộng khả năng tạo chữ ký mới và làm yếu kiểm soát trách nhiệm.

## 3. Quyết định loại khóa nào được sao lưu

Quyết định sao lưu phải dựa trên mục đích sử dụng, mức độ nhạy cảm, yêu cầu liên tục, cơ chế bảo vệ và chính sách cấp chứng chỉ.

| Loại khóa hoặc trường hợp | Hướng xem xét |
|---|---|
| Khóa ký dịch vụ quan trọng, được phép phục hồi | Có thể dùng cơ chế sao lưu được bảo vệ trong HSM hoặc hệ thống quản lý khóa có kiểm soát. |
| Khóa ký cá nhân gắn với một người cụ thể | Cần đánh giá yêu cầu xác nhận cá nhân, trách nhiệm và quy định áp dụng; bản sao có thể làm nhiều bên có khả năng ký dưới cùng danh tính. |
| Khóa ký được tạo trong phần cứng không thể xuất | Không thể sao lưu vật liệu khóa theo cách thông thường; cần thiết kế dự phòng thiết bị và quy trình cấp khóa mới. |
| Khóa ký tạm thời hoặc ngắn hạn | Thường có thể tạo lại khóa mới thay vì sao lưu, tùy cách liên kết danh tính và tác động nghiệp vụ. |
| Khóa ký CA | Cần cơ chế bảo vệ và dự phòng đặc biệt, thường dựa trên HSM, kiểm soát nhiều bên và quy trình khôi phục nghiêm ngặt. |
| Khóa đã bị nghi ngờ xâm phạm | Không khôi phục để tiếp tục sử dụng; phải xử lý sự cố, thu hồi chứng chỉ và tạo khóa thay thế. |
| Khóa dùng cho mã hóa dữ liệu | Có nhu cầu khôi phục khác với khóa ký; cần bảo đảm khả năng giải mã dữ liệu đã mã hóa trước khi hủy. |

Với khóa ký, câu hỏi không chỉ là “có thể khôi phục được không?” mà còn là “ai sẽ có khả năng ký sau khi khôi phục?”. Nếu nhiều người hoặc nhiều hệ thống có thể lấy cùng một khóa, chữ ký tạo ra có thể khó quy trách nhiệm cho đúng chủ thể. Điều này đặc biệt quan trọng với chữ ký cá nhân, chữ ký có giá trị pháp lý hoặc khóa CA.

Một chính sách có thể quy định:

- Khóa ký cá nhân chỉ được sử dụng trong thiết bị hoặc token do cá nhân kiểm soát và không được sao lưu xuất được.
- Khóa ký workload có thể được sao lưu hoặc nhân bản trong hạ tầng được kiểm soát nếu danh tính dịch vụ và quyền gọi ký được giới hạn.
- Khóa CA chỉ được sao lưu theo quy trình chuyên biệt, có phê duyệt nhiều bên và kiểm tra định kỳ.
- Khóa dùng một lần hoặc khóa phiên không được sao lưu lâu dài.
- Khóa bị xâm phạm phải bị loại khỏi hoạt động ký, kể cả khi bản sao lưu trước đó vẫn có vẻ nguyên vẹn.

Đây là các hướng thiết kế, không phải quy tắc chung bắt buộc cho mọi tổ chức. Profile chứng chỉ, quy định pháp lý và yêu cầu nghiệp vụ có thể đặt ra giới hạn chặt hơn.

## 4. Những cách sao lưu khóa ký thường gặp

### Sao lưu được bảo vệ trong HSM

HSM (Hardware Security Module) là thiết bị chuyên dụng để tạo, lưu trữ và sử dụng khóa mật mã trong môi trường được kiểm soát. Một số HSM hỗ trợ sao lưu hoặc nhân bản khóa giữa các thiết bị cùng miền bảo mật thông qua cơ chế đóng gói khóa (key wrapping) và quy trình được xác thực.

Ưu điểm của cách này là vật liệu khóa có thể luôn ở dạng được bảo vệ, không cần xuất ra dưới dạng rõ. Việc sao lưu và khôi phục có thể yêu cầu thiết bị đích tương thích, quyền quản trị phù hợp và sự tham gia của nhiều người được ủy quyền.

Cần xác minh giới hạn cụ thể của thiết bị: loại khóa nào được sao lưu, thiết bị nào được phép nhận bản sao, miền bảo mật có tương thích không, thao tác cần bao nhiêu người phê duyệt và cách kiểm tra tính toàn vẹn. Không giả định rằng mọi HSM đều hỗ trợ xuất hoặc khôi phục mọi loại khóa.

### Sao lưu khóa đã được bọc (wrapped key backup)

Trong một số kiến trúc, khóa riêng được mã hóa hoặc bọc bằng một khóa bảo vệ khác (wrapping key) trước khi lưu vào kho sao lưu. Khóa bọc cần được bảo vệ tốt hơn hoặc ít nhất tương đương khóa được bọc. Nếu kẻ tấn công lấy được cả bản sao khóa và wrapping key, cơ chế bảo vệ mất tác dụng.

Thiết kế cần xem xét:

- Thuật toán bọc khóa và chế độ bảo vệ tính toàn vẹn.
- Nơi lưu wrapping key và quyền sử dụng nó.
- Cách tách quyền truy cập bản sao khóa với quyền mở khóa bọc.
- Cách luân chuyển wrapping key mà vẫn đọc được bản sao cũ trong thời gian cần thiết.
- Cách hủy wrapping key khi bản sao khóa hết thời hạn lưu giữ.

Không lưu khóa bọc cùng quyền truy cập rộng rãi với bản sao được bảo vệ. Việc mã hóa bản sao chỉ có ý nghĩa nếu khóa giải mã được quản lý riêng và không thể bị lấy cùng lúc một cách dễ dàng.

### Sao lưu trong dịch vụ quản lý khóa

Một số dịch vụ quản lý khóa cung cấp tính năng dự phòng, nhân bản hoặc khôi phục nội bộ. Khả năng thực tế tùy thuộc nhà cung cấp, loại khóa, cấu hình và chính sách dịch vụ. Có dịch vụ không cho phép xuất khóa riêng; trong trường hợp đó, tính liên tục được cung cấp thông qua cơ chế dự phòng của dịch vụ chứ không phải bằng cách tải vật liệu khóa về kho riêng.

Cần phân biệt việc sao lưu khóa với việc sao lưu cấu hình hoặc thông tin truy cập dịch vụ. Một bản sao cấu hình không bảo đảm khôi phục được vật liệu khóa. Cần đọc rõ hợp đồng dịch vụ, phạm vi vùng, khả năng khôi phục sau mất tài khoản hoặc mất vùng, thời hạn lưu giữ và trách nhiệm của khách hàng.

### Sao lưu ngoại tuyến và lưu giữ nhiều bên

Với khóa có ảnh hưởng lớn, bản sao có thể được lưu ngoại tuyến trong môi trường được bảo vệ và chỉ được truy cập khi có quy trình khẩn cấp. Việc mở khóa có thể yêu cầu nhiều người cùng tham gia, mỗi người giữ một phần thông tin hoặc một thành phần kiểm soát riêng.

Cơ chế này giảm nguy cơ một cá nhân đơn lẻ có thể khôi phục và sử dụng khóa. Tuy nhiên, nó cũng tăng độ phức tạp vận hành: người giữ quyền có thể vắng mặt, mất thông tin hoặc không còn được ủy quyền. Cần có danh sách người thay thế, kiểm tra định kỳ và quy trình thay đổi người giữ quyền.

## 5. Bảo vệ bản sao lưu và quyền khôi phục

Bản sao khóa ký phải được xem là một tài sản nhạy cảm tương đương khóa đang hoạt động. Các biện pháp kiểm soát nên bao gồm nhiều lớp:

**Mã hóa và bảo vệ tính toàn vẹn.** Bản sao phải được mã hóa bằng cơ chế phù hợp và có thể phát hiện sửa đổi. Không chỉ mã hóa nội dung mà còn phải bảo vệ metadata quan trọng như định danh khóa, phiên bản, thuật toán và phạm vi sử dụng.

**Tách biệt khóa bảo vệ.** Khóa dùng để mở bản sao phải được quản lý tách biệt. Không lưu bản sao khóa riêng và bí mật mở khóa trong cùng một kho với cùng quyền truy cập.

**Kiểm soát truy cập tối thiểu.** Chỉ vai trò cần thiết mới được xem, tạo, di chuyển hoặc khôi phục bản sao. Quyền đọc metadata không nhất thiết phải bao gồm quyền khôi phục vật liệu khóa.

**Phê duyệt nhiều bên.** Khóa có giá trị cao nên yêu cầu nhiều người độc lập phê duyệt thao tác sao lưu hoặc khôi phục. Không để một tài khoản duy nhất vừa tạo yêu cầu vừa tự phê duyệt và thực hiện.

**Phân tách nhiệm vụ.** Người quản trị hạ tầng lưu trữ không nhất thiết được quyền sử dụng khóa để ký. Người vận hành dịch vụ ký không nhất thiết được quyền xuất hoặc khôi phục khóa. Việc phân tách giúp giảm khả năng lạm dụng quyền.

**Lưu trữ an toàn và phân vùng rủi ro.** Bản sao cần được lưu ở vị trí bảo vệ phù hợp, có kiểm soát vật lý và logic. Nếu cần bản sao ở nhiều địa điểm để khôi phục thảm họa, không đặt tất cả bản sao trong cùng miền sự cố hoặc cùng tài khoản quản trị.

**Ghi nhật ký và cảnh báo.** Ghi lại ai yêu cầu, ai phê duyệt, thời điểm, khóa nào, bản sao nào và kết quả thao tác. Cảnh báo khi có truy cập bất thường, khôi phục ngoài lịch hoặc thao tác từ vị trí không mong đợi. Nhật ký không được chứa vật liệu khóa.

**Thời hạn lưu giữ.** Xác định thời gian giữ bản sao và cách hủy khi hết nhu cầu. Bản sao khóa cũ không nên tồn tại vô thời hạn chỉ vì không có người chịu trách nhiệm dọn dẹp.

**Bảo vệ môi trường khôi phục.** Thiết bị hoặc hệ thống đích phải có mức bảo vệ tương đương môi trường nguồn. Không khôi phục khóa nhạy cảm vào máy trạm thông thường hoặc môi trường tạm không được kiểm soát.

## 6. Phân tách quyền và cơ chế nhiều bên

Với khóa CA hoặc khóa ký có ảnh hưởng lớn, một người duy nhất không nên có khả năng tự mình lấy bản sao, khôi phục và sử dụng khóa. Có thể áp dụng kiểm soát hai người hoặc ngưỡng nhiều bên.

Ví dụ, chính sách có thể yêu cầu ba trong năm người được ủy quyền cùng tham gia một thao tác khôi phục. Mỗi người chỉ kiểm soát một thành phần hoặc phê duyệt độc lập; không cá nhân nào có đủ thông tin để tự hoàn tất quy trình.

Một số nguyên tắc:

- Người yêu cầu khôi phục phải được xác minh danh tính và lý do nghiệp vụ.
- Người phê duyệt phải độc lập với người thực hiện khi mức rủi ro yêu cầu.
- Số người cần tham gia phải đủ để chống lạm dụng nhưng vẫn khả thi khi có sự cố.
- Danh sách người có quyền phải được rà soát khi nhân sự thay đổi.
- Quy trình thay thế người giữ thành phần bí mật phải có phê duyệt và ghi nhận.
- Không gửi phần bí mật qua kênh không được bảo vệ hoặc ghép chúng vào một tài liệu chung.

Cơ chế nhiều bên không tự giải quyết mọi rủi ro. Nếu tất cả người tham gia đều bị lừa, thiết bị đầu cuối đều bị xâm nhập hoặc quy trình xác minh yêu cầu yếu, khóa vẫn có thể bị lạm dụng. Vì vậy, cần kết hợp xác thực mạnh, kiểm soát thiết bị, giám sát và diễn tập.

## 7. Quy trình khôi phục khóa ký

Khôi phục phải được xem là một thao tác đặc quyền, có thể làm thay đổi ai có khả năng tạo chữ ký dưới một danh tính. Quy trình cần được định nghĩa trước khi xảy ra sự cố.

Một quy trình khái quát:

```text
Phát sinh nhu cầu khôi phục
          |
          v
Xác minh sự cố, chủ thể và quyền yêu cầu
          |
          v
Đánh giá trạng thái khóa và chứng chỉ
          |
          v
Phê duyệt theo chính sách nhiều bên
          |
          v
Chọn bản sao hợp lệ và kiểm tra tính toàn vẹn
          |
          v
Khôi phục vào môi trường bảo vệ phù hợp
          |
          v
Xác minh khóa công khai và metadata
          |
          v
Kiểm tra quyền sử dụng và nhật ký
          |
          v
Cho phép hoạt động có giám sát
```

Các bước cần thực hiện:

1. **Xác định lý do.** Phân biệt hỏng thiết bị, mất thiết bị, lỗi vận hành, thảm họa và nghi ngờ lộ khóa. Nếu có dấu hiệu xâm phạm, không dùng quy trình khôi phục thông thường để đưa khóa cũ trở lại hoạt động.
2. **Xác minh chủ thể và yêu cầu.** Kiểm tra người yêu cầu, chủ sở hữu khóa, chứng chỉ liên quan và quyền được phép khôi phục.
3. **Kiểm tra trạng thái chứng chỉ.** Xác định chứng chỉ còn hiệu lực và chưa bị thu hồi hay không. Khôi phục khóa không làm chứng chỉ đã thu hồi trở lại hợp lệ.
4. **Chọn bản sao.** Xác định bản sao đúng phiên bản, đúng định danh khóa, đúng thuật toán và có nguồn gốc xác thực.
5. **Kiểm tra tính toàn vẹn.** Xác minh chữ ký, mã kiểm tra hoặc cơ chế xác thực của gói sao lưu theo thiết kế.
6. **Khôi phục vào đích được bảo vệ.** Dùng HSM hoặc môi trường quản lý khóa được phê duyệt. Không xuất khóa ra dạng rõ nếu kiến trúc không cho phép.
7. **Xác minh sau khôi phục.** Đối chiếu khóa công khai với chứng chỉ, kiểm tra metadata, quyền sử dụng và trạng thái thiết bị.
8. **Kiểm soát sử dụng.** Chỉ mở quyền ký sau khi các kiểm tra đạt yêu cầu. Có thể giới hạn ban đầu về loại giao dịch, số lượng hoặc thời gian.
9. **Ghi nhận và thông báo.** Lưu bằng chứng khôi phục, người tham gia, bản sao được dùng, thiết bị đích và kết quả xác minh.
10. **Rà soát bản sao cũ.** Xác định bản sao nào còn được phép giữ, bản sao nào cần thu hồi quyền truy cập hoặc hủy.

Nếu khóa được khôi phục vào một thiết bị mới trong khi bản gốc vẫn hoạt động, hai thiết bị có thể cùng tạo chữ ký bằng một danh tính. Điều này có thể làm khó việc quy trách nhiệm và gây xung đột chính sách. Cần có quyết định rõ ràng: vô hiệu hóa nguồn cũ, giới hạn một bản hoạt động, hay cho phép nhiều bản sao hoạt động trong kiến trúc đã được phê duyệt.

## 8. Xác minh khóa sau khi khôi phục

Khôi phục thành công về mặt kỹ thuật chưa đủ để cho phép ký. Cần xác minh khóa đúng là khóa được cấp cho danh tính dự kiến và có trạng thái phù hợp.

Các kiểm tra quan trọng:

- **Định danh khóa:** đối chiếu ID, fingerprint hoặc metadata ổn định của khóa với hồ sơ sao lưu.
- **Cặp khóa:** xác minh khóa công khai tương ứng với khóa riêng được khôi phục. Có thể thực hiện bằng phép thử ký một thông điệp kiểm tra không nhạy cảm và xác minh bằng khóa công khai đã biết.
- **Chứng chỉ:** kiểm tra chứng chỉ liên quan, issuer, serial number, thời hạn, mục đích và trạng thái thu hồi.
- **Thuật toán và tham số:** xác minh khóa và thuật toán vẫn được chính sách chấp nhận.
- **Quyền sử dụng:** xác minh chỉ đúng chủ thể hoặc dịch vụ được phép gọi thao tác ký.
- **Môi trường lưu trữ:** xác minh khóa nằm trong thiết bị hoặc kho được phê duyệt và không bị xuất ra nơi không kiểm soát.
- **Trạng thái bản gốc:** xác định thiết bị cũ hoặc bản sao cũ đã bị vô hiệu hóa, cách ly hoặc được quản lý theo kiến trúc nhiều bản sao đã phê duyệt.
- **Nhật ký:** xác minh sự kiện khôi phục và phép thử được ghi nhận đầy đủ.

Phép thử ký chỉ xác nhận khóa có thể tạo chữ ký tương thích với khóa công khai. Nó không chứng minh khóa chưa từng bị lộ, thiết bị đích không bị xâm nhập hoặc người đang gọi ký là đúng cá nhân. Những điều đó cần các biện pháp xác thực và bảo vệ riêng.

## 9. Giới hạn áp dụng theo loại khóa và môi trường bảo vệ

### Khóa không thể xuất khỏi phần cứng

Một số khóa được tạo trong TPM, secure element, smart card, token hoặc HSM với thuộc tính không thể xuất. Thiết kế này nhằm giữ khóa bên trong ranh giới bảo vệ. Nếu thiết bị bị hỏng hoặc mất, không thể khôi phục vật liệu khóa theo cách sao chép thông thường.

Giải pháp có thể là chuẩn bị thiết bị dự phòng, tạo khóa mới và cấp chứng chỉ mới, hoặc dùng cơ chế dự phòng được thiết bị hỗ trợ mà vẫn giữ khóa trong miền bảo vệ. Không nên tìm cách phá vỡ thuộc tính không thể xuất chỉ để có bản sao lưu.

### Khóa gắn với thiết bị hoặc danh tính cá nhân

Khóa có thể được ràng buộc với một thiết bị, người dùng hoặc yếu tố xác thực cụ thể. Sao chép sang thiết bị khác có thể làm mất ý nghĩa của ràng buộc đó hoặc vi phạm profile chứng chỉ. Với chữ ký cá nhân, việc nhiều người hoặc nhiều thiết bị có thể dùng cùng khóa có thể làm suy yếu khả năng xác định ai đã ký.

Trong những trường hợp này, tạo khóa mới và đăng ký lại có thể phù hợp hơn khôi phục khóa cũ.

### Khóa do dịch vụ quản lý

Một dịch vụ quản lý khóa có thể cung cấp khả năng sẵn sàng cao và khôi phục nội bộ nhưng không cho khách hàng xuất vật liệu khóa. Tổ chức phải hiểu mô hình dự phòng, vùng sẵn sàng, điều kiện phục hồi tài khoản và trách nhiệm của nhà cung cấp. Việc sao lưu cấu hình không thay thế khả năng khôi phục khóa.

### Khóa CA

Khóa CA có thể ảnh hưởng tới toàn bộ chứng chỉ được phát hành trong một miền tin cậy. Việc sao lưu và khôi phục cần được kiểm soát chặt, thử nghiệm định kỳ và có quy trình ứng phó khi khóa bị nghi ngờ xâm phạm. Khôi phục nhầm hoặc đưa khóa CA bị lộ trở lại hoạt động có thể làm suy yếu toàn bộ PKI.

### Khóa tạm thời hoặc khóa dùng một lần

Khóa tạm thời có thể được tạo lại theo giao thức hoặc phiên mới. Sao lưu chúng có thể không đem lại lợi ích và còn làm tăng rủi ro giữ bí mật quá lâu. Cần tuân thủ đúng vòng đời và mục đích của loại khóa.

## 10. Giới hạn đối với tính chống chối bỏ và trách nhiệm ký

Chữ ký số thường được dùng để chứng minh dữ liệu đã được ký bằng khóa riêng tương ứng. Tuy nhiên, nếu nhiều người có thể truy cập cùng một khóa riêng, việc xác định ai đã tạo chữ ký trở nên khó hơn.

Bản sao lưu làm tăng số nơi có khả năng đưa khóa vào sử dụng. Nếu bản sao được mở bởi người quản trị, người vận hành hoặc một nhóm khôi phục, những người đó có thể có khả năng ký dưới danh tính gắn với chứng chỉ. Do đó, tổ chức phải xem xét:

- Khóa đại diện cho một cá nhân hay một dịch vụ?
- Ai được phép yêu cầu ký và ai được phép khôi phục?
- Có xác nhận ý định của người ký cho từng giao dịch nhạy cảm không?
- Hành động ký có được gắn với phiên, người yêu cầu và nội dung cụ thể không?
- Nhật ký có thể chứng minh ai đã phê duyệt, ai đã thực hiện và khóa nào được dùng không?
- Quy định pháp lý hoặc profile chữ ký có cấm sao chép khóa hay yêu cầu thiết bị ký riêng không?

Không nên tuyên bố rằng chữ ký chắc chắn do cá nhân tạo ra chỉ vì chữ ký xác minh bằng chứng chỉ cá nhân. Bằng chứng mật mã cho thấy khóa tương ứng đã được sử dụng; việc quy hành động cho một người cụ thể còn phụ thuộc cách khóa được bảo vệ, xác thực người dùng, kiểm soát quyền và bằng chứng vận hành.

Với khóa ký cá nhân có yêu cầu pháp lý cao, việc sao lưu có thể bị giới hạn hoặc bị cấm theo chính sách/chứng thư. Cần kiểm tra profile và quy định áp dụng trước khi thiết kế backup. Nếu không được phép sao lưu, kế hoạch liên tục phải dựa vào quy trình cấp khóa mới và xử lý danh tính thay thế.

## 11. Khi nào không nên khôi phục khóa cũ?

Không khôi phục khóa cũ chỉ vì bản sao lưu vẫn còn và có thể mở được. Một số tình huống yêu cầu loại bỏ khóa khỏi hoạt động:

- Có bằng chứng hoặc nghi ngờ đáng tin cậy khóa riêng đã bị lộ.
- Khóa được tạo trong thiết bị bị xâm nhập và không thể chứng minh ranh giới bảo vệ còn nguyên vẹn.
- Chứng chỉ đã bị thu hồi do khóa bị xâm phạm hoặc do cấp sai nghiêm trọng.
- Thuật toán hoặc tham số của khóa không còn được chính sách chấp nhận.
- Khóa không còn thuộc về chủ thể hoặc namespace được phép.
- Quy định hoặc profile chứng chỉ cấm khôi phục hoặc sao chép khóa.
- Không thể xác minh nguồn gốc, tính toàn vẹn hoặc phiên bản của bản sao lưu.
- Không thể bảo đảm bản gốc và các bản sao khác đã được kiểm soát.

Trong các trường hợp đó, hướng xử lý thường là tạo cặp khóa mới, xác minh quyền sở hữu, phát hành chứng chỉ mới, cập nhật các bên phụ thuộc và thu hồi chứng chỉ cũ nếu cần.

Khôi phục bản sao của khóa đã bị xâm phạm không loại bỏ được nguy cơ. Nếu kẻ tấn công từng có khóa, họ vẫn có thể giữ bản sao riêng. Việc khôi phục lại bản sao sạch về mặt dữ liệu không làm cho khóa trở nên bí mật trở lại.

## 12. Quản lý bản sao lưu, phiên bản và tính toàn vẹn

Mỗi bản sao lưu cần có hồ sơ đủ để nhận diện và xác minh. Metadata có thể gồm:

- Định danh khóa hoặc fingerprint của khóa công khai.
- Chủ thể, mục đích và profile chứng chỉ liên quan.
- Thuật toán và tham số khóa.
- Phiên bản bản sao và thời điểm tạo.
- Thiết bị hoặc miền bảo vệ nguồn.
- Cơ chế mã hóa/bọc và định danh khóa bảo vệ.
- Người hoặc vai trò tạo bản sao, người phê duyệt.
- Thời hạn lưu giữ và chính sách hủy.
- Trạng thái kiểm tra tính toàn vẹn và lần khôi phục thử gần nhất.

Metadata không nên chứa khóa riêng hoặc bí mật đủ để mở khóa. Cần bảo vệ tính toàn vẹn của hồ sơ để tránh thay thế bản sao hợp lệ bằng bản sao cũ hoặc bản sao thuộc khóa khác.

Quản lý phiên bản giúp tránh khôi phục nhầm khóa. Nếu khóa đã được luân chuyển, bản sao cũ không được tự động xem là khóa hiện hành. Hệ thống cần xác định rõ phiên bản nào còn được phép khôi phục và mục đích nào được phép sử dụng.

Cũng cần chống rollback: kẻ tấn công hoặc lỗi vận hành không được đưa hệ thống trở lại một bản sao cũ có chính sách yếu hơn, quyền đã bị thu hồi hoặc trạng thái khóa không còn hợp lệ. Có thể dùng metadata được ký, nhật ký bất biến, số phiên bản tăng đơn điệu hoặc quy trình đối chiếu với hồ sơ quản lý khóa.

## 13. Kế hoạch dự phòng và kiểm thử khôi phục

Một kế hoạch sao lưu chỉ đáng tin khi tổ chức đã thử khôi phục trong điều kiện được kiểm soát. Việc kiểm thử cần xác minh không chỉ khả năng đọc bản sao mà cả khả năng sử dụng đúng khóa trong đúng ranh giới bảo mật.

Kế hoạch nên xác định:

- Mục tiêu thời gian khôi phục (RTO): thời gian tối đa hệ thống có thể ngừng hoạt động.
- Mục tiêu điểm khôi phục (RPO): mức mất mát trạng thái hoặc thay đổi được chấp nhận.
- Vị trí lưu bản sao và miền sự cố mà bản sao phải chịu được.
- Người có quyền yêu cầu, phê duyệt và thực hiện khôi phục.
- Thiết bị hoặc dịch vụ đích được phép nhận khóa.
- Cách kiểm tra tính toàn vẹn và tính tương thích.
- Cách xử lý khi không thể khôi phục hoặc bản sao bị nghi ngờ lộ.
- Cách chuyển sang khóa mới nếu khôi phục không an toàn.

Kiểm thử phải diễn ra trong môi trường được kiểm soát, dùng khóa thử nghiệm hoặc khóa được phê duyệt cho diễn tập. Không dùng khóa ký sản xuất thật để thử nghiệm thao tác xuất, khôi phục hoặc phá hủy nếu không có quy trình được phê duyệt.

Một số ca kiểm thử quan trọng:

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
|---|---|---|
| Bản sao hợp lệ | Khôi phục bản sao đã xác thực vào thiết bị được phép | Khóa được khôi phục và đối chiếu đúng khóa công khai |
| Bản sao bị sửa | Thay đổi dữ liệu hoặc metadata của gói sao lưu | Phát hiện lỗi toàn vẹn và từ chối khôi phục |
| Sai khóa bảo vệ | Dùng wrapping key không đúng | Không mở được bản sao; không làm lộ vật liệu khóa |
| Sai định danh | Chọn bản sao thuộc chủ thể hoặc mục đích khác | Từ chối khôi phục |
| Thiết bị đích không tương thích | Khôi phục vào thiết bị ngoài miền hoặc không hỗ trợ | Từ chối theo chính sách |
| Thiếu phê duyệt | Một người cố tự hoàn tất thao tác cần nhiều bên | Quy trình ngăn thao tác |
| Khóa đã bị thu hồi | Bản sao thuộc chứng chỉ đã thu hồi | Không cho phép dùng khóa để ký mới |
| Khóa bị nghi lộ | Bản sao sạch nhưng khóa gốc đã bị xâm phạm | Không khôi phục để tiếp tục sử dụng; kích hoạt rekey |
| Khôi phục song song | Bản gốc và bản khôi phục cùng có thể ký | Phát hiện và áp dụng chính sách giới hạn bản hoạt động |
| Bản sao cũ | Chọn phiên bản trước khi luân chuyển khóa | Nhận diện trạng thái cũ và từ chối hoặc yêu cầu phê duyệt rõ ràng |
| Khôi phục sau thảm họa | Mất môi trường chính, dùng vị trí dự phòng | Khôi phục trong RTO/RPO và vẫn giữ kiểm soát truy cập |
| Thu hồi quyền người giữ khóa | Người từng có quyền đã rời vai trò | Không còn khả năng phê duyệt hoặc khôi phục |
| Hủy bản sao hết hạn | Bản sao đã qua thời hạn lưu giữ | Hủy theo quy trình và có bằng chứng hoàn tất |

Sau mỗi lần diễn tập, cần ghi lại thời gian, lỗi, người tham gia, kết quả xác minh và hành động khắc phục. Không coi một bản sao là đáng tin chỉ vì chưa từng có lỗi khi ghi dữ liệu.

## 14. Ứng phó khi mất khóa và khi lộ khóa

Mất khóa và lộ khóa là hai sự cố khác nhau, dù đều có thể khiến dịch vụ ký không hoạt động bình thường.

### Mất khóa nhưng không có dấu hiệu lộ

Nếu thiết bị bị hỏng và có căn cứ tin cậy rằng khóa chưa bị sao chép hoặc truy cập trái phép, tổ chức có thể khôi phục từ bản sao đã được bảo vệ theo quy trình. Sau khôi phục, phải xác minh khóa, chứng chỉ, quyền và trạng thái bản gốc.

Nếu khóa không thể khôi phục, cần tạo khóa mới và phát hành chứng chỉ mới. Chứng chỉ cũ có thể được giữ cho việc xác minh lịch sử hoặc được thu hồi tùy nguyên nhân và chính sách.

### Khóa bị lộ hoặc nghi ngờ bị lộ

Nếu khóa có thể đã bị sao chép, không được khôi phục bản sao cũ để tiếp tục ký. Việc này không loại bỏ bản sao của kẻ tấn công. Cần:

1. Ngừng hoặc hạn chế ngay việc sử dụng khóa.
2. Thu hồi chứng chỉ theo quy trình sự cố và cập nhật trạng thái tới các bên xác thực.
3. Tạo khóa mới trong môi trường bảo vệ đã được kiểm tra.
4. Phát hành chứng chỉ mới và cập nhật các bên phụ thuộc.
5. Đánh giá chữ ký hoặc giao dịch có thể bị ảnh hưởng.
6. Xử lý các bản sao khóa cũ và bằng chứng điều tra theo chính sách.
7. Khắc phục nguyên nhân khiến khóa bị lộ.

Trong cả hai tình huống, cần lưu giữ hồ sơ chứng chỉ, khóa công khai, dấu thời gian và bằng chứng trạng thái để hỗ trợ đánh giá chữ ký lịch sử. Không nhầm việc lưu bằng chứng công khai với việc tiếp tục giữ khóa riêng có khả năng ký.

## 15. Checklist thiết kế chính sách sao lưu và khôi phục

Trước khi đưa quy trình vào vận hành, hãy trả lời:

1. Khóa có thực sự cần được sao lưu hay có thể tạo khóa mới khi thiết bị hỏng?
2. Khóa đại diện cho cá nhân, thiết bị, workload hay CA?
3. Profile chứng chỉ hoặc quy định có cho phép sao lưu và khôi phục khóa không?
4. Khóa được tạo và lưu ở đâu? Có thuộc loại không thể xuất khỏi phần cứng không?
5. Bản sao được mã hóa/bọc bằng cơ chế nào và khóa bảo vệ được quản lý ra sao?
6. Ai có quyền tạo, xem metadata, khôi phục và hủy bản sao?
7. Có yêu cầu phê duyệt nhiều bên hoặc phân tách nhiệm vụ không?
8. Bản sao được lưu ở những miền sự cố nào và thời hạn lưu giữ là bao lâu?
9. Làm thế nào xác minh đúng định danh, phiên bản, tính toàn vẹn và cặp khóa sau khôi phục?
10. Làm thế nào ngăn bản gốc và bản sao cùng ký ngoài chính sách?
11. Điều kiện nào buộc phải tạo khóa mới thay vì khôi phục khóa cũ?
12. Quy trình thu hồi chứng chỉ và thông báo cho các điểm xác thực là gì?
13. Khóa mã hóa hoặc dữ liệu lịch sử nào phụ thuộc vào khóa cần lưu giữ?
14. Đã diễn tập khôi phục và đo RTO/RPO chưa?
15. Có bằng chứng kiểm toán cho mọi thao tác sao lưu, khôi phục và hủy không?

## Kết luận

Sao lưu khóa ký có thể duy trì hoạt động khi thiết bị hoặc môi trường chính gặp sự cố, nhưng mỗi bản sao làm tăng số nơi có khả năng sử dụng khóa. Quyết định sao lưu phải dựa trên mục đích khóa, mức độ nhạy cảm, yêu cầu pháp lý, khả năng bảo vệ và phương án tạo khóa mới. Khóa không thể xuất khỏi phần cứng hoặc khóa gắn chặt với danh tính cá nhân có thể cần được thay thế thay vì sao chép.

Bản sao phải được bảo vệ bằng mã hóa, kiểm soát truy cập tối thiểu, phê duyệt nhiều bên, lưu trữ tách biệt và kiểm tra tính toàn vẹn. Khôi phục cần xác minh đúng khóa, đúng chứng chỉ, đúng thiết bị và đúng quyền sử dụng. Nếu khóa bị lộ, không khôi phục bản sao của khóa đó để tiếp tục hoạt động; phải thu hồi chứng chỉ, tạo khóa mới và xử lý toàn bộ phạm vi ảnh hưởng. Cuối cùng, lưu khóa riêng để xác minh chữ ký lịch sử thường không cần thiết vì khóa công khai đảm nhiệm việc xác minh.
