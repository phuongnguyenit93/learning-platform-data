# Xác nhận giờ giảng đã thực hiện để phục vụ đối soát

> **Trọng tâm bài học:** Xác nhận đúng sự kiện giảng dạy đã diễn ra, phần tham gia của từng giảng viên và khối lượng được công nhận để các bên đối soát cùng một phạm vi dữ liệu. **Nguyên tắc cốt lõi:** Tách kế hoạch, thực tế, công nhận và thanh toán; mọi phép tính phải truy được về căn cứ, cơ sở đào tạo và phiên bản chính sách, kể cả khi dạy thay hoặc điều chỉnh sau khóa.

## Mục tiêu học tập

- Phân biệt sự kiện giảng dạy, phần tham gia, lớp học phần, lần đăng ký và lần thi khi xác định đơn vị đối soát.
- Thiết kế luồng khai, kiểm tra, duyệt và khóa có nhánh trả lại, chờ ngoại lệ và điều chỉnh liên kết bản gốc.
- Tính riêng phút thực dạy, tiết cơ sở và tiết quy đổi theo MH-TGD-2026.2 mà không cộng trùng đồng giảng hoặc lớp ghép.
- Kiểm chứng dạy thay, dạy bù, trùng lịch và mốc chốt danh sách theo chương trình áp dụng cho khóa và chính sách của cơ sở.
- Lập đầu ra đối soát có phiên bản, số chốt, phần tồn đọng và dòng điều chỉnh đủ để bên nhận kiểm tra lại.

## 1. Xác nhận cái gì, và không xác nhận cái gì?

Trong phân công giảng dạy, **kế hoạch phân công** trả lời “ai dự kiến dạy lớp nào, vào thời gian nào”. **Xác nhận giờ giảng đã thực hiện** trả lời “hoạt động nào thực sự diễn ra, ai thực hiện, thực hiện bao nhiêu và được công nhận theo chính sách nào”.

Hai câu trả lời có thể khác nhau vì buổi học bị hủy, đổi lịch, dạy bù, giảng viên dạy thay, đồng giảng, chuyển hình thức hoặc kết thúc sớm. Nếu lấy lịch đã xếp làm số thực hiện, cơ sở đào tạo có thể ghi nhận cả buổi không diễn ra, trả trùng cho người được phân công và người dạy thay, hoặc bỏ sót công việc đã thực hiện.

Kết quả cần có là **bản ghi xác nhận có căn cứ và có thể truy vết**, dùng để đối chiếu giữa khoa/bộ môn, phòng đào tạo, giảng viên và đơn vị phụ trách chế độ. Đây chưa phải quyết định thanh toán:

- Giờ được xác nhận có thể được phân loại thành giờ trong định mức, vượt định mức hoặc chưa đủ điều kiện tính chế độ.
- Khoản thanh toán còn phụ thuộc hợp đồng, định mức, đơn giá, khoản tạm ứng và phê duyệt tài chính.
- Một buổi có dấu hiệu sai quy định học vụ không vì thế mà được phép xóa dấu vết đã diễn ra. Sự kiện thực tế và quyết định công nhận để tính chế độ phải được lưu riêng.

Bài này tập trung vào nghiệp vụ giáo dục, không trình bày lại phương pháp BA cơ bản. Mọi thời lượng, hệ số, thẩm quyền và thời hạn trong ví dụ đều là **quy tắc giả định của một cơ sở đào tạo**, không phải quy định chung cho mọi trường.

## 2. Các khái niệm phải tách biệt

| Khái niệm | Ý nghĩa trong bài | Không được đồng nhất với |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, có mã và phiên bản; ví dụ Cơ sở dữ liệu | Một lớp được mở trong một kỳ |
| Chương trình áp dụng cho khóa | Bộ yêu cầu học tập áp dụng cho một khóa/ngành, gồm học phần, tiên quyết, tương đương và quy tắc công nhận | Phiên bản chương trình mới nhất của toàn trường |
| Kỳ học | Khoảng quản lý hoạt động đào tạo theo lịch của cơ sở | Kỳ đối soát giờ giảng hoặc tháng trả lương |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ, có thành phần lý thuyết/thực hành và người học đăng ký | Một buổi học hoặc một phòng học |
| Lần đăng ký | Hồ sơ của một người học đăng ký một lớp học phần, có lịch sử trạng thái | Một người học duy nhất hoặc một lần thi |
| Lần thi | Một lần người học dự thi/được đánh giá theo đợt thi cụ thể | Một buổi giảng hoặc một lần đăng ký |
| Sự kiện giảng dạy | Một lần tổ chức dạy thực tế, được nhận diện độc lập với các phiên bản lịch | Mỗi dòng trong thời khóa biểu |
| Phần tham gia của giảng viên | Vai trò và tỷ lệ đóng góp của một người trong sự kiện | Toàn bộ thời lượng sự kiện cho mọi người có tên |
| Đợt đối soát | Phạm vi thời gian và dữ liệu được chốt để so sánh, xử lý chênh lệch | Một kỳ học luôn luôn trùng khít |
| Giờ quy đổi | Khối lượng phục vụ định mức/chế độ theo công thức đã được phê duyệt | Thời gian dạy thực tế hoặc tiền được nhận |

Một học phần ba tín chỉ không tự động chứng minh rằng giảng viên đã hoàn thành một số giờ cố định. Số tín chỉ mô tả cấu trúc học phần theo chương trình; số thực hiện phải được xác định từ hoạt động thực tế và quy tắc của cơ sở.

Một lần đăng ký học lại có thể dẫn đến việc người học tham gia lớp mới. Nó không tạo thêm giờ cho cùng một buổi chỉ vì trong lớp có nhiều người học lại. Tương tự, phúc khảo, chấm thi và coi thi là những hoạt động cần loại công việc riêng nếu cơ sở có ghi nhận khối lượng; không gộp chúng thành giờ giảng.

## 3. Đặt chính sách vào đúng bối cảnh

Trước khi thiết kế nghiệp vụ, cần xác định tối thiểu:

1. Cơ sở đào tạo và cơ sở trực thuộc nào áp dụng.
2. Loại chương trình, hệ đào tạo và kỳ học nào nằm trong phạm vi.
3. Phiên bản chính sách, thời gian hiệu lực và tiêu chí chọn phiên bản.
4. Đơn vị ghi nhận: phút, tiết, giờ đồng hồ hay đơn vị quy đổi.
5. Cách xử lý nghỉ giải lao, thiếu thời lượng, làm tròn, đồng giảng và dạy thay.
6. Người được xác nhận, người duyệt, người mở lại và người chốt đợt.
7. Căn cứ bắt buộc, thời hạn phản hồi và đường xử lý ngoại lệ.

Không chọn chính sách chỉ theo ngày người duyệt bấm nút. Ví dụ, một buổi diễn ra trong tháng 9 nhưng được duyệt tháng 10 có thể vẫn thuộc chính sách tháng 9. Nếu chính sách có hiệu lực hồi tố, việc áp dụng phải có quyết định và phạm vi rõ ràng, không âm thầm tính lại tất cả hồ sơ cũ.

### Hồ sơ chính sách giả định dùng xuyên suốt

Bài sử dụng **Cơ sở đào tạo Minh Hòa, cơ sở A**, hoàn toàn giả định:

| Thuộc tính | Quy tắc của ví dụ |
|---|---|
| Kỳ học | HK1 năm học 2026–2027 |
| Chương trình | CNTT-K2026-v1 áp dụng khóa K2026 |
| Chính sách giờ giảng | MH-TGD-2026.2, hiệu lực từ 01/09/2026 |
| Căn cứ chọn chính sách | Ngày thực hiện sự kiện, cơ sở A và loại hoạt động |
| Một tiết cơ sở | 50 phút thực dạy, không tính giải lao |
| Quy đổi | Lý thuyết hệ số 1,2; thực hành hệ số 1,0 |
| Đồng giảng thông thường | Tổng tỷ lệ phân bổ bằng 1 cho một sự kiện; mỗi phần có căn cứ được duyệt |
| Thời lượng lẻ | Giữ chính xác khi tính; chỉ làm tròn tổng trình bày đến hai chữ số thập phân |
| Thi, chấm thi, phúc khảo | Không thuộc phạm vi giờ giảng trong ví dụ |
| Kỳ đối soát minh họa | Các sự kiện thực hiện trong tháng 9/2026 |

Nếu một cơ sở thật công nhận đồng giảng theo vai trò với tổng khối lượng lớn hơn thời lượng buổi học, phải dùng quy tắc và quyết định riêng của cơ sở đó. Không đem ràng buộc “tổng tỷ lệ bằng 1” của ví dụ áp cho mọi mô hình.

## 4. Đơn vị ghi nhận: sự kiện thực hiện và phần tham gia

### 4.1. Giữ định danh khi lịch thay đổi

Một buổi dự kiến bị hủy rồi được học bù phải có liên kết giữa:

- Buổi kế hoạch gốc.
- Quyết định hủy hoặc thay đổi.
- Buổi thực hiện thay thế.
- Các phiên bản lịch trước và sau thay đổi.

Bản lịch cũ không phải một buổi thực hiện khác. Nếu chỉ sửa ngày trên lịch mà mất lịch sử, người đối soát không biết buổi mới là bổ sung thật hay thay thế buổi cũ.

Có thể dùng các định danh nghiệp vụ như:

- **planned_session_id**: buổi dự kiến.
- **delivery_event_id**: sự kiện dạy thực tế.
- **replaces_session_id**: buổi kế hoạch được thay thế.
- **participation_id**: phần tham gia của một giảng viên trong sự kiện.
- **confirmation_revision**: phiên bản xác nhận.
- **reconciliation_batch_id**: đợt đối soát sử dụng xác nhận.

Không bắt buộc dùng đúng tên trường này, nhưng phải giữ được các quan hệ tương ứng.

### 4.2. Dữ liệu tối thiểu

| Nhóm | Dữ liệu cần giữ | Mục đích |
|---|---|---|
| Bối cảnh đào tạo | Cơ sở, kỳ học, học phần/phiên bản, lớp học phần, thành phần lý thuyết hoặc thực hành | Chọn đúng phạm vi và quy tắc |
| Kế hoạch | Lịch và phân công đã duyệt, phiên bản, thời lượng, giảng viên dự kiến | Có mốc so sánh, không thay cho thực tế |
| Thực hiện | Ngày, các khoảng thực dạy, hình thức, địa điểm/kênh học, trạng thái diễn ra | Xác định khối lượng thực tế |
| Người thực hiện | Giảng viên, vai trò, tỷ lệ hoặc các đoạn thời gian phụ trách | Tránh ghi toàn bộ cho từng người |
| Thay đổi | Dạy thay, đổi lịch, hủy, dạy bù, lý do và phê duyệt liên quan | Giải thích chênh lệch |
| Căn cứ | Nhật ký lớp, biên bản, dữ liệu học trực tuyến, xác nhận điều phối và tham chiếu chứng từ | Cho phép kiểm tra lại |
| Kết quả | Phút/tiết cơ sở, khối lượng quy đổi, chính sách và phiên bản công thức | Phân biệt dữ kiện với phép tính |
| Kiểm soát | Người khai, người kiểm tra, người duyệt, thời điểm, lý do trả lại, lịch sử sửa | Trách nhiệm và truy vết |
| Đối soát | Đợt, trạng thái khóa, dòng xuất, dòng điều chỉnh và kết quả xử lý chênh lệch | Không ghi nhận hai lần |

Nếu giảng viên lần lượt phụ trách các khoảng khác nhau, lưu các khoảng đó sẽ rõ hơn chỉ lưu một tỷ lệ. Nếu hai người cùng tham gia một khoảng, tỷ lệ phải phản ánh quy tắc đồng giảng được duyệt.

### 4.3. Căn cứ nào đủ tin cậy?

Không có một dấu hiệu đơn lẻ luôn chứng minh toàn bộ buổi dạy:

- Có lịch không chứng minh buổi đã diễn ra.
- Có chấm công vào cơ sở không chứng minh đã dạy đúng lớp.
- Có đăng nhập nền tảng học tập không chứng minh toàn bộ thời gian là thực dạy.
- Một người học điểm danh không thay cho xác nhận có thẩm quyền.
- Không có điểm danh đầy đủ cũng không tự động chứng minh giảng viên không dạy.

Cơ sở cần quy định tổ hợp căn cứ và cách xử lý mâu thuẫn. Ví dụ, nhật ký lớp ghi 75 phút trong khi lịch ghi 100 phút cần được làm rõ; không mặc định chọn số lớn hơn hoặc số có lợi cho một bên.

Chỉ lưu thông tin cá nhân cần thiết. Bảng đối soát thông thường cần tham chiếu hồ sơ lớp và bằng chứng, không cần đính kèm toàn bộ danh sách người học, điểm số hoặc nội dung bài thi.

## 5. Luồng xác nhận nghiệp vụ

### Bước 1: Tạo hồ sơ từ kế hoạch

Hệ thống có thể tạo bản nháp từ buổi kế hoạch và phân công đã duyệt. Các giá trị này phải mang nhãn **dự kiến**, không được tự biến thành số thực hiện.

Khi nạp từ nhiều nguồn, cần đối chiếu định danh sự kiện. Lặp lại thao tác nhập dữ liệu không được tạo thêm một lần công nhận giờ giảng.

### Bước 2: Ghi nhận thực hiện

Giảng viên hoặc người được phân quyền khai:

- Buổi có diễn ra hay không.
- Ngày và thời lượng thực tế.
- Người thực dạy, vai trò, phần đóng góp.
- Sai khác so với kế hoạch và căn cứ giải thích.

Nếu buổi bị hủy, ghi trạng thái hủy và lý do. Không khai đủ giờ rồi dùng ghi chú “đã hủy” để người sau tự suy luận.

### Bước 3: Kiểm tra tại khoa/bộ môn

Người kiểm tra đối chiếu lớp, phân công, thay đổi lịch và căn cứ:

- Có đúng người và đúng loại hoạt động không?
- Dạy thay đã có quyết định phù hợp chưa?
- Có sự kiện khác trùng thời gian của giảng viên không?
- Buổi này có thay thế một buổi đã được ghi nhận không?
- Khối lượng đồng giảng có bị tính trùng không?

Một cảnh báo trùng thời gian cần xét các khoảng thực tế và cách tổ chức lớp. Hai lớp ghép cùng nghe một buổi không giống hai buổi độc lập cùng giờ; cần phân loại trước khi kết luận.

### Bước 4: Duyệt công nhận

Người có thẩm quyền xác nhận phiên bản dữ liệu cụ thể và chính sách áp dụng. Không cho phép giảng viên tự khai rồi tự duyệt chính phần của mình, trừ khi quy chế cơ sở có cơ chế ngoại lệ và kiểm soát tương ứng.

Nếu đã diễn ra nhưng chưa có phê duyệt dạy thay, có thể ghi “đã ghi nhận thực tế, chờ quyết định công nhận”. Không chuyển thẳng sang “đã duyệt” và cũng không xóa sự kiện.

### Bước 5: Đưa vào đợt đối soát

Đơn vị phụ trách lấy đúng phiên bản đã duyệt, kèm:

- Phạm vi ngày thực hiện và thời điểm chốt dữ liệu.
- Số cơ sở và số quy đổi.
- Phiên bản chính sách.
- Các hồ sơ chưa đủ điều kiện hoặc đang tranh chấp.
- Các điều chỉnh từ đợt trước.

Một sự kiện thực hiện tháng 9 nhưng duyệt muộn sau khi chốt phải đi theo quy tắc bổ sung/điều chỉnh của cơ sở. Không đổi ngày thực hiện sang tháng 10 chỉ để khớp đợt thanh toán.

### Bước 6: Xử lý chênh lệch, khóa và chuyển tiếp

Sau khi các bên giải trình:

1. Phân loại chênh lệch dữ liệu, chính sách hoặc phạm vi.
2. Sửa/điều chỉnh có phê duyệt.
3. Chốt số thống nhất và danh sách tồn đọng.
4. Khóa đợt, lưu phiên bản đầu ra và dấu vết chuyển giao.

“Đã chuyển sang đơn vị tài chính” không đồng nghĩa “đã thanh toán”. Nếu cần theo dõi phản hồi tài chính, dùng trạng thái hoặc tham chiếu riêng.

## 6. Trạng thái và quyền sửa

Có thể thiết kế vòng đời xác nhận như sau:

**Nháp → Đã gửi → Đang kiểm tra → Đã duyệt → Đã đưa vào đợt đối soát → Đã khóa.**

```mermaid
flowchart TD
    A["Nháp từ kế hoạch"] --> B["Đã gửi dữ kiện thực hiện"]
    B --> C["Kiểm tra căn cứ và trùng lặp"]
    C --> D{"Đủ điều kiện công nhận?"}
    D -->|Có| E["Duyệt phiên bản và chính sách"]
    D -->|Thiếu hoặc mâu thuẫn| F["Trả lại hoặc chờ ngoại lệ"]
    F -->|Bổ sung căn cứ| B
    E --> G["Đưa vào đợt đối soát"]
    G --> H["Chốt số và khóa đầu ra"]
    H -->|Phát hiện sai sau khóa| I["Tạo điều chỉnh liên kết bản gốc"]
    I --> C
```

Nhánh điều chỉnh tạo hồ sơ mới để kiểm tra và duyệt; không đưa bản gốc đã khóa về nháp. Quyết định không công nhận phải giữ được dữ kiện thực tế và lý do, không biến thành xóa buổi dạy.

Các nhánh cần có:

- **Trả lại**: thiếu căn cứ hoặc có dữ liệu chưa thống nhất; giữ lý do và người yêu cầu.
- **Không công nhận**: có quyết định từ chối phần khối lượng cụ thể; không đồng nghĩa buổi không diễn ra.
- **Bị thay thế**: phiên bản trước được thay bằng một phiên bản điều chỉnh; vẫn truy vết được.
- **Chờ xử lý ngoại lệ**: sự kiện thực tế đã ghi nhận nhưng chưa đủ điều kiện duyệt.

Trạng thái “buổi bị hủy” thuộc sự kiện đào tạo, còn “hồ sơ bị trả lại” thuộc quy trình xác nhận. Không dùng cùng một nhãn để biểu diễn cả hai.

| Tình huống | Cách xử lý |
|---|---|
| Chưa gửi, chưa bị sử dụng | Người khai sửa bản nháp trong phạm vi quyền |
| Đã gửi, cần bổ sung | Trả lại hoặc rút hồ sơ theo quy chế; lưu lịch sử |
| Đã duyệt, chưa chốt đợt | Mở lại có lý do, tạo phiên bản và duyệt lại |
| Đã khóa hoặc đã chuyển tiếp | Tạo dòng điều chỉnh liên kết bản gốc; không sửa lặng lẽ |
| Đã sử dụng để thanh toán | Điều chỉnh khối lượng và xử lý tác động tài chính qua quy trình riêng |

Chữ ký/xác nhận phải gắn với nội dung được duyệt. Nếu thời lượng, giảng viên, tỷ lệ, loại hoạt động hoặc chính sách thay đổi, không được giữ nguyên dấu duyệt như thể người duyệt đã chấp thuận dữ liệu mới.

## 7. Tính khối lượng mà không đánh mất ý nghĩa

Theo chính sách giả định MH-TGD-2026.2:

**Tiết cơ sở của phần tham gia = Phút thực dạy hợp lệ / 50 × Tỷ lệ tham gia.**

**Tiết quy đổi = Tiết cơ sở của phần tham gia × Hệ số loại hoạt động.**

Nếu một sự kiện có nhiều đoạn với loại hoạt động hoặc người phụ trách khác nhau, tính theo từng đoạn rồi cộng. Không lấy một hệ số chung cho cả buổi chỉ vì tiện tổng hợp.

Cần giữ riêng:

1. Thời lượng theo kế hoạch.
2. Phút thực dạy.
3. Tiết cơ sở được công nhận.
4. Tiết quy đổi.
5. Phần đang chờ quyết định hoặc bị từ chối.
6. Phần điều chỉnh của kỳ trước.

Khi có hệ số theo quy mô lớp, phải chỉ rõ số người được chốt tại thời điểm nào, dựa trên trạng thái đăng ký nào và chính sách nào. Danh sách chờ, lượt đăng ký đã hủy và người chỉ được công nhận tín chỉ không mặc nhiên là số người học của lớp để tính hệ số.

Không cộng số cơ sở và số quy đổi vào cùng một cột “tổng giờ”. Đó là hai thước đo khác nhau.

## 8. Sản phẩm mẫu: Ví dụ hoàn chỉnh đối soát một lớp học phần

### 8.1. Dữ kiện

Lớp học phần **CSDL-A-HK1-2026** tổ chức học phần Cơ sở dữ liệu thuộc chương trình CNTT-K2026-v1, cơ sở A. Đối soát tháng 9/2026 áp dụng MH-TGD-2026.2.

Kế hoạch ban đầu có bốn buổi: 150, 150, 100 và 100 phút, tổng **500 phút = 10 tiết cơ sở**. Các buổi bổ sung dưới đây là lịch thay thế, không làm tăng kế hoạch gốc.

| Mã | Sự kiện/lịch | Thực hiện và căn cứ đã thống nhất |
|---|---|---|
| S01 | 07/09, lý thuyết, kế hoạch 150 phút | Lan thực dạy 150 phút |
| S02 | 09/09, lý thuyết, kế hoạch Lan dạy 150 phút | Bị hủy; không có thực dạy |
| S03 | 12/09, lý thuyết, thay S02 | Minh dạy thay đủ 150 phút; thay đổi được duyệt |
| S04 | 14/09, thực hành, kế hoạch 100 phút | Diễn ra 100 phút; Lan 60%, Minh 40% theo phân bổ đã duyệt |
| S05 | 16/09, lý thuyết, kế hoạch 100 phút | Lan thực dạy 75 phút, không tính thời gian giải lao; phần thiếu được ghi nhận |
| S06 | 21/09, bản lịch thay S02 đã bị hủy hiệu lực khi chốt S03 | Không diễn ra; là bản lịch cũ, không phải buổi dạy bổ sung |

Nhật ký, quyết định dạy thay và xác nhận phân bổ đã đủ theo chính sách ví dụ. Phần thiếu 25 phút của S05 đang chờ kế hoạch bù; chưa được ghi thêm số thực hiện.

### 8.2. Kết quả tính

| Sự kiện | Giảng viên | Phút thực dạy của sự kiện | Tỷ lệ | Tiết cơ sở | Hệ số | Tiết quy đổi |
|---|---|---:|---:|---:|---:|---:|
| S01 | Lan | 150 | 100% | 3,00 | 1,2 | 3,60 |
| S03 | Minh | 150 | 100% | 3,00 | 1,2 | 3,60 |
| S04 | Lan | 100 | 60% | 1,20 | 1,0 | 1,20 |
| S04 | Minh | 100 | 40% | 0,80 | 1,0 | 0,80 |
| S05 | Lan | 75 | 100% | 1,50 | 1,2 | 1,80 |
| **Tổng** | | | | **9,50** | | **11,00** |

Tổng hợp theo người:

- **Lan:** 5,70 tiết cơ sở; 6,60 tiết quy đổi.
- **Minh:** 3,80 tiết cơ sở; 4,40 tiết quy đổi.

Phút thực dạy của S04 chỉ được tính **một lần ở cấp sự kiện**: 100 phút. Hai dòng tham gia không có nghĩa là lớp đã học 200 phút. Tổng thời gian lớp được dạy là 150 + 150 + 100 + 75 = **475 phút**, tương ứng 9,50 tiết cơ sở.

Chênh lệch kế hoạch và thực hiện của lớp là **0,50 tiết cơ sở thiếu**, do S05 thiếu 25 phút. Không so 10 tiết kế hoạch với 11 tiết quy đổi để kết luận lớp “vượt một tiết”.

Không ghi nhận giờ của S02 cho Lan chỉ vì có tên trên kế hoạch. S03 được ghi nhận cho Minh theo thực tế và quyết định dạy thay. S06 không tạo thêm giờ vì chỉ là lịch cũ không diễn ra.

### 8.3. Một điều chỉnh sau khi khóa

Giả sử sau khi khóa đợt, bằng chứng được thẩm định cho thấy S05 chỉ có **50 phút** thực dạy thay vì 75 phút. Người có thẩm quyền chấp thuận điều chỉnh.

- Bản đã khóa: Lan có 1,50 tiết cơ sở và 1,80 tiết quy đổi cho S05.
- Bản đúng: Lan có 1,00 tiết cơ sở và 1,20 tiết quy đổi.
- Dòng điều chỉnh: **−0,50 tiết cơ sở; −0,60 tiết quy đổi**.
- Tổng thực hiện sau điều chỉnh: **9,00 tiết cơ sở; 10,40 tiết quy đổi**.

Đợt cũ vẫn thể hiện số từng được chốt; báo cáo hiệu lực hiện tại phải tính cả điều chỉnh. Nếu đã thanh toán, đơn vị phụ trách xử lý phần tài chính phát sinh riêng. Không xóa dòng cũ hoặc sửa dữ liệu để làm mất nguyên nhân chênh lệch.

### 8.4. Bộ đầu ra và tiêu chí chấp nhận đầu-cuối

Để biến bảng tính thành hồ sơ đối soát dùng được, thống nhất gói đầu ra sau. Mã chứng từ dưới đây chỉ là mã giả định nội bộ, không phải liên kết đến hồ sơ thật.

| Thành phần | Giá trị hoàn chỉnh trong kịch bản |
|---|---|
| Phạm vi | Cơ sở A; HK1 2026–2027; lớp CSDL-A-HK1-2026; chương trình CNTT-K2026-v1; ngày thực hiện thuộc tháng 9/2026 |
| Đợt và mốc dữ liệu | MH-A-202609-R1; chốt dữ liệu giả định cuối ngày 30/09/2026 theo giờ Việt Nam; chỉ lấy phiên bản đã duyệt tại mốc này |
| Chính sách | MH-TGD-2026.2; lý thuyết 1,2; thực hành 1,0; một tiết cơ sở bằng 50 phút; không làm tròn từng dòng |
| Căn cứ | NK-S01, NK-S03, NK-S04, NK-S05 là nhật ký từng sự kiện; QD-THAY-S03 là quyết định dạy thay; PB-S04 là phân bổ đồng giảng đã duyệt |
| Số chốt R1 | Các dòng mục 8.2: Lan 5,70/6,60; Minh 3,80/4,40; tổng 9,50/11,00 theo thứ tự tiết cơ sở/tiết quy đổi |
| Chênh lệch R1 | Thiếu 25 phút ở S05, tương ứng 0,50 tiết cơ sở; chưa có giờ bù được ghi nhận |
| Điều chỉnh sau khóa | MH-A-202609-ADJ01 liên kết S05 và R1, kèm biên bản thẩm định BB-S05-02 và quyết định chấp thuận; Lan −0,50/−0,60 |
| Báo cáo hiệu lực sau điều chỉnh | Lan 5,20/6,00; Minh 3,80/4,40; tổng 9,00/10,40; so kế hoạch còn thiếu 1,00 tiết cơ sở, tương ứng 50 phút |
| Chuyển tiếp | Lưu mã gói xuất R1 và mã gói điều chỉnh ADJ01 cùng phản hồi bên nhận; trạng thái thanh toán được theo dõi riêng, không suy ra từ trạng thái khóa |

Luồng đầy đủ là nhập kế hoạch → khai thực hiện S01/S03/S04/S05 → kiểm tra nhật ký và quyết định → duyệt → khóa R1 → phát hiện sai S05 → duyệt ADJ01 → chuyển phần chênh lệch cho bên nhận. R1 không bị sửa; báo cáo hiệu lực là số chốt cộng các điều chỉnh đã duyệt.

| Mã | Given – When – Then |
|---|---|
| AC1 | **Given** S02 hủy, S03 thay thế đã dạy và đủ quyết định; **When** duyệt đối soát; **Then** chỉ Minh nhận 3,00/3,60 từ S03, Lan không nhận giờ của S02. |
| AC2 | **Given** S04 có 100 phút, phân bổ 60%/40%; **When** tổng hợp; **Then** Lan nhận 1,20/1,20, Minh nhận 0,80/0,80, sự kiện vẫn chỉ có 100 phút. |
| AC3 | **Given** S06 là lịch cũ không diễn ra; **When** nhập lại lịch từ nguồn khác; **Then** không sinh thêm khối lượng và lưu được lý do loại trùng/thay thế. |
| AC4 | **Given** R1 đã khóa, S05 được duyệt sửa còn 50 phút; **When** lập ADJ01; **Then** ghi chênh lệch −0,50/−0,60 và giữ số cũ 1,50/1,80 của S05 trong R1. |
| AC5 | **Given** gói ADJ01 đã được bên nhận ghi nhận; **When** gửi lại cùng mã gói và cùng nội dung; **Then** bên nhận phản hồi đã nhận, không cộng giảm thêm một lần. |
| AC6 | **Given** có dữ kiện Minh thực dạy S03 nhưng thiếu quyết định bắt buộc; **When** kiểm tra; **Then** giữ 150 phút thực tế ở diện chờ công nhận, không đưa 3,00/3,60 vào số chốt và không ghi sang Lan. |

AC6 là nhánh ngoại lệ độc lập với dữ kiện hồ sơ đủ ở mục 8.1, không dùng để thay số R1 đã tính. Chỉ khi bổ sung quyết định và duyệt đúng phiên bản mới đưa khối lượng chờ vào đợt theo quy tắc bổ sung của cơ sở.

Ba lựa chọn thiết kế quan trọng:

1. **Một sự kiện, nhiều phần tham gia:** giữ 100 phút của S04 đúng một lần, còn quyền ghi nhận của Lan/Minh nằm ở từng phần. Nhờ vậy lớp ghép và đồng giảng không làm phình thời lượng lớp.
2. **Duyệt gắn phiên bản và chính sách:** số giờ không tách rời căn cứ. Khi thời lượng đổi, phải duyệt phần sửa theo chính sách áp dụng ngày thực hiện, không mặc định áp chính sách tại ngày phát hiện sai.
3. **Điều chỉnh là chênh lệch có liên kết:** bên nhận đã có R1 nên chỉ cần nhận ADJ01 một lần. Nếu gửi lại toàn bộ số mới như một khoản phát sinh, tổng có thể bị cộng trùng hoặc trừ trùng.

## 9. Những tình huống đào tạo dễ làm đối soát sai

### 9.1. Dạy bù không phải cứ thêm lịch là thêm giờ

Phải biết dạy bù cho buổi nào, bù toàn bộ hay một phần và phần đó đã được thực hiện trước đó chưa. Nếu S05 thiếu 25 phút rồi có buổi bù đúng 25 phút, tổng thực hiện tăng thêm 0,50 tiết cơ sở khi buổi bù thực sự diễn ra.

Không cộng thêm cả một buổi theo định mức kế hoạch nếu căn cứ chỉ chứng minh đã bù 25 phút.

### 9.2. Dạy thay và phê duyệt muộn

Người trên kế hoạch và người thực dạy là hai vai trò. Hồ sơ dạy thay cần nêu người thay, phần thay, thời điểm và thẩm quyền chấp thuận.

Nếu chưa đủ quyết định, giữ khối lượng chờ xử lý. Không ghi cho người cũ để “đủ hồ sơ”, rồi để hai giảng viên tự chia tiền ngoài hệ thống.

### 9.3. Ghép lớp và công nhận học phần tương đương

Hai lớp học phần có thể cùng học một sự kiện thực tế. Nếu chính sách coi đó là một lần giảng dạy, phải có một sự kiện chung và các liên kết đến hai lớp, thay vì hai bản ghi độc lập rồi cộng đôi giờ.

Khi hai khóa áp dụng hai chương trình khác nhau, phải kiểm tra quyết định tương đương và phạm vi ghép lớp theo từng phiên bản chương trình. Cùng tên học phần không đủ để suy ra cùng nội dung hoặc cùng điều kiện tham gia.

Nếu quy mô ghép lớp ảnh hưởng hệ số, cần quy tắc xác định người học hợp lệ, loại trùng và thời điểm chốt; không tự nhân giờ với số lớp liên kết.

### 9.4. Đăng ký, tranh suất cuối và danh sách chờ

Giả sử hai người cùng yêu cầu suất cuối của lớp. Chỉ lần đăng ký được xác nhận thành công theo quy tắc của cơ sở mới chiếm suất; yêu cầu còn lại có thể vào danh sách chờ.

Khi đối soát:

- Không lấy số yêu cầu gửi lên hệ thống làm số người đã đăng ký.
- Không cộng người trong danh sách chờ vào quy mô lớp nếu chính sách chỉ tính đăng ký đã xác nhận.
- Dùng ảnh chụp dữ liệu tại mốc chốt được quy định, không lấy danh sách hiện tại thay cho dữ liệu của đợt đã khóa.
- Phân biệt số người có quyền học, số người có mặt và số người được tính hệ số.

Tranh suất hoặc thay đổi danh sách không tự tạo hay xóa thời gian giảng viên đã thực dạy.

### 9.5. Tiên quyết, học lại và công nhận tín chỉ

Khi xác minh tính hợp lệ của lớp hoặc người học, dùng chương trình áp dụng cho đúng khóa và chính sách đăng ký có hiệu lực:

- Người học K2026 phải được kiểm tra theo CNTT-K2026-v1 hoặc quyết định chuyển chương trình hợp lệ, không mặc định theo chương trình mới nhất.
- Một kết quả công nhận tín chỉ có thể đáp ứng tiên quyết nếu chính sách cho phép, nhưng không tạo buổi giảng đã thực hiện tại cơ sở.
- Một lần đăng ký học lại có thể thuộc lớp mới; phải phân biệt với lần đăng ký trước để không đếm trùng người học khi tổng hợp.
- Nếu phát hiện người học được đăng ký sai tiên quyết, xử lý sai sót học vụ riêng. Không tự xóa giờ giảng đã diễn ra hoặc giữ nguyên hệ số quy mô lớp mà không xem quy tắc điều chỉnh.

Khối lượng giảng dạy, tính hợp lệ của đăng ký và kết quả học tập liên quan nhau nhưng không phải cùng một hồ sơ.

### 9.6. Trùng lịch và xung đột giảng viên

Giảng viên xuất hiện ở hai lớp cùng khoảng thời gian cần được kiểm tra:

- Có lớp ghép cùng một sự kiện không?
- Có quyết định đổi lịch hoặc dạy thay chưa đồng bộ không?
- Hai phần tham gia thực tế có diễn ra ở các đoạn thời gian khác nhau không?
- Có ghi trùng từ hai nguồn không?

Nếu chưa giải thích được, giữ hồ sơ ở trạng thái cần xử lý; không duyệt cả hai chỉ vì mỗi lớp có một người xác nhận.

### 9.7. Thi, thi lại và phúc khảo

Một lớp có thể có nhiều lần thi của người học, nhưng số lần thi không phải số buổi giảng. Học lại, thi lại và phúc khảo có đối tượng, căn cứ và loại công việc khác nhau.

Ví dụ, một giảng viên vừa dạy lớp, vừa coi thi và tham gia phúc khảo phải có các hồ sơ công việc tương ứng. Không gắn tất cả vào một buổi dạy để tăng số tiết, cũng không tính lại toàn bộ giờ dạy khi người học thi thêm lần nữa.

## 10. Đối soát cần so sánh những gì?

Đối soát không chỉ là kiểm tra hai tổng số có bằng nhau. Hai tổng có thể bằng nhau trong khi sai người hoặc sai lớp.

| Chiều kiểm tra | Câu hỏi cần trả lời |
|---|---|
| Phạm vi | Các bên có cùng cơ sở, kỳ học, ngày thực hiện và mốc chốt dữ liệu không? |
| Danh tính | Có cùng sự kiện, lớp học phần và giảng viên không? |
| Số lượng | Có cùng phút thực dạy, tỷ lệ và số cơ sở không? |
| Chính sách | Có cùng phiên bản, hệ số, cách làm tròn và đơn vị không? |
| Trạng thái | Có bên nào đưa cả hồ sơ nháp, bị trả lại hoặc chưa được công nhận vào tổng không? |
| Điều chỉnh | Có tính đủ dòng điều chỉnh và loại phiên bản bị thay thế không? |
| Chuyển tiếp | Dòng này đã gửi, bị từ chối, được nhận hay bị gửi lặp? |

Một dòng chênh lệch cần có mã nguyên nhân, người xử lý, hạn xử lý theo quy chế, quyết định và tham chiếu căn cứ. Các nguyên nhân thường gặp:

- Thiếu hoặc thừa sự kiện.
- Sai người dạy thay.
- Sai thời lượng hoặc tỷ lệ đồng giảng.
- Sai loại hoạt động/hệ số.
- Dùng nhầm chính sách hoặc mốc dữ liệu.
- Bỏ sót điều chỉnh.
- Gửi lại cùng dữ liệu thành một dòng mới.

Đợt có thể chốt phần đã thống nhất và giữ riêng phần tranh chấp nếu quy chế cho phép. Phải công khai phạm vi chưa chốt, không trình bày tổng tạm tính như kết quả cuối cùng.

## 11. Các bất biến và tình huống kiểm chứng

Các ràng buộc dưới đây là điểm kiểm chứng nghiệp vụ, không phải quy định pháp luật dùng chung:

1. Một phần tham gia ở một phiên bản hiệu lực không được công nhận hai lần trong cùng phạm vi đối soát.
2. Gửi lại cùng yêu cầu hoặc nhập lại cùng nguồn không làm tăng khối lượng.
3. Buổi hủy không có số thực hiện, trừ khi có phần thực tế diễn ra được ghi nhận riêng và có căn cứ.
4. Phiên bản đã duyệt phải gắn với đúng dữ liệu và chính sách.
5. Chốt đợt không làm mất hồ sơ chờ xử lý.
6. Sửa hồ sơ đã khóa phải có liên kết điều chỉnh và thẩm quyền.
7. Theo chính sách ví dụ, tổng tỷ lệ của các phần đồng giảng là 100%; không cho phép 60% và 60% cùng được duyệt.
8. Tổng hợp ở cấp sự kiện không cộng lặp thời lượng theo số giảng viên hoặc số lớp liên kết.
9. Dữ liệu thực tế và kết quả công nhận có thể khác nhau nhưng phải giải thích được.
10. Một dòng chuyển tiếp đã được nhận không được tạo khoản nhận trùng khi gửi lại.

| Tình huống kiểm chứng | Kết quả mong đợi |
|---|---|
| Giảng viên gửi xác nhận S01 hai lần do mạng chậm | Một hồ sơ hiệu lực, không tăng số tiết |
| Lịch vẫn có tên Lan nhưng S03 do Minh thực dạy | Công nhận cho Minh khi đủ căn cứ, không đồng thời ghi cả cho Lan |
| Có nhật ký lớp nhưng thiếu quyết định dạy thay bắt buộc | Giữ dữ kiện thực tế, chờ quyết định công nhận |
| S04 khai Lan 60%, Minh 60% | Không duyệt theo MH-TGD-2026.2; yêu cầu làm rõ phân bổ |
| Hai lớp ghép trỏ về cùng một sự kiện | Không nhân đôi thời lượng ở tổng giờ giảng |
| S05 được đổi từ 75 thành 50 phút sau khóa | Có điều chỉnh −0,50 tiết cơ sở và −0,60 tiết quy đổi |
| Hồ sơ tháng 9 duyệt sau mốc chốt | Bổ sung/điều chỉnh theo quy tắc, giữ ngày thực hiện thật |
| Người trong danh sách chờ được nhận vào lớp sau mốc chốt | Xử lý theo quy tắc mốc dữ liệu, không tự thay số của đợt đã khóa |
| Một người có hai lần thi trong cùng lần đăng ký | Không tạo thêm hai buổi giảng |
| Áp dụng lại dữ liệu sau khi chính sách mới ban hành | Giữ chính sách cũ nếu không có căn cứ áp dụng hồi tố |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Sao chép 150 phút của S02 từ lịch sang thực hiện dù buổi đã hủy | Đồng nhất kế hoạch với thực tế; ghi giờ cho người không dạy | Sai: Lan nhận giờ S02. Đúng: S02 hủy, số thực hiện bằng 0; chỉ nhận giờ S03 cho Minh khi đủ căn cứ. |
| Hai dòng S04 đều nhận đủ 100 phút để cộng thành 200 phút | Nhầm thời lượng sự kiện với đóng góp cá nhân; tăng gấp đôi khối lượng | Giữ sự kiện 100 phút; áp phân bổ 60%/40%, ra 1,20 và 0,80 tiết cơ sở. |
| Kết luận vượt giờ vì kế hoạch 10 tiết nhưng kết quả quy đổi 11 tiết | So sánh hai đơn vị khác nhau; che mất phần thiếu thời lượng | So 10 tiết kế hoạch với 9,50 tiết cơ sở thực hiện, thiếu 0,50; báo 11,00 tiết quy đổi ở cột riêng. |
| Nhập mỗi lớp ghép thành một buổi độc lập rồi cộng giờ | Định danh theo lớp thay vì sự kiện chung; tính hai lần một lần thực dạy | Dùng một mã sự kiện có hai liên kết lớp và quyết định ghép; chỉ tính một lần theo chính sách ví dụ. |
| Thay 75 thành 50 phút ngay trong bản R1 đã khóa | Mất lịch sử từng chuyển giao; bên nhận không biết cần giảm khoản nào | Giữ R1, tạo ADJ01 liên kết S05 với chênh lệch −0,50/−0,60 và phê duyệt riêng. |
| Lấy toàn bộ yêu cầu đăng ký và danh sách chờ hiện tại để tính hệ số lớp | Sai trạng thái và sai mốc; tranh suất cuối có thể làm tăng quy mô giả | Chốt các lần đăng ký hợp lệ theo thời điểm và phiên bản chính sách cơ sở; loại chờ/hủy theo quy tắc, không sửa ngầm ảnh chụp đợt khóa. |
| Công nhận S03 cho Lan vì thiếu quyết định dạy thay của Minh | Ưu tiên khớp hồ sơ kế hoạch thay sự thật; sai người thụ hưởng | Giữ Minh là người thực dạy, đưa khối lượng vào diện chờ quyết định; chỉ công nhận sau khi đủ điều kiện. |

## Bài thực hành

Tiếp tục dùng cơ sở A và chính sách MH-TGD-2026.2. Mỗi tình huống dưới đây **độc lập**, không cộng dồn vào ví dụ ở mục 8 hoặc vào nhau.

### Bài 1. Dạy bù một phần

Một buổi lý thuyết dự kiến 100 phút, thực dạy 75 phút. Sau đó cùng giảng viên dạy bù 25 phút, được ghi nhận đầy đủ và liên kết đúng buổi gốc. Không có đồng giảng.

Đầu ra: lập bảng trước bù, phần bù và tổng sau bù với hai cột tiết cơ sở/tiết quy đổi; kết luận có được ghi thêm một buổi 100 phút hay không và giải thích.

### Bài 2. Lớp ghép

Hai lớp học phần cùng tham gia một sự kiện lý thuyết 150 phút do một giảng viên dạy. Quyết định ghép lớp xác nhận chỉ có một sự kiện; không có hệ số quy mô lớp khác ngoài hệ số lý thuyết 1,2.

Đầu ra: tính tổng tiết cơ sở và quy đổi; liệt kê định danh, liên kết và căn cứ phải giữ để không cộng hai lần. Nêu kết quả khi nhập lại cùng sự kiện từ nguồn của lớp thứ hai.

### Bài 3. Điều chỉnh sau khóa

Một buổi thực hành được chốt cho Lan 100 phút, tỷ lệ 100%. Sau đối soát, xác định Lan và Minh thực tế cùng tham gia 100 phút, tỷ lệ được duyệt lần lượt là 60% và 40%. Không thay đổi thời lượng sự kiện.

Đầu ra: lập dòng điều chỉnh của từng người cho số cơ sở và số quy đổi; kiểm tra tổng lớp trước/sau; giải thích vì sao không chỉ sửa tên giảng viên trên bản đã khóa.

### Bài 4. Thiết kế gói chốt có phần chờ ngoại lệ

Đợt EX4-R1 của cơ sở A chốt cuối ngày 30/09/2026, gồm hai sự kiện lý thuyết: E41 do Lan thực dạy 100 phút, hồ sơ đủ và đã duyệt; E42 do Minh dạy thay 150 phút, có nhật ký nhưng thiếu quyết định bắt buộc. Ngày 02/10/2026 quyết định E42 được bổ sung hợp lệ. Quy tắc riêng của tình huống: chỉ bản đã duyệt tại mốc chốt mới vào R1; hồ sơ duyệt muộn chuyển gói bổ sung EX4-SUP01, vẫn giữ ngày thực hiện tháng 9 và MH-TGD-2026.2. Không có hệ số khác hoặc đồng giảng.

Đầu ra: lập số chốt R1, bảng phần chờ và gói bổ sung sau khi kiểm tra/duyệt; nêu các trường truy vết tối thiểu. Viết hai tiêu chí Given–When–Then cho thiếu quyết định và gửi lặp gói bổ sung. Không được tự coi ngày nhận quyết định là ngày dạy.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** Trước bù có 75/50 = **1,50 tiết cơ sở**, tương ứng **1,80 tiết quy đổi**. Buổi bù thêm **0,50 tiết cơ sở** và **0,60 tiết quy đổi**. Tổng sau bù là **2,00** và **2,40**. Không cộng thêm một buổi 100 phút; chỉ ghi phần 25 phút thực sự được bù vì kế hoạch chưa phải bằng chứng thực hiện.

**Bài 2:** Chỉ có **3,00 tiết cơ sở**, tương ứng **3,60 tiết quy đổi**. Cần một định danh sự kiện chung, hai liên kết lớp và hồ sơ ghép lớp. Hai lớp không làm xuất hiện hai lần thực dạy. Nhập lại từ nguồn thứ hai phải đối chiếu về sự kiện hiện có, không tạo thêm số công nhận.

**Bài 3:** Bản cũ ghi Lan **2,00 tiết cơ sở**, hệ số thực hành 1,0 nên cũng là **2,00 tiết quy đổi**. Phân bổ đúng là Lan **1,20**, Minh **0,80**. Dòng điều chỉnh của Lan là **−0,80**; của Minh là **+0,80**, cho cả số cơ sở và số quy đổi. Tổng lớp vẫn **2,00**. Phải giữ lịch sử vì bản cũ đã được khóa và có thể đã chuyển tiếp; sửa lặng lẽ sẽ làm người nhận không biết cần điều chỉnh ai và bao nhiêu.

**Bài 4:**

| Đầu ra | Lan | Minh | Tổng được công nhận |
|---|---|---|---|
| EX4-R1 tại mốc chốt | E41: 2,00/2,40 | E42: chưa đưa vào số chốt | 2,00/2,40 |
| Phần chờ tách riêng | Không có | E42: 150 phút thực tế, khối lượng dự kiến 3,00/3,60, chưa công nhận | Không cộng 3,00/3,60 vào R1 |
| EX4-SUP01 sau kiểm tra và duyệt | Không phát sinh | E42: +3,00/+3,60 | Bổ sung 3,00/3,60 |
| Báo cáo hiệu lực R1 cộng SUP01 | 2,00/2,40 | 3,00/3,60 | 5,00/6,00 |

Các cặp số theo thứ tự tiết cơ sở/tiết quy đổi. Quyết định đến ngày 02/10 chưa tự động làm hồ sơ thành đã duyệt: phải kiểm tra phạm vi quyết định và duyệt đúng phiên bản trước khi xuất SUP01. Cần giữ cơ sở, kỳ/lớp, mã sự kiện, phần tham gia, ngày thực hiện, nhật ký, quyết định, người/thời điểm duyệt, chính sách, mốc chốt, mã gói và phản hồi bên nhận. SUP01 liên kết hồ sơ chờ E42 của R1 để tránh đưa cùng phần này vào cả gói bổ sung lẫn một đợt khác.

- **Given** E42 thiếu quyết định bắt buộc; **When** chốt EX4-R1; **Then** giữ 150 phút thực tế và lý do chờ, loại phần công nhận của E42 khỏi số chốt vì chưa đủ điều kiện duyệt.
- **Given** EX4-SUP01 đã được nhận; **When** gửi lại cùng mã và nội dung; **Then** phản hồi đã nhận, không cộng thêm 3,00/3,60 lần nữa vì đây là cùng một phần công nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lịch đã duyệt vẫn chưa đủ để xác nhận giờ giảng thực hiện?
2. Một người được công nhận tín chỉ hoặc thi lại có tự tạo thêm giờ giảng cho lớp không? Vì sao?
3. Khác biệt giữa trạng thái buổi bị hủy và hồ sơ bị trả lại là gì?
4. Khi nào cần dùng chương trình áp dụng cho khóa thay vì chương trình mới nhất để kiểm tra lớp ghép?
5. Vì sao dấu duyệt không được giữ nguyên khi sửa tỷ lệ đồng giảng hoặc đổi chính sách tính?
6. Nếu tổng giờ của hai bên bằng nhau thì đã đủ để kết luận đối soát khớp chưa?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lịch chỉ chứng minh kế hoạch, không chứng minh buổi diễn ra, thời lượng và người thực dạy. Cần căn cứ thực hiện cùng các quyết định thay đổi theo chính sách cơ sở.
2. Không. Công nhận tín chỉ là kết quả học vụ, lần thi là sự kiện đánh giá, còn giờ giảng phải có hoạt động dạy thực tế; không chuyển đổi các hồ sơ này thành buổi dạy để cộng giờ.
3. Buổi bị hủy mô tả sự kiện không diễn ra; hồ sơ bị trả lại mô tả quy trình cần bổ sung. Một buổi có thể đã diễn ra nhưng hồ sơ vẫn bị trả lại, nên không được xóa thực tế hoặc tự duyệt.
4. Khi hai khóa có chương trình hoặc học phần khác phiên bản. Phải đối chiếu chương trình áp dụng, quyết định tương đương và phạm vi ghép được duyệt; cùng tên học phần không chứng minh tương đương.
5. Duyệt là chấp thuận nội dung và quy tắc cụ thể. Tỷ lệ hoặc chính sách đổi sẽ đổi quyền ghi nhận/số tính, nên phải tạo phiên bản và duyệt lại, hoặc lập điều chỉnh nếu bản gốc đã khóa.
6. Chưa. Sai người dạy thay hoặc bù trừ hai lỗi có thể vẫn giữ nguyên tổng. Cần đối chiếu sự kiện, người, đơn vị, chính sách, mốc dữ liệu, trạng thái và điều chỉnh ở cấp dòng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng công nhận truy được về sự kiện, phần tham gia, lớp học phần và người thực dạy; không chỉ có mã lịch.
- [ ] Cơ sở, kỳ học, chương trình áp dụng cho khóa, phạm vi ngày thực hiện và mốc chốt được ghi rõ trong gói đối soát.
- [ ] Phiên bản chính sách được chọn theo tiêu chí đã công bố; đơn vị 50 phút và các hệ số của ví dụ không bị coi là quy tắc chung.
- [ ] Buổi hủy và lịch bị thay thế không phát sinh số thực hiện; buổi bù chỉ cộng phần thực sự diễn ra.
- [ ] Đồng giảng thỏa tổng tỷ lệ theo chính sách ví dụ, lớp ghép dùng sự kiện chung và không nhân đôi thời lượng.
- [ ] Cảnh báo trùng lịch được kiểm tra bằng khoảng thực tế, dạy thay và lớp ghép trước khi công nhận.
- [ ] Nếu có hệ số quy mô lớp, danh sách chốt phân biệt đăng ký đã xác nhận, chờ, hủy và các lần học lại; không suy số người từ số yêu cầu.
- [ ] Tách phút thực dạy, tiết cơ sở, tiết quy đổi và khối lượng chờ; không so kế hoạch cơ sở với số quy đổi.
- [ ] Bản đã khóa bất biến; mọi sửa sai có dòng chênh lệch liên kết, căn cứ và thẩm quyền, báo cáo hiệu lực tính đủ điều chỉnh.
- [ ] Gói chuyển tiếp có mã chống ghi nhận lặp và phản hồi bên nhận; không gắn trạng thái đã thanh toán chỉ vì đã khóa.
- [ ] Hồ sơ thi, phúc khảo và công nhận tín chỉ không bị cộng vào giờ giảng; bằng chứng chỉ chia sẻ dữ liệu cá nhân cần thiết theo quyền.

## 13. Kết luận

Xác nhận giờ giảng tốt phải trả lời đồng thời năm câu hỏi:

- **Dạy gì, cho lớp nào và trong bối cảnh chương trình/kỳ học nào?**
- **Buổi nào thực sự diễn ra, với thời lượng bao nhiêu?**
- **Ai thực hiện phần nào, có căn cứ và thẩm quyền gì?**
- **Khối lượng được công nhận theo chính sách của cơ sở và phiên bản nào?**
- **Kết quả đã vào đợt đối soát nào, có điều chỉnh hay chuyển tiếp ra sao?**

Giữ riêng kế hoạch, thực hiện, công nhận và thanh toán giúp xử lý được dạy thay, đồng giảng, dạy bù, ghép lớp và sửa sai sau khóa mà không đánh mất sự thật đào tạo hoặc ghi nhận trùng khối lượng.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo – Thông tư 20/2020/TT-BGDĐT, quy định chế độ làm việc của giảng viên cơ sở giáo dục đại học.** Tra cứu định mức và quy đổi hoạt động giảng viên để phân tích loại công việc, căn cứ công nhận; khi áp dụng thật phải kiểm tra văn bản sửa đổi/thay thế và quy chế hiện hành của cơ sở. Cổng chính thức: [moet.gov.vn](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo – Thông tư 08/2021/TT-BGDĐT, ban hành Quy chế đào tạo trình độ đại học.** Tra cứu bối cảnh chương trình, tổ chức giảng dạy, đánh giá và công nhận kết quả để tách hồ sơ đào tạo khỏi hồ sơ giờ giảng; không dùng văn bản này thay quy tắc duyệt khối lượng của cơ sở. Cổng tra cứu văn bản chính thức: [vbpl.vn](https://vbpl.vn/).
3. **European Commission – ECTS Users’ Guide (2015).** Tra cứu quan hệ tín chỉ với chuẩn đầu ra và khối lượng học tập của người học; dùng để kiểm tra vì sao tín chỉ không phải bằng chứng giờ giảng thực hiện, không dùng hệ ECTS để suy hệ số MH-TGD-2026.2. Cổng xuất bản chính thức: [op.europa.eu](https://op.europa.eu/).

Các nguồn trên là điểm tra cứu chuyên môn, không xác nhận hiệu lực pháp lý hiện tại cho một hồ sơ cụ thể. Chính sách MH-TGD-2026.2, chương trình CNTT-K2026-v1 và mã chứng từ trong bài đều giả định; triển khai thật cần đối chiếu cơ sở, chương trình áp dụng từng khóa và phiên bản chính sách có hiệu lực.
