# Hoàn thiện hồ sơ hành chính trước khi mở lượt khám

> **Trọng tâm bài học:** Thiết kế mốc chốt hành chính đủ để gắn đúng người với đúng lần đến, đồng thời chỉ rõ trường chưa biết, quyền còn giới hạn và người nhận việc bổ sung. **Nguyên tắc cốt lõi:** Chốt dựa trên dữ liệu tối thiểu đã đối chiếu và phiên bản có dấu vết, không điền giả cho đủ ô; việc hành chính, kiểm tra quyền lợi hoặc thu tiền không được trì hoãn chăm sóc cần được tiếp nhận ngay.

## Mục tiêu học tập

1. Phân biệt dữ liệu gốc của người bệnh, dữ liệu hành chính theo lần đến và dữ liệu tài chính theo lượt.
2. Xây dựng bộ kiểm tra tối thiểu cho mở lượt thường lệ và chỉ ra trường nào được bổ sung sau.
3. Mô hình hóa trạng thái chưa biết, chưa xác minh và xung đột mà không bịa giá trị thay thế.
4. Thiết kế bàn giao có người chịu trách nhiệm, thời hạn và bằng chứng hoàn tất.
5. Kiểm chứng việc chống mở lượt trùng, không tự gộp hồ sơ, phân quyền sửa dữ liệu và bảo toàn dấu vết.

## 1. Phạm vi và kết quả cần đạt

Trong tiếp nhận, hoàn thiện hồ sơ hành chính là xác định đủ thông tin đáng tin cậy để **gắn đúng người với đúng lượt tại đúng cơ sở**, đồng thời biết rõ dữ liệu nào còn thiếu, ai phải bổ sung và bổ sung lúc nào. Công việc này không có nghĩa là điền kín mọi ô trên biểu mẫu.

> **Ranh giới vận hành:** Quy tắc chốt hồ sơ trước khi mở lượt trong bài áp dụng cho luồng tiếp nhận **thường lệ** của tình huống giả lập. Không dùng việc thiếu giấy tờ, chưa xác minh quyền lợi, thiếu tiền tạm ứng hoặc biểu mẫu chưa đủ để trì hoãn chăm sóc cần được tiếp nhận ngay. Trường hợp cần tiếp nhận theo luồng ngoại lệ phải được chuyển đến đầu mối có thẩm quyền theo quy trình của cơ sở, sử dụng định danh tạm có kiểm soát nếu cần và hoàn thiện hành chính song song hoặc sau đó. Nhân viên hành chính không tự quyết định nhu cầu chuyên môn.

Bài học tập trung vào phân tích vận hành cơ sở y tế: tiếp nhận thông tin từ đặt lịch, lựa chọn hồ sơ người bệnh, chốt dữ liệu mở lượt và bàn giao cho các bộ phận liên quan. Không hướng dẫn chẩn đoán, điều trị hoặc xác định mức độ khẩn cấp. Mọi mã, người, thời gian, số tiền và chính sách tình huống dưới đây đều là dữ liệu học tập giả lập, không phải quy định pháp luật hay chính sách chung cho mọi cơ sở.

## 2. Xác định đúng đối tượng đang được hoàn thiện

Một màn hình tiếp nhận có thể hiển thị nhiều đối tượng nhưng không nên lưu chúng như một hồ sơ duy nhất.

| Đối tượng | Câu hỏi nghiệp vụ | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Cá nhân nào đang được quản lý bằng mã hồ sơ này? Thông tin định danh đang có phiên bản nào? | Một người đến hai lần không phải hai người bệnh mới |
| Lịch hẹn | Hoạt động nào đã được lên kế hoạch, tại đâu, vào khung giờ nào? | Có lịch hẹn không chứng minh người đến là chủ hồ sơ và không chứng minh đã mở lượt |
| Phiếu tiếp nhận hành chính | Lần đến này đã xác minh những gì, còn vướng gì, ai xử lý? | Phiếu hoàn tất không đồng nghĩa các bộ phận đã cung cấp dịch vụ |
| Lượt khám | Lần tương tác được cơ sở quản lý theo phạm vi nghiệp vụ nào, gắn người bệnh nào? | Mở lượt không tự sinh chỉ định, kết quả hoặc khoản thu |
| Chỉ định dịch vụ | Yêu cầu cung cấp dịch vụ nào thuộc lượt nào, do ai tạo theo quyền được giao? | Nhân viên sửa địa chỉ không được sửa nội dung chỉ định |
| Kết quả | Sản phẩm đã được ghi nhận và phát hành theo chỉ định nào, ở phiên bản nào? | Sửa hành chính không được ghi đè kết quả đã phát hành |
| Thông tin quyền lợi dự kiến | Bên bảo hiểm hoặc bên bảo lãnh có thể chi trả theo dữ liệu và phạm vi nào? | Có mã thẻ không bảo đảm một khoản chắc chắn được chi trả |
| Tài khoản, khoản phí và thanh toán | Đã ghi nhận phí nào, dự kiến hoặc xác nhận bên nào chịu, đã thu/hoàn bao nhiêu? | Hoàn tất hồ sơ không có nghĩa đã thu tiền hoặc đã đối soát |

Sự phân biệt giữa thông tin hành chính của người bệnh và hoạt động của một lượt có thể đối chiếu với mô hình [HL7 FHIR R4 Patient](https://hl7.org/fhir/R4/patient.html) và [HL7 FHIR R4 Encounter](https://hl7.org/fhir/R4/encounter.html). FHIR cũng phân biệt lịch hẹn dự kiến với lượt tương tác thực tế. Đây là tài liệu tham khảo về ranh giới đối tượng, không phải yêu cầu triển khai toàn bộ FHIR hoặc quy định điều kiện được tiếp nhận.

Trong bài, **phiếu tiếp nhận hành chính** là một đối tượng nghiệp vụ do hệ thống giả lập thiết kế. Các trạng thái và tên trường minh họa bên dưới không được coi là bộ mã trạng thái chuẩn của FHIR.

## 3. Bộ thông tin tối thiểu phải được thiết kế theo ngữ cảnh

### 3.1. Chia thành ba lớp thay vì một danh sách bắt buộc duy nhất

**Lớp A: Đủ để gắn đúng người và đúng lần đến.** Đây là trọng tâm trước mở lượt thường lệ. Cần có tham chiếu hồ sơ đã được chọn, kết quả đối chiếu định danh tối thiểu theo chính sách, cơ sở tiếp nhận, loại lượt, đơn vị nhận và việc kiểm tra lượt đang tồn tại. Nếu có xung đột định danh chưa giải quyết thì không được đánh dấu đã xác minh chỉ để đi tiếp.

**Lớp B: Bổ sung có thời hạn.** Các trường không thiết yếu cho liên kết đúng người, như địa chỉ liên hệ mới chưa đủ chi tiết hoặc kênh nhận thông báo chưa chọn, có thể được bổ sung sau nếu chính sách của ngữ cảnh cho phép. Mỗi trường cần có trạng thái và đầu việc; không để trống rồi hy vọng ca sau tự xử lý.

**Lớp C: Được phép không thu thập trong ngữ cảnh này.** Ví dụ email không cần cho một lần tiếp nhận không sử dụng email. Trường này không phải lỗi chất lượng dữ liệu và không cần tạo việc đòi bổ sung vô hạn.

Một trường có thể chuyển lớp khi thay đổi ngữ cảnh. Kênh liên hệ là tùy chọn đối với tiếp nhận tại quầy nhưng có thể cần được xác nhận trước một nghiệp vụ gửi thông tin qua kênh đó. Điều kiện kiểm tra phải gắn với **hành động cụ thể**, không biến mọi yêu cầu của bước sau thành rào cản ngay tại quầy.

### 3.2. Ma trận minh họa cho cơ sở giả lập GD-A

| Nhóm thông tin | Kiểm tra trước mở lượt thường lệ | Khi chưa đủ | Người xử lý, thời điểm trong mô hình giả lập |
|---|---|---|---|
| Chọn đúng hồ sơ | Đối chiếu tối thiểu hai thuộc tính định danh theo chính sách GD-A; không chỉ dựa vào điện thoại hoặc vị trí trong danh sách tìm kiếm | Ghi chưa xác minh/xung đột; chuyển kiểm tra danh tính, không tự chọn hồ sơ gần giống nhất | Nhân viên tiếp nhận và cán bộ quản trị hồ sơ trước khi chốt luồng thường lệ |
| Tham chiếu lần đến | Cơ sở, loại lượt, đơn vị tiếp nhận; có lịch hẹn thì kiểm tra đúng lịch, không có lịch thì ghi nguồn đến phù hợp | Bổ sung từ yêu cầu tiếp nhận; không tạo lịch hẹn giả để qua kiểm tra | Nhân viên tiếp nhận trước khi tạo lượt thường lệ |
| Trùng lịch, trùng lượt | Tìm lịch liên quan và lượt đang mở trong phạm vi nghiệp vụ phù hợp | Đưa vào danh sách kiểm tra; xác nhận là trùng hay hai hoạt động độc lập | Người có quyền xử lý lịch/lượt trước khi tạo thêm lượt thường lệ |
| Địa chỉ liên hệ mới | Trong ca minh họa, không phải định danh tối thiểu để mở lượt | Ghi nguồn cũ và yêu cầu cập nhật; không gắn nhãn địa chỉ cũ là vừa xác minh | Tổ bổ sung hành chính trước 11:00 của ngày giả lập |
| Điện thoại, email | Xác nhận kênh nào thực sự dùng và thuộc ai; không mặc định số của người đi cùng là số của người bệnh | Không tự gửi thông tin qua kênh chưa xác nhận; bổ sung trước hành động gửi tương ứng | Bộ phận phụ trách thông báo, trước lần gửi đầu tiên |
| Người đại diện | Ghi quan hệ, phạm vi đại diện và tình trạng xác minh thẩm quyền khi giao dịch cần đại diện | Không tự cấp quyền nhận toàn bộ thông tin; xử lý thẩm quyền theo quy trình được duyệt | Người được giao kiểm tra đại diện, trước giao dịch cần quyền đó |
| Quyền lợi bảo hiểm/bảo lãnh | Thu thập dữ kiện cần thiết nếu có; hiển thị trạng thái dự kiến và nguồn kiểm tra | Chuyển việc xác minh quyền lợi; không gán “không được chi trả” chỉ vì chưa có phản hồi | Bộ phận quyền lợi theo hạn của hồ sơ giả lập, tách khỏi trạng thái hành chính |
| Tạm ứng, thu tiền | Hiển thị trạng thái riêng, không suy từ màu hoàn tất hồ sơ | Chưa phát sinh, chưa thu, đã thu hoặc chờ đối soát phải phân biệt | Thu ngân theo quy trình tài chính, không dùng để trì hoãn chăm sóc cần tiếp nhận ngay |

Quy tắc “hai thuộc tính” trong GD-A là lựa chọn thiết kế của bài thực hành. BA phải thống nhất thuộc tính được chấp nhận, cách đối chiếu và phương án khi không có dữ kiện với cơ sở thực tế. Hai trường cùng chép từ một nguồn không tự trở thành hai bằng chứng độc lập. Một người nhà đọc lại dữ liệu trên phiếu hẹn cũng không tự chứng minh thẩm quyền đại diện.

## 4. Xác minh tối thiểu nhưng không xác minh hình thức

### 4.1. Tìm kiếm, chọn ứng viên và xác minh là ba bước khác nhau

1. **Tìm kiếm:** Nhập một tập dữ kiện tối thiểu được phép dùng; kết quả chỉ hiển thị thông tin cần để phân biệt ứng viên, che bớt dữ liệu nhạy cảm.
2. **Chọn ứng viên:** Đối chiếu dữ kiện người đến chủ động cung cấp với hồ sơ và bằng chứng được chính sách chấp nhận. Mã quét hoặc phiếu hẹn giúp tìm đúng ứng viên, không thay thế toàn bộ bước đối chiếu.
3. **Xác minh:** Ghi thuộc tính đã đối chiếu, kết luận trong phạm vi lần tiếp nhận, nguồn/bằng chứng tham chiếu, người thực hiện và thời điểm. Không dùng dấu tích chung “đã kiểm tra” khi không biết đã kiểm tra điều gì.

Tại GD-A, họ tên giả lập và ngày sinh đầy đủ là hai thuộc tính được dùng trong ca thông thường. Nếu một thuộc tính không biết hoặc không khớp, nhân viên không tự đổi nó theo người đang đứng ở quầy. Hệ thống chuyển sang kiểm tra bổ sung theo phương án đã được phê duyệt, hoặc luồng định danh tạm nếu tình huống được phép. Điều này không tạo lý do để giữ người cần chăm sóc lại ở quầy chờ hành chính.

### 4.2. Phát hiện nghi trùng không phải quyết định gộp

Kết quả tìm kiếm có thể chứa hai hồ sơ cùng tên và ngày sinh. Hệ thống cần cho phép ghi **nghi trùng**, mở đầu việc kiểm tra và tạm ngăn thao tác có nguy cơ gắn nhầm trong luồng thường lệ. Không tự động gộp dựa trên điểm tương đồng; cũng không tạo hồ sơ mới chỉ vì việc kiểm tra hai hồ sơ cũ mất thời gian.

Quyết định liên kết hoặc gộp hồ sơ thuộc quy trình quản trị hồ sơ riêng, có người kiểm tra, người phê duyệt theo phân quyền và dấu vết nguồn-đích. Nếu được phép tiếp nhận với định danh tạm, hồ sơ tạm phải có mã riêng không tái sử dụng và cảnh báo rõ tình trạng chưa đối chiếu. Sau này xác định cùng người vẫn cần quy trình có thẩm quyền; không chuyển toàn bộ chỉ định, kết quả và khoản phí sang hồ sơ khác bằng một nút sửa tại quầy.

### 4.3. Sửa thông tin đúng phạm vi

Phân biệt:

- **Lỗi nhập liệu:** Ví dụ địa chỉ bị gõ sai từ nguồn đã được xác nhận. Sửa có lý do, giữ giá trị trước và sau trong kho dấu vết được bảo vệ.
- **Thông tin thay đổi:** Người bệnh khai địa chỉ mới. Ghi thời điểm hiệu lực hoặc thời điểm ghi nhận, không làm cho địa chỉ mới có vẻ đã đúng tại các lần đến cũ.
- **Bất đồng nguồn:** Người đến khai ngày sinh khác hồ sơ. Giữ cả nội dung khai mới và thông tin đang có kèm trạng thái xung đột; chuyển thẩm định, không âm thầm ghi đè dữ liệu gốc.

Một bản sửa đã được chấp nhận tạo phiên bản mới. Phiếu tiếp nhận đã chốt giữ tham chiếu phiên bản tại lúc quyết định và được đánh dấu cần đánh giá lại nếu thay đổi ảnh hưởng liên kết đúng người hoặc quyền truy cập. Có thể tra cứu cách mô tả nguồn, hoạt động và tác nhân tạo ra một phiên bản tại [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html); việc dùng mô hình đó không tự thay thế quy trình phê duyệt sửa của cơ sở.

## 5. Biểu diễn trường chưa biết và việc bổ sung sau

### 5.1. Giá trị rỗng không đủ diễn tả nghiệp vụ

| Trạng thái trường minh họa | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| `NOT_COLLECTED` | Chưa hỏi hoặc chưa nhận dữ liệu | Thu thập nếu thực sự cần cho ngữ cảnh |
| `UNKNOWN` | Đã hỏi nhưng nguồn cung cấp chưa biết | Ghi rõ nguồn và việc cần làm; không tự đoán |
| `DECLINED` | Người cung cấp từ chối trả lời | Ghi nhận theo quyền và quy trình; không đổi thành giá trị giả |
| `UNVERIFIED` | Có giá trị khai báo nhưng chưa đủ bằng chứng đối chiếu | Hiển thị nhãn chưa xác minh, hạn chế hành động cần mức tin cậy cao hơn |
| `VERIFIED` | Giá trị ở phiên bản hiện tại đã được đối chiếu theo chính sách | Giữ người kiểm tra, thời điểm và nguồn tham chiếu |
| `CONFLICT` | Có các giá trị hoặc bằng chứng mâu thuẫn | Tạo việc xử lý; không chọn nguồn thuận tiện nhất một cách im lặng |
| `NOT_APPLICABLE` | Trường không áp dụng trong ngữ cảnh này | Ghi lý do/ngữ cảnh, không tự tạo việc bổ sung |

Đây là bộ trạng thái nội bộ minh họa. Trong thiết kế dữ liệu chi tiết, có thể tách “có/không có giá trị”, “mức xác minh” và “lý do thiếu” thành các thuộc tính khác nhau để tránh trạng thái loại trừ sai. Giao diện vẫn phải giúp nhân viên phân biệt được các trường hợp trên.

Không dùng `01/01` làm ngày tháng mặc định khi chỉ biết năm sinh; không điền số điện thoại toàn số 0; không dùng một mã giấy tờ giả chung cho nhiều người. Nếu chỉ biết năm, lưu mức chính xác là năm theo mô hình được chọn. Nếu bộ định danh tối thiểu của luồng thường lệ đòi ngày sinh đầy đủ, trường có độ chính xác năm không được tự coi là đạt. Phải có phương án đối chiếu khác hoặc luồng ngoại lệ được duyệt.

### 5.2. Đầu việc bổ sung phải đủ để bàn giao

Một đầu việc bổ sung cần tối thiểu:

| Thuộc tính | Mục đích |
|---|---|
| Mã phiếu tiếp nhận, hồ sơ và lượt nếu đã có | Biết dữ liệu thuộc người và lần đến nào |
| Trường/nhóm trường cần xử lý | Tránh ghi chung “bổ sung hồ sơ” |
| Trạng thái và lý do chưa đủ | Phân biệt chưa hỏi, chưa biết, từ chối, mâu thuẫn |
| Người/đơn vị chịu trách nhiệm, người nhận bàn giao | Không để đầu việc vô chủ khi đổi ca |
| Hạn xử lý có ngày, giờ, múi giờ | Không chỉ ghi “cuối buổi” hoặc “khi thuận tiện” |
| Hành động bị hạn chế trong lúc chờ | Ví dụ chưa gửi thông báo đến email chưa xác nhận, không chặn toàn bộ lượt |
| Nguồn bổ sung dự kiến, mức dữ liệu được phép nhận | Không yêu cầu gửi cả hồ sơ qua kênh không được duyệt |
| Kết quả xử lý và bằng chứng tham chiếu | Biết việc đã được xác minh hay chỉ mới nhập lại |
| Quy tắc quá hạn và đầu mối tiếp theo | Nhắc người phụ trách, chuyển cấp hoặc kết thúc có lý do theo chính sách |

Trước hạn, người nhận việc có thể cập nhật tiến độ. Quá hạn thì chuyển trạng thái việc và thông báo nội bộ đúng quyền. Không tự đóng lượt đang diễn ra, tự hủy chỉ định hoặc đổi quyền lợi thành bị từ chối chỉ vì một việc hành chính quá hạn. Nếu cuối cùng không thể có dữ liệu, người có thẩm quyền phải ghi kết luận và giới hạn sử dụng còn lại thay vì giả mạo trạng thái hoàn tất.

## 6. Chốt hồ sơ trước mở lượt thường lệ

### 6.1. Tách các trục trạng thái

Không dùng một nhãn “đủ hồ sơ” cho mọi mục đích. Mô hình minh họa giữ riêng:

- `identity_status`: Chưa xác minh, đã xác minh theo chính sách, đang xung đột hoặc định danh tạm.
- `admin_status`: Đang bổ sung, cần kiểm tra, sẵn sàng, sẵn sàng kèm việc bổ sung được phép, hoặc đăng ký theo ngoại lệ.
- `encounter_status`: Trạng thái lượt theo quy trình quản lý lượt riêng.
- `coverage_status`: Chưa kiểm tra, đang kiểm tra, có phản hồi dự kiến, cần làm rõ hoặc có kết luận theo nghiệp vụ quyền lợi.
- `finance_status`: Chưa phát sinh, đã ghi phí, đã thu một phần/toàn bộ, chờ hoàn hoặc chờ đối soát theo mô hình tài chính riêng.

Một phiếu có thể đã sẵn sàng hành chính, đang chờ phản hồi quyền lợi và chưa phát sinh thu tiền. Không có mâu thuẫn nếu hệ thống hiển thị đủ ba trạng thái này. “Sẵn sàng kèm bổ sung” chỉ dùng khi **mọi điều kiện tối thiểu bắt buộc của luồng thường lệ đã đạt**; không dùng nhãn đó để che việc chưa biết hồ sơ thuộc ai.

### 6.2. Điều kiện chốt trong GD-A

Người thực hiện chốt cần thấy một bản tóm tắt gồm:

1. Mã hồ sơ và phiên bản định danh được đối chiếu; kết quả kiểm tra ở mức đủ cho chính sách GD-A.
2. Cơ sở, loại lượt, đơn vị nhận, thời điểm đến và nguồn tiếp nhận; tham chiếu lịch hẹn nếu có.
3. Kết quả tìm lượt đang tồn tại và xử lý cảnh báo lịch trùng. Hai lịch trùng giờ chỉ là tín hiệu cần kiểm tra, không tự động là một lượt duy nhất.
4. Những trường được bổ sung sau, lý do cho phép, người nhận việc và hạn cụ thể.
5. Thông tin người đại diện/kênh liên hệ theo đúng phạm vi đã xác nhận. Việc chưa đủ quyền để nhận kết quả không được biến thành “đã đồng ý mọi chia sẻ”.
6. Trạng thái quyền lợi và tài chính hiển thị riêng, không tạo cảm giác đã xác nhận chi trả hoặc đã thu tiền.
7. Người chốt, thời điểm và phiên bản quy tắc đã dùng.

Nếu dữ liệu định danh thay đổi sau khi nhân viên xem tóm tắt nhưng trước khi bấm mở lượt, hệ thống yêu cầu đọc lại phiên bản mới và đánh giá lại điều kiện liên quan. Không lưu quyết định dựa trên một ảnh chụp đã lỗi thời.

```mermaid
flowchart TD
    A["Nhận yêu cầu tiếp nhận"] --> B{"Áp dụng luồng thường lệ?"}
    B -->|Không, theo quy trình có thẩm quyền| X["Đăng ký ngoại lệ và bàn giao ngay đầu mối phụ trách"]
    X --> Y["Định danh tạm có kiểm soát nếu cần; bổ sung hành chính song song hoặc sau"]
    B -->|Có| C["Tìm ứng viên và đối chiếu định danh tối thiểu"]
    C --> D{"Còn xung đột hoặc nghi trùng chưa xử lý?"}
    D -->|Có| E["Chuyển người có quyền kiểm tra; không tự gộp"]
    D -->|Không| F["Kiểm tra lần đến, lịch liên quan và lượt đang tồn tại"]
    F --> G{"Đã có lượt phù hợp?"}
    G -->|Có| H["Dùng lượt hiện có sau xác nhận; không tạo bản sao"]
    G -->|Không| I["Phân loại trường thiếu và tạo việc bổ sung được phép"]
    I --> J{"Đủ điều kiện tối thiểu thường lệ?"}
    J -->|Chưa| K["Giữ phiếu cần bổ sung hoặc chuyển xử lý ngoại lệ theo thẩm quyền"]
    J -->|Đủ| L["Chốt ảnh chụp hành chính và tạo lượt một lần"]
    L --> M["Bàn giao đơn vị nhận và theo dõi việc còn mở"]
```

Sơ đồ mô tả luồng thông tin hành chính, không phải công cụ quyết định tình trạng chuyên môn. Việc dùng lượt hiện có chỉ hợp lệ khi đã xác nhận cùng người và cùng phạm vi lượt; không gộp hai lượt độc lập chỉ vì chúng diễn ra cùng ngày.

### 6.3. Ngăn mở lượt trùng khi hai quầy cùng thao tác

Hai quầy có thể cùng thấy “chưa có lượt” trước khi một quầy lưu. Chỉ kiểm tra trên màn hình là chưa đủ. Yêu cầu nghiệp vụ cần nêu:

- Mỗi yêu cầu tạo lượt có mã chống lặp. Gửi lại cùng yêu cầu sau mất kết nối phải nhận lại cùng kết quả thay vì sinh lượt thứ hai.
- Khi ghi, kiểm tra lại phiên bản phiếu tiếp nhận và lượt phù hợp đang tồn tại trong phạm vi đã thống nhất.
- Lưu tham chiếu ảnh chụp hành chính, lượt được tạo và sự kiện quyết định một cách nhất quán. Nếu có thông báo sang hệ thống khác, lỗi gửi phải có cơ chế thử lại có kiểm soát, không yêu cầu tạo lại lượt.
- Nếu hai yêu cầu khác nhau cùng tranh chấp một lần đến, trả về xung đột để người có quyền kiểm tra, không tự hủy một lượt đã có hoạt động.

Không đặt ràng buộc “mỗi người chỉ được một lượt trong một ngày” trên toàn hệ thống. Một người có thể có những lượt hợp lệ khác nhau. Phạm vi phát hiện trùng cần xét cơ sở, loại hoạt động, quan hệ lịch hẹn và quy tắc quản lý lượt của cơ sở.

## 7. Quyền truy cập và dấu vết quyết định

### 7.1. Quyền theo nhiệm vụ, không theo màn hình tiện lợi

| Vai trò giả lập | Quyền cần cho tiếp nhận | Giới hạn quan trọng |
|---|---|---|
| Nhân viên tiếp nhận | Tìm hồ sơ theo phạm vi, nhập dữ liệu khai báo, đối chiếu theo chính sách, tạo phiếu và lượt khi đủ quyền | Không tự gộp hồ sơ, sửa kết quả, phê duyệt hoàn tiền hoặc cấp quyền truy cập toàn bộ hồ sơ cho người đi cùng |
| Cán bộ quản trị hồ sơ | Thẩm định xung đột định danh, đề xuất sửa/liên kết/gộp theo quy trình riêng | Việc gộp cần quyền phê duyệt và dấu vết theo chính sách; không dùng thao tác gộp để che lịch sử sai |
| Bộ phận quyền lợi | Xem dữ liệu cần thiết để kiểm tra bảo hiểm/bảo lãnh và ghi phản hồi theo nguồn | Không đổi tình trạng hành chính để buộc thu tiền, không coi dữ liệu dự kiến là quyết toán |
| Thu ngân/kế toán | Xem dữ liệu nhận diện cần cho tài khoản, khoản thu, hoàn và đối soát | Không cần quyền đọc toàn bộ kết quả chỉ để thu tiền; không tự đổi định danh người bệnh |
| Đơn vị chuyên môn tiếp nhận | Xem thông tin cần cho việc nhận bàn giao và các cảnh báo định danh liên quan | Không tự phê duyệt gộp hồ sơ từ một ghi chú hành chính |
| Kiểm soát/kiểm toán | Đọc sự kiện và bằng chứng theo phạm vi được giao | Không được sửa nhật ký hoặc tự mở rộng phạm vi tra cứu |

Người đi cùng, người trả tiền, chủ số điện thoại và người đại diện có thể là các cá nhân khác nhau. Việc một người nộp tiền không tự cấp quyền xem hoặc nhận kết quả. Việc đồng ý nhận tin lịch hẹn không phải đồng ý nhận mọi tài liệu qua cùng kênh. Phạm vi cho phép phải gắn mục đích, người nhận, loại dữ liệu và thời hạn/điều kiện áp dụng theo quy trình đã duyệt.

Luồng ngoại lệ không phải nút bỏ qua mọi kiểm soát. Hệ thống cần phân biệt quyền tạo định danh tạm, quyền cho phép ngoại lệ hành chính và quyền truy cập dữ liệu. Ngoại lệ phải có lý do, người chịu trách nhiệm và đầu việc rà soát; nếu dùng cơ chế truy cập khẩn cấp thì cơ chế đó phải có chính sách và ghi nhận riêng.

### 7.2. Dấu vết tối thiểu cần truy được

Mỗi sự kiện quan trọng cần trả lời: ai làm, ở vai trò nào, trên đối tượng và phiên bản nào, lúc nào, hành động gì, kết quả gì và vì sao. Các sự kiện gồm tìm/xem hồ sơ theo phạm vi chính sách, sửa thông tin, xác minh, xử lý xung đột, chốt phiếu, tạo/dùng lại lượt, cấp ngoại lệ và hoàn tất việc bổ sung.

Nhật ký nên giữ mã đối tượng, phiên bản trước/sau, mã lý do và tham chiếu bằng chứng. Giá trị nhạy cảm trước/sau cần đặt trong kho lịch sử được phân quyền, không sao chép toàn bộ giấy tờ, mã thẻ và dữ liệu liên hệ vào thông báo hoặc log kỹ thuật phổ thông. Người được phép sửa hồ sơ không vì thế có quyền sửa/xóa nhật ký của chính mình. [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) là nguồn tra cứu cho sự kiện truy cập/thao tác và bảo vệ tính toàn vẹn của nhật ký; khác với việc mô tả nguồn hình thành phiên bản trong Provenance.

Ví dụ sự kiện nghiệp vụ minh họa, không phải cấu trúc bắt buộc của một chuẩn trao đổi:

```text
event_id: EVT-GD-108
event_type: ADMIN_SNAPSHOT_FINALIZED
check_in_id: TN-GD-031
patient_id: NB-GD-031
patient_version: 4
snapshot_id: HC-GD-031-v1
actor_id: NV-GD-04
actor_role: RECEPTIONIST
occurred_at: 2030-04-16T08:12:00+07:00
policy_version: GD-A-ADMIN-v3
decision: READY_WITH_FOLLOWUP
follow_up_ids: [BS-GD-031]
reason_code: MINIMUM_VERIFIED_ADDRESS_DEFERRED
evidence_reference: EVD-GD-031
correlation_id: REQ-GD-031
```

Khi sửa sau chốt, tạo sự kiện mới tham chiếu sự kiện/ảnh chụp cũ. Không sửa nội dung `ADMIN_SNAPSHOT_FINALIZED` để lịch sử có vẻ như địa chỉ mới đã được biết ngay từ đầu.

## 8. Tách quyền lợi dự kiến khỏi trách nhiệm tài chính đã ghi nhận

Tiếp nhận thường là nơi thu thập dữ liệu bảo hiểm hoặc bảo lãnh đầu tiên, nhưng không nên là nơi tự kết luận mọi khoản được trả. Cần làm rõ tối thiểu bốn lớp:

1. **Thông tin nguồn:** Mã tham chiếu quyền lợi, bên cung cấp, khoảng hiệu lực khai báo và người cung cấp.
2. **Kết quả kiểm tra dự kiến:** Nguồn phản hồi, thời điểm, phạm vi dịch vụ được kiểm tra, điều kiện và giới hạn. Phản hồi này có thể chưa đủ để xác nhận chi trả cuối cùng.
3. **Phân bổ trách nhiệm:** Khi có cơ sở xác nhận theo nghiệp vụ, ghi bên nào chịu khoản nào ở phiên bản tương ứng; khoản còn tranh chấp vẫn phải hiển thị chưa xác định.
4. **Dòng tiền thực tế:** Đã thu, đã hoàn, đã nhận từ bên chi trả và còn phải thu. Không đồng nhất số “bên bảo hiểm dự kiến chịu” với tiền đã vào tài khoản.

Ví dụ hoàn toàn giả lập: GD-A có bảng ước tính gói dịch vụ `DV-GD-01` là **500.000 đồng**, dự kiến bên bảo hiểm chịu **300.000 đồng**, người bệnh chịu **200.000 đồng**. Phép chia dự kiến khớp tổng: 300.000 + 200.000 = 500.000. Tuy nhiên, tại thời điểm chốt hành chính, phản hồi quyền lợi vẫn đang chờ và chưa có dịch vụ được ghi phí. Vì vậy:

| Nội dung | Giá trị được phép hiển thị |
|---|---|
| Tổng ước tính | 500.000 đồng, kèm phiên bản bảng ước tính |
| Bảo hiểm dự kiến | 300.000 đồng, **chưa xác nhận** |
| Người bệnh dự kiến | 200.000 đồng, **có thể thay đổi sau kiểm tra** |
| Phí thực tế đã ghi nhận | Chưa phát sinh trong tình huống |
| Tiền thực tế đã thu | 0 đồng theo sổ thu giả lập tại thời điểm đó |
| Trách nhiệm cuối cùng | Chưa xác định; không gán toàn bộ cho người bệnh vì hệ thống quyền lợi chưa trả lời |

Không tính “còn phải thu người bệnh = 200.000” như một khoản nợ đã xác nhận chỉ từ bảng ước tính. Mở lượt không tự tạo hóa đơn cho gói dự kiến. Một thay đổi về mã người bệnh hoặc bên bảo lãnh cần chuyển việc đánh giá tác động sang người có quyền, không tự sửa sổ thu cũ.

## 9. Ví dụ hoàn chỉnh: đủ tối thiểu, thiếu địa chỉ và có lịch nghi trùng

### 9.1. Dữ kiện ban đầu

Tất cả dữ kiện sau là giả lập tại GD-A, múi giờ `+07:00`:

- Ngày tiếp nhận: `2030-04-16`.
- Người đến: **Người giả lập Hòa 031**, khai ngày sinh `1990-06-18`.
- Hồ sơ `NB-GD-031`, phiên bản 4, có cùng họ tên giả lập và ngày sinh. Mã thẻ nội bộ được xuất trình giúp tìm hồ sơ; nhân viên vẫn đối chiếu dữ kiện chủ động cung cấp theo chính sách GD-A.
- Hai lịch `LH-GD-071` và `LH-GD-072` cùng lúc `08:30`, cùng cơ sở và cùng hoạt động dự kiến. Chưa có lượt được tạo. Chưa được kết luận lịch nào là lịch trùng chỉ bằng thời gian giống nhau.
- Người bệnh cho biết địa chỉ đã đổi nhưng chưa nhớ đủ phần địa chỉ mới. Địa chỉ cũ vẫn ở hồ sơ và không được coi là vừa xác minh.
- Email không sử dụng trong lần đến này. Người đi cùng chưa có xác nhận thẩm quyền nhận kết quả.
- Quyền lợi đang chờ kiểm tra; bảng dự kiến 500.000/300.000/200.000 đồng là ví dụ ở mục 8. Chưa ghi phí, chưa thu tiền.

Theo chính sách học tập GD-A, địa chỉ mới là trường được bổ sung sau; email không áp dụng; định danh tối thiểu và liên kết đúng lần đến phải rõ trước mở lượt thường lệ.

### 9.2. Dòng xử lý và bàn giao

| Thời điểm giả lập | Hành động | Kết quả phải lưu |
|---|---|---|
| 08:05 | Nhân viên `NV-GD-04` tìm hồ sơ và đối chiếu định danh | Phiếu `TN-GD-031`, tham chiếu hồ sơ phiên bản 4; nguồn và kết luận kiểm tra |
| 08:07 | Ghi cảnh báo hai lịch có thể trùng, chuyển người có quyền xử lý lịch | Chưa tạo thêm lượt; không xóa hoặc tự hủy lịch nào |
| 08:10 | Người có quyền xác nhận `LH-GD-072` là bản đặt lặp cho cùng nhu cầu, giữ `LH-GD-071` theo xác nhận trong ca giả lập | Ghi quyết định xử lý lịch, lý do, người quyết định; lịch lặp được hủy theo quy trình và vẫn có lịch sử |
| 08:11 | Phân loại trường thiếu | Địa chỉ mới `UNKNOWN`, địa chỉ cũ giữ nhãn chưa xác nhận lại; email `NOT_APPLICABLE`; quyền nhận kết quả của người đi cùng chưa được cấp |
| 08:11 | Tạo việc `BS-GD-031` cho tổ bổ sung hành chính, người nhận `NV-GD-08` | Hạn `2030-04-16T11:00:00+07:00`; bổ sung địa chỉ, ghi nguồn và xác minh theo chính sách |
| 08:12 | Chốt ảnh chụp `HC-GD-031-v1`, trạng thái `READY_WITH_FOLLOWUP` | Đủ điều kiện tối thiểu thường lệ, kèm việc còn mở; quyền lợi và tài chính vẫn riêng |
| 08:13 | Tạo lượt `LK-GD-031` bằng yêu cầu `REQ-GD-031` | Liên kết `NB-GD-031`, `LH-GD-071` và ảnh chụp hành chính; chưa sinh chỉ định hoặc kết quả |
| 08:14 | Quầy khác gửi lại cùng yêu cầu sau lỗi mạng | Nhận lại `LK-GD-031`; không tạo lượt thứ hai |
| 10:20 | Người phụ trách nhận được địa chỉ mới qua kênh được phép, đối chiếu theo chính sách | Tạo phiên bản hồ sơ mới và ảnh chụp bổ sung `HC-GD-031-v2`; lưu nguồn, thời điểm, người cập nhật |
| 10:25 | Đóng việc bổ sung sau kiểm tra | `BS-GD-031` hoàn tất trước hạn; bản chốt v1 và thời điểm mở lượt ban đầu vẫn giữ nguyên |

Thông báo bàn giao chỉ cần cho đơn vị nhận biết mã lượt, tình trạng định danh, giới hạn liên quan và việc còn mở. Không phát tán toàn bộ giấy tờ định danh hay bảng quyền lợi cho mọi người trong danh sách nhận thông báo.

### 9.3. Tiêu chí chấp nhận của tình huống

- Chỉ có một lượt phù hợp được tạo cho lần đến đã xác nhận; gửi lại yêu cầu không tăng số lượt.
- Không có sự kiện gộp hồ sơ; cảnh báo lịch trùng được giải quyết bằng quyết định có quyền và lịch sử được giữ.
- Ngày sinh không bị sửa, địa chỉ mới không bị bịa, địa chỉ cũ không mang nhãn “đã xác minh hôm nay”.
- Việc bổ sung có trường cụ thể, chủ việc, hạn xử lý và bằng chứng hoàn tất; trạng thái chốt v1 thể hiện rõ còn việc được phép để sau.
- Người đi cùng không được cấp quyền nhận kết quả chỉ vì có mặt tại quầy.
- Số tiền dự kiến không xuất hiện như khoản thu đã thực hiện hoặc trách nhiệm cuối cùng.
- Khi mở lại lịch sử, có thể giải thích vì sao lượt đã được mở lúc 08:13 dù địa chỉ mới chỉ được bổ sung lúc 10:20.

Các tiêu chí sau chuyển yêu cầu thành kết quả có thể kiểm thử, trên cùng ca giả lập:

| Mã | Given — tiền điều kiện | When — thao tác | Then — đầu ra phải kiểm chứng |
|---|---|---|---|
| AC-01 | Định danh đã đối chiếu, lịch lặp đã được người có quyền xử lý; địa chỉ mới chưa biết nhưng được phép để sau | Chốt phiếu `TN-GD-031` lúc 08:12 | Lưu `HC-GD-031-v1 = READY_WITH_FOLLOWUP`, tham chiếu hồ sơ phiên bản 4 và việc `BS-GD-031` có người nhận `NV-GD-08`, hạn 11:00; không đặt địa chỉ thành đã xác minh |
| AC-02 | `REQ-GD-031` đã tạo `LK-GD-031` thành công lúc 08:13 | Gửi lại cùng yêu cầu do mất phản hồi | Trả lại `LK-GD-031`, số lượt vẫn bằng 1; lưu dấu vết dùng lại thay vì sự kiện tạo lượt mới |
| AC-03 | Đã có bản chốt v1 và lượt đang diễn ra | Bổ sung, đối chiếu địa chỉ lúc 10:20 rồi đóng việc lúc 10:25 | Tạo phiên bản hồ sơ mới cùng `HC-GD-031-v2` liên kết v1, ghi nguồn/người/thời điểm; việc được đóng bằng chứng, bản v1 không đổi và lượt không bị mở lại |
| AC-04 | Người đi cùng chưa được xác nhận quyền nhận kết quả; quyền lợi vẫn đang chờ và sổ thu bằng 0 | Yêu cầu xem kết quả hoặc xem bảng trách nhiệm tài chính | Không cấp quyền nhận kết quả từ quan hệ đi cùng; vẫn tách dự kiến 500.000/300.000/200.000 khỏi trách nhiệm cuối cùng chưa xác định và tiền đã thu 0 đồng |

### 9.4. Các nhánh ngoại lệ cần kiểm chứng riêng

| Thay đổi trong dữ kiện | Kết quả nghiệp vụ mong đợi |
|---|---|
| Người đến khai ngày sinh khác hồ sơ | Chuyển `CONFLICT`; không sửa ngày sinh theo khai báo để bấm tiếp; xử lý danh tính theo quyền hoặc dùng luồng ngoại lệ đã duyệt nếu phù hợp |
| Có hai hồ sơ cùng tên và ngày sinh | Không tự gộp, không tự chọn hồ sơ có lịch hẹn mới nhất; giao quản trị hồ sơ thẩm định |
| Một lượt phù hợp đã được mở ở quầy khác | Hiển thị lượt hiện có để xác nhận và dùng lại, không tạo lượt bù vì giao diện cũ |
| Hai lịch cùng giờ nhưng là hai hoạt động độc lập hợp lệ | Không tự hủy một lịch; chuyển xử lý xung đột lịch và xác định quan hệ với lượt theo chính sách |
| Chưa có địa chỉ lúc 11:00 | Việc chuyển quá hạn và báo đầu mối nhận; không tự đóng lượt hoặc đánh dấu dữ liệu đã xác minh |
| Hệ thống quyền lợi không phản hồi | Hiển thị đang chờ; giao việc theo dõi; không tự ghi bảo hiểm từ chối hoặc chuyển toàn bộ dự kiến thành nợ người bệnh |
| Cần được tiếp nhận ngay nhưng chưa có giấy tờ | Chuyển luồng tiếp nhận có thẩm quyền, quản lý định danh tạm và bổ sung sau; không đòi hoàn tất ma trận thường lệ trước chăm sóc |

Các nhánh là những biến thể độc lập để kiểm tra yêu cầu, không cộng dồn thành một hồ sơ có mọi vấn đề cùng lúc.

### 9.5. Vì sao chọn các điểm thiết kế này?

1. **Ảnh chụp tại lúc chốt và phiên bản bổ sung riêng:** Cho phép giải thích quyết định mở lượt bằng dữ kiện thực sự đã biết lúc 08:12, không dùng địa chỉ nhận lúc 10:20 để hợp thức hóa ngược lịch sử. Trường mới vẫn có nguồn và người chịu trách nhiệm.
2. **Việc bổ sung tách khỏi trạng thái lượt:** `BS-GD-031` có thể chuyển quá hạn mà không tự đóng `LK-GD-031`. Nhờ vậy, trường hành chính được phép để sau không làm gián đoạn hoạt động đã tiếp nhận; các hành động cần dữ liệu đó vẫn bị giới hạn đúng phạm vi.
3. **Mã yêu cầu kết hợp kiểm tra xung đột khi lưu:** Mã chống lặp giải quyết gửi lại cùng yêu cầu; kiểm tra lúc lưu giải quyết hai yêu cầu khác nhau của hai quầy. Chỉ dùng một trong hai sẽ bỏ sót một loại trùng, còn cấm một người có nhiều lượt mỗi ngày sẽ chặn nhầm nhu cầu hợp lệ.
4. **Quyền nhận dữ liệu và tài chính không kế thừa từ hành chính:** Nhãn `READY_WITH_FOLLOWUP` chỉ nói về điều kiện chốt, không xác nhận quyền nhận kết quả, trách nhiệm bảo hiểm hoặc dòng tiền. Thiết kế này ngăn một thao tác tại quầy vô tình mở rộng quyền hoặc ghi nhận nợ sai.

## 10. Sửa hành chính sau khi lượt đã có giao dịch

Chốt trước mở lượt tạo một mốc trách nhiệm, không làm dữ liệu bất biến vĩnh viễn. Cần cho phép sửa đúng quyền nhưng phải đánh giá tác động.

### 10.1. Nếu phát hiện gắn nhầm người

Ghi nhận sự cố và thông báo đầu mối chịu trách nhiệm theo quy trình cơ sở. Đánh dấu các liên kết cần kiểm tra, hạn chế hành động có nguy cơ tiếp tục chia sẻ nhầm trong phạm vi được phê duyệt và giữ nguyên dấu vết. Không chỉ thay `patient_id` của lượt rồi coi mọi chỉ định, kết quả và khoản thu đã tự đúng. Việc hiệu chỉnh liên kết hoặc gộp hồ sơ cần quy trình riêng và phê duyệt phù hợp; việc xử lý hành chính không được làm gián đoạn chăm sóc cần thiết.

### 10.2. Nếu dịch vụ đã thu tiền rồi bị hủy

Việc hoàn thiện lại hồ sơ không tự hủy dịch vụ hoặc xóa khoản thu. Yêu cầu hủy cần tham chiếu dịch vụ/chỉ định, trạng thái thực hiện, khoản phí và chứng từ thu. Bộ phận có quyền xác nhận khả năng hủy, nghĩa vụ hoàn, bên nhận tiền và chứng từ hoàn theo quy trình tài chính. Phiếu tiếp nhận chỉ liên kết đến hồ sơ xử lý này, không ghi đè trạng thái “đã thu” thành “chưa thu” để cân số.

### 10.3. Nếu đã có kết quả cần hiệu chỉnh

Sửa họ tên hoặc định danh hành chính không cho nhân viên tiếp nhận quyền sửa nội dung kết quả. Nếu thay đổi ảnh hưởng tài liệu đã phát hành hoặc người nhận, chuyển đầu mối được phép đánh giá việc đính chính/phát hành lại, lưu quan hệ phiên bản cũ-mới, lý do và phạm vi thông báo. Không xóa phiên bản cũ, chuyển kết quả sang người khác hoặc gửi lại cho mọi người từng có mặt ở quầy.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả trong vận hành | Cách sửa |
|---|---|---|
| Mọi trường trên biểu mẫu đều bắt buộc trước mở lượt | Nhân viên nhập dữ liệu giả hoặc giữ người bệnh tại quầy không cần thiết | Phân lớp tối thiểu, bổ sung sau, không áp dụng; có luồng ngoại lệ không trì hoãn chăm sóc |
| “Đã quét thẻ” đồng nghĩa đã xác minh | Thẻ hoặc lịch có thể dẫn tới hồ sơ ứng viên chưa đúng người | Tách tìm kiếm khỏi đối chiếu và lưu kết quả kiểm tra cụ thể |
| Tên, ngày sinh giống nhau thì tự gộp | Mất khả năng phân biệt người và sai chuỗi dữ liệu | Cảnh báo nghi trùng, thẩm định và phê duyệt riêng |
| Ô trống nghĩa là dữ liệu chưa có | Không phân biệt chưa hỏi, không biết, từ chối và không áp dụng | Mã hóa lý do thiếu và mức xác minh |
| Chỉ có nút “hồ sơ hoàn tất” | Không biết còn nợ gì và ai phải làm | Tách trạng thái, thêm danh sách việc có chủ và hạn |
| Kiểm tra trùng trước khi bấm là đủ | Hai quầy cùng tạo hai lượt | Kiểm tra lại lúc lưu, mã chống lặp và xử lý xung đột |
| Có thẻ bảo hiểm thì đã chắc bên bảo hiểm trả | Ước tính bị sử dụng như khoản thu hoặc trách nhiệm đã xác nhận | Hiển thị nguồn, phạm vi, thời điểm và nhãn dự kiến; tách khỏi sổ thu |
| Người nộp tiền được nhận kết quả | Chia sẻ dữ liệu vượt quyền | Xác minh quyền đại diện/nhận dữ liệu theo giao dịch, độc lập với thanh toán |
| Sửa dữ liệu hiện tại rồi xóa dấu vết cũ | Không giải thích được quyết định mở lượt trước đây | Giữ phiên bản, ảnh chụp chốt, lý do và sự kiện hiệu chỉnh |

## Bài thực hành

Mỗi bài dưới đây là một ca độc lập, không cộng dồn số tiền hoặc vấn đề sang ca khác. Thứ tự đi từ phân loại và bàn giao cơ bản đến xung đột, tài chính và thiết kế chống trùng.

### Bài 1: Thiếu dữ liệu được phép bổ sung sau

Phiếu giả lập `TN-GD-B1`, hồ sơ `NB-GD-B1`, đang được kiểm tra lúc `2030-04-17T09:00:00+07:00` tại GD-A. Đã đối chiếu đủ định danh tối thiểu, xác nhận đúng lần đến, không có lượt trùng. Địa chỉ mới chưa rõ, được phép bổ sung sau; email không dùng. Tổ bổ sung phân công `NV-GD-09`, hạn `2030-04-17T11:00:00+07:00`; nguồn dự kiến là người bệnh qua kênh đã được cơ sở cho phép.

Hãy lập một đầu việc bổ sung gồm mã, đối tượng, trường thiếu, trạng thái, người nhận, hạn, nguồn, giới hạn lúc chờ và bằng chứng để đóng việc. Xác định trạng thái hành chính có thể chốt và giải thích vì sao không cần ép nhập email.

### Bài 2: Định danh chưa đủ nhưng biểu mẫu gần kín

Một phiếu đã có họ tên, điện thoại, địa chỉ và ảnh thẻ. Ngày sinh người đến cung cấp khác hồ sơ, hai hồ sơ trong hệ thống có tên giống nhau. Nhân viên đề xuất chọn hồ sơ có lần đến gần nhất, sửa ngày sinh rồi đánh dấu hoàn tất.

Hãy xác định: trạng thái định danh; các thao tác chưa được phép; đầu mối cần xử lý; thông tin cần giữ để giải thích quyết định; cách bảo đảm việc xử lý hành chính không trì hoãn trường hợp cần được tiếp nhận ngay. Không đề xuất gộp tự động hoặc cách đánh giá chuyên môn.

### Bài 3: Phân biệt tiền dự kiến và tiền đã thu

Một bảng ước tính giả lập có tổng 800.000 đồng, bên bảo hiểm dự kiến 500.000 đồng và người bệnh dự kiến 300.000 đồng. Phản hồi quyền lợi chưa có; sổ thu ghi một khoản tạm ứng hợp lệ 100.000 đồng. Đây là ca độc lập, không cộng với ví dụ 500.000 đồng trước đó.

Hãy thiết kế phần hiển thị tránh hiểu sai, chỉ ra số nào đã là dòng tiền, số nào là dự kiến và vì sao chưa thể kết luận khoản nợ cuối cùng. Nếu dịch vụ bị hủy, ai phải xử lý yêu cầu hoàn và vì sao không được xóa khoản thu 100.000 đồng?

### Bài 4: Hai quầy và một yêu cầu mở lượt

Hai quầy cùng mở phiếu `TN-GD-X`. Quầy A đã tạo lượt thành công nhưng không nhận được phản hồi mạng. Quầy B vẫn thấy màn hình chưa có lượt. Mô tả cách trả kết quả cho lần gửi lại của A và cách phát hiện xung đột với yêu cầu khác của B. Liệt kê sự kiện cần lưu để phân biệt thao tác thử lại với một lần đến mới hợp lệ.

## Câu hỏi tự kiểm tra

1. Vì sao “điền đủ mọi ô” không phải tiêu chí tốt để hoàn thiện hành chính?
2. Điểm khác nhau giữa lịch hẹn, phiếu tiếp nhận và lượt khám là gì?
3. Khi nào được chốt trạng thái sẵn sàng kèm bổ sung? Khi nào không được dùng trạng thái này?
4. Một địa chỉ được cập nhật sau mở lượt cần lưu những mốc và phiên bản nào?
5. Vì sao nghi trùng không đủ để nhân viên tiếp nhận gộp hai hồ sơ?
6. Người trả tiền có tự có quyền nhận kết quả không? Dữ liệu nào cần kiểm tra riêng?
7. Vì sao bảo hiểm dự kiến chi trả không thể được ghi như tiền đã nhận?
8. Khi trường hành chính quá hạn bổ sung, hệ thống nên xử lý đầu việc hay tự đóng lượt? Giải thích.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành và 8 câu hỏi tự kiểm tra</summary>

**Bài 1:** Có thể chốt `READY_WITH_FOLLOWUP` vì đề đã xác nhận đủ tối thiểu và cho phép bổ sung địa chỉ sau. Một sản phẩm đạt yêu cầu là việc `BS-GD-B1` liên kết phiếu `TN-GD-B1` và hồ sơ `NB-GD-B1`, trường địa chỉ mới ở trạng thái `UNKNOWN`, người nhận `NV-GD-09`, hạn `2030-04-17T11:00:00+07:00`, nguồn là người bệnh qua kênh được phép. Trong lúc chờ không dùng địa chỉ cũ như vừa xác minh hoặc gửi đến kênh chưa được xác nhận. Đóng việc sau khi ghi giá trị mới, nguồn, thời điểm, người nhập/người đối chiếu theo chính sách và tham chiếu phiên bản mới; giữ bản chốt cũ. Email là `NOT_APPLICABLE`, không cần giá trị giả hoặc việc đòi bổ sung vì giao dịch này không sử dụng email.

**Bài 2:** Trạng thái là xung đột/chưa xác minh, không phải đã đạt tối thiểu. Không chọn theo lần đến gần nhất, không ghi đè ngày sinh, không tự gộp. Giữ dữ liệu khai báo mới, phiên bản hồ sơ ứng viên, kết quả đối chiếu và người thực hiện; chuyển cán bộ quản trị hồ sơ hoặc đầu mối được giao. Nếu cần tiếp nhận ngay, áp dụng luồng có thẩm quyền với định danh tạm khi cần và bổ sung hành chính sau, không đòi giải quyết hết xung đột trước chăm sóc.

**Bài 3:** Tách bảng dự kiến 800.000 = 500.000 + 300.000 khỏi sổ thu tạm ứng 100.000. Nhãn quyền lợi là đang chờ kiểm tra. Chưa thể kết luận người bệnh còn nợ 200.000 đồng như nghĩa vụ cuối cùng chỉ bằng phép trừ dự kiến. Thu ngân/kế toán và đầu mối có quyền xử lý hủy, hoàn theo nghiệp vụ; khoản thu gốc cần giữ, kèm chứng từ hoàn/điều chỉnh nếu được phê duyệt.

**Bài 4:** A gửi lại cùng mã yêu cầu phải nhận cùng lượt đã được tạo. B cần được kiểm tra lại dữ liệu lúc ghi; nếu đã có lượt phù hợp thì trả tham chiếu để xác nhận dùng lại hoặc báo xung đột, không tạo bản sao. Lưu mã yêu cầu, phiếu và phiên bản, người thao tác, thời điểm, lượt trả về, kết quả tạo mới/dùng lại/xung đột. Không dùng quy tắc một người một ngày để loại nhầm lần đến hợp lệ khác.

**Câu 1:** Có trường không cần, chưa biết hoặc được bổ sung sau; ép đủ tạo dữ liệu giả và trì hoãn không phù hợp. Mục tiêu là đúng người, đúng lần đến, biết giới hạn và việc còn mở.

**Câu 2:** Lịch hẹn quản lý kế hoạch; phiếu tiếp nhận ghi quá trình kiểm tra và quyết định hành chính; lượt quản lý lần tương tác thực tế theo quy trình cơ sở. Chúng cần liên kết nhưng không thay thế nhau.

**Câu 3:** Chỉ khi đủ toàn bộ điều kiện tối thiểu thường lệ và phần còn thiếu được phép để sau, có người nhận và hạn. Không dùng để che xung đột danh tính hoặc tránh quy trình ngoại lệ.

**Câu 4:** Giữ phiên bản trước, nguồn và giá trị cập nhật, thời điểm ghi nhận/hiệu lực nếu biết, người sửa, lý do, ảnh chụp lúc chốt ban đầu và ảnh chụp bổ sung. Không đổi ngược thời điểm biết dữ liệu.

**Câu 5:** Tương đồng không chứng minh cùng người; gộp tác động đến chỉ định, kết quả, quyền truy cập và tài chính. Cần thẩm định và phê duyệt theo quyền, giữ nguồn-đích và lịch sử.

**Câu 6:** Không. Kiểm tra riêng danh tính người nhận, thẩm quyền/phạm vi đại diện, mục đích, loại dữ liệu, kênh và điều kiện áp dụng theo quy trình.

**Câu 7:** Dự kiến là ước tính theo nguồn và điều kiện, chưa phải dòng tiền hoặc kết luận quyết toán. Sổ thu/đối soát và phân bổ trách nhiệm có trạng thái, chứng từ và thời điểm riêng.

**Câu 8:** Xử lý trạng thái việc, nhắc/chuyển đúng người và ghi giới hạn còn lại theo chính sách; không tự đóng lượt, hủy dịch vụ hoặc tạo khoản nợ vì một trường hành chính quá hạn.

</details>

## Checklist nghiệm thu

- [ ] Bộ dữ liệu tối thiểu được định nghĩa theo luồng thường lệ và có người phê duyệt nghiệp vụ.
- [ ] Tìm kiếm ứng viên khác với đối chiếu và xác minh; nghi trùng không tự gộp.
- [ ] Trường thiếu có lý do, mức xác minh và quy tắc áp dụng; không có giá trị giả để qua kiểm tra.
- [ ] Việc bổ sung có chủ, người nhận, hạn cụ thể, giới hạn trong lúc chờ và bằng chứng đóng.
- [ ] Có đường tiếp nhận ngoại lệ theo thẩm quyền, không dùng thủ tục, quyền lợi hoặc thanh toán để trì hoãn chăm sóc cần thiết.
- [ ] Quyền đại diện và quyền nhận dữ liệu được kiểm tra độc lập với việc đi cùng hoặc trả tiền.
- [ ] Chốt hành chính lưu phiên bản dữ liệu/quy tắc và kiểm tra lại khi phiên bản thay đổi.
- [ ] Tạo lượt có chống lặp và xử lý hai quầy cùng thao tác; không hạn chế sai một người một lượt mỗi ngày.
- [ ] Quyền lợi dự kiến, trách nhiệm được xác nhận và dòng tiền hiển thị riêng.
- [ ] Sửa sau chốt tạo dấu vết mới; ảnh chụp cũ, khoản thu và phiên bản kết quả không bị xóa để che thay đổi.

## Tài liệu tham khảo

- [HL7 FHIR R4 Patient, v4.0.1](https://hl7.org/fhir/R4/patient.html): mô tả thông tin nhân khẩu, hành chính và định danh liên quan đến người nhận dịch vụ.
- [HL7 FHIR R4 Encounter, v4.0.1, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html): đối chiếu phạm vi lượt tương tác và quan hệ với lịch hẹn; lưu ý cách tổ chức lượt phụ thuộc ngữ cảnh cơ sở.
- [HL7 FHIR R4 AuditEvent, v4.0.1](https://hl7.org/fhir/R4/auditevent.html): tra cứu việc ghi nhận tác nhân, thời điểm, đối tượng, kết quả truy cập/thao tác và bảo vệ nhật ký khỏi sửa/xóa tùy tiện; phục vụ phần phân quyền và dấu vết tiếp nhận.
- [HL7 FHIR R4 Provenance, v4.0.1](https://hl7.org/fhir/R4/provenance.html): tra cứu nguồn, hoạt động và tác nhân hình thành hoặc sửa một phiên bản dữ liệu; phục vụ thiết kế sửa hành chính sau chốt có tham chiếu phiên bản.

Các nguồn đã được mở đối chiếu, dùng để làm rõ ranh giới đối tượng và cơ sở thiết kế truy vết, không xác nhận chính sách nội bộ của ví dụ. Toàn bộ ma trận bắt buộc, vai trò GD-A, mốc thời gian, bộ trạng thái nội bộ, số tiền và tiêu chí tiếp nhận trong bài là thiết kế học tập. Khi áp dụng thực tế, phải xác nhận với các bộ phận tiếp nhận, quản trị hồ sơ, chuyên môn, quyền lợi, tài chính và phụ trách bảo vệ dữ liệu của cơ sở; không suy từ ví dụ thành quy định về điều kiện chăm sóc, bảo hiểm hoặc nghĩa vụ thanh toán.
