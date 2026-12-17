# Thử phát lại bản ghi khi chuyển cửa sổ và kiểm tra khóa cập nhật để tránh cộng dồn kết quả tạm

Một cửa sổ phát doanh thu 70 rồi sửa thành 90 không tạo ra hai khoản doanh thu độc lập. Nếu đầu nhận cộng cả hai, báo cáo sai dù phép tổng hợp trong luồng hoàn toàn đúng. Khi bản 90 được gửi lại sau lỗi kết nối, phép ghi còn phải bảo đảm nó không cộng thêm lần nữa; khi bản 70 đến sau bản 90, báo cáo cũng không được lùi về số cũ.

Bài học dùng tình huống **cua-so-doanh-thu — Chốt doanh thu khi có giao dịch đến muộn** để thiết kế và thử phát lại tại ba vị trí: giao dịch đầu vào, bản cập nhật cửa sổ và sự kiện điều chỉnh. Mục tiêu là tạo kết quả có thể ghi vào kho dữ liệu hoặc lakehouse, phục hồi sau lỗi và giải thích được bằng nhật ký.

Các đoạn mã dưới đây là đặc tả và minh họa chưa thực thi. Các bảng kỳ vọng được suy ra từ hợp đồng kiểm thử, không phải kết quả benchmark hay đầu ra đã chạy của Spark, Flink hoặc Beam.

## 1. Phân biệt ba thứ có thể được phát lại

| Đối tượng phát lại | Ví dụ trong bài | Khóa nhận diện cần có | Tác động đúng |
|---|---|---|---|
| Giao dịch nghiệp vụ | E2 được gửi lại | event_id cùng phạm vi định danh | Không cộng thêm 40 |
| Snapshot tổng cửa sổ | W0 đã phát 90, connector gửi lại bản đó | Khóa cửa sổ và phiên bản snapshot | Báo cáo W0 vẫn là 90 |
| Sự kiện điều chỉnh | E5 quá hạn, nhánh điều chỉnh gửi lại | event_id, cửa sổ gốc và phạm vi quy trình điều chỉnh | Không áp dụng khoản điều chỉnh 10 hai lần |

Khử trùng giao dịch và ghi đầu ra có tính lặp an toàn là hai trách nhiệm khác nhau. Làm tốt một phía chưa bảo vệ được phía còn lại.

Một giao dịch cũng không “chuyển cửa sổ” chỉ vì được nhận lại sau 10:05. Khi cửa sổ dựa trên event time, việc gán cửa sổ phải tiếp tục dùng event_at gốc. Điều thay đổi khi tiến độ đi qua biên là trạng thái của cửa sổ: chưa công bố, đã công bố nhưng còn sửa được, rồi hết hạn cập nhật luồng.

## 2. Dữ liệu và hợp đồng dùng cho bài thử

Tất cả thời điểm nằm trong cùng một ngày UTC mô phỏng; không có ngày lịch cụ thể được cung cấp. amount dùng chung một đơn vị giá trị. Dữ liệu thuộc một luồng đã hợp nhất, và thứ tự dưới đây là thứ tự nhận.

| Thứ tự | Loại | received_at | event_id | event_at | amount | Watermark được phát |
|---:|---|---|---|---|---:|---|
| 1 | event | 10:01:00 | E1 | 10:00:20 | 30 | — |
| 2 | event | 10:03:00 | E2 | 10:02:00 | 40 | — |
| 3 | event | 10:05:10 | E3 | 10:05:00 | 50 | — |
| 4 | watermark | 10:05:20 | — | — | — | 10:05:10 |
| 5 | event | 10:05:30 | E4 | 10:04:00 | 20 | — |
| 6 | event | 10:05:40 | E2 | 10:02:00 | 40 | — |
| 7 | watermark | 10:07:30 | — | — | — | 10:07:10 |
| 8 | event | 10:08:00 | E5 | 10:04:50 | 10 | — |
| 9 | watermark | 10:12:30 | — | — | — | 10:12:10 |

Các dòng watermark là lệnh tiến độ **toàn luồng do bộ kiểm thử phát**. Chúng không phải giao dịch, không có amount và không được tự thay bằng giá trị max(event_at).

Hợp đồng cần giữ nguyên:

- Cửa sổ event time dài năm phút, bao gồm đầu và loại cuối: W0=[10:00,10:05), W1=[10:05,10:10). E3 thuộc W1.
- Khử trùng theo event_id trước khi cộng; E2 lần sau giống hệt lần đầu.
- Phát bản đầu khi watermark vượt cuối cửa sổ; không có phát sớm.
- Giữ trạng thái thêm L=2 phút theo watermark. Sự kiện mới đến muộn còn hợp lệ làm phát ngay tổng tích lũy mới.
- Khi watermark vượt end+L, ghi riêng mọi sự kiện mới quá hạn. Bản sao không trở thành sự kiện điều chỉnh mới.
- Mỗi lần phát là **snapshot tổng tích lũy**, được thay thế theo khóa cửa sổ.
- Lặp lại toàn bộ với L=0 và cách ly kết quả của hai chính sách khi so sánh.

Trong phép tính tay, dùng điều kiện W > end để công bố và W > end+L để hết hạn. Các mốc của đề vượt biên mười giây nên không phụ thuộc vào quy ước tại điểm bằng nhau của từng API.

## 3. Đề thử: dự đoán trước khi xem đáp án

Trước khi xây dựng bộ phát lại, hãy ghi ra:

1. Chuỗi snapshot nghiệp vụ với L=2 phút, kèm khóa cửa sổ của mỗi bản.
2. Kết quả sau khi gửi mỗi snapshot đúng một lần, rồi gửi lại nguyên chuỗi.
3. Kết quả khi gửi snapshot mới W0 trước snapshot cũ W0.
4. Kết quả khi cùng một khóa cửa sổ dùng chung cho W0 và W1 do thiếu thời điểm bắt đầu hoặc kết thúc.
5. Danh sách điều chỉnh sau khi nhánh này bị gửi lặp.
6. Những điều kiện cần thêm để thử phục hồi thật ở Flink, Beam và Spark, thay vì chỉ thử hàm ghi.

Đối với phép thử nguồn, giữ nguyên event_id, event_at và amount của bản được phát lại. Nếu sửa event_at, đó là một đầu vào xung đột hoặc thay đổi nghiệp vụ, không còn là bản sao nguyên vẹn.

Phần tiếp theo là đáp án tham chiếu và thiết kế phép thử.

## 4. Tự đối chiếu: đầu ra chuẩn trước khi gây lỗi

### Giữ thêm hai phút

Tại W=10:05:10, W0 phát 30+40=70. W1 đã có E3=50 nhưng chưa qua cuối 10:10. E4 thuộc W0, đến khi W vẫn là 10:05:10, nên còn trong hạn: W0 phát lại **90**. E2 lặp không phát thêm tổng nghiệp vụ.

Khi W=10:07:10, W0 đã qua end+2 phút và bị dọn trạng thái tổng hợp. E5 mới đến sau đó đi vào danh sách điều chỉnh. Tại W=10:12:10, W1 phát 50 và cũng đã đủ điều kiện dọn trạng thái.

Đặt các nhãn sau cho snapshot của bộ dữ liệu kiểm thử. Đây là nhãn ổn định của fixture đầu ra, chưa phải trường được công cụ tự cung cấp.

| Nhãn | Cửa sổ | Phiên bản trong cửa sổ | Tổng tích lũy | Hành động của đầu nhận |
|---|---|---:|---:|---|
| A | W0 | 1 | 70 | Tạo kết quả W0 |
| B | W0 | 2 | 90 | Thay A |
| C | W1 | 1 | 50 | Tạo kết quả W1 |

Kết quả hiện hành là W0=90, W1=50, tổng 140; điều chỉnh có E5=10. Có ba cập nhật nghiệp vụ A, B, C. Không có cập nhật doanh thu riêng chỉ vì xóa trạng thái W0 hoặc W1.

Nếu cộng thẳng ba snapshot thì nhận 70+90+50=210: lỗi lớn hơn kết quả đúng 70. Nếu phát lại cả chuỗi và tiếp tục cộng, số sai thành 420. Đây là lỗi ghi snapshot như giao dịch, không phải bằng chứng watermark tính sai.

### Giữ thêm bằng 0

W0 phát 70 rồi hết hạn ở mốc W=10:05:10. E4 và E5 là hai sự kiện mới cần điều chỉnh; E2 vẫn là bản sao. W1 phát 50 ở mốc cuối.

Chuỗi snapshot chỉ còn (W0,70) và (W1,50), tức hai cập nhật nghiệp vụ. Báo cáo luồng là 120, điều chỉnh 30. Việc gửi lại chuỗi này không được làm báo cáo thành 240.

### Backfill đầy đủ

Sau khi khử trùng toàn bộ đầu vào, W0=30+40+20+10=100 và W1=50, tổng 150. Backfill là tái tính trên tập sự kiện duy nhất, khác với gửi lại các snapshot A, B, C. Phát lại an toàn A, B, C vẫn cho báo cáo luồng 140; nó không tự bổ sung E5 đã bị loại.

## 5. Thiết kế khóa: một hàng hiện hành cho mỗi cửa sổ

Khóa nghiệp vụ của bảng kết quả hiện hành có thể viết:

~~~text
K = (report_scope, window_start, window_end)
~~~

report_scope xác định phạm vi báo cáo. Trong bài, hai chính sách L=2 phút và L=0 nên dùng hai phạm vi kiểm thử riêng hoặc hai bảng riêng. Trong hệ thống thật, giới hạn cửa sổ phải là timestamp đầy đủ có quy tắc UTC thống nhất; chuỗi “10:00” không đủ phân biệt các ngày.

Khóa này phải ổn định khi gửi lại. Hai bản A và B có **cùng K của W0**; C có K của W1. Thông tin tiến trình, số lần thử hoặc UUID tạo mới khi retry không được biến cùng một kết quả thành một cửa sổ mới.

| Khóa hoặc cách ghi sai | Hậu quả trên A, B, C |
|---|---|
| Chỉ report_scope, thiếu giới hạn cửa sổ | C có thể ghi đè W0; còn một hàng 50 thay vì hai hàng tổng 140 |
| Thêm revision vào khóa của bảng “hiện hành” rồi SUM mọi hàng | A, B, C cùng tồn tại; báo cáo 210 |
| Thêm attempt_id mới mỗi lần retry vào khóa hiện hành | B gửi lại có thể trở thành một hàng doanh thu nữa |
| Dùng event_id làm khóa cho một snapshot tổng | Không mô tả được một tổng chứa nhiều event_id và nhiều lần sửa |
| Đổi window_start theo giờ nhận lại | Bản sao của một giao dịch có thể bị chuyển sang kỳ khác |

Có thể lưu nhiều phiên bản trong bảng lịch sử. Khi đó revision thuộc khóa của **lịch sử cập nhật**, còn truy vấn báo cáo phải chọn một phiên bản hiện hành cho mỗi K trước khi SUM. Không đổi tên bảng lịch sử thành bảng hiện hành mà bỏ qua bước này.

## 6. Chọn snapshot hoặc delta và giữ đúng phép ghi

Hợp đồng của bài đã chọn snapshot. Với W0:

~~~text
Snapshot A: total=70
Snapshot B: total=90

Phép ghi đúng: current[W0] = 90
Phép ghi sai:  current[W0] = current[W0] + 90
~~~

Một giao thức delta có thể biểu diễn thay đổi tiếp theo là +20, nhưng đó là một giao thức khác và phải có khóa chống áp dụng lặp cho từng thay đổi. Không lấy snapshot B=90 làm delta +90.

Chuyển snapshot thành delta bằng “giá trị mới trừ giá trị cũ” cũng đòi hỏi trạng thái, thứ tự và tính nguyên tử tại nơi chuyển đổi. Nếu hai lần gửi B cùng đọc giá trị cũ 70 rồi đều áp dụng +20, báo cáo vẫn bị cộng lặp.

Với dữ liệu bài này, chọn MAX(total) tình cờ cho W0=90. Tuy nhiên MAX không thay thế được thứ tự phiên bản: nghiệp vụ điều chỉnh hoặc hoàn tiền có thể làm tổng mới giảm. Quy tắc chọn bản mới phải dựa vào phiên bản hợp lệ, không dựa vào việc số tiền lớn hơn.

## 7. Thêm phiên bản để chống bản cũ đến sau

Mỗi snapshot cần một thứ tự có ý nghĩa trong phạm vi K. Một thiết kế minh họa gồm:

~~~text
report_scope
window_start
window_end
generation
revision
total
payload_fingerprint
~~~

- generation là thế hệ tính toán được quản lý, chẳng hạn một lần tái tính có chủ đích. Retry của cùng một thế hệ giữ nguyên generation.
- revision tăng theo các snapshot hợp lệ của cùng K trong thế hệ đó.
- payload_fingerprint hoặc phép so sánh nội dung giúp phát hiện cùng phiên bản nhưng khác dữ liệu. Không dùng giá trị băm như thứ tự thời gian.

Trong fixture A, B, C, đặt generation=1 cho tất cả: A có revision=1 của W0, B có revision=2 của W0, C có revision=1 của W1. Revision=1 không phải khóa toàn cục: A và C thuộc hai K khác nhau.

**Không tạo generation mới mỗi lần tiến trình khởi động lại.** Nếu làm vậy, một bản 70 cũ được gắn thế hệ mới có thể vượt quyền bản 90 đã đúng. Thế hệ mới phải xuất phát từ quyết định tái tính được quản lý, không phải số lần thử kết nối.

### Thuật toán ghi tham chiếu

Giả mã dưới đây mô tả một phép ghi nguyên tử cho từng K. Nó chưa gắn với SQL dialect, connector hay giao dịch cụ thể.

~~~text
APPLY(snapshot s):
    xác minh K, generation, revision và nội dung hợp lệ

    trong một giao dịch hoặc phép cập nhật có điều kiện nguyên tử:
        đọc hàng hiện hành c của K

        nếu chưa có c:
            chèn s

        nếu phiên_bản(s) > phiên_bản(c):
            thay total và metadata bằng s
            tuyệt đối không cộng s.total vào c.total

        nếu phiên_bản(s) = phiên_bản(c):
            nếu nội dung nghiệp vụ giống nhau:
                không thay đổi kết quả
            nếu nội dung khác:
                ghi nhận xung đột, không âm thầm chọn một bản

        nếu phiên_bản(s) < phiên_bản(c):
            không ghi đè; ghi nhận bản cũ nếu cần quan sát

    xác nhận thành công sau khi kết quả đã được ghi bền vững
~~~

phiên_bản được so sánh theo cặp (generation, revision), với điều kiện quyền xuất bản generation đã được kiểm soát. Bản thân một số generation lớn hơn không chứng minh dữ liệu đó đã được phép thay thế báo cáo.

Các nhánh đọc và ghi phải cùng được bảo vệ. Nếu chỉ đọc total rồi ghi lại bằng hai thao tác không nguyên tử, hai writer có thể cùng vượt điều kiện và làm kết quả sai. Khả năng thực hiện điều kiện này cần được xác minh trên hệ thống đích được chọn.

### Phiên bản phải sống qua phục hồi

Gán một bộ đếm trong bộ nhớ rồi reset về 1 sau lỗi không đáp ứng thiết kế trên. Adapter đầu ra cần bảo đảm cùng một phiên bản đã phát có cùng nội dung khi gửi lại. Có thể dựa trên nhật ký đầu ra bất biến, trạng thái được phục hồi nhất quán và cơ chế commit phù hợp; lựa chọn cụ thể phụ thuộc hệ thống.

Nếu chạy lại từ đầu với cách gom pane hoặc chia micro-batch khác, các bản trung gian có thể khác. Khi đó không tự tái sử dụng cùng danh tính snapshot cho một nội dung mới. Hoặc phát lại nhật ký snapshot đã chốt, hoặc thực hiện một lần tái tính được quản lý với thế hệ và quy trình xuất bản riêng.

Các trường sau không tự thay thế được phiên bản của snapshot:

| Ứng viên | Vấn đề |
|---|---|
| Watermark hiện tại | A và B cùng quan sát W=10:05:10 nhưng có tổng khác nhau |
| Giờ ghi do máy writer tạo | Retry tạo giờ mới, đồng hồ giữa máy có thể lệch |
| event_at của phần tử vừa đến | Thứ tự cập nhật do dữ liệu muộn không đồng nghĩa với thứ tự event time |
| UUID ngẫu nhiên cho mỗi lần gửi | Không nhận diện được hai lần gửi cùng một snapshot |
| Số pane hoặc batch đơn lẻ | Cần kiểm tra phạm vi, khả năng phục hồi và hợp đồng thực tế trước khi dùng |

## 8. Nếu chọn lưu lịch sử cập nhật

Bảng lịch sử có thể lưu A, B, C và dấu vết những lần gửi lại. Báo cáo phải chọn phiên bản mới nhất theo K. Ví dụ SQL sau chỉ minh họa phép đọc sau khi đã xử lý xung đột cùng phiên bản và chuẩn hóa dữ liệu:

~~~sql
WITH ranked AS (
    SELECT
        report_scope,
        window_start,
        window_end,
        total,
        ROW_NUMBER() OVER (
            PARTITION BY report_scope, window_start, window_end
            ORDER BY generation DESC, revision DESC
        ) AS position_in_window
    FROM normalized_snapshot_history
)
SELECT
    report_scope,
    SUM(total) AS report_total
FROM ranked
WHERE position_in_window = 1
GROUP BY report_scope;
~~~

Bảng normalized_snapshot_history trong minh họa chỉ chứa các thế hệ đã được phép xuất bản. Nếu một phiên bản có hai nội dung khác nhau, không để ROW_NUMBER tự chọn tùy ý; đó là lỗi toàn vẹn cần xử lý trước.

Hai bản gửi giống hệt của B có thể làm số dòng trong nhật ký vận chuyển tăng lên. Chúng không được làm số cửa sổ hiện hành hoặc tổng báo cáo tăng lên. Vì vậy cần tách số lần gửi, số snapshot logic và số hàng báo cáo.

## 9. Ma trận thử phát lại đầu ra

Thực hiện mỗi dòng dưới đây trên một bảng hiện hành rỗng, cùng report_scope dành cho L=2 phút. A, B, C giữ nguyên khóa, phiên bản và nội dung đã định. Các phép thử là những ca độc lập.

| Ca | Thứ tự giao tới sink | Kỳ vọng cuối | Lỗi được phát hiện |
|---|---|---|---|
| O1 | A, B, C | W0=90; W1=50; tổng 140; hai hàng hiện hành | Nhầm snapshot thành delta hoặc thiếu khóa cửa sổ |
| O2 | A, B, B, C | Như O1 | Gửi lại một snapshot làm cộng thêm |
| O3 | A, B, C, A, B, C | Như O1 | Phát lại cả nhật ký làm nhân đôi báo cáo |
| O4 | B, A, C | Như O1 | Bản cũ đến sau làm lùi W0 |
| O5 | C, B, A | Như O1 | Giả định một thứ tự toàn cục giữa mọi cửa sổ |
| O6 | B, rồi bản có cùng danh tính B nhưng đổi nội dung | Giữ B và ghi xung đột; không âm thầm thay | Không kiểm tra cùng phiên bản khác nội dung |

O6 là một phép gây lỗi có chủ đích cho giao thức đầu ra, không bổ sung giao dịch mới vào dữ liệu nguồn. Khi so sánh nội dung, bỏ các trường chỉ mô tả lần vận chuyển như attempt_id; giữ các trường nghiệp vụ và loại thông điệp.

Với O4, upsert không có kiểm tra phiên bản có thể kết thúc ở W0=70, W1=50, tổng 120. Con số này tình cờ bằng tổng của chính sách L=0, nhưng nguyên nhân hoàn toàn khác. Vì thế không chỉ kiểm tra một con số tổng: phải kiểm tra K, phiên bản và lịch sử quyết định.

### Thử lỗi ở ranh giới xác nhận ghi

Hai điểm ngắt cần phân biệt:

1. **Trước khi sink commit:** nếu writer dừng ở đây, lần gửi lại phải tạo kết quả còn thiếu.
2. **Sau khi sink commit nhưng trước khi bên gửi nhận xác nhận:** lần gửi lại phải nhận ra kết quả đã có và không thay đổi tổng.

Không đánh dấu “đã xử lý thông điệp” ở một nơi rồi ghi doanh thu ở nơi khác bằng hai thao tác rời. Nếu dấu đã xử lý được commit nhưng doanh thu chưa commit, lần thử sau có thể bỏ mất kết quả. Nếu doanh thu được cộng nhưng dấu chưa commit, lần thử sau có thể cộng lặp. Cần phép ghi điều kiện đủ an toàn hoặc cơ chế commit liên kết các thay đổi cần thiết.

Nếu ghi cả bảng hiện hành và bảng audit bằng hai kết nối độc lập, hãy thử lỗi ở giữa hai lần ghi. Việc mỗi bảng riêng lẻ có khóa duy nhất chưa chứng minh hai bảng nhất quán sau phục hồi.

## 10. Thử phát lại giao dịch khi tiến độ qua biên cửa sổ

Phát lại nguồn kiểm tra điều khác với O1–O6: nó kiểm tra nhận diện sự kiện và vòng đời trạng thái trước khi tạo snapshot.

| Điểm chèn bản sao trong một ca độc lập | Dữ liệu giữ nguyên | Hành vi đúng |
|---|---|---|
| Gửi lại E2 sau khi nhận E3 | ID E2, event_at=10:02, amount=40 | Không đưa E2 sang W1 và không cộng lại |
| Gửi lại E4 sau khi đã phát B với L=2 phút | ID E4, event_at=10:04, amount=20 | W0 vẫn 90, không có cập nhật nghiệp vụ mới |
| Gửi lại E2 sau khi W0 đã hết hạn với L=0 | ID E2, event_at=10:02, amount=40 | Vẫn là bản sao, không thêm điều chỉnh 40 |
| Gửi lại E5 sau khi nó đã được phân loại quá hạn | ID E5, event_at=10:04:50, amount=10 | Danh sách điều chỉnh vẫn chỉ chứa E5 một lần |

Vị trí chèn là điều kiện gây lỗi bổ sung của ca thử. Không cần bịa received_at mới cho bản sao để tính lại doanh thu; nhật ký vận chuyển có thể ghi thời điểm nhận thử riêng, còn bản ghi nghiệp vụ giữ nguyên nội dung gốc.

Sổ nhận diện event_id phải còn hiệu lực trong phạm vi retry và đối soát đã cam kết. Nó không được mặc nhiên biến mất cùng accumulator cửa sổ. L=0 bộc lộ yêu cầu này rất rõ: W0 được dọn trước lần E2 gửi lại trong chính đầu vào gốc.

Khi sổ nhận diện đã hết thời hạn lưu trong một hệ thống thật, cần chính sách khác để kiểm tra phát lại lịch sử, chẳng hạn đối chiếu nhật ký hoặc chỉ mục bền vững. Không tuyên bố chống trùng vô hạn nếu chỉ giữ ID trong một khoảng hữu hạn chưa được định nghĩa.

### Cùng ID nhưng đổi event_at không phải bản sao nguyên vẹn

Giả sử một bản mang ID E2 được đổi event_at sang 10:05:00. Đây là thay đổi nội dung so với E2 trong đề. Không tự đưa bản đó vào W1 chỉ vì “đang thử phát lại”. Phải ghi xung đột hoặc dùng quy trình sửa giao dịch đã được thiết kế riêng; nếu được phép sửa, cần xử lý tác động tới cả cửa sổ cũ và cửa sổ mới.

Trong dữ liệu gốc không có yêu cầu sửa giao dịch như vậy. Ca chuẩn chỉ yêu cầu loại bản E2 giống hệt trước khi tính tổng.

## 11. Ba chế độ chạy lại cần được cách ly

| Chế độ | Trạng thái khởi đầu | Điều phải giữ |
|---|---|---|
| Gửi lại nhật ký snapshot | Không tính lại cửa sổ | Danh tính và nội dung A, B, C; khóa và phiên bản ở sink |
| Phục hồi sau lỗi | Khôi phục từ trạng thái và vị trí nguồn nhất quán | Sổ ID, tổng cửa sổ, tiến độ, danh tính đầu ra và cơ chế commit tương ứng |
| Tái tính từ đầu | Trạng thái tính toán mới, đầu vào lịch sử được xác định | Quy tắc khử trùng, timestamp gốc, thế hệ xuất bản hoặc bảng đích được quản lý |

Không tua nguồn về đầu nhưng giữ watermark hiện tại ở 10:12:10 rồi gọi đó là phát lại ca gốc: các sự kiện có thể đều bị xem là quá muộn hoặc đã thấy. Cũng không giữ nguyên một sổ ID đầy đủ rồi khởi tạo lại tổng bằng 0 để tái tính; nó có thể loại sạch mọi giao dịch cần cộng.

Đối với phục hồi thật, phải dựa vào cơ chế khôi phục nhất quán của bộ máy và connector. Đối với một fixture tính tay hoặc bộ thử hàm sink, chỉ tuyên bố phạm vi đã thử: “không cộng lặp khi nhận lại snapshot”, chưa phải “toàn bộ pipeline đã chứng minh exactly-once”.

## 12. Ánh xạ sang Flink

Phần minh họa dùng API họ Flink 1.20.6. Nó chỉ cho thấy chỗ cần đặt thời gian cửa sổ, thời hạn giữ và đầu ra quá muộn; lớp phát snapshot và upsert theo phiên bản vẫn là phần ứng dụng phải viết.

~~~java
final OutputTag<Txn> tooLate =
    new OutputTag<Txn>("too-late") {};

SingleOutputStreamOperator<WindowTotal> totals =
    uniqueWithEventTime
        .keyBy(Txn::reportScope)
        .window(TumblingEventTimeWindows.of(Duration.ofMinutes(5)))
        .trigger(EventTimeTrigger.create())
        .allowedLateness(Duration.ofMinutes(2))
        .sideOutputLateData(tooLate)
        .aggregate(new AccumulatingSum(), new AddWindowKey());

DataStream<Txn> adjustments = totals.getSideOutput(tooLate);
~~~

uniqueWithEventTime là tên minh họa cho luồng đã giữ event_at làm timestamp phần tử, khử trùng trước phép cộng và đưa đúng watermark kiểm thử tới toán tử. Txn, WindowTotal, AccumulatingSum và AddWindowKey là các kiểu hoặc hàm do ứng dụng định nghĩa; AddWindowKey phải gắn giới hạn cửa sổ vào kết quả.

Flink hỗ trợ giữ trạng thái với allowed lateness, phát lại khi dữ liệu muộn hợp lệ đến và tách bản ghi bị loại qua sideOutputLateData. Các lần phát muộn là cập nhật của cùng cửa sổ. [Hướng dẫn cửa sổ Flink 1.20](https://nightlies.apache.org/flink/flink-docs-release-1.20/docs/dev/datastream/operators/windows/#late-elements-considerations).

Adapter của bài cần thỏa các điều kiện sau:

| Điểm cấu hình hoặc xử lý | Yêu cầu kiểm thử |
|---|---|
| Timestamp và nguồn điều khiển | Dùng event_at và đúng ba watermark của đề |
| Sổ event_id | Không mất khả năng nhận diện E2 ngay khi accumulator W0 bị dọn |
| Trigger | Lần phát chính theo watermark; phát lại với E4 hợp lệ; không phát sớm |
| Thời hạn | L=2 phút cho ca chính; Duration.ZERO cho ca đối chiếu |
| Accumulator | Phát 90 cho B, giữ nghĩa snapshot; không chỉ phát riêng 20 |
| Nhánh too-late | Ghi E5 một lần; với L=0 ghi E4 và E5 |
| Adapter totals | Gắn K, phiên bản và nội dung ổn định rồi thực hiện APPLY |

Không dùng phép cộng trên raw events để “tự” chống trùng. Cũng không lấy stream totals rồi gửi từng bản ra sink bằng thao tác cộng. Side output quá muộn phải chống lặp theo event_id trước khi áp dụng điều chỉnh.

Watermark của bài là marker do harness phát. Không thay bằng bộ sinh từ max(event_at) nếu muốn tái tạo đúng trace. Nguồn hoặc adapter kiểm thử phải chuyển marker tới toán tử theo đúng thứ tự; quan sát watermark thực sự tại toán tử nếu có khâu stateful nằm giữa.

Phép thử Flink tách ba lớp:

1. Kiểm tra cửa sổ và khâu nhận diện ID: snapshot logic A, B, C, E5 và ca L=0.
2. Kiểm tra adapter sink: chạy O1–O6 với snapshot đã biết.
3. Kiểm tra phục hồi tích hợp: nguồn có thể phát lại, checkpoint và connector đích đã được cấu hình; gây lỗi tại các điểm commit rồi đối chiếu.

Chỉ lớp 2 chưa chứng minh cả pipeline phục hồi đúng. Flink phân biệt exactly-once đối với trạng thái được quản lý và hiệu lực đầu cuối; đầu cuối còn đòi hỏi nguồn có thể replay cùng sink transactional hoặc idempotent. [Flink về phục hồi và đầu cuối](https://nightlies.apache.org/flink/flink-docs-release-1.20/docs/learn-flink/fault_tolerance/#exactly-once-end-to-end).

## 13. Ánh xạ sang Beam

Đoạn minh họa đối chiếu API Beam Python 2.61.0; chưa chạy trên runner. unique_event_time_kv là đầu vào cặp (report_key, amount) đã khử trùng, giữ timestamp từ event_at. Khâu này vẫn cần được thiết kế ngoài đoạn mã.

~~~python
import apache_beam as beam
from apache_beam.transforms.window import FixedWindows
from apache_beam.transforms.trigger import (
    AfterWatermark, AfterCount, AccumulationMode,
)

windowed = (
    unique_event_time_kv
    | "FixedRevenueWindows" >> beam.WindowInto(
        FixedWindows(300),
        trigger=AfterWatermark(late=AfterCount(1)),
        accumulation_mode=AccumulationMode.ACCUMULATING,
        allowed_lateness=120,
    )
    | "Accumulate" >> beam.CombinePerKey(sum)
)
~~~

AfterWatermark đặt điều kiện theo cuối cửa sổ; late=AfterCount(1) đặt lần phát muộn theo một phần tử. [API trigger Beam 2.61.0](https://beam.apache.org/releases/pydoc/2.61.0/apache_beam.transforms.trigger.html).

ACCUMULATING phù hợp với tổng 70 rồi 90. DISCARDING có thể tạo pane muộn chỉ chứa phần mới 20 và cần giao thức ghi delta khác. Beam có metadata cửa sổ và PaneInfo để quan sát các lần phát; không tự xem số pane là phiên bản bền vững qua mọi cách chạy lại. [Beam về pane và chế độ tích lũy](https://beam.apache.org/documentation/programming-guide/#window-accumulation-modes).

Adapter đầu ra của bài cần gắn start và end từ metadata cửa sổ. Nếu chỉ lấy report_key trong cặp sau CombinePerKey làm khóa ở hệ thống đích, W0 và W1 có thể ghi đè nhau.

DoFn cung cấp WindowParam và PaneInfoParam để đọc metadata. Trong bài, dùng chúng để ghi trace; trước khi chọn một trường làm phiên bản bền vững, phải kiểm tra SDK/runner và cách phục hồi đã chọn. [API DoFn Beam 2.61.0](https://beam.apache.org/releases/pydoc/2.61.0/apache_beam.transforms.core.html).

### Điều khiển thời gian và giữ phần bị loại

TestStream có add_elements, advance_watermark_to và advance_processing_time. Thêm phần tử với TimestampedValue từ event_at; tiến watermark bằng ba giá trị đã cho. Tiến processing time không tự thay thế một lệnh tiến watermark. API này được tài liệu đánh dấu dành cho kiểm thử nội bộ, nên cần cố định phiên bản môi trường. [TestStream Beam 2.61.0](https://beam.apache.org/releases/pydoc/2.61.0/apache_beam.testing.test_stream.html).

Đoạn WindowInto trên không xuất một nhánh chứa mọi sự kiện quá hạn. Vì vậy giữ nhật ký tiếp nhận và dấu vết watermark; với mỗi event_id mới, tính lại cửa sổ và điều kiện W > end+L tại vị trí nhận. Kết quả cần ghi bền vững là E5 khi L=120 giây, hoặc E4 và E5 khi L=0. Bản sao E2 không được biến thành điều chỉnh. Nếu chọn một cơ chế state/timer tùy biến để xuất nhánh này, cần chỉ rõ và thử nó như thành phần ứng dụng.

Beam có thể gọi lại user code khi retry. Không dùng thao tác tăng doanh thu có side effect mà thiếu nhận diện lặp; sink phải thực hiện điều kiện ghi đã nêu ở phần 7. [Beam về tính idempotent của user code](https://beam.apache.org/documentation/programming-guide/#idempotence).

Lần phát logic và lần vận chuyển vật lý có thể khác nhau do runner, bundling hoặc retry. Hợp đồng yêu cầu cập nhật ngay khi có sự kiện muộn hợp lệ, còn kiểm thử thực thi phải ghi độ trễ và số thông điệp quan sát riêng.

## 14. Đối chiếu Spark Structured Streaming

Phần đối chiếu dựa trên Spark 3.5.6. withWatermark tính tiến độ từ max event time quan sát được trừ delayThreshold; nó không đọc các dòng marker của fixture như lệnh điều khiển. [API withWatermark](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.withWatermark.html).

Trong ca này, max(event_at)=10:05:00. Đặt delay hai phút cho ứng viên 10:03:00, không tạo các mốc 10:05:10, 10:07:10 và 10:12:10. Vì thế phải có bộ xử lý tùy biến đọc control rows như tiến độ của mô hình tham chiếu nếu muốn so đúng hợp đồng.

Với tổng hợp cửa sổ có watermark, Append chờ kết quả được hoàn tất; Update xuất những hàng thay đổi theo các đợt xử lý. foreachBatch nhận dữ liệu và batchId, nhưng mặc định chỉ cung cấp bảo đảm ghi at-least-once; khả năng chống ghi lặp phụ thuộc cách triển khai. [Spark Structured Streaming 3.5.6](https://spark.apache.org/docs/3.5.6/structured-streaming-programming-guide.html#foreachbatch).

Để áp dụng thiết kế sink, bộ xử lý phải xuất snapshot mang K và phiên bản. Adapter foreachBatch sau đó gọi phép merge có điều kiện hoặc ghi nhật ký snapshot chuẩn hóa, không cộng cột total.

batchId có thể hỗ trợ chống ghi lặp cho cùng query với cơ chế commit phù hợp, nhưng không dùng một batchId trần làm danh tính chung cho mọi query hay lần tái tính. Dấu đã commit và tác động tới dữ liệu phải được liên kết đúng; một hàng ghi batchId độc lập chưa giải quyết được lỗi giữa hai lần ghi.

Không ép mọi micro-batch thành các nhãn A, B, C nếu pipeline Spark tiêu chuẩn đang có lịch phát khác. Hãy tách thử giao thức sink bằng fixture A, B, C khỏi thử thực tế API cửa sổ.

## 15. So sánh bản cuối và chi phí giữ trạng thái

Bảng sau là **đích của hợp đồng chung**, sau khi mỗi adapter đã thực hiện đúng watermark điều khiển, khử trùng, giữ trạng thái và thay snapshot. Chưa có công cụ nào được chạy trong bài.

| Bộ máy và điều kiện áp dụng | L=2 phút: W0 / W1 / tổng | L=0: W0 / W1 / tổng |
|---|---|---|
| Flink: nguồn kiểm thử phát đúng marker, cấu hình và adapter đã nêu | 90 / 50 / 140 | 70 / 50 / 120 |
| Beam: tiến độ kiểm thử đúng, trigger tích lũy, adapter và đối soát phần bị loại | 90 / 50 / 140 | 70 / 50 / 120 |
| Spark: bộ xử lý tùy biến triển khai control rows và hợp đồng trạng thái | 90 / 50 / 140 | 70 / 50 / 120 |
| Backfill tập sự kiện duy nhất | 100 / 50 / 150 | 100 / 50 / 150 |

Không lấy hàng Spark tùy biến để khẳng định aggregation chuẩn với cùng tham số hai phút sẽ có cùng lịch phát. Khi khảo sát API chuẩn, ghi cấu hình nguồn, batch, watermark quan sát, chế độ đầu ra và kết quả thực tế vào bảng khác.

### Ghi riêng lần phát logic và lần gửi lại

| Đại lượng | L=2 phút | L=0 |
|---|---:|---:|
| Lần phát đầu của các cửa sổ | 2 | 2 |
| Cập nhật logic do sự kiện muộn hợp lệ | 1 | 0 |
| Tổng snapshot nghiệp vụ yêu cầu | 3 | 2 |
| Cửa sổ hiện hành sau mốc cuối | 2 | 2 |
| Sự kiện mới quá hạn cần điều chỉnh | 1 | 2 |

Nếu O3 giao A, B, C hai lượt, có sáu lần giao thông điệp nhưng vẫn chỉ ba snapshot logic và hai hàng hiện hành. Không tăng “số lần cập nhật nghiệp vụ mới” chỉ vì transport retry. Nếu runner phát thông báo cuối rỗng hoặc lặp tổng không đổi, ghi riêng thay vì tạo doanh thu mới.

### Giữ trạng thái có nhiều loại chi phí

| Sau khi xử lý | Accumulator cửa sổ còn giữ, L=2 phút | Accumulator cửa sổ còn giữ, L=0 |
|---|---:|---:|
| W=10:05:10 | 2: W0, W1 | 1: W1 |
| W=10:07:10 | 1: W1 | 1: W1 |
| W=10:12:10 | 0 | 0 |

Sổ nhận diện ID, nhật ký snapshot và bảng hiện hành không tự biến mất khi số accumulator bằng 0. Với thiết kế thử này, sổ ID cần phủ cả thời gian phát lại đã cam kết; bảng hiện hành giữ hai cửa sổ để đọc báo cáo; adapter giữ đủ thông tin phiên bản và xung đột cho quy trình phục hồi.

Khi chạy thực nghiệm, ghi số byte trạng thái, số timer, dung lượng checkpoint, thời gian phục hồi, lượt ghi sink và dung lượng nhật ký. Không quy đổi bảng đếm accumulator này thành một con số byte tùy ý. Chi phí hai phút là thời gian giữ theo watermark, không mặc nhiên là đúng hai phút đồng hồ của máy chạy.

## 16. Phát lại điều chỉnh và xuất bản backfill

Với L=2 phút, E5 cần điều chỉnh 10; với L=0, E4 và E5 cần điều chỉnh 20+10. Danh sách điều chỉnh cần có event_id, cửa sổ gốc, amount, lý do, watermark tại thời điểm xét và trạng thái xử lý.

Thử nhánh điều chỉnh theo hai bước độc lập:

1. Giao cùng E5 nhiều lần tới nơi lưu điều chỉnh. Kỳ vọng một sự kiện điều chỉnh logic, có thể có nhiều bản ghi vận chuyển.
2. Gây lỗi sau khi đã áp dụng điều chỉnh nhưng chưa trả xác nhận. Retry không được làm khoản 10 có hiệu lực lần nữa.

Khóa lưu điều chỉnh và khóa xác nhận đã áp dụng phải có phạm vi nghiệp vụ rõ ràng. Nếu tổng cơ sở 90 được cộng E5 đúng một lần thì W0 đối soát thành 100. Nếu báo cáo cơ sở là 70 của L=0, phải bổ sung E4 và E5 để đạt 100. Hai chính sách là hai ca độc lập, không áp dụng cả hai danh sách lên cùng một kết quả.

Một cách xuất bản khác là backfill trực tiếp rồi thay snapshot W0 bằng 100 và W1 bằng 50 trong một thế hệ tính toán đã được quản lý. Khi đó:

- Không cộng thêm E5 lên W0=100 vì bản backfill đã chứa E5.
- Không để snapshot 90 của thế hệ luồng cũ ghi đè kết quả 100 sau khi backfill đã được chọn làm hiện hành.
- Nếu cần người đọc thấy cả hai cửa sổ cùng một lần tính, ghi vào vùng staging rồi xuất bản bằng cơ chế chuyển phiên bản bảng hoặc con trỏ báo cáo nhất quán.

Tính lặp an toàn từng hàng không tự bảo đảm việc người đọc thấy nhiều hàng cùng một thời điểm. Yêu cầu nhất quán cho cả báo cáo phải được xác định riêng khi chọn công nghệ lưu trữ và quy trình xuất bản.

## 17. Bằng chứng cần thu để kết luận phép thử

Mỗi ca thử nên để lại một trace đủ giải thích quyết định:

~~~text
test_case
input_position hoặc snapshot_log_position
event_id nếu là giao dịch
window_start, window_end
watermark_at_classification
generation, revision nếu là snapshot
decision = APPLIED | DUPLICATE | STALE | CONFLICT | TOO_LATE
total_before, total_after nếu là cập nhật báo cáo
commit_identity hoặc tham chiếu lần ghi
~~~

Không dùng trường total_before/after để đoán mọi nguyên nhân sau cùng; quyết định cần được gắn với ID và phiên bản ngay khi kiểm tra. Đồng thời kiểm tra cả danh sách cửa sổ lẫn số tiền, tránh trường hợp mất W0 nhưng chỉ nhìn thấy C=50 rồi kết luận pipeline đã “chốt xong”.

Một ca được xem là đạt trong phạm vi giao thức sink khi:

- Gửi lại nguyên snapshot không thay tổng và không tạo thêm cửa sổ hiện hành.
- Bản cũ không ghi đè bản mới; cùng phiên bản khác nội dung được ghi nhận là xung đột.
- W0 và W1 có khóa khác nhau; A và B có cùng khóa cửa sổ.
- Replay sự kiện không làm đổi event_at hoặc biến bản sao thành điều chỉnh mới.
- Số lần vận chuyển và số snapshot logic được báo cáo riêng.

Muốn kết luận phục hồi đầu cuối còn phải có bằng chứng từ nguồn, trạng thái và commit sink trong phép thử tích hợp. Tài liệu cấu hình hoặc một lần chạy không lỗi chưa thay thế được việc gây lỗi ở ranh giới ghi.

## 18. Câu hỏi tự kiểm tra

1. A và B nên có cùng khóa cửa sổ hay khác khóa? Revision nên đặt ở đâu nếu bảng đích là bảng hiện hành?
2. Tại sao chỉ dùng watermark làm phiên bản không phân biệt được A và B?
3. Sau chuỗi B, A, C, tổng 120 xuất hiện. Điều này có đủ chứng minh đã chạy L=0 không?
4. Gửi lại E2 sau khi W0 hết hạn có cần tạo điều chỉnh 40 không?
5. Tại sao một snapshot có tổng nhỏ hơn vẫn có thể là bản mới đúng?
6. Phát lại an toàn A, B, C có làm tổng 140 thành 150 không?

### Tự đối chiếu

1. Cùng K của W0; revision là giá trị so sánh để thay hàng hiện hành. Nếu lưu lịch sử, có thể đưa revision vào khóa lịch sử nhưng phải chọn bản mới nhất trước khi cộng báo cáo.
2. A và B cùng có thể quan sát W=10:05:10. E4 làm tổng tăng trong lúc watermark chưa đổi.
3. Không. Có thể là lỗi A cũ ghi đè B trong ca L=2 phút. Cần kiểm tra cấu hình, phiên bản và trace.
4. Không, nếu nó là bản E2 giống hệt đã biết. Khả năng nhận diện ID cần tồn tại qua vòng đời accumulator.
5. Nghiệp vụ sửa sai hoặc hoàn tiền có thể làm tổng giảm; thứ tự phiên bản quyết định bản hiện hành, không phải MAX(total).
6. Không. Replay snapshot giữ kết quả luồng 140. Muốn có 150 phải đối soát phần E5 hoặc backfill toàn bộ giao dịch duy nhất theo quy trình đã định.

Một khóa cửa sổ ổn định, snapshot có phiên bản và phép ghi nguyên tử giúp báo cáo chịu được cả gửi lặp lẫn bản cũ đến sau. Khi thử, hãy kiểm tra đồng thời dữ liệu đầu vào, danh tính đầu ra và kết quả hiện hành để biết chính xác lớp nào đã được bảo vệ.
