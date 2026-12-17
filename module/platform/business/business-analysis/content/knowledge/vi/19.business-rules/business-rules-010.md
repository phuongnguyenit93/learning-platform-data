# Liên kết quy tắc với yêu cầu, quy trình và quyết định

Một quy tắc có thể được nhắc đúng trong danh mục nhưng bị diễn đạt khác trong yêu cầu, gọi sai thời điểm trong quy trình hoặc cấu hình sai trong bảng quyết định. Nếu chỉ kiểm tra từng tài liệu riêng lẻ, các bên có thể cùng cho rằng phần của mình đúng trong khi hành vi tổng thể vẫn sai.

BA cần xây liên kết giữa nguồn quy tắc, yêu cầu, bước quy trình và quyết định, rồi dùng ca và dữ liệu để kiểm chứng các liên kết đó. Mục tiêu không phải tạo một ma trận đầy dấu tích mà là giữ được ý nghĩa, phạm vi và phiên bản từ điều nghiệp vụ yêu cầu tới điều thực tế được thực hiện.

Bài học dùng quy trình phân luồng phiếu giả lập. Mã quy tắc, yêu cầu, bước và quyết định là định danh học tập, không phải đường dẫn hoặc cấu hình của một hệ thống thực tế.

## 1. Mỗi hiện vật trả lời một câu hỏi khác nhau

| Hiện vật | Câu hỏi chính | Ví dụ |
|---|---|---|
| Nguồn nghiệp vụ | Vì sao có căn cứ coi phát biểu này là điều cần tuân thủ? | Quy tắc giả lập được cung cấp cho bài |
| Danh mục quy tắc | Điều kiện/ràng buộc/kết luận là gì và áp dụng ở đâu? | Từ 20 triệu tới giám đốc khi tiền hợp lệ, chứng từ đủ |
| Yêu cầu | Giải pháp hoặc cách vận hành phải có hành vi nào? | Chỉ cho chọn cấp sau khi đạt các điều kiện |
| Quy trình | Công việc diễn ra khi nào, theo thứ tự nào, ai/bên nào tham gia? | Kiểm tra tiền, chứng từ, chọn cấp rồi phân công |
| Quyết định | Với đầu vào thuộc miền áp dụng, cần kết luận gì? | Cấp yêu cầu là trưởng bộ phận hay giám đốc |
| Ca kiểm chứng | Dùng tình huống nào để chứng minh đúng? | Đúng 20 triệu đủ chứng từ phải tới giám đốc |
| Dữ liệu thực thi | Hệ thống/người thực hiện đã làm gì trong phạm vi quan sát? | Lần đầu thực tế phân cho cấp nào, lúc nào |

Không dùng BPMN thay toàn bộ logic quyết định, cũng không dùng bảng quyết định để thay mọi thứ tự công việc. Chọn cấp khác với phân công một người cụ thể và khác quyết định chấp thuận cuối cùng.

Một quy tắc có thể được dùng trong nhiều yêu cầu hoặc quy trình; một yêu cầu có thể cần nhiều quy tắc. Quan hệ thường là nhiều–nhiều.

## 2. Giữ căn cứ nghiệp vụ và thuật ngữ chung

Quy tắc giả lập được cung cấp:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu hợp lệ, đủ chứng từ dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, người dùng cụ thể hoặc tiêu chí chấp thuận cuối cùng. Không tự thêm các nội dung này vào một hiện vật rồi coi liên kết tới danh mục là bằng chứng chúng đã được xác nhận.

Các thuật ngữ cần thống nhất:

- **Phiếu** có thể đi qua nhiều lượt gửi/bổ sung.
- **Lượt gửi** là đơn vị phân tích của ví dụ, phân biệt với gửi lại cùng lượt do truyền lặp.
- **Lần phân công** phân biệt lần đầu với các lần sửa/chuyển sau.
- **Đủ**, **thiếu** và **chưa xác minh được chứng từ** là các trạng thái khác nhau.
- **Cấp yêu cầu**, **người được phân công** và **người đã duyệt** không đồng nghĩa.
- **Đã phân công** chưa có nghĩa người nhận đã bắt đầu hoặc đã chấp thuận.

Nếu các hiện vật dùng các khái niệm khác nhau dưới cùng một tên, mã liên kết đúng vẫn không bảo đảm ý nghĩa đúng.

## 3. Tạo định danh và loại quan hệ rõ ràng

Có thể dùng mã ổn định cho quy tắc, yêu cầu, bước quy trình, quyết định và ca. Mã không nên thay mỗi lần đổi nhãn hiển thị; phiên bản cần được quản lý riêng.

Các quan hệ có thể phân biệt:

| Quan hệ | Ý nghĩa |
|---|---|
| Có nguồn từ | Phát biểu được cung cấp/xác nhận từ nguồn nào |
| Hiện thực hóa | Yêu cầu hoặc cơ chế tạo ra hành vi theo quy tắc |
| Được thực thi tại | Điểm trong quy trình/hệ thống áp dụng ràng buộc |
| Được đánh giá bởi | Quyết định dùng đầu vào để kết luận theo quy tắc |
| Phụ thuộc | Cần đầu ra/điều kiện từ phần khác |
| Được kiểm chứng bởi | Ca và bằng chứng dùng để đánh giá |
| Được quan sát qua | Dữ liệu thực thi cho biết điều đã xảy ra |

Không gắn mọi quan hệ bằng chữ “liên quan” nếu cần phân tích ảnh hưởng. Một bước nhận dữ liệu, một bước tính cấp và một báo cáo quan sát cấp thực tế có vai trò khác nhau đối với cùng quy tắc.

Phiên bản cũng quan trọng. Liên kết tới tên quyết định hiện tại không chứng minh bản đang chạy là bản đã được kiểm chứng. Cần truy được mô hình/quy tắc/cấu hình và dữ liệu áp dụng cho từng phạm vi khi cần đối soát.

## 4. Danh mục quy tắc mẫu

| Mã | Phát biểu trong bài | Vai trò chính |
|---|---|---|
| BR01 | Số tiền chỉ đạt điều kiện khi là số nguyên dương | Điều kiện giá trị |
| BR02 | Kiểm tra tiền phải xảy ra trước khi đi tiếp tới kiểm tra chứng từ/chọn cấp | Ràng buộc thứ tự |
| BR03 | Tiền hợp lệ nhưng chứng từ thiếu phải trả bổ sung trước chọn cấp | Điều kiện tiếp tục và thứ tự |
| BR04 | Tiền hợp lệ, chứng từ đủ, số tiền <20.000.000 đồng → trưởng bộ phận | Kết luận cấp trong miền đủ điều kiện |
| BR05 | Tiền hợp lệ, chứng từ đủ, số tiền ≥20.000.000 đồng → giám đốc | Kết luận cấp trong miền đủ điều kiện |

BR01 không tự quy định từ chối phiếu vĩnh viễn. BR04/BR05 không tự ánh xạ người dùng hoặc chấp thuận cuối cùng. BR02/BR03 không được bỏ vì bảng ngưỡng chỉ có hai dòng và trông đủ đơn giản.

Nguồn của các mục trên là dữ liệu giả lập của bài. Người xác nhận, hiệu lực tổ chức và ngoại lệ thực tế chưa được cung cấp; phải giữ riêng những câu hỏi đó.

## 5. Liên kết với yêu cầu theo hành vi có thể kiểm chứng

| Mã yêu cầu | Hành vi trong phạm vi | Quy tắc/nguồn |
|---|---|---|
| REQ01 | Khi nhận lượt, kiểm tra tiền nguyên dương trước các bước sau; giá trị không đạt không được đi tới chọn cấp như lượt hợp lệ | BR01/BR02 |
| REQ02 | Chỉ sau tiền hợp lệ mới kiểm tra chứng từ; nếu thiếu thì trả bổ sung trước chọn cấp | BR02/BR03 |
| REQ03 | Chỉ trong miền tiền hợp lệ, chứng từ đủ mới xác định cấp theo hai ngưỡng dưới/từ 20 triệu | BR04/BR05 cùng điều kiện trước |
| REQ04 | Phân công theo cấp đã xác định và giữ dữ liệu thực tế của lần phân công để đối soát | BR04/BR05 và yêu cầu đo được cung cấp |
| REQ05 | Liên kết phân công với lúc người nhận bắt đầu; phân biệt chờ hoàn tất và tuổi chờ mở tại mốc chốt | Mục đích đo chờ của bài, với định nghĩa đo cần ghi rõ |

REQ04/REQ05 có phần dữ liệu được suy ra để phục vụ đo. Không nên giả vờ mọi trường log đều được viết nguyên văn trong BR05. Ghi rõ nguồn yêu cầu đo và lý do cần dữ liệu.

Yêu cầu cần đủ điều kiện. Câu “chọn cấp theo tiền” bỏ điều kiện chứng từ; câu “không quá 20 triệu cho trưởng bộ phận” làm sai biên; câu “tự động duyệt theo ngưỡng” làm đổi kết quả nghiệp vụ.

Một yêu cầu có thể được đáp ứng bằng cơ chế hiện có. Nếu đã có phần kiểm tra tiền đúng, thay đổi ở phần chọn cấp cần bảo vệ hành vi đó, không mặc định phải xây lại chỉ để mỗi quy tắc có một tác vụ mới.

## 6. Liên kết với quy trình BPMN theo đúng thời điểm

Một bản mô tả logic trước khi vẽ có thể dùng các mã bước:

| Mã bước | Nội dung | Liên kết quan trọng |
|---|---|---|
| P10 | Nhận lượt gửi | Khởi tạo phạm vi; định danh lượt |
| P20 | Kiểm tra số tiền | BR01 và REQ01 |
| G20 | Tiền hợp lệ? | Chỉ cho đi tiếp khi kết quả đạt; BR02 |
| P30 | Kiểm tra chứng từ | REQ02, chỉ sau tiền hợp lệ |
| G30 | Kết quả chứng từ | Đủ, thiếu hoặc chưa xác minh theo đặc tả |
| P40 | Trả bổ sung khi thiếu | BR03, trước bất kỳ chọn cấp nào |
| P50 | Gọi quyết định xác định cấp | BR04/BR05, chỉ nhánh đủ điều kiện |
| P60 | Phân công theo cấp | REQ04, chưa phải đã duyệt |

Với tiền không hợp lệ, điều chắc chắn là không đi tiếp như lượt hợp lệ; cách thông báo/trả/giữ còn cần xác nhận. Với chưa xác minh được chứng từ, không mặc định đủ/thiếu; hành vi cụ thể cần căn cứ thực tế.

Đây là bảng thiết kế, chưa tự là mô hình BPMN hoàn chỉnh. Khi vẽ, cần dùng task để mô tả công việc và gateway để chọn theo kết quả. Trách nhiệm, pool/lane và trigger phải được xác nhận theo phạm vi.

BR02 và BR03 cần được nhìn thấy ở đường điều khiển. Nếu P50 nằm trước P30, bảng ngưỡng đúng vẫn không bảo đảm quy trình đúng. Nếu P40 ở sau P50 trên nhánh thiếu, quy trình đã chọn cấp quá sớm.

## 7. Liên kết với quyết định mà không nhầm phụ thuộc và thứ tự

### 7.1. Quyết định D01 về điều kiện tiền

D01 xác định giá trị có phải số nguyên dương theo BR01 không. Đầu ra phục vụ lựa chọn đi tiếp ở G20. Cách xử lý đầu vào không đọc được và phản hồi người gửi cần đặc tả, không tự chuyển thành một giá trị hợp lệ.

Thời điểm thực hiện D01 trước các bước sau được bảo vệ bởi quy trình/REQ01. Một sơ đồ quan hệ đầu vào không tự thay thế ràng buộc thực hiện trước.

### 7.2. Quyết định D02 về cấp yêu cầu

Miền áp dụng của D02: tiền đã hợp lệ, chứng từ đã đủ được xác minh. Trong miền đó:

| Điều kiện số tiền, đơn vị đồng | Kết quả cấp yêu cầu |
|---|---|
| <20.000.000 | Trưởng bộ phận |
| ≥20.000.000 | Giám đốc |

D02 không dùng để xử lý tiền sai hoặc hồ sơ thiếu. Không gọi D02 trước rồi xem đầu ra là “gợi ý tạm” nếu quy tắc yêu cầu trả bổ sung trước chọn cấp.

Nếu diễn đạt bằng DMN hoặc bảng quyết định, cần giữ đầu vào, miền áp dụng, kết quả và phiên bản. Không chỉ đặt một liên kết tên “DMN duyệt” mà không biết nó kết luận cấp, tính hợp lệ hay chấp thuận cuối.

### 7.3. Ánh xạ dữ liệu phải giữ nghĩa

| Khái niệm nghiệp vụ | Dữ liệu cần xác định trong triển khai | Rủi ro ánh xạ sai |
|---|---|---|
| Số tiền áp dụng | Giá trị và phiên bản tại lúc quyết định, đơn vị đồng | Lấy bản sửa sau hoặc sai đơn vị |
| Kết quả chứng từ | Đủ/thiếu/chưa xác minh từ nguồn đã xác nhận | Ép chưa biết thành đủ hoặc thiếu |
| Cấp yêu cầu | Kết quả trưởng bộ phận/giám đốc | Đồng nhất với tài khoản hoặc kết quả đã duyệt |
| Lần phân công | Định danh liên kết với người nhận và mốc | Ghép mốc bắt đầu của lần khác |

Tên trường cụ thể cần dựa vào hệ thống thực tế. Không tự gán một API hoặc bảng dữ liệu trong khi mới có yêu cầu nghiệp vụ.

Một sơ đồ phụ thuộc quyết định cho biết quyết định dùng dữ liệu/kết quả nào; nó không phải token flow BPMN. Không dựa vào mũi tên phụ thuộc để khẳng định thao tác kiểm tra chứng từ chắc chắn diễn ra sau kiểm tra tiền. Thứ tự hành động phải được thiết kế và kiểm chứng ở process tương ứng.

## 8. Ma trận truy vết mẫu

| Quy tắc | Yêu cầu | Điểm quy trình | Quyết định | Ca kiểm chứng chính |
|---|---|---|---|---|
| BR01 | REQ01 | P20/G20 | D01 | Tiền 0, âm, dương không nguyên |
| BR02 | REQ01/REQ02 | P20 trước P30/P50 | Thời điểm gọi D01 do process bảo đảm | Ca tiền sai không đi tới chứng từ/chọn cấp |
| BR03 | REQ02 | G30/P40 trước P50 ở nhánh thiếu | D02 không được gọi khi điều kiện chưa đạt | 25 triệu thiếu, trả trước chọn cấp |
| BR04 | REQ03/REQ04 | P50/P60 trên nhánh đủ | D02, dòng dưới 20 triệu | 19.999.999 đồng đủ |
| BR05 | REQ03/REQ04 | P50/P60 trên nhánh đủ | D02, dòng từ 20 triệu | 20.000.000 và 20.000.001 đồng đủ |

Không ép mọi quy tắc phải có một dòng quyết định riêng. BR02 chủ yếu là ràng buộc thứ tự; BR03 có cả điều kiện và đường xử lý. Một quyết định D02 thực hiện nhiều quy tắc ngưỡng, trong khi quy trình bảo vệ điều kiện gọi.

Ma trận cần đi cùng phiên bản, nguồn và trạng thái liên kết. Một ô có tên D02 chưa chứng minh D02 đúng hoặc đúng bản đang chạy.

Có thể dùng sơ đồ quan hệ để giới thiệu, nhưng cần ghi rõ đó là liên kết ý nghĩa, không phải mô hình quy trình thực thi:

```text
Nguồn nghiệp vụ → Danh mục quy tắc
                     ↘ Yêu cầu
                     ↘ Quy trình
                     ↘ Quyết định
Các phần trên → Ca kiểm chứng → Bằng chứng theo phiên bản
Dữ liệu thực thi → Đối soát kết quả và phần chưa xác minh
```

## 9. Liên kết ca và dữ liệu để kiểm chứng ý nghĩa

Một ca phải có đầu vào thuộc điều kiện quy tắc, kích hoạt, kết quả và bằng chứng cần thấy.

| Ca | Dữ kiện | Kết quả cần chứng minh |
|---|---|---|
| TC01 | 0 hoặc số âm | Kiểm tra tiền trước, không đi tới chọn cấp |
| TC02 | Số dương không nguyên, ví dụ 1,5 đồng | Không được coi là tiền hợp lệ |
| TC03 | 19.999.999 đồng, đủ chứng từ | D02/P60 chọn trưởng bộ phận |
| TC04 | 20.000.000 đồng, đủ chứng từ | D02/P60 chọn giám đốc |
| TC05 | 20.000.001 đồng, đủ chứng từ | Giám đốc |
| TC06 | 25.000.000 đồng, thiếu chứng từ | Trả trước chọn cấp; không có dấu vết chọn sớm |
| TC07 | Đã phân công, chưa bắt đầu tại mốc chốt | Còn mở, tuổi chờ đúng; không tạo mốc bắt đầu giả |

Ở TC02, 1,5 là một giá trị số thập phân, chưa phải quy định cách đọc chuỗi. Với TC01, cách thông báo/trả/giữ tiền sai chưa được cung cấp; không tự thêm từ chối vĩnh viễn.

Gắn TC03 vào BR05 không làm nó kiểm chứng nhánh từ 20 triệu, vì đầu vào TC03 không thuộc nhánh ấy. Cần kiểm tra nội dung ca chứ không chỉ mã liên kết.

Dữ liệu đối soát cần giữ tiền/chứng từ tại quyết định, cấp thực tế, lần phân công, phiên bản và mốc thời gian phù hợp. Nếu chỉ giữ cấp cuối sau sửa, không chứng minh chất lượng lần đầu.

## 10. Kiểm tra liên kết theo hai chiều và theo nghĩa

### Từ quy tắc đi xuống

Với mỗi quy tắc, hỏi yêu cầu nào phản ánh nó, điểm nào thực thi, ca nào có thể phát hiện khi nó bị làm sai và dữ liệu nào chứng minh thực tế. Nếu không có đường truy vết trong phạm vi cần, xác định thiếu hiện vật hay chỉ thiếu liên kết.

### Từ giải pháp đi lên

Với một tác vụ, điều kiện hoặc tính năng mới, hỏi nguồn nghiệp vụ/ràng buộc nào khiến nó cần thiết. Một hạng mục không có nguồn có thể là nhu cầu mới, cần được làm rõ như thay đổi phạm vi, không gắn đại vào một quy tắc cũ.

### Kiểm tra đồng nghĩa

| Dấu hiệu | Vấn đề có thể có |
|---|---|
| Danh mục ghi `<20`, yêu cầu ghi `<=20` | Sai biên khi chuyển cách diễn đạt |
| D02 đúng nhưng được gọi trước chứng từ | Đúng logic cục bộ, sai thời điểm |
| BPMN chỉ ghi “đã duyệt” ở cuối phân công | Kết quả vượt phạm vi |
| Ca đã liên kết nhưng chỉ dùng dữ liệu phổ biến | Không kiểm chứng điều kiện/biên cần thiết |
| Báo cáo dùng cấp hiện tại sau sửa | Mất ý nghĩa lần đầu |
| Tên quyết định đúng, bản đang chạy khác bản kiểm chứng | Liên kết thiếu phiên bản/thực thi |

Thiếu ô trong ma trận chưa luôn chứng minh thiếu năng lực: có thể hiện vật ngoài phạm vi hoặc quan hệ chưa được cập nhật. Nhưng một ô đầy cũng chưa chứng minh hành vi đúng. Cần kết luận bằng nội dung và bằng chứng.

## 11. Phân tích ảnh hưởng khi sửa sai hoặc đổi phiên bản

Giả sử căn cứ hiện tại vẫn là mốc 20 triệu nhưng một yêu cầu/bảng đang dùng `<=20` cho trưởng bộ phận. Đây là sửa triển khai/diễn đạt cho đúng quy tắc, không phải tự thay chính sách.

Cần xem:

- BR04/BR05 và các thuật ngữ/ngữ cảnh liên quan.
- REQ03 và tiêu chí chấp nhận.
- P50/P60 và mọi đường gọi D02.
- D02 trong thiết kế, cấu hình và bản thực sự được dùng.
- TC03–TC06 và bằng chứng phiên bản.
- Dữ liệu/đối soát, hướng dẫn và việc đang mở bị ảnh hưởng.

Không sửa một ô rồi coi mọi nơi đã nhất quán. Không viết lại cấp lịch sử để che sai trước đó. Với việc đang mở, quyền sửa và cách áp dụng cần quyết định được xác nhận; bảng liên kết giúp biết phải hỏi/xem phần nào, không tự tạo thẩm quyền.

Nếu thay đổi thực sự là đổi ý nghĩa nghiệp vụ, cần nguồn và hiệu lực mới cùng chính sách chuyển tiếp phù hợp. Không dùng nhãn “sửa kỹ thuật” để che việc đổi miền áp dụng.

## 12. Bài thực hành tìm liên kết có nhưng sai nghĩa

### Đề bài phần A

Căn cứ BR01–BR05 giữ nguyên. Một bộ hiện vật giả lập có các lỗi có chủ ý:

1. REQ03 ghi “không quá 20 triệu cho trưởng bộ phận”, nhưng liên kết cả BR04 và BR05.
2. Bản BPMN gọi D02 trước P30 kiểm tra chứng từ, sau đó mới trả nếu thiếu.
3. D02 chia hai dòng `<=20 triệu → trưởng bộ phận`, `>20 triệu → giám đốc` và không bỏ sót dữ liệu số ở biên.
4. Ca gắn nhãn “kiểm chứng BR05” chỉ dùng 19 triệu, đủ chứng từ và mong trưởng bộ phận.
5. Bản quyết định đã kiểm chứng trong thiết kế đúng, nhưng chưa có bằng chứng nó là bản đang được thực thi.
6. Báo cáo sai cấp chỉ lấy cấp cuối sau mọi lần sửa.

Hãy chỉ ra loại sai, hiện vật cần cập nhật, ca/bằng chứng cần bổ sung và phần chưa đủ căn cứ kết luận. Vì sao bảng D02 không chồng lấn/bỏ sót vẫn có thể sai nghiệp vụ?

### Đề bài phần B: chỉ số đối soát

Một tập độc lập giả lập có tám lượt: hai lượt tiền sai bị chặn, hai lượt thiếu chứng từ và bốn lượt hợp lệ, đủ chứng từ có phân công đầu tiên. Trong hai lượt thiếu, một lượt đã chọn cấp rồi mới trả. Trong bốn lượt đủ điều kiện, một lượt 20 triệu bị phân trưởng bộ phận rồi được sửa.

Ba lượt đủ điều kiện đã bắt đầu ở người nhận lần đầu, có chờ 12, 18 và 30 phút. Một lượt còn chưa bắt đầu tại mốc chốt có tuổi chờ 45 phút. Các dữ kiện được giả định đầy đủ trong phạm vi, cùng cơ sở thời gian và liên kết đúng lần phân công. Chưa có mốc đúng cấp bắt đầu sau chuyển lại của lượt sai.

Dùng định nghĩa:

> Sai cấp lần đầu = số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên.

> Chờ sau phân công = lúc người nhận lần đầu bắt đầu − lúc phân công lần đầu.

Tính tỷ lệ sai cấp, chờ trung bình hoàn tất và báo tuổi chờ mở. Liên kết các phát hiện với BR03–BR05/REQ04–REQ05. Có được báo sai cấp lịch sử bằng 0 sau khi sửa không?

### Gợi ý tự đối chiếu phần A

**Biên.** REQ03 và D02 dùng `<=20` cho trưởng bộ phận, sai so với từ 20 triệu tới giám đốc. Hai dòng có thể chia miền số không chồng lấn/bỏ sót nhưng đặt sai mốc nghiệp vụ. Cần sửa nghĩa, kiểm chứng dưới/đúng/trên 20 triệu và đối chiếu bản thực dùng.

**Thời điểm.** Gọi D02 trước chứng từ vi phạm BR03 trên nhánh thiếu và điều kiện trước BR04/BR05. Sửa đường điều khiển và dùng TC06 để chứng minh không chọn trước rồi mới trả. Không chỉ kiểm tra trạng thái cuối.

**Ca/phiên bản.** Ca 19 triệu kiểm chứng nhánh dưới, không đủ cho BR05 dù có nhãn liên kết. Cần TC04/TC05. Chưa có bằng chứng bản thiết kế đúng đang chạy thì chưa kết luận thực thi đúng; cần ánh xạ phiên bản và dấu vết. Không tự coi thiếu bằng chứng là chắc chắn dùng sai, nhưng phải giữ trạng thái chưa xác minh.

**Lịch sử.** Báo cáo cấp cuối không đo sai lần đầu. Cần lịch sử/lần phân công và dữ liệu tại thời điểm quyết định. Sửa báo cáo không được viết lại dữ liệu quá khứ thành đúng.

### Gợi ý tự đối chiếu phần B

Mẫu số sai cấp gồm bốn lượt hợp lệ, đủ chứng từ đã phân công; một sai, tỷ lệ 1/4 = 25%. Hai lượt tiền sai và hai lượt thiếu không thuộc mẫu số này. Tuy nhiên lượt thiếu đã chọn trước là vi phạm BR03 riêng, không bị che vì ngoài chỉ số sai cấp.

Chờ hoàn tất trung bình là (12+18+30)/3 = 20 phút. Lượt còn mở có tuổi chờ 45 phút, báo riêng; không điền 0 hoặc đưa 45 vào trung bình như đã bắt đầu. Chưa có SLA để gọi 45 phút là vi phạm thời hạn. Chưa tính được chờ tới đúng cấp bắt đầu của lượt đã sửa vì thiếu mốc.

Phân sai 20 triệu liên quan BR05/REQ03/REQ04, chọn sớm liên quan BR03/REQ02 và vị trí gọi D02, đo chờ liên quan REQ04/REQ05. Sai cấp lần đầu của chính tập lịch sử vẫn là 25% dù đã sửa sau. Đánh giá sau thay đổi cần một tập mới có phạm vi và số đếm rõ.

## 13. Liên kết thêm dữ liệu tích hợp khi có trong phạm vi

Trong một tình huống độc lập về API giao hàng, sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn + mã sự kiện. Một yêu cầu xử lý đúng phải liên kết với thuật ngữ khóa, hợp đồng dữ liệu, điểm nhận và ca đến muộn/trùng/thiếu tương ứng.

Không dùng mã sự kiện đơn độc để gộp các vận đơn khác nhau; cùng cặp khóa khác nội dung cần đối soát. Không suy trạng thái hiện tại từ lần nhận cuối hoặc số trong mã nếu chưa có quy tắc thứ tự đáng tin cậy. Thiếu event chưa chứng minh công việc không xảy ra.

Ví dụ này cho thấy liên kết chỉ tới một task “Nhận API” chưa đủ: còn cần điều kiện dữ liệu và ca kiểm chứng đúng ý nghĩa. Nó độc lập với mẫu số phân luồng phiếu và không tự bổ sung một chính sách giao hàng cho quy trình chính.

## 14. Duy trì liên kết như một phần của hồ sơ thay đổi

Một hồ sơ đủ dùng nên giữ mã, phiên bản, phạm vi, loại quan hệ, nguồn và bằng chứng. Khi một quy tắc hoặc thuật ngữ đổi nghĩa, dùng các liên kết để xác định nơi cần xem lại; khi một cấu hình đổi, truy ngược để biết điều nghiệp vụ nào có thể bị ảnh hưởng.

Có thể bắt đầu bằng ma trận nhỏ cho phần quan trọng nhất, nhưng cần quản lý trạng thái chưa xác minh và liên kết lỗi thời. Một ma trận rất lớn không có người duy trì hoặc không được đối chiếu nội dung sẽ nhanh mất giá trị.

Liên kết quy tắc với yêu cầu, quy trình và quyết định giúp BA giữ cùng một ý nghĩa từ nguồn tới hành vi. Giá trị nằm ở khả năng giải thích và kiểm chứng: quy tắc nào được thực hiện ở đâu, vào lúc nào, bằng phiên bản nào và dữ liệu nào cho thấy kết quả thực tế.