# Tổ chức widget, liên kết điều tra và dashboard mẫu

Một dashboard vận hành hữu ích cần giúp người đọc đi tiếp sau khi nhận ra một bất thường. Nếu tỷ lệ lỗi tăng, họ cần biết lỗi tập trung ở đâu, mở được traces hoặc logs trong đúng phạm vi, rồi ghi lại bằng chứng cho người cùng xử lý. Vị trí widget, tên nhóm và liên kết điều tra cùng tạo nên đường đi đó.

Bài này hướng dẫn tổ chức dashboard Datadog thành các nhóm có mục đích, nối widget với công cụ điều tra, và xây dựng mẫu có thể áp dụng cho nhiều dịch vụ. Ví dụ sử dụng một API quản lý tồn kho, đi từ tín hiệu ứng dụng đến hạ tầng và cơ sở dữ liệu. Các tên metric, tài nguyên và số liệu trong tình huống đều là dữ liệu minh họa; chúng không phải metric mặc định có sẵn trong mọi tài khoản Datadog.

Sau bài học, bạn có thể:

- Sắp xếp widget theo trình tự câu hỏi khi trực ca.
- Phân biệt nhóm hiển thị, tab, bản sao dashboard và Powerpack.
- Thiết kế liên kết giữ được dịch vụ, môi trường, nhóm dữ liệu và thời gian phù hợp.
- Dùng dashboard mẫu mà vẫn kiểm tra ý nghĩa truy vấn, đơn vị và phạm vi.
- Bàn giao dashboard cùng hướng dẫn điều tra đủ rõ để người khác sử dụng.

## 1. Bắt đầu từ một đường đi điều tra

Giả sử người trực nhận cảnh báo API tồn kho phản hồi chậm. Dashboard nên giúp trả lời theo thứ tự:

1. Mức ảnh hưởng hiện tại là gì: lượng request, lỗi, độ trễ?
2. Phạm vi nào bất thường: region, endpoint, phiên bản?
3. Dấu hiệu nằm ở xử lý trong ứng dụng hay một dependency?
4. Có tài nguyên nào bão hòa hoặc thay đổi triển khai đáng chú ý?
5. Cần mở bằng chứng chi tiết nào để kiểm tra giả thuyết?

Câu hỏi thứ nhất cần ít widget, dễ đọc. Câu hỏi thứ năm cần một liên kết tốt hơn là thêm hàng chục biểu đồ nhỏ. Một dashboard có thể chứa cả tổng quan và chi tiết, nhưng người đọc phải nhìn thấy điểm bắt đầu và biết khi nào chuyển sang Explorer.

```mermaid
flowchart TD
    A["Tác động: request, lỗi, độ trễ"] --> B["Khoanh vùng: region, endpoint, version"]
    B --> C["Traces: thời gian nằm ở span nào?"]
    B --> D["Logs: lỗi cụ thể thuộc nhóm nào?"]
    C --> E["Dependency và tài nguyên liên quan"]
    D --> E
    E --> F["Notebook: bằng chứng, giả thuyết, quyết định"]
```

Các mũi tên thể hiện hướng tìm kiếm do nhóm thiết kế. Chúng không có nghĩa chỉ cần đặt hai biểu đồ cạnh nhau là Datadog đã chứng minh quan hệ nhân quả giữa chúng.

Một tiêu chí thực dụng là: với mỗi widget quan trọng, người thiết kế phải hoàn thành được câu “Nếu giá trị này bất thường, tôi sẽ mở … để kiểm tra …”. Nếu chưa điền được phần sau, hãy xem lại mục đích widget.

## 2. Mỗi widget cần một mô tả sử dụng ngắn

Tên metric chưa đủ để giải thích một biểu đồ. Trước khi bố trí, ghi rõ hợp đồng sử dụng của từng widget: nó đo gì, trên tập dữ liệu nào, tổng hợp ra sao và hỗ trợ quyết định nào.

| Thành phần | Câu hỏi cần trả lời | Ví dụ cho API tồn kho |
| --- | --- | --- |
| Mục đích | Người đọc sẽ quyết định gì? | Có cần khoanh vùng endpoint chậm không? |
| Nguồn | Metrics, logs, traces hay nguồn khác? | Distribution do ứng dụng gửi |
| Tập dữ liệu | Chọn request nào, loại trừ gì? | HTTP request hoàn thành của inventory-api |
| Phạm vi | Những bộ lọc nào có hiệu lực? | env, service, region |
| Phép tính | Count, rate, percentile, sum hay average? | p95 của thời gian xử lý request |
| Đơn vị | Dữ liệu gốc và đơn vị hiển thị? | Giây, hiển thị tự động thành ms khi phù hợp |
| Thời gian | Theo dashboard hay khoảng riêng? | Theo khoảng thời gian chung |
| Chiều phân nhóm | Nhóm để so sánh điều gì? | region hoặc endpoint |
| Hành động tiếp theo | Mở đâu, kiểm tra điều gì? | Trace Explorer để xem span chờ database |
| Giới hạn | Giá trị không cho biết điều gì? | Không đo thời gian ở trình duyệt |

Không nhất thiết đặt toàn bộ bảng này lên màn hình. Những chi tiết ảnh hưởng trực tiếp đến cách đọc nên xuất hiện trong tiêu đề, ghi chú hoặc mô tả dashboard. Phần còn lại có thể nằm trong tài liệu của mẫu.

Ví dụ, “p95 latency” còn mơ hồ. “HTTP request duration p95 — server, seconds” chỉ rõ đối tượng và đơn vị hơn. Nếu biểu đồ chỉ chứa endpoint đọc tồn kho, tiêu đề cần thể hiện điều đó thay vì khiến người đọc hiểu là toàn bộ API.

Các widget Datadog cho phép chọn nguồn dữ liệu, cách hiển thị, đơn vị, thời gian và bổ sung ngữ cảnh. Những cấu hình này cần được xem như một phần ý nghĩa của widget. [Tài liệu Widgets](https://docs.datadoghq.com/dashboards/widgets/)

## 3. Dùng nhóm để tạo các bước đọc

### 3.1. Nhóm theo câu hỏi hoặc hành động

Một cách bố trí phổ biến là tách CPU, RAM, logs và traces thành bốn khối. Cách đó thuận tiện khi kiểm kê dữ liệu, nhưng người đang xử lý độ trễ thường phải nhảy qua nhiều khối mới kiểm tra được một giả thuyết.

Hãy cân nhắc nhóm theo công việc:

| Nhóm | Nội dung gợi ý | Khi nào người đọc đi tiếp? |
| --- | --- | --- |
| Tác động dịch vụ | Request rate, error ratio, latency, ghi chú phạm vi | Có dấu hiệu ảnh hưởng hoặc nhận cảnh báo |
| Khoanh vùng | Theo region, endpoint, version | Xác định được nhóm khác biệt |
| Dependency | Thời gian gọi database/cache/API khác | Có dấu hiệu chờ dependency |
| Tài nguyên | CPU, bộ nhớ, restart, pool hoặc queue phù hợp | Cần kiểm tra bão hòa hay thiếu năng lực |
| Bằng chứng và thao tác | Liên kết Explorer, runbook, Notebook | Cần xác nhận giả thuyết và ghi quyết định |

Đây là mẫu tổ chức để điều chỉnh theo hệ thống. Dịch vụ batch có thể ưu tiên tuổi của công việc cũ nhất và backlog, trong khi API đồng bộ ưu tiên lỗi và thời gian phản hồi.

Đặt các widget giúp đối chiếu cùng một giả thuyết gần nhau. Ví dụ, “request đang xử lý”, “số kết nối đang dùng” và “thời gian chờ lấy kết nối” tạo thành một nhóm điều tra pool. Chỉ đặt CPU cạnh latency vì cả hai có sẵn thường chưa đủ lý do.

### 3.2. Tạo Group widget trong Datadog

Group widget giữ các biểu đồ liên quan trong một khối, có tiêu đề riêng và có thể thu gọn. Có thể chọn nhiều widget bằng kéo chọn hoặc Shift + click, chọn Group, rồi chỉnh tên và kiểu phần đầu nhóm. Screenboard không hỗ trợ đặt widget vào Group. [Tài liệu Group Widget](https://docs.datadoghq.com/dashboards/widgets/group/)

Tên nhóm nên nói rõ bước đọc, chẳng hạn “02 — Region và endpoint bị ảnh hưởng”. Tránh các tên như “Other”, “More charts” hoặc “Metrics 2” vì người mới không biết khi nào cần mở chúng.

Khả năng thu gọn phù hợp với chi tiết ít dùng. Đừng để các tín hiệu cần xem ngay khi trực ca chỉ tồn tại trong một nhóm khó tìm. Nếu một nhóm dài đến mức phải cuộn nhiều lần, hãy cân nhắc tách theo câu hỏi hoặc đưa phần chuyên sâu sang dashboard khác.

### 3.3. Phân biệt Group và tab

Group giúp đặt các widget cạnh nhau trong một mạch đọc. Tab giúp chuyển giữa những phần nội dung lớn. Ví dụ:

- Tab “Vận hành” chứa tác động, khoanh vùng và đường dẫn điều tra.
- Tab “Tài nguyên” chứa các nhóm runtime, container và dependency.
- Tab “Hướng dẫn” chứa ý nghĩa chỉ số, quy tắc sử dụng và tài liệu.

Datadog hỗ trợ tạo tab và chuyển widget bằng Move to tab. Khi chuyển cả Group, các widget bên trong đi cùng nhóm. [Cấu hình Tabs](https://docs.datadoghq.com/dashboards/configure/#tabs)

Tab không sửa được vấn đề một dashboard có nhiều mục đích mâu thuẫn. Nếu một đối tượng chỉ cần kết quả kinh doanh hằng tuần còn đối tượng khác cần điều tra từng pod trong vài phút, hai dashboard có liên kết với nhau thường dễ duy trì hơn một dashboard chung quá lớn.

### 3.4. Thiết lập ngôn ngữ hiển thị nhất quán

Dùng cùng một màu cho cùng một region khi so sánh trên nhiều biểu đồ, nếu cấu hình cho phép. Dùng tiêu đề và alias dễ hiểu, đồng thời giữ đủ thông tin để biết series đại diện cho nhóm nào.

Tránh để màu đỏ vừa có nghĩa “region A” ở biểu đồ này, vừa có nghĩa “lỗi” ở biểu đồ bên cạnh mà không có chú giải. Các marker ngưỡng cần có đơn vị và ý nghĩa, ví dụ “Mốc tham khảo: 0,5 s”, thay vì chỉ một đường ngang không tên.

Căn thời gian giữa các biểu đồ đối chiếu. Nếu một widget cố ý dùng “7 ngày” còn phần còn lại dùng “15 phút”, ghi điều đó ngay trên widget hoặc trong nhóm. Người đọc cần nhận biết họ đang so hai bối cảnh khác nhau.

## 4. Dashboard mẫu: Inventory API — vận hành và điều tra

### 4.1. Bối cảnh và phạm vi

Inventory API phục vụ đọc và cập nhật tồn kho. Dịch vụ chạy ở hai region, gọi PostgreSQL và Redis. Nhóm muốn dùng một dashboard để nhận biết ảnh hưởng và đi tới công cụ điều tra phù hợp.

Mẫu có các lựa chọn chung:

| Biến | Tag dự kiến | Giá trị mẫu |
| --- | --- | --- |
| environment | env | prod, staging |
| application | service | inventory-api |
| location | region | ap-southeast-1, ap-northeast-1 |

Tên biến hiển thị và tag key không bắt buộc giống nhau. Nhóm cần ghi rõ ánh xạ này để người bảo trì hiểu các truy vấn. Không giả định rằng mọi metric database hoặc container đều có đủ ba tag trên.

Mỗi nguồn phải có quy tắc phạm vi riêng:

- Metrics ứng dụng: lọc env, service và region của API.
- Traces: chọn dịch vụ API ở môi trường tương ứng; dùng thuộc tính bổ sung chỉ khi đã được thu thập.
- Logs: cùng định danh dịch vụ, nhưng tên trường endpoint có thể khác metrics.
- Metrics hạ tầng: ánh xạ từ API sang workload hoặc tập host chứa API.
- Metrics database: ánh xạ từ dependency sang database instance hoặc cluster thực tế.

Việc đặt chung trên dashboard thể hiện rằng các nguồn có liên quan theo kiến trúc. Nó không tự sinh các tag còn thiếu hoặc tự nối được mọi metric với request.

### 4.2. Bố cục mẫu

```text
Inventory API — vận hành và điều tra
Phạm vi: environment | application | location
Mô tả: chủ sở hữu, ý nghĩa lỗi, khoảng thời gian, đường dẫn runbook

[01 — Tác động dịch vụ]
Request/s        Tỷ lệ lỗi        HTTP duration p95
Dòng thời gian request và lỗi     Dòng thời gian latency

[02 — Khoanh vùng]
So sánh theo region              Endpoint đáng chú ý
Ghi chú: xem cả số request, không chỉ tỷ lệ hoặc percentile

[03 — Dependency và khả năng xử lý]
Thời gian client span theo dependency
Pool đang sử dụng và thời gian chờ, nếu đã có dữ liệu
Các liên kết mở traces hoặc dashboard dependency

[04 — Tài nguyên workload]
CPU / memory / restart trong đúng workload
Ghi chú: phạm vi và hạn chế của dữ liệu runtime

[05 — Điểm vào điều tra]
Logs lỗi | Traces chậm | Workload | Database | Runbook | Notebook
```

Không cần buộc mọi hàng có cùng số widget. Biểu đồ có nhiều series cần không gian đủ rộng để đọc legend. Một ghi chú ngắn nhưng quan trọng nên dễ thấy hơn một hình trang trí lớn.

Mẫu không có sẵn ý nghĩa “chuẩn” cho lỗi. Trước khi dùng, nhóm phải xác định lỗi là HTTP 5xx, thất bại nghiệp vụ, request vượt thời gian hay một tập hợp khác. Nếu lấy lỗi nghiệp vụ chia cho tổng HTTP request trong khi một request có thể tạo nhiều sự kiện nghiệp vụ, kết quả không còn là tỷ lệ request lỗi.

### 4.3. Danh sách widget và đường đi tiếp

| ID | Widget | Câu hỏi | Phạm vi mặc định | Hành động khi bất thường |
| --- | --- | --- | --- | --- |
| W01 | Request rate | Lưu lượng có đổi không? | Theo các biến chung | Kiểm tra region và endpoint |
| W02 | Error ratio | Tỷ lệ request lỗi là bao nhiêu? | Cùng tập request với W01 | Mở logs/traces lỗi |
| W03 | HTTP duration p95 | Request phía server có chậm không? | Cùng API và region | Mở traces chậm |
| W04 | Request và lỗi theo thời gian | Lỗi bắt đầu lúc nào? | Thời gian chung | Zoom và đối chiếu thay đổi |
| W05 | So sánh region | Ảnh hưởng toàn bộ hay cục bộ? | Cùng env, service | Chọn region để điều tra |
| W06 | Endpoint theo lưu lượng và lỗi | Tuyến nào đáng chú ý? | Theo biến chung | Mở resource hoặc endpoint tương ứng |
| W07 | Dependency latency | API đang chờ thành phần nào? | Service và env đã chọn | Mở trace mẫu rồi dependency |
| W08 | Pool hoặc queue | Có dấu hiệu chờ tài nguyên nội bộ? | Ánh xạ vào runtime đúng | Kiểm tra cấu hình và mức đồng thời |
| W09 | Tài nguyên workload | Có bão hòa hay restart? | Workload chứa API | Mở container/host phù hợp |
| W10 | Notes and Links | Người đọc tiếp tục ở đâu? | Liên kết có mô tả phạm vi | Runbook và ghi nhận bằng chứng |

W08 chỉ xuất hiện nếu pool hoặc queue liên quan đã được đo. Một widget trống không nên mang tên “Healthy pool” hoặc một tên khiến người đọc hiểu là không có vấn đề.

W05 cũng cần một quyết định thiết kế rõ ràng. Nếu biến location đang chọn một region, một biểu đồ so sánh region có thể chỉ còn một series. Bạn có thể để nó tuân theo biến và ghi đúng ý nghĩa, hoặc cố ý để một widget so sánh toàn bộ region, với tiêu đề “Tất cả region — chỉ theo env và service”. Tránh ngoại lệ âm thầm.

### 4.4. Truy vấn minh họa

Giả sử ứng dụng đã gửi các metric sau với mô hình dữ liệu thống nhất:

| Metric minh họa | Kiểu dự kiến | Ý nghĩa |
| --- | --- | --- |
| lab.inventory.requests | COUNT | Số HTTP request hoàn thành |
| lab.inventory.failed_requests | COUNT | Số request hoàn thành được phân loại lỗi |
| lab.inventory.request_duration | DISTRIBUTION, đơn vị giây | Mỗi giá trị là thời gian một request |

Các request lỗi là tập con của request hoàn thành; cùng request chỉ được đếm một lần vào từng metric tương ứng. Cả ba dùng tag env, service, region và endpoint theo quy ước của nhóm.

Ví dụ metric query cho request rate và error rate:

```text
a = sum:lab.inventory.requests{$environment,$application,$location}.as_rate()
b = sum:lab.inventory.failed_requests{$environment,$application,$location}.as_rate()

Error ratio theo từng điểm thời gian:
100 * b / a
```

COUNT biểu thị số lượng trong khoảng, còn RATE biểu thị lượng trên mỗi giây; modifier cần phù hợp với cách metric được thu thập và cách muốn đọc biểu đồ. [Tài liệu Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/)

Tỷ lệ lỗi của toàn cửa sổ là tổng request lỗi chia tổng request trong cùng cửa sổ. Không lấy trung bình đơn giản của tỷ lệ từng region hoặc từng bucket để thay thế phép tính đó. Nếu nhóm dùng Query Value cho tỷ lệ toàn cửa sổ, cần cấu hình phép tổng hợp của các thành phần theo đúng định nghĩa và kiểm tra bằng dữ liệu đối chứng.

Với latency distribution có percentile query đã bật, truy vấn minh họa:

```text
p95:lab.inventory.request_duration{$environment,$application,$location}
```

Distribution hỗ trợ tính percentile trên tập giá trị được chọn. Không tạo “p95 toàn dịch vụ” bằng cách lấy trung bình các p95 của từng pod. [Tài liệu Distributions](https://docs.datadoghq.com/metrics/distributions/)

Ở đây, ví dụ chỉ trình bày nguồn và ý nghĩa truy vấn. Trước khi sử dụng trong tài khoản thực, cần thay metric bằng dữ liệu đang có, xác nhận kiểu, đơn vị, tag và cách tổng hợp. Copy đúng hình thức truy vấn nhưng sai mô hình dữ liệu vẫn cho kết quả gây hiểu nhầm.

### 4.5. Notes and Links mẫu

Một ghi chú gọn cho nhóm tác động có thể viết:

```markdown
**Phạm vi:** HTTP request hoàn thành của Inventory API.
**Lỗi:** request được ứng dụng phân loại lỗi theo quy ước của nhóm.
**Latency:** thời gian phía server, đơn vị gốc giây.
**Đọc tiếp:** tăng lỗi → logs/traces lỗi; tăng latency → traces chậm.
**Không có dữ liệu:** kiểm tra scope và đường thu thập trước khi kết luận.
```

Ghi chú này giúp người trực mới không cần nhớ toàn bộ quyết định khi thiết kế. Khi đổi định nghĩa lỗi, đổi cả truy vấn lẫn mô tả; một trong hai thay đổi riêng sẽ làm dashboard không còn tự giải thích được.

## 5. Thiết kế liên kết như một phần của widget

### 5.1. Liên kết tĩnh và liên kết theo ngữ cảnh

Liên kết tĩnh phù hợp với runbook, tài liệu sở hữu hoặc hướng dẫn sử dụng. Người đọc mở cùng một tài liệu bất kể chọn series nào.

Liên kết theo ngữ cảnh phù hợp với hành động như “Mở logs của nhóm đang chọn” hoặc “Mở host này”. Nó cần mang thông tin từ thao tác của người xem đến trang đích.

Ví dụ, nếu dashboard đang ở prod, region ap-northeast-1 và người đọc bấm vào endpoint cập nhật tồn kho, trang đích không nên mặc định quay về mọi dịch vụ trong một giờ gần nhất. Một liên kết mở đúng sản phẩm nhưng mất phạm vi vẫn buộc người trực dựng lại câu hỏi.

Một liên kết tốt có ba phần:

| Phần | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| Đích điều tra | Logs, traces, workload, database | Đích có dữ liệu phù hợp với giả thuyết không? |
| Ngữ cảnh được chuyển | env, service, region, endpoint | Trường nguồn và trường đích có cùng ý nghĩa không? |
| Khoảng thời gian | Thời điểm hoặc cửa sổ sự cố | Có đủ rộng để xem nguyên nhân và hậu quả không? |

### 5.2. Hành vi liên kết mặc định

Khi phù hợp, context link mặc định kết hợp bộ lọc widget, template variables và nhóm series được bấm. Với Timeseries hoặc Heatmap, liên kết mặc định dùng bucket thời gian của điểm dữ liệu; các widget khác dùng khoảng thời gian widget. [Tài liệu Context Links](https://docs.datadoghq.com/dashboards/guide/context-links/)

Điều này ảnh hưởng trực tiếp đến điều tra. Chẳng hạn một bucket hẹp chỉ chứa thời điểm lỗi HTTP, trong khi log kết nối lại database nằm ngay trước đó. Trang logs trống trong khoảng hẹp không đủ để kết luận ứng dụng không ghi log liên quan.

Sau khi mở liên kết, hãy nhìn lại cả truy vấn và thời gian trên trang đích. Nếu cần mở rộng, giữ nguyên nhóm đang điều tra, mở rộng có chủ đích và ghi nhận khoảng mới. Đừng vô tình so metric của năm phút với logs của một ngày rồi coi mọi kết quả là cùng sự cố.

### 5.3. Chọn ít liên kết, đặt tên theo hành động

Một widget latency có thể chỉ cần:

- “Traces chậm của phạm vi này”.
- “Dependency của dịch vụ”.
- “Runbook điều tra latency”.

Một widget lỗi có thể ưu tiên logs lỗi và traces lỗi. Không cần đưa mọi sản phẩm Datadog vào mọi widget. Danh sách ngắn giúp người đọc nhận ra đường đi phù hợp.

Nhãn “Open” hoặc “Details” không cho biết người đọc sẽ thấy gì. Nhãn “Logs lỗi — cùng scope” có ích hơn, nhưng chỉ dùng khi liên kết thực sự bảo toàn được scope đã hứa. Nếu cố ý bỏ endpoint vì nguồn đích không có trường tương ứng, mô tả ngoại lệ thay vì tạo cảm giác đã lọc đầy đủ.

### 5.4. Thêm custom context link

Trong phần chỉnh widget hỗ trợ tính năng này, mở Context Links, đặt Label và URL; có thể dùng trình thêm URL parameter. Các biến thường dùng gồm:

| Biến | Dữ liệu đưa vào liên kết |
| --- | --- |
| `{{$environment}}` | Cặp tag key và giá trị của biến dashboard |
| `{{$environment.value}}` | Chỉ giá trị của biến dashboard |
| `{{region.value}}` | Giá trị region của nhóm được bấm, khi truy vấn có nhóm đó |
| `{{timestamp_start}}`, `{{timestamp_end}}` | Khoảng thời gian của widget |
| `{{tags}}` | Tổ hợp ngữ cảnh theo cơ chế context link |

Datadog xử lý URL encoding cho context links. [Cấu hình và biến Context Links](https://docs.datadoghq.com/dashboards/guide/context-links/#context-links-variables)

Phân biệt rõ `{{$location.value}}` và `{{region.value}}`: biến đầu lấy lựa chọn dashboard có tên location; biến sau lấy region từ nhóm dữ liệu. Nếu dashboard đang chọn tất cả region, nhưng người đọc bấm một series cụ thể, hai nguồn ngữ cảnh này có thể khác nhau.

Không tự thay tên tag vào bất kỳ placeholder nào rồi mặc định nó tồn tại. Giá trị của nhóm chỉ có ý nghĩa khi widget thực sự group by trường đó. Truy vấn đã gộp toàn bộ host không cho bạn danh tính duy nhất của một host để mở.

### 5.5. Ví dụ liên kết tới trang điều tra nội bộ

Giả sử tổ chức có một trang nội bộ tự xây, nhận các tham số sau:

| Tham số của trang nội bộ | Quy ước do nhóm thiết kế |
| --- | --- |
| env | Tên môi trường |
| service | Tên API |
| region | Một region được bấm |
| from_ms, to_ms | Hai mốc epoch milliseconds |
| source | Tên nguồn mở liên kết để hỗ trợ điều tra |

Một mẫu URL có thể là:

```text
https://investigate.example.invalid/inventory?env={{$environment.value}}&service={{$application.value}}&region={{region.value}}&from_ms={{timestamp_start}}&to_ms={{timestamp_end}}&source=datadog-dashboard
```

Đây là ví dụ về hợp đồng của một trang nội bộ giả định, không phải URL API hoặc Explorer chuẩn của Datadog. Trang đích phải được xây dựng để hiểu đúng tham số và đơn vị thời gian. Domain example.invalid không đại diện cho một hệ thống thật.

Ở mẫu này, người xem chọn đúng một environment và một application; widget có group by region. Nếu muốn hỗ trợ chọn nhiều dịch vụ hoặc nhiều môi trường, nhóm phải định nghĩa cách biểu diễn danh sách ở trang đích. Không giả định chuỗi nhiều giá trị có thể dùng như một định danh đơn lẻ.

Thời gian trong custom link được khai báo bằng biến thời gian widget. Đừng mặc định nó giống hệt khoảng bucket của một liên kết mặc định khi bấm điểm trên Timeseries. Kiểm tra kết quả thực tế của đúng loại liên kết đang sử dụng.

### 5.6. Liên kết vào Explorer: bắt đầu từ một URL hoạt động

Với trang Datadog có nhiều tham số, cách dễ kiểm soát là:

1. Mở Explorer đích bằng giao diện và tạo truy vấn đúng cho một trường hợp cụ thể.
2. Đặt thời gian phù hợp, kiểm tra trang thực sự trả về dữ liệu mong muốn.
3. Sao chép URL hoạt động vào phần cấu hình liên kết.
4. Thay từng giá trị cố định bằng biến ngữ cảnh tương ứng.
5. Bấm từ widget và kiểm tra lại truy vấn, nhóm và thời gian ở trang đích.

Cách bắt đầu từ URL có sẵn được tài liệu Datadog mô tả cho các liên kết phức tạp. [Context Links — tạo cấu hình từ URL](https://docs.datadoghq.com/dashboards/guide/context-links/#bootstrap-context-link-with-copy-paste)

Tránh tự đoán mọi tham số đường dẫn Logs, APM hoặc một sản phẩm khác. Một URL mở được nhưng bỏ qua tham số không hợp lệ có thể nguy hiểm hơn một URL báo lỗi rõ ràng vì nó tạo cảm giác liên kết đang lọc đúng.

## 6. Ánh xạ ngữ cảnh giữa metrics, logs, traces và hạ tầng

### 6.1. Cùng tên không bảo đảm cùng ý nghĩa

Metrics ứng dụng có tag endpoint dạng tuyến chuẩn hóa, chẳng hạn `PUT /inventory/{sku}`. Logs có thể lưu `@http.route`, hoặc chỉ lưu URL cụ thể. Traces có thể dùng resource name theo quy tắc instrumentation.

Không nên lấy trực tiếp một giá trị rồi nhét sang trường khác khi chưa kiểm tra. Đặc biệt, URL cụ thể có query string không tương đương tuyến chuẩn hóa; truy vấn theo một trong hai có thể bỏ sót hoặc mở rộng dữ liệu không chủ ý.

Một bảng ánh xạ của mẫu nên đủ cụ thể:

| Ngữ cảnh | Nguồn dashboard | Nguồn đích | Quyết định của mẫu |
| --- | --- | --- | --- |
| Môi trường | env | env | Giữ nguyên sau khi xác minh tag thống nhất |
| Dịch vụ API | service | service trong logs/traces | Giữ tên API |
| Region | region | region hoặc thuộc tính tương ứng | Chỉ chuyển nếu đích có dữ liệu này |
| Endpoint | endpoint | route/resource | Cần quy tắc chuyển, không giả định tên giống nhau |
| Workload | Service → workload | kube deployment hoặc host scope | Dùng ánh xạ sở hữu |
| Database | Dependency được xác định | DB instance/cluster | Mở tài nguyên được trace chỉ ra |

Một mẫu dùng cho nhiều đội cần nêu những ánh xạ bắt buộc và phần nào do đội triển khai điền. Đây là điều kiện áp dụng mẫu, không phải một ghi chú phụ.

### 6.2. Đừng dùng service của API để lọc mọi dependency

Giả sử API có tag `service:inventory-api`, nhưng metric PostgreSQL dùng định danh database riêng. Nếu sao bộ lọc service của API vào mọi widget PostgreSQL, kết quả có thể trống.

Thiết kế một trong hai đường rõ ràng:

- Dashboard API cho biết dependency nào đáng điều tra, rồi liên kết sang dashboard database đã có scope thích hợp.
- Một nhóm database được nhúng vào dashboard API, nhưng có biến instance riêng và ghi chú ánh xạ từ API sang instance đó.

Không đổi tag service trên dữ liệu database chỉ để làm một mẫu hiển thị có vẻ đồng nhất. Tag cần giữ ý nghĩa của thành phần phát sinh dữ liệu.

### 6.3. Dữ liệu trống là một nhánh điều tra

Khi liên kết mở ra không có kết quả, lần lượt xem:

1. Có đang dùng đúng tài khoản, site và quyền xem nguồn dữ liệu không?
2. Khoảng thời gian có quá hẹp hoặc nằm ngoài dữ liệu còn truy vấn được không?
3. Biến dashboard có chuyển thành giá trị mong muốn không?
4. Trường lọc có thật trong nguồn đích và dùng đúng cú pháp không?
5. Nguồn đó có thu thập, sampling hoặc retention khác metric tổng quan không?

Không cần chạy hết mọi bước trong mọi tình huống; thứ tự này giúp phân biệt mất scope với thiếu dữ liệu. Đặc biệt, số request từ metric có thể bao phủ rộng hơn tập trace mẫu đang giữ lại. Không tìm thấy trace cho một nhóm request chưa đủ bác bỏ metric.

## 7. Tái sử dụng: preset, clone, copy widget hay Powerpack?

Bốn cách này giải quyết những nhu cầu khác nhau.

| Cách dùng | Phù hợp khi | Trách nhiệm của người áp dụng |
| --- | --- | --- |
| Dashboard preset | Muốn khám phá nhanh một integration hoặc tính năng | Kiểm tra dữ liệu thực tế, đơn vị và ý nghĩa |
| Clone dashboard | Muốn một dashboard mới phát triển độc lập | Sở hữu cấu hình và bảo trì bản sao |
| Copy widget | Muốn lấy một biểu đồ cụ thể vào mạch đọc khác | Điều chỉnh scope, thời gian, ghi chú và liên kết |
| Powerpack | Muốn nhiều dashboard dùng một khối kiến thức chung | Quản trị bản dùng chung và các đầu vào cấu hình |

### 7.1. Bắt đầu từ preset hoặc một dashboard tương tự

Tìm dashboard preset của integration đang dùng giúp nhận biết những tín hiệu có sẵn. Datadog cũng hỗ trợ clone thành bản sao không liên kết với dashboard nguồn; có thể copy/paste widget giữa dashboard hoặc export dữ liệu từ một số trang sản phẩm sang dashboard. [Getting Started with Dashboards](https://docs.datadoghq.com/getting_started/dashboards/)

Một quy trình áp dụng mẫu hợp lý:

1. Chọn phần trả lời đúng câu hỏi vận hành.
2. Xác nhận metric thực sự có trong môi trường đích.
3. Loại widget không có vai trò trong đường điều tra.
4. Chỉnh scope và mapping của nguồn dữ liệu.
5. Kiểm tra tên, đơn vị, thời gian và liên kết sau khi sao chép.
6. Ghi chủ sở hữu mới của dashboard.

Clone không giải quyết việc cập nhật nội dung đồng loạt. Nếu đội nền tảng thay một quy tắc đọc trên dashboard nguồn, đừng mong các dashboard clone tự nhận thay đổi.

Tương tự, copy một widget có thể mang theo bộ lọc cố định từ dashboard cũ. Ví dụ một biểu đồ đẹp của staging không trở thành biểu đồ prod chỉ vì được dán vào dashboard có tiêu đề prod.

### 7.2. Powerpack là khối widget dùng chung

Powerpack là nhóm widget được đóng gói để tái sử dụng. Có loại preset do Datadog tạo và loại custom trong tổ chức. Có thể tạo từ Group hiện có; sau khi lưu, Group nguồn trở thành một instance. Sửa định nghĩa Powerpack đồng bộ tới các dashboard đang dùng nó. Powerpack không được hỗ trợ trên screenboard. [Tài liệu Powerpack Widget](https://docs.datadoghq.com/dashboards/widgets/powerpack/)

Ví dụ, đội runtime có thể duy trì một Powerpack “JVM pool và tài nguyên”. Đội Inventory đặt một instance vào dashboard API, đội Catalog đặt một instance khác vào dashboard của họ. Mỗi nơi chọn scope liên quan, còn ý nghĩa và cách trình bày chung do đội sở hữu Powerpack duy trì.

Lợi ích đi kèm phạm vi ảnh hưởng lớn hơn. Việc đổi từ “số kết nối đang dùng” sang “phần trăm sử dụng” phải đi cùng tên, đơn vị và hướng dẫn đọc. Một thay đổi nhỏ trong khối dùng chung có thể làm người trực ở nhiều đội hiểu sai nếu ý nghĩa không được giữ rõ ràng.

### 7.3. Tách cấu hình instance khỏi sửa bản dùng chung

Một instance có thể dùng bộ lọc cấu hình riêng hoặc nhận điều khiển từ template variables của dashboard. Các lựa chọn hiển thị của instance không phải toàn bộ định nghĩa dùng chung. Có thể detach để ngắt liên kết với Powerpack. Trước khi xác nhận cập nhật, đọc kỹ phạm vi instance bị ảnh hưởng. [Sử dụng và cập nhật Powerpack](https://docs.datadoghq.com/dashboards/widgets/powerpack/#using-powerpacks)

Ví dụ thiết kế:

| Tham số | Cách điều khiển đề xuất | Lý do |
| --- | --- | --- |
| environment | Biến chung của dashboard | Chuyển prod/staging đồng bộ với phần ứng dụng |
| runtime_service | Giá trị instance hoặc ánh xạ rõ | Tên runtime có thể khác tên API |
| cluster | Giá trị instance | Giới hạn khối vào tài nguyên đã biết |
| location | Chỉ nối biến chung nếu cùng ý nghĩa | Tránh nhầm app region và cluster region |

Nếu một đội cần thay đổi sâu cách đo hoặc nội dung để phù hợp với mô hình riêng, hãy đánh giá tạo khối khác hoặc detach có chủ đích. Một khối dùng chung với quá nhiều nhánh ngoại lệ sẽ khó hiểu hơn vài khối nhỏ có trách nhiệm rõ.

### 7.4. Mô tả một Powerpack đủ để người khác dùng

Khối dùng chung nên giải thích được dữ liệu, đầu vào và giới hạn của chính nó. Tài liệu Datadog khuyến nghị nội dung tự giải thích bằng tiêu đề rõ, Notes và marker; tên, mô tả và danh mục tìm kiếm giúp người khác tìm thấy Powerpack. Các biến cấu hình giúp người dùng áp dụng vào phạm vi của họ. [Hướng dẫn thiết kế Powerpack](https://docs.datadoghq.com/dashboards/guide/powerpacks-best-practices/)

Một mô tả mẫu do nhóm tự xây có thể là:

```text
Tên: API connection pool
Mục đích: nhận biết sử dụng và thời gian chờ pool của một runtime.
Đầu vào: environment, runtime_service, pool_name.
Điều kiện: đã thu thập metric pool cùng đơn vị và tag theo quy ước.
Ngoại lệ: không suy ra sức khỏe database chỉ từ mức dùng pool.
Đọc tiếp: traces chậm và dashboard database liên quan.
Chủ sở hữu: đội runtime.
```

Đây là bản mô tả thiết kế để điều chỉnh vào các trường và ghi chú phù hợp trong giao diện, không phải payload gửi trực tiếp vào API.

## 8. Một quy trình xây dựng dashboard có thể bàn giao

### Bước 1: Chốt điểm vào và câu hỏi chính

Với ví dụ Inventory, điểm vào là cảnh báo lỗi hoặc độ trễ API. Dashboard không cố trả lời toàn bộ câu hỏi về PostgreSQL, Redis và Kubernetes. Nó dẫn tới đúng nơi khi cần chuyên sâu.

Viết một câu mô tả: “Dùng để đánh giá ảnh hưởng của Inventory API và khoanh vùng request cần điều tra theo environment, region và endpoint”.

### Bước 2: Tạo nhóm tác động trước

Thêm request, lỗi và latency. Xác nhận chúng dùng cùng tập request hoặc giải thích khác biệt. Thêm ghi chú định nghĩa, rồi mới tạo phần khoanh vùng.

Không nhân một widget sai scope thành nhiều biến thể. Việc hoàn thiện trước một nhóm nhỏ giúp giảm số chỗ phải chỉnh sau này.

### Bước 3: Thêm phần khoanh vùng có ý nghĩa

Chọn một hoặc hai chiều thường dùng trong sự cố: region và endpoint ở ví dụ này. Với mỗi chiều, để người đọc thấy cả mức ảnh hưởng và quy mô dữ liệu.

Một endpoint có tỷ lệ lỗi cao trên hai request cần được phân biệt với endpoint có hàng nghìn request thất bại. Dashboard nên cung cấp đủ dữ kiện để người trực quyết định thứ tự điều tra.

### Bước 4: Thêm dependency và tài nguyên có đường liên hệ rõ

Chỉ thêm nhóm mà bạn biết cách nối từ API sang tài nguyên tương ứng. Nếu chưa có mapping database, đặt liên kết và hướng dẫn tìm dependency từ trace trước; không hiển thị toàn bộ database trong tổ chức rồi gọi đó là “Database của Inventory”.

### Bước 5: Đặt liên kết ngay tại điểm phát sinh câu hỏi

Liên kết traces chậm đặt ở widget latency hoặc khối dependency. Liên kết logs lỗi đặt ở widget lỗi. Runbook chung có thể nằm ở Notes and Links của đầu dashboard.

Một khối “Links” ở cuối vẫn hữu ích, nhưng không nên là cách duy nhất để người đọc tìm đích điều tra của một series cụ thể.

### Bước 6: Kiểm tra ba lựa chọn scope

Dùng tối thiểu:

- Một dịch vụ và một region có dữ liệu.
- Tất cả region trong một môi trường.
- Một lựa chọn hợp lệ nhưng hiện không có lưu lượng.

Kết quả thứ ba giúp kiểm tra thông điệp No Data và tránh biến nó thành trạng thái thành công. Đồng thời xem widget cố định hoặc Powerpack có theo bộ lọc như thiết kế không.

### Bước 7: Chuyển giao trách nhiệm

Người nhận cần biết ai sửa dashboard, ai sở hữu Powerpack, ai quản lý đường thu thập và liên kết nào trỏ đến runbook. Nếu có nhiều nơi cùng quản lý cấu hình, quy định nơi nào là nguồn cấu hình chính để tránh sửa giao diện rồi bị ghi đè ở lần triển khai tiếp theo.

## 9. Tình huống điều tra xuyên suốt

### 9.1. Quan sát ban đầu

Trong ví dụ, người trực mở dashboard ở prod, tất cả region, khoảng 30 phút. Họ thấy:

| Quan sát | Dữ liệu minh họa |
| --- | --- |
| Request rate | Gần mức thường lệ |
| Error ratio | Tăng từ khoảng 0,2% lên 1,6% |
| Duration p95 | Tăng từ khoảng 180 ms lên 950 ms |
| Region | ap-northeast-1 có thay đổi rõ hơn |
| Endpoint | Tuyến cập nhật tồn kho chịu phần lớn lỗi mới |

Những quan sát này đủ để ưu tiên điều tra region và endpoint liên quan. Chúng chưa cho biết nguyên nhân là database, pool, code mới hay sự cố mạng.

### 9.2. Mở traces từ nhóm latency

Người trực chọn region và endpoint phù hợp, mở liên kết traces chậm. Trước khi xem chi tiết họ kiểm tra:

- Dịch vụ và environment ở trang đích có đúng không?
- Khoảng thời gian có bao gồm phần latency tăng không?
- Điều kiện “chậm” ở trang đích được đặt như thế nào?
- Traces tìm thấy là tập mẫu nào và có giới hạn gì?

Một trace mẫu cho thấy thời gian dài trước khi gửi query, nằm trong thao tác lấy kết nối. Điều đó gợi ý hướng kiểm tra pool. Nó chưa đủ để khẳng định query PostgreSQL chậm.

### 9.3. Đối chiếu nhóm pool và logs

Ở cùng runtime scope, số kết nối đang dùng gần giới hạn và thời gian chờ lấy kết nối tăng. Logs lỗi có thông báo timeout khi chờ kết nối.

Nếu link logs ban đầu chỉ mở một bucket rất hẹp, người trực mở rộng vài phút quanh sự kiện, giữ dịch vụ và region. Họ ghi rõ khoảng mới trong ghi chú điều tra để người khác có thể xem cùng bối cảnh.

Lúc này, ba tín hiệu nhất quán hơn:

1. HTTP request chậm.
2. Trace cho thấy chờ lấy kết nối.
3. Pool và logs thể hiện thiếu slot hoặc thời gian chờ tăng.

Chúng xác định được khu vực điều tra ưu tiên. Để chọn biện pháp, nhóm vẫn cần xem mức đồng thời, cấu hình pool, tuổi kết nối, workload và thay đổi ứng dụng liên quan.

### 9.4. Đối chiếu thay đổi triển khai

Một deployment xuất hiện gần thời điểm bắt đầu vấn đề. Người trực so sánh version, xem thay đổi trong cách sử dụng kết nối và kiểm tra các region còn lại.

Mốc deployment tạo giả thuyết có thể kiểm tra. Không ghi “deployment gây lỗi” chỉ vì hai đường thời gian gần nhau. Có thể đồng thời có thay đổi lưu lượng, job nền hoặc trạng thái database.

### 9.5. Ghi nhận trong Notebook

Một bản ghi điều tra có thể theo cấu trúc:

```text
Sự cố: Inventory API chậm và tăng lỗi ở một region.
Khoảng quan sát: ghi hai mốc tuyệt đối và múi giờ.
Scope: prod / inventory-api / region cụ thể / endpoint cập nhật.
Quan sát: HTTP p95 tăng, chờ pool tăng, logs timeout lấy kết nối.
Giả thuyết: thay đổi vòng đời kết nối hoặc mức đồng thời.
Bằng chứng: liên kết widget, trace mẫu, logs, cấu hình và deployment.
Chưa xác minh: vì sao kết nối không trở lại pool đúng mức.
Hành động: ghi quyết định và người chịu trách nhiệm.
Kết quả: đối chiếu lỗi, latency và pool sau hành động.
```

Dashboard là điểm quan sát lặp lại. Notebook giữ mạch lý giải của lần điều tra cụ thể. Khi ghi nhận, phân biệt rõ dữ liệu đã quan sát, suy luận hiện tại và hành động đã thực hiện.

## 10. Quản lý mẫu để tránh sai lệch theo thời gian

### 10.1. Mẫu phải có điều kiện áp dụng

Một dashboard mẫu nên đi cùng danh sách đầu vào, chẳng hạn:

- Metric request và lỗi có cùng tập đếm.
- Đơn vị latency đã xác nhận.
- Các tag cần lọc tồn tại trong nguồn.
- Mapping API sang workload và dependency đã được điền.
- Liên kết Explorer đã kiểm tra với dữ liệu thực.
- Chủ sở hữu định nghĩa lỗi và khối dùng chung đã rõ.

Nếu một đội thiếu metric pool, họ có thể bỏ nhóm pool hoặc ghi rõ chưa thu thập. Không đổi tên một metric gần giống để làm đầy mẫu.

Đừng thêm một dimension có cardinality cao chỉ vì muốn liên kết tới mọi request từ dashboard. Dashboard tổng hợp thường khoanh vùng theo service, region và tuyến ổn định; việc xem từng request nên dựa vào trace/log có định danh tương ứng. Cân nhắc giá trị điều tra và chi phí thu thập trước khi bổ sung tag.

### 10.2. Ghi nhận ngoại lệ ngay trên giao diện

Ví dụ về những ngoại lệ cần nhìn thấy:

| Ngoại lệ | Cách thể hiện |
| --- | --- |
| Widget so sánh mọi region | Ghi “Tất cả region — bỏ qua location” |
| Database dùng scope riêng | Hiển thị instance và ghi mapping từ API |
| Widget dùng thời gian riêng | Đưa khoảng thời gian vào tiêu đề hoặc ghi chú |
| Logs chỉ bao phủ một tập dữ liệu | Nêu điều kiện thu thập hoặc lọc liên quan |
| Chỉ số có độ trễ cập nhật | Nêu nguồn và giới hạn sử dụng khi điều tra gần hiện tại |

Không dùng ghi chú chung “số liệu có thể khác nhau” để thay thế mô tả một khác biệt đã biết.

### 10.3. Theo dõi thay đổi định nghĩa

Những thay đổi cần người sở hữu xem xét gồm:

- Đổi cách phân loại request lỗi.
- Đổi đơn vị hoặc kiểu metric.
- Đổi tag hoặc tên resource trong instrumentation.
- Đổi route giữa API và dependency.
- Đổi cấu hình Powerpack dùng chung.
- Đổi URL hoặc truy vấn ở trang đích.

Một dashboard có thể vẫn vẽ ra dữ liệu sau các thay đổi này, nhưng ý nghĩa đã lệch. Vì vậy, kiểm tra sau thay đổi nên xem kết quả điều tra thực tế, không chỉ xem widget còn hiển thị hay không.

Datadog cung cấp Version history để xem, khôi phục hoặc clone phiên bản dashboard. Import dashboard JSON ghi đè nội dung dashboard hiện tại, nên dùng trong một quy trình quản lý thay đổi có đích rõ ràng. [Cấu hình dashboard](https://docs.datadoghq.com/dashboards/configure/)

### 10.4. Đo hiệu quả bằng công việc của người dùng

Một mẫu tốt giúp người trực:

- Nhận ra scope đang quan sát.
- Tìm nhóm bất thường mà không hỏi tác giả.
- Mở được bằng chứng phù hợp.
- Hiểu khi nào dữ liệu chưa đủ để kết luận.
- Bàn giao được mạch điều tra.

Số widget hay số dashboard được clone không thể hiện đầy đủ những kết quả này. Khi người dùng thường phải sửa lại cùng một bộ lọc sau mỗi lần bấm link, đó là tín hiệu cần cải thiện đường điều tra.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý phù hợp |
| --- | --- | --- |
| Mọi biểu đồ đều ở một trang dài | Chưa có thứ tự câu hỏi | Gom theo hành động, tách phần chuyên sâu |
| Nhóm có tên theo nguồn nhưng khó dùng | Người xem phải tự nối nhiều câu hỏi | Đặt lại nhóm theo bước điều tra |
| Bấm logs mất region đã chọn | Link không chuyển đúng ngữ cảnh | Kiểm tra giá trị nhóm và mapping ở đích |
| Bấm series nhưng link mở toàn dịch vụ | Chỉ dùng biến dashboard, bỏ nhóm được bấm | Chọn nguồn ngữ cảnh theo ý định |
| Link mở logs trống | Khoảng hẹp, sai trường hoặc thiếu dữ liệu | Kiểm tra thời gian và query trước khi kết luận |
| Clone dùng metric staging | Bộ lọc cố định được sao chép | Chỉnh scope và thử lựa chọn prod |
| Sửa mẫu nhưng dashboard khác không đổi | Các dashboard là clone độc lập | Quản lý bản sao hoặc dùng Powerpack phù hợp |
| Sửa một khối ảnh hưởng nhiều dashboard | Đang sửa định nghĩa Powerpack | Xác định phạm vi cập nhật trước khi lưu |
| Chọn service làm database trống | Service API không phải service database | Dùng mapping dependency và scope riêng |
| Biểu đồ cạnh nhau nhưng khó đối chiếu | Khác thời gian, đơn vị hoặc tập dữ liệu | Làm rõ hợp đồng widget và ngoại lệ |
| Màu xanh khi không có request | Gán thiếu dữ liệu thành giá trị tốt | Phân biệt không dữ liệu với hoạt động bình thường |
| Dashboard dần mất tin cậy | Định nghĩa thay đổi nhưng hướng dẫn không đổi | Cập nhật truy vấn, mô tả và liên kết cùng nhau |

## 12. Bài thực hành

### Phần A: Dựng đường đọc

Dùng một dịch vụ đã có dữ liệu trong môi trường học hoặc sandbox. Nếu dùng dữ liệu giả, ghi rõ trên dashboard.

1. Viết câu mô tả mục đích trong một dòng.
2. Tạo nhóm tác động với tối đa vài chỉ số quan trọng.
3. Tạo nhóm khoanh vùng theo một dimension có giá trị điều tra.
4. Tạo nhóm tài nguyên hoặc dependency có mapping xác định.
5. Thêm ghi chú định nghĩa lỗi, latency và xử lý No Data.

Sản phẩm cần có là một dashboard mà người khác có thể bắt đầu đọc từ đầu và chỉ ra được bước tiếp theo khi gặp lỗi hoặc độ trễ.

### Phần B: Kiểm tra liên kết

Chọn một widget được group by và thêm hoặc điều chỉnh hai liên kết: một liên kết bằng chứng chi tiết và một runbook.

Ghi bảng kết quả:

| Thử nghiệm | Scope trước khi bấm | Kỳ vọng ở đích | Kết quả quan sát |
| --- | --- | --- | --- |
| Một region | env, service, region | Giữ đúng region | Tự điền |
| Tất cả region, bấm một series | env, service, series | Theo nhóm được bấm | Tự điền |
| Khoảng thời gian ngắn | Hai mốc cụ thể | Hiểu thời gian đích | Tự điền |
| Không có dữ liệu | Scope hợp lệ, không lưu lượng | Thể hiện rõ thiếu dữ liệu | Tự điền |

Không coi “trang đã mở” là hoàn thành thử nghiệm. Cần đọc truy vấn và thời gian ở trang đích.

### Phần C: Áp dụng mẫu cho dịch vụ khác

Clone dashboard hoặc lấy một nhóm phù hợp sang dashboard của dịch vụ thứ hai. Liệt kê những phần phải thay: metric, tag, runtime mapping, dependency, runbook và chủ sở hữu.

Nếu dùng Powerpack, chọn rõ bộ lọc nào do dashboard điều khiển, bộ lọc nào cố định ở instance. Mô tả một thay đổi nên đồng bộ và một thay đổi chỉ nên áp dụng tại dashboard hiện tại.

### Phần D: Bàn giao một tình huống

Nhờ một người khác dùng dashboard để trả lời:

- Hiện họ đang xem môi trường và dịch vụ nào?
- Region hoặc endpoint nào cần ưu tiên?
- Họ sẽ mở traces hay logs trước, vì sao?
- Dữ liệu nào còn thiếu để xác nhận nguyên nhân?
- Họ sẽ ghi lại bằng chứng ở đâu?

Các câu trả lời lệch nhau thường chỉ ra phần mô tả, cấu trúc hoặc liên kết cần làm rõ.

## 13. Câu hỏi tự kiểm tra

1. Khi nào một tập widget nên là Group, khi nào nên tách sang tab hoặc dashboard khác?
2. Vì sao một liên kết mở đúng Log Explorer vẫn có thể không phục vụ tốt điều tra?
3. Biến dashboard location và region của series được bấm khác nhau ở điểm nào?
4. Vì sao cần kiểm tra thời gian sau khi bấm một điểm trên Timeseries?
5. Clone dashboard có nhận cập nhật từ dashboard nguồn không?
6. Sửa định nghĩa Powerpack khác gì thay một lựa chọn riêng của instance?
7. Vì sao bộ lọc service của API có thể không dùng được cho metric database?
8. Một mẫu cần mô tả điều gì ngoài bố cục và màu sắc?

Bạn đã áp dụng được bài học khi dashboard không chỉ cho thấy bất thường mà còn đưa người đọc đến bằng chứng trong phạm vi rõ ràng. Khả năng tái sử dụng của mẫu đến từ định nghĩa và đường điều tra được giải thích đầy đủ, cùng trách nhiệm bảo trì cụ thể.
