# Chống ghi nhận xuất hai lần khi quầy xác nhận lặp thao tác

> **Trọng tâm bài học:** phân biệt các lần tương tác tại quầy với một kết quả ghi nhận xuất hành chính cho phạm vi đã được duyệt. **Nguyên tắc cốt lõi:** yêu cầu lặp phải truy về công việc hiện có theo quyền hiện hành, không nhân đôi ghi nhận kho, viện phí hay trách nhiệm chi trả; trường hợp chưa rõ kết quả phải được đối soát thay vì coi là công việc mới.

## Mục tiêu học tập

- Xác định đúng đối tượng mà quy tắc chống ghi nhận trùng phải bảo vệ.
- Phân biệt yêu cầu đang chờ, yêu cầu đã có kết quả và trường hợp chưa xác định được kết quả.
- Viết điều kiện chấp nhận cho việc trả lại kết quả cũ mà không tạo thêm tác động kho, viện phí hay nghĩa vụ thanh toán.
- Lập ma trận quyền xác nhận, quyền xem kết quả và quyền xử lý sai lệch.
- Kiểm chứng giới hạn của việc hủy, điều chỉnh và mở công việc mới bằng dữ liệu giả lập, không làm mất lịch sử chống trùng.

## 1. Phạm vi của bài học

Trong quy trình cấp phát thuốc, một thao tác trên màn hình có thể được gửi lại vì người dùng chưa thấy phản hồi, mở lại màn hình hoặc nhận lại thông báo của cùng một việc đã xử lý. Yêu cầu nghiệp vụ là phân biệt **lặp yêu cầu ghi nhận** với **một công việc mới được phê duyệt độc lập**. Số lần bấm xác nhận không được quyết định số lần hệ thống ghi nhận xuất.

Bài học chỉ mô hình hóa chứng từ và trạng thái hành chính trên một hệ thống giả lập. Không mô tả cách kê đơn, chọn thuốc, xác định mức sử dụng, thực hiện cấp phát ngoài thực tế hoặc xử lý quyết định chuyên môn. Tất cả mã và sự kiện bên dưới đều là dữ liệu học tập; không có thông tin người bệnh thật, tên thuốc hoặc thông số sử dụng thuốc.

## 2. Một thao tác lặp không phải một nghiệp vụ mới

Giả sử quầy xác nhận một phạm vi công việc đã được duyệt, hệ thống tạo bản ghi xuất hành chính `DEMO-ISSUE-A`. Giao diện chưa hiện kết quả nên người dùng xác nhận lại. Lần yêu cầu sau phải dẫn về đúng kết quả của `DEMO-ISSUE-A`, không phải tạo một bản ghi xuất khác rồi trông chờ cuối ngày phát hiện sai lệch.

**Tính lũy đẳng ở mức nghiệp vụ** trong bài này có nghĩa: xử lý lặp cùng một công việc hợp lệ vẫn quy về cùng một kết quả nghiệp vụ, không nhân đôi tác động của công việc đó. Điều này không có nghĩa mọi lần gửi yêu cầu đều nhận thông báo giống nhau. Một lần có thể trả “đang xử lý”, lần sau trả “đã ghi nhận” khi công việc thực sự hoàn tất.

Đối chiếu với khái niệm lũy đẳng trong [RFC 9110, mục 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2), cần phân biệt tác động dự kiến với phản hồi và nhật ký của từng lần yêu cầu. Các quy tắc theo phạm vi được duyệt dưới đây là thiết kế nghiệp vụ của mô hình học tập, không phải khẳng định rằng một giao thức trao đổi tự bảo đảm chống trùng trên mọi sổ liên quan.

Cần kiểm soát đồng thời hai lớp:

| Lớp kiểm soát | Câu hỏi cần trả lời | Nếu chỉ có lớp này |
|---|---|---|
| Nhận diện lần gửi lặp | Yêu cầu đang xem có thuộc cùng một ý định xác nhận đã đăng ký không? | Yêu cầu có mã gửi mới vẫn có thể trỏ tới cùng công việc và gây trùng nếu thiếu kiểm soát nghiệp vụ |
| Bất biến của công việc | Phạm vi đã được duyệt này đã có bản ghi xuất gốc được chấp nhận chưa? | Khó giải thích cho người dùng vì sao lần gửi hiện tại bị chặn, hoặc kết quả trước nằm ở đâu |

Hai lớp cùng phục vụ một kết quả: chỉ có một bản ghi xuất gốc được chấp nhận cho một phạm vi công việc được duyệt; các lần gửi lặp có thể truy về kết quả đó theo quyền truy cập hiện hành.

Việc vô hiệu hóa nút xác nhận khi đang chờ là hỗ trợ giao diện, không đủ để trở thành quy tắc chống trùng. Quy tắc phải còn đúng khi người dùng quay lại màn hình hoặc một kênh hành chính khác tra cứu cùng công việc.

## 3. Chọn đúng đơn vị cần chống trùng

### 3.1. Không dùng hồ sơ người bệnh làm khóa cho mọi thứ

Một người bệnh có thể có nhiều lịch hẹn, nhiều lượt khám và nhiều chỉ định. Ngược lại, một lịch hẹn không chứng minh một chỉ định đã được tạo hoặc một việc đã được xác nhận. Không dùng riêng mã hồ sơ hay mã lượt khám để kết luận tất cả yêu cầu có liên quan đều là trùng.

| Đối tượng | Vai trò trong bài toán | Không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Liên kết định danh hành chính | Mọi công việc trong hồ sơ đều là một công việc |
| Lịch hẹn | Thông tin dự kiến phục vụ | Đã phát sinh lượt khám hoặc đã ghi nhận xuất |
| Lượt khám | Ngữ cảnh một lần tiếp nhận thực tế trong mô hình | Mọi chỉ định trong lượt dùng chung một lần xác nhận |
| Chỉ định | Nguồn tham chiếu đã được quy trình có thẩm quyền xác lập | Một chỉ định luôn tương ứng duy nhất một sự kiện hành chính ở mọi cơ sở |
| Kết quả dịch vụ | Tài liệu/kết quả của một nghiệp vụ riêng | Có kết quả đồng nghĩa với quyền xác nhận xuất |
| Phạm vi xác nhận được duyệt | Đơn vị hành chính cụ thể mà bài học bảo vệ khỏi ghi nhận trùng | Người dùng được tự chia, gộp hay đổi phạm vi để tạo thêm lần xuất |
| Bản ghi xuất hành chính | Bằng chứng hệ thống đã chấp nhận xác nhận cho phạm vi đó | Là hướng dẫn thực hiện hoạt động chuyên môn bên ngoài hệ thống |

BA cần thống nhất cách cơ sở định danh **phạm vi xác nhận được duyệt**. Bài học giả định mỗi phạm vi có một mã bất biến, gắn với phiên bản nội dung được duyệt, đơn vị chịu trách nhiệm và các tham chiếu liên quan. Mã này không chứa tên người bệnh hoặc dữ liệu nhạy cảm đọc được trực tiếp.

Nếu quy trình của cơ sở cho phép chia một công việc thành nhiều phạm vi, từng phạm vi phải được quy trình có thẩm quyền xác lập trước. Không suy ra phạm vi mới chỉ vì có thêm lần bấm, đổi quầy, đổi người thao tác hoặc thay mã yêu cầu gửi lên.

### 3.2. Phân biệt định danh công việc và định danh lần gửi

| Dữ kiện hành chính | Ý nghĩa |
|---|---|
| Mã phạm vi được duyệt | Xác định công việc mà hệ thống đang bảo vệ |
| Phiên bản được duyệt | Xác định nội dung nào đã được chấp thuận cho công việc |
| Mã ý định xác nhận | Liên kết những lần gửi thuộc cùng một lần xác nhận đã đăng ký |
| Mã lần tương tác | Phân biệt các lần gửi/tra cứu để lưu vết, không làm phát sinh quyền ghi nhận thêm |
| Mã bản ghi kết quả | Tham chiếu ổn định để tra cứu kết quả được chấp nhận |
| Mã sự kiện điều chỉnh | Liên kết một điều chỉnh hợp lệ với bản ghi gốc, không thay thế lịch sử bằng cách xóa |

Cùng mã ý định nhưng nội dung khác nhau là xung đột cần làm rõ, không phải yêu cầu lặp an toàn. Ngược lại, khác mã ý định nhưng cùng phạm vi đã được ghi nhận vẫn phải chịu quy tắc chống trùng ở mức nghiệp vụ.

## 4. Các quy tắc bất biến phải thống nhất trước khi viết màn hình

### Quy tắc A: Mỗi phạm vi chỉ có một bản ghi xuất gốc được chấp nhận

“Được chấp nhận” là trạng thái nghiệp vụ có bằng chứng hoàn tất ghi nhận, không chỉ là việc giao diện đã tiếp nhận một lần bấm. Các bản ghi lần tương tác có thể nhiều; bản ghi xuất gốc của cùng phạm vi không được nhân lên.

### Quy tắc B: Nội dung đã chốt không bị thay bởi lần gửi lặp

Một yêu cầu lặp có cùng tham chiếu nhưng khác phiên bản được duyệt, khác đơn vị hoặc khác nội dung hành chính liên quan phải được đánh dấu xung đột. Không lấy nội dung mới nhất âm thầm thay cho kết quả trước.

### Quy tắc C: Không biết kết quả khác với thất bại đã xác nhận

Không thấy phản hồi không chứng minh hệ thống chưa ghi nhận. Khi chưa xác định được kết quả, công việc phải ở trạng thái chờ kiểm tra, không hiển thị như một công việc mới được tự do xác nhận lại. Người dùng được tra cứu trạng thái hoặc chuyển đầu mối xử lý theo quyền đã cấp.

### Quy tắc D: Lặp yêu cầu không lặp tác động

Yêu cầu lặp không tạo thêm bút toán kho, chứng từ liên quan, khoản phải thu, khoản thu hoặc nghĩa vụ với bên chi trả. Nếu một thành phần chưa phản ánh xong kết quả đã được chấp nhận, phải theo dõi phần đang chờ đối soát, không dùng thêm một xác nhận xuất để “bù” cho màn hình chưa cập nhật.

### Quy tắc E: Hủy hoặc điều chỉnh không làm mất lịch sử chống trùng

Bản ghi gốc vẫn tồn tại với quan hệ tới sự kiện hủy/điều chỉnh. Yêu cầu cũ gửi lại sau khi hủy phải dẫn về lịch sử hiện hành, không tái tạo bản ghi gốc như thể chưa từng có. Nếu cần một công việc thay thế, công việc đó phải được duyệt riêng, có mã phạm vi mới và liên kết lý do thay thế.

### Quy tắc F: Quyền hiện hành vẫn phải được kiểm tra

Biết mã kết quả hoặc từng thao tác thành công không đồng nghĩa được tiếp tục đọc chi tiết hay xác nhận công việc. Khi quyền truy cập đã bị thu hồi, người dùng không nhận được nội dung nhạy cảm của kết quả cũ. Việc chặn truy cập không được xóa kết quả đã tồn tại hoặc tạo điều kiện ghi nhận lại.

## 5. Trạng thái và thông điệp cho quầy

Mô hình dưới đây là đề xuất cho hệ thống giả lập, không phải tên trạng thái bắt buộc của mọi cơ sở.

| Trạng thái | Ý nghĩa hành chính | Cách xử lý lần gửi lặp |
|---|---|---|
| Sẵn sàng | Phạm vi hợp lệ, chưa đăng ký một ý định đang xử lý và chưa có kết quả gốc | Chỉ tiếp nhận sau kiểm tra quyền, phạm vi và phiên bản |
| Đang xử lý | Đã nhận một ý định xác nhận cho phạm vi | Trả trạng thái hiện có; không tạo nhánh xác nhận độc lập |
| Đã ghi nhận | Đã có kết quả gốc được chấp nhận | Trả tham chiếu kết quả cũ theo quyền; không phát sinh tác động mới |
| Chưa xác định kết quả | Chưa đủ bằng chứng để kết luận thành công hay chưa ghi nhận | Giữ cùng quan hệ công việc; đưa vào hàng chờ kiểm tra |
| Từ chối trước ghi nhận | Có bằng chứng yêu cầu không được chấp nhận và chưa có tác động nghiệp vụ | Hiện lý do; thay đổi đầu vào phải tuân theo quy trình được duyệt |
| Đang xử lý sai lệch | Có dấu hiệu trạng thái giữa các sổ liên quan chưa thống nhất | Không cho tạo bản ghi gốc khác để sửa sai lệch |
| Đã hủy/đã điều chỉnh | Kết quả gốc còn lịch sử, có sự kiện thay đổi hợp lệ liên kết | Hiện trạng thái hiện hành và lịch sử được phép xem; không kích hoạt lại yêu cầu cũ |

```mermaid
flowchart TD
    A["Nhận yêu cầu xác nhận hành chính"] --> B{"Quyền và phạm vi hợp lệ?"}
    B -- Không --> C["Từ chối, không lộ chi tiết ngoài quyền"]
    B -- Có --> D{"Đã có công việc hoặc kết quả liên quan?"}
    D -- Chưa --> E["Đăng ký ý định và xử lý công việc"]
    D -- Đang xử lý --> F["Trả trạng thái đang xử lý"]
    D -- Đã có kết quả --> G["Trả tham chiếu và trạng thái hiện hành"]
    D -- Nội dung mâu thuẫn --> H["Chờ làm rõ xung đột"]
    E --> I{"Đã xác định kết quả?"}
    I -- Đã ghi nhận --> J["Lưu kết quả gốc và quan hệ đối soát"]
    I -- Chưa rõ --> K["Giữ trạng thái chờ kiểm tra"]
    I -- Từ chối có bằng chứng --> L["Lưu lý do từ chối"]
```

Thông điệp nên giúp người dùng quyết định bước hành chính tiếp theo:

- “Đang xử lý công việc đã tiếp nhận. Hãy theo dõi trạng thái hiện có.”
- “Công việc này đã được ghi nhận. Xem kết quả theo mã tham chiếu được cấp.”
- “Chưa xác định được kết quả. Công việc đã được chuyển kiểm tra, chưa tạo xác nhận mới.”
- “Nội dung không khớp phiên bản đã được duyệt. Cần đầu mối có thẩm quyền làm rõ.”

Không dùng thông báo chung “lỗi, hãy thử lại” khi hệ thống chưa biết kết quả của lần trước. Cũng không hiển thị tên hay thông tin người bệnh trong thông báo từ chối cho tài khoản không có quyền xem.

## 6. Ranh giới với kho, viện phí và bên chi trả

### 6.1. Một kết quả hành chính, các tham chiếu có thể đối soát

Bản ghi xuất gốc cần có tham chiếu tới các ghi nhận hành chính liên quan theo thiết kế đã được duyệt. Người đối soát phải phân biệt được:

- Việc đã được tiếp nhận với việc đã được chấp nhận hoàn tất.
- Kết quả gốc với một lần trả lại kết quả cho người dùng.
- Ghi nhận kho tương ứng với sự kiện điều chỉnh của ghi nhận đó.
- Khoản phải thu với khoản tiền thực tế đã nhận.
- Quyền lợi dự kiến với nghĩa vụ đã được bên chi trả xác nhận trong mô hình.

Hệ thống không được báo “đã hoàn tất tất cả” khi còn phần bắt buộc chưa được đối soát. Tuy nhiên, một phần đang chờ cập nhật cũng không phải bằng chứng cho phép tạo thêm một bản ghi xuất gốc.

### 6.2. Không tính lại trách nhiệm chi trả vì xác nhận lặp

Trong mô hình giả lập, có thể tồn tại phần người bệnh chịu, phần bên bảo hiểm chịu và phần cơ sở chịu theo quyết định tài chính đã duyệt. Các phần này thuộc hồ sơ viện phí có phiên bản, không được tự thay đổi vì quầy gửi lại cùng yêu cầu.

| Sự kiện | Điều phải giữ đúng |
|---|---|
| Trả lại kết quả đã có | Không tạo thêm khoản phải thu hoặc khoản thu |
| Bên chi trả chưa xác nhận quyền lợi | Giữ trạng thái chờ của quyền lợi; không tự chuyển phần đang chờ thành phần người bệnh chịu |
| Một chứng từ tài chính chưa phản ánh xong | Theo dõi chứng từ liên quan để đối soát; không xác nhận xuất thêm lần nữa |
| Yêu cầu hủy sau khi đã có ghi nhận thu | Mở quy trình hủy/điều chỉnh và hoàn tiền riêng theo thẩm quyền, không tự hoàn do lặp thao tác |
| Có thay đổi trách nhiệm chi trả được duyệt | Lưu phiên bản và căn cứ thay đổi, liên kết chứng từ cũ; không ghi đè bằng lần gửi xác nhận cũ |

Bài học không đặt mức giá, mức hưởng hay căn cứ pháp lý. Những nội dung đó phải được cơ sở cung cấp và phê duyệt ở quy trình tương ứng. Quy tắc đang xét chỉ bảo đảm yêu cầu lặp không nhân đôi hay âm thầm phân bổ lại nghĩa vụ tài chính.

## 7. Dữ liệu tối thiểu và phân quyền

### 7.1. Dữ liệu cần để giải thích một kết quả

| Nhóm dữ liệu | Nội dung cần có trong mô hình |
|---|---|
| Định danh | Mã phạm vi, mã ý định, mã bản ghi kết quả |
| Nguồn được duyệt | Tham chiếu chỉ định và phiên bản hành chính liên quan |
| Ngữ cảnh | Đơn vị chịu trách nhiệm, người thao tác theo vai trò |
| Trạng thái | Trạng thái hiện hành, lý do thay đổi, bằng chứng đã xác định hay chưa xác định kết quả |
| Quan hệ đối soát | Tham chiếu ghi nhận kho và hồ sơ viện phí, không sao chép chi tiết không cần thiết |
| Lưu vết | Lần tiếp nhận, lần tra cứu/trả lại kết quả, kết luận xung đột, người duyệt xử lý sai lệch |
| Điều chỉnh | Liên kết bản ghi gốc, quyết định điều chỉnh và phạm vi thay thế nếu có |

Không dùng log thao tác như nơi lưu toàn bộ hồ sơ người bệnh. Mã tương quan đủ để người có quyền lần theo sự kiện; giao diện và báo cáo chỉ hiển thị chi tiết phù hợp nhiệm vụ.

Khi tham chiếu chuẩn trao đổi, [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) giúp phân tích bằng chứng về sự kiện và truy cập, còn [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html) giúp mô tả nguồn gốc và hoạt động tạo hoặc thay đổi một phiên bản dữ liệu. Hai loại bằng chứng này bổ sung nhau, không thay cho bản ghi nghiệp vụ gốc hoặc quyết định tài chính đã duyệt.

### 7.2. Ma trận quyền đề xuất cho bài tập

| Vai trò giả lập | Được làm | Không được mặc định làm |
|---|---|---|
| Nhân sự xác nhận tại quầy được phân công | Gửi xác nhận cho phạm vi được giao; xem trạng thái và kết quả hành chính trong quyền | Tạo phạm vi mới chỉ để vượt cảnh báo trùng; đổi nội dung đã duyệt |
| Người kiểm soát nghiệp vụ | Xem lịch sử cần thiết; phân loại chờ xử lý; chuyển đề nghị điều chỉnh | Xóa kết quả cũ để làm hệ thống quên lần xác nhận trước |
| Nhân sự quản lý kho | Đối soát ghi nhận kho được phân quyền và kết quả nguồn | Tự thay đổi nghĩa vụ tài chính hoặc thông tin chuyên môn |
| Nhân sự viện phí | Đối soát khoản phải thu, khoản thu và chứng từ điều chỉnh trong quyền | Thực hiện thay quyền xác nhận của quầy chỉ vì một chứng từ chưa cập nhật |
| Người duyệt điều chỉnh | Duyệt quyết định thuộc thẩm quyền đã được cấu hình | Bỏ qua lưu vết hoặc cấp quyền ngoài phạm vi vai trò |
| Người kiểm tra nhật ký | Xem bằng chứng và quan hệ giữa các bản ghi theo quyền | Sửa bản ghi gốc hoặc thực hiện xác nhận thay người dùng |

Đây là phân tách quyền cho bài tập phân tích nghiệp vụ, không xác lập chức danh hoặc thẩm quyền chuyên môn ngoài thực tế.

[HL7 FHIR R4 Security](https://hl7.org/fhir/R4/security.html) phân biệt xác thực, quyết định quyền truy cập và nhật ký kiểm tra. Vì vậy, ma trận quyền của mô hình cần được chủ quy trình phê duyệt riêng, không suy ra quyền chỉ từ việc hệ thống có lưu một mã kết quả.

## 8. Sản phẩm mẫu: hồ sơ chống ghi nhận trùng đầu-cuối

### 8.1. Dữ kiện đầu vào

- Hồ sơ `DEMO-P-A`, lịch hẹn `DEMO-AP-A` và lượt khám `DEMO-V-A` là các đối tượng riêng biệt.
- Chỉ định `DEMO-O-A` là tham chiếu nguồn đã có trong dữ liệu giả lập; bài học không tạo hay đánh giá nội dung chuyên môn của chỉ định.
- Phạm vi hành chính được duyệt là `DEMO-SCOPE-A`, phiên bản `DEMO-VER-A`, thuộc đơn vị `DEMO-UNIT-A`.
- Nhân sự `DEMO-STAFF-A` có quyền xác nhận cho đúng phạm vi này.
- Ý định xác nhận là `DEMO-INTENT-A`; kết quả gốc sau khi được chấp nhận là `DEMO-ISSUE-A`.
- Hồ sơ viện phí `DEMO-BILL-A` giữ riêng phần trách nhiệm của từng bên, kèm trạng thái đối soát. Bài tập không đặt số tiền hoặc giả định quyền lợi đã được duyệt.

### 8.2. Chuỗi sự kiện hành chính mong đợi

| Sự kiện giả lập | Kết quả mong đợi |
|---|---|
| E-A: Nhận xác nhận hợp lệ cho phạm vi đã duyệt | Đăng ký công việc; sau khi đủ điều kiện chấp nhận, có kết quả gốc `DEMO-ISSUE-A` |
| E-B: Giao diện của cùng nhân sự gửi lại cùng ý định vì chưa thấy thông báo | Nếu công việc chưa xong, trả trạng thái đang xử lý; nếu đã xong, trả tham chiếu `DEMO-ISSUE-A` |
| E-C: Người có quyền mở lại cùng phạm vi qua màn hình khác | Thấy trạng thái hiện hành và kết quả cũ, không có bản ghi gốc khác |
| E-D: Có yêu cầu mang mã ý định khác nhưng vẫn trỏ tới `DEMO-SCOPE-A` đã ghi nhận | Quy tắc nghiệp vụ nhận diện công việc đã có kết quả; không chấp nhận thêm bản ghi xuất gốc |
| E-E: Cùng mã ý định nhưng nội dung không khớp phiên bản được duyệt | Ghi nhận xung đột, không sửa `DEMO-ISSUE-A` và không tạo thêm tác động |
| E-F: Một tham chiếu đối soát chưa hiển thị trạng thái cuối | Theo dõi sai lệch/chờ cập nhật trên tham chiếu liên quan, không tạo lại xác nhận xuất |

Kết luận của ca chính: có thể có nhiều lần tương tác và nhiều bản ghi nhật ký, nhưng chỉ một bản ghi xuất gốc được chấp nhận cho `DEMO-SCOPE-A`. Trách nhiệm chi trả của hồ sơ viện phí không thay đổi chỉ vì các sự kiện gửi lặp.

### 8.3. Các nhánh cần tách khỏi ca chính

**Nhánh chưa rõ kết quả:** nếu chưa đủ bằng chứng xác định `DEMO-ISSUE-A` đã được chấp nhận hay chưa, đánh dấu chờ kiểm tra. Không kết luận “chưa xuất” từ việc một màn hình chưa tìm thấy dữ liệu. Người có quyền theo dõi cùng công việc cho tới khi có kết luận có căn cứ.

**Nhánh hủy sau ghi nhận:** nếu có quyết định hủy hành chính được duyệt, giữ `DEMO-ISSUE-A` và liên kết sự kiện hủy. Một lần gửi cũ sau đó chỉ nhận trạng thái hiện hành theo quyền. Nếu liên quan khoản đã thu, việc hoàn tiền có chứng từ và quyết định riêng; yêu cầu lặp không tự tạo khoản hoàn.

**Nhánh công việc thay thế:** nếu quy trình có thẩm quyền thực sự duyệt `DEMO-SCOPE-B` thay thế phạm vi cũ, hệ thống lưu quan hệ thay thế và lý do. Việc xử lý phạm vi mới không xóa lịch sử của phạm vi cũ. Đổi mã ý định của `DEMO-SCOPE-A` không tạo ra `DEMO-SCOPE-B`.

**Nhánh hồ sơ được gộp:** nếu hai hồ sơ giả lập được gộp sau phê duyệt và có lưu vết, các tham chiếu công việc trước đó vẫn truy được về nguồn. Thay mã hồ sơ hiển thị không làm công việc đã ghi nhận trở thành công việc mới. Không tự gộp người bệnh dựa trên tên hoặc chỉ để giải quyết cảnh báo trùng.

### 8.4. Đầu ra hoàn chỉnh và điểm kết thúc ca chính

Bộ sản phẩm bàn giao gồm bảng sự kiện ở mục 8.2, hồ sơ kết luận dưới đây và bộ điều kiện chấp nhận ở mục 9. Để kết thúc ca chính, giả định người đối soát được phân quyền đã xác minh tham chiếu còn chờ tại E-F thuộc chính kết quả gốc và đã cập nhật trạng thái đối soát có căn cứ. Nếu chưa có bằng chứng đó thì ca chính chưa được đóng.

| Thành phần đầu ra | Giá trị hoặc điều kiện kết thúc trong ca chính |
|---|---|
| Công việc được bảo vệ | `DEMO-SCOPE-A`, phiên bản `DEMO-VER-A`, thuộc `DEMO-UNIT-A` |
| Quan hệ nguồn | Giữ riêng các tham chiếu `DEMO-P-A`, `DEMO-AP-A`, `DEMO-V-A`, `DEMO-O-A`; không dùng chúng thay mã phạm vi |
| Kết quả gốc | Duy nhất `DEMO-ISSUE-A` được chấp nhận cho phạm vi; các lần gửi hợp lệ liên quan được dẫn về kết quả này |
| Ghi nhận kho liên quan | Tham chiếu đối soát trỏ về `DEMO-ISSUE-A`; không có tác động kho bổ sung do E-B, E-C hoặc E-D |
| Hồ sơ viện phí | `DEMO-BILL-A` giữ nguyên phiên bản phân bổ trách nhiệm; không sinh thêm phải thu, khoản thu hay hoàn tiền do yêu cầu lặp |
| Xung đột E-E | Có lý do nội dung không khớp và đầu mối làm rõ; `DEMO-ISSUE-A` không bị sửa bởi yêu cầu đó |
| Sai lệch E-F | Có kết luận đối soát và người chịu trách nhiệm; trạng thái cuối dựa trên bằng chứng, không dựa vào một thông báo thành công |
| Bằng chứng bàn giao | Tra được quan hệ từ các lần tương tác tới công việc, kết quả, kết luận xung đột và đối soát theo quyền |

“Kết thúc ca chính” chỉ nói về việc xác minh yêu cầu lặp không tạo thêm tác động. Nó không có nghĩa bên bảo hiểm đã xác nhận quyền lợi hoặc mọi công nợ đã được thanh toán. Các trạng thái ấy vẫn giữ đúng dữ kiện của `DEMO-BILL-A`.

### 8.5. Vì sao chọn thiết kế này?

1. **Định danh theo phạm vi được duyệt:** giữ ranh giới công việc ổn định khi đổi màn hình hoặc mã ý định; đồng thời không chặn nhầm các chỉ định khác có phạm vi riêng trong cùng lượt.
2. **Tách kết quả gốc khỏi tương tác và đối soát:** nhiều nhật ký không đồng nghĩa nhiều lần ghi nhận xuất; một tham chiếu chờ cập nhật có đầu mối xử lý mà không tạo thêm tác động kho hoặc viện phí.
3. **Giữ phiên bản, lịch sử và quyền hiện hành:** người có thẩm quyền giải thích được yêu cầu nào bị xung đột, ai duyệt hủy hoặc thay thế, trong khi tài khoản không còn quyền không nhận chi tiết cũ.
4. **Đóng việc bằng bằng chứng:** trạng thái chưa rõ chỉ được kết luận sau kiểm tra có căn cứ; vì vậy nhánh ngoại lệ không bị “giải quyết” bằng một lần xác nhận mới hoặc bằng việc phân bổ lại nghĩa vụ cho người bệnh.

## 9. Bộ điều kiện chấp nhận ở mức nghiệp vụ

Các dòng dưới đây là tiêu chí cho bàn thảo và nghiệm thu bằng dữ liệu mô phỏng. Chúng không phải hướng dẫn thử lỗi, gây tải, khai thác điểm yếu hoặc thao tác trên hệ thống đang phục vụ thực tế.

| Mã | Điều kiện và sự kiện mô phỏng | Điều kiện đạt |
|---|---|---|
| AC-A | Cùng ý định, cùng phạm vi, nội dung khớp, công việc đang xử lý | Chỉ có công việc đang xử lý hiện tại; trả trạng thái theo quyền, không tạo công việc độc lập |
| AC-B | Cùng ý định sau khi kết quả gốc được chấp nhận | Trả đúng tham chiếu kết quả gốc và trạng thái hiện hành; không phát sinh tác động nghiệp vụ mới |
| AC-C | Mã ý định khác, cùng phạm vi đã có kết quả | Không có bản ghi xuất gốc thứ hai; người có quyền được dẫn tới kết quả hiện có |
| AC-D | Cùng mã ý định nhưng nội dung hành chính khác | Có kết luận xung đột và lý do; kết quả cũ không bị ghi đè |
| AC-E | Người thao tác không còn quyền xem kết quả cũ | Không lộ chi tiết ngoài quyền; kết quả cũ và quy tắc chống trùng vẫn được giữ |
| AC-F | Giao diện không nhận được phản hồi cuối | Hiển thị trạng thái chưa rõ/đang kiểm tra theo bằng chứng; không tự suy ra thất bại |
| AC-G | Kết quả nguồn đã chấp nhận nhưng tham chiếu đối soát còn chờ | Chỉ tạo công việc đối soát cần thiết; không thêm xác nhận xuất gốc, không thu thêm |
| AC-H | Yêu cầu cũ xuất hiện sau quyết định hủy hợp lệ | Trả trạng thái đã hủy theo quyền và giữ liên kết lịch sử; không tự khôi phục công việc |
| AC-I | Đề nghị công việc mới chỉ vì đổi quầy hoặc đổi người thao tác | Không được coi là phạm vi mới; giữ quy tắc chống trùng của phạm vi cũ |
| AC-J | Có phạm vi thay thế được duyệt độc lập | Xử lý theo quyền và trạng thái của phạm vi mới; giữ quan hệ với phạm vi cũ, không xóa dấu vết |
| AC-K | Hai chỉ định khác nhau trong cùng lượt có phạm vi được duyệt riêng | Không gộp chỉ vì cùng người bệnh hoặc cùng lượt; đánh giá theo từng phạm vi hợp lệ |
| AC-L | Hồ sơ người bệnh thay đổi mã hiển thị sau gộp có phê duyệt | Lịch sử và liên kết nguồn còn nguyên; không ghi nhận lại do đổi định danh hồ sơ |
| AC-M | Yêu cầu lặp liên quan hồ sơ viện phí còn chờ bên chi trả xác nhận | Không tự chuyển nghĩa vụ sang người bệnh hoặc tạo khoản thu/hoàn mới |
| AC-N | Người kiểm tra cần giải thích vì sao có nhiều lần tương tác | Phân biệt được các lần tương tác với một kết quả gốc và các sự kiện điều chỉnh hợp lệ |

Mỗi điều kiện cần có bằng chứng quan sát được: trạng thái công việc, tham chiếu kết quả, nhật ký quyết định và quan hệ với sổ đối soát. Chỉ ảnh chụp thông báo “thành công” chưa đủ chứng minh không có ghi nhận trùng.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả nghiệp vụ | Cách sửa yêu cầu |
|---|---|---|
| Chỉ ghi “không cho bấm hai lần” | Không giải quyết được việc mở lại hoặc nhận lại cùng yêu cầu | Mô tả bất biến theo phạm vi công việc và kết quả gốc |
| Cứ không thấy phản hồi là cho tạo mới | Trạng thái chưa rõ bị biến thành quyền ghi nhận lại | Bổ sung trạng thái chưa xác định kết quả và đầu mối xử lý |
| Chặn mọi công việc của cùng người bệnh | Chặn nhầm các công việc hợp lệ khác nhau | Phân biệt hồ sơ, lượt khám, chỉ định và phạm vi được duyệt |
| Tin rằng mã ý định mới luôn là công việc mới | Bỏ qua công việc đã ghi nhận ở kênh khác | Kiểm soát cả định danh lần gửi và phạm vi nghiệp vụ |
| Xóa bản ghi cũ khi hủy | Không còn căn cứ để nhận diện yêu cầu cũ | Giữ bản ghi gốc, lưu sự kiện điều chỉnh có liên kết |
| Dùng xác nhận xuất mới để sửa sai lệch kho/viện phí | Nhân đôi tác động và làm mất nguyên nhân sai lệch | Tách công việc đối soát khỏi xác nhận gốc |
| Trả nguyên nội dung kết quả cũ cho mọi tài khoản biết mã | Lộ thông tin ngoài phạm vi công việc | Kiểm tra quyền hiện hành trước khi hiển thị chi tiết |
| Coi chống trùng là quyết định chuyên môn | Phần mềm hành chính vượt phạm vi nhiệm vụ | Giới hạn ở chứng từ, quyền và trạng thái; chuyển quyết định chuyên môn tới quy trình có thẩm quyền |

## 10. Câu hỏi làm rõ với cơ sở trước khi chốt yêu cầu

1. Cơ sở định danh phạm vi xác nhận được duyệt bằng gì, ai có quyền tạo hoặc thay đổi phạm vi?
2. Điều kiện nào đủ bằng chứng để nói “đã ghi nhận”, “chưa ghi nhận” và “chưa xác định được kết quả”?
3. Khi nội dung cùng ý định không khớp, ai được làm rõ và quyết định được lưu ở đâu?
4. Bản ghi kho và hồ sơ viện phí liên kết với kết quả gốc thế nào; ai sở hữu việc xử lý sai lệch?
5. Sau hủy hoặc điều chỉnh, ai có quyền duyệt công việc thay thế và cách truy về nguồn ra sao?
6. Khi gộp hồ sơ người bệnh đã được phê duyệt, liên kết công việc cũ được bảo toàn như thế nào?
7. Vai trò nào chỉ được xem trạng thái, vai trò nào được xem chi tiết và vai trò nào được duyệt điều chỉnh?
8. Trong mô hình tài chính, đâu là trách nhiệm dự kiến, đâu là trách nhiệm đã xác nhận và đâu là khoản đã thu?

Câu trả lời phải thành quy tắc rõ ràng và được chủ quy trình chấp thuận. Không tự dùng thiết lập của bài học thay cho quy định vận hành của một cơ sở thực tế.

## Bài thực hành

Năm bài độc lập dưới đây chỉ sử dụng bảng dữ liệu và bản mô tả giả lập. Không gửi yêu cầu, thử lỗi hoặc thao tác trên hệ thống thực tế; không bổ sung dữ liệu người bệnh thật hay nội dung chuyên môn.

1. **Nhận diện các lớp định danh.** Đầu vào: hồ sơ `BT1-P`, lịch hẹn `BT1-AP`, lượt khám `BT1-V`, chỉ định `BT1-O`, phạm vi đã duyệt `BT1-S`, ý định `BT1-I`, ba lần tương tác `BT1-T1`–`BT1-T3`; kết quả `BT1-R` đã được chấp nhận. Các lần tương tác đều liên quan cùng phạm vi và nội dung khớp. Đầu ra: bảng phân loại các mã; số kết quả gốc hợp lệ; hai tiêu chí quan sát cho việc không nhân đôi ghi nhận kho và viện phí.
2. **Kết quả chưa xác định.** Đầu vào: `BT2-S` đã có công việc với ý định `BT2-I`, nhưng màn hình chưa nhận phản hồi cuối; chưa có bằng chứng khẳng định đã ghi nhận hoặc bị từ chối trước ghi nhận. Một nhân sự được phân quyền đang tiếp nhận kiểm tra. Đầu ra: trạng thái cần hiển thị, một thông điệp cho quầy, ít nhất ba bằng chứng cần làm rõ và điều kiện để đóng công việc kiểm tra.
3. **Giữ tách biệt công việc hợp lệ và xung đột.** Đầu vào: trong cùng lượt `BT3-V` có hai phạm vi được duyệt độc lập `BT3-S1` và `BT3-S2`. `BT3-S1` đã có kết quả `BT3-R1`; `BT3-S2` chưa có công việc. Nhân sự có quyền nhận ba dòng dữ liệu mô phỏng: (A) ý định mới vẫn thuộc `BT3-S1`; (B) cùng ý định cũ của S1 nhưng phiên bản không khớp; (C) ý định hợp lệ cho `BT3-S2` với phiên bản khớp. Đầu ra: bảng quyết định cho A/B/C, lý do và bằng chứng cần lưu, không thực hiện xác nhận thật.
4. **Hủy, thay thế và nghĩa vụ chi trả.** Đầu vào: `BT4-R` của phạm vi `BT4-S` đã có quyết định hủy được duyệt `BT4-C`; hồ sơ viện phí `BT4-B` có khoản thu cũ và phần bên chi trả còn chờ xác nhận, chưa có quyết định hoàn tiền. Một yêu cầu cũ xuất hiện lại. Đồng thời có đề nghị thay thế `BT4-SN` nhưng chưa được duyệt. Đầu ra: sơ đồ quan hệ bằng lời giữa bản ghi gốc, quyết định hủy, viện phí và đề nghị thay thế; ba điều kiện chấp nhận cho trạng thái, hoàn tiền và nghĩa vụ của từng bên; nêu thẩm quyền còn thiếu.
5. **Tổng hợp bằng chứng sau gộp hồ sơ và thay đổi quyền.** Đầu vào: `BT5-P1` và `BT5-P2` đã được người có thẩm quyền gộp, có quyết định và lưu vết; kết quả `BT5-R` vẫn thuộc phạm vi cũ `BT5-S`. Nhân sự tại quầy từng xử lý nhưng hiện đã bị thu hồi quyền xem chi tiết. Người kiểm tra nhật ký có quyền xem các tham chiếu cần thiết; sổ đối soát còn một dòng chờ liên quan `BT5-R`. Đầu ra: bảng hai vai trò được xem gì/được chuyển việc gì; bốn tiêu chí nghiệm thu phủ lịch sử gộp, chống trùng, riêng tư và đóng đối soát.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** P là hồ sơ, AP là lịch hẹn, V là lượt khám, O là chỉ định, S là phạm vi công việc, I là ý định, T1–T3 là các lần tương tác, R là kết quả gốc. Chỉ có **một** kết quả gốc được chấp nhận cho S, vì số tương tác không làm thay đổi phạm vi đã duyệt. Tiêu chí quan sát: mọi ghi nhận kho liên quan truy về R và không có tác động kho thêm do T2/T3; hồ sơ viện phí không có thêm phải thu, thu hoặc hoàn do các tương tác đó. Số nhật ký có thể tăng để giải thích lịch sử.
2. **Bài 2:** hiển thị “Chưa xác định kết quả”, không tự kết luận chưa ghi nhận. Thông điệp: “Công việc BT2-S đang được kiểm tra; theo dõi trạng thái hiện có.” Cần làm rõ bằng chứng tiếp nhận ý định I, trạng thái/kết quả nguồn gắn S, quan hệ với ghi nhận kho và viện phí liên quan, cùng kết luận của người có thẩm quyền. Chỉ đóng việc khi có kết luận dựa trên bằng chứng và các tham chiếu cần thiết đã được xử lý hoặc bàn giao rõ; thiếu phản hồi đơn lẻ không đủ chứng minh thất bại.
3. **Bài 3:** A dẫn về R1 theo quyền, không có kết quả gốc mới, vì mã ý định mới không tạo phạm vi mới. B là xung đột phiên bản, cần lưu lý do và chuyển đầu mối làm rõ, không sửa R1. C được xem xét tiếp nhận theo quyền và điều kiện của S2 vì đây là phạm vi được duyệt độc lập, không chặn chỉ do cùng lượt V. Bằng chứng phải phân biệt phiên bản/phạm vi của từng dòng và quyết định tương ứng.
4. **Bài 4:** giữ quan hệ S → R → C; R tiếp tục liên kết B, còn SN là đề nghị thay thế liên quan S và chưa đủ điều kiện xử lý như công việc đã được duyệt. Ba tiêu chí: khi yêu cầu cũ trở lại thì trả trạng thái đã hủy theo quyền, không khôi phục R; khi chưa có quyết định hoàn thì không sinh khoản hoàn tự động; khi bên chi trả còn chờ thì không chuyển phần đó sang người bệnh hay cơ sở do thao tác lặp, đồng thời giữ khoản đã thu trong lịch sử B. Cần người duyệt thay thế và người có thẩm quyền duyệt xử lý tài chính theo quy trình. Quyết định hủy không thay thế các phê duyệt này.
5. **Bài 5:** quầy không được xem lại chi tiết chỉ vì từng xử lý; chỉ nhận thông báo trong phạm vi còn được phép và chuyển yêu cầu tới đầu mối có thẩm quyền. Người kiểm tra xem tham chiếu, quyết định gộp và nhật ký trong quyền, chuyển dòng chờ tới chủ đối soát; không mặc nhiên được sửa gốc hoặc xác nhận thay. Bốn tiêu chí: truy được P1/P2 qua quyết định gộp tới S/R; đổi mã hồ sơ không làm phát sinh kết quả gốc mới; tài khoản quầy không thấy chi tiết ngoài quyền hiện hành; dòng chờ chỉ được đóng với kết luận và bằng chứng liên kết R, không bằng xác nhận xuất bổ sung. Các tiêu chí giữ riêng trách nhiệm của từng vai trò.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng số dòng nhật ký để kết luận có bao nhiêu bản ghi xuất gốc?
2. Một thông báo lần đầu là “đang xử lý”, lần sau là “đã ghi nhận”. Điều này có tự mâu thuẫn với tính lũy đẳng không?
3. “Từ chối trước ghi nhận” khác “chưa xác định kết quả” ở bằng chứng nào?
4. Tại sao có quyền xác nhận không tự động đồng nghĩa có quyền duyệt hoàn tiền hoặc điều chỉnh?
5. Tách AuditEvent và Provenance giúp người phân tích trả lời hai nhóm câu hỏi nào?
6. Điều gì sai nếu coi “đã đối soát yêu cầu lặp” đồng nghĩa “bên bảo hiểm đã xác nhận và thanh toán xong”?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Nhật ký ghi các lần tương tác, tra cứu và quyết định; nhiều dòng có thể cùng trỏ về một kết quả gốc. Cần kiểm tra quan hệ với phạm vi được duyệt và kết quả được chấp nhận, không đếm sự kiện giao diện thay cho nghiệp vụ.
2. Không. Trạng thái công việc có thể tiến triển giữa hai lần tương tác; điều phải giữ là cùng kết quả nghiệp vụ, không có tác động trùng. Tính lũy đẳng không đòi câu trả lời ở mọi thời điểm giống hệt nhau.
3. Từ chối trước ghi nhận cần bằng chứng không chấp nhận yêu cầu và chưa có tác động; chưa xác định kết quả là chưa đủ bằng chứng để kết luận theo hướng nào. Phân biệt này ngăn việc coi sự im lặng của màn hình là quyền tạo xác nhận mới.
4. Các quyền có mục đích và trách nhiệm khác nhau. Cần quyết định theo ma trận đã được phê duyệt để người thực hiện xác nhận không tự quyết thay đổi tài chính hoặc lịch sử, và mỗi quyết định có người chịu trách nhiệm.
5. AuditEvent hỗ trợ câu hỏi sự kiện/truy cập nào đã diễn ra và kết quả ra sao; Provenance hỗ trợ câu hỏi phiên bản dữ liệu hình thành hoặc thay đổi từ đâu, do ai/hoạt động nào. Cả hai là bằng chứng liên quan, không tự thay thế quyết định chấp nhận nghiệp vụ.
6. Đây là hai kết luận khác nhau. Đối soát yêu cầu lặp xác minh không nhân đôi tác động; quyền lợi, nghĩa vụ và khoản tiền đã nhận có trạng thái riêng trong hồ sơ viện phí. Đồng nhất chúng sẽ làm báo cáo sai công nợ hoặc phân bổ sai phần từng bên chịu.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phạm vi được duyệt có định danh và phiên bản rõ ràng; hồ sơ, lịch hẹn, lượt khám, chỉ định và kết quả không bị dùng thay nhau.
- [ ] Các lần tương tác và mã ý định được liên kết tới công việc hiện có; đổi mã ý định không tự tạo phạm vi mới.
- [ ] Với cùng phạm vi đã được chấp nhận, bộ dữ liệu mô phỏng chỉ có một kết quả gốc; những lần trả lại kết quả không tạo thêm tác động kho hoặc viện phí.
- [ ] Trạng thái đang xử lý, chưa xác định kết quả và từ chối trước ghi nhận có bằng chứng cùng thông điệp phân biệt được.
- [ ] Yêu cầu có nội dung/phiên bản không khớp có kết luận xung đột, không ghi đè kết quả cũ.
- [ ] Quyền hiện hành được kiểm tra khi xem kết quả cũ; tài khoản mất quyền không nhận chi tiết ngoài phạm vi.
- [ ] Sổ đối soát còn chờ có chủ xử lý và tiêu chí đóng dựa trên bằng chứng; không giải quyết bằng bản ghi xuất gốc khác.
- [ ] Hồ sơ viện phí giữ riêng phải thu, đã thu và phần từng bên chịu; yêu cầu lặp không tự tạo thu/hoàn hay chuyển nghĩa vụ đang chờ sang bên khác.
- [ ] Hủy, điều chỉnh và thay thế giữ liên kết bản ghi gốc, quyết định có thẩm quyền và lịch sử; yêu cầu cũ không làm khôi phục công việc đã hủy.
- [ ] Sau gộp hồ sơ có phê duyệt, các tham chiếu cũ vẫn truy về công việc đã ghi nhận; không phát sinh công việc mới chỉ do đổi mã hiển thị.
- [ ] Bằng chứng cho ca chính có trạng thái, tham chiếu kết quả, kết luận xung đột và đối soát; không chỉ có ảnh thông báo thành công.
- [ ] Tất cả bài tập dùng dữ liệu giả lập, không chứa tên thuốc, thông số sử dụng, phương pháp chuyên môn hoặc hướng dẫn cấp phát thực tế.

## Tổng kết

**Điểm chốt:** chống ghi nhận xuất hai lần là bảo toàn một kết quả nghiệp vụ có thể giải thích và đối soát cho mỗi phạm vi được duyệt. Giao diện giúp người dùng theo dõi; định danh đúng, quyền hiện hành, trạng thái rõ ràng và lịch sử điều chỉnh mới giữ được quy tắc khi yêu cầu xuất hiện lặp.

## Tài liệu tham khảo

Các tài liệu dưới đây được dùng cho khái niệm và mô hình bằng chứng. Quy tắc theo phạm vi, ma trận quyền và trách nhiệm chi trả trong bài là thiết kế giả lập cần được cơ sở phê duyệt khi phân tích một hệ thống cụ thể, không phải yêu cầu pháp lý hoặc cam kết tuân thủ chuẩn.

1. [IETF/RFC Editor — RFC 9110, mục 9.2.2: Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2). Tra cứu sự khác biệt giữa tác động dự kiến của yêu cầu lặp, phản hồi và nhật ký; không dùng ngữ nghĩa giao thức thay cho bất biến nghiệp vụ liên sổ.
2. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra cứu bằng chứng sự kiện, chủ thể và kết quả hoạt động; phân biệt nhiều bản ghi kiểm tra với một kết quả nghiệp vụ gốc.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html). Tra cứu quan hệ nguồn gốc, hoạt động và phiên bản dữ liệu để mô tả lịch sử thay đổi có thể truy nguyên.
4. [HL7 FHIR R4 — Security](https://hl7.org/fhir/R4/security.html). Tra cứu sự phân biệt giữa xác thực, quyết định truy cập và audit khi làm rõ quyền xem lại kết quả và quyền xử lý sai lệch.
