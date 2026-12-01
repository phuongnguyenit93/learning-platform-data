# Phân biệt hành động giảm tác động với điều tra nguyên nhân

Trong một sự cố vận hành, hai câu hỏi thường xuất hiện cùng lúc: **Làm gì để người dùng ít bị ảnh hưởng hơn ngay bây giờ?** và **Điều gì đã khiến hệ thống rơi vào tình trạng này?** Câu hỏi thứ nhất dẫn tới hành động giảm tác động (*mitigation*); câu hỏi thứ hai dẫn tới điều tra nguyên nhân (*investigation*). Cả hai đều cần thiết, nhưng có mục tiêu, cách làm và tiêu chí thành công khác nhau.

Trong phạm vi **DEVOPS_ALERTING_STRATEGY**, triage sử dụng cảnh báo vận hành có thể hành động được thiết kế từ tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Ngưỡng cảnh báo cần bám theo mục tiêu SLO; grouping và inhibition giúp giảm nhiễu; routing đưa cảnh báo tới đội trực phù hợp; runbook cùng các bài kiểm thử xác nhận toàn bộ đường truyền cảnh báo có thể sử dụng khi sự cố xảy ra.

Với chiến lược cảnh báo vận hành, phân biệt hai mục tiêu này giúp người trực không mất thời gian tìm một lời giải thích hoàn hảo trong khi lỗi vẫn đang ảnh hưởng người dùng. Cảnh báo tốt phải cho biết triệu chứng nào đang xảy ra, phạm vi ảnh hưởng ra sao, SLO nào đang bị đe dọa, đội nào cần phản ứng và runbook nào hỗ trợ quyết định tiếp theo.

Sau bài học, người học có thể:

- Phân biệt triệu chứng, hành động giảm tác động, nguyên nhân trực tiếp và nguyên nhân gốc.
- Quyết định khi nào cần ưu tiên khôi phục dịch vụ và khi nào có thể dành thời gian điều tra.
- Chọn biện pháp giảm tác động có phạm vi rõ ràng, có thể kiểm chứng và có đường quay lui.
- Thu thập bằng chứng để kiểm tra giả thuyết mà không làm mất dấu vết sự cố.
- Thiết kế cảnh báo, phân tuyến và runbook giúp người trực thực hiện đúng hai loại công việc này.

## 1. Hai mục tiêu khác nhau

### Hành động giảm tác động

Hành động giảm tác động thay đổi trạng thái vận hành để giảm số người dùng bị ảnh hưởng, giảm mức độ lỗi hoặc ngăn sự cố lan rộng. Nó có thể khôi phục hoàn toàn dịch vụ, hoặc chỉ đưa hệ thống về trạng thái đủ an toàn trong lúc đội ngũ tiếp tục xử lý.

Ví dụ:

- Rollback bản phát hành vừa triển khai khi lỗi bắt đầu ngay sau lần phát hành đó.
- Tắt một tính năng đang gây lỗi bằng feature flag.
- Chuyển lưu lượng sang vùng hoặc cụm còn khỏe mạnh.
- Giới hạn tốc độ yêu cầu, tạm dừng tác vụ nền không thiết yếu hoặc giảm tải đầu vào.
- Tăng số worker khi hàng đợi tồn đọng và dịch vụ phụ thuộc còn đủ năng lực.
- Bật circuit breaker để ngăn một dịch vụ lỗi kéo theo các dịch vụ khác.

Thành công của mitigation được đo bằng kết quả đối với dịch vụ và người dùng: tỷ lệ giao dịch thành công tăng trở lại, độ trễ giảm, hàng đợi được xử lý, số lỗi giảm, phạm vi ảnh hưởng thu hẹp và tốc độ tiêu thụ error budget trở về mức chấp nhận được. Một thao tác đã chạy thành công về mặt kỹ thuật chưa chứng minh rằng tác động đã giảm.

### Điều tra nguyên nhân

Điều tra nguyên nhân tìm lời giải thích có bằng chứng cho việc sự cố xảy ra. Người điều tra dựng lại dòng thời gian, xác định thay đổi liên quan, kiểm tra log, metric và trace, so sánh nhóm yêu cầu bị lỗi với nhóm bình thường, rồi kiểm chứng các giả thuyết.

Ví dụ:

- Xác định bản phát hành đã đưa vào truy vấn cơ sở dữ liệu gây khóa bảng.
- Tìm ra một dependency bên ngoài phản hồi chậm khiến request bị giữ lâu và làm cạn connection pool.
- Phát hiện retry không có giới hạn đã nhân số yêu cầu khi dịch vụ phụ thuộc gặp lỗi.
- Xác định một thay đổi cấu hình khiến worker xử lý đồng thời quá nhiều tác vụ.

Thành công của investigation là một chuỗi giải thích được hỗ trợ bởi bằng chứng: điều kiện nào xuất hiện trước, thành phần nào bị tác động, cơ chế nào truyền lỗi tới người dùng và yếu tố nào khiến hệ thống không tự phục hồi. Kết luận có thể gồm nguyên nhân trực tiếp, yếu tố góp phần và điểm yếu trong thiết kế hoặc vận hành. Không nên gọi một biểu đồ tăng cao, một dòng log hoặc một thành phần đang quá tải là “nguyên nhân gốc” nếu chưa chứng minh được quan hệ nhân quả.

### Vì sao không nên trộn hai mục tiêu?

Một biện pháp giảm tác động có thể làm triệu chứng biến mất mà chưa giải thích được nguyên nhân. Ngược lại, tìm được nguyên nhân chưa chắc đã khôi phục được dịch vụ. Ví dụ, biết rằng truy vấn mới làm cơ sở dữ liệu quá tải không tự động đưa các giao dịch đang thất bại trở lại trạng thái bình thường.

Trong lúc sự cố đang diễn ra, thứ tự ưu tiên thường là giảm tác động trước, điều tra song song nếu có đủ người, rồi điều tra sâu sau khi hệ thống ổn định. Đây là thứ tự theo rủi ro và mức độ khẩn cấp, không phải quy trình cứng buộc mọi sự cố phải đi qua từng bước giống nhau.

## 2. Ra quyết định dựa trên ảnh hưởng tới người dùng

Không quyết định chỉ dựa vào màu sắc của cảnh báo, CPU hay số lượng alert đang mở. Hãy kết hợp tín hiệu kỹ thuật với trải nghiệm người dùng, phạm vi ảnh hưởng và SLO.

| Tình trạng quan sát được | Ưu tiên | Cách phản ứng |
|---|---|---|
| Người dùng đang gặp lỗi hoặc độ trễ tăng, phạm vi ảnh hưởng mở rộng | Giảm tác động ngay | Xác nhận phạm vi, chọn biện pháp an toàn và đo kết quả liên tục; phân công người khác điều tra nếu có thể |
| Tác động nghiêm trọng, có biện pháp đã biết và có thể quay lui | Giảm tác động | Thực hiện theo runbook, ghi lại thời điểm và người thực hiện, kiểm tra chỉ số sau thay đổi |
| Chưa thấy ảnh hưởng người dùng, tín hiệu bất thường có vẻ hợp lệ | Điều tra có kiểm soát | Kiểm tra xu hướng, dependency và thay đổi gần đây; đặt ngưỡng để chuyển sang xử lý khẩn cấp nếu tác động xuất hiện |
| Có ảnh hưởng nhưng biện pháp dự kiến có thể gây mất dữ liệu hoặc lan rộng sự cố | Khống chế rủi ro và xin hỗ trợ | Chọn biện pháp ít rủi ro hơn, giới hạn phạm vi hoặc chuyển cấp tới người có thẩm quyền |
| Cảnh báo có vẻ sai hoặc trùng lặp | Xác minh tín hiệu | Đối chiếu metric nguồn và ảnh hưởng thực tế; chỉ điều chỉnh hoặc ức chế cảnh báo sau khi hiểu điều kiện kích hoạt |

Một số câu hỏi giúp đưa ra quyết định:

1. Người dùng hoặc luồng nghiệp vụ nào đang bị ảnh hưởng? Có thể định lượng bằng tỷ lệ giao dịch thất bại, số người dùng, khu vực, tenant hoặc thời gian gián đoạn không?
2. Ảnh hưởng đang tăng, giảm hay ổn định? Có dấu hiệu lan sang dịch vụ khác không?
3. SLO nào đang bị vi phạm hoặc có nguy cơ vi phạm? Error budget đang bị tiêu thụ nhanh đến mức nào?
4. Có biện pháp giảm tác động đã được kiểm chứng không? Phạm vi, rủi ro và cách quay lui là gì?
5. Ai sẽ điều tra trong khi người khác thực hiện mitigation? Nếu chỉ có một người trực, công việc nào cần làm trước để giảm rủi ro lớn nhất?

Nếu chưa biết chắc nguyên nhân, vẫn có thể hành động dựa trên triệu chứng đã xác nhận. Chẳng hạn, khi tỷ lệ checkout thất bại tăng mạnh và một dependency thanh toán đang timeout, giới hạn retry hoặc chuyển sang phương án dự phòng đã được kiểm chứng có thể giảm tác động trước khi biết chính xác vì sao dependency timeout.

## 3. Dùng tín hiệu sức khỏe dịch vụ và SLO để xác định mức ưu tiên

### Tách tín hiệu hạ tầng khỏi trải nghiệm người dùng

CPU cao, bộ nhớ tăng hoặc số pod khởi động lại là tín hiệu hữu ích để điều tra, nhưng tự chúng chưa chứng minh người dùng đang bị ảnh hưởng. Ngược lại, một luồng giao dịch có thể thất bại dù CPU vẫn thấp, ví dụ khi một API bên ngoài timeout hoặc chứng thư hết hạn.

Khi triage, ưu tiên ghép tín hiệu theo các lớp:

- **Kết quả người dùng:** tỷ lệ thành công của hành trình quan trọng, số giao dịch lỗi, tỷ lệ đăng nhập hoặc thanh toán thành công.
- **Chất lượng dịch vụ:** availability, tỷ lệ lỗi, latency ở các percentile phù hợp như p95 hoặc p99.
- **Khả năng xử lý:** saturation, connection pool, độ dài và tuổi của hàng đợi, số worker khả dụng.
- **Dependency:** lỗi và latency của cơ sở dữ liệu, message broker, nhà cung cấp bên ngoài hoặc dịch vụ nội bộ.
- **Thay đổi gần đây:** release, cấu hình, feature flag, thay đổi lưu lượng hoặc thay đổi hạ tầng.

Tín hiệu cần được đặt trong ngữ cảnh thời gian và đường cơ sở. Một mức latency vốn cao vào giờ cao điểm có thể bình thường; một mức tăng nhỏ nhưng kéo dài trên luồng thanh toán có thể đe dọa SLO nghiêm trọng hơn.

### Đọc SLO và error budget

SLO mô tả mục tiêu độ tin cậy mà người dùng kỳ vọng trong một cửa sổ thời gian. Error budget là phần sai lỗi được phép trong cửa sổ đó. Khi tỷ lệ lỗi tăng, tốc độ tiêu thụ error budget (*burn rate*) cho biết mức độ nhanh mà hệ thống đang dùng hết ngân sách.

Burn rate cao trong một cửa sổ ngắn có thể báo hiệu sự cố nghiêm trọng cần page đội trực. Burn rate vừa phải nhưng kéo dài cũng có thể cần xử lý vì tổng ngân sách sẽ cạn dần. Hãy dùng nhiều cửa sổ thời gian để tránh phản ứng với một đỉnh nhiễu ngắn, đồng thời không bỏ lỡ sự cố đang kéo dài. Ngưỡng cụ thể phải dựa trên SLO, cửa sổ đánh giá và mức độ quan trọng của hành trình người dùng.

Ví dụ, một dịch vụ có SLO availability 99,9% có error budget 0,1% trong cửa sổ đánh giá. Nếu tỷ lệ lỗi thực tế tăng lên nhiều lần so với ngân sách cho phép, cảnh báo nên chỉ rõ burn rate, cửa sổ đo và hành trình bị ảnh hưởng. Người trực có thể quyết định mitigation dựa trên mức tiêu thụ ngân sách và bằng chứng về tác động, thay vì chỉ nhìn số lỗi tuyệt đối.

### Cảnh báo cần cung cấp ngữ cảnh để hành động

Một cảnh báo có thể hành động nên giúp người trực trả lời nhanh:

- Dịch vụ, môi trường, vùng và luồng nghiệp vụ nào đang có vấn đề?
- Triệu chứng là gì, bắt đầu từ khi nào và đang diễn biến ra sao?
- Mức độ ảnh hưởng tới người dùng và SLO là gì?
- Dashboard, truy vấn log/trace và runbook liên quan nằm ở đâu?
- Đội nào sở hữu dịch vụ và cảnh báo cần được định tuyến tới ai?

Ví dụ phần metadata của một rule cảnh báo (các giá trị URL và tên rule cần được thay bằng tài nguyên thực của hệ thống):

```yaml
labels:
  service: checkout
  severity: page
  team: payments-oncall
annotations:
  summary: "Tỷ lệ checkout thất bại vượt ngưỡng SLO"
  impact: "Giao dịch thanh toán có thể không hoàn tất"
  runbook_url: "https://runbooks.example/checkout-errors"
  dashboard_url: "https://monitoring.example/d/checkout"
```

Metadata giúp định tuyến và mở đúng tài liệu, nhưng runbook vẫn phải giải thích cách xác minh tác động và lựa chọn hành động. Một alert chỉ ghi “CPU cao” hoặc “pod restart” mà không chỉ ra lý do người trực cần phản ứng thường tạo ra nhiều thao tác điều tra không cần thiết.

## 4. Quy trình triage: ổn định trước, giải thích có bằng chứng

### Bước 1: Xác nhận cảnh báo và lập phạm vi ảnh hưởng

Ack cảnh báo để đội ngũ biết đã có người tiếp nhận. Ack chỉ xác nhận quyền sở hữu xử lý; nó không có nghĩa sự cố đã được khắc phục.

Kiểm tra metric nguồn, dashboard và một mẫu log hoặc trace. Xác định thời điểm bắt đầu, vùng bị ảnh hưởng, nhóm người dùng, luồng nghiệp vụ và dependency liên quan. So sánh với baseline cùng khung giờ nếu có. Ghi rõ điều đã biết, điều chưa biết và giả thuyết ban đầu; tránh biến giả thuyết thành kết luận trong thông báo sự cố.

### Bước 2: Chọn hành động giảm tác động có phạm vi nhỏ

Ưu tiên biện pháp đã được runbook hoặc diễn tập xác nhận. Chọn thay đổi nhỏ nhất có khả năng giảm tác động, xác định trước chỉ số sẽ dùng để đánh giá và điều kiện phải dừng hoặc quay lui.

Ví dụ, rollback một release có tương quan thời gian rõ ràng và có quy trình rollback an toàn thường dễ đánh giá hơn việc đồng thời thay đổi cấu hình database, tăng số worker và chỉnh retry. Khi thay đổi nhiều thứ cùng lúc, đội trực khó biết điều gì thực sự cải thiện tình hình và khó quay lại trạng thái ổn định.

Trước khi thực hiện, xem xét các rủi ro đặc thù:

- Rollback có tương thích với schema hoặc dữ liệu đã được migration không?
- Failover có đủ dữ liệu mới nhất và đủ capacity không?
- Tăng worker có làm database hoặc dependency quá tải hơn không?
- Retry có giới hạn, có backoff và có tránh khuếch đại lưu lượng không?
- Tắt tính năng có làm gián đoạn một luồng nghiệp vụ khác không?

Nếu biện pháp có thể gây mất dữ liệu, làm gián đoạn diện rộng hoặc vượt quyền của người trực, hãy chuyển cấp và dùng biện pháp containment ít rủi ro hơn trong lúc chờ quyết định.

### Bước 3: Đo kết quả ngay sau hành động

Đối chiếu trước và sau thay đổi trên cùng tập chỉ số: tỷ lệ thành công, error rate, latency, queue age, số người dùng bị ảnh hưởng và burn rate. Kiểm tra cả tín hiệu của dependency để bảo đảm sự cố không chỉ chuyển từ một thành phần sang thành phần khác.

Không kết luận đã khôi phục chỉ vì alert tự hết firing. Hãy xác nhận luồng nghiệp vụ thực sự hoạt động, các chỉ số quan trọng trở lại mức chấp nhận được và không xuất hiện tác động phụ. Theo dõi đủ lâu để phát hiện lỗi tái diễn. Nếu tình hình xấu đi, dừng thao tác tiếp theo, quay lui theo kế hoạch hoặc chuyển cấp.

### Bước 4: Điều tra song song hoặc sau khi ổn định

Khi có đủ người, phân công rõ vai trò:

| Vai trò | Trách nhiệm chính |
|---|---|
| Incident commander hoặc người điều phối | Giữ bức tranh tổng thể, xác định ưu tiên, phân công và cập nhật trạng thái |
| Người phụ trách mitigation | Thực hiện một thay đổi có kiểm soát và đo tác động |
| Người điều tra | Dựng timeline, kiểm tra metric/log/trace, xác minh giả thuyết |
| Người liên lạc | Cập nhật cho nhóm liên quan và người dùng theo quy trình thông tin sự cố |

Với đội nhỏ, một người có thể kiêm nhiệm, nhưng cần nói rõ lúc nào họ đang thực hiện thay đổi và lúc nào đang điều tra. Tránh để nhiều người cùng thay đổi production mà không biết thay đổi của nhau.

Điều tra nên bắt đầu bằng timeline: thời điểm tín hiệu đầu tiên thay đổi, release hoặc cấu hình gần nhất, lúc tác động tới người dùng xuất hiện, các thao tác mitigation và kết quả sau mỗi thao tác. Sau đó kiểm tra giả thuyết theo thứ tự có khả năng giải thích triệu chứng và có thể kiểm chứng bằng dữ liệu.

### Bước 5: Xác nhận phục hồi, kết thúc sự cố và theo dõi phần việc còn lại

Khi các chỉ số và hành trình người dùng ổn định, ghi lại thời điểm phục hồi, biện pháp đã áp dụng, tác động còn tồn tại và các giả thuyết chưa được kiểm chứng. Có thể kết thúc trạng thái incident theo quy trình của tổ chức, nhưng không nên bỏ quên phần investigation hoặc hành động phòng ngừa. Nếu chưa biết nguyên nhân, tạo đầu việc có người phụ trách và thời hạn để tiếp tục.

## 5. Điều tra nguyên nhân mà không làm mất bằng chứng

Một cuộc điều tra tốt không bắt đầu bằng việc đoán tên thành phần có lỗi. Nó bắt đầu bằng một câu hỏi có thể kiểm tra, ví dụ: “Tại sao tỷ lệ timeout của checkout tăng sau 10:05 trong vùng A, trong khi vùng B vẫn bình thường?”

Các nguồn bằng chứng thường hữu ích:

- **Metrics:** cho biết xu hướng, thời điểm và phạm vi thay đổi.
- **Logs:** cung cấp thông tin về lỗi cụ thể, mã phản hồi, request ID và ngữ cảnh xử lý.
- **Traces:** cho thấy request đi qua những service nào và thời gian bị tiêu tốn ở đâu.
- **Deployment/configuration history:** giúp xác định thay đổi gần thời điểm sự cố.
- **Dependency telemetry:** giúp phân biệt lỗi tại service đang trực với lỗi truyền từ upstream hoặc downstream.
- **Business telemetry:** xác nhận lỗi kỹ thuật có thực sự làm hỏng hành trình người dùng hay không.

Với mỗi giả thuyết, ghi ba phần: bằng chứng ủng hộ, bằng chứng phản bác và phép kiểm tra tiếp theo. Ví dụ:

| Giả thuyết | Bằng chứng cần tìm | Điều có thể bác bỏ giả thuyết |
|---|---|---|
| Release mới gây lỗi | Lỗi bắt đầu sau release; trace hoặc log lỗi tập trung ở phiên bản mới | Phiên bản cũ và mới có tỷ lệ lỗi như nhau trong cùng điều kiện |
| Database quá tải | Connection wait, lock, query latency hoặc saturation tăng cùng thời điểm | Database vẫn khỏe và thời gian lỗi nằm ở dependency khác |
| Nhà cung cấp bên ngoài timeout | Trace cho thấy thời gian chờ tập trung ở lời gọi bên ngoài; lỗi tương quan theo vùng hoặc endpoint | Lời gọi bên ngoài phản hồi bình thường trong các request lỗi |
| Retry khuếch đại tải | Số lần gọi trên mỗi request tăng; lưu lượng retry tăng sau lỗi đầu tiên | Retry rate ổn định và không làm tăng tổng tải |

Không cần giữ người dùng tiếp tục chịu ảnh hưởng chỉ để thu thập thêm bằng chứng. Nếu cần mitigation ngay, hãy ghi lại trạng thái quan sát được trước khi thay đổi trong phạm vi an toàn và lưu timeline. Nếu thao tác làm mất dữ liệu tạm thời hoặc thay đổi trạng thái hệ thống, ghi rõ điều đó để người điều tra hiểu giới hạn của bằng chứng sau thay đổi.

Phân biệt ba cấp độ kết luận:

1. **Triệu chứng:** điều hệ thống đang thể hiện, chẳng hạn tỷ lệ HTTP 5xx tăng.
2. **Nguyên nhân trực tiếp:** cơ chế gần nhất tạo ra triệu chứng, chẳng hạn connection pool cạn do request chờ một dependency quá lâu.
3. **Nguyên nhân gốc hoặc điều kiện nền:** lý do khiến cơ chế đó xuất hiện và không được ngăn chặn, chẳng hạn timeout không phù hợp, retry không giới hạn và thiếu cảnh báo theo saturation.

Một báo cáo sự cố có thể có nhiều yếu tố góp phần. Tránh quy kết lỗi cho một cá nhân; tập trung vào điều kiện kỹ thuật, quy trình và cơ chế phòng vệ đã cho phép sự cố xảy ra hoặc kéo dài.

## 6. Ví dụ thực tế: checkout lỗi sau một lần phát hành

Giả sử sau một release, cảnh báo cho biết tỷ lệ giao dịch checkout thất bại tăng từ mức nền thấp lên 8% trong vài phút. p99 latency tăng, burn rate của SLO thanh toán vượt ngưỡng page và trace cho thấy nhiều request chờ ở một lời gọi tới payment adapter.

**Quyết định giảm tác động:** người trực xác nhận lỗi tập trung ở phiên bản mới và runbook đã xác nhận rollback tương thích với schema hiện tại. Người phụ trách mitigation rollback phiên bản đó, ghi lại thời điểm bắt đầu và theo dõi tỷ lệ giao dịch thành công, latency, lỗi adapter cùng burn rate. Nếu rollback làm giảm lỗi nhưng không đưa chỉ số về bình thường, đội tiếp tục containment theo runbook và chuyển cấp cho chủ sở hữu payment adapter.

**Điều tra song song:** người điều tra so sánh trace của phiên bản cũ và mới, kiểm tra thay đổi trong adapter, timeout và retry. Họ phát hiện phiên bản mới gọi thêm một endpoint xác thực có latency cao; timeout quá dài khiến request giữ connection, còn retry làm số lời gọi tăng. Kết luận này cần được xác nhận bằng cấu hình, trace và phép thử có kiểm soát, không chỉ bằng tương quan thời gian.

**Xác minh phục hồi:** sau rollback, tỷ lệ giao dịch thành công và p99 trở về gần baseline; burn rate giảm. Đội vẫn theo dõi một khoảng thời gian phù hợp và kiểm tra không có backlog hoặc giao dịch ở trạng thái không xác định. Incident được đánh dấu phục hồi khi tiêu chí người dùng và SLO đạt yêu cầu; điều tra tiếp tục để sửa timeout, giới hạn retry, bổ sung test và cải thiện cảnh báo.

Trong ví dụ này, rollback là mitigation; tìm ra lời gọi mới cùng chính sách timeout/retry là investigation. Hai công việc có thể diễn ra đồng thời, nhưng kết quả của chúng được đánh giá bằng tiêu chí khác nhau.

## 7. Ví dụ thực tế: hàng đợi tăng nhưng chưa có lỗi giao dịch

Một cảnh báo cho biết tuổi của message cũ nhất trong hàng đợi tăng liên tục. API tiếp nhận vẫn thành công và chưa có bằng chứng giao dịch người dùng bị mất, nhưng một số tác vụ nền có thời hạn hoàn thành.

Trước tiên, người trực xác định loại tác vụ trong hàng đợi, SLA xử lý, tốc độ enqueue/dequeue và năng lực của database. Nếu worker thiếu nhưng database còn dư capacity, tăng worker theo từng bước có thể giảm backlog. Nếu database đã bão hòa, tăng worker có thể làm tình trạng nặng hơn; giới hạn producer hoặc tạm dừng tác vụ không thiết yếu có thể là biện pháp giảm tác động an toàn hơn.

Trong khi đó, người điều tra kiểm tra thời điểm backlog bắt đầu tăng, thay đổi lưu lượng, thời gian xử lý từng loại message, lỗi dependency và tỷ lệ retry. Sau mỗi thay đổi, theo dõi tuổi message cũ nhất, throughput, lỗi xử lý và tải database. Mục tiêu mitigation là giữ tác vụ trong SLA và tránh làm quá tải dependency; mục tiêu investigation là giải thích vì sao năng lực xử lý không còn đáp ứng lưu lượng.

## 8. Grouping, inhibition và routing hỗ trợ triage như thế nào?

Khi một dependency gặp lỗi, nhiều cảnh báo con có thể cùng firing. Grouping giúp gom các alert liên quan thành một thông báo có ngữ cảnh, giảm việc người trực phải xử lý từng triệu chứng như những sự cố độc lập. Nên nhóm theo các nhãn phản ánh cùng một sự cố, chẳng hạn service, cluster hoặc alert group; tránh gom quá rộng khiến các ảnh hưởng độc lập bị che khuất.

Inhibition có thể tạm ức chế cảnh báo cấp thấp khi một cảnh báo cấp cao hơn đã giải thích cùng sự cố. Ví dụ, khi mất kết nối tới database chính đã được xác nhận, cảnh báo nhiều API downstream không kết nối được có thể được ức chế để tránh tạo hàng loạt page trùng lặp. Tuy nhiên, không được ức chế tín hiệu trực tiếp về ảnh hưởng người dùng nếu tín hiệu đó vẫn cần thiết để đánh giá phạm vi và mức độ nghiêm trọng. Cần ghi rõ quan hệ inhibition, điều kiện áp dụng và cách người trực xem được các alert bị ức chế.

Routing phải đưa cảnh báo tới đội sở hữu thành phần hoặc hành trình bị ảnh hưởng, kèm đường escalation khi không có phản hồi. Cảnh báo có tác động người dùng lớn và đang diễn ra thường cần page; bất thường chưa ảnh hưởng người dùng có thể tạo ticket hoặc thông báo theo chính sách của tổ chức. Việc phân loại phải dựa trên mức độ ảnh hưởng và SLO, không chỉ dựa vào tên metric.

## 9. Runbook phải tách rõ phần giảm tác động và phần điều tra

Runbook nên được viết để người trực có thể thực hiện dưới áp lực thời gian. Mỗi hành động cần có điều kiện áp dụng, thao tác, kết quả mong đợi, rủi ro, điều kiện dừng và cách quay lui. Phần điều tra cần nêu dashboard, truy vấn, log/trace cần xem và các giả thuyết thường gặp.

Một cấu trúc runbook thực dụng:

1. **Triệu chứng và phạm vi:** alert nào kích hoạt, service/luồng nghiệp vụ nào liên quan, mức SLO hoặc tác động nào cần kiểm tra.
2. **Xác nhận:** dashboard, truy vấn và phép thử người dùng để xác minh alert.
3. **Mitigation an toàn:** các lựa chọn đã kiểm chứng, điều kiện áp dụng, thứ tự ưu tiên, người cần phê duyệt và cách quay lui.
4. **Kiểm tra sau hành động:** metric nào phải cải thiện, theo dõi trong bao lâu và điều kiện nào được xem là phục hồi.
5. **Investigation:** log, trace, thay đổi gần đây, dependency và giả thuyết cần kiểm tra.
6. **Escalation và liên lạc:** đội sở hữu, người điều phối, kênh cập nhật và điều kiện chuyển cấp.
7. **Kết thúc:** thông tin cần ghi vào timeline, việc cần làm sau sự cố và người chịu trách nhiệm.

Ví dụ một đoạn runbook rút gọn:

```text
Alert: CheckoutHighErrorRate

Xác nhận:
- Kiểm tra tỷ lệ checkout thành công theo vùng và phiên bản.
- So sánh p95/p99, HTTP 5xx và burn rate với baseline.
- Kiểm tra trace để xác định thời gian lỗi tập trung ở service nào.

Giảm tác động:
- Nếu lỗi chỉ xuất hiện ở release mới và rollback đã được xác nhận an toàn,
  thực hiện rollback theo quy trình phát hành.
- Nếu lỗi tập trung ở dependency, dùng circuit breaker hoặc phương án dự phòng
  đã được kiểm thử; không tự tăng retry.
- Sau mỗi thay đổi, kiểm tra giao dịch thành công, latency và burn rate.
- Dừng và chuyển cấp nếu lỗi tăng, dữ liệu có nguy cơ không nhất quán
  hoặc chỉ số dependency xấu đi.

Điều tra:
- Ghi timeline và release/configuration gần nhất.
- So sánh trace của request thành công và thất bại.
- Kiểm tra timeout, retry, connection pool và dependency telemetry.
- Ghi giả thuyết, bằng chứng ủng hộ/phản bác và chủ sở hữu follow-up.
```

Runbook cần được kiểm thử định kỳ. Một đường dẫn tồn tại nhưng không mở được, một lệnh đã lỗi thời hoặc một bước rollback chưa từng diễn tập đều làm giảm khả năng hành động của cảnh báo. Hãy kiểm tra toàn bộ đường truyền: rule phát hiện, grouping/inhibition, routing, kênh thông báo, quyền truy cập, runbook và khả năng xác nhận kết quả.

## 10. Những sai lầm thường gặp

- **Điều tra quá lâu khi tác động vẫn tăng:** đội ngũ cố tìm nguyên nhân gốc trước khi thử một mitigation an toàn đã biết. Hãy đặt thời hạn ngắn cho bước xác minh ban đầu và ưu tiên giảm tác động khi người dùng đang bị ảnh hưởng nghiêm trọng.
- **Coi thao tác kỹ thuật là kết quả:** restart pod hoặc rollback xong không đồng nghĩa dịch vụ đã phục hồi. Đo lại chỉ số người dùng và SLO.
- **Đồng nhất triệu chứng với nguyên nhân:** CPU cao, queue lag hay HTTP 5xx là dấu hiệu cần giải thích, không tự động là nguyên nhân gốc.
- **Thay đổi quá nhiều thứ cùng lúc:** nhiều thay đổi làm khó xác định tác động và tăng rủi ro. Thực hiện từng thay đổi có kiểm soát, trừ khi runbook đã định nghĩa một chuỗi hành động phối hợp.
- **Retry vô hạn hoặc tăng tải mù quáng:** có thể khuếch đại sự cố ở dependency. Kiểm tra backoff, giới hạn retry và capacity trước khi tăng concurrency.
- **Ack hoặc silence bị hiểu là xử lý xong:** ack chỉ xác nhận người tiếp nhận; silence chỉ điều chỉnh thông báo. Cả hai không chứng minh tác động đã giảm.
- **Ẩn cảnh báo người dùng bằng inhibition quá rộng:** giảm nhiễu không được làm mất tín hiệu cần thiết để nhận biết phạm vi ảnh hưởng.
- **Không tiếp tục điều tra sau phục hồi:** mitigation có thể che triệu chứng tạm thời. Ghi follow-up có chủ sở hữu để xử lý nguyên nhân và cải thiện khả năng phát hiện.

## 11. Checklist cho người trực

### Trước khi hành động

- [ ] Tôi đã xác nhận alert từ metric nguồn hoặc phép thử phù hợp.
- [ ] Tôi biết service, luồng nghiệp vụ, nhóm người dùng và vùng bị ảnh hưởng.
- [ ] Tôi đã xem xu hướng, SLO/error budget và tốc độ thay đổi của tác động.
- [ ] Tôi biết biện pháp dự kiến, rủi ro, điều kiện dừng và cách quay lui.
- [ ] Đã phân công người thực hiện mitigation và người điều tra nếu nguồn lực cho phép.

### Sau khi hành động

- [ ] Các chỉ số người dùng và SLO cải thiện theo tiêu chí đã đặt.
- [ ] Không có dependency hoặc luồng nghiệp vụ khác xấu đi.
- [ ] Đã theo dõi đủ lâu và kiểm tra khả năng tái diễn.
- [ ] Timeline ghi lại thay đổi, thời điểm, người thực hiện và kết quả.
- [ ] Các giả thuyết chưa được xác minh có chủ sở hữu và bước tiếp theo.

### Khi kết thúc sự cố

- [ ] Trạng thái phục hồi được xác nhận bằng số liệu và hành trình người dùng.
- [ ] Kết luận phân biệt rõ triệu chứng, nguyên nhân trực tiếp và yếu tố nền.
- [ ] Alert, grouping, inhibition, routing hoặc runbook cần cải thiện đã được ghi thành việc cụ thể.
- [ ] Các hành động phòng ngừa có người phụ trách và thời hạn.

## 12. Tự kiểm tra cách ra quyết định

**Tình huống A:** tỷ lệ lỗi thanh toán tăng nhanh, burn rate vượt ngưỡng page, một release vừa triển khai và rollback đã được xác nhận an toàn. Hành động ưu tiên là gì?

Trả lời mong đợi: xác nhận phạm vi và tác động, sau đó thực hiện rollback theo runbook trong khi một người khác kiểm tra trace và thay đổi liên quan nếu có đủ nhân lực. Không trì hoãn mitigation chỉ để hoàn tất phân tích nguyên nhân.

**Tình huống B:** queue age tăng nhưng giao dịch người dùng vẫn thành công; database đang gần saturation. Có nên tăng mạnh số worker ngay không?

Trả lời mong đợi: chưa. Cần xác định loại tác vụ, SLA và capacity của dependency. Tăng worker có thể làm database quá tải hơn. Có thể giới hạn producer hoặc tạm dừng tác vụ không thiết yếu, đồng thời điều tra thời gian xử lý, retry và nguyên nhân backlog.

**Tình huống C:** alert đã hết firing sau khi restart service, nhưng tỷ lệ giao dịch thành công chưa phục hồi. Có thể đóng incident không?

Trả lời mong đợi: không. Alert hết firing chỉ nói điều kiện rule hiện không còn đúng. Cần xác minh hành trình người dùng, SLO và các chỉ số liên quan; nếu tác động còn tồn tại, tiếp tục triage hoặc chuyển cấp.

## Kết luận

Mitigation trả lời câu hỏi “làm sao giảm tác động ngay lúc này”; investigation trả lời “vì sao sự cố xảy ra và điều gì cần thay đổi để tránh lặp lại”. Người trực giỏi nhận biết lúc nào phải ưu tiên khôi phục, chọn hành động có phạm vi và đường quay lui rõ ràng, đo kết quả bằng tín hiệu người dùng và SLO, rồi tiếp tục điều tra dựa trên bằng chứng. Cảnh báo, routing và runbook có chất lượng phải giúp đội ngũ thực hiện được cả hai mục tiêu đó.
