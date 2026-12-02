# Quản lý phiên bản, nâng cấp và Fleet Automation

Datadog Agent là một thành phần vận hành lâu dài trên host, container hoặc nền tảng triển khai. Nó cần được cập nhật để nhận bản sửa lỗi, cải thiện khả năng thu thập và đáp ứng các thay đổi của hệ điều hành, integration cùng môi trường mạng. Tuy nhiên, nâng cấp Agent cũng là một thay đổi trên đường quan sát: dữ liệu có thể gián đoạn, cấu hình có thể không còn phù hợp hoặc mức sử dụng tài nguyên có thể thay đổi.

Quản lý phiên bản tốt cần trả lời được ba câu hỏi: phiên bản nào đang chạy, vì sao chọn phiên bản đích và bằng chứng nào cho thấy nâng cấp thành công. Fleet Automation giúp có góc nhìn tập trung về đội Agent trong Datadog và hỗ trợ quá trình quản lý theo những khả năng tài khoản cùng triển khai cung cấp. Nó cần được sử dụng cùng quy trình triển khai, quyền, kiểm chứng dữ liệu và phương án khôi phục.

## 1. Những phiên bản nào cần được quản lý?

Một hệ thống quan sát thường có nhiều thành phần được phát hành độc lập.

| Thành phần | Ví dụ phạm vi | Vì sao cần phân biệt? |
| --- | --- | --- |
| Datadog Agent | Gói trên máy hoặc image Agent | Quyết định khả năng và hành vi của các thành phần Agent trong bản triển khai |
| Integration/check | Check hoặc gói tích hợp Agent sử dụng | Có thể có phiên bản và yêu cầu riêng; không suy từ tên integration |
| Thư viện tracing | Thư viện được nạp trong ứng dụng | Nâng Agent không tự thay thư viện đã đóng gói trong ứng dụng |
| Profiler hoặc instrumentation | Thành phần theo runtime và cách triển khai | Khả năng hỗ trợ phụ thuộc cả runtime lẫn thành phần thực tế |
| Cluster Agent nếu sử dụng | Thành phần ở cấp cluster | Có vai trò và vòng đời triển khai khác Agent trên từng node |
| Helm chart hoặc công cụ đóng gói | Mẫu tạo tài nguyên triển khai | Phiên bản chart không phải chính là phiên bản image Agent |
| Hệ điều hành và runtime | OS, kiến trúc, Java, Node.js hoặc runtime khác | Tạo nền tương thích để thành phần quan sát hoạt động |

Ví dụ, cập nhật chart có thể thay cách tạo workload hoặc giá trị mặc định dù image Agent được giữ nguyên. Ngược lại, đổi image Agent trong một chart cố định có thể cập nhật tiến trình mà không đổi các tài nguyên khác. Cần ghi nhận đúng lớp thay đổi.

### 1.1. Phiên bản mong muốn và phiên bản quan sát được

- **Phiên bản mong muốn:** phiên bản được khai báo trong nguồn cấu hình hoặc kế hoạch triển khai.
- **Phiên bản quan sát được:** phiên bản tiến trình thực sự đang chạy và được xác minh.

Một repository đã đổi phiên bản chưa chứng minh toàn bộ fleet đã được cập nhật. Một package đã được cài cũng cần được đối chiếu với tiến trình sau khi áp dụng thay đổi. Một image trong manifest có thể chưa đến mọi pod nếu rollout chưa hoàn thành.

Hai trạng thái phải được so sánh theo từng nhóm tài nguyên, không chỉ theo một con số tổng.

### 1.2. Ghi cả nguồn quản lý

Một Agent có thể được quản lý bởi package manager, công cụ cấu hình máy, image container, chart, operator hoặc một cơ chế triển khai khác. Nguồn quản lý quyết định nơi cần sửa và cách giữ thay đổi sau khi tài nguyên được tạo lại.

Nâng cấp thủ công một máy đang được công cụ cấu hình kiểm soát có thể bị đưa về phiên bản cũ. Tương tự, đổi image trực tiếp trên workload có thể bị hệ thống GitOps khôi phục theo manifest hiện có.

## 2. Kiểm kê fleet trước khi lên kế hoạch

Fleet là tập các Agent mà nhóm có trách nhiệm vận hành. Trước khi nâng cấp, cần biết không chỉ số Agent mà cả sự khác biệt giữa các nhóm.

Một danh mục tối thiểu có thể gồm:

| Thuộc tính | Mục đích |
| --- | --- |
| Định danh tài nguyên | Nối Agent với host, node, container hoặc phạm vi triển khai |
| Organization và site | Xác định nơi dữ liệu được gửi và nơi quản lý |
| `env`, region, cluster, chủ sở hữu | Chia nhóm triển khai và tìm người chịu trách nhiệm |
| Phiên bản Agent đang chạy | Xác định mức lệch và các nhóm cần cập nhật |
| OS và kiến trúc | Kiểm tra hỗ trợ và chọn gói/image phù hợp |
| Các tín hiệu đang bật | Biết cần kiểm chứng metrics, logs, traces hoặc khả năng nào |
| Integration quan trọng | Tạo danh sách kiểm tra tương thích và dữ liệu |
| Nguồn quản lý cấu hình | Xác định nơi thay đổi bền vững |
| Lần thấy dữ liệu gần nhất | Phân biệt Agent đang hoạt động với thông tin đã cũ |
| Lý do ngoại lệ | Giải thích vì sao một nhóm chưa theo phiên bản chung |

### 2.1. Không chỉ nhìn phiên bản phổ biến nhất

Một fleet có phần lớn Agent mới nhưng còn vài máy cũ có thể vẫn chứa rủi ro đáng kể nếu các máy đó phục vụ workload quan trọng. Cần xem mức độ quan trọng, khả năng tương thích và tình trạng hỗ trợ của từng nhóm.

Một nhóm bị bỏ quên có thể không còn gửi dữ liệu nên không xuất hiện trong góc nhìn mới nhất. Vì vậy, danh sách trong nền tảng quan sát nên được đối chiếu với danh mục tài nguyên hoặc hệ thống triển khai. Khả năng nhìn thấy telemetry không tự chứng minh đã bao phủ mọi máy cần quản lý.

### 2.2. Xác minh trực tiếp một mẫu đại diện

Với cách cài Agent Linux thông dụng:

```bash
sudo datadog-agent version
sudo datadog-agent status
sudo datadog-agent configcheck
```

Các lệnh giúp kiểm tra phiên bản, trạng thái và cấu hình được nhận diện. Cách gọi có thể khác trên Windows hoặc trong container. Dùng công cụ phù hợp với bản triển khai thực tế.

Có thể đối chiếu thêm phiên bản gói hoặc image qua hệ thống triển khai. Nếu có sự khác biệt giữa dữ liệu quản lý và tiến trình, giải thích được sự khác biệt trước khi mở rộng thay đổi.

Đầu ra chẩn đoán có thể chứa ngữ cảnh cấu hình và hạ tầng. Khi đưa vào báo cáo, chỉ giữ nội dung cần thiết và kiểm tra thông tin trước khi chia sẻ.

## 3. Chọn phiên bản đích có căn cứ

### 3.1. Những đầu vào cần kiểm tra

Một phiên bản đích cần được chọn dựa trên:

- Ghi chú phát hành và thay đổi hành vi liên quan.
- Tình trạng hỗ trợ của hệ điều hành, kiến trúc và môi trường triển khai.
- Những integration và khả năng quan sát đang dùng.
- Các bản sửa lỗi mà hệ thống cần.
- Thay đổi về cấu hình, giá trị mặc định, metric hoặc tag có thể ảnh hưởng vận hành.
- Yêu cầu tương thích với thành phần liên quan.
- Phương thức nâng cấp và khôi phục được hỗ trợ.

Không chọn phiên bản chỉ vì nó là số lớn hơn hoặc vì một máy khác đã nâng cấp thành công. Một fleet có nhiều OS, runtime và integration cần phạm vi đánh giá tương ứng.

### 3.2. Thay đổi lớn, nhỏ và bản sửa lỗi

Số phiên bản thường thể hiện các cấp phát hành, nhưng không nên dùng tên cấp phát hành thay thế việc đọc thay đổi. Một bản sửa lỗi vẫn có thể ảnh hưởng cấu hình hoặc đường thu thập quan trọng đối với một hệ thống cụ thể.

Với thay đổi lớn hoặc khoảng nhảy dài, cần kiểm tra hướng dẫn chuyển đổi và những phiên bản trung gian nếu được yêu cầu. Không giả định mọi phiên bản cũ đều có thể đi thẳng đến mọi phiên bản mới bằng cùng một quy trình.

### 3.3. Đặt phiên bản đích rõ ràng trong một đợt triển khai

Một đợt nâng cấp nên có phiên bản hoặc artifact xác định, thay vì mỗi tài nguyên tự lấy một bản khác nhau vào thời điểm nó khởi động.

Với container, có thể quản lý tag phiên bản và digest theo cơ chế phát hành của tổ chức. Với package, lưu đúng phiên bản gói và thông tin kho được sử dụng. Với chart, ghi cả phiên bản chart và image Agent thực tế.

Việc cố định giúp tái tạo và điều tra, nhưng cũng cần quy trình xem lại để không giữ mãi một bản đã có vấn đề hoặc hết phù hợp.

## 4. Chuẩn bị trước khi nâng cấp

### 4.1. Chụp baseline có ý nghĩa

Baseline là tình trạng trước thay đổi, dùng làm mốc so sánh. Các nhóm dữ liệu hữu ích gồm:

| Nhóm | Ví dụ cần ghi nhận |
| --- | --- |
| Sức khỏe Agent | Check lỗi, restart, lỗi gửi và trạng thái thành phần |
| Tài nguyên Agent | CPU, bộ nhớ, hàng đợi hoặc tài nguyên liên quan theo khả năng quan sát |
| Độ liên tục dữ liệu | Nguồn quan trọng còn dữ liệu mới, độ trễ tiếp nhận |
| Chất lượng ngữ cảnh | Host, service, env, version và những tag dùng cho truy vấn |
| Khối lượng | Lượng logs, số series hoặc dữ liệu đại diện phù hợp |
| Ứng dụng được quan sát | Lưu lượng, lỗi, độ trễ để nhận biết tác động ngoài Agent |

Baseline cần cùng phạm vi và khoảng thời gian đủ có hoạt động đại diện. Một hệ thống không có traffic lúc kiểm tra sẽ không cho biết APM hoặc đường log nghiệp vụ còn hoạt động sau nâng cấp.

### 4.2. Kiểm tra cấu hình và bí mật

Lưu nguồn cấu hình có thể khôi phục: `datadog.yaml`, cấu hình integration, tham số triển khai và những phần được sinh từ hệ thống quản lý. Dùng cơ chế quản lý phiên bản hoặc snapshot phù hợp thay vì tạo các bản YAML phụ trong thư mục Agent có thể nạp.

Ghi tham chiếu đến bí mật, không đưa giá trị khóa vào báo cáo nâng cấp. Xác nhận phiên bản mới vẫn nhận được các bí mật cần thiết theo đường triển khai.

### 4.3. Kiểm tra mạng và artifact

Quy trình nâng cấp có thể cần tải gói hoặc image từ nguồn khác với endpoint gửi telemetry. Một Agent hiện tại gửi dữ liệu tốt không chứng minh máy đó tải được artifact mới.

Cần xác nhận:

- Nguồn gói hoặc registry được sử dụng.
- Quyền và kết nối đến nguồn đó.
- Cách xác thực tính toàn vẹn hoặc nguồn gốc theo cơ chế được dùng.
- Dung lượng cùng tài nguyên cần cho thay đổi.
- Proxy, CA và chính sách mạng có ảnh hưởng đến quá trình tải hoặc sau khi khởi động lại không.

### 4.4. Xác định tác động gián đoạn

Nâng cấp có thể khởi động lại tiến trình hoặc thay container. Trong thời gian đó, khả năng thu thập hay tiếp nhận cục bộ có thể gián đoạn tùy kiến trúc.

Không giả định mọi thư viện, Agent và collector đều lưu bền vững toàn bộ dữ liệu chờ gửi. Cần hiểu giới hạn bộ đệm, retry và hành vi khi tiến trình dừng. Với workload quan trọng, kế hoạch phải phản ánh khả năng có một khoảng thiếu hoặc dữ liệu đến muộn.

## 5. Triển khai theo từng nhóm

```mermaid
flowchart LR
    L[Lab và môi trường thử] --> C[Nhóm canary đại diện]
    C --> W[Những nhóm mở rộng có giới hạn]
    W --> F[Phần fleet còn lại]
    C --> E[Đánh giá tiêu chí]
    W --> E
    E -->|Đạt| W
    E -->|Không đạt| S[Dừng mở rộng và xử lý]
```

Sơ đồ mô tả nguyên tắc chia đợt. Tránh để vòng triển khai tiếp tục chỉ vì tác vụ cài đặt đã trả thành công.

### 5.1. Thử ở môi trường ngoài production

Kiểm tra những đường dữ liệu và integration đại diện. Nếu môi trường thử không có cùng kiểu workload, ghi rõ giới hạn: kiểm tra đó xác nhận một phần nhưng chưa đại diện mọi đặc điểm production.

Một bài thử có thể tạo request, ghi log tổng hợp và chạy các check quan trọng để quan sát dữ liệu mới. Không cần tạo tải lớn chỉ để có biểu đồ; cần đúng loại hành vi mà thay đổi có thể ảnh hưởng.

### 5.2. Chọn canary đại diện

Canary là một nhóm nhỏ được nâng trước để phát hiện vấn đề với phạm vi ảnh hưởng giới hạn. Nhóm này nên đại diện cho các khác biệt quan trọng như OS, kiến trúc, loại triển khai hoặc integration.

Một máy ít quan trọng nhưng không có traffic và không có check nào không phải phép kiểm chứng tốt cho cả fleet. Có thể cần nhiều nhóm canary nhỏ cho các kiểu môi trường khác nhau.

### 5.3. Đặt thời gian quan sát theo hoạt động

Không có một số phút phù hợp cho mọi hệ thống. Khoảng quan sát cần đủ để:

- Agent khởi động và ổn định.
- Các check theo lịch đã chạy.
- Dữ liệu quan trọng đã đến và có thể truy vấn.
- Có traffic hoặc công việc đại diện.
- Những tác vụ theo chu kỳ liên quan đã có cơ hội hoạt động.

Nếu một check quan trọng chỉ chạy thưa, cần kiểm chứng riêng thay vì kết luận sau một khoảng ngắn không có lỗi.

### 5.4. Tiêu chí dừng phải được xác định trước

Ví dụ tiêu chí cần điều chỉnh theo hệ thống:

| Tiêu chí | Ý nghĩa |
| --- | --- |
| Agent không khởi động ổn định | Dừng mở rộng để kiểm tra gói, quyền, cấu hình hoặc tương thích |
| Check quan trọng chuyển sang lỗi mới | Kiểm tra nguyên nhân và tác động đến khả năng quan sát |
| Nguồn dữ liệu quan trọng mất ngoài khoảng dự kiến | Điều tra tuyến thu thập, gửi và truy vấn |
| CPU/bộ nhớ Agent tăng bất thường so với tải tương đương | Kiểm tra thay đổi hành vi và ảnh hưởng lên host |
| Service/env/host đổi ngoài kế hoạch | Tránh mở rộng dữ liệu có danh tính sai |
| Khối lượng hoặc cardinality tăng không giải thích được | Kiểm tra cấu hình, mặc định và thu thập lặp |
| Ứng dụng bị ảnh hưởng | Ưu tiên giảm tác động, xem xét quan hệ với thay đổi |

Ngưỡng cụ thể phải xuất phát từ baseline và yêu cầu vận hành. Tăng một tỷ lệ nhỏ trên một giá trị rất thấp có thể không đáng kể, trong khi mất dữ liệu của một nguồn duy nhất nhưng quan trọng lại cần dừng ngay.

## 6. Xác nhận sau nâng cấp

### 6.1. Kiểm tra tầng triển khai

- Package hoặc image là bản đã duyệt.
- Tiến trình/container đang chạy ổn định.
- Cấu hình thực tế và bí mật được cấp đúng.
- Không còn nhóm tài nguyên bị kẹt ở trạng thái triển khai lỗi ngoài kế hoạch.

### 6.2. Kiểm tra tầng Agent

- Phiên bản tiến trình khớp đích.
- Những thành phần cần thiết được bật.
- Check quan trọng chạy và không có lỗi mới chưa giải thích.
- Bộ thu thập logs đọc được nguồn.
- Các tuyến gửi không có lỗi kéo dài hoặc backlog tăng ngoài dự kiến.

### 6.3. Kiểm tra tầng dữ liệu

- Metrics mới có đơn vị, tag và phạm vi phù hợp.
- Logs mới có timestamp, service, môi trường và nội dung dự kiến.
- Traces mới xuất hiện theo chính sách thu thập/lưu giữ đang áp dụng.
- Profiles hoặc khả năng khác hoạt động nếu chúng thuộc phạm vi nâng cấp.
- Dashboard và monitor quan trọng vẫn truy vấn đúng.

Dữ liệu cũ trong một cửa sổ dài có thể che đi việc nguồn mới đã ngừng. Khi xác nhận, chọn khoảng sau thay đổi và một phép thử có thể nhận diện.

### 6.4. Kiểm tra khối lượng và ngữ nghĩa

Một biểu đồ tăng sau nâng cấp có thể do hệ thống có tải cao hơn, dữ liệu đầy đủ hơn hoặc cách thu thập thay đổi. Không kết luận từ một đường số liệu đơn lẻ.

So sánh cùng lưu lượng, cùng nhóm tài nguyên và cùng phép tổng hợp. Nếu tên hoặc tag metric thay đổi, cần cập nhật đối tượng phụ thuộc theo kế hoạch, tránh giữ một monitor không còn đọc được nguồn.

## 7. Fleet Automation trong quy trình quản lý

### 7.1. Góc nhìn tập trung về đội Agent

Fleet Automation cung cấp một nơi trong Datadog để làm việc với tập Agent và thông tin triển khai mà nền tảng quan sát được. Nó giúp các công việc như kiểm tra phân bố phiên bản, tìm nhóm khác biệt, xem tình trạng Agent hoặc integration theo dữ liệu và khả năng có sẵn.

Khả năng hiển thị cùng các hành động quản lý phụ thuộc vào phiên bản Agent, hệ điều hành, phương thức triển khai, quyền người dùng, thiết lập tài khoản và tính năng được hỗ trợ. Cần kiểm tra điều kiện thực tế trước khi thiết kế một quy trình dựa vào một hành động cụ thể.

### 7.2. Ba mức việc cần phân biệt

| Mức | Câu hỏi |
| --- | --- |
| Quan sát | Tôi có thấy Agent, phiên bản, tình trạng và thông tin đủ mới không? |
| Lựa chọn phạm vi | Tôi có xác định đúng tập Agent cần thay đổi không? |
| Thực thi quản lý | Những Agent đó có hỗ trợ thao tác từ xa và người thực hiện có quyền không? |

Nhìn thấy một Agent không đồng nghĩa có quyền hoặc khả năng nâng cấp nó từ giao diện. Một Agent có thể hiển thị nhưng vẫn cần được cập nhật qua package manager, chart hoặc công cụ cấu hình đang quản lý nó.

### 7.3. Kiểm tra điều kiện của quản lý từ xa

Với những môi trường hỗ trợ thao tác quản lý từ xa trong Fleet Automation, cần xác nhận:

- Phiên bản và kiểu triển khai nằm trong phạm vi hỗ trợ.
- Các thiết lập quản lý hoặc cấu hình từ xa cần thiết đã được bật theo hướng dẫn áp dụng.
- Agent có thể nhận hoặc kiểm tra thông tin điều khiển qua đường mạng cần thiết.
- Quyền của người dùng và danh tính thực thi phù hợp.
- Tác vụ có phạm vi, trạng thái và kết quả có thể theo dõi.
- Công cụ quản lý cấu hình khác không đưa Agent về trạng thái trái với thay đổi.

Remote Configuration, khả năng nhìn thấy fleet và hành động nâng cấp từ xa có quan hệ trong một số triển khai nhưng không nên được coi là cùng một công tắc. Bật một khả năng chưa tự chứng minh mọi thao tác còn lại được hỗ trợ hoặc đã được cấp quyền.

### 7.4. Phạm vi chọn là một phần của thay đổi

Trước khi thực hiện hành động, kiểm tra bộ lọc, số lượng tài nguyên, môi trường và chủ sở hữu. Một bộ lọc rộng hoặc tag thiếu có thể làm tập được chọn khác dự kiến.

Có thể ghi lại phạm vi bằng các thuộc tính ổn định, chẳng hạn `env:lab`, một cluster cụ thể hoặc nhóm canary đã thống nhất. Đối chiếu danh sách thực tế thay vì chỉ dựa trên tên tác vụ.

Nếu một phần Agent không có tag cần thiết, cần xử lý khoảng trống danh mục đó; không bỏ qua chúng rồi coi fleet đã hoàn tất nâng cấp.

### 7.5. Trạng thái tác vụ và sức khỏe dữ liệu là hai kết quả

Một tác vụ từ xa có thể cho biết đang chờ, đang chạy, thành công hoặc thất bại theo cơ chế hỗ trợ. Kết quả thực thi cần được đối chiếu với phiên bản đang chạy và chất lượng telemetry.

Tác vụ báo thành công không thay thế các kiểm tra integration, logs, traces, tài nguyên và ngữ nghĩa dữ liệu. Tương tự, tác vụ thất bại một phần cần được phân loại theo từng Agent để biết tài nguyên nào đã thay đổi và tài nguyên nào chưa.

Nếu dừng mở rộng tác vụ, không mặc định mọi hành động đã bắt đầu đều được hoàn tác. Cần hiểu cơ chế hủy/dừng được hỗ trợ và xác minh trạng thái tài nguyên sau đó.

## 8. Quản lý nâng cấp trong các kiểu triển khai

| Kiểu triển khai | Nơi cần quản lý phiên bản | Điều cần chú ý |
| --- | --- | --- |
| Máy cài package | Nguồn cấu hình máy và package manager | Phiên bản gói, service restart, cấu hình và kho gói |
| Container độc lập | Định nghĩa container/image | Tag hoặc digest, volume cấu hình, secret và quá trình tạo lại |
| Kubernetes | Chart/operator/manifest hoặc nguồn GitOps | Agent trên node, Cluster Agent nếu có, chiến lược rollout và phiên bản image thực tế |
| Image máy chuẩn | Quy trình build image và triển khai máy | Máy cũ có được thay thế hay vẫn giữ Agent cũ |
| Quản lý từ xa được hỗ trợ | Tác vụ quản lý cùng nguồn cấu hình chuẩn | Điều kiện hỗ trợ, quyền, phạm vi và tránh xung đột bộ điều khiển |

Không dùng một cơ chế cập nhật trực tiếp làm thay đổi tạm thời nếu hệ thống khác vẫn duy trì phiên bản cũ làm trạng thái mong muốn. Cần có một nguồn chuẩn hoặc quan hệ điều phối rõ ràng giữa các công cụ.

## 9. Thiết kế phương án khôi phục

Khôi phục có thể là đưa Agent về một bản trước đã kiểm chứng, sửa cấu hình để tiếp tục bản mới hoặc thay tài nguyên bằng artifact phù hợp. Lựa chọn phụ thuộc nguyên nhân và khả năng được hỗ trợ.

### 9.1. Chuẩn bị trước thay đổi

Lưu hoặc xác định được:

- Phiên bản và artifact trước thay đổi.
- Nguồn cấu hình tương ứng.
- Quy trình cài hoặc triển khai lại.
- Các điều kiện tương thích và giới hạn downgrade nếu có.
- Người quyết định dừng hoặc khôi phục.
- Tín hiệu chứng minh đã khôi phục thành công.

Không mặc định rằng mọi downgrade đều được hỗ trợ hoặc trạng thái tạo bởi bản mới luôn đọc được ở bản cũ. Cần kiểm tra hướng dẫn tương ứng với khoảng phiên bản và cách triển khai.

### 9.2. Giữ ngữ nghĩa trạng thái thu thập

Agent có thể duy trì trạng thái phục vụ thu thập, chẳng hạn vị trí đọc nguồn log hoặc dữ liệu nội bộ theo thành phần. Xóa hoặc thay trạng thái tùy ý có thể làm dữ liệu bị đọc lại, bỏ sót hoặc gây hành vi không mong muốn.

Khôi phục nên đi theo quy trình có hiểu biết về trạng thái. Không coi việc xóa thư mục dữ liệu Agent là bước mặc định để chữa mọi lỗi nâng cấp.

### 9.3. Kiểm tra sau khôi phục

Lặp lại kiểm chứng phiên bản, check, nguồn logs và dữ liệu mới. Một tiến trình đã quay lại số phiên bản trước nhưng dùng cấu hình khác vẫn chưa trở lại trạng thái ban đầu.

Ghi lại khoảng thời gian có thể thiếu hoặc trùng dữ liệu, cùng ảnh hưởng lên dashboard và monitor. Điều này giúp người điều tra sau đó đọc lịch sử chính xác hơn.

## 10. Một bản kế hoạch nâng cấp có thể xem xét

Ví dụ dưới đây là tài liệu quy trình, không phải schema của Fleet Automation hay cấu hình chạy trực tiếp:

```yaml
change:
  owner: observability-team
  target_agent_version: "<VERSION_DA_DUYET>"
  configuration_revision: "<REVISION_CAU_HINH>"
  scope:
    env: lab
    rollout_group: canary

validation:
  - observed_version_matches_target
  - required_integrations_healthy
  - new_logs_visible
  - new_traces_visible_when_enabled
  - resource_usage_within_agreed_range
  - required_tags_unchanged

stop_conditions:
  - critical_telemetry_missing
  - repeated_agent_crash
  - unexplained_resource_or_volume_increase

recovery:
  artifact_reference: "<ARTIFACT_DA_KIEM_CHUNG>"
  configuration_reference: "<CAU_HINH_CO_THE_KHOI_PHUC>"
  owner: observability-team
```

Trong production, bổ sung nhóm tài nguyên, thứ tự triển khai, mốc kiểm tra và đường liên hệ thực tế. Tiêu chí nên có bằng chứng đo được, không chỉ mô tả “mọi thứ có vẻ ổn”.

## 11. Ví dụ: nâng cấp fleet có hai loại workload

Giả sử có một nhóm host chạy ứng dụng Java và một nhóm node phục vụ container. Cả hai dùng Datadog nhưng integration cùng cấu hình khác nhau.

### Trước nâng cấp

Nhóm lập danh sách Agent, phiên bản, OS, chủ sở hữu và các tín hiệu quan trọng. Fleet Automation giúp tìm phân bố phiên bản và các nhóm cần chú ý theo thông tin có sẵn. Danh sách được đối chiếu với hệ thống triển khai để phát hiện tài nguyên chưa được quan sát.

### Chọn canary

Một canary được chọn cho ứng dụng Java có traffic thử đại diện; một canary khác thuộc nhóm container. Kế hoạch kiểm tra Java gồm JVM/integration liên quan, logs và traces; nhóm container kiểm tra nhận diện workload, logs và dữ liệu tài nguyên.

### Triển khai và quan sát

Nhóm cập nhật nguồn quản lý đúng cho từng loại. Nếu dùng thao tác từ Fleet Automation ở một nhóm được hỗ trợ, kết quả tác vụ vẫn được đối chiếu với cấu hình chuẩn để tránh bị đưa về bản cũ.

Sau thay đổi, kiểm tra phiên bản tiến trình, trạng thái Agent, dữ liệu mới và tag. Một nhóm có metrics nhưng mất logs sẽ bị giữ lại để điều tra, không mở rộng chỉ vì số phiên bản đã đúng.

### Hoàn tất

Khi các tiêu chí đạt, mở rộng theo nhóm. Báo cáo cuối ghi số Agent đã đạt, nhóm còn ngoại lệ, lỗi đã xử lý và mốc dữ liệu có thể gián đoạn. Các ngoại lệ phải có chủ sở hữu và bước tiếp theo cụ thể.

## 12. Các lỗi thường gặp khi quản lý phiên bản

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Dùng phiên bản mới không xác định trong mỗi lần khởi động | Fleet khó tái tạo và so sánh | Ghi phiên bản/artifact đích cho từng đợt |
| Chỉ kiểm tra tác vụ cài thành công | Bỏ sót lỗi thu thập và dữ liệu | Xác nhận tiến trình, nguồn và dữ liệu mới |
| Canary không có workload đại diện | Lỗi chỉ xuất hiện khi mở rộng | Chọn canary theo khác biệt kỹ thuật và có hoạt động thật phù hợp |
| Nâng toàn bộ cùng lúc | Mở rộng phạm vi ảnh hưởng trước khi có bằng chứng | Chia nhóm và đặt tiêu chí dừng |
| Sửa ngoài nguồn quản lý chuẩn | Thay đổi bị ghi đè | Cập nhật đúng package/image/chart hoặc hệ thống cấu hình |
| Nhầm chart với Agent hoặc tracer | Đánh giá sai phiên bản đang chạy | Quản lý phiên bản từng thành phần |
| Coi thấy Agent trong fleet là có thể quản lý từ xa | Tác vụ không khả dụng hoặc không thực thi | Kiểm tra điều kiện hỗ trợ, quyền và thiết lập |
| Tin trạng thái dữ liệu cũ | Tưởng nguồn vẫn khỏe sau nâng cấp | Tạo và tìm dữ liệu sau mốc thay đổi |
| Không chuẩn bị khôi phục | Mất thời gian khi có lỗi | Chuẩn bị artifact, cấu hình và tiêu chí trước |
| Không xử lý ngoại lệ | Fleet bị phân mảnh lâu dài | Ghi lý do, chủ sở hữu và kế hoạch giải quyết |

## 13. Bài thực hành lập kế hoạch và nâng cấp có kiểm soát

Trong môi trường được phép, chọn một nhóm nhỏ Agent hoặc dùng tình huống thiết kế nếu chưa có quyền thực thi.

1. Lập danh sách phiên bản quan sát được, OS, kiểu triển khai và nguồn cấu hình.
2. Xác định các integration, logs, traces hoặc khả năng khác cần kiểm tra.
3. Chọn phiên bản đích dựa trên thông tin phát hành và tương thích thực tế.
4. Xác định artifact, cấu hình chuẩn và phương án khôi phục.
5. Ghi baseline cùng tiêu chí dừng có ý nghĩa với workload.
6. Chọn canary đại diện và mô tả cách tạo dữ liệu thử không nhạy cảm.
7. Nếu dùng Fleet Automation, xác nhận khả năng quan sát, lựa chọn phạm vi và quyền/thực thi từ xa riêng biệt.
8. Thực hiện hoặc mô phỏng từng nhóm triển khai, ghi kết quả theo từng tiêu chí.
9. Xác nhận phiên bản tiến trình và dữ liệu mới sau thay đổi.
10. Viết báo cáo phần hoàn tất, ngoại lệ, ảnh hưởng dữ liệu và bước tiếp theo.

Kết quả đạt yêu cầu khi có thể giải thích Agent nào đã đổi, đổi bằng nguồn quản lý nào, dữ liệu nào chứng minh nó vẫn hoạt động và cách xử lý nếu một nhóm không đạt. Fleet Automation phát huy giá trị trong một quy trình có danh mục rõ, phạm vi được kiểm tra và kết quả được đánh giá bằng sức khỏe thực tế của đường quan sát.