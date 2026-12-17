# Xác nhận lịch hẹn sau khi người bệnh và cơ sở cùng chấp thuận

> **Trọng tâm bài học:** Xác nhận lịch hẹn từ hai chấp thuận có bằng chứng, đúng người có quyền và cùng một phiên bản nội dung. **Nguyên tắc cốt lõi:** Chỉ chốt khi quyền, thời hạn và năng lực còn hợp lệ trong cùng thao tác nguyên tử; gửi lại yêu cầu không được sinh thêm lịch hoặc chiếm suất lần nữa.

## Mục tiêu học tập

- Liệt kê các dữ kiện cần được hai bên nhìn thấy và chấp thuận trước khi xác nhận.
- Phân biệt danh tính người tham gia lịch với danh tính người thực hiện thao tác đặt thay.
- Viết điều kiện kiểm tra phiên bản, hiệu lực chấp thuận và giữ chỗ trước khi xác nhận.
- Giải thích kết quả của yêu cầu trùng, phản hồi đến muộn và thay đổi nội dung đã chấp thuận.
- Truy vết từ một lịch đã xác nhận về đúng đề xuất và hai bằng chứng chấp thuận, không suy diễn thành đồng ý điều trị hay bảo lãnh viện phí.

## 1. Phạm vi và kết quả nghiệp vụ

Lịch hẹn được xác nhận khi người bệnh hoặc người đặt thay hợp lệ và phía cơ sở đã chấp thuận **cùng một phiên bản đề xuất**, đồng thời hệ thống còn giữ được năng lực phục vụ tương ứng. Một tin nhắn đã gửi, một ô giờ đang trống hoặc một nhân viên nói “đã nhận yêu cầu” chưa đủ để kết luận lịch đã được xác nhận.

Bài này thuộc phân tích nghiệp vụ vận hành cơ sở y tế. Kiến thức BA nền tảng được giả định đã có; trọng tâm là điều kiện chuyển trạng thái, bằng chứng chấp thuận, quyền thao tác và xử lý cạnh tranh khi đặt lịch. Toàn bộ mã, đơn vị, thời gian và số tiền bên dưới là **dữ liệu giả lập**. Bài không hướng dẫn chẩn đoán, điều trị hoặc xác định giá trị pháp lý của giấy ủy quyền.

> **Ranh giới bắt buộc:** “Tôi đồng ý tham gia lịch hẹn này” chỉ là chấp thuận về lịch. Không tự tạo đồng ý điều trị, cho phép truy cập toàn bộ hồ sơ, chỉ định dịch vụ, kết quả hay cam kết thanh toán của bên thứ ba.

## 2. Xác nhận điều gì, cho ai?

### 2.1. Các đối tượng không được nhập làm một

| Đối tượng | Vai trò trong quy trình này | Không được suy diễn thành |
|---|---|---|
| Hồ sơ người bệnh | Xác định người sẽ tham gia lịch bằng mã nội bộ đã đối chiếu | Tài khoản người đang bấm nút, hoặc hồ sơ chắc chắn không trùng |
| Yêu cầu đặt lịch | Ghi mong muốn ban đầu, người yêu cầu và kênh tiếp nhận | Một chỗ đã giữ hoặc lịch đã xác nhận |
| Phiên bản đề xuất | Bản nội dung cụ thể hai bên được mời chấp thuận | Nội dung có thể sửa ngầm sau khi một bên đã đồng ý |
| Giữ chỗ | Cam kết tạm thời về năng lực, có chủ sở hữu và hạn dùng | Chấp thuận của người bệnh hoặc cơ sở |
| Phản hồi tham gia | Đồng ý, từ chối, tạm đồng ý hoặc chưa phản hồi cho một phiên bản | Trạng thái cuối của toàn lịch |
| Lịch hẹn đã xác nhận | Kết quả ghi nhận thành công khi đủ điều kiện | Lượt khám đã bắt đầu hoặc dịch vụ đã thực hiện |
| Lượt khám | Đối tượng tiếp nhận, diễn tiến vận hành của lần đến thực tế theo quy trình riêng | Bản sao tự động của mọi yêu cầu đặt lịch |
| Chỉ định và kết quả | Đối tượng nghiệp vụ phát sinh theo thẩm quyền, quy trình tương ứng | Nội dung được tự sinh chỉ vì xác nhận lịch |

Một yêu cầu có thể trải qua nhiều đề xuất, nhưng tại một thời điểm chỉ có một phiên bản đang có hiệu lực để lấy chấp thuận. Lịch được xác nhận phải tham chiếu được phiên bản đó và nội dung đã chốt; không chỉ lưu một cờ `confirmed = true`.

### 2.2. Ai đại diện cho mỗi bên?

**Phía người bệnh** có thể là chính người bệnh hoặc người được phép thao tác đặt lịch thay. Hệ thống cần lưu riêng:

- `patientRef`: người thực sự tham gia lịch.
- `actorRef`: tài khoản hoặc danh tính thực hiện phản hồi.
- `actingFor`: đang phản hồi cho người bệnh nào.
- `authorityRef`: căn cứ được phép đặt/xác nhận thay, phạm vi và thời hạn.
- `verificationMethod`: cách kiểm tra người thực hiện theo chính sách cơ sở.

Quan hệ “người nhà” hay việc sở hữu số điện thoại nhận tin không tự chứng minh quyền xác nhận thay. Trong bài, căn cứ đặt thay là quyền nghiệp vụ giả lập được cơ sở kiểm tra; các trường hợp người chưa thành niên, người giám hộ hoặc đại diện đặc biệt cần quy trình xác minh do cơ sở ban hành phù hợp yêu cầu áp dụng. Không suy từ quyền đặt lịch sang quyền quyết định điều trị hoặc xem kết quả.

**Phía cơ sở** là nhân viên có quyền xác nhận đối với đúng cơ sở, dịch vụ và nguồn lực, hoặc dịch vụ tự động được cơ sở cho phép bằng quy tắc rõ ràng. Nếu dùng tự động chấp thuận, phải lưu tài khoản hệ thống, phiên bản chính sách, phạm vi được phép và căn cứ kiểm tra năng lực. Không ghi giả danh một nhân viên đã không thao tác.

Trong tình huống học tập, người bệnh và đại diện được ủy nhiệm của cơ sở là hai bên bắt buộc. Nếu cơ sở yêu cầu thêm bên bắt buộc, chẳng hạn một đơn vị cung cấp nguồn lực độc lập, quy tắc phải xét đủ tập bên bắt buộc đó. Người nhận bản sao thông báo không mặc nhiên là bên phải chấp thuận.

## 3. Đề xuất phải có phiên bản và nội dung có thể đối chiếu

### 3.1. Gói nội dung được chấp thuận

Trước khi bấm đồng ý hoặc ghi nhận chấp thuận qua tổng đài, mỗi bên cần được trình bày cùng một gói thông tin đủ để quyết định tham gia:

| Nhóm dữ kiện | Nội dung cần làm rõ |
|---|---|
| Chủ thể | Mã người bệnh đã kiểm tra, tên hiển thị tối thiểu để đối chiếu; nếu đặt thay, hiển thị người thao tác và người tham gia khác nhau |
| Đơn vị phục vụ | Cơ sở, địa điểm hoặc phương thức từ xa, điểm tiếp nhận; không dùng tên cơ sở chung nếu có nhiều chi nhánh |
| Phạm vi lịch | Loại cuộc hẹn/dịch vụ từ danh mục, thời lượng, nguồn lực được cam kết |
| Thời gian | Ngày, giờ bắt đầu/kết thúc, múi giờ; giờ cần có mặt nếu khác giờ bắt đầu |
| Điều kiện vận hành | Hạn phản hồi, điều kiện đổi/hủy, các bước hành chính cần hoàn tất, giới hạn của cam kết |
| Chi phí nếu hiển thị | Bản dự tính hoặc báo giá tham chiếu, phần dự kiến từng bên chịu, khoản phải thanh toán trước nếu có; phân biệt với bảo lãnh đã có hiệu lực |
| Định danh đề xuất | Mã đề xuất, số phiên bản và bản điều kiện áp dụng để truy vết |

Chỉ đưa vào gói chấp thuận những hướng dẫn hành chính trong phạm vi bài; không bổ sung hướng dẫn chuẩn bị mang tính chuyên môn y khoa. Nếu có điều kiện chuyên môn từ quy trình khác, giao diện chỉ tham chiếu bản đã được người có thẩm quyền ban hành, không để hệ thống lịch tự suy ra.

### 3.2. Phiên bản bất biến

Đề xuất `DX-001/v1` không được thay giờ, địa điểm hoặc người tham gia ngay trên bản mà hai bên đang xem. Thay đổi nội dung quan trọng tạo `DX-001/v2`, đánh dấu `v1` đã bị thay thế và yêu cầu chấp thuận lại theo chính sách.

Một cấu trúc nghiệp vụ minh họa:

```text
proposalId: DX-001
version: 1
patientRef: NB-017
facilityRef: CS-MAY
serviceRef: DV-TIEPNHAN-01
start: 2030-09-12T08:30:00+07:00
end: 2030-09-12T08:50:00+07:00
locationRef: DIEM-A
requiredSides: [PATIENT_SIDE, FACILITY_SIDE]
termsVersion: DK-03
estimateRef: DT-001/v1
responseDeadline: 2030-09-09T09:10:00+07:00
holdRef: GC-001
holdExpiresAt: 2030-09-09T09:10:00+07:00
contentFingerprint: dau-van-tay-cua-noi-dung-v1
```

Đây là mô hình nội bộ minh họa, không phải JSON chuẩn FHIR. Dấu vân tay nội dung giúp phát hiện sai khác khi triển khai đúng, nhưng không thay thế việc xác thực danh tính, kiểm tra quyền hay lưu nội dung thực sự đã được hiển thị.

Cần tách ít nhất ba loại số phiên bản:

1. **Phiên bản đề xuất:** nội dung nghiệp vụ mà các bên chấp thuận.
2. **Phiên bản trạng thái bản ghi:** tăng khi thêm phản hồi hoặc đổi trạng thái, dùng phát hiện cập nhật đồng thời.
3. **Phiên bản điều kiện/báo giá:** tài liệu được dẫn chiếu trong đề xuất.

Không buộc người bệnh chấp thuận lại chỉ vì một bản ghi tăng phiên bản kỹ thuật do hệ thống lưu thông báo gửi thành công. Ngược lại, đổi địa điểm nhưng giữ nguyên số phiên bản đề xuất làm mất ý nghĩa của bằng chứng chấp thuận.

## 4. Bằng chứng chấp thuận: lưu đủ nhưng không thu thập tràn lan

### 4.1. Một bản ghi phản hồi cần trả lời được những câu hỏi nào?

| Câu hỏi | Dữ liệu gợi ý |
|---|---|
| Đồng ý với nội dung nào? | `proposalId`, `proposalVersion`, dấu vân tay và tham chiếu bản nội dung đã trình bày |
| Đại diện cho bên nào? | `side`, người bệnh liên quan, tư cách đại diện |
| Ai thao tác và có quyền gì? | `actorRef`, căn cứ quyền đặt thay hoặc quyền đại diện cơ sở |
| Kết quả là gì? | `accepted`, `declined`, `tentative`, `needs-action` theo mô hình đã chọn |
| Lúc nào? | Thời điểm xảy ra do kênh báo về và thời điểm máy chủ tiếp nhận; không đánh đồng hai mốc |
| Qua kênh nào? | Cổng người bệnh, ứng dụng, quầy, tổng đài; mã giao dịch kênh |
| Ai ghi nhận nếu thao tác qua trung gian? | Nhân viên ghi nhận, cách xác minh, bằng chứng được phép lưu theo chính sách |
| Có bị rút lại hay thay thế? | Sự kiện tiếp theo liên kết bản cũ, thời điểm và lý do; giữ được lịch sử |

Một trạng thái `accepted` phải là phản hồi khẳng định rõ. “Đã đọc”, “đã giao SMS”, không trả lời sau năm phút hoặc cuộc gọi đổ chuông không phải chấp thuận. `tentative` chưa thỏa điều kiện xác nhận trong quy tắc của bài.

Nếu xác nhận bằng đường dẫn hoặc mã dùng một lần, mã phải gắn với đúng người/đại diện, đề xuất, phiên bản và hạn dùng. Không cho đường dẫn của `v1` chấp thuận `v2`. Kiểm soát mã dùng lại và ghi nhận kết quả xử lý, nhưng không ghi mã bí mật nguyên văn vào nhật ký thông thường.

### 4.2. Chấp thuận qua nhân viên

Với một cuộc gọi giả lập, nhân viên có thể ghi:

> “Người thao tác `DD-017` xác nhận đặt thay cho `NB-017` theo quyền `UQ-LICH-017`. Đã đọc lại đề xuất `DX-001/v1`: cơ sở CS-MAY, điểm A, ngày 12/09/2030, 08:30–08:50, UTC+07:00, điều kiện DK-03. Người thao tác trả lời đồng ý tham gia lịch. Nhân viên ghi nhận NV-04, mã phiên tiếp nhận TN-204.”

Lời ghi này chỉ có giá trị trong quy trình xác minh đã định; không được dùng để bỏ qua kiểm tra quyền. Không mặc định phải ghi âm mọi cuộc gọi. Việc ghi âm, thời gian lưu và ai được nghe phải theo chính sách được phê duyệt và yêu cầu áp dụng; bài không đặt ra thời hạn pháp lý chung.

### 4.3. Quyền đặt thay hết hạn hoặc bị rút

- Trước khi ghi phản hồi và trước khi xác nhận cuối, kiểm tra quyền đặt thay còn phù hợp với hành động và người bệnh.
- Nếu quyền bị rút trước khi lịch được chốt, dừng xác nhận theo phản hồi đó, lưu lý do và chuyển về chờ người có quyền hợp lệ.
- Nếu quyền bị rút sau khi lịch đã được xác nhận hợp lệ, không âm thầm xóa lịch sử hoặc hủy lịch. Chặn hành động mới của người đặt thay và xử lý duy trì/đổi/hủy lịch theo quy trình riêng.
- Nếu phát hiện xác nhận sai người bệnh, chặn sử dụng tiếp, chuyển nhân viên có quyền xử lý sai danh tính; không tự chuyển bằng chứng sang hồ sơ khác hay tự gộp hai hồ sơ.

## 5. Trạng thái riêng cho đề xuất, giữ chỗ, phản hồi và lịch

Không dùng một trường `status` chung cho tất cả đối tượng. Một cách tách phục vụ phân tích:

| Đối tượng | Trạng thái minh họa | Ý nghĩa |
|---|---|---|
| Đề xuất | Đang chờ, bị thay thế, bị từ chối, hết hạn, đã dùng để xác nhận | Vòng đời của bản nội dung lấy ý kiến |
| Phản hồi từng bên | Chưa phản hồi, tạm đồng ý, đồng ý, từ chối; có sự kiện rút lại | Ý kiến đối với đúng phiên bản |
| Giữ chỗ | Đang giữ, đã tiêu thụ để xác nhận, hết hạn, đã giải phóng | Năng lực dành tạm cho chủ giữ chỗ |
| Lịch | Chờ xác nhận, đã xác nhận, đã hủy; trạng thái đến/tiếp nhận quản lý theo quy trình tiếp theo | Kết quả ở cấp cuộc hẹn |
| Giao thông báo | Chờ gửi, đã gửi, thất bại, đã giao nếu kênh hỗ trợ | Tình trạng chuyển tin, không thay thế trạng thái lịch |

```mermaid
flowchart TD
    A["Đề xuất có phiên bản và giữ chỗ còn hiệu lực"] --> B["Thu phản hồi của các bên bắt buộc"]
    B --> C{"Đủ đồng ý cho cùng phiên bản?"}
    C -- Chưa --> D["Tiếp tục chờ trong thời hạn"]
    D --> B
    C -- Có --> E{"Kiểm tra quyền, phiên bản, hạn và năng lực trong giao dịch"}
    E -- Hợp lệ --> F["Tiêu thụ giữ chỗ và xác nhận lịch cùng một lần ghi nhận"]
    F --> G["Phát thông báo từ sự kiện đã lưu cùng kết quả"]
    E -- Không hợp lệ --> H["Không xác nhận; trả lý do hiện tại"]
    B --> I["Từ chối, rút lại hoặc hết hạn"]
    I --> J["Kết thúc đề xuất và giải phóng giữ chỗ phù hợp"]
    B --> K["Đổi nội dung quan trọng"]
    K --> L["Phiên bản mới và chấp thuận lại"]
```

Thứ tự chấp thuận không phải điều kiện quyết định: cơ sở có thể đồng ý trước hoặc sau người bệnh. Điều cần giữ là cùng phiên bản, đúng quyền, chưa bị rút và năng lực còn hợp lệ khi chốt. Nếu chính sách yêu cầu thanh toán trước, bổ sung điều kiện thanh toán đã được đối soát; không thay hai chấp thuận bằng một biên lai thu tiền.

## 6. Quy tắc chuyển sang “đã xác nhận”

### 6.1. Bộ điều kiện nghiệp vụ

Với phiên bản đề xuất hiện hành `v` và thời điểm máy chủ có thẩm quyền quyết định `t`, chỉ xác nhận khi đồng thời thỏa:

```text
v là phiên bản hiện hành, chưa bị thay thế/từ chối/hết hạn
VÀ patient-side đã đồng ý rõ với v, đúng danh tính và quyền
VÀ facility-side đã đồng ý rõ với v, đúng phạm vi thẩm quyền
VÀ mọi bên bắt buộc bổ sung (nếu có) đã đồng ý với v
VÀ không có phản hồi bắt buộc bị rút lại có hiệu lực
VÀ t < responseDeadline(v)
VÀ giữ chỗ thuộc yêu cầu này, gắn với v và còn hiệu lực tại t
VÀ t < holdExpiresAt(v)
VÀ năng lực phục vụ vẫn đáp ứng, không bị vượt hạn mức
VÀ chưa có lịch xác nhận tương ứng với cùng giao dịch này
VÀ các điều kiện hành chính bắt buộc khác đã đủ, nếu đã công bố
```

Bài dùng quy ước **bằng hạn là đã hết hạn**. Hạn hiệu lực thực tế bị chặn bởi mốc đến trước giữa hạn phản hồi và hạn giữ chỗ; giao diện phải thể hiện rõ, không hứa một hạn dài hơn khả năng giữ chỗ. Quy ước này là chính sách thiết kế của tình huống, không phải thời hạn bắt buộc từ chuẩn HL7 hay pháp luật.

“Chưa có lịch tương ứng” cần xử lý khác “yêu cầu gửi lại”: nếu cùng khóa chống xử lý lặp và cùng nội dung đã thành công, trả về đúng kết quả trước đó. Không tạo thêm lịch và cũng không báo thất bại giả chỉ vì đã tồn tại kết quả.

### 6.2. Giữ chỗ không được tạo bằng thao tác kiểm tra rồi ghi rời rạc

Giả sử một suất có năng lực 1. Hai tiến trình cùng đọc “còn trống” rồi đều ghi giữ chỗ sẽ gây đặt trùng ngay từ đầu. Việc cấp giữ chỗ cũng cần cập nhật có điều kiện trong cơ chế nhất quán của hệ thống. Với năng lực lớn hơn 1, kiểm tra tổng chỗ đang giữ hợp lệ cộng lịch đã xác nhận không vượt hạn mức cho toàn bộ nguồn lực bắt buộc.

Khi đã có giữ chỗ, xác nhận phải chuyển đúng giữ chỗ đó sang tiêu thụ, không trừ năng lực thêm lần nữa. Khóa giữ chỗ cũ không được dùng lại sau khi hết hạn rồi cấp cho yêu cầu khác.

### 6.3. Ranh giới nguyên tử khi xác nhận

Trong mô hình một hệ thống đặt lịch có thẩm quyền, các việc sau cần cùng thành công hoặc cùng không thành công:

1. Đọc và kiểm tra phiên bản hiện hành, trạng thái và phản hồi hiệu lực.
2. Kiểm tra quyền và điều kiện giữ chỗ ở thời điểm chốt; bảo vệ trước thay đổi đồng thời.
3. Tiêu thụ đúng giữ chỗ, ghi lịch đã xác nhận và mã xác nhận duy nhất.
4. Ghi quan hệ với bằng chứng chấp thuận, kết quả xử lý lặp và sự kiện cần phát đi.

Nếu lưu lịch thành công nhưng mất dấu giữ chỗ, hệ thống có thể cấp lại suất đã bán. Nếu tiêu thụ giữ chỗ nhưng không có lịch, người bệnh mất suất mà không có kết quả tra cứu. Đó là lý do nguyên tử phải được mô tả như một bất biến nghiệp vụ, không chỉ là mong muốn “xử lý nhanh”.

Không giữ giao dịch mở để chờ SMS/email. Lưu một sự kiện cần gửi cùng kết quả xác nhận, sau đó bộ phận gửi tin xử lý và thử lại có kiểm soát. Nếu cổng thông báo lỗi sau khi lịch đã chốt, lịch vẫn đã xác nhận; giao diện và nhân viên tra cứu được mã xác nhận. Không tự hủy rồi đặt lại chỉ để gửi lại tin.

Nếu cơ sở và đơn vị quản lý nguồn lực ở hai hệ thống độc lập, BA phải chỉ rõ nơi nào quyết định quyền sở hữu suất. Trong thời gian chưa có kết quả có thẩm quyền, dùng trạng thái chờ hoàn tất và không phát thông báo “đã xác nhận”. Có thể cần cơ chế giữ chỗ từ xa, đối soát và bù trừ; không giả định hai lời gọi API riêng rẽ tạo thành một giao dịch nguyên tử xuyên hệ thống.

### 6.4. Xung đột với hết hạn, rút lại hoặc đóng suất

- Nếu xác nhận thắng cuộc ghi có điều kiện trong lúc giữ chỗ còn hiệu lực, tác vụ hết hạn đến sau phải thấy giữ chỗ đã tiêu thụ và không giải phóng suất.
- Nếu hết hạn/đóng suất/rút chấp thuận thắng trước, xác nhận không được ghi đè; trả mã lý do và hướng xử lý phù hợp.
- Nếu xác nhận đã thành công rồi người bệnh muốn rút, đó là yêu cầu hủy/đổi lịch đã xác nhận, không sửa lại lịch sử thành “chưa từng đồng ý”.
- Một cập nhật trạng thái chậm không được kéo dài giữ chỗ. Ngay cả khi tác vụ quét hết hạn chưa chạy, giao dịch vẫn phải so thời gian có thẩm quyền với hạn thực tế.

## 7. Đổi nội dung, hết hạn và phản hồi đến muộn

### 7.1. Phân loại thay đổi

| Thay đổi | Xử lý trong chính sách giả lập của bài |
|---|---|
| Đổi ngày/giờ, thời lượng, địa điểm, phương thức tham gia, dịch vụ hoặc nguồn lực được cam kết | Tạo phiên bản mới; lấy lại chấp thuận của các bên bắt buộc |
| Đổi người bệnh | Dừng và kiểm tra lại danh tính; không tái sử dụng chấp thuận cũ cho người mới |
| Đổi bản dự tính chi phí hoặc điều kiện tài chính đã trình bày | Tạo phiên bản mới nếu làm thay đổi nội dung đã chấp thuận; nêu lại phần dự kiến từng bên chịu |
| Thêm nhân viên xử lý nội bộ, không đổi nội dung tham gia hay cam kết | Lưu thay đổi vận hành; không tự đặt lại phản hồi |
| Sửa lỗi trình bày không đổi nghĩa | Lưu lịch sử sửa và căn cứ phân loại; không dùng nhãn “lỗi trình bày” để che đổi giờ/địa điểm |
| Gia hạn đề xuất | Không kéo dài ngầm quyền giữ chỗ hoặc tái kích hoạt mã đã hết hạn; phải có quy tắc gia hạn, năng lực được xác nhận lại và thông báo rõ |

Bài chọn chính sách bảo thủ: phiên bản đề xuất mới do thay đổi quan trọng sẽ có tập phản hồi bắt buộc mới, không tự sao chép chữ “đồng ý” từ bản trước. Căn cứ đại diện có thể được tham chiếu lại nếu vẫn hợp lệ, nhưng phải kiểm tra lại quyền cho hành động mới.

### 7.2. Đổi suất không làm mất lịch cũ một cách bất ngờ

Nếu chỉ mới có đề xuất chờ, việc đổi suất cần giữ suất mới thành công rồi mới kết thúc giữ chỗ cũ theo một thao tác chuyển đổi được kiểm soát. Không cho một yêu cầu chiếm vô hạn nhiều giữ chỗ. Nếu không giữ được suất mới, trả kết quả chưa đổi và giữ nguyên trạng thái cũ nếu còn hiệu lực.

Nếu lịch cũ **đã xác nhận**, việc đề nghị đổi không được tự hủy lịch cũ. Tạo đề xuất đổi liên kết lịch đang có; công bố rõ lịch cũ còn hiệu lực trong thời gian chờ theo chính sách đã chọn. Chỉ chuyển hiệu lực sang lịch/phiên bản mới và giải phóng suất cũ khi đổi thành công có kiểm soát. Nếu đổi thất bại, lịch cũ vẫn tồn tại theo chính sách này. Không cộng cả lịch cũ và lịch thay thế vào chỉ tiêu lịch đang hiệu lực sau khi đổi hoàn tất.

### 7.3. Chấp thuận đến sau hạn

Kênh bên ngoài có thể báo “người bệnh đã bấm lúc 09:32:59” nhưng máy chủ chỉ nhận và xử lý lúc 09:33:01, sau hạn 09:33:00. Bài chọn quy tắc quyết định theo thời điểm giao dịch có thẩm quyền, không phục hồi giữ chỗ theo đồng hồ thiết bị hoặc mốc kênh tự khai. Lưu phản hồi muộn để truy vết, nhưng không dùng nó để xác nhận một suất có thể đã cấp cho người khác.

Nếu cơ sở muốn công nhận phản hồi đã tiếp nhận hợp lệ trước hạn nhưng truyền chậm giữa các hệ thống, đó phải là một thiết kế riêng: cần nguồn thời gian đáng tin, nơi tiếp nhận có thẩm quyền và cơ chế bảo vệ năng lực trong lúc truyền. Không chèn một ngoại lệ thủ công vào bài toán giữ chỗ mà không xác định ai chịu trách nhiệm suất.

## 8. Sản phẩm mẫu: xác nhận đúng một lần

### 8.1. Dữ kiện

Cơ sở giả lập **Mây**, mã `CS-MAY`, có một suất `SUAT-A` tại điểm tiếp nhận `DIEM-A`, ngày 12/09/2030, từ 08:30 đến 08:50, múi giờ UTC+07:00. Năng lực của suất là 1; chưa có lịch xác nhận hoặc giữ chỗ khác. Dịch vụ danh mục `DV-TIEPNHAN-01` chỉ dùng để mô tả phạm vi cuộc hẹn hành chính trong bài.

- Người tham gia: `NB-017`.
- Người đặt thay: `DD-017`, khác tài khoản người bệnh.
- Quyền đặt thay: `UQ-LICH-017`, đã kiểm tra, cho phép đặt và xác nhận lịch cho `NB-017`, còn hiệu lực đến 18:00 ngày 09/09/2030; không bao gồm xem kết quả hay quyết định điều trị.
- Nhân viên cơ sở: `NV-04`, có quyền xác nhận tại điểm A.
- Đề xuất: `DX-001/v1`, điều kiện `DK-03`.
- Giữ chỗ `GC-001`: bắt đầu 09:00:00, hết hạn 09:10:00 ngày 09/09/2030. Hạn phản hồi cùng mốc này.
- Dự tính giả lập `DT-001/v1`: 300.000 đồng, trong đó người bệnh dự kiến 180.000 đồng, bên chi trả thứ ba dự kiến 120.000 đồng. Phép đối chiếu là `180.000 + 120.000 = 300.000`. Chưa thu tiền, chưa có bảo lãnh và không có điều kiện phải nộp trước để xác nhận trong ca này.

### 8.2. Diễn tiến và điểm quyết định

| Mốc ngày 09/09/2030, UTC+07:00 | Sự kiện | Kết quả nghiệp vụ |
|---|---|---|
| 09:00:00 | Giữ suất cho `DX-001/v1`, trình bày gói nội dung | Đang chờ; năng lực tạm giữ 1, lịch xác nhận 0 |
| 09:01:00 | `NV-04` đồng ý đúng `v1` | Có bằng chứng phía cơ sở; chưa xác nhận vì thiếu phía người bệnh |
| 09:04:00 | `DD-017` đồng ý `v1` cho `NB-017`, quyền đặt thay còn hợp lệ | Có phản hồi phía người bệnh; yêu cầu hoàn tất vẫn phải qua kiểm tra nguyên tử |
| 09:04:02 | Giao dịch kiểm tra đủ điều kiện và chốt thành công | `GC-001` đã tiêu thụ, lịch `LH-001` đã xác nhận, mã `XN-001` |
| 09:04:03 | Trình duyệt gửi lại cùng khóa giao dịch và cùng nội dung do chậm mạng | Trả `LH-001/XN-001`; không tạo thêm lịch hay trừ thêm suất |
| 09:04:04 | Yêu cầu khác cho `NB-018` xin cùng suất, năng lực 1 | Không được giữ/xác nhận; trả hết năng lực, có thể đề nghị suất khác |
| 09:04:05 | Gửi thông báo lần đầu thất bại | Lịch vẫn đã xác nhận; hàng đợi gửi lại không tạo lịch mới |
| 09:10:00 | Tác vụ hết hạn gặp `GC-001` | Không giải phóng vì giữ chỗ đã tiêu thụ, suất vẫn thuộc lịch `LH-001` |

Ở cuối ca: giữ chỗ đang hoạt động là **0**, lịch xác nhận đang hiệu lực là **1**, năng lực đã chiếm là **1**. Không tính giữ chỗ đã tiêu thụ như một lần chiếm năng lực thứ hai. Không có khoản phải thu hoặc doanh thu nào tự động được ghi chỉ từ hành động xác nhận trong ca này.

Thông tin người bệnh nên nhìn thấy:

> “Lịch LH-001 đã được xác nhận: cơ sở Mây, điểm A, 12/09/2030, 08:30–08:50 (UTC+07:00). Người tham gia NB-017, người xác nhận thay DD-017. Mã xác nhận XN-001. Dự tính DT-001/v1 chưa phải bảo lãnh chi trả. Đây là xác nhận lịch hẹn; các thủ tục đồng ý khác được xử lý riêng.”

Đây là mẫu hiển thị nghiệp vụ, không phải tin nhắn thực tế đã gửi. Khi chuyển qua SMS, chỉ đưa dữ liệu tối thiểu phù hợp kênh và quyền người nhận; không gửi hồ sơ, chỉ định hoặc kết quả kèm thông báo lịch.

### 8.3. Các bất biến để nghiệm thu ca

1. `LH-001` liên kết `DX-001/v1`, `GC-001`, hai bằng chứng chấp thuận và kết quả giao dịch chốt.
2. Bằng chứng phía người bệnh thể hiện `actor = DD-017`, `patient = NB-017`, không giả thành chính `NB-017` đã bấm nút.
3. Chỉ có một kết quả xác nhận cho khóa xử lý lặp; cùng khóa nhưng nội dung khác phải bị từ chối do xung đột.
4. Hai bên đã đồng ý trước hạn, quyền và năng lực được kiểm tra lại khi chốt.
5. Lỗi giao thông báo không đổi `LH-001` thành chờ hoặc hủy.
6. Không phát sinh lượt khám đang phục vụ, chỉ định, kết quả, đồng ý điều trị hay khoản bảo lãnh chi trả từ sự kiện này.

### 8.4. Bộ đầu ra và tiêu chí chấp nhận bàn giao

Để đội vận hành và kiểm thử đối chiếu cùng một kết quả, đặt tên cho hai bằng chứng trong ca là `CC-CS-001` và `CC-NB-001`, khóa chống lặp là `K-XN-001`. Đây là định danh giả lập bổ sung cho đúng các sự kiện ở mục 8.2, không phải các chấp thuận hay giao dịch phát sinh thêm.

| Bản ghi đầu ra | Nội dung phải đối chiếu được sau khi chốt |
|---|---|
| `CC-CS-001` | Phía cơ sở; `NV-04`; quyền xác nhận tại điểm A đã kiểm tra; `DX-001/v1`, `DK-03`; đồng ý lúc 09:01:00 |
| `CC-NB-001` | Phía người bệnh; người tham gia `NB-017`, người thao tác `DD-017`; quyền `UQ-LICH-017`; `DX-001/v1`, `DK-03`; đồng ý lúc 09:04:00 |
| `LH-001/XN-001` | Đã xác nhận lúc 09:04:02; `CS-MAY`, `DIEM-A`, `DV-TIEPNHAN-01`; 12/09/2030, 08:30–08:50, UTC+07:00; liên kết hai bằng chứng trên |
| `GC-001` | Đã tiêu thụ bởi `LH-001`; không còn là giữ chỗ hoạt động, không được giải phóng lại vào 09:10 |
| Kết quả `K-XN-001` | Gắn cùng nội dung lệnh chốt và `DX-001/v1`; trả lại `LH-001/XN-001` khi gửi lặp hợp lệ; nội dung khác cùng khóa là xung đột |
| Sự kiện gửi tin của `LH-001` | Lưu cùng kết quả chốt; lần gửi 09:04:05 thất bại được thử lại riêng; không sinh lịch hay sự kiện xác nhận nghiệp vụ thứ hai |
| Tham chiếu tài chính | `DT-001/v1`: dự kiến người bệnh 180.000, bên thứ ba 120.000, tổng 300.000 đồng; không có giao dịch thu, khoản bảo lãnh hay doanh thu tự sinh |

Mỗi bằng chứng còn phải truy xuất được bản nội dung thực tế đã trình bày, cách xác minh và thời điểm tiếp nhận theo mục 4; bảng trên chỉ là dạng tóm tắt bàn giao, không thay bộ dữ liệu bằng chứng đầy đủ. Người xem bảng phải có quyền xem các trường tương ứng.

| Mã | Given — tiền điều kiện | When — sự kiện | Then — kết quả có thể kiểm chứng |
|---|---|---|---|
| AC-01 | `v1` hiện hành, hai bằng chứng còn hiệu lực, giữ chỗ còn hạn và năng lực đáp ứng | Chốt lúc 09:04:02 với `K-XN-001` | Cùng thành công: lịch, tiêu thụ giữ chỗ, liên kết bằng chứng, kết quả chống lặp và sự kiện gửi tin |
| AC-02 | Mới có chấp thuận cơ sở lúc 09:01 | Yêu cầu xác nhận trước khi phía người bệnh đồng ý | Chưa xác nhận; không cấp mã `XN-001`, vẫn chờ trong hạn |
| AC-03 | `K-XN-001` đã thành công; người gọi còn được phép tra cứu kết quả | Gửi lại cùng nội dung, kể cả sau 09:10 | Trả kết quả đã lưu `LH-001/XN-001`; không chạy lại việc cấp suất hay áp điều kiện hết hạn để phủ nhận thành công cũ |
| AC-04 | Đã có nội dung gắn với `K-XN-001` | Gửi lại khóa này nhưng đổi người tham gia hoặc phiên bản | Báo xung đột khóa/nội dung; không cập nhật lịch và không tiết lộ dữ liệu cho chủ thể không có quyền |
| AC-05 | Lịch đã lưu thành công | Kênh thông báo thất bại rồi thử lại | `LH-001` vẫn đã xác nhận; chỉ trạng thái giao tin thay đổi |
| AC-06 | Giao dịch chốt chưa thành công, không có kết quả xác nhận trước đó | Không thể ghi đủ các thành phần nguyên tử | Không để lại lịch đã xác nhận hoặc giữ chỗ bị tiêu thụ đơn độc; kiểm tra lại trạng thái có thẩm quyền trước khi xử lý tiếp |

### 8.5. Vì sao chọn thiết kế này?

1. **Gắn hai phản hồi với bản nội dung bất biến:** xác minh được hai bên đã đồng ý cùng thời gian, điểm tiếp nhận và điều kiện, thay vì suy từ hai cờ đồng ý trên bản đang bị sửa. Khi đổi nội dung quan trọng, bản cũ giữ làm lịch sử và bản mới lấy lại đủ phản hồi.
2. **Kiểm tra quyền ở cả lúc phản hồi và lúc chốt:** bằng chứng thao tác của `DD-017` không bị giả thành thao tác của người bệnh; quyền đã hết hoặc bị rút trong lúc chờ không tiếp tục cho phép chốt. Quyền xem kết quả xử lý cũng phải được kiểm tra khi tra cứu, kể cả lệnh lặp.
3. **Chuyển giữ chỗ sang lịch trong một ranh giới nguyên tử:** năng lực 1 vẫn chỉ bị chiếm 1 sau xác nhận. Khóa chống lặp trả lại kết quả khi mất mạng; kiểm soát năng lực và quy tắc trùng nghiệp vụ vẫn cần cho yêu cầu dùng khóa khác.
4. **Tách kết quả chốt khỏi gửi tin và tài chính:** người bệnh có thể tra cứu lịch ngay khi SMS lỗi, còn số dự tính 120.000 đồng không bị biến thành cam kết của bên chi trả. Nhánh hết hạn/thay phiên bản ở mục 9 kiểm chứng rằng không thể lấy hai phản hồi khác bản hoặc phản hồi muộn để hoàn tất sản phẩm này.

## 9. Nhánh độc lập: đổi phiên bản rồi phản hồi hết hạn

Nhánh này là **ca độc lập**, không cộng năng lực hoặc tiền với `DX-001` ở mục 8.

- `DX-002/v1` được tạo lúc 09:20 ngày 09/09/2030, đề xuất lịch ngày 12/09/2030 từ 10:00 đến 10:20 tại điểm A. Giữ chỗ và hạn phản hồi là 09:30.
- Cơ sở đồng ý `v1` lúc 09:21; phía người bệnh chưa đồng ý.
- Lúc 09:23, hai bên được đề xuất đổi sang 10:20–10:40. Hệ thống giữ được suất mới, tạo `DX-002/v2` và giữ chỗ mới đến 09:33; kết thúc giữ chỗ cũ trong thao tác chuyển đổi được kiểm soát. `v1` bị thay thế; phản hồi `v1` còn trong lịch sử nhưng không thỏa điều kiện của `v2`.
- Cơ sở đồng ý `v2` lúc 09:24. Bấm đường dẫn `v1` lúc 09:25 chỉ nhận thông báo bản cũ đã thay thế, không tự đồng ý với `v2`.
- Kênh người bệnh báo thao tác với `v2` lúc 09:32:59, nhưng giao dịch có thẩm quyền nhận và quyết định lúc 09:33:01. Theo chính sách của bài, giữ chỗ đã hết hạn; ghi nhận phản hồi đến muộn và **không xác nhận**.

Kết quả: `DX-002/v2` kết thúc do hết hạn, không có mã xác nhận lịch từ ca này. Nếu người bệnh vẫn muốn tham gia, hệ thống kiểm tra năng lực hiện tại rồi lập đề xuất mới để lấy đủ chấp thuận. Không quay lại sửa `v2` thành “đã xác nhận từ 09:32:59”.

Nếu hai bên đã đồng ý `v2` và giao dịch chốt hoàn tất trước 09:33, kết quả sẽ là lịch xác nhận theo `v2`, không có lịch hợp lệ cho `v1`. Nếu cơ sở không giữ được suất mới lúc 09:23, thao tác đổi thất bại và `v1` vẫn chờ trong thời hạn cũ 09:30; không báo đã đổi thành công.

## 10. Kiểm chứng ngoại lệ và trách nhiệm xử lý

| Tình huống cần thử | Kết quả mong đợi | Điểm chịu trách nhiệm |
|---|---|---|
| Chỉ cơ sở đồng ý, người bệnh chưa phản hồi | Chờ trong thời hạn, chưa có mã xác nhận | Bộ phận đặt lịch theo dõi nhưng không ghi đồng ý thay |
| Người bệnh chọn “tạm đồng ý” | Chưa đủ điều kiện; hiển thị việc cần phản hồi dứt khoát | Cổng tiếp nhận và nghiệp vụ đặt lịch |
| Người đặt thay đúng người bệnh nhưng hết quyền trước lúc chốt | Chặn xác nhận, yêu cầu người có quyền | Điểm kiểm tra quyền và nhân viên được phân công |
| Phản hồi gửi cho `v1`, phiên bản hiện hành là `v2` | Lưu dấu sự kiện bản cũ; không tác động `v2` | Nơi tiếp nhận phản hồi |
| Hai lệnh chốt cùng khóa, cùng dữ liệu | Một lịch; lệnh lặp trả cùng kết quả | Hệ thống đặt lịch có thẩm quyền |
| Hai yêu cầu khác nhau tranh suất năng lực 1 | Không quá một yêu cầu có giữ chỗ hợp lệ/lịch xác nhận chiếm suất | Nơi quản lý năng lực |
| Hết hạn chạy đồng thời với xác nhận | Chỉ một kết quả hợp lệ theo thứ tự ghi có điều kiện | Nơi sở hữu giữ chỗ |
| Cơ sở mất năng lực trước khi chốt | Không xác nhận chỉ vì đã có hai chữ đồng ý; thông báo cần đề xuất khác | Điều phối nguồn lực |
| Mạng ngắt sau khi chốt, người dùng chưa nhận kết quả | Tra cứu/gửi lại cùng giao dịch, không tạo lại từ đầu | Cổng tiếp nhận và hệ thống đặt lịch |
| Rút chấp thuận đến trước khi chốt | Không chốt; giữ được bằng chứng rút và xử lý giữ chỗ | Nơi quản lý phản hồi |
| Yêu cầu hủy đến sau khi chốt | Chuyển quy trình hủy lịch đã xác nhận | Nhân viên hoặc kênh được phép hủy |
| Đã thu tiền nhưng chưa đủ chấp thuận | Vẫn chưa xác nhận; đối soát khoản thu theo quy trình tài chính | Đặt lịch phối hợp tài chính, không tự xóa thu tiền |

Trường hợp hủy sau khi đã thu tiền phải liên kết lịch, giao dịch thu, điều kiện hủy và hồ sơ hoàn/khấu trừ riêng. Hủy lịch không tự chứng minh đã hoàn tiền; xác nhận lịch cũng không chứng minh bảo hiểm đã chấp thuận thanh toán. BA cần giữ riêng trạng thái lịch, dịch vụ và giao dịch tài chính để tránh hai phòng ban đưa ra thông tin trái nhau.

## 11. Nhật ký, quyền truy cập và báo cáo vận hành

### 11.1. Dữ liệu cần truy vết

Một chuỗi sự kiện tối thiểu gồm tạo đề xuất, cấp giữ chỗ, trình bày nội dung, tiếp nhận từng phản hồi, kiểm tra quyền, thay phiên bản, chốt hoặc từ chối chốt, giải phóng/tiêu thụ giữ chỗ và kết quả gửi thông báo. Mỗi sự kiện cần liên kết người thực hiện, đối tượng/phiên bản, thời điểm máy chủ, kết quả và lý do. Thay đổi lịch sử bằng một sự kiện mới, không sửa sự kiện “đồng ý” cũ thành nội dung khác.

Tách bằng chứng nghiệp vụ “đã đồng ý với bản nào” khỏi nhật ký an ninh “ai đã xem/sửa dữ liệu nào”. Hai loại có thể liên kết nhưng một dòng log đăng nhập không đủ làm bằng chứng chấp thuận. Nhật ký cũng không cần sao chép toàn bộ hồ sơ người bệnh hoặc nội dung y khoa để chứng minh việc đặt lịch.

### 11.2. Quyền truy cập theo nhu cầu

- Người bệnh xem lịch và phản hồi của mình, nội dung đề xuất và thông tin xác nhận cần thiết.
- Người đặt thay chỉ xem và thao tác trong phạm vi được cho phép; không mặc định xem lịch sử khám, chỉ định, kết quả hoặc toàn bộ viện phí.
- Nhân viên đặt lịch xem dữ kiện hành chính phục vụ xác minh và xử lý lịch tại phạm vi cơ sở được giao; không tự mở rộng sang nội dung chuyên môn.
- Nhân viên tài chính xem trạng thái lịch và tham chiếu giao dịch cần cho đối soát theo quyền, không dùng đó làm quyền đọc mọi bằng chứng định danh.
- Người kiểm tra được phân quyền mới truy cập bằng chứng đầy đủ và nhật ký; truy cập của chính họ cũng phải được ghi nhận.

Số điện thoại nhận thông báo, người có quyền xác nhận thay và người được phép xem kết quả có thể là ba chủ thể khác nhau. Thiết kế một trường “người liên hệ” dùng cho cả ba mục đích sẽ làm sai quyền ngay cả khi bước đặt lịch chạy đúng.

### 11.3. Chỉ tiêu nên tách để không báo cáo sai

Có thể theo dõi số yêu cầu, số đề xuất đang chờ, tỷ lệ đủ hai chấp thuận trong hạn, số lịch chốt thành công, hết hạn do thiếu bên nào, xung đột năng lực, phản hồi cũ/muộn và thông báo thất bại. Khi tính tỷ lệ, nêu rõ đơn vị đếm là yêu cầu, phiên bản hay lịch; một yêu cầu có ba phiên bản không phải ba lịch đã phục vụ.

Không tính gửi lại thông báo hoặc lệnh xác nhận lặp thành lịch mới. Không tính lịch đã xác nhận thành lượt khám thực tế hoặc doanh thu đã ghi nhận.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả trong vận hành | Cách sửa |
|---|---|---|
| Có phản hồi của người bệnh là chốt, bỏ phía cơ sở | Lịch vượt năng lực hoặc chưa được đơn vị phục vụ chấp thuận | Lưu phản hồi từng bên và kiểm tra đủ tập bắt buộc |
| Ghi “người bệnh đồng ý” dù người nhà thao tác | Không truy được danh tính và quyền đại diện | Lưu người tham gia, người thao tác và căn cứ đặt thay riêng |
| Đổi giờ ngay trên bản đã được đồng ý | Hai bên tưởng đồng ý hai nội dung khác nhau | Phiên bản bất biến và chấp thuận lại khi đổi quan trọng |
| Kiểm tra giữ chỗ rồi chốt ở hai lần ghi không bảo vệ cạnh tranh | Hết hạn/cấp lại suất xen giữa, đặt trùng | Giao dịch có điều kiện bảo vệ cả giữ chỗ và kết quả xác nhận |
| Tác vụ quét chưa chạy thì coi giữ chỗ còn hiệu lực | Nhận phản hồi sau hạn không nhất quán | Kiểm tra hạn trực tiếp bằng thời gian có thẩm quyền |
| Gửi SMS trước khi lưu thành công | Người bệnh cầm tin “đã xác nhận” nhưng không có lịch | Lưu kết quả và sự kiện gửi tin trước, gửi sau khi lưu thành công |
| Mất mạng thì tạo yêu cầu khác ngay | Một người có hai lịch cho cùng ý định | Khóa chống lặp, tra cứu kết quả và quy tắc phát hiện yêu cầu tương tự |
| Gộp xác nhận lịch với đồng ý điều trị | Vượt phạm vi chấp thuận, sai trách nhiệm | Quy trình, dữ liệu và quyền đồng ý điều trị tách riêng |

Khóa chống lặp không thay thế kiểm tra trùng nghiệp vụ: cùng một người có thể gửi từ hai kênh với hai khóa khác nhau. Ngoài bảo vệ năng lực suất, hệ thống cần quy tắc cảnh báo lịch trùng hoặc chồng lấn theo chính sách cơ sở. Không tự gộp hồ sơ người bệnh hoặc hủy lịch khác chỉ dựa vào tên/điện thoại giống nhau.

## Bài thực hành

Các bài dưới đây là bốn ca độc lập; không cộng năng lực, trạng thái hoặc số tiền giữa các bài và không dùng kết quả của sản phẩm mẫu làm dữ kiện ngầm.

### Bài 1: phân loại bằng chứng

Một đề xuất đang chờ có phiên bản hiện hành `v3` và bốn sự kiện: SMS báo đã giao; nhân viên cơ sở đồng ý `v3`; người đặt thay dùng mã của `v2`; chính người bệnh chọn “tạm đồng ý” `v3`. Hãy lập bảng theo bên, phiên bản và hiệu lực. Nêu rõ đã đủ điều kiện xác nhận chưa, dữ kiện nào còn thiếu và có được lấy sự im lặng thay cho đồng ý không.

### Bài 2: ranh giới hết hạn

Giữ chỗ hết hạn 14:10:00; hạn phản hồi là 14:12:00 cùng ngày, cùng múi giờ. Hai chấp thuận đã có trước 14:09:50, nhưng giao dịch quyết định chốt ở 14:10:00. Theo quy tắc của bài, hãy xác định kết quả, nội dung thông báo và điều kiện để lập đề xuất khác. Không giả định tác vụ quét đã chạy.

### Bài 3: đổi lịch đã xác nhận

Một lịch đã xác nhận cho 15:00–15:20. Người bệnh đề nghị 16:00–16:20; hệ thống đã giữ tạm được suất mới trong hạn và trình bày đề xuất đổi đầy đủ điều kiện. Cơ sở mới đồng ý đề xuất đổi, phía người bệnh chưa phản hồi đề xuất đó; lời đề nghị ban đầu không thay phản hồi cho toàn bộ gói nội dung mới. Dựa vào chính sách giữ lịch cũ ở mục 7, hãy mô tả lịch nào còn hiệu lực, giữ chỗ nào là tạm thời và tại sự kiện nào được giải phóng suất 15:00. Bổ sung nhánh hết hạn đề xuất đổi.

### Bài 4: thiết kế kết quả khi chốt, gửi lặp và mất thông báo

Một suất năng lực 1 được giữ cho `DX-TH4/v4`, hạn giữ chỗ và phản hồi cùng là 08:55:00 ngày 10/09/2030, UTC+07:00. Hai bên đều đồng ý `v4` trước 08:51:00; phản hồi phía người bệnh do đại diện đặt thay thực hiện, danh tính, quyền và nội dung đều hợp lệ. Lúc 08:52:00 có hai lệnh chốt cùng khóa `K-44`, cùng nội dung; một lệnh ghi thành công lịch `LH-44`, mã `XN-44`. Việc gửi thông báo sau đó thất bại. Lúc 08:53:00 có lệnh dùng `K-44` nhưng đổi sang `v5`; lúc 08:56:00 gửi lại `K-44` với nội dung `v4` ban đầu. Người gửi ở mỗi lần đều đã được xác thực và vẫn có quyền xem kết quả lịch này. Không có điều kiện thanh toán trước.

Đầu ra yêu cầu:

1. Lập bảng kết quả cho từng lệnh và trạng thái giao tin; tính số lịch hiệu lực, giữ chỗ hoạt động và suất bị chiếm sau cùng.
2. Liệt kê các thành phần phải lưu nguyên tử và viết hai tiêu chí Given–When–Then cho gửi lặp cùng nội dung, gửi lại khác nội dung.
3. Với **nhánh độc lập** mà quyền đặt thay bị rút lúc 08:51:59 trước mọi lệnh chốt và chưa có kết quả thành công nào, nêu kết quả chốt và việc cần làm để xử lý tiếp. Không đưa thành công `LH-44` ở nhánh chính vào nhánh này.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng phân loại tối thiểu:

| Sự kiện | Bên/phiên bản | Đủ làm chấp thuận bắt buộc cho `v3`? |
|---|---|---|
| SMS đã giao | Kênh giao tin, không có phản hồi tham gia | Không, chưa chứng minh ai đồng ý nội dung nào |
| Nhân viên cơ sở đồng ý `v3` | Cơ sở, `v3` | Có nếu đã kiểm tra đúng thẩm quyền, chưa rút và còn hiệu lực |
| Người đặt thay dùng mã `v2` | Phía người bệnh, bản cũ `v2` | Không; không chuyển phản hồi sang `v3` |
| Người bệnh tạm đồng ý `v3` | Phía người bệnh, `v3` | Không; `tentative` chưa là đồng ý rõ |

Chưa đủ điều kiện xác nhận. Cần đồng ý rõ, hiệu lực của chính người bệnh hoặc người có quyền đặt thay cho `v3`, rồi kiểm tra phiên bản hiện hành, quyền và giữ chỗ/năng lực ở thời điểm chốt. Im lặng không thay thế phản hồi vì không có bằng chứng chấp thuận khẳng định cho nội dung đó.

**Bài 2.** Không chốt tại 14:10:00 vì bài quy định `t < holdExpiresAt`; bằng hạn đã hết hạn. Hạn phản hồi 14:12 không kéo dài quyền giữ chỗ và tác vụ quét chưa chạy không thay kết quả. Thông báo mẫu: “Chưa xác nhận được lịch vì giữ chỗ đã hết hạn; cần kiểm tra suất hiện còn và đề xuất lại.” Sau đó kiểm tra năng lực, tạo đề xuất/giữ chỗ mới hợp lệ và lấy đủ chấp thuận đúng bản; không tự khôi phục suất theo ý kiến trước hạn.

**Bài 3.** Lịch 15:00–15:20 vẫn hiệu lực; 16:00–16:20 mới là giữ chỗ cho đề xuất đổi. Chấp thuận cơ sở một mình không chuyển lịch. Khi phía người bệnh đồng ý đúng bản đề xuất đổi, hệ thống kiểm tra lại quyền, thời hạn, năng lực và chuyển hiệu lực có kiểm soát; khi đó mới giải phóng suất 15:00. Nếu đề xuất đổi hết hạn, giải phóng giữ chỗ 16:00 và giữ nguyên lịch 15:00. Không tính đề xuất đổi thành lịch thứ hai đang hiệu lực.

**Bài 4.** Bảng kết quả nhánh chính:

| Lệnh/sự kiện | Kết quả |
|---|---|
| Lệnh chốt ghi thành công lúc 08:52 | Tạo đúng một `LH-44/XN-44`, tiêu thụ giữ chỗ |
| Lệnh còn lại cùng `K-44/v4` lúc 08:52 | Nhận cùng `LH-44/XN-44` sau khi kết quả có thẩm quyền sẵn sàng; không chốt lần hai |
| Gửi thông báo sau chốt | Giao tin thất bại, đưa vào xử lý gửi lại; lịch không quay về chờ |
| `K-44` nhưng nội dung `v5` lúc 08:53 | Báo xung đột nội dung, không sửa lịch; đề xuất đổi phải đi luồng riêng |
| `K-44` với nội dung `v4` ban đầu lúc 08:56 | Nhận lại `LH-44/XN-44` sau kiểm tra quyền tra cứu, dù hạn giữ chỗ đã qua |

Lệnh 08:56 không phải lần chiếm suất mới nên không phủ nhận thành công cũ bằng hạn giữ chỗ. Cuối nhánh: **1 lịch hiệu lực, 0 giữ chỗ hoạt động, 1 suất bị chiếm**.

Các thành phần nguyên tử: kiểm tra trạng thái/phiên bản và chấp thuận, kiểm tra quyền và hiệu lực giữ chỗ có bảo vệ cạnh tranh, tiêu thụ giữ chỗ, ghi lịch/mã xác nhận, liên kết bằng chứng, kết quả `K-44` gắn nội dung và sự kiện cần gửi. Hai tiêu chí mẫu:

- Given `K-44/v4` đã thành công và người gọi được phép tra cứu, When gửi lại cùng nội dung, Then trả `LH-44/XN-44`, không tạo lịch/chiếm suất/phát sinh xác nhận nghiệp vụ mới.
- Given `K-44` đã gắn nội dung `v4`, When gửi cùng khóa cho `v5`, Then từ chối do xung đột, không cập nhật kết quả cũ hoặc coi đó là đồng ý cho `v5`.

Ở nhánh quyền bị rút, không có lịch được chốt từ phản hồi của người đặt thay, vì quyền phải còn hiệu lực lúc chốt chứ không chỉ lúc bấm đồng ý. Lưu lý do chặn, chờ chính người bệnh hoặc đại diện có quyền hợp lệ phản hồi đúng bản còn hiệu lực; kiểm tra lại hạn/năng lực và giải phóng giữ chỗ theo quy tắc khi kết thúc hoặc hết hạn. Không tái sử dụng thành công của nhánh chính và không tự sửa bằng chứng cũ thành tên người khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tăng phiên bản kỹ thuật khi ghi nhận SMS thành công không nhất thiết phải lấy lại chấp thuận, nhưng đổi điểm tiếp nhận thì phải xét lại?
2. Hai bên đều có phản hồi `accepted` cho cùng phiên bản có đủ bảo đảm lịch đã được xác nhận không?
3. Số điện thoại nhận được mã xác nhận có tự chứng minh chủ thuê bao được đặt lịch thay và xem kết quả không?
4. Một dòng nhật ký “người dùng đăng nhập thành công” khác bằng chứng chấp thuận tham gia ở những dữ kiện nào?
5. Xác nhận lịch, đồng ý điều trị, cho phép xem dữ liệu và bảo lãnh chi trả có thể dùng chung một cờ “đã đồng ý” không? Vì sao?
6. Khóa chống xử lý lặp khác quy tắc phát hiện lịch trùng nghiệp vụ ở điểm nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Phiên bản kỹ thuật phục vụ kiểm soát cập nhật đồng thời, không nhất thiết thay gói nội dung đã chấp thuận. Đổi điểm tiếp nhận thay đổi cam kết tham gia nên trong chính sách của bài phải có phiên bản đề xuất mới và lấy lại phản hồi bắt buộc; không suy từ việc tăng/không tăng số kỹ thuật để quyết định.
2. Chưa đủ. Cần giao dịch chốt thành công sau khi kiểm tra quyền hiện hành, phản hồi chưa bị rút, phiên bản còn hiệu lực, hạn phản hồi/giữ chỗ, năng lực và các điều kiện công bố khác. Hai ý kiến không tự biến thành quyền sở hữu suất.
3. Không. Kênh liên lạc, quyền xác nhận thay và quyền xem dữ liệu là các phạm vi khác nhau. Phải đối chiếu danh tính, người được đại diện, hành động được phép và thời hạn; không cấp quyền xem kết quả từ việc biết mã lịch.
4. Nhật ký đăng nhập chứng minh một sự kiện truy cập, không chỉ ra chủ thể đã đồng ý phiên bản đề xuất/điều kiện nào, cho bên nào, bằng tư cách gì và có rút lại không. Bằng chứng chấp thuận phải liên kết các dữ kiện đó, nội dung đã trình bày và cách xác minh; hai loại có thể tham chiếu nhau nhưng không thay thế nhau.
5. Không. Chúng khác nội dung, chủ thể có thẩm quyền, điều kiện hiệu lực và quy trình; chấp thuận tham gia lịch không cấp quyền đọc hồ sơ hay xác nhận bên bảo hiểm sẽ chi trả. Vì vậy dự tính phần từng bên chịu vẫn tách khỏi giao dịch thu, quyết định bảo lãnh và trạng thái lịch.
6. Khóa chống lặp nhận diện các lần gửi lại của cùng giao dịch với cùng nội dung, giúp không tạo kết quả lần hai. Trùng nghiệp vụ có thể đến từ hai kênh, hai khóa khác nhau, nên cần kiểm tra danh tính, thời gian chồng lấn và chính sách xử lý riêng; không tự gộp hồ sơ hay hủy lịch chỉ vì trùng tên/số điện thoại.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu được nội dung bất biến của phiên bản đề xuất, điều kiện, thời gian/múi giờ, địa điểm và bản dự tính mà hai bên đã thấy.
- [ ] Mỗi bên bắt buộc có chấp thuận rõ cho đúng phiên bản hiện hành; đã giao tin, im lặng và `tentative` không được tính thay.
- [ ] Phân biệt người bệnh với người thao tác; kiểm tra căn cứ, phạm vi và hiệu lực quyền đại diện cả lúc phản hồi lẫn lúc chốt.
- [ ] Kiểm thử đúng ranh giới bằng hạn là hết hạn theo thời gian có thẩm quyền, kể cả tác vụ quét chưa chạy hoặc kênh gửi mốc thời gian cũ.
- [ ] Cấp giữ chỗ và chuyển sang lịch có bảo vệ cạnh tranh; tổng giữ chỗ hợp lệ cộng lịch hiệu lực không vượt năng lực và không đếm hai lần giữ chỗ đã tiêu thụ.
- [ ] Kiểm chứng cùng thành công/cùng thất bại đối với lịch, giữ chỗ, liên kết bằng chứng, kết quả chống lặp và sự kiện thông báo.
- [ ] Thử gửi lặp cùng khóa/cùng nội dung sau thành công, cùng khóa/khác nội dung và hai khóa tranh một suất; tra cứu kết quả luôn kiểm tra quyền.
- [ ] Đổi nội dung quan trọng tạo phiên bản mới, lấy đủ phản hồi mới; liên kết cũ không thể chấp thuận bản mới, lịch sử không bị ghi đè.
- [ ] Đề xuất đổi lịch đã xác nhận không làm mất lịch cũ trong khi chờ; thất bại/hết hạn đề xuất đổi chỉ giải phóng giữ chỗ mới theo chính sách của bài.
- [ ] Lỗi thông báo không hủy lịch đã chốt; nhân viên tra cứu được mã lịch và cơ chế thử gửi lại không phát sinh xác nhận mới.
- [ ] Quyền nhận tin, đặt thay, đọc bằng chứng, xem kết quả và tài chính được tách; thông báo không kèm dữ liệu chuyên môn vượt phạm vi được phép.
- [ ] Đối chiếu phần dự kiến từng bên chịu với tổng tiền; không dùng xác nhận lịch thay đồng ý điều trị, quyền đọc dữ liệu, bảo lãnh, thu tiền hay bằng chứng đã hoàn tiền.

## Tài liệu tham khảo

Các quy tắc về thời hạn giữ chỗ, đặt thay, phiên bản đề xuất, chống lặp và giao dịch nguyên tử ở bài này là **quyết định thiết kế của tình huống học tập**. Cần thống nhất với cơ sở trước khi triển khai; không trình bày chúng như yêu cầu bắt buộc của FHIR.

- [HL7 FHIR R4 Appointment](https://hl7.org/fhir/R4/appointment.html): tham khảo mô hình lịch và luồng yêu cầu/phản hồi. Chuẩn cũng lưu ý ô giờ có vẻ khả dụng không bảo đảm đặt được; lịch có thể dẫn tới lượt khám, không đồng nhất hai đối tượng.
- [HL7 FHIR R4 AppointmentResponse](https://hl7.org/fhir/R4/appointmentresponse.html): tham khảo phản hồi gắn với lịch, chủ thể và trạng thái tham gia như `accepted`, `declined`, `tentative`, `needs-action`. Không suy rằng tài nguyên này tự cung cấp toàn bộ bằng chứng quyền đặt thay hoặc cơ chế giữ chỗ.
- [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo nhật ký an ninh và kiểm soát truy cập. Đối chiếu với bằng chứng nghiệp vụ riêng, không dùng một dòng nhật ký để thay toàn bộ bản chấp thuận.
- [HL7 FHIR R4 Consent](https://hl7.org/fhir/R4/consent.html): tham khảo sự phân biệt phạm vi đồng ý. Trang R4 nêu nhiều loại đồng ý dự kiến nhưng phần được mô hình hóa tại phiên bản này tập trung vào quyền riêng tư; không gán phản hồi tham gia lịch thành đồng ý điều trị hoặc khẳng định giá trị pháp lý chỉ vì có tài nguyên FHIR.

Khi trao đổi liên hệ thống, cần chốt phiên bản FHIR và hồ sơ triển khai cụ thể. Các trạng thái nội bộ như giữ chỗ hết hạn hay đề xuất bị thay thế không được tự nhận là mã chuẩn nếu chưa có ánh xạ được các bên thống nhất.
