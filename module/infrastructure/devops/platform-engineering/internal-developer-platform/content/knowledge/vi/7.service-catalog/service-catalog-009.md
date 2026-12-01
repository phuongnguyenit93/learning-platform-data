# Liên kết sức khỏe, cảnh báo và mức tuân thủ mà không tạo nguồn sự thật cạnh tranh

Service catalog là nơi lập trình viên và các nhóm vận hành tìm thông tin về dịch vụ: dịch vụ làm gì, ai sở hữu, chạy ở đâu, phụ thuộc vào hệ thống nào và tìm tài liệu ở đâu. Để catalog hỗ trợ công việc hằng ngày, người dùng cũng cần biết dịch vụ đang hoạt động ra sao, có cảnh báo hoặc sự cố nào cần chú ý và các kiểm soát bắt buộc có đang được đáp ứng hay không.

Những thông tin này thường đã được quản lý trong các hệ thống chuyên trách. Monitoring và observability lưu metrics, logs và traces; alerting hoặc incident management quản lý cảnh báo và sự cố; nền tảng policy hoặc compliance lưu kết quả đánh giá và bằng chứng. Nếu sao chép toàn bộ dữ liệu đó vào catalog rồi cho phép chỉnh sửa độc lập, tổ chức sẽ tạo ra nhiều phiên bản của cùng một sự thật. Trạng thái có thể mâu thuẫn, dữ liệu nhanh lỗi thời và người dùng không biết nên tin hệ thống nào.

Thiết kế phù hợp là để catalog đóng vai trò **điểm khám phá và tổng hợp có nguồn gốc**. Catalog giữ định danh và quan hệ dịch vụ, liên kết đến hệ thống có thẩm quyền, hiển thị một số thông tin tóm tắt cần thiết cùng thời điểm cập nhật và nguồn dữ liệu. Hệ thống chuyên trách tiếp tục là nơi quản lý dữ liệu gốc và quy trình thay đổi dữ liệu đó.

## 1. Phân biệt nguồn sự thật và điểm tổng hợp

Nguồn sự thật (source of truth) là hệ thống có thẩm quyền tạo, cập nhật và lưu giữ một loại dữ liệu cụ thể. Điểm tổng hợp (aggregation view hoặc read model) đọc dữ liệu từ nhiều nguồn để giúp người dùng hiểu bức tranh chung. Một read model có thể lưu bản chiếu để tìm kiếm nhanh, nhưng bản chiếu đó không tự động trở thành nơi có thẩm quyền.

Trong IDP, một hệ thống có thể là nguồn sự thật cho một nhóm trường và chỉ là nguồn tham khảo cho nhóm trường khác. Ví dụ, service catalog có thể quản lý tên dịch vụ, nhóm sở hữu và quan hệ phụ thuộc; hệ thống giám sát có thẩm quyền về metrics và trạng thái SLO; incident management có thẩm quyền về vòng đời incident; nền tảng compliance có thẩm quyền về kết quả policy và bằng chứng đánh giá.

| Loại thông tin | Nguồn có thẩm quyền thường gặp | Vai trò của catalog |
|---|---|---|
| Định danh dịch vụ, mô tả, nhóm sở hữu | Service catalog hoặc registry dịch vụ được tổ chức chỉ định | Quản lý và công bố metadata theo quy trình đã thống nhất |
| Metrics, logs, traces và SLO | Monitoring hoặc observability platform | Hiển thị tóm tắt và liên kết đến dashboard hoặc truy vấn chi tiết |
| Cảnh báo đang mở | Alert management hoặc hệ thống xử lý sự cố | Hiển thị số lượng, mức độ và liên kết đến cảnh báo gốc |
| Incident và lịch sử xử lý | Incident management system | Hiển thị incident liên quan và trạng thái xử lý |
| Kết quả policy và compliance | Policy engine, compliance platform hoặc kho bằng chứng được chỉ định | Hiển thị kết quả gần nhất, phạm vi, thời điểm đánh giá và liên kết bằng chứng |
| Trạng thái triển khai và phiên bản | CI/CD hoặc deployment platform | Hiển thị lần triển khai gần nhất và liên kết đến pipeline hoặc rollout |
| Phụ thuộc hạ tầng | CMDB, cloud inventory hoặc hệ thống khám phá được chỉ định | Hiển thị quan hệ và liên kết đến dữ liệu chi tiết |

Tên sản phẩm không quyết định nguồn sự thật. Điều quan trọng là tổ chức phải chỉ định rõ hệ thống có thẩm quyền cho từng loại dữ liệu, ai sở hữu schema và ai được phép thay đổi. Nếu có nhiều hệ thống cùng lưu một trường, cần quy định hệ thống nào ghi chính và hệ thống nào nhận bản sao.

## 2. Xác định quyền sở hữu theo từng trường dữ liệu

Một cách thực tế để tránh dữ liệu cạnh tranh là lập ma trận quyền sở hữu. Ma trận không chỉ ghi tên hệ thống mà còn nêu ai được ghi, ai được đọc, cách đồng bộ và cách giải quyết khi có xung đột.

Ví dụ:

| Trường hoặc đối tượng | Nơi ghi có thẩm quyền | Bản thể hiện trong catalog | Quy tắc cập nhật |
|---|---|---|---|
| `serviceId` | Registry dịch vụ được tổ chức chỉ định | Định danh ổn định để liên kết các nguồn | Không tự sinh ID khác ở từng hệ thống tích hợp |
| `ownerTeam` | Catalog hoặc hệ thống quản lý ownership đã chọn | Hiển thị nhóm chịu trách nhiệm | Chỉ thay đổi qua quy trình quản lý metadata |
| `sloStatus` | Hệ thống SLO/monitoring | Tóm tắt trạng thái và cửa sổ đánh giá | Đồng bộ có thời điểm và liên kết dashboard gốc |
| `openAlertCount` | Alert management | Số cảnh báo đang mở theo bộ lọc đã định nghĩa | Cập nhật từ API hoặc event; không chỉnh tay trong catalog |
| `incidentStatus` | Incident management | Tình trạng incident liên quan | Liên kết incident ID và trạng thái hiện tại |
| `complianceResult` | Compliance hoặc policy platform | Kết quả đánh giá theo policy và phạm vi | Hiển thị phiên bản policy và thời điểm đánh giá |
| `deploymentVersion` | Deployment platform | Phiên bản được triển khai gần nhất theo môi trường | Đồng bộ từ sự kiện triển khai hoặc API |

Nếu tổ chức thay đổi hệ thống có thẩm quyền, cần có kế hoạch chuyển quyền sở hữu dữ liệu, ánh xạ định danh và xử lý dữ liệu lịch sử. Không nên để cả hệ thống cũ lẫn mới tiếp tục ghi cùng một trường mà không có quy tắc phân xử.

## 3. Dùng định danh ổn định để liên kết các hệ thống

Liên kết dựa trên tên hiển thị dễ hỏng. Tên dịch vụ có thể đổi, viết tắt khác nhau hoặc trùng giữa môi trường và nhóm. Thay vào đó, nên dùng định danh ổn định như `serviceId`, sau đó ánh xạ các định danh cục bộ của monitoring, alerting, deployment và compliance vào định danh đó.

Ví dụ metadata liên kết:

```yaml
service:
  id: svc-orders-api
  name: orders-api
  ownerTeam: team-commerce
  links:
    observability:
      system: metrics-platform
      serviceRef: orders-api-prod
      dashboardUrl: https://observability.example/services/orders-api
    alerting:
      system: alert-manager
      serviceRef: orders-api
      queryUrl: https://alerts.example/services/orders-api
    compliance:
      system: policy-platform
      resourceRef: service/orders-api
      resultUrl: https://compliance.example/resources/orders-api
```

Đây là ví dụ cấu trúc minh họa. URL và tên hệ thống thực tế phải đến từ cấu hình được quản lý, không nên ghép URL tùy tiện từ tên dịch vụ. Catalog có thể giữ các liên kết và khóa ánh xạ, nhưng cần xác định ai duy trì chúng, kiểm tra liên kết còn hoạt động hay không và xử lý khi dịch vụ được đổi tên hoặc di chuyển môi trường.

Định danh nên bao gồm phạm vi cần thiết. Một dịch vụ có thể có nhiều môi trường, region, cluster hoặc tenant. Nếu chỉ dùng `serviceId`, người dùng có thể mở nhầm dashboard production khi đang xem dịch vụ ở staging. Có thể dùng khóa ghép có cấu trúc như `serviceId + environment + region`, hoặc một resource reference riêng do hệ thống nguồn cấp.

## 4. Chọn dữ liệu cần hiển thị và dữ liệu chỉ nên liên kết

Catalog không cần sao chép mọi metric, log hay bản ghi cảnh báo. Mục tiêu là giúp người dùng trả lời nhanh những câu hỏi phổ biến và đi đến nguồn chi tiết khi cần.

Thông tin tóm tắt thường hữu ích gồm:

- Trạng thái SLO hoặc sức khỏe tổng quát trong một cửa sổ thời gian được nêu rõ.
- Số lượng cảnh báo đang mở theo mức độ nghiêm trọng.
- Incident đang hoạt động có liên quan đến dịch vụ.
- Kết quả compliance gần nhất, phạm vi đánh giá và thời điểm đánh giá.
- Lần triển khai gần nhất theo môi trường.
- Thời điểm dữ liệu được đồng bộ và liên kết đến hệ thống nguồn.

Metrics chi tiết, log, traces, lịch sử đầy đủ của cảnh báo, bằng chứng kiểm soát và thao tác xử lý nên ở hệ thống chuyên trách. Catalog có thể hiển thị một vài dòng tóm tắt hoặc biểu đồ nhỏ nếu giúp ra quyết định, nhưng cần có liên kết để mở dữ liệu gốc với bộ lọc đúng dịch vụ và môi trường.

Không nên tạo một trường `health=true/false` duy nhất bằng cách trộn metrics, alert và compliance. Ba loại tín hiệu có ý nghĩa khác nhau: dịch vụ có thể đang đáp ứng SLO nhưng vẫn có cảnh báo mức thấp; compliance có thể chưa được đánh giá gần đây dù dịch vụ đang hoạt động tốt; hoặc một incident nghiêm trọng có thể đang mở trong khi các metrics hiện tại đã hồi phục. Hãy hiển thị các khía cạnh riêng biệt và chỉ cung cấp trạng thái tổng hợp nếu có định nghĩa minh bạch.

## 5. Liên kết thông tin sức khỏe và SLO

Sức khỏe dịch vụ nên được diễn giải theo tiêu chí đo được. Monitoring có thể cung cấp latency, error rate, saturation, availability hoặc SLI/SLO. Catalog chỉ cần đưa ra thông tin phù hợp với câu hỏi “dịch vụ có đang đáp ứng kỳ vọng vận hành không?” và cho phép mở dashboard chi tiết.

Một bản tóm tắt nên nêu:

- Tên SLI hoặc SLO đang được theo dõi.
- Môi trường và phạm vi tài nguyên được đánh giá.
- Cửa sổ thời gian, ví dụ 1 giờ, 24 giờ hoặc 30 ngày.
- Trạng thái hiện tại và mức tiêu thụ error budget nếu tổ chức sử dụng.
- Thời điểm cập nhật gần nhất và liên kết đến nguồn.

Không nên hiển thị trạng thái “Healthy” nếu dữ liệu monitoring đã quá cũ hoặc truy vấn thất bại. Hãy phân biệt `healthy`, `degraded`, `breaching` và `unknown` (hoặc bộ trạng thái tương đương đã được định nghĩa). `unknown` có nghĩa là không đủ dữ liệu để kết luận, không phải dịch vụ đang khỏe.

Ví dụ một thẻ sức khỏe:

```text
orders-api / production
SLO availability (30 ngày): Đang đáp ứng
Error budget còn lại: 72%
Cập nhật: 10:42 UTC
Nguồn: Metrics Platform → Dashboard dịch vụ
```

Nếu có nhiều SLO, cần chọn chỉ số đại diện hoặc hiển thị từng mục. Cách tổng hợp phải được công bố, chẳng hạn trạng thái chung phản ánh SLO quan trọng nhất đang vi phạm. Tránh để một chỉ số tốt che khuất một SLO quan trọng khác đang vượt ngưỡng.

## 6. Liên kết cảnh báo và incident có ngữ cảnh

Cảnh báo là tín hiệu cho thấy một điều kiện cần chú ý; incident là sự kiện vận hành được quản lý theo quy trình xử lý. Không phải cảnh báo nào cũng trở thành incident, và một incident có thể liên quan đến nhiều dịch vụ. Catalog cần thể hiện đúng mối quan hệ này.

Một khu vực cảnh báo hữu ích có thể hiển thị:

- Số cảnh báo đang mở theo mức độ nghiêm trọng.
- Tên hoặc mã cảnh báo quan trọng nhất và thời điểm bắt đầu.
- Incident đang hoạt động liên quan, nếu có.
- Nhóm hoặc người đang chịu trách nhiệm xử lý khi nguồn cung cấp thông tin đó.
- Liên kết đến bản ghi cảnh báo hoặc incident gốc.

Định nghĩa “cảnh báo đang mở” cần thống nhất với hệ thống nguồn. Ví dụ, cảnh báo đã được acknowledge vẫn có thể đang mở; cảnh báo đã resolve có thể còn xuất hiện trong lịch sử nhưng không được tính vào số đang hoạt động. Catalog không nên tự suy luận trạng thái từ thời gian hoặc màu sắc nếu alert manager đã có trạng thái chính thức.

Để tránh gây nhiễu, nên ưu tiên cảnh báo actionable và gom nhóm các cảnh báo trùng lặp khi hệ thống nguồn đã hỗ trợ. Không đưa toàn bộ luồng cảnh báo thô lên trang tổng quan của dịch vụ. Người dùng cần biết có vấn đề gì, mức độ ra sao và nơi xem chi tiết.

## 7. Liên kết mức tuân thủ và bằng chứng kiểm soát

Compliance thường không phải một trạng thái nhị phân đơn giản. Kết quả có thể phụ thuộc vào policy, phiên bản, phạm vi tài nguyên, môi trường, thời điểm đánh giá và các ngoại lệ đã được phê duyệt. Một dịch vụ có thể tuân thủ policy A nhưng chưa được đánh giá policy B; hoặc có một finding đang chờ khắc phục với thời hạn cụ thể.

Khi hiển thị mức tuân thủ, cần nêu rõ:

- Bộ policy hoặc control được đánh giá.
- Phạm vi: dịch vụ, môi trường, tài nguyên hoặc nhóm kiểm soát.
- Phiên bản policy và thời điểm đánh giá.
- Kết quả: compliant, non-compliant, exception, pending hoặc unknown theo mô hình đã định nghĩa.
- Finding quan trọng, mức độ, chủ sở hữu xử lý và thời hạn nếu được phép công bố.
- Liên kết đến báo cáo hoặc bằng chứng gốc trong hệ thống compliance.

Catalog nên tránh sao chép toàn bộ bằng chứng nhạy cảm hoặc cho phép chỉnh sửa kết quả compliance. Nếu cần hiển thị tóm tắt, hãy lưu tham chiếu, trạng thái, thời điểm và nguồn; quyền truy cập chi tiết vẫn do hệ thống compliance thực thi.

Không được diễn giải `unknown` hoặc `not assessed` thành `compliant`. Một ngoại lệ được phê duyệt cũng cần hiển thị đúng là ngoại lệ với phạm vi và thời hạn, không gộp thành tuân thủ đầy đủ. Nếu dữ liệu đã quá hạn theo chu kỳ đánh giá, hãy cho biết kết quả cũ và yêu cầu đánh giá lại theo quy trình.

## 8. Thiết kế cơ chế đồng bộ: API, sự kiện và đối soát

Có ba cách phổ biến để catalog nhận dữ liệu tóm tắt từ các hệ thống nguồn:

| Cách đồng bộ | Cách hoạt động | Phù hợp khi |
|---|---|---|
| Đọc trực tiếp qua API | Catalog gọi API nguồn khi người dùng mở trang hoặc theo lịch ngắn | Nguồn có API ổn định, số lượng truy vấn vừa phải và độ trễ chấp nhận được |
| Sự kiện hoặc webhook | Nguồn phát sự kiện khi trạng thái thay đổi; catalog cập nhật read model | Cần cập nhật nhanh và nguồn hỗ trợ event có định danh, thứ tự hoặc cơ chế replay phù hợp |
| Đồng bộ định kỳ | Tác vụ nền lấy snapshot hoặc thay đổi theo lịch | Dữ liệu không cần thời gian thực hoặc nguồn không có event |

Có thể kết hợp các cách: dùng event để cập nhật nhanh và chạy reconciliation định kỳ để phát hiện sự kiện bị mất hoặc dữ liệu lệch. Khi đọc trực tiếp, cần timeout và giới hạn thời gian chờ để trang catalog không bị treo theo một hệ thống phụ thuộc. Khi dùng event, cần xử lý sự kiện trùng, đến sai thứ tự và retry. Khi đồng bộ định kỳ, cần công bố độ trễ dự kiến.

Một luồng cập nhật tham khảo:

```mermaid
flowchart TD
    A[Monitoring / Alerting / Compliance] --> B[API hoặc event adapter]
    B --> C[Kiểm tra schema và ánh xạ serviceId]
    C --> D[Read model của catalog]
    D --> E[Trang chi tiết dịch vụ]
    E --> F[Liên kết đến hệ thống nguồn]
    G[Reconciliation định kỳ] --> C
```

Read model nên giữ thông tin nguồn, thời điểm sự kiện hoặc lần lấy dữ liệu, phiên bản schema và trạng thái đồng bộ. Khi nguồn không thể truy cập, catalog cần giữ bản gần nhất nếu phù hợp nhưng đánh dấu dữ liệu đã cũ. Nếu dữ liệu nhạy cảm hoặc có thể dẫn đến quyết định rủi ro, cần ẩn hoặc vô hiệu hóa thông tin đã quá hạn thay vì trình bày như trạng thái hiện tại.

## 9. Quản lý độ mới, lỗi đồng bộ và trạng thái không xác định

Một bản tóm tắt chỉ đáng tin khi người dùng biết nó mới đến đâu. Mỗi nhóm dữ liệu nên có chính sách freshness phù hợp. Cảnh báo đang mở có thể cần cập nhật nhanh hơn metadata mô tả dịch vụ. Kết quả compliance có thể được đánh giá theo lịch hàng ngày hoặc theo sự kiện thay đổi tài nguyên.

Nên lưu ít nhất:

- `sourceSystem`: hệ thống cung cấp dữ liệu.
- `sourceRef`: định danh bản ghi trong hệ thống nguồn.
- `observedAt`: thời điểm nguồn ghi nhận trạng thái.
- `syncedAt`: thời điểm catalog nhận hoặc đọc dữ liệu.
- `sourceVersion` hoặc `eventId`: phiên bản hoặc định danh sự kiện để phát hiện trùng và cập nhật cũ.
- `syncStatus`: trạng thái đồng bộ như current, stale, unavailable hoặc error.

Phải phân biệt thời điểm trạng thái xảy ra với thời điểm catalog nhận trạng thái. Một sự kiện có thể đến trễ; nếu chỉ dùng thời điểm nhận, catalog có thể ghi đè trạng thái mới bằng một sự kiện cũ. Có thể dùng source version, sequence number hoặc timestamp kèm quy tắc xử lý đồng hồ để từ chối cập nhật lỗi thời.

Các trạng thái sau không nên bị nhập làm một:

| Trạng thái dữ liệu | Ý nghĩa | Cách hiển thị phù hợp |
|---|---|---|
| Current | Dữ liệu trong giới hạn freshness đã quy định | Hiển thị bình thường cùng thời điểm cập nhật |
| Stale | Có dữ liệu gần nhất nhưng đã quá thời hạn | Hiển thị giá trị gần nhất và cảnh báo dữ liệu cũ |
| Unavailable | Không lấy được dữ liệu từ nguồn | Cho biết nguồn tạm thời không khả dụng |
| Error | Đồng bộ thất bại do lỗi schema, quyền hoặc xử lý | Hiển thị thông báo phù hợp và mã theo dõi cho vận hành |
| Unknown | Không có đủ dữ liệu để xác định trạng thái | Không suy diễn thành healthy hoặc compliant |

Nếu một nguồn bị lỗi, không nên xóa dữ liệu gần nhất mà không giải thích, cũng không nên tiếp tục tô xanh trạng thái cũ. Giữ bản gần nhất kèm dấu thời gian có thể hữu ích cho điều tra, nhưng phải làm rõ rằng đó không phải trạng thái hiện tại.

## 10. Trình bày thông tin tổng hợp mà không gây hiểu nhầm

Trang chi tiết dịch vụ có thể chia thành các khu vực riêng: thông tin và ownership, sức khỏe và SLO, cảnh báo và incident, compliance, triển khai và phụ thuộc. Mỗi khu vực nên có nhãn trạng thái, phạm vi, thời điểm cập nhật và liên kết nguồn.

Ví dụ bố cục nội dung:

```text
Dịch vụ: orders-api                         Môi trường: production
Nhóm sở hữu: team-commerce                  Service ID: svc-orders-api

SỨC KHỎE
SLO availability: Đang đáp ứng              Cửa sổ: 30 ngày
Cập nhật: 10:42 UTC                         [Mở dashboard]

CẢNH BÁO VÀ INCIDENT
2 cảnh báo đang mở (1 warning, 1 critical)
1 incident đang được xử lý                 [Mở hệ thống incident]

TUÂN THỦ
Policy baseline: Compliant                  Đánh giá: 09:15 UTC
1 finding đang chờ xử lý                    [Mở báo cáo compliance]
```

Đây chỉ là ví dụ cách trình bày; các giá trị thực phải lấy từ nguồn tương ứng. Tránh dùng một màu xanh chung cho toàn bộ dịch vụ khi compliance có finding hoặc incident đang mở. Nếu cần một chỉ báo tổng hợp, hãy nêu quy tắc, ví dụ “Cần chú ý” khi có incident critical hoặc policy bắt buộc không đạt, đồng thời cho phép xem từng khía cạnh.

Các liên kết nên mở đúng phạm vi: service, environment, time window và resource reference. Nếu người dùng không có quyền xem hệ thống nguồn, giao diện nên giải thích rằng quyền truy cập được quản lý ở hệ thống đó và chỉ cung cấp thông tin tóm tắt mà họ được phép xem.

## 11. Bảo vệ quyền truy cập và tính toàn vẹn dữ liệu

Catalog thường phục vụ nhiều vai trò với quyền khác nhau. Một lập trình viên có thể xem trạng thái sức khỏe của dịch vụ công khai trong tổ chức nhưng không được xem log chứa dữ liệu nhạy cảm hoặc bằng chứng compliance giới hạn. Việc catalog hiển thị một liên kết không được xem là cơ chế cấp quyền cho hệ thống nguồn.

Các nguyên tắc cần áp dụng:

- Phân quyền ở cả catalog và hệ thống nguồn; không dựa vào việc ẩn liên kết ở giao diện.
- Không sao chép secret, token, dữ liệu cá nhân hoặc nội dung log nhạy cảm vào metadata catalog.
- Dùng service identity có quyền đọc tối thiểu khi tích hợp máy với máy.
- Ghi audit cho thao tác quản trị mapping, thay đổi nguồn liên kết và truy cập dữ liệu nhạy cảm nếu cần.
- Xác thực chữ ký hoặc cơ chế bảo vệ webhook; kiểm tra nguồn phát và chống replay khi phù hợp.
- Kiểm tra schema và lọc nội dung từ nguồn trước khi hiển thị để tránh lỗi dữ liệu hoặc nội dung không an toàn.
- Giới hạn tốc độ, timeout và quyền truy vấn để một nguồn lỗi không làm ảnh hưởng toàn catalog.

Khi một hệ thống nguồn thay đổi API hoặc schema, adapter cần phát hiện lỗi và báo trạng thái đồng bộ. Không nên âm thầm thay thế giá trị bằng mặc định như `healthy`, `zero alerts` hoặc `compliant` khi không thể đọc nguồn.

## 12. Tránh các mẫu tích hợp tạo nguồn sự thật cạnh tranh

Một số cách làm dễ khiến catalog trở thành bản sao thiếu tin cậy:

- Cho phép người dùng sửa tay số lượng cảnh báo hoặc trạng thái SLO trong catalog.
- Sao chép toàn bộ metrics hoặc findings rồi không ghi nguồn và thời điểm cập nhật.
- Dùng tên dịch vụ làm khóa liên kết duy nhất, khiến đổi tên làm đứt quan hệ.
- Tự định nghĩa trạng thái compliance khác với policy platform mà không có ánh xạ được phê duyệt.
- Gộp alert, incident, SLO và compliance thành một trường trạng thái duy nhất.
- Dùng cache cũ mà không đánh dấu stale khi nguồn không truy cập được.
- Để nhiều adapter ghi trực tiếp cùng một trường mà không có quy tắc ưu tiên.
- Tạo dashboard riêng trong catalog rồi coi đó là nơi điều tra chính, trong khi dữ liệu nguồn vẫn nằm ở hệ thống khác.

Catalog có thể lưu bản chiếu để tìm kiếm và hiển thị nhanh. Tuy nhiên, phải coi bản chiếu là dữ liệu dẫn xuất, có thể tái tạo từ nguồn. Nếu read model bị hỏng hoặc lệch, nhóm có thể đồng bộ lại mà không làm mất dữ liệu gốc hay thay đổi lịch sử có thẩm quyền.

## 13. Ví dụ: liên kết sức khỏe và compliance cho một dịch vụ

Giả sử `orders-api` được đăng ký trong catalog với `serviceId` ổn định. Monitoring platform theo dõi availability và latency của production; alert manager quản lý cảnh báo; incident system lưu incident; compliance platform đánh giá baseline bảo mật.

Khi người dùng mở trang dịch vụ, catalog đọc bản tóm tắt đã đồng bộ:

1. Dùng `serviceId` và environment để tìm đúng resource reference ở mỗi hệ thống.
2. Hiển thị SLO availability cùng cửa sổ đánh giá và `observedAt` từ monitoring.
3. Hiển thị số cảnh báo đang mở và incident liên quan từ hệ thống tương ứng.
4. Hiển thị kết quả policy baseline, phiên bản policy, phạm vi và thời điểm đánh giá.
5. Gắn nhãn `current`, `stale` hoặc `unavailable` cho từng nguồn dữ liệu.
6. Cung cấp liên kết mở dashboard, cảnh báo, incident và báo cáo compliance gốc.

Nếu monitoring platform tạm thời không truy cập được, catalog có thể hiển thị giá trị gần nhất với nhãn stale và thời điểm quan sát. Nếu compliance platform không trả kết quả, giao diện phải hiển thị unknown hoặc unavailable; không được giả định dịch vụ vẫn compliant. Người có quyền cần mở hệ thống nguồn để xem chi tiết và thực hiện thay đổi tại nơi có thẩm quyền.

Trong mô hình này, catalog giúp người dùng có một điểm khám phá thống nhất. Mỗi hệ thống vẫn chịu trách nhiệm về dữ liệu và quy trình chuyên môn của mình, còn IDP chịu trách nhiệm ánh xạ, đồng bộ và trình bày đúng nguồn gốc.

## 14. Mẫu thiết kế liên kết nguồn dữ liệu cho service catalog

Trước khi tích hợp một nguồn mới, nhóm nền tảng và chủ sở hữu hệ thống có thể dùng mẫu sau:

| Thành phần | Nội dung cần xác định |
|---|---|
| Nguồn dữ liệu | Tên hệ thống và nhóm chịu trách nhiệm |
| Loại dữ liệu | Health, SLO, alert, incident, compliance hoặc deployment |
| Nguồn sự thật | Hệ thống có thẩm quyền ghi và cập nhật dữ liệu |
| Định danh liên kết | Service ID, environment, region và resource reference |
| Trường được hiển thị | Tóm tắt nào cần cho người dùng và dữ liệu nào chỉ liên kết |
| Cách đồng bộ | API, webhook/event, polling hoặc kết hợp |
| Độ mới | Chu kỳ cập nhật, freshness threshold và cách đánh dấu stale |
| Xử lý lỗi | Timeout, retry, event trùng, dữ liệu đến muộn và reconciliation |
| Trạng thái | Quy tắc ánh xạ current, stale, unavailable, error và unknown |
| Quyền truy cập | Ai được xem dữ liệu tóm tắt và ai được mở dữ liệu nguồn |
| Kiểm toán | Audit event cho thay đổi mapping và cấu hình tích hợp |
| Chủ sở hữu | Người duy trì adapter, schema, liên kết và xử lý sự cố đồng bộ |

Liên kết sức khỏe, cảnh báo và compliance làm cho service catalog hữu ích hơn trong khám phá và vận hành dịch vụ. Khi phân định rõ quyền sở hữu dữ liệu, dùng định danh ổn định, hiển thị nguồn cùng thời điểm cập nhật và coi phần tổng hợp là read model, IDP có thể tạo một trải nghiệm thống nhất mà không làm phát sinh nguồn sự thật cạnh tranh.
