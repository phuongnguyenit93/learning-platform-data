# Kiểm tra cấu hình bằng status, configcheck và check

Khi một integration không tạo ra dữ liệu như mong đợi, việc mở tệp YAML và thấy nội dung đúng chưa đủ để kết luận Agent đang dùng cấu hình đó. Bạn cần biết Agent thực sự đang chạy gì, cấu hình nào đã được nạp và một lần thực thi check có tạo được kết quả hay không.

Ba lệnh phục vụ ba câu hỏi:

- **status:** Agent đang báo trạng thái gì?
- **configcheck:** cấu hình nào đã được nạp và phân giải?
- **check:** check được chỉ định có thực thi được trong ngữ cảnh thử không?

Kết hợp chúng theo đúng thứ tự giúp phân biệt lỗi nạp cấu hình, lỗi thực thi và lỗi gửi dữ liệu, thay vì sửa ngẫu nhiên nhiều thành phần.

## 1. Ba lệnh không thay thế nhau

Theo tài liệu CLI, `status` hiển thị thông tin Agent và integrations; `configcheck` in các cấu hình đã nạp và phân giải của Agent đang chạy; `check` thực thi check được chỉ định. Có thể xem lựa chọn của bản cài bằng `--help`. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

| Lệnh | Câu hỏi chính | Bằng chứng cần lấy |
|---|---|---|
| status | Tiến trình thu thập đang hoạt động thế nào? | Check mong đợi có xuất hiện không, trạng thái và lỗi gì? |
| configcheck | Agent nhận diện cấu hình nào? | Nguồn cấu hình, instance, đích và ngữ cảnh có đúng không? |
| check | Một lần chạy check cho kết quả gì? | Lỗi thực thi hoặc dữ liệu được tạo trong lần thử |
| Truy vấn ở Datadog | Dữ liệu đã đến nơi cần xem chưa? | Điểm dữ liệu mới trong đúng phạm vi |

Hàng cuối là bước kiểm chứng bổ sung. Ba lệnh cục bộ không tự thay thế việc xác nhận ở Datadog.

### Ví dụ

Bạn muốn thu metrics từ một cơ sở dữ liệu:

1. Tệp cấu hình tồn tại nhưng chưa được nạp: ưu tiên điều tra nguồn cấu hình.
2. Cấu hình đã nạp nhưng check báo lỗi xác thực: ưu tiên tài khoản phía cơ sở dữ liệu.
3. Check tạo dữ liệu nhưng không thấy trong Datadog: tiếp tục kiểm tra đường gửi, ngữ cảnh và truy vấn.
4. Có dữ liệu lịch sử nhưng không có dữ liệu mới: xác nhận trạng thái hiện tại thay vì chỉ nhìn danh sách metric.

## 2. Chuẩn bị ngữ cảnh trước khi chạy lệnh

Ghi lại:

| Thông tin | Vì sao cần |
|---|---|
| Host hoặc container Agent | Tránh chạy trên máy hoặc container ứng dụng không có Agent |
| Phiên bản Agent | Lựa chọn và định dạng đầu ra có thể khác |
| Tên check | Tên hiển thị sản phẩm có thể khác tên dùng ở CLI |
| Tài khoản chạy dịch vụ | Quyền trong lần thử cần được đánh giá đúng |
| Thời điểm kiểm tra | Đối chiếu với trạng thái và dữ liệu mới |
| Instance mong đợi | Một integration có thể có nhiều nguồn |
| Site và organization | Xác nhận đích nhận cuối cùng |
| Điều đã thay đổi | Tránh mất dấu cấu hình trước và sau |

Chỉ chạy một check phù hợp với nguồn được giao. Một integration có thể truy vấn dịch vụ hoặc cơ sở dữ liệu trong lần thử; lệnh check không nên được coi là một phép đọc tệp YAML thuần túy.

Các ví dụ trong bài dùng `disk` để minh họa một check hệ thống. Với integration khác, dùng tên được tài liệu integration chỉ định.

## 3. Cách gọi lệnh theo nền tảng

### 3.1. Linux trên host

Các lệnh minh họa:

```bash
sudo datadog-agent status

# Với bản cài đã xác nhận tài khoản Agent là dd-agent:
sudo -u dd-agent -- datadog-agent configcheck
sudo -u dd-agent -- datadog-agent check disk
```

Tài liệu nền tảng Linux dùng dạng chạy check dưới tài khoản `dd-agent`. Hãy thay theo danh tính thực tế nếu môi trường được cấu hình khác. [Datadog Agent on Linux](https://docs.datadoghq.com/agent/supported_platforms/linux/)

Không tự chuyển một check lỗi quyền sang chạy bằng root rồi kết luận cấu hình dịch vụ đã đúng. Lần thử có đặc quyền cao hơn có thể che mất nguyên nhân mà tiến trình thật đang gặp.

### 3.2. Windows

Mở PowerShell với quyền quản trị phù hợp:

```powershell
$agentBinary = Join-Path $env:ProgramFiles 'Datadog\Datadog Agent\bin\agent.exe'

& $agentBinary status
& $agentBinary configcheck
& $agentBinary check disk
```

Điều chỉnh đường dẫn nếu vị trí cài khác mặc định. Windows sử dụng `agent.exe` để gọi các lệnh Agent. [Datadog Agent on Windows](https://docs.datadoghq.com/agent/supported_platforms/windows/)

Một lần chạy thủ công có thể chịu danh tính và chính sách khác tiến trình dịch vụ. Nếu kết quả khác nhau, kiểm tra ngữ cảnh đó thay vì chỉ so sánh câu lệnh.

### 3.3. macOS và môi trường container

Trên host macOS, dùng Agent binary của bản cài để gọi subcommand tương ứng; kiểm tra `--help` khi cần. Với container hoặc Kubernetes, gọi binary bên trong đúng container Agent theo cách quản lý môi trường.

Không chạy lệnh trên container ứng dụng rồi suy ra trạng thái của Agent ở container khác. Nếu có nhiều Agent hoặc nhiều node, xác định instance đang nhận nguồn cần kiểm tra.

## 4. Đọc status theo câu hỏi cần trả lời

Status là một ảnh chụp trạng thái tại thời điểm gọi lệnh. Nó có thể bao gồm thông tin phiên bản, đường dẫn cấu hình, hostname, collector, lỗi cấu hình hoặc nạp check, forwarder và trạng thái một số tuyến dữ liệu. Nội dung có thể khác giữa phiên bản. [Agent Status Page](https://docs.datadoghq.com/agent/configuration/agent-status-page/)

Không cần đọc mọi dòng với cùng mức ưu tiên. Hãy chọn phần liên quan đến giả thuyết.

### 4.1. Agent đang đọc cấu hình từ đâu?

Nếu đường dẫn không phải nơi bạn vừa sửa, đó là một đầu mối rõ ràng. Có thể bạn đang:

- Sửa nhầm bản cài.
- Đọc một tệp ví dụ chưa được dùng.
- Làm việc trên host khác.
- Sửa tệp ở host nhưng container thấy một đường dẫn khác.
- Chỉnh cấu hình đã được công cụ quản lý ghi đè.

Tệp tồn tại trên đĩa chưa chứng minh nó là nguồn đang được sử dụng.

### 4.2. Check mong đợi có xuất hiện không?

Một bản tóm tắt minh họa:

```text
Check được quan tâm: disk
Instance: disk:demo
Trạng thái: OK
Số lần chạy: 8
Mẫu metrics của lần gần nhất: có
```

Đây là diễn giải giả lập để học cách đọc, không phải output nguyên văn của một phiên bản Agent.

Nếu check không xuất hiện, chuyển sang configcheck và kiểm tra lỗi nạp. Nếu check xuất hiện nhưng lỗi, đọc thông báo cùng đúng instance.

### 4.3. Đọc số đếm trong đúng vòng đời

Một tổng số lớn có thể phản ánh nhiều lần chạy từ trước. Nó không tự chứng minh lần gần nhất thành công.

Cần đặt câu hỏi:

- Trạng thái này thuộc thời điểm nào?
- Check đã chạy thêm sau lần kiểm tra trước chưa?
- Thông tin đang nói về lần gần nhất hay tổng?
- Agent có vừa restart làm số đếm đổi không?

Đây là lý do nên ghi mốc thời gian và so sánh hai lần quan sát có chủ đích.

### 4.4. Tách lỗi collector và lỗi gửi

Check đọc được nguồn nhưng đường xuất dữ liệu gặp lỗi là hai vấn đề khác nhau.

Nếu collector có kết quả, tiếp tục xem tín hiệu của chặng gửi và xác nhận phía Datadog. Không liên tục đổi cấu hình truy cập cơ sở dữ liệu khi bằng chứng đang chỉ sang mạng hoặc xác thực đích gửi.

## 5. Dùng configcheck để xác nhận cấu hình đã được nhận

### 5.1. Điều cần so sánh

Với check được quan tâm, đối chiếu:

1. Cấu hình có xuất hiện không?
2. Nó đến từ nguồn nào?
3. Có bao nhiêu instance?
4. Mỗi instance trỏ đến nguồn nào?
5. Tag hoặc tên dịch vụ có khớp thiết kế không?
6. Có nguồn cấu hình thứ hai tạo trùng instance không?

Không chỉ tìm một từ khóa rồi coi toàn bộ cấu hình đã đúng. Hai instance có thể cùng tên check nhưng trỏ đến hai tài nguyên khác nhau.

### 5.2. Tệp YAML đúng chưa đồng nghĩa cấu hình đã nạp

Một số tình huống cần phân biệt:

| Hiện tượng | Giả thuyết |
|---|---|
| Tệp có nội dung nhưng không xuất hiện | Sai đường dẫn, tên hoặc nguồn quản lý; cấu hình chưa được áp dụng |
| Có cấu hình nhưng đích khác mong đợi | Đang dùng nguồn khác hoặc giá trị được thay thế khác dự kiến |
| Có hai instance ngoài dự định | Cấu hình trùng hoặc nhiều nguồn cùng khám phá tài nguyên |
| Có tag sai | Giá trị được gắn hoặc ghi đè ở một chặng |
| Có tham chiếu chưa phân giải đúng | Cần xem cơ chế biến, template hoặc bí mật tương ứng |

Cần lấy bằng chứng từ nguồn cấu hình thực tế thay vì chỉ sửa một bản sao cục bộ.

### 5.3. Configcheck và bí mật

Configcheck có thể giúp xem cấu hình sau khi các tham chiếu bí mật được xử lý; ví dụ chính thức minh họa thông tin kết nối đã phân giải và mật khẩu bị che. [Secrets Management](https://docs.datadoghq.com/agent/configuration/secrets-management/)

Dù có cơ chế che một số trường, vẫn cần xem xét đầu ra trước khi chia sẻ. Địa chỉ nội bộ, tên tài khoản hoặc thuộc tính khác cũng có thể nhạy cảm.

Không ghi nguyên output vào tài liệu công khai hoặc một kênh hỗ trợ mà chưa lọc theo chính sách. Báo cáo thường chỉ cần tên check, nguồn cấu hình, instance và loại lỗi đã được loại bỏ thông tin nhạy cảm.

### 5.4. Configcheck không phải một trình kiểm tra mọi cấu hình

Không dùng lệnh này để kết luận toàn bộ hệ thống đã đúng:

- Nó không thay thế kiểm chứng instrumentation trong mã ứng dụng.
- Nó không tự xác nhận quyền đọc nguồn.
- Nó không xác nhận dashboard hoặc monitor ở SaaS.
- Nó không tự chứng minh dữ liệu đã được lưu và tìm thấy.
- Nó không đồng nghĩa với việc in toàn bộ mọi thiết lập của mọi thành phần.

Đặc biệt, `configcheck` khác nhóm lệnh `config` phục vụ cấu hình runtime. Một số thiết lập có thể thay đổi runtime và không tồn tại qua restart, nên cần phân biệt trạng thái đang chạy với cấu hình được lưu. [Agent Runtime Configuration Management](https://docs.datadoghq.com/agent/troubleshooting/config/)

## 6. Dùng check để kiểm tra thực thi

Một cấu hình đã nạp còn phải thực thi được với nguồn dữ liệu.

```bash
sudo -u dd-agent -- datadog-agent check disk
```

Với check khác:

```text
<AGENT_BINARY> check <CHECK_NAME>
```

Hãy thay placeholder bằng tên thực và xem trợ giúp của bản cài trước khi thêm lựa chọn.

### 6.1. Những câu hỏi cần trả lời từ kết quả

- Check có được tìm thấy và nạp không?
- Nó nhận được instance nào?
- Có lỗi kết nối, xác thực hoặc truy vấn không?
- Có tạo metrics, service checks hoặc loại kết quả dự kiến không?
- Có cảnh báo về cấu hình hoặc trường dữ liệu không?
- Kết quả tương ứng tài nguyên nào?

Một check có nhiều instance có thể cho kết quả khác nhau theo instance. Không lấy sự thành công của một nguồn để kết luận mọi nguồn còn lại đều tốt.

### 6.2. Phân biệt các nhóm lỗi

| Nhóm lỗi | Hướng điều tra |
|---|---|
| Không tìm thấy check | Tên check, thành phần đã cài và khả năng hỗ trợ |
| Không có instance hợp lệ | Cấu trúc cấu hình và nguồn cấu hình |
| Không kết nối được | Địa chỉ, cổng, mạng, trạng thái nguồn |
| Xác thực thất bại | Tài khoản, bí mật và quyền phía nguồn |
| Bị từ chối đọc | Danh tính thực thi, quyền tệp hoặc chính sách hệ thống |
| Kết quả không như kỳ vọng | Nguồn đã chọn, dữ liệu có sẵn và tùy chọn check |

Tên lỗi cụ thể phụ thuộc check. Bảng là cách phân loại để suy luận, không phải danh sách thông báo chính thức.

### 6.3. Check thành công có giới hạn gì?

Một lần chạy thành công là bằng chứng về lần thử đó. Nó chưa chứng minh:

- Lịch chạy của dịch vụ đang hoạt động ổn định.
- Mọi lần chạy sau đều thành công.
- Lần thử và dịch vụ có cùng ngữ cảnh quyền.
- Dữ liệu đã đến đúng organization.
- Mọi nguồn logs hoặc traces đều hoạt động.

Hãy xem check như một mắt xích trong kiểm chứng. Sau khi thử, vẫn quay về status của dịch vụ và dữ liệu mới ở Datadog.

### 6.4. Agent check và service check khác nhau

Agent check là logic thu thập hoặc kiểm tra được Agent thực thi. Service check là một loại tín hiệu trạng thái có thể được phát từ integration hoặc nguồn phù hợp.

Do đó, câu “chạy check thành công” không tự đồng nghĩa “dịch vụ nghiệp vụ đang khỏe”. Cần đọc nội dung tín hiệu và mục đích của integration.

Một check thực thi bình thường vẫn có thể phát trạng thái báo dịch vụ nguồn đang gặp vấn đề. Lỗi thực thi của collector và kết quả kiểm tra sức khỏe nguồn là hai ý nghĩa khác nhau.

## 7. Quy trình phối hợp ba lệnh

```mermaid
flowchart TB
    A[Chọn nguồn và instance cần điều tra] --> B[status]
    B --> C{Cấu hình hoặc instance đã rõ?}
    C -->|Chưa| D[configcheck]
    C -->|Rồi| E[check có mục tiêu]
    D --> F[Xác nhận nguồn, đích và ngữ cảnh]
    F --> E
    E --> G[Phân loại lỗi hoặc kết quả]
    G --> H[Áp dụng thay đổi cần thiết]
    H --> I[Kiểm tra status sau thay đổi]
    I --> J[Xác nhận dữ liệu mới trong Datadog]
```

Không phải trường hợp nào cũng cần chạy cả ba nhiều lần. Nếu status đã chỉ rõ lỗi xác thực của đúng instance, có thể xử lý lớp đó rồi kiểm chứng. Quy trình giúp chọn công cụ theo bằng chứng, không tạo một nghi thức chạy lệnh máy móc.

## 8. Tình huống thực tế: cấu hình integration cơ sở dữ liệu

### Hiện trạng

Nhóm vừa triển khai cấu hình cho một cơ sở dữ liệu. Dashboard chưa có dữ liệu mới.

### Bước 1: Status

Bạn tìm đúng instance. Có hai khả năng:

- Không xuất hiện: cần kiểm tra nạp cấu hình.
- Có xuất hiện và lỗi: đọc loại lỗi cụ thể.

### Bước 2: Configcheck

Giả sử cấu hình được nạp nhưng host nguồn vẫn là địa chỉ thử nghiệm. Điều này giải thích vì sao dữ liệu không thuộc tài nguyên production mong đợi.

Sửa tại nguồn quản lý cấu hình, không chỉ sửa một bản tệp bị công cụ triển khai ghi đè.

### Bước 3: Check

Sau khi áp dụng đúng quy trình, chạy check có mục tiêu. Nếu gặp lỗi quyền truy vấn, cần xem quyền tài khoản phía cơ sở dữ liệu. Không cấp quyền quản trị toàn bộ cơ sở dữ liệu chỉ để bỏ qua việc xác định quyền cần thiết.

### Bước 4: Status của dịch vụ

Xác nhận tiến trình dịch vụ đã nhận cấu hình mong đợi và check theo lịch không còn lỗi chặn.

### Bước 5: Datadog

Chọn đúng site, organization, thời gian, host và tag. Kiểm tra điểm dữ liệu mới, không chỉ tên metric có trong danh mục.

Đây mới là bằng chứng hoàn thành đường thu thập theo mục tiêu.

## 9. Khi vấn đề thuộc logs hoặc traces

Ba lệnh có phạm vi khác nhau theo loại tín hiệu.

### Với logs

Status và cấu hình đã phân giải có thể giúp xác định nguồn log được nhận diện. Nhưng chạy một check metrics thành công không chứng minh collector đã đọc và gửi dòng log.

Cần tạo log mới trong nguồn thử được giao, kiểm tra trạng thái tuyến log và tìm sự kiện ở đích.

### Với traces

Agent nhận traces còn phụ thuộc instrumentation và đường xuất từ ứng dụng. Một check hệ thống thành công không kiểm tra được việc SDK đã khởi tạo hay truyền ngữ cảnh đúng.

Cần một yêu cầu thử được instrument và bằng chứng của các chặng tương ứng.

### Với Autodiscovery

Trong môi trường container, configcheck có thể hiển thị cấu hình đã phân giải cùng nguồn tham chiếu container. Điều này hữu ích để nối cấu hình với đúng workload. [Container Log Collection Troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/log-collection/)

Không chỉ xác nhận có một cấu hình mang tên dịch vụ. Cần kiểm tra nó được áp dụng cho đúng container hoặc đối tượng nguồn.

## 10. Các kết luận cần tránh

| Bằng chứng hiện có | Kết luận quá mức | Kết luận phù hợp hơn |
|---|---|---|
| Có tệp YAML | Agent đang dùng tệp đó | Tệp tồn tại; cần xác nhận cấu hình được nhận |
| Configcheck thấy instance | Nguồn chắc chắn truy cập được | Agent nhận diện cấu hình; cần kiểm tra thực thi |
| Check chạy thủ công tốt | Dịch vụ chắc chắn chạy tốt theo lịch | Lần thử thành công; cần xác nhận ngữ cảnh và status |
| Status có check OK | Dữ liệu chắc chắn đã đến đúng dashboard | Collector có trạng thái tốt; cần xác nhận đường gửi và truy vấn |
| Một metric xuất hiện | Mọi telemetry đã hoạt động | Loại dữ liệu đó xuất hiện; các tuyến khác cần kiểm chứng riêng |
| Không thấy trên dashboard | Agent không thu dữ liệu | Cần kiểm tra cả thu thập, gửi và phạm vi xem |

## 11. Bài tập thực hành có mục tiêu

### Chuẩn bị

Dùng một host thực hành có Agent và một check được phép kiểm tra. Ghi phiên bản, tài khoản thực thi và thời điểm bắt đầu. Không thay cấu hình production để tạo lỗi cho bài tập.

### Yêu cầu 1: Đọc status

Ghi check và instance quan tâm, trạng thái, bằng chứng về lần chạy và lỗi nếu có. Không sao chép toàn bộ output chưa lọc.

### Yêu cầu 2: Đối chiếu configcheck

Xác định nguồn cấu hình, đích nguồn và tag của instance. So sánh với thiết kế được giao.

Nếu khác nhau, ghi sự khác biệt trước khi sửa.

### Yêu cầu 3: Chạy check

Thực hiện một lần chạy được phép. Ghi kết quả theo instance và phân loại lỗi. Đánh giá xem tài khoản thủ công có khác tài khoản dịch vụ không.

### Yêu cầu 4: Kiểm chứng sau thay đổi

Nếu có thay đổi trong phạm vi bài tập, áp dụng theo cơ chế quản lý rồi đọc lại trạng thái. Xác nhận dữ liệu mới ở Datadog trong khoảng thời gian đã ghi.

### Yêu cầu 5: Viết báo cáo

Một báo cáo ngắn nên có:

```text
Nguồn và instance:
Thời điểm:
Cấu hình mong đợi:
Cấu hình Agent nhận:
Kết quả status:
Kết quả check:
Thay đổi đã áp dụng:
Bằng chứng dữ liệu mới:
Giới hạn còn lại:
```

Giữ thông tin bí mật ngoài báo cáo. Một tham chiếu cấu hình hoặc loại lỗi thường đủ để giải thích mà không cần công khai thông tin xác thực.

## 12. Tự kiểm tra kiến thức

1. Status, configcheck và check trả lời ba câu hỏi nào?
2. Vì sao configcheck không chỉ là một trình kiểm tra cú pháp YAML?
3. Một integration có nhiều instance làm thay đổi cách đọc kết quả ra sao?
4. Nếu tệp đã sửa khác cấu hình được nhận, cần kiểm tra những nguồn nào?
5. Vì sao chạy bằng root có thể che mất lỗi của tài khoản dịch vụ?
6. Check thành công khác việc dữ liệu xuất hiện trong Datadog như thế nào?
7. Agent check và service check khác nhau ở ý nghĩa nào?
8. Khi nào nên chuyển điều tra từ collector sang đường gửi?
9. Vì sao cần kiểm tra đầu ra configcheck trước khi chia sẻ?
10. Với logs hoặc traces, cần thêm bằng chứng gì ngoài một check hệ thống thành công?

Giá trị của ba lệnh nằm ở việc nối được cấu hình, thực thi và trạng thái. Khi mỗi kết luận gắn với đúng loại bằng chứng, bạn có thể khoanh vùng lỗi thu thập và kiểm chứng thay đổi một cách rõ ràng.