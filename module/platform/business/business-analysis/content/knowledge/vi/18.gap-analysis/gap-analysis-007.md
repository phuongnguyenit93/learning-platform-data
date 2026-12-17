# Xác định rủi ro khi giữ nguyên hiện trạng hoặc chỉ xử lý một phần

Sau khi tìm được chênh lệch, một tổ chức có thể chưa xử lý ngay hoặc chỉ triển khai một phần. BA cần làm rõ điều gì tiếp tục có thể xảy ra, kiểm soát nào đang có, phần nào được cải thiện và phần nào vẫn chưa được bảo vệ.

Giữ nguyên hiện trạng là một phương án cần phân tích. Xử lý một phần cũng có thể phù hợp khi có phạm vi, điều kiện và cách theo dõi rõ. Điều quan trọng là không gọi một thay đổi nhỏ là đã giải quyết toàn bộ vấn đề, hoặc dùng kết quả báo cáo thiếu căn cứ để kết luận rủi ro không còn.

Bài học sử dụng quy trình duyệt phiếu đề nghị chi. Một ca hoàn tiền độc lập minh họa rủi ro của việc chỉ sửa giao diện trong khi hành vi gửi trùng và dữ liệu nghiệp vụ chưa được xử lý. Các quan sát và phương án đều là dữ liệu giả lập để thực hành.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt chênh lệch đã quan sát, sự cố đã xảy ra và rủi ro tương lai.
- Mô tả rủi ro theo điều kiện, sự kiện và hệ quả.
- Đánh giá giữ nguyên hiện trạng dựa trên các kiểm soát thật sự đang có.
- Xác định phần được xử lý, rủi ro còn lại và rủi ro mới do thay đổi.
- Phân biệt tăng khả năng phát hiện với ngăn ngừa sai lệch.
- Thiết kế lộ trình xử lý một phần có điều kiện và cách theo dõi.
- Dùng chỉ số phù hợp để không che sai cấp, phiếu chờ hoặc dữ liệu thiếu.

## 2. Bắt đầu bằng sự phân biệt giữa vấn đề và rủi ro

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Chênh lệch | Hiện trạng chưa đáp ứng trạng thái cần có | Điều kiện chọn giám đốc dùng > 20 triệu thay vì >= 20 triệu |
| Sự kiện đã xảy ra | Trường hợp cụ thể có bằng chứng | Một phiếu đúng 20 triệu bị phân công trưởng bộ phận |
| Rủi ro | Sự kiện chưa chắc chắn có thể ảnh hưởng kết quả trong tương lai | Các phiếu tiếp theo ở đúng ngưỡng có thể tiếp tục bị chuyển sai |
| Biện pháp hiện có | Cách đang ngăn, phát hiện hoặc hạn chế hệ quả | Người nhận kiểm tra nơi nhận trước khi xem xét |
| Rủi ro còn lại | Phần rủi ro vẫn tồn tại sau biện pháp đang xét | Người nhận có thể chưa phát hiện hoặc việc chuyển lại vẫn mất thời gian |

Một sự kiện đã xảy ra là căn cứ để phân tích rủi ro, nhưng không tự cho biết tần suất trong toàn bộ quần thể. Một mẫu có một sai lệch không chứng minh mọi trường hợp tương tự đều sẽ sai.

Hiện trạng thường đã có một số kiểm soát. Không gọi toàn bộ rủi ro hiện tại là rủi ro “khi không có kiểm soát” nếu thực tế vẫn có người kiểm tra hoặc đối soát.

## 3. Viết một phát biểu rủi ro có thể thảo luận

Có thể dùng cấu trúc:

```text
Nếu điều kiện hoặc điểm yếu X tiếp tục tồn tại,
sự kiện Y có thể xảy ra,
dẫn đến hệ quả Z đối với kết quả cần đạt.
```

Ví dụ:

> Nếu điều kiện ngưỡng vẫn bỏ giá trị bằng 20 triệu khỏi nhánh giám đốc, phiếu đủ điều kiện đúng ngưỡng có thể được phân công sai, dẫn đến chuyển lại, chờ thêm hoặc có quyết định ở sai cấp nếu không phát hiện.

Phát biểu này tách ba nội dung: điểm yếu, sự kiện và hệ quả. Nó chưa khẳng định đã có quyết định sai hoặc thiệt hại tài chính.

Một dòng rủi ro nên có thêm:

- Phạm vi và thời gian xem xét.
- Bằng chứng của điểm yếu.
- Kiểm soát đang có và bằng chứng về hiệu quả của chúng.
- Phần chưa biết.
- Người theo dõi và cơ chế xử lý.
- Chỉ số hoặc tín hiệu để xem xét lại.

Không chỉ ghi “rủi ro cao” mà thiếu sự kiện và hệ quả cụ thể.

## 4. Căn cứ của tình huống duyệt chi

### 4.1. Quy tắc bắt buộc

1. Kiểm tra số tiền trước: phải là số nguyên dương. Số 0, âm và có phần thập phân không hợp lệ; không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn hoặc phân công cấp không đồng nghĩa khoản chi được chấp thuận. Dữ kiện chưa có SLA, danh mục chứng từ, ủy quyền hoặc chính sách tự duyệt. Không tạo ra các chính sách đó để làm phương án xử lý rủi ro có vẻ đầy đủ.

### 4.2. Quan sát giả lập về hiện trạng

Trong môi trường thực hành:

- Một đường nhận dữ liệu cho phép giá trị 0 hoặc số thập phân đi tiếp.
- Có trường hợp chọn/phân công cấp trước khi đủ chứng từ.
- Một điều kiện ngưỡng bỏ sót đúng 20 triệu.
- Báo cáo đang dùng cấp mới nhất sau sửa để nhận diện sai cấp.
- Một số dấu thời gian bắt đầu xem xét bị thiếu.
- Người nhận đôi khi phát hiện phân công sai và chuyển về điều phối, như P02 bên dưới.

Đây là các quan sát học tập. Chưa có bằng chứng về hiệu quả phát hiện đầy đủ của con người, tần suất toàn doanh nghiệp hoặc thiệt hại tài chính. Không tự coi người nhận luôn phát hiện được sai lệch.

Bài giả định người đề nghị sửa/bổ sung, kế toán kiểm tra và điều phối, cấp phù hợp ra quyết định. Những giả định trách nhiệm này cần được xác nhận khi dùng thật.

## 5. Bộ dữ liệu để nhìn thấy rủi ro báo cáo

Mọi thời điểm cùng ngày, theo giờ lịch. Chốt lúc **10:00**. Số tiền và chứng từ là dữ liệu tại lần phân công đầu. Các mã là phiếu độc lập.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp đầu | Phân công đầu | Bắt đầu xem xét |
|---|---:|---|---|---|---|
| P01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| P02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:25 |
| P03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| P04 | 12.000.000 | Đủ | Trưởng bộ phận | 09:20 | Chưa bắt đầu |
| P05 | 21.000.000 | Đủ | Giám đốc | 09:30 | Đã bắt đầu, thiếu thời điểm |
| P06 | 20.000.000 | Thiếu | Giám đốc | 09:35 | Chưa bắt đầu |

P02 được sửa sang giám đốc lúc 09:15. Trước 09:25 chưa có người duyệt nào thực tế xem xét. Thông tin cấp đầu được giữ trong dữ liệu phục vụ bài; báo cáo hiện trạng giả lập chỉ nhìn cấp mới nhất nên sẽ thấy P02 là giám đốc.

Không có đủ dữ liệu trong bảng để kết luận quyết định cuối hoặc việc thanh toán đã xảy ra. Phạm vi phân tích là đầu vào, phân công, chờ và khả năng theo dõi.

### 5.1. Quy ước đo

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện nghĩa là số tiền nguyên dương và đủ chứng từ. Sửa cấp không xóa sai lệch lần đầu. Phiếu chưa đủ điều kiện đã phân công là lỗi đầu vào riêng, không đưa vào mẫu số sai cấp này. Mẫu số 0 thì tỷ lệ chưa xác định.

Phiếu chưa bắt đầu báo tuổi hàng đợi, không dùng 0 làm chờ kết thúc. Phiếu đã bắt đầu nhưng thiếu mốc là thiếu dữ liệu. Mốc hoàn tất quyết định không thay bắt đầu. Thời gian bổ sung ngoài hàng đợi duyệt cần phép đo riêng.

## 6. Phân tích rủi ro khi giữ nguyên hiện trạng

Giữ nguyên có thể có lý do như chờ xác minh, giới hạn nguồn lực hoặc cần một thay đổi phụ thuộc. Lý do đó cần được ghi, đồng thời mô tả điều gì tiếp tục phơi lộ trong thời gian chờ.

| Mã | Điều kiện đang có | Sự kiện có thể tiếp tục xảy ra | Hệ quả cần xem xét | Kiểm soát/giới hạn đã biết |
|---|---|---|---|---|
| R1 | Đường nhận chưa chặn đúng số tiền | Phiếu không nguyên dương vẫn đến bước chọn cấp | Xử lý dựa trên đầu vào không đạt, phát sinh sửa hoặc quyết định không phù hợp điều kiện | Chưa có bằng chứng mọi đường đều được chặn ở bước sau |
| R2 | Chọn cấp trước chứng từ đủ | Phiếu thiếu hồ sơ vào luồng duyệt | Trả lại, chờ hoặc xem xét khi chưa đủ căn cứ | Kiểm tra sau phân công chỉ phát hiện muộn, không xóa việc đã chọn sớm |
| R3 | Điều kiện ngưỡng bỏ giá trị bằng | Phiếu đủ điều kiện đúng 20 triệu đến trưởng bộ phận | Chuyển lại hoặc sai thẩm quyền nếu không phát hiện | P02 đã được phát hiện và sửa; chưa biết hiệu quả ở mọi phiếu |
| R4 | Báo cáo dùng cấp mới nhất | Sai cấp đầu biến mất khỏi chỉ số | Đánh giá sai chất lượng, không nhận diện nơi cần sửa | Dữ liệu nguồn có thể hỗ trợ nếu truy được lần đầu |
| R5 | Thiếu mốc bắt đầu và xử lý phiếu chờ chưa đúng | Báo cáo thời gian thấp giả hoặc không đầy đủ | Quyết định cải tiến dựa trên bức tranh lệch | Cần tách đang chờ và thiếu dữ liệu |
| R6 | Chưa xác minh năng lực nhận việc | Phiếu đủ điều kiện tiếp tục tồn tại hàng đợi | Người đề nghị chờ lâu dù định tuyến đã đúng | Chưa có SLA hoặc dữ liệu đủ để quy nguyên nhân |

Các hệ quả trên không đồng nghĩa đã có mất tiền hoặc quyết định cuối sai. Bằng chứng hiện đủ để thấy điểm yếu và một số sự kiện, chưa đủ lượng hóa mọi tác động.

Không dùng việc P02 được sửa để kết luận R3 bằng 0. Sửa giúp hạn chế một phần hệ quả, nhưng vẫn có chuyển lại và rủi ro phụ thuộc phát hiện.

## 7. Đánh giá xử lý một phần theo phần được bảo vệ

Một phương án một phần cần trả lời:

1. Chênh lệch nào được xử lý?
2. Những đường dữ liệu và nhóm phiếu nào được bao phủ?
3. Kiểm soát nào chưa thay đổi?
4. Các biện pháp còn lại phụ thuộc vào ai?
5. Rủi ro nào còn lại và rủi ro nào có thể phát sinh do thay đổi?
6. Kết quả nào cho phép bước tiếp theo?

### 7.1. So sánh bốn phương án giả lập

| Phương án | Phần thay đổi | Phần vẫn chưa được giải quyết |
|---|---|---|
| A — Giữ nguyên và tiếp tục theo dõi bằng cách hiện có | Chưa đổi cơ chế | Các điều kiện lỗi và giới hạn báo cáo còn tồn tại |
| B — Chỉ sửa ngưỡng | Đúng 20 triệu được đưa vào nhánh giám đốc khi quy tắc được áp dụng | Số tiền không hợp lệ, thiếu chứng từ, lịch sử và dấu thời gian |
| C — Chỉ thêm báo cáo | Có thêm nơi xem số liệu | Không ngăn sai lệch; nếu dùng dữ liệu/công thức cũ, có thể hiển thị sai rõ hơn |
| D — Xử lý theo giai đoạn có điều kiện | Ưu tiên kiểm tra đầu vào, thứ tự và ngưỡng; ghi tối thiểu lịch sử; phần chưa xong có cách theo dõi tạm thời đã thống nhất | Năng lực vận hành, chất lượng ghi nhận và các phạm vi ngoài giai đoạn vẫn cần theo dõi |

D là mô tả hướng thiết kế, chưa phải một kế hoạch đã xác nhận. Cần ước lượng, phân định trách nhiệm và xác minh phạm vi trước khi triển khai.

### 7.2. Chỉ sửa ngưỡng không xử lý được mọi đường sai

Phương án B có thể khép một lỗi: đúng 20 triệu không còn đi nhầm nhánh vì điều kiện >. Nhưng nếu quy tắc vẫn được gọi khi chứng từ thiếu, phiếu chưa đủ điều kiện sẽ tiếp tục được chọn cấp.

Nếu tự động hóa làm bước chọn diễn ra nhanh hơn trước khi điều kiện được kiểm tra, có thể tăng tốc đường đi sai. Đây là rủi ro mới cần kiểm tra, không phải lợi ích đã được chứng minh của thay đổi.

Cần chạy lại cả ca đủ điều kiện và ca thiếu chứng từ. Không chỉ thử đúng 20 triệu với hồ sơ đủ rồi tuyên bố toàn bộ luồng duyệt đã an toàn.

### 7.3. Chỉ thêm báo cáo là tăng quan sát, chưa phải ngăn lỗi

Một báo cáo dùng cấp cuối có thể cho P02 là đúng và hiển thị tỷ lệ sai cấp bằng 0. Nếu không sửa định nghĩa và nguồn, thêm biểu đồ chưa khép R4.

Báo cáo có dữ liệu đúng giúp phát hiện, nhưng không tự chặn đầu vào hoặc ngăn người dùng chọn sai. Cần phân biệt kiểm soát phòng ngừa và kiểm soát phát hiện.

Tăng số cảnh báo cũng chưa chứng minh xử lý nhanh hơn. Phải có nơi nhận, hành động và cách kết thúc; nếu không, cảnh báo có thể trở thành việc tồn đọng mới.

## 8. Phân biệt rủi ro hiện tại, còn lại và mới phát sinh

| Loại | Câu hỏi | Ví dụ |
|---|---|---|
| Rủi ro hiện tại | Với cơ chế và kiểm soát đang có, điều gì còn có thể xảy ra? | Đúng 20 triệu vẫn có thể đi sai cấp |
| Rủi ro còn lại sau biện pháp | Sau phần sửa được đề xuất, điều gì vẫn chưa được bảo vệ? | Sửa ngưỡng nhưng vẫn chọn cấp trước chứng từ |
| Rủi ro mới do thay đổi | Biện pháp có tạo điểm yếu hoặc phụ thuộc mới không? | Báo cáo mới tạo cảm giác đã hết lỗi trong khi công thức chỉ dùng cấp cuối |
| Rủi ro khi chuyển đổi | Khi hai cách làm cùng tồn tại, có gì không nhất quán? | Một đường nhận đã chặn số tiền, đường khác vẫn cho qua |

Các loại không nhất thiết độc lập hoàn toàn. Cần liên kết để tránh đếm cùng một hệ quả nhiều lần.

Một phương án triển khai đầy đủ các yêu cầu đã biết vẫn không đồng nghĩa rủi ro bằng 0. Cần tiếp tục xem chất lượng dữ liệu, thay đổi quy tắc, năng lực con người và những tình huống chưa có trong phạm vi.

Không gọi mọi thứ chưa sửa là rủi ro mới. Nếu điểm yếu đã tồn tại và không thay đổi, đó là phần rủi ro hiện tại còn giữ lại.

## 9. Đánh giá mức độ mà không tạo độ chính xác giả

Có thể xem xét:

| Chiều | Nội dung cần biết |
|---|---|
| Hệ quả | Ảnh hưởng đến điều kiện, thẩm quyền, thời gian, dữ liệu và người dùng |
| Khả năng phát sinh | Dòng đến, điều kiện gây lỗi, tần suất quan sát và phạm vi chưa biết |
| Mức phơi lộ | Những đường nhận, nhóm phiếu và thời gian còn áp dụng cơ chế |
| Khả năng phát hiện | Có phát hiện trước tác động quan trọng hay sau đó? |
| Khả năng khôi phục | Có lịch sử, nguồn xác nhận và quyền xử lý phù hợp không? |
| Tính cấp thiết | Có phụ thuộc hoặc thời điểm cần xem xét nào đã được xác nhận? |

Các mức cao/vừa/thấp cần tiêu chí thống nhất. Nếu chưa có dữ liệu khả năng phát sinh, ghi chưa xác định; không tự chấm thấp vì mới thấy một trường hợp.

Không nhân các điểm thứ bậc rồi coi kết quả là số tiền tổn thất. Không suy tỷ lệ toàn doanh nghiệp từ một mẫu nhỏ có chủ đích.

Cũng cần tách tác động đã thấy và tác động có thể xảy ra. Với P02, đã có phân công sai và sửa sau 10 phút. Chưa đủ để nói mọi phút trong đoạn đó chắc chắn có thể tiết kiệm hoặc đã có quyết định sai thẩm quyền.

## 10. Thiết kế biện pháp tạm thời có giới hạn

Một biện pháp tạm thời nên có phạm vi, người thực hiện, dữ liệu cần giữ, điều kiện kết thúc và ngày/kỳ xem lại do tổ chức xác nhận.

Ví dụ đề xuất:

| Khoảng chưa xử lý xong | Biện pháp tạm thời có thể xem xét | Giới hạn |
|---|---|---|
| Chưa tự động chặn đầy đủ đầu vào | Kiểm tra thủ công trước điểm chọn cấp, ghi kết quả và phiên bản | Chỉ phù hợp nếu thật sự chưa có chọn cấp trước kiểm tra |
| Chưa có tra cứu lịch sử đầy đủ | Giữ nguồn lần phân công đầu theo cách được thống nhất | Cần kiểm tra tính đầy đủ, không chỉ lưu trạng thái cuối |
| Chưa đủ mốc thời gian | Báo riêng dữ liệu thiếu, bổ sung từ nguồn phù hợp khi có | Không suy đoán hoặc gán bằng 0 |
| Chưa rõ năng lực hàng đợi | Theo dõi số lượng và tuổi phiếu, khảo sát lịch nguồn lực | Chưa tự tạo SLA hoặc đổi cấp duyệt |

Kiểm tra sau khi đã phân công thiếu chứng từ là biện pháp phát hiện muộn, không tương đương ngăn chọn sớm. Phải giữ đúng mô tả để biết rủi ro còn lại.

Nếu cần chấp nhận một phần rủi ro trong thời gian chờ, vai trò có thẩm quyền của tổ chức phải biết phạm vi, lý do, biện pháp và điều kiện xem lại. BA chuẩn bị thông tin cho quyết định; không tự quyết định thay về mức rủi ro tổ chức được phép chấp nhận.

## 11. Ca độc lập: chỉ sửa nút gửi hoàn tiền

### 11.1. Dữ kiện

Đơn hàng có số tiền 900.000 đồng:

- R1 hoàn 300.000 đồng.
- R2 hoàn 200.000 đồng.
- R2 được gửi trùng.
- Nguồn đối soát xác nhận R1 và R2 thành công một lần mỗi yêu cầu.
- Trong dữ liệu giả lập, sổ theo dõi nội bộ đếm mỗi lần truyền R2 như một khoản hoàn riêng.

Ca này độc lập với duyệt chi; không áp dụng ngưỡng trưởng bộ phận/giám đốc.

### 11.2. Điều đã xảy ra và rủi ro cần phân biệt

Kết quả đúng theo bằng chứng:

```text
Đã hoàn thực tế được xác nhận = 300.000 + 200.000 = 500.000 đồng
Phần còn lại = 900.000 − 500.000 = 400.000 đồng
```

Sổ nội bộ đếm ba dòng sẽ hiển thị 700.000 đồng đã hoàn và 200.000 đồng còn lại. Đây là sai lệch ghi nhận đã có bằng chứng. Nó chưa chứng minh bên thực hiện đã hoàn thêm 200.000 đồng, vì nguồn đối soát xác nhận mỗi yêu cầu thành công một lần.

Rủi ro tương lai khác là một bản gửi lại có thể bị biến thành yêu cầu nghiệp vụ mới nếu cơ chế không liên kết đúng. Muốn đánh giá tác động thực hiện trùng cần biết hành vi của cả phía nội bộ và bên nhận, không suy từ số dòng hiển thị.

### 11.3. Vì sao khóa nút chưa đủ?

Giả sử phương án một phần chỉ vô hiệu hóa nút sau lần bấm đầu:

| Phần được cải thiện | Phần còn lại |
|---|---|
| Có thể giảm bấm lặp tại màn hình đó | Gửi lại do giao tiếp, ứng dụng khác hoặc tiến trình nền vẫn có thể xảy ra |
| Người dùng nhìn thấy trạng thái đã gửi | Chưa chứng minh kết quả bên ngoài đã xác định |
| Giảm một đường tạo bản gửi lặp | Chưa sửa sổ nội bộ đang cộng theo lần truyền |
| Có phản hồi giao diện | Chưa có bằng chứng cơ chế liên kết yêu cầu nghiệp vụ đúng ở mọi đường |

Cần nhận biết R2 bằng định danh nghiệp vụ, liên kết các lần truyền, đối soát kết quả và tính tổng theo kết quả xác nhận. Không nhận biết trùng chỉ bằng số tiền vì hai yêu cầu thật sự khác nhau có thể cùng số tiền.

Nếu một phần mới chỉ sửa cách hiển thị, vẫn phải xác minh cơ chế thực hiện. Nếu đã sửa cơ chế liên kết cho tương lai, dữ liệu lịch sử bị đếm sai vẫn cần được xử lý có căn cứ. Không tự gửi một giao dịch mới để “sửa” sai lệch ghi nhận.

## 12. Thiết kế theo dõi rủi ro sau quyết định

| Rủi ro | Tín hiệu cần theo dõi | Phản ứng cần được xác nhận |
|---|---|---|
| Đầu vào vượt kiểm tra | Bất kỳ phiếu không nguyên dương nào được chọn/phân công | Xác minh đường đi và xử lý điều kiện trước bước tiếp |
| Chứng từ bị bỏ qua | Có chọn cấp khi chưa đủ chứng từ | Làm rõ, sửa luồng và giữ sự kiện sai lệch |
| Sai ngưỡng | Phân công đầu không khớp số tiền hợp lệ | Kiểm tra quy tắc, dữ liệu và nguồn thao tác |
| Lịch sử bị che | Không truy được cấp đầu hoặc báo cáo chỉ nhìn cấp cuối | Xác minh nguồn và cách tính |
| Dữ liệu chờ thiếu | Đã bắt đầu nhưng không có mốc | Báo thiếu, tìm nguồn; không thay bằng 0 |
| Tồn đọng tăng | Số lượng, tuổi hàng đợi và cơ cấu phiếu thay đổi | Khảo sát nguyên nhân và năng lực, không tự đổi thẩm quyền |
| Hoàn tiền bị đếm lặp | Nhiều lần truyền cùng yêu cầu làm tăng tổng nghiệp vụ | Liên kết, đối soát và sửa ghi nhận có bằng chứng |

Với các điều kiện bắt buộc, một trường hợp sai đã là tín hiệu cần xem xét. Với thời gian chờ, mức kích hoạt và lịch tính cần được xác nhận trước; bài chưa có SLA.

Khi so sánh trước/sau, giữ cùng định nghĩa, mẫu số, phạm vi và cách chọn nhóm. Có thêm dữ liệu có thể khiến số lỗi phát hiện tăng; cần xem đó là thay đổi quan sát hay thay đổi hành vi thực tế.

## 13. Thực hành

Phần này chỉ chứa đề bài. Hãy hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Lập ba dòng rủi ro

Chọn ba trong R1–R6.

Với mỗi dòng, ghi:

1. Điều kiện và bằng chứng.
2. Sự kiện tương lai có thể xảy ra.
3. Hệ quả đã có căn cứ hoặc còn cần xác minh.
4. Kiểm soát hiện có và giới hạn.
5. Rủi ro còn lại nếu chỉ sửa ngưỡng.
6. Việc cần làm trước khi quyết định giữ nguyên.

Không tự đặt xác suất, số tiền tổn thất hoặc SLA.

### Bài 2. Tính đúng để không che rủi ro

Dùng P01–P06:

1. Tính tỷ lệ sai cấp lần đầu.
2. Tính chờ trung bình trên nhóm đủ hai mốc.
3. Báo riêng phiếu đang chờ, dữ liệu thiếu và lỗi đầu vào.
4. Nếu chỉ dùng cấp sau sửa của P02, báo cáo sẽ sai thế nào?
5. Nếu gán P04 và P05 chờ bằng 0 rồi lấy trung bình năm phiếu đủ điều kiện, kết quả là bao nhiêu và vì sao không hợp lệ?

### Bài 3. Đánh giá phương án một phần

Đánh giá:

- A: Chỉ sửa điều kiện > thành >=.
- B: Chỉ thêm dashboard nhưng vẫn dùng cấp mới nhất.
- C: Chặn số tiền trên giao diện, chưa kiểm tra đường nhận khác.
- D: Giữ kiểm tra trước chọn cấp bằng một cơ chế tạm thời được thống nhất, giữ lịch sử và báo dữ liệu thiếu.
- E: Bỏ kiểm tra chứng từ để giảm chờ.

Với A–D, nêu phần cải thiện và phần còn lại. Với E, đối chiếu quy tắc bắt buộc.

### Bài 4. Phân tích ca hoàn tiền

Yêu cầu:

1. Tính số đã hoàn và phần còn lại theo nguồn xác nhận.
2. Phân biệt sai sổ nội bộ với bằng chứng thực hiện hoàn thừa.
3. Nêu rủi ro còn lại khi chỉ khóa nút gửi.
4. Nêu vì sao sửa cơ chế tương lai chưa tự sửa dữ liệu cũ.
5. Viết một tiêu chí theo dõi không đếm lần truyền như giao dịch nghiệp vụ.

## 14. Tự đối chiếu

### Đối chiếu Bài 1

Một dòng cho R3 có thể viết: nếu ngưỡng vẫn dùng > 20 triệu, phiếu đủ điều kiện đúng ngưỡng có thể tiếp tục đến trưởng bộ phận, gây chuyển lại hoặc sai thẩm quyền nếu không phát hiện. P02 là bằng chứng đã có một phân công sai.

Người nhận đã phát hiện và sửa trong ca P02, nhưng chưa có bằng chứng luôn phát hiện. Nếu chỉ sửa ngưỡng, rủi ro này được xử lý trong phạm vi biểu thức được sửa; R1, R2 và các đường/cấu hình chưa bao phủ vẫn cần kiểm tra.

Một dòng cho R4 cần giữ rõ rằng báo cáo sai có thể làm quyết định cải tiến dựa trên thông tin lệch. Chưa có căn cứ để nói mọi báo cáo hoặc mọi quyết định đã sai.

Một dòng cho R6 không được tự quy chờ dài cho thiếu người. Cần khối lượng, lịch, cách nhận việc và cơ cấu phiếu trước khi kết luận nguyên nhân.

### Đối chiếu Bài 2

P01–P05 đủ điều kiện đã phân công. P02 sai lần đầu:

```text
Tỷ lệ sai cấp = 1 / 5 × 100% = 20%
```

P06 thiếu chứng từ mà đã phân công là lỗi kiểm soát đầu vào riêng, không đưa vào mẫu số sai cấp. P05 vẫn thuộc mẫu số này vì điều kiện và cấp đầu có dữ liệu, dù thiếu mốc bắt đầu.

P01, P02, P03 có chờ 10, 20, 30 phút. Trung bình trên ba phiếu là **20 phút**.

P04 đang chờ 40 phút tại chốt, chưa có khoảng chờ kết thúc. P05 đã bắt đầu nhưng thiếu mốc. P06 không thuộc nhóm đủ điều kiện đang chờ; nó là một trường hợp bị đưa vào phân công quá sớm.

Nếu chỉ dùng cấp mới nhất, P02 thành giám đốc nên báo cáo có thể ghi **0/5 = 0%**. Điều đó che lỗi đầu, không chứng minh chất lượng đã tốt lên.

Nếu gán P04 và P05 bằng 0:

```text
Trung bình sai = (10 + 20 + 30 + 0 + 0) / 5 = 12 phút
```

Giá trị thấp hơn này do thay trạng thái chưa kết thúc và dữ liệu thiếu bằng số giả. Nó không phải cải thiện thực tế.

### Đối chiếu Bài 3

A sửa được biểu thức ngưỡng tương ứng, nhưng chưa xử lý đầu vào, thứ tự chứng từ, lịch sử hoặc thời gian. Cần kiểm tra các đường và phiên bản liên quan.

B có thể tăng khả năng xem số liệu, nhưng nếu giữ công thức sai thì rủi ro báo cáo còn nguyên và có thể tạo cảm giác đã kiểm soát được. Dashboard không tự ngăn phân công sai.

C có thể giảm lỗi ở một màn hình, chưa chứng minh các đường khác đã chặn. Cần xác định và kiểm chứng các điểm nhận thực sự có thể tạo tác động.

D là hướng xử lý theo giai đoạn có điều kiện. Phải kiểm tra cơ chế tạm thời thật sự ở trước chọn cấp, có người thực hiện, đủ dữ liệu và cách xem lại. Không coi một mô tả đề xuất là bằng chứng biện pháp đã hoạt động.

E trái điều kiện bắt buộc. Giảm thời gian bằng bỏ kiểm tra không khép rủi ro mà làm mất kiểm soát.

### Đối chiếu Bài 4

Theo nguồn xác nhận:

```text
Đã hoàn = 500.000 đồng
Còn lại = 400.000 đồng
```

Sổ hiển thị 700.000 đồng là sai ghi nhận do đếm R2 hai lần. Nguồn xác nhận chỉ ra mỗi yêu cầu thành công một lần, nên chưa có bằng chứng thực hiện hoàn thêm 200.000 đồng.

Khóa nút chỉ bảo vệ một đường tương tác. Gửi lại do giao tiếp hoặc đường khác, kết quả chưa rõ và sổ cộng theo lần truyền vẫn là những phần cần xử lý.

Sửa cơ chế tương lai không tự đổi các bản ghi lịch sử. Cần đối soát theo định danh, giữ căn cứ và điều chỉnh ghi nhận phù hợp; không tạo một tác động hoàn tiền mới để làm khớp sổ.

Một tiêu chí là: với cùng đơn hàng và R2, nhiều lần truyền liên kết cùng một yêu cầu; khi có xác nhận thành công một lần, tổng nghiệp vụ chỉ tăng 200.000 đồng một lần. Hai yêu cầu khác nhau không được gộp chỉ vì cùng số tiền.

## 15. Chuẩn bị thông tin cho quyết định

Hồ sơ quyết định nên nêu phương án giữ nguyên hoặc phạm vi sửa, lý do, các kiểm soát đang có, rủi ro còn lại, phần chưa biết, người theo dõi và điều kiện xem lại. Nếu có chấp nhận rủi ro tạm thời, cần đúng vai trò có thẩm quyền và cách theo dõi được tổ chức xác nhận.

Ưu tiên có thể thay đổi khi thêm bằng chứng về phạm vi, khả năng phát sinh hoặc hiệu quả kiểm soát. Cần giữ lý do thay đổi để không biến một quyết định tạm thời thành cách làm kéo dài mà không ai xem lại.

Phân tích tốt không hứa rủi ro bằng 0. Nó giúp bên ra quyết định hiểu rõ phần nào được cải thiện, phần nào vẫn phơi lộ và bằng chứng nào cần có để bước tiếp theo hợp lý.
