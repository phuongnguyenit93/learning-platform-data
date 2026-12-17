# Mở lại khiếu nại khi xuất hiện bằng chứng mới hoặc tìm thấy hàng

> **Trọng tâm bài học:** Xác định bằng chứng nào đủ làm thay đổi căn cứ đóng khiếu nại và tổ chức một chu kỳ xử lý mới đúng kiện, đúng lần giao. **Nguyên tắc cốt lõi:** Giữ lịch sử quyết định cũ, xác nhận trách nhiệm giữ hàng và tách quyền mở lại khỏi quyền giao tiếp, thu COD hay điều chỉnh bồi hoàn.

## Mục tiêu học tập

- Phân loại bằng chứng mới có giá trị, bằng chứng truyền lại và dữ liệu đồng bộ trễ để quyết định bước xác minh phù hợp.
- Xác định phạm vi mở lại theo đơn hàng, kiện hàng, vận đơn và lần giao mà không làm đổi kết quả của kiện không liên quan.
- Thiết kế điều kiện chuyển trạng thái cho hồ sơ, hàng đang giữ và các khoản COD/bồi hoàn độc lập.
- Lập phương án xử lý đầu-cuối có người phê duyệt, người nhận bàn giao và chứng từ kết thúc cho từng tác vụ.
- Kiểm chứng tiêu chí nghiệm thu với giao một phần, quét trùng, cập nhật sai thứ tự, mất kết nối và chênh lệch COD.

Một khiếu nại đã đóng phản ánh kết luận tại thời điểm xử lý, dựa trên tập bằng chứng khi đó. Nếu sau này kho tìm thấy kiện hàng, nhật ký quét được đồng bộ bổ sung hoặc bằng chứng giao hàng bị xác định là không thuộc đúng lần giao, doanh nghiệp cần xem xét lại kết luận. Tuy nhiên, **có dữ liệu đến sau không đồng nghĩa với phải mở lại khiếu nại**, và **mở lại khiếu nại không đồng nghĩa với được phép giao hàng hoặc đảo khoản bồi hoàn**.

Bài học tập trung vào cách phân tích nghiệp vụ logistics để quyết định khi nào mở lại, xác định đúng phạm vi kiện bị ảnh hưởng và tổ chức xử lý xuyên suốt kho, giao nhận, tra soát và đối soát tiền. Các mã, số tiền và chính sách trong ví dụ đều là giả định học tập, không phải quy định pháp luật hay chính sách mặc định của mọi đơn vị vận chuyển.

Phạm vi là hàng hóa thông thường, không nguy hiểm; chỉ sử dụng hồ sơ, ảnh và nhật ký được phép truy cập cho việc tra soát.

## 1. Vấn đề nghiệp vụ cần giải quyết

Sau khi đóng một khiếu nại, hoạt động vận chuyển và trao đổi dữ liệu vẫn có thể tiếp diễn:

- Kiện bị ghi nhận mất được phát hiện tại khu vực hàng chờ xử lý của một kho trung chuyển.
- Thiết bị giao nhận mất kết nối nay tải lên bằng chứng giao hàng đã phát sinh trước đó.
- Khách hàng bổ sung ảnh cho thấy kiện giao thực tế khác với kiện được ghi nhận trên vận đơn.
- Đối soát phát hiện bảng kê COD có khoản thu nhưng chưa gắn đúng kiện hoặc lần giao.
- Kho xác nhận một mã đã được quét nhầm do nhãn cũ, khiến kết luận trước đó không còn đáng tin cậy.

Nếu không có cơ chế mở lại, doanh nghiệp có thể trả lời khách hàng bằng kết luận đã lỗi thời. Nếu cho phép mở lại tùy ý, cùng một kiện có thể bị giao hai lần, bồi hoàn hai lần hoặc thu tiền sai.

Kết quả mong muốn không chỉ là nút “Mở lại”. Quy trình phải trả lời được:

1. Bằng chứng mới làm thay đổi điều gì trong kết luận cũ?
2. Đối tượng nào bị ảnh hưởng: cả đơn hàng, một kiện, một vận đơn hay một lần giao?
3. Ai có quyền xác minh và phê duyệt mở lại?
4. Hàng đang ở đâu, do ai giữ và được phép di chuyển theo hướng nào?
5. Những khoản đã thu, đã chi hoặc đang chờ thanh toán phải được xử lý ra sao?
6. Khi nào có thể đóng lại mà không để sót trách nhiệm vận hành hay tài chính?

## 2. Phân biệt đối tượng trước khi thiết kế trạng thái

### 2.1. Bốn đối tượng không được dùng thay thế cho nhau

| Đối tượng | Ý nghĩa trong nghiệp vụ | Khi mở lại cần chú ý |
|---|---|---|
| Đơn hàng | Yêu cầu mua hoặc giao hàng của khách; có thể được tách thành nhiều kiện | Một kiện được tìm thấy không làm toàn bộ đơn chuyển thành “đã giao” |
| Kiện hàng | Đơn vị vật lý được đóng gói, dán mã và bàn giao | Phải xác nhận chính kiện nào đã được tìm thấy, tình trạng và vị trí hiện tại |
| Vận đơn | Hồ sơ vận chuyển, mã theo dõi và các điều kiện liên quan theo mô hình của doanh nghiệp | Phải biết vận đơn quản lý một hay nhiều kiện; không mặc định quan hệ một-một |
| Lần giao | Một nỗ lực giao cụ thể cho người nhận, có kết quả và bằng chứng riêng | Mở lại không sửa kết quả của lần giao cũ thành kết quả của lần giao mới |

Một khiếu nại là **hồ sơ xử lý vấn đề**, không phải chính kiện hàng. Hồ sơ cần liên kết đến các đối tượng liên quan và lưu rõ phạm vi tranh chấp. Hai khiếu nại cùng một vận đơn chưa chắc là trùng nếu chúng liên quan đến hai kiện hoặc hai vấn đề độc lập. Ngược lại, đổi kênh tiếp nhận không tạo ra quyền bồi hoàn thêm cho cùng một tổn thất.

### 2.2. Mở lại hồ sơ hay tạo hồ sơ mới?

Có thể chọn quy tắc nghiệp vụ sau và cấu hình theo quy trình thực tế:

- **Mở lại hồ sơ cũ** khi bằng chứng mới trực tiếp thách thức kết luận đã đóng của cùng vấn đề, cùng kiện và cùng tổn thất.
- **Tạo hồ sơ mới có liên kết** khi xuất hiện vấn đề khác, chẳng hạn hàng đã tìm thấy nhưng lần giao mới làm hư hỏng thêm.
- **Gắn bổ sung vào hồ sơ đang mở** nếu đã có một chu kỳ xử lý cho cùng vấn đề, thay vì mở thêm chu kỳ song song.
- **Ghi nhận yêu cầu không đủ điều kiện** nếu người gửi chỉ lặp lại nội dung đã được kiểm tra, chưa có thay đổi có ý nghĩa đối với kết luận.

Dù chọn mô hình nào, phải giữ được đường liên kết giữa quyết định cũ, bằng chứng mới, chu kỳ xử lý mới và các khoản tiền liên quan. Không tạo mã hồ sơ mới chỉ để né giới hạn phê duyệt của hồ sơ cũ.

## 3. Thế nào là bằng chứng mới có giá trị?

“Được gửi lên hệ thống hôm nay” là đặc điểm về thời điểm tiếp nhận, chưa phải đánh giá về giá trị nghiệp vụ.

### 3.1. Ba điều kiện cần xem xét

**Liên quan đúng đối tượng.** Bằng chứng phải gắn được với kiện hoặc lần giao đang tranh chấp. Ảnh có một thùng hàng tương tự nhưng không xác định được mã, địa điểm và người bàn giao chưa đủ để xác nhận tìm thấy đúng kiện.

**Có nguồn gốc và khả năng kiểm chứng.** Cần biết ai tạo, ở đâu, thời điểm sự kiện xảy ra, thời điểm đồng bộ và bằng chứng có bị thay thế hay đính chính không. Nhật ký quét chỉ ra một mã xuất hiện tại kho, nhưng chưa tự chứng minh kiện còn ở đó tại thời điểm xử lý.

**Có khả năng ảnh hưởng kết luận.** Bằng chứng phải có thể thay đổi nhận định về vị trí hàng, kết quả giao, trách nhiệm, mức tổn thất hoặc số tiền cần xử lý. Bản sao y hệt một ảnh đã được xem xét thường không tạo ra một chu kỳ mở lại mới.

### 3.2. Bảng quyết định ban đầu

| Tình huống tiếp nhận | Cách đánh giá | Hành động ban đầu |
|---|---|---|
| Kho báo tìm thấy mã kiện, kèm kiểm đếm vật lý và xác nhận người giữ | Có thể làm mất hiệu lực kết luận “chưa xác định được vị trí” | Giữ kiện tại khu kiểm soát; xác minh danh tính và tình trạng; xem xét mở lại |
| Quét mã “đã giao” được đồng bộ trễ | Có thể là dữ liệu mới, nhưng phải đối chiếu đúng lần giao, POD và thông tin thu tiền | Chưa tự kết luận giao thành công; đưa vào xác minh |
| Cùng sự kiện quét được gửi lại nhiều lần | Là bản truyền lại, không phải nhiều bằng chứng độc lập | Gộp trùng, giữ dấu vết tiếp nhận; không mở thêm chu kỳ |
| Ảnh đã dùng ở hồ sơ cũ được nộp lại | Không có nội dung mới nếu ảnh và ngữ cảnh không thay đổi | Ghi nhận yêu cầu, giải thích lý do chưa mở lại |
| Phát hiện ảnh cũ thuộc nhầm kiện | Đây là đính chính làm suy yếu căn cứ của quyết định cũ | Xem xét mở lại dù không có thêm ảnh mới |
| Bảng kê COD có một dòng chưa đối soát | Chỉ chứng minh có khoản cần làm rõ; chưa chứng minh đã giao đúng hàng | Liên kết tra soát COD và kiện; không sửa trạng thái giao hàng từ dòng tiền đơn lẻ |
| Quét mã bao chứa nhiều kiện | Chứng minh sự kiện của bao theo quy trình, chưa chắc xác nhận từng kiện bên trong | Đối chiếu bảng kê đóng bao và kiểm đếm trước khi xác nhận tìm thấy từng kiện |

Một bằng chứng đủ để **bắt đầu xem xét lại** có thể chưa đủ để **đảo kết luận cũ**. Chẳng hạn, ảnh kho đọc được mã kiện là căn cứ hợp lý để mở lại xác minh; quyết định giao tiếp vẫn cần kiểm tra vật lý, tình trạng hàng và hướng xử lý được phê duyệt.

## 4. Quản lý trạng thái bằng nhiều luồng độc lập

Một lỗi thiết kế phổ biến là dùng một trạng thái chung như “Mở lại” cho cả hồ sơ, kiện hàng và thanh toán. Cách này làm mất ý nghĩa nghiệp vụ.

### 4.1. Trạng thái hồ sơ khiếu nại

Một mô hình tham khảo:

```mermaid
flowchart TD
    A["Hồ sơ đã đóng"] --> B["Tiếp nhận yêu cầu xem xét lại"]
    B --> C["Xác minh phạm vi, nguồn và giá trị bằng chứng"]
    C --> D{"Đủ căn cứ và được phê duyệt?"}
    D -->|Cần bổ sung| E["Yêu cầu thêm bằng chứng và hẹn phản hồi"]
    E --> C
    D -->|Không| F["Từ chối mở lại, lưu lý do và giữ quyết định cũ"]
    D -->|Có| G["Mở chu kỳ mới, giữ lịch sử chu kỳ cũ"]
    G --> H["Xử lý bổ sung theo phương án được duyệt"]
    H --> I["Chờ xác nhận vận hành, đối soát và phê duyệt"]
    I --> J{"Đạt điều kiện kết thúc?"}
    J -->|Chưa| H
    J -->|Đạt| K["Đóng lại, lưu căn cứ và trách nhiệm còn bàn giao"]
```

Nếu không chấp thuận mở lại, quyết định đã đóng trước đó tiếp tục có hiệu lực; yêu cầu xem xét lại và lý do từ chối vẫn được lưu. Trong mô hình dữ liệu, có thể quản lý yêu cầu xem xét lại thành đối tượng riêng để trạng thái của hồ sơ gốc không bị hiểu nhầm là đã chính thức mở.

Mỗi lần được phê duyệt mở lại tạo một **chu kỳ xử lý** có số thứ tự, ngày bắt đầu, người chịu trách nhiệm và phiên bản quyết định riêng. Lần đóng cũ không bị xóa.

### 4.2. Trạng thái vật lý và hướng xử lý của kiện

Đối với một kiện trước đó bị xác định mất, có thể cần các mốc:

```text
CHƯA XÁC ĐỊNH VỊ TRÍ
  -> PHÁT HIỆN NGHI LÀ KIỆN CẦN TÌM
  -> ĐÃ XÁC MINH, ĐANG GIỮ TẠI KHO
  -> CHỜ PHÊ DUYỆT HƯỚNG XỬ LÝ
  -> GIAO TIẾP / HOÀN VỀ / XỬ LÝ THEO THỎA THUẬN
```

“Đã tìm thấy” phải chỉ rõ địa điểm, người giữ và tình trạng, không chỉ là một cờ đúng/sai. Kiện đã tìm thấy nhưng chưa có lệnh xử lý hợp lệ không được tự quay lại tuyến giao. Với hàng đã bồi hoàn, quyền quyết định tiếp theo còn phụ thuộc chính sách và thỏa thuận áp dụng; không mặc định hàng thuộc về một bên cụ thể.

### 4.3. Trạng thái tài chính

Tách ít nhất ba luồng:

- **COD:** chưa thu, đã thu, chờ nộp, đã nộp, đã chuyển người bán, chênh lệch đang xử lý.
- **Bồi hoàn:** đề xuất, đã duyệt, chờ chi, đã chi, đề nghị điều chỉnh hoặc thu hồi, đã đối soát.
- **Chi phí bổ sung:** phí vận chuyển lại, phí hoàn hoặc khoản điều chỉnh khác theo phê duyệt.

Việc mở lại hồ sơ không tự chuyển “đã chi” thành “chưa chi”. Hệ thống giữ giao dịch đã thực hiện và tạo bút toán hoặc yêu cầu điều chỉnh có tham chiếu, theo quyền của bộ phận tài chính. Đồng thời, không lấy tiền COD thu hộ để tự bù khoản bồi hoàn nếu chưa có căn cứ được phép.

## 5. Quy trình từ bằng chứng mới đến đóng lại

### Bước 1. Tiếp nhận và nối đúng hồ sơ

Ghi nhận mã khiếu nại gốc, mã bằng chứng, nguồn tiếp nhận, người cung cấp, kiện/lần giao liên quan và nội dung được cho là thay đổi. Nếu chưa biết hồ sơ nào, nhân viên có thể tìm theo vận đơn rồi xác định kiện; không gắn toàn bộ đơn chỉ vì đó là đối tượng dễ tìm nhất.

Kiểm tra hồ sơ có đang được xem xét lại không. Nếu có, bổ sung bằng chứng vào chu kỳ hiện tại. Không tạo hai chu kỳ mở lại đang hoạt động cho cùng phạm vi tranh chấp.

### Bước 2. Kiểm soát rủi ro vận hành trước khi ra kết luận

Khi có kiện vật lý tại kho, tạo yêu cầu giữ và kiểm đếm. Cần ghi rõ người nhận trách nhiệm tại kho, vị trí lưu giữ và thời hạn cập nhật. Nếu kiện đã lên tuyến, yêu cầu kiểm soát phải xác định được đơn vị đang giữ; trạng thái “đã gửi yêu cầu” không có nghĩa là hàng đã bị chặn.

Khi có rủi ro chi bồi hoàn trùng, gửi yêu cầu kiểm tra hoặc tạm dừng khoản **chưa chi** theo thẩm quyền. Nếu tiền đã chi, chuyển sang quy trình điều chỉnh; không giả lập việc tạm dừng như thể giao dịch chưa xảy ra.

Các biện pháp giữ hàng và giữ chi tiền là hai tác vụ khác nhau. Mỗi tác vụ phải có xác nhận thực thi, phạm vi và điều kiện giải phóng.

### Bước 3. Xác minh bằng chứng

Tùy nguồn, cần đối chiếu:

- **Nhật ký quét:** mã kiện, loại sự kiện, kho/tuyến, thiết bị, nhân viên, thời điểm thực tế và thời điểm hệ thống nhận.
- **Tìm thấy tại kho:** kiểm đếm vật lý, ảnh nhãn và tình trạng bao gói, vị trí kệ, bảng kê liên quan, người bàn giao và người nhận giữ.
- **POD:** đúng lần giao, đúng kiện trong lần giao, kết quả từng kiện, người nhận theo quy trình và ghi chú ngoại lệ.
- **COD:** dòng bảng kê, số tiền, mã lần giao hoặc chứng từ thu, người thu, tiền đã nộp và khoản đã chuyển người bán.

Nếu các nguồn mâu thuẫn, ghi rõ mâu thuẫn và giao người xác minh. Không chọn nguồn có thời điểm đồng bộ mới nhất chỉ vì dễ tự động hóa.

### Bước 4. Quyết định có mở lại không

Người có thẩm quyền xác nhận:

1. Bằng chứng thuộc phạm vi tranh chấp.
2. Có nội dung hoặc ngữ cảnh mới đủ ảnh hưởng kết luận.
3. Không phải yêu cầu trùng đang được xử lý.
4. Đủ điều kiện theo chính sách áp dụng cho hồ sơ, hoặc đã có phê duyệt ngoại lệ.

Kết quả gồm chấp thuận/từ chối/yêu cầu bổ sung, lý do, bằng chứng căn cứ và người quyết định. Với hồ sơ đã có bồi hoàn, quyết định mở lại phải hiển thị tác động tài chính dự kiến và các bên cần tham gia, nhưng không chờ hoàn tất mọi điều chỉnh tài chính mới cho phép mở điều tra lại.

### Bước 5. Lập phương án và phân công

Phương án phải đi tới từng đối tượng cụ thể:

| Đầu việc | Đơn vị chủ trì điển hình | Kết quả phải có |
|---|---|---|
| Xác nhận kiện vật lý và tình trạng | Kho đang giữ | Biên nhận giữ, vị trí, ảnh/biên bản kiểm tra |
| Xác định quyền giao tiếp hoặc hoàn | Đơn vị quản lý hợp đồng/phê duyệt nghiệp vụ | Hướng xử lý được chấp thuận, bên có quyền quyết định |
| Làm rõ lần giao hoặc POD mâu thuẫn | Giao nhận | Kết luận theo từng lần giao và từng kiện |
| Đối chiếu COD và khoản bồi hoàn | Đối soát/tài chính | Số tiền, giao dịch liên quan, chênh lệch và cách xử lý |
| Điều phối và cập nhật kết quả | Người phụ trách khiếu nại | Kế hoạch, mốc hẹn và thông tin nhất quán cho các bên |

Không chuyển toàn bộ hồ sơ sang kho rồi mất người chịu trách nhiệm với khách hàng. Một đầu mối vẫn sở hữu hồ sơ, trong khi các tác vụ được giao đến đúng đơn vị.

### Bước 6. Thực hiện và kiểm tra kết quả

Mỗi chuyển động tiếp theo của kiện cần có bàn giao rõ ràng. Nếu giao lại, tạo lần giao mới; không thay ảnh hoặc kết quả của lần giao cũ để làm đẹp lịch sử. Nếu hoàn về, cần bằng chứng người nhận hoàn và kết quả thực nhận, không chỉ lệnh hoàn được tạo.

Đối soát ghi nhận riêng các khoản phát sinh. Khi có điều chỉnh, tham chiếu giao dịch gốc để kiểm tra không điều chỉnh vượt số tiền hoặc điều chỉnh lặp.

### Bước 7. Đóng lại theo điều kiện đã định

Trước khi đóng lại, kiểm tra:

- Kết luận mới nêu rõ phần giữ nguyên và phần thay đổi so với quyết định trước.
- Vị trí/kết quả xử lý kiện đã có bằng chứng xác nhận cuối cùng cho phương án được duyệt.
- Không còn chỉ thị vận hành mâu thuẫn, chẳng hạn vừa giữ hàng vừa cho giao.
- COD, bồi hoàn và khoản điều chỉnh đã khớp hoặc được bàn giao sang một hồ sơ công nợ độc lập có người nhận trách nhiệm theo chính sách cho phép.
- Các bên cần biết đã được cập nhật; nội dung thông báo dựa trên kết quả đã xác minh.
- Lịch sử quyết định, bằng chứng và người chịu trách nhiệm còn truy xuất được.

Nếu chính sách cho phép đóng tra soát khi tài chính còn xử lý riêng, giao diện phải thể hiện “tra soát đã kết luận, đối soát còn mở”. Không hiển thị một trạng thái chung khiến người dùng tưởng tất cả nghĩa vụ đã hoàn tất.

## 6. Những quy tắc phải làm rõ với vận hành

### 6.1. Phạm vi và thẩm quyền

- Vai trò nào được đề nghị, xác minh, phê duyệt và đóng lại?
- Kho có được chủ động giữ kiện vừa tìm thấy không, hay cần lệnh điều phối?
- Mức bồi hoàn hoặc loại bằng chứng nào đòi hỏi cấp phê duyệt khác?
- Quy tắc áp dụng khi chính sách hiện tại khác với chính sách dùng lúc đóng hồ sơ là gì?
- Khi hồ sơ vượt thời hạn xem xét thông thường, ai được duyệt ngoại lệ và cần căn cứ nào?

Không tự đặt một thời hạn mở lại áp dụng cho mọi trường hợp. BA cần ghi nhận chính sách được doanh nghiệp phê duyệt, đối tượng áp dụng và cách xử lý ngoại lệ.

### 6.2. Đồng hồ xử lý và lời hẹn

Giữ nguyên các mốc của chu kỳ cũ. Chu kỳ mới có thời điểm tiếp nhận bằng chứng, thời điểm chấp thuận mở lại, hạn phản hồi và hạn xử lý riêng. Nếu có thời gian chờ bên ngoài được loại khỏi thời gian xử lý, phải lưu lý do bắt đầu và kết thúc chờ; không chỉ có một nút “tạm dừng”.

Báo cáo nên phân biệt thời gian của chu kỳ mới và tổng thời gian từ khi khiếu nại đầu tiên được tiếp nhận. Nếu chỉ đếm lại từ lúc mở lại, doanh nghiệp có thể bỏ qua trải nghiệm chờ kéo dài của khách hàng.

### 6.3. Các bất biến nghiệp vụ

1. Không xóa hay thay thế âm thầm quyết định đã đóng trước đó.
2. Một kiện được xác minh tìm thấy không làm các kiện còn lại tự chuyển trạng thái.
3. Một lần giao có thể thành công cho một phần kiện; POD phải chỉ rõ phạm vi.
4. Một bằng chứng truyền lại không tạo thêm lần mở lại, lệnh giao hoặc khoản tiền.
5. Không tự khôi phục tuyến giao từ một sự kiện “tìm thấy”.
6. Không xem “đã thu COD” là tương đương “đã chuyển COD cho người bán”.
7. Không tự thu hồi bồi hoàn đã chi hoặc tự bù trừ với COD.
8. Mỗi lần bàn giao hàng và mỗi điều chỉnh tiền đều có đối tượng chịu trách nhiệm và chứng từ liên kết.

## 7. Dữ liệu tối thiểu để xử lý và kiểm toán

Không cần đưa mọi dữ liệu vào một biểu mẫu. Có thể chia theo hồ sơ, bằng chứng và tác vụ, nhưng phải nối được với nhau.

| Nhóm dữ liệu | Trường nghiệp vụ cần có | Vì sao cần |
|---|---|---|
| Hồ sơ gốc | Mã hồ sơ, lý do cũ, quyết định, thời điểm đóng, phạm vi kiện | So sánh kết luận và tránh mở nhầm |
| Chu kỳ mở lại | Số chu kỳ, lý do, người đề nghị, người duyệt, mốc hẹn | Tách trách nhiệm của từng vòng xử lý |
| Liên kết đối tượng | Mã đơn, vận đơn, kiện, lần giao liên quan | Không đánh đồng kết quả giao từng phần |
| Bằng chứng | Mã nguồn, loại, người tạo, nơi tạo, thời điểm xảy ra, thời điểm nhận, trạng thái xác minh | Phân biệt dữ liệu mới với dữ liệu đến trễ hoặc trùng |
| Quan hệ bằng chứng | Trùng với, bổ sung cho, đính chính hoặc làm mất hiệu lực căn cứ nào | Giữ lịch sử mà vẫn biết căn cứ nào đang có hiệu lực |
| Hàng tìm thấy | Kho/vị trí, người giữ, thời điểm kiểm đếm, tình trạng, biên nhận | Bảo đảm hàng tồn tại và có người chịu trách nhiệm |
| Tác vụ xử lý | Đơn vị nhận, hạn, trạng thái thực thi, bằng chứng hoàn tất | Tránh chỉ tạo yêu cầu mà không có kết quả |
| Tài chính | COD dự kiến/thực thu, bồi hoàn đã duyệt/đã chi, mã giao dịch, điều chỉnh | Chặn thu hoặc chi lặp và giải thích chênh lệch |
| Quyết định mới | Kết luận, căn cứ, hướng xử lý, phê duyệt, thông tin đã gửi | Giải thích được vì sao hồ sơ được đóng lại |

Ảnh POD và thông tin người nhận chỉ nên được xem bởi vai trò cần dùng để xử lý. Khi thông báo cho một bên, không tự đính kèm toàn bộ hồ sơ nếu trong đó có dữ liệu không thuộc phạm vi họ được tiếp cận.

## 8. Sự kiện trùng, sai thứ tự và mất kết nối

Công nghệ chỉ có ích nếu bảo vệ được luồng làm việc của kho và giao nhận. BA cần mô tả hậu quả vận hành, không chỉ yêu cầu “đồng bộ thời gian thực”.

### 8.1. Phân biệt thời điểm xảy ra và thời điểm nhận

Ví dụ thiết bị quét kiện lúc 09:10 nhưng mất mạng, đến 11:40 mới gửi lên. Trong khoảng đó kho đã bàn giao kiện lúc 10:00. Sự kiện nhận lúc 11:40 không được kéo vị trí hiện tại trở lại vị trí lúc 09:10.

Hệ thống cần lưu cả hai mốc, đối chiếu chuỗi bàn giao và đánh dấu mâu thuẫn cần kiểm tra nếu trình tự không hợp lý. Đồng hồ thiết bị cũng có thể sai; thứ tự nghiệp vụ không nên chỉ dựa vào một dấu thời gian không được kiểm chứng.

### 8.2. Chặn tác động lặp, không xóa dấu vết

Một thiết bị có thể gửi lại cùng sự kiện do không nhận được phản hồi. Cần có mã sự kiện nguồn hoặc quy tắc nhận diện trùng được thống nhất. Hai lần quét khác nhau tại cùng kho không mặc nhiên là trùng: lần sau có thể là kiểm kê lại thực sự.

Mục tiêu là một sự kiện truyền lại không tạo thêm lệnh giữ hàng, chu kỳ mở lại, yêu cầu chi hoặc lần giao. Nhật ký vẫn thể hiện các lần tiếp nhận để hỗ trợ kiểm tra sự cố đồng bộ.

### 8.3. Kiểm soát cập nhật đồng thời

Giả sử một nhân viên chuẩn bị mở lại do tìm thấy hàng, trong khi người khác đang duyệt chi bồi hoàn. Quy trình phải quy định điểm kiểm tra trước khi thực hiện khoản chi và trạng thái nào cần được đọc lại. Nếu giao dịch đã thực hiện, xử lý theo luồng “đã chi”, không dựa vào màn hình cũ đang hiển thị “chờ chi”.

Tương tự, khi một người vừa từ chối yêu cầu mở lại, người khác không được ghi đè quyết định bằng dữ liệu cũ mà không thấy có thay đổi. Yêu cầu nghiệp vụ là báo xung đột, tải lại dữ liệu và đánh giá tiếp, thay vì âm thầm ghi nhận quyết định sau cùng.

### 8.4. Mất kết nối tại kho và trên tuyến

Biên bản giấy hoặc dữ liệu lưu tạm có thể giúp tiếp tục ghi nhận thực tế, nhưng không tự tạo quyền bỏ qua phê duyệt. Nếu chưa xác nhận được lệnh giải phóng kiện đang giữ, nhân viên phải áp dụng phương án dự phòng được duyệt, không suy rằng không thấy lệnh trên thiết bị nghĩa là được giao.

Khi kết nối trở lại, đối chiếu các hành động đã thực hiện với chỉ thị trung tâm. Nếu hàng đã di chuyển trái với chỉ thị còn hiệu lực, mở ngoại lệ vận hành và xác định người đang giữ thực tế; không chỉ sửa màn hình để che chênh lệch.

## 9. Sản phẩm mẫu: tìm thấy một kiện sau khi đã bồi hoàn

### 9.1. Dữ kiện ban đầu

Doanh nghiệp giả định áp dụng chính sách cho phép giao và thu COD từng phần, với số tiền được phân bổ cố định theo kiện. Không có phí giao bổ sung trong ví dụ.

| Đối tượng | Dữ kiện |
|---|---|
| Đơn hàng DH-071 | Gồm hai kiện K-071A và K-071B |
| Vận đơn VD-071 | Quản lý cả hai kiện trong ví dụ này |
| COD toàn đơn | 1.000.000 đồng |
| Phân bổ COD | K-071A: 600.000 đồng; K-071B: 400.000 đồng |
| Lần giao LG-01 | Chỉ giao K-071A, POD xác nhận đúng kiện; đã thu 600.000 đồng |
| Đối soát K-071A | 600.000 đồng đã được nộp và chuyển cho người bán |
| Khiếu nại KN-071 | Chỉ liên quan K-071B chưa giao, chưa xác định được vị trí |
| Quyết định cũ | Kết luận mất K-071B, đã chi bồi hoàn 350.000 đồng cho người bán, hồ sơ đã đóng |

Khoản bồi hoàn 350.000 đồng là mức đã được phê duyệt trong tình huống giả định, không được suy ra từ COD 400.000 đồng. K-071B chưa giao nên chưa có khoản COD thực thu cho kiện này. Kết quả thành công của K-071A không bị phủ nhận bởi việc mở lại KN-071.

### 9.2. Bằng chứng xuất hiện sau khi đóng

Kho trung chuyển báo phát hiện kiện có nhãn K-071B. Nhân viên gửi ảnh nhãn và một sự kiện quét. Khi xác minh, kho kiểm đếm vật lý, ghi nhận bao gói nguyên vẹn theo kiểm tra bên ngoài, vị trí kệ và người giữ. Việc bao gói bên ngoài nguyên vẹn chưa đủ để khẳng định toàn bộ hàng bên trong không có hư hỏng; mức kiểm tra tiếp theo theo quy trình được phép.

Một bản truyền lại của cùng sự kiện quét đến sau đó. Đồng thời, thiết bị giao nhận đồng bộ trễ một sự kiện “không giao được” từ trước ngày kết luận mất.

Cách xử lý đúng:

1. Gắn bằng chứng tìm thấy vào KN-071, chỉ với phạm vi K-071B.
2. Giữ K-071B tại kho và xác nhận người nhận giữ.
3. Gộp bản truyền lại, không mở thêm chu kỳ.
4. Giữ sự kiện không giao được trong lịch sử LG-01 nếu đúng lần giao đó; không dùng sự kiện nhận muộn để phủ nhận vị trí đã kiểm đếm hiện tại.
5. Phê duyệt mở lại chu kỳ 2 vì căn cứ “không xác định được vị trí kiện” đã thay đổi.
6. Gắn cờ khoản bồi hoàn đã chi để bộ phận có thẩm quyền quyết định tiếp; không tự tạo thu hồi 350.000 đồng.

### 9.3. Phương án được phê duyệt trong ví dụ

Sau khi trao đổi với các bên có quyền quyết định theo thỏa thuận giả định, phương án được chấp thuận là giao tiếp K-071B. Người nhận đồng ý nhận kiện; người bán chấp thuận hoàn trả khoản bồi hoàn 350.000 đồng theo chứng từ điều chỉnh riêng. Việc giao tiếp và khoản hoàn trả đều có phê duyệt, không phát sinh tự động chỉ vì tìm thấy hàng.

Tạo lần giao **LG-02**, chỉ chứa K-071B, COD phải thu là **400.000 đồng**. Nhân viên giao không thu lại 600.000 đồng của K-071A, không thu tổng 1.000.000 đồng và không tự giảm COD xuống 50.000 đồng để bù khoản bồi hoàn.

Sau khi LG-02 giao thành công và đủ chứng từ:

- K-071A giữ nguyên kết quả LG-01 và COD 600.000 đồng đã đối soát.
- K-071B có POD của LG-02; COD thực thu 400.000 đồng được nộp và chuyển người bán qua luồng thu hộ.
- Khoản hoàn trả bồi hoàn 350.000 đồng được đối soát theo chứng từ riêng, tham chiếu giao dịch bồi hoàn cũ.
- Tổng COD người nhận trả cho hai kiện là `600.000 + 400.000 = 1.000.000 đồng`.
- Bồi hoàn ròng sau hoàn trả là `350.000 - 350.000 = 0 đồng` trong ví dụ này.

Hai phép tính trên thuộc hai luồng tiền khác nhau. Bồi hoàn ròng bằng không không làm giảm nghĩa vụ ghi nhận đủ COD đã thu.

### 9.4. Nếu thực thu COD của lần giao mới bị lệch

Giả sử POD LG-02 xác nhận giao K-071B nhưng bảng kê chỉ có 380.000 đồng, thấp hơn mức phải thu 400.000 đồng. Khi đó:

- Trạng thái giao của K-071B dựa trên POD hợp lệ, không bị đổi thành “chưa giao” chỉ vì thiếu tiền.
- Chênh lệch COD là `400.000 - 380.000 = 20.000 đồng`, cần được điều tra theo người thu, chứng từ và tiền nộp.
- Không sửa COD dự kiến thành 380.000 đồng để làm cho bảng kê khớp.
- Không lấy 20.000 đồng từ khoản hoàn trả bồi hoàn để tự xóa chênh lệch.
- KN-071 chưa đạt điều kiện đóng hoàn toàn nếu chính sách yêu cầu xong đối soát. Nếu cho phép bàn giao, phải có hồ sơ chênh lệch riêng và người phụ trách xác nhận nhận việc.

### 9.5. Nếu không được chấp thuận giao tiếp

Nếu các bên không đồng ý giao tiếp, kiện tiếp tục được giữ hoặc chuyển hoàn theo hướng xử lý được duyệt. Không tạo LG-02 và không thu COD 400.000 đồng. Khoản bồi hoàn đã chi được xem xét theo chính sách/thỏa thuận tương ứng, không mặc nhiên bị thu hồi. Hồ sơ có thể kết luận “đã tìm thấy, không giao tiếp” với phương án hàng hóa và tài chính rõ ràng.

Đây là lý do “tìm thấy hàng” không phải một kết quả kết thúc đủ dùng cho mọi trường hợp.

### 9.6. Hồ sơ đầu ra và các lựa chọn thiết kế

Với **nhánh giao thành công và đối soát đủ tại mục 9.3**, sản phẩm nghiệp vụ hoàn chỉnh để kho, giao nhận và đối soát cùng nghiệm thu là:

| Thành phần hồ sơ KN-071, chu kỳ 2 | Nội dung phải chốt |
|---|---|
| Căn cứ mở lại | K-071B đã được kiểm đếm vật lý; liên kết ảnh nhãn, biên nhận giữ, vị trí và người giữ; bản truyền lại được đánh dấu trùng |
| Quyết định bị thay đổi | Thay kết luận mất K-071B bằng kết luận tìm thấy và đã giao tiếp; giữ nguyên bản quyết định cũ cùng chứng từ chi 350.000 đồng |
| Phạm vi không thay đổi | K-071A đã giao tại LG-01; COD 600.000 đồng đã chuyển người bán; không tạo tác vụ thu lại |
| Lệnh hàng được duyệt | Giải phóng K-071B khỏi vị trí giữ để bàn giao cho LG-02; lưu người giao, người nhận và xác nhận thực thi |
| Kết quả giao mới | LG-02 chỉ giao K-071B, có POD hợp lệ; không thay kết quả hay ảnh của LG-01 |
| Kết quả tiền | COD LG-02: phải thu = thực thu = đã nộp = đã chuyển người bán = 400.000 đồng; hoàn trả bồi hoàn 350.000 đồng có chứng từ riêng đã đối soát |
| Điều kiện đóng lại | Đầu mối KN-071 kiểm đủ chứng từ, không còn lệnh hàng mâu thuẫn và nghĩa vụ tiền chưa xử lý trong nhánh này; lưu người duyệt cùng kết luận đã thông báo |

Ba điểm thiết kế quyết định tính đúng của hồ sơ:

1. **Khóa phạm vi ở K-071B và tạo LG-02:** vận đơn chứa hai kiện nhưng chỉ một kiện thay đổi, nên không được mở lại nghĩa vụ giao/thu của K-071A.
2. **Giữ quyết định cũ, thêm chu kỳ 2:** khoản chi cũ phải giải thích được bằng căn cứ tại thời điểm chi; ghi đè sẽ làm mất đường kiểm toán.
3. **Tách phê duyệt hàng khỏi tiền:** tìm thấy hàng không tự tạo quyền giao tiếp hoặc thu hồi bồi hoàn; tách hai luồng giúp kiểm tra độc lập tổng COD 1.000.000 đồng và bồi hoàn ròng 0 đồng.

Nếu rơi vào nhánh thiếu 20.000 đồng tại mục 9.4 hoặc không giao tiếp tại mục 9.5, không sao chép kết quả đóng của bảng này. Phải thay phương án và điều kiện kết thúc theo đúng nhánh, giữ rõ khoản nào còn chờ xử lý.

## 10. Tiêu chí nghiệm thu theo hành vi vận hành

Các tiêu chí dưới đây là ví dụ để BA trao đổi với kho, giao nhận và đối soát trước khi chốt yêu cầu.

| Mã | Điều kiện và thao tác | Kết quả cần quan sát |
|---|---|---|
| AC-01 | Hồ sơ đã đóng; nhân viên được quyền gửi bằng chứng có liên kết đúng kiện | Tạo yêu cầu xem xét lại; giữ nguyên quyết định cũ; chưa tự phát lệnh giao |
| AC-02 | Cùng sự kiện tìm thấy được gửi lại | Bằng chứng được nhận diện trùng; chỉ một chu kỳ mở lại và một tác vụ giữ tương ứng |
| AC-03 | Hai kiện cùng vận đơn, chỉ một kiện được xác minh tìm thấy | Chỉ kiện và phạm vi khiếu nại liên quan thay đổi; kết quả giao và COD của kiện kia giữ nguyên |
| AC-04 | POD đồng bộ trễ chỉ chứng minh giao một kiện | Không chuyển toàn đơn thành giao thành công; gắn POD đúng lần giao và kiện |
| AC-05 | Sự kiện kho cũ đến sau bằng chứng bàn giao mới hợp lệ | Lịch sử bổ sung sự kiện; vị trí hiện tại không bị lùi chỉ theo thời điểm nhận |
| AC-06 | Kiện đã bồi hoàn được tìm thấy | Cảnh báo khoản đã chi; yêu cầu phê duyệt hướng hàng và xử lý tiền; không tự thu hồi |
| AC-07 | Người không có quyền cố phê duyệt mở lại | Không đổi trạng thái chính thức; lưu dấu vết theo chính sách truy cập |
| AC-08 | Kho quét mã bao chứa nhiều kiện nhưng chưa kiểm đếm | Chưa xác nhận từng kiện đều tìm thấy; tạo tác vụ đối chiếu bảng kê/kiểm đếm |
| AC-09 | Một người phê duyệt trong khi người khác dùng dữ liệu cũ để từ chối | Phát hiện xung đột; yêu cầu đọc trạng thái mới; không ghi đè âm thầm |
| AC-10 | Trong ví dụ, LG-02 thu 380.000 thay vì 400.000 đồng | Ghi thiếu 20.000 đồng vào luồng COD; không đổi kết quả POD hoặc tự bù bồi hoàn |
| AC-11 | Thiết bị mất mạng gửi lại yêu cầu đã được xử lý sau khi kết nối | Không tạo thêm lần giao, khoản chi hoặc chu kỳ; hiển thị kết quả đã có để nhân viên tiếp tục |
| AC-12 | Tất cả tác vụ hoàn tất, đủ POD và đối soát | Đóng chu kỳ mới, lưu kết luận đối chiếu quyết định cũ; tra được toàn bộ lịch sử |

Nên kiểm tra thêm trường hợp đang chờ chi bồi hoàn nhưng lệnh chi được thực hiện cùng lúc phát hiện hàng. Kết quả mong muốn là hệ thống nhận biết khoản đã chi và chuyển đúng luồng điều chỉnh, không báo sai rằng tiền đã được giữ thành công.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Chỉ thêm nút “Mở lại”, không có tác vụ đi kèm | Nhầm thao tác giao diện với quy trình; không ai nhận trách nhiệm giữ hàng và xử lý tiền | Đặc tả người nhận, hạn, bằng chứng thực thi và điều kiện kết thúc cho từng tác vụ |
| Ghi đè kết luận cũ bằng kết luận mới | Mất căn cứ giải thích khoản bồi hoàn đã chi và lịch sử trách nhiệm | Giữ phiên bản quyết định cũ; tạo chu kỳ mới và liên kết quyết định thay thế |
| Thấy mã là đánh dấu đã tìm thấy kiện | Nhãn rời, nhãn cũ hoặc mã trên bao có thể gây nhận diện sai, dẫn đến giải phóng nhầm hàng | Đối chiếu danh tính, kiểm đếm vật lý, tình trạng và người giữ đúng cấp kiện |
| Mở lại toàn đơn vì một kiện thay đổi | Đánh đồng đơn với kiện/lần giao, có thể thu lại COD đã thanh toán | Giới hạn KN-071 ở K-071B; giữ kết quả K-071A và chỉ tạo LG-02 cho kiện được duyệt |
| Chờ kết luận cuối rồi mới kiểm soát kiện | Trong lúc xác minh, kiện vẫn bị chia chọn và đưa lên tuyến | Áp dụng biện pháp giữ theo quyền được duyệt; yêu cầu kho xác nhận lệnh đã có hiệu lực, không chỉ đã nhận tin |
| Dùng trạng thái tiền thay cho trạng thái giao | Nhầm thu COD, giao hàng và chuyển tiền người bán; có thể báo đã giao chỉ vì thấy tiền | Xác nhận giao theo POD đúng kiện/lần giao; theo dõi riêng thu, nộp, chuyển tiền và chênh lệch |
| Ưu tiên dữ liệu nhận muộn như dữ liệu đúng hơn | Thời điểm đồng bộ không phản ánh thứ tự bàn giao, khiến vị trí hiện tại bị lùi | Lưu thời điểm xảy ra và nhận; đối chiếu chuỗi bàn giao, nhận diện truyền lại và chuyển mâu thuẫn cho người xác minh |
| Đóng lại ngay khi đã gửi yêu cầu điều chỉnh | Chưa có xác nhận tiền thực sự được xử lý nhưng hồ sơ đã báo xong | Chờ chứng từ hoàn tất hoặc bàn giao tồn đọng theo cơ chế được duyệt, có người nhận và mốc kiểm tra |

## Bài thực hành

Bốn bài dưới đây độc lập, dùng chính sách giả định của từng bài; không cộng tiền hay gộp bằng chứng giữa các bài.

### Bài 1. Sàng lọc bằng chứng đúng phạm vi

KN-301 đã đóng do mất K-301. Ba tài liệu được gửi đến: E1 là bản sao nguyên vẹn ảnh đã dùng để đóng hồ sơ; E2 là biên nhận kiểm đếm mới có mã K-301, ảnh nhãn, kho H-3 và người giữ đã xác nhận; E3 là POD hợp lệ nhưng chỉ ghi K-399 của khách khác. Chưa có phê duyệt giao tiếp hay mở lại.

**Đầu ra:** lập bảng ba dòng E1–E3, ghi giá trị đối với kết luận KN-301, hành động xử lý và phạm vi. Nêu bằng chứng nào cho phép đề nghị mở lại, đồng thời liệt kê hai hành động vẫn chưa được tự thực hiện.

### Bài 2. Nhật ký đến muộn và thiết bị mất kết nối

KN-302 đã đóng do chưa tìm thấy K-302. Hôm nay kho xác minh đúng kiện theo chuỗi sau; các mốc cùng ngày, đồng hồ và chứng từ bàn giao đã được kiểm chứng:

| Sự kiện | Thời điểm xảy ra | Thời điểm hệ thống nhận | Nội dung |
|---|---|---|---|
| EV-A | 08:00 | 10:10 | Quét K-302 tại H-1, gửi muộn do mất mạng |
| EV-B | 09:00 | 09:01 | Bàn giao H-1 sang H-2, bên nhận H-2 xác nhận |
| EV-C | 09:15 | 09:16 | Kiểm đếm đúng K-302 tại H-2; biên nhận giữ được xác nhận |
| EV-A truyền lại | 08:00 | 10:11 | Cùng mã nguồn và nội dung EV-A |

Không có bàn giao nào sau EV-C; chưa có phê duyệt giải phóng kiện. **Đầu ra:** xác định vị trí và người chịu trách nhiệm hiện tại theo dữ kiện, số sự kiện nghiệp vụ phân biệt, cách tiếp nhận hai bản EV-A; viết hai tiêu chí Given–When–Then cho dữ liệu muộn và truyền lại. Nêu cách kho xử lý nếu thiết bị lại mất mạng trước khi nhận được lệnh giải phóng hợp lệ.

### Bài 3. Tách kết quả giao và chênh lệch tiền

KN-303 được mở lại và đã phê duyệt giao tiếp duy nhất K-303 trong LG-303-02. COD phải thu cố định 320.000 đồng, không phí bổ sung. POD đúng kiện/lần giao xác nhận giao thành công. Chứng từ thu, bảng kê và tiền nộp đều ghi 300.000 đồng; chưa chuyển người bán. Bồi hoàn 200.000 đồng đã chi trước đó; chưa có quyết định điều chỉnh. Chính sách bài này không cho đóng hồ sơ khi đối soát còn tồn.

**Đầu ra:** lập bảng riêng cho kết quả giao, COD và bồi hoàn; tính chênh lệch COD; chỉ định tác vụ tiếp theo cho đối soát và người phụ trách khiếu nại; kết luận có được đóng lại hay không, kèm lý do.

### Bài 4. Thiết kế xử lý tổng hợp khi lệnh chi có thể đã thực hiện

Hồ sơ KN-208 được đóng do chưa tìm thấy kiện K-208B của đơn DH-208. Đơn gồm hai kiện, chung vận đơn VD-208 trong tình huống này:

- K-208A đã giao trong LG-208-01, POD hợp lệ; COD 450.000 đồng đã thu và chuyển người bán.
- K-208B chưa giao, COD phân bổ 250.000 đồng; chưa thu khoản nào.
- Bồi hoàn cho K-208B là 220.000 đồng, đã duyệt nhưng đang chờ chi.
- Kho gửi sự kiện EV-55 báo tìm thấy K-208B. Cùng EV-55 được gửi lại lần thứ hai vì thiết bị không nhận được phản hồi.
- Nhân viên kho đã kiểm đếm đúng K-208B, lập biên nhận giữ, ảnh nhãn và tình trạng; kiện đang ở vị trí chờ quyết định.
- Thiết bị giao nhận đồng bộ trễ POD của LG-208-01. POD chỉ chứng minh K-208A đã giao, không có K-208B.
- Bộ phận tài chính chưa xác nhận có chặn được lệnh chi 220.000 đồng hay không.
- Chưa có phê duyệt giao tiếp, hoàn hay điều chỉnh bồi hoàn.

Hãy trả lời:

1. Những dữ kiện nào đủ để đề nghị mở lại? POD đến muộn có làm K-208B thành đã giao không?
2. Cần mở bao nhiêu chu kỳ xử lý mới từ hai lần nhận EV-55?
3. Việc gì phải làm với kiện và lệnh chi trước khi xác định phương án cuối?
4. Nếu sau đó được duyệt giao tiếp, COD của lần giao mới là bao nhiêu? Có được trừ bồi hoàn đang chờ chi không?
5. Nếu phát hiện khoản 220.000 đồng thực tế đã chi trước khi yêu cầu chặn có hiệu lực, quy trình phải thay đổi thế nào?

Ngoài năm câu trả lời trên, hãy lập bảng tác vụ ghi rõ đơn vị chủ trì, bằng chứng hoàn tất và điều kiện đóng lại. Chính sách bài này yêu cầu hoàn tất cả hàng hóa và đối soát tiền trước khi đóng; việc giao tiếp chỉ được thực hiện khi có đủ phê duyệt và thỏa thuận liên quan.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.**

| Tài liệu | Giá trị và hành động | Phạm vi |
|---|---|---|
| E1 | Không có nội dung mới; ghi nhận truyền lại và liên kết bản gốc, không tạo thêm chu kỳ | KN-301/K-301 |
| E2 | Làm thay đổi căn cứ chưa tìm thấy; đề nghị mở lại theo thẩm quyền và duy trì giữ kiện đã xác nhận | Chỉ K-301 và vấn đề mất kiện trong KN-301 |
| E3 | Không chứng minh điều gì về K-301; không dùng làm căn cứ đảo kết luận, không sao chép POD của khách khác vào đầu ra chia sẻ | Không mở rộng KN-301 sang K-399 |

E2 đủ cho đề nghị xem xét lại vì nối được kiện vật lý với người giữ hiện tại. Chưa được tự giao tiếp và chưa được tự đảo/thu hồi bồi hoàn: cả hai cần phê duyệt riêng, không phát sinh từ việc nhận bằng chứng.

**Bài 2.** Vị trí hiện tại là H-2, trách nhiệm thuộc bên giữ theo biên nhận EV-C tại H-2; đề không cung cấp tên cá nhân nên không tự gán tên. Có ba sự kiện nghiệp vụ phân biệt EV-A, EV-B, EV-C và bốn lần tiếp nhận. Bản EV-A nhận lúc 10:11 chỉ bổ sung nhật ký tiếp nhận, không tạo thêm tác vụ hay chu kỳ.

- **Given** K-302 đã có EV-B và EV-C hợp lệ tại H-2, **When** EV-A xảy ra lúc 08:00 đến lúc 10:10, **Then** bổ sung lịch sử ở H-1 nhưng vị trí hiện tại vẫn là H-2, vì thứ tự nhận không thay thế chuỗi bàn giao.
- **Given** EV-A đã được tiếp nhận, **When** cùng mã nguồn/nội dung được gửi lại lúc 10:11, **Then** liên kết bản truyền lại, giữ ba sự kiện phân biệt và không tạo thêm lần mở lại, vì đây không phải một lần phát hiện hàng độc lập.

Kho tiếp tục giữ kiện và dùng cách ghi nhận dự phòng được duyệt khi mất mạng; không thấy lệnh trên thiết bị không có nghĩa đã được giải phóng. Khi có mạng, đối chiếu chỉ thị còn hiệu lực trước khi bàn giao.

**Bài 3.**

| Luồng | Kết quả và xử lý |
|---|---|
| Giao hàng | Ghi giao thành công K-303 tại LG-303-02 theo POD, không sửa về chưa giao vì thiếu tiền |
| COD | Phải thu 320.000 đồng; thực thu và đã nộp 300.000 đồng; chưa chuyển người bán; thiếu `320.000 - 300.000 = 20.000 đồng` cần đối soát xác minh nguyên nhân và trách nhiệm |
| Bồi hoàn | Giữ giao dịch đã chi 200.000 đồng; trình người có quyền quyết định điều chỉnh, không trừ tự động 20.000 đồng vào khoản này |

Đối soát kiểm tra chứng từ thu, người thu và nghĩa vụ còn thiếu; người phụ trách KN-303 theo dõi tác vụ COD và quyết định bồi hoàn, thu nhận chứng từ kết thúc. Chưa được đóng lại vì chính sách bài yêu cầu hoàn tất đối soát, trong khi chênh lệch và phương án bồi hoàn còn mở; cũng chưa đủ căn cứ để quy ngay lỗi cho nhân viên hay người nhận.

**Bài 4.** Đối chiếu lần lượt năm câu hỏi:

1. Kiểm đếm vật lý và bộ bằng chứng giữ K-208B đủ làm thay đổi căn cứ chưa tìm thấy hàng, vì vậy đủ để đề nghị mở lại xác minh và xử lý. POD chỉ thuộc K-208A; việc đồng bộ muộn không mở rộng phạm vi của POD.
2. Chỉ một chu kỳ mới sau phê duyệt. Hai lần nhận cùng EV-55 là một sự kiện được truyền lại, không phải hai lần tìm thấy độc lập.
3. Giữ kiện theo biên nhận, kiểm tra lệnh giữ đã có hiệu lực trong luồng chia chọn; đồng thời yêu cầu bộ phận có thẩm quyền kiểm tra/chặn khoản chưa chi. Chưa có xác nhận của tài chính thì phải ghi “chờ xác nhận”, không ghi “đã dừng chi”.
4. Nếu phương án giao tiếp và điều kiện thu từng phần được chấp thuận, COD cho K-208B là 250.000 đồng. Không thu lại 450.000 đồng và không tự trừ 220.000 đồng. Khoản chờ chi được hủy hoặc điều chỉnh chỉ theo phê duyệt phù hợp.
5. Đổi luồng xử lý khoản tiền sang “đã chi, cần xem xét điều chỉnh”, giữ giao dịch gốc và xin quyết định về khoản bồi hoàn theo chính sách/thỏa thuận. Không báo đã chặn thành công, không tự tạo khoản thu hồi hoặc tự bù với COD.

Bảng tác vụ tối thiểu cho Bài 4:

| Tác vụ | Đơn vị chủ trì | Bằng chứng hoàn tất / điều kiện đạt |
|---|---|---|
| Kiểm soát K-208B | Kho đang giữ | Biên nhận giữ đúng kiện, vị trí và người nhận trách nhiệm; không còn lệnh tuyến mâu thuẫn |
| Xác minh EV-55 và mở lại | Đầu mối tra soát, người phê duyệt | Hai lần nhận cùng EV-55 được gộp; một chu kỳ mới có quyết định mở lại, phạm vi chỉ K-208B |
| Kiểm tra khoản 220.000 đồng | Tài chính | Xác nhận đã chặn khoản chưa chi hoặc chứng từ đã chi; chọn đúng luồng hủy/điều chỉnh theo phê duyệt, không dùng trạng thái màn hình cũ |
| Phê duyệt hướng hàng và tiền | Vai trò có quyền theo hợp đồng/chính sách | Quyết định giao tiếp hoặc hoàn/giữ khác, cùng phương án bồi hoàn; nếu chưa có thì kiện chưa được tự lên tuyến |
| Thực hiện và đóng lại | Giao nhận, đối soát, đầu mối khiếu nại | Có chứng từ kết quả hàng theo phương án được duyệt; nếu giao tiếp thì có lần giao mới, POD K-208B, COD 250.000 đồng được đối soát; khoản bồi hoàn xử lý xong theo nhánh thực tế, giữ nguyên kết quả K-208A |

Chỉ đóng lại sau khi các nghĩa vụ hàng và tiền của nhánh đã chọn hoàn tất. Điều kiện này ngăn việc coi “đã gửi yêu cầu chặn chi” hoặc “đã tạo lệnh giao” là kết quả thực hiện.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một bằng chứng đủ để đề nghị mở lại vẫn có thể chưa đủ để đảo kết luận cũ?
2. Trường hợp nào cần hồ sơ mới có liên kết thay vì mở lại vấn đề đã đóng?
3. Tại sao không dùng thời điểm hệ thống nhận để tự xác định vị trí hiện tại của kiện?
4. Mã sự kiện nguồn khác nhau nhưng cùng kho và cùng mã kiện có nhất thiết là quét trùng không?
5. Bằng chứng nào phân biệt “đã gửi yêu cầu giữ hàng” với “kiện đang được giữ thực tế”?
6. Nếu cho phép đóng tra soát khi đối soát còn mở, giao diện và trách nhiệm bàn giao cần thể hiện gì?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. Bằng chứng ban đầu chỉ cần cho thấy căn cứ cũ đáng xem xét lại; kết luận mới còn cần xác minh nguồn, đúng đối tượng và đối chiếu mâu thuẫn. Ví dụ ảnh nhãn tại kho có thể kích hoạt kiểm tra nhưng chưa thay thế kiểm đếm và xác nhận người giữ.
2. Khi phát sinh vấn đề hoặc tổn thất khác, như kiện tìm thấy rồi bị hư hỏng thêm ở lần giao mới. Hồ sơ mới giữ phạm vi và trách nhiệm riêng nhưng liên kết hồ sơ cũ để không chi hai lần cho cùng tổn thất.
3. Thiết bị có thể lưu sự kiện lúc mất mạng rồi gửi sau khi hàng đã bàn giao đi. Cần thời điểm thực tế đã kiểm chứng và chuỗi bàn giao để không kéo hàng trở lại vị trí quá khứ trên hệ thống.
4. Không. Có thể là hai lần kiểm kê thật; phải kiểm tra nguồn, nội dung, thời điểm và mục đích nghiệp vụ theo quy tắc nhận diện trùng. Gộp chỉ theo mã kiện và kho có thể xóa mất một lần bàn giao hay kiểm kê cần thiết.
5. Cần xác nhận người nhận giữ, vị trí, thời điểm, danh tính kiện và hiệu lực chặn luồng chia chọn/giao tiếp. Thông báo đã gửi chỉ chứng minh yêu cầu được phát đi, chưa chứng minh hàng đã bị kiểm soát.
6. Phải nêu rõ tra soát đã kết luận nhưng đối soát còn mở, liên kết hồ sơ tiền, khoản còn tồn, người nhận trách nhiệm và mốc theo dõi theo chính sách. Nếu chưa có bên nhận việc thì chưa đáp ứng điều kiện bàn giao, không được hiển thị như mọi nghĩa vụ đã xong.

</details>

## Checklist nghiệm thu

- [ ] Yêu cầu mở lại nối đúng hồ sơ, vấn đề, kiện và lần giao; kết quả kiện không liên quan không bị đổi.
- [ ] Bằng chứng có nguồn, người tạo, thời điểm xảy ra và thời điểm nhận; quan hệ bổ sung/đính chính/trùng được giải thích.
- [ ] Quyết định cũ và chứng từ bồi hoàn đã chi còn truy xuất được sau khi tạo chu kỳ mới.
- [ ] Chỉ người có quyền mới phê duyệt mở lại; cập nhật đồng thời từ dữ liệu cũ bị phát hiện, không ghi đè âm thầm.
- [ ] Kiện tìm thấy có kiểm đếm, vị trí, người giữ và xác nhận lệnh giữ có hiệu lực trước khi giải phóng.
- [ ] Gửi lại một sự kiện không tạo thêm chu kỳ, lần giao, lệnh giữ hoặc tác động thu/chi trùng.
- [ ] Sự kiện cũ đồng bộ sau không làm lùi vị trí đã xác minh; quy trình mất mạng không tự bỏ qua phê duyệt.
- [ ] Giao một phần được nghiệm thu theo POD từng kiện/lần giao; số COD của phần đã thu không bị thu lại.
- [ ] COD phải thu, thực thu, đã nộp và đã chuyển người bán được đối chiếu; chênh lệch có hồ sơ và người xử lý riêng.
- [ ] Bồi hoàn chờ chi và đã chi có nhánh xử lý khác nhau; không tự thu hồi hay bù COD khi chưa được phép.
- [ ] Đóng lại dựa trên chứng từ hoàn tất hoặc bàn giao tồn đọng được chính sách cho phép, có người nhận và mốc kiểm tra.
- [ ] Hồ sơ/ảnh chia sẻ chỉ chứa dữ liệu đúng phạm vi và đúng quyền của người nhận, không lộ POD của khách khác.

## 11. Tóm tắt

Mở lại khiếu nại là mở một chu kỳ trách nhiệm mới trên nền lịch sử cũ, không phải xóa kết luận trước. Cần xác minh bằng chứng có thực sự mới và có liên quan, khóa đúng phạm vi kiện/lần giao, kiểm soát hàng đang giữ, rồi tách bạch xử lý vận hành với COD và bồi hoàn.

Một thiết kế tốt giúp trả lời được bốn câu hỏi bất cứ lúc nào: **kết luận đang dựa vào bằng chứng nào, kiện đang do ai giữ, ai được quyết định bước tiếp theo và còn khoản tiền nào chưa khép lại**.

## Tài liệu tham khảo

Các liên kết dưới đây dẫn tới trang chủ chính thức để tra cứu tài liệu theo tên; cần chọn đúng quốc gia, dịch vụ và phiên bản áp dụng. Quy trình của một hãng không phải quy tắc mở lại hay thời hạn chung cho mọi doanh nghiệp.

1. [GS1 — EPCIS và Core Business Vocabulary (CBV)](https://www.gs1.org/)
   Tra cứu chuẩn mô tả sự kiện chuỗi cung ứng, thời điểm sự kiện/ghi nhận, địa điểm và bước nghiệp vụ để phân tích bằng chứng quét mã đến trễ hoặc đính chính.
2. [FedEx — Claims và hướng dẫn hồ sơ khiếu nại](https://www.fedex.com/)
   Tra cứu mục Claims của dịch vụ áp dụng về giấy tờ hỗ trợ, theo dõi hồ sơ và yêu cầu xem xét khi có thông tin bổ sung; không suy ra quyền tự thu hồi bồi hoàn.
3. [UPS — Claims Support](https://www.ups.com/)
   Tra cứu hỗ trợ khiếu nại, tài liệu chứng minh và bước xử lý tiếp theo khi không đồng ý kết quả; dùng để đối chiếu yêu cầu bằng chứng và đầu mối chịu trách nhiệm.
