# Xác định ranh giới batch, streaming và xử lý theo sự kiện

Một pipeline chạy khi có tệp mới không nhất thiết là streaming. Một hệ thống đọc thông điệp liên tục cũng chưa chắc thực hiện một hành động nghiệp vụ cho từng thông điệp. Nếu gộp tất cả vào nhãn “thời gian thực”, nhóm dễ chọn mức phức tạp lớn hơn nhu cầu hoặc cam kết độ mới mà toàn tuyến không đáp ứng được.

**Batch và streaming mô tả cách tổ chức xử lý tập dữ liệu; xử lý theo sự kiện nhấn mạnh việc một sự kiện kích hoạt hoặc dẫn đến phản ứng.** Những cách nhìn này có thể kết hợp trong cùng kiến trúc. Xác định đúng ranh giới giúp lựa chọn đường dữ liệu, trạng thái, cơ chế khôi phục và cách công bố kết quả.

Trong chương kiến trúc dữ liệu của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Phân biệt tập dữ liệu hữu hạn, đầu vào liên tục và cơ chế kích hoạt.
- Chọn chế độ xử lý theo nhu cầu độ trễ, tính đầy đủ và khả năng vận hành.
- Hiểu tác động của thời gian sự kiện, dữ liệu đến muộn, trùng lặp và thứ tự.
- Thiết kế hợp đồng tại điểm chuyển giữa các chế độ.
- Kết hợp đường cập nhật nhanh với đối soát hoặc tái xử lý theo lô.

## 1. Tách các trục quyết định

Một kiến trúc cần trả lời nhiều câu hỏi độc lập:

| Trục | Câu hỏi | Ví dụ lựa chọn |
| --- | --- | --- |
| Phạm vi đầu vào | Lần xử lý có tập đầu vào được giới hạn không? | Một snapshot, một khoảng ngày, một luồng tiếp tục đến |
| Cơ chế thực thi | Tính toán trên cả tập hay duy trì tiến độ khi dữ liệu đến? | Batch, lô nhỏ liên tiếp, xử lý luồng |
| Kích hoạt | Điều gì khiến công việc bắt đầu hoặc phản ứng? | Lịch, thao tác, tệp hoàn tất, sự kiện nghiệp vụ |
| Ngữ nghĩa thời gian | Kết quả được quy về thời điểm nào? | Thời gian nghiệp vụ, thời gian nguồn, thời gian xử lý |
| Trạng thái kết quả | Kết quả còn thay đổi hay đã được chốt theo quy tắc? | Tạm thời, đã chốt, điều chỉnh sau chốt |
| Mục tiêu đầu cuối | Người dùng cần nhận kết quả khi nào? | Trước cuộc họp sáng, trong vài phút, trước hành động tiếp theo |

“Có broker”, “có API” hoặc “chạy mỗi phút” không tự xác định toàn bộ các trục này. Một broker có thể lưu thông điệp để một công việc theo lô đọc định kỳ. Một API có thể được gọi hằng đêm để lấy snapshot.

## 2. Batch: xử lý một phạm vi hữu hạn

Batch xử lý một tập dữ liệu được giới hạn cho lần chạy, chẳng hạn:

- Tệp đối tác đã giao hoàn tất.
- Snapshot của một bảng.
- Những bản ghi trong khoảng ngày đã chọn.
- Tập thay đổi từ vị trí nguồn A đến vị trí nguồn B.

Công việc có thể được chạy theo lịch, do người vận hành yêu cầu hoặc khi có sự kiện báo dữ liệu sẵn sàng. Vì vậy, batch không đồng nghĩa với “chỉ chạy mỗi đêm”.

### 2.1. Ưu điểm thường gặp

Một phạm vi đầu vào rõ giúp việc chạy lại, kiểm tra và đối soát dễ tổ chức hơn. Tài nguyên có thể được cấp cho thời gian chạy cần thiết thay vì luôn duy trì, tùy nền tảng. Batch phù hợp với báo cáo định kỳ, nạp lịch sử và những phép tính cần đọc một tập lớn.

Tuy vậy, batch không tự bảo đảm đầu vào đầy đủ hoặc nhất quán. Một tác vụ bắt đầu lúc 02:00 vẫn có thể nhận thiếu tệp của nguồn. Một truy vấn quét bảng đang thay đổi cũng cần cơ chế phù hợp nếu yêu cầu ảnh chụp nhất quán.

### 2.2. Batch tăng dần

Không phải mọi batch đều quét lại toàn bộ lịch sử. Batch tăng dần xử lý phần mới hoặc phần bị ảnh hưởng kể từ một mốc. Khi thiết kế cần xác định:

- Mốc đọc là thời gian, phiên bản hay vị trí nguồn nào?
- Bản ghi sửa và xóa được phát hiện ra sao?
- Dữ liệu đến muộn có yêu cầu đọc chồng hoặc cập nhật lại ngày cũ không?
- Lần chạy lại ghi đầu ra bằng cách nào để không tạo trùng?

Cửa sổ batch theo thời gian tiếp nhận có thể tác động đến nhiều ngày nghiệp vụ. Không nên mặc định bản ghi nhận hôm nay chỉ làm thay đổi kết quả hôm nay.

## 3. Streaming: xử lý dữ liệu đang tiếp tục đến

Streaming xử lý đầu vào được xem là không có điểm kết thúc cố định trong quá trình hoạt động. Hệ thống thường duy trì tiến độ và có thể duy trì trạng thái, chẳng hạn tổng trong một cửa sổ hoặc phiên bản mới nhất của mỗi thực thể.

Bộ máy có thể xử lý từng bản ghi hoặc tổ chức thành những lô nhỏ tùy thiết kế. Việc dùng lô nhỏ bên trong không làm mất ngữ nghĩa xử lý một luồng liên tục; đồng thời, chỉ lặp một tác vụ theo lịch rất ngắn chưa tự tạo ra đầy đủ khả năng của một hệ thống xử lý luồng.

### 3.1. Khi streaming tạo giá trị

Streaming đáng cân nhắc khi dữ liệu mới cần liên tục ảnh hưởng đến kết quả và độ trễ của batch phù hợp không đáp ứng được nhu cầu. Ví dụ:

- Theo dõi đơn đang chờ xử lý để nhóm vận hành phản ứng trong vài phút.
- Cập nhật trạng thái hiện hành của thiết bị hoặc thực thể.
- Phát hiện điều kiện cần chú ý trong chuỗi sự kiện đang diễn ra.
- Duy trì một mô hình phục vụ khi nguồn có thay đổi liên tục.

Nhu cầu phải được diễn đạt bằng độ trễ đầu cuối và hậu quả khi chậm. Một bảng cập nhật liên tục nhưng giao diện chỉ làm mới mỗi giờ có thể không đáp ứng điều người dùng mong đợi.

### 3.2. Trách nhiệm vận hành tăng thêm

Streaming có thể cần quản lý:

- Tiến độ đọc và khả năng phát lại của nguồn.
- Trạng thái xử lý cùng checkpoint phù hợp.
- Dữ liệu đến muộn và chính sách giữ trạng thái.
- Thứ tự thay đổi theo khóa.
- Mức chênh lệch giữa dữ liệu đã đến và dữ liệu đã xử lý.
- Đích ghi có thể cập nhật, nhận lại hoặc nhận kết quả điều chỉnh.
- Phục hồi sau gián đoạn mà không làm sai đầu ra.

Một luồng có thể không cần trạng thái nghiệp vụ phức tạp nếu chỉ chuẩn hóa từng bản ghi độc lập. Tuy nhiên, nó vẫn cần kiểm soát tiến độ, lỗi, ghi đầu ra và việc nhận lại dữ liệu.

## 4. Xử lý theo sự kiện: phản ứng khi điều gì đó xảy ra

Một sự kiện mô tả một điều đã xảy ra hoặc một thay đổi mà bên phát công bố. Ví dụ: đơn đã được tạo, tệp đã được giao hoàn tất hoặc một đợt dữ liệu đã sẵn sàng.

Trong kiến trúc theo sự kiện, sự kiện dẫn đến một phản ứng của bên nhận. Phản ứng có thể là:

- Chạy một batch trên tệp vừa giao.
- Cập nhật trạng thái của một mô hình dữ liệu.
- Phát một sự kiện khác sau khi kết quả đã được công bố.
- Ghi nhận điều kiện để một luồng công việc tiếp tục.

Cần phân biệt sự kiện với mệnh lệnh. “Đơn đã được tạo” mô tả việc xảy ra; “hãy tạo đơn” yêu cầu một hành động. Hệ thống có thể dùng cả hai, nhưng cách đặt hợp đồng và xử lý lặp cần phản ánh đúng ý nghĩa.

### 4.1. Bốn tổ hợp thường gặp

| Tình huống | Kích hoạt | Cách xử lý | Điều cần hiểu |
| --- | --- | --- | --- |
| Báo cáo lúc 06:00 | Theo lịch | Batch | Lịch không tự chứng minh nguồn đã giao đủ |
| Xử lý tệp khi có dấu hiệu hoàn tất | Theo sự kiện | Batch | Sự kiện kích hoạt một tập hữu hạn |
| Cập nhật mô hình đơn hiện hành | Nhận thay đổi liên tục | Streaming hoặc lô nhỏ liên tiếp phù hợp | Cần phiên bản, trạng thái và khôi phục |
| Công bố sự kiện sau khi bảng ngày sẵn sàng | Kết quả của một batch | Batch tạo đầu ra rồi phát tín hiệu | Bên nhận cần biết phạm vi và phiên bản đã sẵn sàng |

Một kiến trúc có thể chứa cả bốn mà vẫn có ranh giới rõ. Tên chế độ không thay thế hợp đồng giữa các thành phần.

### 4.2. Sự kiện cần mang đủ ngữ cảnh

Một thông điệp có thể cần:

```text
event_id          định danh để nhận biết sự kiện và lần gửi lại
event_type        loại sự kiện theo hợp đồng
subject_id        thực thể hoặc phạm vi liên quan
occurred_at       thời điểm sự kiện xảy ra theo nguồn
schema_version    phiên bản cấu trúc
source_version    phiên bản thực thể, nếu sự kiện biểu thị thay đổi trạng thái
payload           nội dung hoặc tham chiếu dữ liệu được phép sử dụng
```

Nếu sự kiện chỉ chứa tham chiếu, cần xác định dữ liệu được tham chiếu tồn tại bao lâu và bên nhận được đọc phiên bản nào. Một sự kiện cũ không nên trỏ mơ hồ vào “tệp mới nhất” nếu bên nhận phải tái hiện lần giao trước đó.

## 5. Chọn ranh giới từ yêu cầu sử dụng

Một trình tự lựa chọn có thể là:

1. Xác định hành động hoặc quyết định cần hỗ trợ.
2. Đặt mục tiêu độ trễ đầu cuối và cách đo.
3. Kiểm tra nguồn có cung cấp dữ liệu với nhịp tương ứng không.
4. Xác định kết quả cần tạm thời hay phải đầy đủ theo một mốc chốt.
5. Phân tích cập nhật, xóa, trùng, thứ tự và dữ liệu đến muộn.
6. Chọn chế độ đơn giản nhất có thể đáp ứng các điều kiện đó trong năng lực vận hành.
7. Thiết kế đường đối soát, khôi phục và tái xử lý.

| Nhu cầu | Hướng ban đầu đáng xem xét | Câu hỏi cần xác minh |
| --- | --- | --- |
| Bảng so sánh cho cuộc họp sáng | Batch | Dữ liệu có đầy đủ trước giờ công bố không? |
| Nạp tệp đối tác ngay khi hoàn tất | Sự kiện kích hoạt batch | Tín hiệu hoàn tất đáng tin và nhận lại ra sao? |
| Trạng thái đơn cần mới trong vài phút | Streaming hoặc batch tăng dần đủ nhanh | Độ trễ nguồn, tải và phục hồi có đáp ứng không? |
| Tái tính lịch sử dài | Batch hoặc xử lý hữu hạn từ bộ máy hỗ trợ | Đầu vào, phiên bản logic và công suất còn đủ không? |
| Phản ứng với sự kiện nghiệp vụ | Xử lý theo sự kiện | Định danh, thứ tự, tác dụng lặp và kết quả thất bại được xử lý thế nào? |

Nếu batch tăng dần mỗi hai phút đáp ứng được một nhu cầu năm phút với đủ biên và bằng chứng đo, không có lý do mặc định phải thay bằng một luồng trạng thái phức tạp. Nếu tải tăng hoặc thời gian chờ không còn phù hợp, có thể xem lại quyết định.

## 6. Ngữ nghĩa thời gian quyết định kết quả

### 6.1. Thời gian sự kiện và thời gian xử lý

Thời gian sự kiện thường phản ánh lúc điều xảy ra theo hợp đồng nguồn. Thời gian xử lý phản ánh lúc hệ thống thực hiện tính toán. Ngoài ra còn có thời gian nền tảng tiếp nhận và thời gian kết quả được công bố.

Một sự kiện xảy ra lúc 10:04 có thể đến hệ thống lúc 10:06. Nếu tính theo thời gian xử lý, nó có thể rơi vào khoảng khác với khi tính theo thời gian sự kiện. Cả hai cách có thể phục vụ mục đích khác nhau, nhưng phải được chọn và mô tả rõ.

Độ trễ dữ liệu cần phân biệt với thời gian chạy tác vụ. Một tác vụ xử lý trong một giây vẫn có thể đang xử lý dữ liệu bị chậm từ nhiều giờ trước.

### 6.2. Cửa sổ không tự làm dữ liệu đầy đủ

Với đầu vào liên tục, một phép tổng hợp thường cần phạm vi như cửa sổ năm phút hoặc ngày nghiệp vụ. Việc thời gian đồng hồ đã qua cuối cửa sổ không chứng minh mọi sự kiện của cửa sổ đã đến.

Cần xác định:

- Kết quả được cập nhật trong thời gian nào?
- Dữ liệu đến muộn trong phạm vi nào còn được áp dụng trực tiếp?
- Khi nào được công bố một phiên bản đã chốt theo quy tắc?
- Dữ liệu đến sau đó được bỏ có theo dõi, cách ly hay điều chỉnh bằng đường khác?
- Người dùng phân biệt kết quả tạm thời và kết quả chốt như thế nào?

### 6.3. Watermark là cơ chế tiến độ, không phải sự bảo đảm tuyệt đối

Trong xử lý luồng, watermark thường là một cách biểu thị tiến độ theo thời gian sự kiện để bộ máy quyết định về cửa sổ, dữ liệu đến muộn hoặc trạng thái. Ý nghĩa cụ thể phụ thuộc bộ máy và cấu hình.

Không nên coi watermark là bằng chứng rằng không bao giờ còn sự kiện cũ hơn xuất hiện. Cần hiểu chính sách xử lý những sự kiện đó, tác động của một nhánh nguồn chậm hoặc không có dữ liệu, cùng cơ chế giữ hoặc dọn trạng thái.

Thời hạn chốt theo giờ tiếp nhận của nghiệp vụ và watermark của bộ máy là hai khái niệm khác nhau. Nếu kết hợp chúng, thiết kế cần giải thích mối quan hệ thay vì dùng cùng một tên cho cả hai.

## 7. Ví dụ: kết quả cập nhật và điều chỉnh sau chốt

Ví dụ này dùng sự kiện thanh toán giả định, chỉ để minh họa tổng giá trị theo sự kiện; không phải định nghĩa doanh thu kế toán. Nguồn quy định mỗi `event_id` là một sự kiện độc lập, không có hoàn trả trong tập dữ liệu này. Khi gửi lại cùng `event_id`, nội dung nghiệp vụ giống nhau.

Tất cả thời gian dùng cùng múi giờ. Cửa sổ nghiệp vụ là từ 10:00, bao gồm điểm đầu, đến 10:05, không bao gồm điểm cuối.

| Lần nhận | event_id | Thời gian sự kiện | Thời gian tiếp nhận | Giá trị VND |
| --- | --- | --- | --- | ---: |
| R1 | E01 | 10:01 | 10:01 | 100.000 |
| R2 | E01 | 10:01 | 10:03 | 100.000 |
| R3 | E02 | 10:04 | 10:06 | 200.000 |
| R4 | E03 | 10:03 | 10:12 | 50.000 |

R2 là lần nhận lại của E01. E02 và E03 thuộc cửa sổ theo thời gian sự kiện dù đến sau 10:05.

Giả sử sản phẩm có hai cách công bố:

- Kết quả tạm thời được cập nhật khi sự kiện hợp lệ đến.
- Một phiên bản chốt theo hạn tiếp nhận được tạo lúc 10:10; dữ liệu đến sau hạn không làm thay đổi âm thầm phiên bản này mà đi qua quy trình điều chỉnh.

### 7.1. Tự tính trước khi đối chiếu

Hãy xác định tổng đã biết lúc 10:05, lúc 10:07, phiên bản chốt lúc 10:10 và kết quả sau khi điều chỉnh bằng E03.

**Đối chiếu:**

- Lúc 10:05, E01 được tính một lần: 100.000 VND.
- Lúc 10:07, đã có E01 và E02: 300.000 VND.
- Phiên bản chốt theo hạn tiếp nhận lúc 10:10 có giá trị 300.000 VND.
- E03 đến lúc 10:12 được xử lý qua đường điều chỉnh; kết quả được điều chỉnh là `300.000 + 50.000 = 350.000 VND`.

Nếu cộng mọi lần nhận mà không khử trùng, tổng sau R4 là 450.000 VND và bị thừa 100.000 VND. Nếu dùng thời gian tiếp nhận để chọn cửa sổ 10:00–10:05, E02 và E03 sẽ không được tính vào cửa sổ này, khác định nghĩa theo thời gian sự kiện.

Phiên bản chốt 300.000 VND là kết quả theo hạn tiếp nhận đã công bố; nó không được mô tả là đã chứa mọi sự kiện nghiệp vụ của cửa sổ. Quy trình điều chỉnh có thể tạo phiên bản mới và giữ liên kết đến lần công bố cũ theo yêu cầu sản phẩm.

### 7.2. Bài học về ranh giới chế độ

Một đường streaming có thể cung cấp các giá trị tạm thời nhanh. Một batch đối soát sau đó có thể đọc tập sự kiện đã nhận, khử trùng và tạo phiên bản điều chỉnh. Cả hai cần dùng cùng định nghĩa cửa sổ và định danh, hoặc có quy tắc chuyển đổi rõ.

Không nên mặc định batch luôn “đúng hơn”. Batch cũng sai nếu thiếu sự kiện, dùng sai grain hoặc lấy mốc thời gian khác. Vai trò của đối soát là áp dụng hợp đồng và kiểm tra trên một phạm vi được xác định, không phải chỉ chạy bằng chế độ khác.

## 8. Trùng lặp, thứ tự và tác dụng lặp

### 8.1. Trùng sự kiện khác cập nhật thực thể

Hai lần nhận cùng `event_id` có thể là sự kiện gửi lại. Hai sự kiện khác ID có thể là hai hành động hợp lệ trên cùng một đơn. Không nên khử trùng chỉ theo `order_id` nếu cần giữ nhiều hành động của đơn đó.

Đối với luồng thay đổi trạng thái, khóa thực thể và phiên bản nguồn thường quan trọng. Nếu phiên bản 5 đến trước phiên bản 4, bảng hiện hành không nên lùi về phiên bản 4 chỉ vì nó đến sau. Điều này khác với một phép cộng các sự kiện độc lập.

Nếu cùng định danh và phiên bản nhưng khác nội dung, cần phát hiện vi phạm hợp đồng thay vì tùy ý chọn một bản ghi rồi coi dữ liệu đã được sửa.

### 8.2. Định nghĩa phạm vi idempotent

Một thao tác idempotent có thể được thực hiện lại theo cùng điều kiện mà không tạo thêm tác dụng ngoài ý muốn. Với pipeline dữ liệu, ví dụ là ghi lại cùng tập sự kiện nhưng tổng không tăng thêm vì nhận trùng.

Cần xác định khóa, phạm vi và thời hạn bảo vệ. Nếu thông tin khử trùng chỉ giữ một ngày nhưng nguồn có thể gửi lại dữ liệu cũ hơn, kết quả có thể bị trùng sau khi trạng thái khử trùng đã hết hạn.

Cập nhật một bảng và gửi một thông báo ra hệ thống khác là hai tác dụng. Không nên suy ra rằng bảo đảm của bộ máy xử lý tự bao phủ cả tác dụng bên ngoài nếu giao thức tích hợp chưa cung cấp điều đó.

### 8.3. Bảo đảm phải được xem từ đầu đến cuối

Cần xét đồng thời:

- Nguồn có gửi lại hoặc mất bản ghi trong điều kiện nào?
- Vị trí đọc và đầu ra được phối hợp ra sao?
- Đích ghi có nhận lại cùng bản ghi hoặc phiên bản không?
- Khi lỗi giữa ghi dữ liệu và xác nhận thông điệp, hệ thống tiếp tục thế nào?
- Các hành động bên ngoài có định danh yêu cầu và cơ chế chống lặp không?

Một nhãn như “exactly once” trong một thành phần không tự chứng minh mọi kết quả nghiệp vụ của toàn tuyến chỉ xảy ra đúng một lần. Phạm vi bảo đảm phải được hiểu theo cơ chế cụ thể.

## 9. Thiết kế điểm chuyển giữa các chế độ

### 9.1. Tệp hoàn tất kích hoạt batch

Sự kiện nên tham chiếu đúng tệp hoặc phiên bản dữ liệu, phạm vi và dấu hiệu hoàn tất. Bên nhận cần xử lý việc cùng sự kiện được giao lại mà không tạo hai lần công bố ngoài ý muốn.

Không nên coi việc “thấy tên tệp” luôn đồng nghĩa tệp đã được giao đủ. Cơ chế hoàn tất có thể là manifest, metadata hoặc giao thức khác do các bên thống nhất.

### 9.2. Streaming ghi dữ liệu cho batch

Một batch cần tập đầu vào có ranh giới xác định: vị trí đọc, snapshot hoặc mốc đã được chuẩn hóa thành hợp đồng. Chọn “mọi dữ liệu đang có” mà không ghi mốc có thể tạo kết quả khó tái hiện khi luồng tiếp tục ghi.

Mốc theo thời gian tiếp nhận không tự bảo đảm đủ theo thời gian sự kiện. Nếu batch chốt theo ngày nghiệp vụ, cần điều kiện về độ đầy đủ và cách xử lý đến muộn.

### 9.3. Batch tạo nền cho streaming

Một luồng duy trì trạng thái thường cần trạng thái nền hoặc dữ liệu lịch sử ban đầu. Thiết kế phải phối hợp snapshot và vị trí bắt đầu đọc thay đổi để không có khoảng hở hoặc trùng không kiểm soát.

Sau một batch tái tạo trạng thái, luồng cần biết trạng thái đó tương ứng với mốc nào. Không nên thay bảng nền rồi tiếp tục từ checkpoint không còn tương thích mà chưa có quy trình.

### 9.4. Công bố dữ liệu rồi phát sự kiện sẵn sàng

Nếu phát tín hiệu “đã sẵn sàng” trước khi đầu ra thực sự có thể đọc, bên nhận có thể chạy trên dữ liệu thiếu. Nếu đầu ra đã công bố nhưng tín hiệu thất bại, cần có cơ chế phát lại hoặc đối soát để bên nhận không bị bỏ qua đợt dữ liệu.

Hợp đồng nên gồm mã sản phẩm, phiên bản công bố, phạm vi thời gian, thời điểm chốt và vị trí truy cập ổn định. Bên nhận cần có cách nhận biết cùng một phiên bản đã xử lý rồi.

## 10. Kiến trúc kết hợp cập nhật nhanh và đối soát

Một phương án thường hữu ích là dùng dữ liệu tiếp nhận bền vững làm điểm nối giữa các đường xử lý:

```mermaid
flowchart LR
    A[Nguồn sự kiện hoặc thay đổi] --> B[Thu thập và lưu tiếp nhận]
    B --> C[Xử lý cập nhật nhanh]
    C --> D[Trạng thái hoặc kết quả tạm thời]
    B --> E[Batch đối soát hoặc tái xử lý]
    E --> F[Kết quả chốt hoặc điều chỉnh]
    D --> G[Giao diện có trạng thái và phiên bản rõ]
    F --> G
```

Không phải sản phẩm nào cũng cần hai đường riêng. Một bộ máy có thể hỗ trợ cả xử lý hữu hạn và liên tục; một đường duy nhất cũng có thể đáp ứng nếu bảo đảm được nhu cầu. Mục tiêu là kiểm soát ngữ nghĩa và phục hồi, không phải tăng số pipeline.

Nếu có hai đường, cần giảm nguy cơ khác logic:

- Dùng cùng định nghĩa grain, khóa, đơn vị và thời gian.
- Quản lý phiên bản quy tắc và bộ dữ liệu kiểm tra dùng chung.
- Xác định đầu ra nào là tạm thời, đầu ra nào là phiên bản được công bố theo mốc.
- Đối chiếu trên cùng phạm vi và cùng tập dữ liệu đủ điều kiện.
- Giải thích chênh lệch do thời điểm chốt trước khi kết luận có lỗi.
- Giao trách nhiệm rõ cho việc công bố điều chỉnh.

Một kết quả streaming lúc 10:05 và một batch đã nhận thêm dữ liệu lúc 11:00 có thể khác nhau hợp lệ. Đối soát cần so sánh cùng mốc hoặc phân loại phần khác do dữ liệu đến sau.

## 11. Đánh giá chi phí và năng lực vận hành

| Khía cạnh | Câu hỏi cho batch | Câu hỏi cho streaming và phản ứng theo sự kiện |
| --- | --- | --- |
| Công suất | Cửa sổ chạy và tải đỉnh có đủ không? | Có theo kịp đầu vào và xử lý phần tồn sau gián đoạn không? |
| Trạng thái | Lần chạy, phạm vi và mốc nạp giữ ở đâu? | Trạng thái, checkpoint và thông tin khử trùng giữ bao lâu? |
| Nguồn | Có đọc lại được phạm vi cần chạy lại không? | Cửa sổ phát lại có đủ khi hệ thống ngừng không? |
| Đích | Ghi đè hoặc cập nhật phạm vi có an toàn không? | Có nhận cập nhật, nhận lại và điều chỉnh đúng hợp đồng không? |
| Quan sát | Đợt nào thiếu, trễ hoặc không hoàn tất? | Độ trễ, phần tồn, trạng thái và bản ghi lỗi có được theo dõi không? |
| Nhân lực | Ai xử lý batch lỗi trước giờ cần số liệu? | Ai phản ứng với gián đoạn trong khung thời gian cam kết? |
| Chi phí | Nạp lịch sử, quét lặp và chạy lại tốn bao nhiêu? | Tài nguyên duy trì, trạng thái và xử lý lại tốn bao nhiêu? |

Dịch vụ được quản lý có thể giảm một số việc hạ tầng, nhưng không thay thế việc xác định thời gian, khóa, chính sách dữ liệu đến muộn, chất lượng và trách nhiệm hỗ trợ.

Một kiến trúc không nên được chốt chỉ vì thử nghiệm độ trễ thấp với vài bản ghi. Cần kiểm tra tải đại diện, dữ liệu lệch phân bố, gián đoạn, nhận bù và hành vi của đích ghi trong phạm vi ảnh hưởng đến quyết định.

## 12. Vị trí của dbt, Spark và công cụ điều phối

- **dbt** có thể tổ chức mô hình SQL, phụ thuộc, kiểm thử và tài liệu trong những nền tảng được hỗ trợ. Nhịp chạy cụ thể phải phù hợp môi trường và yêu cầu; chạy mô hình thường xuyên không tự cung cấp mọi ngữ nghĩa xử lý luồng.
- **Spark** có khả năng xử lý dữ liệu hữu hạn và luồng qua các giao diện phù hợp. Thiết kế vẫn phải nêu checkpoint, trạng thái, thời gian, đích ghi và phạm vi bảo đảm được sử dụng.
- **Công cụ điều phối** có thể khởi chạy công việc theo lịch hoặc theo tín hiệu phù hợp khả năng của nó. Nó không tự xác định một sự kiện nghiệp vụ đã đủ dữ liệu hay một đầu ra đã đúng ngữ nghĩa.
- **Hệ thống truyền thông điệp** hỗ trợ vận chuyển và lưu thông điệp theo cấu hình, nhưng không tự xây mô hình phân tích hoặc định nghĩa chỉ số.
- **Kho dữ liệu và lakehouse** giữ, xử lý và cung cấp dữ liệu theo khả năng nền tảng. Cần kiểm tra cách chúng nhận cập nhật, công bố phiên bản và phục vụ tải đồng thời.

Lựa chọn công cụ đến sau việc xác định ranh giới trách nhiệm. Một công cụ có thể tham gia nhiều chế độ; một chế độ có thể được thực hiện bởi nhiều tổ hợp công cụ khác nhau.

## 13. Hồ sơ quyết định kiến trúc cần có

Để thiết kế có thể được xem xét, nên ghi:

1. Sản phẩm và hành động cần hỗ trợ.
2. Mục tiêu độ trễ đầu cuối cùng cách đo.
3. Nguồn, nhịp cung cấp, giới hạn và cửa sổ phát lại.
4. Phạm vi hữu hạn hoặc luồng liên tục của từng đoạn.
5. Cơ chế kích hoạt và dữ liệu đi kèm tín hiệu.
6. Grain, định danh, thứ tự, ngữ nghĩa thay đổi và xử lý trùng.
7. Thời gian sự kiện, cửa sổ, chính sách đến muộn và chốt.
8. Trạng thái cần giữ, thời hạn và cơ chế phục hồi.
9. Cách chuyển đầu ra, đối soát và công bố điều chỉnh.
10. Chủ sở hữu, hỗ trợ, kiểm tra và chi phí dự kiến.

Nên bổ sung các kịch bản nghiệm thu: dữ liệu đến đúng hạn, bản ghi gửi lại, sự kiện sai thứ tự, dữ liệu sau chốt, mất kết nối, khôi phục và chạy lại. Kết quả phải phản ánh hợp đồng đầu cuối, không chỉ mã thành công của một tác vụ.

## 14. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Có sự kiện là có streaming | Sự kiện có thể kích hoạt một batch hữu hạn |
| Streaming luôn xử lý từng bản ghi riêng lẻ | Một số cơ chế thực thi dùng lô nhỏ nhưng vẫn xử lý luồng liên tục |
| Batch chỉ chạy một lần mỗi ngày | Batch có thể chạy nhiều nhịp hoặc theo sự kiện |
| Qua cuối cửa sổ là mọi dữ liệu đã đến | Cần chính sách đầy đủ, đến muộn và chốt |
| Watermark là lời hứa không còn dữ liệu cũ | Cần hiểu ngữ nghĩa cụ thể và cách xử lý dữ liệu đến sau |
| Đếm theo khóa thực thể là khử trùng sự kiện | Một thực thể có thể có nhiều sự kiện hợp lệ |
| Batch đối soát luôn đúng hơn | Cần đầu vào, định nghĩa và mốc so sánh phù hợp |
| Bảo đảm của một thành phần bao phủ cả toàn tuyến | Phải xét đọc, trạng thái, ghi và tác dụng bên ngoài |

## 15. Bài tập vận dụng

Một đối tác giao một tệp danh mục mỗi ngày và gửi tín hiệu sau khi giao hoàn tất. Nguồn đơn hàng phát thay đổi liên tục, có bản ghi gửi lại và có thể đến muộn 20 phút. Người dùng cần:

- Dashboard phân tích hằng ngày trước 08:00.
- Bảng theo dõi trạng thái đơn có độ mới trong năm phút.
- Khả năng tính lại chỉ số cho bảy ngày gần nhất sau khi sửa quy tắc.

Hãy thực hiện:

1. Chọn chế độ và cơ chế kích hoạt cho từng đoạn xử lý.
2. Giải thích vì sao nhận tệp theo sự kiện không làm tệp trở thành một luồng vô hạn.
3. Nêu những trường cần có để xử lý gửi lại và trạng thái sai thứ tự.
4. Xác định cách phân biệt kết quả cập nhật nhanh với kết quả đã chốt.
5. Nêu đầu vào và phụ thuộc cần giữ để tính lại bảy ngày.
6. Viết một tiêu chí kiểm tra tình huống dữ liệu đến muộn hoặc lỗi trước công bố.

**Gợi ý tự đối chiếu:** danh mục có thể dùng sự kiện kích hoạt batch trên đúng phiên bản tệp hoàn tất. Đường đơn hàng có thể dùng streaming hoặc một phương án tăng dần được đo kiểm là đáp ứng năm phút; phải tính cả độ trễ nguồn và giao diện. Cần phân biệt định danh lần thay đổi hoặc sự kiện với khóa đơn, đồng thời có phiên bản hoặc thứ tự nguồn phù hợp. Dashboard ngày cần mốc chốt, điều kiện đầy đủ và chính sách điều chỉnh. Tái tính bảy ngày cần đầu vào đủ chi tiết, khoảng nhìn lùi của logic, tham chiếu lịch sử, mã và cấu hình, không chỉ giữ kết quả tổng hợp. Tiêu chí nghiệm thu phải nêu đầu vào, điều kiện lỗi hoặc đến muộn và đầu ra hoặc trạng thái công bố được mong đợi.
