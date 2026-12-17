# Đặt lịch theo đoàn mà vẫn có định danh từng người tham gia

> **Trọng tâm bài học:** Điều phối nhiều người qua một đầu mối nhưng vẫn kiểm chứng được đúng người, đúng lịch, đúng suất và đúng phần tiền của từng cá nhân. **Nguyên tắc cốt lõi:** Đoàn chỉ là lớp điều phối; mỗi người có định danh, quyền truy cập, lịch hẹn, quá trình tiếp nhận và trách nhiệm tài chính riêng. Một người rút khỏi đoàn không làm mất hồ sơ của họ; một người vào đoàn không được nhận lịch sử hay kết quả của người khác.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt mã đoàn, mã dòng thành viên và mã hồ sơ người bệnh bằng chuỗi truy vết đến lịch, lượt đến, dịch vụ và phiên bản kết quả.
- Tính số đơn vị còn có thể phân bổ theo từng nguồn lực, bao gồm lịch có sẵn, giữ còn hạn và yêu cầu gửi lại.
- Thiết kế quy tắc thêm, rút hoặc thay người mà không chuyển nhầm lịch sử, suất hoặc tiền cá nhân.
- Lập bảng trách nhiệm, thu, hoàn và công nợ từng bên; đối chiếu được tổng thu ròng của tình huống GR-27-01.
- Xác định trường dữ liệu và hành động mỗi vai trò được phép dùng, tách quyền điều phối khỏi quyền đọc hồ sơ/kết quả.
- Viết tiêu chí nghiệm thu cho xác nhận từng phần, chỗ cuối có cạnh tranh, hồ sơ nghi trùng và hoàn tiền chưa hoàn tất.

## 1. Bài toán nghiệp vụ: một đầu mối điều phối, nhiều người độc lập

Một doanh nghiệp gửi danh sách nhân viên để đặt lịch, một trường học đăng ký theo lớp hoặc một tổ chức tài trợ thanh toán cho nhiều người đều tạo ra nhu cầu **điều phối theo đoàn**. Cơ sở y tế muốn biết đoàn đến khi nào, cần bao nhiêu suất, ai là đầu mối liên hệ và bên nào thanh toán. Tuy nhiên, người nhận dịch vụ vẫn là từng cá nhân, không phải tên doanh nghiệp hay mã đoàn.

Bài này tập trung vào phân tích nghiệp vụ đặt lịch, tiếp nhận, phân bổ suất, thay đổi thành viên và đối soát tiền. Toàn bộ mã định danh, tổ chức, thời gian, dịch vụ, mức giá và giao dịch dưới đây đều là **dữ liệu giả lập phục vụ học tập**, không phải hồ sơ thật, bảng giá thật hoặc quy định thanh toán thực tế. Bài không hướng dẫn chẩn đoán hay điều trị. Những quy tắc quyền hạn và tài chính của ví dụ là chính sách mô phỏng, cần được xác định lại theo bối cảnh triển khai.

## 2. Phân biệt các đối tượng trước khi thiết kế màn hình

Không dùng một bảng “danh sách đoàn” để đồng thời thay cho hồ sơ người bệnh, lịch hẹn và bảng thu tiền.

| Đối tượng | Câu hỏi mà đối tượng trả lời | Không được dùng để thay thế |
|---|---|---|
| Tổ chức điều phối | Đơn vị nào gửi yêu cầu, ai làm đầu mối và phạm vi được giao là gì? | Người bệnh, người đại diện hợp lệ của mọi thành viên hoặc bên bảo hiểm |
| Đợt đặt lịch theo đoàn | Yêu cầu điều phối nào, ngày dự kiến nào, chính sách xác nhận nào? | Một hồ sơ người bệnh chung cho cả đoàn |
| Thành viên đợt đặt lịch | Dòng đăng ký này thuộc ai, đã được xác minh và liên kết hồ sơ chưa? | Định danh người bệnh dùng xuyên các lần đến |
| Hồ sơ người bệnh | Cá nhân nào nhận dịch vụ, các định danh đã được xác minh là gì? | Lịch hẹn hay lượt khám cụ thể |
| Lịch hẹn cá nhân | Người này được hẹn cho dịch vụ, thời gian và nguồn lực nào? | Bằng chứng đã đến, đã thực hiện dịch vụ hoặc đã thanh toán |
| Lượt tiếp nhận/lượt khám | Lần đến thực tế nào đang được quản lý? | Đợt đặt lịch của tổ chức |
| Chỉ định/yêu cầu dịch vụ | Dịch vụ cụ thể nào được yêu cầu cho người này theo quy trình có thẩm quyền? | Một ô đánh dấu tham gia đoàn |
| Kết quả | Kết quả nào thuộc dịch vụ, lượt và người nào; phiên bản nào đang hiệu lực? | Tệp kết quả dùng chung không có định danh từng người |
| Phân bổ trách nhiệm thanh toán | Chi phí của dòng dịch vụ này do những bên nào chịu? | Tiền đã thu hoặc quyền đọc kết quả |

Một người có thể tham gia nhiều đợt đặt lịch của cùng tổ chức hoặc các tổ chức khác nhau. Mã nhân viên chỉ có ý nghĩa trong phạm vi tổ chức cấp mã, có thể đổi hoặc được cấp lại. Họ tên, số thứ tự trên bảng tính và số điện thoại của điều phối viên cũng không phải khóa định danh duy nhất của người bệnh.

Theo [HL7 FHIR R4 Patient](https://hl7.org/fhir/R4/patient.html), tài nguyên Patient tập trung vào thông tin hành chính và nhân khẩu học của người nhận dịch vụ. Sự tách biệt giữa thông tin “ai” và từng lần đặt lịch giúp mô hình tránh đồng nhất danh sách nhân sự với hồ sơ người bệnh.

### Chuỗi mã cần nhìn thấy trong truy vết

Ví dụ:

```text
Đợt đoàn:      GR-27-01
Dòng thành viên: GM-003, thuộc GR-27-01
Hồ sơ người:  P-103, đã được xác minh
Lịch hẹn:     AP-303, tham chiếu P-103
Lượt đến:     EN-303, được tạo khi tiếp nhận thực tế
Dịch vụ:      SV-303, thuộc P-103 và EN-303
Kết quả:      RS-303 phiên bản 1, sau đó phiên bản 2 nếu có điều chỉnh
```

`GM-003` định danh một dòng đăng ký của đợt, không phản ánh vị trí hiện tại trong bảng danh sách và không phải mã hồ sơ người bệnh. Nếu chưa xác minh được người nhận dịch vụ thì không được “điền tạm” hồ sơ của một người trùng tên để hoàn tất danh sách. Nếu người đó rời đoàn, hồ sơ `P-103` và các hồ sơ nghiệp vụ phát sinh hợp lệ vẫn tồn tại theo chính sách lưu trữ.

## 3. Chọn cách tổ chức lịch nhưng giữ được mức cá nhân

### 3.1. Đoàn chỉ là nhóm điều phối

Đây là phương án dùng trong bài: một đợt đoàn liên kết nhiều lịch hẹn cá nhân. Mỗi người có thể nhận giờ khác nhau, dịch vụ khác nhau hoặc phản hồi khác nhau. Đầu mối có một màn hình tổng hợp nhưng không được cập nhật một trạng thái chung để ghi đè toàn bộ lịch cá nhân.

Ví dụ, đoàn xin đến trong buổi sáng không có nghĩa mọi người đều được hẹn lúc 08:00. Hệ thống có thể xếp người thứ nhất lúc 08:00, người thứ hai lúc 08:20 và người thứ ba vào ngày khác nếu họ đồng ý. Số lượng thành viên và số lượng lịch cũng không nhất thiết bằng nhau: một người có thể có hai lịch cho hai dịch vụ cần nguồn lực khác nhau.

### 3.2. Một phiên có nhiều người tham gia

Nếu một hoạt động thực sự cho phép nhiều người dùng chung một phiên, hệ thống vẫn phải xác định được từng người tham gia, trạng thái phản hồi và số chỗ tiêu thụ. Đừng biến danh sách tên thành một chuỗi văn bản trong ghi chú của phiên.

[HL7 FHIR R4 Slot](https://hl7.org/fhir/R4/slot.html) mô tả trường hợp một slot có thể được phân bổ cho nhiều lịch theo giới hạn số chỗ. Đây không phải mặc định “mọi đoàn chỉ chiếm một suất”. Cách đếm phải xuất phát từ năng lực thực tế và quy tắc của nguồn lực.

### 3.3. Chốt phạm vi với bên vận hành

BA cần xác định rõ:

1. Đang giữ một khoảng đến tập trung hay giữ cả các nguồn lực phục vụ bên trong?
2. Một người cần một hay nhiều đơn vị năng lực ở mỗi công đoạn?
3. Xác nhận toàn đoàn một lần hay được xác nhận từng phần?
4. Người tham gia tự xác nhận, hay có người được ủy quyền đặt lịch trong phạm vi cụ thể?
5. Có cho phép cùng người sử dụng một lịch có sẵn cho đợt đoàn này không?
6. Mức giá và bên tài trợ gắn với người, dòng dịch vụ hay điều kiện tối thiểu của cả đoàn?

Không hứa hoàn tất cả gói dịch vụ chỉ vì đã giữ đủ chỗ ở bàn tiếp nhận. Nếu một gói cần ba nguồn lực, năng lực của cả ba phải được tính trong kế hoạch phù hợp.

## 4. Mô hình dữ liệu nghiệp vụ tối thiểu

Các tên dưới đây là mô hình học tập, **không phải tài nguyên FHIR mới hay cấu trúc bắt buộc của một tiêu chuẩn**.

```mermaid
erDiagram
    ORGANIZER ||--o{ GROUP_BOOKING : dieu_phoi
    GROUP_BOOKING ||--o{ GROUP_MEMBER : gom
    PATIENT |o--o{ GROUP_MEMBER : duoc_xac_minh_cho
    GROUP_MEMBER ||--o{ BOOKING_LINK : lien_ket
    APPOINTMENT ||--o{ BOOKING_LINK : duoc_su_dung
    PATIENT ||--o{ APPOINTMENT : co
    APPOINTMENT ||--o{ CAPACITY_ALLOCATION : chiem_suat
    SLOT ||--o{ CAPACITY_ALLOCATION : gioi_han
    GROUP_MEMBER ||--o{ PAYER_ALLOCATION : co_thoa_thuan
    SERVICE_LINE ||--o{ PAYER_ALLOCATION : phan_bo
```

Trong sơ đồ, một thành viên có thể chưa được liên kết hồ sơ khi còn ở bước xác minh. Trước khi xác nhận lịch cá nhân trong chính sách mô phỏng của bài, liên kết này phải được xác minh. Quan hệ lịch với lượt đến, chỉ định và kết quả được quản lý riêng, không suy ra tự động từ tư cách thành viên.

| Nhóm dữ liệu | Trường quan trọng | Điểm kiểm soát |
|---|---|---|
| `GroupBooking` | Mã đợt, tổ chức, đầu mối, cửa sổ mong muốn, cơ sở, chính sách xác nhận, phiên bản danh sách | Đầu mối không mặc nhiên có quyền đại diện hoặc đọc kết quả |
| `GroupMember` | Mã dòng ổn định, mã nhân sự trong tổ chức nếu cần, nguồn đăng ký, trạng thái xác minh, tham chiếu người đã xác minh | Không dùng số thứ tự dòng làm khóa vì danh sách có thể sắp xếp lại |
| `BookingLink` | Mã thành viên, mã lịch, thời điểm liên kết, phạm vi và bằng chứng cho phép liên kết | Tách việc đưa lịch vào đoàn khỏi việc tạo lịch mới |
| `Appointment` | Mã lịch, người nhận dịch vụ, dịch vụ, thời điểm bắt đầu/kết thúc, nguồn lực, trạng thái, phiên bản | Không gộp tất cả thành viên vào một người nhận giả |
| `CapacityAllocation` | Slot, lịch, số đơn vị, trạng thái giữ/xác nhận, hạn giữ | Chỉ một phân bổ đang hiệu lực cho cùng phần đặt chỗ; chuyển giữ sang xác nhận không cộng thêm lần nữa |
| `PayerAllocation` | Dòng dịch vụ, bên chịu, số tiền, cơ sở thỏa thuận, phiên bản, trạng thái phê duyệt | Trách nhiệm phải trả khác với số tiền đã thu |
| Bằng chứng quyền hạn | Chủ thể, người được phép, hành động, phạm vi dữ liệu, mục đích, hiệu lực, căn cứ | Tách quyền đặt lịch, quyền sửa lịch và quyền nhận kết quả |
| Lịch sử thay đổi | Người thực hiện, thời điểm, hành động, đối tượng, trước/sau, lý do và liên kết giao dịch | Không ghi cả bảng dữ liệu nhạy cảm vào nhật ký thông thường |

### Quy tắc về dòng danh sách

Một lần nhập lại bảng tính phải cập nhật đúng dòng bằng mã ổn định hoặc đánh dấu cần đối chiếu; không được tạo thành viên mới chỉ vì thứ tự dòng đổi. Nếu cùng một người xuất hiện hai lần trong cùng một đợt, hệ thống phải phát hiện để người có quyền xử lý. Không loại trùng chỉ dựa vào họ tên. Hai người trùng tên có thể là hai cá nhân khác nhau; một người đổi tên vẫn có thể là cùng cá nhân.

## 5. Luồng từ yêu cầu đoàn đến lịch cá nhân

```mermaid
flowchart TD
    A["Nhận yêu cầu điều phối"] --> B["Xác định quyền hạn, phạm vi dữ liệu và bên thanh toán"]
    B --> C["Nhập danh sách có mã dòng ổn định"]
    C --> D["Xác minh từng người và kiểm tra dòng trùng"]
    D --> E{"Đủ điều kiện đặt?"}
    E -- Chưa --> F["Chờ bổ sung hoặc rà soát riêng"]
    E -- Có --> G["Kiểm tra lịch cá nhân và năng lực nguồn lực"]
    G --> H{"Đã có lịch phù hợp?"}
    H -- Có --> I["Xin phép liên kết và đối chiếu phân bổ tiền"]
    H -- Không --> J["Giữ suất có hạn cho từng lịch"]
    J --> K["Xác nhận theo chính sách đã chọn"]
    I --> L["Thông báo riêng lịch của từng người"]
    K --> L
    L --> M["Tiếp nhận từng người khi thực sự đến"]
    M --> N["Đối soát dịch vụ, khoản phải thu và tiền từng bên"]
```

### Bước 1: tiếp nhận yêu cầu và xác định phạm vi

Ghi nhận đầu mối nào được gửi danh sách, dữ liệu nào được gửi, người nào được thay đổi và ai chịu trách nhiệm xác nhận tài chính. Việc có hợp đồng tài trợ không tự động đồng nghĩa tổ chức được đọc hồ sơ sức khỏe. Nếu người tham gia chưa có kênh liên hệ riêng, cần phương án xác nhận riêng tại cơ sở; không dùng tài khoản chung của đoàn để truy cập hồ sơ từng người.

### Bước 2: tiếp nhận danh sách có kiểm soát

Chỉ thu trường cần thiết cho mục đích đặt lịch và xác minh theo chính sách đã được duyệt. Không yêu cầu điều phối viên gửi tiền sử, kết quả cũ hoặc ảnh giấy tờ hàng loạt chỉ để đủ cột mẫu. Các bước cần bổ sung thông tin cá nhân nên chuyển sang kênh riêng, đúng vai trò và có kiểm soát truy cập.

Kết quả xử lý mỗi dòng phải rõ: hợp lệ, thiếu thông tin, nghi trùng dòng, cần xác minh hồ sơ, đã có lịch hoặc không đủ quyền thực hiện. Khi trả lỗi cho tổ chức, chỉ trả thông tin họ được phép biết. Không gửi tên hồ sơ ứng viên, lịch khám khác hoặc nội dung nhạy cảm để giải thích lỗi.

### Bước 3: định danh từng người

Đối chiếu theo quy trình xác minh danh tính được cơ sở chấp thuận. Mã nhân viên có thể hỗ trợ dò tìm trong bối cảnh tổ chức nhưng không thay thế đối chiếu người nhận dịch vụ. Khi có nhiều hồ sơ ứng viên, đưa vào hàng chờ của nhân sự được phân quyền.

Nếu phát hiện hai hồ sơ thực sự thuộc một người, việc gộp hồ sơ là quy trình riêng: có người có thẩm quyền xem xét, phê duyệt, lưu liên kết định danh cũ và nhật ký trước khi cập nhật tham chiếu. Không để thao tác “xác nhận đoàn” tự gộp hồ sơ. Sau khi gộp phải kiểm tra lại xung đột lịch và phân bổ tiền theo định danh chuẩn vì có thể trước đó hai lịch nằm trên hai hồ sơ khác nhau.

### Bước 4: kiểm tra trùng lịch trước khi chiếm suất

Cần phân biệt ba tình huống:

- **Gửi lại cùng yêu cầu:** trả kết quả đã có theo khóa chống xử lý lặp, không tạo lịch mới.
- **Đã có lịch phù hợp của cùng người:** xin phép liên kết lịch đó với đợt đoàn hoặc để người có quyền quyết định đổi lịch. Không tự hủy lịch cũ hoặc tự chuyển bên trả tiền.
- **Có lịch khác giao nhau:** chuyển xử lý xung đột theo chính sách, chỉ cung cấp thông báo tối thiểu cho điều phối viên. Không đặt thêm với suy nghĩ “đây là đoàn nên được bỏ qua”.

Tổ chức được biết “cần người tham gia xác nhận lại” không đồng nghĩa được biết người đó có lịch gì ở đâu. Xem thêm sự phân biệt lịch dự kiến và phản hồi người tham gia trong [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html); nguồn này cũng cho thấy một lịch có thể dẫn đến lượt thực tế, nhưng không phải bản thân lượt đó.

### Bước 5: giữ và xác nhận theo từng cá nhân

Mỗi giữ chỗ cần chỉ rõ người/dòng đăng ký, nguồn lực, số đơn vị, hạn giữ và tác nhân có quyền xác nhận. Lựa chọn toàn bộ hoặc từng phần phải được hiển thị trước khi người điều phối gửi yêu cầu, không âm thầm xác nhận ba người rồi báo “đoàn đã đặt thành công”.

| Chính sách | Khi chỉ đủ chỗ cho một phần đoàn | Cam kết cần hiển thị |
|---|---|---|
| Toàn bộ hoặc không ai | Không xác nhận một phần; giữ có hạn hoặc giải phóng theo quy tắc | Đoàn chưa được xác nhận; thời điểm hết giữ phải rõ |
| Cho phép từng phần | Xác nhận người đủ điều kiện, đưa người còn lại vào chờ | Danh sách được xác nhận và chưa được xác nhận tách biệt |
| Nhiều đợt nhỏ | Đề xuất chia giờ/ngày, chờ chấp thuận thích hợp | Từng người có giờ riêng; không chỉ gửi giờ xuất phát chung |

Người thao tác thay mặt cần có quyền đặt lịch phù hợp và đáp ứng các điều kiện đặt; không mặc định mọi người đều phải tự bấm xác nhận trong mọi mô hình. Điều quan trọng là căn cứ quyền hạn cụ thể, có hiệu lực và có thể kiểm chứng.

## 6. Đếm đúng năng lực: số người, số lịch và số suất là ba đại lượng

Giả sử slot `S-0800` phục vụ tối đa 6 người trong một đợt DV-G mô phỏng. Mỗi người đã xác nhận chiếm 1 đơn vị. Có 2 đơn vị đã được lịch khác chiếm và 1 đơn vị đang được giữ chưa hết hạn. Số còn có thể phân bổ ngay là:

```text
Còn có thể phân bổ = Năng lực được phép - Đã xác nhận - Giữ còn hiệu lực
                  = 6 - 2 - 1 = 3 đơn vị
```

Không đếm một bản ghi đoàn thành một đơn vị. Cũng không lấy tổng số dòng danh sách làm số suất đã xác nhận: dòng chưa xác minh, đang chờ và bản nhập trùng không được tự động chiếm suất theo chính sách của bài.

Các bất biến cần thể hiện thành quy tắc nghiệm thu:

1. Tổng phân bổ đã xác nhận và giữ còn hiệu lực không vượt năng lực đã được phê duyệt cho từng nguồn lực, từng khoảng thời gian. Ví dụ không cho phép vượt chỗ.
2. Giữ chuyển thành xác nhận giữ nguyên số đơn vị, không đồng thời được tính ở cả hai nhóm.
3. Hủy hoặc hết hạn chỉ giải phóng phần còn hiệu lực của đúng phân bổ, đúng một lần.
4. Một lịch có sẵn được liên kết vào đoàn không tiêu thụ thêm suất chỉ vì có thêm quan hệ đoàn.
5. Người rút khỏi đoàn nhưng vẫn giữ lịch tự trả không làm slot trống. Chỉ bỏ liên kết đoàn là chưa hủy lịch.
6. Khi đổi giờ, chỉ bỏ phân bổ cũ sau khi việc chuyển sang giờ mới đã đáp ứng chính sách; nếu thất bại phải giữ trạng thái cũ nhất quán, không để người có hai lịch hiệu lực ngoài ý muốn.
7. Mọi người đều phải qua kiểm tra xung đột cá nhân, dù suất của cả đoàn đã được dành sẵn.

Phần giữ chỗ và xác nhận phải được bảo vệ trước các yêu cầu đồng thời. Ví dụ, hai điều phối viên cùng nhìn thấy một chỗ trống không thể cùng được báo đặt thành công. BA không cần chọn công nghệ khóa dữ liệu, nhưng phải yêu cầu thao tác kiểm tra và phân bổ có kết quả nhất quán, có phiên bản và có thể thử lại an toàn.

Nếu hệ thống được phép giữ một lượng năng lực cho đoàn chưa có tên, cần một đối tượng **khối năng lực dự trữ** riêng, có chủ thể phê duyệt, hạn và tổng số đơn vị. Khi gán người, phải chuyển đơn vị dự trữ sang phân bổ cá nhân trong cùng cơ chế nhất quán, không cộng thêm lần nữa. Khối dự trữ không phải lịch hẹn của người chưa biết tên và không được dùng để tạo lượt hay kết quả.

## 7. Trạng thái cần độc lập nhưng có thể tổng hợp

Trạng thái đoàn nên là kết quả tổng hợp hoặc trạng thái quy trình điều phối, không phải lệnh ép tất cả thành viên về cùng trạng thái.

| Tầng | Trạng thái nghiệp vụ minh họa | Ý nghĩa |
|---|---|---|
| Đoàn | Nháp, đang xử lý, xác nhận một phần, đã chốt kế hoạch, đóng điều phối | Chỉ cho biết tiến độ điều phối theo phiên bản danh sách |
| Thành viên | Chờ xác minh, đủ điều kiện đặt, chờ suất, có lịch, rút khỏi đợt | Không chứng minh đã đến hoặc đã dùng dịch vụ |
| Phân bổ suất | Giữ có hạn, đã xác nhận, hết hạn, đã giải phóng | Cơ sở đếm năng lực tại một thời điểm |
| Lịch cá nhân | Đề xuất, chờ phản hồi, đã đặt, đã đến, đã hủy, không đến | Theo quy trình lịch và tiếp nhận của cơ sở |
| Tài chính | Dự toán, tạm thu, phát sinh phải thu, đã thu, đang hoàn, đã hoàn | Phải theo từng dòng và từng bên, không nén vào một cột “đã trả” |

Đây là tên trạng thái minh họa, không phải ánh xạ mặc định sang mã chuẩn trao đổi. Khi tích hợp, phải định nghĩa ánh xạ cho đúng phiên bản và hồ sơ triển khai đã chọn.

Ví dụ, “đã chốt kế hoạch” có thể gồm bốn người có lịch và một người đã rút được xử lý xong. Vì vậy báo cáo phải nêu cả mẫu số và phiên bản: “4 người có lịch trong danh sách hiệu lực gồm 4 người; 1 người đã rút còn lưu trong lịch sử”. Không báo đơn giản “4/5 thất bại” sau khi yêu cầu đã thay đổi hợp lệ.

## 8. Thêm, bớt, thay người và thay đầu mối

### 8.1. Thêm thành viên

Thành viên mới phải được cấp mã dòng riêng, xác minh, kiểm tra lịch, kiểm tra điều kiện tài trợ và chiếm suất như một yêu cầu mới. Chỉ vì họ thay một người khác không có nghĩa được kế thừa lịch sử, kết quả hoặc hóa đơn của người đó.

Nếu không còn chỗ, đặt vào chờ hoặc đề xuất khung khác. Không ghi đè mã hồ sơ trên lịch của người cũ để “đổi người cho nhanh”.

### 8.2. Bớt thành viên

Cần hỏi và ghi nhận rõ đây là:

- Rút khỏi tài trợ nhưng vẫn đến theo lịch cá nhân.
- Rời đợt đoàn và đổi sang ngày khác.
- Hủy hẳn lịch chưa thực hiện.
- Đã đến hoặc đã có phần dịch vụ thực hiện, chỉ hủy phần còn lại nếu được phép.

Mỗi trường hợp tác động khác nhau đến slot, liên hệ nhắc hẹn và tiền. Không dùng một nút “xóa khỏi danh sách” cho tất cả.

### 8.3. Thay người

Biểu diễn thành hai thay đổi có liên kết: người cũ rút/hủy theo điều kiện của họ, người mới được thêm và đi qua kiểm tra riêng. Một giao dịch thay thế chỉ được coi là hoàn tất khi cả hai vế có kết quả rõ; nếu không thể bảo đảm giao dịch đồng thời thì phải có trạng thái trung gian và phương án bù trừ được duyệt.

Không chuyển biên nhận của người cũ sang người mới chỉ bằng sửa tên. Tiền tổ chức đã tạm ứng có thể được phân bổ lại nếu hợp đồng và phê duyệt cho phép, nhưng vẫn phải lưu vết rút phân bổ cũ và cấp phân bổ mới. Tiền cá nhân của người cũ không tự trở thành tiền người mới.

### 8.4. Thay đầu mối điều phối

Thu hồi quyền đầu mối cũ theo phạm vi đã cấp, cấp quyền cho người mới theo quy trình xác thực và phê duyệt. Không đưa mật khẩu tài khoản cũ cho người mới. Đổi đầu mối không thay đổi chủ thể người bệnh, nghĩa vụ tài chính đã chốt hoặc lịch đã được xác nhận; những thay đổi đó cần nghiệp vụ riêng.

## 9. Quyền truy cập và dữ liệu tối thiểu theo vai trò

Quyền đặt lịch, quyền sửa lịch, quyền biết trạng thái tham gia, quyền thanh toán và quyền nhận kết quả phải được tách riêng. Quyền còn phụ thuộc quan hệ với người tham gia, mục đích, cơ sở phục vụ và thời hạn, không chỉ phụ thuộc tên vai trò.

| Vai trò | Phạm vi tối thiểu trong ví dụ | Không tự động được phép |
|---|---|---|
| Điều phối viên của tổ chức | Mã thành viên của tổ chức, thông tin nhận diện tối thiểu đã được phép, lịch đoàn cần điều phối, trạng thái “cần liên hệ riêng”, số liệu tổng hợp | Xem lịch khác, hồ sơ sức khỏe, lý do nhạy cảm, kết quả cá nhân hoặc lịch sử thanh toán ngoài phạm vi tổ chức |
| Người tham gia | Lịch và dữ liệu của bản thân, phần chi phí mình chịu, kênh sửa thông tin và phản hồi | Xem danh sách chi tiết, chi phí và kết quả của người cùng đoàn |
| Nhân viên đặt lịch/tiếp nhận | Thông tin cần đối chiếu đúng người, lịch và trạng thái cần thiết trong phạm vi công việc | Tải hồ sơ toàn đoàn chỉ vì đang mở màn hình đặt lịch |
| Bộ phận tài chính | Dòng dịch vụ và định danh cần đối soát, bên chịu tiền, khoản thu/hoàn và chứng từ phù hợp | Xem toàn bộ nội dung kết quả chỉ để xác nhận đã thanh toán |
| Người phụ trách xác minh hồ sơ | Dữ liệu cần xử lý hồ sơ nghi trùng theo quyền được cấp | Tự mở quyền cho tổ chức hoặc tự phê duyệt mọi trường hợp gộp |
| Nhân sự cung ứng dịch vụ có thẩm quyền | Hồ sơ từng người trong phạm vi nhiệm vụ được giao | Gửi kết quả cả đoàn cho đầu mối ngoài quy trình phát hành |

[HL7 FHIR R4 Consent](https://hl7.org/fhir/R4/consent.html) mô tả lựa chọn cho phép hoặc từ chối theo bên nhận, hành động, mục đích và thời gian trong một bối cảnh chính sách. Bài dùng tư duy phân định phạm vi này để tách quyền điều phối khỏi quyền chia sẻ dữ liệu, không coi một tài nguyên kỹ thuật là bằng chứng tự động đáp ứng mọi yêu cầu pháp lý.

Các biện pháp cần thể hiện trong thiết kế:

- Thông báo nhắc hẹn gửi riêng từng người, không đính kèm danh sách toàn đoàn; nội dung dùng tối thiểu thông tin cần thiết.
- Mã tra cứu hoặc QR cá nhân là mã ngẫu nhiên, có phạm vi sử dụng và kiểm soát phù hợp; không nhúng toàn bộ định danh hay kết quả. Biết mã không mặc nhiên được quyền đọc hồ sơ.
- Danh sách xuất cho tổ chức chỉ gồm trường đã được phép; quyền xuất phải được kiểm tra riêng, có lưu dấu.
- Khi một người thu hồi quyền điều phối, đánh giá và ngừng truy cập tương lai trong phạm vi bị thu hồi. Lịch đã xác nhận, chứng từ và nhật ký không bị xóa tùy tiện; việc tiếp tục lịch hoặc tài trợ phải được xử lý riêng theo chính sách.
- Người đại diện có thẩm quyền được kiểm tra theo từng người và phạm vi cụ thể. Chức danh trưởng đoàn không chứng minh tư cách đại diện của mọi thành viên.

## 10. Tách giá dự kiến, trách nhiệm phải trả và tiền đã nhận

Đặt lịch theo đoàn thường tạo ảo giác rằng “đơn vị đã trả tiền” đồng nghĩa mọi dòng dịch vụ của mọi người đều đã được thanh toán. Cần theo dõi ít nhất ba lớp:

1. **Giá và điều kiện dự kiến:** dịch vụ nào, phiên bản bảng giá/thỏa thuận nào, điều kiện số lượng nào.
2. **Khoản phải thu và phân bổ trách nhiệm:** sau khi đủ điều kiện ghi nhận theo quy trình, từng bên chịu bao nhiêu trên từng dòng dịch vụ.
3. **Dòng tiền:** đã nhận từ ai, đang tạm giữ cho ai, phân bổ cho dòng nào và đã hoàn cho ai.

Các phép đối chiếu cơ bản của mô hình:

```text
Phí thuần được ghi nhận của một dòng
  = Phí gốc - Giảm trừ hợp lệ - Điều chỉnh giảm hợp lệ
  = Tổng trách nhiệm được chấp nhận của các bên

Tiền thu ròng của một bên = Tiền đã nhận từ bên đó - Tiền đã hoàn cho bên đó

Công nợ còn phải thu của bên đó
  = Trách nhiệm của bên đó - Tiền thu ròng đã phân bổ cho trách nhiệm ấy
```

Khoản tạm ứng chưa phân bổ hoặc tiền thu thừa phải theo dõi riêng. Không áp dụng công thức công nợ để biến khoản này thành doanh thu hoặc tự bù sang người khác.

### Quy tắc phân bổ cần chốt

- Tài trợ của doanh nghiệp không phải bảo hiểm. Nếu có bên bảo hiểm, cần xác minh điều kiện và cơ sở chấp nhận riêng; số đang chờ xác minh không được trình bày như số đã được bảo hiểm thanh toán.
- Khi cùng một dòng có nhiều bên chịu, phải chỉ rõ thứ tự/phương pháp phân bổ và giới hạn, không để cả doanh nghiệp và bảo hiểm cùng nhận toàn bộ chi phí đó.
- Thay đổi số lượng đoàn không được tự hồi tố giá đã chốt cho các cá nhân khác. Nếu giá phụ thuộc số lượng, phải có phiên bản thỏa thuận, phê duyệt và thông báo thích hợp trước điều chỉnh.
- Hủy sau tạm thu phải xác định khoản nào còn được thu, khoản nào được hoàn, ai nhận hoàn và chứng từ điều chỉnh nào phát sinh. Không xóa dòng thanh toán cũ để làm bảng trông “sạch”.
- Báo cáo công nợ cho tổ chức chỉ chứa dữ liệu cần thiết để kiểm chứng phần tổ chức chịu, không tự kèm kết quả cá nhân.

## 11. Sản phẩm mẫu: đặt lịch và đối soát GR-27-01

### 11.1. Dữ kiện giả lập

Tổ chức `ORG-A` nhờ cơ sở mô phỏng `CS-M` điều phối một đợt ngày **15/03/2027**, múi giờ **Asia/Ho_Chi_Minh**. Đợt DV-G từ **08:00 đến 08:30** có năng lực đã phê duyệt là **6 người**, mỗi người dùng **1 đơn vị**. Trong tình huống đơn giản này, đây là nguồn lực cần kiểm soát của dịch vụ DV-G; không suy diễn rằng một chỗ DV-G bảo đảm mọi nguồn lực của các dịch vụ khác.

Chính sách mô phỏng:

- Cho phép xác nhận từng phần; chỉ giữ suất sau khi đã xác minh người và đủ quyền đặt.
- Giữ có hạn 10 phút; thời hạn hiển thị theo thời gian máy chủ. Không cho phép vượt chỗ.
- Các người dưới đây đã có căn cứ đặt thay và liên kết lịch phù hợp sau khi xác minh; quyền ấy không bao gồm nhận kết quả.
- Giá dự kiến DV-G: **600.000 đồng/người**. Khi đủ điều kiện ghi nhận dịch vụ, ORG-A chịu **400.000 đồng**, cá nhân chịu **200.000 đồng**, bên bảo hiểm chịu **0 đồng** trong ca này.
- Lịch hẹn không tự tạo khoản doanh thu. Tiền trả trước là tạm thu cho đến khi được phân bổ theo nghiệp vụ tài chính.
- Hủy toàn bộ trước khi thực hiện DV-G được hoàn toàn bộ tiền đã tạm thu của dòng đó, không có phí hủy trong ví dụ này.

Lúc tiếp nhận yêu cầu đã có hai lịch chiếm suất: `AP-202` của `P-102` và `AP-X` của một người ngoài đoàn. `AP-202` chưa thu tiền; ban đầu dự kiến cá nhân tự trả 600.000 đồng.

| Mã thành viên | Người/hồ sơ sau xác minh | Tình trạng ban đầu | Cách xử lý |
|---|---|---|---|
| GM-001 | P-101 | Chưa có lịch | Tạo lịch AP-301 nếu còn chỗ |
| GM-002 | P-102 | Đã có AP-202 cho đúng DV-G và đúng giờ | Xác nhận quyền liên kết, dùng lại lịch có sẵn; không tạo lịch thứ hai |
| GM-003 | Chưa xác định chắc chắn; có hai hồ sơ ứng viên | Cần rà soát hồ sơ | Không xác nhận lịch, không chiếm suất trong chính sách này |
| GM-004 | P-104 | Chưa có lịch | Tạo AP-304 nếu còn chỗ |

Một dòng nhập lặp của GM-001 được nhận diện là gửi lại cùng dữ liệu, không tạo thêm người hoặc thêm suất.

### 11.2. Diễn biến suất và định danh

| Mốc | Thay đổi | Tổng đơn vị đã xác nhận | Giữ còn hiệu lực | Còn có thể phân bổ |
|---|---|---:|---:|---:|
| T0 | AP-202 và AP-X đã có | 2 | 0 | 4 |
| T1 | Giữ cho P-101 và P-104; GM-003 chờ xác minh | 2 | 2 | 2 |
| T2 | Xác nhận AP-301 và AP-304; liên kết AP-202 vào đoàn | 4 | 0 | 2 |
| T3 | GM-003 đã được xác minh, giữ 1 đơn vị cho P-103 | 4 | 1 | 1 |
| T4 | Xác nhận AP-303 cho P-103 | 5 | 0 | 1 |
| T5 | Thêm GM-005/P-105, giữ rồi xác nhận AP-305 | 6 | 0 | 0 |
| T6 | P-104 hủy AP-304 trước dịch vụ, giải phóng 1 đơn vị | 5 | 0 | 1 |

Tổng số ở bảng tính cả `AP-X` ngoài đoàn. Vì vậy tại T5 đoàn có **5 người có lịch**, không phải 6. Tại T6 đoàn còn **4 người có lịch**, người ngoài đoàn vẫn chiếm 1 đơn vị.

Đối với GM-003, người có thẩm quyền xác minh rằng hai hồ sơ ứng viên thực sự là hồ sơ trùng của cùng người giả lập. Sau phê duyệt gộp, định danh chuẩn là `P-103`; liên kết cũ, lý do và người phê duyệt được lưu. Hệ thống kiểm tra lại lịch của cả định danh cũ và chuẩn trước khi tạo `AP-303`; trong ca này không phát hiện lịch giao nhau. Nếu chưa đủ bằng chứng gộp, GM-003 phải tiếp tục chờ và T3 chưa được xảy ra.

Đối với P-102, chỉ sau khi có phê duyệt về liên kết và tài trợ, phần dự kiến cá nhân chịu trên AP-202 mới được điều chỉnh từ 600.000 xuống 200.000 đồng và ORG-A nhận phần 400.000 đồng. Phiên bản cũ còn trong lịch sử; không tạo phí DV-G thứ hai. Nếu không được phép đổi bên trả, lịch có sẵn không được tự áp dụng mức tài trợ của đoàn.

Tại T5, yêu cầu thêm một người khác phải bị từ chối xác nhận ngay hoặc chuyển chờ theo chính sách, dù người đó thuộc cùng ORG-A. Sau T6, người đang chờ cũng chỉ được nhận chỗ qua quy trình kiểm tra và xác nhận riêng, không tự động kế thừa AP-304.

### 11.3. Thu trước, hủy và đối soát từng bên

Sau T5, năm người của đoàn đều đã hoàn tất tạm thu theo kế hoạch:

| Bên nộp tiền | Cách tính | Tiền đã nhận |
|---|---|---:|
| ORG-A | 5 × 400.000 | 2.000.000 |
| Năm cá nhân | 5 × 200.000 | 1.000.000 |
| Bảo hiểm | Không tham gia ca này | 0 |
| **Tổng** | 5 × 600.000 | **3.000.000** |

P-104 hủy trước thực hiện theo T6. Khoản tạm thu cho P-104 là 600.000 đồng, gồm 400.000 của ORG-A và 200.000 của P-104. Quy trình tạo yêu cầu hoàn gắn đúng người nộp, đúng chứng từ gốc. Trong lúc mới duyệt hoàn nhưng chưa chuyển tiền, báo cáo phải ghi **đang hoàn**, không ghi đã hoàn.

Giả sử cả hai khoản hoàn đã thực hiện thành công và đối soát; bốn người còn lại đã thực hiện DV-G, đủ điều kiện ghi nhận phí theo quy tắc mô phỏng:

| Bên | Trách nhiệm cuối cùng | Tiền đã nhận | Đã hoàn | Thu ròng phân bổ | Còn phải thu |
|---|---:|---:|---:|---:|---:|
| ORG-A | 1.600.000 | 2.000.000 | 400.000 | 1.600.000 | 0 |
| Bốn người đã thực hiện DV-G | 800.000 | 800.000 | 0 | 800.000 | 0 |
| P-104 đã hủy | 0 | 200.000 | 200.000 | 0 | 0 |
| Bảo hiểm | 0 | 0 | 0 | 0 | 0 |
| **Tổng** | **2.400.000** | **3.000.000** | **600.000** | **2.400.000** | **0** |

Dòng AP-X không thuộc tài chính của đoàn, không được đưa vào tổng trên. P-102 chỉ có một lần cung ứng DV-G, một phí 600.000 đồng và hai phần trách nhiệm 400.000/200.000, dù lịch được tạo trước khi liên kết vào đoàn.

Không được giữ 200.000 đồng của P-104 để trả cho người mới nếu chưa có căn cứ và sự chấp thuận phù hợp. Cũng không hoàn đủ 600.000 đồng về tài khoản điều phối viên chỉ vì họ là người yêu cầu hủy.

### 11.4. Tiếp nhận và kết quả vẫn thuộc từng người

P-101, P-102, P-103 và P-105 đến theo lịch riêng và được đối chiếu riêng; mỗi lượt thực tế có định danh tương ứng. Không đánh dấu “đã đến” cho cả đoàn khi mới có xe của tổ chức xuất hiện. Người không đến phải giữ trạng thái đúng thực tế, không được tạo kết quả hay xác nhận cung ứng chỉ để khớp số tiền.

Giả sử kết quả `RS-303` của P-103 cần điều chỉnh một thông tin hành chính. Quy trình có thẩm quyền tạo phiên bản 2, ghi lý do, người sửa và liên kết phiên bản 1; không ghi đè mất dấu. Việc phát hành lại kiểm tra đúng người nhận và quyền truy cập. ORG-A không được nhận phiên bản nào chỉ vì thanh toán 400.000 đồng. Liên kết đoàn không được dùng làm khóa để cập nhật hàng loạt kết quả cho mọi thành viên.

### 11.5. Bộ đầu ra bàn giao và tiêu chí nghiệm thu

Bộ đầu ra của ca gồm bảng liên kết thành viên–người–lịch, sổ suất theo mốc T0–T6, bảng đối soát từng bên ở mục 11.3 và lịch sử phiên bản `RS-303`. Bảng dưới chốt **sổ suất tại T6, sau hủy nhưng trước khi bốn người còn lại thực hiện DV-G**; không cộng lại cùng lịch ở cả cấp người và cấp đoàn.

| Đối tượng | Liên kết lịch giữ lại trong lịch sử | Đơn vị xác nhận còn hiệu lực tại T6 | Kết luận |
|---|---|---:|---|
| GM-001 / P-101 | AP-301 | 1 | Dòng nhập lại không tạo thêm phân bổ |
| GM-002 / P-102 | AP-202 | 1 | Liên kết lịch có sẵn, không đếm hai lần |
| GM-003 / P-103 | AP-303 | 1 | Đã xác minh và gộp có phê duyệt trước khi xác nhận |
| GM-004 / P-104 | AP-304 | 0 | Đã hủy, lịch sử và chứng từ hoàn vẫn còn |
| GM-005 / P-105 | AP-305 | 1 | Được kiểm tra riêng khi thêm vào đoàn |
| Người ngoài đoàn | AP-X | 1 | Vẫn tính công suất nhưng không tính tiền vào GR-27-01 |
| **Tổng** | **5 lịch còn chiếm suất** | **5** | **Giữ còn hiệu lực = 0; còn phân bổ = 6 − 5 − 0 = 1** |

Các tiêu chí sau là sản phẩm yêu cầu nghiệp vụ có thể dùng để nghiệm thu, không phải chỉ lời mô tả màn hình:

| Mã | Given — điều kiện | When — hành động | Then — kết quả quan sát được |
|---|---|---|---|
| GR-AC01 | GM-001 đã có dòng đăng ký và kết quả xử lý | Gửi lại đúng mã yêu cầu, cùng nội dung | Trả kết quả cũ, không thêm thành viên, lịch, suất hay giao dịch tiền |
| GR-AC02 | P-102 có AP-202 phù hợp; quyền liên kết và tài trợ đã được phê duyệt | Đưa GM-002 vào đoàn | Giữ AP-202 và 1 đơn vị; lưu phiên bản phân bổ 400.000/200.000, không tạo phí thứ hai |
| GR-AC03 | GM-003 còn hai hồ sơ ứng viên chưa có quyết định gộp | Yêu cầu xác nhận cả đoàn | GM-003 tiếp tục chờ, không chiếm suất; điều phối viên không nhận danh sách hồ sơ ứng viên |
| GR-AC04 | Sau phê duyệt gộp thành P-103 | Tạo AP-303 | Kiểm tra lịch của các định danh liên quan trước; lưu liên kết cũ và quyết định, không bỏ qua xung đột |
| GR-AC05 | T5 có 6 xác nhận gồm AP-X và không có giữ hiệu lực | Thêm người thứ sáu của đoàn | Không xác nhận vượt chỗ; trả chờ/không còn chỗ, không chuyển quyền sở hữu lịch của người khác |
| GR-AC06 | AP-304 được hủy trước cung ứng; đã tạm thu 400.000 từ ORG-A và 200.000 từ P-104 | Xử lý hủy và gửi lại cùng yêu cầu | Chỉ giải phóng 1 đơn vị một lần; tạo nghĩa vụ hoàn đúng hai bên, không ghi đã hoàn khi chưa đối soát |
| GR-AC07 | Hai khoản hoàn thành công và bốn người còn lại đủ điều kiện ghi nhận phí | Chốt đối soát GR-27-01 | Tổng nhận 3.000.000 − hoàn 600.000 = thu ròng 2.400.000; ORG-A 1.600.000, cá nhân 800.000, bảo hiểm 0, còn phải thu 0 |
| GR-AC08 | Đầu mối chỉ có quyền điều phối, ORG-A đã trả phần tài trợ | Yêu cầu tải RS-303 phiên bản 2 | Từ chối nội dung kết quả; ghi sự kiện truy cập, không dùng hợp đồng tài trợ làm quyền đọc hồ sơ |

### 11.6. Vì sao chọn các điểm thiết kế này?

1. **Tách mã dòng khỏi mã người và mã lịch:** danh sách có thể nhập lại, đổi thứ tự hoặc rút người mà không mất định danh xuyên lần đến; nhờ đó truy được GM-003 đến P-103 và lịch sử gộp mà không lấy đoàn làm hồ sơ chung.
2. **Tách liên kết lịch khỏi phân bổ suất:** AP-202 đã tiêu thụ 1 đơn vị trước khi vào đoàn. Nếu việc liên kết cũng tạo phân bổ mới, T2 sẽ sai thành 5 thay vì 4 xác nhận và chặn nhầm người tiếp theo.
3. **Tách sự kiện hủy, hoàn và ghi nhận phí:** chỗ có thể được giải phóng trong khi tiền còn đang hoàn. Lưu các trạng thái riêng giúp tài chính theo dõi đúng người nhận hoàn, không che khoản chờ bằng số thu ròng giả.
4. **Tách quyền điều phối khỏi quyền kết quả:** mục đích sắp xếp người đến và kiểm tra phần tài trợ không cần nội dung hồ sơ sức khỏe. Việc phát hành `RS-303` phiên bản 2 vẫn phải kiểm tra người nhận riêng, dù ORG-A đã thanh toán.

Nhánh biên quan trọng là **chưa xác minh được GM-003**: dừng riêng dòng đó và tiếp tục những người đủ điều kiện theo chính sách từng phần, không tự gộp để đủ quân số. Nhánh khác là **hoàn P-104 chưa thành công**: suất đã giải phóng không chứng minh tiền đã trả; giữ khoản đang hoàn và đối soát lại giao dịch gốc, không tạo yêu cầu hoàn mới vô điều kiện.

## 12. Xử lý sự cố và cạnh tranh dữ liệu

| Tình huống | Kết quả nghiệp vụ cần đạt | Bằng chứng cần có |
|---|---|---|
| Điều phối viên bấm gửi hai lần hoặc hệ thống gửi lại sau mất kết nối | Không tạo thêm thành viên, lịch, khoản thu hoặc hoàn tiền | Mã yêu cầu chống xử lý lặp; kết quả trả lại khớp giao dịch gốc |
| Hai người đồng thời giành chỗ cuối | Chỉ một yêu cầu được xác nhận; yêu cầu kia nhận trạng thái chờ hoặc không còn chỗ | Phân bổ cuối và phản hồi của cả hai yêu cầu |
| Giữ chỗ hết hạn đúng lúc đang xác nhận | Một kết quả nhất quán: xác nhận hợp lệ hoặc hết hạn; không vừa giải phóng vừa báo thành công | Thời gian máy chủ, phiên bản, nhật ký chuyển trạng thái |
| Nhập lại danh sách cũ sau khi một người đã rút | Không tự phục hồi người đã rút hoặc hủy thay đổi mới | Phiên bản danh sách và báo xung đột cần quyết định |
| Hủy AP-304 thành công nhưng hoàn tiền chưa thành công | Slot đã giải phóng theo quy tắc; tiền còn trạng thái đang hoàn để theo dõi riêng | Mã hủy lịch, mã yêu cầu hoàn, trạng thái đối soát |
| Cổng thu tiền báo không rõ thành công/thất bại | Tra cứu và đối soát giao dịch gốc trước khi thu lại | Mã giao dịch ngoài, số tiền, bên nộp, kết quả xác minh |
| Người có hồ sơ nghi trùng xuất hiện ở quầy | Không cho mượn hồ sơ người khác; chuyển người có quyền xác minh | Hồ sơ rà soát và quyết định có thẩm quyền |
| Đầu mối bị thu hồi quyền nhưng còn mở trang danh sách | Kiểm tra quyền ở thao tác đọc/xuất/sửa tiếp theo, không chỉ khi đăng nhập | Kết quả từ chối đúng phạm vi và nhật ký truy cập |

Đặc biệt, “gửi lại an toàn” không chỉ áp dụng cho tạo lịch. Cả hủy, giải phóng suất, thu tiền, hoàn tiền và nhập lại danh sách đều phải tránh thực hiện tác động nhiều lần.

## 13. Nhật ký và báo cáo phục vụ kiểm soát

Mỗi thay đổi quan trọng cần trả lời được: **ai thực hiện, cho ai, dựa trên quyền gì, đổi điều gì, khi nào, vì sao, kết quả gì**. Mã liên kết giao dịch giúp nối việc thêm thành viên với giữ suất, lịch và phân bổ tài chính, nhưng không biến mã đó thành quyền truy cập mọi dữ liệu liên quan.

Các sự kiện tối thiểu của tình huống gồm: nhận danh sách phiên bản mới, xác minh/liên kết người, quyết định gộp hồ sơ, tạo hoặc dùng lại lịch, giữ/xác nhận/giải phóng suất, đổi bên tài trợ, hủy thành viên, thu/hoàn và xuất danh sách. [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) là nguồn tham khảo cho ghi nhận sự kiện kiểm toán an ninh và kiểm soát truy cập. Nhật ký an ninh không thay thế sổ tài chính hay lịch sử phiên bản của kết quả.

Báo cáo điều phối nên có:

- Số dòng đăng ký hiệu lực, số người đã xác minh, số đang chờ rà soát và số dòng nghi trùng.
- Số người có lịch và số lịch, tách lịch tạo mới với lịch có sẵn được liên kết.
- Số đơn vị giữ còn hiệu lực, đã xác nhận và đã giải phóng theo từng nguồn lực/khung giờ.
- Số người đã đến, đã hủy, không đến theo sự kiện thực tế, không theo ước lượng của trưởng đoàn.
- Tổng dự kiến, phí đã ghi nhận, trách nhiệm mỗi bên, tạm thu chưa phân bổ, thu ròng, công nợ và hoàn đang chờ.

Báo cáo cho từng vai trò phải lọc theo phạm vi quyền hạn. Số liệu tổng hợp cũng cần tránh làm lộ thông tin cá nhân trong nhóm quá nhỏ theo chính sách của đơn vị; không coi việc bỏ cột họ tên là đủ an toàn trong mọi bối cảnh.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa trong mô hình |
|---|---|---|
| Dùng mã đoàn làm mã người bệnh | Dịch vụ và kết quả của nhiều người bị trộn | Giữ mã người riêng, liên kết đoàn bằng đối tượng điều phối |
| Lấy mã nhân viên hoặc họ tên làm khóa duy nhất toàn hệ thống | Nhầm người giữa các tổ chức hoặc sau đổi mã | Quản lý phạm vi định danh và quy trình xác minh |
| Cả đoàn chỉ chiếm một suất | Vượt năng lực thực tế | Phân bổ đơn vị theo từng lịch/nguồn lực, có quy tắc phiên nhiều người |
| Liên kết AP-202 rồi tạo thêm lịch mới | Đếm hai suất và có nguy cơ tính hai lần phí | Nghiệp vụ dùng lại lịch có sẵn, kiểm tra trùng trước tạo |
| Thay người bằng sửa tên trên lịch cũ | Lịch sử, tiền và dữ liệu của người cũ chuyển sang người mới | Rút/hủy người cũ và thêm người mới có liên kết truy vết |
| Xóa dòng khi người tham gia rút | Không biết ai hủy, suất và tiền có được trả chưa | Giữ lịch sử, trạng thái và nghiệp vụ giải phóng/hoàn riêng |
| Tài trợ đồng nghĩa được xem kết quả | Lộ dữ liệu vượt mục đích thanh toán | Tách quyền điều phối, thanh toán, phát hành và đọc kết quả |
| “Đã thu” ở cấp đoàn | Không biết ai thiếu tiền hoặc ai cần hoàn | Theo dõi từng bên, dòng dịch vụ và chứng từ |
| Xác nhận đoàn đồng nghĩa đã thực hiện dịch vụ | Tạo lượt, phí hoặc kết quả sai thực tế | Các sự kiện đặt lịch, đến, cung ứng và tài chính độc lập |

## 14. Điểm cần chốt khi bàn giao yêu cầu

BA cần bàn giao được một mô hình mà nhân viên đặt lịch, tiếp nhận, cung ứng dịch vụ và tài chính cùng giải thích nhất quán. Với bài này, tối thiểu phải chốt các quyết định sau bằng dữ liệu kiểm chứng:

1. Định danh và trạng thái riêng của mỗi người, kể cả khi chưa đủ thông tin hoặc nghi trùng hồ sơ.
2. Lựa chọn lịch mới hay dùng lại lịch có sẵn, kèm căn cứ quyền và tác động tiền.
3. Công thức đếm năng lực, hạn giữ và hành vi khi có yêu cầu đồng thời.
4. Quy tắc xác nhận toàn bộ/từng phần và cách thông báo người chưa có lịch.
5. Phân biệt rút khỏi đoàn, đổi nguồn tài trợ, đổi lịch và hủy dịch vụ.
6. Dữ liệu từng vai trò được đọc, sửa, xuất và thời điểm quyền hết hiệu lực.
7. Dòng tiền của từng bên và chứng từ điều chỉnh khi thêm/bớt người.
8. Truy vết đến đúng lượt, đúng dịch vụ và đúng phiên bản kết quả mà không mở quyền kết quả cho đầu mối đoàn.

Điều phối thành công không phải là một thông báo “đoàn đã được đặt”. Đó là khả năng chứng minh rằng **đúng từng người có đúng lịch, đúng suất, đúng quyền và đúng phần tiền**, đồng thời những người đang chờ, đã rút hoặc có ngoại lệ không bị che khuất trong con số tổng.

## Bài thực hành

Mọi mã và số tiền của bốn bài dưới đây là **dữ liệu giả lập độc lập** với GR-27-01 và với nhau; không cộng vào sổ suất hoặc tổng tiền của sản phẩm mẫu. Chính sách mặc định là không vượt chỗ, chỉ đặt khi xác minh đủ người và quyền; các dữ kiện thay đổi được ghi rõ trong từng bài.

### Bài 1 — Nhận diện dòng nhập và dùng lại lịch

Đợt `BT-01` cho phép xác nhận từng phần, còn đủ suất để tạo một lịch mới. Dòng `L-01` đã xác minh là P-701, có AP-701 phù hợp đang chiếm 1 đơn vị; đã có phê duyệt liên kết và không đổi bên trả. Dòng `L-02` là P-702 đã xác minh, đủ quyền đặt, chưa có lịch/xung đột, cần 1 đơn vị. Dòng `L-03` còn hai hồ sơ ứng viên, chưa xác minh. Hệ thống nhận lại L-01 với đúng mã yêu cầu và nội dung cũ.

**Đầu ra:** Lập bảng cho L-01, L-02, L-03 và yêu cầu gửi lại, nêu hành động, trạng thái và số đơn vị **tăng thêm so với trước khi nhập**. Nêu bằng chứng cần giữ cho trường hợp dùng lại AP-701.

### Bài 2 — Năng lực khác nhau và yêu cầu lặp

Một khung giả lập có năng lực 8 đơn vị, đang xác nhận 5 và giữ còn hạn 1 cho một người khác; giữ này không hết hạn trong bài. A và B đã được xác minh, có quyền đặt và không xung đột cá nhân. Theo cấu hình nguồn lực đã được phê duyệt, A cần 1 đơn vị, B cần 2 đơn vị trong cùng khung; chỉ cho xác nhận toàn bộ số đơn vị của một người. Hệ thống xử lý A trước, sau đó B, rồi nhận lại đúng yêu cầu của A.

**Đầu ra:** Tính số còn phân bổ ở đầu bài và sau từng yêu cầu; quyết định xác nhận/chờ của A, B; nêu quy tắc bảo đảm B không bị xác nhận một nửa và A không chiếm thêm khi gửi lại.

### Bài 3 — Hủy, hoàn một phần dòng tiền và thay người

P-707 có AP-707 chiếm 1 đơn vị, đã tạm thu 500.000 đồng: tổ chức 300.000, P-707 200.000. Chưa cung ứng dịch vụ; chính sách cho hủy và hoàn đủ, không phí hủy. Hủy thành công và giải phóng suất. Hoàn 300.000 cho tổ chức đã thành công, nhưng 200.000 cho P-707 còn chờ chuyển. P-708 muốn thay chỗ, chưa xác minh và chưa có căn cứ chuyển tiền; không có khoản thu nào khác.

**Đầu ra:** Lập bảng trách nhiệm cuối, đã nhận, đã hoàn, tiền còn giữ chờ hoàn theo từng bên. Nêu trạng thái suất, cách xử lý P-708 và điều kiện để chốt hoàn tất đối soát; phân biệt tiền còn giữ với phí đã ghi nhận.

### Bài 4 — Thiết kế quyền và truy vết điều chỉnh kết quả

Trong đợt `BT-04`, đầu mối D chỉ được xem mã thành viên, giờ hẹn và trạng thái điều phối đã được cho phép; quyền này vừa bị thu hồi. Nhân viên tài chính F có quyền đối soát dòng tiền của đợt nhưng không có quyền đọc nội dung kết quả. P-720 có quyền xem kết quả của bản thân qua kênh đã xác thực. Người có thẩm quyền đang sửa thông tin hành chính trên `RS-720` từ phiên bản 1 sang 2, phải giữ phiên bản cũ. Tổ chức đã thanh toán đủ phần tài trợ, không có căn cứ cấp thêm quyền kết quả.

**Đầu ra:** Viết ít nhất 5 tiêu chí Given–When–Then, phủ thao tác tiếp theo của D trên trang đang mở; báo cáo cho F; truy cập đúng người của P-720; lưu phiên bản 1/2; ngăn gửi cả bộ kết quả cho tổ chức. Chỉ xử lý hành chính, quyền và lưu vết, không sửa nội dung chuyên môn.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1**

| Đầu vào | Hành động và trạng thái | Đơn vị tăng thêm |
|---|---|---:|
| L-01 / P-701 | Liên kết AP-701 đã có; có lịch | 0 |
| L-02 / P-702 | Tạo và xác nhận lịch riêng; có lịch | 1 |
| L-03 | Chuyển rà soát định danh, chưa có lịch | 0 |
| Gửi lại L-01 | Trả kết quả xử lý cũ theo mã yêu cầu | 0 |

Tổng tăng là **1 đơn vị**, không phải tổng số dòng nhập. Giữ bằng chứng quyền liên kết, mã lịch/người, mã yêu cầu, kết quả kiểm tra lịch phù hợp và lịch sử liên kết. AP-701 vẫn dùng 1 đơn vị đã có từ trước, không phải lịch không tiêu thụ năng lực.

**Bài 2**

Đầu bài còn `8 − 5 − 1 = 2` đơn vị. A được xác nhận 1 nên có 6 xác nhận, 1 giữ và còn 1. B cần 2 nhưng chỉ còn 1, vì vậy chuyển chờ/không đủ chỗ và **không phân bổ một phần**; số liệu vẫn 6/1/1. Gửi lại A trả kết quả cũ, số liệu không đổi. Điều kiện nghiệp vụ là kiểm tra và phân bổ đủ đơn vị của một người trong một kết quả nhất quán, không tách thành hai xác nhận độc lập; mã yêu cầu xử lý lặp không được tạo thêm phân bổ.

**Bài 3**

| Bên | Trách nhiệm sau hủy | Đã nhận | Đã hoàn thành công | Còn giữ chờ hoàn |
|---|---:|---:|---:|---:|
| Tổ chức | 0 | 300.000 | 300.000 | 0 |
| P-707 | 0 | 200.000 | 0 | 200.000 |
| **Tổng** | **0** | **500.000** | **300.000** | **200.000** |

Tiền thu ròng hiện tại là 200.000 nhưng toàn bộ thuộc khoản còn phải hoàn, **không phải phí/doanh thu hoặc công nợ phải thu**. AP-707 không còn chiếm suất; P-708 phải được thêm bằng dòng riêng, xác minh, kiểm tra lịch và quyền, rồi kiểm tra lại chỗ tại thời điểm đặt. Không đổi tên AP-707 hoặc chuyển 200.000 của P-707 sang P-708. Chỉ chốt hoàn tất khi khoản hoàn cá nhân thành công, đối soát đủ chứng từ gốc và không phát sinh tác động lặp; khi đó tổng hoàn 500.000, thu ròng 0.

**Bài 4**

1. **Given** D đang mở trang nhưng quyền đã bị thu hồi, **When** D đọc lại, sửa hoặc xuất danh sách, **Then** kiểm tra quyền hiện tại và từ chối đúng phạm vi; phiên đăng nhập cũ không duy trì quyền đã mất.
2. **Given** F có quyền đối soát, **When** F mở báo cáo, **Then** chỉ hiển thị định danh cần thiết, dòng tiền và chứng từ trong phạm vi đợt; không có nội dung RS-720 vì công việc tài chính không yêu cầu nó.
3. **Given** P-720 đã xác thực và có quyền xem bản thân, **When** mở RS-720, **Then** nhận phiên bản được phép phát hành đúng P-720; đổi mã người trong yêu cầu không được mở kết quả người khác.
4. **Given** người sửa có thẩm quyền và lý do hành chính hợp lệ, **When** lưu bản 2, **Then** bản 1 vẫn truy vết được theo quyền, bản 2 ghi người sửa, thời điểm, lý do và liên kết bản trước; không ghi đè mất dấu.
5. **Given** tổ chức chỉ có quyền tài trợ/điều phối theo phạm vi được cấp, **When** yêu cầu gửi toàn bộ kết quả, **Then** từ chối nội dung đó và ghi sự kiện; thanh toán không mở thêm quyền sức khỏe.

Các kiểm tra quyền áp dụng cho cả đường xem và xuất dữ liệu. Nhật ký lưu bằng chứng quyết định, không chép nguyên nội dung nhạy cảm vào log thông thường.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao một người tham gia hai đợt đoàn có thể có hai mã thành viên nhưng vẫn dùng cùng định danh người bệnh đã xác minh?
2. Một thông báo “đoàn đã chốt” có chứng minh mọi người đã đến, có chỉ định và có kết quả không? Cần bằng chứng nào thay thế suy diễn ấy?
3. Nếu rút tài trợ nhưng người tham gia giữ lịch tự trả, vì sao không được tự cộng thêm một chỗ trống?
4. Tại sao cần kiểm tra xung đột lịch lần nữa sau khi gộp hai hồ sơ đã được phê duyệt?
5. Vì sao báo cáo cho tổ chức bỏ cột họ tên vẫn có thể chưa bảo vệ đủ thông tin cá nhân?
6. Nhật ký kiểm toán, lịch sử phiên bản kết quả và sổ thu/hoàn có thay thế nhau được không? Mỗi loại trả lời câu hỏi gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã thành viên xác định **quan hệ với một đợt**, còn mã người bệnh xác định **cá nhân** theo phạm vi quản lý. Giữ chúng riêng giúp rút khỏi một đoàn mà không xóa người hoặc làm đứt các lần đến khác.
2. Không. Chốt đoàn là trạng thái điều phối; cần sự kiện đối chiếu/tiếp nhận từng người, yêu cầu dịch vụ có thẩm quyền, bằng chứng cung ứng và kết quả đúng người nếu có. Tạm thu cũng không thay thế các sự kiện này.
3. Lịch còn hiệu lực vẫn chiếm phân bổ năng lực của chính người đó. Chỉ nguồn tài trợ thay đổi, nên phải xử lý quyền và tiền riêng, không giải phóng suất khi chưa hủy/chuyển lịch hợp lệ.
4. Lịch giao nhau có thể trước đó nằm trên hai định danh khác nhau và chưa bị phát hiện. Gộp hồ sơ không tự hủy hoặc hợp thức hóa hai lịch; phải rà xung đột và trách nhiệm tiền theo định danh chuẩn.
5. Mã thành viên, giờ hẹn, tổ hợp dịch vụ hoặc một nhóm quá nhỏ vẫn có thể giúp suy ra người và thông tin nhạy cảm. Cần giảm trường, giới hạn phạm vi và mức tổng hợp theo mục đích/quyền, không chỉ xóa tên.
6. Không. Nhật ký kiểm toán ghi ai thực hiện/truy cập và kết quả kiểm soát; lịch sử phiên bản ghi dữ liệu đã thay đổi thế nào và nguồn gốc bản mới; sổ thu/hoàn ghi số tiền, bên nộp/nhận, phân bổ và chứng từ. Phải liên kết chúng để đối chiếu nhưng không coi một log sự kiện là chứng từ hoàn thành hoàn tiền.

</details>

## Checklist trước khi xuất bản

- [ ] Truy được mỗi mã thành viên đến đúng người đã xác minh; dòng chưa rõ người không dùng tạm hồ sơ trùng tên.
- [ ] Tách được hồ sơ, lịch, lượt đến, yêu cầu dịch vụ và kết quả; không phát sinh lượt/kết quả chỉ vì chốt đoàn.
- [ ] Với từng nguồn lực/khung giờ, xác nhận + giữ còn hạn không vượt năng lực và có đơn vị rõ ràng.
- [ ] Tại T5 GR-27-01 đếm đúng 5 người đoàn + 1 người ngoài; tại T6 còn 4 người đoàn + 1 người ngoài, còn 1 suất.
- [ ] Dùng lại AP-202 và gửi lại cùng yêu cầu không tăng số suất, phí hoặc giao dịch thu/hoàn.
- [ ] Giữ hết hạn và hai yêu cầu giành chỗ cuối cho kết quả nhất quán; thông báo tách người có lịch, đang chờ và cần rà soát.
- [ ] Gộp hồ sơ có xác minh, phê duyệt, liên kết cũ và kiểm tra lại lịch; không gộp tự động khi xác nhận đoàn.
- [ ] Rút/thay người phân biệt bỏ tài trợ, hủy lịch và thêm người mới; không chuyển lịch sử hoặc tiền cá nhân bằng sửa tên.
- [ ] Đối soát GR-27-01 đạt nhận 3.000.000, hoàn thành công 600.000, thu ròng 2.400.000 và trách nhiệm từng bên khớp; AP-X không vào sổ tiền đoàn.
- [ ] Hoàn đang chờ được tách khỏi đã hoàn; mọi khoản hoàn gắn người nộp, chứng từ gốc và chống xử lý lặp.
- [ ] Kiểm thử đọc/sửa/xuất sau thu hồi quyền; đầu mối và bên tài trợ không đọc kết quả chỉ nhờ vai trò điều phối hoặc thanh toán.
- [ ] RS-303 bản 2 giữ liên kết bản 1, người sửa, lý do, thời điểm và kiểm tra người nhận; dữ liệu toàn bài là giả lập, chỉ mô tả vận hành.

## Tài liệu tham khảo

Các nguồn dưới đây được dùng cho khái niệm thông tin hành chính, lịch, suất, phạm vi chia sẻ và kiểm toán. Mô hình đoàn, mã dữ liệu, quy tắc giữ chỗ và mức tiền trong bài là thiết kế mô phỏng; các nguồn không quy định thay chính sách hợp đồng hoặc quy định áp dụng tại cơ sở.

- [HL7 FHIR R4 Patient](https://hl7.org/fhir/R4/patient.html): thông tin người nhận dịch vụ.
- [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html): lịch dự kiến và người tham gia.
- [HL7 FHIR R4 Slot](https://hl7.org/fhir/R4/slot.html): khoảng có thể đặt và trường hợp nhiều phân bổ.
- [HL7 FHIR R4 Consent](https://hl7.org/fhir/R4/consent.html): phạm vi lựa chọn cho phép/từ chối chia sẻ theo bối cảnh.
- [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html): sự kiện kiểm toán và kiểm soát truy cập.
