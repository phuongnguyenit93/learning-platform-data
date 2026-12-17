# Phê duyệt điều chỉnh và phân tách người sửa với người duyệt

> **Trọng tâm bài học:** Người đã tham gia chuẩn bị bản điều chỉnh không được tự phê duyệt bản đó bằng một tài khoản, vai trò hoặc giấy ủy quyền khác. **Nguyên tắc cốt lõi:** Phê duyệt phải gắn với một gói điều chỉnh cố định và một phiên bản nguồn xác định; chỉ phát hành khi tính độc lập, thẩm quyền và gói được duyệt vẫn hợp lệ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tách quyết định phê duyệt hành chính khỏi việc sửa, phát hành và thông báo bản điều chỉnh.
- Lập điều kiện chặn tự duyệt theo định danh con người, phạm vi đơn vị và lịch sử tham gia hồ sơ.
- Chỉ rõ dữ liệu bị khóa khi gửi duyệt và khi nào phải lấy phê duyệt mới.
- Mô tả bằng dữ liệu giả lập một luồng duyệt thành công, một lần tự duyệt bị chặn và một trường hợp phiên bản nguồn đã thay đổi.
- Đối chiếu quyền truy cập và số tiền từng bên để chứng minh điều chỉnh kết quả không tự thực hiện gộp hồ sơ, đổi lịch hẹn, hủy dịch vụ hoặc hoàn tiền.

## 1. Phạm vi của bài học

Khi một kết quả đã được phát hành cần điều chỉnh, cơ sở y tế phải biết ai đề nghị, ai chuẩn bị bản thay thế, ai cho phép phát hành và chính xác phiên bản nào đã được duyệt. Một nút “Duyệt” hoặc một cột tên người duyệt chưa đủ để chứng minh trách nhiệm này.

Bài học thuộc phạm vi phân tích vận hành cơ sở y tế: từ đặt lịch, tiếp nhận, quản lý lượt khám và chỉ định dịch vụ đến trả kết quả, cấp phát thuốc, viện phí và đối chiếu quyền lợi bảo hiểm. Trong chuỗi đó, bài này chỉ phân tích **cửa kiểm soát hành chính trước khi phát hành bản điều chỉnh kết quả**. Kiến thức BA nền tảng được xem là đã có ở BUSINESS_ANALYSIS.

Toàn bộ mã, con người, tài liệu và số tiền trong bài là giả lập. Nội dung kết quả và quyết định chuyên môn được coi là dữ liệu đóng do bộ phận có thẩm quyền cung cấp. Bài không mô tả cách tạo, kiểm tra chuyên môn, chẩn đoán, xét nghiệm hay điều trị. Dấu xác nhận chuyên môn, nếu quy trình cơ sở yêu cầu, là đầu vào tham chiếu; người duyệt hành chính không thay thế thẩm quyền đó.

## 2. Xác định đúng đối tượng trước khi phân quyền

Không thể phân tách trách nhiệm nếu màn hình chỉ có một mã chung cho toàn bộ hành trình người bệnh.

| Đối tượng nghiệp vụ | Ý nghĩa trong luồng điều chỉnh | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh `NB-028` | Đối tượng mà kết quả đang liên kết tới | Hai hồ sơ cùng tên chưa phải một người; không được tự gộp trong bước duyệt |
| Lịch hẹn `LH-028` | Cam kết về thời gian phục vụ đã đặt | Đổi hoặc hủy lịch không tự đổi trạng thái kết quả |
| Lượt khám `LK-028` | Ngữ cảnh phục vụ thực tế của kết quả | Cùng người bệnh nhưng lượt khác không được dùng thay |
| Chỉ định dịch vụ `CD-028` | Yêu cầu dịch vụ liên quan đến kết quả | Duyệt điều chỉnh không sinh thêm một dịch vụ có thu phí |
| Kết quả logic `KQ-028` | Đối tượng kết quả có lịch sử phiên bản | Không phải tệp có thể ghi đè để mất lịch sử |
| Phiên bản `KQ-028/v1` | Bản cụ thể đã phát hành | Không được hiểu là “bản mới nhất tại thời điểm ai đó mở màn hình” |
| Yêu cầu điều chỉnh `DC-028` | Hồ sơ kiểm soát thay đổi từ một bản nguồn sang bản đề xuất | Không đồng nhất với quyết định duyệt hoặc giao dịch hoàn tiền |

Trong tình huống này, các liên kết người bệnh, lượt khám và chỉ định phải giữ nguyên. Nếu phát hiện liên kết sai hoặc nghi có hồ sơ trùng, người xử lý tạm dừng yêu cầu, ghi vấn đề và chuyển sang quy trình xác minh định danh riêng. Phê duyệt điều chỉnh không cấp quyền chuyển kết quả sang người khác.

Nếu có hai lịch hẹn trùng cho cùng người bệnh, nhân viên tiếp nhận xử lý xung đột lịch ở luồng đặt lịch. Không xóa một lịch rồi cho rằng chỉ định hoặc kết quả của lượt tương ứng đã tự biến mất.

## 3. Bốn quyết định không được gom vào một nút

### 3.1. Chuẩn bị bản đề xuất

Người được giao chuẩn bị cập nhật **hồ sơ đề nghị điều chỉnh**: lý do hành chính, tham chiếu bản nguồn, tài liệu thay thế được cung cấp hợp lệ và phạm vi người nhận cần xử lý lại. Người này không chỉnh trực tiếp bản đã phát hành.

Khi có tài liệu chuyên môn thay thế, hệ thống chỉ nhận tham chiếu đến tài liệu đã được bộ phận có thẩm quyền cung cấp. Bài học không định nghĩa tiêu chuẩn đánh giá nội dung đó.

### 3.2. Phê duyệt hành chính

Người duyệt xác nhận rằng gói đề nghị đủ điều kiện theo chính sách cơ sở: đúng phạm vi đơn vị, đủ căn cứ hành chính, đúng phiên bản, có các tham chiếu bắt buộc và không xung đột phân tách vai trò. Kết quả là một quyết định có danh tính, thời điểm, phạm vi và lý do.

Phê duyệt hành chính không biến người duyệt thành tác giả nội dung, không cấp quyền xem tất cả dữ liệu người bệnh và không thay thế bất kỳ xác nhận chuyên môn bắt buộc nào.

### 3.3. Phát hành phiên bản mới

Dịch vụ phát hành chỉ thực hiện gói đã được duyệt còn hiệu lực. Hệ thống tạo bản mới, liên kết với bản nguồn, cập nhật bản hiện hành và lưu sự kiện phát hành. Dịch vụ kỹ thuật không được tự sinh quyết định thay cho người duyệt.

### 3.4. Phân phối và xác nhận tiếp nhận

Sau phát hành, hệ thống gửi thông báo qua kênh hợp lệ, cập nhật quyền truy cập và theo dõi nơi nhận nào đã tiếp nhận. “Đã duyệt”, “đã phát hành”, “đã gửi” và “đã được nơi nhận xác nhận” là bốn dữ kiện khác nhau. Gửi lỗi cần xử lý lại khâu phân phối, không tạo thêm một phiên bản kết quả chỉ để thử gửi lần nữa.

## 4. Phân tách theo con người và theo từng yêu cầu

NIST SP 800-53, kiểm soát AC-5, đặt nền tảng cho việc xác định các nhiệm vụ phải phân tách và thiết kế quyền truy cập tương ứng. Từ nguyên tắc đó, phần dưới xây dựng **chính sách giả lập cho bài học**, không khẳng định đây là quy định pháp lý áp dụng chung cho mọi cơ sở. Xem [NIST SP 800-53 Rev. 5, bản kiểm soát dẫn xuất từ OSCAL, AC-5](https://csrc.nist.gov/CSRC/media/Projects/risk-management/800-53%20Downloads/800-53r5/SP_800-53_v5_1-derived-OSCAL.pdf).

### 4.1. Tập người không được duyệt

Với mỗi yêu cầu `DC`, hệ thống giữ tập người tham gia chuẩn bị gồm:

- Người tạo yêu cầu.
- Mọi người đã thay đổi dữ liệu của gói đề nghị, kể cả sửa ở vòng bị trả về trước đó.
- Người gửi yêu cầu sang hàng đợi phê duyệt.

Theo chính sách giả lập này, **người duyệt không được thuộc tập trên trong suốt vòng đời yêu cầu**. Chỉ xem hoặc ghi nhận xét không sửa gói đề nghị không tự động biến người xem thành người sửa. Tuy nhiên, các xung đột lợi ích khác vẫn được xử lý theo chính sách tổ chức.

So sánh phải dùng mã con người thống nhất `person_id`, không chỉ `username`. Hai tài khoản của cùng người, tài khoản thuộc hai cơ sở hoặc thao tác “đóng vai vai trò khác” vẫn là một con người. Tài khoản dùng chung làm mất khả năng chứng minh tính độc lập nên không được dùng để chuẩn bị hoặc duyệt trong mô hình này.

Ví dụ: người `P-101` dùng tài khoản `soan.101` để chuẩn bị yêu cầu, rồi dùng `quanly.101` có quyền quản lý để duyệt. Dù tên tài khoản và vai trò khác nhau, hệ thống vẫn từ chối vì cùng `person_id = P-101`.

### 4.2. Ma trận quyền tối thiểu

| Vai trò | Chuẩn bị gói điều chỉnh | Quyết định hành chính | Phát hành | Quyền xem |
|---|---|---|---|---|
| Nhân viên chuẩn bị được phân công | Có, khi yêu cầu cho phép sửa | Không đối với yêu cầu mình đã tham gia chuẩn bị | Không | Đúng hồ sơ được giao, đủ cho nhiệm vụ |
| Người duyệt hành chính độc lập | Không sửa gói đang duyệt; có thể trả về | Có nếu đủ thẩm quyền, độc lập và đúng phạm vi | Không trực tiếp ghi đè kết quả | Gói duyệt và bằng chứng hành chính cần thiết |
| Bộ phận có thẩm quyền chuyên môn | Cung cấp tham chiếu xác nhận theo quy trình riêng | Không được mặc nhiên coi là người duyệt hành chính | Theo quy trình riêng ngoài phạm vi bài | Theo nhiệm vụ chuyên môn được cấp quyền |
| Dịch vụ phát hành | Không thay đổi gói đã duyệt | Không | Chỉ thực thi quyết định hợp lệ | Dữ liệu tối thiểu để phát hành |
| Nhân viên tiếp nhận | Ghi nhận phản ánh nếu được phép | Không | Không | Trạng thái trả kết quả và thông tin phục vụ tối thiểu |
| Nhân viên viện phí | Không | Không | Không | Mã dịch vụ, trạng thái giao dịch, phân bổ trách nhiệm thanh toán |
| Quản trị truy cập | Không vì có quyền quản trị mà được sửa | Không vì có quyền quản trị mà được duyệt | Không | Cấu hình quyền; không mặc định được đọc nội dung kết quả |
| Người kiểm tra nhật ký | Không | Không | Không | Nhật ký theo nhiệm vụ kiểm tra, được hạn chế dữ liệu nhạy cảm |

Vai trò chỉ là điều kiện đầu tiên. Mỗi lần quyết định còn phải kiểm tra cơ sở, đơn vị được giao, trạng thái yêu cầu, thời hạn ủy quyền, quyền truy cập hồ sơ và tập người tham gia chuẩn bị.

### 4.3. Ủy quyền và thiếu người trực

Một ủy quyền hợp lệ cần nêu người ủy quyền, người nhận, phạm vi, quyền được giao, thời điểm bắt đầu và kết thúc, căn cứ và trạng thái thu hồi. Hệ thống lưu cả người thực hiện thực tế lẫn người mà thẩm quyền được ủy quyền từ đó.

Người nhận ủy quyền vẫn phải độc lập với nhóm chuẩn bị. Người sửa không được nhận ủy quyền duyệt chính yêu cầu mình vừa sửa. Việc đổi người được giao không xóa lịch sử tham gia của họ.

Nếu không có người duyệt độc lập đủ thẩm quyền, yêu cầu tiếp tục chờ hoặc được chuyển đến tuyến thay thế đã được phê duyệt trước theo chính sách cơ sở. Không dùng mật khẩu người khác, không cấp quyền tạm để tự duyệt và không coi quá hạn xử lý là lý do tự động thông qua. Bài học không thiết kế cơ chế bỏ qua nguyên tắc độc lập.

## 5. Gói gửi duyệt phải cố định được

Người duyệt cần biết mình đang chấp thuận cái gì. Vì vậy, một yêu cầu có thể có nhiều **lần gửi duyệt**, mỗi lần gắn với một gói cố định.

| Dữ liệu | Ví dụ giả lập | Mục đích kiểm soát |
|---|---|---|
| Mã yêu cầu | `DC-028` | Liên kết các vòng xử lý |
| Mã lần gửi | `DC-028/S2` | Phân biệt gói đã gửi trước và sau khi sửa |
| Kết quả và phiên bản nguồn | `KQ-028/v1` | Không duyệt mơ hồ trên “bản hiện tại” |
| Liên kết đối tượng | `NB-028`, `LK-028`, `CD-028` | Ngăn lẫn hồ sơ, lượt hoặc dịch vụ |
| Tham chiếu tài liệu đề xuất | `DOC-028-B` và dấu kiểm tra toàn vẹn | Khóa đúng tài liệu được đưa vào gói |
| Lý do hành chính | `THAY_THE_TAI_LIEU_DA_DUOC_CUNG_CAP` | Phân loại và truy vết, không mô tả kết luận chuyên môn |
| Tham chiếu xác nhận chuyên môn nếu bắt buộc | `XN-028-B` | Chứng minh có đầu vào được cung cấp đúng nguồn; không tự suy diễn ý nghĩa chuyên môn |
| Tập người chuẩn bị | `P-101`, `P-102` | Kiểm tra phân tách vai trò |
| Chính sách và phạm vi | `POL-DC-03`, cơ sở `CS-A` | Biết bộ quy tắc nào dùng khi quyết định |
| Kế hoạch phân phối | Nhóm nhận, kênh và quyền truy cập tại thời điểm thực hiện | Tránh lấy quyền xem cũ làm quyền gửi mới |

Mã kiểm tra toàn vẹn giúp phát hiện thay đổi dữ liệu, nhưng không thay thế danh tính người duyệt, quyền hợp lệ hoặc bằng chứng quyết định. Tương tự, một ảnh chữ ký dán trong tệp không tự chứng minh đã qua phân tách vai trò.

Khi người duyệt bấm quyết định, hệ thống kiểm tra gói chưa thay đổi. Nếu lý do, tài liệu, liên kết, xác nhận bắt buộc hoặc phạm vi phát hành thay đổi, gói cũ không được tiếp tục sử dụng. Phải rút hoặc trả về để tạo lần gửi mới. Không cho sửa lặng lẽ rồi giữ nguyên quyết định cũ.

## 6. Vòng đời phê duyệt hành chính

Các mã dưới đây là **trạng thái nội bộ của yêu cầu điều chỉnh**, không phải danh mục trạng thái chuẩn của kết quả FHIR.

```mermaid
stateDiagram-v2
    [*] --> NHAP
    NHAP --> CHO_DUYET: Gửi gói cố định
    CHO_DUYET --> TRA_VE: Cần bổ sung, có lý do
    TRA_VE --> NHAP: Chuẩn bị lần gửi mới
    CHO_DUYET --> TU_CHOI: Không chấp thuận, có lý do
    CHO_DUYET --> DA_DUYET: Đủ điều kiện và người duyệt độc lập
    CHO_DUYET --> DA_RUT: Người có quyền rút yêu cầu
    DA_DUYET --> CAN_DUYET_LAI: Đầu vào hoặc thẩm quyền không còn hợp lệ
    CAN_DUYET_LAI --> NHAP: Lập gói cập nhật
    DA_DUYET --> DA_PHAT_HANH: Kiểm tra lại và tạo phiên bản mới
    TU_CHOI --> [*]
    DA_RUT --> [*]
    DA_PHAT_HANH --> [*]
```

### 6.1. Ý nghĩa từng nhánh

- **Trả về:** Hồ sơ chưa đủ điều kiện, có thể bổ sung; giữ nguyên quyết định trả về và gói cũ trong lịch sử. Không coi thao tác bổ sung là sửa một gói vẫn đang chờ duyệt.
- **Từ chối:** Kết thúc yêu cầu theo chính sách giả lập này. Nếu phát sinh yêu cầu mới, tạo mã mới có liên kết đến yêu cầu đã bị từ chối; không xóa tập người tham gia để né nguyên tắc độc lập cho cùng công việc.
- **Đã duyệt:** Có quyết định hợp lệ cho một gói cụ thể, nhưng chưa có bằng chứng bản mới đã được phát hành.
- **Cần duyệt lại:** Bằng chứng cũ còn trong lịch sử nhưng không còn được dùng để phát hành gói hiện tại.
- **Đã phát hành:** Bản mới đã được ghi nhận là bản hiện hành. Tiến độ thông báo được theo dõi ở hồ sơ phân phối riêng.

Lỗi kỹ thuật khi phát hành không nhất thiết làm mất quyết định. Nếu gói, phiên bản nguồn và các điều kiện còn nguyên thì có thể thử lại có kiểm soát. Nếu phát hiện nguồn đã đổi hoặc quyền không còn hợp lệ thì chuyển sang `CAN_DUYET_LAI`, không thử lại bằng quyết định cũ.

### 6.2. Những điều kiện cần kiểm tra tại hai thời điểm

| Điều kiện | Khi quyết định | Ngay trước khi phát hành |
|---|---|---|
| Người duyệt khác người chuẩn bị theo định danh thực | Bắt buộc | Kiểm tra quyết định vẫn thỏa chính sách |
| Quyền duyệt và ủy quyền còn hiệu lực | Bắt buộc | Theo chính sách giả lập này, phải còn hiệu lực |
| Gói đúng lần gửi và không thay đổi | Bắt buộc | Bắt buộc |
| Phiên bản nguồn vẫn là nguồn được phép thay thế | Bắt buộc | Bắt buộc |
| Các tham chiếu bắt buộc tồn tại, hợp lệ với gói | Bắt buộc | Bắt buộc |
| Không có phát hành khác đã thắng trên cùng bản nguồn | Kiểm tra trạng thái đã biết | Kiểm tra nguyên tử với thao tác phát hành |
| Quyền của người nhận, kênh và phạm vi chia sẻ | Kiểm tra kế hoạch | Kiểm tra lại trước mỗi lần cấp truy cập hoặc gửi |

Việc kiểm tra hiệu lực quyền ngay trước phát hành là lựa chọn của mô hình học tập này. Cơ sở thực tế cần quy định rõ hiệu lực của quyết định khi người duyệt chuyển công tác, hết ủy quyền hoặc tài khoản bị khóa; không để mỗi màn hình tự diễn giải.

## 7. Lưu vết: chứng minh ai duyệt bản nào

Một bản ghi quyết định nên có ít nhất:

- Mã quyết định, mã yêu cầu, mã lần gửi và định danh gói cố định.
- Kết quả nguồn có phiên bản, tham chiếu bản đề xuất và các bằng chứng đi kèm.
- Định danh con người thực hiện, tài khoản sử dụng, vai trò và phạm vi thẩm quyền tại thời điểm quyết định.
- Thông tin ủy quyền nếu có, thời điểm quyết định có múi giờ, kết quả và lý do.
- Kết quả kiểm tra phân tách vai trò, chính sách áp dụng và tham chiếu sự kiện kiểm soát.
- Liên kết tới lần phát hành thực tế hoặc lý do quyết định không được dùng.

Lịch sử tham gia, quyết định trả về, từ chối, duyệt thành công và lần tự duyệt bị chặn đều cần được bảo vệ khỏi sửa/xóa tùy tiện. Nếu ghi nhận sai lý do hoặc sai thông tin hành chính của quyết định, bổ sung bản đính chính liên kết thay vì ghi đè bằng chứng cũ. Thời gian lưu và quyền khai thác nhật ký do chính sách cơ sở quy định; bài không đặt một thời hạn pháp lý chung.

HL7 FHIR R4 phân biệt hai góc nhìn: **Provenance** ghi ngữ cảnh tạo hoặc sửa một phiên bản tài nguyên; **AuditEvent** ghi các sự kiện phục vụ kiểm tra an ninh và sử dụng hệ thống. Đây là cơ sở tham khảo để tách dấu vết nguồn gốc bản điều chỉnh khỏi nhật ký xem, gửi, duyệt và bị từ chối truy cập. Không suy ra rằng chỉ cần tạo hai tài nguyên là đã đáp ứng toàn bộ chính sách phê duyệt. Xem [FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html) và [FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Nhật ký không nên chép toàn văn kết quả vào thông báo lỗi. Người kiểm tra có thể lần theo mã tham chiếu qua quyền riêng, còn nhân viên tiếp nhận chỉ thấy trạng thái và việc cần xử lý. Bản cũ được lưu để truy vết nhưng không mặc nhiên được mở cho mọi người từng có liên hệ với lịch hẹn.

## 8. Sản phẩm mẫu: một lần tự duyệt bị chặn, một lần phát hành hợp lệ

### 8.1. Dữ kiện đầu vào

Cơ sở giả lập `CS-A` đang có:

| Thành phần | Dữ kiện |
|---|---|
| Liên kết nghiệp vụ | `NB-028` → `LH-028` → `LK-028` → `CD-028` |
| Kết quả hiện hành | `KQ-028/v1`, đã phát hành; tài liệu `DOC-028-A` |
| Đầu vào thay thế | Bộ phận có thẩm quyền đã cung cấp tài liệu đóng `DOC-028-B` và tham chiếu xác nhận `XN-028-B`; không mở nội dung trong bài |
| Yêu cầu | `DC-028`, thay tài liệu theo đầu vào được cung cấp; không đổi người bệnh, lượt khám hay chỉ định |
| Người chuẩn bị | `P-101` tạo và soạn; `P-102` bổ sung trường hành chính |
| Người gửi duyệt | `P-101` |
| Người duyệt dự kiến | `P-201`, đúng phạm vi `CS-A`, quyền còn hiệu lực và chưa tham gia chuẩn bị |
| Chính sách | `POL-DC-03`, cấm người trong tập chuẩn bị tự duyệt |
| Tiền dịch vụ | 600.000 đồng: người bệnh chịu 200.000 đồng; bên bảo hiểm giả lập chịu 400.000 đồng |
| Thu và công nợ | Đã thu người bệnh 200.000 đồng; chưa nhận tiền bảo hiểm, còn phải thu bảo hiểm 400.000 đồng |

Phân bổ trên là dữ liệu đã được xác lập trong tình huống, không phải quy tắc tính quyền lợi bảo hiểm ngoài thực tế.

### 8.2. Diễn biến và điểm kiểm soát

1. `P-101` tạo bản nháp `DC-028`; hệ thống gắn nguồn `KQ-028/v1` và ghi nhận người tạo.
2. `P-102` bổ sung thông tin hành chính, được thêm vào tập người chuẩn bị. Không có dữ liệu nào của `v1` bị ghi đè.
3. `P-101` gửi gói `DC-028/S1`, khóa các thành phần cần duyệt. Người nhận thông báo chỉ được xem gói theo quyền đã cấp.
4. `P-101` thử duyệt bằng một tài khoản quản lý khác. Hệ thống quy về cùng người `P-101`, từ chối thao tác và ghi sự kiện. Yêu cầu vẫn `CHO_DUYET`, không tạo quyết định chấp thuận.
5. `P-201` mở đúng gói `S1`. Người này kiểm tra điều kiện hành chính và các tham chiếu bắt buộc, không chỉnh gói và không đánh giá nội dung chuyên môn thay bộ phận chịu trách nhiệm.
6. Nếu đủ điều kiện, `P-201` tạo quyết định `QD-028-1` cho `S1`. Yêu cầu chuyển `DA_DUYET`; `v1` chưa tự biến thành `v2`.
7. Dịch vụ phát hành kiểm tra lại nguồn, tính toàn vẹn gói, quyền và quyết định. Khi thành công, tạo `KQ-028/v2`, gắn `DOC-028-B`, lưu quan hệ kế thừa `v1` và bản ghi phát hành `PH-028-1`.
8. Con trỏ bản hiện hành trỏ tới `v2`. `v1` vẫn còn trong lịch sử, được đánh dấu đã có bản thay thế và chỉ mở theo quyền phù hợp. Trạng thái phát hành và lịch sử không do nhân viên chuẩn bị tự sửa.
9. Hệ thống phân phối bản mới theo kế hoạch và quyền còn hiệu lực, ghi nhận từng đích gửi. Chứng từ viện phí không tự thay đổi.

Kết quả chấp nhận của luồng thành công: một yêu cầu, một gói đã duyệt, một quyết định có hiệu lực được dùng và **đúng một lần phát hành mới**. Việc gửi lại thông báo không làm tăng số phiên bản.

### 8.3. Nhánh trả về

Nếu thiếu tham chiếu hành chính bắt buộc, `P-201` trả về kèm lý do. `P-101` bổ sung bản nháp rồi gửi `S2`. Quyết định trả về của `S1` còn trong lịch sử. Người duyệt phải xem và quyết định trên `S2`, không có nút “dùng lại phê duyệt trước” khi chưa từng có quyết định hợp lệ cho gói mới.

Nếu chính `P-201` sửa dữ liệu gói thay vì trả về, người này trở thành người chuẩn bị và không còn đủ điều kiện duyệt yêu cầu đó. Hệ thống cần chuyển cho một người khác đủ thẩm quyền, không xóa dấu vết sửa của `P-201`.

### 8.4. Nhánh nguồn đã đổi

Giả sử `QD-028-1` được lập cho nguồn `v1`, nhưng trước phát hành, một yêu cầu khác đã hợp lệ phát hành bản mới trên cùng kết quả. `DC-028` không được tiếp tục thay thế `v1` như thể chưa có thay đổi.

Hệ thống chặn lần phát hành, đánh dấu cần duyệt lại và giữ quyết định cũ để truy vết. Người được giao phải đối chiếu lại ngữ cảnh hành chính trên nguồn hiện hành và lấy các đầu vào cần thiết theo quy trình riêng, rồi lập gói mới. Không tự đổi trường nguồn của quyết định đã ký.

FHIR R4 mô tả kiểm soát tranh chấp phiên bản bằng ETag và If-Match, đồng thời cho phép máy chủ công bố các mức hỗ trợ phiên bản khác nhau. Khi triển khai tích hợp, cần xác nhận khả năng thực tế; quy tắc nghiệp vụ vẫn là “không dùng duyệt của bản nguồn cũ để phát hành lên bản nguồn khác”. Xem [FHIR R4, Managing Resource Contention](https://hl7.org/fhir/R4/http.html#concurrency).

### 8.5. Bộ đầu ra hành chính và lý do thiết kế

Với nhánh thành công ở mục 8.2, bộ hồ sơ bàn giao cho vận hành phải cho phép đối chiếu đầy đủ các dòng sau. Hai nhánh ở mục 8.3 và 8.4 là các khả năng thay thế, không cộng chung sự kiện của chúng vào nhánh thành công.

| Đầu ra | Giá trị đã hoàn tất của nhánh thành công | Điều kiện nghiệm thu |
|---|---|---|
| Yêu cầu và liên kết | `DC-028`; `NB-028`, `LK-028`, `CD-028`; trạng thái `DA_PHAT_HANH` | Không đổi định danh hoặc tạo thêm chỉ định |
| Gói được quyết định | `DC-028/S1`; nguồn `KQ-028/v1`; tài liệu `DOC-028-B`; xác nhận `XN-028-B`; chính sách `POL-DC-03` | Gói được cố định; mỗi tham chiếu dẫn đúng phiên bản đã đưa vào gói |
| Tập người chuẩn bị | `P-101`, `P-102` | Có lịch sử tạo, sửa và gửi; không bỏ người tham gia ở vòng trước |
| Sự kiện từ chối tự duyệt | Chủ thể thực `P-101`; yêu cầu `DC-028`; kết quả bị chặn | Không sinh quyết định chấp thuận; có tài khoản, thời điểm có múi giờ và lý do trong nhật ký |
| Quyết định hợp lệ | `QD-028-1`; gói `S1`; người duyệt `P-201`; phạm vi `CS-A` | Có thời điểm, lý do, bằng chứng quyền và kết quả kiểm tra độc lập; không chỉ có ảnh chữ ký |
| Phát hành | `PH-028-1` dùng `QD-028-1`; tạo `KQ-028/v2` từ `v1` | Một quyết định được sử dụng cho đúng một lần phát hành mới; `v1` còn trong lịch sử |
| Phân phối | Hồ sơ riêng liên kết `PH-028-1`, ghi từng nơi nhận, kênh, thời điểm, trạng thái gửi và xác nhận | Không coi `DA_PHAT_HANH` là bằng chứng mọi nơi nhận đã tiếp nhận; chỉ gửi theo quyền còn hiệu lực |
| Đối chiếu viện phí | Tổng 600.000 đồng; đã thu người bệnh 200.000 đồng; phải thu bảo hiểm giả lập 400.000 đồng | Không phát sinh giao dịch mới từ quyết định điều chỉnh kết quả |

Ba lựa chọn thiết kế quan trọng:

1. **Tách yêu cầu, gói gửi và quyết định:** `DC-028` giữ lịch sử chung, `S1` khóa phạm vi được xem, `QD-028-1` chứng minh ai chấp thuận. Nhờ đó việc bổ sung `S2` không biến quyết định cho `S1` thành duyệt cho nội dung chưa được xem.
2. **Tách con người khỏi tài khoản và giữ tập chuẩn bị xuyên vòng:** hai tài khoản không tạo hai chủ thể độc lập; một lần trả về không xóa xung đột vai trò. Điều này bảo vệ đúng nguyên tắc phân tách, kể cả khi có ủy quyền.
3. **Tách quyết định, phát hành, phân phối và tài chính:** mỗi bước có bằng chứng và người chịu trách nhiệm riêng. Gửi lại thông báo không tạo `v3`; duyệt thay tài liệu không tự hoàn tiền hoặc cấp thêm quyền đọc.

Các tiêu chí Given–When–Then hoàn chỉnh để bàn giao kiểm chứng hành chính trên hồ sơ giả lập:

- **AC-01, luồng hợp lệ:** Given `S1` cố định trên nguồn `v1`, `P-201` độc lập, đủ quyền và các tham chiếu bắt buộc hợp lệ; When người này quyết định và dịch vụ phát hành kiểm tra lại thành công; Then có `QD-028-1`, `PH-028-1`, đúng một `v2`, giữ `v1` và không thay số tiền từng bên.
- **AC-02, trả về:** Given `S1` thiếu một tham chiếu hành chính bắt buộc; When người duyệt trả về kèm lý do; Then chưa có bản mới, quyết định trả về còn trong lịch sử, bổ sung phải tạo gói gửi mới và nhận quyết định mới cho gói đó.
- **AC-03, nguồn đổi:** Given một quyết định đã chấp thuận `S1` trên nguồn `v1` nhưng bản hiện hành đã đổi trước phát hành; When xử lý yêu cầu phát hành; Then không tạo bản mới từ quyết định đó, chuyển `CAN_DUYET_LAI`, giữ bằng chứng cũ và lập lại gói phù hợp thay vì sửa nguồn trong quyết định cũ.

## 9. Ranh giới với viện phí, hủy dịch vụ và bảo hiểm

Trong ca `DC-028`, không thay đổi dịch vụ hoặc căn cứ thu. Sau điều chỉnh:

- Giá trị dịch vụ vẫn là **600.000 đồng**.
- Người bệnh vẫn chịu **200.000 đồng**, đã thanh toán đủ phần này.
- Bảo hiểm giả lập vẫn chịu **400.000 đồng**, còn phải thu **400.000 đồng**.
- Không phát sinh thu thêm, hoàn tiền hoặc nhân đôi doanh thu chỉ vì có `v2`.

Người duyệt kết quả không có quyền sửa trách nhiệm thanh toán chỉ do họ đã duyệt bản điều chỉnh. Nhân viên viện phí cũng không được mở toàn văn kết quả nếu chỉ cần đối chiếu trạng thái dịch vụ và chứng từ.

**Nhánh độc lập để kiểm chứng hủy sau thu:** một dịch vụ khác `CD-HUY-009`, không cộng vào ca `DC-028`, có giá 300.000 đồng; người bệnh chịu 100.000 đồng, bảo hiểm giả lập chịu 200.000 đồng. Cơ sở đã thu người bệnh 100.000 đồng và chưa nhận tiền bảo hiểm. Giả định quy trình riêng đã xác nhận dịch vụ đủ điều kiện hủy toàn bộ, không có phí giữ lại. Khi nghiệp vụ hủy và hoàn được phê duyệt đúng thẩm quyền, phần người bệnh cần hoàn là 100.000 đồng, còn khoản phải thu bảo hiểm 200.000 đồng được hủy bằng chứng từ liên kết. “Được duyệt hoàn” chưa phải “đã trả tiền”; chỉ đánh dấu đã hoàn khi có bằng chứng giao dịch thành công.

Không dùng quyết định `QD-028-1` để thực hiện nhánh tài chính này. Nếu một yêu cầu điều chỉnh kết quả làm phát sinh đề nghị xem xét viện phí, tạo hồ sơ tài chính liên kết với mã yêu cầu điều chỉnh, người chịu trách nhiệm, số tiền từng bên và chứng từ riêng. Không xóa giao dịch đã thu hay che lịch sử bằng cách đổi trạng thái kết quả.

## 10. Ngoại lệ và tiêu chí chấp nhận hành chính

Các tiêu chí dưới đây dùng dữ liệu giả lập, chỉ kiểm chứng quyền, trạng thái và bằng chứng hành chính.

| Tình huống | Kết quả mong đợi | Bằng chứng cần quan sát |
|---|---|---|
| Người sửa dùng tài khoản khác để duyệt | Chặn tự duyệt | Cùng `person_id`, sự kiện từ chối, không có quyết định hợp lệ mới |
| Người khác có vai trò duyệt nhưng thuộc cơ sở không được giao | Chặn quyết định | Phạm vi không phù hợp, trạng thái yêu cầu không đổi |
| Người nhận ủy quyền từng sửa yêu cầu ở vòng trước | Chặn dù ủy quyền còn hạn | Lịch sử tập người chuẩn bị không bị xóa |
| Người duyệt chỉ cần bổ sung trường của gói | Trả về, không sửa rồi tự duyệt | Gói cũ cố định; lần gửi mới có mã riêng |
| Gói đã duyệt bị thay tài liệu hoặc đổi tham chiếu bắt buộc | Không phát hành bằng quyết định cũ | Mất hiệu lực sử dụng, yêu cầu duyệt lại |
| Người duyệt hết quyền trước phát hành | Chặn theo chính sách giả lập | Ghi lý do và chuyển người xử lý hợp lệ |
| Hai yêu cầu cùng dựa trên `v1` | Chỉ một yêu cầu được phát hành từ nguồn đó | Yêu cầu còn lại bị chặn xung đột nguồn |
| Người dùng bấm phát hành hai lần do mạng chậm | Không tạo hai bản mới cho cùng quyết định | Cùng mã nghiệp vụ phát hành trả về cùng kết quả đã có |
| Gửi thông báo thất bại sau khi phát hành thành công | Giữ bản mới và xử lý lại phân phối | Không phát hành thêm một phiên bản chỉ để gửi lại |
| Nghi hồ sơ trùng hoặc liên kết người bệnh sai | Dừng và chuyển xác minh định danh riêng | Không tự gộp hồ sơ, không tự đổi người bệnh của kết quả |
| Người nhận mất quyền trước khi gửi | Không gửi nội dung hoặc cấp liên kết trái phép | Ghi đích bị chặn; chờ xử lý qua kênh hợp lệ |
| Ghi nhật ký kiểm soát bắt buộc thất bại | Không báo duyệt/phát hành thành công khi thiếu bằng chứng bắt buộc | Trạng thái nhất quán, có hàng đợi xử lý sự cố theo thiết kế |

Một thao tác thử lại cần mang cùng mã nghiệp vụ để hệ thống nhận ra đó là yêu cầu đã xử lý, không phải một lần phát hành mới. Chi tiết kỹ thuật được thiết kế riêng; BA phải chốt được kết quả quan sát là không nhân đôi quyết định, phiên bản hoặc giao dịch thu tiền.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ vẽ hai cột tên tài khoản “người sửa” và “người duyệt” | Bỏ qua một người có nhiều tài khoản, người sửa vòng trước và người gửi khác người tạo; có thể chấp thuận tự duyệt | Lập tập chuẩn bị theo `person_id` cho toàn vòng đời yêu cầu; Sai: khác tài khoản là độc lập → Đúng: cùng con người phải bị chặn |
| Coi trưởng đơn vị luôn được duyệt mọi hồ sơ | Nhầm chức danh với thẩm quyền theo hồ sơ; người ngoài phạm vi hoặc đã sửa gói vẫn có thể được chọn | Kiểm tra cơ sở, phạm vi, thời hạn và lịch sử chuẩn bị; chọn người độc lập đủ quyền, không chỉ người có chức danh cao hơn |
| Chỉ khóa nút giao diện nhưng tác vụ tích hợp vẫn được tự xác nhận “đã duyệt” | Quy tắc nghiệp vụ bị phân tán theo kênh; kết quả phát hành không có quyết định hợp lệ | Áp dụng cùng điều kiện độc lập, phiên bản và quyền tại điểm xử lý nghiệp vụ chung; tác vụ tự động chỉ thực thi quyết định có bằng chứng, không tạo duyệt thay người |
| Lưu ảnh chữ ký nhưng không lưu gói được ký | Tệp sau đó có thể bị thay, không chứng minh người duyệt đã nhìn thấy bản nào | Cố định mã lần gửi, phiên bản tài liệu, nguồn và liên kết quyết định; xác thực quyết định theo chính sách cơ sở, không dùng ảnh chữ ký thay toàn bộ bằng chứng |
| Xóa `v1` để người dùng khỏi đọc nhầm | Mất lịch sử và căn cứ giải trình; xóa trên hệ thống cũng không thu hồi vật lý được bản đã tải/in | Giữ `v1` có dấu đã thay thế, mở lịch sử theo quyền riêng; theo dõi thông báo thay thế cho bản đã phát tán theo quy trình cơ sở |
| Dùng quyết định điều chỉnh để hoàn viện phí | Nhầm liên kết hồ sơ với quyền chéo; có thể sửa sai công nợ hoặc trả tiền chưa được duyệt | Lập hồ sơ tài chính liên kết riêng, có thẩm quyền và bằng chứng giao dịch; Sai: `DA_DUYET` kết quả = đã hoàn → Đúng: chỉ đã hoàn khi giao dịch hoàn thành công |

## Bài thực hành

Mỗi bài là một ca độc lập; không cộng số tiền hoặc chuyển quyết định giữa các bài. Chỉ dùng dữ liệu giả lập và đầu vào tài liệu đóng; sản phẩm là bảng phân tích nghiệp vụ, không thao tác trên hệ thống thật hoặc tái hiện cách vượt kiểm soát.

### Bài 1 — Chọn đúng chủ thể có quyền quyết định

**Đầu vào:** `DC-A11/S1` tại `CS-A` có `P-11` tạo và `P-12` gửi duyệt; tài khoản `quanly.11` vẫn thuộc `P-11`. `P-13` chỉ xem và ghi nhận xét, không sửa gói. `P-13` có quyền duyệt còn hiệu lực và đúng phạm vi `CS-A`. `P-14` chỉ có quyền tại `CS-B`. Không có xung đột nào khác.

**Đầu ra:** Lập bảng bốn dòng cho `P-11` qua tài khoản `quanly.11`, `P-12`, `P-13`, `P-14`, mỗi dòng ghi được/không được duyệt và căn cứ. Ghi rõ tập người chuẩn bị của yêu cầu và bằng chứng định danh cần lưu.

### Bài 2 — Gói bị trả về và người duyệt tham gia sửa

**Đầu vào:** `DC-B12/S1` dựa trên `KQ-B12/v2`, người chuẩn bị là `P-21`. `P-22` được giao duyệt độc lập nhưng phát hiện thiếu tham chiếu hành chính `HC-12`. Xét hai nhánh riêng: (A) `P-22` chỉ trả về có lý do, `P-21` bổ sung `HC-12` rồi gửi `S2`; (B) sau trả về, `P-22` tự bổ sung `HC-12` trong bản nháp rồi gửi `S2`. `P-23` luôn độc lập, đủ quyền, đúng phạm vi. Nguồn và các tham chiếu khác không đổi, mọi quyền đều còn hạn.

**Đầu ra:** Với mỗi nhánh, ghi tập người chuẩn bị sau khi gửi `S2`, ai trong `P-22` và `P-23` được duyệt, quyết định nào cần lấy và những bằng chứng của `S1` phải giữ. Không đề xuất sửa trực tiếp gói đã gửi.

### Bài 3 — Tách phát hành thành công, phân phối lỗi và viện phí

**Đầu vào:** `DC-C13` đã được duyệt, phát hành `KQ-C13/v6` từ `v5` bằng `PH-C13-1`. Gửi cho `N-A` thành công nhưng chưa có xác nhận tiếp nhận; gửi cho `N-B` lỗi, sau đó quyền nhận của `N-B` bị thu hồi trước khi gửi lại. Dịch vụ có giá 750.000 đồng; người bệnh chịu 250.000 đồng, đã trả đủ; bảo hiểm giả lập chịu 500.000 đồng, đã trả 180.000 đồng. Không có hủy dịch vụ hoặc thay đổi phí.

**Đầu ra:** Lập bảng trạng thái yêu cầu, phiên bản hiện hành, hai đích phân phối và hành động tiếp theo; tính số đã thu, phải thu của từng bên và tổng. Nêu bằng chứng để không phát hành thêm phiên bản hoặc gửi trái quyền khi xử lý tiếp.

### Bài 4 — Thiết kế xử lý tổng hợp và xung đột nguồn

**Đầu vào:**

Cơ sở `CS-B` có kết quả `KQ-B07/v3`, yêu cầu điều chỉnh `DC-B07`. Người `P-301` tạo yêu cầu, `P-302` sửa thông tin hành chính và `P-303` gửi duyệt. Tài khoản `truongca.301` thuộc cùng người `P-301`. Người `P-401` có quyền duyệt ở `CS-B`, chưa từng tham gia chuẩn bị; ủy quyền của người này hết hiệu lực trước thời điểm phát hành dự kiến. Người `P-402` có quyền duyệt còn hiệu lực tại `CS-B`, chưa tham gia chuẩn bị. Gói `S1` đang chờ duyệt. Tất cả tài liệu chuyên môn đều là đầu vào đóng, đã có tham chiếu theo quy trình riêng.

Phí dịch vụ liên quan là 900.000 đồng, người bệnh chịu 300.000 đồng đã thanh toán; bên bảo hiểm giả lập chịu 600.000 đồng và chưa thanh toán. Không có yêu cầu thay đổi phí hoặc hủy dịch vụ.

**Đầu ra:** Viết bảng phân quyền, bảng chuyển trạng thái và bảng đối chiếu tiền trả lời đủ năm yêu cầu dưới đây. Các câu 2–4 là các nhánh riêng xuất phát từ dữ kiện ban đầu, không giả định chúng đồng thời đã xảy ra.

1. Ai trong số trên có thể duyệt `S1` để đi tiếp đến phát hành theo chính sách bài học? Giải thích vì sao chỉ so sánh tên tài khoản là chưa đủ.
2. Nếu `P-401` đã duyệt khi ủy quyền còn hạn nhưng đến lúc phát hành thì hết hạn, hệ thống phải thể hiện điều gì?
3. Nếu `P-402` thay tài liệu trong gói thay vì trả về, người này còn có thể duyệt yêu cầu đó không?
4. Nếu kết quả hiện hành đã thành `v4` trước lần phát hành dự kiến từ nguồn `v3`, có được đổi trường nguồn trong quyết định cũ không?
5. Sau một lần điều chỉnh hợp lệ không đổi phí, tiền đã thu và phải thu từng bên là bao nhiêu?

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Tập chuẩn bị là `{P-11, P-12}`. `P-11` không được duyệt dù dùng `quanly.11`, vì vẫn cùng con người; `P-12` không được duyệt vì đã gửi gói. `P-13` được duyệt do chỉ xem/nhận xét, độc lập và đúng quyền; `P-14` không được duyệt do sai cơ sở. Lưu liên kết tài khoản–`person_id`, lịch sử tham gia, phạm vi và hiệu lực quyền tại thời điểm quyết định; tên tài khoản riêng không chứng minh tính độc lập.

**Bài 2.** Nhánh A: tập chuẩn bị vẫn là `{P-21}`; cả `P-22` và `P-23` đều có thể được chọn duyệt `S2` vì không sửa hoặc gửi gói. Nhánh B: tập chuẩn bị thành `{P-21, P-22}`; chỉ `P-23` trong hai người nêu ra được duyệt, vì `P-22` đã sửa và gửi. Cả hai nhánh phải giữ gói `S1`, quyết định trả về kèm lý do và lịch sử bổ sung; lấy quyết định chấp thuận mới cho đúng `S2`. Quyết định trả về `S1` không phải phê duyệt dùng cho `S2`.

**Bài 3.** Yêu cầu vẫn `DA_PHAT_HANH`; bản hiện hành là `v6`, giữ lịch sử `v5` và liên kết `PH-C13-1`. `N-A` là đã gửi/chờ xác nhận, chưa được ghi “đã tiếp nhận”. Với `N-B`, giữ sự kiện gửi lỗi, ghi lần gửi lại bị chặn vì quyền đã thu hồi, chuyển người phụ trách phân phối xử lý theo kênh hợp lệ; không gửi nội dung và không tự cấp lại quyền. Tiền người bệnh: đã thu 250.000 đồng, phải thu 0; bảo hiểm: đã thu 180.000 đồng, phải thu 320.000 đồng. Tổng đã thu là 430.000 đồng, tổng phải thu 320.000 đồng, cộng bằng 750.000 đồng. Căn cứ là bản ghi phát hành đã thành công, nhật ký từng đích và kết quả kiểm tra quyền hiện hành, không tạo `v7` để gửi lại và không tạo giao dịch tài chính mới.

**Bài 4.**

1. `P-402` là người đáp ứng điều kiện để duyệt và tiếp tục đến phát hành trong dữ kiện đã cho, với điều kiện quyền vẫn hợp lệ ở các thời điểm kiểm tra. `P-301`, `P-302`, `P-303` thuộc tập chuẩn bị; `truongca.301` vẫn là `P-301`. `P-401` có thể có quyền ở lúc quyết định nhưng không còn đáp ứng điều kiện tại lúc phát hành dự kiến.
2. Giữ quyết định của `P-401` trong lịch sử, chặn dùng quyết định đó để phát hành, chuyển yêu cầu sang cần duyệt lại và giao một người độc lập còn quyền. Không ghi lùi thời điểm hoặc tự kéo dài ủy quyền.
3. Không. Việc sửa gói khiến `P-402` gia nhập tập người chuẩn bị. Cần gói gửi lại phù hợp và một người duyệt khác đủ điều kiện; không xóa dấu vết sửa để khôi phục tính độc lập.
4. Không. Phải xử lý xung đột phiên bản, lập lại gói trên nguồn phù hợp và lấy quyết định mới. Bằng chứng cũ không bị sửa thành một quyết định cho nguồn khác.
5. Người bệnh chịu 300.000 đồng, đã thu 300.000 đồng, còn phải thu người bệnh bằng 0; bảo hiểm chịu 600.000 đồng, đã thu bằng 0 và còn phải thu 600.000 đồng. Tổng dịch vụ vẫn 900.000 đồng. Không có khoản hoàn hoặc thu thêm chỉ vì điều chỉnh kết quả.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao cùng người bệnh và cùng ngày phục vụ vẫn chưa đủ để xác định đúng bản kết quả cần điều chỉnh?
2. Mã kiểm tra toàn vẹn gói có tự chứng minh người duyệt đủ quyền và độc lập không? Vì sao?
3. Khi không có người duyệt độc lập trong ca trực, yêu cầu phải được xử lý thế nào theo mô hình bài học?
4. Provenance và AuditEvent hỗ trợ hai góc nhìn truy vết khác nhau như thế nào?
5. Nếu ghi nhật ký kiểm soát bắt buộc thất bại, tại sao không được thông báo phê duyệt thành công rồi bổ sung bằng chứng tùy ý sau đó?
6. Vì sao nhân viên viện phí không cần mặc nhiên được mở toàn văn kết quả và mọi phiên bản lịch sử?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Một người bệnh có thể có nhiều lịch hẹn, lượt khám và chỉ định trong cùng ngày. Phải chỉ rõ kết quả logic, phiên bản nguồn và liên kết tới đúng hồ sơ, lượt khám, chỉ định; ngày phục vụ không thay thế chuỗi định danh này.
2. Không. Dấu toàn vẹn chỉ hỗ trợ nhận ra dữ liệu đã đổi; còn cần danh tính con người, lịch sử chuẩn bị, phạm vi thẩm quyền và hiệu lực quyền. Gói nguyên vẹn vẫn có thể bị một người không độc lập hoặc không có quyền chấp thuận.
3. Giữ chờ hoặc chuyển tuyến thay thế đã được cơ sở phê duyệt trước; không chia sẻ tài khoản, tự cấp quyền để duyệt mình hoặc cho thông qua vì quá hạn. Thiếu nhân sự không làm mất điều kiện độc lập.
4. Provenance ghi ngữ cảnh và chủ thể của việc tạo/sửa một phiên bản; AuditEvent ghi các sự kiện phục vụ kiểm tra an ninh và sử dụng hệ thống, như truy cập hoặc quyết định cho phép/từ chối. Hai loại có thể chồng lấn thông tin nhưng không tự tạo ra chính sách phê duyệt đầy đủ.
5. Nhật ký bắt buộc là một phần bằng chứng của quyết định. Báo thành công khi chưa bảo đảm bằng chứng khiến trạng thái và khả năng giải trình lệch nhau; cần chặn hoặc giữ trạng thái xử lý sự cố nhất quán theo thiết kế, không dựng lại sự kiện như thể đã ghi thành công lúc trước.
6. Đối chiếu khoản thu thường chỉ cần mã dịch vụ, trạng thái giao dịch và phần tiền từng bên chịu. Quyền đọc nội dung hoặc lịch sử phải được cấp riêng theo nhiệm vụ; quyền viện phí hoặc quyền từng xem lịch hẹn không tự kéo theo quyền mở kết quả.

</details>

## Checklist nghiệm thu

- [ ] Gắn yêu cầu với đúng hồ sơ người bệnh, lượt khám, chỉ định, kết quả logic và phiên bản nguồn; lịch hẹn không được dùng thay mã lượt.
- [ ] Lập tập người tạo, sửa và gửi theo `person_id` cho toàn vòng đời, kể cả các lần bị trả về; có thể nhận diện hai tài khoản của cùng một người.
- [ ] Chỉ giao duyệt cho người độc lập có quyền đúng cơ sở, phạm vi và thời hạn; ủy quyền không bỏ qua điều kiện này.
- [ ] Ghi mã lần gửi và cố định tài liệu, phiên bản, lý do, tham chiếu bắt buộc, chính sách và kế hoạch phân phối; thay đổi phải tạo gói gửi lại phù hợp.
- [ ] Phân biệt trạng thái đã duyệt, đã phát hành, đã gửi và đã xác nhận tiếp nhận bằng bằng chứng riêng, không suy ra lẫn nhau.
- [ ] Kiểm tra lại điều kiện bắt buộc ngay trước phát hành; nguồn đã đổi hoặc quyền không còn hợp lệ phải chặn và xử lý duyệt lại theo mô hình.
- [ ] Gắn quyết định với gói và lần phát hành; giữ bản nguồn, lịch sử quyết định và lý do bị từ chối mà không sửa/xóa tùy tiện.
- [ ] Thử lại phát hành cùng mã nghiệp vụ không tạo thêm phiên bản; gửi thông báo lỗi chỉ xử lý ở hồ sơ phân phối.
- [ ] Kiểm tra quyền hiện hành của từng đích trước khi gửi; người tiếp nhận và viện phí chỉ thấy dữ liệu cần cho nhiệm vụ.
- [ ] Đối chiếu phần tiền người bệnh và bảo hiểm riêng; điều chỉnh không đổi phí không tự tạo thu thêm, hoàn hoặc công nợ mới.
- [ ] Chuyển nghi hồ sơ trùng, liên kết sai hoặc đề nghị hủy/hoàn sang quy trình riêng có thẩm quyền; không dùng quyết định kết quả để gộp hồ sơ hoặc sửa tiền.
- [ ] Chỉ nghiệm thu quyền, trạng thái và chứng cứ trên dữ liệu giả lập; nội dung chuyên môn vẫn là đầu vào đóng và không có hướng dẫn chẩn đoán hay điều trị.

## Tóm tắt

Một luồng phê duyệt điều chỉnh có thể kiểm chứng phải trả lời được: **ai đã chuẩn bị, ai độc lập quyết định, quyết định cho gói nào, nguồn nào được thay thế, bản nào đã thực sự phát hành và ai đã được nhận hợp lệ**. Không dùng quyền quản trị, ủy quyền hoặc tài khoản thứ hai để làm mất sự độc lập đó.

Các trạng thái nội bộ, dữ kiện viện phí, quy tắc hết hạn ủy quyền và phạm vi cấm tự duyệt trong bài là mô hình giả lập được nêu rõ để thực hành phân tích nghiệp vụ, không phải bản ánh xạ đầy đủ sang một chuẩn hoặc tư vấn chuyên môn y tế.

## Tài liệu tham khảo

Các tài liệu sau đã được mở để đối chiếu khái niệm; chúng không quy định thay chính sách vận hành của cơ sở:

- [NIST SP 800-53 Rev. 5, bản kiểm soát dẫn xuất từ OSCAL](https://csrc.nist.gov/CSRC/media/Projects/risk-management/800-53%20Downloads/800-53r5/SP_800-53_v5_1-derived-OSCAL.pdf): tham khảo AC-5 về phân tách nhiệm vụ.
- [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo dấu vết nguồn gốc và hoạt động tạo, sửa phiên bản.
- [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo nhật ký sự kiện và kiểm soát sử dụng hệ thống.
- [HL7 FHIR R4 HTTP, quản lý tranh chấp tài nguyên](https://hl7.org/fhir/R4/http.html#concurrency): tham khảo cập nhật có nhận biết phiên bản; cần xác nhận mức hỗ trợ của từng hệ thống tích hợp.
