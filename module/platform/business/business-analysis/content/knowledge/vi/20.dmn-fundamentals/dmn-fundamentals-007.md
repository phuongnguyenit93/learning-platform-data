# Xác định đầu vào, đầu ra và kiểu dữ liệu của quyết định

Một quyết định có logic đúng vẫn có thể cho kết quả sai hoặc không đánh giá được nếu đầu vào không cùng nghĩa: số tiền được gửi theo triệu thay vì đồng, trạng thái chưa xác minh bị ép thành thiếu, hoặc mốc nhận log bị dùng như lúc bắt đầu làm việc. Vì vậy BA cần đặc tả dữ liệu trước khi viết đầy đủ bảng quyết định hoặc biểu thức.

Xác định kiểu không chỉ là chọn `number` hay `string`. Cần biết dữ liệu nói về đối tượng nào, đơn vị gì, thuộc thời điểm/phiên bản nào, được phép có những giá trị nào và khi nào nó bắt buộc. Đầu ra cũng phải có nghĩa rõ để hoạt động tiếp theo không nhầm chọn cấp với chấp thuận cuối cùng.

Bài học dùng tình huống phân luồng phiếu giả lập. Tên trường, mã trạng thái và ví dụ JSON là hợp đồng dữ liệu minh họa, không phải API, file DMN hoặc cấu hình có sẵn của một hệ thống thực tế.

## 1. Bắt đầu từ câu hỏi và kết quả cần tạo

Hai câu hỏi chính của ví dụ:

| Quyết định | Câu hỏi | Đầu ra nghiệp vụ |
|---|---|---|
| D1 — Tiền hợp lệ? | Giá trị tiền có phải số nguyên dương không? | Kết quả đạt/không đạt điều kiện giá trị |
| D2 — Cấp duyệt yêu cầu | Với lượt đã hợp lệ và đủ chứng từ, cấp nào áp dụng theo ngưỡng? | Trưởng bộ phận hoặc giám đốc |

D1 cần nhận được giá trị có thể đánh giá, không chỉ một nhãn hiển thị. D2 cần miền áp dụng đã được bảo đảm; không dùng nó để chọn trước cấp cho phiếu thiếu chứng từ.

Kết quả D2 không phải tài khoản người dùng, quyền thao tác hoặc trạng thái “đã duyệt”. Nếu cần những kết quả đó, phải nhận diện câu hỏi và dữ liệu khác; quy tắc ngưỡng chưa đủ để suy ra.

## 2. Giữ căn cứ nghiệp vụ trước khi thiết kế kiểu

Quy tắc giả lập được cung cấp:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ, đủ chứng từ dưới 20.000.000 đồng tới trưởng bộ phận; từ 20.000.000 đồng tới giám đốc.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, người dùng cụ thể hoặc tiêu chí chấp thuận cuối cùng. Kiểu dữ liệu không được tự thêm những chính sách này.

Ví dụ một trường `approvalLevel` chỉ chứa hai mã không tự chứng minh phiếu đủ điều kiện. Một Boolean `hasDocuments` cũng chưa đủ nếu nó trộn “thiếu” với “chưa xác minh”. Cần thiết kế ý nghĩa trước khi chọn cách biểu diễn.

## 3. Phân biệt kiểu cơ sở và miền giá trị nghiệp vụ

DMN có thể tham chiếu kiểu và mô tả kiểu nghiệp vụ qua ItemDefinition, gồm cấu trúc và ràng buộc phù hợp. Kiểu cơ sở không tự mang mọi điều kiện nghiệp vụ. [OMG DMN, phần ItemDefinition](https://www.omg.org/spec/DMN/1.5/PDF#page=64).

| Khía cạnh | Ví dụ | Điều cần hiểu |
|---|---|---|
| Kiểu cơ sở | `number` | Là giá trị số, chưa tự đòi nguyên hoặc dương |
| Miền nghiệp vụ | Tiền nguyên dương, đơn vị đồng | Có ràng buộc giá trị và đơn vị |
| Tập mã | `HEAD`, `DIRECTOR` | Chuỗi biểu diễn kết quả theo một định nghĩa giới hạn |
| Cấu trúc | Mã lượt + tiền + kết quả chứng từ | Các thành phần có nghĩa và kiểu riêng |
| Tập hợp | Danh sách yêu cầu hoàn duy nhất | Kiểu phần tử và ý nghĩa đơn vị đếm phải rõ |
| Thời gian | Mốc phân công, mốc bắt đầu | Cần kiểu thời gian và cơ sở múi giờ phù hợp |

Trong các mô hình dùng FEEL, các kiểu số, chuỗi, Boolean và thời gian là những thành phần cơ bản có thể được tham chiếu; kiểu phức hợp và tập hợp cần được mô tả nhất quán. Bài này tập trung vào hợp đồng nghĩa dữ liệu, chưa cung cấp XML hay cấu hình ràng buộc cho một engine cụ thể.

Không đặt mọi trường là `Any` chỉ để tránh làm rõ kiểu. Nếu một trường cần nhiều dạng, phải giải thích những dạng nào được chấp nhận và cách xử lý, thay vì để bên gọi tự đoán.

## 4. Thiết kế hai lớp cho số tiền

### 4.1. Giá trị số đầu vào và tiền đã đạt điều kiện

Có thể phân biệt về mặt khái niệm:

| Khái niệm | Kiểu/miền | Dùng ở đâu? |
|---|---|---|
| Giá trị tiền số nhận được | `number`, có thể chứa 0, âm hoặc phần lẻ | D1 đánh giá tính hợp lệ |
| Tiền đã hợp lệ | Giá trị số nguyên và >0, đơn vị đồng | Điều kiện để đi tới các bước sau và D2 |

Nếu ép toàn bộ đầu vào D1 chỉ nhận kiểu đã ràng buộc nguyên dương, các ca 0/âm có thể bị từ chối ở lớp kiểm tra kiểu trước khi D1 tạo kết quả không đạt. Thiết kế phải nói rõ lớp nào chịu trách nhiệm và đầu ra/lỗi tương ứng là gì.

Không vừa yêu cầu D1 nhận 0 để trả không hợp lệ, vừa coi 0 là giá trị không bao giờ được phép đi vào D1 mà không giải thích lớp bao. Đây là khác biệt giữa hợp đồng dữ liệu và điều kiện nghiệp vụ.

### 4.2. Định dạng không phải giá trị

| Giá trị/biểu diễn minh họa | Cách đánh giá cần phân biệt |
|---|---|
| `20000000` là số | Giá trị nguyên dương, đúng mốc 20 triệu |
| `0` là số | Đúng kiểu số nhưng không đạt điều kiện dương |
| `-1` là số | Đúng kiểu số nhưng không đạt điều kiện dương |
| `20000000.5` là số | Dương nhưng không nguyên |
| `20000000.0` là số | Về giá trị vẫn là số nguyên; không tự loại chỉ vì cách hiển thị có `.0` |
| `"20000000"` là chuỗi | Chưa phải số theo hợp đồng đang xét; cần quy tắc chuyển đổi nếu chấp nhận |
| `"20 triệu"` là chuỗi | Cần quy tắc hiểu đơn vị/định dạng, chưa được cung cấp |
| `null` hoặc không có trường bắt buộc | Thiếu/chưa có giá trị; không tự đồng nghĩa số 0 |

Điều kiện số nguyên áp dụng vào giá trị, không mặc định là một quy tắc cấm mọi ký tự dấu thập phân trong dữ liệu nhập. Nếu tổ chức có quy định riêng về định dạng nhập, cần xác nhận và đặc tả riêng.

Không tự xóa dấu chấm/phẩy hoặc đổi chữ “triệu” thành số mà chưa có quy ước. Dữ liệu ở dạng chuỗi có thể mang nhiều cách hiểu; chuyển đổi phải có căn cứ và giữ khả năng đối soát.

## 5. Ghi rõ đơn vị, nguồn và phiên bản

Tên `amount` còn mơ hồ. Trong bài có thể dùng tên minh họa `amountVnd` để nhắc đơn vị đồng, nhưng tên trường không thay thế phần định nghĩa.

Cần biết:

- Giá trị có đơn vị đồng hay một đơn vị hiển thị khác?
- Nó thuộc phiếu và lượt nào?
- Nguồn nào cung cấp và ai/cơ chế nào xác minh?
- Là giá trị tại lúc quyết định hay bản đã sửa sau đó?
- Cách truyền/lưu/tính có giữ độ chính xác cần thiết trong công cụ được dùng không?

Nếu một bên gửi `20` với nghĩa 20 triệu mà bên nhận hiểu 20 đồng, kiểu `number` vẫn hợp lệ nhưng kết luận ngưỡng sai. Đây là lỗi hợp đồng nghĩa dữ liệu, không phải chỉ lỗi cú pháp.

Nếu tiền đổi từ 19 lên 20 triệu, kết quả chọn trưởng bộ phận dựa trên bản cũ không tự áp dụng cho bản mới. Cách cập nhật, kiểm tra lại và xử lý phân công cũ cần được xác nhận; kiểu dữ liệu nên hỗ trợ nhận biết đúng phiên bản khi đối soát.

## 6. Trạng thái chứng từ cần nhiều hơn một Boolean mơ hồ

Một tập mã minh họa:

| Mã | Nghĩa | Tác động tới chọn cấp |
|---|---|---|
| `COMPLETE` | Đã xác minh đủ theo danh mục áp dụng | Có thể là điều kiện để gọi D2 nếu tiền hợp lệ |
| `MISSING` | Đã xác minh thiếu theo danh mục áp dụng | Trả bổ sung trước chọn cấp |
| `UNVERIFIED` | Chưa có căn cứ kết luận đủ/thiếu | Chưa đủ căn cứ chọn cấp; cách xử lý cần xác nhận |

Các mã là ví dụ thiết kế, không phải nhãn của hệ thống có sẵn. Danh mục chứng từ cụ thể chưa được cung cấp nên không tự viết vào hợp đồng một danh sách giấy tờ.

Nếu dùng `false` cho cả thiếu và chưa xác minh, bước sau không biết phải trả bổ sung hay xử lý vấn đề xác minh. Nếu tự coi `null` là `false`, còn có thể biến dữ liệu thiếu thành kết quả nghiệp vụ chưa được chứng minh.

Trường kết quả chứng từ cũng có tính bắt buộc theo điều kiện. Lượt tiền không hợp lệ có thể dừng trước kiểm tra chứng từ; thiếu kết quả ở đây không tự là lỗi log. Sau khi tiền hợp lệ và cần đi tới chọn cấp, kết quả đủ phải có căn cứ trước đó.

Không gọi D2 cho phiếu 25 triệu `MISSING` rồi giữ giám đốc như một gợi ý. Quy tắc yêu cầu trả trước chọn cấp.

## 7. Thiết kế kiểu đầu ra theo kết luận nghiệp vụ

### 7.1. Cấp yêu cầu là một tập kết quả rõ

Với D2 chỉ được dùng trong miền đủ điều kiện:

| Mã đầu ra minh họa | Nhãn nghiệp vụ |
|---|---|
| `HEAD` | Trưởng bộ phận |
| `DIRECTOR` | Giám đốc |

Có thể định nghĩa một kiểu nghiệp vụ `ApprovalLevel` dựa trên chuỗi với tập giá trị này. Cách khai báo ràng buộc cụ thể phải phù hợp phiên bản DMN/công cụ được chọn; bài không giả định một cú pháp cấu hình chung cho mọi engine.

Không dùng chuỗi tự do như `"giamdoc"`, `"Director "` và `"Giám đốc"` lẫn nhau mà không có ánh xạ. Không dùng số 1/2 nếu ý nghĩa không được định nghĩa rõ và bên nhận có thể hiểu khác.

Không thêm `"Đã duyệt"` vào cùng tập cấp. Đó là trạng thái/kết quả hành động khác, không phải một loại cấp.

### 7.2. Trường hợp không thuộc miền không phải cấp thứ ba

Phiếu tiền sai, thiếu hoặc chưa xác minh không nhận `HEAD`/`DIRECTOR` như thể đủ điều kiện. Có thể có một cấu trúc kết quả bao hoặc kết quả kiểm tra riêng mô tả không đánh giá được/chưa đủ điều kiện, nếu thiết kế cần. Nó phải được phân biệt với giá trị cấp.

Không dùng `""` hoặc một cấp mặc định để che việc chưa có kết quả. Cách phản hồi và trạng thái cụ thể cho từng trường hợp cần được xác nhận.

### 7.3. Giá trị nghiệp vụ và metadata

Kết quả D2 có thể là một giá trị cấp; bản ghi phục vụ đối soát có thể bổ sung mã quyết định, phiên bản đầu vào/quy tắc và thời điểm. Không nhất thiết mọi metadata phải nằm trong chính đầu ra business decision.

Ví dụ JSON trao đổi giả lập cho một lượt đã đủ điều kiện:

```json
{
  "requiredLevel": "DIRECTOR",
  "inputVersion": "V1",
  "ruleSetVersion": "LAB-01"
}
```

Đây là ví dụ cấu trúc trao đổi, không phải cú pháp literal context FEEL hay file DMN thực thi. Kết quả nghiệp vụ là `requiredLevel`; các trường còn lại giúp nhận diện căn cứ phiên bản theo thiết kế minh họa.

## 8. Dùng cấu trúc dữ liệu thay vì nhiều trường rời không có nghĩa

Ví dụ đầu vào trao đổi cho lượt tiền hợp lệ, đã có kết quả chứng từ:

```json
{
  "submissionId": "SUB-001",
  "inputVersion": "V1",
  "amountVnd": 20000000,
  "documentStatus": "COMPLETE"
}
```

JSON chỉ minh họa cách truyền. Cần ánh xạ dữ liệu sang kiểu và biến trong mô hình. Một chuỗi thời gian trong JSON cũng chưa tự là giá trị thời gian đã được phân tích trong DMN.

Từ điển dữ liệu có thể ghi:

| Trường/khái niệm | Kiểu khái niệm | Bắt buộc khi nào? | Ý nghĩa |
|---|---|---|---|
| Mã lượt | Chuỗi định danh | Khi theo dõi một lượt | Phân biệt lượt với phiếu và bản gửi lại |
| Phiên bản đầu vào | Định danh theo thiết kế | Khi cần truy quyết định tới dữ liệu áp dụng | Không phải một số tiền hoặc cấp |
| Tiền | Số, đơn vị đồng | Khi đánh giá điều kiện tiền | Giá trị tại phiên bản áp dụng |
| Kết quả chứng từ | Tập mã có nghĩa | Sau công việc xác minh theo phạm vi; trước chọn cấp | Đủ/thiếu/chưa xác minh |
| Cấp yêu cầu | Tập hai cấp | Khi D2 được đánh giá trong miền đủ điều kiện | Kết luận mong đợi, không phải cấp thực tế |
| Lần phân công | Chuỗi định danh | Khi đã phân công | Nối lịch sử và mốc với đúng lần |

Cấp thực tế trong dữ liệu nguồn có thể có giá trị bất thường ngoài tập mong đợi. Khi đối soát, cần giữ giá trị gốc và trạng thái ánh xạ/bất nhất thay vì xóa bản ghi hoặc ép nó thành một cấp hợp lệ. Kiểu kết quả mong đợi và hợp đồng tiếp nhận dữ liệu thực tế có mục đích khác nhau.

## 9. Kiểu thời gian và khoảng thời gian cho đo chờ

Cần phân biệt mốc và khoảng:

| Dữ liệu | Ý nghĩa | Lưu ý |
|---|---|---|
| Lúc phân công | Một thời điểm | Có ngày, giờ và cơ sở múi giờ phù hợp |
| Lúc người nhận bắt đầu | Một thời điểm, chỉ có khi thực sự bắt đầu | Nối cùng lần phân công |
| Mốc chốt | Thời điểm báo cáo | Không phải mốc bắt đầu của lượt đang chờ |
| Chờ hoàn tất | Khoảng giữa phân công và bắt đầu | Chỉ có khi đã bắt đầu |
| Tuổi chờ mở | Khoảng từ phân công đến mốc chốt khi chưa bắt đầu | Báo riêng, không giả làm chờ hoàn tất |

Ví dụ cùng ngày, cùng cơ sở thời gian: phân công 09:20, bắt đầu 09:35 thì chờ 15 phút. Nếu đến 10:00 vẫn chưa bắt đầu, tuổi chờ mở 40 phút. Không dùng giá trị `0` thay cho mốc bắt đầu chưa có.

Một thời gian chờ bằng 0 có thể là giá trị hợp lệ nếu bắt đầu ngay lúc phân công. Điều đó khác số tiền 0 không hợp lệ. Không tái sử dụng ràng buộc số nguyên dương của tiền cho mọi đại lượng số.

Nếu chỉ có kiểu ngày, chưa đủ để đo chờ theo phút. Nếu các nguồn dùng múi giờ hoặc ý nghĩa timestamp khác nhau, phải làm rõ trước phép trừ. Khoảng âm là dấu hiệu cần đối soát thời gian/liên kết, không tự lấy trị tuyệt đối để làm báo cáo hợp lệ.

Thời điểm hệ thống nhận event không tự thay thế lúc hành vi xảy ra. Nếu event đến muộn, trùng hoặc sai thứ tự, cần đối soát nguồn và định danh trước kết luận.

## 10. Ví dụ độc lập về tập hợp và khóa dữ liệu

### Hoàn tiền

Đơn hàng giả lập 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nếu đầu vào cho phép tính là danh sách yêu cầu hoàn đã thực hiện thành công duy nhất, phải có cách nhận diện yêu cầu và điều kiện chọn phần tử.

Giả định hai yêu cầu duy nhất đã thành công, không có giao dịch khác:

- Danh sách nghiệp vụ có hai yêu cầu, không phải ba phần tử chỉ vì nhận ba bản tin.
- Tổng hoàn 500.000 đồng; giá trị còn lại 400.000 đồng.
- Không dùng mã đơn hàng đơn độc để coi mọi lần hoàn là trùng, cũng không dùng số tiền đơn độc làm khóa.

Một yêu cầu có thể có nhiều event vòng đời hợp lệ. Khóa yêu cầu, khóa event và số lần nhận cần được phân biệt. Không xóa mọi event cùng yêu cầu để “làm sạch danh sách”. Bài chưa cung cấp chính sách quyền/điều kiện hoàn mới nên không suy từ số còn lại thành được phép hoàn.

### API giao hàng

Sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Trong tình huống này đối soát theo mã vận đơn + mã sự kiện. Hợp đồng dữ liệu cần giữ hai thành phần khóa cùng nội dung và các mốc có ý nghĩa.

Cùng mã sự kiện ở hai vận đơn không tự là trùng; cùng cặp khóa khác nội dung cần đối soát. Mã sự kiện không tự là số thứ tự thời gian. Bản tin đến cuối không tự là trạng thái mới nhất, và thiếu event chưa chứng minh công việc không xảy ra.

Hai ví dụ độc lập với mẫu số phân luồng phiếu. Chúng cho thấy định nghĩa kiểu phần tử và đơn vị tập hợp quan trọng như kiểu số/chuỗi của từng trường.

## 11. Kiểm chứng hợp đồng dữ liệu bằng ca phân biệt

| Ca | Dữ liệu | Điều cần kiểm chứng |
|---|---|---|
| T01 | Số `20000000`, chứng từ đủ | D1 đạt; D2 cho giám đốc |
| T02 | Số `0` | Đúng kiểu số nhưng không đạt D1; không chọn cấp |
| T03 | Số `20000000.5` | Không nguyên, không chọn cấp |
| T04 | Số `20000000.0` | Nếu là giá trị số đúng nghĩa, vẫn nguyên; không loại vì cách hiển thị |
| T05 | Chuỗi `"20000000"` | Hợp đồng/chuyển đổi phải được làm rõ; không mặc định đã là số |
| T06 | 25 triệu và `MISSING` | Trả bổ sung trước chọn cấp |
| T07 | Tiền hợp lệ và `UNVERIFIED` | Chưa đủ căn cứ chọn cấp, không ép thành đủ/thiếu |
| T08 | Có phân công nhưng chưa có bắt đầu tại mốc chốt | Còn mở, tuổi chờ đúng; không tạo mốc bắt đầu giả |

Với dữ liệu sai kiểu hoặc không đọc được, tiêu chí chắc chắn trong phạm vi là không biến thành một đầu vào hợp lệ để phân cấp. Cách báo lỗi/trả/giữ cần đặc tả theo yêu cầu đã được xác nhận, không tự thêm từ chối vĩnh viễn.

Cần kiểm tra cả kiểu, miền, đơn vị, thời điểm và điều kiện bắt buộc. Một ca đúng kiểu vẫn có thể sai miền nghiệp vụ; một dữ kiện hợp lệ ở phiên bản cũ vẫn có thể không phù hợp quyết định hiện tại.

## 12. Bài thực hành

### Đề bài phần A: đặc tả dữ liệu

Hãy lập từ điển cho đầu vào D1/D2 và đầu ra D2, gồm tên, nghĩa, kiểu, miền, đơn vị, nguồn, tính bắt buộc và phần chưa xác nhận. Sau đó:

1. Phân biệt số `20000000`, chuỗi `"20.000.000"`, số `20000000.0` và số `20000000.5`.
2. Giải thích vì sao `number` không tự bảo đảm nguyên dương.
3. Chọn cách biểu diễn đủ/thiếu/chưa xác minh mà không làm mất nghĩa.
4. Giải thích vì sao `null` ở mốc bắt đầu của lượt còn chờ không đồng nghĩa chờ bằng 0.
5. Đặt tập đầu ra cấp và phân biệt với trạng thái đã duyệt hoặc người dùng cụ thể.
6. Chỉ ra những quy ước chuyển đổi/phiên bản cần xác nhận trước triển khai.

### Đề bài phần B: đo bằng dữ liệu thực thi

Có sáu lượt giả lập khác nhau. Số tiền là giá trị số, đơn vị đồng. Thời điểm cùng ngày và múi giờ, mốc chốt 10:00. Dữ liệu điều kiện và lần phân công đầu tiên được giả định đầy đủ; dấu “—” không phải 0.

| Lượt | Tiền | Kết quả chứng từ | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| I01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| I02 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 09:05 | 09:25 |
| I03 | 0 | Chưa kiểm tra vì tiền sai | Chưa chọn | — | — |
| I04 | 25.000.000 | Thiếu; trả trước chọn cấp | Chưa chọn | — | — |
| I05 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| I06 | 18.000.000 | Đủ; còn chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | — |

Không có mốc đúng cấp bắt đầu sau chuyển lại của I02. Bảng chưa có ai đã duyệt cuối cùng.

Thực hiện:

- Xác định lượt nào thuộc miền gọi D2 và đầu ra mong đợi.
- Tính tỷ lệ sai cấp lần đầu, dùng mẫu số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên.
- Tính chờ hoàn tất trung bình và tuổi chờ mở I06.
- Nêu trường vắng nào là đúng điều kiện quy trình, trường nào cần thêm để trả lời câu hỏi khác.
- Giải thích vì sao đầu ra cấp yêu cầu không thay thế cấp thực tế hoặc dữ liệu người đã duyệt.

### Gợi ý tự đối chiếu

**Kiểu/miền.** Số 20 triệu là giá trị để so ngưỡng; chuỗi cần quy ước chuyển đổi chưa được cung cấp. Số `20000000.0` vẫn có giá trị nguyên, còn `.5` không nguyên. D1 cần phân biệt sai kiểu/chưa đọc được với số đúng kiểu nhưng không hợp lệ. Không tự chuyển thiếu thành 0. Chứng từ có các trạng thái ý nghĩa riêng; đầu ra cấp chỉ gồm trưởng bộ phận/giám đốc trong miền đủ điều kiện, không phải đã duyệt hay người dùng cụ thể.

**Quyết định.** I01/I02/I05/I06 đủ điều kiện, cấp yêu cầu lần lượt trưởng bộ phận, giám đốc, giám đốc, trưởng bộ phận. I03 dừng do tiền sai, I04 thiếu phải trả trước chọn cấp. Kết quả chứng từ vắng ở I03 không tự là lỗi dữ liệu vì chưa cần thực hiện bước đó.

**Sai cấp.** I02 sai trong bốn lượt đủ điều kiện đã phân công, tỷ lệ 1/4 = 25%. Sửa sau không xóa sai lần đầu. I03/I04 không thuộc mẫu số đã chọn.

**Chờ.** Ba chờ hoàn tất 10, 20, 30 phút, trung bình 20 phút. I06 có tuổi chờ mở 40 phút tại 10:00, báo riêng; không điền 0 hoặc đưa 40 vào trung bình hoàn tất. Mốc bắt đầu vắng ở I06 phản ánh trạng thái còn chờ theo xác nhận, không phải số 0. Chưa có SLA để kết luận vi phạm thời hạn.

**Dữ liệu còn thiếu.** Muốn đo tới khi đúng cấp bắt đầu của I02 cần mốc sau chuyển, không lấy lúc người sai cấp bắt đầu. Muốn biết ai đã duyệt cuối cùng cần hành vi/danh tính/quyền ở thời điểm tương ứng. D2 chỉ cho cấp yêu cầu, không tạo dữ liệu thực tế đó.

## 13. Hoàn thiện hợp đồng trước khi viết logic chi tiết

Một hợp đồng dữ liệu đủ rõ trong phạm vi cần giúp người khác:

- Biết đầu vào nào được cung cấp và đầu ra nào được suy ra.
- Phân biệt kiểu cơ sở, miền nghiệp vụ, đơn vị và định dạng.
- Xác định trường bắt buộc theo điều kiện, không yêu cầu mốc chưa xảy ra.
- Xử lý thiếu/sai kiểu/chưa xác minh mà không tạo kết luận giả.
- Giữ tập kết quả và mã có nghĩa nhất quán.
- Liên kết đúng phiên bản và thời điểm cho quyết định/đối soát.
- Kiểm chứng ca biên và trường hợp không thuộc miền.

Khi thay kiểu hoặc ý nghĩa một trường, cần xem lại decision, lời gọi, bảng quy tắc, quy trình, ca và báo cáo sử dụng nó. Đổi tên hiển thị khác đổi đơn vị, miền hoặc ý nghĩa trạng thái; những thay đổi sau có thể làm thay kết quả dù bảng ngưỡng giữ nguyên.

Đầu vào và đầu ra rõ giúp logic quyết định có cùng nghĩa với nghiệp vụ. Kiểu dữ liệu là một phần của việc bảo đảm nghĩa đó, cùng với đơn vị, nguồn, phiên bản và điều kiện sử dụng — không phải chỉ một nhãn kỹ thuật chọn sau cùng.