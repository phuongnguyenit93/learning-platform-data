# Đối chiếu danh sách dịch vụ hoàn thành nhưng chưa có kết quả tương ứng

> **Trọng tâm bài học:** Đối chiếu từng nghĩa vụ đầu ra với bằng chứng hành chính đúng định danh, phiên bản, phạm vi và mốc chốt, rồi phân loại nguyên nhân để giao đúng đầu mối. **Nguyên tắc cốt lõi:** Không thấy bản ghi ở kho đích không đồng nghĩa nguồn chưa có đầu ra; quyền và độ phủ chưa đủ phải được giữ là chưa biết, còn phí và giao dịch tiền không thay đổi chỉ vì phát sinh ngoại lệ đối chiếu.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Lập tập nghĩa vụ cần đầu ra từ các lượt hoàn thành và quyết định loại trừ có phiên bản, không đếm nhầm tệp, phiên bản hoặc phiếu.
2. Phân loại đúng các trường hợp thiếu được xác nhận tại mốc, chưa phát hành, trễ đồng bộ, xung đột liên kết, chờ phiên bản và chưa đủ quyền/độ phủ.
3. Thiết kế đối chiếu hai chiều, khóa chống trùng và hồ sơ ngoại lệ có đầu mối, bằng chứng cùng điều kiện đóng rõ ràng.
4. Kiểm chứng báo cáo tại hai mốc khi dữ liệu đến muộn mà không ghi đè lịch sử hoặc suy luận nội dung kết quả.
5. Tính riêng phí ròng, trách nhiệm từng bên, tiền ròng, phải thu và hoàn phải trả trong tình huống điều chỉnh giả lập được phê duyệt độc lập.
6. Viết tiêu chí nghiệm thu kiểm tra được việc giới hạn quyền, bảo toàn phiên bản và tái đối chiếu trước khi đóng hồ sơ.

## 1. Bài toán quản trị: hoàn thành việc không đồng nghĩa đã có bản ghi đầu ra hợp lệ

Một đơn vị vận hành có thể nhìn thấy hai danh sách không khớp nhau: danh sách lượt dịch vụ đã được ghi nhận hoàn thành và danh sách bản ghi kết quả đang có trong hệ thống. Công việc đối chiếu là xác định **nghĩa vụ đầu ra nào chưa được đáp ứng bằng bằng chứng hành chính phù hợp**, rồi giao đúng người xử lý. Đây không phải công việc tạo, suy luận, diễn giải hay xác nhận nội dung kết quả.

Bài học thuộc phạm vi vận hành dữ liệu y tế: hồ sơ, lịch, lượt, yêu cầu dịch vụ, bản ghi kết quả và liên kết viện phí/bảo hiểm. Các khái niệm BA nền tảng đã có trong BUSINESS_ANALYSIS; ở đây tập trung vào quy tắc nghiệp vụ riêng của hàng đợi đối chiếu. Mọi mã, tiền, thời điểm và đơn vị trong bài đều giả lập. Không sử dụng thông số, tác nhân, kỹ thuật, trị số hoặc nội dung chuyên môn của kết quả.

> **Ranh giới bắt buộc:** Không thấy bản ghi không có nghĩa dịch vụ chưa được thực hiện, không có nghĩa nội dung kết quả tồn tại hay không tồn tại, và không cho phép dựng một kết quả để làm sạch danh sách. Cờ đối chiếu chỉ phản ánh bằng chứng dữ liệu tại một phạm vi, một mốc và một mức quyền cụ thể.

Có ít nhất bảy cách giải thích cho một dòng “đã hoàn thành nhưng chưa thấy kết quả”:

- Chưa có bản ghi đầu ra tại nguồn có thẩm quyền.
- Có bản ghi nhưng chưa đạt trạng thái được phép dùng để đáp ứng nghĩa vụ đầu ra.
- Có bản ghi hợp lệ ở nguồn, nhưng chưa tới kho phục vụ báo cáo.
- Có bản ghi nhưng thiếu hoặc sai liên kết tới lượt dịch vụ.
- Bản ghi từng hợp lệ đã được thay thế hoặc rút hiệu lực; chưa có phiên bản hiện hành phù hợp.
- Người hoặc tiến trình đang đối chiếu không được phép xác minh.
- Dịch vụ này không yêu cầu loại đầu ra đang đối chiếu, theo chính sách đã được phê duyệt.

Nếu gộp tất cả thành “thiếu kết quả”, đội vận hành dễ nhắc nhầm người, mở nhiều phiếu cho cùng sự việc, sửa nhầm liên kết hoặc thu phí lặp. Một thiết kế tốt giữ riêng **kết luận dữ liệu**, **trách nhiệm xử lý**, **trạng thái công việc** và **tình trạng tài chính**.

## 2. Chốt phạm vi trước khi so sánh

### 2.1. Một lần đối chiếu cần có hợp đồng rõ ràng

Trước khi chạy, BA và chủ quy trình phải thống nhất tối thiểu các thuộc tính sau:

| Thuộc tính | Câu hỏi phải trả lời | Ví dụ giả lập |
|---|---|---|
| Đơn vị và miền dữ liệu | Đối chiếu ở cơ sở, tổ chức và nguồn nào? | Cơ sở M, miền DEMO, nguồn vận hành A và kho đối chiếu B |
| Đối tượng đầu vào | Dòng yêu cầu, lượt thực hiện hay gói dịch vụ? | Một lượt thực hiện của một dòng yêu cầu |
| Bằng chứng hoàn thành | Hệ thống nào có thẩm quyền xác nhận sự kiện này? | Nhật ký hoàn thành của nguồn A, không phải trạng thái thanh toán |
| Nghĩa vụ đầu ra | Loại dịch vụ nào cần bản ghi tương ứng? | Chính sách kỳ vọng OUT-P2, phiên bản 2 |
| Điều kiện đáp ứng | Trạng thái, phiên bản, liên kết nào được chấp nhận? | Đã phát hành, còn hiệu lực, đúng lượt và đúng miền định danh |
| Mốc chốt | Xem trạng thái nghiệp vụ và dữ liệu đến mốc nào? | 11:00 ngày 10-06-2031, múi giờ +07:00 |
| Mức đầy đủ của nguồn | Các nguồn đã xác nhận dữ liệu đến mốc nào? | Watermark kèm phạm vi, phân vùng và trạng thái nhận |
| Quyền | Tiến trình được xác minh metadata nào, ai được xem kết quả đối chiếu? | Nhóm điều phối chỉ xem trạng thái và mã giả lập trong cơ sở M |
| Kỳ hạn hành chính | Khi nào nhắc và chuyển cấp? | 60 phút theo chính sách thực hành, không phải thời hạn chuyên môn |
| Đơn vị đếm | Báo cáo đếm nghĩa vụ, phiên bản hay phiếu công việc? | Đếm nghĩa vụ đầu ra, không đếm số lần gửi lại |

Không dùng ngày trên tên tệp, tên người hay thời điểm sửa cuối để thay hợp đồng này. Không có thỏa thuận “dịch vụ nào cần đầu ra nào” thì một phép nối dữ liệu chính xác về mặt kỹ thuật vẫn có thể tạo ra danh sách ngoại lệ sai về nghiệp vụ.

### 2.2. Tập đã hoàn thành và tập cần đầu ra khác nhau

Gọi `C` là tập lượt dịch vụ có bằng chứng hoàn thành hợp lệ tại mốc chốt. Từ `C`, áp dụng chính sách kỳ vọng để tạo `E`: tập **nghĩa vụ đầu ra cần được đáp ứng**.

Một lượt có thể không cần loại bản ghi đang đối chiếu, có thể cần một đầu ra, hoặc cần nhiều đầu ra thuộc các loại khác nhau. Một bản ghi cũng có thể đáp ứng nhiều nghĩa vụ nếu quy tắc gom nhóm cho phép và chỉ rõ liên kết. Bởi vậy, không mặc định “một dòng hoàn thành phải có đúng một tệp”.

Mọi loại trừ khỏi `E` phải có mã lý do, phiên bản quy tắc, người hoặc vai trò phê duyệt và bằng chứng. Không có bản ghi không phải lý do hợp lệ để tự gắn “không cần đầu ra”. Nếu chưa xác định được chính sách áp dụng, giữ `EXPECTATION_UNRESOLVED` và giao chủ danh mục/chủ quy trình xác minh.

Khi danh mục thay đổi, cần xác định chính sách nào áp dụng theo thời điểm của lượt. Không dùng cấu hình hiện tại để âm thầm viết lại nghĩa vụ trong các kỳ đã chốt. Một lần chạy lại với chính sách khác phải là một bản đối chiếu mới, có quan hệ giải thích với lần trước.

## 3. Mô hình bản ghi và khóa đối chiếu

### 3.1. Tách các thực thể có ý nghĩa khác nhau

| Thực thể | Vai trò hành chính | Không được đánh đồng với |
|---|---|---|
| Dòng yêu cầu dịch vụ | Ghi nhận điều được yêu cầu | Một lần thực hiện thực tế |
| Lượt thực hiện | Ghi nhận một lần thực hiện và sự kiện hoàn thành | Tất cả các lần thực hiện của cùng dòng yêu cầu |
| Nghĩa vụ đầu ra | Điều kiện dữ liệu phải được đáp ứng theo chính sách | Một tệp bất kỳ có tên tương tự |
| Bản ghi đầu ra logic | Định danh đối tượng kết quả ở mức quản trị | Một phiên bản duy nhất, bất biến mãi mãi |
| Phiên bản đầu ra | Trạng thái và nguồn gốc của một phiên bản xác định | Sự kiện truyền lại cùng phiên bản |
| Liên kết đáp ứng | Quan hệ có căn cứ giữa đầu ra và nghĩa vụ | Phép đoán dựa vào họ tên hoặc ngày gần nhau |
| Phiếu ngoại lệ | Công việc xác minh/sửa dữ liệu | Yêu cầu thực hiện lại dịch vụ hay tạo kết quả mới |
| Dòng nghĩa vụ phí | Quyền thu và bên chịu phí theo quyết định riêng | Số phiếu đối chiếu hoặc số phiên bản đầu ra |

Trong tham chiếu HL7 FHIR R4, ServiceRequest là bản ghi yêu cầu; Task hỗ trợ theo dõi công việc. Bài học mượn sự phân biệt này để không coi trạng thái của một đối tượng là bằng chứng hoàn thành của mọi đối tượng liên quan. Cách đặt tên bảng và trạng thái dưới đây là mô hình học tập nội bộ, không phải bộ mã FHIR bắt buộc. [Nguồn: ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html), [Task](https://hl7.org/fhir/R4/task.html).

### 3.2. Khóa phải định danh được đúng lần thực hiện

Một khóa nghĩa vụ giả lập có thể được biểu diễn như sau:

```text
obligation_key = (
  tenant_id,
  facility_id,
  request_identifier_namespace,
  request_line_id,
  execution_occurrence_id,
  output_requirement_code,
  expectation_policy_version
)
```

Đây là khóa minh họa, không phải công thức dùng nguyên xi cho mọi hệ thống. Điều quan trọng là định danh được đúng tổ chức, đúng dòng yêu cầu, đúng lần thực hiện và đúng loại nghĩa vụ. Mã trông giống nhau ở hai cơ sở không có nghĩa cùng một đối tượng.

Mã hồ sơ cá nhân, ngày thực hiện hoặc tên dịch vụ chỉ là thông tin kiểm tra phụ trong phạm vi được phép. Chúng không đủ để tự động ghép. Hai lịch trùng có thể phát sinh hai bản ghi hành chính nhưng chỉ một lượt thực hiện được xác nhận; ngược lại, một dòng yêu cầu có thể có hai lượt được duyệt riêng. Phải giải quyết bản chất từng lượt ở nguồn có thẩm quyền, không xóa một dòng chỉ vì hai dòng giống nhau.

Trường hợp báo cáo gom nhóm cần một bảng quan hệ tường minh:

```text
fulfillment_link:
  obligation_key
  output_logical_id + output_version_id
  relationship_type
  link_status
  source_evidence_ref
  approved_by_role
  effective_from / effective_to
```

Nếu có quan hệ nhiều-nhiều, quy tắc phải chỉ rõ một bản ghi đáp ứng nghĩa vụ nào. Không nhân số đã đáp ứng theo số dòng sau phép nối. Đếm theo `obligation_key` và quy tắc bao phủ, không theo số hàng vật lý trong kết quả truy vấn.

### 3.3. Chọn phiên bản bằng quan hệ hiệu lực, không bằng tên lớn nhất

“Có một bản ghi” chưa đủ. Cần xác định bản ghi có đúng đối tượng, đúng trạng thái và còn hiệu lực tại mốc đang xét hay không. Một phiên bản cũ từng phát hành nhưng đã bị thay thế không thể được dùng để che việc phiên bản hiện hành chưa đủ điều kiện theo chính sách.

Không chọn phiên bản bằng `max(version_label)` vì nhãn có thể là chuỗi, cục bộ từng nguồn hoặc không có thứ tự so sánh chung. Dựa vào lịch sử do nguồn có thẩm quyền cung cấp: bản nào thay bản nào, thời điểm hiệu lực, trạng thái rút, đối tượng tham chiếu và chính sách áp dụng. Nếu hai nguồn đưa ra hai phiên bản hiện hành mâu thuẫn, giữ `VERSION_CONFLICT`; không chọn bản thuận tiện hơn để đóng phiếu.

Metadata của DiagnosticReport trong FHIR R4 có các yếu tố liên quan đến trạng thái và quan hệ với yêu cầu. Nguồn này giúp định hướng việc quản trị liên kết, nhưng bài học không sử dụng nội dung của bản ghi để đánh giá kết quả. [Nguồn: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html).

## 4. Đối chiếu hai chiều và ba loại “chưa thấy”

### 4.1. Chiều thuận: nghĩa vụ cần đầu ra → bằng chứng đáp ứng

Với mỗi nghĩa vụ trong `E`, kiểm tra theo thứ tự được phê duyệt:

1. Có đủ quyền và đủ độ phủ dữ liệu để kết luận không?
2. Nghĩa vụ và lượt hoàn thành còn hiệu lực tại mốc chốt không?
3. Có định danh/liên kết xác định đúng đối tượng không?
4. Có xung đột bản ghi, liên kết hay phiên bản không?
5. Có đầu ra ở trạng thái đáp ứng chính sách không?
6. Nếu nguồn đã có, dữ liệu đã tới nơi phục vụ đối chiếu chưa?
7. Nếu chưa đáp ứng, ai có trách nhiệm xử lý và cần bằng chứng gì để đóng?

Đầu ra không nên chỉ là cột `missing = true/false`. Kết luận cần giữ ít nhất mã phân loại, mức xác minh, bằng chứng, phạm vi quyền và mốc dữ liệu.

Trong bài này, `MATCHED` của bảng vận hành còn yêu cầu bằng chứng đã được phản ánh đúng ở kho B. Với `SYNC_PENDING`, nguồn đã có đầu ra đủ điều kiện nhưng đích chưa phản ánh được; không diễn đạt trường hợp đó là nguồn chưa đáp ứng nghĩa vụ. Vì vậy phải giữ riêng trạng thái đáp ứng ở nguồn và trạng thái hiện diện ở đích, kể cả khi dùng một nhóm chính để phân việc.

### 4.2. Chiều ngược: bản ghi đầu ra → nghĩa vụ/lượt tương ứng

Từ tập metadata đầu ra trong phạm vi được phép, kiểm tra:

- Bản ghi tham chiếu tới dòng yêu cầu và lượt nào?
- Lượt đó có nằm ngoài cửa sổ hoặc ngoài cơ sở đang xét không?
- Có bằng chứng hoàn thành chưa đến kho đối chiếu hay không?
- Đây có phải phiên bản cũ, bản bị rút hoặc bản nháp không được tính ở chiều thuận không?
- Một liên kết có mâu thuẫn với định danh được xác nhận ở nguồn không?
- Một đối tượng có bị nhân bản do nhận lại cùng thông điệp không?

Không gọi mọi bản ghi “không nối được với danh sách hoàn thành hôm nay” là bản ghi mồ côi. Lượt có thể hoàn thành ở kỳ trước hoặc ở nguồn chưa đủ độ phủ. Chỉ kết luận `ORPHAN_CONFIRMED` sau khi chủ dữ liệu có quyền xác minh đầy đủ phạm vi liên quan. Trước đó dùng `REVERSE_SCOPE_UNRESOLVED` hoặc mã có nghĩa tương đương.

Hai chiều có thể cùng chỉ tới **một sự việc**. Ví dụ nghĩa vụ O-05 không có liên kết hợp lệ, còn bản ghi R-05 đang trỏ sai. Không mở hai công việc độc lập rồi cho hai đội sửa ngược nhau. Tạo một hồ sơ ngoại lệ gốc, giữ hai bằng chứng chiều thuận/chiều ngược và các nhiệm vụ con nếu cần.

### 4.3. Không tìm thấy, không truy cập được và chưa nhận đủ dữ liệu

| Tình huống | Điều được phép nói | Điều không được phép kết luận |
|---|---|---|
| Truy vấn thành công, đủ quyền, nguồn xác nhận bao phủ đúng phạm vi | Chưa tìm được bản ghi đủ điều kiện tại mốc đã chốt | Không bao giờ có bản ghi, hoặc nội dung sẽ như thế nào |
| Bị từ chối quyền hay chính sách che tồn tại | Chưa đủ quyền xác minh | Chắc chắn không có, hoặc tiết lộ rằng một bản cụ thể đang tồn tại |
| Nguồn lỗi, phân trang chưa xong, watermark chưa đạt | Chưa đủ dữ liệu để kết luận | Mọi dòng chưa thấy đều là thiếu đã xác nhận |

Tài khoản kỹ thuật không được mặc nhiên có quyền xem mọi bản ghi. Một tiến trình được cấp quyền đối chiếu metadata ở phạm vi cụ thể cũng không đồng nghĩa người nhận bảng tổng hợp được xem cùng mức chi tiết. Bộ đếm và mã lý do có thể làm lộ thông tin; cần lọc hoặc gộp theo chính sách trước khi hiển thị.

## 5. Mốc thời gian, độ trễ và khả năng tái lập

### 5.1. Giữ riêng các đồng hồ

Một dòng đối chiếu nên phân biệt:

- `completed_effective_at`: thời điểm sự kiện hoàn thành có hiệu lực theo nguồn nghiệp vụ.
- `source_recorded_at`: thời điểm nguồn ghi nhận sự kiện.
- `output_released_at`: thời điểm phát hành đầu ra theo nguồn có thẩm quyền.
- `received_at`: thời điểm hệ thống đích nhận sự kiện.
- `projection_updated_at`: thời điểm bảng phục vụ báo cáo đã cập nhật.
- `cutoff_at`: mốc nghiệp vụ của lần đối chiếu.
- `observed_at`: thời điểm tiến trình thực sự quan sát dữ liệu.

Một bản ghi phát hành lúc 10:40 nhưng tới kho lúc 11:04 không thể được giả vờ là đã có trong ảnh chụp kho lúc 11:00. Ngược lại, nếu nguồn có thẩm quyền đã xác nhận metadata tại 11:00, có thể phân loại độ trễ truyền nhận mà không gọi là nguồn chưa tạo bản ghi. Cần ghi rõ kết luận dựa trên nguồn nào.

Trong ví dụ này, một lần chạy đóng băng cả `cutoff_at` lẫn ảnh chụp đã quan sát ở từng nguồn. Khi dữ liệu đến muộn, tạo lần tái đối chiếu có tham chiếu đến lần cũ; không sửa lịch sử rằng “lần trước không hề có ngoại lệ”. Nếu tổ chức có báo cáo hồi tố theo thời gian hiệu lực, phải phân biệt nhãn hồi tố đó với báo cáo “biết được tại thời điểm chốt”.

### 5.2. Watermark phải có phạm vi

Một thông báo “đồng bộ thành công” toàn hệ thống không chứng minh mọi phân vùng đã đủ dữ liệu. Cần biết watermark của đúng nguồn, cơ sở, loại đối tượng và phân vùng đang đối chiếu; trạng thái trang cuối hoặc xác nhận hoàn tất phải được lưu kèm. Kiểm tra cả sự kiện cập nhật/rút hiệu lực, không chỉ sự kiện tạo mới.

Nếu không có cơ chế chứng minh độ phủ, ghi `COVERAGE_UNKNOWN` và không dùng kết quả trống để xác nhận thiếu. Có thể giao nhiệm vụ kiểm tra vận chuyển dữ liệu, nhưng nhiệm vụ đó khác nhiệm vụ yêu cầu chủ nguồn xác minh bản ghi đầu ra.

### 5.3. Kỳ hạn hành chính không phải đánh giá chuyên môn

Chính sách thực hành trong bài giả định kỳ hạn xử lý metadata là 60 phút sau mốc hoàn thành. Con số này chỉ phục vụ bài tập quản trị, không phải thời hạn phổ quát hay khuyến nghị cho dịch vụ thực tế.

BA phải xác định giờ làm việc, lịch nghỉ, các thời gian tạm dừng được phép, nguồn đồng hồ và điểm bắt đầu/kết thúc tính thời gian. Việc thiếu quyền không làm tuổi công việc biến mất; nếu đồng hồ được tạm dừng thì vẫn giữ thời gian thực đã trôi và lý do tạm dừng. Mức ưu tiên ở đây dựa vào tồn đọng hành chính, hạn bàn giao và quy tắc được duyệt, không dựa vào suy luận về tình trạng con người hoặc nội dung kết quả.

## 6. Phân loại ngoại lệ và người chịu trách nhiệm

Một hồ sơ có thể có nhiều nguyên nhân. Nên giữ các cờ nguyên nhân đầy đủ, còn “nhóm chính” phục vụ phân việc theo thứ tự ưu tiên đã định nghĩa. Không hy sinh thông tin chỉ để mỗi dòng có một nhãn đẹp.

| Nhóm chính minh họa | Bằng chứng tối thiểu | Đầu mối xử lý | Điều kiện ra khỏi nhóm |
|---|---|---|---|
| `MATCHED` | Liên kết đúng, phiên bản đủ điều kiện, ảnh chụp và quyền hợp lệ | Tiến trình đối chiếu | Tự mở lại nếu bằng chứng bị thay thế/rút hoặc có xung đột mới |
| `MISSING_CONFIRMED_ASOF` | Nguồn có thẩm quyền xác nhận không có bản ghi đủ điều kiện tại mốc, đủ độ phủ/quyền | Chủ quy trình đầu ra | Có bằng chứng hợp lệ hoặc quyết định xử lý nghĩa vụ được duyệt |
| `UNRELEASED` | Metadata chỉ ra bản ghi chưa ở trạng thái đáp ứng | Nhóm có thẩm quyền quản trị vòng đời bản ghi | Trạng thái nguồn thay đổi hợp lệ, không do người đối chiếu tự phát hành |
| `SYNC_PENDING` | Nguồn có bằng chứng đủ điều kiện, đích chưa nhận hoặc chưa dựng xong bảng | Nhóm vận hành tích hợp | Nhận đúng phiên bản và tái đối chiếu thành công |
| `LINK_CONFLICT` | Tham chiếu hoặc định danh mâu thuẫn | Chủ dữ liệu liên kết | Xác minh, phê duyệt và ghi lịch sử sửa đúng đối tượng |
| `VERSION_PENDING` | Bản cũ không còn đáp ứng, bản hiện hành chưa đủ điều kiện | Chủ dữ liệu phiên bản | Xác định được phiên bản hiện hành đủ điều kiện theo chính sách |
| `ACCESS_UNKNOWN` | Quyết định quyền không cho phép xác minh cần thiết | Đầu mối quản trị quyền được giao | Chủ thể có quyền cung cấp xác nhận tối thiểu được phép chia sẻ |
| `COVERAGE_UNKNOWN` | Nguồn/ảnh chụp chưa đủ phạm vi | Chủ nguồn và vận hành dữ liệu | Có xác nhận độ phủ hoặc ảnh chụp mới |
| `EXPECTATION_UNRESOLVED` | Chưa xác định được nghĩa vụ theo chính sách | Chủ danh mục/chủ quy trình | Quy tắc áp dụng được phê duyệt và lưu dấu |

Quyền sửa liên kết, quyền phát hành bản ghi, quyền xác nhận chính sách và quyền điều chỉnh phí là các quyền khác nhau. Có thể một người chỉ được phân việc nhưng không được xem metadata chi tiết. Phiếu cần chứa đủ dữ liệu để người đó điều phối mà không nhúng nội dung vượt quyền vào mô tả, email hay nhật ký.

## 7. Luồng xử lý khép kín

```mermaid
flowchart TD
    A["Chốt phạm vi, chính sách và ảnh chụp"] --> B{"Đủ quyền và độ phủ?"}
    B -- Không --> C["Giữ chưa xác minh và giao đầu mối phù hợp"]
    B -- Có --> D["Tạo nghĩa vụ đầu ra từ lượt hoàn thành"]
    D --> E["Đối chiếu thuận và ngược"]
    E --> F{"Bằng chứng đáp ứng nhất quán?"}
    F -- Có --> G["Ghi nhận đáp ứng tại mốc"]
    F -- Không --> H["Hợp nhất sự việc và phân loại nguyên nhân"]
    H --> I["Giao người chịu trách nhiệm, hạn và bằng chứng cần bổ sung"]
    C --> I
    I --> J["Xử lý tại nguồn bằng quyền được cấp"]
    J --> K["Tái đối chiếu trên ảnh chụp mới"]
    K --> L{"Đủ điều kiện đóng?"}
    L -- Không --> I
    L -- Có --> M["Đóng có căn cứ và giữ lịch sử"]
```

### 7.1. Trình tự tác nghiệp

**Bước 1: Chốt lần chạy.** Lưu mã lần chạy, phiên bản quy tắc, mốc, phạm vi và người yêu cầu. Thu nhận ảnh chụp hoặc tham chiếu bất biến đủ để giải thích kết quả. Kiểm tra quyền trước khi đọc dữ liệu, không đọc rồi mới lọc.

**Bước 2: Xác định tập nghĩa vụ.** Lấy sự kiện hoàn thành hợp lệ, loại sự kiện nhận trùng và áp dụng chính sách kỳ vọng. Những dòng không đủ căn cứ chưa được tự động chuyển thành “không cần”.

**Bước 3: Đối chiếu hai chiều.** Kiểm tra định danh, liên kết, hiệu lực phiên bản và trạng thái đầu ra. Lưu bằng chứng ở dạng tham chiếu có kiểm soát truy cập. Không dùng nội dung kết quả làm tiêu chí so khớp.

**Bước 4: Hợp nhất sự việc và giao việc.** Dùng khóa ngoại lệ ổn định cho cùng nghĩa vụ/nguyên nhân gốc, giữ các lần quan sát làm lịch sử. Một thay đổi nguyên nhân có thể cần nhiệm vụ con nhưng không được nhân nghĩa vụ phí hoặc tự đóng hồ sơ gốc.

**Bước 5: Xử lý ở nguồn có thẩm quyền.** Đội tích hợp sửa đường truyền; chủ dữ liệu xử lý liên kết/phiên bản; đầu mối quyền cung cấp xác nhận được phép; chủ quy trình xác minh nghĩa vụ. Người đối chiếu không được thay họ đưa ra quyết định vượt quyền.

**Bước 6: Tái đối chiếu và kiểm tra đóng.** Chạy lại với ảnh chụp mới, kiểm tra không chỉ dòng thuận đã có đầu ra mà cả xung đột chiều ngược đã được giải quyết. Ghi mốc mới và sự khác biệt, không chỉnh sửa bằng chứng cũ.

**Bước 7: Theo dõi sau đóng.** Nếu phiên bản dùng làm bằng chứng bị rút, liên kết bị sửa hoặc quyết định quyền thay đổi, mở lại hay tạo phiên xử lý liên quan theo quy tắc. Không coi “đã đóng” là ràng buộc khiến dữ liệu mới không được xem xét.

### 7.2. Trạng thái công việc tách khỏi kết luận dữ liệu

Một phiếu có thể chuyển `OPEN → ASSIGNED → IN_PROGRESS → WAITING_DEPENDENCY → RESOLVED → CLOSED`, kèm nhánh mở lại. Đó là trạng thái công việc nội bộ. Trong cùng lúc, kết luận dữ liệu có thể vẫn là `ACCESS_UNKNOWN` hoặc `SYNC_PENDING`.

“Đã giao việc”, “đã gửi nhắc” và “đã nhận phản hồi” chưa đủ để kết luận đã đáp ứng nghĩa vụ. Đóng thành công cần bằng chứng và tái đối chiếu. Trường hợp đóng do xác định ngoài phạm vi hoặc miễn nghĩa vụ hợp lệ phải có mã kết quả riêng, không tính là “đã có đầu ra”. Việc hủy một nhiệm vụ trùng cũng không chứng minh nghĩa vụ đã được đáp ứng.

## 8. Sản phẩm mẫu: đối chiếu và đóng ngoại lệ tại cơ sở M

### 8.1. Dữ kiện đủ để tự đối chiếu

Ngày giả lập 10-06-2031, miền dữ liệu DEMO, cơ sở M chốt lần chạy `REC-M-1100` lúc 11:00, múi giờ +07:00. Chính sách `OUT-P2/v2` yêu cầu một nghĩa vụ đầu ra cho mỗi lượt thuộc nhóm O-01 đến O-07. Đầu ra chỉ đáp ứng khi liên kết được xác minh, đã phát hành và còn hiệu lực tại mốc xét. Riêng O-08 được loại theo chính sách đã duyệt vì không yêu cầu loại đầu ra trong bài.

Nguồn A quản lý sự kiện hoàn thành và metadata nguồn. Kho B là nơi lập bảng vận hành. Độ phủ đã được kiểm tra đối với các dòng đủ quyền; riêng O-07 không được phép đưa ra kết luận tồn tại/không tồn tại. Bảng dưới chỉ là bộ dữ liệu được phép cho người học, không phải mẫu cho phép công khai mọi ngoại lệ quyền.

| Nghĩa vụ | Lượt hoàn thành | Metadata và bằng chứng được cung cấp tại 11:00 | Phí có thay đổi bởi lần chạy? |
|---|---|---|---|
| O-01 / Q-01 / E-01 | 09:00 | R-01/v1 đúng liên kết, phát hành 09:20, còn hiệu lực, đã tới B | Không |
| O-02 / Q-02 / E-02 | 09:05 | Chủ nguồn có quyền xác nhận chưa có bản ghi đầu ra nào cho nghĩa vụ tại mốc; độ phủ đạt | Không |
| O-03 / Q-03 / E-03 | 09:10 | R-03/v1 tồn tại ở trạng thái chưa phát hành; không có phiên bản đủ điều kiện | Không |
| O-04 / Q-04 / E-04 | 09:15 | R-04/v1 đúng liên kết và phát hành 10:40 tại A; B chưa nhận, có xác nhận vận chuyển đang chờ | Không |
| O-05 / Q-05 / E-05 | 09:20 | R-05/v1 có mã tương quan gợi ý liên quan nhưng tham chiếu Q-99 ngoài tập; chưa được xác minh đúng lượt | Không |
| O-06 / Q-06 / E-06 | 09:25 | R-06/v1 đã bị thay thế lúc 10:15; R-06/v2 hiện hành chưa phát hành; không có bản đủ điều kiện | Không |
| O-07 / Q-07 / E-07 | 09:30 | Phạm vi quyền hiện tại không cho phép xác minh nghĩa vụ này | Không |
| O-08 / Q-08 / E-08 | 09:35 | Quyết định loại trừ X-08 hợp lệ theo OUT-P2/v2 | Không |

Chiều ngược còn thấy R-X99/v1 đã phát hành và tham chiếu Q-X99. Dòng yêu cầu đó không có trong ảnh chụp lượt hoàn thành của cửa sổ hiện tại; chưa có bằng chứng về các kỳ khác. Không được kết luận đây là bản ghi sai hoặc tự xóa. R-05/v1 và R-X99/v1 là hai đối tượng khác nhau; mã Q-99 và Q-X99 cũng khác nhau.

### 8.2. Kết luận tại mốc 11:00

| Nghĩa vụ | Nhóm chính | Việc tiếp theo và bằng chứng cần có |
|---|---|---|
| O-01 | `MATCHED` | Giữ tham chiếu phiên bản và ảnh chụp; không mở phiếu |
| O-02 | `MISSING_CONFIRMED_ASOF` | Giao chủ quy trình xác minh tình trạng bản ghi tại nguồn; không yêu cầu dựng nội dung |
| O-03 | `UNRELEASED` | Giao đầu mối có thẩm quyền quản trị trạng thái, chờ bằng chứng hợp lệ |
| O-04 | `SYNC_PENDING` | Giao nhóm tích hợp, không yêu cầu tạo một R-04 mới |
| O-05 | `LINK_CONFLICT` | Chủ dữ liệu xác minh định danh và tham chiếu, giữ một hồ sơ cho hai chiều |
| O-06 | `VERSION_PENDING` | Ghi cả quan hệ thay thế và tình trạng v2; không dùng lại v1 để đóng |
| O-07 | `ACCESS_UNKNOWN` | Xin xác minh tối thiểu qua đầu mối có quyền, không tự tăng quyền |
| O-08 | Ngoài tập E theo quyết định có căn cứ | Giữ quyết định X-08, không tính là đã có đầu ra |

Có 8 lượt hoàn thành nhưng chỉ **7 nghĩa vụ** trong tập cần đối chiếu. Tại mốc này: 1 nghĩa vụ đủ điều kiện `MATCHED` tại B, 5 nghĩa vụ có ngoại lệ vận hành đã phân loại theo dữ liệu được phép xác minh, 1 nghĩa vụ chưa đủ quyền xác minh. Tổng `1 + 5 + 1 = 7`. Không nói “có 6 kết quả bị thiếu”: chỉ O-02 là thiếu được xác nhận tại mốc; năm dòng ngoại lệ còn lại có bản chất khác.

R-X99/v1 được ghi nhận trong nhóm đối chiếu ngược chưa xác định phạm vi, không cộng thêm vào 7 nghĩa vụ chiều thuận. R-05/v1 là bằng chứng của hồ sơ O-05, không tính thành một nghĩa vụ thứ tám. R-06/v1 và R-06/v2 là hai phiên bản của cùng đối tượng logic, không phải hai dịch vụ để thu phí.

Kỳ hạn 60 phút giả lập đã qua đối với O-02 đến O-07 vào 11:00. Điều đó chỉ làm phát sinh nhắc hoặc chuyển cấp hành chính theo chính sách. Không biến `ACCESS_UNKNOWN` thành thiếu được xác nhận và không cho phép suy luận nội dung.

### 8.3. Diễn biến sau mốc chốt

- **11:04:** B nhận R-04/v1. Nhóm tích hợp ghi mã sự kiện nhận và kiểm tra phiên bản.
- **11:10:** Lần chạy `REC-M-1110` xác nhận O-04 đáp ứng trên ảnh chụp mới. Hồ sơ O-04 ghi từ `SYNC_PENDING` sang đã giải quyết; báo cáo 11:00 vẫn giữ nguyên.
- **11:12:** Chủ dữ liệu xác minh R-05/v1 không được liên kết với O-05 theo bằng chứng định danh hiện có. Không tự sửa về Q-05 chỉ vì mã tương quan gần giống. Hồ sơ giữ mở, ghi kết quả xác minh và giao bước tiếp theo.
- **11:20:** Đầu mối được phép cung cấp cho O-07 một xác nhận hành chính đã được duyệt để chia sẻ. Chỉ sau khi kiểm tra phạm vi xác nhận mới phân loại lại; bài không giả định trước kết luận của xác nhận đó.

Báo cáo tiến độ phải nói rõ “O-04 được giải quyết ở lần chạy mới”, không nói nguồn đã thiếu hay có bản ghi từ một thời điểm không được chứng minh. Bằng chứng đến muộn là lý do tái đối chiếu, không phải lý do sửa dấu vết của lần trước.

### 8.4. Bộ đầu ra bàn giao và tiêu chí nghiệm thu

Bộ đầu ra của tình huống gồm bảng phân loại ở mục 8.2, báo cáo có mẫu số và phần chưa biết, cùng hồ sơ đóng O-04 dưới đây. Các mã bằng chứng trong bảng là nhãn giả lập của bộ hồ sơ học tập, không phải đường dẫn công khai hoặc quyền truy cập vào dữ liệu thật. Để hoàn tất nhánh O-04, giả định ảnh chụp 11:10 vẫn đủ quyền/độ phủ, R-04/v1 còn hiệu lực và kiểm tra chiều ngược không có xung đột mới; các dòng khác không đổi.

| Thuộc tính hồ sơ | Giá trị đầu-cuối của nhánh O-04 |
|---|---|
| Hồ sơ và nghĩa vụ | CASE-M-O04; DEMO / M / Q-04 / E-04 / O-04 / OUT-P2/v2 |
| Quan sát mở | REC-M-1100, 10-06-2031 11:00 +07:00; ảnh chụp A-1100 và B-1100; quyền metadata và độ phủ đạt |
| Bằng chứng nguồn | A:R-04/v1, phát hành 10:40, liên kết đúng và còn hiệu lực tại mốc; tham chiếu xác nhận vận chuyển chờ TX-04 |
| Phân loại ban đầu | Nguồn đủ điều kiện; đích chưa phản ánh; nhóm chính SYNC_PENDING, không phải thiếu tại nguồn |
| Phân công | Vai trò vận hành tích hợp; theo dõi kỳ hạn hành chính 60 phút từ 09:15, hạn 10:15 đã qua; lưu việc nhắc/chuyển cấp theo chính sách, không đặt lại tuổi phiếu |
| Hành động trong thẩm quyền | Theo dõi nhận đúng phiên bản; không tạo bản ghi đầu ra mới, không sửa nội dung hay phí |
| Bằng chứng mới | Sự kiện RX-04 nhận tại B lúc 11:04; ảnh chụp B-1110 phản ánh đúng R-04/v1 |
| Tái đối chiếu | REC-M-1110, 11:10 +07:00; liên kết và hiệu lực đạt ở hai chiều; nhóm dữ liệu MATCHED tại B |
| Quyết định đóng | CLOSED với lý do SYNC_VERIFIED; vai trò điều phối được cấp quyền xác nhận đóng lúc 11:10 dựa vào REC-M-1110 và RX-04 |
| Lịch sử và tài chính | Giữ quan sát SYNC_PENDING của REC-M-1100; không tạo nghĩa vụ phí, giao dịch thu hoặc hoàn từ việc đóng này |

Báo cáo mới là **2/7 MATCHED tại B; 4 ngoại lệ vận hành đã phân loại; 1 chưa đủ quyền** tại 11:10 theo các giả định trên. Bản 11:00 vẫn là **1/7; 5; 1**. Không dùng hai báo cáo để suy ra số lượng hay nội dung kết quả của O-07.

**Vì sao chọn thiết kế này:**

1. Tách trạng thái đủ điều kiện tại A và hiện diện tại B để xử lý đúng độ trễ truyền nhận, tránh yêu cầu tạo thêm một đầu ra cho nghĩa vụ đã có bằng chứng ở nguồn.
2. Giữ khóa nghĩa vụ, khóa hồ sơ và khóa lần quan sát riêng để một sự việc có nhiều lần kiểm tra nhưng không nhân công việc hay số lượng tính phí.
3. Đóng bằng đúng phiên bản, lần tái đối chiếu và quyết định quyền để người rà soát giải thích được thay đổi 11:00 → 11:10 mà không cần đọc nội dung kết quả.
4. Giữ trạng thái tài chính ngoài điều kiện đóng vì bằng chứng nhận đầu ra không chứng minh đã thu, giảm hay hoàn khoản nào.

| Mã | Given — Điều kiện có trước | When — Sự kiện | Then — Kết quả phải kiểm tra được |
|---|---|---|---|
| AC-01 | O-04 đã có R-04/v1 hợp lệ ở A nhưng chưa ở B tại 11:00 | Chốt REC-M-1100 | Ghi SYNC_PENDING, giữ bằng chứng A và B; không ghi thiếu tại nguồn |
| AC-02 | RX-04 đã tới B và ảnh chụp 11:10 đủ quyền/độ phủ, liên kết/hiệu lực vẫn đạt | Tái đối chiếu hai chiều thành công | Đóng CASE-M-O04 bằng REC-M-1110; giữ REC-M-1100; tổng nghĩa vụ vẫn là 7 |
| AC-03 | Cùng RX-04 và cùng R-04/v1 đã được xử lý | Nhận lại thông điệp | Không mở thêm hồ sơ cho cùng sự việc, không thêm nghĩa vụ đầu ra hay giao dịch tiền |
| AC-04 | R-04/v1 bị rút hiệu lực trước lần tái đối chiếu, hoặc phiên bản nguồn thay đổi | Người xử lý thử đóng từ màn hình cũ | Dừng đóng dựa trên bằng chứng cũ; xác minh lại phiên bản bằng quyền hợp lệ, giữ ngoại lệ phù hợp |
| AC-05 | Quyền không cho phép xác minh O-07 | Bảng vận hành được dựng cho người điều phối | Giữ ACCESS_UNKNOWN và thông tin tối thiểu được phép; không suy ra tồn tại/không tồn tại từ ô trống |

AC-04 là nhánh biên **thay thế**, không cộng dồn vào diễn biến đóng thành công đã giả định. Việc kho B đã nhận một phiên bản không bảo đảm phiên bản đó còn đủ điều kiện tại lần đóng; nhóm xử lý không được bỏ bước kiểm tra hiệu lực để làm giảm số ngoại lệ.

## 9. Phí, thu tiền và trách nhiệm bên trả: không nhân đôi theo ngoại lệ

### 9.1. Đối chiếu không tự tạo nghĩa vụ thu

Một dịch vụ đã hoàn thành nhưng chưa thấy đầu ra không mặc nhiên được làm lại, hủy, hoàn tiền hoặc thu lại. Các quyết định đó thuộc quy trình riêng có thẩm quyền và bằng chứng. Hàng đợi đối chiếu có thể liên kết tới dòng phí để người phụ trách kiểm tra ảnh hưởng, nhưng không được dùng số lần thử đồng bộ, số phiếu hay số phiên bản làm số lượng dịch vụ tính tiền.

Giả sử dòng phí F-02 của O-02 là 300.000 đồng, trong đó người dùng dịch vụ chịu 120.000 đồng, bên bảo hiểm giả lập chịu 180.000 đồng. Đã thu 120.000 đồng từ người dùng và chưa thu từ bên bảo hiểm; không có tạm ứng, thuế, bù trừ, giảm trừ hay khoản khác trong ví dụ này.

| Chỉ tiêu | Trước đối chiếu | Sau mở phiếu và 3 lần kiểm tra lại |
|---|---:|---:|
| Phí ròng được duyệt | 300.000 | 300.000 |
| Trách nhiệm người dùng dịch vụ | 120.000 | 120.000 |
| Trách nhiệm bên bảo hiểm | 180.000 | 180.000 |
| Tiền ròng đã thu | 120.000 | 120.000 |
| Công nợ phải thu | 180.000 | 180.000 |
| Nghĩa vụ hoàn tiền chưa trả | 0 | 0 |

Đẳng thức kiểm tra trong phạm vi giả định này: `phí ròng = tiền ròng đã thu + phải thu - hoàn phải trả`, tức `300.000 = 120.000 + 180.000 - 0`. Đây là bài toán đối soát tiền giả lập, không mô tả đầy đủ kế toán hay chính sách thanh toán thực tế.

Tạo thêm phiếu ngoại lệ, nhận lại sự kiện R-02 hoặc phát sinh phiên bản R-02/v2 không làm các số này tăng. Khóa chống trùng tài chính gắn với nghĩa vụ phí và loại giao dịch đã được duyệt, không gắn với `run_id` của đối chiếu.

### 9.2. Điều chỉnh được duyệt là một sự kiện khác

Nếu có một quyết định điều chỉnh phí **độc lập, hợp lệ và được phê duyệt**, phải giữ liên kết đến quyết định đó; không tự tạo quyết định vì cờ đối chiếu. Minh họa thêm: quyết định ADJ-02 giảm 80.000 đồng, gồm giảm phần người dùng 30.000 đồng và phần bảo hiểm 50.000 đồng. Giả định không có khoản tài chính khác.

Sau khi ghi nhận điều chỉnh nhưng trước khi trả tiền: phí ròng còn 220.000 đồng; trách nhiệm người dùng còn 90.000 đồng và bảo hiểm còn 130.000 đồng. Tiền đã thu vẫn là 120.000 đồng; phải thu bảo hiểm còn 130.000 đồng; hoàn phải trả cho người dùng là 30.000 đồng. Kiểm tra `220.000 = 120.000 + 130.000 - 30.000`.

Chỉ sau giao dịch hoàn thực sự được xác nhận, tiền ròng đã thu mới còn 90.000 đồng, hoàn phải trả về 0, và `220.000 = 90.000 + 130.000 - 0`. Giảm phí không đồng nghĩa tiền đã được trả. Nhận lại ADJ-02 hoặc thông điệp xác nhận hoàn không được ghi thêm lần giảm/hoàn thứ hai.

Đóng phiếu đối chiếu đầu ra không tự đóng công nợ; hoàn tiền thành công không tự chứng minh đã có bản ghi đầu ra. Hai quy trình có liên kết tra cứu nhưng điều kiện hoàn thành độc lập.

## 10. Thiết kế yêu cầu dữ liệu và kiểm soát thay đổi

### 10.1. Hồ sơ đối chiếu tối thiểu

Một hồ sơ có thể bao gồm các nhóm trường sau, tùy chính sách tối thiểu hóa dữ liệu:

```text
reconciliation_observation:
  run_id, observed_at, cutoff_at, timezone
  scope_ref, source_snapshot_refs, coverage_evidence_refs
  expectation_policy_version, obligation_key
  evidence_refs_with_version
  forward_findings, reverse_findings
  primary_classification, verification_level
  access_decision_ref
  case_id, assigned_role, due_at
  closure_reason, closure_evidence_ref, recheck_run_id
```

Chỉ lưu mã hoặc tham chiếu thật sự cần thiết. Không sao chép toàn văn bản ghi kết quả vào phiếu, không ghi nội dung nhạy cảm trong log lỗi và không dùng liên kết chia sẻ mở để thay quyền truy cập. Quyền xem hồ sơ ngoại lệ cần xét cả bằng chứng được liên kết bên trong.

### 10.2. Khả năng chạy lại không sinh thêm hậu quả

Một lần đối chiếu lặp với cùng đầu vào phải cho kết luận nhất quán và không mở thêm phiếu trùng. Gợi ý tách các khóa:

- Khóa nghĩa vụ: định danh điều cần được đáp ứng.
- Khóa sự kiện nguồn: phân biệt thông điệp nhận lại với thay đổi nghiệp vụ thật.
- Khóa lần quan sát: giữ từng lần nhìn thấy trạng thái.
- Khóa hồ sơ ngoại lệ: hợp nhất các quan sát của cùng sự việc đang mở.
- Khóa giao dịch tài chính: chống ghi nhận lặp đúng loại nghiệp vụ tài chính.

Không dùng một khóa chung cho tất cả. Nếu gộp theo mã người dùng, nhiều nghĩa vụ sẽ bị mất; nếu gộp theo mã thông điệp, mỗi lần gửi lại có thể mở thêm phiếu. Khi nguyên nhân thay đổi từ truyền nhận sang xung đột phiên bản, giữ lịch sử chuyển nhóm và trách nhiệm thay vì xóa phiếu cũ rồi mất dấu.

### 10.3. Không ghi đè khi dữ liệu đã đổi

Hồ sơ có thể được tạo lúc 11:00 nhưng người xử lý mở lúc 11:30. Trước khi sửa một liên kết hoặc chuyển trạng thái, phải kiểm tra lại phiên bản nguồn đang là phiên bản đã xem hay chưa. Nếu thay đổi, dừng thao tác dự kiến và xác minh lại theo quy trình; không áp quyết định cũ vào đối tượng mới.

Lần đối chiếu thuần túy chỉ ghi quan sát và công việc trong phạm vi được phép. Nó không tự đổi trạng thái hoàn thành ở nguồn, không phát hành đầu ra, không sửa danh tính, không gộp hồ sơ và không ghi tăng/giảm phí. Quyền tự động hóa các hành động đó, nếu có, phải được đặc tả và phê duyệt riêng, không suy ra từ quyền đọc đối chiếu.

## 11. Audit và bằng chứng đóng ngoại lệ

Cần phân biệt hai câu hỏi:

1. **Ai đã làm gì, khi nào, trên đối tượng nào, với quyết định quyền nào?** Đây là nhu cầu nhật ký sự kiện và kiểm soát truy cập.
2. **Phiên bản đang được dùng làm bằng chứng có nguồn gốc từ đâu, được tạo/sửa/thay thế trong hoạt động nào?** Đây là nhu cầu truy nguyên nguồn gốc.

FHIR R4 AuditEvent định hướng ghi nhận sự kiện cho mục đích kiểm toán an ninh; Provenance mô tả các thực thể, hoạt động và chủ thể liên quan đến việc tạo hoặc biến đổi tài nguyên, có thể gắn tới phiên bản. Hai loại không thay thế nhau. Bảng vận hành chỉ giữ các tham chiếu cần thiết và quyền xem riêng, không mặc định phơi bày nhật ký thô cho mọi người. [Nguồn: AuditEvent](https://hl7.org/fhir/R4/auditevent.html), [Provenance](https://hl7.org/fhir/R4/provenance.html).

Một sự kiện sửa liên kết nên giữ mã hồ sơ, nguồn và phiên bản trước/sau, loại thay đổi, lý do, vai trò đề nghị/phê duyệt/thực hiện, mốc hiệu lực và mốc ghi nhận, quyết định quyền, mã tương quan và kết quả thao tác. Giữ dấu vết chống sửa trái phép theo chính sách lưu trữ của tổ chức. Không xóa bằng chứng cũ để khiến lịch sử nhìn nhất quán hơn.

Điều kiện đóng phải phù hợp nhóm:

| Nhóm | Ví dụ bằng chứng đóng hợp lệ | Ví dụ chưa đủ |
|---|---|---|
| Trễ đồng bộ | Đúng phiên bản đã tới đích, tái đối chiếu đạt, có tham chiếu sự kiện | Nhóm tích hợp nói “đã chạy lại” |
| Sai liên kết | Quyết định của chủ dữ liệu và lịch sử sửa, kiểm tra hai chiều không còn xung đột | Tên hoặc ngày trông giống nhau |
| Chờ trạng thái | Trạng thái nguồn hiện hành đáp ứng chính sách, kiểm tra lại có quyền | Người điều phối tự gắn nhãn đã phát hành |
| Chưa đủ quyền | Xác nhận có thẩm quyền trong phạm vi được phép và tái phân loại có căn cứ | Dùng tài khoản người khác để nhìn thử |
| Không cần đầu ra | Quyết định chính sách áp dụng đúng lượt, được duyệt và có phiên bản | Không tìm thấy nên đổi thành miễn |
| Bản ghi chiều ngược chưa rõ phạm vi | Xác định được nghĩa vụ ngoài cửa sổ hoặc xử lý sai lệch được duyệt | Xóa dòng khỏi báo cáo để giảm số lượng |

Nếu các nguồn giữ bằng chứng khác nhau, tham chiếu cần có namespace và phiên bản. Không chỉ lưu đường dẫn có thể trỏ sang bản mới sau mỗi lần cập nhật. Thời hạn lưu phải theo chính sách được áp dụng, không tự coi một con số trong bài là quy định pháp lý.

## 12. Báo cáo vận hành và tiêu chí nghiệm thu

### 12.1. Đếm đúng và giữ phần chưa biết

Báo cáo nên có tổng lượt hoàn thành, tổng nghĩa vụ cần đầu ra, số loại trừ có căn cứ, số có bằng chứng đáp ứng, số ngoại lệ theo nguyên nhân và số chưa thể xác minh do quyền/độ phủ. Số bản ghi đầu ra hoặc số phiên bản là chỉ số khác, không cộng với số nghĩa vụ để tạo tổng dịch vụ.

Trong tình huống 11:00, có thể báo “1/7 nghĩa vụ đủ điều kiện MATCHED tại B ở mốc chốt; 5 có ngoại lệ vận hành đã phân loại; 1 chưa đủ quyền xác minh”. Không gọi `1/7` là tỷ lệ thực tế toàn bộ dịch vụ có kết quả, vì còn phần chưa biết. Mẫu số, mốc, phạm vi và phiên bản chính sách phải đi cùng tỷ lệ.

Theo dõi thêm tuổi ngoại lệ theo nhóm, thời gian nhận việc, thời gian chờ phụ thuộc, tỷ lệ tái mở, số phiếu trùng đã hợp nhất và tỷ lệ trường hợp chưa rõ độ phủ. Trường hợp chuyển nhóm cần giữ lịch sử để không làm thời gian xử lý về 0. So sánh hai cơ sở chỉ có ý nghĩa khi quy tắc và phạm vi tương thích; không đánh giá đội dựa trên một tỷ lệ đã loại hết các dòng khó xác minh.

### 12.2. Các tiêu chí hành vi có thể kiểm tra

- Với sự kiện hoàn thành nhận lại ba lần nhưng cùng định danh nghiệp vụ, hệ thống tạo một nghĩa vụ và không nhân phí.
- Với lượt không yêu cầu loại đầu ra theo chính sách hợp lệ, hệ thống giữ lý do loại trừ, không tính vào số đã có đầu ra.
- Với lỗi quyền, giao diện không hiển thị “không có kết quả”, không tự tiết lộ tồn tại và không vượt phạm vi được duyệt.
- Với watermark chưa đủ hoặc thiếu trang dữ liệu, hệ thống giữ chưa đủ độ phủ, không xác nhận thiếu bằng kết quả truy vấn trống.
- Với bản đã phát hành ở nguồn nhưng chưa tới kho, phân loại trễ đồng bộ và không tạo yêu cầu đầu ra mới.
- Với hai phiên bản có quan hệ thay thế, chỉ dùng phiên bản đáp ứng quy tắc hiệu lực tại mốc; khi không rõ, giữ ngoại lệ.
- Với liên kết xung đột, không nối bằng tên/ngày; giữ một hồ sơ gốc có bằng chứng hai chiều và người chịu trách nhiệm.
- Với dữ liệu nguồn thay đổi sau khi mở phiếu, thao tác sửa dựa trên phiên bản cũ phải dừng để kiểm tra lại.
- Với dữ liệu đến muộn, lần chạy mới thể hiện thay đổi, lần chạy cũ vẫn giải thích được.
- Với quyết định giảm phí nhưng chưa hoàn tiền, báo cáo tách phí ròng, tiền ròng, phải thu và hoàn phải trả.
- Với thông điệp điều chỉnh/hoàn nhận lại, không tạo thêm giao dịch tài chính.
- Với bản ghi không nối được trong cửa sổ, chưa gắn mồ côi trước khi xác minh phạm vi rộng hơn bằng quyền phù hợp.

Các tiêu chí trên đánh giá hành vi quản trị dữ liệu. Không có tiêu chí nào đòi hỏi đọc hay suy luận nội dung chuyên môn.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hậu quả | Cách sửa cụ thể |
|---|---|---|
| Lấy “đã thanh toán” thay “đã hoàn thành” | Đưa sai đối tượng vào tập C | Chọn nguồn sự kiện hoàn thành có thẩm quyền; tài chính là trục riêng |
| Chỉ chạy phép nối trái từ danh sách hoàn thành | Bỏ sót bản ghi sai liên kết hoặc ngoài phạm vi | Chạy chiều ngược và hợp nhất sự việc |
| Đếm mỗi phiên bản thành một đầu ra độc lập | Tăng số đã đáp ứng hoặc thu phí lặp | Định danh đối tượng logic, phiên bản và nghĩa vụ riêng |
| Thấy trống do quyền thì xác nhận thiếu | Sai kết luận và có thể lộ thông tin | Giữ trạng thái chưa đủ quyền, xác minh qua đầu mối được cấp quyền |
| Dùng bản cũ đã bị thay thế để đóng | Che ngoại lệ phiên bản hiện hành | Kiểm tra quan hệ hiệu lực tại mốc và chính sách áp dụng |
| Tạo đầu ra giả chỉ có tiêu đề | Làm sạch báo cáo bằng dữ liệu không có căn cứ | Không tạo hay suy luận nội dung; giao chủ nguồn xử lý |
| Tự nối theo mã gần giống | Liên kết nhầm lượt | Yêu cầu định danh, bằng chứng và phê duyệt phù hợp |
| Cập nhật báo cáo cũ khi dữ liệu đến muộn | Mất khả năng giải thích lần đối chiếu | Giữ ảnh chụp và lần chạy mới có quan hệ với lần trước |
| Đóng khi đã gửi nhắc | Không giải quyết nghĩa vụ | Quy định bằng chứng đóng và tái đối chiếu |
| Đưa tất cả lên bảng chung | Vượt quyền qua metadata hoặc tổng hợp | Lọc theo vai trò, đơn vị và mức chi tiết được phép |
| Giảm phí là ghi đã hoàn tiền | Sai tiền ròng và nghĩa vụ với bên trả | Tách quyết định điều chỉnh khỏi giao dịch tiền thực tế |
| Chạy lại là mở thêm phiếu | Phân việc chồng chéo | Khóa chống trùng theo sự việc; giữ lần quan sát làm lịch sử |

## Bài thực hành

Các bài 1–4 giải độc lập, chỉ dùng metadata hành chính giả lập; không cần hoàn thành bài trước hay bổ sung nội dung của bất kỳ kết quả nào.

### Bài 1 — Chốt tập nghĩa vụ và hai mốc báo cáo

**Đầu vào:** Cơ sở M có 8 lượt hoàn thành O-01 đến O-08. OUT-P2/v2 yêu cầu một nghĩa vụ cho mỗi lượt O-01 đến O-07; O-08 có quyết định X-08 loại trừ hợp lệ. Tại 11:00 ngày giả lập 10-06-2031 (+07:00), các dòng được phép xác minh đều đủ độ phủ. O-01 có phiên bản hợp lệ tại B; O-02 được chủ nguồn có quyền xác nhận chưa có bản ghi; O-03 chỉ có bản chưa phát hành; O-04 có R-04/v1 hợp lệ ở A nhưng chưa tới B; O-05 có liên kết mâu thuẫn; O-06 có bản cũ đã bị thay thế và bản hiện hành chưa phát hành; O-07 không đủ quyền xác minh. B nhận R-04/v1 lúc 11:04. Tại 11:10, O-04 vẫn đủ quyền, độ phủ, liên kết và hiệu lực; những dòng khác không đổi.

**Đầu ra:** Lập bảng nhóm chính cho 8 dòng; tính mẫu số nghĩa vụ và tổng từng nhóm báo cáo; viết một câu cho mỗi mốc 11:00 và 11:10. Giải thích vì sao không đưa O-08 vào số đã có đầu ra và vì sao không sửa ảnh chụp cũ.

### Bài 2 — Xử lý sai liên kết và chiều ngược ngoài phạm vi

**Đầu vào:** O-05 cần đầu ra cho Q-05/E-05, nhưng R-05/v1 chỉ có mã tương quan gợi ý liên quan và đang tham chiếu Q-99; chưa xác minh đúng lượt. Một đối tượng khác R-X99/v1 tham chiếu Q-X99 không nối được với tập lượt hoàn thành hôm nay. Q-99 khác Q-X99. Chưa có bằng chứng kỳ trước hoặc cơ sở khác; quyền của người điều phối chỉ cho phép xem metadata được cấp trong cơ sở M.

**Đầu ra:** Nêu phân loại ban đầu cho O-05 và R-X99/v1; liệt kê ít nhất 3 nhóm bằng chứng còn cần cho chiều ngược; thiết kế một hồ sơ gốc cho sự việc O-05 với hai nhiệm vụ con, gồm chủ việc, giới hạn quyền và điều kiện đóng. Không tự nối R-05 vào Q-05 hoặc dùng R-X99 thay thế.

### Bài 3 — Giữ phần chưa biết khi điều kiện quan sát thay đổi

**Đầu vào:** Tại lần chạy L1, O-02 đã được xác nhận thiếu ở nguồn với đủ quyền và độ phủ; O-07 là ACCESS_UNKNOWN. Tại L2, O-07 vẫn bị giới hạn quyền, còn truy vấn O-02 trả trống nhưng phân vùng nguồn chưa có xác nhận nhận đủ dữ liệu. Không có bằng chứng mới nào khác và không có quyền mở rộng phạm vi.

**Đầu ra:** Viết nhóm chính, mức kết luận được phép và đầu mối xử lý cho từng dòng tại L2. Soạn 2 câu giải thích quan hệ L1/L2 sao cho không suy luận bản ghi đã xuất hiện, biến mất hoặc không tồn tại. Nêu bằng chứng tối thiểu cần bổ sung để có thể tái phân loại.

### Bài 4 — Thiết kế chống trùng và đối soát điều chỉnh phí

**Đầu vào:** F-02 là một nghĩa vụ phí 300.000 đồng, người dùng chịu 120.000 và đã trả đủ; bảo hiểm giả lập chịu 180.000 và chưa trả. Không có thuế, tạm ứng, giảm trừ, bù trừ hay khoản khác. Hệ thống nhận cùng sự kiện hoàn thành hai lần, có ba quan sát ngoại lệ và nhận lại cùng một phiên bản đầu ra. Quyết định độc lập ADJ-02 được duyệt giảm đúng một lần 80.000 đồng, gồm 30.000 phần người dùng và 50.000 phần bảo hiểm. Sau đó có đúng một giao dịch hoàn 30.000 đồng được xác nhận cho người dùng; cả thông điệp ADJ-02 lẫn thông điệp xác nhận hoàn đều có thể được nhận lại.

**Đầu ra:** Lập bảng phí ròng, tiền ròng, phải thu và hoàn phải trả ở 3 thời điểm: trước điều chỉnh, sau điều chỉnh trước trả tiền, sau hoàn thành hoàn tiền. Kiểm tra đẳng thức đối soát tại mỗi thời điểm. Đề xuất khóa riêng cho nghĩa vụ đầu ra, hồ sơ ngoại lệ và giao dịch tài chính; chỉ ra vì sao khóa run_id không chống được thu/hoàn lặp. Không cần viết mã triển khai.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bài 1–4 sau khi tự làm</summary>

**Bài 1:** Bảng phân loại lần lượt là O-01 MATCHED; O-02 MISSING_CONFIRMED_ASOF; O-03 UNRELEASED; O-04 SYNC_PENDING; O-05 LINK_CONFLICT; O-06 VERSION_PENDING; O-07 ACCESS_UNKNOWN; O-08 ngoài E theo X-08. E có 7 nghĩa vụ vì quyết định loại trừ không phải bằng chứng một đầu ra đã tồn tại.

- Câu 11:00: “REC-M-1100 tại cơ sở M, OUT-P2/v2: 1/7 nghĩa vụ MATCHED tại B, 5 ngoại lệ vận hành đã phân loại, 1 chưa đủ quyền xác minh.”
- Câu 11:10: “Theo ảnh chụp mới, 2/7 nghĩa vụ MATCHED tại B, 4 ngoại lệ vận hành đã phân loại, 1 chưa đủ quyền; O-04 đã được tái đối chiếu thành công.”

Tổng mỗi mốc đều bằng 7. REC-M-1100 vẫn giữ ngoại lệ O-04 vì ảnh chụp B tại mốc đó chưa phản ánh bản ghi; không ghi đè bằng điều chỉ biết ở 11:10.

**Bài 2:** O-05 là LINK_CONFLICT; R-X99/v1 là REVERSE_SCOPE_UNRESOLVED, chưa phải ORPHAN_CONFIRMED. Bằng chứng cần bổ sung gồm: (1) tham chiếu có namespace và đúng lượt từ chủ nguồn; (2) phạm vi/độ phủ lượt hoàn thành ở các kỳ hoặc đơn vị liên quan; (3) lịch sử hiệu lực, phiên bản và liên kết của R-X99; mọi việc xác minh đều qua người được cấp quyền. Mã tương quan chỉ là manh mối vì tham chiếu Q-99 chưa chứng minh Q-05/E-05.

Tạo hồ sơ gốc CASE-O05 gắn nghĩa vụ O-05 và bằng chứng thuận/ngược của R-05, không ghép R-X99 vào hồ sơ này khi chưa có căn cứ. Nhiệm vụ con 1 giao chủ nguồn xác nhận namespace, định danh và lượt thực sự của R-05, chỉ trả metadata được phép chia sẻ. Nhiệm vụ con 2 giao chủ dữ liệu liên kết xem xét quyết định sửa hợp lệ sau khi có xác nhận, lưu trước/sau và phê duyệt; người điều phối không có quyền tự sửa. Chỉ đóng theo kết quả nghiệp vụ có căn cứ sau tái đối chiếu hai chiều; nếu xác minh R-05 không thuộc O-05, hồ sơ O-05 còn mở cho đến khi nghĩa vụ được giải quyết hợp lệ. Nhờ vậy không biến hai bằng chứng của cùng sự việc thành hai nghĩa vụ hoặc sửa hai đầu ngược nhau.

**Bài 3:** O-02 tại L2 là COVERAGE_UNKNOWN, giao chủ nguồn/vận hành dữ liệu xác nhận phạm vi phân vùng và hoàn tất nhận; không mang nhãn thiếu của L1 sang như kết luận mới. O-07 vẫn ACCESS_UNKNOWN, giao đầu mối quyền đã được ủy quyền cung cấp xác nhận tối thiểu được phép; không mượn tài khoản hoặc tự tăng quyền. Với cả hai dòng, kết luận được phép chỉ là chưa đủ căn cứ xác minh tại L2.

Hai câu phù hợp: “L1 giữ kết luận thiếu O-02 tại mốc của L1 với bằng chứng quyền và độ phủ đã lưu. L2 chưa đủ độ phủ cho O-02 và chưa đủ quyền cho O-07, nên chưa xác nhận tồn tại/không tồn tại của hai nghĩa vụ ở mốc mới.” Sau khi bổ sung xác nhận độ phủ đúng phân vùng cho O-02, hoặc xác nhận có thẩm quyền trong phạm vi chia sẻ cho O-07, vẫn cần tái đối chiếu định danh, trạng thái và phiên bản để phân loại; có quyền không tự động đồng nghĩa MATCHED.

**Bài 4:**

| Thời điểm | Phí ròng | Tiền ròng | Phải thu | Hoàn phải trả | Kiểm tra |
|---|---:|---:|---:|---:|---|
| Trước điều chỉnh | 300.000 | 120.000 | 180.000 | 0 | 300.000 = 120.000 + 180.000 − 0 |
| Sau ADJ-02, trước hoàn | 220.000 | 120.000 | 130.000 | 30.000 | 220.000 = 120.000 + 130.000 − 30.000 |
| Sau hoàn được xác nhận | 220.000 | 90.000 | 130.000 | 0 | 220.000 = 90.000 + 130.000 − 0 |

Sau ADJ-02, trách nhiệm người dùng còn 90.000 và bảo hiểm còn 130.000. Tiền người dùng đã trả chưa đổi ngay khi giảm phí nên trước hoàn có nghĩa vụ trả lại 30.000; chỉ giao dịch hoàn được xác nhận mới giảm tiền ròng xuống 90.000.

Ví dụ khóa nghiệp vụ: nghĩa vụ đầu ra theo DEMO/M/Q-02/E-02/loại đầu ra/OUT-P2-v2; hồ sơ ngoại lệ theo nghĩa vụ và sự việc gốc đang mở, các lần quan sát chỉ liên kết tới hồ sơ; điều chỉnh theo DEMO/F-02/ADJUSTMENT/ADJ-02; hoàn theo DEMO/F-02/REFUND/mã giao dịch hoàn đã được duyệt. Mã giao dịch phải ổn định qua các lần nhận lại, và nhiều sự kiện trạng thái của cùng giao dịch không được coi là nhiều khoản hoàn. Không dùng run_id vì mỗi lần chạy có thể có mã mới dù nghĩa vụ và quyết định tiền không đổi. Hai lần nhận sự kiện, ba quan sát và bản ghi nhận lại không làm tăng khoản nào.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số lượt hoàn thành, số nghĩa vụ đầu ra và số phiên bản không nhất thiết bằng nhau?
2. Điều gì phân biệt MATCHED tại B với bằng chứng đủ điều kiện tại nguồn A?
3. Khi nguồn dùng nhãn phiên bản dạng chuỗi, vì sao chọn nhãn lớn nhất không chứng minh được hiệu lực?
4. Trạng thái công việc CLOSED có tự chứng minh mọi nghĩa vụ đã có đầu ra không? Vì sao cần mã lý do đóng?
5. AuditEvent và Provenance phục vụ hai câu hỏi truy vết khác nhau như thế nào?
6. Một tiến trình được quyền đọc metadata có đồng nghĩa người xem bảng tổng hợp cũng được xem mọi mã lý do và bộ đếm không?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án câu hỏi 1–6</summary>

1. Chính sách có thể miễn một lượt hoặc yêu cầu nhiều loại đầu ra, còn một đối tượng logic có nhiều phiên bản. Vì thế cần đếm theo nghĩa vụ và quy tắc bao phủ, không dùng số hàng sau phép nối làm số dịch vụ hay số phí.
2. MATCHED trong mô hình bài học còn yêu cầu kho B phản ánh đúng bằng chứng. Nếu A đã có bản đủ điều kiện nhưng B chưa có thì SYNC_PENDING; việc thiếu ở B chưa chứng minh nguồn chưa tạo đầu ra.
3. Nhãn không có thứ tự chung giữa các nguồn và không biểu đạt quan hệ thay thế/rút hiệu lực. Phải tra lịch sử có thẩm quyền, hiệu lực tại mốc, liên kết và trạng thái; nếu mâu thuẫn thì giữ ngoại lệ phiên bản thay vì chọn bản thuận tiện.
4. Không. Có thể đóng vì trùng công việc hoặc vì quyết định miễn/ngoài phạm vi hợp lệ. Mã lý do và bằng chứng phân biệt các kết quả đó với đóng do đã có đầu ra, tránh tăng sai số MATCHED.
5. AuditEvent giúp kiểm tra ai/thành phần nào đã thực hiện sự kiện gì, lúc nào, trên đối tượng nào cho nhu cầu kiểm toán an ninh. Provenance giải thích hoạt động, chủ thể và thực thể đã tạo hoặc biến đổi một bản ghi/phiên bản; hai nhóm bổ sung nhau chứ không thay thế nhau.
6. Không. Quyền của tiến trình và người nhận là hai quyết định riêng; ngay cả metadata và số đếm cũng có thể tiết lộ thông tin. Phải lọc, gộp hoặc ẩn chi tiết theo chính sách người nhận trước khi hiển thị.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lần chạy lưu đủ phạm vi, múi giờ, cutoff_at, observed_at và phiên bản chính sách cùng tham chiếu ảnh chụp.
- [ ] Tập nghĩa vụ chỉ xuất phát từ hoàn thành hợp lệ và chính sách kỳ vọng; mọi loại trừ có lý do, phiên bản và phê duyệt.
- [ ] Khóa phân biệt namespace, cơ sở, dòng yêu cầu, lần thực hiện và loại đầu ra; không nối bằng tên hoặc mã gần giống.
- [ ] Kết luận không có bản ghi chỉ được đưa ra khi quyền, độ phủ và nguồn có thẩm quyền đều đạt; quyền/độ phủ thiếu vẫn giữ chưa biết.
- [ ] Có cả đối chiếu thuận và ngược; bản ghi ngoài cửa sổ chưa bị gán mồ côi khi chưa xác minh phạm vi liên quan.
- [ ] Phiên bản dùng làm bằng chứng còn hiệu lực tại mốc; thay thế/rút hiệu lực và dữ liệu đổi sau khi mở màn hình được kiểm tra trước khi đóng.
- [ ] Hồ sơ cùng sự việc không bị nhân đôi do nhận lại sự kiện; vẫn giữ đầy đủ quan sát, nguyên nhân và nhiệm vụ con.
- [ ] Mỗi nhóm ngoại lệ có đầu mối đúng quyền, hạn hành chính, bằng chứng cần bổ sung và điều kiện đóng kiểm tra được bằng tái đối chiếu.
- [ ] Báo cáo giữ mẫu số theo nghĩa vụ, phần chưa biết và kết luận từng mốc; dữ liệu đến muộn không ghi đè lịch sử cũ.
- [ ] Phí, phần từng bên chịu, tiền đã thu, phải thu và hoàn phải trả tách khỏi đối chiếu; điều chỉnh/hoàn có phê duyệt và khóa chống ghi nhận lặp riêng.
- [ ] Phiếu, log và bảng tổng hợp chỉ chứa metadata/tham chiếu tối thiểu theo quyền người nhận; không sao chép hoặc suy luận nội dung kết quả.
- [ ] Có dấu vết quyền, thao tác, phiên bản và quyết định đóng; người rà soát tái dựng được nhánh thành công lẫn nhánh bị chặn mà không sửa nguồn ngoài thẩm quyền.

## Ghi nhớ

Đối chiếu tốt không phải làm cho số dòng ngoại lệ về 0 bằng mọi cách. Đó là làm cho từng nghĩa vụ được giải thích đúng: đáp ứng bằng bằng chứng nào, chưa đáp ứng vì nguyên nhân gì, điều gì vẫn chưa biết, ai được phép xử lý, mốc nào được dùng và vì sao không phát sinh dịch vụ hay khoản thu trùng.

## Tài liệu tham khảo

Các trang sau là tài liệu gốc HL7 FHIR R4, được kiểm tra để định hướng mô hình dữ liệu và phân biệt vai trò bản ghi. Chúng không ấn định kỳ hạn 60 phút, quy tắc phân nhóm, cách tính phí hoặc quyền truy cập của tình huống giả lập; những quy tắc đó cần chủ quy trình của tổ chức phê duyệt.

1. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): phân biệt yêu cầu dịch vụ với việc theo dõi thực thi và các bản ghi liên quan.
2. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): tham khảo quản trị đối tượng báo cáo, trạng thái và quan hệ với yêu cầu; không dùng để diễn giải nội dung trong bài này.
3. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): tham khảo mô hình theo dõi trạng thái công việc, phân công và hàng đợi xử lý.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo ghi nhận sự kiện phục vụ kiểm toán và kiểm soát truy cập.
5. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo truy nguyên hoạt động, chủ thể và phiên bản của bản ghi.
