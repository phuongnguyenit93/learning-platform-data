# Ghi nhận dấu vết quyết định phục vụ hỗ trợ và kiểm toán

Khi một người dùng hỏi “vì sao phiếu của tôi đến cấp này?”, màn hình trạng thái hiện tại thường chưa đủ để trả lời. Nếu phân công đã được sửa, dữ liệu đã được bổ sung hoặc mô hình có bản mới, BA cần tái hiện điều đã xảy ra ở đúng thời điểm.

Dấu vết quyết định nối dữ liệu đầu vào, quy tắc, kết quả đánh giá và các hành động sau đó. Nó phục vụ hỗ trợ vận hành, tìm nguyên nhân và đối chiếu có căn cứ. Bài học dùng duyệt phiếu đề nghị chi làm tình huống chính, cùng một ca hoàn tiền độc lập để minh họa yêu cầu gửi trùng.

Các cấu trúc sự kiện, tên trường và mã trong bài là đề xuất thực hành. Bài không quy định nghĩa vụ pháp lý, thời hạn lưu trữ hoặc chuẩn kiểm toán cụ thể; những nội dung đó cần nguồn và xác nhận riêng của tổ chức.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt nhật ký kỹ thuật, dấu vết quyết định và lịch sử nghiệp vụ.
- Xác định dữ liệu cần để giải thích một lần đánh giá.
- Liên kết phiếu, phiên bản, yêu cầu đánh giá, lần truyền và tác động thực tế.
- Phân biệt kết quả mô hình với cấp được phân công và người quyết định.
- Ghi sự kiện sửa có liên kết, giữ bằng chứng ban đầu.
- Dùng dấu vết để hỗ trợ một trường hợp mà không suy diễn quá bằng chứng.
- Thiết kế kiểm tra độ đầy đủ và tính nhất quán của dữ liệu ghi nhận.
- Tính thời gian chờ và tỷ lệ sai cấp theo lịch sử đúng nghĩa.

## 2. Ba loại thông tin có vai trò khác nhau

| Loại | Câu hỏi chính | Ví dụ |
|---|---|---|
| Nhật ký kỹ thuật | Thành phần nào nhận, xử lý hoặc gặp lỗi? | Yêu cầu gọi mô hình bị timeout |
| Dấu vết quyết định | Dữ liệu và logic nào đã tạo ra kết quả? | Phiếu bản 2, số tiền 20 triệu, mô hình TIER-1.0 trả giám đốc |
| Lịch sử nghiệp vụ | Công việc và trách nhiệm thực tế đã thay đổi thế nào? | Phân công đầu trưởng bộ phận, sau sửa giám đốc |

Chúng có thể được liên kết hoặc cùng lưu trong một giải pháp. Tuy vậy, thông tin phục vụ từng câu hỏi không tự thay thế nhau.

Một HTTP response thành công chưa chứng minh công việc duyệt đã được tạo đúng cấp. Một log “evaluation completed” chưa nói đủ dữ liệu và quy tắc đã dùng. Một trạng thái hiện tại GIAM_DOC chưa cho biết lần đầu có bị sai hay không.

Đừng chỉ yêu cầu “bật log” rồi coi đã có khả năng giải thích. Cần nêu câu hỏi cần trả lời và dữ liệu tương ứng.

## 3. Căn cứ nghiệp vụ của bài

### 3.1. Quy tắc bắt buộc

1. Trước tiên kiểm tra số tiền là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Phân công không đồng nghĩa chấp thuận khoản chi. Bài chưa có danh mục chứng từ, SLA, ủy quyền hoặc chính sách tự duyệt.

### 3.2. Giả định tổ chức và dữ liệu

- Mỗi phiếu có mã, mỗi lần gửi có phiên bản.
- Người đề nghị sửa/bổ sung; kế toán tiếp nhận xác nhận đầu vào và điều phối.
- Hệ thống có thể đánh giá logic và tạo phân công.
- Cấp phù hợp thực tế xem xét, quyết định.
- Sau gửi lại, kiểm tra dữ liệu hiện tại từ số tiền trước.
- Các mốc minh họa thuộc cùng ngày, theo giờ lịch, cùng hệ quy chiếu thời gian.
- Vai trò người thực hiện trong ví dụ đã được xác nhận tại sự kiện.

Các giả định làm rõ bài tập, không tự tạo quyền nghiệp vụ hoặc một kiến trúc lưu trữ bắt buộc.

## 4. Bắt đầu từ câu hỏi hỗ trợ và đối chiếu

Những câu hỏi thường cần trả lời:

| Câu hỏi | Bằng chứng cần |
|---|---|
| Vì sao chưa có cấp duyệt? | Kết quả kiểm tra số tiền, chứng từ và hướng xử lý |
| Vì sao chọn giám đốc? | Số tiền đã xác thực, kết quả đủ chứng từ, quy tắc và bản đã dùng |
| Mô hình có chọn sai không? | Đầu vào thực nhận, đầu ra thực trả, logic/phiên bản |
| Vì sao phiếu đến trưởng bộ phận? | Kết quả mô hình và sự kiện phân công thực tế |
| Ai đã sửa phân công? | Sự kiện sửa, người/vai trò, lý do và liên kết bản trước |
| Người nào thực tế quyết định? | Định danh người và vai trò tại sự kiện, kết quả xem xét |
| Phiếu đã chờ bao lâu? | Phân công, bắt đầu thực tế và trạng thái tại mốc chốt |
| Có bị xử lý lặp không? | Định danh nghiệp vụ, các lần truyền, lần đánh giá và tác động xác nhận |

Một nguồn không đủ có thể cần đối chiếu nguồn khác. Nếu vẫn thiếu, câu trả lời đúng là nêu phần đã biết và phần chưa xác định.

Không đổi “không tìm thấy log” thành “chắc chắn chưa thực hiện”. Cũng không đổi “có log đã gửi” thành “chắc chắn đã hoàn tất”.

## 5. Các định danh phải liên kết đúng đơn vị

| Định danh đề xuất | Đơn vị được nhận biết |
|---|---|
| voucherId | Phiếu nghiệp vụ |
| submissionVersion | Lần gửi/phiên bản dữ liệu |
| evaluationRequestId | Yêu cầu đánh giá nghiệp vụ |
| evaluationId | Lần đánh giá được ghi nhận |
| deliveryId hoặc attemptId | Lần truyền hoặc thử giao tiếp |
| modelId/modelVersion | Logic cụ thể được dùng |
| assignmentId | Lần tạo công việc nhận |
| eventId | Sự kiện riêng trong lịch sử |
| actorId | Người hoặc thành phần thực hiện |

Tên trường có thể khác trong giải pháp. Điều quan trọng là không dùng một mã cho những nghĩa khác nhau mà không giải thích.

Một yêu cầu bị truyền hai lần có thể vẫn là cùng yêu cầu đánh giá. Một phiếu gửi bản mới có thể cần lần đánh giá mới. Một lần đánh giá trả kết quả không tự tạo một quyết định chấp thuận.

### 5.1. Tương quan không tự ngăn xử lý lặp

Giữ evaluationRequestId giúp nhận biết cùng một yêu cầu. Nó chưa tự bảo đảm mọi bên chỉ tạo tác động một lần.

Cần đặc tả cách nơi nhận xử lý cùng khóa, trạng thái chưa rõ và kết quả được xác nhận. Dấu vết ghi nhận hành vi thực tế để kiểm tra cơ chế đó; không thay cơ chế.

### 5.2. Không liên kết bằng giá trị dễ trùng

Số tiền không phải khóa phiếu. Hai phiếu 20 triệu có thể độc lập. Hai yêu cầu hoàn 200.000 đồng cũng có thể là hai yêu cầu thật sự khác nhau.

Ngược lại, cùng yêu cầu gửi lại vẫn cần liên kết dù thời điểm nhận khác. Dùng định danh nghiệp vụ và quan hệ giữa các lần truyền, không chỉ so tên người hoặc số tiền.

## 6. Ghi điều gì ở một lần đánh giá?

Một hồ sơ logic đề xuất:

| Nhóm | Nội dung cần rõ |
|---|---|
| Nhận biết | Phiếu, lần gửi, yêu cầu và lần đánh giá |
| Đầu vào | Giá trị có liên quan, đơn vị, kiểu và nguồn/snapshot |
| Kết quả kiểm tra | Số tiền, chứng từ và phiên bản áp dụng |
| Logic | Decision, model/version, tham chiếu nguồn quy tắc |
| Đường suy ra | Kết quả con, rule khớp và rule được policy trả khi có |
| Đầu ra quan sát | Giá trị, kiểu, trạng thái đánh giá và chẩn đoán |
| Thời gian | Yêu cầu, đánh giá, ghi nhận và các mốc cần đối chiếu |
| Nguồn thực hiện | Thành phần, môi trường hoặc người phù hợp |
| Quan hệ | Lần đánh giá trước, lần thử lại hoặc việc điều chỉnh |

Không phải mọi dữ liệu đều cần chép đầy đủ vào log. Có thể giữ snapshot hoặc tham chiếu đủ để truy lại theo thiết kế.

### 6.1. Snapshot và tham chiếu cần đủ để tái hiện

Nếu chỉ giữ đường dẫn đến “phiếu hiện tại”, dữ liệu sau sửa có thể khác dữ liệu đã dùng.

Một tham chiếu phù hợp phải tìm được đúng bản. Nếu dữ liệu tham chiếu bên ngoài cũng có thể đổi, cần biết bản hoặc trạng thái nào đã được sử dụng.

Mã băm có thể hỗ trợ đối chiếu nội dung khi thiết kế chọn cách đó. Nó không tự khôi phục giá trị đầu vào hoặc chứng minh nguồn có thẩm quyền. Chỉ có mã băm mà không còn dữ liệu có thể chưa đủ giải thích.

### 6.2. Mã rule không thay nguồn nghiệp vụ

Ghi “T02 khớp” giúp tìm phần logic. Nhưng T02 có thể bị viết sai dấu ngưỡng hoặc được gọi sai dữ liệu.

Cần giữ quan hệ đến nội dung và phiên bản, rồi đối chiếu với căn cứ. Không gọi một kết quả đúng chỉ vì tìm được tên rule.

### 6.3. Annotation không mặc nhiên là dữ liệu trả về

Chú thích trong mô hình có thể giải thích biên hoặc tham chiếu nguồn. Cần xác nhận công cụ có cung cấp thông tin rule/annotation cho nơi ghi nhận hay không.

Nếu cần một mã lý do có cấu trúc để phần mềm sử dụng, phải thiết kế hợp đồng rõ. Không buộc hệ thống phân tích câu văn chú thích để đoán kết quả.

## 7. Tách kết quả mô hình khỏi hành động sau đó

Bốn khái niệm nên được giữ riêng:

1. Cấp đúng theo căn cứ nghiệp vụ.
2. Cấp mô hình thực tế trả.
3. Cấp phân công đầu thực tế.
4. Người/vai trò thực tế quyết định.

Tên trường returnedRole chỉ nên diễn đạt điều mô hình đã trả, chưa tự chứng minh đúng.

Nếu mô hình trả GIAM_DOC nhưng phân công đến TRUONG_BO_PHAN, dấu vết giúp xác định sai lệch ở nơi dùng đầu ra. Nếu mô hình cũng trả sai, cần điều tra đầu vào, logic và phiên bản.

Một kết quả “đánh giá thành công” thường chỉ nói hoạt động đánh giá hoàn tất theo hợp đồng kỹ thuật. Cần lưu giá trị và chẩn đoán, không dùng chữ thành công thay kết quả nghiệp vụ.

### 7.1. Ghi ý định, kết quả và trạng thái chưa rõ

Việc chuẩn bị tạo phân công khác việc đã xác nhận tạo xong.

Cần phân biệt các sự kiện hoặc trạng thái tương ứng, chẳng hạn:

- Đã có yêu cầu phân công.
- Đã xác nhận công việc được tạo.
- Không tạo được và có bằng chứng.
- Chưa rõ kết quả sau gián đoạn.

Tên và cách tổ chức là lựa chọn thiết kế. Không ghi “đã tạo” trước khi có bằng chứng phù hợp.

Nếu tác động nghiệp vụ đã xảy ra nhưng ghi dấu vết bị gián đoạn, không tạo lại tác động chỉ để có một log mới. Cần tra cứu/đối soát theo định danh và thiết kế khôi phục phù hợp.

## 8. Ví dụ xuyên suốt: một phiếu có hai lần gửi

### 8.1. Lịch sử PC-20

Số tiền giữ nguyên **20.000.000 đồng**.

| Thời điểm | Phiên bản/sự kiện | Điều đã xảy ra |
|---|---|---|
| 09:00 | Lần gửi 1 | Người đề nghị gửi phiếu |
| 09:01 | Kiểm tra tiền bản 1 | Số tiền hợp lệ |
| 09:02 | Chứng từ bản 1 | Xác nhận thiếu |
| 09:03 | Hướng xử lý bản 1 | Yêu cầu bổ sung, chưa chọn cấp |
| 09:20 | Lần gửi 2 | Tiếp nhận bản bổ sung |
| 09:21 | Kiểm tra tiền bản 2 | Số tiền hợp lệ |
| 09:22 | Chứng từ bản 2 | Xác nhận đủ |
| 09:23 | EVAL-02 | Mô hình chọn cấp trả GIAM_DOC |
| 09:24 | ASSIGN-01 | Cơ chế phân công tạo việc cho trưởng bộ phận |
| 09:29 | ASSIGN-CORR-01 | Sửa sang giám đốc, giữ liên kết ASSIGN-01 |
| 09:44 | Bắt đầu | Giám đốc thực tế bắt đầu xem xét |
| 10:00 | Hoàn tất | Giám đốc hoàn tất quyết định về phiếu |

Trước 09:44 chưa ai thực tế bắt đầu công đoạn xem xét. Việc trưởng bộ phận phát hiện nhận sai không được coi là bắt đầu xét duyệt nội dung trong dữ kiện bài.

Bản 1 không có cấp giám đốc được tạo. Bản 2 chỉ được chọn sau đủ điều kiện. Vì vậy, không dùng bảng hiện tại “chứng từ đủ” để nói bản 1 đã luôn đủ.

### 8.2. Ví dụ dấu vết đánh giá bản 2

JSON sau là **cấu trúc ghi nhận đề xuất**, không phải bản ghi đã lấy từ một hệ thống:

```json
{
  "eventId": "TRACE-EVAL-02",
  "voucherId": "PC-20",
  "submissionVersion": 2,
  "evaluationRequestId": "REQ-02",
  "evaluationId": "EVAL-02",
  "decisionId": "D-TIER",
  "modelVersion": "TIER-1.0",
  "inputSnapshotRef": "SNAP-PC20-V2",
  "inputSummary": {
    "amountVnd": 20000000,
    "amountCheckStatus": "HOP_LE",
    "documentStatus": "DU",
    "documentSubmissionVersion": 2
  },
  "selectedRuleIds": ["T02"],
  "returnedRole": "GIAM_DOC",
  "evaluationStatus": "COMPLETED",
  "assignmentId": null
}
```

assignmentId chưa có trong sự kiện đánh giá vì phân công được tạo sau. Có thể liên kết qua sự kiện tiếp theo; không điền trước một tác động chưa xảy ra.

modelVersion là mã giả lập. Cần tìm đúng artifact và căn cứ tương ứng, không suy chỉ từ chuỗi tên bản.

### 8.3. Sự kiện phân công sai và sửa

Sự kiện 09:24 phải ghi cấp thực nhận là trưởng bộ phận, cùng EVAL-02 và returnedRole giám đốc nếu cần đối chiếu.

Sự kiện sửa 09:29 có thể gồm:

- Mã sự kiện sửa.
- assignmentId trước và quan hệ với phân công mới/điều chỉnh.
- Cấp trước, cấp sau.
- Người/vai trò hoặc thành phần sửa.
- Lý do và bằng chứng.
- Thời điểm có hiệu lực của thay đổi và thời điểm ghi nhận.

Cách lưu vật lý có thể khác. Điều cần giữ là tái hiện được lần đầu và lần sửa, không chỉ cấp hiện tại.

## 9. Dùng dấu vết để trả lời một yêu cầu hỗ trợ

Người dùng hỏi: “Phiếu 20 triệu của tôi vì sao từng đến trưởng bộ phận?”

Cách xử lý:

1. Tìm PC-20 và các lần gửi.
2. Xác định lần nào đã đủ điều kiện.
3. Tìm lần đánh giá và dữ liệu đã dùng.
4. Đối chiếu returnedRole với phân công đầu.
5. Lần theo sự kiện sửa và người thực tế xem xét.
6. Ghi phần đã xác định và phần cần điều tra thêm.

Câu trả lời theo dữ kiện:

> Bản bổ sung đã đủ điều kiện và mô hình trả giám đốc lúc 09:23. Lần phân công 09:24 tạo nhầm việc cho trưởng bộ phận; việc được sửa sang giám đốc lúc 09:29. Giám đốc bắt đầu xem xét lúc 09:44.

Câu trả lời chưa đủ để kết luận nguyên nhân kỹ thuật gốc của phân công sai. Cần thêm mapping, cấu hình hoặc thao tác tại ASSIGN-01.

Không trả lời “do hệ thống áp dụng ngưỡng dưới 20 triệu” khi dấu vết cho thấy mô hình đã trả đúng. Không chỉ nhìn trạng thái cuối GIAM_DOC rồi nói không có sai lệch.

### 9.1. Thông tin người dùng cần và dữ liệu điều tra khác nhau

Người dùng cần câu giải thích phù hợp, trạng thái và việc tiếp theo. Người điều tra có thể cần mã nội bộ, phiên bản và chẩn đoán.

Không đưa nguyên dữ liệu debug hoặc mọi hồ sơ của các bên vào màn hình hỗ trợ. Cần thiết kế góc nhìn phù hợp vai trò, trong khi vẫn giữ khả năng truy đến căn cứ.

Điều này không có nghĩa xóa phần khó hiểu khỏi lịch sử. Tách cách trình bày với nội dung cần giữ.

## 10. Phục vụ đối chiếu và kiểm toán bằng phạm vi rõ

Một hồ sơ đối chiếu nên nêu:

- Tiêu chí/căn cứ nào được dùng.
- Nhóm phiếu, kỳ và cách chọn.
- Nguồn nào đã được kiểm tra.
- Phiên bản dữ liệu và mô hình.
- Kết quả từng câu hỏi.
- Phần thiếu/mâu thuẫn.
- Hành động sau phát hiện.

Bốn kết luận hữu ích:

| Kết luận | Nghĩa |
|---|---|
| Đạt theo bằng chứng | Đủ căn cứ cho điều kiện áp dụng và hành vi phù hợp |
| Có sai lệch | Có bằng chứng trái quy tắc |
| Chưa đủ bằng chứng | Chưa xác định được điều kiện hoặc hành vi cần xét |
| Không áp dụng | Trường hợp chưa thuộc điều kiện đánh giá |

Không thấy log khác với không có hành vi. Nếu quy định ghi nhận đã xác nhận nhưng thiếu bản ghi, có thể kết luận khoảng trống ghi nhận trong phạm vi đó; chưa tự kết luận mọi bước nghiệp vụ đã bị bỏ.

Một hồ sơ có log đầy đủ về hành vi sai vẫn là sai. Khả năng truy vết tốt không bù điều kiện bị vi phạm.

### 10.1. Lần theo hai chiều

**Truy ngược:** từ quyết định/phiếu đến dữ liệu, model, rule và tác động.

**Truy xuôi:** từ một phiên bản/rule đến những lần đánh giá và phân công liên quan.

Truy xuôi giúp xác định phạm vi cần xem lại khi phát hiện một bản dùng sai dấu ngưỡng. Không tự suy mọi phiếu trong ngày đều dùng bản đó nếu chưa có liên kết.

### 10.2. Bằng chứng của sửa khác bằng chứng chưa từng sai

Với PC-20, việc đã sửa đúng lúc 09:29 chứng minh khôi phục phân công trong trường hợp này. Nó không chứng minh lần đầu đúng.

Báo cáo dùng cấp cuối để đánh giá lần đầu sẽ bỏ sai lệch. Cần giữ thời gian, vai trò và bản dữ liệu tại sự kiện liên quan.

## 11. Giữ tính toàn vẹn và khả năng dùng của dấu vết

### 11.1. Điều chỉnh có liên kết

Một cách thiết kế là ghi sự kiện điều chỉnh gắn với bản trước thay vì sửa âm thầm. Cần biết ai/nguồn nào điều chỉnh, lý do và nội dung thay đổi.

Nếu một dấu thời gian bị ghi sai, phải có căn cứ để sửa. Không điền một thời điểm thuận tiện nhằm làm chỉ số chờ đẹp hơn.

Sửa một bản ghi cục bộ cũng chưa thay đổi điều đã xảy ra bên ngoài. Cần phân biệt sửa dữ liệu, sửa phân công và sửa quyết định nghiệp vụ.

### 11.2. Quyền xem, quyền ghi và quản lý lưu trữ

Cần xác nhận trong thiết kế thực tế:

| Nội dung | Câu hỏi |
|---|---|
| Người xem | Ai cần xem dữ liệu nào để hỗ trợ hoặc đối chiếu? |
| Người tạo/điều chỉnh | Ai được ghi và cách phát hiện thay đổi là gì? |
| Nội dung | Có thể dùng mã/tham chiếu thay vì chép toàn bộ hồ sơ không? |
| Thời hạn và vòng đời | Giữ bao lâu theo căn cứ nào, xử lý khi hết vòng đời ra sao? |
| Truy xuất | Có thể tìm đúng phiên bản và liên kết khi cần không? |
| Khôi phục | Khi nguồn ghi nhận gián đoạn, cách tra cứu và bổ sung có căn cứ là gì? |

Không tự quy định số năm lưu hoặc quyền truy cập theo một luật chưa được nêu. Cũng không mặc định cần ghi mọi dữ liệu nhạy cảm vào log để “đủ kiểm toán”.

Thiết kế cần giữ thông tin liên quan và khả năng giải thích. Thu thập nhiều hơn nhưng không có định danh, phiên bản hoặc quyền phù hợp vẫn có thể không trả lời được câu hỏi.

### 11.3. Không gọi log là bất biến chỉ vì đặt tên như vậy

Cần biết cơ chế nào hạn chế sửa, ghi nhận điều chỉnh, kiểm tra đầy đủ và khôi phục. Lưu một tệp hoặc một bảng không tự tạo mọi thuộc tính đó.

Nếu một thành phần có thể sửa cả dữ liệu lẫn dấu vết mà không để lại bằng chứng, cần nhìn thấy giới hạn này trong thiết kế. Giải pháp cụ thể phải phù hợp tổ chức, không chỉ là một nhãn trên sơ đồ.

## 12. Thời điểm xảy ra, nhận và ghi nhận

Một sự kiện có thể có:

- occurredAt: thời điểm nghiệp vụ xảy ra theo nguồn có căn cứ.
- receivedAt: thời điểm hệ thống nhận.
- recordedAt: thời điểm lưu bản ghi.

Các tên là đề xuất. Nếu đồng nhất các mốc, cần có căn cứ thực tế.

Sự kiện nhận muộn không tự xảy ra muộn. Khi đối soát nhiều nguồn, cần biết múi giờ, nguồn thời gian và mức độ tin cậy để diễn giải thứ tự.

Nếu không có occurredAt đáng tin, ghi giới hạn. Không lấy recordedAt để thay rồi tuyên bố thời lượng nghiệp vụ chính xác.

Trong bộ PC-20, các mốc được cung cấp là mốc nghiệp vụ cùng hệ quy chiếu. Khi triển khai thật, cần đặc tả cách tạo chúng.

## 13. Kiểm tra độ đầy đủ của chuỗi ghi nhận

Các câu hỏi có thể dùng:

| Kiểm tra | Sai lệch cần phát hiện |
|---|---|
| Mỗi lần phân công nối được đánh giá/căn cứ phù hợp? | Có công việc nhưng không biết vì sao được tạo |
| Kết quả tiền và chứng từ cùng phiên bản? | Trộn bản cũ/mới |
| Mỗi sửa có liên kết về trước? | Mất lần đầu hoặc tạo lịch sử rời rạc |
| Đã bắt đầu có mốc thực tế? | Không tính được chờ |
| Kết quả mô hình và phân công có cùng vai trò? | Sai nơi sử dụng đầu ra |
| Quyết định nối được người/vai trò tại sự kiện? | Chỉ có tên vai trò hiện tại |
| Các lần truyền nối đúng yêu cầu? | Đếm lặp như nhiều giao dịch |
| Bản ghi thiếu có được báo riêng? | Âm thầm loại khỏi chỉ số |

Một chỉ số “tỷ lệ có log” quá chung khó hành động. Cần định nghĩa “đủ để trả lời câu hỏi nào” và báo số lượng thiếu theo từng thông tin.

Ví dụ, một phiếu đủ dữ liệu tính sai cấp nhưng thiếu mốc bắt đầu vẫn có thể vào mẫu số sai cấp, nhưng chưa tính được chờ. Không loại nó khỏi mọi phân tích vì thiếu một trường.

## 14. Ca độc lập: hoàn tiền có yêu cầu gửi trùng

### 14.1. Dữ kiện

- Đơn hàng 900.000 đồng.
- R1 hoàn 300.000 đồng.
- R2 hoàn 200.000 đồng.
- R2 được gửi trùng.
- Nguồn đối soát xác nhận mỗi yêu cầu đã thành công một lần.

Ca này độc lập với duyệt chi. Không áp dụng ngưỡng trưởng bộ phận/giám đốc cho hoàn tiền vì chưa có nguồn thẩm quyền của nghiệp vụ đó.

Dấu vết giả lập:

| Yêu cầu nghiệp vụ | Lần truyền | Kết quả biết tại thời điểm đó |
|---|---|---|
| R1 | T1 | Có xác nhận thành công |
| R2 | T2 | Hết thời gian chờ phản hồi, kết quả chưa rõ |
| R2 | T3 | Bản gửi lại liên kết cùng R2 |
| R2 | Đối soát | Xác nhận thành công một lần, có tham chiếu kết quả |

Timeout không tự chứng minh R2 thất bại. T3 không tự là R3. Dấu vết cần giữ việc đã truyền, trạng thái chưa rõ và nguồn xác nhận cuối.

### 14.2. Tính theo đơn vị nghiệp vụ

Sau xác nhận:

```text
Tổng đã hoàn = 300.000 + 200.000 = 500.000 đồng
Phần còn lại = 900.000 − 500.000 = 400.000 đồng
```

Không tính 700.000 đồng vì cộng R2 theo cả T2 và T3.

Nếu có ba dòng truyền, đó là thông tin giao tiếp. Số yêu cầu nghiệp vụ thành công được xác nhận là hai. Cần giữ requestId và tham chiếu kết quả để đối chiếu.

### 14.3. Bằng chứng không tự sửa tác động

Nếu sổ nội bộ ghi lặp, cần điều chỉnh theo bằng chứng và giữ lịch sử. Không gửi một giao dịch hoàn mới chỉ để làm các log trông khớp.

Nếu bên thực hiện và nội bộ mâu thuẫn, giữ trạng thái cần làm rõ và tra cứu nguồn phù hợp. Không chọn bản ghi thuận lợi rồi xóa bản còn lại.

Cơ chế ngăn tác động trùng cần hợp đồng thực thi. Dấu vết giúp kiểm tra và khôi phục, không tự bảo đảm thực hiện đúng một lần ở mọi bên.

## 15. Đo thời gian chờ và sai cấp từ dấu vết

Quy ước bài:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và chứng từ đủ tại lúc liên quan. Sửa cấp không xóa lỗi đầu. Phiếu chưa đủ điều kiện bị phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số 0 thì chưa xác định.

Phiếu chưa bắt đầu báo tuổi hàng đợi tại chốt, không gán chờ bằng 0. Đã bắt đầu nhưng thiếu mốc báo thiếu dữ liệu. Hoàn tất không thay mốc bắt đầu. Chuẩn bị/bổ sung ngoài hàng đợi cần đo riêng.

### 15.1. Khoảng chờ PC-20

```text
Tổng chờ trước xem xét = 09:44 − 09:24 = 20 phút

Trước sửa cấp = 09:29 − 09:24 = 5 phút
Sau sửa đến bắt đầu = 09:44 − 09:29 = 15 phút
```

Hai đoạn giúp phân tích tác động. Không dùng 09:29 làm lại mốc đầu rồi gọi 15 phút là toàn bộ chờ theo quy ước.

Khoảng bổ sung của bản 1 nằm trước phân công, không cộng vào 20 phút chờ duyệt. Thời điểm hoàn tất 10:00 có cả công đoạn xem xét, không thay 09:44.

### 15.2. Mẫu tổng hợp giả lập

Chốt 10:00, cùng ngày và giờ lịch. Các phiếu độc lập; dữ liệu điều kiện là tại lần phân công đầu.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp đầu | Phân công | Bắt đầu |
|---|---:|---|---|---|---|
| PC-19 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| PC-20 | 20.000.000 | Đủ sau bổ sung | Trưởng bộ phận | 09:24 | 09:44 |
| PC-25 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| PC-12 | 12.000.000 | Đủ | Trưởng bộ phận | 09:30 | Chưa bắt đầu |
| PC-21 | 21.000.000 | Đủ | Giám đốc | 09:35 | Đã bắt đầu, thiếu mốc |
| PC-X | 20.000.000 | Thiếu | Giám đốc | 09:40 | Chưa bắt đầu |

Có năm phiếu đủ điều kiện đã phân công; PC-20 sai lần đầu nên **20%**. PC-X là lỗi đầu vào riêng.

Ba khoảng chờ có đủ mốc là 10, 20, 30 phút, trung bình **20 phút**. PC-12 đang chờ tuổi **30 phút**; PC-21 thiếu mốc bắt đầu, không gán 0.

PC-20 chỉ là một phiếu dù có hai lần gửi. Bản 1 không được phân công, nên không đếm thêm một phiếu hoặc một phân công đầu để làm mẫu số lớn hơn.

Bài chưa có SLA, nên các số phút chưa là căn cứ kết luận vi phạm thời hạn.

## 16. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Thiết kế bộ dữ liệu dấu vết

Với quyết định chọn cấp:

1. Ghi các định danh cần để nối phiếu, lần gửi, đánh giá và phân công.
2. Nêu đầu vào/căn cứ cần giữ.
3. Phân biệt returnedRole và cấp phân công đầu.
4. Nêu những thời điểm cần để đo chờ.
5. Chọn thông tin có thể giữ bằng tham chiếu phiên bản thay vì chép mọi tài liệu.
6. Nêu phần quyền/lưu trữ cần được xác nhận, không tự đặt thời hạn.

### Bài 2. Tái hiện PC-20

Yêu cầu:

1. Vì sao bản 1 chưa có cấp?
2. Khi nào bản 2 đủ điều kiện?
3. Mô hình đã trả gì và phân công đã làm gì?
4. Lỗi được chứng minh nằm ở lớp nào, phần nguyên nhân nào còn cần xác minh?
5. Viết một câu giải thích hỗ trợ đúng dữ kiện.
6. Tính tổng chờ và hai đoạn trước/sau sửa.

### Bài 3. Đánh giá bằng chứng

Các ca độc lập:

- A: Chỉ có dòng “evaluation successful”, không có đầu ra hoặc dữ liệu.
- B: Có GIAM_DOC hiện tại nhưng thiếu cấp đầu.
- C: Có ảnh prototype hiển thị “chưa chọn cấp” khi chứng từ thiếu.
- D: Có sự kiện tạo phân công trước xác nhận chứng từ.
- E: Không thấy log bắt đầu, người dùng nói đã bắt đầu.
- F: Cùng requestId có hai lần truyền và một kết quả thành công được xác nhận.
- G: Chỉ có mã băm đầu vào, không truy được dữ liệu.
- H: Vai trò người quyết định hiện tại là giám đốc, không có vai trò tại sự kiện cũ.

Nêu điều có thể kết luận, giới hạn và bằng chứng cần thêm. Không coi thiếu dữ liệu là đạt hoặc sai một cách tự động.

### Bài 4. Giữ lịch sử khi sửa

Đề xuất ghi sự kiện sửa phân công PC-20:

1. Các trường cần có.
2. Liên kết bản trước/sau.
3. Lý do và nguồn.
4. Người/vai trò thực hiện.
5. Mốc thời gian.
6. Cách báo cáo lần đầu sau sửa.

Giải thích vì sao đổi vai trò trong bản ghi đầu thành giám đốc không thay được lịch sử thực tế.

### Bài 5. Phân biệt giao tiếp và nghiệp vụ hoàn tiền

Dùng R1/R2 ở mục 14:

1. Có bao nhiêu yêu cầu, bao nhiêu lần truyền được nêu?
2. Sau timeout biết điều gì và chưa biết gì?
3. Tính tổng hoàn và phần còn lại.
4. Nêu dữ liệu để không đếm T2/T3 thành hai khoản hoàn.
5. Viết điều kiện đóng vụ việc dựa trên bằng chứng.
6. Giải thích vì sao không áp dụng ngưỡng phiếu chi vào ca này.

### Bài 6. Kiểm tra báo cáo

Dùng mẫu ở mục 15.2:

1. Tính sai cấp và chờ trung bình.
2. Báo PC-12, PC-21 và PC-X riêng.
3. Nêu vì sao PC-21 vẫn thuộc mẫu số sai cấp.
4. Nêu sai lệch nếu chỉ dùng cấp cuối của PC-20.
5. Nếu gán PC-12 và PC-21 bằng 0, trung bình sai là bao nhiêu?
6. Nêu dữ liệu truy vết để phân tích theo phiên bản mô hình.

## 17. Tự đối chiếu

### Đối chiếu Bài 1

Cần mã phiếu, phiên bản/lần gửi, yêu cầu/lần đánh giá, lần truyền khi có, model/version và assignmentId/eventId.

Giữ số tiền và kết quả xác thực, chứng từ cùng bản, nguồn quy tắc, đầu ra quan sát và chẩn đoán. returnedRole là điều mô hình trả; phân công đầu là tác động thực tế.

Mốc vào hàng đợi và bắt đầu thực tế cần cho chờ, hoàn tất giữ riêng. Snapshot hoặc tham chiếu phải tìm được đúng dữ liệu lịch sử, không chỉ đường dẫn bản hiện tại.

Quyền xem/ghi, nội dung chi tiết và thời hạn lưu cần nguồn tổ chức. Không tự thêm một số năm hoặc yêu cầu ghi mọi tài liệu vào log.

### Đối chiếu Bài 2

Bản 1 có số tiền hợp lệ nhưng chứng từ thiếu nên phải bổ sung trước chọn cấp. Bản 2 có tiền hợp lệ 09:21 và chứng từ đủ 09:22; sau đó EVAL-02 trả GIAM_DOC lúc 09:23.

Phân công 09:24 đến trưởng bộ phận là sai so với đầu ra và căn cứ. Nguyên nhân cụ thể ở mapping, cấu hình hay thao tác chưa được chứng minh từ bảng.

Câu giải thích có thể như mục 9, phân biệt đánh giá đúng với phân công sai và mốc sửa. Không nói khoản chi đã được chấp thuận nếu chỉ đang giải thích nơi nhận.

Chờ tổng **20 phút**, gồm **5 phút trước sửa** và **15 phút sau sửa đến bắt đầu**. Giữ cả mốc đầu, không đặt lại sau sửa.

### Đối chiếu Bài 3

A chỉ hỗ trợ việc thành phần ghi nhận đánh giá hoàn tất theo nghĩa log đó; chưa biết kết quả đúng.

B chưa đủ tính sai cấp lần đầu. C là bằng chứng thiết kế/mô phỏng, chưa chứng minh phần thực thi không tạo cấp sớm.

D là bằng chứng sai thứ tự nếu các mốc, mã và phạm vi đã được xác nhận đúng. Cần giữ dữ liệu và nguồn để đối chiếu.

E là mâu thuẫn/khoảng trống cần xác minh, không tự coi chưa bắt đầu hoặc chờ bằng 0.

F có hai lần truyền cùng yêu cầu và một thành công xác nhận; không tự đếm hai giao dịch. Cần tham chiếu và nội dung phù hợp để kiểm tra liên kết.

G chưa đủ tái hiện nội dung đầu vào. H chưa đủ thẩm quyền tại sự kiện quá khứ. Cả hai cần nguồn bổ sung hoặc kết luận giới hạn.

### Đối chiếu Bài 4

Sự kiện sửa giữ phân công trước, vai trò trước/sau, thời điểm, người/thành phần thực hiện, lý do và bằng chứng liên quan.

Báo cáo lần đầu vẫn thấy trưởng bộ phận ở 09:24, còn trạng thái hiện tại sau sửa là giám đốc. Không đánh đồng hai góc nhìn.

Đổi ngầm bản ghi đầu thành giám đốc làm mất sai lệch, không thay điều đã xảy ra. Nếu dữ liệu gốc bị ghi sai thật, cần sự kiện điều chỉnh có căn cứ, không giả định mọi sửa là sửa lịch sử hợp lệ.

### Đối chiếu Bài 5

Có hai yêu cầu nghiệp vụ R1/R2 và ba lần truyền được nêu T1/T2/T3. Timeout chỉ biết chưa nhận kết quả trong thời gian chờ, chưa biết R2 thất bại.

Sau xác nhận mỗi yêu cầu thành công một lần: **500.000 đồng đã hoàn**, **400.000 đồng còn lại**.

Giữ orderId, requestId, transmissionId, số tiền, tham chiếu kết quả và trạng thái/nguồn xác nhận. Đóng vụ việc khi kết quả được liên kết đúng, bản ghi nghiệp vụ nhất quán và các lần truyền truy được, không chỉ khi có một thông báo “thành công”.

Ca hoàn tiền có quy tắc riêng chưa được cung cấp về thẩm quyền. Cùng có số tiền không cho phép tự dùng ngưỡng phiếu chi.

### Đối chiếu Bài 6

Năm phiếu đủ điều kiện, PC-20 sai đầu:

```text
Tỷ lệ sai cấp = 1 / 5 × 100% = 20%
```

Ba khoảng chờ 10, 20, 30 phút cho trung bình **20 phút**.

PC-12 đang chờ tuổi **30 phút**; PC-21 đã bắt đầu thiếu mốc; PC-X là lỗi phân công trên đầu vào thiếu chứng từ.

PC-21 đủ dữ liệu điều kiện/cấp để tính sai cấp dù thiếu trường dùng cho chờ. Không loại nó khỏi mọi chỉ số.

Chỉ dùng cấp cuối PC-20 có thể cho sai cấp 0%, che lỗi đầu. Gán hai khoảng chưa tính được bằng 0 sẽ cho:

```text
(10 + 20 + 30 + 0 + 0) / 5 = 12 phút
```

Đó là số thấp giả, không phải cải thiện.

Để phân tích theo mô hình, cần evaluationId, phiên bản phiếu, model/version, artifact thực dùng, đầu ra và phân công được liên kết. Không gán phiên bản theo ngày xem báo cáo.

## 18. Hoàn thiện thiết kế ghi nhận

Một dấu vết hữu ích cho phép đi từ câu hỏi hỗ trợ đến chuỗi bằng chứng: dữ liệu nào, logic nào, kết quả gì và hành động nào đã xảy ra. Nó cũng giữ rõ phần chưa biết để không tạo một lời giải thích sai nhưng có vẻ đầy đủ.

Khi thay đổi, kiểm tra các định danh, trường, nguồn thời gian, lịch sử và khả năng truy xuất còn tương thích. Có thể trình bày ngắn gọn cho người dùng trong khi giữ nguồn chi tiết cho người có trách nhiệm đối chiếu.

Ghi nhận tốt không chỉ là có nhiều log. Nó là khả năng tái hiện đúng đơn vị nghiệp vụ, đúng phiên bản và đúng thời điểm, phục vụ xử lý vấn đề mà không xóa sai lệch hoặc suy diễn quá bằng chứng.
