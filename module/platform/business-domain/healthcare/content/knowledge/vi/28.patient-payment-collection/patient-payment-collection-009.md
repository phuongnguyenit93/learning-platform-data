# Giao dịch thất bại, hết hạn hoặc bị đảo sau khi đã ghi nhận

> **Trọng tâm bài học:** Phân tích ảnh hưởng của thất bại, hết hạn và đảo giao dịch tới khoản thu đã chấp nhận, số dư và trách nhiệm của từng bên trong một lượt khám. **Nguyên tắc cốt lõi:** Chỉ điều chỉnh đúng phần tiền có căn cứ được chấp nhận và phê duyệt; giữ dòng gốc, không biến một thông tin trạng thái thành lý do thu lại hoặc hoàn tiền.

## Mục tiêu học tập

- Phân biệt yêu cầu thu, giao dịch dự kiến, khoản thu hợp lệ và phân bổ vào nghĩa vụ qua các dữ kiện có mã riêng.
- Phân loại thất bại, hết hạn, sửa lỗi ghi nhận, đảo toàn phần, đảo một phần và hoàn tiền mà không suy từ tên trạng thái.
- Tính thu ròng và số còn phải trả riêng cho người bệnh và bảo hiểm sau một điều chỉnh đã được duyệt.
- Đặc tả liên kết bằng chứng, dòng gốc, hồ sơ phê duyệt và dấu vết để một sự kiện không tạo hai tác động tiền.
- Thiết kế tiêu chí nghiệm thu cho bằng chứng mâu thuẫn, khoản dư và giới hạn điều chỉnh trong dữ liệu giả lập.
- Kiểm chứng quyền xem, quyền đề nghị, quyền duyệt và việc bảo toàn lịch hẹn, lượt khám, chỉ định, phiên bản kết quả.

Trong thu tiền tại cơ sở y tế, một dòng “đã ghi nhận” không luôn đồng nghĩa với một khoản thu hợp lệ cuối cùng. Dòng đó có thể là yêu cầu thu đã được tạo, khoản thu đang chờ đối chiếu, hoặc khoản thu đã được xác nhận nhưng về sau xuất hiện bằng chứng đảo giao dịch. Nếu dùng chung một trạng thái cho tất cả trường hợp này, quầy thu tiền có thể báo người bệnh đã thanh toán trong khi công nợ chưa được tất toán, hoặc yêu cầu thanh toán lại dù tiền đã được ghi nhận hợp lệ.

Bài học tập trung vào việc phân tích trạng thái nghiệp vụ, sổ theo dõi khoản thu, công nợ từng bên và xử lý ngoại lệ có phê duyệt. Toàn bộ mã, số tiền và sự kiện bên dưới là **dữ liệu giả lập**. Thông tin thất bại, hết hạn, thành công và đảo giao dịch được coi là **bằng chứng nghiệp vụ bên ngoài đã được xác thực sẵn**. Bài không trình bày cách xác thực thanh toán, cách gọi cổng thanh toán, cơ chế hết hạn, thời gian xử lý của nhà cung cấp hoặc thao tác thanh toán thật; cũng không đưa ra tư vấn tài chính, pháp lý, chẩn đoán hay điều trị.

Các mã bằng chứng chỉ là **tham chiếu mờ** tới đầu vào đã được bộ phận bên ngoài phạm vi bài xác thực. Không phân tích nội dung kỹ thuật của chúng hoặc tự suy ra kết luận thanh toán từ dữ liệu truyền nhận.

## 1. Cần trả lời điều gì khi “đã ghi nhận” bị thay đổi?

Người phân tích nghiệp vụ phải giúp các bộ phận trả lời riêng từng câu hỏi:

1. Đã ghi nhận **đối tượng nào**: một yêu cầu thu, một giao dịch đang chờ hay một bút toán thu được chấp nhận trong sổ nghiệp vụ?
2. Bằng chứng mới nói về **đúng giao dịch nào**, khoản tiền nào và phiên bản xác nhận nào?
3. Đây là trạng thái cuối cùng được chấp nhận, thông tin mâu thuẫn hay thông báo lặp lại của sự kiện đã xử lý?
4. Khoản tiền còn hiệu lực được phân bổ vào nghĩa vụ của người bệnh, bảo hiểm hay bên khác?
5. Nếu cần điều chỉnh, ai đề nghị, ai phê duyệt, dòng điều chỉnh liên kết với dòng gốc nào?
6. Sau điều chỉnh, bên nào còn phải trả, đang có khoản dư nào, và thông tin nào có thể được thông báo cho người bệnh?

Không suy ra tình trạng tiền chỉ từ trạng thái lịch hẹn, lượt khám, chỉ định dịch vụ hoặc kết quả. Một lịch hẹn bị hủy không chứng minh giao dịch thu tiền đã bị đảo. Một khoản thu bị đảo cũng không tự chứng minh dịch vụ không còn được tính phí.

### 1.1. Phân biệt các đối tượng liên quan

| Đối tượng | Ý nghĩa trong bài | Không được đồng nhất với |
|---|---|---|
| Hồ sơ người bệnh | Định danh người có liên quan tới nghĩa vụ thanh toán | Một lịch hẹn hoặc một giao dịch thu tiền |
| Lịch hẹn | Cam kết bố trí tiếp nhận theo lịch | Lượt khám đã phát sinh hoặc bằng chứng thu |
| Lượt khám | Bối cảnh vận hành đã được mở tại cơ sở | Một lần thanh toán duy nhất |
| Chỉ định dịch vụ | Yêu cầu thực hiện dịch vụ có mã riêng | Kết quả dịch vụ hoặc khoản thu đã xác nhận |
| Kết quả | Đầu ra của dịch vụ, được quản lý phiên bản riêng | Bằng chứng đã thanh toán |
| Nghĩa vụ thanh toán | Số tiền đã xác định cho từng bên trong phạm vi đối chiếu | Tiền đã thực thu |
| Giao dịch thu | Một sự kiện thu được theo dõi độc lập | Toàn bộ viện phí của lượt khám |
| Chứng từ thu nội bộ | Tài liệu ghi nhận khoản thu và trạng thái của nó theo quy ước mô phỏng | Bảo đảm rằng khoản thu không thể bị điều chỉnh |
| Dòng điều chỉnh | Dòng mới làm rõ hoặc bù tác động của dòng gốc | Việc xóa lịch sử hoặc sửa trách nhiệm bảo hiểm |

“Chứng từ” và “sổ nghiệp vụ” trong bài là mô hình phục vụ học tập. Không dùng bài này để suy ra yêu cầu đối với hóa đơn, chứng từ kế toán hoặc nghĩa vụ pháp lý trong một hệ thống thực tế.

## 2. Ba lớp ghi nhận phải được tách biệt

### 2.1. Lớp yêu cầu thu

Hệ thống ghi nhận rằng cần thu một số tiền cho một nghĩa vụ cụ thể. Ở lớp này, số tiền chưa được tính vào khoản thu hợp lệ chỉ vì yêu cầu đã tồn tại.

Ví dụ: yêu cầu `YC-009-A` có giá trị 400.000 đồng. Việc yêu cầu có mã và được hiển thị ở quầy không đủ để làm giảm số còn phải trả.

### 2.2. Lớp giao dịch và bằng chứng

Giao dịch lưu trạng thái được chấp nhận cùng các bằng chứng liên quan. Có thể có nhiều bằng chứng cho cùng một giao dịch. Khi bằng chứng mâu thuẫn, giữ lịch sử và mở hồ sơ ngoại lệ, không chọn kết quả có lợi hơn hoặc kết quả đến sau theo cảm tính.

Một yêu cầu thu có thể gắn với nhiều giao dịch khác nhau trong quá trình xử lý. Không gom chúng thành một giao dịch chỉ vì cùng người bệnh, cùng lượt khám hoặc cùng số tiền.

### 2.3. Lớp khoản thu và phân bổ vào công nợ

Chỉ phần giá trị đủ điều kiện theo quy tắc nghiệp vụ giả lập mới được tính là khoản thu hợp lệ. Khoản thu đó còn phải được phân bổ đúng bên chịu tiền và đúng nghĩa vụ.

Một khoản thu 400.000 đồng của người bệnh không tự giảm nghĩa vụ của bảo hiểm. Ngược lại, tiền do bảo hiểm chuyển không tự chứng minh người bệnh đã hoàn thành phần phải trả của mình.

Ở mức mô hình tham chiếu, [HL7 FHIR R4 Account](https://hl7.org/fhir/R4/account.html) phân biệt tài khoản và các bên chịu trách nhiệm thanh toán; việc tính số dư nội bộ vẫn thuộc hệ thống viện phí. [HL7 FHIR R4 PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html) mô tả liên kết khoản thanh toán của bên chi trả với các khoản thành phần để đối chiếu. Hai nguồn không quy định máy trạng thái thất bại/hết hạn/đảo tại quầy hoặc công thức rút gọn của bài này.

Cần phân biệt hai tình huống thường bị gọi chung là “đã thu rồi”:

- **Chỉ mới ghi nhận dự kiến:** giao dịch chưa được tính vào khoản thu hợp lệ. Khi thất bại hoặc hết hạn, đóng phần dự kiến; không tạo dòng âm như thể tiền đã từng được chấp nhận.
- **Đã tính vào khoản thu hợp lệ:** nếu về sau cần thay đổi, phải có cơ sở điều chỉnh, liên kết dòng gốc và người có thẩm quyền. Không xóa dòng cũ để làm số dư có vẻ khớp.

## 3. Diễn giải đúng thất bại, hết hạn và bị đảo

Các tên trạng thái dưới đây là quy ước của mô hình học tập, không phải danh sách trạng thái chuẩn của một nhà cung cấp thanh toán.

| Tình huống | Ý nghĩa nghiệp vụ được chấp nhận | Tác động có thể thực hiện |
|---|---|---|
| Thất bại trước khi khoản thu được chấp nhận | Giao dịch không tạo khoản thu hợp lệ | Không giảm công nợ; giữ dấu vết yêu cầu và lý do |
| Hết hạn khi vẫn chưa có khoản thu hợp lệ | Yêu cầu/giao dịch không còn được dùng để hoàn tất yêu cầu thu theo bằng chứng đã chấp nhận | Đóng phần dự kiến, không tạo khoản thu giả và không tạo dòng đảo thu |
| Có thông tin thất bại/hết hạn nhưng khoản thu đã được chấp nhận trước đó | Có khả năng mâu thuẫn đối tượng hoặc mâu thuẫn bằng chứng | Mở ngoại lệ đối chiếu, chưa tự động giảm hay tăng số đã thu |
| Ghi nhận thu sai đã được xác định | Kết luận có phê duyệt xác nhận dòng thu trước đó không đủ cơ sở ghi nhận | Tạo dòng điều chỉnh lỗi ghi nhận, không gọi là đảo tiền từ bên ngoài |
| Bị đảo toàn phần sau khi thu đã được chấp nhận | Bằng chứng đã chấp nhận xác định toàn bộ giá trị giao dịch gốc không còn hiệu lực thu | Tạo dòng điều chỉnh âm tham chiếu giao dịch gốc theo thẩm quyền |
| Bị đảo một phần sau khi thu đã được chấp nhận | Chỉ một phần cụ thể của giao dịch gốc không còn hiệu lực thu | Điều chỉnh đúng phần đó; giữ nguyên phần còn lại |
| Thông tin trùng sự kiện đã xử lý | Không có thay đổi kinh tế mới | Gắn nhận biết lặp, không tạo thêm một lần điều chỉnh |

### 3.1. Không đồng nhất đảo giao dịch với hoàn tiền

- **Đảo giao dịch:** bài đã nhận bằng chứng được chấp nhận rằng giá trị thu của giao dịch gốc bị giảm hoặc không còn hiệu lực.
- **Hoàn tiền:** một nghiệp vụ riêng để trả lại giá trị theo quyết định được phép, chẳng hạn khi dịch vụ bị hủy và khoản dư đã được xác định.
- **Điều chỉnh ghi nhận sai:** sửa tác động của một dòng nghiệp vụ đã được ghi nhận không đúng, có hồ sơ giải thích và phê duyệt.

Ba loại này có thể cùng làm giảm số thu ròng trong một báo cáo, nhưng phải dùng lý do và hồ sơ khác nhau. Nếu giao dịch đã bị đảo toàn phần, không tạo thêm hoàn tiền cho cùng giá trị chỉ vì màn hình vẫn đang hiển thị chứng từ cũ. Trước khi xử lý tiếp phải đối chiếu khoản thu còn hiệu lực và các nghĩa vụ liên quan.

### 3.2. Hết hạn yêu cầu không tự phủ định khoản thu

Thông tin “yêu cầu đã hết hạn” chỉ là một phần bằng chứng. Nếu đã có khoản thu hợp lệ gắn với cùng nhu cầu thanh toán, người phân tích cần xác định:

- Bằng chứng hết hạn có gắn đúng giao dịch đã tạo khoản thu không?
- Nó nói về yêu cầu chưa hoàn tất hay nói về giá trị thu được chấp nhận?
- Có kết luận đối chiếu được phép nào thay đổi hiệu lực khoản thu không?

Không lấy giờ trên màn hình hoặc thứ tự thông tin xuất hiện làm cơ sở duy nhất. Trong bài này, kết luận đối chiếu đã được cung cấp như dữ liệu nghiệp vụ đầu vào; cơ chế kỹ thuật tạo ra kết luận đó nằm ngoài phạm vi.

## 4. Phân quyền và hồ sơ xử lý ngoại lệ

| Vai trò | Được xem/làm trong mô hình | Không được tự làm |
|---|---|---|
| Thu ngân | Xem phần nghĩa vụ cần thu, giao dịch liên quan; ghi nhận đề nghị đối chiếu | Xóa dòng thu, tự kết luận bằng chứng mâu thuẫn, đổi bên chịu tiền |
| Nhân sự đối chiếu | Xem bằng chứng cần thiết, liên kết sự kiện với giao dịch gốc, lập kết luận đề nghị | Tự phê duyệt điều chỉnh do mình lập khi quy tắc yêu cầu tách nhiệm vụ |
| Người duyệt điều chỉnh | Xem đủ căn cứ và phạm vi tiền; duyệt hoặc từ chối đề nghị | Thay lý do bằng câu chung chung để bỏ qua thiếu bằng chứng |
| Bộ phận quyền lợi bảo hiểm | Xem phần nghĩa vụ và phân bổ thuộc trách nhiệm được giao | Tự chuyển phần đảo của người bệnh sang bảo hiểm |
| Bộ phận phục vụ người bệnh | Xem trạng thái giải thích được phép và số dư đã được duyệt công bố | Xem toàn bộ bằng chứng nhạy cảm hoặc hứa chắc phải thu lại khi chưa có kết luận |
| Người kiểm tra nội bộ | Xem lịch sử và hồ sơ trong phạm vi được cấp | Sửa giao dịch gốc để làm mất dấu vết |
| Quản trị quyền truy cập | Cấp/thu hồi quyền theo quyết định được phép | Dùng quyền quản trị kỹ thuật thay cho thẩm quyền duyệt tài chính |

Mọi lần xem, đề nghị, duyệt và điều chỉnh cần có dấu vết phù hợp với phạm vi được giao. Hồ sơ học tập chỉ cần mã tham chiếu giả lập; không chứa thông tin thẻ, thông tin đăng nhập, mã bí mật hoặc dữ liệu người bệnh thật.

[HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) là nguồn tham chiếu cho dấu vết truy cập và sử dụng dữ liệu có kiểm soát. Nhật ký truy cập không thay thế sổ tiền hoặc quyết định duyệt điều chỉnh; cần liên kết được các hồ sơ này nhưng không mở quyền xem nhật ký chi tiết cho mọi vai trò.

Một hồ sơ ngoại lệ tối thiểu gồm:

- Mã hồ sơ, người phụ trách và trạng thái xử lý.
- Mã hồ sơ người bệnh, lượt khám, nghĩa vụ và giao dịch liên quan.
- Số tiền, đơn vị tiền, bên chịu tiền và phần phân bổ bị ảnh hưởng.
- Tham chiếu bằng chứng gốc, bằng chứng mới và kết luận đối chiếu đã được chấp nhận.
- Loại đề nghị: giữ nguyên, điều chỉnh ghi nhận sai, đảo toàn phần, đảo một phần hoặc tiếp tục làm rõ.
- Dòng sổ gốc, các điều chỉnh trước đó, giá trị còn có thể điều chỉnh và lý do.
- Người đề nghị, người phê duyệt, thời điểm nghiệp vụ và thời điểm ghi nhận.
- Kết quả ảnh hưởng tới số dư, trạng thái chứng từ và thông tin được phép thông báo.

Tách thời điểm nghiệp vụ khỏi thời điểm nhận thông tin giúp giải thích lịch sử. Không dùng việc thông tin được nhận sau làm chứng cứ rằng sự kiện đó tự động thay thế mọi kết luận trước.

## 5. Quy trình xử lý ở mức nghiệp vụ

```mermaid
flowchart TD
    A["Nhận bằng chứng nghiệp vụ đã xác thực"] --> B["Liên kết đúng giao dịch và nghĩa vụ"]
    B --> C{"Đủ dữ kiện và không mâu thuẫn?"}
    C -->|Không| D["Mở ngoại lệ đối chiếu"]
    D --> E["Giữ dấu vết và số dư đã chấp nhận; nêu rõ đang đối chiếu"]
    C -->|Có| F{"Đã xử lý cùng sự kiện?"}
    F -->|Có| G["Ghi nhận thông tin lặp; không đổi số tiền"]
    F -->|Chưa| H{"Tình huống nào?"}
    H -->|Thất bại hoặc hết hạn trước khi chấp nhận thu| I["Đóng phần dự kiến; không giảm công nợ"]
    H -->|Khoản thu đã chấp nhận cần điều chỉnh| J["Lập đề nghị có dòng gốc và số tiền"]
    H -->|Không thay đổi hiệu lực khoản thu| K["Giữ khoản thu; bổ sung giải thích"]
    J --> L{"Đủ căn cứ và được phê duyệt?"}
    L -->|Chưa| D
    L -->|Có| M["Thêm dòng điều chỉnh; bảo toàn dòng gốc"]
    M --> N["Tính lại phân bổ và số dư từng bên"]
    I --> O["Kiểm tra trạng thái hiển thị và thông báo được phép"]
    K --> O
    N --> O
    G --> O
```

### Bước 1. Khoanh đúng đối tượng

Đối chiếu mã giao dịch và tham chiếu gốc trước khi xét số tiền. Hai giao dịch cùng 400.000 đồng trong cùng lượt khám vẫn là hai đối tượng khác nhau. Nếu không xác định được giao dịch gốc, đưa vào danh sách chưa phân loại; không gán cho dòng gần nhất trên màn hình.

### Bước 2. Xác định số tiền đã thực sự tham gia sổ nghiệp vụ

Xem giao dịch đang ở lớp dự kiến hay đã được tính vào khoản thu hợp lệ. Chỉ trạng thái chữ “đã ghi nhận” không đủ để trả lời. Phải chỉ ra dòng sổ, giá trị, phân bổ và bằng chứng đã làm cơ sở cho dòng đó.

### Bước 3. Phân loại tác động

Phân biệt rõ không phát sinh khoản thu, bằng chứng mâu thuẫn, sửa lỗi ghi nhận và đảo khoản thu hợp lệ. Đảo một phần phải nêu phần còn hiệu lực, không đổi cả giao dịch sang giá trị bằng không theo thói quen.

### Bước 4. Phê duyệt nếu cần sửa tác động đã chấp nhận

Đề nghị phải cho thấy số dư trước/sau, bên bị ảnh hưởng và giới hạn điều chỉnh. Nếu bằng chứng chưa đủ, trạng thái ngoại lệ không được trình bày thành kết luận cuối cùng. Theo quy ước bài, giữ số dư đã chấp nhận kèm nhãn đang đối chiếu; không tạo yêu cầu thu bổ sung chỉ dựa vào bằng chứng chưa có kết luận.

### Bước 5. Thêm dòng điều chỉnh và tính lại phân bổ

Dòng gốc được giữ nguyên. Dòng mới liên kết tới gốc và hồ sơ phê duyệt. Với khoản thu đã phân bổ cho nhiều nghĩa vụ, phải chỉ rõ phần điều chỉnh ảnh hưởng tới từng nghĩa vụ. Không chỉ giảm tổng tiền ở cấp lượt khám rồi để các khoản thành phần mâu thuẫn.

### Bước 6. Đối chiếu và đóng hồ sơ

Kiểm tra sổ theo dõi, số dư theo bên, trạng thái chứng từ và thông tin ở quầy cùng phản ánh một kết luận được chấp nhận. Nếu báo cáo liên quan vẫn chưa cập nhật, hồ sơ chưa được coi là hoàn tất chỉ vì đã thêm dòng điều chỉnh.

## 6. Dữ liệu và bất biến cần đặc tả

### 6.1. Các liên kết tối thiểu

| Nhóm | Trường nghiệp vụ cần có | Lý do |
|---|---|---|
| Nhận diện | Mã giao dịch, mã yêu cầu thu, mã nghĩa vụ, mã lượt khám | Không đối chiếu bằng số tiền hoặc tên người bệnh đơn thuần |
| Trách nhiệm | Bên chịu tiền, bên nộp tiền nếu khác, phần phân bổ | Người nộp thay không tự làm đổi bên có nghĩa vụ |
| Giá trị | Tiền tệ, giá trị gốc, giá trị đã điều chỉnh, giá trị còn hiệu lực | Kiểm soát đảo toàn phần/một phần và phần còn lại |
| Bằng chứng | Mã bằng chứng, loại sự kiện, tham chiếu giao dịch gốc, kết luận được chấp nhận | Phân biệt lặp, mâu thuẫn và thay đổi thật |
| Điều chỉnh | Mã dòng gốc, mã hồ sơ, loại điều chỉnh, số tiền, người duyệt | Giải thích được mọi thay đổi số dư |
| Lịch sử | Trạng thái trước/sau, thời điểm nghiệp vụ/ghi nhận, vai trò thực hiện | Tái dựng diễn biến mà không ghi đè |

### 6.2. Bất biến của mô hình học tập

1. Một sự kiện đã xử lý chỉ làm thay đổi giá trị đúng một lần trong sổ nghiệp vụ, dù được xem hoặc tiếp nhận lại nhiều lần.
2. Không có dòng điều chỉnh làm giảm thu nếu không xác định được dòng gốc và căn cứ được chấp nhận.
3. Giá trị đảo mới không vượt phần còn hiệu lực có thể đảo ngay trước điều chỉnh; tổng giá trị đảo lũy kế không vượt giá trị thu gốc được chấp nhận. Nếu dữ liệu vượt giới hạn, mở ngoại lệ thay vì ép số cho khớp.
4. Mỗi phần tiền chỉ được phân bổ một lần vào các nghĩa vụ trong cùng phạm vi đối chiếu.
5. Phần thu của người bệnh và phần thu của bảo hiểm được theo dõi riêng. Không bù chéo nếu chưa có quyết định phân bổ mới được phép.
6. Điều chỉnh khoản thu không tự làm thay đổi giá dịch vụ, nghĩa vụ từng bên, kết quả hoặc tình trạng thực hiện dịch vụ.
7. Không xóa dấu vết chứng từ cũ. Nếu hiển thị bản hiện hành, phải truy được bản gốc và các điều chỉnh liên quan trong phạm vi quyền.
8. Khoản thu chưa rõ thuộc nghĩa vụ nào phải được tách riêng, không gán tạm để làm công nợ bằng không.

### 6.3. Công thức đối chiếu có giới hạn rõ ràng

Trong ca chính ở mục 7 và Bài 1–3 dùng công thức rút gọn, tất cả khoản thu đã được phân bổ rõ, cùng đơn vị VND, không có khoản ứng trước, giảm trừ giá, hoàn tiền, khoản dư hoặc khoản chưa phân bổ. Nhánh F ở mục 8 và Bài 4 có khoản dư nên dùng đối chiếu mở rộng riêng:

```text
Thu ròng hợp lệ của một bên
  = Tổng dòng thu được chấp nhận của bên đó
  - Tổng điều chỉnh giảm thu được chấp nhận của bên đó

Số dư nghĩa vụ của một bên
  = Nghĩa vụ hiện hành của bên đó
  - Thu ròng hợp lệ đã phân bổ vào nghĩa vụ đó
```

Trong các ví dụ chính, số dư dương là phần còn phải trả. Nếu mở rộng dữ liệu và số dư âm, không gọi đó là “công nợ âm phải thu”; phải nhận diện phần dư và xử lý theo nghiệp vụ riêng. Khi có tiền chưa phân bổ hoặc các khoản hoàn, phải mở rộng mô hình đối chiếu thay vì áp dụng nguyên xi công thức rút gọn này.

## 7. Sản phẩm mẫu: đảo một khoản thu đã được xác nhận

### 7.1. Bối cảnh giả lập

Cơ sở `CS-MP-09` tiếp nhận hồ sơ `NB-MP-209` theo lịch hẹn `LH-MP-209`, mở lượt khám `LK-MP-209`. Hai chỉ định dịch vụ giả lập `CD-A` và `CD-B` có tổng giá trị phải thanh toán đã được chấp nhận là **1.800.000 đồng**. Bài không mô tả nội dung chuyên môn của dịch vụ.

Theo bảng phân bổ đã được phê duyệt trong tình huống:

| Bên chịu tiền | Nghĩa vụ hiện hành | Thu hợp lệ trước sự kiện đảo | Còn phải trả trước sự kiện đảo |
|---|---:|---:|---:|
| Người bệnh | 1.100.000 | 1.100.000 | 0 |
| Bảo hiểm giả lập | 700.000 | 200.000 | 500.000 |
| **Tổng** | **1.800.000** | **1.300.000** | **500.000** |

Các dòng thu của người bệnh gồm `GD-NB-01` trị giá 700.000 đồng và `GD-NB-02` trị giá 400.000 đồng. Khoản thu bảo hiểm là `GD-BH-01` trị giá 200.000 đồng. Mọi dòng đã có bằng chứng hợp lệ theo dữ liệu đầu vào.

Sau đó, bằng chứng `BC-DAO-02` đã được xác thực và kết luận đối chiếu được chấp nhận xác định **toàn bộ 400.000 đồng của riêng `GD-NB-02` bị đảo**. Giá dịch vụ và bảng trách nhiệm 1.100.000/700.000 không thay đổi. Không có quyết định hủy dịch vụ hoặc đổi quyền lợi bảo hiểm.

### 7.2. Diễn biến xử lý

1. Nhân sự đối chiếu liên kết `BC-DAO-02` với `GD-NB-02`, không liên kết chỉ bằng số tiền.
2. Hồ sơ `XL-DAO-02` nêu giá trị gốc 400.000 đồng, chưa có điều chỉnh trước, toàn bộ phần đó đã phân bổ cho nghĩa vụ người bệnh.
3. Người có thẩm quyền phê duyệt điều chỉnh giảm thu 400.000 đồng. Người đề nghị không tự thay vai trò người duyệt.
4. Tạo dòng `DC-DAO-02`, liên kết `GD-NB-02`, `BC-DAO-02` và `XL-DAO-02`. Không sửa giá trị gốc thành 0.
5. Tính lại nghĩa vụ còn phải trả của người bệnh, giữ nguyên nghĩa vụ bảo hiểm và các đối tượng chuyên môn.
6. Kiểm tra màn hình quầy và báo cáo đối chiếu trước khi đóng hồ sơ.

### 7.3. Sổ nghiệp vụ sau khi điều chỉnh

Dấu cộng là tăng khoản thu hợp lệ; dấu trừ là giảm khoản thu hợp lệ trong phạm vi mô hình, không phải chỉ dẫn định khoản kế toán.

| Dòng | Loại | Bên được phân bổ | Giá trị tác động | Tham chiếu |
|---|---|---|---:|---|
| `THU-01` | Thu được chấp nhận | Người bệnh | +700.000 | `GD-NB-01` |
| `THU-02` | Thu được chấp nhận | Người bệnh | +400.000 | `GD-NB-02` |
| `THU-03` | Thu được chấp nhận | Bảo hiểm | +200.000 | `GD-BH-01` |
| `DC-DAO-02` | Giảm thu do đảo đã được chấp nhận | Người bệnh | -400.000 | `THU-02`, `XL-DAO-02` |

Kết quả:

| Bên chịu tiền | Nghĩa vụ không đổi | Thu ròng hợp lệ sau đảo | Còn phải trả sau đảo |
|---|---:|---:|---:|
| Người bệnh | 1.100.000 | 700.000 | 400.000 |
| Bảo hiểm giả lập | 700.000 | 200.000 | 500.000 |
| **Tổng** | **1.800.000** | **900.000** | **900.000** |

Hai kiểm tra bắt buộc đều đúng:

```text
Thu người bệnh: 700.000 + 400.000 - 400.000 = 700.000
Thu toàn lượt: 700.000 + 200.000 = 900.000
Nghĩa vụ toàn lượt: 900.000 đã thu ròng + 900.000 còn phải trả = 1.800.000
```

Trạng thái mô tả phù hợp là “còn phải trả 400.000 đồng ở phần người bệnh sau điều chỉnh đảo giao dịch đã được duyệt”. Không mô tả là “bảo hiểm thiếu thêm 400.000 đồng”, cũng không tự chuyển kết quả dịch vụ thành chưa có hoặc thu hồi kết quả.

### 7.4. Tiêu chí nghiệm thu cho ca này

- Truy từ `DC-DAO-02` về được dòng thu gốc, giao dịch, bằng chứng và người duyệt.
- `GD-NB-01` và `GD-BH-01` không bị thay đổi giá trị.
- Dòng `THU-02` vẫn giữ nguyên lịch sử 400.000 đồng; bản tổng hợp thể hiện hiệu lực ròng bằng 0 cho riêng giao dịch đó.
- Phần còn phải trả là 400.000 đồng của người bệnh và 500.000 đồng của bảo hiểm, không gộp thành nghĩa vụ mới của một bên.
- Khi cùng `BC-DAO-02` xuất hiện lại, số thu ròng vẫn là 900.000 đồng và không có dòng âm thứ hai.
- Lịch hẹn, lượt khám, chỉ định và phiên bản kết quả không bị tự động sửa bởi quy trình điều chỉnh tiền.

Ba tiêu chí chấp nhận có thể dùng trực tiếp để nghiệm thu sổ giả lập; mỗi dòng kiểm thử khởi tạo riêng từ trạng thái Cho trước, không cộng dồn các dòng với nhau:

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| `AC-01` | `THU-02` có giá trị 400.000, `BC-DAO-02` đã xác thực, `XL-DAO-02` đã duyệt, chưa có điều chỉnh | Ghi nhận kết quả xử lý được duyệt | Có một dòng `DC-DAO-02` giảm 400.000; người bệnh còn 400.000, bảo hiểm còn 500.000 |
| `AC-02` | `DC-DAO-02` đã tồn tại cho cùng sự kiện và giao dịch | Tiếp nhận lại `BC-DAO-02` không có thay đổi mới | Liên kết lần tiếp nhận với kết quả cũ; không thêm dòng âm; thu ròng toàn lượt vẫn 900.000 |
| `AC-03` | Khoản thu 400.000 đã được chấp nhận nhưng thông tin hết hạn chưa rõ đối tượng, chưa có kết luận thay đổi hiệu lực | Nhân sự đối chiếu lập ngoại lệ | Giữ giá trị đã chấp nhận, đánh dấu đang đối chiếu; không ghi đảo hoặc hoàn tiền và không yêu cầu thu lại từ thông tin đó |

### 7.5. Vì sao chọn thiết kế này?

1. **Dòng gốc bất biến, điều chỉnh có liên kết:** vẫn giải thích được vì sao từng có 400.000 đồng thu hợp lệ và vì sao hiệu lực ròng nay bằng 0. Nếu chỉ sửa số gốc, không còn tái dựng được trạng thái trước điều chỉnh.
2. **Tách nghĩa vụ khỏi hiệu lực khoản thu:** giữ đúng phần người bệnh 1.100.000 và bảo hiểm 700.000 khi không có quyết định đổi trách nhiệm. Thiết kế ngăn một sự kiện đảo tiền tự biến thành thay đổi quyền lợi bảo hiểm.
3. **Nhận diện sự kiện và tách thẩm quyền:** `BC-DAO-02` chỉ gây một tác động, còn `XL-DAO-02` chỉ rõ đề nghị và phê duyệt. Nhận lại bằng chứng không được coi là một quyết định điều chỉnh mới.

### 7.6. Ngoại lệ trong hồ sơ mẫu

Nếu một hồ sơ mới đề nghị giảm thêm 100.000 đồng của chính `GD-NB-02` sau khi `DC-DAO-02` đã giảm đủ 400.000, phần còn hiệu lực có thể đảo là 0. Không tạo dòng giảm thu mới, dù đề nghị có ghi số tiền; chuyển hồ sơ về đối chiếu vì vượt giới hạn ở mục 6.2. Nếu chỉ thiếu người duyệt, giữ đề nghị ở trạng thái chưa được chấp nhận, chưa thay đổi sổ tiền. Hai ngoại lệ này không làm phát sinh khoản hoàn tự động và không được cộng vào sổ mẫu đã nghiệm thu.

## 8. Các nhánh độc lập để kiểm chứng

**Mỗi nhánh dưới đây bắt đầu lại từ dữ kiện riêng được nêu, không nối tiếp hoặc cộng dồn với ca đảo toàn phần ở mục 7.** Nghĩa vụ vẫn là 1.100.000 đồng của người bệnh và 700.000 đồng của bảo hiểm. Khoản bảo hiểm đã thu 200.000 đồng giữ nguyên trong mọi nhánh.

### Nhánh A. Thất bại sau khi đã ghi nhận dự kiến

Người bệnh đã có khoản thu hợp lệ 700.000 đồng. Giao dịch `GD-A` trị giá 400.000 đồng mới được ghi ở danh sách dự kiến, chưa tạo dòng thu hợp lệ. Bằng chứng được chấp nhận cho biết `GD-A` thất bại.

**Xử lý:** đóng phần dự kiến và giữ lịch sử thất bại. Không tạo dòng thu 400.000 đồng, cũng không tạo dòng giảm thu 400.000 đồng.

**Kết quả:** thu ròng người bệnh 700.000 đồng; còn phải trả 400.000 đồng. Nếu tạo một dòng âm không có dòng thu gốc, hệ thống sẽ làm thu ròng còn 300.000 đồng và báo thiếu sai 800.000 đồng.

### Nhánh B. Thất bại nhưng đã ghi nhận thu sai

Người bệnh có khoản thu hợp lệ 700.000 đồng. Một dòng 400.000 đồng đã bị ghi sai vào sổ do nhầm ghi nhận dự kiến thành đã thu. Hồ sơ đối chiếu `XL-B` được cung cấp sẵn đã kết luận việc ghi nhận đó không đủ căn cứ, nêu rõ dòng sai và được người có thẩm quyền phê duyệt sửa. Đây không phải bằng chứng rằng một khoản tiền thật đã bị đảo.

**Xử lý:** giữ dòng sai để truy vết; thêm điều chỉnh giảm thu 400.000 đồng với lý do “sửa lỗi ghi nhận thu”, liên kết `XL-B` và dòng gốc. Không dùng lý do “đảo giao dịch bên ngoài”.

**Kết quả:** thu ròng người bệnh trở lại 700.000 đồng; còn phải trả 400.000 đồng. Nếu chỉ có thông báo thất bại mà chưa có kết luận về tính sai của dòng thu, chưa đủ dữ kiện để xử lý theo nhánh này; phải mở ngoại lệ đối chiếu.

### Nhánh C. Hết hạn khi chưa chấp nhận thu

Người bệnh đã thu hợp lệ 700.000 đồng. Yêu cầu còn lại 400.000 đồng gắn với `GD-C` chưa tạo khoản thu hợp lệ. Bằng chứng được chấp nhận xác định yêu cầu đã hết hạn và không tạo khoản thu.

**Xử lý:** đóng phần dự kiến của yêu cầu đó. Nếu còn cần thu, xử lý nhu cầu thu theo quy trình được phép của cơ sở, không biến yêu cầu hết hạn thành khoản đã thu. Bài không hướng dẫn thao tác thu mới.

**Kết quả:** người bệnh vẫn còn phải trả 400.000 đồng; không phát sinh dòng điều chỉnh tiền.

### Nhánh D. Hết hạn xuất hiện cùng khoản thu đã được chấp nhận

Người bệnh có hai khoản thu hợp lệ 700.000 đồng và 400.000 đồng. Có thêm một thông tin hết hạn chưa rõ nói về yêu cầu hay giao dịch nào, trong khi khoản 400.000 đồng đang có bằng chứng chấp nhận hợp lệ.

**Xử lý:** mở hồ sơ mâu thuẫn, giữ số dư đã chấp nhận là 0 đồng ở phần người bệnh và gắn nhãn đang đối chiếu. Chưa tạo khoản phải thu mới hoặc dòng âm.

**Kết quả nếu kết luận đối chiếu xác định hết hạn chỉ thuộc yêu cầu khác chưa phát sinh thu:** giữ nguyên người bệnh đã thu ròng 1.100.000 đồng. Nếu kết luận khác, chỉ điều chỉnh theo phạm vi và căn cứ được phê duyệt tương ứng; không suy đoán từ tên trạng thái.

### Nhánh E. Chỉ đảo một phần

Người bệnh đã thu hợp lệ 700.000 đồng và 400.000 đồng. Bằng chứng được chấp nhận cùng phê duyệt xác định chỉ 150.000 đồng của giao dịch 400.000 đồng bị đảo; không có điều chỉnh nào khác.

**Xử lý:** thêm đúng một dòng giảm thu 150.000 đồng gắn với giao dịch 400.000 đồng. Phần còn hiệu lực của giao dịch đó là 250.000 đồng.

**Kết quả:** thu ròng người bệnh 950.000 đồng; còn phải trả 150.000 đồng. Tổng thu ròng cả lượt là 1.150.000 đồng; tổng còn phải trả 650.000 đồng, gồm 150.000 của người bệnh và 500.000 của bảo hiểm.

### Nhánh F. Hai giao dịch khác nhau đều được chấp nhận

Người bệnh đã thu 700.000 đồng, còn nghĩa vụ 400.000 đồng. Sau đó xuất hiện hai giao dịch phân biệt, mỗi giao dịch 400.000 đồng, đều có bằng chứng hợp lệ được chấp nhận. Đây không phải một thông tin lặp của cùng giao dịch.

**Xử lý:** không bỏ một khoản thu thật chỉ để số dư bằng 0. Ghi nhận tổng thu, chỉ phân bổ đủ 400.000 đồng còn thiếu; tách 400.000 đồng dư theo đối tượng nộp và hồ sơ có liên quan. Mở nghiệp vụ xử lý khoản dư theo thẩm quyền riêng, không tự hoàn hoặc tự chuyển cho nghĩa vụ khác.

**Kết quả:** tổng thu hợp lệ của người bệnh là 1.500.000 đồng; phân bổ vào nghĩa vụ hiện hành 1.100.000 đồng; khoản dư 400.000 đồng được theo dõi riêng. Công thức rút gọn ở mục 6 không áp dụng nguyên trạng vì nhánh này đã có khoản dư.

## 9. Liên hệ các quy trình y tế mà không làm lẫn phạm vi

### 9.1. Đặt trùng lịch

Hai lịch hẹn trùng không tự chứng minh đã thu hai lần. Cần đối chiếu từng lịch, lượt khám, yêu cầu thu và giao dịch. Hủy một lịch trùng không được xóa giao dịch gắn với lịch đó. Phải xác định khoản thu đang đáp ứng nghĩa vụ nào trước khi quyết định xử lý khoản dư hoặc điều chỉnh.

### 9.2. Gộp hồ sơ người bệnh trùng

Việc gộp hồ sơ phải theo quy trình có con người phê duyệt và dấu vết trước khi thực hiện. Gộp định danh không đồng nghĩa với gộp hai giao dịch thành một hoặc ghi nhận lại các khoản thu. Giữ tham chiếu hồ sơ nguồn, giao dịch gốc và lịch sử phân bổ để một khoản đảo vẫn truy đúng khoản đã thu trước khi gộp.

### 9.3. Hủy dịch vụ đã thu tiền

Hủy chỉ định có thể làm thay đổi nghĩa vụ nếu có quyết định được phép; đảo giao dịch làm thay đổi hiệu lực khoản thu. Đây là hai trục khác nhau. Phải đối chiếu nghĩa vụ hiện hành và thu ròng sau mọi điều chỉnh trước khi xác định còn phải trả hay có khoản dư. Không tạo hoàn tiền chỉ từ việc thấy chỉ định đã hủy, nhất là khi khoản thu liên quan đã bị đảo.

### 9.4. Điều chỉnh kết quả dịch vụ

Kết quả cần giữ phiên bản gốc, bản sửa và căn cứ sửa trong quy trình riêng. Điều chỉnh kết quả không tự chứng minh giá dịch vụ hoặc khoản thu phải thay đổi. Nếu có quyết định nghiệp vụ làm thay đổi phí, quyết định đó phải có liên kết và phê duyệt riêng. Không dùng một sự kiện tiền để ghi đè hoặc làm mất lịch sử kết quả.

### 9.5. Thu hồi quyền truy cập

Người không còn nhiệm vụ xử lý hồ sơ không tiếp tục xem bằng chứng chi tiết. Tuy vậy, thu hồi quyền không xóa lịch sử người đó đã đề nghị hoặc duyệt. Dấu vết cũ vẫn được bảo toàn cho vai trò kiểm tra có thẩm quyền.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả nghiệp vụ | Cách đặc tả lại |
|---|---|---|
| Một trạng thái “đã ghi nhận” dùng cho cả dự kiến và đã thu | Hiểu nhầm người bệnh đã hoàn thành nghĩa vụ | Tách yêu cầu, giao dịch, hiệu lực khoản thu và phân bổ |
| Thấy “thất bại” là xóa khoản thu cũ | Mất lịch sử, có thể làm sai công nợ | Kiểm tra đối tượng, bằng chứng và căn cứ điều chỉnh |
| Thấy “hết hạn” là tạo lại khoản phải thu | Có thể đòi thu trùng | Chỉ thay đổi số dư khi có kết luận được chấp nhận |
| Thông tin đảo lặp tạo thêm dòng âm | Thu ròng giảm nhiều lần cho một sự kiện | Liên kết sự kiện với kết quả xử lý đã tồn tại |
| Đảo một phần nhưng chuyển toàn bộ giao dịch về 0 | Tăng phần còn phải trả quá mức | Lưu giá trị đã đảo và giá trị còn hiệu lực |
| Đẩy số tiền người bệnh bị đảo sang bảo hiểm | Sai trách nhiệm từng bên | Giữ nguyên bảng nghĩa vụ trừ khi có quyết định thay đổi riêng |
| Đánh dấu khoản thu bị đảo thành khoản đã hoàn | Nhầm hai nghiệp vụ, có thể xử lý trùng giá trị | Tách loại điều chỉnh và hồ sơ tương ứng |
| Sửa số tổng mà không sửa phân bổ có liên kết | Báo cáo tổng đúng nhưng nghĩa vụ thành phần sai | Kiểm tra cả cấp giao dịch, nghĩa vụ, bên chịu tiền và lượt khám |
| Đóng ngoại lệ ngay khi thêm dòng điều chỉnh | Quầy và báo cáo còn hiển thị mâu thuẫn | Nghiệm thu số dư và thông tin được phép thông báo trước khi đóng |

## Bài thực hành

Dùng dữ liệu giả lập, không thao tác trên tài khoản thanh toán thật. Mỗi bài độc lập; số tiền đều là VND.

### Bài 1. Phân biệt đóng dự kiến và điều chỉnh thu

Nghĩa vụ người bệnh 900.000 đồng, thu hợp lệ 500.000 đồng. Yêu cầu 400.000 đồng còn lại được ghi nhận dự kiến rồi có bằng chứng thất bại được chấp nhận, chưa có dòng thu nào cho yêu cầu này.

Hãy xác định số dòng điều chỉnh tiền cần tạo, thu ròng, phần còn phải trả và một bằng chứng phải lưu để giải thích việc đóng yêu cầu.

### Bài 2. Đảo một phần và thông tin lặp

Nghĩa vụ người bệnh 1.200.000 đồng, đã thu hợp lệ qua hai giao dịch 800.000 và 400.000 đồng. Có bằng chứng cùng phê duyệt đảo 250.000 đồng của giao dịch 800.000 đồng. Cùng bằng chứng đó được tiếp nhận lại, không có thay đổi mới.

Hãy xác định giá trị còn hiệu lực của từng giao dịch, tổng thu ròng, phần còn phải trả và số dòng giảm thu hợp lệ được tạo. Nêu cách nhận biết đây là thông tin lặp mà không dựa vào việc số tiền bằng nhau.

### Bài 3. Bảo toàn trách nhiệm từng bên

Nghĩa vụ người bệnh 600.000 đồng, bảo hiểm 1.400.000 đồng. Đã thu hợp lệ lần lượt 600.000 và 900.000 đồng. Có bằng chứng cùng phê duyệt đảo toàn bộ khoản 600.000 đồng của người bệnh; không thay đổi quyền lợi bảo hiểm.

Hãy lập bảng nghĩa vụ, thu ròng và số còn phải trả của từng bên sau đảo. Chỉ ra vì sao không thể báo rằng bảo hiểm còn phải trả 1.100.000 đồng.

### Bài 4. Tổng hợp hủy dịch vụ, đảo tiền và khoản dư

Trong một ca độc lập chỉ có phần người bệnh, nghĩa vụ ban đầu là 600.000 đồng, đã thu hợp lệ qua `GD-TH-04` đủ 600.000 đồng. Có hai đầu vào riêng đã được xác thực và phê duyệt: quyết định hủy một dịch vụ làm nghĩa vụ hiện hành giảm còn 300.000 đồng; bằng chứng đảo đúng 100.000 đồng của `GD-TH-04`. Không có điều chỉnh trước, khoản thu khác, khoản hoàn hoặc quyết định hoàn tiền nào. Không có thay đổi hồ sơ định danh hay phiên bản kết quả.

Hãy lập bảng trước/sau gồm nghĩa vụ, thu ròng, phần phân bổ và khoản dư; nêu số tiền của dòng giảm thu do đảo. Viết hai tiêu chí Cho trước–Khi–Thì: một cho kết quả đối chiếu, một cho việc thu ngân chỉ có quyền đề nghị nhưng chưa có quyền duyệt hoàn. Chỉ rõ vì sao không được tự hoàn 300.000 đồng theo giá trị dịch vụ bị hủy và cần giữ những liên kết nào. Không mô tả thao tác chuyển tiền.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

- **Bài 1:** không tạo dòng giảm thu; thu ròng 500.000 đồng; người bệnh còn phải trả 400.000 đồng. Lưu tham chiếu bằng chứng thất bại đã được chấp nhận gắn với đúng yêu cầu/giao dịch dự kiến.
- **Bài 2:** giao dịch 800.000 còn hiệu lực 550.000 đồng; giao dịch 400.000 giữ nguyên. Tổng thu ròng 950.000 đồng, còn phải trả 250.000 đồng. Chỉ một dòng giảm thu 250.000 đồng; nhận biết lặp qua tham chiếu sự kiện, giao dịch gốc và kết quả xử lý đã tồn tại.
- **Bài 3:** người bệnh còn phải trả 600.000 đồng, thu ròng 0; bảo hiểm còn phải trả 500.000 đồng, thu ròng 900.000 đồng. Tổng còn phải trả là 1.100.000 đồng nhưng không phải toàn bộ nghĩa vụ bảo hiểm. Tổng 900.000 đã thu ròng cộng 1.100.000 còn phải trả bằng nghĩa vụ 2.000.000 đồng.
- **Bài 4:** kết quả sau khi cả hai quyết định được ghi nhận như sau:

| Chỉ tiêu | Trước | Sau |
|---|---:|---:|
| Nghĩa vụ hiện hành | 600.000 | 300.000 |
| Thu ròng hợp lệ | 600.000 | 500.000 |
| Phân bổ vào nghĩa vụ hiện hành | 600.000 | 300.000 |
| Còn phải trả | 0 | 0 |
| Khoản dư theo dõi riêng | 0 | 200.000 |

  Dòng giảm thu do đảo là 100.000 đồng, tham chiếu `GD-TH-04` và hồ sơ duyệt đảo; dòng thu gốc 600.000 đồng vẫn được giữ. Quyết định hủy làm đổi nghĩa vụ, không phải một dòng đảo thêm 300.000 đồng. Đối chiếu mở rộng là 500.000 thu ròng = 300.000 phân bổ + 200.000 dư. Không gọi khoản dư này là công nợ phải thu âm.

  Hai tiêu chí chấp nhận mẫu:

  1. **Cho trước** các đầu vào riêng nêu trong đề, **khi** đối chiếu hoàn tất, **thì** nghĩa vụ là 300.000, thu ròng 500.000, còn phải trả 0, khoản dư 200.000 và chưa có khoản hoàn. Hoàn 300.000 theo giá trị hủy sẽ bỏ qua 100.000 đã bị đảo nên không phù hợp dữ liệu hiện hành.
  2. **Cho trước** thu ngân chỉ có quyền đề nghị và không có quyết định hoàn, **khi** thu ngân lập hồ sơ khoản dư, **thì** chỉ ghi đề nghị chờ duyệt, không phát sinh dòng hoàn và không được tự duyệt. Giữ liên kết giữa dịch vụ hủy, quyết định đổi nghĩa vụ, giao dịch gốc, bằng chứng đảo, phân bổ trước/sau và hồ sơ khoản dư để người được cấp quyền đối chiếu được toàn bộ.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao mã yêu cầu thu đã tồn tại chưa chứng minh người bệnh đã hoàn thành nghĩa vụ?
2. Khi có thông tin hết hạn chưa rõ đối tượng nhưng khoản thu đang có bằng chứng chấp nhận, quầy nên hiển thị và xử lý thế nào?
3. Vì sao hai giao dịch khác mã, cùng số tiền và cùng lượt khám không thể bị coi là một sự kiện lặp chỉ vì giống số tiền?
4. Đảo giao dịch và hoàn tiền khác nhau ở căn cứ nghiệp vụ nào? Điều gì có thể sai nếu gộp hai loại này?
5. Nhật ký truy cập đầy đủ có thay được dòng sổ gốc và hồ sơ phê duyệt điều chỉnh không? Vì sao?
6. Gộp hồ sơ người bệnh hoặc sửa phiên bản kết quả có tự tạo quyền đổi phân bổ tiền không? Cần giữ gì để kiểm tra lại?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã yêu cầu chỉ chứng minh nhu cầu thu đã được ghi nhận, chưa chứng minh có khoản thu được chấp nhận và phân bổ. Cần chỉ ra dòng thu hợp lệ cùng bằng chứng và nghĩa vụ mà nó đáp ứng trước khi giảm số còn phải trả.
2. Giữ số dư đã chấp nhận, gắn nhãn đang đối chiếu và mở ngoại lệ để làm rõ đối tượng, kết luận. Không biến thông tin chưa rõ thành dòng âm, khoản phải thu mới hoặc lời yêu cầu thu lại vì chưa có căn cứ thay đổi hiệu lực khoản thu.
3. Chúng có thể là hai khoản thu thực sự riêng biệt. Phải nhận diện bằng tham chiếu sự kiện, giao dịch gốc và kết quả xử lý; nếu cả hai được chấp nhận thì ghi đủ rồi tách khoản dư, không bỏ một giao dịch để ép số dư về 0.
4. Đảo dựa trên bằng chứng được chấp nhận về việc giảm hiệu lực khoản thu gốc; hoàn là nghiệp vụ trả giá trị theo quyết định riêng. Gộp chúng có thể khiến một phần giá trị vừa bị đảo vừa được tính hoàn thêm, đồng thời làm sai hồ sơ giải thích số tiền.
5. Không. Nhật ký cho biết hoạt động truy cập/sử dụng, còn dòng sổ và hồ sơ duyệt giải thích giá trị, lý do và thẩm quyền thay đổi. Ba loại phải liên kết được nhưng không thay thế nhau; có ghi nhật ký không đồng nghĩa có quyền duyệt.
6. Không. Gộp hồ sơ cần phê duyệt và giữ tham chiếu nguồn; sửa kết quả phải giữ bản gốc, bản sửa và căn cứ riêng. Nếu thực sự có thay đổi phí/phân bổ, cần quyết định được phép độc lập và liên kết tới nghĩa vụ, giao dịch, dòng điều chỉnh cùng lịch sử phân bổ, không suy ra quyền đó từ thao tác gộp/sửa.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt được lớp yêu cầu, giao dịch dự kiến, khoản thu đã chấp nhận và phân bổ; không còn nhãn “đã ghi nhận” thiếu đối tượng.
- [ ] Mỗi sự kiện tiền có tham chiếu bằng chứng giả lập đã xác thực, giao dịch gốc và kết luận được chấp nhận, không đối chiếu chỉ bằng số tiền.
- [ ] Thất bại/hết hạn khi chưa tạo khoản thu không sinh dòng giảm thu; thông tin mâu thuẫn mở ngoại lệ mà chưa đổi giá trị đã chấp nhận.
- [ ] Mọi dòng giảm thu chỉ rõ loại sửa lỗi/đảo, dòng gốc, số tiền, bên bị ảnh hưởng và phê duyệt; không dùng chung hồ sơ với hoàn tiền.
- [ ] Ca đảo một phần và vượt phần còn hiệu lực đều được kiểm chứng; tổng giảm hợp lệ không vượt khoản thu gốc.
- [ ] Nhận lại cùng bằng chứng không tạo tác động tiền thứ hai; hai giao dịch riêng biệt không bị bỏ sót vì trùng số tiền.
- [ ] Thu ròng, phân bổ và số còn phải trả đối chiếu riêng người bệnh/bảo hiểm; ca có khoản dư dùng đối chiếu mở rộng và không tự hoàn.
- [ ] Quyền xem, đề nghị, duyệt và thông báo được phân biệt; thu hồi quyền không làm mất dấu vết người từng xử lý.
- [ ] Dòng gốc, lịch hẹn, lượt khám, chỉ định và phiên bản kết quả được bảo toàn; gộp hồ sơ có phê duyệt và không ghi thu lại.
- [ ] Mọi ví dụ chỉ dùng dữ liệu giả lập và tham chiếu mờ; không có thông tin thanh toán/người bệnh thật hoặc hướng dẫn kỹ thuật thanh toán, chẩn đoán, điều trị.

## 10. Kết luận

Phân tích đúng giao dịch thất bại, hết hạn hoặc bị đảo bắt đầu từ việc làm rõ “đã ghi nhận” ở lớp nào. Chưa có khoản thu hợp lệ thì không tạo dòng đảo thu; đã có khoản thu hợp lệ thì mọi thay đổi cần đúng bằng chứng, đúng dòng gốc, đúng thẩm quyền và đúng phần tiền. Giữ lịch sử, đối chiếu riêng từng bên chịu tiền và không để trạng thái thanh toán tự viết lại lịch hẹn, lượt khám, chỉ định hoặc kết quả là nền tảng để xử lý ngoại lệ nhất quán.

## Tài liệu tham khảo

Các nguồn dưới đây phục vụ đối chiếu khái niệm và phạm vi dữ liệu, không phải quy định nghiệp vụ thanh toán tại Việt Nam hay chỉ dẫn tích hợp cổng thanh toán. Công thức, trạng thái và tiêu chí chấp nhận trong bài là quy ước của mô hình học tập; không tuyên bố chúng là quy tắc bắt buộc của FHIR.

1. [HL7 FHIR R4 — Account, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/account.html): tra cứu vai trò tài khoản, các bên chịu trách nhiệm và ranh giới giữa dữ liệu trao đổi với tính số dư nội bộ.
2. [HL7 FHIR R4 — PaymentReconciliation, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/paymentreconciliation.html): tra cứu liên kết khoản chi trả bảo hiểm với thành phần để đối chiếu; phân biệt quyết định quyền lợi với việc đã phát sinh thanh toán, không suy thành quy trình đảo/hoàn tại quầy.
3. [HL7 FHIR R4 — AuditEvent, Background and Context](https://hl7.org/fhir/R4/auditevent.html): tra cứu mục đích nhật ký bảo mật, dấu vết tác nhân/hoạt động và giới hạn truy cập nhật ký; không thay cho sổ tiền hay phê duyệt nghiệp vụ.
