# Xử lý kết quả về trước khi HIS nhận được xác nhận đã lấy mẫu

> **Trọng tâm bài học:** Đối soát bản kết quả đến sớm bằng bốn mốc thời gian, năm trục trạng thái và bằng chứng liên kết có nguồn, quyền, phiên bản. **Nguyên tắc cốt lõi:** Thứ tự nhận bản tin không chứng minh thứ tự sự kiện; giữ dữ liệu và chủ việc trong lúc chờ, không tự tạo xác nhận còn thiếu, viết lại ảnh chụp cũ hoặc nhân tác động tài chính.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt thời điểm sự kiện tại nguồn, thời điểm gửi, thời điểm HIS nhận và thời điểm liên kết được chấp nhận.
- Tách lưu bản tin, xác minh tham chiếu, nhận đủ bằng chứng, phát hành cho người có quyền và đối soát tài chính.
- Đặc tả cách giữ bản kết quả đến sớm mà không tự tạo xác nhận còn thiếu hoặc làm mất trách nhiệm theo dõi.
- Xử lý bản tin lặp, cùng mã khác nội dung, phiên bản cũ và dữ kiện mâu thuẫn theo đường có thẩm quyền.
- Lập bảng đối soát cho một ca giả lập mà không nhân số chỉ định, số dịch vụ hoặc số tiền theo số lần nhận.

## 1. Phạm vi: thứ tự bản tin không phải thứ tự sự kiện nghiệp vụ

Trong luồng dữ liệu y tế, HIS có thể nhận một bản kết quả trước khi nhận được thông điệp xác nhận sự kiện mà quy trình đối soát hành chính đang chờ. Hai bản tin đi qua những hàng đợi, thời điểm gửi và lần truyền khác nhau. Nếu phần mềm lấy thứ tự đến làm thứ tự thực tế, nó dễ tự ghi một sự kiện chưa được xác nhận, gắn kết quả sai lượt hoặc tạo thêm chỉ định để làm cho dữ liệu có vẻ khớp.

Bài thuộc **BUSINESS_DOMAIN_HEALTHCARE**, nối dữ liệu từ hồ sơ, lịch, lượt, chỉ định và kết quả tới viện phí/bảo hiểm. Kiến thức BA cơ bản đã có trong BUSINESS_ANALYSIS; ở đây chỉ tập trung vào ranh giới bằng chứng, thứ tự dữ liệu, phiên bản và trách nhiệm giữa hai hệ thống.

> **Giới hạn bắt buộc:** Toàn bộ mã, bản tin, thẻ, vai trò, thời gian và số tiền dưới đây là giả lập. Người học chỉ làm việc với thẻ giấy phi sinh học và bản ghi điện tử trừu tượng. Tên sự kiện “đã lấy mẫu” được giữ để nhận diện nhãn nghiệp vụ của đề bài, không phải hướng dẫn tạo ra sự kiện đó. Bài không mô tả lấy, chuẩn bị, xử lý hoặc vận chuyển mẫu; không có tác nhân, vật liệu thật, thông số hay kỹ thuật xét nghiệm; không diễn giải nội dung kết quả, chẩn đoán hoặc điều trị. Mọi xác nhận thuộc chuyên môn là đầu vào được nguồn có thẩm quyền cung cấp, không do HIS suy diễn.

**HIS** trong bài là hệ thống tiếp nhận và tổng hợp dữ liệu vận hành của cơ sở giả lập. **LIS** là tên hệ thống nguồn gửi bản tin kết quả trong mô hình. Việc dùng hai tên này không quy định mọi cơ sở phải phân chia hệ thống như vậy.


## 2. Tách đúng các đối tượng trước khi nối dữ liệu

Câu “đã có kết quả” thường được dùng để chỉ nhiều việc: nguồn đã lập bản ghi, cổng tích hợp đã nhận thông điệp, HIS đã nhận đủ căn cứ, hoặc một người đã mở bản hiện hành. Các việc này không thay thế cho nhau.

| Đối tượng | Câu hỏi nghiệp vụ | Mã giả lập | Không được tự suy ra |
|---|---|---|---|
| Chủ thể trong ca học tập | Thông tin đang nói về ai? | SUB-11 | Không xác định bằng tên giống nhau |
| Hồ sơ tại cơ sở | Bản ghi đại diện nào được tham chiếu? | HS-11 | Không đồng nhất với mọi mã ở hệ thống khác |
| Lịch hẹn | Dự kiến phục vụ vào lúc nào? | LH-11 | Không chứng minh đã có sự kiện |
| Lượt | Bối cảnh tiếp nhận nào? | LK-11 | Không đồng nghĩa đã thu đủ tiền |
| Chỉ định/yêu cầu dịch vụ | Yêu cầu nào đang được đáp ứng? | CD-A | Không được tạo thêm chỉ vì thông điệp đến sớm |
| Phiếu điều phối hành chính | Các dòng được theo dõi trên phiếu nào? | PD-11 | Không phải mã chung cho mọi đối tượng |
| Bản ghi thẻ phi sinh học | Tham chiếu giả lập nào được khai báo? | THE-A | Có mã không chứng minh quan hệ đã được chấp nhận |
| Sự kiện xác nhận từ nguồn | Nguồn nào đã xác nhận nhãn sự kiện nào? | EV-A/v1 | Không được dựng từ thời điểm kết quả |
| Bản kết quả | Phiên bản đầu ra nào được nguồn công bố? | KQ-A/v1 | Không chứng minh HIS đã nhận thông điệp EV-A |
| Lần truyền/bản tin | Gói nào được gửi và nhận vào lúc nào? | MSG-R-A | Không phải một lần cung cấp dịch vụ mới |
| Hồ sơ ngoại lệ | Ai đang xử lý phần thiếu hoặc mâu thuẫn? | EX-A | Đóng ngoại lệ dữ liệu không tất toán viện phí |

Một chỉ định có thể được tham chiếu bởi nhiều bản tin và nhiều phiên bản đầu ra. Một bản tin nhận lại không tạo thêm chỉ định. Một kết quả sửa hành chính không mặc nhiên tạo thêm lần thực hiện. Quan hệ giữa yêu cầu, bản ghi thẻ và đầu ra cần được cơ sở xác định theo phạm vi dịch vụ; bài không đặt mặc định mọi quan hệ là một-một.

Tham khảo FHIR R4, DiagnosticReport biểu diễn thông tin của bản báo cáo và có thể tham chiếu tới yêu cầu cùng các đối tượng liên quan. Bài chỉ dùng sự phân biệt giữa bản báo cáo và các tham chiếu của nó, không sử dụng hay diễn giải dữ liệu chuyên môn. [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html).

## 3. Bốn mốc thời gian cần giữ riêng

Giả sử nguồn ghi nhận một sự kiện ở thời điểm 08:50 nhưng HIS nhận thông điệp lúc 09:07. HIS nhận bản kết quả lúc 09:01 không làm cho sự kiện nguồn có thời điểm 09:01, cũng không cho phép phần mềm điền 08:50 khi chưa nhận được căn cứ.

| Mốc | Ý nghĩa | Ai chịu trách nhiệm dữ liệu | Cách dùng |
|---|---|---|---|
| Thời điểm sự kiện tại nguồn | Thời điểm nguồn khai báo sự kiện xảy ra | Nguồn có thẩm quyền | Tái dựng trình tự nghiệp vụ theo bằng chứng |
| Thời điểm nguồn gửi | Lần truyền được phát đi | Hệ thống gửi | Giải thích chênh lệch vận hành giữa nguồn và nơi nhận |
| Thời điểm HIS nhận | Bản tin được HIS tiếp nhận | Hệ thống nhận | Chứng minh dữ liệu nào đã có tại một ảnh chụp |
| Thời điểm chấp nhận liên kết | HIS áp dụng kết luận hành chính hợp lệ | Vai trò/hệ thống được phân quyền | Xác định phiên bản quan hệ đang có hiệu lực |

Cần giữ múi giờ hoặc độ lệch UTC và phân biệt giờ nguồn với giờ máy nhận. Nếu nguồn không cung cấp mốc đủ tin cậy, ghi rõ “chưa đủ căn cứ”, không mượn giờ hệ thống nhận để thay thế mà không công bố.

### 3.1. Câu hỏi đúng khi kết quả đến trước

Không hỏi ngay “sự kiện nào phải được tự điền thêm?”, mà hỏi:

1. Đây là kết quả của đúng chủ thể, lượt và yêu cầu đang xét không?
2. Mã bản ghi thẻ đang ở cùng không gian cấp phát và đúng phiên bản quan hệ không?
3. Thông điệp xác nhận đang thiếu ở HIS hay nguồn chưa có xác nhận?
4. Nguồn gửi kết quả có thẩm quyền đối với loại bản tin và phạm vi tổ chức này không?
5. Bằng chứng nào cần bổ sung trước khi chấp nhận liên kết, ai giữ việc trong lúc chờ?
6. Có phiên bản kết quả mới hơn hoặc một quyết định đính chính đang mở không?

### 3.2. Ảnh chụp quá khứ không được nhận bằng chứng tương lai

Báo cáo chốt 09:05 có thể đúng khi ghi “đã nhận KQ-A/v1, chưa nhận EV-A”. Khi EV-A đến 09:07, báo cáo chạy lại 09:10 có kết luận mới. Hai báo cáo cần giữ mốc trích xuất và nguồn tương ứng; không sửa báo cáo 09:05 như thể khi đó đã biết EV-A.

Có thể bổ sung chú thích rằng ngoại lệ đã được xử lý ở đợt sau, nhưng đó là liên kết giữa các đợt đối soát, không phải viết lại điều đợt cũ từng nhìn thấy.

## 4. Hợp đồng dữ liệu phải xác định điều gì?

Hợp đồng dữ liệu là thỏa thuận giữa các hệ thống và người phụ trách về danh tính nguồn, loại thông điệp, mã tương quan, phiên bản, phản hồi và phạm vi tác động. Nó không chỉ là danh sách trường JSON.

### 4.1. Khóa và bằng chứng tối thiểu

| Nhóm | Dữ liệu cần làm rõ | Lý do |
|---|---|---|
| Nguồn | Hệ thống, tổ chức, loại sự kiện, phiên bản hợp đồng | Tránh nhận đúng định dạng từ sai phạm vi |
| Danh tính thông điệp | Mã thông điệp và không gian cấp mã | Tách thông điệp mới khỏi lần nhận lại |
| Danh tính bản nghiệp vụ | Mã bản kết quả/sự kiện, phiên bản | Tách lần truyền khỏi nội dung có phiên bản |
| Bộ tham chiếu | Hồ sơ, lượt, chỉ định, bản ghi thẻ, nguồn cấp mã | Tránh ghép bằng một mã đơn lẻ |
| Thời gian | Giờ sự kiện, gửi, nhận, chấp nhận; múi giờ | Giải thích đến sớm, đến muộn và mốc báo cáo |
| Quan hệ thay thế | Bản cũ, bản mới, căn cứ đính chính | Không chọn theo “bản vừa đến” một cách mù quáng |
| Thẩm quyền | Người/nguồn xác nhận và phạm vi quyền | Không biến tài khoản tích hợp thành người phê duyệt mọi việc |
| Kết quả xử lý | Đã lưu, chờ bằng chứng, từ chối, mâu thuẫn | Tránh coi phản hồi kỹ thuật là chấp nhận nghiệp vụ |
| Chủ ngoại lệ | Nhóm, cá nhân, hạn rà soát hành chính | Không để bản tin nằm im trong một hàng đợi vô chủ |

Mã thông điệp có thể duy nhất trong một hệ thống nhưng trùng ở hệ thống khác. Vì vậy khóa chống lặp cần có nguồn cấp mã. Mã sự kiện nguồn và mã lần truyền cũng có thể khác nhau; hợp đồng phải nêu cách nhận diện cùng một sự kiện khi nó đi qua nhiều lần truyền.

### 4.2. Phong bì minh họa, không phải bản tin triển khai

```json
{
  "sourceSystem": "LIS-SIM",
  "messageId": "MSG-R-A",
  "messageKind": "REPORT_REFERENCE",
  "contractVersion": "HC-ADMIN-11/v1",
  "businessObject": {
    "id": "KQ-A",
    "version": "1"
  },
  "references": {
    "recordId": "HS-11",
    "encounterId": "LK-11",
    "requestId": "CD-A",
    "simulationCardId": "THE-A"
  },
  "sourceEventTime": "2030-06-22T08:57:00+07:00",
  "sentTime": "2030-06-22T08:58:00+07:00",
  "abstractPayload": "NO_CLINICAL_CONTENT"
}
```

Đây là phong bì nội bộ để thảo luận yêu cầu BA, **không phải schema FHIR hay hợp đồng tích hợp hoàn chỉnh**. Trường simulationCardId chỉ thuộc mô phỏng phi sinh học của bài. Không dùng ví dụ này để truyền thông tin thật hoặc suy ra một hệ thống đã tuân thủ tiêu chuẩn.

HIS tự lưu thời điểm nhận của mình bên ngoài những giá trị do nguồn khai báo. Không cho nguồn ghi đè giờ HIS nhận. Hệ thống cũng cần giữ dấu vết dữ liệu gốc theo chính sách đã được đơn vị có thẩm quyền duyệt, thay vì chỉ giữ bản đã biến đổi cuối cùng.

FHIR messaging mô tả trao đổi bản tin và phản hồi trong một hợp đồng giữa các ứng dụng. Bài vận dụng nguyên tắc cần nêu rõ hợp đồng xử lý; những trạng thái nội bộ dưới đây do ca học tập quy ước, không phải yêu cầu mặc định của FHIR. [HL7 FHIR R4: Messaging](https://hl7.org/fhir/R4/messaging.html).

## 5. Năm trục trạng thái không được gộp thành một

HIS có thể đã lưu bản tin thành công nhưng chưa đủ căn cứ ghép vào hồ sơ hiện hành. Cần thể hiện trạng thái nào thuộc đối tượng nào.

| Trục | Trạng thái minh họa | Nguồn có quyền kết luận | Điều độc lập |
|---|---|---|---|
| Tiếp nhận bản tin | RECEIVED, REPLAY_SEEN, REJECTED_FORMAT | Cổng tiếp nhận | Không kết luận liên kết đúng |
| Kiểm tra tham chiếu | REFERENCES_MATCHED, REFERENCES_CONFLICT | Bộ quy tắc hành chính/đầu mối xác minh | Không tự tạo xác nhận chuyên môn |
| Đủ bằng chứng liên kết | WAITING_EVENT, READY_FOR_REVIEW, LINK_ACCEPTED | Nguồn xác nhận và người được phân quyền | Không chứng minh đã thông báo tới người dùng |
| Bản kết quả | Phiên bản nguồn, quan hệ thay thế, phạm vi hiển thị | Nguồn phát hành và chính sách truy cập | Không đồng nghĩa đã thu tiền |
| Tài chính | Nghĩa vụ, đã thu, phải thu, phải hoàn, đã hoàn | Sổ viện phí và nguồn giao dịch | Không suy ra từ thời điểm bản tin |

Các nhãn tiếng Anh là thiết kế nội bộ của ca, không phải mã chuẩn. Khi triển khai cần xác định rõ khả năng thể hiện nhiều chiều trên màn hình và báo cáo.

### 5.1. Lưu được không có nghĩa được hiển thị rộng

Việc nhận và lưu một bản tin có thể cần để điều tra hoặc đối soát. Quyền mở nội dung kết quả là quyết định khác. Trong ca này, nhân viên điều phối chỉ xem tham chiếu, nguồn, phiên bản, trạng thái và chủ việc; không xem nội dung chuyên môn.

Một phản hồi “đã nhận” phải nói rõ tầng nào đã nhận. Ví dụ: “HIS đã lưu MSG-R-A; liên kết chờ EV-A; EX-A do nhóm đối soát phụ trách”. Không trả nhãn “hoàn tất” nếu chỉ một tầng kỹ thuật xong.

### 5.2. Không tự suy diễn từ bằng chứng gián tiếp

- Kết quả tồn tại không cho phép HIS tạo thay một thông điệp xác nhận còn thiếu.
- Mã thẻ xuất hiện trong báo cáo không chứng minh mọi liên kết trước đó đều đã được xác minh.
- Chỉ định đang mở không chứng minh không có sự kiện ở nguồn.
- Một khoản đã thu không chứng minh hoạt động đã diễn ra.
- Không thấy thông điệp trong HIS không chứng minh thông điệp chưa từng được nguồn tạo hoặc gửi.
- Quá hạn rà soát hành chính không chứng minh dữ liệu đúng hay sai.

## 6. Luồng xử lý kết quả đến sớm

Trong chính sách giả lập của ca học tập, HIS lưu bản kết quả đủ điều kiện tiếp nhận vào vùng có kiểm soát, tạo việc chờ đối soát và chỉ chấp nhận liên kết hiện hành khi các cổng bằng chứng đã đạt. Chính sách này mô tả cách quản trị dữ liệu, không quyết định chăm sóc thực tế.

```mermaid
flowchart TD
    A["Nhận phong bì kết quả giả lập"] --> B{"Nguồn và định dạng hợp lệ?"}
    B -- "Không" --> C["Lưu dấu vết từ chối đúng quyền"]
    B -- "Có" --> D{"Lặp hay xung đột mã?"}
    D -- "Lặp đúng nội dung" --> E["Trả kết quả xử lý đã lưu"]
    D -- "Cùng mã khác nội dung" --> F["Mở ngoại lệ có chủ"]
    D -- "Mới" --> G["Lưu bản nguồn và mốc nhận"]
    G --> H{"Bộ tham chiếu khớp?"}
    H -- "Không" --> F
    H -- "Có" --> I{"Đủ xác nhận nguồn?"}
    I -- "Chưa" --> J["Giữ chờ bằng chứng và giao theo dõi"]
    I -- "Đủ" --> K["Kiểm lại phiên bản và quyền hiện hành"]
    J -- "Có dữ kiện bổ sung hợp lệ" --> K
    K --> L{"Còn phù hợp để chấp nhận?"}
    L -- "Không" --> F
    L -- "Có" --> M["Chấp nhận liên kết và lưu căn cứ"]
    M --> N["Đọc lại, thông báo trạng thái theo quyền"]
```

Đường từ chờ bằng chứng sang kiểm lại chỉ được kích hoạt khi có dữ kiện bổ sung hoặc quyết định xử lý hợp lệ. Một lịch chạy lại hay một lần bấm “thử lại” không thay thế bằng chứng đang thiếu.

### 6.1. Các cổng bắt buộc

1. **Cổng nguồn:** đúng hệ thống, tổ chức, loại thông điệp và hợp đồng được phép.
2. **Cổng tính duy nhất:** phân loại nhận mới, nhận lại hay xung đột nội dung.
3. **Cổng tham chiếu:** hồ sơ, lượt, chỉ định, thẻ và phiên bản quan hệ có đủ căn cứ.
4. **Cổng bằng chứng:** xác nhận đang thiếu đã thực sự tới hoặc đã có quyết định ngoại lệ có thẩm quyền cho đúng phạm vi.
5. **Cổng phiên bản tại điểm chấp nhận:** nguồn hoặc quan hệ có vừa thay đổi trong lúc chờ không?
6. **Cổng hậu kiểm:** đọc lại cho thấy chỉ liên kết hợp lệ được cập nhật; bản cũ, ngoại lệ và tài chính vẫn đúng.

Nếu một cổng không đạt, phải giữ lý do, chủ việc và bước tiếp. Không dùng ngoại lệ “đủ quyền quản trị” để bỏ qua mọi cổng còn lại.

## 7. Ai giữ việc trong lúc chờ?

Một hàng đợi WAITING_EVENT cần trách nhiệm giống một công việc thật. Nếu chỉ có bộ đếm thông điệp chờ, không ai biết phải xác minh ở nguồn nào hoặc khi nào cần báo điều phối.

| Vai trò giả lập | Được làm | Không được làm |
|---|---|---|
| Cổng tích hợp | Lưu bản tin, nhận diện khóa lặp, trả phản hồi kỹ thuật | Tự xác nhận sự kiện chuyên môn |
| Nhóm đối soát dữ liệu | Mở vụ việc, đối chiếu tham chiếu, yêu cầu bổ sung trong kịch bản | Tự đổi hồ sơ người bệnh cho khớp |
| Đầu mối nguồn | Xác minh nguồn đã có bản ghi nào, cung cấp phiên bản/bằng chứng | Sửa dữ liệu thuộc hệ thống khác không có quyền |
| Quản trị định danh | Quyết định ánh xạ theo quy trình được duyệt | Suy ra hai người là một chỉ từ tên giống nhau |
| Người có quyền chấp nhận liên kết | Chấp nhận đúng phạm vi khi đủ căn cứ, lưu lý do | Sửa nội dung kết quả chuyên môn |
| Quản trị truy cập | Xác định phạm vi xem/truy cập và lưu dấu vết | Cấp quyền rộng chỉ vì có ngoại lệ gấp về hành chính |
| Viện phí | Đối chiếu nghĩa vụ, khoản thu/hoàn theo chứng từ riêng | Tạo hoặc đảo phí chỉ từ trạng thái hàng đợi |

Trong bài tập, “yêu cầu bổ sung” chỉ là đầu ra đặc tả giả lập, không liên hệ một người hay hệ thống thật.

### 7.1. Điều kiện bàn giao chủ việc

Việc EX-A đang thuộc nhóm đối soát. Khi chuyển sang đầu mối nguồn, cần phân biệt:

- Đề nghị đầu mối nguồn xác minh một mục.
- Đầu mối nguồn đã xác nhận nhận phạm vi xác minh.
- Trách nhiệm theo dõi chung của EX-A có được chuyển hay vẫn ở nhóm đối soát.

Có thể giao một tác vụ con cho nguồn trong khi chủ ngoại lệ vẫn ở nhóm đối soát. Đây không phải hai chủ độc quyền của cùng một việc; phạm vi mỗi việc phải được đặt tên rõ.

### 7.2. Hạn rà soát không phải thời hạn chuyên môn

Ca quy ước rà soát EX-A lúc 09:15 để kiểm tra trạng thái dữ liệu. Hết 09:15 mà chưa đủ bằng chứng thì cảnh báo người phụ trách và ghi việc còn mở; không tự chấp nhận kết quả hoặc khẳng định hoạt động chưa xảy ra. Bài không đặt ngưỡng khẩn cấp lâm sàng.

## 8. Idempotency: nhận lại mà không tác động lần hai

**Idempotency** trong bài là yêu cầu một sự kiện được nhận lại không làm phát sinh thêm cùng tác động nghiệp vụ. Không đồng nghĩa “bỏ mọi thông điệp có cùng mã chỉ định”.

### 8.1. Bảng quyết định nhận lại

| Tình huống | Xử lý hành chính | Bằng chứng cần giữ |
|---|---|---|
| Cùng nguồn, cùng messageId, cùng nội dung hợp lệ | Trả kết quả xử lý cũ hoặc trạng thái hiện tại theo hợp đồng; không tạo đối tượng thứ hai | Lần nhận lại và liên kết tới lần đầu |
| Cùng nguồn, cùng messageId nhưng nội dung khác | Ghi xung đột; không ghi đè bản đầu | Hai dấu vết nội dung, chủ xác minh và quyết định |
| Khác messageId nhưng cùng sự kiện nguồn và phiên bản | Đối chiếu khóa nghiệp vụ; có thể là lần truyền mới của cùng sự kiện | Quan hệ các lần truyền tới một sự kiện |
| Cùng reportId nhưng phiên bản mới hợp lệ | Xử lý như phiên bản mới, không coi mặc định là bản trùng | Quan hệ thay thế và căn cứ nguồn |
| Khác nguồn, cùng chuỗi ký tự ID | Không coi là trùng chỉ dựa vào chuỗi | Không gian cấp mã, ánh xạ được phê duyệt |
| Cùng mã dịch vụ nhưng khác yêu cầu đã được xác nhận | Không gộp chỉ vì dịch vụ giống | Mã yêu cầu, phạm vi và căn cứ riêng |

Nếu lần đầu chưa hoàn thành xử lý, lần nhận lại cần tìm về cùng hồ sơ chờ. Không mở thêm EX-A-2 chỉ vì nguồn gửi lại MSG-R-A. Nếu một xung đột mới thực sự khác bản chất, có thể có tác vụ con, nhưng phải liên kết và không nhân số kết quả được chấp nhận.

### 8.2. Chấp nhận lại không có nghĩa làm lại

HIS có thể chạy lại kiểm tra trên dữ liệu đã bổ sung. Chạy lại kiểm tra là một hoạt động đối soát; không phải lần thực hiện mới, không phát hành một bản kết quả giả mới và không sinh phí lần hai. Chỉ cập nhật kết luận theo đúng phiên bản đang có hiệu lực và lưu lần chạy đã dùng những nguồn nào.

## 9. Phiên bản, sửa sai và bản tin đến không đúng thứ tự

“Bản đến sau” không đồng nghĩa “bản hiện hành”. Nguồn có thể gửi lại v1 sau khi HIS đã nhận v2. Một số bản sửa chỉ thay tham chiếu hành chính; số khác cần một quyết định liên quan ở nguồn. Hệ thống nhận không tự quyết định bản nào hợp lệ dựa trên nội dung chuyên môn.

### 9.1. Các lớp phiên bản cần phân biệt

- Phiên bản hợp đồng bản tin.
- Phiên bản của bản kết quả tại nguồn.
- Phiên bản của sự kiện xác nhận nguồn.
- Phiên bản quan hệ hồ sơ–lượt–chỉ định–thẻ.
- Phiên bản hồ sơ ngoại lệ và quyết định xử lý.
- Phiên bản báo cáo đối soát tại một mốc trích xuất.

KQ-A/v2 và EV-A/v1 có thể hợp lệ cùng nhau nếu hợp đồng và quyết định nguồn cho phép, nhưng không được giả định số phiên bản phải bằng nhau. Mỗi số phiên bản thuộc đối tượng riêng.

### 9.2. Bảng xử lý phiên bản

| Dữ kiện nhận | Không được làm | Hướng đặc tả |
|---|---|---|
| KQ-A/v2 đến khi v1 vẫn chờ EV-A | Xóa v1 để hết ngoại lệ | Lưu v2, quan hệ thay thế, kiểm lại bộ tham chiếu và phạm vi của cả hai |
| EV-A/v1 tới sau KQ-A/v2 | Tự chấp nhận vì mọi ID nhìn giống | Kiểm EV-A đang xác nhận quan hệ và phạm vi nào, đúng phiên bản nào |
| v1 tới lại sau khi v2 được chấp nhận | Đưa v1 thành hiện hành do giờ nhận mới | Nhận diện bản cũ, giữ lịch sử; trả phản hồi đúng hợp đồng |
| Bản sửa tham chiếu từ LK-X sang LK-11 | Đổi mã lượt trong bản gốc không dấu vết | Cần nguồn có quyền, quyết định đính chính và bản mới liên kết bản cũ |
| Bằng chứng từng dùng bị nguồn thu hồi | Giữ nhãn “đã khớp” mãi mãi | Mở lại phạm vi bị ảnh hưởng, giao chủ, giữ quyết định cũ như lịch sử |
| Nguồn báo cùng phiên bản nhưng hai nội dung | Chọn nội dung đến cuối | Mở xung đột toàn vẹn, chặn tự động thay hiện hành và yêu cầu xác minh |

### 9.3. Sửa liên kết khác sửa nguồn

Nếu HIS nhận sai tham chiếu do một quy tắc ánh xạ nội bộ, người có quyền sửa quan hệ của HIS phải giữ quy tắc cũ, quy tắc mới và bằng chứng. Nếu bản tin nguồn khai sai, cần bản đính chính hoặc quyết định hợp lệ của nguồn, không sửa thầm payload rồi gọi là bản nguồn.

Không tự gộp hai hồ sơ trong quá trình này. Quyết định ánh xạ định danh, nếu thực sự cần, thuộc quy trình và người có thẩm quyền riêng. Quyền sửa một quan hệ không tự cấp quyền chuyển tiền giữa tài khoản.

## 10. Sản phẩm mẫu: hai yêu cầu, một kết quả đến sớm và một tham chiếu sai

### 10.1. Dữ kiện đóng của ca

Cơ sở giả lập CS-11 có hồ sơ HS-11, lịch LH-11, lượt LK-11, phiếu PD-11 và hai chỉ định CD-A/CD-B. Hai bản ghi thẻ phi sinh học THE-A/THE-B đã có trong bộ dữ kiện học tập. Người học không tạo hay xử lý vật phẩm thật.

- CD-A tham chiếu HS-11, LK-11 và THE-A theo quan hệ REL-A/v1 đã được xác nhận.
- CD-B tham chiếu HS-11, LK-11 và THE-B theo REL-B/v1.
- Hợp đồng HC-ADMIN-11/v1 yêu cầu đủ bộ tham chiếu, nguồn hợp lệ và xác nhận sự kiện tương ứng trước khi chấp nhận liên kết đầu ra vào góc nhìn HIS của ca.
- Nhóm DSO-11 giữ trách nhiệm chung về ngoại lệ dữ liệu. Người DUYET-11 được chấp nhận liên kết hành chính trong đúng cơ sở.
- Mọi thời điểm cùng ngày giả lập 22/06/2030, UTC+07:00.
- Payload kết quả chỉ là ký hiệu trừu tượng, không có giá trị hay diễn giải chuyên môn.
- Các điều kiện trên là quy tắc học tập, không áp dụng thay quy trình cơ sở thực tế.

### 10.2. Sổ bản tin nhận tại HIS

| Mốc HIS nhận | Bản tin/dữ kiện | Thời điểm nguồn khai báo | Dữ kiện quan trọng | Kết luận ngay tại mốc nhận |
|---|---|---|---|---|
| 09:01 | MSG-R-A: KQ-A/v1 | 08:57 | Đúng HS-11/LK-11/CD-A/THE-A; HIS chưa nhận EV-A | Lưu bản nguồn; WAITING_EVENT; mở EX-A |
| 09:02 | MSG-R-A nhận lại | 08:57 | Cùng mã, nguồn và nội dung | Gắn lần nhận lại vào bản cũ; EX-A vẫn một hồ sơ |
| 09:03 | MSG-R-B: KQ-B/v1 | 08:59 | Tham chiếu LK-X thay vì LK-11 | Mở EX-B vì xung đột tham chiếu; chưa chấp nhận liên kết |
| 09:05 | Đợt đối soát DS-11/v1 | Mốc quan sát 09:05 | Có hai kết quả nguồn, chưa có EV-A | A chờ xác nhận; B xung đột; không tự tạo sự kiện |
| 09:07 | MSG-E-A: EV-A/v1 | 08:50 | Nguồn có quyền, đúng bộ tham chiếu REL-A/v1 | Có căn cứ để kiểm lại A, chưa coi biên nhận là quyết định tự động |
| 09:09 | DUYET-11 chấp nhận quan hệ A | 09:09 | Kiểm lại quyền, phiên bản, nguồn; đủ căn cứ theo ca | LINK_ACCEPTED cho KQ-A/v1; lưu quyết định QD-A/v1 |
| 09:10 | Đợt DS-11/v2 | Mốc quan sát 09:10 | A đã được chấp nhận, B vẫn chờ nguồn | Đóng ngoại lệ thiếu EV-A sau readback; B còn chủ |
| 09:12 | Nguồn đính chính KQ-A/v2 | 09:11 | Chỉ sửa tham chiếu hành chính của bản phát hành, không có hoạt động mới | Lưu chuỗi v1→v2; rà lại liên kết và việc thông báo bản hiện hành |
| 09:14 | Nguồn phản hồi về KQ-B/v1 | 09:13 | Quyết định nguồn xác nhận bản tin B đã ghi nhầm trong kịch bản | Giữ bản B như lịch sử bị đính chính; không ghép sang lượt bất kỳ |
| 09:16 | Đọc lại trạng thái HIS | 09:16 | KQ-A/v2 đủ căn cứ; EX-B có kết luận nguồn | A hiện hành v2; bản B không được dùng làm kết quả của CD-B |
| 09:20 | Quyết định hủy CD-B riêng | 09:20 | Người có quyền xác nhận phạm vi chưa có hoạt động thực hiện; ca không có phí hủy | Bàn giao viện phí theo quyết định riêng, không suy từ bản tin sai |
| 09:25 | Duyệt phương án hoàn | 09:25 | Đủ căn cứ tiền và người có quyền nhận | Ghi phải hoàn, chưa ghi đã chi |
| 09:30 | Nguồn giao dịch xác nhận hoàn thành công | 09:30 | Đúng giao dịch, khoản thu gốc và số tiền | Cập nhật sổ tiền một lần; kết luận tài chính riêng |

Nguồn KQ-A/v2 là đầu vào có thẩm quyền của ca. HIS không suy từ nội dung v1 hay v2 để tự kết luận hoạt động chuyên môn. Quan hệ cần thông báo bản hiện hành được theo dõi riêng; không gọi người dùng “đã đọc v2” nếu chỉ có bằng chứng HIS đã lưu v2.

### 10.3. Vì sao chọn bốn điểm kiểm soát này?

**Điểm thứ nhất: tại 09:01 không có lý do tạo chỉ định A mới.** Bộ tham chiếu đã chỉ tới CD-A. Cái thiếu là bản tin xác nhận tại HIS, không phải sự tồn tại của yêu cầu. Tạo CD-A-2 sẽ tạo thêm đường dữ liệu và nguy cơ tính phí mới.

**Điểm thứ hai: 09:07 không viết lại giờ nhận của EV-A thành 08:50.** 08:50 là giờ nguồn khai báo sự kiện; 09:07 là giờ HIS biết tới bản tin. Hai mốc cần cùng tồn tại để giải thích vì sao DS-11/v1 từng chờ.

**Điểm thứ ba: sai tham chiếu B không giải quyết bằng cách đổi LK-X thành LK-11.** Đó chỉ là cách ép cho khớp màn hình mà chưa có căn cứ nguồn. Quyết định 09:14 nói bản tin B bị ghi nhầm; không cho phép tạo một kết quả đúng tưởng tượng cho CD-B.

**Điểm thứ tư: hủy CD-B và hoàn tiền có hai luồng riêng.** Quyết định hủy 09:20 dựa trên đầu vào có thẩm quyền của ca, không dựa vào việc EX-B có cảnh báo. Duyệt hoàn 09:25 chưa phải giao dịch thành công 09:30.

### 10.4. Bộ đầu ra đối soát tại 09:16

| Phạm vi | Điều có thể kết luận | Bằng chứng giữ lại | Điều chưa được nói |
|---|---|---|---|
| A | Liên kết KQ-A/v2 là hiện hành theo ca | MSG-R-A, MSG-E-A, QD-A/v1, bản v2 và xác nhận kiểm lại | Không khẳng định mọi người dùng đã đọc |
| B | KQ-B/v1 không dùng để đáp ứng CD-B | Bản tin gốc, EX-B, quyết định đính chính nguồn | Không tự phát hành kết quả khác |
| Số lượng | Hai chỉ định lịch sử; một chuỗi kết quả A được chấp nhận; B là bản nguồn không được áp dụng | Khóa theo đối tượng và quan hệ nguồn | Không đếm lần nhận lặp thành dịch vụ |
| Hàng đợi | EX-A đã đóng phần thiếu bằng chứng; EX-B đã có kết luận dữ liệu | Chủ việc, thời điểm, kết quả readback | Không suy ra toàn bộ tài chính đã hoàn tất |
| Quyền | Điều phối xem trạng thái/tham chiếu cần thiết | Chính sách quyền, nhật ký truy cập | Không mở nội dung chuyên môn cho mọi vai trò |

Ở 09:16 chưa có quyết định hủy 09:20, duyệt hoàn 09:25 hoặc giao dịch hoàn 09:30. Bộ đầu ra này không được sử dụng các bằng chứng chưa xảy ra.

### 10.5. Biên bản nghiệm thu có thể bàn giao

**Biên bản `BB-CS11/v1`, chốt dữ liệu lúc 09:16 UTC+07:00:** DSO-11 lập, DUYET-11 xác nhận trong phạm vi liên kết hành chính; nguồn được dùng là HC-ADMIN-11/v1, REL-A/v1, REL-B/v1, sổ nhận tới 09:16 và các quyết định đã có tới mốc này. Bộ biên bản gồm bảng ở mục 10.4, sổ nguồn trước/sau, quyết định có quyền và danh sách việc còn mở dưới đây. Đây là đầu ra mô phỏng, không gửi tới cơ sở thật.

| Phạm vi theo dõi tại 09:16 | Chủ việc và phạm vi | Bằng chứng đóng đúng phần việc |
|---|---|---|
| Thông báo bản A hiện hành v2 tới vai trò được phép | Đầu mối thông báo do DSO-11 theo dõi; chỉ phạm vi quyền hiện hành | Biên nhận đúng người nhận, bản và mục đích theo hợp đồng; không thay bằng biên nhận HIS đã lưu |
| Đính chính B đã có kết luận dữ liệu theo ca | DSO-11 và đầu mối nguồn; không tự phát hành kết quả cho CD-B | Quyết định 09:14 cùng bản gốc, kết luận không áp dụng và readback đã lưu; đóng phần dữ liệu, không coi là hủy CD-B |
| Viện phí của A/B trước mọi quyết định riêng về CD-B | Viện phí; chỉ kiểm tra sổ nguồn hiện có, không giả định đã hủy | Chứng từ/quyết định tài chính của mốc tương ứng; không đưa quyết định 09:20 hoặc giao dịch 09:30 vào ảnh chụp 09:16 |

Ở ca thành công, EX-B đã đủ kết luận và readback để đóng phần dữ liệu tại 09:16. Nếu một nhánh kiểm thử khác mới có lời báo kết luận nhưng chưa lưu được quyết định hoặc readback thì tác vụ hoàn thiện phải còn mở; không dùng nhãn “đã rõ” thay cho bằng chứng. Nhánh thiếu bằng chứng này không thay đổi dữ kiện thành công của ca CS-11.

Biên bản tài chính kế tiếp tham chiếu `BB-CS11/v1`, không ghi đè nó: tại 09:25 ghi phí ròng 500.000, tiền ghi sổ 420.000, phải thu BH 200.000, phải hoàn NB 120.000. Sau xác nhận thành công 09:30, dùng ảnh chụp mới ghi tiền thuần 300.000 và phải thu BH 200.000; không nói đã tất toán. Hồ sơ hoàn có một chủ viện phí và một mã giao dịch gốc; nhận lại thông báo chỉ bổ sung dấu vết.

| Mã | Given — dữ kiện | When — hành động mô phỏng | Then — kết quả nghiệm thu |
|---|---|---|---|
| SP-01 | 09:01 đã lưu MSG-R-A, chưa có EV-A | Nhận lại đúng nội dung lúc 09:02 | Một KQ-A/v1, một EX-A có DSO-11 theo dõi, hai lần nhận; không thêm CD-A hoặc EV-A |
| SP-02 | DS-11/v1 chốt 09:05; EV-A đến 09:07, giờ nguồn 08:50 | DUYET-11 kiểm lại và chấp nhận lúc 09:09 | Giữ cả 08:50/09:07/09:09 đúng nghĩa; DS-11/v1 vẫn ghi thiếu EV-A tại 09:05; v2 liên kết kết luận mới sau readback |
| SP-03 | Bản B tham chiếu LK-X; nguồn kết luận ghi nhầm lúc 09:14 | Lập BB-CS11/v1 lúc 09:16 | Giữ KQ-B/v1 và kết luận không áp dụng; không sửa thầm LK-X, không tạo đầu ra khác hoặc dùng quyết định hủy chưa xảy ra |
| SP-04 | Viện phí đã ghi điều chỉnh, mới duyệt hoàn 120.000 tại 09:25 | Xuất bảng tiền trước xác nhận chi | 500.000 = 420.000 + 200.000 − 120.000; khoản hoàn còn chủ việc, tiền đã chi chưa tăng |
| SP-05 | Hoàn đúng nguồn thành công 09:30; nhận lại cùng phản hồi | Đối soát và đọc lại | Chỉ một lần chi 120.000; tiền thuần 300.000, phải thu BH 200.000; kết luận dữ liệu và tài chính tách phạm vi |

**Nhánh biên độc lập:** Nếu ở 09:09 DUYET-11 đã hết quyền hoặc REL-A có phiên bản mới xung đột, SP-02 không đạt chỉ vì EV-A đã tới. Giữ EX-A có DSO-11 theo dõi, lưu căn cứ thay đổi, chuyển đúng người còn quyền để kiểm lại; chưa ghi LINK_ACCEPTED hoặc đóng ngoại lệ. Không lấy mốc rà soát 09:15 làm lý do tự chấp nhận. Nhánh này không được cộng vào các số của ca thành công.

## 11. Tài chính: số bản tin không phải số dịch vụ

Số liệu sau là ca giả lập để kiểm tra các sổ độc lập. Không mô tả giá thật, quyền lợi bảo hiểm thực tế hoặc chính sách hoàn tiền chung.

### 11.1. Dữ kiện trước điều chỉnh

| Dòng | Phí gốc | NB chịu | BH giả lập chịu | NB đã nộp | BH đã nộp |
|---|---:|---:|---:|---:|---:|
| CD-A | 500.000 | 200.000 | 300.000 | 200.000 | 100.000 |
| CD-B | 300.000 | 120.000 | 180.000 | 120.000 | 0 |
| **Tổng** | **800.000** | **320.000** | **480.000** | **320.000** | **100.000** |

Các khoản thu đã xác nhận và đã phân bổ đúng như bảng. Trách nhiệm BH là dữ kiện đã được nguồn có quyền chấp thuận cho ca; không dùng trạng thái bản tin kết quả để suy ra quyền lợi.

- MSG-R-A đến hai lần vẫn chỉ tham chiếu một CD-A.
- KQ-A/v1 rồi v2 vẫn không tạo thêm hoạt động hay phí.
- KQ-B/v1 bị đính chính không tự xóa dòng phí CD-B.
- Quyết định hủy CD-B tại 09:20 là căn cứ riêng để viện phí xử lý.

### 11.2. Sau quyết định hủy B và ghi điều chỉnh

Ca giả định không có phí hủy. Viện phí đã ghi DC-B = -300.000, tham chiếu dòng phí gốc; giảm nghĩa vụ NB 120.000 và BH 180.000. Giữ nguyên chứng từ thu ban đầu.

Nghĩa vụ hiện hành còn 500.000, gồm NB 200.000 và BH 300.000. BH mới trả 100.000 nên còn phải thu 200.000. NB đã trả 320.000 nên phần được duyệt hoàn là 120.000 cho đúng người có quyền nhận theo chứng từ của ca.

| Mốc tài chính | Phí ròng | Tiền thuần ghi nhận | Phải thu BH | Phải hoàn NB | Đối chiếu |
|---|---:|---:|---:|---:|---|
| Sau điều chỉnh, trước xác nhận hoàn | 500.000 | 420.000 | 200.000 | 120.000 | 500.000 = 420.000 + 200.000 − 120.000 |
| Sau hoàn thành công 120.000 | 500.000 | 300.000 | 200.000 | 0 | 500.000 = 300.000 + 200.000 |

Tiền thuần sau hoàn gồm 200.000 NB và 100.000 BH. Không gọi tổng 300.000 là “tiền NB còn giữ”. Không hoàn 180.000 cho BH vì khoản đó chưa từng được BH nộp; đó là phần giảm nghĩa vụ/chưa thu theo giả định.

Nếu giao dịch hoàn chưa rõ kết quả, dùng số **đang ghi sổ chờ đối soát**: chưa ghi thêm dòng chi, giữ nghĩa vụ hoàn 120.000 và giao người tra giao dịch gốc. Không khẳng định nguồn chi chắc chắn chưa trả tiền; cũng không phát lệnh mới để bỏ qua trạng thái chưa rõ.

### 11.3. Các kiểm soát nghiệm thu tiền

- Nghiệp vụ kết quả không trực tiếp tạo chứng từ thu hoặc hoàn.
- Điều chỉnh phải truy được về dòng gốc và quyết định hợp lệ.
- Một thông báo giao dịch thành công nhận lại chỉ cập nhật một lần tác động tiền.
- Báo cáo đối soát dữ liệu có thể đóng trong khi BH còn nợ 200.000.
- Không dùng phần NB phải hoàn để bù phần BH còn nợ nếu không có căn cứ và thẩm quyền riêng.
- Không cộng ca trước hoàn và sau hoàn như hai khoản hoàn khác nhau.
- Không đưa chi phí tích hợp hoặc số lần truyền vào giá dịch vụ khi ca không có quy tắc đó.

## 12. Những ngoại lệ cần đặc tả trước

| Ngoại lệ | Hành vi nghiệp vụ mong đợi | Chủ việc/bằng chứng |
|---|---|---|
| Nguồn xác nhận chưa phản hồi | Giữ chờ, phân biệt thiếu dữ liệu với kết luận không có sự kiện | Nhóm đối soát, mã yêu cầu xác minh và mốc rà soát |
| Kết quả và sự kiện tham chiếu hai lượt khác nhau | Không tự ghép; mở xung đột liên kết | Đầu mối nguồn và người có quyền quản trị quan hệ |
| Mã hồ sơ chỉ khớp tên nhưng khác định danh | Không tự gộp hồ sơ | Quy trình xác minh định danh riêng |
| Bản kết quả đến từ nguồn không được phép | Từ chối xử lý nghiệp vụ theo chính sách, giữ dấu vết phù hợp | Quản trị tích hợp/truy cập, không phát tán payload |
| EV-A tới nhưng quan hệ REL-A đã đổi | Kiểm lại bản hiện hành trước chấp nhận | Người duyệt liên kết, phiên bản trước/sau và căn cứ |
| Nhận lại cùng messageId nhưng khác payload | Giữ xung đột, không dùng bản sau ghi đè | Hồ sơ toàn vẹn có người xử lý |
| Nhận v1 sau khi v2 đã có hiệu lực | Giữ v1 như lịch sử, không lùi bản hiện hành | Khóa đối tượng/phiên bản và sổ nhận lại |
| Sự kiện nguồn bị đính chính sau khi EX-A đã đóng | Mở lại đúng phạm vi, đánh dấu kết luận bị ảnh hưởng | Quyết định cũ vẫn giữ, vụ việc mới liên kết |
| Người duyệt mất quyền trong lúc chờ | Không chấp nhận theo quyền cũ; giao vai trò còn hiệu lực | Bằng chứng kiểm quyền tại thời điểm quyết định |
| Hai người cùng chấp nhận ngoại lệ | Một kết luận hợp lệ, người còn lại đọc trạng thái mới; không tạo hai quan hệ | Kiểm phiên bản nghiệp vụ và nhật ký quyết định |
| Bản tin bị từ chối định dạng rồi gửi bản sửa | Phân biệt sửa phong bì truyền với sửa bản nghiệp vụ | Mã tương quan và nguyên nhân, không tạo dữ kiện chuyên môn |
| Hoàn tiền thất bại hoặc chưa rõ | Không đóng tài chính theo trạng thái dữ liệu | Viện phí giữ một hồ sơ giao dịch có chủ |

Một hồ sơ ngoại lệ có thể chứa nhiều tác vụ con. Nếu ngoại lệ định danh chưa xong, không tự cho qua vì đã xử lý xong tác vụ truyền lại. Báo cáo phải nêu từng phần còn mở.

## 13. Lưu vết, quyền truy cập và bằng chứng đóng việc

### 13.1. Ba lớp dấu vết

**Sổ tiếp nhận** trả lời bản tin nào đến khi nào, từ đâu, nhận mới hay nhận lại, kết quả tiếp nhận ra sao.

**Lịch sử nghiệp vụ và nguồn gốc** trả lời bản kết quả hoặc liên kết phiên bản nào được tạo/sửa dựa trên nguồn, quyết định và người chịu trách nhiệm nào.

**Nhật ký truy cập** trả lời ai xem hoặc thay đổi phạm vi dữ liệu nào, khi nào, được phép hay bị từ chối. Không dùng sổ “ai đăng nhập” thay cho lịch sử quyết định liên kết.

FHIR R4 Provenance hỗ trợ mô tả nguồn gốc và hoạt động liên quan tới phiên bản tài nguyên. Trong bài, đó là cơ sở tham khảo để gắn kết luận vào đúng nguồn/phiên bản, không phải bằng chứng rằng nội dung nguồn tự động đúng. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html).

FHIR R4 AuditEvent phục vụ ghi nhận các sự kiện kiểm toán liên quan tới hệ thống và truy cập. Bài chỉ dùng để phân biệt dấu vết sử dụng dữ liệu với nguồn gốc tạo/sửa; không mặc định một bản AuditEvent thay được mọi chứng từ nghiệp vụ. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

### 13.2. Dữ liệu tối thiểu trên một quyết định

- Mã ngoại lệ và phiên bản quyết định.
- Đối tượng, quan hệ, phiên bản nguồn và phạm vi tổ chức.
- Mã bản tin đầu tiên cùng các lần nhận lại liên quan.
- Điều đã thiếu hoặc mâu thuẫn, bằng chứng bổ sung và kết luận.
- Người đề nghị, người duyệt, người thực hiện và phạm vi quyền tại thời điểm đó.
- Mốc sự kiện, mốc nhận, mốc chấp nhận và mốc đọc lại.
- Tham chiếu tới quyết định cũ nếu sửa hoặc mở lại.
- Kết quả kiểm tra sau áp dụng và phần việc còn theo dõi.
- Tài chính liên quan chỉ bằng tham chiếu phù hợp quyền, không sao chép toàn bộ chứng từ vào mọi màn hình.

### 13.3. Khi nào đóng ngoại lệ thiếu xác nhận?

Theo ca, EX-A chỉ đóng phần thiếu xác nhận khi:

1. Có EV-A từ nguồn có quyền và đủ bộ tham chiếu.
2. Phiên bản hiện hành của kết quả/quan hệ không còn xung đột chưa xử lý.
3. Quyết định chấp nhận đúng quyền đã được lưu.
4. Đọc lại chứng minh góc nhìn HIS phản ánh đúng bản và quan hệ.
5. Lịch sử trước/sau cùng lần nhận lại còn truy được.
6. Các việc thông báo bản hiện hành hoặc viện phí còn mở được chỉ tên và có chủ, không bị xóa khi đóng EX-A.

Đóng EX-A không khẳng định người dùng đã đọc kết quả, công nợ đã thu đủ hoặc mọi ngoại lệ của lượt đều kết thúc.

## 14. Chuyển thành yêu cầu sản phẩm và tiêu chí kiểm chứng

| Mã | Dữ kiện kiểm thử giả lập | Kết quả quan sát được |
|---|---|---|
| AC-01 | MSG-R-A tới trước MSG-E-A, tham chiếu đúng | Lưu một bản kết quả nguồn, WAITING_EVENT, EX-A có chủ; không tự tạo EV-A |
| AC-02 | Cùng MSG-R-A nhận lại nguyên nội dung | Một kết quả nguồn, một EX-A; có hai lần nhận được liên kết |
| AC-03 | Cùng messageId nhưng đổi encounterId | Mở xung đột nội dung, không ghi đè bản đầu hoặc đổi quan hệ hiện hành |
| AC-04 | EV-A/v1 đến hợp lệ, REL-A/v1 còn hiệu lực | Có thể trình chấp nhận; chỉ áp dụng sau kiểm quyền/phiên bản và readback |
| AC-05 | EV-A đúng mã nhưng sai lượt | EX-A còn mở hoặc chuyển loại xung đột; không ghép dựa trên mã thẻ |
| AC-06 | KQ-A/v2 được nhận rồi v1 tới lại | V2 không bị lùi do thứ tự nhận; v1 và lần nhận lại còn truy được |
| AC-07 | Nguồn đính chính B là ghi nhầm | Bản gốc và quyết định còn lưu; không phát hành một kết quả tưởng tượng cho CD-B |
| AC-08 | DS-11/v1 chốt 09:05, EV-A đến 09:07 | V1 phản ánh điều đã biết ở 09:05; v2 có mốc mới, không viết lại v1 |
| AC-09 | Nhân viên điều phối chỉ có quyền xem trạng thái | Chỉ thấy tham chiếu/tình trạng/chủ việc cần thiết; không mở nội dung ngoài quyền |
| AC-10 | Đóng ngoại lệ A nhưng BH còn nợ | Báo khớp dữ liệu theo phạm vi, viện phí còn phải thu 200.000; không báo tất toán |
| AC-11 | Hoàn 120.000 mới được duyệt | Phí ròng 500.000, tiền ghi sổ 420.000, phải thu 200.000, phải hoàn 120.000 |
| AC-12 | Xác nhận giao dịch hoàn thành công nhận hai lần | Chỉ một dòng chi 120.000; tiền thuần 300.000; lưu lần phản hồi lặp |

Yêu cầu phi chức năng cần được thống nhất với chủ hệ thống: khả năng tra cứu theo mã tương quan, lưu lịch sử đủ thời gian được duyệt, theo dõi hàng đợi có chủ, kiểm soát quyền và hạn chế dữ liệu trên thông báo. Không tự đặt thời hạn lưu trữ pháp lý hoặc thời hạn phục vụ chuyên môn trong tài liệu học tập.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa trong đặc tả |
|---|---|---|
| Có kết quả thì tự điền xác nhận còn thiếu | Tạo bằng chứng không có nguồn | Giữ chờ và giao xác minh nguồn |
| Dùng giờ HIS nhận làm giờ sự kiện | Không dựng lại được trình tự thực tế | Giữ hai mốc và múi giờ riêng |
| Chọn bản hiện hành theo giờ đến cuối | Bản cũ đến muộn thay bản mới | Dựa vào phiên bản/quan hệ thay thế có căn cứ |
| Cứ thử lại là mở ngoại lệ mới | Hàng đợi và chỉ số phình lên | Khóa theo nguồn/sự kiện/phạm vi, liên kết lần nhận lại |
| Cùng mã chỉ định thì bỏ mọi thông điệp sau | Làm mất bản sửa hoặc xác nhận hợp lệ | Phân biệt sự kiện, phiên bản và lần truyền |
| Sửa LK-X thành LK-11 cho khớp | Xóa dấu vết sai nguồn, có thể gắn nhầm chủ thể | Cần quyết định đính chính đúng quyền |
| Nhận đủ tham chiếu là cho mọi người xem | Lộ dữ liệu ngoài nhu cầu công việc | Kiểm tra quyền độc lập với kiểm tra liên kết |
| Quá hạn chờ thì tự công nhận | Biến mục tiêu vận hành thành căn cứ dữ liệu | Cảnh báo/escalate theo chính sách, vẫn cần bằng chứng |
| Đóng EX-A là đóng toàn lượt | Mất việc thông báo hoặc công nợ chưa xử lý | Đóng theo từng phạm vi, nêu phần còn mở |
| Kết quả sửa là dịch vụ mới | Tính phí hai lần | Đối chiếu sự kiện dịch vụ và căn cứ viện phí riêng |
| Giảm phí là đã hoàn tiền | Báo sai tiền đang giữ và bên nhận | Tách nghĩa vụ, phê duyệt và xác nhận giao dịch |
| Kiểm tra bản ghi rồi áp dụng sau mà không kiểm lại | Dùng phiên bản/quyền đã hết hiệu lực | Kiểm tại điểm quyết định và đọc lại sau áp dụng |

Không sửa sai bằng cách xóa sạch bản tin lỗi hoặc nhật ký. Một báo cáo cần giải thích được tại sao bản tin không được áp dụng cũng có giá trị nghiệp vụ.

## Bài thực hành

Mỗi bài là một nhánh riêng, không cộng số hoặc thời gian vào ca CS-11.

### Bài 1 — Hai thời điểm cho cùng sự kiện

HIS nhận R-X/v1 lúc 10:01, trong đó đúng HS-X/LK-X/CD-X/THE-X. HIS chưa có E-X. Nguồn gửi E-X/v1 tới lúc 10:08, khai báo sự kiện nguồn lúc 09:50. Mọi quyền và tham chiếu đã được kiểm lại hợp lệ lúc 10:10.

Yêu cầu:

1. Lập trạng thái bản tin, liên kết và ngoại lệ ở 10:01, 10:05, 10:08 và 10:10.
2. Phân biệt điều hệ thống biết ở báo cáo chốt 10:05 với báo cáo 10:12.
3. Nêu ít nhất ba dữ kiện không được tự tạo từ R-X/v1.

### Bài 2 — Cùng mã, hai nội dung

Nguồn LIS-Y gửi MSG-Y lúc 11:00 với report R-Y/v1, tham chiếu LK-Y1. Lúc 11:02, cùng nguồn và cùng MSG-Y tới với encounterId đổi thành LK-Y2, vẫn nói report R-Y/v1. Chưa có quyết định đính chính hoặc quy tắc ánh xạ được phê duyệt. Nhân viên chỉ có quyền đối soát yêu cầu “lấy bản mới nhất”.

Yêu cầu:

1. Phân loại nhận lại và xung đột.
2. Nêu bản nào cần giữ, bản nào được phép thành hiện hành.
3. Lập tác vụ xác minh có chủ, phạm vi và bằng chứng cần thu thập.
4. Viết một tiêu chí kiểm thử bảo đảm người đối soát không sửa nguồn vượt quyền.

### Bài 3 — Bản cũ đến muộn và nguồn bị đính chính

HIS đã chấp nhận R-Z/v2 theo quyết định QD-Z/v1. Sau đó R-Z/v1 tới lại do hàng đợi truyền lại. Tiếp theo, nguồn cung cấp quyết định mới nói quan hệ với THE-Z cần được xác minh lại; chưa kết luận quan hệ đúng phải là gì. Không có hoạt động hay chứng từ tài chính mới.

Yêu cầu:

1. Xác định bản hiện hành sau lần nhận lại v1.
2. Thiết kế cách mở lại đúng phạm vi khi có quyết định mới từ nguồn.
3. Nêu điều gì vẫn giữ như lịch sử và điều gì cần cảnh báo trên góc nhìn được phép.
4. Giải thích vì sao không tạo thêm chỉ định hoặc phí.

### Bài 4 — Đối soát tiền khi bản tin đã khớp

Một ca khác có hai dòng phí A 600.000 và B 400.000. NB chịu A 240.000/B 160.000; BH giả lập chịu A 360.000/B 240.000. NB đã nộp đủ 400.000; BH đã trả 60.000 cho A, chưa trả cho B. Các khoản đã được phân bổ. Sau đối soát, có quyết định hủy B riêng, giảm toàn bộ 400.000, không phí hủy. Hoàn NB 160.000 đã được duyệt nhưng giao dịch chưa rõ kết quả; dữ liệu A đã khớp và ngoại lệ A đã đóng.

Yêu cầu:

1. Tính phí ròng, tiền thuần đang ghi sổ, phải thu BH và phải hoàn NB trước xác nhận giao dịch.
2. Tính lại sau khi nguồn xác nhận hoàn NB thành công đủ 160.000.
3. Chỉ ra số tiền không được hoàn cho BH và vì sao.
4. Nêu một câu kết luận đúng phạm vi cho tình trạng dữ liệu và tài chính.
5. Nêu xử lý nếu cùng thông báo hoàn thành công tới hai lần.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1 — Mốc nhận khác mốc chấp nhận.**

| Mốc HIS biết | Bản tin và liên kết | Ngoại lệ/chủ việc |
|---|---|---|
| 10:01 | R-X/v1 được lưu, tham chiếu khớp nhưng còn WAITING_EVENT | Mở EX-X do nhóm đối soát dữ liệu theo dõi; chưa có E-X |
| 10:05 | Vẫn chưa nhận E-X; không tự đổi trạng thái | EX-X còn mở, chủ giữ nguyên; ảnh chụp chỉ phản ánh điều đã biết |
| 10:08 | Nhận E-X/v1 với giờ nguồn 09:50; có dữ kiện để kiểm lại | Chuyển kiểm tra đủ bằng chứng, chưa coi phản hồi kỹ thuật là chấp nhận |
| 10:10 | Đủ quyền/tham chiếu theo đề; lưu quyết định chấp nhận đúng phiên bản rồi readback | Chỉ đóng phần thiếu xác nhận khi readback đạt; thông báo bản hiện hành vẫn là việc riêng nếu còn thiếu biên nhận |

Báo cáo chốt 10:05 không thấy E-X; báo cáo 10:12 có thể ghi E-X đã nhận 10:08 và kết luận 10:10, đồng thời giữ báo cáo cũ. Không viết giờ HIS nhận thành 09:50. Không tự tạo mã E-X, người xác nhận hoặc quyết định chuyên môn từ R-X/v1, vì bản kết quả không cung cấp bằng chứng cho các dữ kiện ấy.

**Bài 2 — Khóa trùng nhưng nội dung xung đột.** Cùng nguồn và MSG-Y mà đổi LK-Y1 thành LK-Y2 là xung đột toàn vẹn, không phải lần nhận lại vô hại. Giữ nội dung lần 11:00, dấu vết lần 11:02 và so sánh có quyền; không dùng giờ đến để chọn quan hệ đúng. Đề chưa cho biết R-Y/v1 từng được chấp nhận, nên không được tuyên bố LK-Y1 là liên kết đã có hiệu lực. Cả hai liên kết đang tranh chấp phải chờ xác minh; nếu có quyết định hiện hành trước đó ở dữ liệu bổ sung thì giữ nó như lịch sử được áp dụng, không tự ghi đè.

Tác vụ EX-Y do nhóm đối soát phụ trách, giao đầu mối LIS-Y xác minh đúng MSG-Y/R-Y/v1 và hai tham chiếu trong phạm vi tổ chức. Đầu ra cần nguồn/phạm vi, bản gốc, bản đính chính hoặc quyết định đủ quyền, phiên bản quan hệ đích, người duyệt và readback. Người đối soát chỉ thu thập dữ kiện, không sửa payload nguồn. **AC:** Given nhân viên chỉ có quyền đối soát và EX-Y đang mở, When đề nghị đổi encounterId để lấy “bản mới nhất”, Then không cho thay nguồn hoặc chấp nhận liên kết; giữ hai dấu vết và tác vụ có chủ chờ người có quyền.

**Bài 3 — Giữ phiên bản và mở lại đúng phạm vi.** R-Z/v1 tới lại không lùi R-Z/v2 đã được chấp nhận theo QD-Z/v1. Sau quyết định nguồn mới, mở vụ việc liên kết tới QD-Z/v1 và đúng quan hệ THE-Z cần xác minh; ghi mã/phiên bản quyết định mới, điều chưa rõ, chủ xử lý, phạm vi bị ảnh hưởng và mốc theo dõi theo chính sách. Đánh dấu quan hệ đang cần rà soát, không giả rằng đã biết thẻ đúng là thẻ nào. Giữ v1, v2, QD-Z/v1, lần nhận lại và quyết định mới như lịch sử. Góc nhìn được phép hiển thị v2 kèm cảnh báo tình trạng liên kết phù hợp quyền, không công bố lại nó như đã xác minh không tranh chấp. Nếu chính sách yêu cầu hạn chế dùng góc nhìn liên kết đang tranh chấp, thực thi đúng phạm vi có thẩm quyền; không suy thành quyết định chăm sóc. Không tạo chỉ định hoặc phí vì đề không có hoạt động hay chứng từ mới.

**Bài 4 — Dữ liệu khớp, tài chính còn mở.**

| Mốc | Phí ròng | Tiền đang ghi sổ | Phải thu BH | Phải hoàn NB | Đối chiếu |
|---|---:|---:|---:|---:|---|
| B đã giảm, hoàn chưa rõ kết quả | 600.000 | 460.000 | 300.000 | 160.000 | 600.000 = 460.000 + 300.000 − 160.000 |
| Nguồn xác nhận hoàn thành công | 600.000 | 300.000 | 300.000 | 0 | 600.000 = 300.000 + 300.000 |

Ban đầu đã nhận NB 400.000 + BH 60.000 = 460.000; sau chi hoàn NB 160.000 thì thuần NB 240.000 và BH 60.000. BH còn phải thu A 360.000 − 60.000 = 300.000. Phần BH 240.000 của B chỉ giảm nghĩa vụ chưa thu, không chi hoàn vì BH chưa nộp khoản đó. Với giao dịch chưa rõ, giữ hồ sơ hoàn có chủ, tìm giao dịch gốc; số đang ghi sổ không phải cam kết rằng bên chi chắc chắn chưa trả. Câu kết luận: “Ngoại lệ dữ liệu A đã đóng; viện phí còn phải thu BH 300.000 và khoản hoàn NB đang chờ xác minh” ở mốc trước xác nhận. Sau hoàn, bỏ phần chờ hoàn nhưng vẫn nêu công nợ. Nhận lại cùng thông báo thành công chỉ thêm dấu vết, không tạo dòng chi thứ hai.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một phản hồi “đã nhận” cần nói rõ nó thuộc tầng lưu bản tin hay chấp nhận liên kết?
2. Một phiên bản kết quả v2 có bắt buộc đi cùng phiên bản sự kiện v2 không? Cần căn cứ gì?
3. Hết hạn rà soát hành chính có cho phép tự chấp nhận hoặc tự kết luận sự kiện chưa xảy ra không?
4. Quyền sửa quan hệ HIS có cho phép sửa payload nguồn hoặc chuyển tiền giữa tài khoản không?
5. Tại sao cần cả sổ nhận, nguồn gốc phiên bản và nhật ký truy cập khi đã có mã bản tin?
6. Có thể đóng ngoại lệ thiếu xác nhận trong khi việc thông báo bản hiện hành hoặc công nợ còn mở không? Điều kiện nào phải nêu rõ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lưu chỉ chứng minh HIS đã tiếp nhận dữ liệu, còn chấp nhận liên kết cần đủ căn cứ nguồn, tham chiếu, quyền và phiên bản. Nhãn chung “đã nhận” khiến nơi gửi hiểu nhầm dữ liệu đã có hiệu lực; phản hồi phải nêu trạng thái từng tầng và việc còn mở.
2. Không. Phiên bản thuộc từng đối tượng riêng; cần hợp đồng, phạm vi xác nhận và căn cứ nguồn chứng minh v2 của kết quả được phép dùng với phiên bản sự kiện đang có. Không so các con số như thể chúng cùng một bộ đếm.
3. Không. Hạn chỉ kích hoạt rà soát/cảnh báo cho người phụ trách. Thiếu thông điệp tại HIS không chứng minh nguồn chưa tạo sự kiện, và thời gian chờ không thay thế bằng chứng để chấp nhận.
4. Không. Sửa quan hệ thuộc phạm vi HIS phải giữ trước/sau và căn cứ. Bản nguồn cần đính chính có thẩm quyền từ nguồn; điều chuyển tiền cần quyền và chứng từ tài chính riêng, không được suy từ quyền sửa liên kết.
5. Sổ nhận giải thích từng lần truyền; nguồn gốc phiên bản giải thích ai/căn cứ nào tạo hoặc sửa dữ liệu; nhật ký truy cập giải thích ai sử dụng dữ liệu và có được phép không. Mã bản tin riêng lẻ không tái dựng được cả ba câu hỏi.
6. Có, nếu đúng phạm vi thiếu xác nhận đã đủ nguồn, quyền, phiên bản, quyết định và readback. Phải chỉ tên các việc thông báo/công nợ còn mở, có chủ và bằng chứng đóng riêng; không gọi đóng EX-A là mọi người đã đọc hoặc tài khoản đã tất toán.

</details>

## Checklist trước khi xuất bản

- [ ] Phong bì, mã nguồn, bản nghiệp vụ và các lần nhận được phân biệt, không đếm lần truyền thành dịch vụ.
- [ ] Bốn mốc sự kiện/gửi/nhận/chấp nhận có nguồn và múi giờ; không dùng giờ nhận thay giờ sự kiện.
- [ ] Năm trục trạng thái có đối tượng và nguồn kết luận riêng.
- [ ] Bản đến sớm có vùng lưu đúng quyền và ngoại lệ có chủ; không tự tạo xác nhận còn thiếu.
- [ ] Bộ tham chiếu gồm hồ sơ, lượt, chỉ định, thẻ giả lập và phiên bản quan hệ được kiểm trước chấp nhận.
- [ ] Lần nhận lại đúng nội dung không nhân kết quả/ngoại lệ/tiền; cùng khóa khác nội dung có đường xung đột.
- [ ] Bản cũ đến muộn không làm lùi hiện hành; đính chính không xóa bản nguồn hoặc quyết định cũ.
- [ ] Quyền và phiên bản được kiểm lại tại điểm quyết định; kết luận có readback trước đóng phạm vi.
- [ ] DS-11/v1 tại 09:05 và BB-CS11/v1 tại 09:16 không sử dụng bằng chứng 09:20–09:30.
- [ ] Biên nhận HIS, thông báo bản hiện hành và xác nhận người dùng được theo dõi đúng phạm vi riêng.
- [ ] Tiền trước hoàn khớp 500.000 = 420.000 + 200.000 − 120.000; sau hoàn thành công khớp 500.000 = 300.000 + 200.000.
- [ ] Việc còn mở có chủ, nguồn và bước tiếp; không báo tất toán khi BH còn nợ 200.000 hoặc hoàn chưa rõ kết quả.

## Ghi nhớ

Điểm cần mang sang bài khác là: **một bản tin đến sớm chỉ chứng minh HIS đã biết thêm một bản tin. Muốn thay đổi liên kết, trạng thái hay nghĩa vụ phải có đúng nguồn, phiên bản, quyền và bằng chứng của thay đổi đó.**

## Tài liệu tham khảo

Bốn nguồn chính thức sau được dùng để đối chiếu mô hình dữ liệu và dấu vết. Không nguồn nào được dùng để suy ra quy định viện phí, thời hạn chuyên môn hoặc quy tắc chấp nhận liên kết cụ thể của ca CS-11:

1. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): tham khảo ranh giới của bản báo cáo, các tham chiếu tới yêu cầu và đối tượng liên quan. Không dùng nội dung chuyên môn của tài nguyên trong bài tập.
2. [HL7 FHIR R4 — Messaging](https://hl7.org/fhir/R4/messaging.html): tham khảo hợp đồng trao đổi, định danh bản tin và phân biệt gửi yêu cầu với phản hồi xử lý.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo nguồn gốc hoạt động tạo/sửa và liên kết tới phiên bản dữ liệu.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo dấu vết sự kiện sử dụng, truy cập và kiểm toán hệ thống.

Mỗi nguồn chỉ hỗ trợ phần mô hình tương ứng. Các nhãn WAITING_EVENT, LINK_ACCEPTED, EX-A, các mốc rà soát và công thức tiền của ca là quy ước giả lập riêng. Khi triển khai, cơ sở phải xác nhận hợp đồng, chính sách quyền, chứng từ và trách nhiệm với những người có thẩm quyền phù hợp.
