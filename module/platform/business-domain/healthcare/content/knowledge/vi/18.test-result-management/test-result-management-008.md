# Thông báo kết quả sẵn sàng mà không để lộ nội dung nhạy cảm

> **Trọng tâm:** chỉ gửi tín hiệu tối thiểu cho đúng người, đúng kênh và đúng đích đã được xác minh; nội dung kết quả chỉ được xem trong ngữ cảnh truy cập có kiểm tra quyền riêng. **Nguyên tắc cốt lõi:** sự kiện phát hành phải gắn đúng phiên bản, còn mỗi lần gửi và mỗi lần truy cập đều cần xét điều kiện hiện hành; bằng chứng giao tin không chứng minh người nhận đã xem hoặc hiểu kết quả.

## Mục tiêu học tập

Sau khi học, người học có thể:

- Phân biệt phát hành kết quả, tạo yêu cầu thông báo, gửi thông báo, ghi nhận giao nhận và truy cập có quyền.
- Lập bảng quyết định gửi hoặc dừng dựa trên quyền, lựa chọn kênh, xác minh đích và trạng thái phiên bản nguồn.
- Chọn dữ liệu tối thiểu cho phần hiển thị ngoài ứng dụng và phần chỉ được xem sau khi xác thực.
- Mô tả xử lý sự kiện lặp, bản sửa, thu hồi quyền và thu hồi kết quả mà không xóa lịch sử.
- Viết tiêu chí nghiệm thu không đánh đồng “đã giao tin” với “người bệnh đã đọc kết quả”.

## 1. Thông báo là lời mời truy cập, không phải bản kết quả

Một kết quả đã được lưu vào hệ thống chưa có nghĩa là được phép phát hành cho người bệnh. Một kết quả đã được phát hành cũng không có nghĩa là được gửi nguyên nội dung qua mọi kênh liên lạc.

Bài này thuộc phạm vi vận hành dữ liệu y tế: nối hồ sơ, lịch hẹn, lượt phục vụ, chỉ định và kết quả với một quy trình thông báo có quyền, có ngoại lệ và có lưu vết. Các kỹ thuật BA nền tảng đã có trong BUSINESS_ANALYSIS; ở đây tập trung vào các quyết định nghiệp vụ riêng của việc thông báo kết quả.

Toàn bộ mã, tổ chức, người nhận, chính sách và sự kiện bên dưới là giả lập. Bài không yêu cầu nhắn tin thực, không cung cấp địa chỉ liên hệ, đường dẫn truy cập hoặc mã xác thực dùng được. Không dùng bài này để quyết định chẩn đoán, điều trị hay mức độ khẩn cấp lâm sàng.

## 2. Các đối tượng nghiệp vụ không được gộp làm một

| Đối tượng | Câu hỏi nó trả lời | Không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Kết quả thuộc chủ thể dữ liệu nào? | Số liên lạc trong hồ sơ luôn thuộc người được phép nhận |
| Lượt phục vụ và chỉ định | Kết quả gắn với hoạt động nào? | Mọi người có quyền xem lịch hẹn đều được xem kết quả |
| Kết quả và phiên bản | Tài liệu nào, bản nào, trạng thái gì? | Bản vừa nhập là bản được phát hành |
| Quyết định phát hành | Ai cho phép cung cấp bản nào, cho nhóm người nhận nào? | Có thể bỏ qua kiểm tra quyền của từng người nhận |
| Hồ sơ quyền và lựa chọn liên lạc | Ai được thông báo, qua kênh nào, trong phạm vi nào? | Đồng ý nhận SMS là đồng ý nhận nội dung kết quả qua SMS |
| Điểm đến liên lạc | Đích nào đang được liên kết và xác minh? | Xác minh khả năng nhận tại một đích chứng minh đầy đủ thẩm quyền đối với kết quả |
| Yêu cầu thông báo | Cần thực hiện việc thông báo nào? | Thông báo đã được gửi |
| Lần gửi và bằng chứng giao nhận | Đã thử gửi gì, kết quả vận chuyển ra sao? | Người có thẩm quyền đã đăng nhập hoặc đã hiểu kết quả |
| Nhật ký kiểm toán | Ai quyết định gì, khi nào, theo căn cứ nào? | Được sao chép toàn bộ nội dung nhạy cảm vào log |

Tài nguyên DiagnosticReport của HL7 FHIR R4 mô tả báo cáo, quan hệ với chỉ định và các thành phần kết quả; trạng thái báo cáo có các mức như registered, partial, preliminary và final. Đây là cơ sở tham khảo để không coi mọi dữ liệu nhận được đều là một báo cáo hoàn chỉnh. Quyết định “được phát hành cho người nhận này” vẫn cần quy tắc của đơn vị, không tự xuất hiện chỉ vì trạng thái là final. [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html)

Trong mô hình bài học, **phiên bản nội dung** và **quyết định phát hành** là hai thông tin riêng. Cùng một bản nội dung có thể chưa được phát hành hoặc bị ngừng cung cấp. Một bản sửa mới không tự kế thừa toàn bộ quyết định phát hành của bản cũ.

## 3. Xác định đúng sự kiện làm nguồn thông báo

### 3.1. Sự kiện đủ điều kiện

Quy trình giả lập chỉ xét thông báo khi nhận sự kiện nghiệp vụ: **bản kết quả đã được người có thẩm quyền cho phép cung cấp**. Sự kiện phải truy ngược được về hồ sơ nguồn, phiên bản nội dung và quyết định phát hành.

Các trường nghiệp vụ tối thiểu ở phía xử lý nội bộ gồm:

| Nhóm | Dữ liệu cần có | Lý do |
|---|---|---|
| Nguồn | Mã sự kiện, hệ thống phát, loại sự kiện | Phân biệt bản tin lặp với quyết định mới |
| Chủ thể | Tham chiếu hồ sơ đã xác định; lượt và chỉ định liên quan | Tránh nhầm người, nhầm lượt |
| Phiên bản | Mã kết quả, mã phiên bản, quan hệ thay thế nếu có | Không thông báo nhầm bản cũ |
| Phát hành | Mã quyết định, chủ thể phê duyệt, thời điểm có hiệu lực | Chứng minh vì sao được xét gửi |
| Trình tự | Thời điểm sự kiện xảy ra, thời điểm tiếp nhận, dấu thứ tự của nguồn nếu có | Nhận biết bản tin đến muộn |
| Phạm vi | Loại đối tượng nhận được phép xét, chính sách áp dụng | Không mở rộng người nhận từ một sự kiện chung |

Đây là dữ liệu điều phối bên trong, **không phải danh sách trường được chuyển hết cho nhà cung cấp kênh thông báo**. Việc chọn đích, khuôn thông báo và dữ liệu bên ngoài là một bước quyết định riêng.

### 3.2. Các tín hiệu không đủ để tự gửi

Không tự gửi thông báo “kết quả sẵn sàng” khi chỉ có một trong các tín hiệu sau:

- Có tệp mới hoặc một dòng dữ liệu mới.
- Công việc nhập liệu đã hoàn tất nhưng chưa có quyết định phát hành.
- Chỉ định đã có trạng thái hoàn thành trong một hệ thống khác.
- Nhà cung cấp ngoài thông báo đã chuyển dữ liệu, nhưng chưa xác định được đúng hồ sơ và phiên bản.
- Một kết quả trước đây từng được phát hành, trong khi bản đang xét đã bị thu hồi.
- Lượt phục vụ đã thanh toán. Thanh toán và phát hành kết quả không phải một trạng thái duy nhất.

Nếu thiếu liên kết hoặc nguồn mâu thuẫn, đưa yêu cầu vào hàng chờ nghiệp vụ để xác minh. Không “đoán bản mới nhất” theo giờ nhận bản tin; bản tin đến sau có thể mô tả một trạng thái cũ.

### 3.3. Sơ đồ luồng nghiệp vụ

```mermaid
flowchart TD
    A["Sự kiện phát hành từ nguồn có thẩm quyền"] --> B["Đối chiếu hồ sơ, phiên bản và quyết định hiện hành"]
    B --> C{"Nguồn rõ và bản còn được cung cấp?"}
    C -- Không --> H["Giữ hoặc dừng, ghi lý do"]
    C -- Có --> D{"Người nhận có quyền và kênh, đích hợp lệ?"}
    D -- Không --> H
    D -- Có --> E["Chọn mẫu tối thiểu, kiểm tra lặp"]
    E --> F{"Kiểm tra lại ngay trước lần gửi"}
    F -- Không đạt --> H
    F -- Đạt --> G["Ghi lần gửi và bằng chứng giao nhận"]
    G --> I["Người nhận tự mở ứng dụng hoặc cổng quen thuộc"]
    I --> J["Xác thực và kiểm tra quyền hiện tại"]
    J --> K["Hiển thị bản hiện hành được phép xem hoặc thông báo không khả dụng"]
```

Sơ đồ không có bước tự mở khóa quyền khi gửi thành công. Việc truy cập là một quyết định mới, dựa trên quyền và trạng thái kết quả ở thời điểm mở.

## 4. Quyền nhận, lựa chọn kênh và xác minh đích là ba điều kiện khác nhau

### 4.1. Ba lớp quyết định

**Lớp 1 — Thẩm quyền đối với dữ liệu.** Người này có được biết sự tồn tại của cập nhật và có được truy cập kết quả trong phạm vi đang xét không? Vai trò chăm sóc lịch hẹn, thanh toán hộ hay liên hệ khẩn cấp không mặc nhiên tạo quyền xem kết quả.

**Lớp 2 — Lựa chọn liên lạc.** Người đó đã chọn hoặc được áp dụng kênh nào theo chính sách hợp lệ? Có hạn chế về loại thông báo, khoảng thời gian hoặc thiết bị dùng chung không? Lựa chọn nhận thông báo không phải bản sao của quyền truy cập.

**Lớp 3 — Đích hiện hành.** Địa chỉ hoặc thiết bị nào đã được xác minh và đang liên kết với người nhận này? Có báo mất thiết bị, đổi đích, tranh chấp chủ sở hữu hoặc cần xác minh lại không?

Ba lớp phải cùng đạt. Không dùng kết quả của lớp này để thay thế lớp khác. Đặc biệt, một điểm đến nhận được mã xác minh chỉ chứng minh được phần kiểm soát điểm đến theo quy trình đã dùng; quyền đại diện đối với hồ sơ phải có căn cứ riêng.

FHIR R4 Consent cung cấp cách biểu diễn lựa chọn cho phép hoặc từ chối theo chủ thể, hành động, mục đích và thời hạn. Tài nguyên này không tự thực thi các lựa chọn đó. Trong bài, hồ sơ quyền được dùng làm đầu vào cho quyết định nghiệp vụ; có bản ghi Consent không đồng nghĩa hệ thống đã kiểm tra quyền đúng. [HL7 FHIR R4: Consent](https://hl7.org/fhir/R4/consent.html)

### 4.2. Bảng vai trò giả lập

| Vai trò | Việc được làm trong tình huống | Ranh giới |
|---|---|---|
| Người bệnh với tài khoản đã xác minh | Nhận tín hiệu tối thiểu qua kênh đã chọn; truy cập phần được cấp quyền sau xác thực | Không chỉ dựa vào việc sở hữu điện thoại để mở hồ sơ |
| Người đại diện có căn cứ còn hiệu lực | Chỉ nhận và xem trong phạm vi đại diện được ghi nhận | Không kế thừa quyền cho mọi kết quả hoặc mọi giai đoạn |
| Nhân viên hỗ trợ liên lạc | Xem đích đã che, trạng thái xác minh, lựa chọn kênh và lý do dừng phù hợp chức trách | Không đọc kết quả để viết lại tin nhắn |
| Người có thẩm quyền phát hành | Ghi nhận phát hành, sửa hoặc ngừng cung cấp theo trách nhiệm được giao | Không tự sửa lựa chọn liên lạc của người bệnh |
| Nhân sự kiểm toán được cấp quyền | Tra cứu chuỗi quyết định và bằng chứng theo nhiệm vụ | Không xuất toàn bộ log cho người không liên quan |
| Nhà cung cấp kênh | Nhận đúng phần dữ liệu cần cho việc chuyển tín hiệu được phép | Không nhận toàn bộ hồ sơ hoặc bản kết quả chỉ vì làm dịch vụ gửi tin |

Tình huống này không áp đặt một loại căn cứ pháp lý duy nhất cho mọi thông báo. Đơn vị triển khai phải xác định căn cứ, phạm vi đại diện và chính sách phù hợp bối cảnh pháp lý của mình. Không tự biến thiếu một lựa chọn kênh thành kết luận chung rằng người bệnh mất quyền nhận kết quả qua mọi phương thức.

### 4.3. Khi đổi kênh hoặc đích

Một số điện thoại từng dùng cho lịch hẹn không được tự động trở thành đích nhận thông báo kết quả. Người thân trả lời được cuộc gọi cũng không tự có quyền nghe nội dung. Địa chỉ dùng chung của gia đình hoặc cơ quan cần được đánh giá theo lựa chọn đã xác nhận, không coi là “riêng tư” chỉ vì có trong hồ sơ.

Khi có thay đổi đích:

1. Giữ lịch sử đích cũ và thời điểm ngừng dùng, không sửa ngược bằng chứng lần gửi trước.
2. Tạm dừng các yêu cầu đang chờ dùng đích cũ.
3. Xác minh liên kết đích mới theo quy trình được phê duyệt.
4. Kiểm tra lại quyền và lựa chọn kênh trước khi tạo hoặc tiếp tục một lần gửi.
5. Không gửi đồng thời sang đích cũ “cho chắc”, không chuyển sang người liên hệ dự phòng khi chưa có quyền tương ứng.

Quy trình xác minh cụ thể nằm ngoài bài. Không thử gửi thử tới đích thật để kiểm tra bài tập.

## 5. Nội dung tối thiểu và rủi ro ở phần xem trước

### 5.1. Xem trước cũng là một lần tiết lộ

Tiêu đề email, dòng đầu SMS, tên người gửi, ảnh đại diện, tên ứng dụng, nhãn nhóm thông báo, thông báo trên màn hình khóa, đồng hồ đeo tay và lịch sử thông báo đều có thể làm lộ bối cảnh. Vì vậy, bỏ tệp đính kèm nhưng giữ nguyên tên xét nghiệm trong tiêu đề vẫn chưa giải quyết được vấn đề.

Trong ca giả lập, người bệnh chọn một mẫu chung không nêu tên bệnh viện chuyên khoa, loại kết quả hay danh tính. Mẫu này chỉ được dùng qua kênh và đích đã được đánh giá phù hợp. Ngay cả câu “có cập nhật” và danh tính bên gửi cũng có thể để lộ mối quan hệ với một dịch vụ; không gọi mẫu này là bảo đảm không rò rỉ tuyệt đối.

**Mẫu giả lập dùng chung cho phần ngoài ứng dụng:**

> Có cập nhật trong tài khoản của bạn. Hãy mở ứng dụng hoặc cổng thông tin bạn thường sử dụng để xem.

Mẫu không chứa đường dẫn. Không yêu cầu người nhận gửi lại thông tin định danh, ảnh giấy tờ, mật khẩu hoặc mã xác thực để xem cập nhật.

| Thành phần | Ngoài ứng dụng hoặc trước xác thực trong ca này | Sau xác thực và kiểm tra quyền |
|---|---|---|
| Nội dung | Một tín hiệu chung theo mẫu đã duyệt | Thông tin được phép xem theo hồ sơ và phiên bản hiện hành |
| Định danh | Không tên, ngày sinh, mã hồ sơ hoặc số chỉ định | Chỉ phần định danh cần để người có quyền phân biệt hồ sơ |
| Dữ liệu chuyên môn | Không tên xét nghiệm, chỉ số, nhận xét, kết luận, tệp ảnh | Hiển thị theo quyền và chính sách phát hành; bài không diễn giải |
| Tham chiếu nội bộ | Không đưa mã sự kiện hay mã kết quả vào câu gửi | Dùng nội bộ để điều phối và truy vết |
| Tài chính | Không số tiền, tình trạng nợ hoặc bảo hiểm | Xem ở chức năng tài chính có quyền riêng nếu cần |
| Trạng thái bản sửa | Không mô tả lỗi hay nội dung đã sửa | Cho biết bản nào còn được cung cấp và quan hệ thay thế phù hợp quyền |
| Liên kết, tệp đính kèm | Không có trong mẫu giả lập | Không dùng tài liệu bài học để tạo đường dẫn hay thông tin truy cập thực |

Không xây thông báo bằng cách lấy dòng đầu của báo cáo, tên tệp hoặc đoạn tóm tắt tự động. Các trường tưởng là kỹ thuật có thể chứa tên người bệnh hoặc tên dịch vụ nhạy cảm.

### 5.2. Không biến kênh hỗ trợ thành kênh trả kết quả

Nếu người nhận phản hồi “kết quả của tôi là gì?”, nhân viên hỗ trợ không chép nội dung vào cuộc hội thoại ngoài ứng dụng. Họ chỉ hướng dẫn sử dụng phương thức truy cập đã được đơn vị phê duyệt và xử lý vướng mắc xác minh theo đúng chức trách.

Không đưa thông tin diễn giải như “bình thường”, “không đáng lo”, “cần xử lý ngay” vào mẫu sẵn sàng. Quy trình này không phải cơ chế chuyển tin khẩn lâm sàng. Nếu một đơn vị có quy trình chuyên môn riêng, việc vận hành quy trình đó do người có thẩm quyền đảm nhận, không được thay bằng thông báo chung trong bài.

## 6. Vòng đời thông báo và bằng chứng không được đánh tráo

Các tên trạng thái trong phần này là **nhãn nghiệp vụ giả lập**, không phải bảng mã bắt buộc của FHIR.

| Trạng thái | Ý nghĩa | Bằng chứng cần giữ |
|---|---|---|
| Chờ kiểm tra | Đã nhận sự kiện, chưa quyết định gửi | Mã nguồn và phiên bản đang xét |
| Tạm giữ | Thiếu căn cứ, thiếu xác minh hoặc có mâu thuẫn | Mã lý do, người phụ trách xử lý tiếp |
| Đủ điều kiện | Các điều kiện hiện tại đều đạt | Bản tham chiếu quyền, đích và chính sách tại thời điểm xét |
| Đang gửi | Đã tạo một lần gửi được phép | Mã lần gửi liên kết yêu cầu |
| Đã được kênh tiếp nhận | Kênh xác nhận nhận yêu cầu | Loại xác nhận và thời điểm, không gán thành đã đọc |
| Đã giao theo bằng chứng kênh | Có bằng chứng giao với phạm vi xác định | Nguồn và ý nghĩa chính xác của bằng chứng |
| Chưa rõ kết quả giao | Chưa có bằng chứng kết luận | Lý do chưa rõ và công việc đối soát |
| Gửi thất bại | Có bằng chứng không giao được | Lý do đã chuẩn hóa; quyết định thử lại hay dừng |
| Dừng | Không được tiếp tục yêu cầu này | Thu hồi quyền, bản nguồn ngừng cung cấp hoặc lý do khác |
| Truy cập có quyền được ghi nhận | Có sự kiện truy cập độc lập | Ai truy cập, bản nào, thời điểm, kết quả kiểm tra quyền |

FHIR R4 Communication dùng để ghi nhận một hoạt động trao đổi thông tin và có thông tin người nhận, kênh, thời điểm gửi hoặc nhận. Nó không phải chính cơ chế vận chuyển và không thay thế nhật ký kiểm toán cho mọi hành vi tiết lộ. Mô hình nghiệp vụ cần làm rõ bằng chứng nào được ánh xạ vào từng trường, thay vì dùng một nhãn completed để kết luận người bệnh đã đọc kết quả. [HL7 FHIR R4: Communication](https://hl7.org/fhir/R4/communication.html)

### 6.1. Thử lại và sự kiện lặp

Đối với mỗi quyết định thông báo, ca giả lập dùng một định danh nghiệp vụ liên kết: chủ thể, người nhận có quyền, phiên bản phát hành, loại thông báo và phạm vi chính sách. Khi nhận lặp cùng sự kiện, hệ thống ghi nhận lần nhận lặp nhưng không tạo một nghĩa vụ thông báo độc lập.

Cần phân biệt:

- **Sự kiện lặp:** cùng quyết định nguồn được gửi lại. Không tự tạo tin mới.
- **Thử lại cùng yêu cầu:** một lần gửi mới cho yêu cầu chưa kết thúc, theo điều kiện đã duyệt; phải kiểm tra lại quyền và đích.
- **Nhắc lại có chủ đích:** hành động nghiệp vụ riêng, cần chính sách về điều kiện và giới hạn. Không tự phát sinh chỉ vì chưa thấy sự kiện truy cập.
- **Phát hành bản mới:** quyết định nguồn mới, liên kết bản cũ; không bị loại nhầm là lặp chỉ vì cùng mã kết quả.

Ca giả lập không cho phép tự gửi lại khi trạng thái giao chưa rõ. Bộ phận vận hành phải đối soát trước; nếu chưa thể kết luận thì giữ nguyên “chưa rõ”, không ép thành thất bại để mở đường gửi tiếp. Nếu một lần thử lại được cho phép sau đối soát, bằng chứng cũ vẫn còn nguyên và số lần gửi tăng đúng thực tế. Không hứa khả năng loại bỏ mọi tin trùng ở hạ tầng bên ngoài.

### 6.2. Tách các mốc đo lường

Một kênh tiếp nhận thành công chỉ chứng minh đã nhận yêu cầu ở phạm vi kênh đó. Một thiết bị nhận thông báo không chứng minh đúng người đã nhìn thấy. Một thao tác mở ứng dụng không chứng minh người đó đã truy cập bản kết quả. Một sự kiện truy cập không chứng minh đã hiểu nội dung hoặc đã thực hiện một hành động chuyên môn.

Báo cáo vận hành phải dùng đúng tên chỉ số: tỷ lệ yêu cầu đủ điều kiện, tỷ lệ kênh tiếp nhận, tỷ lệ giao có bằng chứng, số trường hợp chưa rõ, số lượt truy cập được cấp quyền. Không đặt tên chung “đã thông báo thành công” cho tất cả các mức này.

## 7. Thay đổi phiên bản và thu hồi

### 7.1. Bản sửa xuất hiện trước khi gửi

Nếu bản V1 đang chờ và nguồn thông báo rằng V1 đã ngừng được cung cấp:

- Dừng yêu cầu gắn V1.
- Ghi sự kiện nguồn và lý do dừng.
- Không thay nội dung tham chiếu của yêu cầu cũ thành V2 để làm như chưa từng có V1.
- Chỉ xét thông báo V2 sau khi có quyết định phát hành V2 và các điều kiện hiện tại đạt.

Không gộp cả nhóm chỉ định thành “đã sẵn sàng” nếu chỉ một thành phần được phát hành. Phạm vi của quyết định nguồn phải khớp phạm vi hiển thị trong cổng có quyền.

### 7.2. Thu hồi sau khi đã giao tín hiệu

Không thể mặc nhiên thu lại tin đã đến thiết bị hay ảnh chụp màn hình. Vì vậy, thông báo ngoài ứng dụng không chứa nội dung kết quả ngay từ đầu.

Khi người nhận mở ứng dụng từ một thông báo cũ, ứng dụng kiểm tra quyền và trạng thái hiện tại. Nó không cung cấp V1 chỉ vì thông báo V1 từng hợp lệ. Trong ca giả lập:

- Nếu bản cũ đã bị rút, không phục vụ bản cũ qua lối xem thông thường.
- Nếu V2 đã được phát hành cho người đó, hiển thị rõ bản hiện hành trong phạm vi có quyền, không giả vờ thông báo cũ ban đầu đã chỉ tới V2.
- Nếu chưa có bản thay thế được phép cung cấp, hiển thị thông báo chung về tính khả dụng và hướng hỗ trợ phù hợp, không tiết lộ lý do nhạy cảm trước khi có quyền.
- Việc cần thông báo điều chỉnh hay xử lý tác động được người có thẩm quyền quyết định; không mặc định gửi thêm chi tiết qua kênh ngoài.

Đây là chính sách mô phỏng của bài, không phải quy tắc pháp lý chung về lưu trữ hay quyền tiếp cận phiên bản lịch sử.

### 7.3. Thu hồi quyền hoặc đại diện

Quyền còn hiệu lực khi tạo yêu cầu có thể đã hết hiệu lực trước lần gửi. Bởi vậy phải kiểm tra lại ngay trước gửi. Tương tự, quyền hợp lệ khi gửi không thay cho kiểm tra lúc truy cập.

Nếu quyền bị thu hồi khi việc gửi đang diễn ra, ghi rõ thời điểm quyết định, thời điểm chuyển ra kênh và khả năng dừng thực tế. Dừng mọi lần tiếp theo có thể dừng; không báo “đã thu hồi tin” khi chỉ mới dừng các yêu cầu trong hàng chờ. Chuyển sự cố tiết lộ cho quy trình xử lý được phê duyệt nếu có dấu hiệu ảnh hưởng, không tự liên lạc người thứ ba hoặc xóa log.

## 8. Ví dụ hoàn chỉnh: một bản sẵn sàng, một quyền đại diện hết hiệu lực

### 8.1. Dữ kiện giả lập

Trung tâm giả lập An Bình vận hành hồ sơ NB-G08, lượt LT-G08, chỉ định CD-G08 và kết quả KQ-G08. Không sử dụng tên xét nghiệm hay giá trị kết quả.

- Người bệnh có tài khoản TK-NB-G08. Đích thiết bị TB-A đã được liên kết, xác minh và còn hiệu lực; lựa chọn liên lạc cho phép thông báo chung trong ứng dụng.
- SMS là kênh chưa được người bệnh chọn cho loại cập nhật này. Đích SMS cũ đang cần xác minh lại.
- Người đại diện DD-G08 từng có quyền với nhóm kết quả trong ca, nhưng quyền đã hết hiệu lực trước thời điểm xét gửi.
- Bộ phận hỗ trợ chỉ được thấy đích đã che, lựa chọn kênh và trạng thái xử lý.
- Chính sách giả lập CS-TB-02 yêu cầu kiểm tra trước gửi và khi mở; một yêu cầu cho mỗi người nhận và phiên bản phát hành; không nhắc lại tự động.
- Phí thông báo trong ca là 0 đồng. Hóa đơn giả lập HD-G08 ở sổ viện phí không được thay đổi do gửi, gửi lỗi hoặc nhận lặp sự kiện. Bài không đặt quy tắc khóa kết quả theo công nợ.

### 8.2. Diễn biến

| Mốc thứ tự | Sự kiện | Quyết định đúng và dấu vết |
|---|---|---|
| M1 | KQ-G08/V1 được nhập nhưng chưa phát hành | Không tạo thông báo sẵn sàng; giữ quan hệ nguồn |
| M2 | Quyết định PH-G08-1 phát hành V1 cho nhóm người nhận được xét | Tạo bước kiểm tra; chưa coi mọi người liên hệ đều được nhận |
| M3 | Hệ thống xét người bệnh và DD-G08 | Người bệnh đạt; DD-G08 bị loại do hết quyền, có mã lý do |
| M4 | Chọn kênh cho người bệnh | Chọn đích TB-A theo lựa chọn hiện hành; không dùng SMS cũ |
| M5 | Sự kiện M2 đến lần thứ hai | Ghi nhận lặp, không tạo yêu cầu mới |
| M6 | Kiểm tra cuối đạt, lần gửi LG-G08-1 được kênh tiếp nhận | Lưu mẫu chung và bằng chứng tiếp nhận; chưa ghi đã giao hoặc đã đọc |
| M7 | Có bằng chứng giao theo định nghĩa kênh | Cập nhật đúng mức “đã giao”; không tự đánh dấu đã xem kết quả |
| M8 | V1 bị ngừng cung cấp; V2 được tạo nhưng chưa phát hành | Giữ lịch sử LG-G08-1; không tạo thông báo V2, không phục vụ V1 như bản hiện hành |
| M9 | Người bệnh mở ứng dụng, xác thực hợp lệ | Kiểm tra quyền và tính khả dụng hiện tại; chưa có bản được cung cấp nên không hiển thị nội dung |
| M10 | V2 được phát hành theo PH-G08-2 | Xét một yêu cầu mới gắn V2 và kiểm tra lại toàn bộ điều kiện |
| M11 | DD-G08 được một người khác yêu cầu gửi bản sao “vì là người nhà” | Không mở rộng quyền; chuyển yêu cầu xác minh thẩm quyền, không gửi nội dung |

Trong M10, V2 là phiên bản mới nhưng vẫn cùng KQ-G08. Nhận diện lặp chỉ theo mã KQ-G08 sẽ làm mất thông báo hợp lệ cho V2; nhận diện chỉ theo từng lần nhận sự kiện lại làm gửi trùng V1. Thiết kế phải giữ cả định danh kết quả, phiên bản và quyết định phát hành.

### 8.3. Những điểm người phân tích cần chốt với đơn vị

- Ai có quyền ra quyết định phát hành và ai được quyền sửa sai quan hệ hồ sơ?
- “Đã xác minh đích” có nghĩa gì; khi nào phải ngừng dùng hoặc xác minh lại?
- Người đại diện được nhận tín hiệu, xem nội dung hay cả hai; phạm vi và thời hạn ở đâu?
- Kênh trả những loại bằng chứng nào và mỗi loại chứng minh được điều gì?
- Ai xử lý trường hợp giao chưa rõ, khi nào được thử lại, ai phê duyệt đổi kênh?
- Việc ngừng cung cấp V1 có hiệu lực ở những chức năng nào, ai chịu trách nhiệm các yêu cầu đang gửi?
- Mẫu chung, tên người gửi và cấu hình xem trước đã được người có trách nhiệm về quyền riêng tư chấp thuận chưa?

Đáp án không thể chỉ là một ô “cho phép thông báo”. Mỗi quyết định phải có dữ liệu đầu vào, người chịu trách nhiệm và đầu ra quan sát được.

### 8.4. Sản phẩm bàn giao và phân tích thiết kế

Bộ quy tắc dưới đây là đầu ra nghiệp vụ hoàn chỉnh cho ca G08, không phải cấu hình gửi tin thật. Mỗi dòng được kiểm chứng trên bản ghi giả lập có kiểm soát quyền; không cần nội dung báo cáo để quyết định việc thông báo.

| Quy tắc | Điều kiện đầu vào | Đầu ra quyết định và bằng chứng |
|---|---|---|
| QT-1 | Nguồn chưa phát hành hoặc chưa xác định đúng phiên bản | Không tạo lần gửi; ghi mã lý do và giao người phụ trách nguồn xác minh |
| QT-2 | PH-G08-1 có hiệu lực, người bệnh đạt quyền, TB-A và kênh đạt kiểm tra cuối | Tạo YC-G08-1 gắn KQ-G08/V1, người bệnh và PH-G08-1; một lần LG-G08-1 dùng mẫu chung đã duyệt, không có nội dung kết quả |
| QT-3 | DD-G08 hết quyền tại lần xét | Loại người đại diện khỏi lượt gửi; chỉ ghi căn cứ hết quyền trong phạm vi log được phép, không tạo lần gửi cho đại diện |
| QT-4 | Nhận lại PH-G08-1 với cùng phạm vi người nhận và loại thông báo | Gắn lần nhận lặp với YC-G08-1; số yêu cầu và số lần gửi không tự tăng |
| QT-5 | Kênh chỉ xác nhận tiếp nhận LG-G08-1 | Chỉ ghi “đã được kênh tiếp nhận”; chưa có bằng chứng giao hoặc truy cập thì không tạo các kết luận đó |
| QT-6 | V1 ngừng cung cấp sau giao, V2 chưa phát hành | Giữ bằng chứng cũ; dừng mọi lần tiếp theo có thể dừng; khi mở chỉ trả trạng thái khả dụng chung sau kiểm tra, không trả nội dung V1 |
| QT-7 | PH-G08-2 phát hành V2 và người bệnh vẫn đạt các điều kiện hiện hành | Xét YC-G08-2 riêng, liên kết PH-G08-2 và V2; không đổi tham chiếu YC-G08-1 thành V2; kết quả xét vẫn có thể bị giữ nếu quyền hoặc đích đổi |
| QT-8 | Bất kỳ quyết định gửi, lỗi hoặc lặp trong ca | Phí thông báo giữ 0 đồng; HD-G08 không bị sửa, và log không chứa dữ liệu kết quả hay thông tin truy cập |

**Bốn lựa chọn thiết kế và lý do:**

1. **Tách sự kiện nhận được khỏi nghĩa vụ thông báo.** Cùng một PH-G08-1 có thể tới nhiều lần nhưng chỉ có một nghĩa vụ trong phạm vi đã định. Cách này tránh biến bản tin lặp thành lần gửi mới, đồng thời không loại nhầm PH-G08-2 cho V2.
2. **Chụp căn cứ quyết định nhưng kiểm tra lại điều kiện sống.** Lưu tham chiếu quyền, mẫu và đích tại thời điểm xét giúp giải thích lịch sử; kiểm tra trước gửi và lúc mở ngăn quyền đã hết hiệu lực tiếp tục được dùng. Bản ghi lịch sử không phải giấy phép vĩnh viễn.
3. **Tách dữ liệu điều phối khỏi bản xem trước.** Quan hệ hồ sơ, phiên bản và quyết định chỉ nằm phía trong có quyền; người ngoài màn hình khóa không thấy mã hồ sơ hay tên dịch vụ. Ngay mẫu chung vẫn cần đánh giá bối cảnh bên gửi và thiết bị dùng chung, không được tuyên bố an toàn tuyệt đối.
4. **Tách mức bằng chứng và sổ tài chính.** Tiếp nhận, giao và truy cập là các sự kiện khác nhau nên không đo bằng một nhãn “thành công”. Ca đặt phí 0 đồng và không thay HD-G08 để một lỗi liên lạc không vô tình trở thành khoản thu hoặc thay đổi công nợ.

Các tiêu chí Given–When–Then sau làm rõ đầu ra quan sát được của ca:

| Given — có sẵn | When — hành động/sự kiện | Then — kết quả phải kiểm chứng |
|---|---|---|
| PH-G08-1 hợp lệ; người bệnh đạt quyền; DD-G08 hết quyền; TB-A được chọn và xác minh | Xét gửi và kiểm tra lại trước gửi đều đạt cho người bệnh | Có YC-G08-1/LG-G08-1 cho người bệnh, không có lần gửi cho DD-G08; mẫu chung không mang nội dung hay định danh kết quả |
| YC-G08-1 đã tồn tại cùng căn cứ và phạm vi | PH-G08-1 được nhận lặp | Có dấu vết nhận lặp, không có nghĩa vụ mới; số lần gửi không tăng do riêng sự kiện lặp |
| LG-G08-1 đã giao; V1 ngừng cung cấp; V2 chưa phát hành | Người bệnh mở ứng dụng và xác thực hợp lệ | Kiểm tra quyền lại; không hiển thị V1 hoặc V2; ghi quyết định truy cập phù hợp, không xóa bằng chứng giao cũ |
| V2 đã có PH-G08-2 nhưng đích TB-A vừa bị báo không còn kiểm soát | Xét yêu cầu V2 | Giữ yêu cầu và giao xác minh đích; không chuyển sang SMS cũ, không gửi cho người nhà và không cộng phí |

Nhánh cuối cho thấy phát hành bản mới là điều kiện cần của nguồn, không phải lệnh buộc gửi. Kết thúc ca phải đối soát được từng yêu cầu, lần gửi, quyết định dừng và sự kiện truy cập mà không cần xuất nội dung báo cáo.

## 9. Ngoại lệ, công việc tiếp theo và ranh giới xử lý

| Ngoại lệ | Hành vi cần có | Điều không được làm |
|---|---|---|
| Sai liên kết hồ sơ hoặc chưa xác định chủ thể | Giữ yêu cầu, giao người có thẩm quyền đối chiếu; lưu tham chiếu đang nghi vấn có giới hạn truy cập | Gửi để người nhận tự xác nhận hộ |
| Đích bị báo dùng chung hoặc không còn kiểm soát | Dừng dùng đích đó, xử lý lựa chọn liên lạc và xác minh | Tự chuyển sang danh bạ người nhà |
| Quyền đại diện hết hạn | Dừng yêu cầu cho đại diện; không ảnh hưởng máy móc tới quyền độc lập của người bệnh | Gia hạn ngầm vì trước đây từng nhận được |
| Kênh lỗi | Giữ bằng chứng, xét thử lại theo chính sách sau kiểm tra quyền | Chép kết quả sang kênh khác để “giải quyết nhanh” |
| Trạng thái giao chưa rõ | Đối soát và ghi rõ chưa kết luận | Đếm là thất bại chắc chắn rồi gửi hàng loạt |
| Bản nguồn bị thu hồi trong hàng chờ | Dừng yêu cầu gắn bản đó; giữ quan hệ nguồn | Xóa yêu cầu và lịch sử để giảm số lỗi |
| Có bản tin cũ đến sau bản thu hồi | Đối chiếu nguồn hiện hành, không phục hồi quyền cung cấp dựa vào bản tin cũ | Chọn trạng thái theo thứ tự nhận đơn thuần |
| Người nhận yêu cầu bỏ thông báo ngoài ứng dụng | Áp dụng lựa chọn được xác nhận từ thời điểm hiệu lực, giữ lịch sử; bảo đảm có cách tiếp cận phù hợp theo quy trình đơn vị | Suy ra người đó từ chối toàn bộ quyền tiếp cận hồ sơ |
| Người hỗ trợ vô tình thấy nội dung trong bản xem trước nội bộ | Chặn tiếp tục dùng mẫu sai và chuyển xử lý theo trách nhiệm | Gửi lại mẫu đó chỉ vì chưa có khiếu nại |
| Có người phản ánh nhận nhầm | Dừng các lần tiếp theo liên quan, bảo toàn bằng chứng tối thiểu và chuyển quy trình sự cố | Hứa đã xóa được tin ở mọi thiết bị hoặc tự che giấu sự cố |

Không thêm quyết định lâm sàng vào các nhánh này. Sự cố liên lạc không cho phép nhân viên hành chính diễn giải kết quả để quyết định người nào “thật sự cần” nhận tin.

## 10. Lưu vết đủ dùng mà không tạo kho dữ liệu nhạy cảm thứ hai

Cần trả lời được: thông báo gắn bản nào, dựa vào quyết định nào, gửi cho ai có thẩm quyền, dùng đích nào trong lịch sử, do ai hoặc tiến trình nào thực hiện, đạt mức bằng chứng nào, vì sao bị dừng hoặc thử lại.

Một bản ghi nghiệp vụ tối thiểu có thể giữ:

- Mã yêu cầu, mã lần gửi, mã sự kiện nguồn, mã kết quả và phiên bản ở phạm vi nội bộ có quyền.
- Tham chiếu người nhận và căn cứ quyền; thời điểm kiểm tra và phiên bản chính sách.
- Kênh, mã tham chiếu đích và đích đã che trong màn hình vận hành; không nhúng đích đầy đủ vào ghi chú tự do.
- Mã mẫu và phiên bản mẫu; quyết định xét duyệt mẫu.
- Thời điểm xảy ra, thời điểm ghi nhận, tác nhân và chức trách.
- Quyết định cho phép, giữ hoặc dừng; mã lý do; người phụ trách bước tiếp.
- Mã bằng chứng giao nhận và ý nghĩa đã thống nhất; mối liên hệ với các lần thử trước.
- Sự kiện thu hồi, thay thế và quyết định xử lý tiếp theo, không sửa ngược sự kiện đã xảy ra.

Che đích không phải ẩn danh hóa: nhật ký vẫn cần kiểm soát truy cập, thời hạn lưu và cơ chế xuất báo cáo phù hợp. Bằng chứng chi tiết nếu cần phải nằm ở nơi được quản lý, không được dán vào một bảng vận hành ai cũng xem được.

Không ghi nguyên nội dung kết quả, tệp đính kèm, thông tin truy cập, mật khẩu hay mã xác thực vào log thông báo. Không dùng ô lý do tự do để chép nhận xét chuyên môn. Nếu cần kiểm chứng mẫu, truy theo mã và phiên bản của mẫu đã duyệt thay vì lưu hàng loạt bản chụp chứa dữ liệu người bệnh.

FHIR R4 AuditEvent được dùng ghi sự kiện phục vụ kiểm toán bảo mật, gồm thông tin về sự kiện, tác nhân, nguồn và đối tượng liên quan. Tài liệu cũng phân biệt nó với Provenance là dấu vết về nguồn gốc hình thành dữ liệu. Vì vậy, nhật ký kiểm tra quyền không thay thế chuỗi phiên bản kết quả, và chuỗi phiên bản không thay thế bằng chứng về lần gửi. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html)

Để đối soát cuối ca, tách số yêu cầu hợp lệ, số yêu cầu dừng, số lần gửi, số trường hợp chưa rõ và số sự kiện lặp. Các tổng này có thể khác nhau một cách hợp lệ. Chỉ cộng các đối tượng cùng định nghĩa, không lấy số callback hoặc số dòng log làm số người đã nhận.

## 11. Từ quy tắc thành tiêu chí nghiệm thu

Các tiêu chí dưới đây dùng dữ liệu giả lập, không gửi ra kênh thực.

1. **Nguồn chưa phát hành:** Khi KQ-G08/V1 chỉ được nhập, không xuất hiện lần gửi thông báo sẵn sàng.
2. **Đại diện hết quyền:** Khi người bệnh còn quyền nhưng DD-G08 hết quyền, chỉ người bệnh được xét tiếp; quyết định loại đại diện có lý do, không lộ nội dung.
3. **Đích chưa xác minh:** Khi SMS cũ chưa xác minh lại, yêu cầu không được tự chuyển sang SMS, dù đích đó từng dùng cho lịch hẹn.
4. **Tối thiểu hóa:** Khi kiểm tra mẫu và mọi phần xem trước của ca, không thấy danh tính, loại xét nghiệm, chỉ số, tiền, tên tệp hay tham chiếu truy cập.
5. **Lặp:** Hai lần nhận cùng sự kiện PH-G08-1 không tạo hai yêu cầu thông báo độc lập.
6. **Trạng thái giao:** Khi kênh chỉ xác nhận tiếp nhận, báo cáo không hiển thị “người bệnh đã đọc kết quả”.
7. **Thu hồi trước gửi:** Khi V1 bị ngừng cung cấp trước lần gửi, yêu cầu V1 dừng và không được thay ngầm sang V2.
8. **Thu hồi sau gửi:** Khi thông báo V1 đã giao nhưng V1 bị rút, mở ứng dụng không vượt qua quyết định quyền và khả dụng hiện hành.
9. **Bản mới:** Khi V2 được phát hành, có thể xét yêu cầu riêng gắn PH-G08-2; V1 và các lần gửi trước còn truy vết được.
10. **Tài chính độc lập:** Nhận sự kiện lặp hoặc gửi thất bại không tạo thêm phí thông báo và không sửa HD-G08 trong ca.
11. **Audit hạn chế:** Người hỗ trợ đủ dữ liệu xử lý lần gửi nhưng không xem được nội dung kết quả qua log; xuất báo cáo không chứa thông tin truy cập.
12. **Không vượt phạm vi:** Không có tin nhắn thật, đường dẫn truy cập thật hoặc hành động tự liên hệ người thân trong bài kiểm chứng.

Một kịch bản nghiệm thu cần có bằng chứng quan sát được của quyết định và dữ liệu không xuất hiện, không chỉ kiểm tra rằng nút “Gửi” hoạt động.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Vừa có tệp hoặc trạng thái final là gửi ngay | Nhầm hoàn tất nội dung với quyết định phát hành cho người nhận; có thể báo về bản chưa được phép cung cấp | Đòi đủ tham chiếu kết quả, phiên bản và quyết định phát hành hiện hành; thiếu căn cứ thì giữ, không suy từ trạng thái báo cáo |
| Số người nhà có trong hồ sơ nên được nhận thay | Gộp thông tin liên hệ với thẩm quyền dữ liệu; xác minh đích cũng không tạo quyền đại diện | Kiểm tra người nhận, phạm vi và thời hạn quyền riêng; sau đó mới xét lựa chọn kênh và đích; chưa có quyền thì không gửi |
| Bỏ tệp nhưng để tên dịch vụ ở tiêu đề hoặc tên tệp | Chỉ rà thân tin, bỏ sót màn hình khóa, tiêu đề và siêu dữ liệu; người khác vẫn suy ra bối cảnh | Dùng mẫu tối thiểu đã duyệt và kiểm thử cả tiêu đề, tên bên gửi, nhãn nhóm, thông báo thiết bị phụ bằng dữ liệu giả lập |
| Gắn nhãn “đã đọc kết quả” sau xác nhận tiếp nhận | Không định nghĩa mức bằng chứng; báo cáo phóng đại số người đã tiếp cận và che khuất ca chưa rõ | Tách tiếp nhận, giao, chưa rõ và truy cập có quyền; ghi nguồn bằng chứng, không suy “đã hiểu” từ truy cập |
| Cứ quá hạn chờ là gửi lại hoặc đổi sang người thân | Nhầm chưa rõ với thất bại chắc chắn và nhầm đổi kênh với thêm người nhận; dễ tạo tin trùng hoặc sai người | Đối soát trước; nếu được phép thử lại thì tạo lần gửi mới dưới cùng yêu cầu, kiểm tra lại quyền/kênh/đích; không tự thêm người nhận |
| Sửa yêu cầu V1 thành V2 hoặc xóa lịch sử sau thu hồi | Muốn màn hình chỉ còn “bản mới nhất” nhưng làm mất căn cứ của lần tiết lộ trước | Giữ yêu cầu cũ và bằng chứng; ghi dừng/thay thế; V2 có quyết định phát hành và yêu cầu riêng sau xét điều kiện mới |
| Dán toàn báo cáo vào log để hỗ trợ dễ kiểm tra | Sao chép dữ liệu quá mức tạo kho nhạy cảm thứ hai; hỗ trợ vô tình có quyền xem nội dung | Lưu mã tham chiếu, phiên bản mẫu, quyết định và lý do có kiểm soát; che đích hiển thị, phân quyền log và không ghi thông tin truy cập |

## Bài thực hành

Mỗi bài dưới đây là một ca giả lập độc lập, không cộng số liệu giữa các bài hoặc với ca G08. Chỉ lập bảng/quy tắc trên giấy hay dữ liệu mô phỏng; không gửi tin, tạo đường dẫn truy cập, dùng mã xác thực hoặc dữ liệu người bệnh thật.

### Bài 1 — Báo cáo theo đúng mức bằng chứng

Một ca có 12 yêu cầu đủ điều kiện. Có 10 yêu cầu được kênh tiếp nhận, trong đó 7 có bằng chứng giao và 3 chưa rõ kết quả giao; 2 yêu cầu thất bại trước khi kênh tiếp nhận. Có 4 sự kiện truy cập có quyền gắn với 4 yêu cầu trong nhóm 7 đã giao. Không có lần thử lại.

**Đầu ra:** lập bảng số lượng ở từng mức, tính tỷ lệ tiếp nhận trên 12 yêu cầu và tỷ lệ giao có bằng chứng trên 10 đã tiếp nhận, làm tròn một chữ số thập phân. Giải thích vì sao không được viết “10 người đã đọc kết quả” và không cộng 4 lượt truy cập vào 12 yêu cầu để thành 16 người được thông báo. Không giả định mọi yêu cầu tương ứng một người khác nhau.

### Bài 2 — Bản tin đến muộn

Ở một ca độc lập, bản V3 đã bị ngừng cung cấp theo quyết định nguồn có thẩm quyền TH-B2. Sau đó hệ thống nhận lại sự kiện cũ PH-B2 nói V3 được phát hành. Nhân viên đề xuất lấy bản tin đến sau cùng làm trạng thái hiện tại. Yêu cầu YC-B2 gắn V3 còn nằm trong hàng chờ, chưa gửi; chưa có bản thay thế được phát hành.

**Đầu ra:** mô tả dữ liệu cần đối chiếu, quyết định đối với YC-B2, người xử lý mâu thuẫn và bằng chứng cần giữ; viết một tiêu chí Given–When–Then cho bản tin đến muộn. Không giả định mã phiên bản luôn là số có thể so sánh bằng phép lớn hơn.

### Bài 3 — Cần đổi kênh hay đang thêm người nhận?

Ở ca khác, người bệnh có quyền xem nhưng đã bỏ lựa chọn email. Push bị lỗi, số điện thoại người thân có trong hồ sơ và được ghi là “liên hệ khi cần”. Không có căn cứ quyền đại diện cho người thân, cũng chưa có lựa chọn SMS và xác minh đích cho người bệnh. Chính sách ca yêu cầu xét lại quyền và đích khi đổi kênh; không cho phép tự gửi lại khi trạng thái giao chưa rõ.

**Đầu ra:** xác định vì sao chưa đủ căn cứ gửi SMS cho người thân; đề xuất bước nghiệp vụ để có phương thức tiếp cận phù hợp mà không tự gửi nội dung. Phân biệt đổi kênh cho cùng người nhận với thêm một người nhận mới, và nêu hai loại bằng chứng phải có trước khi xét một phương án hợp lệ.

### Bài 4 — Thiết kế xử lý thử lại, thu hồi và bản mới

Một ca độc lập có hồ sơ NB-B4, kết quả KQ-B4/V1, quyết định PH-B4-1 và yêu cầu YC-B4-1 cho chính người bệnh. Người bệnh có quyền; kênh push được chọn; đích TB-B4 đã xác minh. Lần gửi LG-B4-1 đang có trạng thái “chưa rõ kết quả giao”. Chính sách mô phỏng không tự thử lại khi chưa rõ; chỉ xét thử lại sau đối soát và kiểm tra lại mọi điều kiện. Phí thông báo bằng 0 đồng, hóa đơn HD-B4 độc lập.

Các sự kiện theo thứ tự: (a) nhận lặp PH-B4-1; (b) nguồn ngừng cung cấp V1; (c) đối soát xác nhận LG-B4-1 từng được kênh giao trước khi V1 ngừng cung cấp; (d) PH-B4-2 phát hành V2; (e) TB-B4 bị báo không còn được người bệnh kiểm soát trước lần gửi V2; (f) người bệnh mở cổng quen thuộc qua một phiên xác thực hợp lệ. Không có đích thay thế đã xác minh. Tại (f), quyền xem V2 của người bệnh vẫn hợp lệ; không có dữ liệu chứng minh đã truy cập V2 trước đó.

**Đầu ra:** lập bảng sáu sự kiện với quyết định, đối tượng bị ảnh hưởng và dấu vết; nêu có được thử lại V1, gửi V2 hoặc xem V2 hay không ở các thời điểm tương ứng. Viết hai tiêu chí Given–When–Then, một cho chặn gửi V2 và một cho truy cập tại (f). Nêu ảnh hưởng tới HD-B4 và bốn nhóm trường log đủ kiểm chứng mà không sao chép nội dung kết quả.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng đúng là: 12 yêu cầu đủ điều kiện; 10 được tiếp nhận; trong 10 có 7 giao có bằng chứng và 3 chưa rõ; 2 thất bại trước tiếp nhận; 4 sự kiện truy cập có quyền gắn 4 yêu cầu của nhóm 7. Tiếp nhận trên đủ điều kiện = 10/12 ≈ **83,3%**; giao có bằng chứng trên đã tiếp nhận = 7/10 = **70,0%**. Hai mẫu số phải ghi rõ vì trả lời hai câu hỏi khác nhau. Bốn truy cập là một lớp bằng chứng riêng, không phải bốn yêu cầu bổ sung; không suy số người duy nhất, số người đã đọc hoặc đã hiểu từ các tổng này.

**Bài 2.** Đối chiếu kết quả, phiên bản, quyết định PH-B2/TH-B2, thời điểm hiệu lực và quan hệ nguồn, không lấy giờ nhận làm thứ tự nghiệp vụ. Dừng YC-B2 theo TH-B2; người phụ trách nguồn hoặc vai trò được giao xác minh mâu thuẫn, không để nhân viên liên lạc tự khôi phục quyền cung cấp. Giữ bản tin cũ, quyết định ngừng cung cấp, thời điểm nhận và kết quả đối chiếu có quyền. Given V3 đã ngừng cung cấp theo TH-B2 và YC-B2 chưa gửi; When PH-B2 cũ đến muộn; Then YC-B2 không được phục hồi, không có lần gửi mới và có dấu vết đối chiếu. Nếu nguồn chưa xác định được, giữ để xác minh thay vì đoán bản mới nhất.

**Bài 3.** “Liên hệ khi cần” chưa chứng minh quyền nhận tín hiệu về kết quả; đích của người thân cũng không phải đích đã xác minh cho người bệnh. Bỏ email không làm mất quyền xem, nhưng push lỗi không tự cho phép SMS. Bộ phận hỗ trợ ghi trạng thái lỗi đúng mức, hướng dẫn quy trình xác nhận phương án được phép và giao người có thẩm quyền xét căn cứ nếu muốn thêm đại diện; không tự gửi ra ngoài. Đổi kênh vẫn giữ cùng người nhận có quyền, còn thêm người thân cần căn cứ quyền độc lập. Hai nhóm bằng chứng tối thiểu là (1) quyền/phạm vi/thời hạn của đúng người nhận và (2) lựa chọn kênh cùng liên kết/xác minh đích hiện hành; phải đủ cả ba lớp trước lần gửi. Nếu giao chưa rõ, đối soát trước, không coi thiếu xác nhận là thất bại chắc chắn.

**Bài 4.** Bảng quyết định mẫu:

| Sự kiện | Quyết định và đối tượng | Dấu vết cần giữ |
|---|---|---|
| (a) Lặp PH-B4-1 | Không tạo nghĩa vụ hoặc lần gửi mới; YC-B4-1 vẫn chưa rõ | Mã sự kiện và liên kết nhận lặp |
| (b) Ngừng cung cấp V1 | Dừng các lần tiếp theo của YC-B4-1 có thể dừng, không xóa LG-B4-1 | Quyết định nguồn, thời điểm hiệu lực và lý do dừng |
| (c) Đối soát cho thấy đã giao trước (b) | Bổ sung bằng chứng giao vào LG-B4-1 với đúng thời điểm; không khôi phục YC-B4-1 để thử lại | Nguồn bằng chứng, thời điểm giao thực tế và thời điểm ghi nhận |
| (d) Phát hành V2 | Xét yêu cầu riêng cho V2/PH-B4-2, không sửa tham chiếu yêu cầu V1 | Quyết định mới và quan hệ với V1 |
| (e) TB-B4 mất kiểm soát | Giữ yêu cầu V2, không tạo lần gửi qua TB-B4 hoặc đích chưa xác minh | Căn cứ vô hiệu đích, kiểm tra cuối không đạt và người xử lý tiếp |
| (f) Người bệnh mở cổng | Kiểm tra quyền và nguồn hiện hành; nếu phiên xác thực hợp lệ và quyền V2 đạt như dữ kiện, cho xem V2, ghi sự kiện truy cập riêng | Quyết định truy cập, tác nhân, bản V2 và thời điểm; không gán hồi tố là đã truy cập từ (c) |

Không được thử lại V1 sau ngừng cung cấp; bằng chứng giao cũ chỉ giải thích lịch sử. Không gửi V2 tại (e); thiếu đích thông báo không tự tước quyền xem tại (f). Given V2 đã phát hành nhưng TB-B4 không còn kiểm soát và chưa có đích thay thế được xác minh; When kiểm tra trước gửi; Then giữ yêu cầu, không có lần gửi V2 và có mã lý do. Given phiên xác thực của người bệnh hợp lệ, V2 đang được cung cấp và quyền xem đạt; When truy cập cổng tại (f); Then có thể xem V2 và có log truy cập độc lập, không dựa vào thành công gửi tin. HD-B4 không đổi, phí thông báo vẫn 0 đồng. Bốn nhóm log: nguồn/phiên bản/quyết định; người nhận/quyền/chính sách; kênh/tham chiếu đích/mẫu; sự kiện-lần gửi/bằng chứng/thời điểm/tác nhân/lý do. Các mã chỉ là tham chiếu nội bộ có kiểm soát, không chứa nội dung, đích đầy đủ hoặc thông tin truy cập.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trạng thái final của báo cáo chưa đủ căn cứ gửi thông báo cho một người cụ thể?
2. Một đích đã được xác minh khác với một người nhận có thẩm quyền như thế nào?
3. Vì sao chỉ xóa tên người bệnh trong thân tin vẫn chưa đủ bảo vệ phần xem trước?
4. “Đã được kênh tiếp nhận”, “đã giao” và “truy cập có quyền” khác nhau ở bằng chứng nào?
5. Vì sao không dùng riêng mã kết quả hoặc riêng mã lần nhận bản tin để nhận diện thông báo lặp?
6. Khi đã giao thông báo rồi mới thu hồi bản nguồn hoặc quyền, có thể hứa điều gì và không thể hứa điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Final phản ánh một trạng thái báo cáo, không thay quyết định phát hành, phạm vi người nhận hoặc kiểm tra kênh/đích. Gửi chỉ được xét khi nguồn và các điều kiện nghiệp vụ của đúng người nhận đều đạt.
2. Xác minh đích chỉ cho biết căn cứ liên kết/kiểm soát điểm đến theo quy trình đã dùng; thẩm quyền xác định người đó được nhận tín hiệu hoặc xem dữ liệu nào, trong thời hạn nào. Hai loại bằng chứng không thay thế nhau.
3. Tiêu đề, tên tệp, tên bên gửi, loại dịch vụ, màn hình khóa hoặc thiết bị phụ vẫn có thể tiết lộ bối cảnh. Cần rà toàn bộ bề mặt hiển thị và dùng mẫu tối thiểu đã được đánh giá, không chỉ xóa một trường.
4. Tiếp nhận cần xác nhận của kênh về yêu cầu; giao cần bằng chứng giao với ý nghĩa cụ thể của kênh; truy cập cần sự kiện riêng sau xác thực và kiểm tra quyền. Không mức nào tự chứng minh đã hiểu nội dung.
5. Chỉ mã kết quả sẽ gộp mất thông báo hợp lệ cho bản mới; chỉ mã lần nhận sẽ coi cùng quyết định nguồn nhận lại là nghĩa vụ mới. Cần định danh nghiệp vụ có người nhận, bản phát hành, quyết định, loại thông báo và phạm vi chính sách, đồng thời giữ mã sự kiện để đối soát.
6. Có thể dừng những lần tiếp theo còn kiểm soát được, kiểm tra lại khi mở và giữ bằng chứng trung thực về điều đã xảy ra. Không thể hứa xóa tin ở mọi thiết bị, thu lại ảnh chụp hoặc coi quyền lúc gửi là quyền vĩnh viễn; dấu hiệu tiết lộ cần chuyển quy trình xử lý được phê duyệt.

</details>

## Checklist nghiệm thu

- [ ] Mỗi yêu cầu truy được đúng hồ sơ, kết quả, phiên bản và quyết định phát hành có thẩm quyền.
- [ ] Ca chưa phát hành hoặc nguồn mâu thuẫn không tạo lần gửi và có người xử lý tiếp.
- [ ] Quyền nhận tín hiệu/quyền truy cập, lựa chọn kênh và xác minh đích được xét riêng cho từng người nhận.
- [ ] Có kiểm tra lại quyền, kênh, đích và tính khả dụng trước gửi; truy cập cũng kiểm tra lại độc lập.
- [ ] Mẫu, tiêu đề, tên bên gửi và phần xem trước không chứa nội dung kết quả, định danh, phí hoặc thông tin truy cập trong ca.
- [ ] Sự kiện lặp không tăng nghĩa vụ; lần thử lại nếu được duyệt có liên kết lần trước và căn cứ mới.
- [ ] Trạng thái giao chưa rõ được đối soát, không tự đổi thành thất bại để gửi lại hoặc đổi người nhận.
- [ ] Báo cáo tách tiếp nhận, giao, chưa rõ và truy cập; mọi tỷ lệ ghi đúng mẫu số và đơn vị đếm.
- [ ] Bản cũ bị rút không được phục vụ như bản hiện hành; bản mới có quyết định và yêu cầu riêng, lịch sử cũ còn nguyên.
- [ ] Thu hồi quyền/đích hoặc phản ánh nhận nhầm dừng các lần tiếp theo có thể dừng và được chuyển đúng trách nhiệm.
- [ ] Log đủ tham chiếu, tác nhân, thời điểm, lý do và bằng chứng nhưng không chứa nội dung, đích đầy đủ hay thông tin truy cập; quyền xem log được giới hạn.
- [ ] Phí giả lập 0 đồng và hóa đơn độc lập không đổi do gửi/lỗi/lặp; kiểm chứng chỉ dùng dữ liệu mô phỏng, không liên lạc thật hoặc diễn giải y khoa.

## Tài liệu tham khảo

Các nguồn chính thức sau được đối chiếu trong phạm vi cấu trúc dữ liệu và phân biệt nghiệp vụ. Bài chọn cố định FHIR R4 để tránh trộn ngữ nghĩa giữa các phiên bản tiêu chuẩn.

- [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): tham khảo đối tượng báo cáo, trạng thái và liên kết dữ liệu.
- [HL7 FHIR R4 — Communication](https://hl7.org/fhir/R4/communication.html): tham khảo bản ghi trao đổi thông tin, người nhận, kênh và mốc gửi/nhận.
- [HL7 FHIR R4 — Consent](https://hl7.org/fhir/R4/consent.html): tham khảo phạm vi lựa chọn, mục đích, thời hạn và ranh giới giữa biểu diễn với thực thi.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo sự kiện kiểm toán bảo mật và quan hệ với dấu vết nguồn gốc.

Các tên trạng thái tiếng Việt, CS-TB-02, mẫu thông báo, ca An Bình và quy tắc không nhắc lại tự động đều là thiết kế học tập giả lập, không phải yêu cầu nguyên văn từ các tài nguyên FHIR. Khi áp dụng vào một cơ sở thật, cần được chủ quy trình, người chịu trách nhiệm quyền riêng tư và các vai trò có thẩm quyền xác nhận theo bối cảnh thực tế.
