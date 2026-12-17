# Chuyển lịch hẹn thành lượt khám và giữ liên kết hai đối tượng

> **Trọng tâm bài học:** Đặc tả tiếp nhận từ lịch hẹn bằng cách tạo hoặc dùng lại đúng lượt, đồng thời bảo toàn lịch hẹn và liên kết nguồn gốc giữa hai đối tượng. **Nguyên tắc cốt lõi:** Lịch và lượt có định danh, thời gian, vòng đời riêng; gửi lại hoặc tiếp nhận đồng thời không được sinh thêm lượt, còn hiệu chỉnh phải để lại dấu vết.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định dịch vụ và kết quả khi mô tả một ca tiếp nhận.
- Xác định khi nào tạo lượt mới, khi nào dùng lại lượt đã tạo trước và khi nào phải dừng để rà soát.
- Đặc tả liên kết giữa lịch và lượt mà không ghi đè mã, thời gian hay lịch sử của đối tượng còn lại.
- Xây dựng quy tắc chống tiếp nhận trùng với phạm vi rõ ràng, kể cả hai quầy thao tác đồng thời.
- Kiểm chứng tác động của sửa liên kết lên hàng đợi, hồ sơ, dịch vụ, tiền đã thu và kết quả có phiên bản.

## 1. Bối cảnh và phạm vi

Trong bước tiếp nhận, nhân viên thường bấm nút **“Tiếp nhận từ lịch hẹn”**. Tên nút dễ tạo cảm giác lịch hẹn được đổi thành một bản ghi lượt khám. Đối với phân tích nghiệp vụ, thao tác này cần được hiểu là: **xác nhận một sự kiện tiếp nhận, tạo hoặc sử dụng đúng lượt khám, rồi thiết lập liên kết có thể truy vết với lịch hẹn đã lên kế hoạch**. Lịch hẹn vẫn được giữ lại để đối chiếu điều đã hứa với điều thực tế diễn ra.

Bài học thuộc phạm vi vận hành cơ sở y tế: đặt lịch, tiếp nhận, quản lý lượt, bàn giao dịch vụ, viện phí và đối chiếu bên chi trả. Các mã, thời điểm, quy tắc và khoản tiền bên dưới đều là dữ liệu giả lập. Không có nội dung hướng dẫn chẩn đoán, lựa chọn dịch vụ chuyên môn hay điều trị.

Kiến thức BA nền tảng đã có ở module BUSINESS_ANALYSIS. Bài này tập trung vào quyết định nghiệp vụ và dữ liệu đặc thù của bước tiếp nhận.

## 2. Năm đối tượng phải được gọi đúng tên

| Đối tượng | Câu hỏi nghiệp vụ mà nó trả lời | Ví dụ giả lập | Không dùng để thay thế |
|---|---|---|---|
| Hồ sơ người bệnh | Đây là người nào trong hệ thống định danh của cơ sở? | `P-104` | Một lần đến cơ sở hoặc một lần đặt chỗ |
| Lịch hẹn | Đã dự kiến tiếp đón ai, ở đâu, khi nào, cho nhóm dịch vụ nào? | `AP-410` | Bằng chứng dịch vụ đã được thực hiện |
| Lượt khám | Đơn vị quản lý một lần tương tác/vận hành theo quy tắc của cơ sở là gì? | `EN-900` | Lịch đặt chỗ hoặc sổ công nợ |
| Chỉ định/yêu cầu dịch vụ | Dịch vụ nào được người có thẩm quyền yêu cầu trong ngữ cảnh nào? | `SR-910` | Toàn bộ lượt hoặc một kết quả |
| Kết quả | Đầu ra được lập, phát hành, thay thế ở phiên bản nào? | `RS-510`, phiên bản 1 và 2 | Lịch hẹn hay dấu xác nhận tiếp nhận |

Một hồ sơ có thể có nhiều lịch và nhiều lượt theo thời gian. Việc nhận diện được hồ sơ không có nghĩa mọi lượt trong ngày đều phải gộp. Một lượt có thể đi qua nhiều vị trí vận hành; việc chuyển phòng cũng không tự chứng minh phải tạo lượt khác.

Danh mục đặt lịch chỉ thể hiện phạm vi dịch vụ dự kiến. Hệ thống không được tự suy ra mọi hạng mục dự kiến đều đã thành chỉ định hợp lệ hoặc đã được thực hiện. Tương tự, tiếp nhận thành công không tự sinh kết quả và không xác nhận quyền lợi bảo hiểm.

### 2.1. Ba loại thời gian cần tách biệt

1. **Thời gian kế hoạch:** khoảng đặt chỗ trên lịch, ví dụ 09:00–09:20.
2. **Thời gian đến và tiếp nhận:** ghi nhận đã đến lúc 08:47, hoàn tất thủ tục lúc 08:51.
3. **Thời gian thực hiện thực tế:** được các bộ phận có thẩm quyền ghi khi công việc tương ứng bắt đầu hoặc kết thúc.

Không lấy thời điểm bấm nút ở quầy để ghi đè giờ hẹn. Không lấy giờ hẹn làm thời điểm thực tế bắt đầu phục vụ. Nếu cơ sở dùng mốc hoàn tất tiếp nhận làm thời điểm mở lượt hành chính, BA phải ghi rõ định nghĩa đó trong báo cáo và hợp đồng dữ liệu.

## 3. Chốt phạm vi trước khi đặt bất biến

Một quy tắc kiểu “một lịch chỉ có một lượt” chỉ an toàn khi đã xác định phạm vi. Bài học dùng cấu hình giả lập **OP-CHECKIN-01**:

- Một cơ sở `CS-A`, tiếp nhận ngoại trú trực tiếp cho một cá nhân trên mỗi lịch.
- Một lịch thuộc một nhóm phục vụ `G-01` và một lần đến dự kiến.
- Trong cấu hình này, mỗi lịch có nhiều nhất **một liên kết tiếp nhận còn hiệu lực** tới một lượt chính.
- Một lượt chính trong cấu hình này có nhiều nhất một lịch nguồn còn hiệu lực. Lượt không hẹn trước được phép không có lịch nguồn.
- Lượt được tạo trước ở trạng thái kế hoạch có thể được dùng lại sau khi xác minh; không tạo lượt thứ hai chỉ vì đến bước tiếp nhận.
- “Còn hiệu lực” nói về giá trị nghiệp vụ của liên kết, không đồng nghĩa lượt đang mở. Một liên kết đúng vẫn được giữ sau khi lượt kết thúc.
- Lịch khác nhóm phục vụ, lượt khác mục đích hoặc mô hình nhiều chặng không được tự áp quy tắc gộp của cấu hình này.

Nếu cơ sở có một lịch điều phối nhiều lượt, nhiều lịch cùng góp vào một lượt, hoặc có lượt cha và lượt con, cần mô hình hóa riêng vai trò liên kết và quy tắc đếm. Không sửa cấu hình bằng cách âm thầm bỏ kiểm tra trùng.

**Đối chiếu chuẩn trao đổi:** FHIR R4 mô tả một Appointment có thể dẫn đến nhiều Encounter. Vì vậy, quan hệ một-một trong OP-CHECKIN-01 là quyết định nội bộ có phạm vi, không phải ràng buộc chung của FHIR. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html)

## 4. Mô hình dữ liệu tối thiểu để giữ liên kết

Mô hình dưới đây là mô hình phân tích nội bộ, không phải mẫu triển khai FHIR bắt buộc.

| Bản ghi | Trường tối thiểu có ý nghĩa nghiệp vụ | Điều phải bảo toàn |
|---|---|---|
| Hồ sơ người bệnh | Mã hồ sơ, trạng thái xác minh, định danh liên quan | Mã tham chiếu và lịch sử xử lý định danh |
| Lịch hẹn | Mã lịch, mã hồ sơ, cơ sở, nhóm phục vụ, giờ dự kiến, trạng thái, phiên bản | Lịch sử đặt, đổi, hủy và lý do |
| Lượt khám | Mã lượt, mã hồ sơ đã xác minh, cơ sở, loại lượt, trạng thái, các mốc thực tế, phiên bản | Định danh lượt và lịch sử vận hành |
| Liên kết lịch–lượt | Mã liên kết, mã lịch, mã lượt, loại liên kết, cấu hình áp dụng, trạng thái hiệu lực, người/thời điểm xác lập | Quan hệ nguồn gốc, lịch sử sửa hoặc vô hiệu hóa |
| Giao dịch tiếp nhận | Mã yêu cầu, dấu vết nội dung yêu cầu, người thao tác, kết quả, mã lượt và liên kết trả về | Kết quả ổn định khi gửi lại cùng yêu cầu |
| Nhật ký thay đổi | Đối tượng, giá trị trước/sau hoặc phiên bản tương ứng, hành động, người, thời điểm, lý do, mã tương quan | Truy ngược được một quyết định qua các hệ thống |

Trong OP-CHECKIN-01, liên kết dùng loại `SCHEDULED_FROM`, nghĩa là lượt được tiếp nhận theo lịch này. Không dùng loại liên kết đó để biểu diễn “lịch thay thế”, “nghi trùng hồ sơ” hay “lượt thuộc lượt cha”. Các quan hệ khác phải có ngữ nghĩa riêng.

```mermaid
flowchart LR
    P["Hồ sơ P-104"] --> A["Lịch AP-410: giờ dự kiến và lịch sử đặt"]
    P --> E["Lượt EN-900: mốc vận hành thực tế"]
    A --> L["Liên kết LK-710: SCHEDULED_FROM"]
    L --> E
    E --> S["Yêu cầu dịch vụ SR-910"]
    S --> R["Kết quả có phiên bản được lưu vết"]
    E --> F["Khoản phí và phân bổ bên chi trả"]
```

Sơ đồ minh họa một tình huống, không tuyên bố mọi hệ thống có cùng lực lượng quan hệ. Nếu dữ liệu chỉ lưu khóa ngoại trên lượt thay vì có bảng liên kết riêng, vẫn phải đáp ứng yêu cầu lưu nguồn gốc và lịch sử hiệu chỉnh. Giao diện truy vấn ngược từ lịch sang lượt có thể là kết quả tìm kiếm; không bắt buộc lưu hai khóa ngoại đối xứng rồi để chúng lệch nhau.

### 4.1. Trường nào tham chiếu, trường nào chụp tại thời điểm tiếp nhận?

- **Tham chiếu:** mã hồ sơ, mã lịch, mã lượt và mã cơ sở. Các mã không được lấy thay cho nhau.
- **Ảnh chụp nghiệp vụ:** phiên bản lịch đã được dùng khi tiếp nhận, khoảng giờ được chấp nhận, nhóm phục vụ tại thời điểm đó, kết quả kiểm tra hành chính và phiên bản chính sách áp dụng.
- **Dữ liệu thực tế mới:** người tiếp nhận, thời điểm tiếp nhận, quầy, lượt được chọn và mã giao dịch.
- **Dữ liệu cần thẩm quyền khác:** xác nhận dịch vụ, phân bổ viện phí đã duyệt, thu tiền, yêu cầu bồi hoàn, phát hành hay điều chỉnh kết quả.

Ảnh chụp có mục đích giải thích quyết định trong quá khứ. Nó không phải bản sao toàn bộ hồ sơ, không tự cập nhật theo mọi thay đổi tương lai và không được chứa dữ liệu vượt nhu cầu tiếp nhận.

## 5. Vòng đời hai đối tượng phải được quản lý riêng

Bảng sau dùng **nhãn nội bộ giả lập**. Dòng chuyển trạng thái là quy tắc của OP-CHECKIN-01, không phải chuỗi trạng thái bắt buộc của chuẩn trao đổi.

| Sự kiện | Tác động lên lịch | Tác động lên lượt | Tác động lên liên kết |
|---|---|---|---|
| Đặt lịch thành công | `DA_XAC_NHAN` | Chưa có, hoặc có lượt kế hoạch nếu cấu hình cho phép | Chưa có liên kết tiếp nhận thành công |
| Ghi nhận người đã đến | `DA_DEN` | Chưa bắt buộc tạo lượt | Không suy ra tiếp nhận đã xong |
| Xác minh còn thiếu | Giữ dấu đã đến, theo dõi việc còn thiếu riêng | Không mở lượt chờ phục vụ theo đường thông thường | Chưa tạo liên kết tiếp nhận |
| Hoàn tất tiếp nhận | `DA_BAN_GIAO_TIEP_NHAN` | Tạo hoặc dùng lại lượt, chuyển sang `CHO_PHUC_VU` | Thiết lập liên kết hiệu lực trong cùng giao dịch nghiệp vụ |
| Bắt đầu phục vụ | Không thay giờ hẹn | Bộ phận phụ trách chuyển trạng thái lượt theo thẩm quyền | Giữ nguyên nguồn lịch |
| Kết thúc lượt | Không dùng trạng thái lịch để thay trạng thái lượt | `DA_KET_THUC` theo quy trình riêng | Vẫn giữ liên kết để đối chiếu |
| Phát hiện tiếp nhận nhầm | Không xóa lịch sử đã xảy ra | Đóng băng thao tác ảnh hưởng và xử lý theo mức độ phát sinh | Hiệu chỉnh có lý do, phê duyệt khi cần; không xóa dấu vết |

Cần phân biệt “đã đến”, “hoàn tất thủ tục” và “đã phục vụ”. Nếu người dùng thấy một nhãn “xong”, họ phải biết xong việc nào.

Khi tích hợp FHIR R4, nhóm dự án cần lập bảng ánh xạ trạng thái đã được thống nhất. Bộ mã AppointmentStatus phân biệt `arrived`, `checked-in` và `fulfilled`; `fulfilled` biểu thị phần lập lịch đã hoàn thành và Encounter theo dõi diễn biến tiếp theo, không có nghĩa mọi dịch vụ đã xong hoặc đã thanh toán hết. [HL7 FHIR R4: AppointmentStatus](https://hl7.org/fhir/R4/codesystem-appointmentstatus.html)

## 6. Quy trình chuyển từ lịch sang lượt

### 6.1. Đầu vào, điều kiện trước và kết quả

**Đầu vào:** mã lịch hoặc kết quả tìm kiếm lịch; người bệnh hiện diện hoặc kênh tiếp nhận hợp lệ; nhân viên có quyền tại cơ sở; mã yêu cầu tiếp nhận; phiên bản lịch mà giao diện đang hiển thị.

**Điều kiện trước:**

1. Đã xác minh người đến theo quy trình định danh hành chính của cơ sở, không dựa duy nhất vào tên, số điện thoại hay mã QR lịch.
2. Lịch thuộc cơ sở, nhóm phục vụ và cửa sổ tiếp nhận được áp dụng. Đến sớm/muộn phải theo chính sách đã cấu hình.
3. Lịch chưa bị hủy, không đang chờ giải quyết nghi vấn định danh hoặc tranh chấp liên kết.
4. Đã kiểm tra lượt tạo trước, liên kết hiện có và những giao dịch tiếp nhận đang xử lý.
5. Đã xác định dữ kiện hành chính nào bắt buộc, dữ kiện nào được bổ sung sau bởi vai trò được phép. Không tự giả lập “đã đủ” cho trường còn thiếu.

**Kết quả thành công:** trả về mã lịch, mã lượt, mã liên kết, trạng thái của từng đối tượng và mã giao dịch; hiển thị rõ lượt nào đang được dùng. Việc bàn giao hàng đợi phải có trạng thái xác nhận riêng nếu chưa hoàn tất.

### 6.2. Luồng chính

1. Nhân viên mở lịch, xem giờ dự kiến, người liên quan, cơ sở và lịch sử đổi gần nhất.
2. Đối chiếu danh tính; nếu có nghi vấn hồ sơ trùng hoặc người đến không khớp, chuyển nhánh rà soát, chưa liên kết lượt.
3. Hệ thống đọc trạng thái và phiên bản mới nhất của lịch. Giao diện cũ không đủ để cho phép tiếp nhận.
4. Tìm liên kết tiếp nhận hiệu lực theo cấu hình. Nếu đã có đúng liên kết và người thao tác được quyền xem, trả về lượt hiện có thay vì tạo mới.
5. Nếu chưa có liên kết, tìm lượt kế hoạch hợp lệ. Chỉ dùng lại khi khớp hồ sơ đã xác minh, cơ sở, loại lượt và mục đích được duyệt. Danh sách ứng viên mơ hồ cần người có thẩm quyền quyết định.
6. Trong một giao dịch nghiệp vụ nhất quán: tạo hoặc cập nhật lượt phù hợp, lập liên kết, cập nhật trạng thái lịch và ghi dấu giao dịch/audit.
7. Phát yêu cầu bàn giao sang hàng đợi bằng mã sự kiện ổn định. Bên nhận xử lý lặp an toàn.
8. Trả kết quả tiếp nhận; màn hình phân biệt “tiếp nhận đã lưu” với “hàng đợi đã nhận”.

```mermaid
flowchart TD
    A["Mở lịch và xác minh danh tính"] --> B{"Đủ điều kiện tiếp nhận?"}
    B -->|Không| C["Giữ lịch và ghi lý do; chuyển xử lý ngoại lệ"]
    B -->|Có| D{"Có liên kết hiệu lực?"}
    D -->|Có và đúng| E["Trả lượt đã có; không tạo thêm"]
    D -->|Có nhưng mâu thuẫn| C
    D -->|Chưa có| F{"Có lượt kế hoạch hợp lệ?"}
    F -->|Có một ứng viên rõ ràng| G["Dùng lại lượt kế hoạch"]
    F -->|Không có| H["Tạo lượt mới"]
    F -->|Nhiều ứng viên hoặc sai định danh| C
    G --> I["Lưu lượt, liên kết, lịch và dấu giao dịch nhất quán"]
    H --> I
    I --> J["Bàn giao hàng đợi; theo dõi xác nhận riêng"]
    J --> K["Hiển thị mã lịch và mã lượt"]
```

### 6.3. Bảng quyết định trước khi tạo lượt

| Tình trạng quan sát | Quyết định | Điều bị cấm trong luồng thường |
|---|---|---|
| Lịch hợp lệ, đúng người, chưa có lượt hay liên kết | Tạo lượt và liên kết | Đổi mã lịch thành mã lượt |
| Lịch đã gắn đúng lượt, yêu cầu lặp | Trả lại kết quả hiện có | Sinh thêm lượt hoặc thêm số thứ tự hàng đợi |
| Đã có lượt kế hoạch đúng ngữ cảnh | Dùng lại theo quy tắc cấu hình | Tạo lượt mới chỉ vì trạng thái hiện tại là kế hoạch |
| Lịch bị hủy trước khi xác nhận tiếp nhận | Dừng, hiển thị thay đổi mới nhất | Tiếp nhận dựa trên màn hình cũ |
| Có hai lịch trùng giờ có vẻ cùng mục đích | Rà soát lịch nguồn và quyết định giữ/hủy | Tiếp nhận cả hai chỉ để “khỏi mất dữ liệu” |
| Cùng người có lịch khác nhóm phục vụ | Kiểm tra quy tắc của nhóm tương ứng | Gộp mọi lượt cùng ngày theo mã người bệnh |
| Người đến trực tiếp không có lịch | Theo luồng tiếp nhận không hẹn | Tạo lịch giả để thỏa khóa bắt buộc |
| Có nghi vấn hồ sơ trùng | Rà soát định danh có kiểm soát | Tự gộp hai hồ sơ và đổi người trên lượt |

## 7. Bất biến và kiểm soát tiếp nhận trùng

Các bất biến sau chỉ áp dụng cho cấu hình OP-CHECKIN-01 đã nêu, trừ nguyên tắc truy vết chung.

| Mã | Bất biến | Bằng chứng kiểm thử |
|---|---|---|
| R01 | Mã lịch và mã lượt thuộc hai không gian định danh riêng | Sau tiếp nhận, cả hai bản ghi vẫn truy xuất được |
| R02 | Một lịch có tối đa một liên kết tiếp nhận hiệu lực tới lượt chính | Hai quầy xử lý đồng thời chỉ có một liên kết thắng |
| R03 | Một lượt chính có tối đa một lịch nguồn hiệu lực trong cấu hình này | Không tái dùng lượt cho lịch khác bằng cách ghi đè nguồn |
| R04 | Hồ sơ của lịch và lượt phải nhất quán với quyết định định danh đã được duyệt | Không tạo liên kết nếu còn mâu thuẫn chưa giải quyết |
| R05 | Không công bố thành công nếu lượt và liên kết chưa được lưu nhất quán | Lỗi lưu giữa chừng không để lại “đã tiếp nhận” giả |
| R06 | Gửi lại cùng mã yêu cầu với cùng nội dung trả cùng kết quả nghiệp vụ | Thử lại sau mất kết nối không tăng số lượt |
| R07 | Cùng mã yêu cầu nhưng nội dung khác phải bị từ chối như xung đột | Không lấy kết quả của lịch này trả cho lịch khác |
| R08 | Sửa liên kết phải giữ lịch sử trước/sau và nguyên nhân | Tra cứu được liên kết bị vô hiệu hóa và liên kết thay thế |
| R09 | Tiếp nhận không tự xác nhận quyền lợi, thu tiền hay hoàn tiền | Không phát sinh bút toán chỉ vì gửi lại lệnh tiếp nhận |
| R10 | Giờ hẹn, giờ đến, giờ tiếp nhận và giờ phục vụ không ghi đè nhau | Báo cáo tính đúng từng khoảng thời gian |

### 7.1. Hai cơ chế chống trùng bổ sung cho nhau

**Mã yêu cầu lặp an toàn:** giao diện dùng cùng mã cho các lần gửi lại của cùng một thao tác. Mã phải được ràng buộc với nội dung, cơ sở và người/kênh được phép. Hệ thống lưu được kết quả ổn định sau khi xác nhận thành công.

**Ràng buộc nghiệp vụ tại nơi lưu dữ liệu:** hai quầy có thể gửi hai mã yêu cầu khác nhau cho cùng lịch. Vì vậy chỉ kiểm tra mã yêu cầu là chưa đủ. Cần bảo vệ việc tạo liên kết hiệu lực theo lịch và cấu hình bằng cơ chế nhất quán phù hợp, không chỉ tắt nút trên giao diện. BA mô tả kết quả phải đạt; nhóm kỹ thuật lựa chọn khóa, ràng buộc duy nhất hoặc kiểm soát phiên bản phù hợp kiến trúc.

Khi yêu cầu thua cuộc do người khác vừa tiếp nhận thành công, hệ thống đọc lại trạng thái và trả về lượt đúng nếu người gọi được phép xem. Không trả lỗi kỹ thuật mơ hồ khiến nhân viên tạo lượt thủ công khác.

### 7.2. Trường hợp nhiều hệ thống

Nếu lịch và lượt nằm ở hai hệ thống khác nhau, không được giả định mọi cập nhật luôn hoàn tất cùng lúc. Có thể dùng một quy trình có trạng thái trung gian như `DANG_XU_LY`, `DA_LUU`, `CHO_BAN_GIAO`, `CAN_DOI_SOAT`:

- Có mã tương quan xuyên suốt và nơi chịu trách nhiệm chính cho kết quả tiếp nhận.
- Một lần tạo lượt thành công nhưng phản hồi bị mất phải được truy vấn/khôi phục bằng mã tương quan, không tạo lại mù quáng.
- Sự kiện bàn giao được lưu bền cùng kết quả nghiệp vụ tại nơi phát, sau đó gửi lại an toàn cho bên nhận.
- Hàng đợi chưa nhận sự kiện không phải lý do xóa lượt đã lưu đúng. Giao diện thể hiện trạng thái chờ và cho phép phục hồi có kiểm soát.
- Quy tắc bù trừ phải kiểm tra dịch vụ, khoản thu và kết quả đã phát sinh trước khi đảo quyết định. Không xóa dây chuyền theo một lỗi đồng bộ.

## 8. Sản phẩm mẫu: tiếp nhận từ AP-410 và tái dùng lượt kế hoạch

### 8.1. Dữ kiện ban đầu

Ngày giả lập **15/10/2026**, múi giờ `+07:00`:

| Thành phần | Dữ kiện |
|---|---|
| Cơ sở, cấu hình | `CS-A`, `OP-CHECKIN-01` |
| Hồ sơ đã được xác minh hành chính | `P-104` |
| Lịch nguồn | `AP-410`, phiên bản 7, nhóm `G-01`, 09:00–09:20, `DA_XAC_NHAN` |
| Lượt kế hoạch đã tạo trước | `EN-900`, hồ sơ `P-104`, cơ sở `CS-A`, nhóm `G-01`, chưa có hoạt động thực hiện |
| Chính sách đến sớm trong bài | Cho tiếp nhận từ 08:30; đây là cấu hình giả lập |
| Người thao tác | `NV-TN-02`, được tiếp nhận tại `CS-A`, không được hoàn tiền hay phát hành kết quả |
| Thời điểm ghi nhận đến | 08:47 |
| Mã yêu cầu hoàn tất tiếp nhận | `CI-001` |

Không có thông tin chẩn đoán hoặc nội dung kết quả trong bộ dữ kiện này. Lượt `EN-900` là ứng viên duy nhất, phù hợp mục đích và chưa gắn lịch khác. Bộ phận quản lý lịch đã xác nhận quyền sử dụng lịch này.

### 8.2. Diễn biến đúng

1. 08:47: nhân viên ghi nhận người đến; lịch chuyển sang `DA_DEN`, phiên bản 8; giờ hẹn vẫn là 09:00–09:20.
2. 08:49: đối chiếu danh tính và dữ kiện hành chính hoàn tất; hệ thống đọc lại `AP-410` phiên bản 8.
3. 08:51: gửi `CI-001`, dùng lại `EN-900`, tạo liên kết `LK-710`. Lượt chuyển sang `CHO_PHUC_VU`, lịch chuyển sang `DA_BAN_GIAO_TIEP_NHAN`. Mỗi đối tượng tăng phiên bản theo cơ chế lưu trữ của nó.
4. Hệ thống ghi audit với `CI-001`, nhân viên, thời điểm, phiên bản lịch nguồn và trạng thái trước/sau.
5. Bàn giao hàng đợi có xác nhận; giao diện hiển thị đồng thời `AP-410` và `EN-900`.
6. Một lần gửi lại `CI-001` do trình duyệt mất phản hồi trả về cùng `EN-900` và `LK-710`, không thêm lượt, liên kết, số thứ tự hay khoản thu.

**Điểm BA phải chốt:** bước 3 dùng lại lượt đã có, không tạo lượt thứ hai; thời điểm 08:51 là mốc tiếp nhận hành chính, chưa phải bằng chứng công việc chuyên môn bắt đầu.

### 8.3. Tiêu chí chấp nhận của luồng chính

- Truy xuất `AP-410` vẫn thấy giờ hẹn và lịch sử đặt, không thấy bản ghi bị biến thành lượt.
- Truy xuất `EN-900` thấy hồ sơ đúng, mốc tiếp nhận, cấu hình và liên kết về lịch nguồn.
- Có đúng một liên kết tiếp nhận hiệu lực trong phạm vi cấu hình, kể cả gửi lặp hoặc hai quầy cùng thao tác.
- Nhân viên không có quyền hoàn tiền/phát hành kết quả không có thêm quyền sau khi tiếp nhận thành công.
- Nếu hàng đợi chưa xác nhận, trạng thái chờ được hiển thị; thao tác thử lại bàn giao không tạo lại lượt.

### 8.4. Bộ dữ liệu nghiệm thu đầu-cuối

Bộ đầu ra dưới đây là hợp đồng nghiệp vụ tối thiểu của ca thành công ở mục 8.2, không phải payload FHIR. `AP-410` và `EN-900` vẫn là hai bản ghi riêng; các mã audit/sự kiện bổ sung chỉ phục vụ minh họa giả lập.

| Đối tượng đầu ra | Nội dung phải truy xuất được sau xử lý |
|---|---|
| Lịch `AP-410` | `P-104`, `CS-A`, `G-01`, ngày 15/10/2026, giờ 09:00–09:20 không đổi; `DA_BAN_GIAO_TIEP_NHAN`; lịch sử đi qua phiên bản 7 và 8, phiên bản sau khi bàn giao được tăng theo cơ chế lưu |
| Lượt `EN-900` | Giữ nguyên định danh lượt kế hoạch; `P-104`, `CS-A`, `G-01`; `CHO_PHUC_VU`; giờ đến 08:47 và hoàn tất tiếp nhận 08:51, chưa có mốc bắt đầu phục vụ |
| Liên kết `LK-710` | `AP-410` → `EN-900`, loại `SCHEDULED_FROM`, cấu hình `OP-CHECKIN-01`, hiệu lực; người xác lập `NV-TN-02`, lúc 08:51 ngày 15/10/2026 `+07:00` |
| Giao dịch `CI-001` | Nội dung gắn với `AP-410` phiên bản nguồn 8, `P-104`, `CS-A`, lựa chọn `EN-900`; kết quả đã lưu trả `AP-410`, `EN-900`, `LK-710` và trạng thái từng đối tượng; gửi lại cùng nội dung không tạo giao dịch nghiệp vụ thứ hai |
| Nhật ký `AU-710` | Người, quầy được phân công, thời điểm, `CI-001`, đối tượng/phiên bản trước và sau; ghi rõ dùng lại lượt kế hoạch, không tạo lượt mới |
| Bàn giao `EV-710` | Mã sự kiện ổn định, tham chiếu `EN-900` và `CI-001`, trạng thái đã được hàng đợi xác nhận; gửi lặp không tăng số thứ tự |
| Dịch vụ, kết quả và tiền | Không tự tạo chỉ định, kết quả, khoản thu hoặc quyết định chi trả nào chỉ từ lệnh tiếp nhận |

**Bộ tiêu chí Given–When–Then cho nghiệm thu:**

| Mã | Given: điều kiện | When: thao tác | Then: kết quả kiểm chứng |
|---|---|---|---|
| AC01 | Đúng người, lịch nguồn phiên bản 8 hợp lệ; `EN-900` là ứng viên kế hoạch duy nhất phù hợp | `NV-TN-02` hoàn tất `CI-001` lúc 08:51 | Dùng lại `EN-900`, lưu `LK-710`; không tạo lượt mới; lịch vẫn giữ giờ hẹn và lịch sử |
| AC02 | `CI-001` đã lưu thành công nhưng trình duyệt mất phản hồi | Gửi lại cùng mã và cùng nội dung, sau kiểm tra quyền | Trả cùng `EN-900` và `LK-710`, không thêm liên kết/số thứ tự/thu tiền; không lùi trạng thái hiện hành nếu lượt đã tiến triển |
| AC03 | `CI-001` đã gắn với `AP-410` | Gửi `CI-001` nhưng đổi nội dung sang lịch khác | Từ chối xung đột mã yêu cầu, không thay nguồn hoặc trả nhầm kết quả |
| AC04 | Hai quầy hợp lệ cùng đọc lịch chưa tiếp nhận và gửi hai mã khác nhau | Hai lệnh được xử lý đồng thời | Chỉ một liên kết hiệu lực được xác lập; lệnh còn lại đọc kết quả đã có trong phạm vi quyền, không sinh thêm lượt |
| AC05 | `EN-900` và `LK-710` đã lưu nhưng hàng đợi chưa xác nhận | Thử lại `EV-710` | Hiển thị chờ bàn giao đến khi có xác nhận; vẫn chỉ một lượt, một liên kết và một mục hàng đợi sau phục hồi |
| AC06 | Trước khi hoàn tất, lịch bị hủy hoặc ứng viên lượt không còn đúng ngữ cảnh | Kiểm tra lại điều kiện tại điểm xác nhận lưu | Dừng luồng thường, trả lý do mới nhất; không ép dùng lượt hoặc công bố thành công dựa trên màn hình cũ |

### 8.5. Vì sao chọn thiết kế này và xử lý biên

1. **Tái dùng có điều kiện:** giữ `EN-900` vì đã khớp người, cơ sở, nhóm và mục đích; tránh chia dịch vụ hay viện phí sang lượt thứ hai. Nếu có nhiều ứng viên, chưa đủ cơ sở để chọn tự động.
2. **Giữ hai đối tượng cùng ảnh chụp nguồn:** lịch trả lời điều đã lên kế hoạch, lượt trả lời điều thực tế; lưu phiên bản 8 giúp giải thích vì sao được tiếp nhận dù lịch đổi sau đó.
3. **Chống lặp ở hai cấp:** `CI-001` xử lý gửi lại cùng lệnh, còn ràng buộc liên kết hiệu lực xử lý hai quầy gửi mã khác nhau. Chỉ có một trong hai sẽ để lọt một loại trùng.
4. **Tách thành công tiếp nhận và xác nhận hàng đợi:** sự cố truyền sự kiện không được biến thành một lần tiếp nhận mới. Báo cáo phải biết phần nào đã lưu, phần nào còn chờ.

**Nhánh biên hoàn chỉnh:** nếu kiểm tra tại 08:51 cho thấy lịch đã bị điều phối viên hủy trước điểm xác nhận lưu, `CI-001` không được ghi nhận thành công. Không tạo `LK-710`, không chuyển `EN-900` từ kế hoạch sang chờ phục vụ bởi lệnh này và không phát `EV-710`; lưu dấu lệnh bị từ chối cùng lý do, người yêu cầu và phiên bản quan sát. Nhân viên tải trạng thái mới rồi chuyển điều phối lịch xử lý nếu người bệnh vẫn có nhu cầu. Nếu hủy đến **sau** khi tiếp nhận đã lưu, dùng nhánh mục 9.3 thay vì giả vờ lần tiếp nhận chưa từng tồn tại.

## 9. Các nhánh ngoại lệ cần giữ nguyên nguồn gốc

Những nhánh sau là **các biến thể độc lập để kiểm thử**, không cộng dồn vào luồng chính hoặc cộng các khoản tiền của nhiều nhánh.

### 9.1. Hai lịch trùng cho cùng mục đích

Phát hiện thêm `AP-411` cho `P-104`, cũng 09:00–09:20 tại `CS-A`, nhóm `G-01`. Trùng giờ tạo cảnh báo rà soát, chưa đủ để kết luận hai lịch giống nhau hoàn toàn.

- Nhân viên được phép kiểm tra nguồn đặt và mục đích; xác nhận với bộ phận quản lý lịch theo quy trình.
- Giả sử quyết định là giữ `AP-410`, hủy `AP-411` với lý do đặt trùng. Giữ cả hai mã và lịch sử; có thể ghi quan hệ tham chiếu trùng đã được xác nhận.
- Chỉ `AP-410` là lịch nguồn của `EN-900` trong cấu hình bài. Không gắn cả hai làm lịch nguồn chỉ để tránh báo lỗi.
- Nếu `AP-411` cũng đã có lượt, dừng luồng thường, đưa vào hàng chờ rà soát trùng lượt. Không xóa lượt khi chưa biết dịch vụ và tài chính đã phát sinh.

### 9.2. Nghi hồ sơ người bệnh trùng

Một người đến mang lịch dưới `P-104`, nhưng hệ thống gợi ý hồ sơ `P-204` có dữ kiện tương tự. Tiếp nhận không phải quyền gộp hồ sơ.

- Chưa xác minh xong thì không tự chọn hồ sơ “mới hơn” và không chuyển liên kết chỉ bằng khớp tên/số điện thoại.
- Bộ phận quản trị định danh rà soát bằng chứng và phê duyệt quyết định. Chỉ sau quyết định hợp lệ mới thực hiện theo quy trình được duyệt.
- Nếu sau đó xác nhận `P-204` được hợp nhất vào `P-104`, lưu được mã cũ, mã chuẩn, người phê duyệt, thời điểm và phạm vi tác động.
- Việc hiển thị mã hồ sơ chuẩn phải đồng hành với truy vết lịch và lượt từng thuộc mã nào. Không tự gộp lượt, khoản phí, chỉ định hay kết quả chỉ vì hồ sơ người bệnh đã hợp nhất.
- Dữ liệu liên quan kết quả hoặc tài chính đã phát sinh phải qua quy trình sửa tương ứng, không dùng thao tác tiếp nhận để đổi ngữ cảnh hàng loạt.

### 9.3. Hủy lịch sau khi lượt đã được tiếp nhận

Lệnh hủy xuất hiện sau khi `LK-710` đã được lưu. Hệ thống không được suy ra “hủy lịch” có nghĩa “xóa lượt”.

Cần hỏi: người bệnh rút khỏi quy trình hay chỉ muốn thay đổi thông tin đặt lịch? Lượt đã có công việc, khoản thu hoặc đầu ra nào chưa? Bộ phận nào có quyền kết thúc/cancel lượt và hủy từng dịch vụ?

Trong cấu hình này, yêu cầu hủy sau tiếp nhận được chuyển sang xử lý ngoại lệ có lý do. Nếu lượt thực sự bị hủy theo quy trình, trạng thái lượt và các tác động liên quan được ghi riêng. Liên kết lịch–lượt đúng về lịch sử vẫn được giữ. Nếu liên kết ban đầu sai, xử lý như hiệu chỉnh liên kết, không sửa lịch sử thành “chưa từng tiếp nhận”.

### 9.4. Dịch vụ đã thu tiền rồi bị hủy

Biến thể tài chính độc lập cho cùng ngữ cảnh lượt: `SR-910` liên kết `EN-900`, giá giả lập **600.000 đồng**. Phân bổ dự kiến theo thỏa thuận giả lập: người bệnh **200.000 đồng**, bên bảo hiểm **400.000 đồng**. Quầy thu ngân đã thu **200.000 đồng** của người bệnh; bên bảo hiểm chưa thanh toán và khoản **400.000 đồng** còn chờ đối chiếu, chưa được coi là tiền đã nhận.

Sau đó, dịch vụ bị hủy trước khi thực hiện và ca giả lập quy định hoàn toàn bộ, không có phí hủy:

| Nội dung | Xử lý cần đối chiếu |
|---|---|
| Dịch vụ | Giữ mã `SR-910`, ghi trạng thái hủy, người và lý do theo thẩm quyền |
| Khoản phí dự kiến | Đảo phần 200.000 đồng người bệnh và 400.000 đồng bảo hiểm; phần nghĩa vụ còn lại của dịch vụ này bằng 0 |
| Tiền thực thu | Giữ chứng từ thu 200.000 đồng, lập chứng từ hoàn riêng 200.000 đồng sau phê duyệt |
| Bảo hiểm | Hủy phần đề nghị/ước tính chưa thanh toán theo quy trình; không ghi hoàn 400.000 đồng tiền mặt vì chưa nhận khoản đó |
| Liên kết lịch–lượt | Vẫn giữ `AP-410` → `EN-900`; không chuyển phí sang lịch khác hoặc xóa lượt để “xóa nợ” |

Sau khi chứng từ hoàn đã thực sự hoàn tất, tiền thu ròng của nhánh này bằng `200.000 - 200.000 = 0 đồng`. Trước lúc đó phải ghi rõ “chờ hoàn”, không hiển thị “đã hoàn”. Các con số không mô tả quyền lợi bảo hiểm thực tế; tiếp nhận không phải quyết định chấp thuận chi trả.

### 9.5. Kết quả được điều chỉnh sau khi phát hành

Biến thể độc lập: yêu cầu `SR-920` thuộc `EN-900` có kết quả `RS-510` phiên bản 1 đã phát hành. Người có thẩm quyền phát hành phiên bản 2 theo quy trình điều chỉnh.

- Giữ liên kết từ hai phiên bản về đúng yêu cầu dịch vụ và lượt; chỉ rõ phiên bản hiện hành và phiên bản đã được thay thế.
- Lưu người, thời điểm, lý do và mối quan hệ thay thế. Không ghi đè nội dung cũ làm mất lịch sử.
- Bộ phận phát hành xử lý thông báo/thu hồi quyền xem phiên bản cũ theo quy trình của họ. Nhân viên tiếp nhận không được sửa nội dung kết quả.
- Không tạo lịch hoặc lượt mới chỉ vì có phiên bản kết quả mới. Nếu phát hiện sai người/sai lượt, đó là sự cố liên kết cần quy trình hiệu chỉnh và kiểm soát truy cập riêng.

## 10. Quyền truy cập và hiệu chỉnh liên kết

| Vai trò giả lập | Có thể làm trong phạm vi được phân công | Không được tự làm |
|---|---|---|
| Nhân viên tiếp nhận | Xem dữ kiện định danh tối thiểu, chọn lịch, tạo/dùng lượt theo quy tắc, xem trạng thái bàn giao | Gộp hồ sơ, sửa kết quả, phê duyệt quyền lợi, hoàn tiền |
| Điều phối lịch | Đổi/hủy lịch theo chính sách, rà soát đặt trùng | Xóa hoạt động đã phát sinh trong lượt |
| Quản trị định danh | Rà soát và thực hiện quyết định hợp nhất hồ sơ đã duyệt | Coi hợp nhất hồ sơ là phê duyệt hợp nhất mọi lượt và khoản thu |
| Giám sát tiếp nhận | Phê duyệt hiệu chỉnh liên kết trong giới hạn được giao | Bỏ qua dịch vụ, kết quả hoặc tài chính đã phát sinh |
| Thu ngân/kế toán | Thu, đối soát, lập hoàn theo chứng từ và thẩm quyền | Chuyển tiền giữa hai lịch chỉ vì cùng người bệnh |
| Bộ phận kết quả | Phát hành và điều chỉnh phiên bản đúng quy trình | Đổi lịch nguồn để che lỗi gắn kết quả |
| Kiểm soát/audit | Xem lịch sử cần thiết theo nhiệm vụ | Sửa bản ghi để làm đẹp báo cáo |

Mã lịch hoặc mã lượt không thay cho kiểm tra quyền. Tìm được một lịch qua mã QR không cho phép xem toàn bộ hồ sơ, kết quả hay viện phí của người đó. Màn hình hàng đợi công khai chỉ hiển thị thông tin tối thiểu theo chính sách bảo mật của cơ sở.

### 10.1. Quy trình sửa khi gắn nhầm lịch

1. Ghi nhận sự cố và giới hạn thao tác tiếp theo trên phạm vi bị ảnh hưởng, không khóa lan sang hồ sơ không liên quan.
2. Xác minh lịch đúng, lượt đúng, người đúng, quyền người yêu cầu và tác động lên các đối tượng hạ nguồn.
3. Phân loại: chỉ sai lịch nguồn hay sai cả người bệnh/lượt? Trường hợp sai người không xử lý như sửa nhãn lịch đơn giản.
4. Xin phê duyệt đúng thẩm quyền; tách người đề nghị và người duyệt khi chính sách yêu cầu.
5. Vô hiệu hóa liên kết sai theo cơ chế lịch sử; tạo liên kết đúng với tham chiếu thay thế, lý do và thời điểm. Không giải phóng ràng buộc để tiếp nhận lại tùy tiện.
6. Giữ nguyên chứng từ, yêu cầu dịch vụ và phiên bản kết quả gốc. Nếu cần sửa ngữ cảnh của chúng, dùng quy trình riêng có phê duyệt và đối soát.
7. Gửi sự kiện hiệu chỉnh tới các hệ thống được phép nhận; theo dõi xác nhận và ghi phần chưa hoàn tất.
8. Đối chiếu lại báo cáo và quyền truy cập, tránh để liên kết sai tiếp tục làm lộ dữ liệu.

## 11. Đối soát vận hành và cách đếm

Việc giữ hai đối tượng riêng cho phép trả lời hai câu hỏi khác nhau: “có bao nhiêu lịch?” và “có bao nhiêu lượt đã tiếp nhận?”. Không lấy số dòng sau khi ghép nhiều bảng làm câu trả lời cho cả hai.

| Chỉ số | Cách hiểu trong cấu hình bài | Lỗi dễ gặp |
|---|---|---|
| Lịch đã chuyển sang tiếp nhận | Đếm mã lịch phân biệt có liên kết tiếp nhận hiệu lực theo kỳ và bộ lọc đã xác định | Đếm cả lịch bị xác nhận trùng và hủy |
| Lượt đã tiếp nhận | Đếm mã lượt phân biệt có sự kiện tiếp nhận hợp lệ | Đếm lại lượt vì một sự kiện gửi nhiều lần |
| Thời gian chờ hoàn tất thủ tục | Mốc hoàn tất tiếp nhận trừ mốc đã đến | Dùng giờ hẹn thay giờ đến |
| Chờ phục vụ sau tiếp nhận | Mốc bắt đầu phục vụ trừ mốc hoàn tất tiếp nhận, khi đủ hai mốc | Coi lịch đã bàn giao là dịch vụ đã bắt đầu |
| Lượt không hẹn | Lượt có nguồn tiếp nhận không hẹn và không có lịch nguồn | Tạo lịch giả khiến báo cáo mất loại lượt này |
| Ngoại lệ liên kết | Liên kết sai định danh, vi phạm cấu hình, thiếu dữ liệu hoặc chờ hiệu chỉnh | Chỉ tìm khóa ngoại rỗng nên bỏ sót liên kết sai người |

Ví dụ luồng chính chỉ có một `AP-410`, một `EN-900`, một `LK-710`. Hai lần truyền `CI-001` không làm tăng bất kỳ số đếm nghiệp vụ nào. Nếu sau đó lượt kết thúc, báo cáo lịch sử vẫn phải truy được liên kết; không lọc mất chỉ vì lượt không còn ở trạng thái chờ.

Cần thống nhất kỳ báo cáo theo ngày hẹn, ngày tiếp nhận hay ngày hoàn tất dịch vụ. Một lịch đặt cho ngày trước nhưng được tiếp nhận theo ngoại lệ vào ngày sau không thể tự động đi vào cả hai kỳ cùng một định nghĩa.

## 12. Ghi chú đối chiếu FHIR

FHIR dùng Appointment cho thông tin lập lịch và Encounter cho ngữ cảnh lượt; một Encounter có thể tồn tại ở trạng thái kế hoạch trước khi tương tác thực tế bắt đầu. Cách chia lượt và thời điểm khởi đầu phụ thuộc bối cảnh tổ chức. Vì vậy, OP-CHECKIN-01 phải được đặc tả rõ trước khi ánh xạ. [HL7 FHIR R4: Encounter, Scope and Boundaries](https://hl7.org/fhir/R4/encounter.html)

Trong FHIR R4, `Encounter.appointment` có lực lượng `0..*` và tham chiếu Appointment. Điều này cho phép biểu đạt liên kết nhưng không thay thế quy tắc chống trùng của cơ sở. Nếu triển khai mô hình nội bộ bằng liên kết riêng, phải nêu cách xuất/nhập liên kết, trạng thái và lịch sử theo phiên bản/profile tích hợp đã chọn. [HL7 FHIR R4: Encounter.appointment](https://hl7.org/fhir/R4/encounter-definitions.html#Encounter.appointment)

Các trạng thái tiếng Việt, vai trò, cửa sổ tiếp nhận, mã giao dịch, ràng buộc một-một có phạm vi và phân bổ tiền trong bài là thiết kế học tập giả lập. Chúng không phải yêu cầu pháp lý, chính sách bảo hiểm hay hướng dẫn triển khai bắt buộc của HL7.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đổi loại bản ghi `AP-410` thành lượt | Coi tên nút là mô hình dữ liệu, làm mất giờ hẹn và lịch sử đặt | Giữ `AP-410`; tạo hoặc dùng lại lượt riêng, lưu liên kết để truy vấn cả hai chiều |
| Dùng mã người bệnh + ngày làm khóa duy nhất | Nhầm một người trong ngày với một mục đích tiếp nhận; chặn các lần đến hợp lệ | Giới hạn chống trùng theo lịch, cấu hình và đơn vị lượt; kiểm thử hai nhóm phục vụ khác nhau cùng ngày |
| Chỉ vô hiệu hóa nút sau lần bấm đầu | Chỉ kiểm soát một màn hình; hai quầy vẫn tạo trùng | Dùng mã yêu cầu lặp an toàn và ràng buộc liên kết tại nơi lưu; kiểm thử đồng thời bằng hai mã khác nhau |
| Sao chép giờ kế hoạch sang mốc thực tế | Thiếu định nghĩa mốc, làm sai thời gian chờ và báo cáo năng suất | Giữ 09:00–09:20 cho lịch, ghi riêng 08:47 đến và 08:51 tiếp nhận; để trống mốc phục vụ khi chưa có sự kiện |
| Tự tạo lượt dù đã có lượt kế hoạch | Bỏ qua bước tìm ứng viên; dịch vụ và tiền có thể gắn sang hai ngữ cảnh | Kiểm tra người, cơ sở, mục đích và liên kết hiện có; dùng lại `EN-900` khi đủ điều kiện, rà soát nếu nhiều ứng viên |
| Hủy lịch bằng cách xóa lượt và phí | Đồng nhất vòng đời lịch, lượt, dịch vụ và tiền; mất chứng từ | Tách các quyết định hủy; dịch vụ 600.000 đồng đã thu 200.000 đồng phải đảo phân bổ và hoàn 200.000 đồng bằng chứng từ riêng khi được duyệt |
| Tự gộp hồ sơ vì giống tên hoặc số điện thoại | Dùng dữ kiện chưa đủ bằng chứng; có thể gắn nhầm người và mở sai quyền xem | Dừng liên kết, chuyển quản trị định danh xác minh và phê duyệt; giữ mã cũ/mã chuẩn cùng phạm vi tác động |
| Ghi đè liên kết khi phát hiện sai | Chỉ giữ giá trị hiện tại; không giải thích được tiền/kết quả từng thuộc nguồn nào | Vô hiệu hóa liên kết sai có lịch sử, tạo quan hệ thay thế đã duyệt; xử lý tác động tài chính/kết quả bằng luồng riêng |
| Áp một lịch–một lượt cho mọi mô hình | Nhầm chính sách nội bộ với chuẩn trao đổi; cản mô hình nhiều chặng | Ghi rõ OP-CHECKIN-01 chỉ giới hạn liên kết hiệu lực của phạm vi bài; đối chiếu lực lượng FHIR trước khi thiết kế profile tích hợp |

## Bài thực hành

Sáu bài dưới đây là **sáu ca độc lập**, tăng từ phục hồi đơn giản tới hiệu chỉnh có tác động hạ nguồn. Mỗi ca đặt lại dữ liệu đầu vào; không cộng các lần tiếp nhận hoặc khoản tiền giữa các bài. Tất cả dùng dữ liệu giả lập và cấu hình OP-CHECKIN-01: mỗi lịch có tối đa một liên kết tiếp nhận hiệu lực tới lượt chính, mỗi lượt chính có tối đa một lịch nguồn hiệu lực.

### Bài 1. Mất phản hồi sau khi đã lưu

**Đầu vào:** `AP-410`, `P-104`, `CS-A`, `G-01` đã được tiếp nhận bằng `CI-001`; giao dịch lưu thành công lúc 08:51, dùng lại lượt kế hoạch `EN-900` và tạo `LK-710`. Hàng đợi đã xác nhận. Trình duyệt mất phản hồi rồi gửi lại đúng `CI-001` với nội dung không đổi; nhân viên vẫn đủ quyền.

**Đầu ra cần nộp:** bảng trước/sau gồm mã lịch, mã lượt, mã liên kết, số mục hàng đợi và số khoản thu tự phát sinh; viết một tiêu chí Given–When–Then cho lần gửi lại. Phân loại đây là lỗi truyền phản hồi hay một lần tiếp nhận mới.

### Bài 2. Cùng người nhưng lượt kế hoạch khác mục đích

**Đầu vào:** `AP-410` hợp lệ cho `P-104` tại `CS-A`, nhóm `G-01`; xác minh hành chính đã đủ, chưa có liên kết. Chỉ tìm thấy ứng viên `EN-901` cùng người/cơ sở nhưng thuộc `G-02`, mục đích khác đã được xác nhận. Kiểm tra toàn bộ phạm vi có thẩm quyền không thấy lượt kế hoạch phù hợp hoặc giao dịch đang xử lý; chính sách cho tạo lượt mới nếu không có ứng viên phù hợp.

**Đầu ra cần nộp:** bảng đối chiếu người, cơ sở, nhóm/mục đích của lịch và ứng viên; quyết định dùng lại/tạo mới/rà soát cùng lý do; nêu đối tượng phải giữ nguyên và hai điều kiện nghiệm thu chống gộp nhầm. Không cần tự đặt mã cho lượt mới.

### Bài 3. Lịch bị hủy trong lúc màn hình đang mở

**Đầu vào:** quầy đã đọc `AP-410` phiên bản 8 ở trạng thái `DA_DEN`; `EN-900` đang là lượt kế hoạch, chưa liên kết. Điều phối viên có quyền lưu hủy lịch thành phiên bản 9 trước điểm xác nhận lưu lệnh `CI-003`. Không có dịch vụ, thu tiền hoặc kết quả nào trong lượt.

**Đầu ra cần nộp:** chuỗi kiểm tra và kết quả từ lúc gửi `CI-003` tới lúc hiển thị cho nhân viên; liệt kê trạng thái được giữ, dữ liệu không được tạo và bằng chứng audit. Phân biệt ngoại lệ hành chính này với lỗi mất phản hồi ở Bài 1.

### Bài 4. Hai quầy, hai mã yêu cầu

**Đầu vào:** hai quầy đủ quyền cùng đọc `AP-410` hợp lệ cho `P-104`, `CS-A`, `G-01`, chưa có liên kết; `EN-900` là ứng viên kế hoạch duy nhất phù hợp và chưa gắn lịch khác. Hai quầy gửi `CI-A` và `CI-B` đồng thời. Không có thay đổi danh tính hoặc hủy lịch trong ca này.

**Đầu ra cần nộp:** bảng thứ tự xử lý hợp lệ cho cả hai quầy; chỉ ra cơ chế kiểm soát nghiệp vụ cần có ngoài mã yêu cầu; viết hai tiêu chí Given–When–Then và kết quả đếm lượt/liên kết sau cùng. Không cần chỉ định công nghệ khóa cụ thể.

### Bài 5. Hàng đợi mất sự kiện

**Đầu vào:** giao dịch `CI-005` đã lưu `AP-410` → `EN-900` qua `LK-710` đúng người; giao diện biết tiếp nhận đã lưu. Sự kiện `EV-710` được lưu bền ở bên phát nhưng chưa có xác nhận từ hàng đợi. Không có dịch vụ hoặc khoản tiền phát sinh. Sau phục hồi kết nối, bên phát có thể gửi lại sự kiện nhiều lần.

**Đầu ra cần nộp:** bảng trạng thái tiếp nhận và bàn giao trước/sau phục hồi; trách nhiệm bên phát/bên nhận; ba bằng chứng để kết luận phục hồi đúng mà không tạo lại lượt, liên kết hoặc số thứ tự. Phân loại phần lỗi kỹ thuật và phần cần đối soát.

### Bài 6. Sửa lịch nguồn khi đã có tiền và kết quả

**Đầu vào:** `EN-900` đúng hồ sơ đã xác minh `P-104`, nhưng `LK-710` ghi nhầm lịch nguồn `AP-410`. Rà soát xác định lịch đúng là `AP-412`, cùng người/cơ sở/nhóm phục vụ và chưa có liên kết; hồ sơ bằng chứng đã có nhưng chưa phê duyệt hiệu chỉnh. Lượt có chứng từ thu 200.000 đồng và kết quả `RS-510` phiên bản 1 đã phát hành. Chưa có bằng chứng số tiền hoặc nội dung kết quả sai, không có yêu cầu hủy dịch vụ. Nhân viên tiếp nhận không được hoàn tiền, sửa kết quả hoặc tự duyệt hiệu chỉnh.

**Đầu ra cần nộp:** quy trình từ đề nghị tới nghiệm thu sau phê duyệt, nêu người đề nghị/người duyệt, đối tượng giữ nguyên, dữ liệu lịch sử thay thế và kiểm soát quyền sau sửa. Viết hai tiêu chí chấp nhận và lý do không tự hoàn 200.000 đồng hoặc phát hành phiên bản kết quả mới. Nêu phải làm gì nếu rà soát bổ sung phát hiện sai người thay vì chỉ sai lịch nguồn.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

**Bài 1.** Trước và sau gửi lại đều là `AP-410`, `EN-900`, `LK-710`, một mục hàng đợi và không khoản thu tự sinh. Đây là lỗi truyền phản hồi, không phải sự kiện đến lần hai. Given `CI-001` đã có kết quả đã lưu và người gọi đủ quyền, When gửi lại cùng nội dung, Then trả cùng mã lượt/liên kết, không phát sinh thêm đối tượng nghiệp vụ. Có thể ghi lần thử lại trong nhật ký kỹ thuật nhưng không tính thành lượt mới; nếu trạng thái lượt đã tiến triển thì không đặt lại về chờ phục vụ.

**Bài 2.** Người `P-104` và cơ sở `CS-A` khớp; `G-01` khác `G-02`, mục đích không khớp nên loại `EN-901`. Với điều kiện đã tìm đủ và chính sách đã cho phép, tạo lượt mới cho `AP-410`, không cần dừng vô hạn để rà soát lại điều đã xác minh. Giữ nguyên `EN-901` và nguồn/dịch vụ của nó. Nghiệm thu: lượt mới thuộc đúng `P-104`/`CS-A`/`G-01` và có một liên kết nguồn `AP-410`; `EN-901` không đổi nhóm, không bị gộp hoặc nhận liên kết của lịch này. Khớp người chỉ là một điều kiện, chưa chứng minh cùng ngữ cảnh.

**Bài 3.** Kiểm tra quyền, đọc lại/kiểm soát phiên bản tại điểm xác nhận và thấy phiên bản 9 đã hủy; từ chối hoàn tất `CI-003`, hiển thị lý do cùng trạng thái mới. Giữ lịch hủy và lịch sử phiên bản; `EN-900` vẫn là kế hoạch, không tạo liên kết tiếp nhận hoặc bàn giao hàng đợi bởi lệnh này. Audit ghi người, mã yêu cầu, phiên bản đã xem/phiên bản mới và quyết định từ chối. Chuyển điều phối lịch nếu cần sắp xếp lại. Khác Bài 1, chưa có tiếp nhận thành công để phát lại kết quả; đây là điều kiện hành chính đã thay đổi.

**Bài 4.** Một thứ tự hợp lệ là `CI-A` xác nhận trước, dùng `EN-900`, lưu một liên kết; `CI-B` gặp liên kết hiệu lực vừa có, đọc lại và trả lượt đó sau kiểm tra quyền. Thứ tự ngược cũng đúng. Hai mã khác nhau không bị cơ chế chống gửi lặp cùng mã chặn; cần bảo vệ bất biến theo lịch/cấu hình và theo lượt tại nơi lưu. AC thứ nhất: Given cả hai quầy chưa thấy liên kết, When xử lý đồng thời, Then chỉ một liên kết hiệu lực và không tạo lượt thứ hai. AC thứ hai: Given một quầy đã thắng, When quầy kia đọc kết quả, Then nhận đúng `EN-900` và liên kết đã có, không thêm mục hàng đợi. Tổng ngữ cảnh này vẫn một lượt đã tiếp nhận, một liên kết hiệu lực.

**Bài 5.** Trước phục hồi: tiếp nhận đã lưu, bàn giao đang chờ; sau khi có xác nhận: tiếp nhận vẫn đã lưu, bàn giao đã được nhận. Bên phát chịu trách nhiệm giữ sự kiện và theo dõi gửi lại `EV-710`; bên nhận khử lặp theo mã sự kiện/ngữ cảnh nghiệp vụ và gửi xác nhận ổn định. Ba bằng chứng: (1) vẫn một `EN-900` và một `LK-710`; (2) nhiều lần nhận `EV-710` chỉ tạo một mục hàng đợi; (3) xác nhận đối chiếu được về `CI-005` và thời điểm nhận, giao diện hết trạng thái chờ. Mất truyền là lỗi kỹ thuật; thiếu/mâu thuẫn xác nhận kéo dài là phần cần đối soát, không phải căn cứ xóa lượt và làm lại.

**Bài 6.** Nhân viên lập đề nghị có bằng chứng; giới hạn thao tác ảnh hưởng, xác minh chỉ sai nguồn lịch và kiểm tra tác động. Giám sát đúng thẩm quyền duyệt trước khi vô hiệu hóa có lịch sử `LK-710` và lập liên kết thay thế từ `AP-412` tới `EN-900`. Audit lưu quan hệ thay thế, lý do, người đề nghị/duyệt/thực hiện, thời điểm và phiên bản; giữ dấu lịch sử từng gắn `AP-410`, không xóa lịch này. Sau sửa phải đối soát hệ thống được phép nhận và quyền xem qua cả hai lịch, không để truy vấn cũ làm lộ dữ liệu. Giữ `EN-900`, chứng từ thu và `RS-510` phiên bản 1 vì chưa có quyết định nào cho thấy chúng sai. AC thứ nhất: Given hiệu chỉnh được duyệt, When tra lịch nguồn hiện hành, Then thấy `AP-412` và chỉ một liên kết hiệu lực. AC thứ hai: Given người kiểm soát đủ quyền, When tra lịch sử, Then thấy liên kết cũ và mới cùng phê duyệt mà tiền/kết quả gốc không bị ghi đè. Không tự hoàn tiền hoặc tạo phiên bản kết quả mới vì hiệu chỉnh nguồn lịch không đồng nghĩa hủy dịch vụ hay sửa nội dung kết quả. Nếu phát hiện sai người, dừng sửa theo nhánh đơn giản, kích hoạt xử lý sự cố định danh/liên kết và quyền truy cập; huy động quản trị định danh, tài chính, bộ phận kết quả theo phạm vi cần thiết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lịch ở trạng thái đã bàn giao không chứng minh dịch vụ đã bắt đầu hoặc viện phí đã thanh toán?
2. Liên kết “còn hiệu lực” có bắt buộc lượt còn đang mở không? Điều gì xảy ra với truy vết nếu xóa liên kết khi kết thúc lượt?
3. Ảnh chụp phiên bản lịch và tham chiếu mã lịch giải quyết hai nhu cầu khác nhau nào?
4. Quy tắc một lịch–một lượt trong OP-CHECKIN-01 có thể áp nguyên trạng cho mọi tích hợp FHIR R4 không? Vì sao?
5. Khác biệt giữa gửi lại cùng mã yêu cầu và hai quầy gửi hai mã khác nhau ảnh hưởng thế nào đến chống trùng?
6. Dịch vụ 600.000 đồng có phần người bệnh 200.000 đồng đã thu và bảo hiểm 400.000 đồng chưa trả. Khi hủy hoàn toàn theo thỏa thuận giả lập, vì sao không hoàn tiền mặt 600.000 đồng?
7. Sau khi quản trị định danh phê duyệt hợp nhất hồ sơ, có được tự gộp lượt và ghi đè phiên bản kết quả cũ không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Lịch phản ánh lập kế hoạch và bàn giao tiếp nhận; bắt đầu phục vụ, phát sinh dịch vụ và thanh toán là các sự kiện riêng do bộ phận có thẩm quyền ghi nhận. Cần bằng chứng tương ứng, không suy từ một nhãn trạng thái lịch.
2. Không. Hiệu lực là quan hệ nguồn gốc đúng, không phải trạng thái hoạt động của lượt. Xóa khi kết thúc sẽ làm mất khả năng đối chiếu lịch nguồn, thời gian chờ và các hiệu chỉnh sau này.
3. Tham chiếu cho phép tìm đối tượng hiện hành; ảnh chụp/phiên bản cho biết dữ kiện được dùng để ra quyết định lúc tiếp nhận. Chỉ tham chiếu hiện hành không giải thích được việc lịch đổi về sau, còn chỉ ảnh chụp không thay được liên kết truy vết tới bản gốc.
4. Không. Đây là ràng buộc nội bộ có phạm vi; FHIR R4 cho phép Appointment dẫn tới nhiều Encounter và `Encounter.appointment` là `0..*`. Cần đặc tả mô hình và profile trước khi ánh xạ, không coi cấu hình bài là lực lượng bắt buộc của chuẩn.
5. Gửi lại cùng mã/cùng nội dung phải trả cùng kết quả; cùng mã/khác nội dung phải bị từ chối. Hai mã khác nhau còn cần bất biến chống tạo liên kết hiệu lực trùng tại nơi lưu, vì cơ chế nhận diện một mã không nhận ra hai lệnh khác nhau cùng tranh một lịch.
6. Tiền thực nhận mới là 200.000 đồng; 400.000 đồng là phân bổ/đề nghị chưa thanh toán, không phải tiền đã nhận. Phải đảo cả phân bổ theo quyết định hủy và chỉ hoàn 200.000 đồng đã thu bằng chứng từ được duyệt; trước hoàn tất thì vẫn ghi chờ hoàn. Sau hoàn thành, thu ròng bằng 0 đồng.
7. Không. Phê duyệt định danh chỉ có phạm vi được ghi trong quyết định, không chứng minh các lượt cùng mục đích hoặc cho quyền sửa đầu ra. Giữ mã cũ/mã chuẩn, rà soát tác động từng đối tượng; hiệu chỉnh kết quả cần quy trình riêng và bảo toàn phiên bản trước.

</details>

## Checklist nghiệm thu

- [ ] Tra cứu được riêng lịch và lượt sau tiếp nhận; mã lịch không bị đổi thành mã lượt.
- [ ] Điều kiện dùng lại lượt kiểm tra đủ hồ sơ đã xác minh, cơ sở, loại/mục đích và liên kết hiện có; ứng viên mơ hồ được rà soát.
- [ ] Với AP-410 có EN-900 hợp lệ, nghiệm thu chứng minh dùng lại EN-900, không tạo lượt thứ hai.
- [ ] Phạm vi OP-CHECKIN-01 được ghi rõ; kiểm thử từng lịch và lượt chính có tối đa một liên kết nguồn hiệu lực, không áp nhầm cho mọi mô hình FHIR.
- [ ] Giờ hẹn, giờ đến, giờ hoàn tất tiếp nhận và giờ phục vụ được lưu/đọc riêng; không suy diễn mốc còn thiếu.
- [ ] Thử lại cùng mã/cùng nội dung trả cùng định danh; cùng mã/khác nội dung bị từ chối mà không sửa dữ liệu cũ.
- [ ] Kiểm thử hai quầy dùng mã khác nhau không sinh trùng lượt, liên kết, mục hàng đợi hoặc khoản thu.
- [ ] Kiểm thử hủy/đổi phiên bản trước điểm xác nhận không tạo thành công giả; hủy sau tiếp nhận đi qua luồng ngoại lệ riêng.
- [ ] Tiếp nhận đã lưu nhưng hàng đợi chưa nhận hiển thị chờ; phục hồi bằng sự kiện ổn định không tạo lại lượt.
- [ ] Hiệu chỉnh liên kết có phê duyệt đúng quyền, lưu trước/sau, lý do và quan hệ thay thế; kiểm tra lại quyền xem qua lịch nguồn cũ/mới.
- [ ] Nhánh hủy dịch vụ phân biệt nghĩa vụ người bệnh/bảo hiểm với tiền thực nhận; giữ chứng từ thu, chỉ ghi đã hoàn khi chứng từ hoàn hoàn tất.
- [ ] Nhánh hồ sơ trùng và kết quả điều chỉnh có chủ thể phê duyệt riêng, giữ mã/phiên bản cũ; dữ liệu minh họa không chứa người bệnh thật hoặc hướng dẫn chẩn đoán/điều trị.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được đối chiếu theo **FHIR R4 v4.0.1**, không trộn lực lượng hoặc bộ mã từ phiên bản khác. Các quy tắc triển khai nội bộ trong bài là đề xuất phân tích cho ca giả lập, không phải kết luận bắt buộc rút ra từ chuẩn.

- [HL7 FHIR R4 v4.0.1: Appointment](https://hl7.org/fhir/R4/appointment.html): phạm vi thông tin lập lịch và quan hệ có thể dẫn đến nhiều lượt.
- [HL7 FHIR R4 v4.0.1: Encounter](https://hl7.org/fhir/R4/encounter.html): ranh giới với lịch hẹn và sự khác nhau về cách tổ chức lượt.
- [HL7 FHIR R4 v4.0.1: Encounter detailed definitions](https://hl7.org/fhir/R4/encounter-definitions.html#Encounter.appointment): tra trường `Encounter.appointment`, lực lượng `0..*` và kiểu tham chiếu Appointment.
- [HL7 FHIR R4 v4.0.1: AppointmentStatus](https://hl7.org/fhir/R4/codesystem-appointmentstatus.html): ngữ nghĩa các trạng thái của lịch.

