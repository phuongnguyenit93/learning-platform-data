# Rút học phần trong thời gian được phép

> **Trọng tâm bài học:** Phân tích quyết định rút một lần đăng ký đang hiệu lực, từ kiểm tra thời hạn và điều kiện học vụ đến xử lý quyền học, suất lớp và học phí. **Nguyên tắc cốt lõi:** Mọi hậu quả phải gắn đúng lần đăng ký, chương trình theo khóa, cơ sở và phiên bản chính sách; lưu lịch sử và chỉ phát sinh mỗi thay đổi một lần, kể cả khi gửi lặp hoặc xử lý đồng thời.

## Mục tiêu học tập

- Phân biệt rút học phần với hủy đăng ký, đổi lớp và phục hồi đăng ký bằng trạng thái, quyền học và nghĩa vụ sau xử lý.
- Xác định điều kiện rút theo đúng lớp học phần, kỳ học, chương trình của khóa và mốc nhận yêu cầu hợp lệ.
- Tính tổng tín chỉ, nghĩa vụ học phí và số dư sau rút mà không đánh đồng điều chỉnh nghĩa vụ với hoàn tiền.
- Thiết kế kết quả quyết định có dấu vết, bảo toàn lần học trước, lần thi, phúc khảo và công nhận tín chỉ.
- Kiểm chứng các bất biến khi gửi lặp, rút đồng thời, tranh suất cuối và mời người trong danh sách chờ.

## 1. Rút học phần là quyết định học vụ, không phải xóa một dòng đăng ký

Một sinh viên đã đăng ký học phần nhưng không thể tiếp tục học có thể đề nghị rút trong khoảng thời gian cơ sở đào tạo cho phép. Khi được chấp nhận, lần đăng ký đó không còn tạo quyền học, quyền dự thi hoặc nghĩa vụ hoàn thành học phần như một đăng ký đang có hiệu lực. Tuy nhiên, lịch sử đăng ký, việc học đã diễn ra và các bút toán liên quan vẫn phải được lưu.

Điểm khó của nghiệp vụ không nằm ở nút **Rút học phần**, mà ở việc xác định đúng:

- Sinh viên đang rút **lần đăng ký nào**, thuộc lớp học phần và kỳ học nào.
- Quy định của cơ sở đào tạo nào, phiên bản nào cho phép rút tại thời điểm nhận yêu cầu.
- Rút có làm vi phạm khối lượng học tối thiểu, điều kiện học đồng thời hoặc một quyết định học vụ khác hay không.
- Quyền học, suất lớp, danh sách chờ, bảng điểm và học phí thay đổi ở thời điểm nào.
- Nếu gửi lại yêu cầu, xử lý chậm hoặc có hai thao tác cùng lúc, kết quả nào được xem là chính thức.

Không có một mốc rút, mức hoàn tiền hay cách ghi bảng điểm mặc định dùng được cho mọi trường. Bài này dùng một bộ quy định **giả định** để phân tích xuyên suốt, không mô tả quy định thực tế của một cơ sở đào tạo.

## 2. Xác định đúng đối tượng được rút

| Khái niệm | Ý nghĩa trong nghiệp vụ | Điều không được đánh đồng |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, ví dụ `DB201 – Cơ sở dữ liệu`, 3 tín chỉ | Không phải một lớp cụ thể hay một lần học của sinh viên |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, có kỳ học, lịch, giảng viên và sức chứa, ví dụ `DB201-01` | Không phải lớp hành chính của khóa |
| Kỳ học | Khoảng tổ chức đào tạo, ví dụ `2027-1` | Không tự xác định được hạn rút; lớp ngắn hạn có thể có lịch rút riêng |
| Lần đăng ký | Quan hệ học cụ thể giữa sinh viên và lớp học phần, có mã, trạng thái và lịch sử riêng | Rút lần đăng ký hiện tại không xóa lần đăng ký trước hoặc mọi đăng ký cùng mã học phần |
| Lần thi | Một lần dự thi được gắn với lần đăng ký và đợt thi theo mô hình của trường | Rút học phần không đồng nghĩa xóa lịch sử thi hoặc hủy mọi lần thi của sinh viên |
| Yêu cầu rút | Hồ sơ đề nghị thay đổi một hoặc một nhóm lần đăng ký | Gửi yêu cầu chưa chắc đã làm lần đăng ký chuyển sang đã rút |

Ví dụ sinh viên `SV025` học lại `DB201` trong kỳ `2027-1` bằng lần đăng ký `REG-2701-025`. Lần đăng ký kỳ `2026-2` từng có điểm không đạt vẫn tồn tại. Khi rút `REG-2701-025`, hệ thống chỉ thay đổi lần đăng ký mới; điểm và lần thi của kỳ cũ vẫn được giữ.

### Phân biệt những thao tác gần nhau

| Thao tác | Bản chất | Cách phân biệt khi phân tích |
|---|---|---|
| Hủy đăng ký trong đợt điều chỉnh | Hủy lựa chọn học trong giai đoạn cơ sở đào tạo xác định là điều chỉnh đăng ký | Có thể chưa ghi nhận trên bảng điểm, tùy chính sách |
| Rút học phần | Chấm dứt một đăng ký đang có hiệu lực theo thủ tục rút | Có thể giữ ký hiệu như `W`, nghĩa vụ học phí và lịch sử học |
| Đổi lớp học phần | Chuyển sang lớp khác của cùng học phần hoặc một phương án được chấp nhận | Không nên mô phỏng bằng rút rồi đăng ký mới nếu cần bảo đảm không mất suất |
| Bảo lưu hoặc tạm ngừng học | Thay đổi tình trạng học tập của sinh viên trên phạm vi rộng hơn | Không phải một yêu cầu rút học phần hàng loạt mặc định |
| Hủy lớp do nhà trường | Cơ sở đào tạo dừng tổ chức lớp | Không được áp chính sách phí và trách nhiệm của sinh viên tự rút một cách máy móc |

Tên gọi trên giao diện chưa đủ để suy ra hậu quả. Cần mô tả bằng trạng thái sau xử lý, cách ghi kết quả, quyền học và nghĩa vụ tài chính.

## 3. Bộ dữ kiện và chính sách giả định

### 3.1. Bối cảnh đào tạo

Trường giả định **Minh Hòa**, mã cơ sở `MH`, tổ chức kỳ `2027-1`. Sinh viên `SV025` thuộc khóa `2025`, ngành Công nghệ thông tin, học theo chương trình `CT-CNTT-2025`, phiên bản `1.2`.

Chương trình của khóa quy định `DB101` là tiên quyết của `DB201`. Kết quả công nhận tín chỉ `ACR-025-01` đã được duyệt, ánh xạ tương đương `DB101` theo đúng chương trình này. Vì vậy, việc sinh viên được đăng ký `DB201` có căn cứ; không cần yêu cầu học lại `DB101` chỉ vì nguồn kết quả là công nhận tín chỉ.

Trong tình huống chính:

- `REG-2701-025` là lần đăng ký học lại `DB201`, 3 tín chỉ, vào lớp `DB201-01`.
- Sinh viên có 18 tín chỉ đăng ký đang hiệu lực, đã bao gồm 3 tín chỉ `DB201`.
- Không có học phần đồng thời bắt buộc phụ thuộc vào `DB201` trong các đăng ký hiện tại.
- Chưa có kết quả đánh giá chốt và sinh viên chưa tham dự lần thi nào gắn với `REG-2701-025`.
- Lớp `DB201-01` có sức chứa 40, hiện đủ 40 suất. Danh sách chờ có `SV031` đứng trước `SV044`.
- Sinh viên đã thanh toán toàn bộ 21.600.000 đồng học phí tín chỉ của 18 tín chỉ. Không xét phí khác trong ví dụ.

Các biến thể ở phần sau là những nhánh độc lập, không cộng dồn vào tình huống chính.

### 3.2. Quy định áp dụng cho cơ sở và kỳ học này

| Nội dung | Quy định giả định |
|---|---|
| Căn cứ học vụ | `MH-QCHV-2027.1`, áp dụng cho kỳ `2027-1` và nhóm sinh viên của tình huống |
| Giai đoạn hủy đăng ký | Từ `01/09/2027 00:00` đến trước `08/09/2027 00:00` |
| Giai đoạn rút thông thường | Từ `08/09/2027 00:00` đến trước `21/09/2027 00:00` |
| Múi giờ | `Asia/Ho_Chi_Minh`; hệ thống lưu thời điểm tuyệt đối và hiển thị theo múi giờ này |
| Mốc xét đúng hạn | Thời điểm máy chủ ghi nhận bền vững yêu cầu rút hợp lệ; không dùng giờ trên thiết bị của sinh viên |
| Cách duyệt thông thường | Tự động nếu thỏa toàn bộ điều kiện; trường hợp cần ngoại lệ phải đi theo thủ tục riêng |
| Khối lượng học tối thiểu | Sau rút còn ít nhất 14 tín chỉ đang hiệu lực trong kỳ; không tính danh sách chờ, lựa chọn nháp hoặc tín chỉ đã công nhận từ trước |
| Học phần đồng thời bắt buộc | Không cho phép để lại đăng ký mất điều kiện; có thể rút cả nhóm nếu nhóm sau rút thỏa các điều kiện khác |
| Điều kiện kết quả học tập | Không xử lý theo luồng rút thông thường nếu lần đăng ký đã có kết quả đánh giá chốt hoặc đã tham dự thi |
| Ghi nhận kết quả | Lần đăng ký được ghi `W`, không có tín chỉ tích lũy, không tham gia tính GPA |
| Theo dõi học lại | Lần đăng ký có `W` vẫn nằm trong lịch sử số lần đăng ký; không tự sinh một lần thi và không thay thế điểm không đạt ở lần trước |
| Căn cứ học phí | `MH-HP-2027.1`: học phí 1.200.000 đồng/tín chỉ; rút trong giai đoạn trên giữ lại 50% học phí của phần đã rút |
| Căn cứ danh sách chờ | `MH-DSC-2027.1`: ưu tiên người đủ điều kiện theo thứ tự danh sách; gửi lời mời giữ suất 30 phút, không tự động đăng ký |
| Mở suất sau rút | Trong ví dụ, đợt nhận bổ sung từ danh sách chờ còn mở; hệ thống phải kiểm tra lại điều này trước khi mời người kế tiếp |

Các khoảng thời gian có đầu bao gồm và cuối không bao gồm. Yêu cầu được ghi nhận đúng `21/09/2027 00:00` đã ngoài giai đoạn rút thông thường.

Ba loại phiên bản không thay thế nhau:

1. **Chương trình áp dụng cho khóa** dùng để đánh giá cấu trúc học phần, tiên quyết, tương đương và điều kiện đồng thời.
2. **Chính sách học vụ có hiệu lực** dùng để quyết định được rút hay không, theo thủ tục nào và ghi nhận kết quả ra sao.
3. **Chính sách học phí** dùng để tính phần nghĩa vụ giữ lại hoặc điều chỉnh.

Một chương trình mới được ban hành cho khóa `2027` không tự động thay chương trình `CT-CNTT-2025 v1.2` của `SV025`. Nếu có chuyển chương trình, cần căn cứ quyết định chuyển và thời điểm hiệu lực, không lấy phiên bản mới nhất trong danh mục để xét tất cả sinh viên.

## 4. Quyết định cho phép rút

### 4.1. Các điều kiện cần kiểm tra

| Nhóm kiểm tra | Câu hỏi nghiệp vụ | Kết quả khi không đạt trong bộ quy định giả định |
|---|---|---|
| Chủ thể và quyền thao tác | Sinh viên có sở hữu lần đăng ký này không? Người thao tác hộ có đúng thẩm quyền không? | Từ chối và không tiết lộ hồ sơ không thuộc phạm vi truy cập |
| Đích rút | Lần đăng ký có thuộc đúng cơ sở, kỳ học, lớp và đang hiệu lực không? | Không rút nhầm lần học trước, đăng ký nháp hoặc chỗ trong danh sách chờ |
| Thời hạn | Yêu cầu được máy chủ ghi nhận trong cửa sổ rút tương ứng không? | Chuyển hướng tới thủ tục phù hợp; không tự đổi ngày nhận |
| Tình trạng học tập | Có kết quả đã chốt hoặc đã dự thi trong lần đăng ký này chưa? | Chặn luồng thông thường, nêu rõ căn cứ |
| Tín chỉ còn lại | Tổng tín chỉ hiệu lực sau thay đổi có ít nhất 14 không? | Từ chối rút thông thường hoặc yêu cầu quyết định ngoại lệ riêng |
| Phụ thuộc chương trình | Có đăng ký đồng thời nào mất điều kiện nếu chỉ rút một học phần không? | Đề nghị nhóm rút hợp lệ hoặc từ chối |
| Quyết định khác | Có khóa xử lý hoặc quyết định học vụ nào thực sự hạn chế quyền rút không? | Áp đúng quy tắc của khóa đó; không mặc định mọi khóa công nợ đều cấm rút |
| Tính nhất quán | Đăng ký, tổng tín chỉ, lịch thi hoặc phụ thuộc có đổi kể từ lúc xem trước không? | Kiểm tra lại và yêu cầu xác nhận lại nếu hậu quả hiển thị đã thay đổi đáng kể |

Một kiểm tra không được đặt ra chỉ vì hệ thống đã có dữ liệu tương ứng. Ví dụ công nợ chỉ cấm rút nếu chính sách có quy định như vậy; không được suy từ quy tắc cấm **đăng ký mới** sang quy tắc cấm **rút**.

### 4.2. Xem trước không phải chấp nhận

Trước khi xác nhận, sinh viên cần thấy ít nhất:

- Mã và tên học phần, lớp học phần, kỳ học, mã lần đăng ký.
- Ký hiệu kết quả sẽ ghi nhận và ảnh hưởng tới tín chỉ, GPA, lịch sử học lại.
- Tổng tín chỉ trước và sau rút; các đăng ký phải xử lý cùng nếu có.
- Học phí giữ lại, mức giảm nghĩa vụ dự kiến và điều kiện xử lý tiền đã nộp.
- Cảnh báo về học phần phụ thuộc và việc không được tự động phục hồi suất nếu đổi ý.
- Hạn rút và thời điểm dự kiến có hiệu lực.

Kết quả xem trước chỉ có giá trị tham khảo tại thời điểm tính. Lúc xác nhận phải kiểm tra lại dữ liệu quyết định. Không thể dựa vào ảnh chụp màn hình xem trước để bỏ qua một kết quả thi vừa chốt hoặc một đăng ký đồng thời vừa phát sinh.

### 4.3. Trường hợp cần phê duyệt

Không nên buộc mọi cơ sở dùng một luồng phê duyệt. Nếu cơ sở yêu cầu duyệt, cần xác định thêm:

1. Đúng hạn được xét theo lúc gửi hợp lệ hay lúc được phê duyệt.
2. Đăng ký còn quyền học và chiếm suất trong lúc chờ hay không.
3. Người có quyền duyệt, thời hạn xử lý và cơ chế khi quá hạn.
4. Mốc tính phí, ngày hiệu lực học vụ và cách xử lý dữ liệu thay đổi trong khi chờ.

Chính sách của ví dụ dùng thời điểm nhận hợp lệ để xét hạn. Một yêu cầu đã được ghi nhận bền vững trước hạn có thể được xử lý kỹ thuật sau hạn; đây không phải quyền gửi muộn rồi xin ghi lùi thời điểm. Trường hợp ngoại lệ cần quyết định riêng, có phạm vi và căn cứ rõ ràng, không biến thành quyền bỏ qua mọi điều kiện.

## 5. Luồng nghiệp vụ và trạng thái

### 5.1. Luồng rút thông thường

```mermaid
flowchart TD
    A["Chọn đúng lần đăng ký"] --> B["Xem trước điều kiện và hậu quả"]
    B --> C["Xác nhận và lưu yêu cầu hợp lệ cùng mốc nhận"]
    C --> D{"Điều kiện tại điểm quyết định còn thỏa?"}
    D -->|Không| E["Từ chối có căn cứ; không thay đổi đăng ký"]
    D -->|Có| F["Lưu quyết định; đăng ký đã rút; giải phóng suất một lần"]
    F --> G["Điều chỉnh học phí và quyền học, quyền thi"]
    F --> H{"Đợt nhận từ danh sách chờ còn mở?"}
    H -->|Có| I["Kiểm tra lại người chờ và tạo giữ suất hợp lệ"]
    H -->|Không| J["Không tạo lời mời mới"]
    E --> K["Thông báo kết quả có căn cứ"]
    G --> K
    I --> K
    J --> K
    K --> L["Theo dõi và đối soát cập nhật liên hệ thống"]
```

Trong luồng tự động, bước ghi nhận và ra quyết định có thể xảy ra rất nhanh nhưng vẫn cần phân biệt về ý nghĩa. Một lỗi mạng ở phía sinh viên không đủ để kết luận yêu cầu chưa được xử lý.

### 5.2. Tách trạng thái yêu cầu khỏi trạng thái đăng ký

| Đối tượng | Trạng thái gợi ý | Ý nghĩa |
|---|---|---|
| Yêu cầu rút | Đã nhận | Có mã hồ sơ và mốc nhận đáng tin cậy, chưa khẳng định rút thành công |
| Yêu cầu rút | Chờ duyệt | Chỉ dùng nếu quy trình của trường cần duyệt |
| Yêu cầu rút | Được chấp nhận | Quyết định rút đã được ghi nhận chính thức |
| Yêu cầu rút | Bị từ chối | Không tạo thay đổi học vụ, có lý do cụ thể |
| Yêu cầu rút | Đã hủy yêu cầu | Người có quyền dừng yêu cầu trước khi có quyết định, nếu chính sách cho phép |
| Lần đăng ký | Đang hiệu lực | Còn quyền học, chiếm suất và được tính trong tải học theo quy định |
| Lần đăng ký | Đã rút | Không còn hiệu lực học; giữ lịch sử và liên kết quyết định rút |
| Điều chỉnh học phí | Chờ ghi sổ / Đã ghi sổ / Cần đối soát | Tiến độ tài chính độc lập với kết quả quyết định học vụ |

Với quy trình có chờ duyệt, nếu chính sách quy định đăng ký vẫn hiệu lực thì tổng tín chỉ và số suất vẫn phải tính đăng ký đó cho tới khi quyết định rút có hiệu lực. Không được giải phóng suất ngay ở lúc bấm **Gửi yêu cầu** rồi lại cần thu hồi suất từ sinh viên khác khi yêu cầu bị từ chối.

Sau khi đã chấp nhận rút, thao tác **Hủy yêu cầu** không còn mang nghĩa khôi phục đăng ký. Muốn học lại lớp cần một nghiệp vụ phục hồi hoặc đăng ký mới theo quy định, kiểm tra lại suất và điều kiện. Không sửa ngược trạng thái một cách im lặng.

## 6. Hậu quả phải được xử lý đúng phạm vi

### 6.1. Chương trình, tiên quyết và công nhận tín chỉ

Rút `DB201` không làm mất quyết định công nhận `DB101`. Nhưng sau rút, sinh viên chưa hoàn thành `DB201`, nên không được coi là đã tích lũy học phần này khi xét học phần tiếp theo hoặc xét tốt nghiệp.

Nếu một đăng ký tương lai đang tạm chấp nhận điều kiện “đang học `DB201`”, quyết định rút là căn cứ để đánh giá lại đăng ký phụ thuộc đó. Cần quy định rõ nó sẽ chuyển chờ điều kiện, bị chặn xác nhận hay phải xin duyệt. Không mặc định âm thầm rút tất cả học phần tương lai, và không để một đăng ký chắc chắn mất điều kiện vẫn hiện là hoàn toàn hợp lệ.

Điều kiện tương đương phải gắn với chương trình của khóa. Hai học phần có tên gần giống nhau chưa đủ để coi là thay thế; một tín chỉ công nhận cho chương trình khác cũng chưa chắc thỏa tiên quyết của chương trình hiện tại.

### 6.2. Lịch học và quyền tham gia

- Gỡ quyền tham gia tương lai của đúng lần đăng ký trên danh sách lớp, LMS, điểm danh và nhóm thực hành liên quan.
- Giữ lịch sử điểm danh, bài nộp và hoạt động đã có; không biến “đã rút” thành “chưa từng học”.
- Không xóa lịch của sinh viên khác trong cùng lớp hoặc các lớp còn hiệu lực của chính sinh viên.
- Khi hiển thị lịch cá nhân, có thể ẩn các buổi tương lai hoặc đánh dấu đã rút; thông tin lịch sử vẫn phải truy vết được theo quyền.

Rút một lớp thường làm giảm xung đột lịch, nhưng việc **phục hồi**, **đổi lớp** hoặc **đăng ký từ danh sách chờ** có thể tạo xung đột mới. Không được dùng kết quả kiểm tra lịch cũ của lần đăng ký đã rút để đảm bảo một đăng ký mới là hợp lệ.

### 6.3. Thi, điểm, học lại và phúc khảo

Các quyền dự thi tương lai phát sinh từ lần đăng ký đã rút phải được thu hồi hoặc chuyển trạng thái phù hợp. Một dòng đăng ký dự thi nháp không phải một lần đã dự thi; ngược lại, một lần thi thực sự đã diễn ra không được xóa để làm hồ sơ đủ điều kiện rút.

Trong ví dụ, `W` không tính vào GPA và không tích lũy tín chỉ. Nếu sinh viên đang học lại, `W` của lần mới không thay thế điểm không đạt của lần trước. Quy tắc chọn kết quả khi học lại phải được xét riêng theo phiên bản chính sách tương ứng.

Phúc khảo của một lần thi thuộc lần đăng ký cũ tiếp tục gắn với hồ sơ cũ. Rút lần đăng ký mới không mặc nhiên hủy đơn phúc khảo cũ. Nếu kết quả phúc khảo làm sinh viên đã đạt học phần, cần đánh giá lại nhu cầu học lại hoặc đăng ký tương lai theo một quyết định có dấu vết; không suy rằng mọi hiệu lực sẽ tự cập nhật chỉ từ mã học phần trùng nhau.

### 6.4. Học phí và tiền đã thanh toán

Với tình huống chính:

| Đại lượng | Phép tính | Kết quả |
|---|---|---:|
| Học phí tín chỉ trước rút | 18 × 1.200.000 | 21.600.000 đồng |
| Học phí gốc của học phần rút | 3 × 1.200.000 | 3.600.000 đồng |
| Phần giữ lại theo chính sách | 3.600.000 × 50% | 1.800.000 đồng |
| Phần giảm nghĩa vụ | 3.600.000 − 1.800.000 | 1.800.000 đồng |
| Học phí 15 tín chỉ còn học | 15 × 1.200.000 | 18.000.000 đồng |
| Tổng nghĩa vụ sau rút | 18.000.000 + 1.800.000 | 19.800.000 đồng |

Sinh viên đã nộp 21.600.000 đồng nên có khoản nộp thừa 1.800.000 đồng trong phạm vi ví dụ. **Giảm nghĩa vụ không đồng nghĩa tiền đã được chuyển trả.** Khoản này có thể chờ hoàn, được bù trừ hoặc xử lý theo quy trình tài chính được cơ sở cho phép.

Nếu cùng tình huống nhưng sinh viên chưa thanh toán thì chỉ giảm khoản phải thu, không phát sinh việc hoàn tiền đã nộp. Cần tách rõ số tiền phải thu, đã thu, giảm nghĩa vụ, số dư có và số tiền thực hoàn để không hoàn nhầm hoặc tính giảm hai lần.

Không sửa mất dòng thu ban đầu. Lập điều chỉnh liên kết quyết định rút, dòng học phí nguồn và phiên bản chính sách. Nếu có học bổng, miễn giảm hoặc người tài trợ, cần quy tắc phân bổ riêng; không mặc định số dư thuộc toàn bộ về sinh viên.

## 7. Suất lớp, danh sách chờ và xử lý đồng thời

### 7.1. Một suất được trả về không có nghĩa ai bấm nhanh cũng được nhận

Khi quyết định rút `REG-2701-025` có hiệu lực, số đăng ký đang hiệu lực ở `DB201-01` giảm từ 40 xuống 39. Nếu đợt nhận từ danh sách chờ vẫn mở, hệ thống kiểm tra `SV031` theo chính sách hiện hành, gồm:

- Điều kiện tiên quyết theo chương trình của khóa `SV031`.
- Tín chỉ tối đa và các hạn chế đăng ký đang áp dụng.
- Trùng lịch với đăng ký đang hiệu lực của `SV031`.
- Trạng thái còn nhu cầu, thứ tự và quyền ưu tiên trong danh sách chờ.

Nếu đủ điều kiện, lời mời giữ suất trong 30 phút được tạo cho `SV031`. Lúc này có **39 đăng ký hiệu lực + 1 giữ suất = 40 suất đã phân bổ**. Không được đồng thời cho `SV044` hoặc một yêu cầu đăng ký trực tiếp chiếm chính suất đó.

Nếu `SV031` hết hạn hoặc từ chối, giữ suất được giải phóng rồi mới xét người kế tiếp. Tại lúc chấp nhận lời mời cần kiểm tra lại điều kiện có thể thay đổi, chẳng hạn sinh viên vừa đăng ký lớp khác trùng lịch. Nếu đợt nhận bổ sung đã đóng, việc rút vẫn hợp lệ nhưng không phát sinh lời mời mới.

### 7.2. Những bất biến cần giữ

```text
Số đăng ký hiệu lực + số giữ suất còn hiệu lực <= sức chứa có thể phân bổ

Một lần đăng ký chỉ có tối đa một quyết định rút đang có hiệu lực.

Một quyết định rút chỉ giảm suất và phát sinh mỗi điều chỉnh nguồn một lần.

Tổng tín chỉ dùng xét điều kiện phải phản ánh toàn bộ thay đổi cùng lúc.
```

Một số xung đột điển hình:

| Xung đột | Nguy cơ | Kết quả nghiệp vụ cần bảo đảm |
|---|---|---|
| Sinh viên nhấn xác nhận hai lần do mạng chậm | Giảm sĩ số, giảm học phí hai lần | Trả cùng kết quả cho cùng thao tác; không tạo quyết định hiệu lực thứ hai |
| Hai yêu cầu khác nhau cùng rút một lần đăng ký | Cả hai đều tưởng đăng ký còn hiệu lực | Chỉ một yêu cầu tạo thay đổi; yêu cầu còn lại trả trạng thái hiện tại có căn cứ |
| Hai yêu cầu đồng thời rút hai học phần 3 tín chỉ khi sinh viên có 18 tín chỉ | Mỗi yêu cầu thấy còn 15, nhưng cộng lại chỉ còn 12 | Kiểm tra tải học theo sinh viên và kỳ tại điểm quyết định; chỉ chấp nhận tập thay đổi thỏa tối thiểu 14 |
| Rút học phần nền trong lúc đăng ký học phần đồng thời phụ thuộc | Cả hai thao tác đều dựa trên ảnh chụp cũ | Kết quả cuối không được để lại đăng ký mất điều kiện mà không có trạng thái xử lý phù hợp |
| Rút trong lúc kết quả thi được chốt | Đã thi nhưng vẫn nhận `W` qua luồng không cho phép | Quyết định rút và chốt kết quả phải cùng tôn trọng thứ tự hiệu lực, không ghi đè nhau |
| Giải phóng suất trong lúc người khác đăng ký | Vượt sức chứa hoặc vượt danh sách chờ | Cấp đúng một quyền chiếm suất theo chính sách ưu tiên |

Các bất biến trên là yêu cầu nghiệp vụ. Cách bảo đảm có thể tùy kiến trúc, nhưng chỉ tắt nút trên giao diện không đủ.

## 8. Dữ liệu quyết định và theo dõi liên hệ thống

### 8.1. Dấu vết tối thiểu

Một quyết định rút cần liên kết được:

- Cơ sở đào tạo, sinh viên, kỳ học, học phần, lớp học phần và mã lần đăng ký.
- Chương trình áp dụng cho khóa, phiên bản, quyết định chuyển chương trình nếu có.
- Mã yêu cầu và khóa nhận diện thao tác gửi lại; người thao tác, người duyệt nếu có.
- Thời điểm nhận hợp lệ, thời điểm quyết định, ngày giờ hiệu lực và múi giờ áp dụng.
- Phiên bản chính sách học vụ, học phí, danh sách chờ đã dùng cho từng quyết định tương ứng.
- Tín chỉ trước/sau, các phụ thuộc đã kiểm tra, kết quả kiểm tra và lý do chấp nhận hoặc từ chối.
- Ký hiệu kết quả, điều chỉnh học phí, suất được giải phóng và trạng thái cập nhật các hệ thống liên quan.
- Căn cứ và người phê duyệt nếu là ngoại lệ, thay vì chỉ ghi một cờ “bỏ qua kiểm tra”.

Không cần sao chép toàn bộ hồ sơ cá nhân vào sự kiện rút. Chỉ lưu dữ liệu cần để xử lý và kiểm chứng, cho phép tra cứu bản gốc theo quyền. Lý do rút tự do có thể chứa thông tin nhạy cảm, không nên xuất hiện trong danh sách lớp hoặc thông báo cho người đang chờ suất.

### 8.2. Thành công học vụ và hoàn tất mọi cập nhật là hai mốc khác nhau

Quyết định rút, trạng thái lần đăng ký và số suất phải nhất quán tại nguồn quản lý chính thức. Các hệ thống như LMS, tài chính hoặc thông báo có thể cập nhật sau.

Ví dụ quyết định rút đã có hiệu lực nhưng kết nối tài chính lỗi:

1. Không tự chuyển đăng ký về đang học chỉ để “đồng bộ” với lỗi tài chính.
2. Giữ điều chỉnh tài chính ở trạng thái chờ hoặc cần đối soát, liên kết cùng mã quyết định.
3. Thử lại có khả năng chống xử lý trùng; không phát sinh khoản giảm lần hai.
4. Hiển thị trung thực: **Đã rút học phần; điều chỉnh học phí đang xử lý**.
5. Đối soát và chuyển xử lý thủ công khi vượt ngưỡng thời gian của cơ sở.

Ngược lại, chỉ tạo một thông báo “đã gửi yêu cầu” không được làm giao diện hiện “đã rút”. Khi sinh viên không nhận được phản hồi do mất mạng, lần tra cứu sau phải trả được quyết định đã lưu thay vì buộc gửi lại như một nghiệp vụ mới.

## Sản phẩm mẫu: hồ sơ quyết định rút đầu-cuối

### Đầu vào và diễn tiến

Tiếp tục đúng tình huống Minh Hòa: `SV025`, `REG-2701-025`, `DB201-01`, kỳ `2027-1`, chương trình `CT-CNTT-2025 v1.2`; chưa thi, chưa chốt kết quả, không có phụ thuộc đồng thời. Sinh viên xem trước hậu quả, xác nhận; máy chủ lưu yêu cầu `WD-2701-025` lúc `15/09/2027 10:00:00`, múi giờ `Asia/Ho_Chi_Minh`. Giả định các điều kiện không thay đổi giữa lúc nhận và quyết định; quyết định và hiệu lực được lưu lúc `10:00:02`, đối soát nhánh thành công hoàn tất lúc `10:00:05` cùng ngày. Khi suất được trả về, `SV031` vẫn đứng đầu và thỏa tiên quyết, tải học, lịch học theo hồ sơ của chính mình.

Nguồn quản lý học vụ ghi quyết định có hiệu lực trước khi gửi các tác vụ cập nhật liên quan. Sau đó tài chính ghi điều chỉnh, LMS thu hồi quyền tham gia tương lai và hệ thống danh sách chờ cấp một lời mời 30 phút cho `SV031`. Cuối cùng đối soát đủ các trạng thái, không lấy việc gửi được thông báo làm bằng chứng thay cho kết quả lưu tại nguồn.

### Phiếu kết quả và tiêu chí chấp nhận

Đây là sản phẩm nghiệp vụ hoàn chỉnh của nhánh thành công; các mã bổ sung chỉ dùng nhận diện hồ sơ giả định, không phải quy ước bắt buộc cho hệ thống thực tế.

| Trường trên phiếu quyết định | Giá trị đầu ra |
|---|---|
| Yêu cầu, chủ thể, đích rút | `WD-2701-025`; `MH / SV025 / 2027-1 / DB201 / DB201-01 / REG-2701-025` |
| Căn cứ | Khóa `2025`, `CT-CNTT-2025 v1.2`; `MH-QCHV-2027.1`; `MH-HP-2027.1` |
| Mốc thời gian | Nhận hợp lệ `15/09/2027 10:00:00`; quyết định và hiệu lực `15/09/2027 10:00:02`; đối soát hoàn tất `15/09/2027 10:00:05`; tất cả theo `Asia/Ho_Chi_Minh` |
| Kiểm tra và quyết định | Đúng hạn; đúng chủ thể; chưa thi/chốt điểm; `18 − 3 = 15 ≥ 14`; không còn phụ thuộc bị mất điều kiện; **chấp nhận** |
| Lần đăng ký và kết quả | `REG-2701-025` đã rút, ký hiệu `W`; không tích lũy 3 tín chỉ, không tính GPA theo chính sách giả định |
| Quyền và lịch sử | Thu hồi quyền học và quyền thi tương lai của lần này; giữ hoạt động đã diễn ra, lần học không đạt `2026-2`, mọi lần thi cũ, phúc khảo cũ và `ACR-025-01` |
| Nghĩa vụ và tiền | Giữ 1.800.000 đồng phí phần rút; giảm nghĩa vụ 1.800.000 đồng; tổng nghĩa vụ 19.800.000 đồng; đã nộp 21.600.000 đồng; số dư có 1.800.000 đồng; chưa có căn cứ ghi đã hoàn tiền |
| Suất lớp và danh sách chờ | Đăng ký hiệu lực `40 → 39`; một giữ suất cho `SV031` theo `MH-DSC-2027.1`, từ `15/09/2027 10:00:05` đến trước `10:30:05` cùng ngày; tổng phân bổ vẫn là `39 + 1 = 40` |
| Trạng thái kết thúc | Quyết định học vụ đã hiệu lực; điều chỉnh đã ghi sổ; quyền tham gia tương lai đã cập nhật; lời mời đang hiệu lực, chưa phải đăng ký của `SV031` |
| Thông điệp sinh viên | “Đã rút DB201-01. Còn 15 tín chỉ. Nghĩa vụ giảm 1.800.000 đồng; khoản nộp thừa chờ xử lý theo quy trình tài chính.” |

| Mã | Given – When – Then cần nghiệm thu |
|---|---|
| AC-01 | **Given** bộ đầu vào trên; **When** xác nhận và mọi kiểm tra còn đạt; **Then** có một quyết định hiệu lực, một lần giải phóng suất và một điều chỉnh nguồn, kết quả khớp phiếu. |
| AC-02 | **Given** cùng thao tác đã thành công; **When** sinh viên gửi lại do mất phản hồi; **Then** trả quyết định đã lưu và tiến độ hiện tại, không tạo thêm `W`, suất trống hay giảm phí. |
| AC-03 | **Given** quyết định học vụ đã hiệu lực; **When** tài chính tạm lỗi; **Then** giữ kết quả rút, đánh dấu điều chỉnh chờ xử lý, thông báo đúng phần chưa xong và thử lại không trùng. |
| AC-04 | **Given** hồ sơ tương tự nhưng mốc nhận là `21/09/2027 00:00`; **When** xét rút thông thường; **Then** từ chối vì ngoài cửa sổ, giữ đăng ký và nghĩa vụ hiện có; không ghi lùi ngày. |

### Vì sao thiết kế như vậy và xử lý biên

1. **Gắn quyết định với lần đăng ký thay vì chỉ mã học phần:** cùng `DB201` có nhiều lần học. Cách này giữ nguyên lần thi, phúc khảo và điểm cũ, tránh xóa nhầm lịch sử khi học lại.
2. **Lưu căn cứ chương trình và từng chính sách:** chương trình khóa `2025` quyết định tiên quyết, chính sách học vụ quyết định quyền rút, chính sách phí quyết định số tiền. Gộp thành một “phiên bản mới nhất” sẽ không giải thích được quyết định khi quy chế thay đổi.
3. **Tách hiệu lực học vụ khỏi hoàn tất tài chính:** lỗi ghi sổ không tạo lại quyền học đã chấm dứt. Liên kết cùng quyết định cho phép đối soát và xử lý lại mà không giảm phí hai lần.
4. **Tính giữ suất như một phân bổ có hạn:** suất vừa trả đã dành cho `SV031` không còn là suất trống cho `SV044`. Khi hết hạn hoặc từ chối, mới giải phóng giữ suất và xét tiếp theo chính sách.

Nhánh biên không được suy rộng: nếu `SV031` phát sinh lớp trùng lịch trước lúc chấp nhận, phải kiểm tra lại và không cấp đăng ký vi phạm; cách giữ vị trí hay chuyển người tiếp theo cần quy tắc danh sách chờ được phê duyệt. Nếu chưa xác định quy tắc này thì đánh dấu cần hoàn thiện chính sách, không tự động vượt hàng. Nhánh AC-03 chỉ kết thúc khi điều chỉnh đã được đối soát; trong lúc chờ, không được báo “mọi cập nhật đã hoàn tất”.

## 9. Các ca kiểm chứng có kết quả mong đợi

Mỗi ca dưới đây bắt đầu độc lập từ dữ kiện được nêu, không cộng hiệu ứng của các ca trước.

| Ca | Dữ kiện bổ sung hoặc thay đổi | Kết quả mong đợi |
|---|---|---|
| Rút hợp lệ | Tình huống chính, yêu cầu được nhận `15/09/2027 10:00` | Chấp nhận; còn 15 tín chỉ; `W`; giảm nghĩa vụ 1.800.000 đồng; suất lớp được xử lý theo danh sách chờ |
| Đúng mốc cuối | Máy chủ nhận hợp lệ `21/09/2027 00:00` | Không nhận theo luồng rút thông thường; không dùng giờ bấm trên thiết bị để ghi lùi |
| Nhận trước, xử lý sau | Đã lưu yêu cầu hợp lệ `20/09/2027 23:59:59`, xử lý `21/09/2027 00:00:02`; điều kiện khác không đổi | Được xét theo mốc nhận hợp lệ của chính sách; lưu riêng cả hai thời điểm |
| Dưới tín chỉ tối thiểu | Sinh viên có 16 tín chỉ, muốn rút học phần 3 tín chỉ | Sau rút còn 13, không đủ 14; không chấp nhận luồng thông thường |
| Học phần đồng thời | Có thêm đăng ký thực hành 1 tín chỉ, bắt buộc học cùng `DB201`; tổng ban đầu vẫn là 18 | Rút riêng `DB201` không hợp lệ. Nếu sinh viên xác nhận rút cả nhóm 4 tín chỉ, còn 14, có thể chấp nhận khi các điều kiện khác đều đạt |
| Đã dự thi | Có lần dự thi đã diễn ra thuộc `REG-2701-025` | Chặn luồng rút thông thường theo chính sách giả định; không xóa lần thi |
| Học lại | Lần cũ không đạt; lần mới đủ điều kiện rút | Lần mới ghi `W`; điểm không đạt cũ và các lần thi cũ còn nguyên |
| Công nhận tín chỉ | `DB101` đã được công nhận đúng chương trình | Không hủy công nhận do rút `DB201`; không gắn `W` thành kết quả của `DB101` |
| Người chờ trùng lịch | `SV031` có lớp đang hiệu lực trùng lịch `DB201-01` tại lúc xét mời | Không tự đăng ký. Xử lý bỏ qua, giữ vị trí hay yêu cầu đổi lịch theo chính sách danh sách chờ đã xác định, rồi mới xét người tiếp theo đúng quy tắc |
| Gửi lặp | Cùng thao tác xác nhận được gửi ba lần | Chỉ một quyết định hiệu lực, một lần giải phóng suất và một điều chỉnh nghĩa vụ |
| Tài chính tạm lỗi | Rút đã có hiệu lực, ghi sổ điều chỉnh chưa thành công | Giữ kết quả học vụ; báo điều chỉnh chờ xử lý; thử lại không trùng bút toán |
| Phúc khảo lần trước | Đơn phúc khảo đang mở thuộc lần học `2026-2` | Không hủy đơn do rút lần học `2027-1`; kết quả phúc khảo được xử lý theo hồ sơ nguồn |

Đối với ca trùng lịch của người chờ, bộ chính sách rút chỉ xác định rằng không được cấp đăng ký vi phạm lịch. Cách giữ vị trí hay chuyển người kế tiếp là chi tiết phải hoàn thiện trong chính sách danh sách chờ trước khi vận hành; không tự suy ra từ thứ tự danh sách.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dựa vào nút còn sáng hoặc giờ bấm trên thiết bị để xét hạn | Tin dữ liệu giao diện; nhận ngoài hạn vẫn có thể được chấp nhận sai | Xét mốc máy chủ đã lưu yêu cầu hợp lệ; phân biệt giờ nhận và giờ quyết định. Nhận đúng `21/09/2027 00:00` phải bị chặn theo ví dụ. |
| Gán cùng hạn rút cho mọi lớp trong kỳ | Lấy kỳ học thay cho lịch lớp; lớp ngắn hạn bị áp sai cửa sổ | Xác định lịch áp dụng cho đúng lớp và phiên bản chính sách, nêu rõ đầu bao gồm/cuối không bao gồm và múi giờ. |
| Dùng chương trình khóa mới cho sinh viên khóa cũ | Chọn bản mới nhất thay vì bản áp dụng; kiểm tra sai tiên quyết và đồng thời | Tra `CT-CNTT-2025 v1.2` của `SV025`, chỉ đổi khi có quyết định chuyển hợp lệ; lưu riêng căn cứ học vụ và phí. |
| Xóa dòng đăng ký khi rút | Coi rút là chưa từng học; mất lịch sử học lại, lần thi và căn cứ điều chỉnh học phí | Chuyển đúng lần đăng ký sang đã rút, liên kết quyết định; giữ lần học trước và bút toán gốc. |
| Coi `W` là điểm không đạt hoặc mặc định không tính GPA ở mọi cơ sở | Áp ký hiệu mà không tra chính sách; làm sai GPA, tích lũy và thống kê số lần học | Đặc tả riêng ý nghĩa `W`, tín chỉ, GPA và số lần đăng ký. Trong ví dụ, `W` không thay điểm không đạt cũ và không tạo lần thi. |
| Thông báo “đã hoàn tiền” ngay khi giảm nghĩa vụ | Gộp phải thu, đã thu và thực hoàn; có thể trả tiền chưa thu hoặc hoàn hai lần | Lập điều chỉnh liên kết dòng phí nguồn; chỉ ghi đã hoàn khi có giao dịch hoàn. Nếu chưa thu, chỉ giảm khoản phải thu. |
| Giải phóng suất khi mới gửi hồ sơ hoặc bỏ qua giữ suất còn hiệu lực | Nhầm trạng thái yêu cầu với hiệu lực rút và nhầm suất giữ với suất trống; gây vượt sức chứa | Chỉ giải phóng khi quyết định có hiệu lực; tính cả giữ suất. `39` đăng ký và `1` giữ suất trong lớp `40` chỗ không còn chỗ cho người khác. |
| Tự đăng ký người đầu danh sách chờ | Bỏ kiểm tra hồ sơ hiện tại của người chờ; có thể vi phạm tiên quyết hoặc trùng lịch | Kiểm tra chương trình, tải học, lịch, thứ tự và đợt nhận; gửi lời mời theo chính sách, kiểm tra lại điều kiện khi chấp nhận. |
| Duyệt từng yêu cầu rút theo cùng ảnh chụp cũ | Không bảo vệ tải học và quan hệ đồng thời ở điểm quyết định; hai yêu cầu đều thấy đủ nhưng tổng còn `12 < 14` | Xét trạng thái cuối theo sinh viên/kỳ và cả nhóm phụ thuộc; không chấp nhận tập thay đổi vi phạm tối thiểu hoặc để lại học phần mất điều kiện. |
| Đảo đăng ký về đang học vì tài chính chưa cập nhật | Gộp kết quả học vụ với tiến độ liên hệ thống; quyền học và suất đã cấp có thể bị đảo sai | Giữ quyết định đã hiệu lực; để điều chỉnh chờ/đối soát, thử lại không trùng và thông báo rõ phần đang xử lý. |
| Hủy phúc khảo cũ hoặc công nhận tín chỉ vì trùng mã học phần | Chỉ nối theo mã học phần, không theo hồ sơ nguồn; xâm phạm kết quả của lần học khác | Giữ phúc khảo theo lần thi/lần đăng ký cũ và công nhận theo quyết định nguồn; đánh giá lại nhu cầu học sau kết quả mới bằng quyết định có dấu vết. |

## Bài thực hành

Bốn bài độc lập, tăng dần từ tính hậu quả đến kiểm chứng đồng thời và thiết kế nhóm rút. Dùng đơn giá, tỷ lệ giữ phí và ngưỡng tải học của Minh Hòa; không cộng hiệu ứng giữa các bài. Trừ dữ kiện khác được nêu, các điều kiện về quyền thao tác, thời hạn, thi và kết quả chốt đều đạt.

### Bài 1 — Nhánh A: rút sát ngưỡng tín chỉ tối thiểu

**Đầu vào:** Sinh viên có 17 tín chỉ đang hiệu lực, trong đó `DB201` có 3 tín chỉ; đã thanh toán 20.400.000 đồng. Yêu cầu được nhận hợp lệ ngày `12/09/2027`, không có điều kiện đồng thời. Lần học cũ không đạt và quyết định công nhận `DB101` vẫn tồn tại.

**Đầu ra:** Lập phiếu ngắn gồm quyết định, tín chỉ sau rút, tổng nghĩa vụ, số dư có, trạng thái tiền hoàn, bản ghi thay đổi/lịch sử giữ nguyên và một thông điệp cho sinh viên.

### Bài 2 — Nhánh B: hai yêu cầu cùng dùng một tải học

**Đầu vào:** Sinh viên có 18 tín chỉ; hai yêu cầu rút hai học phần độc lập, mỗi học phần 3 tín chỉ, được nhận đồng thời trong hạn. Mỗi yêu cầu đều xem trước rằng sau rút còn 15. Không có quyết định ngoại lệ về tải học; chưa có thông tin đã thanh toán.

**Đầu ra:** Nêu tập kết quả được phép, tổng tín chỉ cuối và cách xét yêu cầu xử lý sau; chỉ ra điều không thể kết luận về yêu cầu “thắng”. Tính mức giảm nghĩa vụ hợp lệ, phân biệt phần chưa đủ dữ kiện về tiền; viết một điều kiện nghiệm thu ngăn hai yêu cầu cùng được chấp nhận.

### Bài 3 — Nhánh C: gửi lặp sau hiệu lực học vụ

**Đầu vào:** Từ 18 tín chỉ, quyết định rút `DB201` đã có hiệu lực, còn 15 tín chỉ; điều chỉnh học phí đang chờ xử lý. Sinh viên bấm lại vì chưa thấy học phí giảm. Lớp hiện có 39 đăng ký hiệu lực và một lời mời giữ suất cuối còn hiệu lực cho sinh viên khác. Sinh viên rút nay muốn quay lại lớp.

**Đầu ra:** Viết phản hồi gửi lặp, trạng thái học vụ/tài chính cần giữ, số lần giảm nghĩa vụ và giải phóng suất được phép; xác định có thể tự khôi phục hay không và những kiểm tra cần làm nếu có thủ tục phục hồi.

### Bài 4 — Thiết kế nhóm rút có học phần đồng thời

**Đầu vào:** Sinh viên có 18 tín chỉ, gồm `DB201` 3 tín chỉ và học phần thực hành `DB201P` 1 tín chỉ, tổ chức tại lớp `DB201-TH`, bắt buộc học đồng thời với `DB201`. Sinh viên đã nộp 21.600.000 đồng; đề nghị rút riêng `DB201` ngày `15/09/2027`, sau đó đồng ý rút cả hai. Hai lần đăng ký đều chưa thi, chưa chốt kết quả, không có phụ thuộc khác. Cả hai học phần dùng cùng đơn giá và tỷ lệ giữ phí đã nêu; lần học cũ của `DB201` có đơn phúc khảo đang mở.

**Đầu ra:** Lập hai dòng quyết định cho rút riêng/rút nhóm, tính tín chỉ và học phí sau rút nhóm. Viết ba tiêu chí Given–When–Then để bảo vệ tính toàn vẹn nhóm, lịch sử phúc khảo và việc không thay đổi hồ sơ nếu nhóm rút không được chấp nhận.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1 — Nhánh A:** Rút hợp lệ vì còn `17 − 3 = 14` tín chỉ, đúng ngưỡng. Học phí phần tiếp tục học là `14 × 1.200.000 = 16.800.000` đồng; giữ lại `1.800.000` đồng phần rút, nên nghĩa vụ còn `18.600.000` đồng. So với đã nộp `20.400.000` đồng, số dư có là `1.800.000` đồng; chưa thể nói đã hoàn tiền khi chưa có giao dịch hoàn. Ghi đúng lần đăng ký đã rút và `W`, điều chỉnh phí và suất một lần; không xóa lần học trước, công nhận tín chỉ hoặc hoạt động đã diễn ra. Thông điệp: “Đã rút DB201; còn 14 tín chỉ. Nghĩa vụ giảm 1.800.000 đồng; khoản nộp thừa chờ xử lý theo quy trình tài chính.”

**Bài 2 — Nhánh B:** Khi các điều kiện khác giữ nguyên, có thể chấp nhận một yêu cầu, còn 15 tín chỉ; không thể chấp nhận cả hai vì còn 12. Thứ tự quyết định phải theo cơ chế tiếp nhận của hệ thống, không suy rằng yêu cầu người dùng nhìn thấy trước luôn thắng. Yêu cầu xử lý sau xét lại tải học mới; muốn rút cả hai phải theo thủ tục riêng có thẩm quyền, không chia nhỏ để vượt điều kiện. Giảm nghĩa vụ cho một học phần là `3 × 1.200.000 × 50% = 1.800.000` đồng; không đủ dữ kiện xác định số dư có hoặc hoàn tiền. Tiêu chí: Given tải học 18, When hai yêu cầu 3 tín chỉ được xử lý đồng thời, Then chỉ tập thay đổi để lại ít nhất 14 tín chỉ được chấp nhận, không phát sinh điều chỉnh cho yêu cầu bị từ chối.

**Bài 3 — Nhánh C:** Trả kết quả đã lưu: “Đã rút DB201; còn 15 tín chỉ. Điều chỉnh học phí đang xử lý.” Giữ `W`, không giảm nghĩa vụ hoặc giải phóng suất lần hai; tổng cho quyết định này vẫn là một lần giảm 1.800.000 đồng và một lần trả suất. Không thu hồi giữ suất đã cấp hợp lệ cho người khác; `39 + 1 = 40` nên không có suất trống để tự khôi phục. Nếu có thủ tục phục hồi/đăng ký mới, phải kiểm tra lại chính sách, hạn, suất và thứ tự ưu tiên, chương trình, tiên quyết, tải học, lịch học và trạng thái thi; gửi lặp không phải yêu cầu phục hồi được chấp nhận.

**Bài 4:** Rút riêng `DB201` bị chặn vì để `DB201-TH` mất điều kiện; tổng 15 tín chỉ trên lý thuyết chưa đủ làm quyết định hợp lệ, thực tế vẫn giữ 18. Rút cả nhóm 4 tín chỉ có thể được chấp nhận sau xác nhận và kiểm tra lại, còn `18 − 4 = 14`. Học phí phần tiếp tục học `14 × 1.200.000 = 16.800.000` đồng; giữ phí nhóm `4 × 1.200.000 × 50% = 2.400.000` đồng; nghĩa vụ còn `19.200.000` đồng, số dư có `2.400.000` đồng, chưa kết luận đã hoàn. Cả hai lần đăng ký chuyển đã rút, mỗi điều chỉnh nguồn và mỗi suất chỉ xử lý một lần.

- **Tiêu chí 1:** Given quan hệ đồng thời và xác nhận rút nhóm, When nhóm được xét chấp nhận, Then kết quả chính thức phải áp dụng cho cả nhóm và còn 14 tín chỉ, không để chỉ `DB201` đã rút còn thực hành đang hợp lệ.
- **Tiêu chí 2:** Given phúc khảo thuộc lần học cũ, When rút nhóm lần hiện tại, Then đơn và lần thi cũ còn nguyên vì khác hồ sơ nguồn; kết quả phúc khảo mới được đánh giá bằng quy trình riêng.
- **Tiêu chí 3:** Given một điều kiện của nhóm không đạt trước quyết định, When từ chối nhóm, Then cả hai đăng ký và nghĩa vụ học phí hiện hành không đổi; chỉ lưu yêu cầu bị từ chối cùng lý do, không trả suất riêng lẻ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chỉ mã `DB201` và kỳ học chưa đủ để xác định bản ghi cần rút?
2. Có thể suy ý nghĩa GPA và số lần học của ký hiệu `W` từ tên ký hiệu mà không tra chính sách không?
3. Vì sao yêu cầu nhận bền vững trước hạn nhưng xử lý sau hạn có thể hợp lệ, còn giờ bấm trước hạn trên thiết bị chưa đủ?
4. Vì sao công nhận `DB101` có thể thỏa tiên quyết `DB201` nhưng không được cộng vào tải học tối thiểu 14 tín chỉ của kỳ theo ví dụ?
5. Nếu lúc xem trước không có học phần đồng thời phụ thuộc nhưng lúc xác nhận đã phát sinh, cần xử lý thế nào và vì sao?
6. Rút lần học lại hiện tại có hủy đơn phúc khảo của lần thi cũ không? Nếu phúc khảo làm kết quả cũ thành đạt, điều gì cần đánh giá lại?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Chưa đủ.** Một sinh viên có thể có nhiều lần đăng ký, lớp hoặc lần học lại liên quan cùng học phần. Phải xác định sinh viên, cơ sở, lớp, kỳ và mã lần đăng ký có hiệu lực để không đổi nhầm lịch sử hoặc quyền thi của hồ sơ khác.
2. **Không.** Cách tính GPA, tín chỉ và số lần học là quy tắc của cơ sở/phiên bản áp dụng. Riêng Minh Hòa, `W` không tính GPA, không tích lũy nhưng vẫn lưu lần đăng ký; không dùng làm điểm không đạt hoặc tự tạo lần thi.
3. **Vì mốc quyết định đúng hạn đã được quy định là lúc máy chủ nhận hợp lệ.** Lưu cả giờ nhận và giờ xử lý chứng minh hồ sơ đã vào hệ thống trước hạn. Giờ thiết bị có thể sai hoặc thao tác chưa đến máy chủ nên không chứng minh việc tiếp nhận.
4. **Hai phép xét có mục đích khác nhau.** Công nhận đúng chương trình chứng minh đáp ứng nội dung tiên quyết; tải học kỳ chỉ đếm tín chỉ đăng ký đang hiệu lực theo `MH-QCHV-2027.1`. Không cộng tín chỉ đã công nhận từ trước để hợp thức hóa tải học sau rút.
5. **Phải xét lại phụ thuộc tại điểm quyết định.** Nếu rút riêng để lại đăng ký mất điều kiện, cần từ chối hoặc đề nghị sinh viên xác nhận nhóm rút hợp lệ rồi kiểm tra lại toàn bộ hậu quả. Ảnh chụp xem trước không tạo quyền bỏ qua dữ liệu mới.
6. **Không hủy chỉ vì rút lần mới.** Phúc khảo gắn lần thi và lần đăng ký cũ, vẫn theo quy trình nguồn. Nếu điểm cũ thành đạt, đánh giá lại nhu cầu học lại, điều kiện đăng ký tương lai và cách chọn kết quả theo chính sách; không âm thầm sửa mọi hồ sơ cùng mã học phần.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng sinh viên, cơ sở, kỳ, lớp và mã lần đăng ký; không dùng mã học phần làm khóa duy nhất.
- [ ] Ghi căn cứ chương trình theo khóa và phiên bản chính sách học vụ, học phí, danh sách chờ được áp dụng.
- [ ] Kiểm thử mốc ngay trước hạn và đúng hạn cuối, múi giờ và hồ sơ nhận trước nhưng xử lý sau hạn.
- [ ] Xét lại tổng tín chỉ và mọi phụ thuộc đồng thời tại điểm quyết định; kiểm thử hai yêu cầu rút cùng lúc.
- [ ] Chặn luồng thông thường khi đã thi hoặc chốt kết quả theo chính sách; giữ nguyên lịch sử thi và điểm cũ.
- [ ] Giữ công nhận tín chỉ và phúc khảo theo hồ sơ nguồn; mô tả đúng ý nghĩa `W`, GPA và số lần đăng ký.
- [ ] Tính được nghĩa vụ trước/sau, phí giữ lại, số đã thu, số dư có và thực hoàn; không đồng nhất giảm nghĩa vụ với hoàn tiền.
- [ ] Gửi lại cùng thao tác không tạo quyết định hiệu lực, giải phóng suất hoặc điều chỉnh nguồn lần hai.
- [ ] Chỉ trả suất khi quyết định có hiệu lực; tổng đăng ký hiệu lực và giữ suất còn hạn không vượt sức chứa.
- [ ] Kiểm tra tiên quyết, tải học, trùng lịch và đợt nhận trước khi mời/chấp nhận người chờ; chốt quy tắc khi người đầu không đạt.
- [ ] Theo dõi riêng kết quả học vụ và cập nhật LMS/tài chính; có trạng thái chờ, đối soát và thông điệp đúng khi một bên lỗi.
- [ ] Giới hạn người xem lý do rút và dữ liệu cá nhân; thông báo danh sách chờ không tiết lộ lý do của sinh viên vừa rút.

## Kết luận

Một nghiệp vụ rút học phần đúng phải trả lời được: **ai rút lần đăng ký nào, theo chương trình và chính sách nào, tại mốc nào, sau đó còn quyền và nghĩa vụ gì**. Quyết định học vụ cần giữ lịch sử, bảo vệ điều kiện đào tạo, giải phóng suất đúng một lần và tách rõ điều chỉnh học phí khỏi hoàn tiền. Khi các hệ thống liên quan chưa cập nhật xong, trạng thái phải phản ánh đúng phần đã có hiệu lực và phần còn đang xử lý.

## Tài liệu tham khảo

Các nguồn dưới đây là điểm tra cứu chính thức để đối chiếu thuật ngữ và quy chế, không phải căn cứ cho các con số giả định của Minh Hòa. Khi áp dụng thực tế phải xác nhận văn bản còn hiệu lực cùng quy định được cơ sở ban hành; không chuyển hạn rút, ký hiệu hay chính sách phí của trường này sang trường khác.

1. **Bộ Giáo dục và Đào tạo — Quy chế đào tạo trình độ đại học ban hành kèm Thông tư 08/2021/TT-BGDĐT.** Tra cứu khung đăng ký học tập, đánh giá kết quả và trách nhiệm cụ thể hóa quy định đào tạo của cơ sở. Tìm theo số văn bản trên [Cổng Bộ GDĐT](https://moet.gov.vn/).
2. **Stanford University — Student Services.** Tra cứu hướng dẫn đăng ký/rút lớp theo các từ khóa “add”, “drop”, “withdraw”, chú ý hạn xử lý và cách ghi nhận trên hồ sơ học tập. Cổng chính thức: [Stanford Student Services](https://studentservices.stanford.edu/).
3. **Massachusetts Institute of Technology — Registrar’s Office.** Tra cứu quy trình thêm/bớt học phần và lịch hạn học vụ theo từ khóa “add/drop”; dùng để đối chiếu mốc nhận hồ sơ và thủ tục ngoại lệ của một cơ sở cụ thể. Cổng chính thức: [MIT Registrar](https://registrar.mit.edu/).
