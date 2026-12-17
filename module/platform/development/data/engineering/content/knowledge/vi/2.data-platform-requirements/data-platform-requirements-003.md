# Làm rõ yêu cầu độ tươi, độ đầy đủ, độ chính xác và thời gian sẵn sàng

“Dữ liệu phải mới, đủ, đúng và có trước giờ làm việc” là một mong muốn hợp lý, nhưng chưa phải yêu cầu có thể nghiệm thu. Một pipeline có thể chạy thành công lúc 07:00, dashboard mở rất nhanh, nhưng thiếu một nguồn thanh toán và dùng sai ngày ghi nhận. Khi đó, các tín hiệu kỹ thuật đều có vẻ tốt trong khi đầu ra chưa đáp ứng nhu cầu nghiệp vụ.

Đối với nền tảng dữ liệu, yêu cầu chất lượng phải gắn với một đầu ra, một tập dữ liệu, một mốc thời gian và một cách đo cụ thể. Bài này trình bày cách chuyển bốn khái niệm độ tươi, độ đầy đủ, độ chính xác và thời gian sẵn sàng thành hợp đồng có thể thiết kế, vận hành và kiểm chứng trong warehouse hoặc lakehouse.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt bốn yêu cầu trên và giải thích vì sao chúng không thay thế nhau.
- Chọn đúng mốc nguồn, mốc tiếp nhận và mốc công bố để đo độ tươi.
- Xác định mẫu số cho độ đầy đủ, bao gồm dữ liệu bị thiếu hoàn toàn.
- Tách độ chính xác nghiệp vụ khỏi việc dữ liệu đúng kiểu hoặc vượt qua một số quy tắc kiểm tra.
- Phát biểu SLI, SLO, hạn công bố và điều kiện nghiệm thu bằng những tiêu chí có thể đo.
- Xử lý mâu thuẫn giữa việc công bố sớm, chờ đủ dữ liệu và bảo vệ tính đúng.

## 2. Bốn câu hỏi khác nhau cần bốn nhóm bằng chứng

| Khía cạnh | Câu hỏi chính | Ví dụ bằng chứng | Điều chưa thể kết luận từ bằng chứng đó |
|---|---|---|---|
| Độ tươi — freshness | Dữ liệu phản ánh thay đổi nguồn gần đến đâu? | Độ trễ từ cam kết ở nguồn đến khả dụng ở bảng phục vụ | Chưa chứng minh mọi bản ghi đã đến hoặc giá trị đều đúng |
| Độ đầy đủ — completeness | Đã có bao nhiêu dữ liệu so với phạm vi kỳ vọng? | Đối soát tập khóa, phân vùng, nguồn, cột hoặc sự kiện bắt buộc | Chưa chứng minh các giá trị nhận được đúng |
| Độ chính xác — accuracy | Dữ liệu có phản ánh đúng thực tế hoặc quy tắc nghiệp vụ đã thống nhất không? | So sánh với bằng chứng tham chiếu, đối soát từng giao dịch, kiểm tra định nghĩa | Chưa chứng minh dữ liệu đủ mới hoặc đủ toàn bộ phạm vi |
| Thời gian sẵn sàng — readiness | Đầu ra đạt điều kiện sử dụng vào lúc nào? | Thời điểm phiên bản đã kiểm tra được công bố và người dùng truy cập được | Chưa bảo đảm dịch vụ luôn sẵn sàng ở mọi thời điểm sau đó |

Cần phân biệt thêm **tính sẵn sàng của dịch vụ**, chẳng hạn tỷ lệ truy vấn hợp lệ được phục vụ trong giờ sử dụng, với **hạn dữ liệu sẵn sàng**, chẳng hạn báo cáo ngày phải được công bố trước 08:30. Một bảng có thể truy cập liên tục nhưng vẫn chỉ chứa dữ liệu cũ. Một báo cáo có thể hoàn tất đúng hạn nhưng dịch vụ truy vấn gặp lỗi sau đó.

## 3. Chốt đối tượng và phạm vi trước khi chọn chỉ số

Yêu cầu “toàn bộ dữ liệu phải trễ dưới năm phút” quá rộng nếu nền tảng có nhiều sản phẩm dữ liệu. Hãy xác định:

1. **Đầu ra:** bảng, tập dữ liệu, API hay báo cáo nào được dùng?
2. **Người dùng và quyết định:** ai sử dụng, vào lúc nào, sai hoặc chậm gây hậu quả gì?
3. **Grain:** mỗi dòng đại diện cho giao dịch, phiên bản thay đổi, dòng hàng hay một ngày tổng hợp?
4. **Phạm vi nghiệp vụ:** trạng thái nào, nguồn nào, khu vực nào, kỳ nào được tính?
5. **Quy ước thời gian:** múi giờ, ranh giới kỳ, thời điểm nguồn trở nên có thể đọc và chính sách dữ liệu muộn.
6. **Trạng thái công bố:** số liệu tạm tính, số liệu đủ điều kiện vận hành hay số liệu chốt kỳ?

Một bảng thanh toán và một bảng tổng hợp doanh thu có thể cần các SLO khác nhau dù nằm trong cùng pipeline. Đo ở bước tiếp nhận chưa đủ nếu người dùng chỉ đọc được bảng phục vụ sau nhiều bước biến đổi.

## 4. Độ tươi: phải định nghĩa “mới” so với mốc nào

### 4.1. Các mốc thời gian thường bị trộn lẫn

Một bản ghi có thể có nhiều thời điểm:

| Mốc | Ý nghĩa | Ví dụ |
|---|---|---|
| `event_time` | Sự kiện nghiệp vụ được cho là đã xảy ra | Khách hoàn tất thanh toán lúc 09:00 |
| `source_commit_time` | Thay đổi được nguồn cam kết hoặc công bố | Nguồn cam kết trạng thái lúc 09:01 |
| `ingested_at` | Nền tảng tiếp nhận bản ghi | Bộ tiếp nhận nhận lúc 09:03 |
| `transformed_at` | Phiên bản đầu ra biến đổi được tạo | Bảng chuẩn hóa được cập nhật lúc 09:04 |
| `published_at` | Phiên bản đã đủ điều kiện được công bố cho người dùng | Bảng phục vụ được công bố lúc 09:06 |

Tùy nguồn, có thể không có đủ tất cả mốc này. Khi đó phải ghi giới hạn đo lường, thay vì dùng một mốc gần giống rồi gọi tên như thể đã đo đúng toàn bộ độ trễ.

Ví dụ, nếu chỉ có `ingested_at`, ta đo được độ trễ trong nền tảng từ tiếp nhận đến công bố. Ta chưa biết dữ liệu đã chậm bao lâu ở phía nguồn.

### 4.2. Hai loại độ trễ phục vụ hai câu hỏi khác nhau

```text
Độ trễ kể từ sự kiện nghiệp vụ
    = published_at - event_time

Độ trễ kể từ khi dữ liệu nguồn sẵn sàng
    = published_at - source_commit_time

Độ trễ trong nền tảng
    = published_at - ingested_at
```

Sự kiện xảy ra lúc 09:00 nhưng nguồn chỉ công bố lúc 10:00 thì nền tảng không thể phục vụ nó lúc 09:05 bằng cách xử lý nhanh hơn. Tuy nhiên, người dùng vẫn có thể cần biết độ trễ nghiệp vụ là hơn một giờ. Cần thể hiện cả phần trễ nguồn và phần trễ do nền tảng, để phân công trách nhiệm mà không che khuất tác động đầu cuối.

Phép trừ timestamp cũng đòi hỏi đồng hồ và múi giờ đủ đáng tin cậy. Chênh lệch âm bất thường có thể là lỗi đồng bộ hoặc diễn giải thời gian, không phải pipeline “nhanh hơn nguồn”.

### 4.3. Không dùng bản ghi mới nhất làm bằng chứng duy nhất

Một chỉ số phổ biến là:

```text
Tuổi của bản ghi mới nhất = thời điểm đo - MAX(event_time)
```

Chỉ số này hữu ích để phát hiện một số trường hợp nguồn ngừng cập nhật, nhưng có giới hạn:

- Một bản ghi mới đến không chứng minh các bản ghi cũ đã đến đủ.
- Một timestamp nằm nhầm trong tương lai có thể làm chỉ số trông tốt bất thường.
- Nguồn hợp lệ không có giao dịch mới vào cuối tuần có thể bị báo động giả.
- Nhiều nguồn cùng gộp vào một bảng: nguồn hoạt động tốt có thể che nguồn đang ngừng cập nhật.

Với nguồn không phát sinh đều, có thể cần heartbeat, manifest hoặc thông tin vị trí đọc từ nguồn. Một heartbeat chỉ chứng minh tuyến tín hiệu tương ứng còn hoạt động; nó không tự chứng minh mọi bản ghi nghiệp vụ đã được chuyển đủ.

### 4.4. Phát biểu SLO độ tươi có mẫu số rõ ràng

Một ví dụ có thể đo được:

> Trong mỗi cửa sổ đo một ngày, ít nhất 99% thay đổi thanh toán hợp lệ đã cam kết tại nguồn và thuộc phạm vi theo dõi phải khả dụng trong bảng phục vụ trong vòng 5 phút kể từ thời điểm cam kết nguồn.

Để thực thi, cần định nghĩa thêm:

- Thay đổi hợp lệ và phạm vi theo dõi là gì.
- Cách nhận biết tập thay đổi ở nguồn, kể cả thay đổi không bao giờ đến đích.
- Cách xác định lần đầu đầu ra đúng của một thay đổi trở nên khả dụng.
- Thời điểm chốt phép đo để xử lý các thay đổi gần ranh giới cửa sổ.
- Thời gian gián đoạn nào được tính, và cách ghi nhận ngoại lệ đã thống nhất.

Không loại sự kiện mất hoàn toàn khỏi mẫu số rồi báo cáo rằng 99% sự kiện nhận được đều nhanh. Chỉ số có điều kiện trên “những gì đã nhận được” có thể dùng để chẩn đoán, nhưng khác với SLO đầu cuối.

Ví dụ một cửa sổ có 1.000 thay đổi kỳ vọng: 980 đến trong 5 phút, 15 đến muộn, 5 chưa đến khi đã đủ thời gian chờ để đánh giá. Tỷ lệ đạt là `980 / 1000 = 98%`. Tỷ lệ `980 / 995` chỉ xét thay đổi đã đến, bỏ qua năm thay đổi thiếu và không phải chỉ số đầu cuối vừa định nghĩa.

## 5. Độ đầy đủ: khó nhất thường là biết phải có bao nhiêu

### 5.1. Đầy đủ theo bản ghi

Một cách đo dựa trên khóa:

```text
Độ đầy đủ bản ghi
  = số khóa kỳ vọng đã có đúng trong phạm vi đích
    / tổng số khóa kỳ vọng trong cùng phạm vi
```

Mẫu số có thể đến từ manifest nguồn, snapshot đối soát, danh sách đối tượng nghiệp vụ hoặc một nguồn tham chiếu đã thống nhất. Nếu chỉ đếm số dòng tại đích mà không biết tập kỳ vọng, chưa thể kết luận dữ liệu đủ.

Đếm dòng cũng không tương đương với đếm đối tượng. Đích có 10.000 dòng vẫn có thể thiếu 100 giao dịch và chứa 100 bản sao của giao dịch khác. Vì vậy, kiểm tra số lượng cần kết hợp với tính duy nhất, tập khóa và grain.

### 5.2. Đầy đủ có nhiều cấp độ

| Cấp độ | Ví dụ câu hỏi | Cách kiểm tra gợi ý |
|---|---|---|
| Nguồn | Đã nhận đủ dữ liệu từ các hệ thống bắt buộc chưa? | Danh sách nguồn và trạng thái từng nguồn |
| Phân vùng hoặc tệp | Có đủ 24 phân vùng giờ, đủ tệp trong manifest không? | Đối chiếu manifest, kích thước, checksum nếu phù hợp |
| Bản ghi hoặc thực thể | Có đủ giao dịch trong kỳ không? | Đối chiếu tập khóa và số lượng distinct |
| Thuộc tính | Các trường cần để sử dụng có đủ giá trị không? | Tỷ lệ có giá trị theo điều kiện nghiệp vụ |
| Quan hệ | Mọi dòng hàng có đơn hàng tương ứng không? | Kiểm tra khóa tham chiếu theo phạm vi và thời điểm |
| Lịch sử | Có đủ các phiên bản cần thiết để dựng lại quá khứ không? | Đối chiếu chuỗi thay đổi, snapshot hoặc lịch sử hiệu lực |

Tỷ lệ `NOT NULL` là một dạng kiểm tra độ đầy đủ thuộc tính, nhưng không áp dụng vô điều kiện. Ngày thanh toán chưa có ở giao dịch đang chờ có thể hoàn toàn hợp lệ. Mẫu số phải là tập bản ghi mà thuộc tính đó bắt buộc phải có.

### 5.3. Dữ liệu đến muộn làm độ đầy đủ phụ thuộc thời điểm đo

Có thể phát biểu:

- Đến 08:00, đã nhận ít nhất 99,8% giao dịch ngày trước.
- Đến 08:30, ít nhất 99,9% giao dịch đủ điều kiện sử dụng đã được công bố.
- Đến 12:00, kỳ đối soát phải đủ 100% tập khóa nguồn đã chốt hoặc có xử lý ngoại lệ theo quy trình được quy định rõ.

Ba phát biểu này có mục tiêu khác nhau. Nếu dùng mức 99,9% để công bố tạm, phải cho người dùng biết phần thiếu và giới hạn sử dụng. Không tự gọi đó là dữ liệu đã chốt chỉ vì pipeline kết thúc.

Nếu nguồn tiếp tục sửa tập kỳ vọng sau thời điểm chốt, cần quy tắc phiên bản của manifest và chính sách điều chỉnh kỳ. Mẫu số thay đổi mà không lưu phiên bản sẽ làm kết quả đo hôm nay khác hôm qua dù dữ liệu đích không đổi.

### 5.4. Không đồng nhất watermark với bằng chứng dữ liệu đủ

Trong xử lý luồng, watermark có thể thể hiện tiến độ theo thời gian sự kiện và phục vụ chính sách xử lý dữ liệu muộn. Cách xác định và ý nghĩa cụ thể tùy engine, cấu hình và topology.

Một watermark đã vượt qua cuối ngày không tự chứng minh mọi giao dịch của ngày đó đã đến. Nó thường gắn với giả định hoặc chính sách về độ trễ, không thay thế đối soát tập dữ liệu nguồn. Khi cần chốt số liệu tài chính hoặc nghiệp vụ quan trọng, phải có bằng chứng phù hợp với yêu cầu đó.

## 6. Độ chính xác: đúng cấu trúc chưa chắc đúng thực tế

### 6.1. Phân biệt tính hợp lệ, tính nhất quán và độ chính xác

Một số tiền dương, đúng kiểu số và không rỗng là **hợp lệ về cấu trúc**. Nó vẫn có thể sai nếu nguồn thực tế là 100000 nhưng pipeline lưu 1000000.

Hai bảng cùng có tổng 10 tỷ đồng có thể **nhất quán với nhau**, nhưng cùng dùng sai tỷ giá hoặc cùng đọc một bản sao lỗi. Sự nhất quán là bằng chứng hữu ích, không phải bảo đảm tuyệt đối về tính đúng.

Độ chính xác cần một căn cứ tham chiếu và định nghĩa nghiệp vụ. Căn cứ đó có thể là giao dịch có thẩm quyền trong nguồn, chứng từ đã xác nhận, quy tắc tính đã được duyệt hoặc kết quả được kiểm tra độc lập. Với dữ liệu tổng hợp, phải kiểm tra cả phép tính và ý nghĩa của chỉ tiêu.

### 6.2. Tách độ chính xác theo từng thành phần có thể kiểm chứng

| Thành phần | Ví dụ lỗi | Bằng chứng kiểm tra |
|---|---|---|
| Giá trị | Nhân sai hệ số tiền tệ | So sánh từng giá trị đã quy đổi với quy tắc và tham chiếu |
| Danh tính | Gắn thanh toán cho nhầm khách | Kiểm tra quan hệ và đối chiếu định danh có thẩm quyền |
| Thời gian | Ghi doanh thu vào ngày nhận thay vì ngày nghiệp vụ | Ca kiểm tra quanh ranh giới ngày và dữ liệu muộn |
| Phạm vi | Tính cả thanh toán thất bại | Đối chiếu tập trạng thái được tính |
| Phép nối | Nhân doanh thu khi nối với nhiều dòng hoàn tiền | Kiểm tra grain trước/sau nối và tổng đối soát |
| Lịch sử | Dùng nhóm khách hiện tại cho giao dịch quá khứ | Kiểm tra quan hệ theo khoảng hiệu lực |
| Định nghĩa | Gọi tổng tiền đặt hàng là tiền đã thu | Tài liệu chỉ tiêu và xác nhận của chủ sở hữu nghiệp vụ |

Yêu cầu “chính xác 100%” cần được chuyển thành các điều kiện này. Nếu không có nguồn tham chiếu đáng tin cậy cho một thuộc tính, phải ghi rõ điều chưa thể chứng minh và cách giảm rủi ro phù hợp.

### 6.3. Tỷ lệ chính xác luôn gắn với phạm vi kiểm tra

Một phép đo có thể là:

```text
Tỷ lệ khớp giá trị trong tập được đối chiếu
    = số đối tượng có giá trị khớp tham chiếu
      / số đối tượng được đối chiếu hợp lệ
```

Nếu kiểm tra 200 giao dịch và một giao dịch sai, tỷ lệ quan sát trong mẫu là `199 / 200 = 99,5%`. Không được tự kết luận toàn bộ hệ thống đạt chính xác 99,5% mà không xem xét cách lấy mẫu, quy mô dữ liệu, sai lệch chọn mẫu và mức bất định.

Một yêu cầu về tiền thường cần đối soát từng khóa hoặc kiểm tra đủ phạm vi quan trọng, thay vì chỉ lấy mẫu ngẫu nhiên. Cách kiểm tra phụ thuộc mức rủi ro và chi phí phát hiện sai.

### 6.4. Tổng khớp vẫn có thể che sai lệch

Nếu một giao dịch bị tăng 100000 và một giao dịch khác bị giảm 100000, tổng vẫn khớp. Vì vậy, kiểm tra tổng nên kết hợp với:

- Đối chiếu số lượng và tập khóa.
- So sánh theo từng giao dịch hoặc nhóm rủi ro phù hợp.
- So sánh theo nguồn, tiền tệ, trạng thái và kỳ.
- Kiểm tra chênh lệch tuyệt đối khi có nguy cơ sai số bù nhau.

Đơn vị, tiền tệ và quy tắc làm tròn phải rõ. Không cộng trực tiếp VND với USD hoặc đặt một ngưỡng sai lệch “0,1” mà không biết đó là tiền, phần trăm hay tỷ lệ.

## 7. Thời gian sẵn sàng: định nghĩa thế nào là “dùng được”

### 7.1. Xong tác vụ chưa phải sẵn sàng cho người dùng

Một pipeline có thể trải qua:

```text
Nhận dữ liệu
→ biến đổi
→ chạy kiểm tra
→ đối soát
→ công bố phiên bản
→ cập nhật lớp phục vụ hoặc cache
→ người dùng có thể truy cập
```

Hạn sẵn sàng phải đo ở điểm cuối phù hợp. Nếu bảng đã tạo lúc 08:00 nhưng dashboard chỉ làm mới lúc 09:00, yêu cầu “dashboard có trước 08:30” vẫn bị vi phạm.

Tương tự, tài khoản chạy pipeline có thể đọc bảng nhưng người dùng chưa có quyền. Điều kiện nghiệm thu cần bao gồm cách truy cập thực tế, không chỉ một dòng nhật ký `SUCCESS`.

### 7.2. Cần giờ, ngày, múi giờ và lịch nghiệp vụ

Một phát biểu cụ thể có thể là:

> Báo cáo của ngày D, với ngày được xác định theo Asia/Ho_Chi_Minh, phải có phiên bản tạm đủ điều kiện trước 08:30 ngày D+1 theo lịch ngày đã thống nhất.

Cần tiếp tục làm rõ:

- D+1 là ngày lịch hay ngày làm việc?
- Cuối tuần và ngày nghỉ có thay đổi lịch không?
- Ai xác định tập giao dịch thuộc D?
- Phiên bản tạm khác bản chốt ở điều kiện nào?
- Nếu nguồn chưa hoàn tất, hiển thị trạng thái gì và ai xử lý?
- Khi sửa sau công bố, người dùng nhận biết phiên bản và phạm vi thay đổi ra sao?

Không phải mọi bộ dữ liệu đều cần hai trạng thái tạm/chốt. Nhưng nếu nghiệp vụ chấp nhận sử dụng một đầu ra chưa đủ toàn bộ, sự chấp nhận đó phải được mô tả rõ trong hợp đồng.

### 7.3. Xây ngân sách thời gian từ hạn đầu cuối

Một kế hoạch minh họa cho hạn 08:30:

| Khoảng thời gian | Công việc dự kiến |
|---|---|
| Trước 07:00 | Nguồn công bố manifest và dữ liệu đối soát |
| 07:00–07:30 | Tiếp nhận và phát hiện thiếu |
| 07:30–08:00 | Biến đổi và cập nhật phạm vi |
| 08:00–08:15 | Kiểm tra và đối soát |
| 08:15–08:20 | Công bố và kiểm tra truy cập |
| 08:20–08:30 | Dự phòng cho một số lỗi hoặc thao tác khôi phục đã tính trước |

Đây là ngân sách kế hoạch, không phải bảo đảm chỉ nhờ chia giờ. Cần đo phân phối thời gian từng bước và độ trễ đầu cuối trên dữ liệu đại diện. Không cộng cơ học các phân vị p95 của từng bước rồi coi đó là p95 chính xác của toàn chuỗi.

Khi nguồn trễ hơn ngân sách, cần cơ chế báo động trước hạn và lựa chọn ứng phó đã thống nhất. Chạy retry không giới hạn đến khi hết giờ thường chỉ làm tình trạng khó dự đoán hơn.

## 8. Tình huống xuyên suốt: báo cáo thanh toán ngày

Đây là tình huống học tập giả định. Mọi số lượng dưới đây thuộc cùng một kỳ độc lập.

### 8.1. Dữ kiện và hợp đồng

Báo cáo của ngày **10/05/2026** được xác định theo múi giờ **Asia/Ho_Chi_Minh**. Nguồn công bố một manifest phiên bản đã chốt lúc **07:00 ngày 11/05/2026**, gồm **10.000 khóa thanh toán thành công** thuộc ngày báo cáo.

Giả sử manifest này là tập tham chiếu có thẩm quyền cho bài tập và không thay đổi trong các phép tính sau. Grain của đầu ra chi tiết là một thanh toán, không phải một lần gửi lại.

Yêu cầu:

- Phiên bản tạm phải sẵn sàng trước **08:30 ngày 11/05**.
- Phiên bản tạm có ít nhất **99,9%** khóa kỳ vọng đã có dữ liệu vượt qua các kiểm tra bắt buộc để sử dụng.
- Trong những thanh toán được công bố, số tiền và ngày nghiệp vụ phải khớp dữ liệu tham chiếu; không có khóa trùng.
- Phải hiển thị số lượng còn thiếu hoặc đang cách ly và trạng thái **tạm**.
- Phiên bản chốt cần đủ **100%** tập khóa, vượt kiểm tra bắt buộc và hoàn tất đối soát trước **12:00**.

Điều kiện “vượt kiểm tra bắt buộc” không được gọi thay cho “đã chứng minh mọi khía cạnh chính xác”. Trong bài này, phép so sánh tiền và ngày với dữ liệu tham chiếu là một bằng chứng chính xác cụ thể, còn những thuộc tính ngoài hợp đồng chưa được đánh giá.

### 8.2. Quan sát

| Thời điểm ngày 11/05 | Khóa kỳ vọng đã nhận distinct | Khóa đủ điều kiện sử dụng | Ghi chú |
|---|---:|---:|---|
| 08:00 | 9980 | 9970 | 10 khóa đã nhận đang bị cách ly |
| 08:15 | 9995 | 9990 | 5 khóa đã nhận còn bị cách ly |
| 08:20 | 9995 | 9990 | Công bố phiên bản tạm; kiểm tra tiền và ngày của tập công bố đều khớp |

Phân biệt ba tập tại 08:15:

- 9990 khóa có thể sử dụng.
- 5 khóa đã nhận nhưng còn bị cách ly.
- 5 khóa chưa nhận được.

Tổng ba tập là 10.000, đúng bằng tập kỳ vọng. Không cộng “chưa nhận” với toàn bộ “không sử dụng được” rồi tính hai lần phần thiếu.

### 8.3. Tính các chỉ số

Tại 08:00:

```text
Tỷ lệ nhận đủ khóa = 9980 / 10000 = 99,8%
Độ bao phủ đủ điều kiện sử dụng = 9970 / 10000 = 99,7%
```

Tại 08:15:

```text
Tỷ lệ nhận đủ khóa = 9995 / 10000 = 99,95%
Độ bao phủ đủ điều kiện sử dụng = 9990 / 10000 = 99,9%
```

Phiên bản công bố lúc 08:20 đáp ứng hạn 08:30 và ngưỡng bao phủ 99,9%, nếu mọi điều kiện khác như quyền truy cập và hiển thị trạng thái đều đạt. Nó chưa đạt điều kiện chốt 100%.

Cũng không thể kết luận SLO độ tươi 5 phút từ bảng quan sát này, vì chưa có thời điểm cam kết và thời điểm khả dụng cho từng thay đổi. Đạt hạn báo cáo ngày không đồng nghĩa đạt mọi yêu cầu độ tươi của một luồng liên tục.

### 8.4. Chọn phản ứng đúng

Nếu có một khóa trong tập 9990 bị sai tiền so với tham chiếu, điều kiện chính xác đã thất bại. Không lấy việc tổng bao phủ đạt 99,9% để cho qua lỗi tiền đã biết.

Nếu chờ đến 12:00 vẫn thiếu khóa, không gắn nhãn chốt bằng cách đổi mẫu số xuống số đã nhận. Cần báo trạng thái chưa đạt, xác định phần thiếu và xử lý theo trách nhiệm đã quy định. Việc thay đổi hợp đồng cho một ngoại lệ là quyết định nghiệp vụ có lưu dấu, không phải cách sửa công thức để chỉ số trở nên đẹp hơn.

## 9. Viết hợp đồng yêu cầu có thể kiểm chứng

Một mẫu gọn cho mỗi sản phẩm dữ liệu:

```text
Đầu ra:
Người dùng và mục đích:
Grain, khóa và phạm vi:
Múi giờ, kỳ dữ liệu, lịch nghiệp vụ:
Nguồn tham chiếu và phiên bản tập kỳ vọng:

Độ tươi:
- Mốc bắt đầu và mốc kết thúc
- Phạm vi/mẫu số, ngưỡng, cửa sổ đo
- Cách phát hiện sự kiện thiếu và xử lý ranh giới cửa sổ

Độ đầy đủ:
- Cấp độ đo, tập kỳ vọng, loại trừ hợp lệ
- Ngưỡng tại từng hạn và chính sách dữ liệu muộn

Độ chính xác:
- Thuộc tính hoặc chỉ tiêu cần đúng
- Căn cứ tham chiếu, phép đối soát, đơn vị và sai số cho phép
- Phạm vi kiểm tra toàn bộ hoặc lấy mẫu

Sẵn sàng:
- Hạn công bố, điều kiện tạm/chốt nếu có
- Điểm truy cập, quyền và phiên bản đầu ra

Vận hành:
- Chủ sở hữu nguồn, pipeline và định nghĩa nghiệp vụ
- Cảnh báo, xử lý vi phạm, backfill và công bố điều chỉnh
- Bằng chứng nghiệm thu và lịch xem lại hợp đồng
```

Mỗi ngoại lệ phải có lý do, phạm vi và cách hiển thị. Loại bỏ một loại giao dịch khỏi mẫu số là hợp lệ khi nó thực sự ngoài phạm vi nghiệp vụ; loại bỏ chỉ vì pipeline đang xử lý lỗi làm thay đổi ý nghĩa phép đo.

## 10. SLI, SLO và SLA trong ngữ cảnh dữ liệu

- **SLI — Service Level Indicator:** chỉ số quan sát được, như tỷ lệ khóa kỳ vọng đủ điều kiện sử dụng tại 08:30.
- **SLO — Service Level Objective:** mục tiêu cho chỉ số, như ít nhất 99,9% tại hạn đó.
- **SLA — Service Level Agreement:** thỏa thuận có các điều khoản và trách nhiệm giữa các bên; có thể bao gồm mục tiêu, cách tính, phạm vi và xử lý khi vi phạm.

Không phải mọi mục tiêu nội bộ đều cần trở thành SLA. Trước tiên, cần đo đáng tin cậy và thống nhất ý nghĩa. Một dashboard hiển thị “SLO đạt” không có giá trị nếu không biết mẫu số, ngưỡng và thời gian chốt phép đo.

Cũng cần phân biệt tỷ lệ bản ghi đạt trong một kỳ với tỷ lệ các kỳ đạt trong một tháng. Ví dụ, “99,9% khóa trong báo cáo mỗi ngày” khác với “99% số ngày báo cáo đáp ứng điều kiện”. Khi có ít ngày trong cửa sổ đo, một lần vi phạm có thể làm tỷ lệ kỳ đạt thay đổi đáng kể.

## 11. Chuyển yêu cầu thành thiết kế và kiểm tra

### 11.1. Từ độ tươi đến luồng xử lý

Yêu cầu độ tươi ảnh hưởng đến tần suất tiếp nhận, lựa chọn theo lô hoặc liên tục, cách cập nhật tăng dần và tài nguyên xử lý. Tuy nhiên, chọn xử lý luồng không tự bảo đảm độ tươi nếu đầu ra chỉ được công bố mỗi giờ.

Phải theo dõi toàn chuỗi từ nguồn đến bảng người dùng thực sự đọc. Cần biết thời gian chờ, thời gian xử lý, dữ liệu lỗi và độ trễ công bố nằm ở đâu.

### 11.2. Từ độ đầy đủ đến đối soát

Thiết kế cần manifest, tập khóa nguồn hoặc cơ chế kiểm soát phạm vi phù hợp. Dữ liệu cách ly vẫn phải được đếm và có trách nhiệm xử lý. Khi nạp nhiều nguồn, đo theo từng nguồn giúp tránh việc nguồn lớn che tỷ lệ thiếu của nguồn nhỏ nhưng quan trọng.

Một tỷ lệ toàn hệ thống tốt có thể che 100% dữ liệu của một chi nhánh bị thiếu nếu chi nhánh đó chỉ đóng góp ít bản ghi. Vì vậy, cần các lát cắt nghiệp vụ bắt buộc ngoài chỉ số tổng.

### 11.3. Từ độ chính xác đến hợp đồng biến đổi

Với dbt hoặc các phép biến đổi SQL, cần kiểm tra khóa, quan hệ, grain và định nghĩa chỉ tiêu. Với Spark, cần kiểm tra tương đương ngữ nghĩa trên dữ liệu nhỏ, kiểu số, quy tắc thời gian và kết quả sau join/aggregate.

Kiểm tra thư viện hoặc tác vụ chạy thành công chưa thay thế đối soát dữ liệu. Các kiểm tra quan trọng phải nằm trên đường công bố hoặc có phản ứng đủ nhanh để đầu ra sai không bị sử dụng ngoài phạm vi được chấp nhận.

### 11.4. Từ hạn sẵn sàng đến điều phối

Bộ điều phối cần biết phụ thuộc theo kỳ dữ liệu, deadline và điều kiện công bố. Nếu một nguồn chưa đủ, tác vụ phụ thuộc không nên tự coi đầu vào là hoàn tất chỉ vì một job đọc tệp đã kết thúc.

Có thể cần giữ phiên bản đã công bố trước đó, hiển thị ngày dữ liệu và trạng thái cập nhật, thay vì để người dùng đọc một bảng đang ghi dở. Chính sách đó phải phù hợp với quyết định nghiệp vụ mà đầu ra phục vụ.

### 11.5. DataOps giữ yêu cầu không bị lệch theo thay đổi

Thay đổi schema, logic chỉ tiêu hoặc danh sách nguồn có thể làm thay đổi phép đo. Quy trình DataOps cần lưu phiên bản code, hợp đồng, cấu hình kiểm tra và bằng chứng triển khai. Lineage giúp tìm các đầu ra bị ảnh hưởng khi một nguồn hoặc định nghĩa thay đổi.

Nếu ngưỡng cảnh báo bị sửa, cần biết đã sửa khi nào và vì sao. Không ghi đè lịch sử vi phạm cũ chỉ vì mục tiêu mới được áp dụng về sau.

## 12. Nghiệm thu bằng dữ liệu và tình huống lỗi

Không chỉ thử đường chạy thuận lợi. Bộ nghiệm thu nên bao gồm:

| Tình huống | Điều cần chứng minh |
|---|---|
| Một nguồn không gửi dữ liệu | Phát hiện phần thiếu dù các nguồn khác vẫn cập nhật |
| Có bản ghi trùng | Đếm đúng tập khóa; chỉ tiêu không bị nhân đôi |
| Có dữ liệu đến muộn | Cập nhật đúng kỳ và hiển thị trạng thái phù hợp |
| Một giá trị tiền sai hệ số | Kiểm tra chính xác phát hiện được dù kiểu dữ liệu hợp lệ |
| Hai sai số bù nhau | Đối soát đủ chi tiết phát hiện lỗi dù tổng khớp |
| Tác vụ xong nhưng công bố lỗi | Hạn sẵn sàng phản ánh trạng thái người dùng thực sự nhận được |
| Mất sự kiện hoàn toàn | Mẫu số đầu cuối vẫn phản ánh sự kiện thiếu |
| Backfill sửa dữ liệu quá khứ | Tái kiểm tra và công bố phiên bản điều chỉnh có dấu vết |

Bằng chứng cần lưu gồm phạm vi dữ liệu, phiên bản tham chiếu, kết quả đo, thời điểm công bố, kiểm tra truy cập và phản ứng khi vi phạm. Không cần lưu toàn bộ dữ liệu nhạy cảm trong nhật ký để có thể điều tra.

## 13. Bài tập tự kiểm tra

Các bài sau là tình huống độc lập.

### Bài 1: Viết lại một yêu cầu mơ hồ

“Dashboard phải luôn đúng, không thiếu dữ liệu và cập nhật gần thời gian thực.”

Hãy chuyển thành các mục cần làm rõ cho bốn khía cạnh: độ tươi, độ đầy đủ, độ chính xác và thời gian sẵn sàng. Không tự chọn mọi ngưỡng nếu chưa có bối cảnh nghiệp vụ; nêu rõ câu hỏi nào cần người sở hữu đầu ra quyết định.

### Bài 2: Tính đúng mẫu số

Một nguồn xác nhận có 2.000 thay đổi trong phạm vi đo. Có 1.940 thay đổi đến đích trong giới hạn 3 phút, 40 đến sau giới hạn và 20 chưa đến sau thời gian chờ đánh giá.

Tỷ lệ đạt độ tươi đầu cuối là bao nhiêu? Tỷ lệ nhận đủ bản ghi là bao nhiêu? Vì sao hai chỉ số khác nhau và vì sao không nên chỉ đo trên 1.980 thay đổi đã đến?

### Bài 3: Không nhầm tính hợp lệ với chính xác

Một bảng có đủ 1.000 khóa, số tiền đều không rỗng và lớn hơn 0. Một thanh toán bị nhân 10 lần so với nguồn tham chiếu. Tổng bảng vẫn khớp báo cáo khác vì báo cáo đó dùng cùng bảng đầu vào sai.

Những bằng chứng hiện có đã chứng minh điều gì? Chưa chứng minh điều gì? Đề xuất phép kiểm tra có thể phát hiện lỗi.

### Bài 4: Đánh giá thời điểm sẵn sàng

Tác vụ biến đổi kết thúc lúc 08:10. Kiểm tra chất lượng hoàn tất lúc 08:18. Bảng được công bố lúc 08:22, nhưng lớp dashboard chỉ làm mới lúc 08:40. Hạn yêu cầu là dashboard có dữ liệu đủ điều kiện trước 08:30.

Hệ thống có đạt hạn không? Phải đo ở mốc nào và cần thay đổi điều gì trong hợp đồng phụ thuộc?

## 14. Gợi ý tự đối chiếu

**Bài 1:** Cần xác định đầu ra, người dùng, grain, nguồn và kỳ dữ liệu trước. Với độ tươi, hỏi mốc bắt đầu/kết thúc, giới hạn và tỷ lệ đạt. Với độ đầy đủ, hỏi tập kỳ vọng, cấp độ, dữ liệu muộn và ngoại lệ. Với chính xác, hỏi chỉ tiêu, tham chiếu, đơn vị, sai số và phạm vi đối soát. Với sẵn sàng, hỏi hạn, múi giờ, lịch nghiệp vụ, trạng thái tạm/chốt và điểm truy cập. Các ngưỡng phải xuất phát từ nhu cầu và rủi ro nghiệp vụ.

**Bài 2:** Tỷ lệ đạt độ tươi là `1940 / 2000 = 97%`. Tỷ lệ đã nhận là `(1940 + 40) / 2000 = 99%`. Hai mươi thay đổi chưa đến vẫn thuộc tập kỳ vọng nên không được bỏ khỏi mẫu số đầu cuối. Đo trên 1.980 thay đổi đã đến sẽ chỉ phản ánh điều kiện của tập đã nhận, che phần mất hoàn toàn.

**Bài 3:** Đã có bằng chứng về bao phủ khóa theo tập kỳ vọng và một số quy tắc hợp lệ thuộc tính. Chưa có bằng chứng rằng số tiền phản ánh đúng nguồn. Hai báo cáo dùng chung đầu vào sai không tạo đối soát độc lập. Có thể so sánh từng khóa với giá trị tham chiếu có thẩm quyền sau khi thống nhất đơn vị và quy tắc biến đổi, rồi phân tích chênh lệch.

**Bài 4:** Không đạt hạn của dashboard. Mốc phù hợp là lúc người dùng có thể truy cập phiên bản đủ điều kiện ở dashboard, tức 08:40 trong tình huống đã cho. Cần đưa việc công bố và làm mới lớp phục vụ vào chuỗi phụ thuộc, đo đầu cuối và đặt ngân sách thời gian cho chúng. Chỉ thay tên job hoặc ghi nhận thời điểm 08:10 không giải quyết được vi phạm.

## 15. Ghi nhớ

Độ tươi trả lời dữ liệu mới đến đâu; độ đầy đủ trả lời đã có bao nhiêu so với tập kỳ vọng; độ chính xác trả lời dữ liệu phản ánh đúng điều gì; thời gian sẵn sàng trả lời lúc nào người dùng có thể sử dụng một phiên bản đạt điều kiện.

Một yêu cầu tốt phải nêu được phạm vi, mẫu số, mốc thời gian, bằng chứng tham chiếu, ngưỡng, cửa sổ đo và phản ứng khi vi phạm. Những chi tiết này tạo cơ sở để thiết kế tiếp nhận, mô hình warehouse hoặc lakehouse, kiểm tra với dbt và Spark, điều phối công bố và vận hành DataOps theo mục tiêu người dùng thực sự cần.