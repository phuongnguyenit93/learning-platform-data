# Tìm khung giờ theo dịch vụ, cơ sở và tài nguyên phục vụ

> **Trọng tâm bài học:** Tính khung giờ từ giao của các lịch nguồn lực, xét đủ khoảng chiếm dụng và múi giờ của cơ sở, không chỉ nhìn ô trống lúc bắt đầu. **Nguyên tắc cốt lõi:** Một kết quả hiển thị chỉ là phương án tại thời điểm kiểm tra; muốn cấp giữ phải kiểm tra lại và dành đủ toàn bộ tổ hợp nguồn lực theo cùng một quyết định công suất.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt khung giờ ứng viên, giữ chỗ và lịch hẹn được xác nhận, nêu được việc mỗi bước có hoặc không làm thay đổi công suất.
2. Tính và giải thích đúng sáu giờ bắt đầu trong ca DV-HT01 từ lịch H1, Q1, Q2, kể cả 10 phút giải phóng sau phiên.
3. Đối chiếu giờ cơ sở với UTC, xác định biên ngày tìm theo múi giờ cơ sở và phát hiện đầu vào thời gian chưa đủ nghĩa.
4. Viết tiêu chí nghiệm thu cho mất nguồn lịch, xung đột giữ chỗ và cập nhật danh sách theo toàn khoảng chồng lấn.
5. Thiết kế đầu ra tìm giờ tối thiểu, tách thông tin khả dụng khỏi hồ sơ người bệnh, nghĩa vụ viện phí và quyền lợi bảo hiểm.

Trong hệ thống vận hành cơ sở y tế, một ô trống trên lịch của nhân sự chưa đủ để kết luận có thể nhận lịch hẹn. Dịch vụ phải được mở tại đúng cơ sở, có đủ các nguồn lực bắt buộc trong toàn bộ thời gian chiếm dụng và được phép đặt qua kênh đang sử dụng. Khung giờ tìm được vẫn có thể thay đổi trước khi người dùng giữ chỗ.

Bài học tập trung vào việc xác định và giải thích **khung giờ khả thi về vận hành**. Thời lượng, sức chứa và quy tắc dưới đây đều là cấu hình giả lập phục vụ học tập, không phải định mức chuyên môn hay hướng dẫn chẩn đoán, điều trị.

## 1. Đầu ra của bước tìm khung giờ

Một kết quả hữu ích phải trả lời được:

- Dịch vụ nào, theo phiên bản danh mục nào, được cung cấp tại cơ sở nào?
- Khoảng thời gian nào đáp ứng đồng thời các ràng buộc bắt buộc?
- Giờ người dùng nhìn thấy thuộc múi giờ nào? Thời gian kết thúc phiên khác thời điểm giải phóng tài nguyên như thế nào?
- Kết quả được tính từ dữ liệu cập nhật đến đâu?
- Người dùng mới đang xem phương án, đã giữ được chỗ hay đã có lịch hẹn được xác nhận?

Không lấy số lượng ô trống làm tiêu chí duy nhất. Danh sách ngắn nhưng đúng, có trạng thái độ mới và không lộ thông tin của người khác có giá trị hơn một danh sách dài phải từ chối ở bước tiếp theo.

### 1.1. Các đối tượng cần phân biệt

| Đối tượng | Ý nghĩa trong luồng tìm giờ | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Danh tính và liên kết hồ sơ của một người khi quy trình cần định danh | Xem khung giờ không có nghĩa được xem hồ sơ |
| Danh mục dịch vụ | Mã dịch vụ, cơ sở cung cấp, hiệu lực và cấu hình đặt lịch | Có trong danh mục không đồng nghĩa đang mở đặt |
| Lịch nguồn lực | Khoảng mở, đóng, nghỉ và trạng thái công suất của nhân sự, quầy, phòng hoặc thiết bị | Không phải danh sách hồ sơ của người đã đặt |
| Khung giờ ứng viên | Một phương án đáp ứng bộ điều kiện tại thời điểm tính | Chưa phải chỗ đã dành riêng |
| Giữ chỗ | Quyền chiếm dụng tạm thời theo chính sách, có hạn hết hiệu lực | Chưa mặc nhiên là lịch hẹn được xác nhận |
| Lịch hẹn | Sự sắp xếp cho một thời điểm, các bên và nguồn lực liên quan | Không tự tạo lượt khám đã diễn ra |
| Lượt khám | Bản ghi về quá trình tiếp nhận hoặc thực hiện thực tế theo quy trình của cơ sở | Không tồn tại chỉ vì có kết quả tìm giờ |
| Chỉ định và kết quả | Các đối tượng riêng của quy trình cung cấp dịch vụ | Không được tự sinh hoặc sửa khi tìm lịch |

FHIR R4 cung cấp các khái niệm tham khảo: **Schedule** tổ chức thời gian có thể đặt của nguồn lực; **Slot** biểu diễn khoảng thời gian và trạng thái bận/rảnh; **Appointment** mô tả lịch hẹn. Tài liệu Schedule cũng nêu việc tách thông tin khả dụng khỏi thông tin lịch hẹn để hỗ trợ giới hạn truy cập. Đây là cách đối chiếu khái niệm, không bắt buộc mọi hệ thống phải lưu dữ liệu đúng mô hình này. [HL7 FHIR R4 Schedule](https://hl7.org/fhir/R4/schedule.html), [HL7 FHIR R4 Slot](https://hl7.org/fhir/R4/slot.html), [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html).

### 1.2. Hiển thị, giữ chỗ và xác nhận

Ba thông báo sau có ý nghĩa khác nhau:

1. **“Có thể chọn 09:10 theo dữ liệu kiểm tra lúc 17:00.”** Danh sách tham khảo, chưa trừ công suất cho người đang xem.
2. **“Đã giữ 09:10 đến 17:03 theo giờ máy chủ.”** Hệ thống đã cấp quyền giữ tạm và ghi nhận hạn hết hiệu lực.
3. **“Lịch hẹn AP-001 đã được xác nhận.”** Quy trình xác nhận đã hoàn tất theo điều kiện của cơ sở.

Trong FHIR R4 Appointment, việc thấy thời gian khả dụng cũng không bảo đảm yêu cầu đặt lịch sẽ được chấp nhận; hệ thống có thể còn kiểm tra quyền và các nguồn lực khác. Thời hạn giữ, cách chống đặt trùng và điều kiện xác nhận của tình huống trong bài là **quy tắc thiết kế giả lập**, không phải cơ chế được FHIR tự động bảo đảm. [HL7 FHIR R4 Appointment, basic workflow](https://hl7.org/fhir/R4/appointment.html#12.10.1.1).

## 2. Những dữ kiện phải có trước khi tính

### 2.1. Ngữ cảnh yêu cầu

| Dữ kiện | Ví dụ giả lập | Mục đích |
|---|---|---|
| Mã dịch vụ | DV-HT01 | Tránh tìm bằng tên tự do dễ trùng |
| Cơ sở | CS-A | Giới hạn danh mục, giờ hoạt động và quyền |
| Khoảng tìm | Ngày 08/04/2030, từ 08:00 đến 10:00 tại CS-A | Xác định phạm vi ngày và giờ |
| Kênh đặt | Cổng tự phục vụ | Phân biệt công suất dành cho từng kênh |
| Múi giờ cơ sở | Asia/Ho_Chi_Minh | Diễn giải lịch hoạt động địa phương |
| Số đơn vị cần chiếm | Một phiên, một chỗ | Không dùng mặc định nếu yêu cầu có nhiều người hoặc nhiều đơn vị |
| Tùy chọn nguồn lực | Không chọn nhân sự cụ thể | Phân biệt yêu cầu bắt buộc với sở thích |
| Ngữ cảnh quyền | Vai trò và phạm vi cơ sở đã xác thực | Chỉ trả những phương án được phép xem và chọn |

Nếu người dùng chọn “bất kỳ nhân sự phù hợp”, hệ thống được tìm nhiều tổ hợp theo cấu hình. Nếu chọn đích danh một nhân sự, chỉ dùng tổ hợp đáp ứng lựa chọn đó. Không âm thầm đổi lựa chọn bắt buộc thành “bất kỳ” để có kết quả.

Khoảng tìm rỗng, ngày không hợp lệ hoặc múi giờ không xác định phải được xử lý thành lỗi đầu vào rõ ràng. Không dùng giờ của máy đang mở trình duyệt để tự đoán ngày tại cơ sở.

### 2.2. Cấu hình dịch vụ tại cơ sở

Không chỉ lưu một thời lượng chung theo mã dịch vụ. Bản phân tích cần làm rõ:

- Dịch vụ đang có hiệu lực trong ngày được tìm không?
- CS-A có cung cấp dịch vụ đó và có mở đặt qua kênh này không?
- Một phiên cần những loại tài nguyên nào, với số lượng bao nhiêu?
- Tài nguyên nào là bắt buộc; tài nguyên nào có thể thay thế cho nhau?
- Các thành phần có phải được dùng đồng thời không?
- Thời gian dành cho người dùng và thời gian chiếm dụng tài nguyên có khác nhau không?
- Có khoảng chuẩn bị hoặc khoảng giải phóng được cấu hình cho từng tài nguyên không?
- Bước nhảy giờ bắt đầu là bao nhiêu, neo theo mốc nào?
- Ngày nào được mở đặt; có hạn đặt trước, thời điểm ngừng nhận hoặc hạn mức theo kênh không?

Các giá trị phải đến từ cấu hình đã được người có thẩm quyền nghiệp vụ phê duyệt. Người phân tích không tự đặt thời lượng dựa trên tên dịch vụ hoặc suy luận về tình trạng của người bệnh.

Ví dụ cấu hình chỉ cho CS-A không được tự áp dụng sang CS-B. Một thay đổi thời lượng có hiệu lực tuần sau không được dùng để giải thích kết quả tìm của tuần trước.

### 2.3. Lịch và công suất nguồn lực

Cần phân biệt ít nhất các loại dữ liệu sau:

- Giờ cơ sở mở cửa và những ngoại lệ đóng cửa.
- Ca được công bố của nhân sự, quầy, phòng hoặc thiết bị.
- Khối chặn do nghỉ, tạm ngưng hoặc công việc vận hành khác.
- Công suất đã cấp cho lịch hẹn còn hiệu lực.
- Công suất đang bị giữ tạm, chưa hết hạn.
- Phần công suất dành riêng cho một kênh hoặc nhóm được phép.
- Trạng thái chưa biết do nguồn lịch không phản hồi.

Một tài nguyên được gắn với hai cơ sở vẫn là cùng một tài nguyên thực nếu dùng chung định danh. Không được đếm hai bản lịch như hai người hoặc hai thiết bị độc lập. Nếu việc di chuyển giữa cơ sở có khoảng chặn được phê duyệt, khoảng đó cũng phải tham gia tính khả dụng.

Không có dữ liệu bận khác với có xác nhận rảnh. Khi một lịch bắt buộc chưa đồng bộ, kết quả phải mang trạng thái “chưa xác minh”, hoặc không được phép chọn theo chính sách đã chốt. Không chuyển lỗi kết nối thành danh sách rảnh.

## 3. Từ nhiều lịch riêng lẻ đến một khung khả thi

### 3.1. Kiểm tra tổ hợp, không chỉ cộng số ô trống

Giả sử một phiên cần **một nhân sự và một quầy tại cùng cơ sở**, cùng phục vụ trong một khoảng. Các điều kiện mang quan hệ:

- **VÀ:** phải có cả nhân sự lẫn quầy.
- **HOẶC:** quầy Q1 hoặc Q2 đều được chấp nhận, nhưng chỉ cần một trong hai.
- **ĐÚNG CƠ SỞ:** quầy ở CS-B không bù được chỗ trống của CS-A.
- **ĐỦ TOÀN KHOẢNG:** đủ lúc bắt đầu nhưng thiếu trước khi kết thúc vẫn không hợp lệ.

Ví dụ, nhân sự rảnh 08:00–08:30 và quầy rảnh 08:30–09:00 không tạo thành một phiên 30 phút có thể diễn ra đồng thời. Cộng hai khoảng rảnh thành “còn 60 phút” sẽ tạo lịch không thực hiện được.

Khi nhiều tổ hợp cùng tạo ra một giờ bắt đầu, giao diện có thể gộp thành một dòng nếu người dùng không cần chọn tổ hợp. Phía hệ thống vẫn phải có ít nhất một tổ hợp khả thi để kiểm tra lại. Đừng đếm các tổ hợp dùng chung một nhân sự thành nhiều chỗ độc lập.

### 3.2. Quy ước biên khoảng và thời gian chiếm dụng

Trong bài dùng khoảng nửa mở **[bắt đầu, kết thúc)**: gồm thời điểm bắt đầu, không gồm thời điểm kết thúc.

Hai khoảng [08:00, 08:30) và [08:30, 09:00) không chồng lấn. Nếu có khoảng giải phóng sau phiên, khoảng giải phóng phải được đưa vào phần chiếm dụng trước khi so sánh.

Với mỗi tài nguyên r:

```text
Khoảng cần chiếm của r
  = [giờ bắt đầu phiên - thời gian chuẩn bị của r,
     giờ kết thúc phiên + thời gian giải phóng của r)

Hai khoảng [a, b) và [c, d) chồng lấn khi:
  a < d VÀ c < b
```

Một ứng viên chỉ được nhận nếu **toàn bộ** khoảng cần chiếm của từng tài nguyên nằm trong lịch mở hợp lệ của tài nguyên đó và không vượt công suất cho phép tại bất kỳ đoạn nào.

Nếu sức chứa là ba chỗ, không chỉ so tổng số đặt trong cả giờ. Phải xét số đơn vị cùng chiếm trong từng đoạn thời gian, kể cả giữ tạm còn hiệu lực. Việc có ba tổ hợp khả thi không tự chứng minh sức chứa là ba.

### 3.3. Thứ tự lọc dễ giải thích

1. **Kiểm tra quyền và dữ liệu yêu cầu.** Không truy vấn sâu các lịch ngoài phạm vi được phép.
2. **Chọn cấu hình có hiệu lực.** Dịch vụ, cơ sở, kênh và phiên bản quy tắc.
3. **Chọn tổ hợp tài nguyên hợp lệ.** Loại, số lượng, quan hệ cùng cơ sở và điều kiện thay thế.
4. **Xây dựng khoảng khả dụng thực tế.** Lấy lịch mở, áp dụng ngoại lệ, trừ khối chặn và công suất đang chiếm.
5. **Tạo giờ bắt đầu theo bước nhảy đã chốt.** Không làm tròn giờ người dùng chọn mà không báo.
6. **Thử toàn bộ khoảng chiếm dụng.** Bao gồm chuẩn bị và giải phóng, không chỉ phần hiển thị.
7. **Áp dụng giới hạn đặt.** Hạn mở đặt, hạn ngừng nhận, hạn mức kênh và điều kiện nghiệp vụ có sẵn.
8. **Gộp và sắp xếp kết quả.** Loại trùng theo cùng thời điểm thực, cơ sở và dịch vụ; giữ thông tin tổ hợp ở phía có quyền.
9. **Đính kèm độ mới và trạng thái.** Kết quả chỉ là khả dụng tại thời điểm kiểm tra.

Đây là một thứ tự phân tích đề xuất để tránh bỏ sót. Hệ thống triển khai có thể tối ưu thứ tự tính nhưng không được bỏ điều kiện bắt buộc.

```mermaid
flowchart TD
    A["Yêu cầu: dịch vụ, cơ sở, ngày giờ, kênh"] --> B{"Đầu vào và quyền hợp lệ?"}
    B -- "Không" --> X["Trả lỗi hoặc từ chối đúng phạm vi"]
    B -- "Có" --> C["Chọn cấu hình và tổ hợp tài nguyên"]
    C --> D["Hợp nhất lịch mở, ngoại lệ, bận và giữ tạm"]
    D --> E{"Đủ dữ liệu bắt buộc?"}
    E -- "Không" --> U["Chưa xác minh; không coi là rảnh"]
    E -- "Có" --> F["Tính giao khoảng và công suất toàn phiên"]
    F --> G["Trả khung khả thi kèm múi giờ và thời điểm tính"]
    G --> H["Người dùng chọn một khung"]
    H --> I["Bước giữ chỗ kiểm tra lại dữ liệu hiện tại"]
    I --> J{"Còn đủ điều kiện?"}
    J -- "Không" --> K["Báo khung đã thay đổi và tính lại"]
    J -- "Có" --> L["Cấp giữ tạm theo chính sách"]
```

## 4. Sản phẩm mẫu: tính và nghiệm thu sáu giờ bắt đầu

### 4.1. Dữ kiện

CS-A mở đặt cho **DV-HT01: phiên hỗ trợ hồ sơ trước tiếp nhận**. Đây là phiên hỗ trợ hành chính trong cơ sở y tế, không phải một hoạt động lâm sàng. Không cần truy xuất bệnh án để tìm các khung công khai.

Tất cả giờ trong bảng thuộc **ngày 08/04/2030, Asia/Ho_Chi_Minh, UTC+07:00**.

| Thành phần | Dữ kiện giả lập |
|---|---|
| Khoảng tìm và giờ mở CS-A | [08:00, 10:00) |
| Thời gian hiển thị một phiên | 20 phút |
| Chuẩn bị trước phiên | 0 phút |
| Giải phóng sau phiên | 10 phút cho cả nhân sự và quầy |
| Tổng chiếm dụng | 30 phút cho cả hai tài nguyên |
| Giờ bắt đầu được xét | Bội số 10 phút tính từ 08:00 |
| Nguồn lực bắt buộc | Một nhân sự H1 VÀ một trong hai quầy Q1, Q2 |
| H1 | Mở [08:00, 10:00), bị chặn [08:50, 09:10) |
| Q1 | Mở [08:00, 10:00), đã bị chiếm [08:40, 09:00) |
| Q2 | Chỉ mở [08:20, 09:30), không có khối bận khác |
| Công suất | Mỗi H1, Q1, Q2 có sức chứa một phiên tại một thời điểm |
| Kênh và hiệu lực | Dịch vụ đang mở cho cổng tự phục vụ ở CS-A; không có hạn mức riêng trong ca này |
| Quy tắc khác | Yêu cầu hợp lệ, ngày đã mở đặt; không có thời gian đặt trước tối thiểu bổ sung trong ca này |
| Thời điểm tính | 07/04/2030 lúc 17:00:00 UTC+07:00 |
| Tình trạng dữ liệu | Đã xác minh đủ ba lịch; chưa có giữ tạm nào ngoài dữ kiện nêu trên |

Không có nguồn lực thay thế cho H1. Hai quầy không được gộp thành một khoảng liên tục bằng cách chuyển quầy giữa phiên.

### 4.2. Tính theo từng tổ hợp

**Tổ hợp H1 + Q1**

- Trước khối bận: giao khoảng còn [08:00, 08:40).
- Sau khối bận: H1 chỉ rảnh lại từ 09:10; giao khoảng còn [09:10, 10:00).
- Đặt đoạn chiếm dụng dài 30 phút vào hai khoảng này theo lưới 10 phút.
- Giờ bắt đầu hợp lệ: **08:00, 08:10, 09:10, 09:20, 09:30**.

**Tổ hợp H1 + Q2**

- Giao khoảng trước khối chặn của H1: [08:20, 08:50).
- Giao khoảng sau khối chặn của H1: [09:10, 09:30).
- Khoảng đầu vừa đủ 30 phút, khoảng sau chỉ dài 20 phút.
- Giờ bắt đầu hợp lệ duy nhất: **08:20**.

### 4.3. Danh sách trả về

| Giờ hiển thị cho người dùng (UTC+07:00) | Khoảng chiếm cả hai nguồn lực (UTC+07:00) | Cùng khoảng chiếm ở UTC | Tổ hợp chứng minh khả thi |
|---|---|---|---|
| 08:00–08:20 | [08:00, 08:30) | [01:00Z, 01:30Z) | H1 + Q1 |
| 08:10–08:30 | [08:10, 08:40) | [01:10Z, 01:40Z) | H1 + Q1 |
| 08:20–08:40 | [08:20, 08:50) | [01:20Z, 01:50Z) | H1 + Q2 |
| 09:10–09:30 | [09:10, 09:40) | [02:10Z, 02:40Z) | H1 + Q1 |
| 09:20–09:40 | [09:20, 09:50) | [02:20Z, 02:50Z) | H1 + Q1 |
| 09:30–09:50 | [09:30, 10:00) | [02:30Z, 03:00Z) | H1 + Q1 |

Cả cột giờ cơ sở và cột UTC trong bảng đều thuộc **ngày 08/04/2030**; ký hiệu rút gọn chỉ dùng vì ngày và múi giờ đã được nêu rõ. Khi truyền dữ liệu, dùng dấu thời gian đầy đủ như mục 5, không gửi riêng chuỗi `01:00Z` để đại diện một lịch hẹn.

Có **sáu lựa chọn giờ bắt đầu**, không phải sáu chỗ có thể bán độc lập. Ví dụ, 08:00 và 08:10 dùng chung H1 trong phần thời gian chồng nhau. Khi một lựa chọn được giữ hoặc xác nhận, các lựa chọn khác phải được tính lại.

Giao diện tự phục vụ không nhất thiết công khai mã H1, Q1, Q2. Các mã này được dùng trong bài để người học kiểm chứng phép tính; người đặt có thể chỉ cần thấy dịch vụ, cơ sở, ngày và giờ.

### 4.4. Vì sao một số giờ bị loại?

| Giờ bắt đầu thử | Khoảng cần chiếm | Kết luận |
|---|---|---|
| 08:20 với Q1 | [08:20, 08:50) | Chạm vào khối bận Q1 từ 08:40, nên không hợp lệ với Q1; vẫn hợp lệ với Q2 |
| 08:30 với Q2 | [08:30, 09:00) | Giao khối chặn H1 [08:50, 09:10) |
| 08:40 | [08:40, 09:10) | Giao khối chặn H1; không có quầy nào khắc phục được |
| 09:00 | [09:00, 09:30) | H1 chưa rảnh trong [09:00, 09:10) |
| 09:10 với Q2 | [09:10, 09:40) | Vượt giờ Q2 đóng lúc 09:30 |
| 09:40 | [09:40, 10:10) | Phiên hiển thị kết thúc 10:00 nhưng phần giải phóng vượt 10:00 |

Trường hợp 08:20 với Q2 kết thúc chiếm dụng đúng 08:50 không đụng khối chặn H1 bắt đầu 08:50 theo quy ước nửa mở. Đây là kiểm tra biên cần được thống nhất giữa lịch vận hành và hệ thống đặt lịch.

### 4.5. Bộ quy tắc và tiêu chí nghiệm thu đầu-cuối

**Đầu vào:** Yêu cầu tìm DV-HT01 tại CS-A, ngày 08/04/2030 theo Asia/Ho_Chi_Minh, trong [08:00, 10:00), cùng toàn bộ cấu hình và lịch ở mục 4.1. **Đầu ra:** Danh sách đúng sáu dòng ở mục 4.3, kèm múi giờ, thời điểm tính 07/04/2030 17:00+07:00 và trạng thái `candidate`; không tạo giữ hay lịch hẹn chỉ vì tìm kiếm. Đây là bộ sản phẩm nghiệp vụ để người kiểm thử có thể đối chiếu độc lập, không phải quy định lâm sàng.

| Quy tắc thiết kế | Kết quả kiểm chứng được | Vì sao chọn thiết kế này? |
|---|---|---|
| R1. Một tổ hợp phải đủ H1 VÀ một quầy trong cùng toàn khoảng 30 phút | 08:20 chỉ có H1 + Q2; không chuyển từ Q1 sang Q2 giữa phiên | Ngăn ghép các mảnh lịch rảnh thành tổ hợp không thể thực hiện |
| R2. Tách 20 phút hiển thị khỏi 30 phút chiếm dụng | 09:30 hiển thị đến 09:50 nhưng cần khoảng chiếm dụng đến 10:00 khi được cấp giữ; 09:40 bị loại | Ngăn bán trùng 10 phút giải phóng và nhận phiên vượt giờ mở |
| R3. Dùng khoảng nửa mở và so thời điểm thực | Chiếm đến đúng 08:50 được kết thúc trước khối chặn bắt đầu 08:50; 08:00+07:00 và 01:00Z là cùng thời điểm | Tránh lỗi biên và trùng lựa chọn do khác cách biểu diễn giờ |
| R4. Tách tìm kiếm khỏi cấp giữ và kiểm tra lại mọi nguồn lực dùng chung | Một giữ H1 [09:10, 09:40) có thể làm mất cả ba lựa chọn buổi sau | Sáu dòng là các phương án thay thế, không phải sáu suất độc lập |
| R5. Trả dữ liệu tối thiểu theo quyền | Người đặt thấy giờ, dịch vụ, cơ sở và độ mới; không thấy người đang chiếm khung | Giải thích được khả dụng mà không cần mở bệnh án hoặc lộ lịch người khác |

Các tiêu chí dưới đây dùng cấu trúc **Cho trước (Given) – Khi (When) – Thì (Then)**. Các nhánh thay đổi dữ kiện được chạy độc lập từ bộ gốc, trừ khi tiêu chí ghi rõ đang tiếp nối một nhánh.

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| AC-01 | Đủ dữ kiện gốc mục 4.1, chưa có giữ khác | Tìm trong [08:00, 10:00) | Trả đúng 08:00, 08:10, 08:20, 09:10, 09:20, 09:30 kèm ngày, múi giờ và độ mới; không thay công suất |
| AC-02 | Dữ kiện gốc còn đúng ở ranh giới giữ | Người dùng yêu cầu giữ 08:20, kiểm tra lại vẫn đủ toàn bộ điều kiện | Cấp giữ đủ H1 + Q2 [08:20, 08:50), không dùng Q1; trả mã giữ và hạn hết hiệu lực theo máy chủ, chưa tuyên bố đã xác nhận lịch hẹn |
| AC-03 | Dữ kiện gốc, không có ngoại lệ mới | Thử 09:40 | Không trả ứng viên vì chiếm dụng đến 10:10 vượt lịch mở, dù phần hiển thị chỉ đến 10:00 |
| AC-04 | Sau danh sách gốc, một yêu cầu khác đã giữ H1 + Q1 [09:10, 09:40) và giữ còn hiệu lực | Người dùng yêu cầu giữ 09:10 | Từ chối giữ mới, không giữ một phần; tính lại còn 08:00, 08:10, 08:20 trong phạm vi gốc, không lộ người giữ trước |
| AC-05 | Nhánh AC-04 nhưng người dùng đã thu hẹp tìm thành [09:00, 10:00) | Tính lại sau xung đột | Trả rỗng trong phạm vi đã chọn; không tự chọn một giờ trước 09:00 hoặc đổi cơ sở |
| AC-06 | Lịch H1 hiện không truy cập được | Tìm mới hoặc yêu cầu giữ | Không báo đủ khả dụng đã xác minh; ca này chặn cấp giữ khi thiếu nguồn bắt buộc, trả thông báo chưa xác minh để thử lại |
| AC-07 | Cùng DV-HT01, CS-A và ngày; hai nguồn biểu diễn lần lượt 08:00+07:00 và 01:00Z | Chuẩn hóa và gộp giờ ứng viên | Nhận diện một thời điểm; không đếm thành hai giờ hoặc hai đơn vị công suất |

**Kết thúc luồng mẫu:** Nếu AC-02 thành công, lựa chọn từ bước tìm đã được kiểm tra lại và cấp giữ ở bước giữ; giữ có thời hạn đó được bàn giao sang quy trình xác nhận riêng. Nếu gặp AC-04, luồng kết thúc ở từ chối giữ và danh sách tính lại; người dùng phải chủ động chọn phương án khác. Cả hai nhánh đều không tự tạo lượt khám, chỉ định, kết quả hay khoản thu. Chi tiết nhánh cạnh tranh và ranh giới giữ được giải thích tại mục 6.

## 5. Múi giờ và cách hiểu ngày tìm

### 5.1. Phân biệt thời điểm và giờ địa phương

Một lịch hẹn cụ thể cần xác định được một thời điểm thực, không chỉ một chuỗi “08:00”.

Ví dụ của bài:

```text
Giờ cơ sở: 2030-04-08T08:00:00+07:00
Cùng thời điểm ở UTC: 2030-04-08T01:00:00Z
Múi giờ dùng để diễn giải lịch địa phương: Asia/Ho_Chi_Minh
```

RFC 3339 mô tả định dạng dấu thời gian có quan hệ rõ ràng với UTC qua ký hiệu Z hoặc độ lệch. Độ lệch trong một dấu thời gian không thay thế cho bộ quy tắc múi giờ của lịch địa phương. [RFC 3339, phần 4 và 5](https://www.rfc-editor.org/rfc/rfc3339).

Cần chốt trên giao diện:

- Ngày tìm là ngày theo cơ sở hay theo nơi người dùng đang ở?
- Hiển thị giờ cơ sở, giờ người dùng hay cả hai?
- Thông báo giữ chỗ, lịch hẹn và nhắc lịch có dùng cùng quy ước không?
- Nếu chuyển múi giờ làm thay đổi ngày, giao diện có hiển thị cả ngày mới không?

Trong bài, ngày tìm theo CS-A. Người dùng chọn ngày 08/04 thì hệ thống tạo biên đầu ngày và cuối ngày theo múi giờ CS-A rồi mới chuyển sang thời điểm dùng để truy vấn. Không lấy “00:00 UTC” làm đầu ngày tại mọi cơ sở.

### 5.2. Lịch định kỳ và ngoại lệ

“Thứ Hai mở 08:00–10:00 tại cơ sở” là quy tắc theo giờ địa phương. “Phiên đã đặt lúc 08:00 ngày 08/04” là một thời điểm đã xác định. Hai loại dữ liệu có mục đích khác nhau.

IANA duy trì cơ sở dữ liệu múi giờ, có cập nhật khi quy tắc địa phương về độ lệch hoặc giờ mùa hè thay đổi. Vì vậy, đối với lịch tương lai cần có quy trình dùng dữ liệu múi giờ phù hợp và xem xét lịch bị tác động khi quy tắc đổi. [IANA Time Zone Database](https://www.iana.org/time-zones).

Với cơ sở ở nơi có chuyển giờ mùa hè, một giờ địa phương có thể bị bỏ qua hoặc xuất hiện hai lần. Quy tắc đặt lịch phải quyết định cách xử lý giờ không tồn tại và giờ mơ hồ; không tự chọn một thời điểm theo mặc định của trình duyệt.

Nếu phát sinh thay đổi quy tắc thời gian sau khi lịch đã xác nhận, cần xử lý theo quy trình thay đổi có lưu vết và thông báo phù hợp. Không viết lại giờ đã cam kết chỉ vì vừa tính lại lịch định kỳ.

## 6. Độ mới của dữ liệu và kiểm tra lại khi giữ

### 6.1. Kết quả tìm là ảnh chụp có thời hạn

Đầu ra nội bộ nên có đủ thông tin truy vết, chẳng hạn:

```json
{
  "availabilityRef": "AV-001",
  "serviceId": "DV-HT01",
  "facilityId": "CS-A",
  "serviceConfigVersion": "7",
  "bookingRuleVersion": "5",
  "start": "2030-04-08T09:10:00+07:00",
  "end": "2030-04-08T09:30:00+07:00",
  "facilityTimeZone": "Asia/Ho_Chi_Minh",
  "computedAt": "2030-04-07T17:00:00+07:00",
  "verificationState": "verified",
  "selectionState": "candidate"
}
```

Đây là hợp đồng dữ liệu minh họa, **không phải JSON của một tài nguyên FHIR**. Phiên bản lịch nguồn lực và tổ hợp chiếm dụng có thể được lưu ở máy chủ sau mã tham chiếu thay vì gửi toàn bộ ra giao diện.

“Đã xác minh” chỉ mô tả dữ liệu đã được kiểm tra tại thời điểm tính. Nó không khóa nguồn lực và không chứng minh dữ liệu vẫn đúng khi người dùng chọn sau đó.

Đặc biệt:

- Thời gian cho phép dùng bộ nhớ đệm không phải thời gian được giữ chỗ.
- Mã tham chiếu kết quả không phải mã lịch hẹn.
- Thời gian đếm ngược trên trình duyệt không được tự gia hạn giữ tạm.
- Mọi thao tác sửa công suất cần dùng đồng hồ và trạng thái có thẩm quyền của hệ thống, không tin giờ từ máy người dùng.

### 6.2. Nhánh cạnh tranh trong tình huống

Giả sử sau khi trả danh sách:

1. Lúc 17:00:30 ngày 07/04, một yêu cầu khác giữ thành công H1 + Q1 cho phiên 09:10 ngày 08/04, chiếm [09:10, 09:40).
2. Giữ đó còn hiệu lực khi người dùng của AV-001 chọn 09:10 lúc 17:01.
3. Hệ thống kiểm tra lại và thấy H1 không còn đủ công suất.
4. Yêu cầu giữ mới bị từ chối với thông báo chung: **“Khung giờ vừa thay đổi. Vui lòng chọn khung khác.”**
5. Hệ thống tính lại trong phạm vi ban đầu, không công khai người đã giữ trước.

Lúc này, **cả 09:10, 09:20 và 09:30** đều không còn hợp lệ vì cùng chồng lấn H1 trong [09:10, 09:40). Chỉ loại riêng dòng 09:10 là sai. Ba lựa chọn 08:00, 08:10, 08:20 vẫn còn theo các dữ kiện khác không đổi.

Không tự chuyển người dùng sang 08:00. Nếu người dùng đã thu hẹp yêu cầu thành 09:00–10:00 thì kết quả mới trong phạm vi đó là rỗng; có thể đề nghị họ mở rộng khoảng tìm, không âm thầm thay đổi điều kiện.

### 6.3. Những điều phải được kiểm tra ở ranh giới giữ

Trước khi cấp giữ tạm, hệ thống cần kiểm tra theo dữ liệu hiện tại:

- Người dùng còn quyền đặt qua kênh và tại cơ sở này không?
- Cấu hình dịch vụ, giờ mở và ngoại lệ có thay đổi không?
- Tài nguyên nào thực sự được giữ; có đủ toàn bộ tổ hợp và toàn khoảng không?
- Có giữ khác còn hiệu lực hoặc lịch hẹn vừa xác nhận chen vào không?
- Có xung đột lịch của chính người đặt theo chính sách đã chốt không?
- Các nguồn dữ liệu bắt buộc có đủ độ tin cậy không?
- Yêu cầu gửi lặp có được nhận diện để không tạo thêm nhiều giữ cho cùng thao tác không?

Kiểm tra và ghi giữ phải được bảo vệ khỏi việc hai yêu cầu cùng vượt qua trước khi công suất được cập nhật. Mọi kênh dùng chung nguồn lực, kể cả quầy nội bộ và cổng tự phục vụ, phải tuân theo cùng điểm quyết định công suất. Nếu chỉ một kênh kiểm tra lại thì vẫn có thể đặt trùng.

Khi giữ nhiều tài nguyên, chỉ báo thành công khi có đủ tổ hợp. Nếu mới giữ được quầy nhưng không giữ được H1, phải hoàn tác hoặc giải phóng phần đã giữ theo quy trình lỗi; không để công suất treo mà trả thất bại chung.

Bài này xác định ranh giới nghiệp vụ và kết quả quan sát được. Cơ chế triển khai giữ, hết hạn, xác nhận và hủy là các bước kế tiếp, không được thực hiện chỉ bằng thao tác tìm giờ.

## 7. Quyền xem tối thiểu và giới hạn thông tin trả về

### 7.1. Người tìm giờ cần gì?

Một màn hình tự phục vụ thường chỉ cần:

- Tên dịch vụ được công bố.
- Cơ sở và thông tin địa điểm được phép hiển thị.
- Ngày, giờ bắt đầu, giờ kết thúc dự kiến và múi giờ.
- Trạng thái có thể chọn hoặc cần kiểm tra lại.
- Thời điểm cập nhật gần nhất và lời giải thích khi chưa thể xác minh.

Không trả kèm tên, số điện thoại, mã hồ sơ, nội dung chỉ định hoặc kết quả của người đã chiếm khung. Không đưa lý do nghỉ cá nhân hay thông tin vận hành nhạy cảm vào thông báo công khai.

Thông báo “nguồn lực không khả dụng” thường đủ cho người đặt. Điều phối viên có quyền phù hợp mới được xem nguyên nhân chi tiết như khối bảo trì hoặc ca chưa công bố. Cả hai phía vẫn phải được kiểm tra phạm vi ở máy chủ; ẩn một cột trên giao diện không tạo thành kiểm soát quyền.

### 7.2. Xem công suất không cần đọc bệnh án

Với DV-HT01, truy vấn công khai chỉ cần ngữ cảnh dịch vụ và cơ sở. Không yêu cầu người dùng nhập dữ liệu sức khỏe để tăng độ chính xác của phép tìm giờ.

Nếu một quy trình khác thực sự cần điều kiện đã xác thực, cần mô tả rõ:

- Điều kiện do nguồn có thẩm quyền nào cung cấp?
- Dữ liệu tối thiểu cần dùng là gì?
- Quyền nào cho phép kiểm tra?
- Khi chưa kiểm tra được, kết quả được đánh dấu thế nào?

Không dùng việc không đủ dữ liệu để suy ra người dùng không có quyền lợi. Không lấy tên dịch vụ hoặc khung giờ để suy luận tình trạng sức khỏe.

Nếu phát hiện xung đột với lịch của chính người đặt, thông báo trong đúng phiên đã xác thực và chỉ trong phạm vi được phép. Không tiết lộ lịch của người khác có hồ sơ gần giống, và không tự gộp hồ sơ để giải quyết xung đột.

### 7.3. Tách khả dụng khỏi nghĩa vụ tài chính

Tìm thấy giờ không xác nhận:

- Người bệnh đã thanh toán.
- Bảo hiểm chấp nhận chi trả.
- Cơ sở được thu một khoản cụ thể.
- Phần người bệnh hoặc bên bảo hiểm phải chịu đã được chốt.

Nếu màn hình có giá tham khảo, phải ghi rõ nguồn, hiệu lực và điều kiện; không biến nhãn “còn chỗ” thành cam kết giá hoặc quyền lợi. Phần trách nhiệm tài chính của người bệnh, bảo hiểm và bên tài trợ được xác định trong luồng viện phí hoặc đối chiếu quyền lợi có thẩm quyền.

Trong tình huống DV-HT01, **không tạo khoản thu, hóa đơn, chỉ định hoặc kết quả** khi người dùng chỉ tìm khung. Nếu sau này lịch hẹn liên kết dịch vụ đã thu tiền rồi bị hủy, cần quy trình hủy và hoàn riêng, không xử lý bằng cách xóa khung trên lịch.

## 8. Những kết quả rỗng và ngoại lệ cần phân biệt

| Tình huống | Cách hiểu đúng | Hành vi phù hợp |
|---|---|---|
| Đã kiểm tra đủ, không còn tổ hợp | Không có khung khả thi trong đúng điều kiện yêu cầu | Báo không có khung; cho phép người dùng chủ động đổi điều kiện |
| Dịch vụ không mở ở CS-A | Sai tổ hợp danh mục và cơ sở | Không giả lập lịch từ CS-B |
| Ngày chưa công bố | Chưa biết khả dụng của ngày đó | Báo lịch chưa mở, không nói “đã kín” |
| Lịch H1 không truy cập được | Thiếu nguồn dữ liệu bắt buộc | Báo chưa xác minh hoặc thử lại; không coi H1 rảnh |
| Người dùng không đủ quyền | Không được truy vấn hoặc chọn trong phạm vi này | Từ chối phù hợp, không lộ chi tiết lịch |
| Kết quả cũ | Có thể đúng lúc tính nhưng không còn đúng lúc chọn | Kiểm tra lại; có thể yêu cầu tìm mới |
| Tài nguyên ngừng hoạt động đột xuất | Ngoại lệ phải ưu tiên hơn lịch định kỳ đã mở | Loại ứng viên bị ảnh hưởng; lịch đã cam kết đi qua quy trình xử lý riêng |
| Đặt vượt công suất | Trường hợp ngoại lệ riêng, không phải “còn chỗ” thông thường | Chỉ qua chính sách và quyền đã được phê duyệt; tình huống của bài không cho phép |
| Đổi sang cơ sở khác | Thay điều kiện dịch vụ, địa điểm và lịch nguồn lực | Tìm lại theo cấu hình cơ sở mới, yêu cầu người dùng chọn |

Đối với danh sách phân trang, cùng một kết quả có thể thay đổi giữa hai lần tải. Phải giữ ngữ cảnh bộ lọc và độ mới của từng lần trả. Không dùng “không thấy ở trang đầu” để kết luận một ngày không còn khung.

## 9. Cách người phân tích kiểm chứng yêu cầu

Không cần lặp lại kỹ thuật BA cơ bản. Trọng tâm là chứng cứ nghiệp vụ của cơ sở y tế: phiên bản danh mục, ca được công bố, khối chặn, nguồn lực dùng chung và công suất có thẩm quyền.

### 9.1. Câu hỏi cần chốt với người quản lý lịch

1. Khung giờ hiển thị cho người dùng có bao gồm thời gian chuẩn bị và giải phóng không?
2. Một nguồn lực dùng chung nhiều cơ sở được nhận diện bằng mã nào?
3. Có công suất dành riêng cho từng kênh không, và ai được chuyển phần công suất đó?
4. Khi không truy cập được một lịch bắt buộc, hệ thống dừng hay trả phương án chưa xác minh?
5. Tổ hợp nào được phép thay thế; việc thay thế có cần người dùng chấp nhận không?
6. Ai được công bố, chặn hoặc mở lại lịch; thay đổi áp dụng từ khi nào?
7. Dữ liệu nào được phép hiển thị cho người đặt và điều phối viên?
8. Bước nào có quyền kiểm tra lại và cấp giữ trên toàn bộ tài nguyên?
9. Khi danh mục hoặc lịch đổi sau khi đã có cam kết, ai xử lý và lưu vết ra sao?

Không dùng câu trả lời “lễ tân xử lý sau” để bỏ qua việc xác định chủ thể quyết định và trạng thái đang chờ.

### 9.2. Các phép kiểm tra quan sát được

| Kiểm tra | Dữ kiện hoặc thay đổi | Kết quả cần quan sát |
|---|---|---|
| Tìm cơ sở ban đầu | Bộ dữ liệu mục 4 | Đúng sáu giờ bắt đầu, không suy ra sáu suất độc lập |
| Chọn 08:20 | Có cả Q1 và Q2 trong tập tìm | Có phương án qua Q2, không cấp Q1 sai |
| Kiểm tra biên | Q2 kết thúc chiếm lúc 08:50 | Không giao khối H1 bắt đầu 08:50 |
| Kiểm tra thời gian giải phóng | Thử bắt đầu 09:40 | Không hợp lệ dù giờ hiển thị kết thúc 10:00 |
| Giữ cạnh tranh | H1 + Q1 bị giữ [09:10, 09:40) | Cả 09:10, 09:20, 09:30 bị loại sau tính lại |
| Mất nguồn lịch | Lịch H1 trả lỗi | Không trả kết quả “đã xác minh, còn chỗ” |
| Quyền tối thiểu | Dùng tài khoản tự phục vụ | Không thấy mã hồ sơ hay người đã chiếm khung |
| Múi giờ | So sánh 08:00+07:00 với 01:00Z | Là cùng thời điểm, không tạo hai lựa chọn |
| Chỉ tìm kiếm | Gửi yêu cầu tìm, không gửi yêu cầu giữ | Không phát sinh giữ, lịch hẹn, lượt khám hoặc khoản thu |

Nhật ký phục vụ giải thích một quyết định nên ghi mã tương quan, điều kiện tìm, phiên bản quy tắc, trạng thái nguồn dữ liệu, thời điểm tính và nhóm lý do loại. Không sao chép bệnh án hoặc thông tin định danh của người đã đặt vào nhật ký tìm giờ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chỉ xem lịch H1 rồi trả mọi ô trống | Bỏ ràng buộc VÀ với quầy; người dùng chọn giờ không có nơi phục vụ | Tính theo từng tổ hợp H1 + Q1 hoặc H1 + Q2 trong toàn khoảng; chỉ trả khi có ít nhất một tổ hợp chứng minh được |
| Nhận 09:40 vì phiên hiển thị kết thúc 10:00 | Bỏ 10 phút giải phóng; công suất bị chiếm đến 10:10 ngoài lịch mở | Tách hai khoảng trong đặc tả và kiểm thử; Sai: kiểm 20 phút → Đúng: kiểm đủ 30 phút của cả H1 lẫn quầy |
| Loại 08:20 với Q2 vì kết thúc đúng 08:50 | Dùng hai đầu khoảng đều đóng, tạo xung đột giả tại điểm tiếp giáp | Thống nhất [bắt đầu, kết thúc); áp dụng `a < d VÀ c < b` và kiểm đúng trường hợp kết thúc bằng đầu khối chặn |
| Đếm hai quầy thành hai suất cùng giờ dù dùng chung H1 | Nhầm số tổ hợp với sức chứa độc lập; cấp vượt công suất nhân sự | Kiểm số đơn vị cùng chiếm theo từng tài nguyên; gộp các ứng viên cùng giờ nhưng không nhân công suất H1 |
| Gán “08:00” từ hai cổng là cùng giờ, hoặc tạo thêm một dòng cho 01:00Z | Thiếu ngày, múi giờ, cơ sở hoặc chưa chuẩn hóa thời điểm; so sai hoặc đếm trùng | Yêu cầu đủ ngữ cảnh, chuyển về cùng thời điểm để so; giữ múi giờ cơ sở để diễn giải lịch địa phương và ngày tìm |
| Coi một dòng đã hiển thị là chỗ đã dành; sau cạnh tranh chỉ xóa dòng 09:10 | Nhầm kết quả tìm với giữ; bỏ ảnh hưởng chồng lấn lên 09:20 và 09:30 | Kiểm tra lại và ghi đủ tổ hợp khi cấp giữ; tính lại mọi ứng viên bị ảnh hưởng bởi khoảng H1 [09:10, 09:40) |
| Khi lịch H1 lỗi thì mặc định rảnh và hiện “đã kín” nếu người dùng chọn thất bại | Trộn thiếu dữ liệu với hết công suất; trả lời không có chứng cứ | Tách `chưa xác minh` khỏi `không còn khung`; ca này không cấp giữ khi thiếu lịch bắt buộc, cho phép thử lại có kiểm soát |
| Trả tên người đã giữ hoặc cam kết “bảo hiểm chi trả” trên dòng còn chỗ | Dùng sai phạm vi dữ liệu; lộ thông tin và gán cam kết tài chính ngoài thẩm quyền | Chỉ trả giờ, cơ sở, dịch vụ và độ mới theo quyền; đưa xác nhận chi trả qua luồng quyền lợi/viện phí riêng |

## Bài thực hành

Dùng bộ gốc mục 4.1 cho mỗi bài, xét các thay đổi **độc lập**, không cộng dồn. Toàn bộ thời gian vẫn là cấu hình vận hành giả lập; không suy ra thời lượng cho hoạt động lâm sàng.

1. **Cơ bản: lọc theo quầy bắt buộc.** Người dùng chỉ cho phép Q1; các dữ kiện khác không đổi. Đầu ra: liệt kê toàn bộ giờ bắt đầu còn hợp lệ và giờ bị loại khỏi sáu dòng gốc; giải thích bằng khoảng chiếm dụng của giờ bị loại.
2. **Cơ bản: mở rộng lịch không đồng nghĩa tăng suất.** Q2 mở đến 10:00 thay vì 09:30. Đầu ra: liệt kê các giờ bắt đầu qua riêng H1 + Q2, tập giờ duy nhất sau khi gộp và kết luận có thể coi mỗi giờ là hai suất độc lập hay không.
3. **Biên: khối chặn đến sớm.** Khoảng chặn H1 đổi thành [08:40, 09:10). Đầu ra: liệt kê các lựa chọn còn lại trước 09:00; chỉ rõ một trường hợp kết thúc đúng biên được nhận và lý do loại 08:20.
4. **Biên múi giờ: đối chiếu hai cổng.** Một cổng trả “08:00” không có ngày, múi giờ, cơ sở hay mã dịch vụ. Sau khi làm rõ, cổng xác nhận DV-HT01, CS-A, `2030-04-08T01:00:00Z`, phiên 20 phút, giải phóng 10 phút. Đầu ra: danh sách dữ kiện cần làm rõ ban đầu; kết luận có trùng ứng viên gốc nào không; viết khoảng chiếm dụng đầy đủ ở +07:00 và ở UTC. Viết thêm biên đầu và cuối ngày 08/04/2030 tại CS-A quy đổi sang UTC để truy vấn đúng ngày.
5. **Tổng hợp: đặc tả tìm và giữ sau thay đổi.** Từ danh sách gốc, lúc 17:01 ngày 07/04/2030 +07:00, một yêu cầu khác giữ H1 + Q2 cho phiên 08:20 ngày 08/04, chiếm [08:20, 08:50); giữ vẫn còn hiệu lực lúc người dùng chọn 08:10 lúc 17:01:05. Đầu ra: bộ bốn tiêu chí Cho trước–Khi–Thì cho (a) chỉ xem danh sách không cấp giữ; (b) giữ 08:10 thất bại và danh sách tính lại trong phạm vi gốc; (c) một nhánh độc lập mà lịch H1 mất kết nối lúc kiểm tra lại; (d) thông tin công khai và tác động đến viện phí. Ghi rõ từng giờ bị loại bởi nhánh (b), không tự chọn phương án khác cho người dùng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Chỉ Q1:** Còn 08:00, 08:10, 09:10, 09:20, 09:30. Loại 08:20 vì cần [08:20, 08:50), giao khoảng Q1 bận [08:40, 09:00). Q2 không còn là phương án được phép nên không cứu được lựa chọn này.
2. **Q2 mở dài hơn:** H1 + Q2 tạo 08:20, 09:10, 09:20, 09:30. Tập giờ duy nhất vẫn là 08:00, 08:10, 08:20, 09:10, 09:20, 09:30; chỉ tăng tổ hợp ở ba giờ buổi sau, không thêm giờ mới. Cả hai quầy vẫn dùng H1 có sức chứa một, nên không có hai suất độc lập cùng giờ.
3. **Khối chặn mới:** Trước 09:00 chỉ còn 08:00 và 08:10. Khoảng chiếm 08:10 là [08:10, 08:40), kết thúc đúng lúc khối chặn mới bắt đầu nên hợp lệ. 08:20 cần đến 08:50, giao khối chặn H1 dù Q2 vẫn mở; các giờ 08:30, 08:40, 08:50 cũng giao khối chặn và không được thêm vào.
4. **Chuẩn hóa thời gian:** Ban đầu cần ngày cụ thể, cơ sở, dịch vụ, múi giờ hoặc độ lệch xác định thời điểm, quy ước phiên hiển thị/chiếm dụng và điều kiện nguồn lực để so cùng ngữ cảnh. Sau làm rõ, `2030-04-08T01:00:00Z` là `2030-04-08T08:00:00+07:00`, trùng ứng viên 08:00. Khoảng chiếm: `[2030-04-08T08:00:00+07:00, 2030-04-08T08:30:00+07:00)` tương đương `[2030-04-08T01:00:00Z, 2030-04-08T01:30:00Z)`. Ngày địa phương là `[2030-04-08T00:00:00+07:00, 2030-04-09T00:00:00+07:00)`, đổi sang `[2030-04-07T17:00:00Z, 2030-04-08T17:00:00Z)`; dùng 00:00Z sẽ lệch biên ngày cơ sở bảy giờ.
5. **Bộ nghiệm thu tối thiểu:**
   - **(a)** Cho trước bộ gốc, khi chỉ tìm hoặc xem sáu dòng, thì công suất không đổi, không tạo mã giữ/lịch hẹn. Vì hành động đọc chưa cấp quyền chiếm dụng.
   - **(b)** Cho trước giữ H1 + Q2 [08:20, 08:50) còn hiệu lực như đề, khi chọn giữ 08:10, thì từ chối vì [08:10, 08:40) chồng H1. Tính lại loại 08:00, 08:10, 08:20 do cả ba đều giao khoảng H1 đã giữ; còn 09:10, 09:20, 09:30. Không giữ riêng Q1, không đổi giờ thay người dùng.
   - **(c)** Trong nhánh độc lập lịch H1 mất kết nối, khi kiểm tra lại để giữ, thì trả chưa xác minh và không cấp giữ. Không thể kết luận còn chỗ hay đã kín khi thiếu nguồn bắt buộc.
   - **(d)** Cho trước tài khoản tự phục vụ, khi trả kết quả hoặc thông báo xung đột, thì không lộ danh tính người giữ trước, bệnh án hay mã hồ sơ; không tạo hóa đơn hoặc chốt bảo hiểm/người bệnh chịu phí. Đây là luồng khả dụng, chưa phải luồng cung cấp dịch vụ và đối chiếu viện phí.

</details>

## Câu hỏi tự kiểm tra

1. Hai lịch mỗi bên đều có tổng cộng 30 phút rảnh có chắc tạo được một phiên cần dùng đồng thời cả hai trong 30 phút không? Vì sao?
2. Vì sao mã tham chiếu kết quả và thời gian cho phép dùng bộ nhớ đệm không chứng minh người dùng đang có giữ chỗ?
3. Với hai khoảng nửa mở, một khoảng kết thúc đúng lúc khoảng kia bắt đầu có xung đột không? Điều kiện gì có thể làm kết luận đổi trong bài toán vận hành?
4. Một nhãn độ lệch `+07:00` trong dấu thời gian và một tên múi giờ IANA phục vụ hai việc khác nhau thế nào?
5. Nếu lịch chưa công bố hoặc nguồn lịch lỗi, có được dùng cùng thông báo “đã kín” như trường hợp đã kiểm đủ nhưng hết công suất không?
6. Tại sao được xem lịch nguồn lực không đồng nghĩa được xem hồ sơ người đã đặt hoặc xác nhận bảo hiểm chi trả?
7. Vì sao mọi kênh phải cùng kiểm soát công suất ở bước giữ, thay vì chỉ thêm kiểm tra trên giao diện tự phục vụ?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. **Không.** Cần giao khoảng rảnh liên tục đủ dài, đồng thời thỏa cấu hình và quyền. Hai khoảng rảnh lệch nhau hoặc bị chia vụn không thể cộng thành một phiên dùng đồng thời.
2. **Vì chưa có quyết định dành công suất.** Mã tham chiếu nhận diện một kết quả tại thời điểm tính, còn thời gian bộ nhớ đệm chỉ điều khiển tái sử dụng dữ liệu. Giữ phải được cấp riêng, có đủ tài nguyên và hạn hiệu lực theo hệ thống.
3. **Không chồng lấn chỉ vì tiếp giáp.** Theo [a, b), thời điểm b không thuộc khoảng đầu. Tuy nhiên phải tính cả phần chuẩn bị/giải phóng đã phê duyệt trước khi so; nếu phần đó kéo dài khoảng cần chiếm qua biên thì có thể phát sinh giao nhau thật.
4. **Độ lệch xác định quan hệ với UTC của thời điểm đã ghi; tên múi giờ phục vụ diễn giải quy tắc giờ địa phương.** Lịch định kỳ và ngày tìm cần bộ quy tắc múi giờ, nhất là khi địa phương đổi quy tắc. Không thay tên múi giờ bằng độ lệch cố định cho mọi ngày tương lai.
5. **Không.** “Đã kín” đòi hỏi đã kiểm đủ dữ liệu và không còn tổ hợp hợp lệ. Chưa công bố là chưa mở lịch, còn lỗi nguồn là chưa xác minh; mỗi tình huống cần thông báo và cách tiếp tục khác nhau.
6. **Vì ba việc có phạm vi dữ liệu và thẩm quyền riêng.** Tìm khả dụng chỉ cần thông tin lịch tối thiểu; hồ sơ cần quyền truy cập riêng, còn trách nhiệm viện phí/quyền lợi cần quy trình đối chiếu có thẩm quyền. Không suy diễn các quyền hoặc cam kết đó từ nhãn “còn chỗ”.
7. **Vì công suất dùng chung không phụ thuộc màn hình nào gửi yêu cầu.** Nếu quầy nội bộ bỏ qua cùng điểm quyết định, hai kênh vẫn có thể cùng nhận một đơn vị tài nguyên. Kiểm tra hiện tại và ghi đủ giữ phải được bảo vệ như một quyết định thống nhất để tránh hai yêu cầu cùng vượt qua.

</details>

## Checklist trước khi xuất bản

- [ ] Bộ yêu cầu ghi đủ mã dịch vụ, cơ sở, ngày theo cơ sở, khoảng tìm, kênh và phạm vi quyền; không tự đổi điều kiện để có kết quả.
- [ ] Cấu hình có phiên bản/hiệu lực, loại và số lượng nguồn lực; phân biệt nguồn lực bắt buộc với phương án thay thế.
- [ ] Từng tài nguyên được kiểm đủ khoảng chuẩn bị, phiên hiển thị và giải phóng; 09:40 bị loại trong bộ gốc.
- [ ] Công thức khoảng nửa mở được dùng nhất quán; 08:20 với Q2 kết thúc chiếm đúng 08:50 được nhận trong bộ gốc.
- [ ] Tái tính bộ gốc cho đúng sáu giờ và đúng tổ hợp; không đếm chúng thành sáu suất độc lập hoặc nhân đôi H1 theo số quầy.
- [ ] Mỗi dòng có ngày/múi giờ rõ ràng; các khoảng UTC ở mục 4.3 đối chiếu đúng và biên ngày địa phương được chuyển trước khi truy vấn.
- [ ] Đầu ra có thời điểm tính, trạng thái xác minh và trạng thái ứng viên; thao tác tìm không tạo giữ, lịch hẹn, lượt khám hoặc khoản thu.
- [ ] Bước giữ kiểm tra lại quyền, cấu hình và toàn bộ nguồn lực, xử lý gửi lặp, cạnh tranh giữa các kênh và giải phóng phần giữ dở khi thất bại.
- [ ] Nhánh giữ H1 [09:10, 09:40) loại cả 09:10, 09:20, 09:30; nhánh thu hẹp [09:00, 10:00) trả rỗng, không tự đổi giờ/cơ sở.
- [ ] Mất nguồn, chưa công bố và không còn công suất có trạng thái khác nhau; thiếu lịch H1 không bị coi là rảnh hoặc được cấp giữ.
- [ ] Phản hồi/nhật ký không lộ người chiếm khung, bệnh án hay dữ liệu ngoài quyền; không cam kết thanh toán hoặc bảo hiểm từ khả dụng.
- [ ] Dữ liệu bài là giả lập, không dùng thời lượng/sức chứa làm định mức lâm sàng; đáp án, bảng giờ và tiêu chí nghiệm thu không mâu thuẫn nhau.

## Kết luận

Một khung giờ khả thi là kết quả của **đúng dịch vụ tại đúng cơ sở, đủ tổ hợp nguồn lực, đủ toàn khoảng chiếm dụng, đúng quyền và đủ độ mới của dữ liệu**. Hiển thị kết quả không làm phát sinh cam kết. Khi người dùng chuyển sang giữ chỗ, hệ thống phải kiểm tra lại toàn bộ điều kiện có thể thay đổi và bảo vệ công suất dùng chung.

Phạm vi của bước tìm giờ dừng ở việc cung cấp phương án đáng tin cậy để người dùng lựa chọn. Hồ sơ người bệnh, lượt khám, chỉ định, kết quả và nghĩa vụ viện phí vẫn là các đối tượng, trạng thái và luồng nghiệp vụ riêng.

## Tài liệu tham khảo

1. [HL7 FHIR R4 – Schedule](https://hl7.org/fhir/R4/schedule.html): Tra khái niệm lịch khả dụng, các nguồn lực được lập lịch và lý do tách dữ liệu khả dụng khỏi chi tiết lịch hẹn để giới hạn truy cập.
2. [HL7 FHIR R4 – Slot](https://hl7.org/fhir/R4/slot.html): Tra khoảng thời gian trên lịch và các trạng thái bận/rảnh; không dùng một Slot riêng lẻ để suy ra đủ toàn bộ tổ hợp nguồn lực.
3. [HL7 FHIR R4 – Appointment](https://hl7.org/fhir/R4/appointment.html): Tra luồng tìm khả dụng, gửi yêu cầu và xác nhận; phần “The basic workflow to create an appointment” nêu rằng giờ khả dụng chưa bảo đảm yêu cầu được chấp nhận.
4. [RFC 3339 – Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339): Tra phần 4–5 về giờ địa phương, độ lệch UTC và định dạng dấu thời gian để trao đổi một thời điểm rõ nghĩa.
5. [IANA – Time Zone Database](https://www.iana.org/time-zones): Tra vai trò bộ dữ liệu múi giờ và các cập nhật quy tắc địa phương; dùng để quản lý việc diễn giải lịch tương lai, không tự coi độ lệch của một ngày là quy tắc vĩnh viễn.

Các nguồn trên được mở đối chiếu khi biên soạn. Thời lượng, cách cấp giữ, bộ lọc và tiêu chí nghiệm thu của DV-HT01 là thiết kế giả lập của bài, không phải chức năng hay chính sách được các chuẩn này tự động thực thi.
