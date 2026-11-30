# Đọc trạng thái Agent và danh sách check đang chạy

Dịch vụ Datadog Agent đang chạy nhưng dashboard không có số liệu mới. Một integration xuất hiện trong cấu hình nhưng không thấy trong danh sách check. Một check có hàng nghìn lần chạy thành công trước đây nhưng đang lỗi ở lần gần nhất. Để xử lý các tình huống này, cần đọc trạng thái theo từng lớp thay vì chỉ tìm chữ “running”.

Bài học hướng dẫn cách sử dụng thông tin trạng thái Agent, xác định check và instance liên quan, phân biệt lỗi thu thập với lỗi chuyển tiếp và kiểm tra kết quả tại Datadog. Đây là bước nền tảng trước khi dựa vào metrics, logs, APM traces, dashboard và cảnh báo để điều tra hệ thống.

Các đoạn output trong bài là bản rút gọn phục vụ học tập, không phải cam kết định dạng của mọi phiên bản. Tên section và trường có thể khác theo hệ điều hành, phiên bản Agent và tính năng được bật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trạng thái tiến trình, trạng thái check và trạng thái dữ liệu đầu cuối.
- Lấy thông tin trạng thái từ đúng host, container hoặc pod.
- Đọc danh sách check theo từng instance.
- Diễn giải thời gian thực thi, lần thành công gần nhất, số lần chạy và lượng dữ liệu.
- Phân biệt lỗi check với service check mà integration phát ra.
- Chọn bước kiểm tra tiếp theo dựa trên bằng chứng.
- Chia sẻ kết quả chẩn đoán mà không làm lộ secret.

Bạn nên hiểu Agent thu thập dữ liệu từ nguồn rồi chuyển tiếp tới Datadog. Không cần kết nối một hệ thống production để hoàn thành bài tập.

## 2. Ba câu hỏi khác nhau về “Agent có hoạt động không?”

| Lớp kiểm tra | Câu hỏi | Bằng chứng phù hợp | Chưa chứng minh được |
| --- | --- | --- | --- |
| Tiến trình | Service hoặc container có đang chạy không? | Trạng thái tiến trình, thời gian khởi động | Check cần dùng có thành công không |
| Thu thập | Check hoặc pipeline có nhận được dữ liệu không? | Trạng thái instance, lần chạy mới nhất, lỗi và dữ liệu thu được | Dữ liệu đã tới organization đích chưa |
| Đầu cuối | Người dùng có thể tìm dữ liệu đúng nguồn và thời gian không? | Dữ liệu mới tại Datadog với ngữ cảnh đúng | Toàn bộ các luồng khác đều khỏe |

Một Agent có thể vẫn chạy trong khi integration không xác thực được với cơ sở dữ liệu. Một check có thể thu thập thành công nhưng pipeline gửi bị lỗi mạng. Một pipeline có thể gửi được nhưng người xem đang ở sai organization hoặc lọc nhầm môi trường.

Hãy ghi rõ lớp đang kiểm tra để tránh kết luận rộng hơn bằng chứng.

## 3. Check là gì và instance là gì?

### Check

Check là tác vụ thu thập hoặc kiểm tra một nguồn theo integration và cấu hình tương ứng. Nó có thể đọc dữ liệu hệ điều hành, kết nối dịch vụ hoặc truy vấn một endpoint.

Nhiều check được lập lịch chạy theo chu kỳ. Vì vậy, tiêu đề “Running Checks” trong thông tin trạng thái thường nên được hiểu trong ngữ cảnh các check được Collector vận hành, không có nghĩa mọi check đều đang thực thi đồng thời tại đúng thời điểm bạn đọc output.

### Instance của check

Một integration có thể được cấu hình cho nhiều nguồn. Mỗi cấu hình nguồn tương ứng có thể tạo một instance riêng.

```text
Integration: cơ sở dữ liệu
├─ Instance A: nguồn đọc dữ liệu
└─ Instance B: nguồn xử lý giao dịch
```

Instance A thành công không chứng minh instance B thành công. Khi điều tra, cần nhận diện đúng instance và các tag hoặc thông tin nguồn liên quan.

Không chỉ dựa vào tên integration ở cấp ngoài. Mở từng instance cần thiết và kiểm tra thời gian cùng lỗi gần nhất.

### Ba loại “check” dễ nhầm

| Khái niệm | Ý nghĩa |
| --- | --- |
| Integration check đang được Agent thực thi | Tác vụ thu thập hoặc kiểm tra nguồn |
| Service check do integration phát ra | Một loại dữ liệu trạng thái, chẳng hạn nguồn có thể kết nối hay không |
| Monitor trong Datadog | Cơ chế đánh giá điều kiện để phát hiện trạng thái cần chú ý |

Một integration có thể thực thi bình thường và phát service check ở trạng thái không tốt vì nguồn có vấn đề. Điều này khác với check bị lỗi thực thi, chẳng hạn không đọc được cấu hình hoặc gặp exception khi thu thập.

## 4. Lấy trạng thái từ đúng Agent

Trước khi chạy lệnh, xác định Agent nào phụ trách nguồn dữ liệu đang điều tra:

```text
Host / node:
Container / pod nếu có:
Vai trò Agent:
Nguồn hoặc dịch vụ cần thu thập:
Organization và site đích:
Khoảng thời gian cần kiểm tra:
```

Nếu có nhiều node, xem một Agent bất kỳ chưa đủ. Nguồn cần kiểm tra có thể nằm ở node khác hoặc được giao cho runner khác trong mô hình phân phối check.

### Ví dụ trên Linux

Với triển khai phù hợp, có thể sử dụng:

```bash
sudo datadog-agent status
sudo datadog-agent configcheck
```

`status` cung cấp thông tin trạng thái. `configcheck` hỗ trợ xem các cấu hình integration mà Agent nhận diện. Hai lệnh trả lời hai câu hỏi khác nhau: Agent biết cấu hình nào và việc thực thi thực tế đang ra sao.

Nếu Agent được quản lý bởi systemd, trạng thái service có thể xem bằng:

```bash
sudo systemctl status datadog-agent
```

Lệnh service không thay thế thông tin trạng thái check.

### Ví dụ trên Windows

Một đường dẫn cài đặt thường gặp có thể được gọi trong PowerShell như sau:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" status
```

Cần dùng đúng đường dẫn và quyền của máy đang kiểm tra. Không kết luận Agent dừng chỉ vì một lệnh dùng sai đường dẫn hoặc không đủ quyền giao tiếp với Agent.

### Ví dụ trong container

```bash
docker exec <ten-container-agent> agent status
```

Ví dụ với pod Kubernetes:

```bash
kubectl exec -n <namespace> <ten-pod-agent> -c agent -- agent status
```

Các giá trị trong dấu `<...>` phải được thay bằng đối tượng thực tế. Tên container, cách gọi executable và quyền thực thi phụ thuộc triển khai.

Khi pod có nhiều container, chọn đúng container Agent cần xem. Trạng thái của một thành phần phụ không tự đại diện cho toàn bộ các thành phần trong pod.

## 5. Đọc phần tổng quan trước khi mở từng check

Các thông tin tổng quan giúp xác định bạn có đang đọc đúng tiến trình và đúng mốc thời gian:

- Phiên bản Agent và nền tảng.
- Host hoặc ngữ cảnh định danh.
- Thời gian Agent khởi động và thời gian lấy trạng thái.
- Site hoặc thông tin đích được thể hiện theo phiên bản.
- Trạng thái các thành phần và pipeline liên quan.

### Vì sao thời gian khởi động quan trọng?

Nhiều bộ đếm được tích lũy từ khi thành phần khởi động. Một Agent vừa restart có thể có ít lần chạy và ít mẫu dữ liệu dù trước đó đã vận hành nhiều ngày.

Không so sánh trực tiếp hai tổng số tích lũy nếu các tiến trình có thời gian chạy khác nhau. Khi cần đánh giá thay đổi, dùng khoảng thời gian và ngữ cảnh thích hợp.

### Vì sao đúng host chưa đủ?

Một host có thể chạy nhiều workload hoặc nhiều thành phần Agent trong các phạm vi khác nhau. Trong môi trường container, tên host hiển thị và nơi thực sự thu thập cần được hiểu theo cấu hình triển khai.

Nếu dữ liệu thiếu ở một nguồn, hãy đối chiếu nguồn đó với instance và Agent phụ trách, thay vì chỉ nhìn tên host có vẻ đúng.

## 6. Đọc một instance trong danh sách check

Đây là excerpt mô phỏng để minh họa cách đọc:

```text
Collector
=========
  Running Checks
  ==============
    example_database
      Instance ID: example_database:reader
      Total Runs: 120
      Last Execution Date: 2026-02-10 10:16:00 UTC
      Last Successful Execution Date: 2026-02-10 10:16:00 UTC
      Metric Samples: Last Run: 24
      Service Checks: Last Run: 1
```

Không cần ghi nhớ tên trường theo đúng từng ký tự. Cần trả lời các câu hỏi sau.

### Instance nào đang được mô tả?

Kiểm tra instance ID và ngữ cảnh nguồn. Một tên rút gọn hoặc ID có thể không dễ đọc; dùng cấu hình liên quan để đối chiếu mà không làm lộ thông tin xác thực.

### Check đã chạy lần nào chưa?

Tổng số lần chạy giúp phân biệt một instance đã được thực thi với một cấu hình mới chỉ được nhận diện. Tuy nhiên, tổng số lớn chỉ phản ánh lịch sử từ phạm vi bộ đếm, không khẳng định lần gần nhất thành công.

### Lần thực thi gần nhất có mới không?

So sánh thời gian thực thi với thời điểm lấy trạng thái và chu kỳ dự kiến. Một check chạy mỗi chu kỳ dài không nên bị đánh giá giống check có chu kỳ ngắn.

Nếu Agent vừa khởi động hoặc nguồn được phát hiện động, có thể cần thời gian để check được lập lịch. Không đưa ra một ngưỡng “chờ tối đa” chung cho mọi integration.

### Lần thành công gần nhất có theo kịp lần thực thi không?

Nếu hai mốc gần nhau và không có lỗi liên quan, đó là dấu hiệu tốt cho việc thực thi. Nếu lần thực thi vẫn mới nhưng lần thành công đã cũ, check có thể đang tiếp tục chạy và lỗi.

### Lần chạy gần nhất tạo loại dữ liệu nào?

Metric samples, service checks và các dữ liệu khác cần được hiểu theo thiết kế integration. Một check có thể phát trạng thái mà không phát metric trong một tình huống hợp lệ.

Không coi `Last Run: 0` ở một bộ đếm là lỗi trong mọi trường hợp. Cần biết loại dữ liệu kỳ vọng, trạng thái nguồn và điều kiện cấu hình.

## 7. Nhận diện lỗi hiện tại trong lịch sử có nhiều lần thành công

Excerpt mô phỏng thứ hai:

```text
example_database
  Instance ID: example_database:writer
  Total Runs: 2400
  Last Execution Date: 2026-02-10 10:16:00 UTC
  Last Successful Execution Date: 2026-02-10 10:05:00 UTC
  Error: authentication failed
```

Có thể rút ra:

- Check vẫn được thực thi tới thời điểm gần nhất.
- Lần thành công gần nhất đã cũ hơn lần thực thi hiện tại.
- Có lỗi xác thực cần kiểm tra ở nguồn mà instance này kết nối tới.

Chưa thể kết luận:

- API key Datadog chắc chắn sai.
- Toàn bộ integration trên mọi instance đều lỗi.
- Dịch vụ cơ sở dữ liệu đã ngừng hoạt động.
- Dữ liệu trước đó đã bị mất.

Thông báo xác thực có thể liên quan tài khoản dùng để kết nối nguồn, không phải thông tin xác thực gửi dữ liệu tới Datadog. Cần xác định chặng đang lỗi trước khi đổi secret.

### Đọc warnings theo tác động

Warning có thể cho biết cấu hình chưa tối ưu, một điều kiện bị bỏ qua hoặc một giới hạn có thể ảnh hưởng kết quả. Không bỏ qua warning chỉ vì không thấy error; cũng không coi mọi warning là sự cố nghiêm trọng.

Đặt câu hỏi: warning có làm mất dữ liệu cần dùng, thay đổi phạm vi thu thập hay ảnh hưởng việc diễn giải không? Quyết định tiếp theo dựa trên tác động đó.

## 8. Dùng configcheck để phân biệt chưa nhận cấu hình và lỗi thực thi

Một integration không xuất hiện trong trạng thái có thể chưa được Agent nhận diện hoặc chưa được thực thi. `configcheck` hỗ trợ tìm hiểu Agent đang biết cấu hình nào.

Trình tự kiểm tra:

1. Xác nhận đúng Agent và đúng nguồn.
2. Kiểm tra cấu hình integration có được nhận diện không.
3. Nếu có, xác định instance tương ứng và trạng thái thực thi.
4. Nếu không, kiểm tra nguồn cấu hình, cú pháp, vị trí hoặc cơ chế discovery.
5. Kiểm tra thông báo lỗi tải cấu hình nếu có.

### Cấu hình có thể đến từ nhiều nơi

Tùy triển khai, cấu hình có thể đến từ file, annotation, label, template hoặc cơ chế quản lý khác. Việc một file tồn tại trên host không chứng minh Agent trong container đã được cung cấp file đó.

Tương tự, một template được khai báo không có nghĩa điều kiện discovery đã khớp nguồn. Nếu integration được phân phối sang runner khác, cần kiểm tra nơi thực thi thực tế.

### Cấu hình được nhận diện chưa chứng minh nguồn truy cập được

Một instance có thể tải cấu hình thành công nhưng lỗi DNS, kết nối, quyền hoặc xác thực khi chạy. Đây là lúc chuyển từ kiểm tra cấu hình sang kiểm tra đường truy cập của chính tiến trình Agent.

Không chỉ thử từ máy cá nhân của người vận hành rồi kết luận Agent phải kết nối được. Hai môi trường có thể khác mạng, proxy, tài khoản và DNS.

## 9. Chạy một check thủ công khi cần khoanh vùng

Một số triển khai cho phép gọi check để xem kết quả thu thập trực tiếp:

```bash
sudo datadog-agent check <ten-integration>
```

Đây là ví dụ cú pháp; cần chọn tên check thực tế được phiên bản và integration hỗ trợ.

Khác với việc chỉ xem trạng thái, lệnh này thực thi hoạt động thu thập của check. Nó có thể kết nối nguồn, thực hiện truy vấn hoặc tạo thêm tải theo thiết kế integration. Chỉ dùng khi có phạm vi kiểm tra phù hợp và không lặp liên tục thiếu mục đích.

### Check thủ công có thể giúp gì?

- Hiện lỗi khi truy cập nguồn.
- Xem loại dữ liệu check có thể tạo.
- Kiểm tra một giả thuyết sau thay đổi cấu hình.

### Chưa chứng minh điều gì?

- Tiến trình Agent được quản lý đang đọc cùng nguồn cấu hình hoặc môi trường.
- Lịch chạy định kỳ đã hoạt động.
- Forwarder đang gửi dữ liệu thành công.
- Dữ liệu đã xuất hiện ở đúng organization.

Sau kiểm tra thủ công, quay lại trạng thái của Agent đang vận hành và xác nhận kết quả đầu cuối.

## 10. Đọc phần chuyển tiếp riêng với phần thu thập

Sau khi check thành công, kiểm tra pipeline gửi dữ liệu. Tùy phiên bản và thành phần, thông tin có thể gồm giao dịch gửi, lỗi, retry, hàng đợi hoặc các trạng thái liên quan.

Không cần tìm một bộ đếm cố định cho mọi triển khai. Cần xác định:

- Có lỗi chuyển tiếp đang tiếp diễn không?
- Lỗi thuộc loại kết nối, xác thực, endpoint hay xử lý dữ liệu?
- Retry hoặc dữ liệu chờ có tăng theo thời gian không?
- Có dữ liệu mới thực sự tới Datadog không?

Một số retry trong quá khứ không tự chứng minh hệ thống đang lỗi. Tổng số gửi thành công trong quá khứ cũng không chứng minh hiện tại không lỗi. Đọc các bộ đếm cùng thời gian, lần lỗi gần nhất và dữ liệu mới.

### Check thành công nhưng không thấy metric

Kiểm tra lần lượt:

```text
Check có tạo metric mong đợi?
        ↓
Metric có tên và tag nào?
        ↓
Pipeline gửi có hoạt động?
        ↓
Site và organization có đúng?
        ↓
Người xem có quyền, thời gian và bộ lọc đúng?
```

Một số tích hợp có điều kiện để phát một metric cụ thể. Không tìm được một tên metric chưa đủ để kết luận toàn bộ check không chạy.

## 11. Logs và traces có trạng thái riêng

Danh sách integration check không phải danh sách đầy đủ mọi pipeline dữ liệu của Agent.

- Logs cần được kiểm tra nguồn, quyền đọc hoặc cơ chế nhận, xử lý và chuyển tiếp.
- Traces cần instrumentation, đường ứng dụng tới bộ thu nhận và luồng chuyển tiếp APM.
- Dữ liệu tiến trình hoặc tính năng dùng system-probe cần kiểm tra các thành phần liên quan.

Một check CPU thành công không xác nhận Trace Agent đang nhận spans. Không thấy một integration check tên “ứng dụng của tôi” cũng chưa chứng minh APM của ứng dụng không hoạt động; hai luồng có mô hình khác nhau.

Khi đọc status, xác định section hoặc công cụ chẩn đoán phù hợp với loại dữ liệu bị thiếu, thay vì áp dụng một kết luận cho toàn bộ Agent.

## 12. Tình huống: một integration có hai instance

Giả sử integration cơ sở dữ liệu có hai instance:

| Instance | Thực thi gần nhất | Thành công gần nhất | Tình trạng minh họa |
| --- | --- | --- | --- |
| `reader` | 10:16 UTC | 10:16 UTC | Có dữ liệu mới |
| `writer` | 10:16 UTC | 10:05 UTC | Lỗi xác thực ở nguồn |

Dashboard tổng vẫn có metrics từ `reader`. Nếu chỉ nhìn việc tên integration tồn tại hoặc một biểu đồ còn dữ liệu, người vận hành có thể bỏ sót lỗi ở `writer`.

### Cách khoanh vùng

1. Xác nhận instance nào gắn với nguồn đang cần quan sát.
2. Đọc trạng thái của từng instance và phân biệt lỗi hiện tại với lịch sử thành công.
3. Kiểm tra secret hoặc quyền dùng để truy cập nguồn `writer`, không tự đổi API key Datadog.
4. Sau khi sửa, xác nhận lần thành công mới xuất hiện theo chu kỳ phù hợp.
5. Kiểm tra metric mới của đúng instance hoặc tag tại Datadog.
6. Kiểm tra dashboard và cảnh báo có thể hiện được việc một nguồn riêng bị thiếu dữ liệu không.

Nếu dashboard tiếp tục hiển thị giá trị cũ, cần biết cách biểu đồ truy vấn và tổng hợp dữ liệu. Một giá trị vẫn hiện trên màn hình chưa chứng minh nguồn vừa gửi mẫu mới.

## 13. Thu thập bằng chứng chẩn đoán có thể tái hiện

Một bản ghi ngắn có thể gồm:

```text
Thời gian và múi giờ lấy trạng thái:
Agent / host / pod:
Phiên bản:
Check và instance:
Nguồn cấu hình được nhận diện:
Chu kỳ dự kiến nếu đã biết:

Thực thi gần nhất:
Thành công gần nhất:
Dữ liệu kỳ vọng và dữ liệu thực tế:
Lỗi / warning đã che thông tin nhạy cảm:
Trạng thái pipeline gửi:

Organization / site đang kiểm tra:
Bộ lọc và khoảng thời gian tìm dữ liệu:
Giả thuyết tiếp theo:
```

Không đưa API key, mật khẩu kết nối nguồn, token hoặc toàn bộ payload nhạy cảm vào báo cáo. Kiểm tra output trước khi chia sẻ vì thông tin chẩn đoán có thể chứa hostname, đường dẫn hoặc cấu hình không cần thiết cho người nhận.

Nếu cần so sánh trước và sau, giữ cùng phạm vi và ghi mốc thay đổi. Không so một instance trước thay đổi với instance khác sau thay đổi rồi coi đó là bằng chứng phục hồi.

## 14. Các cách diễn giải cần tránh

- **“Service running nên Agent khỏe hoàn toàn”:** mới xác nhận lớp tiến trình.
- **“Tên check có trong danh sách nên mọi instance tốt”:** cần đọc từng instance.
- **“Total Runs lớn nên hiện tại thành công”:** cần xem lần thực thi, thành công và lỗi gần nhất.
- **“Không có metric nên check lỗi”:** cần biết loại dữ liệu và điều kiện phát metric.
- **“Authentication failed nên đổi API key Datadog”:** có thể lỗi xác thực với nguồn integration.
- **“Check thủ công thành công nên pipeline hoàn tất”:** còn lịch chạy, chuyển tiếp và truy vấn đầu cuối.
- **“Retry từng xuất hiện nên hiện tại đang mất dữ liệu”:** cần đối chiếu thời gian và trạng thái hiện tại.
- **“Một Agent khác chạy được nên nguồn này cũng tốt”:** cần đúng Agent, mạng và instance.

## 15. Bài tập thực hành tư duy

Bạn nhận được ba thông tin:

```text
Agent đã chạy được 3 ngày.
Check X có tổng số lần chạy rất lớn.
Lần thực thi gần nhất mới xảy ra, nhưng lần thành công gần nhất cách đây 30 phút.
```

Dashboard có dữ liệu của cùng integration nhưng không rõ từ instance nào.

Hãy viết kế hoạch kiểm tra:

1. Thông tin nào còn thiếu để xác định nguồn đang lỗi?
2. Bạn cần đọc gì trong trạng thái instance?
3. `configcheck` giúp trả lời câu hỏi nào?
4. Khi nào một lần chạy check thủ công có ích và giới hạn của nó là gì?
5. Làm sao phân biệt lỗi ở nguồn với lỗi gửi tới Datadog?
6. Dữ liệu nào cần xem để xác nhận phục hồi?
7. Bạn sẽ che thông tin nào trước khi chia sẻ kết quả?

Bài làm đạt yêu cầu khi không dùng thời gian chạy của Agent hoặc tổng số lần chạy làm bằng chứng thành công hiện tại, xác định đúng instance và kiểm tra dữ liệu mới ở organization đích.

## 16. Tự kiểm tra

1. Ba lớp trạng thái cần phân biệt trong bài là gì?
2. Vì sao “Running Checks” không nên được hiểu là mọi check đều thực thi đồng thời?
3. Check, instance, service check và monitor khác nhau ra sao?
4. Vì sao cần xem cả lần thực thi và lần thành công gần nhất?
5. Khi metric samples bằng 0, cần biết thêm điều gì trước khi kết luận lỗi?
6. Có cấu hình trong `configcheck` chứng minh được điều gì và chưa chứng minh được điều gì?
7. Vì sao cần kiểm tra trạng thái đúng node hoặc runner?
8. Một check thành công nhưng metric không xuất hiện có thể cần kiểm tra những chặng nào?

Hãy trả lời bằng bằng chứng ở từng chặng: tiến trình, cấu hình, thực thi, chuyển tiếp và dữ liệu mới. Cách đọc này giúp biến một output dài thành quyết định kiểm tra tiếp theo có căn cứ.
