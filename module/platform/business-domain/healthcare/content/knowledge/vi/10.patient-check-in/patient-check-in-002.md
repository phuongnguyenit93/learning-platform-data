# Tiếp nhận người đến trực tiếp chưa đặt lịch

> **Trọng tâm bài học:** Phân tích luồng người đến trực tiếp từ xác minh hồ sơ, đối chiếu lịch/lượt đến cấp suất và bàn giao có xác nhận. **Nguyên tắc cốt lõi:** Một lần chốt hợp lệ phải truy hồi được đúng kết quả khi đổi quầy hoặc thử lại; ghi nhận đã đến hay in được phiếu chưa đủ để tuyên bố đã tiếp nhận.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, yêu cầu đến trực tiếp, lịch hẹn, lượt, suất, chỉ định và kết quả qua các liên kết tại quầy.
- Tính số suất còn có thể cấp của một phiên từ các nhóm cam kết không chồng lặp và xác định khi nào cần kiểm tra lại.
- Viết tiêu chí nghiệm thu cho hai quầy cùng thao tác, mất phản hồi sau chốt và yêu cầu nghi trùng khác mã.
- Thiết kế gói bàn giao có đầu mối theo dõi, xác nhận đích nhận và quy tắc gửi lại không nhân đôi hàng chờ.
- Kiểm chứng quyền xem/sửa, mức dữ liệu được hiển thị và dấu vết khi liên kết sai hồ sơ hoặc nghi trùng.
- Đối chiếu phần viện phí từng bên chịu, khoản đã thu và khoản hoàn đang chờ mà không biến trở ngại hành chính thành điều kiện trì hoãn hỗ trợ y tế.

## 1. Tiếp nhận trực tiếp là cam kết nghiệp vụ gì?

Một người đến quầy và nói “tôi chưa đặt lịch” mới thể hiện **kênh đến trực tiếp**, chưa chứng minh rằng người đó chưa có hồ sơ, chưa có lịch trong hệ thống hoặc chưa có lượt đang mở. Nhân viên cần xác minh đúng người, kiểm tra các liên kết hiện có và xác nhận khả năng bố trí trước khi cấp một lượt mới.

Bài học thuộc phân tích nghiệp vụ vận hành cơ sở y tế: từ nhận yêu cầu tại quầy đến bàn giao hành chính cho bộ phận tiếp theo. Kiến thức BA tổng quát không được nhắc lại. Trọng tâm là các quyết định đặc thù: tìm đúng hồ sơ người bệnh, nhận biết yêu cầu trùng, phân biệt chờ với đã tiếp nhận, kiểm soát năng lực và bảo vệ dữ liệu tại quầy.

> **Giới hạn an toàn:** Đây không phải quy trình phân loại lâm sàng, chẩn đoán hay điều trị. Quy tắc xếp hàng trong bài chỉ dành cho luồng hành chính thông thường. Khi cần hỗ trợ y tế, nhân viên kết nối ngay với nhân sự chuyên môn theo quy trình của cơ sở; không dùng việc thiếu giấy tờ, chưa rõ hồ sơ, hết suất hành chính, chưa xác minh bảo hiểm hay chưa thanh toán để trì hoãn hỗ trợ. Mọi tên, mã, năng lực, thời điểm và số tiền dưới đây đều giả lập.

Kết quả thành công không chỉ là in được phiếu. Cần trả lời được:

- Người đến đã được liên kết với hồ sơ nào, dựa trên căn cứ hành chính nào?
- Đây là yêu cầu mới, lịch có sẵn hay lượt đang diễn ra cần tiếp tục?
- Cơ sở đã chấp nhận bố trí hay mới ghi nhận nguyện vọng chờ?
- Suất phục vụ đã được ghi nhận vào năng lực nào, có bị cấp trùng không?
- Bộ phận nào đã nhận bàn giao, và người đến cần đến đâu tiếp theo?
- Các nội dung chưa rõ có người chịu trách nhiệm xử lý, thay vì biến mất sau khi đóng màn hình hay không?

## 2. Những đối tượng không được nhập làm một

| Đối tượng | Ý nghĩa tại quầy | Điều không thể suy ra chỉ từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh | Danh tính hành chính có thể được dùng qua nhiều lần đến | Có một lượt trong ngày; đã được bố trí phục vụ |
| Lịch hẹn | Kế hoạch bố trí trước cho một sự kiện cụ thể | Người đã đến; mọi điều kiện tiếp nhận đã hoàn tất |
| Yêu cầu đến trực tiếp | Bản ghi ghi nhận người vừa đến và nhu cầu hành chính | Đã có năng lực đáp ứng; đã mở lượt |
| Suất/năng lực của phiên | Giới hạn bố trí đã được đơn vị có thẩm quyền công bố | Số ghế trống hoặc số thứ tự còn nhỏ đồng nghĩa có thể nhận thêm |
| Lượt khám/lượt tiếp nhận nghiệp vụ | Một lần tương tác theo ranh giới lượt mà cơ sở đã quy định | Đã có chỉ định; đã thực hiện dịch vụ; đã có kết quả |
| Phiếu gọi/phiếu hàng chờ | Phương tiện điều phối đến quầy hoặc bộ phận | Mã hồ sơ người bệnh hoặc bằng chứng chắc chắn rằng đã được tiếp nhận |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ do vai trò có thẩm quyền lập | Được tự tạo khi quầy bấm tiếp nhận |
| Kết quả | Thông tin phát sinh từ quá trình chuyên môn và được quản lý theo quyền | Nội dung quầy được xem chỉ để tìm hồ sơ hoặc gọi số |

Một người có thể có nhiều lượt trong một khoảng thời gian vì những mục đích hợp lệ khác nhau. Vì vậy, “đã có lượt hôm nay” là tín hiệu cần đối chiếu mục đích, đơn vị và trạng thái, không phải lý do mặc định từ chối hoặc tự động tạo thêm lượt.

FHIR R4 tách `Patient` cho thông tin nhân khẩu/hành chính, `Appointment` cho cuộc hẹn, và `Encounter` cho tương tác với đơn vị cung cấp dịch vụ. Lịch hẹn có thể dẫn đến một hoặc nhiều lượt tương tác; ranh giới lượt phụ thuộc quy tắc tổ chức. Trong thiết kế này, luồng đến trực tiếp được phép không có lịch hẹn, còn số gọi quầy được quản lý riêng. Không tạo “lịch hẹn quá khứ” để làm đẹp báo cáo. Nguồn: [HL7 Patient](https://hl7.org/fhir/R4/patient.html), [HL7 Appointment](https://hl7.org/fhir/R4/appointment.html), [HL7 Encounter](https://hl7.org/fhir/R4/encounter.html).

## 3. Quy trình hành chính từ khi đến quầy đến khi bàn giao

### 3.1. Ghi nhận đã đến, chưa tuyên bố đã nhận

Nhân viên tạo hoặc truy hồi một yêu cầu đến trực tiếp với mã nội bộ, thời điểm đến và nguồn `WALK_IN`. Mã này giúp tìm lại yêu cầu khi đổi quầy hoặc mất kết nối; không thay thế định danh người bệnh.

Thông tin ban đầu chỉ cần đủ để hỗ trợ bước kế tiếp: nhu cầu hành chính do người đến cung cấp, kênh trao đổi phù hợp và trạng thái xác minh. Nếu hệ thống cấp số ngay tại cửa, phiếu phải ghi rõ “chờ tiếp nhận hành chính”, không ghi “đã đăng ký thành công” khi chưa bố trí được suất.

Không tự suy luận khoa, thứ tự ưu tiên y tế hoặc dịch vụ chuyên môn từ lời mô tả của người đến. Trường hợp cần quyết định chuyên môn được chuyển cho người có thẩm quyền; quầy chỉ ghi trạng thái bàn giao và thông tin tối thiểu cần thiết.

### 3.2. Xác minh người và tìm hồ sơ sẵn có

Phân biệt hai thao tác:

1. **Tìm ứng viên hồ sơ:** dùng thông tin người đến chủ động cung cấp để tìm kiếm trong phạm vi được phép.
2. **Xác minh ứng viên đúng người:** đối chiếu các thông tin theo chính sách nhận diện được cơ sở phê duyệt trước khi liên kết yêu cầu vào hồ sơ.

Trong tình huống học tập, cơ sở yêu cầu đối chiếu hai thông tin hành chính độc lập phù hợp với người đến. Đây là giả định của bài, không phải tuyên bố rằng mọi cơ sở hoặc mọi hoàn cảnh đều có một bộ giấy tờ bắt buộc giống nhau.

Các nguyên tắc thiết kế:

- Không chọn bản ghi đầu tiên chỉ vì trùng tên, giống số điện thoại hoặc có điểm khớp cao nhất.
- Số điện thoại có thể dùng chung hoặc thay đổi. Mã phiếu hàng chờ cũng không phải định danh cá nhân.
- Kết quả tìm kiếm chỉ hiện thông tin vừa đủ cho đối chiếu; không mở lịch sử kết quả, đơn thuốc hay toàn bộ thông tin bảo hiểm để “nhìn cho chắc”.
- Hỏi người đến tự cung cấp thông tin, thay vì đọc lớn dữ liệu của các ứng viên để họ chọn. Khi cần làm rõ riêng tư, chuyển sang cách trao đổi kín đáo.
- Nếu người đi cùng cung cấp thông tin, xác định vai trò và phạm vi hỗ trợ theo quy trình cơ sở. Quan hệ tự khai không tự động cấp quyền xem dữ liệu hay nhận kết quả.
- Nếu chưa đủ căn cứ, ghi `CẦN_LÀM_RÕ_DANH_TÍNH` và chuyển đầu mối xác minh; không liên kết tạm vào hồ sơ “gần giống”. Việc kết nối hỗ trợ y tế vẫn diễn ra theo quy trình riêng, không phải đợi đóng vấn đề hành chính.

Chỉ tạo hồ sơ mới sau khi đã thực hiện các bước tìm kiếm và xác minh được quy định. Nếu cơ sở cho phép định danh tạm, nó phải có nhãn rõ, mã riêng, người phụ trách và luồng đối chiếu sau; không được coi “tạm” là đã xác minh, cũng không tự gộp vào ứng viên nghi ngờ.

**Nghi ngờ trùng hồ sơ** phải đi vào công việc rà soát riêng. Nhân viên tiếp nhận không tự gộp hồ sơ, không chép kết quả giữa hai hồ sơ và không xóa một mã để bỏ cảnh báo. Việc hợp nhất, nếu được phê duyệt, phải bảo toàn liên kết lịch hẹn, lượt, chỉ định, phiên bản kết quả và chứng từ tài chính.

### 3.3. Kiểm tra lịch hẹn và lượt đang có

Người đến có thể quên lịch, được người thân đặt giúp hoặc đã sang một quầy khác trước đó. Sau khi xác minh danh tính, quầy kiểm tra trong phạm vi công việc được phân quyền:

| Phát hiện | Hành động hành chính |
|---|---|
| Có lịch phù hợp chưa được tiếp nhận | Xác nhận lại với người đến và xử lý theo luồng lịch hẹn; giữ nguồn gốc lịch, không đồng thời chiếm thêm suất đến trực tiếp |
| Có lượt đang mở phù hợp cùng nhu cầu/đơn vị | Truy hồi lượt và xác minh bước đang dở; cấp lại phiếu hoặc bàn giao tiếp, không cấp lượt mới chỉ vì người đến mất phiếu |
| Có lượt cùng ngày nhưng khác mục đích hoặc đơn vị | Kiểm tra quy tắc ranh giới lượt và thẩm quyền; không chặn cứng toàn bộ, không tự tách cho tiện |
| Không thấy lịch hoặc lượt phù hợp | Tiếp tục luồng đến trực tiếp |
| Dữ liệu chưa đồng bộ hoặc nghi có yêu cầu ở quầy khác | Truy vấn mã yêu cầu, đầu mối sở hữu và trạng thái giao dịch trước khi quyết định tạo lại |

Nếu chuyển từ yêu cầu đến trực tiếp sang lịch có sẵn, yêu cầu ban đầu được đóng bằng lý do `LIÊN_KẾT_LỊCH_CÓ_SẴN`, kèm mã lịch/lượt đích. Không xóa dấu vết khiến báo cáo đếm người đó như một lượt đến trực tiếp đã được nhận mới.

### 3.4. Kiểm tra năng lực, giải thích lựa chọn

Năng lực phải được quản lý theo phiên, loại nhu cầu hành chính, đơn vị và các nguồn lực cần thiết do cơ sở quy định. Có phòng trống không đồng nghĩa có người phục vụ; một con số “còn chỗ” trên màn hình cũ không phải cam kết.

Ví dụ công thức cho **một phiên duy nhất của tình huống giả lập**, khi ba nhóm trừ đã được định nghĩa không chồng lặp:

```text
Suất còn có thể cấp = Giới hạn đã phê duyệt
                    - Suất dành cho lịch hẹn vẫn còn cam kết
                    - Suất đến trực tiếp đã cấp trong phiên
                    - Suất đang giữ còn hiệu lực nhưng chưa cấp
```

Danh sách chờ chưa được cấp suất không nằm trong số đã nhận. Một người đã được cấp suất và đã hoàn tất trong cùng phiên vẫn được tính vào tổng tải mà phiên đã cam kết; không tự biến suất đó thành suất mới nếu chính sách phiên không cho phép. Hủy hợp lệ có thể trả lại suất qua giao dịch được kiểm soát, không bằng cách sửa báo cáo.

Không giải phóng suất dành cho lịch hẹn chỉ vì người đó chưa xuất hiện ở thời điểm quầy nhìn màn hình. Quy tắc giải phóng, thời điểm và thẩm quyền phải được đơn vị vận hành xác lập. Khi nhiều loại nguồn lực đồng thời ràng buộc, phải kiểm tra đủ các giới hạn liên quan, không chỉ một bộ đếm tổng.

Khi chưa bố trí được trong luồng hành chính thông thường:

- Nêu rõ “đang chờ xác nhận khả năng bố trí”, thay vì hứa chắc sẽ được phục vụ.
- Ghi nhận lựa chọn đã trao đổi và phản hồi của người đến: tiếp tục chờ hành chính, đề nghị khung giờ khác, hoặc trao đổi với điều phối viên để tìm phương án phù hợp.
- Giao người chịu trách nhiệm cập nhật, kênh liên hệ được phép và mốc kiểm tra tiếp theo. Thời gian chờ ước tính là thông tin tham khảo, không phải bảo đảm.
- Không tự tạo một lượt đã nhận rồi để bộ phận phía sau tự xử lý quá tải. Không biến lựa chọn hành chính thành quyết định chuyên môn hoặc dùng nó để trì hoãn chăm sóc.

FHIR R4 `Slot` mô tả khoảng thời gian có thể bố trí, cho phép biểu diễn suất dành cho người đến trực tiếp và các quy tắc phân bổ theo cơ sở. Điều đó không thay thế cơ chế xác nhận năng lực khi cấp suất trong hệ thống thực tế. Nguồn: [HL7 Slot](https://hl7.org/fhir/R4/slot.html).

### 3.5. Chốt tiếp nhận một lần và bàn giao có xác nhận

Khi đúng danh tính, nhu cầu hành chính đã được xác nhận và năng lực cho phép, hệ thống chốt việc cấp suất và mở/liên kết lượt theo quy tắc của cơ sở. “Đã tiếp nhận” cần đi kèm mã lượt và kết quả giao dịch bền vững; không chỉ là màn hình tạm đổi màu.

Gói bàn giao tối thiểu gồm:

- Mã lượt và mã hồ sơ đã được liên kết đúng, hoặc nhãn định danh tạm theo quy trình được phép.
- Đơn vị nhận, hàng chờ đích và trạng thái tiếp theo.
- Mã yêu cầu đến trực tiếp, thời điểm chốt và nhân viên thực hiện.
- Những công việc hành chính còn mở: đầu mối xác minh giấy tờ, quyền lợi chưa xác nhận hoặc vấn đề liên kết hồ sơ; không đưa dữ liệu ngoài mục đích bàn giao.
- Người/bộ phận nhận, thời điểm xác nhận nhận và cách xử lý nếu chưa nhận được.

Đích đến cần thấy lượt đúng một lần và xác nhận đã nhận. Nếu thông điệp bàn giao lỗi, trạng thái là `ĐÃ_TIẾP_NHẬN_CHỜ_BÀN_GIAO`, không quay lại cấp lượt mới. Nhân viên nói rõ nơi đến tiếp theo; hệ thống không coi việc in phiếu thành công là bằng chứng bộ phận đích đã tiếp nhận thông tin.

## 4. Mô hình trạng thái: chờ không phải là lượt đã nhận

Đây là **trạng thái nội bộ đề xuất cho tình huống học tập**, không phải bộ mã chuẩn FHIR và không thay thế trạng thái chuyên môn.

```mermaid
flowchart TD
    A["Đã ghi nhận đến trực tiếp"] --> B["Đang xác minh hành chính"]
    B --> C{"Danh tính và liên kết đã rõ?"}
    C -- Chưa --> D["Cần làm rõ có người phụ trách"]
    D --> B
    C -- Có lịch hoặc lượt phù hợp --> E["Chuyển luồng hoặc tiếp tục lượt có sẵn"]
    C -- Yêu cầu mới --> F{"Có suất được phép cấp?"}
    F -- Chưa --> G["Chờ xác nhận bố trí"]
    G -- Có suất và người đến đồng ý --> H["Chốt cấp suất và lượt"]
    F -- Có và người đến đồng ý --> H
    H --> I["Đã tiếp nhận chờ bàn giao"]
    I --> J["Bộ phận đích đã xác nhận"]
    G -- Người đến đổi lựa chọn --> K["Đóng yêu cầu với lý do"]
```

Luồng hỗ trợ y tế không được vẽ như một nhánh phải vượt qua `C` hay `F`. Nó có thể được kích hoạt bất cứ lúc nào theo quy trình của cơ sở, độc lập với việc hoàn thiện dữ liệu hành chính.

| Sự kiện | Thay đổi hợp lệ | Điều cần lưu |
|---|---|---|
| Xác minh xong danh tính | Cập nhật trạng thái xác minh | Người thực hiện, thời điểm, loại căn cứ đã đối chiếu; không sao chép giấy tờ quá mức cần thiết |
| Chưa có suất | Ghi chờ xác nhận bố trí | Lý do, đầu mối sở hữu, lựa chọn đã trao đổi |
| Chốt tiếp nhận | Liên kết lượt và ghi suất đã cấp | Mã giao dịch, mã lượt, phiên, đơn vị, thời điểm |
| Bàn giao bị lỗi | Giữ lượt; mở tác vụ xử lý bàn giao | Lỗi, lần gửi, chủ sở hữu; không phát sinh lượt thứ hai |
| In lại phiếu | Không thay đổi số lượt hoặc suất | Phiếu gốc, người in lại, lý do |
| Người đến rời trước khi được nhận | Đóng yêu cầu chờ với lý do | Xác nhận thực tế, thời điểm; không ghi đã phục vụ |
| Hủy sau khi đã chốt | Chuyển luồng hủy có kiểm soát | Thẩm quyền, liên kết lượt, suất và nghĩa vụ tài chính liên quan |

Trong mô hình bài này, “đang chờ” trước khi chốt chưa có lượt được chấp nhận. Nếu hệ thống khác tạo `Encounter` dự kiến sớm hơn, BA phải ghi rõ đó là bản ghi dự kiến và nêu điều kiện nào mới tính là tiếp nhận; không dùng sự tồn tại của bản ghi để suy ra cam kết. Việc ánh xạ sang FHIR phải căn cứ hồ sơ triển khai và phiên bản cụ thể, không gán tùy tiện nhãn nội bộ vào trường trạng thái chuẩn.

## 5. Chống cấp trùng và ghi đè khi nhiều quầy cùng làm

Cấp trùng có thể xảy ra dù hai nhân viên đều làm đúng theo màn hình họ đang thấy. Cần quy tắc nghiệp vụ và cơ chế bảo vệ đồng thời, không chỉ dòng nhắc “hãy kiểm tra trước”.

### 5.1. Ba dạng trùng cần phân biệt

1. **Gửi lại cùng yêu cầu:** nhấn hai lần, thử lại sau mất mạng hoặc máy in lỗi. Cùng một yêu cầu phải trả về cùng kết quả đã chốt.
2. **Hai yêu cầu khác mã nhưng cùng việc:** hai quầy khởi tạo cho cùng một người, cùng nhu cầu và cùng phiên. Hệ thống cần phát hiện nghi trùng dựa trên danh tính đã xác minh và ngữ cảnh, rồi yêu cầu đối chiếu. Khóa chống gửi lại đơn thuần không phát hiện được dạng này.
3. **Hai hồ sơ có thể thuộc cùng người:** đây là vấn đề danh tính cần rà soát; không được giải quyết bằng cách gộp hồ sơ tự động hoặc mặc định coi hai người là một.

Ranh giới “cùng việc” cần được xác lập theo đơn vị, mục đích và vòng đời lượt. Không dùng quy tắc “mỗi người chỉ một lượt/ngày” như một sự thật chung.

### 5.2. Yêu cầu chốt giao dịch

Đối với một lần chốt, hệ thống cần bảo đảm:

- Kiểm tra lại năng lực tại thời điểm cam kết; hai quầy không thể cùng chiếm một suất còn lại.
- Bảo vệ phiên bản yêu cầu để một quầy không ghi đè kết quả đã được quầy khác chốt.
- Một mã yêu cầu hoặc khóa chống gửi lại gắn với một kết quả; nếu cùng khóa nhưng dữ liệu khác, trả xung đột để làm rõ, không lặng lẽ sửa người hoặc đơn vị nhận.
- Tạo/liên kết lượt, ghi suất và ghi kết quả xử lý theo một giao dịch nhất quán, hoặc theo cơ chế phối hợp có đối chiếu và xử lý lỗi rõ ràng giữa các hệ thống.
- Phát sinh thông điệp bàn giao có mã sự kiện duy nhất. Gửi lại được phép, nhưng phía nhận không tạo thêm mục hàng chờ cho cùng sự kiện/lượt.

Nếu dùng giữ suất tạm, phải xác định thời hạn, chủ sở hữu và điều kiện hết hiệu lực. Một suất đã chuyển sang đã cấp không còn bị tác vụ hết hạn giải phóng. Người dùng không cần biết chi tiết kỹ thuật nhưng cần nhìn thấy rõ “đang xác nhận”, “đã nhận” hoặc “chưa xác định kết quả”.

### 5.3. Mất kết nối không đồng nghĩa chưa có lượt

Khi quầy không nhận được phản hồi, hệ thống tra cứu kết quả theo mã yêu cầu trước khi cho thử lại. Không suy ra rằng máy in chưa ra giấy thì giao dịch chưa xảy ra.

Nếu hệ thống ngừng hoạt động, dùng phương án gián đoạn được cơ sở phê duyệt: ghi nhận tối thiểu trong sổ/biểu mẫu được bảo vệ, mã tạm không trùng, người giữ sổ và cơ chế đối chiếu sau. Việc nhập bù phải tìm giao dịch đã tồn tại, giữ thời điểm sự kiện thực tế và thời điểm nhập bù riêng; không tạo thêm lượt hay thu tiền lại. Hoàn thiện hành chính không được là điều kiện để chặn kết nối hỗ trợ y tế.

## 6. Quyền truy cập, thu phí và ranh giới trách nhiệm

### 6.1. Quầy được thấy gì?

| Vai trò trong tình huống | Phạm vi cần cho công việc | Không tự động có quyền |
|---|---|---|
| Nhân viên tiếp nhận | Tìm ứng viên đã giới hạn, xác minh hành chính, xem lịch/lượt liên quan, chốt trong năng lực được duyệt | Xem toàn bộ bệnh sử/kết quả; gộp hồ sơ; sửa kết quả; tăng trần năng lực |
| Điều phối viên có thẩm quyền | Xử lý xung đột bố trí, chuyển hàng chờ, phê duyệt ngoại lệ hành chính theo chính sách | Quyết định ưu tiên lâm sàng hoặc sửa chứng từ nếu không có vai trò tương ứng |
| Bộ phận nhận bàn giao | Các lượt thuộc công việc được giao và trường dữ liệu cần thiết | Danh sách toàn bộ người đang ở cơ sở |
| Thu ngân/đầu mối quyền lợi | Khoản phải thu, chứng từ, thông tin quyền lợi cần xác minh theo phân quyền | Thay đổi danh tính, tự đặt lại giá hoặc mở kết quả không liên quan |
| Đầu mối quản lý hồ sơ | Tác vụ xác minh nghi trùng và đề xuất/phê duyệt theo vai trò được phân công | Xóa lịch sử liên kết để làm sạch lỗi |

Bảng gọi công khai chỉ hiện mã gọi khó suy ra danh tính và đích đến cần thiết; không hiện họ tên đầy đủ cùng ngày sinh, số giấy tờ, chi tiết quyền lợi hoặc lý do đến. Phiếu in và màn hình quay ra khu vực chờ cũng cần được xem như điểm có thể lộ dữ liệu.

Các hành động truy vấn, liên kết hồ sơ, thay đổi định danh, chốt lượt, in lại, hủy và bàn giao cần có dấu vết phù hợp. Nhật ký gồm ai, khi nào, hành động gì, đối tượng nào, kết quả và lý do ngoại lệ; quyền đọc nhật ký cũng phải bị giới hạn. Không đưa nội dung nhạy cảm vào phần ghi chú tự do chỉ vì “chỉ nội bộ mới thấy”. HL7 mô tả `AuditEvent` là bản ghi phục vụ nhật ký bảo mật và theo dõi sử dụng không phù hợp; việc triển khai trường và thời hạn lưu phải theo chính sách thực tế. Nguồn: [HL7 AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

### 6.2. Tiếp nhận không tự sinh nghĩa vụ tài chính đã xác nhận

Thông tin bảo hiểm đang khai báo không đồng nghĩa quyền lợi đã được xác nhận; kiểm tra thấy hồ sơ cũng không đồng nghĩa một dịch vụ đã được chỉ định. Khi có dự tính phí, cần tách:

- Giá/đơn giá đang áp dụng của danh mục và phiên bản có hiệu lực.
- Tổng giá trị dự tính so với khoản đã được xác nhận phát sinh.
- Phần người bệnh chịu, phần bên bảo hiểm/bên khác chịu và phần chưa xác định.
- Số đã thu, khoản phải thu còn lại, khoản hoàn hoặc điều chỉnh nếu có.

Ví dụ độc lập, giả lập: một dòng dịch vụ được xác nhận có tổng 240.000 đồng, người bệnh chịu 80.000 đồng và bên bảo hiểm chịu 160.000 đồng theo giả định quyền lợi đã được xác nhận của bài. Thu 80.000 đồng từ người bệnh không có nghĩa đã thu đủ 240.000 đồng: 160.000 đồng còn là khoản phải thu từ bên bảo hiểm, không được tự chuyển thành nợ người bệnh. Nếu quyền lợi còn chờ, hệ thống phải ghi chưa xác định chứ không khẳng định bên bảo hiểm chắc chắn sẽ trả. Các con số không mô tả chính sách bảo hiểm hay bảng giá thật.

Nếu phát hiện tiếp nhận sai hoặc hủy dịch vụ đã thu tiền, phải liên kết tác vụ hủy với dòng dịch vụ, chứng từ thu và quy trình hoàn/điều chỉnh được phê duyệt. Hủy yêu cầu chờ chưa phát sinh thu khác với hủy lượt có giao dịch tiền. Không xóa lượt, đánh dấu “chưa đến” hoặc thu lại chỉ để làm cân tiền. Mọi việc cần hỗ trợ y tế vẫn được kết nối theo quy trình của cơ sở, không chờ giải quyết xong tài chính.

## 7. Sản phẩm mẫu: hai quầy, một suất đến trực tiếp

### 7.1. Dữ kiện giả lập

Cơ sở Mô phỏng An Bình có phiên hành chính `PHIEN-DEMO-A` tại đơn vị `DV-DEMO-01`. Phiên được phê duyệt tối đa **6 suất**, gồm năng lực cho lịch hẹn và người đến trực tiếp trong cùng phiên:

- 3 suất dành cho lịch hẹn còn cam kết, chưa được phép giải phóng.
- 2 suất đến trực tiếp đã cấp; không có giữ suất còn hiệu lực.
- Vì vậy còn `6 - 3 - 2 - 0 = 1` suất có thể cấp mới.

Đây là giới hạn của một phiên giả lập, không phải năng lực y tế thực và không phải quy tắc xác định người nào được chăm sóc trước.

Người đến mang tên giả lập **Lê Minh Lam**, khai ngày sinh giả lập `14/06/1994`, cho biết chưa đặt lịch. Kết quả tìm kiếm được phép hiển thị hai ứng viên:

| Mã hồ sơ giả lập | Thông tin phục vụ đối chiếu trong môi trường đào tạo | Tình trạng |
|---|---|---|
| `NB-DEMO-041` | Lê Minh Lam, ngày sinh `14/06/1994`, mã đối chiếu nội bộ `XN-DEMO-A` | Chưa có lịch/lượt phù hợp |
| `NB-DEMO-084` | Lê Minh Lam, ngày sinh `14/06/1984`, mã đối chiếu nội bộ `XN-DEMO-B` | Là một người khác trong bộ dữ liệu |

Mã đối chiếu ở đây là dữ liệu tổng hợp dành cho đào tạo, không phải số giấy tờ có giá trị ngoài đời. Nhân viên `TN-DEMO-A` đối chiếu theo chính sách giả lập và xác nhận đúng `NB-DEMO-041`, không dùng tên làm căn cứ duy nhất.

Quầy A tạo yêu cầu `YC-DEMO-031`. Do đi hỏi đường, người đến sang quầy B và đưa mã yêu cầu. Quầy B mở cùng yêu cầu. Hai quầy không được biến hai màn hình thành hai yêu cầu độc lập.

### 7.2. Diễn biến đúng

1. **Ghi nhận và xác minh:** `YC-DEMO-031` mang nguồn `WALK_IN`, liên kết `NB-DEMO-041` sau xác minh. Không đổi hoặc gộp `NB-DEMO-084`.
2. **Kiểm tra liên kết:** Không có lịch/lượt phù hợp để tiếp tục. Hệ thống giữ dấu vết kết quả kiểm tra, không sao chép dữ liệu ngoài mục đích.
3. **Xem năng lực:** Cả quầy A và B có thể từng thấy còn 1 suất; đó chưa phải hai quyền cấp suất độc lập.
4. **Chốt:** Quầy A chốt trước với mã thao tác `XN-TN-DEMO-031`. Hệ thống xác nhận năng lực, ghi suất và tạo lượt `LK-DEMO-031`. Kết quả chốt gắn lại `YC-DEMO-031`.
5. **Thử thao tác ở quầy B:** Quầy B thấy yêu cầu đã được xử lý; mở kết quả `LK-DEMO-031` thay vì tạo lượt mới. Nếu màn hình cũ gửi lên, cơ chế kiểm soát phiên bản trả kết quả đã chốt hoặc xung đột để tải lại.
6. **Phản hồi bị mất:** Quầy A bị mất kết nối sau khi chốt. Khi truy vấn lại bằng mã yêu cầu, hệ thống trả đúng lượt `LK-DEMO-031`; chỉ in lại phiếu khi cần.
7. **Bàn giao:** Đơn vị `DV-DEMO-01` nhận một mục hàng chờ gắn `LK-DEMO-031` và xác nhận nhận. Trước xác nhận, quầy vẫn theo dõi tác vụ bàn giao.
8. **Đối chiếu:** Tổng cấp cho phiên là 3 lịch hẹn + 3 đến trực tiếp = 6 suất; còn 0 suất cấp mới theo giả định. `NB-DEMO-041` có đúng một lượt mới cho nhu cầu này. Số lần mở màn hình hoặc in phiếu không làm tăng số lượt.

Một người giả lập khác, `NB-DEMO-097`, đến sau để hỏi bố trí cùng phiên. Yêu cầu của người này có thể được ghi nhận `CHỜ_XÁC_NHẬN_BỐ_TRÍ` với đầu mối điều phối và lựa chọn đã trao đổi; **chưa được tính là người thứ bảy đã tiếp nhận**. Điều đó không phải quyết định từ chối chăm sóc và không cản kết nối hỗ trợ y tế khi cần.

### 7.3. Những nhánh cần giữ được dấu vết

| Nhánh phát sinh | Kết quả đúng về nghiệp vụ |
|---|---|
| Người đến xuất trình được lịch đã có sau bước tìm ban đầu | Đối chiếu lịch đúng người, chuyển sang luồng tương ứng; không vừa chiếm suất lịch hẹn vừa cộng suất đến trực tiếp |
| Hai quầy vô tình tạo hai mã yêu cầu cho `NB-DEMO-041` | Phát hiện nghi cùng nhu cầu, giữ một kết quả tiếp nhận hợp lệ và liên kết/đóng yêu cầu còn lại bằng lý do có truy vết; không gộp hồ sơ người bệnh |
| Đích bàn giao chưa nhận do lỗi kết nối | Giữ `LK-DEMO-031`, gửi lại thông điệp với cùng định danh sự kiện; chỉ một mục hàng chờ ở đích |
| Nhân viên chọn nhầm `NB-DEMO-084` rồi mới phát hiện | Dừng lan truyền liên kết sai và chuyển đầu mối sửa sai theo quyền; giữ lịch sử trước/sau, kiểm tra các đối tượng đã liên quan; không chép hay sửa kết quả để che lỗi |
| Đã có khoản thu gắn dịch vụ nhưng phát sinh yêu cầu hủy | Mở luồng hủy và hoàn/điều chỉnh có phê duyệt, đối chiếu chứng từ; không xóa giao dịch hoặc mặc định tiền đã hoàn |
| Có kết quả cũ cần điều chỉnh | Chuyển đúng đơn vị có quyền quản lý kết quả; quầy không sửa nội dung, không ghi đè phiên bản hoặc đổi hồ sơ để hết cảnh báo |

### 7.4. Bộ kết quả bàn giao và tiêu chí nghiệm thu

Đây là bộ đặc tả nghiệp vụ hoàn chỉnh cho ca giả lập, không phải một tài nguyên FHIR hay mẫu để dùng với người bệnh thật. Bổ sung mã sự kiện bàn giao `BG-DEMO-031` và mã gọi công khai `GOI-DEMO-K7` cho cùng lượt; mã gọi không lấy ngày sinh hoặc mã hồ sơ làm thành phần hiển thị.

| Thành phần đầu ra | Giá trị/kết quả cuối cần đối chiếu |
|---|---|
| Yêu cầu | `YC-DEMO-031`, nguồn `WALK_IN`, liên kết đúng `NB-DEMO-041`, kết quả chốt `XN-TN-DEMO-031` |
| Lượt và suất | Chỉ một lượt mới `LK-DEMO-031`; số suất đến trực tiếp đã cấp tăng từ 2 lên 3; còn 0 suất mới |
| Bàn giao | `BG-DEMO-031` gắn `LK-DEMO-031` đến `DV-DEMO-01`; một mục hàng chờ; lưu người/bộ phận nhận và thời điểm xác nhận |
| Công khai và nội bộ | Bảng gọi chỉ hiện `GOI-DEMO-K7` và đích đến cần thiết; liên kết hồ sơ/lượt chỉ hiện cho vai trò được phân công |
| Truy vết | Ghi ai xác minh, căn cứ đối chiếu, ai chốt, lần truy hồi/thử lại, lần gửi bàn giao và xác nhận; không chép toàn bộ giấy tờ hay kết quả vào nhật ký |
| Ranh giới phát sinh | Không tự sinh chỉ định, kết quả, khoản thu hoặc cam kết bảo hiểm chỉ vì tiếp nhận thành công |

Các tiêu chí dưới đây dùng cấu trúc **Cho trước – Khi – Thì (Given–When–Then)**. Các nhánh ngoại lệ được kiểm thử độc lập từ dữ kiện được nêu, không cộng thêm lượt hoặc suất vào kết quả cuối của nhánh chính.

| Mã | Cho trước | Khi | Thì: bằng chứng đạt |
|---|---|---|---|
| AC-01 | Đã xác minh `NB-DEMO-041`, chưa có lịch/lượt phù hợp, phiên còn 1 suất | Quầy A chốt `YC-DEMO-031` với `XN-TN-DEMO-031` | Tạo một `LK-DEMO-031`, ghi đúng một suất; yêu cầu truy hồi được kết quả; còn 0 suất |
| AC-02 | AC-01 đã chốt; quầy B còn màn hình phiên bản cũ | B gửi lại thao tác trên cùng yêu cầu | Không tạo lượt/suất thứ hai; trả kết quả đã chốt hoặc xung đột để B tải lại và mở đúng `LK-DEMO-031` |
| AC-03 | Giao dịch A đã chốt nhưng A không nhận được phản hồi | A tra theo mã yêu cầu rồi thử lại với cùng mã thao tác, cùng dữ liệu | Truy hồi cùng kết quả; số lượt, suất và khoản thu không tăng; in lại chỉ ghi sự kiện in lại |
| AC-04 | Lượt đã chốt, đích chưa xác nhận; sự kiện là `BG-DEMO-031` | Quầy gửi lại sự kiện, hoặc đích đã nhận nhưng phản hồi bị mất | Đích chỉ có một mục hàng chờ cho lượt/công việc; bên gửi theo dõi đến khi truy hồi được xác nhận, không cấp lượt khác |
| AC-05 | Nhánh chính đã dùng hết suất; `NB-DEMO-097` chưa có lượt được nhận | Ghi yêu cầu đến trực tiếp mới | Ghi chờ xác nhận bố trí với người sở hữu và lựa chọn đã trao đổi; không công bố người thứ bảy đã được nhận; vẫn kết nối hỗ trợ y tế khi cần |
| AC-06 | Ở nhánh độc lập, hồ sơ đang chọn là `NB-DEMO-084` nhưng đối chiếu không khớp | Nhân viên chuẩn bị liên kết/chốt | Không chốt vào hồ sơ sai; chuyển tác vụ làm rõ; nếu đã lan truyền liên kết thì xử lý sửa sai có lịch sử và người có quyền, không tự gộp hồ sơ |
| AC-07 | Vai trò tiếp nhận chỉ được xem dữ liệu hành chính phục vụ ca này | Mở trực tiếp liên kết kết quả hoặc gửi yêu cầu sửa kết quả ngoài quyền | Từ chối tại lớp kiểm tra quyền, không chỉ ẩn nút; không trả nội dung nhạy cảm; ghi sự kiện truy cập bị từ chối phù hợp |
| AC-08 | Lượt sắp được gọi; dữ liệu nội bộ có họ tên, ngày sinh và mã hồ sơ | Hiển thị bảng gọi và bản in ở khu vực chung | Bảng chỉ có mã gọi và đích đến cần thiết; phiếu không tự in thêm kết quả/quyền lợi; kiểm tra cả nội dung thực tế, không chỉ cấu hình |

### 7.5. Vì sao chọn thiết kế này?

1. **Tách sự hiện diện khỏi cam kết:** Yêu cầu đến trực tiếp tồn tại trước lượt đã nhận để giao được đầu mối xử lý mà không thổi phồng công suất. Vì vậy, `NB-DEMO-097` đang chờ không làm tổng đã nhận thành 7.
2. **Bảo vệ cả yêu cầu lẫn năng lực:** Hai quầy mở cùng yêu cầu cần kiểm soát phiên bản và truy hồi kết quả; hai yêu cầu khác mã còn phải kiểm tra trùng nghiệp vụ và tranh chấp suất. Chỉ khóa nút bấm hoặc chỉ dùng khóa chống gửi lại không bảo vệ đủ các tình huống này.
3. **Tách chốt khỏi giao nhận thông điệp:** Lượt đã chốt vẫn hợp lệ khi đường truyền bàn giao lỗi. Định danh sự kiện ổn định, một mục hàng chờ và xác nhận nhận giúp gửi lại an toàn, đồng thời làm rõ quầy còn trách nhiệm gì.
4. **Giới hạn dữ liệu theo mục đích:** Người có quyền tìm hồ sơ không mặc nhiên có quyền xem kết quả hoặc đưa định danh ra bảng gọi. Ca nghiệm thu phải có cả kiểm tra được phép và bị từ chối, vì màn hình đúng chưa chứng minh mọi đường truy cập đều đúng quyền.

## 8. Câu hỏi nghiệp vụ cần chốt trước khi triển khai

Những điểm dưới đây không thể suy ra chỉ từ nút “tiếp nhận” trên giao diện:

1. Đơn vị nào sở hữu ranh giới lượt? Một người quay lại trong ngày khi nào được tiếp tục lượt cũ, khi nào cần lượt mới?
2. Cơ sở dùng những căn cứ hành chính nào để xác minh trong từng tình huống? Ai xử lý khi thiếu, mâu thuẫn hoặc nghi trùng? Định danh tạm được đối chiếu sau ra sao?
3. Năng lực của phiên do ai công bố, gồm những nguồn lực nào, ai có quyền thay đổi? Suất lịch hẹn khi nào được giải phóng? Quyết định chuyên môn nằm ngoài cơ chế hành chính này ở đâu?
4. Danh sách chờ được sở hữu bởi ai, cập nhật thế nào và phải nói gì để người đến không hiểu nhầm rằng đã được nhận?
5. Khi tiếp nhận thành công nhưng bàn giao thất bại, ai theo dõi đến khi đích xác nhận? Bên nhận nhận biết thông điệp gửi lại thế nào?
6. Nếu thao tác không rõ đã thành công, nhân viên tra kết quả ở đâu? Nhập bù sau gián đoạn có giữ được một lượt và một khoản thu không?
7. Trường nào được hiện trên màn hình quầy, bảng gọi, phiếu và thông điệp bàn giao? Người đi cùng được tiếp cận đến đâu?
8. Thông tin chi trả nào mới là khai báo, thông tin nào đã xác nhận? Hủy và hoàn tiền có trạng thái riêng, người duyệt riêng và đối chiếu riêng hay không?

### Dữ liệu vận hành cần theo dõi

Tách số yêu cầu đến trực tiếp đã ghi nhận, số đang xác minh, số chờ xác nhận bố trí, số đã được tiếp nhận, số đã bàn giao và số đã đóng vì lý do khác. Một yêu cầu thử lại không phải một người đến mới; một phiếu in lại không phải một lượt mới.

Thời gian chờ hành chính có thể đo từ lúc ghi nhận đến lúc chốt, nhưng chỉ tính cho các yêu cầu thực sự đã được chốt và phải công bố cách xử lý các yêu cầu còn chờ. Thời gian bàn giao đo riêng từ lúc chốt đến lúc đích xác nhận. Không gộp chúng thành “thời gian khám”, và không kết luận chất lượng chuyên môn từ những chỉ số hành chính này.

Các phép đối chiếu quan trọng gồm: yêu cầu đã chốt nhưng thiếu lượt; lượt có hai mục hàng chờ đang hoạt động cho cùng công việc; suất ghi nhận nhưng không có kết quả chốt; thông điệp bàn giao chưa được xác nhận; hồ sơ đang cần làm rõ nhưng bị hiển thị như đã xác minh; chứng từ thu không liên kết được đến đối tượng phát sinh hợp lệ.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chọn ngay ứng viên trùng tên hoặc gộp hai hồ sơ để hết cảnh báo | Nhầm tìm kiếm với xác minh; có thể gắn lượt, kết quả và chứng từ sang người khác | Đối chiếu căn cứ theo chính sách; giữ trạng thái cần làm rõ khi chưa đủ; chuyển nghi trùng cho đầu mối có quyền, không tự hợp nhất |
| In phiếu rồi ghi “đã nhận” dù chỉ mới đưa vào danh sách chờ | Dùng chứng từ hiển thị thay cho cam kết; người đến hiểu sai và báo cáo vượt công suất | Phiếu trước chốt ghi chờ hành chính; chỉ chuyển đã tiếp nhận khi có kết quả chốt bền vững và liên kết lượt/suất |
| Hai quầy đều cấp suất cuối vì đều nhìn thấy còn 1 | Tin màn hình cũ, thiếu kiểm tra đồng thời tại thời điểm chốt | Kiểm tra lại năng lực khi cam kết; kiểm soát phiên bản yêu cầu; kiểm thử cả cùng yêu cầu lẫn hai người khác nhau tranh một suất |
| Mất phản hồi thì tạo yêu cầu/lượt mới hoặc thu lại | Đồng nhất mất kết nối với giao dịch thất bại; sinh lượt, suất hoặc khoản thu trùng | Tra kết quả theo mã yêu cầu/mã thao tác; nếu còn chưa rõ thì giao đầu mối đối chiếu, không tuyên bố chưa thu hay tạo lại để thử |
| Bàn giao lỗi thì xóa lượt, chốt lại hoặc đánh dấu đã giao ngay khi gửi | Không tách tiếp nhận khỏi xác nhận của đích; có thể mất lượt hoặc nhân đôi hàng chờ | Giữ lượt đã chốt, lưu sự kiện ổn định và chủ sở hữu; gửi lại cùng sự kiện; chỉ ghi đã bàn giao khi có xác nhận/truy hồi xác nhận |
| Ẩn nút xem kết quả nhưng vẫn cho mở đường dẫn trực tiếp; bảng gọi hiện cả ngày sinh | Chỉ xét giao diện nội bộ, bỏ sót kiểm tra quyền và bề mặt công khai | Kiểm tra quyền tại nơi cung cấp dữ liệu; thử yêu cầu ngoài quyền; dùng mã gọi ít khả năng lộ danh tính và kiểm tra nội dung màn hình/phiếu thực tế |
| Ghi bảo hiểm đã chịu tiền khi mới khai báo, hoặc ghi tiền đã hoàn khi mới duyệt hủy | Gộp quyền lợi, nghĩa vụ, thu và hoàn thành một trạng thái; báo cáo công nợ/tiền sai | Tách phần chưa xác định với phần đã xác nhận; nối chứng từ hủy/điều chỉnh và hoàn thực tế; không tự chuyển phần bảo hiểm sang nợ người bệnh |

## Bài thực hành

Mỗi bài sau là **một ca giả lập độc lập**, không cộng dữ liệu với ca An Bình hoặc với bài khác. Chỉ thiết kế luồng hành chính; mọi vướng mắc không được chặn kết nối hỗ trợ y tế theo quy trình cơ sở.

### Bài 1. Tách đối tượng và tính năng lực

**Đầu vào:** Phiên `PH-BT1` có trần 16 suất, 9 suất lịch hẹn vẫn cam kết, 4 suất đến trực tiếp đã cấp và 1 suất giữ còn hiệu lực chưa cấp; ba nhóm không chồng lặp. `NB-BT1-11` là hồ sơ đã xác minh; `YC-BT1-21` là yêu cầu người vừa đến; `LH-BT1-31` là lịch phù hợp của chính người đó chưa tiếp nhận; `LK-BT1-41` là lượt đã kết thúc của một lần đến khác. `GOI-BT1-51` là mã gọi, `CD-BT1-61` là chỉ định cũ và `KQ-BT1-71` là kết quả thuộc chỉ định cũ.

**Đầu ra:** Lập bảng phân loại 7 mã, nêu mã nào cho biết người vừa đến đã được nhận hay chưa; tính suất có thể cấp mới cho người không có lịch. Đề xuất cách xử lý `YC-BT1-21` khi đối chiếu được `LH-BT1-31` mà không đếm hai lần.

### Bài 2. Hai người khác nhau tranh suất cuối

**Đầu vào:** `PH-BT2` có trần 5, còn 2 suất lịch hẹn cam kết và 2 suất đến trực tiếp đã cấp, không giữ tạm. Quầy X xử lý `YC-BT2-X` cho `NB-BT2-X`; quầy Y xử lý `YC-BT2-Y` cho `NB-BT2-Y`. Hai người khác nhau, đều đã xác minh, không có lịch/lượt phù hợp, đều đồng ý bố trí cùng phiên. Mỗi yêu cầu có khóa chống gửi lại riêng; X chốt thành công trước, Y gửi từ màn hình cũ. Sau đó X không thấy phản hồi và thử lại với cùng dữ liệu.

**Đầu ra:** Viết bảng ba thao tác gồm kết quả yêu cầu, số lượt mới và số suất còn lại sau mỗi thao tác; nêu ít nhất 3 tiêu chí nghiệm thu cho chốt đồng thời/thử lại. Giải thích vì sao chỉ bảo vệ khóa chống gửi lại của từng yêu cầu chưa đủ.

### Bài 3. Bàn giao mất xác nhận và yêu cầu ngoài quyền

**Đầu vào:** `LK-BT3-08` đã chốt, liên kết `NB-BT3-08`, bàn giao đến `DV-BT3-B` bằng sự kiện `BG-BT3-08`. Đích đã tạo một mục hàng chờ nhưng phản hồi xác nhận bị mất. Nhân viên `TN-BT3` chỉ có quyền tiếp nhận tại đơn vị nguồn, không có quyền mở kết quả. Màn hình công khai đang đề xuất hiện “mã gọi + họ tên đầy đủ + ngày sinh + lý do đến”. Một người đi cùng xin nhận bản kết quả, chưa có căn cứ đại diện/cho phép được kiểm chứng.

**Đầu ra:** Viết chuỗi 4–6 bước khôi phục bàn giao đến trạng thái có thể đối chiếu. Lập bảng ít nhất 4 kiểm tra quyền/riêng tư, có đầu vào, kết quả được phép/bị từ chối và bằng chứng kiểm tra; sửa nội dung bảng gọi. Không xem nội dung kết quả để kiểm tra việc bị từ chối.

### Bài 4. Tiếp nhận sai và khoản hoàn chưa trả

**Đầu vào:** Một lượt đến trực tiếp `LK-BT4-06` bị phát hiện liên kết sai hồ sơ. Có một dịch vụ hành chính giả lập chưa thực hiện, tổng 400.000 đồng; quyền lợi đã xác nhận trong ca học tập: người bệnh chịu 120.000, bên bảo hiểm chịu 280.000. Đã thu người bệnh 120.000, chưa thu hoặc gửi yêu cầu thanh toán cho bảo hiểm. Theo chính sách giả lập riêng của bài, người có thẩm quyền đã duyệt hủy toàn bộ dòng dịch vụ, ghi điều chỉnh về 0 và duyệt hoàn đủ 120.000, nhưng chưa thực chi. Đồng thời, quầy thấy một kết quả cũ cần đính chính, không thuộc quyền sửa của mình. Không có khoản phát sinh khác.

**Đầu ra:** Lập hai bảng: (a) việc phải bàn giao, người/vai trò xử lý và dấu vết cần giữ cho sai danh tính, tài chính và kết quả; (b) đối chiếu nghĩa vụ hiện tại, đã thu, khoản hoàn phải trả và tiền ròng trước/sau khi thực chi hoàn 120.000. Nêu vì sao không xóa lượt, không thu lại và không ghi đè kết quả để khép ca.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Mã | Loại đối tượng | Kết luận về lần đến hiện tại |
|---|---|---|
| `NB-BT1-11` | Hồ sơ người bệnh | Xác định người, không xác nhận đã nhận lần này |
| `YC-BT1-21` | Yêu cầu đến trực tiếp | Đã ghi nhận nhu cầu, chưa chứng minh đã cấp suất |
| `LH-BT1-31` | Lịch hẹn | Có cam kết theo lịch; cần xử lý tiếp nhận theo luồng lịch |
| `LK-BT1-41` | Lượt cũ đã kết thúc | Không dùng làm bằng chứng đã nhận lần đến hiện tại |
| `GOI-BT1-51` | Mã gọi | Chỉ điều phối, không thay thế lượt hoặc danh tính |
| `CD-BT1-61` | Chỉ định cũ | Không tự chuyển thành chỉ định mới khi tiếp nhận |
| `KQ-BT1-71` | Kết quả cũ | Không chứng minh lần này đã tiếp nhận và không được tự sửa |

Không mã nào trong dữ kiện tự chứng minh đã chốt lần đến hiện tại. Suất còn có thể cấp mới là `16 - 9 - 4 - 1 = 2`. Sau khi đối chiếu đúng lịch, chuyển `YC-BT1-21` sang luồng `LH-BT1-31`, đóng/liên kết yêu cầu với lý do và lượt đích theo quy tắc cơ sở, không cấp thêm suất đến trực tiếp. Nếu tiếp nhận theo lịch, cam kết lịch được chuyển theo mô hình năng lực của cơ sở, không vừa trừ cam kết lịch vừa trừ thêm suất trực tiếp cho cùng việc.

**Bài 2.**

| Thao tác | Kết quả nghiệp vụ | Lượt mới lũy kế của ca | Suất còn lại |
|---|---|---:|---:|
| X chốt | X được nhận và có kết quả bền vững | 1 | 0 |
| Y gửi từ màn hình cũ | Không cấp được suất mới; chờ xác nhận bố trí có đầu mối và lựa chọn đã trao đổi | 1 | 0 |
| X thử lại cùng dữ liệu/khóa | Truy hồi đúng lượt đã chốt, không tăng số cấp | 1 | 0 |

Ba tiêu chí tối thiểu: chỉ một giao dịch được cấp suất cuối; yêu cầu Y không sinh lượt đã nhận khi không còn năng lực; thử lại X trả cùng kết quả và không tăng suất/lượt/thu. Có thể bổ sung kiểm tra cùng khóa nhưng đổi người/đích phải trả xung đột. Hai khóa của X và Y đều hợp lệ riêng, nên khóa chống gửi lại không ngăn hai người khác nhau chiếm cùng suất; phải kiểm tra năng lực tại thời điểm cam kết.

**Bài 3.** Năm bước hợp lệ: (1) truy hồi và xác nhận `LK-BT3-08` đã chốt, không chốt lại; (2) giữ tác vụ bàn giao chưa có xác nhận với chủ sở hữu; (3) truy vấn trạng thái đích hoặc gửi lại đúng `BG-BT3-08`; (4) đích nhận biết sự kiện/lượt đã tồn tại, trả xác nhận cho mục hàng chờ cũ; (5) lưu đầu mối và thời điểm xác nhận, đối chiếu một lượt/một mục hàng chờ rồi kết thúc tác vụ. Việc đích đã tạo mục nhưng bên gửi chưa biết là lý do phải truy hồi xác nhận, không phải lý do tạo thêm.

| Kiểm tra | Kết quả mong đợi | Bằng chứng không cần đọc kết quả chuyên môn |
|---|---|---|
| `TN-BT3` truy hồi lượt thuộc công việc được giao | Cho phép dữ liệu hành chính tối thiểu | Đúng mã lượt, đích nhận, trạng thái; không có nội dung kết quả |
| `TN-BT3` mở trực tiếp đường dẫn hoặc gửi yêu cầu lấy kết quả | Từ chối theo quyền tại lớp cung cấp dữ liệu | Phản hồi không chứa nội dung kết quả; nhật ký truy cập bị từ chối theo chính sách |
| Gửi lại `BG-BT3-08` đến đơn vị đích được giao | Cho phép bàn giao đúng phạm vi, không nhân đôi | Một mục hàng chờ và xác nhận gắn đúng sự kiện/lượt |
| Người đi cùng xin bản kết quả chưa kiểm chứng quyền đại diện | Chưa cho truy cập/giao bản kết quả; chuyển quy trình kiểm chứng quyền | Có tác vụ/đầu mối làm rõ, không ghi đã cấp chỉ vì người đi cùng tự khai |
| Quan sát bảng gọi/phiếu ở khu vực chung | Chỉ mã gọi và đích đến cần thiết theo chính sách giả lập | Không có họ tên đầy đủ, ngày sinh, lý do đến hay nội dung quyền lợi/kết quả |

**Bài 4.**

| Việc cần xử lý | Vai trò nhận bàn giao | Dấu vết tối thiểu |
|---|---|---|
| Liên kết sai hồ sơ | Đầu mối quản lý hồ sơ và người duyệt sửa theo phân quyền | Liên kết trước/sau, căn cứ xác minh, đối tượng đã lan truyền, người sửa/duyệt; nếu nghi trùng thì rà soát, không tự gộp |
| Hủy, điều chỉnh và hoàn | Người duyệt hủy, thu ngân/đầu mối tài chính theo vai trò | Dòng dịch vụ, chứng từ thu 120.000, điều chỉnh 400.000 về 0, quyết định hoàn và chứng từ thực chi khi có |
| Kết quả cũ cần đính chính | Đơn vị/người có quyền quản lý kết quả | Mã kết quả, tác vụ yêu cầu sửa, phiên bản cũ và mới liên kết theo quy trình; quầy không thay nội dung |

| Chỉ tiêu của ca độc lập | Đã duyệt hủy/hoàn, chưa thực chi | Sau thực chi hoàn 120.000 |
|---|---:|---:|
| Giá trị dịch vụ ròng sau điều chỉnh | 0 | 0 |
| Nghĩa vụ hiện tại người bệnh / bảo hiểm | 0 / 0 | 0 / 0 |
| Thu người bệnh lũy kế | 120.000 | 120.000 |
| Thu bảo hiểm lũy kế | 0 | 0 |
| Hoàn thực chi lũy kế | 0 | 120.000 |
| Khoản hoàn còn phải trả người bệnh | 120.000 | 0 |
| Tiền ròng của ca: đã thu trừ hoàn thực chi | 120.000 | 0 |

Tại mốc đầu, 120.000 đang giữ là khoản phải hoàn, không phải doanh thu còn hiệu lực hay nợ bảo hiểm. Không cộng thêm 280.000 vào tiền vì chưa thu; sau hủy không còn nghĩa vụ bảo hiểm trong giả định này. Xóa lượt sẽ mất liên kết sai và đường đối chiếu; thu lại gây trùng tiền; ghi đè kết quả phá lịch sử phiên bản và vượt quyền. Mỗi luồng phải được khép bằng bằng chứng của vai trò có thẩm quyền, không bằng việc làm màn hình hết cảnh báo.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lời khai “chưa đặt lịch” không đủ để kết luận cần tạo hồ sơ và lượt mới?
2. Nếu một người đã hoàn tất trong phiên, suất đã cấp có tự trở thành suất trống mới không? Vì sao?
3. Khóa chống gửi lại và phát hiện hai yêu cầu khác mã nhưng cùng nhu cầu giải quyết hai vấn đề gì khác nhau?
4. Một bên đã gửi thông điệp và in phiếu thành công, nhưng chưa có xác nhận đích nhận: bên gửi có thể khép việc bàn giao chưa?
5. Vì sao vai trò được tìm hồ sơ tại quầy không mặc nhiên được mở kết quả hoặc cấp bản kết quả cho người đi cùng?
6. Nếu thiếu căn cứ hành chính hoặc chưa xác minh quyền lợi, luồng hỗ trợ y tế phải phụ thuộc việc hoàn tất các bước đó thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Người đến có thể quên lịch hoặc đã mở yêu cầu/lượt ở quầy khác; hồ sơ tồn tại độc lập với lịch. Cần xác minh đúng người rồi đối chiếu lịch/lượt phù hợp để tránh trùng và không nối sai danh tính.
2. Không tự động. Tổng tải phiên trong mô hình này tính số suất đã cam kết trong phiên, kể cả người đã hoàn tất; chỉ thay đổi nếu chính sách được duyệt và giao dịch điều chỉnh cho phép, nếu không có thể vượt trần mà báo cáo vẫn ghi còn chỗ.
3. Khóa chống gửi lại ràng buộc một yêu cầu với cùng kết quả khi thử lại. Hai mã khác nhau vẫn cần phát hiện nghi trùng dựa vào danh tính và ngữ cảnh đã xác minh, vì mỗi mã có thể vượt qua kiểm tra khóa riêng mà cùng tạo một công việc.
4. Chưa. Gửi hoặc in chỉ chứng minh hành động ở phía nguồn; phải giữ tác vụ và người sở hữu đến khi đích xác nhận hoặc truy hồi được bằng chứng xác nhận hợp lệ. Nếu lỗi, gửi lại cùng sự kiện thay vì tạo lượt khác.
5. Quyền được cấp theo nhiệm vụ, đối tượng và loại hành động, không theo việc đã biết mã hồ sơ. Kết quả không cần thiết cho tìm hồ sơ; người đi cùng cũng cần được kiểm chứng tư cách/phạm vi cho phép, không suy quyền từ quan hệ tự khai.
6. Không được dùng các bước đó làm điều kiện trì hoãn kết nối hỗ trợ y tế. Chuyển theo quy trình cơ sở tới người có thẩm quyền; các việc hành chính còn mở được giao đầu mối tiếp tục xử lý song song, không để quầy tự quyết định chuyên môn.

</details>

## Checklist trước khi xuất bản

- [ ] Tách rõ yêu cầu đã ghi nhận, chờ bố trí, lượt đã nhận và bàn giao đã xác nhận; phiếu không dùng nhãn gây hiểu nhầm.
- [ ] Xác minh hồ sơ theo chính sách, kiểm thử hai người trùng tên và không tự liên kết/gộp khi còn nghi ngờ.
- [ ] Kiểm tra lịch/lượt phù hợp trước tạo mới; chuyển sang lịch có sẵn không chiếm đồng thời suất lịch và suất đến trực tiếp.
- [ ] Công thức năng lực nêu rõ trần, nhóm cam kết không chồng lặp, giữ tạm còn hiệu lực và thẩm quyền giải phóng suất.
- [ ] Hai quầy cùng yêu cầu và hai người khác nhau tranh suất cuối đều không tăng quá số lượt/suất hợp lệ.
- [ ] Mất phản hồi hoặc in lại truy hồi đúng kết quả, không tạo lượt, thu tiền hay cấp suất thêm.
- [ ] Bàn giao có sự kiện ổn định, một mục hàng chờ, chủ sở hữu theo dõi và bằng chứng đích xác nhận.
- [ ] Kiểm thử quyền cho phép lẫn từ chối tại nơi cung cấp dữ liệu; người đi cùng chưa kiểm chứng không được cấp kết quả.
- [ ] Quan sát thực tế bảng gọi, màn hình và phiếu để không lộ định danh hoặc nội dung ngoài mục đích cần thiết.
- [ ] Đối chiếu được nghĩa vụ từng bên, khoản chưa xác định, đã thu, phải hoàn và hoàn thực chi; hủy/điều chỉnh có chứng từ liên kết.
- [ ] Sai liên kết hồ sơ và điều chỉnh kết quả có tác vụ đúng vai trò, lịch sử trước/sau hoặc phiên bản, không xóa dấu vết để hết cảnh báo.
- [ ] Mọi ca chỉ dùng dữ liệu giả lập; không đưa quy tắc lâm sàng vào xếp hàng và không dùng vướng mắc hành chính/tài chính để trì hoãn hỗ trợ y tế.

## 9. Kết luận

Người đến trực tiếp chưa đặt lịch cần một luồng tiếp nhận minh bạch, không phải một lối tắt bỏ qua kiểm tra. Thiết kế tốt giữ riêng danh tính, yêu cầu, lịch hẹn, lượt, suất và phiếu gọi; chỉ công bố đã nhận khi cam kết nghiệp vụ đã được ghi bền vững. Quầy phải truy hồi được kết quả khi thử lại, bàn giao có xác nhận và không dùng dữ liệu ngoài quyền. Các vướng mắc hành chính có người xử lý nhưng không được trở thành lý do trì hoãn kết nối hỗ trợ y tế.

## Tài liệu tham khảo

Các trang dưới đây thuộc **HL7 FHIR R4, phiên bản 4.0.1** đã được kiểm tra trực tiếp. Chúng giúp tra cứu cách phân biệt đối tượng và mô hình dữ liệu; bộ trạng thái, năng lực, quyền và tiêu chí nghiệm thu giả lập trong bài là lựa chọn thiết kế nghiệp vụ, không phải quy trình bắt buộc do FHIR quy định.

1. [HL7 FHIR R4 — Patient, Scope and Usage](https://hl7.org/fhir/R4/patient.html): Tra cứu phạm vi thông tin nhân khẩu/hành chính của hồ sơ người bệnh, tách khỏi lịch hẹn và lần tương tác.
2. [HL7 FHIR R4 — Appointment, Scope and Usage](https://hl7.org/fhir/R4/appointment.html): Tra cứu cuộc hẹn và khả năng liên kết tới một hoặc nhiều Encounter; đọc lưu ý việc thấy thời gian trống chưa bảo đảm được đặt.
3. [HL7 FHIR R4 — Encounter, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html): Tra cứu ranh giới lượt phụ thuộc thực hành tổ chức, Encounter dự kiến và khác biệt giữa đến cơ sở với bắt đầu lượt.
4. [HL7 FHIR R4 — Slot, Scope and Usage](https://hl7.org/fhir/R4/slot.html): Tra cứu khoảng thời gian bố trí, nhiều chỗ trong một Slot và suất dành riêng như walk-in; không dùng tài nguyên này thay cho kiểm soát năng lực lúc chốt.
5. [HL7 FHIR R4 — AuditEvent, Background and Context](https://hl7.org/fhir/R4/auditevent.html): Tra cứu nhật ký bảo mật, sự kiện kiểm tra quyền, chủ thể/hành động/kết quả và giới hạn truy cập nhật ký.
