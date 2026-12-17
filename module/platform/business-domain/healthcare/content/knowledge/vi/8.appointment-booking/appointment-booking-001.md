# Thông tin tối thiểu để tạo lịch hẹn trước khi có hồ sơ đầy đủ

> **Trọng tâm:** Thu thập đủ thông tin để giữ đúng nhu cầu, đúng người sẽ sử dụng dịch vụ, đúng tài nguyên và đúng kênh liên hệ. Phần chưa biết phải được ghi nhận là chưa biết, có người chịu trách nhiệm bổ sung và có chốt kiểm tra trước khi sử dụng cho bước tiếp theo.
>
> Toàn bộ cơ sở, tên người, mã định danh, lịch và dữ liệu trong bài đều giả lập. Bài chỉ phân tích vận hành đặt lịch, không hướng dẫn chẩn đoán, điều trị hoặc lựa chọn dịch vụ theo tình trạng sức khỏe.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tách người đặt, người bệnh dự kiến và người được phép nhận thông báo trên một yêu cầu đặt hộ.
- Xây dựng bộ trường tối thiểu, chỉ ra trường nào được bổ sung sau và tại bước nào phải chặn nếu còn thiếu.
- Xử lý tín hiệu nghi trùng hồ sơ mà không tự gộp hồ sơ hoặc tiết lộ lịch sử của người khác.
- Phân biệt trùng hồ sơ, trùng lịch hẹn và gửi lại cùng một yêu cầu.
- Mô tả việc chuyển giao từ đặt lịch sang tiếp nhận mà không tự tạo lượt khám, chỉ định, kết quả hoặc khoản thu dịch vụ.

## 1. Vấn đề nghiệp vụ và kết quả cần đạt

Một người gọi tổng đài đặt lịch cho mẹ. Người gọi nhớ tên và năm sinh của mẹ nhưng không có mã người bệnh. Số điện thoại liên hệ là của người con; mẹ có thể từng đến cơ sở với một số điện thoại khác. Nếu biểu mẫu bắt nhập đủ hồ sơ, nhân viên dễ điền ngày sinh mặc định hoặc tạo thêm một hồ sơ người bệnh. Nếu biểu mẫu chỉ có tên và số điện thoại, hệ thống có thể nhầm người gọi với người bệnh hoặc gửi thông tin cho người không có quyền nhận.

Cần phân tích ba câu hỏi riêng:

1. Đã đủ thông tin để tiếp nhận yêu cầu đặt lịch hay chưa?
2. Đã đủ điều kiện xác nhận lịch và giữ tài nguyên hay chưa?
3. Đã đủ căn cứ liên kết hồ sơ người bệnh chính thức để tiếp nhận lượt sử dụng dịch vụ hay chưa?

Câu trả lời có thể khác nhau tại cùng một thời điểm. Một lịch hẹn được xác nhận vẫn có thể đang chờ đối chiếu hồ sơ; điều kiện này phải hiển thị rõ cho bộ phận tiếp nhận.

Các quy tắc dưới đây là **mô hình vận hành giả lập của cơ sở CS-SIM-A**, không phải bộ trường bắt buộc chung cho mọi cơ sở hay quy định pháp luật. Khi áp dụng thực tế, chủ quy trình phải phê duyệt yêu cầu dữ liệu và quy tắc xác minh theo từng dịch vụ, đối tượng, kênh và hệ thống liên thông.

## 2. Các đối tượng cần tách ngay từ đầu

| Đối tượng | Trả lời câu hỏi nào? | Ví dụ giả lập | Không được suy ra từ đối tượng này |
|---|---|---|---|
| Người đặt | Ai gửi yêu cầu, qua kênh nào? | Anh Khoa gọi tổng đài | Người này là người bệnh hoặc có quyền xem hồ sơ |
| Chủ thể đặt lịch tạm | Lịch đang được giữ cho ai khi chưa liên kết hồ sơ chính thức? | `BS-SIM-001`, tên khai báo Trần Thị Lan, năm sinh 1972 | Đã tồn tại một hồ sơ người bệnh được xác minh |
| Hồ sơ người bệnh | Cá nhân nào đã được cơ sở quản lý bằng định danh ổn định? | `NB-SIM-017` | Một lịch hẹn hay một lần đến cụ thể |
| Người liên hệ và phạm vi nhận tin | Ai được nhận nội dung nào qua kênh nào? | Khoa nhận nhắc lịch trong phạm vi đã được xác nhận | Quyền nhận kết quả, quyền đại diện hoặc trách nhiệm trả tiền |
| Lịch hẹn | Nhu cầu được sắp vào tài nguyên và khoảng thời gian nào? | `APT-SIM-301`, cơ sở A, khung giờ đã xác nhận | Người bệnh đã đến hoặc dịch vụ đã bắt đầu |
| Lượt khám/lượt sử dụng dịch vụ | Hoạt động tiếp nhận và sử dụng dịch vụ thực tế nào đang diễn ra? | Chỉ hình thành theo chốt nghiệp vụ riêng sau đặt lịch | Mọi lịch hẹn đều sinh một lượt khám ngay khi tạo |
| Chỉ định và kết quả | Yêu cầu thực hiện dịch vụ và đầu ra tương ứng là gì? | Được xử lý ở luồng nghiệp vụ chuyên biệt | Mã dịch vụ chọn để đặt lịch chính là chỉ định hoặc đã có kết quả |

Trong FHIR R4, `Appointment` mô tả một cuộc hẹn đã lên kế hoạch và có quan hệ với `Encounter`; tài liệu cũng tách trạng thái đến hẹn khỏi việc bắt đầu cung cấp dịch vụ. Cách tách này giúp tránh coi thao tác đặt lịch là bằng chứng đã thực hiện dịch vụ. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html).

`Patient` chứa thông tin nhân khẩu học và hành chính của cá nhân nhận dịch vụ. Vì vậy, số điện thoại người đặt hộ không nên tự động ghi đè số liên hệ của người bệnh. [HL7 FHIR R4: Patient](https://hl7.org/fhir/R4/patient.html).

Các mã `BS-SIM-*` và trạng thái trong bài là thiết kế nội bộ minh họa, không phải tài nguyên hoặc bộ mã FHIR. Chủ thể tạm giúp hệ thống đặt lịch lưu một yêu cầu hợp lệ mà chưa bắt buộc tạo mới bản ghi người bệnh chính thức. Nếu phần mềm đích yêu cầu phải có hồ sơ người bệnh trước khi đặt lịch, cần quy trình đăng ký sơ bộ được phê duyệt; vẫn phải phân biệt mức xác minh và kiểm tra trùng trước khi cấp thêm mã chính thức.

## 3. Bộ thông tin tối thiểu theo từng chốt xử lý

### 3.1. Nguyên tắc phân tầng dữ liệu

Không dùng một dấu sao bắt buộc cho mọi bước. Có thể chia thành:

- **Tối thiểu để lưu yêu cầu:** đủ mô tả nhu cầu và chủ thể dự kiến, nhưng chưa cam kết tài nguyên.
- **Tối thiểu để xác nhận lịch:** đủ xác định lịch, tài nguyên, trách nhiệm liên hệ và các điều kiện được phép để lại đến bước tiếp nhận.
- **Tối thiểu trước khi tiếp nhận thực tế:** xác minh và liên kết hồ sơ theo chính sách của cơ sở; không lấy mức xác minh đặt lịch thay thế bước này.

Trong CS-SIM-A, dịch vụ thuộc danh mục đặt lịch thông thường cho phép xác nhận lịch với tên khai báo và năm sinh, có chủ thể tạm ổn định. Những yêu cầu ngoài danh mục này đi vào hàng chờ xử lý thủ công; nhân viên đặt lịch không tự nới điều kiện.

### 3.2. Ma trận trường dữ liệu của mô hình giả lập

| Nhóm/trường | Khi lưu yêu cầu | Trước khi xác nhận lịch | Nếu thiếu hoặc chưa chắc chắn |
|---|---|---|---|
| Mã yêu cầu, thời điểm, nguồn/kênh | Hệ thống tự sinh | Có, không thay bằng số điện thoại | Không lưu một yêu cầu vô danh không truy vết được |
| Người đặt là bản thân hay đặt hộ | Bắt buộc chọn | Có | Hỏi rõ trước khi xác nhận vai trò |
| Tên người bệnh khai báo | Bắt buộc trong luồng này | Có, giữ nguyên nguồn và mức xác minh | Không lấy tên tài khoản của người đặt làm tên người bệnh |
| Thông tin tuổi/ngày sinh | Ghi phần biết được | Ít nhất năm sinh theo chính sách giả lập | Nếu chưa biết, lưu yêu cầu chờ bổ sung; không bịa ngày, tháng |
| Chủ thể đặt lịch tạm hoặc hồ sơ đã liên kết hợp lệ | Có mã chủ thể tạm khi chưa có hồ sơ | Có đúng một chủ thể của lịch trong phạm vi bài | Không cấp hồ sơ chính thức chỉ để vượt kiểm tra biểu mẫu |
| Cơ sở và loại nhu cầu đặt lịch | Ghi nhu cầu do người đặt chọn/kê khai | Phải ánh xạ vào danh mục được phép đặt | Chuyển bộ phận được giao làm rõ nhu cầu, không tự đưa ra quyết định chuyên môn |
| Thời gian | Có thể mới là ngày/khoảng mong muốn | Có thời điểm bắt đầu, kết thúc, múi giờ và tài nguyên cụ thể | Chưa chọn được khung thì giữ ở yêu cầu, không hiển thị “đã đặt thành công” |
| Người liên hệ, chủ sở hữu kênh | Có nếu đã được cung cấp | Có kênh hợp lệ hoặc phương án nhận xác nhận tại quầy được duyệt | Không giả định số điện thoại thuộc người bệnh |
| Phạm vi được liên hệ | Ghi tình trạng chưa xác minh nếu chưa đủ căn cứ | Đủ căn cứ theo quy trình cho nội dung dự định gửi | Chỉ cấp biên nhận trung tính cho yêu cầu do chính người đặt gửi; chưa gửi dữ liệu hồ sơ hay thông tin vượt quyền |
| Kết quả kiểm tra trùng | Có thể đang chờ | Đã kiểm tra theo dữ liệu hiện có, lưu kết quả và nhiệm vụ còn mở | Không được để “chưa kiểm tra” rồi ngầm coi là “không trùng” |
| Tình trạng hồ sơ thiếu | Liệt kê rõ | Có người/bộ phận chịu trách nhiệm, chốt bổ sung | Không dùng một ghi chú tự do thay cho điều kiện chuyển bước |
| Mã người bệnh, giấy tờ, địa chỉ đầy đủ | Chỉ thu nếu cần và được cung cấp theo kênh được phép | Không bắt buộc với mọi lịch trong mô hình này | Bổ sung ở chốt phù hợp; không công khai yêu cầu tải giấy tờ nhạy cảm qua kênh không được duyệt |
| Thông tin bên chi trả | Có thể chưa biết | Không tự xác nhận quyền lợi hoặc trách nhiệm thanh toán | Ghi “chưa xác định”; chuyển sang quy trình viện phí/quyền lợi riêng |

“Bắt buộc có kênh liên hệ” không đồng nghĩa bắt buộc có điện thoại cá nhân. Cơ sở cần luồng hỗ trợ tại quầy hoặc luồng thủ công được phê duyệt cho người không sử dụng điện thoại. Trong mô hình này, người đó nhận mã hẹn trực tiếp và không phát sinh thông báo điện tử; vẫn cần xác nhận nhu cầu, thời gian, điều kiện tiếp nhận và lưu người đã xác nhận.

### 3.3. Ghi đúng phần chưa biết

Với người chỉ nhớ năm sinh 1972, biểu diễn hợp lệ trong mô hình nội bộ là:

```json
{
  "bookingSubjectId": "BS-SIM-001",
  "declaredName": "Trần Thị Lan",
  "birthInformation": {
    "year": 1972,
    "month": null,
    "day": null,
    "precision": "YEAR",
    "source": "NGUOI_DAT_KHAI_BAO"
  },
  "identityVerification": "UNVERIFIED",
  "patientId": null
}
```

Đây không phải payload FHIR. Không tự chuyển thành ngày 01/01/1972, không đưa thông tin khai báo vào trường “đã kiểm chứng”. Một ô trống cũng cần phân biệt: chưa hỏi, không biết, không muốn cung cấp hay không áp dụng. Các trạng thái này dẫn tới cách xử lý khác nhau.

Khi người bệnh bổ sung ngày sinh đầy đủ, lưu giá trị mới cùng nguồn, thời điểm và người cập nhật. Dữ liệu khai báo ban đầu phải còn truy vết được theo cơ chế lịch sử được duyệt, nhưng không cần nhân bản thông tin nhạy cảm vào mọi dòng nhật ký.

## 4. Người đặt hộ, liên hệ và quyền nhận thông tin

### 4.1. Ba lớp xác minh khác nhau

1. **Kiểm soát kênh:** người đang thao tác có nhận được mã trên kênh đã khai báo hay không?
2. **Định danh người:** người đó là ai theo quy trình của cơ sở?
3. **Phạm vi được phép:** người đó được nhận hoặc thay đổi thông tin gì của người bệnh?

Một mã OTP chỉ hỗ trợ kiểm tra quyền kiểm soát kênh tại thời điểm kiểm tra. Nó không tự chứng minh quan hệ mẹ con, quyền đại diện hoặc quyền đọc hồ sơ. Việc khai “tôi là con” được lưu là quan hệ **tự khai**, không tự đổi thành người đại diện đã xác minh.

FHIR R4 cũng phân biệt người liên quan với chính người bệnh; tài liệu hướng dẫn dùng phần liên hệ của `Patient` cho mục đích giữ thông tin người liên hệ và nêu một người có thể đồng thời giữ nhiều vai trò. Điều này hỗ trợ phân tích vai trò, không tự cấp quyền truy cập. [HL7 FHIR R4: RelatedPerson](https://hl7.org/fhir/R4/relatedperson.html).

### 4.2. Phạm vi liên hệ phải có cấu trúc

Với một người đặt hộ, cần xác định tối thiểu:

- Người nhận và kênh thuộc về ai.
- Nội dung được nhận: biên nhận yêu cầu, xác nhận lịch, nhắc lịch, thay đổi/hủy lịch hay nội dung khác.
- Căn cứ xác nhận phạm vi, ai ghi nhận, thời điểm và thời hạn/điều kiện hết hiệu lực.
- Giới hạn riêng: có được nêu tên người bệnh, tên loại dịch vụ, đường dẫn quản lý lịch hay không.
- Trạng thái hiện tại và cách xử lý khi người bệnh thay đổi hoặc rút quyền liên hệ.

Một bản ghi quyền nhận nhắc lịch không bao gồm quyền nhận kết quả. Một người trả khoản đặt cọc cũng không mặc nhiên có quyền nhận thông tin chuyên môn. Trường hợp trẻ em hoặc người cần đại diện được chuyển theo quy trình đại diện riêng, không giải quyết bằng một ô quan hệ thân nhân.

Trong CS-SIM-A, khi phạm vi liên hệ chưa được xác nhận, hệ thống chỉ cấp biên nhận trung tính cho yêu cầu mà người đặt vừa gửi, không kèm dữ liệu tìm thấy trong hồ sơ, không xác nhận người bệnh đã từng đến cơ sở và không đưa liên kết có thể xem lịch sử. Xác nhận lịch điện tử chỉ được gửi khi đạt chốt quyền liên hệ; luồng tại quầy có thể thay thế nếu được phê duyệt.

### 4.3. Ví dụ nội dung thông báo giới hạn

Thông báo cho người đã được xác nhận quyền nhận nhắc lịch có thể chỉ gồm mã hẹn, thời gian, cơ sở và hướng dẫn liên hệ hành chính cần thiết. Không tự chèn ngày sinh, giấy tờ, danh sách lần đến, kết quả hoặc thông tin tài chính vào mẫu tin.

Đường dẫn quản lý lịch, nếu có, phải giới hạn phạm vi, thời hạn và bước xác thực theo chính sách. Không dùng một mã hẹn dễ đoán như mật khẩu truy cập hồ sơ. Khi đổi người liên hệ, phải kiểm tra lại phạm vi và hủy hiệu lực đường dẫn/kênh cũ theo quy trình; đồng thời kiểm tra các tin nhắc còn trong hàng chờ để tránh gửi sau khi quyền đã thay đổi.

## 5. Quy trình đặt lịch khi chưa có hồ sơ đầy đủ

```mermaid
flowchart TD
    A["Nhận nhu cầu và xác định người đặt / người bệnh"] --> B["Thu bộ tối thiểu và tạo chủ thể đặt lịch tạm"]
    B --> C["Tra cứu nghi trùng qua vai trò được cấp quyền"]
    C --> D{"Đủ căn cứ liên kết hồ sơ?"}
    D -->|Có| E["Liên kết hồ sơ theo quy trình, lưu bằng chứng"]
    D -->|Chưa| F["Giữ chủ thể tạm, mở nhiệm vụ đối chiếu"]
    E --> G["Kiểm tra lịch trùng, tài nguyên và quyền liên hệ"]
    F --> G
    G --> H{"Đủ điều kiện xác nhận?"}
    H -->|Chưa| I["Yêu cầu chờ xử lý hoặc giữ chỗ có hạn"]
    H -->|Có| J["Xác nhận lịch, ghi điều kiện cần bổ sung"]
    I --> K["Bổ sung đúng thông tin còn thiếu"]
    K --> G
    J --> L["Bàn giao cho tiếp nhận trước lúc sử dụng dịch vụ"]
    L --> M["Xác minh và liên kết hồ sơ, kiểm tra lại quyền liên hệ"]
    M --> N["Thực hiện chốt tiếp nhận riêng, không tự sinh lượt từ lúc đặt lịch"]
```

### Bước 1. Ghi nhận nhu cầu, không thu hồ sơ vượt mục đích

Nhân viên hỏi rõ ai sẽ sử dụng dịch vụ, ai đang đặt và người nhận xác nhận là ai. Nhu cầu được ghi theo danh mục cho phép đặt lịch, không yêu cầu người đặt tự điền chẩn đoán. Nếu cần một bước đánh giá chuyên môn riêng để xác định điều kiện cung cấp dịch vụ, chuyển đến đầu mối chuyên môn; người đặt lịch không tự quyết định thay.

### Bước 2. Tìm hồ sơ bằng dữ kiện hiện có

Tra cứu theo phạm vi cơ sở và quyền của nhân viên. Họ tên chuẩn hóa, năm sinh, mã hồ sơ do người dùng cung cấp hoặc kênh liên hệ là các tín hiệu tìm kiếm; không tín hiệu đơn lẻ nào trong mô hình được dùng để tự gộp hồ sơ.

Màn hình công khai không trả danh sách tên, ngày sinh và lịch sử của các hồ sơ gần giống. Nhân viên được phân quyền chỉ xem phần cần thiết để đối chiếu. Nếu chưa đủ căn cứ xác nhận, giữ `patientId = null` trên chủ thể tạm và mở nhiệm vụ đối chiếu, thay vì chọn hồ sơ đứng đầu danh sách.

### Bước 3. Kiểm tra lịch trùng và tài nguyên

Kiểm tra lịch đang hiệu lực theo chủ thể đã biết, các ứng viên cần đối chiếu và tài nguyên của cơ sở. Nếu chỉ nghi cùng một người, cảnh báo phải nêu mức chắc chắn; không tự hủy lịch của một hồ sơ khác.

Tài nguyên hết chỗ là một lỗi độc lập với định danh người bệnh. CS-SIM-A chỉ xác nhận khi việc giữ chỗ được hệ thống lịch chấp nhận tại thời điểm lưu, tránh tình huống hai nhân viên cùng nhìn thấy một chỗ trống rồi cùng xác nhận.

### Bước 4. Xác nhận đúng phạm vi cam kết

Thông điệp xác nhận cho biết lịch đã được giữ theo điều kiện nào, cần bổ sung thông tin gì trước tiếp nhận và ai hỗ trợ nếu dữ kiện thay đổi. Không diễn đạt “hồ sơ đã xác minh”, “đã tiếp nhận khám” hoặc “bảo hiểm đã duyệt” nếu những bước đó chưa diễn ra.

### Bước 5. Bàn giao có trách nhiệm

Danh sách bàn giao cần chứa mã hẹn, chủ thể tạm/hồ sơ đã liên kết, mức xác minh, nhiệm vụ đối chiếu đang mở, điều kiện còn thiếu và phạm vi liên hệ. Người tiếp nhận kiểm tra lại dữ kiện trước khi nối lịch với hồ sơ chính thức. Nếu vẫn còn mâu thuẫn định danh, chuyển luồng xử lý được duyệt; không tạo lượt trên một hồ sơ đoán chọn để cho qua hàng chờ.

## 6. Trạng thái lịch và trạng thái hồ sơ phải độc lập

Bộ trạng thái sau chỉ phục vụ tình huống CS-SIM-A:

| Trục | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Yêu cầu/lịch | `REQUESTED` | Đã lưu nhu cầu, chưa có cam kết giữ chỗ |
| Yêu cầu/lịch | `HELD` | Giữ tạm tài nguyên đến một hạn cụ thể |
| Yêu cầu/lịch | `BOOKED` | Đã xác nhận lịch và tài nguyên; có thể còn điều kiện bổ sung hồ sơ được phép |
| Yêu cầu/lịch | `CANCELLED` / `EXPIRED` | Đã hủy hoặc giữ tạm hết hạn; tài nguyên phải được giải phóng tương ứng |
| Mức định danh | `UNVERIFIED` / `PENDING_REVIEW` / `VERIFIED_LINK` | Chưa xác minh, đang đối chiếu hoặc đã liên kết có căn cứ |
| Quyền liên hệ | `PENDING` / `ACTIVE` / `REVOKED` | Chưa xác nhận phạm vi, đang hiệu lực hoặc đã rút/hết hiệu lực theo quy tắc |
| Nhiệm vụ hồ sơ | `OPEN` / `RESOLVED` | Còn việc cần xử lý hay đã chốt kèm kết luận |

`BOOKED + PENDING_REVIEW` là tổ hợp hợp lệ trong mô hình, vì chính sách đã cho phép đặt lịch trước khi hoàn thiện hồ sơ. `BOOKED` không thay đổi mức định danh sang `VERIFIED_LINK` và không tạo lượt khám.

Giả định CS-SIM-A giữ tạm tối đa **10 phút**. Hết hạn mà chưa đủ điều kiện thì chuyển giữ chỗ sang `EXPIRED`, giải phóng tài nguyên và ghi lý do; nhu cầu có thể tiếp tục ở hàng chờ bằng một quyết định riêng. Mốc 10 phút là tham số giả lập, không phải khuyến nghị áp dụng chung.

Cần tách ba sự kiện:

- Người đặt xác nhận muốn giữ lịch.
- Cơ sở xác nhận tài nguyên và lịch đã được đặt.
- Cơ sở thực hiện chốt tiếp nhận/lượt sử dụng dịch vụ sau xác minh cần thiết.

Ngay cả khi một hệ thống khác có bản ghi lượt dự kiến phục vụ kế hoạch, nó cũng không được dùng làm bằng chứng người bệnh đã đến hoặc dịch vụ đã thực hiện. Trong CS-SIM-A, thao tác tạo lịch không sinh bất kỳ lượt khám nào.

## 7. Ba kiểu “trùng” và thời điểm xử lý

### 7.1. Nghi trùng hồ sơ người bệnh

Hai hồ sơ có tên và năm sinh giống nhau có thể là hai người khác nhau; một người cũng có thể có hai hồ sơ khác nhau. Dữ liệu chưa đủ ở bước đặt lịch chủ yếu giúp **phát hiện tín hiệu** và tránh tạo thêm hồ sơ không cần thiết.

- **Lúc đặt:** tìm kiếm, lưu mã vụ việc đối chiếu và chủ thể tạm; chưa gộp.
- **Trước tiếp nhận:** bộ phận có thẩm quyền đối chiếu thêm dữ liệu theo quy trình; chọn đúng hồ sơ để liên kết lịch nếu đã đủ căn cứ.
- **Khi xác nhận hai hồ sơ thực sự thuộc cùng người:** chuyển sang quy trình gộp riêng, có người rà soát/phê duyệt và lưu quan hệ mã cũ, mã còn dùng, các liên kết bị ảnh hưởng, người thao tác và thời điểm. Không gộp tự động từ màn hình đặt lịch.

Liên kết một lịch với hồ sơ đúng không có nghĩa hai hồ sơ ứng viên đã được gộp. Nếu phát hiện liên kết sai, cần sửa có dấu vết trước/sau, rà lại tin đã gửi và các đối tượng đã tham chiếu; không xóa lịch sử để che thay đổi.

### 7.2. Nghi trùng lịch hẹn

Quy tắc cảnh báo giả lập: cùng chủ thể đã xác định, cùng loại nhu cầu, cùng cơ sở và khoảng thời gian giao nhau, với lịch còn hiệu lực. Hai khoảng `[a, b)` và `[c, d)` giao nhau khi `a < d` và `c < b`; kết thúc đúng lúc lịch sau bắt đầu không được coi là giao nhau trong quy tắc này.

Nếu định danh chỉ là ứng viên gần giống, đưa cảnh báo cần xác minh nội bộ, không trả chi tiết lịch của ứng viên cho người đặt. Cùng số điện thoại của một gia đình không đủ kết luận cùng người bệnh. Hai người khác nhau cùng sử dụng số của Khoa có thể cần hai lịch riêng.

Một lịch trùng đã được xác minh nên được người có quyền xử lý bằng việc dùng lại, đổi hoặc hủy theo quy trình. Không tạo lịch thứ hai rồi âm thầm xóa lịch thứ nhất. Nếu chỉ đổi giờ, phải liên kết yêu cầu thay đổi với lịch gốc và kiểm tra lại tài nguyên.

### 7.3. Gửi lặp cùng yêu cầu

Người dùng bấm lại sau khi mạng chậm không phải là một nhu cầu đặt lịch mới. Hệ thống cần mã nhận diện lần gửi theo kênh, gắn với cùng người gửi/ngữ cảnh và cùng nội dung để có thể trả lại mã hẹn đã tạo mà không giữ thêm chỗ.

Nếu cùng mã lần gửi nhưng nội dung khác, báo xung đột và yêu cầu xác định thao tác thay đổi; không tự sửa lịch cũ. Nếu hai kênh tạo hai mã khác nhau, cơ chế chống gửi lặp không đủ; vẫn cần kiểm tra trùng lịch theo nghiệp vụ. Không dùng số điện thoại làm mã duy nhất cho mọi lịch của một gia đình.

## 8. Quyền truy cập, nhật ký và ranh giới tài chính

| Vai trò giả lập | Được làm | Không tự động được làm |
|---|---|---|
| Người đặt qua cổng công khai | Tạo yêu cầu, xem phần lịch được cấp quyền | Tìm hồ sơ theo tên và xem các lịch cũ của ứng viên |
| Nhân viên đặt lịch | Xem dữ liệu tối thiểu, kiểm tra lịch/tài nguyên, mở nhiệm vụ đối chiếu | Gộp hồ sơ, đọc kết quả hoặc thay đổi bên chi trả |
| Nhân viên tiếp nhận | Đối chiếu định danh và liên kết lịch theo quyền | Gộp hồ sơ nếu không có vai trò phê duyệt riêng |
| Bộ phận quản lý định danh | Rà soát vụ nghi trùng, đề xuất/thực hiện theo phân tách trách nhiệm được duyệt | Bỏ qua phê duyệt và lịch sử thay đổi |
| Bộ phận viện phí/quyền lợi | Xử lý khoản thu, phân bổ trách nhiệm theo hồ sơ nghiệp vụ riêng | Suy quyền nhận kết quả từ vai trò người trả tiền |

Nhật ký cần ghi được ai tạo yêu cầu, ai xác nhận lịch, nguồn dữ liệu, lần tra cứu/liên kết hồ sơ, thay đổi người liên hệ, quyền gửi tin và quyết định hủy/đổi lịch. Nên tham chiếu mã bản ghi/bằng chứng trong vùng được kiểm soát, tránh sao chép giấy tờ hoặc nội dung hồ sơ vào nhật ký kỹ thuật thông thường.

Không giữ yêu cầu bỏ dở và dữ liệu chủ thể tạm vô thời hạn chỉ vì “có thể dùng sau”. Chính sách lưu giữ, xử lý khi hết mục đích và trách nhiệm phê duyệt phải được xác định cho từng nhóm bản ghi; bài không đặt ra một thời hạn pháp lý chung.

Tạo lịch không chứng minh đã phát sinh dịch vụ phải thu. Trong tình huống chính của bài, **chưa có khoản thu nào** và **chưa xác định bên chi trả**. Không ghi Khoa là người chịu toàn bộ viện phí chỉ vì anh đặt hộ. Nếu cơ sở có khoản đặt cọc riêng, phải mô hình hóa giao dịch và điều kiện hủy/hoàn riêng, liên kết bằng mã hẹn; không đổi khoản đặt cọc thành doanh thu dịch vụ đã thực hiện hoặc tự quyết phần bảo hiểm chịu.

## 9. Sản phẩm mẫu: đặt hộ khi chỉ biết năm sinh

### 9.1. Dữ kiện đầu vào

Tất cả dữ liệu sau là giả lập; `PHONE-SIM-*` và `GT-SIM-*` là nhãn kiểm thử, không phải số liên hệ hay giấy tờ thật.

| Thành phần | Dữ kiện |
|---|---|
| Cơ sở | `CS-SIM-A`, có luồng đặt lịch thông thường cho phép dùng chủ thể tạm |
| Người đặt | Nguyễn Minh Khoa; tự khai là con của người sẽ sử dụng dịch vụ |
| Người bệnh dự kiến | Trần Thị Lan; chỉ biết năm sinh 1972 lúc bắt đầu yêu cầu |
| Kênh liên hệ | `PHONE-SIM-01` thuộc Khoa; chưa phải số cá nhân đã xác minh của bà Lan |
| Nhu cầu | Mã danh mục đặt lịch `LH-SIM-01`; chỉ dùng để điều phối tài nguyên |
| Thời gian muốn đặt | 09:00–09:20 ngày 14/03/2030, múi giờ `Asia/Ho_Chi_Minh` |
| Tài nguyên | `ROOM-SIM-03`, sức chứa một lịch trong khoảng trên, đang trống lúc bắt đầu |
| Ứng viên nội bộ 1 | `NB-SIM-017`: Trần Thị Lan, ngày sinh 19/04/1972, mã giấy tờ thử nghiệm `GT-SIM-A1` |
| Ứng viên nội bộ 2 | `NB-SIM-028`: Trần Thị Lan, ngày sinh 08/11/1972, mã giấy tờ thử nghiệm `GT-SIM-A2` |
| Quyền người đặt | Chưa được xác nhận phạm vi liên hệ khi bắt đầu; không có quyền đọc hồ sơ |

Hai hồ sơ ứng viên được mô tả ở đây cho người học phân tích. Cổng đặt lịch của Khoa không được hiển thị bảng dữ liệu ứng viên này.

### 9.2. Chuỗi xử lý và đầu ra mong đợi

1. **Lưu yêu cầu:** tạo `REQ-SIM-301` và `BS-SIM-001`; lưu tên, năm sinh với độ chính xác `YEAR`, vai trò người đặt hộ, chủ sở hữu kênh, nguồn khai báo. `patientId` còn trống; không tạo hồ sơ người bệnh mới.
2. **Kiểm tra nghi trùng:** nhân viên có quyền nhận thấy hai ứng viên. Mở `IDR-SIM-031`, mức định danh `PENDING_REVIEW`; không chọn `NB-SIM-017` chỉ vì đứng đầu danh sách, không gộp với `NB-SIM-028`.
3. **Giữ tạm:** hệ thống giữ `ROOM-SIM-03` cho khung giờ đã chọn với hạn 10 phút. Lịch ở `HELD`; người đặt không được thông báo là đã tiếp nhận khám.
4. **Chốt quyền liên hệ:** trong thời hạn giữ, bà Lan trực tiếp xác nhận phạm vi nhận xác nhận và nhắc lịch cho Khoa theo quy trình giả lập đã được cơ sở phê duyệt. Nhân viên lưu mã bằng chứng `AUTH-SIM-041`, phạm vi, người ghi nhận và điều kiện hết hiệu lực. Bước này không xác nhận bà Lan thuộc hồ sơ ứng viên nào, không cấp quyền nhận kết quả và không thay thế quy trình đại diện pháp lý.
5. **Xác nhận lịch:** đã đủ bộ tối thiểu, quyền liên hệ và chỗ giữ còn hiệu lực; tạo/xác nhận `APT-SIM-301` ở `BOOKED`, tham chiếu `BS-SIM-001`. Thông báo chỉ gồm nội dung hành chính nằm trong phạm vi được phép. Nhiệm vụ `IDR-SIM-031` tiếp tục mở và chuyển cho tiếp nhận.
6. **Gửi lặp:** yêu cầu `REQKEY-SIM-301` cùng nội dung được gửi lại do mạng chậm. Hệ thống trả lại `APT-SIM-301`; không sinh lịch hay giữ chỗ thứ hai.
7. **Đối chiếu khi tiếp nhận:** bà Lan cung cấp dữ kiện ngày sinh 19/04/1972 và giấy tờ thử nghiệm `GT-SIM-A1`. Nhân viên kiểm tra theo quy trình giả lập, xác nhận liên kết với `NB-SIM-017`, cập nhật độ chính xác ngày sinh và lưu lịch sử liên kết từ chủ thể tạm. Không sửa `NB-SIM-028`, vì chưa có căn cứ cho rằng hai hồ sơ thuộc cùng người.
8. **Đóng nhiệm vụ đúng kết luận:** `IDR-SIM-031` ghi “đã xác định hồ sơ phù hợp cho lịch này; không kết luận gộp hai ứng viên”. Chốt tiếp nhận sau đó được thực hiện riêng. Bài dừng ở bàn giao; không phát sinh chỉ định hay kết quả từ dữ liệu đặt lịch.

Trước bước 7, hệ thống chỉ có một lịch được xác nhận và một chủ thể tạm; chưa có liên kết hồ sơ chính thức. Sau bước 7, lịch vẫn là `APT-SIM-301`, đã có liên kết đúng `NB-SIM-017`; số lịch không tăng, các hồ sơ ứng viên không bị gộp và không có khoản thu được tạo.

### 9.3. Nhánh ngoại lệ cần xác định trước

| Sự kiện | Cách xử lý trong mô hình | Điều không được làm |
|---|---|---|
| Bà Lan chưa xác nhận phạm vi liên hệ trong 10 phút | Hết hạn giữ, giải phóng tài nguyên; để nhu cầu trong hàng chờ phù hợp hoặc hỗ trợ tại quầy | Giữ chỗ vô hạn, gửi dữ liệu hồ sơ cho Khoa vì đã có số điện thoại |
| Một yêu cầu khác đã chiếm chỗ trước lúc xác nhận | Không thông báo đặt thành công; đề nghị khung khác hoặc hàng chờ | Ghi `BOOKED` dù hệ thống lịch từ chối tài nguyên |
| Hai kênh tạo lịch cùng giờ cho `BS-SIM-001` | Kiểm tra và đối chiếu lịch trùng, dùng lại hoặc thay đổi theo người có quyền | Tạo hai lịch rồi tự xóa một lịch không lưu lý do |
| Khoa đặt thêm cho một người khác bằng cùng kênh liên hệ | Tạo chủ thể riêng, đánh giá lịch và tài nguyên riêng | Gộp hai người vì dùng chung `PHONE-SIM-01` |
| Khi đến, dữ kiện không khớp cả hai ứng viên | Giữ vụ đối chiếu mở, chuyển người có thẩm quyền; chưa nối vào hồ sơ đoán chọn | Điền đè ngày sinh một ứng viên để khớp biểu mẫu |
| Người bệnh chỉ cho phép liên hệ trực tiếp với mình từ nay | Kiểm tra kênh mới, cập nhật phạm vi, dừng/hủy tin chờ và quyền truy cập cũ phù hợp | Tiếp tục gửi tin theo dữ liệu liên hệ đã lưu lúc tạo lịch |
| Người bệnh hủy lịch trước sử dụng dịch vụ | Hủy lịch có lý do, giải phóng tài nguyên, xử lý tin nhắc | Ghi nhận dịch vụ đã thực hiện hoặc tự tạo khoản hoàn khi chưa có khoản thu |

### 9.4. Điểm kiểm chứng cho tình huống

- Tra theo `REQ-SIM-301` chỉ ra được người đặt, người bệnh dự kiến và chủ sở hữu kênh là các vai trò riêng.
- Khi chỉ có năm sinh, không xuất hiện ngày sinh mặc định trong dữ liệu đã xác minh.
- Hai ứng viên hồ sơ không làm phát sinh lần gộp hoặc một hồ sơ chính thức thứ ba.
- Lịch `BOOKED` giữ đúng một chỗ, dù yêu cầu được gửi lặp; nhiệm vụ đối chiếu vẫn thấy được ở tiếp nhận.
- Không có dữ liệu ứng viên, kết quả, quyền lợi hay trách nhiệm viện phí bị gửi cho người đặt ngoài phạm vi được phép.
- Khi liên kết hồ sơ sau xác minh, mã hẹn giữ nguyên và lịch sử chuyển từ chủ thể tạm có thể truy vết.
- Thao tác đặt lịch không tạo lượt khám, chỉ định, kết quả hoặc khoản thu dịch vụ.

### 9.5. Bộ tiêu chí nghiệm thu đầu-cuối

Đây là sản phẩm yêu cầu nghiệp vụ có thể dùng để xây dựng kiểm thử chấp nhận cho CS-SIM-A. Các dòng sau cùng kiểm chứng tình huống ở mục 9.1–9.2; nhánh lỗi được kiểm thử độc lập, không cộng vào số lịch của luồng thành công.

| Mã | Given: điều kiện ban đầu | When: hành động | Then: đầu ra phải quan sát được |
|---|---|---|---|
| AC-01 | Khoa đặt hộ bà Lan, chỉ biết năm 1972, chưa có hồ sơ được chọn | Lưu `REQ-SIM-301` | Có `BS-SIM-001` với độ chính xác `YEAR`, tháng/ngày trống, nguồn khai báo, `patientId = null`; người đặt và chủ sở hữu kênh được ghi riêng; chưa có hồ sơ người bệnh mới |
| AC-02 | Nhân viên thấy hai ứng viên `NB-SIM-017` và `NB-SIM-028`, chưa đủ căn cứ liên kết | Ghi kết quả kiểm tra nghi trùng | Có `IDR-SIM-031` ở `OPEN`, định danh `PENDING_REVIEW`, đầu mối xử lý trước chốt tiếp nhận; cổng công khai không nhận dữ liệu ứng viên; không có thao tác gộp |
| AC-03 | Bộ tối thiểu đủ, `AUTH-SIM-041` có hiệu lực cho xác nhận/nhắc lịch, chỗ giữ còn hạn và được hệ thống chấp nhận | Chốt lịch cho 09:00–09:20 ngày 14/03/2030 | Có đúng một `APT-SIM-301` ở `BOOKED`, liên kết chủ thể tạm, chiếm một chỗ `ROOM-SIM-03`, vẫn hiển thị nhiệm vụ định danh; không sinh lượt khám, chỉ định, kết quả hay khoản thu |
| AC-04 | `REQKEY-SIM-301` đã tạo lịch, cùng người gửi/ngữ cảnh và cùng nội dung | Gửi lại yêu cầu sau lỗi mạng | Trả đúng mã `APT-SIM-301`, không giữ thêm chỗ; nếu nội dung khác thì báo xung đột, không ghi đè lịch bằng lần gửi lại |
| AC-05 | Quy trình đối chiếu tại tiếp nhận đã xác nhận dữ kiện của `NB-SIM-017` | Nhân viên có quyền liên kết hồ sơ | Mã hẹn giữ nguyên, lưu lịch sử từ chủ thể tạm tới hồ sơ đúng; `IDR-SIM-031` được chốt kèm kết luận không gộp; `NB-SIM-028` không bị sửa; chốt tiếp nhận vẫn là bước riêng |
| AC-06 | Chỗ giữ hết hạn hoặc hệ thống từ chối tài nguyên; chưa có lịch được xác nhận | Người đặt yêu cầu hoàn tất | Không có thông báo `BOOKED`; giữ chỗ hết hạn được giải phóng, lý do và lựa chọn hàng chờ/khung khác được lưu; không giữ vô hạn hoặc tự lấy chỗ của người khác |
| AC-07 | Người bệnh rút phạm vi liên hệ cũ, có tin nhắc đang chờ | Cập nhật quyền liên hệ theo quy trình | Quyền và đường dẫn cũ hết hiệu lực phù hợp; tin chờ được dừng/hủy và kiểm tra lại quyền trước khi gửi; thay đổi này không tự giải quyết định danh hoặc tạo lịch mới |

### 9.6. Vì sao chọn các điểm thiết kế này?

1. **Chủ thể tạm ổn định, không bịa định danh:** mã `BS-SIM-001` cho phép truy vết cùng người bệnh dự kiến qua nhiều bước, trong khi năm sinh vẫn chỉ là dữ liệu khai báo. Nhờ vậy không phải tạo hồ sơ chính thức thứ ba hoặc gán ngày sinh 01/01 để qua biểu mẫu; khi xác minh có thể liên kết có lịch sử mà không đổi mã hẹn.
2. **Tách ba trục lịch, định danh và quyền liên hệ:** một lịch có thể đủ điều kiện `BOOKED` nhưng còn `PENDING_REVIEW`; quyền `ACTIVE` chỉ cho phép nội dung trong phạm vi đã chốt. Thiết kế này giữ được nhu cầu đặt lịch hợp lệ mà không biến sự đồng ý nhận nhắc lịch thành bằng chứng định danh hay quyền nhận kết quả.
3. **Hai lớp chống trùng:** mã lần gửi xử lý thao tác gửi lặp; quy tắc chủ thể/nhu cầu/cơ sở/khoảng giao nhau xử lý nhu cầu được gửi qua nhiều kênh. Chỉ lớp đầu không phát hiện được hai mã yêu cầu khác nhau; chỉ lớp sau có thể chặn nhầm người khác trong gia đình nếu dùng số điện thoại làm khóa.
4. **Cam kết tài nguyên tại lúc chốt, bàn giao theo nhiệm vụ:** việc nhìn thấy chỗ trống không phải là xác nhận. Chỉ chốt khi hệ thống lịch chấp nhận và giữ chỗ còn hạn; nhiệm vụ đối chiếu có đầu mối và điều kiện chặn trước tiếp nhận giúp ngoại lệ không bị thất lạc trong một ô ghi chú tự do.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả vận hành | Cách sửa trong yêu cầu nghiệp vụ |
|---|---|---|
| Dùng tài khoản người đặt làm người bệnh | Lịch của mẹ nằm dưới tên con | Bắt chọn đặt cho ai, lưu hai vai trò và chủ thể riêng |
| Bắt đủ hồ sơ mới cho lưu yêu cầu | Nhân viên bịa dữ liệu hoặc mất nhu cầu | Tách lưu yêu cầu, xác nhận lịch và chốt tiếp nhận |
| Dùng tên và số điện thoại làm khóa người bệnh | Nhầm các thành viên cùng gia đình | Dùng mã chủ thể/hồ sơ ổn định; số điện thoại là thuộc tính có chủ sở hữu |
| Dùng ngày sinh mặc định cho dữ liệu chỉ biết năm | Làm sai tra cứu và định danh về sau | Lưu độ chính xác, nguồn và mức xác minh |
| Tra cứu trùng một lần rồi bỏ qua | Bỏ sót mâu thuẫn khi được bổ sung dữ liệu | Kiểm tra lại trước liên kết hồ sơ và khi thông tin trọng yếu thay đổi |
| Cho phép gộp ngay từ màn hình đặt lịch | Liên kết sai dữ liệu lịch sử và trách nhiệm tài chính | Tách quy trình gộp có rà soát, phê duyệt và lưu vết |
| Coi xác thực điện thoại là quyền nhận kết quả | Lộ thông tin ngoài phạm vi đặt lịch | Tách kiểm soát kênh, định danh và quyền nhận từng loại nội dung |
| Coi `BOOKED` là “đã đến” | Sai hàng chờ, số lượt và thống kê | Tách trục trạng thái và sự kiện tiếp nhận |
| Chặn mọi người dùng chung điện thoại vì sợ trùng lịch | Không đặt được cho các thành viên khác nhau | Kiểm tra theo chủ thể và tài nguyên, dùng kênh liên hệ như tín hiệu phụ |
| Đặt hộ đồng nghĩa chịu viện phí | Phân bổ sai trách nhiệm | Ghi riêng bên đặt, bên liên hệ và bên chi trả; xác minh ở luồng tài chính |

## Bài thực hành

### Bài 1. Thiết kế biểu mẫu tối thiểu

Một người đặt hộ chỉ cung cấp tên người bệnh, năm sinh và điện thoại của chính mình; chưa chọn cơ sở hoặc giờ. Hãy phân loại trạng thái được phép đạt tới trong CS-SIM-A, chỉ ra thông tin còn thiếu để xác nhận và xác định dữ liệu không nên thu chỉ để lưu yêu cầu.

### Bài 2. Phân biệt ba vấn đề trùng

Xét độc lập các ca sau:

- Một lần gửi bị gọi lại với cùng `REQKEY`, cùng chủ thể và cùng nội dung.
- Hai hồ sơ có cùng tên và năm sinh nhưng khác giấy tờ thử nghiệm.
- Hai lịch còn hiệu lực của cùng chủ thể, cùng loại nhu cầu và cơ sở, lần lượt 09:00–09:20 và 09:10–09:30 cùng ngày.
- Hai người khác nhau dùng chung điện thoại của người đặt hộ; khung tài nguyên được chọn khác nhau và đều còn chỗ.

Với mỗi ca, nêu đối tượng cần xử lý, điều có thể kết luận và điều chưa được kết luận.

### Bài 3. Bàn giao khi quyền liên hệ thay đổi

Một lịch đã `BOOKED`, hồ sơ còn `PENDING_REVIEW`. Người bệnh yêu cầu ngừng gửi nhắc lịch cho người con và cung cấp kênh riêng. Hãy nêu các việc cần làm với phạm vi liên hệ, tin nhắc đang chờ, liên kết quản lý lịch và nhiệm vụ đối chiếu hồ sơ. Có cần tạo lịch mới hay lượt khám ngay không?

### Bài 4. Thiết kế nghiệm thu cho chốt tài nguyên và thời hạn giữ

Các ca sau độc lập với tình huống bà Lan và độc lập với nhau. Tại `CS-SIM-A`, nhu cầu `LH-SIM-02` được phép dùng chủ thể tạm; `BS-SIM-401` đã có tên và năm sinh hợp lệ, phạm vi xác nhận/nhắc lịch `ACTIVE`, tra cứu nghi trùng đã thực hiện và bàn giao việc định danh cho tiếp nhận. Tài nguyên `ROOM-SIM-04` có sức chứa một lịch cho 10:00–10:20 ngày 15/03/2030, múi giờ `Asia/Ho_Chi_Minh`. Không có khoản thu, bên chi trả chưa xác định. Hệ thống coi thời điểm hết hạn là không còn quyền dùng chỗ giữ.

| Ca kiểm thử | Dữ kiện tại lúc chốt |
|---|---|
| A | Chỗ giữ của `BS-SIM-401` còn hiệu lực đến 08:10; lúc 08:09 hệ thống xác nhận quyền dùng chỗ và chấp nhận lưu lịch |
| B | Cùng hạn 08:10; yêu cầu chốt tới hệ thống đúng 08:10, chỗ giữ đã hết hiệu lực |
| C | Ảnh danh sách chỗ trống lúc 08:00 chưa tạo giữ chỗ; lúc 08:02 một yêu cầu cho chủ thể khác đã chiếm chỗ hợp lệ trước, hệ thống từ chối yêu cầu của `BS-SIM-401` |

Hãy viết ba tiêu chí Given–When–Then tương ứng A–C, mỗi tiêu chí nêu trạng thái lịch/kết quả yêu cầu, tình trạng tài nguyên, thông báo được gửi và hướng xử lý tiếp. Bổ sung hai điều kiện bất biến: dữ liệu nào không được tự tạo từ việc đặt lịch, và quyền người đặt không bao gồm điều gì. Không đề nghị khung giờ cụ thể khác vì đề chưa cung cấp khả dụng của khung khác.

### Gợi ý đối chiếu

<details>
<summary>Mở sau khi tự làm</summary>

**Bài 1:** Có thể lưu `REQUESTED` với chủ thể tạm và dữ liệu khai báo. Chưa đủ để `BOOKED` vì chưa có cơ sở, nhu cầu đã ánh xạ, khung giờ/tài nguyên và chốt quyền liên hệ/phương án xác nhận hợp lệ. Cần bổ sung đúng các mục này, ghi kiểm tra trùng theo dữ kiện hiện có và việc cần làm trước tiếp nhận. Không bắt nộp kết quả cũ, toàn bộ hồ sơ hay giấy tờ nhạy cảm chỉ để lưu yêu cầu trong mô hình đã cho.

**Bài 2:** Ca đầu là gửi lặp, trả kết quả cũ và không giữ thêm chỗ. Ca hai là ứng viên cần đối chiếu; chưa đủ căn cứ gộp hoặc kết luận cùng người. Ca ba là trùng lịch theo quy tắc giao nhau đã nêu, cần người có quyền chọn dùng lại/đổi/hủy theo quy trình. Ca cuối không trùng người bệnh chỉ từ việc dùng chung điện thoại; vẫn kiểm tra độc lập tài nguyên và chủ thể.

**Bài 3:** Xác minh và ghi nhận phạm vi/kênh mới theo quy trình, vô hiệu hóa quyền cũ phù hợp, rà soát tin chờ và đường dẫn cũ; lưu lịch sử thay đổi. Giữ mã hẹn nếu lịch không thay đổi. Nhiệm vụ đối chiếu hồ sơ vẫn mở đến khi được giải quyết; đổi quyền liên hệ không tự giải quyết định danh. Không tạo lượt khám chỉ vì cập nhật thông tin liên hệ.

**Bài 4:** Bộ tiêu chí có thể trình bày như sau; các ca không cộng dồn số lịch:

| Ca | Given–When–Then gợi ý |
|---|---|
| A | Given bộ tối thiểu và quyền liên hệ đủ, còn quyền dùng chỗ giữ; When chốt lúc 08:09 và hệ thống chấp nhận; Then có một lịch `BOOKED` chiếm đúng một chỗ, gửi xác nhận hành chính trong phạm vi `ACTIVE`, bàn giao việc định danh trước tiếp nhận. Chỗ giữ được chuyển thành chỗ của lịch đã xác nhận, không tính thành hai chỗ |
| B | Given hết hạn lúc 08:10; When yêu cầu chốt đến đúng 08:10; Then chỗ giữ `EXPIRED` và được giải phóng, không có lịch `BOOKED` từ lần chốt này, không gửi tin thành công; thông báo hết hạn trung tính và đề nghị kiểm tra lại khả dụng/hàng chờ theo quy trình. Muốn chốt lại phải kiểm tra và được cấp chỗ mới, không phục hồi giữ chỗ đã hết hạn chỉ vì quyền liên hệ còn `ACTIVE` |
| C | Given chỉ xem được chỗ trống lúc trước, chưa giữ chỗ, tài nguyên hiện đã có lịch hợp lệ; When yêu cầu của `BS-SIM-401` bị hệ thống từ chối; Then không tạo `BOOKED` hay chiếm thêm tài nguyên, giữ yêu cầu chờ lựa chọn phù hợp và báo chưa xác nhận; không hủy lịch của chủ thể đã có chỗ và không hứa một khung khác chưa được kiểm tra |

Hai bất biến: (1) đặt lịch không tự tạo lượt khám, chỉ định, kết quả hay khoản thu; bên chi trả vẫn “chưa xác định” vì không có sự kiện tài chính; (2) quyền nhận xác nhận/nhắc lịch không cấp quyền xem hồ sơ, nhận kết quả hoặc gộp hồ sơ. Các bất biến ngăn một lần chốt lịch làm thay đổi cả hoạt động thực tế lẫn quyền ngoài phạm vi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bộ trường đủ để lưu `REQUESTED` có thể vẫn chưa đủ để xác nhận `BOOKED`?
2. Nếu chỉ biết năm sinh nhưng nhập 01/01 làm ngày sinh “đã xác minh”, những quyết định nghiệp vụ về sau có thể sai như thế nào?
3. Vì sao quyền liên hệ `ACTIVE` và mức định danh `VERIFIED_LINK` phải là hai thông tin độc lập?
4. Một nhân viên đã liên kết đúng lịch với hồ sơ A. Có thể từ đó kết luận hồ sơ B gần giống cần bị gộp vào A không? Cần bằng chứng và chốt nào cho quyết định khác này?
5. Nếu người đặt đã trả một khoản đặt cọc theo luồng tài chính riêng, có thể tự ghi người đó chịu toàn bộ viện phí hoặc được nhận kết quả không? Vì sao?
6. Báo cáo thống kê dùng số lịch `BOOKED` làm số lượt đã sử dụng dịch vụ sẽ bỏ qua những sự kiện nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `REQUESTED` chỉ lưu được nhu cầu truy vết; `BOOKED` còn cần cơ sở, nhu cầu đã ánh xạ, thời gian/múi giờ/tài nguyên, kiểm tra trùng và quyền liên hệ hoặc phương án tại quầy hợp lệ. Thiếu các chốt này thì chưa thể cam kết có chỗ hay gửi xác nhận đúng quyền.
2. Ngày giả có thể làm tìm nhầm hoặc bỏ sót ứng viên, tạo thêm hồ sơ và liên kết lịch sai; nhãn “đã xác minh” còn che mất việc cần đối chiếu. Phải giữ độ chính xác `YEAR`, nguồn khai báo và phần tháng/ngày chưa biết để chốt sau không dùng giả định như sự thật.
3. `ACTIVE` nói rõ ai được nhận loại tin nào qua kênh nào; `VERIFIED_LINK` nói việc nối chủ thể với hồ sơ có căn cứ hay chưa. Xác nhận quyền nhận nhắc lịch không chọn được hồ sơ giữa hai ứng viên, còn liên kết đúng hồ sơ không tự cho người con quyền nhận tin.
4. Không. Việc xác định A phù hợp cho lịch chỉ giải quyết liên kết của lịch này; B có thể thuộc người khác. Gộp cần xác nhận hai hồ sơ thực sự cùng người theo quy trình riêng, người rà soát/phê duyệt có thẩm quyền và lưu mã trước/sau cùng ảnh hưởng liên kết; không suy ra từ thứ tự ứng viên hay sự giống tên.
5. Không. Giao dịch đặt cọc chỉ chứng minh nghiệp vụ thu tương ứng, không phải cam kết chịu mọi khoản viện phí hay phê duyệt quyền nhận thông tin. Trách nhiệm từng bên và quyền nhận kết quả phải được xác minh trong các luồng có thẩm quyền riêng; không suy phần bảo hiểm chịu từ khoản đặt cọc.
6. Nó bỏ qua hủy lịch, không đến, đổi lịch và việc tiếp nhận/bắt đầu sử dụng dịch vụ theo chốt riêng; một lịch được xác nhận có thể không đi đến sử dụng thực tế. Cần lấy số lượt từ bản ghi/sự kiện lượt theo định nghĩa báo cáo được phê duyệt, không đổi nhãn số lịch thành số lượt.

</details>

## Checklist nghiệm thu

- [ ] Biểu mẫu lưu riêng người đặt, chủ thể đặt lịch, chủ sở hữu kênh và phạm vi liên hệ; đặt hộ không tự thay tên người bệnh.
- [ ] Ca chỉ biết năm sinh lưu độ chính xác `YEAR`, tháng/ngày chưa biết và nguồn khai báo; không có ngày sinh mặc định đã xác minh.
- [ ] Bộ trường được kiểm thử riêng ở ba chốt lưu yêu cầu, xác nhận lịch và trước tiếp nhận; nhu cầu thiếu chỗ chưa được hiển thị thành công.
- [ ] Tra cứu ứng viên chỉ dành cho vai trò có quyền; cổng công khai không trả thông tin ứng viên hoặc xác nhận lịch sử từng đến.
- [ ] Nghi trùng chưa đủ căn cứ để liên kết có nhiệm vụ, đầu mối và chốt xử lý; không tự tạo hồ sơ thứ ba, chọn ứng viên đầu tiên hay gộp hồ sơ.
- [ ] Xác minh kênh, định danh và phạm vi liên hệ được lưu độc lập; mẫu tin không chứa dữ liệu ngoài phạm vi hiện có.
- [ ] Chốt lịch kiểm tra lại quyền dùng tài nguyên và thời hạn giữ; ca hết hạn đúng thời điểm biên không thành `BOOKED` và giải phóng chỗ đúng quy tắc.
- [ ] Gửi lặp cùng mã/ngữ cảnh/nội dung trả một lịch; cùng mã khác nội dung báo xung đột, không ghi đè; khác kênh vẫn kiểm tra trùng nghiệp vụ.
- [ ] Kiểm thử khoảng thời gian giao nhau tách khỏi dùng chung điện thoại; hai người khác nhau không bị gộp/chặn chỉ từ kênh gia đình.
- [ ] Đổi/rút quyền liên hệ xử lý cả đường dẫn cũ và tin nhắc chờ; trước khi gửi kiểm tra lại quyền, không chỉ dựa vào ảnh trạng thái lúc xếp hàng.
- [ ] Bàn giao và sửa liên kết giữ nguyên mã hẹn, lưu nguồn/bằng chứng và lịch sử trước/sau; lượt khám, chỉ định và kết quả chỉ phát sinh từ chốt riêng.
- [ ] Tạo/hủy lịch trong ca chưa thu tiền không sinh khoản thu/hoàn; bên đặt, bên liên hệ và bên chi trả không bị đồng nhất, phần quyền lợi bảo hiểm chưa xác định không được tự gán.

## 10. Tóm tắt

Bộ dữ liệu tối thiểu phải gắn với quyết định cần đưa ra, không phải với mong muốn hoàn thiện mọi hồ sơ ngay lần đầu. Một yêu cầu có thể được lưu, một chỗ có thể được giữ tạm và một lịch có thể được xác nhận trong khi định danh vẫn chờ đối chiếu theo chính sách được duyệt.

Điểm kiểm soát quan trọng nhất là giữ rõ ranh giới giữa người đặt, người bệnh, quyền liên hệ, hồ sơ chính thức và lịch hẹn. Phát hiện nghi trùng sớm để tránh tạo thêm dữ liệu sai; giải quyết liên kết trước bước sử dụng cần định danh đúng; việc gộp hồ sơ có quy trình phê duyệt riêng. Lịch hẹn được xác nhận không tự chứng minh đã đến, đã sử dụng dịch vụ, đã phát sinh chỉ định, kết quả hoặc trách nhiệm viện phí.

## Tài liệu tham khảo

- [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html): tham khảo ranh giới cuộc hẹn và lượt sử dụng dịch vụ.
- [HL7 FHIR R4: Patient](https://hl7.org/fhir/R4/patient.html): tham khảo thông tin hành chính/nhân khẩu học và phần liên hệ người bệnh.
- [HL7 FHIR R4: RelatedPerson](https://hl7.org/fhir/R4/relatedperson.html): tham khảo phân biệt người liên quan và người bệnh.

Các tài liệu đã được mở để đối chiếu phạm vi khái niệm. Bộ trường tối thiểu, trạng thái nội bộ, hạn giữ và quy trình quyền liên hệ của CS-SIM-A là giả định học tập, không được suy ra là yêu cầu bắt buộc của FHIR hoặc căn cứ pháp lý cho việc chia sẻ dữ liệu.
