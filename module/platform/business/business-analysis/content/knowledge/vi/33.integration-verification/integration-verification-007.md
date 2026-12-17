# Khi API báo thành công nhưng giao dịch chưa hoàn tất

## 1. Mục tiêu của bài học

Một màn hình báo “Gửi thành công” sau phản hồi API, nhưng tác vụ duyệt chưa xuất hiện. Một yêu cầu hoàn tiền được tiếp nhận, nhưng giao dịch tiền còn đang xử lý. Một webhook được trả mã thành công, nhưng trạng thái giao hàng chưa được cập nhật. Những tình huống này có thể là hành vi bất đồng bộ đúng hợp đồng, dữ liệu hiển thị chậm, lỗi thực thi hoặc lời hứa thành công không đúng nghĩa. Không thể phân loại chỉ từ một mã 2xx.

Trong kiểm chứng tích hợp, BA cần làm rõ **thành công của việc gì, theo hợp đồng nào, ở thời điểm nào và có bằng chứng gì về kết quả**. Từ đó mới xác định cần chờ, tra cứu, bổ sung dữ liệu, xử lý lỗi hay khắc phục tác động đã tạo.

Sau bài này, người học có thể:

- Phân biệt phản hồi API, tiếp nhận xử lý, kết quả một bước và hoàn tất giao dịch nghiệp vụ.
- Đặc tả trạng thái/kết quả và tiêu chí hoàn tất có nguồn, không dựa vào một cờ success mơ hồ.
- Điều tra từ ý định tới tác động ở các hệ thống, giữ đúng phần chưa biết.
- Thiết kế cách theo dõi kết quả qua tra cứu, thông báo và đối soát; kiểm soát gửi lại để không thêm tác động ngoài ý định.
- Áp dụng thứ tự tiền → chứng từ → cấp duyệt, đo chờ/sai cấp và đối chiếu các ca hoàn tiền, API giao hàng độc lập.
- Chuyển vấn đề thành yêu cầu, ca kiểm chứng và thông tin hiển thị có thể đánh giá được.

Tất cả tên hệ thống, mã, mốc, schema, trạng thái và cách tổ chức bổ sung dưới đây đều là **giả lập hoặc đề xuất**, không mô tả năng lực đã có của một tổ chức. Các quy tắc/dữ kiện nguồn được ghi trực tiếp trong từng ca. Các ca độc lập không cộng dữ liệu hoặc dùng thay tiêu chí của nhau.

## 2. “Thành công” cần có phạm vi

### 2.1. Năm lớp thường bị gộp

| Lớp câu hỏi | Ví dụ xác nhận | Chưa tự chứng minh |
|---|---|---|
| Lời gọi API | bên gọi nhận phản hồi của thao tác theo hợp đồng | toàn bộ chuỗi nghiệp vụ đã xong |
| Tiếp nhận xử lý | yêu cầu có mã, được nhận để xử lý tiếp | điều kiện nghiệp vụ đã đạt hoặc tác vụ đã tạo |
| Kết quả bước | kiểm tra tiền xong, nguồn đã xác minh chứng từ hoặc tác vụ đã ghi | các bước khác cũng đạt |
| Tác động tại nơi thực thi | giao dịch tiền/tác vụ/trạng thái nguồn được ghi theo đúng ý định | mọi bản sao và thông báo đều đã cập nhật |
| Kết quả nghiệp vụ trong phạm vi | các điều kiện hoàn tất được định nghĩa đã đạt | phạm vi ngoài hợp đồng hoặc giá trị sau thay đổi đã được chứng minh |

Các lớp không bắt buộc là năm dịch vụ hoặc năm trạng thái trong một sản phẩm. Chúng là các câu hỏi để tránh gộp những bằng chứng khác nhau. Một API thực sự có thể trả kết quả cuối đồng bộ nếu hợp đồng và thực thi đáp ứng; một API khác chỉ xác nhận tiếp nhận. Phải đọc đúng thao tác được gọi.

Ví dụ: “tác vụ chờ đã được tạo ở giám đốc” có thể là hoàn tất bước định tuyến, nhưng chưa là “phiếu đã được giám đốc duyệt”. “Đã nhận yêu cầu hoàn tiền” chưa là “tiền đã hoàn”. Ngược lại, nguồn tiền đã hoàn nhưng dashboard chưa cập nhật không đồng nghĩa chưa có tác động tiền.

### 2.2. Đọc mã HTTP cùng nghĩa thao tác

HTTP 200 biểu thị yêu cầu đã thành công, với ý nghĩa nội dung phụ thuộc phương thức; 201 biểu thị tạo tài nguyên; 202 biểu thị đã chấp nhận xử lý nhưng xử lý chưa hoàn tất. Đây là các ý nghĩa khác nhau, không thể gom thành “giao dịch nghiệp vụ đã xong”. Xem [RFC 9110, các mục 15.3.1–15.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.1).

Ứng dụng giả lập trong bài:

| Phản hồi quan sát | Cách đọc phù hợp |
|---|---|
| POST được trả 202 và mã operation | đã được chấp nhận xử lý; tiếp tục theo cơ chế kết quả đã định nghĩa |
| GET trạng thái trả 200, body PROCESSING | việc đọc trạng thái thành công; operation vẫn đang xử lý |
| tạo hồ sơ trả 201 | hồ sơ được tạo theo hợp đồng; chưa suy ra tác vụ/duyệt đã xong |
| 200 kèm success: true nhưng không có nghĩa trường | thiếu căn cứ để diễn giải kết quả nghiệp vụ; cần hợp đồng/nguồn |
| body tuyên bố đã hoàn tất nhưng tác động bắt buộc không có | có mâu thuẫn cần điều tra, không tự coi là bất đồng bộ bình thường |

Đừng đổi nghĩa 200 thành “chỉ mới nhận” trong mọi API. Nếu hợp đồng của thao tác hứa trả kết quả cuối đã ghi, phải kiểm chứng đúng lời hứa đó. Cũng đừng coi 202 là cam kết chắc sẽ thành công về sau. Một thao tác bất đồng bộ vẫn có thể kết thúc với lỗi hoặc một kết quả nghiệp vụ khác theo hợp đồng.

Mã giao thức, trường success và thông báo người dùng cần được định nghĩa riêng rồi đối chiếu nhất quán. Nếu một hệ thống dùng 200 với kết quả nghiệp vụ chưa đạt trong body, cần hiểu hợp đồng thực tế và giới hạn tích hợp; không để client chỉ nhìn 2xx rồi báo đã duyệt. Việc sửa hợp đồng/mã phản hồi phải xét các bên đang dùng, không tự thay cả API chỉ bằng đổi nhãn UI.

### 2.3. Phân biệt trạng thái thật với hiểu biết của bên quan sát

| Dữ kiện giả lập | Trạng thái có thể biết | Điều chưa được suy |
|---|---|---|
| hệ thống tác vụ đã ghi T1, phản hồi bị mất | bên tác vụ biết T1 tồn tại | bên phiếu biết đã tạo hoặc biết thất bại |
| chỉ biết bên gửi timeout | bên gửi chưa xác nhận kết quả | bên nhận chưa thực hiện |
| bản sao trạng thái còn cũ | bản sao chưa phản ánh kết quả mới theo nguồn khác | tác động thật chưa có |
| có bằng chứng nguồn xác nhận thất bại không tạo tác động | kết quả đó trong phạm vi/phiên bản được xác nhận | mọi lần gọi/ý định khác cũng thất bại |

“Chưa biết kết quả” là trạng thái hiểu biết, không luôn là trạng thái xử lý thực của operation. Nếu cần hiển thị UNKNOWN, diễn đạt rõ: bên nào chưa xác nhận, dữ liệu cập nhật tới đâu, bước tiếp theo là gì. Không chuyển hồ sơ thật từ đã hoàn tất thành thất bại chỉ vì một bên không nhận được thông báo.

## 3. Định nghĩa hoàn tất trước khi tìm nguyên nhân

### 3.1. Thẻ kết quả nghiệp vụ

Với mỗi thao tác, lập thẻ **đề xuất**:

| Mục | Câu hỏi cần trả lời |
|---|---|
| Ý định | người/hệ thống muốn đạt kết quả gì? |
| Phạm vi thao tác | tiếp nhận, đánh giá điều kiện, tạo tác vụ hay hoàn tất toàn giao dịch? |
| Tiền điều kiện | dữ kiện/quyền/nguồn nào phải có trước? |
| Kết quả có thể có | thành công theo phạm vi, trả bổ sung, từ chối, lỗi, chờ hoặc chưa biết? |
| Điều kiện hoàn tất | điều gì phải được ghi/xác nhận, ở nguồn nào? |
| Tác động không được lặp | tác vụ, tiền, trạng thái hay thông báo nào? |
| Nhận biết | mã nào liên kết các lần gọi, operation và tác động? |
| Sau phản hồi đầu | tra ở đâu, nhận thông báo gì, đối soát khi nào? |
| Hết thời gian chờ | chuyển trạng thái/việc xử lý nào; đã chắc thất bại hay chỉ cần điều tra? |
| Trách nhiệm | bên nào vận hành/đối soát/khắc phục trong phạm vi đã giao? |

Không cần chờ mọi tài liệu hoàn hảo mới sửa được nhãn sai rõ trong quyền. Tuy nhiên không được điền một điều kiện nguồn/khả năng chưa xác nhận như sự thật để tuyên bố hoàn tất.

### 3.2. Tiêu chí phải gắn với đúng kết quả

Ví dụ giả lập cho **bước chuẩn bị phiếu**:

- Nếu tiền không hợp lệ: kết quả kiểm tra tiền rõ; không chọn cấp/tạo tác vụ cấp. Cách báo sửa là chi tiết cần đặc tả.
- Nếu tiền hợp lệ nhưng MISSING đã xác nhận: trả bổ sung trước cấp, giữ lý do/dữ kiện; không có tác vụ duyệt từ lần tiếp nhận đó.
- Nếu tiền hợp lệ và FULL đã xác minh: chọn cấp theo ngưỡng, tác vụ thực ở cấp đó đã được ghi/liên kết; mới được kết luận định tuyến hoàn tất.
- Nếu chưa xác định đủ chứng từ hoặc chưa xác nhận tạo tác vụ: chưa đạt tiêu chí định tuyến hoàn tất; giữ cơ chế xác minh/tra cứu được chốt.

Một operation “đánh giá và chuẩn bị phiếu” có thể kết thúc bằng kết quả trả bổ sung hoặc định tuyến, nếu hợp đồng định nghĩa như vậy. Khi đó FINISHED phải đi cùng outcome; không dùng một cờ hoàn tất chung làm UI báo mọi phiếu “đã duyệt”. Nếu operation chỉ có mục tiêu “tạo tác vụ cho phiếu đủ điều kiện”, điều kiện hoàn tất phải theo đúng mục tiêu đó, không tự mượn nghĩa của operation khác.

Tiêu chí phải chỉ nguồn đáng tin và phần trạng thái thực cần đối chiếu. Không lấy việc API tự trả COMPLETED làm bằng chứng duy nhất rằng điều kiện COMPLETED đã đúng; nếu đang kiểm chứng lỗi báo hoàn tất sai, cần quan sát tác động bắt buộc ở nơi thực thi.

## 4. Ví dụ trung tâm: API tiếp nhận phiếu và định tuyến về sau

### 4.1. Dữ kiện và thứ tự bắt buộc

Quy tắc nguồn của bài:

1. Số tiền trước tiên phải là **số nguyên dương**, đơn vị đồng.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung **trước khi chọn cấp**.
3. Tiền hợp lệ và đủ chứng từ: dưới 20000000 trưởng bộ phận; từ 20000000 giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp; mốc/tập đo cụ thể cần được xác nhận.

FULL ở đây là đã được xác minh đủ chứng từ. Upload thành công hoặc hasAttachment không tự là FULL. UNKNOWN/lỗi nguồn không tự là thiếu đã xác nhận hoặc đủ. Hướng chờ xác minh cho UNKNOWN là **đề xuất cần chốt**, không phải cấp duyệt bổ sung của nguồn.

Tình huống giả lập: phiếu P17 có số tiền 20000000, ý định I17. API đã kiểm tra tiền hợp lệ rồi tiếp nhận operation O17. Nguồn sau đó xác nhận FULL cho đúng bộ chứng từ/phiên bản. Kết quả đúng ở bước định tuyến là tác vụ tại giám đốc; chưa là người đó đã duyệt.

### 4.2. Một dòng thời gian có các mức thành công khác nhau

Mọi mốc dưới đây giả lập, cùng ngày/múi giờ:

| Mốc | Bằng chứng đang có | Kết luận được |
|---|---|---|
| 08:00 | API trả 202, O17 đã được tiếp nhận theo hợp đồng | yêu cầu được nhận để xử lý tiếp |
| 08:02 | nguồn xác nhận FULL, đúng bộ/bản | điều kiện chứng từ đạt ở phạm vi xác nhận |
| 08:05 | GET O17 trả 200, outcome chưa có, đang chờ kết quả tác vụ | đọc trạng thái được; chưa xác nhận định tuyến hoàn tất |
| 08:10 | hệ thống tác vụ ghi T17 tại giám đốc, vào hàng đợi; nối I17/P17 | định tuyến hoàn tất nếu các điều kiện hợp đồng tương ứng đã đạt |
| 08:40 | người duyệt bắt đầu xử lý T17 | chờ tại cấp đã kết thúc; chưa suy ra đã chấp thuận |

Nếu UI báo “Đã duyệt” lúc 08:00 hoặc 08:10 thì vượt bằng chứng. Nếu dashboard chưa phản ánh T17 lúc 08:11 nhưng nguồn tác vụ đáng tin xác nhận T17 ở 08:10, cần xem độ trễ/luồng cập nhật; không tự tạo T18 vì màn hình còn trống.

Giữ thời gian nghiệp vụ nguồn và thời gian bản sao/notification cập nhật. Chúng phục vụ câu hỏi khác nhau. Không đổi mốc vào hàng đợi thành lúc UI biết để che độ trễ hoặc tính sai chờ.

### 4.3. Sơ đồ minh họa tiếp nhận và kết quả sau

Đây là phương án giả lập: việc tiếp nhận được ghi trước khi phản hồi, có cơ chế chuyển việc bền vững theo hợp đồng, và có API tra O17. Những cơ chế đó cần thiết kế/kiểm chứng; tên mũi tên không tự bảo đảm chúng.

```mermaid
sequenceDiagram
    participant C as Bên gọi
    participant A as API tiếp nhận và trạng thái
    participant J as Xử lý chuẩn bị phiếu
    participant D as Nguồn chứng từ
    participant W as Hệ thống tác vụ duyệt
    C->>A: Gửi I17, P17, tiền và bộ chứng từ
    A->>A: Kiểm tra tiền là số nguyên dương
    A->>A: Ghi tiếp nhận O17 và nghĩa vụ xử lý theo thiết kế
    A-->>C: 202, O17, trạng thái tiếp nhận
    A-)J: Chuyển xử lý cùng I17 và O17
    J->>D: Tra xác minh đúng bộ chứng từ và phiên bản
    D-->>J: FULL đã xác nhận
    J->>J: 20000000 đủ điều kiện, chọn giám đốc
    C->>A: Tra O17
    A-->>C: 200, đang xử lý, chưa có kết quả cuối
    J->>W: Tạo hoặc tra tác vụ cho cùng ý định
    W->>W: Ghi T17 tại giám đốc và mốc hàng đợi
    W-->>J: T17 và cấp, trạng thái thực
    J->>A: Liên kết kết quả định tuyến O17 với T17
    C->>A: Tra O17 theo cơ chế đã chốt
    A-->>C: 200, bước chuẩn bị xong, outcome ROUTED, đang chờ duyệt
```

Hình chọn ca tiền hợp lệ/FULL. Các ca tiền sai, MISSING và UNKNOWN phải có đường xử lý riêng theo thứ tự nguồn; không dùng việc API trả 202 làm lý do bỏ điều kiện trước cấp. Với tiền sai rõ ở tiếp nhận, thiết kế đề xuất trả lỗi dữ liệu trước nhận xử lý tiếp; mã cụ thể thuộc hợp đồng, chưa được đề bài ấn định.

Trường hợp đã ghi T17 nhưng mất phản hồi về J khác với hình có phản hồi xác định. Khi đó J/A có thể chưa biết kết quả; phải tra/đối soát theo I17 và hợp đồng không thêm tác động, thay vì mặc định chưa tạo. Không giả định A, J và W cùng một transaction cơ sở dữ liệu.

### 4.4. Không coi mọi 2xx là cùng một ca đạt

| Ca giả lập | Expected nghiệp vụ | 2xx chưa đủ vì |
|---|---|---|
| tiền 0, thiếu chứng từ | xử lý tiền không hợp lệ trước; không chọn cấp | vẫn có thể có API phản hồi nhưng thứ tự/điều kiện sai |
| 12000000, MISSING | trả bổ sung, chưa chọn cấp | tiếp nhận được không cho quyền tạo tác vụ |
| 19999999, FULL | trưởng bộ phận | cần cấp thực/tác vụ, không chỉ mã thành công |
| 20000000, FULL | giám đốc | expected trưởng bộ phận cũng có thể tạo báo PASS sai |
| 12000000, chỉ biết có tệp | chưa đủ căn cứ chọn cấp; xác minh theo cơ chế được chốt | upload không chứng minh đầy đủ |
| cùng I17/nội dung gửi lại | không thêm tác vụ ngoài hợp đồng; nối lại kết quả | nhiều phản hồi thành công vẫn có thể che hai tác vụ |

Nếu ca tại 20 triệu/FULL có expected trưởng bộ phận và actual cũng vậy, phải sửa expected theo nguồn, giữ run cũ và xử lý thực thi. Không đổi ngưỡng hoặc nói “API thành công nên đúng”.

## 5. Đặc tả kết quả theo dõi được

### 5.1. Phản hồi đầu cần nói rõ đã cam kết điều gì

Không phải mọi API cần schema dưới đây; đây là mẫu **đề xuất** cho phương án chuẩn bị phiếu bất đồng bộ. Trạng thái, mã, đường dẫn và trường phải được xác nhận theo hệ thống thật trước sử dụng.

```json
{
  "operationId": "O17",
  "intentId": "I17",
  "caseId": "P17",
  "operationType": "PREPARE_SUBMISSION",
  "operationStatus": "ACCEPTED",
  "outcome": null,
  "businessStatus": "RECEIVED",
  "result": null,
  "statusReference": "/operations/O17"
}
```

Cần định nghĩa ACCEPTED xác nhận gì: đã có bản ghi bền, đã có nghĩa vụ chuyển xử lý theo thiết kế hay chỉ mới nhận ở bộ nhớ? Nếu một phản hồi hứa tiếp nhận bền vững, phải có cơ chế và bằng chứng đáp ứng, kể cả khi lỗi ngay sau phản hồi. Không đặt thêm trường rồi coi khoảng trống thực thi đã được sửa.

operationId dùng theo dõi lần xử lý; intentId nối các lần gửi lại cùng ý định theo hợp đồng; caseId là hồ sơ. Mã lần gọi/trace phục vụ điều tra có thể khác qua từng lần truyền. Mã tác vụ/giao dịch ở đích là tác động thực. Một mã trace không tự là khóa chống tác động lặp.

### 5.2. Kết quả cuối của một bước không phải kết quả cuối của mọi việc

Sau khi các điều kiện định tuyến của ví dụ đã được xác nhận, kết quả giả lập có thể là:

```json
{
  "operationId": "O17",
  "operationType": "PREPARE_SUBMISSION",
  "operationStatus": "FINISHED",
  "outcome": "ROUTED",
  "businessStatus": "AWAITING_APPROVAL",
  "result": {
    "taskId": "T17",
    "actualApprovalLevel": "DIRECTOR"
  }
}
```

FINISHED ở mẫu này có nghĩa **bước chuẩn bị đã kết thúc theo outcome**, không có nghĩa phiếu được chấp thuận. Nếu outcome là RETURNED_FOR_DOCUMENTS, cần dữ kiện/lý do để bổ sung và không có tác vụ duyệt của lần định tuyến đó. Nếu source/chuyển tác vụ còn chưa xác định, không tự phát FINISHED/ROUTED.

Một operation chỉ kết thúc thành công nếu các điều kiện đã định nghĩa cho outcome đạt. Nếu hợp đồng hứa ROUTED kèm taskId tồn tại đúng cấp nhưng đích xác nhận không có tác vụ, đó là mâu thuẫn cần xử lý; không giải thích bằng cách hạ nghĩa ROUTED sau khi đã trả cho client.

Thông tin nội bộ cần cho đối soát có thể nằm ở log/tài nguyên quản trị phù hợp; thông tin người dùng chỉ cần trạng thái, kết quả và việc tiếp theo có ích. Không đưa toàn bộ trace/kỹ thuật vào giao diện chỉ vì chúng xuất hiện trong bài học.

### 5.3. Tra cứu, thông báo và đối soát bổ sung nhau

Mẫu [Asynchronous Request-Reply của Microsoft](https://learn.microsoft.com/en-us/azure/architecture/patterns/asynchronous-request-reply) minh họa tiếp nhận rồi tra tài nguyên trạng thái; một lần đọc trả HTTP 200 vẫn có thể báo công việc đang chạy. Đây là một phương án thiết kế, không phải quy định rằng mọi API phải có cùng đường dẫn/header hoặc trạng thái.

| Cơ chế | Câu hỏi nó giúp trả lời | Việc vẫn phải làm rõ |
|---|---|---|
| Tra cứu/polling | operation đang ở trạng thái nào theo nguồn cung cấp? | nhịp/dừng/hết hạn, độ mới dữ liệu, mã không thấy nghĩa gì |
| Callback/webhook | kết quả mới được gửi cho bên nhận nào? | định danh/nguồn, trùng/sai thứ tự, gửi lại, mất thông báo |
| Đối soát | tập kỳ vọng và kết quả thực giữa các bên có lệch? | khóa, thời điểm cắt, nguồn, trách nhiệm và hành động trong quyền |
| Tra cứu tác động ở đích | tác vụ/giao dịch thực tồn tại với trạng thái nào? | liên kết ý định, phạm vi/phiên bản và quyền xem/khắc phục |

Có callback không đồng nghĩa không cần cách biết kết quả nếu callback thất lạc. Có polling không đồng nghĩa đọc được mọi tác động ngay. Đối soát không tự là quyền phát lại tiền/tác vụ. Chọn cơ chế theo câu hỏi và khả năng các bên, không buộc có mọi kênh trong mọi hệ thống.

Đóng màn hình hoặc client ngừng polling không tự hủy operation đã nhận. Hết thời gian chờ của client không tự là thất bại/cancel ở đích. Nếu có hủy, cần phân biệt yêu cầu hủy được nhận với hủy đã thực hiện, trạng thái/tác động đã có và việc không thể đảo ngược; chi tiết này là hợp đồng riêng.

## 6. Điều tra từ ý định tới tác động

### 6.1. Bắt đầu bằng điều quan sát được

Thay câu “API thành công nhưng lỗi giao dịch” bằng phát biểu có thể đối chiếu, chẳng hạn **giả lập**:

> Lần gọi C17 nhận 202 với O17 lúc 08:00. Lúc 08:05, API trạng thái O17 trả 200/PROCESSING. UI hiển thị Đã duyệt, nhưng chưa có bằng chứng quyết định duyệt. Cần xác định kết quả định tuyến và sửa nghĩa hiển thị theo hợp đồng.

Phát biểu này chưa tự kết luận worker chết, mất hàng đợi hoặc mất giao dịch. Nó cho biết gì đã thấy, thiếu gì và phần mâu thuẫn nào cần xử lý.

Với hoàn tiền, ghi rõ mã đơn/ý định/giao dịch nguồn và trạng thái, không chỉ “khách chưa thấy tiền”. Với giao hàng, ghi mã vận đơn/mã sự kiện và nhận/áp dụng ở đích, không chỉ “webhook trả OK”. Dữ liệu nhạy cảm không cần cho kết luận có thể được che ở bằng chứng chia sẻ theo cơ chế của tổ chức.

### 6.2. Lập chuỗi bằng chứng

| Bước điều tra | Câu hỏi cần giải quyết | Không nên làm |
|---|---|---|
| Chốt nghĩa hợp đồng | thao tác thành công ở phạm vi nào, chuẩn/phiên bản nào? | giải thích lại success sau sự cố cho hợp actual |
| Xác định đúng ý định | hồ sơ, nội dung, ý định, operation, lần gọi và tác động liên kết thế nào? | gộp hai ý định chỉ vì cùng tiền hoặc cùng người |
| Dựng dòng thời gian | sự kiện nguồn nào xảy ra, bản nào biết khi nào? | sắp theo thời gian log không đồng bộ rồi coi chắc thứ tự nghiệp vụ |
| Tra nơi tác động | tác vụ/giao dịch/trạng thái thực và lịch sử là gì? | chỉ xem phía gửi hoặc một bản sao cũ |
| Phân loại chênh lệch | đang xử lý, dữ liệu chậm, lỗi, chưa biết hay lời hứa sai? | gọi mọi chờ là thất bại hoặc mọi 2xx là đạt |
| Chọn hành động | chờ/tra/đối soát/sửa/bổ sung/khắc phục theo trạng thái và quyền | tạo mới hoặc replay để “thử xem” |
| Kiểm chứng sau xử lý | kết quả đúng, không tác động lặp, liên kết và hiển thị đã khớp? | chỉ đóng vì thông báo lỗi đã biến mất |

Mỗi bằng chứng cần biết nguồn, phạm vi, thời điểm cập nhật/cắt dữ liệu và giới hạn. Một truy vấn không thấy bản ghi có thể do sai khóa, bản sao chậm, chưa commit, quyền xem hoặc thực sự chưa có; chưa đủ chọn một nguyên nhân nếu chưa đối chiếu.

Nếu hệ thống không có liên kết operation → task, đó là khoảng trống quan sát/đặc tả cần làm rõ. Không tự nối các bản ghi gần giờ nhau hoặc cùng tiền rồi gọi là cùng giao dịch. Có thể xác minh qua nguồn bổ sung đáng tin, nhưng phải ghi căn cứ và phần còn chưa biết.

### 6.3. Phân loại chênh lệch trước khi chọn cách xử lý

| Tình huống giả lập | Nhận định phù hợp | Hướng tiếp theo |
|---|---|---|
| 202, worker còn chạy đúng trạng thái | chưa hoàn tất là phù hợp phạm vi tiếp nhận | theo dõi theo cơ chế; báo đúng trạng thái |
| nguồn tác vụ có T17, bản sao UI chưa có | chênh lệch hiểu biết/độ mới, không tự là mất tác vụ | xác minh luồng cập nhật và thời hạn phù hợp |
| hợp đồng hứa ROUTED, nguồn xác nhận chưa có tác vụ trong phạm vi bảo đảm | mâu thuẫn kết quả với lời hứa | giữ bằng chứng, sửa/khắc phục, xét phần ảnh hưởng |
| tiền sai hoặc MISSING mà vẫn có tác vụ | vi phạm thứ tự/điều kiện nghiệp vụ | xử lý lỗi và tác động trong quyền; không chờ để điều kiện tự thành đúng |
| nguồn xác nhận lỗi trước tác động và hợp đồng cho thử lại | có căn cứ xử lý theo loại lỗi | thực hiện retry an toàn trong phạm vi hợp đồng |
| timeout hoặc nguồn chưa xác nhận được | kết quả chưa biết | tra/đối soát; không tự tạo ý định mới |
| tác động đã tạo, thông báo lỗi | lỗi bước thông báo, không tự là lỗi tạo tác động | xử lý phần thông báo theo trạng thái thật |

“Nhất quán cuối cùng” không nên là lời giải thích trống. Cần biết dữ liệu nào sẽ hội tụ từ nguồn nào, cơ chế nào chuyển, độ mới/điều kiện theo dõi và ai nhận khi không tiến triển. Thời gian chờ cho phép chưa có thì ghi câu hỏi; không đặt một số tùy ý thành cam kết của bài.

Quá mốc theo dõi có thể là điều kiện cảnh báo/đối soát, không tự chứng minh không có tác động. Một operation có cờ FAILED cũng cần định nghĩa: thất bại trước tác động, thất bại một bước sau tác động hay kết quả thật chưa được xác nhận? Không dùng một nhãn lỗi chung để quyết định hoàn lại/gửi mới.

### 6.4. Giữ trách nhiệm xuyên ranh giới

Phân công giả lập: BA làm rõ nghĩa và liên kết; chủ nghiệp vụ xác nhận kết quả/ngoại lệ; đội API xác nhận hợp đồng và tiếp nhận; đội thực thi cung cấp tác động/lịch sử; vận hành nhận trường hợp chưa rõ; QA kiểm chứng trên bản/môi trường phù hợp. Đây là trách nhiệm đề xuất cần điều chỉnh theo tổ chức.

Không chốt “hệ thống ngoài lỗi” chỉ vì log phía mình không thấy kết quả. Cũng không đợi người dùng tự gửi lại để bù việc thiếu đối soát. Một hồ sơ chưa xác định cần nơi nhận, dữ kiện, việc tiếp theo và điều kiện đóng rõ; thông tin hỗ trợ phải nối được với cùng ý định.

## 7. Gửi lại và khắc phục mà không làm sai tác động

### 7.1. Timeout, 5xx hoặc chờ lâu không tự cho phép gửi mới

Tham khảo [AWS Builders’ Library về retry an toàn](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): khi chưa nhận phản hồi, bên gọi có thể chưa biết tác động đã xảy ra; định danh ý định và hợp đồng không thêm tác động giúp xử lý gửi lại. Đây là nguyên tắc để phân tích, không phải năng lực sẵn có của các hệ thống giả lập.

| Hành động | Mục đích | Điều kiện cần rõ |
|---|---|---|
| Tra cứu | biết kết quả của ý định/operation cũ | khóa, nguồn, độ mới và nghĩa không tìm thấy |
| Retry cùng ý định | tiếp tục cùng thao tác sau lỗi theo hợp đồng | cùng định danh/nội dung, hiệu lực, chống tác động lặp và kết quả trả |
| Gửi thao tác mới | thực hiện ý định mới hoặc lần sửa hợp lệ | quan hệ với hồ sơ/lần cũ, điều kiện và quyền |
| Đối soát | xác nhận chênh lệch/kết quả giữa các bên | tập/phạm vi, nguồn, thời điểm và hành động được cho phép |
| Khắc phục/bù | xử lý tác động đã có hoặc kết quả sai | trạng thái thật, quyền, điều kiện, bằng chứng và lỗi có thể phát sinh |

Cùng ý định nhưng nội dung đổi phải có hành vi được chốt; không tự dùng lại mã cũ để ghi đè kết quả. Mỗi retry sinh mã mới có thể làm mất khả năng nhận diện cùng ý định. Cùng số tiền không đủ chứng minh trùng. Một mã trace phục vụ tìm log không tự bảo đảm không lặp tác động.

### 7.2. Hợp đồng không lặp tác động phải tới nơi thực thi

Cần trả lời: ai sinh/giữ khóa; phạm vi/hiệu lực; nội dung gắn vào; cùng khóa khác nội dung; đang xử lý; hai bản tới đồng thời; tác động ghi rồi lỗi trước lưu kết quả; bản cũ tới muộn; kết quả tra chưa chắc; ai đối soát. Số lần/khoảng chờ retry nếu thêm phải là đề xuất được xác nhận, không tự là SLA.

Một thao tác “kiểm tra đã có rồi tạo” trên sơ đồ không tự an toàn với đồng thời. Nếu hai bản đều kiểm tra trước khi bên kia ghi, vẫn có thể tạo hai tác vụ. Cần yêu cầu kết quả không thêm tác động theo cùng ý định và cơ chế nhất quán thích hợp được đội kỹ thuật xác nhận/kiểm chứng.

Tương tự, lưu khóa ở API nhưng không truyền/áp dụng đủ tại nguồn tiền hoặc hệ thống tác vụ còn để hở ranh giới. Nếu nguồn đã có tác động nhưng cục bộ thiếu kết quả, cần khả năng nối/tra/khôi phục. Không coi khóa nút UI, một response cache hoặc một cờ đã nhận là bằng chứng đủ.

### 7.3. Khắc phục khác chạy lại

Khi chứng minh tác động sai thật đã có, xác định hồ sơ/ý định/bản/kênh/thời kỳ và trạng thái hiện tại trước khi xử lý. Một tác vụ đang chờ, đang xử lý và đã kết thúc có thể cần hành động khác nhau. Không suy tổng thiệt hại thật từ một ca giả lập.

Rollback mã/cấu hình có thể ngăn lỗi mới nhưng không tự thu hồi tiền, tác vụ hoặc thông báo đã phát. Khắc phục là hành động trong quyền, có lịch sử và kết quả riêng; nó cũng có thể thất bại. Không xóa dữ liệu/cấp đầu để làm hồ sơ trông như chưa từng sai.

Chạy replay để so sánh expected không tự là quyền thực thi lại. Có thể dùng chế độ không tạo tác động hoặc dữ liệu cô lập nếu phù hợp; khi dùng thật, phải theo phạm vi/cơ chế đã được giao. Điều kiện đã được xác nhận trong quyền không cần thêm một cổng xin lại chỉ vì tài liệu đổi phiên bản.

## 8. Ca độc lập: API hoàn tiền đã nhận nhưng kết quả tiền còn phải xác minh

Đơn hàng giả lập 900000 đồng có hai ý định hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng. Đặt mã minh họa R1/R2. Cả hai số tiền hoàn là số nguyên dương. Tổng tác động đúng khi hai lần hoàn đã được xác nhận là 500000, còn 400000; replay R2 không tạo lần hoàn thứ ba.

| Bằng chứng của R2 | Cách báo phù hợp | Có cộng 200000 vào số đã hoàn không? |
|---|---|---|
| API nhận yêu cầu, operation còn chờ | đã nhận/đang xử lý theo hợp đồng | chưa, nếu tiêu chí chỉ tính khoản đã hoàn xác nhận |
| nguồn tiền xác nhận giao dịch 200000 thành công, nối đúng R2 | R2 đã hoàn theo phạm vi nguồn | có, một lần |
| bản R2 trùng tới, đã biết kết quả cùng nội dung | trả/nối kết quả R2, không hoàn thêm | không cộng thêm |
| timeout hoặc nguồn chưa xác nhận | chưa xác định kết quả | không tự tính thành công hoặc tự coi chưa hoàn để gửi mới |
| nguồn đã hoàn nhưng bản sao chưa cập nhật | tác động tiền có theo nguồn, bản sao cần cập nhật/đối soát | tính theo định nghĩa/nguồn đã xác nhận, giữ chênh lệch hiển thị |

Dữ kiện nguồn yêu cầu hai lần hoàn và bản gửi trùng. Các trạng thái chờ/timeout trong bảng là biến thể **đề xuất để kiểm chứng**, không phải sự cố thật đã được báo.

Nếu lần thử ghi thêm 200000 do replay R2, tổng 700000/còn 200000 là tác động ngoài ý định; không sửa expected thành mỗi lần nhận đều là lần hoàn mới. Đếm request thành công không thay việc đối soát giao dịch nguồn và số dư. Ba lần nhận có thể chỉ có hai ý định, hai tác động tiền.

Cần nối mã đơn, R1/R2, nội dung tiền/đơn vị, các lần gọi, operation và mã giao dịch nguồn cùng trạng thái. Nếu một khoản còn chờ, có thể báo số chờ riêng theo định nghĩa; không gộp như đã hoàn. Nếu chỉ biết UI còn 400000, chưa đủ chứng minh nguồn không ghi thừa rồi bản sao tính lại theo cách khác.

Cùng số tiền không tự là trùng; hai ý định hợp lệ khác có thể cùng tiền. Cùng R2 nhưng đổi payload cần nhánh xung đột theo hợp đồng. Điều kiện số dư, đồng thời và phạm vi nguồn ngoài dữ kiện bài phải được xác nhận; kiểm tra số dư trên UI trước gửi không tự chống mọi race. Bài không thực hiện hoàn tiền thật.

## 9. Ca độc lập: webhook giao hàng trả thành công nhưng trạng thái chưa phản ánh

### 9.1. Xác nhận nhận không tự là đã áp dụng nghiệp vụ

Đối soát theo cặp mã vận đơn–mã sự kiện. Giả lập nguồn xác nhận thứ tự nghiệp vụ E1 → E2 → E3 cho WB001, đích nhận E1, E3, E3, E2. Có bốn lần nhận, ba cặp khóa duy nhất; E3 trùng, E2 tới sau E3.

Mã 2xx cho lần nhận có thể xác nhận mức nào đó theo hợp đồng kênh: đã nhận, đã lưu bền hoặc đã xử lý. Phải xác định đúng mức; không tự chọn nghĩa nhẹ hơn khi thực thi lỗi hoặc nghĩa mạnh hơn để báo đã cập nhật. Nếu API hứa đã áp dụng mà chưa có tác động bắt buộc, phải ghi mâu thuẫn.

Chưa có ngữ nghĩa cụ thể của E1/E2/E3 trong đề. Không tự gọi E3 là đã giao hoặc lấy thứ tự chữ làm nguồn. Tương tự, một bản đến sau không tự là trạng thái nghiệp vụ mới hơn; E2 cũ không được làm lùi chỉ vì tới sau E3. Cách chờ/áp dụng sự kiện cần mô hình/hợp đồng xác nhận.

### 9.2. Trạng thái tiếp nhận cần tách trạng thái tác động

Biến thể lỗi giả lập: E3 đầu được ghi nhận nhưng dừng trước xử lý; E3 trùng tới. Nếu hệ thống chỉ thấy khóa rồi bỏ bản mới, E3 có thể không bao giờ được áp dụng. Nếu mỗi bản E3 đều tạo tác động, lại có nguy cơ lặp.

Đặc tả cần phân biệt: lần nhận; sự kiện duy nhất; đang xử lý; kết quả tác động đã xác nhận; phần lỗi/chưa biết. Bản trùng cần nối tới trạng thái cùng sự kiện và cơ chế tiếp tục/tra/đối soát, không tự coi đã hoàn tất vì đã lưu khóa. Nếu tác động gọi tiếp hệ thống khác, liên kết và bảo đảm phải tới ranh giới đó.

Cùng khóa khác nội dung cần phát hiện/xử lý xung đột theo hợp đồng, không mặc định replay hợp lệ hoặc ghi đè im lặng. Hai vận đơn khác nhau cùng mã E3 là hai cặp khóa khác nhau theo phạm vi bài. Việc ghi và điều phối xử lý đồng thời cũng cần cơ chế thích hợp; một cột processed không tự chứng minh an toàn mọi cửa sổ lỗi.

### 9.3. Đến muộn khác chưa đến, khác lỗi định danh

Ngay sau E3 đầu, E2 chưa thấy không đủ gọi mất. Cần tập sự kiện kỳ vọng ở nguồn, phạm vi/phiên bản, thời hạn và cơ chế đối soát đã thỏa thuận. Cuối chuỗi E2 đã tới nên không còn thiếu E2 trong chuỗi giả lập này.

Một bản nhận có eventId rỗng là lỗi dữ liệu của bản đã nhận, khác với sự kiện không tới. Một tập log đích chưa đủ cũng không tự chứng minh nguồn không gửi. Đối soát cần dữ kiện cả hai bên và giới hạn thời điểm cắt.

Nếu sau đối soát có sự kiện được xác nhận còn thiếu, replay/khôi phục phải trong quyền và có cơ chế không tạo tác động lần hai khi thông báo tới muộn. Không lấy việc trả 2xx làm lý do kết thúc điều tra khi kết quả nghiệp vụ bắt buộc còn chưa có bằng chứng.

## 10. Đo chờ và sai cấp mà không lấy mã thành công thay dữ liệu

### 10.1. Tách độ trễ API khỏi chờ nghiệp vụ

Các định nghĩa dưới đây là **đề xuất**:

```text
Độ trễ phản hồi = bên gọi nhận phản hồi − bên gọi gửi lời gọi
Thời gian operation = kết thúc operation − tiếp nhận operation, theo định nghĩa đã chốt
Chờ tại cấp đã kết thúc = bắt đầu xử lý tại cấp − vào hàng đợi cấp duyệt
Tuổi mở = mốc báo cáo − vào hàng đợi, khi xác nhận vẫn còn chờ
```

Chúng khác nghĩa. API trả nhanh không tự chứng minh chờ giảm; operation chuẩn bị kết thúc không tự là phiếu duyệt xong. Nếu cần đo chờ xác minh/bổ sung, đặt mốc/chỉ số riêng. Phải xác nhận nguồn, khóa/lần, đơn vị, múi giờ/chất lượng mốc và phiên bản định nghĩa.

Với P17 giả lập: vào hàng đợi 08:10, bắt đầu 08:40 nên chờ tại cấp là 30 phút, không phải 40 phút từ tiếp nhận 08:00. Chênh 10 phút trước hàng đợi có thể cần chỉ số riêng; không xóa nó, cũng không đổi tên thành chờ tại cấp.

Tập độc lập: P18 vào 08:20, được xác nhận vẫn chờ ở mốc báo cáo 11:00 thì tuổi mở 160 phút; chưa có chờ đã kết thúc. P19 thiếu mốc bắt đầu và trạng thái chưa rõ thì chưa biết, không tự là đang chờ hoặc 0. Không trộn tuổi mở với chờ đã kết thúc trong một trung bình cùng tên.

### 10.2. Cấp thực lần đầu và độ bao phủ

Định nghĩa đề xuất: sai cấp lần đầu trên phiếu tiền hợp lệ/đủ chứng từ đã định tuyến lần đầu, đối chiếu cấp thực với nguồn đúng theo cùng dữ kiện/bản. Cấp dự kiến trong response chưa đủ nếu hệ thống tác vụ tạo cấp khác. Sửa sau không xóa sai đầu; dữ kiện thay đổi hợp lệ cần lịch sử để phân biệt với lỗi cấp.

Tập hoàn toàn giả lập: 20 phiếu đủ điều kiện, 18 có log cấp lần đầu đủ tin cậy; trong 18 có 17 đúng và 1 sai; 2 chưa xác định cấp thực.

```text
Sai cấp quan sát = 1/18 × 100% ≈ 5.56%
Bao phủ log = 18/20 × 100% = 90%
Tỷ lệ sai cấp toàn 20 = chưa xác định từ dữ liệu đang có
```

Không báo 1/20 như hai phiếu thiếu log đều đúng. 90% không phải ngưỡng chấp nhận đã được cho. Mẫu số 0 không tự là 0%. Phiếu tiền sai/thiếu chứng từ vẫn bị tạo tác vụ là vi phạm điều kiện tiếp nhận riêng cần ghi nhận, dù ngoài mẫu số đủ điều kiện của chỉ số đề xuất.

Một operation trả thành công sai cấp là lỗi nghiệp vụ, không bị bù bởi nhiều operation đúng. Log thiếu cần đối soát nguồn/cách ghi; không tự điền cấp mong muốn. Những bộ số giả lập chỉ giúp kiểm tra định nghĩa/cách tính, chưa chứng minh hệ thống thật đã cải thiện.

### 10.3. Đổi nghĩa chỉ số phải giữ phiên bản

Nếu báo cáo cũ đo gửi tới duyệt xong còn báo cáo mới đo hàng đợi tới bắt đầu, không so hai con số như cùng đại lượng. Có thể tính lại lịch sử khi nguồn đủ tin cậy; nếu không, ghi giới hạn thay vì tự tạo mốc. Muốn nói giảm chờ/sai cấp cần dữ liệu trước/sau hoặc đối chứng phù hợp, cùng định nghĩa, xem cơ cấu/lưu lượng/người xử lý và điều kiện liên quan.

## 11. Áp dụng đúng phạm vi trong Fit-Gap và nhà cung cấp

### 11.1. Hai CRM trong Fit-Gap

Ca Fit-Gap so sánh **hai phương án CRM**, tên giả lập CRM-A/CRM-B. Một API thử của CRM-A trả thành công chưa tự chứng minh hành trình nghiệp vụ xuyên hệ thống hoàn tất. Cần cùng mục tiêu/tiêu chí, phiên bản/cấu hình, dữ kiện và bằng chứng tác động/kết quả để đánh giá cả hai.

Nếu nhóm mới có nguyên mẫu tự dựng hoặc mock, giữ kết luận ở mức đó. Không đánh dấu toàn bộ fit chỉ vì đã nhận 2xx, không sửa nhu cầu cho hợp bên được ưa thích. Chưa đủ dữ liệu đáp ứng/chi phí thì chưa chọn bên thắng. Khả năng theo dõi kết quả, trạng thái chưa biết và chống tác động lặp có thể là câu hỏi khảo sát theo nhu cầu được xác nhận, không tự gán sản phẩm có sẵn.

### 11.2. Ba hồ sơ nhà cung cấp độc lập

Ca nhà cung cấp có **ba hồ sơ riêng**, độc lập với hai CRM. Bên chưa chứng minh đủ điều kiện phải bị loại trước chấm. Giả lập NCC-1/NCC-3 đã chứng minh đủ, NCC-2 chưa chứng minh một điều kiện bắt buộc: chỉ NCC-1/NCC-3 vào chấm ở lần xét này.

Một API báo tải/nhận hồ sơ thành công không tự là hồ sơ đã đáp ứng điều kiện, cũng không cho NCC-2 vào chấm. Điểm/giá không bù điều kiện chưa chứng minh. Chưa có điểm/trọng số thì chưa xếp NCC-1 với NCC-3. Nếu cơ chế cho phép bổ sung/xét lại, giữ nguồn/bằng chứng/kết luận/phiên bản từng lần, không sửa quá khứ thành đã đủ từ đầu. Không dùng dữ liệu Fit-Gap thay dữ kiện ba hồ sơ này.

## 12. Chuyển vấn đề thành ca kiểm chứng và việc cập nhật

### 12.1. Expected phải độc lập với actual

Trước khi chạy, xác định nguồn quy tắc, phạm vi lời hứa của API, kết quả nghiệp vụ cần có và nơi quan sát. Nếu hợp đồng còn mơ hồ, ghi câu hỏi cần giải quyết; không lấy response của bản hiện tại làm expected mặc định.

Ma trận **đề xuất**, chưa chạy:

| Nhóm ca | Dữ kiện/tình huống giả lập | Điều cần chứng minh |
|---|---|---|
| Tiếp nhận bất đồng bộ | 202 rồi 200/PROCESSING | client chưa báo kết quả cuối; operation theo dõi được |
| Kết quả cuối đúng | FULL, tiền 20000000, tác vụ tại giám đốc | ROUTED chỉ khi điều kiện bắt buộc đã đạt; UI còn chờ duyệt |
| Lỗi điều kiện trước | tiền 0 hoặc tiền hợp lệ/MISSING | đúng thứ tự, không tạo tác vụ cấp trái điều kiện |
| Nguồn chưa biết | có tệp nhưng chưa xác minh đủ | không mặc định FULL; đúng trạng thái/xử lý đã chốt |
| Phản hồi hứa quá mức | response ROUTED nhưng chưa có tác vụ theo nguồn được bảo đảm | phát hiện mâu thuẫn, không báo đạt nhờ 2xx |
| Tác động đã có, mất phản hồi | tác vụ ghi trước khi bên gọi biết | tra/nối kết quả, không tạo thêm ngoài ý định |
| Bản gửi trùng/đồng thời | cùng ý định và nội dung | một tác động theo hợp đồng, quan sát tại đích |
| Cùng mã khác nội dung | đổi payload | phát hiện/xử lý xung đột đúng hợp đồng |
| Mất cập nhật trạng thái | nguồn có kết quả, bản sao còn cũ | giữ nguồn/độ mới, khôi phục cập nhật theo cơ chế |
| Thông báo trùng/sai thứ tự | kết quả cũ tới sau hoặc nhận lại | không làm lùi/ghi đè sai hoặc tạo tác động thêm |
| Dừng sau tiếp nhận | lỗi ngay sau phản hồi đã cam kết nhận bền | nghĩa vụ xử lý theo cam kết không bị mất, hoặc được phát hiện/khắc phục đúng |
| Dừng sau tác động | nguồn đã ghi, cục bộ thiếu kết quả | giữ chưa biết/đối soát và ngăn thực thi lại sai |

Không nhất thiết mọi hệ thống cần cùng một bộ ca. Chọn theo thay đổi, hợp đồng và ranh giới tác động. Nếu chỉ thử mock, không kết luận đã chứng minh nguồn thật; nếu chỉ thử hàm, giữ kết luận mức hàm. Không kéo ca kết quả cuối vào bài chỉ có mục tiêu kiểm tra tiếp nhận rồi báo đã kiểm chứng xuyên hệ thống.

### 12.2. Mẫu bằng chứng một lần chạy

```text
Mã ca và lần chạy:
Nguồn/phiên bản quy tắc, hợp đồng và định nghĩa hoàn tất:
Bản ứng dụng/cấu hình/môi trường:
Dữ kiện, trạng thái đầu, phụ thuộc thật hoặc mô phỏng:
Ý định, operation, lần gọi, hồ sơ, tác động liên kết:
Expected độc lập với actual:
HTTP/header/body đã quan sát và thời điểm:
Trạng thái/tác động ở nguồn thực thi và thời điểm cập nhật:
Trạng thái ở bản sao/client và giới hạn độ mới:
Kết luận: khớp, không khớp hay chưa đủ bằng chứng:
Phần ảnh hưởng, việc tiếp theo và người nhận:
```

Không chép mật khẩu/token hoặc dữ liệu không cần thiết vào báo cáo. Chỉ giữ thông tin đủ để nối/đánh giá theo cách chia sẻ được phép. Nếu thiếu log, ghi thiếu và giới hạn; không dựng actual cho đủ cột.

Một ca đạt phải nói đạt điều gì trên bản/phạm vi nào. Ví dụ “tiếp nhận trả 202 theo hợp đồng” khác “định tuyến tới đúng cấp và không thêm tác vụ khi gửi lại”. Một bằng chứng response không thay chứng cứ task/giao dịch ở nguồn.

### 12.3. Cập nhật hồ sơ thay đổi và kết thúc vấn đề

Sửa vấn đề có thể chạm hợp đồng, mô hình trạng thái, UI, cách chuyển xử lý, liên kết dữ liệu, log/chỉ số, ca và hướng dẫn hỗ trợ. Theo liên kết tác động để chọn phần cần sửa; phần không ảnh hưởng có thể giữ với lý do. Không phải mọi phát hiện đều cần một màn hình hoặc một dịch vụ mới.

Giữ nguồn và phiên bản cũ, ghi delta trước–sau và bản hiệu lực. Nếu có hồ sơ đang mở, xác định áp dụng cho nhóm nào, mốc nghiệp vụ nào, người nhận và lịch sử gốc. Ngày sửa file hoặc ngày deploy không tự là ngày hiệu lực cho mọi hồ sơ. Không xóa operation chưa rõ để số liệu trông hết lỗi.

Kết luận “đã sửa đặc tả”, “đã thực thi”, “đã kiểm chứng” và “đã áp dụng/khắc phục hồ sơ cũ” cần tách nghĩa. Có thể đóng lỗi diễn đạt sau khi sửa/đối chiếu phù hợp nhưng vẫn còn việc chứng minh nguồn hoặc tác động. Muốn mở phạm vi vượt quyền sẵn có cần quyết định đúng trách nhiệm; không tạo lại cổng xin phép cho việc đã được giao và đủ điều kiện.

## 13. Bài tập thực hành

Các bài tập dùng dữ liệu giả lập, chỉ lập bảng/đặc tả/kế hoạch kiểm chứng; không gửi tiền, tạo tác vụ hoặc phát lại sự kiện thật. Làm trước khi xem phần tự đối chiếu.

### Bài 1. Thành công của việc gì?

Phân loại các quan sát độc lập:

| Mã | Quan sát |
|---|---|
| X1 | POST trả 202/O21, chưa có kết quả xử lý |
| X2 | GET O21 trả 200 với body PROCESSING |
| X3 | API tạo hồ sơ trả 201/P21, chưa có bằng chứng tác vụ |
| X4 | hợp đồng hứa ROUTED kèm tác vụ tồn tại, response báo như vậy; nguồn thực thi xác nhận không có tác vụ trong phạm vi/khoảng quan sát được bảo đảm |
| X5 | nguồn thực thi xác nhận T21 đúng cấp; dashboard còn cũ |
| X6 | bên gọi timeout, chưa có dữ kiện bên nhận |

Với mỗi dòng, ghi điều đã biết, điều chưa được suy, hướng kiểm tra tiếp và câu hiển thị đề xuất. Phân biệt trường hợp phù hợp bất đồng bộ với trường hợp mâu thuẫn lời hứa. Không tự gán nguyên nhân kỹ thuật chưa có bằng chứng.

### Bài 2. Tiếp nhận phiếu rồi trả kết quả

Quy tắc nguồn: kiểm tra số tiền là số nguyên dương trước; hợp lệ nhưng thiếu chứng từ thì trả bổ sung trước chọn cấp; hợp lệ và đủ thì dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc.

Bộ ca giả lập:

| Ca | Tiền | Chứng từ |
|---|---|---|
| P1 | 0 | thiếu |
| P2 | 12000000 | MISSING đã xác nhận |
| P3 | 19999999 | FULL đã xác minh |
| P4 | 20000000 | FULL đã xác minh |
| P5 | 12000000 | tải tệp thành công, chưa biết đủ |

Một API tiếp nhận có thể phản hồi trước khi quá trình xác minh/định tuyến xong, theo thiết kế đề xuất. Hãy:

1. Định nghĩa phạm vi operation chuẩn bị phiếu và các outcome/trạng thái cần phân biệt.
2. Viết expected cho P1–P5, tách quy tắc nguồn khỏi thiết kế đề xuất về UNKNOWN.
3. Viết ví dụ phản hồi đầu và phản hồi khi P4 định tuyến đã được xác nhận, kèm nghĩa của từng mức thành công. Không cần dùng schema y hệt bài.
4. Nêu điều kiện/bằng chứng trước khi được báo ROUTED, và vì sao chưa được báo Đã duyệt.
5. Nếu nguồn chỉ có hasAttachment, ghi khoảng trống cần giải quyết; không điền nó là FULL để hoàn thành bài.

### Bài 3. Kết quả chưa biết và lời hứa hoàn tất sai

Hai tình huống độc lập:

**A.** W đã ghi T31 cho I31, nhưng phản hồi không tới P. P/UI chưa xác nhận được kết quả. Giả định hợp đồng có tra theo I31.

**B.** API đã báo operation hoàn tất/ROUTED cho I32. Bằng chứng nguồn đáng tin xác nhận tác vụ bắt buộc không tồn tại trong phạm vi đã kiểm tra; không phải chỉ một bản sao chậm.

Với A, vẽ/viết đường tra ra T31, trạng thái trước/sau và cách tránh tạo thêm ý định. Nếu tra chưa đủ chắc, ghi trạng thái và việc tiếp theo. Với B, lập phiếu chênh lệch gồm lời hứa, actual, kết luận hiện tại và dữ kiện cần điều tra. Có được sửa nghĩa ROUTED thành “mới nhận” chỉ để làm B đúng không?

Đề xuất hai ca lỗi từng phần/đồng thời cần kiểm chứng cho cơ chế gửi lại. Nêu nơi cần quan sát tác động, không chỉ response hoặc khóa nút.

### Bài 4. Hoàn tiền và bản gửi trùng

Đơn hàng 900000 đồng có hai ý định hoàn 300000 và 200000; yêu cầu thứ hai gửi trùng. Đặt mã R1/R2.

Tính tổng hoàn/số còn lại khi hai khoản đã xác nhận thành công. Nêu cách báo nếu R2 mới được tiếp nhận, nếu nguồn đã hoàn R2 nhưng cục bộ thiếu kết quả, và nếu replay R2 tạo thêm khoản 200000 trong lần thử. Lập bảng khóa/bằng chứng cần đối soát để phân biệt lần nhận, ý định và tác động tiền. Không coi cùng số tiền tự là cùng ý định.

### Bài 5. Webhook 2xx nhưng chưa xong

Nguồn xác nhận thứ tự E1 → E2 → E3 cho WB001; đích nhận E1, E3, E3, E2. Giả lập kênh trả 2xx sau khi đã lưu bền lần nhận; hợp đồng không hứa đã áp dụng nghiệp vụ ở thời điểm đó. Một biến thể lỗi riêng: lần E3 đầu đã lưu, chưa xử lý xong khi E3 trùng tới.

Yêu cầu:

1. Đếm lần nhận/khóa duy nhất, chỉ ra trùng/sai thứ tự; cuối chuỗi còn thiếu E2 không?
2. 2xx ở hợp đồng này chứng minh mức nào? Cần thêm gì để kết luận tác động đã hoàn tất?
3. Đề xuất cách theo dõi bản E3 trùng trong biến thể chưa xử lý xong, cùng khóa khác nội dung và E2 tới muộn. Không tự gán nghĩa giao hàng cho mã.
4. Cần gì trước khi gọi một sự kiện thất lạc? Phân biệt sự kiện chưa tới với bản nhận có eventId rỗng.

### Bài 6. Chỉ số và hai tiêu chí lựa chọn độc lập

**a. Chỉ số.** P17 tiếp nhận 08:00, vào hàng đợi 08:10, bắt đầu xử lý 08:40. P18 vào 08:20, xác nhận vẫn chờ lúc 11:00. P19 thiếu mốc bắt đầu và chưa rõ trạng thái. Tập riêng có 20 phiếu đủ điều kiện; 18 đủ log cấp lần đầu gồm 17 đúng, 1 sai; 2 chưa rõ cấp thực. Tính các đại lượng đúng nghĩa và tỷ lệ có thể báo. Có đủ kết luận giảm chờ nhờ API phản hồi nhanh không?

**b. Fit-Gap.** Đúng hai CRM-A/CRM-B; API mock cho CRM-A trả 2xx trong nguyên mẫu nhóm dựng, chưa có bằng chứng sản phẩm/cấu hình thật và dữ liệu đáp ứng/chi phí hai bên chưa đủ. Nêu kết luận được/chưa được.

**c. Nhà cung cấp.** Ba hồ sơ độc lập với CRM: NCC-1/NCC-3 đã chứng minh đủ điều kiện giả lập, NCC-2 chưa chứng minh một điều kiện bắt buộc. API tải hồ sơ NCC-2 trả thành công. Xác định tập được chấm; có thể lấy success/giá/điểm để bù điều kiện không? Chưa có điểm/trọng số thì xếp hạng được không?

## 14. Gợi ý tự đối chiếu

Đây là hướng giải cho dữ liệu giả lập, chưa phải báo cáo chạy thật. Lựa chọn thiết kế khác vẫn phù hợp nếu giữ nguồn, đúng nghĩa kết quả và có cách kiểm chứng tương ứng.

### 14.1. Đối chiếu Bài 1

| Mã | Kết luận có căn cứ | Hướng tiếp/cách báo đề xuất |
|---|---|---|
| X1 | đã tiếp nhận xử lý, chưa hoàn tất | theo dõi O21; Đã nhận, đang xử lý |
| X2 | đọc trạng thái thành công, operation đang xử lý | chưa báo kết quả cuối; theo cơ chế trạng thái |
| X3 | tài nguyên hồ sơ được tạo theo hợp đồng | chưa báo đã tạo tác vụ/đã duyệt; xác nhận phần sau |
| X4 | có mâu thuẫn lời hứa ROUTED với tác vụ bắt buộc | ghi issue và bằng chứng, điều tra/khắc phục trong quyền; không gọi bình thường chỉ vì 2xx |
| X5 | nguồn có T21, bản sao chưa phản ánh | xác minh luồng/độ mới; không tạo thêm T22 chỉ vì dashboard cũ |
| X6 | bên gọi chưa biết kết quả | tra/đối soát; chưa coi chắc chưa có tác động hoặc tự gửi mới |

Thông báo đề xuất phải theo đúng phạm vi người dùng cần biết. Nếu hợp đồng của X4 hứa tác vụ có rồi, không được hạ nghĩa đó sau sự kiện để xóa lỗi. Với X6, không tự chốt worker chết hay request chưa tới. X5 chưa cho bằng chứng quyết định duyệt nên vẫn không báo Đã duyệt.

### 14.2. Đối chiếu Bài 2

Có thể định nghĩa operation PREPARE_SUBMISSION: đánh giá điều kiện và chuẩn bị phiếu, kết thúc bằng outcome rõ như RETURNED_FOR_DOCUMENTS hoặc ROUTED khi đạt điều kiện tương ứng. Operation FINISHED cần đi cùng outcome; trạng thái phiếu có thể vẫn là chờ bổ sung/chờ duyệt. Nếu chọn operation có phạm vi khác, phải ghi rõ và không dùng cờ chung làm mất khác biệt.

| Ca | Expected theo nguồn/đề xuất được phân biệt |
|---|---|
| P1 | tiền không hợp lệ trước, không chọn cấp; chi tiết trả lỗi tiếp nhận thuộc thiết kế |
| P2 | trả bổ sung trước cấp |
| P3 | trưởng bộ phận khi tác vụ định tuyến được tạo theo hợp đồng |
| P4 | giám đốc khi tác vụ định tuyến được tạo theo hợp đồng |
| P5 | chưa biết đủ, không dùng upload làm FULL; theo cơ chế xác minh được chốt |

Phản hồi đầu của thiết kế bất đồng bộ nêu đã tiếp nhận, định danh và cách theo dõi, chưa có outcome cuối. Khi P4 được xác nhận đủ và có tác vụ đúng cấp, có thể trả bước chuẩn bị xong/ROUTED kèm tác vụ/cấp và businessStatus chờ duyệt. Bằng chứng cần nguồn xác minh đúng bộ/bản, dữ kiện/bản quy tắc, tác vụ thực/liên kết và kết quả ghi; chưa có quyết định của giám đốc nên không gọi Đã duyệt.

hasAttachment chỉ cho trạng thái tệp theo nghĩa nguồn. Cần cơ chế đủ nghĩa để xác nhận FULL, có thể là nguồn bổ sung hoặc người xác minh có kiểm soát nếu được xác nhận. Không vẽ cơ chế đó là đã có. Chờ xác minh cho UNKNOWN là đề xuất, khác trả bổ sung khi MISSING đã xác nhận.

### 14.3. Đối chiếu Bài 3

Với A, W biết T31 tồn tại; P/UI chưa xác nhận, không biết chắc thất bại. Giữ I31, báo chưa xác định đúng nghĩa, tra theo hợp đồng, nhận T31/trạng thái và nối cập nhật. Không cần ý định mới để tra ý định cũ. Nếu kết quả tra chưa bảo đảm, giữ chưa biết và trách nhiệm/điều kiện tiếp theo thay vì coi chưa thấy là chưa tạo.

Với B, phiếu chênh lệch cần định danh I32/operation/lần gọi, bản hợp đồng và lời hứa, response/thời điểm, bằng chứng nguồn cùng phạm vi, expected có tác vụ và actual không có. Kết luận hiện tại là lời hứa không khớp bằng chứng, chưa tự biết nguyên nhân. Cần xem chuỗi tiếp nhận/chuyển xử lý/ghi/cập nhật và phần ảnh hưởng; không sửa nghĩa ROUTED thành mới nhận để làm báo cáo đạt.

Ca gửi lại có ích: hai bản cùng ý định tới đồng thời; nguồn đã ghi tác động nhưng cục bộ lỗi trước lưu kết quả; mất phản hồi sau tác động; bản tới muộn; cùng mã khác nội dung. Quan sát các lần nhận/khóa/trạng thái và tác vụ thực ở đích, không chỉ UI. Một sơ đồ kiểm tra rồi tạo hoặc cùng response không tự chứng minh một tác động.

### 14.4. Đối chiếu Bài 4

Tổng hoàn đúng là 500000, còn 400000 đồng khi cả hai khoản đã được nguồn xác nhận. Replay R2 không tạo ý định/tác động thứ ba. Nếu R2 mới được nhận, báo chờ/đang xử lý theo hợp đồng; chỉ R1 đã hoàn 300000, chưa được tính R2 như khoản hoàn thành. Nếu cần số đang chờ, báo riêng theo định nghĩa.

Nếu nguồn đã hoàn R2 nhưng cục bộ thiếu kết quả, tra/nối giao dịch nguồn theo định danh; không mặc định chưa hoàn để tạo mã mới. Nếu replay tạo thêm 200000, tổng 700000/còn 200000 là actual sai theo ý định, cần giữ bằng chứng và xử lý lỗi/khắc phục trong quyền; không đổi expected.

Cần mã đơn, R1/R2, nội dung tiền/đơn vị, lần gọi, operation, giao dịch nguồn, trạng thái và số dư đối soát. Nhiều lần nhận có thể cùng ý định; cùng tiền có thể là ý định khác. Cùng mã khác nội dung phải có nhánh hợp đồng. Màn hình số dư hoặc mã success đơn lẻ chưa chứng minh nguồn chỉ ghi đúng hai khoản. Bài không thực hiện tiền thật.

### 14.5. Đối chiếu Bài 5

Bốn lần nhận, ba cặp khóa duy nhất cho WB001; E3 trùng, E2 sai thứ tự theo nguồn; cuối chuỗi E2 đã có. 2xx trong hợp đồng bài tập xác nhận đã lưu bền lần nhận, không xác nhận tác động nghiệp vụ đã hoàn tất. Cần trạng thái/kết quả xử lý và bằng chứng tác động theo mô hình/nguồn được chốt.

E3 đã lưu nhưng chưa hoàn tất thì bản trùng cần nối tới cùng sự kiện và cơ chế tra/tiếp tục/đối soát, tránh vừa bỏ mất phần chưa làm vừa tạo tác động mới. Cùng khóa khác nội dung đi nhánh xung đột theo hợp đồng. E2 muộn phải xử lý theo ngữ nghĩa/thứ tự nguồn, không làm lùi vì tới cuối và không tự gán E3 là đã giao.

Gọi thất lạc cần tập kỳ vọng, phạm vi/phiên bản, thời hạn/cơ chế đối soát cùng bằng chứng nguồn–đích. Chưa thấy ngay sau E3 chưa đủ. Bản nhận eventId rỗng là lỗi dữ liệu/định danh riêng, không đồng nghĩa sự kiện kỳ vọng không đến. Replay sau xác nhận thiếu cần quyền và cơ chế không tạo tác động lần hai khi bản muộn tới.

### 14.6. Đối chiếu Bài 6

**a.** P17 chờ tại cấp 08:40 − 08:10 = 30 phút; khoảng từ tiếp nhận tới bắt đầu là 40 phút nhưng khác nghĩa. P18 tuổi mở 11:00 − 08:20 = 160 phút, chưa có chờ đã kết thúc. P19 chưa biết, không gán 0/còn chờ. Không trộn các đại lượng khác nghĩa trong một trung bình cùng tên.

Sai cấp quan sát 1/18 × 100% ≈ 5.56%; bao phủ log 18/20 × 100% = 90%; tỷ lệ toàn 20 chưa xác định. Không dùng 1/20 hoặc bỏ phần thiếu log không giải thích. API phản hồi nhanh và số giả lập không chứng minh giảm chờ; cần định nghĩa thống nhất và dữ liệu/cách so sánh phù hợp. Nếu sửa cấp sau, giữ cấp lần đầu.

**b.** Mock/2xx chứng minh phần thử mô phỏng theo phạm vi, chưa chứng minh năng lực CRM-A thực hoặc toàn hành trình fit. Cần kiểm chứng sản phẩm/cấu hình/phiên bản và tiêu chí cùng mức với CRM-B. Hai phương án vẫn độc lập với ca nhà cung cấp; chưa đủ dữ liệu để chọn thắng.

**c.** Chỉ NCC-1/NCC-3 vào chấm; NCC-2 chưa chứng minh đủ nên loại trước chấm ở lần xét này. Tải hồ sơ thành công khác đáp ứng điều kiện. Success/giá/điểm không bù điều kiện bắt buộc. Chưa có điểm/trọng số thì chưa xếp hạng hai bên. Nếu được phép bổ sung/xét lại, giữ bằng chứng/kết luận/phiên bản từng lần.

## 15. Những lỗi thường gặp

| Lỗi | Cách sửa trong đặc tả/kiểm chứng |
|---|---|
| Mọi 2xx đều được báo Đã hoàn tất | định nghĩa thành công của từng thao tác và kết quả tiếp theo |
| Ngược lại, mọi 200 chỉ là mới nhận | giữ nghĩa phương thức/hợp đồng; kiểm chứng lời hứa kết quả cuối nếu có |
| GET trạng thái 200 được coi operation xong | đọc trạng thái/outcome trong tài nguyên và tiêu chí tương ứng |
| Operation FINISHED được coi phiếu đã duyệt | giữ phạm vi bước và trạng thái nghiệp vụ riêng |
| success true không có định nghĩa vẫn dùng nghiệm thu | làm rõ hợp đồng/nguồn, tách tiếp nhận và kết quả |
| Upload thành công thành đủ chứng từ | dùng kết quả xác minh đủ nghĩa, giữ UNKNOWN đúng nghĩa |
| Tiền sai hoặc thiếu chứng từ vẫn chọn cấp | giữ tiền → chứng từ → cấp, không lấy mã API làm căn cứ bỏ điều kiện |
| Đúng 20 triệu cho trưởng bộ phận vì ca cũ PASS | sửa expected/thi hành theo nguồn giám đốc, giữ run lịch sử |
| Timeout/5xx/chờ lâu tự là chưa có tác động | tra/đối soát theo ý định và nguồn, giữ chưa biết khi cần |
| Bản sao cũ khiến tạo tác vụ/khoản tiền mới | đối chiếu nơi tác động, độ mới và liên kết kết quả |
| Gửi lại bằng mã mới hoặc so tiền để chống trùng | tách ý định/nội dung/lần gọi, chốt hợp đồng tới đích |
| Đã thấy khóa được coi đã xử lý xong | giữ trạng thái/tác động và cơ chế tiếp tục sau lỗi |
| Dùng nhất quán cuối cùng để bỏ mọi chênh lệch | ghi nguồn/cơ chế hội tụ, điều kiện theo dõi và trách nhiệm |
| Rollback phần mềm được coi thu hồi mọi tác động | đối soát và khắc phục trong quyền theo trạng thái thật |
| Webhook 2xx là trạng thái giao hàng đã cập nhật | định nghĩa mức xác nhận và kiểm chứng tác động riêng |
| Bản nhận cuối là mới nhất hoặc chưa thấy là mất | dùng ngữ nghĩa/thứ tự nguồn, tập kỳ vọng và thời hạn đối soát |
| Đếm request thành công thay tác vụ/tiền đúng | nối ý định tới tác động thực và tiêu chí nghiệp vụ |
| Gán log thiếu thành đúng, phiếu mở bằng 0 | báo phần quan sát/còn mở/chưa biết và độ bao phủ |
| CRM mock hoặc hồ sơ tải thành công thành đủ tiêu chí | giữ mức bằng chứng; loại nhà cung cấp chưa chứng minh đủ trước chấm |

Một kết luận có thể kiểm chứng cần nói được lời gọi nào thành công, kết quả nghiệp vụ nào đã được xác nhận ở nguồn nào, phần nào còn chờ/chưa biết và việc tiếp theo thuộc ai. Khi kết quả chưa đủ, giữ đúng nghĩa đó cùng đường theo dõi; khi lời hứa API không khớp tác động bắt buộc, ghi và xử lý chênh lệch thay vì đổi chuẩn cho hợp phản hồi.
