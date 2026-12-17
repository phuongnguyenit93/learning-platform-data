# Cơ sở hủy lịch hàng loạt khi phòng khám ngừng phục vụ

> **Trọng tâm bài học:** Thiết kế một đợt hủy lịch có phạm vi và danh sách phiên bản được duyệt, nhưng vẫn kiểm tra lại trạng thái hiện hành của từng lịch trước khi ghi nhận. **Nguyên tắc cốt lõi:** Không hủy lịch đã tiếp nhận hoặc ghi đè lịch đã đổi; mỗi tác động hủy, bố trí lại, liên hệ và tài chính phải truy được về quyết định gốc, đúng bên chi trả và không phát sinh trùng khi xử lý lại.

> **Phạm vi bài học:** Phân tích nghiệp vụ khi một phòng khám tạm ngừng phục vụ và cơ sở phải xử lý các lịch hẹn bị ảnh hưởng. Toàn bộ cơ sở, mã, thời điểm, số tiền, phê duyệt, thông báo và giao dịch bên dưới đều là dữ liệu giả lập. Người học chỉ lập mô hình và đối chiếu kết quả; không hủy lịch, đổi lịch, gửi tin nhắn hay chuyển tiền trên hệ thống thật. Bài không hướng dẫn chẩn đoán, phân loại mức độ bệnh hoặc điều trị.

## Mục tiêu học tập

- Xác định đúng tập lịch giao với khoảng ngừng phục vụ theo cơ sở, phòng, dịch vụ và múi giờ, kể cả lịch nằm ở ranh giới thời gian.
- Phân biệt danh sách chụp đã duyệt với dữ liệu hiện hành; phân loại lịch đủ điều kiện, đã tiếp nhận, đã hủy và xung đột phiên bản.
- Thiết kế bảng kết quả từng dòng và các tiêu chí nghiệm thu bảo toàn hồ sơ, lượt, chỉ định, kết quả cùng liên kết lịch thay thế.
- Tính khoản hoàn hoặc chuyển phân bổ theo từng bên trả từ tiền thực thu, không dùng giá trị bảo hiểm dự kiến làm tiền hoàn.
- Kiểm chứng việc thử lại sau lỗi hoặc mất phản hồi không tạo trùng lịch thay thế, yêu cầu hoàn hay nhiệm vụ liên hệ.

## 1. Hủy hàng loạt là một quyết định có phạm vi, không phải sửa đồng loạt một trạng thái

Phòng khám ngừng phục vụ có thể do sửa chữa cơ sở vật chất, thiếu nguồn lực theo kế hoạch hoặc một quyết định vận hành đã được người có thẩm quyền xác nhận. Nhu cầu nghiệp vụ không chỉ là chuyển nhiều lịch hẹn sang “đã hủy”. Cơ sở còn phải trả lời:

- Chính xác cơ sở, phòng, loại dịch vụ và khoảng thời gian nào bị ảnh hưởng?
- Những lịch nào còn chờ phục vụ, lịch nào đã được tiếp nhận và lịch nào đã được đổi trước đó?
- Ai duyệt danh sách nào, ở phiên bản nào? Nếu danh sách thay đổi sau khi duyệt thì xử lý ra sao?
- Với từng lịch, người bệnh chọn chờ liên hệ, đổi lịch hay nhận lại phần tiền đủ điều kiện hoàn?
- Phần nào do người bệnh chịu, phần nào do tổ chức chi trả hoặc bên bảo hiểm chịu? Khoản nào mới dự kiến, khoản nào thực sự đã thu?
- Kết quả của từng dòng có truy được tới lịch gốc, quyết định duyệt, lịch thay thế và chứng từ tài chính không?

Một đợt có thể kết thúc xử lý danh sách nhưng vẫn còn trường hợp chờ liên hệ hoặc chờ giải quyết tiền. Vì vậy, **tiến độ hủy lịch, tiến độ bố trí lại, tiến độ liên hệ và tiến độ tài chính phải được theo dõi riêng**.

Sau bài học, người học có thể lập phạm vi đợt ngừng phục vụ; thiết kế danh sách chụp tại thời điểm duyệt; phân loại từng lịch theo điều kiện hiện hành; mô tả kết quả một phần và thử lại không tạo trùng; đối chiếu lịch, trách nhiệm chi trả và tiền thực thu bằng bộ dữ liệu giả lập.

## 2. Phân biệt các đối tượng trước khi xác định tác động

| Đối tượng | Ý nghĩa trong bài | Hủy đợt lịch được phép làm gì? |
|---|---|---|
| Hồ sơ người bệnh | Định danh và thông tin hành chính của một người | Chỉ tham chiếu đúng hồ sơ; không xóa hay gộp hồ sơ vì một lịch bị hủy |
| Lịch hẹn | Cam kết thời gian, địa điểm, dịch vụ và nguồn lực dự kiến | Có thể hủy khi đủ điều kiện; lưu lý do phía cơ sở và lịch sử |
| Lượt khám/lượt phục vụ | Diễn biến tiếp nhận, phục vụ thực tế, có thể được chuẩn bị trước | Kiểm tra trạng thái thực tế; không hủy lượt đã tiếp nhận bằng đợt hủy lịch |
| Chỉ định/yêu cầu dịch vụ | Yêu cầu thực hiện một dịch vụ, có vòng đời riêng | Không suy ra phải hủy toàn bộ chỉ định chỉ vì lịch hẹn đổi trạng thái |
| Kết quả | Sản phẩm thông tin của dịch vụ đã thực hiện | Không xóa, sửa hoặc tạo phiên bản mới chỉ để “đồng bộ” với hủy lịch |
| Khoảng giờ và nguồn lực | Khả năng nhận lịch của phòng, nhân sự, thiết bị | Chặn nhận lịch mới trong phạm vi ngừng phục vụ; không vô tình mở lại khi bỏ đặt chỗ cũ |
| Khoản phải thu, khoản thu, khoản hoàn | Nghĩa vụ và chuyển động tài chính, phân tách theo bên chi trả | Đánh giá trên từng khoản; không coi tổng giá dự kiến là tiền có thể hoàn |
| Đợt xử lý và dòng xử lý | Quyết định hàng loạt và kết quả riêng của từng lịch | Giữ phạm vi được duyệt, phiên bản đầu vào, số lần xử lý và kết quả có thể đối soát |

HL7 FHIR R4 phân biệt thông tin đặt lịch trong Appointment với thông tin lượt phục vụ trong Encounter. Encounter có thể tồn tại ở trạng thái dự kiến trước khi tương tác thực tế diễn ra. Vì vậy, chỉ thấy có mã lượt chưa đủ kết luận rằng đã tiếp nhận; ngược lại, không được bỏ qua bằng chứng tiếp nhận chỉ vì màn hình lịch vẫn hiển thị “đã đặt”. Tham khảo [Appointment](https://hl7.org/fhir/R4/appointment.html) và [Encounter](https://hl7.org/fhir/R4/encounter.html).

Các nhãn trạng thái và mã kết quả trong bài là **mô hình nghiệp vụ minh họa**, không phải bộ mã bắt buộc của FHIR. BA cần xác nhận ánh xạ với hệ thống và quy trình của cơ sở.

## 3. Xác định ranh giới đợt ngừng phục vụ

### 3.1. Mô tả quyết định ngừng phục vụ

Một quyết định cần có tối thiểu:

| Nhóm dữ liệu | Nội dung cần làm rõ |
|---|---|
| Định danh | Mã quyết định, phiên bản, người lập, người duyệt, lý do vận hành |
| Phạm vi tổ chức | Cơ sở, đơn vị, phòng; không dùng riêng tên phòng có thể trùng giữa các chi nhánh |
| Phạm vi thời gian | Ngày giờ bắt đầu, kết thúc, múi giờ, quy tắc xác định lịch giao với khoảng ngừng phục vụ |
| Phạm vi dịch vụ | Ngừng toàn bộ hay chỉ một nhóm dịch vụ/nguồn lực cụ thể |
| Ngoại lệ | Lịch không thuộc quyền quản lý, lịch đã tiếp nhận, lịch chuyển cơ sở, trường hợp đang xử lý riêng |
| Chính sách tiếp theo | Đơn vị nhận bàn giao, nguyên tắc liên hệ, đổi lịch, xét hoàn, người chịu trách nhiệm tồn đọng |
| Dấu vết | Tài liệu quyết định, danh sách chụp, phiên bản quy tắc và mốc hiệu lực |

Ví dụ quy tắc thời gian của bài: khoảng ngừng phục vụ là **[08:00, 12:00)**, tức gồm mốc 08:00 nhưng không gồm 12:00. Lịch bị ảnh hưởng khi khoảng thời gian lịch giao với khoảng ngừng: bắt đầu lịch trước 12:00 và kết thúc lịch sau 08:00. Lịch 07:45–08:15 cũng phải được xem xét; lịch kết thúc đúng 08:00 thì không. Đây là lựa chọn cho ca giả lập, cần được cơ sở thống nhất khi đặc tả thật.

Không tự mở rộng sang toàn bộ ngày, phòng cùng tên ở cơ sở khác, chuỗi lịch lặp trong nhiều tuần hoặc tất cả lịch của một người bệnh.

### 3.2. Chặn tiếp nhận lịch mới không đồng nghĩa hủy các lịch đang có

Đợt xử lý có hai luồng liên quan nhưng khác nhau:

1. Mô hình hóa việc phòng không còn nhận lịch mới trong khoảng ngừng phục vụ.
2. Xử lý các cam kết đã tồn tại theo danh sách được duyệt.

Nếu chỉ hủy các lịch cũ mà không giữ trạng thái không phục vụ của nguồn lực, các chỗ vừa giải phóng có thể xuất hiện lại như chỗ trống. Ngược lại, chặn đặt mới không tự giải quyết các lịch đã đặt. Theo FHIR R4, Slot biểu diễn khoảng thời gian và có thể ở trạng thái bận ngay cả khi không gắn lịch hẹn; điều này giúp phân biệt tình trạng nguồn lực với từng đặt chỗ. Xem [Slot](https://hl7.org/fhir/R4/slot.html).

Trong mô hình bài học, quyết định ngừng phục vụ phải có hiệu lực đối với luồng đặt mới trước khi đợt hủy được xử lý. Nếu phát hiện lịch mới lọt vào sau lúc chụp danh sách, không tự thêm lịch đó vào đợt đã duyệt: đưa vào danh sách phát sinh để được xem xét và phê duyệt bổ sung.

## 4. Vai trò và giới hạn quyền truy cập

| Vai trò | Quyền nghiệp vụ trong mô hình | Không được mặc nhiên làm |
|---|---|---|
| Quản lý cơ sở | Xác nhận ngừng phục vụ, duyệt phạm vi thuộc cơ sở | Duyệt thay đơn vị ngoài quyền; sửa lịch sử thu tiền |
| Điều phối lịch | Lập danh sách, đề xuất phương án, xử lý dòng đủ điều kiện | Tự đổi phạm vi đã duyệt; hủy lượt đã tiếp nhận |
| Bộ phận tiếp nhận | Xác minh người bệnh đã đến/đã tiếp nhận; nhận các dòng ngoại lệ | Sửa ngược trạng thái chỉ để đợt hủy chạy qua |
| Bộ phận liên hệ | Xem thông tin liên hệ tối thiểu và nhiệm vụ được giao | Xem toàn bộ kết quả chuyên môn, danh sách tài chính không cần thiết |
| Bộ phận tài chính | Xác minh khoản thực thu, bên trả, phân bổ, hoàn và đối chiếu | Hoàn toàn bộ cho người bệnh khi có phần do tổ chức khác trả |
| Người kiểm soát được phân quyền | Đọc báo cáo, vết duyệt và đối chiếu | Sửa/xóa nhật ký để làm khớp số liệu |

Mô hình giả lập áp dụng tách người lập và người duyệt đợt. Đây là kiểm soát được chọn cho tình huống, không phải khẳng định mọi cơ sở đều có cùng tổ chức nhân sự. Quyền phải được kiểm tra cả khi xem danh sách và khi bắt đầu xử lý, không chỉ khi mở màn hình.

Thông báo tới người bệnh hoặc người đại diện hợp lệ chỉ cần thông tin lịch bị ảnh hưởng, địa điểm, phương án liên hệ và mã tham chiếu phù hợp. Không đưa kết quả dịch vụ, chi tiết bệnh lý hay danh sách người bệnh khác vào nội dung. Trong bài, mọi địa chỉ nhận đều là định danh giả; chỉ tạo **bản xem trước**, không có kênh gửi thật.

## 5. Chụp danh sách và duyệt đúng phiên bản

### 5.1. Ba lớp cần phân biệt

- **Tiêu chí tìm kiếm:** Ví dụ cơ sở CS-MO, phòng P-02, khoảng ngừng phục vụ và nhóm dịch vụ. Tiêu chí mô tả cách xác định phạm vi.
- **Danh sách chụp:** Tập các mã lịch và phiên bản đã được đọc tại một mốc cụ thể. Đây là bằng chứng người duyệt đã nhìn thấy gì.
- **Dữ liệu hiện hành:** Trạng thái thực tế ngay trước khi xử lý từng dòng. Có thể khác danh sách chụp do người bệnh đổi lịch hoặc đã được tiếp nhận.

Không dùng lại tiêu chí để truy vấn một tập mới rồi coi đó là đúng danh sách đã duyệt. Cũng không dùng ảnh chụp cũ để bỏ qua thay đổi hiện hành.

### 5.2. Nội dung danh sách cần duyệt

Mỗi dòng giữ mã lịch, phiên bản lịch, định danh hồ sơ tối thiểu, thời gian và địa điểm, trạng thái tiếp nhận/lượt liên quan, phương án dự kiến, tóm tắt tài chính theo quyền và các cảnh báo. Đợt giữ mã danh sách chụp, thời điểm, tổng số dòng, tổng dự kiến theo từng phương án và người duyệt.

Thay đổi phạm vi, thay dòng, đổi phiên bản nguồn hoặc thay phương án có tác động đáng kể thì phải tạo phiên bản đề xuất mới và duyệt lại phần thay đổi. Phê duyệt đợt hủy **không thay cho phê duyệt hoàn tiền**, cũng không thay cho xác nhận nhận lịch mới của người bệnh nếu quy trình yêu cầu.

### 5.3. Điều kiện kiểm tra lại từng dòng

Trước khi ghi nhận một lịch bị hủy trong mô hình, cần xác nhận đồng thời:

1. Dòng có trong danh sách được duyệt và vẫn thuộc quyền của người xử lý.
2. Lịch vẫn ở đúng cơ sở, phòng, thời gian và nhóm dịch vụ chịu ảnh hưởng.
3. Phiên bản dữ liệu quyết định chưa đổi; nếu đổi thì giữ lại để rà soát, không tự ghi đè.
4. Lịch chưa hủy, chưa hoàn tất và không bị một đợt khác xử lý thành công trước đó.
5. Không có bằng chứng tiếp nhận hoặc bắt đầu phục vụ; nếu dữ liệu giữa các bộ phận mâu thuẫn thì dừng dòng để xác minh.
6. Các liên kết tài chính và phương án sau hủy được xác định đủ để không tạo cam kết sai.

Việc kiểm tra và ghi nhận chuyển trạng thái cần được coi là một quyết định nhất quán trên từng dòng: nếu trạng thái hoặc phiên bản thay đổi trong khoảng đó, dòng không được ghi đè bằng dữ liệu cũ. Không đủ chỉ “kiểm tra lúc mở màn hình”.

## 6. Luồng nghiệp vụ từ quyết định đến đối soát

```mermaid
flowchart TD
    A[Quyết định ngừng phục vụ giả lập] --> B[Xác nhận phạm vi và chặn nhận lịch mới trong mô hình]
    B --> C[Lập danh sách chụp theo mã lịch và phiên bản]
    C --> D[Phân loại tác động và đề xuất phương án]
    D --> E{Danh sách được duyệt đúng phiên bản?}
    E -->|Không| C
    E -->|Có| F[Kiểm tra lại từng dòng theo dữ liệu hiện hành]
    F --> G{Đã tiếp nhận hoặc có mâu thuẫn?}
    G -->|Có| H[Không hủy; giao tiếp nhận xác minh riêng]
    G -->|Không| I{Đã hủy hoặc phiên bản thay đổi?}
    I -->|Đã hủy| J[Bỏ qua có lý do; không lặp hoàn]
    I -->|Đổi phiên bản| K[Giữ dòng xung đột; rà soát và duyệt lại]
    I -->|Không| L[Ghi hủy do cơ sở và vết xử lý giả lập]
    L --> M[Theo dõi riêng đổi lịch, tài chính và bản xem trước thông báo]
    H --> N[Đối soát đủ mọi dòng và bàn giao tồn đọng]
    J --> N
    K --> N
    M --> N
```

### 6.1. Trước lúc hủy

Điều phối xác nhận phòng ngừng phục vụ với quản lý, chuẩn bị danh sách, phát hiện lịch vượt phạm vi và lịch đã tiếp nhận. Người duyệt thấy cả các dòng dự kiến được xử lý lẫn các dòng loại trừ, thay vì chỉ một tổng số “sẽ hủy”. Nếu danh sách có lỗi xác định phòng hoặc thời gian, dừng toàn đợt để sửa phạm vi trước.

### 6.2. Khi xử lý từng dòng

Mỗi lịch có một kết quả chính cuối cùng trong lần đối soát. Một dòng lỗi không buộc ghi lùi những lịch khác đã hủy đúng, nhưng cũng không được che giấu bằng trạng thái chung “thành công”. Các kết quả minh họa:

| Kết quả dòng | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Đã hủy hợp lệ | Kiểm tra đạt, chuyển trạng thái và lưu vết thành công | Theo dõi các nhiệm vụ sau hủy |
| Bỏ qua: đã hủy | Đã có trạng thái hủy trước đó | Ghi tham chiếu; không tạo lại hoàn hay thông báo |
| Ngoại lệ: đã tiếp nhận | Người bệnh đã bước vào quy trình phục vụ theo quy ước cơ sở | Không hủy lượt; giao đơn vị tiếp nhận xử lý vận hành riêng |
| Xung đột phiên bản | Dữ liệu hiện hành khác phiên bản đã duyệt | Giữ nguyên hiện trạng; lập đề xuất mới nếu còn cần |
| Lỗi tạm thời/chưa xác định | Chưa đủ bằng chứng biết dòng đã được ghi nhận hay chưa | Tra cứu kết quả theo mã thao tác trước khi quyết định thử lại |
| Bị chặn quyền/phạm vi | Người xử lý không còn quyền hoặc dòng không còn thuộc phạm vi | Không ghi thay đổi; chuyển người có thẩm quyền |

Cần phân biệt “chắc chắn lỗi trước khi có thay đổi” với “mất phản hồi nên chưa biết có thay đổi”. Trường hợp thứ hai không được giả định là chưa hủy rồi tạo lại toàn bộ tác động.

### 6.3. Sau lúc hủy

Bộ phận liên hệ nhận nhiệm vụ theo người bệnh/lịch, có kết quả liên hệ rõ ràng. Bộ phận tài chính nhận từng khoản cần rà soát, không nhận một lệnh hoàn chung bằng tổng doanh thu dự kiến. Điều phối theo dõi lịch thay thế. Người kiểm soát đối chiếu tổng dòng, số trạng thái mới, tiền đã thu, khoản chuyển phân bổ và khoản hoàn.

Trong môi trường học tập, các bước này được thể hiện bằng bảng trạng thái và chứng từ giả lập. “Đã gửi”, “đã hoàn” hoặc “đã đặt lại” chỉ được ghi nếu có bằng chứng tương ứng trong mô hình mô phỏng, không diễn đạt thành kết quả thực tế.

## 7. Đổi lịch, trùng lịch và các nhánh cần bàn giao

### 7.1. Đổi lịch không chỉ là thay ngày trên lịch cũ

Mô hình bài học chọn giữ lịch cũ ở trạng thái hủy do cơ sở và tạo lịch thay thế có liên kết. Cách này giúp đối soát ai bị ảnh hưởng và được bố trí lại thế nào. Một hệ thống chọn cập nhật cùng mã lịch vẫn cần giữ đầy đủ phiên bản trước/sau và lý do; không được mất dấu cam kết cũ.

Trước khi xác nhận lịch thay thế giả lập cần kiểm tra:

- Nguồn lực mới không thuộc quyết định ngừng phục vụ và đủ điều kiện nhận loại dịch vụ đó.
- Còn năng lực tại thời điểm xác nhận; danh sách chỗ trống đã xem trước không phải bằng chứng giữ được chỗ.
- Không trùng các lịch còn hiệu lực của cùng người bệnh trong quy tắc khoảng giao nhau đã thống nhất.
- Đúng cơ sở, thời gian, người tham gia cần thiết và sự xác nhận theo quy trình.
- Khoản tiền chuyển sang lịch mới giữ đúng bên chi trả, giá trị được phép và liên kết chứng từ gốc.

Nếu không giữ được chỗ mới, lịch cũ vẫn bị ảnh hưởng bởi phòng ngừng phục vụ. Kết quả là “đã hủy, chờ bố trí lại”, không phải “đổi lịch thành công”. Nếu người bệnh đã có một lịch tương đương, điều phối xác minh và liên kết quyết định xử lý; không tự tạo thêm một lịch trùng.

### 7.2. Hồ sơ nghi trùng, chỉ định đã thực hiện, kết quả đã phát hành

Khi thấy hai lịch thuộc hai hồ sơ nghi cùng một người, đợt hủy chỉ đánh dấu cần xác minh định danh. Không dùng đợt hủy để gộp hồ sơ tự động. Việc hợp nhất hồ sơ phải có quy trình duyệt riêng, bảo toàn nguồn gốc và nhật ký.

Nếu đã phát sinh tiếp nhận, chỉ định đang thực hiện hoặc kết quả, dòng cần được bàn giao để xác minh quan hệ và trách nhiệm của bộ phận sở hữu. Không hủy chỉ định, xóa kết quả hay đóng lượt để làm cho hàng loạt lịch nhìn có vẻ đồng nhất. Nếu một kết quả thực sự cần điều chỉnh vì lý do độc lập, đó là luồng sửa kết quả có phê duyệt, phiên bản và liên kết với bản trước, không phải tác động mặc định của hủy lịch.

## 8. Xử lý tiền theo khoản và đúng bên chịu trách nhiệm

### 8.1. Tách bốn khái niệm

1. **Giá trị dự kiến:** Giá dịch vụ hoặc mức phân bổ được tính trước; không đồng nghĩa đã thu.
2. **Nghĩa vụ thanh toán:** Phần mỗi bên phải chịu theo thông tin hợp lệ và quy tắc đã xác minh.
3. **Tiền thực thu:** Khoản đã có bằng chứng thu, xác định bên nộp và tham chiếu giao dịch.
4. **Tiền hoàn/chuyển phân bổ:** Quyết định và bút toán tiếp theo dựa trên khoản đủ điều kiện, không chỉ dựa trên trạng thái lịch.

Đối với bài giả lập, chính sách cho phép hoàn toàn bộ phần trả trước chưa sử dụng của lịch hủy đủ điều kiện, không thu phí hủy từ người bệnh khi cơ sở ngừng phục vụ. Đây chỉ là giả định để tính toán, không phải quy định pháp lý hay cam kết của bất kỳ cơ sở/bảo hiểm thực nào.

### 8.2. Quy tắc phân bổ

- Phần người bệnh nộp và phần tổ chức chi trả nộp phải có dòng theo dõi riêng.
- Khoản do bên bảo hiểm mới dự kiến chịu nhưng chưa thanh toán không được đưa vào tiền hoàn.
- Khi chuyển tiền sang lịch mới, giữ liên kết khoản thu gốc và bên trả; không ghi như thu tiền mới.
- Không vừa hoàn vừa chuyển cùng một giá trị sang lịch thay thế. Số dư đủ điều kiện phải trừ phần đã hoàn hoặc đã chuyển trước đó.
- Mỗi khoản hoàn giả lập có người duyệt riêng, đúng bên nhận theo chính sách đã kiểm chứng và trạng thái xác nhận riêng. Thiếu thông tin bên nhận thì chờ xác minh, không tự chọn người bệnh làm người nhận toàn bộ.
- Nếu một khoản đã thu liên quan nhiều dịch vụ, chỉ tách phần thuộc phạm vi sau đối chiếu. Không hoàn cả hóa đơn vì một lịch bị hủy.

Công thức dùng cho từng khoản trả trước trong bài:

**Phần còn có thể phân bổ = tiền đã thu − phần đã sử dụng được xác nhận − phần đã hoàn − phần đã chuyển sang cam kết khác.**

Nếu kết quả âm hoặc các chứng từ không khớp, không tạo khoản hoàn mới. Trạng thái lịch và trạng thái tiền được báo riêng, ví dụ “lịch đã hủy; khoản hoàn đang chờ xác minh”.

## 9. Sản phẩm mẫu: tám lịch trong một buổi ngừng phục vụ giả lập

### 9.1. Dữ kiện và giả định

Cơ sở **CS-MO**, phòng **P-02**, ngừng phục vụ ngày **18/06/2030**, từ **08:00 đến 12:00, UTC+07:00**. Quyết định **QD-MO-01/v1** chỉ áp dụng phòng này tại cơ sở này. Danh sách chụp **DS-MO-01/v1**, lập lúc 07:00 cùng ngày, có tám lịch, đều giao với khoảng ngừng phục vụ. Người quản lý giả lập duyệt đúng danh sách lúc 07:05. Mô hình xác nhận luồng nhận lịch mới đã bị chặn cho khoảng này trước khi lập danh sách.

Để tập trung bài toán, mỗi lịch dưới đây thuộc một hồ sơ giả khác nhau; không có dịch vụ đã sử dụng từ các khoản trả trước, trừ khi dòng nêu ngoại lệ. Mọi số tiền dùng đơn vị **đồng**, không có thuế/phí hay chênh lệch giá trong ca.

| Lịch / phiên bản chụp | Trạng thái trong danh sách chụp | Tài chính đã biết | Phương án đề xuất |
|---|---|---|---|
| LH-001 / v3 | Đã đặt, chưa tiếp nhận | Người bệnh đã trả 300.000 | Hủy; xét hoàn 300.000 cho đúng bên đã trả |
| LH-002 / v4 | Đã đặt, chưa tiếp nhận | Người bệnh đã trả 200.000; tổ chức TC-02 đã trả 400.000 | Hủy lịch cũ; đổi lịch khi xác nhận được chỗ mới và chuyển phân bổ 600.000 |
| LH-003 / v6 | Đã tiếp nhận, gắn lượt LK-003 | Người bệnh đã trả 150.000 | Loại khỏi hủy hàng loạt; giao bộ phận tiếp nhận |
| LH-004 / v2 | Đã đặt, chưa tiếp nhận tại P-02 | Người bệnh đã trả 250.000 | Kiểm tra lại phiên bản trước khi hủy |
| LH-005 / v5 | Đã hủy từ trước | Đã thu 180.000 và đã hoàn đủ 180.000 trước đợt | Bỏ qua; chỉ tham chiếu kết quả cũ |
| LH-006 / v1 | Đã đặt, chưa tiếp nhận | Bên bảo hiểm BH-06 dự kiến chịu 500.000; chưa có khoản thu | Hủy; cập nhật nghĩa vụ dự kiến theo giả định, không lập hoàn tiền |
| LH-007 / v2 | Đã đặt, chưa tiếp nhận | Người bệnh đã trả 100.000; bên BH-07 đã trả trước 300.000 theo thỏa thuận giả lập | Hủy; xét hai phần hoàn riêng đúng bên trả |
| LH-008 / v1 | Đã đặt, chưa tiếp nhận | Chưa thu tiền | Hủy; không tạo khoản hoàn |

Không suy rộng trường hợp BH-07 thành cách vận hành của bảo hiểm thực tế. Tình huống cố ý cung cấp bằng chứng đã trả trước để phân biệt với số tiền BH-06 chỉ mới dự kiến.

### 9.2. Sự kiện giữa lúc duyệt và lúc xử lý

- Lúc 07:08, LH-004 được điều phối khác chuyển sang phòng P-05 theo một quyết định hợp lệ, phiên bản trở thành v3. P-05 không ngừng phục vụ. Đợt QD-MO-01 không được dùng bản v2 để hủy lịch này.
- LH-003 vẫn đã tiếp nhận. Mô hình không hủy lịch hay lượt LK-003 qua cơ chế hàng loạt; bộ phận tiếp nhận nhận nhiệm vụ xác minh và bố trí vận hành riêng.
- Với LH-002, tình huống bổ sung một xác nhận giả lập của người bệnh cho ngày 19/06/2030, 09:00–09:30 tại P-05. Tại thời điểm xác nhận, phòng còn một chỗ phù hợp và người bệnh không có lịch giao nhau. Lịch thay thế là LH-102, liên kết LH-002; 200.000 và 400.000 vẫn được ghi theo hai bên trả ban đầu.
- Lần đầu xử lý LH-008 gặp lỗi giả lập trước khi ghi bất kỳ thay đổi nào. Mô hình tra cứu xác nhận chưa có kết quả hủy rồi thử lại đúng dòng, không chạy lại toàn bộ đợt.

### 9.3. Bảng kết quả đối soát sau xử lý giả lập

| Lịch | Kết quả chính | Bằng chứng và tác động được phép |
|---|---|---|
| LH-001 | Đã hủy hợp lệ | Có vết hủy do cơ sở; yêu cầu hoàn người bệnh 300.000, theo dõi riêng tới khi chứng từ hoàn giả lập được xác nhận |
| LH-002 | Đã hủy hợp lệ | Lịch cũ hủy; LH-102 đã xác nhận giả lập; chuyển phân bổ người bệnh 200.000 và TC-02 400.000, không ghi thu mới/hoàn |
| LH-003 | Ngoại lệ: đã tiếp nhận | Giữ nguyên lịch và lượt; có người nhận nhiệm vụ tiếp nhận riêng |
| LH-004 | Xung đột phiên bản | Giữ LH-004/v3 tại P-05; không hủy, không đổi phân bổ 250.000 |
| LH-005 | Bỏ qua: đã hủy | Tham chiếu lần hủy và hoàn 180.000 cũ; không tạo tác động tài chính mới |
| LH-006 | Đã hủy hợp lệ | Giá trị dự kiến 500.000 được giải phóng trong mô hình; tiền hoàn bằng 0 vì chưa thu |
| LH-007 | Đã hủy hợp lệ | Có hai yêu cầu hoàn: người bệnh 100.000, BH-07 300.000; không gộp 400.000 trả cho người bệnh |
| LH-008 | Đã hủy hợp lệ sau thử lại | Có một kết quả hủy duy nhất, hai lần thử có liên kết; không tạo khoản hoàn |

Đối chiếu số lượng cuối cùng:

- Tám dòng đã duyệt = **5 đã hủy hợp lệ + 1 đã tiếp nhận không hủy + 1 xung đột phiên bản + 1 đã hủy từ trước**.
- Có **5 chuyển trạng thái hủy mới**, không phải 6 chỉ vì LH-008 được thử hai lần.
- Có **1 lịch thay thế được xác nhận giả lập** là LH-102. Không coi bốn lịch hủy còn lại là đã được đổi lịch.
- Có **9 lần thử xử lý cho 8 dòng** nếu tính cả lần đầu lỗi của LH-008; số lần thử không phải số lịch.
- Có **3 dòng yêu cầu hoàn mới** thuộc 2 lịch: 300.000, 100.000 và 300.000. Lịch bị hủy chưa đồng nghĩa ba dòng này đã được thanh toán.

Đợt có thể được ghi “đã xử lý danh sách, còn ngoại lệ/tài chính cần theo dõi”, không được ghi “hoàn tất mọi nghĩa vụ” khi chưa đóng các nhiệm vụ đó.

### 9.4. Đối chiếu tiền sau khi xác nhận các chứng từ hoàn giả lập

Để minh họa một mốc tài chính tiếp theo, giả sử cả ba yêu cầu hoàn mới đều được người có thẩm quyền giả lập duyệt và có chứng từ hoàn mô phỏng thành công. Không có giao dịch thật nào được tạo.

| Chỉ tiêu | Phép tính | Giá trị |
|---|---|---:|
| Tổng tiền đã thu gốc của tám lịch | 300.000 + 600.000 + 150.000 + 250.000 + 180.000 + 0 + 400.000 + 0 | 1.880.000 |
| Đã hoàn trước đợt | LH-005 | 180.000 |
| Tiền thu ròng còn gắn với tập lịch trước các hoàn mới | 1.880.000 − 180.000 | 1.700.000 |
| Hoàn mới cho người bệnh | LH-001: 300.000 + LH-007: 100.000 | 400.000 |
| Hoàn mới cho BH-07 | LH-007 | 300.000 |
| Tổng hoàn mới | 400.000 + 300.000 | 700.000 |
| Tiền thu ròng còn lại của tập này | 1.700.000 − 700.000 | 1.000.000 |
| Chi tiết số còn lại | LH-102: 600.000 + LH-003: 150.000 + LH-004: 250.000 | 1.000.000 |

Trong 600.000 gắn với LH-102, 200.000 vẫn thuộc phần người bệnh trả và 400.000 thuộc TC-02 trả. Chuyển phân bổ 600.000 không làm tăng hay giảm tiền thu ròng. Khoản 500.000 dự kiến của BH-06 không xuất hiện trong dòng tiền đã thu hoặc đã hoàn. Tổng 1.000.000 trên là số tiền thu ròng thuộc tập tình huống, **không phải doanh thu đã được ghi nhận hay số dư ngân hàng của cơ sở**.

### 9.5. Quyết định thiết kế và tiêu chí nghiệm thu của sản phẩm mẫu

Bộ đầu ra hoàn chỉnh của ca gồm quyết định QD-MO-01/v1 và danh sách DS-MO-01/v1, bảng tám kết quả tại mục 9.3, liên kết LH-002 → LH-102, ba yêu cầu hoàn tách bên trả và bảng đối chiếu tại mục 9.4. Bảng 9.3 là mốc vận hành; bảng 9.4 là mốc sau khi có thêm bằng chứng hoàn mô phỏng. Không lấy số dư ở mốc sau để khẳng định tiền đã hoàn tại mốc trước.

| Điểm thiết kế | Lựa chọn trong ca | Vì sao cần lựa chọn này? |
|---|---|---|
| Phạm vi và phiên bản | Giữ nguyên tám dòng đã duyệt; ghi LH-004 là xung đột, giữ v3 ở P-05 | Người duyệt phê chuẩn v2, không phê chuẩn việc hủy một cam kết mới ở phòng khác; kết quả vẫn đối soát đủ tám dòng |
| Ngoại lệ đã tiếp nhận | LH-003 và LK-003 giữ nguyên, bàn giao cho tiếp nhận | Tránh để đợt vận hành lịch phá vỡ quy trình phục vụ đang tồn tại; có người chịu trách nhiệm thay vì bỏ dòng khỏi báo cáo |
| Tài chính theo bên trả | LH-007 có hai yêu cầu hoàn; LH-002 có hai dòng chuyển phân bổ | Tránh hoàn nhầm phần của BH-07 cho người bệnh hoặc ghi khoản TC-02 chuyển sang LH-102 như một lần thu mới |
| Kết quả một phần và thử lại | LH-008 có hai lần thử nhưng một kết quả; mỗi tác động liên quan có tham chiếu ổn định | Báo cáo đếm lịch và nghĩa vụ thực, không đếm lần nhấn xử lý; có thể khôi phục phần còn thiếu mà không nhân đôi phần đã xong |

Các tiêu chí Given–When–Then (Cho trước–Khi–Thì) cụ thể để nghiệm thu bộ đầu ra:

| Mã | Cho trước | Khi | Thì phải quan sát được |
|---|---|---|---|
| AC-01 | DS-MO-01/v1 đã duyệt, LH-001/v3 chưa tiếp nhận và chưa thay đổi | Đánh giá dòng theo QD-MO-01/v1 trong mô hình | Đúng một chuyển hủy mới, một yêu cầu hoàn 300.000 cho bên người bệnh đã trả; yêu cầu hoàn chưa được ghi là đã chi |
| AC-02 | LH-003 đã tiếp nhận với LK-003 dù có thể màn hình lịch chưa đồng bộ | Đánh giá điều kiện hủy | Không hủy lịch/lượt, không tạo hoàn tự động; có ngoại lệ, người nhận và trạng thái bàn giao |
| AC-03 | Đề xuất LH-004/v2 ở P-02 nhưng hiện hành là v3 ở P-05 | So sánh trước lúc ghi nhận | Giữ nguyên v3, ghi xung đột và không phát sinh tác động lên khoản 250.000 |
| AC-04 | LH-002 đã có LH-102 và hai dòng chuyển 200.000/400.000 thành công mô phỏng | Tra cứu lại cùng quyết định xử lý | Trả về cùng liên kết/chứng từ; không sinh LH-103, không thu thêm 600.000 và không tạo yêu cầu hoàn |
| AC-05 | LH-008 lần đầu lỗi trước mọi thay đổi, tra cứu xác nhận chưa có kết quả | Thử lại đúng dòng với cùng tham chiếu quyết định | Một chuyển hủy thành công, hai bản ghi lần thử; tổng đợt vẫn là năm chuyển hủy mới |
| AC-06 | Ba yêu cầu hoàn mới đã có chứng từ mô phỏng thành công | Đối soát sau hoàn và mở lại cùng báo cáo | Hoàn mới 700.000, tiền thu ròng còn 1.000.000; không tạo thêm yêu cầu hoàn cho LH-005 hoặc lấy 500.000 dự kiến BH-06 để chi |

Nếu lần thử LH-008 mất phản hồi thay vì được chứng minh lỗi trước ghi, không áp dụng ngay AC-05: giữ dòng “chưa xác định”, tra cứu kết quả có thẩm quyền bằng tham chiếu thao tác trước. Chưa thấy phản hồi không phải bằng chứng chưa có thay đổi. Nếu chứng từ hoàn còn thiếu, AC-06 chưa đạt ở mốc tài chính, nhưng không hủy ngược các lịch đã xử lý đúng để làm báo cáo đồng nhất.

## 10. Khả năng thử lại và bằng chứng kiểm soát

Một đợt có thể bị gián đoạn khi điều phối mất phiên làm việc hoặc một phản hồi không quay về. BA cần mô tả nguyên tắc **cùng một quyết định xử lý không được tạo tác động nghiệp vụ hai lần**.

Mỗi dòng nên có tham chiếu ổn định tới mã đợt, mã lịch và phiên bản phương án được duyệt; từng lần thử được ghi riêng. Nếu đã có kết quả hủy thành công, mở lại báo cáo chỉ hiển thị kết quả đó, không tạo hủy/hoàn/bản xem trước thông báo mới. Nếu chưa rõ kết quả, tra cứu trước; nếu đã đổi phiên bản, chuyển rà soát chứ không thử ép qua.

Tính không tạo trùng cần áp dụng riêng cho lịch thay thế, yêu cầu hoàn và nhiệm vụ liên hệ. Chỉ tránh trùng ở trạng thái lịch chưa đủ: một lịch có thể chỉ hủy một lần nhưng phát sinh hai khoản hoàn nếu nhiệm vụ tài chính được tạo lại không kiểm soát.

Một cách biểu diễn tham chiếu nghiệp vụ giả lập là `QD-MO-01/v1 | LH-007 | phương-án-v1 | hoàn | khoản-thu-gốc | bên-trả`. Hai khoản trả của LH-007 có hai tham chiếu tác động khác nhau; số lần thử không nằm trong tham chiếu này. Mã đợt khác cũng không cho phép hủy lại lịch đã hủy hoặc hoàn lại phần đã hoàn: phải đối chiếu trạng thái hiện hành, chứng từ gốc và số dư còn phân bổ được trên toàn bộ các đợt liên quan.

Nếu hủy đã được ghi nhận nhưng một nhiệm vụ sau hủy chưa được tạo do gián đoạn, việc khôi phục chỉ được hoàn thành **tác động còn thiếu đã được phê duyệt** sau khi kiểm tra chưa tồn tại bằng chứng tương ứng. Không hủy lại lịch, không dùng số lần thử mới để tạo một nghĩa vụ tài chính mới. Nếu tác động đang ở trạng thái chưa xác định thì tiếp tục tra cứu/đối soát, chưa được tái tạo. Đó là sự khác nhau giữa khôi phục phần còn thiếu và nhân bản phần đã thành công.

Thông tin kiểm soát tối thiểu gồm:

| Nhóm | Dữ liệu cần truy được |
|---|---|
| Quyết định | Mã/phiên bản đợt, phạm vi, lý do, người lập, người duyệt, thời điểm |
| Dữ liệu đầu vào | Mã danh sách chụp, mã lịch, phiên bản đã duyệt, trạng thái và liên kết quan trọng |
| Kết quả dòng | Dữ liệu hiện hành đã kiểm tra, trước/sau, mã kết quả, lý do bỏ qua hoặc lỗi |
| Tác động liên quan | Mã lịch thay thế, từng khoản phân bổ/hoàn theo bên trả, nhiệm vụ liên hệ và bàn giao |
| Thử lại | Tham chiếu thao tác gốc, từng lần thử, kết quả tra cứu, thời điểm và người chịu trách nhiệm |

Audit không thay cho dữ liệu nghiệp vụ. Báo cáo cần nối được các đối tượng, còn nhật ký cho biết ai đã truy cập hoặc tác động vào chúng và với kết quả nào. HL7 FHIR R4 mô tả AuditEvent phục vụ lưu vết và yêu cầu quan tâm quyền truy cập cũng như tính toàn vẹn của bản ghi. Xem [AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Mô hình này không mặc nhiên yêu cầu đưa toàn bộ thông tin người bệnh hay dữ liệu tài chính nhạy cảm vào một nhật ký dùng chung.

## 11. Đặc tả đầu ra và tiêu chí chấp nhận nghiệp vụ

Một báo cáo xử lý có ích không chỉ có số “thành công/thất bại”. Nó cần thể hiện phạm vi và phiên bản được duyệt; kết quả riêng của mọi dòng; tổng theo kết quả; lịch thay thế; tài chính theo bên trả; nhiệm vụ còn mở, người phụ trách và hạn xử lý theo quy ước giả lập. Dữ liệu xuất theo từng vai trò phải được giới hạn tương ứng.

Các tình huống nghiệm thu nên được viết bằng đầu vào và kết quả quan sát được:

| Tình huống | Kỳ vọng trong mô hình |
|---|---|
| Đúng phạm vi, đúng phiên bản, chưa tiếp nhận | Có một kết quả hủy do cơ sở, lưu trước/sau; không xóa hồ sơ |
| Đã tiếp nhận dù màn hình lịch chưa đồng bộ | Không hủy lịch/lượt hàng loạt; có ngoại lệ và người nhận bàn giao |
| Lịch chuyển sang phòng khác sau lúc chụp | Phát hiện phiên bản đổi; không ghi đè lịch mới bằng quyết định cũ |
| Lịch đã hủy và đã hoàn từ trước | Ghi bỏ qua; số yêu cầu hoàn mới bằng 0 |
| Khoản bảo hiểm mới dự kiến, chưa thu | Không tạo hoàn tiền bằng giá trị dự kiến |
| Hai bên đã trả trước | Hai phần tài chính truy về đúng bên; không chuyển toàn bộ sang một người nhận |
| Hai nhân viên cùng chọn một chỗ đổi lịch | Chỉ xác nhận theo năng lực còn hiệu lực; trường hợp không giữ được chỗ vẫn chờ bố trí lại |
| Lỗi hoặc mất phản hồi giữa đợt | Mỗi dòng có kết quả hoặc trạng thái chưa xác định rõ; thử lại không nhân đôi tác động |
| Phát sinh lịch ngoài danh sách sau lúc duyệt | Không tự thêm vào đợt; kiểm tra vì sao lọt đặt mới và duyệt danh sách phát sinh |
| Người dùng không còn quyền xử lý | Dòng/đợt bị chặn phù hợp; không dùng tài khoản khác để bỏ qua kiểm soát |
| Hủy lịch có liên kết kết quả đã phát hành | Không xóa/sửa kết quả; chuyển xác minh quan hệ và giữ vết phiên bản hiện có |
| Mô phỏng bản xem trước thông báo | Chỉ có bản nháp với người nhận giả; không có lệnh gửi thật hay khẳng định đã liên hệ thành công |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “Tất cả lịch trong buổi đều bị hủy” | Chỉ nhìn ngày hoặc tổng số, bỏ qua phạm vi và dữ liệu hiện hành; có thể hủy LH-003 đã tiếp nhận hoặc LH-004 đã chuyển phòng | Tách tập tìm thấy, tập được duyệt, tập đủ điều kiện hiện hành và tập thực sự chuyển trạng thái. Với ca mẫu: tám dòng nhưng chỉ năm chuyển hủy mới |
| “Đã hủy nên tự đánh dấu hoàn đủ” | Đồng nhất sự kiện vận hành với quyết định tài chính; có thể chi cả phần BH-06 chưa thu hoặc trả nhầm phần BH-07 cho người bệnh | Giữ trạng thái tiền độc lập, xác minh khoản thu và bên trả; yêu cầu hoàn chỉ thành “đã hoàn” khi có chứng từ mô phỏng tương ứng |
| “Chạy lại toàn bộ cho chắc” | Coi mất phản hồi là thất bại; nhân đôi lịch thay thế, yêu cầu hoàn hoặc nhiệm vụ liên hệ | Tra cứu từng dòng và từng tác động bằng tham chiếu ổn định. LH-008 được thử hai lần nhưng chỉ có một chuyển hủy; tác động thành công không được tạo lại |
| “Phòng cũ trống thì mở nhận lịch lại” | Suy khả năng phục vụ từ số lịch đang giữ; lịch mới lọt vào đúng khoảng phòng ngừng phục vụ | Giữ quyết định ngừng phục vụ độc lập với số đặt chỗ. Chỗ giải phóng vẫn không nhận lịch mới trong phạm vi quyết định |
| “Không liên hệ được thì vẫn đánh dấu đã thông báo” | Gộp bản nháp, yêu cầu gửi, giao tới và người nhận xác nhận; làm mất nhiệm vụ liên hệ còn mở | Trong bài chỉ ghi bản xem trước giả lập. Đặc tả phải ghi đúng bằng chứng cho từng mốc và có người nhận bàn giao ca chưa liên hệ được |
| “Có mã lượt nghĩa là không thể hủy bất kỳ lịch nào” | Nhầm lượt dự kiến với sự kiện đã tiếp nhận; loại sai lịch hoặc bỏ sót ngoại lệ nếu tin màn hình chưa đồng bộ | Xác minh sự kiện tiếp nhận và ánh xạ tại cơ sở. Có mã lượt dự kiến chưa đủ để kết luận; khi bằng chứng mâu thuẫn thì giữ ngoại lệ để rà soát |
| “Hủy phòng thì hủy luôn hồ sơ, chỉ định và kết quả liên quan” | Mở rộng quyền tác động sang đối tượng có vòng đời khác; mất nguồn gốc và dấu vết kết quả | Chỉ tham chiếu các đối tượng đó; không xóa/gộp hồ sơ hay sửa kết quả. Nhu cầu độc lập phải đi luồng riêng có phê duyệt và lưu phiên bản |

## Bài thực hành

Chỉ dùng bảng hoặc sơ đồ trên dữ liệu giả, không kết nối hệ thống thật. Bốn bài là **bốn bộ dữ kiện độc lập**, không cộng số lịch hoặc số tiền giữa các bài và không cộng vào ca tám lịch. Mọi số tiền dùng đơn vị đồng.

### Bài 1. Xác định biên phạm vi

Quyết định giả lập ngừng toàn bộ dịch vụ tại CS-A, phòng R-1, ngày 20/06/2030, khoảng [08:00, 12:00), UTC+07:00. Tất cả lịch đều còn hiệu lực, chưa tiếp nhận; dùng quy tắc giao khoảng của bài.

| Lịch | Cơ sở / phòng | Thời gian cùng ngày |
|---|---|---|
| P1 | CS-A / R-1 | 07:30–08:00 |
| P2 | CS-A / R-1 | 07:45–08:15 |
| P3 | CS-A / R-1 | 11:45–12:00 |
| P4 | CS-A / R-1 | 12:00–12:30 |
| P5 | CS-B / R-1 | 09:00–09:30 |

**Đầu ra:** Bảng năm kết luận thuộc/ngoài phạm vi kèm lý do, tổng số dòng đề xuất chụp để duyệt và quy tắc giữ phòng không nhận lịch mới sau khi giải phóng đặt chỗ. Chưa giả định các dòng tìm được đã được phép hủy.

### Bài 2. Xử lý phiên bản và ngoại lệ tiếp nhận

Một danh sách ba lịch tại CS-C/R-2 đã được duyệt, đều giao với khoảng ngừng phục vụ. Người xử lý còn đủ quyền, chưa có tiền thu. Ngay trước xử lý, dữ liệu như sau:

| Lịch | Bản đã duyệt | Dữ liệu hiện hành |
|---|---|---|
| Q1 | v4, chưa tiếp nhận | Vẫn v4 tại R-2; có mã lượt trạng thái dự kiến, được xác minh chưa có tiếp nhận |
| Q2 | v2, chưa tiếp nhận | v3 tại R-2; đã phát sinh sự kiện tiếp nhận và gắn lượt đang phục vụ |
| Q3 | v1 tại R-2 | v2 chuyển hợp lệ sang R-9; R-9 ngoài phạm vi ngừng phục vụ |

**Đầu ra:** Bảng kết quả ba dòng nêu dữ liệu phải kiểm, có/không được hủy hàng loạt và nơi bàn giao. Viết thêm một điều kiện chặn nếu người xử lý bị thu hồi quyền trước lúc ghi nhận. Không sửa ngược trạng thái để làm dòng đủ điều kiện.

### Bài 3. Đối chiếu tiền và chống tạo trùng tác động

Lịch M đã hủy hợp lệ, có người bệnh trả trước 180.000 và tổ chức T-M trả 420.000. Chưa sử dụng dịch vụ; đã có chứng từ giả lập hoàn 30.000 cho người bệnh và chuyển 120.000 của T-M sang lịch thay thế đã xác nhận. Bên bảo hiểm mới dự kiến chịu thêm 200.000, chưa nộp tiền. Chính sách giả lập cho phép hoàn phần trả trước còn lại chưa sử dụng cho đúng bên đã trả; hai khoản hoàn còn lại đã được duyệt nhưng chưa có chứng từ chi.

**Đầu ra:** Tính phần còn hoàn cho từng bên, tiền thu ròng của tập sau khi các hoàn mới được xác nhận thành công, và giải thích vai trò của 200.000 dự kiến. Đề xuất tham chiếu riêng cho hai yêu cầu hoàn. Nếu lần xử lý bị mất phản hồi, nêu bằng chứng cần tra cứu và cách ghi kết quả khi đã tìm thấy yêu cầu cũ; không lập yêu cầu mới chỉ vì chưa thấy chứng từ chi.

### Bài 4. Tổng hợp một đợt bốn lịch

Một đợt mới có bốn lịch thuộc danh sách đã duyệt. Lịch A chưa tiếp nhận, người bệnh đã trả 240.000 và chọn nhận hoàn. Lịch B chưa tiếp nhận, người bệnh đã trả 100.000, tổ chức T đã trả 200.000, đã có xác nhận giả lập để chuyển sang một lịch mới còn chỗ. Lịch C đã được tiếp nhận sau lúc duyệt, đã thu 160.000. Lịch D đã đổi sang phòng khác ngoài phạm vi ngừng phục vụ sau lúc duyệt, phiên bản đã đổi, đã thu 300.000. Chưa có khoản nào được sử dụng, hoàn hay chuyển trước đó. Chính sách giả lập giống ca xuyên suốt; A và B vẫn đúng phiên bản và mọi điều kiện còn lại đều đạt. Không có lịch trùng của B tại chỗ mới.

**Đầu ra:**

1. Lập bảng kết quả từng dòng, chỉ rõ dữ liệu nào phải kiểm tra lại và trường hợp nào không được hủy.
2. Vẽ liên kết lịch cũ–lịch thay thế cho B, tách hai bên trả và phân biệt chuyển phân bổ với thu mới.
3. Tính tiền hoàn mới dự kiến và tiền thu ròng còn gắn với tập tình huống nếu khoản hoàn được chứng từ giả lập xác nhận thành công.
4. Bổ sung trường hợp A mất phản hồi sau lúc xử lý: mô tả cách xác định kết quả trước khi thử lại, không dùng thao tác thật.
5. Viết hai tiêu chí nghiệm thu giúp phát hiện lỗi hoàn toàn bộ phần tổ chức T trả cho người bệnh và lỗi hủy lượt của C.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** P1 ngoài phạm vi vì kết thúc đúng 08:00; P2 thuộc phạm vi vì có đoạn 08:00–08:15 giao nhau; P3 thuộc phạm vi vì bắt đầu trước 12:00 và kết thúc sau 08:00; P4 ngoài phạm vi vì bắt đầu đúng mốc kết thúc 12:00; P5 ngoài phạm vi vì khác cơ sở dù tên phòng trùng. Có **hai dòng đề xuất chụp** là P2, P3, chưa phải hai hủy thành công. Giữ quyết định không nhận lịch mới tại CS-A/R-1 trong khoảng [08:00, 12:00) độc lập với số đặt chỗ, vì giải phóng lịch cũ không làm nguồn lực hoạt động trở lại.

**Bài 2.**

| Lịch | Kết quả hợp lý trong mô hình | Kiểm tra / bàn giao |
|---|---|---|
| Q1 | Đủ điều kiện hủy lịch hàng loạt | Kiểm lại v4, phạm vi, quyền và bằng chứng chưa tiếp nhận ngay lúc quyết định; có mã lượt dự kiến không đồng nghĩa đã tiếp nhận. Không mặc nhiên hủy lượt đó bằng cùng thao tác |
| Q2 | Không hủy; ngoại lệ đã tiếp nhận, đồng thời có thay đổi phiên bản | Giữ nguyên lịch/lượt, ghi đủ hai bằng chứng và bàn giao tiếp nhận; không duyệt lại chỉ để ép một lượt đang phục vụ vào đợt hủy |
| Q3 | Không hủy; xung đột phiên bản và đã ngoài phạm vi | Giữ v2 ở R-9, trả điều phối rà soát; quyết định cũ không bao phủ cam kết mới |

Nếu quyền bị thu hồi trước ghi nhận, chặn tác động mới dù danh sách đã duyệt; ghi kết quả bị chặn và chuyển người có thẩm quyền. Duyệt danh sách không cấp quyền vô thời hạn cho tài khoản.

**Bài 3.** Phần người bệnh còn hoàn = 180.000 − 30.000 = **150.000**. Phần T-M còn hoàn = 420.000 − 120.000 = **300.000**. Tổng yêu cầu hoàn mới = **450.000**, chưa phải đã chi. Sau khi có đủ chứng từ hoàn mô phỏng thành công: tiền thu ròng = 600.000 − 30.000 − 450.000 = **120.000**, đúng bằng phần T-M đã chuyển phân bổ sang lịch thay thế; không coi đây là doanh thu. Khoản bảo hiểm 200.000 chỉ dự kiến, không cộng vào thu hoặc hoàn.

Hai tham chiếu minh họa: `M | phương-án-v1 | hoàn | khoản-thu-NB | NB` và `M | phương-án-v1 | hoàn | khoản-thu-T-M | T-M`. Mỗi lần thử giữ nguyên tham chiếu tác động tương ứng. Khi mất phản hồi, tra cứu cả yêu cầu hoàn, trạng thái thực hiện, chứng từ gốc và số dư; đã có yêu cầu thì liên kết lại yêu cầu đó và theo dõi trạng thái chi, không lập yêu cầu thứ hai. Nếu chưa biết có tác động hay không thì giữ trạng thái chưa xác định và đối soát tiếp, vì không thấy chứng từ chi chưa chứng minh chưa có yêu cầu/chi đang xử lý.

**Bài 4.**

| Dòng | Kết quả | Tác động tài chính / theo dõi |
|---|---|---|
| A | Hủy hợp lệ nếu kiểm tra hiện hành vẫn đạt | Yêu cầu hoàn 240.000 cho người bệnh, theo dõi riêng tới chứng từ mô phỏng |
| B | Hủy lịch cũ; xác nhận một lịch thay thế B-MOI | Chuyển 100.000 phần người bệnh và 200.000 phần T; không thu mới, không hoàn cùng khoản |
| C | Không hủy hàng loạt vì đã tiếp nhận | Giữ lượt, giữ 160.000 chờ luồng xử lý riêng của tiếp nhận và tài chính khi cần; không tự hoàn |
| D | Không hủy vì đổi phiên bản và ngoài phạm vi hiện hành | Giữ lịch mới và phân bổ 300.000; điều phối rà soát thay đổi |

Liên kết mô hình là `B (hủy do cơ sở) → B-MOI (xác nhận giả lập)`, kèm hai dòng chuyển từ khoản thu gốc. Chỉ hai chuyển hủy mới; các trạng thái lượt, bố trí lại, tài chính và liên hệ được báo riêng. Tổng đã thu = 240.000 + 300.000 + 160.000 + 300.000 = **1.000.000**. Hoàn mới dự kiến **240.000**; sau chứng từ hoàn thành công, tiền thu ròng còn **760.000** = 300.000 tại B-MOI + 160.000 tại C + 300.000 tại D. Chuyển phân bổ của B không làm thay đổi dòng tiền ròng.

Nếu A mất phản hồi, tra cứu cùng tham chiếu dòng và yêu cầu hoàn trước khi thử lại. Đã có hủy thì dùng kết quả cũ; đã có yêu cầu hoàn thì theo dõi yêu cầu đó. Chỉ khôi phục phần còn thiếu khi có bằng chứng và đủ phê duyệt, không nhân đôi tác động. Nếu chưa xác định được kết quả thì ghi chưa xác định, không suy rằng thất bại.

Hai tiêu chí nghiệm thu: (1) **Cho trước** hai khoản của B và phương án chuyển đã duyệt, **khi** xác nhận B-MOI rồi đọc lại kết quả, **thì** giữ 100.000 thuộc người bệnh, 200.000 thuộc T, thu mới = 0, hoàn = 0; như vậy lỗi trả phần T cho người bệnh bị phát hiện. (2) **Cho trước** C đã có sự kiện tiếp nhận sau lúc duyệt, **khi** xử lý đợt, **thì** lịch/lượt C không bị hủy, có ngoại lệ và người nhận bàn giao; như vậy lỗi tin danh sách chụp cũ để hủy lượt bị phát hiện.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một tiêu chí lọc được duyệt không thể thay thế danh sách chụp đã duyệt?
2. Có mã Encounter dự kiến nhưng chưa có bằng chứng tiếp nhận thì có tự động coi lịch là “đã tiếp nhận” không? Vì sao?
3. Tại sao mở lại chỗ trống sau hủy lịch có thể khiến đợt ngừng phục vụ mất tác dụng?
4. Một khoản bảo hiểm mới dự kiến chịu khác khoản đã trả trước ở điểm nào khi xét hoàn?
5. Vì sao phải báo riêng “đã xử lý danh sách” và “đã hoàn tất mọi nghĩa vụ”?
6. Nếu việc hủy thành công nhưng nhiệm vụ liên hệ chưa được ghi do gián đoạn, có nên hủy lại lịch để tạo nhiệm vụ không?
7. Có phải lưu vết kiểm soát đồng nghĩa cho bộ phận liên hệ xem mọi dữ liệu kết quả và tài chính của người bệnh không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. **Không thể thay thế.** Tiêu chí có thể trả về tập mới nếu dữ liệu đổi. Danh sách chụp lưu chính xác mã và phiên bản người duyệt đã xem, còn dữ liệu hiện hành giúp chặn việc ghi đè sau đó; cần cả hai lớp bằng chứng.
2. **Không.** Lượt dự kiến có thể tồn tại trước phục vụ thực tế. Phải đối chiếu sự kiện tiếp nhận và quy ước tại cơ sở; nếu dữ liệu mâu thuẫn thì giữ ngoại lệ để xác minh, không đoán từ sự hiện diện của mã.
3. **Vì đặt chỗ và khả năng phục vụ là hai lớp khác nhau.** Nếu chỉ giải phóng chỗ mà bỏ chặn nguồn lực, người khác có thể đặt lại ngay đúng khoảng phòng đang ngừng phục vụ.
4. **Chỉ khoản thực thu được xác minh mới tạo cơ sở xét hoàn tiền đã nộp.** Giá trị dự kiến có thể cần cập nhật nghĩa vụ nhưng chưa tạo dòng tiền để hoàn. Khoản đã trả trước vẫn cần xác minh bên trả, phần đã dùng, đã hoàn và đã chuyển.
5. **Vì mỗi dòng đã có kết quả không có nghĩa mọi việc tiếp theo đã xong.** Một dòng có thể đang chờ tiếp nhận xử lý ngoại lệ, chờ chỗ mới, chờ liên hệ hoặc chờ chứng từ hoàn; phải có chủ sở hữu và trạng thái riêng.
6. **Không hủy lại.** Tra cứu bằng tham chiếu tác động; nếu chứng minh nhiệm vụ còn thiếu và đã được phê duyệt thì chỉ hoàn thành phần thiếu với cùng tham chiếu. Nếu nhiệm vụ tồn tại thì dùng lại, nếu chưa rõ thì đối soát tiếp để không nhân đôi.
7. **Không.** Quyền theo vai trò và mục đích vẫn áp dụng cho danh sách, báo cáo và nhật ký. Bộ phận liên hệ chỉ cần thông tin tối thiểu của lịch/nhiệm vụ được giao; kiểm soát có vết không phải lý do mở toàn bộ dữ liệu nhạy cảm.

</details>

## Checklist trước khi xuất bản

- [ ] Phạm vi ghi đủ cơ sở, phòng, dịch vụ, khoảng thời gian và múi giờ; kiểm đúng lịch giao khoảng và hai mốc biên.
- [ ] Luồng nhận lịch mới bị chặn độc lập với các đặt chỗ được giải phóng; lịch phát sinh ngoài danh sách không tự được thêm vào đợt cũ.
- [ ] Quyết định và danh sách chụp có mã, phiên bản, người lập/duyệt; từng dòng truy lại được bản đã duyệt.
- [ ] Mỗi dòng kiểm lại quyền, phạm vi, phiên bản và bằng chứng tiếp nhận ngay trước khi ghi nhận; không chỉ tin dữ liệu lúc mở màn hình.
- [ ] Ngoại lệ đã tiếp nhận, đổi phòng/phiên bản, đã hủy và lỗi chưa xác định đều có kết quả rõ, không bị đếm là hủy mới.
- [ ] Hồ sơ, lượt, chỉ định và kết quả không bị xóa/hủy/sửa dây chuyền; nhu cầu độc lập được bàn giao đúng đơn vị, giữ nguồn gốc và phiên bản.
- [ ] Lịch thay thế có liên kết lịch gốc, xác nhận năng lực hiện hành và kiểm tra không trùng lịch người bệnh; chưa có chỗ không ghi đổi lịch thành công.
- [ ] Hoàn/chuyển dựa trên khoản thu có bằng chứng, trừ phần đã dùng/hoàn/chuyển và giữ đúng bên trả; khoản dự kiến chưa thu không được hoàn.
- [ ] Phê duyệt đợt không thay phê duyệt hoàn; chỉ có chứng từ mô phỏng xác nhận mới cho phép ghi “đã hoàn”, không vừa hoàn vừa chuyển cùng phần tiền.
- [ ] Thử lại tra cứu kết quả trước; tham chiếu từng tác động ổn định, không chứa số lần thử và kiểm được các khoản đã xử lý ở đợt khác.
- [ ] Báo cáo ca mẫu khớp tám dòng, năm hủy mới, một lịch thay thế và ba yêu cầu hoàn; mốc sau hoàn khớp 700.000 hoàn mới và 1.000.000 thu ròng còn lại.
- [ ] Danh sách/bản xem trước chỉ lộ dữ liệu tối thiểu theo vai trò; tồn đọng có người nhận, không khẳng định đã gửi/đã đặt/đã hoàn trên hệ thống thật.

## Ghi nhớ

Khi trình bày kết quả, luôn tách: trạng thái lịch, trạng thái lượt, trạng thái bố trí lại, trạng thái tài chính và trạng thái liên hệ. Đây là cách giữ bài toán hủy hàng loạt có thể giải thích, kiểm chứng và bàn giao, thay vì chỉ có một tổng số đẹp trên màn hình.

## Tài liệu tham khảo

Các trang chính thức dưới đây thuộc **HL7 FHIR R4, phiên bản 4.0.1**. Chúng được dùng để tra cứu ranh giới dữ liệu và lưu vết; không quy định thay cơ sở chính sách hoàn tiền, phân quyền tổ chức hay quy trình hủy hàng loạt minh họa trong bài.

1. [HL7 FHIR R4 – Appointment: Scope and Usage, Boundaries and Relationships](https://hl7.org/fhir/R4/appointment.html). Tra cứu đối tượng đặt lịch, quan hệ với lượt phục vụ và lý do chỗ hiển thị trống chưa bảo đảm xác nhận được lịch.
2. [HL7 FHIR R4 – Encounter: Scope and Usage, Status Management](https://hl7.org/fhir/R4/encounter.html). Tra cứu vòng đời lượt, khả năng tồn tại lượt dự kiến trước phục vụ thực tế và sự cần thiết của quy ước tiếp nhận tại cơ sở.
3. [HL7 FHIR R4 – Slot: Scope and Usage](https://hl7.org/fhir/R4/slot.html). Tra cứu khoảng giờ, khả năng bận ngay cả khi không có lịch hẹn và việc phân biệt năng lực nguồn lực với các đặt chỗ.
4. [HL7 FHIR R4 – AuditEvent: Background and Context](https://hl7.org/fhir/R4/auditevent.html). Tra cứu lưu vết sự kiện, kết quả tác động, quyền truy cập nhật ký và bảo vệ tính toàn vẹn bản ghi kiểm soát.
