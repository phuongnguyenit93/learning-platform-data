# So sánh canary theo lượng lưu lượng với triển khai theo nhóm người dùng

Khi đưa phiên bản mới vào production, nhóm vận hành thường muốn giới hạn số request hoặc người dùng chịu ảnh hưởng ban đầu. Có hai cách tổ chức rollout phổ biến: chia một tỷ lệ lưu lượng đến phiên bản mới, hoặc chọn một nhóm người dùng cụ thể để dùng phiên bản mới. Cả hai đều giúp phát hành từng phần, nhưng chúng kiểm soát rủi ro theo những đơn vị khác nhau.

**Canary theo lượng lưu lượng (traffic-based canary)** điều chỉnh tỷ lệ request hoặc kết nối được chuyển đến phiên bản mới. **Triển khai theo nhóm người dùng (user-group rollout)** gán một cohort người dùng, tenant hoặc tài khoản vào phiên bản mới và giữ nhóm đó nhất quán trong thời gian thử nghiệm. Việc chọn cách nào phụ thuộc vào loại ứng dụng, mức độ gắn kết giữa các request, khả năng định danh người dùng và cách đo lường tác động.

## 1. Canary theo lượng lưu lượng hoạt động như thế nào?

Traffic-based canary đưa phiên bản mới vào một phần traffic, trong khi phiên bản ổn định tiếp tục nhận phần còn lại. Bộ định tuyến có thể dùng weighted load balancing, service mesh, ingress controller hoặc gateway để điều chỉnh tỷ lệ.

Ví dụ, nhóm có thể bắt đầu với 99% request đến phiên bản ổn định và 1% đến canary. Nếu các chỉ số nằm trong ngưỡng chấp nhận, nhóm tăng dần tỷ lệ lên 5%, 10%, 25%, 50% rồi hoàn tất rollout. Nếu lỗi tăng, nhóm dừng tăng tỷ lệ và chuyển traffic về phiên bản ổn định.

```mermaid
flowchart TD
    A[Incoming requests] --> B[Traffic router]
    B -->|99%| C[Stable version]
    B -->|1%| D[Canary version]
    C --> E[Compare metrics by version]
    D --> E
    E --> F{Guardrails pass?}
    F -->|Yes| G[Increase canary weight]
    G --> B
    F -->|No| H[Stop rollout and route to stable]
```

Tỷ lệ là mục tiêu phân phối trong một tập request đủ lớn, không phải cam kết mỗi nhóm nhỏ request đều có đúng tỷ lệ đó. Nếu router chia theo kết nối, một kết nối có thể mang nhiều request; số request thực tế đến mỗi phiên bản có thể lệch đáng kể so với tỷ lệ kết nối. Cần biết chính xác đơn vị mà bộ định tuyến cân bằng trước khi phân tích kết quả.

Traffic-based canary thường phù hợp với API hoặc dịch vụ có request tương đối độc lập, nơi có thể quan sát số lượng lớn request và so sánh lỗi, độ trễ giữa hai phiên bản. Tuy nhiên, nếu các request của cùng một người dùng liên quan đến nhau hoặc phụ thuộc session, chia ngẫu nhiên từng request có thể khiến một người dùng luân phiên giữa hai phiên bản.

## 2. Triển khai theo nhóm người dùng hoạt động như thế nào?

User-group rollout chọn một nhóm xác định trước hoặc gán một cohort ổn định cho phiên bản mới. Ví dụ, nhân viên nội bộ, tài khoản tham gia chương trình preview hoặc 5% tenant được chọn có thể dùng phiên bản mới; những người dùng còn lại tiếp tục dùng phiên bản ổn định.

Nhóm được chọn có thể được xác định bằng:

- Tenant hoặc organization ID đã được xác thực.
- Cohort được quản lý trong hệ thống thử nghiệm hoặc feature management.
- Tài khoản nội bộ, đối tác hoặc khách hàng đã đăng ký tham gia preview.
- Bucket được tính từ định danh ổn định, chẳng hạn hash của user ID hoặc tenant ID.
- Một thuộc tính đã được xác minh như region hoặc loại tài khoản, nếu thuộc tính đó có ý nghĩa với thử nghiệm.

Router hoặc lớp ứng dụng gán nhóm một cách nhất quán. Mọi request của cùng người dùng hoặc tenant trong cohort sẽ được chuyển đến phiên bản mới theo chính sách. Việc gán nhóm phải dựa trên danh tính đáng tin cậy; không để client tự đặt header tùy ý để truy cập phiên bản preview.

```mermaid
flowchart TD
    A[Incoming request] --> B[Authenticate identity]
    B --> C[Resolve user or tenant cohort]
    C --> D{In rollout cohort?}
    D -->|Yes| E[New version]
    D -->|No| F[Stable version]
    E --> G[Measure outcomes by cohort]
    F --> G
```

Triển khai theo nhóm người dùng đặc biệt hữu ích khi trải nghiệm cần nhất quán qua nhiều request, khi tính năng gắn với tài khoản hoặc tenant, hoặc khi nhóm muốn thu thập phản hồi từ một nhóm người dùng xác định. Tỷ lệ người dùng được chọn không nhất thiết bằng tỷ lệ traffic mà họ tạo ra.

## 3. Khác biệt cốt lõi: đơn vị kiểm soát rollout

Hai cách có thể cùng bắt đầu ở tỷ lệ nhỏ, nhưng tỷ lệ đó đo những thứ khác nhau.

| Tiêu chí | Canary theo lượng lưu lượng | Rollout theo nhóm người dùng |
|---|---|---|
| Đơn vị phân bổ | Request hoặc kết nối | Người dùng, tenant, tài khoản hoặc cohort |
| Cách chọn | Router chia traffic theo trọng số hoặc thuật toán | Hệ thống gán định danh vào nhóm ổn định |
| Tính nhất quán | Có thể thay đổi giữa các request nếu chia theo từng request | Thường giữ cùng phiên bản cho một định danh trong suốt thử nghiệm |
| Mục tiêu chính | Đánh giá phiên bản dưới một phần tải production | Đánh giá tác động lên một nhóm người dùng xác định |
| Đo lường | So sánh request count, error rate, latency và saturation theo version | So sánh hành vi, tỷ lệ hoàn thành và phản hồi theo cohort |
| Rủi ro đại diện | Mẫu request có thể không bao phủ đủ loại người dùng hoặc luồng nghiệp vụ | Nhóm được chọn có thể không đại diện cho toàn bộ người dùng |
| Phù hợp với | API có request độc lập, kiểm tra tải và độ ổn định kỹ thuật | Session, workflow nhiều bước, multi-tenant và tính năng theo tài khoản |

Ví dụ, route 5% request đến canary không có nghĩa 5% người dùng chỉ thấy phiên bản mới. Một người dùng có thể gửi 100 request, trong đó một số request đến stable và một số đến canary. Ngược lại, chọn 5% tenant có nghĩa mọi request thuộc các tenant đó được route đến phiên bản mới, nhưng nếu các tenant này có mức sử dụng cao, canary có thể nhận hơn 5% tổng traffic.

## 4. Ưu điểm và hạn chế của traffic-based canary

### Ưu điểm

**Kiểm soát tải trực tiếp:** nhóm có thể điều chỉnh tỷ lệ request đến phiên bản mới và quan sát hành vi khi tải tăng dần. Điều này hữu ích để phát hiện lỗi chỉ xuất hiện khi concurrency hoặc throughput tăng.

**Dễ tự động hóa:** router thường hỗ trợ trọng số backend, cho phép pipeline tăng hoặc giảm traffic theo policy. Có thể kết hợp guardrail tự động dựa trên error rate, latency hoặc saturation.

**Không cần danh sách người dùng:** với API có request độc lập hoặc không cần gắn trải nghiệm với danh tính, việc chia traffic có thể đơn giản hơn xây dựng cohort.

**Đo được hành vi kỹ thuật theo phiên bản:** nếu telemetry gắn đúng version, nhóm có thể so sánh tỷ lệ lỗi và latency của canary với stable trong cùng thời điểm.

### Hạn chế

**Không bảo đảm trải nghiệm nhất quán:** nếu chia từng request, một phiên có thể đi qua hai phiên bản. Điều này có thể gây lỗi khi session, cache cục bộ hoặc workflow phụ thuộc trạng thái trong bộ nhớ instance.

**Tỷ lệ request không phản ánh tỷ lệ người dùng:** một nhóm nhỏ người dùng hoạt động nhiều có thể tạo phần lớn traffic canary, hoặc ngược lại.

**Mẫu traffic có thể thiếu đại diện:** 1% request ngẫu nhiên trong thời gian ngắn có thể không bao gồm luồng hiếm, tenant lớn, request có payload đặc biệt hoặc thời điểm tải đỉnh.

**Phân phối theo kết nối có thể lệch:** sticky connection, HTTP/2 multiplexing hoặc long-lived connection làm tỷ lệ request thực tế khác tỷ lệ cấu hình.

**Tác động nghiệp vụ có thể khó quy về người dùng:** nếu không có cohort hoặc định danh giao dịch, nhóm có thể biết phiên bản mới có lỗi nhưng khó biết người dùng nào bị ảnh hưởng và trải nghiệm của họ thay đổi ra sao.

## 5. Ưu điểm và hạn chế của rollout theo nhóm người dùng

### Ưu điểm

**Trải nghiệm nhất quán:** cùng một user hoặc tenant tiếp tục dùng phiên bản được gán trong nhiều request, giảm khả năng một workflow bị chia giữa hai phiên bản.

**Thử nghiệm có chủ đích:** nhóm có thể chọn nhân viên nội bộ, khách hàng opt-in, một nhóm tenant hoặc một khu vực để kiểm tra chức năng mới và thu thập phản hồi.

**Đo lường theo kết quả người dùng:** có thể so sánh tỷ lệ hoàn tất workflow, tỷ lệ chuyển đổi, số ticket hỗ trợ hoặc phản hồi giữa cohort thử nghiệm và nhóm đối chứng.

**Kiểm soát phạm vi tác động:** nếu một tính năng gây vấn đề, có thể gỡ cohort khỏi phiên bản mới mà không thay đổi route của toàn bộ người dùng.

### Hạn chế

**Cần danh tính đáng tin cậy:** hệ thống phải xác thực user hoặc tenant và duy trì assignment ổn định. Việc này làm tăng yêu cầu về identity, feature management và routing logic.

**Nhóm có thể không đại diện:** nhân viên nội bộ hoặc người dùng preview thường có hành vi và kỳ vọng khác khách hàng phổ thông. Kết quả tốt trong cohort nhỏ không tự chứng minh an toàn ở mọi nhóm.

**Số người dùng không bằng lượng tải:** 5% tenant có thể chiếm 40% traffic nếu họ là khách hàng lớn. Cần tính capacity theo request thực tế chứ không chỉ số cohort.

**Cần quản lý vòng đời cohort:** assignment, consent, thời hạn thử nghiệm, loại bỏ người dùng và xử lý khi user đổi tenant cần quy tắc rõ ràng.

**Có thể tạo khác biệt dữ liệu và hành vi:** nếu phiên bản mới ghi dữ liệu theo cách khác, nhóm cohort có thể tạo trạng thái mà phiên bản stable không xử lý được khi người dùng được chuyển ngược. Cần đánh giá tương thích dữ liệu và API.

## 6. Tính nhất quán của assignment và session

Với rollout theo nhóm, assignment cần ổn định. Có thể lưu cohort trong hệ thống quản lý thử nghiệm hoặc tính từ định danh bằng hàm băm ổn định. Ví dụ, hệ thống có thể ánh xạ hash của tenant ID vào 100 bucket và chọn một số bucket cho phiên bản mới.

Nếu danh sách cohort thay đổi giữa các request, người dùng có thể chuyển qua lại giữa stable và canary. Điều này làm trải nghiệm không nhất quán và gây khó khăn khi phân tích kết quả. Cần xác định thời điểm assignment được tạo, thời hạn hiệu lực, cách xử lý user chưa đăng nhập và cách giữ assignment khi thay đổi cấu hình rollout.

Sticky session và cohort assignment là hai khái niệm liên quan nhưng khác nhau:

- **Sticky session** cố gắng giữ một session hoặc kết nối ở cùng backend.
- **Cohort assignment** quyết định người dùng hoặc tenant thuộc nhóm rollout nào.

Sticky session không bảo đảm một người dùng có nhiều session luôn ở cùng cohort. Nếu yêu cầu nhất quán ở cấp tenant, assignment cần gắn với tenant ID đã xác thực thay vì chỉ gắn với cookie của từng trình duyệt.

Không dùng email, tên hoặc thông tin cá nhân trực tiếp làm routing key nếu có thể dùng định danh nội bộ ổn định. Cần bảo vệ assignment khỏi bị client sửa và không ghi dữ liệu định danh nhạy cảm vào metric label.

## 7. Tính đại diện và cách đo lường

Canary chỉ có giá trị khi mẫu được quan sát đủ đại diện cho những điều kiện mà phiên bản mới sẽ gặp khi rollout rộng hơn. Cần xem xét cả quy mô mẫu, thời gian quan sát và sự đa dạng của workload.

Với traffic-based canary, nên theo dõi:

- Số request thực tế đến mỗi version, không chỉ trọng số cấu hình.
- Error rate, timeout, latency p50/p95/p99 và saturation theo version.
- Phân bố path, method, loại request, region và thời điểm tải.
- Tỷ lệ retry, lỗi phụ thuộc và các chỉ số nghiệp vụ có thể gắn với request.
- Hành vi ở tải cao hoặc trong các chu kỳ có tính mùa vụ.

Với user-group rollout, nên theo dõi:

- Số user/tenant thực tế trong từng cohort và lượng traffic họ tạo ra.
- Mức tương đồng của nhóm thử nghiệm với nhóm người dùng mục tiêu.
- Tỷ lệ hoàn thành workflow, lỗi theo người dùng, phản hồi và ticket hỗ trợ.
- Kết quả theo phân khúc như tenant size, region hoặc loại tài khoản nếu có lý do hợp lệ.
- Tác động kéo dài qua nhiều phiên hoặc nhiều ngày, không chỉ request đầu tiên.

Trong cả hai trường hợp, cần so sánh canary với stable trong cùng khoảng thời gian và loại workload tương đương. Nếu traffic canary chỉ gồm request đọc nhẹ còn stable xử lý giao dịch ghi, so sánh error rate tổng thể có thể gây hiểu nhầm. Nên phân đoạn theo loại thao tác và độ phức tạp request.

Không nên kết luận từ mẫu quá nhỏ. Một vài request thành công không đủ chứng minh tỷ lệ lỗi thấp; với workflow hiếm hoặc giao dịch giá trị cao, cần kịch bản kiểm thử bổ sung và guardrail nghiệp vụ. Cũng cần tính đến độ trễ của metric: một số lỗi chỉ xuất hiện sau khi job nền hoàn tất hoặc dữ liệu được đối soát.

## 8. Rủi ro dữ liệu và tương thích giữa các phiên bản

Cả traffic-based canary và user-group rollout đều có thể khiến phiên bản cũ và mới cùng hoạt động. Vì vậy, schema, API, message và cấu hình phải tương thích trong cửa sổ rollout.

Một số tình huống cần đánh giá:

- Canary ghi trường mới vào database nhưng phiên bản stable không hiểu dữ liệu đó.
- Người dùng trong cohort mới tạo workflow, sau đó request tiếp theo bị route về stable.
- Producer mới gửi message mà consumer cũ không thể giải mã.
- User bị loại khỏi cohort sau khi dữ liệu của họ đã được cập nhật theo định dạng mới.
- Rollback route về stable nhưng migration đã loại bỏ trường mà phiên bản cũ cần.

Có thể giảm rủi ro bằng chiến lược expand–migrate–contract, dual-read/dual-write có kiểm soát, API contract test và idempotency. Việc chuyển route không hoàn tác dữ liệu đã ghi. Trước khi bật canary, cần xác định trạng thái dữ liệu nào được tạo bởi phiên bản mới và phiên bản stable có thể đọc hoặc xử lý nó không.

## 9. Kết hợp traffic-based canary và user-group rollout

Hai cách không loại trừ nhau. Có thể chọn cohort nội bộ trước, sau đó giới hạn tỷ lệ request của cohort đó đến canary; hoặc gán một nhóm tenant ổn định và tăng dần số tenant được thêm vào rollout.

Một trình tự kết hợp có thể là:

1. Bắt đầu với nhân viên nội bộ hoặc tenant opt-in, route toàn bộ request của cohort này đến canary.
2. Kiểm tra chức năng, workflow dài, session và phản hồi của người dùng.
3. Mở rộng cohort sang một nhóm tenant đại diện nhưng vẫn giới hạn tổng traffic canary.
4. Theo dõi cả số tenant và tỷ lệ request thực tế để tránh một tenant lớn làm canary quá tải.
5. Khi đã có bằng chứng về trải nghiệm và tải, mở rộng cohort hoặc tăng weighted traffic theo từng bước.
6. Hoàn tất rollout khi cả guardrail kỹ thuật và tiêu chí nghiệp vụ đều đạt.

Kết hợp hai cách giúp kiểm soát đồng thời ai được thử nghiệm và lượng tải mà phiên bản mới nhận. Tuy nhiên, nó cũng làm tăng số biến cần quản lý: cohort assignment, routing weight, session affinity và dashboard. Cần có một nguồn cấu hình thống nhất và ghi nhận policy revision trong telemetry.

## 10. Ví dụ: phát hành phiên bản mới của nền tảng đặt hàng

Giả sử `orders-api:4.0.0` thay đổi luồng tạo đơn và bổ sung màn hình theo dõi giao hàng. Nhóm cần xác minh hai điều: API có chịu được tải production không và người dùng có hoàn tất workflow mới dễ dàng không.

Ở giai đoạn đầu, nhóm chọn nhân viên nội bộ và một số tenant đã đồng ý tham gia preview. Assignment được gắn với tenant ID đã xác thực để mọi request trong cùng tenant đi đến phiên bản 4.0.0. Nhóm kiểm tra tạo đơn, cập nhật trạng thái và truy vấn lịch sử trong nhiều phiên làm việc.

Sau khi chức năng ổn định, nhóm mở rộng cohort sang các tenant đại diện cho nhiều quy mô khác nhau. Đồng thời, router giới hạn traffic canary ở mức 5% tổng request. Nếu các tenant được chọn tạo lượng request lớn hơn dự kiến, trọng số được giảm hoặc capacity canary được tăng trước khi tiếp tục.

Dashboard phân tách stable và canary theo error rate, latency, tỷ lệ tạo đơn thành công, số đơn bị bỏ dở và ticket hỗ trợ. Nếu latency canary tăng hoặc tỷ lệ workflow hoàn tất giảm vượt guardrail, nhóm dừng mở rộng, chuyển cohort về phiên bản stable nếu dữ liệu tương thích và điều tra trace. Nếu các chỉ số ổn định trong thời gian quan sát, nhóm tiếp tục thêm cohort và tăng dần traffic.

Ví dụ này cho thấy user-group rollout giúp kiểm tra trải nghiệm trên nhóm có chủ đích, trong khi traffic-based canary giới hạn tải kỹ thuật mà phiên bản mới nhận. Cả hai cần phối hợp với kiểm tra dữ liệu và kế hoạch rollback.

## 11. Tiêu chí lựa chọn cách rollout

Có thể dùng các câu hỏi sau để chọn đơn vị phân bổ phù hợp:

| Câu hỏi | Ưu tiên traffic-based canary khi… | Ưu tiên user-group rollout khi… |
|---|---|---|
| Request có độc lập không? | Request ít phụ thuộc session và có thể chia theo request/kết nối | Nhiều request tạo thành một workflow cần nhất quán |
| Có định danh người dùng đáng tin cậy không? | Không cần định danh hoặc không muốn đưa identity vào routing | Có user/tenant identity đã xác thực và cohort assignment |
| Mục tiêu thử nghiệm là gì? | Kiểm tra tải, latency, lỗi và hành vi backend | Kiểm tra trải nghiệm, workflow và kết quả theo nhóm |
| Cần giữ phiên bản ổn định cho người dùng không? | Không bắt buộc hoặc có session affinity phù hợp | Cần giữ cùng phiên bản cho user/tenant |
| Lưu lượng có phân bố đồng đều không? | Có thể đo và giới hạn request thực tế theo version | Cần kiểm soát nhóm dù mức sử dụng giữa các nhóm khác nhau |
| Có thể cô lập dữ liệu theo nhóm không? | Dữ liệu dùng chung tương thích giữa các version | Có thể xác định rõ tenant/cohort và bảo vệ ranh giới dữ liệu |

Một quyết định thực tế có thể bắt đầu bằng traffic-based canary cho dịch vụ stateless có lượng request lớn, nhưng chọn user-group rollout cho ứng dụng nhiều session hoặc tính năng gắn với tài khoản. Nếu cần cả hai loại bằng chứng, hãy kết hợp theo từng giai đoạn và xác định rõ tiêu chí thành công riêng cho mỗi giai đoạn.

## 12. Các lỗi thường gặp khi chọn đơn vị rollout

**Nhầm tỷ lệ request với tỷ lệ người dùng:** 10% traffic không có nghĩa 10% người dùng nhận phiên bản mới. Cần đo cả request count và user/tenant count khi chúng liên quan đến quyết định.

**Chia request ngẫu nhiên cho workflow có trạng thái:** một người dùng tạo dữ liệu ở phiên bản mới nhưng truy vấn ở phiên bản cũ. Cần cohort ổn định hoặc thiết kế dữ liệu tương thích.

**Chọn cohort chỉ gồm người dùng nội bộ:** nhóm này có thể không đại diện cho tenant lớn, thiết bị cũ hoặc luồng nghiệp vụ thực tế. Cần mở rộng có chủ đích sang nhóm đại diện.

**Assignment dựa trên header không đáng tin cậy:** client tự sửa header để vào canary. Gateway cần xác thực identity và tự tạo routing attribute.

**Đo metric gộp:** lỗi canary bị che bởi stable hoặc nhóm thử nghiệm có traffic thấp. Phân đoạn theo version, cohort và loại request.

**Mở rộng quá nhanh:** tăng traffic hoặc thêm tenant trước khi có đủ mẫu và thời gian quan sát. Cần đặt guardrail và khoảng quan sát phù hợp.

**Bỏ qua tính tương thích dữ liệu:** chuyển user về stable sau khi canary ghi dữ liệu mới nhưng stable không đọc được. Kiểm thử rollback và tương thích trước rollout.

## 13. Checklist trước khi bật canary hoặc user-group rollout

Trước khi bắt đầu, nhóm triển khai nên xác nhận:

- Đã xác định rõ đơn vị phân bổ là request, connection, user, tenant hay cohort.
- Trọng số cấu hình được phân biệt với tỷ lệ request thực tế và số người dùng thực tế.
- Router và thuật toán assignment có hành vi ổn định, có thể truy vết.
- Thuộc tính user/tenant được xác thực; client không thể tự chọn phiên bản vượt quyền.
- Stable và canary tương thích về schema, API, message và cấu hình trong thời gian chạy song song.
- Capacity canary đủ cho lượng traffic thực tế, kể cả tenant hoặc nhóm có mức sử dụng cao.
- Dashboard tách metric kỹ thuật và nghiệp vụ theo version/cohort.
- Có số mẫu và thời gian quan sát tối thiểu trước khi tăng tỷ lệ hoặc mở rộng nhóm.
- Guardrail, điều kiện dừng, rollback route và người chịu trách nhiệm đã được xác định.
- Retry chỉ áp dụng cho request có thể retry an toàn; session và workflow dài có phương án nhất quán.
- Dữ liệu định danh được bảo vệ và không bị đưa vào metric label không phù hợp.
- Routing policy có version, audit trail và cách khôi phục cấu hình trước.

Canary theo lượng lưu lượng giúp kiểm soát tải mà phiên bản mới nhận; triển khai theo nhóm người dùng giúp kiểm soát ai trải nghiệm phiên bản đó. Chọn đúng đơn vị phân bổ, giữ assignment và route nhất quán, đo riêng theo version/cohort và kiểm tra tương thích dữ liệu sẽ giúp rollout từng phần tạo ra bằng chứng đáng tin cậy trước khi mở rộng cho toàn bộ hệ thống.
