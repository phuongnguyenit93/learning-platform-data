# Học bù, đổi phòng và hủy buổi học

> **Trọng tâm bài học:** Phân tích thay đổi từng buổi học, từ quyết định dừng hoặc đổi phòng đến bố trí bù và xác nhận phần học tập đã thực hiện. **Nguyên tắc cốt lõi:** Không đánh đồng duyệt phương án với áp dụng lịch, không đánh đồng lịch bù với nghĩa vụ đã hoàn thành; mọi quyết định phải dựa trên đăng ký hiện hành, chương trình theo khóa, cơ sở và phiên bản chính sách có hiệu lực.

## Mục tiêu học tập

- Phân biệt đổi phòng, hủy buổi và học bù với hủy lớp học phần, rút đăng ký và thi lại.
- Tính phần nghĩa vụ còn thiếu theo loại hoạt động, khối lượng thực tế được công nhận và quyết định miễn hợp lệ.
- Kiểm chứng phương án theo sức chứa, lịch giảng viên, lịch người học, lịch thi và thời gian chuyển campus.
- Thiết kế hồ sơ thay đổi có phạm vi buổi, phiên bản lịch, thẩm quyền, liên kết bù và bằng chứng nghiệm thu.
- Xử lý dữ liệu thay đổi đồng thời, tranh suất cuối và lỗi thông báo mà không phá lịch sử hoặc quyền đã được xác lập hợp lệ.

## 1. Mục tiêu và phạm vi

Trong quản lý đào tạo, lịch đã công bố vẫn có thể thay đổi vì giảng viên vắng, phòng không sử dụng được, thiết bị hỏng hoặc một sự kiện làm gián đoạn việc dạy học. Bài toán không chỉ là sửa ô thời gian hay tên phòng. Cơ sở đào tạo phải biết **buổi nào bị ảnh hưởng, phần học tập nào còn thiếu, ai có quyền quyết định và người học đang được thông báo lịch nào**.

Bài này phân tích ba nghiệp vụ:

- **Học bù:** bố trí hoạt động thay thế cho nghĩa vụ dạy học chưa hoàn thành.
- **Đổi phòng:** thay tài nguyên hoặc địa điểm của một hay nhiều buổi, có thể giữ nguyên thời gian.
- **Hủy buổi học:** dừng một lần tổ chức đã lên lịch, đồng thời xác định cách xử lý phần học tập còn lại.

Phạm vi là lịch học và tác động tới việc tổ chức đào tạo. Hủy lớp học phần, rút đăng ký học phần, tổ chức thi lại và điều chỉnh học phí là những quyết định riêng, không được suy ra tự động từ việc hủy một buổi.

Các mã, mốc thời gian và quy định dưới đây là **tình huống học tập giả định**, không phải quy chế chung cho mọi trường.

## 2. Định danh đúng đối tượng bị thay đổi

| Đối tượng | Ý nghĩa trong bài toán | Ví dụ giả định |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục và chương trình đào tạo | HP-CSDL, Cơ sở dữ liệu |
| Lớp học phần | Một lần mở học phần cho một nhóm người học | CSDL-02 trong kỳ HK1-2027 |
| Kỳ học | Khung thời gian tổ chức đào tạo | HK1-2027 |
| Buổi học | Một lần tổ chức cụ thể của lớp học phần | Buổi B07, ngày 12/10, 08:00–10:00 |
| Lần đăng ký | Quan hệ đăng ký cụ thể của một người học với lớp học phần, có trạng thái và thời điểm hiệu lực | DK-381 thuộc sinh viên SV-18 |
| Lần thi | Một lần tham gia đánh giá theo quy chế thi | LT-112, không phải buổi học bù |
| Chương trình áp dụng cho khóa | Phiên bản chương trình mà người học được xét theo | CT-CNTT-K27-v2 |
| Phiên bản lịch | Trạng thái lịch được công bố tại một lần cập nhật | Lịch lớp v6 |

Một học phần có thể có nhiều lớp học phần. Một lớp học phần có nhiều buổi, và mỗi buổi có thể dùng tài nguyên khác nhau. Sửa buổi B07 không có nghĩa là sửa danh mục HP-CSDL hoặc toàn bộ lịch CSDL-02.

Người học học lại vẫn có lần đăng ký riêng ở lớp đang học. Không dùng một đăng ký cũ hoặc một lần thi cũ để đại diện cho quyền tham gia buổi hiện tại.

### 2.1. Mẫu lịch không phải buổi học cụ thể

Mẫu “08:00–10:00 mỗi tuần tại P301” là quy tắc sinh lịch. Buổi B07 là một lần tổ chức có ngày, trạng thái và lịch sử riêng.

Khi nhận yêu cầu đổi phòng, phải chốt phạm vi:

1. Chỉ buổi B07.
2. Danh sách buổi được chọn.
3. Các buổi chưa diễn ra từ một ngày xác định.
4. Toàn bộ các buổi tương lai của chuỗi.

Không mặc định “đổi phòng lớp” nghĩa là đổi tất cả buổi. Nếu một buổi đã có ngoại lệ riêng, việc sửa chuỗi phải cho thấy ngoại lệ ấy được giữ hay thay thế. Buổi đã diễn ra không được thay địa điểm hồi tố như thể lịch ban đầu chưa từng tồn tại.

## 3. Mỗi quyết định phải thuộc một bộ chính sách cụ thể

Một quy định “được báo đổi lịch trước 24 giờ” chỉ dùng được khi xác định rõ ai ban hành, áp dụng cho ai và từ khi nào.

Hồ sơ thay đổi cần tham chiếu:

- Cơ sở đào tạo và cơ sở/campus liên quan.
- Bậc, hệ, hình thức đào tạo và loại lớp.
- Kỳ học; chương trình áp dụng cho từng khóa hoặc từng nhóm người học liên quan.
- Mã, phiên bản và thời gian hiệu lực của chính sách lịch học.
- Chính sách điểm danh, công nhận thời lượng, hỗ trợ người học và tài nguyên liên quan.
- Thẩm quyền phê duyệt, ngoại lệ khẩn cấp và giới hạn của từng quyền.

Nếu lớp ghép nhiều khóa, không lấy quy định của một khóa áp cho cả lớp. Cần xác định phần quy tắc dùng chung và cách xử lý khi nghĩa vụ của các nhóm khác nhau.

### Bộ quy định minh họa của Trường An Học

Ví dụ xuyên suốt sử dụng cơ sở đào tạo giả định **Trường An Học**, campus A, kỳ **HK1-2027**:

| Nội dung | Quy định minh họa |
|---|---|
| Chính sách lịch | CS-LICH-A-v3, áp dụng trong HK1-2027 cho các lớp thuộc phạm vi đã công bố |
| Thay đổi thông thường | Đề nghị trước thời điểm bắt đầu buổi gốc tối thiểu 24 giờ |
| Sự cố khẩn cấp | Được dừng buổi ngay để bảo đảm an toàn; phòng đào tạo xử lý phương án tiếp theo |
| Thời gian chuyển campus | Tối thiểu 30 phút khi hai buổi liên tiếp ở hai campus khác nhau |
| Công nhận hoạt động bù | Phải bảo toàn khối lượng còn thiếu theo từng loại hoạt động; đổi hình thức cần phê duyệt chuyên môn riêng |
| Miễn tổ chức phần còn thiếu | Chỉ được thực hiện nếu có căn cứ và quyết định của người có thẩm quyền; không phải lựa chọn mặc định |

Giảng viên không mặc nhiên được phê duyệt mọi thay đổi do mình đề nghị. Ma trận thẩm quyền của cơ sở xác định khi nào cần trưởng đơn vị, phòng đào tạo, đơn vị quản lý phòng hoặc người phụ trách chuyên môn.

Phải lưu chính sách dùng lúc quyết định và lúc áp dụng. Nếu chính sách đổi khi yêu cầu còn chờ, cần xác định yêu cầu được chuyển tiếp theo quy định cũ hay phải đánh giá lại. Không dùng “quy định mới nhất” để âm thầm viết lại quyết định lịch sử.

## 4. Mô hình nghiệp vụ: thay đổi lịch và nghĩa vụ còn thiếu

### 4.1. Tách yêu cầu thay đổi khỏi kết quả thực tế

| Nhóm thông tin | Nội dung cần quản lý |
|---|---|
| Yêu cầu | Người đề nghị, lý do, loại thay đổi, phạm vi buổi, thời điểm gửi |
| Phương án | Thời gian/phòng/hình thức mới, phần học tập được thay thế, nhóm bị ảnh hưởng |
| Kiểm tra | Xung đột, sức chứa, điều kiện phòng, khung kỳ học và phiên bản dữ liệu đã kiểm tra |
| Quyết định | Người quyết định, kết quả, căn cứ chính sách, ngoại lệ được chấp thuận |
| Áp dụng | Phiên bản lịch cũ/mới, tài nguyên giữ hoặc giải phóng, thời điểm có hiệu lực |
| Tổ chức thực tế | Có diễn ra không, thời lượng thực hiện, phần còn thiếu, dữ liệu điểm danh |
| Truyền thông | Người nhận, phiên bản lịch được báo, trạng thái gửi và xác nhận nếu cần |

“Đã duyệt” không đồng nghĩa với “đã đổi lịch thành công”. Phòng được chọn có thể đã được lớp khác đặt trước thời điểm áp dụng. “Đã áp dụng” cũng không có nghĩa là buổi mới đã diễn ra.

### 4.2. Ba loại thay đổi khác nhau

**Đổi phòng đơn thuần:** giữ ngày giờ và nội dung, thay tài nguyên. Không tạo thêm nghĩa vụ học tập và không tự sinh buổi học bù.

**Hủy buổi:** đánh dấu một buổi dự kiến sẽ không diễn ra; giải phóng tài nguyên theo quy tắc. Nếu buổi chưa dạy còn nghĩa vụ phải thực hiện thì tạo khoản thiếu cần xử lý.

**Học bù:** tạo một hoặc nhiều buổi thay thế, có liên kết với phần thiếu của buổi gốc. Bố trí buổi bù mới chỉ là có kế hoạch, chưa xóa phần thiếu cho đến khi hoạt động được thực hiện và công nhận.

Dời B07 sang thời điểm khác có thể được mô hình hóa là điều chỉnh chính B07 với lịch sử phiên bản, hoặc ngừng B07 và tạo B07-BU liên kết thay thế. Cơ sở chọn một cách nhất quán. Dù chọn cách nào, không được tính cả buổi gốc lẫn buổi thay thế vào khối lượng đã dạy.

### 4.3. Khối lượng phải có đơn vị và loại hoạt động

Không chỉ lưu “bù 2 tiết”. Phải biết:

- Một tiết tương ứng bao nhiêu phút theo chính sách đang áp dụng.
- Phần còn thiếu là lý thuyết, thực hành, thí nghiệm hay hoạt động khác.
- Nghĩa vụ thuộc lớp, nhóm thực hành hay một nhóm người học riêng.
- Quy tắc nào cho phép quy đổi hình thức hoặc công nhận tương đương.

Để tránh nhầm đơn vị, ví dụ trong bài dùng **phút giảng dạy thuần, không gồm nghỉ giữa buổi**. Không tự quy đổi sang tín chỉ.

Có thể theo dõi:

> Phần thiếu còn mở = nghĩa vụ chưa thực hiện từ buổi gốc − khối lượng thay thế đã thực hiện và được công nhận − phần được miễn hợp lệ.

Một buổi bù chỉ mới lên lịch không được tính vào “đã thực hiện”. Nếu nhiều buổi cùng bù một phần thiếu, tổng phân bổ không được vượt phần cần bù. Nếu một buổi bù gộp nhiều buổi gốc, phải chỉ rõ số phút và loại hoạt động phân bổ cho từng buổi gốc.

## 5. Luồng đổi phòng

### Bước 1: Xác định đúng buổi và lý do

Đơn vị quản lý phòng báo P301 không dùng được cho B07. Hồ sơ cần ghi buổi cụ thể, thời gian bị ảnh hưởng, mức độ khẩn cấp và nhu cầu phòng. Không cần công khai chi tiết cá nhân hoặc lý do sức khỏe của người đề nghị cho toàn bộ lớp.

### Bước 2: Tìm phòng đáp ứng cùng lúc các điều kiện

- Phòng còn hoạt động và được phép sử dụng trong khung giờ cần đặt.
- Không trùng đặt chỗ khác, kể cả thời gian chuẩn bị/dọn phòng nếu chính sách có.
- Sức chứa phù hợp với tập người phải được bố trí tham gia.
- Đúng loại phòng, thiết bị và tiêu chuẩn chuyên môn cần thiết.
- Đáp ứng nhu cầu tiếp cận của người học, giảng viên.
- Khoảng di chuyển tới buổi trước/sau phù hợp.
- Không đổi campus hoặc hình thức đào tạo ngoài phạm vi phê duyệt.

Phòng còn trống không đồng nghĩa là phòng phù hợp. Một phòng học 80 chỗ không thay thế được phòng máy 40 máy nếu buổi thực hành yêu cầu mỗi người một máy.

### Bước 3: Xử lý sức chứa trước khi áp dụng

Giả sử lớp có 40 đăng ký có hiệu lực, phòng mới chỉ có 35 chỗ. Không tự chọn 5 người để loại khỏi buổi, không hủy đăng ký của họ và không đổi trạng thái họ sang danh sách chờ.

Các phương án có thể trình duyệt gồm: tìm phòng khác, chia nhóm có giảng viên và tài nguyên tương ứng, hoặc đổi hình thức theo quy định chuyên môn. Khi chưa có phương án hợp lệ, việc đổi phòng chưa được xem là hoàn thành.

Sức chứa lớp học phần và sức chứa của từng phòng là hai giới hạn khác nhau. Nếu đổi phòng kéo theo thay đổi chỉ tiêu nhận đăng ký, đó là một quyết định riêng có thẩm quyền, không phải hệ quả tự động của việc chọn phòng.

### Bước 4: Áp dụng và thông báo

Giữ phòng mới, cập nhật lịch và giải phóng phòng cũ theo một kết quả nghiệp vụ nhất quán. Chỉ báo lịch mới là chính thức sau khi áp dụng thành công.

Nếu đổi phòng thất bại, không giải phóng phòng cũ trước rồi để lớp không có chỗ học. Với phòng cũ đã mất an toàn, trạng thái “không được sử dụng” vẫn phải được ghi rõ; giữ bản ghi đặt phòng cũ không có nghĩa là cho phép lớp quay lại đó.

## 6. Luồng hủy buổi và bố trí học bù

### 6.1. Dừng buổi trong tình huống khẩn cấp

Khi có sự cố an toàn, không ép nghiệp vụ phải tìm được buổi bù trước khi cho dừng buổi hiện tại. Có thể:

1. Ghi nhận quyết định dừng và phạm vi ảnh hưởng.
2. Cập nhật trạng thái buổi, hướng dẫn người học không đến hoặc rời địa điểm.
3. Ghi khối lượng thực tế nếu đã dạy một phần.
4. Mở nghĩa vụ còn thiếu và thời hạn xử lý theo chính sách.
5. Tiếp tục xin duyệt phương án bù.

Trường hợp hủy thông thường có thể yêu cầu phương án bù đi kèm ngay lúc trình. Hai cách xử lý này phải được phân biệt trong chính sách, không buộc mọi ca theo một luồng duy nhất.

### 6.2. Xác định phần cần thay thế

- Buổi chưa bắt đầu: xác định phần dự kiến còn phải tổ chức.
- Buổi đã dạy một phần: giữ dữ liệu đã thực hiện, chỉ mở phần thiếu còn lại.
- Buổi đã hoàn thành: không “hủy” để xóa lịch sử; nếu ghi nhận sai, dùng quy trình điều chỉnh có dấu vết.
- Buổi không còn cần tổ chức: phải có quyết định miễn hoặc điều chỉnh nghĩa vụ hợp lệ, không chỉ một lý do văn bản tự do.

Không ghi vắng toàn lớp cho phần buổi bị cơ sở hủy. Nếu buổi dạy một phần có điểm danh, phải phân biệt bằng chứng tham gia phần đã diễn ra với phần chưa được tổ chức.

### 6.3. Đề xuất buổi bù

Buổi bù cần:

- Liên kết tới lớp học phần và phần thiếu của buổi gốc.
- Nêu ngày giờ, phòng hoặc kênh học, người dạy và nhóm tham gia.
- Nêu loại hoạt động, khối lượng dự kiến và quy tắc công nhận.
- Nằm trong khung cho phép của kỳ học hoặc có ngoại lệ được duyệt.
- Không vô tình làm đảo trình tự nội dung cần học trước buổi sau.
- Được kiểm tra tài nguyên và lịch người học như một buổi chính thức.

Không mặc định giao bài tự học là hoàn thành buổi thực hành bị hủy. Một hoạt động khác hình thức chỉ được công nhận khi đáp ứng căn cứ chuyên môn của chương trình và chính sách tương ứng.

### 6.4. Kết thúc nghĩa vụ sau khi đã tổ chức

Sau buổi bù, đối chiếu kế hoạch với thực tế:

- Đã thực hiện bao nhiêu phút và loại hoạt động nào?
- Có phần tiếp tục thiếu không?
- Ai xác nhận đủ điều kiện công nhận?
- Điểm danh, tài liệu và lịch sử thay đổi đã liên kết đúng chưa?

Buổi bù bị hủy tiếp phải mở hoặc giữ phần thiếu tương ứng. Không được đánh dấu nghĩa vụ gốc hoàn tất chỉ vì đã từng có một lịch bù.

## 7. Kiểm tra trùng lịch và điều kiện học vụ

### 7.1. Xung đột có nhiều lớp

| Lớp kiểm tra | Câu hỏi cần trả lời |
|---|---|
| Giảng viên | Người dạy có buổi khác, nhiệm vụ không sẵn sàng hoặc thiếu thời gian di chuyển không? |
| Phòng và thiết bị | Tài nguyên có bị đặt trùng, bảo trì hoặc không đủ điều kiện không? |
| Người học | Đăng ký nào có hiệu lực tại buổi mới? Họ có học hoặc thi trùng không? |
| Chương trình | Thời điểm mới có phá vỡ trình tự hoạt động hoặc ràng buộc học vụ đang áp dụng không? |
| Lịch đào tạo | Có vượt kỳ, vướng ngày không tổ chức hoặc mốc chốt kết quả không? |

Với khoảng thời gian dạng **[bắt đầu, kết thúc)**, hai buổi có thời gian giao nhau khi:

> bắt đầu A < kết thúc B và bắt đầu B < kết thúc A.

Một buổi kết thúc 10:00 và buổi sau bắt đầu 10:00 không giao nhau theo công thức này, nhưng vẫn có thể không hợp lệ vì cần di chuyển hoặc chuẩn bị. Phải kiểm tra phần đệm bằng quy tắc riêng, không kéo dài thời lượng giảng dạy để giả làm thời gian di chuyển.

Xung đột với lịch thi phải được đưa đến đơn vị có thẩm quyền xử lý. Không tự dời kỳ thi, hủy lần thi hoặc đổi quyền dự thi từ màn hình xếp lịch học.

### 7.2. Tập người học cần xét không phải danh sách chụp một lần

Cần xét các lần đăng ký có hiệu lực đối với ngày học mới, bao gồm đăng ký được bổ sung hoặc hủy hợp lệ sau khi gửi đề nghị.

- Người học lại thuộc lớp hiện tại được xét theo đăng ký hiện tại.
- Người chỉ có tên trong danh sách chờ chưa được coi là đã có suất học.
- Đăng ký rút trước ngày buổi mới có thể không còn nghĩa vụ tham gia, tùy chính sách của cơ sở.
- Người có công nhận tín chỉ chỉ được loại khỏi nghĩa vụ nếu đã có quyết định áp dụng và trạng thái học vụ tương ứng; không suy từ một đơn xin đang chờ.

Phải kiểm tra lại tập đăng ký khi áp dụng thay đổi. Nếu chỉ kiểm tra lúc đề nghị, một sinh viên vừa được nhận vào lớp có thể bị bỏ sót.

### 7.3. Không dùng thay đổi lịch để xét lại mọi điều kiện đầu vào

Chương trình áp dụng cho khóa là căn cứ để hiểu điều kiện tiên quyết, học lại, công nhận tín chỉ và các ngoại lệ đã cấp. Tuy nhiên, đổi phòng không phải sự kiện tự động hủy một đăng ký đã được chấp thuận vì hệ thống vừa tính lại điều kiện tiên quyết.

Nếu đổi lịch phát hiện bất nhất học vụ, tạo vấn đề cần xử lý qua nghiệp vụ tương ứng. Không âm thầm sửa chương trình, xóa quyết định miễn điều kiện hoặc thay kết quả học tập.

Phúc khảo có thể dẫn đến một quyết định điểm mới theo quy trình riêng. Bộ phận xếp lịch không tự coi đơn phúc khảo đang chờ là đã thay kết quả tiên quyết, cũng không tạo hay xóa lần thi để giải quyết trùng lịch học.

## 8. Trạng thái và các điều kiện không được phá vỡ

### 8.1. Trạng thái yêu cầu thay đổi

Một mô hình tham khảo:

**Nháp → Đã gửi → Đang kiểm tra → Chờ duyệt → Đã duyệt → Đã áp dụng**

Các nhánh khác: **Yêu cầu bổ sung, Bị từ chối, Người đề nghị rút, Hết hiệu lực**.

Nếu duyệt rồi nhưng dữ liệu đã đổi, yêu cầu có thể chuyển sang **Cần kiểm tra lại**, thay vì báo thành công hoặc âm thầm giữ điều kiện kiểm tra cũ.

Quyết định dừng buổi khẩn cấp có thể được áp dụng ngay trong phạm vi được phép, còn phương án bù tiếp tục ở trạng thái chờ. Nên tách hai quyết định để không che lấp việc phần nghĩa vụ chưa được giải quyết.

Luồng sau mô tả **phương án bù sau khi đã xác định phần thiếu**, không buộc quyết định dừng khẩn cấp phải chờ đủ các bước này:

```mermaid
flowchart TD
    A["Chốt buổi gốc và phần thiếu"] --> B["Lập phương án bù theo chính sách"]
    B --> C["Kiểm tra tài nguyên và đăng ký"]
    C --> D{"Đủ điều kiện trình duyệt?"}
    D -->|Không| B
    D -->|Có| E["Phê duyệt theo thẩm quyền"]
    E --> F["Kiểm tra lại trước khi áp dụng"]
    F --> G{"Dữ liệu còn hợp lệ?"}
    G -->|Không| B
    G -->|Có| H["Áp dụng lịch và đặt chỗ nhất quán"]
    H --> I["Thông báo phiên bản lịch chính thức"]
    I --> J["Tổ chức và xác nhận thực tế"]
    J --> K{"Đã đủ nghĩa vụ?"}
    K -->|Chưa| B
    K -->|Đủ| L["Đóng nghĩa vụ và giữ lịch sử"]
```

Vòng quay lại sau kiểm tra thất bại không tạo buổi bù mới một cách vô điều kiện. Hồ sơ phải giữ lý do cần sửa, hủy hoặc giải phóng phương án cũ theo trạng thái thực tế, tránh nhân đôi phân bổ nghĩa vụ và đặt chỗ.

### 8.2. Trạng thái buổi học

Có thể dùng **Dự kiến, Đã công bố, Đã diễn ra, Dừng một phần, Đã hủy**. Các nghĩa vụ bù theo dõi riêng: **Chưa bố trí, Đã bố trí một phần/đủ, Đã thực hiện một phần/đủ, Đã miễn hợp lệ**.

Một buổi đã hủy có thể có nghĩa vụ đã được bù đủ. Khi đó buổi gốc vẫn là “Đã hủy”; không đổi nó thành “Đã diễn ra”.

### 8.3. Những bất biến cốt lõi

1. Một tài nguyên không được có hai đặt chỗ hiệu lực xung đột theo quy tắc áp dụng.
2. Không xác nhận phương án với phòng không đủ điều kiện cho tập người phải bố trí.
3. Một phần nghĩa vụ không được công nhận hai lần.
4. Hủy buổi không xóa lịch sử điểm danh, phê duyệt và thông báo đã phát sinh.
5. Lịch mới chỉ trở thành chính thức khi thay đổi đã áp dụng thành công.
6. Người không có thẩm quyền không được dùng “khẩn cấp” để miễn phần học tập phải thực hiện.
7. Học bù không tự tạo lần đăng ký, lần thi, khoản thu hoặc công nhận tín chỉ mới.
8. Mọi ngoại lệ phải có phạm vi, căn cứ chính sách và người chịu trách nhiệm.

## 9. Áp dụng thay đổi khi nhiều nghiệp vụ xảy ra đồng thời

### 9.1. Hai lớp tranh cùng một phòng

Lớp A và B cùng thấy P402 còn trống. Việc cả hai đề nghị đều vượt qua kiểm tra không đủ để xác nhận cả hai.

Tại thời điểm áp dụng, hệ thống phải xác nhận độc quyền tài nguyên cho đúng khoảng thời gian. Một yêu cầu được áp dụng; yêu cầu còn lại nhận kết quả phòng đã hết và quay lại chọn phương án. Không dùng thứ tự email duyệt làm bằng chứng phòng vẫn còn.

Yêu cầu chờ duyệt có thể giữ chỗ tạm nếu cơ sở cho phép. Khi đó phải có thời hạn hết giữ, quyền gia hạn và cách giải phóng. Nếu không có cơ chế giữ chỗ, giao diện cần nói rõ phòng mới chỉ là phương án, chưa được bảo đảm.

### 9.2. Suất cuối và danh sách chờ khi lịch đang đổi

Còn một suất trong lớp, trong lúc lịch học bù được sửa:

- Nếu một người đã được nhận suất trước khi đổi lịch có hiệu lực, lần đăng ký đó phải nằm trong kiểm tra ảnh hưởng.
- Nếu lịch mới có hiệu lực trước, yêu cầu nhận suất phải được kiểm tra theo lịch mới.
- Nếu phải giảm chỉ tiêu theo một quyết định riêng, việc xét suất phải dùng giới hạn mới sau khi quyết định có hiệu lực.
- Khi đôn người từ danh sách chờ, phải kiểm tra lịch hiện hành và điều kiện của chương trình áp dụng cho người đó, không chỉ dùng kết quả từ lúc họ vào hàng chờ.

Không bảo đảm công bằng bằng cách tự đẩy người đã nhận suất về danh sách chờ. Cách ưu tiên, thời hạn xác nhận và bảo lưu thứ tự phải thuộc chính sách của cơ sở.

### 9.3. Phạm vi nhất quán tối thiểu

Một lần áp dụng phải tạo được kết quả đồng bộ giữa:

- Phiên bản buổi/lịch bị sửa.
- Đặt chỗ phòng, thiết bị và giảng viên.
- Liên kết thay thế cùng phần nghĩa vụ được phân bổ.
- Kết quả kiểm tra tập đăng ký và các giới hạn liên quan.
- Dấu vết quyết định và sự kiện thông báo.

Cần phát hiện lịch, đăng ký hoặc tài nguyên đã đổi sau lần kiểm tra. Nếu có thay đổi ảnh hưởng tính hợp lệ, kiểm tra lại trước khi chốt. Việc gửi lại cùng một yêu cầu do lỗi mạng không được tạo hai buổi bù, hai đặt chỗ hoặc hai lần trừ nghĩa vụ.

Đây là yêu cầu nhất quán nghiệp vụ; không bắt buộc các cơ sở dùng cùng một thiết kế kỹ thuật.

## 10. Thông báo đúng người, đúng phiên bản

Thông báo thay đổi lịch nên thể hiện:

- Lớp học phần và những buổi cụ thể bị ảnh hưởng.
- Thời gian, phòng hoặc hình thức cũ và mới.
- Trạng thái: buổi bị hủy, chỉ đổi phòng, hay đã có lịch bù.
- Thời điểm lịch mới có hiệu lực và phiên bản cập nhật.
- Điều người nhận cần làm, đầu mối hỗ trợ và thời hạn phản hồi nếu có.

Đối tượng nhận có thể gồm người học thuộc các đăng ký bị ảnh hưởng, giảng viên, trợ giảng, đơn vị quản lý phòng và cán bộ vận hành cần biết. Không công khai danh sách lý do cá nhân, số điện thoại hoặc toàn bộ lịch riêng của người học để giải thích xung đột.

Phân biệt:

- **Đã tạo thông báo:** mới có bản ghi cần gửi.
- **Đã gửi/đã giao:** kênh thông báo đã xử lý ở mức tương ứng.
- **Đã đọc/đã xác nhận:** chỉ biết nếu có cơ chế ghi nhận đáng tin cậy.

Sau khi lịch đã áp dụng, lỗi gửi thông báo không tự đảo lịch về phiên bản cũ. Cần gửi lại, chuyển kênh hoặc đưa vào danh sách cần cán bộ xử lý. Với thay đổi sát giờ, quy tắc của cơ sở phải xác định cách bảo vệ người chưa nhận được tin và cách xử lý điểm danh.

Nếu tiếp tục đổi sang phiên bản mới hơn, thông báo cũ không được làm người học tưởng đó là lịch hiện hành. Mỗi thông báo nên dẫn tới nguồn lịch chính thức và nêu rõ bản cập nhật thay thế.

## 11. Sản phẩm mẫu: hồ sơ hoàn chỉnh cho một buổi thực hành bị dừng

### 11.1. Dữ kiện

Tại Trường An Học, lớp **CSDL-02**, học phần **HP-CSDL**, kỳ **HK1-2027** có:

- 40 lần đăng ký có hiệu lực, gồm người học khóa K27 và 4 người học lại từ K26.
- Mỗi người được xét học vụ theo chương trình áp dụng của mình: CT-CNTT-K27-v2 hoặc CT-CNTT-K26-v1.
- Buổi **B07**, ngày 12/10/2027, 08:00–10:00 tại phòng máy P301.
- Nghĩa vụ của B07 là 120 phút thực hành thuần cho cả lớp.
- Sự cố khiến buổi chỉ thực hiện được 45 phút và phải dừng. Phần đã thực hiện được xác nhận hợp lệ.
- Chính sách áp dụng là CS-LICH-A-v3; không có quyết định miễn hay chuyển thực hành sang tự học.

Phần thiếu của B07 là **120 − 45 = 75 phút thực hành**. Bản ghi B07 giữ 45 phút thực tế và trạng thái dừng một phần.

### 11.2. So sánh phương án

| Phương án | Dữ kiện bổ sung | Kết luận |
|---|---|---|
| PA1: 19/10, 14:00–15:15 tại P402 | Có 35 máy/chỗ, trong khi phải bố trí 40 người | Không đạt điều kiện sức chứa |
| PA2: 19/10, 14:00–15:15 tại P403 | Có 40 máy, nhưng 6 người có buổi học khác 14:30–16:00 | Có xung đột 45 phút; chưa thể áp dụng cho cả lớp |
| PA3: 20/10, 15:00–16:15 tại campus B | Có 40 máy; 4 người kết thúc buổi trước tại campus A lúc 14:45 | Chỉ có 15 phút chuyển campus, thiếu so với yêu cầu 30 phút |
| PA4: 21/10, 13:00–14:15 tại P403, campus A | Đủ 40 máy, giảng viên và tập đăng ký đều không xung đột, trong khung kỳ học | Có thể trình duyệt nếu các điều kiện khác đều đạt |

Các kết luận trên chỉ là kết quả kiểm tra tại thời điểm đề xuất. PA4 vẫn phải được kiểm tra lại khi áp dụng.

Nếu P403 đã bị lớp khác đặt trong lúc chờ duyệt, phải chọn lại phương án hoặc xử lý xung đột theo thẩm quyền. Không công bố PA4 là lịch chính thức chỉ vì người duyệt đã bấm chấp thuận.

### 11.3. Sau khi áp dụng và tổ chức

Giả sử PA4 được áp dụng thành công thành buổi **B07-BU1**:

- B07-BU1 liên kết với 75 phút còn thiếu của B07.
- Tất cả đăng ký cần tham gia được xác định lại tại thời điểm áp dụng.
- Sau khi B07-BU1 thực hiện đủ 75 phút thực hành và được xác nhận, tổng được công nhận là **45 + 75 = 120 phút**.
- B07 không bị sửa thành “đã dạy 120 phút ngày 12/10”. Nghĩa vụ của B07 được đóng, còn lịch sử hai lần tổ chức vẫn tách biệt.
- Nếu B07-BU1 chỉ thực hiện được 60 phút, phần thiếu còn lại là **15 phút**; không lấy 75 phút kế hoạch để kết luận hoàn thành.

Không tạo đăng ký mới cho 40 người, không tạo lần thi mới cho 4 người học lại và không mặc định thu thêm học phí vì có buổi bù. Tác động tài chính, nếu có, phải đi qua quy định và quyết định riêng.

### 11.4. Sản phẩm đầu ra và tiêu chí chấp nhận

Để hoàn chỉnh hồ sơ minh họa, đặt mã yêu cầu **YC-B07-01**, phiên bản lịch trước/sau áp dụng là **v6/v7**. Giả định người có thẩm quyền theo CS-LICH-A-v3 đã duyệt PA4, các kiểm tra lại đều đạt và không phát sinh thêm đăng ký trước khi áp dụng. Đây là dữ kiện bổ sung của ca giả định, không phải mẫu quyền phê duyệt dùng chung cho mọi trường.

| Thành phần hồ sơ YC-B07-01 | Giá trị đầu ra cần lưu |
|---|---|
| Phạm vi | Chỉ B07 của CSDL-02, HP-CSDL, HK1-2027; không sửa mẫu lịch hoặc các buổi khác |
| Căn cứ | Trường An Học, campus A, CS-LICH-A-v3; nhóm K27 theo CT-CNTT-K27-v2, nhóm học lại K26 theo CT-CNTT-K26-v1 |
| Buổi gốc | B07 ngày 12/10/2027, 08:00–10:00, P301; dừng một phần, giữ 45 phút thực hành đã được công nhận và bằng chứng điểm danh phần này |
| Nghĩa vụ mở | 75 phút thực hành cho tập 40 đăng ký có hiệu lực; không quy đổi sang tín chỉ, không có phần miễn |
| Phương án được duyệt | PA4 tạo B07-BU1 ngày 21/10/2027, 13:00–14:15 tại P403, campus A; phân bổ đúng 75 phút cho B07 |
| Bằng chứng kiểm tra lại | Tập 40 đăng ký, giảng viên và P403 đủ điều kiện tại lúc áp dụng; không trùng học/thi, không vi phạm di chuyển hoặc khung kỳ; lưu thời điểm và phiên bản dữ liệu được kiểm tra |
| Áp dụng | Chuyển lịch v6 sang v7; xác nhận đặt P403 và giảng viên cho B07-BU1; xử lý đặt chỗ buổi gốc theo trạng thái dừng, không xóa dấu vết sử dụng P301 |
| Quyết định | Lưu người duyệt thực tế, vai trò có thẩm quyền, thời điểm, kết quả và căn cứ CS-LICH-A-v3 trong hồ sơ; không chỉ lưu chữ “đã duyệt” |
| Thông báo | Gửi lịch v7 tới 40 đăng ký bị ảnh hưởng, giảng viên và đơn vị vận hành liên quan; nêu B07 đã dừng, B07-BU1 là lịch bù, ngày giờ/phòng mới và đầu mối hỗ trợ; theo dõi trạng thái giao riêng từng người nhận |
| Sau tổ chức | B07-BU1 thực hiện và được công nhận đủ 75 phút: nghĩa vụ còn mở bằng 0; tổng công nhận B07 là 120 phút qua hai lần tổ chức, B07 vẫn dừng một phần |

Các tiêu chí nghiệm thu sau làm rõ kết quả nghiệp vụ, không áp đặt công nghệ triển khai:

| Mã | Given — Dữ kiện | When — Sự kiện | Then — Kết quả chấp nhận |
|---|---|---|---|
| AC1 | B07 chỉ hoàn thành 45/120 phút, không có miễn | Ghi nhận dừng buổi | Giữ 45 phút thực tế, mở thiếu 75 phút; không đánh vắng toàn lớp cho phần chưa tổ chức |
| AC2 | PA4 đã duyệt, dữ liệu kiểm tra lại còn hợp lệ | Áp dụng YC-B07-01 | Chỉ tạo một B07-BU1 và một phân bổ 75 phút, đặt chỗ phù hợp, lịch v7 trở thành chính thức |
| AC3 | Yêu cầu YC-B07-01 đã áp dụng | Nhận lại cùng yêu cầu do lỗi mạng | Trả kết quả đã áp dụng; không tạo thêm buổi, đặt chỗ hay phân bổ thứ hai |
| AC4 | P403 bị lớp khác đặt trước khi áp dụng | Kiểm tra lại PA4 | Không áp dụng PA4 và không phát thông báo v7 là chính thức; chuyển cần kiểm tra lại, giữ nghĩa vụ mở để chọn phương án khác |
| AC5 | Lịch v7 đã áp dụng, 3 thông báo gửi lỗi | Xử lý kết quả giao tin | Giữ lịch v7; ghi nhận 3 trường hợp cần gửi lại/chuyển kênh và bảo vệ người chưa nhận tin theo chính sách |
| AC6 | B07-BU1 đã lên lịch 75 phút nhưng mới được công nhận 60 phút | Đối soát kết quả tổ chức | Giữ thiếu 15 phút; chỉ đóng khi phần còn lại được thực hiện hoặc miễn có căn cứ |
| AC7 | B07-BU1 được công nhận đủ 75 phút | Đóng nghĩa vụ | Phần thiếu bằng 0; giữ hai bản ghi tổ chức, không tạo lần đăng ký/lần thi hoặc quyết định công nhận tín chỉ mới |

### 11.5. Vì sao thiết kế như vậy?

1. **Tách ba mốc duyệt, áp dụng và thực hiện:** người duyệt có thể chấp thuận phương án nhưng không bảo đảm phòng vẫn trống; buổi đã được đặt cũng chưa chứng minh đã dạy. Tách mốc giúp AC4 và AC6 có kết quả rõ ràng thay vì một trạng thái “hoàn tất” mơ hồ.
2. **Phân bổ theo nghĩa vụ gốc và loại hoạt động:** 75 phút thực hành được nối tới B07, không cộng theo số buổi. Nhờ vậy chia nhỏ hoặc bù tiếp vẫn không làm mất phần thiếu hay tính trùng, và không thể lấy tự học để thay thực hành khi chưa được duyệt.
3. **Kiểm tra tập đăng ký theo chương trình áp dụng:** 40 người không phải một nhóm học vụ đồng nhất. Giữ liên kết K26/K27 cùng phiên bản chính sách bảo vệ quyết định đã có, nhưng vẫn phát hiện xung đột nếu một đăng ký mới có hiệu lực trước khi chốt lịch.
4. **Tách lịch chính thức khỏi trạng thái giao thông báo:** sự cố giao tin cần được khắc phục cho đúng người, không tự tạo một lịch thứ ba bằng cách khôi phục phòng cũ. Thông báo không chứa điểm, lý do sức khỏe hay lịch cá nhân không cần thiết.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Xóa buổi bị hủy khỏi lịch sử | Không truy được lý do, điểm danh và nghĩa vụ còn thiếu | Giữ mã buổi, chuyển trạng thái, lưu quyết định hủy và liên kết phần thiếu; chỉ giải phóng tài nguyên theo quy tắc |
| Đổi mẫu lịch khi chỉ muốn đổi một buổi | Các tuần khác bị thay ngoài ý định do nhầm chuỗi với lần tổ chức | Chọn B07 hoặc danh sách buổi xác định; xem trước các buổi bị ảnh hưởng và loại buổi đã diễn ra khỏi thay đổi tương lai |
| Coi buổi bù đã lên lịch là đã hoàn thành | Báo cáo đủ thời lượng dù chưa dạy vì dùng kế hoạch thay thực tế | Tách khối lượng dự kiến và khối lượng đã công nhận; 75 phút mới đặt lịch vẫn để thiếu 75 phút |
| Dùng sức chứa lớp thay cho sức chứa phòng | Có suất đăng ký nhưng không có chỗ học thực tế | Đối chiếu tập đăng ký hiện hành với chỗ/thiết bị sử dụng được; 40 người không thể chốt phòng 35 máy nếu chưa có phương án chia nhóm hợp lệ |
| Chỉ kiểm tra giảng viên và phòng | Người học bị trùng học/thi hoặc thiếu thời gian di chuyển | Kiểm tra lịch của đăng ký bị ảnh hưởng, lịch thi và đệm di chuyển theo campus; không tự hủy lần thi để dọn xung đột |
| Chỉ kiểm tra lúc gửi yêu cầu | Chốt lịch bằng dữ liệu tài nguyên và đăng ký đã cũ | Kiểm tra lại tại lúc áp dụng; dữ liệu thay đổi gây mất hợp lệ thì chuyển cần kiểm tra lại thay vì bỏ qua đăng ký mới |
| Gộp học bù với thi lại | Làm sai số lần thi, quyền dự thi hoặc kết quả học vụ | Buổi B07-BU1 chỉ bù nghĩa vụ học; quản lý lần thi và quyết định điểm bằng nghiệp vụ đánh giá riêng |
| Hủy buổi rồi tự hoàn/thu học phí | Quyết định tài chính vượt quá phạm vi xếp lịch | Ghi nhận tác động cần xem xét, chuyển hồ sơ tài chính theo quy định và thẩm quyền; không sinh khoản thu/hoàn chỉ từ trạng thái hủy |
| Áp một quy chế cho mọi khóa | Sai điều kiện và quyền lợi khi lớp có nhiều chương trình áp dụng | Gắn từng đăng ký với chương trình theo khóa, cơ sở và chính sách có hiệu lực; chỉ dùng quyết định phúc khảo/công nhận tín chỉ đã được áp dụng |
| Coi thông báo đã tạo là mọi người đã biết | Điểm danh, đi lại và hỗ trợ người học bị xử lý sai | Tách đã tạo, đã gửi/giao, đã xác nhận; gửi lại ca lỗi và xử lý thay đổi sát giờ theo chính sách bảo vệ người học |

## Bài thực hành

Các bài độc lập, dữ kiện không cộng dồn và đều là tình huống giả định. Dùng phút giảng dạy thuần; không có quy đổi loại hoạt động hoặc miễn nghĩa vụ nếu đề không nêu.

1. **Phân loại và mở nghĩa vụ:** Lớp L01 có ba yêu cầu: B10 chỉ chuyển P101 sang P102, giữ giờ và loại phòng phù hợp; B11 dự kiến 90 phút lý thuyết bị hủy trước khi diễn ra; B12 dự kiến 120 phút thực hành phải dừng sau 45 phút được công nhận. Hãy lập bảng ba dòng gồm loại thay đổi, phút thiếu mới và dữ liệu buổi gốc phải giữ. Không tự tạo lần đăng ký hay lần thi.
2. **Đối soát bù một phần:** Buổi B20 thiếu 75 phút thực hành. Hai buổi bù được phân bổ 45 và 30 phút; buổi thứ nhất thực hiện đủ 45 phút, buổi thứ hai chỉ thực hiện 20 phút, cả hai phần thực tế đã được công nhận. Không có phần miễn. Tính phần thiếu còn mở; nêu trạng thái nghĩa vụ và hai bằng chứng cần có trước khi đóng.
3. **Kiểm tra biên thời gian:** Lớp L03 cần bù 90 phút tại phòng đủ 30 máy cho 30 đăng ký. Phương án A là 11/11/2027, 13:00–14:30, campus A; 3 người có lớp khác 14:15–15:00 cùng campus. Phương án B là 12/11/2027, 13:00–14:30, campus B; 2 người vừa kết thúc buổi tại campus A lúc 12:45. Giảng viên và phòng đều trống, không có xung đột nào khác; chính sách yêu cầu chuyển campus tối thiểu 30 phút. Hãy tính giao thời gian hoặc khoảng di chuyển của từng phương án và kết luận phương án nào có thể chốt, kèm một hướng sửa hợp lệ cho mỗi phương án không đạt.
4. **Tổng hợp tranh suất cuối khi đang đổi lịch:** Lớp L04 có 39 đăng ký, chỉ tiêu 40, phòng bù P404 đủ 40 máy. Hai người A và B đều đạt điều kiện học vụ theo chương trình của mình; A gửi trước B. Chính sách giả định xét theo thứ tự yêu cầu đủ điều kiện, chỉ chốt suất khi không trùng lịch hiện hành; người chưa có suất được vào danh sách chờ và phải kiểm tra lại khi được đôn. Lịch hiện hành v3 không xung đột với A/B; phương án bù v4 lúc 14:00–15:00 lại trùng với lớp khác của A lúc 14:30–16:00, B thì rảnh. Với 39 đăng ký hiện có, v4 đã đạt mọi điều kiện về lịch, giảng viên, phòng, thẩm quyền và chính sách. Hãy lập bảng kết quả cho hai thứ tự độc lập: (a) áp dụng v4 trước rồi xét A/B; (b) chốt suất A theo v3 trước rồi định áp dụng v4. Nêu ai có suất, điều kiện để áp dụng lịch mới, xử lý người còn lại và thông báo nào được phép phát; không tự đẩy người đã nhận suất hợp lệ về hàng chờ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **B10:** đổi phòng, không tạo thiếu mới; giữ lịch sử P101/P102, buổi cụ thể và quyết định áp dụng. **B11:** hủy buổi, mở thiếu 90 phút lý thuyết; giữ kế hoạch 90 phút, lý do và quyết định hủy. **B12:** dừng một phần, thiếu 120 − 45 = 75 phút thực hành; giữ 45 phút được công nhận và điểm danh phần đã tổ chức. Mỗi lần tổ chức có lịch sử riêng, nên không xóa buổi gốc hoặc sinh đăng ký/lần thi mới.
2. Phần đã bù được công nhận là 45 + 20 = 65 phút, còn mở 75 − 65 = **10 phút thực hành**. Nghĩa vụ mới thực hiện một phần, chưa đóng dù đã phân bổ đủ kế hoạch. Trước khi đóng phải có bằng chứng thực hiện/công nhận thêm 10 phút đúng loại hoạt động, hoặc một quyết định miễn hợp lệ cho phần này; đồng thời có bảng đối soát phân bổ để không tính lại 65 phút đã công nhận. Kế hoạch 30 phút của buổi thứ hai không thay thế 20 phút thực tế.
3. **A:** giao nhau từ 14:15 đến 14:30, tức **15 phút**, nên chưa đạt cho 3 người; có thể tìm khung khác không trùng, chẳng hạn 12:30–14:00 nếu kiểm tra lại tài nguyên và toàn bộ lịch đều đạt. **B:** chỉ có **15 phút** di chuyển, thiếu **15 phút** so với mức 30; có thể xét bắt đầu từ 13:15, kết thúc 14:45, rồi kiểm tra lại mọi điều kiện. Cả hai phương án ban đầu đều chưa thể chốt; sửa giờ chỉ là phương án mới, không mặc định được duyệt.
4. **Thứ tự (a):** khi áp dụng v4, kiểm tra 39 đăng ký hiện có; giả định các điều kiện khác đều đạt, v4 trở thành lịch hiện hành. A không qua điều kiện trùng lịch, không được chốt suất; B đủ điều kiện được nhận suất thứ 40. A ở danh sách chờ theo chính sách và phải kiểm tra lại khi có cơ hội, không được nhận bằng kết quả xét v3 cũ. **Thứ tự (b):** A đã nhận suất thứ 40 hợp lệ theo v3; B vào danh sách chờ. Khi định áp dụng v4, tập đăng ký đã có A nên phát hiện giao 30 phút từ 14:30–15:00; không áp dụng v4, phải chọn phương án khác hoặc xử lý ngoại lệ theo thẩm quyền, không đẩy A khỏi lớp. Chỉ thông báo v4 là chính thức trong (a); ở (b) vẫn báo v3 là lịch hiện hành và phương án bù đang cần điều chỉnh. Mỗi nhánh chỉ có một suất cuối, kiểm tra lại lúc chốt ngăn cả hai cùng nhận suất.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng dữ kiện và chính sách giả định của **Sản phẩm mẫu ở mục 11**, không lấy dữ kiện từ bốn bài thực hành. Xét từng ca độc lập, không cộng dồn:

1. Sau khi hủy một buổi chưa diễn ra, cán bộ chỉ nhập lý do “giảng viên bận”, giải phóng phòng và đóng hồ sơ. Nghĩa vụ dạy học đã được xử lý đủ chưa?
2. Một yêu cầu đổi P301 sang P403 chỉ ghi “áp dụng cho lớp CSDL-02”. Cần bổ sung gì trước khi thực hiện?
3. PA4 được duyệt lúc 09:00. Lúc 09:02 một đăng ký mới có hiệu lực; người này trùng lịch với PA4. Lúc 09:05 hệ thống định áp dụng lịch mới. Có thể dùng kết quả kiểm tra lúc 09:00 không?
4. Buổi bù cho 75 phút thiếu bị chia thành hai buổi dự kiến 45 và 30 phút. Buổi đầu đã thực hiện đủ, buổi sau chưa diễn ra. Phần thiếu còn mở là bao nhiêu?
5. Lịch đổi phòng đã áp dụng thành công nhưng thông báo cho 3 người không gửi được. Nên tự khôi phục phòng cũ hay xử lý thế nào?
6. Một người đang chờ phúc khảo đề nghị hệ thống coi họ đã đạt tiên quyết và tự đôn khỏi danh sách chờ. Bộ phận lịch học có được làm như vậy không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chưa. Nếu vẫn có nghĩa vụ, phải mở phần thiếu và phương án xử lý. Lý do hủy không phải quyết định miễn.
2. Cần phạm vi buổi cụ thể, thời điểm hiệu lực, phiên bản lịch dự kiến thay, điều kiện phòng, tập bị ảnh hưởng và căn cứ phê duyệt. Không tự sửa toàn bộ chuỗi.
3. Không. Phải kiểm tra lại theo tập đăng ký hiện hành. Không âm thầm loại đăng ký mới; cần phương án giải quyết hợp lệ.
4. Còn 30 phút. Buổi dự kiến chưa thực hiện không được trừ khỏi nghĩa vụ.
5. Giữ lịch hiện hành nếu không có quyết định thay đổi khác; gửi lại/chuyển kênh và xử lý người chưa nhận tin theo chính sách. Không tự đảo đặt chỗ có thể đã được cấp cho lớp khác.
6. Không. Phúc khảo, điều kiện tiên quyết và nhận suất là các quyết định riêng. Chỉ dùng kết quả đã có hiệu lực theo chương trình và chính sách áp dụng.

</details>

## Checklist nghiệm thu

- [ ] Yêu cầu chỉ rõ mã lớp học phần, kỳ học và từng buổi bị đổi; không vô tình sửa cả chuỗi hoặc buổi đã diễn ra.
- [ ] Hồ sơ gắn cơ sở/campus, chương trình theo khóa và phiên bản chính sách hiệu lực, có người duyệt đúng thẩm quyền.
- [ ] Phần thiếu tính theo khối lượng và loại hoạt động; không dùng số buổi dự kiến hoặc tự quy đổi tín chỉ để kết luận đủ.
- [ ] Phòng mới đủ chỗ, thiết bị và khả năng tiếp cận cho tập đăng ký cần tham gia, không chỉ đạt chỉ tiêu lớp trên giấy.
- [ ] Kiểm tra cả giảng viên, người học, lịch thi, thời gian chuẩn bị và đệm di chuyển; có kết quả rõ cho khoảng chạm biên.
- [ ] Tại lúc áp dụng đã kiểm tra lại tài nguyên, lịch và đăng ký hiện hành; ca tranh phòng/suất cuối chỉ có một kết quả hợp lệ.
- [ ] Danh sách chờ không bị tính là đã có suất; học lại, phúc khảo và công nhận tín chỉ chỉ tác động theo quyết định đã có hiệu lực.
- [ ] Lịch, đặt chỗ và phân bổ nghĩa vụ nhất quán; gửi lặp cùng yêu cầu không tạo thêm buổi hoặc phân bổ trùng.
- [ ] Buổi gốc giữ trạng thái thực tế, điểm danh và lịch sử quyết định; không hủy lần thi hay phát sinh thu/hoàn tiền ngoài thẩm quyền.
- [ ] Thông báo dẫn tới lịch chính thức đúng phiên bản, đúng người nhận; ca gửi lỗi có hướng xử lý, không lộ lịch cá nhân hoặc lý do nhạy cảm.
- [ ] Ca dừng khẩn cấp được xử lý an toàn ngay, nhưng phần thiếu vẫn mở cho tới khi có bằng chứng hoàn thành/miễn hợp lệ.
- [ ] Đóng nghĩa vụ dựa trên tổng thực tế đã công nhận và phần miễn có căn cứ; ca bù thiếu tiếp vẫn hiện số phút còn mở.

## Kết luận

Học bù, đổi phòng và hủy buổi là nghiệp vụ quản lý **ngoại lệ của từng lần tổ chức**, không chỉ là sửa lịch hiển thị. Một phương án đầy đủ cần bảo toàn nghĩa vụ học tập, kiểm tra tài nguyên và đăng ký hiện hành, gắn quyết định với đúng cơ sở cùng phiên bản chính sách, giữ được lịch sử và đưa lịch mới đến đúng người.

Điểm kết thúc không phải “đã bấm duyệt”, mà là: lịch được áp dụng nhất quán, người bị ảnh hưởng được xử lý phù hợp và phần học tập còn thiếu được theo dõi đến khi thực hiện hoặc được miễn hợp lệ.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học.** Tra cứu phần lập kế hoạch, tổ chức giảng dạy và quy định đào tạo của cơ sở để xác định căn cứ khi đổi lịch; kiểm tra văn bản còn hiệu lực và quy định nội bộ cho đúng đối tượng, không lấy CS-LICH-A-v3 giả định làm quy chế thật. Nguồn chính thức: [Cổng Bộ Giáo dục và Đào tạo](https://moet.gov.vn/), tìm theo số văn bản.
2. **IETF — RFC 5545, Internet Calendaring and Scheduling Core Object Specification (iCalendar), mục VEVENT, UID, RECURRENCE-ID và STATUS.** Dùng để đối chiếu định danh buổi, lần xuất hiện ngoại lệ và trạng thái hủy khi trao đổi lịch học; chuẩn trao đổi lịch không tự quyết định học vụ hoặc miễn nghĩa vụ. Nguồn chính thức: [RFC 5545](https://www.rfc-editor.org/rfc/rfc5545).
3. **1EdTech — OneRoster, đặc tả lớp học, academic sessions và enrollments.** Đối chiếu cách liên kết lớp, kỳ và đăng ký khi xác định người học bị ảnh hưởng bởi đổi phòng/học bù; quy tắc tranh suất, trùng lịch và công nhận phần bù vẫn phải do cơ sở quy định. Nguồn chính thức: [1EdTech](https://www.1edtech.org/), tìm chuẩn OneRoster.

