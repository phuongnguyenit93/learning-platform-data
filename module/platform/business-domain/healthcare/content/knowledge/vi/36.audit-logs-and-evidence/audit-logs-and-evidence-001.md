# Nhật ký xem hồ sơ và khác biệt với lịch sử sửa nội dung

> **Trọng tâm:** Phân biệt bằng chứng về việc một đối tượng đã được xem với bằng chứng về việc nội dung của đối tượng đã thay đổi. Không dùng lịch sử sửa để trả lời thay cho nhật ký xem, cũng không suy ra thay đổi nội dung chỉ từ một lần xem được ghi nhận.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chọn đúng loại bằng chứng cho các câu hỏi “đã xem gì?”, “đã sửa gì?” và “được phép làm gì?”.
2. Tách hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định dịch vụ và kết quả trong một bảng đối chứng.
3. Phân biệt yêu cầu xem, việc cung cấp dữ liệu được xác nhận và hành động đọc hiểu của con người.
4. Viết yêu cầu nghiệp vụ có xét đúng phiên bản, phạm vi được cung cấp, vai trò và giới hạn của bằng chứng.
5. Giải thích vì sao gộp hồ sơ, hủy dịch vụ hoặc thay bản kết quả không được làm mất dấu những sự kiện trước đó.

Bài học thuộc phạm vi phân tích vận hành cơ sở y tế. Các đối tượng từ đặt lịch, tiếp nhận, quản lý lượt khám, yêu cầu dịch vụ, trả kết quả đến viện phí cần được phân biệt khi đối chứng. Bài chỉ bàn về yêu cầu nghiệp vụ và cách diễn đạt kết luận có giới hạn. Không trình bày triển khai nhật ký, cấu hình quyền, cách truy cập hệ thống hay hướng dẫn chẩn đoán, điều trị.

Tất cả mã vai trò, đối tượng, phiên bản và phiếu đối chứng dưới đây đều là ký hiệu lớp học. Không có hồ sơ, tài khoản, dữ liệu sức khỏe hoặc giao dịch thanh toán thật. Các quy tắc tình huống là giả định để học, không phải chính sách pháp lý hay chính sách của một cơ sở cụ thể.

## 1. Hai câu hỏi khác nhau cần hai loại lịch sử

### 1.1. Nhật ký xem trả lời câu hỏi nào?

Ở mức nghiệp vụ, **nhật ký xem hồ sơ** là bằng chứng về các sự kiện yêu cầu hoặc cung cấp thông tin để xem trong phạm vi được quy định. Một dòng bằng chứng cần được đọc theo ý nghĩa đã thống nhất: yêu cầu đã được gửi, yêu cầu bị từ chối, hay một phạm vi thông tin cụ thể đã được cung cấp thành công.

Một yêu cầu bị từ chối không chứng minh người yêu cầu đã nhận dữ liệu. Ngược lại, bằng chứng hệ thống đã cung cấp thông tin cũng không đủ để xác nhận một người đã nhìn thấy, đọc hết, hiểu hoặc ghi nhớ thông tin đó. Vì vậy, báo cáo nên nói đúng điều có thể chứng minh, chẳng hạn “đã cung cấp bản tóm tắt hành chính”, thay vì “đã đọc toàn bộ hồ sơ”.

### 1.2. Lịch sử sửa nội dung trả lời câu hỏi nào?

**Lịch sử sửa nội dung** giúp xác định đối tượng đã thay đổi như thế nào giữa các phiên bản: phần nào thay đổi, lý do nghiệp vụ, bên chịu trách nhiệm, trạng thái phê duyệt và quan hệ giữa bản trước với bản sau.

Một lần xem thông tin không nhất thiết tạo phiên bản nội dung mới. Một bản mới cũng có thể được tạo bởi quy trình nghiệp vụ đã được phê duyệt, không phải bởi người vừa có lần xem gần nhất. Do đó không được chọn “người xem cuối cùng” làm “người sửa” nếu thiếu bằng chứng về thay đổi.

### 1.3. Bảng phân biệt

| Góc nhìn | Nhật ký xem | Lịch sử sửa nội dung |
|---|---|---|
| Câu hỏi chính | Ai hoặc bên nào được ghi nhận đã yêu cầu/được cung cấp phạm vi thông tin nào? | Nội dung hoặc trạng thái nghiệp vụ nào đã đổi giữa các phiên bản? |
| Ví dụ lớp học | Vai trò `DEMO-TN` được cung cấp phần hành chính của `DEMO-HS-A` | Lịch hẹn `DEMO-LH-A` chuyển từ bản 1 sang bản 2 sau phê duyệt đổi lịch |
| Đối tượng cần rõ | Đối tượng được xem và phạm vi cung cấp; phiên bản nếu bằng chứng xác nhận | Đối tượng bị thay đổi, phiên bản trước/sau và phạm vi thay đổi |
| Một lần xem thành công | Có thể là sự kiện cần đối chứng | Không tự tạo ra thay đổi nội dung |
| Một thay đổi được duyệt | Có thể có bằng chứng truy cập liên quan, nhưng cần đối chiếu riêng | Là trọng tâm của chuỗi thay đổi |
| Điều không tự chứng minh | Người đó đã hiểu dữ liệu; truy cập có đúng mục đích; có sửa nội dung hay không | Ai đã xem các bản trước; mọi lần cung cấp dữ liệu; người xem có đúng quyền hay không |

Theo cách phân tách khái niệm của HL7 FHIR R4, AuditEvent phục vụ ghi nhận sự kiện để đối chứng, còn Provenance mô tả bối cảnh hình thành hoặc thay đổi tài nguyên. Hai loại thông tin có thể giao nhau. Vì vậy không nên coi AuditEvent chỉ chứa sự kiện xem, hoặc coi Provenance là danh sách đầy đủ những người đã xem. [HL7 FHIR R4: AuditEvent](https://www.hl7.org/fhir/R4/auditevent.html), [HL7 FHIR R4: Provenance](https://www.hl7.org/fhir/R4/provenance.html).

Trong bài, “nhật ký xem” chỉ là góc nhìn nghiệp vụ dành cho sự kiện xem; “lịch sử sửa” là góc nhìn theo thay đổi phiên bản. Các bảng tình huống không phải biểu mẫu hay cấu trúc triển khai bắt buộc của FHIR.

## 2. Định danh đúng đối tượng trước khi đối chứng

Một mã hồ sơ xuất hiện trong nhiều hoạt động không làm các hoạt động đó trở thành cùng một đối tượng.

| Đối tượng giả lập | Ý nghĩa trong vận hành | Câu hỏi đối chứng phù hợp |
|---|---|---|
| `DEMO-HS-A` | Hồ sơ định danh giả lập và quan hệ đến các hoạt động | Phần hành chính của hồ sơ đã được cung cấp cho vai trò nào? |
| `DEMO-LH-A` | Lịch hẹn dự kiến | Ai được cung cấp thông tin đặt lịch? Bản lịch nào đã được điều chỉnh? |
| `DEMO-LK-A` | Lượt tiếp nhận/thực hiện nghiệp vụ tại cơ sở | Lượt đã được tạo chưa, hay mới có lịch hẹn? |
| `DEMO-CD-A` | Chỉ định/yêu cầu thực hiện dịch vụ giả lập | Trạng thái yêu cầu thay đổi ra sao? |
| `DEMO-KQ-A` | Bản kết quả giả lập, không chứa thông tin chuyên môn | Bản nào đã phát hành, bản nào thay thế và bản nào được cung cấp? |
| `DEMO-PVP-A` | Phiếu viện phí giả lập | Phần trách nhiệm chi trả nào đã được hiển thị hoặc điều chỉnh? |

Ba ranh giới cần giữ:

- Xem hồ sơ định danh không có nghĩa đã xem mọi lịch hẹn, lượt khám, chỉ định và kết quả liên quan.
- Đổi lịch hẹn không tự chứng minh lượt khám đã diễn ra hoặc kết quả đã được tạo.
- Xem phiếu viện phí không có nghĩa được xem kết quả, được sửa trách nhiệm chi trả hoặc được duyệt hoàn tiền.

Khi ghi nhận “xem một phần”, phải nêu tên phần bằng ngôn ngữ nghiệp vụ đã thỏa thuận. Không tự mở rộng “tóm tắt hành chính” thành “toàn bộ hồ sơ”.

## 3. Quyền, mục đích và bằng chứng là ba lớp riêng

Nhật ký là đầu vào cho việc đánh giá, không phải giấy cho phép. Để đánh giá một lần cung cấp thông tin, cần đối chiếu ít nhất ba lớp:

1. **Quyền tại thời điểm liên quan:** vai trò được giao có được xem loại đối tượng và phạm vi đó không?
2. **Mục đích và nhiệm vụ:** lần xem có gắn với nhiệm vụ đã được phân công và căn cứ sử dụng phù hợp không?
3. **Bằng chứng sự kiện:** có xác nhận việc yêu cầu, từ chối hay cung cấp thông tin nào, cho phiên bản nào?

Nếu có điều kiện về đồng thuận hoặc giới hạn sử dụng theo chính sách của tình huống, điều kiện đó cần được xem xét riêng. Một dòng “thành công” không tự chứng minh mọi điều kiện đều đã đáp ứng. Cũng không thể dùng quyền đang có hôm nay để kết luận về một sự kiện trong quá khứ.

### 3.1. Ma trận quyền giả định của lớp học

| Vai trò giả lập | Phạm vi được giao trong tình huống | Ngoài phạm vi được giao |
|---|---|---|
| `DEMO-TN` – tiếp nhận | Tóm tắt hành chính và trạng thái lịch hẹn của nhiệm vụ được phân công | Nội dung kết quả; điều chỉnh khoản hoàn |
| `DEMO-KQ` – quản lý phát hành kết quả | Trạng thái và phiên bản bản kết quả trong nhiệm vụ được giao | Tự duyệt hoàn tiền hoặc tự gộp hồ sơ |
| `DEMO-VP` – viện phí | Phiếu viện phí và phần trách nhiệm chi trả cần cho đối soát | Nội dung kết quả; tự mở rộng phạm vi hồ sơ |
| `DEMO-DC` – đối chứng | Bản đối chứng tối thiểu đã được phê duyệt cho một vụ việc | Toàn bộ dữ liệu nguồn không liên quan; tự sửa chứng cứ |

Đây không phải ma trận quyền dùng cho cơ sở thật. Khi phân tích một dự án, các chủ thể có thẩm quyền phải xác nhận phạm vi và điều kiện áp dụng. Quyền xem bản đối chứng cũng cần được phân biệt với quyền xem hồ sơ gốc. Nhật ký có thể tiết lộ quan hệ nghiệp vụ, nên báo cáo đối chứng chỉ nên chứa phần cần cho người được nhận.

## 4. Thông tin nghiệp vụ cần làm rõ trong bản đối chứng

Bảng sau là danh sách câu hỏi khi xác định yêu cầu, không phải thiết kế cơ sở dữ liệu hay hướng dẫn tạo nhật ký.

| Nhóm câu hỏi | Cần làm rõ | Khi còn thiếu |
|---|---|---|
| Sự kiện | Đây là yêu cầu xem, từ chối hay cung cấp thông tin đã được xác nhận? | Không gom tất cả thành “đã xem” |
| Chủ thể | Bên khởi xướng, bên nhận và vai trò có phân biệt được không? | Không mặc định bên khởi xướng chính là người nhận |
| Đối tượng | Là hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả hay phiếu viện phí? | Không suy từ đối tượng cha sang toàn bộ đối tượng con |
| Phạm vi | Đã cung cấp tóm tắt, trạng thái hay nội dung được phép nào? | Ghi rõ phạm vi chưa xác định |
| Phiên bản | Bằng chứng chỉ rõ bản nào hay chỉ biết mã đối tượng? | Không tự gắn với bản hiện hành |
| Mốc thời gian | Mốc xảy ra hoạt động và mốc ghi nhận có được phân biệt không? | Không suy thứ tự chắc chắn khi chưa đủ căn cứ |
| Căn cứ đối chiếu | Nhiệm vụ, quy tắc quyền và phê duyệt nào liên quan? | Tách “có sự kiện” khỏi “đã xác nhận phù hợp” |
| Độ đầy đủ | Bản đối chứng bao phủ phạm vi nào, có phần chưa được xác nhận không? | Không dùng sự vắng mặt của một dòng làm bằng chứng tuyệt đối |

FHIR R4 phân biệt thời gian hoạt động với thời gian sự kiện được ghi nhận; mô tả tham chiếu đối tượng cũng lưu ý tính cụ thể theo phiên bản. Đây là cơ sở tham khảo cho hai câu hỏi đối chứng, không phải yêu cầu triển khai trong bài. [HL7 FHIR R4: AuditEvent – Detailed Descriptions](https://www.hl7.org/fhir/R4/auditevent-definitions.html).

Không cần chép nội dung kết quả hoặc toàn bộ hồ sơ vào báo cáo để biết “đã cung cấp bản nào”. Trong mô hình lớp học, mã đối tượng, phiên bản và nhãn phạm vi đã đủ phục vụ câu hỏi. Nếu cần đánh giá nội dung thay đổi, đó là một phạm vi đối chứng riêng được phê duyệt, không mặc nhiên mở rộng từ việc xem nhật ký.

## 5. Sản phẩm mẫu: bản kết quả thay thế nhưng lịch sử xem vẫn độc lập

### 5.1. Dữ kiện

Cơ sở giả lập đang đối chứng việc phát hành một tài liệu kết quả. Bài không có kết quả chuyên môn, chỉ có trạng thái phiên bản.

- `DEMO-HS-A` là hồ sơ giả lập.
- `DEMO-LH-A` là lịch hẹn; `DEMO-LK-A` là lượt tiếp nhận được tạo theo quy trình riêng.
- `DEMO-CD-A` là yêu cầu dịch vụ của lượt này.
- `DEMO-KQ-A` có bản 1 đã phát hành. Sau đó có bản 2 thay thế sau phê duyệt điều chỉnh nhãn trình bày; không thay đổi hay diễn giải dữ liệu chuyên môn trong tình huống.
- Các nhãn `M1` đến `M6` dưới đây chỉ là thứ tự được cho sẵn của bài tập, không phải giờ hoặc dấu thời gian hệ thống.

### 5.2. Bảng bằng chứng được cung cấp cho lớp

| Mốc | Phiếu bằng chứng giả lập | Dữ kiện đã được xác nhận | Dữ kiện chưa được xác nhận |
|---|---|---|---|
| M1 | `DEMO-BC-01` | `DEMO-TN` được cung cấp tóm tắt hành chính của `DEMO-HS-A` | Không có xác nhận cung cấp kết quả |
| M2 | `DEMO-BC-02` | `DEMO-KQ` được cung cấp `DEMO-KQ-A`, bản 1, trong nhiệm vụ phát hành | Không chứng minh vai trò này sửa tài liệu |
| M3 | `DEMO-BC-03` | Lịch sử thay đổi ghi nhận bản 1 được thay bởi bản 2; có lý do và phê duyệt giả lập `DEMO-PD-01` | Chưa có bằng chứng bản 2 được cung cấp cho bên khác |
| M4 | `DEMO-BC-04` | Yêu cầu xem kết quả của `DEMO-VP` bị từ chối trong tình huống | Không có xác nhận cung cấp dữ liệu kết quả |
| M5 | `DEMO-BC-05` | `DEMO-VP` được cung cấp phần trách nhiệm chi trả của `DEMO-PVP-A` | Không có quyền sửa khoản chi trả chỉ từ sự kiện này |
| M6 | `DEMO-BC-06` | Có xác nhận cung cấp `DEMO-KQ-A` cho `DEMO-KQ` trong nhiệm vụ được giao | Phiếu không chỉ rõ phiên bản đã cung cấp |

### 5.3. Cách lập kết luận có giới hạn

**Câu hỏi 1: Tiếp nhận đã xem bản kết quả nào?**

Từ bảng, chỉ xác nhận `DEMO-TN` được cung cấp phần hành chính. Chưa có bằng chứng để kết luận vai trò này được cung cấp bản kết quả nào. Không đổi câu trả lời thành “chắc chắn chưa từng xem”, vì phạm vi bằng chứng của bài không chứng minh toàn bộ mọi hoạt động có thể có.

**Câu hỏi 2: Ai đã làm thay đổi tài liệu?**

Cần đối chiếu chuỗi thay đổi và phê duyệt `DEMO-PD-01`, không chọn người xem ở M2. Dữ kiện M3 chưa nêu mã bên thực hiện thay đổi, nên chưa đủ để gán trách nhiệm cho một chủ thể cụ thể. Có phê duyệt cũng không đồng nghĩa người phê duyệt là người thực hiện.

**Câu hỏi 3: Sau khi có bản 2, lần cung cấp ở M2 có trở thành cung cấp bản 2 không?**

Không. M2 vẫn gắn với bản 1. Việc bản 2 trở thành bản hiện hành không viết lại nội dung của bằng chứng lịch sử. Quan hệ bản thay thế cần được giữ để giải thích bản 1 đã tồn tại và từng được cung cấp.

**Câu hỏi 4: M6 có đủ chứng minh đã cung cấp bản 2 không?**

Chưa đủ. M6 không chỉ rõ phiên bản. Trong phạm vi bài, kết luận phải là “có cung cấp tài liệu, chưa xác định bản”. Không lấy bản hiện hành ở thời điểm lập báo cáo để lấp khoảng trống.

**Câu hỏi 5: Có thể kết luận viện phí đã xem kết quả từ M4 và M5 không?**

Không. M4 là một yêu cầu bị từ chối; M5 chỉ liên quan phần trách nhiệm chi trả. Hai dữ kiện này không biến thành bằng chứng cung cấp nội dung kết quả. Việc đánh giá lý do phát sinh yêu cầu ở M4 cũng là câu hỏi riêng, chưa đủ dữ kiện để quy kết vi phạm.

### 5.4. Sơ đồ tư duy đối chứng

```mermaid
flowchart TD
    A["Câu hỏi nghiệp vụ cần trả lời"] --> B["Đã yêu cầu hoặc được cung cấp thông tin nào?"]
    A --> C["Nội dung đã thay đổi thế nào?"]
    A --> D["Hoạt động có phù hợp phạm vi được giao?"]
    B --> E["Nhật ký xem: đối tượng, phạm vi, kết quả, phiên bản"]
    C --> F["Chuỗi thay đổi: bản trước, bản sau, lý do, trách nhiệm"]
    D --> G["Quyền, nhiệm vụ và căn cứ tại thời điểm liên quan"]
    E --> H["Đối chiếu bằng chứng và ghi rõ phần chưa biết"]
    F --> H
    G --> H
```

Sơ đồ là cách tách câu hỏi khi phân tích nghiệp vụ, không mô tả đường đi dữ liệu hoặc kiến trúc của hệ thống thật.

### 5.5. Đầu ra hoàn chỉnh của ca đối chứng

Người học bắt đầu từ năm câu hỏi ở mục 5.3, phân loại sáu phiếu ở mục 5.2 theo ba nhánh của sơ đồ, rồi nộp bản kết luận dưới đây. Phạm vi chấm bài chỉ là M1–M6 và ma trận giả định tại mục 3.1; bên nhận là vai trò lớp học `DEMO-DC` đã được giao bản đối chứng tối thiểu. Đây là văn bản kết luận nghiệp vụ của lớp, không phải mẫu nhật ký hệ thống.

| Nội dung đầu ra | Kết luận để nghiệm thu | Căn cứ và phần còn mở |
|---|---|---|
| Cung cấp thông tin hồ sơ | Chỉ xác nhận cung cấp tóm tắt hành chính cho `DEMO-TN` | M1; chưa xác định có cung cấp kết quả cho vai trò này |
| Phiên bản đã cung cấp | `DEMO-KQ-A` bản 1 đã được cung cấp cho `DEMO-KQ` | M2; không gắn lại thành bản 2 |
| Thay đổi tài liệu | Bản 2 thay bản 1, có phê duyệt `DEMO-PD-01` | M3; chưa xác định bên thực hiện, không gán cho người xem |
| Yêu cầu bị từ chối | Chưa có xác nhận cung cấp kết quả từ yêu cầu của `DEMO-VP` | M4; không quy kết động cơ hoặc kết luận về mọi hoạt động ngoài phạm vi |
| Phạm vi viện phí | Chỉ xác nhận cung cấp phần trách nhiệm chi trả của `DEMO-PVP-A` | M5; chưa xác nhận sửa khoản chi trả hoặc hoàn tiền |
| Phiên bản chưa biết | Có cung cấp `DEMO-KQ-A` cho `DEMO-KQ`, chưa xác định bản | M6; giữ câu hỏi phiên bản ở trạng thái chưa đủ căn cứ |

**Điều kiện kết thúc:** chấp nhận bản đối chứng nêu đúng cả điều đã biết lẫn phần chưa biết. Việc chấp nhận bài phân tích không xác nhận toàn bộ hoạt động phù hợp quyền, không xác nhận hoàn tiền và không kết luận người nhận đã đọc hiểu tài liệu.

### 5.6. Bốn điểm thiết kế và lý do

1. **Tách ba loại câu hỏi:** sự kiện cung cấp, thay đổi phiên bản và tính phù hợp quyền dùng các căn cứ khác nhau. Nhờ vậy, M2 không bị dùng thay bằng chứng về bên sửa ở M3.
2. **Giữ phiên bản lịch sử thay vì lấy bản hiện hành:** cách này giữ đúng ý nghĩa của M2 khi bản 2 xuất hiện; nếu thay bằng bản mới, báo cáo sẽ mô tả sai điều đã được cung cấp.
3. **Cho phép kết luận chưa xác định:** M6 vẫn có giá trị xác nhận việc cung cấp dù thiếu bản. Ghi rõ giới hạn tránh biến một dữ kiện đúng một phần thành kết luận quá mức.
4. **Chỉ đưa bằng chứng cần cho câu hỏi:** mã lớp học, phạm vi và phiên bản đủ để nghiệm thu ca này. Không cần nội dung chuyên môn hay dữ liệu chi trả ngoài phạm vi để chứng minh sự khác nhau giữa xem và sửa.

### 5.7. Nhánh ngoại lệ và tiêu chí chấp nhận

Nếu thiếu phiên bản như M6 hoặc thiếu bên thực hiện như M3, bài đối chứng giữ nguyên phần kết luận có căn cứ và đánh dấu riêng phần chưa biết. Câu hỏi bổ sung trong bài nộp chỉ đề nghị người hướng dẫn xác nhận thông tin còn thiếu, không yêu cầu người học truy cập nguồn, lấy nhật ký thật hoặc mở rộng quyền. Chưa có dữ kiện bổ sung thì không tự đóng câu hỏi. Nếu người hướng dẫn cấp thêm phiếu giả lập, bản kết luận kế tiếp nêu quan hệ với bản trước và lý do đính chính.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| CN-01 | M2 xác nhận cung cấp bản 1; M3 xác nhận bản 2 thay thế | Lập bản đối chứng sau M3 | Vẫn ghi M2 cung cấp bản 1 và giữ quan hệ bản thay thế |
| CN-02 | M6 chỉ nêu mã tài liệu | Trả lời đã cung cấp bản nào | Ghi chưa xác định bản, không điền bản hiện hành |
| CN-03 | M4 bị từ chối; M5 chỉ có phần chi trả | Trả lời viện phí có được cung cấp kết quả không | Không biến hai phiếu này thành xác nhận cung cấp kết quả |
| CN-04 | M3 có phê duyệt nhưng chưa nêu bên thực hiện | Xác định trách nhiệm thay đổi | Giữ câu hỏi bên thực hiện chưa đủ căn cứ; không gán người duyệt hoặc người xem |

## 6. Yêu cầu nghiệp vụ rút ra từ tình huống

Các yêu cầu sau áp dụng cho mô hình giả lập. Chủ sở hữu quy trình cần thống nhất ngôn ngữ trước khi dùng để nghiệm thu một sản phẩm cụ thể.

| Mã yêu cầu | Phát biểu nghiệp vụ | Ví dụ chấp nhận ở mức khái niệm |
|---|---|---|
| NV-01 | Phân biệt yêu cầu xem, từ chối và cung cấp được xác nhận | M4 không bị đếm vào nhóm đã cung cấp kết quả |
| NV-02 | Phân biệt loại đối tượng và phạm vi thông tin | M1 không bị gán sang `DEMO-KQ-A` |
| NV-03 | Chỉ kết luận theo phiên bản khi có bằng chứng phù hợp | M2 giữ bản 1; M6 được đánh dấu chưa xác định bản |
| NV-04 | Không dùng sự kiện xem để tự gán bên sửa hoặc bên duyệt | Bên sửa M3 không được suy ra từ M2 |
| NV-05 | Khi có bản thay thế, lịch sử trước đó vẫn giữ đúng nghĩa | Bản 2 không làm M2 thành lần cung cấp bản 2 |
| NV-06 | Kết luận về quyền cần đối chiếu phạm vi và căn cứ liên quan | M5 không được coi là quyền sửa viện phí |
| NV-07 | Báo cáo nêu rõ phạm vi bằng chứng và điểm chưa xác định | M6 không được trình bày là bằng chứng chắc chắn của bản 2 |
| NV-08 | Đính chính kết luận phải có lý do và quan hệ với kết luận trước | Nếu bổ sung được bằng chứng phiên bản cho M6, bản đối chứng sau giải thích thay đổi thay vì âm thầm thay kết luận |

Không đặt tiêu chí nghiệm thu là “ghi thật nhiều dữ liệu”. Tiêu chí đúng là đủ để trả lời câu hỏi được giao mà không mở rộng phạm vi thông tin cho người không cần biết. Nếu bằng chứng còn thiếu, kết quả hợp lệ có thể là “chưa đủ căn cứ”, kèm câu hỏi cần chủ thể có thẩm quyền xác nhận.

## 7. Bốn tình huống vận hành dễ nhầm

Các hàng sau là tình huống độc lập, không ghép thành một chuỗi sự kiện hoặc cộng dồn số liệu.

| Tình huống lớp học | Nhật ký xem giúp làm rõ | Lịch sử sửa và bằng chứng nghiệp vụ cần thêm | Kết luận cần tránh |
|---|---|---|---|
| Hai lịch hẹn `DEMO-LH-B` và `DEMO-LH-C` được đánh dấu trùng theo tiêu chí đã cho của bài | Vai trò nào được cung cấp trạng thái từng lịch, trong phạm vi nào | Lịch nào được giữ, lịch nào hủy, lý do và phê duyệt xử lý xung đột | “Có hai lần xem nên có hai lượt khám” |
| Hai hồ sơ `DEMO-HS-B` và `DEMO-HS-C` được đề nghị gộp | Phạm vi thông tin từng hồ sơ đã được cung cấp trước và sau quyết định | Kết luận đối chiếu của người có thẩm quyền, phê duyệt trước gộp và quan hệ mã cũ/mã giữ lại | “Gộp xong thì mọi sự kiện cũ đều mang mã giữ lại và mất mã gốc” |
| Dịch vụ `DEMO-CD-B` bị hủy sau khi đã có ghi nhận thu trong mô phỏng | Bên nào được cung cấp trạng thái hủy và phần trách nhiệm chi trả | Quyết định hủy, điều chỉnh viện phí, nghĩa vụ hoàn giả lập theo từng bên và xác nhận hoàn riêng | “Đã xem trạng thái hủy tức là đã hoàn tiền xong” |
| `DEMO-KQ-B` bản 2 thay thế bản 1 | Bản và phạm vi nào đã được cung cấp cho từng bên | Quan hệ bản thay thế, lý do, bên thực hiện, phê duyệt và trạng thái phát hành | “Ai xem bản 1 cuối cùng là người sửa thành bản 2” |

### 7.1. Lưu vết khi gộp hồ sơ

Trong quy tắc giả lập, gộp hồ sơ chỉ được thực hiện sau đối chiếu và phê duyệt của người có thẩm quyền. Bản đối chứng sau gộp phải phân biệt được sự kiện gắn với mã nào lúc phát sinh và quan hệ của mã đó với hồ sơ được giữ lại. Có thể cần trình bày quan hệ để người đọc hiểu, nhưng không viết lại quá khứ như thể mã cũ chưa từng tồn tại.

Nếu phát hiện quan hệ gộp cần đính chính, yêu cầu nghiệp vụ là giữ được căn cứ, người duyệt và chuỗi quyết định đính chính. Bài không hướng dẫn thao tác gộp, tách hoặc truy cập dữ liệu nguồn.

### 7.2. Lưu vết trách nhiệm viện phí

Đối với dịch vụ bị hủy trong bài mô phỏng, bảng đối chứng cần tách các câu hỏi: dịch vụ đã hủy chưa; nghĩa vụ từng bên đã điều chỉnh chưa; phần hoàn cho người bệnh giả lập và phần điều chỉnh với bên chi trả giả lập đang ở trạng thái nào. Nhật ký xem một phiếu không thay thế các xác nhận nghiệp vụ đó.

Phạm vi cần xem của bên viện phí có thể chỉ là trạng thái dịch vụ và phần chi trả cần thiết. Không vì phải đối chiếu khoản hoàn mà mặc nhiên cung cấp nội dung kết quả. Bài không có mức quyền lợi bảo hiểm, số tiền thật hoặc hướng dẫn thực hiện thanh toán.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong phân tích | Cách diễn đạt chính xác hơn |
|---|---|---|
| “Không ai sửa nên không ai xem” | Bỏ sót câu hỏi về việc cung cấp thông tin | “Không có thay đổi nội dung trong bằng chứng đã cho; việc xem cần đối chiếu riêng” |
| “Có dòng nhật ký nên truy cập hợp lệ” | Nhầm bằng chứng sự kiện với căn cứ cho phép | “Có sự kiện; cần đối chiếu quyền và nhiệm vụ liên quan” |
| “Bị từ chối nghĩa là đã lộ nội dung” | Gán kết quả không có trong dữ kiện | “Yêu cầu bị từ chối; chưa có xác nhận cung cấp thông tin” |
| “Bản hiện hành là bản từng được xem” | Mất độ chính xác theo phiên bản | “Bản lịch sử phải được xác định từ bằng chứng của lần cung cấp đó” |
| “Một dòng thiếu nghĩa là chắc chắn không có sự kiện” | Kết luận vượt độ đầy đủ của bản đối chứng | “Chưa thấy bằng chứng trong phạm vi được cung cấp” |
| “Người duyệt cũng là người sửa” | Gán sai trách nhiệm | “Tách bên đề nghị, thực hiện và phê duyệt theo bằng chứng” |
| “Cứ đưa toàn bộ hồ sơ vào báo cáo cho chắc” | Mở rộng thông tin vượt nhu cầu | “Chỉ trình bày mã, phạm vi và bằng chứng cần thiết cho câu hỏi đã duyệt” |

Một mẫu kết luận ngắn, phù hợp với dữ kiện M6:

> Trong phạm vi các phiếu bằng chứng được cung cấp, `DEMO-BC-06` xác nhận việc cung cấp `DEMO-KQ-A` cho vai trò `DEMO-KQ`, nhưng chưa xác định phiên bản. Chưa đủ căn cứ để kết luận đó là bản 2. Phần còn thiếu là bằng chứng gắn lần cung cấp này với một phiên bản cụ thể.

Mẫu này xác định dữ kiện, giới hạn và phần còn thiếu mà không quy kết người tham gia hoặc yêu cầu mở toàn bộ hồ sơ.

## Bài thực hành

### Bài 1. Phân loại bằng chứng

Với mỗi mô tả sau, chọn nguồn đối chứng chính: nhật ký xem, lịch sử sửa, hay quy định quyền/nhiệm vụ. Nêu thêm nguồn cần kết hợp nếu một nguồn chưa đủ.

1. Vai trò `DEMO-A` được cung cấp tóm tắt hành chính của `DEMO-HS-D`.
2. `DEMO-LH-D` đổi từ bản 1 sang bản 2, có lý do đổi lịch.
3. `DEMO-B` có được phép xem phần trách nhiệm chi trả của `DEMO-PVP-D` trong nhiệm vụ đang xét không?
4. `DEMO-KQ-D` có bản 3, nhưng phiếu cung cấp chỉ nêu mã tài liệu.
5. Người phê duyệt gộp hai hồ sơ có phải người thực hiện việc gộp không?

Sản phẩm cần nộp: bảng năm dòng gồm câu hỏi cần trả lời, nguồn chính, phần chưa biết và một kết luận không vượt dữ kiện.

### Bài 2. Sửa kết luận sai

Dữ kiện độc lập: `DEMO-BC-X` chỉ xác nhận `DEMO-VP` được cung cấp phần trách nhiệm chi trả của `DEMO-PVP-X`; không có bằng chứng cung cấp kết quả hoặc thay đổi nội dung.

Kết luận nháp: “Viện phí đã đọc toàn bộ hồ sơ, sửa kết quả và hoàn tiền xong vì có nhật ký xem phiếu viện phí.”

Hãy:

- Tách các khẳng định không được dữ kiện hỗ trợ.
- Viết lại kết luận trong tối đa ba câu.
- Nêu hai câu hỏi nghiệp vụ cần xác nhận thêm, không yêu cầu nội dung hồ sơ gốc không liên quan.

### Bài 3. Phiên bản và giới hạn bằng chứng

Dữ kiện độc lập: `DEMO-KQ-Y` bản 1 từng được cung cấp trong một nhiệm vụ đã nêu. Bản 2 được phê duyệt thay thế. Một phiếu cung cấp sau đó không ghi phiên bản. Không có dữ kiện nào về việc người nhận đã đọc hiểu tài liệu.

Hãy viết ba yêu cầu nghiệp vụ để:

1. Giữ đúng quan hệ của lần cung cấp trước với bản 1.
2. Trình bày phần chưa biết của lần cung cấp sau.
3. Tránh biến bằng chứng cung cấp thông tin thành khẳng định người nhận đã đọc hoặc hiểu.

Phần trả lời cần bám mã và phiên bản giả lập; không bổ sung thông tin cá nhân, nội dung chuyên môn hoặc cách truy cập hệ thống.

### Bài 4. Tổng hợp đối chứng dịch vụ hủy sau ghi nhận thu

Dữ kiện độc lập, không cộng dồn với ca M1–M6:

- Dịch vụ `DEMO-CD-Z` đã có ghi nhận thu giả lập, sau đó có quyết định hủy được phê duyệt `DEMO-PD-Z`.
- `DEMO-PVP-Z` bản 1 đã được cung cấp cho vai trò lớp học `DEMO-R7` trước quyết định hủy. Vai trò này chỉ được giao xem phần chi trả, không được giao sửa kết quả hay duyệt hoàn.
- Theo quyết định giả lập, bản 2 điều chỉnh riêng hai phần: phần người bệnh giả lập chịu được chuyển sang **chờ xác nhận hoàn**; phần bên chi trả giả lập chịu được chuyển sang **chờ đối soát điều chỉnh**. Không có số tiền hoặc quy tắc quyền lợi thực tế.
- Sau đó `DEMO-R8`, vai trò lớp học được giao đối soát, được cung cấp phần trách nhiệm chi trả ở bản 2. Chưa có xác nhận hoàn hoặc hoàn tất đối soát cho bên nào.

Sản phẩm cần nộp: bốn tiêu chí Cho trước–Khi–Thì lần lượt kiểm tra giữ bản lịch sử, tách hai phần chi trả khỏi xác nhận hoàn tất, không suy quyền sửa từ việc được cung cấp thông tin và giới hạn báo cáo vào phần đã được giao. Kèm kết luận hai câu, nêu rõ trạng thái từng bên. Không đề xuất thao tác thanh toán, cách truy cập hoặc nội dung kết quả.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án cho Bài 1–4</summary>

**Bài 1.** Một bảng trả lời đạt yêu cầu có thể trình bày như sau:

| Ý | Nguồn chính và nguồn kết hợp | Phần chưa biết; kết luận có giới hạn |
|---|---|---|
| 1 | Nhật ký xem; quy định nhiệm vụ nếu cần đánh giá tính phù hợp | Chưa biết các phạm vi khác; chỉ xác nhận `DEMO-A` được cung cấp tóm tắt hành chính của `DEMO-HS-D` |
| 2 | Lịch sử sửa lịch hẹn; phê duyệt khi quy tắc bài yêu cầu | Chưa biết lượt khám có diễn ra không; chỉ xác nhận `DEMO-LH-D` đổi bản 1 sang bản 2 và có lý do |
| 3 | Quy định quyền và nhiệm vụ tại thời điểm đang xét; bằng chứng sự kiện nếu cần kiểm chứng lần cung cấp | Đề chưa nêu quyền và nhiệm vụ cụ thể của `DEMO-B`; chưa thể kết luận có được phép hay không |
| 4 | Nhật ký xem gắn với lần cung cấp; lịch sử sửa chỉ xác nhận sự tồn tại bản 3 | Phiếu chưa nêu bản; không kết luận đã cung cấp bản 3 chỉ vì bản đó tồn tại |
| 5 | Lịch sử quyết định và thay đổi gộp; căn cứ phân công/phê duyệt tương ứng | Chưa biết bên thực hiện; không mặc định người duyệt cũng thực hiện |

Các nguồn kết hợp trả lời những phần khác nhau của câu hỏi, không thay thế lẫn nhau; thiếu căn cứ thì giữ kết luận tương ứng ở mức chưa xác định.

**Bài 2.** Bốn khẳng định không có căn cứ là đã đọc, đã nhận toàn bộ hồ sơ, đã sửa kết quả và đã hoàn tiền. Có thể viết lại: “`DEMO-BC-X` chỉ xác nhận `DEMO-VP` được cung cấp phần trách nhiệm chi trả của `DEMO-PVP-X`. Trong phạm vi bằng chứng này, chưa đủ căn cứ để kết luận đã đọc toàn bộ hồ sơ, sửa kết quả hay hoàn tiền.” Hai câu hỏi cần xác nhận thêm: “Có xác nhận nghiệp vụ nào về trạng thái hoàn theo từng bên không?” và “Có bằng chứng thay đổi đối tượng kết quả được phê duyệt trong phạm vi vụ việc không?”. Không hỏi nội dung kết quả, vì câu hỏi đang xét là sự tồn tại của thay đổi chứ không phải đánh giá chuyên môn.

**Bài 3.** Ba yêu cầu có thể là:

1. Bản đối chứng giữ lần cung cấp `DEMO-KQ-Y` trước đây gắn với bản 1 và trình bày quan hệ bản 2 thay thế. Bản mới không đổi ý nghĩa của sự kiện cũ.
2. Lần cung cấp sau chỉ được ghi “có cung cấp `DEMO-KQ-Y`, chưa xác định bản”; câu hỏi còn thiếu là phiên bản của lần đó. Bản hiện hành không phải căn cứ điền thay.
3. Dùng phát biểu “đã cung cấp” cho cả hai lần nếu đó là điều bằng chứng xác nhận; không viết “đã đọc hiểu”. Dữ kiện không quan sát được hoạt động đọc hiểu của con người.

**Bài 4.** Bốn tiêu chí tham khảo:

| Tiêu chí | Cho trước | Khi | Thì |
|---|---|---|---|
| Giữ bản lịch sử | `DEMO-R7` được cung cấp bản 1 trước quyết định hủy | Đối chứng sau khi có bản 2 | Giữ lần cung cấp này ở bản 1 vì bản 2 không viết lại sự kiện cũ |
| Tách trách nhiệm và hoàn tất | Bản 2 tách phần người bệnh và bên chi trả; chưa có xác nhận hoàn tất | Đọc lần cung cấp bản 2 cho `DEMO-R8` | Giữ phần người bệnh chờ xác nhận hoàn và phần bên chi trả chờ đối soát, vì xem phiếu không xác nhận hoàn tất |
| Không suy thêm quyền | `DEMO-R7` chỉ được giao xem phần chi trả | Đánh giá việc có được sửa kết quả hoặc duyệt hoàn không | Không suy có các quyền này từ lần cung cấp bản 1 vì nhiệm vụ đã cho không bao gồm chúng |
| Giới hạn thông tin | Bài chỉ giao phần chi trả và trạng thái quyết định | Nộp báo cáo | Chỉ nêu mã giả lập, hai phiên bản và các trạng thái liên quan, không đưa nội dung kết quả vì không cần cho câu hỏi |

Kết luận hai câu: “`DEMO-CD-Z` đã được duyệt hủy, `DEMO-PVP-Z` bản 2 ghi phần người bệnh giả lập chờ xác nhận hoàn và phần bên chi trả giả lập chờ đối soát điều chỉnh; chưa xác nhận hoàn tất cho bên nào. Lần cung cấp bản 1 cho `DEMO-R7` và lần cung cấp phần chi trả bản 2 cho `DEMO-R8` không chứng minh đã hoàn tiền, hoàn tất đối soát hay cấp thêm quyền sửa.” Tách như vậy tránh gộp hai nghĩa vụ và tránh dùng bằng chứng xem thay quyết định nghiệp vụ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao xác nhận đã cung cấp thông tin chưa đủ chứng minh người nhận đã đọc hiểu?
2. Có thể coi AuditEvent chỉ là sự kiện xem và Provenance là danh sách đầy đủ những người xem không? Vì sao?
3. Vì sao ma trận quyền hiện tại chưa đủ để đánh giá một lần cung cấp trong quá khứ?
4. Hai lần cung cấp thông tin của cùng hồ sơ có chứng minh hai lượt khám đã diễn ra không?
5. Khi gộp hồ sơ đã được người có thẩm quyền phê duyệt, vì sao bản đối chứng vẫn cần phân biệt mã gốc của sự kiện?
6. Nếu chỉ biết thứ tự ghi nhận mà chưa biết thứ tự hoạt động, kết luận về trình tự nghiệp vụ cần nêu giới hạn nào?

<details>
<summary>Mở đáp án cho Câu hỏi 1–6</summary>

1. Bằng chứng cung cấp xác nhận một hoạt động cung cấp trong phạm vi được định nghĩa, không quan sát được việc con người chú ý, đọc hết hoặc hiểu. Kết luận phải dùng đúng ý nghĩa đã xác nhận.
2. Không. Theo ranh giới khái niệm của các nguồn FHIR R4 đã dẫn ở mục 1.3, AuditEvent có phạm vi sự kiện rộng hơn xem, còn Provenance mô tả bối cảnh hình thành hoặc thay đổi tài nguyên. Hai nguồn không tạo ra quan hệ phân chia tuyệt đối và không tự chứng minh danh sách người xem đầy đủ.
3. Quyền và nhiệm vụ có thể khác theo thời điểm, nên quyền hiện tại không chứng minh quyền lúc sự kiện xảy ra. Cần căn cứ phù hợp với sự kiện quá khứ trong phạm vi đối chứng được giao.
4. Không. Sự kiện cung cấp thông tin và lượt khám là các đối tượng nghiệp vụ khác nhau; muốn kết luận có lượt khám phải có bằng chứng tương ứng của lượt, không đếm số lần xem thay thế.
5. Phê duyệt gộp tạo quan hệ được xác nhận giữa các mã, không làm mã gốc biến mất khỏi ý nghĩa lịch sử. Giữ được mã gốc và quan hệ mã giữ lại giúp giải thích đúng đối tượng tại thời điểm sự kiện.
6. Ghi rõ chưa xác định được trình tự hoạt động từ thứ tự ghi nhận. Nếu đồng nhất hai thứ tự, bản đối chứng có thể gán sai quan hệ trước/sau; chỉ dùng trình tự được dữ kiện xác nhận như các mốc giả lập của ca mẫu.

</details>

## Checklist trước khi xuất bản

- [ ] Gọi đúng đối tượng trong từng kết luận: hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả hoặc phiếu viện phí.
- [ ] Tách rõ yêu cầu xem, từ chối và cung cấp được xác nhận; không tính từ chối thành cung cấp thành công.
- [ ] Nêu đúng phạm vi được cung cấp; không mở rộng tóm tắt hành chính thành toàn bộ hồ sơ.
- [ ] Chỉ gắn phiên bản khi có căn cứ; trường hợp như M6 phải giữ nhãn chưa xác định bản.
- [ ] Giữ M2 ở bản 1 sau khi bản 2 xuất hiện; không lấy bản hiện hành thay lịch sử.
- [ ] Tách bên thực hiện và bên phê duyệt thay đổi; không dùng người xem gần nhất để điền phần còn thiếu.
- [ ] Đánh giá quyền theo nhiệm vụ và căn cứ liên quan tại thời điểm sự kiện, không chỉ theo quyền hiện tại.
- [ ] Với gộp hồ sơ, giữ được mã gốc, quan hệ mã giữ lại và điều kiện phê duyệt của người có thẩm quyền trước gộp.
- [ ] Với dịch vụ hủy sau ghi nhận thu, tách trạng thái người bệnh và bên chi trả; không coi xem phiếu là xác nhận hoàn hoặc đối soát hoàn tất.
- [ ] Bản kết luận nêu phạm vi bằng chứng, câu hỏi còn mở và lý do đính chính khi có bản sau; không khẳng định sự vắng mặt tuyệt đối ngoài phạm vi.
- [ ] Chỉ dùng mã và vai trò lớp học; không chèn dữ liệu thật, mẫu nhật ký kỹ thuật, cấu hình hoặc chỉ dẫn truy cập, chẩn đoán hay điều trị.
- [ ] Đủ 4 bài thực hành và 6 câu tự kiểm tra có đáp án khớp số, được ẩn trong thẻ mở rộng; ba nguồn cuối bài mở đúng trang chính thức.

## Tóm tắt

- Nhật ký xem tập trung vào sự kiện yêu cầu/cung cấp thông tin; lịch sử sửa tập trung vào thay đổi và chuỗi phiên bản.
- Xác định đúng đối tượng, phạm vi và phiên bản trước khi kết luận. Hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả và viện phí không thể thay thế cho nhau.
- Quyền, mục đích và bằng chứng sự kiện phải được đối chiếu riêng. Thành công về cung cấp dữ liệu không tự chứng minh hoạt động phù hợp hay người nhận đã đọc hiểu.
- Gộp hồ sơ, hủy dịch vụ và thay bản kết quả cần giữ quan hệ lịch sử. Các quyết định nghiệp vụ không được suy ra chỉ từ việc xem.
- Khi bằng chứng thiếu, ghi rõ điều đã biết và chưa biết. Không lấp khoảng trống bằng suy đoán hoặc mở rộng dữ liệu được chia sẻ.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được dùng cho ranh giới khái niệm. Bài tham khảo nhất quán phiên bản FHIR R4; các quy tắc và mã lớp học không phải tuyên bố tuân thủ tiêu chuẩn.

1. [HL7 FHIR R4 – AuditEvent](https://www.hl7.org/fhir/R4/auditevent.html): phạm vi sự kiện đối chứng và quan hệ với Provenance.
2. [HL7 FHIR R4 – Provenance](https://www.hl7.org/fhir/R4/provenance.html): bối cảnh hình thành/thay đổi tài nguyên và liên hệ với phiên bản.
3. [HL7 FHIR R4 – AuditEvent, Detailed Descriptions](https://www.hl7.org/fhir/R4/auditevent-definitions.html): phân biệt thời gian hoạt động, thời gian ghi nhận và đối tượng được tham chiếu.
