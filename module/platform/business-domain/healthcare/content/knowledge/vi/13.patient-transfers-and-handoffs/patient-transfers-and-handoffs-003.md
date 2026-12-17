# Hội chẩn theo lịch và xác nhận người tham gia ở mức vận hành

> **Trọng tâm bài học:** Phân tích cách tiếp nhận một yêu cầu hội chẩn đã được phê duyệt, chọn khung giờ, mời đúng người, quản lý phản hồi, thay đổi lịch và kiểm soát chia sẻ tài liệu. **Nguyên tắc cốt lõi:** Chỉ chốt đúng phiên bản khi đủ phản hồi bắt buộc, đặt được nguồn lực và xác nhận căn cứ chia sẻ; không kế thừa đồng ý của lịch cũ hoặc coi lời mời là quyền đọc hồ sơ. Việc có cần hội chẩn hay không, thành phần chuyên môn cần có và mọi kết luận chuyên môn đều là đầu vào từ người có thẩm quyền, không do hệ thống điều phối suy luận.

Tất cả mã, người dùng, thời điểm và số tiền dưới đây là dữ liệu giả lập; không gửi lời mời hoặc chia sẻ hồ sơ thật. Bài học không hướng dẫn chẩn đoán, điều trị hoặc suy luận chuyên môn.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn tiếp nhận, lượt phục vụ, yêu cầu dịch vụ và kết quả với các đối tượng điều phối hội chẩn.
- Thiết kế điều kiện chốt lịch từ phản hồi từng người, phiên bản hiện hành, nguồn lực và căn cứ chia sẻ.
- Tính khoảng chiếm dụng có đệm và kiểm chứng cả xung đột giao khoảng lẫn trường hợp hai khoảng tiếp giáp.
- Xử lý phản hồi đến muộn, chuyển phát lặp và đổi lịch mà không làm mất lịch sử hoặc nhận nhầm đồng ý cũ.
- Lập bảng quyền truy cập theo gói, người nhận, hành động, thời hạn và xác định sự kiện phải ghi nhật ký.
- Viết tiêu chí nghiệm thu cho thay phiên bản tài liệu, nghi trùng hồ sơ và hủy dịch vụ sau thu tiền mà không tự thay đổi quyết định của hệ thống nguồn.

## 1. Hội chẩn theo lịch cần được nhìn như một cam kết phục vụ

Một yêu cầu đã có ngày giờ chưa chắc là lịch đã chốt. Cơ sở có thể còn thiếu phản hồi của một người bắt buộc, chưa giữ được phòng hoặc chưa được phép chia sẻ bộ tài liệu liên quan. Nếu phần mềm chỉ có một ô “đã xác nhận”, các tình huống này rất dễ bị gộp vào nhau.

Ở mức vận hành, BA cần mô tả được năm câu hỏi:

1. Ai đề nghị tổ chức và ai chịu trách nhiệm theo dõi yêu cầu đến khi đóng?
2. Ai phải tham gia, ai được mời tùy chọn và ai có quyền phê duyệt việc thay người?
3. Phản hồi đang áp dụng cho ngày giờ và phiên bản lời mời nào?
4. Những người đã đồng ý có đủ quyền xem đúng tài liệu trong đúng khoảng thời gian không?
5. Khi lịch hoặc tài liệu đổi, ai phải làm gì tiếp theo và bằng chứng nào được lưu lại?

Mục đích của cơ chế này là tránh bỏ sót bàn giao, đặt trùng nguồn lực, công bố lịch chưa sẵn sàng và phát tán tài liệu quá phạm vi. Không dùng tỷ lệ đồng ý tham gia, số người dự hoặc thời lượng cuộc họp để suy ra chất lượng chuyên môn.

### 1.1. Đầu vào bắt buộc và phần nằm ngoài bài học

| Đầu vào vận hành | Nơi cung cấp hoặc chịu trách nhiệm | Cách hệ thống sử dụng |
|---|---|---|
| Mã yêu cầu tổ chức đã được cho phép | Đơn vị yêu cầu | Liên kết, kiểm tra quyền và chống tạo trùng |
| Danh sách vai trò hoặc người tham gia bắt buộc, tùy chọn | Người có thẩm quyền của đơn vị | Làm điều kiện xác nhận, không tự lựa chọn chuyên khoa thay thế |
| Khung thời gian có thể tổ chức, thời lượng dự kiến, hình thức | Bên yêu cầu và đầu mối điều phối | Tìm phương án lịch, kiểm tra nguồn lực |
| Nhãn ưu tiên đã được cấp có thẩm quyền gán | Bên yêu cầu | Sắp hàng và chuyển xử lý theo quy trình có sẵn; không tự đánh giá tình trạng người bệnh |
| Danh mục tài liệu được phép dùng và bên quản lý nguồn | Đơn vị quản lý hồ sơ | Tham chiếu tài liệu và kiểm tra quyền chia sẻ |
| Người được phép chốt, thay đổi, hủy lịch | Chủ quy trình | Kiểm soát hành động và trách nhiệm |

Nếu đầu vào thiếu người có thẩm quyền xác nhận thành phần, điều phối viên yêu cầu bổ sung. Không điền người tham gia theo suy đoán dựa trên tên tài liệu hoặc nội dung hồ sơ. Bài học chỉ nói về cuộc họp được tổ chức theo lịch; không thiết kế đường xử lý khẩn cấp hay quy tắc ra quyết định chuyên môn.

## 2. Không trộn các đối tượng nghiệp vụ

Một màn hình tổng hợp có thể hiển thị nhiều đối tượng, nhưng vòng đời và quyền sửa của chúng vẫn phải tách biệt.

| Đối tượng | Ý nghĩa trong ví dụ | Không được đồng nhất với |
|---|---|---|
| Hồ sơ người bệnh | Định danh người bệnh giả lập và các liên kết hồ sơ | Một lần đặt hẹn hoặc một cuộc họp |
| Lịch hẹn tiếp nhận | Cam kết người bệnh đến sử dụng dịch vụ theo lịch riêng | Lịch hội chẩn giữa những người được mời |
| Lượt khám/lượt phục vụ | Ngữ cảnh phục vụ đã mở, nếu có | Lời mời và phản hồi dự họp |
| Chỉ định/yêu cầu dịch vụ | Đối tượng do bên có thẩm quyền phát hành trong hệ thống nguồn | Yêu cầu điều phối phòng, giờ và người tham gia |
| Kết quả/tài liệu nguồn | Tài liệu có tác giả, phiên bản và trạng thái phát hành riêng | Trạng thái người tham gia đã đồng ý dự họp |
| Yêu cầu tổ chức hội chẩn | Công việc điều phối và đầu mối chịu trách nhiệm | Một kết luận hay quyết định chuyên môn |
| Phiên bản lịch hội chẩn | Khoảng thời gian, hình thức, nguồn lực và tập người được mời | Một phiên bản kết quả nguồn |
| Phản hồi tham gia | Ý kiến của một người đối với một phiên bản lịch | Bằng chứng người đó thực sự có mặt |

Một cuộc họp có thể liên quan tới một lượt phục vụ nhưng không tự tạo thêm lượt khám. Xác nhận tham dự không tự sinh chỉ định, không sửa kết quả và không phát sinh khoản thu. Nếu một hệ thống cần liên kết các đối tượng này, BA phải chỉ rõ mã tham chiếu, hệ thống làm nguồn và hành động được phép.

Trong FHIR R4, `Appointment` biểu diễn việc đặt lịch cho một sự kiện và có thể liên quan đến một hoặc nhiều `Encounter`. Đây là điểm tham khảo hữu ích để không coi lịch đã đặt là lượt phục vụ đã diễn ra. Bài học dùng mô hình nghiệp vụ nội bộ, không tuyên bố các trường dữ liệu dưới đây là một cấu trúc FHIR hoàn chỉnh. [HL7 FHIR R4: Appointment](https://hl7.org/fhir/R4/appointment.html).

## 3. Vai trò và ranh giới quyền hạn

### 3.1. Ai làm gì?

- **Đơn vị yêu cầu:** Cung cấp đầu vào đã phê duyệt, giải thích các ràng buộc vận hành và nhận lại trạng thái tổ chức.
- **Điều phối viên:** Đề xuất giờ, kiểm tra xung đột, phát hành lời mời, nhắc việc, quản lý thay đổi và theo dõi các điều kiện còn thiếu.
- **Người tham gia:** Phản hồi cho chính mình, xem phần lịch được phép và ghi nhận vấn đề vận hành. Đồng ý dự không có nghĩa là chấp thuận mọi nội dung tài liệu.
- **Người phê duyệt thành phần:** Quyết định danh sách bắt buộc, chấp thuận thay người hoặc thay đổi yêu cầu thành phần. Đây là đầu vào có thẩm quyền, không phải kết quả tính toán của bộ lập lịch.
- **Đơn vị quản lý hồ sơ:** Phê duyệt gói tài liệu, phạm vi người nhận và xử lý tài liệu được thay thế hoặc điều chỉnh.
- **Đầu mối phòng/hạ tầng:** Quản lý khả dụng của phòng, thiết bị hội họp và đường truy cập, không được mặc nhiên xem hồ sơ.
- **Thư ký:** Ghi nhận có mặt, vắng mặt, việc bàn giao biên bản và đầu việc hành chính theo phân quyền. Không tự diễn giải hoặc sửa nội dung chuyên môn.

Một người có thể mang nhiều vai trò, nhưng hệ thống vẫn phải lưu họ đang hành động với vai trò nào. Không lấy quyền quản trị tài khoản làm quyền mặc định đọc tài liệu người bệnh.

### 3.2. Phân quyền theo hành động, không chỉ theo màn hình

| Hành động | Quyền vận hành được đề xuất cho tình huống giả lập |
|---|---|
| Xem thời gian bận/rảnh của người tham gia | Điều phối được xem khối bận/rảnh, không cần biết nội dung các lịch khác |
| Đổi giờ, phòng hoặc hình thức | Điều phối được phân công; phải tạo phiên bản và ghi lý do |
| Sửa phản hồi cá nhân | Chính người được mời; người đại diện chỉ được ghi hộ khi có ủy quyền hợp lệ |
| Thay người bắt buộc | Có phê duyệt thành phần; không dùng thao tác chuyển tiếp lời mời để thay thế |
| Mở tài liệu nguồn | Được kiểm tra quyền tại mỗi lần mở, theo đúng gói được cấp |
| Xuất hoặc chuyển tiếp tài liệu | Quyền riêng, không suy ra từ quyền xem |
| Xem nhật ký an ninh đầy đủ | Vai trò kiểm tra được ủy quyền; người dùng thông thường chỉ xem lịch sử nghiệp vụ phù hợp |
| Sửa kết quả hoặc kết luận chuyên môn | Không thuộc chức năng điều phối lịch |

Nếu điều phối viên ghi nhận phản hồi qua điện thoại trong mô phỏng, bản ghi phải phân biệt người có ý kiến, người nhập hộ, thời điểm ý kiến được đưa ra, thời điểm nhập và căn cứ được phép ghi hộ. Không lưu mọi phản hồi dưới tên điều phối viên rồi coi đó là đồng ý của toàn bộ thành viên.

## 4. Mô hình dữ liệu tối thiểu cho bài toán điều phối

Các tên trường sau là đề xuất phục vụ phân tích, không phải tên trường bắt buộc của một chuẩn liên thông.

| Nhóm dữ liệu | Trường và ràng buộc đáng chú ý |
|---|---|
| Yêu cầu | `coordinationRequestId`, bên yêu cầu, chủ sở hữu, mã hồ sơ và lượt phục vụ tham chiếu, trạng thái đầu vào đã phê duyệt |
| Phiên bản lịch | `meetingId`, `scheduleVersion`, bắt đầu/kết thúc kèm múi giờ, hình thức, phòng hoặc điểm truy cập, lý do tạo phiên bản |
| Tập người tham gia | Định danh người/vai trò, bắt buộc hay tùy chọn, đơn vị, căn cứ được chọn, khoảng hiệu lực |
| Phản hồi | `responseId`, người phản hồi, `scheduleVersion`, trạng thái, thời điểm, nguồn nhập, mã chống xử lý lặp |
| Nguồn lực | Phòng/thiết bị, khoảng chiếm dụng, khoảng đệm, giữ chỗ tạm hay đặt chính thức, hạn giữ chỗ |
| Thông báo | Mã thông báo, phiên bản đích, người nhận, kênh, thời điểm gửi, kết quả chuyển phát và lần thử lại |
| Gói tài liệu | `packageId`, `packageVersion`, mã tài liệu và phiên bản nguồn, người được nhận, quyền và thời hạn |
| Ghi nhận thực tế | Có mặt/vắng mặt, người ghi nhận, thời điểm bắt đầu/kết thúc thực tế, ghi chú vận hành |
| Lịch sử | Sự kiện, người thực hiện, đối tượng, phiên bản trước/sau, lý do, kết quả, mã liên kết giao dịch |

Cần tách ít nhất ba trục phiên bản:

1. **Phiên bản lịch:** Thay khi đổi yếu tố mà người tham gia đã cam kết, như giờ, hình thức, địa điểm hoặc thành phần bắt buộc.
2. **Phiên bản gói tài liệu:** Thay khi thêm, rút hoặc thay thế tài liệu được chia sẻ. Không nhất thiết đổi giờ họp.
3. **Phiên bản tài liệu nguồn:** Do hệ thống quản lý hồ sơ phát hành. Bộ điều phối chỉ tham chiếu, không sao chép nội dung để tự sửa.

Ví dụ `scheduleVersion=2`, `packageVersion=3`, tài liệu `KQ-SIM-09@v2` là ba giá trị độc lập. Không dùng một cột “version=3” cho cả ba rồi suy ra người tham gia đã xác nhận mọi thứ.

## 5. Tách trạng thái lịch, phản hồi và hiện diện

### 5.1. Vòng đời lịch được đề xuất

| Trạng thái nội bộ | Ý nghĩa | Điều kiện ra khỏi trạng thái |
|---|---|---|
| Nháp | Chưa phát hành lời mời | Đủ đầu vào và được phép bắt đầu điều phối |
| Đang thu xếp | Có phương án giờ hoặc đang tìm phương án; còn thiếu điều kiện | Đủ điều kiện chốt, cần sửa phương án hoặc bị hủy |
| Đã chốt | Phiên bản hiện tại đã vượt qua cổng xác nhận | Có thay đổi quan trọng, bắt đầu ghi nhận thực tế hoặc hủy |
| Đang sắp lại | Phiên bản từng chốt không còn là cam kết sử dụng được | Phát hành phương án mới và đủ điều kiện chốt lại, hoặc hủy |
| Đã bắt đầu | Đã ghi nhận cuộc họp bắt đầu theo quyền vận hành | Ghi nhận kết thúc hoặc gián đoạn theo quy trình |
| Đã kết thúc | Đã ghi nhận kết thúc thực tế | Theo dõi bàn giao tài liệu hoặc đầu việc còn mở riêng |
| Đã hủy | Có quyết định hủy và lý do | Không khôi phục bằng cách sửa lịch sử; lập phiên bản/yêu cầu mới theo chính sách |

Tên trạng thái trong bảng là thiết kế nội bộ cho bài tập. “Đã kết thúc” chỉ phản ánh việc tổ chức cuộc họp, không xác nhận kết luận chuyên môn đã được phê duyệt hoặc tài liệu cuối cùng đã phát hành.

Ngoài trạng thái lịch, cần có cờ **sẵn sàng tổ chức** được đánh giá lại trước khi bắt đầu. Một lịch đã chốt thời gian có thể tạm mất cờ này khi tài liệu bị rút hoặc quyền chia sẻ thay đổi. Khi đó phải hiển thị lý do chặn và người xử lý; không cho bắt đầu bằng luồng thông thường đến khi các điều kiện vận hành được khôi phục. Không tự thay đổi giờ đã cam kết hoặc nội dung chuyên môn để vượt chặn.

### 5.2. Phản hồi từng người

Phân biệt **chưa phản hồi**, **đồng ý**, **tạm nhận** và **từ chối**. “Tạm nhận” có thể kèm một khung giờ đề xuất khác nhưng chưa đủ để coi người bắt buộc đã cam kết. Phản hồi phải gắn với đúng phiên bản, không chỉ với mã cuộc họp.

FHIR R4 `AppointmentResponse` là một tham khảo cho việc tách phản hồi khỏi lịch, với các mã `accepted`, `declined`, `tentative`, `needs-action`, người/vai trò phản hồi và liên kết đến lịch. Khi tích hợp, vẫn phải thỏa thuận cách xác định phiên bản mà phản hồi áp dụng; bài học không giả định một trường `scheduleVersion` có sẵn trong tài nguyên chuẩn. [HL7 FHIR R4: AppointmentResponse](https://hl7.org/fhir/R4/appointmentresponse.html).

### 5.3. Hiện diện và chuyển phát là hai nhóm bằng chứng khác

- **Gửi thành công:** Kênh đã nhận thông báo theo khả năng xác nhận của kênh.
- **Đã đọc:** Có tín hiệu đọc, nếu kênh hỗ trợ; không đồng nghĩa với đồng ý.
- **Đồng ý:** Có phản hồi hợp lệ cho phiên bản hiện tại.
- **Có mặt:** Có ghi nhận hiện diện thực tế được phép dùng.
- **Đã bàn giao:** Bên nhận đã nhận đúng tài liệu/đầu việc theo cơ chế bàn giao.

Không đặt quy tắc “sau khi gửi thư 5 phút thì tự đồng ý”. Không biến người đã từ chối thành vắng mặt khi cuộc họp chưa từng bắt đầu. Nếu nền tảng họp có tín hiệu kết nối, cần làm rõ đó là bằng chứng kết nối tài khoản hay đã được đơn vị chấp nhận là bằng chứng hiện diện.

## 6. Quy trình từ yêu cầu đến chốt lịch

```mermaid
flowchart TD
    A[Nhận yêu cầu đã được phê duyệt] --> B{Đủ mã liên kết và quyền điều phối?}
    B -- Chưa --> C[Trả việc bổ sung cho đầu mối]
    C --> A
    B -- Đủ --> D[Đề xuất giờ và kiểm tra xung đột]
    D --> E[Phát hành phiên bản lời mời]
    E --> F[Nhận và đối chiếu phản hồi theo phiên bản]
    F --> G{Đủ người bắt buộc, nguồn lực và quyền chia sẻ?}
    G -- Chưa --> H[Nhắc việc hoặc điều chỉnh phương án]
    H --> D
    G -- Đủ --> I[Kiểm tra lại và đặt nguồn lực nhất quán]
    I --> J{Đặt thành công?}
    J -- Không --> H
    J -- Có --> K[Chốt lịch và thông báo phiên bản hiện hành]
    K --> L[Ghi nhận hiện diện và kết thúc thực tế]
    L --> M[Bàn giao đầu việc, đóng điều phối]
```

### 6.1. Kiểm tra trùng lịch theo khoảng chiếm dụng

Không chỉ kiểm tra giờ bắt đầu có giống nhau hay không. Với hai khoảng nửa mở `[startA, endA)` và `[startB, endB)`, chúng giao nhau khi:

```text
startA < endB AND startB < endA
```

Đây là quy tắc tính khoảng thời gian dùng trong mô hình bài tập. Phòng có thể cần đệm trước/sau, còn người tham gia có thể có thời gian di chuyển theo chính sách của đơn vị. Các khoảng đệm phải được xác định riêng, không mặc định giống nhau cho mọi đối tượng.

Một lịch 15:00–15:30, đệm phòng 10 phút mỗi phía, chiếm phòng trong khoảng `[14:50, 15:40)`. Nếu lịch khác bắt đầu chiếm phòng lúc 15:40 thì không trùng theo quy ước này. BA phải xác nhận quy ước mốc biên với bên vận hành, đặc biệt khi các hệ thống chỉ lưu đến phút.

Mỗi mốc thời gian phải có múi giờ rõ ràng. Cùng một thời điểm có thể được hiển thị khác nhau cho người ở nơi khác; phản hồi phải ràng buộc với thời điểm tuyệt đối và phiên bản, không chỉ với chuỗi “15 giờ”.

### 6.2. Cổng xác nhận

Trong chính sách giả lập của bài, chỉ chốt khi đồng thời thỏa mãn:

- Yêu cầu vẫn còn hiệu lực và thành phần bắt buộc được phê duyệt.
- Mỗi vị trí bắt buộc đã được gắn với người cụ thể hợp lệ; người đó đồng ý cho phiên bản hiện tại.
- Không có phản hồi từ chối hoặc tạm nhận của một người bắt buộc chưa được giải quyết.
- Khoảng chiếm dụng của người và nguồn lực không xung đột ở thời điểm chốt.
- Giữ chỗ cần dùng chưa hết hạn và việc chuyển sang đặt chính thức thành công.
- Danh mục gói tài liệu và căn cứ chia sẻ cho thành phần bắt buộc đã được xác nhận. Tài liệu chỉ được mở trong cửa sổ quyền được cấp.
- Không có chặn vận hành như liên kết hồ sơ đang cần đối soát hoặc một thay đổi đang chờ phê duyệt.

Người tùy chọn chưa đồng ý không chặn cổng này trong chính sách giả lập. Nếu đơn vị có quy tắc khác, cần ghi thành yêu cầu riêng, không đổi âm thầm ý nghĩa “tùy chọn”.

Kiểm tra nguồn lực và chốt phải có cơ chế ngăn hai yêu cầu đồng thời cùng chiếm một chỗ. Nếu một giao dịch khác đã chiếm phòng sau lần kiểm tra trước, thao tác chốt thất bại, giữ lịch ở trạng thái chưa chốt và yêu cầu phương án khác. Không hiển thị “đã chốt” rồi mới gửi lỗi ở hậu cảnh.

### 6.3. Nhắc việc và chuyển đầu mối

Mốc nhắc, hạn phản hồi và người nhận việc quá hạn là cấu hình được đơn vị phê duyệt. Nhắc việc chỉ nhắm tới điều kiện còn thiếu, có giới hạn số lần và dừng khi lịch bị hủy hoặc phiên bản bị thay thế.

Thông báo tối thiểu chỉ cần mã cuộc họp, thời gian kèm múi giờ, hành động cần làm và điểm truy cập đã kiểm soát quyền. Tránh đưa nội dung hồ sơ, kết quả hay danh tính không cần thiết vào tiêu đề thông báo và lịch dùng chung.

## 7. Quản lý đổi lịch và phản hồi đến muộn

### 7.1. Thay đổi nào phải xác nhận lại?

| Thay đổi | Xử lý được chọn cho bài tập |
|---|---|
| Đổi giờ, ngày, địa điểm hoặc hình thức | Tạo phiên bản lịch mới; yêu cầu các người bắt buộc xác nhận lại |
| Thay người bắt buộc | Có phê duyệt trước; tạo phiên bản mới và cấp/thu hồi quyền theo người thực tế |
| Sửa lỗi chính tả trong nhãn không đổi cam kết | Lưu lịch sử chỉnh sửa; không tự đặt lại phản hồi |
| Thay tài liệu nguồn bằng bản đã điều chỉnh | Tạo phiên bản gói mới, thông báo người được quyền và theo dõi điều kiện bàn giao; không tự sửa phản hồi dự họp |
| Hủy cuộc họp | Chấm dứt hiệu lực lời mời, giải phóng nguồn lực và thu hồi quyền cấp riêng cho cuộc họp |

Với một lịch đã chốt cần đổi, chính sách giả lập chọn **vô hiệu cam kết cũ ngay khi phát hành phiên bản thay thế**. Lịch chuyển “Đang sắp lại”, các phản hồi phiên bản cũ được giữ làm lịch sử nhưng không đủ để chốt phiên bản mới. Nguồn lực cũ được giải phóng, nguồn lực mới được giữ/đặt theo kiểm tra mới. Chính sách này không bảo đảm còn phòng cũ nếu muốn quay lại; điểm đánh đổi phải được người vận hành chấp thuận.

Quá trình đổi phiên bản cần nhất quán: nếu không lưu thành công toàn bộ chuyển đổi thì phiên bản trước không bị mất một phần dữ liệu. Nếu đã phát hành phiên bản mới nhưng chưa đặt được phòng mới, trạng thái phải thể hiện rõ “Đang sắp lại, chưa có phòng”, không dùng xác nhận cũ để che phần thiếu.

### 7.2. Phản hồi cũ, lặp và phản hồi thay mặt

Ví dụ lời mời có bộ khóa nội bộ `(meetingId, scheduleVersion, participantId)`. Khi nhận phản hồi:

1. Xác thực người gửi hoặc quyền ghi hộ.
2. Xác định phiên bản từ dữ liệu ràng buộc với lời mời; không lấy phiên bản mới nhất để điền thay.
3. Nếu là phản hồi lặp cùng mã xử lý, ghi nhận lần chuyển phát nhưng không tạo thêm một lần đồng ý.
4. Nếu phản hồi đến từ phiên bản đã thay thế, lưu dấu vết và trả hướng dẫn mở phiên bản hiện hành; không đổi phản hồi đang có của phiên bản mới.
5. Nếu người đó đổi ý trong cùng phiên bản còn mở, tạo sự kiện phản hồi mới và tính trạng thái hiện hành theo thứ tự được hệ thống chấp nhận.

Cần quy định cách phân xử hai phản hồi gần đồng thời. Chỉ dựa vào đồng hồ trên thiết bị người dùng có thể làm phản hồi cũ ghi đè phản hồi mới; một lựa chọn là dùng phiên bản bản ghi và thứ tự chấp nhận tại máy chủ, vẫn lưu thời điểm do nguồn cung cấp để kiểm tra.

## 8. Chia sẻ tài liệu và nhật ký phải đi cùng thay đổi lịch

### 8.1. Xác nhận dự họp không phải là quyền đọc hồ sơ

Một người được mời có thể được xem giờ họp nhưng chưa được phép mở tài liệu. Ngược lại, một người có quyền hồ sơ từ công việc khác không tự trở thành người đã đồng ý tham gia cuộc họp này.

Đề xuất kiểm soát cho tình huống giả lập:

- Đối chiếu đúng định danh người nhận, đơn vị, vai trò, mục đích, phạm vi tài liệu và thời hạn.
- Chỉ cấp quyền cuộc họp khi các điều kiện được đơn vị quản lý hồ sơ xác nhận; người tùy chọn cần đồng ý và được cấp riêng trước khi mở.
- Kiểm tra quyền tại lần truy cập, không chỉ lúc tạo đường dẫn.
- Khi người tham gia bị thay, thu hồi quyền phát sinh riêng từ cuộc họp cho người cũ. Không tự xóa quyền từ một nhiệm vụ hợp lệ khác.
- Khi hủy hoặc hết hạn, ngừng truy cập qua gói cuộc họp và xử lý bản xuất theo chính sách. Việc thu hồi đường dẫn không thể bảo đảm xóa được một bản đã tải xuống.
- Tài liệu mới hoặc tài liệu điều chỉnh phải qua quy trình nguồn; điều phối viên không sửa nội dung chuyên môn để “đồng bộ cho tiện”.

FHIR R4 `Consent` biểu diễn các lựa chọn cho phép hoặc từ chối trong một bối cảnh chính sách, theo người/vai trò, mục đích và thời gian. Bản ghi này không tự thực thi phân quyền. Trong dự án thật, cơ sở phải xác định căn cứ chia sẻ và chính sách áp dụng; bài tập không đưa ra kết luận pháp lý hoặc mặc định mọi hoạt động đều dùng cùng một mẫu chấp thuận. [HL7 FHIR R4: Consent](https://hl7.org/fhir/R4/consent.html).

### 8.2. Ba lớp lịch sử khác nhau

1. **Lịch sử điều phối:** Ai đổi lịch, đổi từ đâu sang đâu, tại sao và ai chịu trách nhiệm tiếp theo.
2. **Dòng phiên bản tài liệu:** Gói nào tham chiếu bản nào; tài liệu nào thay thế tài liệu nào; thời điểm bên nhận được thông báo hoặc xác nhận nhận bản mới.
3. **Nhật ký truy cập:** Ai yêu cầu xem/xuất tài liệu, kết quả cho phép hay từ chối, thời điểm và căn cứ quyết định.

FHIR R4 `AuditEvent` cung cấp mô hình tham khảo cho sự kiện phục vụ kiểm tra an ninh. Không nên coi nhật ký an ninh là màn hình cộng tác để mọi người cùng sửa. Các lịch sử nghiệp vụ và báo cáo dành cho người dùng phải được phân quyền riêng. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Nhật ký nên chứa mã tham chiếu và kết quả thao tác thay vì chép toàn bộ hồ sơ vào thông điệp lỗi. Một lần mở bị từ chối cũng là sự kiện cần truy vết. Nếu ghi log thất bại, hệ thống phải có cơ chế phát hiện và xử lý theo chính sách đã chọn; không báo đã ghi đầy đủ trong khi sự kiện chỉ còn nằm trong bộ nhớ tạm.

## 9. Sản phẩm mẫu: chốt đúng phiên bản, không kế thừa đồng ý cũ

### 9.1. Dữ kiện giả lập

Cơ sở **SIM-An Bình** có yêu cầu điều phối `YC-HC-SIM-003`, liên quan hồ sơ `NB-SIM-042` và lượt phục vụ `LK-SIM-107`. Lịch hẹn tiếp nhận `LH-SIM-088` là đối tượng khác và không được đổi theo cuộc họp này.

Người có thẩm quyền đã xác nhận `U-A` và `U-B` là hai người bắt buộc; `U-C` là người tùy chọn. Điều phối viên `U-D` không được tự thay `U-B` bằng người khác. Mọi nội dung chuyên môn được coi là dữ liệu ngoài phạm vi bài tập.

- Cuộc họp `HC-SIM-032`, ngày 20/06/2030, múi giờ `+07:00`.
- Phương án v1: 14:00–14:30; phòng `PH-SIM-02`; phòng cần đệm 10 phút trước và sau.
- Sau khi lời mời v1 được phát hành, hệ thống nguồn ghi nhận một lịch phục vụ khác của `U-B` chiếm `[14:15, 14:45)`. Không được ghi đè lịch đó; đây là xung đột mới cần phát hiện trước khi chốt.
- Sau khi kiểm tra các lịch còn lại, khung 15:00–15:30 là khả dụng cho hai người bắt buộc. Phòng trống trong `[14:50, 15:40)`.
- Gói `GOI-SIM-032@1` đã được chủ hồ sơ phê duyệt cho `U-A` và `U-B`, hiệu lực truy cập từ 14:45 đến 16:00. `U-C` chưa được cấp quyền tài liệu.
- Phòng được giữ tạm cho v2 đến 12:00 cùng ngày. Đây là hạn cấu hình của ví dụ, không phải thời hạn chung cho cơ sở y tế.

### 9.2. Diễn biến và kết quả mong đợi

| Thời điểm `+07:00` | Sự kiện giả lập | Xử lý vận hành mong đợi |
|---|---|---|
| 08:50 | Sau kiểm tra khả dụng ban đầu, phát hành lời mời v1 ở trạng thái đang thu xếp | Chưa chốt; phản hồi v1 chỉ áp dụng cho phương án 14:00–14:30 |
| 09:00 | Kiểm tra lại nguồn lực trước khi chốt v1 | Phát hiện lịch mới của `U-B` giao khoảng; không chốt v1 |
| 09:10 | Đầu mối chọn phương án 15:00–15:30 | Tạo v2; ghi v1 không được sử dụng; giữ phòng tới hạn đã định |
| 09:15 | Phát hành lời mời v2 | `U-A`, `U-B`, `U-C` đều có phản hồi ban đầu là chưa phản hồi cho v2 |
| 09:20 | `U-B` đồng ý v2 | Vẫn chưa chốt vì thiếu `U-A` |
| 09:22 | Nhận một phản hồi đồng ý v1 của `U-A` từ lời mời cũ | Lưu sự kiện phản hồi lỗi thời; không dùng để chốt v2 |
| 09:23 | Cùng phản hồi v1 được chuyển lại lần nữa | Không nhân đôi phản hồi; giữ dấu vết chuyển phát lặp |
| 09:30 | `U-A` đồng ý v2; `U-C` tạm nhận v2 | Đủ phản hồi bắt buộc; `U-C` không chặn nhưng cũng chưa có quyền mở tài liệu |
| 09:31 | Kiểm tra lại nguồn lực và căn cứ chia sẻ đều đạt | Đặt chính thức phòng/người bắt buộc cho v2, chuyển đã chốt, phát thông báo v2 |
| 14:50 | `U-A` mở gói qua hệ thống giả lập | Kiểm tra danh tính, phiên bản gói và thời hạn, ghi nhận kết quả truy cập |
| 15:00–15:30 | Thư ký ghi nhận bắt đầu, có mặt và kết thúc theo dữ kiện được cung cấp | Lưu hiện diện riêng, không suy ra có mặt từ phản hồi đồng ý |
| 16:00 | Quyền cấp riêng cho gói cuộc họp hết hiệu lực | Từ chối truy cập tiếp bằng quyền này, giữ lịch sử theo chính sách |

Phản hồi v1 ở đây xuất phát từ lời mời đã phát hành trong giai đoạn thu xếp, không chứng minh v1 từng được chốt. Việc kiểm tra trước khi phát lời mời không thay thế kiểm tra lại nguồn lực tại thời điểm chốt.

### 9.3. Kiểm chứng các nhánh dễ bỏ sót

**Nhánh A: `U-B` phát sinh lịch khác giao khoảng ngay trước 09:31.** Đây là nhánh thay thế, không cộng vào diễn biến chốt thành công ở trên. Thao tác chốt không được thành công một phần. Giữ phản hồi cho v2 làm dữ liệu hiện có, đánh dấu xung đột và giao điều phối xử lý với đầu mối nguồn. Giữ phòng tạm vẫn chỉ có hiệu lực đến hạn đã định. Nếu cần đổi một yếu tố cam kết theo chính sách mục 7, tạo v3 và lấy lại phản hồi bắt buộc, không âm thầm dời giờ hoặc hủy lịch khác của `U-B`.

**Nhánh B: quá 12:00 mà chưa đặt chính thức.** Đây là một nhánh thay thế khác: giả sử `U-A` chưa phản hồi lúc 09:30. Giữ phòng tạm đã hết hạn khi đủ phản hồi lúc 12:05, vì vậy hệ thống vẫn phải kiểm tra lại khả dụng, không coi phòng đã thuộc cuộc họp. Thông báo nhắc chỉ đề cập việc chưa hoàn tất xác nhận, không chứa tài liệu hồ sơ.

**Nhánh C: chủ hồ sơ thông báo `KQ-SIM-09@v1` được thay bằng `@v2`.** Chủ hồ sơ phát hành thay đổi, còn điều phối tạo `GOI-SIM-032@2` tham chiếu bản mới và ghi quan hệ thay thế. Theo chính sách ví dụ, cuộc họp tạm mất cờ “đủ tài liệu”, được khôi phục khi bên quản lý hồ sơ xác nhận bản cập nhật đã sẵn sàng và hoàn tất bước bàn giao bắt buộc. Phản hồi dự họp v2 không tự biến thành xác nhận đã nhận bản mới. Không ghi nội dung kết quả vào nhật ký điều phối.

**Nhánh D: phát hiện nghi trùng hồ sơ trước khi chia sẻ.** Đặt chặn chia sẻ và giao chủ hồ sơ đối soát. Không tự gộp `NB-SIM-042` với mã khác chỉ vì trùng tên. Nếu sau đó có quyết định gộp hợp lệ từ quy trình quản lý hồ sơ, cập nhật liên kết với bằng chứng phê duyệt, mã trước/sau và lịch sử truy vết. Kiểm tra lại phạm vi tài liệu trước khi bỏ chặn; không sửa lịch hẹn tiếp nhận hoặc các khoản thu chỉ vì đổi mã tham chiếu.

**Nhánh E: hủy một dịch vụ đã thu tiền liên quan đến cùng lượt phục vụ.** Hủy cuộc họp và hủy dịch vụ là hai quyết định khác nhau. Ví dụ một dịch vụ giả lập có giá 600.000 đồng, đã thu đủ 200.000 đồng từ người bệnh và 400.000 đồng từ bên chi trả theo xác nhận thanh toán của hệ thống nguồn. Nếu có quyết định hủy toàn bộ dịch vụ và chính sách hoàn đủ đã được phê duyệt, công việc hoàn tiền phải đối chiếu riêng 200.000 đồng cho người bệnh và 400.000 đồng cho bên chi trả ban đầu. Đó là tiền thực thu trong ví dụ, không phải số dự kiến bảo hiểm sẽ chấp nhận. Bộ điều phối chỉ liên kết trạng thái tác vụ hoàn; không tự hoàn 600.000 đồng cho người bệnh hoặc coi lời mời bị hủy là chứng từ hoàn tiền.

### 9.4. Sản phẩm đầu ra hoàn chỉnh của nhánh thành công

Từ diễn biến mục 9.2, bộ đặc tả bàn giao cho đội xây dựng và kiểm thử gồm bảng kết quả dưới đây, quy tắc ở mục 6–8 và bộ tiêu chí HC-01 đến HC-12 ở mục 10. Không cộng kết quả của các nhánh thay thế mục 9.3 vào bảng này.

| Thành phần đầu ra | Giá trị/kết quả phải nghiệm thu |
|---|---|
| Liên kết nghiệp vụ | `YC-HC-SIM-003` → `HC-SIM-032`; tham chiếu `NB-SIM-042`, `LK-SIM-107`; `LH-SIM-088` không đổi |
| Cam kết được dùng | v2, ngày 20/06/2030, 15:00–15:30 `+07:00`, `PH-SIM-02`; v1 lưu lịch sử, không còn hiệu lực |
| Phản hồi v2 tại 09:30 | `U-A=đồng ý`, `U-B=đồng ý`, `U-C=tạm nhận`; không dùng phản hồi v1 của `U-A` để tính v2 |
| Đặt nguồn lực lúc 09:31 | Người bắt buộc khả dụng trong 15:00–15:30; phòng được đặt chính thức cho `[14:50, 15:40)` sau kiểm tra lại; giữ tạm không còn là căn cứ đặt |
| Quyền gói | `GOI-SIM-032@1`, chỉ `U-A` và `U-B`, cửa sổ truy cập `[14:45, 16:00)` `+07:00`; không tự cấp quyền cho `U-C` |
| Hiện diện và kết thúc | Thư ký ghi thực tế theo quyền; lịch đã kết thúc sau 15:30 không đồng nghĩa mọi người đồng ý đều có mặt hoặc mọi đầu việc đã đóng |
| Dấu vết bắt buộc | Tạo v2, phản hồi v1 lỗi thời và lần chuyển phát lặp, phản hồi v2, kết quả chốt/đặt phòng, kết quả thông báo, truy cập 14:50 và hết hiệu lực quyền lúc 16:00 |
| Phạm vi không tác động | Không tự tạo chỉ định, sửa kết quả, đổi lịch tiếp nhận, thu/hoàn tiền hay gửi lời mời thật |

Mẫu một bản ghi nghiệp vụ đề xuất cho sự kiện 09:22: `meetingId=HC-SIM-032`, `receivedScheduleVersion=1`, `currentScheduleVersion=2`, `participantId=U-A`, `result=STALE_RESPONSE_IGNORED`, kèm mã phản hồi/mã chống lặp do nguồn cung cấp, thời điểm nhận và mã liên kết xử lý. Lần 09:23 ghi thêm lần chuyển phát của cùng mã, không tạo phản hồi có hiệu lực mới. Mẫu chỉ biểu diễn hợp đồng dữ liệu nội bộ, không phải cấu trúc FHIR hoặc nội dung thông báo gửi ra ngoài.

### 9.5. Vì sao chọn các điểm thiết kế này?

1. **Tách ba trục phiên bản:** Phản hồi chỉ ràng buộc với phiên bản lịch, còn gói và tài liệu có dòng phiên bản riêng. Nhờ vậy bản kết quả mới không bị hiểu nhầm là người tham gia đã xác nhận lịch mới hoặc đã nhận tài liệu mới.
2. **Tách kiểm tra ban đầu khỏi đặt chính thức:** Lịch của `U-B` có thể thay đổi sau khi gửi v1; việc chốt phải kiểm tra lại và bảo đảm nguồn lực không được cấp hai lần. Nếu chốt thất bại thì không công bố một cam kết chưa tồn tại.
3. **Tách phản hồi, quyền và hiện diện:** `U-C` không chặn chốt vì là người tùy chọn, nhưng vẫn không được mở gói khi chưa có quyền. Tương tự, đồng ý v2 không đủ làm bằng chứng đã có mặt.
4. **Tách điều phối khỏi quyết định nguồn:** Nghi trùng hồ sơ, tài liệu điều chỉnh và hoàn tiền đều có chủ xử lý riêng. Bộ điều phối giữ liên kết và chặn đúng bước thay vì sửa nguồn để vượt chặn, giúp đối soát được trách nhiệm.

## 10. Các quy tắc và tiêu chí nghiệm thu nên viết rõ

| Mã | Tình huống kiểm chứng | Kết quả có thể quan sát |
|---|---|---|
| HC-01 | Một người bắt buộc chưa phản hồi, các người khác đồng ý | Không chốt; hiển thị chính xác người còn thiếu và phiên bản |
| HC-02 | Hai lịch khác giờ bắt đầu nhưng khoảng chiếm dụng giao nhau | Báo xung đột của đúng người/phòng; không công bố lịch đã chốt |
| HC-03 | Cùng phản hồi được nhận hai lần | Một phản hồi có hiệu lực, có dấu vết các lần nhận, không gửi nhắc sai vì nhân đôi |
| HC-04 | Phản hồi đồng ý v1 đến sau khi v2 đã phát hành | Không thay trạng thái phản hồi v2; có lịch sử và hướng dẫn phản hồi phiên bản mới |
| HC-05 | Hai giao dịch đồng thời muốn chốt một phòng | Tối đa một giao dịch đặt thành công; giao dịch còn lại chưa chốt và thấy lý do |
| HC-06 | Người tùy chọn bấm đường dẫn tài liệu khi chưa có quyền | Bị từ chối dù biết đường dẫn; sự kiện được ghi; không lộ nội dung qua lỗi |
| HC-07 | Thay người bắt buộc đã được phê duyệt | Tạo phiên bản lịch mới, thu hồi quyền cuộc họp của người cũ và kiểm tra quyền người mới |
| HC-08 | Gói tài liệu thay phiên bản | Giữ quan hệ cũ/mới; có bằng chứng bàn giao cần thiết; không đánh dấu đã đọc bằng phản hồi dự họp |
| HC-09 | Kênh thông báo lỗi sau khi dữ liệu chốt đã lưu thành công | Lịch vẫn phản ánh trạng thái thật; có tác vụ gửi lại đúng phiên bản, không tạo cuộc họp thứ hai |
| HC-10 | Người đã đồng ý không xuất hiện | Ghi nhận thực tế theo quyền; không sửa lịch sử phản hồi để che vắng mặt |
| HC-11 | Lịch bị hủy khi tác vụ nhắc đang chờ | Dừng nhắc phiên bản đó, giải phóng nguồn lực và thu hồi quyền cuộc họp theo quy định |
| HC-12 | Một dịch vụ liên quan bị hủy sau thu tiền | Theo dõi quyết định, hóa đơn và tác vụ hoàn riêng; không tự đổi trách nhiệm chi trả bằng trạng thái lịch |

Đối với HC-09, phải có mã liên kết giữa giao dịch chốt và thông báo. Khi gửi lại, hệ thống kiểm tra phiên bản còn hiệu lực; nếu lịch đã đổi, không phát lại một lời mời cũ như thể đó là lịch hiện hành.

## Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả | Cách sửa ở mức yêu cầu |
|---|---|---|
| Một trạng thái “đã xác nhận” cho cả cuộc họp và từng người | Không biết đang thiếu ai hoặc đã chốt trên căn cứ nào | Tách trạng thái lịch, phản hồi theo người và điều kiện chốt |
| Người được mời được coi là có mọi quyền hồ sơ | Chia sẻ quá phạm vi, khó thu hồi | Quyền theo gói, người nhận, hành động và thời hạn |
| Đổi giờ nhưng giữ các đồng ý cũ | Chốt một cam kết mà người tham gia chưa nhận | Gắn phản hồi với phiên bản và xác nhận lại thay đổi quan trọng |
| Giữ phòng tạm không có hạn | Tắc nguồn lực dù chưa có lịch chắc chắn | Có hạn, cơ chế hết hạn và kiểm tra lại lúc chốt |
| Xem dữ liệu bận/rảnh là đủ bảo đảm đặt thành công | Hai bên cùng đặt được một nguồn lực | Ràng buộc khi ghi và phản hồi thất bại rõ ràng |
| Chỉ lưu trạng thái cuối | Không giải thích được lần đổi/hủy hay phản hồi lỗi thời | Lưu sự kiện và quan hệ phiên bản, không ghi đè mất dấu |
| Đưa toàn bộ hồ sơ vào lịch hoặc tệp gửi kèm | Tài liệu tiếp tục lưu hành sau khi lịch đã thay | Thông báo tối thiểu và truy cập qua điểm kiểm soát quyền |
| Hủy lịch tự động hủy mọi dịch vụ liên quan | Sai hóa đơn, sai công nợ hoặc hoàn tiền sai người | Tách lệnh hủy dịch vụ, quyền phê duyệt và luồng đối chiếu tài chính |

## Câu hỏi BA cần chốt với đơn vị vận hành

- Thành phần bắt buộc là người cụ thể hay một vị trí cần được đơn vị phân công người? Ai có quyền đổi người đó?
- “Tạm nhận” chặn xác nhận đến khi nào? Ai xử lý người không phản hồi?
- Đổi phòng trong cùng cơ sở có cần xác nhận lại không? Có phân biệt sửa nhãn và thay địa điểm thực tế không?
- Giữ chỗ tạm chiếm tài nguyên nào, hết hạn lúc nào và ai được gia hạn?
- Khi có nhiều hệ thống lịch, hệ thống nào quyết định đặt chính thức? Bằng chứng đồng bộ thất bại được giao cho ai?
- Hồ sơ được chia sẻ từ lúc nào, hết hiệu lực lúc nào? Người ngoài đơn vị được xác minh ra sao?
- Ai xác nhận gói tài liệu mới đã sẵn sàng sau khi nguồn phát hành bản điều chỉnh? Cần bằng chứng nhận bản mới ở bước nào?
- Ai được ghi hiện diện, ghi hộ phản hồi hoặc sửa một ghi nhận sai? Bản sửa được truy vết thế nào?
- Lịch kết thúc nhưng biên bản hoặc tác vụ hoàn tiền còn mở thì trách nhiệm theo dõi thuộc ai?

Các chỉ số vận hành có thể theo dõi gồm thời gian từ yêu cầu đủ đầu vào đến chốt lịch, số lần thay phương án, số yêu cầu bị chặn vì nguồn lực và số phản hồi lỗi thời. Mỗi chỉ số phải xác định mốc đầu/cuối và mẫu số; ví dụ tỷ lệ chốt đúng hạn chỉ tính trên các yêu cầu đủ đầu vào có hạn chốt đã được ghi nhận. Không dùng các chỉ số này thay cho đánh giá chuyên môn.

## Bài thực hành

Năm bài dưới đây độc lập với nhau và với sản phẩm mẫu. Mọi mốc thời gian đều trong cùng ngày giả lập của từng bài, múi giờ `+07:00`; mọi thao tác chỉ thực hiện trên bảng đặc tả, không phát thông báo hoặc mở hồ sơ thật.

### Bài 1. Tách đối tượng và điều kiện còn thiếu

**Đầu vào:** Yêu cầu `YC-SIM-A01` đã được phép tổ chức cuộc họp `HC-SIM-A01` v3 cho hồ sơ `NB-SIM-A01`, tham chiếu lượt phục vụ `LK-SIM-A01` và lịch tiếp nhận `LH-SIM-A01`. Tài liệu `KQ-SIM-A01@1` do hệ thống nguồn quản lý. Người bắt buộc `U-M` đã đồng ý v3; người bắt buộc `U-N` chưa phản hồi; phòng khả dụng và căn cứ chia sẻ đã được xác nhận.

**Đầu ra:** Lập bảng phân biệt sáu mã đối tượng và quyền thay đổi của điều phối viên; kết luận có được chốt v3 không, nêu đúng người còn thiếu và hành động tiếp theo. Không tự sửa tài liệu hoặc lịch tiếp nhận để hoàn tất bài.

### Bài 2. Chọn phòng theo khoảng có đệm

**Đầu vào:** Cuộc họp `HC-SIM-B02` dự kiến 10:00–10:30 ngày 15/08/2030; cả hai người bắt buộc đều khả dụng. Phòng cần đệm 10 phút trước/sau. `PH-SIM-R1` đã bị chiếm trong `[09:20, 09:50)` và `[10:35, 11:00)`; `PH-SIM-R2` đã bị chiếm trong `[09:20, 09:50)` và `[10:40, 11:00)`. Không có lịch khác; quy ước các khoảng là nửa mở.

**Đầu ra:** Tính khoảng chiếm phòng, lập bảng kiểm tra từng khoảng giao nhau, chọn phương án khả dụng và nêu kiểm tra phải lặp lại trước khi chốt. Phân biệt rõ “khả dụng theo dữ liệu đầu vào” với “đã đặt thành công”.

### Bài 3. Xử lý phản hồi lỗi thời và chuyển phát lặp

**Đầu vào:** `HC-SIM-C03` hiện ở v5, đang thu xếp. `U-E`, `U-F` là người bắt buộc; `U-T` tùy chọn. Ban đầu mọi phản hồi v5 là chưa phản hồi. Hệ thống lần lượt nhận: `R-501` từ `U-E` đồng ý v4 lúc 08:01; `R-502` từ `U-F` đồng ý v5 lúc 08:02; chuyển lại chính `R-502` lúc 08:03; `R-503` từ `U-T` tạm nhận v5 lúc 08:04. Danh tính và nguồn gửi đều hợp lệ, không có thao tác ghi hộ. Phòng đang được giữ hợp lệ, chưa có xung đột; `U-T` không có quyền gói tài liệu.

**Đầu ra:** Lập bảng bốn lần nhận, nêu phản hồi có hiệu lực trên v5, sự kiện cần lưu và điều kiện còn thiếu để chốt. Kết luận việc `U-T` biết đường dẫn gói có cho phép mở gói không.

### Bài 4. Đổi tài liệu và thay người đã được phê duyệt

**Đầu vào:** `HC-SIM-D04` v7 đã chốt 11:00–11:30 ngày 16/08/2030, người bắt buộc `U-G`, `U-H` đã đồng ý. `GOI-SIM-D04@1` tham chiếu `KQ-SIM-D04@1`, quyền riêng của cuộc họp cấp cho hai người này. Lúc 10:30, chủ hồ sơ phát hành `KQ-SIM-D04@2` thay bản cũ, yêu cầu cập nhật gói và bàn giao; chưa có bằng chứng bàn giao bản mới. Lúc 10:35, người có thẩm quyền phê duyệt thay `U-H` bằng `U-J`. `U-J` chưa có quyền tài liệu. Chính sách đổi phiên bản và cờ sẵn sàng áp dụng như mục 5, 7, 8; chưa có xác nhận lại hoặc kết quả giữ/đặt nguồn lực mới. `U-H` có một quyền khác từ nhiệm vụ độc lập vẫn hợp lệ.

**Đầu ra:** Viết bảng chuyển đổi cho hai mốc, nêu riêng phiên bản lịch, phiên bản gói, phản hồi bắt buộc, quyền cần cấp/thu hồi và cờ sẵn sàng. Nêu điều kiện để chốt lại và bắt đầu; xác định rõ đầu việc của điều phối, chủ hồ sơ và người phê duyệt. Không tự chỉnh nội dung kết quả.

### Bài 5. Thiết kế nghiệm thu hủy lịch và theo dõi hoàn tiền

**Đầu vào:** `HC-SIM-E05` bị hủy hợp lệ lúc 13:00, trong hàng chờ còn tác vụ nhắc lúc 13:10. Một dịch vụ khác cùng lượt phục vụ có quyết định hủy toàn bộ riêng và chính sách hoàn đủ đã được phê duyệt. Giá dịch vụ là 750.000 đồng; hệ thống thanh toán xác nhận thực thu 250.000 đồng từ người bệnh và 500.000 đồng từ bên chi trả, chưa hoàn đồng nào. Cuộc họp không có khoản thu riêng. Nguồn lực và quyền cấp riêng cho cuộc họp cần được giải phóng/thu hồi; quyền từ nhiệm vụ khác không đổi.

**Đầu ra:** Lập bảng đối chiếu hoàn theo từng bên và tổng tiền, tách chủ xử lý hủy lịch khỏi chủ xử lý hoàn tiền. Viết ba tiêu chí Given–When–Then cho dừng nhắc, thu hồi quyền và đối chiếu hoàn; nêu bằng chứng cần có để đóng từng đầu việc. Chỉ thiết kế yêu cầu, không thực hiện hoàn tiền.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Bảng tối thiểu:

| Mã | Đối tượng | Giới hạn điều phối |
|---|---|---|
| `YC-SIM-A01` | Yêu cầu tổ chức đã được phép | Theo dõi đầu vào, tiến độ, đầu mối theo quyền; không tự thay quyết định phê duyệt |
| `HC-SIM-A01` | Cuộc họp, hiện ở v3 | Đề xuất/đổi phương án và chốt theo quyền, phải lưu phiên bản |
| `NB-SIM-A01` | Hồ sơ người bệnh | Chỉ liên kết, không tự sửa định danh hoặc gộp hồ sơ |
| `LK-SIM-A01` | Lượt phục vụ | Tham chiếu ngữ cảnh, không tự tạo hoặc đóng lượt bằng trạng thái cuộc họp |
| `LH-SIM-A01` | Lịch tiếp nhận | Không đổi theo lịch hội chẩn nếu chưa có yêu cầu riêng |
| `KQ-SIM-A01@1` | Tài liệu nguồn đã có phiên bản | Chỉ tham chiếu bản được phép, không sửa nội dung |

Không chốt v3 vì thiếu phản hồi của người bắt buộc `U-N`. Nhắc đúng người, đúng phiên bản theo cấu hình và giữ trạng thái đang thu xếp; phòng trống không thay thế được cam kết của `U-N`.

**Bài 2.** Khoảng phòng cần là `[09:50, 10:40)`. Với cả hai phòng, khoảng cũ kết thúc 09:50 không giao khoảng mới. Khoảng sau của `PH-SIM-R1` bắt đầu 10:35 nên giao trong `[10:35, 10:40)`; phòng này không đạt. Khoảng sau của `PH-SIM-R2` bắt đầu đúng 10:40 nên không giao theo quy ước nửa mở; chọn `PH-SIM-R2` làm phương án. Vẫn phải kiểm tra lại người, phòng, hạn giữ và đặt nhất quán lúc chốt vì dữ liệu khả dụng có thể thay đổi.

**Bài 3.** Bốn kết quả lần lượt là: `R-501` lỗi thời, lưu nhưng không cập nhật phản hồi v5 của `U-E`; `R-502` cập nhật `U-F=đồng ý`; lần nhận lặp `R-502` chỉ bổ sung dấu vết chuyển phát; `R-503` cập nhật `U-T=tạm nhận`. Trên v5 còn `U-E=chưa phản hồi`, nên chưa chốt dù `U-F` đã đồng ý. Tính ba sự kiện phản hồi khác mã và bốn lần nhận, không tính hai đồng ý của `U-F`. `U-T` không được mở gói chỉ vì biết đường dẫn; yêu cầu truy cập phải bị từ chối và ghi nhật ký theo quyền thực tế.

**Bài 4.** Lúc 10:30, chủ hồ sơ giữ trách nhiệm nội dung `KQ-SIM-D04@2`; điều phối tạo `GOI-SIM-D04@2` tham chiếu bản mới, lưu quan hệ thay thế và giao bàn giao. Lịch vẫn v7 và phản hồi dự họp của `U-G`, `U-H` vẫn là lịch sử hợp lệ cho v7, nhưng cờ sẵn sàng bị chặn vì tài liệu chưa bàn giao. Không tự đổi phản hồi thành bằng chứng nhận tài liệu.

Lúc 10:35, phê duyệt thay người là căn cứ tạo v8 với `U-G`, `U-J` bắt buộc; cuộc họp chuyển đang sắp lại khi phát hành v8, cam kết v7 hết hiệu lực và nguồn lực cũ được giải phóng theo chính sách đã chọn. Gói vẫn @2 nếu tập tài liệu không đổi; quyền người nhận được cập nhật có lịch sử: thu hồi quyền riêng cuộc họp của `U-H`, giữ quyền nhiệm vụ độc lập, và kiểm tra/phê duyệt quyền `U-J` trước khi cấp. Quyền không tự phát sinh chỉ vì được thay vào danh sách. Cần phản hồi v8 của cả `U-G`, `U-J`, giữ/đặt nguồn lực mới thành công và căn cứ chia sẻ hợp lệ để chốt lại; muốn bắt đầu còn phải hoàn tất bàn giao tài liệu, kiểm tra quyền đúng thời hạn và gỡ các chặn sẵn sàng. Người phê duyệt quyết định thành phần, không để điều phối chọn người thay dựa trên nội dung kết quả.

**Bài 5.** Bảng đối chiếu yêu cầu hoàn: người bệnh 250.000 đồng, bên chi trả 500.000 đồng, tổng 750.000 đồng. Đây là khoản phải theo dõi từ số đã thu và quyết định hoàn đủ, chưa phải bằng chứng đã hoàn. Điều phối quản lý hủy lịch/nguồn lực/thông báo/quyền; bộ phận tài chính có thẩm quyền xử lý hoàn ở hệ thống nguồn và trả mã liên kết, không chuyển cả 750.000 đồng cho người bệnh.

- **Given** lịch đã hủy lúc 13:00, **When** tác vụ nhắc 13:10 được xét chạy, **Then** kiểm tra trạng thái/phiên bản và bỏ gửi, lưu lý do cùng mã tác vụ. Bằng chứng đóng đầu việc là trạng thái dừng và các nguồn lực đã giải phóng, không chỉ một cờ hủy.
- **Given** quyền được cấp riêng cho cuộc họp đã hủy, **When** người cũ mở gói bằng quyền đó, **Then** từ chối và ghi nhật ký; quyền nhiệm vụ độc lập vẫn được xét theo căn cứ riêng. Bằng chứng là lịch sử thu hồi và kết quả kiểm tra quyền, không tuyên bố xóa được bản đã tải.
- **Given** hai khoản thực thu và quyết định hoàn đủ đã xác minh, **When** đối chiếu kết quả tác vụ hoàn, **Then** chỉ đóng phần tài chính khi có chứng từ/định danh hoàn tương ứng 250.000 và 500.000 đồng, đúng bên ban đầu, không lặp; nếu chưa có thì ghi còn mở và chủ xử lý. Hủy lịch không phải chứng từ hoàn tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lịch đã chốt không chứng minh lượt phục vụ đã diễn ra hoặc kết quả đã được phát hành?
2. Một người tùy chọn được gắn trạng thái “đồng ý” có tự được quyền xuất tài liệu không? Vì sao quyền xem cũng chưa đủ?
3. Tất cả người bắt buộc đã đồng ý, nhưng giữ phòng vừa hết hạn. Vì sao không thể bỏ qua việc đặt lại?
4. Khi hai phản hồi thay đổi ý kiến đến gần nhau trong cùng phiên bản, vì sao chỉ so giờ trên thiết bị người dùng có thể làm sai trạng thái hiện hành?
5. Đã lưu chốt lịch nhưng gửi thông báo thất bại. Có nên tạo cuộc họp mới để gửi lại không? Cần kiểm tra gì trước khi thử lại?
6. Khi lịch kết thúc hoặc bị hủy, vì sao không xóa ngay mọi nhật ký và mọi liên kết tài liệu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chốt lịch ghi nhận cam kết tổ chức, còn lượt phục vụ, hiện diện và phát hành kết quả có vòng đời, thẩm quyền và bằng chứng riêng. Không cập nhật các đối tượng nguồn bằng cách suy từ trạng thái lịch.
2. Không. Phản hồi là cam kết dự họp, còn quyền tài liệu phải xét người, vai trò, mục đích, phạm vi, hành động và thời hạn; xuất/chuyển tiếp là hành động riêng nên không mặc định đi kèm quyền xem.
3. Giữ tạm đã hết hiệu lực nên phòng có thể đã được giao cho bên khác. Cần kiểm tra lại và đặt nhất quán, nếu thất bại thì không công bố đã chốt dù đủ phản hồi.
4. Đồng hồ thiết bị có thể lệch, thông điệp có thể đến sai thứ tự. Cần quy tắc thứ tự được máy chủ chấp nhận và kiểm soát phiên bản bản ghi; vẫn lưu thời điểm từ nguồn để truy vết, không ghi đè mất lịch sử.
5. Không tạo cuộc họp mới: lỗi chuyển phát không làm mất giao dịch chốt đã thành công. Dùng mã liên kết để thử lại đúng thông báo, kiểm tra phiên bản còn hiệu lực và lịch chưa hủy trước khi phát, tránh nhắc lịch cũ hoặc tạo bản trùng.
6. Cần giữ bằng chứng đổi/hủy, quyền, bàn giao và đối soát theo chính sách lưu giữ đã được phê duyệt, trong khi dừng quyền truy cập phát sinh từ cuộc họp theo hiệu lực thực tế. Thu hồi quyền sử dụng không đồng nghĩa xóa chứng cứ hoặc bảo đảm xóa được bản đã tải xuống.

</details>

## Checklist nghiệm thu

- [ ] Chỉ tiếp nhận yêu cầu có căn cứ phê duyệt; danh sách người bắt buộc và người được phép thay người có nguồn rõ ràng.
- [ ] Các mã hồ sơ, lịch tiếp nhận, lượt phục vụ, dịch vụ, kết quả và cuộc họp được phân biệt; đổi lịch không sửa nguồn ngoài quyền.
- [ ] Phản hồi từng người gắn với đúng phiên bản; kiểm thử cả phản hồi cũ, lặp và đổi ý gần đồng thời.
- [ ] Điều kiện chốt phân biệt người bắt buộc với tùy chọn; không coi tạm nhận hoặc chuyển phát thành công là đồng ý.
- [ ] Khoảng kiểm tra trùng có múi giờ và đệm đúng nguồn lực; thử cả giao khoảng lẫn tiếp giáp tại một mốc.
- [ ] Giữ tạm có hạn rõ; lúc chốt kiểm tra lại và ngăn hai giao dịch cùng đặt một nguồn lực, không báo thành công một phần.
- [ ] Đổi người/giờ/địa điểm/hình thức tạo phiên bản theo chính sách; cam kết cũ, nguồn lực và thông báo chờ xử lý được cập nhật nhất quán.
- [ ] Quyền gói được xét tại lần mở/xuất theo người, hành động và thời hạn; thu hồi quyền cuộc họp không xóa quyền nhiệm vụ độc lập.
- [ ] Tài liệu nguồn điều chỉnh có liên kết cũ/mới, gói mới và bằng chứng bàn giao; phản hồi dự họp không thay cho xác nhận nhận bản mới.
- [ ] Nhật ký phân biệt thay đổi nghiệp vụ, dòng phiên bản và truy cập; ghi cả từ chối, không chép nội dung hồ sơ vào lỗi hoặc thông báo.
- [ ] Hủy lịch dừng nhắc đúng phiên bản; dịch vụ đã thu có quyết định và đối chiếu hoàn riêng theo đúng bên thực trả, không lấy hủy lịch làm chứng từ.
- [ ] Hiện diện, kết thúc và đầu việc còn mở có người ghi/nhận trách nhiệm riêng; mọi kịch bản nghiệm thu dùng dữ liệu giả lập, không gửi lời mời thật.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của HL7, được dùng để tham chiếu khái niệm, không phải quy định pháp luật hay quy trình bắt buộc cho mọi cơ sở. Các hạn giữ chỗ, điều kiện xác nhận lại và tên trạng thái tiếng Việt trong bài là thiết kế giả lập cần được chủ quy trình phê duyệt trước khi triển khai.

- [FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html): tham khảo ranh giới giữa đặt lịch và lượt phục vụ.
- [FHIR R4 AppointmentResponse](https://hl7.org/fhir/R4/appointmentresponse.html): tham khảo phản hồi của từng người/vai trò đối với lịch.
- [FHIR R4 Consent](https://hl7.org/fhir/R4/consent.html): tham khảo biểu diễn lựa chọn cho phép/từ chối trong bối cảnh chính sách chia sẻ.
- [FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo sự kiện phục vụ kiểm tra truy cập và an ninh.

Khi đặc tả một tích hợp thực tế, phải chọn rõ phiên bản chuẩn, hồ sơ triển khai và cơ chế ràng buộc phản hồi với phiên bản lịch. Bốn trang tham khảo không tự bảo đảm phần mềm đã thực thi đúng phân quyền, chống đặt trùng hoặc quy trình điều phối của cơ sở.
