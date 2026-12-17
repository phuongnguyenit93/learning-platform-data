# Nhập điểm thành phần cho đúng danh sách lớp

> **Trọng tâm bài học:** xác định đúng người, lần đăng ký, lớp học phần và thành phần đánh giá trước khi ghi điểm. **Nguyên tắc cốt lõi:** mọi lần lưu và nộp phải kiểm tra lại danh sách theo hiệu lực, quyền thao tác và phiên bản chính sách của đúng cơ sở đào tạo; điểm hợp lệ về giá trị vẫn sai nếu gắn nhầm lần học.

## Mục tiêu học tập

- Xác định đúng khóa nghiệp vụ của một bản ghi điểm thành phần.
- Phân biệt danh sách lớp học phần với lớp hành chính, danh sách chờ và danh sách dự thi.
- Phân tích nhập tay, nhập từ tệp và nhập đồng thời mà không ghi nhầm người hoặc ghi đè âm thầm.
- Mô tả cách xử lý học lại, chuyển lớp, vắng đánh giá, thay đổi điểm và phúc khảo.
- Viết quy tắc kiểm tra và tình huống nghiệm thu có đủ dữ kiện để đối chiếu.

## 1. Phạm vi

Trong quản lý đào tạo, một điểm số chỉ có ý nghĩa khi xác định được **ai được đánh giá, trong lần đăng ký học nào, tại lớp học phần nào, bằng thành phần đánh giá nào và theo quy định nào**. Điểm 8,0 nhập đúng cho sinh viên nhưng nhầm lớp học lại vẫn là dữ liệu sai.

Bài này tập trung vào nghiệp vụ nhập điểm thành phần: lấy danh sách hợp lệ, xác định cấu trúc đánh giá, ghi nhận điểm và trạng thái, kiểm tra trước khi nộp, xử lý thay đổi danh sách và lưu dấu vết. Việc tính điểm tổng kết, quy đổi điểm chữ, xét đạt học phần và tính điểm trung bình là các bước sử dụng dữ liệu đầu vào này, không phải lý do để bỏ qua kiểm tra nguồn điểm.

**Mọi mã cơ sở đào tạo, chương trình, thời hạn và quy tắc định lượng dưới đây đều là dữ liệu học tập giả định.** Khi áp dụng thực tế phải dùng quy chế, đề cương học phần và quyết định có thẩm quyền của đúng cơ sở đào tạo, đúng đối tượng và phiên bản hiệu lực; không xem ví dụ là quy định chung của ngành giáo dục.

## 2. Bối cảnh xuyên suốt

Cơ sở đào tạo giả định **CSĐT-MH** tổ chức học phần CSDL201, “Cơ sở dữ liệu”, trong kỳ học **2026-2027-HK1**.

| Đối tượng | Mã ví dụ | Ý nghĩa |
|---|---|---|
| Chương trình đào tạo | CNTT-K25-v1 | Chương trình áp dụng cho khóa K25, không tự áp dụng cho mọi khóa |
| Học phần | CSDL201 | Đơn vị kiến thức trong chương trình |
| Lớp học phần | CSDL201-261-A và CSDL201-261-B | Hai đợt tổ chức giảng dạy của cùng học phần trong cùng kỳ |
| Lớp hành chính | CNTT-K25-01 | Nhóm quản lý sinh viên, không phải danh sách để nhập điểm CSDL201-261-A |
| Lần đăng ký | DK-501 | Việc một sinh viên đăng ký một lớp học phần cụ thể |
| Đợt đánh giá | GK-A-01 | Đợt đánh giá giữa kỳ của lớp A |
| Lần thi | THI-900 | Một lần tham dự thi của một người, chỉ phát sinh khi nghiệp vụ thi yêu cầu |

Gói chính sách học vụ **MH-HV-2026.1** có hiệu lực cho kỳ học nêu trên; đề cương đánh giá của CSDL201 là **CSDL201-DG-v3**. Trong tình huống này, đề cương áp dụng cho CNTT-K25-v1 và CNTT-K24-v2 đã được phê duyệt như nhau, nên sinh viên học lại từ K24 có thể học cùng lớp A. Nếu không có quyết định cho phép tương đương này, không được tự suy ra hai khóa dùng chung cấu trúc đánh giá.

Cấu trúc đánh giá giả định:

| Mã thành phần | Tên | Trọng số | Thang và độ chính xác đầu vào |
|---|---|---:|---|
| CC | Chuyên cần | 10% | Từ 0 đến 10, tối đa 2 chữ số thập phân |
| BT | Bài tập | 20% | Từ 0 đến 10, tối đa 2 chữ số thập phân |
| GK | Giữa kỳ | 20% | Từ 0 đến 10, tối đa 2 chữ số thập phân |
| CK | Cuối kỳ | 50% | Từ 0 đến 10, tối đa 2 chữ số thập phân |

Tổng trọng số là 100%. Trọng số là cấu hình đã được phê duyệt, không phải cột để giảng viên tùy sửa trong bảng nhập điểm. Trong bài này, giảng viên được giao nhập GK; CK thuộc luồng bàn giao kết quả thi riêng.

Quy tắc tình huống còn quy định:

- GK-A-01 diễn ra ngày 20/10/2026. Danh sách đánh giá xét theo hiệu lực đăng ký tại ngày này, được chốt theo dữ liệu đã biết ở thời điểm lập danh sách.
- Điểm GK được nhập từ 21/10 đến hết 25/10/2026 theo giờ của CSĐT-MH. Ngoài hạn, chỉ hồ sơ gia hạn được phê duyệt mới mở quyền nhập cho đúng phạm vi.
- Thiếu điểm, vắng không phép và hoãn được duyệt là ba tình trạng khác nhau. Không tự thay cả ba bằng số 0.
- Tệp nhập được kiểm tra toàn bộ trước. Khi người nhập xác nhận, cả lô hợp lệ được ghi nhận một lần; có dòng lỗi hoặc xung đột thì chưa ghi bất kỳ điểm nào của lô đó.
- Nộp bảng điểm sẽ đóng quyền sửa thông thường. Muốn sửa phải được trả lại hoặc mở hồ sơ điều chỉnh theo thẩm quyền.
- Giảng viên không tự thêm sinh viên vào lớp bằng thao tác nhập điểm.

## 3. Phân biệt các đối tượng trước khi thiết kế bảng điểm

### 3.1. Học phần, lớp học phần và kỳ học

Học phần mô tả nội dung học và liên hệ với chương trình đào tạo. Lớp học phần xác định một lần tổ chức học với giảng viên, lịch, sĩ số, kỳ học và cấu trúc đánh giá được áp dụng.

Một sinh viên có thể học CSDL201 ở kỳ trước rồi học lại ở kỳ này. Hai điểm cùng mang mã CSDL201 không nhất thiết thuộc cùng lần học. Vì vậy, tìm bản ghi để cập nhật bằng cặp “mã sinh viên + mã học phần” là thiếu ngữ cảnh.

Kỳ học phải là mã kỳ học của cơ sở đào tạo, không suy từ năm hiện tại trên máy hoặc từ ngày tải tệp. Hai lớp A và B cùng kỳ vẫn có danh sách và quyền nhập điểm khác nhau.

### 3.2. Lần đăng ký và lần thi

**Lần đăng ký học** thể hiện quan hệ giữa sinh viên với một lớp học phần cùng trạng thái và lịch sử hiệu lực của quan hệ đó. Học lại thường tạo lần đăng ký mới; không sửa lần đăng ký cũ thành lần học hiện tại.

**Lần thi** là một sự kiện đánh giá cụ thể. Một lần đăng ký có thể gắn với nhiều lần thi theo quy định của cơ sở đào tạo. Một điểm bài tập hoặc chuyên cần không bắt buộc có lần thi.

Nếu giữa kỳ có một lần đánh giá bù được phê duyệt, cần lưu kết quả của lần bù và căn cứ chọn kết quả áp dụng. Không ghi đè kết quả gốc chỉ vì cả hai cùng mang nhãn “giữa kỳ”. Tương tự, số thứ tự “thi lần 2” không đồng nghĩa với “học lại lần 2”.

### 3.3. Khóa nghiệp vụ tối thiểu

Một điểm áp dụng cho thành phần nên truy được theo chuỗi:

**Cơ sở đào tạo → kỳ học → lớp học phần → lần đăng ký → thành phần đánh giá của phiên bản đề cương.**

Kết quả gốc của từng lần đánh giá có thêm mã đợt đánh giá hoặc mã lần thi tương ứng. Bản ghi điểm đang có hiệu lực và các phiên bản điều chỉnh phải được phân biệt rõ.

Tên sinh viên, số thứ tự trong Excel và vị trí dòng trên màn hình chỉ phục vụ hiển thị. Chúng không thay thế mã lần đăng ký. Nếu hệ thống dùng mã nội bộ ổn định làm khóa, mã sinh viên trên tệp vẫn cần được đối chiếu, không được bỏ qua khi hai mã chỉ đến hai người khác nhau.

## 4. “Đúng danh sách lớp” được xác định như thế nào?

### 4.1. Nguồn có thẩm quyền

Nguồn tạo danh sách nhập điểm là dữ liệu đăng ký học phần đã được bộ phận đào tạo xác nhận, kết hợp với lịch sử hiệu lực và quy tắc của đợt đánh giá. Các nguồn sau không tự tạo quyền có điểm:

- Danh sách lớp hành chính do cố vấn quản lý.
- Danh sách chờ còn chưa được chuyển thành đăng ký chính thức.
- Danh sách điểm danh do giảng viên tự bổ sung.
- Tệp điểm của kỳ trước.
- Danh sách dự thi của một đợt khác.
- Dữ liệu công nhận tín chỉ không qua lớp học phần này.

Nếu một người đã tham gia học nhưng chưa có đăng ký hợp lệ, cần tạo hồ sơ ngoại lệ để bộ phận đào tạo xem xét. Việc có bài làm là bằng chứng cho hồ sơ, không tự cấp quyền đưa tên vào bảng điểm chính thức.

### 4.2. Danh sách theo hiệu lực, không chỉ theo trạng thái hiện tại

Danh sách nhập điểm GK-A-01 cần trả lời đồng thời hai câu hỏi:

1. Tại ngày đánh giá, đăng ký nào có hiệu lực cho lớp A?
2. Tại thời điểm nhập hoặc nộp điểm, có quyết định mới nào làm thay đổi cách xử lý kết quả đó không?

Ví dụ, DK-505 có hiệu lực ở lớp A ngày 20/10 rồi chuyển sang B từ 22/10. Điểm GK-A-01 vẫn thuộc DK-505 và nguồn đánh giá lớp A. Không chuyển điểm sang đăng ký lớp B bằng cách đổi mã lớp trên bản ghi cũ. Nếu quy định cho phép sử dụng kết quả đó tại B, phải có liên kết và quyết định tiếp nhận, tránh tính hai lần.

Ngược lại, một quyết định hủy đăng ký có hiệu lực từ trước 20/10 nhưng được cập nhật sau khi xuất bảng điểm có thể làm danh sách cũ không còn hợp lệ. Khi nộp phải phát hiện thay đổi và yêu cầu đối chiếu lại. Không được dùng ngày cập nhật kỹ thuật thay cho ngày có hiệu lực nghiệp vụ.

### 4.3. Minh họa danh sách của lớp A

| Sinh viên | Lần đăng ký | Dữ kiện của GK-A-01 | Cách xử lý |
|---|---|---|---|
| SV001 | DK-501 | K25; đăng ký A đã xác nhận, có hiệu lực 20/10 | Có dòng nhập GK |
| SV002 | DK-502 | K25; đăng ký A đã xác nhận, có hiệu lực 20/10 | Có dòng nhập GK; có thể đang thiếu điểm |
| SV003 | Chưa có | Đang chờ vào A, chưa có xác nhận chuyển danh sách chờ | Không có dòng nhập chính thức |
| SV004 | DK-504 | K25; rút A có hiệu lực 18/10 | Không thuộc danh sách GK-A-01 |
| SV005 | DK-505 | K25; chuyển A sang B có hiệu lực 22/10 | Kết quả GK ngày 20/10 vẫn gắn DK-505 của A |
| SV006 | DK-506 | K24; học lại ở A, hiệu lực 20/10, có phê duyệt áp dụng đề cương v3 | Có dòng mới, giữ riêng điểm lần học trước |
| SV007 | Không có đăng ký A | Được công nhận tín chỉ CSDL201 bằng quyết định riêng | Không nhập điểm GK vào A |
| SV008 | DK-508 | Đăng ký B, không phải A | Không có dòng nhập ở A |

Mỗi lần xuất danh sách cần có mã phiên bản, thời điểm tạo, ngày đánh giá và số người đủ điều kiện. Đây là căn cứ phát hiện danh sách cũ, không phải giấy phép bỏ qua kiểm tra lúc lưu.

### 4.4. Liên hệ với các nghiệp vụ trước khi nhập điểm

Điều kiện tiên quyết, giới hạn tín chỉ và trùng lịch phải được kiểm tra theo chương trình áp dụng cho từng khóa trong luồng đăng ký học phần. Ví dụ, DK-506 của K24 cần dùng CNTT-K24-v2 để xác định điều kiện, không lấy CNTT-K25-v1 chỉ vì đa số lớp thuộc K25.

Tranh suất cuối và việc nhận người từ danh sách chờ phải kết thúc bằng một đăng ký được xác nhận. Người nhập điểm không dùng “còn một chỗ trống” hoặc lời hứa của giảng viên làm bằng chứng đăng ký đã thành công.

Luồng nhập điểm tiêu thụ kết quả đăng ký hợp lệ, không tự chạy lại quy tắc tiên quyết hiện hành để âm thầm xóa người khỏi danh sách cũ. Nếu phát hiện đăng ký có vấn đề, chuyển cho đơn vị đào tạo xử lý bằng quyết định và hiệu lực rõ ràng; trong lúc chờ, trạng thái điểm phải thể hiện hồ sơ đang bị kiểm tra.

## 5. Hợp đồng dữ liệu của một ô điểm

### 5.1. Thông tin đi cùng điểm

| Nhóm | Dữ liệu cần truy được | Mục đích |
|---|---|---|
| Phạm vi | Cơ sở, kỳ học, lớp học phần, đợt đánh giá | Chặn nhầm lớp, nhầm kỳ |
| Người học | Mã sinh viên và mã lần đăng ký | Phân biệt trùng tên, học lại, chuyển lớp |
| Thành phần | Mã thành phần, phiên bản đề cương, cấu hình áp dụng | Chặn nhầm GK với CK hoặc dùng trọng số cũ |
| Giá trị | Điểm số hoặc trạng thái không có điểm số | Không đồng nhất ô trống với 0 |
| Nguồn | Nhập tay, lô nhập, biên bản hoặc kết quả đánh giá liên quan | Đối chiếu khi có sai lệch |
| Kiểm soát | Người nhập, thời gian, phiên bản dòng, phiên bản danh sách | Ngăn ghi đè và dùng danh sách lỗi thời |
| Điều chỉnh | Giá trị trước/sau, lý do, hồ sơ phê duyệt nếu cần | Bảo toàn dấu vết sau nộp hoặc phúc khảo |

Một ô điểm không cần phô bày toàn bộ dữ liệu này trên màn hình. Tuy nhiên, hệ thống phải giữ được liên hệ để giải thích nguồn gốc và thẩm quyền của điểm.

### 5.2. Tách điểm số khỏi trạng thái

Trong chính sách giả định, dữ liệu được biểu diễn như sau:

| Trạng thái | Điểm số | Ý nghĩa và xử lý |
|---|---|---|
| Có điểm | Bắt buộc có, ví dụ 0 hoặc 8,25 | Điểm hợp lệ trong thang quy định |
| Chưa nhập | Không có | Công việc còn thiếu; chặn nộp bảng GK |
| Vắng không phép | Không có ở bản ghi kết quả gốc | Cần căn cứ điểm danh/biên bản; khi tổng hợp, chính sách MH quy đổi đóng góp GK thành 0 |
| Hoãn được duyệt | Không có | Có mã quyết định và đợt đánh giá bù; chưa kết luận điểm cuối |
| Đang xác minh | Không có kết quả áp dụng mới | Có sự cố danh sách hoặc bài làm cần xử lý; chặn chốt phần liên quan |

SV001 được chấm 0 điểm và SV002 chưa được nhập điểm là hai tình huống khác nhau. Cùng hiển thị số 0 cho cả hai sẽ làm mất khả năng biết ai cần bổ sung.

Ô trống trong tệp có nghĩa là “không gửi cập nhật” trong luồng nhập của bài này. Muốn xóa điểm nháp đã nhập, người dùng phải dùng thao tác “xóa giá trị” có chủ đích và lý do. Không để một tệp thiếu cột hoặc thiếu dữ liệu vô tình xóa toàn bộ điểm đã có.

Nếu cơ sở đào tạo có quy tắc khác, chẳng hạn ghi mã vắng và điểm 0 cùng lúc, mô hình dữ liệu phải lưu rõ cả sự kiện vắng và giá trị áp dụng. Không trộn mã chữ vào cột điểm số rồi để các bước sau tự đoán.

### 5.3. Độ chính xác và định dạng

Trong ví dụ, 8; 8,0 và 8,00 đều là cùng giá trị số sau chuẩn hóa. Giới hạn là tối đa hai chữ số thập phân, nên 8,257 phải bị báo lỗi, không âm thầm làm tròn khi nhập.

Mẫu tệp tiếng Việt chấp nhận dấu phẩy thập phân; người nhập có thể dùng dấu chấm nếu quy cách nhập đã công bố cho phép. Bộ đọc phải chuẩn hóa theo quy cách đó và từ chối giá trị mơ hồ như 1,000 khi không biết đây là 1 hay 1.000. Không hỗ trợ dấu phân cách hàng nghìn trong ô điểm.

Điểm -1, 10,01, chuỗi “tám” và công thức bảng tính chưa được chuyển thành giá trị đều không hợp lệ theo hợp đồng tệp của tình huống. Mã sinh viên phải được giữ như chuỗi để không mất số 0 đầu mã.

Quy tắc làm tròn điểm tổng kết là một quy tắc khác. Không áp dụng quy tắc tổng kết lên từng điểm thành phần trước khi lưu nếu đề cương không quy định như vậy.

## 6. Vai trò và trạng thái công việc

### 6.1. Quyền theo phạm vi

- **Giảng viên phụ trách:** xem danh sách của lớp được giao, nhập hoặc nhập lại điểm GK khi còn quyền sửa, giải trình các dòng bất thường.
- **Người được ủy quyền nhập:** chỉ thao tác đúng lớp, thành phần và thời hạn trong quyết định ủy quyền.
- **Bộ môn hoặc người duyệt:** kiểm tra, nhận hoặc trả lại bảng điểm theo phân công; không mặc nhiên có quyền sửa mọi điểm.
- **Phòng đào tạo:** quản lý đăng ký và các quyết định thay đổi danh sách, cấu hình chính sách, thủ tục điều chỉnh theo thẩm quyền.
- **Sinh viên:** xem kết quả được công bố của chính mình; không xem bảng điểm của cả lớp chỉ vì học cùng lớp.

Có quyền xem lớp không đồng nghĩa có quyền sửa tất cả thành phần. Quyền nhập GK không cho phép sửa CK, mở khóa sau hạn hoặc tự thay đổi đăng ký.

### 6.2. Trạng thái bảng điểm và trạng thái ô điểm

Quy trình giả định của bảng GK:

**Nháp → Đã nộp → Đã tiếp nhận**, hoặc **Đã nộp → Bị trả lại → Nháp**.

- Ở Nháp, người nhập được sửa trong thời hạn cho phép.
- Ở Đã nộp, dữ liệu đã được khóa đối với thao tác sửa thông thường.
- Bị trả lại phải kèm phạm vi cần sửa và lý do.
- Đã tiếp nhận xác nhận dữ liệu đầu vào được chấp nhận; chưa nhất thiết đã công bố cho sinh viên.
- Sau tiếp nhận, điều chỉnh theo hồ sơ riêng, tạo phiên bản mới thay vì xóa lịch sử.

Trạng thái “hoãn được duyệt” thuộc từng ô kết quả; nó không tự biến cả bảng điểm thành Nháp. Theo chính sách tình huống, một bảng có thể được tiếp nhận khi mọi người đã có điểm hoặc trạng thái hợp lệ, nhưng phần hoãn vẫn là nghĩa vụ chưa hoàn tất, không được kết luận học phần đã đủ điểm.

## 7. Luồng nhập tay

### Bước 1: Chọn ngữ cảnh

Người nhập chọn cơ sở, kỳ, lớp học phần và thành phần GK. Màn hình phải hiển thị tên học phần, mã lớp A, đề cương v3, ngày đánh giá, ngày hết hạn và số người trong danh sách.

Không chỉ hiển thị “Cơ sở dữ liệu” vì người nhập có thể phụ trách cả lớp A và B.

### Bước 2: Tải danh sách và quyền hiện hành

Hệ thống lấy danh sách theo hiệu lực, kiểm tra người thao tác và gắn phiên bản danh sách. Các trường hợp đặc biệt như chuyển lớp sau ngày đánh giá hoặc học lại được đánh dấu đủ để người nhập kiểm tra, nhưng không cung cấp dữ liệu riêng tư không cần thiết.

### Bước 3: Ghi điểm hoặc trạng thái

Người nhập nhập điểm theo dòng. Khi lưu, hệ thống xác minh lần đăng ký thuộc đúng dòng và thành phần cho phép. Không tìm người bằng tên gần đúng và không chuyển giá trị xuống dòng tiếp theo khi một sinh viên biến mất khỏi danh sách.

### Bước 4: Kiểm tra thiếu và bất thường

Hệ thống phân biệt:

- Dòng chưa nhập.
- Điểm ngoài thang hoặc sai độ chính xác.
- Trạng thái vắng thiếu căn cứ.
- Hoãn thiếu quyết định.
- Dòng đã có kết quả mới hơn.
- Danh sách hoặc đề cương đã đổi.

Một giá trị hợp lệ nhưng đáng chú ý, chẳng hạn cả lớp có cùng điểm, có thể tạo cảnh báo để người nhập xác nhận. Cảnh báo không được thay thế quy tắc chặn bắt buộc.

### Bước 5: Lưu nháp và nộp

Lưu nháp thành công chỉ xác nhận dữ liệu đã được lưu, không có nghĩa toàn bộ bảng đã đủ điều kiện nộp. Khi nộp phải kiểm tra lại quyền, hạn nhập, phiên bản, danh sách và tính đầy đủ bằng dữ liệu hiện hành.

Kết quả nộp phải cho biết bảng nào, thành phần nào, bao nhiêu dòng được chấp nhận, dòng nào còn nghĩa vụ đánh giá bù và mã lần nộp để tra cứu.

## 8. Nhập từ tệp mà không lệch dòng

### 8.1. Tệp mẫu gắn ngữ cảnh

Tệp mẫu nên được tạo từ danh sách chính thức và mang các thông tin:

- Cơ sở, kỳ học, mã lớp, GK-A-01, mã thành phần GK.
- Phiên bản đề cương và danh sách, thời điểm xuất, mã mẫu.
- Mã sinh viên, mã lần đăng ký, họ tên hiển thị.
- Cột điểm, trạng thái, căn cứ hoặc ghi chú theo hợp đồng.

Người nhập chỉ sửa các cột được phép. Thay tiêu đề lớp A thành lớp B trong Excel không biến tệp thành mẫu hợp lệ của B. Việc xóa một người khỏi tệp cũng không phải thao tác rút đăng ký.

### 8.2. Kiểm tra toàn bộ trước khi ghi

Luồng của tình huống:

1. Nhận tệp và xác định chính xác ngữ cảnh.
2. Đọc dữ liệu theo hợp đồng cột và định dạng đã công bố.
3. Kiểm tra mã định danh, trùng dòng và sự phù hợp danh sách.
4. Kiểm tra giá trị, trạng thái, bằng chứng và quyền sửa.
5. Hiển thị bản xem trước: số dòng mới, số dòng thay đổi, số dòng không đổi, số lỗi.
6. Người nhập xác nhận lô đã đạt kiểm tra.
7. Kiểm tra lại phiên bản và quyền tại thời điểm ghi; lưu toàn bộ lô trong một lần nghiệp vụ.
8. Trả biên nhận có mã lô và số dòng thực sự được cập nhật.

Bản xem trước không bảo đảm dữ liệu vẫn hợp lệ mãi. Nếu danh sách đổi giữa bước 5 và bước 7, phải dừng và kiểm tra lại.

```mermaid
flowchart TD
    A["Chọn cơ sở, kỳ, lớp và thành phần"] --> B["Tải danh sách theo hiệu lực và quyền nhập"]
    B --> C["Đọc tệp, đối chiếu định danh và giá trị"]
    C --> D{"Có lỗi bắt buộc chặn?"}
    D -->|Có| E["Trả lỗi từng dòng, chưa ghi lô"]
    E --> C
    D -->|Không| F["Xem trước và xác nhận lô"]
    F --> G{"Quyền và phiên bản vẫn hợp lệ?"}
    G -->|Không| H["Đối chiếu thay đổi, tạo lại bản xem trước"]
    H --> B
    G -->|Có| I["Ghi cả lô và trả biên nhận"]
    I --> J["Kiểm tra đầy đủ khi nộp bảng"]
    J --> K["Khóa sửa thông thường khi nộp thành công"]
```

Nhánh lỗi không đi qua bước ghi dữ liệu. Nhánh thay đổi danh sách quay về lấy nguồn hiện hành, thay vì chỉ yêu cầu người nhập xác nhận lại trên bản xem trước đã cũ. Bước nộp là kiểm tra riêng sau lưu, không phải tên gọi khác của thao tác lưu tệp.

### 8.3. Các lỗi không được tự đoán

| Dữ liệu trong tệp | Xử lý |
|---|---|
| SV008, DK-508 của B trong tệp A | Chặn; không tự chuyển điểm sang B |
| SV001 nhưng mã lần đăng ký DK-506 của SV006 | Chặn vì hai định danh mâu thuẫn |
| Hai dòng cùng DK-501 và GK | Chặn cả khi hai điểm giống nhau; người nhập phải xác định một dòng duy nhất |
| Mã sinh viên hợp lệ nhưng không có lần đăng ký trong ngữ cảnh | Không tạo đăng ký hoặc ghép vào lần học gần nhất |
| Tên không khớp nhưng mã định danh khớp | Báo khác biệt thông tin; không đổi chủ sở hữu điểm theo tên |
| Tệp cũ thiếu sinh viên mới được bổ sung | Hiển thị khác biệt; không coi người thiếu trong tệp là đã đủ điểm |
| Điểm cũ 7,50 được tải lại giống hệt | Ghi nhận không đổi; không nhân bản bản ghi hoặc tạo lần thi mới |
| Đổi điểm đã nộp qua tệp | Từ chối luồng nhập thông thường; yêu cầu thủ tục trả lại hoặc điều chỉnh |

Với chính sách ghi cả lô, một dòng sai khiến cả lô chưa được áp dụng. Nếu cơ sở khác chọn ghi từng phần, thiết kế phải công bố rõ dòng nào đã ghi và cách nhập lại; không để người nhập hiểu nhầm “kiểm tra 100 dòng” thành “đã lưu 100 dòng”.

## 9. Thay đổi danh sách và xung đột đồng thời

### 9.1. Phiên bản danh sách

Lúc 09:00, giảng viên xuất danh sách phiên bản R12. Lúc 09:15, phòng đào tạo cập nhật quyết định rút học có hiệu lực trước ngày GK, tạo R13. Lúc 09:20, giảng viên xác nhận tệp dựa trên R12.

Hệ thống phải phát hiện R12 không còn phù hợp và chỉ ra thay đổi liên quan. Không nhập rồi âm thầm loại điểm sau đó. Người nhập cần tải danh sách mới, kiểm tra bài làm hoặc quyết định và xác nhận lại.

Không phải thay đổi nào cũng làm mất kết quả. Chuyển lớp có hiệu lực sau ngày GK khác với hủy đăng ký có hiệu lực trước GK. Quy tắc phải xét đúng hiệu lực nghiệp vụ thay vì áp dụng một mệnh đề chung “không còn học lớp A thì xóa điểm A”.

### 9.2. Hai người cùng sửa một ô

Giảng viên và trợ giảng cùng mở điểm DK-501 ở phiên bản dòng 4. Giảng viên lưu 8,00, tạo phiên bản 5. Trợ giảng sau đó gửi 7,50 dựa trên phiên bản 4.

Hệ thống phải báo đã có thay đổi mới và cho xem giá trị hiện tại trong phạm vi được phép. Không áp dụng quy tắc “ai lưu sau thắng”. Nếu trợ giảng xác nhận cần sửa, đó là một thao tác mới với lý do phù hợp và kiểm tra quyền hiện hành.

Kiểm tra xung đột phải diễn ra khi ghi, không chỉ khi mở màn hình.

### 9.3. Gửi lại do mất mạng

Sau khi bấm lưu, kết nối đứt trước khi người nhập thấy thông báo. Khi gửi lại cùng yêu cầu, hệ thống phải trả về kết quả của lần ghi đã có nếu nhận diện được cùng thao tác. Không tạo thêm dòng điểm hoặc lần đánh giá.

Nếu dữ liệu đã thay đổi giữa hai lần gửi, không coi đó là cùng một thao tác chỉ vì dùng lại tên tệp. Cần phân biệt mã yêu cầu, nội dung lô và phiên bản dữ liệu.

## 10. Những ngoại lệ thường làm sai điểm

### Học lại và học cải thiện

SV006 đã học CSDL201 ở kỳ trước bằng DK-306 và nay có DK-506. Điểm GK mới thuộc DK-506. Việc kết quả nào được dùng cho điểm trung bình phụ thuộc chính sách của CSĐT-MH và là quyết định sau đó; không xóa điểm DK-306 để bảng điểm “chỉ còn một dòng CSDL201”.

Nếu chương trình của khóa cũ quy định cấu trúc khác, cần xác định đề cương được duyệt cho lớp học lại hoặc quyết định quy đổi. Không lấy trọng số của khóa đông sinh viên hơn để xử lý mọi người.

### Đánh giá bù và lần thi

Một quyết định cho phép đánh giá bù chỉ tạo quyền tham gia đợt phù hợp. Kết quả phải liên kết với đúng lần đăng ký và thành phần được bù. Không dùng điểm thi lại CK để điền vào GK còn thiếu.

Khi có nhiều kết quả cho một thành phần, cần biết chính sách chọn kết quả: thay thế theo quyết định, lấy một lần được chỉ định hay quy tắc khác. Người nhập không tự chọn điểm cao nhất nếu chính sách không cho phép.

### Phúc khảo

Hồ sơ phúc khảo phải chỉ đúng kết quả gốc, lần đánh giá hoặc lần thi, thành phần và lần đăng ký. Sau quyết định, tạo phiên bản điều chỉnh với điểm trước, điểm sau, căn cứ, người phê duyệt và thời điểm có hiệu lực.

Không mở toàn bộ bảng lớp để sửa một điểm phúc khảo. Việc cập nhật điểm tổng kết hoặc điều kiện tiên quyết bị ảnh hưởng cần có bước đối soát tiếp theo; thông báo “đã nhập điểm mới” không đủ để kết luận mọi dữ liệu dẫn xuất đã được cập nhật.

### Công nhận tín chỉ

SV007 có quyết định công nhận tín chỉ không có nghĩa đã tham gia GK của lớp A. Kết quả công nhận thuộc hồ sơ công nhận, có học phần tương đương, số tín chỉ, cách thể hiện kết quả và chính sách áp dụng.

Nếu không có điểm thành phần thực tế, không tạo các điểm CC, BT, GK, CK giả để khớp công thức. Hệ thống tổng hợp phải biết đây là kết quả công nhận và áp dụng quy tắc tương ứng.

### Tạm dừng nhập do hồ sơ đang tranh chấp

Khi quyền học hoặc bài làm đang được xác minh, phải xác định rõ dòng nào bị giữ, ai xử lý và điều kiện giải tỏa. Không khóa vô thời hạn cả lớp nếu sự cố chỉ liên quan một lần đăng ký, trừ khi chính sách hoặc mức độ sự cố yêu cầu.

## 11. Quy tắc kiểm tra và tình huống nghiệm thu

| Mã | Điều kiện | Kết quả mong đợi |
|---|---|---|
| DG-01 | Người nhập chỉ có quyền A-GK nhưng mở A-CK | Không cho sửa CK |
| DG-02 | Nhập GK=10,01 theo đề cương v3 | Chặn, nêu thang 0 đến 10 |
| DG-03 | Nhập GK=0 cho DK-501 | Chấp nhận nếu đúng quyền; hiển thị là có điểm, không phải chưa nhập |
| DG-04 | Để trống GK của DK-502 và bấm nộp | Chặn vì còn chưa nhập |
| DG-05 | DK-502 có quyết định hoãn hợp lệ và chọn trạng thái hoãn | Cho nộp theo chính sách tình huống; giữ nghĩa vụ đánh giá bù |
| DG-06 | Nhập cho SV003 còn ở danh sách chờ | Chặn, không tự tạo đăng ký |
| DG-07 | Nhập cho DK-505 chuyển lớp sau ngày GK | Giữ liên hệ với đăng ký A tại thời điểm đánh giá; không tự ghi sang B |
| DG-08 | Nhập GK cho DK-506 học lại | Lưu vào lần học hiện tại; DK-306 không đổi |
| DG-09 | Tệp A có 3 dòng hợp lệ và 1 dòng thuộc B | Không ghi dòng nào; trả lỗi cụ thể dòng thuộc B |
| DG-10 | Danh sách R12 đổi thành R13 trước khi xác nhận lô | Dừng ghi, hiển thị khác biệt để kiểm tra lại |
| DG-11 | Điểm phiên bản 4 đã được người khác sửa thành phiên bản 5 | Không ghi đè từ phiên bản 4 |
| DG-12 | Nộp bảng rồi nhập lại qua tệp cũ | Từ chối nếu chưa có quyền trả lại hoặc điều chỉnh |
| DG-13 | Có quyết định công nhận tín chỉ nhưng không có đăng ký A | Không phát sinh điểm thành phần giả trong A |

Thông báo lỗi cần chỉ ra phạm vi và cách sửa: “Dòng 8: DK-508 thuộc CSDL201-261-B; lô đang nhập cho CSDL201-261-A. Chưa ghi dữ liệu.” Thông báo “dữ liệu không hợp lệ” không giúp người nhập giải quyết sai ngữ cảnh.

Các kiểm tra phải áp dụng ở nơi tiếp nhận dữ liệu cuối cùng, không chỉ ở giao diện. Không được bỏ qua kiểm tra bằng cách đổi cách gửi từ nhập tay sang tệp.

## 12. Đối soát trước khi bàn giao

Trước khi tiếp nhận bảng GK, cần đối soát ít nhất bốn lớp:

1. **Phạm vi:** đúng cơ sở, kỳ học, lớp, đợt đánh giá, thành phần và đề cương.
2. **Danh sách:** mọi dòng gắn với đăng ký đủ điều kiện, không thừa người, không bỏ sót người.
3. **Giá trị:** mọi dòng có điểm hoặc trạng thái hợp lệ; đủ căn cứ cho ngoại lệ.
4. **Quy trình:** người nhập đủ quyền, chưa vượt hạn, không có phiên bản mới hơn chưa đối chiếu.

Với danh sách ví dụ, nếu các quyết định không thay đổi, GK-A-01 có bốn dòng đủ điều kiện: DK-501, DK-502, DK-505 và DK-506. Giả sử kết quả là:

| Lần đăng ký | Kết quả GK | Phân loại để đối soát |
|---|---|---|
| DK-501 | 8,00 | Có điểm |
| DK-502 | Hoãn được duyệt, QD-HOAN-02 | Chưa có điểm, có nghĩa vụ đánh giá bù |
| DK-505 | 7,50 | Có điểm của đợt A trước khi chuyển lớp |
| DK-506 | Vắng không phép, BB-GK-A-01 | Không có điểm gốc; có quy tắc quy đổi khi tổng hợp |

Đối soát số lượng: **4 dòng đủ điều kiện = 2 có điểm + 1 hoãn được duyệt + 1 vắng có căn cứ**. Không có dòng chưa nhập. Bảng có thể được nộp theo chính sách giả định nhưng không được ghi nhận cả bốn người đã có điểm số GK.

Báo cáo tiến độ nên tách “đủ hồ sơ để nộp” và “đã có kết quả số hoàn tất”. Nếu chỉ báo 100% mà che mất trường hợp hoãn, bộ phận đào tạo dễ bỏ quên việc tổ chức đánh giá bù.

## 13. Nhật ký và bảo vệ thông tin

Nhật ký phải đủ để trả lời: ai sửa điểm nào, thuộc lần đăng ký nào, trước là gì, sau là gì, sửa vào lúc nào, theo hồ sơ nào và thông qua lô nhập nào. Với lỗi bị chặn, lưu được kết quả xử lý mà không biến lỗi nhập thành điểm đã ghi.

Không xóa lịch sử để “dọn sạch” sau phúc khảo. Chỉ bản được công nhận có hiệu lực mới dùng cho luồng tiếp theo, nhưng bản gốc vẫn cần cho việc giải trình theo quy định lưu trữ của cơ sở.

Bảng điểm và tệp lỗi có thông tin cá nhân. Chỉ người có nhiệm vụ mới được truy cập; kết quả gửi cho sinh viên phải giới hạn ở chính họ. Không chia sẻ tệp đầy đủ vào nhóm học tập để nhờ kiểm tra mã sinh viên.

Các tệp tạm, bản tải xuống và đường dẫn xuất dữ liệu cần tuân thủ chính sách của CSĐT-MH. Lý do hoãn chi tiết hoặc hồ sơ nhạy cảm nên được tham chiếu bằng mã quyết định, không chép toàn bộ nội dung lên bảng điểm nếu người nhập không cần biết.

## Sản phẩm mẫu: kiểm soát lô L-01 từ nhận tệp đến nộp bảng

### Đầu vào và diễn biến

Sử dụng đúng bối cảnh CSĐT-MH, kỳ 2026-2027-HK1, lớp CSDL201-261-A, GK-A-01 và đề cương CSDL201-DG-v3 ở trên. Danh sách ban đầu là R12, gồm DK-501, DK-502, DK-505 và DK-506.

Ngày 23/10/2026, giảng viên chuẩn bị lô L-01:

| Dòng | Mã sinh viên | Mã lần đăng ký | Điểm GK | Trạng thái/căn cứ |
|---:|---|---|---|---|
| 1 | SV001 | DK-501 | 8,25 | Có điểm |
| 2 | SV002 | DK-502 | Trống | Chưa nhập, chưa có quyết định hoãn |
| 3 | SV005 | DK-505 | 7,50 | Có điểm; chuyển sang B từ 22/10 |
| 4 | SV006 | DK-506 | 10,01 | Có điểm |
| 5 | SV008 | DK-508 | 9,00 | Có điểm của người đang đăng ký B |
| 6 | SV001 | DK-501 | 8,25 | Trùng lần đăng ký với dòng 1 |

Sau lần kiểm tra đầu, giảng viên sửa lô: bỏ dòng 5 và 6; sửa GK của DK-506 thành 6,75 theo bài chấm; bổ sung quyết định hoãn QD-HOAN-02 cho DK-502 và chọn “Hoãn được duyệt”. Chưa có điểm GK nào của bốn người được lưu trước đó.

Trước khi giảng viên xác nhận lô đã sửa, phòng đào tạo cập nhật quyết định hủy DK-501 có hiệu lực từ 19/10, tạo danh sách R13. Giả định quyết định hợp lệ, đã được xác minh và phải áp dụng cho GK-A-01.

### Các câu hỏi phân tích trong ca

1. Chỉ ra các lỗi hoặc điểm cần đối chiếu trong L-01 ban đầu; dòng 3 có bị loại chỉ vì người học đã chuyển lớp không?
2. Có bao nhiêu điểm được ghi sau lần kiểm tra đầu theo chính sách ghi cả lô?
3. Lô đã sửa có được ghi ngay sau khi xuất hiện R13 không? Cần làm gì?
4. Sau khi xử lý đúng R13, danh sách đủ điều kiện còn những ai và được phân loại kết quả ra sao?
5. Nếu kết quả học kỳ trước của SV006 là 4,00, có được thay nó bằng GK 6,75 vừa nhập không?
6. Nêu hai dữ liệu cần có để xử lý một phúc khảo GK của DK-505 sau khi bảng đã được tiếp nhận.

### Kết quả phân tích

1. Dòng 2 chưa đủ điều kiện nộp; dòng 4 vượt thang; dòng 5 sai lớp; dòng 6 trùng khóa với dòng 1. Dòng 3 thuộc lớp A tại ngày GK, nên giữ nguồn kết quả A; việc chuyển sau ngày đánh giá không tự làm điểm mất hiệu lực.
2. **0 điểm.** Lô có lỗi, chưa được áp dụng. Dòng hợp lệ trong bản xem trước không đồng nghĩa đã lưu.
3. Không được ghi ngay. Phiên bản danh sách đã đổi, phải đối chiếu quyết định và tái lập bản xem trước trên R13. Loại DK-501 khỏi lô nhập của đợt này theo hiệu lực quyết định, giữ dấu vết tệp đã kiểm tra và lý do bị loại, không chuyển điểm của DK-501 sang người khác.
4. Còn **DK-502, DK-505 và DK-506**: 1 hoãn được duyệt, 2 có điểm số lần lượt là 7,50 và 6,75. Tổng là 3 dòng, không còn dòng chưa nhập. DK-501 không nằm trong mẫu số của R13.
5. Không. 6,75 là điểm GK của DK-506 trong lần học hiện tại; 4,00 là kết quả thuộc lần học trước. Việc chọn kết quả dùng cho hồ sơ học tập phải theo quy tắc riêng, không sửa mất dữ liệu gốc.
6. Tối thiểu phải xác định đúng kết quả gốc/đợt GK-A-01 của DK-505 và quyết định phúc khảo có thẩm quyền. Khi thực hiện còn cần giá trị trước/sau, phiên bản, người thực hiện và liên hệ đến bảng đã tiếp nhận. Chỉ có mã sinh viên và điểm mới là chưa đủ.

### Sản phẩm bàn giao và tiêu chí chấp nhận

Sau khi đối chiếu quyết định hủy, người nhập bỏ DK-501 khỏi phạm vi GK-A-01 và tạo lại bản xem trước dựa trên R13. Trong ca này, giả định quyền nhập còn hiệu lực ngày 23/10, không có người khác sửa dữ liệu và QD-HOAN-02 đã được kiểm tra có liên kết đến đợt đánh giá bù hợp lệ. Không suy ra các điều kiện đó chỉ từ việc tệp chứa mã quyết định.

Biên nhận minh họa **BN-L-01-R13** phải đủ để bộ phận tiếp nhận kiểm chứng:

| Trường bàn giao | Giá trị hoàn chỉnh của ca |
|---|---|
| Phạm vi | CSĐT-MH / 2026-2027-HK1 / CSDL201-261-A / GK-A-01 / GK |
| Căn cứ áp dụng | MH-HV-2026.1; CSDL201-DG-v3; chương trình CNTT-K25-v1 và CNTT-K24-v2 theo phê duyệt |
| Danh sách xác nhận lúc ghi | R13; 3 lần đăng ký đủ điều kiện: DK-502, DK-505, DK-506 |
| Dữ liệu đã ghi | DK-502: Hoãn được duyệt, không có điểm số, QD-HOAN-02; DK-505: Có điểm 7,50; DK-506: Có điểm 6,75 |
| Đối soát | 3 dòng đủ điều kiện = 2 có điểm + 1 hoãn; 0 dòng chưa nhập; 0 dòng sai lớp; không ghi DK-501 |
| Số ghi thực tế | 3 dòng kết quả/trạng thái mới, trong đó có 2 giá trị điểm số; các lần kiểm tra lỗi trước đó ghi 0 dòng |
| Sau khi nộp thành công | Bảng Đã nộp; khóa sửa thông thường; DK-502 còn nghĩa vụ đánh giá bù; chưa coi là Đã tiếp nhận hoặc Đã công bố |
| Dấu vết | Mã lô L-01, bản xem trước R13, quyết định hủy, người và thời điểm ghi/nộp được liên kết trong biên nhận |

Các tiêu chí chấp nhận có thể dùng trực tiếp khi kiểm thử nghiệp vụ:

| Mã | Given — dữ kiện đã có | When — thao tác | Then — kết quả bắt buộc |
|---|---|---|---|
| AC-L01-1 | L-01 còn dòng DK-508 thuộc B và dòng DK-501 trùng | Kiểm tra rồi yêu cầu ghi lô | Báo lỗi đúng dòng, ghi 0 dòng của cả lô, không tự chuyển điểm sang B |
| AC-L01-2 | Lô đã sửa dựa trên R12, nguồn hiện hành là R13 | Xác nhận bản xem trước cũ | Chặn ghi, hiển thị quyết định hủy có hiệu lực 19/10, yêu cầu kiểm tra lại theo R13 |
| AC-L01-3 | Lô trên R13 còn 3 dòng đúng như biên nhận; quyền, hạn và phiên bản hợp lệ | Xác nhận ghi | Lưu đúng 3 dòng; DK-506 thuộc lần học hiện tại, không cập nhật DK-306 |
| AC-L01-4 | Bảng trên R13 đã lưu đủ 3 dòng; căn cứ hoãn hợp lệ; không có thay đổi mới | Nộp bảng | Chuyển Đã nộp, khóa sửa thường; báo còn 1 nghĩa vụ đánh giá bù, không tuyên bố cả 3 đã có điểm |

Ba lựa chọn thiết kế quyết định tính đúng của sản phẩm:

1. **Ghép bằng lần đăng ký trong ngữ cảnh, không ghép bằng học phần:** DK-506 không lẫn DK-306 dù cùng sinh viên và CSDL201. Mã chương trình của K24 vẫn được truy về phê duyệt áp dụng v3.
2. **Kiểm tra lại tại lúc ghi:** R12 từng hợp lệ nhưng không còn đủ để ghi sau quyết định hồi tố. Tái lập bản xem trước R13 ngăn ghi rồi mới âm thầm xóa kết quả.
3. **Tách hoàn tất hồ sơ khỏi hoàn tất điểm số:** hoãn có căn cứ cho phép nộp theo chính sách MH nhưng vẫn phải theo dõi đánh giá bù. Báo cáo 3/3 đủ hồ sơ không được dùng thay cho 2/3 đã có điểm số.

Nhánh ngoại lệ quan trọng: nếu QD-HOAN-02 không được xác minh hoặc thiếu liên kết đợt bù, không được dùng biên nhận thành công trên đây. Cần trả lỗi trạng thái hoãn, hoàn thiện căn cứ và kiểm tra lại; việc vừa loại DK-501 đúng khỏi danh sách không làm hồ sơ DK-502 tự hợp lệ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghép điểm bằng mã sinh viên + CSDL201 | Bỏ qua lần học; GK hiện tại có thể ghi vào DK-306 của kỳ trước | Sai: cập nhật mọi dòng CSDL201 của SV006 → Đúng: đối chiếu DK-506 thuộc lớp A, kỳ hiện tại, GK và v3; DK-306 giữ nguyên |
| Dùng danh sách lớp hành chính hoặc thêm người chờ vào bảng | Nhầm nguồn quản lý với đăng ký được xác nhận; người chưa chiếm được suất có điểm chính thức | Sai: SV003 có bài làm nên tạo dòng → Đúng: lập hồ sơ ngoại lệ cho đào tạo; chỉ nhập khi có đăng ký và hiệu lực phù hợp |
| Điền 0 cho tất cả ô trống và hoãn | Trộn dữ liệu thiếu với kết quả đánh giá; che khuất nghĩa vụ đánh giá bù | Sai: DK-502 trống thành 0 → Đúng: giữ Chưa nhập hoặc Hoãn được duyệt có căn cứ; điểm 0 chỉ là kết quả số có chủ đích |
| Tin rằng bản xem trước R12 đủ để ghi mọi lúc | Chỉ kiểm tra danh sách khi xuất tệp; quyết định hồi tố ở R13 bị bỏ qua | Sai: bấm xác nhận lại trên R12 → Đúng: chặn lô, hiển thị thay đổi, tạo bản xem trước R13 và xác nhận mới |
| Cho ghi các dòng đúng dù màn hình hứa ghi cả lô | Lẫn chính sách ghi từng phần với ghi toàn bộ; người nhập không biết điểm nào đã có hiệu lực | Sai: lô có DK-508 sai lớp nhưng vẫn lưu DK-501 → Đúng: ghi 0 dòng, trả lỗi; chỉ ghi sau khi cả lô qua kiểm tra |
| Mở lại cả bảng sau tiếp nhận để sửa một điểm phúc khảo | Quyền sửa quá rộng và mất dấu vết; các điểm không liên quan có thể bị thay đổi | Sai: ghi đè GK của DK-505 → Đúng: điều chỉnh đúng kết quả gốc theo quyết định, lưu trước/sau, phiên bản và đối soát dữ liệu dẫn xuất |

## Bài thực hành

Các bài dưới đây độc lập, không cộng dồn quyết định R13 hay thay đổi điểm của bài trước. Khi không ghi khác, dùng chính sách MH-HV-2026.1 và đề cương CSDL201-DG-v3; không tự bổ sung quyết định còn thiếu.

### Bài 1 — Lập đúng phạm vi nhập điểm

Ngày GK vẫn là 20/10/2026. Trong một lần kiểm tra độc lập, SV001/DK-501 đã xác nhận A và có hiệu lực ngày GK; SV004/DK-504 rút A từ 18/10; SV003 còn chờ vào A; SV007 chỉ có quyết định công nhận tín chỉ, không có đăng ký A. Không có quyết định hồi tố mới.

Yêu cầu đầu ra: bảng bốn người gồm Có/Không có dòng GK-A-01 và lý do; tổng số dòng đủ điều kiện. Nêu nguồn dữ liệu cần dùng thay vì danh sách lớp hành chính.

### Bài 2 — Phân biệt giá trị, ô trống và căn cứ hoãn

Giảng viên còn quyền sửa, danh sách R12 chưa thay đổi. DK-501, DK-502, DK-505 và DK-506 đều đủ điều kiện. DK-502 đã lưu GK=7,25; ba người còn lại chưa có điểm. Lô mới chứa: DK-501 Có điểm 0; DK-502 ô điểm trống và không yêu cầu xóa; DK-505 Có điểm 8,257; DK-506 Hoãn được duyệt nhưng không có quyết định hoặc liên kết đợt bù.

Yêu cầu đầu ra: phân loại từng dòng là cập nhật hợp lệ, không cập nhật hay lỗi; chỉ rõ lỗi nào cần sửa và cách sửa không suy đoán điểm. Kết luận số dòng được ghi của lô này và giá trị DK-502 sau lần thử ghi.

### Bài 3 — Chặn ghi đè đồng thời

Hai người đều được phép nhập GK khi bảng còn Nháp. Trợ giảng mở DK-505 ở phiên bản dòng 4 với điểm 7,50. Giảng viên đã lưu điểm 8,00 thành phiên bản 5. Sau đó trợ giảng gửi yêu cầu đổi thành 7,75 dựa trên phiên bản 4; danh sách và hạn nhập không đổi.

Yêu cầu đầu ra: kết quả xử lý yêu cầu cũ, điểm hiện hành, thông tin cần hiển thị và các bước nếu trợ giảng vẫn muốn đề nghị 7,75. Nêu tối thiểu ba trường trong dấu vết nghiệp vụ của lần sửa được chấp thuận sau đó.

### Bài 4 — Thiết kế điều chỉnh sau tiếp nhận

SV006 có DK-306 ở kỳ trước với kết quả 4,00 và DK-506 ở lớp A hiện tại, GK-A-01 có điểm GK 6,75 tại phiên bản 9. Bảng ở trạng thái Đã tiếp nhận. Quyết định phúc khảo QD-PK-06 hợp lệ, do đúng thẩm quyền phê duyệt, chỉ định điều chỉnh GK của DK-506 từ 6,75 thành 7,25. Người xử lý có quyền điều chỉnh đúng hồ sơ; dữ liệu hiện hành vẫn là phiên bản 9.

Yêu cầu đầu ra: một bản ghi điều chỉnh nghiệp vụ gồm định danh nguồn, điểm trước/sau, căn cứ, kiểm soát phiên bản và phạm vi bị tác động; kèm ít nhất ba tiêu chí Given–When–Then. Phân biệt dữ liệu phải cập nhật, dữ liệu phải giữ nguyên và bước đối soát tiếp theo; không tự tính điểm tổng kết khi thiếu các thành phần khác.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** SV001/DK-501: Có vì đăng ký A có hiệu lực ngày GK; SV004/DK-504: Không vì đã rút trước ngày GK; SV003: Không vì danh sách chờ chưa tạo đăng ký chính thức; SV007: Không vì công nhận tín chỉ không tạo kết quả GK của lớp A. Tổng **1 dòng**. Nguồn là đăng ký được đào tạo xác nhận, lịch sử hiệu lực và quyết định liên quan tại mốc đánh giá, không phải việc cùng lớp hành chính.

**Bài 2.** DK-501: cập nhật hợp lệ thành 0, vẫn mang trạng thái Có điểm. DK-502: không cập nhật vì ô trống không phải lệnh xóa; 7,25 đang có được giữ nguyên. DK-505: lỗi quá 2 chữ số thập phân; đối chiếu bài chấm và quy cách đầu vào để sửa, không tự làm tròn. DK-506: lỗi căn cứ hoãn; cần quyết định có thẩm quyền và liên kết đợt bù hợp lệ, hoặc ghi đúng trạng thái đã được xác minh khác, không tự gán điểm 0. Vì ghi cả lô và còn lỗi, **0 dòng được ghi**, DK-502 vẫn **7,25**; dòng DK-501 chưa được lưu trong lần thử này.

**Bài 3.** Từ chối cập nhật từ phiên bản 4; điểm hiện hành vẫn **8,00 ở phiên bản 5**. Thông báo ô đã đổi, cho người có quyền xem giá trị hiện hành và yêu cầu đối chiếu căn cứ chấm. Nếu vẫn cần 7,75, trợ giảng phải tạo thao tác mới dựa trên phiên bản 5, nêu lý do và qua kiểm tra quyền/hạn/phiên bản tại lúc ghi; không chỉ gửi lại yêu cầu cũ. Nhật ký lần sửa mới ghi ít nhất: DK-505 + GK-A-01 + GK, trước 8,00/sau 7,75, người thực hiện, thời điểm, lý do và phiên bản nguồn/kết quả. Chỉ ghi 7,75 nếu không có thay đổi mới và thao tác được chấp nhận.

**Bài 4.** Bản ghi điều chỉnh tham chiếu CSĐT-MH / 2026-2027-HK1 / CSDL201-261-A / DK-506 / GK-A-01 / GK / v3; lưu trước 6,75, sau 7,25, QD-PK-06, người thực hiện, người phê duyệt theo quyết định, thời điểm hiệu lực và phiên bản nguồn 9. Tạo phiên bản mới kế tiếp, không xóa bản 9; số phiên bản kết quả chỉ xác định khi ghi thành công. Ba tiêu chí tối thiểu:

| Given | When | Then |
|---|---|---|
| Quyết định và quyền điều chỉnh hợp lệ, dòng hiện hành v9 | Áp dụng QD-PK-06 | Tạo phiên bản mới GK=7,25 cho DK-506, liên kết bản gốc và quyết định, không mở quyền sửa thường cho cả lớp |
| DK-306 kỳ trước có kết quả 4,00 và các thành phần khác không nằm trong quyết định | Ghi điều chỉnh GK của DK-506 | DK-306, CK và các dòng không liên quan giữ nguyên vì phúc khảo có phạm vi cụ thể |
| Dòng đã đổi sang phiên bản mới hơn 9 trước lúc ghi | Xác nhận yêu cầu dựa trên v9 | Chặn xung đột, kiểm tra lại hồ sơ trước khi áp dụng, không ghi đè theo quyết định một cách mù quáng |

Sau đó đối soát điểm tổng kết và các kết quả dẫn xuất có dùng GK này theo chính sách của đúng chương trình/khóa; nếu kết quả ảnh hưởng điều kiện tiên quyết thì chuyển xử lý đến luồng liên quan. Không mặc nhiên kết luận sinh viên đạt học phần hay tự công bố ngay vì còn thiếu dữ liệu và quy trình phê duyệt/công bố riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khóa “mã sinh viên + mã học phần” không đủ để nhập điểm học lại?
2. Một bảng đã lưu nháp thành công có thể vẫn bị chặn nộp trong những tình huống nào?
3. Vì sao không được tự gán một mã lần thi cho mọi điểm CC, BT và GK?
4. Điều gì xảy ra nếu lấy danh sách đăng ký hiện tại thay cho danh sách có hiệu lực ngày đánh giá khi sinh viên đã chuyển lớp?
5. Bảng có 3 người đủ hồ sơ, gồm 2 người đã có điểm số và 1 người hoãn được duyệt, nên báo cáo hai chỉ số hoàn thành như thế nào?
6. Tại sao không dùng quy tắc tiên quyết của khóa mới để tự loại người học lại khỏi danh sách nhập điểm của kỳ đã đăng ký?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một người có thể học cùng học phần nhiều kỳ, nhiều lần đăng ký. Phải xác định đúng kỳ, lớp, lần đăng ký, thành phần và phiên bản áp dụng để không sửa vào lịch sử lần học trước.
2. Có thể còn Chưa nhập, thiếu căn cứ vắng/hoãn, bị đổi danh sách hoặc phiên bản điểm, hết hạn hoặc mất quyền. Lưu chỉ xác nhận phần dữ liệu đã ghi; nộp còn kiểm tra đầy đủ và điều kiện hiện hành của cả phạm vi.
3. CC và BT có thể không phát sinh lần thi; GK có thể được tổ chức thành đợt đánh giá không qua nghiệp vụ thi. Mã lần thi giả làm sai nguồn gốc; chỉ liên kết lần thi khi sự kiện nghiệp vụ đó thực sự tồn tại, còn kết quả vẫn phải truy được đợt/nguồn đánh giá phù hợp.
4. Có thể mất điểm hợp lệ ở lớp cũ hoặc ghi nhầm sang lớp mới. Cần xét hiệu lực tại ngày đánh giá và quyết định tiếp nhận/chuyển kết quả; ngày cập nhật trạng thái không tự quyết định chủ sở hữu điểm.
5. Báo cáo **3/3 đủ hồ sơ để nộp** và **2/3 đã có điểm số**. Ghi riêng 1 nghĩa vụ đánh giá bù, vì trạng thái hoãn không phải kết quả số hoàn tất.
6. Điều kiện đăng ký phải theo chương trình áp dụng cho khóa và chính sách có hiệu lực khi xử lý hồ sơ. Nếu phát hiện sai, đào tạo cần quyết định rõ phạm vi/hiệu lực; luồng nhập điểm không tự tái xét rồi xóa quyền có kết quả dựa trên quy tắc mới.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng truy được cơ sở, kỳ học, lớp học phần, lần đăng ký, thành phần, đợt/nguồn đánh giá và phiên bản đề cương.
- [ ] Danh sách được lấy từ đăng ký xác nhận theo hiệu lực ngày đánh giá; người chờ và người chỉ có công nhận tín chỉ không bị thêm vào bảng.
- [ ] Chương trình của từng khóa và phê duyệt dùng chung đề cương được đối chiếu, gồm sinh viên học lại từ khóa cũ.
- [ ] Quyền nhập GK không cho sửa CK; hạn nhập và quyền hiện hành được kiểm tra lại khi ghi và nộp.
- [ ] Các ca 0, ô trống, vắng, hoãn và đang xác minh được phân biệt; hoãn thiếu căn cứ không thể nộp như hồ sơ hợp lệ.
- [ ] Thử thang 0–10, quá 2 chữ số thập phân, mã định danh mâu thuẫn và dòng trùng đều cho kết quả đúng hợp đồng tệp.
- [ ] Lô có một dòng lỗi không ghi dòng nào theo MH-HV-2026.1; biên nhận phân biệt đã kiểm tra với thực sự đã ghi.
- [ ] Thử đổi R12 sang R13 và đổi phiên bản ô ngay trước xác nhận đều chặn yêu cầu cũ, không ghi đè âm thầm.
- [ ] Gửi lại cùng thao tác sau mất mạng không nhân đôi bản ghi; lô có nội dung mới không bị coi là lần gửi lại cũ.
- [ ] Chuyển lớp, học lại và phúc khảo giữ nguồn kết quả và lịch sử; điều chỉnh sau tiếp nhận chỉ tác động đúng phạm vi được duyệt.
- [ ] Số dòng đủ điều kiện khớp tổng các nhóm kết quả; báo cáo tách đủ hồ sơ để nộp với đủ điểm số và còn nghĩa vụ đánh giá bù.
- [ ] Sinh viên chỉ xem kết quả được công bố của mình; tệp điểm/tệp lỗi và nhật ký chỉ được truy cập theo nhiệm vụ.

## 15. Những câu hỏi phải chốt với cơ sở đào tạo

Trước khi đưa nghiệp vụ vào sử dụng, cần có câu trả lời được phê duyệt cho các điểm sau:

- Danh sách được xét tại ngày đánh giá, ngày chốt đăng ký hay mốc nào? Quyết định có hiệu lực hồi tố được xử lý ra sao?
- Khóa nào và chương trình nào dùng chung đề cương? Học lại theo đề cương cũ hay đề cương của lớp hiện tại?
- Thành phần nào được nhập trực tiếp, thành phần nào nhận từ kết quả thi hoặc hệ thống học tập?
- Các mã vắng, hoãn, miễn và chưa hoàn tất có ý nghĩa gì; mã nào chặn nộp hoặc chặn công bố?
- Thang điểm, độ chính xác đầu vào, quy tắc làm tròn và xử lý nhiều lần đánh giá là gì?
- Ai được nhập, nộp, trả lại, mở hạn, điều chỉnh và công bố trong từng phạm vi?
- Nhập tệp là ghi cả lô hay từng phần? Ô trống, dòng trùng và tệp cũ được xử lý thế nào?
- Cơ chế kiểm soát chuyển lớp, công nhận tín chỉ, phúc khảo và cập nhật kết quả dẫn xuất là gì?

Các câu trả lời phải gắn với **cơ sở đào tạo + phiên bản chính sách + khoảng hiệu lực + chương trình/khóa hoặc nhóm đối tượng áp dụng**. Một câu “trường vẫn làm như vậy” không đủ để quyết định điểm của một lần đăng ký cụ thể.

## 16. Ghi nhớ

- Chọn đúng lớp học phần chưa đủ; phải đúng lần đăng ký, thành phần, đợt đánh giá và phiên bản quy định.
- Danh sách chờ, lớp hành chính và hồ sơ công nhận tín chỉ không tự tạo dòng điểm của một lớp học phần.
- Ô trống, điểm 0, vắng và hoãn là các trạng thái khác nhau.
- Nhập tệp phải ghép bằng định danh ổn định, kiểm tra toàn bộ và đối chiếu lại khi ghi.
- Học lại, chuyển lớp và phúc khảo cần giữ nguồn gốc và lịch sử; không sửa đè để làm bảng điểm trông đơn giản.
- Một bảng đã lưu hoặc đã nộp chưa chắc đã công bố, và một bảng đủ hồ sơ chưa chắc mọi người đã có điểm số hoàn tất.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra mô hình và căn cứ khi đặc tả; không thay thế quy chế, đề cương và quyết định có hiệu lực của cơ sở cụ thể. Các quy tắc MH-HV-2026.1 trong bài là giả định, không phải trích nguyên quy tắc của các nguồn này.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học, phần đánh giá kết quả học tập.** Tra trách nhiệm ban hành quy định chi tiết của cơ sở, đánh giá học phần và xử lý kết quả; phải đối chiếu hiệu lực và văn bản sửa đổi tại thời điểm triển khai. Tra theo số hiệu tại [cổng Bộ Giáo dục và Đào tạo](https://moet.gov.vn/).
2. **1EdTech — OneRoster, Gradebook Service.** Tra mô hình lớp, người học, hạng mục chấm điểm và kết quả để thiết kế đối chiếu định danh khi trao đổi điểm; đây là chuẩn liên thông dữ liệu, không quyết định thang điểm hay điều kiện nộp của trường. Tra bộ đặc tả tại [1EdTech OneRoster](https://www.1edtech.org/standards/oneroster).
3. **1EdTech — Learning Information Services (LIS), Outcomes Management Service.** Tra liên hệ kết quả đánh giá với thành viên/ngữ cảnh khóa học và các đối tượng điểm khi phân tích tích hợp hệ thống đào tạo; cần ánh xạ rõ lớp học phần và lần đăng ký của cơ sở. Tra tên dịch vụ trong bộ đặc tả tại [1EdTech](https://www.1edtech.org/).
