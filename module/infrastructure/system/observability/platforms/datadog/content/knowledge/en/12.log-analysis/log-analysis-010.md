# Điều tra log không tìm thấy dù Agent đã gửi

Agent hiển thị có logs đã gửi nhưng một record bạn cần không xuất hiện trong tìm kiếm. Nếu lập tức restart Agent, đổi API key hoặc gửi lại cả file, bạn có thể tạo thêm dữ liệu mà vẫn chưa biết vấn đề nằm ở đâu.

Cần làm rõ câu “Agent đã gửi” đang được chứng minh ở mức nào, sau đó lần theo site, organization, timestamp, field sau pipeline, routing index và quyền tìm kiếm. Có trường hợp dữ liệu đã tới nhưng query không khớp; cũng có trường hợp bộ đếm gửi chỉ phản ánh những nguồn khác.

Bài học xây dựng quy trình điều tra có bằng chứng và một phép thử nhỏ. Mục tiêu là tìm record hoặc xác định chặng cuối đã được xác nhận, không ép mọi kết quả trống thành lỗi thu thập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt bộ đếm gửi toàn Agent với bằng chứng của một record cụ thể.
- Kiểm tra đúng organization, site và pipeline logs.
- Nhận diện timestamp, service hoặc status sau xử lý làm query không khớp.
- Tách ingestion, indexing, retention, quyền và tập kết quả.
- Dùng một probe lab có dấu mốc để kiểm tra từng chặng.
- Chọn hành động sửa theo nguyên nhân đã xác nhận.
- Ghi kết quả cùng giới hạn, không khẳng định phục hồi lịch sử ngoài bằng chứng.

Bạn nên biết đường dữ liệu từ nguồn tới Agent, pipeline và index. Không cần chỉnh production hoặc cấp quyền mới để thực hiện các kiểm tra đọc trong phạm vi được giao.

## 2. “Agent đã gửi” có thể chưa nói về record cần tìm

| Bằng chứng hiện có | Nó hỗ trợ điều gì? | Chưa chứng minh được |
| --- | --- | --- |
| Service Agent đang chạy | Tiến trình còn hoạt động | Nguồn file/container cụ thể được đọc |
| Bộ đếm logs đã xử lý tăng | Có dữ liệu qua một phạm vi xử lý của Agent | Record mục tiêu nằm trong phần đó |
| Bộ đếm gửi hoặc kết nối tốt | Có hoạt động gửi theo phạm vi được đo | Record đã được index ở nơi đang xem |
| Một nguồn khác xuất hiện tại Datadog | Có một đường dữ liệu hoạt động | Pipeline của nguồn mục tiêu cũng đúng |
| Record có dấu mốc xuất hiện | Có bằng chứng record đó tới chặng quan sát | Mọi record hoặc mọi replica đều đầy đủ |

Trước tiên, ghi đúng mức bằng chứng. Đừng dùng tổng tích lũy từ lúc Agent khởi động để xác nhận riêng một bản ghi vừa tạo.

### Bộ đếm còn có phạm vi thời gian

Nếu Agent vừa restart, bộ đếm có thể reset. Nếu lỗi đã hết, tổng lỗi cũ có thể vẫn còn. Cần xem thay đổi trong khoảng điều tra và những lỗi mới, không chỉ một con số tuyệt đối.

## 3. Chọn một record có thể nhận diện

Dùng một bản ghi đã biết từ nguồn hoặc một probe lab được phép. Cần biết:

```text
Nội dung hoặc dấu mốc nhận diện.
Nguồn file/container/pod.
Thời điểm nguồn ghi và múi giờ.
Service, env và source dự kiến.
Chính sách dự kiến giữ hoặc loại record.
```

Một dấu mốc nằm trong message cùng một thuộc tính lab có thể giúp tìm ở những cách biểu diễn khác nhau. Không dùng token hoặc dữ liệu cá nhân làm dấu mốc.

Nếu record mục tiêu có nội dung nhạy cảm, dùng mã tham chiếu và fixture đã che thông tin để kiểm tra. Không sao chép payload thật vào mọi công cụ chẩn đoán.

### Record phải có kỳ vọng phù hợp chính sách

Nếu index chỉ giữ một loại dữ liệu, một probe ngoài loại đó có thể không được index đúng theo thiết kế. Xác định kỳ vọng trước khi đánh giá.

Không đổi severity thành lỗi trên production chỉ để làm probe đi qua một filter. Chọn nguồn lab và phạm vi được cấu hình phù hợp.

## 4. Xác nhận nguồn và collector trước khi đi sâu vào query

Kiểm tra record có thực sự trong file hoặc stdout/stderr mà Agent được giao đọc không.

Những khả năng thường gặp:

- Ứng dụng ghi ở path khác cấu hình.
- File host chưa được mount vào Agent container.
- Pod đã chuyển node nhưng người điều tra xem Agent khác.
- Nguồn bị exclude hoặc rule phía collector loại record.
- File được rotation hoặc trạng thái đọc không như giả định.
- Dòng cuối chưa kết thúc hoặc multiline còn đang đợi flush.

Nếu bộ đếm gửi vẫn tăng từ nguồn khác, những vấn đề trên có thể cùng tồn tại.

### Xem đúng phần logs

Trên triển khai phù hợp:

```bash
sudo datadog-agent status
```

Trong container hoặc Kubernetes, gọi lệnh tương ứng ở đúng Agent. Tìm nguồn logs, quyền đọc, hoạt động nhận và lỗi chuyển tiếp theo output phiên bản.

Không dùng một check CPU thành công làm bằng chứng pipeline logs đã thu record. Các luồng có trách nhiệm khác nhau.

## 5. Kiểm tra site, organization và đích gửi

Agent có thể gửi tới một site hoặc organization khác màn hình đang xem. Key hợp lệ không tự có nghĩa là key thuộc đúng organization dự án.

Đối chiếu:

- Organization được giao nhận dữ liệu.
- Site của organization.
- Tham chiếu API key mà Agent thực sự dùng.
- Cấu hình có hiệu lực của pipeline logs.
- Endpoint ghi đè, proxy hoặc đường chuyển tiếp nếu có.

Một kiểm tra key hợp lệ đơn lẻ có thể không phát hiện việc chọn nhầm secret của organization khác trên cùng site. Cần quản lý nguồn cấp và xác nhận nơi dữ liệu thực sự đi vào.

### Đừng suy từ metrics sang logs

Metrics có thể tới nơi trong khi logs có cấu hình hoặc endpoint riêng. Kiểm tra đúng pipeline bị thiếu, không chỉ một giá trị site trong một file.

Không in key để so sánh hoặc gửi key tới nhiều hostname để thử. Dùng tham chiếu secret, metadata không bí mật và đích đã được xác nhận.

## 6. Gỡ các điều kiện query theo thứ tự có mục đích

Giữ đúng phạm vi dữ liệu mà bạn được phép đọc, rồi bắt đầu tìm dấu mốc với ít điều kiện không chắc chắn.

Ví dụ tìm message:

```text
"missing-log-probe-001"
```

Nếu field đã được parse:

```text
@lab_event_id:"missing-log-probe-001"
```

Không thêm ngay service, env và status nếu chính các field đó đang được nghi ngờ remap sai.

Sau khi tìm được record, mở đầy đủ để đọc giá trị thực tế rồi thêm lại từng điều kiện:

```text
service:checkout-api

env:production

status:error
```

Những dòng trên minh họa từng chiều cần đối chiếu, không phải một query bắt buộc cho mọi nguồn probe.

### Thay một chiều mỗi lần

Nếu cùng lúc bỏ nhiều filter và mở thời gian rộng hơn, bạn có thể tìm được record nhưng không biết yếu tố nào trước đó làm nó bị loại khỏi kết quả.

Ghi query trước, query sau và giá trị trên record đã tìm thấy. Điều đó giúp xác nhận nguyên nhân bằng bằng chứng thay vì một lần “thử thấy được”.

## 7. Timestamp là một nguyên nhân phổ biến

Một record vừa được gửi có thể dùng timestamp cũ từ payload. Một date remapper có thể chọn field khác bạn đang nghĩ. Đồng hồ nguồn hoặc timezone cũng có thể sai.

Kiểm tra:

```text
Timestamp tại nguồn.
Field thời gian sau parsing.
Timestamp chuẩn của record.
Khoảng tuyệt đối đang tìm.
Timezone giao diện.
Thời điểm nhận hoặc gửi nếu có bằng chứng.
```

Ví dụ 16:00 theo giờ Việt Nam tương ứng 09:00 UTC. Nếu người dùng nhập 16:00 vào một phạm vi hiểu là UTC, đang tìm thời điểm khác.

### Dữ liệu muộn khác timestamp sai

Dữ liệu muộn có thể xuất hiện sau nhưng vẫn mang thời điểm sự kiện gốc. Timestamp sai có thể làm record được đặt vào một khoảng không đúng thực tế.

Mở rộng thời gian theo giả thuyết có căn cứ. Không tìm cả tháng trước khi kiểm tra một offset bảy giờ hoặc một field epoch dùng nhầm đơn vị.

Không giả định mọi log muộn đều được tiếp nhận hoặc mọi record cũ có thể được xử lý lại sau khi sửa parser. Kiểm tra giới hạn của luồng thực tế.

## 8. Service, env và status có thể đã đổi trong pipeline

Một record đầu vào có `app=checkout`, sau remapping có service `checkout-api`. Một source dùng `env:prod`, còn query dùng `env:production`. Một field `level=ERROR` chưa được ánh xạ thành status error.

Các trường hợp đó có thể khiến query hẹp không trả kết quả dù record đã có.

| Chiều | Điều cần đối chiếu |
| --- | --- |
| Service | Giá trị chuẩn sau pipeline, tên cũ và mốc thay đổi |
| Env | Tag hay custom attribute, giá trị thực tế |
| Status | Severity chuẩn hay field level còn ở payload |
| Request/trace ID | Định dạng, kiểu và việc bảo toàn qua processor |
| Message | Có bị remap, mask hoặc đổi nội dung không? |

Nếu dấu mốc nằm trong message đã bị thay, thử thuộc tính lab được thiết kế để giữ. Nếu cả hai không còn, xem preview cùng fixture và phạm vi xử lý.

### Kiểm tra hợp đồng trước khi sửa

Query có thể đang dùng tên cũ, hoặc pipeline có thể đang đổi sai. Tìm thấy sự khác biệt chưa tự cho biết bên nào cần sửa. Đối chiếu hợp đồng dịch vụ và mốc triển khai.

## 9. Index routing và exclusion quyết định tập tìm kiếm

Logs đã ingest có thể không được giữ trong index đang tìm. Trong mô hình routing logs thông thường, thứ tự index và filter đầu tiên khớp có ý nghĩa.

Kiểm tra:

- Record sau pipeline có khớp index dự kiến không?
- Có index rộng phía trước nhận record trước không?
- Index đích có exclusion áp dụng không?
- Có hạn mức hoặc điều kiện dừng indexing liên quan không?
- Cửa sổ retention còn bao phủ record không?

Không mặc định record bị exclusion ở một index sẽ tiếp tục rơi xuống index khác phía sau.

### Không index khác chưa ingest

Record có thể đã qua xử lý và vẫn phục vụ những đường khác nếu chúng được cấu hình, như một góc thời gian thực, archive hoặc metrics từ logs.

Tuy nhiên, không được khẳng định có archive hoặc có metric chỉ vì record đã ingest. Cần bằng chứng cấu hình và dữ liệu ở từng đường.

Đổi exclusion để giữ thêm logs có thể tác động chi phí và dữ liệu. Trước hết xác định chính sách hiện tại có đúng mục tiêu không; không bật giữ mọi thứ để thử một vấn đề chưa rõ.

## 10. Quyền và phạm vi của người xem

Hai người có thể mở cùng query nhưng thấy tập dữ liệu khác nhau do organization, index, quyền hoặc state giao diện.

Kiểm tra:

- Người xem có ở đúng organization không?
- Đang chọn những phạm vi dữ liệu nào?
- Có quyền đọc index hoặc nguồn cần thiết không?
- Có các filter cục bộ hoặc lựa chọn nhóm chưa được ghi trong query không?
- Cột không hiển thị hay record thực sự thiếu field?

Mở đầy đủ record khi kiểm tra nội dung. Một field không có trong cột mặc định chưa phải field bị mất.

Nếu cần hỗ trợ quyền, cung cấp nhu cầu cùng phạm vi cụ thể cho người phụ trách. Không coi link chia sẻ là cơ chế tự cấp quyền và không mở quyền rộng chỉ để mọi kết quả giống nhau.

## 11. Dùng góc thời gian thực để thu hẹp khi được hỗ trợ

Một góc quan sát thời gian thực phù hợp có thể giúp kiểm tra record mới đang đi vào luồng, kể cả khi câu hỏi về index chưa được giải quyết.

Trước khi dùng làm bằng chứng, hiểu:

- Nó hiển thị tập dữ liệu nào?
- Có giới hạn hoặc chọn lọc nào không?
- Filter và quyền nào đang áp dụng?
- Có thể nhận diện đúng probe không?

Thấy probe ở một góc thời gian thực hỗ trợ việc record tới chặng đó. Nó không chứng minh record đã được lưu để tìm lâu dài.

Không thấy probe ở một màn hình có giới hạn cũng chưa đủ kết luận chưa ingest. Kết hợp với trạng thái collector và những chặng có bằng chứng khác.

## 12. Tạo một probe nhỏ trong nguồn lab đã cấu hình

Nếu có nguồn file lab được phép và kỳ vọng được giữ, ví dụ PowerShell sau tạo một record mới. Đổi đường dẫn cho đúng nguồn lab thực tế; không dùng file production.

```powershell
$labLogPath = 'C:\lab\logs\app.log'
if (-not (Test-Path -LiteralPath $labLogPath)) {
    throw 'Can chon tep lab da duoc cau hinh cho Agent.'
}

$probe = [ordered]@{
    timestamp = (Get-Date).ToUniversalTime().ToString('o')
    level = 'info'
    message = 'missing-log-probe-001 collection verification'
    lab_event_id = 'missing-log-probe-001'
}
$line = $probe | ConvertTo-Json -Compress

[System.IO.File]::AppendAllText(
    $labLogPath,
    $line + [Environment]::NewLine,
    [System.Text.UTF8Encoding]::new($false)
)
```

Probe không chứa secret. Dấu mốc xuất hiện trong message và một thuộc tính để dễ kiểm tra các lớp xử lý.

### Những điều phải biết trước khi đánh giá

- Path host có được Agent nhìn thấy theo cấu hình không?
- Source đã sẵn sàng đọc record mới chưa?
- Pipeline có giữ hoặc biến đổi dấu mốc thế nào?
- Record info lab này có thuộc chính sách index mong muốn không?
- Khoảng chờ dự kiến gồm thu thập, flush, chuyển tiếp và truy vấn là gì?

Nếu chính sách loại record này, việc không tìm thấy có thể đúng thiết kế. Chọn phép thử tương ứng hoặc ghi kết luận đó; không giả định mọi probe phải qua mọi index.

## 13. Ghi bằng chứng ở từng chặng của probe

| Chặng | Bằng chứng muốn có | Nếu chưa có |
| --- | --- | --- |
| Nguồn | Dòng có dấu mốc, timestamp và newline | Kiểm tra cách ghi cùng path |
| Agent đọc | Nguồn hoạt động, không lỗi liên quan, thông tin nhận theo phạm vi | Kiểm tra quyền, filter, rotation hoặc multiline |
| Chuyển tiếp | Không có lỗi mới trong cửa sổ, bằng chứng gửi phù hợp | Kiểm tra mạng, key, site và queue |
| Xử lý | Fixture hoặc record cho thấy field sau pipeline | Kiểm tra parser, remapper và dấu mốc bị đổi |
| Index | Routing cùng chính sách giữ đúng | Kiểm tra thứ tự, exclusion, hạn mức và retention |
| Tìm kiếm | Probe tìm được bằng query và thời gian rõ | Kiểm tra quyền, phạm vi và state |

Một số bước chỉ có bằng chứng gián tiếp trong môi trường của bạn. Ghi rõ thay vì trình bày như đã quan sát trực tiếp từng record ở mọi chặng.

Đừng lặp gửi hàng nghìn probe để bù cho thiếu bằng chứng. Một record có dấu mốc và thời điểm rõ thường đủ để chọn bước kiểm tra kế tiếp.

## 14. Ba kết quả khác nhau cần hành động khác nhau

### Tìm thấy sau khi bỏ filter service

Record đã được remap sang service mới. Đối chiếu xem đổi tên có chủ đích không, rồi cập nhật query hoặc sửa pipeline theo hợp đồng.

Không cần gửi lại file chỉ để thay một query cũ.

### Có bằng chứng ingest nhưng index loại đúng chính sách

Đây có thể là hành vi được thiết kế. Nếu nhu cầu điều tra cần giữ loại record đó, đánh giá lại phạm vi lưu với người phụ trách và tác động dữ liệu cùng chi phí.

Không gọi việc không được index là lỗi Agent khi bằng chứng cho thấy đường gửi hoạt động.

### Agent chưa đọc record mục tiêu

Bộ đếm gửi toàn Agent phản ánh nguồn khác. Tập trung vào path, quyền, filter, node hoặc trạng thái file của nguồn mục tiêu.

Không sửa index để giải quyết record chưa tới ingestion.

## 15. Tránh những hành động làm mất dấu vết

Trước khi đã có giả thuyết rõ, hạn chế những thay đổi làm khó đối chiếu:

- Restart liên tục mà không giữ mốc cùng lỗi hiện tại.
- Xóa trạng thái đọc hoặc offset để thử lại.
- Gửi lại cả file lớn.
- Đổi nhiều lớp collector, pipeline và index cùng lúc.
- Bật giữ mọi logs hoặc tắt các chính sách rộng chỉ để tìm một record.

Những hành động đó có thể tạo trùng, tăng chi phí, thay bộ đếm hoặc làm lịch sử khó giải thích.

Khi cần thay đổi để sửa, ghi phạm vi, lý do và tiêu chí xác nhận. Sau đó dùng dữ liệu mới để kiểm tra, đồng thời giữ rõ phần lịch sử có thể thiếu.

## 16. Xác nhận phục hồi và giới hạn dữ liệu cũ

Sau sửa, kiểm tra:

- Record mới của đúng nguồn được đọc.
- Service, env, status và timestamp đúng.
- Query dự kiến tìm được với quyền phù hợp.
- Index cùng chính sách lưu đáp ứng thiết kế.
- Lỗi hoặc backlog mới không tiếp diễn trong phạm vi cần theo dõi.

Một probe mới tới nơi không chứng minh mọi record cũ đã được gửi bù. Dữ liệu bị loại tại nguồn, vượt giới hạn đệm hoặc chưa từng được archive có thể không còn để khôi phục qua cơ chế phía sau.

Thay parser hoặc filter không tự viết lại mọi lịch sử. Nếu có yêu cầu đọc lại, xác định nguồn còn giữ, chức năng hỗ trợ và tác động trước khi thực hiện theo quy trình.

## 17. Chuẩn bị gói bằng chứng cho người hỗ trợ

Một báo cáo có thể gồm:

```text
Câu hỏi và record mục tiêu:
Service / env / source dự kiến:
Nguồn file, container hoặc pod:
Agent và phiên bản:
Site / organization:

Thời điểm nguồn và múi giờ:
Khoảng query tuyệt đối:
Query cùng phạm vi dữ liệu:

Bằng chứng nguồn có record:
Bằng chứng Agent đọc và gửi, kèm phạm vi bộ đếm:
Lỗi mới trong cửa sổ:
Field sau pipeline hoặc fixture đại diện:
Index routing / exclusion / retention đã kiểm tra:
Quyền và state của người xem:

Chặng cuối đã xác nhận:
Điều còn chưa biết:
Thay đổi đã thử và kết quả:
Probe mới có tới hay không:
Khoảng dữ liệu cũ có thể thiếu:
```

Không gửi API key, token hoặc payload nhạy cảm. Nếu che fixture, giữ đủ cấu trúc và loại ký tự để tái hiện vấn đề parsing, đồng thời nói rõ những phần đã được thay bằng dữ liệu giả.

Nêu câu hỏi cần xác nhận tiếp. “Chưa xác nhận index có giữ record này” giúp xử lý hơn một kết luận chung rằng “Datadog mất logs”.

## 18. Bài tập thực hành tư duy

Một Agent có tổng logs gửi tăng. Record mục tiêu thuộc pod vừa chuyển node. Query dùng service cũ, status error và 15 phút gần nhất. Payload có timestamp trước đó hai giờ. Organization còn có index exclusion cho một số loại record.

Hãy lập thứ tự kiểm tra:

1. Bằng chứng tổng logs gửi còn thiếu điều gì về record mục tiêu?
2. Làm sao chọn đúng Agent cùng nguồn sau khi pod chuyển node?
3. Nên bắt đầu tìm dấu mốc với những điều kiện nào?
4. Cần đối chiếu timestamp và timezone ra sao?
5. Nếu record được tìm với service mới, cần xác định gì trước khi sửa query hoặc pipeline?
6. Khi nào kiểm tra index exclusion và quyền?
7. Vì sao không nên gửi lại cả file ngay?
8. Một probe mới thành công cho phép kết luận gì về hiện tại và chưa kết luận gì về lịch sử?

Bài làm đạt yêu cầu khi xác nhận từng chặng, không dùng bộ đếm tổng làm bằng chứng một-một và phân biệt query không khớp với dữ liệu chưa được thu.

## 19. Tự kiểm tra

1. “Agent đã gửi” cần được gắn với phạm vi và thời gian như thế nào?
2. Vì sao key hợp lệ chưa chứng minh dữ liệu vào đúng organization?
3. Field sau pipeline có thể làm query cũ không khớp ra sao?
4. Dữ liệu tới muộn khác timestamp được hiểu sai như thế nào?
5. Index exclusion khác loại tại collector ở khả năng tìm và phục hồi nào?
6. Quyền cùng state giao diện có thể làm hai người thấy kết quả khác ra sao?
7. Probe cần có những điều kiện gì để kết quả có ý nghĩa?
8. Những thay đổi nào có thể làm mất dấu vết khi đang điều tra?
9. Bằng chứng nào xác nhận đường hiện tại đã phục hồi mà không khẳng định quá mức về dữ liệu cũ?

Hãy trả lời bằng record mục tiêu, query tuyệt đối và chặng cuối đã có bằng chứng. Điều tra có hiệu quả khi bạn biết chính xác nơi record mất dấu hoặc điều kiện nào làm nó nằm ngoài tập đang xem.
