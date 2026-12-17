# Lập phương án quay lại hệ thống cũ và đối soát phát sinh trong thời gian chuyển đổi

Quay lại hệ thống cũ có thể khôi phục một cách làm quen thuộc, nhưng không làm những công việc đã xảy ra trên hệ thống mới biến mất. Trong thời gian chuyển đổi, người dùng có thể bổ sung chứng từ, bắt đầu xem xét, ra quyết định hoặc tạo phiếu mới. Một hệ thống bên ngoài cũng có thể đã thực hiện tác động dù ứng dụng chưa nhận đủ phản hồi.

Phương án quay lại cần trả lời hai câu hỏi gắn với nhau: **phải đưa những thành phần nào về trạng thái nào** và **làm sao bảo toàn, đối soát, tiếp tục các phát sinh đã có**. Có bản sao lưu hoặc biết cách mở lại ứng dụng cũ chưa đủ để trả lời câu hỏi thứ hai.

Bài học thuộc chương **Nghiệm thu và chuyển đổi** của BUSINESS_ANALYSIS, nối quy trình, quy tắc, phân định trách nhiệm và đối soát với quyết định vận hành. Mọi tên hệ thống, mốc, mã, bản ghi, quyết định và kết quả diễn tập bổ sung dưới đây đều là **giả lập phục vụ học tập**. Không có hệ thống thật được khôi phục, dữ liệu thật bị thay đổi hoặc quyền thực hiện chuyển đổi thực tế được tạo ra bởi bài.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt quay lại gói ứng dụng/cấu hình với khôi phục dữ liệu và đảo ngược tác động nghiệp vụ.
- Xác định mốc nguồn, mốc ngừng nhận công việc mới, các phát sinh và nguồn kết quả có thẩm quyền.
- Lập sổ đối soát theo khóa, phân loại đã thành công, chưa hoàn tất, chưa biết và bản gửi lại.
- Giữ thứ tự nghiệp vụ, lịch sử và mốc ban đầu khi chuyển phát sinh về hệ thống cũ.
- Nhận ra trường hợp không thể quay lại theo cách đơn giản hoặc cần quyết định xử lý riêng.
- Viết điều kiện kích hoạt, điểm chặn, trách nhiệm, tiêu chí kiểm chứng và điều kiện mở công việc trở lại.

## 2. Bốn việc khác nhau thường bị gọi chung là “quay lại”

| Việc | Đối tượng thay đổi | Điều không tự xảy ra cùng nó |
|---|---|---|
| Quay lại bản ứng dụng/cấu hình | Gói chương trình, quy tắc, kết nối hoặc thiết lập | Dữ liệu được bản mới ghi có thể vẫn không tương thích với bản cũ |
| Khôi phục một ảnh dữ liệu | Dữ liệu tại mốc ảnh được chọn | Công việc sau mốc không tự được giữ; tác động ở hệ thống khác không tự bị hủy |
| Đưa công việc tiếp tục trên hệ thống cũ | Trạng thái, dữ liệu, quyền và người tiếp nhận tác vụ | Không nhất thiết phải xóa mọi dấu vết hệ thống mới hoặc lặp mọi thao tác |
| Xử lý bù/đính chính nghiệp vụ | Một hành động mới để giải quyết hậu quả đã xảy ra | Không phải mọi tác động đều được phép hoặc có thể đảo ngược |

Một kế hoạch có thể kết hợp nhiều việc, nhưng phải chỉ rõ phạm vi của từng việc và các phụ thuộc. Từ “khôi phục” trong một bước phải cho biết khôi phục thành phần nào, về mốc nào và giữ phát sinh bằng cách nào.

Không tự coi một quyết định duyệt, khoản hoàn tiền hoặc thông báo đã gửi là chưa xảy ra chỉ vì quay lại dữ liệu cũ. Nếu cần đính chính hoặc xử lý bù, cần nguồn bằng chứng, quy tắc và người có thẩm quyền riêng cho hành động đó.

### 2.1. Trước và sau phát sinh mới là hai tình huống khác nhau

Trước khi có người dùng hoặc tác động mới, quay về một trạng thái đã biết có thể đơn giản hơn. Sau khi hệ thống mới nhận công việc, phải xác định phần đã xảy ra và phần còn đang thực hiện, kể cả tác vụ nền hoặc thông điệp chưa kết thúc.

Một kế hoạch chỉ được thử ở trạng thái chưa có dữ liệu mới chưa chứng minh khả năng quay lại sau các quyết định hoặc tác động thật. Cần diễn tập những tình huống thuộc phạm vi rủi ro, với dữ liệu/tác động được cách ly phù hợp.

## 3. Chọn hướng xử lý dựa trên tình trạng, không chỉ lịch

Khi có vấn đề, các lựa chọn có thể gồm giữ trạng thái tạm và sửa, hạn chế một phần, chuyển sang quy trình tạm đã được phép hoặc quay lại hệ thống cũ với phần phát sinh được bảo toàn. Không mặc định quay lại luôn ít rủi ro hơn tiếp tục sửa.

| Câu hỏi | Vì sao cần trước quyết định |
|---|---|
| Điều gì đang không đáp ứng, phạm vi và hậu quả đã biết là gì? | Chọn hướng tương xứng, không chỉ dựa vào một nhãn “nghiêm trọng” |
| Hệ thống mới đã nhận hoặc thực hiện những công việc nào? | Biết phần phải giữ và phần có thể chưa xác định kết quả |
| Hệ thống cũ có biểu diễn và tiếp tục được trạng thái/dữ liệu đó không? | Tránh quay lại một giao diện mở được nhưng công việc không tiếp tục được |
| Có phụ thuộc/hệ thống ngoài đã có tác động không? | Không thể chỉ khôi phục một phía rồi coi các bên vẫn khớp |
| Có thể kiểm soát phát sinh thêm trong quá trình không? | Tránh sổ đối soát luôn thay đổi hoặc có hai nơi cùng ghi |
| Cần bao nhiêu thời gian để xác minh và ai có quyền quyết định? | Một hạn kỹ thuật không tự thay thẩm quyền hoặc nghĩa vụ nghiệp vụ |
| Điều kiện nào buộc giữ/dừng bước tiếp? | Người thực hiện biết không được mở lại khi bằng chứng chưa đủ |

BA làm rõ công việc, dữ liệu, trách nhiệm và hậu quả. Kỹ thuật/vận hành cung cấp tính khả thi, phụ thuộc, bước thực hiện và giới hạn. Người có quyền quyết định xem hồ sơ với các đầu vào đó; không suy quyền từ việc ai có tài khoản chạy công cụ.

## 4. Tình huống xuyên suốt: quay lại quy trình duyệt phiếu

### 4.1. Dữ kiện nghiệp vụ bắt buộc

Quy trình dùng đồng Việt Nam:

1. Kiểm tra số tiền là **số nguyên dương**; không tự làm tròn số thập phân.
2. Tiền hợp lệ nhưng thiếu chứng từ thì trả bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với phiếu hợp lệ và đủ chứng từ: dưới 20.000.000 đồng chọn trưởng bộ phận, từ 20.000.000 đồng chọn giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp khác với ra quyết định duyệt. Cấp đúng không tự chứng minh mọi cá nhân thuộc cấp đó có quyền với phiếu; quyền theo người/đơn vị/ủy quyền cần cơ sở riêng nếu thuộc phạm vi.

### 4.2. Các hệ thống và giả định học tập

- **OLD-PH** là hệ thống cũ, **NEW-PH** là hệ thống mới. Hai tên chỉ để phân biệt ranh giới, không mô tả công nghệ thật.
- Mọi mốc trong bộ dữ liệu cùng ngày giả lập **18/08/2027, UTC+7**. Thời gian chờ tính theo phút lịch.
- **T0 = 10:00:** ảnh nguồn của OLD-PH được chốt để diễn tập, cùng một mốc mà các thay đổi đến lúc đó đã được ghi nhận. Bộ dữ liệu giả định không có lời gọi/tác vụ ghi dữ liệu với kết quả chưa xác định trước T0; các phiếu đang chờ hoặc đang được xem xét vẫn tồn tại như bảng nguồn. Trong dự án thật phải xác minh điều kiện về các tác vụ ghi này.
- Từ T0 đến **10:10**, không có phát sinh nghiệp vụ trong ca; dữ liệu được chuẩn bị theo kế hoạch diễn tập.
- **10:10:** NEW-PH bắt đầu nhận công việc thử; OLD-PH không đồng thời nhận các ghi mới thuộc phạm vi này.
- **T1 = 10:40:** quyết định giữ việc nhận công việc mới để đánh giá phương án quay lại trong diễn tập. Bản delta được cung cấp đã bao phủ mọi phát sinh thuộc ca đến T1; không có tác động đến muộn khác trong dữ kiện gốc.
- Các quyết định nghiệp vụ trong dữ liệu đều dùng tài khoản thử có quyền tương ứng đã được xác nhận cho ca. Giả định này không tự đặt chính sách quyền cho dự án thật.
- OLD-PH có khả năng biểu diễn các trạng thái cần tiếp tục nếu ánh xạ và lịch sử được xử lý đúng. Đây là điều kiện giả định cần được kiểm chứng trong kế hoạch thật, không phải điều mọi hệ thống cũ đều có.

Không có tiền hoặc quyết định tài chính thật được tạo trong diễn tập. Một bước mô tả phương án không phải lệnh thực hiện trên máy của người đọc.

### 4.3. Nguồn có thẩm quyền theo phần dữ liệu

| Phần | Nguồn dùng trong ca |
|---|---|
| Trạng thái và lịch sử trước T0 | Ảnh nguồn OLD-PH đã chốt cùng dữ liệu lịch sử liên quan |
| Phát sinh từ 10:10 đến T1 | Sổ sự kiện/thao tác của NEW-PH có khóa, nội dung và kết quả được xác nhận |
| Quyết định đã duyệt | Dấu vết quyết định và quyền/tác nhân tương ứng, không suy từ việc chọn cấp |
| Chứng từ | Nguồn/tài liệu và kết quả xác định đủ/thiếu trong dữ liệu thử |
| Kết quả tại nơi khôi phục | Dữ liệu/lịch sử OLD-PH sau áp dụng diễn tập và các phép đối soát |

Nguồn ảnh trước T0 không tự biết phát sinh sau đó; nguồn trạng thái hiện tại cũng có thể mất lịch sử nếu chỉ đọc cột cuối. Cần giữ quan hệ giữa các nguồn để dựng được trạng thái đầy đủ đến mốc đã chốt.

## 5. Ảnh nguồn trước chuyển đổi

### 5.1. Bộ BASE-01 tại T0

Có **tám mã phiếu duy nhất P1–P8**. Dấu chấm tách hàng nghìn. Tiền ở đây là giá trị chuẩn hóa, không đại diện mọi định dạng chuỗi nhập.

| Mã | Tiền, đồng | Chứng từ | Trạng thái/phân công tại T0 |
|---|---:|---|---|
| P1 | 19.999.999 | Đủ | Trưởng bộ phận, phân công đầu 09:00, chưa bắt đầu |
| P2 | 20.000.000 | Đủ | Giám đốc, phân công đầu 09:05, chưa bắt đầu |
| P3 | 7.000.000 | Thiếu | Cần bổ sung, chưa chọn cấp/phân công |
| P4 | 0 | Đủ | Bản nháp có tiền không hợp lệ, chưa chọn cấp/phân công |
| P5 | 30.000.000 | Đủ | Giám đốc, phân công đầu 09:15, bắt đầu xem xét 09:20, chưa có quyết định cuối |
| P6 | 9.000.000 | Thiếu | Cần bổ sung, chưa chọn cấp/phân công |
| P7 | 10.000.000 | Đủ | Ban đầu chọn giám đốc 09:25; sửa trưởng bộ phận 09:30; chưa bắt đầu |
| P8 | 40.000.000 | Đủ | Giám đốc, phân công đầu 09:35, chưa bắt đầu |

P4 tồn tại dưới dạng nháp để người lập sửa, không có nghĩa hệ thống được đưa số tiền 0 vào hàng đợi. P7 là một lỗi lịch sử được cung cấp có chủ đích để kiểm tra việc bảo toàn lần sai ban đầu; trạng thái hiện tại đã đúng nhưng lỗi không bị xóa.

Tại T0 có năm phiếu đủ điều kiện đã phân công: P1/P2/P5/P7/P8. P3/P6 chưa đủ chứng từ và P4 không hợp lệ về tiền không thuộc nhóm đó. Chọn cấp giám đốc cho P2 tại đúng 20.000.000 đồng phù hợp dữ kiện.

### 5.2. Điều ảnh nguồn phải giữ ngoài số dòng

Cần mã, tiền/chứng từ, trạng thái, cấp/người nhận theo phạm vi quyền, mốc phân công đầu, lịch sử sửa và mốc bắt đầu thực. Còn cần tài liệu/chứng từ liên quan và dấu vết quyết định khi có, không chỉ một hàng chính.

Nếu khôi phục tám dòng nhưng làm P7 có mốc đầu 09:30 hoặc không còn cấp sai lúc 09:25, số dòng khớp mà lịch sử/phép đo đã khác. Nếu biến P3/P6 thành đã phân công vì suy được cấp từ tiền, nó vi phạm thứ tự chứng từ.

## 6. Lập sổ phát sinh thay vì chỉ lấy trạng thái cuối

### 6.1. Bộ DELTA-01 từ NEW-PH

Các mã EV là mã sự kiện nghiệp vụ trong namespace NEW-PH của ca. Mỗi bản ghi nhận có mã bản riêng; một sự kiện có thể được trích/nhận lại. Mã RQ-10 ở dòng từ chối là mã yêu cầu, không phải một phiếu đã được tạo.

| Bản ghi | Mã sự kiện | Đối tượng | Thời điểm nghiệp vụ | Nội dung/kết quả được xác nhận |
|---|---|---|---|---|
| D01 | EV01 | P3 | 10:12 | Bổ sung chứng từ, kết quả xác định đã đủ; chưa phân công ở sự kiện này |
| D02 | EV02 | P3 | 10:13 | Gửi khi đã đủ điều kiện, chọn trưởng bộ phận và phân công đầu 10:13 |
| D03 | EV03 | P1 | 10:15 | Người được phép thực sự bắt đầu xem xét |
| D04 | EV04 | P2 | 10:16 | Người được phép thực sự bắt đầu xem xét |
| D05 | EV05 | P2 | 10:18 | Quyết định duyệt hợp lệ trong dữ liệu thử, có tác nhân/quyền/dấu vết liên kết |
| D06 | EV06 | P9 | 10:19 | Tạo phiếu nháp mới 25.000.000 đồng, chứng từ đủ, chưa phân công |
| D07 | EV07 | P9 | 10:20 | Gửi đủ điều kiện, chọn giám đốc, phân công đầu 10:20 |
| D08 | EV08 | P7 | 10:22 | Thực sự bắt đầu xem xét, giữ lịch sử phân công trước T0 |
| D09 | EV09 | RQ-10 | 10:24 | Yêu cầu tạo/gửi giá trị 1,5 đồng bị từ chối, không tạo phiếu mới/cấp/phân công |
| D10 | EV10 | P6 | 10:25 | Gửi khi còn thiếu chứng từ, trả bổ sung, chưa chọn cấp/phân công |
| D11 | EV07 | P9 | 10:20 | Bản ghi nhận lại cùng EV07/cùng nội dung, được nhận lúc 10:27; không là tác động phân công mới |

D11 giữ thời điểm nghiệp vụ của EV07 là 10:20; 10:27 là thời điểm nhận lại trong sổ. Không thay mốc phân công đầu P9 bằng 10:27.

Có **11 bản ghi nhận**, **10 sự kiện duy nhất**, trong đó EV01–EV08 là **tám sự kiện làm thay đổi dữ liệu/trạng thái nghiệp vụ** của ca; EV09/EV10 ghi kết quả không đi tiếp do điều kiện đầu vào. Hai sự kiện cuối vẫn cần giữ làm bằng chứng kiểm soát và điều tra; không vì không tạo phân công mà xóa mọi dấu vết.

### 6.2. Không nhập bản trùng thành tác động mới

Khóa sự kiện và nội dung cho phép biết D07/D11 cùng một việc. Khi áp dụng phát sinh vào nơi đích, cần biết sự kiện nào đã được áp dụng, kết quả nào được ghi và lần nhận nào chỉ là gửi lại.

Một khóa đã tồn tại nhưng khác nội dung là xung đột cần xử lý, không tự bỏ qua như bản trùng. Ngược lại, hai sự kiện khác mã cùng phiếu có thể là hai bước hợp lệ, như EV06 tạo nháp và EV07 phân công P9. Gộp chỉ theo mã phiếu sẽ làm mất một trong hai bước.

Thiết kế thực thi phải giải thích cách giữ thứ tự/phụ thuộc và không tạo thêm tác động khi áp dụng lại cùng sự kiện. BA đặc tả kết quả cần bảo vệ và bằng chứng; kỹ thuật chọn cơ chế phù hợp. Không khẳng định một tên công nghệ tự bảo đảm mọi tác động trên mọi hệ thống xảy ra đúng một lần.

### 6.3. Giữ dữ kiện về không thành công và chưa biết

EV09 là từ chối đã được xác nhận, không phải timeout. Không tạo phiếu P10 hoặc phân công cho nó chỉ vì có một dòng trong sổ yêu cầu.

EV10 xác nhận P6 vẫn thiếu chứng từ và chưa phân công. Nó khác với EV02 của P3, nơi đã đủ rồi mới phân công. Không gom mọi lượt gửi thành “phiếu đã vào hàng đợi”.

Nếu một yêu cầu không có kết quả rõ, cần trạng thái chưa biết, khóa, nguồn tra cứu/đối soát và người theo dõi. Bộ gốc không có tình huống này, nhưng kế hoạch thật không được tự coi mọi dòng thiếu kết quả là từ chối cuối hoặc chưa xảy ra.

## 7. Dựng trạng thái cần tiếp tục tại T1

### 7.1. Tập đối tượng

Từ BASE-01 và DELTA-01:

- Tám phiếu gốc vẫn tồn tại.
- P9 là **một phiếu mới** hợp lệ được tạo sau T0.
- RQ-10 bị từ chối, không sinh phiếu mới.
- P6 gửi lại khi thiếu chứng từ vẫn là P6, không sinh một mã phiếu khác.

Tập phiếu cần đối soát đến T1 là **chín mã P1–P9**. Không lấy 8 + 11 bản delta làm 19 phiếu; cũng không khôi phục chỉ tám mã rồi gọi đã đủ.

### 7.2. Trạng thái kỳ vọng

| Phiếu | Trạng thái cần giữ để tiếp tục tại T1 |
|---|---|
| P1 | Đang xem xét, trưởng bộ phận; phân công đầu 09:00, bắt đầu 10:15 |
| P2 | Đã có quyết định duyệt 10:18; giữ phân công đầu 09:05, bắt đầu 10:16, tác nhân/quyền/bằng chứng quyết định |
| P3 | Chứng từ đủ từ 10:12; đã chọn trưởng bộ phận/phân công đầu 10:13; chưa bắt đầu |
| P4 | Nháp tiền 0 chưa hợp lệ; chưa chọn cấp/phân công |
| P5 | Đang xem xét như nguồn: giám đốc, phân công đầu 09:15, bắt đầu 09:20 |
| P6 | Vẫn cần bổ sung chứng từ; giữ lượt EV10 bị trả, chưa chọn cấp/phân công |
| P7 | Đang xem xét, cấp hiện tại trưởng bộ phận; giữ cấp sai đầu giám đốc 09:25, sửa 09:30, bắt đầu 10:22 |
| P8 | Giám đốc, phân công đầu 09:35, chưa bắt đầu |
| P9 | 25.000.000 đồng/chứng từ đủ; giám đốc, phân công đầu 10:20, chưa bắt đầu; một tác động phân công từ EV07 |

Không biến P2 thành chưa có quyết định để người dùng duyệt lại. Không xóa P9 vì nó không tồn tại trong ảnh cũ. Không chuyển trạng thái của P1/P7 thành chưa bắt đầu chỉ vì OLD-PH được mở lại sau đó.

Nếu OLD-PH không có trường hoặc cách biểu diễn cho dữ kiện cần giữ, chưa được âm thầm bỏ dữ kiện. Cần ánh xạ, khả năng tra lịch sử được chấp nhận và/hoặc phương án tiếp tục khác, với quyết định về phạm vi/giới hạn. Nếu không có cách đủ căn cứ, phần quay lại chưa sẵn sàng.

### 7.3. Đối soát chỉ số để phát hiện mất lịch sử

Trong mô hình, dùng định nghĩa:

    Chờ = mốc thực sự bắt đầu xem xét − mốc phân công ban đầu

    Sai cấp ban đầu = số phiếu đủ điều kiện chọn sai cấp lần đầu
                       / số phiếu đủ điều kiện đã phân công lần đầu

Xét toàn bộ các phiếu được phân công trong nhóm dữ liệu đến T1, gồm cả P2 đã duyệt; không thay nhóm thành chỉ những phiếu đang chờ. Có **bảy phiếu đủ điều kiện đã phân công**: P1/P2/P3/P5/P7/P8/P9. P7 là một phiếu sai cấp ban đầu, nên **1/7 ≈ 14,29%**. P4/P6 không thuộc mẫu số.

Chờ của nhóm đã bắt đầu và đủ mốc:

| Phiếu | Phép tính | Chờ |
|---|---|---:|
| P1 | 10:15 − 09:00 | 75 phút |
| P2 | 10:16 − 09:05 | 71 phút |
| P5 | 09:20 − 09:15 | 5 phút |
| P7 | 10:22 − 09:25 | 57 phút |

Tổng **208 phút**, trung bình của **bốn phiếu đủ điều kiện đã bắt đầu và đủ mốc** là **52 phút**. P7 không được tính từ lúc sửa 09:30 thành 52 phút, hoặc từ lúc mở lại hệ thống thành không phút.

Có **ba phiếu đủ điều kiện chưa bắt đầu** ở T1: P3 tuổi chờ **27 phút**, P8 **65 phút**, P9 **20 phút**. Không cho chúng bằng không hoặc lặng lẽ loại khỏi báo cáo mà vẫn gọi 52 phút là thời gian chờ mọi phiếu.

Bộ nguồn/delta đủ mốc cho các phiếu đã bắt đầu; nếu nơi khôi phục làm mất mốc, đó là sai lệch dữ liệu cần xử lý, không giả thành sự kiện chưa xảy ra. Không dùng thời điểm hoàn tất/nhập lại thay bắt đầu/phân công đầu. Nếu ở một nhóm khác mẫu số bằng không, tỷ lệ là chưa xác định.

Thời gian bổ sung chứng từ trước đủ điều kiện vào hàng đợi là đoạn riêng nếu muốn đo toàn hành trình. Không có ngưỡng chờ, nhóm so sánh hoặc dữ liệu lao động/chi phí để kết luận đã cải thiện, giảm chờ hoặc tiết kiệm tiền từ bộ này.

## 8. Diễn tập thất bại dù đủ chín mã

Giả định một đầu ra thử **RESTORE-TRIAL 0.1** đã có đúng chín mã P1–P9, nhưng kiểm tra phát hiện:

| Sai lệch giả lập | Vì sao không thể chỉ nhìn số mã |
|---|---|
| P3 có chứng từ đủ nhưng chưa có phân công EV02 | Đã mang một phần phát sinh, chưa có kết quả công việc đầy đủ |
| P1 bị để chưa bắt đầu | Mất tác vụ đã thực sự bắt đầu và mốc cần tiếp tục |
| P2 có mốc bắt đầu nhưng thiếu quyết định duyệt EV05 | Có nguy cơ lặp quyết định hoặc xử lý như chưa được quyết định |
| P9 có hai bản ghi phân công hiện hành do nhập D07/D11 như hai tác động | Có chín phiếu nhưng một ý định bị áp dụng hai lần |
| P7 chỉ giữ cấp hiện tại và lấy 10:22 làm mốc phân công | Mất lỗi ban đầu và biến thời gian chờ thành không đúng nghĩa |

Đây là dữ kiện diễn tập được đặt ra để học đối soát, không phải kết quả của một thao tác thực tế trong bài. Nó cho thấy khôi phục đủ số lượng chưa đủ bảo đảm tính toàn vẹn nghiệp vụ.

### Điều kiện xử lý lại

Cần giữ bản dữ liệu/bằng chứng của lần chưa đạt, xác định ánh xạ hoặc bước áp dụng bị thiếu/sai, sửa theo nguồn có thẩm quyền và chạy lại phạm vi liên quan. Theo dõi từng sự kiện đã áp dụng, chưa áp dụng và xung đột; không đơn giản nhập lại tất cả 11 bản rồi hy vọng không lặp.

Kiểm chứng kết quả theo bảng trạng thái kỳ vọng, chỉ số và các đối tượng liên quan, bao gồm chứng từ, quyền/người nhận và quyết định. P9 cần đúng một phân công đầu 10:20; P2 cần bảo toàn quyết định 10:18, không tự tạo một quyết định mới với thời điểm nhập lại.

Khi chưa có đủ bằng chứng, trạng thái là cần xử lý/chưa đủ cơ sở mở lại công việc, không “cơ bản đủ dữ liệu”. Nếu biện pháp hạn chế một phần được đề xuất, cần chứng minh phần đó tách được và có quyết định đúng quyền, không tự mở vì lịch đã đến.

## 9. Lập các bước có điều kiện, đầu ra và điểm giữ

Bảng sau là **khung phương án**, không phải lệnh thực thi trên một hạ tầng cụ thể. Nhóm kỹ thuật cần chuyển thành hướng dẫn phù hợp kiến trúc, quyền và công cụ thực tế, với các bước đã được kiểm chứng.

| Giai đoạn | Đầu ra cần có | Điểm giữ trước khi đi tiếp |
|---|---|---|
| Chuẩn bị trước chuyển đổi | Ảnh nguồn/lịch sử, bản cũ có thể dùng, ánh xạ, khóa, phụ thuộc, kế hoạch dữ liệu và phương án ngoại lệ | Chưa chứng minh nơi cũ tiếp tục được công việc thì không coi quay lại là một lựa chọn đã sẵn sàng |
| Đánh giá/kích hoạt | Sai lệch, phạm vi, tác động, lựa chọn và quyết định đúng quyền | Lịch hoặc một cảnh báo chưa tự là quyền khôi phục dữ liệu |
| Kiểm soát nhận/ghi mới | Biết nơi nào còn nhận, nơi nào được ghi, người dùng được hướng dẫn và yêu cầu đang xử lý được theo dõi | Chưa kiểm soát được hai nơi cùng ghi hoặc phát sinh chưa rõ thì chưa chốt delta cuối |
| Chốt nguồn và phần phát sinh | Ảnh T0, delta đến mốc cuối, khóa/nội dung/kết quả, dữ liệu đang treo và nguồn đối soát | Chưa có đủ phạm vi/nguồn thì ghi thiếu, không đoán mọi phát sinh đã kết thúc |
| Chuẩn bị nơi tiếp tục | Gói/cấu hình/quyền/danh mục và dữ liệu nguồn phù hợp | Không mở OLD-PH cho ghi nghiệp vụ trước khi dữ liệu/điều kiện được kiểm chứng |
| Áp dụng phát sinh có kiểm soát | Mỗi sự kiện có trạng thái xử lý/ánh xạ, không tạo thêm tác động, giữ lịch sử | Xung đột, phụ thuộc thiếu hoặc kết quả chưa biết cần được phân loại, không bỏ qua để xong số lượng |
| Đối soát và kiểm chứng | Khóa/tập mã/trường/trạng thái/lịch sử/tác động và công việc tiếp tục khớp | Có sai lệch bắt buộc hoặc thiếu bằng chứng thì giữ bước mở lại |
| Quyết định mở lại có phạm vi | Người có quyền xác nhận đối tượng, phạm vi, điều kiện, trách nhiệm và cách theo dõi | Đóng công việc kỹ thuật không tự là quyền cho người dùng hoạt động |
| Theo dõi sau mở lại | Bản/cấu hình thật, công việc đang chờ, tác vụ, sai lệch/ngoại lệ, người nhận | Chưa đủ tiêu chí bàn giao thường xuyên thì vẫn giữ trách nhiệm theo dõi |

### 9.1. Chốt delta cần hơn một dấu thời gian

Một thời điểm tường minh giúp người đọc hiểu phạm vi, nhưng chưa tự chứng minh mọi sự kiện đã được ghi. Tác vụ có thể bắt đầu trước mốc và kết thúc sau, hoặc đã đến một hàng đợi nhưng chưa áp dụng.

Cần biết giao dịch/yêu cầu đang xử lý, dấu tiến độ và xác nhận của các thành phần liên quan theo thiết kế. Nếu dùng số thứ tự, điểm đánh dấu nhật ký hoặc cơ chế xác nhận khác, phải hiểu namespace, tính đầy đủ và khả năng có khoảng trống. Đừng suy “không thấy dòng mới trong một phút” là mọi tác động đã dừng.

Bộ DELTA-01 đã được giả định đầy đủ để tự giải bài. Trong kế hoạch thật, cách chứng minh sự đầy đủ đó là một đầu ra phải có. Nếu có yêu cầu chưa biết kết quả, giữ khóa và đầu mối xác định, không tự xem chưa thành công để thực hiện lại tác động.

### 9.2. Không cho hai nơi cùng nhận trách nhiệm một cách mơ hồ

Cần xác định nơi nhận công việc mới, đường truy cập cũ, tác vụ nền, tích hợp vào/ra và việc gửi lại. Chỉ đổi liên kết giao diện không tự dừng các đường ghi khác. Chỉ dừng giao diện NEW-PH chưa chứng minh các tác vụ nó đã nhận không còn chạy.

Cách hạn chế được chọn phải phù hợp quyền và điều kiện hệ thống. Người dùng cần biết công việc đã được ghi nhận hay chưa và có nên thao tác lại không. Nếu có quy trình tạm, giữ khóa/dữ liệu và người tiếp nhận để đối soát sau, không tạo một kênh không ai sở hữu.

### 9.3. Mang lịch sử về không đồng nghĩa phát lại mọi tác động

Khi đưa quyết định P2 hoặc phân công P9 về OLD-PH, mục tiêu là giữ công việc đã xảy ra và trạng thái tiếp tục đúng. Không tự kích hoạt lại một lần duyệt, thông báo hoặc tích hợp bên ngoài chỉ vì ghi một bản lịch sử.

Thiết kế cần phân biệt nhập/bảo tồn kết quả với phát lệnh nghiệp vụ mới và biết những cơ chế nền nào có thể chạy khi dữ liệu xuất hiện. Nếu không kiểm soát được tác động đó, kế hoạch chưa đủ an toàn để kết luận có thể mở lại.

Tương tự, lịch sử P7 phải giữ việc sai cấp đã xảy ra, nhưng không thực hiện lại một phân công sai mới ở trạng thái hiện tại. Giữ sự thật lịch sử và tiếp tục công việc là hai yêu cầu cùng cần đáp ứng.

## 10. Tổ chức sổ đối soát theo sự kiện và đối tượng

Một sổ có thể có hai lớp: theo sự kiện để biết cái gì đã được mang về, theo phiếu để biết trạng thái cuối có thể tiếp tục. Chỉ một trong hai chưa đủ.

### 10.1. Sổ theo sự kiện

| Trường | Nội dung cần ghi |
|---|---|
| Khóa nguồn | Namespace, eventId hoặc khóa ý định theo hợp đồng; mã phiếu liên quan |
| Lần nhận | Mã bản/lần truyền, thời điểm nghiệp vụ và nhận, nội dung |
| Phân loại | Mới, nhận lại cùng nội dung, xung đột, thiếu dữ kiện hoặc không thuộc phạm vi |
| Kết quả nguồn | Đã thành công, từ chối, còn chờ, chưa biết; nguồn xác nhận |
| Phụ thuộc | Sự kiện/trạng thái nào phải tồn tại trước, như EV02 sau EV01 |
| Kết quả áp dụng | Chưa làm, đã áp dụng, đã có cùng kết quả, lỗi hoặc cần rà soát |
| Mã nơi đích | Bản ghi/trạng thái/ánh xạ và tác động thuộc phạm vi |
| Bằng chứng/việc còn lại | Nguồn, thời điểm, người xử lý/kiểm chứng và điều kiện đóng |

Quy trình minh họa:

    Nhận từng bản ghi thuộc phạm vi đã chốt
      → kiểm tra khóa và nội dung
      → liên kết bản nhận lại về sự kiện đã có
      → đưa xung đột hoặc thiếu kết quả đến người/nguồn xử lý
      → kiểm tra phụ thuộc và kết quả tại nơi đích
      → chỉ áp dụng phần chưa có theo cơ chế được xác nhận
      → ghi lại kết quả và đối chiếu trạng thái phiếu

Đây là mô tả logic, không phải thuật toán đủ để cam kết không lặp ở mọi hệ thống. Kỹ thuật phải giải thích và kiểm chứng việc đồng thời, lỗi giữa bước, phục hồi và tác động phía sau theo phạm vi.

### 10.2. Sổ theo phiếu và chỉ số

Với từng P1–P9, đối chiếu dữ liệu/trạng thái kỳ vọng tại T1, số và lịch sử phân công, mốc bắt đầu, quyết định và quyền/trách nhiệm tiếp tục. Thực hiện kiểm tra cả chiều từ nguồn sang đích và chiều từ đích về nguồn, để thấy mã dư hoặc bản ghi không có căn cứ.

Một cặp khóa đúng chưa chứng minh nội dung đúng. Một phiếu có nhiều bản lịch sử hợp lệ không tự là bản trùng. Một quyết định hiện diện nhưng mất người/tác nhân hoặc thời điểm có thể chưa đủ để giải thích hoặc tiếp tục công việc.

Khi dùng SQL hoặc công cụ đối soát, xác định một dòng đại diện phiếu, sự kiện, lần nhận hay tác động. Nối thẳng 11 bản delta với các dòng kết quả có thể nhân P9/EV07; phải nhóm và kiểm tra ở đúng cấp hạt trước khi tính số phiếu/phân công. Đừng dùng DISTINCT tùy tiện để che quan hệ chưa rõ.

### 10.3. Phân loại kết quả đối soát

| Loại kết quả | Cách hiểu |
|---|---|
| Khớp trong phạm vi | Khóa, nội dung và trạng thái/tác động được chứng minh phù hợp theo mốc |
| Thiếu ở nơi tiếp tục | Nguồn xác nhận có kết quả nhưng đích chưa có phần tương ứng |
| Dư hoặc tác động lặp | Đích có đối tượng/tác động vượt kỳ vọng; cần kiểm tra đó là lặp thật hay nhân dòng báo cáo |
| Khác nội dung/lịch sử | Mã có nhưng trường, mốc, quyết định hoặc lịch sử không khớp |
| Chưa đủ bằng chứng | Chưa có nguồn/độ đầy đủ để xác nhận, không tự xem khớp |
| Chưa biết kết quả nghiệp vụ | Cần xác định nguồn kết quả trước khi chọn hành động có thể tạo thêm tác động |

Giữ nhãn với bằng chứng và giới hạn. “Thiếu ở nơi tiếp tục” chưa tự chỉ nguyên nhân. “Đã áp dụng” từ một nguồn trung gian chưa tự chứng minh mọi tác động đích đúng; cần hiểu định nghĩa và kiểm tra phần thuộc quyết định.

## 11. Phân vai và quyền quyết định trong phương án quay lại

Giả định có phân vai học tập sau:

| Vai trò | Trách nhiệm |
|---|---|
| Quân — người có quyền quyết định vận hành trong ca | Xem phương án, điều kiện/rủi ro và quyết định kích hoạt hoặc mở lại trong phạm vi được giao |
| Lan — chủ quy trình | Xác nhận nghĩa trạng thái/quy tắc, công việc tiếp tục và ngoại lệ nghiệp vụ trong quyền |
| Hòa — đầu mối điều phối vận hành | Kiểm soát bước/điểm giữ, liên lạc, tiếp nhận sự cố và theo dõi đến khi bàn giao |
| Minh — đầu mối kỹ thuật | Gói/cấu hình, khả năng khôi phục, phụ thuộc, thực thi các bước được giao và bằng chứng |
| An — đầu mối dữ liệu | Nguồn/delta, ánh xạ, tính đầy đủ và kết quả đối soát theo khóa/mốc |
| Hạnh — người kiểm chứng | Kiểm tra tiêu chí, kết quả, lịch sử và bằng chứng; xác nhận phần kiểm chứng được giao |
| Thảo — BA | Giữ liên kết yêu cầu–dữ liệu–công việc–quyết định, làm rõ điểm thiếu và điều phối hồ sơ |

Đây là phân vai giả định; cần đầu mối đã tiếp nhận, người thay thế, thời hạn và kênh liên lạc trong kế hoạch thật. Một người có thể giữ nhiều vai trò theo cơ chế hợp lệ, nhưng cần thấy phạm vi quyền và cách kiểm chứng phù hợp.

### 11.1. Ba quyết định cần nhận diện

1. **Kích hoạt phương án:** chọn hướng và phạm vi cần kiểm soát, với căn cứ về tình trạng hiện tại.
2. **Chấp nhận kết quả dữ liệu/công việc sau khôi phục:** nguồn/đích, lịch sử và khả năng tiếp tục đã đáp ứng tiêu chí trong phạm vi nào.
3. **Cho phép mở lại công việc:** môi trường, bản/cấu hình, người dùng, dữ liệu, điều kiện và theo dõi cụ thể.

Có thể được tổ chức trong một cơ chế điều phối chung, nhưng không suy mỗi quyết định tự sinh ra từ quyết định trước. Quân cho kích hoạt chưa nghĩa mọi kết quả thử khôi phục đã đúng; Hạnh kiểm chứng dữ liệu đạt chưa tự là quyền mở cho người dùng.

Trong dữ kiện bài chưa có quyết định cho phép mở lại OLD-PH. RESTORE-TRIAL 0.1 còn sai lệch, nên chỉ có cơ sở tiếp tục xử lý/kiểm chứng trong phạm vi diễn tập, không thông báo hệ thống đã được phép dùng.

### 11.2. Điều kiện mở lại có thể ghi thế nào?

Một hồ sơ cần nhận diện gói/cấu hình, tập dữ liệu cuối và phạm vi người dùng; đối soát bắt buộc không còn sai lệch chưa được xử lý; quyền/người nhận và tác vụ tiếp tục được kiểm chứng; hỗ trợ/giám sát đã tiếp nhận; phần ngoại lệ và điều kiện dừng có người chịu trách nhiệm.

Cụ thể với ca gốc, phải giữ đúng chín phiếu/trạng thái theo bảng, EV07 không tạo hai phân công, quyết định P2 được bảo toàn, P7 giữ lịch sử/mốc, phiếu không đủ điều kiện không đi sai bước. Cần còn bằng chứng kỹ thuật/phụ thuộc/điều kiện thực hiện ngoài bảng dữ liệu khi quyết định về một hệ thống thật.

Nếu định mở lại muộn hơn T1, tuổi chờ pending tại thời điểm mới phải tính từ mốc ban đầu đến mốc mới; **27/65/20 phút là các tuổi tại T1**, không phải giá trị được giữ nguyên vĩnh viễn sau mở lại.

## 12. Tác động ngoài hệ thống và dữ liệu đến muộn

### 12.1. Ca hoàn tiền độc lập

Dữ kiện: đơn hàng **900.000 đồng**, hai lần hoàn **300.000 đồng** và **200.000 đồng**, yêu cầu thứ hai gửi trùng. Giả định RF-01/RF-02 là hai ý định hợp lệ riêng, bản nhận lại vẫn cùng RF-02/cùng nội dung, cả hai hoàn thành đúng một lần, không có phí/điều chỉnh khác.

Tổng hoàn đúng **500.000 đồng**, còn lại **400.000 đồng**. Nếu đếm bản gửi trùng như một khoản mới, số sai **700.000/200.000 đồng**. Tổng sai vẫn dưới giá trị đơn nên chỉ kiểm tra không vượt đơn chưa đủ phát hiện lặp.

Khi quay lại một ứng dụng, hai kết quả tài chính cuối đã được xác nhận không tự mất hiệu lực. Nếu ảnh cũ chưa có RF-02, phải giữ/khôi phục phần ghi nhận thiếu theo kết quả có thẩm quyền, không tự gửi thêm hoàn hoặc thu tiền để làm số khớp.

Timeout chưa chứng minh chưa hoàn; cần mã ý định, từng lần gửi, mã giao dịch cuối, trạng thái và nguồn đối soát. Đổi mã để gửi lại có thể tạo ý định khác trong mắt bên nhận. Xử lý bù cần quy tắc/quyền/kiểm chứng riêng; một quyền khôi phục kỹ thuật không tự tạo quyền tài chính.

Ba dòng trong bảng nối các lần gửi có thể chỉ là hai giao dịch cuối. Trước khi kết luận hoàn trùng thật, kiểm tra cấp hạt và nguồn; không quy tác động tài chính từ việc báo cáo nhân dòng.

### 12.2. Ca giao hàng độc lập

Bối cảnh đối soát API giao hàng có sự kiện đến khác thứ tự, gửi trùng hoặc chưa tìm thấy, theo **mã vận đơn và mã sự kiện**. Nếu hợp đồng xác nhận eventId ổn định/duy nhất trong vận đơn, dùng cặp khóa trong namespace đã chốt, không gộp cùng eventId của vận đơn khác.

Trong thời gian đổi nơi nhận/xử lý, cần biết điểm tiến độ ở bên cũ/mới, bản nào đã tiếp nhận, đã áp dụng, còn chờ hoặc chưa thấy so với nguồn kỳ vọng. Đổi tuyến kết nối không tự làm các thông điệp đang đi biến mất. Một bản có thể đến lại hoặc đến sau mốc chốt; kế hoạch phải giữ nhận dạng và theo dõi phần này.

Tổng số bản nhận bằng tập kỳ vọng có thể vẫn thiếu một sự kiện vì bản trùng che nó. Cần nguồn kỳ vọng độc lập và mốc rõ. Chưa thấy lúc chốt không tự là mất vĩnh viễn; không tạo một mã nghiệp vụ mới để chữa phần chưa nhận mà chưa biết kết quả cũ.

Quy tắc trạng thái khi đến muộn phải có căn cứ. Không tự lấy bản đến cuối để ghi đè hoặc coi mã số lớn nhất luôn thắng trong mọi hợp đồng có đính chính. Giữ thứ tự nghiệp vụ, lịch sử và phần còn chưa đủ dữ liệu khi chuyển nơi xử lý.

### 12.3. Không ghép các ca độc lập

Ca hoàn tiền/giao hàng không thêm phiếu hoặc mẫu số vào BASE-01/DELTA-01. Không áp dụng cấp duyệt 20.000.000 đồng của phiếu cho mọi khoản hoàn. Fit-Gap hai CRM và lựa chọn ba hồ sơ nhà cung cấp cũng độc lập; hồ sơ chưa chứng minh đủ điều kiện phải được loại trước chấm điểm trong ca tương ứng, nhưng kết quả lựa chọn không tự là bằng chứng khả năng quay lại của một triển khai thật.

## 13. Diễn tập trước và kiểm chứng sau từng bước

Diễn tập cần kiểm tra khả năng thực hiện của phương án, độ đầy đủ dữ liệu và quyền/trách nhiệm, không chỉ thời gian mở lại ứng dụng. Chuẩn bị dữ liệu/tác động thử có kiểm soát và chỉ thực hiện trong phạm vi được phép.

| Ca kiểm chứng dự kiến | Điều cần nhìn thấy |
|---|---|
| Khôi phục nguồn chưa có delta | Đúng gói/cấu hình, mã/trạng thái/lịch sử của ảnh nguồn, cơ chế giữ phát sinh khi có |
| Áp dụng DELTA-01 đầy đủ | Đúng chín phiếu, trạng thái/khóa và lịch sử tại T1 như kỳ vọng |
| EV07 nhận lại | Hai bản D07/D11 dẫn cùng một sự kiện/tác động phân công, các lần nhận vẫn truy được |
| Gián đoạn khi áp dụng delta | Biết sự kiện/bước nào đã có kết quả, tiếp tục không tạo tác động lặp; phần chưa biết có đầu mối |
| Cùng khóa khác nội dung | Xung đột được phát hiện, giữ bằng chứng và không âm thầm ghi đè |
| Phụ thuộc đến sau | Không áp dụng EV07 như phiếu mới khi EV06 chưa có; xử lý phụ thuộc đúng chính sách |
| Quyết định P2 đã có | Giữ kết quả, mốc, tác nhân/quyền và không tạo quyết định mới vì nhập lại |
| P7 có lịch sử sai cấp | Cấp hiện tại đúng, cấp/mốc đầu và lần sửa còn đủ; chỉ số không bị viết lại |
| Đường ghi/gửi lại sau điểm giữ | Nhìn thấy và quản lý được theo chính sách, không có hai nơi tự tạo kết quả mới ngoài quyền |
| Mở lại rồi theo dõi | Người dùng đúng quyền tiếp tục đúng công việc, dữ liệu/chỉ số khớp, hỗ trợ đã tiếp nhận |

Đây là **kế hoạch kiểm chứng**, chưa phải các ca đã chạy. BASE-01/DELTA-01 cung cấp dữ kiện để tính và đối chiếu; không tự là bằng chứng kỹ thuật đã xử lý đúng gián đoạn/đồng thời hoặc quyền.

### 13.1. Đặt tiêu chí trước khi thực hiện

Chốt đối tượng, mốc, nguồn, cách xác định hoàn tất và tiêu chí giữ/dừng. Nếu có mục tiêu thời gian quay lại hoặc mức mất dữ liệu chấp nhận được, phải có căn cứ, phạm vi, mốc đầu/cuối và người có quyền xác nhận; bài chưa cung cấp con số này.

Không ghi “mất tối đa năm phút” cùng “không mất bất kỳ quyết định đã xác nhận nào” cho cùng phạm vi mà không làm rõ quan hệ. Một mục tiêu điểm phục hồi chung có thể không phù hợp với một số giao dịch cần bảo toàn; cần phân loại dữ liệu và nghĩa vụ.

Không đặt ngưỡng sau khi nhìn thời gian diễn tập để biến kết quả thành đạt. Giữ kết quả theo tiêu chí đã có, quản lý thay đổi nếu nhu cầu/điều kiện được quyết định khác.

### 13.2. Bằng chứng cần giữ

Bản/gói/cấu hình, nguồn ảnh/delta, tập khóa, mốc, trạng thái từng bước, lịch sử, kết quả đối soát, lỗi/phục hồi và người thực hiện/xác nhận. Khi dùng nguồn hiện tại, giữ lịch sử hoặc ảnh chụp phù hợp để chứng minh mốc trước.

Nếu bằng chứng mất hoặc chưa nhìn được tác động bắt buộc, ghi chưa đủ bằng chứng. Có dữ liệu trái tiêu chí thì ghi chưa đạt. Thiếu môi trường/phụ thuộc để thực hiện thì ghi bị chặn. Không gom các nhóm đó thành đạt vì chưa có người báo hậu quả.

### 13.3. Sau khi được phép mở lại

Kiểm tra công việc nào được tiếp tục, danh mục/quyền, tác vụ cốt lõi, phiếu đang chờ, quyết định đã có và phần ngoại lệ. Khi có dữ liệu đến muộn, cập nhật lượt đối soát mới, giữ mốc cũ và khóa/lịch sử.

Một kế hoạch theo dõi cần người nhận, phạm vi, cửa sổ và điều kiện bàn giao. Không kết thúc chỉ vì không thấy cảnh báo trong một khoảng tùy ý. Giữ vấn đề chưa rõ và người xử lý đến kết quả hoặc quyết định đúng thẩm quyền.

## 14. Bài tập thực hành

Phần này chỉ nêu đề bài. Phần tự đối chiếu ở mục 15. Sử dụng đúng BASE-01/DELTA-01; các nhánh giả lập được nêu riêng không tự sửa dữ kiện gốc.

### A. Rà soát một phương án quá đơn giản

Một bản nháp ghi:

> Nếu hệ thống mới có lỗi, phục hồi ảnh 10:00 của hệ thống cũ, đổi đường truy cập và báo mọi người dùng tiếp. Chỉ kiểm tra đủ tám dòng gốc. Dữ liệu mới cứ nhập lại tay khi ai nhớ. Mọi lịch sử lấy thời điểm khôi phục để dễ tính. Nếu khách hoặc đối tác không nhận phản hồi thì tạo mã mới gửi lại cho chắc. Người chạy công cụ tự quyết định lúc mở lại.

Hãy chỉ ra các rủi ro đối với phát sinh, thứ tự/quyết định, lịch sử/mốc, tác động bên ngoài và quyền. Viết lại thành các giai đoạn có đầu ra/điểm giữ theo khung bài; không tự bịa quyền thực hiện hoặc thời gian cam kết.

### B. Dựng tập cần tiếp tục tại T1

1. Có bao nhiêu phiếu tại T0, bao nhiêu bản delta, bao nhiêu sự kiện duy nhất và bao nhiêu phiếu kỳ vọng tại T1?
2. Mã/lần nhận nào là bản trùng cùng nội dung? Hai sự kiện nào không làm phiếu đi tiếp thành phân công trong dữ kiện?
3. Viết trạng thái kỳ vọng P2, P3, P6, P7 và P9. Phân biệt dữ liệu lịch sử phải giữ với hành động không được thực hiện lại.
4. Vì sao gộp chỉ theo mã phiếu sẽ làm mất bước, còn áp dụng mọi bản delta như sự kiện mới sẽ tạo lặp?
5. Giải thích vì sao P4 có thể còn là bản nháp nhưng RQ-10 không tự tạo thành một phiếu mới trong ca.

### C. Đối soát chỉ số và công việc chờ

Dùng toàn bộ nhóm phiếu đã phân công đến T1, kể cả P2 đã duyệt.

1. Xác định mẫu số/tử số sai cấp ban đầu và tỷ lệ đúng.
2. Tính chờ P1/P2/P5/P7 và trung bình đúng nhóm; tại sao không dùng mốc sửa P7?
3. Nêu nhóm chưa bắt đầu và tuổi chờ tại T1. Có thể cho nhóm này bằng không hoặc gọi số trung bình của nhóm có mốc là chờ chung không?
4. Giả định ở một nhánh tính toán riêng không có phát sinh thêm từ T1 đến **10:55** và các phiếu pending vẫn chưa bắt đầu. Tuổi chờ P3/P8/P9 tại 10:55 là bao nhiêu? Có giữ nguyên các số tại T1 không?
5. Có thể kết luận phương án đã giảm chờ hoặc tiết kiệm chi phí từ các số này không?

### D. Đánh giá RESTORE-TRIAL 0.1

Dùng các sai lệch tại mục 8.

- Viết một bảng phát hiện: phiếu/sự kiện, kỳ vọng, quan sát, hậu quả và bằng chứng cần sau sửa.
- Chỉ rõ sai lệch nào có thể dẫn đến làm lại một quyết định, tác động phân công lặp hoặc báo cáo sai.
- Có được mở lại vì đủ chín mã không? Có được nhập lại toàn bộ delta mà không kiểm tra các sự kiện đã có không?
- Phân biệt người sửa, người kiểm chứng, người xác nhận nghĩa nghiệp vụ và người quyết định mở lại theo phân vai.

### E. Chưa biết kết quả và tác động ở bên ngoài

Đây là các ca độc lập, không thêm phiếu vào bộ gốc:

1. Hoàn tiền: đơn 900.000 đồng, RF-01 hoàn 300.000 đồng, RF-02 hoàn 200.000 đồng, yêu cầu thứ hai gửi trùng. Giả định hai ý định hợp lệ đã hoàn tất đúng một lần, không có phí/điều chỉnh khác. Ảnh hệ thống cũ chỉ có RF-01.
2. Giao hàng: nguồn kỳ vọng có ba sự kiện S1/S2/S3 của cùng một vận đơn. Tại 08:35, bên nhận có S1 và hai bản S3 cùng nội dung, S2 đến 08:40. Giả định khóa cặp vận đơn/eventId ổn định/đúng phạm vi và danh mục nguồn đầy đủ; các mốc cùng ngày/múi giờ.

Với ca 1, tính kết quả tài chính đúng và phần ghi nhận còn thiếu ở ảnh cũ; vì sao không gửi hoàn lại RF-02 hoặc coi nó chưa xảy ra sau khôi phục? Nếu chỉ biết timeout, cần nguồn/quyền nào trước hành động tiếp?

Với ca 2, đếm bản nhận/sự kiện duy nhất/thiếu tại 08:35, nêu cập nhật tại 08:40 và điều không được sửa hồi tố. Cần theo dõi phần gì khi đổi nơi nhận/xử lý?

### F. Viết một quyết định mở lại có điều kiện

Trong đề gốc chưa có quyết định cho phép mở lại. Hãy soạn **mẫu đề nghị** để người có quyền xem xét, có:

- Gói/cấu hình/môi trường và tập dữ liệu cuối.
- Kết quả đối soát/kiểm chứng bắt buộc, giới hạn và điểm còn chặn.
- Người dùng/công việc được phép tiếp tục, nơi ghi dữ liệu và phần chưa được phép.
- Chủ điều phối, người thực hiện, người kiểm chứng và người có quyền.
- Cách giám sát, đầu mối ngoại lệ, điều kiện giữ/dừng và xem xét lại.
- Trạng thái/kênh xác nhận và thời điểm hiệu lực cần được điền khi thực sự có quyết định.

Không tự viết Quân đã chấp thuận, RESTORE-TRIAL đã sửa đạt hoặc lịch mở lại đã được cam kết khi đề chưa cung cấp.

## 15. Gợi ý tự đối chiếu

### A. Quay lại phải giữ công việc đã phát sinh

Ảnh 10:00 chỉ có tám phiếu, chưa biết P9, các mốc bắt đầu sau T0, chứng từ/phân công P3 hoặc quyết định P2. Nhập theo trí nhớ không đủ nguồn và có thể thiếu/lặp. Đặt mọi mốc bằng giờ khôi phục làm mất chờ/lịch sử; tạo mã mới sau timeout có thể tạo tác động thứ hai khi kết quả cũ đã xảy ra.

Cần nhận diện điều kiện kích hoạt và đúng người có quyền; kiểm soát công việc/ghi mới, chốt ảnh/delta đủ phạm vi, xử lý yêu cầu đang treo, chuẩn bị nơi tiếp tục và áp dụng phát sinh theo khóa/phụ thuộc. Sau đó đối soát dữ liệu–lịch sử–tác động–tác vụ, giữ bước mở lại khi chưa đủ, lấy quyết định có phạm vi và theo dõi sau đó.

Người có công cụ không tự có quyền mở lại hoặc đảo ngược nghiệp vụ. Có thể dùng khung mục 9 với đầu ra/điểm giữ, để các đầu mối chuyên môn hoàn thiện cách thực hiện và bằng chứng. Chưa có thời hạn/người nhận thì ghi chờ phân công, không tự cam kết.

### B. Bản ghi không cùng cấp với sự kiện hay phiếu

T0 có **tám phiếu**. DELTA-01 có **11 bản**, **10 sự kiện duy nhất**, tám sự kiện EV01–EV08 làm thay đổi dữ liệu/trạng thái của ca; EV09/EV10 giữ kết quả không đi tiếp theo điều kiện. T1 có **chín phiếu P1–P9**.

D11 là bản nhận lại EV07/cùng nội dung của D07; P9 chỉ có một phân công đầu 10:20. EV09 từ chối yêu cầu tiền 1,5 đồng, không tạo phiếu mới; EV10 trả P6 vì thiếu chứng từ, không tạo cấp/phân công.

P2 giữ quyết định duyệt 10:18 cùng nguồn/tác nhân/quyền và mốc trước đó; không duyệt mới vì nhập lại. P3 đã đủ 10:12 rồi phân công trưởng bộ phận 10:13, pending. P6 còn thiếu, chưa cấp. P7 giữ sai cấp giám đốc lúc 09:25, sửa 09:30, bắt đầu 10:22, hiện trưởng bộ phận. P9 mới 25.000.000 đồng/chứng từ đủ, giám đốc 10:20, chưa bắt đầu.

Gộp theo mã phiếu làm mất các bước khác nhau như tạo P9 rồi phân công, hoặc bổ sung P3 rồi gửi. Áp dụng mọi bản như sự kiện mới có thể lặp EV07. Cần phân biệt khóa phiếu, khóa sự kiện và lần nhận, giữ nguồn/nội dung/phụ thuộc.

P4 là bản nháp có sẵn trong nguồn, được giữ để sửa, chưa đi tiếp bằng tiền 0. RQ-10 có kết quả từ chối trước khi tạo phiếu theo dữ kiện ca, nên không tự sinh một mã phiếu chỉ vì có bản ghi yêu cầu. Hai tình huống khác nhau về trạng thái và kết quả nguồn.

### C. Giữ chỉ số cùng nghĩa

Nhóm đủ điều kiện đã phân công là **P1/P2/P3/P5/P7/P8/P9**, tổng bảy. P7 sai lần đầu, tỷ lệ **1/7 ≈ 14,29%**. P2 đã duyệt vẫn nằm trong nhóm đã chốt; không đổi mẫu số thành chỉ pending. P4/P6 không thuộc nhóm đủ điều kiện đã phân công.

Chờ **P1 = 75, P2 = 71, P5 = 5, P7 = 57 phút**; tổng **208**, trung bình nhóm bốn đã bắt đầu/đủ mốc = **52 phút**. Tính P7 từ mốc sửa làm mất năm phút đã chờ, còn tính từ giờ khôi phục làm đổi nghĩa hoàn toàn.

Tại T1 **10:40**, pending gồm P3 **27**, P8 **65**, P9 **20 phút**. Không gán không phút hoặc gọi trung bình nhóm bốn là của mọi phiếu. Chưa bắt đầu không có độ chờ hoàn chỉnh đến bắt đầu, nên phải báo tuổi hiện tại và số lượng riêng.

Ở nhánh **10:55** không có thêm phát sinh, pending vẫn giữ mốc đầu nên P3 **42**, P8 **80**, P9 **35 phút**. Các số tăng theo mốc quan sát, không giữ nguyên tuổi T1 sau mở lại. Nhánh này là phép tính giả lập, không chứng minh hệ thống đã được mở lúc 10:55.

Không có ngưỡng, số liệu đối chiếu phù hợp hoặc công sức/chi phí để nói đã giảm chờ/tiết kiệm. 52 phút là mô tả một nhóm theo dữ liệu, không tự là giá trị thay đổi.

### D. Chín mã chưa đủ cho phép mở lại

Các phát hiện cần giữ riêng tiêu chí:

| Phiếu | Phần chưa đáp ứng | Bằng chứng cần sau sửa |
|---|---|---|
| P3 | Thiếu kết quả EV02 dù đã có chứng từ đủ | Phân công đầu đúng 10:13/cấp và trạng thái pending, không phát sinh cấp mới không có căn cứ |
| P1 | Mất mốc/trạng thái thực đã bắt đầu | 10:15 liên kết về phân công đầu 09:00 và công việc tiếp tục đúng |
| P2 | Thiếu quyết định EV05 | Quyết định 10:18 với dấu vết/tác nhân/quyền, không ra quyết định mới để thay lịch sử |
| P9 | Hai phân công do cùng EV07 bị áp dụng lại | Một tác động, khóa/lần nhận được liên kết và lịch sử điều tra giữ đủ |
| P7 | Mất sai cấp/mốc đầu | Cấp đầu 09:25, sửa 09:30, bắt đầu 10:22; cấp hiện tại đúng và chỉ số đúng |

Thiếu quyết định P2 có nguy cơ làm lại công việc đã có; P9 là tác động phân công lặp trong dữ kiện; P7/P1 và phần khác làm sai đo/trạng thái. Không chỉ nhìn đủ chín mã hoặc nhập lại tất cả khi chưa biết đích đã có gì.

Minh/An xử lý phần kỹ thuật/dữ liệu theo phân công, Hạnh kiểm chứng, Lan xác nhận nghĩa nghiệp vụ trong quyền, Hòa điều phối bước/ngoại lệ, Thảo giữ truy vết. Quân có quyền quyết định vận hành theo phân vai giả lập; kiểm chứng đạt hoặc sửa xong chưa tự sinh quyền mở lại.

### E. Hệ thống cũ không làm tác động bên ngoài biến mất

Ca hoàn tiền: tổng đúng **500.000 đồng**, còn **400.000 đồng**; ảnh cũ mới có RF-01 nên còn thiếu ghi nhận **200.000 đồng** của RF-02 theo kết quả đã xác nhận. Phải bảo tồn/đối soát kết quả và phục hồi phần ghi nhận theo quyền, không gửi hoàn lần nữa vì ảnh cũ chưa biết nó.

Nếu chỉ biết timeout, chưa được coi RF-02 đã thất bại hoặc chưa xảy ra. Cần ý định/lần gửi, nguồn kết quả cuối, năng lực tra cứu/nhận dạng/gửi lại của đối tác và trách nhiệm/quyền xử lý. Không tự đặt một năng lực API có sẵn hoặc quyền tạo giao dịch bù.

Ca giao hàng **08:35**: ba bản nhận, hai sự kiện duy nhất S1/S3, một bản nhận lại S3, S2 chưa thấy theo danh mục. Chưa đủ để gọi mất vĩnh viễn. Khi S2 đến **08:40**, lượt mới có bốn bản nhận và ba sự kiện duy nhất; giữ lịch sử nhận muộn, không viết lại mốc cũ thành đã đủ.

Khi đổi nơi nhận/xử lý cần giữ khóa/phạm vi, tiến độ tiếp nhận/áp dụng, tác động đã có, bản đang truyền/chờ và cách nhận trùng. Thứ tự trạng thái phải theo quy tắc có nguồn, không suy từ thời điểm nhận. Hai ca độc lập không đổi các số P1–P9.

### F. Mẫu đề nghị khác với quyết định có hiệu lực

Một mẫu đúng ghi rõ đó là đề nghị/chờ xem xét. Có thể dẫn trạng thái kỳ vọng, các phát hiện còn mở, bằng chứng bắt buộc và phân vai, nhưng không điền đã đạt khi RESTORE-TRIAL 0.1 còn sai hoặc chưa có kiểm chứng mới.

Phạm vi mở lại cần nơi ghi mới duy nhất theo kế hoạch, gói/cấu hình/tập dữ liệu, nhóm người dùng/công việc, hỗ trợ, cách quan sát và điểm dừng. Có thể có phần hạn chế, nhưng phải chứng minh tách được và được quyết định đúng quyền, không chỉ viết “mở ít người”.

Quyết định thực cần đúng người, đối tượng, ngày giờ/múi giờ, kênh xác nhận, hiệu lực và điều kiện. Chưa có trong đề thì để chờ, không suy từ tài liệu được gửi hoặc hết lịch. Sau khi có quyết định vẫn cần thực hiện/kiểm chứng đúng bước và theo dõi, không coi quyền được làm là bằng chứng đã làm xong.

## 16. Mẫu phương án quay lại có thể tái sử dụng

| Phần | Nội dung cần ghi |
|---|---|
| Mục tiêu/phạm vi | Công việc cần tiếp tục, hệ thống, dữ liệu, nhóm sử dụng và loại tác động |
| Căn cứ kích hoạt | Sai lệch, hậu quả, lựa chọn, tiêu chí và người có quyền quyết định |
| Điều kiện khả thi | Bản cũ, tương thích dữ liệu/cấu hình, quyền/danh mục, nguồn lực và phụ thuộc |
| Mốc/nguồn | Ảnh trước đổi, điểm giữ nhận/ghi, dấu tiến độ, delta cuối và dữ liệu đang treo |
| Khóa/ánh xạ | Đối tượng, sự kiện/ý định, lần truyền, mã nội bộ và kết quả ngoài hệ thống |
| Bảo toàn phát sinh | Trạng thái, lịch sử, quyết định, chứng từ, mốc và tác động không được lặp/xóa |
| Các bước | Đầu vào/đầu ra, chủ thực hiện, phụ thuộc, điểm giữ và cách xác nhận |
| Đối soát | Tập khóa hai chiều, tính duy nhất, nội dung, trạng thái, lịch sử, chỉ số và tác vụ |
| Ngoại lệ | Trùng, xung đột, chưa biết kết quả, thiếu dữ liệu, đến muộn và tác động bên ngoài |
| Phục hồi khi bước quay lại lỗi | Phần đã có kết quả, phần cần tiếp tục, người quyết định và dữ liệu cần giữ |
| Mở lại | Gói/môi trường/phạm vi, điều kiện, người có quyền và thời điểm hiệu lực |
| Theo dõi/bàn giao | Người nhận, nguồn giám sát, việc đang chờ, điều kiện kết thúc và hỗ trợ |
| Bằng chứng/lịch sử | Phiên bản, lần diễn tập/thực hiện, kết quả chưa đạt/đạt, giới hạn và quyết định thay thế |

Trước khi coi phương án sẵn sàng, cần đi qua cả trường hợp chưa có phát sinh, đã có phát sinh và có kết quả chưa biết hoặc tác động ngoài hệ thống nếu thuộc phạm vi. Người thực hiện phải biết phần nào được giữ, phần nào được tiếp tục và bằng chứng nào cho phép chuyển bước.

Phương án quay lại có giá trị khi hệ thống cũ có thể tiếp tục đúng công việc, với dữ liệu và trách nhiệm đã được đối soát. Mở lại một ứng dụng là một bước kỹ thuật; bảo toàn các phát sinh và quyết định đã có là phần bắt buộc để việc quay lại không tạo thêm sai lệch nghiệp vụ.
