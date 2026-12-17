# Ghi nhận giả định, giới hạn, phụ thuộc và câu hỏi chưa được giải đáp

Trong giai đoạn xác định vấn đề và phạm vi, BA hiếm khi có đủ mọi thông tin. Có điều nhóm tạm coi là đúng để tiếp tục; có giới hạn đã được quyết định; có đầu vào phải chờ bên khác; có câu hỏi chưa ai trả lời. Nếu ghi chung tất cả vào cột “ghi chú”, người đọc khó biết điều gì đang có hiệu lực, điều gì cần kiểm tra và phần việc nào chưa được phép cam kết.

Bài học thuộc chương **Vấn đề và phạm vi** của module **BUSINESS_ANALYSIS**. Kết quả là một cách ghi nhận và theo dõi thông tin chưa hoàn chỉnh, để các bước khảo sát, BPMN, DMN, Fit–Gap, đặc tả, nghiệm thu và đối soát SQL không âm thầm dựa vào những điều chưa có căn cứ. Sổ theo dõi cũng hỗ trợ phối hợp nhà cung cấp, phân định trách nhiệm hệ thống và đánh giá sau thay đổi.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt giả định, giới hạn, phụ thuộc và câu hỏi mở.
- Viết một mục ghi nhận đủ rõ để giao người xử lý và kiểm tra kết quả.
- Liên kết mục chưa giải quyết với quyết định, yêu cầu hoặc phần phạm vi bị ảnh hưởng.
- Xử lý câu trả lời thiếu căn cứ, câu trả lời một phần và nguồn thông tin mâu thuẫn.
- Biết khi nào có thể tiếp tục với giả định tạm thời và khi nào phải chặn phần việc liên quan.

## 2. Phân loại để biết phải làm gì tiếp theo

| Loại | Ý nghĩa trong bài học | Ví dụ | Hành động điển hình |
|---|---|---|---|
| Giả định | Điều đang tạm được coi là đúng nhưng chưa đủ bằng chứng. | Có thể liên kết các lần gửi lại bằng cùng mã phiếu. | Kiểm tra bằng dữ liệu hoặc xác nhận; cập nhật tác động nếu sai. |
| Giới hạn | Điều thu hẹp lựa chọn, phạm vi hoặc mức kết luận. | Đợt này chỉ phân tích khâu tiếp nhận đến chọn cấp; mẫu dữ liệu chưa đại diện mọi kênh. | Xác nhận nguồn, phạm vi và hệ quả; làm rõ có thể thay đổi hay không. |
| Phụ thuộc | Điều kiện hoặc đầu vào từ phần việc khác cần có để tiếp tục một việc. | Cần tiêu chí đủ chứng từ được xác nhận trước khi chốt bước tự kiểm tra. | Giao đầu mối, mốc cần và phương án khi chậm. |
| Câu hỏi mở | Một câu hỏi cụ thể chưa có câu trả lời đủ dùng. | Ai có quyền đánh dấu chứng từ đã đủ? | Xác định người cung cấp thông tin, người quyết định và bằng chứng trả lời. |

Một sự việc có thể tạo nhiều mục có liên kết. Câu hỏi “có lưu thời điểm bắt đầu xử lý không?” có thể liên quan đến giả định “đủ dữ liệu đo chờ” và phụ thuộc “cần kiểm tra dữ liệu trước khi chốt báo cáo”. Không cần sao chép toàn bộ nội dung ở ba nơi; chọn mục chính, tạo liên kết và giữ rõ từng việc cần làm.

### 2.1. Tách hai nghĩa của giới hạn

**Giới hạn đối với lựa chọn hoặc phạm vi:** ví dụ một quyết định chỉ cho phép thay đổi khâu định tuyến trong đợt hiện tại. Cần có người đủ quyền xác nhận và điều kiện áp dụng.

**Giới hạn của bằng chứng:** ví dụ mới xem ba hồ sơ của một đơn vị, chưa đủ kết luận cho toàn doanh nghiệp. Loại này thu hẹp điều được phép kết luận, không nhất thiết cấm mở rộng khảo sát.

“Hệ thống chưa lưu một sự kiện” là hiện trạng đã phát hiện. “Không được bổ sung sự kiện” là giới hạn về thay đổi chỉ khi có nguồn và quyết định phù hợp. Không biến một khó khăn hiện tại thành lệnh cấm không có căn cứ.

### 2.2. Phân biệt với rủi ro và vấn đề

- Câu hỏi “ai xác nhận đủ chứng từ?” chưa được trả lời là câu hỏi mở.
- Chưa có người xác nhận trước mốc chốt yêu cầu là một phụ thuộc chưa đáp ứng.
- Khả năng nhóm tự chọn cách hiểu sai rồi phải sửa chức năng là rủi ro.
- Hai bản đã được gửi cho kỹ thuật đang mô tả trái nhau là vấn đề hiện hữu.

Sổ này có thể liên kết với sổ rủi ro hoặc vấn đề của dự án. Không đổi tên một vấn đề đã xảy ra thành “giả định” để làm nhẹ mức ảnh hưởng.

## 3. Viết từng mục đủ cụ thể

### 3.1. Giả định phải kiểm tra được

“Dữ liệu tốt” quá rộng. Có thể ghi: “Giả định mỗi lượt vào hàng chờ có mã phiếu, cấp được chọn và hai mốc vào/bắt đầu xử lý, đủ để tính thời gian chờ trong phạm vi báo cáo.” Sau đó xác định cách kiểm tra trường, nghĩa, độ đầy đủ và quan hệ dữ liệu.

Một giả định nên có điều kiện sử dụng. Ví dụ: “Dùng để lập phương án sơ bộ; chưa dùng để cam kết thời gian làm báo cáo trước khi kiểm tra mẫu.” Điều này giúp người đọc biết mức quyết định có thể dựa vào nó.

### 3.2. Giới hạn phải có nguồn và phạm vi

“Ngân sách thấp” chưa đủ để loại phương án. Cần biết có hạn mức cụ thể được xác nhận không, áp dụng cho khoản nào, thời gian nào và ai có quyền điều chỉnh. Nếu chưa có, ghi đó là thông tin cần làm rõ thay vì tự đặt con số.

Giới hạn bằng chứng cũng cần cụ thể: số mẫu, đơn vị, kênh hoặc thời điểm chưa được bao gồm. “Dữ liệu có thể không chính xác” không giúp người đọc biết phần nào chưa được kiểm tra.

### 3.3. Phụ thuộc phải nêu đầu vào và điểm cần có

“Phụ thuộc kỹ thuật” chưa cho biết nhóm kỹ thuật phải làm gì. Cách ghi tốt hơn: “Nhóm dữ liệu xác nhận có sự kiện bắt đầu xử lý và cung cấp mẫu đã liên kết với lượt vào hàng chờ trước khi BA chốt định nghĩa báo cáo.”

Nên gắn hạn với điểm quyết định hoặc phần việc bị ảnh hưởng. Nếu chưa có ngày cụ thể, vẫn có thể ghi “trước khi đưa yêu cầu báo cáo vào xây dựng”, rồi bổ sung ngày khi kế hoạch được xác nhận.

### 3.4. Câu hỏi mở cần có tiêu chí trả lời đủ

Câu hỏi “Chứng từ xử lý thế nào?” dễ nhận câu trả lời chung chung. Có thể tách:

1. Theo loại phiếu trong phạm vi, bộ chứng từ nào được coi là đủ?
2. Ai được xác nhận kết quả kiểm tra và lưu xác nhận ở đâu?
3. Khi thiếu, người gửi nhận thông tin gì và bổ sung gắn với phiếu ra sao?

Câu trả lời đủ cho mô hình quy trình có thể chưa đủ cho chức năng tự động. Phải nói rõ đang cần quyết định ở mức nào, tránh vừa nhận một câu trả lời sơ bộ đã đóng mọi nội dung liên quan.

## 4. Một sổ theo dõi thống nhất

Không cần nhiều công cụ. Có thể dùng một bảng có mã loại và các trường chung, rồi thêm trường chuyên biệt khi cần.

| Trường | Mục đích |
|---|---|
| Mã ổn định | Tham chiếu trong yêu cầu, mô hình và quyết định. |
| Loại và mô tả | Biết đây là giả định, giới hạn, phụ thuộc hay câu hỏi. |
| Nguồn, thời điểm và phạm vi | Truy lại xuất xứ; tránh biến lời nói không rõ nguồn thành quy định. |
| Điều đã biết và chưa biết | Giữ ranh giới thông tin và tránh hỏi lại phần đã xác nhận. |
| Tác động | Quyết định, yêu cầu, luồng, dữ liệu hoặc mốc nào bị ảnh hưởng? |
| Đầu mối xử lý | Ai tổ chức tìm bằng chứng và theo dõi đến kết quả? |
| Người xác nhận hoặc quyết định | Ai đủ quyền chấp nhận câu trả lời hoặc thay đổi? |
| Cách xử lý và bằng chứng cần có | Phỏng vấn, quan sát, thử mẫu, đối soát hoặc quyết định nào? |
| Mốc cần kết quả | Khi nào thiếu thông tin sẽ chặn công việc? |
| Trạng thái và kết quả | Đang ở đâu, trả lời gì, còn giới hạn gì? |
| Liên kết và lịch sử | Nội dung nào được cập nhật, phiên bản nào và vì sao? |

Mã có thể dùng A cho giả định, L cho giới hạn, D cho phụ thuộc, Q cho câu hỏi. Đây là quy ước gợi ý, không phải tiêu chuẩn bắt buộc. Điều quan trọng là một mã không được dùng lại cho một nội dung khác sau khi đã đóng.

### Mẫu ghi một câu hỏi

```text
Mã: Q-DOC-01
Loại: Câu hỏi mở
Nội dung: Ai xác nhận bộ chứng từ đầy đủ trong phạm vi phiếu đang phân tích?
Nguồn: Điểm chưa rõ khi mô tả luồng tiếp nhận
Điều đã biết: Thiếu chứng từ phải trả lại trước khi chọn cấp duyệt
Tác động: Trách nhiệm kiểm tra, quyền thao tác, trạng thái và tiêu chí nghiệm thu
Đầu mối: BA điều phối việc làm rõ
Người quyết định: Cần xác minh người sở hữu quy tắc có thẩm quyền
Bằng chứng cần: Phân công và tiêu chí được xác nhận, ví dụ xử lý nhất quán
Mốc: Trước khi chốt phần kiểm tra chứng từ để xây dựng
Trạng thái: Mới ghi nhận
```

“BA điều phối” không có nghĩa BA được tự chỉ định ai có quyền nghiệp vụ. Sổ cần phản ánh đúng khoảng trống đó.

## 5. Quản lý vòng đời đến khi có kết quả dùng được

Một luồng đơn giản:

```text
Ghi nhận → Phân loại → Đánh giá tác động → Giao xử lý
        → Thu bằng chứng → Xác nhận hoặc quyết định
        → Cập nhật nội dung bị ảnh hưởng → Kiểm tra → Đóng
```

Có thể dùng trạng thái: mới, đang làm rõ, chờ bên ngoài, chờ quyết định, đã có kết quả chờ cập nhật, đã đóng. Với giả định bị bác bỏ, phải lưu kết quả đó thay vì xóa dấu vết ban đầu.

### 5.1. Đóng theo bằng chứng, không theo hoạt động

| Hoạt động đã thực hiện | Vì sao có thể chưa đủ để đóng? | Bằng chứng cần xem |
|---|---|---|
| Đã gửi email hỏi. | Chưa có câu trả lời. | Phản hồi đúng nội dung từ người phù hợp. |
| Đã họp với chuyên gia. | Có thể vẫn còn bất đồng hoặc ngoài quyền chuyên gia. | Kết luận cụ thể, thẩm quyền và phần còn mở. |
| Đã nhận một mẫu dữ liệu. | Chưa chắc có đủ trường hoặc nghĩa phù hợp. | Kiểm tra mẫu, định danh, sự kiện và độ đầy đủ trong phạm vi. |
| Đã sửa một sơ đồ. | Những yêu cầu hoặc ca kiểm thử liên quan có thể vẫn dùng cách cũ. | Liên kết được cập nhật và kiểm tra nhất quán. |

### 5.2. Câu trả lời một phần

Nếu đã biết người kiểm tra nhưng chưa biết tiêu chí đủ, có thể ghi phần xác nhận và giữ câu hỏi còn lại. Khi hai phần có đầu mối hoặc mốc khác nhau, tách thành hai mục con liên kết với mục gốc. Không đóng toàn bộ để báo tiến độ rồi tạo lại câu hỏi giống hệt sau đó.

### 5.3. Câu trả lời mâu thuẫn

Lưu từng nguồn, cách hiểu và ví dụ cho kết quả khác nhau. Đối chiếu phiên bản, hiệu lực, phạm vi và quyền của người cung cấp. Đưa đến người có thẩm quyền thay vì chọn câu trả lời thuận tiện nhất để triển khai.

Không có phản hồi chưa phải chấp thuận. Nếu đến mốc cần mà thiếu câu trả lời, BA nêu phần việc bị ảnh hưởng và chuyển vấn đề theo cơ chế đã thống nhất; không tự nâng giả định thành quy tắc có hiệu lực.

## 6. Ưu tiên mục nào trước?

Không cần giải quyết theo thứ tự được ghi nhận. Có thể xem:

- **Tác động:** nếu hiểu sai sẽ sửa những gì hoặc làm quyết định nào không hợp lệ?
- **Tính phụ thuộc:** bao nhiêu việc đang cần đầu vào này?
- **Mốc:** khi nào thông tin đến muộn gây phát triển hoặc nghiệm thu lại?
- **Khả năng tiếp cận:** cần người hoặc dữ liệu nào, có lịch tham gia ra sao?
- **Khả năng kiểm tra:** cách nào tạo bằng chứng đủ với công sức hợp lý?

Câu hỏi nhỏ về màu hiển thị có thể dễ trả lời nhưng chưa cần trước câu hỏi ai xác nhận đủ chứng từ. Không xóa những mục ít ưu tiên; ghi rõ lý do hoãn và thời điểm xem lại nếu còn liên quan.

### Khi nào được tiếp tục bằng giả định?

Có thể tiếp tục phần phân tích sơ bộ khi giả định, giới hạn sử dụng và phần chịu tác động được ghi rõ, phù hợp quyền được giao. Trước quyết định khó sửa hoặc có hậu quả lớn, cần bằng chứng hoặc chấp thuận rủi ro từ đúng người.

Ví dụ, có thể phác thảo giao diện hàng chờ trong lúc khảo sát dữ liệu. Chưa được tuyên bố báo cáo thời gian chờ đã sẵn sàng nếu chưa có mốc bắt đầu xử lý. Cần tách phần độc lập với phần bị chặn.

## 7. Tình huống xuyên suốt: tiếp nhận và chọn cấp duyệt phiếu chi

### 7.1. Dữ kiện bắt buộc, không phải giả định

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Quy tắc trên đã có trong tình huống; không ghi lại như điều nhóm được tự chọn sau. Những nội dung chưa được cung cấp, như danh mục chứng từ và cơ chế ủy quyền, phải được làm rõ nếu thuộc phạm vi, không tự bịa để hoàn thành sơ đồ.

### 7.2. Sổ khởi đầu minh họa

| Mã | Loại và nội dung | Tác động | Cách xử lý và mốc |
|---|---|---|---|
| A01 | Giả định dữ liệu liên kết được phiếu với các lượt vào hàng chờ. | Cách tính chỉ số và truy vết gửi lại. | Dữ liệu/kỹ thuật cung cấp mẫu và kiểm tra khóa; trước chốt yêu cầu báo cáo. |
| L01 | Giới hạn bằng chứng: mới có mô tả quy tắc, chưa có mẫu vận hành. | Chưa thể lượng hóa sai cấp hoặc chờ hiện trạng. | Ghi giới hạn trong kết luận; lập kế hoạch lấy mẫu được phép. |
| D01 | Cần tiêu chí đủ chứng từ được xác nhận trước khi chốt kiểm tra tự động. | Luồng tiếp nhận, quyền thao tác và nghiệm thu. | BA phối hợp kiểm soát và người có thẩm quyền; trước phần xây dựng liên quan. |
| Q01 | Ai đánh dấu đủ chứng từ và lưu bằng chứng ở đâu? | Trách nhiệm, trạng thái và nhật ký. | Khảo sát thao tác, đối chiếu phân công, trình xác nhận. |
| Q02 | Có sự kiện bắt đầu xử lý duyệt không? | Đo thời gian chờ. | Kiểm tra cấu trúc và mẫu dữ liệu, xác nhận nghĩa sự kiện. |

D01 và Q01 liên quan nhau nhưng khác vai trò: D01 nêu điều kiện để một việc tiếp tục; Q01 nêu một phần câu hỏi cần giải quyết để đáp ứng điều kiện đó. Có thể giữ liên kết trong cùng công cụ thay vì tạo hai tài liệu rời.

### 7.3. Giữ đúng ý nghĩa chỉ số

Có thể đề xuất để các bên xác nhận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Phải làm rõ giờ làm việc hay giờ liên tục, lượt gửi lại, phiếu còn chờ và dữ liệu thiếu. Phiếu không hợp lệ hoặc thiếu chứng từ vẫn bị định tuyến là vi phạm tiếp nhận, theo dõi riêng. Nếu mẫu số sai cấp bằng 0, báo không có dữ liệu thuộc phạm vi tính thay vì mặc định là 0%.

Q02 chỉ đóng khi biết sự kiện có hay không và tác động đã được xử lý. Nếu không có, cần quyết định bổ sung dữ liệu hoặc chỉ số thay thế có tên và nghĩa phù hợp; không dùng thời điểm quyết định cuối làm bắt đầu xử lý mà giữ nguyên tên thời gian chờ.

## 8. Bài thực hành: chuyển ghi chú rời thành sổ có thể sử dụng

### 8.1. Đề bài

Dùng quy tắc phiếu chi mục 7. Những ghi chú dưới đây là dữ liệu giả lập riêng để luyện phân loại; không mặc định mọi phát biểu đã đúng hoặc đủ thẩm quyền:

| Ghi chú | Nội dung |
|---|---|
| N1 | “Chắc là mỗi lần gửi lại đều giữ cùng mã phiếu.” |
| N2 | “Chỉ mới quan sát thao tác ở một bộ phận; chưa xem các kênh khác.” |
| N3 | “Cần bộ phận kiểm soát trả lời trước khi chốt danh mục chứng từ.” |
| N4 | “Ai được xác nhận đủ và ai được sửa xác nhận đó?” |
| N5 | “Trong mẫu dữ liệu được cung cấp có thời điểm gửi và quyết định cuối, chưa có trường bắt đầu xử lý.” |
| N6 | “Hãy chọn cấp theo tiền trước, bổ sung chứng từ sau”, do một người dùng đề nghị. |
| N7 | “Có thể một người mở phiếu để đọc rồi quay lại xử lý sau.” |
| N8 | “Người quản lý phạm vi được giao quyền đã xác nhận đợt này chỉ cải tiến tiếp nhận và định tuyến, chưa thay phần thanh toán.” |

Bốn phiếu kiểm tra logic:

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| R01 | -1 | Đủ |
| R02 | 25.000.000 | Thiếu |
| R03 | 19.999.999 | Đủ |
| R04 | 20.000.000 | Đủ |

Yêu cầu:

1. Phân loại N1–N8, cho phép một ghi chú tạo nhiều mục liên kết.
2. Viết bốn mục sổ hoàn chỉnh, gồm tác động, người xử lý, người xác nhận, mốc và bằng chứng đóng.
3. Chọn hai mục cần xử lý sớm nhất trước khi chốt yêu cầu đo, giải thích lý do.
4. Nêu cách xử lý N6 và kết quả đúng của R01–R04.
5. Nếu chỉ nhận được câu trả lời “người kiểm soát sẽ xem”, quyết định có thể đóng N3–N4 chưa và cần hỏi thêm gì.

### 8.2. Tự đối chiếu

| Ghi chú | Cách ghi phù hợp |
|---|---|
| N1 | Giả định cần kiểm tra bằng quy tắc mã và mẫu các lần gửi lại. |
| N2 | Giới hạn bằng chứng; không suy kết luận cho mọi bộ phận hoặc kênh. |
| N3 | Phụ thuộc; phải có đầu vào danh mục và xác nhận đúng thẩm quyền. |
| N4 | Câu hỏi về quyền, trách nhiệm và lịch sử sửa. |
| N5 | Giới hạn dữ liệu trong mẫu đã nhận; cần xác minh còn nguồn nào khác trước kết luận hệ thống hoàn toàn không có. |
| N6 | Đề nghị thay hành vi, mâu thuẫn với quy tắc đang có; không ghi như quy tắc đã chấp thuận. |
| N7 | Thông tin cảnh báo hoặc giả thuyết cần kiểm tra; cho thấy mở màn hình chưa chắc là bắt đầu xử lý. |
| N8 | Giới hạn phạm vi có nguồn quyền theo dữ kiện bài; cần lưu phiên bản và quyết định để áp dụng. |

Hai mục cần sớm cho đo có thể là N5 để kiểm tra nguồn sự kiện và N7 để xác định nghĩa bắt đầu xử lý. N1 cũng quan trọng nếu tính theo lượt hoặc cần loại trùng. Thứ tự cuối cùng phải phản ánh điểm quyết định đang đến gần, không chỉ cảm giác mục nào dễ làm.

Ví dụ một mục từ N5:

```text
Mã: Q-WAIT-02
Loại: Câu hỏi mở liên kết với giới hạn dữ liệu
Nội dung: Có nguồn ghi sự kiện bắt đầu xử lý phù hợp với định nghĩa chờ không?
Nguồn: Mẫu hiện có chỉ có gửi phiếu và quyết định cuối
Giới hạn: Chưa kiểm tra mọi nguồn nhật ký
Tác động: Chưa đủ căn cứ tính chờ theo công thức đã đề xuất
Đầu mối: BA phối hợp dữ liệu/kỹ thuật và vận hành
Người xác nhận: Kỹ thuật xác nhận nguồn; chủ chỉ số xác nhận nghĩa sử dụng
Cách xử lý: Kiểm tra nguồn, đối chiếu một lượt thật và xác minh thao tác ghi nhận
Mốc: Trước khi chốt báo cáo chờ
Bằng chứng đóng: Kết luận nguồn và nghĩa; quyết định xử lý phần thiếu nếu không có
```

Nếu cần nhiều quyền xác nhận khác nhau, có thể tách việc kỹ thuật và quyết định nghiệp vụ thành các mục con. Không gán cho người kỹ thuật quyền tự thay nghĩa chỉ số.

| Phiếu | Kết quả đúng |
|---|---|
| R01 | Số tiền không hợp lệ; chưa chọn cấp duyệt. |
| R02 | Trả lại bổ sung; chưa chọn cấp duyệt. |
| R03 | Chuyển trưởng bộ phận. |
| R04 | Chuyển giám đốc. |

N6 cần được ghi nhận mục đích, chỉ rõ khác biệt, phân tích tác động và trình người có quyền nếu xem xét thay chính sách. Chưa có quyết định mới nên giữ thứ tự số tiền – chứng từ – cấp duyệt. Không dùng câu “cần hỏi thêm” để trì hoãn áp dụng quy tắc đã biết rõ.

Câu “người kiểm soát sẽ xem” mới nêu hướng xử lý. Chưa có danh mục, quyền xác nhận hoặc cách sửa nên chưa đủ đóng N3–N4. Cần biết ai cụ thể hoặc vai trò được phân công, tiêu chí nào, bằng chứng lưu ở đâu, quyền sửa và cách giữ lịch sử. Khi có câu trả lời một phần, ghi phần đã rõ và giữ phần còn mở cùng mốc cần kết quả.

## 9. Áp dụng cách ghi nhận vào các tình huống khác

| Tình huống | Điều phải giữ đúng | Ví dụ mục cần ghi nhận |
|---|---|---|
| Hoàn tiền đơn 900.000 đồng, hai lần 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng | Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng. | Câu hỏi về mã nhận diện yêu cầu; giả định về việc bản gửi lại giữ mã; phụ thuộc nguồn đối soát. |
| Fit–Gap hai phương án CRM | So sánh theo nhu cầu và bằng chứng của cùng bài. | Phần đáp ứng chưa kiểm chứng, câu hỏi cấu hình, giới hạn dữ liệu trình diễn. |
| Chọn nhà cung cấp từ ba hồ sơ độc lập với Fit–Gap | Loại bên chưa chứng minh đủ điều kiện trước chấm điểm. | Bằng chứng thiếu, người xác nhận điều kiện, quy trình bổ sung nếu có; không tự coi lời hứa là đã đạt. |
| API giao hàng sai thứ tự, trùng hoặc thất lạc | Đối soát theo mã vận đơn và mã sự kiện. | Nguồn sự kiện kỳ vọng, nghĩa trạng thái, thời hạn chờ và người chịu trách nhiệm khôi phục. |

Chưa thấy sự kiện tại một thời điểm chưa đủ để khẳng định thất lạc nếu chưa biết nguồn kỳ vọng và điều kiện chờ. Sổ câu hỏi giúp giữ khoảng trống này hiển thị, thay vì để một kết luận chưa chứng minh đi vào đặc tả.

Các tình huống trong bảng độc lập. Mã, số tiền và kết quả của một tình huống không được dùng làm dữ kiện của tình huống khác.

## 10. Giữ sổ hữu ích trong phối hợp và bàn giao

Sổ cần được xem khi chuẩn bị rà soát, chốt phạm vi, phát triển, nghiệm thu và đánh giá dữ liệu. Nên lọc theo quyết định hoặc đầu ra sắp đến, chỉ rõ phần đang chờ và người cần hành động. Không cần đọc hết mọi mục trong mọi cuộc họp.

Khi bàn giao, cung cấp các mục còn mở cùng tác động và điều kiện sử dụng nội dung. Một bản đặc tả có giả định chưa kiểm chứng phải thể hiện giới hạn ở nơi người thực hiện có thể thấy, không chỉ giấu trong một bảng ít ai mở.

Trước khi đóng một mục, BA kiểm tra: đã có câu trả lời đủ cho mục đích chưa, đúng người xác nhận chưa, các liên kết đã cập nhật chưa và còn giới hạn nào phải thông báo? Trong hồ sơ năng lực, có thể lưu một ví dụ từ câu hỏi ban đầu đến bằng chứng và thay đổi liên quan. Điều đó cho thấy bạn biết quản lý phần chưa rõ để hỗ trợ quyết định, không chỉ ghi lại ghi chú cuộc họp.