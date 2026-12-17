# Xác nhận đúng người bệnh khi đến quầy có lịch hẹn

> **Trọng tâm bài học:** Thiết kế bước xác minh người đang có mặt, liên kết đúng hồ sơ và kiểm tra đúng lịch trước khi bàn giao mở lượt. **Nguyên tắc cốt lõi:** Mã lịch chỉ hỗ trợ tìm lịch; danh tính, hiện diện, lượt và tiền có điều kiện xác nhận riêng, không được suy ra lẫn nhau hoặc dùng để mở rộng quyền truy cập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt hồ sơ người bệnh, lịch, hiện diện, lượt, chỉ định/kết quả và chứng từ qua đầu ra của ca tiếp nhận.
2. Lập quyết định cho ba nhánh khớp duy nhất, không khớp và nghi trùng mà không chọn nhầm hoặc tiết lộ ứng viên.
3. Thiết kế điều kiện chốt có kiểm tra lại lịch và dùng lại kết quả khi quét lặp hoặc hai quầy xử lý cùng lần tiếp nhận.
4. Xác định dữ liệu tối thiểu, vai trò được xem/sửa và nội dung bàn giao mà không cấp quyền xem kết quả cho người chỉ giữ mã lịch hoặc biên nhận.
5. Viết điều kiện nghiệm thu đo được về số hiện diện/lượt, liên kết chủ thể, dấu vết và số giao dịch thu/hoàn không được phát sinh ngoài ý muốn.

## 1. Phạm vi và kết quả nghiệp vụ cần đạt

Ở quầy tiếp nhận, một người có thể đưa đúng mã lịch nhưng không phải người được đặt lịch. Ngược lại, người đã có lịch có thể quên mã, đổi số điện thoại hoặc đi cùng người hỗ trợ. Thiết kế nghiệp vụ phải nhận ra từng trường hợp mà không chọn nhầm hồ sơ, không mở lượt trùng và không tiết lộ thông tin của người khác.

Bài học tập trung vào **xác nhận người đang hiện diện có khớp với hồ sơ người bệnh và lịch được chọn hay không**. Nội dung dành cho phân tích vận hành cơ sở y tế; không hướng dẫn chẩn đoán, điều trị hay quyết định chuyên môn.

Sau bước xác nhận, quầy cần bàn giao được:

- Một kết luận định danh có căn cứ: đã xác minh, chưa đủ thông tin, có mâu thuẫn hoặc cần rà soát hồ sơ trùng.
- Đúng hồ sơ người bệnh và đúng lịch, nếu đã xác minh đủ.
- Bản ghi hiện diện, người thực hiện và thời điểm thực tế.
- Quyết định chuyển tiếp: đủ điều kiện cho bước mở lượt, chờ xử lý lịch hoặc chờ rà soát danh tính.
- Dấu vết phục vụ kiểm tra lại, không biến nhật ký thành kho sao chụp giấy tờ.

**Toàn bộ tên người, mã, ngày giờ, chứng từ và số tiền dưới đây đều được tạo riêng cho học tập.** Các trạng thái, ngưỡng kiểm tra và phân quyền là quy tắc giả lập của cơ sở SIM; không phải quy định pháp luật, quy định bảo hiểm hay quy trình bắt buộc cho mọi cơ sở.

## 2. Tách những đối tượng dễ bị nhầm

### 2.1. Sáu lớp thông tin khác nhau

| Đối tượng | Câu hỏi được trả lời | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Hồ sơ người bệnh | Đang nói về cá nhân nào trong hệ thống? | Cá nhân đó đã đến cơ sở, đã được phục vụ hoặc đã thanh toán |
| Lịch hẹn | Đã dự kiến phục vụ ai, ở đâu, vào thời điểm nào? | Người cầm mã lịch chính là người được hẹn |
| Bản ghi hiện diện | Có ai đến quầy nào, vào lúc nào, tình trạng xác minh ra sao? | Đã bắt đầu lượt khám hoặc đã sử dụng dịch vụ |
| Lượt khám/lượt phục vụ | Đơn vị vận hành nào được mở để theo dõi lần phục vụ này? | Mọi dịch vụ dự kiến đều đã được chỉ định, thực hiện hoặc trả kết quả |
| Chỉ định và kết quả | Yêu cầu dịch vụ nào thuộc người/lượt nào; kết quả nào, phiên bản nào gắn với yêu cầu đó? | Có quyền xem toàn bộ kết quả chỉ vì làm ở quầy tiếp nhận |
| Khoản phí, phân bổ và thanh toán | Khoản nào phát sinh, ai chịu, đã thu bao nhiêu, còn nợ hoặc cần hoàn bao nhiêu? | Đúng danh tính, đã đến, hoặc bên bảo hiểm chắc chắn thanh toán |

HL7 FHIR R4 mô tả Patient là dữ liệu định danh và hành chính về người nhận dịch vụ; đó là điểm tham chiếu để tách hồ sơ cá nhân khỏi những giao dịch phát sinh quanh họ. [HL7 FHIR R4: Patient](https://hl7.org/fhir/R4/patient.html).

Appointment thể hiện việc đặt một sự kiện vào ngày giờ cụ thể và có thể dẫn đến một hoặc nhiều Encounter. Vì vậy bài này không mặc định quan hệ toàn hệ thống là “một lịch luôn bằng một lượt”. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html).

Encounter có thể tồn tại ở trạng thái dự kiến trước khi thực sự diễn ra; việc đến cơ sở cũng chưa nhất thiết là bắt đầu lượt. Thời điểm mở và thay đổi trạng thái lượt cần được cơ sở định nghĩa riêng. [HL7 FHIR R4: Encounter, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html).

### 2.2. Định nghĩa dùng riêng trong bài

Để kiểm chứng rõ ràng, cơ sở SIM dùng ba quyết định tách biệt:

1. **Ghi nhận có người đến quầy:** có thể tạo mã tiếp nhận tạm thời, chưa gắn vào hồ sơ xác định.
2. **Xác minh danh tính và đối chiếu lịch:** chỉ liên kết bản ghi hiện diện với hồ sơ/lịch sau khi đạt điều kiện.
3. **Mở hoặc dùng lại lượt:** là bước sau, có người chịu trách nhiệm và điều kiện riêng.

Một bản ghi hiện diện chờ xác minh không được xuất hiện trên hồ sơ của một người được đoán là “có vẻ giống”. Hệ thống có thể giữ mã tiếp nhận chưa định danh để tổ chức công việc, nhưng phải phân biệt mã đó với mã người bệnh.

## 3. Mã lịch giúp tìm lịch, không tự chứng minh danh tính

### 3.1. Phân loại đầu vào

| Đầu vào tại quầy | Giá trị sử dụng | Giới hạn cần ghi trong yêu cầu |
|---|---|---|
| Mã lịch hoặc QR chứa mã tham chiếu | Khoanh vùng bản ghi lịch cần đối chiếu | Có thể bị chuyển tiếp, chụp lại hoặc dùng nhầm |
| Họ tên và ngày sinh do người đến tự cung cấp | Đối chiếu các thuộc tính định danh | Có thể trùng giữa nhiều người hoặc sai trong hồ sơ cũ |
| Tài liệu định danh thuộc loại được cơ sở chấp nhận | Căn cứ kiểm tra theo chính sách cơ sở | Không tự cho phép quầy lưu bản chụp hoặc sửa hồ sơ gốc |
| Thẻ người bệnh/mã hồ sơ | Tìm hồ sơ trong đúng cơ sở hoặc miền cấp mã | Mã hồ sơ bị cầm nhầm vẫn có thể dẫn tới sai người |
| Số điện thoại | Hỗ trợ liên hệ và tìm kiếm có giới hạn | Có thể dùng chung, thay đổi, nhập nhầm hoặc thuộc người đặt hộ |
| OTP | Xác nhận quyền kiểm soát một kênh tại thời điểm kiểm tra | Không tự chứng minh người giữ điện thoại chính là người bệnh |
| Biên nhận thanh toán | Tìm giao dịch cần đối chiếu | Người trả tiền có thể khác người nhận dịch vụ |
| Số thứ tự chờ, tên phòng, giờ đến | Tổ chức hàng chờ | Không dùng thay các thuộc tính định danh |

Cần phân biệt **thuộc tính để đối chiếu** với **nguồn/bằng chứng dùng để kiểm tra thuộc tính**. Họ tên trên màn hình và họ tên được đọc lại từ chính màn hình đó không tạo ra hai căn cứ độc lập. Hai lần quét cùng một QR cũng không nâng mức tin cậy của danh tính.

### 3.2. Quy tắc giả lập SIM-ID-01

WHO khuyến nghị sử dụng ít nhất hai yếu tố định danh, ví dụ họ tên và ngày sinh, đồng thời có quy trình cho người thiếu giấy tờ hoặc trùng tên. Số phòng không được dùng thay yếu tố định danh. Tài liệu cũng nhấn mạnh sự tham gia của người bệnh và tôn trọng riêng tư. [WHO: Patient Identification, Patient Safety Solutions, 2007](https://www.who.int/docs/default-source/patient-safety/patient-safety-solutions/ps-solution2-patient-identification.pdf).

Từ nguyên tắc tham khảo đó, bài học đặt ra **chính sách học tập SIM-ID-01**, với các điều kiện cụ thể sau:

- Người bệnh tự nêu họ tên và ngày sinh, thay vì chỉ trả lời “đúng” sau một câu hỏi gợi ý.
- Nhân viên kiểm tra hai thuộc tính này với hồ sơ đã chọn và nguồn định danh được chính sách SIM chấp nhận. Trong ca chính, nguồn đó là **thẻ định danh huấn luyện SIM**, không phải giấy tờ thật.
- Người đang hiện diện phải được đối chiếu theo phương thức xác minh của cơ sở. Việc chỉ có ảnh chụp màn hình lịch hoặc hai trường thông tin trùng nhau không đủ để bỏ qua kiểm tra này.
- Chỉ xác minh thành công khi không có mâu thuẫn chưa giải quyết và không còn nhiều hồ sơ ứng viên chưa phân biệt được.
- Nếu thiếu bằng chứng hoặc có nhiều ứng viên, chuyển hàng chờ rà soát riêng. Không đoán theo tuổi ước lượng, khuôn mặt quen, số điện thoại chung hay thứ tự bản ghi.
- Mã lịch tiếp tục được kiểm tra về chủ thể, cơ sở, ngày giờ và trạng thái; việc xác minh người bệnh thành công không làm mọi lịch mang đến trở thành hợp lệ.

Cơ sở SIM không yêu cầu thu thập thêm địa chỉ đầy đủ, ảnh toàn bộ giấy tờ, dữ liệu sinh trắc học hoặc lịch sử kết quả chỉ để hoàn thành ca tiêu chuẩn này. Một cơ sở thực tế phải xác định loại bằng chứng, nhánh thay thế và thời hạn lưu theo chính sách được phê duyệt, không sao chép mặc định ví dụ SIM.

### 3.3. Cách hỏi và phản hồi ở quầy

Câu hỏi phù hợp:

> “Anh/chị vui lòng cho biết họ tên và ngày sinh của người đến sử dụng dịch vụ để tôi đối chiếu. Mã lịch giúp tìm lịch, nhưng chúng tôi vẫn cần xác nhận đúng người.”

Khi có mâu thuẫn:

> “Thông tin hiện chưa khớp để hoàn tất tiếp nhận. Tôi sẽ chuyển bước kiểm tra riêng. Anh/chị vui lòng không đọc thêm thông tin cá nhân ở khu vực đông người.”

Không nói: “Lịch này của người tên X, sinh ngày Y, số điện thoại kết thúc Z, có phải người nhà anh/chị không?”. Cách nói đó vừa tiết lộ thông tin ứng viên vừa có thể làm người đối diện điều chỉnh câu trả lời theo dữ liệu được gợi ra.

## 4. Luồng xác minh tại quầy

### 4.1. Điều kiện trước khi thao tác

Nhân viên đăng nhập bằng tài khoản cá nhân, đúng vai trò và cơ sở được phân công. Không dùng tài khoản chung của quầy. Màn hình quay về phía nhân viên; màn hình gọi số công khai chỉ sử dụng mã hàng chờ, không hiển thị ngày sinh hoặc mã giấy tờ.

Quầy cần biết quy tắc về thời gian nhận lịch, các trạng thái lịch được xử lý và đầu mối nhận ngoại lệ. Các quy tắc này được cấu hình, không ẩn trong kinh nghiệm của một nhân viên lâu năm.

### 4.2. Các bước xử lý

**Bước 1: Tạo phiên tiếp nhận và nhận mã lịch nếu có.**

Ghi nhận mã yêu cầu tiếp nhận, quầy và thời điểm. Khi chưa đủ căn cứ, phiên chưa có liên kết chính thức tới người bệnh. Mã lịch dùng để tra cứu trong phạm vi quyền được cấp; không mở rộng tìm kiếm toàn hệ thống chỉ vì mã không tồn tại.

**Bước 2: Lấy thông tin do người bệnh chủ động cung cấp.**

Nhập họ tên và ngày sinh theo SIM-ID-01. Hỗ trợ giao tiếp trong khu vực phù hợp nếu người bệnh không thể tự khai theo cách thông thường. Không để người đứng sau hàng chờ nhìn danh sách ứng viên.

**Bước 3: Đối chiếu với hồ sơ và nguồn kiểm tra được chấp nhận.**

So sánh thuộc tính, kiểm tra miền cấp mã hồ sơ và ghi kết quả phương thức xác minh. Chuẩn hóa khoảng trắng, cách viết hoa có thể hỗ trợ tìm kiếm; không được coi phép tìm tên gần giống là xác nhận đúng người. Ngày sinh chỉ có năm hoặc đang có tranh chấp phải đi nhánh rà soát, không tự điền ngày/tháng để khớp.

**Bước 4: Giải quyết các ứng viên và mâu thuẫn.**

- Một hồ sơ phù hợp, không mâu thuẫn: đi tiếp.
- Nhiều hồ sơ có thể thuộc cùng người: lập yêu cầu rà soát nghi trùng, không tự gộp.
- Mã lịch thuộc hồ sơ khác với người đã xác minh: giữ kết quả xác minh người và kết quả sai mã lịch thành hai vấn đề riêng.
- Không có hồ sơ xác định: chuyển quy trình tìm kiếm bổ sung hoặc tạo hồ sơ mới có kiểm soát. Không tạo mới chỉ để bỏ qua cảnh báo nghi trùng.

**Bước 5: Kiểm tra lịch còn dùng được.**

Đối chiếu đúng cơ sở, ngày giờ, người được hẹn và trạng thái mới nhất. Nếu lịch hủy, đã được tiếp nhận, bị đổi giờ hoặc có dấu hiệu đặt trùng, chuyển nhánh tương ứng. Không tự đặt lại trạng thái để “cho qua quầy”.

**Bước 6: Chốt xác nhận và ghi nhận hiện diện.**

Chốt liên kết phiên tiếp nhận với hồ sơ/lịch đã xác minh; ghi trạng thái danh tính, thời điểm thực tế và người thao tác. Trước khi chốt, đọc lại trạng thái lịch để tránh dùng dữ liệu đã bị thay đổi ở quầy khác.

**Bước 7: Bàn giao sang bước mở lượt.**

Chuyển các mã đã xác nhận, không chuyển toàn bộ nội dung hồ sơ. Bước mở lượt kiểm tra đã có lượt tương ứng hay chưa, rồi dùng lại hoặc tạo mới theo chính sách. Chưa mở lượt thành công thì không hiển thị “đã bắt đầu phục vụ”.

```mermaid
flowchart TD
    A["Người đến quầy, có thể có mã lịch"] --> B["Tạo phiên tiếp nhận chưa gắn người"]
    B --> C["Thu thông tin tối thiểu và kiểm tra căn cứ"]
    C --> D{"Đủ căn cứ và xác định duy nhất?"}
    D -->|Không| E["Chờ rà soát riêng; không lộ ứng viên; không gộp"]
    D -->|Có| F["Đối chiếu chủ thể, cơ sở và trạng thái lịch"]
    F --> G{"Lịch phù hợp và còn được tiếp nhận?"}
    G -->|Không| H["Xử lý ngoại lệ lịch; không mở lượt từ lịch sai"]
    G -->|Có| I["Chốt danh tính và ghi hiện diện có liên kết"]
    I --> J["Bàn giao kiểm tra lượt đã tồn tại"]
    J --> K["Dùng lại hoặc mở lượt theo quy tắc riêng"]
```

## 5. Trạng thái và điều kiện chuyển tiếp

Các tên sau là nhãn nghiệp vụ nội bộ của bài, **không phải bộ mã FHIR**. Nếu tích hợp FHIR, BA và nhóm tích hợp phải lập bảng ánh xạ theo phiên bản, cấu hình và quy tắc của cơ sở.

| Chiều trạng thái | Giá trị ví dụ | Điều kiện/ý nghĩa |
|---|---|---|
| Hiện diện | Chưa ghi nhận; đã đến quầy; đã rời khu tiếp nhận | Mô tả sự kiện hiện diện, không mô tả đã sử dụng dịch vụ |
| Danh tính | Chưa xác minh; đang kiểm tra; chờ rà soát; đã xác minh; có mâu thuẫn | Kết luận có căn cứ, có người và thời điểm xác nhận |
| Lịch | Đã xác nhận; đã ghi nhận đến; đã hủy; đã đổi; đã hoàn tất | Vòng đời riêng của lịch, không đổi theo suy đoán |
| Lượt | Chưa mở; dự kiến; đã mở; kết thúc; bị vô hiệu theo quy trình sửa sai | Không dùng chung một cờ với lịch hoặc hiện diện |
| Tài chính | Chưa đối chiếu; có tạm ứng; còn phải thu; chờ hoàn; đã đối chiếu | Theo chứng từ và trách nhiệm thanh toán riêng |

### 5.1. Những bất biến cần giữ

- Phiên chưa xác minh không được phát sinh liên kết chính thức tới hồ sơ được chọn bằng suy đoán.
- Danh tính đã xác minh chỉ có hiệu lực đối với chủ thể và bằng chứng của phiên đó; không cấp quyền xem hồ sơ ngoài vai trò công việc.
- Chỉ khi danh tính và lịch đều đạt điều kiện mới cho phép bàn giao mở lượt theo luồng có lịch trong bài.
- Việc xác minh thành công không tự tạo chỉ định, kết quả, khoản thu hoặc hoàn tiền.
- Một lần bấm lại hoặc quét lại không tạo thêm bản ghi hiện diện/lượt cho cùng thao tác đã chốt.
- Sửa sai phải giữ được dấu vết cũ và lý do, không xóa lịch sử để làm số liệu trông đúng.

### 5.2. Không dùng một cờ “đã check-in” cho mọi việc

Ví dụ: người bệnh đã có mặt nhưng thiếu căn cứ xác minh. Hệ thống cần thể hiện **đã đến quầy / chờ rà soát / chưa mở lượt**. Nếu chỉ có cờ “đã check-in”, bộ phận sau có thể hiểu sai rằng danh tính đã được kiểm tra và bắt đầu sử dụng hồ sơ không đúng.

Trường hợp khác: danh tính và lịch đã xác nhận, nhưng bước mở lượt đang lỗi kết nối. Hệ thống phải giữ kết quả tiếp nhận đã chốt và hiển thị “chờ mở lượt”. Khi thử lại, dùng lại phiên tiếp nhận đó; không yêu cầu người bệnh khai lại để sinh một phiên mới rồi thu tiền lần nữa.

## 6. Thông tin tối thiểu và quyền truy cập

### 6.1. Bộ dữ liệu tiếp nhận đề xuất

| Nhóm | Dữ liệu cần cho ca tiêu chuẩn SIM | Cách hạn chế |
|---|---|---|
| Tham chiếu | Mã phiên tiếp nhận; mã hồ sơ/lịch khi đã đủ điều kiện | Mã lịch được đưa vào tra cứu trước xác minh không được coi là liên kết người đã xác nhận |
| Đối chiếu | Họ tên, ngày sinh; phương thức kiểm tra theo SIM-ID-01 | Không tự mở kết quả hoặc chẩn đoán để hỏi thử danh tính |
| Bằng chứng | Loại nguồn đã kiểm tra, kết luận, mã tham chiếu hạn chế nếu cần | Không lưu ảnh hoặc toàn văn giấy tờ trong nhật ký mặc định |
| Hiện diện | Cơ sở, quầy, thời điểm đến và thời điểm chốt | Tách giờ được lên lịch với giờ thực đến |
| Trách nhiệm | Nhân viên thực hiện; người rà soát/phê duyệt ngoại lệ nếu có | Không dùng tên quầy thay người thực hiện |
| Ngoại lệ | Mã lý do, tác vụ rà soát và kết quả xử lý | Tránh ghi thông tin ứng viên khác vào lời nhắn hiển thị cho người bệnh |

Mã hồ sơ cũng cần kèm miền/cơ sở cấp mã khi có nguy cơ cùng một chuỗi được cấp ở nhiều hệ thống. Việc che bớt dữ liệu trên màn hình không thay thế giới hạn truy cập ở hệ thống: người không có quyền không được lấy bản đầy đủ thông qua chức năng xuất hoặc tìm kiếm.

### 6.2. Phân vai trong tình huống SIM

| Vai trò | Được thực hiện | Không được mặc định thực hiện |
|---|---|---|
| Nhân viên tiếp nhận | Tra cứu giới hạn; kiểm tra danh tính; ghi nhận hiện diện; tạo yêu cầu rà soát | Gộp hồ sơ; đổi chủ thể kết quả; sửa phân bổ bảo hiểm; xem toàn bộ bệnh án |
| Điều phối lịch | Xử lý lịch sai cơ sở, đổi giờ, trùng hoặc đã hủy theo quyền | Bỏ qua xác minh danh tính; coi người đặt hộ là người bệnh |
| Người quản trị định danh | Rà soát ứng viên và thông tin hành chính trong phạm vi được giao | Gộp ngay vì hai tên giống nhau hoặc xóa lịch sử hồ sơ |
| Người phê duyệt gộp | Quyết định theo hồ sơ rà soát; xác nhận kế hoạch và kiểm tra liên kết | Chuyển mọi khoản nợ/kết quả bằng thao tác không kiểm soát |
| Thu ngân/đối chiếu quyền lợi | Tra cứu chứng từ và phần trách nhiệm trong phạm vi cần thiết | Coi tạm ứng là bằng chứng danh tính hoặc tự cam kết chi trả của bảo hiểm |
| Bộ phận quản lý kết quả | Xử lý liên kết, phiên bản và quyền phát hành theo quy trình riêng | Để quầy tiếp nhận sửa nội dung hay ghi đè kết quả cũ |

Người đi cùng, người đặt hộ, người trả tiền và người đại diện là các vai khác nhau. Có mã lịch hoặc đã thanh toán không tự cấp quyền xem kết quả. Nếu có người đại diện, xác minh **danh tính người bệnh** và **căn cứ đại diện** thành hai việc riêng; chỉ ghi phạm vi cần thiết cho công việc đang xử lý.

## 7. Sản phẩm mẫu: xác minh đúng người trước khi mở lượt

### 7.1. Dữ kiện ban đầu

Ngày vận hành giả lập là **15/05/2030**, tại cơ sở SIM-A, giờ địa phương giả lập UTC+07:00. Tất cả mã SIM bên dưới chỉ dùng trong bài.

| Hồ sơ | Họ tên giả lập | Ngày sinh giả lập | Lịch liên quan |
|---|---|---|---|
| SIM-P-041 | Nguyễn Minh Mẫu | 12/03/1994 | SIM-AP-210, SIM-A, 09:00, đã xác nhận |
| SIM-P-077 | Nguyễn Minh Mẫu | 24/10/1988 | SIM-AP-211, SIM-A, 09:15, đã hủy |

Tại đầu ca, cả hai hồ sơ chưa có bản ghi hiện diện hoặc lượt nào cho những lịch trên. Mỗi mã hồ sơ được hiểu trong miền SIM-A. Ca chính chỉ xử lý SIM-AP-210; các nhánh ở mục 8 là tình huống thay thế, không cộng dồn vào ca chính.

Theo SIM-ID-01, thẻ định danh huấn luyện của SIM-P-041 ghi họ tên Nguyễn Minh Mẫu, ngày sinh 12/03/1994. Nhân viên được giả định đã kiểm tra người xuất trình phù hợp với phương thức xác minh của SIM; tài liệu này không chứa ảnh hay số giấy tờ thật.

### 7.2. Diễn biến ca chính

**08:42:** Người bệnh xuất trình mã SIM-AP-210. Nhân viên tạo SIM-ARR-501 ở trạng thái “đã đến quầy / đang kiểm tra”, chưa gán hồ sơ người bệnh đã xác nhận. Mã lịch chỉ nằm trong phần thông tin tra cứu của phiên.

**08:43:** Người bệnh tự nêu họ tên và ngày sinh 12/03/1994. Nhân viên đối chiếu nguồn huấn luyện theo SIM-ID-01. SIM-P-077 trùng tên nhưng khác ngày sinh, không được chọn. Nhân viên không đọc ngày sinh hoặc lịch đã hủy của SIM-P-077 cho người bệnh trước mặt.

**08:44:** SIM-P-041 là hồ sơ phù hợp duy nhất trong dữ kiện ca chính; không có mâu thuẫn. SIM-AP-210 thuộc đúng hồ sơ, cơ sở và ngày đang tiếp nhận; trạng thái vẫn cho phép tiếp nhận. Nhân viên chốt SIM-ARR-501 với SIM-P-041 và SIM-AP-210; danh tính chuyển “đã xác minh”. Hệ thống ghi người thao tác, thời điểm và phương thức SIM-ID-01.

**08:45:** Bước mở lượt nhận bàn giao. Sau khi kiểm tra chưa có lượt cho lần tiếp nhận này, người có quyền mở SIM-ENC-601 gắn SIM-P-041, tham chiếu SIM-AP-210 và SIM-ARR-501. Đây là mốc mở lượt theo chính sách SIM, không tự khẳng định đã bắt đầu thực hiện dịch vụ lúc 08:45.

**08:46:** Nhân viên quét lại mã do chưa thấy màn hình cập nhật. Hệ thống trả về SIM-ARR-501 và SIM-ENC-601 đã có, không sinh hiện diện hoặc lượt thứ hai.

Kết thúc ca chính có **một bản ghi hiện diện, một lượt được mở, không có hồ sơ mới, không có chỉ định/kết quả mới và không có giao dịch thu/hoàn mới do thao tác xác nhận**. SIM-P-077 và SIM-AP-211 giữ nguyên.

### 7.3. Phần viện phí phải theo dõi riêng

Để kiểm chứng ranh giới, ca chính có sẵn một phương án phí huấn luyện SIM-FIN-301:

| Thành phần | Số tiền giả lập |
|---|---:|
| Tổng mức phí dự kiến của giao dịch SIM | 300.000 đồng |
| Phần dự kiến người bệnh chịu | 90.000 đồng |
| Phần dự kiến bên bảo hiểm mô phỏng chịu | 210.000 đồng |
| Người bệnh đã nộp tạm ứng có chứng từ trước khi đến | 90.000 đồng |
| Tiền đã nhận từ bên bảo hiểm mô phỏng | 0 đồng |

Hai phần dự kiến cộng lại bằng 300.000 đồng. Tuy nhiên, **210.000 đồng chưa phải khoản đã được bảo hiểm chấp nhận hoặc đã thanh toán**. Chứng từ tạm ứng của người bệnh cũng không được biến thành xác nhận đúng người.

Tại quầy xác minh, hệ thống chỉ hiển thị trạng thái cần thiết để không yêu cầu nộp trùng tạm ứng. Phân bổ cuối cùng, quyết toán và số còn phải thu do quy trình tài chính/quyền lợi riêng quyết định. Một người khác có thể đã trả 90.000 đồng thay người bệnh mà không có quyền truy cập kết quả.

Nếu phiên tiếp nhận bị dừng vì chưa xác minh, khoản tạm ứng không tự mất và cũng không tự hoàn. Tác vụ tài chính cần giữ tham chiếu chứng từ, xác minh đúng đối tượng rồi xử lý theo thẩm quyền.

### 7.4. Bộ đầu ra và điều kiện nghiệm thu của ca chính

Đây là bộ sản phẩm nghiệp vụ để kiểm thử, không phải cấu trúc tài nguyên FHIR hay yêu cầu lưu mọi trường trên một bảng dữ liệu.

| Thành phần đầu ra | Giá trị kết thúc ca chính | Kiểm tra không được bỏ qua |
|---|---|---|
| Chủ thể | SIM-A / SIM-P-041 | SIM-P-077 không bị đánh dấu đã đến hoặc sửa thuộc tính |
| Xác minh | Đã xác minh theo SIM-ID-01 lúc 08:44 | Có tài khoản cá nhân và tham chiếu phương thức; không ghi ảnh thẻ vào nhật ký phổ thông |
| Hiện diện | SIM-ARR-501; đến quầy 08:42; chốt 08:44 | Phân biệt giờ đến và giờ chốt; chỉ một bản ghi cho lần tiếp nhận này |
| Lịch được liên kết | SIM-AP-210; đúng ngày và cơ sở SIM-A | Đã đọc lại trạng thái trước khi chốt; SIM-AP-211 giữ trạng thái đã hủy |
| Lượt sau bàn giao | SIM-ENC-601, mở lúc 08:45 | Cùng chủ thể và tham chiếu hiện diện/lịch; không tuyên bố dịch vụ đã bắt đầu |
| Lần quét lại 08:46 | Trả lại SIM-ARR-501 và SIM-ENC-601 | Không tạo thêm hồ sơ, hiện diện, lượt hoặc chứng từ |
| Tài chính | SIM-FIN-301 giữ nguyên; tạm ứng có sẵn 90.000 đồng; bảo hiểm thực nhận 0 đồng | Không sinh thu/hoàn mới; 210.000 đồng chỉ là trách nhiệm dự kiến |
| Ngoại lệ và quyền | Không còn ngoại lệ mở của ca chính | Không cấp quyền xem kết quả; không thay đổi chỉ định/kết quả |

Các điều kiện Given–When–Then sau đóng vai trò hợp đồng kiểm thử cho bộ đầu ra:

| Mã | Given — dữ kiện | When — hành động | Then — kết quả kiểm chứng |
|---|---|---|---|
| SIM-AC-01 | Chỉ SIM-P-041 khớp theo SIM-ID-01; SIM-AP-210 còn hợp lệ; chưa có hiện diện/lượt | Chốt tiếp nhận và người có quyền mở lượt | Có đúng một SIM-ARR-501 và một SIM-ENC-601, đều liên kết SIM-P-041; không có giao dịch thu/hoàn mới |
| SIM-AC-02 | SIM-AC-01 đã hoàn tất | Gửi lại yêu cầu của cùng lần tiếp nhận | Nhận các mã đã có; số hiện diện/lượt và chứng từ không tăng |
| SIM-AC-03 | Nhánh thay thế: người hiện diện khớp SIM-P-077 nhưng đưa SIM-AP-210 | Yêu cầu chốt theo mã đưa tới | Không liên kết hiện diện với SIM-P-041, không đổi chủ thể lịch, không mở lượt từ SIM-AP-210; chuyển điều phối xử lý lịch |
| SIM-AC-04 | Nhánh thay thế: SIM-P-041 và SIM-P-042 cùng có vẻ phù hợp, chưa phân biệt được | Nhân viên xác nhận hồ sơ | Không chốt liên kết chính thức; tạo SIM-IDR-901 hạn chế quyền; không gộp hoặc tạo hồ sơ thứ ba |
| SIM-AC-05 | Nhánh thay thế: danh tính đã đạt nhưng lịch bị hủy sau khi mở màn hình | Chốt dựa trên màn hình cũ | Phát hiện thay đổi, không chốt theo lịch đã hủy; giữ kết luận danh tính và giao tác vụ lịch cho người có quyền |

Các nhánh SIM-AC-03 đến SIM-AC-05 thay thế dữ kiện ca chính, không cộng thêm người, lượt hay tiền vào kết quả của SIM-AC-01.

### 7.5. Vì sao chọn thiết kế này?

1. **Tách kết luận danh tính khỏi mã tra cứu:** mã lịch có thể được chuyển tiếp. Lưu hai kết luận riêng cho phép xử lý người đã xác minh nhưng đưa sai lịch mà không đổi chủ thể lịch cho tiện.
2. **Tách hiện diện khỏi mở lượt:** bước sau có thể lỗi hoặc chờ phân quyền. Giữ hiện diện đã chốt giúp bàn giao và thử lại đúng lần, thay vì bắt đầu lại rồi phát sinh lượt trùng.
3. **Kiểm tra lại lịch ngay khi chốt:** dữ liệu trên màn hình có thể cũ. Điều kiện này ngăn xác nhận theo lịch đã bị hủy hoặc được quầy khác xử lý, đồng thời giữ nguyên thời điểm thực tế.
4. **Dùng lại kết quả theo phạm vi lần tiếp nhận:** quét lặp không phải một lần đến mới. Phạm vi này ngăn ghi trùng nhưng vẫn cho phép cùng người có nhiều lần phục vụ hợp lệ, thay vì khóa toàn bộ người bệnh trong ngày.
5. **Giữ tiền và quyền truy cập độc lập:** khoản tạm ứng có thể do người khác trả; phần bảo hiểm mới là dự kiến. Không dùng chứng từ để thay xác minh hoặc cấp quyền kết quả giúp tránh vừa thu trùng vừa lộ dữ liệu.

## 8. Những nhánh ngoại lệ cần thiết kế từ đầu

Các nhánh sau độc lập; mỗi nhánh bắt đầu từ dữ kiện được nêu, không làm thay đổi hồi tố ca chính.

### 8.1. Cầm đúng mã lịch nhưng là người khác

Người đến đưa SIM-AP-210 nhưng tự khai ngày sinh 24/10/1988 và nguồn kiểm tra phù hợp SIM-P-077.

- Không đánh dấu SIM-P-041 đã đến.
- Không đổi chủ thể SIM-AP-210 thành SIM-P-077.
- Không tiết lộ họ tên/ngày sinh của chủ thể SIM-AP-210 để hỏi người đến có biết không.
- Nếu xác minh được SIM-P-077 thì lưu kết luận xác minh người đó ở phiên riêng; việc chọn lịch hợp lệ là bước khác.
- SIM-AP-211 đã hủy không được tự khôi phục. Điều phối lịch xử lý lựa chọn tiếp theo theo chính sách.

Trạng thái đúng có thể là “người đã xác minh / mã lịch không phù hợp / chưa mở lượt theo lịch”.

### 8.2. Không mang mã lịch hoặc không có nguồn kiểm tra tiêu chuẩn

Không có QR không đồng nghĩa chưa có lịch. Nhân viên thực hiện tìm kiếm có giới hạn sau khi thu thông tin cần thiết, không công khai danh sách những người trùng tên.

Nếu thiếu nguồn kiểm tra theo SIM-ID-01, đưa sang nhánh xác minh thay thế được cơ sở phê duyệt, ghi điều gì còn thiếu và ai chịu trách nhiệm. Không tự tạo yêu cầu bắt buộc “phải có căn cước” cho mọi người, không dùng lịch sử kết quả làm câu hỏi bảo mật.

Người cần hỗ trợ đặc biệt được chuyển đầu mối có trách nhiệm theo quy trình của cơ sở. Không đặt quy trình định danh hành chính hoặc thanh toán thành điều kiện để trì hoãn luồng hỗ trợ khẩn cấp đã được cơ sở quy định. Bài này không mô tả cách đánh giá hoặc xử trí chuyên môn.

### 8.3. Hai hồ sơ cùng có vẻ thuộc một người

Trong nhánh thay thế này, hệ thống có thêm SIM-P-042 cùng tên và ngày sinh với SIM-P-041; cả hai có thông tin liên hệ dùng chung. Chưa đủ kết luận đây là một người hay hai người khác nhau.

Quầy tạo SIM-IDR-901, ghi hai ứng viên trong tác vụ có quyền hạn chế, đánh dấu “nghi trùng, chưa kết luận”. Không:

- Chọn hồ sơ mới nhất hoặc hồ sơ có nhiều tiền hơn.
- Tự gộp vì trùng hai trường.
- Xóa một hồ sơ rồi chuyển mọi lịch, lượt, chỉ định và kết quả sang hồ sơ còn lại.
- Tạo hồ sơ thứ ba để né cảnh báo.

Rà soát định danh và phê duyệt là bước riêng. Nếu sau đó quyết định gộp, phải giữ nguồn gốc và kiểm tra liên kết lịch/lượt, chỉ định/kết quả, chứng từ và quyền truy cập theo kế hoạch được phê duyệt. Không tự diễn giải các tài liệu chuyên môn để quyết định hai hồ sơ là cùng người.

### 8.4. Một người có hai lịch gần nhau hoặc hai quầy cùng xử lý

Trong nhánh này, SIM-P-041 có thêm SIM-AP-212 cho cùng dịch vụ vận hành dự kiến, cùng cơ sở và cùng khoảng thời gian; chưa biết đây là hai nhu cầu hợp lệ hay đặt nhầm.

Quầy hiển thị cảnh báo giới hạn sau khi đã xác minh người bệnh. Điều phối xác nhận nhu cầu, chọn lịch được tiếp tục và xử lý lịch còn lại theo quyền. Không coi trùng lịch là trùng hồ sơ, không xóa cả hai lịch, không mặc định hai lịch phải tạo hai lượt.

Nếu hai quầy cùng chốt SIM-AP-210, chỉ một yêu cầu được tạo kết quả tiếp nhận mới. Yêu cầu sau phải nhận lại kết quả hiện hành hoặc được hướng dẫn xử lý xung đột. Không tạo khóa toàn người bệnh suốt ngày vì một người vẫn có thể có nhiều lượt hợp lệ khác nhau.

### 8.5. Lịch đổi hoặc bị hủy khi quầy đang kiểm tra

Màn hình mở lúc 08:42 cho thấy lịch còn hiệu lực, nhưng điều phối hủy hoặc đổi lịch lúc 08:43. Khi nhân viên bấm xác nhận lúc 08:44, hệ thống phải kiểm tra lại trạng thái/phiên bản.

Nếu có thay đổi, dừng chốt theo dữ liệu cũ và hiển thị lý do nghiệp vụ trong phạm vi quyền. Danh tính có thể vẫn đã được xác minh, nhưng lịch cần được xử lý lại. Không tự lùi thời điểm để làm việc tiếp nhận có vẻ xảy ra trước lúc hủy.

Nếu xử lý ngoại lệ đến muộn hoặc lịch bị đánh dấu vắng trước đó, việc khôi phục/đổi trạng thái phải do vai trò có quyền, với lý do và thời điểm thực tế.

### 8.6. Hủy dịch vụ đã có khoản thu

Trong nhánh này, dịch vụ gắn SIM-FIN-301 bị hủy sau khi đã nhận tạm ứng 90.000 đồng của người bệnh; chưa nhận tiền bảo hiểm.

Quầy chuyển yêu cầu hủy và tham chiếu khoản thu cho bộ phận có quyền. Không đặt tất cả các trường về 0, không coi “hủy lịch” là “đã hoàn tiền”. Nếu chính sách giả lập cho hoàn đủ 90.000 đồng, chỉ khi có chứng từ hoàn được xác nhận mới ghi số tiền thực hoàn; phần 210.000 đồng dự kiến của bảo hiểm phải được điều chỉnh bằng quyết định tương ứng, không ghi như đã nhận rồi đã trả.

Mục đích của nhánh là bảo vệ liên kết người và chứng từ. Quy tắc hoàn, khấu trừ hoặc chịu phí không được suy ra từ trạng thái xác minh danh tính.

### 8.7. Phát hiện đã gắn nhầm sau khi có lượt hoặc kết quả

Nhân viên báo sự cố và mở tác vụ sửa sai; không âm thầm đổi mã người bệnh ở một ô rồi coi hoàn tất. Phải xác định phạm vi ảnh hưởng: bản ghi hiện diện, lượt, chỉ định, kết quả, thông báo đã gửi và giao dịch tài chính liên quan.

Nếu kết quả giả lập SIM-RES-701 phiên bản 1 đã được phát hành trước khi phát hiện liên kết sai, bộ phận quản lý kết quả phải xử lý theo quy trình có thẩm quyền. Giữ dấu vết phiên bản cũ, lý do, người phê duyệt và liên kết tới bản điều chỉnh hoặc bản thay thế phù hợp; không để người dùng thường truy cập nhầm thông qua đường dẫn cũ. Quầy không sửa nội dung kết quả, không dùng một bản in mới để xóa dấu vết bản trước.

Việc sửa liên kết và quyền truy cập cũng cần kiểm tra các bản sao, thông báo và quyền phát hành liên quan. Những người cần được thông báo nhận thông tin qua đầu mối được phân quyền, không qua việc quầy tự gửi ảnh hồ sơ cho người đang cầm mã lịch.

## 9. Giao nhận giữa quầy và bộ phận tiếp theo

Một thông điệp bàn giao nghiệp vụ tối thiểu gồm:

```text
Phiên tiếp nhận: SIM-ARR-501
Chủ thể đã xác minh: SIM-A / SIM-P-041
Lịch đã đối chiếu: SIM-AP-210
Kết luận danh tính: ĐÃ XÁC MINH
Phương thức: SIM-ID-01
Hiện diện: đã đến quầy SIM-A
Ngoại lệ còn mở: không
Hành động tiếp: kiểm tra và mở/dùng lại lượt theo chính sách SIM
Lưu ý: chưa khẳng định dịch vụ bắt đầu, chưa tạo khoản thu/hoàn
```

Không truyền toàn bộ thuộc tính định danh hoặc ảnh nguồn kiểm tra chỉ vì bên nhận muốn “cho chắc”. Bên nhận dùng các mã và quyền được cấp để lấy đúng phần thông tin cần thiết. Nếu còn ngoại lệ, thông điệp phải nêu rõ chỗ chưa xác nhận thay vì gửi một cờ thành công chung.

Trường hợp mở lượt lỗi, công việc còn treo phải có người phụ trách và cách thử lại. Mã yêu cầu nghiệp vụ cần được giữ ổn định để bên nhận không hiểu lần gửi lại là một người bệnh mới đến.

## 10. Dấu vết và kiểm chứng thiết kế

### 10.1. Nhật ký cần trả lời được điều gì?

Đối với mỗi quyết định tiếp nhận, người kiểm tra có quyền cần xác định được:

- Ai đã thao tác, ở cơ sở/quầy nào, vào thời điểm nào?
- Đầu vào dùng để tìm kiếm và kết luận đã xác minh khác nhau ra sao?
- Đã chọn hồ sơ/lịch nào, theo phương thức được phê duyệt nào?
- Có mâu thuẫn, nghi trùng hoặc thay đổi lịch nào được phát hiện?
- Ai giải quyết ngoại lệ, dựa trên quyết định nào?
- Có lần thử lại, thay đổi liên kết hoặc sửa sai sau khi chốt không?

Nhật ký giao dịch lưu mã, loại hành động, kết quả, lý do và tham chiếu phù hợp. Dữ liệu đầy đủ chỉ được xem trong nơi có kiểm soát; nhật ký vận hành phổ thông không chứa toàn văn giấy tờ hoặc nội dung kết quả. Cần giới hạn cả người đọc nhật ký, không chỉ người sửa hồ sơ.

### 10.2. Ví dụ điều kiện nghiệm thu nghiệp vụ

| Tình huống kiểm chứng | Kết quả cần quan sát |
|---|---|
| Mã SIM-AP-210 đúng; người hiện diện khớp SIM-P-041 theo SIM-ID-01 | Chốt một hiện diện liên kết đúng; đủ điều kiện bàn giao mở lượt |
| Người khớp SIM-P-077 nhưng đưa SIM-AP-210 | Không ghi SIM-P-041 đã đến; không lộ thuộc tính của chủ lịch; không mở lượt từ mã sai |
| Hai hồ sơ cùng tên/ngày sinh chưa phân biệt được | Tạo tác vụ rà soát hạn chế; không gộp, không chọn ngẫu nhiên |
| Người bệnh không mang QR | Có nhánh tìm lịch có kiểm soát; không bắt tạo hồ sơ mới ngay |
| Quét lại sau khi ca chính đã chốt | Trả về kết quả cũ; số hiện diện/lượt không tăng |
| Hai quầy chốt đồng thời cùng lần tiếp nhận | Không sinh hai kết quả thành công độc lập cho cùng thao tác |
| Lịch bị hủy trước khi chốt | Phát hiện trạng thái mới; không tiếp nhận theo bản cũ |
| Mở lượt lỗi sau khi đã ghi hiện diện | Giữ kết quả xác minh; ghi chờ mở lượt và thử lại có kiểm soát |
| Đã có chứng từ tạm ứng 90.000 đồng | Không thu lần nữa chỉ vì quét lại; không xác nhận 210.000 đồng là tiền bảo hiểm đã nhận |
| Người trả tiền hỏi xem kết quả | Không cấp quyền chỉ vì đã thanh toán hoặc giữ biên nhận |

Các phép thử cần kiểm tra cả điều **không được xảy ra**: không tăng hồ sơ/lượt/chứng từ, không đổi chủ thể lịch, không mở rộng quyền và không lộ dữ liệu ứng viên. Chỉ nhìn dòng thông báo “thành công” không đủ để nghiệm thu.

## 11. Các quyết định BA phải chốt với cơ sở

Trước khi áp dụng vào sản phẩm, cần làm rõ những điểm gắn trực tiếp với vận hành:

1. Ai được xác minh, ai được giải quyết thiếu bằng chứng và ai được phê duyệt ngoại lệ?
2. Thuộc tính, nguồn kiểm tra và phương thức thay thế nào được chấp nhận cho từng nhóm người bệnh?
3. Bản ghi đến quầy có tồn tại trước khi biết danh tính không, và ai được xem bản ghi chưa định danh?
4. Khi nào lịch được đánh dấu đã đến; khi nào mở lượt; khi nào được coi là bắt đầu dịch vụ?
5. Quan hệ lịch/lượt nào được cơ sở cho phép, và thế nào là một yêu cầu lặp cần dùng lại kết quả?
6. Ai xử lý nghi trùng hồ sơ, lịch đặt trùng, lịch bị hủy hoặc sai cơ sở?
7. Thông tin nào thực sự cần tại quầy; quyền xem/sửa/xuất và thời hạn lưu được kiểm soát ra sao?
8. Khi sửa nhầm người, ai kiểm tra liên kết chỉ định, phiên bản kết quả, chứng từ và quyền truy cập?
9. Tiền tạm ứng, phần người bệnh chịu và phần bên khác dự kiến chịu được thể hiện thế nào để không thu trùng hoặc hứa sai?
10. Khi mất kết nối hoặc mở lượt lỗi, phiên được phục hồi và bàn giao cho ai mà không sinh thêm giao dịch?

Kết quả thiết kế tốt cho phép cơ sở chứng minh: **đúng người đã được đối chiếu với đúng hồ sơ và đúng lịch, tại một thời điểm có lưu vết; các bước mở lượt, sử dụng dịch vụ, trả kết quả và xử lý viện phí vẫn giữ trách nhiệm và trạng thái riêng.**

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Quét đúng QR rồi chốt “đã xác minh” | Nhầm quyền giữ mã với danh tính; có thể đánh dấu người vắng là đã đến | QR → tra cứu lịch; sau đó thu thông tin người hiện diện, kiểm tra nguồn được chấp nhận và đối chiếu chủ thể trước khi chốt |
| Chọn hồ sơ đầu tiên khi nhiều người trùng tên | Tối ưu tốc độ tìm kiếm thành quyết định định danh; lượt và chứng từ có thể gắn sai người | Một ứng viên khớp duy nhất, không mâu thuẫn → tiếp tục; nhiều ứng viên chưa phân biệt → tác vụ rà soát hạn chế quyền, không đoán hoặc tạo mới để né |
| Đọc ngày sinh của ứng viên để hỏi “đúng không?” | Câu hỏi gợi ý vừa làm yếu căn cứ đối chiếu vừa lộ thông tin người khác | Yêu cầu người đến tự nêu; chỉ hiển thị thuộc tính cần thiết cho nhân viên có quyền và chuyển khu vực riêng khi có mâu thuẫn |
| Dùng cờ “đã check-in” để đánh dấu đồng thời danh tính, lượt và tiền | Gom các vòng đời vào một trạng thái làm bộ phận sau tưởng đã đủ điều kiện | Thể hiện các chiều riêng; ví dụ “đã đến / chờ rà soát / chưa mở lượt / có tạm ứng”, không ghi “đã sử dụng dịch vụ” |
| Chốt theo trạng thái lịch lúc mới mở màn hình | Bỏ qua thay đổi giữa các quầy; lịch có thể đã bị hủy hoặc đã tiếp nhận | Kiểm tra lại trạng thái/phiên bản tại bước chốt; khi xung đột, trả kết quả hiện hành hoặc chuyển xử lý, không tự lùi giờ hay khôi phục lịch |
| Mỗi lần quét lại tạo một hiện diện/lượt mới | Không nhận diện yêu cầu lặp và không kiểm tra kết quả đã có; gây trùng hàng chờ hoặc thu trùng | Gắn yêu cầu với cùng lần tiếp nhận, dùng lại mã kết quả đã chốt; kiểm thử quét lại và hai quầy đồng thời, không khóa mọi lượt của người bệnh trong ngày |
| Thấy tạm ứng 90.000 đồng thì xác nhận người hoặc cho người trả xem kết quả | Nhầm người trả tiền, người nhận dịch vụ và người có quyền; gây lộ dữ liệu hoặc xác nhận sai | Chứng từ chỉ dùng đối chiếu tiền theo quyền; xác minh danh tính và căn cứ đại diện riêng; không thu lại hoặc hoàn tự động vì quét lặp/hủy lịch |
| Sửa nhầm người bằng đổi mã trên lượt rồi xóa dấu vết cũ | Bỏ sót liên kết kết quả, thông báo và chứng từ; sai vẫn tồn tại ở bản sao hoặc đường dẫn cũ | Mở sự cố có người phụ trách, rà phạm vi ảnh hưởng; sửa theo phê duyệt, giữ nguồn gốc/phiên bản và kiểm tra lại quyền truy cập, không để quầy sửa nội dung kết quả |

## Bài thực hành

Mỗi bài dưới đây là một bộ dữ kiện giả lập **độc lập**, không kế thừa số lượng hay số tiền của ca chính hoặc bài trước. Khi chưa nêu kết quả sử dụng dịch vụ hoặc quyết toán, không tự bổ sung dữ kiện đó.

### Bài 1 — Chốt đúng người, đúng lịch

**Đầu vào:** Ngày giả lập 20/06/2030 tại SIM-B. SIM-B / SIM-P-101 có tên Lê An Mẫu, sinh 02/02/1990; SIM-B / SIM-P-102 cùng tên nhưng sinh 03/03/1991. Lịch SIM-AP-301 lúc 10:00 thuộc SIM-P-101, đã xác nhận và còn hợp lệ khi chốt. Người đến lúc 09:45 tự nêu tên, ngày sinh 02/02/1990; nguồn huấn luyện và kiểm tra người hiện diện đều đạt SIM-ID-01. Chưa có hiện diện/lượt, không có mâu thuẫn khác. Người có quyền mở lượt ngay sau khi tiếp nhận.

**Yêu cầu đầu ra:** Viết quyết định chọn hồ sơ và lịch; lập bản bàn giao 6 trường gồm miền/mã người, lịch, kết luận/phương thức xác minh, hiện diện/giờ đến, ngoại lệ, hành động tiếp. Nêu số hồ sơ mới, hiện diện, lượt và giao dịch thu/hoàn **do ca này sinh ra** sau khi bàn giao thành công; nêu một điều không được tiết lộ về SIM-P-102.

### Bài 2 — Đúng người nhưng sai mã lịch

**Đầu vào:** Tại SIM-C ngày 21/06/2030, SIM-P-201 và SIM-P-202 là hai người khác nhau đã được dữ kiện xác định rõ. Người hiện diện được xác minh theo SIM-ID-01 là SIM-P-202 nhưng đưa SIM-AP-401 đang hiệu lực của SIM-P-201. Lịch riêng SIM-AP-402 của SIM-P-202 đã hủy; không có quyết định phục hồi hoặc lịch mới. Quầy có quyền ghi nhận có người đến nhưng không có quyền khôi phục lịch.

**Yêu cầu đầu ra:** Lập bảng kết luận cho danh tính, lịch được đưa tới và điều kiện mở lượt từ lịch; nêu bốn hành động bị cấm và đầu mối bàn giao. Không dùng dữ kiện của chủ lịch để gợi ý người hiện diện sửa lời khai.

### Bài 3 — Nghi trùng không phải đã trùng

**Đầu vào:** Tại SIM-D, SIM-P-301 và SIM-P-302 cùng tên Phạm Bình Mẫu, cùng ngày sinh 04/04/1992 và cùng số liên hệ huấn luyện dùng chung; hiện chưa có căn cứ được chấp nhận để phân biệt hay kết luận là cùng một người. Lịch SIM-AP-501 trỏ SIM-P-301. Nhân viên tiếp nhận không có quyền gộp; người rà soát và người phê duyệt gộp là hai vai đã được phân công.

**Yêu cầu đầu ra:** Soạn tác vụ rà soát tối thiểu 5 trường; xác định trạng thái được giữ tại quầy, ai được xem ứng viên, việc nào phải chờ phê duyệt và ít nhất bốn nhóm liên kết cần kiểm tra nếu sau này được phép gộp. Nêu vì sao không thể chọn SIM-P-301 chỉ vì có lịch.

### Bài 4 — Hai quầy và lịch thay đổi

**Đầu vào:** Hai quầy có quyền Q-A và Q-B cùng xử lý một lần tiếp nhận SIM-REQ-601; cả hai đã xác minh đúng SIM-P-401 và đang xem lịch SIM-AP-601 ở phiên bản 4. Không có hiện diện đã chốt hoặc lượt. Xét **hai phép thử thay thế**: (a) điều phối hủy lịch thành phiên bản 5 trước khi cả hai chốt; (b) không có hủy lịch, Q-A chốt và mở một lượt thành công, Q-B gửi yêu cầu sau đó nhưng chưa thấy màn hình Q-A cập nhật. Trong (b), không có thay đổi dữ kiện khác.

**Yêu cầu đầu ra:** Viết ít nhất hai điều kiện Given–When–Then cho mỗi phép thử, gồm cả kiểm tra không phát sinh giao dịch thừa. Nêu số hiện diện **đã chốt với người/lịch** và số lượt mới cuối mỗi phép thử; tách kết quả xác minh danh tính khỏi kết quả chốt lịch. Không cộng gộp (a) và (b).

### Bài 5 — Hủy sau tạm ứng và yêu cầu xem kết quả

**Đầu vào:** Tại SIM-E, danh tính và liên kết hồ sơ/lịch đã được xác minh đúng. Giao dịch giả lập SIM-FIN-801 có phí dự kiến 500.000 đồng: người bệnh dự kiến chịu 150.000 đồng, bảo hiểm mô phỏng dự kiến chịu 350.000 đồng. Một người đi cùng đã nộp tạm ứng 150.000 đồng với chứng từ hợp lệ; bảo hiểm thực nhận 0 đồng. Dịch vụ sau đó bị hủy; **chính sách huấn luyện đã được phê duyệt cho hoàn toàn bộ tạm ứng, không khấu trừ**, nhưng chưa thực hiện hoàn. Không có dịch vụ khác trong bài. Người nộp tiền yêu cầu xem kết quả lưu từ trước, chưa xuất trình căn cứ đại diện. Quầy không có quyền hoàn hoặc phát hành kết quả.

**Yêu cầu đầu ra:** Tính tiền đang giữ trước hoàn, số đề nghị hoàn và tiền thu ròng sau khi bộ phận có quyền hoàn thành công; phân biệt tiền bảo hiểm thực nhận với dự kiến. Soạn nội dung bàn giao cho tài chính và quyết định về quyền xem kết quả; nêu điều kiện bằng chứng để đổi “chờ hoàn” sang “đã hoàn”.

<details>
<summary>Đáp án gợi ý bài thực hành 1–5</summary>

**Bài 1.** Chọn SIM-B / SIM-P-101 và SIM-AP-301, vì người hiện diện đạt SIM-ID-01, khớp duy nhất và lịch vẫn hợp lệ. Bàn giao gồm: (1) SIM-B / SIM-P-101; (2) SIM-AP-301; (3) đã xác minh theo SIM-ID-01, kèm người/thời điểm thực hiện khi ghi nhận; (4) đã đến lúc 09:45 với mã hiện diện được cấp cho phiên; (5) không có ngoại lệ mở; (6) người có quyền kiểm tra và mở/dùng lại lượt. Không bịa giờ chốt hoặc mã hệ thống chưa cấp. Sau khi mở lượt thành công: **0 hồ sơ mới, 1 hiện diện, 1 lượt mới, 0 giao dịch thu/hoàn mới**. Không đọc ngày sinh hoặc xuất danh sách thông tin SIM-P-102 cho người đến; người này không phải ứng viên đã chọn và dữ liệu đó không cần cho bàn giao.

**Bài 2.** Danh tính: đã xác minh SIM-P-202. Lịch đưa tới: SIM-AP-401 không thuộc người đã xác minh. Mở lượt từ lịch này: không đủ điều kiện. Cấm (1) ghi SIM-P-201 đã đến, (2) đổi chủ thể SIM-AP-401 sang SIM-P-202, (3) tự khôi phục SIM-AP-402, (4) đọc thuộc tính SIM-P-201 để gợi ý người đến. Ghi nhận người hiện diện trong phạm vi quyền, giữ rõ ngoại lệ lịch và chuyển điều phối quyết định lựa chọn lịch phù hợp. Xác minh người thành công không hợp thức hóa mã lịch sai.

**Bài 3.** Tác vụ gồm mã tác vụ, miền SIM-D, hai mã ứng viên, loại vấn đề “nghi trùng/chưa phân biệt”, phương thức đã kiểm tra và phần còn thiếu, tham chiếu lịch/phiên, người lập/thời điểm và người chịu trách nhiệm rà soát. Chỉ vai trò được giao xử lý định danh xem ứng viên trong phạm vi cần thiết; không gửi danh sách ra màn hình công khai. Quầy giữ “đã đến/chờ rà soát”, không chốt hồ sơ bằng suy đoán, không gộp hoặc tạo hồ sơ thứ ba. Người rà soát thu đủ căn cứ; người phê duyệt quyết định gộp theo chính sách. Nếu gộp được duyệt, kiểm tra lịch/lượt, chỉ định, kết quả và phiên bản, chứng từ/phân bổ tiền, quyền truy cập và thông báo liên quan. Lịch trỏ tới một bản ghi chỉ chứng minh liên kết dữ liệu đã có, không giải quyết được hai ứng viên có thuộc cùng người hay không.

**Bài 4.** Với (a): Given hai quầy xem phiên bản 4 nhưng bản hiện hành là 5 đã hủy, When mỗi quầy chốt, Then đều phát hiện thay đổi, không dùng lịch cũ; kết quả danh tính có thể giữ nhưng lịch chờ điều phối. Given một yêu cầu bị từ chối vì lịch hủy, When gửi lại, Then không phát sinh hiện diện đã chốt/lượt/thu/hoàn mới. Cuối (a): **0 hiện diện đã chốt với người/lịch, 0 lượt mới**; phiên làm việc tạm thời có thể vẫn tồn tại để xử lý ngoại lệ, không đồng nghĩa chưa từng có người đến.

Với (b): Given yêu cầu Q-A còn hợp lệ và chưa có kết quả cho SIM-REQ-601, When Q-A chốt/mở lượt thành công, Then có **1 hiện diện đã chốt và 1 lượt mới**, không tạo thu/hoàn. Given cùng SIM-REQ-601 đã có kết quả, When Q-B gửi lại, Then nhận mã đã có hoặc trạng thái xung đột dẫn tới dùng lại kết quả, không tạo cặp thứ hai, không thay chủ thể và không tăng chứng từ. Cả hai quầy kiểm tra danh tính không có nghĩa phải có hai lượt; phạm vi chống trùng là lần tiếp nhận này, không phải mọi lượt của SIM-P-401 trong ngày.

**Bài 5.** Trước hoàn đang giữ **150.000 đồng** tạm ứng thực nhận; số đề nghị hoàn theo chính sách bài là **150.000 đồng**. Sau khi hoàn thành công, thu ròng của giao dịch này là **150.000 − 150.000 = 0 đồng**; bảo hiểm thực nhận vẫn **0 đồng**, không có 350.000 đồng để hoàn. Phần bảo hiểm 350.000 đồng là dự kiến cần được bộ phận có quyền điều chỉnh khi xử lý hủy, không tự ghi thành tiền đã nhận hoặc khoản nợ cuối cùng. Bàn giao tài chính gồm người/lịch đã xác minh, SIM-FIN-801, tham chiếu thu 150.000 đồng, quyết định hủy/chính sách hoàn đủ, trạng thái chờ hoàn và người phụ trách. Chỉ đổi sang “đã hoàn” khi có giao dịch/chứng từ hoàn được xác nhận, liên kết khoản thu gốc và người nhận hoàn phù hợp chính sách. Quầy không tự hứa hoặc thực hiện hoàn. Từ chối cấp quyền xem kết quả chỉ dựa trên biên nhận; chuyển đầu mối xác minh căn cứ đại diện/phạm vi truy cập vì người trả tiền chưa được chứng minh có quyền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao QR và OTP cùng xuất hiện vẫn chưa đủ để kết luận người đang hiện diện là chủ hồ sơ?
2. “Khớp hai thuộc tính” khác gì “xác định duy nhất một hồ sơ đủ căn cứ” khi có hai ứng viên cùng tên/ngày sinh?
3. Một người đã xác minh nhưng lịch bị hủy có bắt buộc bị đổi thành “chưa xác minh” không? Vì sao?
4. Nếu ghi hiện diện thành công nhưng mở lượt lỗi, bộ phận sau cần nhận gì để thử lại không tạo lượt trùng?
5. Vì sao che một phần ngày sinh trên màn hình chưa đủ để thực thi quyền tối thiểu?
6. Một kết quả đã phát hành bị phát hiện liên kết sai người cần giữ dấu vết nào, và quầy tiếp nhận không được tự làm gì?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. QR chỉ tham chiếu lịch, còn OTP chứng minh quyền kiểm soát một kênh tại thời điểm kiểm tra. Mã có thể bị chuyển tiếp và điện thoại có thể dùng chung; vẫn cần phương thức xác minh người hiện diện, đối chiếu hồ sơ/lịch và xử lý mâu thuẫn theo chính sách được chấp nhận.
2. Hai thuộc tính khớp là thông tin đối chiếu, chưa giải quyết được sự mơ hồ giữa hai ứng viên. Khi chưa phân biệt hoặc kết luận được mối quan hệ, phải chuyển rà soát, không chọn bản ghi có lịch hay nhiều giao dịch hơn và không tự gộp.
3. Không bắt buộc. Việc hủy làm thay đổi điều kiện lịch, không tự phủ định bằng chứng danh tính đã đạt; giữ hai kết luận riêng để điều phối xử lý lịch mà không sửa sai trạng thái xác minh.
4. Cần mã lần tiếp nhận ổn định, mã hiện diện đã chốt, chủ thể/lịch, kết luận xác minh, trạng thái “chờ mở lượt”, ngoại lệ và người phụ trách. Bước sau kiểm tra lượt đã có rồi mới dùng lại/tạo theo quyền; thông báo lỗi không phải bằng chứng rằng lần tạo trước chắc chắn chưa xảy ra.
5. Người không có quyền vẫn có thể lấy đầy đủ dữ liệu qua tìm kiếm, xuất hoặc đường dẫn khác nếu chỉ che giao diện. Phải kiểm soát quyền xem/sửa/xuất ở hệ thống, giới hạn dữ liệu trả về và ghi nhận truy cập phù hợp; không dùng tài khoản chung.
6. Giữ phiên bản cũ, nguồn gốc liên kết, lý do sửa, người thực hiện/phê duyệt và liên kết tới bản điều chỉnh/thay thế; kiểm tra các bản sao, thông báo và quyền truy cập. Quầy không tự sửa nội dung, xóa bản cũ hoặc âm thầm đổi mã người trên lượt rồi coi là hoàn tất, vì ảnh hưởng có thể vượt qua màn hình tiếp nhận.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi đầu ra chỉ rõ danh tính, lịch, hiện diện, lượt và tiền; không dùng một cờ thành công cho tất cả.
- [ ] Phép thử cầm đúng mã lịch nhưng sai người không đánh dấu chủ lịch đã đến, không đổi chủ thể lịch và không lộ thông tin ứng viên.
- [ ] Phương thức xác minh nêu rõ thuộc tính, nguồn được chấp nhận và nhánh thay thế; không mặc định QR, OTP hoặc biên nhận là đủ.
- [ ] Nhánh nhiều ứng viên giữ “nghi trùng/chưa kết luận”, có người xử lý và không tự gộp, xóa hoặc tạo mới để né cảnh báo.
- [ ] Kiểm tra lại trạng thái/phiên bản lịch ngay khi chốt; lịch đổi/hủy không được thông qua bằng dữ liệu cũ.
- [ ] Thử quét lặp và hai quầy cùng lần tiếp nhận: số hiện diện đã chốt/lượt không tăng ngoài dự kiến và không khóa mọi lượt hợp lệ khác trong ngày.
- [ ] Lỗi mở lượt giữ hiện diện và mã yêu cầu đã chốt, có trạng thái chờ và người phụ trách phục hồi.
- [ ] Quyền xem/sửa/xuất, nhật ký và màn hình công khai đều hạn chế theo vai trò; người trả tiền không tự có quyền xem kết quả.
- [ ] Tiền dự kiến phân bổ, tiền thực nhận và tiền hoàn có nhãn riêng; ca chính không tự tạo giao dịch tài chính và hủy không đồng nghĩa đã hoàn.
- [ ] Sửa nhầm người có rà soát liên kết lịch/lượt, chỉ định/kết quả, chứng từ, thông báo và quyền truy cập; giữ nguồn gốc/phiên bản/phê duyệt.
- [ ] Các mốc giờ thực tế, miền cấp mã, người thao tác và đầu mối ngoại lệ truy vết được; nhật ký phổ thông không chứa toàn văn giấy tờ hoặc kết quả.
- [ ] Ví dụ/bài tập chỉ dùng dữ liệu giả lập, không đưa ra hướng dẫn y khoa; quy tắc SIM không được trình bày như quy định bắt buộc cho mọi cơ sở.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở kiểm tra khi biên tập. Chúng là tài liệu tham chiếu; các mã, trạng thái và quy tắc SIM trong bài là thiết kế huấn luyện, không phải bộ mã FHIR hoặc hướng dẫn pháp lý áp dụng mặc định.

1. [WHO Collaborating Centre for Patient Safety Solutions — Patient Identification, Volume 1, Solution 2, May 2007](https://www.who.int/docs/default-source/patient-safety/patient-safety-solutions/ps-solution2-patient-identification.pdf). Tra mục Suggested actions để đối chiếu nguyên tắc ít nhất hai yếu tố định danh, ngoại lệ trùng tên/thiếu căn cứ và sự tham gia của người bệnh; không lấy nội dung này làm quy trình chuyên môn của bài.
2. [HL7 FHIR R4 v4.0.1 — Patient](https://hl7.org/fhir/R4/patient.html). Tra Scope and Usage và cấu trúc định danh để phân biệt dữ liệu hành chính của chủ thể với lịch hoặc lần phục vụ.
3. [HL7 FHIR R4 v4.0.1 — Appointment](https://hl7.org/fhir/R4/appointment.html). Tra định nghĩa và vòng đời lịch để phân biệt sự kiện đã đặt với lượt; không mặc định một lịch luôn sinh đúng một lượt.
4. [HL7 FHIR R4 v4.0.1 — Encounter](https://hl7.org/fhir/R4/encounter.html). Tra Scope and Usage, Status Management và Boundaries and Relationships để phân biệt lượt dự kiến, sự kiện đến cơ sở và thời điểm bắt đầu theo chính sách tổ chức.
