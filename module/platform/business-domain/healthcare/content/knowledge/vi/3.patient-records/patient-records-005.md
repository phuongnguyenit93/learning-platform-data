# Số điện thoại dùng chung và giới hạn dùng số điện thoại để nhận diện

> **Trọng tâm bài học:** Phân tích việc nhiều người bệnh dùng chung một kênh điện thoại mà lịch hẹn, lượt khám, chỉ định, kết quả và viện phí vẫn gắn đúng người. **Nguyên tắc cốt lõi:** Điện thoại chỉ giúp tìm hồ sơ ứng viên; xác minh danh tính, xác minh khả năng dùng kênh và cấp quyền cho từng hành động là ba quyết định riêng, không thay thế cho nhau.

## Mục tiêu học tập

- Phân biệt người bệnh, người liên hệ, người hỗ trợ, người nộp tiền và bên chịu chi phí trong một yêu cầu dùng số chung.
- Mô hình hóa liên kết người bệnh–điểm liên hệ theo mục đích và hiệu lực, không lấy điện thoại làm khóa định danh duy nhất.
- Thiết kế luồng tra cứu, xác minh, chọn hồ sơ và kiểm tra quyền khi số trả về không có, một hoặc nhiều ứng viên.
- Kiểm chứng riêng ba trường hợp: gửi lại yêu cầu, nghi trùng lịch trên cùng người bệnh và xung đột nguồn lực.
- Xác lập tiêu chí nghiệm thu cho gộp hồ sơ, đổi kênh, hủy dịch vụ đã thu tiền và điều chỉnh kết quả có lưu vết mà không mở rộng quyền từ OTP.

## 1. Số điện thoại là kênh liên hệ, không phải định danh người bệnh

Trong cơ sở y tế, một số điện thoại có thể được cha mẹ dùng để đặt lịch cho con, con dùng để hỗ trợ cha mẹ, hoặc một người chăm sóc dùng để nhận nhắc hẹn cho nhiều người. Ngược lại, một người bệnh có thể có nhiều số, thay số hoặc không có số riêng. Người hiện giữ số điện thoại cũng có thể không phải người từng cung cấp số đó.

Vì vậy, quan hệ giữa **người bệnh** và **điểm liên hệ điện thoại** thường là nhiều–nhiều. Không được mặc định rằng:

- Cùng số điện thoại thì là cùng người bệnh.
- Số điện thoại khác nhau thì là hai người bệnh khác nhau.
- Xác minh được mã OTP thì đã xác minh đúng người bệnh.
- Là người đặt lịch, thanh toán hoặc nhận nhắc hẹn thì được xem hồ sơ và kết quả.
- Thay số ở một hồ sơ thì được thay số ở tất cả hồ sơ đang dùng số đó.

Nguyên tắc nghiệp vụ cốt lõi là: **tra cứu bằng số điện thoại có thể giúp tìm ứng viên; việc chọn đúng người bệnh và cấp quyền truy cập phải dựa trên các bằng chứng, quan hệ và quyền đã được xác minh riêng.**

Bài học tập trung vào phân tích vận hành: đặt lịch, tiếp nhận, liên kết hồ sơ, thông báo, chỉ định, kết quả và viện phí. Không đưa ra hướng dẫn chẩn đoán, điều trị hoặc diễn giải quy định pháp luật. Các mốc xác minh, thời hạn hiệu lực và thẩm quyền phê duyệt trong thiết kế phải được cơ sở y tế xác nhận theo chính sách áp dụng của mình.

> Toàn bộ tình huống và mã trong bài là giả lập. `TEL-GD-A`, `TEL-R-B` và các chuỗi bắt đầu bằng `TEL-` là token điện thoại không quay số được, không phải số điện thoại thực hay dữ liệu để gửi tin.

## 2. Phân biệt những đối tượng không được gộp theo số điện thoại

| Đối tượng | Ý nghĩa nghiệp vụ | Liên kết đúng | Sai lầm khi lấy điện thoại làm khóa |
|---|---|---|---|
| Hồ sơ người bệnh | Thực thể nhận diện một người trong hệ thống | Mã người bệnh nội bộ ổn định | Cả gia đình bị gom thành một người |
| Lịch hẹn | Cam kết đến sử dụng dịch vụ vào thời điểm dự kiến | Người bệnh đã xác định hoặc trạng thái chờ xác minh được ghi rõ | Hai người dùng chung số bị coi là đặt trùng |
| Lượt khám | Lần tiếp nhận/thực hiện quy trình tại cơ sở | Đúng người bệnh; có thể phát sinh từ lịch hẹn | Tiếp nhận nhầm hồ sơ khi tìm theo điện thoại |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ cho người bệnh | Đúng người bệnh và lượt khám theo mô hình vận hành | Dịch vụ của người này bị thu tiền hoặc hủy dưới tên người khác |
| Kết quả | Đầu ra gắn với chỉ định, có phiên bản/trạng thái | Đúng chỉ định, đúng người bệnh | Trả kết quả cho người đang giữ số dùng chung |
| Khoản thu và nghĩa vụ chi trả | Số phải thu, đã thu, hoàn hoặc phân bổ | Đúng dịch vụ, người bệnh, bên chịu tiền và chứng từ | Dùng số điện thoại để cộng chung công nợ gia đình |
| Quan hệ liên hệ | Ai cung cấp/giữ kênh, dùng cho ai, mục đích gì | Một liên kết có phạm vi và hiệu lực | Coi quyền nhận nhắc hẹn là quyền đọc toàn bộ bệnh án |

Một số điện thoại có thể dẫn tới ba hồ sơ ứng viên, nhưng ba hồ sơ đó không tự tạo thành một “hồ sơ gia đình”. Nếu có tính năng quản lý gia đình, đây phải là quan hệ riêng với quyền riêng, không phải hệ quả của việc nhập cùng số.

## 3. Nhận diện, xác minh kênh và ủy quyền là ba việc khác nhau

### 3.1. Nhận diện người bệnh

Câu hỏi cần trả lời: **người sử dụng dịch vụ là ai?** Mã người bệnh, dữ liệu nhân thân phù hợp, tài liệu hoặc bằng chứng được cơ sở chấp nhận giúp kiểm tra điều này. Người đặt lịch có thể khác người sử dụng dịch vụ; giao diện phải hỏi rõ hai vai trò.

Số điện thoại có thể được dùng làm tiêu chí tìm kiếm ban đầu, nhưng không được làm điều kiện duy nhất để xác nhận một người hoặc để tự động hợp nhất hồ sơ. Ngay cả khi tìm thấy đúng một hồ sơ, vẫn phải kiểm tra danh tính theo quy trình, vì số có thể đã đổi chủ hoặc hồ sơ có thể nhập sai.

### 3.2. Xác minh kênh liên hệ

Câu hỏi cần trả lời: **ai đó có thể sử dụng kênh này tại thời điểm kiểm tra không?** OTP hoặc xác nhận cuộc gọi, nếu cơ sở áp dụng, chỉ cung cấp bằng chứng về khả năng tiếp cận kênh ở một thời điểm. Nó không tự chứng minh:

- Chủ sở hữu pháp lý của số.
- Danh tính của người bệnh.
- Quan hệ cha mẹ, giám hộ hoặc đại diện hợp lệ.
- Quyền đọc kết quả, thay thông tin nhận diện, nhận hoàn tiền.

Cần ghi rõ kênh đã được kiểm tra bằng cách nào và khi nào, thay vì dùng một cờ “đã xác minh” chung cho mọi loại bằng chứng.

### 3.3. Xác lập quyền thực hiện hành động

Câu hỏi cần trả lời: **người đang tương tác được làm việc gì, cho ai, trong thời gian nào?**

Người hỗ trợ có thể được phép đặt hoặc đổi lịch nhưng không được xem kết quả. Một người trả tiền có thể nhận chứng từ thanh toán theo phạm vi được phép, nhưng không vì thế được đọc dữ liệu sức khỏe. Quan hệ thân nhân, tư cách đại diện và sự cho phép cho từng mục đích cần được ghi nhận, kiểm tra, hết hiệu lực hoặc thu hồi theo chính sách của cơ sở.

Không dùng một ô “người nhà” để đồng thời biểu thị quan hệ gia đình, quyền đại diện, quyền truy cập cổng người bệnh và quyền thanh toán.

## 4. Mô hình dữ liệu nghiệp vụ phù hợp

Đây là mô hình khái niệm để thảo luận yêu cầu, không bắt buộc một cấu trúc cơ sở dữ liệu cụ thể.

| Thực thể | Thuộc tính quan trọng | Quy tắc cần làm rõ |
|---|---|---|
| Người bệnh | Mã nội bộ, thông tin nhận diện tối thiểu cần thiết, trạng thái hồ sơ | Mã nội bộ không đổi chỉ vì đổi số điện thoại |
| Điểm liên hệ | Mã điểm liên hệ, giá trị điện thoại đã chuẩn hóa, tình trạng sử dụng | Không duy nhất trên toàn bộ người bệnh; bảo vệ giá trị hiển thị và lưu trữ |
| Liên kết người bệnh–liên hệ | Người bệnh, điểm liên hệ, người cung cấp/giữ kênh nếu xác minh được, vai trò, mục đích, ưu tiên, thời gian hiệu lực | Cùng một điểm liên hệ có thể có nhiều liên kết độc lập |
| Bằng chứng xác minh | Loại việc đã kiểm tra, phương thức, thời điểm, người thực hiện, kết luận, tham chiếu bằng chứng | Tách xác minh kênh khỏi xác minh danh tính/quan hệ |
| Quyền/cho phép | Chủ thể được phép, người bệnh liên quan, hành động, phạm vi dữ liệu, căn cứ, hiệu lực, trạng thái thu hồi | Không suy ra quyền từ việc trùng số hoặc từ người trả tiền |
| Tài khoản truy cập | Chủ thể tài khoản, cơ chế xác thực, quyền được gán | Tài khoản không đồng nhất với điểm liên hệ |
| Yêu cầu thay đổi | Đối tượng, giá trị trước/sau, lý do, người yêu cầu, người duyệt nếu cần | Theo dõi thay đổi số, sửa liên kết và xử lý hồ sơ nhầm |
| Sự kiện gửi thông báo | Đối tượng nghiệp vụ, người nhận dự kiến, liên kết kênh đã kiểm tra, loại thông báo, thời điểm, trạng thái gửi | Không chọn người bệnh bằng cách tra ngược từ số nhận tin |

### Các nguyên tắc toàn vẹn

1. Điện thoại trống không được biến thành một giá trị chung như `KHONG_CO` rồi dùng để nối tất cả người bệnh chưa có số. “Không có”, “chưa cung cấp”, “không sử dụng để liên hệ” và “không xác minh được” là các trạng thái khác nhau nếu quy trình cần phân biệt.
2. Chuẩn hóa định dạng hỗ trợ so khớp kênh, không chứng minh hai hồ sơ là một người. Chuẩn hóa cũng không được xóa mất thông tin gốc cần thiết để đối chiếu theo chính sách lưu trữ.
3. Một liên kết có thể đang hoạt động cho nhắc hẹn nhưng không được dùng để trả kết quả. Việc sửa mục đích này không tự sửa các liên kết của người bệnh khác.
4. Mọi lịch hẹn đã xác nhận người bệnh phải tham chiếu mã người bệnh cụ thể, không chỉ giữ điện thoại và tên tự do. Nếu cho phép đặt lịch trước khi xác minh, trạng thái này phải rõ và phải được giải quyết trước bước nghiệp vụ yêu cầu danh tính đã xác nhận.
5. Dữ liệu liên hệ có lịch sử hiệu lực. Không sửa hồi tố người nhận thực tế của tin đã gửi hoặc xóa dấu vết số từng được khai báo.
6. Trước khi gửi tin đang chờ, cần kiểm tra lại liên kết còn hiệu lực và quyền dùng kênh còn phù hợp; không tiếp tục gửi tới số cũ chỉ vì hàng đợi đã được tạo trước đó.

Nếu hệ thống hiện có đặt ràng buộc “một số điện thoại chỉ được thuộc một người bệnh”, BA cần chỉ ra các luồng bị chặn: đặt lịch cho con, tiếp nhận người cao tuổi nhờ người chăm sóc, nhiều người không có số riêng. Không giải quyết bằng cách nhập số giả, thêm ký tự tùy tiện hoặc tạo hồ sơ dùng chung.

## 5. Luồng tra cứu và chọn hồ sơ tại đặt lịch, tiếp nhận

### Bước 1: Xác định người liên hệ và người sử dụng dịch vụ

Hỏi và ghi riêng “ai đang đặt lịch” với “lịch này dành cho ai”. Với người hỗ trợ, ghi nhận phạm vi hành động được phép thay vì tự coi họ là người bệnh.

### Bước 2: Tìm ứng viên theo kênh

Với nhân viên có quyền tra cứu, tìm theo số điện thoại có thể trả về không có, một hoặc nhiều ứng viên. Số lượng kết quả không phải kết luận danh tính.

- **Không có ứng viên:** không lập tức kết luận là người mới. Có thể người bệnh đã đổi số hoặc chưa có số; tra cứu tiếp bằng dữ liệu phù hợp được phép.
- **Một ứng viên:** kiểm tra thông tin nhận diện theo quy trình, không tự chọn chỉ vì duy nhất một kết quả.
- **Nhiều ứng viên:** hiển thị vừa đủ để nhân viên phân biệt trong phạm vi quyền; chọn từng người bệnh sau xác minh. Không tự chọn hồ sơ mới nhất, hồ sơ có lượt khám gần nhất hoặc hồ sơ có cùng họ.

Kênh tự phục vụ không được công khai danh sách người bệnh dùng chung số. Thông báo như “Số này đã gắn với 4 hồ sơ” có thể làm lộ sự tồn tại của hồ sơ. Phản hồi tra cứu và khôi phục tài khoản cần được thiết kế tránh việc dò số để biết ai có hồ sơ tại cơ sở.

### Bước 3: Đối chiếu bằng chứng phù hợp

Nhân viên đối chiếu các yếu tố nhận diện được chính sách cho phép, ưu tiên người yêu cầu tự cung cấp thông tin thay vì nhân viên đọc sẵn dữ liệu nhạy cảm để họ chỉ trả lời “đúng”. Nhiều yếu tố phù hợp có thể tăng độ tin cậy, nhưng không có công thức cứng rằng “đúng hai trường là luôn đủ”. Trường hợp tên phổ biến, dữ liệu cũ hoặc mâu thuẫn phải chuyển luồng kiểm tra thêm.

Không yêu cầu thu thập quá mức chỉ để khắc phục thiết kế nhận diện bằng điện thoại. Người không có số riêng cần có phương án tiếp nhận khác, không bị buộc dùng thông tin của người khác làm danh tính của mình.

### Bước 4: Gắn nghiệp vụ với đúng người bệnh

Sau khi chọn đúng hồ sơ, tạo hoặc liên kết lịch hẹn với mã người bệnh. Khi đến cơ sở, xác nhận lại người thực tế được tiếp nhận rồi tạo lượt khám phù hợp. Mỗi người trong cùng gia đình có lịch hẹn và lượt khám riêng; có thể liên kết thành nhóm điều phối nếu cần nhưng không thay thế định danh riêng.

### Bước 5: Chọn kênh theo mục đích

Chọn điểm liên hệ còn hiệu lực của người bệnh đó, kiểm tra phạm vi thông báo và ghi nhận quyết định. Thông báo qua kênh dùng chung nên tối thiểu hóa nội dung. Nếu không có kênh được phép cho nội dung nhạy cảm, dùng phương án nhận thông tin khác đã được cơ sở chấp nhận, không mặc định gửi sang số của người nhà.


### Sơ đồ quyết định tra cứu và gửi thông báo

Sơ đồ dưới mô tả luồng nhân viên được phân quyền; cổng tự phục vụ không được dùng bước liệt kê hồ sơ ứng viên này để tiết lộ các hồ sơ chung số.

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu và xác định người sử dụng dịch vụ"] --> B["Kiểm tra quyền tra cứu của nhân viên"]
    B --> C{"Được phép tra cứu?"}
    C -->|Không| X["Từ chối tra cứu và ghi nhận quyết định"]
    C -->|Có| D["Tìm hồ sơ ứng viên bằng kênh liên hệ"]
    D --> E{"Có ứng viên phù hợp?"}
    E -->|Chưa có| F["Tìm bằng dữ kiện khác hoặc quy trình người chưa có số"]
    F --> G["Xác minh danh tính theo chính sách cơ sở"]
    E -->|Một hoặc nhiều| G
    G --> H{"Đủ căn cứ chọn đúng người?"}
    H -->|Chưa đủ| I["Chuyển kiểm tra thêm và chưa gắn nghiệp vụ xác nhận"]
    H -->|Đủ| J["Gắn mã người bệnh với lịch hẹn hoặc lượt khám"]
    J --> K["Kiểm tra hành động được phép và liên kết kênh còn hiệu lực"]
    K --> L{"Phù hợp mục đích gửi?"}
    L -->|Có| M["Gửi nội dung tối thiểu và lưu người nhận thực tế"]
    L -->|Không| N["Giữ tin và chọn phương án được phép khác"]
```

Không có hồ sơ ứng viên không đồng nghĩa được tạo người bệnh mới ngay. Nếu xác minh vẫn chưa đủ, luồng kiểm tra thêm phải giữ rõ trạng thái chờ, tránh biến thông tin liên hệ thành danh tính đã xác nhận.

## 6. Dùng số chung không đồng nghĩa với đặt trùng lịch

Cần tách ít nhất ba loại kiểm tra:

| Kiểm tra | Đối tượng so sánh | Vai trò của điện thoại |
|---|---|---|
| Gửi lại cùng yêu cầu đặt lịch | Mã yêu cầu/idempotency và kết quả đã xử lý | Không thay thế mã yêu cầu; cùng số có thể phát sinh nhiều yêu cầu hợp lệ |
| Nghi trùng lịch của một người | Cùng mã người bệnh, dịch vụ, thời gian và quy tắc trùng của cơ sở | Chỉ hỗ trợ tra cứu ban đầu, không làm khóa chống trùng |
| Xung đột nguồn lực | Nhân sự, phòng, thiết bị, khung giờ và sức chứa | Không liên quan việc hai người có cùng số |

Ví dụ, `NB-A01` và `NB-A02` dùng chung `TEL-GD-A`. Hai lịch ở hai nguồn lực còn chỗ là hai lịch hợp lệ. Nếu hai lịch cùng chiếm một nguồn lực không thể phục vụ đồng thời, phải xử lý xung đột nguồn lực, không báo “số điện thoại đã đặt lịch”.

Nếu `NB-A01` đặt lại cùng dịch vụ cùng khung giờ qua kênh khác, đó là nghi trùng trên cùng người bệnh. Quy tắc có thể cảnh báo để nhân viên xác minh hoặc chặn theo cấu hình; không tự hủy lịch cũ và không gộp hai người vì số trùng.

## 7. Gộp hồ sơ trùng: số điện thoại chỉ là tín hiệu

Trùng kênh liên hệ là tín hiệu yếu để phát hiện hồ sơ nghi trùng, không phải tiêu chí tự động gộp. Sai lầm gộp hai người có thể làm lẫn lịch sử lượt khám, chỉ định, kết quả, công nợ và quyền truy cập. Việc xử lý cần được kiểm soát riêng.

### Trước khi đề nghị gộp

- Xác minh hai hồ sơ thực sự của cùng một người theo chính sách đối chiếu.
- Ghi rõ thông tin phù hợp, thông tin mâu thuẫn và cách giải quyết mâu thuẫn. Cùng tên và cùng số chưa đủ, nhất là người cùng gia đình.
- Kiểm tra lịch hẹn đang hoạt động, lượt khám, chỉ định, kết quả, khoản thu, yêu cầu bảo hiểm và quyền đại diện liên quan.
- Xác định hồ sơ giữ lại, các mã cũ sẽ được dẫn chiếu ra sao, quyền nào cần rà soát lại và người có thẩm quyền duyệt.

### Khi gộp và sau gộp

Gộp hồ sơ không có nghĩa là gộp tất cả lịch hẹn, lượt khám hay chỉ định thành một. Các đối tượng vẫn giữ mã và nguồn gốc để đối soát. Hai khoản đã thu cũng không tự triệt tiêu hoặc cộng thành công nợ không có chứng từ.

Hệ thống cần lưu hồ sơ nguồn, đích, người thực hiện, người phê duyệt nếu có, lý do, thời điểm và các liên kết thay đổi. Quyền truy cập không được cộng dồn mù quáng từ cả hai hồ sơ. Nếu phát hiện gộp nhầm, phải có quy trình cô lập và sửa sai có kiểm soát, khôi phục liên kết đúng và xử lý các dữ liệu đã phát sinh sau gộp; không giả định chỉ “bấm hoàn tác” là giải quyết đủ.

Đặc biệt, gộp hồ sơ không được trở thành cách sửa một lịch hẹn hoặc lượt khám đã chọn nhầm người. Sai liên kết nghiệp vụ cần luồng sửa đúng đối tượng, có lưu vết và thẩm quyền tương ứng.

## 8. Thay số, thu hồi quyền và số đổi người sử dụng

### Thay số cho một người bệnh

Khi `NB-A01` yêu cầu không dùng `TEL-GD-A` nữa, cần xác minh người yêu cầu và quyền thay đổi, đóng hiệu lực liên kết của `NB-A01`, rồi thiết lập kênh mới nếu được xác minh. Không đóng liên kết của `NB-A02` chỉ vì hai người cùng dùng điểm liên hệ đó.

Các tin chờ gửi cho `NB-A01` phải được đánh giá lại. Nhật ký tin đã gửi trước thay đổi vẫn phản ánh kênh nhận thực tế lúc gửi. Người vận hành cần thấy phần nào đã gửi, phần nào bị giữ và phần nào đã chuyển kênh, không chỉ một trạng thái “cập nhật thành công”.

### Người nhận báo không còn liên quan

Nếu người đang giữ `TEL-R-B` nói không biết người bệnh có trong tin nhắc, không yêu cầu họ cung cấp thông tin sức khỏe của người bệnh để chứng minh. Ghi nhận phản ánh, tạm ngừng việc gửi tới liên kết bị nghi sai theo quy trình và chuyển xác minh qua kênh độc lập phù hợp. Không tiết lộ danh sách người bệnh gắn với số cho người phản ánh.

Một phản ánh không tự cho phép người đó sửa hồ sơ, xóa người bệnh hoặc đặt lại quyền tài khoản. Việc kiểm tra lại cần xử lý từng liên kết có liên quan trong phạm vi được giao, tránh vừa để tiếp tục rò rỉ vừa vô hiệu hóa hàng loạt liên kết hợp lệ mà không có kiểm tra.

### Thu hồi quyền người hỗ trợ

Thu hồi quyền xem hoặc đổi lịch không nhất thiết làm mất mọi chức năng của điểm liên hệ. Ngược lại, thay số nhận nhắc hẹn không mặc nhiên thu hồi một tài khoản đại diện đang có quyền độc lập. BA cần mô tả rõ mối quan hệ giữa hai thay đổi để không để sót quyền hoặc vô tình tước quyền hợp lệ.

## 9. Quyền truy cập và nội dung thông báo

Bảng dưới là phương án thảo luận, cần được cơ sở xác nhận trước khi trở thành yêu cầu triển khai.

| Vai trò | Quyền cần cho công việc | Giới hạn quan trọng |
|---|---|---|
| Nhân viên đặt lịch | Tra cứu tối thiểu để phân biệt người bệnh, tạo/đổi lịch trong phạm vi được giao | Không xem toàn bộ kết quả chỉ vì tra được điện thoại |
| Nhân viên tiếp nhận | Xác minh, chọn đúng hồ sơ và liên kết lượt khám | Không tự gộp khi thấy số giống nhau |
| Nhân viên quản lý hồ sơ được phân quyền | Điều tra nghi trùng, đề nghị/thực hiện gộp theo thẩm quyền | Không sửa lịch sử mà không lưu vết |
| Nhân viên viện phí | Khoản thu, phân bổ bên chi trả, chứng từ cần thiết cho nhiệm vụ | Không coi người trả tiền là người được xem dữ liệu sức khỏe |
| Nhân sự phụ trách kết quả | Quản lý/trả kết quả theo đúng chỉ định và quyền | Không gửi kết quả chỉ dựa trên OTP tới số dùng chung |
| Người bệnh | Truy cập dữ liệu của mình theo cơ chế xác thực và quyền áp dụng | Không thấy hồ sơ khác dùng chung số |
| Người hỗ trợ/đại diện | Chỉ các hành động và dữ liệu được phép cho đúng người bệnh | Không thừa hưởng quyền với toàn bộ hồ sơ gắn cùng số |

Thông báo nhắc hẹn trên kênh dùng chung có thể chỉ nêu có thông báo cần xem qua kênh bảo mật đã được cấp quyền. Không nên ghi bệnh, nội dung kết quả hoặc dịch vụ nhạy cảm vào bản xem trước. Dù thông báo đã được tối thiểu hóa, việc gửi vẫn cần có căn cứ dùng kênh; không coi nội dung ngắn là đủ để gửi cho bất kỳ ai.

Nếu hệ thống dùng đường dẫn truy cập, quyền mở đường dẫn phải gắn với người và phạm vi được phép. Một liên kết nằm trong SMS chung không nên tự trở thành chìa khóa mở toàn bộ hồ sơ chỉ vì người nhận có điện thoại.

## 10. Viện phí và bảo hiểm không được suy từ người giữ số

Trong một giao dịch có thể có bốn vai trò khác nhau: người bệnh, người đặt lịch, người nộp tiền và bên chịu chi phí cuối cùng. Một người có thể giữ nhiều vai trò, nhưng không được tự đồng nhất chúng.

Ví dụ giả lập cho dịch vụ `CD-A01` của `NB-A01`:

| Thành phần sau đối chiếu trong tình huống | Số tiền |
|---|---:|
| Tổng giá trị dịch vụ | 600.000 đồng |
| Phần bên bảo hiểm chịu đã được xác nhận trong ca giả lập | 360.000 đồng |
| Phần người bệnh/bên tự chi trả chịu | 240.000 đồng |

Người hỗ trợ `HT-A` dùng `TEL-GD-A` nộp 240.000 đồng. Điều này không làm `HT-A` trở thành người bệnh, không cấp quyền đọc kết quả cho họ và không chứng minh `NB-A02` cũng có quyền lợi bảo hiểm giống `NB-A01`.

Trong vận hành thực, quyền lợi và số phân bổ có thể chưa được xác nhận khi thu tiền. Yêu cầu cần tách **ước tính**, **đã xác nhận**, **đã thu**, **đã quyết toán**; không trình bày phần dự kiến là nghĩa vụ chi trả cuối cùng. Xác minh bảo hiểm gắn với đúng người bệnh, hồ sơ quyền lợi và dịch vụ, không gắn theo số điện thoại chung.

Nếu hủy một dịch vụ đã thu tiền, phải xử lý riêng trạng thái dịch vụ, khoản đã thu, quyền lợi đã ghi nhận và phương án hoàn/điều chỉnh chứng từ. Người được nhận hoàn và phương thức hoàn phải qua quy trình được phê duyệt, không mặc định chuyển tiền cho người đang giữ số điện thoại. Không xóa khoản thu để làm cho tổng tiền “khớp”.

## 11. Sản phẩm mẫu: vận hành với số liên hệ dùng chung

### Dữ liệu ban đầu

Các mã sau chỉ có ý nghĩa trong bài. Không có dữ liệu định danh thực.

| Hồ sơ | Dữ kiện người bệnh | Liên hệ | Trạng thái nghiệp vụ |
|---|---|---|---|
| `NB-A01` | Người bệnh A, người trưởng thành | `TEL-GD-A`, kênh người hỗ trợ `HT-A` | Có lịch `LH-A01`; chỉ cho phép `HT-A` hỗ trợ lịch hẹn |
| `NB-A02` | Người bệnh B, khác người A | `TEL-GD-A`, cũng do `HT-A` hỗ trợ | Có lịch `LH-A02`; quyền đối với B được ghi riêng |
| `NB-A03` | Hồ sơ nghi trùng với A; chưa có kết luận | `TEL-OLD-A` | Có chỉ định cũ `CD-A03`, cần đối chiếu trước khi gộp |
| `NB-A04` | Người bệnh C, không liên quan A và B | `TEL-R-B` | Kênh từng dùng nay có người phản ánh nhận nhầm tin |
| `NB-A05` | Người bệnh D, chưa cung cấp điện thoại | Không có điểm liên hệ điện thoại | Được tiếp nhận qua quy trình không có số riêng |

`HT-A` đã có quyền hỗ trợ lịch hẹn cho A và B theo hai ghi nhận riêng. Không có quyền xem kết quả của A hoặc B. Với A, đây là kênh được phép dùng để nhắc lịch, không phải kênh trả nội dung kết quả.

### Kịch bản đầu-cuối và đầu ra bàn giao

Bộ sản phẩm dưới đây là mẫu yêu cầu nghiệp vụ để cơ sở thẩm định, không phải cấu hình bắt buộc của một hệ thống. Nhánh mẫu bắt đầu từ hai lịch đã có trong bảng, đi qua tiếp nhận và kết thúc bằng đối chiếu dịch vụ, kết quả và kênh liên hệ. Giả định nhân viên đã xác minh đủ danh tính của A và B theo chính sách; chỉ định trả kết quả mang mã riêng `CD-KQ-A01`, không phải dịch vụ bị hủy `CD-A01`.

| Bước và đầu vào cụ thể | Quyết định nghiệp vụ | Đầu ra đầy đủ để kiểm tra |
|---|---|---|
| 1. `HT-A` yêu cầu xem lại lịch A/B qua `TEL-GD-A` | Kiểm tra riêng quyền hỗ trợ lịch của A và B; không suy từ cùng số | Hai quyết định quyền theo người bệnh; `LH-A01 → NB-A01`, `LH-A02 → NB-A02`; không tạo hồ sơ gia đình chung |
| 2. Gửi lại mã yêu cầu đã tạo `LH-A01`, cùng nội dung | Tra kết quả đã xử lý trước khi tạo lịch | Trả `LH-A01`, không sinh lịch mới; một yêu cầu mới thì kiểm tra mã A, dịch vụ, thời gian và nguồn lực theo mục 6 |
| 3. A đến theo `LH-A01`; B vẫn giữ `LH-A02` | Xác nhận người thực tế được tiếp nhận là A | `LK-A01 → NB-A01`, tham chiếu `LH-A01`; không thay người của lịch B và không tạo lượt khám cho B chỉ vì chung số |
| 4. Trong `LK-A01`, ghi nhận `CD-A01` trị giá 600.000 đồng, chưa thực hiện | Ghi riêng bên chịu tiền và người nộp | Phân bổ đã xác nhận: bảo hiểm 360.000 đồng, tự chi trả 240.000 đồng; thực thu tự chi trả 240.000 đồng do `HT-A` nộp; thực thu bảo hiểm 0 đồng; mọi dòng tham chiếu `CD-A01/NB-A01` |
| 5. Có phê duyệt hủy `CD-A01` | Dừng dịch vụ; điều chỉnh nghĩa vụ và quyền lợi; xác minh người/phương thức nhận hoàn qua quy trình riêng | Dịch vụ đã hủy; điều chỉnh phân bổ bảo hiểm 360.000 đồng và phần tự chi trả 240.000 đồng về 0; khoản thực thu 240.000 đồng chờ hoàn; không tạo khoản hoàn bảo hiểm vì chưa thu |
| 6. Hoàn được duyệt và có bằng chứng thành công | Kết thúc khoản phải hoàn đúng đối tượng; kiểm soát gửi lại yêu cầu | Hoàn 240.000 đồng đúng một lần, liên kết chứng từ thu gốc và điều chỉnh; nghĩa vụ cuối 0, thu ròng 240.000 − 240.000 = 0 đồng; không mặc định người giữ số là người nhận tiền |
| 7. `CD-KQ-A01` đã có `KQ-A01/v1`; có phê duyệt điều chỉnh thành `v2` | Giữ đúng người/chỉ định; phân biệt quyền xem bản hiện hành và lịch sử | `v2` hiện hành, liên kết thay thế `v1`, lý do, người tạo/duyệt, thời điểm và lịch sử phát hành; không xóa `v1`; từ chối yêu cầu tải của `HT-A` vì chỉ có quyền lịch hẹn |
| 8. A ngừng dùng `TEL-GD-A`, B vẫn dùng; còn tin chờ | Đóng liên kết của A sau xác minh; kiểm tra từng tin ở thời điểm gửi | Tin của A qua kênh hết hiệu lực bị giữ; tin nhắc B tiếp tục nếu quyền và mục đích còn hợp lệ; nhật ký tin đã gửi không bị viết lại; kết quả của A chỉ được tiếp cận qua phương án có quyền |

**Ba điểm phân tích thiết kế:**

1. **Khóa theo người và đối tượng nghiệp vụ:** Tách hai mã người bệnh và giữ chuỗi `NB-A01 → LH-A01 → LK-A01 → CD-A01` để không gộp lịch, kết quả hay khoản thu của A với B. Điện thoại chỉ nằm trong liên kết kênh, nên thay kênh không đổi các mã này.
2. **Quyền theo hành động và thời điểm:** Quyền đổi lịch không kéo theo quyền tải kết quả hoặc nhận hoàn. Kiểm tra lại trước khi gửi tin hay thực hiện hành động tránh dùng quyền đã hết hiệu lực từ lúc lập hàng đợi.
3. **Trạng thái và chứng từ độc lập:** Hủy dịch vụ không tự tạo bằng chứng hoàn; điều chỉnh kết quả không xóa bản cũ. Nhờ giữ chứng từ gốc, phiên bản và nhật ký, cơ sở đối chiếu được việc gì đã xảy ra thay vì chỉ nhìn một nhãn “xong”.

**Nhánh ngoại lệ:** Nếu lệnh hoàn ở bước 6 bị gián đoạn và chưa biết kết quả, giữ trạng thái “chờ đối chiếu”, kiểm tra giao dịch cũ theo cùng mã tham chiếu trước khi quyết định thử lại; không cấp một lệnh hoàn mới mù quáng. Nếu `NB-A03` được xác minh là cùng A trong một nhánh gộp riêng, giữ dẫn chiếu nguồn–đích, mã `CD-A03` và lịch sử; không nhập `CD-A03` vào `CD-A01` hoặc tự cộng quyền. Hai nhánh này không làm thay đổi dữ kiện bài tập khác.

## 12. Chuyển thành yêu cầu và tiêu chí nghiệm thu

Các tiêu chí sau dùng để kiểm thử nghiệp vụ trên dữ liệu giả lập, không dùng số thật hoặc môi trường gửi tin thật.

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| SDT-01 | A01 và A02 khai cùng `TEL-GD-A` | Lưu hai liên kết riêng; không tự gộp, không từ chối chỉ vì trùng số |
| SDT-02 | A01 bổ sung `TEL-NEW-A` | Mã người bệnh không đổi; kênh cũ được xử lý theo hiệu lực, không tạo một người mới chỉ vì số mới |
| SDT-03 | Tra cứu ra một ứng viên qua điện thoại | Vẫn có bước xác minh trước khi liên kết người bệnh hoặc cấp quyền |
| SDT-04 | Nhân viên đặt lịch tra cứu ra nhiều hồ sơ | Có luồng phân biệt và chọn đúng người; chỉ hiển thị dữ liệu thuộc quyền, không tự chọn hồ sơ đầu tiên |
| SDT-05 | Tài khoản tự phục vụ dùng chung số nhận OTP | Không được xem danh sách hồ sơ hoặc kết quả chưa được cấp quyền |
| SDT-06 | A01 và A02 đặt hai lịch như tình huống | Kiểm tra đúng người và nguồn lực; không báo trùng theo điện thoại |
| SDT-07 | Cùng yêu cầu tạo lịch được gửi lại | Không tạo thêm lịch; phản hồi kết quả xử lý trước đó theo mã yêu cầu |
| SDT-08 | Đề nghị gộp A01 và A02 chỉ vì số giống | Không cho tự động gộp; ghi nhận lý do và chuyển xử lý phù hợp |
| SDT-09 | A01/A03 được xác minh và phê duyệt gộp | Giữ mã nghiệp vụ, nguồn gốc, lịch sử, quyền đã rà soát; không làm mất chỉ định cũ |
| SDT-10 | A ngừng dùng số chung trong lúc có tin chờ | Tin của A được kiểm tra lại, không gửi qua liên kết hết hiệu lực; tin của B không bị vô hiệu hóa theo A |
| SDT-11 | Người giữ số báo nhận nhầm tin của C | Có luồng bảo vệ kênh nghi sai, không tiết lộ danh tính/lịch sử của C, không cho người báo tự sửa hồ sơ C |
| SDT-12 | Hủy `CD-A01` và gửi lại yêu cầu hoàn | Điều chỉnh đúng phần 360.000/240.000 đồng của ca; hoàn tối đa một lần khoản thực thu 240.000 đồng, sau xác minh đúng người nhận |
| SDT-13 | Điều chỉnh `KQ-A01` từ v1 sang v2 | Lưu đủ dấu vết; giữ liên kết chỉ định/người bệnh; người không có quyền bị từ chối dù có OTP |
| SDT-14 | Tiếp nhận D chưa có điện thoại | Có phương án nghiệp vụ phù hợp; không phải nhập số giả để vượt ràng buộc |
| SDT-15 | Hai nhân viên cùng sửa liên kết của A | Phát hiện dữ liệu đã đổi hoặc có kiểm soát phiên bản; không ghi đè im lặng quyết định mới hơn |
| SDT-16 | Yêu cầu gửi thông báo đang chờ nhưng quyền người hỗ trợ vừa bị thu hồi | Kiểm tra quyền hiện hành trước khi gửi; không dựa duy nhất vào ảnh chụp quyền lúc tạo hàng đợi |

Ngoài kiểm tra kết quả màn hình, cần kiểm tra liên kết người bệnh–lịch hẹn–lượt khám–chỉ định–kết quả, phân bổ viện phí, quyền truy cập và nhật ký. Một giao diện hiện đúng tên chưa chứng minh dữ liệu phía sau đã gắn đúng người.

## 13. Những quyết định BA cần chốt với cơ sở y tế

- Ai được tra cứu theo số; ở mỗi kênh được thấy những trường nào để phân biệt người bệnh mà không lộ quá mức?
- Khi nào danh tính được coi là đủ xác minh cho đặt lịch, tiếp nhận, đổi thông tin, xem kết quả và nhận hoàn? Các hành động này không nhất thiết cùng mức yêu cầu.
- Người hỗ trợ được làm gì cho từng người bệnh; căn cứ nào xác lập, ai duyệt, khi nào hết hiệu lực và thu hồi ra sao?
- Định nghĩa trùng lịch là gì; phân biệt yêu cầu gửi lại, lịch của một người và xung đột nguồn lực như thế nào?
- Khi số đổi người giữ hoặc có phản ánh nhận nhầm, tạm dừng phần nào, ai xử lý, xác minh bằng kênh nào và ai theo dõi đến khi kết thúc?
- Khi gộp hồ sơ hoặc sửa liên kết nhầm, hệ thống nào liên quan cần nhận thay đổi, ai kiểm tra quyền, kết quả và viện phí không bị lẫn?
- Loại thông báo nào được dùng kênh chung; nếu không có kênh phù hợp thì phương án thay thế là gì?
- Những trạng thái nào là ước tính, đã xác nhận, đã thu, cần điều chỉnh và đã hoàn; mỗi bên chịu phần nào, chứng từ nào chứng minh?
- Dữ liệu và bằng chứng nào cần giữ, ai được xem nhật ký và cách kiểm soát xuất dữ liệu để số điện thoại không thành công cụ dò hồ sơ?

Một yêu cầu tốt không chỉ viết “cho phép trùng số điện thoại”. Nó phải cho biết hệ thống tìm ứng viên ra sao, xác minh và chọn người thế nào, giới hạn quyền ở đâu, xử lý đổi kênh như thế nào và chứng minh được lịch, kết quả, viện phí vẫn thuộc đúng người bệnh. Khi các ranh giới này rõ, cơ sở vừa phục vụ được người dùng chung kênh liên hệ, vừa giảm nguy cơ nhầm hồ sơ và tiết lộ thông tin.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ép điện thoại duy nhất trên toàn bộ hồ sơ; nhân viên thêm ký tự để tạo người thứ hai | Đồng nhất kênh với người, làm thất lạc liên hệ hoặc tạo hồ sơ dùng chung cho cả gia đình | Cho phép nhiều liên kết người bệnh–kênh với mục đích/hiệu lực riêng; A và B giữ mã riêng dù cùng `TEL-GD-A` |
| Tìm ra một hồ sơ là tự chọn, hoặc tìm nhiều hồ sơ thì chọn bản mới nhất | Coi kết quả tìm kiếm là bằng chứng; số nhập sai/đổi người dùng dẫn đến tiếp nhận nhầm | Xác minh danh tính trước khi gắn lịch/lượt khám; dữ liệu mâu thuẫn chuyển kiểm tra thêm, không tự chọn ứng viên |
| OTP đúng thì cho tải mọi kết quả cùng số | Nhầm xác thực kênh với danh tính và quyền; người hỗ trợ đọc dữ liệu không được phép | Kiểm tra chủ thể, người bệnh, hành động, phạm vi phiên bản và hiệu lực; `HT-A` chỉ hỗ trợ lịch nên bị từ chối tải `KQ-A01` |
| Chặn lịch B vì A đã đặt bằng số chung, hoặc dùng số làm khóa chống gửi lại | Trộn ba loại trùng, vừa chặn lịch hợp lệ vừa tạo lặp khi gửi lại từ kênh khác | Cùng mã yêu cầu/cùng nội dung trả lịch cũ; yêu cầu mới kiểm tra theo người/dịch vụ/thời gian; kiểm tra sức chứa nguồn lực riêng |
| Gộp A01/A02 theo số và cộng dồn quyền | Xem liên hệ chung là quan hệ danh tính, làm lẫn kết quả và viện phí | Không gộp hai người đã phân biệt; gộp A01/A03 chỉ sau xác minh, duyệt và rà soát dẫn chiếu, quyền, chứng từ |
| Hủy dịch vụ là xóa khoản thu hoặc hoàn 600.000 đồng cho người gọi | Nhầm nghĩa vụ với tiền thực thu và quyền nhận hoàn; mất đối soát hoặc hoàn vượt | Giữ chứng từ gốc, điều chỉnh phân bổ 360.000/240.000; chỉ hoàn khoản thực thu 240.000 đồng đúng người/phương thức, kiểm soát lặp |
| Thay kênh A thì cập nhật cả B; tin chờ vẫn gửi theo dữ liệu cũ | Sửa ở cấp giá trị điện thoại thay vì từng liên kết; tiếp tục gửi sai hoặc tước kênh hợp lệ | Đóng đúng liên kết A, kiểm tra hiệu lực trước gửi, giữ B nếu còn hợp lệ; không sửa hồi tố nhật ký người nhận thực tế |

## Bài thực hành

Năm bài là năm nhánh độc lập trên dữ liệu giả lập ở mục 11, không cộng dồn kết quả xử lý. Dùng token `TEL-` như dữ liệu ký hiệu, không kết nối hệ thống gửi tin hay thanh toán thật. Trình tự đi từ phân loại kiểm tra đến xử lý ngoại lệ và thiết kế kiểm soát tổng hợp.

1. **Phân loại kiểm tra đặt lịch.** A và B cùng cần lịch ở buổi giả lập `BUOI-01`. `LH-A01` dùng nguồn lực `NL-01`; `LH-A02` dùng `NL-02`. Hai nguồn lực còn chỗ. Xác định có nên báo trùng chỉ vì `TEL-GD-A` không. Sau đó A gửi lại đúng yêu cầu đã tạo `LH-A01` và tiếp tục gửi một yêu cầu mới cùng dịch vụ, cùng khung giờ. Hai trường hợp này cần kiểm tra khác nhau ra sao? Đầu ra: bảng ba loại kiểm tra với điều kiện so sánh, quyết định và mã lịch được giữ; giả định yêu cầu gửi lại giữ nguyên mã và nội dung.
2. **Xử lý nghi trùng hồ sơ.** Nhân viên nhận đề nghị gộp `NB-A01` và `NB-A02` vì cùng số. Đồng thời `NB-A03` có thông tin nghi trùng với A nhưng số khác. Nêu quyết định và bằng chứng còn cần ở từng cặp. Nếu xác minh được A01 và A03 là cùng người, `CD-A03` và các mã gốc phải được giữ liên kết như thế nào? Đầu ra: hai quyết định riêng cho hai cặp, danh sách bằng chứng cần bổ sung và bản mô tả liên kết sau gộp kèm kiểm tra quyền/viện phí.
3. **Hủy dịch vụ đã thu tiền.** Trong lượt khám `LK-A01` của A, chỉ định `CD-A01` chưa thực hiện, có giá trị và phân bổ đúng như bảng viện phí ở mục 10. `HT-A` đã nộp 240.000 đồng; chưa thu khoản nào từ bảo hiểm. Người có thẩm quyền phê duyệt hủy dịch vụ theo quy trình nội bộ. Xác định những trạng thái, khoản tiền và quyền cần kiểm tra trước khi hoàn, biết rằng người gọi từ `TEL-GD-A` không tự có quyền nhận hoàn. Đầu ra: bảng trước/sau cho nghĩa vụ từng bên, thực thu, khoản chờ hoàn, chứng từ và điều kiện chuyển sang đã hoàn; nêu kiểm soát yêu cầu gửi lại.
4. **Điều chỉnh kết quả và giới hạn quyền.** Kết quả `KQ-A01/v1` của một chỉ định khác đã được phát hành cho A. Đơn vị có thẩm quyền xác nhận cần điều chỉnh nội dung thành `v2`. `HT-A` nhập được OTP từ `TEL-GD-A` và yêu cầu tải cả hai phiên bản. Xác định xử lý quyền, việc lưu vết điều chỉnh và kênh thông báo. Không đánh giá nội dung chuyên môn của kết quả. Đầu ra: quyết định cấp/từ chối tải cho từng loại phiên bản, danh sách trường lưu vết và đường thông báo hợp lệ.
5. **Thiết kế kiểm soát tổng hợp kênh liên hệ.** Người đang giữ `TEL-R-B` phản ánh không liên quan C. A yêu cầu ngừng liên hệ qua `TEL-GD-A` nhưng B vẫn dùng kênh này. Phân tích hai yêu cầu độc lập, kể cả các tin đang chờ gửi. Đầu ra: bảng quyết định cho từng liên kết của A/B/C, tin chờ, tin đã gửi và quyền hỗ trợ độc lập; bổ sung một tiêu chí kiểm thử khi hai nhân viên cùng cập nhật liên kết A.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>


**Bài 1:** Không báo trùng theo số chung. Hai lịch cho hai người, hai nguồn lực phù hợp là hợp lệ. Với yêu cầu gửi lại có cùng mã yêu cầu, trả lại kết quả đã tạo để tránh tạo thêm lịch. Với yêu cầu mới, kiểm tra nghi trùng trên mã A, dịch vụ và thời gian; xử lý theo quy tắc được xác nhận. Nếu thay dữ kiện thành cùng nguồn lực chỉ phục vụ được một người, phải báo xung đột nguồn lực riêng.

**Bài 2:** Không gộp A01 với A02. Đây là hai người đã được phân biệt. A01 và A03 cần đối chiếu danh tính, dữ liệu mâu thuẫn và tác động liên kết trước khi phê duyệt; số khác không loại trừ khả năng trùng. Nếu được gộp, hồ sơ nguồn có dấu vết dẫn đến hồ sơ giữ lại, `CD-A03` vẫn là chỉ định có mã riêng, lượt khám và kết quả cũ không bị viết lại như thể ban đầu cùng được tạo từ hồ sơ đích. Phải rà soát quyền và viện phí liên quan.

**Bài 3:** Hủy được phê duyệt không có nghĩa là đã hoàn tiền. Dịch vụ dừng thực hiện theo trạng thái quy định; nghĩa vụ thu 600.000 đồng được điều chỉnh qua giao dịch có lưu vết. Phần phân bổ bảo hiểm 360.000 đồng cần được hủy/điều chỉnh trong đối chiếu; vì chưa thu bảo hiểm nên không ghi hoàn 360.000 đồng cho bảo hiểm. Khoản tự chi trả đã thu 240.000 đồng trở thành khoản phải hoàn theo tình huống. Chỉ khi hoàn đúng đối tượng, đúng phương thức được duyệt và có bằng chứng thành công mới ghi đã hoàn. Không hoàn 600.000 đồng cho `HT-A`, không hoàn hai lần khi yêu cầu được gửi lại. Giữ liên kết khoản thu gốc và chứng từ điều chỉnh; số dư cuối cùng của riêng dịch vụ đã hủy là 0 sau khi xử lý đầy đủ. Quyền được phê duyệt hủy dịch vụ và quyền phê duyệt/nhận hoàn có thể khác nhau.

**Bài 4:** OTP chỉ chứng minh khả năng tiếp cận `TEL-GD-A`; `HT-A` không có quyền tải kết quả nên không được cấp quyền chỉ vì OTP đúng. Bản `v2` tham chiếu đúng chỉ định, lưu lý do, người tạo/duyệt, thời điểm, quan hệ thay thế `v1` và lịch sử đã phát hành. Bản cũ được kiểm soát trạng thái, không xóa dấu vết hoặc để hiển thị như kết quả hiện hành. Người có quyền nhận được thông báo/tiếp cận bản mới theo quy trình; không gửi nội dung kết quả ra kênh nhắc hẹn dùng chung. Việc ai được xem lịch sử phiên bản là một quyền phải xác định, không mặc nhiên mở cả hai bản cho mọi người nhận thông báo.

**Bài 5:** Với C, giữ/tạm dừng các tin tới liên kết nghi sai theo quy trình, xác minh qua kênh phù hợp và không tiết lộ dữ liệu cho người phản ánh. Với A, đóng liên kết dùng để liên hệ qua `TEL-GD-A` sau bước xác minh cần thiết; với B, giữ liên kết hợp lệ của B. Tin chờ gửi phải được kiểm tra lại theo từng người bệnh và mục đích. Nhật ký tin đã gửi không bị sửa thành đã gửi tới kênh mới. Quyền hỗ trợ được kiểm tra riêng: đóng kênh nhắc hẹn của A không tự thu hồi tài khoản đại diện có căn cứ độc lập, còn phản ánh của người giữ số C không cấp quyền sửa hồ sơ. Khi hai nhân viên cùng sửa liên kết A, bản lưu sau phải phát hiện phiên bản đã đổi và yêu cầu đối chiếu, không ghi đè im lặng trạng thái hết hiệu lực.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “không có hồ sơ nào theo số vừa nhập” chưa chứng minh đây là người bệnh mới?
2. Xác minh OTP, xác minh danh tính và xác lập quyền xem kết quả trả lời ba câu hỏi khác nhau nào?
3. Trong mô hình dữ liệu, mục đích và hiệu lực dùng số chung nên gắn với giá trị điện thoại toàn cục hay từng liên kết người bệnh–kênh? Vì sao?
4. Người bệnh thay kênh liên hệ thì lịch hẹn, lượt khám và chỉ định có cần đổi mã không? Điều gì cần thay đổi thực sự?
5. Vì sao biết người nộp tiền chưa đủ để quyết định người nhận hoàn hoặc người xem kết quả?
6. Nếu lưu `v2` đè lên `v1` rồi chỉ ghi “đã sửa”, việc đối chiếu và truy cập có thể sai ở đâu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Người bệnh có thể đổi số, không có số hoặc số đã được nhập sai. Cần tra cứu thêm bằng dữ kiện được phép và xác minh trước khi quyết định tạo hồ sơ mới; nếu không sẽ làm tăng hồ sơ trùng.
2. OTP kiểm tra khả năng tiếp cận kênh tại thời điểm xác thực; xác minh danh tính xác định người sử dụng dịch vụ là ai; xác lập quyền xác định chủ thể được làm gì, cho người bệnh nào, trong phạm vi và thời gian nào. Một bằng chứng không tự trả lời thay cả ba câu hỏi.
3. Gắn với từng liên kết vì cùng một kênh có thể dùng nhắc lịch cho A nhưng không dùng trả kết quả, trong khi liên kết của B có hiệu lực khác. Cờ toàn cục sẽ áp đặt hoặc thu hồi nhầm quyền dùng kênh của người khác.
4. Không đổi mã chỉ vì đổi kênh: các đối tượng vẫn thuộc đúng người bệnh ban đầu. Cần cập nhật hiệu lực liên kết, xác minh kênh thay thế và kiểm tra tin chờ; lịch sử gửi giữ người nhận/kênh thực tế.
5. Người nộp tiền là vai trò giao dịch, không chứng minh thẩm quyền nhận hoàn hay quyền dữ liệu sức khỏe. Mỗi quyết định cần căn cứ và phê duyệt đúng phạm vi; không lấy quyền đọc kết quả làm điều kiện mặc định của người thanh toán.
6. Mất nội dung từng phát hành, lý do, người duyệt và quan hệ thay thế nên không biết ai đã nhận bản nào. Giữ phiên bản và trạng thái hiện hành/lịch sử giúp đối chiếu; quyền xem lịch sử vẫn phải kiểm tra, không mở mọi bản cho người chỉ được nhận thông báo.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Kiểm thử A/B chung `TEL-GD-A`: hai mã người bệnh và hai liên kết riêng được lưu, không tự gộp hoặc chặn.
- [ ] Kiểm thử số tìm ra không có, một và nhiều ứng viên: cả ba nhánh đều có quyết định xác minh trước khi chọn/tạo hồ sơ.
- [ ] Kiểm thử người chưa có số như D: tiếp nhận bằng quy trình hợp lệ, không nhập số giả để vượt ràng buộc.
- [ ] Đối chiếu mã người bệnh trên lịch hẹn, lượt khám, chỉ định, kết quả và từng chứng từ; không đối chiếu bằng số điện thoại thay cho mã.
- [ ] Kiểm thử gửi lại cùng yêu cầu, yêu cầu mới nghi trùng và hết sức chứa nguồn lực: nhận ba kết quả đúng theo ba bộ điều kiện riêng.
- [ ] Thử tải kết quả bằng tài khoản `HT-A` chỉ có quyền hỗ trợ lịch và OTP hợp lệ: hệ thống vẫn từ chối tải.
- [ ] Kiểm thử gộp A01/A03 đã được duyệt: giữ mã nguồn/đích, dẫn chiếu `CD-A03`, lịch sử, và quyền sau rà soát; A01/A02 không bị gộp.
- [ ] Hủy `CD-A01`: phân bổ 360.000/240.000 đồng được điều chỉnh có vết, khoản chưa thu bảo hiểm không thành khoản hoàn; 240.000 đồng thực thu chỉ hoàn đúng một lần sau xác minh.
- [ ] Điều chỉnh `KQ-A01/v1` thành `v2`: bản mới hiện hành, bản cũ còn lịch sử, có lý do/người duyệt/thời điểm và giới hạn quyền từng loại bản.
- [ ] Đóng liên kết A, phản ánh số C và thu hồi quyền hỗ trợ được kiểm tra độc lập; tin chờ đánh giá lại trước gửi, tin B hợp lệ không bị vô hiệu hóa theo A.
- [ ] Kiểm tra bản xem trước và phản hồi tự phục vụ: không lộ danh sách hồ sơ cùng số, nội dung kết quả hay đường dẫn mở dữ liệu ngoài phạm vi quyền.
- [ ] Thử cập nhật đồng thời và kiểm tra nhật ký: phát hiện phiên bản cũ, không ghi đè im lặng; truy được người thực hiện/duyệt, thời điểm, đối tượng và quyết định, chỉ người được phân quyền xem được nhật ký.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được dùng để đối chiếu mô hình thông tin và kiểm soát nghiệp vụ. Bài tham chiếu bản **FHIR R4, v4.0.1** cố định, không khẳng định đây là phiên bản mới nhất hay thay thế chính sách/pháp luật áp dụng tại cơ sở; các quy tắc xác minh, hoàn tiền và thẩm quyền trong tình huống vẫn là giả định cần được cơ sở xác nhận.

1. [HL7 FHIR R4 – Patient](https://hl7.org/fhir/R4/patient.html)  
   Tra cứu `identifier`, `telecom`, `contact`, `link` và phần Patient.contact so với RelatedPerson để phân biệt định danh, điểm liên hệ, người liên hệ và dẫn chiếu hồ sơ cùng người.
2. [HL7 FHIR R4 – RelatedPerson](https://hl7.org/fhir/R4/relatedperson.html)  
   Tra cứu `patient`, `relationship`, `telecom`, `period` để mô hình hóa người liên quan theo từng người bệnh; thông tin quan hệ không tự thay thế quyết định cấp quyền.
3. [HL7 FHIR R4 – Consent](https://hl7.org/fhir/R4/consent.html)  
   Tra cứu cách biểu diễn cho phép/hạn chế theo chủ thể, hành động, mục đích và thời gian trong bối cảnh chính sách; dùng để đặt câu hỏi về phạm vi quyền, không kết luận hiệu lực pháp lý chỉ từ một bản ghi.
4. [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html)  
   Tra cứu việc ghi sự kiện truy cập và quyết định quyền, kiểm soát người được xem nhật ký, cùng ranh giới với nguồn gốc dữ liệu; hỗ trợ thiết kế bằng chứng khi đổi liên hệ, gộp hồ sơ và điều chỉnh thông tin.
