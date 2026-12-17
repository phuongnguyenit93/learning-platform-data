# Phối hợp BA và kỹ thuật khi đưa quyết định vào dịch vụ vận hành

Một bảng DMN trả đúng kết quả trên dữ liệu mẫu mới là một phần của giải pháp. Khi đưa vào vận hành, nhóm cần biết ai cung cấp dữ liệu, khi nào được gọi quyết định, bản nào được áp dụng, đầu ra được dùng ra sao và ai xử lý khi kết quả chưa rõ.

BA và kỹ thuật cần làm rõ các điểm đó cùng bên nghiệp vụ và vận hành. Mục tiêu là chuyển một quyết định đã được xác nhận thành hành vi có thể triển khai, kiểm chứng, hỗ trợ và quản lý thay đổi.

Bài học dùng dịch vụ xác định cấp duyệt phiếu đề nghị chi. Các mã mô hình, trường dữ liệu và cách tổ chức thành phần là đề xuất thực hành. Bài không triển khai API, chạy engine DMN hay xác nhận một dịch vụ thật đã sẵn sàng vận hành.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt mô hình quyết định, thành phần đánh giá và hoạt động tạo tác động.
- Phân định trách nhiệm BA, kỹ thuật, nghiệp vụ và vận hành bằng đầu ra cụ thể.
- Viết hợp đồng đầu vào, đầu ra, điều kiện gọi và cách xử lý lỗi.
- Giữ quy tắc số tiền, chứng từ và cấp duyệt khi tích hợp vào quy trình.
- Chuẩn bị bộ ca kiểm chứng từ logic đến phân công thực tế.
- Xác định phiên bản, hiệu lực và dấu vết phục vụ hỗ trợ.
- Thiết kế xử lý gửi lại, phản hồi muộn và kết quả chưa rõ.
- Theo dõi cả sức khỏe kỹ thuật lẫn chất lượng nghiệp vụ sau phát hành.

## 2. Quyết định và dịch vụ vận hành có những ranh giới khác nhau

Trong DMN, decision service đóng gói logic có thể sử dụng lại và công bố các quyết định đầu ra. Khi được cung cấp đầu vào cần thiết, nó trả kết quả đánh giá; DMN không bắt buộc một cách triển khai giao tiếp cụ thể. Logic decision service được định nghĩa không có tác động phụ. [Đặc tả DMN 1.5, phần Decision services](https://www.omg.org/spec/DMN/1.5/PDF#page=23).

Khi xây giải pháp vận hành, có thể có thêm lớp nhận yêu cầu, kiểm tra hợp đồng, xác định bản mô hình, ghi nhận và trả phản hồi. Những hoạt động đó cần thiết kế riêng. Một decision service trong mô hình không tự đồng nghĩa với một microservice, một URL hoặc một đối tác bên ngoài.

Bài chọn ranh giới:

| Phần | Công việc trong phương án thực hành |
|---|---|
| Tiếp nhận/kiểm tra đầu vào | Nhận phiếu, kiểm tra số tiền trước, xác nhận chứng từ sau |
| Phần đánh giá quyết định | Xác định cấp cho phiếu đã đủ điều kiện |
| Phần phân công | Tạo công việc ở đúng vai trò từ kết quả đánh giá |
| Phần xem xét | Người đúng cấp thực tế xem xét và quyết định |
| Phần hỗ trợ vận hành | Theo dõi, tra cứu, đối soát và xử lý bất thường |

Việc đánh giá lại cùng dữ liệu chưa cần tạo công việc mới. Ngược lại, thử lại một hoạt động phân công có thể tạo thêm công việc nếu cơ chế không liên kết đúng yêu cầu.

Tách các ranh giới giúp nhóm biết sự cố nằm ở logic, dữ liệu, giao tiếp hay nơi sử dụng kết quả. Các phần có thể cùng nằm trong một ứng dụng; bài chưa quy định phải tách thành nhiều dịch vụ vật lý.

## 3. Căn cứ nghiệp vụ cần giữ nguyên

### 3.1. Quy tắc bắt buộc

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn hoặc phân công cấp chưa phải chấp thuận khoản chi. Bài chưa có danh mục chứng từ, SLA, chính sách tự duyệt hoặc ủy quyền.

Dữ kiện đủ để xác định cấp xem xét. Chưa đủ để mô hình tự quyết định đồng ý nội dung khoản chi.

### 3.2. Giả định để triển khai ví dụ

- Người đề nghị lập, sửa và bổ sung phiếu.
- Kế toán tiếp nhận xác nhận đầu vào và theo dõi việc cần làm rõ.
- Hệ thống có thể hỗ trợ kiểm tra số tiền, đánh giá cấp và phân công.
- Sau gửi lại, kiểm tra dữ liệu hiện tại từ số tiền trước.
- Mỗi phiếu, phiên bản dữ liệu và lần đánh giá có định danh liên kết.
- Phạm vi kết thúc ở quyết định về phiếu, chưa gồm thanh toán.

Các lựa chọn này cần được xác nhận khi áp dụng vào tổ chức thật. Không suy quyền ban hành quy tắc từ quyền duyệt một phiếu hoặc quyền sửa cấu hình.

## 4. Phối hợp bằng sản phẩm chung

BA không chỉ “viết yêu cầu rồi giao kỹ thuật”, còn kỹ thuật không chỉ “đổi bảng thành API”. Hai bên cần cùng giải thích được một trường hợp cụ thể từ dữ liệu đến kết quả và tác động.

| Nội dung | BA làm rõ | Kỹ thuật làm rõ | Vai trò khác cần tham gia |
|---|---|---|---|
| Phạm vi quyết định | Câu hỏi, căn cứ, trường hợp ngoài phạm vi | Ranh giới thành phần và cách gọi | Chủ thể xác nhận nghiệp vụ |
| Dữ liệu | Nghĩa, đơn vị, trạng thái và ví dụ | Kiểu, schema, ánh xạ và nguồn cung cấp | Người quản lý dữ liệu/vận hành |
| Logic | Quy tắc, biên, phụ thuộc và đáp án | Khả năng thực thi, phiên bản engine, cấu hình | Chủ sở hữu quy tắc |
| Tích hợp | Khi nào được gọi, đầu ra dẫn đến việc gì | Cơ chế truyền, tương quan và tạo tác động | Chủ quy trình |
| Ngoại lệ | Ý nghĩa nghiệp vụ, việc tiếp theo | Chẩn đoán, tra cứu và khôi phục | Đầu mối hỗ trợ được giao |
| Kiểm chứng | Ca, đáp án và kết quả cần giữ | Môi trường, thực thi và bằng chứng | Người nghiệm thu/vận hành |
| Phát hành | Phạm vi, hiệu lực và đánh đổi | Bản triển khai, tương thích và khôi phục | Vai trò có quyền quyết định phát hành |
| Theo dõi | Chỉ số nghiệp vụ, giới hạn diễn giải | Chỉ số kỹ thuật và dữ liệu quan sát | Chủ quy trình/dịch vụ |

Bảng là đề xuất phối hợp, không yêu cầu mọi tổ chức có đúng tên chức danh hoặc số người như vậy. Một người có thể giữ nhiều trách nhiệm nếu được xác nhận.

BA có thể tham gia viết mô hình thực thi; kỹ thuật có thể phát hiện quy tắc chưa rõ. Điều cần giữ là nguồn xác nhận nội dung, người chịu trách nhiệm từng đầu ra và bằng chứng để chuyển bước.

### 4.1. Một buổi làm rõ nên có đầu ra

Thay vì kết thúc bằng “đã thống nhất”, nên lưu được:

- Câu hỏi và phạm vi.
- Mẫu dữ liệu hợp lệ, không hợp lệ và chưa xác nhận.
- Kết quả mong đợi.
- Trường hợp còn mở, người xử lý và dữ liệu cần thêm.
- Các điểm quyết định và tác động sau đó.
- Định danh bản tài liệu/mô hình đang được dùng.

Ví dụ, “chứng từ đủ” cần có chủ thể và tiêu chí xác nhận. Có tệp đính kèm chưa tự là đủ hồ sơ nghiệp vụ. Khi danh mục chưa được cung cấp, phải giữ câu hỏi mở; trong bài thực hành dùng cờ đủ/thiếu đã cho.

## 5. Chốt luồng gọi trước khi thiết kế giao tiếp

Luồng nghiệp vụ minh họa:

```text
Gửi phiếu
  -> Kiểm tra kiểu/giá trị số tiền theo hợp đồng tiếp nhận
  -> Xác nhận số tiền nguyên dương
     -> Không đạt: phản hồi sửa, chưa chọn cấp
     -> Đạt: xác nhận chứng từ
        -> Thiếu/chưa rõ: bổ sung hoặc làm rõ, chưa chọn cấp
        -> Đủ: đánh giá cấp
           -> Dưới 20 triệu: trưởng bộ phận
           -> Từ 20 triệu: giám đốc
        -> Phân công theo vai trò
        -> Người đúng cấp xem xét và quyết định
```

Sơ đồ chữ chỉ minh họa logic, không phải bản BPMN đầy đủ.

BPMN cần giữ thứ tự công việc, điều kiện và nơi nhận. DMN giữ câu hỏi và logic xác định kết quả. Hợp đồng dịch vụ nối dữ liệu và kết quả giữa chúng.

Một business rule task được đặt tên “Xác định cấp” chưa tự liên kết đúng decision hoặc phiên bản. Cần định danh mô hình, input mapping và cách sử dụng đầu ra.

Trong một pool doanh nghiệp, hoạt động hệ thống nội bộ không tự trở thành participant riêng. Việc triển khai qua giao tiếp kỹ thuật cũng không làm mọi kết nối BPMN thành message flow.

### 5.1. Điều kiện gọi có hai lớp trách nhiệm

- Quy trình chỉ yêu cầu chọn cấp sau khi đủ điều kiện.
- Thành phần đánh giá có hàng rào hợp đồng để không phát ra vai trò trên dữ liệu chưa phù hợp.

Lớp thứ hai không cho phép lớp thứ nhất gọi sớm rồi tính sẵn giám đốc cho phiếu thiếu chứng từ. Kiểm soát phải giữ đúng ý nghĩa “bổ sung trước khi chọn cấp”.

## 6. Viết hợp đồng theo nghĩa trước, mã hóa sau

### 6.1. Câu hỏi và phần không tạo tác động

Dịch vụ minh họa APPROVER-TIER trả lời:

> Với phiếu đã đủ điều kiện của lần gửi này, cấp nào phải xem xét?

Phần đánh giá trả vai trò, không tạo công việc duyệt và không trả quyết định chấp thuận.

Một lớp dịch vụ vận hành có thể ghi dấu vết để hỗ trợ truy nguyên. Dấu vết ghi nhận không được hiểu là đã có phân công hoặc đã có quyết định về khoản chi.

### 6.2. Hợp đồng đầu vào

| Trường đề xuất | Nghĩa | Điều cần đối chiếu |
|---|---|---|
| evaluationRequestId | Nhận biết yêu cầu đánh giá | Truy được các lần truyền cùng yêu cầu |
| voucherId | Phiếu nghiệp vụ | Không dùng số tiền làm khóa |
| submissionVersion | Dữ liệu đang đánh giá | Cùng phiên bản với các kết quả kiểm tra |
| validatedAmountVnd | Số tiền đã xác thực | number, nguyên dương, VND |
| amountCheckRef | Tham chiếu kiểm tra số tiền | Có kết quả hợp lệ của đúng bản |
| documentCheckRef | Tham chiếu xác nhận chứng từ | Đủ chứng từ của đúng bản |
| documentStatus | Kết quả cần dùng | DU trong đầu vào hợp lệ của phần chọn cấp |
| selectionBasis | Căn cứ chọn bản theo cơ chế đã xác nhận | Không tự tin cậy một thời điểm do bên gọi tùy ý đặt |

Tên trường là đề xuất logic, không phải schema chuẩn của DMN. Khi triển khai cần quy định trường bắt buộc, kiểu, danh mục và trách nhiệm xác thực.

Một chuỗi "20000000" khác number 20000000. Số 20 với nghĩa “20 triệu” cũng khác 20 đồng. Không đoán đơn vị hoặc làm tròn để hợp lệ hóa.

Các cờ kiểm tra phải do nguồn/cơ chế được xác nhận cung cấp. Một người dùng gửi documentStatus = DU chưa tự chứng minh họ có quyền xác nhận hồ sơ.

### 6.3. Ví dụ yêu cầu đã đủ điều kiện

JSON sau là cấu trúc học tập:

```json
{
  "evaluationRequestId": "REQ-PC20-V2",
  "voucherId": "PC-20",
  "submissionVersion": 2,
  "validatedAmountVnd": 20000000,
  "amountCheckRef": "AMOUNT-PC20-V2",
  "documentCheckRef": "DOC-PC20-V2",
  "documentStatus": "DU"
}
```

Cách chọn model/version không được để bên gọi tự đổi bằng một tên không được kiểm soát. Cơ chế cụ thể cần được chốt với nghiệp vụ và kỹ thuật: bản cố định, ánh xạ theo hiệu lực hay cách khác có phạm vi rõ.

Bài chưa cung cấp ngày hiệu lực, nên không tự chọn “bản mới nhất” làm quy tắc mặc định cho mọi trường hợp.

### 6.4. Hợp đồng đầu ra

| Trường đề xuất | Nghĩa |
|---|---|
| evaluationId | Lần đánh giá được ghi nhận |
| evaluationRequestId | Liên kết yêu cầu |
| voucherId/submissionVersion | Liên kết dữ liệu đã dùng |
| resultStatus | Có kết quả hợp lệ theo hợp đồng hay tình trạng khác |
| returnedApproverRole | Vai trò mô hình đã trả |
| modelRef | Định danh decision, phiên bản và artifact liên quan |
| explanationRef hoặc ruleIds | Cách tìm căn cứ nếu giải pháp cung cấp |
| inputEvidenceRef | Tham chiếu dữ liệu của lần đánh giá |

Đầu ra minh họa:

```json
{
  "evaluationId": "EVAL-02",
  "evaluationRequestId": "REQ-PC20-V2",
  "voucherId": "PC-20",
  "submissionVersion": 2,
  "resultStatus": "EVALUATED",
  "returnedApproverRole": "GIAM_DOC",
  "modelRef": {
    "decisionId": "D-TIER",
    "version": "TIER-1.0"
  },
  "ruleIds": ["T02"],
  "inputEvidenceRef": "SNAP-PC20-V2"
}
```

EVALUATED nói đã có kết quả đánh giá, chưa phải phiếu được chấp thuận. returnedApproverRole nói điều mô hình đã trả; tính đúng vẫn cần đối chiếu căn cứ và đầu vào.

RuleIds hoặc thông tin giải thích phải được thiết kế và xác minh khả năng cung cấp. Không mặc định mọi engine luôn trả các dữ liệu đó theo cùng cấu trúc.

## 7. Chốt bảng logic và bộ ví dụ chung

Bảng của D-TIER, chỉ sau đủ điều kiện:

| Rule | Điều kiện số tiền đã xác thực | Vai trò |
|---|---|---|
| T01 | < 20.000.000 đồng | Trưởng bộ phận |
| T02 | >= 20.000.000 đồng | Giám đốc |

Unique là lựa chọn phù hợp cho yêu cầu không nhiều hơn một rule khớp; đồng thời cần kiểm tra tính bao phủ trên miền hợp lệ.

BA và kỹ thuật nên cùng đối chiếu:

| Ca | Dữ kiện | Kết quả mong đợi |
|---|---|---|
| B01 | Số tiền 0 | Không hợp lệ, chưa chọn cấp |
| B02 | Số tiền âm | Không hợp lệ, chưa chọn cấp |
| B03 | 19.500.000,5 đồng | Không hợp lệ, không làm tròn |
| B04 | 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận |
| B05 | 20.000.000 đồng, đủ chứng từ | Giám đốc |
| B06 | 20.000.001 đồng, đủ chứng từ | Giám đốc |
| B07 | 20.000.000 đồng, chứng từ thiếu | Bổ sung trước, chưa có cấp |
| B08 | Số tiền hợp lệ, chứng từ chưa xác nhận | Làm rõ, chưa có cấp |
| B09 | Tiền bản 2, chứng từ bản 1 chưa có căn cứ kế thừa | Xác nhận lại cho đúng phạm vi trước chọn cấp |
| B10 | Đầu ra vai trò không thuộc hợp đồng | Chưa tạo phân công theo mặc định |

B01–B03 kiểm tra bước nhận/xác thực; chúng không phải dữ liệu hợp lệ đưa vào bảng ngưỡng. B07–B09 kiểm tra điều kiện trước và hàng rào.

Đáp án lấy từ căn cứ hoặc giả định có nhãn, không lấy từ hệ thống đang thử. Nếu chỉ thử 25 triệu, cả toán tử đúng >= và toán tử sai > đều có thể trả giám đốc.

## 8. Phân loại kết quả chưa đạt và lỗi kỹ thuật

Các bên cần dùng chung một cách phân loại thay vì chỉ trả “không thành công”.

| Loại | Ví dụ | Việc tiếp theo |
|---|---|---|
| Đầu vào không hợp lệ về nghiệp vụ | Số tiền 0 hoặc thập phân | Phản hồi sửa theo giả định, chưa chọn cấp |
| Chưa đủ điều kiện | Số tiền hợp lệ, chứng từ thiếu | Bổ sung trước chọn cấp |
| Chưa xác nhận được đầu vào | Thiếu kết quả chứng từ hoặc bản dữ liệu không khớp | Làm rõ, chưa chọn cấp |
| Sai hợp đồng giao tiếp | Thiếu trường, kiểu sai, mã đầu ra không hiểu | Sửa nguồn/ánh xạ, không mặc định vai trò |
| Logic/cấu hình không phù hợp | Nhiều rule khớp trái policy, không khớp đầu vào thuộc miền | Giữ bằng chứng và xử lý mô hình |
| Chưa rõ kết quả giao tiếp | Timeout sau khi gửi | Tra cứu và liên kết yêu cầu, chưa suy thất bại |
| Sự cố nền tảng | Không truy cập được engine hoặc nguồn bắt buộc | Xử lý vận hành và cách tạm thời được xác nhận |

Tùy kiến trúc, lớp tiếp nhận có thể trả trạng thái từ chối hợp đồng hoặc kết quả có cấu trúc. Bài chưa quy định HTTP status hay số lần thử lại. Những lựa chọn đó cần được chốt riêng, không để mã kỹ thuật bị hiểu nhầm thành quyết định nghiệp vụ.

Một null có chủ đích trong trường “chưa có cấp” khác toàn bộ kết quả null do không đánh giá được. Phải đọc hợp đồng và chẩn đoán để biết trường hợp nào đang xảy ra.

### 8.1. Thời gian phản hồi kỹ thuật khác thời gian chờ nghiệp vụ

Cần thảo luận thời gian phản hồi, tải dự kiến, độ sẵn sàng và cách phát hiện gián đoạn dựa trên luồng sử dụng. Không tự đặt một số mili giây hoặc phần trăm nếu chưa có căn cứ.

Thời gian dịch vụ trả vai trò không bằng thời gian người duyệt bắt đầu xem xét. Một cải thiện hiệu năng biểu thức có thể chưa giải quyết hàng đợi ở cấp duyệt.

## 9. Timeout, gửi lại và phản hồi muộn

### 9.1. Gửi lại phần đánh giá

Dù logic đánh giá không tạo công việc, gửi lại vẫn cần rõ:

- Có cùng yêu cầu và cùng dữ liệu không?
- Giữ phiên bản mô hình nào?
- Có một kết quả đã được ghi nhận để tra cứu không?
- Cách tính số lần đánh giá và lần truyền ra sao?

Hợp đồng có thể quy định cùng evaluationRequestId phải liên kết cùng snapshot và modelRef. Nếu đầu vào khác mà vẫn dùng cùng khóa, cần phát hiện mâu thuẫn, không âm thầm ghi đè.

Tính lặp lại của kết quả cần cùng dữ liệu, logic và dữ liệu tham chiếu có liên quan. Không dựa vào “cùng số tiền” mà bỏ phiên bản hồ sơ hoặc nguồn quy tắc.

### 9.2. Gửi lại phần phân công

Nếu đã gửi yêu cầu tạo việc nhưng timeout, trạng thái có thể là:

- Chưa tạo.
- Đang tạo.
- Đã tạo nhưng phản hồi chưa nhận.

Cần tra cứu theo định danh và cơ chế xử lý lặp được xác nhận. Tạo một yêu cầu phân công mới không liên kết có thể làm một phiếu có hai công việc.

Có requestId trong log chỉ giúp truy vết; nó chưa tự bảo đảm nơi nhận không tạo trùng. Kỹ thuật phải mô tả và kiểm chứng hành vi, BA làm rõ tác động nghiệp vụ cần giữ.

### 9.3. Phản hồi bản cũ đến sau

Phiếu bản 1 có 19 triệu; bản 2 có 20 triệu và được kiểm tra lại. Nếu phản hồi cho bản 1 đến sau, nơi sử dụng phải nhận biết evaluationId/submissionVersion, không dùng nó cho bản 2 chỉ vì nó được nhận cuối.

Thứ tự nhận phản hồi không thay thứ tự dữ liệu được áp dụng. Cách xử lý kết quả cũ, hủy chờ hoặc giữ để tra cứu cần được thiết kế cụ thể.

### 9.4. Cách làm tạm thời vẫn giữ căn cứ

Nếu hệ thống không sẵn sàng, một cách thực hiện bằng con người chỉ được dùng theo vai trò và quy trình được xác nhận. Vẫn phải số tiền hợp lệ, chứng từ đủ trước chọn cấp và đúng ngưỡng.

Chưa có dữ kiện cho tự phê duyệt, thay cấp hoặc bỏ chứng từ. Một phương án khôi phục kỹ thuật không tự trao các quyền đó.

## 10. Kiểm chứng theo ba tầng

| Tầng | BA và nghiệp vụ đối chiếu | Kỹ thuật cung cấp |
|---|---|---|
| Logic/mô hình | Câu hỏi, miền, đáp án và biên | Bảng/biểu thức, rule, policy, kết quả engine |
| Hợp đồng dịch vụ | Nghĩa đầu vào/đầu ra và trạng thái chưa rõ | Schema, mapping, phiên bản, chẩn đoán, tương quan |
| Quy trình thực tế | Đúng thời điểm gọi, đúng nơi nhận, đúng vai trò | Sự kiện, công việc được tạo, lịch sử và truy xuất |

Một bảng đúng chưa chứng minh hợp đồng truyền đúng đơn vị. Hợp đồng đúng chưa chứng minh người được phân công thực tế có đúng thẩm quyền. Các kết luận cần ghi theo tầng và phạm vi.

### 10.1. Ca liên kết cần có

- Đủ điều kiện đúng 20 triệu: mô hình và phân công đều là giám đốc.
- Thiếu chứng từ: chưa có cấp được chọn, không chỉ chưa hiển thị.
- Kết quả mô hình đúng nhưng ánh xạ bị cấu hình sai: phát hiện không khớp.
- Cùng yêu cầu phân công gửi lại: không tạo một công việc nghiệp vụ độc lập ngoài ý định.
- Kết quả bản cũ đến muộn: không gắn vào bản mới.
- Phiên bản mới được triển khai sẵn nhưng chưa đến hiệu lực: chọn đúng cơ chế đã chốt.
- Đã bắt đầu nhưng thiếu dấu thời gian: báo thiếu dữ liệu, không gán chờ 0.

Các ca là đề xuất kiểm chứng, chưa phải bằng chứng đã được chạy trong bài.

### 10.2. Ghi kết quả để cùng xử lý

Một phát hiện cần giữ:

- Mã ca, căn cứ và đáp án.
- Dữ liệu thực nhận, không chỉ dữ liệu dự định gửi.
- ModelRef và hợp đồng.
- Đầu ra thực trả, trạng thái/chẩn đoán.
- Tác động phân công hoặc lịch sử khi liên quan.
- Phần khác kỳ vọng, người xử lý và tiêu chí kiểm chứng lại.

Nếu công cụ chưa chạy được, ghi chưa chạy/chưa kết luận. Không đánh dấu đạt chỉ vì sơ đồ hoặc prototype thể hiện đúng.

Sau sửa, chạy lại vùng thay đổi và các ca liên quan. Sửa ngưỡng cần cả biên và hồ sơ thiếu; sửa mapping cần đầu ra và công việc thực tế.

## 11. Phát hành là một quyết định có phạm vi và bằng chứng

Một hồ sơ sẵn sàng vận hành nên cho biết:

| Nội dung | Bằng chứng cần có |
|---|---|
| Nghiệp vụ | Câu hỏi, quy tắc và phần còn mở được nhận biết |
| Hợp đồng | Đầu vào/đầu ra, đơn vị, phiên bản và lỗi có nghĩa rõ |
| Liên kết | Decision/activity/nơi sử dụng được xác định |
| Kiểm chứng | Ca và kết quả thực tế trong môi trường phù hợp |
| Hiệu lực | Cách chọn bản cho yêu cầu mới và trường hợp đang mở |
| Hỗ trợ | Nơi tra cứu, người nhận vấn đề và cách xử lý |
| Theo dõi | Chỉ số, dữ liệu nguồn và dấu hiệu cần điều tra |
| Khôi phục | Phạm vi quay lại/cách tạm thời và các tác động phải xem riêng |

Không phải mọi thay đổi cần cùng một thủ tục nhiều cấp. Tổ chức phải xác định vai trò có quyền quyết định dựa trên phạm vi và tác động. BA chuẩn bị căn cứ, kỹ thuật chuẩn bị hiện thực và bằng chứng; quyền xác nhận không được tự suy từ người có thể bấm nút triển khai.

### 11.1. Hiệu lực khác thời điểm triển khai

Bản có thể được đưa vào môi trường trước khi được phép dùng cho yêu cầu mới. Cần xác nhận sự kiện chọn phiên bản: theo lần gửi, yêu cầu đánh giá hay một cơ chế khác.

Không tự chọn “luôn mới nhất”. Với phiếu đang mở, cần biết giữ kết quả cũ, đánh giá lại có chủ đích hay cách xử lý khác được xác nhận.

Trong bài, mọi bản minh họa vẫn giữ ngưỡng 20 triệu. Một thay đổi kỹ thuật chưa tự là thay đổi chính sách.

### 11.2. Thử song song và khôi phục

Nếu tính thử một bản mới trên snapshot cũ, kết quả thử phải tách khỏi phân công thật. Nó giúp so sánh, chưa có quyền sửa lịch sử hoặc tạo công việc.

Quay lại artifact trước không tự đảo công việc đã tạo. Cần xem tương thích hợp đồng, hiệu lực, kết quả đã trả và các phiếu đang xử lý.

Nếu phát hiện lỗi, giữ dữ liệu phiên bản và phạm vi ảnh hưởng để xác định trường hợp cần xem lại. Không sửa tên bản hoặc thời điểm quá khứ nhằm làm lịch sử trông đúng.

## 12. Chuyển giao cho hỗ trợ và vận hành

Một hướng dẫn vận hành cần đi qua câu hỏi cụ thể, thay vì chỉ liệt kê địa chỉ kỹ thuật.

| Người dùng báo | Tra cứu đầu tiên | Phối hợp tiếp |
|---|---|---|
| Chưa có cấp | Tiền/chứng từ, phiên bản, trạng thái đủ điều kiện | Vai trò kiểm tra đầu vào |
| Đúng 20 triệu đến trưởng bộ phận | Đầu vào, output mô hình, phân công đầu | Logic hay mapping tùy bằng chứng |
| Không thấy kết quả sau gửi | RequestId, trạng thái đánh giá/phân công | Tra cứu trước thử lại có tác động |
| Bản mới nhưng cấp theo bản cũ | Phiên bản đầu vào, evaluationId và phản hồi muộn | Nơi gọi/ánh xạ |
| Đã sửa nhưng báo cáo vẫn ghi sai đầu | Định nghĩa chỉ số và lịch sử | Có thể là báo cáo đúng định nghĩa, không xóa lỗi |
| Đã bắt đầu nhưng không tính được chờ | Dấu bắt đầu và nguồn ghi | Bổ sung căn cứ hoặc báo thiếu dữ liệu |

Cần xác định đầu mối phân loại ban đầu, nguồn có thể truy xuất và nơi chuyển khi thiếu quyền hoặc căn cứ. Không giao chung “IT xử lý” cho cả vấn đề về thẩm quyền hoặc danh mục chứng từ.

Góc nhìn hỗ trợ có thể ngắn gọn, còn hồ sơ điều tra giữ tham chiếu chi tiết. Quyền xem/ghi và vòng đời dữ liệu cần được tổ chức xác nhận; bài không tự quy định thời hạn lưu.

### 12.1. Phân biệt hỗ trợ với sửa quyết định

Tra cứu và giải thích không tự cho người hỗ trợ quyền đổi vai trò hoặc kết quả nghiệp vụ. Nếu cần sửa phân công, ghi sự kiện và căn cứ. Nếu đã có quyết định ở sai vai trò, cần cách xử lý từ chủ thể có thẩm quyền, không đổi nhãn để hợp thức hóa.

Một thông báo “đã chuyển đúng cấp” cần dựa trên tác động xác nhận, không chỉ returnedApproverRole.

## 13. Theo dõi kỹ thuật và nghiệp vụ song song

| Nhóm | Câu hỏi cần theo dõi |
|---|---|
| Kỹ thuật | Có nhận và trả kết quả được không, độ trễ thế nào, lỗi/timeout tập trung ở đâu? |
| Hợp đồng | Kiểu sai, trường thiếu, mã ngoài miền và phiên bản không khớp có tăng không? |
| Chất lượng quyết định | Đầu ra có đúng căn cứ, chọn cấp có xảy ra trước điều kiện không? |
| Sử dụng kết quả | Có đầu ra đúng nhưng phân công sai hoặc công việc trùng không? |
| Vận hành | Chờ, tồn đọng và khả năng hoàn thành ở cấp duyệt ra sao? |
| Dữ liệu quan sát | Có đủ dấu vết và mốc để tính chỉ số không? |

Một dịch vụ trả phản hồi nhanh vẫn có thể quyết định sai. Một model đúng vẫn có thể có hàng đợi dài do cách nhận việc hoặc nguồn lực.

Các mức kích hoạt cảnh báo, mục tiêu kỹ thuật và tần suất xem lại cần dựa trên yêu cầu đã xác nhận. Bài không tự đặt SLA hoặc quyền chuyển cấp theo thời gian.

### 13.1. Quy ước đo của bài

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và chứng từ đủ tại lúc liên quan. Sửa cấp không xóa sai đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số bằng 0 thì chưa xác định.

Phiếu chưa bắt đầu báo tuổi hàng đợi tại chốt, không gán chờ bằng 0. Đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Hoàn tất quyết định không thay bắt đầu. Chuẩn bị/bổ sung ngoài hàng đợi cần đo riêng.

Thời điểm dịch vụ trả vai trò khác thời điểm phân công và lúc người duyệt bắt đầu. Cần giữ đủ mốc theo đúng nghĩa, không lấy thời gian phản hồi API thay thời gian chờ nghiệp vụ.

## 14. Dữ liệu xử lý sự cố giả lập

Chốt 10:00, cùng ngày, theo giờ lịch. Điều kiện số tiền/chứng từ là tại phân công đầu.

| Phiếu | Số tiền, đồng | Chứng từ | Vai trò dịch vụ trả | Cấp đầu | Phân công | Bắt đầu |
|---|---:|---|---|---|---|---|
| P01 | 19.000.000 | Đủ | Trưởng bộ phận | Trưởng bộ phận | 09:00 | 09:10 |
| P02 | 20.000.000 | Đủ | Giám đốc | Trưởng bộ phận | 09:05 | 09:25 |
| P03 | 25.000.000 | Đủ | Giám đốc | Giám đốc | 09:10 | 09:40 |
| P04 | 12.000.000 | Đủ | Trưởng bộ phận | Trưởng bộ phận | 09:20 | Chưa bắt đầu |
| P05 | 21.000.000 | Đủ | Giám đốc | Giám đốc | 09:30 | Đã bắt đầu, thiếu mốc |
| P06 | 20.000.000 | Thiếu | Giám đốc đã được tạo | Giám đốc | 09:35 | Chưa bắt đầu |

P02 được sửa sang giám đốc lúc 09:15; chưa ai thực tế xem xét trước 09:25. Vai trò dịch vụ trả trong bảng có bằng chứng của lần đánh giá liên quan.

Phân tích:

- P02 cho thấy đầu ra đánh giá đúng nhưng phân công đầu sai. Cần điều tra mapping/cơ chế phân công; chưa có căn cứ gọi ngưỡng DMN sai.
- P06 có lựa chọn và phân công khi chứng từ thiếu. Cần điều tra nơi gọi và hàng rào hợp đồng. Tên vai trò tương ứng ngưỡng chưa làm phiếu hợp lệ.
- P05 có thể được đối chiếu sai cấp vì dữ liệu điều kiện và cấp đầu có, nhưng chưa tính được chờ.

Các phiếu đủ điều kiện đã phân công là P01–P05. P02 sai đầu:

```text
Tỷ lệ sai cấp = 1 / 5 × 100% = 20%
```

Chờ đủ mốc là 10, 20, 30 phút, trung bình **20 phút** trên P01–P03. P04 đang chờ tuổi **40 phút**. P05 thiếu mốc. P06 báo lỗi đầu vào riêng.

Dữ liệu mẫu chưa đủ để quy nguyên nhân gốc P02 cho một người hoặc một dòng mã. Cần cấu hình/phiên bản, yêu cầu tạo việc và sự kiện phản hồi tương ứng.

Một tập kiểm thử logic có thể đạt nhưng vẫn còn P02 do tầng sử dụng. Một dashboard sai cấp chỉ nhìn cấp sau sửa có thể che P02. Vì vậy, phối hợp phải giữ cả logic lẫn tác động và lịch sử.

## 15. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Viết bản thống nhất ngắn

Cho dịch vụ APPROVER-TIER:

1. Viết câu hỏi, phạm vi và phần không tạo tác động.
2. Nêu nguồn quy tắc và phần chưa được cung cấp.
3. Ghi điều kiện gọi.
4. Chọn đầu vào, đầu ra và nghĩa từng trường quan trọng.
5. Nêu sản phẩm BA và kỹ thuật phải cùng kiểm tra.
6. Nêu vai trò cần xác nhận nghiệp vụ và vai trò theo dõi vận hành.

Không tự thêm người có quyền thay giám đốc hoặc một thời hạn tự phê duyệt.

### Bài 2. Thiết kế ngoại lệ

Với từng tình huống:

- Số tiền thập phân.
- Chứng từ thiếu.
- Số tiền là chuỗi không khớp hợp đồng.
- Không xác định được model/version.
- Đầu ra không thuộc danh mục vai trò.
- Timeout sau yêu cầu tạo phân công.
- Phản hồi đánh giá bản 1 đến khi đang xử lý bản 2.

Yêu cầu: phân loại, nêu trạng thái đã biết/chưa rõ, việc tiếp theo, bên cần phối hợp và bằng chứng cần giữ. Không dùng giám đốc làm mặc định cho mọi lỗi.

### Bài 3. Viết ba tầng kiểm chứng

Chọn các ca đúng ngưỡng, thiếu chứng từ và kết quả bản cũ:

1. Đáp án logic.
2. Dữ liệu/hợp đồng cần kiểm tra.
3. Hành vi BPMN hoặc phân công cần thấy.
4. Bằng chứng đủ để kết luận từng tầng.
5. Giới hạn nếu mới dùng prototype.
6. Cách ghi một ca chưa được chạy trên môi trường đích.

### Bài 4. Chuẩn bị phát hành

Lập danh sách nội dung cần có trước khi đưa bản mới vào phạm vi vận hành:

- Nghiệp vụ và nguồn xác nhận.
- Hợp đồng và phiên bản.
- Phiếu đang mở.
- Ca kiểm chứng và phát hiện còn lại.
- Hướng dẫn hỗ trợ.
- Theo dõi và khôi phục.

Nêu phần BA chuẩn bị, phần kỹ thuật chuẩn bị và phần cần vai trò có thẩm quyền quyết định. Không tự tạo một thủ tục phê chuẩn nhiều cấp nếu chưa có căn cứ.

### Bài 5. Phân tích dữ liệu sự cố

Dùng P01–P06:

1. Tính sai cấp và chờ trung bình.
2. Báo riêng P04–P06.
3. Nêu hướng điều tra P02.
4. Vì sao logic trả đúng vẫn chưa đủ để kết luận dịch vụ đầu cuối đúng?
5. Vì sao P05 không bị loại khỏi mọi chỉ số?
6. Nêu dữ liệu cần phân biệt lỗi mô hình với lỗi mapping.
7. Nếu bản mới được triển khai sau sửa P02, có được xóa lần phân công đầu không?

## 16. Tự đối chiếu

### Đối chiếu Bài 1

Câu hỏi là cấp nào xem xét phiếu đã đủ điều kiện của lần gửi liên quan. Đầu ra là vai trò, không phải người cụ thể hoặc quyết định chấp thuận. Phần đánh giá không tự tạo công việc.

Nguồn là dữ kiện bài; danh mục chứng từ, SLA, ủy quyền và cơ chế hiệu lực thực tế chưa có. Điều kiện gọi gồm số tiền nguyên dương, chứng từ đủ và cùng phiên bản.

BA làm rõ nghĩa, nguồn, ví dụ và đáp án. Kỹ thuật làm rõ schema, mapping, thực thi, chẩn đoán và cách tích hợp. Hai bên cùng kiểm tra dữ liệu thật vào, kết quả ra và tác động.

Chủ thể nghiệp vụ xác nhận nội dung; chủ quy trình/dịch vụ và vai trò vận hành được giao theo dõi. Tên và quyền cụ thể cần tổ chức xác nhận.

### Đối chiếu Bài 2

Số thập phân là đầu vào không hợp lệ về nghiệp vụ; phản hồi sửa, không làm tròn. Chứng từ thiếu cần bổ sung trước chọn cấp.

Chuỗi sai hợp đồng là vấn đề nhận/ánh xạ dữ liệu. Không xác định bản hoặc đầu ra không hiểu là vấn đề hợp đồng/cấu hình, cần làm rõ và chưa tạo phân công mặc định.

Timeout sau tạo phân công là kết quả chưa rõ: tra cứu theo định danh và cơ chế liên kết, không tạo ngay một việc mới độc lập.

Kết quả bản 1 đến muộn phải gắn đúng bản 1, không dùng cho bản 2 theo thứ tự nhận. Giữ mã phiếu, phiên bản, yêu cầu/lần đánh giá, modelRef, các lần truyền và sự kiện tác động.

Mỗi trường hợp có thể cần chủ dữ liệu, vận hành, kỹ thuật hoặc nghiệp vụ. Không gọi mọi tình huống là lỗi kỹ thuật có cùng cách thử lại.

### Đối chiếu Bài 3

Đúng 20 triệu đủ điều kiện phải trả và phân công giám đốc. Thiếu chứng từ chưa được tạo cấp. Kết quả bản cũ không được áp dụng cho bản hiện tại nếu chưa có căn cứ phù hợp.

Tầng logic cần dữ liệu, bảng/biểu thức, phiên bản, kết quả và đáp án. Tầng hợp đồng cần kiểu, đơn vị, điều kiện, tương quan. Tầng quy trình cần thời điểm gọi, công việc thực tạo, lịch sử và người thực hiện.

Prototype chỉ thể hiện phần mô phỏng, chưa chứng minh backend hoặc engine thật làm đúng. Ca chưa chạy ghi chưa chạy/chưa kết luận; không ghi PASS vì đã viết đáp án.

### Đối chiếu Bài 4

Hồ sơ phải thể hiện phần đã rõ và phần còn mở. BA hỗ trợ nối nguồn, phạm vi, yêu cầu, ca và chỉ số; kỹ thuật cung cấp artifact, tương thích, kết quả thực thi, hỗ trợ và khôi phục.

Cần xác nhận hiệu lực, cách áp dụng cho phiếu đang mở, vai trò phát hành và cách xử lý rủi ro còn lại. Không tự dùng “bản mới nhất” hoặc cho bản mới sửa mọi lịch sử.

Hướng dẫn hỗ trợ cần định danh tra cứu, phân loại vấn đề và giới hạn quyền xử lý. Theo dõi cần cả kỹ thuật lẫn nghiệp vụ. Quay lại artifact không tự hủy công việc đã tạo.

Quy mô phê chuẩn theo cơ chế tổ chức; bài không bắt buộc một số cấp cố định.

### Đối chiếu Bài 5

P01–P05 đủ điều kiện, P02 sai đầu:

```text
Tỷ lệ sai cấp = 1 / 5 × 100% = 20%
```

Chờ P01–P03 là 10, 20, 30 phút, trung bình **20 phút**. P04 đang chờ tuổi **40 phút**; P05 đã bắt đầu thiếu mốc; P06 thiếu chứng từ bị chọn/phân công là lỗi đầu vào riêng.

P02 có returnedApproverRole giám đốc nhưng assigned role đầu trưởng bộ phận. Cần kiểm tra mapping, yêu cầu phân công, cấu hình, phiên bản và kết quả tạo công việc. Chưa đủ quy nguyên nhân gốc hoặc nói bảng ngưỡng sai.

P05 đủ thông tin để đánh giá cấp đầu; thiếu mốc chỉ giới hạn phép đo chờ tương ứng. Không loại khỏi mọi mẫu số.

Cần giữ snapshot, kết quả kiểm tra, model/version, rule/đầu ra nếu có, và phân công đầu cùng lịch sử. Bản mới hoặc việc sửa không xóa sự kiện ban đầu. Báo cáo chỉ dùng cấp cuối có thể che sai lệch.

## 17. Duy trì phối hợp sau khi vận hành

Khi có thay đổi hoặc sự cố, các bên dùng cùng mã phiếu, phiên bản, ca và bằng chứng để trao đổi. BA giữ liên hệ với ý nghĩa nghiệp vụ; kỹ thuật làm rõ hành vi thực tế; nghiệp vụ xác nhận phần cần quyết định; vận hành theo dõi kết quả và phản hồi.

Một dịch vụ vận hành tốt cần hơn một bảng đúng: dữ liệu phải đúng phạm vi, phiên bản được chọn có căn cứ, kết quả được dùng đúng và ngoại lệ có nơi xử lý. Các điều kiện kiểm tra số tiền, chứng từ và cấp duyệt vẫn giữ nguyên khi thay cách triển khai.

Hồ sơ chung gồm hợp đồng, mô hình, liên kết quy trình, ca kiểm chứng, lịch sử và hướng dẫn hỗ trợ giúp công việc tiếp tục có thể giải thích sau phát hành. Đó là cơ sở để quyết định được quản trị trong vận hành, thay vì chỉ chạy được ở một lần thử.
