# Lượng hóa lợi ích với giả định, đường cơ sở và nguồn dữ liệu

## 1. Một con số lợi ích phải trả lời được những câu hỏi nào?

Một đề xuất cải tiến luồng duyệt ghi “giảm 50% thời gian, tiết kiệm hàng trăm giờ mỗi năm”. Con số có vẻ hấp dẫn, nhưng người quyết định vẫn cần biết: giảm khoảng thời gian nào, đo trên những phiếu nào, so với cách làm nào và ai thực sự có thêm thời gian để làm việc khác?

Lượng hóa lợi ích là xây dựng một chuỗi có thể kiểm tra từ thay đổi dự kiến đến kết quả vận hành và giá trị. Chuỗi đó cần đường cơ sở, định nghĩa chỉ số, nguồn dữ liệu, công thức, giả định và người chịu trách nhiệm xác nhận. Phép nhân đúng chưa đủ nếu dữ liệu đầu vào sai nghĩa hoặc không đại diện cho phạm vi cần quyết định.

Trong Business Analysis, BA phối hợp với chủ quy trình, người quản lý nguồn lực và chủ dữ liệu để làm rõ chuỗi này. Những kết quả có thể được dùng trong luận chứng kinh doanh, đặc tả dữ liệu, tiêu chí nghiệm thu và đánh giá giá trị sau thay đổi. BA không tự thay giả định bằng sự thật, hoặc tự cam kết giảm ngân sách khi chưa có quyết định thực hiện tương ứng.

Sau bài học, người học có thể:

- Xây dựng đường cơ sở gắn với phạm vi, tập đối tượng và thời điểm chốt.
- Phân biệt quan sát, giả định, mục tiêu, dự báo và lợi ích đã hiện thực hóa.
- Truy vết một con số lợi ích đến dữ liệu nguồn và phép biến đổi.
- Định lượng thời gian chờ, sai cấp và năng lực thao tác đúng đơn vị.
- Điều chỉnh dự báo theo phạm vi bao phủ, mức áp dụng và khả năng sử dụng năng lực.
- Viết kết luận có giới hạn và lập kế hoạch đo kiểm sau thay đổi.

**Phạm vi bài:** dùng quy trình duyệt phiếu chi phí. Tất cả nhật ký, kỳ đo, khối lượng, đơn giá và tài liệu nguồn minh họa đều là dữ liệu giả lập cho học tập, không phải dữ liệu thu thập từ một doanh nghiệp. Bộ nhật ký nhỏ và mô hình dự báo năm được đánh dấu riêng; không dùng kết quả của bộ nhỏ làm đường cơ sở cho mô hình năm. Các ca hoàn tiền, CRM, nhà cung cấp và giao hàng là những tình huống độc lập, không được cộng vào bài này.

## 2. Đường cơ sở là một kết quả đo có ngữ cảnh

Đường cơ sở là mô tả kết quả của một trạng thái hoặc cách làm tham chiếu trong một phạm vi đã xác định. Nó không chỉ là một số trung bình.

Một đường cơ sở cần có:

| Thành phần | Ví dụ thông tin phải ghi |
|---|---|
| Cách làm tham chiếu | Quy trình nào, phiên bản quy tắc và tổ chức trách nhiệm nào |
| Đối tượng | Phiếu chi phí, mã phiếu duy nhất, loại phiếu và đơn vị tham gia |
| Khoảng nhận đối tượng | Phiếu được gửi trong khoảng nào; đầu mút có được tính không |
| Mốc chốt quan sát | Đến khi nào ghi nhận bắt đầu, hoàn tất hoặc còn chờ |
| Chỉ số | Định nghĩa, đơn vị, tử số, mẫu số và sự kiện thời gian |
| Nguồn và xử lý dữ liệu | Nguồn gốc, khóa liên kết, cách loại bản gửi lặp hoặc xử lý thiếu |
| Điều kiện vận hành | Khối lượng, mức phức tạp, người xử lý, ngày làm việc và thay đổi đồng thời |
| Giới hạn | Mẫu nhỏ, dữ liệu thiếu, trường hợp chưa quan sát hoặc không đại diện |

Số “20 phút” không đủ làm đường cơ sở nếu chưa biết đó là từ lúc gửi đến hoàn tất hay từ giao hàng chờ đến bắt đầu. Số “4% sai cấp” cũng chưa đủ nếu chưa biết mẫu số gồm tất cả phiếu gửi hay chỉ phiếu đủ điều kiện đã được giao.

Cần phân biệt **đường cơ sở quan sát** với **phương án nền dùng dự báo**. Dữ liệu quá khứ có thể cho biết cách làm cũ đã hoạt động ra sao. Dự báo năm tới còn cần giả định về khối lượng, nhân sự, chính sách và thay đổi đã có trong kế hoạch. Không mặc nhiên coi năm tới giống hệt kỳ vừa đo.

Nếu không có đường cơ sở đáng tin, có thể lập một khoảng giả định để khám phá khả năng và lên kế hoạch đo. Phải ghi rõ mức chưa chắc chắn; không gắn nhãn “đã đo” cho một con số do nhóm ước lượng.

## 3. Giữ riêng năm trạng thái của thông tin

| Trạng thái | Ví dụ | Điều được phép kết luận |
|---|---|---|
| Quan sát | Nhật ký trong phạm vi đã chốt ghi số lần giao sai cấp | Mô tả kết quả của đúng tập quan sát |
| Giả định | Khối lượng năm tới bằng bốn lần khối lượng quý nền | Dùng để tính kịch bản, cần kiểm chứng điều kiện áp dụng |
| Mục tiêu | Muốn giảm tỷ lệ sai cấp của nhóm áp dụng xuống 1% | Kết quả muốn đạt; chưa là kết quả đã xảy ra |
| Dự báo | Dưới các giả định, mô hình cho mức giảm kỳ vọng | Kết quả tính toán có điều kiện |
| Hiện thực hóa | Khoản chi đã thực sự ngừng hoặc năng lực đã được sử dụng có bằng chứng | Xác nhận kết quả thực tế trong kỳ và phạm vi được ghi |

Một giá trị từ buổi trao đổi có thể là ý kiến chuyên môn, không phải dữ liệu đo. Một phép thử đi qua đúng quy tắc có thể chứng minh hành vi trong bộ thử, chưa chứng minh lợi ích trên khối lượng năm. Một mục tiêu được người quản lý đồng ý vẫn là mục tiêu cho đến khi có kết quả quan sát.

Nên ghi trạng thái ngay cạnh số liệu. Nếu dùng màu hoặc ký hiệu trong bảng tính, vẫn cần nhãn bằng chữ để người đọc bản xuất hiểu được.

Khi dự báo thay đổi sau một phép đo mới, giữ phiên bản cũ, nguồn mới và lý do cập nhật. Sự thay đổi có thể là tiến bộ trong hiểu biết, không nhất thiết là lỗi. Điều quan trọng là không viết lại lịch sử như thể giả định ban đầu luôn là số đo đã biết.

## 4. Đi từ nhu cầu đến công thức lợi ích

Một chuỗi phân tích có thể là:

**Kiểm tra đầu vào và phân cấp đúng → ít phiếu phải sửa phân công → giảm công việc xử lý lại → giải phóng năng lực → tạo giá trị khi năng lực được sử dụng hoặc một khoản chi được thay đổi.**

Mỗi mũi nối là một giả thuyết cần có căn cứ. Ít sai cấp không tự cho biết tiết kiệm bao nhiêu phút. Ít phút thao tác không tự làm lương giảm. Phải xác định nơi chuyển từ kết quả vận hành sang lợi ích tài chính hoặc phi tài chính.

Một bản mô tả lợi ích nên trả lời:

1. Ai được hưởng và ai phải thay đổi cách làm?
2. Chỉ số nào sẽ thay đổi, theo hướng nào?
3. Đường cơ sở và mục tiêu lấy từ đâu?
4. Công thức dùng đơn vị nào và kỳ nào?
5. Điều kiện nào làm dự báo thành hiện thực?
6. Ai chịu trách nhiệm xác nhận kết quả?

Một công thức năng lực thường dùng trong bài:

**Giờ thao tác giải phóng = số trường hợp chịu tác động × số phút thao tác giảm mỗi trường hợp / 60.**

“Chịu tác động” phải được xác định, không nhất thiết là toàn bộ phiếu. Chỉ các trường hợp nằm trong phạm vi và thực sự sử dụng cách làm mới mới có thể nhận mức giảm phút dự kiến.

Một công thức cải thiện chất lượng:

**Số lỗi dự kiến giảm = số trường hợp chịu tác động × (tỷ lệ lỗi nền − tỷ lệ lỗi dự kiến của nhóm áp dụng).**

Nếu tỷ lệ của hai nhóm dùng mẫu số khác nhau, phép trừ không còn cùng cơ sở. Cũng không nhân số lỗi giảm với toàn bộ giá trị của phiếu để tuyên bố tiền tránh mất khi chưa có mô hình thiệt hại.

## 5. Xây dựng hồ sơ nguồn dữ liệu

Không cần một hệ thống dữ liệu lớn mới quản lý được nguồn. Một bảng nguồn gọn có thể đủ để kiểm tra lại con số.

| Trường hồ sơ nguồn | Nội dung |
|---|---|
| Mã nguồn | Mã dùng để dẫn trong chỉ số và mô hình |
| Chủ dữ liệu | Vai trò xác nhận ý nghĩa và phạm vi |
| Loại nguồn | Nhật ký sự kiện, dữ liệu giao dịch, quan sát thao tác, hóa đơn, kế hoạch hoặc ý kiến |
| Kỳ và mốc trích xuất | Tập dữ liệu phản ánh khoảng nào, chốt lúc nào |
| Khóa và sự kiện | Mã phiếu, mã sự kiện, thứ tự, mốc thời gian có ý nghĩa gì |
| Mức đầy đủ | Có đủ đơn vị, kênh, trạng thái và trường cần dùng không |
| Xử lý | Cách liên kết, loại bản lặp, giữ lịch sử và xử lý thiếu |
| Hiện vật | Bản dữ liệu, biên bản quan sát hoặc tài liệu có thể truy lại |
| Giới hạn | Phần không quan sát, sai số, mẫu không đại diện hoặc giả định chưa xác nhận |

Các nguồn có vai trò khác nhau:

- Nhật ký giao và bắt đầu phù hợp để tính chờ nếu sự kiện được ghi đúng.
- Quan sát người làm việc hoặc dữ liệu thao tác phù hợp để ước lượng công sức thực tế.
- Bảng lương hoặc đơn giá nội bộ có thể phục vụ quy đổi chi phí nhưng chưa chứng minh khoản tiền sẽ giảm.
- Hóa đơn và quyết định ngừng dịch vụ có thể chứng minh khoản chi đã tránh theo kỳ.
- Một buổi trình diễn hoặc kế hoạch triển khai giúp hình thành giả thuyết, chưa tạo số đo lợi ích vận hành năm.

Khi hai nguồn không khớp, phải ghi chênh lệch và xác định nguồn có thẩm quyền cho từng dữ kiện. Không tự chọn nguồn có kết quả đẹp hơn. Nếu thời điểm giao trên màn hình bị cập nhật sau sửa cấp nhưng nhật ký vẫn có lần giao đầu, phải xác định đúng mốc theo định nghĩa chỉ số.

## 6. Chuẩn hóa dữ liệu trước khi tính

Một quy trình xử lý có thể gồm:

1. Chốt tập đối tượng theo thời điểm gửi và mã phiếu duy nhất.
2. Giữ dữ liệu nguồn và lịch sử; tạo phần dữ liệu phân tích có mô tả biến đổi.
3. Xác định trạng thái đủ điều kiện tại lần giao đầu đang đánh giá.
4. Lấy cấp giao lần đầu và các thay đổi sau đó theo sự kiện, không chỉ cấp hiện tại.
5. Xác định sự kiện bắt đầu thực tế, chưa bắt đầu hoặc thiếu dữ liệu.
6. Kiểm tra mốc thời gian bất hợp lý, bản ghi lặp và liên kết không khớp.
7. Tính chỉ số trên đúng tập, kèm số bị loại và lý do.
8. Đối chiếu một số trường hợp từ nguồn đến báo cáo và lưu kết quả.

Không cộng nhiều bản gửi của cùng một phiếu như các phiếu mới khi chỉ số tính theo mã phiếu. Cũng không xóa lịch sử giao sai sau khi đã sửa. Cách nhận diện bản lặp phải dựa trên khóa và ý nghĩa dữ liệu, không chỉ thấy hai dòng giống một vài cột.

Nếu thời điểm bắt đầu sớm hơn thời điểm giao theo mô hình sự kiện đang dùng, cần điều tra: dữ liệu sai, đồng hồ khác nhau hay định nghĩa sự kiện chưa đúng? Không lấy trị tuyệt đối hoặc tự đổi mốc để tạo một số phút dương.

Không loại mọi phiếu có thời gian chờ dài chỉ vì chúng làm trung bình xấu. Nếu loại dữ liệu ngoài phạm vi, cần tiêu chí xác định trước và số lượng rõ. Nếu một giá trị dài là đúng thực tế, nó là thông tin về vận hành, không tự là lỗi dữ liệu.

Dùng SQL để đối chiếu có thể giúp kiểm tra mã phiếu, lịch sử và mẫu số khi đã có lược đồ thật. Bài không cung cấp lược đồ hệ thống, nên không tuyên bố đã chạy truy vấn thực tế. Một truy vấn đúng cú pháp cũng không tạo ra sự kiện bắt đầu vốn chưa được ghi nhận.

## 7. Quy tắc nghiệp vụ và định nghĩa số đo của ca duyệt

### 7.1. Kiểm tra trước khi phân cấp

Dùng đúng thứ tự:

1. Số tiền phải là **số nguyên dương**. Số 0, số âm hoặc có phần thập phân không hợp lệ. Không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn hoặc tạo cấp duyệt**.
3. Chỉ với phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc.

Chọn cấp hoặc giao hàng chờ chưa có nghĩa người có thẩm quyền đã phê duyệt. Bắt đầu xử lý cũng chưa có nghĩa đã hoàn tất.

Phải giữ quy tắc này trong mô hình quy trình và bảng quyết định. Ví dụ, một sơ đồ chỉ cho thấy nhánh “trả lại” nhưng đặt sau “chọn cấp” không đáp ứng thứ tự, dù trạng thái cuối là trả lại.

### 7.2. Tỷ lệ sai cấp

**Tỷ lệ sai cấp = số phiếu đủ điều kiện bị giao sai cấp ở lần giao đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Đủ điều kiện nghĩa là số tiền nguyên dương và đủ chứng từ. Mỗi mã phiếu chỉ tính một lần trong mẫu số. Sửa sang đúng cấp sau đó không xóa lỗi lần đầu.

Phiếu không hợp lệ hoặc thiếu chứng từ mà vẫn bị giao là **lỗi kiểm soát đầu vào**, báo riêng, không đưa vào mẫu số tỷ lệ sai cấp này. Mẫu số bằng 0 thì tỷ lệ chưa xác định, không báo 0%.

### 7.3. Thời gian chờ và tuổi hàng chờ

**Chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao vào hàng duyệt lần đầu.**

Nếu sửa cấp, vẫn giữ mốc giao đầu để không xóa phần chờ do sai phân công. Có thể đo thêm từng chặng nhưng phải nêu đó là chỉ số khác. Không lấy mốc hoàn tất thay mốc bắt đầu.

**Tuổi hàng chờ của phiếu chưa bắt đầu = mốc chốt − thời điểm giao vào hàng duyệt lần đầu.**

Phiếu được xác nhận đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu, khác với chưa bắt đầu. Không gán cả hai trường hợp bằng 0. Thời gian lập phiếu hoặc bổ sung chứng từ trước khi đủ điều kiện giao hàng chờ cần đo riêng nếu đánh giá toàn trình.

Thời gian thao tác thực tế của người làm việc là chỉ số khác. Giảm chờ của hồ sơ không tự giải phóng cùng số phút lao động.

## 8. Bộ nhật ký nhỏ để kiểm tra đường cơ sở

Bộ **MINI** chỉ dùng giải thích phép đo và giới hạn so sánh. Không dùng nó làm nguồn tỷ lệ hoặc khối lượng năm ở mô hình PLAN phía sau.

Hai kỳ giả lập B0 và P1 thuộc hai ngày độc lập, cùng cách đọc giờ địa phương. Mỗi kỳ lấy sáu mã phiếu duy nhất gửi trong **[08:00, 09:00)**, nghĩa là nhận từ 08:00 và trước 09:00; chốt quan sát lúc **10:00** cùng ngày. Tính phút lịch, không loại giờ nghỉ. Các thời điểm trong bảng là dữ kiện giả lập, không phải nhật ký vận hành thật.

### 8.1. Kỳ B0 — cách làm nền giả lập

| Phiếu | Gửi | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao lần đầu | Bắt đầu | Kết quả tại 10:00 |
|---|---|---:|---|---|---|---|---|
| B01 | 08:00 | 12.000.000 | Đủ | Trưởng bộ phận | 08:10 | 08:30 | Hoàn tất 08:45 |
| B02 | 08:05 | 20.000.000 | Đủ | Trưởng bộ phận | 08:15 | 08:55 | Sửa sang giám đốc 08:35; hoàn tất 09:10 |
| B03 | 08:10 | 25.000.000 | Đủ | Giám đốc | 08:20 | 09:00 | Hoàn tất 09:25 |
| B04 | 08:20 | 18.000.000 | Đủ | Trưởng bộ phận | 08:30 | — | Chưa bắt đầu |
| B05 | 08:30 | 12.000.000 | Thiếu | Trưởng bộ phận | 08:40 | — | Bị giao khi thiếu chứng từ; trả lại 09:10 |
| B06 | 08:40 | 0 | Thiếu | — | — | — | Dừng để sửa số tiền; chưa kiểm tra tiếp hoặc giao cấp |

Kết quả B0:

- B01–B04 là bốn phiếu đủ điều kiện đã giao. B02 sai cấp ở lần đầu, nên tỷ lệ sai cấp = **1/4 = 25%**.
- B01 chờ 20 phút, B02 chờ 40 phút, B03 chờ 40 phút. Trung bình của ba phiếu đủ điều kiện có đủ mốc bắt đầu là **100/3 ≈ 33,33 phút**.
- Có một phiếu đủ điều kiện chưa bắt đầu là B04, tuổi hàng chờ **90 phút** tại 10:00.
- Không có phiếu đủ điều kiện được xác nhận đã bắt đầu nhưng thiếu mốc trong bộ này.
- B05 là một lỗi kiểm soát đầu vào, không thuộc mẫu số sai cấp hoặc nhóm chờ đủ điều kiện. B06 chưa hợp lệ và chưa được giao.
- Ba phiếu hoàn tất trên toàn bộ sáu phiếu gửi của cohort: **3/6 = 50%**. Đây là một chỉ số riêng, không cùng mẫu số với sai cấp.

### 8.2. Kỳ P1 — quan sát minh họa sau thay đổi

| Phiếu | Gửi | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao lần đầu | Bắt đầu | Kết quả tại 10:00 |
|---|---|---:|---|---|---|---|---|
| P01 | 08:00 | 12.000.000 | Đủ | Trưởng bộ phận | 08:10 | 08:20 | Hoàn tất 08:40 |
| P02 | 08:05 | 20.000.000 | Đủ | Giám đốc | 08:15 | 08:35 | Hoàn tất 08:55 |
| P03 | 08:10 | 25.000.000 | Đủ | Giám đốc | 08:20 | 08:40 | Hoàn tất 09:05 |
| P04 | 08:20 | 18.000.000 | Đủ | Trưởng bộ phận | 08:25 | — | Chưa bắt đầu |
| P05 | 08:30 | 12.000.000 | Thiếu | — | — | — | Trả lại bổ sung trước chọn cấp |
| P06 | 08:40 | 0 | Thiếu | — | — | — | Dừng để sửa số tiền; chưa kiểm tra tiếp hoặc giao cấp |

Kết quả P1:

- Bốn phiếu đủ điều kiện đã giao, không sai cấp lần đầu: **0/4 = 0%** trong mẫu này.
- Ba phiếu bắt đầu có chờ 10, 20, 20 phút; trung bình **50/3 ≈ 16,67 phút**.
- Một phiếu đủ điều kiện chưa bắt đầu là P04; tuổi hàng chờ **95 phút**.
- Không có phiếu đã bắt đầu nhưng thiếu mốc trong bộ này; không có lỗi giao phiếu chưa đủ điều kiện.
- Hoàn tất trên cohort gửi vẫn là **3/6 = 50%**.

Đây là một ví dụ số sau thay đổi được giả lập, không phải tuyên bố đã chạy một pilot thật.

## 9. Đọc chênh lệch mà không suy rộng quá mức

| Chỉ số MINI | B0 | P1 | Điều có thể mô tả |
|---|---:|---:|---|
| Sai cấp lần đầu | 1/4 = 25% | 0/4 = 0% | Giảm 25 điểm phần trăm trong hai mẫu nhỏ |
| Chờ trung bình của nhóm đã bắt đầu có đủ mốc | 100/3 phút | 50/3 phút | Giảm 50% theo phép tính trên đúng hai nhóm ba phiếu |
| Số đủ điều kiện chưa bắt đầu | 1 | 1 | Số lượng không đổi |
| Tuổi của phiếu đủ điều kiện chưa bắt đầu | 90 phút | 95 phút | Tăng 5 phút, không cho thấy mọi khía cạnh đều tốt lên |
| Hoàn tất trong cohort gửi tại mốc chốt | 3/6 | 3/6 | Không đổi |
| Giao phiếu chưa đủ điều kiện | 1 | 0 | Không thấy lỗi này ở P1 của mẫu |

Từ 25% xuống 0% là giảm **25 điểm phần trăm**; nếu biểu diễn tương đối theo nền 25%, đó là giảm 100% trên tỷ lệ quan sát. Cách nói thứ hai dễ bị hiểu nhầm là hệ thống bảo đảm không bao giờ sai. Nên nêu tử số, mẫu số và quy mô nhỏ đi kèm.

Chênh lệch chờ dùng giá trị chưa làm tròn: (100/3 − 50/3)/(100/3) = 50%. Không dùng nó để kết luận giải phóng 16,67 phút nhân sự cho mỗi phiếu. Chỉ số đó đo chờ của hồ sơ, không đo thời gian người thao tác.

Hai kỳ có cùng định nghĩa cohort và số lượng chưa đủ chứng minh tác động nhân quả. Người duyệt, độ phức tạp, tải công việc ngoài mẫu hoặc mức quen thuộc có thể khác. Một thiết kế so sánh tốt hơn cần ghi các điều kiện đó, đo thêm kỳ phù hợp và công khai phần chưa kiểm soát.

Không lấy 25% từ MINI nhân với toàn bộ phiếu năm để lập khoản tiết kiệm. Không lấy 0/4 làm xác suất lỗi tương lai bằng 0. Tuổi chờ tăng và tỷ lệ hoàn tất không đổi còn cho thấy phải nhìn nhiều mặt của quy trình, không chỉ một trung bình đẹp hơn.

## 10. Mô hình PLAN: nguồn riêng cho dự báo lợi ích năm

Mô hình **PLAN** cùng minh họa bài toán duyệt nhưng có bộ đầu vào riêng, độc lập với MINI. Không dùng 1/4 sai cấp hoặc các khoảng chờ của MINI để thay các đầu vào PLAN.

Tất cả dữ kiện dưới đây là nguồn giả lập trong bài, không phải tài liệu đã được đọc từ một hệ thống thực. Những giá trị được gọi là quan sát chỉ là quan sát được mô tả trong tình huống giả lập.

| Mã nguồn minh họa | Nội dung đầu vào | Trạng thái và giới hạn |
|---|---|---|
| S-VOL | Một quý nền có 4.800 phiếu đủ điều kiện đã được giao lần đầu, đếm mã duy nhất | Quan sát giả lập của quý; chưa chứng minh tính mùa vụ hoặc khối lượng năm tới |
| S-ERR | Trong đúng 4.800 phiếu đó có 192 phiếu sai cấp ở lần giao đầu, đã giữ lỗi sau sửa | Quan sát giả lập; tỷ lệ nền 192/4.800 = 4% |
| S-TIME | Quan sát thao tác tổng của 120 phiếu đủ điều kiện cho 720 phút làm việc | Mẫu quan sát giả lập, trung bình 6 phút/phiếu; cần xác minh đại diện cho các loại công việc |
| S-DESIGN | Thiết kế dự kiến giảm thao tác của một phiếu thực sự áp dụng từ 6 xuống 4 phút | Giả định mục tiêu sau phân tích, chưa là số đo sau triển khai |
| S-SCOPE | 75% khối lượng nằm trong phạm vi được cải tiến | Giả định cần chủ quy trình xác nhận |
| S-USE | 80% của phần trong phạm vi thực sự làm theo cách mới | Giả định mức áp dụng, không phải 80% toàn bộ khối lượng |
| S-REAL | 75% số giờ thô giải phóng có thể được sắp xếp lại cho công việc có ích | Giả định hiện thực hóa năng lực, cần người quản lý nguồn lực xác nhận |
| S-RATE | Đơn giá quy đổi nội bộ 200.000 đồng/giờ | Giả định để biểu diễn năng lực; không chứng minh tiền lương hoặc ngân sách giảm |
| S-TARGET | Mục tiêu sai cấp 1% trong nhóm thực sự áp dụng; nhóm còn lại giữ nền 4% | Giả định hiệu quả, chưa được kiểm chứng trong vận hành |

S-TIME đo **phút làm việc thực tế**, không phải chờ của phiếu. Giả định bài học là 6 phút bao gồm công việc kiểm tra, phân công và sửa lỗi thuộc phạm vi quan sát, kể cả phần sửa có liên quan. Điều này quan trọng khi tránh cộng thêm thời gian sửa sai lần nữa.

Từ quý nền, dự báo năm dùng giả định sản lượng đều, cơ cấu phiếu và điều kiện không thay đổi đáng kể:

**Khối lượng năm dự báo = 4.800 × 4 = 19.200 phiếu.**

Đây là ngoại suy có điều kiện. Nếu quý có mùa cao điểm, thay đổi chính sách hoặc tỷ lệ đủ điều kiện khác, phải xây lại dự báo khối lượng. Không gọi 19.200 là số đã đo cho cả năm.

Trước khi sử dụng, cần kiểm tra mẫu S-TIME có bao phủ loại phiếu và vai trò của phần sẽ được cải tiến không. Nếu chỉ quan sát những phiếu dễ của một nhóm, không thể mặc nhiên dùng 6 phút cho toàn bộ nhóm áp dụng. Khi thiếu căn cứ, giữ phạm vi hẹp hơn hoặc thu thập thêm dữ liệu.

## 11. Tính lợi ích năng lực và chất lượng với đúng phạm vi

### 11.1. Từ sản lượng đến số phiếu chịu tác động

Trong một năm đủ kỳ ở mức áp dụng ổn định:

- Tổng dự báo: 19.200 phiếu.
- Trong phạm vi: 19.200 × 75% = **14.400 phiếu**.
- Thực sự áp dụng: 14.400 × 80% = **11.520 phiếu**.
- Không thực sự áp dụng: 19.200 − 11.520 = **7.680 phiếu**.

Phạm vi 75% và mức áp dụng 80% không được cộng thành 155%. Chúng có mẫu số khác nhau và được nhân theo điều kiện. Phần thực sự áp dụng bằng 60% toàn bộ khối lượng dự báo.

Nếu S-USE đã được định nghĩa là 80% toàn bộ sản lượng, công thức sẽ khác. Vì vậy, mô tả mẫu số ngay cạnh tỷ lệ quan trọng hơn việc chỉ ghi một số phần trăm.

### 11.2. Giờ giải phóng và năng lực có thể sử dụng

Giảm thao tác dự kiến của nhóm thực sự áp dụng là 6 − 4 = 2 phút/phiếu.

**Giờ thô giải phóng = 11.520 × 2/60 = 384 giờ/năm.**

Với giả định sắp xếp sử dụng được 75%:

**Năng lực sử dụng được dự kiến = 384 × 75% = 288 giờ/năm.**

Nếu cần một giá trị quy đổi nội bộ:

**288 × 200.000 = 57.600.000 đồng/năm**, tức **57,6 triệu đồng giá trị năng lực quy đổi**.

384 và 288 là hai tầng của cùng chuỗi, không phải hai lợi ích độc lập để cộng. Khoản 57,6 triệu không tự là tiền mặt được tiết kiệm. Đề chưa có quyết định giảm giờ làm thêm, giảm thuê ngoài hoặc thay đổi quỹ lương. Cần người quản lý chỉ rõ giờ dùng cho việc nào và kiểm tra khả năng sắp xếp phần thời gian phân tán.

Hệ số 75% hiện thực hóa năng lực không làm thời gian thao tác kỹ thuật tự thay đổi. Nó phản ánh phần giờ có thể tổ chức sử dụng. Không áp nó để làm đẹp chỉ số chờ hoặc sai cấp nếu không có căn cứ riêng.

### 11.3. Giảm sai cấp dự kiến

Tỷ lệ nền PLAN là 4%; mục tiêu 1% chỉ áp dụng cho 11.520 phiếu thực sự dùng cách mới. Với phần 7.680 phiếu còn lại, giữ nền 4% trong mô hình.

- Số lỗi dự kiến nếu toàn bộ giữ nền: 19.200 × 4% = **768**.
- Lỗi dự kiến của nhóm áp dụng: 11.520 × 1% = **115,2**.
- Lỗi dự kiến của nhóm chưa áp dụng: 7.680 × 4% = **307,2**.
- Tổng lỗi sau trong mô hình: 115,2 + 307,2 = **422,4**.
- Giảm dự kiến: 768 − 422,4 = **345,6**, có thể trình bày xấp xỉ **346 lần sai cấp ít hơn/năm**.

Các phần thập phân là kết quả kỳ vọng của mô hình tỷ lệ, không phải số phiếu quan sát thực có một phần lẻ. Không làm tròn từng nhóm quá sớm rồi báo phép cộng như dữ liệu đếm thật.

Tỷ lệ toàn bộ sau thay đổi trong mô hình là 422,4/19.200 = **2,2%**, không phải 1%. Chênh lệch là 1,8 điểm phần trăm so với 4%, tương đương giảm tương đối 45% trong mô hình. Mục tiêu 1% của nhóm áp dụng không được trình bày thành mục tiêu đã đạt cho toàn bộ hệ thống.

Không quy đổi 345,6 lần sai cấp thành tiền bằng cách nhân với giá trị phiếu. Cũng không cộng thêm tiền của toàn bộ thời gian sửa lỗi nếu phần đó đã nằm trong mức giảm thao tác 6 xuống 4 phút. Có thể báo riêng số lỗi như chỉ số chất lượng, đồng thời ghi quan hệ với lợi ích năng lực để tránh đếm trùng.

## 12. Đúng thời điểm: năm ổn định khác năm đầu

Kết quả 384 giờ thô và 288 giờ sử dụng được ở trên giả định một năm đủ kỳ với mức áp dụng ổn định. Nó chưa phải dự báo mặc định cho năm triển khai.

Xét một kịch bản thời điểm riêng: ba tháng đầu chưa có lợi ích; cách mới có hiệu lực từ đầu tháng 4. Giả định sản lượng đều giữa các tháng, từ tháng 4 đã đạt ngay mức bao phủ và áp dụng như PLAN. Đây là giả định đơn giản, không phải dữ kiện kế hoạch đã được xác nhận.

- Khối lượng chịu tác động năm đầu = 11.520 × 9/12 = **8.640 phiếu**.
- Giờ thô giải phóng năm đầu = 8.640 × 2/60 = **288 giờ**.
- Giờ sử dụng được = 288 × 75% = **216 giờ**.
- Giá trị năng lực quy đổi = 216 × 200.000 = **43,2 triệu đồng**.

Hệ số 9/12 là thời gian được hưởng lợi, khác với hệ số 75% sử dụng được số giờ. Dù có thể cùng có giá trị số, chúng có ý nghĩa và căn cứ khác nhau. Không bỏ hoặc nhân lại một hệ số chỉ vì thấy trùng con số.

Nếu mức áp dụng tăng dần, cần tính theo từng kỳ với khối lượng và mức áp dụng của kỳ đó, rồi cộng. Không vừa dùng một tỷ lệ áp dụng năm đã bao gồm giai đoạn tăng dần, vừa nhân thêm hệ số thời gian cho cùng phần chậm áp dụng.

### Một ví dụ dòng tiền được giữ riêng

Bổ sung giả định riêng **CASH** cho cùng đề xuất: dịch vụ cũ phí 4 triệu đồng mỗi tháng, có thể ngừng từ đầu tháng 4; không có khoản trả trước không hoàn lại hoặc phí chấm dứt trong ví dụ. Nguồn cần có trong dự án thật là điều kiện dịch vụ, lịch thanh toán và quyết định ngừng của chủ ngân sách; ở đây chúng là giả định học tập.

Khoản chi cũ tránh được năm đầu = 9 × 4 = **36 triệu đồng**; một năm đủ kỳ sau đó là **48 triệu đồng** nếu tiếp tục không phát sinh. Đây là giảm chi gộp, chưa phải giá trị ròng vì chưa đưa chi phí công cụ mới và triển khai vào bài toán.

Không cộng 36 triệu tiền chi giảm với 43,2 triệu năng lực quy đổi rồi gọi tổng là tiết kiệm tiền chắc chắn. Hai thành phần khác bản chất. Nếu bảng chi phí đã tính chênh lệch bao gồm ngừng dịch vụ cũ, không cộng lại khoản này như một lợi ích độc lập lần thứ hai.

## 13. Độ nhạy: thay giả định nào thì kết quả đổi ra sao?

Một số dự báo phụ thuộc nhiều vào giả định hơn vào phép tính. Nên kiểm tra các phạm vi có căn cứ và ghi rõ biến nào đổi, biến nào giữ. Khi chưa có bằng chứng cho phân phối xác suất, không gán xác suất cho các kịch bản tự chọn.

Các kịch bản dưới xét một năm đủ kỳ ổn định, cùng đường cơ sở thao tác 6 phút và cùng đơn giá quy đổi 200.000 đồng/giờ. Chúng chỉ là minh họa phạm vi dự báo; chưa phải kết quả quan sát hoặc khoảng tin cậy thống kê.

| Đầu vào hoặc kết quả | Thận trọng | Cơ sở PLAN | Thuận lợi |
|---|---:|---:|---:|
| Khối lượng năm | 16.000 | 19.200 | 20.000 |
| Phần trong phạm vi | 60% | 75% | 90% |
| Áp dụng trong phạm vi | 60% | 80% | 90% |
| Phút thao tác giảm mỗi phiếu áp dụng | 1 | 2 | 2,5 |
| Phần giờ sử dụng được | 50% | 75% | 80% |
| Phiếu chịu tác động | 5.760 | 11.520 | 16.200 |
| Giờ thô giải phóng | 96 | 384 | 675 |
| Giờ sử dụng được | 48 | 288 | 540 |
| Giá trị năng lực quy đổi, triệu đồng | 9,6 | 57,6 | 108 |

Ví dụ cột thuận lợi: 20.000 × 90% × 90% = 16.200 phiếu; 16.200 × 2,5/60 = 675 giờ; 675 × 80% = 540 giờ sử dụng được. Giảm 2,5 phút tương đương mục tiêu thao tác 3,5 phút trong kịch bản đó, chưa là mục tiêu đã được tổ chức chấp nhận.

Bảng đổi nhiều biến để minh họa các cấu hình khả dĩ, không cho biết riêng biến nào gây toàn bộ chênh lệch. Để tìm biến nhạy, có thể giữ PLAN và chỉ đổi mức áp dụng từ 80% xuống 60%:

- Phiếu chịu tác động = 19.200 × 75% × 60% = 8.640.
- Giờ thô = 8.640 × 2/60 = 288.
- Giờ sử dụng được = 288 × 75% = **216**, thay vì 288.

Phép tính này gợi ý cần xác minh cơ chế thúc đẩy áp dụng và dữ liệu đo sử dụng. Nó không có nghĩa cứ yêu cầu người dùng “áp dụng 80%” là lợi ích sẽ chắc chắn xuất hiện. Phạm vi, chất lượng thao tác, khối lượng và khả năng tổ chức dùng giờ còn phải đúng.

Không cộng lợi ích của các cột kịch bản. Không đếm số cột có kết quả tốt rồi gọi đó là xác suất thành công. Nếu các giả định có liên hệ, cần chọn tổ hợp hợp lý; chẳng hạn mở rộng phạm vi có thể đi kèm mức giảm phút thấp hơn hoặc công việc bảo trì tăng.

## 14. Thiết kế đo kiểm để cập nhật mô hình

Kế hoạch kiểm chứng nên đi theo những đầu vào quan trọng:

| Đầu vào | Việc kiểm chứng | Bằng chứng mong đợi |
|---|---|---|
| Khối lượng năm | Xem các kỳ khác và cơ cấu nhu cầu | Số mã phiếu theo kỳ, mùa vụ, thay đổi chính sách và kế hoạch |
| 6 phút nền | Kiểm tra phương pháp quan sát, loại phiếu và vai trò | Mẫu thao tác có phạm vi, tổng phút và kết quả theo nhóm |
| 4 phút dự kiến | Chạy thử công việc có tính đại diện | Phút thao tác, lỗi, công việc phát sinh, ngoại lệ và điều kiện thử |
| Bao phủ 75% | Phân loại phiếu nào thực sự được hỗ trợ | Quy tắc xác định trong/ngoài phạm vi trên dữ liệu |
| Áp dụng 80% | Định nghĩa “thực sự áp dụng” và ghi sự kiện | Số trong phạm vi có hành vi đúng theo cách mới, không chỉ tài khoản đăng nhập |
| Dùng được 75% giờ | Lập kế hoạch phân công và đối chiếu kết quả | Công việc mới nhận, tải xử lý hoặc khoản nguồn lực thay đổi có xác nhận |
| Sai cấp 1% | Thử quy tắc và đo trên tập đủ điều kiện phù hợp | Lần giao đầu, lịch sử sửa, số lỗi và mẫu số |
| Ngừng dịch vụ tháng 4 | Xác nhận khả năng ngừng và việc thanh toán | Quyết định, điều kiện áp dụng và khoản chi thực tế theo kỳ |

Một pilot nên có số nền, phạm vi, thời gian, vai trò, dữ liệu và tiêu chí quyết định được thống nhất. Nếu có thể, dùng nhóm hoặc kỳ tham chiếu đủ tương đồng, ghi thay đổi đồng thời và phần chưa kiểm soát. Không cần nhận một thiết kế đơn giản là bằng chứng nhân quả mạnh hơn thực tế.

Phải giữ các chỉ số kiểm soát bên cạnh năng suất. Một phương án thao tác nhanh nhưng chọn cấp khi thiếu chứng từ không đạt yêu cầu. Một báo cáo chờ đẹp hơn nhưng bỏ phiếu đang chờ lâu có thể chỉ thay cách chọn dữ liệu.

Khi cập nhật, phân tích chênh lệch theo nguyên nhân: khối lượng thấp hơn, phạm vi hẹp hơn, áp dụng chưa đủ, phút tiết kiệm thấp hơn hay năng lực chưa được bố trí sử dụng. Không chỉ ghi “lợi ích chưa đạt” rồi không biết phải sửa ở đâu.

## 15. Bài tập thực hành

Phần này là đề bài. Hãy hoàn thành trước khi xem phần tự đối chiếu ở mục 16. Các mô hình MINI, PLAN và CASH vẫn giữ nguồn và phạm vi riêng như đã mô tả.

### Bài tập 1 — Xác định trạng thái và nguồn

Phân loại các giá trị sau thành quan sát giả lập, giả định, mục tiêu, dự báo hoặc kết quả hiện thực hóa cần thêm bằng chứng:

1. 4.800 phiếu trong quý được mô tả trong S-VOL.
2. Năm tới có 19.200 phiếu vì nhân quý với bốn.
3. Nhóm áp dụng đạt sai cấp 1% theo S-TARGET.
4. 288 giờ có thể sử dụng từ PLAN.
5. “Tiết kiệm tiền 57,6 triệu” được suy chỉ từ đơn giá giờ.
6. Ngừng dịch vụ từ tháng 4 nhưng chưa có quyết định hoặc thanh toán thực tế.

Với mỗi giá trị, nêu thêm nguồn cần kiểm chứng và cách viết tránh nhận giả định thành kết quả đã xảy ra.

### Bài tập 2 — Đọc bộ MINI

Tính lại mẫu số sai cấp, tỷ lệ sai cấp, chờ trung bình đúng nhóm, tuổi hàng chờ và tỷ lệ hoàn tất của B0, P1. Nêu ít nhất ba giới hạn khi sử dụng hai mẫu này.

Giải thích vì sao B05 không nằm trong mẫu số sai cấp, B02 vẫn sai dù đã sửa, và không được lấy thời điểm hoàn tất làm bắt đầu.

### Bài tập 3 — Tính PLAN và kiểm tra mẫu số

Dùng dữ liệu PLAN, tính phiếu thực sự chịu tác động, giờ thô, giờ sử dụng được và giá trị quy đổi. Tính số lỗi dự kiến sau thay đổi và tỷ lệ toàn bộ.

Một người viết: “75% + 80% nên toàn bộ phiếu được cải thiện, sai cấp còn 1%, tiết kiệm tiền 57,6 triệu”. Hãy chỉ ra các chỗ sai và viết lại.

### Bài tập 4 — Đổi một giả định

Giữ PLAN nhưng mức áp dụng trong phạm vi chỉ là 60%, các yếu tố khác không đổi. Tính lại phiếu chịu tác động, giờ thô và giờ sử dụng được.

Đây là kịch bản phân tích, chưa phải quan sát mới. Nêu việc cần đo để biết áp dụng có thật sự đạt 60% hay 80% và vì sao không chỉ đếm tài khoản đã đăng nhập.

### Bài tập 5 — Thời điểm hưởng lợi

Dùng kịch bản năm đầu ở mục 12: ba tháng đầu chưa hưởng lợi, chín tháng tiếp theo đạt ngay mức ổn định; sản lượng đều. Tính giờ thô và giờ sử dụng được năm đầu. Dùng CASH để tính khoản chi cũ tránh được năm đầu.

Có được cộng giá trị quy đổi giờ với khoản chi tránh được rồi gọi tổng là tiền mặt chắc chắn không? Nếu áp dụng tăng dần, cần thay đổi cách tính thế nào?

### Bài tập 6 — Truy vết và kiểm tra chất lượng

Bạn nhận một tệp chỉ có mã phiếu, cấp hiện tại và thời điểm hoàn tất. Không có lịch sử cấp, mốc giao đầu hoặc mốc bắt đầu thực tế.

Nêu những số đo nào không thể tính đúng theo định nghĩa của bài, dữ liệu cần bổ sung và phần không được tự điền. Nếu chưa có dữ liệu, nên ghi trạng thái lợi ích thế nào?

### Bài tập 7 — Chống đếm trùng

Mô hình đã dùng mức giảm 6 xuống 4 phút, trong đó có công việc sửa phân công. Một nhóm muốn cộng thêm toàn bộ giá trị giờ sửa 345,6 lỗi dự kiến giảm, đồng thời cộng 57,6 triệu quy đổi năng lực như tiền cắt ngân sách.

Hãy xác định hai vấn đề. Nêu cách giữ chỉ số giảm lỗi mà không cộng lặp và bằng chứng cần có nếu muốn ghi nhận một khoản giảm chi thực sự.

### Bài tập 8 — Viết kiến nghị

Viết đoạn không quá 150 từ nêu kết quả PLAN, hai giả định có ảnh hưởng, trạng thái tiền tệ và việc cần kiểm chứng. Không nhận số MINI thành tỷ lệ năm, không tuyên bố đã hoàn vốn khi chưa có chi phí giải pháp.

## 16. Gợi ý tự đối chiếu

### Bài tập 1

1. 4.800 là quan sát được mô tả trong nguồn giả lập S-VOL, chỉ cho một quý. Trong dự án thật cần bản trích xuất, khóa, phạm vi và xác nhận chủ dữ liệu.
2. 19.200 là dự báo có giả định sản lượng đều và điều kiện tương tự, không phải quan sát cả năm.
3. 1% là mục tiêu của nhóm áp dụng, chưa phải kết quả đã đo và không phải tỷ lệ toàn bộ sau thay đổi.
4. 288 giờ là kết quả dự báo của mô hình có các hệ số, chưa phải năng lực đã được sử dụng.
5. 57,6 triệu chỉ là giá trị năng lực quy đổi theo giả định. Không đủ bằng chứng gọi tiền giảm; cần khoản chi hoặc nguồn lực thực sự thay đổi.
6. Thời điểm tháng 4 là giả định kế hoạch. Cần quyết định ngừng, điều kiện dịch vụ và bằng chứng chi trả để xác nhận hiện thực hóa.

### Bài tập 2

B0 có bốn phiếu đủ điều kiện đã giao, một sai cấp: 25%. Ba phiếu bắt đầu có chờ 20, 40, 40 phút, trung bình 100/3 ≈ 33,33 phút. B04 chưa bắt đầu, tuổi chờ 90 phút. Hoàn tất trên toàn bộ cohort gửi là 3/6 = 50%.

P1 có bốn phiếu đủ điều kiện đã giao, không sai: 0%. Chờ của ba phiếu đã bắt đầu là 10, 20, 20, trung bình 50/3 ≈ 16,67 phút. P04 chưa bắt đầu, tuổi chờ 95 phút. Hoàn tất vẫn 3/6 = 50%.

B05 thiếu chứng từ nên là lỗi giao đầu vào chưa đủ điều kiện, không thuộc mẫu số sai cấp đã định. B02 sai ở lần giao đầu; sửa không xóa lịch sử. Hoàn tất là sự kiện sau bắt đầu, không thay được mốc tính chờ.

Giới hạn gồm mẫu rất nhỏ, chỉ một cửa sổ nhận mỗi kỳ, chưa kiểm soát độ phức tạp hoặc nguồn lực, và nhóm chờ trung bình chỉ gồm phiếu đã bắt đầu có đủ mốc. Dù chờ trung bình giảm, tuổi của phiếu còn chờ tăng và hoàn tất không đổi. Không ngoại suy các tỷ lệ MINI thành lợi ích năm hoặc tác động chắc chắn.

### Bài tập 3

Phiếu chịu tác động = 19.200 × 0,75 × 0,80 = 11.520. Giờ thô = 11.520 × 2/60 = 384; giờ sử dụng được = 384 × 0,75 = 288. Quy đổi năng lực = 288 × 200.000 = 57,6 triệu đồng.

Lỗi sau = 11.520 × 1% + 7.680 × 4% = 422,4 kỳ vọng; tỷ lệ toàn bộ = 2,2%. So nền 768, giảm 345,6 kỳ vọng, không phải số lỗi thực đã đếm. Không cộng 75% và 80% vì mẫu số khác nhau.

Cách viết đúng: “Theo giả định, 60% khối lượng thực sự áp dụng, tạo 288 giờ năng lực có thể sử dụng và tỷ lệ sai cấp toàn bộ dự kiến 2,2%. Giá trị quy đổi 57,6 triệu chưa là khoản tiền giảm đã hiện thực hóa.”

### Bài tập 4

Phiếu chịu tác động = 19.200 × 75% × 60% = 8.640. Giờ thô = 288; giờ sử dụng được = 216. Giữ rõ đây là kịch bản thay một đầu vào.

Cần xác định phiếu trong phạm vi nào thực sự được xử lý theo cách mới và có sự kiện hoặc bằng chứng về hành vi. Đăng nhập chỉ cho biết có truy cập, không chứng minh các bước kiểm soát và thao tác mới đã được thực hiện trên phiếu.

### Bài tập 5

Năm đầu chịu tác động 11.520 × 9/12 = 8.640 phiếu; giờ thô 288; giờ sử dụng được 216. Giá trị năng lực quy đổi là 43,2 triệu đồng. CASH tránh khoản chi cũ 9 × 4 = 36 triệu đồng theo điều kiện giả định.

Không cộng hai thành phần thành tiền mặt chắc chắn. Một bên là năng lực quy đổi; bên kia là giảm chi gộp có điều kiện, chưa trừ chi phí mới. Nếu mức áp dụng tăng dần, tính khối lượng, bao phủ và mức áp dụng theo từng kỳ; tránh tính hai lần cùng giai đoạn chưa hưởng lợi.

### Bài tập 6

Không có cấp giao đầu và lịch sử nên chưa tính đúng sai cấp lần đầu. Không có mốc giao đầu và bắt đầu thực tế nên chưa tính đúng chờ. Chỉ có hoàn tất không xác định được khi nào người xử lý bắt đầu hoặc phân biệt chưa bắt đầu với thiếu mốc.

Cần bổ sung trạng thái đủ điều kiện, lịch sử giao, mốc và loại sự kiện cùng trạng thái bắt đầu. Không lấy cấp hiện tại thay cấp đầu, không dùng hoàn tất thay bắt đầu, không gán dữ liệu thiếu bằng 0. Giữ phần lợi ích liên quan là giả thuyết hoặc dự báo chưa được kiểm chứng đủ; lập việc thu thập dữ liệu trước khi xác nhận.

### Bài tập 7

Thời gian sửa đã nằm trong chênh lệch 6–4 nên cộng toàn bộ giờ sửa một lần nữa sẽ đếm trùng. Giữ giảm lỗi là chỉ số chất lượng góp phần tạo lợi ích năng lực; chỉ lượng hóa thêm phần công việc độc lập chưa nằm trong thời gian đã dùng nếu có căn cứ rõ.

Giá trị quy đổi giờ cũng không tự là cắt ngân sách. Muốn ghi một khoản giảm chi cần quyết định và bằng chứng như giảm thuê ngoài hoặc giờ làm thêm trong đúng phạm vi, cùng chi phí thay thế nếu có. Không cộng toàn bộ năng lực quy đổi và toàn bộ khoản giảm chi từ chính các giờ đó như hai lợi ích tiền độc lập.

### Bài tập 8

Một đoạn phù hợp có thể là:

> PLAN dự báo 384 giờ thao tác thô và 288 giờ có thể sử dụng mỗi năm đủ kỳ, tương đương nội bộ 57,6 triệu đồng. Kết quả phụ thuộc ngoại suy khối lượng quý, phạm vi 75%, mức áp dụng 80% và giảm thao tác hai phút. Đây là năng lực quy đổi, chưa phải khoản chi tiền đã giảm. Cần kiểm tra mẫu thời gian có đại diện, chạy thử quy trình, đo mức áp dụng và chốt kế hoạch sử dụng giờ. Chưa đủ dữ liệu chi phí để kết luận giá trị ròng hoặc hoàn vốn.

## 17. Sổ lợi ích và trách nhiệm cập nhật

Một bản ghi lợi ích nên gồm:

| Trường | Nội dung cần có |
|---|---|
| Mã và chuỗi lợi ích | Thay đổi nào tạo kết quả gì và ai hưởng lợi |
| Phân loại | Thời gian, chất lượng, năng lực, giảm chi hoặc tránh tổn thất; không trộn nhãn tiền tệ |
| Đường cơ sở | Phạm vi, kỳ, tập đối tượng, mốc chốt, điều kiện vận hành |
| Công thức | Đầu vào, đơn vị, tử số, mẫu số và hệ số có điều kiện |
| Nguồn | Mã nguồn, chủ dữ liệu, hiện vật, mức đầy đủ và giới hạn |
| Giả định và mục tiêu | Người cần xác nhận, tác động khi thay đổi |
| Thời điểm | Khi nào bắt đầu hưởng, mức áp dụng theo kỳ, giai đoạn chạy song song |
| Chủ sở hữu | Ai có quyền hiện thực hóa và xác nhận kết quả theo phân công tổ chức |
| Kiểm chứng | Kế hoạch đo, kết quả thực, chênh lệch và điều cần xử lý |
| Đếm trùng | Liên kết với lợi ích khác và khoản đã ở phía chi phí |
| Phiên bản | Ngày hoặc mốc cập nhật, lý do và người xác nhận |

BA chuẩn bị truy vết và điều phối phân tích. Chủ quy trình xác nhận hành vi và phạm vi, chủ dữ liệu xác nhận nguồn, người quản lý nguồn lực xác nhận khả năng sử dụng giờ, chủ ngân sách xác nhận khoản chi. Vai trò cụ thể phải được tổ chức giao; không tự bịa tên người hoặc biên bản đã phê duyệt.

Một con số lợi ích có thể thay đổi khi hiểu rõ hơn về dữ liệu hoặc cách vận hành. Hồ sơ tốt cho biết vì sao thay đổi và phần nào đã được kiểm chứng. Khi nguồn, đường cơ sở và giả định được giữ rõ, luận chứng kinh doanh trở thành cơ sở để thực hiện và đánh giá giá trị sau thay đổi, thay vì một bảng tổng hứa hẹn không thể kiểm tra lại.
