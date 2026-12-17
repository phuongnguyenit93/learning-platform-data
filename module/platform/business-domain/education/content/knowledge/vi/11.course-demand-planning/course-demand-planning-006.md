# Cân đối nguồn giảng viên và phòng chuyên dụng

> **Trọng tâm bài học:** Kiểm chứng một phương án mở lớp bằng tổ hợp giảng viên đủ điều kiện, phòng đúng cấu hình và lịch khả dụng cho nhu cầu đã xác minh. **Nguyên tắc cốt lõi:** Chỉ tính năng lực có thể thực hiện đồng thời và có xác nhận trong toàn bộ giai đoạn; tổng ghế hoặc tổng tiết đủ không thay thế được bằng chứng phân bổ.

## Mục tiêu học tập

- Phân biệt nhu cầu học phần, lớp học phần, lần đăng ký và lần thi khi tính năng lực phục vụ.
- Tính số lớp sơ bộ, sức chứa sử dụng và khối lượng đứng lớp từ yêu cầu tổ chức của học phần.
- Kiểm chứng ma trận lớp – giảng viên – phòng – khung – tuần, bao gồm chuyên môn, thiết bị và thời gian chiếm dụng.
- So sánh phương án đã xác nhận với phương án có điều kiện, chỉ ra số người chưa được phục vụ và phần việc bổ sung.
- Lập hồ sơ quyết định theo chương trình của từng khóa và phiên bản chính sách của cơ sở, đồng thời bảo toàn giới hạn khi đăng ký hoặc thay đổi nguồn lực.

## 1. Bài toán cần giải

Một kế hoạch mở lớp chưa khả thi chỉ vì tổng số chỗ dự kiến lớn hơn số người muốn học. Cơ sở đào tạo còn phải có đúng giảng viên đủ điều kiện, đúng phòng chuyên dụng có thể sử dụng, ở những khoảng thời gian mà người học thực sự tham dự được. Các nguồn lực này phải gặp nhau trong cùng một phương án tổ chức đào tạo.

Ví dụ, khoa dự kiến mở bốn lớp thực hành, mỗi lớp 24 người. Phòng có đủ 96 lượt chỗ trong tuần nhưng chỉ một giảng viên được phân công dạy học phần, và người này chỉ còn khả năng nhận hai lớp. Hoặc khoa có hai giảng viên nhưng phòng bị bảo trì ở một trong bốn khung giờ cần dùng. Cả hai phương án đều chưa đáp ứng được nhu cầu, dù một bảng tổng hợp riêng lẻ có thể vẫn báo “đủ”.

Trong chương **Nhu cầu mở lớp**, việc cân đối nguồn lực trả lời bốn câu hỏi:

1. Cần tổ chức bao nhiêu lớp học phần hoặc nhóm thực hành để đáp ứng nhu cầu có căn cứ?
2. Những giảng viên và phòng nào thực sự thay thế được cho nhau?
3. Phương án nào có thể thực hiện đồng thời, không đếm trùng giờ, chỗ hoặc người học?
4. Nếu thiếu nguồn lực, phải đổi phương án, bổ sung nguồn lực hay để lại bao nhiêu nhu cầu chưa phục vụ?

Đầu ra là **phương án mở lớp có căn cứ về năng lực phục vụ**, kèm phần thiếu, điều kiện phê duyệt và phương án dự phòng. Đây chưa phải quyết định cho mọi sinh viên đăng ký thành công, cũng không thay thế bước xếp lịch chi tiết.

> Toàn bộ tên cơ sở, mã học phần, chương trình và quy định định lượng trong bài là dữ liệu học tập giả định. Khi triển khai thực tế, phải dùng quy định đang có hiệu lực của đúng cơ sở đào tạo, chương trình áp dụng cho từng khóa và chính sách tương ứng với kỳ đang lập kế hoạch.

## 2. Phân biệt các đối tượng trước khi tính nguồn lực

| Đối tượng | Ý nghĩa nghiệp vụ | Liên quan đến cân đối nguồn lực |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, có mã, số tín chỉ, điều kiện học và yêu cầu tổ chức | Xác định cần năng lực giảng dạy và loại phòng nào |
| Chương trình áp dụng cho khóa | Phiên bản chương trình gắn với nhóm người học và lộ trình đào tạo | Xác định ai cần học, học phần thay thế và điều kiện tiên quyết nào được áp dụng |
| Kỳ học | Khoảng tổ chức đào tạo có lịch học vụ, các tuần giảng dạy và mốc đăng ký | Xác định nguồn lực còn khả dụng ở những tuần nào |
| Lớp học phần | Một đợt tổ chức giảng dạy cụ thể của học phần trong kỳ | Có quy mô, lịch, người phụ trách và giới hạn đăng ký |
| Nhóm thực hành | Nhóm nhỏ phục vụ một thành phần của lớp học phần, nếu mô hình đào tạo có tách nhóm | Có thể cần phòng và giảng viên riêng, không được dùng sĩ số lớp lý thuyết làm sức chứa nhóm |
| Lần đăng ký học | Một lần người học đăng ký vào đợt học cụ thể, có trạng thái và lịch sử riêng | Là căn cứ chốt nhu cầu sử dụng chỗ trong lớp; không đồng nhất với một dòng dự báo nhu cầu |
| Lần thi | Một lần dự thi hoặc đánh giá theo quy định | Không tự tạo ra nhu cầu học lại trọn học phần hoặc chiếm một chỗ học thực hành |
| Cam kết nguồn lực | Phần giảng viên, phòng hoặc thiết bị đã được đơn vị có thẩm quyền xác nhận dành cho phương án | Biến một khả năng dự kiến thành nguồn lực có thể dựa vào để phê duyệt |

Một lớp học phần có thể gồm một lớp lý thuyết chung và nhiều nhóm thực hành. Khi đó, một sinh viên cần chỗ ở cả hai thành phần theo cấu trúc tổ chức đã công bố. Có 100 chỗ lý thuyết nhưng chỉ 80 chỗ thực hành không có nghĩa là có thể nhận 100 người cho một học phần bắt buộc thực hành.

Ngược lại, hai nhóm thực hành không nhất thiết là hai lớp học phần độc lập. Cơ sở đào tạo cần quy định rõ mô hình này để không nhân đôi số lượt đăng ký, số tín chỉ và doanh thu dự kiến.

**Đơn vị đo cũng phải được tách biệt:**

- Tín chỉ: mô tả khối lượng học tập theo chương trình.
- Tiết giảng dạy: dùng để tính số buổi, lịch và phần việc giảng dạy theo quy định của cơ sở.
- Giờ chiếm dụng phòng: gồm thời gian sử dụng và phần chuẩn bị, vệ sinh hoặc chuyển đổi bắt buộc.
- Chỗ sử dụng đồng thời: số người có thể tham gia an toàn, đủ thiết bị tại cùng một thời điểm.
- Định mức quy đổi của giảng viên: có thể khác số tiết trực tiếp đứng lớp.

Không lấy “hai tín chỉ” nhân với sĩ số để suy ra giờ phòng. Không lấy định mức đã quy đổi để thay cho lịch đứng lớp thực tế.

## 3. Chốt nhu cầu đủ căn cứ trước khi chốt số lớp

### 3.1. Xây dựng tập người học cần phục vụ

Nhu cầu mở lớp nên được tách theo ít nhất các chiều: học phần, kỳ dự kiến, chương trình/khóa, loại nhu cầu và khả năng tham gia khung giờ.

Các nguồn thường gặp:

- Người học theo tiến độ chuẩn của khóa.
- Người cần học lại sau một lần đăng ký trước đó.
- Người học chậm tiến độ hoặc quay lại sau bảo lưu.
- Người cần học để đáp ứng lộ trình tốt nghiệp.
- Người chuyển chương trình hoặc có kết quả công nhận tín chỉ đang xử lý.
- Người trong danh sách chờ của đợt đăng ký, nếu còn nhu cầu hợp lệ ở kỳ này.

Phải đối chiếu theo người học, không cộng số dòng từ các nguồn. Một sinh viên có thể vừa xuất hiện trong danh sách “học lại” vừa gửi khảo sát nhu cầu. Đó vẫn chỉ là một nhu cầu cho cùng đợt học, trừ khi có mô hình đào tạo đặc biệt được cho phép rõ ràng.

### 3.2. Không coi mọi nhu cầu khảo sát là nhu cầu đủ điều kiện

Ví dụ, đối với một sinh viên khóa 2025, phải dùng chương trình áp dụng cho khóa đó để kiểm tra:

- Học phần có còn trong lộ trình bắt buộc hoặc nhóm tự chọn cần hoàn thành không?
- Điều kiện tiên quyết, học trước hoặc song hành được quy định thế nào?
- Kết quả học phần cũ có được công nhận tương đương với học phần đang mở không?
- Có quyết định công nhận tín chỉ đã có hiệu lực chưa?
- Người học đang bị giới hạn đăng ký theo chính sách học vụ nào?
- Các lớp khác bắt buộc trong cùng kỳ có làm mọi khung giờ của phương án này không thể tham dự không?

Một trường hợp đang chờ phúc khảo chưa được xử lý như đã chắc chắn đỗ hoặc chắc chắn phải học lại. Một hồ sơ công nhận tín chỉ đang chờ quyết định cũng chưa được loại khỏi nhu cầu chắc chắn chỉ vì “khả năng cao sẽ được duyệt”.

Nên phân ba lớp dữ liệu:

| Lớp nhu cầu | Cách sử dụng |
|---|---|
| Đã xác minh tại thời điểm chốt | Căn cứ chính để lập phương án phục vụ |
| Có điều kiện | Đưa vào kịch bản tăng/giảm và nêu điều kiện chuyển trạng thái |
| Tín hiệu quan tâm chưa xác minh | Dùng dự báo, không cam kết chỗ như một lần đăng ký đã được chấp thuận |

Ghi lại thời điểm chốt dữ liệu. Một dự báo đúng ở đầu tháng có thể không còn đúng sau khi có kết quả thi, phúc khảo, chuyển ngành hoặc công nhận tín chỉ.

### 3.3. Phân biệt học lại với thi lại

Người học không đạt một lần thi chưa chắc phải học lại toàn bộ học phần. Quy định có thể cho phép thi lại, đánh giá bổ sung hoặc yêu cầu đăng ký học lại, tùy cơ sở, học phần và phiên bản chính sách.

- Nếu chỉ cần một lần thi bổ sung: nhu cầu phòng thi và người coi/chấm thi thuộc kế hoạch đánh giá, không tự cộng vào chỗ học thường kỳ.
- Nếu phải đăng ký học lại: mới tính vào nhu cầu lớp học phần và các thành phần thực hành tương ứng.
- Nếu đã được công nhận tín chỉ: chỉ loại nhu cầu sau khi có căn cứ hiệu lực và đúng phạm vi học phần được công nhận.
- Nếu kết quả phúc khảo làm thay đổi điều kiện học: cập nhật nhu cầu và kiểm tra lại phương án, không sửa hồi tố lịch sử của lần đăng ký hay lần thi.

Cách tách này giúp tránh mở thừa lớp thực hành do nhầm người thi lại với người học lại.

## 4. Đánh giá nguồn giảng viên: không chỉ đếm đầu người

### 4.1. Ma trận giảng viên – học phần – nhiệm vụ

Danh sách giảng viên của khoa không đồng nghĩa với danh sách người có thể nhận mọi học phần. Cần xác định theo từng nhiệm vụ: phụ trách học phần, dạy lý thuyết, hướng dẫn thực hành, giám sát thực tập hoặc đánh giá chuyên môn.

| Dữ liệu cần xác minh | Câu hỏi nghiệp vụ |
|---|---|
| Chuyên môn và điều kiện phân công | Người này được phép nhận phần việc nào, theo quy định/phê duyệt nào? |
| Kinh nghiệm với phòng hoặc thiết bị | Có cần hoàn thành huấn luyện, được phân quyền vận hành hay có người hỗ trợ không? |
| Năng lực nhận thêm | Sau các phân công đã chốt, còn bao nhiêu khối lượng ở đúng giai đoạn? |
| Lịch khả dụng | Rảnh ở những tuần, buổi nào, tại cơ sở nào? |
| Nhiệm vụ khác | Có nghiên cứu, quản lý, hướng dẫn, coi thi hoặc công tác trùng thời gian không? |
| Mức độ cam kết | Mới được đề xuất, đã đồng ý hay đã có quyết định phân công? |
| Điều kiện thay thế | Ai có thể thay khi vắng, và có cần phê duyệt lại không? |

Phải tính phần đã cam kết cho đơn vị khác. Một giảng viên đồng thời xuất hiện trong kế hoạch của hai khoa không làm tăng gấp đôi năng lực của người đó.

### 4.2. Khối lượng tổng đủ chưa chắc lịch đủ

Một người còn 12 tiết/tuần không có nghĩa là có thể dạy bốn nhóm bất kỳ, mỗi nhóm ba tiết. Nếu họ chỉ rảnh một buổi, nếu các nhóm phải học đồng thời, hoặc nếu hai cơ sở cách xa nhau thì phương án vẫn không khả thi.

Cần kiểm tra cả:

1. Tổng khối lượng trong kỳ và các giới hạn áp dụng.
2. Khối lượng theo tuần hoặc giai đoạn cao điểm.
3. Xung đột giữa các cuộc hẹn giảng dạy cụ thể.
4. Thời gian di chuyển, chuẩn bị hoặc nghỉ bắt buộc.
5. Số người phải hiện diện đồng thời theo yêu cầu chuyên môn.

Không mặc định một trợ giảng có thể thay giảng viên phụ trách. Cũng không mặc định một người có thể giám sát hai phòng độc lập cùng lúc. Những cách tổ chức này chỉ được đưa vào năng lực khả dụng nếu cơ sở cho phép và đã xác định rõ trách nhiệm, giới hạn giám sát, điều kiện an toàn.

### 4.3. Nguồn bổ sung phải gắn với điều kiện

Các phương án như mời giảng viên thỉnh giảng, điều chuyển từ khoa khác hoặc nhận vượt định mức có thể giúp tăng năng lực. Tuy nhiên, phải ghi riêng:

- Ai xác nhận chuyên môn?
- Ai phê duyệt phân công và chi phí?
- Khi nào có thể bắt đầu?
- Lịch và khối lượng nào đã được cam kết?
- Nếu không được duyệt trước hạn mở đăng ký thì phương án thay thế là gì?

“Có thể mời được” là một giả định, không phải một cam kết để công bố chỗ học.

## 5. Đánh giá phòng chuyên dụng: sức chứa phải dùng được

### 5.1. Sức chứa vật lý không phải sức chứa phục vụ

Với phòng máy, phòng thí nghiệm, xưởng thực hành hoặc phòng mô phỏng, số ghế chỉ là một yếu tố. Năng lực thực tế còn phụ thuộc:

- Số bộ thiết bị hoạt động.
- Số giấy phép phần mềm hoặc tài khoản dùng đồng thời.
- Yêu cầu an toàn, thông gió, giám sát và tiếp cận.
- Số người được phép dùng chung một trạm theo thiết kế học phần.
- Nhân sự kỹ thuật bắt buộc.
- Dụng cụ, vật tư tiêu hao và thời gian chuẩn bị.
- Các đợt bảo trì, kiểm định hoặc ngừng sử dụng.
- Cấu hình thiết bị/phần mềm có phù hợp phiên bản học phần đang tổ chức hay không.

Ví dụ, phòng có 30 ghế, 26 máy hoạt động, nhưng chỉ có 24 giấy phép phần mềm đồng thời. Nếu học phần yêu cầu mỗi người một máy và một giấy phép, và giới hạn an toàn không thấp hơn 24, sức chứa sử dụng tối đa là 24, không phải 30.

Không áp dụng công thức lấy giá trị nhỏ nhất một cách máy móc cho mọi phòng. Với một học phần cho phép hai người một trạm, hoặc yêu cầu mỗi nhóm có nhiều loại thiết bị khác nhau, phải tính theo cấu hình hoạt động hợp lệ của học phần.

### 5.2. Phòng “cùng loại” chưa chắc thay thế được

Một phòng máy văn phòng không tự động thay thế được phòng máy có phần mềm chuyên ngành. Một phòng thí nghiệm có sức chứa lớn nhưng thiếu điều kiện chuyên môn bắt buộc vẫn không phải là phương án thay thế.

Nên mô tả yêu cầu ở hai mức:

- **Điều kiện bắt buộc:** không đạt thì không được phân phòng.
- **Ưu tiên:** dùng để so sánh các phương án đều đã hợp lệ, như gần khoa hơn, ít thời gian chuẩn bị hơn hoặc chi phí thấp hơn.

Việc đổi sang mô phỏng, học trực tuyến hoặc ghép nhiều người trên một thiết bị có thể làm thay đổi cách đạt chuẩn đầu ra. Không được xử lý như một thao tác tăng sức chứa thuần túy nếu chương trình và quy định chưa cho phép.

### 5.3. Giữ phòng theo khoảng chiếm dụng

Thời gian cần giữ phòng có thể dài hơn thời gian dạy. Một buổi thí nghiệm kết thúc lúc cuối ca nhưng cần thu dọn trước khi nhóm sau vào thì phần thu dọn cũng là thời gian không thể phân cho lớp khác.

Cần xác định:

- Các tuần thực sự dùng phòng.
- Khoảng chuẩn bị trước buổi học.
- Khoảng giảng dạy.
- Khoảng thu dọn hoặc chuyển cấu hình.
- Khoảng bảo trì và các đặt chỗ đã xác nhận khác.

Một phòng trống trong tuần đầu không đủ để bảo đảm lớp học kéo dài tám tuần. Nếu một tuần giữa kỳ bị khóa để bảo trì, phải có lịch bù hoặc phòng thay thế đã được xác nhận, chứ không chỉ ghi “sẽ xử lý sau”.

## 6. Ghép nhu cầu với năng lực theo thời gian

### 6.1. Từ nhu cầu đến số nhóm tối thiểu

Với D người cần phục vụ và mỗi nhóm có sức chứa hợp lệ C, số nhóm tối thiểu sơ bộ là:

> Số nhóm tối thiểu = làm tròn lên (D / C).

Nếu D = 96 và C = 24 thì cần ít nhất bốn nhóm. Nếu D = 97 thì cần ít nhất năm nhóm, trừ khi tìm được phương án tổ chức khác hợp lệ.

Đây chỉ là giới hạn dưới. Kết quả không chứng minh rằng có đủ giảng viên, phòng hoặc lịch. Khi các phòng có sức chứa khác nhau, khi có cỡ lớp tối thiểu hoặc khi các nhóm sinh viên chỉ rảnh ở những khung giờ khác nhau, phải phân bổ cụ thể thay vì dùng một phép chia duy nhất.

### 6.2. Kiểm tra đồng thời các ràng buộc

Một phương án hợp lệ cần thỏa tất cả các nhóm điều kiện sau:

| Nhóm điều kiện | Cách kiểm tra |
|---|---|
| Nhu cầu | Mỗi người thuộc nhu cầu đã xác minh có một đường tham gia hợp lệ, không bị đếm hai lần |
| Sĩ số | Không vượt sức chứa được duyệt của lớp/nhóm và không vượt năng lực phòng theo từng buổi |
| Giảng viên | Đúng điều kiện chuyên môn, không trùng lịch, không vượt phần việc đã được phép |
| Phòng | Đúng cấu hình, còn khả dụng trong toàn bộ các tuần và khoảng chiếm dụng |
| Thiết bị dùng chung | Không phân cùng một bộ thiết bị di động hoặc một hạn mức giấy phép cho nhiều nơi vượt khả năng thực tế |
| Người học | Có lựa chọn không trùng những thành phần bắt buộc đã biết; nếu lịch chưa chốt thì ghi rõ phần chưa kiểm chứng |
| Chương trình và chính sách | Đúng chương trình theo khóa, điều kiện học, quy mô và các ngoại lệ đã phê duyệt |
| Thực thi | Nguồn lực đã cam kết trước mốc công bố, có người chịu trách nhiệm xử lý thay đổi |

Không cộng các khung giờ của hai phòng nếu chỉ có một giảng viên phải đứng lớp ở cả hai phòng cùng lúc. Cũng không cộng cùng một giảng viên thành hai nguồn lực chỉ vì được ghi ở hai bảng phân công.

### 6.3. Tổng tiết là phép kiểm tra cần, không phải chứng minh đủ

Nếu có bốn nhóm, mỗi nhóm học 24 tiết, tổng nhu cầu trực tiếp là 96 tiết. Tổng giảng viên có khả năng nhận 96 tiết và tổng phòng có 96 tiết khả dụng vẫn có thể không xếp được.

Lý do: các tiết có thể không giao nhau về thời gian, khác địa điểm hoặc không đúng cấu hình. Việc kiểm chứng cuối cùng phải có các khối lịch cụ thể đủ bao phủ từng nhóm.

Một phương án kiểm chứng sơ bộ tốt nên xác định được ít nhất: nhóm nào, người dạy nào, phòng nào, khung nào, những tuần nào. Nếu chưa đủ mức chi tiết đó, phải gọi là “đủ theo tổng lượng, chưa kiểm chứng lịch”, không gọi là “đã đủ nguồn lực”.

### 6.4. Sơ đồ kiểm chứng phương án

```mermaid
flowchart TD
    A["Chốt nhu cầu theo khóa và phiên bản chính sách"] --> B["Xác định số lớp và cấu hình tổ chức"]
    B --> C["Ghép lớp với giảng viên, phòng, khung và tuần"]
    C --> D{"Đủ chuyên môn, thiết bị và lịch không xung đột?"}
    D -->|Không| E["Ghi phần thiếu và lập phương án thay thế"]
    E --> B
    D -->|Có| F{"Nguồn lực đã được xác nhận đủ giai đoạn?"}
    F -->|Chưa| G["Giữ trạng thái có điều kiện và hạn xác nhận"]
    G --> C
    F -->|Rồi| H["Trình phê duyệt phương án và giới hạn đăng ký"]
    H --> I["Công bố sau phê duyệt và bàn giao giới hạn"]
    I --> J["Giám sát thay đổi và kiểm chứng phiên bản mới"]
    J -->|Căn cứ thay đổi| A
```

Nhánh “chưa xác nhận” không đi thẳng tới công bố. Khi nhu cầu hoặc nguồn lực thay đổi, cần kiểm chứng lại các phụ thuộc bị ảnh hưởng, không chỉ sửa tổng số chỗ.

## 7. Sản phẩm mẫu: phòng có chỗ nhưng phương án vẫn thiếu

### 7.1. Bối cảnh và chính sách giả định

**Cơ sở:** Học viện Minh Hải, ký hiệu MH, cơ sở Đông.  
**Kỳ lập kế hoạch:** kỳ 1 năm học 2027–2028.  
**Học phần:** TH-CSDL, Thực hành cơ sở dữ liệu.  
**Thời lượng:** 24 tiết thực hành trực tiếp, học ba tiết/tuần trong tám tuần từ tuần 9 đến tuần 16. Trong ví dụ, một tiết bằng 50 phút.

Các căn cứ giả định được dùng:

| Căn cứ | Nội dung liên quan |
|---|---|
| Chương trình CT-K2025.2, áp dụng cho khóa 2025 | TH-CSDL là học phần cần hoàn thành; điều kiện tiên quyết phải được xác minh trước khi đăng ký |
| Chương trình CT-K2024.1 và quyết định tương đương EQ-2027.1 | Nhóm học lại được xác định có thể học TH-CSDL thay cho học phần tương ứng của khóa 2024 |
| Chính sách tổ chức thực hành MH-HV-2027.1 | Mỗi người một máy và một giấy phép; mỗi lớp có một giảng viên trực tiếp; quy mô tối thiểu 12, tối đa 24 người; ngoại lệ cần phê duyệt riêng |
| Xác nhận phân công PC-2027-K1-v1 | Giảng viên A và B mỗi người còn được nhận tối đa sáu tiết thực hành trực tiếp/tuần trong giai đoạn này |
| Lịch phòng MH-DONG-2027-K1-v1 | Xác nhận các khung phòng có thể dùng đủ tám tuần; thời gian chuẩn bị đã nằm trong khoảng giữ phòng |

Để phép tính tập trung vào bài toán nguồn lực, ví dụ tổ chức **mỗi lớp học phần thực hành như một nhóm riêng**, không có lớp lý thuyết chung và không có cấu trúc nhóm con.

Ở thời điểm chốt V1, nhu cầu đã xác minh là:

- 80 người khóa 2025 theo tiến độ.
- 16 người học lại từ khóa 2024, đã đối chiếu chương trình và quyết định tương đương.
- Hai tập trên không trùng người; tổng cộng 96 người.
- Trong 96 người có tám hồ sơ đang chờ công nhận tín chỉ. Chưa có quyết định hiệu lực nên chưa trừ tám người khỏi nhu cầu cơ sở; đồng thời lập kịch bản giảm nếu hồ sơ được duyệt.
- Không có người chỉ thi lại được cộng vào 96 người.
- Các tổ hợp khung giờ đề xuất đã được đối chiếu với lịch bắt buộc đã biết của các nhóm nhu cầu. Khi chuyển sang đăng ký thực tế vẫn phải kiểm tra lịch cá nhân.

Các giới hạn dưới đây là năng lực trực tiếp còn lại dành cho bài toán này, không phải tổng định mức lao động của giảng viên.

### 7.2. Phương án V1: đủ và có lịch kiểm chứng

Phòng LAB-1 có 30 ghế nhưng chỉ có 24 bộ máy/phần mềm sử dụng được đồng thời. Sức chứa hợp lệ là 24.

Giảng viên A có thể dạy các khung thứ Hai và thứ Ba; giảng viên B có thể dạy thứ Năm và thứ Sáu. Mỗi khung dài ba tiết, lặp lại đủ tám tuần.

| Lớp dự kiến | Người học dự kiến | Giảng viên | Phòng | Khung cố định trong tuần | Tiết/tuần |
|---|---:|---|---|---|---:|
| TH-CSDL-01 | 24 | A | LAB-1 | Thứ Hai, khung S1 | 3 |
| TH-CSDL-02 | 24 | A | LAB-1 | Thứ Ba, khung S1 | 3 |
| TH-CSDL-03 | 24 | B | LAB-1 | Thứ Năm, khung S2 | 3 |
| TH-CSDL-04 | 24 | B | LAB-1 | Thứ Sáu, khung S2 | 3 |
| **Tổng** | **96** |  |  |  | **12** |

Kiểm tra:

- Số lớp tối thiểu: làm tròn lên (96 / 24) = 4.
- Giảng viên A: 2 × 3 = 6 tiết/tuần, đúng phần được nhận.
- Giảng viên B: 2 × 3 = 6 tiết/tuần, đúng phần được nhận.
- Phòng LAB-1: bốn khung không chồng lấn, tổng 12 tiết/tuần.
- Tổng tiết giảng dạy trực tiếp: 4 × 24 = 96 tiết trong giai đoạn.
- Tổng người dự kiến phục vụ: 4 × 24 = 96.
- Nguồn lực đều được kiểm chứng từ tuần 9 đến tuần 16, không chỉ ở tuần đầu.

Phương án này đủ cho nhu cầu cơ sở, nhưng chưa có chỗ đệm cho người phát sinh. Báo cáo phải nêu “đủ 96 người, không có chỗ dư theo phương án V1”, không ghi chung chung “đáp ứng tốt”.

### 7.3. Sự cố: LAB-1 không dùng được khung thứ Sáu

Trước khi công bố mở lớp, bộ phận thiết bị thông báo LAB-1 không thể dùng ở khung thứ Sáu trong toàn bộ giai đoạn. Ba khung còn lại vẫn dùng được.

Hệ quả trực tiếp:

- LAB-1 còn phục vụ được ba lớp × 24 = 72 người.
- Thiếu 24 chỗ so với nhu cầu cơ sở.
- Giảng viên B còn ba tiết/tuần chưa sử dụng, nhưng không tự tạo ra phòng thay thế.

Đề xuất đầu tiên là dùng LAB-2 vào thứ Tư. LAB-2 có 24 ghế nhưng chỉ có 18 giấy phép đồng thời phù hợp với học phần. B có thể dạy vào khung này và lịch người học liên quan đã được kiểm tra.

Nếu chỉ thêm một lớp LAB-2 thì:

> Năng lực chỗ = 72 + 18 = 90; phần chưa phục vụ = 96 − 90 = 6 người.

Chuyển nguyên lớp 24 người sang LAB-2 là không hợp lệ. Đổi con số sức chứa trên màn hình không làm tăng giấy phép. Chia một lớp 24 thành hai nhóm học ở hai khung khác nhau cũng làm tăng khối lượng đứng lớp, nếu mỗi nhóm phải học đủ 24 tiết.

### 7.4. Phương án V2: mở thêm một lớp, không tăng sĩ số vượt chuẩn

Khoa kiểm tra được phương án bổ sung sau:

- LAB-2 dùng được thêm khung thứ Bảy, đủ tám tuần.
- Giảng viên C đủ điều kiện và đã được xác nhận nhận ba tiết/tuần ở khung này.
- Nhóm người học liên quan có thể tham dự các khung thay thế.
- Không dùng ngoại lệ giảm chuẩn thiết bị hay giảm thời lượng.

Thay lớp 04 dự kiến 24 người bằng hai lớp, mỗi lớp 12 người:

| Lớp dự kiến | Người học dự kiến | Giảng viên | Phòng | Khung | Sức chứa sử dụng tối đa |
|---|---:|---|---|---|---:|
| TH-CSDL-01 | 24 | A | LAB-1 | Thứ Hai, S1 | 24 |
| TH-CSDL-02 | 24 | A | LAB-1 | Thứ Ba, S1 | 24 |
| TH-CSDL-03 | 24 | B | LAB-1 | Thứ Năm, S2 | 24 |
| TH-CSDL-04 | 12 | B | LAB-2 | Thứ Tư, S2 | 18 |
| TH-CSDL-05 | 12 | C | LAB-2 | Thứ Bảy, S1 | 18 |
| **Tổng** | **96** |  |  |  | **108** |

Các kiểm tra quan trọng:

- Quy mô từng lớp đạt tối thiểu 12 và không vượt giới hạn phòng.
- Giảng viên A nhận sáu tiết/tuần; B nhận sáu; C nhận ba.
- LAB-1 chiếm chín tiết/tuần; LAB-2 chiếm sáu tiết/tuần.
- Tổng giảng dạy tăng từ 12 lên 15 tiết/tuần.
- Tổng giảng dạy toàn giai đoạn tăng từ 96 lên 120 tiết, tức tăng 24 tiết.
- 108 là tổng sức chứa tối đa theo phòng trong các khung đã chọn, không phải 108 người đã có nhu cầu.
- Phân bổ cơ sở là 96 người; hai lớp LAB-2 còn tổng cộng 12 chỗ kỹ thuật chưa dùng. Chỉ được công bố thêm chỗ nếu giới hạn lớp được phê duyệt, giảng viên và các ràng buộc khác vẫn cho phép.

**Tại sao không mở lớp 18 và lớp 6?** Vì lớp sáu người thấp hơn mức tối thiểu của MH-HV-2027.1. Phương án 12 + 12 đáp ứng đủ 24 người và đúng quy mô tối thiểu mà không cần xin ngoại lệ.

Nếu C hoặc khung thứ Bảy chưa được xác nhận, V2 vẫn là phương án có điều kiện. Khi đó có thể trình phương án 90 chỗ và sáu nhu cầu chưa được phục vụ, hoặc tìm nguồn khác; không báo V2 đã khả thi.

### 7.5. Kịch bản giảm nhu cầu không tự động loại được một lớp

Nếu tám hồ sơ công nhận tín chỉ được duyệt và tất cả đều thuộc 96 người, nhu cầu còn:

> 96 − 8 = 88 người.

Trong V2, bỏ một lớp LAB-2 chỉ còn sức chứa 72 + 18 = 90, nhìn theo tổng lượng có vẻ đủ. Nhưng vẫn phải phân lại người học theo khung giờ, kiểm tra lớp tối thiểu và điều chỉnh phần việc đã cam kết.

Một phân bổ có thể là 24 + 24 + 22 + 18 = 88, nếu 18 người ở lớp LAB-2 thực sự có thể tham dự khung đó. Nếu một nhóm chỉ có thể học khung thứ Bảy thì không được bỏ khung này chỉ dựa trên tổng 90 chỗ.

Nếu quyết định công nhận đến sau khi đã có đăng ký, phải xử lý từng lần đăng ký theo chính sách áp dụng. Không xóa hàng loạt lớp hoặc lịch chỉ vì nhu cầu dự báo giảm.

### 7.6. Hồ sơ đầu ra hoàn chỉnh để trình duyệt V2

Hồ sơ mẫu dưới đây nối từ nhu cầu 96 người qua sự cố mất khung thứ Sáu đến phương án V2 ở mục 7.4. Đây là **hồ sơ trình duyệt**, không giả định rằng xác nhận của quản lý phòng tự thay thế quyết định phê duyệt mở lớp.

| Trường hồ sơ | Giá trị bàn giao |
|---|---|
| Phạm vi | MH, cơ sở Đông, kỳ 1 năm học 2027–2028; TH-CSDL; tuần 9–16 |
| Căn cứ học vụ | CT-K2025.2; CT-K2024.1 kèm EQ-2027.1; MH-HV-2027.1 |
| Nhu cầu cơ sở | 96 người không trùng; tám hồ sơ công nhận tín chỉ còn chờ nằm trong 96, chưa bị trừ |
| Lý do thay V1 | LAB-1 mất khung thứ Sáu; ba lớp còn lại chỉ phục vụ 72 người |
| Phân bổ đề nghị | Lớp 01–03: mỗi lớp 24 người tại LAB-1; lớp 04–05: mỗi lớp 12 người tại LAB-2, đúng người dạy và khung của bảng V2 |
| Bằng chứng nguồn lực | PC-2027-K1-v1 cho phần việc A/B còn dùng được; xác nhận phòng được cập nhật sau sự cố; xác nhận bổ sung C và khung thứ Bảy phải kèm phạm vi tuần 9–16 |
| Giới hạn đề nghị công bố ban đầu | 24/24/24/12/12, tổng 96; không dùng tổng năng lực kỹ thuật 108 làm giới hạn công bố tự động |
| Khối lượng cần phê duyệt | A: 6, B: 6, C: 3 tiết/tuần; tổng 15 tiết/tuần, 120 tiết trực tiếp toàn giai đoạn, tăng 24 tiết so với V1 |
| Phần chưa phục vụ trong cấu hình đã kiểm chứng | 0/96, với điều kiện các nhóm người học có thể tham dự đúng khung đã phân bổ |
| Trạng thái trình | Khả thi đã xác nhận nếu đủ bằng chứng trên; chờ đúng cấp có thẩm quyền phê duyệt trước khi công bố |
| Nhánh dự phòng | Nếu C hoặc khung thứ Bảy chưa được xác nhận: hạ kết luận về phương án có điều kiện; phương án bốn lớp tối đa 90 chỗ còn thiếu sáu, không công bố đủ 96 |
| Giám sát sau bàn giao | Biến động phòng, người dạy, kết quả học vụ hoặc giới hạn lớp phải tạo hồ sơ thay đổi; đánh giá ảnh hưởng tới các lần đăng ký đã có |

**Ba điểm thiết kế quyết định chất lượng hồ sơ:**

1. **Tách 96 nhu cầu, 108 chỗ kỹ thuật và 96 giới hạn đề nghị ban đầu.** Ba số phục vụ ba câu hỏi khác nhau; tăng giới hạn lớp sau này vẫn cần phê duyệt và kiểm tra lại các điều kiện.
2. **Giữ cấu hình 12 + 12 thay vì 18 + 6.** Cả hai cùng phục vụ 24 người, nhưng chỉ cấu hình đầu đạt tối thiểu 12 theo MH-HV-2027.1 mà không xin ngoại lệ; cả hai lớp đều cần đủ 24 tiết giảng dạy.
3. **Đính kèm nguồn xác nhận theo toàn bộ tám tuần.** Một người dạy đồng ý hoặc phòng trống ở một buổi chưa đủ để chuyển trạng thái của cả phương án; giữ dấu vết V1 giúp giải thích phần tăng 24 tiết.

**Tiêu chí nghiệm thu sản phẩm bàn giao:**

| Mã | Given – When – Then |
|---|---|
| AC-01 | **Cho** nhu cầu 96 người và đủ xác nhận V2; **khi** rà soát; **thì** năm lớp có phân bổ 24/24/24/12/12, đủ tuần 9–16, không trùng giảng viên/phòng và không vượt giới hạn áp dụng. |
| AC-02 | **Cho** C mới được đề xuất, chưa xác nhận; **khi** trình V2; **thì** ghi khả thi có điều kiện, chỉ rõ người chịu trách nhiệm và hạn xác nhận trước công bố, không báo đã bảo đảm 96 chỗ. |
| AC-03 | **Cho** phòng LAB-2 chỉ đáp ứng 18 người đồng thời; **khi** có yêu cầu chuyển nguyên lớp 24 sang phòng này; **thì** không chấp nhận cấu hình đó, phải lập phương án khác có nguồn lực được xác nhận. |
| AC-04 | **Cho** tám hồ sơ công nhận còn chờ; **khi** lập số cơ sở; **thì** giữ 96 và kịch bản 88 riêng; chỉ điều chỉnh sau quyết định hiệu lực và kiểm tra lại phân bổ, không xóa lịch sử. |
| AC-05 | **Cho** V2 được phê duyệt với giới hạn ban đầu 24/24/24/12/12; **khi** bàn giao đăng ký; **thì** giới hạn công bố tổng cộng là 96, không tự nhận thêm 12 người chỉ vì phòng còn sức chứa kỹ thuật. |

Khi đã được phê duyệt, người vận hành lưu quyết định cùng phiên bản V2 rồi bàn giao giới hạn tương ứng. Nếu cơ sở muốn nâng hai lớp LAB-2 từ 12 lên tối đa 18, đó là một đề nghị thay đổi có kiểm chứng, không phải việc sửa số mà bỏ qua thẩm quyền.

## 8. Quy trình ra quyết định và trách nhiệm

### Bước 1: Chốt bộ căn cứ

Bộ phận đào tạo xác nhận kỳ, phạm vi khóa/chương trình, mốc dữ liệu nhu cầu và phiên bản chính sách. Những trường hợp chờ kết quả học tập, phúc khảo hoặc công nhận tín chỉ được ghi thành nhu cầu có điều kiện.

**Đầu ra:** ảnh chụp nhu cầu và danh sách giả định có thể làm thay đổi số lượng.

### Bước 2: Chuyển yêu cầu học phần thành yêu cầu tổ chức

Khoa/bộ môn xác định cấu trúc lý thuyết, thực hành, số buổi, thiết bị bắt buộc, quy mô hợp lệ và yêu cầu người dạy. Nếu có nhiều cách tổ chức, mô tả rõ cách nào đã được chương trình và cơ sở cho phép.

**Đầu ra:** cấu hình tổ chức hợp lệ, không chỉ một con số tín chỉ.

### Bước 3: Xác minh nguồn lực

- Bộ môn xác nhận giảng viên có thể nhận việc và khối lượng còn lại.
- Đơn vị quản lý phòng xác nhận phòng, thiết bị, giấy phép, bảo trì và hỗ trợ kỹ thuật.
- Đơn vị xếp lịch kiểm tra giao nhau về tuần, khung giờ, địa điểm và các phân công khác.

**Đầu ra:** các nguồn lực có trạng thái và thời hạn xác nhận rõ ràng.

### Bước 4: Lập và so sánh phương án

Tách điều kiện bắt buộc khỏi mục tiêu tối ưu. Trước hết loại phương án vi phạm điều kiện. Chỉ sau đó mới so sánh các phương án hợp lệ theo mức đáp ứng, chi phí, mức gián đoạn, độ phù hợp lịch người học và khả năng dự phòng.

Không dùng một điểm “hiệu quả tổng hợp” để bù trừ cho vi phạm an toàn hoặc thiếu điều kiện chuyên môn.

### Bước 5: Phê duyệt và giữ nguồn lực

Người có thẩm quyền phê duyệt phương án, phần việc, chi phí và ngoại lệ nếu có. Giữ các khung giảng viên/phòng trong phạm vi đã duyệt, có hạn hiệu lực nếu chỉ là giữ chỗ tạm.

Việc “đã xin phòng” phải tách khỏi “đã được xác nhận phòng”. Nếu một khoa khác đang đề xuất cùng khung, phải có cơ chế xác nhận một chủ sử dụng hợp lệ trước khi cả hai kế hoạch cùng chuyển sang đã bảo đảm.

### Bước 6: Công bố và giám sát thay đổi

Chỉ công bố số lớp, giới hạn đăng ký và lịch ở mức đã được xác nhận. Những biến động sau đó như mất phòng, giảng viên vắng, số lượng tăng hoặc kết quả học vụ thay đổi phải kích hoạt kiểm tra lại các phụ thuộc liên quan.

Mỗi lần thay đổi nên tạo phiên bản phương án mới, nêu phần khác so với phương án trước và quyết định có hiệu lực. Không ghi đè để mất lý do tại sao một lớp đã được mở.

### Trạng thái gợi ý cho một phương án

| Trạng thái | Điều kiện nghiệp vụ |
|---|---|
| Dự thảo | Có nhu cầu và cách tổ chức sơ bộ, chưa xác minh đủ nguồn lực |
| Đã kiểm chứng tổng lượng | Tổng nguồn lực có vẻ đủ, chưa đủ bằng chứng về lịch cụ thể |
| Khả thi có điều kiện | Có phân bổ cụ thể nhưng còn chờ nguồn lực/phê duyệt được nêu tên |
| Khả thi đã xác nhận | Giảng viên, phòng, lịch và điều kiện bắt buộc đều có xác nhận trong phạm vi phương án |
| Đã phê duyệt | Đúng cấp thẩm quyền đã cho phép thực hiện |
| Đã công bố | Thông tin được phát hành cho đợt đăng ký |
| Cần điều chỉnh | Một căn cứ quan trọng thay đổi, phương án cần kiểm tra lại |
| Đã thay thế hoặc hủy | Có quyết định kết thúc hiệu lực, xử lý rõ nguồn lực và người học liên quan |

Đây là trạng thái của **phương án mở lớp**, không phải trạng thái lần đăng ký của sinh viên hoặc trạng thái một lần thi.

## 9. Từ kế hoạch đến đăng ký: không để năng lực “biến mất” ở bước bàn giao

### 9.1. Tranh suất cuối không được làm vượt năng lực

Giả sử lớp tại LAB-2 được duyệt nhận tối đa 18 người và đã có 17 người. Hai sinh viên đăng ký đồng thời không thể đều được xác nhận chỉ vì mỗi người đều nhìn thấy “còn một chỗ”.

Quy tắc nghiệp vụ cần bảo đảm chỉ một lần đăng ký chiếm được suất cuối. Người còn lại phải nhận kết quả phù hợp, chẳng hạn được đưa vào danh sách chờ nếu chính sách cho phép. Đồng thời phải kiểm tra điều kiện học và trùng lịch tại thời điểm xác nhận.

Nếu học phần có lớp lý thuyết và nhóm thực hành, việc nhận chỗ phải bảo đảm sinh viên có tổ hợp hợp lệ cho các thành phần bắt buộc, hoặc một trạng thái tạm giữ có thời hạn được định nghĩa rõ. Không xác nhận học phần trong khi không còn nhóm thực hành phù hợp.

### 9.2. Danh sách chờ không làm tăng sức chứa

Danh sách chờ là tín hiệu nhu cầu chưa được phục vụ, không phải danh sách người được phép vào phòng vượt giới hạn.

Khi có chỗ trống:

- Kiểm tra người được mời vẫn có nhu cầu và đủ điều kiện theo chương trình của họ.
- Kiểm tra chỗ trống đúng lớp/khung họ có thể tham dự.
- Áp dụng thứ tự ưu tiên và thời hạn phản hồi theo chính sách đã công bố.
- Chỉ thay đổi số chỗ đã sử dụng khi lần đăng ký được xác nhận hoặc tạm giữ theo quy tắc cụ thể.
- Tránh cùng một nhu cầu có nhiều trạng thái chiếm chỗ ngoài phạm vi được phép.

Không coi tám người đang chờ là lý do để tự nâng lớp 18 lên 26.

### 9.3. Đổi phòng sau khi đã có đăng ký

Nếu lớp có 24 người chuyển từ LAB-1 sang LAB-2 chỉ chứa 18 người, đó không phải một thay đổi hành chính đơn giản.

Cần có phương án phục vụ đủ 24 người, ví dụ tách lớp với giảng viên và lịch được xác nhận, hoặc chuyển sang phòng khác phù hợp. Nếu phương án làm thay đổi lịch, phải kiểm tra lại trùng lịch của những người đã đăng ký và thực hiện quy trình thông báo/điều chỉnh theo quy định của cơ sở.

Không tự động loại sáu sinh viên khỏi lớp để làm số lượng khớp với phòng mới. Không mặc định đăng ký sớm hay điểm cao sẽ được giữ chỗ nếu chưa có chính sách cho tình huống này.

## 10. Hồ sơ dữ liệu tối thiểu để truy vết quyết định

Một bộ hồ sơ cân đối cần đủ thông tin để trả lời: **vì sao tại thời điểm phê duyệt cơ sở tin rằng phương án này thực hiện được?**

| Nhóm dữ liệu | Nội dung cần lưu |
|---|---|
| Căn cứ học vụ | Cơ sở, kỳ, chương trình theo khóa, phiên bản chính sách, thời điểm áp dụng |
| Nhu cầu | Học phần, tập người học/tổng hợp có thể đối chiếu, nguồn nhu cầu, thời điểm chốt, trạng thái điều kiện |
| Yêu cầu tổ chức | Thành phần học, thời lượng, số buổi, quy mô, thiết bị và người dạy bắt buộc |
| Giảng viên | Năng lực phù hợp, khung/tuần khả dụng, phần việc còn lại, người xác nhận, mức cam kết |
| Phòng và thiết bị | Sức chứa sử dụng, cấu hình, giấy phép, khoảng chiếm dụng, bảo trì, người xác nhận |
| Phân bổ | Lớp/nhóm, người dạy, phòng, khung, tuần, quy mô dự kiến và giới hạn đã duyệt |
| Phương án | Mã phiên bản, giả định, nhu cầu phục vụ/chưa phục vụ, điều kiện còn treo, phương án thay thế |
| Quyết định | Người phê duyệt, thời điểm, ngoại lệ, hạn giữ nguồn lực, phạm vi được công bố |
| Thay đổi | Căn cứ thay đổi, đối tượng bị ảnh hưởng, phương án cũ/mới và cách xử lý đăng ký đang có |

Thông tin nhân sự hoặc danh sách sinh viên chi tiết chỉ được chia sẻ trong phạm vi cần thiết. Báo cáo cho người quyết định có thể dùng số lượng tổng hợp, nhưng đơn vị vận hành phải có cách đối chiếu về đúng hồ sơ khi cần xác minh.

Một bản tổng hợp chỉ ghi “A: 6 tiết, B: 6 tiết, LAB-1: 12 tiết” chưa đủ, vì không chỉ ra tuần, khung, nhiệm vụ đã cam kết hoặc phiên bản xác nhận.

## 11. Chỉ số giúp nhìn đúng phần thiếu

Nên đọc các chỉ số cùng nhau thay vì chọn một con số có vẻ đẹp.

- **Nhu cầu đã xác minh được phục vụ:** số người có đường tham gia hợp lệ / tổng nhu cầu đã xác minh.
- **Nhu cầu chưa phục vụ:** số người chưa có phương án học phù hợp; tách nguyên nhân thiếu giảng viên, phòng, lịch hoặc chưa đủ điều kiện.
- **Chỗ tối đa theo nguồn lực đã xác nhận:** chỉ tính các lớp/nhóm có tổ hợp nguồn lực hợp lệ; không cộng các phương án loại trừ nhau.
- **Chỗ còn có thể phân bổ:** không chỉ là ghế trống, mà còn phải phù hợp chương trình, lịch và giới hạn được duyệt.
- **Tỷ lệ sử dụng chỗ:** số người dự kiến hoặc đã đăng ký chia cho sức chứa của các lớp đã chọn, ghi rõ đang dùng loại số lượng nào.
- **Khối lượng giảng dạy bổ sung:** phần tăng do chia nhóm, đổi cấu trúc hoặc bổ sung lớp.
- **Mức phụ thuộc chưa xác nhận:** số lớp hoặc số người đang phụ thuộc vào thỉnh giảng, phòng mượn, lịch bù hay quyết định chưa có.
- **Khả năng chịu gián đoạn:** số lớp có phương án thay người/phòng đã kiểm chứng, không chỉ một tên dự phòng chưa hỏi.

Trong ví dụ:

| Phương án | Năng lực tối đa theo phòng | Người dự kiến phục vụ | Chưa phục vụ | Tổng tiết trực tiếp |
|---|---:|---:|---:|---:|
| V1 trước sự cố | 96 | 96 | 0 | 96 |
| Sau sự cố, chỉ ba lớp LAB-1 | 72 | 72 | 24 | 72 |
| Ba lớp LAB-1 và một lớp LAB-2 tối đa 18 | 90 | 90 | 6 | 96 |
| V2, năm lớp với phân bổ 24 + 24 + 24 + 12 + 12 | 108 | 96 | 0 | 120 |

Bảng dùng nhu cầu cơ sở 96 người và giả định có đủ người phù hợp từng khung của phương án. Dòng ba có bốn lớp nên vẫn cần 96 tiết trực tiếp dù chỉ phục vụ 90 người. Dòng cuối có chỗ kỹ thuật chưa dùng nhưng tốn thêm 24 tiết giảng dạy. Chỉ so sánh tổng số lớp hoặc tổng số ghế sẽ bỏ sót đánh đổi này.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Lấy số ghế làm sức chứa phòng | Vượt thiết bị, giấy phép hoặc điều kiện an toàn | Xác minh cấu hình sử dụng cho đúng học phần |
| Cộng tổng tiết rảnh của mọi giảng viên | Báo đủ dù sai chuyên môn hoặc không giao nhau về lịch | Dùng ma trận nhiệm vụ và khung/tuần cụ thể |
| Dùng cùng một nguồn lực cho nhiều phương án | Năng lực trên giấy lớn hơn thực tế | Tách kịch bản lựa chọn và cam kết đang có hiệu lực |
| Lấy chương trình mới nhất áp dụng cho mọi khóa | Sai nhu cầu, tiên quyết, học phần tương đương | Đối chiếu chương trình được áp dụng cho từng nhóm người học |
| Gộp học lại và thi lại | Mở thừa lớp học hoặc thiếu nguồn lực thi | Phân biệt lần đăng ký học và lần thi theo chính sách |
| Trừ hồ sơ công nhận tín chỉ đang chờ | Lập thiếu năng lực nếu hồ sơ không được duyệt | Giữ nhu cầu cơ sở và lập kịch bản có điều kiện |
| Coi chia đôi lớp là không tăng việc | Thiếu tiết giảng dạy và thời gian phòng | Tính đủ thời lượng của từng nhóm sau chia |
| Coi phòng thay thế là tương đương mặc nhiên | Không đạt yêu cầu tổ chức học phần | Kiểm tra các điều kiện bắt buộc trước khi phân phòng |
| Thấy tổng chỗ đủ thì kết luận đủ | Người học không có lịch phù hợp | Kiểm tra phân bổ theo nhóm nhu cầu và lịch cá nhân ở bước đăng ký |
| Tăng sĩ số để xử lý danh sách chờ | Vượt năng lực hoặc giới hạn đã duyệt | Tìm phương án hợp lệ, trình phần thiếu và quyết định bổ sung |
| Xóa lớp sau khi có đăng ký để tối ưu sử dụng | Gây gián đoạn và mất dấu trách nhiệm | Đánh giá ảnh hưởng, có phương án thay thế và quyết định đúng thẩm quyền |

## Bài thực hành

Mỗi bài là một tình huống độc lập tại Học viện Minh Hải trong kỳ 1 năm học 2027–2028, không cộng dồn với ví dụ hoặc các bài khác. Dùng MH-HV-2027.1: mỗi lớp học đủ 24 tiết trong tám tuần, ba tiết/tuần; tối thiểu 12 người; LAB-1 tối đa 24, LAB-2 tối đa 18; một giảng viên trực tiếp mỗi lớp.

### Bài 1. Lập bảng phân bổ cơ bản

**Đầu vào:** Nhu cầu đã xác minh là 84 người, đã đối chiếu chương trình theo khóa và có thể học các khung dưới đây. Các nguồn lực đều đã xác nhận đủ tuần 9–16: A nhận hai lớp LAB-1 vào thứ Hai và thứ Ba; B nhận một lớp LAB-1 thứ Năm và một lớp LAB-2 thứ Tư. Mỗi khung ba tiết, không trùng nhau; không có nguồn lực bổ sung và không dùng ngoại lệ.

**Yêu cầu đầu ra:** Lập phân bổ đủ 84 người với số lớp ít nhất trong cấu hình này; ghi sĩ số, người dạy và phòng từng lớp; tính tiết/tuần của A/B, tổng tiết toàn giai đoạn và chỗ kỹ thuật chưa dùng. Giải thích vì sao ba lớp không đủ.

### Bài 2. Phát hiện thiếu nguồn lực giữa kỳ

**Đầu vào:** Một lớp 18 người dự kiến học với B tại LAB-2 vào thứ Tư, ba tiết mỗi tuần từ tuần 9 đến 16. B đã xác nhận đủ tám tuần, nhưng LAB-2 ngừng sử dụng toàn bộ tuần 13. Bảy tuần còn lại đủ thiết bị và không có trùng lịch. Chưa có phòng thay hoặc lịch bù được duyệt.

**Yêu cầu đầu ra:** Tính số tiết có thể tổ chức theo lịch hiện có và phần thiếu; kết luận có được ghi “khả thi đã xác nhận” hay không; liệt kê các bằng chứng phải có trước khi duyệt phương án bù. Không dùng giả định tăng sĩ số hoặc giảm thời lượng.

### Bài 3. So sánh phương án có điều kiện

**Đầu vào:** Nhu cầu 96 người. Ba lớp LAB-1, mỗi lớp 24, đã được xác nhận với A/B. Có thể mở thêm một lớp LAB-2 thứ Tư với B, tối đa 18, đã xác nhận đủ tám tuần. LAB-2 thứ Bảy còn chờ xác nhận; C đủ chuyên môn nhưng mới được đề xuất dạy khung đó. Các nhóm nhu cầu có thể tham dự các khung tương ứng nếu được mở.

**Yêu cầu đầu ra:** Lập hai dòng quyết định: phương án bốn lớp đã kiểm chứng và phương án năm lớp 24/24/24/12/12 có điều kiện. Mỗi dòng nêu năng lực theo phòng, số người phục vụ được theo phân bổ, phần thiếu, tổng tiết trực tiếp và điều kiện trước công bố. Nêu rõ những xác nhận nào còn thiếu, không coi “đủ chuyên môn” là đã nhận phân công.

### Bài 4. Kiểm soát nhu cầu sau công nhận tín chỉ và danh sách chờ

**Đầu vào:** V2 đã được phê duyệt giới hạn 24/24/24/12/12 và có đúng 96 lần đăng ký xác nhận. Tám hồ sơ công nhận tín chỉ đều thuộc lớp 01; ba hồ sơ đã có quyết định hiệu lực, năm hồ sơ còn chờ. Quy tắc bổ sung **giả định riêng bài này** của MH, phiên bản **MH-DK-2027.1**, quy định: chỉ quyết định công nhận hiệu lực mới cho phép kết thúc lần đăng ký tương ứng và giải phóng chỗ; giữ lịch sử; chỉ mời người chờ đủ điều kiện tại thời điểm xác nhận, theo thứ tự W1, W2, W3; không tự chuyển sang lớp khác.

Danh sách chờ cho lớp 01 có:

| Người | Căn cứ học vụ và khả năng tham gia |
|---|---|
| W1 | Khóa 2024, CT-K2024.1 và EQ-2027.1 cho phép học thay; thuộc nhu cầu học lại; đã đạt tiên quyết, không trùng lịch, chấp nhận lời mời đúng hạn |
| W2 | Khóa 2025, CT-K2025.2; kết quả hiện hành chưa đạt tiên quyết; đang chờ phúc khảo, chưa có quyết định thay đổi kết quả |
| W3 | Khóa 2025, CT-K2025.2; đã đạt tiên quyết nhưng lịch lớp 01 trùng với lớp bắt buộc đang đăng ký |

**Yêu cầu đầu ra:** Lập bảng biến động sĩ số lớp 01 và toàn V2 sau khi xử lý công nhận và danh sách chờ; ghi kết quả cho W1/W2/W3 cùng lý do; nêu cách giữ năm hồ sơ còn chờ và hai loại lịch sử không được gộp. Không nâng giới hạn hoặc mặc định W2 đã đỗ sau phúc khảo.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Dùng bốn lớp: 24 người/A/LAB-1 thứ Hai; 24 người/A/LAB-1 thứ Ba; 24 người/B/LAB-1 thứ Năm; 12 người/B/LAB-2 thứ Tư. Ba lớp nhiều nhất chỉ có 72 chỗ nên không đủ 84. A và B mỗi người sáu tiết/tuần; tổng 12 tiết/tuần × 8 = 96 tiết trực tiếp. Năng lực phòng là 24 + 24 + 24 + 18 = 90, còn sáu chỗ kỹ thuật ở lớp LAB-2; cả bốn lớp đều đạt tối thiểu 12. Chỗ kỹ thuật chưa dùng không tự thành giới hạn được phép nhận thêm.
2. **Bài 2:** Chỉ có 7 × 3 = 21 tiết theo lịch đã xác nhận, thiếu một buổi ba tiết ở tuần 13; vì vậy phương án chưa khả thi đã xác nhận cho đủ học phần. Muốn khắc phục cần phòng đúng cấu hình cho 18 người, khoảng giữ phòng kể cả chuẩn bị/thu dọn, người dạy còn khả dụng, lịch người học không xung đột và quyết định chấp thuận lịch thay/bù theo chính sách cơ sở. Chỉ cộng tổng giờ trống ở tuần khác không chứng minh buổi bù thực hiện được.
3. **Bài 3:** Phương án bốn lớp 24/24/24/18 có năng lực 90, phục vụ 90 và thiếu sáu người; cần 4 × 24 = 96 tiết trực tiếp. Có thể trình duyệt phạm vi 90 sau kiểm chứng nhưng không công bố đủ 96. Phương án năm lớp có năng lực kỹ thuật 108, phân bổ phục vụ 96, thiếu 0 nếu các điều kiện được xác nhận; cần 5 × 24 = 120 tiết, tăng 24. Trạng thái hiện tại vẫn có điều kiện vì còn thiếu xác nhận phòng thứ Bảy toàn giai đoạn và cam kết/phân công C ba tiết/tuần. Cả hai phương án đều cần phê duyệt trước công bố; với phương án năm lớp, giới hạn ban đầu có thể đề nghị đúng phân bổ 96, không mặc định công bố 108.
4. **Bài 4:** Ban đầu lớp 01 có 24, toàn V2 có 96. Xử lý ba quyết định công nhận hiệu lực làm lớp 01 còn 21 và toàn V2 còn 93. W1 đủ điều kiện và nhận lời đúng hạn nên sau xác nhận lớp 01 có 22, toàn V2 có 94, còn hai chỗ trống trong giới hạn lớp 01 là 24. W2 chưa được xác nhận do tiên quyết chưa đạt theo kết quả hiệu lực; W3 không được xác nhận vì trùng lịch. Năm hồ sơ còn chờ chưa làm giảm sĩ số. Giữ lịch sử từng lần đăng ký, liên kết quyết định công nhận; với W2 giữ riêng lịch sử lần thi/kết quả/phúc khảo, không biến hồ sơ phúc khảo thành một lần đăng ký được nhận chỗ. Không giảm số lớp hoặc tăng giới hạn chỉ vì biến động này.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng dữ kiện và chính sách giả định của Học viện Minh Hải trong bài. Các câu dưới đây là các tình huống độc lập, không cộng dồn với nhau.

### Đề bài

1. Ở phương án V1 trước sự cố, thêm một sinh viên đủ điều kiện làm nhu cầu tăng lên 97. Có thể kết luận chỉ cần nâng một lớp từ 24 lên 25 không? Cần báo cáo phần thiếu như thế nào?
2. Sau khi mất khung thứ Sáu, chỉ xác nhận được LAB-2 khung thứ Tư và giảng viên B, chưa có C hay khung thứ Bảy. Có thể báo “đủ 96 chỗ, chờ hoàn thiện giấy tờ” không?
3. Ở V2, vì sao chia 24 người thành 18 và 6 không phải lựa chọn hợp lệ mặc định, trong khi 12 và 12 có thể hợp lệ?
4. Nếu tám hồ sơ công nhận tín chỉ chưa có quyết định, có được dùng nhu cầu 88 làm số cơ sở để hủy một lớp trước khi công bố không?
5. Phương án V2 đã có 96 đăng ký được xác nhận theo đúng phân bổ. LAB-2 mất khung thứ Bảy. Có được chuyển 12 người của lớp 05 sang lớp 04 vì tổng số ở LAB-2 chỉ là 24 không?
6. Lớp LAB-2 được duyệt tối đa 18, đã có 17 người; hai người cùng đủ điều kiện đăng ký vào suất cuối. Kết quả đúng về năng lực và trạng thái đăng ký phải là gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Giới hạn người học và sức chứa LAB-1 đều là 24. Phương án hiện tại chỉ phục vụ 96/97 người, thiếu một đường tham gia hợp lệ. Một lớp mới phải đáp ứng quy mô tối thiểu và có đủ giảng viên, phòng, lịch; nếu không thì ghi nhu cầu chưa phục vụ và trình giải pháp, không tự tạo ngoại lệ.
2. Không. Phương án đã xác nhận chỉ đạt 90 chỗ, thiếu sáu. Phần mở thêm phải được ghi là có điều kiện, không công bố như nguồn lực đã có.
3. Quy mô sáu thấp hơn tối thiểu 12 của MH-HV-2027.1. Hai lớp 12 vừa không vượt 18 chỗ sử dụng ở LAB-2, vừa đạt quy mô tối thiểu; nhưng vẫn cần hai khung và hai phần việc đứng lớp.
4. Không coi 88 là số cơ sở đã xác minh chỉ từ hồ sơ đang chờ. Có thể lập kịch bản 88 có điều kiện và nêu thời hạn ra quyết định; kế hoạch cam kết phải thể hiện rủi ro nếu cả 96 người vẫn cần học.
5. Không. Lớp 04 có sức chứa sử dụng 18, không phải 24; chuyển hết sẽ vượt sáu. Nếu giới hạn đã phê duyệt đúng hồ sơ mẫu là 12 thì ngay cả nâng từ 12 lên 18 cũng cần quyết định điều chỉnh hợp lệ. Cần phương án khác đã xác nhận và kiểm tra lịch của người bị ảnh hưởng, không tự hủy chỗ của họ.
6. Chỉ một người được xác nhận vào suất cuối. Người còn lại không được làm tăng sĩ số lên 19; xử lý hết chỗ hoặc danh sách chờ theo chính sách của cơ sở, có kiểm tra điều kiện và lịch tại thời điểm xác nhận.

</details>

## Checklist nghiệm thu

- [ ] Chốt kỳ, cơ sở, tập người học không trùng và thời điểm xác minh nhu cầu.
- [ ] Đối chiếu chương trình áp dụng từng khóa, học phần tương đương và điều kiện học, không dùng chương trình mới nhất cho tất cả.
- [ ] Tách người học lại khỏi người chỉ thi lại; hồ sơ phúc khảo/công nhận còn chờ được thể hiện riêng, không tự thay kết quả hiệu lực.
- [ ] Xác định rõ lớp học phần và nhóm thực hành; mỗi người có đủ thành phần bắt buộc, không nhân đôi nhu cầu.
- [ ] Kiểm chứng sức chứa từ cấu hình thiết bị, giấy phép và điều kiện an toàn cho đúng học phần, không chỉ đếm ghế.
- [ ] Đối chiếu ma trận lớp – người dạy – phòng – khung – tuần, kể cả chuẩn bị, thu dọn và bảo trì; không dùng cùng nguồn lực đồng thời.
- [ ] Tính lại tổng tiết trực tiếp sau chia lớp, kiểm tra chuyên môn, phần việc còn lại và xác nhận của từng giảng viên.
- [ ] Phân biệt chỗ kỹ thuật, số người dự kiến phục vụ và giới hạn đăng ký được phê duyệt; số liệu cộng khớp từng phương án.
- [ ] Ghi phần nhu cầu chưa phục vụ, các xác nhận còn treo, người chịu trách nhiệm và hạn xử lý trước công bố.
- [ ] Bàn giao quy tắc bảo vệ suất cuối, danh sách chờ và kiểm tra điều kiện/trùng lịch tại thời điểm xác nhận theo chính sách cơ sở.
- [ ] Có quyết định đúng thẩm quyền và lịch sử phiên bản khi đổi phòng, đổi giảng viên hoặc điều chỉnh lớp đã có đăng ký; không tự loại người học.
- [ ] Phân quyền hồ sơ chi tiết; báo cáo tổng hợp vẫn đối chiếu được căn cứ phê duyệt mà không phát tán thông tin cá nhân không cần thiết.

## Kết luận

Cân đối giảng viên và phòng chuyên dụng là chứng minh **một cấu hình tổ chức học có thể thực hiện**, không phải làm cho hai cột “nhu cầu” và “khả năng” có tổng bằng nhau.

Một phương án đáng tin cậy phải nối được chương trình theo khóa và nhu cầu đã xác minh với từng lớp/nhóm, giảng viên đủ điều kiện, phòng đúng cấu hình, khung thời gian dùng được và cam kết có hiệu lực. Phần chưa được bảo đảm phải hiện ra như một điều kiện hoặc thiếu hụt cụ thể. Khi chuyển sang đăng ký, cùng giới hạn đó phải tiếp tục được giữ, kể cả lúc tranh suất cuối, xử lý danh sách chờ hay thay đổi nguồn lực.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu căn cứ thật khi phân tích tại một cơ sở cụ thể, không biến số liệu MH giả định thành quy định chung. Phải kiểm tra bản hiệu lực, văn bản sửa đổi/thay thế và quy chế nội bộ áp dụng cho kỳ, khóa liên quan trước khi dùng trong hồ sơ thực tế.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học.** Tra cứu việc tổ chức đào tạo, đăng ký học tập, đánh giá kết quả và công nhận kết quả học tập để xác định nhu cầu nào thực sự cần một lớp học; tìm theo số văn bản tại [cổng Bộ GDĐT](https://moet.gov.vn).
2. **Bộ Giáo dục và Đào tạo, Thông tư 20/2020/TT-BGDĐT quy định chế độ làm việc của giảng viên cơ sở giáo dục đại học.** Tra cứu khối lượng nhiệm vụ, giờ chuẩn và nguyên tắc quy đổi để phân biệt phần việc giảng viên với tiết trực tiếp và khung lịch khả dụng; tìm theo số văn bản tại [cổng Bộ GDĐT](https://moet.gov.vn).
3. **Bộ Giáo dục và Đào tạo, Thông tư 01/2024/TT-BGDĐT ban hành Chuẩn cơ sở giáo dục đại học.** Tra cứu các tiêu chuẩn về giảng viên và cơ sở vật chất làm căn cứ đánh giá nguồn lực cấp cơ sở; vẫn cần kiểm chứng cấu hình và lịch từng phòng chuyên dụng cho phương án lớp cụ thể; tìm theo số văn bản tại [cổng Bộ GDĐT](https://moet.gov.vn).
