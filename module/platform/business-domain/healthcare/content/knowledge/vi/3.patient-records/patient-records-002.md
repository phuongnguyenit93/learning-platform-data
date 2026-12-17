# Tra cứu người bệnh trước khi tiếp nhận hoặc đặt lịch

> **Trọng tâm bài học:** Thiết kế quyết định tra cứu và xác minh để mỗi lịch hẹn, lượt khám được gắn với đúng người bệnh, kể cả khi có tên giống nhau hoặc mã đã gộp. **Nguyên tắc cốt lõi:** Kết quả tìm kiếm chỉ tạo ứng viên; phải xác nhận danh tính, quyền truy cập và mã chuẩn trước phát sinh mới, đồng thời giữ riêng lịch, lượt, chỉ định, kết quả và nghĩa vụ chi trả.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh với lịch hẹn, lượt khám, chỉ định, kết quả và hồ sơ quyền lợi bảo hiểm trong một yêu cầu tiếp nhận.
- Thiết kế bảng quyết định cho bốn kết quả tra cứu, bao gồm nhiều ứng viên, không tìm thấy, thiếu quyền và lỗi nguồn tra cứu.
- Kiểm chứng việc dùng mã chuẩn, chống gửi lặp và xử lý hai quầy đồng thời để không tạo lịch hoặc lượt bản sao.
- Xác định vai trò, bằng chứng và liên kết cần giữ khi xử lý nghi trùng hoặc gộp hồ sơ đã được phê duyệt.
- Tách nghĩa vụ từng bên, khoản đã thu và khoản phải hoàn trong ca hủy dịch vụ; kiểm chứng điều chỉnh kết quả bằng phiên bản có lưu vết.
- Lập tiêu chí nghiệm thu tra cứu bằng dữ liệu giả lập, bao gồm kiểm soát dữ liệu hiển thị và nhật ký theo quyền.

Tra cứu người bệnh không chỉ là tìm một dòng có tên gần giống. Đây là điểm kiểm soát để lịch hẹn và lượt khám được gắn với đúng người, không tạo thêm hồ sơ cho cùng một người và không để thông tin của hai người bị trộn vào nhau.

Trong phân tích vận hành cơ sở y tế, một lựa chọn sai ở quầy tiếp nhận có thể đi theo cả chuỗi: đặt lịch → tiếp nhận → chỉ định dịch vụ → trả kết quả → cấp phát thuốc → viện phí → đối chiếu bảo hiểm. Vì vậy, bài này tập trung vào quyết định nghiệp vụ ở khâu tra cứu, dữ liệu cần đối chiếu và cách kiểm chứng tác động xuống các bước sau. Không đề cập chẩn đoán hoặc lựa chọn điều trị.

> Toàn bộ người, mã, ngày, số tiền và chính sách tình huống dưới đây đều giả lập. Mã liên hệ và giấy tờ có tiền tố `SIM-`, không phải số điện thoại, giấy tờ hay thẻ bảo hiểm thật. Các quy tắc thiết kế là phương án học tập cần được cơ sở phê duyệt, không phải quy định pháp luật hoặc chính sách bảo hiểm áp dụng chung.

## 1. Đầu ra của tra cứu là quyết định về danh tính, không phải một lượt khám mới

Sau bài học, người học cần giải thích và kiểm chứng được bốn kết quả:

- Tìm thấy hồ sơ phù hợp và đã xác minh đủ để sử dụng cho thao tác tiếp theo.
- Có ứng viên nhưng chưa phân biệt được, cần bổ sung thông tin hoặc chuyển người có thẩm quyền.
- Không tìm thấy trong phạm vi tra cứu hợp lệ, đủ điều kiện đề nghị tạo mới sau kiểm tra cuối.
- Không thể kết luận vì thiếu quyền, lỗi hệ thống, dữ liệu chưa đồng bộ hoặc danh tính chưa đủ thông tin.

Không được gộp ba kết quả cuối thành nút “Tạo người bệnh mới”. Đặc biệt, “không có kết quả tìm kiếm” chỉ mô tả lần tìm trong một phạm vi với bộ tiêu chí nhất định, chưa chứng minh người đó chưa có hồ sơ.

ONC mô tả đối sánh người bệnh là nhận diện và liên kết dữ liệu thuộc cùng một người trong hoặc giữa các hệ thống; nhiều thuộc tính nhân khẩu học được kết hợp để hỗ trợ việc này. Bài học sử dụng nguyên tắc đó, nhưng chỉ thiết kế luồng tra cứu trong một cơ sở giả lập. [Nguồn: ONC, Patient Identity and Patient Record Matching](https://healthit.gov/standards-and-technology/patient-identity-and-patient-record-matching/).

### 1.1. Phân biệt các đối tượng dễ bị nhầm

| Đối tượng | Ý nghĩa trong luồng này | Không được hiểu là |
|---|---|---|
| Hồ sơ định danh người bệnh | Thông tin nhận diện một người, mã hồ sơ và lịch sử thay đổi định danh | Một lần đến khám hoặc toàn bộ quyền lợi bảo hiểm |
| Lịch hẹn | Cam kết/đăng ký một khung thời gian, cơ sở và loại dịch vụ cho người bệnh | Bằng chứng người bệnh đã đến, đã khám hoặc đã trả tiền |
| Lượt khám | Sự kiện tiếp nhận/khám cụ thể, có mã và trạng thái riêng | Hồ sơ định danh mới mỗi lần quay lại |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ gắn với lượt khám và người bệnh | Một kết quả đã được thực hiện hoặc khoản tiền chắc chắn đã thu |
| Kết quả | Bản thông tin phát sinh từ thực hiện dịch vụ, có trạng thái/phê duyệt/phiên bản | Dữ liệu được sửa khi đổi tên người bệnh trên màn hình tìm kiếm |
| Khoản viện phí | Nghĩa vụ, khoản thu và điều chỉnh gắn với dịch vụ/chứng từ cụ thể | Một thuộc tính có thể chuyển tùy ý sang hồ sơ đang chọn |
| Hồ sơ quyền lợi bảo hiểm | Thông tin bên chi trả và điều kiện áp dụng tại thời điểm dịch vụ | Căn cứ duy nhất để nhận diện người hoặc cam kết mọi chi phí sẽ được thanh toán |

Một người có thể có nhiều lịch hẹn và nhiều lượt khám. Người chưa có lịch hẹn vẫn có thể được tiếp nhận theo quy trình của cơ sở. Lịch đã hủy không đồng nghĩa hồ sơ người bệnh bị hủy. Chọn được hồ sơ người bệnh cũng chưa có nghĩa đã chọn đúng lượt khám hôm nay.

### 1.2. Ba kiểm tra tách biệt

1. **Đúng người:** Các bằng chứng có đủ để gắn thao tác với người này không?
2. **Đúng hoạt động:** Đang đặt lịch mới, nhận lịch đã có hay tạo lượt tiếp nhận trực tiếp? Có lịch/lượt đang hoạt động cần sử dụng lại không?
3. **Đúng bên chịu phí:** Dịch vụ nào, ngày nào, điều kiện nào làm phát sinh phần bảo hiểm, người bệnh hoặc bên bảo lãnh chịu?

Không lấy câu trả lời của kiểm tra thứ nhất để tự động kết luận hai kiểm tra còn lại.

Để tham chiếu mô hình trao đổi dữ liệu, HL7 FHIR R4 tách [Patient](https://hl7.org/fhir/R4/patient.html), [Appointment](https://hl7.org/fhir/R4/appointment.html) và [Encounter](https://hl7.org/fhir/R4/encounter.html). Bài này dùng chúng để đối chiếu ranh giới đối tượng, không coi mô hình hay trạng thái giả lập là ánh xạ FHIR bắt buộc.

## 2. Thông tin nhận diện: dùng phối hợp, giữ nguồn gốc và mức độ tin cậy

### 2.1. Dữ liệu cần phân tích

| Nhóm dữ liệu | Cách dùng khi tra cứu | Rủi ro và yêu cầu nghiệp vụ |
|---|---|---|
| Mã hồ sơ nội bộ | Tìm chính xác trong đúng hệ thống cấp mã | Phải biết cơ sở/miền cấp mã; mã cũ có thể đã được thay thế hoặc gộp |
| Họ tên hiện tại | Tìm chính xác hoặc gần đúng | Có người trùng tên; giữ dấu và cách viết gốc |
| Tên trước đây/tên khác đã xác minh | Hỗ trợ tìm lại hồ sơ sau đổi tên hoặc khác cách ghi | Ghi nguồn và thời điểm; không tự coi mọi tên gần giống là bí danh |
| Ngày sinh | Thu hẹp danh sách, đối chiếu với thông tin người bệnh cung cấp | Phân biệt ngày đầy đủ, chỉ biết năm, chưa biết; không bịa ngày 01/01 |
| Thông tin giấy tờ | Đối chiếu loại giấy tờ, nơi/hệ thống cấp và mã theo chính sách | Có thể nhập sai, thay đổi hoặc thiếu; mâu thuẫn phải được xử lý, không tự bỏ qua |
| Liên hệ hiện tại và lịch sử liên hệ | Tìm ứng viên khi không nhớ mã hồ sơ | Số dùng chung, đổi chủ, người thân cung cấp; một số không đại diện duy nhất một người |
| Địa chỉ/đặc điểm hành chính khác | Bổ sung phân biệt khi cần và được phép | Có thể đổi hoặc không đầy đủ; không thu thập quá mức chỉ để làm tìm kiếm dễ hơn |
| Người đại diện/người giám hộ | Liên hệ hoặc hỗ trợ xác minh theo quy trình | Người đại diện khác người bệnh; nhiều trẻ có thể cùng người đại diện |
| Mã thẻ/hợp đồng bảo hiểm | Hỗ trợ tìm theo nguồn được phép và xác minh quyền lợi riêng | Thay thẻ không làm đổi người; dữ liệu quyền lợi có thời hạn và không thay thế xác minh danh tính |

Trong mô hình học tập, bước xác nhận sử dụng ít nhất hai thuộc tính định danh của chính người bệnh đã được cơ sở chấp nhận, chẳng hạn họ tên và ngày sinh đầy đủ, kết hợp mã hồ sơ khi có. Không tính tên người đại diện và số liên hệ của người đại diện thành hai bằng chứng độc lập của trẻ. Hai người có thể trùng cả tên lẫn ngày sinh; khi vẫn còn mâu thuẫn phải yêu cầu bằng chứng bổ sung hoặc chuyển xử lý, không chọn theo số lượng trường khớp một cách máy móc.

Không cần hiển thị mọi thuộc tính cho mọi vai trò. Ví dụ nhân viên đặt lịch có thể chỉ được thấy liên hệ đã che một phần, trong khi cán bộ xác minh được phép mở thông tin bổ sung với lý do phù hợp. Quyền sử dụng một trường để đối sánh phía hệ thống cũng cần được quy định; không mặc định rằng trường không hiển thị thì được dùng tùy ý.

### 2.2. Chuẩn hóa để tìm không phải sửa dữ liệu gốc

Giả sử người bệnh giả lập có tên lưu là “Người mô phỏng An”, còn người nhập tìm “nguoi mo phong an”. Hệ thống có thể bỏ phân biệt hoa/thường, khoảng trắng thừa và dấu trong khóa tìm để đưa ra ứng viên. Tên hiển thị vẫn là tên gốc. Việc đổi tên chính thức là nghiệp vụ chỉnh sửa riêng, có xác minh và lưu vết.

Những điểm cần chốt với vận hành:

- Định dạng nhập ngày sinh phải rõ, tránh nhầm ngày/tháng; dữ liệu trao đổi nên có định dạng không mơ hồ.
- Dấu tiếng Việt và ký tự nước ngoài phải được bảo toàn ở dữ liệu gốc.
- Không tự đoán giới tính, quốc tịch hoặc quan hệ gia đình từ tên để quyết định khớp.
- Ngày sinh chưa rõ không được coi là khớp chính xác với ngày sinh đầy đủ.
- Mã giấy tờ phải giữ được số 0 đầu nếu có; không chuẩn hóa tất cả loại giấy tờ theo một quy tắc duy nhất.
- Dữ liệu lịch sử có thể tìm được, nhưng cần phân biệt với dữ liệu đã xác nhận là hiện hành.
- Một trường bị lỗi không được “sửa cho khớp” ngay trên hồ sơ ứng viên trước khi xác định đúng người.

## 3. Luồng tra cứu trước đặt lịch và trước tiếp nhận

### 3.1. Trách nhiệm theo vai trò

| Vai trò | Được làm trong thiết kế giả lập | Điểm dừng |
|---|---|---|
| Nhân viên đặt lịch | Tìm trong phạm vi được cấp; xác nhận danh tính; xem lịch cần thiết; đề nghị tạo lịch | Không xem nội dung kết quả khám, không gộp hồ sơ, không kết luận quyền lợi chi trả cuối cùng |
| Nhân viên tiếp nhận | Đối chiếu thông tin tại quầy; kiểm tra lịch và lượt đang mở; tạo lượt theo quyền | Không tự chuyển chỉ định/khoản thu giữa hai người hoặc gộp hồ sơ đang nghi ngờ |
| Cán bộ quản trị hồ sơ người bệnh | Điều tra nghi trùng; xác minh; trình/phê duyệt gộp theo phân quyền | Không tự hủy khoản thu hoặc thay nội dung kết quả đã ký |
| Thu ngân/cán bộ bảo hiểm | Đối chiếu nghĩa vụ và chứng từ của đúng người, đúng dịch vụ | Không dùng việc thu tiền hoặc bảo hiểm từ chối để thay đổi danh tính |
| Bộ phận chuyên môn được ủy quyền | Xử lý yêu cầu điều chỉnh kết quả qua quy trình riêng | Không điều chỉnh kết quả chỉ vì màn hình tra cứu chọn sang một hồ sơ khác |

Quyền cần kết hợp vai trò, cơ sở, mục đích công việc và hành động. Quyền tra cứu không tự bao gồm quyền sửa, in, xuất hoặc chia sẻ dữ liệu.

### 3.2. Các bước xử lý thông thường

**Bước 1. Xác định người cần tra cứu và mục đích.** Người gọi điện có thể đặt cho người thân. Nhân viên cần ghi nhận ai là người bệnh, ai là người cung cấp thông tin, không lấy hồ sơ người gọi để lập lịch cho trẻ. Tại quầy, đề nghị người bệnh/người đại diện cung cấp thông tin theo cách không đọc to danh sách các ứng viên cho người xung quanh nghe.

**Bước 2. Tìm theo dữ liệu đáng tin đang có.** Nếu có mã hồ sơ hoặc mã đặt lịch, tìm trong đúng miền cấp mã rồi đối chiếu lại danh tính. Mã lịch chỉ giúp truy ra người đã gắn trên lịch, không xác minh người đang trình mã chính là người đó.

**Bước 3. Nếu chưa có mã, tìm theo tổ hợp.** Có thể bắt đầu bằng tên và ngày sinh; dùng liên hệ làm nhánh bổ sung. Bộ lọc quá chặt có thể loại mất hồ sơ do một trường cũ/sai. Khi chưa thấy, nới từng tiêu chí có kiểm soát và cho biết tiêu chí nào đang được áp dụng. Không âm thầm đổi toàn bộ phép tìm từ “và” sang “hoặc” khiến người dùng hiểu nhầm kết quả.

**Bước 4. Xem và phân biệt ứng viên.** Danh sách hiển thị đủ thông tin định danh tối thiểu, cảnh báo tên giống nhau và trạng thái mã. Không có thao tác tự chọn dòng đầu. Kết quả gần đúng hoặc điểm xếp hạng cao chỉ là gợi ý để xác minh, không phải quyết định đồng nhất hai hồ sơ.

**Bước 5. Xác nhận trước khi gắn lịch/lượt.** Nhân viên đối chiếu các thuộc tính được yêu cầu, giải quyết mâu thuẫn và xác nhận mã hồ sơ đích. Nên yêu cầu cung cấp thông tin thay vì chỉ hỏi dẫn dắt “Có phải anh/chị sinh ngày X không?”. Khi chuyển màn hình, phần thông tin định danh người đang được chọn phải còn rõ ràng.

**Bước 6. Kiểm tra hoạt động hiện có.** Với đặt lịch, kiểm tra trùng theo mã người bệnh chuẩn, khung giờ, loại dịch vụ và chính sách xung đột. Với tiếp nhận, tìm lịch phù hợp, xác định đã tiếp nhận chưa và kiểm tra lượt đang mở thuộc đúng cơ sở/ngữ cảnh. Có nhiều lịch trong ngày không có nghĩa được gộp chúng thành một lượt.

**Bước 7. Lưu thao tác có tái kiểm tra.** Trước khi tạo hồ sơ, lịch hoặc lượt, hệ thống kiểm tra lại dữ liệu hiện hành. Nếu vừa có gộp mã, thay đổi lịch hoặc hồ sơ được tạo bởi quầy khác, phải đưa ra trạng thái mới để xử lý; không tiếp tục với lựa chọn cũ một cách âm thầm.

### 3.3. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Nhận yêu cầu đặt lịch hoặc tiếp nhận"] --> B["Kiểm tra quyền và phạm vi"]
    B --> C["Tra cứu theo mã hoặc tổ hợp thông tin"]
    C --> D{"Tra cứu hoàn tất đáng tin cậy?"}
    D -->|Không| E["Xử lý lỗi hoặc luồng dự phòng; không kết luận chưa có hồ sơ"]
    D -->|Có| F{"Kết quả trong phạm vi hợp lệ"}
    F -->|Có ứng viên| G["Đối chiếu danh tính và trạng thái mã"]
    G --> H{"Đủ xác minh và không còn mâu thuẫn?"}
    H -->|Chưa| I["Bổ sung thông tin hoặc chuyển xác minh"]
    H -->|Rồi| J["Chọn mã chuẩn; kiểm tra lịch và lượt hiện có"]
    F -->|Không có| K["Kiểm tra biến thể và thông tin lịch sử được phép"]
    K --> L{"Đủ điều kiện tạo mới?"}
    L -->|Chưa| I
    L -->|Rồi| M["Kiểm tra trùng lần cuối trước lưu"]
    M --> N["Tạo hồ sơ theo quyền hoặc chuyển luồng hồ sơ tạm"]
    N --> J
    J --> O["Đặt lịch hoặc tiếp nhận theo nghiệp vụ tương ứng"]
```

Luồng hồ sơ tạm là phương án có kiểm soát dành cho hoàn cảnh đã được cơ sở quy định, không phải lối tắt khi tìm kiếm chậm. Trường hợp cần tiếp nhận khẩn phải theo quy trình vận hành được phê duyệt, không để yêu cầu hoàn thiện định danh hành chính làm trì hoãn xử lý cần thiết.

## 4. Quyết định theo kết quả và xử lý ngoại lệ

### 4.1. Bảng quyết định tra cứu

| Trạng thái quan sát | Quyết định | Điều không được làm |
|---|---|---|
| Một ứng viên, dữ liệu đối chiếu nhất quán | Xác nhận theo quy trình, dùng mã chuẩn rồi kiểm tra lịch/lượt | Tự xem việc có đúng một dòng là bằng chứng đủ |
| Một ứng viên nhưng ngày sinh/giấy tờ mâu thuẫn | Giữ trạng thái chưa xác minh; tìm thêm và chuyển xử lý nếu cần | Sửa trường mâu thuẫn chỉ để đặt được lịch |
| Nhiều ứng viên cùng tên | Bổ sung thuộc tính, so sánh từng dòng, xác nhận lại hồ sơ đích | Chọn dòng đầu, hồ sơ nhiều lượt nhất hoặc hồ sơ có bảo hiểm |
| Hai mã có vẻ cùng một người | Tạo yêu cầu nghi trùng; người có quyền điều tra | Tự gộp chỉ do trùng tên, liên hệ hoặc điểm đối sánh |
| Mã đã gộp sang mã khác | Theo liên kết đến mã còn hiệu lực, thông báo và xác minh lại | Tạo lịch mới trực tiếp trên mã đã ngừng sử dụng |
| Không thấy sau tìm hợp lệ và kiểm tra cuối | Tạo mới theo quyền với thông tin đã xác minh | Khẳng định chưa từng đến khám chỉ dựa vào truy vấn |
| Lỗi kết nối/hết thời gian tra cứu | Báo không thể kết luận; dùng dự phòng được duyệt | Hiện “không có người bệnh” rồi mở tạo mới bình thường |
| Thông tin không đầy đủ | Tiếp tục xác minh hoặc dùng hồ sơ tạm có mã riêng theo chính sách | Điền bừa ngày sinh/giấy tờ hoặc dùng chung một hồ sơ “khách vãng lai” |
| Ngoài phạm vi quyền | Chuyển quy trình được phép; thông báo tối thiểu | Lộ sự tồn tại, số hồ sơ hoặc nội dung nhạy cảm qua kết quả lỗi |

### 4.2. Những ngoại lệ cần có quy tắc cụ thể

- **Cùng số liên hệ:** Người gọi đặt cho hai thành viên gia đình. Hiển thị các ứng viên được phép rồi xác định đúng người bệnh. Đổi số liên hệ không tự tạo người mới.
- **Trẻ sinh đôi:** Cùng ngày sinh, cùng người đại diện và liên hệ chưa đủ để chọn. Cần đặc điểm định danh bổ sung đã được xác minh của từng trẻ; không mượn mã của trẻ kia.
- **Đổi tên hoặc giấy tờ:** Tìm bằng thông tin lịch sử được phép. Sau khi xác minh cùng một người, cập nhật có nguồn, ngày hiệu lực và lịch sử; không lập hồ sơ mới chỉ để có tên mới.
- **Hồ sơ đã gộp:** Mã cũ còn có giá trị tra cứu như mã tham chiếu. Giữ quan hệ mã cũ → mã chuẩn để tránh làm thất lạc lịch, lượt và chứng từ; không xóa vật lý dấu vết chỉ vì đã gộp.
- **Hồ sơ bị hạn chế truy cập:** Không trả dữ liệu vượt quyền; quy trình chuyển xác minh phải không buộc nhân viên tự nâng quyền. Quyền truy cập khẩn, nếu có, phải có điều kiện, lý do và cơ chế rà soát riêng.
- **Hai quầy cùng thao tác:** Kiểm tra trùng phải chạy lại lúc ghi. Người đến sau nhận kết quả hồ sơ/lịch đã được tạo để xác minh sử dụng lại, không tạo thêm chỉ vì màn hình của họ mở sớm hơn.
- **Chọn nhầm nhưng chưa lưu:** Xóa ngữ cảnh người đã chọn, tra cứu và xác minh lại; không giữ ngầm mã người cũ trong biểu mẫu mới.
- **Chọn nhầm và đã phát sinh dữ liệu:** Dừng gắn thêm dữ liệu, chuyển quy trình xử lý sai định danh và đánh giá các đối tượng bị ảnh hưởng. Đây có thể là trộn dữ liệu giữa hai người, không phải ca gộp hai hồ sơ của cùng một người.

SAFER Patient Identification phân biệt rủi ro hồ sơ trùng, nhầm người và dữ liệu bị trộn; tài liệu cũng đề cập cảnh báo tên tương tự, quy trình hồ sơ tạm và kiểm tra danh tính tại các điểm chuyển tiếp. Công nghệ cần đi cùng quy trình và đào tạo. Đây là tham khảo về an toàn định danh, không thay thế yêu cầu triển khai hoặc pháp lý tại Việt Nam. [Nguồn: ONC, SAFER Patient Identification, bản 2016](https://healthit.gov/wp-content/uploads/2017/05/safer_patient_identification.pdf).

## 5. Đặc tả các kiểm soát đặc thù cho cơ sở y tế

### 5.1. Mã chuẩn và trạng thái gộp

Nên phân biệt tối thiểu:

- `ACTIVE`: mã hồ sơ đang được sử dụng.
- `TEMPORARY`: mã tạm duy nhất, có trạng thái xác minh và đầu mối xử lý sau.
- `MERGED`: mã không dùng để phát sinh mới, trỏ đến mã chuẩn còn hiệu lực.

“Nghi trùng” là trạng thái của yêu cầu điều tra, không đủ để biến hồ sơ thành `MERGED`. Gộp chỉ được thực hiện sau khi xác nhận hai mã thuộc cùng một người theo quy trình phê duyệt. Nếu hai người khác nhau bị ghi lẫn dữ liệu, phải tách/đính chính theo quy trình sai định danh, không xử lý bằng gộp.

Ví dụ quan hệ sau gộp đã được phê duyệt:

```text
Mã nhập: SIM-P003
Trạng thái: MERGED
Mã chuẩn: SIM-P001

Lịch mới: chỉ được gắn SIM-P001 sau khi xác nhận lại.
Tra cứu lịch cũ: vẫn truy được bằng SIM-P003 qua quan hệ tham chiếu.
Dấu vết: giữ mã gốc, người phê duyệt, thời điểm, lý do và các liên kết đã xử lý.
```

BA cần yêu cầu kiểm kê lịch hẹn, lượt khám, chỉ định, kết quả, cấp phát, hóa đơn, khoản thu và hồ sơ gửi bảo hiểm trước/sau gộp. Cách lưu vật lý có thể khác nhau, nhưng phải bảo toàn mã đối tượng gốc, nguồn và khả năng truy vết. Không biến hai lượt độc lập thành một lượt chỉ vì cùng một người; không cộng hai khoản phí giống nhau nếu thực chất là cùng một chứng từ được tham chiếu hai lần. Việc nhận diện cùng một người không tự chứng minh hai dịch vụ là một.

Nếu phát hiện lịch xung đột sau gộp, hệ thống tạo việc cần xử lý lịch; không âm thầm xóa lịch. Nếu cần hoàn tác gộp, phải có quy trình đánh giá dữ liệu đã phát sinh sau gộp, không chỉ xóa một liên kết mã.

### 5.2. Kiểm tra trùng lịch sau xác định đúng người

Phải chốt định nghĩa “trùng” trước khi thiết kế cảnh báo. Trong tình huống học tập:

- Lịch `BOOKED` hoặc `CHECKED_IN` được xét xung đột; lịch `CANCELLED` không chiếm chỗ.
- Dùng khoảng thời gian dạng `[bắt đầu, kết thúc)` và cùng múi giờ `+07:00` để so sánh.
- Hai lịch được coi chồng lấn khi `bắt_đầu_mới < kết_thúc_cũ` và `bắt_đầu_cũ < kết_thúc_mới`.
- Cùng mã người bệnh chuẩn, cùng loại khám và cùng khung đã đặt thì không được tạo bản sao; hiển thị lịch hiện có để người có quyền xử lý.
- Chồng lấn giữa các loại dịch vụ khác nhau là loại xung đột riêng, cần quy tắc được phê duyệt, không mặc định mọi dịch vụ đều cấm hoặc đều cho phép.

Đây không phải lịch hành nghề thực tế. Đơn vị triển khai phải quyết định trạng thái giữ chỗ, thời gian đệm, phạm vi liên cơ sở, quyền vượt cảnh báo và lý do. Mã yêu cầu để chống gửi lặp giúp ngăn một thao tác tạo hai lần, nhưng không thay thế kiểm tra hai nhân viên độc lập cùng đặt một lịch.

### 5.3. Đúng hồ sơ không đồng nghĩa đúng phần chi trả

Với mỗi dịch vụ, cần tách:

1. Giá trị dịch vụ sau điều chỉnh theo chính sách đã áp dụng.
2. Phần người bệnh chịu.
3. Phần bảo hiểm hoặc bên bảo lãnh dự kiến/chấp nhận chịu.
4. Số đã thu từng bên, còn phải thu và khoản cần hoàn/điều chỉnh.

Không sử dụng thẻ bảo hiểm của người có cùng liên hệ chỉ vì người cần tiếp nhận chưa tìm thấy hồ sơ. Không tự chuyển khoản tạm ứng sang người khác bằng cách đổi mã người bệnh trên màn hình. Quyền lợi cần được xác minh cho đúng người, đúng thời điểm và đúng dịch vụ; số dự kiến bảo hiểm chịu chưa phải khoản đã nhận từ bảo hiểm.

Hủy lịch chỉ thay đổi lịch. Hủy dịch vụ đã thu tiền cần phê duyệt nghiệp vụ và xử lý nghĩa vụ/chứng từ, không được xóa khoản thu. Điều chỉnh kết quả đã trả cần quy trình phiên bản và thông báo riêng, không được ghi đè bản cũ. Hai giới hạn này phải được giữ ngay cả khi vừa xử lý hồ sơ trùng.

### 5.4. Thông tin tối thiểu trên màn hình và nhật ký

**Danh sách ứng viên:** mã hồ sơ, họ tên, ngày sinh/mức độ đầy đủ, thuộc tính phân biệt được phép, trạng thái mã và cảnh báo cần thiết. Không đưa chẩn đoán, nội dung kết quả hoặc toàn bộ công nợ vào danh sách tra cứu định danh.

**Xác nhận chọn:** mã chuẩn, các thuộc tính đã đối chiếu, mục đích đặt lịch/tiếp nhận và thao tác tiếp theo. Tách nút “xem ứng viên” khỏi “xác nhận sử dụng”. Khi mã đích thay đổi do gộp, yêu cầu xác nhận lại, không đổi ngầm dưới một biểu mẫu đang mở.

**Nhật ký:** người thực hiện, vai trò/phạm vi, thời điểm, loại tiêu chí tìm, hồ sơ được mở/chọn, kết quả quyết định, lý do ngoại lệ, mã lịch/lượt được tạo và mã liên kết yêu cầu. Cần quy định riêng việc lưu giá trị truy vấn nhạy cảm, thời hạn giữ, che/mã hóa và quyền đọc nhật ký. Không ghi toàn bộ giấy tờ hoặc thông tin khám vào log kỹ thuật chỉ để thuận tiện kiểm thử.

**Kênh tự đặt lịch:** không mở danh bạ người bệnh cho người ngoài dò theo tên hoặc liên hệ. Người dùng chỉ xem hồ sơ của mình/người được ủy quyền sau kiểm tra phù hợp; thông báo chưa xác minh phải tránh tiết lộ hồ sơ người khác. Khả năng một tài khoản đặt cho người thân phải có quan hệ ủy quyền rõ, không suy ra từ việc cùng số điện thoại.

## Sản phẩm mẫu: từ tìm ứng viên đến đặt lịch và tiếp nhận đúng người

### Bối cảnh và đầu vào

Tại cơ sở giả lập A, nhân viên đặt lịch có quyền tra cứu định danh và lịch trong A, không có quyền xem kết quả hay gộp hồ sơ. Có hai người **khác nhau** cùng tên và cùng liên hệ: SIM-P001 sinh ngày 1985-04-12, giấy tờ SIM-DOC-A; SIM-P002 sinh ngày 1990-09-21, giấy tờ SIM-DOC-B. Cả hai mã đang `ACTIVE`. Người yêu cầu đặt cho SIM-P002; họ tên, ngày sinh và giấy tờ của người này đã được đối chiếu theo chính sách giả lập sau bước tìm ứng viên.

Đây là ảnh chụp độc lập với các ca thực hành. Yêu cầu là lịch loại SIM-KHAM-A tại A, ngày 2030-06-13 từ 10:00 đến 10:20 +07:00; hiện không có lịch xung đột cho SIM-P002. Hệ thống đặt mã lịch mới là SIM-AP202. Khi người bệnh đến, nhân viên tiếp nhận có quyền tại A, xác minh lại cùng người và lập lượt SIM-E202. Chưa có chỉ định, kết quả, khoản thu hay xác nhận quyền lợi nào trong kịch bản này.

### Đầu ra hoàn chỉnh: quyết định, liên kết và tiêu chí chấp nhận

| Bước | Given – điều kiện đã biết | When – thao tác | Then – kết quả bắt buộc |
|---|---|---|---|
| 1. Tìm | Quyền tra cứu định danh tại A hợp lệ; liên hệ dùng chung | Tìm theo SIM-TEL-HO-A | Trả SIM-P001 và SIM-P002 trong phạm vi được cấp; không tự chọn, không trả kết quả chuyên môn |
| 2. Xác nhận | Hai ứng viên; dữ kiện của người cần đặt đã được đối chiếu | Xác nhận tên, ngày sinh 1990-09-21 và SIM-DOC-B | Chọn SIM-P002; ghi người xác nhận và loại bằng chứng, không sao chép toàn bộ giấy tờ vào log |
| 3. Kiểm tra trước ghi | SIM-P002 vẫn ACTIVE và đã xác nhận; chưa có lịch xung đột | Gửi yêu cầu đặt khung đã nêu | Kiểm tra quyền, trạng thái mã và lịch hiện hành tại lúc ghi; tạo đúng một SIM-AP202 BOOKED, gắn SIM-P002 |
| 4. Mất phản hồi | SIM-AP202 đã lưu; giao diện chưa nhận được phản hồi | Gửi lại cùng yêu cầu với cùng mã chống gửi lặp | Trả lại kết quả đặt SIM-AP202 theo quyền; không thêm lịch, không chuyển sang SIM-P001 |
| 5. Đến quầy | SIM-AP202 BOOKED; người đến đã xác minh lại là SIM-P002; chưa có lượt cho lần tiếp nhận này | Tiếp nhận lịch theo quyền | Tạo SIM-E202 gắn SIM-P002 và SIM-AP202; lịch chuyển CHECKED_IN theo quy trình giả lập |
| 6. Gửi lại tiếp nhận | SIM-E202 đã tạo cho SIM-AP202 | Quầy gửi lại thao tác cho cùng lần tiếp nhận | Trả trạng thái đã tiếp nhận và SIM-E202 theo quyền; không tạo lượt thứ hai |
| 7. Biên mâu thuẫn | Thay dữ kiện bước 2 bằng giấy tờ SIM-DOC-A nhưng vẫn khai ngày sinh của SIM-P002 | Nhân viên muốn xác nhận SIM-P002 | Dừng ở chưa xác minh, bổ sung bằng chứng/chuyển xác minh; không tạo SIM-AP202 hoặc SIM-E202 trong nhánh này |

**Bản ghi kết thúc của nhánh thành công:** SIM-P002 vẫn là mã người bệnh đang sử dụng; SIM-AP202 thuộc SIM-P002, cơ sở A, loại SIM-KHAM-A, đúng khung giờ và trạng thái CHECKED_IN; SIM-E202 thuộc SIM-P002, tham chiếu SIM-AP202, trạng thái lượt theo cấu hình tiếp nhận của A. SIM-P001 không thay đổi. Không phát sinh chỉ định, kết quả, khoản thu hoặc kết luận bảo hiểm do tra cứu thành công.

**Dấu vết tối thiểu:** mã yêu cầu đặt và mã yêu cầu tiếp nhận riêng; người/vai trò/cơ sở thực hiện; thời điểm; mã đã chọn và mã chuẩn; loại thuộc tính đã đối chiếu; kết quả kiểm tra; SIM-AP202, SIM-E202; liên kết lần gửi lại với kết quả gốc. Nhật ký chỉ chứa dữ liệu cần thiết và chịu quyền đọc/lưu giữ riêng.

### Vì sao chọn thiết kế này?

1. **Tách ứng viên khỏi xác nhận:** hai người dùng chung liên hệ nhưng có bằng chứng khác nhau; chọn tự động theo số liên hệ sẽ gắn sai người ngay đầu chuỗi.
2. **Đối chiếu lại khi ghi và khi đến:** màn hình có thể đã cũ, còn mã lịch không chứng minh người trình mã là đúng người bệnh. Xác nhận lại tránh dùng dữ kiện cũ để phát sinh mới.
3. **Chống gửi lặp theo từng hoạt động:** đặt lịch và tiếp nhận có kết quả riêng; trả lại lịch cũ không đồng nghĩa đã tạo lượt. Hai quầy với hai mã yêu cầu khác nhau vẫn phải chịu kiểm tra xung đột dùng chung tại lúc ghi.
4. **Giữ phạm vi từng đối tượng:** tạo lịch/lượt không tự tạo nghĩa vụ bảo hiểm, kết quả hoặc quyền đọc vượt vai trò. Nhánh mâu thuẫn dừng trước phát sinh mới thay vì sửa hồ sơ cho khớp.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Dùng số liên hệ chung để tự chọn SIM-P001 | Nhầm liên hệ với định danh duy nhất; lịch của SIM-P002 có thể bị gắn sang người khác | Sai: chọn dòng đầu theo liên hệ → Đúng: đưa ứng viên, đối chiếu thuộc tính của chính người cần đặt, xác nhận mã đích |
| Hết thời gian tra cứu nhưng hiện “không tìm thấy” và cho tạo mới | Đồng nhất lỗi nguồn với kết quả rỗng; tăng hồ sơ trùng trong lúc nguồn chưa trả dữ liệu | Phân biệt trạng thái truy vấn thành công/rỗng/lỗi; thử lại hoặc chuyển dự phòng có kiểm soát, ghi việc đối soát sau |
| Sửa tên/ngày sinh trên hồ sơ ứng viên để vượt mâu thuẫn | Gắn quyết định định danh với chỉnh sửa dữ liệu; có thể trộn hai người | Giữ chưa xác minh, lưu loại mâu thuẫn, chuyển người có quyền; chỉ sửa theo quy trình sau xác minh |
| Gộp SIM-P001/SIM-P003 rồi xóa SIM-E003 cho “sạch” | Nhầm gộp mã người với gộp các lượt; mất chỉ định, kết quả hoặc chứng từ gốc | Chỉ gộp khi được phê duyệt, kiểm kê liên kết trước/sau; giữ hai lượt và mã đối tượng, lưu quan hệ mã cũ → mã chuẩn |
| Kiểm tra trùng bằng mã nhập hoặc chỉ ở lúc mở màn hình | Bỏ qua mã đã gộp và thao tác đồng thời; cùng người vẫn có lịch bản sao | Phân giải mã chuẩn, xác nhận lại khi đổi mã, kiểm tra tại lúc ghi; thử cả gửi lặp và hai quầy với yêu cầu độc lập |
| Hủy lịch để xóa luôn dịch vụ đã thu tiền | Nhầm lịch với nghĩa vụ dịch vụ; mất dấu khoản phải hoàn và đối chiếu bảo hiểm | Hủy dịch vụ theo quyền, điều chỉnh nghĩa vụ từng bên, giữ thu gốc và tạo giao dịch hoàn riêng; phần bảo hiểm dự kiến không phải tiền đã nhận |
| Đổi tên người trên màn hình rồi ghi đè kết quả đã trả | Nhầm sửa định danh với sửa bản đã phát hành; người nhận cũ không biết bản nào hiện hành | Dùng luồng đính chính có v1/v2, phê duyệt và theo dõi phát lại; nếu sai người đích, chuyển sự cố định danh chứ không sửa ngầm |

## 6. Bộ dữ liệu giả lập để thực hành tra cứu

### 6.1. Danh mục hồ sơ tại thời điểm ban đầu

Không gửi bất kỳ tên, ngày sinh hoặc mã nào dưới đây ra công cụ tìm kiếm công khai. Chỉ dùng trong môi trường học tập tách biệt với vận hành thật.

| Mã hồ sơ | Tên giả lập | Ngày sinh lưu | Mã liên hệ giả lập | Mã giấy tờ giả lập | Trạng thái ban đầu |
|---|---|---|---|---|---|
| SIM-P001 | Người mô phỏng An | 1985-04-12 | SIM-TEL-HO-A | SIM-DOC-A | ACTIVE |
| SIM-P002 | Người mô phỏng An | 1990-09-21 | SIM-TEL-HO-A | SIM-DOC-B | ACTIVE |
| SIM-P003 | Nguoi mo phong An | 1985-04-12 | SIM-TEL-CU-A | SIM-DOC-A | ACTIVE; có yêu cầu nghi trùng với SIM-P001 |
| SIM-P004 | Trẻ mô phỏng Một | 2021-06-18 | SIM-TEL-HO-B | Chưa có | ACTIVE; đại diện SIM-G-B |
| SIM-P005 | Trẻ mô phỏng Hai | 2021-06-18 | SIM-TEL-HO-B | Chưa có | ACTIVE; đại diện SIM-G-B |
| SIM-T001 | Chưa xác minh SIM 01 | Chưa rõ | Chưa rõ | Chưa có | TEMPORARY |

Dữ kiện xác minh bổ sung của bộ đề:

- SIM-P001 và SIM-P002 là **hai người khác nhau**, dùng liên hệ chung của hộ gia đình giả lập.
- SIM-P003 chỉ là ứng viên nghi trùng ở bảng ban đầu. Việc trùng mã giấy tờ là dấu hiệu cần điều tra; nó chưa tự cho nhân viên đặt lịch quyền gộp.
- SIM-P004 và SIM-P005 là **hai trẻ khác nhau**. Bộ phận xác minh trong tình huống có hai hồ sơ định danh giả lập riêng của từng trẻ; nhân viên đặt lịch chưa có bằng chứng đó khi chỉ nhận tên người đại diện.
- SIM-T001 là một người tạm chưa đủ thông tin; không phải hồ sơ dùng chung cho mọi trường hợp chưa định danh.

## Bài thực hành

Năm bài độc lập được xếp từ phân biệt ứng viên đến kiểm soát liên thông. Bài 1 có sáu yêu cầu nhỏ trên cùng danh mục ban đầu; các bài 2–5 tương ứng ca A–D là các ảnh chụp nghiệp vụ **độc lập**, không cộng dồn trạng thái hoặc số tiền giữa chúng. Chỉ dùng dữ liệu giả lập và không đưa quyết định chuyên môn y khoa.

### Bài 1. Sáu quyết định tra cứu cơ bản và ngoại lệ

**Đầu vào:** Dùng danh mục ban đầu tại mục 6, không áp dụng trạng thái gộp hay giao dịch của các bài khác. **Đầu ra:** Với từng yêu cầu 1–6, nêu: ứng viên cần xem, dữ liệu cần hỏi thêm, quyết định tiếp tục/dừng/chuyển xử lý và đối tượng được phép phát sinh tiếp theo.

1. Người gọi chỉ cung cấp `SIM-TEL-HO-A`, muốn đặt cho “An”.
2. Người đến cung cấp tên “Người mô phỏng An”, ngày sinh `1990-09-21` và mã giấy tờ giả lập `SIM-DOC-B` đã được đối chiếu theo quy trình.
3. Nhân viên nhập tên không dấu và ngày sinh `1985-04-12`, thấy SIM-P001 cùng SIM-P003.
4. Người đại diện SIM-G-B muốn tiếp nhận một trẻ, chỉ cung cấp ngày sinh `2021-06-18` và liên hệ `SIM-TEL-HO-B`.
5. Tra cứu hết thời gian chờ, màn hình không nhận được danh sách; nhân viên muốn bấm “Tạo mới”.
6. Một nhân viên chỉ có quyền tại cơ sở A muốn biết người bệnh có lịch sử khám tại cơ sở B hay không.

### Bài 2 — Ca A. Đặt trùng lịch qua mã hồ sơ cũ

**Dữ kiện riêng của ca A:** Yêu cầu gộp đã được phê duyệt trước ca này; SIM-P003 có trạng thái `MERGED → SIM-P001`. Có lịch `SIM-AP001`, người bệnh chuẩn SIM-P001, loại `SIM-KHAM-A`, ngày giả lập `2030-06-12`, từ `09:00` đến `09:20 +07:00`, trạng thái `BOOKED`. Nhân viên nhận mã cũ SIM-P003 và muốn đặt đúng loại khám, đúng khoảng đó. Không có ngoại lệ cho tạo bản sao.

**Yêu cầu:** Chỉ ra mã dùng để kiểm tra trùng, thông báo cần có và dữ liệu phải không bị tạo thêm. Xem thêm trường hợp nhân viên nhấn gửi hai lần hoặc hai quầy cùng tạo lịch khi khung đó chưa có ai đặt.

### Bài 3 — Ca B. Nghi trùng hồ sơ có dữ liệu ở hai mã

**Dữ kiện riêng của ca B:** Trở lại trạng thái ban đầu, SIM-P003 vẫn `ACTIVE`, chưa gộp. SIM-P001 có lượt `SIM-E001`; SIM-P003 có lượt `SIM-E003`. Mỗi lượt có chỉ định, chứng từ và mã đối tượng riêng. Bộ phận quản trị hồ sơ đã thu thập bằng chứng giả lập và xác nhận hai mã thuộc cùng một người; nhân viên đặt lịch chưa có quyền phê duyệt gộp. Không có yêu cầu hủy dịch vụ hoặc điều chỉnh tiền trong ca này.

**Yêu cầu:** Xác định người xử lý tiếp, điều kiện trước khi gộp và những bất biến phải giữ khi chọn SIM-P001 làm mã chuẩn. Giải thích vì sao không được gộp hai lượt khám thành một lượt hoặc xóa SIM-E003.

### Bài 4 — Ca C. Hủy dịch vụ đã có phần người bệnh thanh toán

**Dữ kiện riêng của ca C:** Danh tính SIM-P001 đã xác minh. Chỉ định `SIM-O101` thuộc lượt `SIM-E101`, chưa thực hiện, chưa có kết quả. Giá dịch vụ sau điều chỉnh là `240.000 đồng`, gồm người bệnh chịu `96.000 đồng` và bảo hiểm **dự kiến** chịu `144.000 đồng`. Thu ngân đã thu đủ `96.000 đồng` từ người bệnh; bảo hiểm chưa thanh toán khoản nào. Trong chính sách giả lập của ca, hủy được phê duyệt sẽ hủy toàn bộ nghĩa vụ phí dịch vụ, không có phí hủy, người bệnh được hoàn khoản đã nộp. Hoàn tiền là giao dịch riêng, chưa thực hiện tại lúc yêu cầu hủy.

**Yêu cầu:** Tách yêu cầu hủy, phê duyệt hủy, điều chỉnh nghĩa vụ và hoàn tiền. Nêu số tiền cần hoàn cho từng bên sau phê duyệt, trạng thái tiền trước khi hoàn và lý do không thể giải quyết bằng cách xóa lịch hẹn.

### Bài 5 — Ca D. Điều chỉnh kết quả đã trả nhưng phải còn lưu vết

**Dữ kiện riêng của ca D:** Danh tính SIM-P001 đã xác minh. Kết quả `SIM-K201` thuộc chỉ định `SIM-O201`, lượt `SIM-E201`, có phiên bản v1 đã ký và đã trả. Phát hiện lỗi mô tả hành chính trong phần thông tin hiển thị, không thay đổi người bệnh đích, không đặt vấn đề giá trị chuyên môn. Quy trình giả lập yêu cầu người có thẩm quyền phê duyệt và phát hành v2 để đính chính; không cho nhân viên đặt lịch sửa kết quả. Ca này không có thay đổi phí.

**Yêu cầu:** Thiết kế bảng chuyển trạng thái v1/v2 và danh sách trường nhật ký tối thiểu; nêu các liên kết phải giữ và cách kiểm soát việc đã trả bản cũ. Viết ba tiêu chí chấp nhận cho quyền sửa, lưu vết và sai người đích. Nếu phát hiện kết quả thực chất thuộc người khác, giải thích vì sao đó không còn là ca đính chính hành chính này.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–5</summary>

### Bài 1. Đối chiếu sáu quyết định tra cứu

1. SIM-TEL-HO-A dẫn tới ít nhất SIM-P001 và SIM-P002; không chọn chỉ theo liên hệ. Cần xác định đúng người và bổ sung thuộc tính như ngày sinh, mã hồ sơ hoặc giấy tờ theo quy trình. Chưa tạo lịch/lượt khi chưa xác nhận.
2. SIM-P002 là ứng viên phù hợp với dữ kiện đã đối chiếu. Sau xác nhận danh tính, kiểm tra lịch/lượt của chính SIM-P002; có thể tạo lịch hoặc lượt đúng mục đích và quyền sau kiểm tra, không tạo hồ sơ người bệnh mới. Không dùng lịch hoặc bảo hiểm của SIM-P001 vì hai mã là hai người khác nhau.
3. Hai mã có khả năng cùng một người nhưng chưa được gộp. Chuyển yêu cầu xác minh trùng, tránh phát sinh lịch trùng trên hai mã. Nếu cần tiếp tục phục vụ trong lúc chờ, phải có chính sách lựa chọn hồ sơ và theo dõi ngoại lệ đã được phê duyệt, không tự quyết định gộp.
4. Ngày sinh và liên hệ người đại diện chưa phân biệt được hai trẻ. Yêu cầu xác minh riêng từng trẻ; không tạo người bệnh thứ ba hoặc dùng hồ sơ trẻ còn lại.
5. Đây là lỗi truy vấn, không phải kết quả không khớp. Không mở đường tạo mới thông thường; thử lại hoặc dùng dự phòng có kiểm soát, ghi nhận chưa đối soát để xử lý sau.
6. Chỉ đọc trong quyền được cấp. Không tiết lộ lịch sử cơ sở B qua số dòng, thông báo hoặc tài liệu xuất; chuyển người có quyền nếu có nhu cầu nghiệp vụ hợp lệ. Kết quả trống trong A không được khẳng định là không có hồ sơ toàn hệ thống.

### Bài 2–5. Đối chiếu bốn ca liên thông

| Ca | Kết quả cần chứng minh | Dữ liệu không được làm mất hoặc sửa ngoài quyền |
|---|---|---|
| Bài 2 — Ca A | Mã cũ được phân giải về SIM-P001, xác minh lại, phát hiện SIM-AP001 và không tạo lịch bản sao | Lịch hiện có và liên kết mã cũ → mã chuẩn |
| Bài 3 — Ca B | Cán bộ có quyền phê duyệt; quan hệ gộp được ghi nhận; tìm bằng hai mã đều dẫn tới đúng người | SIM-E001, SIM-E003 và các mã chỉ định/kết quả/chứng từ gốc; lịch sử quyết định |
| Bài 4 — Ca C | Sau phê duyệt: nghĩa vụ người bệnh 0, bảo hiểm 0; người bệnh có khoản phải hoàn 96.000 đồng, bảo hiểm không có khoản hoàn vì chưa trả | Khoản thu gốc 96.000 đồng, bản điều chỉnh, liên kết hủy và giao dịch hoàn khi thực hiện |
| Bài 5 — Ca D | V2 có phê duyệt/lý do và liên kết với v1; bản hiện hành được xác định rõ; xử lý người nhận cũ theo quyền | V1 đã phát hành, người ký, thời điểm, quan hệ chỉ định/lượt/người bệnh và lịch sử trả kết quả |

**Bài 2 — Ca A:** Thông báo tối thiểu theo quyền: “SIM-P003 đã được thay thế bởi SIM-P001. Hãy xác nhận lại thông tin; đã có SIM-AP001 đúng loại và khung giờ yêu cầu, không tạo thêm lịch.” Không tạo hồ sơ, lịch hay lượt mới chỉ vì nhận mã cũ; đây vẫn là yêu cầu đặt lịch, chưa phải tiếp nhận. Kiểm thử đồng thời khi chưa có lịch phải dẫn đến tối đa một lịch hợp lệ theo quy tắc cấm bản sao; yêu cầu còn lại nhận kết quả xung đột hoặc dùng lại kết quả đã tạo sau xác minh. Cơ chế chống gửi lặp cần xử lý cả tình huống lưu thành công nhưng giao diện chưa nhận phản hồi.

**Bài 3 — Ca B:** Việc xác nhận cùng một người không cho phép nhân viên đặt lịch thực hiện gộp; chuyển cán bộ quản trị hồ sơ và người được phân quyền phê duyệt. Điều kiện trước gộp gồm bằng chứng xác minh cùng người, quyết định chọn SIM-P001 làm mã chuẩn, kiểm kê đủ đối tượng liên quan và phương án xử lý xung đột/hoàn tác. Sau phê duyệt, SIM-P003 chuyển MERGED trỏ SIM-P001; giữ SIM-E001 và SIM-E003 vì đây là hai lượt độc lập, không phải hai bản sao đã được xác nhận. Đối chiếu danh mục trước/sau, không nhân đôi khoản thu khi lịch sử hai mã cùng được hiển thị. Nếu có phát sinh mới trong lúc điều tra, phải tái kiểm kê trước khi chốt gộp.

**Bài 4 — Ca C:** Trình tự là ghi yêu cầu hủy → người có quyền phê duyệt sau kiểm tra dịch vụ chưa thực hiện → ghi điều chỉnh nghĩa vụ người bệnh/bảo hiểm về 0 theo chính sách ca → lập giao dịch hoàn người bệnh 96.000 đồng và xác nhận kết quả. Hủy lịch không thay thế các bước này vì chỉ định, khoản thu và chứng từ là những đối tượng riêng. `96.000 + 144.000 = 240.000 đồng` là phân bổ nghĩa vụ ban đầu, không phải tổng tiền đã thu. Trước giao dịch hoàn, cơ sở vẫn đang giữ `96.000 đồng` và có khoản phải hoàn tương ứng. Sau khi hoàn đủ và xác nhận thành công, số tiền thực giữ ròng cho dịch vụ này là 0. Không ghi bảo hiểm đã hoàn `144.000 đồng`; đây chỉ là hủy phần dự kiến bảo hiểm chịu. Yêu cầu hủy chưa được duyệt thì chưa được coi là nghĩa vụ đã về 0.

**Bài 5 — Ca D:** V1 cần được đánh dấu đã bị thay thế/đính chính nhưng vẫn truy xuất theo quyền. Lưu ai yêu cầu, ai phê duyệt, lý do, thời điểm và nội dung thay đổi; biết những kênh/người nhận nào đã nhận v1 để thông báo hoặc phát lại theo quy trình được phép. Nếu sai người bệnh đích, phải chuyển luồng sự cố định danh và rà soát liên kết, không dùng v2 để âm thầm chuyển kết quả sang người khác.

Bảng trạng thái mẫu của Bài 5:

| Mốc | V1 | V2 | Dữ liệu liên quan |
|---|---|---|---|
| Nhận yêu cầu | Đã ký, đã trả, vẫn là bản hiện hành | Chưa phát hành hoặc bản nháp, chưa được dùng thay v1 | Giữ SIM-K201 → SIM-O201 → SIM-E201 → SIM-P001; ghi yêu cầu và lý do |
| Phê duyệt và phát hành thành công | Đã bị đính chính/thay thế, còn truy xuất theo quyền | Bản hiện hành đã được phê duyệt | Giữ liên kết v2 thay thế v1; ghi ai duyệt, ai phát hành, khi nào, trường nào thay đổi |
| Xử lý người nhận cũ | Không xóa bản đã trả khỏi lịch sử | Bản hiện hành được thông báo/phát lại theo quyền | Ghi kênh/người nhận đã nhận v1, lần gửi v2, kết quả gửi và việc còn chờ xử lý |

Nhật ký tối thiểu gồm mã yêu cầu, mã kết quả/phiên bản, người yêu cầu–duyệt–phát hành, vai trò/phạm vi, lý do, thời điểm, nội dung trước/sau được bảo vệ theo quyền, liên kết chỉ định/lượt/người bệnh và kết quả thông báo. Ba tiêu chí chấp nhận: (1) Given vai trò đặt lịch, When yêu cầu sửa bản đã ký, Then từ chối sửa và chuyển đúng đầu mối; (2) Given v1 đã trả, When v2 phát hành thành công theo phê duyệt, Then v1 còn truy vết và chỉ v2 hiện hành; (3) Given bằng chứng sai người đích, When yêu cầu đính chính, Then dừng luồng hành chính, chuyển sự cố định danh và không đổi ngầm liên kết. Các trạng thái này là nhãn nghiệp vụ giả lập, không phải mã chuẩn bắt buộc.

</details>

## 7. Các tình huống nghiệm thu tối thiểu cho màn hình tra cứu

| Mã kiểm thử | Điều kiện | Kết quả mong đợi |
|---|---|---|
| TC-01 | Tìm bằng tên không dấu tương đương tên lưu có dấu | Đưa ra ứng viên phù hợp; dữ liệu tên gốc không đổi |
| TC-02 | Hai người cùng tên và liên hệ, khác ngày sinh | Không tự chọn; yêu cầu xác nhận đủ thuộc tính |
| TC-03 | Mã hồ sơ khớp nhưng thông tin người đang trình mã mâu thuẫn | Dừng xác nhận, xử lý mâu thuẫn, không tạo lịch cho hồ sơ đó |
| TC-04 | Tìm bằng liên hệ cũ có quyền tra cứu lịch sử | Tìm được ứng viên, phân biệt liên hệ cũ với hiện hành |
| TC-05 | Hai trẻ cùng ngày sinh và người đại diện | Không gộp hoặc chọn thay chỉ bằng dữ kiện dùng chung |
| TC-06 | Dùng mã đã gộp | Dẫn tới mã chuẩn, thông báo và xác nhận lại trước phát sinh mới |
| TC-07 | Không có kết quả vì một bộ lọc sai | Có đường tìm lại có kiểm soát; không tự kết luận người mới |
| TC-08 | Lỗi nguồn tra cứu hoặc hết thời gian chờ | Thể hiện không thể kết luận, không giả làm danh sách trống |
| TC-09 | Hai quầy tạo hồ sơ đồng thời cho cùng bộ dữ kiện | Kiểm tra lại trước ghi; giữ yêu cầu chưa đủ rõ để xác minh, không tự gộp hai người có thể trùng thông tin |
| TC-10 | Hồ sơ bị gộp trong lúc màn hình đặt lịch đang mở | Phát hiện trạng thái mới khi lưu; không gắn lịch mới vào mã đã ngừng sử dụng |
| TC-11 | Nhân viên ngoài phạm vi hoặc kênh tự đặt lịch chưa xác minh | Không trả dữ liệu hoặc tín hiệu làm lộ hồ sơ ngoài quyền |
| TC-12 | Chọn người A rồi chuyển sang B, sau đó gửi biểu mẫu | Mọi liên kết dùng mã B đã xác nhận; không sót mã A trong yêu cầu |
| TC-13 | Đã tiếp nhận lịch SIM-AP001, thao tác tiếp nhận được gửi lại | Không tự tạo lượt thứ hai cho cùng sự kiện; hiển thị trạng thái đã tiếp nhận theo quyền |
| TC-14 | Có hai lượt độc lập của cùng người trong ngày | Không tự gộp; buộc xác định đúng ngữ cảnh lượt cần thao tác |

Những ca kiểm thử trên phải chạy bằng dữ liệu giả lập. Khi báo lỗi, chỉ đưa mã giả lập và bước tái hiện; không chép ảnh màn hình hồ sơ thật, thông tin giấy tờ hoặc lịch sử khám vào công cụ công khai.

## 8. Những điểm BA phải chốt trước triển khai

Không cần lặp lại phương pháp BA nền tảng; đầu ra cần là các quyết định nghiệp vụ y tế đủ rõ để vận hành và kiểm thử:

- **Phạm vi danh mục người bệnh:** dùng chung toàn cơ sở hay nhiều cơ sở; nguồn định danh nào được coi là chuẩn; tìm kiếm giới hạn theo quyền như thế nào.
- **Ngưỡng xác minh:** thuộc tính tối thiểu cho đặt lịch và tiếp nhận, cách xử lý ngày sinh thiếu, người đại diện và trường hợp vẫn còn nhiều ứng viên.
- **Chính sách tìm lại trước tạo mới:** các nhánh tìm bắt buộc, cảnh báo nghi trùng, người được phép bỏ qua cảnh báo và lý do phải ghi.
- **Nghi trùng và gộp:** ai điều tra, ai duyệt, tiêu chí chọn mã chuẩn, kiểm kê đối tượng liên quan, khả năng hoàn tác và giải quyết sai định danh.
- **Trạng thái và thời điểm:** mã nào được phát sinh lịch/lượt, lịch nào xét trùng, kiểm tra lại lúc lưu và xử lý dữ liệu thay đổi đồng thời.
- **Luồng dự phòng:** cấp mã tạm duy nhất, trách nhiệm đối soát sau, không dùng chung một hồ sơ cho nhiều người chưa xác định.
- **Quyền và bảo mật:** dữ liệu được tìm/hiển thị/xuất, cảnh báo không làm lộ hồ sơ ngoài quyền, nhật ký truy cập và chỉnh sửa có kiểm soát.
- **Biên viện phí và kết quả:** tra cứu không được tự sửa nghĩa vụ chi trả, xóa khoản thu hoặc ghi đè kết quả đã phát hành; phải chuyển đúng quy trình và người có quyền.

Có thể theo dõi tỷ lệ hồ sơ mới bị xác nhận trùng sau đó, tỷ lệ sửa chọn sai trước khi lưu, thời gian xác minh, số ca chưa giải quyết và tuổi yêu cầu nghi trùng. Cần nêu mẫu số và khoảng thời gian của từng chỉ số; không đánh đồng “ít cảnh báo” với “ít sai” hoặc dùng mục tiêu tiếp nhận nhanh để khuyến khích bỏ qua xác minh.

Một luồng tra cứu đạt yêu cầu không phải là luồng luôn tìm ra đúng một dòng. Đó là luồng biết khi nào đã đủ căn cứ để tiếp tục, khi nào phải dừng để xác minh và luôn giữ nguyên ranh giới giữa người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và nghĩa vụ viện phí.

## Câu hỏi tự kiểm tra

1. Vì sao chỉ có một dòng kết quả không chứng minh đã xác định đúng người?
2. Khác biệt giữa “không có hồ sơ trong kết quả hợp lệ” và “không thể kết luận” là gì?
3. Khi hồ sơ có trạng thái MERGED, mã cũ còn vai trò gì và trước khi lưu lịch phải kiểm tra điều gì?
4. Vì sao gộp hồ sơ không tự cho phép gộp hai lượt độc lập hoặc cộng các khoản thu hiển thị hai lần?
5. Trong ca hủy dịch vụ, vì sao 144.000 đồng bảo hiểm dự kiến chịu không phải khoản hoàn cho bảo hiểm?
6. Nếu tên hiển thị được đính chính nhưng kết quả vẫn của đúng người, việc quản lý v1/v2 khác gì với phát hiện kết quả thuộc người khác?

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Một dòng có thể do bộ lọc quá hẹp hoặc dữ liệu nhập sai; còn người trình mã có thể không phải chủ hồ sơ. Cần đối chiếu danh tính và xử lý mâu thuẫn trước khi xác nhận sử dụng.
2. Trường hợp đầu là truy vấn đã hoàn tất trong phạm vi quyền với tiêu chí rõ; vẫn phải tìm lại/kiểm tra cuối trước tạo mới. Trường hợp sau có lỗi, thiếu quyền hoặc thiếu dữ kiện nên không được diễn giải thành chưa có hồ sơ.
3. Mã cũ giúp tìm về mã chuẩn và truy dấu lịch sử. Trước ghi phải kiểm tra lại trạng thái mã, quyền và lịch/lượt hiện hành; nếu mã chuẩn đổi, cần thông báo và xác nhận lại để không phát sinh trên mã ngừng dùng.
4. Gộp xác nhận quan hệ cùng một người, không xác nhận hai sự kiện hay hai chứng từ là một. Giữ mã đối tượng, nguồn và liên kết để phân biệt hai hoạt động thật với một chứng từ được hiển thị qua hai đường tham chiếu.
5. Ca giả lập chưa nhận tiền bảo hiểm; chỉ có 96.000 đồng người bệnh đã trả. Sau phê duyệt hủy, bỏ nghĩa vụ dự kiến bảo hiểm nhưng không tạo hoàn 144.000 đồng; phải hoàn 96.000 đồng cho người bệnh bằng giao dịch riêng.
6. Đính chính hành chính đúng người giữ liên kết người bệnh–lượt–chỉ định, giữ v1 và phát hành v2 theo phê duyệt, theo dõi người đã nhận v1. Sai người đích là sự cố định danh, cần dừng phát tán và chuyển xử lý liên kết theo thẩm quyền, không dùng v2 để chuyển âm thầm sang người khác.

</details>

## Checklist nghiệm thu

- [ ] Màn hình thể hiện riêng hồ sơ định danh, lịch và lượt; chọn hồ sơ không tự tạo chỉ định, kết quả hay nghĩa vụ bảo hiểm.
- [ ] Tìm liên hệ dùng chung hoặc hai trẻ cùng ngày sinh không tự chọn/gộp; phải xác minh thuộc tính của chính từng người bệnh.
- [ ] Kết quả rỗng, lỗi nguồn, thiếu dữ kiện và thiếu quyền có trạng thái riêng; lỗi/thiếu quyền không mở tạo mới thông thường.
- [ ] Chuẩn hóa tên chỉ tác động phép tìm; tên gốc, ngày sinh thiếu và lịch sử liên hệ vẫn giữ nguồn/mức độ đầy đủ.
- [ ] Mã đã gộp dẫn đến mã chuẩn, thông báo và xác nhận lại; trước ghi kiểm tra trạng thái hiện hành, không tạo lịch trên mã ngừng dùng.
- [ ] Thử gửi lại sau mất phản hồi và hai quầy độc lập; cùng sự kiện không tạo lịch/lượt bản sao theo quy tắc giả lập đã chốt.
- [ ] Gộp hồ sơ có điều tra, phê duyệt và kiểm kê trước/sau; các mã lượt, chỉ định, kết quả, khoản thu và chứng từ vẫn truy vết được.
- [ ] Hủy dịch vụ tách phê duyệt, điều chỉnh nghĩa vụ và hoàn tiền; ca C giữ thu gốc, phải hoàn người bệnh 96.000 đồng, không hoàn bảo hiểm chưa trả tiền.
- [ ] Điều chỉnh kết quả ca D giữ v1, phát hành v2 có thẩm quyền/lý do và biết người/kênh đã nhận bản cũ; sai người đích chuyển luồng sự cố định danh.
- [ ] Tra cứu, mở chi tiết, in/xuất và đọc nhật ký được kiểm tra quyền riêng; phản hồi không tiết lộ dữ liệu ngoài cơ sở/phạm vi được cấp.
- [ ] Người chưa định danh dùng mã tạm duy nhất khi đủ điều kiện dự phòng; có người chịu trách nhiệm và công việc đối soát, không dùng hồ sơ chung.
- [ ] Toàn bộ kiểm thử và báo lỗi dùng mã giả lập; nhật ký/ảnh minh chứng không chứa giấy tờ, lịch sử khám hoặc hồ sơ thật.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tham khảo mô hình dữ liệu và an toàn định danh, không phải quy định triển khai hay quyền lợi bảo hiểm tại Việt Nam. Các trạng thái, thời gian, chính sách hủy/hoàn và phân quyền trong bài là thiết kế giả lập cần được cơ sở phê duyệt.

1. [ONC — Patient Identity and Patient Record Matching](https://healthit.gov/standards-and-technology/patient-identity-and-patient-record-matching/). Tra cứu khái niệm đối sánh và phối hợp nhiều thuộc tính nhân khẩu học, thay vì dựa duy nhất vào tên hoặc liên hệ.
2. [ONC — SAFER Self-Assessment: Patient Identification, tháng 9/2016](https://healthit.gov/wp-content/uploads/2017/05/safer_patient_identification.pdf). Tra cứu rủi ro hồ sơ trùng/trộn, quy trình mã tạm duy nhất và xác minh ở các điểm chuyển tiếp; đây là bản tham khảo năm 2016, không được coi là yêu cầu pháp lý hiện hành.
3. [HL7 — FHIR R4 v4.0.1: Patient](https://hl7.org/fhir/R4/patient.html). Tra cứu thông tin định danh, `identifier`, `active`, `link` và mục Linking Patients/Merging records; liên kết không tự quy định toàn bộ quy trình gộp hay di chuyển dữ liệu.
4. [HL7 — FHIR R4 v4.0.1: Appointment](https://hl7.org/fhir/R4/appointment.html). Tra cứu đối tượng lịch hẹn và ranh giới giữa sự kiện được đặt lịch với hoạt động thực tế; dùng để tránh coi lịch là lượt đã diễn ra.
5. [HL7 — FHIR R4 v4.0.1: Encounter](https://hl7.org/fhir/R4/encounter.html). Tra cứu đối tượng tương tác/lượt, trạng thái và quan hệ với lịch; đối chiếu khi quyết định tiếp nhận hoặc sử dụng lại lượt hiện có.
