# Lưu bằng chứng xác minh và giải thích phần viện phí từng bên chịu

> **Trọng tâm bài học:** thiết kế gói bằng chứng có thể truy ngược từ bản giải thích viện phí tới đúng hồ sơ, lượt phục vụ, dòng dịch vụ và phiên bản căn cứ. **Nguyên tắc cốt lõi:** tách kết luận quyền lợi, phân bổ trách nhiệm và dòng tiền; mọi thay đổi phải giữ lịch sử, được duyệt đúng thẩm quyền và chỉ chia sẻ phần người nhận được phép xem.

## Mục tiêu học tập

- Phân biệt bằng chứng xác minh, quyết định phân bổ và giao dịch thu/hoàn trong một lượt phục vụ giả lập.
- Thiết kế liên kết có phiên bản từ bản giải thích tới căn cứ từng dòng, người duyệt và đối tượng nghiệp vụ liên quan.
- Tính đối chiếu phần từng bên chịu, tiền đã nộp ròng và số còn chờ đối chiếu mà không gán công nợ sai bên.
- Kiểm chứng các nhánh phản hồi thiếu phạm vi, hủy sau thu, hồ sơ nghi trùng và kết quả điều chỉnh bằng tiêu chí nghiệm thu cụ thể.
- Thiết kế bản hiển thị theo mục đích và quyền nhận, đồng thời giữ dấu vết phát hành, thay thế và từ chối truy cập.

Trong vận hành cơ sở y tế, câu trả lời “đã kiểm tra bảo hiểm” chưa đủ để giải thích một khoản viện phí. Người đối chiếu cần biết **đã kiểm tra điều gì, cho ai, cho dịch vụ nào, vào thời điểm nào, dựa trên phiên bản nào và ai được phép kết luận**. Người bệnh lại cần bản giải thích dễ hiểu: số tiền nào là dự kiến, số nào đã được xác nhận, số nào đã thu, số nào đang chờ làm rõ.

Bài học tập trung vào thiết kế nghiệp vụ lưu bằng chứng và tạo bản giải thích tài chính có thể truy ngược. Kiến thức BA nền tảng đã có ở BUSINESS_ANALYSIS, vì vậy ở đây chỉ xét các điểm đặc thù trong chuỗi đặt lịch, tiếp nhận, lượt khám, chỉ định, kết quả, viện phí và đối chiếu quyền lợi.

> **Giới hạn học tập:** mọi mã, đơn vị, mốc thời gian và số tiền dưới đây đều giả lập, độc lập với hồ sơ thật. Các quy tắc phân bổ là giả định riêng của bài, không mô tả quyền lợi bảo hiểm thực tế. Nội dung không tư vấn bảo hiểm, thu nợ, thanh toán, pháp luật, chẩn đoán hay điều trị; không dùng dữ liệu cá nhân để thực hành.

## 1. Ba câu hỏi phải trả lời riêng

Một bản giải thích tốt phải tách ba lớp:

| Lớp | Câu hỏi nghiệp vụ | Sản phẩm cần lưu | Không được suy diễn |
| --- | --- | --- | --- |
| Xác minh quyền lợi | Nguồn phản hồi nói gì về phạm vi, thời điểm, điều kiện của quyền lợi? | Yêu cầu, phản hồi, phạm vi áp dụng và bằng chứng nguồn | Quyền lợi đang có hiệu lực không có nghĩa mọi dịch vụ đều được chi trả |
| Phân bổ trách nhiệm | Theo quyết định và quy tắc đã được chấp thuận trong tình huống, từng bên chịu bao nhiêu? | Bảng phân bổ theo dòng dịch vụ, phiên bản căn cứ, người duyệt | Phần dự kiến của bên bảo hiểm không phải khoản tiền đã nhận |
| Thực nhận và còn phải đối chiếu | Đã ghi nhận khoản thu, hoàn hoặc điều chỉnh nào? | Sổ giao dịch và liên kết tới phần trách nhiệm tương ứng | Có tiền vào không chứng minh đã phân bổ đúng; còn phải thu không tự động thuộc người bệnh |

FHIR R4 phân biệt phản hồi xác minh quyền lợi với phản hồi xét duyệt yêu cầu chi trả. Đây là điểm tham khảo hữu ích để không dùng trạng thái “còn hiệu lực” thay cho một kết luận tài chính cuối cùng. [HL7 FHIR R4: CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html)

Các nhãn như `ESTIMATED`, `UNDER_REVIEW`, `APPROVED_FOR_RELEASE` trong bài là nhãn thiết kế của mô hình giả lập, không phải mã trạng thái chuẩn của FHIR và không tự tạo nghĩa vụ thanh toán ngoài đời.

## 2. Định vị bằng chứng trong đúng chuỗi đối tượng

### 2.1. Không dùng một mã để đại diện cho mọi việc

| Đối tượng | Vai trò trong chuỗi giải thích | Lỗi cần ngăn |
| --- | --- | --- |
| Hồ sơ người bệnh | Xác định hồ sơ được liên kết, gồm lịch sử ánh xạ nếu đã gộp hồ sơ trùng | Gắn bằng chứng của hồ sơ khác do cùng tên |
| Lịch hẹn | Thể hiện dự kiến đến và nguồn phát sinh lượt tiếp nhận | Tính hai lần dịch vụ vì có hai lịch hẹn |
| Lượt khám/lượt phục vụ | Nhóm hoạt động thực tế của một đợt phục vụ theo thiết kế cơ sở | Lấy thông tin quyền lợi của lượt trước cho lượt sau |
| Chỉ định/yêu cầu dịch vụ | Định danh yêu cầu nghiệp vụ cụ thể và trạng thái thực hiện/hủy | Hiểu “đã tạo chỉ định” là “đã thực hiện” |
| Kết quả | Lưu sản phẩm của dịch vụ có kết quả, gồm các phiên bản điều chỉnh | Ghi đè kết quả cũ hoặc tự sinh một khoản thu mới khi kết quả đổi phiên bản |
| Dòng viện phí | Đối tượng có số lượng, giá phiên bản, số tiền và phân bổ trách nhiệm | Dồn mọi căn cứ vào tổng tiền mà không giải thích từng dòng |
| Yêu cầu/phản hồi bảo hiểm | Ghi nhận nội dung đã gửi và phản hồi đúng yêu cầu đó | Dùng một phản hồi cho mọi dịch vụ mà không kiểm tra phạm vi |
| Giao dịch thu/hoàn | Ghi nhận dòng tiền riêng, liên kết đến điều chỉnh và phê duyệt | Coi yêu cầu hoàn là khoản hoàn đã hoàn tất |

Bằng chứng không nhất thiết phải có toàn bộ các liên kết trên. Nó phải có **đủ liên kết cho phạm vi mà nó chứng minh**. Ví dụ, phản hồi hiệu lực thẻ không phải bằng chứng kết quả dịch vụ; bằng chứng hoàn tiền không quyết định dịch vụ có thuộc quyền lợi hay không.

### 2.2. Ba dạng lưu vết bổ sung cho nhau

1. **Bằng chứng nguồn:** nội dung yêu cầu, phản hồi hoặc tài liệu tại phiên bản cụ thể, có mã giao dịch và thời điểm.
2. **Nguồn gốc của kết luận:** ai lập bảng phân bổ, sử dụng bằng chứng và quy tắc nào, phiên bản nào thay thế phiên bản nào.
3. **Nhật ký sử dụng:** ai xem, tải, chia sẻ hoặc bị từ chối truy cập, vào lúc nào, cho mục đích nào.

Nguồn gốc phiên bản và nhật ký truy cập không phải một thứ. FHIR Provenance mô tả hoạt động và tác nhân tạo hoặc sửa một phiên bản tài nguyên; AuditEvent phục vụ ghi nhận sự kiện để kiểm toán, đặc biệt về an toàn và truy cập. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html), [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html)

## 3. Một gói bằng chứng đủ để người khác đối chiếu lại

### 3.1. Danh mục thông tin tối thiểu

| Nhóm trường | Nội dung nên có trong mô hình | Ý nghĩa kiểm soát |
| --- | --- | --- |
| Định danh | `evidence_id`, loại, phiên bản, mã tương quan yêu cầu/phản hồi | Tránh lẫn phản hồi hoặc xử lý lặp |
| Chủ thể/phạm vi | Mã hồ sơ giả lập, lượt phục vụ, quyền lợi, bên bảo hiểm, dòng dịch vụ có liên quan | Không áp dụng ngoài phạm vi |
| Thời gian | Thời điểm dịch vụ được hỏi; lúc gửi, nhận, ghi nhận; khoảng áp dụng được nguồn nêu; múi giờ | Phân biệt “nhận hôm nay” với “áp dụng cho dịch vụ hôm qua” |
| Nội dung đã xác minh | Câu hỏi cụ thể, kết luận của nguồn, điều kiện, ngoại lệ và phần chưa xác định | Không rút gọn thông điệp có điều kiện thành một chữ “đạt” |
| Nguồn và tính toàn vẹn | Hệ thống/kênh nguồn; mã phản hồi; vị trí lưu được kiểm soát; giá trị kiểm tra nội dung nếu dùng | Tìm lại bản gốc và phát hiện thay đổi nội dung |
| Trách nhiệm | Người tiếp nhận, người đánh giá, người duyệt, thời điểm duyệt | Phân biệt thu nhận tài liệu với chấp thuận sử dụng |
| Quan hệ phiên bản | `supersedes`, nguyên nhân thay thế, kết luận bị tác động | Giữ lịch sử và chỉ rõ bản đang được dùng |
| Quyền truy cập | Mục đích, nhóm được xem, mức che thông tin, hạn quyền chia sẻ | Không biến kho chứng cứ thành nơi mọi vai trò đọc được |
| Quản trị vòng đời | Nhóm lưu giữ theo chính sách đã được duyệt, điều kiện hạn chế/xóa, tình trạng giữ phục vụ rà soát | Không tự đặt thời hạn lưu theo cảm tính |

Kho dữ liệu nên lưu đường dẫn nội bộ hoặc tham chiếu cần kiểm tra quyền khi mở, không chép liên kết công khai vào màn hình giải thích. Giá trị băm giúp kiểm tra nội dung có thay đổi so với bản đã lưu hay không; tự nó không chứng minh nguồn đáng tin, quyền truy cập hợp lệ hoặc kết luận tài chính đúng.

Không lưu mật khẩu, mã đăng nhập, mã dùng một lần, toàn bộ nội dung thẻ hoặc hồ sơ y tế không cần thiết trong ghi chú hay nhật ký. Với một nguồn chỉ cho phép giữ mã phản hồi và bản trích tối thiểu, thiết kế phải phản ánh giới hạn đó thay vì mặc định sao chép toàn bộ.

### 3.2. Ví dụ bản ghi miền nghiệp vụ

Đây là cấu trúc minh họa, **không phải FHIR JSON**, không có dữ liệu thật và không chứa thông tin xác thực:

```json
{
  "evidence_id": "EV-SIM-012-03",
  "version": 1,
  "kind": "simulated_payer_decision",
  "subject_ref": "PERSON-SIM-012-A",
  "encounter_ref": "ENC-SIM-012",
  "request_ref": "REQ-SIM-012-03",
  "response_ref": "RESP-SIM-012-03",
  "service_line_refs": ["LINE-SIM-012-B"],
  "service_date": "2030-04-12",
  "received_at": "2030-04-13T09:00:00+07:00",
  "recorded_at": "2030-04-13T09:02:00+07:00",
  "source_ref": "SIM-PAYER-X",
  "protected_content_ref": "EVIDENCE-OBJECT-SIM-012-03",
  "scope": "fictional_final_allocation_for_line_B",
  "review_state": "APPROVED_FOR_USE",
  "reviewed_by": "ROLE-SIM-BENEFIT-REVIEWER",
  "replaces_evidence_ref": "EV-SIM-012-01",
  "replacement_scope": "line_B_allocation_only",
  "unresolved_items": []
}
```

Quan hệ thay thế trên **chỉ áp dụng cho phân bổ dòng B**. Không được suy ra phản hồi mới vô hiệu hóa mọi phần của bằng chứng cũ. Ở quy mô triển khai, cần chỉ rõ người thực hiện được định danh trong hệ thống, không chỉ ghi chung một tên vai trò như ví dụ học tập.

### 3.3. Khi bằng chứng chưa đủ

- Không có phản hồi: giữ `PENDING_SOURCE`, ghi mã yêu cầu và người phụ trách tiếp theo.
- Phản hồi không khớp chủ thể hoặc lượt: đưa vào hàng chờ xác minh, không gắn tạm để “đủ hồ sơ”.
- Nguồn có điều kiện nhưng thiếu tài liệu: ghi riêng điều kiện đang thiếu và số tiền đang chờ xác định.
- Hai phản hồi mâu thuẫn: giữ cả hai, chỉ rõ phạm vi xung đột, không lấy phản hồi mới nhất làm đúng một cách máy móc.
- Bản cũ không còn áp dụng cho thời điểm dịch vụ mới: yêu cầu xác minh lại theo quy trình của mô hình, không sao chép kết luận.
- Nội dung nguồn lỗi hoặc không mở được: không phê duyệt bản giải thích dựa trên một tham chiếu mà người có thẩm quyền không kiểm tra được.

## 4. Từ bằng chứng đến bản giải thích được duyệt

```mermaid
flowchart TD
    A["Tạo yêu cầu đúng hồ sơ, lượt và dòng dịch vụ"] --> B["Nhận và lưu bằng chứng có phiên bản"]
    B --> C{"Khớp chủ thể, thời điểm và phạm vi?"}
    C -->|Không| D["Giữ chờ, ghi điểm thiếu và người xử lý"]
    C -->|Có| E["Lập phân bổ và liên kết căn cứ từng dòng"]
    E --> F{"Có xung đột hoặc chưa xác định?"}
    F -->|Có| D
    F -->|Không| G["Người có quyền rà soát và duyệt"]
    G --> H["Phát hành bản giải thích đúng người nhận"]
    H --> I["Đối chiếu thu, hoàn và công nợ riêng"]
    H --> J["Có sự kiện thay đổi"]
    J --> K["Tạo bản mới, giữ bản cũ và đánh giá tác động"]
    K --> E
```

### 4.1. Các mốc nghiệp vụ cần tách

| Mốc | Điều kiện đi tiếp trong mô hình | Thông tin không được làm mất |
| --- | --- | --- |
| Tiếp nhận bằng chứng | Định danh được nguồn và nội dung/phản hồi | Bản nguyên gốc hoặc tham chiếu được phép lưu |
| Chấp thuận làm căn cứ | Đã kiểm tra phạm vi, thời điểm, chủ thể và thẩm quyền nguồn | Điều kiện, giới hạn và người chấp thuận |
| Lập phân bổ | Mỗi dòng có giá, số lượng, trách nhiệm hoặc khoản chưa xác định | Phiên bản bảng giá, quy tắc và căn cứ |
| Duyệt phát hành | Các số cộng đúng; nhãn dự kiến/chính thức rõ; không tiết lộ dư thừa | Người duyệt, bản được duyệt và đối tượng nhận |
| Đối chiếu dòng tiền | Có giao dịch thực tế và phân bổ giao dịch đúng dòng/đúng bên | Trạng thái thu/hoàn, số còn phải đối chiếu |
| Điều chỉnh | Có nguyên nhân, bản thay thế và người có quyền duyệt | Bản giải thích trước và chênh lệch so với bản đó |

Duyệt phát hành bản giải thích không đồng nghĩa duyệt hoàn tiền, gộp hồ sơ hay sửa kết quả. Mỗi thao tác có người có quyền và bằng chứng riêng. Hệ thống không tự kích hoạt thu hoặc hoàn chỉ vì một bảng phân bổ đã đổi phiên bản.

### 4.2. Công thức đối chiếu, không phải công thức xác định quyền lợi

Với các nhóm trách nhiệm loại trừ lẫn nhau:

```text
Số tiền dòng còn hiệu lực
  = phần người bệnh chịu
  + phần bên bảo hiểm chịu
  + phần cơ sở/bên khác chịu
  + phần chưa xác định

Tiền người bệnh đã nộp ròng
  = khoản thu đã hoàn tất - khoản hoàn đã hoàn tất

Chênh lệch phía người bệnh
  = tiền đã nộp ròng - phần trách nhiệm đã xác nhận
```

Nếu chênh lệch dương, đó là khoản cần đối chiếu theo quy trình, không phải lệnh tự động hoàn. Nếu âm, không tự tạo yêu cầu thu khi trách nhiệm còn chưa xác định hoặc đang tranh soát. Với số tiền được bên bảo hiểm xác nhận, phần chưa nhận được vẫn theo dõi ở bên bảo hiểm; không chuyển sang người bệnh chỉ để làm bằng công nợ.

Các nhóm phải được định nghĩa rõ để một khoản giảm giá không vừa trừ khỏi tổng vừa tính thành “cơ sở chịu”. Tiền đã nhận không được cộng lần nữa vào các phần trách nhiệm. Ở mô hình nhiều bên bảo hiểm, mỗi phần phải có bên chịu cụ thể và không được tính trùng; ca dưới đây chỉ có một bên bảo hiểm.

## 5. Sản phẩm mẫu: hủy dịch vụ, đổi căn cứ và giải thích lại

### 5.1. Dữ kiện khởi đầu

Cơ sở giả lập `FAC-SIM-X` tiếp nhận hồ sơ `PERSON-SIM-012-A`. Một hồ sơ khác `PERSON-SIM-012-B` bị nghi trùng và **chưa được tự động gộp**. Hai lịch hẹn `APT-SIM-012-1`, `APT-SIM-012-2` cùng trỏ tới một yêu cầu đặt lịch; người có quyền xác nhận lịch thứ hai là bản trùng và hủy nó. Chỉ có một lượt phục vụ hợp lệ `ENC-SIM-012`.

Trong lượt này có ba yêu cầu dịch vụ A, B, C, mỗi yêu cầu có một dòng viện phí. Tất cả số lượng bằng 1; bảng giá giả lập `PRICE-SIM-1` dùng VND, không có thuế, giảm giá hoặc số lẻ. Không suy ra ý nghĩa chuyên môn từ tên A, B, C.

Theo bằng chứng ban đầu `EV-SIM-012-01`, bảng `ALLOC-SIM-012/v1` **chỉ là dự kiến**:

| Dòng | Số tiền ban đầu | Bảo hiểm dự kiến chịu | Người bệnh dự kiến chịu |
| --- | ---: | ---: | ---: |
| A | 500.000 | 400.000 | 100.000 |
| B | 800.000 | 400.000 | 400.000 |
| C | 200.000 | 0 | 200.000 |
| **Tổng** | **1.500.000** | **800.000** | **700.000** |

Sổ giao dịch có khoản thu giả lập đã hoàn tất `RCPT-SIM-012-1` bằng 700.000, phân bổ 100.000 cho A, 400.000 cho B, 200.000 cho C. Đây là dữ kiện để thiết kế đối chiếu, không phải đề xuất thu trước trong thực tế.

### 5.2. Diễn biến có kiểm soát

| Sự kiện | Bằng chứng/lưu vết | Tác động được phép trong ca |
| --- | --- | --- |
| Hủy C trước khi thực hiện, sau khi đã thu | `CANCEL-SIM-012-C`, người duyệt, liên kết chỉ định và dòng C | Giảm số tiền C còn hiệu lực về 0; giữ dấu vết 200.000 ban đầu; tạo điều chỉnh được duyệt |
| Hoàn phần C | `REFUND-SIM-012-C` liên kết khoản thu và điều chỉnh, trạng thái hoàn tất | Ghi khoản hoàn 200.000; không chỉ đổi trạng thái chỉ định rồi coi như đã hoàn |
| Nhận phản hồi giả lập mới cho B | `EV-SIM-012-03` chấp thuận dùng, thay riêng căn cứ phân bổ B | Bảo hiểm chịu B tăng từ 400.000 lên 600.000; người bệnh chịu B giảm còn 200.000 |
| Rà soát phần người bệnh đã nộp dư cho B | Bản điều chỉnh được duyệt, không ghi đè khoản thu cũ | Ghi khoản hoàn thứ hai `REFUND-SIM-012-B` 200.000 đã hoàn tất |
| Bảo hiểm chuyển một phần tiền | `REMIT-SIM-012-1`, liên kết A 400.000 và B 250.000 | Ghi nhận đã nhận 650.000; còn 350.000 ở B, không chuyển phần này sang người bệnh |
| Phát hành lại giải thích | `EXPLAIN-SIM-012/v3`, tham chiếu v1 và v2 | Nêu riêng lý do giảm tiền C và đổi phần phân bổ B |

Trong ca này, bằng chứng `EV-SIM-012-02` là xác nhận hủy C và căn cứ của `ALLOC-SIM-012/v2`: tổng còn hiệu lực 1.300.000, bảo hiểm dự kiến 800.000, người bệnh dự kiến 500.000. Phản hồi `EV-SIM-012-03` cùng căn cứ A đã được người có quyền xác nhận đủ cho bản `ALLOC-SIM-012/v3` bên dưới. Đây là giả định quyết định của ca, không phải quy tắc “nhận phản hồi là tự động chốt”.

### 5.3. Bảng trách nhiệm hiện hành và tiền thực nhận

| Dòng | Ban đầu | Điều chỉnh giảm | Còn hiệu lực | Bảo hiểm chịu đã xác nhận | Người bệnh chịu đã xác nhận |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 500.000 | 0 | 500.000 | 400.000 | 100.000 |
| B | 800.000 | 0 | 800.000 | 600.000 | 200.000 |
| C | 200.000 | 200.000 | 0 | 0 | 0 |
| **Tổng** | **1.500.000** | **200.000** | **1.300.000** | **1.000.000** | **300.000** |

Trong phiên bản v3, phần cơ sở/bên khác chịu bằng 0 và phần chưa xác định bằng 0.

```text
Người bệnh đã nộp:                   700.000
Đã hoàn do hủy C:                    200.000
Đã hoàn do điều chỉnh phân bổ B:     200.000
Người bệnh đã nộp ròng:              300.000

Bảo hiểm chịu đã xác nhận:         1.000.000
Bảo hiểm đã chuyển:                  650.000
Còn phải đối chiếu từ bảo hiểm:      350.000

Tổng tiền thực nhận ròng:            950.000
Tiền thực nhận ròng + còn phải thu:  1.300.000
```

Tách bốn số **1.300.000 / 1.000.000 / 650.000 / 350.000** tránh giải thích sai rằng “bảo hiểm đã trả một triệu” hoặc “người bệnh còn thiếu 350.000”. Tổng phần người bệnh 300.000 khớp tiền đã nộp ròng, nhưng một phép cộng đúng không thay thế được kiểm tra nguồn và thẩm quyền phê duyệt.

### 5.4. Mẫu giải thích dành cho người bệnh giả lập

> Bản EXPLAIN-SIM-012/v3 thay thế v2 cho lượt ENC-SIM-012. Tổng tiền dịch vụ còn hiệu lực là 1.300.000 VND. Phần bảo hiểm được xác nhận trong ca giả lập là 1.000.000 VND; phần người bệnh là 300.000 VND.
>
> So với ban đầu, dịch vụ C được hủy làm giảm 200.000 VND. Căn cứ phân bổ dòng B được cập nhật làm phần người bệnh giảm thêm 200.000 VND. Trong dữ liệu minh họa, người bệnh đã nộp 700.000 VND và hai khoản hoàn tổng 400.000 VND đều đã hoàn tất, nên số đã nộp ròng là 300.000 VND, không có chênh lệch phía người bệnh.
>
> Khoản 350.000 VND bảo hiểm chưa chuyển được theo dõi riêng với bên bảo hiểm, không phải khoản người bệnh phải nộp thêm trong bảng này. Mã tiếp nhận câu hỏi của bản giải thích là CASE-SIM-012.

Bản dành cho người bệnh không cần hiển thị toàn bộ sổ đối chiếu hoặc điều khoản giao dịch nội bộ giữa cơ sở và bên bảo hiểm. Mô hình có thể hiển thị thông tin “đang đối chiếu với bảo hiểm” ở mức cần thiết; trường chi tiết nào được đưa ra ngoài phải do chính sách chia sẻ quyết định. FHIR ExplanationOfBenefit là nguồn tham khảo về thông tin giải thích quyền lợi, có lưu ý phân biệt nội dung dành cho người bệnh với thông tin tài chính riêng của các tổ chức. [HL7 FHIR R4: ExplanationOfBenefit](https://hl7.org/fhir/R4/explanationofbenefit.html)

### 5.5. Nhánh gộp hồ sơ và điều chỉnh kết quả

**Hồ sơ nghi trùng:** chỉ sau phê duyệt `MERGE-SIM-012-1`, hồ sơ B mới được ánh xạ tới hồ sơ A. Giữ mã gốc trên từng bằng chứng, người duyệt và thời điểm ánh xạ. Không xóa hồ sơ nguồn, tự chuyển căn cứ bảo hiểm hoặc cộng gộp hai khoản viện phí chỉ vì hai hồ sơ được xác định cùng người. Bản giải thích cần tham chiếu được cả mã nguồn và mã hiện hành mà không cho người dùng không có quyền thấy lịch sử của người khác.

**Kết quả điều chỉnh:** dịch vụ B có `RESULT-SIM-012-B/v1` và bản sửa `v2`, giữ người duyệt, lý do, thời điểm, quan hệ thay thế. Trong ca, thay đổi chỉ liên quan siêu dữ liệu trả kết quả, không làm đổi dịch vụ hoặc số tiền. Do đó không sinh thêm dòng phí và không đổi bảng phân bổ. Nếu một tình huống khác có tác động tới hồ sơ chi trả, mở đánh giá tác động và tạo phiên bản được duyệt, không tự suy ra tác động từ nội dung chuyên môn.

Không đưa nội dung kết quả vào mẫu giải thích viện phí. Người làm tài chính chỉ cần mã/phiên bản và trạng thái có liên quan tới trách nhiệm của họ; họ không đánh giá chẩn đoán, chỉ định hay cách điều trị.

### 5.6. Quyết định thiết kế và tiêu chí nghiệm thu

Bộ đầu ra của ca gồm bản ghi bằng chứng ở mục 3.2, bảng trách nhiệm v3 ở mục 5.3, bản giải thích v3 ở mục 5.4 và các kiểm soát phiên bản ở mục 5.5. Ba quyết định thiết kế giúp bộ đầu ra này kiểm chứng được:

1. **Khóa căn cứ theo dòng và phiên bản:** v3 dùng phần A đã được duyệt từ căn cứ cũ, căn cứ hủy C từ EV-SIM-012-02 và căn cứ B từ EV-SIM-012-03. Như vậy thay riêng B không làm mất nguồn gốc A hoặc đảo ngược việc hủy C. Một bằng chứng có thể phục vụ nhiều dòng, nhưng số tiền được tính tại bảng phân bổ chứ không theo số lần tham chiếu căn cứ.
2. **Giữ sổ tiền riêng với bảng trách nhiệm:** thu 700.000, hoàn 400.000 và bảo hiểm chuyển 650.000 là các sự kiện giả lập độc lập. Thiết kế này giải thích được trường hợp trách nhiệm đã đổi nhưng khoản hoàn còn chờ, thay vì ghi đè tiền cũ cho khớp tổng.
3. **Tạo bản phát hành theo người nhận:** bản nội bộ giữ chuỗi kiểm chứng; bản người bệnh chỉ hiển thị phạm vi được duyệt. Cùng nguồn số liệu nhưng có phép chiếu khác nhau giúp tránh vừa lệch số vừa lộ tài liệu nội bộ.

Các tiêu chí dưới đây kiểm thử trên dữ liệu mô phỏng, không gửi yêu cầu tới bên bảo hiểm hay tạo giao dịch thật:

| Mã | Given – đầu vào | When – sự kiện | Then – đầu ra và dấu vết phải có |
| --- | --- | --- | --- |
| AC-01 | Hai lịch hẹn cùng yêu cầu gốc, lịch thứ hai đã được duyệt hủy vì trùng | Lập giải thích cho ENC-SIM-012 | Chỉ có các dòng A, B, C của một lượt; không có bản sao phí từ lịch đã hủy; truy được quyết định hủy |
| AC-02 | C bị hủy; yêu cầu hoàn C 200.000 mới được duyệt, chưa hoàn tất; chưa có khoản hoàn B | Đọc bảng trách nhiệm và sổ tiền | Phí C còn hiệu lực bằng 0 nhưng tiền người bệnh đã nộp ròng vẫn là 700.000; ghi hoàn C đang chờ, không báo đã hoàn |
| AC-03 | Cả hai khoản hoàn đã hoàn tất, căn cứ v3 được duyệt và bảo hiểm mới chuyển 650.000 | Rà soát bản EXPLAIN-SIM-012/v3 | Tổng còn hiệu lực 1.300.000; bảo hiểm chịu 1.000.000; người bệnh chịu và đã nộp ròng 300.000; 350.000 còn đối chiếu thuộc bảo hiểm |
| AC-04 | EV-SIM-012-03 chưa chứng minh khớp ENC-SIM-012 hoặc phạm vi dòng B | Người lập đề nghị phát hành v3 | Giữ đề nghị ở trạng thái chờ, chỉ rõ điểm thiếu và người xử lý; không nâng số dự kiến thành đã xác nhận, không phát hành v3 như bản được duyệt |
| AC-05 | RESULT-SIM-012-B/v2 chỉ sửa siêu dữ liệu, đánh giá tác động phí bằng 0; đại diện đã hết quyền nhận | Có yêu cầu mở bản giải thích mới | Không phát sinh phí do bản kết quả mới; giữ v1/v2 và lý do sửa; từ chối truy cập của đại diện, lưu sự kiện nhưng không đưa nội dung kết quả vào log |

AC-02 và AC-04 là các nhánh ngoại lệ độc lập, không cộng vào số liệu kết thúc của AC-03. Tương tự, ghi nhận một sự kiện từ chối truy cập không được làm mất lịch sử phát hành đã có.

## 6. Ranh giới quyền truy cập và phát hành

Ma trận sau là thiết kế riêng của bài. Khi áp dụng vào một cơ sở, quyền thực tế phải được xác nhận bằng chính sách của nơi đó, không sao chép nguyên bảng.

| Vai trò giả lập | Được xem theo nhiệm vụ | Không mặc nhiên được làm |
| --- | --- | --- |
| Tiếp nhận | Trạng thái xác minh tối thiểu cho đúng lượt, mã hồ sơ đã đối chiếu | Xem toàn bộ phản hồi chi trả, sửa kết luận phân bổ hoặc gộp hồ sơ |
| Nhân viên đối chiếu quyền lợi | Bằng chứng và điều kiện liên quan các dòng được giao | Tự phê duyệt phần mình lập nếu mô hình yêu cầu kiểm soát hai người |
| Người duyệt quyền lợi | Căn cứ, xung đột, chênh lệch, phạm vi kết luận | Thay kết quả dịch vụ hoặc coi duyệt căn cứ là duyệt hoàn tiền |
| Thu ngân/kế toán theo nhiệm vụ | Bản phân bổ được phát hành, thu/hoàn liên quan, mã phê duyệt | Đọc toàn bộ hồ sơ hoặc chuyển công nợ bảo hiểm sang người bệnh tùy ý |
| Nhóm quản lý hồ sơ/kết quả | Phần hồ sơ và phiên bản thuộc trách nhiệm | Đổi phần tài chính để “khớp” thao tác gộp hoặc sửa kết quả |
| Người bệnh/đại diện đã xác minh | Bản giải thích đúng chủ thể, phạm vi ủy quyền còn áp dụng | Xem tài liệu của hồ sơ nghi trùng trước khi xác minh hoặc nhật ký nội bộ thô |
| Kiểm toán/an toàn theo nhiệm vụ | Lưu vết trong phạm vi được giao và có mục đích xác định | Xem dữ liệu không giới hạn hoặc dùng log làm nơi chứa bản sao hồ sơ |

Một lần đăng nhập thành công chưa đủ để xem mọi chứng cứ. Kiểm tra cần gắn với vai trò, cơ sở, hồ sơ/lượt, mục đích, phạm vi đại diện và thời hạn được cấp quyền. Việc tải xuống hoặc xuất bản giải thích phải có dấu vết, không chỉ việc sửa dữ liệu.

Khi quyền chia sẻ của đại diện hết hạn hoặc bị rút, chặn lần truy cập/phát hành tiếp theo theo chính sách và ghi lại quyết định. Không vì thế tự xóa chứng cứ tài chính đang có cơ sở lưu giữ hợp lệ; cũng không hứa rằng một bản đã được tải xuống trước đó chắc chắn đã bị thu hồi. Không đặt thời hạn lưu bằng một con số tùy ý trong yêu cầu phần mềm.

Bản dành cho người bệnh, bản cho đối chiếu bảo hiểm và bản cho kiểm toán là các **phép chiếu khác nhau** từ cùng dữ liệu nguồn. Tránh tạo ba bảng số độc lập có thể lệch nhau; đồng thời không để việc dùng chung dữ liệu làm mất ranh giới chia sẻ.

## 7. Các kiểm tra nghiệp vụ

| Tình huống kiểm chứng bằng dữ liệu giả lập | Kết quả mong đợi | Bằng chứng quan sát |
| --- | --- | --- |
| Gửi lại cùng phản hồi bảo hiểm | Không nhân đôi căn cứ, phân bổ hoặc tiền đã nhận | Cùng mã tương quan; bản ghi tiếp nhận lặp riêng nếu cần |
| Hai lịch hẹn trùng cùng yêu cầu gốc | Chỉ lượt hợp lệ phát sinh các dòng của ca | Quan hệ lịch hẹn, quyết định hủy bản trùng, không có phí trùng |
| Gộp hồ sơ đang chờ duyệt | Không chuyển liên kết hoặc mở rộng quyền đọc | Hàng chờ, người có quyền xử lý, log từ chối thao tác không hợp lệ |
| Hủy C sau thu nhưng hoàn đang chờ | C còn hiệu lực bằng 0; tiền đã nộp ròng chưa giảm cho tới khi hoàn hoàn tất | Trạng thái yêu cầu hoàn khác giao dịch hoàn hoàn tất |
| Phản hồi mới chỉ sửa B | A và C không bị thay đổi ngoài phạm vi | Bản so sánh v2/v3 và liên kết căn cứ từng dòng |
| Bảo hiểm mới chuyển 650.000 | Phân bổ trách nhiệm vẫn 1.000.000; còn đối chiếu 350.000 | Sổ giao dịch riêng, A 400.000 và B 250.000 |
| Kết quả B có v2 không tác động phí | Giữ v1, đánh dấu bản hiện hành, không thu thêm | Chuỗi phiên bản kết quả và đánh giá tác động tài chính bằng 0 |
| Người đại diện không còn quyền | Không tải được bản mới qua đường dẫn cũ | Quyết định phân quyền hiện hành và sự kiện bị từ chối |
| Hai người sửa cùng một bản | Không để bản sau lặng lẽ xóa căn cứ của bản trước | Phát hiện phiên bản đã đổi; yêu cầu so sánh và duyệt lại |
| Bản giải thích cũ đã được giao | Bản mới nêu bản được thay thế, lý do và phạm vi thay đổi | Lịch sử phát hành; không âm thầm sửa nội dung bản đã giao |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả nghiệp vụ | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ lưu ảnh chụp với tên tệp “đã kiểm tra” | Không giữ mã yêu cầu, thời điểm áp dụng hoặc phạm vi; người rà soát không biết ảnh chứng minh dòng nào | Lưu mã bằng chứng, nguồn, yêu cầu/phản hồi, phạm vi dịch vụ và tham chiếu bản gốc được bảo vệ. Sai: một ảnh cho cả lượt; đúng: từng dòng trỏ tới phần căn cứ áp dụng |
| Đặt một cờ “đã xác minh” ở cấp người bệnh | Gộp kết luận khác lượt, dịch vụ và thời điểm; căn cứ cũ bị dùng cho lần phục vụ mới | Gắn kết luận đúng hồ sơ, lượt, thời điểm và dòng; giữ phần chưa xác định. Hiệu lực hồ sơ không tự chuyển mọi dòng sang đã xác nhận chi trả |
| Ghi đè tổng tiền để che các lần điều chỉnh | Trộn giảm phí với đổi bên chịu; không giải thích được người bệnh giảm 400.000 nhưng phí chỉ giảm 200.000 | Giữ v1/v2/v3; ghi riêng giảm phí C 200.000 và chuyển trách nhiệm B 200.000 từ người bệnh sang bảo hiểm; không sửa số thu cũ |
| Chuyển 350.000 bảo hiểm chưa chuyển sang người bệnh | Nhầm số tiền thực nhận với trách nhiệm đã xác nhận; phát sinh yêu cầu thu sai bên | Giữ bảo hiểm chịu 1.000.000, đã nhận 650.000, còn đối chiếu 350.000 đúng bên; chỉ đổi trách nhiệm khi có căn cứ và phê duyệt riêng |
| Chép nguyên hồ sơ hoặc kết quả vào nhật ký | Dùng log thay kho chứng cứ tạo thêm bản sao nhạy cảm, khó kiểm soát quyền | Log mã đối tượng/phiên bản, tác nhân, thời điểm, mục đích, hành động và kết quả; mở bằng chứng qua tham chiếu kiểm tra quyền, không nhúng nội dung chuyên môn |
| Có lịch sử nhưng mọi liên kết đều trỏ “bản mới nhất” | Khi nguồn đổi, không tái tạo được căn cứ của bản đã giao; một bản lịch sử có thể trông như dùng bằng chứng mới | Cố định phiên bản tại duyệt/phát hành, ghi bản thay thế và phạm vi tác động; bản cũ vẫn trỏ đúng căn cứ từng được sử dụng |

## Bài thực hành

Năm bài dưới đây giải độc lập, không lấy kết quả bài trước làm đầu vào. Mọi mã và số tiền đều giả lập; đơn vị VND, không có thuế, giảm giá, số lẻ hoặc giao dịch thật. Các tình huống thay thế không sửa số liệu kết thúc của sản phẩm mẫu.

### Bài 1. Lập chuỗi căn cứ cho một dòng

**Đầu vào:** EXPLAIN-SIM-012/v3 được duyệt cho ENC-SIM-012, dùng ALLOC-SIM-012/v3. Dòng LINE-SIM-012-B/v1 có số tiền 800.000, bảo hiểm chịu 600.000, người bệnh chịu 200.000. Căn cứ B là EV-SIM-012-03/v1, được duyệt chỉ cho dòng B. RCPT-SIM-012-1/v1 ghi thu đã hoàn tất, trong đó 400.000 phân bổ B; REFUND-SIM-012-B/v1 ghi hoàn 200.000 đã hoàn tất cho chính khoản thu và dòng đó. Người duyệt có mã giả lập REVIEWER-SIM-012.

**Yêu cầu đầu ra:** lập bảng ít nhất 5 liên kết từ bản giải thích tới phân bổ, căn cứ B, dòng B, khoản thu và khoản hoàn; ghi phạm vi và chỗ cần khóa phiên bản. Giải thích vì sao không cộng số trên căn cứ vào sổ tiền.

### Bài 2. Hoàn được duyệt nhưng tiền chưa ra

**Đầu vào:** lượt BT-02 có một dòng còn hiệu lực 900.000; trách nhiệm đã xác nhận là bảo hiểm 600.000, người bệnh 300.000. Người bệnh đã nộp 500.000 qua khoản thu hoàn tất; chưa có khoản hoàn hoàn tất. Yêu cầu hoàn 200.000 đã được người có quyền duyệt nhưng vẫn đang chờ thực hiện.

**Yêu cầu đầu ra:** tính tiền người bệnh đã nộp ròng và chênh lệch với trách nhiệm; viết hai câu giải thích trạng thái. Nêu số tiền ròng sẽ là bao nhiêu nếu sau đó khoản hoàn hoàn tất, đồng thời chỉ rõ vì sao chưa được ghi trước kết quả đó.

### Bài 3. Phản hồi thiếu phạm vi áp dụng

**Đầu vào:** yêu cầu REQ-BT-03 hỏi cho PERSON-BT-03, ENC-BT-03, LINE-BT-03-X, ngày dịch vụ 2030-04-12. Phản hồi RESP-BT-03 có đúng mã chủ thể, dòng và ngày nhưng thiếu mã yêu cầu tương quan, chưa chứng minh liên kết tới đúng lượt. Bản phân bổ nháp ALLOC-BT-03/v2 đang định chuyển từ “dự kiến” sang “đã xác nhận”; chưa có bản đã xác nhận trước đó.

**Yêu cầu đầu ra:** ghi các điểm cần làm rõ, trạng thái của bằng chứng và bản nháp, người phụ trách tiếp theo, cùng một tiêu chí Given–When–Then ngăn phát hành sai. Không tự bổ sung mã còn thiếu theo suy đoán.

### Bài 4. Chọn trường theo người nhận

**Đầu vào:** gói BT-04 có mã lượt, bản giải thích/phiên bản, bảng trách nhiệm từng bên, sổ thu/hoàn liên quan, mã phê duyệt, nội dung phản hồi bảo hiểm nội bộ, nội dung kết quả dịch vụ và log truy cập thô. Chính sách giả lập cho phép thu ngân xem bản phân bổ được duyệt và giao dịch thuộc nhiệm vụ; người bệnh đã xác minh xem bản giải thích của chính mình; kiểm toán được giao rà soát chuỗi phê duyệt và truy cập của BT-04. Cả ba nhiệm vụ đều không cần nội dung kết quả dịch vụ.

**Yêu cầu đầu ra:** tạo ma trận 3 hàng cho thu ngân, người bệnh và kiểm toán, chia trường được xem / bị loại / điều kiện mở rộng quyền. Nêu cách từ chối lần tải tiếp theo khi quyền đại diện hết hạn mà vẫn giữ được lưu vết cũ.

### Bài 5. Thiết kế phát hành thay thế và xử lý xung đột

**Đầu vào:** trong nhánh BT-05 độc lập, EXPLAIN-BT-05/v2 đã được giao. Bản v3 đã được người có quyền duyệt với đủ căn cứ, chỉ đổi phân bổ dòng B; tổng phí không đổi, phần người bệnh giảm 200.000, phần bảo hiểm tăng 200.000. Sổ tiền chưa có giao dịch mới. Hai người cùng sửa nháp dựa trên v2; người thứ nhất đã lưu và phát hành v3, người thứ hai gửi thay đổi bằng phiên bản nền v2.

**Yêu cầu đầu ra:** thiết kế cách hiển thị v2 khi v3 đang có hiệu lực, thông báo thay đổi tối thiểu và 3 tiêu chí nghiệm thu cho khóa phiên bản, từ chối ghi đè do xung đột, cùng nguyên tắc không tạo thu/hoàn từ việc phát hành bản mới. Không biến số tiền thay đổi trách nhiệm thành giao dịch hoàn tất.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án Bài 1

| Liên kết | Phạm vi / phiên bản cần giữ |
| --- | --- |
| EXPLAIN-SIM-012/v3 → ALLOC-SIM-012/v3 | Đúng bảng phân bổ và người duyệt REVIEWER-SIM-012 khi phát hành |
| ALLOC-SIM-012/v3 → EV-SIM-012-03/v1 | Chỉ căn cứ phân bổ B; không thay căn cứ A hoặc C |
| ALLOC-SIM-012/v3 → LINE-SIM-012-B/v1 | Đúng dòng 800.000 với phần 600.000 / 200.000 |
| LINE-SIM-012-B/v1 → RCPT-SIM-012-1/v1 | Phần thu 400.000 của B, không lấy tổng thu của cả lượt |
| REFUND-SIM-012-B/v1 → RCPT-SIM-012-1/v1 và LINE-SIM-012-B/v1 | Hoàn 200.000 đã hoàn tất, truy được khoản thu gốc và dòng được hoàn |

Khóa phiên bản của mọi bản tham gia giải thích tại thời điểm duyệt; giao dịch đã ghi sổ được tham chiếu bằng định danh bất biến, không ghi đè. EV là căn cứ xác định trách nhiệm, không phải chứng từ tiền vào; cộng EV vào sổ sẽ tính trùng. Phía người bệnh của B có tiền ròng 400.000 − 200.000 = 200.000, khớp trách nhiệm B.

### Đáp án Bài 2

Tiền đã nộp ròng hiện tại = 500.000 − 0 = **500.000**; chênh lệch = 500.000 − 300.000 = **200.000**. Có thể giải thích: “Phần trách nhiệm đã xác nhận của người bệnh là 300.000 VND, số đã nộp ròng hiện ghi nhận 500.000 VND. Khoản hoàn 200.000 VND đã được duyệt nhưng đang chờ thực hiện, chưa được ghi là đã hoàn.”

Khi có giao dịch hoàn tất, tiền ròng mới là 300.000 và chênh lệch bằng 0. Phê duyệt là mốc kiểm soát, không phải bằng chứng tiền đã ra; do đó chưa giảm số tiền ròng trước mốc hoàn tất.

### Đáp án Bài 3

Cần đối chiếu mã yêu cầu tương quan và liên kết tới ENC-BT-03 bằng dữ kiện nguồn có thể kiểm chứng; không điền mặc định chỉ vì ba trường còn lại khớp. Bằng chứng ở trạng thái chờ làm rõ phạm vi, bản ALLOC-BT-03/v2 giữ nhãn dự kiến/chờ rà soát, chưa được phát hành như trách nhiệm đã xác nhận. Nhân viên đối chiếu được giao tập hợp điểm thiếu, sau đó chuyển người có quyền duyệt căn cứ; bài tập không yêu cầu liên hệ bên thật.

**Given** RESP-BT-03 chưa chứng minh được yêu cầu/lượt, **When** đề nghị chuyển bản nháp sang đã xác nhận, **Then** chặn chuyển trạng thái, lưu điểm thiếu và người xử lý, không ghi đè trạng thái bằng chứng. Khớp chủ thể không chứng minh đầy đủ phạm vi của một phản hồi.

### Đáp án Bài 4

| Người nhận | Được xem trong nhiệm vụ BT-04 | Bị loại / điều kiện mở rộng |
| --- | --- | --- |
| Thu ngân | Mã lượt, bản phân bổ và phiên bản được duyệt, sổ thu/hoàn liên quan, mã phê duyệt | Không mặc nhiên xem phản hồi nguyên vẹn, log thô hoặc kết quả; cần nhiệm vụ và quyền riêng nếu phát sinh nhu cầu ngoài phạm vi |
| Người bệnh đã xác minh | Bản giải thích đúng chủ thể, phần từng bên chịu, thu/hoàn và trạng thái liên quan được duyệt chia sẻ | Không xem phản hồi nội bộ nguyên gói hay log thô; việc đại diện phải kiểm tra phạm vi và thời hạn ủy quyền |
| Kiểm toán được giao | Căn cứ trong phạm vi BT-04, người duyệt, phiên bản, giao dịch liên quan và log cần cho cuộc rà soát | Không được mở rộng sang hồ sơ khác hoặc nội dung kết quả chỉ vì có vai trò kiểm toán; cần nhiệm vụ và quyền bổ sung phù hợp |

Nội dung kết quả dịch vụ bị loại khỏi cả ba vì không phục vụ nhiệm vụ đã nêu. Khi đại diện hết quyền, kiểm tra quyền hiện hành ở mỗi lần mở/tải, từ chối lần tiếp theo và ghi sự kiện tối thiểu. Giữ lịch sử theo chính sách lưu giữ được duyệt, không hứa thu hồi được bản đã tải từ trước.

### Đáp án Bài 5

V2 hiển thị “Đã được thay thế bởi EXPLAIN-BT-05/v3”, giữ nội dung, thời điểm giao và căn cứ cũ. V3 dẫn lại v2, nêu chỉ thay phân bổ dòng B, tổng phí không đổi, phần người bệnh giảm 200.000 và bảo hiểm tăng 200.000. Không ghi “đã hoàn 200.000” vì sổ chưa có giao dịch mới.

1. **Given** v3 đã duyệt, **When** phát hành, **Then** khóa bản cùng căn cứ/phiên bản, người duyệt, phạm vi người nhận và liên kết thay v2; không âm thầm sửa v2.
2. **Given** phiên bản hiện hành đã là v3, **When** người thứ hai gửi nháp dựa trên v2, **Then** từ chối ghi đè, cho so sánh khác biệt và yêu cầu rà soát lại; giữ cả dấu vết xung đột.
3. **Given** trách nhiệm thay đổi nhưng chưa có giao dịch mới, **When** đọc v3 và sổ tiền, **Then** trách nhiệm cập nhật theo bản được duyệt nhưng số thu/hoàn hoàn tất giữ nguyên. Nếu cần xử lý chênh lệch, đó là luồng được kiểm soát riêng, không là tác dụng phụ của việc phát hành.

</details>

## Câu hỏi tự kiểm tra

1. Một phản hồi cho biết quyền lợi còn hiệu lực có đủ để đánh dấu tất cả dòng viện phí “bảo hiểm chịu đã xác nhận” không? Vì sao?
2. Bằng chứng nguồn, nguồn gốc tạo bản phân bổ và nhật ký tải bản giải thích trả lời ba câu hỏi khác nhau nào?
3. Giá trị băm của một tệp khớp bản đã lưu chứng minh được điều gì, và không chứng minh được điều gì?
4. Vì sao gộp hai hồ sơ nghi trùng sau phê duyệt không đồng nghĩa cộng dồn hai lượt hoặc hai khoản tiền?
5. Nếu kết quả v2 chỉ sửa siêu dữ liệu, vì sao vẫn giữ v1 nhưng không tự sinh dòng phí mới?
6. Bản giải thích có số cộng đúng có thể vẫn không đủ điều kiện phát hành trong những trường hợp nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Phản hồi hiệu lực chỉ chứng minh phạm vi được nguồn trả lời cho thời điểm liên quan; từng dòng còn phải kiểm tra điều kiện, căn cứ và thẩm quyền xác nhận trách nhiệm. Không chuyển nhãn ở cấp người bệnh thành kết luận cho mọi dịch vụ.
2. Bằng chứng nguồn trả lời “nguồn nào đã nói gì, áp dụng cho đâu”; nguồn gốc bản phân bổ trả lời “ai tạo/sửa, dùng phiên bản căn cứ nào”; nhật ký tải trả lời “ai đã truy cập/chia sẻ, khi nào, mục đích và kết quả gì”. Tách ba lớp để vừa tái tạo quyết định vừa kiểm tra sử dụng dữ liệu.
3. Băm khớp giúp phát hiện nội dung có khác với bản dùng đối chiếu hay không trong cơ chế kiểm tra đang dùng. Nó không tự xác thực nguồn, quyền được lưu/xem hoặc tính đúng của kết luận; một tệp sai từ đầu vẫn có thể có băm ổn định.
4. Gộp là thay quan hệ định danh có lưu mã nguồn và phê duyệt. Lượt, chỉ định, dòng phí và giao dịch có định danh riêng; cộng dồn theo tên người sẽ tính trùng hoặc làm mất nguồn gốc, nên từng liên kết phải được rà soát riêng.
5. Giữ v1 để tái tạo bản từng được sử dụng và giải thích lý do sửa; v2 là phiên bản kết quả, không phải một lần cung cấp dịch vụ mới. Chỉ khi đánh giá tác động phát hiện căn cứ nghiệp vụ tài chính khác mới mở luồng điều chỉnh riêng có duyệt.
6. Có thể thiếu phạm vi nguồn, căn cứ xung đột, người duyệt chưa có quyền, bản đã bị thay thế hoặc người nhận không còn quyền. Phép cộng chỉ kiểm tra số, không thay thế kiểm tra nguồn, phiên bản và quyền phát hành.

</details>

## Checklist trước khi xuất bản

- [ ] Gắn bằng chứng đúng hồ sơ, lượt, thời điểm và dòng dịch vụ; không chỉ lưu cờ cấp người bệnh.
- [ ] Lưu mã tương quan yêu cầu/phản hồi, nguồn và phần điều kiện/chưa xác định; không tự lấp trường thiếu.
- [ ] Thử truy ngược từ bản giải thích tới phiên bản căn cứ từng dòng và người duyệt mà không dùng liên kết “bản mới nhất”.
- [ ] Tách nhãn dự kiến, chờ rà soát và đã xác nhận; chặn phát hành như đã xác nhận khi còn xung đột phạm vi.
- [ ] Đối chiếu tổng dòng còn hiệu lực với các phần trách nhiệm loại trừ lẫn nhau, kể cả phần chưa xác định.
- [ ] Tính tiền nộp ròng chỉ bằng giao dịch đã hoàn tất; thử nhánh hoàn đã duyệt nhưng còn chờ.
- [ ] Giữ số bảo hiểm chịu, số đã nhận và số còn đối chiếu ở ba trường riêng; không chuyển số chậm chuyển sang người bệnh.
- [ ] Thử lịch hẹn trùng và hồ sơ nghi trùng: không phí trùng, không gộp trước duyệt, không mất mã nguồn.
- [ ] Thử kết quả điều chỉnh không tác động phí: giữ chuỗi phiên bản, ghi đánh giá tác động và không tự sinh phí.
- [ ] Kiểm tra quyền tại mỗi lần mở/tải, lọc bản theo người nhận và ghi sự kiện từ chối khi quyền đại diện hết hạn.
- [ ] Khóa bản phát hành, nêu bản thay thế và lý do; thử xung đột sửa trên phiên bản nền cũ và chặn ghi đè lặng lẽ.
- [ ] Chỉ dùng dữ liệu giả lập; không để nội dung kết quả, bí mật đăng nhập hoặc bản sao hồ sơ dư thừa trong log, bài tập hay bản chia sẻ.

## 8. Tóm lược

Bằng chứng xác minh chỉ có giá trị giải thích khi gắn đúng chủ thể, lượt phục vụ, dịch vụ, thời điểm và phiên bản. Bản giải thích phải phân biệt **quyền lợi dự kiến, trách nhiệm được xác nhận, tiền thực nhận và phần còn đối chiếu**.

Trong ca giả lập, tổng phí giảm do hủy C khác với phần người bệnh giảm do đổi phân bổ B. Hủy sau thu, gộp hồ sơ trùng và sửa kết quả đều cần lưu vết riêng, không tự làm thay đổi trách nhiệm tài chính ngoài phạm vi được duyệt. Lưu đúng bằng chứng và chia sẻ đúng phần cần thiết là hai yêu cầu phải đạt đồng thời.

## Tài liệu tham khảo

Các tài liệu dưới đây được mở để đối chiếu mô hình khái niệm; không phải căn cứ tính quyền lợi hoặc nghĩa vụ thanh toán tại Việt Nam. Các mã, luồng duyệt và số tiền trong bài là thiết kế giả lập của bài học, không phải quy tắc do HL7 quy định.

- [HL7 FHIR R4 — CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html): tham khảo phạm vi phản hồi xác minh hiệu lực và chi tiết quyền lợi.
- [HL7 FHIR R4 — ExplanationOfBenefit](https://hl7.org/fhir/R4/explanationofbenefit.html): tham khảo cấu trúc thông tin giải thích quyền lợi cho người bệnh.
- [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo nguồn gốc và quan hệ phiên bản của tài nguyên.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo sự kiện phục vụ kiểm toán và ranh giới nhật ký truy cập.
