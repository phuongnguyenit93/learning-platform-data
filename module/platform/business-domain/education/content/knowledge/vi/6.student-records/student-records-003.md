# Hồ sơ theo học của từng chương trình

> **Trọng tâm bài học:** phân tích hồ sơ gắn một người học với từng chương trình, khóa tuyển và bộ yêu cầu áp dụng, không đồng nhất hồ sơ đó với danh tính cá nhân. **Nguyên tắc cốt lõi:** mọi quyền theo học, tiến độ và thay đổi học vụ phải truy được đúng hồ sơ, thời điểm hiệu lực, chương trình và phiên bản chính sách của cơ sở; không ghi đè lịch sử để làm khớp trạng thái hiện tại.

## Mục tiêu học tập

- Phân biệt người học, hồ sơ theo học, phiên bản chương trình, học phần, lớp học phần, kỳ học, lần đăng ký và lần thi trong một tình huống học song song.
- Xác định phạm vi và thời điểm hiệu lực của quyết định bảo lưu, tiếp tục học hoặc chuyển chương trình mà không làm mất lịch sử.
- Truy vết một yêu cầu chương trình đến kết quả nguồn và quyết định công nhận, đồng thời kiểm chứng không đếm trùng tín chỉ.
- Kiểm chứng quyền đăng ký bằng chương trình áp dụng cho khóa, trạng thái hồ sơ, lịch toàn người học và sức chứa lớp tại lúc xác nhận.
- Lập danh sách ảnh hưởng khi phúc khảo hoặc quyết định nhập muộn làm thay đổi căn cứ, tách phần xử lý được khỏi phần cần chính sách hồi tố.

## 1. Mục tiêu và phạm vi

Một người có thể theo học hai chương trình, đổi ngành, bảo lưu rồi quay lại học, hoặc tiếp tục một chương trình mới sau khi đã tốt nghiệp. Nếu hệ thống chỉ lưu một trường “ngành hiện tại” và một trường “trạng thái sinh viên”, lịch sử đào tạo sẽ bị mất và các quyết định học vụ có thể áp dụng nhầm đối tượng.

**Hồ sơ theo học** ghi nhận quan hệ đào tạo của một người học với một chương trình tại một cơ sở đào tạo, kèm khóa tuyển, chương trình áp dụng, diễn biến theo học và căn cứ ra quyết định. Đây là đối tượng nghiệp vụ trung tâm để trả lời:

- Người này đang học chương trình nào, tại cơ sở nào, theo khóa nào?
- Bộ yêu cầu chương trình và phiên bản chính sách nào áp dụng cho hồ sơ đó?
- Trong một kỳ cụ thể, người học có được đăng ký học phần, thi hoặc xét tốt nghiệp không?
- Kết quả học tập và tín chỉ được công nhận đang đáp ứng những yêu cầu nào?
- Một lần chuyển chương trình, bảo lưu hoặc thôi học đã làm thay đổi điều gì, từ thời điểm nào?

Bài học thuộc miền phân tích nghiệp vụ giáo dục và đào tạo. Nội dung tập trung vào ý nghĩa, vòng đời và tính nhất quán của hồ sơ theo học, không trình bày lại phương pháp BA cơ bản.

> Tất cả cơ sở, mã chương trình, thời hạn và chính sách bên dưới là **dữ liệu giả định để học phân tích**. Khi triển khai thực tế phải dùng quy định được phê duyệt của đúng cơ sở đào tạo, đúng đối tượng và phiên bản hiệu lực. Không coi ví dụ là quy chế chung cho mọi trường.

## 2. Đặt đúng ranh giới đối tượng

### 2.1. Một người không đồng nghĩa với một hồ sơ theo học

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Người học | Danh tính của cá nhân, dùng để đối chiếu và tránh trùng người | Người học `NH-0081` |
| Hồ sơ theo học | Quan hệ theo học một chương trình trong một phạm vi đào tạo xác định | `HS-CNTT-0081` của chương trình Công nghệ thông tin |
| Chương trình đào tạo | Đối tượng được tổ chức đào tạo và cấp văn bằng/chứng nhận theo phạm vi đã xác định | `CT-CNTT` |
| Phiên bản chương trình | Bộ yêu cầu cụ thể: học phần, nhóm tự chọn, số tín chỉ, quan hệ tiên quyết, chuẩn đầu ra | `CT-CNTT-2026.1` |
| Khóa tuyển | Nhóm tuyển/nhập học mà hồ sơ thuộc về | `K2026` |
| Kỳ học | Khoảng tổ chức hoạt động đào tạo, có mốc đăng ký, học, thi và chốt kết quả | `HK-2027-1` |
| Học phần | Đơn vị nội dung học thuật trong danh mục | `HP-CSDL`, 3 tín chỉ |
| Lớp học phần | Một lần mở học phần trong kỳ, có lịch và sức chứa | `LHP-CSDL-271-A` |
| Lần đăng ký | Quan hệ đăng ký cụ thể của hồ sơ theo học với lớp học phần | `DK-9001` |
| Lần thi | Một lần dự thi được tổ chức và ghi nhận theo quy định thi | `THI-9001-01` |

Một hồ sơ theo học có nhiều lần đăng ký. Một lần đăng ký có thể gắn với nhiều lần thi nếu quy chế cho phép. Học lại thường tạo lần đăng ký mới; thi lại có thể vẫn thuộc lần đăng ký trước. Cách tổ chức cụ thể cần được xác nhận theo chính sách của cơ sở.

Không dùng mã học phần thay cho mã lớp học phần. Không dùng mã lớp học phần để đại diện cho toàn bộ lịch sử học lại. Không dùng điểm một lần thi làm ngay “kết quả cuối cùng của học phần” khi còn bước tổng hợp, phê duyệt hoặc phúc khảo.

### 2.2. Ví dụ hai hồ sơ của cùng một người

Người học `NH-0081` có:

- `HS-CNTT-0081`: học Công nghệ thông tin, khóa K2026, chương trình áp dụng `CT-CNTT-2026.1`.
- `HS-NNA-0081`: học Ngôn ngữ Anh, khóa K2027, chương trình áp dụng `CT-NNA-2027.1`.

Hồ sơ Công nghệ thông tin đang bảo lưu không tự động làm hồ sơ Ngôn ngữ Anh cũng bảo lưu. Nếu cơ sở có quy định đình chỉ ở cấp toàn người học thì phải có quyết định riêng, chỉ rõ phạm vi tác động đến cả hai hồ sơ.

Danh tính cá nhân có thể dùng chung; trạng thái theo học, tiến độ, điều kiện tốt nghiệp và nghĩa vụ tài chính phải xác định đúng phạm vi. Trạng thái tổng quan của một người chỉ là kết quả tổng hợp để hiển thị, không được thay thế trạng thái nghiệp vụ của từng hồ sơ.

## 3. Hồ sơ phải giữ được những nhóm thông tin nào?

Không nhất thiết gom mọi dữ liệu vào một bảng hoặc một màn hình. Điều quan trọng là hồ sơ liên kết được các thông tin cần thiết, có nguồn gốc và truy vết được quyết định.

| Nhóm thông tin | Nội dung cốt lõi | Câu hỏi nghiệp vụ được giải đáp |
|---|---|---|
| Định danh và phạm vi | Mã hồ sơ, người học, cơ sở đào tạo, chương trình, đơn vị quản lý, hình thức đào tạo nếu có | Đang xử lý đúng hồ sơ hay chỉ đúng người? |
| Căn cứ bắt đầu | Hồ sơ tuyển sinh/nhập học liên quan, quyết định tiếp nhận, ngày bắt đầu, khóa tuyển | Vì sao người học được đưa vào chương trình này? |
| Chương trình áp dụng | Phiên bản chương trình, phạm vi áp dụng, lịch sử chuyển đổi và phương án chuyển tiếp | Tiến độ đang được so với bộ yêu cầu nào? |
| Chính sách học vụ | Căn cứ chính sách theo từng loại quyết định, hiệu lực và ngoại lệ được duyệt | Vì sao hồ sơ được phép hoặc bị từ chối một hành động? |
| Diễn biến theo học | Trạng thái, kỳ và ngày hiệu lực, lý do, quyết định, người phê duyệt | Tại thời điểm đó người học có đang được theo học không? |
| Kết quả và tiến độ | Liên kết lần đăng ký, lần thi, kết quả đã duyệt, tín chỉ công nhận, ánh xạ vào yêu cầu | Còn thiếu yêu cầu nào của chương trình? |
| Giới hạn và điều kiện | Thời gian đào tạo còn lại, cảnh báo, hạn chế đăng ký, yêu cầu bổ sung | Có điều kiện nào ngăn bước tiếp theo? |
| Hoàn tất | Hồ sơ xét tốt nghiệp, kết luận, quyết định công nhận, ngày kết thúc quan hệ theo học | Đã đủ điều kiện hay đã có quyết định tốt nghiệp? |
| Dấu vết xử lý | Thời điểm ghi nhận, nguồn dữ liệu, bản sửa, người thực hiện, căn cứ thay đổi | Ai đã đổi gì và dựa vào đâu? |

### 3.1. Không lưu một “phiên bản quy chế” duy nhất cho mọi việc

Một hồ sơ có thể đồng thời chịu:

- Bộ yêu cầu chương trình gắn với khóa tuyển.
- Chính sách đăng ký học phần đang áp dụng cho kỳ đăng ký.
- Chính sách đánh giá kết quả và học lại theo phạm vi được quy định.
- Chính sách công nhận tín chỉ của đợt xét tương ứng.
- Quy tắc chuyển tiếp khi cơ sở ban hành phiên bản mới.

Vì vậy, trường “quy chế hiện tại” thường không đủ để giải thích mọi quyết định. Mỗi quyết định cần xác định **loại chính sách, cơ sở ban hành, phiên bản, thời điểm áp dụng, đối tượng áp dụng và điều khoản chuyển tiếp**, nếu có.

Không tự động chuyển toàn bộ hồ sơ khóa cũ sang bộ yêu cầu chương trình mới chỉ vì phiên bản mới đã có hiệu lực. Ngược lại, cũng không mặc định mọi chính sách về đăng ký và thi đều bị đóng băng theo năm nhập học. Phải đọc đúng phạm vi áp dụng đã được cơ sở phê duyệt.

### 3.2. Khóa tuyển và nhóm học cùng hiện tại có thể khác nhau

Người học K2026 bảo lưu một năm rồi học cùng một số lớp của K2027 vẫn có thể thuộc khóa tuyển K2026. “Đang học cùng khóa nào”, “khóa tuyển nào” và “chương trình nào đang áp dụng” là ba câu hỏi khác nhau.

Nếu cơ sở yêu cầu chuyển sang chương trình mới khi quay lại học, cần lưu quyết định chuyển tiếp và bảng đối chiếu yêu cầu. Không sửa khóa tuyển để đạt kết quả giống mong muốn trên báo cáo.

## 4. Vòng đời: trạng thái phản ánh quyết định có hiệu lực

Tên trạng thái dưới đây là một thiết kế minh họa, cần thống nhất với cơ sở trước khi dùng:

```mermaid
stateDiagram-v2
    [*] --> ChoHoanTatNhapHoc
    ChoHoanTatNhapHoc --> DangTheoHoc: Hoàn tất tiếp nhận
    ChoHoanTatNhapHoc --> KhongTiepNhan: Không đủ điều kiện hoặc hủy tiếp nhận
    DangTheoHoc --> BaoLuu: Quyết định bảo lưu có hiệu lực
    BaoLuu --> DangTheoHoc: Quyết định tiếp tục học có hiệu lực
    DangTheoHoc --> ThoiHoc: Quyết định thôi học
    BaoLuu --> ThoiHoc: Quyết định thôi học
    DangTheoHoc --> TotNghiep: Quyết định công nhận tốt nghiệp
```

Sơ đồ không khẳng định mọi cơ sở phải có đúng những trạng thái trên. “Đình chỉ”, “tạm dừng”, “chuyển đi” hoặc “hoàn thành chương trình nhưng chưa được công nhận tốt nghiệp” có thể cần được mô hình hóa riêng tùy chính sách.

### 4.1. Tách trạng thái, hạn chế và hồ sơ đề nghị

Ba thông tin sau có thể cùng tồn tại:

- Trạng thái theo học: đang theo học.
- Hạn chế: không được đăng ký thêm do một điều kiện chưa hoàn tất.
- Hồ sơ đề nghị: đang chờ duyệt bảo lưu.

Việc nộp đơn bảo lưu không tự động làm hồ sơ chuyển sang bảo lưu. Việc bị chặn đăng ký không luôn có nghĩa là thôi học. Việc đủ tín chỉ không có nghĩa là đã tốt nghiệp.

Nếu dồn cả ba vào một ô trạng thái, hệ thống dễ mất thông tin: thay “đang theo học” bằng “chờ bảo lưu” sẽ khiến các nghiệp vụ không biết người học hiện còn quyền học hay không.

### 4.2. Mỗi chuyển trạng thái cần một hợp đồng nghiệp vụ

Ví dụ chuyển sang bảo lưu phải làm rõ:

1. Ai có quyền đề nghị, kiểm tra và phê duyệt?
2. Điều kiện và hồ sơ minh chứng nào bắt buộc?
3. Quyết định có hiệu lực theo ngày hay từ đầu một kỳ?
4. Lần đăng ký đã xác nhận được giữ, rút hay chuyển sang xử lý riêng?
5. Kết quả học tập đã chốt có được giữ nguyên không?
6. Thời gian bảo lưu có được tính vào giới hạn đào tạo không?
7. Nghĩa vụ học phí được xử lý theo chính sách nào?
8. Khi quay lại học, chương trình nào tiếp tục áp dụng?

Không mặc định “bảo lưu” sẽ xóa đăng ký hoặc hoàn học phí. Các tác động cần có quy tắc riêng, đối chiếu được với quyết định và trạng thái của từng đối tượng liên quan.

### 4.3. Phân biệt thời điểm hiệu lực và thời điểm ghi nhận

Một quyết định được nhập hệ thống ngày 12/09 nhưng có hiệu lực từ 01/09 cần lưu cả hai mốc:

- **Thời điểm hiệu lực nghiệp vụ:** từ khi nào quyền theo học thay đổi.
- **Thời điểm ghi nhận:** khi nào hệ thống biết và lưu thay đổi.

Khi phát sinh đăng ký trong khoảng 01/09 đến 12/09, không âm thầm xóa giao dịch cũ. Phải xác định cách xử lý hồi tố theo chính sách, giữ căn cứ và thông báo các bộ phận liên quan. Báo cáo “trạng thái tại 05/09 theo dữ liệu đã biết lúc đó” có thể khác báo cáo “trạng thái tại 05/09 sau khi đã cập nhật quyết định”.

## 5. Giữ lịch sử khi chuyển chương trình, học song song và quay lại học

### 5.1. Chuyển chương trình không phải chỉ đổi mã ngành

Giả sử `NH-0081` chuyển từ Công nghệ thông tin sang Hệ thống thông tin. Cần phân tích ít nhất:

- Quan hệ theo học cũ kết thúc hay được tiếp tục dưới chương trình đích?
- Có cấp mã hồ sơ theo học mới không?
- Khóa tuyển và giới hạn thời gian đào tạo được xác định lại thế nào?
- Những kết quả nào được công nhận cho chương trình đích?
- Học phí, đăng ký còn hiệu lực và yêu cầu đang chờ xử lý thuộc hồ sơ nào?
- Từ kỳ nào chương trình đích bắt đầu áp dụng?

Có hai mô hình hợp lệ tùy tổ chức:

| Mô hình | Cách lưu | Điều kiện để không mất lịch sử |
|---|---|---|
| Tạo hồ sơ theo học mới | Hồ sơ nguồn kết thúc/chuyển đi; hồ sơ đích liên kết quyết định tiếp nhận | Giữ liên kết nguồn-đích, quyết định và kết quả được công nhận |
| Giữ mã hồ sơ nhưng tạo giai đoạn theo chương trình | Một mã hồ sơ chứa các giai đoạn có hiệu lực riêng | Không ghi đè chương trình cũ; mọi quyết định và kết quả vẫn xác định được giai đoạn |

Cơ sở phải chọn rõ cách hiểu. Không vừa giữ một mã hồ sơ với một chương trình hiện tại, vừa xóa lịch sử chương trình nguồn.

### 5.2. Học song song cần phạm vi sở hữu rõ

Hai hồ sơ học song song phải phân biệt:

- Hồ sơ dùng để đăng ký từng lớp học phần.
- Chương trình có thể sử dụng kết quả đó.
- Quyết định công nhận hoặc quy tắc dùng chung kết quả.
- Cách tính khối lượng học tối đa và cách kiểm tra trùng lịch trên toàn người học.
- Đơn vị chịu trách nhiệm thu học phí và theo dõi công nợ.

Một kết quả được dùng cho hai chương trình không tạo ra hai lần học hoặc hai lần thi giả. Cần giữ một nguồn kết quả thật và các quan hệ sử dụng/công nhận vào từng hồ sơ theo chính sách. Một khoản phải thu cũng không được nhân đôi chỉ vì kết quả phục vụ hai chương trình.

### 5.3. Quay lại học khác với nhập học mới

Người học quay lại sau bảo lưu có thể tiếp tục hồ sơ cũ nếu quyết định và quy chế cho phép. Người đã thôi học rồi trúng tuyển lại có thể cần hồ sơ mới, kèm thủ tục công nhận kết quả trước đây.

Không chỉ tìm thấy mã người học cũ rồi tự kích hoạt lại hồ sơ. Căn cứ quyết định tiếp nhận và chính sách của cơ sở mới quyết định quan hệ theo học nào được mở.

## 6. Hồ sơ theo học tham gia các quyết định học vụ như thế nào?

Hồ sơ là **ngữ cảnh ra quyết định**, không thay thế lớp học phần, lần đăng ký hoặc lần thi.

### 6.1. Đăng ký học phần

Khi tiếp nhận yêu cầu đăng ký, hệ thống cần xác định:

1. Đúng người học và đúng hồ sơ theo học.
2. Hồ sơ có quyền đăng ký trong kỳ theo trạng thái và hạn chế có hiệu lực.
3. Học phần đáp ứng yêu cầu của chương trình áp dụng hoặc được phép học ngoài chương trình.
4. Điều kiện tiên quyết, học trước, song hành được hiểu theo đúng chương trình và chính sách.
5. Kết quả dùng làm bằng chứng đã đủ mức phê duyệt theo quy định.
6. Lịch của lớp không xung đột với các cam kết khác thuộc phạm vi phải kiểm tra.
7. Sức chứa và chính sách ưu tiên/danh sách chờ còn cho phép tiếp nhận.
8. Khi xác nhận cuối cùng, các điều kiện có thể thay đổi phải được kiểm tra lại.

Lịch cần kiểm tra có thể thuộc cả hai hồ sơ của cùng một người. Nếu hệ thống chỉ kiểm tra trong hồ sơ đang đăng ký, người học song song có thể bị xếp hai lớp cùng giờ.

**Tranh suất cuối** là cạnh tranh ở lớp học phần, không phải ở hồ sơ theo học. Hai yêu cầu cùng thấy còn một chỗ không được cùng xác nhận thành công. Cần một điểm xác nhận thống nhất sức chứa; yêu cầu còn lại bị từ chối hoặc chuyển danh sách chờ theo chính sách.

**Danh sách chờ** phải chỉ rõ người học, hồ sơ, lớp, trạng thái yêu cầu, thứ tự/diện ưu tiên và thời hạn giữ chỗ nếu có. Đang chờ không đồng nghĩa đã đăng ký thành công. Khi có chỗ, trạng thái hồ sơ, tiên quyết và trùng lịch có thể đã thay đổi nên phải kiểm tra lại trước khi xác nhận.

### 6.2. Học lại, thi lại và phúc khảo

| Tình huống | Đối tượng cần ghi nhận | Điều không được làm |
|---|---|---|
| Học lại cùng học phần ở kỳ sau | Lần đăng ký mới, lớp mới, liên kết lịch sử cùng học phần | Ghi đè lần đăng ký cũ |
| Thi lại trong phạm vi lần đăng ký cũ | Lần thi mới nếu chính sách cho phép | Tạo một học phần mới chỉ vì có lần thi mới |
| Phúc khảo | Hồ sơ phúc khảo, kết quả xem xét, bản điều chỉnh đã duyệt | Sửa trực tiếp điểm cũ mà mất căn cứ |
| Chọn kết quả để tính tiến độ | Quy tắc lựa chọn kết quả và phiên bản chính sách | Mặc định luôn lấy điểm cao nhất hoặc điểm mới nhất |

Sau phúc khảo, cần xác định tác động tới điểm tổng kết học phần, tín chỉ tích lũy, điều kiện tiên quyết, cảnh báo học tập và hồ sơ xét tốt nghiệp. Không phải mọi thay đổi điểm đều dẫn đến cùng một tác động.

Nếu một đăng ký trước đây được duyệt dựa trên điểm khi đó hợp lệ, việc sửa điểm về sau cần quy tắc xử lý riêng. Không tự động hủy mọi đăng ký phía sau chỉ vì chạy lại điều kiện tiên quyết cho toàn bộ lịch sử.

### 6.3. Công nhận tín chỉ và theo dõi tiến độ

Tách ba lớp thông tin:

1. **Bằng chứng nguồn:** kết quả học phần tại cơ sở, bảng điểm chuyển đến, chứng chỉ hoặc kết quả đã được xác minh.
2. **Quyết định công nhận:** cơ quan/người có thẩm quyền, phạm vi, ngày hiệu lực, chính sách và kết luận.
3. **Ánh xạ vào yêu cầu chương trình:** kết quả được dùng cho học phần hoặc nhóm yêu cầu nào của hồ sơ đích.

Ví dụ, một học phần 3 tín chỉ đã đạt có thể được công nhận thay cho một yêu cầu bắt buộc 3 tín chỉ. Đây không phải thêm 3 tín chỉ nguồn mới rồi cộng tiếp 3 tín chỉ công nhận thành 6.

Cần làm rõ trường hợp một kết quả đáp ứng nhiều yêu cầu: cơ sở có cho phép dùng đồng thời hay phải phân bổ vào một nhóm duy nhất? Tổng tín chỉ hoàn thành không thể xác định chỉ bằng cách cộng mọi dòng “đạt” trên màn hình.

### 6.4. Học phí và xét tốt nghiệp

Hồ sơ theo học cung cấp bối cảnh cho chính sách học phí, nhưng số tiền phải thu vẫn cần nguồn phát sinh như lần đăng ký, quyết định miễn giảm hoặc khoản thu theo chương trình.

Khi xét tốt nghiệp, phải phân biệt:

- Đã học đủ số tín chỉ tổng.
- Đã đáp ứng đúng các nhóm bắt buộc/tự chọn của phiên bản chương trình.
- Đã hoàn tất chuẩn đầu ra và các điều kiện bổ sung.
- Đã được kiểm tra các điều kiện khác theo chính sách áp dụng.
- Đã có quyết định công nhận tốt nghiệp.

Điều kiện tài chính có chặn xét hoặc công nhận tốt nghiệp hay không phải dựa trên quy định cụ thể của cơ sở. Không coi đây là điều kiện mặc định cho mọi chương trình.

## 7. Sản phẩm mẫu: hồ sơ theo học và bộ kết luận có căn cứ

### 7.1. Dữ kiện giả định

Cơ sở `CS-MH` ban hành các chính sách học tập sau:

| Mã/phiên bản | Phạm vi áp dụng trong ví dụ |
|---|---|
| `CT-CNTT-2026.1` | Chương trình cho hồ sơ CNTT khóa K2026; Cơ sở dữ liệu là học phần bắt buộc 3 tín chỉ |
| `CT-NNA-2027.1` | Chương trình cho hồ sơ NNA khóa K2027; Tin học ứng dụng là học phần bắt buộc 3 tín chỉ |
| `DK-2027.1` | Đăng ký kỳ HK-2027-1: tiên quyết phải có kết quả đạt đã chốt hoặc tín chỉ được công nhận và được phép dùng làm tiên quyết; không cho trùng buổi học của cùng người |
| `HL-2026.1` | Học lại cho khóa K2026: giữ tất cả lần học, dùng kết quả đạt gần nhất để đáp ứng yêu cầu và tính điểm theo phạm vi quy định |
| `CN-2027.1` | Công nhận tín chỉ cho đợt xét năm 2027: quyết định phải nêu hồ sơ đích, yêu cầu được thay thế và quyền dùng kết quả làm tiên quyết |
| `BL-2026.1` | Bảo lưu: có hiệu lực theo kỳ ghi trong quyết định; hồ sơ bảo lưu không được đăng ký mới trong kỳ đó |

Quy tắc ở bảng chỉ có giá trị trong tình huống này. Ví dụ không định nghĩa đầy đủ cách tính điểm trung bình hoặc giới hạn đào tạo.

Người học `NH-0081` có hai hồ sơ:

- `HS-CNTT-0081`: K2026, áp dụng `CT-CNTT-2026.1`, bảo lưu từ đầu kỳ HK-2027-1 theo quyết định `QD-BL-18`.
- `HS-NNA-0081`: K2027, áp dụng `CT-NNA-2027.1`, đang theo học trong kỳ HK-2027-1.

Trong hồ sơ CNTT, người học đã có hai lần đăng ký Cơ sở dữ liệu:

| Lần đăng ký | Lớp/kỳ | Kết quả đã chốt |
|---|---|---|
| `DK-CSDL-01` | `LHP-CSDL-261-A`, HK-2026-1 | Không đạt |
| `DK-CSDL-02` | `LHP-CSDL-262-B`, HK-2026-2 | Đạt |

Quyết định `QD-CN-09`, theo `CN-2027.1`, cho phép dùng kết quả đạt của `DK-CSDL-02` để đáp ứng học phần Tin học ứng dụng của hồ sơ NNA, quy đổi 3 tín chỉ và được dùng làm bằng chứng tiên quyết. Việc công nhận không sao chép các lần thi của CNTT thành các lần thi mới cho NNA.

### 7.2. Các quyết định cần rút ra

**Yêu cầu A:** Đăng ký một lớp mới vào HK-2027-1 bằng hồ sơ CNTT.

Kết luận: từ chối theo trạng thái bảo lưu có hiệu lực và `BL-2026.1`. Không dùng trạng thái “đang học” của hồ sơ NNA để mở quyền đăng ký cho hồ sơ CNTT.

**Yêu cầu B:** Đăng ký một học phần NNA yêu cầu đạt Tin học ứng dụng.

Kết luận về tiên quyết: có bằng chứng từ `QD-CN-09`, nếu quyết định đã có hiệu lực tại thời điểm đăng ký. Không chỉ tra danh sách điểm nguồn rồi kết luận người học “từng học Cơ sở dữ liệu” là đủ. Đăng ký chỉ được xác nhận nếu các điều kiện khác cũng đạt.

**Yêu cầu C:** Tính tiến độ CNTT và NNA.

- CNTT: yêu cầu Cơ sở dữ liệu được đáp ứng bởi lần đăng ký đạt gần nhất theo `HL-2026.1`; lịch sử không đạt vẫn còn.
- NNA: Tin học ứng dụng được đáp ứng qua quyết định công nhận 3 tín chỉ.
- Không cộng hai lần đăng ký CNTT thành 6 tín chỉ hoàn thành Cơ sở dữ liệu.
- Không cộng thêm một bản sao điểm NNA vào tổng CNTT.

**Yêu cầu D:** Hai người đăng ký lớp NNA chỉ còn một chỗ.

Hồ sơ theo học xác định điều kiện của từng người. Cơ chế xác nhận sức chứa của lớp quyết định ai chiếm chỗ hợp lệ. Yêu cầu còn lại xử lý theo `DK-2027.1` và chính sách danh sách chờ nếu cơ sở đã định nghĩa; không suy ra quy tắc ưu tiên chưa có trong dữ kiện.

**Yêu cầu E:** Điểm nguồn của `DK-CSDL-02` có thay đổi sau phúc khảo.

Phải giữ phiên bản kết quả cũ và mới, căn cứ phê duyệt và thời điểm hiệu lực. Đồng thời tạo việc rà soát ảnh hưởng đến `QD-CN-09`, tiến độ hai hồ sơ và các đăng ký có sử dụng tiên quyết. Dữ kiện hiện tại chưa có chính sách hồi tố, nên chưa đủ cơ sở tự hủy công nhận tín chỉ hoặc các đăng ký đã duyệt.

### 7.3. Đầu ra hoàn chỉnh cho luồng đăng ký của hồ sơ NNA

Để khép kín yêu cầu B, bổ sung dữ kiện giả định trong cùng cơ sở: tại thời điểm `t0` thuộc HK-2027-1, `QD-CN-09` đã có hiệu lực; `CT-NNA-2027.1` quy định `HP-UDNN` thuộc chương trình và yêu cầu đạt Tin học ứng dụng. Lớp `LHP-UDNN-271-A` mở học phần này, học thứ Ba 08:00–10:00, còn đúng một chỗ. Lịch hiện có trên toàn người học không trùng, hồ sơ NNA không có hạn chế đăng ký khác và các điều kiện còn lại của `DK-2027.1` đều đạt.

**Sản phẩm bàn giao: biên bản xử lý `RQ-NNA-0081-01` tại `t0`.** Bảng sau là nội dung cần lưu/hiển thị, không phải kết luận chỉ dựa vào tên người học.

| Thành phần đầu ra | Giá trị/kết luận được chấp nhận |
|---|---|
| Chủ thể và đích | `NH-0081` / `HS-NNA-0081` / `CS-MH` / K2027 / `CT-NNA-2027.1` |
| Đối tượng đăng ký | HK-2027-1, học phần `HP-UDNN`, lớp `LHP-UDNN-271-A`; tạo lần đăng ký `DK-UDNN-01` |
| Kiểm tra trạng thái | Hồ sơ NNA đang theo học tại `t0`; quyết định bảo lưu `QD-BL-18` chỉ thuộc hồ sơ CNTT nên không chặn nhầm |
| Bằng chứng tiên quyết | Yêu cầu Tin học ứng dụng của chương trình NNA → `QD-CN-09` theo `CN-2027.1` → kết quả đạt đã chốt của `DK-CSDL-02`; quyền dùng làm tiên quyết đã được ghi rõ |
| Lịch và sức chứa | Không trùng lịch toàn người học; tại điểm xác nhận cuối cùng còn một chỗ và chỉ yêu cầu này chiếm được chỗ đó |
| Kết quả xử lý | Xác nhận `DK-UDNN-01` cho hồ sơ NNA, lưu `t0`, căn cứ `DK-2027.1` và các bằng chứng trên; chỗ còn lại của lớp từ 1 thành 0 |
| Khi gửi lại cùng yêu cầu | Trả về cùng kết quả và `DK-UDNN-01`, không sinh lần đăng ký hoặc chiếm thêm một suất |
| Tác động tới tiến độ | Yêu cầu Tin học ứng dụng của NNA được đáp ứng 3 tín chỉ qua công nhận; `DK-UDNN-01` mới được xác nhận chưa phải kết quả đạt của `HP-UDNN` |
| Kiểm tra sau xử lý | Hồ sơ CNTT vẫn bảo lưu và còn nguyên hai lần đăng ký Cơ sở dữ liệu; không tạo lần thi NNA từ kết quả CNTT, không tự cộng thêm tín chỉ đã hoàn thành |

Điểm đầu-cuối của luồng là **tiếp nhận đúng hồ sơ → đối chiếu yêu cầu chương trình → kiểm tra bằng chứng và điều kiện hiện thời → xác nhận một lần đăng ký → trả kết quả và dấu vết**. Việc xác nhận đăng ký không phải quyết định hoàn thành học phần hay tốt nghiệp.

**Tiêu chí nghiệm thu nhánh biên:**

- **Cho trước** hai yêu cầu đều đọc thấy còn một chỗ, **khi** cùng xác nhận, **thì** tối đa một lần đăng ký được xác nhận chiếm suất cuối. Yêu cầu còn lại nhận kết quả hết chỗ; chỉ chuyển sang chờ nếu có chính sách danh sách chờ đã phê duyệt, không tự suy ra ưu tiên.
- **Cho trước** hồ sơ CNTT bảo lưu tại `t0`, **khi** yêu cầu đổi hồ sơ đích sang CNTT, **thì** không tái sử dụng kết quả kiểm tra NNA; phải từ chối đăng ký mới theo `BL-2026.1`.
- **Cho trước** điểm nguồn thay đổi sau `t0`, **khi** ghi nhận phúc khảo đã duyệt, **thì** giữ căn cứ đã dùng tại `t0` và mở rà soát tác động. Chưa có quy tắc hồi tố thì không tự hủy `QD-CN-09` hoặc `DK-UDNN-01`; đây là kết quả xử lý ngoại lệ có kiểm soát, không phải bỏ qua ảnh hưởng.

### 7.4. Vì sao chọn cách thiết kế này?

1. **Tách quyền theo hồ sơ, kiểm tra lịch theo người:** trạng thái CNTT không khóa nhầm NNA, nhưng lịch NNA cũng không được bỏ qua cam kết học ở CNTT khi hồ sơ đó hoạt động trở lại.
2. **Lưu bộ căn cứ theo thời điểm thay vì một nhãn quy chế hiện tại:** sau khi chương trình hoặc chính sách đổi, vẫn giải thích được vì sao `DK-UDNN-01` được duyệt ở `t0`.
3. **Giữ kết quả nguồn và ánh xạ công nhận riêng:** hai chương trình có thể sử dụng một bằng chứng nhưng không tạo hai hoạt động học hoặc hai lần thi giả. Tín chỉ hoàn thành phải gắn yêu cầu và hồ sơ đích.
4. **Tách hồ sơ đủ điều kiện khỏi chỗ được xác nhận:** điều kiện hợp lệ không bảo đảm còn suất; kiểm tra cuối cùng và xử lý gửi lại ngăn hai yêu cầu cùng chiếm suất cuối hoặc một yêu cầu bị nhân đôi.

## 8. Các bất biến cần bảo vệ

Bất biến là những điều phải tiếp tục đúng qua các thay đổi nghiệp vụ:

1. **Không mơ hồ đối tượng:** mỗi quyết định theo học phải xác định hồ sơ hoặc phạm vi toàn người học một cách rõ ràng.
2. **Không làm mất chương trình đã áp dụng:** thay đổi chương trình cần lịch sử hiệu lực và căn cứ chuyển tiếp.
3. **Không tách kết quả khỏi nguồn:** tiến độ phải truy ngược được đến lần đăng ký, kết quả đã chốt hoặc quyết định công nhận.
4. **Không đếm trùng tín chỉ:** phân biệt tín chỉ đã học, tín chỉ nguồn, tín chỉ công nhận và tín chỉ được dùng để đáp ứng yêu cầu.
5. **Không làm mất lần học/lần thi cũ:** học lại và phúc khảo tạo thêm diễn biến, không xóa sự kiện đã xảy ra.
6. **Không lan trạng thái ngoài phạm vi:** bảo lưu một chương trình không mặc định bảo lưu mọi chương trình.
7. **Không dùng chính sách ngoài phạm vi:** cơ sở, phiên bản, hiệu lực, khóa và điều khoản chuyển tiếp phải phù hợp.
8. **Không có hai kết luận mâu thuẫn cho cùng phạm vi hiệu lực:** ví dụ hồ sơ vừa đã thôi học vừa có quyền đăng ký mới theo trạng thái đang học trong cùng thời điểm mà không có căn cứ đặc biệt.
9. **Không xem chờ duyệt là đã có hiệu lực:** đơn đề nghị, quyết định phê duyệt và kết quả thực thi là các bước riêng.
10. **Không đổi kết luận âm thầm:** khi thay đổi nguồn làm ảnh hưởng quyết định khác, phải có dấu vết rà soát và xử lý.

Một số cơ sở có thể cho phép nhiều hồ sơ cùng chương trình cho cùng một người ở các đợt tuyển khác nhau. Vì vậy, quy tắc duy nhất không nên là “mỗi người chỉ có một hồ sơ cho một chương trình mãi mãi”. Cần xác định rõ phạm vi chống trùng, chẳng hạn một hồ sơ đang có hiệu lực cho cùng người, chương trình, cơ sở và đợt tiếp nhận, trừ ngoại lệ đã được duyệt.

## 9. Ma trận kiểm chứng nghiệp vụ

Các ca dưới đây kiểm tra mô hình hồ sơ, chưa thay thế bộ kiểm thử riêng cho đăng ký, thi hoặc học phí.

| Ca kiểm chứng | Kết quả cần quan sát |
|---|---|
| Một người có hai chương trình, chỉ một chương trình bảo lưu | Quyền theo học được xác định riêng; không khóa nhầm hồ sơ còn lại |
| Người K2026 học cùng lớp K2027 | Giữ đúng khóa tuyển và chương trình áp dụng; lớp học chung không tự đổi chương trình |
| Hai hồ sơ đang dùng chung một kết quả nguồn | Mỗi quan hệ công nhận có căn cứ; không tạo thêm lần thi giả |
| Chuyển chương trình giữa hai kỳ | Xem lại được trước và sau chuyển, cùng bảng đối chiếu yêu cầu |
| Đề nghị bảo lưu đang chờ duyệt | Trạng thái có hiệu lực chưa bị thay bằng trạng thái tương lai |
| Quyết định bảo lưu được nhập muộn | Giữ cả ngày hiệu lực và ngày ghi nhận; các giao dịch trong khoảng lệch được rà soát |
| Học lại một học phần đã không đạt | Có lần đăng ký mới, giữ lần cũ, dùng đúng quy tắc lựa chọn kết quả |
| Phúc khảo làm thay đổi điểm nguồn | Có lịch sử điều chỉnh và danh sách quyết định chịu ảnh hưởng |
| Chờ một lớp rồi đăng ký lớp khác trùng lịch | Khi được gọi từ danh sách chờ phải kiểm tra lại lịch toàn người học |
| Hai người tranh một suất | Tối đa một lần đăng ký được xác nhận chiếm suất cuối |
| Chương trình mới có hiệu lực cho khóa sau | Hồ sơ khóa cũ không bị đổi chương trình ngoài quy định chuyển tiếp |
| Đủ tổng tín chỉ nhưng thiếu một nhóm bắt buộc | Chưa kết luận hoàn thành chương trình |
| Mở lại hồ sơ sau thôi học | Yêu cầu đúng căn cứ tiếp nhận lại; không chỉ đổi nhãn trạng thái |
| Cùng đề nghị được gửi lặp do thử lại thao tác | Không tạo thêm hồ sơ hoặc quyết định có hiệu lực trùng nhau |

## 10. Thông tin hiển thị và trách nhiệm cập nhật

### 10.1. Màn hình tổng quan một hồ sơ

Phần đầu nên cho thấy rõ:

- Người học và mã hồ sơ theo học đang xem.
- Cơ sở, chương trình, khóa tuyển và phiên bản chương trình áp dụng.
- Trạng thái có hiệu lực cùng ngày/kỳ áp dụng.
- Hạn chế hiện tại, đề nghị đang chờ và quyết định sắp có hiệu lực.
- Tiến độ theo yêu cầu chương trình, có ngày tính và nguồn dữ liệu.
- Lịch sử chương trình và các quyết định quan trọng.

Khi cùng người học có nhiều hồ sơ, thao tác đổi hồ sơ phải dễ nhận biết. Một nút “Đăng ký học phần” không nên âm thầm dùng hồ sơ truy cập gần nhất mà không thể hiện chương trình đích.

### 10.2. Ranh giới trách nhiệm

| Vai trò minh họa | Trách nhiệm trong hồ sơ |
|---|---|
| Bộ phận tuyển sinh/tiếp nhận | Xác nhận căn cứ đầu vào và chuyển hồ sơ được tiếp nhận |
| Phòng đào tạo | Quản lý chương trình áp dụng, diễn biến học vụ, hiệu lực quyết định |
| Đơn vị chuyên môn | Đánh giá học thuật, đối chiếu nội dung, đề xuất công nhận |
| Bộ phận khảo thí | Cung cấp kết quả được phê duyệt và thay đổi sau phúc khảo |
| Bộ phận tài chính | Quản lý nghĩa vụ tài chính theo nguồn phát sinh và phạm vi chính sách |
| Người có thẩm quyền | Phê duyệt chuyển chương trình, công nhận, bảo lưu hoặc tốt nghiệp |
| Người học | Xem hồ sơ của mình, gửi đề nghị và bổ sung minh chứng theo quyền |

Phân công thực tế tùy cơ sở. Cần tách quyền đề nghị, phê duyệt và sửa dữ liệu đã có hiệu lực. Việc xem được hai hồ sơ của cùng một người không đương nhiên cho phép mọi đơn vị truy cập toàn bộ nội dung của cả hai chương trình.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Một cờ “bảo lưu” ở cấp người học khóa cả hai chương trình | Dùng danh tính cá nhân thay phạm vi quyết định; NNA bị chặn dù chỉ CNTT bảo lưu | Gắn `QD-BL-18` vào `HS-CNTT-0081` và kiểm tra hiệu lực từng hồ sơ; chỉ áp dụng toàn người khi có căn cứ đúng phạm vi |
| Đổi mọi hồ sơ K2026 sang chương trình K2027 vì đó là bản mới nhất | Nhầm ngày ban hành với đối tượng áp dụng; tiến độ cũ bị tính lại theo yêu cầu chưa từng áp dụng | Giữ `CT-CNTT-2026.1`, chỉ chuyển khi có quyết định/điều khoản chuyển tiếp và bảng đối chiếu yêu cầu |
| Cộng hai lần học Cơ sở dữ liệu hoặc cộng thêm dòng công nhận thành tín chỉ học thực tế | Đồng nhất lịch sử lần học với yêu cầu đã hoàn thành; báo cáo thổi phồng tiến độ | Giữ hai lần đăng ký, chọn kết quả theo `HL-2026.1`; báo cáo riêng tín chỉ nguồn, tín chỉ công nhận và yêu cầu đáp ứng theo hồ sơ |
| Tạo lần thi NNA mới bằng cách sao chép điểm CNTT | Nhầm quan hệ công nhận với hoạt động thi; hình thành lịch sử thi không có thật | Liên kết `QD-CN-09` tới kết quả `DK-CSDL-02` và yêu cầu NNA; chỉ tạo lần thi khi thực sự có nghiệp vụ thi |
| Nhập quyết định muộn rồi xóa các đăng ký trước đó để “khớp” ngày hiệu lực | Chỉ lưu trạng thái hiện tại, không lưu thời điểm ghi nhận; mất bằng chứng giao dịch đã được xử lý | Lưu cả hai mốc, giữ đăng ký đã xảy ra, lập danh sách ảnh hưởng và xử lý hồi tố theo chính sách được duyệt |
| Gọi người từ danh sách chờ rồi xác nhận bằng kết quả kiểm tra cũ | Trạng thái, lịch hoặc suất đã thay đổi; người học bị trùng lịch hoặc lớp vượt sức chứa | Kiểm tra lại quyền hồ sơ, tiên quyết và lịch toàn người; xác nhận suất cuối tại một điểm thống nhất, không xem “đang chờ” là “đã đăng ký” |

## Bài thực hành

Các bài là những ca độc lập tại cơ sở giả định `CS-MH`, không cộng dồn dữ kiện giữa các bài. Chỉ dùng các chính sách nêu trong từng ca và mục 7; khi thiếu chính sách, đầu ra phải chỉ rõ phần chưa đủ căn cứ thay vì tự đặt quy định.

### Bài 1 — Phân loại lịch sử học tập

**Đầu vào:** `NH-0200` có một hồ sơ CNTT K2026, áp dụng `CT-CNTT-2026.1`. Học phần `HP-CSDL` được học qua `DK-01` tại `LHP-CSDL-261-A` kỳ HK-2026-1 và `DK-02` tại `LHP-CSDL-262-B` kỳ HK-2026-2. `DK-01` có hai lần thi `THI-01`, `THI-02`; `DK-02` có một lần thi `THI-03`. Kết quả tổng kết đã chốt: `DK-01` không đạt, `DK-02` đạt. `HL-2026.1` cho phép giữ lịch sử và dùng kết quả đạt gần nhất.

**Đầu ra:** lập bảng đếm tám loại đối tượng: người học, hồ sơ theo học, phiên bản chương trình, học phần, lớp học phần, kỳ học, lần đăng ký và lần thi. Nêu quan hệ bằng câu hoặc bảng mã; xác định kết quả dùng đáp ứng yêu cầu Cơ sở dữ liệu 3 tín chỉ và dữ liệu nào không được xóa.

### Bài 2 — Xử lý bảo lưu có hiệu lực trước ngày ghi nhận

**Đầu vào:** hồ sơ `HS-0210` đang theo học ngày 30/08/2027; HK-2027-1 bắt đầu ngày 01/09/2027. Quyết định `QD-BL-21` được phê duyệt và có hiệu lực từ đầu kỳ này, nhưng được nhập hệ thống ngày 12/09/2027. Trước khi hệ thống nhận quyết định, `DK-21` đã được xác nhận ngày 05/09/2027 cho HK-2027-1. Theo `BL-2026.1`, hồ sơ bảo lưu không được đăng ký mới trong kỳ hiệu lực; chưa có chính sách xử lý hồi tố đăng ký hoặc học phí của ca này.

**Đầu ra:** lập dòng thời gian bốn mốc trên; đối chiếu trạng thái tại 05/09 theo dữ liệu biết ở 05/09 với trạng thái tại 05/09 sau khi biết quyết định. Nêu dữ liệu phải giữ, việc cần rà soát và hai hành động chưa được phép tự kết luận.

### Bài 3 — Gọi danh sách chờ khi người học có hai hồ sơ

**Đầu vào:** `NH-0320` có hồ sơ CNTT K2026 theo `CT-CNTT-2026.1` và NNA K2027 theo `CT-NNA-2027.1`, đều đang theo học. Người học chờ lớp NNA `LHP-A` thứ Hai 08:00–10:00; sau đó đã đăng ký thành công lớp CNTT `LHP-B` thứ Hai 09:00–11:00 trong cùng các tuần. `DK-2027.1` cấm trùng buổi học trên toàn người. Chính sách giả định `DS-2027.1` của CS-MH cho kỳ HK-2027-1 quy định: khi gọi từ danh sách chờ phải kiểm tra lại toàn bộ điều kiện, chỉ xác nhận nếu còn chỗ và đủ điều kiện. Tại lúc gọi, `LHP-A` có một chỗ; tiên quyết và các điều kiện khác đều đạt.

**Đầu ra:** lập bảng quyết định cho ba trường hợp độc lập: B vẫn được xác nhận; yêu cầu rút B còn chờ duyệt; B đã được rút có hiệu lực. Với trường hợp cuối, nêu thêm điều phải kiểm tra tại điểm xác nhận để không hứa chắc suất từ lần đọc trước.

### Bài 4 — Rà soát ảnh hưởng của phúc khảo tới hai chương trình

**Đầu vào:** dùng hai hồ sơ `NH-0081` ở mục 7. `QD-CN-09` đã có hiệu lực và `DK-UDNN-01` đã được xác nhận như mục 7.3. Sau đó có quyết định phúc khảo đổi kết quả nguồn `DK-CSDL-02` từ đạt sang không đạt, kèm thời điểm hiệu lực và người phê duyệt. Chưa có quy định hồi tố đối với công nhận và các đăng ký đã duyệt.

**Đầu ra:** lập sổ ảnh hưởng ít nhất bốn dòng gồm đối tượng, căn cứ thay đổi, việc cần kiểm tra và kết luận được/không được tự động thực hiện. Bao phủ kết quả nguồn, tiến độ CNTT, công nhận/tiến độ NNA và lần đăng ký dùng tiên quyết; nêu cách giữ được lời giải thích cho quyết định tại `t0`.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Có 1 người học, 1 hồ sơ theo học, 1 phiên bản chương trình áp dụng, 1 học phần, 2 lớp học phần, 2 kỳ học, 2 lần đăng ký và 3 lần thi. Quan hệ: hồ sơ gắn phiên bản chương trình; `HP-CSDL` có hai lớp theo hai kỳ; `DK-01` gắn lớp kỳ 1 và hai lần thi; `DK-02` gắn lớp kỳ 2 và một lần thi. Dùng kết quả đạt đã chốt của `DK-02` theo `HL-2026.1` để đáp ứng yêu cầu 3 tín chỉ, không cộng thành 6. Giữ `DK-01`, `DK-02`, cả ba lần thi và các kết quả đã chốt vì lần học lại không xóa lịch sử cũ.

**Bài 2.** Dòng thời gian: 30/08 đang học → 01/09 quyết định bảo lưu có hiệu lực → 05/09 hệ thống chưa biết quyết định và xác nhận `DK-21` → 12/09 ghi nhận quyết định, phát hiện khoảng lệch. Theo dữ liệu biết ngày 05/09, hệ thống còn xem hồ sơ đang học; sau cập nhật, trạng thái có hiệu lực nghiệp vụ tại ngày đó là bảo lưu. Giữ cả hai mốc của `QD-BL-21`, dấu vết và căn cứ của `DK-21`; rà soát quyền tại lúc duyệt, đối tượng chịu ảnh hưởng và chuyển người có thẩm quyền xử lý. Không tự xóa/hủy đăng ký và không tự hoàn/thu lại học phí: dữ kiện chưa có chính sách hồi tố cho hai việc đó.

**Bài 3.** Bảng quyết định cần phân biệt yêu cầu rút với việc rút có hiệu lực:

| Trạng thái của đăng ký B | Quyết định đối với A | Lý do / kiểm tra tiếp |
|---|---|---|
| Vẫn được xác nhận | Không xác nhận A | Hai lớp trùng 09:00–10:00; `DK-2027.1` kiểm tra lịch trên toàn người, không chỉ hồ sơ NNA |
| Yêu cầu rút còn chờ duyệt | Chưa xác nhận A | Cam kết B chưa hết hiệu lực nên xung đột vẫn tồn tại |
| Đã rút có hiệu lực | Có thể xác nhận A sau kiểm tra cuối | Không còn xung đột do B; `DS-2027.1` vẫn yêu cầu còn chỗ, trạng thái hồ sơ và các điều kiện khác còn đạt |

Một chỗ lúc gọi không bảo đảm còn chỗ lúc xác nhận, và trạng thái chờ không tự chiếm suất. Không cần tự đặt quy tắc giữ/xóa thứ tự chờ để giải ba ca này vì dữ kiện chưa quy định.

**Bài 4.** Một sổ ảnh hưởng hợp lệ có thể gồm:

| Đối tượng | Căn cứ / việc rà soát | Giới hạn kết luận |
|---|---|---|
| Kết quả `DK-CSDL-02` | Lưu kết quả cũ, bản điều chỉnh, quyết định, người duyệt và hiệu lực | Ghi nhận thay đổi đã duyệt, không ghi đè mất bằng chứng đạt từng được dùng tại `t0` |
| Tiến độ `HS-CNTT-0081` | Tính đối chiếu yêu cầu Cơ sở dữ liệu theo `CT-CNTT-2026.1`, `HL-2026.1` và nguồn sau điều chỉnh | Bằng chứng đạt cũ bị ảnh hưởng; không sửa âm thầm các báo cáo lịch sử như thể hệ thống đã biết từ đầu |
| `QD-CN-09` và tiến độ NNA | Đánh dấu căn cứ công nhận đã thay đổi, rà soát ánh xạ Tin học ứng dụng theo `CN-2027.1` | Không tự thu hồi quyết định công nhận hoặc coi toàn bộ tiến độ NNA đã bị hủy khi chưa có căn cứ hồi tố |
| `DK-UDNN-01` | Truy vết việc dùng `QD-CN-09` làm tiên quyết và lập yêu cầu xử lý | Giữ quyết định/căn cứ tại `t0`; không tự hủy đăng ký đã duyệt chỉ bằng cách chạy lại kiểm tra hiện tại |

Sổ cần người phụ trách và kết quả xử lý tiếp theo theo thẩm quyền, nhưng không tự sáng tác chính sách còn thiếu. Giữ bộ căn cứ tại `t0` giúp phân biệt “hợp lệ theo dữ liệu lúc duyệt” với “nguồn đã thay đổi về sau”.

</details>

## Câu hỏi tự kiểm tra

Tiếp tục dùng cơ sở CS-MH và các phiên bản chính sách ở mục 7:

1. `HS-CNTT-0081` quay lại học từ HK-2027-2 theo quyết định mới. Có cần sửa trạng thái lịch sử của HK-2027-1 thành “đang theo học” không?
2. Cơ sở ban hành `CT-CNTT-2027.1` cho K2027 nhưng chưa có quy định chuyển tiếp cho K2026. Có tự áp dụng chương trình mới cho hồ sơ CNTT không?
3. Quyết định công nhận `QD-CN-09` chỉ đích danh hồ sơ NNA. Người học mở thêm hồ sơ chương trình thứ ba. Kết quả công nhận có tự dùng được cho chương trình thứ ba không?
4. Một báo cáo cộng 3 tín chỉ Cơ sở dữ liệu đạt tại CNTT và 3 tín chỉ Tin học ứng dụng được công nhận tại NNA thành “người học đã học 6 tín chỉ thực tế”. Báo cáo cần làm rõ điều gì?
5. Vì sao không được dùng trạng thái danh sách chờ làm bằng chứng đã đăng ký thành công, dù lúc gửi yêu cầu chưa trùng lịch?
6. Điểm đạt của một lần thi có đủ để kết luận hồ sơ đã hoàn thành chương trình không? Cần phân biệt những cấp kết quả nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không sửa mất lịch sử bảo lưu. Ghi diễn biến quay lại học có hiệu lực từ HK-2027-2, giữ quyết định trước đó vì quyền theo học được xác định theo từng khoảng hiệu lực.
2. Không. Giữ chương trình đang áp dụng cho K2026 cho đến khi có căn cứ chuyển tiếp phù hợp; phiên bản mới không tự thay đổi đối tượng áp dụng của bản cũ.
3. Không tự động. Cần kiểm tra chính sách và căn cứ công nhận cho hồ sơ đích mới; kết quả nguồn có thể được tham chiếu lại nhưng quyết định hiện tại không tự mở rộng phạm vi.
4. Phải phân biệt số tín chỉ học thực tế, số tín chỉ được công nhận và số yêu cầu được đáp ứng theo từng chương trình. Hai chương trình đều được đáp ứng 3 tín chỉ không chứng minh có hai hoạt động học độc lập.
5. Chờ mới là yêu cầu chưa được xác nhận vào lớp. Khi được gọi, lịch toàn người học, trạng thái hồ sơ, bằng chứng tiên quyết và sức chứa có thể đã đổi; phải kiểm tra lại theo chính sách thay vì dùng kết quả cũ để cấp suất.
6. Không. Điểm lần thi là một thành phần; kết quả tổng kết lần đăng ký cần được xác lập/phê duyệt theo chính sách, rồi mới được chọn hoặc công nhận để đáp ứng yêu cầu chương trình. Hoàn thành chương trình còn phải đủ các nhóm yêu cầu, chuẩn đầu ra và điều kiện khác; công nhận tốt nghiệp là quyết định riêng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi hồ sơ xác định được người học, cơ sở, chương trình, khóa tuyển và căn cứ tiếp nhận, không chỉ có mã người học.
- [ ] Phiên bản chương trình áp dụng cho từng khóa được giữ lịch sử; mọi thay đổi có căn cứ và phương án chuyển tiếp.
- [ ] Quyết định học vụ có cơ sở ban hành, phiên bản chính sách, phạm vi đối tượng và thời điểm hiệu lực truy vết được.
- [ ] Phân biệt trạng thái theo học, hạn chế và đề nghị đang chờ; bảo lưu một hồ sơ không khóa nhầm hồ sơ khác.
- [ ] Thời điểm ghi nhận và thời điểm hiệu lực được lưu riêng; ca nhập muộn có danh sách giao dịch chịu ảnh hưởng.
- [ ] Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi; học lại không ghi đè lần cũ.
- [ ] Mỗi tín chỉ công nhận truy tới kết quả nguồn, quyết định, hồ sơ đích và yêu cầu được thay thế; báo cáo không cộng trùng hoạt động học.
- [ ] Tiên quyết được đối chiếu đúng chương trình áp dụng, mức phê duyệt và quyền dùng tín chỉ công nhận, không chỉ tìm thấy điểm nguồn.
- [ ] Gọi danh sách chờ kiểm tra lại lịch toàn người học và điều kiện hồ sơ; ca hai người tranh một suất chỉ có tối đa một xác nhận chiếm chỗ.
- [ ] Phúc khảo giữ kết quả trước/sau và căn cứ; có sổ ảnh hưởng, không hủy quyết định phụ thuộc khi chưa có chính sách hồi tố.
- [ ] Báo cáo tách đăng ký thành công, kết quả đạt, yêu cầu chương trình đã đáp ứng và quyết định tốt nghiệp; không dùng tổng tín chỉ thay toàn bộ điều kiện.
- [ ] Quyền xem, đề nghị và phê duyệt theo đúng hồ sơ/đơn vị; người được xem một chương trình không mặc nhiên thấy toàn bộ hồ sơ còn lại.

## Kết luận

Hồ sơ theo học là điểm gắn người học với một chương trình, một khóa và các căn cứ học vụ cụ thể. Một mô hình tốt phải giữ được lịch sử, xác định đúng phạm vi từng quyết định và truy ngược được kết quả đang dùng.

Khi phân tích một thao tác, hãy kiểm tra bốn điều: **đúng hồ sơ, đúng thời điểm, đúng chương trình áp dụng và đúng phiên bản chính sách**. Từ đó mới quyết định được quyền đăng ký, tiến độ, công nhận tín chỉ hoặc khả năng xét tốt nghiệp mà không làm lẫn học phần, lớp học phần, lần đăng ký và lần thi.

## Tài liệu tham khảo

Các nguồn sau dùng đối chiếu thuật ngữ và cấu trúc nghiệp vụ, không thay thế quy chế được phê duyệt của CS-MH giả định hay của cơ sở triển khai. Với văn bản pháp quy, phải tra bản có hiệu lực và quy định triển khai của đúng cơ sở trước khi kết luận một quyền học vụ thực tế.

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học** — Tra cứu nội dung về tổ chức đào tạo, công nhận kết quả/chuyển đổi tín chỉ, nghỉ học tạm thời, học đồng thời hai chương trình và công nhận tốt nghiệp; kiểm tra các văn bản sửa đổi/thay thế và phạm vi áp dụng tại [cổng thông tin chính thức Bộ GDĐT](https://moet.gov.vn/).
2. **European Commission — ECTS Users’ Guide (2015)** — Tra cứu cách mô tả chương trình, ghi nhận kết quả, Transcript of Records và công nhận tín chỉ để phân biệt bằng chứng học tập với tín chỉ đáp ứng chương trình; đây không phải quy chế áp dụng mặc định cho cơ sở Việt Nam. Tìm tài liệu tại [cổng European Education Area](https://education.ec.europa.eu/).
3. **1EdTech — Edu-API specification** — Đối chiếu mô hình dữ liệu trao đổi về người, tổ chức, chương trình/học phần được mở và quan hệ theo học; dùng để rà soát ranh giới định danh/liên kết, không suy ra quy tắc bảo lưu hay tốt nghiệp từ chuẩn kỹ thuật. Tra cứu tại [trang tiêu chuẩn chính thức 1EdTech](https://www.1edtech.org/standards).

