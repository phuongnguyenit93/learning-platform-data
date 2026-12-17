# Phân biệt thời điểm phát sinh, thời điểm nhận và mốc chốt báo cáo trên cùng tập giao dịch

Một giao dịch phát sinh lúc 10:04 có thể đến hệ thống lúc 10:08. Nó vẫn thuộc doanh thu trước 10:05 nếu báo cáo chia theo thời điểm phát sinh. Tuy nhiên, báo cáo luồng có còn được sửa hay không lại phụ thuộc vào watermark và thời hạn giữ trạng thái của cửa sổ.

Bài học dùng tình huống **cua-so-doanh-thu — Chốt doanh thu khi có giao dịch đến muộn** để tách ba câu hỏi: giao dịch thuộc kỳ nào, lúc nào công bố kỳ đó và sau khi đã công bố thì còn nhận điều chỉnh trong bao lâu. Đây là bước xác định ngữ nghĩa trước khi xây dựng luồng thu thập, tổng hợp và ghi kết quả vào kho dữ liệu hoặc lakehouse.

Sau bài học, bạn cần tự giải thích được vì sao cùng một đầu vào có thể tạo báo cáo luồng 140 nhưng đối soát lịch sử 150; vì sao một lần phát lại E2 không phải doanh thu mới; và cấu hình nào của Flink, Beam cần được khai báo thay vì dựa vào mặc định.

## 1. Các loại thời gian trả lời các câu hỏi khác nhau

| Khái niệm | Câu hỏi mà nó trả lời | Cách dùng trong bài |
|---|---|---|
| Thời điểm phát sinh — event time | Nghiệp vụ xảy ra khi nào? | Cột event_at quyết định cửa sổ doanh thu. |
| Thời điểm nhận — received/ingestion time | Điểm tiếp nhận đã quan sát bản ghi khi nào? | Cột received_at xác định thứ tự dòng đến trong dữ liệu mô phỏng. |
| Thời gian xử lý — processing time | Máy thực thi toán tử đang chỉ mấy giờ? | Không được đo riêng trong dữ liệu này; không suy ra bằng cách đổi tên received_at. |
| Watermark | Tiến độ event time hiện được hệ thống công bố đến đâu? | Tín hiệu W do bộ kiểm thử phát, dùng để kích hoạt công bố và dọn trạng thái. |
| Thời điểm công bố kết quả | Khi nào kết quả thực sự xuất hiện ở đầu ra? | Phụ thuộc điều kiện trigger và việc hệ thống xử lý, ghi kết quả; không bằng event_at. |

Event time nằm trong dữ liệu, còn processing time thuộc đồng hồ máy chạy phép xử lý. Phát lại lịch sử có thể làm event time tiến rất nhanh so với thời gian thực thi. [Tham khảo mô hình thời gian của Flink 1.20](https://nightlies.apache.org/flink/flink-docs-release-1.20/docs/concepts/time/).

Trong bài, received_at là mốc của một điểm tiếp nhận đã được quy ước. Khi triển khai thật, cần ghi rõ đó là thời điểm gateway, broker hay ứng dụng đọc được bản ghi. Hàng đợi và áp lực ngược có thể tạo thêm khoảng chờ trước khi toán tử tổng hợp xử lý. Vì vậy, số liệu received_at − event_at ở đây chỉ là **độ trễ đến điểm nhận**, chưa phải độ trễ xử lý đầu cuối.

Watermark cũng không phải đồng hồ treo tường, checkpoint, vị trí Kafka hay lời chứng nhận dữ liệu lịch sử đã đầy đủ. Nó cho phép hệ thống đưa ra quyết định hữu hạn về chờ đợi và trạng thái. Một giao dịch cũ vẫn có thể xuất hiện sau mốc đó; bài tập chủ động đưa vào E4 và E5 để quan sát cách xử lý.

## 2. Đề thực hành: một luồng đã hợp nhất

Tất cả giờ dưới đây thuộc **cùng một ngày UTC của đồng hồ mô phỏng**. Không có ngày lịch cụ thể, tỷ giá hay đơn vị tiền được cung cấp; amount được xem là cùng một đơn vị giá trị. Không cộng dữ liệu này với ca thực hành khác.

Thứ tự dòng chính là thứ tự nhận của **một luồng đã hợp nhất**. Các dòng kind=watermark là mốc tiến độ toàn cục do bộ kiểm thử phát, không phải giao dịch và không được cộng vào doanh thu. Không tự suy ra watermark bằng timestamp lớn nhất đã thấy.

~~~csv
kind,received_at,event_id,event_at,amount,watermark
event,10:01:00,E1,10:00:20,30,
event,10:03:00,E2,10:02:00,40,
event,10:05:10,E3,10:05:00,50,
watermark,10:05:20,,,,10:05:10
event,10:05:30,E4,10:04:00,20,
event,10:05:40,E2,10:02:00,40,
watermark,10:07:30,,,,10:07:10
event,10:08:00,E5,10:04:50,10,
watermark,10:12:30,,,,10:12:10
~~~

### Hợp đồng tính toán

1. Chia cửa sổ event time dài năm phút, đầu bao gồm, cuối không bao gồm. Hai cửa sổ có dữ liệu là W0=[10:00:00,10:05:00) và W1=[10:05:00,10:10:00). E3 nằm đúng đầu W1.
2. Loại trùng theo event_id **trước khi cộng**. Trong bộ dữ liệu này, E2 được gửi lại với cùng nội dung.
3. Công bố lần đầu khi watermark **vượt qua** cuối cửa sổ. Không có lần phát sớm trước điều kiện này.
4. Sau lần công bố đầu, tiếp tục giữ trạng thái thêm hai phút **theo tiến độ watermark**. Sự kiện mới đến muộn nhưng còn trong hạn làm phát ngay một tổng tích lũy mới.
5. Khi watermark vượt cuối cửa sổ cộng thời hạn giữ thêm, cửa sổ hết hạn. Mọi sự kiện **mới** quá muộn được ghi riêng vào danh sách cần điều chỉnh. Bản sao đã nhận diện không phải sự kiện điều chỉnh mới.
6. Mỗi lần phát chứa toàn bộ tổng hiện tại của cửa sổ. Đầu nhận thay thế kết quả theo khóa cửa sổ, không cộng các phiên bản của cùng một cửa sổ.
7. Lặp lại với thời hạn giữ thêm bằng 0, giữ nguyên mọi điều kiện còn lại.

Để tính tay, bài dùng quy tắc so sánh nghiêm ngặt: công bố khi W > end và hết hạn khi W > end + L. Khi W chưa vượt ngưỡng hết hạn, sự kiện còn có thể được nhận theo hợp đồng. Các watermark đã cho đều vượt mốc cần xét mười giây, nên không có dòng nào phụ thuộc vào cách xử lý đúng điểm bằng nhau. API thực tế có thể biểu diễn cuối cửa sổ bằng timestamp cuối cùng thuộc cửa sổ; không lấy quy ước tính tay để khẳng định mọi API có cùng phép so sánh ở độ chính xác mili giây.

“Phát ngay” trong hợp đồng nghĩa là không đợi một watermark hoặc chu kỳ nghiệp vụ mới sau sự kiện hợp lệ. Nó không hứa thời gian ghi ra hệ thống đích bằng 0. Phải quan sát độ trễ thực thi riêng khi chạy công cụ.

### Việc cần làm trước khi xem phần tự đối chiếu

- Gán mỗi giao dịch duy nhất vào W0 hoặc W1; tính độ trễ đến điểm nhận của từng dòng event.
- Tại mỗi watermark, chỉ ra cửa sổ đã công bố, cửa sổ còn giữ trạng thái và cửa sổ đã hết hạn.
- Với L=2 phút, ghi tuần tự các tổng được phát, kết quả mới nhất theo cửa sổ và danh sách điều chỉnh.
- Làm lại với L=0. Giải thích tại sao E2 vẫn không được đưa vào danh sách điều chỉnh.
- Tính báo cáo lịch sử khi đã có toàn bộ event_id duy nhất; sau đó thử nhóm theo received_at và mô tả câu hỏi nghiệp vụ đã thay đổi.
- Nêu điều kiện trigger, cách giữ trạng thái, nơi lưu sự kiện bị loại và cách ghi kết quả có thể phát lại an toàn cho Flink, Beam; đối chiếu giới hạn của cấu hình Spark thông thường.

Phần tiếp theo là lời giải để tự đối chiếu, không phải kết quả đã chạy trên ba bộ máy.

## 3. Tự đối chiếu: thành viên cửa sổ và độ trễ

| Dòng giao dịch | event_at | received_at | Độ trễ đến điểm nhận | Cửa sổ theo event time | Vai trò |
|---|---|---|---|---|---|
| E1 | 10:00:20 | 10:01:00 | 40 giây | W0 | Sự kiện mới |
| E2 lần đầu | 10:02:00 | 10:03:00 | 60 giây | W0 | Sự kiện mới |
| E3 | 10:05:00 | 10:05:10 | 10 giây | W1 | Sự kiện mới, đúng biên đầu W1 |
| E4 | 10:04:00 | 10:05:30 | 90 giây | W0 | Đến sau lần công bố đầu W0 |
| E2 gửi lại | 10:02:00 | 10:05:40 | 220 giây | W0 | Bản sao, không cộng |
| E5 | 10:04:50 | 10:08:00 | 190 giây | W0 | Sự kiện mới, cần xét hết hạn |

Cửa sổ được tính từ event_at, không thay đổi chỉ vì bản ghi đến sau 10:05. Do đó E4 và E5 vẫn thuộc W0 về mặt nghiệp vụ, ngay cả khi chính sách luồng không còn cho phép sửa W0.

Độ trễ 90 giây của E4 không phải điều kiện duy nhất để quyết định chấp nhận. Tại thời điểm nhận nó, cần xem watermark đang ở đâu so với **cuối cửa sổ cộng thời hạn giữ thêm**. Hai phép đo “received_at trừ event_at” và “watermark so với hạn cửa sổ” trả lời hai câu hỏi khác nhau.

Nếu bỏ loại trùng, sáu dòng event có tổng 190. Sau loại trùng còn năm giao dịch, tổng 150. Chênh lệch 40 đến từ bản sao E2, không đến từ cửa sổ hay watermark.

## 4. Tự đối chiếu: giữ thêm hai phút theo watermark

Với L=2 phút, mốc hết hạn khái niệm của W0 là 10:07:00 và của W1 là 10:12:00. Đây là mốc event time để so với watermark, không phải lịch hẹn xóa sau hai phút đồng hồ kể từ lúc bản ghi đến.

| Dòng nhận | Watermark hiện tại sau dòng | Trạng thái và quyết định | Tổng mới phát |
|---|---|---|---|
| E1 lúc 10:01:00 | Chưa có mốc hữu hạn trong đề | W0 tích lũy 30, chưa đủ điều kiện công bố | Không |
| E2 lúc 10:03:00 | Chưa có mốc hữu hạn trong đề | W0 tích lũy 70 | Không |
| E3 lúc 10:05:10 | Chưa có mốc hữu hạn trong đề | W1 tích lũy 50; E3 không tự đẩy W | Không |
| Watermark nhận lúc 10:05:20 | 10:05:10 | W0 qua cuối 10:05 nhưng chưa qua hạn 10:07; W1 chưa qua cuối 10:10 | W0=70 |
| E4 lúc 10:05:30 | 10:05:10 | E4 mới, thuộc W0 còn giữ trạng thái; cập nhật 70+20 | W0=90 |
| E2 gửi lại lúc 10:05:40 | 10:05:10 | Loại trùng; không sửa tổng, không tạo điều chỉnh | Không |
| Watermark nhận lúc 10:07:30 | 10:07:10 | W0 hết hạn, xóa trạng thái tổng hợp; W1 còn mở | Không |
| E5 lúc 10:08:00 | 10:07:10 | E5 mới nhưng W0 hết hạn; ghi vào danh sách điều chỉnh | Không |
| Watermark nhận lúc 10:12:30 | 10:12:10 | W1 qua cuối và cả hạn giữ thêm; công bố 50 rồi dọn trạng thái | W1=50 |

Có hai điểm dễ nhầm:

- Tại W=10:05:10, W1 đã có E3=50 nhưng chưa đủ điều kiện công bố. “Đã có dữ liệu” không đồng nghĩa với “đã đóng cửa sổ”.
- Không có watermark trung gian quanh 10:10 trong đề. Do đó lần công bố đầu của W1 chỉ xảy ra khi nhận mốc cuối. Mốc này đồng thời cho phép dọn trạng thái; không phát thêm một giao dịch 50 thứ hai chỉ vì có thao tác dọn.

Chuỗi cập nhật nghiệp vụ là:

~~~text
(W0, tổng=70)
(W0, tổng=90)   # thay phiên bản 70
(W1, tổng=50)
~~~

Bảng kết quả mới nhất có hai hàng: W0=90, W1=50, tổng 140. Danh sách điều chỉnh có một sự kiện mới: E5, amount=10, event_at=10:04:50, cửa sổ gốc W0, watermark quan sát 10:07:10, lý do WINDOW_EXPIRED.

**Không tính 70+90+50=210.** Hai số đầu là hai phiên bản của cùng một tổng W0. Nếu hệ thống đích là bảng lakehouse phục vụ báo cáo, khóa cửa sổ phải giúp chọn hoặc thay thế phiên bản hiện hành.

### “Chốt” cần có nghĩa rõ ràng

Trong tình huống này có ba mốc khác nhau:

| Mốc của W0 | Điều kiện | Ý nghĩa |
|---|---|---|
| Công bố đầu | W vượt 10:05 | Có báo cáo ban đầu, vẫn có thể sửa |
| Hết thời hạn cập nhật luồng | W vượt 10:07 | Không còn sửa W0 bằng trạng thái cửa sổ đang chạy |
| Đối soát lịch sử | Có đủ dữ liệu và quy trình đối soát | Có thể tái tính W0 gồm cả sự kiện quá muộn |

Vì thế, nhãn “đã công bố” không nên tự mang nghĩa “đã đối soát đầy đủ”. Người sử dụng báo cáo cần biết kết quả là phiên bản trong luồng hay kết quả lịch sử đã được tái tính.

Nếu bộ kiểm thử chỉ làm đồng hồ xử lý đi tiếp mà không phát watermark mới, hợp đồng này chưa cho phép dọn W0. Ngược lại, một watermark nhảy xa có thể khiến nhiều cửa sổ công bố hoặc hết hạn cùng lúc.

## 5. Tự đối chiếu: thời hạn giữ thêm bằng 0

L=0 làm mốc công bố và mốc hết hạn cùng gắn với cuối cửa sổ. Khi W=10:05:10, W0 được phát 70 rồi dọn trạng thái trong cùng bước điều khiển.

| Quan sát | Quyết định khi L=0 |
|---|---|
| W=10:05:10 | Phát W0=70; hết hạn W0 |
| E4 sau đó | Sự kiện mới quá muộn; đưa E4=20 vào danh sách điều chỉnh |
| E2 gửi lại | Bản sao E2; không cộng và không tạo điều chỉnh mới |
| W=10:07:10 | Không làm phát thêm W0 |
| E5 sau đó | Sự kiện mới quá muộn; đưa E5=10 vào danh sách điều chỉnh |
| W=10:12:10 | Phát W1=50 rồi dọn trạng thái |

Kết quả cuối của báo cáo luồng là W0=70, W1=50, tổng 120. Danh sách điều chỉnh gồm E4 và E5, tổng 30.

| Đại lượng | Giữ thêm 2 phút | Giữ thêm 0 |
|---|---:|---:|
| W0 mới nhất trong luồng | 90 | 70 |
| W1 mới nhất trong luồng | 50 | 50 |
| Tổng báo cáo luồng | 140 | 120 |
| Sự kiện mới cần điều chỉnh | E5 | E4, E5 |
| Tổng giá trị cần điều chỉnh | 10 | 30 |
| Số lần công bố đầu | 2 | 2 |
| Số lần cập nhật do sự kiện muộn hợp lệ | 1 | 0 |
| Tổng số cập nhật nghiệp vụ được yêu cầu | 3 | 2 |

Các số 3 và 2 là số cập nhật logic của hợp đồng. Khi đo một công cụ, ghi riêng số pane, số bản ghi gửi qua connector, lần gửi lại do phục hồi và thông báo cuối rỗng nếu có. Không tự gộp mọi loại thông báo thành doanh thu hay giả định chúng luôn bằng số cập nhật nghiệp vụ.

### Loại trùng có vòng đời riêng

Với L=0, tổng hợp W0 đã bị dọn trước khi E2 gửi lại. Nếu xóa luôn mọi dấu vết event_id của W0, hệ thống có thể nhầm E2 là sự kiện mới quá muộn. Điều đó vi phạm yêu cầu “chỉ ghi sự kiện mới” của danh sách điều chỉnh.

Bài này cần một sổ nhận diện event_id còn hiệu lực qua toàn bộ thời gian nhận và đối soát được mô phỏng. Sổ đó có thể dựa trên nhật ký đầu vào và một chỉ mục bền vững; nó không nhất thiết cùng vòng đời với accumulator của cửa sổ. Cả sự kiện đã được cộng lẫn sự kiện đã được đưa vào điều chỉnh đều cần được nhận diện khi phát lại.

Trong thực tế phải định nghĩa phạm vi duy nhất của event_id, thời gian có thể gửi lại và cách xử lý cùng ID nhưng khác amount hoặc event_at. Bản sao giống hệt có thể bỏ qua; xung đột nội dung phải được ghi nhận hoặc xử lý bằng quy tắc nghiệp vụ rõ ràng. Không âm thầm cộng cả hai và cũng không coi mọi xung đột là bản sao hợp lệ.

## 6. Đối soát lịch sử và lỗi dùng nhầm thời điểm nhận

Khi đã có đủ năm giao dịch duy nhất, phép nhóm lịch sử theo event_at cho:

~~~text
W0 = E1 + E2 + E4 + E5 = 30 + 40 + 20 + 10 = 100
W1 = E3                  = 50
Tổng lịch sử             = 150
~~~

Đối với bài tập, 140+10=150 khi L=2 phút, còn 120+20+10=150 khi L=0. Đây là phép đối chiếu giá trị sau khi loại trùng đúng phạm vi. Khi triển khai, phải bảo đảm mỗi sự kiện điều chỉnh chỉ được áp dụng một lần.

Có hai cách xuất bản kết quả đối soát: tái tính và thay W0 bằng 100, hoặc áp dụng các điều chỉnh có định danh lên phiên bản cơ sở được chọn. Không vừa thay W0 bằng 100 rồi lại cộng E5=10 lên chính kết quả đã chứa E5.

Nếu nhóm **toàn bộ giao dịch duy nhất theo received_at**, ta nhận được một báo cáo khác:

| Cửa sổ thời điểm nhận | Giao dịch duy nhất nhận trong khoảng | Tổng |
|---|---|---:|
| [10:00:00,10:05:00) | E1, E2 | 70 |
| [10:05:00,10:10:00) | E3, E4, E5 | 80 |

Báo cáo 70/80 trả lời “điểm tiếp nhận đã nhận bao nhiêu giá trị trong mỗi khoảng”, còn báo cáo event time đầy đủ 100/50 trả lời “bao nhiêu giá trị phát sinh trong mỗi kỳ”. Tổng toàn bộ đều là 150 sau loại trùng, nhưng phân bổ theo kỳ khác nhau. Chỉ kiểm tra tổng chung sẽ bỏ sót lỗi dùng nhầm cột thời gian.

Đặc biệt, kết quả nhận-time 70/80 ở đây được tính trên toàn bộ nhật ký duy nhất để so sánh định nghĩa. Nó không phải dự đoán đầu ra của một pipeline ingestion-time có trigger và chính sách hết hạn chưa được mô tả.

## 7. Mô hình tham chiếu để không lẫn hợp đồng với mặc định công cụ

Trước khi chuyển sang API, có thể mô tả bộ xử lý bằng giả mã dưới đây. Nó đọc đúng thứ tự chín dòng của đề; thời gian được hiểu trên trục UTC mô phỏng. Giả mã là đặc tả hành vi, chưa phải chương trình phân tán hoặc mã đã chạy.

Các cấu trúc độc lập gồm:

- seen: sổ event_id và nội dung đã tiếp nhận, giữ đủ lâu cho phạm vi bài tập.
- windows: tổng và cờ đã công bố của những cửa sổ còn trạng thái.
- report: kết quả mới nhất đã xuất bản, không bị xóa khi windows được dọn.
- adjustments: các sự kiện mới quá muộn, có khóa để chống ghi lặp.
- W: watermark toàn cục hiện tại, ban đầu chưa có mốc hữu hạn.

~~~text
KHI NHẬN EVENT e:
    nếu e.event_id đã có trong seen:
        nếu nội dung giống lần đã nhận: bỏ qua bản sao
        nếu nội dung khác: ghi xung đột để xử lý riêng
        kết thúc xử lý dòng này

    ghi e vào seen
    k = cửa sổ 5 phút được tính bằng e.event_at

    nếu W > k.end + L:
        ghi e vào adjustments theo event_id
        kết thúc xử lý dòng này

    nếu k chưa có trong windows:
        tạo tổng = 0, đã_công_bố = false

    cộng e.amount vào tổng của k

    nếu W > k.end:
        phát toàn bộ tổng hiện tại của k
        thay report[k] bằng tổng mới
        đánh dấu k đã_công_bố = true

KHI NHẬN WATERMARK w:
    yêu cầu w không đi lùi
    W = w

    với từng cửa sổ k đang có trong windows:
        nếu W > k.end và k chưa được công bố:
            phát toàn bộ tổng hiện tại của k
            thay report[k] bằng tổng mới
            đánh dấu k đã_công_bố = true

        nếu W > k.end + L:
            xóa trạng thái tổng hợp của k khỏi windows
            giữ nguyên report[k], seen và adjustments
~~~

Thứ tự “công bố trước, dọn sau” ở nhánh watermark rất quan trọng. Mốc cuối nhảy thẳng qua cả cuối W1 và hạn giữ thêm; nếu dọn trước, bộ xử lý sẽ làm mất lần công bố W1=50.

Giả mã cũng cho thấy vì sao không dùng điều kiện “đồng hồ hiện tại − event_at > hai phút” thay cho hết hạn cửa sổ. Thời hạn gắn với **end của cửa sổ** và W, còn việc gán cửa sổ gắn với event_at.

Bộ mô phỏng không cần tạo hàng cho cửa sổ không có giao dịch. Việc báo cáo thêm các khoảng doanh thu 0 là một yêu cầu trình bày riêng, chưa được hợp đồng này yêu cầu.

## 8. Ánh xạ sang Flink: timestamp, trigger và luồng quá muộn

Phần minh họa dùng họ API **Flink 1.20**, không phải khuyến nghị chọn phiên bản mới nhất. Đây là mảnh cấu hình chưa chạy, không bao gồm ứng dụng hoàn chỉnh.

Đầu vào của toán tử cửa sổ phải đáp ứng hai điều kiện của bài: đã loại trùng theo event_id với vòng đời phù hợp, và timestamp của mỗi giao dịch được gán từ event_at. Bộ kiểm thử chuyển riêng ba dòng watermark thành tín hiệu tiến độ tới toán tử; không biến chúng thành Txn và không thay bằng bộ sinh watermark từ max(event_at).

~~~java
// Minh họa cấu trúc API; các kiểu và hàm nghiệp vụ bên dưới cần tự định nghĩa.
// uniqueWithEventTime đã được loại trùng và gán timestamp từ event_at.

final OutputTag<Txn> tooLate =
    new OutputTag<Txn>("too-late") {};

SingleOutputStreamOperator<WindowTotal> totals =
    uniqueWithEventTime
        .keyBy(txn -> txn.reportKey())
        .window(TumblingEventTimeWindows.of(Duration.ofMinutes(5)))
        .trigger(EventTimeTrigger.create())
        .allowedLateness(Duration.ofMinutes(2))
        .sideOutputLateData(tooLate)
        .aggregate(new SumAmount(), new AttachWindowBounds());

DataStream<Txn> adjustments = totals.getSideOutput(tooLate);
~~~

TumblingEventTimeWindows.of(Duration) gán các cửa sổ không chồng lấn theo timestamp đã gán cho phần tử. [API cửa sổ Flink 1.20](https://nightlies.apache.org/flink/flink-docs-release-1.20/api/java/org/apache/flink/streaming/api/windowing/assigners/TumblingEventTimeWindows.html).

allowedLateness nhận Duration; sideOutputLateData cùng getSideOutput cung cấp nhánh dữ liệu bị loại vì quá hạn. [API WindowedStream](https://nightlies.apache.org/flink/flink-docs-release-1.20/api/java/org/apache/flink/streaming/api/datastream/WindowedStream.html).

EventTimeTrigger gắn lần phát chính với tiến độ watermark. Khi còn trạng thái nhờ allowed lateness, sự kiện muộn hợp lệ có thể làm cửa sổ phát lại. Những kết quả này là cập nhật của cùng cửa sổ. [Hướng dẫn cửa sổ và sự kiện muộn của Flink](https://nightlies.apache.org/flink/flink-docs-release-1.20/docs/dev/datastream/operators/windows/#allowed-lateness).

Các lớp Txn, WindowTotal, SumAmount và AttachWindowBounds trong đoạn mã là tên minh họa do ứng dụng định nghĩa. Với bài này, reportKey có thể là cùng một khóa báo cáo cho mọi giao dịch; AttachWindowBounds cần đưa start và end vào đầu ra. SumAmount phải giữ tổng tích lũy của các sự kiện duy nhất, không chỉ amount của phần tử muộn vừa tới.

| Thành phần cần hoàn thiện | Yêu cầu cụ thể của bài |
|---|---|
| Nguồn kiểm thử | Giữ thứ tự event và watermark đã cho; dùng một trục timestamp UTC nội bộ nhất quán |
| Loại trùng | E2 gửi lại không tới phép cộng; khả năng nhận diện không mất ngay khi W0 hết hạn |
| Tổng hợp | Lần đầu W0=70, sau E4 phát tổng mới 90 |
| Nhánh too-late | L=2 phút có E5; L=0 có E4 và E5; ghi bền vững và chống lặp theo ID |
| Đầu nhận totals | Thay kết quả theo khóa báo cáo và giới hạn cửa sổ |
| Lần chạy L=0 | Đổi thời hạn thành Duration.ZERO; giữ nguyên các quy tắc còn lại |

Không dùng trigger xóa accumulator sau lần phát đầu nếu vẫn muốn nhận tổng tích lũy 90. Cũng không mong phép cộng amount tự loại trùng: đó là trách nhiệm của khâu trước nó trong thiết kế này.

Nếu cơ chế loại trùng hoặc nhánh kiểm thử làm thay đổi watermark tới toán tử, phải ghi lại watermark thực sự tại toán tử cửa sổ. Đưa đúng mốc vào đầu nguồn chưa đủ để kết luận mọi phép biến đổi ở giữa đã giữ nguyên hành vi của hợp đồng.

## 9. Ánh xạ sang Beam: thời điểm phát pane và kiểu tích lũy

Phần API minh họa đối chiếu với **Beam Python 2.61.0**; chưa chạy trên runner. Đầu vào unique_event_time_kv được hiểu là các cặp (report_key, amount) đã loại trùng, mang timestamp lấy từ event_at. Việc chuyển giao dịch thành cặp không được thay timestamp bằng received_at.

~~~python
import apache_beam as beam
from apache_beam.transforms.window import FixedWindows
from apache_beam.transforms.trigger import (
    AfterWatermark,
    AfterCount,
    AccumulationMode,
)

window_totals = (
    unique_event_time_kv
    | "RevenueWindows" >> beam.WindowInto(
        FixedWindows(300),
        trigger=AfterWatermark(late=AfterCount(1)),
        accumulation_mode=AccumulationMode.ACCUMULATING,
        allowed_lateness=120,
    )
    | "SumRevenue" >> beam.CombinePerKey(sum)
)
~~~

AfterWatermark có điều kiện phát khi watermark qua cuối cửa sổ; late=AfterCount(1) đặt điều kiện phát lại cho dữ liệu muộn. [API trigger của Beam 2.61.0](https://beam.apache.org/releases/pydoc/2.61.0/apache_beam.transforms.trigger.html).

ACCUMULATING giữ dữ liệu tích lũy qua các lần phát pane. Nếu dùng DISCARDING, phần dữ liệu mới sau lần phát 70 có thể chỉ cho tổng 20; cần xử lý delta khác với hợp đồng snapshot của bài. [Hướng dẫn chế độ tích lũy của Beam](https://beam.apache.org/documentation/programming-guide/#window-accumulation-modes).

Trong ví dụ này không có early trigger. Để lặp lại L=0, đổi allowed_lateness thành 0. Điều kiện đếm một phần tử không tự cam kết độ trễ ghi ra bằng 0; khi nghiệm thu cần đo thời điểm pane được tạo và thời điểm sink nhận được kết quả.

### Bộ kiểm thử phải điều khiển đúng hai trục thời gian

Với TestStream, add_elements thêm phần tử, advance_watermark_to thay tiến độ watermark, còn advance_processing_time làm đồng hồ xử lý mô phỏng đi tiếp. Khi thêm phần tử cần gán timestamp rõ ràng, chẳng hạn qua TimestampedValue từ event_at. [API TestStream của Beam 2.61.0](https://beam.apache.org/releases/pydoc/2.61.0/apache_beam.testing.test_stream.html).

| Dòng đầu vào | Hành động có ý nghĩa trong bộ kiểm thử |
|---|---|
| kind=event | Thêm giao dịch mang event-time timestamp, giữ thứ tự nhận |
| kind=watermark | Tiến watermark đến giá trị trong cột watermark |
| Khoảng cách received_at | Có thể dùng để mô phỏng đồng hồ nhận/xử lý, không dùng thay cột watermark |

Bộ chuyển đổi timestamp cần chọn một gốc thời gian UTC nội bộ nhất quán cho lần kiểm thử. Gốc đó là chi tiết kỹ thuật của phép mô phỏng, không bổ sung một ngày giao dịch có thật vào đề.

Đoạn WindowInto trên **không tạo đầu ra chứa giao dịch đã bị loại**. Vì thế phải bảo toàn nhật ký đầu vào trước bước cửa sổ. Nếu runner hoặc toán tử không xuất trực tiếp các bản ghi quá muộn, dùng nhật ký và dấu vết watermark để đối soát:

1. Nhận diện những event_id duy nhất, phân biệt bản sao và xung đột.
2. Tại mỗi sự kiện mới, lấy watermark có hiệu lực ở vị trí nhận nó trong trace.
3. Tính cửa sổ từ event_at, kiểm tra W > end + L.
4. Ghi sự kiện quá hạn vào danh sách điều chỉnh có khóa chống lặp.

Cách này cho E5 khi L=120 giây và E4, E5 khi L=0. Không suy ra danh sách điều chỉnh bằng cách nhìn riêng tổng cuối: cùng một tổng có thể xuất phát từ các tập bản ghi khác nhau.

Ngoài ra, đầu ra CombinePerKey cần được gắn thêm start, end và thông tin phiên bản/pane trước khi ghi bảng báo cáo. Chỉ dùng report_key chung cho mọi pane sẽ làm W0 và W1 ghi đè lẫn nhau. Sổ loại trùng và cơ chế ghi kết quả bền vững vẫn là phần ứng dụng phải hoàn thiện ngoài đoạn mã minh họa.

## 10. So sánh kết quả cuối trong Spark, Flink và Beam

Cần phân biệt **bảng kết quả của hợp đồng chung** với **đầu ra của cấu hình API thông thường**. Cùng ghi “hai phút” ở ba công cụ chưa đủ để chúng có cùng mốc watermark, thời điểm phát và chính sách hết hạn.

### Bảng đích khi đã triển khai đúng hợp đồng

Các ô sau là giá trị phải so sánh **theo từng cửa sổ sau khi áp dụng thay thế phiên bản**, không phải kết quả đo từ một lần chạy công cụ.

| Cách thực hiện hợp đồng | L=2 phút: W0 / W1 / tổng | L=0: W0 / W1 / tổng |
|---|---|---|
| Flink với nguồn watermark kiểm thử, dedup và cấu hình ở trên | 90 / 50 / 140 | 70 / 50 / 120 |
| Beam với tiến độ kiểm thử, dedup, trigger và đối soát bản ghi loại | 90 / 50 / 140 | 70 / 50 / 120 |
| Spark với bộ xử lý tùy biến đọc các mốc điều khiển như mô hình tham chiếu | 90 / 50 / 140 | 70 / 50 / 120 |
| Backfill toàn bộ giao dịch duy nhất theo event_at | 100 / 50 / 150 | 100 / 50 / 150 |

Hàng Spark yêu cầu một thiết kế trạng thái tùy biến hoặc bộ chuyển đổi kiểm thử thực hiện quy tắc đã nêu. Nó không tuyên bố một phép tổng hợp cửa sổ Spark mặc định tự đạt những số đó.

### Vì sao withWatermark không thay trực tiếp allowed lateness?

Trong **Spark Structured Streaming 3.5.6**, withWatermark tính tiến độ từ event time lớn nhất đã quan sát trừ delayThreshold; nó không đọc cột watermark như các lệnh điều khiển của đề. [API withWatermark](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.withWatermark.html).

Trong dữ liệu này, event_at lớn nhất là 10:05:00. Đặt độ trễ hai phút cho giá trị ứng viên 10:03:00, không tạo được W=10:05:10, 10:07:10 hay 10:12:10. Tiến đồng hồ nhận đến 10:12:30 cũng không bổ sung một event_at mới để đẩy watermark theo cách tính đó.

Với tổng hợp cửa sổ có watermark, Append chờ kết quả đủ điều kiện hoàn tất trước khi xuất; Update có thể xuất các tổng đang thay đổi theo đợt xử lý. Đây là hai lịch phát khác với yêu cầu “đầu tiên khi W qua cuối, sau đó nhận sửa trong hai phút”. [Ngữ nghĩa tổng hợp và chế độ đầu ra của Spark 3.5.6](https://spark.apache.org/docs/3.5.6/structured-streaming-programming-guide.html#handling-late-data-and-watermarking).

Do đó có hai phép so sánh hợp lệ:

- **Kiểm tra hợp đồng chung:** bộ chuyển đổi của từng công cụ phải cung cấp đúng trace điều khiển và quy tắc trạng thái; so sánh bảng đích ở trên cùng danh sách điều chỉnh.
- **Khảo sát API thông thường:** giữ nguyên cách sinh watermark, chế độ đầu ra và phân đợt thực tế của từng công cụ; ghi lại khác biệt quan sát được, không ép kết quả vào bảng đích.

Trong phép khảo sát thứ hai, đề hiện tại chưa cung cấp đầy đủ các chi tiết cần thiết để dự đoán mọi lần phát của Spark: cách chia micro-batch, nguồn và cơ chế đóng luồng, pipeline loại trùng, trạng thái tùy biến và sink. Không điền “đã chạy được 140” chỉ từ tham số hai phút, cũng không chèn giao dịch tương lai giả để đẩy watermark mà không ghi rõ đã thay tình huống.

## 11. Ghi vào kho dữ liệu và phát lại an toàn

Với đầu ra tích lũy, khóa logic nên gồm phạm vi báo cáo và cả hai giới hạn cửa sổ. Trong bài có thể dùng mã lần mô phỏng để phân biệt ngày mô phỏng; trong hệ thống thật cần timestamp đầy đủ và quy tắc UTC rõ ràng, tránh dùng riêng chuỗi “10:00” làm khóa cho nhiều ngày.

~~~text
Khóa cửa sổ W0: (phạm_vi_báo_cáo, đầu=10:00, cuối=10:05)

Phiên bản r1: total=70
Phiên bản r2: total=90

Bảng hiện hành sau r2: chỉ lấy total=90 cho W0
~~~

Upsert cùng một snapshot giúp việc gửi lại đúng bản ghi không cộng thêm doanh thu. Tuy nhiên, upsert thuần túy chưa đủ nếu bản cũ 70 được gửi lại sau bản mới 90: nó có thể làm lùi báo cáo. Cần bảo toàn thứ tự theo khóa hoặc kiểm tra phiên bản tăng dần; danh tính phiên bản phải được khôi phục nhất quán sau lỗi. Khi phát lại sang một bảng mới, có thể dựng lại đầy đủ rồi chuyển phiên bản báo cáo theo một quy trình đã định.

Tách ba loại dữ liệu lưu trữ sẽ giúp đối soát được:

| Dữ liệu lưu | Khóa và thông tin cần có | Mục đích |
|---|---|---|
| Nhật ký tiếp nhận | event_id, nội dung, vị trí nhận, event_at, received_at; trace watermark tương ứng | Phát lại, truy nguồn, nhận diện bản sao và xét quá hạn |
| Kết quả cửa sổ | Phạm vi báo cáo, start, end, tổng, phiên bản và trạng thái công bố | Đọc tổng hiện hành mà không cộng các phiên bản |
| Danh sách điều chỉnh | event_id, cửa sổ gốc, amount, lý do, watermark khi xét, trạng thái đã áp dụng | Xử lý sự kiện mới bị loại khỏi luồng, chống áp dụng lặp |

Giữ nhật ký đầu vào không có nghĩa là tự động sửa báo cáo đã hết hạn. Cần một quy trình đối soát hoặc backfill rõ ràng. Ngược lại, dọn accumulator không có nghĩa là được xóa kết quả đã xuất bản hoặc mọi bằng chứng phục vụ đối soát.

### Đo chi phí giữ trạng thái riêng với độ đúng

Đối với accumulator của hai cửa sổ trong bài:

| Sau khi xử lý mốc | Số cửa sổ còn trạng thái, L=2 phút | Số cửa sổ còn trạng thái, L=0 |
|---|---:|---:|
| W=10:05:10 | 2: W0 và W1 | 1: W1 |
| W=10:07:10 | 1: W1 | 1: W1 |
| W=10:12:10 | 0 | 0 |

Đây chỉ là số accumulator theo mô hình, chưa phải byte bộ nhớ của runner. Khi đo vận hành, ghi riêng dung lượng tổng hợp, sổ loại trùng, timer, checkpoint, bộ đệm đầu ra và nhật ký bền vững. Lớn hơn hai phút có thể giảm số điều chỉnh nhưng tăng thời gian giữ trạng thái; kết luận cần dựa vào dữ liệu đến muộn và chi phí thực đo.

Số liệu đối soát tối thiểu của ca này cũng nên ghi theo loại:

| Chỉ số theo hợp đồng | L=2 phút | L=0 |
|---|---:|---:|
| Dòng event đầu vào | 6 | 6 |
| event_id duy nhất | 5 | 5 |
| Dòng bản sao bị loại | 1 | 1 |
| Sự kiện duy nhất được nhận vào tổng luồng | 4 | 3 |
| Sự kiện duy nhất chuyển điều chỉnh | 1 | 2 |
| Giá trị trong báo cáo luồng mới nhất | 140 | 120 |
| Giá trị mới cần điều chỉnh | 10 | 30 |

Nếu chỉ theo dõi “có lỗi chương trình hay không”, pipeline vẫn có thể chạy bình thường trong khi bỏ mất E5 về mặt nghiệp vụ. Nhật ký, danh sách điều chỉnh và phép đối chiếu giá trị tạo ra bằng chứng để giải thích khác biệt đó.

## 12. Câu hỏi củng cố

Xét từng thay đổi dưới đây **độc lập** trên ca gốc, trừ khi câu hỏi nói khác. Không cộng tác động của nhiều thay đổi vào một lần chạy.

1. Với L=2 phút, nếu bỏ dòng watermark cuối thì chỉ việc đồng hồ nhận đi qua 10:12:30 có đủ để công bố W1 không?
2. Với L=2 phút, nếu chỉ chuyển E5 lên ngay trước dòng W=10:07:10, giữ event_at và amount, E5 còn được cộng vào W0 không? Để giữ thứ tự nhận hợp lệ, hiểu đây là một phép sắp lại trace mô phỏng, không giữ received_at cũ làm thứ tự ngược.
3. Nếu một sự kiện mới có event_at đúng 10:05:00, nó thuộc W0 hay W1? Việc đến rất muộn có thay đổi thành viên cửa sổ không?
4. Vì sao kết quả tổng 150 sau backfill chưa chứng minh việc phân bổ theo cửa sổ là đúng?
5. Nếu nhận lại snapshot W0=90 hai lần, rồi nhận snapshot cũ W0=70, điều kiện nào của sink giúp báo cáo giữ được 90?
6. Với L=0, vì sao việc đếm số bản ghi trong side output mà không loại trùng trước có thể đưa ra danh sách điều chỉnh sai?

### Gợi ý tự đối chiếu câu hỏi củng cố

1. Không. Theo hợp đồng, không có watermark mới vượt cuối W1; received_at hay processing time tự đi tiếp chưa thay điều kiện công bố.
2. Có. Trước dòng đó, W vẫn là 10:05:10, W0 còn hạn. W0 từ 90 lên 100, danh sách điều chỉnh không còn E5. Đây là một trace khác, cho thấy watermark tại vị trí nhận là một phần của đầu vào tính toán.
3. Thuộc W1 do biên đầu bao gồm và biên cuối không bao gồm. Quá muộn chỉ thay quyết định nhận vào trạng thái luồng, không chuyển nó về W0.
4. Vì nhóm theo received_at cũng có tổng toàn bộ 150 nhưng chia thành 70/80, khác phân bổ event time 100/50.
5. Ghi lặp cùng phiên bản không được cộng thêm; bản có phiên bản thấp hơn không được ghi đè bản mới hơn. Chỉ một lệnh cộng hoặc upsert không kiểm tra thứ tự chưa đáp ứng cả hai yêu cầu.
6. Trạng thái W0 đã hết hạn trước lần gửi lại E2. Nếu chuyển thẳng mọi dòng bị loại vào điều chỉnh, bản sao E2 có thể bị tính thành điều chỉnh mới. Hợp đồng yêu cầu nhận diện ID trước phép cộng và trước phân loại sự kiện mới quá muộn.

Khi giải thích một báo cáo luồng, hãy chỉ rõ cột quyết định kỳ nghiệp vụ, watermark kích hoạt công bố, thời hạn còn được sửa và cách lưu phần bị loại. Bốn thông tin đó giúp nối phép tính cửa sổ với báo cáo có thể vận hành và đối soát được.
