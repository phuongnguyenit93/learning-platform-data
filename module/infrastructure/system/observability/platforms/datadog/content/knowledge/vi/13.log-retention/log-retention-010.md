# Kiểm chứng thay đổi retention mà không suy diễn dữ liệu còn tồn tại

Đổi retention trong Datadog là thay đổi chính sách lưu và khả năng truy vấn. Nó không tự tạo bằng chứng rằng mọi log của khoảng thời gian mới đều đang tồn tại.

Ví dụ, sau khi tăng retention từ 7 lên 15 ngày, giao diện có thể đã hiển thị giá trị 15. Điều đó xác nhận một phần cấu hình, chưa chứng minh dữ liệu của mười ngày trước đã được giữ hoặc được khôi phục. Ngược lại, không tìm thấy một log sau khi giảm retention cũng chưa chứng minh mọi bản sao của nó đã bị xóa ở mọi nơi.

Bài này hướng dẫn kiểm chứng bằng các bản ghi đã biết, phạm vi truy vấn cố định và kết quả trước/sau. Trọng tâm là phân biệt **chính sách đã đổi**, **dữ liệu đang truy vấn được** và **dữ liệu ở các nơi lưu khác**.

Các index, ID, ngày và kết quả bên dưới là ví dụ cho môi trường lab. Bài không thực hiện thay đổi retention trên tài khoản Datadog.

## 1. Tách ba câu hỏi cần xác minh

| Câu hỏi | Bằng chứng phù hợp | Điều chưa được chứng minh |
|---|---|---|
| Cấu hình đã đổi chưa? | Mở lại cấu hình hoặc đọc lại qua API | Mọi log cũ có mặt |
| Một tập log cụ thể còn truy vấn được không? | Tìm theo ID và time range đã xác định | Toàn bộ dữ liệu cùng tuổi còn đủ |
| Dữ liệu có thể tìm ở nơi khác không? | Kiểm tra Flex, archive hoặc historical view tương ứng | Bản gốc trong index hiện tại còn tồn tại |

Một báo cáo tốt trả lời riêng từng câu.

Ví dụ:

> Index lab-apps đã được đọc lại với Standard retention 15 ngày. Ba bản ghi kiểm chứng trong cửa sổ gần đây vẫn được tìm thấy. Chưa xác nhận độ đầy đủ của dữ liệu từ ngày thứ 8 đến ngày thứ 15.

Cách viết này có ích hơn “Đã tăng retention thành công, dữ liệu cũ vẫn còn” khi chưa có lượt tìm cụ thể.

### Cấu hình là quy tắc, không phải bản kiểm kê

Một quy tắc “giữ tối đa theo thời hạn đang cấu hình” không cho biết:

- Ứng dụng có phát sinh sự kiện cần tìm không.
- Log có tới Datadog không.
- Log được định tuyến vào index nào.
- Exclusion hoặc quota có làm nó không được index không.
- Trước đó dữ liệu đã hết hạn hay chưa.
- Người đang tìm có quyền đọc không.
- Có bản sao archive hoặc dữ liệu rehydrate không.

Mỗi câu cần nguồn bằng chứng tương ứng. Không dùng một con số retention để thay thế cả chuỗi kiểm chứng.

## 2. Đọc đúng retention của Standard và Flex

Datadog cho phép cập nhật retention theo những giá trị được tài khoản và hợp đồng hỗ trợ. Trước khi thử, xác nhận lựa chọn thực tế của index thay vì giả định mọi tài khoản đều có cùng thời hạn. [Tài liệu Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/#update-log-retention)

API mô tả hai trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| `num_retention_days` | Số ngày ở Standard Tier trước khi chuyển sang Flex hoặc bị loại khỏi index theo cấu hình |
| `num_flex_logs_retention_days` | Tổng số ngày ở Standard và Flex trước khi bị xóa khỏi index |

Tài liệu cũng nêu thay đổi các giá trị này ảnh hưởng tới log đã có trong index và có thể ảnh hưởng chi phí. Không coi retention mới chỉ áp dụng cho log đến sau thời điểm chỉnh sửa. [Tài liệu API Update an index](https://docs.datadoghq.com/api/latest/logs-indexes/update-an-index/)

### Tổng thời hạn không phải số ngày cộng thêm

Ví dụ giả định tài khoản hỗ trợ:

```json
{
  "num_retention_days": 3,
  "num_flex_logs_retention_days": 30
}
```

Đây là trích đoạn để giải thích hai giá trị, không phải toàn bộ request cập nhật index.

Cách hiểu:

```text
Standard: 3 ngày
Tổng Standard + Flex: 30 ngày
```

Không đọc thành 3 ngày Standard cộng thêm 30 ngày Flex, tổng 33 ngày.

Nếu chỉ giảm Standard từ 7 xuống 3 nhưng giữ tổng thời hạn Flex là 30, việc một log cũ không còn xuất hiện trong truy vấn Standard chưa đủ để gọi là mất dữ liệu. Cần kiểm tra phạm vi Flex phù hợp.

Flex là một tầng lưu và truy vấn riêng trong chiến lược Log Management; có thể giữ log ở Standard trước rồi tiếp tục bằng Flex. Khả năng sử dụng giữa các tầng không hoàn toàn giống nhau, chẳng hạn log monitor không được hỗ trợ trên Flex. [Tài liệu Flex Logs](https://docs.datadoghq.com/logs/log_configuration/flex_logs/)

## 3. Hiểu ảnh hưởng khi tăng, giảm và khôi phục cấu hình

| Thay đổi | Điều cần kiểm chứng | Suy luận cần tránh |
|---|---|---|
| Tăng Standard retention | Giá trị mới và khả năng truy vấn các nhóm tuổi cụ thể | “Mọi log đã hết hạn sẽ xuất hiện lại” |
| Giảm Standard retention, không có Flex | Khả năng truy vấn các nhóm bị tác động | “Còn thấy ngay sau lưu nên dữ liệu sẽ luôn còn” |
| Giảm Standard, giữ tổng Flex | Dữ liệu ở từng tier và các công cụ phụ thuộc | “Không thấy trong Standard nghĩa là đã xóa mọi nơi” |
| Giảm tổng thời hạn | Nhóm dữ liệu gần và vượt ranh giới mới | “Chỉ log mới bị ảnh hưởng” |
| Đổi lại giá trị cũ | Cấu hình đã trở lại và dữ liệu thực tế | “Khôi phục cấu hình đồng nghĩa khôi phục dữ liệu” |

### Tăng retention không phải một thao tác phục hồi lịch sử

Giả sử một index từng giữ 7 ngày. Tại thời điểm đổi sang 15 ngày, một bản ghi mười ngày tuổi có thể đã không còn trong index.

Việc tăng thời hạn không phải yêu cầu đọc archive hoặc tái tạo bản ghi đó. Nếu cần dữ liệu lịch sử, phải xác nhận nó đang tồn tại ở nguồn nào và dùng cơ chế truy cập phù hợp.

Nếu bản ghi mười ngày tuổi bất ngờ xuất hiện sau thay đổi, vẫn cần kiểm tra nó đến từ đâu: một tier khác, historical view, index khác hay một bản ghi được đưa lại vào hệ thống. Không dùng riêng sự xuất hiện ấy để kết luận Datadog đã tự khôi phục mọi dữ liệu hết hạn.

### Giảm retention cần đánh giá như một thay đổi dữ liệu đang có

Không chờ tới lúc đã lưu rồi mới hỏi nhóm nào đang cần các log cũ. Lập danh sách dữ liệu, dashboard và quy trình điều tra chịu ảnh hưởng trước khi thay đổi.

Tài liệu hướng dẫn retention như cách làm log hết hạn sớm hơn. Tuy nhiên, quan sát “không truy vấn được” không phải bằng chứng độc lập về thời điểm xóa vật lý của mọi bản sao. [Tài liệu kiểm tra retention của log](https://docs.datadoghq.com/logs/guide/delete_logs_with_sensitive_data/#check-your-log-retention-period)

### Quay lại giá trị cũ không phải phương án cứu dữ liệu đã mất

Có thể chuẩn bị cách hoàn nguyên cấu hình để xử lý một lựa chọn sai. Nhưng không dùng nó như bảo đảm dữ liệu sẽ được phục hồi sau khi đã chịu chính sách ngắn hơn.

Kế hoạch hoàn nguyên phải viết hai phần:

```text
Hoàn nguyên cấu hình:
Đưa các giá trị chính sách về trạng thái được chọn.

Phục hồi hoặc tìm lại dữ liệu:
Xác nhận nguồn còn dữ liệu, quyền đọc và cơ chế truy cập.
```

Hai phần có thể liên quan nhưng không thay thế nhau.

## 4. Lập bản ghi cấu hình trước thay đổi

Trước khi kiểm chứng, ghi đúng tài nguyên đang xét:

```text
Tổ chức và Datadog site
Tên index
Standard retention
Tổng thời hạn Flex, nếu dùng
Trạng thái các tier
Index filter và thứ tự index
Exclusion filters, thứ tự và trạng thái
Daily quota và thời điểm reset
Phạm vi quyền đọc dùng khi kiểm chứng
Archive liên quan
Historical view đang được chọn
Thời điểm ghi nhận theo UTC
```

Mục đích là tránh gán mọi khác biệt sau đó cho retention.

Ví dụ, nếu cùng lúc đổi index filter, một ID mới đi sang index khác có thể trông giống dữ liệu biến mất. Nếu cùng lúc quota cạn, nhóm log mới không xuất hiện cũng không phải bằng chứng về tác động của retention.

### Kiểm tra quyền chỉnh và quyền đọc

Quyền `logs_modify_indexes` bao gồm khả năng thay đổi retention của index. Quyền thao tác cấu hình và quyền đọc dữ liệu vẫn phải được kiểm tra riêng theo vai trò và phạm vi của tổ chức. [Tài liệu Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/#logs_modify_indexes)

Một người sửa được cấu hình nhưng không nhìn thấy tất cả dữ liệu không phải người kiểm chứng đầy đủ cho mọi nhóm log.

Trong bài thực hành, dùng một vai trò được xác định và giữ nhất quán. Nếu đổi vai trò giữa hai lượt tìm, ghi rõ đây là một biến thay đổi.

## 5. Chọn bản ghi kiểm chứng đã biết tồn tại

Một truy vấn rộng như `service:shop-api` không đủ mạnh để xác nhận tác động lên một nhóm dữ liệu cụ thể. Nên dùng các bản ghi có định danh rõ, đã được quan sát trước thay đổi.

Gợi ý trường kiểm chứng cho lab:

```json
{
  "service": "retention-lab",
  "env": "lab",
  "retention_probe_id": "ret-probe-b",
  "event": {
    "name": "retention_verification"
  },
  "message": "Retention verification event"
}
```

Trường này là ví dụ của bài tập, không phải trường mặc định Datadog.

Các bản ghi cần được phát sinh và thu thập trong quá trình lab bình thường. Không tạo ngay một log rồi chỉ đặt timestamp lùi mười ngày để gọi nó là dữ liệu đã được lưu mười ngày. Cách đó không tái tạo lịch sử lưu trữ và có thể gặp quy tắc xử lý timestamp hoặc ingest khác.

### Chuẩn bị nhiều nhóm

| Nhóm | Vai trò kiểm chứng | Bằng chứng trước thay đổi |
|---|---|---|
| A — gần đây | Kiểm tra dữ liệu còn nằm rõ trong phạm vi giữ | Đã mở được bản ghi cụ thể |
| B — giữa hai thời hạn | Nhóm có khả năng chịu tác động chính | Đã mở được bản ghi cụ thể |
| C — cũ hơn thời hạn ban đầu | Kiểm tra giới hạn của suy luận phục hồi | Ghi rõ có hay không có bằng chứng từng được index |
| D — mới sau thay đổi | Kiểm tra đường ingest hiện tại | Chỉ được tạo sau mốc thay đổi |
| E — archive | Kiểm tra đường lưu khác | Có bằng chứng đọc được object hoặc log tương ứng |

Không cần tất cả nhóm có cùng số lượng. Mỗi nhóm trả lời một câu hỏi khác nhau.

### Tránh chỉ chọn bản ghi ở sát ranh giới

Một log nằm ngay sát mốc thời hạn có thể khó diễn giải do cách chọn thời gian, độ chính xác timestamp và thời điểm kiểm tra.

Để kiểm tra cơ bản, chọn nhóm rõ ràng bên trong và bên ngoài các khoảng quan tâm. Các trường hợp sát ranh giới là phần kiểm tra bổ sung khi cần, không phải bằng chứng duy nhất.

## 6. Cố định truy vấn, thời gian và nguồn dữ liệu

Một tìm kiếm Log Explorer gồm cả query lẫn khoảng thời gian. Dùng cùng chuỗi query nhưng đổi time range vẫn tạo hai phép tìm khác nhau. [Tài liệu Search Logs](https://docs.datadoghq.com/logs/explorer/search/)

Ví dụ query:

```text
index:retention-lab env:lab service:retention-lab
@retention_probe_id:"ret-probe-b"
```

Cần ghi thêm:

```text
Time range tuyệt đối bao quanh timestamp của bản ghi
Tier được chọn
Index hoặc historical index được chọn
Người dùng hoặc vai trò
Thời điểm thực hiện phép tìm
Trạng thái hoàn tất hoặc lỗi của truy vấn
```

Không chỉ lưu một ảnh có dòng “No logs found” mà thiếu phạm vi.

### Dùng khoảng thời gian tuyệt đối để so sánh

Nếu trước thay đổi chọn “Past 15 days”, sau đó một giờ vẫn chọn “Past 15 days”, hai cửa sổ đã dịch chuyển. Bản ghi sát mép có thể ra khỏi phạm vi tìm dù không có thay đổi retention.

Để đối chiếu một ID, dùng một cửa sổ tuyệt đối nhỏ quanh timestamp đã biết.

Ví dụ minh họa:

```text
Probe B có timestamp quan sát:
2026-11-19T02:00:00Z

Cửa sổ tìm:
2026-11-19T01:55:00Z
đến
2026-11-19T02:05:00Z
```

Không coi timestamp hiển thị là công thức duy nhất tính chính xác thời điểm xóa. Trong kiểm chứng, nó phục vụ xác định sự kiện và phạm vi tìm; kết luận về sự có mặt vẫn dựa vào quan sát thực tế cùng tài liệu của nền tảng.

### Phân biệt bản ghi gốc và bản ghi được đưa lại

Nếu có quy trình replay hoặc rehydrate, một ID nghiệp vụ có thể xuất hiện trong nhiều ngữ cảnh lưu. Ghi thêm các dấu hiệu phân biệt như index, tier, thời điểm quan sát và metadata phù hợp.

Chỉ thấy cùng message hoặc cùng order ID không đủ chứng minh đó là cùng bản ghi gốc vẫn còn trong index cũ.

## 7. Tình huống A: giảm Standard từ 15 xuống 7 ngày

Giả định đây là index lab chỉ dùng Standard, và các giá trị đều được tài khoản hỗ trợ.

Mốc thay đổi:

```text
T0 = 2026-11-29T03:00:00Z
Standard retention trước: 15 ngày
Standard retention sau: 7 ngày
Flex: không dùng trong tình huống này
```

Bảng trước thay đổi:

| Probe | Nhóm thời gian minh họa | Kết quả baseline |
|---|---|---|
| A | Khoảng 2 ngày trước | Đã tìm thấy trong index lab |
| B | Khoảng 10 ngày trước | Đã tìm thấy trong index lab |
| C | Khoảng 20 ngày trước | Không tìm thấy trong phạm vi đã kiểm tra |

Điểm quan trọng: B có bằng chứng baseline tồn tại. C không có mặt trước thay đổi nên không thể dùng việc C tiếp tục vắng mặt để chứng minh thay đổi mới đã xóa nó.

### Quy trình kiểm chứng

1. Ghi cấu hình và baseline của A, B, C.
2. Thực hiện thay đổi retention trong phạm vi lab đã chọn.
3. Đọc lại cấu hình để xác nhận giá trị 7.
4. Chạy lại cùng truy vấn tuyệt đối cho A và B.
5. Ghi thời điểm cùng trạng thái truy vấn.
6. Tạo D mới để kiểm tra đường thu thập hiện tại.
7. Kiểm tra riêng archive nếu đó là một phần mục tiêu bài tập.

Ví dụ kết quả giả định để học cách báo cáo:

| Probe | Trước | Sau tại lần kiểm tra T1 | Diễn giải có giới hạn |
|---|---|---|---|
| A | Tìm thấy | Tìm thấy | Probe gần đây còn truy vấn được |
| B | Tìm thấy | Không tìm thấy | Khả năng truy vấn B trong phạm vi này đã thay đổi |
| C | Không tìm thấy | Không tìm thấy | Không có thêm bằng chứng về tác động mới |
| D | Chưa phát sinh | Tìm thấy | Đường ingest của probe mới hoạt động |

Không viết “mọi log hơn 7 ngày đã bị xóa vĩnh viễn” từ bảng này. Ta đã kiểm tra một số probe và một phạm vi cụ thể, chưa kiểm kê mọi nơi lưu.

Nếu B vẫn xuất hiện trong một lần đọc ngay sau thay đổi, ghi đúng quan sát và kiểm tra nguồn, tier, thời gian cùng hành vi hiện tại. Không tự đặt một thời gian chờ cố định rồi coi đó là cam kết xóa của Datadog.

## 8. Tình huống B: tăng Standard từ 7 lên 15 ngày

Giả định không dùng Flex trong tình huống này.

Cấu hình đọc lại có giá trị 15. Tiếp theo cần phân biệt:

| Nhóm | Câu hỏi |
|---|---|
| Log gần đây còn trong index | Có thể tiếp tục truy vấn sau thay đổi không? |
| Log ở khoảng 8–15 ngày | Có thực sự tồn tại ở nguồn đang chọn không? |
| Log mới sau thay đổi | Có được thu thập và định tuyến đúng không? |
| Log lịch sử đã không còn | Có nguồn archive hoặc bản lưu khác để tìm không? |

Một kết quả giả định:

```text
Cấu hình đọc lại: 15 ngày
Probe A gần đây: tìm thấy
Probe B mười ngày trước: không tìm thấy cả trước và sau
Probe D mới: tìm thấy
```

Báo cáo phù hợp:

> Giá trị Standard retention đã được cập nhật và đọc lại là 15 ngày. Các probe gần đây và probe mới được tìm thấy. Chưa tìm thấy probe B trong phạm vi đã kiểm tra; thao tác tăng retention không phải bằng chứng khôi phục dữ liệu lịch sử.

Không báo “lỗi tăng retention” chỉ vì một log cũ không xuất hiện. Trước hết cần chứng minh bản ghi đó còn thuộc dữ liệu có thể giữ ở thời điểm thay đổi hoặc có một nguồn phục hồi thích hợp.

### Cần theo dõi theo thời gian nếu muốn kiểm chứng độ dài giữ mới

Ngay sau thay đổi, một probe mới chưa thể chứng minh nó sẽ còn truy vấn được ở ngày thứ 10.

Muốn đánh giá điều đó, cần có kế hoạch kiểm tra ở các mốc tuổi phù hợp, dùng bản ghi gốc đã được quan sát và giữ thông tin baseline. Đến mỗi mốc, vẫn kiểm tra quyền, nguồn và phạm vi tìm.

Phân biệt:

```text
Đã xác nhận cấu hình mới hôm nay
```

với:

```text
Đã quan sát một nhóm probe còn truy vấn được qua các mốc của thời hạn mới
```

Đó là hai mức bằng chứng khác nhau, không cần gộp thành một câu “đã kiểm chứng đầy đủ”.

## 9. Tình huống C: Standard ngắn hơn nhưng Flex vẫn giữ

Giả định:

```text
Trước:
Standard 7 ngày
Tổng Standard + Flex 30 ngày

Sau:
Standard 3 ngày
Tổng Standard + Flex vẫn 30 ngày
```

Probe F được quan sát trong dữ liệu khoảng 5 ngày trước.

Ma trận cần kiểm tra:

| Nguồn truy vấn | Trước thay đổi | Sau thay đổi cần xác minh |
|---|---|---|
| Standard | Probe có thể đã được tìm thấy | Còn được trả trong phạm vi Standard không? |
| Flex | Ghi trạng thái thực tế | Có tìm được probe tại đây không? |
| Archive | Kiểm tra nếu có mục tiêu này | Có bản ghi tương ứng đã lưu riêng không? |

Một kết quả F không còn ở Standard nhưng tìm được ở Flex phù hợp với việc cần truy cập qua tầng khác. Nó không chứng minh mọi dữ liệu 3–30 ngày đều đầy đủ.

### Kiểm tra công cụ phụ thuộc

Dữ liệu còn truy vấn được qua Flex không có nghĩa mọi monitor hoặc tính năng dùng Standard tiếp tục hoạt động giống trước.

Cần xem từng phụ thuộc:

- Dashboard đang chọn nguồn nào?
- Log monitor dựa trên dữ liệu nào?
- Người điều tra có quyền truy cập tầng phù hợp không?
- Lượt truy vấn Flex có hoàn tất hay gặp giới hạn?
- Link điều tra có giữ đúng lựa chọn nguồn không?

Dùng kết quả kiểm chứng để cập nhật quy trình vận hành, không chỉ bảng cấu hình.

## 10. Xác minh archive như một nguồn độc lập

Retention của index không phải chính sách lifecycle của bucket archive.

Muốn khẳng định dữ liệu có thể tìm lại qua archive, cần kiểm tra:

```text
Archive nào nhận loại log này?
Cấu hình đã tồn tại từ lúc nào?
Ngày và phạm vi đó đã được ghi thành công chưa?
Object còn tồn tại không?
Storage class và quyền đọc có phù hợp không?
Có thể tìm đúng probe bằng cơ chế được hỗ trợ không?
```

Các metric `datadog.archives.logs.count` và `datadog.archives.logs.bytes` phản ánh log đã archive thành công. Chúng hữu ích cho tình trạng đường lưu, nhưng một tổng số tăng không tự xác nhận một probe cụ thể đã được lưu. [Tài liệu Log Archives](https://docs.datadoghq.com/logs/log_configuration/archives/)

Ví dụ:

```text
Probe B không còn trong index hiện tại.
Một lượt tìm archive xác định được đúng probe B.
```

Kết luận phù hợp:

> Có bằng chứng đọc được probe B từ archive được chọn.

Kết luận chưa đủ cơ sở:

> Mọi log bị retention loại đều chắc chắn có trong archive.

### Tìm trực tiếp hoặc rehydrate

Archive Search cho phép đọc log từ archive mà không rehydrate trước; kết quả Search có cơ chế giữ tạm và phạm vi riêng. Khi cần dùng dữ liệu lịch sử rộng hơn trong nền tảng hoặc giữ lâu hơn, có thể cần rehydrate. [Tài liệu Archive Search](https://docs.datadoghq.com/logs/explorer/archive_search/)

Rehydration tạo một phạm vi dữ liệu lịch sử với lựa chọn thời gian, query và retention của nó. Việc tìm thấy log ở historical view sau đó không đồng nghĩa retention của index gốc đã được “hoàn tác”. [Tài liệu Rehydrating from Archives](https://docs.datadoghq.com/logs/log_configuration/rehydrating/)

Trong báo cáo, ghi nguồn tìm thấy:

```text
Standard index gốc
Flex của index
Kết quả Archive Search
Historical view đã rehydrate
Nguồn lưu khác được xác định
```

Tên nguồn giúp người tiếp nhận biết họ có thể truy vấn dữ liệu ở đâu và trong bao lâu.

## 11. Đọc lại cấu hình và ghi nhận thời điểm thay đổi

Một thay đổi chỉ được mô tả là đã lưu khi đã mở lại hoặc đọc lại giá trị thực tế. Không dựa vào ô nhập trước khi bấm lưu.

Quy trình cấu hình:

1. Ghi bản trước thay đổi.
2. Chọn chính sách mới trong đúng index.
3. Lưu và ghi mốc thời gian.
4. Mở lại cấu hình hoặc đọc qua API.
5. Đối chiếu các trường retention.
6. Kiểm tra các trường liên quan không bị thay đổi ngoài dự kiến.
7. Thực hiện kiểm chứng dữ liệu riêng.

Nếu cập nhật bằng API PUT, tài liệu mô tả thao tác thay thế cấu hình index bằng cấu hình gửi lên. Không gửi một trích đoạn hai trường như thể đó luôn là bản cập nhật đầy đủ an toàn. [Tài liệu API Update an index](https://docs.datadoghq.com/api/latest/logs-indexes/update-an-index/)

### Audit Trail bổ sung bối cảnh thay đổi

Khi tổ chức có Audit Trail phù hợp, có thể dùng sự kiện để đối chiếu người thay đổi và thời điểm cập nhật retention hoặc chính sách log. [Tài liệu Datadog Audit Trail](https://docs.datadoghq.com/account_management/audit_trail/)

Audit event hỗ trợ câu hỏi “ai đổi gì, lúc nào”. Nó không thay thế lượt tìm một bản ghi cụ thể.

Một chuỗi bằng chứng mạnh hơn là:

```text
Cấu hình trước
    → sự kiện hoặc mốc thay đổi
    → cấu hình đọc lại
    → kết quả truy vấn các probe
    → báo cáo có phạm vi
```

Nếu một giá trị bị đổi lại bởi quy trình cấu hình tự động, việc đọc lại sau đó và kiểm tra audit giúp nhận ra nguyên nhân mà chỉ nhìn ảnh chụp trước lưu không thấy được.

## 12. Phân loại kết quả kiểm chứng

Nên dùng ít nhất ba trạng thái trong tài liệu vận hành:

| Trạng thái | Khi sử dụng |
|---|---|
| Đạt theo phạm vi đã nêu | Cấu hình đọc lại đúng, phép tìm hoàn tất và các tiêu chí cụ thể được đáp ứng |
| Không đạt | Có bằng chứng mâu thuẫn với tiêu chí kiểm tra đã xác định |
| Chưa kết luận | Thiếu baseline, truy vấn lỗi, quyền hoặc nguồn chưa rõ |

Ví dụ tiêu chí:

```text
C1: Đọc lại được Standard retention là 7 ngày.
C2: Index và các chính sách ngoài retention khớp trạng thái dự kiến.
C3: Probe A gần đây vẫn tìm được trong cùng phạm vi.
C4: Ghi nhận được trạng thái truy vấn probe B sau thay đổi.
C5: Probe D mới xuất hiện ở đúng index.
C6: Nếu mục tiêu có archive, tìm đúng probe ở archive đã chọn.
```

C4 là yêu cầu thu bằng chứng, không tự định nghĩa một kết quả quan sát bất kỳ là đúng. Kết quả phải được diễn giải theo chính sách, nguồn và khả năng hiện tại của nền tảng.

### Không đánh dấu “mất dữ liệu” từ lỗi truy vấn

Các kết quả sau không tương đương:

```text
Query hoàn tất, không có bản ghi phù hợp
Query chưa hoàn tất
Query bị giới hạn
Query bị lỗi
Không có quyền đọc
Nguồn dữ liệu chưa được chọn
```

Chỉ trường hợp đầu mới là một quan sát âm hợp lệ trong phạm vi đã thực hiện. Ngay cả vậy, nó vẫn không chứng minh bản ghi chưa từng tồn tại hoặc không còn ở nơi nào khác.

### Không mở rộng kết luận từ mẫu nhỏ

Nếu ba probe còn truy vấn được, kết luận là ba probe đó còn truy vấn được tại thời điểm kiểm tra. Muốn đánh giá độ đầy đủ của cả nguồn log, cần thiết kế đối soát phù hợp với nguồn phát sinh, chính sách sampling và các nhóm dữ liệu.

Bài kiểm chứng retention không nên vô tình trở thành lời cam kết rằng toàn bộ luồng thu thập không mất sự kiện.

## 13. Những sai lệch thường bị gán nhầm cho retention

| Hiện tượng | Giả thuyết khác cần loại trừ |
|---|---|
| Một ID không xuất hiện sau thay đổi | Sai time range, đổi schema, chọn nhầm tier hoặc index |
| Log mới ngừng xuất hiện | Quota cạn, exclusion thay đổi, đường thu thập lỗi |
| Chỉ một người không thấy log | Quyền hoặc restriction query khác |
| Log cũ xuất hiện lại | Historical index, Flex, replay hoặc query mở rộng |
| Dashboard vẫn có số liệu | Widget dùng metric hoặc nguồn khác |
| Count giảm nhưng probe vẫn còn | Phạm vi hoặc sampling thay đổi, tập dữ liệu khác |
| Tìm được một log cùng message | Có thể là bản ghi khác hoặc một bản sao được đưa lại |
| Đổi retention về giá trị cũ nhưng dữ liệu không trở lại | Khôi phục cấu hình chưa phải phục hồi dữ liệu |
| Archive có tổng byte tăng | Chưa xác minh đúng probe hoặc đúng thời kỳ |
| Một ảnh chụp cho thấy 15 ngày | Chưa chứng minh cấu hình hiện tại và dữ liệu thực tế |

### Dashboard còn số liệu chưa chứng minh raw log còn tồn tại

Một widget có thể dùng metric sinh từ log, nguồn log khác hoặc phạm vi thời gian khác. Khi đánh giá sự tồn tại của bản ghi gốc, phải mở hoặc tìm đúng bản ghi trong đúng nguồn.

Tương tự, một liên kết đã lưu có thể mở tới cửa sổ tương đối mới hoặc index mặc định. Xác nhận lại các lựa chọn trước khi dùng kết quả như bằng chứng.

## 14. Bài thực hành và báo cáo có thể kiểm tra lại

### Kế hoạch thực hành

Dùng một index lab có các probe được thu thập tự nhiên qua thời gian. Chọn một thay đổi mà tài khoản hỗ trợ và phù hợp mục tiêu lab.

Sản phẩm cần có:

1. Cấu hình trước thay đổi.
2. Danh sách probe với ID, timestamp, nguồn và baseline.
3. Giá trị retention mới cùng mốc lưu.
4. Cấu hình đã đọc lại.
5. Query và time range tuyệt đối cho từng probe.
6. Kết quả từng nguồn sau thay đổi.
7. Giới hạn và các điểm chưa kết luận.
8. Hướng tìm dữ liệu lịch sử nếu cần.

Mẫu báo cáo:

```text
Tài nguyên:
Index và tổ chức/site

Mục tiêu:
Thay đổi Standard retention hoặc tổng thời hạn tương ứng

Trước:
Các giá trị cấu hình và mốc ghi nhận

Sau:
Các giá trị đã đọc lại và mốc ghi nhận

Probe:
ID, timestamp, baseline, tier/index

Phép tìm:
Query, time range tuyệt đối, nguồn, vai trò

Quan sát:
Found / Not found / Query error / Not checked
Kèm thời điểm và trạng thái hoàn tất

Kết luận:
Chỉ nêu điều được các bằng chứng trên hỗ trợ

Chưa xác minh:
Nguồn hoặc nhóm thời gian còn thiếu

Bước tiếp theo:
Đối soát, tìm archive hoặc đánh giá phục hồi nếu cần
```

### Bài tập A — cấu hình đúng nhưng chưa có bằng chứng lịch sử

Sau khi đổi 7 lên 15 ngày, giao diện đọc lại là 15. Chỉ tìm log trong 24 giờ gần nhất và thấy bình thường. Có thể báo dữ liệu mười ngày trước được giữ đầy đủ không?

Không. Phép tìm chưa kiểm tra khoảng đó. Báo được cấu hình mới và khả năng truy vấn của dữ liệu gần đây trong phạm vi đã thử.

### Bài tập B — không thấy trong Standard

Giảm Standard từ 7 xuống 3, giữ tổng Standard + Flex là 30. Một probe năm ngày trước không thấy khi chỉ chọn Standard. Cần làm gì?

Kiểm tra Flex với cùng ID và cửa sổ tuyệt đối, đồng thời xác nhận quyền và trạng thái truy vấn. Không gọi là mất mọi bản sao từ kết quả Standard riêng lẻ.

### Bài tập C — hoàn nguyên chính sách

Đã giảm retention rồi nhận ra cần một log cũ. Đổi về thời hạn dài hơn có đủ để bảo đảm tìm lại log không?

Không. Cần kiểm tra dữ liệu còn trong tier nào hoặc nguồn lưu nào. Nếu chỉ có ở archive, sử dụng đường tìm hoặc rehydration phù hợp; ghi rõ nguồn phục hồi.

### Bài tập D — baseline thiếu

Probe X không tìm thấy trước và sau thay đổi. Có thể dùng nó để chứng minh thay đổi đã xóa dữ liệu không?

Không. Thiếu bằng chứng X có mặt trong nguồn kiểm tra trước thay đổi. X chỉ cho biết hai phép tìm không thấy trong các phạm vi đã ghi.

### Câu hỏi tự kiểm tra

1. Bằng chứng cấu hình khác bằng chứng dữ liệu ở đâu?
2. Hai trường retention của Standard và Flex có ý nghĩa gì?
3. Vì sao tổng thời hạn Flex không phải số ngày cộng thêm?
4. Tăng retention khác thao tác khôi phục dữ liệu lịch sử như thế nào?
5. Vì sao giảm retention có thể ảnh hưởng log đã có?
6. Bản ghi kiểm chứng cần những thông tin baseline nào?
7. Tại sao nên dùng time range tuyệt đối khi so sánh?
8. Tìm thấy log trong historical view chứng minh điều gì và chưa chứng minh điều gì?
9. Khi nào phải ghi “chưa kết luận” thay vì “không còn dữ liệu”?
10. Một báo cáo cần nêu nguồn, quyền và giới hạn ra sao để người khác kiểm tra lại?

Bạn đã nắm được chủ đề khi có thể xác nhận thay đổi chính sách, kiểm tra một tập dữ liệu cụ thể và diễn đạt rõ phần nào còn tồn tại theo quan sát, phần nào cần nguồn bằng chứng khác.