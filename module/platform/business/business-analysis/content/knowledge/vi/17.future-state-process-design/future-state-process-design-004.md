# Phân bổ công việc giữa con người, hệ thống và đối tác

Thiết kế quy trình To-Be cần xác định công việc nào do con người thực hiện, công việc nào được hệ thống hỗ trợ và công việc nào thuộc đối tác. Nếu chỉ gắn nhãn “tự động” hoặc “thuê ngoài”, mô hình vẫn chưa giải thích ai có quyền quyết định, ai giữ dữ liệu, ai xử lý khi có lỗi và bên nào chịu trách nhiệm phối hợp đến kết quả cuối.

Bài học hướng dẫn phân bổ công việc theo bản chất hoạt động, thẩm quyền và ranh giới phối hợp. Tình huống chính là duyệt phiếu đề nghị chi. Một tình huống giao hàng độc lập được dùng để thực hành ranh giới với đối tác khi sự kiện API đến sai thứ tự, gửi trùng hoặc chưa nhận được.

Hai tình huống không phải các bước của cùng một quy trình. Các vai trò, trạng thái và cơ chế hỗ trợ được đề xuất trong bài là giả định thiết kế thực hành, cần được xác nhận khi áp dụng thực tế.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt người thực hiện, bên ra quyết định, đầu mối chịu trách nhiệm và nguồn dữ liệu.
- Chọn công việc phù hợp cho con người, hệ thống hoặc đối tác theo tiêu chí rõ ràng.
- Thiết kế bàn giao với điều kiện đầu vào, đầu ra và cách xử lý kết quả chưa rõ.
- Giữ thẩm quyền duyệt khi tự động hóa kiểm tra và định tuyến.
- Xác định trách nhiệm nhận, đối soát và xử lý sự kiện đối tác.
- Viết yêu cầu và tiêu chí kiểm tra cho cả đường thuận lợi lẫn trường hợp lỗi.
- Đo thời gian chờ và sai cấp mà không để cơ chế hỗ trợ che mất lỗi ban đầu.

## 2. Phân bổ công việc có nhiều chiều

Một hoạt động cần được nhìn qua ít nhất bốn câu hỏi:

| Chiều phân tích | Câu hỏi | Ví dụ |
|---|---|---|
| Thực hiện | Ai hoặc thành phần nào làm thao tác? | Hệ thống kiểm tra số tiền |
| Quyết định | Ai hoặc quy tắc nào xác định kết quả nghiệp vụ? | Cấp đúng thẩm quyền xem xét và quyết định phiếu |
| Trách nhiệm phối hợp | Ai theo dõi để công việc có nơi nhận và kết quả? | Vai trò điều phối các phiếu chưa rõ đầu mối |
| Dữ liệu và bằng chứng | Thông tin nào là căn cứ, được ghi nhận ở đâu? | Phiên bản phiếu, kết quả kiểm tra, lịch sử phân công |

Hệ thống có thể thực hiện một task nhưng quy tắc và trách nhiệm vận hành vẫn cần vai trò tổ chức xác định. Một đối tác có thể thực hiện công việc ngoài doanh nghiệp, còn doanh nghiệp vẫn cần đầu mối theo dõi giao tiếp và xử lý bất thường theo phạm vi đã thống nhất.

Không gộp cả bốn câu hỏi vào một cột “người phụ trách”. Nếu ghi “hệ thống phụ trách duyệt”, người đọc không biết đó là phân công tự động hay tự quyết định chấp thuận khoản chi.

## 3. Tiêu chí chọn nơi thực hiện công việc

### 3.1. Đánh giá bản chất của task

| Tiêu chí | Gợi ý phân bổ | Điều phải kiểm tra |
|---|---|---|
| Quy tắc rõ, dữ liệu có cấu trúc, lặp lại nhiều | Hệ thống có thể thực hiện hoặc hỗ trợ | Dữ liệu đủ tin cậy, quy tắc được xác nhận, có xử lý lỗi |
| Cần giải thích ngữ cảnh, đánh giá chứng cứ hoặc giải quyết mâu thuẫn | Con người có chuyên môn thường cần tham gia | Quyền quyết định, thông tin cung cấp và cách ghi kết quả |
| Cần năng lực thực hiện ngoài ranh giới tổ chức | Đối tác có thể thực hiện | Phạm vi cam kết, dữ liệu bàn giao, cách xác nhận và đối soát |
| Kết quả có thể chưa rõ sau gián đoạn | Cần cơ chế tra cứu, đối chiếu và xử lý ngoại lệ | Không suy từ timeout thành thất bại chắc chắn |
| Hoạt động thuộc một thẩm quyền đã quy định | Giữ người/vai trò hoặc cơ chế được phép quyết định | Không cấp thêm quyền chỉ vì có thể tự động hóa |

Đây là các hướng cân nhắc, không phải công thức “task lặp lại luôn giao hệ thống” hoặc “task quan trọng luôn phải làm thủ công”. Một công việc có thể được chia thành phần kiểm tra có cấu trúc và phần đánh giá cần con người.

### 3.2. Khả năng kỹ thuật không tự tạo căn cứ nghiệp vụ

Hệ thống có thể đọc số tiền và gợi ý nơi nhận, nhưng vẫn phải tuân thủ thứ tự kiểm tra. Có thể gửi yêu cầu đến đối tác không có nghĩa đối tác đã chấp nhận hoặc hoàn tất công việc. Có thể tự động điền trường “đã duyệt” không chứng minh đã có quyết định hợp lệ.

BA cần phân biệt:

- Điều hệ thống làm được.
- Điều nghiệp vụ cho phép làm.
- Điều đã có dữ liệu đủ để làm.
- Điều cần bằng chứng để xác minh sau khi làm.

### 3.3. Cùng một task có thể có các phương án phân bổ

Ví dụ, phân công phiếu có thể do kế toán thực hiện dựa trên quy tắc hoặc do hệ thống áp dụng quy tắc sau khi đầu vào đủ điều kiện. Cả hai phương án đều phải giữ đúng ngưỡng, ghi nhận nơi nhận và xử lý được phân công sai.

Lựa chọn nên dựa trên khối lượng, mức biến động, nguồn lỗi, khả năng triển khai và cách vận hành. Không cần tạo thêm một đối tác chỉ để thực hiện công việc mà chưa có lý do cần đưa ra ngoài.

## 4. Mô tả bàn giao thay vì chỉ đặt tên bên tham gia

Mỗi ranh giới bàn giao nên có các nội dung:

| Thành phần | Nội dung cần rõ |
|---|---|
| Đơn vị công việc | Mã phiếu, yêu cầu hoặc vận đơn nào? |
| Điều kiện gửi | Đầu vào nào đã được kiểm tra? |
| Yêu cầu | Bên nhận cần thực hiện việc gì? |
| Kết quả mong đợi | Bằng chứng nào cho biết đã nhận hoặc đã hoàn tất? |
| Người/bên nhận | Vai trò hoặc dịch vụ cụ thể nào trong phạm vi mô hình? |
| Dữ liệu đi kèm | Phiên bản, trạng thái và căn cứ liên quan |
| Khi chưa rõ kết quả | Ai tra cứu, đối soát và quyết định bước tiếp theo? |
| Khi trả lại | Lý do, nơi sửa và cách gửi lại được ghi ra sao? |

“Đã gửi” không đồng nghĩa “đã làm xong”. Cần phân biệt tiếp nhận, chấp nhận xử lý, bắt đầu thực tế và kết quả cuối.

Một hệ thống điều phối không nhất thiết phải sở hữu mọi dữ liệu nghiệp vụ của mọi bên. Nó cần đủ thông tin để biết trạng thái phối hợp và giữ tham chiếu đến căn cứ phù hợp.

## 5. Tình huống chính: duyệt phiếu đề nghị chi

### 5.1. Dữ kiện bắt buộc

Mọi phương án phân bổ phải giữ:

1. Kiểm tra số tiền trước: phải là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Phân công đúng cấp chưa phải chấp thuận khoản chi. Dữ kiện không cung cấp quy tắc tự duyệt, ủy quyền, SLA hoặc danh mục chứng từ cụ thể.

### 5.2. Phương án phân bổ giả định

Bài đề xuất một phương án để phân tích:

- Người đề nghị lập, sửa và bổ sung dữ liệu.
- Hệ thống kiểm tra tính hợp lệ của số tiền theo hợp đồng nhận đầu vào đã thống nhất.
- Kế toán tiếp nhận xác nhận tính đầy đủ của chứng từ theo tiêu chí được nghiệp vụ xác nhận.
- Hệ thống chỉ xác định và phân công cấp sau khi đã đủ điều kiện.
- Trưởng bộ phận hoặc giám đốc xem xét và quyết định.
- Một vai trò điều phối do doanh nghiệp xác nhận theo dõi các phiếu chưa có nơi nhận hoặc có bất thường.

Đây là phương án To-Be giả định. Chưa có căn cứ để đưa đối tác ngoài vào quy trình duyệt nội bộ này.

### 5.3. Bảng phân bổ

| Công việc | Bên thực hiện trong phương án | Quyền/kết quả nghiệp vụ | Bằng chứng cần giữ |
|---|---|---|---|
| Lập và gửi phiếu | Người đề nghị | Cung cấp dữ liệu và hồ sơ hiện có | Mã phiếu, lần gửi, số tiền đầu vào |
| Kiểm tra số tiền | Hệ thống | Kết luận hợp lệ hoặc không hợp lệ theo quy tắc | Giá trị kiểm tra, kết quả, thời điểm |
| Sửa số tiền | Người đề nghị | Cung cấp giá trị đúng, gửi kiểm tra lại | Phiên bản mới và quan hệ với bản trước |
| Kiểm tra chứng từ | Kế toán, có thể được hệ thống hỗ trợ | Xác nhận đủ/thiếu theo tiêu chí đã chốt | Kết quả gắn đúng bộ chứng từ và phiên bản |
| Bổ sung chứng từ | Người đề nghị | Đáp ứng yêu cầu bổ sung | Yêu cầu, nội dung đáp ứng, lần gửi lại |
| Xác định cấp | Hệ thống sau khi đủ điều kiện | Áp dụng ngưỡng; không quyết định đồng ý chi | Đầu vào và cấp theo quy tắc |
| Phân công | Hệ thống theo cơ chế đã thống nhất | Đưa việc đến vai trò đúng | Cấp thực nhận, thời điểm, lần đầu và lần sửa |
| Xem xét và quyết định | Trưởng bộ phận hoặc giám đốc | Quyết định trong thẩm quyền | Người thực tế, vai trò, bắt đầu và hoàn tất |
| Theo dõi bất thường | Vai trò điều phối được xác nhận | Tìm nơi nhận, làm rõ sai lệch | Vấn đề, người xử lý và kết quả |

Hệ thống có thể kiểm tra sự hiện diện của tệp hoặc trường dữ liệu, nhưng việc đó chưa đồng nghĩa đã xác nhận đầy đủ và phù hợp về mặt nghiệp vụ. Nếu muốn tự động hóa một phần kiểm tra chứng từ, cần đặc tả tiêu chí và giới hạn chính xác.

Không điền sẵn giám đốc cho phiếu 20 triệu còn thiếu chứng từ. Dữ liệu đủ để biết một ngưỡng không làm mất điều kiện phải bổ sung trước khi chọn cấp.

## 6. Thiết kế luồng và ranh giới trách nhiệm

Sơ đồ chữ sau minh họa logic, **không phải bản vẽ đầy đủ ký pháp BPMN**:

```text
[Người đề nghị] Gửi phiếu
    -> [Hệ thống] Kiểm tra số tiền
       -> Không hợp lệ: trả sửa -> người đề nghị gửi lại
       -> Hợp lệ:
          [Kế toán] Kiểm tra chứng từ
             -> Thiếu: yêu cầu bổ sung -> người đề nghị gửi lại
             -> Đủ:
                [Hệ thống] Xác định và phân công cấp
                   -> < 20 triệu: [Trưởng bộ phận] xem xét, quyết định
                   -> >= 20 triệu: [Giám đốc] xem xét, quyết định
                -> [Hệ thống] Ghi nhận và cung cấp kết quả
```

Sau sửa hoặc bổ sung, dữ liệu hiện tại được kiểm tra lại từ số tiền trước. Nếu có thay đổi số tiền, không dùng cấp tính từ phiên bản cũ.

Khi dựng BPMN, các vai trò và hoạt động nội bộ có thể thuộc một pool doanh nghiệp, với lane phù hợp. Sequence flow mô tả thứ tự trong pool. Không tự tạo pool riêng cho hệ thống chỉ vì nó là phần mềm, hoặc message flow giữa hai lane chỉ vì có thông báo.

Nếu có một đối tác thực sự với quy trình riêng, pool và message flow có thể mô tả giao tiếp. Ranh giới đó cần xuất phát từ phạm vi cộng tác, không từ cách trang trí sơ đồ.

### Các tình huống cần giữ trách nhiệm rõ

| Tình huống | Hành động phù hợp với phạm vi bài |
|---|---|
| Số tiền không hợp lệ | Trả để sửa theo giả định, chưa chọn cấp |
| Chứng từ chưa đủ hoặc chưa thể kết luận | Làm rõ/bổ sung, chưa coi là đủ điều kiện |
| Chưa có người khả dụng ở đúng cấp | Giữ việc ở đúng phạm vi thẩm quyền và làm rõ điều phối |
| Phát hiện sai cấp | Ghi lịch sử, sửa có căn cứ; không xóa lần đầu |
| Cơ chế hỗ trợ gặp lỗi | Dùng cách xử lý tạm thời đã được thống nhất, vẫn giữ quy tắc |
| Người đã bắt đầu nhưng thiếu dấu thời gian | Báo thiếu dữ liệu; không gán thời gian chờ bằng 0 |

Không tự chuyển phiếu sang cấp khác hoặc tự chấp thuận chỉ vì người đúng cấp chưa phản hồi. Các cơ chế thay thế hoặc chuyển cấp phải có quy tắc được xác nhận.

## 7. Đo kết quả của việc phân bổ

Bài sử dụng:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa phiếu vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

“Đủ điều kiện” là số tiền nguyên dương và đủ chứng từ tại lúc liên quan. Sửa cấp sau đó không xóa sai lệch lần đầu. Phiếu chưa đủ điều kiện mà đã phân công là lỗi kiểm soát đầu vào riêng, không đưa vào mẫu số sai cấp này.

Mẫu số bằng 0 thì tỷ lệ chưa xác định. Phiếu chưa bắt đầu tại mốc chốt cần báo tuổi hàng đợi. Phiếu đã bắt đầu nhưng thiếu mốc cần báo thiếu dữ liệu. Mốc hoàn tất quyết định không thay mốc bắt đầu. Thời gian bổ sung trước phân công không gộp vào chờ duyệt.

Khi một hệ thống thực hiện phân công, trách nhiệm phân tích lỗi vẫn cần rõ: kiểm tra dữ liệu đầu vào, quy tắc, phiên bản cấu hình, nguồn thao tác và bằng chứng. Không chỉ ghi “lỗi hệ thống” rồi kết thúc điều tra.

## 8. Tình huống độc lập: phối hợp với đối tác giao hàng

Tình huống này dùng để phân tích ranh giới doanh nghiệp–đối tác, không phải bước sau duyệt chi và không dùng số liệu của phiếu chi.

### 8.1. Phạm vi giả định

- Đối tác vận chuyển phát sinh các sự kiện giao hàng.
- Hệ thống nội bộ tiếp nhận và tạo trạng thái theo dõi phục vụ người dùng.
- Con người xử lý các trường hợp mâu thuẫn hoặc thiếu căn cứ mà quy tắc chưa giải quyết được.
- Đối tác cung cấp lịch sử sự kiện để đối soát theo mã vận đơn và mã sự kiện.
- Mỗi sự kiện có thời điểm xảy ra; hệ thống nội bộ ghi riêng thời điểm nhận.

Tên trạng thái và chuỗi sự kiện bên dưới là quy ước dữ liệu học tập. Thực tế có thể có trả hàng, sửa trạng thái hoặc các nhánh khác; cần hợp đồng dữ liệu và quy tắc trạng thái được xác nhận, không mặc định mọi giao hàng đều là một chuỗi tuyến tính.

### 8.2. Phân bổ công việc

| Công việc | Hệ thống nội bộ | Đối tác | Con người/đầu mối nghiệp vụ |
|---|---|---|---|
| Phát sinh sự kiện vận chuyển | Tiếp nhận, không tự bịa sự kiện vật lý | Tạo dữ kiện trong phạm vi nguồn đã thống nhất | Làm rõ tranh chấp hoặc nghi vấn |
| Định danh sự kiện | Dùng khóa thống nhất để liên kết | Giữ mã ổn định qua các lần gửi lại | Xác nhận cách hiểu nếu mã hoặc phạm vi không rõ |
| Gửi lại khi giao tiếp lỗi | Tiếp nhận lại có kiểm soát trùng | Gửi lại theo cơ chế đã thống nhất | Theo dõi bất thường nếu cần |
| Cập nhật trạng thái nội bộ | Áp dụng quy tắc trạng thái và thời gian | Cung cấp ý nghĩa, thứ tự hoặc phiên bản theo hợp đồng | Quyết định xử lý trường hợp chưa có quy tắc |
| Đối soát sự kiện chưa nhận | So lịch sử cục bộ với nguồn tham chiếu | Cung cấp lịch sử/tra cứu phù hợp | Xử lý chênh lệch chưa giải quyết được |
| Thông báo người dùng | Cung cấp trạng thái đã xác minh theo thiết kế | Cung cấp căn cứ trong phạm vi hợp tác | Giải thích trường hợp đặc biệt |

Bên tạo dữ liệu và bên giữ bản hiển thị có trách nhiệm khác nhau. Hệ thống nội bộ chịu trách nhiệm không đếm trùng và không diễn giải sai dữ liệu đã nhận. Đối tác chịu trách nhiệm về những thông tin và dịch vụ đã thống nhất. Cách phân định cuối cùng cần nằm trong phạm vi hợp tác được xác nhận.

Đưa công việc cho đối tác không làm mất nhu cầu theo dõi kết quả và xử lý ngoại lệ ở phía doanh nghiệp.

### 8.3. Dữ liệu tối thiểu của sự kiện

| Trường | Mục đích |
|---|---|
| Mã vận đơn | Gắn sự kiện với đúng đơn vị vận chuyển |
| Mã sự kiện | Nhận biết sự kiện nghiệp vụ, giữ ổn định khi gửi lại |
| Loại/nội dung sự kiện | Xác định ý nghĩa nghiệp vụ |
| Thời điểm xảy ra | Hiểu lịch sử thực tế của sự kiện |
| Thời điểm nhận | Biết độ trễ tiếp nhận và thứ tự các lần gửi đến |
| Nguồn và tham chiếu hợp đồng dữ liệu nếu cần | Giải thích mã và quy tắc dùng để diễn giải |
| Dấu vết tiếp nhận/xử lý | Phân biệt đã nhận, đã xử lý và đã đưa vào trạng thái hiển thị |

Trong bài, khóa nhận biết là **(mã vận đơn, mã sự kiện)**. Không dùng thời điểm nhận hoặc riêng tên trạng thái để xác định trùng.

Một sự kiện gửi hai lần vẫn là một sự kiện nghiệp vụ nếu có cùng khóa và cùng nội dung hợp lệ. Nếu cùng khóa nhưng nội dung mâu thuẫn, không âm thầm bỏ qua như bản trùng bình thường; cần ghi bất thường và làm rõ với nguồn.

## 9. Đối soát sự kiện đến sai thứ tự, trùng và chưa nhận

### 9.1. Dữ liệu tiếp nhận cục bộ

Tất cả sự kiện thuộc vận đơn **VD-01**, trong cùng một ngày.

| Lần nhận | Mã sự kiện | Nội dung | Xảy ra | Nhận tại nội bộ |
|---|---|---|---|---|
| 1 | E01 | Tiếp nhận vận chuyển | 09:00 | 09:01 |
| 2 | E04 | Giao thành công | 09:30 | 09:31 |
| 3 | E02 | Đã lấy hàng | 09:10 | 09:40 |
| 4 | E04 | Giao thành công, cùng nội dung với lần 2 | 09:30 | 09:42 |

Snapshot lịch sử của đối tác tại **10:00** có:

| Mã sự kiện | Nội dung | Xảy ra |
|---|---|---|
| E01 | Tiếp nhận vận chuyển | 09:00 |
| E02 | Đã lấy hàng | 09:10 |
| E03 | Đang giao | 09:20 |
| E04 | Giao thành công | 09:30 |

Snapshot đối tác là nguồn tham chiếu đã được cung cấp cho bài thực hành. Nhờ nguồn này mới có thể xác định E03 chưa có trong dữ liệu nội bộ tại mốc đối soát. Không suy ra một sự kiện thất lạc chỉ vì nhìn thấy mã E02 rồi E04.

### 9.2. Cách phân chia xử lý

**Đối với gửi trùng E04:** hệ thống dùng khóa VD-01/E04 để nhận biết hai lần truyền của cùng sự kiện. Giữ dấu vết hai lần nhận nếu cần nhưng không tạo hai lần giao thành công trong dữ liệu nghiệp vụ.

**Đối với E02 đến sau E04:** hệ thống giữ E02 trong lịch sử đúng thời điểm xảy ra. Theo chuỗi trạng thái của bài, không đưa trạng thái hiện tại từ “giao thành công” lùi thành “đã lấy hàng” chỉ vì E02 được nhận muộn hơn. Quy tắc trạng thái thực tế phải dựa trên hợp đồng và ngữ nghĩa, không chỉ dùng “bản nhận cuối thắng”.

**Đối với E03 chưa nhận:** hệ thống đối chiếu theo khóa với snapshot, đề nghị tra cứu hoặc nhận bù theo cơ chế đã thống nhất. Đối tác cung cấp dữ kiện gốc. Con người xử lý nếu dữ liệu không truy hồi được, nguồn mâu thuẫn hoặc ý nghĩa chưa rõ. Không tự tạo E03 bằng thời điểm ước đoán rồi coi đó là bằng chứng gốc.

“Chưa nhận tại 10:00” không chứng minh sự kiện đã mất vĩnh viễn. Báo chênh lệch theo mốc đối soát và theo dõi kết quả khôi phục.

### 9.3. Kết quả kỹ thuật và kết quả nghiệp vụ

Một xác nhận tiếp nhận thông điệp chỉ có nghĩa theo hợp đồng tiếp nhận tương ứng. Nó không tự chứng minh hàng đã giao hoặc trạng thái nội bộ đã cập nhật xong.

Nếu gửi một yêu cầu mà hết thời gian chờ phản hồi, cần xác định kết quả thực tế bằng tra cứu/đối soát phù hợp. Không tự kết luận bên kia chưa thực hiện rồi gửi một yêu cầu nghiệp vụ mới không liên kết với yêu cầu cũ.

Trong BPMN, có thể dùng pool doanh nghiệp và pool đối tác, message flow giữa phần tử gửi/nhận phù hợp. Sequence flow vẫn nằm trong từng process. Data association và một kho dữ liệu chung không thay thế cơ chế giao tiếp, xác nhận và trách nhiệm đối soát.

## 10. Thiết kế trách nhiệm khi có lỗi

| Loại vấn đề | Việc hệ thống có thể làm theo thiết kế | Việc cần bên khác hoặc con người |
|---|---|---|
| Dữ liệu phiếu không hợp lệ | Chặn đường đi, ghi kết quả, phản hồi | Người đề nghị sửa |
| Chứng từ chưa đủ rõ | Giữ trạng thái cần làm rõ, chưa chọn cấp | Vai trò chuyên môn đánh giá; người đề nghị bổ sung |
| Phân công sai | Ghi cảnh báo và lịch sử, hỗ trợ sửa theo cơ chế được phép | Đầu mối kiểm tra nguyên nhân và xác nhận cách xử lý |
| Sự kiện đối tác trùng | Liên kết cùng khóa, không lặp tác động nghiệp vụ | Làm rõ nếu nội dung cùng khóa mâu thuẫn |
| Sự kiện đến muộn | Lưu lịch sử và áp dụng quy tắc trạng thái | Làm rõ ngoại lệ hoặc thay đổi ý nghĩa chưa có quy tắc |
| Thiếu sự kiện so với nguồn đối chiếu | Phát hiện chênh lệch, tra cứu/nhận bù theo cơ chế | Đối tác cung cấp nguồn; đầu mối giải quyết thiếu căn cứ |
| Chưa rõ kết quả yêu cầu | Giữ trạng thái chưa xác nhận, tra cứu có liên kết | Quyết định xử lý nếu kết quả vẫn mâu thuẫn |

Các chu kỳ thử lại, thời hạn nhắc việc hoặc ngưỡng chuyển xử lý cần được xác nhận. Không tự đặt 24 giờ, một số lần thử hoặc quyền thay thế trong khi dữ kiện chưa cung cấp.

Đầu mối xử lý ngoại lệ cần biết phạm vi quyền của mình. Việc phụ trách đối soát không mặc nhiên cho phép sửa dữ kiện gốc của đối tác hoặc ra quyết định thay cấp duyệt.

## 11. Viết yêu cầu và tiêu chí nghiệm thu theo ranh giới

Một yêu cầu nên chỉ rõ điều kiện, bên thực hiện, dữ liệu và kết quả, thay vì chỉ ghi “tích hợp đối tác” hoặc “tự động xử lý”.

| Yêu cầu minh họa | Tiêu chí có thể đối chiếu |
|---|---|
| Chỉ xác định cấp sau đủ điều kiện | Phiếu 20 triệu thiếu chứng từ chưa có cấp được chọn |
| Áp dụng ngưỡng đúng | 19.999.999 đồng đủ chứng từ đến trưởng bộ phận; 20 triệu đủ chứng từ đến giám đốc |
| Giữ lịch sử phân công | Sửa cấp không làm mất cấp và thời điểm lần đầu |
| Phân biệt bắt đầu và hoàn tất | Có thể tính chờ bằng mốc bắt đầu thực tế, không dùng quyết định thay thế |
| Nhận biết sự kiện trùng của đối tác | Hai lần VD-01/E04 chỉ tạo một sự kiện nghiệp vụ |
| Xử lý sự kiện muộn theo ngữ nghĩa | Nhận E02 sau E04 không làm lùi trạng thái theo quy tắc của bài |
| Đối soát với nguồn tham chiếu | Phát hiện VD-01/E03 chưa có cục bộ tại 10:00 từ snapshot đã cho |
| Giữ phần chưa biết | Chưa đủ căn cứ thì báo chưa xác nhận, không tự đánh dấu hoàn thành |

Các tiêu chí dữ liệu và lỗi cần đi cùng đường thuận lợi. Nếu chỉ thử “gửi một lần, nhận đúng thứ tự”, chưa đánh giá được ranh giới đối tác đã được mô tả.

Vai trò xác nhận quy tắc nghiệp vụ, bên triển khai xử lý kỹ thuật và bên vận hành cần có cùng cách hiểu về kết quả.

## 12. Thực hành

Phần này chỉ chứa đề bài. Hãy tự thực hiện trước khi đọc phần tự đối chiếu.

### Bài 1. Phân bổ công việc duyệt chi

Theo phương án giả định ở mục 5:

1. Chỉ ra bên thực hiện và bên có quyền quyết định cho kiểm tra số tiền, kiểm tra chứng từ, xác định cấp và quyết định phiếu.
2. Nêu vì sao kiểm tra có tệp đính kèm chưa luôn bằng xác nhận đủ chứng từ nghiệp vụ.
3. Mô tả đường đi cho các phiếu: số tiền 0; số tiền 19.500.000,5 đồng; 19.999.999 đồng đủ chứng từ; 20.000.000 đồng đủ; 20.000.000 đồng thiếu.
4. Đề xuất thông tin bàn giao từ kế toán sang cơ chế phân công.
5. Nêu hai chính sách còn cần xác nhận trước khi hoàn thiện thiết kế, không tự viết câu trả lời.

### Bài 2. Tính chỉ số phối hợp

Dữ liệu độc lập dưới đây thuộc cùng ngày, theo giờ lịch. Chốt lúc 10:00. Số tiền và chứng từ là dữ liệu tại lần phân công đầu.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp lần đầu | Phân công | Bắt đầu xem xét |
|---|---:|---|---|---|---|
| H01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| H02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:25 |
| H03 | 25.000.000 | Đủ | Giám đốc | 09:20 | Chưa bắt đầu tại 10:00 |
| H04 | 20.000.000 | Thiếu | Giám đốc | 09:30 | Chưa bắt đầu tại 10:00 |

H02 được sửa sang giám đốc lúc 09:10; chưa có người duyệt nào bắt đầu trước 09:25.

Yêu cầu:

1. Tính tỷ lệ sai cấp theo quy ước ở mục 7.
2. Tính chờ đã kết thúc cho các phiếu đủ điều kiện có đủ mốc và trung bình.
3. Báo riêng H03 và H04.
4. Nêu dữ liệu cần thêm để biết sai ở phân công do quy tắc, dữ liệu hay thao tác.
5. Giải thích vì sao việc đưa phân công cho hệ thống chưa đủ để bỏ theo dõi sai cấp.

### Bài 3. Phân công xử lý sự kiện đối tác

Dùng VD-01 ở mục 9.

Yêu cầu:

1. Tính số lần nhận và số sự kiện nghiệp vụ duy nhất đang có cục bộ.
2. Chỉ ra gửi trùng, đến sai thứ tự và sự kiện chưa nhận so với snapshot.
3. Nêu việc của hệ thống nội bộ, đối tác và đầu mối con người cho mỗi vấn đề.
4. Giải thích vì sao không dùng thứ tự nhận để ghi đè trạng thái.
5. Nếu E04 lần nhận thứ hai có nội dung khác lần đầu, đề xuất cách phân loại mà không tự kết luận một bản đúng.

## 13. Tự đối chiếu

### Đối chiếu Bài 1

Hệ thống có thể kiểm tra số tiền theo quy tắc đã chốt. Kế toán xác nhận chứng từ trong phương án thực hành. Hệ thống xác định cấp sau đủ điều kiện. Trưởng bộ phận hoặc giám đốc mới thực hiện xem xét và quyết định trong phạm vi thẩm quyền.

Một tệp tồn tại chưa chứng minh đúng loại, đúng nội dung hoặc gắn với đúng phiếu. Mức kiểm tra có thể tự động hóa cần tiêu chí rõ và bằng chứng phù hợp; không tự coi phát hiện tệp là kết luận đủ hồ sơ.

| Trường hợp | Đường đi |
|---|---|
| 0 đồng | Không hợp lệ, phản hồi sửa, chưa chọn cấp |
| 19.500.000,5 đồng | Có phần thập phân, không hợp lệ, không làm tròn |
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận |
| 20.000.000 đồng, đủ chứng từ | Giám đốc |
| 20.000.000 đồng, thiếu chứng từ | Trả bổ sung trước khi chọn cấp |

Bàn giao từ xác nhận đầu vào sang phân công cần mã phiếu, phiên bản, số tiền đã xác thực, kết quả chứng từ, bằng chứng đủ điều kiện và thời điểm. Cơ chế phân công giữ cấp thực nhận và lịch sử.

Các nội dung cần xác nhận có thể là danh mục chứng từ, chính sách tự duyệt, ủy quyền hoặc lịch xử lý. Chỉ nêu câu hỏi, không biến chúng thành chính sách đã có.

### Đối chiếu Bài 2

H01, H02 và H03 là ba phiếu đủ điều kiện đã phân công. H02 sai cấp lần đầu vì đúng 20 triệu phải đến giám đốc:

```text
Tỷ lệ sai cấp = 1 / 3 × 100% ≈ 33,33%
```

H04 thiếu chứng từ mà đã phân công là lỗi kiểm soát đầu vào riêng. Không tính H04 vào tử số hoặc mẫu số sai cấp theo định nghĩa, dù giám đốc tương ứng với ngưỡng tiền sau khi đủ điều kiện.

Chờ đã kết thúc:

- H01: 09:10 − 09:00 = 10 phút.
- H02: 09:25 − 09:05 = 20 phút.
- Trung bình trên hai phiếu này: 15 phút.

Với H02, nếu chỉ đo sau sửa 09:10 đến 09:25 sẽ còn 15 phút và bỏ 5 phút trước sửa. Cần giữ mốc lần đầu để đo tổng chờ trước xem xét theo quy ước.

H03 đủ điều kiện đang chờ, tuổi hàng đợi là 40 phút tại 10:00. Chưa có khoảng chờ kết thúc để đưa vào trung bình. H04 được báo riêng ở lỗi đầu vào, không gộp thành phiếu đủ điều kiện đang chờ.

Để phân tích nguyên nhân sai, cần nguồn tạo phân công, dữ liệu và phiên bản tại lúc đó, quy tắc/cấu hình được áp dụng, người hoặc thành phần thực hiện và lịch sử sửa. Một hệ thống vẫn có thể nhận dữ liệu sai hoặc áp dụng quy tắc sai; vì thế cần theo dõi kết quả thực tế.

### Đối chiếu Bài 3

Dữ liệu cục bộ có bốn lần nhận nhưng ba sự kiện nghiệp vụ duy nhất: E01, E02, E04, đều thuộc VD-01.

- E04 lần nhận 4 là gửi trùng của lần 2 theo khóa và nội dung đã cho.
- E02 xảy ra 09:10 nhưng nhận 09:40, sau E04 xảy ra 09:30 và nhận 09:31: có đến sai thứ tự.
- E03 có trong snapshot đối tác tại 10:00 nhưng chưa có cục bộ: chênh lệch cần truy hồi/đối soát.

Hệ thống nội bộ nhận biết trùng, giữ lịch sử và áp dụng quy tắc trạng thái. Đối tác giữ định danh ổn định, cung cấp lịch sử và dữ kiện gốc để nhận bù. Đầu mối con người xử lý trường hợp mâu thuẫn hoặc thiếu căn cứ mà cơ chế tự động chưa giải quyết được.

Thứ tự nhận phản ánh giao tiếp, không phải thứ tự xảy ra. Dùng “nhận cuối thắng” sẽ đưa trạng thái từ giao thành công về đã lấy hàng trong ví dụ. Cần ngữ nghĩa và quy tắc chuyển trạng thái được xác nhận; không chỉ đổi sang một quy tắc thời gian chung mà bỏ qua các ngoại lệ thực tế.

Nếu cùng VD-01/E04 nhưng nội dung khác, phân loại là mâu thuẫn cùng khóa, giữ dấu vết hai bản và làm rõ theo hợp đồng dữ liệu/nguồn. Không âm thầm bỏ bản sau hoặc ghi đè bản trước khi chưa biết ý nghĩa.

## 14. Hoàn thiện thiết kế phân bổ công việc

Một thiết kế có thể triển khai cần chỉ rõ công việc, đầu vào, kết quả, bên thực hiện, thẩm quyền quyết định, dữ liệu và cách xử lý bất thường. Bảng trách nhiệm phải nhất quán với sơ đồ, yêu cầu và tiêu chí nghiệm thu.

Khi đánh giá phương án, xem cả năng lực thực hiện và khả năng phối hợp: công việc có đến đúng nơi, người dùng có biết việc tiếp theo, kết quả có kiểm chứng được và ngoại lệ có đầu mối không. Tăng tự động hóa hoặc đưa thêm công việc cho đối tác chỉ có giá trị khi chuỗi trách nhiệm và kết quả nghiệp vụ vẫn rõ ràng.
