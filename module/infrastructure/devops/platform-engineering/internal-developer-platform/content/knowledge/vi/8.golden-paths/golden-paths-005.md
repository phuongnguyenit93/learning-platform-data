# Xác định mức tùy biến mà vẫn giữ cam kết hỗ trợ của nền tảng

## Lộ trình chuẩn cần có mặc định tốt và ranh giới rõ ràng

Trong Internal Developer Platform (IDP), lộ trình chuẩn (*golden path* hoặc *paved road*) là cách đã được đội nền tảng thiết kế, kiểm chứng và hỗ trợ để lập trình viên hoàn thành một công việc phổ biến. Ví dụ, một nhóm có thể tạo dịch vụ web từ template, nhận repository, pipeline, cấu hình triển khai, dashboard và hướng dẫn vận hành theo quy ước của tổ chức.

Lộ trình chuẩn giúp giảm việc mỗi nhóm phải tự giải quyết những vấn đề giống nhau. Đội nền tảng có thể kiểm tra bảo mật, độ tin cậy, chi phí và khả năng vận hành một lần rồi cung cấp lại cho nhiều nhóm. Tuy nhiên, các sản phẩm phần mềm có yêu cầu khác nhau. Một dịch vụ xử lý giao dịch, một worker chạy theo lịch và một API phục vụ truy vấn lớn có thể cần cấu hình tài nguyên, runtime hoặc quy trình phát hành khác nhau.

Vì vậy, một lộ trình chuẩn cần cho phép tùy biến trong những ranh giới mà nền tảng có thể hiểu, kiểm tra và hỗ trợ. Nếu mọi lựa chọn đều bị khóa cứng, nhóm phát triển có thể không dùng được lộ trình. Nếu mọi chi tiết đều được phép thay đổi, mỗi dịch vụ sẽ trở thành một biến thể khó kiểm thử, nâng cấp và vận hành.

Thiết kế tốt bắt đầu bằng ba câu hỏi:

1. Phần nào là hợp đồng chung mà đội nền tảng cam kết duy trì?
2. Phần nào có thể cấu hình hoặc mở rộng mà vẫn nằm trong phạm vi hỗ trợ?
3. Khi nhu cầu vượt khỏi ranh giới đó, ai chịu trách nhiệm và điều kiện nào cho phép tạo ngoại lệ?

## Golden path là gì và mang lại điều gì?

Golden path không chỉ là một template repository hoặc một tập lệnh tạo dự án. Nó là một hành trình có đầu vào, kết quả, công cụ, chính sách và cách vận hành được kết nối. Tùy công việc, lộ trình có thể bao gồm:

- Template mã nguồn và cấu trúc repository.
- Cấu hình build, kiểm thử, phân tích mã và tạo artifact.
- Quy trình cấp môi trường, tài nguyên và quyền truy cập.
- Cấu hình triển khai, phát hành và quay lui.
- Cơ chế quản lý secret, chứng thư và danh tính workload.
- Dashboard, log, trace, cảnh báo và runbook.
- Metadata catalog, owner, lifecycle và liên kết hỗ trợ.
- Guardrail về bảo mật, quota, vùng triển khai và chi phí.

Người dùng chọn lộ trình vì nó giúp họ đạt kết quả nhanh và có thể dự đoán. Đội nền tảng duy trì các thành phần phía sau như một sản phẩm: kiểm thử, phát hành phiên bản, theo dõi lỗi, hỗ trợ người dùng và cải tiến theo phản hồi.

Một golden path tốt có một cấu hình mặc định đủ hữu ích để phần lớn nhóm có thể bắt đầu mà không cần quyết định quá nhiều. Các lựa chọn thêm phải có ý nghĩa với công việc, có giá trị mặc định hợp lý và có thể kiểm tra. Đội nền tảng nên giải thích lộ trình hỗ trợ trường hợp nào, giới hạn ở đâu và cách yêu cầu thay đổi khi nhu cầu khác biệt.

## Phân biệt cấu hình, mở rộng và ngoại lệ

Không phải thay đổi nào cũng có cùng mức rủi ro. Có thể phân loại tùy biến thành ba nhóm chính:

| Nhóm | Cách thay đổi | Mức hỗ trợ kỳ vọng |
|---|---|---|
| Cấu hình trong hợp đồng | Chọn giá trị hoặc profile được công bố, ví dụ runtime, region hoặc resource profile | Đội nền tảng kiểm thử và hỗ trợ như một phần của lộ trình |
| Mở rộng qua extension point | Bổ sung hành vi qua hook, plugin hoặc interface được thiết kế trước | Được hỗ trợ trong phạm vi hợp đồng, giới hạn và phiên bản đã công bố |
| Ngoại lệ hoặc đường đi riêng | Thay đổi ngoài các lựa chọn được hỗ trợ hoặc tự quản lý một phần hệ thống | Nhóm yêu cầu chịu trách nhiệm bổ sung; cần đánh giá và phê duyệt theo rủi ro |

Ranh giới giữa các nhóm cần được ghi rõ trong tài liệu và công cụ. Người dùng phải biết lựa chọn nào được hỗ trợ đầy đủ, lựa chọn nào có điều kiện và thay đổi nào làm họ rời khỏi lộ trình chuẩn.

### Cấu hình trong hợp đồng

Cấu hình là cách tùy biến ưu tiên. Người dùng chọn từ các tham số được lộ trình công bố, còn nền tảng giữ quyền kiểm soát cấu trúc và hành vi bên trong.

Ví dụ với dịch vụ web, các trường có thể gồm:

- Runtime hoặc ngôn ngữ được hỗ trợ.
- Profile tài nguyên `small`, `standard` hoặc `large`.
- Region nằm trong danh sách cho phép.
- Số replica trong giới hạn.
- Loại endpoint hoặc mức truy cập được chính sách cho phép.
- Cấu hình health check và thời hạn môi trường preview trong miền giá trị được hỗ trợ.

Hợp đồng cấu hình cần định nghĩa kiểu dữ liệu, giá trị mặc định, miền giá trị, tương tác giữa các trường và quy tắc tương thích. Ví dụ, profile `large` có thể chỉ dùng trong production hoặc cần owner phê duyệt. Nếu một trường có thể ảnh hưởng chi phí hay bảo mật, mô tả phải nói rõ tác động đó.

### Mở rộng qua điểm mở rộng có kiểm soát

Khi cấu hình không đủ, nền tảng có thể cung cấp điểm mở rộng (*extension point*) để nhóm thêm hành vi mà không sửa trực tiếp phần lõi. Ví dụ:

- Hook chạy kiểm tra nghiệp vụ trước khi phát hành.
- Plugin bổ sung bước tạo tài nguyên đặc thù.
- Module cấu hình bổ sung dashboard hoặc cảnh báo.
- Adapter tích hợp hệ thống nội bộ.
- Pipeline stage do nhóm sở hữu, được gọi ở vị trí đã công bố.

Một extension point chỉ có giá trị khi hợp đồng của nó rõ ràng. Cần xác định đầu vào, đầu ra, quyền, phiên bản, thời gian chạy, giới hạn tài nguyên, timeout và cách xử lý khi extension lỗi. Extension không nên có quyền vượt quá nhu cầu công việc hoặc tự thay đổi các guardrail bắt buộc.

Ví dụ, hook kiểm tra trước phát hành có thể nhận metadata của artifact và trả kết quả `PASS` hoặc `REJECT` kèm mã lý do. Hook không cần nhận secret production hoặc quyền sửa cấu hình hạ tầng. Nền tảng cũng cần quyết định nếu hook không phản hồi: dừng phát hành, cho phép tiếp tục theo một chính sách rõ ràng hay chuyển sang bước phê duyệt. Với kiểm tra bảo mật bắt buộc, hành vi fail-open thường không phù hợp.

### Ngoại lệ và đường đi riêng

Một số yêu cầu không thể đáp ứng bằng cấu hình hoặc extension point hiện có. Ví dụ, ứng dụng cần runtime đặc thù, phụ thuộc phần cứng riêng hoặc quy trình triển khai theo quy định chuyên ngành.

Ngoại lệ có thể hợp lý nếu nhu cầu có bằng chứng và lợi ích lớn hơn chi phí duy trì. Tuy nhiên, ngoại lệ cần có chủ sở hữu, lý do, phạm vi, rủi ro, thời hạn xem xét và cách đáp ứng những yêu cầu bảo vệ bắt buộc. Một ngoại lệ không nên biến thành cách lách policy hoặc tạo ra tài nguyên không có người vận hành.

Nhóm sử dụng đường đi riêng cần hiểu phần trách nhiệm chuyển sang họ: cập nhật phiên bản, kiểm thử tương thích, xử lý cảnh báo, quản lý secret, khắc phục lỗ hổng và phối hợp khi có sự cố. Đội nền tảng vẫn có thể cung cấp các dịch vụ dùng chung như identity, network hoặc observability, nhưng cần ghi rõ phần nào còn nằm trong cam kết hỗ trợ.

## Xác định hợp đồng hỗ trợ của nền tảng

Hỗ trợ không chỉ có nghĩa là có người trả lời ticket. Đó là cam kết về phạm vi tương thích, chất lượng, bảo mật, vận hành và vòng đời mà đội nền tảng có thể duy trì.

Một hợp đồng hỗ trợ cho golden path nên làm rõ:

| Phạm vi | Điều cần công bố |
|---|---|
| Trường hợp sử dụng | Loại dịch vụ, workload và hành trình mà lộ trình được thiết kế cho |
| Phiên bản | Phiên bản template, module, runtime và API được hỗ trợ |
| Tương thích | Tổ hợp phiên bản được kiểm thử và quy tắc nâng cấp |
| Bảo mật | Guardrail bắt buộc, quy trình cập nhật và cách xử lý lỗ hổng |
| Độ tin cậy | Mức sẵn sàng hoặc mục tiêu vận hành của thành phần nền tảng liên quan |
| Quan sát | Dashboard, log, trace, cảnh báo và runbook được cung cấp |
| Hỗ trợ | Owner, kênh liên hệ, phạm vi hỗ trợ và thời gian phản hồi theo chính sách tổ chức |
| Vòng đời | Cách cập nhật, deprecation, chuyển đổi và ngừng cung cấp |
| Trách nhiệm nhóm | Những phần nhóm phải cấu hình, kiểm thử và vận hành |

Không nên hứa một mức dịch vụ mà đội nền tảng chưa có khả năng đo hoặc duy trì. Nếu lộ trình chỉ được hỗ trợ trong giờ làm việc hoặc một số region, cần nói rõ. Nếu nhóm tự thay đổi thành phần được đánh dấu không hỗ trợ, cần giải thích điều đó ảnh hưởng tới việc điều tra và khắc phục như thế nào.

### Phân biệt mức hỗ trợ và mức quan trọng của dịch vụ

Mức quan trọng (*criticality*) của một ứng dụng cho biết tác động khi ứng dụng gặp sự cố. Mức hỗ trợ của lộ trình cho biết đội nền tảng cam kết duy trì những thành phần nào. Hai khái niệm liên quan nhưng không đồng nhất.

Một ứng dụng quan trọng có thể dùng golden path tiêu chuẩn nhưng cần thêm quy trình phê duyệt, dự phòng và kiểm thử phục hồi. Một công cụ thử nghiệm ít quan trọng có thể dùng lộ trình tương tự với profile tài nguyên nhỏ và thời hạn ngắn. Không nên suy luận rằng chọn profile `large` tự động tạo ra một cam kết hỗ trợ cao hơn.

Hãy mô tả rõ các mức hỗ trợ nếu tổ chức có nhiều tier, chẳng hạn `standard`, `enhanced` hoặc `critical`. Mỗi tier cần nêu khác biệt cụ thể về giám sát, dự phòng, hỗ trợ, mục tiêu phục hồi và trách nhiệm. Tránh chỉ đặt nhãn mà không có nội dung vận hành.

## Thiết kế các lớp tùy biến theo ranh giới

Một mô hình thực tế có thể tổ chức lựa chọn theo thứ tự từ ít tới nhiều tác động:

1. **Giá trị mặc định**: người dùng bắt đầu với cấu hình đã được kiểm chứng.
2. **Profile được công bố**: chọn một nhóm cấu hình như `small`, `standard`, `high-throughput` hoặc `batch`.
3. **Tham số có giới hạn**: thay đổi replica, thời hạn hoặc ngưỡng trong miền cho phép.
4. **Extension point**: bổ sung hành vi qua interface được kiểm soát.
5. **Ngoại lệ có thời hạn**: yêu cầu thay đổi ngoài hợp đồng với owner và kế hoạch rà soát.
6. **Đường đi riêng**: nhóm tự quản lý giải pháp và chấp nhận phạm vi hỗ trợ tương ứng.

Không phải mọi golden path đều cần đủ sáu lớp. Hãy cung cấp lớp phù hợp với nhu cầu thực tế và khả năng duy trì. Càng mở rộng quyền tùy biến, chi phí kiểm thử tổ hợp và hỗ trợ càng tăng.

### Cấu hình bằng profile thay vì hàng chục tham số rời rạc

Profile giúp gom những lựa chọn thường đi cùng nhau thành một cấu hình có ý nghĩa. Ví dụ, thay vì yêu cầu người dùng tự đặt CPU, memory, replica, autoscaling và mức quan sát, nền tảng có thể cung cấp:

| Profile | Trường hợp dùng | Đặc điểm tham khảo |
|---|---|---|
| `small` | Dịch vụ nội bộ ít tải hoặc thử nghiệm | Tài nguyên thấp, giới hạn replica và chi phí |
| `standard` | Dịch vụ web thông thường | Cấu hình cân bằng, health check và dashboard mặc định |
| `high-throughput` | Dịch vụ có lưu lượng lớn | Khả năng mở rộng, giới hạn kết nối và cảnh báo tải |
| `worker` | Xử lý nền hoặc message consumer | Cấu hình concurrency, retry và shutdown phù hợp |

Tên profile cần gắn với hành vi và giới hạn được công bố. Nếu profile chỉ là bí danh cho các con số nội bộ không có tài liệu, người dùng khó lựa chọn và đội nền tảng khó quản lý kỳ vọng. Cũng cần công bố khi profile thay đổi qua phiên bản và liệu resource hiện có có tự động nhận cấu hình mới hay không.

### Không biến mọi tham số thành tùy chọn

Thêm tham số làm tăng số tổ hợp cần kiểm thử. Nếu có 8 trường độc lập, mỗi trường có 3 giá trị, có thể có tới (3^8 = 6561) tổ hợp trước khi xét các điều kiện tương tác. Trong thực tế, nhiều tổ hợp không hợp lệ hoặc không cần hỗ trợ.

Hãy chỉ công bố lựa chọn có nhu cầu rõ ràng, có cách kiểm tra và có owner chịu trách nhiệm. Những tham số ảnh hưởng tới bảo mật, tính sẵn sàng hoặc chi phí nên có miền giá trị hẹp và policy kiểm soát. Những chi tiết triển khai không cần thiết cho quyết định của người dùng nên được giữ trong cấu hình do nền tảng quản lý.

## Ví dụ: tùy biến lộ trình tạo dịch vụ web

Một tổ chức cung cấp golden path `web-service` để nhóm tạo dịch vụ HTTP. Mặc định, template tạo repository, pipeline kiểm thử, cấu hình container, deployment, health check, dashboard và metadata catalog.

### Cấu hình mặc định và profile

Người dùng chọn runtime được hỗ trợ, profile tài nguyên và môi trường cần tạo. Ví dụ:

```yaml
apiVersion: platform.example.io/v1
kind: WebService
metadata:
  name: orders-api
  owner: team-commerce
spec:
  runtime: java-21
  profile: standard
  environments:
    - staging
    - production
  exposure: internal
```

Platform kiểm tra runtime, profile, owner và quyền tạo môi trường. Template sinh repository và pipeline theo phiên bản đã công bố. Các cấu hình mặc định như health check, log format, security context và dashboard được áp dụng mà người dùng không cần tự lắp ghép.

### Tùy biến trong hợp đồng

Nhóm có thể chọn profile `high-throughput` nếu có nhu cầu và đáp ứng điều kiện. Họ cũng có thể chọn region trong danh sách được phép hoặc đặt thời hạn cho môi trường preview. Những lựa chọn này được schema kiểm tra và policy đánh giá.

Nếu cần worker xử lý message thay vì HTTP server, nhóm có thể chọn một template hoặc workload profile khác được hỗ trợ. Việc chọn đúng loại workload quan trọng hơn việc thêm một cờ tùy chọn làm thay đổi hoàn toàn cách ứng dụng chạy.

### Mở rộng qua extension point

Nhóm có thể khai báo một bước kiểm tra nghiệp vụ trước phát hành. Hook nhận artifact digest và metadata phát hành, sau đó trả kết quả. Platform kiểm soát timeout, danh tính thực thi và quyền truy cập của hook. Hook không được phép bỏ qua kiểm tra chữ ký artifact hoặc policy bảo mật bắt buộc.

### Yêu cầu ngoại lệ

Giả sử nhóm cần một runtime chưa có trong danh mục. Họ gửi đề xuất nêu lý do, lợi ích, thời gian dự kiến, cách vá bảo mật, cách quan sát và người chịu trách nhiệm. Đội nền tảng đánh giá khả năng đưa runtime đó thành lựa chọn được hỗ trợ cho nhiều nhóm. Nếu chỉ một ứng dụng có nhu cầu đặc thù, có thể cấp ngoại lệ có thời hạn và xác định rõ phần trách nhiệm do nhóm đảm nhận.

### Hành trình quyết định

```mermaid
flowchart TD
    A[Chọn golden path web-service] --> B{Cấu hình mặc định đáp ứng?}
    B -->|Có| C[Dùng cấu hình mặc định]
    B -->|Chưa| D{Có profile hoặc tham số được hỗ trợ?}
    D -->|Có| E[Chọn profile / cấu hình hợp lệ]
    D -->|Chưa| F{Có extension point phù hợp?}
    F -->|Có| G[Thêm extension theo hợp đồng]
    F -->|Chưa| H[Đề xuất ngoại lệ hoặc đường đi riêng]
    C --> I[Validation và policy]
    E --> I
    G --> I
    H --> J[Đánh giá owner, rủi ro và phạm vi hỗ trợ]
    J -->|Được chấp thuận| I
    J -->|Không phù hợp| K[Điều chỉnh nhu cầu hoặc thiết kế]
    I --> L[Khởi tạo và vận hành]
```

Sơ đồ giúp người dùng tìm mức tùy biến nhỏ nhất đủ giải quyết nhu cầu. Ngoại lệ không tự động được chấp nhận; nó cần được đánh giá theo rủi ro và khả năng duy trì.

## Guardrail cần áp dụng ở mọi mức tùy biến

Một nhóm có thể tùy chỉnh lộ trình nhưng không nên vô tình bỏ qua những yêu cầu bắt buộc của tổ chức. Guardrail cần được thực thi ở lớp có thẩm quyền của Platform, kể cả khi request đến từ CLI, API, Git hoặc extension.

Các guardrail thường gặp:

- Danh tính workload và quyền tối thiểu.
- Quét lỗ hổng, kiểm tra chữ ký và nguồn gốc artifact.
- Quản lý secret và chứng thư qua hệ thống được phê duyệt.
- Mã hóa dữ liệu, network policy và vùng lưu trữ được phép.
- Quota, giới hạn tài nguyên, rate limit và kiểm soát chi phí.
- Log, metric, trace và audit theo yêu cầu vận hành.
- Kiểm soát phê duyệt hoặc bảo vệ khi thay đổi production.
- Quy tắc lưu giữ dữ liệu và thu hồi tài nguyên.

Nên phân biệt guardrail bắt buộc với khuyến nghị. Một cấu hình có thể được khuyến nghị nhưng cho phép thay đổi; một yêu cầu bảo mật bắt buộc cần được kiểm tra và từ chối nếu không đáp ứng. Nếu mọi quy tắc đều được gọi là bắt buộc, người dùng khó hiểu ưu tiên. Nếu guardrail chỉ được mô tả trong tài liệu mà không được thực thi, nền tảng không thể bảo đảm tuân thủ.

Khi một ngoại lệ được phê duyệt, cần xác định chính xác guardrail nào được điều chỉnh, ai có quyền quyết định, thời hạn áp dụng và biện pháp thay thế. Không nên tạo một ngoại lệ chung có thể vô hiệu hóa nhiều lớp kiểm soát ngoài mục đích ban đầu.

## Giữ khả năng nâng cấp và tương thích

Tùy biến có thể làm tăng chi phí nâng cấp nếu nhóm sửa trực tiếp template hoặc fork pipeline. Một thay đổi trong lộ trình chuẩn khi đó cần được áp dụng thủ công cho từng bản fork. Theo thời gian, các nhóm chạy phiên bản khác nhau và đội nền tảng khó xác định ai còn nhận bản vá bảo mật.

### Ưu tiên cấu hình và extension point ổn định

Nền tảng nên cung cấp các điểm tùy biến có hợp đồng rõ ràng, đồng thời giữ phần triển khai bên trong có thể thay đổi. Ví dụ, nhóm được phép bổ sung một pipeline stage qua interface được công bố, nhưng không cần sửa trực tiếp file nội bộ tạo ra các bước bảo vệ.

Khi template hỗ trợ overlay hoặc module, cần định nghĩa thứ tự hợp nhất, cách xử lý xung đột, schema và phiên bản. Nếu không có quy tắc rõ, kết quả sinh ra có thể khác nhau giữa các lần chạy.

### Quản lý phiên bản

Mỗi golden path nên có phiên bản hoặc kênh phát hành rõ ràng. Một lần tạo service mới có thể dùng phiên bản mới nhất được hỗ trợ; service hiện hữu có thể nâng cấp theo kế hoạch thay vì bị thay đổi âm thầm.

Đội nền tảng cần công bố:

- Phiên bản hiện hành và các phiên bản còn được hỗ trợ.
- Thay đổi cấu hình, extension contract và dependency.
- Các thay đổi có thể phá vỡ tương thích.
- Bản vá bảo mật và thời hạn cần nâng cấp.
- Hướng dẫn migration và cách kiểm tra trước khi áp dụng.
- Thời điểm deprecation và kết thúc hỗ trợ.

Không nên để một template cũ tồn tại vô thời hạn chỉ vì chưa có quy trình nâng cấp. Cũng không nên tự động cập nhật mọi resource đang chạy khi thay đổi có thể ảnh hưởng hành vi. Hãy phân biệt cập nhật template nguồn, cập nhật cấu hình mong muốn và triển khai phiên bản mới của ứng dụng.

### Hạn chế fork và quản lý drift

Fork có thể cần thiết khi nhóm muốn sở hữu một biến thể độc lập, nhưng nó tạo ra nghĩa vụ duy trì. Nếu chỉ cần thay đổi vài giá trị, cấu hình hoặc extension point thường phù hợp hơn.

Khi cho phép fork, nên ghi nhận:

- Fork bắt nguồn từ phiên bản golden path nào.
- Những phần nào đã thay đổi.
- Nhóm nào chịu trách nhiệm duy trì.
- Cách nhận bản vá và so sánh với phiên bản upstream.
- Ngày rà soát hoặc kế hoạch quay lại lộ trình chuẩn nếu có thể.

Drift là chênh lệch giữa cấu hình hoặc thành phần thực tế với trạng thái chuẩn đã công bố. Drift có thể được phát hiện bằng so sánh repository, template version, policy result hoặc cấu hình runtime. Không phải mọi drift đều cần tự động sửa; cần xác định nó là thay đổi được phép, ngoại lệ đã duyệt hay sai lệch cần khắc phục.

## Mô hình trách nhiệm khi có tùy biến

Đội nền tảng và nhóm phát triển cần thống nhất ai chịu trách nhiệm cho từng lớp:

| Hạng mục | Đội nền tảng | Nhóm phát triển |
|---|---|---|
| Template và cấu hình mặc định | Duy trì, kiểm thử và phát hành | Chọn và cung cấp đầu vào phù hợp |
| Profile được hỗ trợ | Định nghĩa, kiểm tra và công bố giới hạn | Chọn profile phù hợp với workload |
| Extension point | Duy trì contract, sandbox và guardrail | Viết, kiểm thử và vận hành extension |
| Hạ tầng dùng chung | Vận hành API, workflow và adapter | Sử dụng theo quyền và giới hạn |
| Mã ứng dụng | Cung cấp cấu trúc và pipeline khởi đầu | Phát triển, kiểm thử và chịu trách nhiệm chất lượng ứng dụng |
| Ngoại lệ | Đánh giá, phê duyệt hoặc từ chối theo chính sách | Cung cấp lý do, owner, rủi ro và kế hoạch duy trì |
| Bảo mật | Duy trì guardrail và bản vá của thành phần nền tảng | Bảo vệ mã, dependency và cấu hình thuộc ứng dụng |
| Vận hành | Hỗ trợ phần nằm trong cam kết của Platform | Theo dõi dịch vụ và xử lý phần thuộc quyền sở hữu của nhóm |

Ma trận này cần được điều chỉnh theo mô hình tổ chức. Mục tiêu là làm rõ ranh giới để khi có sự cố, không có khoảng trống trách nhiệm hoặc kỳ vọng sai về việc đội nền tảng sẽ xử lý mọi thành phần tùy biến.

## Quy trình đánh giá một yêu cầu tùy biến

Khi nhóm đề xuất thay đổi, đội nền tảng có thể dùng quy trình sau:

1. **Làm rõ nhu cầu**: công việc nào chưa được golden path đáp ứng? Có bằng chứng về tần suất, tác động hoặc yêu cầu bắt buộc không?
2. **Kiểm tra lựa chọn hiện có**: cấu hình hoặc profile nào có thể giải quyết nhu cầu?
3. **Đánh giá extension point**: có interface phù hợp không? Extension có thể chạy với quyền tối thiểu và giới hạn rõ ràng không?
4. **Đánh giá tác động**: thay đổi ảnh hưởng bảo mật, độ tin cậy, chi phí, nâng cấp và hỗ trợ như thế nào?
5. **Xác định owner**: ai phát triển, kiểm thử, vận hành và xử lý khi lỗi?
6. **Quyết định phạm vi hỗ trợ**: thay đổi được đưa vào golden path, hỗ trợ như extension hay được chấp thuận như ngoại lệ?
7. **Ghi nhận vòng đời**: phiên bản, thời hạn, điều kiện rà soát, kế hoạch chuyển đổi và cách kết thúc ngoại lệ.
8. **Kiểm chứng sau triển khai**: theo dõi drift, lỗi, ticket hỗ trợ và mức độ sử dụng để xem quyết định có hiệu quả không.

Nếu cùng một ngoại lệ được nhiều nhóm yêu cầu, đó có thể là tín hiệu cần mở rộng golden path hoặc thêm profile chính thức. Nếu chỉ một nhóm cần và chi phí duy trì cao, có thể giữ nó ở phạm vi riêng với trách nhiệm được công bố.

## Đo lường chất lượng của golden path và mức tùy biến

Không nên chỉ đo số service được tạo từ template. Cần đánh giá cả khả năng đáp ứng nhu cầu, chi phí hỗ trợ và chất lượng vận hành.

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Adoption rate | Tỷ lệ nhóm hoặc service dùng golden path | Đánh giá mức phù hợp và khả năng tiếp cận |
| Completion rate | Tỷ lệ hành trình hoàn tất thành công | Phát hiện bước khó hoặc cấu hình gây lỗi |
| Time to first deploy | Thời gian từ khởi tạo tới lần triển khai đầu tiên | Đo hiệu quả lộ trình cho dịch vụ mới |
| Supported configuration ratio | Tỷ lệ service đang dùng cấu hình được hỗ trợ | Hiểu mức độ phân mảnh và phạm vi vận hành |
| Exception rate | Tỷ lệ yêu cầu cần ngoại lệ | Phát hiện khoảng trống của lộ trình |
| Fork and drift rate | Tỷ lệ fork hoặc cấu hình lệch chuẩn | Đánh giá chi phí nâng cấp và mức tùy biến ngoài hợp đồng |
| Support toil | Công sức hỗ trợ cho mỗi nhóm hoặc service | Xác định biến thể tạo gánh nặng vận hành |
| Upgrade adoption | Tỷ lệ service nâng cấp lên phiên bản còn hỗ trợ | Theo dõi khả năng duy trì và nhận bản vá |
| Policy compliance | Tỷ lệ service đáp ứng guardrail bắt buộc | Kiểm tra hiệu quả kiểm soát |
| Developer satisfaction | Mức hài lòng và phản hồi của người dùng | Hiểu lộ trình có giải quyết đúng công việc không |

Các chỉ số cần được xem cùng nhau. Adoption cao nhưng exception và support toil cũng tăng có thể cho thấy lộ trình dễ bắt đầu nhưng không đáp ứng được các trường hợp thực tế. Exception rate cao có thể chỉ ra thiếu profile, nhưng cũng có thể do nhóm chưa hiểu lựa chọn hiện có. Drift tăng có thể do extension contract khó dùng hoặc do nhóm phải fork để đáp ứng nhu cầu chưa được hỗ trợ.

Nên kết hợp dữ liệu định lượng với phỏng vấn và xem xét một số hành trình cụ thể. Mục tiêu là giảm thời gian và công sức của người dùng trong khi vẫn duy trì chất lượng mà nền tảng đã cam kết.

## Những sai lầm cần tránh

- **Khóa mọi lựa chọn**: lộ trình không đáp ứng được khác biệt thực tế và người dùng tìm cách đi vòng. Hãy cung cấp profile và tham số có nhu cầu rõ ràng.
- **Cho phép tùy biến không giới hạn**: số tổ hợp tăng nhanh, khó kiểm thử và không thể duy trì hỗ trợ. Hãy định nghĩa hợp đồng và giới hạn.
- **Nhầm cấu hình với extension**: một thay đổi hành vi có thể bị đưa vào trường cấu hình đơn giản mà không có contract thực thi. Hãy dùng extension point có version và quyền rõ ràng.
- **Để extension bỏ qua guardrail**: plugin hoặc hook có thể trở thành lối vượt kiểm soát. Hãy thực thi policy ở backend và giới hạn quyền của extension.
- **Fork template để sửa một giá trị nhỏ**: tạo thêm gánh nặng nhận bản vá. Hãy ưu tiên cấu hình hoặc module được hỗ trợ.
- **Không công bố phạm vi hỗ trợ**: người dùng không biết ai xử lý lỗi của biến thể. Hãy ghi rõ trách nhiệm và mức hỗ trợ.
- **Phê duyệt ngoại lệ vô thời hạn**: ngoại lệ trở thành cấu hình không chính thức và khó quản lý. Hãy gắn owner, thời hạn và kế hoạch rà soát.
- **Tự động nâng cấp mà không đánh giá tương thích**: thay đổi template có thể làm hỏng ứng dụng đang chạy. Hãy công bố migration và cho phép kiểm tra trước.
- **Đánh giá thành công chỉ bằng adoption**: nhiều người dùng chưa chắc đã có trải nghiệm tốt. Hãy theo dõi completion, thời gian, lỗi, drift và support toil.

## Checklist trước khi công bố mức tùy biến

- [ ] Golden path có trường hợp sử dụng, kết quả và cấu hình mặc định rõ ràng.
- [ ] Mọi trường cấu hình có kiểu, miền giá trị, giá trị mặc định và tác động được công bố.
- [ ] Profile đại diện cho nhu cầu thực tế và có giới hạn vận hành rõ.
- [ ] Extension point có contract, phiên bản, quyền tối thiểu, timeout và quy tắc lỗi.
- [ ] Guardrail bắt buộc được thực thi ở backend trên mọi lối vào.
- [ ] Ngoại lệ có lý do, owner, rủi ro, thời hạn và kế hoạch rà soát.
- [ ] Phạm vi hỗ trợ và trách nhiệm của đội nền tảng/nhóm phát triển được công bố.
- [ ] Có chính sách versioning, compatibility, deprecation và migration.
- [ ] Fork và drift có thể được nhận diện, truy vết và xử lý.
- [ ] Có chỉ số theo dõi adoption, completion, exception, support toil và policy compliance.

Một golden path bền vững cung cấp mặc định tốt, những lựa chọn có giới hạn và các điểm mở rộng được thiết kế có chủ đích. Khi nhóm hiểu rõ phần nào nằm trong hợp đồng hỗ trợ, họ có thể tùy biến để đáp ứng nhu cầu sản phẩm mà vẫn giữ được khả năng nâng cấp và vận hành. Đội nền tảng cũng có thể mở rộng lộ trình dựa trên bằng chứng, thay vì phải duy trì vô số biến thể không có ranh giới.
