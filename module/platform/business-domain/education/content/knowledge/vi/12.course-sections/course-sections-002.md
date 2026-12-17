# Trạng thái đề xuất, được mở, nhận đăng ký và kết thúc

> **Trọng tâm bài học:** Phân tích riêng quyết định tổ chức lớp, cửa sổ nhận đăng ký và kết quả phân bổ chỗ để giải thích đúng quyền học của từng sinh viên. **Nguyên tắc cốt lõi:** Mỗi chuyển trạng thái phải có điều kiện, thẩm quyền và hệ quả theo chính sách có phiên bản của cơ sở đào tạo; đóng đăng ký hoặc kết thúc lớp không thay thế trạng thái lần đăng ký, lần thi và điểm.

## Mục tiêu học tập

- Phân biệt trạng thái tổ chức lớp với cửa sổ đăng ký, mức sử dụng chỗ và tiến độ đánh giá.
- Lập bảng chuyển trạng thái có điều kiện, chủ thể và hệ quả cho lớp học phần cụ thể.
- Kiểm chứng việc phân bổ suất cuối và nâng danh sách chờ mà không vượt sức chứa được duyệt.
- Xét tiên quyết, trùng lịch và học lại theo chương trình áp dụng cho từng khóa cùng minh chứng có hiệu lực.
- Thiết kế tiêu chí nghiệm thu cho đóng đăng ký, hủy lớp và điều chỉnh học vụ sau khi lớp kết thúc.

## 1. Trạng thái lớp học phần trả lời câu hỏi gì?

Một lớp học phần đi từ kế hoạch mở lớp đến một đợt tổ chức đào tạo cụ thể. Trạng thái cho biết lớp đang ở giai đoạn nào, ai được thực hiện thao tác tiếp theo và những cam kết nào với người học đã phát sinh.

Bốn nhãn “đề xuất”, “được mở”, “nhận đăng ký” và “kết thúc” thường xuất hiện trên màn hình quản lý. Tuy nhiên, chúng không nhất thiết tạo thành một chuỗi trạng thái duy nhất:

- **Đề xuất** và **được mở** phản ánh quyết định tổ chức lớp.
- **Nhận đăng ký** phản ánh khả năng tiếp nhận một lần đăng ký vào lớp tại thời điểm kiểm tra.
- **Kết thúc** phản ánh việc hoàn tất tổ chức lớp theo định nghĩa của cơ sở đào tạo.

Lớp hết thời gian nhận đăng ký vẫn có thể chưa bắt đầu học. Lớp đã bắt đầu học vẫn có thể cho đăng ký bổ sung. Vì vậy, gộp mọi tình huống vào một trường trạng thái dễ làm hệ thống từ chối sai hoặc chấp nhận sai.

Bài học tập trung vào vòng đời lớp học phần trong quản lý đào tạo. Các mã trạng thái và quy tắc dưới đây là một thiết kế minh họa, không phải quy định học vụ dùng chung cho mọi trường.

## 2. Các đối tượng phải phân biệt trước khi mô hình hóa

| Đối tượng | Ý nghĩa | Ví dụ trong bài |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục và chương trình đào tạo | CS201, Cấu trúc dữ liệu, 3 tín chỉ |
| Lớp học phần | Một đợt tổ chức giảng dạy học phần, gắn với kỳ học, lịch, giảng viên và sức chứa | CS201-01 của kỳ HK1-2026-2027 |
| Kỳ học | Khung thời gian học vụ mà lớp được tổ chức | HK1-2026-2027 |
| Lần đăng ký | Bản ghi một người học đăng ký một lớp, có trạng thái và lịch sử riêng | DK-A-01 vào CS201-01 |
| Lần thi | Một lần người học dự đánh giá, có lịch, kết quả và điều kiện dự thi riêng | THI-A-01 của học phần CS201 |

Một học phần có thể có nhiều lớp trong một kỳ. Một người học có thể có lần đăng ký cũ đã rút, lần đăng ký mới được chấp nhận và các lần thi khác nhau. Không dùng trạng thái lớp để thay cho trạng thái đăng ký hoặc trạng thái thi.

Ví dụ: lớp CS201-01 đã kết thúc không tự chứng minh sinh viên A đã đạt CS201. A có thể trượt, vắng thi hoặc đang chờ kết quả phúc khảo. Ngược lại, A có tín chỉ được công nhận cho CS201 không có nghĩa A từng đăng ký vào lớp CS201-01.

## 3. Bối cảnh và phiên bản chính sách của ví dụ

Toàn bộ tình huống dùng cơ sở đào tạo giả định **Minh Hải**, với:

| Thành phần | Giá trị minh họa |
|---|---|
| Bộ quy tắc mở và vận hành lớp | QLHP-MH/2026.1 |
| Chương trình áp dụng cho khóa K26 ngành CNTT | CT-CNTT-K26/v1 |
| Kỳ học | HK1-2026-2027 |
| Lớp xét trong bài | CS201-01, học phần CS201, 3 tín chỉ |
| Điều kiện tiên quyết trong CT-CNTT-K26/v1 | Đạt CS102 hoặc có quyết định công nhận tương đương còn hiệu lực |
| Sức chứa được duyệt | 40 người học |
| Sĩ số tối thiểu để tổ chức | 20 người học được chấp nhận tại thời điểm chốt |
| Danh sách chờ | Không chiếm chỗ, không tự tạo nghĩa vụ học phí |
| Xung đột lịch | Kiểm tra các buổi học bắt buộc; không cho phép trùng nếu không có ngoại lệ được phê duyệt |
| Điều kiện “kết thúc” trong ví dụ | Hoàn tất việc tổ chức các hoạt động của lớp và chốt danh sách học thực tế; trạng thái thi, điểm và công nợ được theo dõi riêng |

Đây là các giả định phục vụ học tập. Khi áp dụng vào cơ sở đào tạo khác, phải thay bằng chính sách có thẩm quyền và xác định phạm vi: cơ sở, bậc đào tạo, chương trình, khóa, kỳ học, thời gian hiệu lực và ngoại lệ.

Phiên bản chính sách mở lớp và phiên bản chương trình áp dụng cho người học có thể khác nhau. Một lớp dùng chung cho nhiều khóa vẫn phải kiểm tra điều kiện của từng người theo đúng chương trình và chính sách chuyển tiếp áp dụng cho họ.

## 4. Ý nghĩa nghiệp vụ của bốn mốc

### 4.1. Đề xuất: nhu cầu đã được ghi nhận, chưa có cam kết mở lớp

Đề xuất có thể xuất phát từ kế hoạch chương trình, dự báo nhu cầu học, số sinh viên cần học lại hoặc yêu cầu mở lớp bổ sung.

Hồ sơ đề xuất nên xác định ít nhất:

- Học phần và phiên bản nội dung dự kiến, kỳ học, đơn vị phụ trách.
- Đối tượng phục vụ: khóa, ngành, chương trình hoặc nhóm có nhu cầu học lại.
- Sĩ số dự kiến, sức chứa đề nghị, yêu cầu phòng và thiết bị.
- Phương án lịch, giảng viên và nguồn lực cần xác nhận.
- Người đề xuất, thời điểm, lý do và phiên bản hồ sơ.

Ở giai đoạn này, nhà trường có thể lấy nguyện vọng để đánh giá nhu cầu. **Nguyện vọng không phải lần đăng ký được chấp nhận** và không chiếm suất nếu chính sách chưa quy định rõ.

Đề xuất chưa được duyệt không được xuất hiện như một lớp có thể đăng ký chính thức. Nếu cần công khai khảo sát, giao diện phải ghi rõ “dự kiến”, tránh khiến sinh viên hiểu là đã có chỗ học.

Khi nội dung đề xuất thay đổi, giữ lịch sử phiên bản. Không ghi đè hồ sơ cũ khiến người duyệt không biết mình đã duyệt lịch, sức chứa hay đối tượng nào.

### 4.2. Được mở: quyết định tổ chức đã có hiệu lực

“Được mở” là kết quả của một quyết định có thẩm quyền. Nó xác nhận lớp được phép triển khai theo phạm vi đã phê duyệt, không tự đồng nghĩa với “đang nhận đăng ký”.

Ví dụ, CS201-01 có thể được duyệt trước cửa sổ đăng ký một tuần. Trong thời gian đó, phòng đào tạo hoàn tất lịch, phân công và công bố thông tin. Sinh viên xem được lớp nhưng chưa được tạo đăng ký.

Điều kiện duyệt mở lớp trong chính sách minh họa gồm:

1. Học phần hợp lệ và có thể tổ chức trong kỳ đã chọn.
2. Có kế hoạch nguồn lực và người chịu trách nhiệm.
3. Sức chứa không vượt giới hạn phòng, thiết bị và giới hạn học thuật áp dụng.
4. Lịch đã đủ điều kiện công bố; nếu còn là dự kiến, phải có nhãn và hạn hoàn thiện.
5. Có quyết định duyệt, người duyệt, thời điểm hiệu lực và phiên bản hồ sơ được duyệt.

Nếu cơ sở có cơ chế “duyệt có điều kiện”, phải ghi rõ điều kiện chưa hoàn tất và thao tác bị chặn. Không biến một ghi chú tự do thành quyền nhận đăng ký chính thức.

### 4.3. Nhận đăng ký: cửa sổ đăng ký đang cho phép xét yêu cầu

Một lớp chỉ nhận đăng ký khi vừa được phép tổ chức, vừa có cửa sổ đăng ký phù hợp. Tuy nhiên, nhãn “đang nhận đăng ký” không đảm bảo mọi sinh viên đều có quyền vào lớp.

Với mỗi yêu cầu, hệ thống còn phải kiểm tra:

- Đúng đối tượng, chương trình và kỳ học được phép đăng ký.
- Điều kiện tiên quyết, học trước hoặc song hành theo chính sách áp dụng.
- Trùng lịch trên những thành phần lịch bắt buộc phải kiểm tra.
- Giới hạn khối lượng học tập, hạn chế học vụ và điều kiện tài chính nếu chính sách có quy định.
- Đăng ký hiện có, lần đăng ký đã rút, điều kiện học lại hoặc học cải thiện.
- Suất còn lại, hạn ngạch theo nhóm, thứ tự ưu tiên và danh sách chờ.
- Các ngoại lệ đã được người có thẩm quyền phê duyệt, còn hiệu lực và đúng phạm vi.

Cần phân biệt ít nhất ba thời điểm:

1. **Sinh viên bấm gửi:** mới là yêu cầu.
2. **Yêu cầu được kiểm tra:** chưa chắc đã có chỗ nếu còn bước xét.
3. **Đăng ký được chấp nhận:** có bản ghi xác nhận gắn với chỗ học và nghĩa vụ liên quan theo chính sách.

Nếu có cơ chế giữ chỗ tạm, phải định nghĩa thời hạn giữ, điều kiện hết hạn và cách hoàn trả chỗ. Không để thao tác “đã gửi” bị hiểu thành “đã vào lớp”.

### 4.4. Kết thúc: kết thúc điều gì phải được nói rõ

Trong ví dụ Minh Hải, “kết thúc” nghĩa là việc tổ chức lớp đã hoàn tất và danh sách học thực tế đã được chốt. Sau đó không nhận đăng ký học mới vào lớp như một thao tác thông thường.

Mốc này không tự động:

- Đánh dấu mọi sinh viên đạt học phần.
- Khóa vĩnh viễn việc sửa điểm hợp lệ.
- Hủy quyền phúc khảo hoặc các lần thi được phép.
- Xóa nghĩa vụ học phí còn tồn.
- Xác nhận người học đủ điều kiện tốt nghiệp.

Nếu cơ sở dùng “kết thúc” theo nghĩa đã chốt toàn bộ điểm và hoàn tất hồ sơ, phải ghi đó là định nghĩa khác và đặt điều kiện tương ứng. Có thể dùng thêm các mốc độc lập như “kết thúc giảng dạy”, “hoàn tất đánh giá” và “khóa hồ sơ”.

Một lớp kết thúc giảng dạy nhưng chưa hoàn tất điểm không nên bị hiển thị là “mọi việc đã xong”. Giao diện có thể ghi: **Lớp đã kết thúc; bảng điểm đang xử lý**.

## 5. Mô hình trạng thái tránh nhập nhằng

### 5.1. Tách vòng đời tổ chức và trạng thái cửa sổ đăng ký

Một mô hình tham khảo:

| Chiều trạng thái | Giá trị chính | Câu hỏi được trả lời |
|---|---|---|
| Vòng đời tổ chức lớp | Đề xuất, được mở, đang tổ chức, kết thúc, hủy | Lớp có được tổ chức và đang ở giai đoạn nào? |
| Cửa sổ đăng ký | Chưa mở, đang nhận, tạm dừng, đã đóng | Có được tiếp nhận yêu cầu đăng ký ở thời điểm này không? |
| Mức sử dụng chỗ | Còn chỗ, đủ chỗ, có danh sách chờ | Còn bao nhiêu chỗ có thể phân bổ theo quy tắc? |
| Tiến độ đánh giá | Chưa hoàn tất, đã hoàn tất, đã khóa | Công tác thi và điểm đã xử lý đến đâu? |

“Đủ chỗ” nên được xác định từ dữ liệu phân bổ hiện tại, không thay thế vòng đời lớp. Một lớp đủ chỗ vẫn có thể đang nhận yêu cầu vào danh sách chờ.

Tương tự, “đang nhận đăng ký” nên được tính từ cửa sổ hiệu lực và các điều kiện chặn, thay vì chỉ dựa vào một cờ được bật thủ công từ nhiều ngày trước.

### 5.2. Ví dụ các tổ hợp hợp lệ

| Vòng đời lớp | Cửa sổ đăng ký | Cách hiểu |
|---|---|---|
| Đề xuất | Chưa mở | Đang lập và duyệt kế hoạch |
| Được mở | Chưa mở | Đã duyệt, chưa đến đợt đăng ký |
| Được mở | Đang nhận | Nhận đăng ký trước ngày học |
| Được mở | Đã đóng | Đã chốt đăng ký, chưa bắt đầu học |
| Đang tổ chức | Đang nhận | Còn đợt đăng ký bổ sung được phép |
| Đang tổ chức | Đã đóng | Lớp đang học, không nhận thêm thông thường |
| Kết thúc | Đã đóng | Hoàn tất tổ chức, theo dõi các việc sau lớp riêng |
| Hủy | Đã đóng | Không tổ chức tiếp; xử lý các đăng ký và nghĩa vụ đã phát sinh |

Các tổ hợp như “đề xuất + đang nhận đăng ký chính thức” hoặc “hủy + đang nhận” phải bị chặn trong thiết kế minh họa. Nếu một cơ sở có quy trình giữ nguyện vọng trước khi duyệt, hãy mô hình hóa nguyện vọng riêng.

```mermaid
stateDiagram-v2
    [*] --> DeXuat
    DeXuat --> DuocMo: Phê duyệt mở lớp
    DeXuat --> KhongDuocDuyet: Từ chối
    DuocMo --> DangToChuc: Bắt đầu tổ chức
    DuocMo --> Huy: Quyết định hủy
    DangToChuc --> KetThuc: Hoàn tất điều kiện kết thúc
    DangToChuc --> Huy: Dừng tổ chức theo quyết định
    KetThuc --> [*]
    Huy --> [*]
    KhongDuocDuyet --> [*]
```

Cửa sổ đăng ký vận hành song song với sơ đồ này. Từ chối đề xuất, đóng đăng ký, hủy lớp và kết thúc lớp là các quyết định khác nhau.

## 6. Chuyển trạng thái cần điều kiện và hệ quả rõ ràng

| Hành động | Chủ thể minh họa | Điều kiện chính | Hệ quả nghiệp vụ |
|---|---|---|---|
| Gửi đề xuất | Khoa hoặc bộ môn | Hồ sơ đủ dữ liệu bắt buộc | Ghi phiên bản đề xuất để xét duyệt |
| Duyệt mở | Người được phân quyền duyệt | Đủ điều kiện mở theo QLHP-MH/2026.1 | Ghi quyết định, phạm vi được duyệt, cho phép công bố theo quy tắc |
| Mở cửa sổ đăng ký | Phòng đào tạo hoặc lịch tác vụ được ủy quyền | Lớp được mở, dữ liệu công bố hợp lệ, đến thời điểm cho phép | Tiếp nhận và xét yêu cầu trong phạm vi đợt đăng ký |
| Tạm dừng nhận đăng ký | Người được phân quyền | Có lý do và phạm vi tạm dừng | Chặn yêu cầu mới; giữ nguyên các đăng ký đã chấp nhận trừ khi có quyết định riêng |
| Đóng cửa sổ | Hết hạn hoặc quyết định đóng | Đúng cửa sổ, đúng thời điểm hiệu lực | Không nhận thêm thông thường; xử lý yêu cầu đang dở theo chính sách |
| Bắt đầu tổ chức | Đơn vị phụ trách | Chốt đủ điều kiện tổ chức hoặc có ngoại lệ được duyệt | Theo dõi học thực tế, chuyên cần, đánh giá |
| Kết thúc lớp | Đơn vị có thẩm quyền | Hoàn tất tiêu chí kết thúc đã định nghĩa | Chốt dữ liệu tổ chức, đóng đăng ký, giữ các luồng sau lớp |
| Hủy lớp | Người có thẩm quyền | Có quyết định và phương án cho người bị ảnh hưởng | Ngừng nhận đăng ký; xử lý danh sách, lịch, học phí và thông báo |

Mỗi hành động phải ghi trạng thái trước, trạng thái sau, người hoặc tác vụ thực hiện, thời điểm hiệu lực, lý do, phiên bản chính sách và quyết định liên quan. Một yêu cầu bị từ chối cũng cần lý do đủ cụ thể để người vận hành xử lý.

Không cho phép một vai trò đổi trực tiếp giá trị trạng thái để bỏ qua điều kiện. Nút “Mở lại” cần một nghiệp vụ rõ ràng: mở lại cửa sổ đăng ký, phục hồi lớp đã hủy hay điều chỉnh hồ sơ lớp đã kết thúc là ba việc khác nhau.

## 7. Những điểm dễ sai khi lớp đang nhận đăng ký

### 7.1. Tiên quyết phải dựa trên chương trình áp dụng cho từng khóa

Sinh viên A thuộc CT-CNTT-K26/v1 xin vào CS201-01. Kết quả CS102 của A đang phúc khảo và chưa có kết quả đạt chính thức. Theo giả định của bài, kết quả đang chờ không đủ để vượt điều kiện tiên quyết.

Sinh viên B có quyết định công nhận học phần tương đương CS102 đã có hiệu lực, đúng chương trình của B. B có thể vượt kiểm tra tiên quyết dù không có lần đăng ký CS102 tại Minh Hải.

Hai trường hợp không thể giải quyết bằng một phép kiểm tra “đã từng học CS102”. Cần xác định loại minh chứng được chấp nhận, hiệu lực quyết định, tương đương học phần và thời điểm kiểm tra.

Khi kết quả phúc khảo hoặc quyết định công nhận được cập nhật, chỉ xét lại đăng ký theo quy trình được cho phép. Không tự động chèn người học vào một lớp đã đầy hoặc đã đóng.

### 7.2. Trùng lịch phải kiểm tra lịch thực tế có hiệu lực

Một lần đăng ký đã được chấp nhận có thể hợp lệ tại thời điểm tạo nhưng trở thành xung đột sau khi lớp đổi lịch.

Ví dụ, CS201-01 đổi buổi thực hành sang thời gian sinh viên C đang học lớp bắt buộc khác. Cần xác định:

- Ai được duyệt thay đổi lịch sau khi có đăng ký.
- Có phải kiểm tra ảnh hưởng toàn bộ người học hay không.
- Người học được chuyển lớp, rút hay xin ngoại lệ theo quy tắc nào.
- Thay đổi có ảnh hưởng học phí, chuyên cần hoặc thời hạn đăng ký không.

Không hủy âm thầm đăng ký cũ của C, cũng không bỏ qua xung đột chỉ vì lớp đã được duyệt mở.

### 7.3. Tranh suất cuối là quyết định phân bổ, không phải quyết định trạng thái lớp

CS201-01 đã có 39 đăng ký được chấp nhận, không có chỗ giữ tạm và không có hạn ngạch riêng. A và B cùng xin suất thứ 40.

Bất biến cần giữ là:

> Tổng chỗ đã phân bổ hiệu lực cộng chỗ đang giữ hiệu lực không được vượt sức chứa có thể sử dụng theo quyết định hiện hành.

Việc kiểm tra điều kiện và xác nhận chỗ phải tạo thành một quyết định phân bổ nhất quán. Hai yêu cầu không thể cùng được chấp nhận vì cùng đọc thấy “còn 1”.

Theo chính sách minh họa, một người được nhận theo thứ tự xử lý hợp lệ; người còn lại được mời vào danh sách chờ. Nếu cơ sở ưu tiên sinh viên sắp tốt nghiệp hoặc tổ chức xét theo đợt, phải dùng quy tắc đó thay vì mặc định ai bấm trước thắng.

Khi gửi lại cùng một yêu cầu do lỗi kết nối, hệ thống phải trả lại kết quả đã xác định, không tạo hai lần đăng ký và không trừ hai chỗ.

### 7.4. Danh sách chờ cần quy tắc nâng lên chính thức

Giả sử A vào danh sách chờ lúc lớp đủ 40 chỗ. Sau đó một người rút hợp lệ:

1. Xác định chỗ được giải phóng có thuộc nhóm A được phép sử dụng không.
2. Chọn ứng viên theo thứ tự ưu tiên được công bố.
3. Kiểm tra lại điều kiện hiện tại, bao gồm tiên quyết và trùng lịch.
4. Giữ chỗ hoặc chấp nhận đăng ký theo cơ chế của cơ sở.
5. Nếu cần xác nhận, đặt hạn trả lời và quy tắc hết hạn.

A có thể đã đăng ký một lớp khác gây trùng lịch trong thời gian chờ. Không thể nâng A lên chính thức chỉ vì A từng đủ điều kiện lúc vào hàng chờ.

Khi đóng cửa sổ, phải quyết định danh sách chờ được hủy, tiếp tục xét trong đợt bổ sung hay chỉ lưu lịch sử. Đừng để hàng chờ tồn tại vô thời hạn mà không có người chịu trách nhiệm.

### 7.5. Học lại không làm lớp cũ quay về trạng thái mở

Sinh viên D trượt CS201 ở kỳ trước và đăng ký học lại. D tạo lần đăng ký mới vào lớp của kỳ hiện tại. Lớp cũ, lần đăng ký cũ và các lần thi cũ vẫn được giữ nguyên.

Điều kiện học lại, cách tính điểm tích lũy và học phí phải lấy từ chính sách áp dụng cho D. Không suy ra từ trạng thái “kết thúc” của lớp cũ hoặc sao chép trạng thái “đạt” từ một kết quả chưa được phê duyệt.

## 8. Đóng đăng ký, chốt mở lớp và hủy lớp

Theo chính sách minh họa, đến mốc chốt, phòng đào tạo đếm đăng ký **được chấp nhận còn hiệu lực**, không cộng người đang chờ hay hồ sơ mới gửi.

Ví dụ:

- 19 người được chấp nhận và 4 người chờ không tạo thành 23 người học chính thức.
- Nếu tối thiểu là 20, lớp chưa đạt điều kiện thông thường.
- Người có thẩm quyền có thể duyệt ngoại lệ mở lớp 19 người nếu chính sách cho phép; quyết định phải được lưu.
- Nếu quyết định hủy, trạng thái là “hủy”, không phải “kết thúc”.

Hủy lớp đã có đăng ký phải có phương án xử lý cho từng nhóm bị ảnh hưởng:

| Dữ liệu hoặc nghĩa vụ | Cách xử lý cần xác định |
|---|---|
| Đăng ký đã chấp nhận | Chuyển sang trạng thái bị hủy do lớp hủy, giữ lý do và liên kết lớp cũ |
| Chuyển sang lớp khác | Kiểm tra chỗ, lịch và điều kiện; lưu lịch sử thay vì đổi ngầm mã lớp |
| Học phí đã phát sinh | Hoàn, bù trừ hoặc điều chỉnh theo chính sách tài chính áp dụng |
| Danh sách chờ | Kết thúc chờ hoặc chuyển theo quy trình đã công bố |
| Lịch và nguồn lực | Thu hồi phân công và lịch sử dụng phòng phù hợp |
| Thông tin tới người học | Nêu quyết định, ảnh hưởng, lựa chọn tiếp theo và thời hạn xử lý |

Không xóa lớp để “dọn dữ liệu”. Lớp từng được duyệt và có đăng ký là một phần lịch sử học vụ cần truy vết.

## 9. Xử lý khi lớp kết thúc nhưng việc học vụ chưa xong

Một lớp có thể đã hoàn tất tổ chức nhưng còn các luồng hợp lệ:

- Một người học có lần thi bổ sung được duyệt.
- Một bài thi đang phúc khảo.
- Một kết quả được điều chỉnh theo quyết định.
- Một khoản học phí chưa đối soát.
- Một quyết định công nhận tín chỉ được cập nhật sau đó.

Trong mô hình minh họa, các việc này cập nhật đúng hồ sơ liên quan, không tự chuyển lớp về “đang nhận đăng ký”.

Ví dụ, phúc khảo làm điểm CS201 của A đổi từ chưa đạt sang đạt. Hệ thống cần ghi kết quả trước, sau, quyết định và hiệu lực; sau đó xét lại các hệ quả được phép như tích lũy tín chỉ hoặc điều kiện học tiếp. Không tạo một lần đăng ký CS201 mới chỉ để ghi điểm sửa.

Nếu cần sửa danh sách học thực tế của lớp đã kết thúc vì sai sót nhập liệu, đó là một điều chỉnh có thẩm quyền, có lý do và dấu vết. Không mở lại cửa sổ cho tất cả sinh viên.

## 10. Sản phẩm mẫu: hồ sơ vòng đời CS201-01

### 10.1. Đầu vào và kịch bản đầu-cuối

Dùng đúng Minh Hải, QLHP-MH/2026.1, CT-CNTT-K26/v1, HK1-2026-2027 và sức chứa 40 ở mục 3. Đề xuất được duyệt bằng quyết định minh họa QD-MO-01; phòng đào tạo chịu trách nhiệm công bố cửa sổ chính và đợt bổ sung. Để kiểm thử hồ sơ này, bổ sung rõ các giả định vận hành: không có hạn ngạch hoặc chỗ giữ, đăng ký được chấp nhận ngay khi phân bổ thành công; sinh viên đã đồng ý tham gia danh sách chờ nếu hết chỗ. Thứ tự xét là thứ tự xử lý hợp lệ, không phải thời gian hiển thị trên máy sinh viên.

Ngay trước T3 có 39 đăng ký được chấp nhận. U01 và U02 thuộc CT-CNTT-K26/v1, đều đã đạt CS102 chính thức, không trùng lịch và qua mọi kiểm tra học vụ khác. Yêu cầu của U01 được xử lý trước U02: U01 nhận suất thứ 40, U02 vào chờ. Tại T4, U03 trong nhóm 39 ban đầu rút hợp lệ; U02 vẫn đủ điều kiện khi xét lại nên được nhận vào chỗ vừa giải phóng. Các ca A, B, C, D ở mục 7 là tình huống kiểm chứng độc lập, không cộng vào sĩ số của hồ sơ này.

Bảng sau là đầu ra kỳ vọng để đối chiếu nhật ký vận hành từ đề xuất đến xử lý sau lớp:

| Mốc | Diễn biến | Trạng thái và kết quả đúng |
|---|---|---|
| T0 | Bộ môn gửi nhu cầu CS201-01 | Đề xuất; chưa nhận đăng ký chính thức |
| T1 | Người có thẩm quyền duyệt sức chứa 40 | Được mở; cửa sổ chưa mở |
| T2 | Đến đợt đăng ký | Được mở; đang nhận |
| T3 | Có 40 đăng ký được chấp nhận | Đang nhận; đủ chỗ; có thể tiếp nhận chờ theo chính sách |
| T4 | Một người rút và ứng viên chờ được xét lại hợp lệ | Đăng ký cũ rút; đăng ký mới được chấp nhận; vẫn tối đa 40 chỗ |
| T5 | Hết đợt đăng ký chính | Được mở; đã đóng; lớp chưa kết thúc |
| T6 | Lớp bắt đầu học | Đang tổ chức; cửa sổ đã đóng |
| T7 | Có đợt bổ sung được duyệt | Đang tổ chức; đang nhận trong phạm vi bổ sung |
| T8 | Hoàn tất tổ chức và chốt danh sách học thực tế | Kết thúc; đăng ký đã đóng |
| T9 | Có quyết định phúc khảo cho một lần thi | Lớp vẫn kết thúc; cập nhật đúng hồ sơ điểm và hệ quả liên quan |

Các thời điểm trên chỉ mô tả thứ tự nghiệp vụ. Khi vận hành cần thời gian hiệu lực cụ thể, múi giờ, quy tắc tại đúng ranh giới đóng cửa và cách xử lý yêu cầu đang chờ.

Ví dụ, chính sách phải trả lời: yêu cầu gửi trước hạn nhưng chưa được chấp nhận khi hết hạn có được xét tiếp không? Không thể để mỗi bộ phận tự hiểu khác nhau.

### 10.2. Bộ tiêu chí nghiệm thu của hồ sơ mẫu

Riêng hồ sơ mẫu chọn quy tắc ranh giới: chỉ xét cấp chỗ khi thời điểm quyết định còn nằm trong cửa sổ có hiệu lực; thời điểm đóng không còn thuộc cửa sổ. Yêu cầu đang dở tại mốc đóng được kết thúc với lý do hết cửa sổ, không âm thầm cấp chỗ sau hạn. Hàng chờ chưa được nhận tại mốc đóng chuyển sang kết thúc chờ của đợt đó; đợt bổ sung có phạm vi và yêu cầu riêng. Đây là lựa chọn minh họa cần được cơ sở phê duyệt, không suy ra từ một cờ “đã đóng”.

| Mã | Given: điều kiện đầu vào | When: sự kiện | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC01 | CS201-01 đã được duyệt, cửa sổ chưa mở | U01 gửi yêu cầu chính thức | Không tạo đăng ký được chấp nhận, không giảm chỗ; trả lý do cửa sổ chưa hiệu lực |
| AC02 | Cửa sổ đang nhận, 39 đăng ký hiệu lực; U01 và U02 đều hợp lệ | Hai yêu cầu tranh suất cuối, U01 được xét trước | U01 có đúng một đăng ký được chấp nhận; U02 có mục chờ; số chỗ phân bổ là 40, không là 41 |
| AC03 | U01 đã có kết quả của AC02 | Gửi lại cùng mã yêu cầu do mất kết nối | Trả cùng kết quả và cùng mã đăng ký; không sinh thêm đăng ký hoặc giảm thêm chỗ |
| AC04 | U03 rút hợp lệ, U02 đầu hàng chờ và vẫn đủ điều kiện | Xét nâng chờ trong cửa sổ | Lưu rút của U03 và đăng ký được chấp nhận của U02; có dấu vết tái kiểm tra tiên quyết, lịch; số phân bổ trở lại 40 |
| AC05 | Đến đúng thời điểm đóng cửa sổ chính; yêu cầu khác chưa được phân bổ | Xử lý yêu cầu đang dở | Kết thúc yêu cầu với lý do hết cửa sổ; lớp vẫn “được mở”, không biến thành “kết thúc” |
| AC06 | Lớp đã tổ chức xong và chốt danh sách thực tế | Người có thẩm quyền xác nhận kết thúc tại T8 | Lớp “kết thúc”, cửa sổ “đã đóng”; không tự đặt điểm đạt hoặc xóa công nợ |
| AC07 | THI-U01-01 thuộc đăng ký của U01 có quyết định phúc khảo hợp lệ tại T9, kết quả đổi từ chưa đạt sang đạt | Cập nhật kết quả theo quyết định | Giữ lớp “kết thúc”; ghi kết quả trước/sau và quyết định, xét lại tích lũy theo phạm vi được phép; không tạo lần đăng ký mới |

**Phiếu trạng thái cuối cùng:** CS201-01 / CS201 / HK1-2026-2027 có vòng đời “kết thúc”, cửa sổ “đã đóng”, căn cứ mở QD-MO-01 và chính sách QLHP-MH/2026.1. Trong lịch sử phân bổ có 41 lần đăng ký từng được chấp nhận, gồm 39 ban đầu, U01 và U02; trong đó U03 đã rút, còn 40 người ở danh sách học thực tế theo giả định không có biến động khác. Số 41 lịch sử không phải 41 chỗ đồng thời. THI-U01-01 giữ liên kết đăng ký ban đầu và quyết định phúc khảo; công nợ không được suy thành đã tất toán chỉ từ phiếu trạng thái lớp.

Mỗi dòng nhật ký của phiếu phải truy được mã hành động, trạng thái trước/sau, thời điểm quyết định và hiệu lực, tác nhân có thẩm quyền, lý do, QLHP-MH/2026.1, chương trình của người học nếu có xét đăng ký, cùng quyết định liên quan. Các mã quyết định ở đây là dữ kiện giả định cho sản phẩm học tập, không phải văn bản thật của một trường.

### 10.3. Vì sao thiết kế như vậy và xử lý ngoại lệ

1. **Tách hai chiều trạng thái:** AC01 và AC05 kiểm chứng rằng lớp được mở vẫn có thể chưa nhận hoặc đã đóng đăng ký. Nhờ vậy không cấp chỗ chỉ vì nhìn thấy lớp trên danh mục.
2. **Tách chỗ hiện tại khỏi lịch sử đăng ký:** AC02–AC04 giữ trần 40 chỗ đồng thời, đồng thời không xóa việc U03 từng đăng ký. Số người từng được nhận không được dùng thay sĩ số tại thời điểm chốt.
3. **Gắn minh chứng với chương trình và thời điểm xét:** U02 phải được kiểm tra lại lúc nâng chờ; việc từng hợp lệ không đảm bảo lịch hiện tại còn phù hợp. Điều này cũng áp dụng nếu kết quả tiên quyết hoặc công nhận tín chỉ thay đổi.
4. **Tách kết thúc tổ chức khỏi thi và điểm:** AC06–AC07 cho phép thực hiện quyền phúc khảo có thẩm quyền mà không mở cửa sổ mới cho cả lớp.

**Nhánh ngoại lệ độc lập tại T4:** Nếu U02 đã đăng ký lớp bắt buộc khác gây trùng lịch, không nâng lên chính thức và không tính U02 vào sĩ số. Lưu lý do kiểm tra không đạt, xử lý mục chờ theo quy tắc được duyệt; chỉ xét ứng viên kế tiếp nếu có và hợp lệ. Nếu không có ai khác thì còn 39 chỗ phân bổ, không điền U02 để “đủ 40”. Khi đổi lịch lớp sau công bố, phải đánh giá ảnh hưởng đến mọi đăng ký hiện hữu theo mục 7.2, không dùng kết quả kiểm tra cũ để bỏ qua xung đột.

## 11. Dữ liệu tối thiểu để giải thích một quyết định trạng thái

Không cần gom mọi dữ liệu vào bản ghi lớp, nhưng phải truy xuất được:

- Mã lớp, học phần, phiên bản học phần nếu có, kỳ học và đơn vị tổ chức.
- Đối tượng phục vụ, chương trình hoặc nhóm chương trình được phép.
- Vòng đời tổ chức, thời điểm hiệu lực và lịch sử thay đổi.
- Quyết định mở, hủy, ngoại lệ hoặc điều chỉnh; người phê duyệt.
- Cửa sổ đăng ký, phạm vi đối tượng, hạn đăng ký và đợt bổ sung.
- Sức chứa được duyệt, hạn ngạch, chỗ giữ và số chỗ đã phân bổ hiệu lực.
- Phiên bản lịch, giảng viên, phòng và các thay đổi sau công bố.
- Chính sách áp dụng khi quyết định; chương trình áp dụng cho từng người học khi xét đăng ký.
- Liên kết các lần đăng ký, danh sách chờ, lần thi và hồ sơ điểm.
- Lý do từ chối hoặc điều chỉnh, tác nhân, thời gian và chứng từ liên quan.

Khi chính sách thay đổi, cần quy tắc chuyển tiếp. Không âm thầm dùng bản mới để xét lại tất cả quyết định cũ. Nếu buộc phải xét lại, phải xác định phạm vi ảnh hưởng và cách thông báo, xử lý quyền lợi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thấy “được mở” là cho mọi sinh viên đăng ký ngay | Gộp quyết định tổ chức với cửa sổ và quyền cá nhân, dẫn tới nhận trước hạn hoặc sai đối tượng | Sai: được mở → nhận. Đúng: kiểm tra cửa sổ hiệu lực, đối tượng, điều kiện cá nhân rồi mới xét cấp chỗ |
| Đủ 40 chỗ thì đổi vòng đời thành “kết thúc” | Dùng mức lấp đầy thay tiến độ tổ chức, khiến lớp chưa học bị đóng như đã hoàn thành | Giữ vòng đời “được mở” hoặc “đang tổ chức”; hiển thị “đủ chỗ” riêng và cho vào chờ nếu chính sách cho phép |
| Cộng 19 người được nhận và 4 người chờ thành sĩ số 23 | Không phân biệt phân bổ chính thức với nhu cầu, dẫn tới mở lớp không đạt mức tối thiểu | Chỉ đếm 19 đăng ký hiệu lực tại mốc chốt; xin quyết định ngoại lệ hoặc phương án hủy, không sửa số đếm |
| Hai người cùng được nhận suất cuối hoặc một yêu cầu gửi lại tạo hai đăng ký | Tách kiểm tra còn chỗ khỏi quyết định cấp chỗ và không nhận diện yêu cầu lặp; có thể vượt sức chứa | Xét cấp chỗ như một quyết định nhất quán; thử ca 39/40 với hai yêu cầu và ca gửi lại cùng mã, chỉ một suất được phân bổ |
| Dùng “đã từng học CS102” hoặc dữ liệu lúc vào chờ để chấp nhận đăng ký | Bỏ qua kết quả có hiệu lực, chương trình khóa và thay đổi lịch; người đang phúc khảo hoặc trùng lịch vẫn được nhận | Tra minh chứng đạt/công nhận tương đương đúng CT áp dụng; kiểm tra lại tiên quyết, lịch và ngoại lệ ngay lúc phân bổ chỗ |
| Đổi “hủy” thành “kết thúc”, rồi xóa lớp để làm sạch dữ liệu | Mất lý do không tổ chức và lịch sử quyền lợi, đăng ký/học phí/lịch vẫn treo | Lưu quyết định hủy, đóng nhận đăng ký, xử lý từng đăng ký, chờ, học phí và nguồn lực; giữ liên kết hồ sơ cũ |
| Mở lại lớp hoặc tạo đăng ký mới để sửa điểm sau phúc khảo | Gộp trạng thái lớp với lần thi, tạo hồ sơ học giả hoặc cho đăng ký muộn ngoài thẩm quyền | Cập nhật đúng lần thi/kết quả bằng quyết định; giữ lịch sử điểm và lớp kết thúc. Học lại thật sự tạo đăng ký vào lớp của kỳ học phù hợp |

## Bài thực hành

Các bài độc lập, dùng Minh Hải và QLHP-MH/2026.1 trừ phần bổ sung quy tắc ghi rõ trong từng đề. Không cộng dồn người học hoặc quyết định giữa các bài.

1. **Phân loại quyền thao tác.** Xét ba bản sao độc lập của CS201-01, mỗi bản còn 40 chỗ: X có vòng đời “đề xuất”, cửa sổ “chưa mở”; Y “được mở”, “chưa mở”; Z “được mở”, “đang nhận”. Sinh viên K26 đủ tiên quyết, không trùng lịch và qua các kiểm tra khác. Lập bảng ba dòng cho biết được công bố như lớp đăng ký chính thức chưa, có được nhận ngay không, lý do và mốc cần đạt tiếp. Giả định Minh Hải chỉ công bố lớp đăng ký chính thức sau duyệt; đề xuất có thể xuất hiện ở khu khảo sát riêng.
2. **Suất cuối và yêu cầu lặp.** Lớp “được mở/đang nhận” có 39 đăng ký hiệu lực, không chỗ giữ, không hạn ngạch, chưa có hàng chờ. E01 được xử lý trước E02; cả hai đủ điều kiện và đồng ý chờ nếu hết chỗ. Sau đó E01 gửi lại cùng mã yêu cầu. Xuất bảng kết quả ba lượt xử lý gồm trạng thái yêu cầu, mã đăng ký có tạo mới hay không, số chỗ phân bổ và số người chờ; nêu hai bất biến cần kiểm thử.
3. **Nâng chờ có kiểm tra lại.** CS201-01 đang nhận, có 39 đăng ký và ba người chờ theo thứ tự W1, W2, W3, đều K26. W1 có CS102 chưa đạt chính thức và đang phúc khảo; W2 có công nhận tương đương còn hiệu lực nhưng trùng lịch bắt buộc; W3 đã đạt CS102, không trùng lịch, đủ điều kiện học lại sau khi trượt CS201 kỳ trước và qua mọi kiểm tra học vụ khác. Không ai có ngoại lệ. Riêng bài này, chính sách xét chờ cho phép bỏ qua ứng viên hiện không đủ điều kiện, ghi lý do rồi xét người kế tiếp, không tự xóa lịch sử chờ. Lập kết quả từng người, số chỗ cuối và chỉ rõ hồ sơ nào của W3 được tạo mới hoặc giữ nguyên.
4. **Sau mốc kết thúc.** CS201-01 đã hoàn tất hoạt động và chốt danh sách theo định nghĩa ở mục 3; cửa sổ đóng. F có THI-F-01 đang phúc khảo; G trượt và muốn học lại ở kỳ sau; H còn công nợ. Sau đó có quyết định sửa kết quả của F từ chưa đạt sang đạt. Lập bảng hành động cho bốn việc: kết thúc lớp, cập nhật F, xử lý nhu cầu của G, xử lý công nợ H; mỗi dòng chỉ đối tượng bị cập nhật và dữ liệu lịch sử cần giữ. Viết thêm một tiêu chí Given–When–Then chặn mở lại đăng ký lớp cũ chỉ để sửa điểm.
5. **Chốt thiếu sĩ số rồi hủy.** Tại mốc chốt, CS201-01 có 19 đăng ký hiệu lực, 4 người chờ, tối thiểu 20; không có ngoại lệ được duyệt. Một giờ sau có QD-HUY-05 do người có thẩm quyền ban hành, hủy lớp và yêu cầu phòng đào tạo phối hợp bộ phận tài chính xử lý khoản đã thu. Chưa có dữ liệu số tiền hoặc quy tắc hoàn/bù trừ. Nộp quyết định nghiệp vụ tại hai mốc, danh sách tác động tối thiểu bốn nhóm và ba tiêu chí Given–When–Then. Chỉ rõ phần nào đã kết luận được, phần nào phải chờ chính sách tài chính và chứng từ, không tự gán “đã hoàn tiền”.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **X:** chưa công bố như lớp đăng ký chính thức, chưa nhận; phải được duyệt mở và có cửa sổ hiệu lực, vì khảo sát không phải cam kết chỗ. **Y:** được công bố thông tin lớp đã duyệt, chưa nhận; chờ cửa sổ hiệu lực và dữ liệu công bố đạt yêu cầu. **Z:** được công bố và nhận sinh viên đã qua mọi kiểm tra; tạo đúng một đăng ký được chấp nhận cùng phân bổ một chỗ. Không dùng số chỗ còn lại để bỏ qua hai mốc của X/Y.
2. Lượt E01 tạo đăng ký được chấp nhận, chỗ tăng 39 → 40, chờ 0. Lượt E02 ghi một mục chờ, không tạo đăng ký được chấp nhận, chỗ vẫn 40, chờ 1. Lượt gửi lại E01 trả mã đăng ký và kết quả cũ, không tạo mới, chỗ 40, chờ 1. Hai bất biến là tổng phân bổ cộng chỗ giữ hiệu lực không vượt 40 và cùng một mã yêu cầu không tạo thêm đăng ký/chỗ. Mã cụ thể do người làm tự đặt nhưng phải được dùng nhất quán ở hai lượt E01.
3. W1 chưa qua tiên quyết do không có minh chứng đạt chính thức; W2 qua tiên quyết nhưng trượt kiểm tra lịch; lưu cả hai lý do và lịch sử chờ. W3 được xét tiếp, tái kiểm tra mọi điều kiện và nhận suất trống, tổng thành 40. Tạo lần đăng ký mới của W3 vào CS201-01 ở HK1-2026-2027; giữ lớp, lần đăng ký và lần thi kỳ trước, vì học lại không phải phục hồi lớp cũ hoặc sửa điểm cũ.
4. Được kết thúc vòng đời lớp và giữ cửa sổ đóng vì đã đủ tiêu chí tổ chức của Minh Hải. Với F, cập nhật đúng THI-F-01/kết quả và quyết định, giữ trước/sau rồi xét hệ quả tích lũy được phép. G tạo yêu cầu đăng ký mới vào lớp kỳ sau theo chính sách học lại, không đổi đăng ký cũ; H tiếp tục hồ sơ công nợ và đối soát riêng, không tự xóa nợ. Tiêu chí: **Given** lớp kết thúc và THI-F-01 có quyết định phúc khảo hợp lệ, **When** cập nhật điểm, **Then** lưu kết quả mới cùng lịch sử, lớp vẫn kết thúc và không có đăng ký mới. Các liên kết này ngăn việc sửa điểm làm phát sinh một lần học không có thật.
5. Tại mốc chốt chỉ có 19 người chính thức, chưa đủ điều kiện tổ chức thông thường; trình người có thẩm quyền quyết định, không tự chuyển “đang tổ chức”, “hủy” hoặc “kết thúc”. Một giờ sau thực thi QD-HUY-05: lớp hủy, cửa sổ đóng, ghi hiệu lực và thẩm quyền. Nhóm tác động gồm 19 đăng ký, 4 mục chờ, khoản học phí đã thu, lịch/giảng viên/phòng và thông tin quyền lợi người học. Ba tiêu chí: (a) **Given** 19 đăng ký + 4 chờ, **When** chốt sĩ số, **Then** số chính thức là 19 và kết quả không đủ tối thiểu; (b) **Given** QD-HUY-05 hiệu lực, **When** hủy, **Then** chặn đăng ký mới, cập nhật lý do cho đăng ký/chờ và giữ lịch sử; (c) **Given** đã thu học phí nhưng thiếu căn cứ điều chỉnh, **When** xử lý hậu quả hủy, **Then** ghi việc tài chính cần xử lý và liên kết quyết định, chưa đánh dấu đã hoàn/bù trừ. Số tiền và phương án chỉ được chốt sau đối soát và chính sách có hiệu lực.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng bối cảnh Minh Hải và giả định mỗi ca dưới đây độc lập.

1. CS201-01 đã được duyệt nhưng cửa sổ đăng ký chưa mở. Sinh viên gửi yêu cầu, hệ thống báo “lớp còn 40 chỗ nên đăng ký thành công”. Sai ở điều kiện nào?
2. Lớp có 19 người được chấp nhận và 4 người chờ tại mốc chốt. Nhân viên đề nghị đánh dấu “đủ 23 người” để mở. Cần xử lý thế nào?
3. Lớp đã có 39 người. Hai yêu cầu đủ điều kiện cùng đến; không có hạn ngạch hoặc chỗ giữ. Kết quả nào phải được bảo đảm?
4. A thuộc K26 có CS102 đang phúc khảo, chưa đạt chính thức. B có quyết định công nhận tương đương CS102 hợp lệ. Cả hai xin CS201-01 khi còn chỗ. Ai vượt kiểm tra tiên quyết theo giả định của bài?
5. Lớp đã kết thúc tổ chức, một điểm thi được sửa sau phúc khảo. Có cần mở lại đăng ký lớp không?
6. Lớp bị hủy sau khi có người đóng học phí. Vì sao chỉ đổi trạng thái lớp sang “hủy” là chưa đủ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Còn chỗ chỉ là một điều kiện. Chưa có cửa sổ đăng ký hiệu lực nên không chấp nhận đăng ký chính thức.
2. Chỉ có 19 đăng ký hiệu lực. Xét ngoại lệ được phép hoặc phương án không tổ chức; không cộng người chờ vào sĩ số chính thức.
3. Chỉ tối đa một người được phân bổ suất cuối trong điều kiện đã nêu. Người còn lại nhận kết quả hết chỗ hoặc vào hàng chờ theo chính sách; không được vượt 40.
4. A chưa vượt tiên quyết vì chưa có kết quả đạt chính thức; B vượt riêng kiểm tra này nhờ quyết định công nhận tương đương hợp lệ. B vẫn phải qua các kiểm tra khác trước khi được nhận.
5. Không. Cập nhật kết quả, quyết định và các hệ quả học vụ được phép; giữ trạng thái tổ chức lớp theo định nghĩa đã chọn.
6. Còn phải xử lý lần đăng ký, chuyển lớp nếu có, học phí, lịch, danh sách chờ và thông tin cho người bị ảnh hưởng. Chỉ đổi nhãn không tự giải quyết các quyền lợi và nghĩa vụ đã phát sinh.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được học phần CS201, lớp CS201-01, kỳ học, lần đăng ký và lần thi trong từng tình huống.
- [ ] Có bảng tổ hợp vòng đời/cửa sổ; chặn đề xuất hoặc hủy mà vẫn nhận đăng ký chính thức.
- [ ] Mỗi chuyển trạng thái xác định người có thẩm quyền, điều kiện, thời điểm hiệu lực và hệ quả.
- [ ] Quyết định đăng ký truy được QLHP-MH/2026.1 và chương trình áp dụng cho khóa của người học, không lấy chương trình của lớp dùng chung thay thế.
- [ ] Thử đúng ranh giới đóng cửa sổ và yêu cầu đang dở; kết quả nhất quán với quy tắc được cơ sở duyệt.
- [ ] Ca 39/40 với hai yêu cầu chỉ cấp tối đa một suất; gửi lại cùng yêu cầu không tạo thêm đăng ký hoặc trừ thêm chỗ.
- [ ] Sĩ số tại mốc chốt loại người chờ, người đã rút và bản ghi chỉ mới gửi; phân biệt số lịch sử với phân bổ còn hiệu lực.
- [ ] Nâng chờ kiểm tra lại tiên quyết/công nhận tín chỉ, lịch hiện hành và ngoại lệ; có kết quả cho cả ca không đủ điều kiện.
- [ ] Hủy lớp có quyết định và phương án cho đăng ký, chờ, học phí, lịch và thông tin người học; không xóa lịch sử.
- [ ] Phúc khảo cập nhật đúng lần thi và quyết định; học lại tạo lần đăng ký mới ở lớp phù hợp, không mở lại lớp cũ.
- [ ] Kết thúc lớp không tự đồng nghĩa điểm đã đạt, hồ sơ thi đã khóa hoặc học phí đã tất toán.
- [ ] Thay đổi chính sách, chương trình hoặc lịch có phạm vi ảnh hưởng và quy tắc chuyển tiếp; không âm thầm xét lại toàn bộ quyết định cũ.

## Điểm chốt

Một mô hình tốt phải giải thích được **lớp có được tổ chức không**, **có đang nhận yêu cầu không**, **ai thực sự có chỗ** và **việc nào còn tồn sau khi kết thúc**.

Khi phân tích, luôn kiểm chứng bằng lớp, kỳ học, lần đăng ký và lần thi cụ thể. Mỗi quyết định phải có chương trình áp dụng cho người học, chính sách của cơ sở đào tạo và phiên bản có hiệu lực. Nhờ đó, bốn nhãn trạng thái mới phản ánh đúng quyền lợi học tập thay vì chỉ là các giá trị để hiển thị.

## Tài liệu tham khảo

1. **[Bộ GDĐT, Thông tư 08/2021/TT-BGDĐT: Quy chế đào tạo trình độ đại học, bản công bố trên Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/default.aspx?docid=203159&pageid=27160).** Tra khung lập kế hoạch giảng dạy, tổ chức đăng ký học tập, đánh giá và trách nhiệm xây dựng quy chế của cơ sở đào tạo. Khi áp dụng thật, đối chiếu văn bản sửa đổi/đính chính, phạm vi khóa học và quy chế cơ sở có hiệu lực; các nhãn trạng thái và ngưỡng 20/40 trong bài là giả định Minh Hải, không phải trích quy định chung.
2. **[1EdTech, OneRoster 1.2 Rostering Service Information Model](https://www.imsglobal.org/sites/default/files/spec/oneroster/v1p2/rostering-informationmodel/OneRosterv1p2RosteringService_InfoModelv1p0.html).** Tra quan hệ Course, Class, AcademicSession và Enrollment khi đối chiếu mô hình học phần, lớp, kỳ và tham gia lớp; không lấy trường trạng thái trao đổi dữ liệu làm vòng đời học vụ của Minh Hải.
3. **[Ed-Fi Alliance, Data Standard 5: Teaching and Learning Domain, Best Practices](https://docs.ed-fi.org/reference/data-exchange/data-standard/5/model-reference/teaching-and-learning-domain/best-practices/).** Tra cách tách Course–CourseOffering–Section trong tổ chức dạy học; dùng như tham chiếu mô hình dữ liệu giáo dục, không coi chuẩn hướng tới giáo dục phổ thông này là quy chế mở lớp đại học hoặc quy tắc đóng đăng ký.

