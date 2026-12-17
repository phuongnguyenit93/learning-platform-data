# Xác nhận bàn giao thuốc và bằng chứng người nhận

> **Trọng tâm:** Một bản ghi “đã ghi nhận xác nhận” cần trả lời được: bản ghi thuộc sự kiện nào, lấy từ nguồn nào, đang dựa trên phiên bản bằng chứng nào, ai đã rà soát thông tin và còn điểm nào chưa được làm rõ. **Nguyên tắc cốt lõi:** Bảo toàn nguồn, phiên bản và kết luận theo thời điểm; không biến việc đối chiếu liên kết thành kết luận về danh tính người nhận hay sự kiện ngoài đời.

## Mục tiêu học tập

- Tách sự kiện bàn giao lịch sử, bản ghi xác nhận, tham chiếu bằng chứng và kết luận rà soát.
- Mô tả dữ liệu tối thiểu để truy ngược nguồn và phiên bản mà không mở rộng quyền xem hồ sơ.
- Phân loại bản nhập lặp, liên kết thiếu và thông tin mâu thuẫn trong bộ dữ liệu giả lập.
- Giữ tách biệt kết luận về chứng từ với lịch hẹn, lượt khám, kết quả và trách nhiệm thanh toán.
- Tính riêng phần còn phải thu của từng bên từ sổ tài chính giả lập và kiểm chứng rằng trạng thái hồ sơ không tự thay trách nhiệm chi trả.

## 1. Phạm vi: phân tích một bản ghi hành chính đã có

Trong chương **Cấp phát thuốc** của BUSINESS_DOMAIN_HEALTHCARE, bài này tập trung vào cách BA mô tả, đối chiếu và truy vết **bản ghi xác nhận bàn giao trong quá khứ** cùng các tham chiếu bằng chứng người nhận. Sự kiện bàn giao được coi là một sự kiện hành chính đóng, do nguồn khác cung cấp. Bài học không mô tả việc thực hiện sự kiện đó.

Toàn bộ mã, thời điểm và số tiền dưới đây là giả lập. Các mã `DEMO-EVENT`, `DEMO-EVIDENCE`, `DEMO-RECEIPT` chỉ là nhãn tham chiếu trong bài tập, không phải chứng từ có thể sử dụng. Không thu thập giấy tờ, chữ ký, ảnh, số điện thoại hay thông tin nhận dạng thực. Không có tên thuốc, liều lượng, nội dung đơn, quy trình nhận thuốc, hướng dẫn chẩn đoán, điều trị hoặc kết luận pháp lý.

Kiến thức BA cơ bản đã nằm trong BUSINESS_ANALYSIS. Bài này không lặp lại kỹ thuật khai thác yêu cầu chung mà đi thẳng vào ranh giới dữ liệu và nghiệp vụ y tế liên quan.

## 2. Vì sao một ô “đã nhận” chưa đủ?

Giả sử màn hình có một dòng:

| Mã sự kiện | Trạng thái hiển thị |
|---|---|
| DEMO-EVENT-081 | Đã nhận |

Dòng này chưa cho biết “đã nhận” là thông tin do nguồn gửi đến, kết quả rà soát chứng từ hay kết luận về sự kiện thực tế. Nó cũng không cho biết chứng từ nào được tham chiếu, phiên bản nào đang được dùng và có thông tin tranh chấp hay không.

Trong đặc tả, nên dùng nhãn hẹp, chẳng hạn **“bản ghi xác nhận đã được đối chiếu tham chiếu”**, thay cho nhãn có thể bị hiểu là kết luận tuyệt đối về người hoặc vật ngoài đời. Khi dữ liệu có hạn chế, màn hình phải thể hiện hạn chế đó ngay cạnh trạng thái.

Ba câu hỏi cần tách riêng:

1. **Nguồn đã báo điều gì?** Đây là lời khẳng định trong dữ liệu đầu vào lịch sử.
2. **Hệ thống đang lưu bằng chứng tham chiếu nào?** Đây là quan hệ giữa các bản ghi, có phiên bản và phạm vi truy cập.
3. **Người rà soát đã kết luận điều gì về hồ sơ hành chính?** Kết luận chỉ có giá trị trong phạm vi rà soát được giao, không vượt quá những gì đã biết.

Không dùng số lượng dòng nhật ký, sự tồn tại của mã biên nhận hoặc việc đã thu tiền để suy ra danh tính người nhận đã được xác thực.

## 3. Tách đúng các đối tượng trong chuỗi nghiệp vụ

| Đối tượng | Vai trò trong bài này | Điều không được suy ra tự động |
|---|---|---|
| Hồ sơ người bệnh | Tham chiếu giả lập giúp đặt bản ghi vào ngữ cảnh hồ sơ | Hai hồ sơ có liên hệ không mặc nhiên là một người đã được xác thực |
| Lịch hẹn | Kế hoạch hành chính có thể bị thay đổi hoặc trùng | Có lịch hẹn không chứng minh có lượt khám hay bàn giao |
| Lượt khám | Ngữ cảnh nghiệp vụ đã được nguồn liên quan ghi nhận | Một lượt khám không tự xác định số sự kiện bàn giao |
| Chỉ định | Đối tượng nghiệp vụ khác, chỉ dùng mã tham chiếu khi cần | Không phải bằng chứng người nhận |
| Kết quả | Tài liệu độc lập có phiên bản và lịch sử điều chỉnh | Kết quả mới không được ghi đè lịch sử xác nhận cũ |
| Sự kiện bàn giao lịch sử | Đối tượng đóng, chỉ được tham chiếu qua mã giả lập | Bài học không tái dựng, thực hiện hoặc cho phép bàn giao |
| Bản ghi xác nhận | Lưu lời khẳng định và liên kết bằng chứng được nhập về | Không tự chứng minh người nhận là ai |
| Tham chiếu bằng chứng | Chỉ tới một đối tượng chứng cứ giả lập và phiên bản của nó | Có mã tham chiếu không đồng nghĩa nội dung đã được xem hoặc được kết luận hợp lệ |
| Dòng viện phí và thanh toán | Cho biết phần trách nhiệm và số tiền đã ghi nhận từ nguồn tài chính | Đã thanh toán không đồng nghĩa đã có xác nhận bàn giao |

BA cần tránh khóa ghép dựa trên “cùng ngày, cùng hồ sơ” vì một hồ sơ có thể có nhiều ngữ cảnh nghiệp vụ. Quan hệ cần được mô tả bằng các mã ổn định trong tập dữ liệu giả lập và được giải thích rõ khi nguồn chưa cung cấp đủ liên kết. Thiếu liên kết là một vấn đề dữ liệu cần ghi nhận, không phải lời mời tự đoán.

## 4. Mô hình bốn lớp của hồ sơ xác nhận

### 4.1. Lớp sự kiện lịch sử

Lớp này chứa tham chiếu tới sự kiện đã được nguồn cung cấp. Các thông tin như thời điểm do nguồn báo và hệ thống nguồn phải được giữ nguyên ngữ nghĩa. Nếu nguồn chưa cung cấp thời điểm, bản ghi cần thể hiện “chưa có dữ liệu”, không lấy thời điểm nhập làm thời điểm sự kiện.

Không tạo lại một sự kiện ngoài đời từ dữ liệu xác nhận. Mọi trạng thái trong bài chỉ áp dụng cho hồ sơ hành chính của sự kiện lịch sử.

### 4.2. Lớp lời khẳng định xác nhận

Đây là bản ghi cho biết nguồn đã ghi nhận một xác nhận liên quan tới sự kiện. Bản ghi có mã riêng và có thể thay đổi phiên bản khi cần đính chính thông tin tham chiếu.

Ví dụ, `DEMO-ACK-081/v1` có thể từng trỏ tới một phiên bản bằng chứng chưa đủ thông tin. `DEMO-ACK-081/v2` bổ sung liên kết phiên bản mới mà không xóa bản cũ. Việc tăng phiên bản không có nghĩa phát sinh thêm một lần bàn giao.

### 4.3. Lớp tham chiếu bằng chứng

Chỉ lưu các nhãn giả lập cần thiết để biết bản ghi đang dựa vào đối tượng nào. Trong bài tập này không chứa nội dung chứng từ, không có mẫu chữ ký hay cách tạo, kiểm tra danh tính người nhận.

Một tham chiếu bằng chứng phải được hiểu theo ít nhất ba chiều:

- **Đối tượng:** mã nào đang được trỏ đến?
- **Phiên bản:** dữ liệu được rà soát là phiên bản nào?
- **Khả năng truy cập của vai trò hiện tại:** người xem có quyền thấy chi tiết tham chiếu hay chỉ được thấy trạng thái tổng hợp?

“Không được phép xem” và “không tồn tại” là hai tình trạng khác nhau. Báo cáo không được biến giới hạn quyền truy cập thành kết luận rằng bằng chứng bị thiếu.

### 4.4. Lớp rà soát và nhật ký

Lớp này ghi nhận vai trò đã rà soát, thời điểm, phạm vi, kết luận về liên kết dữ liệu và lý do còn treo. Nhật ký truy cập được quản lý riêng để biết vai trò nào đã xem hoặc đề nghị điều chỉnh bản ghi.

HL7 FHIR R4 mô tả Provenance để ghi ngữ cảnh tạo hoặc sửa phiên bản tài nguyên; bài này tham khảo khái niệm đó khi phân biệt nguồn gốc bản ghi với nội dung sự kiện. Đây là liên hệ khái niệm, không phải ánh xạ triển khai đầy đủ. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html).

FHIR R4 cũng mô tả AuditEvent cho nhật ký sự kiện phục vụ kiểm toán, có mục đích khác với việc mô tả nguồn gốc một phiên bản dữ liệu. Bởi vậy, một nhật ký “đã xem bản ghi” không được dùng thay cho bằng chứng về người nhận. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 5. Từ điển dữ liệu tối thiểu cho bài tập

Các trường dưới đây là mô hình học tập do bài học đề xuất, không phải bộ trường bắt buộc của FHIR hay quy định pháp luật.

| Trường khái niệm | Ví dụ giả lập | Ý nghĩa và giới hạn |
|---|---|---|
| Mã bản ghi xác nhận | DEMO-ACK-081 | Phân biệt bản ghi xác nhận với sự kiện |
| Phiên bản bản ghi | v1, v2 | Lưu lịch sử thay đổi hành chính |
| Tham chiếu sự kiện | DEMO-EVENT-081 | Trỏ đến sự kiện lịch sử đóng |
| Mã hồ sơ theo nguồn | DEMO-RECORD-041 | Mã giả lập, không phải bằng chứng danh tính |
| Tham chiếu lượt khám | DEMO-ENCOUNTER-061 | Ngữ cảnh nghiệp vụ, không thay mã sự kiện |
| Tham chiếu biên nhận | DEMO-RECEIPT-081 | Chỉ nhãn dữ liệu, không chứa mẫu chứng từ |
| Tham chiếu bằng chứng | DEMO-EVIDENCE-081/v1 | Chỉ rõ đối tượng và phiên bản |
| Vai trò người nhận theo nguồn | DEMO-ROLE-RECIPIENT | Nhãn giả lập đã có trong dữ liệu lịch sử; không kết luận quan hệ hay tư cách thực |
| Hệ thống nguồn | DEMO-SOURCE-A | Nguồn đưa ra lời khẳng định |
| Mốc sự kiện do nguồn báo | 09:00 ngày D | Thời điểm giả lập của dữ liệu lịch sử |
| Mốc nhập bản ghi | 09:20 ngày D | Thời điểm xuất hiện trong tập dữ liệu đối chiếu |
| Trạng thái rà soát | Cần làm rõ liên kết | Chỉ nói về chất lượng hồ sơ hành chính |
| Mã phiên rà soát | DEMO-REVIEW-081 | Theo dõi phạm vi và kết luận rà soát |
| Tham chiếu bản trước | DEMO-ACK-081/v1 | Giải thích bản hiện tại hình thành từ đâu |
| Lý do điều chỉnh | Bổ sung liên kết phiên bản | Không sửa ngược lịch sử sự kiện |

Không cần đưa nội dung hồ sơ bệnh án hay số tiền lên cùng một màn hình chỉ vì có thể nối dữ liệu. Mỗi trường bổ sung phải có mục đích nghiệp vụ rõ ràng và vai trò được phép xem phù hợp.

### Ba mốc thời gian dễ bị trộn

- **Mốc sự kiện theo nguồn:** khi nguồn nói sự kiện đã diễn ra.
- **Mốc tiếp nhận dữ liệu:** khi tập dữ liệu đối chiếu nhận được bản ghi.
- **Mốc rà soát:** khi vai trò phụ trách kết luận về liên kết chứng từ.

Ví dụ nguồn báo sự kiện lúc 09:00, bản ghi nhập lúc 09:20 và rà soát lúc 10:30. Dùng 10:30 làm “thời điểm người nhận xác nhận” sẽ làm sai lịch sử ngay cả khi không thay đổi mã sự kiện. Nếu thiếu múi giờ hoặc nguồn báo hai thời điểm mâu thuẫn, giữ tình trạng chưa rõ thay vì chuẩn hóa theo phỏng đoán.

## 6. Trạng thái hồ sơ xác nhận và giới hạn ý nghĩa

Bộ trạng thái sau là quy ước riêng của tình huống học tập:

| Trạng thái | Ý nghĩa trong hồ sơ hành chính | Không có nghĩa là |
|---|---|---|
| Đã tiếp nhận bản ghi | Bản ghi từ nguồn đã có trong tập đối chiếu | Sự kiện thực tế đã được xác minh |
| Thiếu liên kết | Chưa đủ tham chiếu để lần theo hồ sơ | Người nhận chưa nhận hoặc đã nhận |
| Đang rà soát | Có phiên rà soát dữ liệu đang mở | Được phép thực hiện bàn giao |
| Liên kết nhất quán trong phạm vi rà soát | Các tham chiếu đã xem không mâu thuẫn theo tiêu chí của bộ dữ liệu | Xác thực danh tính hoặc chứng nhận pháp lý |
| Có thông tin mâu thuẫn | Có khác biệt chưa được giải quyết về cùng bản ghi hoặc sự kiện | Một bên chắc chắn sai hoặc gian lận |
| Đã có bản thay thế | Một phiên bản mới là bản được sử dụng cho đối chiếu hiện tại | Bản cũ bị xóa hoặc sự kiện lịch sử bị đảo ngược |

Sơ đồ dưới đây chỉ mô tả vòng đời **hồ sơ đối chiếu hành chính**, không mô tả quy trình cấp phát hay nhận thuốc.

```mermaid
flowchart TD
    A["Đã tiếp nhận bản ghi lịch sử"] --> B{"Tham chiếu có đủ trong tập dữ liệu?"}
    B -->|Chưa đủ| C["Thiếu liên kết"]
    B -->|Đủ| D["Đang rà soát dữ liệu"]
    C -->|Có bổ sung được ghi nhận| D
    D -->|Trong phạm vi rà soát không có mâu thuẫn| E["Liên kết nhất quán"]
    D -->|Có khác biệt chưa làm rõ| F["Có thông tin mâu thuẫn"]
    E -->|Xuất hiện thông tin mới| F
    F -->|Có kết luận và bản điều chỉnh riêng| G["Phiên bản mới của hồ sơ"]
    G --> D
```

Một hồ sơ đã từng nhất quán vẫn có thể phát sinh thông tin mâu thuẫn về sau. Lịch sử kết luận trước đó cần được giữ cùng phạm vi và thời điểm, không sửa để trông như người rà soát đã biết thông tin mới từ đầu.

## 7. Quy tắc đối chiếu tham chiếu và bảo toàn lịch sử

### 7.1. Bản nhập lặp không phải sự kiện mới

Nếu cùng một bản ghi nguồn, cùng phiên bản được nhập lại, tập đối chiếu có thể ghi thêm lần tiếp nhận nhưng số sự kiện lịch sử không tăng. Cần phân biệt:

- Số lượt tiếp nhận dữ liệu.
- Số bản ghi xác nhận duy nhất.
- Số phiên bản của bản ghi xác nhận.
- Số sự kiện lịch sử được tham chiếu.
- Số vấn đề đang chờ rà soát.

Không gộp theo tên hiển thị hay thời điểm gần nhau. Nếu hai mã nguồn khác nhau cùng tham chiếu một sự kiện, phải giữ nguồn gốc và đánh dấu quan hệ cần xem xét; không tự kết luận đó là bản trùng hay hai sự kiện khác nhau.

### 7.2. Bằng chứng đến muộn chỉ làm thay đổi hiểu biết về dữ liệu

Bổ sung một mã bằng chứng sau ngày D không được sửa mốc tiếp nhận ban đầu hoặc tạo ấn tượng bằng chứng đã có từ trước. Phiên bản mới lưu mốc bổ sung thực tế trong dữ liệu giả lập, lý do và liên kết bản trước.

Nếu thiếu một tham chiếu bắt buộc theo quy ước học tập, kết luận là “thiếu liên kết trong bộ dữ liệu”. Không suy ra hành vi của người nhận hoặc tình trạng của vật đã bàn giao.

### 7.3. Mâu thuẫn cần được thể hiện, không che bằng một cờ hoàn tất

Một nguồn nói `DEMO-EVENT-081` liên quan `DEMO-RECEIPT-081`; nguồn khác nói chính sự kiện đó liên quan `DEMO-RECEIPT-082`. Hệ thống không nên chọn bản nhập sau làm đúng chỉ vì nó mới hơn.

Hồ sơ vấn đề cần chỉ rõ hai lời khẳng định, nguồn, phiên bản và phạm vi bị ảnh hưởng. Kết luận rà soát hành chính do vai trò được giao ghi nhận riêng. Bài học không đưa cách xác thực chứng từ thật hay xác định người nhận thật.

### 7.4. Điều chỉnh không xóa dấu vết

Khi có bản thay thế, quan hệ `bản hiện tại → bản trước` giúp trả lời hai câu hỏi khác nhau:

- Hiện tại đơn vị đang dùng bản ghi nào để đối chiếu?
- Tại một thời điểm trong quá khứ, người rà soát đã nhìn thấy bản nào?

Nhật ký phải ghi phiên bản đích của hoạt động rà soát. Nhật ký chỉ ghi mã gốc mà không chỉ phiên bản sẽ không giải thích được kết luận cũ nếu liên kết bằng chứng đã thay đổi.

## 8. Phân quyền theo nhu cầu, không theo khả năng nối dữ liệu

| Vai trò giả lập | Dữ liệu cần thấy | Giới hạn trong bài tập |
|---|---|---|
| Nhân sự quản trị hồ sơ | Mã sự kiện, liên kết chứng từ, nguồn và phiên bản trong phạm vi phân công | Không tự kết luận danh tính hoặc thay đổi sự kiện lịch sử |
| Người rà soát hồ sơ | Bản ghi được giao, các tham chiếu liên quan và lịch sử kết luận | Kết luận giới hạn ở thông tin hành chính đã rà soát |
| Nhân sự tài chính | Mã liên kết cần thiết và trạng thái hồ sơ tổng hợp khi có nhu cầu | Không mặc nhiên xem tham chiếu chi tiết về người nhận |
| Quản trị truy cập | Vai trò, phạm vi và nhật ký truy cập cần thiết | Không mặc nhiên được sửa nội dung nghiệp vụ |
| Người xem báo cáo tổng hợp | Số lượng hồ sơ theo trạng thái và thời điểm | Không thấy dữ liệu chi tiết chỉ để xem chỉ tiêu |

Quyền xem, quyền đề xuất điều chỉnh và quyền ghi nhận kết luận là những quyền khác nhau. Trong mô hình học tập, người lập đề xuất điều chỉnh không tự chốt đề xuất của chính mình. Đây là quy ước kiểm soát của tình huống, không phải khẳng định mọi cơ sở y tế đều áp dụng cùng một cơ cấu.

Khi phạm vi truy cập bị thu hẹp, các báo cáo được tạo sau đó phải tuân theo phạm vi mới. Việc thu hẹp không xóa nhật ký của hoạt động từng được phép trước đây. Báo cáo chia sẻ tiếp chỉ chứa các trường cần thiết cho người nhận báo cáo, không đính kèm toàn bộ hồ sơ nguồn.

## 9. Sản phẩm mẫu: một sự kiện, nhiều bản ghi hành chính

### 9.1. Dữ kiện đầu vào

Cơ sở giả lập DEMO-HOSPITAL lập tập dữ liệu đối chiếu sau sự kiện. Không có hành động cấp phát, nhận hoặc xác thực danh tính nào được thực hiện trong tình huống.

Ngữ cảnh ban đầu:

- Hồ sơ theo nguồn: `DEMO-RECORD-041`.
- Lịch hẹn: `DEMO-APPOINTMENT-051`.
- Lượt khám: `DEMO-ENCOUNTER-061`.
- Chỉ định tham chiếu: `DEMO-REQUEST-071`; không chứa nội dung chuyên môn.
- Kết quả tham chiếu: `DEMO-RESULT-071/v1`; không chứa nội dung chuyên môn.
- Sự kiện lịch sử đóng: `DEMO-EVENT-081`.

Các mốc đều là ngày D giả lập, cùng múi giờ đã quy ước trong tập dữ liệu:

| Mốc | Dữ liệu đã được cung cấp |
|---|---|
| 09:20 | Nhập `DEMO-ACK-081/v1` từ `DEMO-SOURCE-A`, tham chiếu sự kiện 081 và `DEMO-RECEIPT-081`; mốc sự kiện theo nguồn là 09:00; tham chiếu bằng chứng còn trống |
| 09:25 | Nhận lại đúng bản ghi nguồn và phiên bản trên, không có thay đổi nội dung |
| 10:10 | Nguồn cung cấp `DEMO-ACK-081/v2`, bổ sung `DEMO-EVIDENCE-081/v1`, giữ liên kết bản trước |
| 10:30 | Vai trò rà soát ghi `DEMO-REVIEW-081`: liên kết nhất quán trong phạm vi đã xem, đích là ACK v2 và EVIDENCE v1 |
| 11:00 | Nhận `DEMO-NOTE-081/v1` từ nguồn B, nói cùng sự kiện liên quan `DEMO-RECEIPT-082`, khác dữ liệu nguồn A |
| 11:15 | Mở vấn đề `DEMO-ISSUE-081` cho khác biệt giữa hai tham chiếu biên nhận; chưa có kết luận giải quyết |

Các con số và mã viết tắt trong bảng đều có tiền tố DEMO như định nghĩa phía trên. Không suy ra ý nghĩa từ số thứ tự.

### 9.2. Cách đọc trạng thái tại từng mốc

**Sau 09:20:** Đã có một bản ghi xác nhận lịch sử nhưng thiếu liên kết bằng chứng theo quy ước bài tập. Sự kiện do nguồn báo vẫn là 09:00; 09:20 chỉ là thời điểm tiếp nhận dữ liệu.

**Sau 09:25:** Có hai lượt tiếp nhận nhưng vẫn chỉ một mã bản ghi xác nhận, một phiên bản và một sự kiện lịch sử được tham chiếu. Bản nhập lại không làm hồ sơ đầy đủ hơn.

**Sau 10:10:** Có một mã bản ghi với hai phiên bản, vẫn chỉ một sự kiện lịch sử. Phiên bản v1 được giữ để truy vết việc bằng chứng chưa có ở lần tiếp nhận đầu.

**Sau 10:30:** Có kết luận rà soát đối với ACK v2 và EVIDENCE v1. Kết luận không nói rằng người nhận đã được xác thực ngoài đời hoặc chứng từ có hiệu lực pháp lý.

**Sau 11:15:** Màn hình hiện tại cần cho thấy có thông tin mâu thuẫn đang mở. Kết luận 10:30 không bị xóa; nó được đọc cùng phạm vi “theo thông tin có tại 10:30”. Chưa có dữ kiện để chọn biên nhận 081 hay 082 làm kết luận cuối cùng.

Tại 11:15, báo cáo phù hợp gồm:

| Chỉ tiêu | Giá trị | Giải thích |
|---|---:|---|
| Sự kiện lịch sử được tham chiếu | 1 | Cùng `DEMO-EVENT-081` |
| Mã bản ghi xác nhận | 1 | `DEMO-ACK-081` |
| Phiên bản bản ghi xác nhận | 2 | v1 và v2 |
| Lượt tiếp nhận bản ghi ACK | 3 | 09:20, 09:25, 10:10; không tính NOTE là ACK |
| Bản ghi ghi chú từ nguồn B | 1 | `DEMO-NOTE-081/v1` |
| Phiên rà soát đã ghi kết luận | 1 | `DEMO-REVIEW-081` |
| Vấn đề chưa giải quyết | 1 | `DEMO-ISSUE-081` |

Bảng chỉ đếm dữ liệu hành chính. Không có chỉ tiêu “số người nhận đã xác thực”.

### 9.3. Trách nhiệm tài chính được đọc từ sổ riêng

Nguồn tài chính giả lập cung cấp một dòng viện phí liên quan cùng lượt khám, tổng 600.000 đồng. Phần người bệnh chịu là 200.000 đồng, phần bên bảo hiểm giả lập chịu là 400.000 đồng. Đây là phân bổ đã được tình huống cho sẵn, không phải hướng dẫn xác định quyền lợi thực tế.

| Bên chịu khoản phí | Trách nhiệm theo dữ kiện | Đã thu theo sổ giả lập | Còn phải thu |
|---|---:|---:|---:|
| Người bệnh | 200.000 | 200.000 | 0 |
| Bên bảo hiểm giả lập | 400.000 | 250.000 | 150.000 |
| Tổng | 600.000 | 450.000 | 150.000 |

Đối chiếu số học: 200.000 + 400.000 = 600.000; 200.000 + 250.000 = 450.000; 600.000 − 450.000 = 150.000 đồng.

Vấn đề `DEMO-ISSUE-081` có thể được liên kết với một yêu cầu rà soát tài chính nếu có quyết định nghiệp vụ riêng, nhưng không tự đổi số tiền hoặc chuyển phần còn phải thu sang người bệnh. Bài học chỉ giữ các số liệu do nguồn tài chính đã cung cấp. Không có quy tắc tự thu, hoàn tiền, chấp thuận bảo hiểm hoặc thay đổi trách nhiệm chi trả chỉ từ trạng thái hồ sơ xác nhận.

### 9.4. Bộ yêu cầu nghiệm thu của sản phẩm đầu-cuối

Sản phẩm đầu ra là **bảng đối chiếu hành chính chụp tại 11:15 ngày D**, không phải biên nhận hay hồ sơ có thể dùng để nhận thuốc. Bảng chỉ tiêu ở mục 9.2, bảng tài chính ở mục 9.3 và các quy tắc dưới đây tạo thành một bộ đầu ra hoàn chỉnh cho bộ dữ liệu đã cho.

| Thành phần đầu ra | Nội dung tại 11:15 ngày D |
|---|---|
| Phạm vi | DEMO-EVENT-081; hồ sơ theo nguồn DEMO-RECORD-041; lượt khám DEMO-ENCOUNTER-061 |
| Bản ghi hiện có | DEMO-ACK-081/v2; bản trước DEMO-ACK-081/v1 vẫn giữ nguyên |
| Tham chiếu của ACK v2 | DEMO-RECEIPT-081 và DEMO-EVIDENCE-081/v1; đây là lời khẳng định của nguồn A, chưa giải quyết khác biệt với nguồn B |
| Kết luận lịch sử | DEMO-REVIEW-081 lúc 10:30, đích ACK v2 và EVIDENCE v1, phạm vi là liên kết đã xem |
| Tình trạng hiện tại | Có thông tin mâu thuẫn; DEMO-ISSUE-081 đang mở giữa RECEIPT-081 theo ACK v2 và RECEIPT-082 theo NOTE v1 |
| Chỉ tiêu | 1 sự kiện, 1 mã ACK, 2 phiên bản ACK, 3 lượt tiếp nhận ACK, 1 NOTE, 1 phiên rà soát đã kết luận, 1 vấn đề mở |
| Tài chính riêng | Người bệnh còn phải thu 0; bên bảo hiểm giả lập còn phải thu 150.000 đồng; tổng còn phải thu 150.000 đồng |
| Giới hạn kết luận | Chưa chọn biên nhận đúng; không kết luận danh tính, tính pháp lý hay thay đổi trách nhiệm tài chính |

**Các điểm phân tích thiết kế:**

1. **Tách khóa sự kiện khỏi khóa bản ghi và phiên bản:** Bộ ba nguồn, mã ACK và phiên bản giúp nhận biết lần nhập lại đúng bản đã có. Vì vậy mốc 09:25 tăng số lượt tiếp nhận nhưng không tăng sự kiện hoặc phiên bản. Nếu cùng khóa mà nội dung khác, ghi nhận bất nhất để rà soát, không áp dụng quy tắc nhập lặp im lặng.
2. **Ghim phiên bản trong kết luận và giữ hai cách đọc thời gian:** Kết luận 10:30 trỏ ACK v2 và EVIDENCE v1. Báo cáo chụp theo thông tin đã có lúc 10:30 khác báo cáo hiện tại 11:15; việc xuất hiện NOTE không sửa kết luận cũ thành kết luận về dữ liệu đến sau. Cách phân biệt tham chiếu một phiên bản với bản hiện hành cũng được mô tả trong [HL7 FHIR R4: References](https://hl7.org/fhir/R4/references.html).
3. **Lưu mâu thuẫn như đối tượng riêng:** ISSUE giữ cả hai lời khẳng định và phiên bản nguồn. Nhánh 11:00–11:15 là ngoại lệ cần biểu diễn ngay trên báo cáo hiện tại, không tự chọn nguồn đến sau làm đúng.
4. **Tách quyền xem khỏi nội dung và tách sổ tài chính:** Nhân sự tài chính dùng bảng tổng hợp cùng phần viện phí được phép xem. Việc không cho xem chi tiết bằng chứng không biến nó thành “bị thiếu”, và việc mở ISSUE không đổi khoản 150.000 đồng bên bảo hiểm còn phải trả theo dữ kiện.

| Mã | Given — dữ kiện ban đầu | When — biến động của dữ liệu giả lập | Then — đầu ra nghiệm thu |
|---|---|---|---|
| AC-01 | Nguồn A đã cung cấp ACK v1 lúc 09:20 | Bảng đối chiếu tiếp nhận lại đúng nội dung, nguồn và phiên bản lúc 09:25 | Hiển thị 2 lượt tiếp nhận ACK, 1 phiên bản và 1 sự kiện; vẫn thiếu liên kết bằng chứng |
| AC-02 | ACK v1 thiếu tham chiếu bằng chứng | Có ACK v2 lúc 10:10 bổ sung EVIDENCE v1 | Giữ v1, thêm v2 liên kết bản trước, tổng sự kiện vẫn là 1; mốc bổ sung không bị đẩy về 09:20 |
| AC-03 | REVIEW lúc 10:30 đã ghi đích ACK v2 và EVIDENCE v1 | NOTE từ nguồn B và ISSUE xuất hiện sau đó | Báo cáo 11:15 nêu mâu thuẫn đang mở; ảnh chụp 10:30 giữ đúng thông tin đã có khi đó; không chọn biên nhận thắng |
| AC-04 | Vai trò tài chính chỉ xem tổng hợp và sổ tài chính | Xuất bảng đối chiếu cho vai trò này | Chỉ có mã liên kết được phép, trạng thái tổng hợp, mốc chụp và số tiền từng bên; không kèm chi tiết người nhận hoặc bằng chứng |
| AC-05 | Trách nhiệm 200.000/400.000 và đã thu 200.000/250.000 đồng | Trạng thái hồ sơ chuyển sang có mâu thuẫn | Còn phải thu vẫn là 0/150.000 đồng, chưa có quyết định tài chính khác; không chuyển nợ sang người bệnh |
| AC-06 | Cùng nguồn, mã ACK và phiên bản đã có | Một lần tiếp nhận khác lại mang nội dung tham chiếu khác | Giữ hai nội dung theo nguồn tiếp nhận và ghi vấn đề dữ liệu; không ghi đè hoặc đếm thành sự kiện mới khi chưa có kết luận |

Các dòng When chỉ là dữ kiện để kiểm thử mô hình báo cáo trên bộ dữ liệu đóng. Chúng không yêu cầu thực hiện bàn giao, kiểm tra danh tính, sửa chứng từ hay thao tác thanh toán thật.

## 10. Các thay đổi ở quy trình lân cận ảnh hưởng thế nào?

Các nhánh dưới đây kiểm tra ranh giới liên kết dữ liệu, không mô tả cách thực hiện nghiệp vụ bên ngoài bài.

### 10.1. Phát hiện lịch hẹn trùng

Tập lịch hẹn xuất hiện thêm `DEMO-APPOINTMENT-052`, được nguồn đánh dấu cần rà soát trùng với 051. Thông tin này không làm tăng số sự kiện bàn giao lịch sử. Báo cáo xác nhận tiếp tục dựa vào mã sự kiện 081; quan hệ lịch hẹn được gắn trạng thái chưa rõ cho đến khi nguồn lịch hẹn cung cấp kết luận.

Không dùng hai lịch hẹn để suy ra hai lượt khám hoặc hai xác nhận. Khi liên kết lịch hẹn được đính chính, giữ lịch sử liên kết cũ để giải thích báo cáo đã phát hành trước đó.

### 10.2. Có quyết định gộp hồ sơ trùng

Nguồn quản trị hồ sơ cung cấp quyết định giả lập `DEMO-MERGE-041` đã được con người phê duyệt, liên kết hồ sơ cũ 041 sang hồ sơ chuẩn `DEMO-RECORD-042`. Bài này không quyết định hai hồ sơ có phải cùng một người, không hướng dẫn xác minh người thật và không thực hiện việc gộp.

Bản ghi xác nhận giữ mã hồ sơ theo nguồn tại thời điểm nhập; lớp liên kết hiện hành chỉ rõ quan hệ sang 042 và quyết định tham chiếu. Không xóa mã 041 khỏi lịch sử, không tạo bản xác nhận mới cho cùng sự kiện và không tự mở rộng quyền xem cho mọi vai trò có quyền xem hồ sơ 042.

### 10.3. Hủy một dịch vụ đã thu tiền

Một dòng dịch vụ **khác** trong cùng lượt khám, `DEMO-CHARGE-099`, có dữ kiện độc lập: tổng 150.000 đồng, người bệnh chịu 50.000 đồng và bên bảo hiểm giả lập chịu 100.000 đồng. Đã thu 50.000 đồng từ người bệnh; bên bảo hiểm chưa thanh toán.

Nguồn tài chính sau đó cung cấp ba sự kiện hành chính đã hoàn tất: hủy toàn bộ dòng 099, điều chỉnh giảm trách nhiệm tương ứng 50.000 và 100.000 đồng, hoàn 50.000 đồng cho người bệnh. Theo dữ kiện này, dòng 099 có phí ròng 0, tiền thu ròng sau hoàn 0 và còn phải thu 0.

Đây là các kết quả lịch sử được cho sẵn, không phải lệnh hoàn tiền hoặc quy tắc đủ điều kiện hủy. Chúng không hủy sự kiện 081 và không thay bảng 600.000 đồng ở mục 9.3, vì đó là một dòng phí khác. Không cộng hai ca thành một rồi gán biến động cho bản ghi xác nhận.

### 10.4. Điều chỉnh kết quả có lưu vết

Nguồn kết quả cung cấp `DEMO-RESULT-071/v2` thay v1, kèm lý do điều chỉnh hành chính giả lập và quan hệ phiên bản. Nội dung kết quả không thuộc bài này.

Nếu một bản ghi rà soát trước đây có tham chiếu v1, tham chiếu lịch sử đó vẫn giữ nguyên. Nếu báo cáo mới cần nêu kết quả hiện hành, báo cáo phân biệt “phiên bản hiện hành” với “phiên bản đã tham chiếu khi rà soát”. Không viết lại lịch sử 10:30 thành v2 và không suy ra cần phát sinh sự kiện bàn giao khác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Hậu quả đối với hồ sơ | Cách sửa trong yêu cầu |
|---|---|---|
| Dùng một cờ “đã nhận” cho mọi lớp | Người đọc hiểu quá mức bằng chứng đang có | Đặt tên hẹp cho trạng thái, hiển thị phạm vi và giới hạn |
| Coi mã người nhận giả lập là danh tính đã xác thực | Biến nhãn dữ liệu thành kết luận không có căn cứ | Chỉ ghi “vai trò theo nguồn”, không bổ sung kết luận về người thật |
| Lấy thời điểm nhập làm thời điểm sự kiện | Sai lịch sử và báo cáo theo kỳ | Tách mốc sự kiện, tiếp nhận và rà soát |
| Ghi đè tham chiếu bằng chứng cũ | Không tái dựng được thông tin đã dùng khi kết luận | Giữ phiên bản và quan hệ bản trước |
| Nhập lặp làm tăng số sự kiện | Báo cáo sai khối lượng | Tách bộ đếm lượt tiếp nhận, phiên bản và sự kiện |
| Chọn nguồn đến sau làm đúng | Che mâu thuẫn chưa được giải quyết | Lưu cả hai lời khẳng định và mở vấn đề dữ liệu |
| Kết luận cũ không có phiên bản đích | Không biết người rà soát đã xem bản nào | Gắn kết luận với phiên bản cụ thể |
| Nhân sự tài chính mặc nhiên xem mọi chi tiết | Lộ dữ liệu không cần cho công việc | Chia màn hình và phạm vi theo vai trò |
| Có chứng từ là tự đổi trách nhiệm chi trả | Sai phần mỗi bên chịu | Đọc trách nhiệm từ dữ liệu tài chính độc lập |
| Gộp hồ sơ là xóa mã cũ | Mất nguồn gốc và khó giải thích báo cáo cũ | Giữ mã lịch sử và tham chiếu quyết định đã phê duyệt |

## Bài thực hành

### Bài 1: đọc đúng một báo cáo theo thời điểm

Dữ kiện riêng cho bài: sự kiện giả lập 081 do nguồn báo lúc 09:00; ACK v1 thiếu bằng chứng được nhập lúc 09:20 và nhập lại đúng nội dung lúc 09:25; ACK v2 bổ sung EVIDENCE v1 lúc 10:10; REVIEW lúc 10:30 kết luận liên kết nhất quán đối với ACK v2 và EVIDENCE v1; NOTE lúc 11:00 nêu biên nhận khác; ISSUE mở lúc 11:15 chưa có kết luận. Đây là bản tóm tắt dữ kiện mục 9, không bổ sung sự kiện mới.

Lập bảng tại 09:25, 10:30 và 11:15 với các cột:

- Số mã sự kiện lịch sử.
- Số phiên bản ACK đã tiếp nhận.
- Trạng thái hồ sơ tại thời điểm đó.
- Phiên bản bằng chứng đã được phiên rà soát tham chiếu, nếu có.
- Điều chưa đủ dữ kiện để kết luận.

Giải thích vì sao bản nhập lại lúc 09:25 không làm tăng số sự kiện và vì sao kết luận 10:30 vẫn cần giữ khi có thông tin mới lúc 11:00.

### Bài 2: quyền xem và tính độc lập tài chính

Dữ kiện riêng cho bài: dòng viện phí giả lập 600.000 đồng; người bệnh chịu 200.000 và đã nộp đủ 200.000 đồng; bên bảo hiểm giả lập chịu 400.000 và đã trả 250.000 đồng. Hồ sơ hành chính có mâu thuẫn tham chiếu chưa giải quyết, không có quyết định điều chỉnh tài chính nào. Nhân sự tài chính chỉ được cấp quyền xem trạng thái tổng hợp, mã liên kết cần thiết và dòng viện phí này. Người này không có quyền xem chi tiết tham chiếu người nhận.

Hãy đề xuất nội dung báo cáo đủ cho việc đối chiếu 150.000 đồng còn phải thu mà không lộ các chi tiết ngoài phạm vi. Nêu rõ vì sao báo cáo không được diễn giải phần còn phải thu thành khoản người bệnh còn nợ.

### Bài 3: giải thích thay đổi mà không viết lại quá khứ

Dữ kiện riêng cho bài: tại ngày D, REVIEW-081 lúc 10:30 đã trỏ ACK-081/v2 và EVIDENCE-081/v1; ISSUE-081 mở lúc 11:15 do ACK tham chiếu RECEIPT-081 còn NOTE nguồn B tham chiếu RECEIPT-082. Giả sử tại ngày D+1, nguồn cung cấp `DEMO-ACK-081/v3` kèm một kết luận giải quyết `DEMO-ISSUE-081` và tham chiếu tới `DEMO-EVIDENCE-081/v2`. Không có dữ kiện khác.

Hãy liệt kê thông tin còn thiếu để mô tả chính xác bản v3, đặc biệt là lý do, phạm vi kết luận và quan hệ với hai biên nhận mâu thuẫn. Không tự chọn biên nhận đúng. Mô tả cách một báo cáo hiện tại và một báo cáo chụp tại 10:30 ngày D có thể cho kết quả khác nhau nhưng vẫn bảo toàn lịch sử.

### Bài 4: thiết kế nghiệm thu cho một tập dữ liệu độc lập

Bộ dữ liệu giả lập này độc lập với sự kiện 081: nguồn C cung cấp ACK-091/v1 lúc 13:00 cho sự kiện lịch sử đóng DEMO-EVENT-091, chưa có tham chiếu bằng chứng; lúc 13:05 nhận lại đúng bản đó; lúc 13:10 nhận ACK-091/v2 bổ sung DEMO-EVIDENCE-091/v1 và liên kết v1. Chưa có kết luận rà soát. Vai trò DEMO-REVIEWER-091 là người đề xuất điều chỉnh; quy ước bài không cho người đề xuất tự chốt đề xuất của mình. Lúc 13:20 phạm vi tài chính bị thu hẹp từ xem chi tiết tham chiếu xuống chỉ xem tổng hợp; nhật ký truy cập trước đó đều thuộc hoạt động được phép.

Đầu ra: (a) các bộ đếm sự kiện, mã ACK, phiên bản ACK, lượt tiếp nhận ACK và phiên rà soát đã kết luận tại 13:20; (b) năm tiêu chí Given–When–Then lần lượt bao phủ nhập lại, bổ sung phiên bản, tự chốt đề xuất, báo cáo sau thu hẹp quyền, bảo toàn nhật ký. Không yêu cầu thao tác trên hệ thống thật.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng đọc theo thông tin đã có tại từng mốc:

| Mốc ngày D | Sự kiện | Phiên bản ACK | Trạng thái hồ sơ | Bằng chứng được REVIEW tham chiếu | Chưa thể kết luận |
|---|---:|---:|---|---|---|
| 09:25 | 1 | 1 | Thiếu liên kết bằng chứng | Chưa có REVIEW | Chưa có tham chiếu bằng chứng và chưa có kết luận rà soát |
| 10:30 | 1 | 2 | Liên kết nhất quán trong phạm vi đã xem | EVIDENCE-081/v1, cùng ACK-081/v2 | Không suy ra danh tính thực hoặc tính pháp lý từ kết luận liên kết |
| 11:15 | 1 | 2 | Có thông tin mâu thuẫn, ISSUE đang mở | REVIEW cũ vẫn trỏ EVIDENCE-081/v1 và ACK-081/v2 | Chưa đủ cơ sở chọn RECEIPT-081 hay RECEIPT-082 |

09:25 chỉ là tiếp nhận lại bản v1 cùng nguồn, không phải sự kiện hoặc phiên bản mới. REVIEW 10:30 phải giữ vì nó mô tả dữ liệu đã được xem trước khi NOTE đến; xóa REVIEW sẽ mất khả năng giải thích báo cáo cũ.

**Bài 2.** Báo cáo được phép chứa mã liên kết tài chính/lượt khám trong phạm vi, mốc chụp, trạng thái tổng hợp “có mâu thuẫn hồ sơ, chưa có quyết định tài chính mới”, cùng bảng sau:

| Bên chịu | Trách nhiệm | Đã thu | Còn phải thu |
|---|---:|---:|---:|
| Người bệnh | 200.000 | 200.000 | 0 |
| Bảo hiểm giả lập | 400.000 | 250.000 | 150.000 |
| Tổng | 600.000 | 450.000 | 150.000 |

Loại khỏi báo cáo chi tiết tham chiếu người nhận, nhãn bằng chứng và nội dung nguồn mà vai trò không được xem. Không ghi “bằng chứng thiếu” chỉ vì bị hạn chế xem. Khoản 150.000 là 400.000 trừ 250.000 thuộc bên bảo hiểm; không có dữ kiện cho phép chuyển nó sang người bệnh.

**Bài 3.** Còn thiếu: nguồn và mốc tiếp nhận v3; bản trước mà v3 thay; lý do điều chỉnh; phiên bản đích và phạm vi của kết luận mới; vai trò cùng mốc ghi kết luận; quan hệ cụ thể với hai biên nhận; cách kết luận xử lý từng lời khẳng định; liên kết kết luận mới với ISSUE-081. Việc chỉ nói “kèm kết luận giải quyết” không đủ để mô tả nội dung giải quyết hoặc chọn biên nhận đúng.

Có thể ghi nhận rằng nguồn đã cung cấp v3 và một kết luận giải quyết, nhưng phải nêu rõ các chi tiết còn thiếu; không tự suy diễn kết quả. Báo cáo hiện tại D+1 phân biệt v3/EVIDENCE v2 với kết luận cũ và ghi tình trạng thông tin bổ sung. Báo cáo chụp 10:30 ngày D vẫn chỉ có ACK v2, EVIDENCE v1 và REVIEW khi đó; không chèn v3 hay vấn đề đến sau vào ảnh chụp theo thông tin đã có. Cả hai dùng cùng mã sự kiện, vì bản mới sửa hiểu biết về hồ sơ chứ không tạo sự kiện bàn giao khác.

**Bài 4.** Tại 13:20: 1 sự kiện, 1 mã ACK, 2 phiên bản ACK, 3 lượt tiếp nhận ACK, 0 phiên rà soát đã kết luận. Không đếm người đề xuất như một phiên kết luận hoàn tất.

| Tiêu chí | Given | When | Then |
|---|---|---|---|
| Nhập lại | Đã có ACK-091/v1 từ nguồn C | Có lại đúng bản đó lúc 13:05 | Tăng lượt tiếp nhận lên 2; vẫn 1 sự kiện và 1 phiên bản |
| Bổ sung | v1 chưa có bằng chứng | Có v2 lúc 13:10 với EVIDENCE-091/v1 | Giữ v1, thêm quan hệ v2 về v1; có 2 phiên bản, không tự có REVIEW |
| Tách vai trò | DEMO-REVIEWER-091 là người đề xuất | Đặc tả nhận yêu cầu người này tự chốt | Không ghi kết luận hoàn tất từ yêu cầu đó; ghi nhận kết quả kiểm soát và chờ vai trò độc lập theo quy ước |
| Thu hẹp quyền | Phạm vi tài chính chỉ còn tổng hợp lúc 13:20 | Lập báo cáo mới cho vai trò tài chính | Không có chi tiết tham chiếu, cả trong phần xuất; không gắn nhãn thiếu bằng chứng do không được xem |
| Bảo toàn lịch sử | Nhật ký trước 13:20 ghi các truy cập đã được phép | Phạm vi truy cập thay đổi | Giữ nhật ký cũ trong phạm vi bảo vệ riêng; quyền mới không xóa hoặc sửa hoạt động quá khứ |

Các điều kiện Then kiểm tra mô hình dữ liệu và quyền của báo cáo, không cho phép thực hiện cấp phát hay xác minh người nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cần tách mã sự kiện lịch sử khỏi mã bản ghi ACK?
2. Một nhật ký “đã xem hồ sơ” có thể thay tham chiếu bằng chứng hoặc kết luận rà soát không? Vì sao?
3. “Không có quyền xem chi tiết” khác “chưa có tham chiếu bằng chứng” ở đâu?
4. Tại sao nguồn gửi bản ghi sau không mặc nhiên đáng tin hơn nguồn đến trước?
5. Quyết định gộp hồ sơ đã được nguồn báo là có con người phê duyệt cho phép xóa mã hồ sơ cũ và mở mọi quyền xem không?
6. Khi kết quả v2 thay v1, báo cáo hiện hành và kết luận lịch sử đang trỏ v1 nên được thể hiện thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Một sự kiện có nhiều bản ghi hoặc phiên bản.** Tách khóa giúp không đếm việc nhập lại hay bổ sung phiên bản thành sự kiện mới và vẫn lần được nguồn khẳng định.
2. **Không.** Nhật ký chứng minh một hoạt động truy cập đã được hệ thống ghi nhận; tham chiếu bằng chứng và kết luận rà soát nói về các đối tượng, phiên bản và phạm vi khác. Dùng thay nhau sẽ làm người đọc suy luận vượt dữ kiện.
3. **Một bên là giới hạn quyền; bên kia là thiếu liên kết trong tập dữ liệu.** Báo cáo cho người thiếu quyền chỉ nêu phạm vi bị hạn chế theo thiết kế, không biến điều đó thành kết luận rằng dữ liệu không tồn tại.
4. **Thời điểm tiếp nhận chỉ nói khi hệ thống biết thông tin.** Hai lời khẳng định có thể mâu thuẫn; cần giữ nguồn, phiên bản và vấn đề mở cho tới khi có kết luận hành chính đúng phạm vi, thay vì chọn bản mới nhất.
5. **Không.** Giữ mã theo nguồn để tái dựng lịch sử, bổ sung liên kết hiện hành và quyết định tham chiếu. Quyền xem cần đánh giá theo vai trò và phạm vi được cấp, không được kế thừa tràn chỉ vì hai mã hồ sơ liên kết.
6. **Hiển thị tách hai ngữ nghĩa.** Báo cáo hiện hành có thể nêu v2 khi được nguồn cung cấp và được phép xem; kết luận cũ vẫn trỏ v1 đã được dùng khi rà soát. Thay v1 trong kết luận cũ sẽ tạo lịch sử sai về dữ liệu mà người rà soát đã có.

</details>

## Checklist nghiệm thu

- [ ] Bản ghi được gắn đúng sự kiện lịch sử đóng; không có yêu cầu tái thực hiện bàn giao hoặc xác thực danh tính thật.
- [ ] Tách được mã sự kiện, mã ACK, phiên bản ACK, tham chiếu bằng chứng và phiên rà soát.
- [ ] Mốc sự kiện theo nguồn, mốc tiếp nhận và mốc rà soát không bị thay thế cho nhau; có quy ước múi giờ cho dữ liệu.
- [ ] Nhập lại cùng bản chỉ tăng số lượt tiếp nhận; khác nội dung dưới cùng nguồn/mã/phiên bản được nêu thành vấn đề, không ghi đè im lặng.
- [ ] Bằng chứng bổ sung tạo vết phiên bản mới, giữ bản trước và mốc thông tin thực sự đến.
- [ ] Mỗi kết luận ghi rõ phiên bản đích, phạm vi, vai trò, thời điểm; ảnh chụp quá khứ không chứa dữ kiện đến sau.
- [ ] Mâu thuẫn tham chiếu giữ cả hai lời khẳng định và ISSUE; nhãn hiện tại không che vấn đề đang mở.
- [ ] Quyền xem, đề xuất và ghi kết luận tách biệt; người đề xuất không tự chốt theo quy ước bài.
- [ ] Báo cáo sau thu hẹp quyền không lộ chi tiết ngoài phạm vi; nhật ký truy cập lịch sử được giữ trong phạm vi bảo vệ riêng.
- [ ] Mỗi bên có trách nhiệm, đã thu và còn phải thu riêng; tổng 600.000/450.000/150.000 đồng được đối chiếu và không tự chuyển nợ do ISSUE.
- [ ] Nhánh lịch hẹn trùng, liên kết hồ sơ đã gộp, dòng 099 hủy/hoàn và kết quả v2 giữ ranh giới đối tượng, không sửa lịch sử sự kiện 081.
- [ ] Dữ liệu chỉ chứa nhãn giả lập, không mẫu chứng từ/chữ ký, thông tin nhận dạng thực hoặc nội dung chẩn đoán/điều trị.

## Ghi nhớ

Một mã sự kiện có thể gắn nhiều phiên bản hồ sơ; bản nhập lặp không tạo sự kiện mới; kết luận rà soát cần trỏ đúng phiên bản; thiếu quyền xem không đồng nghĩa thiếu bằng chứng; tranh chấp chứng từ không tự quyết định phần viện phí mỗi bên chịu.

## Tài liệu tham khảo

- [HL7 FHIR R4, Provenance, mục Scope and Usage và Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html): tham khảo việc mô tả nguồn gốc và quan hệ với phiên bản tài nguyên.
- [HL7 FHIR R4, AuditEvent, mục Scope and Usage và Background and Context](https://hl7.org/fhir/R4/auditevent.html): tham khảo phân biệt nhật ký truy cập, hoạt động hệ thống với thông tin nguồn gốc của bản ghi.

- [HL7 FHIR R4, References, mục Literal References và tham chiếu tới phiên bản cụ thể](https://hl7.org/fhir/R4/references.html): tra cứu cách phân biệt tham chiếu phiên bản đã dùng cho truy vết với tham chiếu tới bản hiện hành.

Ba nguồn chính thức đã được mở để đối chiếu khái niệm. Các mã, trạng thái, phân quyền và số liệu của bài là thiết kế học tập, không phải cấu hình FHIR, hướng dẫn vận hành cấp phát, quy trình xác thực danh tính, quy định bảo hiểm hoặc tư vấn pháp lý. Bài học chỉ phân tích hồ sơ hành chính của sự kiện lịch sử đã được cung cấp.
