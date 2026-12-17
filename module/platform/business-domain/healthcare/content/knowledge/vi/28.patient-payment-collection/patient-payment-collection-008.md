# Ngăn thu trùng khi cổng thanh toán gửi lại thông báo thành công

> **Trọng tâm:** Nhiều lần xuất hiện của thông báo không đồng nghĩa với nhiều khoản tiền đã thu. Bài học phân tích cách ghi nhận một khoản thu đúng một lần theo chứng cứ nghiệp vụ đã được thẩm định, giữ nguyên dấu vết và đưa trường hợp không rõ ràng sang người có thẩm quyền rà soát.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt một thông báo lặp với một khoản thu độc lập; không dùng số lượng thông báo để suy ra doanh thu hoặc số tiền người bệnh đã nộp.
- Xác định chứng cứ nào đã được ghi nhận trước đó, phần tăng thêm hợp lệ và trường hợp phải tạm dừng phân bổ.
- Tính số thu duy nhất, số phân bổ cho nghĩa vụ của người bệnh và số còn thuộc trách nhiệm bên bảo hiểm trong một ca giả lập.
- Viết tiêu chí nghiệm thu cho thông báo lặp, dữ liệu mâu thuẫn, hai khoản thu thực sự khác nhau và dịch vụ đã hủy.
- Chỉ ra quyền xem, quyền xử lý và bằng chứng cần giữ lại khi một quyết định được sửa.

## 1. Bối cảnh và giới hạn

Đây là bài phân tích vận hành trong cơ sở y tế, không phải bài xây dựng tích hợp thanh toán. Tất cả tên, nhãn chứng cứ và số tiền đều giả lập. Các khoản thu, khoản hoàn trong ví dụ là sự kiện lịch sử đã được một quy trình độc lập ngoài phạm vi bài học thẩm định. Người học chỉ phân loại và tính toán trên bảng dữ liệu có sẵn, không thực hiện giao dịch.

Bài không trình bày cấu trúc thông báo, giao diện kỹ thuật, cách thu nhận hoặc phát lại thông báo, cách kết nối cổng thanh toán hay thao tác với thông tin xác thực. Các quy tắc dưới đây là thỏa thuận của mô hình học tập, không thay thế quy định viện phí, bảo hiểm, kế toán hoặc tư vấn tài chính, pháp lý tại một đơn vị thực tế. Không có nội dung chẩn đoán hoặc điều trị.

## 2. Đúng đối tượng trước khi xét “trùng”

### 2.1. Các đối tượng không được đánh đồng

| Đối tượng | Ý nghĩa trong bài | Không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Danh tính hành chính đang được cơ sở quản lý | Một hồ sơ chỉ có một khoản thu trong suốt quá trình sử dụng dịch vụ |
| Lịch hẹn | Kế hoạch tiếp nhận người bệnh | Có lịch hẹn nghĩa là đã nộp tiền hoặc đã có lượt khám |
| Lượt khám | Phạm vi hoạt động vận hành đã mở theo quy trình | Mọi khoản tiền cùng người bệnh đều thuộc lượt này |
| Chỉ định dịch vụ | Dịch vụ được ghi nhận để theo dõi thực hiện và nghĩa vụ thanh toán | Có thông báo thu là dịch vụ đã được thực hiện |
| Kết quả | Sản phẩm đầu ra có quản lý phiên bản riêng | Điều chỉnh kết quả tự động tạo hoặc xóa khoản thu |
| Nghĩa vụ thanh toán | Phần chi phí được phân cho từng bên trong phương án đã duyệt | Người bệnh luôn phải nộp toàn bộ chi phí của lượt |
| Chứng cứ khoản thu | Bằng chứng về một khoản tiền lịch sử đã được thẩm định độc lập | Mỗi lần thấy lại chứng cứ là một lần thu mới |
| Ghi nhận thu và phân bổ | Quyết định đưa khoản thu vào theo dõi và gắn với nghĩa vụ phù hợp | Nhận biết khoản tiền đã tồn tại đồng nghĩa đã xác định được nơi phân bổ |

Ngăn thu trùng ở bài này là ngăn **ghi tăng thêm khoản thu hoặc phân bổ thêm nghĩa vụ từ cùng một khoản tiền lịch sử**, không phải khẳng định mọi khoản thu giống nhau đều là bản sao.

### 2.2. Ba câu hỏi nghiệp vụ phải tách riêng

1. **Khoản tiền nào đã được thẩm định là có thật trong bộ dữ liệu học tập?**
2. **Khoản tiền ấy đã được ghi nhận vào sổ theo dõi của cơ sở hay chưa?**
3. **Khoản đã ghi nhận được phép phân bổ cho nghĩa vụ nào, của bên nào?**

Một chứng cứ có thể đã đủ cơ sở ghi nhận là khoản thu duy nhất nhưng chưa đủ cơ sở phân bổ cho lượt khám cụ thể. Trong tình huống đó, không ép phân bổ chỉ để đóng lượt khám. Cũng không xóa dấu vết khoản tiền vì còn vướng việc gắn nghĩa vụ.

## 3. Nền tảng quyết định: cùng khoản thu hay chỉ giống bề ngoài?

### 3.1. Danh tính khoản thu được thẩm định, không phải dấu hiệu gần giống

Trong mô hình này, kết luận “cùng khoản thu” chỉ được dùng khi hồ sơ thẩm định độc lập đã xác nhận các lần xuất hiện cùng quy về một khoản thu lịch sử. Các nhãn như **Chứng cứ A** và **Chứng cứ B** trong ví dụ chỉ là tên gọi để đọc bảng, không phải định dạng trao đổi dữ liệu hay hướng dẫn thiết kế thông báo.

Không tự kết luận trùng chỉ vì hai dòng có cùng:

- Người bệnh, số tiền hoặc lượt khám.
- Ngày ghi nhận, tên người nộp hay lời mô tả.
- Kênh thanh toán hoặc trạng thái hiển thị “thành công”.

Các thuộc tính giống nhau có thể xuất hiện ở hai khoản thu thật sự độc lập. Ngược lại, hai dòng mô tả khác nhau có thể đã được hồ sơ thẩm định xác nhận là cùng một khoản thu. Khi danh tính chưa được làm rõ, kết luận đúng là **chờ rà soát**, không phải tự chọn một dòng để bỏ hoặc tự cộng cả hai vào nghĩa vụ.

### 3.2. Những điều phải giữ đúng

- Mỗi khoản thu duy nhất được ghi nhận tăng tổng thu một lần.
- Lần xuất hiện lặp vẫn được lưu như một lần quan sát, nhưng tác động tăng thu và tăng phân bổ của lần lặp bằng không.
- Ghi nhận đã tồn tại phải được nhận biết cả khi công việc trước đó đã hoàn thành và người xử lý hiện tại là người khác.
- Một khoản thu không được phân bổ toàn bộ cho hai lượt khám hoặc hai hồ sơ chỉ vì chứng cứ được nhìn thấy ở hai nơi.
- Một yêu cầu hủy, một khoản hoàn và một bản sửa phân bổ là các sự kiện khác với việc nhìn thấy lại chứng cứ thu cũ.
- Dữ liệu mâu thuẫn không được ghi đè số tiền, người bệnh hoặc nghĩa vụ đã được duyệt một cách âm thầm.
- Kết luận chống ghi nhận trùng không tự xác nhận một dịch vụ đã thực hiện, một kết quả đã hợp lệ hay một quyền lợi bảo hiểm đã được chấp thuận.

Hai nhân viên cùng xem một chứng cứ cũng phải đi đến một kết quả nghiệp vụ cuối cùng: chỉ có một ghi nhận tăng thu được chấp nhận. Bài học chỉ yêu cầu tính nhất quán của kết quả, không chỉ dẫn cơ chế kỹ thuật để tạo ra kết quả đó.

## 4. Trạng thái nghiệp vụ và trách nhiệm xử lý

### 4.1. Trạng thái cần nhìn thấy

| Trạng thái của hồ sơ xử lý | Ý nghĩa | Tác động được phép trong bài |
|---|---|---|
| Chờ rà soát | Chưa xác định chắc danh tính, liên kết hoặc có mâu thuẫn | Giữ bằng chứng; không tự tăng phân bổ hoặc đóng nghĩa vụ |
| Khoản thu duy nhất đã ghi nhận | Khoản tiền đã có một ghi nhận được chấp nhận | Giữ một số thu duy nhất; xem tiếp tình trạng phân bổ |
| Lần xuất hiện lặp đã liên kết | Chứng cứ đã quy về khoản thu có trước | Không cộng lại; dẫn chiếu về ghi nhận gốc |
| Đã phân bổ | Một phần hoặc toàn bộ khoản thu đã gắn với nghĩa vụ đã duyệt | Chỉ giảm số còn phải thanh toán của nghĩa vụ tương ứng |
| Đã điều chỉnh có phê duyệt | Quyết định cũ đã được sửa theo một hồ sơ riêng | Giữ quyết định trước, lý do sửa, người duyệt và kết quả sau sửa |

“Lần xuất hiện lặp” là kết luận đối với lần quan sát, không phải một khoản thu mới có số tiền bằng không. Phải còn thấy khoản thu gốc và tổng số tiền của nó ở nơi phù hợp.

“Đã ghi nhận” cũng không có nghĩa toàn bộ tiền đã được phân bổ. Khi xác nhận được khoản thu nhưng chưa xác nhận đúng lượt khám, màn hình nghiệp vụ cần phân biệt rõ **tiền đã ghi nhận** và **tiền còn chờ phân bổ**.

### 4.2. Phân quyền theo công việc

| Vai trò giả lập | Cần xem | Được làm | Không tự làm |
|---|---|---|---|
| Nhân viên thu ngân | Nhận diện hành chính tối thiểu, lượt khám, nghĩa vụ, tình trạng khoản thu | Xem một khoản đã được ghi nhận hay chưa; chuyển hồ sơ mâu thuẫn | Thay đổi chứng cứ gốc, chuyển nghĩa vụ bảo hiểm sang người bệnh |
| Nhân viên đối soát | Các chứng cứ và liên kết cần cho vụ việc được giao | So sánh với kết luận thẩm định, đề xuất xử lý | Xóa lần xuất hiện lặp để “làm sạch” lịch sử |
| Người duyệt điều chỉnh | Quyết định trước, lý do sửa, tác động phân bổ | Duyệt hoặc từ chối phương án điều chỉnh trong thẩm quyền | Sửa khoản thu mà không lưu quyết định và lý do |
| Người phụ trách quyền lợi | Phần nghĩa vụ và căn cứ phân chia đã được phép xem | Làm rõ bên chịu chi phí theo quy trình riêng | Coi mọi thông báo thành công là bằng chứng bảo hiểm đã thanh toán |
| Người kiểm tra | Hồ sơ vụ việc trong phạm vi được cấp | Đọc và đối chiếu dấu vết | Thao tác thu, hoàn hoặc thay đổi phân bổ |

Không cần mở kết quả chuyên môn chỉ để xác định hai lần quan sát có cùng khoản thu hay không. Bảng phục vụ rà soát chỉ hiển thị thông tin cần cho công việc và được che bớt khi vai trò không cần xem.

## 5. Luồng xử lý ở góc nhìn nghiệp vụ

Một hồ sơ quan sát đi qua các câu hỏi sau:

1. **Phạm vi đã rõ chưa?** Xác định cơ sở quản lý, hồ sơ hành chính, lượt khám và nghĩa vụ đang được xem. Thiếu liên kết thì chờ rà soát, không đoán theo tên người bệnh.
2. **Kết luận thẩm định độc lập xác định điều gì?** Chỉ sử dụng chứng cứ lịch sử đã được chấp nhận trong bộ dữ liệu. Nhãn “thành công” đơn lẻ không thay thế kết luận ấy.
3. **Khoản thu này đã được ghi nhận chưa?** Nếu có, liên kết lần quan sát với khoản đã tồn tại và không tạo tác động tăng thu mới.
4. **Nếu là khoản thu duy nhất chưa ghi nhận, thông tin có nhất quán không?** Chỉ ghi nhận theo kết luận được phép. Nếu chứng cứ cho biết tiền có thật nhưng liên kết nghĩa vụ chưa rõ, giữ phần chờ phân bổ và mở hồ sơ rà soát.
5. **Nghĩa vụ còn hiệu lực và thuộc bên nào?** Phân bổ theo phương án đã duyệt, không theo mong muốn đóng hồ sơ cho nhanh.
6. **Có thay đổi độc lập nào không?** Hủy dịch vụ, hoàn tiền hoặc sửa phân bổ được xem bằng hồ sơ riêng. Một lần quan sát lặp không thay thế các quyết định này.
7. **Kết quả có giải thích được không?** Người xử lý sau phải thấy lần quan sát, khoản thu duy nhất, phần phân bổ, hồ sơ rà soát và quyết định điều chỉnh liên quan.

Có thể viết kết luận nghiệp vụ bằng câu: “Lần quan sát này đã được liên kết với Chứng cứ A, vốn đã được ghi nhận; tổng thu và phân bổ không tăng thêm.” Câu đó rõ hơn “đã xử lý thành công”, vì nó cho biết chính xác điều gì có và không có thay đổi.

Sơ đồ dưới chỉ diễn tả quyết định trên hồ sơ học tập có sẵn, không mô tả cách cổng thanh toán hoạt động hoặc cách tạo chứng cứ:

```mermaid
flowchart TD
    A["Đọc bảng chứng cứ lịch sử giả lập"] --> B{"Danh tính đã được thẩm định rõ và thông tin nhất quán?"}
    B -->|Chưa| C["Giữ dấu vết và chuyển rà soát phần chưa rõ"]
    B -->|Rồi| D{"Khoản thu đã được ghi nhận?"}
    D -->|Rồi| E["Liên kết lần quan sát với khoản cũ; không tăng thu hoặc phân bổ"]
    D -->|Chưa| F["Ghi nhận một khoản thu duy nhất theo kết luận đã duyệt"]
    F --> G{"Đã đủ căn cứ phân bổ cho nghĩa vụ cụ thể?"}
    G -->|Đủ| H["Phân bổ theo phương án được duyệt cho đúng bên"]
    G -->|Chưa đủ| I["Giữ một khoản chờ phân bổ và giao việc rà soát"]
    C --> J["Lập kết luận có thể kiểm tra và giới hạn quyền xem"]
    E --> J
    H --> J
    I --> J
```

Nếu khoản cũ còn chờ phân bổ, việc nhìn thấy lại nó không phải căn cứ phân bổ mới; việc giải quyết phần chờ đó thuộc hồ sơ rà soát riêng. Đối chiếu khái niệm thông báo trạng thái với đối chiếu khoản tiền tại mục *Boundaries and Relationships* của [HL7 FHIR R4 PaymentNotice](https://hl7.org/fhir/R4/paymentnotice.html); quy tắc tính đúng một lần trong sơ đồ là yêu cầu của mô hình học tập này.

## 6. Sản phẩm mẫu: năm lần quan sát, hai khoản thu

### 6.1. Dữ kiện chốt trước khi làm bài

Cơ sở giả lập **An Bình Mô Phỏng** có:

- Người bệnh **NB-MP-01**, hồ sơ hành chính **HS-MP-01**.
- Lịch hẹn **LH-MP-01** và lượt khám **LK-MP-01** là hai đối tượng riêng.
- Chỉ định **CD-MP-01** tạo phạm vi theo dõi chi phí; bài không cần đọc nội dung chuyên môn hoặc kết quả.
- Tổng nghĩa vụ đã được duyệt: **1.500.000 đồng**, gồm người bệnh **600.000 đồng** và bên bảo hiểm giả lập **900.000 đồng**.
- Trước tập dữ liệu mới, cơ sở đã ghi nhận **Chứng cứ A: 400.000 đồng**, phân bổ đúng cho phần người bệnh của LK-MP-01.
- **Chứng cứ B: 200.000 đồng** là một khoản thu lịch sử khác đã được thẩm định độc lập nhưng chưa được ghi nhận trong sổ theo dõi ban đầu.
- Không có khoản hoàn hoặc điều chỉnh nghĩa vụ trong ca chính.

Hồ sơ thẩm định xác nhận A và B là hai khoản thu độc lập, cùng thuộc phần người bệnh của lượt khám trên. Không yêu cầu người học suy luận danh tính khoản thu từ số tiền hoặc thứ tự dòng.

### 6.2. Bảng học tập

Bảng dưới là kết quả tổng hợp dữ liệu giả lập đã được thẩm định, không phải nội dung thông báo hay mẫu dữ liệu để gửi cho hệ thống nào.

| Lần quan sát trong tập bài | Kết luận danh tính đã có | Số tiền của khoản thu lịch sử | Kết quả nghiệp vụ mong đợi |
|---|---|---:|---|
| 1 | Cùng khoản thu A đã ghi nhận trước | 400.000 | Liên kết về A; tăng thu thêm 0 |
| 2 | Khoản thu B, độc lập với A | 200.000 | Ghi nhận B một lần; tăng thu thêm 200.000 |
| 3 | Cùng khoản thu A | 400.000 | Liên kết về A; tăng thu thêm 0 |
| 4 | Cùng khoản thu B | 200.000 | Liên kết về B; không tăng thêm sau khi B đã được chấp nhận |
| 5 | Cùng khoản thu A | 400.000 | Liên kết về A; tăng thu thêm 0 |

Thứ tự dòng chỉ giúp đọc tình huống. Nếu lượt xử lý khác đi, tên lần quan sát được chọn làm bằng chứng cho lần ghi nhận đầu của B có thể khác, nhưng kết quả cuối cùng vẫn chỉ có A và B.

### 6.3. Tự đối chiếu số liệu

- Tổng số lần quan sát: **5**.
- Số khoản thu lịch sử duy nhất: **2**.
- Tổng tiền thu duy nhất cuối ca: **400.000 + 200.000 = 600.000 đồng**.
- Phần đã có trước tập dữ liệu: **400.000 đồng**.
- Phần tăng thêm hợp lệ khi xử lý cả tập: **200.000 đồng**, không phải 600.000 đồng.
- Phần người bệnh đã được phân bổ cuối ca: **600.000 đồng**.
- Người bệnh còn phải thanh toán theo nghĩa vụ đã duyệt: **600.000 − 600.000 = 0 đồng**.
- Phần bảo hiểm chưa có chứng cứ thanh toán trong ca: **900.000 đồng**; giữ riêng trạng thái theo dõi của bên bảo hiểm.

Nếu cộng cả năm dòng sẽ ra **1.600.000 đồng**, cao hơn số thu duy nhất **1.000.000 đồng**. Đó là cộng số lần quan sát thành tiền thu, không phải kết quả được chấp nhận.

Không được đánh dấu toàn bộ lượt khám “mọi bên đã hoàn tất thanh toán” chỉ vì phần người bệnh đã đủ. Không được chuyển 900.000 đồng của bên bảo hiểm sang người bệnh để làm khớp số liệu.

### 6.4. Bằng chứng nghiệm thu cho ca chính

Một kết quả đạt phải cho thấy đồng thời:

- A vẫn là một khoản 400.000 đồng duy nhất, không bị đổi thành ba khoản.
- B là một khoản 200.000 đồng duy nhất, không bị đổi thành hai khoản.
- Cả năm lần quan sát vẫn truy ra được kết luận đã xử lý của mình.
- Không phát sinh thêm chứng từ thu độc lập từ các lần quan sát lặp.
- Tổng phân bổ cho phần người bệnh không vượt quá 600.000 đồng trong ca này.
- Số đã ghi nhận trước và số tăng thêm được trình bày riêng.
- Vai trò thu ngân không phải mở kết quả chuyên môn để thực hiện việc rà soát.
- Không có giao dịch, yêu cầu thu mới hay yêu cầu hoàn mới được tạo từ bài tập.

### 6.5. Sản phẩm bàn giao và lý do thiết kế

Sau khi đọc bảng đã thẩm định, người phân tích lập bản kết luận nghiệp vụ sau; đây là báo cáo học tập, không phải chứng từ để thực hiện thanh toán:

| Phần bàn giao | Kết luận hoàn chỉnh của ca chính |
|---|---|
| Phạm vi | HS-MP-01, LK-MP-01; phân bổ vào phần nghĩa vụ người bệnh đã duyệt, không vào lịch hẹn LH-MP-01 |
| Khoản A | Một khoản 400.000 đồng đã ghi nhận trước; lần quan sát 1, 3, 5 cùng dẫn về A; tăng thêm 0 đồng |
| Khoản B | Một khoản 200.000 đồng được bổ sung vào sổ theo dõi; lần quan sát 2, 4 cùng dẫn về B; tổng tăng thêm 200.000 đồng |
| Kết quả phân bổ | Người bệnh đã đủ 600.000 đồng, còn 0 đồng; bảo hiểm còn 900.000 đồng chưa có chứng cứ thanh toán |
| Tính toàn vẹn | Giữ đủ 5 lần quan sát và kết luận liên kết, không thêm khoản tiền độc lập từ lần lặp |
| Phạm vi quyền | Thu ngân xem thông tin hành chính tối thiểu, nghĩa vụ và tình trạng thu; người kiểm tra đọc kết luận và căn cứ trong vụ việc được giao, không xem nội dung kết quả chuyên môn |
| Bàn giao | Lưu người lập, phạm vi rà soát, căn cứ thẩm định và kết luận; nếu điều chỉnh về sau phải liên kết quyết định trước, lý do, người duyệt và kết quả sau sửa |

Ba lựa chọn thiết kế quyết định chất lượng của sản phẩm:

1. **Tách số lần quan sát khỏi khoản thu duy nhất:** giữ 5 lần quan sát nhưng chỉ 2 khoản, vì xóa dòng sẽ mất dấu vết còn cộng theo dòng sẽ tăng thu sai.
2. **Tách số có trước khỏi số tăng thêm:** trình bày 400.000 đồng đã có và 200.000 đồng mới ghi nhận trong tập, vì tổng cuối 600.000 đồng không có nghĩa cả 600.000 đồng đều là biến động mới.
3. **Tách phân bổ của từng bên và quyền xem:** kết luận riêng người bệnh/bảo hiểm và không mở kết quả chuyên môn, vì đủ phần người bệnh không chứng minh bên bảo hiểm đã trả hoặc tạo nhu cầu đọc dữ liệu chuyên môn.

Việc phân biệt số tiền thu với phần tiền được gắn vào các nghĩa vụ tham khảo ở mức khái niệm từ *Scope and Usage* của [HL7 FHIR R4 PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html). Bảng bàn giao trên là sản phẩm thiết kế của ca giả lập, không phải mẫu triển khai tài nguyên FHIR.

### 6.6. Nhánh ngoại lệ của sản phẩm mẫu

Giả sử riêng bản tổng hợp của lần quan sát 4 có nội dung mâu thuẫn với kết luận đã duyệt về B. Khi đó, giữ bản ghi A 400.000 đồng và B 200.000 đồng đã được chấp nhận từ căn cứ rõ ràng; chuyển phần mâu thuẫn của lần 4 sang đối soát, không ghi đè B hoặc tạo khoản thu thứ ba. Hồ sơ bàn giao cần nêu điểm không khớp, tham chiếu B, tác động tăng thu/phân bổ đang tạm dừng và vai trò người duyệt điều chỉnh. Trạng thái rà soát của lần 4 phải hiện rõ, nên chưa thể tuyên bố cả 5 lần đều đã khép lại dù tổng tiền không đổi; quyết định sửa về sau phải có lý do và dấu vết riêng.

## 7. Các nhánh cần thiết kế riêng

Các nhánh dưới đây độc lập với nhau và với ca chính. Không cộng tiền giữa các nhánh.

### 7.1. Hai khoản thu thật sự khác nhau nhưng giống số tiền

Một hồ sơ khác có nghĩa vụ người bệnh 600.000 đồng. Hồ sơ thẩm định xác nhận **Chứng cứ C: 600.000 đồng** và **Chứng cứ D: 600.000 đồng** là hai khoản thu lịch sử độc lập.

Kết luận đúng:

- Tổng tiền thu duy nhất là **1.200.000 đồng**, không phải 600.000 đồng.
- Trong dữ kiện của nhánh này, chỉ có căn cứ phân bổ **600.000 đồng** cho nghĩa vụ đang xem.
- **600.000 đồng còn lại** được theo dõi chờ rà soát phương án xử lý, không bị xóa, không tự chuyển cho lượt khác và không tự hoàn.
- Cơ sở cần phân biệt “lặp thông báo của cùng khoản tiền” với “hai khoản tiền thực sự đã phát sinh”.

Ngăn thu trùng không được biến thành giấu đi một khoản người bệnh đã nộp.

### 7.2. Một nhãn chứng cứ đi kèm thông tin mâu thuẫn

Một dòng tổng hợp được gắn nhãn cùng khoản thu đã ghi nhận, nhưng thông tin liên quan không khớp với hồ sơ đã duyệt.

Kết luận đúng là chờ rà soát phần mâu thuẫn. Không chọn số lớn hơn, số mới nhìn thấy hơn hoặc thông tin thuận tiện hơn để ghi đè. Khoản đã được chấp nhận trước đó vẫn có lịch sử của nó; nếu phải sửa, cần một quyết định điều chỉnh riêng có lý do và người duyệt.

Một hồ sơ được chuyển rà soát phải nêu được điểm không khớp, khoản ghi nhận đang tồn tại, tác động đang tạm dừng và vai trò chịu trách nhiệm quyết định. “Có lỗi” là mô tả chưa đủ để bàn giao.

### 7.3. Chưa rõ thuộc lượt khám nào

Hồ sơ thẩm định xác nhận một khoản thu duy nhất, nhưng liên kết đến lượt khám chưa đủ rõ. Không gán vào lượt mở gần nhất, không dựa vào tên giống nhau và không nhân bản khoản thu cho cả hai lượt.

Cần giữ khoản tiền đã được xác nhận trong trạng thái chờ phân bổ của mô hình và mở việc rà soát liên kết. Chỉ phân bổ khi đã có quyết định hợp lệ. Những lần xuất hiện lặp của cùng khoản ấy không tạo thêm tiền chờ phân bổ.

### 7.4. Đặt trùng lịch hoặc gộp hồ sơ trùng

Hai lịch hẹn trùng nhau không tạo thành hai nghĩa vụ độc lập chỉ vì có hai dòng lịch. Hai hồ sơ người bệnh sau khi được gộp theo quyết định có người duyệt cũng không biến một khoản thu thành hai khoản.

Khi liên kết hành chính thay đổi:

- Giữ tham chiếu về hồ sơ, lịch hẹn và lượt khám trước khi điều chỉnh.
- Xem lại nơi phân bổ trên cơ sở quyết định đã được duyệt.
- Không dùng việc nhìn thấy lại chứng cứ thu làm lệnh gộp hồ sơ hoặc chuyển tiền.
- Không tự động kết luận hai người cùng tên là một người.

### 7.5. Dịch vụ đã hủy và đã có khoản hoàn lịch sử

Một nhánh độc lập có nghĩa vụ người bệnh ban đầu 600.000 đồng. Hồ sơ hủy đã duyệt giảm nghĩa vụ còn **400.000 đồng**. Hồ sơ thẩm định độc lập xác nhận đã thu **600.000 đồng** và đã hoàn **200.000 đồng**.

Kết quả mô hình:

| Đại lượng | Giá trị |
|---|---:|
| Thu duy nhất lịch sử | 600.000 đồng |
| Hoàn duy nhất lịch sử | 200.000 đồng |
| Thu ròng lịch sử | 400.000 đồng |
| Nghĩa vụ người bệnh sau hủy đã duyệt | 400.000 đồng |
| Phân bổ ròng hợp lệ trong nhánh | 400.000 đồng |
| Còn phải thanh toán trong nhánh | 0 đồng |

Khi chứng cứ thu 600.000 đồng được nhìn thấy lại, không tăng thu lên 1.200.000 đồng, không xóa khoản hoàn và không phục hồi dịch vụ đã hủy. Việc điều chỉnh nghĩa vụ và việc hoàn tiền là hai hồ sơ riêng; không lấy một hồ sơ thay cho hồ sơ còn lại.

Bảng này chỉ kiểm tra tính nhất quán của các sự kiện lịch sử giả lập, không hướng dẫn tạo giao dịch hoàn.

### 7.6. Kết quả dịch vụ được điều chỉnh có lưu vết

Một phiên bản kết quả mới không tự cho phép thu thêm, hoàn tiền hoặc xóa khoản thu. Nếu thay đổi chuyên môn dẫn đến một quyết định nghiệp vụ về chi phí, quyết định đó phải được xét trong luồng riêng với thẩm quyền phù hợp.

Bộ phận thu tiền chỉ cần tham chiếu quyết định hành chính liên quan đến nghĩa vụ khi được phép, không cần xem chi tiết kết quả để xác định một chứng cứ thu có bị tính lại hay không.

## 8. Tiêu chí nghiệm thu dạng dữ liệu

Không tiêu chí nào dưới đây yêu cầu gửi thông báo, gọi cổng thanh toán hoặc tạo giao dịch. Người học chỉ đọc bộ dữ liệu học tập và đối chiếu báo cáo kết quả.

| Mã | Dữ kiện giả lập đã cho | Kết quả chấp nhận |
|---|---|---|
| NT-01 | Ba lần quan sát đã được xác nhận cùng khoản A; A đã ghi nhận | Một khoản A; phần tăng thu mới bằng 0; cả ba lần vẫn có liên kết |
| NT-02 | Hai lần quan sát cùng B; B chưa ghi nhận trước tập | Một khoản B; tổng tăng thêm của cả tập bằng giá trị B |
| NT-03 | A đã ghi nhận ở lần xử lý trước, lần này người khác xem lại | Vẫn một khoản A; không phụ thuộc việc đổi người xử lý |
| NT-04 | C và D có cùng số tiền nhưng được xác nhận là hai khoản độc lập | Giữ hai khoản; phân bổ hoặc chờ rà soát theo nghĩa vụ, không tự loại một khoản |
| NT-05 | Danh tính khoản tiền chưa được kết luận rõ | Có hồ sơ chờ rà soát; không tự cộng vào nghĩa vụ hoặc bỏ mất dấu vết |
| NT-06 | Khoản thu duy nhất đã rõ nhưng lượt khám chưa rõ | Một khoản tiền được theo dõi, chưa phân bổ cho lượt chưa xác định |
| NT-07 | Thông tin mới mâu thuẫn với ghi nhận đã duyệt | Giữ quyết định cũ và mở rà soát; không ghi đè âm thầm |
| NT-08 | Dịch vụ đã hủy, khoản hoàn lịch sử đã được xác nhận | Lần quan sát thu lặp không thay đổi hủy, hoàn hoặc thu ròng |
| NT-09 | Người bệnh đã đủ phần chịu, bảo hiểm chưa có chứng cứ thanh toán | Hoàn tất phần người bệnh; không kết luận bảo hiểm đã trả |
| NT-10 | Một khoản bị xem đồng thời bởi hai nhân viên | Kết quả cuối cùng chỉ có một ghi nhận tăng thu, một tổng phân bổ hợp lệ |
| NT-11 | Hồ sơ người bệnh được gộp theo quyết định có duyệt | Giữ nguồn gốc liên kết cũ và một khoản thu duy nhất |
| NT-12 | Nhân viên chỉ có quyền xem nghĩa vụ và tình trạng thu | Xem được phần cần thiết; không thấy nội dung kết quả hoặc sửa chứng cứ gốc |

Khi đối chiếu, không chỉ kiểm tra tổng tiền cuối. Một tổng tiền đúng nhưng không truy ra được lần quan sát nào liên kết với khoản nào vẫn chưa đủ để giải thích tranh chấp hoặc bàn giao công việc.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao nguy hiểm cho vận hành | Cách diễn đạt yêu cầu tốt hơn |
|---|---|---|
| “Thông báo thành công nào cũng cộng tiền” | Cộng lặp khoản thu và làm sai số còn phải nộp | Chỉ tăng thu một lần cho mỗi khoản thu duy nhất đã được thẩm định |
| “Cùng tiền, cùng người thì bỏ một dòng” | Có thể che mất khoản thu độc lập | Chỉ kết luận trùng theo danh tính đã được xác nhận; chưa rõ thì rà soát |
| “Bỏ hết dòng lặp cho báo cáo gọn” | Mất dấu vết vì sao số lần quan sát khác số khoản thu | Giữ lịch sử quan sát, trình bày riêng với số khoản thu duy nhất |
| “Đã có tiền là đóng lượt khám” | Có thể sai bên chịu chi phí hoặc còn nghĩa vụ khác | Kiểm tra phân bổ theo từng nghĩa vụ và từng bên |
| “Chuyển sang hồ sơ đúng là xong” | Mất liên kết trước sửa và khó giải thích về sau | Lưu quyết định điều chỉnh, nguồn gốc cũ, liên kết mới và người duyệt |
| “Dòng mới hơn thay dòng cũ” | Mâu thuẫn bị che và quyết định cũ bị mất | Tạm dừng tác động của phần mâu thuẫn; sửa bằng quyết định có lưu vết |
| “Thu dư thì tự hoàn cho nhanh” | Lẫn phát hiện chênh lệch với quyền quyết định và thực hiện hoàn | Theo dõi khoản chờ xử lý; tách đề xuất, phê duyệt và hồ sơ hoàn |

## Bài thực hành

Các bài dưới độc lập, không cộng tiền giữa các bài. Tất cả chứng cứ đều là nhãn đọc bảng của bộ dữ liệu giả lập đã được thẩm định; không có bước tạo, gửi hay kiểm thử thông báo thanh toán.

### Bài 1. Tách số có trước và số tăng thêm

Một lượt khám giả lập có tổng nghĩa vụ đã duyệt 900.000 đồng: người bệnh 300.000 đồng, bảo hiểm 600.000 đồng. Trước tập dữ liệu, **Chứng cứ E: 100.000 đồng** đã được ghi nhận và phân bổ cho người bệnh.

Bộ dữ liệu học tập có bốn lần quan sát: E, F, E, F. Hồ sơ thẩm định xác nhận F là khoản thu lịch sử độc lập **200.000 đồng**, thuộc cùng phần người bệnh và chưa ghi nhận trước đó. Không có khoản hoàn, hủy hoặc điều chỉnh.

Hãy xác định:

1. Có bao nhiêu lần quan sát và bao nhiêu khoản thu duy nhất?
2. Tổng thu duy nhất cuối ca và phần tăng thêm từ tập dữ liệu là bao nhiêu?
3. Phần người bệnh còn phải thanh toán là bao nhiêu? Có thể kết luận bảo hiểm đã trả không?
4. Nếu xuất hiện thêm một dòng có cùng số tiền với F nhưng chưa rõ danh tính khoản thu, có được tự bỏ hoặc tự cộng không?
5. Cần giữ những dấu vết nào để nhân viên khác kiểm tra kết luận?

### Bài 2. Hai khoản bằng tiền nhưng không trùng

Một lượt khám khác có nghĩa vụ đã duyệt: người bệnh 250.000 đồng và bảo hiểm 300.000 đồng. Sổ ban đầu chưa ghi nhận khoản thu nào. Hồ sơ thẩm định xác nhận G và H là **hai khoản thu lịch sử độc lập**, mỗi khoản 250.000 đồng; bảng học tập có 5 lần quan sát, gồm G xuất hiện 3 lần và H xuất hiện 2 lần. Phương án đã duyệt chỉ phân bổ G vào nghĩa vụ người bệnh; H chờ rà soát phương án xử lý. Chưa có khoản hoàn hay chứng cứ bảo hiểm đã trả.

**Đầu ra:** lập bảng có số lần quan sát, số khoản thu duy nhất, tổng thu, phần phân bổ của người bệnh, phần chờ xử lý và nghĩa vụ bảo hiểm chưa thanh toán. Viết hai tiêu chí nghiệm thu: không loại H chỉ vì cùng số tiền với G và không tự hoàn/chuyển phần chờ xử lý.

### Bài 3. Khoản thu đã rõ nhưng lượt khám chưa rõ

Hồ sơ thẩm định xác nhận J là một khoản thu lịch sử duy nhất 180.000 đồng, chưa ghi nhận trong sổ ban đầu. Bảng có 3 lần quan sát cùng J. Hồ sơ người bệnh có hai lượt khám giả lập đang mở, nhưng chưa có căn cứ chọn lượt nào để phân bổ; thu ngân đề xuất chọn lượt mở gần nhất. Thu ngân chỉ được xem thông tin hành chính tối thiểu và tình trạng nghĩa vụ; nhân viên đối soát nhận việc làm rõ liên kết, người duyệt có thẩm quyền chấp thuận phương án phân bổ.

**Đầu ra:** xác định tiền ghi nhận và tiền chờ phân bổ; bác bỏ hoặc chấp thuận đề xuất kèm lý do. Viết nội dung bàn giao cho đối soát, chỉ rõ điều chưa biết và tác động đang tạm dừng; thêm hai tiêu chí nghiệm thu về lần quan sát lặp và quyền xem, không tự sáng tác kết luận liên kết lượt khám.

### Bài 4. Tổng hợp hủy dịch vụ, hoàn lịch sử và sửa liên kết

Một lượt khám có nghĩa vụ người bệnh ban đầu 450.000 đồng. Quyết định hủy đã duyệt giảm nghĩa vụ còn 300.000 đồng. Sổ ban đầu đã ghi nhận đầy đủ khoản thu lịch sử K 450.000 đồng và khoản hoàn lịch sử L 150.000 đồng; cả hai đã được thẩm định độc lập, phân bổ ròng 300.000 đồng. Bộ hồ sơ rà soát có 4 lần quan sát cùng K và 2 lần cùng L. Có thêm quyết định gộp hồ sơ hành chính đã được duyệt, còn tham chiếu hồ sơ cũ; một kết quả dịch vụ có phiên bản mới nhưng chưa có quyết định thay đổi nghĩa vụ. Không có nghĩa vụ bảo hiểm trong bài này.

**Đầu ra:** lập bảng thu duy nhất, hoàn duy nhất, thu ròng, biến động tăng thêm từ tập và số còn phải thanh toán. Viết bốn tiêu chí nghiệm thu tương ứng: quan sát thu lặp, quan sát hoàn lặp, gộp hồ sơ và phiên bản kết quả mới. Xác định thông tin tối thiểu thu ngân cần xem và thông tin không cần mở; không đề xuất thực hiện khoản hoàn mới.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

- Có **4 lần quan sát**, quy về **2 khoản thu duy nhất** E và F.
- Tổng thu duy nhất cuối ca: **100.000 + 200.000 = 300.000 đồng**.
- Phần tăng thêm hợp lệ: **200.000 đồng**, vì E đã có trước.
- Người bệnh còn **0 đồng** theo dữ kiện; **600.000 đồng của bảo hiểm** vẫn được theo dõi riêng, chưa có căn cứ kết luận đã thanh toán.
- Dòng mới chỉ giống F về số tiền phải chuyển rà soát danh tính; không tự loại bỏ và không tự tăng phân bổ.
- Giữ các lần quan sát, kết luận quy về E hoặc F, ghi nhận gốc, phân bổ cho nghĩa vụ, người xử lý và lý do của mọi quyết định sửa.

**Bài 2.**

| Đại lượng | Kết quả |
|---|---:|
| Lần quan sát | 5 |
| Khoản thu duy nhất | 2 |
| Tổng thu duy nhất và phần tăng thêm từ tập | 500.000 đồng |
| Phân bổ cho người bệnh | 250.000 đồng |
| Người bệnh còn phải thanh toán | 0 đồng |
| Khoản H chờ xử lý | 250.000 đồng |
| Bảo hiểm chưa có chứng cứ thanh toán | 300.000 đồng |

Kết quả giữ cả G và H vì danh tính độc lập đã được xác nhận; số tiền giống nhau không phủ định căn cứ đó. Hai tiêu chí đạt: (1) khi đối chiếu 5 lần quan sát, báo cáo vẫn có hai khoản G/H, không loại H; (2) khi H chưa có phương án được duyệt, vẫn thấy 250.000 đồng chờ xử lý, không có kết luận đã hoàn hoặc đã chuyển sang nghĩa vụ khác. Phần chờ xử lý không được tự dùng bù phần bảo hiểm.

**Bài 3.** Tiền ghi nhận duy nhất là 180.000 đồng, tiền chờ phân bổ cũng là 180.000 đồng; đây là hai góc nhìn của cùng khoản J, không cộng thành 360.000 đồng. Không phân bổ vào lượt gần nhất, vì ngày mở lượt không xác nhận liên kết nghĩa vụ. Bàn giao: “J đã được thẩm định 180.000 đồng, có 3 lần quan sát; chưa xác định được lượt khám thuộc phạm vi phân bổ. Đối soát làm rõ liên kết, người duyệt chấp thuận phương án; tạm dừng phân bổ và kết luận đóng nghĩa vụ, giữ một khoản tiền chờ phân bổ cùng nguồn gốc của cả ba lần quan sát.” Hai tiêu chí đạt: (1) quan sát lặp không nâng số tiền ghi nhận hoặc chờ phân bổ lên 540.000 đồng; (2) thu ngân không thấy nội dung kết quả chuyên môn và không tự duyệt liên kết, dù có thể xem tình trạng rà soát được phép.

**Bài 4.**

| Đại lượng | Kết quả |
|---|---:|
| Thu duy nhất lịch sử | 450.000 đồng |
| Hoàn duy nhất lịch sử | 150.000 đồng |
| Thu ròng lịch sử | 300.000 đồng |
| Tăng thêm từ tập đối với thu / hoàn / thu ròng | 0 / 0 / 0 đồng |
| Nghĩa vụ người bệnh hiện hành | 300.000 đồng |
| Người bệnh còn phải thanh toán | 0 đồng |

Bốn tiêu chí: (1) bốn lần quan sát K vẫn dẫn về một khoản thu 450.000 đồng; (2) hai lần quan sát L vẫn dẫn về một khoản hoàn 150.000 đồng, không tạo hoàn mới; (3) sau quyết định gộp, tham chiếu hành chính được điều chỉnh có lưu nguồn gốc cũ nhưng K/L không bị nhân đôi; (4) khi chỉ có phiên bản kết quả mới, nghĩa vụ và thu ròng vẫn 300.000 đồng vì chưa có quyết định chi phí riêng. Thu ngân cần xem nghĩa vụ sau hủy, tình trạng thu/hoàn và tham chiếu quyết định gộp trong thẩm quyền; không cần mở nội dung các phiên bản kết quả. Các kết luận này dựa trên hồ sơ đã duyệt, không suy luận lại giao dịch từ số lần quan sát.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhãn “thành công” trên một lần quan sát chưa đủ để kết luận nghĩa vụ đã được thanh toán?
2. “Đã ghi nhận khoản thu” khác “đã phân bổ khoản thu” ở điểm nào?
3. Vì sao cùng người bệnh và cùng số tiền chưa chứng minh hai lần quan sát là cùng khoản tiền?
4. Tổng tiền cuối đúng nhưng mất liên kết từ lần quan sát về khoản gốc có đạt nghiệm thu không? Vì sao?
5. Một lần quan sát lặp có thể thay quyết định hủy dịch vụ hoặc quyết định thay đổi chi phí do sửa kết quả không?
6. Vì sao người đọc hồ sơ kiểm tra không mặc nhiên được sửa phân bổ hoặc xem toàn bộ kết quả chuyên môn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Nhãn trạng thái chưa chứng minh đó là khoản tiền mới, đã được thẩm định và phân bổ đúng nghĩa vụ. Nó có thể chỉ là lần quan sát lại khoản đã có; phải dựa vào kết luận và phạm vi phân bổ đã duyệt.
2. Ghi nhận xác nhận một khoản tiền duy nhất trong sổ theo dõi; phân bổ xác định phần tiền gắn với nghĩa vụ cụ thể. Khoản đã ghi nhận có thể còn chờ phân bổ, nên chưa giảm số phải nộp của một lượt bất kỳ.
3. Hai khoản thu độc lập vẫn có thể cùng các thuộc tính ấy. Chỉ kết luận theo danh tính khoản thu đã được thẩm định; chưa rõ thì giữ dấu vết và rà soát, không tự gộp hoặc cộng vào nghĩa vụ.
4. Chưa đạt, vì không giải thích được từng lần quan sát đã được xử lý thế nào hoặc vì sao không tăng thu. Tổng đúng có thể che việc bỏ nhầm khoản độc lập và cộng nhầm khoản lặp với tác động bù nhau.
5. Không. Quan sát lặp không tạo quyết định nghiệp vụ mới; hủy, hoàn và thay đổi nghĩa vụ cần hồ sơ được duyệt riêng, giữ lịch sử trước/sau theo phạm vi tương ứng.
6. Quyền được cấp theo công việc, không theo khả năng tìm thấy hồ sơ. Người kiểm tra đọc căn cứ cần thiết; sửa phân bổ thuộc thẩm quyền khác, còn dữ liệu kết quả chuyên môn không cần cho kiểm tra tính một lần của khoản tiền.

</details>

## Checklist nghiệm thu

- [ ] Tách hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và nghĩa vụ; không dùng lịch hẹn làm bằng chứng đã nộp tiền.
- [ ] Mỗi kết luận cùng khoản thu có căn cứ thẩm định được cho sẵn; không tự suy danh tính theo số tiền hoặc tên người bệnh.
- [ ] Đếm riêng số lần quan sát và số khoản thu duy nhất; mọi lần quan sát đều có kết luận hoặc trạng thái chờ rà soát.
- [ ] Trình bày số đã có trước và phần tăng thêm; lần quan sát lặp không tăng thu hoặc phân bổ.
- [ ] Giữ cả hai khoản thật sự độc lập dù bằng tiền, và làm rõ phần chưa đủ căn cứ phân bổ.
- [ ] Tách nghĩa vụ người bệnh và bảo hiểm; không kết luận bên bảo hiểm đã trả khi chưa có chứng cứ tương ứng.
- [ ] Khoản đã rõ nhưng lượt chưa rõ chỉ có một số tiền chờ phân bổ; không gán theo lượt mở gần nhất.
- [ ] Trường hợp mâu thuẫn có điểm không khớp, tác động tạm dừng và vai trò quyết định; không ghi đè ghi nhận đã duyệt.
- [ ] Hai người cùng xem một khoản hoặc hồ sơ được gộp vẫn chỉ để lại một tác động tăng thu hợp lệ, có nguồn gốc liên kết cũ.
- [ ] Hủy dịch vụ, hoàn lịch sử và sửa kết quả không bị thay đổi chỉ vì chứng cứ thu được nhìn thấy lại; thu ròng đối chiếu đúng nghĩa vụ hiện hành.
- [ ] Quyền xem và quyền duyệt tách rõ; thu ngân và người kiểm tra không phải mở kết quả chuyên môn ngoài nhu cầu công việc.
- [ ] Sản phẩm chỉ là kết luận trên dữ liệu giả lập đã thẩm định, không chứa mẫu thông báo, thao tác tích hợp hoặc yêu cầu tạo thu/hoàn thực tế.

## 9. Kết luận

Điểm cốt lõi không phải làm cho số dòng biến mất mà là làm cho **mỗi khoản tiền được tính đúng một lần, mỗi lần quan sát đều giải thích được và mỗi phần nghĩa vụ thuộc đúng bên**. Trùng thông báo không tạo tiền mới; tiền thật sự khác nhau không bị xóa vì giống nhau; thông tin chưa rõ được chuyển rà soát thay vì tự suy đoán.

Một thiết kế nghiệp vụ tốt giúp thu ngân biết khoản nào đã ghi nhận, giúp người rà soát tìm được nguồn gốc, giúp người duyệt thấy tác động trước và sau điều chỉnh, đồng thời không mở rộng quyền truy cập sang dữ liệu chuyên môn không cần thiết.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được dùng ở mức khái niệm về thông báo trạng thái, đối chiếu khoản tiền và kiểm soát quyền/dấu vết. Quy tắc tính một lần và phân quyền của ví dụ là yêu cầu thiết kế của mô hình giả lập, không phải khẳng định rằng các nguồn quy định một quy trình cổng thanh toán cụ thể hoặc thay thế quy định áp dụng tại cơ sở.

1. [HL7 FHIR R4 — PaymentNotice, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/paymentnotice.html). Tra cứu phạm vi thông báo trạng thái khoản thanh toán và sự khác biệt với việc đối chiếu số tiền; không dùng phần cấu trúc kỹ thuật trong bài này.
2. [HL7 FHIR R4 — PaymentReconciliation, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/paymentreconciliation.html). Tra cứu khái niệm liên hệ khoản tiền được trả với các khoản nghĩa vụ liên quan để đối chiếu; phân biệt chấp thuận quyền lợi với bằng chứng đã thanh toán.
3. [NIST SP 800-53 Rev. 5 — Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final). Tra cứu các nhóm kiểm soát Access Control và Audit and Accountability để rà soát quyền đọc/sửa, trách nhiệm và dấu vết trong vụ việc; đây là tài liệu kiểm soát an toàn, không phải hướng dẫn hạch toán viện phí hay quy tắc chống ghi nhận lặp chuyên biệt.
