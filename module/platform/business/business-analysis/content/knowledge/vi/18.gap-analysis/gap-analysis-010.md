# Ưu tiên khoảng trống theo giá trị, mức cấp thiết và khả năng thực hiện

Một danh sách chênh lệch có thể chứa lỗi điều kiện đầu vào, thiếu dữ liệu, bước bàn giao chưa rõ và mong muốn có thêm báo cáo. Nếu chỉ chọn việc dễ nhất hoặc việc được nhắc nhiều nhất, nhóm có thể hoàn thành nhiều tính năng nhưng chưa giải quyết điểm ảnh hưởng lớn đến kết quả.

BA cần tạo một cách ưu tiên có căn cứ: phần nào bắt buộc phải đáp ứng, phần nào tạo giá trị, việc nào cần làm sớm và điều gì thực sự khả thi. Bài học sử dụng quy trình duyệt phiếu đề nghị chi để thực hành, với điểm số và nỗ lực giả định. Chúng minh họa cách lập luận, không phải quyết định triển khai của một doanh nghiệp.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt điều kiện bắt buộc với các cải tiến có thể so sánh bằng điểm.
- Đánh giá giá trị, mức cấp thiết và khả năng thực hiện bằng tiêu chí rõ.
- Tách mức ảnh hưởng, mức phổ biến và độ tin cậy bằng chứng.
- Tính điểm có trọng số và đọc giới hạn của kết quả.
- Xét phụ thuộc, gói công việc và giới hạn nguồn lực.
- Kiểm tra độ nhạy khi điểm hoặc trọng số thay đổi.
- Gắn quyết định ưu tiên với kết quả và cách đo sau thay đổi.

## 2. Ưu tiên là quyết định làm gì trước trong một bối cảnh

Ưu tiên không chỉ là sắp xếp từ cao xuống thấp. Nó cần trả lời:

- Kết quả nào đang cần đạt?
- Điều kiện nào không được phép bỏ qua?
- Nguồn lực và phạm vi quyết định là gì?
- Bằng chứng nào hỗ trợ từng khoảng trống?
- Công việc nào phụ thuộc công việc khác?
- Nếu trì hoãn, phần rủi ro nào còn tồn tại?
- Khi nào cần xem lại thứ tự?

Một việc có thể ảnh hưởng cao nhưng cần xác minh phạm vi trước khi chọn giải pháp. Một việc dễ thực hiện có thể không hỗ trợ kết quả đang cần. Một biểu đồ mới có thể phụ thuộc dữ liệu chưa được ghi nhận.

Vì vậy, điểm số là công cụ hỗ trợ thảo luận, không tự thay thế căn cứ nghiệp vụ hoặc trách nhiệm quyết định.

## 3. Bắt đầu bằng điều kiện bắt buộc

### 3.1. Quy tắc của tình huống duyệt chi

1. Kiểm tra số tiền trước: phải là số nguyên dương. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn hoặc thay giá trị để vượt kiểm tra.
2. Số tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước khi chọn cấp duyệt.
3. Phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng, gồm đúng ngưỡng: giám đốc duyệt.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Phân công đúng cấp chưa phải chấp thuận khoản chi. Dữ kiện không có SLA, danh mục chứng từ, ủy quyền hoặc chính sách tự duyệt.

Các điều kiện này không được bỏ chỉ vì chấm điểm thấp hơn một cải tiến giao diện. Nếu triển khai theo giai đoạn, phải nêu rõ phần chưa đáp ứng và kiểm soát tạm thời được thống nhất; không gọi toàn bộ phạm vi đã hoàn tất.

### 3.2. Phân loại trước khi chấm điểm

| Nhóm | Cách xử lý |
|---|---|
| Điều kiện đã xác định phải đáp ứng | Giữ trong phạm vi bắt buộc, phân tích trình tự và phụ thuộc |
| Cải tiến có thể lựa chọn mức/phạm vi | So sánh giá trị, cấp thiết, khả thi |
| Khoảng trống chưa đủ bằng chứng | Ưu tiên việc xác minh phù hợp trước khi quyết định giải pháp |
| Mong muốn chưa gắn kết quả | Làm rõ mục đích, người dùng và giá trị |
| Việc ngoài phạm vi | Ghi nhận để xem xét đúng nơi, không tự đưa vào kế hoạch |

Một quy tắc chưa được cung cấp không trở thành bắt buộc chỉ vì người có ảnh hưởng lớn đề nghị. Cần xác nhận với đúng vai trò có thẩm quyền.

## 4. Định nghĩa ba chiều ưu tiên

### 4.1. Giá trị

Giá trị là đóng góp dự kiến vào kết quả cần đạt, có thể qua:

- Đúng điều kiện và thẩm quyền.
- Giảm chuyển lại hoặc công sức sửa.
- Người dùng hiểu và hoàn thành công việc.
- Ra quyết định vận hành dựa trên dữ liệu đáng tin.
- Khả năng truy vết và xử lý bất thường.

Không chỉ tính giá trị bằng số lượng người dùng hoặc tiền. Cũng không tự quy đổi thời gian thành tiết kiệm tài chính khi chưa biết thời gian đó có thật sự được giải phóng và sử dụng ra sao.

Một phát biểu giá trị nên nối với cơ chế: “phản hồi bổ sung rõ hơn có thể giảm các lần gửi lại do không hiểu phần thiếu”, thay vì “cải tiến này có giá trị lớn”.

### 4.2. Mức cấp thiết

Mức cấp thiết phản ánh tác động của việc trì hoãn, không chỉ mức ảnh hưởng nếu sự kiện xảy ra.

Cần xem:

- Sai lệch đang tiếp tục phát sinh trong phạm vi nào?
- Có một thời điểm hoặc phụ thuộc đã được xác nhận không?
- Phơi lộ có tăng khi khối lượng tăng không?
- Có biện pháp tạm thời hiệu quả không?
- Trì hoãn có làm chặn công việc khác không?

Không tự tạo ngày hạn, SLA hoặc dự báo khối lượng để chấm cao. Nếu chỉ có mong muốn “càng sớm càng tốt”, cần ghi đó là ý kiến và tìm căn cứ.

### 4.3. Khả năng thực hiện

Khả năng thực hiện có thể xét:

| Yếu tố | Câu hỏi |
|---|---|
| Quy tắc và phạm vi | Đã đủ rõ để triển khai chưa? |
| Dữ liệu | Có nguồn, chất lượng và quyền khai thác cần thiết không? |
| Nguồn lực | Có người, năng lực và thời gian khả dụng không? |
| Phụ thuộc | Cần công việc hoặc xác nhận nào trước? |
| Kỹ thuật và vận hành | Có thể tích hợp, hướng dẫn và hỗ trợ theo phạm vi không? |
| Độ chắc của ước lượng | Nỗ lực còn biến động ở đâu? |

Khả thi không đồng nghĩa chỉ mất ít ngày công. Một việc ngắn nhưng phụ thuộc dữ liệu chưa rõ có thể khó cam kết hơn một việc dài hơn nhưng phạm vi ổn định.

Nếu dùng “khả thi cao” là tốt, phải giữ cùng chiều điểm. Không trộn điểm nỗ lực cao là khó vào công thức cộng điểm cao là ưu tiên mà không chuyển đổi hoặc giải thích.

## 5. Bằng chứng nền giả lập

Các nguồn sau độc lập về cách thu thập; không cộng số lần thử với số phiếu rồi tính một tỷ lệ chung.

| Nguồn | Quan sát |
|---|---|
| EV-01 | Ba thử nghiệm trên môi trường học tập cho thấy số 0, âm và thập phân có thể đi qua một đường nhận đầu vào |
| EV-02 | Một phiếu 20 triệu thiếu chứng từ đã được phân công giám đốc |
| EV-03 | Mẫu năm phiếu đủ điều kiện ở bảng dưới có sai cấp, phiếu chờ và mốc bắt đầu thiếu |
| EV-04 | Một phiếu phải bổ sung hai lượt; phản hồi đầu chỉ ghi “thiếu hồ sơ” |
| EV-05 | Một nhóm muốn có thêm báo cáo tổng hợp trực quan, chưa có bằng chứng nó thay đổi quyết định nào |

EV-04 gợi ý cần làm rõ chất lượng phản hồi, chưa tự chứng minh mọi lượt bổ sung đều do thông báo. EV-05 là đầu vào để thảo luận nhu cầu, chưa phải lợi ích đã được chứng minh.

### Mẫu EV-03

Chốt lúc 10:00, tính theo giờ lịch cùng ngày. Tất cả năm phiếu đều có số tiền nguyên dương và đủ chứng từ tại lần phân công đầu.

| Phiếu | Số tiền, đồng | Cấp đầu | Thông tin chờ |
|---|---:|---|---|
| P01 | 19.000.000 | Trưởng bộ phận | Phân công 09:00, bắt đầu 09:10 |
| P02 | 20.000.000 | Trưởng bộ phận | Phân công đầu 09:05, sửa giám đốc 09:15, bắt đầu 09:25 |
| P03 | 25.000.000 | Giám đốc | Phân công 09:10, bắt đầu 09:40 |
| P04 | 12.000.000 | Trưởng bộ phận | Phân công 09:20, chưa bắt đầu tại 10:00 |
| P05 | 21.000.000 | Giám đốc | Đã bắt đầu nhưng thiếu thời điểm |

P02 chưa có ai thực tế xem xét trước 09:25. Dữ liệu chưa có SLA hoặc toàn bộ thông tin nguồn lực, nên không kết luận chờ 40 phút là vi phạm một thời hạn cụ thể.

## 6. Danh mục khoảng trống và kết quả liên quan

| Mã | Khoảng trống | Kết quả cần hỗ trợ | Tình trạng ưu tiên |
|---|---|---|---|
| G1 | Chưa chặn đúng số tiền không nguyên dương trên đường đã thử | Đầu vào đáp ứng điều kiện | Điều kiện bắt buộc |
| G2 | Có thể chọn/phân công trước chứng từ đủ | Giữ thứ tự và tránh duyệt quá sớm | Điều kiện bắt buộc |
| G3 | Đúng 20 triệu có thể đi trưởng bộ phận | Đúng cấp lần đầu | Điều kiện bắt buộc |
| G4 | Thiếu dữ liệu/lịch sử cần để đo chờ và sai cấp ổn định | Đo được kết quả theo định nghĩa | Năng lực tối thiểu cho yêu cầu đo |
| G5 | Phản hồi bổ sung chưa đủ rõ trong ca đã quan sát | Giảm gửi lại do không hiểu việc cần làm | Cải tiến cần xác minh thêm phạm vi |
| G6 | Thiếu góc nhìn phiếu đang chờ và vai trò phải làm tiếp | Điều phối tồn đọng có căn cứ | Cải tiến sau khi có dữ liệu nền |
| G7 | Chưa có báo cáo trực quan mở rộng theo mong muốn | Hỗ trợ một số quyết định tổng hợp nếu được xác nhận | Nhu cầu cần làm rõ giá trị |

G1–G4 không bị loại vì một điểm số thấp hơn. Tuy vậy, vẫn cần chia việc và xác định trình tự triển khai đúng. G4 không có nghĩa phải xây toàn bộ hệ thống báo cáo; trước hết là đủ dữ liệu và cách tính tối thiểu.

G5 cần tiêu chí chứng từ được nghiệp vụ xác nhận. Không tự tạo danh mục bắt buộc để làm phản hồi chi tiết hơn.

G6 chỉ giúp nhìn và điều phối. Nó không trao quyền đổi cấp duyệt hoặc tự chấp thuận phiếu đang chờ.

## 7. Chấm điểm có trọng số cho phần cải tiến lựa chọn

### 7.1. Thang điểm minh họa

Bài dùng thang 1–5, điểm cao là thuận lợi hơn cho ưu tiên. Đây là quy ước thực hành, không phải một chuẩn bắt buộc.

| Điểm | Giá trị V | Cấp thiết U | Khả thi F |
|---:|---|---|---|
| 1 | Liên hệ với kết quả còn yếu | Chưa thấy tác động của việc chờ | Nhiều điều kiện chưa rõ hoặc chưa có nguồn lực |
| 3 | Có đóng góp cần thiết cho một nhóm kết quả | Có lý do làm sớm nhưng còn cần căn cứ | Có thể thực hiện với một số phụ thuộc |
| 5 | Đóng góp mạnh vào kết quả ưu tiên trong phạm vi | Việc trì hoãn có tác động đáng kể đã được làm rõ | Phạm vi, dữ liệu và nguồn lực đủ rõ trong điều kiện đánh giá |

Điểm 2 và 4 nằm giữa các mốc. Nên ghi lý do và nguồn, không chỉ số.

Nếu không đủ bằng chứng, có thể ghi chưa chấm hoặc khoảng điểm. Không gán 1 vì chưa biết: thiếu thông tin khác với giá trị thấp.

### 7.2. Trọng số và công thức

Đối với phần cải tiến sau nền tảng G1–G4, giả sử buổi thảo luận thực hành chọn:

```text
V: 50%
U: 30%
F: 20%

Điểm S = 0,5 × V + 0,3 × U + 0,2 × F
```

Trọng số cộng thành 100%. Chọn chúng theo mục tiêu ra quyết định và giải thích ý nghĩa; không điều chỉnh sau khi tính chỉ để phương án ưa thích lên đầu.

### 7.3. Điểm giả định cho G5–G7

| Khoảng trống | V | U | F | Điểm S |
|---|---:|---:|---:|---:|
| G5 — Phản hồi bổ sung | 5 | 3 | 4 | 4,2 |
| G6 — Góc nhìn hàng đợi và trách nhiệm | 4 | 5 | 3 | 4,1 |
| G7 — Báo cáo trực quan mở rộng | 3 | 2 | 5 | 3,1 |

Tính G5:

```text
S(G5) = 0,5 × 5 + 0,3 × 3 + 0,2 × 4
      = 2,5 + 0,9 + 0,8
      = 4,2
```

Các điểm là giả định để học phương pháp. Điểm U = 5 của G6 minh họa tình huống bên vận hành đang ưu tiên sớm khả năng nhận diện tồn đọng; nó không chứng minh P04 đã vi phạm SLA. Cần xác minh lý do cấp thiết trước quyết định thật.

Điểm F = 5 của G7 được đánh giá **sau khi dữ liệu nền G4 đã đủ và phạm vi báo cáo đã chốt**. Nếu điều kiện đó chưa có, không dùng điểm này để tuyên bố báo cáo hiện sẵn sàng triển khai.

Số 4,2 không chứng minh giá trị thật lớn hơn 4,1 một lượng chính xác. Điểm thứ bậc giúp cấu trúc thảo luận, chưa phải tiền, phần trăm lợi ích hoặc bằng chứng nhân quả.

## 8. Kiểm tra phụ thuộc trước khi chọn thứ tự

Một bản đồ phụ thuộc khái niệm:

```text
G1 + G2 + G3
  -> Điều kiện tối thiểu để chọn/phân công đúng

G4
  -> Dữ liệu chờ và sai cấp đáng tin
  -> G6: nhìn hàng đợi và trách nhiệm
  -> G7: báo cáo mở rộng

Tiêu chí chứng từ được xác nhận
  -> Nội dung phản hồi rõ của G5
```

Sơ đồ chữ này mô tả phụ thuộc triển khai, không phải BPMN.

Một số việc có thể thực hiện song song nếu không tranh chấp nguồn lực. Không suy thứ tự chỉ từ vị trí mã. Cũng không phải mọi chức năng G6 cần đợi toàn bộ G7 hoặc một kho dữ liệu lớn; cần xác định phần dữ liệu tối thiểu.

Các việc G1–G3 nên được xem xét như nhóm điều kiện liên quan. Chỉ sửa ngưỡng mà vẫn chọn cấp trước chứng từ không làm quy trình đạt toàn bộ. Chỉ chặn trên một màn hình cũng chưa chứng minh mọi đường nhận đã được bảo vệ.

Nếu chia giai đoạn, ghi phần bao phủ, phần còn lại, cách kiểm soát tạm thời và tiêu chí chuyển tiếp. Không bỏ điều kiện để khớp một kế hoạch nguồn lực.

## 9. Kiểm tra độ nhạy của kết quả

### 9.1. Thay đổi trọng số

Giả sử mục tiêu thử nghiệm chuyển sang ưu tiên mạnh hơn cho xử lý tồn đọng, với trọng số giả định mới:

```text
V: 20%
U: 60%
F: 20%
```

| Khoảng trống | Điểm theo 50/30/20 | Điểm theo 20/60/20 |
|---|---:|---:|
| G5 | 4,2 | 3,6 |
| G6 | 4,1 | 4,4 |
| G7 | 3,1 | 2,8 |

G6 vượt G5 khi trọng số cấp thiết tăng. Đây là thông tin cho thấy thứ tự phụ thuộc mục tiêu, không phải lý do tự chọn một bộ trọng số để tạo đáp án mong muốn.

Nếu các bên chưa thống nhất mục tiêu, cần giải quyết khác biệt đó thay vì chỉ tranh luận con số cuối.

### 9.2. Điểm khả thi còn biến động

Giữ trọng số 50/30/20, giả sử:

- F của G5 có thể từ 3 đến 4.
- F của G6 có thể từ 2 đến 4.
- V và U giữ như bảng thực hành.

Khi đó:

| Khoảng trống | Khoảng điểm S |
|---|---:|
| G5 | 4,0–4,2 |
| G6 | 3,9–4,3 |

Hai khoảng chồng lấn. Thứ tự 4,2 trên 4,1 chưa đủ chắc để coi là kết luận cuối. Có thể ưu tiên một việc xác minh ngắn về nguồn dữ liệu, phạm vi và nỗ lực của G6, hoặc làm rõ giá trị G5 trên thêm trường hợp.

Khoảng điểm không phải một phân bố xác suất. Nó chỉ biểu diễn các giả định đầu vào chưa chốt.

## 10. Xét giới hạn nguồn lực và gói công việc

Giả định sau khi đã dành nguồn lực cho nền tảng G1–G4, còn **10 ngày công** cho các cải tiến lựa chọn. Ước lượng giả lập sau bao gồm phần thực hiện và kiểm chứng trong phạm vi:

| Công việc | Ngày công giả định |
|---|---:|
| G5 | 6 |
| G6 | 7 |
| G7 | 2 |

G5 và G6 cần 13 ngày công, vượt mức 10. G5 + G7 cần 8; G6 + G7 cần 9.

Không cộng điểm số rồi gọi tổng đó là lợi ích tài chính của một gói. Cũng không nhất thiết thêm G7 chỉ để dùng hết nguồn lực còn lại nếu giá trị báo cáo chưa được xác nhận.

Với trọng số ban đầu và giả định đủ căn cứ, G5 có thể là việc làm trước. Nếu tính cấp thiết của G6 được xác nhận là trọng tâm, G6 có thể phù hợp hơn. Cả hai lựa chọn cần nêu phần trì hoãn, cách theo dõi và điều kiện xem lại.

Có thể chia một phạm vi tối thiểu hữu ích của G5 hoặc G6 nếu việc chia không làm mất kết quả cần đạt. Khi đó phải ước lượng và chấm lại phạm vi mới; không giữ nguyên điểm của toàn bộ chức năng rồi dùng chi phí của một phần.

Mức ngày công không tự chuyển thành ngày hoàn tất lịch. Cần xét số người, khả năng song song, lịch và phụ thuộc thực tế.

## 11. Ghi lại quyết định ưu tiên

Một bản ghi nên có:

| Nội dung | Mục đích |
|---|---|
| Phạm vi và mục tiêu | Biết đang ưu tiên cho kết quả nào |
| Danh mục bắt buộc | Không để điều kiện bị loại qua chấm điểm |
| Tiêu chí, trọng số và thang | Có thể tính lại và hiểu cùng nghĩa |
| Điểm, nguồn, giả định | Phân biệt bằng chứng và nhận định |
| Phụ thuộc và nguồn lực | Biết thứ tự nào thực hiện được |
| Việc được chọn/chưa chọn | Minh bạch đánh đổi |
| Rủi ro còn lại | Không coi trì hoãn là đã giải quyết |
| Người/vai trò quyết định | Xác nhận đúng trách nhiệm tổ chức |
| Điều kiện xem lại | Cập nhật khi khối lượng, dữ liệu hoặc mục tiêu đổi |

BA chuẩn bị phân tích và phương án. Vai trò có thẩm quyền của tổ chức quyết định ưu tiên, phạm vi và rủi ro được chấp nhận. Không mặc định người chấm điểm kỹ thuật có quyền đổi ngưỡng hoặc bỏ chứng từ.

Một quyết định tạm thời cần được nhận biết là tạm thời. Nếu không có điều kiện xem lại, việc trì hoãn có thể kéo dài mà không ai đánh giá phần rủi ro còn lại.

## 12. Gắn ưu tiên với cách đo sau thay đổi

### 12.1. Giữ định nghĩa chỉ số

Bài sử dụng:

```text
Chờ tại hàng đợi duyệt
  = Thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa vào hàng đợi

Tỷ lệ sai cấp
  = Phiếu đủ điều kiện sai ở lần phân công đầu
    / Phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ. Sửa cấp không xóa lỗi đầu. Phiếu chưa đủ điều kiện đã phân công là lỗi kiểm soát đầu vào riêng, không đưa vào mẫu số sai cấp. Mẫu số 0 thì chưa xác định.

Chưa bắt đầu thì báo tuổi hàng đợi, không gán chờ bằng 0. Đã bắt đầu nhưng thiếu mốc thì báo thiếu dữ liệu. Hoàn tất quyết định không thay mốc bắt đầu. Thời gian bổ sung trước hàng đợi cần đo riêng.

### 12.2. Kết quả từ EV-03

Trong năm phiếu đủ điều kiện đã phân công, P02 sai lần đầu:

```text
Tỷ lệ sai cấp = 1 / 5 × 100% = 20%
```

P01, P02, P03 có chờ 10, 20, 30 phút, trung bình **20 phút** trên ba phiếu. P04 có tuổi hàng đợi **40 phút** tại chốt. P05 đã bắt đầu nhưng thiếu mốc.

Không loại P05 khỏi mẫu số sai cấp vì thiếu một trường dùng cho chỉ số khác. Không đưa P04 và P05 vào trung bình chờ bằng giá trị 0.

### 12.3. Chỉ số theo nhóm cải tiến

| Công việc | Điều nên kiểm tra sau thay đổi |
|---|---|
| G1/G2 | Trường hợp không đủ điều kiện bị chọn/phân công; các ca biên và đường nhận dữ liệu |
| G3 | Sai cấp lần đầu, đặc biệt đúng ngưỡng; giữ điều kiện đầu vào |
| G4 | Độ đầy đủ và khả năng tính lại; phân biệt đang chờ với thiếu dữ liệu |
| G5 | Số phiếu phải bổ sung, số lượt từng phiếu, mức hiểu phản hồi; không bỏ kiểm tra |
| G6 | Người vận hành tìm đúng việc và nơi nhận; số lượng/tuổi tồn đọng theo cùng phạm vi |
| G7 | Báo cáo có phục vụ quyết định đã xác nhận và số liệu có tái hiện được không |

Một chức năng hoàn thành đúng đặc tả chưa đủ để tuyên bố giá trị vận hành đã đạt. Ngược lại, thời gian trung bình tốt lên chưa chứng minh mọi kiểm soát đều đúng. Cần giữ cả chất lượng, dữ liệu và trạng thái hồ sơ.

## 13. Thực hành

Phần này chỉ chứa đề bài. Hãy tự hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Phân loại trước chấm điểm

Dùng G1–G7:

1. Chỉ ra phần bắt buộc hoặc tối thiểu cho yêu cầu đo.
2. Nêu phần có thể so sánh bằng điểm trong mô hình bài học.
3. Ghi một câu hỏi cần xác minh cho G5 và G7.
4. Giải thích vì sao không chọn báo cáo trước kiểm tra đầu vào chỉ vì báo cáo dễ.
5. Nêu phụ thuộc của G6/G7 và ý nghĩa của điểm khả thi có điều kiện.

### Bài 2. Tính điểm và độ nhạy

Dùng V, U, F đã cho:

1. Tính S theo 50/30/20.
2. Tính theo 20/60/20.
3. Nêu thứ tự trong mỗi trường hợp.
4. Tính khoảng điểm của G5 và G6 khi F biến động như mục 9.2.
5. Đề xuất bằng chứng cần thêm trước khi dùng chênh lệch 0,1 điểm để quyết định.

### Bài 3. Chọn phạm vi trong 10 ngày công

Giả định nguồn lực này chỉ dành cho phần cải tiến sau G1–G4.

Yêu cầu:

1. Liệt kê các gói G5/G6/G7 không vượt mức.
2. Đề xuất một gói hoặc việc làm trước theo trọng số ban đầu và nêu điều kiện.
3. Nêu khi nào G6 nên được chọn trước.
4. Giải thích vì sao không cần dùng hết 10 ngày công.
5. Nếu chia nhỏ G6, cần cập nhật những thông tin nào?

### Bài 4. Đọc chỉ số và phản biện ưu tiên

Dùng EV-03:

1. Tính sai cấp, chờ trung bình và tuổi hàng đợi.
2. Giải thích việc thiếu mốc của P05 ảnh hưởng đến ưu tiên G4 thế nào.
3. Đánh giá câu: “P04 chờ 40 phút nên phải tự chuyển sang giám đốc.”
4. Đánh giá câu: “G7 điểm thấp nên không bao giờ cần làm.”
5. Đánh giá câu: “G3 sửa xong thì toàn bộ chênh lệch duyệt chi đã được khép.”

## 14. Tự đối chiếu

### Đối chiếu Bài 1

G1–G3 gắn trực tiếp các điều kiện bắt buộc. G4 là năng lực tối thiểu để đo theo định nghĩa đã chọn, không nhất thiết là một hệ thống báo cáo đầy đủ.

G5–G7 được dùng để chấm điểm phần cải tiến lựa chọn trong bài. Trước quyết định thật, cần xác minh phạm vi và lợi ích, đặc biệt G7 chưa có bằng chứng về quyết định sử dụng.

G5 cần làm rõ phần phản hồi gây hiểu sai và tiêu chí chứng từ được xác nhận. G7 cần làm rõ người dùng báo cáo, quyết định nào thay đổi và thông tin tối thiểu.

Dễ làm không cho phép bỏ điều kiện đầu vào. G6/G7 phụ thuộc dữ liệu có nghĩa và đủ dùng của G4. Điểm F của G7 trong bảng chỉ có hiệu lực sau điều kiện này.

### Đối chiếu Bài 2

| Khoảng trống | S theo 50/30/20 | S theo 20/60/20 |
|---|---:|---:|
| G5 | 4,2 | 3,6 |
| G6 | 4,1 | 4,4 |
| G7 | 3,1 | 2,8 |

Thứ tự ban đầu: G5, G6, G7. Khi trọng số cấp thiết tăng: G6, G5, G7.

Theo khoảng F:

```text
G5 thấp: 0,5×5 + 0,3×3 + 0,2×3 = 4,0
G5 cao: 0,5×5 + 0,3×3 + 0,2×4 = 4,2

G6 thấp: 0,5×4 + 0,3×5 + 0,2×2 = 3,9
G6 cao: 0,5×4 + 0,3×5 + 0,2×4 = 4,3
```

Hai khoảng chồng lấn, nên cần thêm căn cứ về dữ liệu, nỗ lực, mức cấp thiết và giá trị. Một việc xác minh có phạm vi rõ có thể giúp ra quyết định tốt hơn việc tranh luận chữ số cuối.

Không tự thay trọng số để bảo vệ lựa chọn đã thích. Nếu mục tiêu thay đổi, ghi lý do và tính lại minh bạch.

### Đối chiếu Bài 3

Các gói không vượt 10 gồm từng việc riêng, G5 + G7 = 8 và G6 + G7 = 9. G5 + G6 = 13 và cả ba = 15 đều vượt.

Theo trọng số ban đầu, có thể đề xuất G5 trước, với điều kiện đã xác minh phần phản hồi và tiêu chí cần dùng. Chỉ thêm G7 khi giá trị và dữ liệu đủ rõ; không phải vì còn 4 ngày công.

G6 nên được xem trước nếu căn cứ cấp thiết về điều phối được xác nhận và mục tiêu quyết định ưu tiên hướng đó, hoặc dữ liệu mới làm thay đổi đánh giá.

Không cần dùng hết nguồn lực bằng công việc chưa chứng minh giá trị. Có thể dùng phần còn lại để kiểm chứng, làm rõ hoặc giữ cho phụ thuộc cần thiết theo kế hoạch được thống nhất.

Nếu chia nhỏ G6, phải nêu kết quả của phần nhỏ, dữ liệu, phụ thuộc, nỗ lực, tiêu chí nghiệm thu, giá trị và điểm mới. Không dùng điểm toàn bộ G6 với nỗ lực của một phần.

### Đối chiếu Bài 4

Tỷ lệ sai cấp là **20%** trên năm phiếu đủ điều kiện đã phân công. Chờ trung bình là **20 phút** trên P01–P03 có đủ mốc. P04 đang chờ **40 phút** tại chốt. P05 đã bắt đầu nhưng thiếu mốc, không tính chờ bằng 0.

P05 cho thấy G4 ảnh hưởng đến độ tin cậy đo. Cần ghi nguồn và cách bổ sung, đồng thời báo riêng phần thiếu; chưa biết chờ thật của P05 nên không tự điền.

P04 chưa có SLA hoặc quyền chuyển cấp được cung cấp. Việc nhìn thấy chờ không tự cho phép giám đốc duyệt thay phiếu 12 triệu vốn thuộc trưởng bộ phận.

G7 điểm thấp trong bộ tiêu chí và thời điểm hiện tại, không phải kết luận không bao giờ có giá trị. Khi mục tiêu, nhu cầu hoặc dữ liệu đổi, cần xem lại.

G3 chỉ sửa ngưỡng tương ứng. G1, G2, G4 và các phần khác vẫn cần được đánh giá theo phạm vi. Không dùng một ca đúng ngưỡng để khép toàn bộ quy trình.

## 15. Duy trì ưu tiên như một quyết định có bằng chứng

Sau mỗi bước xác minh hoặc triển khai, cập nhật bằng chứng, phụ thuộc, nỗ lực và rủi ro còn lại. Giữ lịch sử lý do đổi thứ tự để người khác hiểu quyết định đã dựa trên điều kiện nào.

Một danh sách ưu tiên hữu ích cho biết phần bắt buộc phải giữ, lựa chọn đang phục vụ kết quả nào, giới hạn nguồn lực và cách biết thay đổi có giá trị. Nhờ đó, nhóm tập trung vào việc cần thiết và thực hiện được, đồng thời nhìn rõ những khoảng trống chưa được giải quyết.
