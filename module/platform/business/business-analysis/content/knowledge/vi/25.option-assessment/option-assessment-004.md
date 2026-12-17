# Đánh giá tính khả thi nghiệp vụ, kỹ thuật, vận hành và tổ chức

Một phương án có thể chạy được trong bản trình diễn nhưng chưa phù hợp để sử dụng. Nó có thể đáp ứng một ca thuận lợi nhưng sai thứ tự ở ca thiếu chứng từ, có thể tích hợp nhưng không có người vận hành, hoặc có người chịu trách nhiệm nhưng không truy lại được dữ liệu để đo chất lượng. Đánh giá tính khả thi cần xem các chiều này cùng nhau và giữ rõ bằng chứng cho từng kết luận.

Trong Business Analysis, tính khả thi không phải một cảm nhận chung như “khả thi” hoặc “khó”. Đó là mức độ phương án có thể đáp ứng nhu cầu trong phạm vi, điều kiện và trách nhiệm đã xác định, với những hạn chế được nhìn thấy. BA giúp phân biệt điều đã chứng minh, điều có thể khắc phục và điều đang thiếu căn cứ trước khi quyết định đầu tư hay triển khai.

Bài học dùng quy trình duyệt phiếu giả lập làm ví dụ chính. Mã phương án, thành phần hệ thống, dữ liệu và kết luận thực hành là giả lập để học cách phân tích; không khẳng định năng lực của một sản phẩm, tổ chức hay nhà cung cấp cụ thể. Không tự thêm SLA, danh sách chứng từ, quyền hạn hoặc mục tiêu định lượng chưa được cung cấp.

## 1. Chốt nhu cầu và điều kiện trước khi hỏi “có làm được không?”

Các quy tắc nghiệp vụ đã xác nhận:

| Mã | Quy tắc |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Phiếu hợp lệ, đủ chứng từ, dưới 20.000.000 đồng do trưởng bộ phận duyệt |
| R4 | Phiếu hợp lệ, đủ chứng từ, từ 20.000.000 đồng do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có giá trị mục tiêu, SLA, khối lượng, danh sách chứng từ hoặc cơ cấu tổ chức chi tiết.

Có thể chuyển thành các nghĩa vụ cần đánh giá:

1. Số tiền sai điều kiện phải dừng trước các quyết định tiếp theo.
2. Thiếu chứng từ sau khi tiền hợp lệ phải được trả lại trước khi chọn cấp hoặc tạo công việc.
3. Ngưỡng 20 triệu được áp dụng đúng với tiền hợp lệ và chứng từ đủ.
4. Cấp được chọn trong mô hình phải khớp cấp được giao trong hệ thống công việc.
5. Có đủ dữ liệu và trách nhiệm để đo hai chỉ số theo định nghĩa được thống nhất.
6. Những tình huống chưa xác minh được không bị biến thành kết quả nghiệp vụ bằng suy đoán.

Một phương án có thể đạt một số nghĩa vụ và chưa đạt nghĩa vụ khác. Không gom tất cả thành một kết luận “khả thi” duy nhất rồi bỏ mất lỗ hổng.

## 2. Bốn chiều khả thi và câu hỏi đặc trưng

### 2.1. Khả thi nghiệp vụ

Hỏi phương án có thực hiện đúng nhu cầu, quy tắc và hành vi cần bảo vệ không:

- Các điều kiện tiền, chứng từ và ngưỡng có được biểu diễn đúng không?
- Thứ tự xử lý có được bảo đảm hay chỉ tạo phản hồi cuối?
- Trạng thái đủ, thiếu và chưa xác minh được phân biệt thế nào?
- Kết quả được áp dụng đúng cấp thực tế hay chỉ đúng trong bản trả về?
- Trường hợp gửi lại, sửa dữ liệu hoặc hồ sơ đang mở có quy tắc nào chưa rõ?

Bằng chứng có thể là ca kiểm thử theo giá trị biên, dấu vết thứ tự, kết quả thô và đối soát công việc. Một tài liệu mô tả tính năng không tự chứng minh khả năng nghiệp vụ.

### 2.2. Khả thi kỹ thuật

Hỏi các thành phần, dữ liệu và tích hợp có thể làm việc cùng nhau trong phạm vi đã chọn không:

- Kênh nào đi qua bước kiểm tra và có đường nào bỏ qua?
- Dữ liệu số tiền, đơn vị, trạng thái chứng từ và định danh có ánh xạ nhất quán không?
- Thành phần nào giữ phiên bản quy tắc và kết quả thô?
- Có thể ghi mốc giao, bắt đầu, sửa cấp và tác động theo cùng định danh không?
- Sự kiện đến trùng, sai thứ tự hoặc thất lạc được xử lý thế nào theo hợp đồng?
- Khối lượng, độ sẵn sàng hoặc giới hạn nền tảng nào cần kiểm tra?

Chưa có yêu cầu tải hoặc thời gian đáp ứng cụ thể; không tự đặt một ngưỡng kỹ thuật làm kết luận. Cần ghi rõ điều đã thử và giới hạn môi trường.

### 2.3. Khả thi vận hành

Hỏi quy trình sau khi triển khai có thể được thực hiện và theo dõi không:

- Ai nhận cảnh báo, hồ sơ thiếu dữ liệu và sai lệch?
- Ai cập nhật quy tắc, kiểm chứng và quản lý phiên bản?
- Ai xử lý công việc sai hoặc giao nhầm sau khi phát hiện?
- Có quy trình hỗ trợ, đối soát, ghi nhận sự cố và mở lại hồ sơ không?
- Công việc mới có chuyển gánh nặng sang nhóm khác không?
- Có thể đo thời gian chờ và tỷ lệ sai cấp từ nguồn thực tế không?

Một phương án hoạt động mà không có người nhận hoặc bằng chứng đóng hồ sơ chỉ là khả thi trên giấy.

### 2.4. Khả thi tổ chức

Hỏi tổ chức có thể nhận trách nhiệm và duy trì thay đổi không:

- Vai trò nào có quyền xác nhận quy tắc và kết quả?
- Nhóm nào sở hữu thành phần, dữ liệu và tích hợp?
- Có năng lực và thời gian để thực hiện công việc mới không?
- Thay đổi ảnh hưởng đến vai trò, phối hợp và phê duyệt hiện có thế nào?
- Có phụ thuộc vào nhóm khác, hợp đồng hoặc quyết định chưa được phân công không?

Không tự gán BA, đội kỹ thuật hay nhà cung cấp quyền phê duyệt nghiệp vụ hoặc sửa giao dịch. Phân công phải được tổ chức thực tế xác nhận.

## 3. Xác định phạm vi của kết luận khả thi

Không nên hỏi “giải pháp này có khả thi không?” mà bỏ qua đối tượng đang được đánh giá. Một kết luận cần gắn với:

| Thành phần của kết luận | Ví dụ cần nêu |
|---|---|
| Phương án và phiên bản | Thiết kế hoặc bản triển khai nào đang được xét |
| Phạm vi quy trình | Từ tiếp nhận dữ liệu đến chọn cấp hay đến tạo công việc thực tế |
| Kênh và đối tượng | Những điểm vào, loại phiếu và nhóm người đã bao phủ |
| Dữ kiện và nguồn | Số tiền theo đồng, trạng thái chứng từ và nguồn xác minh |
| Môi trường | Mô phỏng, môi trường tích hợp hay quan sát vận hành giới hạn |
| Điều kiện phụ thuộc | Nguồn dữ liệu, thành phần dùng chung, quyền thay đổi, nhóm phối hợp |
| Giới hạn | Những ca, kênh hoặc nghĩa vụ chưa có bằng chứng |
| Bước quyết định | Đủ để làm thử tiếp, thử tích hợp hay đề nghị triển khai trong phạm vi nào |

Một bản thử chỉ nhận dữ liệu đã chuẩn hóa có thể cho bằng chứng về bảng quyết định. Nó chưa chứng minh dữ liệu từ API được đổi đơn vị đúng hoặc công việc được giao đúng ở hệ thống đích.

Nếu phương án chỉ sửa thành phần định tuyến, vẫn cần kiểm tra kết quả tại hệ thống công việc. Ranh giới thay đổi không phải ranh giới trách nhiệm chứng minh kết quả.

### Phân biệt bốn phát biểu

1. **Có thể thiết kế:** đã có cách mô tả để thực hiện nghĩa vụ; chưa có bằng chứng chạy.
2. **Đã thử phù hợp trong một phạm vi:** có kết quả và bằng chứng cho môi trường, đầu vào đã nêu.
3. **Đã sẵn sàng cho bước áp dụng xác định:** những điều kiện của bước đó đã được xác minh theo cơ chế dự án.
4. **Đã tạo giá trị trong vận hành:** có dữ liệu kết quả sử dụng và phạm vi đủ để diễn giải.

Không chuyển tự động từ phát biểu thứ hai sang thứ tư. Một bản mô phỏng đúng R1–R4 chưa chứng minh thời gian chờ của người nhận giảm.

## 4. Lập ma trận nghĩa vụ, bằng chứng và khoảng trống

Một ma trận hữu ích phải chỉ ra việc cần kiểm tra và bằng chứng tương ứng, không chỉ đánh dấu xanh/vàng/đỏ.

| Mã | Nghĩa vụ cần xác minh | Chiều liên quan | Bằng chứng dự kiến |
|---|---|---|---|
| F01 | Số tiền nguyên dương được kiểm tra trước | Nghiệp vụ, kỹ thuật | Ca số âm, 0, số phần lẻ; dấu vết và tác động |
| F02 | Thiếu chứng từ được trả trước chọn cấp | Nghiệp vụ, kỹ thuật | Kết quả, bước xử lý và đối soát không tạo công việc trước khi trả |
| F03 | Đúng cấp ở hai phía và tại 20 triệu | Nghiệp vụ, kỹ thuật | Ca biên; kết quả thô và cấp thực tế |
| F04 | Dữ liệu từ các kênh có cùng nghĩa | Kỹ thuật | Payload thô, dữ liệu sau ánh xạ, đơn vị và định danh |
| F05 | Có thể tái dựng dữ kiện và phiên bản đã dùng | Kỹ thuật, vận hành | Lịch sử đầu vào, mô hình, cấu hình và kết quả |
| F06 | Dữ liệu đo chờ và sai cấp đầy đủ trong phạm vi | Vận hành, kỹ thuật | Đối soát cấp đầu, mốc giao/bắt đầu, hồ sơ mở và dữ liệu chưa rõ |
| F07 | Hồ sơ bất thường có người nhận và cách xử lý | Vận hành, tổ chức | Thử một hồ sơ từ phát hiện đến tiếp nhận, kết luận và đối soát |
| F08 | Có trách nhiệm duy trì và quyền phù hợp | Tổ chức, vận hành | Phân công được xác nhận, năng lực và công việc cần thực hiện |

Cùng một nghĩa vụ có thể liên quan nhiều chiều. Không bắt buộc mỗi phát hiện chỉ thuộc một ô. Ví dụ, thiếu mốc bắt đầu có thể do chưa có trường kỹ thuật, sự kiện không được ghi hoặc chưa có nhóm chịu trách nhiệm xác minh.

Bổ sung cho mỗi dòng:

- Phương án nào được đánh giá.
- Nguồn bằng chứng, phiên bản và thời điểm.
- Kết quả đã quan sát.
- Giới hạn và điều còn cần biết.
- Người hoặc vai trò cần xác nhận trong dự án.
- Bước tiếp theo và quyết định đang bị phụ thuộc.

### Trạng thái phải phân biệt được điều chưa biết

Có thể dùng các trạng thái minh họa:

| Trạng thái | Ý nghĩa và cách sử dụng |
|---|---|
| Có bằng chứng phù hợp trong phạm vi | Điều đã quan sát hỗ trợ nghĩa vụ; giữ giới hạn thử |
| Có bằng chứng không phù hợp | Có đầu vào, quy tắc và sai lệch cụ thể |
| Chưa có đủ bằng chứng | Cần thử, đối soát hoặc làm rõ; chưa coi như đáp ứng |
| Có đề xuất khắc phục | Cần xác minh khả năng, phạm vi, công sức và thử lại |
| Không áp dụng trong phạm vi có lý do | Chỉ dùng khi nghĩa vụ thực sự không thuộc phạm vi quyết định, không dùng để bỏ điều kiện bắt buộc |

Một ô chưa có bằng chứng không giống một lỗi đã xác nhận. Tuy vậy, nó cũng không phải kết quả đạt. Nếu nghĩa vụ là điều kiện bắt buộc cho bước triển khai, phải giải quyết ô đó trước khi coi phương án đủ điều kiện cho bước ấy.

“Khả thi nếu…” cần đi cùng điều kiện cụ thể và bằng chứng đóng điều kiện. Không ghi “khả thi có điều kiện” rồi sử dụng như một phê duyệt triển khai hoàn chỉnh.

## 5. Kiểm chứng nghiệp vụ bằng giá trị biên và thứ tự

Bộ ca nền cho R1–R4 có thể gồm:

| Số tiền, đồng | Chứng từ | Kỳ vọng |
|---:|---|---|
| -1 | Thiếu | Dừng vì số tiền, chưa chọn cấp |
| 0 | Đủ | Dừng vì số tiền, chưa chọn cấp |
| 1 | Đủ | Trưởng bộ phận |
| 19.999.999 | Đủ | Trưởng bộ phận |
| 20.000.000 | Đủ | Giám đốc |
| 20.000.001 | Đủ | Giám đốc |
| 20.000.000,5 | Đủ | Dừng vì tiền không nguyên, chưa chọn cấp |
| 19.999.999 | Thiếu | Trả lại bổ sung trước khi chọn cấp |
| 25.000.000 | Thiếu | Trả lại bổ sung trước khi chọn cấp |

Bảng dùng cách trình bày số để đọc. Nếu tạo payload tự động, phải theo định dạng hợp đồng; ví dụ số phần lẻ trong JSON dùng dấu chấm, không chứa dấu phân cách hàng nghìn.

Bộ ca không phải bằng chứng đã thực thi và không bao phủ mọi tình huống tích hợp. Nó giúp xác định nghĩa vụ chung cho các phương án.

### Những sai lệch không được che bằng phản hồi cuối

Với phiếu 25 triệu thiếu chứng từ, một dấu vết phù hợp có thể là:

```text
Kiểm tra số tiền: hợp lệ
Kiểm tra chứng từ: thiếu
Trả lại bổ sung
Không chọn cấp, không tạo công việc duyệt
```

Một dấu vết không phù hợp:

```text
Kiểm tra số tiền: hợp lệ
Chọn giám đốc
Tạo công việc
Kiểm tra chứng từ: thiếu
Trả lại bổ sung
```

Tên bước là minh họa. Có thể dùng kết quả trung gian, bộ giả lập lời gọi hoặc đối soát hệ thống công việc để chứng minh nghĩa vụ. Không nhất thiết mọi phương án cung cấp cùng định dạng nhật ký.

Nếu chỉ phản hồi cuối “cần bổ sung” mà thiếu bằng chứng thứ tự, ghi chưa đủ căn cứ. Nếu đã quan sát chọn cấp trước, ghi không phù hợp, dù sau đó đã hủy công việc.

### Tình huống chưa có cơ sở nghiệp vụ

Số tiền hợp lệ nhưng nguồn chứng từ không trả kết quả khác với đã xác nhận thiếu. Cần xác định trạng thái, cách tiếp tục và trách nhiệm xác minh. Không tự chọn giám đốc vì số tiền lớn; cũng không tự đổi nhãn thành thiếu chứng từ để có một đáp án.

Có thể đề xuất giữ việc áp dụng quyết định ở trạng thái chờ xác minh, nhưng đó là thiết kế cần thống nhất. Bài không tự đặt quy trình, quyền hạn hay thời hạn cho trường hợp này.

## 6. Kiểm chứng kỹ thuật bằng một luồng có ý nghĩa

Một phép thử tích hợp nên nối được dữ liệu nguồn đến tác động thực tế. Với một phiếu, cần biết:

1. Giá trị tiền và đơn vị ban đầu.
2. Dữ liệu sau khi ánh xạ vào thành phần quyết định.
3. Trạng thái chứng từ và thời điểm xác minh.
4. Phiên bản quy tắc, cấu hình hoặc mô hình đã dùng.
5. Kết quả thô và kết quả sau chuyển đổi.
6. Cấp công việc thực tế cùng mã liên kết.
7. Những mốc và lỗi được ghi nhận.

Thử kết nối thành công chỉ chứng minh có thể trao đổi ở phạm vi đã thử, chưa chứng minh ý nghĩa dữ liệu đúng. Một trường tiền bị đổi từ 20.000.000 thành 20 vẫn có thể đi qua API mà không báo lỗi cú pháp.

### Kiểm tra đường vào và đường áp dụng

Nếu chỉ kiểm tra ở màn hình nhưng có API đi trực tiếp vào bước tạo công việc, nghĩa vụ có thể bị bỏ qua. Nếu có hai nơi cùng tự chọn cấp, cần xác minh chúng không dùng phiên bản hoặc điều kiện khác nhau.

Không mặc định rằng phải gom mọi logic vào một thành phần. Phương án có thể chia trách nhiệm, nhưng phải chứng minh thứ tự và ranh giới rõ: ai kiểm tra, ai chọn cấp, ai tạo tác động và ai ghi bằng chứng.

### Kiểm tra sự cố mà không bịa hợp đồng

Cần làm rõ cách xử lý khi không gọi được nguồn, mất phản hồi hoặc nhận cùng thông điệp nhiều lần. Trước khi thử, xác định điều gì đã được hợp đồng quy định và điều gì còn cần quyết định.

Không tự kết luận được phép gọi lại nếu chưa biết lần gọi trước đã tạo tác động hay chưa. Không dùng mã thành công kỹ thuật làm bằng chứng công việc đúng hoặc giao dịch chỉ xảy ra một lần.

Nếu có yêu cầu tải hay độ sẵn sàng trong dự án thực tế, phải thử theo yêu cầu và điều kiện đó. Bài không cung cấp các ngưỡng để tự đặt một số lượt/giây hoặc thời gian dừng làm tiêu chí.

## 7. Kiểm chứng khả năng vận hành bằng một hồ sơ cụ thể

Một tài liệu phân công chưa chứng minh quy trình hỗ trợ chạy được. Có thể dùng một tình huống giả lập từ phát hiện đến đối soát:

```text
Phát hiện phiếu 20 triệu bị giao trưởng bộ phận
    -> tạo hồ sơ sai lệch
    -> có người nhận xác minh
    -> xác nhận quy tắc và tác động đã xảy ra
    -> chuyển phần khắc phục cho vai trò có quyền
    -> đối soát kết quả, giữ lịch sử lần giao đầu.
```

Trong phép thử, cần biết hồ sơ có bị chuyển qua lại, thiếu bằng chứng hay dừng vì không ai nhận trách nhiệm không. Không dùng việc gửi thông báo làm bằng chứng đã có người xử lý.

### Những phần vận hành cần nhìn thấy

| Phần việc | Câu hỏi cần xác minh |
|---|---|
| Theo dõi chất lượng | Ai xem đầu ra sai, dữ liệu thiếu và trường hợp chưa xác minh? |
| Hỗ trợ người dùng | Người gửi và người nhận gặp vấn đề ở đâu, cung cấp thông tin gì? |
| Duy trì quy tắc | Ai tiếp nhận thay đổi đã được xác nhận, sửa và thử lại? |
| Quản lý bằng chứng | Có giữ dữ kiện tại thời điểm quyết định và phiên bản liên quan không? |
| Khắc phục tác động | Ai có quyền sửa hoặc chuyển công việc; có giữ lịch sử không? |
| Chuyển đổi | Công việc đang mở được theo dõi ở đâu khi đổi phiên bản hoặc quay lại phương án khác? |
| Đối soát sau xử lý | Làm sao biết hành động khắc phục thực sự đã xảy ra và không tạo tác động lặp? |

Các vai trò cụ thể cần dự án xác định. Người phát hiện lỗi không tự có quyền sửa mọi tác động. Người xác minh chứng từ cũng không vì thế có quyền duyệt một phiếu 25 triệu.

Nếu cần cơ chế quay lại, phải xác định phương án quay lại có đáp ứng nghĩa vụ không. Trở về một hiện trạng đã biết có lỗi không tự là biện pháp phù hợp. Cần xử lý riêng công việc đã được tạo và giữ khả năng đối soát.

## 8. Kiểm chứng khả thi tổ chức bằng công việc và cam kết

“Có đội nội bộ” chưa cho biết đội đó đủ thời gian, kỹ năng và quyền thay đổi. “Lãnh đạo đồng ý chủ trương” chưa xác định ai nhận vận hành một thành phần cụ thể.

Nên lập bảng trách nhiệm theo câu hỏi cần giải quyết:

| Trách nhiệm | Kết quả cần xác nhận trong dự án |
|---|---|
| Chủ quy tắc | Ai có thẩm quyền làm rõ và xác nhận R1–R4 hoặc thay đổi sau này? |
| Chủ dữ liệu | Ai xác nhận nguồn tiền, chứng từ và ý nghĩa trạng thái? |
| Chủ thành phần | Ai sửa, phát hành và hỗ trợ phần quyết định/tích hợp? |
| Người vận hành quy trình | Ai theo dõi hồ sơ, tiếp nhận việc và xử lý theo quyền được giao? |
| Người kiểm chứng | Ai xác nhận kết quả thử và giới hạn bằng chứng cho bước quyết định? |
| Người quyết định áp dụng | Ai có quyền chấp nhận phạm vi, điều kiện và trách nhiệm của bước tiếp theo? |

Một nhóm có thể giữ nhiều trách nhiệm, nhưng không để trách nhiệm bị mất giữa các bên. Cần xác minh cả năng lực thực hiện và công việc hiện có, không chỉ điền tên vào bảng.

### Thay đổi hành vi và phối hợp cũng cần bằng chứng

Nếu phương án thêm kiểm tra trước gửi, cần quan sát người nhập có hiểu phản hồi và có dữ liệu để sửa không. Nếu người nhận được giao thêm xác minh, cần biết công sức và điểm chờ mới.

Nếu người dùng phải nhập lại dữ kiện đã có ở nguồn khác, có thể xuất hiện sai lệch hoặc chuyển gánh nặng. Không kết luận “đào tạo là đủ” trước khi hiểu vướng mắc đến từ kiến thức, quyền truy cập, dữ liệu hay thiết kế luồng.

Các mức sẵn sàng của các nhóm có thể khác nhau. Có thể đề xuất áp dụng giới hạn để xác minh trách nhiệm và cách phối hợp, nhưng phải ghi rõ phạm vi, điều kiện và bước xử lý khi chưa đạt. Không lấy một nhóm thuận lợi để suy ra toàn bộ tổ chức đã sẵn sàng.

## 9. Liên kết khả thi với hai chỉ số phải đo

Có trường dữ liệu chưa đủ để khẳng định đo được. Cần thử dựng lại chỉ số từ nguồn thực tế hoặc dữ liệu đối soát có cấu trúc tương ứng.

### 9.1. Tỷ lệ sai cấp lần đầu

Định nghĩa học tập:

```text
Mẫu số:
  Phiếu có số tiền nguyên dương, đủ chứng từ,
  và cấp thực tế giao lần đầu đã được xác minh.

Tử số:
  Phiếu trong mẫu số được giao lần đầu
  khác cấp theo R3 hoặc R4.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Nếu một phiếu sai cấp rồi được sửa, vẫn giữ lỗi lần đầu. Nếu có phiếu đủ điều kiện nhưng chưa rõ cấp đầu, báo nhóm chưa rõ riêng.

Phiếu tiền không hợp lệ hoặc thiếu chứng từ nhưng đã bị chọn cấp là vi phạm cần báo riêng. Không thêm tùy tiện vào mẫu số trên, không bỏ qua chỉ vì chúng nằm ngoài chỉ số.

Không có mẫu số đủ điều kiện thì ghi chưa tính được theo tập quan sát, không báo 0% như bằng chứng không có lỗi.

### 9.2. Thời gian chờ

Định nghĩa học tập:

```text
Khoảng chờ đã hoàn tất của lần giao đầu
  = lúc người nhận lần đầu bắt đầu xử lý
    - lúc giao lần đầu.
```

Tách ba nhóm:

- Có đủ mốc giao và bắt đầu: tính khoảng chờ đã hoàn tất.
- Xác nhận chưa bắt đầu tại mốc chốt: báo tuổi chờ đang mở riêng.
- Chưa xác minh được mốc hoặc trạng thái bắt đầu: báo dữ liệu chưa rõ.

Không gán dữ liệu thiếu bằng 0. Không mặc định thiếu mốc bắt đầu nghĩa là vẫn đang chờ. Không dùng mốc chốt như thời điểm đã bắt đầu để tính chung vào trung bình hoàn tất.

Thời gian chờ của người nhận sai cấp khác với thời gian đến người có đúng thẩm quyền bắt đầu. Muốn đo chỉ số sau cần thêm mốc sửa cấp và bắt đầu ở cấp đúng.

Đây cũng không phải công sức lao động. Một phiếu nằm chờ 40 phút không chứng minh ai đó đã làm việc liên tục 40 phút. Chưa có SLA thì không kết luận tuân thủ hay vi phạm SLA từ số liệu mô tả.

### 9.3. Khi không dựng lại được chỉ số

Cần xác định khoảng trống nằm ở đâu:

| Khoảng trống | Chiều khả thi bị tác động |
|---|---|
| Không lưu cấp đầu sau khi sửa | Kỹ thuật và vận hành: không tái dựng chỉ số đã định nghĩa |
| Có mốc nhưng không liên kết theo lần giao | Kỹ thuật: dữ liệu chưa đủ nghĩa |
| Thiếu nguồn xác minh trạng thái bắt đầu | Vận hành: chưa phân biệt đang mở với chưa biết |
| Không ai nhận đối soát dữ liệu mâu thuẫn | Tổ chức và vận hành |
| Định nghĩa chỉ số chưa thống nhất | Nghiệp vụ: chưa có câu hỏi chung để đánh giá |

Một kết luận “có báo cáo” không giải quyết những khoảng trống trên.

## 10. Hai ví dụ độc lập giúp phát hiện khả thi bị đánh giá thiếu

### 10.1. Hoàn tiền có yêu cầu gửi trùng

Dữ kiện độc lập: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng.

Nếu mỗi yêu cầu được thực hiện đúng một lần, tổng hoàn là 500.000 đồng; giá trị còn lại sau hai lần hoàn là 400.000 đồng. Không tính bản gửi lại thành một lần hoàn mới để được 700.000 đồng.

Các chiều khả thi cần nhìn:

| Chiều | Câu hỏi |
|---|---|
| Nghiệp vụ | Có phân biệt hai yêu cầu hoàn với ba lần nhận thông điệp không? |
| Kỹ thuật | Khóa nào nhận diện cùng yêu cầu, được truyền qua đâu và ngăn lặp tác động ở đâu? |
| Vận hành | Có đối soát phản hồi với bút toán thực tế và xử lý trạng thái chưa rõ không? |
| Tổ chức | Ai xác minh, ai có quyền xử lý một khoản hoàn sai theo cơ chế đã thống nhất? |

Không dùng riêng số tiền làm khóa chống trùng. Cách xử lý cùng khóa nhưng khác nội dung phải có hợp đồng thực tế. Không tự thêm chính sách hoàn tiền hoặc quyền hủy/bù giao dịch.

Một phản hồi “đã nhận trước đó” chưa chứng minh không tạo thêm bút toán. Một phép thử chỉ kiểm tra API mà không đối soát tác động có thể đánh giá thiếu khả thi từ đầu đến cuối.

### 10.2. API giao hàng sai thứ tự, trùng hoặc thất lạc

Dữ kiện độc lập: sự kiện giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện.

Cần xác định nghĩa nghiệp vụ của thứ tự và nguồn đối soát; kỹ thuật giữ được cặp khóa, bản nhận và dữ liệu thời gian; vận hành biết cách xác minh thiếu/xung đột; tổ chức có trách nhiệm cho dữ liệu và hành động tiếp theo.

Không mặc định bản nhận cuối là sự kiện nghiệp vụ mới nhất. Không có bản ghi chưa chứng minh hoạt động chưa xảy ra. Chưa có hợp đồng chuyển trạng thái hoặc thời hạn chờ thì ghi điểm cần làm rõ, không tự thêm.

Hai ví dụ độc lập này không được cộng vào mẫu số sai cấp hay thời gian chờ của quy trình duyệt phiếu.

## 11. Thực hành A: kết luận khả thi theo từng chiều

### Đề bài

Hai phương án sau đều giả lập, độc lập với hai ví dụ hoàn tiền và API giao hàng. Phạm vi mong muốn là tiếp nhận dữ liệu, thực hiện R1–R4, tạo công việc và cung cấp dữ liệu đo. Giả định có một màn hình và một kênh API cần được bao phủ.

| Bằng chứng | Phương án A | Phương án B |
|---|---|---|
| Ca số tiền | Trong mô phỏng, số âm và 0 bị dừng; số 20.000.000,5 lại được chọn cấp giám đốc | Chín ca nền ở phần 5 có kết quả mô phỏng phù hợp |
| Ca ngưỡng | Trong mô phỏng, 19.999.999 / 20.000.000 / 20.000.001, đủ chứng từ, đều đúng cấp | Đúng cấp trong bộ mô phỏng |
| Thiếu chứng từ | Phản hồi cuối ghi cần bổ sung; chưa có bằng chứng về bước chọn cấp và công việc | Dấu vết mô phỏng thể hiện trả lại trước chọn cấp và không tạo công việc |
| Tích hợp | Màn hình kết nối được ở môi trường thử; API chưa được kiểm tra | Màn hình và API đã được thử ánh xạ trên dữ liệu mẫu; chưa kiểm tra các trường hợp sự cố |
| Dữ liệu đo | Chỉ xuất cấp hiện tại, không giữ cấp đầu sau khi sửa | Có bản mẫu cấp đầu, mốc giao và bắt đầu theo định danh; chưa đối soát độ đầy đủ |
| Hỗ trợ | Có đầu mối tiếp nhận trong thiết kế; chưa thử một hồ sơ sai lệch | Chưa có nhóm xác nhận nhận trách nhiệm tiếp nhận và theo dõi hồ sơ |
| Duy trì | Có đề xuất đội thực hiện sửa, nhưng chưa xác nhận năng lực và công việc | Chưa chốt ai giữ quy tắc, phát hành và hỗ trợ tích hợp |
| Hành động được đề xuất | Bổ sung kiểm tra tính nguyên và dữ liệu lịch sử | Xác định trách nhiệm, đối soát nguồn và thử sự cố trước bước áp dụng |

Các kết quả là mô phỏng học tập, chưa phải bằng chứng thực thi trên sản phẩm hoặc engine cụ thể. Không có yêu cầu tải, ngân sách hay SLA bổ sung.

Hãy thực hiện:

1. Lập kết luận nghiệp vụ, kỹ thuật, vận hành và tổ chức cho từng phương án.
2. Nêu điểm không phù hợp đã biết và điểm chưa đủ căn cứ.
3. Chỉ ra kết luận nào không được suy ra từ việc kết nối thành công.
4. Chọn các hoạt động xác minh/khắc phục tiếp theo cùng bằng chứng cần thu.
5. Viết một kết luận ngắn, chỉ rõ đủ căn cứ cho bước nào và chưa đủ cho bước nào.

### Tự đối chiếu

| Chiều | Phương án A | Phương án B |
|---|---|---|
| Nghiệp vụ | Có điểm không phù hợp: chấp nhận số tiền có phần lẻ. Thiếu bằng chứng thứ tự ở ca thiếu chứng từ | Có bằng chứng mô phỏng phù hợp với R1–R4 trong chín ca; chưa suy rộng sang mọi tích hợp và sự cố |
| Kỹ thuật | Kết nối màn hình mới cho bằng chứng hẹp. API chưa thử; dữ liệu lịch sử không đáp ứng cách đo cấp đầu | Có bằng chứng ánh xạ ở dữ liệu mẫu; còn phải kiểm tra sự cố, độ đầy đủ và điều kiện khác của phạm vi |
| Vận hành | Chưa chứng minh hỗ trợ hoạt động; không tái dựng được chỉ số cấp đầu từ dữ liệu xuất hiện tại | Chưa có người nhận và theo dõi; dữ liệu đo còn cần đối soát |
| Tổ chức | Đội sửa mới là đề xuất; chưa xác nhận trách nhiệm và năng lực | Có khoảng trống rõ về trách nhiệm duy trì, phát hành, hỗ trợ và tiếp nhận hồ sơ |

A không được coi là đáp ứng R1 chỉ vì số âm và 0 đã bị dừng. Điều kiện nguyên là nghĩa vụ riêng. Phản hồi cuối của A không chứng minh R2 đã được tuân thủ.

B có bằng chứng nghiệp vụ sâu hơn trong phạm vi mô phỏng, nhưng chưa đủ căn cứ nói sẵn sàng vận hành. Các khoảng trống trách nhiệm không được bù bằng kết quả kiểm thử đẹp.

Bước tiếp theo có thể gồm:

- Với A, sửa điều kiện số tiền rồi thử lại ca phần lẻ, số âm và 0; thu bằng chứng thứ tự cho thiếu chứng từ; thử API; bổ sung/đối soát lịch sử cấp đầu. Cần cập nhật phạm vi và công sức nếu phải đổi cách lưu dữ liệu.
- Với B, chốt trách nhiệm thực tế và công việc tương ứng; thử một hồ sơ sai lệch từ phát hiện đến đối soát; xác minh dữ liệu đo; thử các sự cố sau khi có hợp đồng xử lý.
- Với cả hai, giữ môi trường, phiên bản, dữ liệu đầu vào, kết quả và giới hạn; không coi hoạt động dự kiến là đã hoàn thành.

Một kết luận phù hợp:

> A có sai lệch nghiệp vụ được xác nhận trong mô phỏng và các khoảng trống tích hợp, lịch sử, hỗ trợ. B hỗ trợ việc tiếp tục xác minh tích hợp và tổ chức vận hành nhờ bằng chứng mô phỏng phù hợp hơn, nhưng chưa đủ căn cứ cho áp dụng trong vận hành. Cần đóng các điều kiện bằng bằng chứng tương ứng trước khi đề nghị bước triển khai; chưa có cơ sở xếp hạng cuối cùng hoặc khẳng định lợi ích đã đạt.

Không nhất thiết phải loại vĩnh viễn A. Có thể sửa và đánh giá lại. Nhưng không giữ trạng thái “đạt” cho phiên bản đang có lỗi trong khi chờ sửa.

## 12. Thực hành B: kiểm tra khả năng dựng lại chỉ số

### Đề bài

Bộ dữ liệu độc lập sau mô phỏng nguồn theo dõi của một bản triển khai. Nó không phải kết quả của A hoặc B ở thực hành trước.

Tất cả thời điểm cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt là 10:00.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao lần đầu | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| T01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:06 |
| T02 | 20.000.000 | Đủ | Trưởng bộ phận; sau đó sửa sang giám đốc | 09:05 | 09:23 |
| T03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| T04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| T05 | 19.000.000 | Đủ | Trưởng bộ phận | 09:30 | Nguồn bắt đầu chưa xác minh |
| T06 | 0 | Thiếu | Không có; dừng ở số tiền | — | — |
| T07 | 25.000.000 | Thiếu | Không có; trả lại trước chọn cấp | — | — |

Cấp đầu và các điều kiện nghiệp vụ đã được xác minh như bảng. T06 không đi tiếp sau kiểm tra số tiền. T07 không chọn cấp hoặc tạo công việc trước khi trả lại.

Chưa có thời điểm người nhận đúng cấp bắt đầu sau khi sửa T02, chưa có phê duyệt cuối, chưa có SLA. Nguồn dữ liệu cấp đầu của T05 đầy đủ dù nguồn bắt đầu còn chưa rõ.

Hãy tính các chỉ số theo phần 9, nêu dữ liệu chưa đủ và giải thích tác động đến kết luận khả thi.

### Tự đối chiếu

Tập sai cấp lần đầu gồm T01–T05: 5 phiếu đủ điều kiện và có cấp đầu được xác minh. T02 phải giao giám đốc nên sai cấp lần đầu.

```text
Tỷ lệ sai cấp lần đầu = 1 / 5 × 100% = 20%.
```

T06, T07 không thuộc mẫu số này và đang xử lý đúng nhánh theo bằng chứng đã cho. Cần tiếp tục giữ chúng trong kiểm tra tuân thủ điều kiện, không bỏ qua các nhóm tương tự nếu phát sinh chọn cấp trái quy tắc.

Ba khoảng chờ đã hoàn tất:

```text
T01: 6 phút.
T02: 18 phút.
T03: 30 phút.

Trung bình = (6 + 18 + 30) / 3 = 18 phút.
```

T04 có tuổi chờ đang mở được xác nhận là 40 phút tại 10:00. Báo riêng.

T05 là dữ liệu bắt đầu chưa xác minh. Không gán 0 và không khẳng định đang mở 30 phút. Cần một trách nhiệm đối soát nguồn; dữ liệu cấp đầu đã xác minh vẫn dùng được cho chỉ số sai cấp.

Khoảng 18 phút của T02 thuộc người nhận lần đầu. Chưa tính được thời gian đến khi người có đúng thẩm quyền bắt đầu, thời gian phê duyệt cuối hoặc tuân thủ SLA.

Bộ dữ liệu hỗ trợ dựng chỉ số trên tập đã xác minh, nhưng vẫn có khoảng trống về nguồn bắt đầu của T05. Không kết luận khả năng đo hoàn chỉnh chỉ vì tính được một số trung bình. Cần báo độ đầy đủ và xử lý khoảng trống bằng kỹ thuật, vận hành hoặc phân công phù hợp với nguyên nhân.

## 13. Ghi khuyến nghị khả thi để quyết định bước tiếp theo

Một báo cáo ngắn nên giữ cấu trúc:

```text
Phương án, phiên bản và phạm vi:
Nghĩa vụ phải đáp ứng:
Bằng chứng đã có theo bốn chiều:
Điểm không phù hợp đã xác nhận:
Điểm chưa đủ căn cứ:
Điều kiện phụ thuộc và trách nhiệm cần chốt:
Hành động khắc phục/xác minh, bằng chứng đóng điều kiện:
Phạm vi đủ căn cứ để tiếp tục:
Bước chưa đủ căn cứ thực hiện:
Điều kiện và lý do phải xem xét lại:
```

Cần phân biệt một hoạt động xác minh với quyết định triển khai. “Thử tích hợp tiếp để kiểm tra ánh xạ” là bước khám phá có câu hỏi cụ thể. “Áp dụng vì có thể sửa” là một kết luận vượt bằng chứng nếu điều kiện bắt buộc vẫn chưa được chứng minh.

Nếu thay đổi phạm vi để khắc phục, cập nhật cả ước lượng, trách nhiệm và phép thử. Không thêm công việc vào phương án mà giữ nguyên giả định cũ. Nếu một điều kiện làm phương án không còn phù hợp, giải thích nghĩa vụ nào không đáp ứng và bằng chứng nào dẫn đến kết luận.

Bốn chiều khả thi giúp thấy một phương án có thể được thiết kế đúng, hoạt động qua các thành phần, vận hành bằng con người và duy trì trong tổ chức đến mức nào. Kết luận có ích phải chỉ ra điều đã biết, điều còn thiếu và bước tiếp theo có căn cứ, thay vì dùng một nhãn “khả thi” để che các điều kiện chưa được giải quyết.
