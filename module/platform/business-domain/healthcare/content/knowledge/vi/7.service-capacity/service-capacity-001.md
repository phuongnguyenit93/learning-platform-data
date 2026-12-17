# Lập lịch phục vụ theo phòng, nhân sự và thiết bị

> **Trọng tâm bài học:** Biến yêu cầu phục vụ thành một cam kết có đủ phòng, nhân sự và thiết bị trong toàn bộ khoảng chiếm, kể cả khoảng đệm và ngoại lệ lịch. **Nguyên tắc cốt lõi:** Chỉ xác nhận khi toàn bộ tổ hợp còn hợp lệ tại thời điểm ghi nhận; đổi hoặc hủy lịch phải giữ được liên kết nghiệp vụ, lịch sử và trạng thái tài chính riêng.

## Mục tiêu học tập

- Mô tả một dịch vụ cần phòng nào, vai trò nhân sự nào và thiết bị nào trong từng giai đoạn.
- Phân biệt và tính toán công suất danh nghĩa, công suất đặt được và mức sử dụng thực tế từ dữ liệu có mẫu số rõ ràng.
- Thiết kế quy tắc chống đặt trùng, giữ chỗ, đổi lịch và xử lý nguồn lực ngừng phục vụ.
- Kiểm chứng liên kết giữa hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả khi có thay đổi.
- Xây dựng tình huống kiểm thử có số liệu, quyền truy cập và tiêu chí nghiệm thu cho cả nhánh bình thường lẫn ngoại lệ.

## Bối cảnh và phạm vi nghiệp vụ

Một lịch hẹn chỉ khả thi khi cơ sở có đủ **tổ hợp nguồn lực** để thực hiện dịch vụ vào thời gian đã cam kết. Một phòng trống không có nghĩa là còn công suất: nhân sự có thể hết ca, thiết bị đang bảo trì hoặc phòng không phù hợp với dịch vụ. Ngược lại, mỗi nguồn lực đều có khoảng trống riêng nhưng các khoảng trống không giao nhau thì vẫn không đặt được lịch.

Trong phân tích vận hành cơ sở y tế, lập lịch phục vụ là bài toán biến yêu cầu dịch vụ thành các khoảng thời gian sử dụng nguồn lực hợp lệ, có kiểm soát thay đổi và có thể giải thích vì sao được hoặc không được nhận. Bài học này tập trung vào quy trình, dữ liệu, chính sách và kiểm thử nghiệp vụ. Mọi mã, thời gian, tên nguồn lực và con số dưới đây đều là dữ liệu giả lập; các thời lượng là chính sách mô phỏng, không phải tiêu chuẩn chuyên môn hay hướng dẫn chẩn đoán, điều trị.

## 1. Xác định đúng đối tượng đang được lập lịch

Các đối tượng sau liên quan nhưng không thay thế cho nhau:

| Đối tượng | Ý nghĩa trong bài toán lập lịch | Không nên suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Định danh người sử dụng dịch vụ, liên kết các hoạt động được phép truy cập | Một người có nhiều lịch hẹn không phải là nhiều người bệnh |
| Lịch hẹn | Cam kết hoặc dự kiến phục vụ người bệnh tại một thời điểm, địa điểm | Có lịch hẹn chưa có nghĩa là đã tiếp nhận hoặc đã thực hiện dịch vụ |
| Lượt khám | Lần người bệnh được tiếp nhận và quản lý trong quy trình phục vụ | Một lượt khám có thể có nhiều chỉ định, không nhất thiết tương ứng một lịch hẹn duy nhất |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ được tạo bởi vai trò có thẩm quyền | Một chỉ định không đồng nghĩa với đã cấp đủ nguồn lực hoặc đã có kết quả |
| Đặt chỗ nguồn lực | Khoảng thời gian một hoặc nhiều nguồn lực bị giữ hoặc phân bổ cho công việc | Không phải hồ sơ chuyên môn, cũng không phải chứng từ thu tiền |
| Kết quả | Dữ liệu đầu ra của dịch vụ sau khi được thực hiện và xử lý theo quy trình | Không được tạo, xóa hoặc sửa kết quả chỉ vì đổi lịch |

Ví dụ: hồ sơ `NB-G001` có lịch hẹn `LH-G101`. Khi đến cơ sở, lịch hẹn được liên kết với lượt khám `LK-G201`. Một chỉ định `CD-G301` trong lượt khám cần một phòng, một nhân sự đủ điều kiện và một thiết bị. Đặt chỗ `DC-G401` giữ các nguồn lực cho chỉ định đó. Nếu người bệnh đổi thời gian, hệ thống thay phiên bản đặt chỗ và lịch hẹn liên quan, không sinh một người bệnh mới và không tự coi chỉ định đã hoàn tất.

Không ép mọi dịch vụ phải có cả lịch hẹn và chỉ định ngay từ đầu. Cơ sở có thể cho đặt một loại dịch vụ trước, sau đó mới tạo lượt khám hoặc chỉ định theo quy trình được duyệt. BA cần xác định đối tượng nào là nguồn yêu cầu ở từng bước, trường liên kết nào được để trống và thời điểm bắt buộc bổ sung.

### Tách các lớp trạng thái

Một bộ trạng thái mô phỏng:

- **Lịch hẹn:** dự thảo → đã xác nhận → đã đến; hoặc đã hủy, vắng hẹn, đã đổi sang lịch khác.
- **Đặt chỗ:** đang giữ → đã phân bổ → đang sử dụng → đã giải phóng; hoặc hết hạn, bị hủy.
- **Thực hiện chỉ định:** chờ thực hiện → đang thực hiện → đã thực hiện; các nhánh tạm dừng, không thực hiện phải có lý do theo quy trình.
- **Thanh toán:** chưa thu, đã thu một phần, đã thu, chờ điều chỉnh, đã hoàn hoặc bù trừ theo chính sách.

Không dùng một cờ `đã xong` cho cả bốn lớp. Lịch hẹn có thể đã hủy nhưng khoản hoàn tiền vẫn chờ xử lý. Dịch vụ có thể đã thực hiện nhưng phòng còn đang được chuẩn bị lại và chưa thể nhận lượt tiếp theo.

## 2. Từ danh mục nguồn lực đến lịch khả dụng

### 2.1. Nguồn lực phải được mô tả bằng điều kiện sử dụng

| Nhóm | Dữ liệu cần thu thập | Câu hỏi nghiệp vụ quan trọng |
|---|---|---|
| Phòng | Mã phòng, cơ sở, khu vực, loại phòng, tính năng, sức chứa, thời gian hoạt động, thời gian chuẩn bị lại | Dịch vụ này được phép dùng phòng nào? Phòng bị đóng có ảnh hưởng các thiết bị đặt trong phòng không? |
| Nhân sự | Mã nhân sự, vai trò được phép đảm nhiệm, điều kiện thực hiện dịch vụ, ca làm, nghỉ, địa điểm, quy tắc thay thế | Một vai trò có cần một người cụ thể không? Một người có được tham gia song song hay không? |
| Thiết bị | Mã thiết bị, loại, vị trí, khả năng di chuyển, thời gian sẵn sàng, bảo trì, thời gian chuẩn bị và bàn giao | Thiết bị có dành riêng cho phòng hay dùng chung? Di chuyển mất bao lâu? |
| Nhóm nguồn lực | Tập phòng tương đương, nhóm nhân sự hoặc số đơn vị thiết bị cùng loại | Có thể nhận giữ chỗ ở cấp nhóm trước khi gán đối tượng cụ thể không? |

Trong bài học, mỗi phòng, nhân sự và thiết bị có sức chứa đồng thời bằng **1**, trừ khi chính sách nêu rõ khác đi. Không mặc định một thiết bị dùng chung là nhiều thiết bị chỉ vì nó có thể chuyển giữa các phòng.

Điều kiện đủ năng lực, quyền thực hiện và thời lượng tiêu chuẩn phải được cung cấp, phê duyệt bởi các đầu mối có thẩm quyền của cơ sở. BA mô hình hóa và kiểm chứng việc tuân thủ, không tự đặt tiêu chuẩn chuyên môn.

### 2.2. Lịch khả dụng là kết quả hợp nhất nhiều lớp

Một lịch khả dụng không chỉ là bảng ca cố định. Nó được tạo từ:

1. Giờ hoạt động của cơ sở và khu vực.
2. Lịch làm việc hoặc lịch sẵn sàng của từng nguồn lực.
3. Ngoại lệ theo ngày: nghỉ, học tập, bảo trì, đóng khu vực, chuyển vị trí.
4. Các khoảng đã giữ chỗ, đã phân bổ và đang sử dụng.
5. Khoảng chuẩn bị, thu dọn, bàn giao hoặc di chuyển theo cấu hình được duyệt.
6. Quy tắc mở bán: được nhận trước bao lâu, giới hạn số lượt và năng lực dành riêng.

Ví dụ: phòng mở đến 12:00 nhưng ca nhân sự kết thúc 11:45 thì không thể nhận một dịch vụ cần nhân sự đến 12:00. Thiết bị đặt tại cơ sở A không được coi là sẵn sàng ở cơ sở B trong cùng khoảng thời gian chỉ vì danh mục thiết bị chưa cập nhật vị trí.

Cần lưu múi giờ của cơ sở, ngày phục vụ và quy tắc chuyển đổi thời gian khi quản lý nhiều cơ sở. Không so sánh hai chuỗi giờ hiển thị ở hai múi giờ như thể chúng cùng một mốc thời gian.

### 2.3. Phân biệt ba khái niệm công suất

- **Công suất danh nghĩa:** số lượt theo một giả định đơn giản về thời lượng và giờ mở cửa.
- **Công suất có thể đặt:** số hoặc tập lịch còn nhận được sau khi xét tổ hợp nguồn lực, ngoại lệ, khoảng đệm và chính sách phân bổ.
- **Công suất thực tế:** mức sử dụng ghi nhận từ thời điểm bắt đầu, kết thúc và giải phóng nguồn lực thực tế.

Mỗi chỉ số phải có nguồn dữ liệu và mẫu số. Không báo một tỷ lệ sử dụng nếu chưa nói đang đo phút phục vụ người bệnh, phút chiếm nguồn lực hay số lượt đã hoàn tất.

## 3. Mô hình yêu cầu nguồn lực của dịch vụ

### 3.1. Mẫu dịch vụ theo phiên bản

Mẫu giả lập `DV-G01`, phiên bản `v1`, áp dụng từ ngày đã được phê duyệt:

| Thành phần | Yêu cầu | Khoảng chiếm nguồn lực nếu bắt đầu lúc `t` |
|---|---|---|
| Người bệnh | Cần hiện diện trong 30 phút thực hiện | `[t, t + 30 phút)` |
| Phòng | Một phòng loại P, thêm 10 phút chuẩn bị lại sau dịch vụ | `[t, t + 40 phút)` |
| Nhân sự | Một người có vai trò R, tham gia toàn bộ 30 phút | `[t, t + 30 phút)` |
| Thiết bị | Một thiết bị loại T, thêm 5 phút xử lý sau dịch vụ | `[t, t + 35 phút)` |

Ký hiệu `[bắt đầu, kết thúc)` nghĩa là có chiếm tại thời điểm bắt đầu, không còn chiếm tại đúng thời điểm kết thúc. Hai đặt chỗ `[08:00, 08:40)` và `[08:40, 09:20)` có thể nối tiếp nếu không có quy tắc khác. Nếu giao diện chỉ cho chọn giờ theo bước 15 phút, lượt tiếp theo sau 08:40 chỉ có thể bắt đầu từ 08:45.

Khoảng đệm là thời gian thật sự bị chiếm, không phải lời nhắc hiển thị. Phải nêu rõ khoảng đệm thuộc phòng, người hay thiết bị; không áp dụng một khoảng đệm chung cho mọi nguồn lực nếu nghiệp vụ không yêu cầu.

Khi mẫu dịch vụ thay đổi, lưu phiên bản đã dùng để đặt lịch. Không tự tính lại tất cả lịch đã xác nhận bằng thời lượng mới mà không phát hiện xung đột và có quy trình xử lý.

### 3.2. Không phải mọi nguồn lực đều phải bắt đầu cùng lúc

Một dịch vụ giả lập khác có thể có ba giai đoạn:

| Giai đoạn | Độ lệch so với giờ hẹn | Nguồn lực sử dụng |
|---|---:|---|
| Chuẩn bị hành chính | 0–10 phút | Quầy tiếp nhận |
| Thực hiện dịch vụ | 10–30 phút | Phòng, nhân sự, thiết bị |
| Bàn giao | 30–35 phút | Nhân sự bàn giao; thiết bị tiếp tục bị chiếm đến phút 40 |

Mẫu này chỉ minh họa lịch nguồn lực, không mô tả thao tác chuyên môn. Hệ thống phải xét từng khoảng của từng nguồn lực. Nếu coi tất cả cùng bị chiếm suốt 40 phút, công suất có thể bị giảm giả tạo; nếu chỉ xét 20 phút thực hiện, lịch có thể bị đặt trùng ở bước chuẩn bị hoặc bàn giao.

Với nhiều dịch vụ trong một lượt khám, cần mô tả quan hệ trước–sau, thời gian di chuyển và khả năng chờ giữa các bước. Không mặc định người bệnh có thể có mặt ở hai nơi cùng lúc. Những điều kiện phụ thuộc chuyên môn chỉ được tiếp nhận từ quy trình đã phê duyệt, không do người lập lịch tự suy ra.

### 3.3. Phân bổ theo nhóm và phân bổ đích danh

Có hai cách thiết kế thường gặp:

- **Gán ngay:** xác định chính xác phòng, người, thiết bị khi xác nhận lịch. Dễ giải thích xung đột, nhưng giảm linh hoạt nếu thay ca thường xuyên.
- **Giữ công suất theo nhóm:** nhận lịch ở cấp nhóm đủ điều kiện, sau đó mới gán đối tượng cụ thể. Linh hoạt hơn nhưng phải bảo đảm mọi lịch đã nhận vẫn có thể được gán thành một tổ hợp hợp lệ.

Không chỉ so sánh “nhóm có 3 người, nhận tối đa 3 lượt”. Ba người có thể có điều kiện thực hiện khác nhau hoặc đang chia sẻ một thiết bị duy nhất. Nếu chưa có cơ chế kiểm tra khả năng gán hợp lệ, chọn gán đích danh cho dịch vụ cần đồng thời nhiều nguồn lực là phương án dễ kiểm chứng hơn.

## 4. Bộ quy tắc để quyết định nhận một lịch

### 4.1. Ràng buộc cứng và ưu tiên mềm

**Ràng buộc cứng** là điều kiện không được vi phạm khi xác nhận:

- Nguồn lực đúng loại, đủ điều kiện, đúng cơ sở và sẵn sàng trong toàn bộ khoảng bị chiếm.
- Không vượt sức chứa hoặc trùng các khoảng đang giữ còn hiệu lực, đã phân bổ hay đang sử dụng.
- Không cắt ngang giờ nghỉ, thời gian bảo trì hoặc thời gian di chuyển bắt buộc.
- Không trùng lịch hiện diện của cùng người bệnh trong phạm vi hệ thống kiểm soát được.
- Đáp ứng số lượng và quan hệ trước–sau của các nguồn lực hoặc dịch vụ.
- Đáp ứng điều kiện nhận lịch đã được cơ sở phê duyệt, chẳng hạn thời hạn nhận và bước xác nhận cần thiết.

**Ưu tiên mềm** giúp chọn giữa các lịch đều hợp lệ:

- Phù hợp giờ người bệnh mong muốn.
- Giữ nhân sự quen thuộc nếu có thể.
- Giảm thời gian chờ giữa các dịch vụ.
- Hạn chế khoảng trống khó sử dụng và hạn chế đổi phòng, đổi thiết bị.

Không đổi một ràng buộc cứng thành ưu tiên mềm chỉ để tăng số lượt. Nếu cơ sở cho phép một ngoại lệ vận hành, phải chỉ rõ điều kiện, thẩm quyền, giới hạn và lưu vết; không để nút “bỏ qua xung đột” vô điều kiện.

### 4.2. Kiểm tra chồng lấn

Với hai khoảng nửa kín `A = [a1, a2)` và `B = [b1, b2)`, chúng chồng lấn khi:

```text
a1 < b2 và b1 < a2
```

So sánh phải dùng **khoảng chiếm của từng nguồn lực**, không chỉ giờ hẹn hoặc thời gian hiện diện của người bệnh.

Nếu nguồn lực có sức chứa lớn hơn 1, kiểm tra tổng số đơn vị bị chiếm ở mọi đoạn thời gian giao nhau không vượt sức chứa. Không đếm số lịch có giờ bắt đầu giống nhau rồi coi đó là mức sử dụng đồng thời tối đa.

### 4.3. Trả lý do từ chối đủ dùng, không lộ dữ liệu không cần thiết

Các mã lý do nghiệp vụ có thể gồm:

| Mã | Ý nghĩa | Gợi ý hiển thị cho điều phối |
|---|---|---|
| `ROOM_BUSY` | Phòng bị chiếm trong một phần khoảng cần đặt | Chọn phòng phù hợp khác hoặc giờ khác |
| `STAFF_UNAVAILABLE` | Nhân sự ngoài ca, nghỉ hoặc đã có công việc | Chọn người đủ điều kiện khác hoặc giờ khác |
| `DEVICE_UNAVAILABLE` | Thiết bị đang dùng, xử lý sau dịch vụ hoặc bảo trì | Chọn thiết bị phù hợp khác hoặc giờ khác |
| `PATIENT_OVERLAP` | Người bệnh có lịch hiện diện chồng lấn | Rà soát lịch liên quan theo quyền được cấp |
| `HOLD_EXPIRED` | Quyền giữ chỗ đã hết hạn | Tìm lại chỗ, không xác nhận trên dữ liệu cũ |
| `SCHEDULE_CHANGED` | Một nguồn lực hoặc chính sách đã đổi sau lúc tìm kiếm | Kiểm tra lại và đề xuất lựa chọn còn hợp lệ |

Có thể trả nhiều lý do trong kết quả kiểm tra nội bộ. Tuy nhiên, người bệnh chỉ cần biết khung giờ không còn nhận được, không cần tên hoặc nội dung dịch vụ của người đang chiếm khung giờ đó.

## 5. Luồng đặt lịch và kiểm soát cạnh tranh

### 5.1. Quy trình từ tìm chỗ đến xác nhận

1. Tiếp nhận yêu cầu: người bệnh hoặc mã định danh tạm hợp lệ, loại dịch vụ, cơ sở, khoảng thời gian mong muốn và điều kiện đã được xác minh.
2. Chọn phiên bản mẫu dịch vụ, tạo các tổ hợp phòng–nhân sự–thiết bị đủ điều kiện.
3. Tìm các thời điểm bắt đầu thỏa toàn bộ ràng buộc. Chỉ trả những phương án còn hợp lệ tại thời điểm tìm kiếm.
4. Khi người dùng chọn phương án, giữ **toàn bộ tổ hợp** trong thời hạn ngắn theo chính sách.
5. Hoàn tất các thông tin hoặc điều kiện xác nhận cần thiết.
6. Kiểm tra lại lịch, phiên bản dữ liệu và thời hạn giữ chỗ ngay trước khi xác nhận.
7. Phân bổ tất cả nguồn lực và xác nhận lịch như một kết quả thống nhất; nếu thất bại thì không để lại phân bổ một phần.
8. Ghi nhận người thao tác, thời điểm, thay đổi và phát thông báo theo luồng được phép.

Việc hiển thị một khung giờ trống không phải là cam kết đã giữ chỗ. Giao diện cần phân biệt rõ “còn chỗ khi tìm kiếm”, “đang giữ đến…” và “đã xác nhận”.

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu và xác định người bệnh"] --> B["Chọn mẫu dịch vụ và tổ hợp đủ điều kiện"]
    B --> C["Tìm khoảng trống chung của mọi nguồn lực"]
    C --> D{"Có phương án hợp lệ?"}
    D -->|Không| E["Trả lý do trong phạm vi được xem và lựa chọn khác"]
    D -->|Có| F["Giữ toàn bộ tổ hợp với hạn giữ và mã chống lặp"]
    F --> G["Kiểm tra lại phiên bản lịch và hạn giữ"]
    G --> H{"Vẫn hợp lệ tại lúc xác nhận?"}
    H -->|Không| I["Không phân bổ một phần; xử lý quyền giữ và tìm lại"]
    I --> C
    H -->|Có| J["Phân bổ toàn bộ và xác nhận một lịch hẹn"]
    J --> K["Lưu dấu vết và phát thông báo theo quyền"]
```

Trong sơ đồ, việc giữ và xác nhận là hai cam kết khác nhau. Nhánh thất bại phải có kết quả rõ ràng cho yêu cầu hiện tại; không tự xóa một lịch đã xác nhận trước đó hoặc giữ lẻ một nguồn lực.

### 5.2. Giữ chỗ phải có thời hạn và chủ sở hữu

Một đặt chỗ cần biết:

- Mã yêu cầu, mã giữ chỗ và người hoặc phiên giao dịch đang giữ.
- Các nguồn lực cụ thể cùng khoảng chiếm của chúng.
- Thời điểm tạo, hết hạn và trạng thái hiện tại.
- Phiên bản lịch nguồn lực và mẫu dịch vụ đã kiểm tra.
- Mã chống xử lý lặp để một lần bấm lại không sinh thêm lịch.

Thời hạn 5 phút có thể dùng trong mô phỏng, nhưng là tham số chính sách chứ không phải chuẩn chung. Khi hết hạn, đặt chỗ không được dùng để xác nhận nữa. Bộ kiểm tra xung đột phải biết bỏ qua giữ chỗ đã hết hạn theo đồng hồ hệ thống, không phụ thuộc duy nhất vào việc một tác vụ nền đã dọn bản ghi hay chưa.

Giới hạn số giữ chỗ song song và quy tắc gia hạn giúp tránh giữ công suất quá lâu. Không tự động thu hồi lịch đã xác nhận chỉ vì người dùng đóng trình duyệt.

### 5.3. Chống đặt trùng ở thời điểm ghi nhận

Hai người có thể nhìn cùng một khung giờ trống. Vì vậy, kiểm tra ở màn hình tìm kiếm là chưa đủ.

Yêu cầu nghiệp vụ cần quy định:

> Với cùng một tập nguồn lực sức chứa 1 và các khoảng chiếm chồng lấn, chỉ tối đa một yêu cầu được giữ hoặc phân bổ thành công. Kết quả phải bao phủ toàn bộ tổ hợp, không giữ được phòng nhưng mất thiết bị.

Nhóm triển khai có thể chọn cơ chế khóa, kiểm tra phiên bản hoặc ràng buộc lưu trữ phù hợp. BA cần kiểm chứng tính nguyên tử, không chỉ yêu cầu “có kiểm tra trùng”. Đơn vị khóa phải bao phủ cả xung đột theo khoảng thời gian, kể cả khi hai lịch bắt đầu ở giờ khác nhau.

Ví dụ giả lập: yêu cầu `YC-G01` và `YC-G02` cùng chọn 10:30 với phòng `P-G01`, nhân sự `NS-G01`, thiết bị `TB-G01`. Nếu `YC-G01` thắng giữ chỗ, `YC-G02` phải nhận thông báo chỗ vừa thay đổi và phương án khác. Không được cùng trả thành công rồi đợi điều phối phát hiện sau.

Gửi lại cùng một yêu cầu với cùng mã chống lặp phải trả kết quả đã có hoặc trạng thái đang xử lý, không tạo thêm lịch mới. Nếu yêu cầu ban đầu đã xác nhận nhưng phản hồi bị mất, cần tra cứu kết quả trước khi tạo yêu cầu khác.

## 6. Đổi lịch, hủy lịch và biến động trong ngày

### 6.1. Đổi lịch là chuyển cam kết có kiểm soát

Luồng mong muốn:

1. Đọc lịch hiện tại và lý do đổi.
2. Tìm, giữ tổ hợp mới đủ điều kiện.
3. Xác nhận việc chuyển: thiết lập phân bổ mới, giải phóng phân bổ cũ và cập nhật lịch hẹn trong một kết quả nhất quán.
4. Lưu liên kết giữa phiên bản cũ và mới; thông báo các bên theo chính sách.

Nếu không lấy được chỗ mới, giữ nguyên lịch cũ trừ khi người có thẩm quyền đã yêu cầu hủy riêng. Không giải phóng chỗ cũ ngay từ bước tìm kiếm. Khi kiểm tra lịch mới, các phân bổ cũ của chính lịch đang đổi phải được nhận diện đúng để không tự xung đột, đồng thời vẫn bảo vệ chúng khỏi bị lịch khác chiếm trước khi chuyển thành công.

Cần phân biệt đổi giờ theo yêu cầu người bệnh và điều chuyển do cơ sở. Hai trường hợp có thể khác nhau về thẩm quyền, cam kết thông báo, phí và cách theo dõi chất lượng phục vụ.

### 6.2. Hủy lịch không đồng nghĩa với hủy mọi đối tượng liên quan

Khi hủy trước phục vụ, hệ thống giải phóng những nguồn lực chưa sử dụng theo chính sách. Nhưng:

- Không tự xóa hồ sơ người bệnh hoặc lượt khám.
- Không tự hủy toàn bộ chỉ định trong lượt khám nếu chỉ một lịch bị hủy.
- Không coi một dịch vụ đã thực hiện là chưa thực hiện.
- Không xóa kết quả đã có; điều chỉnh kết quả là một quy trình có thẩm quyền và lưu vết riêng.
- Không tự đánh dấu hoàn tiền chỉ vì đã giải phóng chỗ.

Nếu một dịch vụ đã thu tiền nhưng chưa thực hiện bị hủy, cần tạo hoặc liên kết công việc đối chiếu phí: phần người bệnh đã trả, phần bên chi trả khác dự kiến hoặc đã xác nhận chịu, khoản được hoàn hoặc bù trừ và người phê duyệt. Quyền lợi bảo hiểm phải được kiểm tra theo điều kiện áp dụng và kết quả đối chiếu, không suy ra từ việc “còn hạn thẻ” hoặc “có lịch hẹn”. Bài toán lập lịch chỉ cung cấp sự kiện hủy và bằng chứng thời điểm, không tự quyết định quyền lợi hoặc mức hoàn.

### 6.3. Trễ giờ, vắng hẹn và phục vụ kéo dài

BA cần chốt:

- Bao lâu chưa đến thì được coi là vắng hẹn? Ai xác nhận và có cho khôi phục không?
- Khi đến trễ, cơ sở giữ lịch, đưa vào danh sách chờ hay đề xuất giờ khác?
- Khi phục vụ kéo dài, ai cập nhật thời gian dự kiến kết thúc và ai được quyết định điều chuyển lượt sau?
- Khoảng thời gian nào được coi là nguồn lực đã thực sự giải phóng?

Không tự giải phóng nguồn lực đang sử dụng chỉ vì đã đến giờ kết thúc dự kiến. Khi có nguy cơ trễ dây chuyền, hiển thị lịch bị ảnh hưởng, chặn xác nhận thêm xung đột và chuyển cho điều phối có thẩm quyền. Hệ thống có thể đề xuất phương án, nhưng không tự thay đổi trình tự ưu tiên chuyên môn.

Nếu có năng lực dành riêng cho nhóm tiếp nhận ưu tiên, mô tả rõ ai được sử dụng, thời điểm có thể mở cho nhóm khác và người phê duyệt. Không tự tăng số lượt vượt công suất vì thống kê vắng hẹn cao. Chính sách nhận vượt kế hoạch, nếu có, cần được duyệt riêng và không làm mất kiểm soát giới hạn thực tế của nguồn lực.

### 6.4. Nguồn lực ngừng phục vụ

Khi phòng đóng, nhân sự nghỉ đột xuất hoặc thiết bị ngừng hoạt động:

1. Ghi ngoại lệ với thời gian hiệu lực và người chịu trách nhiệm.
2. Ngừng nhận lịch mới trong phạm vi ảnh hưởng.
3. Liệt kê giữ chỗ, lịch đã xác nhận và công việc đang diễn ra bị giao nhau, kể cả phần thời gian đệm.
4. Đề xuất tổ hợp thay thế đủ điều kiện hoặc giờ khác; chỉ chuyển khi có thẩm quyền và quy trình thông báo phù hợp.
5. Theo dõi từng lịch đến khi đã xử lý, không coi việc lưu ngoại lệ là đã giải quyết hậu quả.

Nếu gộp hai hồ sơ trùng đã được xác minh, cần rà soát lịch của định danh hợp nhất để phát hiện chồng lấn của cùng người. Không tự xóa một lịch chỉ vì phát hiện trùng định danh. Lưu ánh xạ mã cũ–mã mới và giao điều phối xử lý xung đột theo quyền; lịch sử đặt và thay đổi phải tiếp tục truy vết được.

## 7. Dữ liệu và quyền truy cập cần đặc tả

### 7.1. Các thực thể tối thiểu

| Thực thể | Trường nghiệp vụ trọng tâm |
|---|---|
| Mẫu dịch vụ | Mã, phiên bản, ngày hiệu lực, các giai đoạn, loại và số lượng nguồn lực, thời lượng, khoảng đệm |
| Nguồn lực | Mã, loại, cơ sở, vị trí, sức chứa, điều kiện đủ, trạng thái |
| Lịch khả dụng | Nguồn lực, khoảng hiệu lực, ca hoặc ngoại lệ, lý do, phiên bản |
| Yêu cầu phục vụ | Nguồn yêu cầu, người bệnh, dịch vụ, chỉ định hoặc lượt khám nếu đã có, khoảng mong muốn |
| Lịch hẹn | Mã, thời điểm đã hẹn, cơ sở, trạng thái, kênh tạo, phiên bản, liên kết lịch cũ khi đổi |
| Đặt chỗ nguồn lực | Mã, lịch hẹn hoặc công việc liên quan, nguồn lực, khoảng bắt đầu–kết thúc, trạng thái, hạn giữ |
| Sử dụng thực tế | Nguồn lực, bắt đầu thực tế, kết thúc phục vụ, thời điểm giải phóng, người ghi nhận |
| Nhật ký thay đổi | Đối tượng, phiên bản trước–sau, người thực hiện, lý do, thời điểm, mã giao dịch liên quan |

Không sao chép nội dung kết quả hoặc thông tin chuyên môn không cần thiết vào bảng lịch. Dùng tham chiếu có kiểm soát tới chỉ định và lượt khám. Với lịch đã diễn ra, sửa cấu hình tương lai không được làm biến mất bằng chứng nguồn lực từng được phân bổ.

### 7.2. Phân quyền theo nhiệm vụ và phạm vi

| Vai trò giả lập | Có thể làm | Giới hạn cần nêu rõ |
|---|---|---|
| Tiếp nhận | Tìm chỗ, tạo lịch, xử lý đến hoặc vắng theo phạm vi được giao | Không tự đổi điều kiện chuyên môn, không xem kết quả nếu không được cấp quyền |
| Điều phối nguồn lực | Gán, đổi phòng hoặc nhân sự đủ điều kiện; xử lý ngoại lệ trong phạm vi cơ sở | Không bỏ qua điều kiện bắt buộc hoặc phê duyệt phí ngoài quyền |
| Nhân sự thực hiện | Xem công việc được giao, ghi nhận bắt đầu và hoàn thành theo chức trách | Không đọc toàn bộ lịch sử người bệnh chỉ vì thấy tên trên lịch |
| Quản trị danh mục và lịch | Cập nhật mẫu, ca và ngoại lệ theo phê duyệt | Quyền cấu hình không tự kèm quyền sửa kết quả hay hoàn tiền |
| Bộ phận viện phí hoặc đối chiếu | Xem sự kiện thay đổi có ảnh hưởng phí, xử lý theo phân quyền | Không thay trạng thái thực hiện chỉ để khớp một chứng từ |
| Người bệnh | Xem, đề nghị đổi hoặc hủy lịch của mình qua kênh hợp lệ | Không xem lịch cá nhân hay chi tiết dịch vụ của người khác |

Ngoài vai trò, xét cơ sở, khu vực, quan hệ được phân công và mục đích truy cập. Màn hình công suất tổng hợp thường chỉ cần số lượng, không cần hiển thị danh tính người bệnh. Nhật ký cũng là dữ liệu có kiểm soát truy cập, không phải nơi để mọi tài khoản đọc không giới hạn.

## 8. Sản phẩm mẫu: đặc tả nhận lịch với tổ hợp nguồn lực

### 8.1. Bối cảnh và dữ kiện đầu vào

Cơ sở giả lập `CS-G01`, ngày **20/05/2030**, dùng giờ địa phương `Asia/Ho_Chi_Minh`. Chỉ xét một phòng, một nhân sự và một thiết bị dưới đây. Không có nguồn lực thay thế và không có đặt chỗ khác ngoài dữ kiện đã cho.

| Nguồn lực | Khả dụng | Ngoại lệ |
|---|---|---|
| Phòng `P-G01` | 08:00–12:00 | Không có |
| Nhân sự `NS-G01` | 08:00–12:00 | Nghỉ 10:00–10:30 |
| Thiết bị `TB-G01` | 08:00–12:00 | Bảo trì 09:00–09:30 |

Dịch vụ `DV-G01 v1` dùng cùng lúc ba nguồn lực, có 30 phút thực hiện, thêm 10 phút chiếm phòng và 5 phút chiếm thiết bị như mục 3.1. Không có chuẩn bị trước. Người bệnh chưa có lịch khác. Chỉ cho bắt đầu vào các mốc cách nhau 15 phút: `08:00`, `08:15`, `08:30`… Mọi khoảng chiếm phải kết thúc không muộn hơn 12:00.

Đã có hai lịch được xác nhận:

| Lịch | Giờ thực hiện | Chiếm phòng | Chiếm nhân sự | Chiếm thiết bị |
|---|---|---|---|---|
| `LH-GA` | 08:00–08:30 | 08:00–08:40 | 08:00–08:30 | 08:00–08:35 |
| `LH-GB` | 09:30–10:00 | 09:30–10:10 | 09:30–10:00 | 09:30–10:05 |

Yêu cầu mới `YC-G01` muốn bắt đầu sớm nhất có thể, không trước 08:30. Chưa tạo giữ chỗ cho yêu cầu này. Với sản phẩm mẫu, giả sử tiếp nhận đã có quyền xử lý tại `CS-G01`, người bệnh được định danh hợp lệ và không còn điều kiện xác nhận nào ngoài các ràng buộc đã nêu. Không suy ra tình trạng thu tiền, tạo lượt khám hay chỉ định từ giả định đó.

### 8.2. Bộ quy tắc và đầu ra hoàn chỉnh

**Bảng quyết định nhận lịch**, xét từ trên xuống; chỉ hàng cuối mới cho xác nhận:

| Điều kiện tại thời điểm ghi nhận | Quyết định | Trạng thái đầu ra phải có |
|---|---|---|
| Người thao tác không được xử lý lịch này hoặc ngoài phạm vi cơ sở | Từ chối trước khi cung cấp chi tiết | Không có lịch hoặc đặt chỗ mới; không tiết lộ lịch của người khác |
| Cùng mã chống lặp và cùng nội dung đã xử lý | Trả lại kết quả của yêu cầu cũ trong phạm vi được phép | Không tạo thêm lịch hay thêm bộ đặt chỗ; không từ chối chỉ vì chính lịch đã tạo đang chiếm nguồn lực |
| Một nguồn lực sai loại, ngoài ca, có ngoại lệ hoặc có khoảng chiếm chồng lấn | Loại phương án, trả mã lý do phù hợp | Không giữ hay phân bổ một phần; trả phương án khác nếu có |
| Giữ chỗ đã hết hạn | Không xác nhận từ quyền giữ cũ; tìm, kiểm tra và lấy quyền giữ hợp lệ trước khi thử lại | Không hồi sinh giữ chỗ hết hạn chỉ vì khung vẫn trống |
| Phiên bản lịch đã đổi sau lúc tìm hoặc giữ | Kiểm tra lại trên phiên bản hiện tại; nếu không còn hợp lệ thì không xác nhận | Kết quả hiện tại rõ ràng, không dùng ảnh chụp cũ để hứa chỗ |
| Tất cả điều kiện đạt, quyền giữ còn hiệu lực và không có xử lý lặp | Phân bổ cả tổ hợp, xác nhận một lịch | Một lịch hẹn, ba phân bổ nhất quán, nhật ký và thông báo theo quyền |

Nếu cùng mã chống lặp nhưng nội dung yêu cầu khác, trả lỗi sử dụng mã không nhất quán để người thao tác tra cứu, không sửa ngầm yêu cầu cũ. Bảng là quy tắc nghiệp vụ mô phỏng; thiết kế giao dịch kỹ thuật cần đáp ứng kết quả này, không mặc định một chuẩn trao đổi dữ liệu đã tự bảo đảm chống trùng.

**Hồ sơ đầu ra của ca thành công:**

| Bước | Kết quả ghi nhận / trao đổi |
|---|---|
| Tìm chỗ | Các mốc trước 10:30 bị loại do lịch đã có, bảo trì hoặc giờ nghỉ; phương án sớm nhất là 10:30 ngày 20/05/2030, múi giờ `Asia/Ho_Chi_Minh` |
| Chọn phương án | Gắn `YC-G01` với `DV-G01 v1`, `P-G01`, `NS-G01`, `TB-G01`; giữ cả tổ hợp bằng một mã giữ, thời điểm hết hạn theo chính sách mô phỏng 5 phút |
| Kiểm tra trước xác nhận | Kiểm tra lại mọi khoảng chiếm, quyền, mẫu `v1`, phiên bản lịch và hạn giữ theo đồng hồ hệ thống; xác nhận chỉ khi toàn bộ vẫn đạt |
| Xác nhận | Tạo một lịch hẹn cho `YC-G01`, giờ hiện diện 10:30–11:00; ba phân bổ: phòng 10:30–11:10, nhân sự 10:30–11:00, thiết bị 10:30–11:05 |
| Lưu vết | Lưu mã yêu cầu và mã chống lặp, liên kết người bệnh, mã lịch, mẫu dịch vụ và phiên bản, ba khoảng phân bổ, người thao tác, thời điểm và chuyển trạng thái giữ → phân bổ |
| Thông báo và kết thúc luồng đặt | Người bệnh nhận cơ sở, giờ hẹn và mã lịch của mình; điều phối thấy chi tiết theo quyền. Gửi lại cùng yêu cầu chỉ trả lịch đã xác nhận; không đánh dấu đã đến, đã thực hiện, có kết quả hay đã thu tiền |

**Tiêu chí chấp nhận của sản phẩm:**

- **AC-01.** Cho trước dữ kiện mục 8.1 và không có thay đổi, khi chọn và xác nhận 10:30 trong hạn giữ, thì có đúng một lịch và đủ ba phân bổ với khoảng chiếm như bảng; không có xung đột nguồn lực hoặc lịch hiện diện.
- **AC-02.** Cho trước cùng tổ hợp 10:30, khi hai yêu cầu khác nhau cạnh tranh, thì tối đa một yêu cầu giữ/phân bổ thành công; yêu cầu còn lại nhận trạng thái chưa xác nhận và không giữ lẻ nguồn lực.
- **AC-03.** Cho trước một yêu cầu đã xác nhận nhưng mất phản hồi, khi gửi lại cùng mã và nội dung, thì tra được cùng mã lịch và ba phân bổ ban đầu, không tăng số lượt.
- **AC-04.** Cho trước dữ liệu lịch đã đổi, khi xác nhận, thì kiểm tra lại trên phiên bản hiện tại. Nếu giữ chỗ đã hết hạn, không xác nhận từ quyền giữ cũ; chỉ thử lại sau khi lấy được quyền giữ hợp lệ. Mọi nhánh bị từ chối đều không phát thông báo xác nhận thành công.

### 8.3. Giải thích thiết kế và nhánh ngoại lệ

1. **Khoảng chiếm riêng cho từng nguồn lực** bảo vệ 10 phút chuẩn bị phòng và 5 phút xử lý thiết bị mà không giữ nhân sự quá thời lượng cần thiết. Vì vậy giờ kết thúc dịch vụ 11:00 không phải giờ phòng trống.
2. **Một cam kết cho cả tổ hợp** tránh lịch có phòng nhưng thiếu thiết bị. Kiểm tra tại lúc xác nhận cùng mã chống lặp bảo vệ cả hai tình huống khác nhau: yêu cầu cạnh tranh và gửi lại một yêu cầu.
3. **Phiên bản và định danh tách biệt** cho phép truy lại mẫu `v1` và lịch đã sử dụng, không tạo thêm người bệnh hoặc coi lịch hẹn là lượt khám/chỉ định đã thực hiện.
4. **Dữ liệu hiển thị theo nhiệm vụ** giúp giải thích lý do không còn chỗ cho điều phối mà không đưa tên người bệnh khác hoặc nội dung kết quả vào thông báo.

**Ngoại lệ có đầu ra rõ ràng:** Trong một nhánh độc lập, sau khi lịch của `YC-G01` đã xác nhận lúc 10:30, phòng được khai báo ngừng sử dụng 10:45–11:30. Phòng của lịch này cần đến 11:10 nên lịch phải vào danh sách ảnh hưởng. Không có nguồn lực thay thế; mốc bắt đầu sau ngoại lệ là 11:30 nhưng phòng sẽ bị chiếm đến 12:10, ngoài giờ mở cửa. Đầu ra đúng là chặn nhận mới trong khoảng ảnh hưởng, giữ bằng chứng lịch cũ và mở việc điều phối chưa giải quyết; không tự báo đã đổi lịch, bỏ khoảng đệm hoặc kéo dài giờ. Nếu tiếp tục tìm ở buổi/ngày khác, chỉ chuyển cam kết sau khi tìm và xác nhận được tổ hợp mới.

## 9. Tiêu chí nghiệm thu cho đặc tả lập lịch

Các kiểm thử dưới đây dùng nguồn lực và thời lượng giả lập, không dùng dữ liệu người bệnh thật.

| Tình huống | Kết quả cần kiểm chứng |
|---|---|
| Khoảng chiếm liền kề | Một đặt chỗ kết thúc 08:40 không chặn đặt chỗ bắt đầu đúng 08:40 nếu bước giờ cho phép và không có quy tắc khác |
| Khác giờ bắt đầu nhưng vẫn giao nhau | Đặt 08:30 phải bị chặn nếu cùng phòng còn bị chiếm đến 08:40 |
| Bỏ quên khoảng đệm | Khung chỉ trống trong thời gian thực hiện nhưng thiếu thời gian chuẩn bị lại phải bị loại |
| Thiết bị bảo trì ở giữa dịch vụ | Không được nhận dù tại thời điểm bắt đầu thiết bị đang trống |
| Thiếu một nguồn lực | Không được xác nhận phòng và nhân sự rồi để thiết bị trống; không để phân bổ một phần |
| Hai yêu cầu cạnh tranh | Tối đa một yêu cầu thắng trên tổ hợp sức chứa 1; yêu cầu còn lại nhận kết quả rõ ràng |
| Gửi lặp sau mất phản hồi | Cùng mã chống lặp không tạo lịch mới; tra được kết quả đã ghi nhận |
| Giữ chỗ hết hạn | Không xác nhận từ quyền giữ đã hết hạn; công suất được trả về cho tìm kiếm và cấp chỗ theo quy tắc nhất quán |
| Đổi lịch thất bại | Lịch cũ vẫn còn hiệu lực và nguyên nguồn lực; không gửi xác nhận đổi thành công |
| Thay ca sau lúc giữ | Bước xác nhận phát hiện phiên bản lịch thay đổi và kiểm tra lại, không dùng ảnh chụp cũ |
| Người bệnh có hai hồ sơ được gộp | Phát hiện lịch giao nhau trên định danh hợp nhất; không âm thầm xóa lịch hay mất lịch sử |
| Hủy dịch vụ đã thu tiền | Nguồn lực được giải phóng đúng; công việc đối chiếu hoặc hoàn phí được theo dõi riêng, không báo đã hoàn khi chưa có xác nhận |
| Dịch vụ có kết quả đã được điều chỉnh | Việc thay đổi lịch không sửa bản kết quả; phiên bản và dấu vết điều chỉnh kết quả vẫn truy được theo quyền |
| Người không có quyền xem lịch chi tiết | Chỉ thấy công suất hoặc thông tin tối thiểu được phép, không nhận tên và nội dung dịch vụ của người khác qua thông báo lỗi |
| Công việc thực tế kéo dài | Nguồn lực chưa bị coi là trống chỉ vì qua giờ dự kiến; danh sách ảnh hưởng và người xử lý được ghi nhận |

Ngoài kết quả trên màn hình, kiểm tra trạng thái lưu lại, nhật ký, số phân bổ của mỗi nguồn lực và thông báo đã phát. Với thao tác cạnh tranh hoặc lỗi giữa chừng, kiểm tra cả trường hợp phản hồi bị mất sau khi việc xác nhận đã thành công.

### Dữ kiện bổ sung để kiểm chứng liên kết, không mở rộng sang xử lý chuyên môn

Ba ca sau độc lập với lịch tại mục 8, chỉ kiểm chứng ranh giới giữa lập lịch và các phân hệ liên quan:

| Ca giả lập | Dữ kiện | Kết quả cần đối chiếu |
|---|---|---|
| Gộp hồ sơ trùng | Hai mã `NB-G11`, `NB-G12` đã được bộ phận có thẩm quyền xác minh là cùng một người. Hai lịch cùng ngày lần lượt yêu cầu người bệnh hiện diện 10:30–11:00 và 10:45–11:15; nguồn lực của hai lịch khác nhau | Khi hợp nhất định danh, phát hiện người bệnh bị trùng 15 phút dù không trùng nguồn lực. Giữ lịch sử và ánh xạ hai mã cũ, đưa hai lịch vào danh sách điều phối xử lý; không tự hủy lịch hoặc gộp hai lượt khám thành một |
| Hủy dịch vụ đã thu tiền | Giá giả lập 1.000.000 đồng; người bệnh đã trả 300.000 đồng, bên chi trả khác mới được dự kiến chịu 700.000 đồng, chưa xác nhận và chưa thanh toán. Chính sách mô phỏng đã duyệt cho phép hoàn toàn bộ khoản người bệnh đã trả khi hủy trước thực hiện, không thu phí hủy | Giải phóng nguồn lực; tạo yêu cầu hoàn 300.000 đồng và chờ chứng từ xác nhận hoàn. Hủy hoặc điều chỉnh khoản dự kiến 700.000 đồng để đối chiếu, không báo đã hoàn khoản này và không gọi đây là quyền lợi đã được bảo hiểm chấp nhận |
| Kết quả có phiên bản | Kết quả `KQ-G07` của một chỉ định đã thực hiện có bản `v1`, sau đó bản `v2` được người có quyền ban hành, kèm lý do, thời điểm và tham chiếu bản trước. Một lịch hẹn tiếp theo được đổi giờ | Việc đổi giờ chỉ sửa lịch và phân bổ liên quan. Cả dấu vết `v1 → v2` và bản hiện hành `v2` vẫn truy được theo quyền; không phát sinh bản kết quả mới, không xóa bản cũ và không đưa nội dung kết quả vào thông báo đổi lịch |

Các ca này không yêu cầu người điều phối tự quyết định hai hồ sơ có phải cùng người, tự phê duyệt hoàn tiền hoặc tự điều chỉnh kết quả. Đó là đầu vào hoặc công việc của các vai trò có thẩm quyền riêng.

## 10. Theo dõi hiệu quả và chốt các chính sách còn mở

### Chỉ số vận hành nên tách rõ

- **Mức lấp lịch:** phút đã phân bổ cho một nguồn lực chia phút khả dụng sau ngoại lệ trong cùng phạm vi đo. Nêu rõ có tính khoảng đệm và giữ chỗ tạm hay không.
- **Mức sử dụng thực tế:** phút nguồn lực thực sự bị chiếm chia phút khả dụng; tách thời gian phục vụ, chuẩn bị lại và thời gian kéo dài nếu cần phân tích nguyên nhân.
- **Tỷ lệ vắng hẹn:** số lịch vắng trên tập lịch đến hạn đủ điều kiện đo; không đưa lịch đã hủy đúng hạn vào mẫu số nếu chính sách đo loại trừ.
- **Tỷ lệ đổi do cơ sở:** số lịch phải thay đổi vì nguồn lực trên tập lịch đã xác nhận trong kỳ; tách khỏi đổi theo yêu cầu người bệnh.
- **Thời gian chờ chỗ:** từ lúc yêu cầu hợp lệ đến khung được cung cấp hoặc đến khi phục vụ; hai khoảng này khác nhau và cần đặt tên riêng.
- **Xung đột:** tách yêu cầu bị chặn hợp lệ khỏi lịch đã xác nhận nhưng sau đó phát hiện thiếu nguồn lực. Một hệ thống chặn trùng tốt có thể ghi nhận nhiều lần từ chối mà không có đặt trùng thực tế.

Ví dụ trong dữ kiện mục 8, chỉ hai lịch ban đầu chiếm phòng `2 × 40 = 80` phút trên 240 phút khả dụng, tức khoảng `33,3%` theo phút chiếm có kế hoạch, đã tính phần chuẩn bị lại. Con số này không đồng nghĩa còn `66,7%` số khung có thể nhận ngay, vì phải xét nhân sự và thiết bị cùng lúc.

### Các quyết định BA cần đưa ra bàn chốt

Trước khi chốt đặc tả, cần có chủ sở hữu và câu trả lời cho các điểm sau:

1. Dịch vụ nào gán nguồn lực cụ thể ngay, dịch vụ nào cho giữ công suất nhóm?
2. Khoảng đệm áp dụng cho nguồn lực nào và ai được sửa mẫu thời lượng?
3. Ai có quyền tạo ngoại lệ lịch, điều chuyển lịch đã xác nhận và phê duyệt thay đổi ngoài kế hoạch?
4. Quy tắc giữ chỗ, hết hạn, gia hạn và chống gửi lặp là gì?
5. Đổi lịch có giữ được lịch cũ cho đến khi chuyển thành công không?
6. Đến trễ, vắng hẹn, phục vụ kéo dài và năng lực dành riêng được xử lý ra sao?
7. Khi hủy, phần nào giải phóng ngay, phần nào phải chờ xác nhận, phần nào chuyển viện phí hoặc đối chiếu quyền lợi?
8. Hệ thống nào là nguồn chính cho định danh người bệnh, ca nhân sự, tình trạng thiết bị và trạng thái thực hiện?
9. Khi dữ liệu giữa các hệ thống chưa đồng bộ, có dừng xác nhận không, ai xử lý và cách phát hiện sai lệch thế nào?
10. Ai được xem chi tiết, ai chỉ xem công suất, thời gian lưu vết và phạm vi truy cập là gì?

Một đặc tả tốt không chỉ vẽ được các ô lịch. Nó phải chứng minh rằng mỗi cam kết đã nhận có tổ hợp nguồn lực hợp lệ, mọi thay đổi có trách nhiệm xử lý và lịch sử vẫn nối được với lượt khám, chỉ định, kết quả, viện phí mà không đánh đồng các đối tượng đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ tìm phòng trống rồi xác nhận dịch vụ | Bỏ điều kiện nhân sự và thiết bị; lịch đã hứa có thể không thực hiện được | Xét giao của toàn bộ khoảng chiếm. Sai: nhận 08:45 vì phòng trống. Đúng: loại vì thiết bị cần đến 09:20, giao bảo trì 09:00–09:30 |
| Chống trùng bằng cách so giờ bắt đầu hoặc giờ kết thúc dịch vụ | Hai lịch khác giờ bắt đầu vẫn chiếm chung phòng; khoảng đệm bị bán lại | Dùng khoảng nửa kín của từng nguồn lực và điều kiện giao nhau. Sai: phòng trống lúc 08:30. Đúng: phòng của `LH-GA` chỉ hết chiếm lúc 08:40 |
| Thấy ô trống là báo đã đặt; xác nhận từng nguồn lực riêng | Dữ liệu tìm kiếm có thể đã cũ và thao tác cạnh tranh tạo phân bổ thiếu | Kiểm tra lại lúc giữ/xác nhận, bảo đảm kết quả toàn bộ hoặc không có; hai yêu cầu cùng tổ hợp sức chứa 1 chỉ tối đa một yêu cầu thắng |
| Bấm lại sau mất mạng tạo thêm lịch hoặc giữ chỗ cũ hết hạn vẫn chặn công suất | Không định danh lần xử lý và không xét hạn giữ theo thời gian hiện tại | Gắn mã chống lặp với nội dung yêu cầu; tra lại kết quả đã có. Bỏ quyền giữ đã hết hạn khỏi kiểm tra xung đột dù bản ghi còn tồn tại, không hồi sinh giữ chỗ cũ khi xác nhận |
| Giải phóng lịch cũ trước khi tìm được lịch mới | Đổi thất bại làm mất cam kết đang có; người bệnh không còn chỗ nào | Giữ lịch cũ đến khi chuyển được toàn bộ tổ hợp. Sai: thông báo đổi ngay sau tìm kiếm. Đúng: chỉ thông báo thành công sau xác nhận chuyển |
| Hủy lịch là xóa hồ sơ, chỉ định, kết quả hoặc đánh dấu hoàn toàn bộ giá dịch vụ | Trộn các vòng đời; mất lưu vết và có thể báo hoàn cả khoản chưa từng được thu | Giải phóng đặt chỗ theo quyền, giữ liên kết và lịch sử; mở công việc đối chiếu riêng. Với ca 1.000.000 đồng ở mục 9, yêu cầu hoàn 300.000 đồng đã thu; 700.000 đồng mới dự kiến phải điều chỉnh dự kiến, không gọi là khoản đã hoàn |
| Cho người xem công suất xem tên/kết quả của mọi người; gộp hồ sơ làm mất lịch cũ | Đồng nhất quyền xem lịch với quyền xem dữ liệu chuyên môn, hoặc ghi đè định danh thiếu ánh xạ | Cấp quyền theo nhiệm vụ/phạm vi, trả lý do tối thiểu. Sau gộp đã được xác minh, giữ ánh xạ mã cũ và rà soát xung đột hiện diện; đổi lịch không sửa bản kết quả `v1 → v2` |

## Bài thực hành

Năm bài dùng dữ kiện chung ở mục 8.1, gồm `LH-GA`, `LH-GB`, sức chứa 1, múi giờ `Asia/Ho_Chi_Minh`, khoảng chiếm 40/30/35 phút và bước giờ 15 phút. **Mỗi bài là một nhánh độc lập**, bắt đầu lại từ dữ kiện chung rồi thêm đúng dữ kiện của bài đó; không cần lấy kết quả một bài khác và không cộng dồn lịch, ngoại lệ hoặc khoản tiền giữa các nhánh.

1. **Tìm tổ hợp khả thi.** Đầu vào: chỉ hai lịch ban đầu, chưa có giữ chỗ mới; `YC-G01` muốn bắt đầu không trước 08:30. Đầu ra: giờ bắt đầu sớm nhất, bảng từng mốc 15 phút bị loại trước đó kèm ít nhất một xung đột cụ thể và ba khoảng chiếm của phương án thành công.
2. **Phân biệt công suất và chặn trên.** Đầu vào: chỉ dữ kiện chung, buổi mở 240 phút, hai lịch đã xác nhận. Đầu ra: số lượt từ phép chia danh nghĩa 240/30; chặn trên thô của tổng số lượt từ phút khả dụng và khoảng chiếm từng nguồn lực, chưa xét cách các khoảng trống bị chia cắt; giải thích vì sao cả hai con số chưa phải số chỗ mới có thể cam kết.
3. **Cạnh tranh cùng tổ hợp.** Đầu vào: chỉ hai lịch ban đầu; `YC-G01` và `YC-G02` của hai người khác nhau đồng thời chọn 10:30 trên cùng ba nguồn lực. Sau cạnh tranh, giả sử `YC-G01` được xác nhận. Đầu ra: kết quả hợp lệ cho cả hai yêu cầu, giờ sớm nhất không trước 10:30 và ba khoảng chiếm có thể đề xuất cho `YC-G02`; nêu trạng thái của yêu cầu thua và cách ngăn phân bổ một phần.
4. **Nguồn lực ngừng phục vụ.** Đầu vào: hai lịch ban đầu cùng lịch của `YC-G01` đã xác nhận 10:30–11:00, chiếm phòng đến 11:10; chưa có `YC-G02`. Phòng ngừng sử dụng 10:45–11:30, không có nguồn lực thay thế. Đầu ra: danh sách lịch bị ảnh hưởng, đánh giá khả năng xếp một giờ muộn hơn trong cùng buổi và trạng thái công việc/thông báo đúng khi chưa tìm được chỗ mới.
5. **Hủy có liên kết viện phí.** Đầu vào: hai lịch ban đầu cùng lịch của `YC-G01` lúc 10:30, đã thu tiền trước nhưng chưa thực hiện; không có ngoại lệ đóng phòng. Người bệnh yêu cầu hủy; bài này không cho mức phí, chứng từ hay chính sách hoàn cụ thể. Đầu ra: bảng các đối tượng được thay đổi/không được xóa, việc tài chính còn mở, nguồn xác định phần người bệnh/bảo hiểm/bên khác chịu và dữ kiện còn thiếu trước khi chốt số tiền hoàn. Không tự lấy mức tiền của ca độc lập ở mục 9 để điền vào bài này.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Giờ sớm nhất là **10:30**.

| Mốc xét | Một lý do loại hoặc kết quả |
|---|---|
| 08:30 | Phòng còn bị `LH-GA` chiếm đến 08:40; thiết bị cũng còn bị chiếm đến 08:35 |
| 08:45 | Thiết bị cần 08:45–09:20, giao với bảo trì 09:00–09:30 |
| 09:00 | Thiết bị đang bảo trì; khoảng cần dùng còn giao với `LH-GB` từ 09:30 |
| 09:15 | Thiết bị cần 09:15–09:50, giao với bảo trì và lịch `LH-GB` |
| 09:30 | Trùng lịch `LH-GB` trên cả ba nguồn lực |
| 09:45 | Trùng `LH-GB`; nhân sự còn cần đến 10:15 nên giao với giờ nghỉ |
| 10:00 | Nhân sự đang nghỉ; phòng và thiết bị cũng chưa được giải phóng ngay lúc 10:00 |
| 10:15 | Nhân sự cần 10:15–10:45, giao với giờ nghỉ đến 10:30 |
| 10:30 | Hợp lệ: phòng 10:30–11:10, nhân sự 10:30–11:00, thiết bị 10:30–11:05 |

Các khoảng trống 08:40–09:30 của phòng và 08:30–09:30 của nhân sự không đủ để kết luận có thể nhận lúc 08:45, vì thiết bị có lịch bảo trì cắt ngang khoảng cần dùng. Phải đạt đồng thời trên cả tổ hợp, không chỉ tại thời điểm bắt đầu.

**Bài 2.** Phép chia danh nghĩa cho `240 / 30 = 8` lượt, bỏ qua khoảng đệm, nghỉ, bảo trì và sự giao nhau giữa các lịch.

Chặn trên thô cho tổng số lượt trong buổi, trước khi xét cách xếp và các lịch cố định:

```text
Phòng:     floor(240 / 40) = 6 lượt
Nhân sự:   floor(210 / 30) = 7 lượt  (đã trừ 30 phút nghỉ)
Thiết bị:  floor(210 / 35) = 6 lượt  (đã trừ 30 phút bảo trì)
Chặn trên theo ba nguồn lực = min(6, 7, 6) = 6 lượt
```

Đây là chặn trên cho **tổng số lượt**, gồm cả hai lịch đã có, không phải 6 lượt mới còn nhận được. Chặn trên chưa chứng minh xếp được 6 lượt: ca nghỉ, bảo trì, các lịch cố định và bước giờ 15 phút chia nhỏ khoảng trống. Muốn biết còn đặt được bao nhiêu, phải thực sự tìm các tổ hợp khả thi theo ràng buộc, không lấy 6 trừ 2 rồi hứa còn 4 chỗ.

**Bài 3.** Chỉ một yêu cầu có thể giữ hoặc xác nhận thành công ở 10:30 trên tổ hợp này. Nếu `YC-G01` thắng và được xác nhận, phòng bị chiếm đến 11:10. Các mốc 10:45 và 11:00 không hợp lệ; mốc kế tiếp phù hợp là **11:15**. Khi đó phòng bị chiếm 11:15–11:55, nhân sự 11:15–11:45, thiết bị 11:15–11:50, đều trong giờ khả dụng và không trùng lịch khác. Kết quả của yêu cầu thua phải chỉ rõ chưa xác nhận, không để lại nguồn lực bị giữ lẻ. Đề xuất 11:15 vẫn phải được kiểm tra lại và giữ/xác nhận, chưa phải một lịch đã nhận cho `YC-G02`.

**Bài 4.** Chỉ lịch của `YC-G01` bị ảnh hưởng trong danh sách này: phòng cần 10:30–11:10, giao với ngoại lệ 10:45–11:30. Hai lịch `LH-GA`, `LH-GB` kết thúc chiếm phòng trước ngoại lệ. Không được báo đã đổi nếu chưa tìm và xác nhận được chỗ mới. Với dữ kiện không có phòng thay thế, giờ bắt đầu sau khi phòng mở lại là 11:30 nhưng chiếm phòng đến 12:10, vượt giờ hoạt động. Vì vậy không có phương án muộn hơn trong buổi theo cấu hình đã cho; phải chuyển điều phối xử lý một khung khác, không tự kéo dài giờ hoặc bỏ khoảng đệm. Lịch nằm trong danh sách ảnh hưởng và công việc điều phối còn mở cho đến khi có kết quả xử lý hợp lệ.

**Bài 5.** Tách kết quả hủy lịch khỏi kết quả tài chính:

| Đối tượng / công việc | Xử lý cần có |
|---|---|
| Yêu cầu hủy và lịch hẹn | Lưu người yêu cầu, lý do, thời điểm, người xử lý và chuyển trạng thái theo luồng hủy có quyền |
| Ba đặt chỗ chưa sử dụng | Giải phóng cả tổ hợp theo chính sách; không để lại giữ lẻ |
| Hồ sơ người bệnh, lượt khám và lịch sử | Giữ định danh, liên kết và dấu vết; không xóa vì lịch bị hủy |
| Chỉ định và kết quả | Trạng thái chỉ định theo quyết định hủy/không thực hiện có thẩm quyền; không tự xóa chỉ định hay kết quả |
| Viện phí và đối chiếu quyền lợi | Tạo hoặc liên kết việc đối chiếu, tách tiền đã thu, phần từng bên dự kiến/xác nhận chịu và khoản hoàn/bù trừ; chưa đánh dấu đã hoàn |

Số tiền người bệnh chịu, bên bảo hiểm hoặc bên chi trả khác chịu phải dựa trên chứng từ, điều kiện quyền lợi, kết quả xác nhận và chính sách hủy áp dụng. Cần biết cụ thể giá áp dụng, khoản đã thu của từng bên, tình trạng xác nhận quyền lợi, khoản đã thanh toán/đối soát và người phê duyệt. Đề bài chưa cung cấp nên không thể tự tính tiền hoàn. Việc giải phóng nguồn lực có thể hoàn tất trước khi công việc tài chính hoàn tất, hai trạng thái phải hiển thị riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lịch hẹn đã xác nhận không chứng minh rằng đã có lượt khám, chỉ định hoàn tất hoặc kết quả?
2. Hai khoảng chiếm `[08:00, 08:40)` và `[08:40, 09:20)` có chồng lấn không? Điều gì thay đổi nếu giờ bắt đầu chỉ được chọn theo bước 15 phút?
3. Một nguồn lực được giữ công suất ở cấp nhóm thay vì gán đích danh. Vì sao chỉ đếm số thành viên của nhóm chưa đủ để xác nhận lịch?
4. Giữ chỗ đã hết hạn nhưng bản ghi chưa được tác vụ nền dọn. Hệ thống có được dùng giữ chỗ đó để xác nhận hoặc tiếp tục chặn công suất không? Vì sao?
5. Vì sao không thể suy ra số chỗ còn nhận được chỉ từ tỷ lệ lấp lịch của phòng?
6. Sau khi hai hồ sơ được xác minh và gộp, hai lịch có nguồn lực khác nhau nhưng thời gian hiện diện chồng lấn cần được xử lý thế nào? Điều gì không được tự làm?
7. Tài khoản điều phối có quyền đổi lịch. Quyền đó có cho phép xem hoặc sửa bản kết quả đã điều chỉnh, hay tự chốt khoản hoàn của bên bảo hiểm không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Lịch hẹn là cam kết phục vụ; lượt khám ghi nhận tiếp nhận, chỉ định ghi nhận yêu cầu dịch vụ, kết quả có vòng đời sau thực hiện. Phải kiểm tra trạng thái và liên kết của từng đối tượng, vì xác nhận lịch không thực hiện thay các bước đó.
2. Không chồng lấn vì mốc kết thúc bị loại khỏi khoảng nửa kín thứ nhất. Nếu chỉ chọn theo bước 15 phút thì 08:40 không phải mốc hợp lệ, cần xét từ 08:45 và vẫn kiểm tra đủ nguồn lực; không làm tròn xuống 08:30.
3. Thành viên có thể khác điều kiện thực hiện, lịch làm việc hoặc cùng phụ thuộc một thiết bị. Phải chứng minh mọi cam kết có thể gán được tổ hợp đủ điều kiện; số lượng nhóm không bảo đảm tính khả thi.
4. Không dùng quyền giữ đã hết hạn để xác nhận và không tiếp tục chặn chỉ vì bản ghi còn tồn tại. Quyết định dựa trên thời hạn theo đồng hồ hệ thống; muốn xác nhận phải tìm/kiểm tra và lấy quyền giữ hợp lệ, tránh giữ công suất ảo.
5. Tỷ lệ lấp lịch là tổng phút trong một phạm vi đo, không thể hiện cách khoảng trống bị chia cắt hoặc mức sẵn sàng của nhân sự, thiết bị. Vì vậy phòng còn nhiều phút trống vẫn có thể không có một tổ hợp đủ dài để nhận thêm.
6. Rà soát trên định danh hợp nhất, phát hiện xung đột hiện diện và giao điều phối xử lý theo quyền; giữ ánh xạ mã cũ và lịch sử. Không tự xóa một lịch, tự gộp hai lượt khám hoặc bỏ kiểm tra chỉ vì nguồn lực khác nhau, vì người bệnh vẫn không thể hiện diện hai nơi cùng lúc.
7. Không. Quyền đổi lịch chỉ áp dụng cho lịch và phân bổ trong phạm vi được giao; xem/sửa kết quả và phê duyệt tài chính cần quyền, quyết định và lưu vết riêng. Việc đổi giờ không làm mất đường truy vết phiên bản kết quả hoặc biến khoản chi trả dự kiến thành khoản đã được bảo hiểm chấp nhận.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dịch vụ có phiên bản mẫu, nguồn lực đủ điều kiện và khoảng chiếm riêng, gồm khoảng đệm đã được phê duyệt.
- [ ] Khoảng thời gian được so sánh cùng múi giờ, dùng quy tắc biên rõ ràng; kiểm thử cả hai khoảng liền kề và khác giờ bắt đầu nhưng giao nhau.
- [ ] Mọi phương án được xét đồng thời trên phòng, nhân sự, thiết bị và thời gian hiện diện của người bệnh; sức chứa không bị vượt ở bất kỳ đoạn giao nào.
- [ ] Ca nghỉ, bảo trì, đóng phòng, vị trí và bước giờ được áp dụng cho toàn bộ khoảng chiếm; 08:45 của bộ dữ liệu mẫu phải bị loại.
- [ ] Hai yêu cầu cạnh tranh ở 10:30 cho kết quả tối đa một yêu cầu thành công và không có phân bổ một phần.
- [ ] Giữ chỗ hết hạn không còn quyền xác nhận/chặn công suất; dữ liệu đổi sau lúc giữ được kiểm tra lại trước xác nhận.
- [ ] Gửi lại cùng mã chống lặp và nội dung sau mất phản hồi trả lại cùng lịch, không tăng số phân bổ; nội dung khác cùng mã bị phát hiện.
- [ ] Đổi lịch thất bại giữ nguyên cam kết cũ; ngoại lệ đóng phòng trong ca mẫu tạo danh sách ảnh hưởng và không báo đã đổi khi chưa có chỗ mới.
- [ ] Sau gộp hồ sơ đã được xác minh, phát hiện chồng lấn hiện diện, giữ ánh xạ mã và không tự xóa lịch/lượt khám.
- [ ] Hủy dịch vụ đã thu tiền giải phóng nguồn lực đúng, tách việc hoàn/đối chiếu còn mở và phân biệt khoản từng bên đã trả, dự kiến hoặc xác nhận chịu.
- [ ] Đổi/hủy lịch không xóa hoặc sửa phiên bản kết quả; dấu vết điều chỉnh và bản hiện hành vẫn truy được theo quyền, thông báo không chứa dữ liệu thừa.
- [ ] Kiểm thử người ngoài phạm vi và người chỉ xem công suất không nhận danh tính/kết quả không được phép; nhật ký truy được người, thời điểm, lý do và thay đổi.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của **HL7 FHIR R4 v4.0.1**, dùng để đối chiếu mô hình thông tin và ranh giới nghiệp vụ. Bài học không coi FHIR là cơ chế tự động chống đặt trùng hay quy định về thời lượng, hoàn phí và quyền lợi bảo hiểm; các chính sách đó phải được cơ sở xác lập và kiểm chứng riêng.

1. [HL7 FHIR R4 — Schedule](https://hl7.org/fhir/R4/schedule.html). Tra cứu phạm vi lịch khả dụng, các nguồn lực tham gia và việc phải xét nhiều lịch nguồn lực; phần Scope and Usage giải thích cách tách khả dụng khỏi chi tiết cuộc hẹn để hỗ trợ hạn chế truy cập.
2. [HL7 FHIR R4 — Slot](https://hl7.org/fhir/R4/slot.html). Tra cứu khoảng thời gian rảnh/bận, trạng thái không khả dụng và sức chứa của một khung; phần Scope and Usage lưu ý không phải mọi bài toán lập lịch phức tạp đều được giải chỉ bằng Schedule và Slot.
3. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html). Tra cứu lịch hẹn, các bên tham gia, trạng thái và quan hệ với Encounter; phần quy trình nêu việc thấy khả dụng chưa bảo đảm đặt được vì còn điều kiện và nguồn lực khác.
4. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html). Tra cứu ranh giới xác thực, phân quyền và lưu vết truy cập/thay đổi. Dùng để kiểm tra quyền xem lịch chi tiết và nhật ký; FHIR không thay thế hệ thống bảo mật hoặc chính sách truy cập của cơ sở.
