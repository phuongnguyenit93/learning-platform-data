# Lựa chọn khu vực triển khai theo người dùng và yêu cầu dữ liệu

## 1. Vì sao chọn Region là quyết định kiến trúc?

Khi xây dựng ứng dụng trên **Alibaba Cloud**, việc chọn khu vực triển khai (Region) ảnh hưởng đồng thời đến trải nghiệm người dùng, vị trí lưu trữ dữ liệu, dịch vụ có thể sử dụng, khả năng phục hồi và tổng chi phí vận hành. Một Region có thể phù hợp về độ trễ nhưng không đáp ứng điều kiện lưu trữ dữ liệu; một Region khác đáp ứng tuân thủ nhưng chưa có loại cơ sở dữ liệu hoặc cấu hình máy chủ cần dùng.

Trong phạm vi module **CLOUD_PROVIDERS_ALIBABA**, người học sẽ triển khai ứng dụng từ VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, tích hợp sự kiện, giám sát và kiểm soát chi phí. Vì vậy, Region phải được chọn **trước khi** tạo các tài nguyên nền tảng, với bằng chứng cho các yêu cầu chính.

Sau bài này, bạn có thể:

- Phân biệt Region và Availability Zone (AZ), hiểu phạm vi tài nguyên theo Region.
- Xác định Region đủ điều kiện dựa trên nơi cư trú của dữ liệu và luồng dữ liệu thực tế.
- Đánh giá vị trí người dùng bằng phép đo mạng thay vì chỉ nhìn khoảng cách địa lý.
- Kiểm tra sự sẵn có của ECS, OSS, ApsaraDB RDS, ACK, Function Compute và dịch vụ liên quan theo Region/AZ.
- Đề xuất mô hình một Region nhiều AZ hoặc nhiều Region cùng yêu cầu RPO/RTO.
- Ghi lại quyết định kèm giả định, dữ liệu đo, chi phí và điều kiện đánh giá lại.

## 2. Region, Zone và phạm vi triển khai

**Region** là một khu vực địa lý chứa hạ tầng trung tâm dữ liệu của Alibaba Cloud. **Zone (AZ)** là vùng triển khai có cơ sở hạ tầng nguồn điện và mạng được thiết kế cô lập trong một Region. Nhiều AZ trong cùng Region được kết nối bằng mạng nội bộ độ trễ thấp; giữa các Region, kết nối, phạm vi tài nguyên và chi phí truyền dữ liệu cần được xem xét riêng.

| Khái niệm | Vai trò khi thiết kế | Điều cần kiểm tra |
| --- | --- | --- |
| Region | Chọn vị trí ứng dụng và dữ liệu | Quy định dữ liệu, độ trễ người dùng, dịch vụ, giá |
| Zone/AZ | Bố trí các thành phần để giảm tác động của sự cố theo AZ | Số AZ khả dụng, hỗ trợ đa AZ của từng dịch vụ |
| VPC | Mạng riêng ảo trong một Region | CIDR, mạng con/vSwitch, kết nối tới các mạng khác |
| ECS/ACK/Function Compute | Chạy ứng dụng, container hoặc hàm | Có hỗ trợ Region, loại tài nguyên và quota cần thiết không |
| ApsaraDB RDS | Lưu dữ liệu giao dịch | Engine, phiên bản, topology đa AZ, kết nối nội bộ |
| OSS bucket | Lưu tệp, đối tượng và bản sao | Region của bucket, cách dự phòng, chính sách sao chép |
| CDN/điểm biên | Phân phối nội dung gần người dùng | Nội dung nào được cache, vị trí và chính sách xử lý dữ liệu |

Ví dụ một hệ thống trong một Region, phân tán ứng dụng giữa hai AZ:

~~~mermaid
flowchart TB
    U[Người dùng] --> LB[Load balancer]
    subgraph R["Region chính"]
        LB --> A["AZ A: ECS / ứng dụng"]
        LB --> B["AZ B: ECS / ứng dụng"]
        A --> DB["RDS đa AZ"]
        B --> DB
        A --> O["OSS trong Region"]
        B --> O
    end
    R -. "Kịch bản DR được phê duyệt" .-> DR["Region dự phòng, nếu được phép"]
~~~

Sơ đồ mang tính khái niệm: cấu hình load balancer, RDS, OSS, số AZ và cơ chế dự phòng thực tế phụ thuộc dịch vụ, Region và gói được chọn. Hai AZ giúp giảm rủi ro sự cố một AZ nhưng **không tự bảo vệ trước sự cố toàn Region**.

Region được chỉ định khi tạo nhiều tài nguyên và thường không thể đổi trực tiếp sau đó. Chẳng hạn, Region của một OSS bucket không thể sửa tại chỗ; muốn đổi phải tạo bucket đích và di chuyển dữ liệu. Region của RDS cũng cố định, nên việc chuyển Region là một bài toán di trú và kiểm chứng dữ liệu. Vì vậy, không nên xem chọn Region như một tùy chọn cấu hình có thể đổi tùy ý.

## 3. Thu thập yêu cầu trước khi xem bản đồ

Hãy tạo bảng yêu cầu tối thiểu cho từng ứng dụng hoặc nhóm dữ liệu, thay vì chọn một Region duy nhất cho mọi hệ thống:

| Nhóm thông tin | Câu hỏi khảo sát | Ví dụ đầu vào |
| --- | --- | --- |
| Người dùng | Người dùng ở đâu? Tỷ lệ và giờ cao điểm mỗi nơi? | 80% Việt Nam, 15% Thái Lan, 5% nơi khác |
| Tương tác | Tác vụ nào cần phản hồi nhanh? Gọi API bao nhiêu lần? | Thanh toán, tìm kiếm, tải ảnh |
| Loại dữ liệu | Dữ liệu nào là cá nhân, tài chính, bí mật kinh doanh? | Hồ sơ khách hàng, đơn hàng, ảnh công khai |
| Yêu cầu vị trí | Dữ liệu nào buộc ở quốc gia/khu vực nhất định? Có cho phép bản sao ở nơi khác? | Ràng buộc do pháp chế và hợp đồng xác nhận |
| Hệ sinh thái | Ứng dụng cần dịch vụ và cấu hình nào? | ECS/ACK, RDS MySQL, OSS, EventBridge |
| Độ sẵn sàng | Mất một AZ/Region ảnh hưởng ra sao? | Mục tiêu RTO 2 giờ, RPO 15 phút |
| Chi phí | Ngân sách dự kiến và phần chi phí biến động? | Compute, storage, egress, DR |
| Vận hành | Đội ngũ hỗ trợ múi giờ nào, dùng công cụ giám sát nào? | Trực vận hành theo giờ Việt Nam |

Các con số trong bảng chỉ là **tình huống minh họa**, không phải chỉ số của Alibaba Cloud.

Điểm quan trọng là xác định **luồng đi của dữ liệu** từ đầu đến cuối. Một cơ sở dữ liệu lưu tại Region phù hợp vẫn có thể phát sinh lưu trữ hoặc xử lý ngoài phạm vi được phép qua những nơi khác.

~~~mermaid
flowchart LR
    P["Ứng dụng / API"] --> D["RDS: dữ liệu giao dịch"]
    P --> O["OSS: file tải lên"]
    P --> L["Log / tracing / monitoring"]
    D --> BK["Backup / snapshot"]
    O --> REP["Sao chép / bản dự phòng"]
    P --> C["CDN / cache / tích hợp bên thứ ba"]
~~~

Với từng mũi tên, ghi rõ **dữ liệu nào**, **đích ở đâu**, **có chứa dữ liệu nhạy cảm không**, **thời gian lưu giữ**, **ai được truy cập** và **có truyền qua biên giới hay không**. Bao gồm cả môi trường phát triển, kiểm thử, kho lưu log, khóa mã hóa, quy trình hỗ trợ và các bản xuất dữ liệu thủ công nếu chúng xử lý dữ liệu trong phạm vi yêu cầu.

## 4. Lọc Region theo yêu cầu dữ liệu trước tiên

Yêu cầu cư trú dữ liệu (data residency) là điều kiện xác định **vị trí lưu trữ hoặc xử lý dữ liệu**. Các yêu cầu về chủ quyền, quyền tiếp cận của cơ quan quản lý, chuyển dữ liệu xuyên biên giới và lưu giữ hồ sơ có thể khác nhau theo quốc gia, ngành, hợp đồng và loại dữ liệu. **Không suy ra tính hợp pháp chỉ từ tên Region hoặc từ việc nhà cung cấp có chứng nhận bảo mật.**

Quy trình lọc:

1. **Phân loại dữ liệu:** cá nhân/nhạy cảm, giao dịch, nội dung công khai, log, bản sao lưu và dữ liệu thử nghiệm.
2. **Ghi nguồn yêu cầu:** văn bản áp dụng, điều khoản khách hàng, quy định nội bộ; nhờ bộ phận pháp chế hoặc tuân thủ xác nhận cách diễn giải.
3. **Chỉ định vùng được phép:** danh sách Region được duyệt cho lưu trữ, xử lý, sao lưu, DR và truy cập hỗ trợ; ghi rõ điều gì còn cần phê duyệt.
4. **Đối chiếu đường đi của dữ liệu:** OSS replication, đồng bộ database, truyền log, sao lưu, CDN, tích hợp bên thứ ba và truy cập quản trị.
5. **Loại ứng viên không đạt:** Region vi phạm điều kiện bắt buộc bị loại; không dùng một điểm hiệu năng tốt để bù cho yêu cầu bắt buộc này.

**Ví dụ điều kiện bắt buộc:** một hợp đồng giả định yêu cầu toàn bộ hồ sơ khách hàng và mọi bản sao lưu ở trong một quốc gia cụ thể. Nếu không có Region Alibaba Cloud đáp ứng cả yêu cầu địa lý lẫn tính năng cần thiết, phương án phù hợp là xem lại kiến trúc hoặc nhà cung cấp với người có thẩm quyền, không triển khai ở nước lân cận rồi gọi đó là tuân thủ.

Cần phân biệt:

- **Data residency:** vị trí lưu trữ/xử lý hoặc chuyển dữ liệu theo phạm vi yêu cầu.
- **Data security:** quyền truy cập, mã hóa, ghi nhật ký, bảo vệ dữ liệu.
- **Data sovereignty/compliance:** những nghĩa vụ pháp lý và quyền tài phán có liên quan.

Đặt dữ liệu tại đúng Region là một phần của kiểm soát residency, không thay thế quyền truy cập tối thiểu bằng RAM, mã hóa, giám sát và nghĩa vụ pháp lý khác.

## 5. Đánh giá vị trí người dùng và độ trễ

Với ứng dụng tương tác, khoảng cách địa lý thường ảnh hưởng đến độ trễ nhưng không quyết định tất cả. Tuyến mạng của nhà cung cấp Internet, kết nối di động, tình trạng nghẽn và vị trí dịch vụ phụ trợ cũng tạo chênh lệch lớn.

Đối với người dùng ở Việt Nam phục vụ thị trường Đông Nam Á, các Region như **Singapore (ap-southeast-1)**, **Thailand (Bangkok, ap-southeast-7)** hoặc **Indonesia (Jakarta, ap-southeast-5)** có thể là ứng viên để kiểm tra. Đây **không phải bảng xếp hạng hiệu năng**. Danh sách Region, dịch vụ và AZ phải được đối chiếu tại thời điểm triển khai.

Phép đo nên thực hiện từ mạng đại diện cho người dùng thực:

- Từ nhiều tỉnh/thành, ISP, mạng di động và mạng cố định; vào giờ bình thường và cao điểm.
- Trên cùng kích thước phản hồi, cấu hình TLS và tài nguyên tương đương ở mỗi Region.
- Tách thời gian kết nối, TLS, thời gian chờ byte đầu tiên (TTFB), tổng thời gian và độ trễ từng API nghiệp vụ.
- Theo dõi phân vị **p50/p95/p99**, tỷ lệ timeout và lỗi; không chỉ dùng trung bình của vài lần thử.
- Đo cả đường từ ứng dụng đến database hoặc dịch vụ phụ trợ, không chỉ từ trình duyệt tới IP công khai.

Ví dụ kiểm tra HTTP từ một máy đo được kiểm soát:

~~~bash
# Thay bằng URL HTTPS thật của endpoint thử nghiệm đặt tại từng Region.
curl --silent --show-error --output /dev/null \
  --write-out 'dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://api-candidate.example/health
~~~

Chạy nhiều lượt trên từng đường mạng, tổng hợp phân vị và ghi ngày/giờ đo. Endpoint minh họa ở trên không đại diện cho Region nào và kết quả một lượt curl không đủ để ra quyết định.

Đối với ảnh, CSS, JavaScript hoặc nội dung tĩnh công khai, **Alibaba Cloud CDN** có thể cache tại điểm biên gần người dùng và giảm tải origin. Tuy nhiên, CDN **không tự thay thế Region xử lý API động hoặc lưu dữ liệu giao dịch**. Trước khi cache, phân loại nội dung và kiểm tra yêu cầu lưu trữ/xử lý vì bản sao tại điểm biên cũng có thể liên quan đến phạm vi dữ liệu được phép.

## 6. Kiểm tra dịch vụ, năng lực và kết nối nội bộ

Sau khi có danh sách Region đáp ứng điều kiện dữ liệu, kiểm tra từng ứng viên trong tài liệu sản phẩm và console Alibaba Cloud:

| Thành phần | Kiểm tra khi chọn Region |
| --- | --- |
| ECS | Loại instance, vCPU/RAM, kiến trúc CPU, quota, image và số AZ sử dụng được |
| VPC/vSwitch | CIDR không trùng hệ thống liên kết, AZ chứa vSwitch, định tuyến và kết nối mạng |
| OSS | Region của bucket, chính sách redundancy, lớp lưu trữ, endpoint và hỗ trợ replication |
| ApsaraDB RDS | Engine/phiên bản, cấu hình đa AZ, dung lượng, backup, khả năng kết nối nội bộ |
| ACK/container | Region, loại cluster, node pool, image registry, load balancer liên quan |
| Function Compute/EventBridge | Có sẵn tại Region, giới hạn, kết nối VPC và tính năng ứng dụng cần |
| Giám sát và bảo mật | Thu thập log/metric, mã hóa/KMS, RAM, audit và vùng lưu dữ liệu quan sát |

**Không mặc định một dịch vụ có cùng chức năng và quota tại mọi Region.** Với tính năng mới hoặc cấu hình đặc biệt, cần kiểm tra Region **và** AZ tương ứng. Ghi lại cả những giới hạn chặn việc triển khai, ví dụ không có instance type hoặc engine version mà kiến trúc yêu cầu.

ECS và RDS cần truyền dữ liệu thường xuyên thường nên nằm **cùng Region** để sử dụng kết nối nội bộ phù hợp, giảm phụ thuộc kết nối công cộng và tối ưu độ trễ. Các VPC thuộc Region khác nhau không mặc nhiên có đường kết nối riêng trực tiếp; nếu thiết kế đa Region, phải kiểm tra dịch vụ kết nối, định tuyến, quyền truy cập và chi phí đi kèm.

## 7. Đánh giá độ sẵn sàng, sao lưu và khôi phục thảm họa

Khả năng chịu lỗi cần được thiết kế theo phạm vi sự cố:

| Mô hình | Phù hợp khi | Giới hạn cần hiểu |
| --- | --- | --- |
| Một AZ, một Region | Lab hoặc workload có thể dừng | Sự cố AZ có thể làm gián đoạn toàn bộ ứng dụng |
| Nhiều AZ, một Region | Dịch vụ cần sẵn sàng cao khi một AZ gặp sự cố | Vẫn chịu rủi ro sự cố toàn Region |
| Region chính + Region DR | Yêu cầu khôi phục khi Region chính không sẵn sàng | Tốn thêm chi phí, cần đồng bộ dữ liệu và diễn tập chuyển đổi |
| Đa Region chủ động | Phân phối người dùng lớn, yêu cầu khả dụng cao và dữ liệu cho phép | Điều phối, nhất quán dữ liệu, định tuyến và vận hành phức tạp |

**RPO (Recovery Point Objective)** là lượng dữ liệu tối đa có thể chấp nhận mất khi phục hồi, thường biểu diễn theo thời gian. **RTO (Recovery Time Objective)** là thời gian mục tiêu để dịch vụ hoạt động trở lại. RPO/RTO phải do yêu cầu kinh doanh dẫn dắt, rồi mới chọn công nghệ.

Ví dụ, **OSS Cross-Region Replication (CRR)** hỗ trợ sao chép bất đồng bộ giữa bucket ở các Region; có độ trễ sao chép và tính nhất quán cuối cùng, nên không được mặc định RPO bằng 0. Hơn nữa, bản sao ở Region khác có thể vi phạm điều kiện residency. **Same-Region Replication (SRR)** là lựa chọn cần xem xét khi bản sao phải nằm trong cùng Region, nhưng không thay thế DR cho mất toàn Region. Với database, cần thiết kế sao lưu, khôi phục và đồng bộ riêng theo khả năng dịch vụ.

Muốn kết luận một hệ thống đáp ứng RTO/RPO, phải đo trong diễn tập: thời điểm khôi phục thành công, độ mới dữ liệu được phục hồi, thao tác DNS/traffic, ứng dụng và secret có sẵn, cùng khả năng hoạt động của các phụ thuộc ngoài Region.

## 8. So sánh tổng chi phí thay vì chỉ giá máy chủ

Chi phí khác nhau giữa Region và phụ thuộc loại tài nguyên, cấu hình và lưu lượng. So sánh **TCO (total cost of ownership)** cho cùng một thiết kế, cùng thời gian hoạt động và cùng khối lượng công việc:

| Nhóm chi phí | Cần đưa vào dự toán |
| --- | --- |
| Compute | ECS hoặc node ACK, autoscaling, serverless invocation và thời gian chạy |
| Lưu trữ | OSS/RDS, snapshot, backup, storage class và lưu giữ log |
| Mạng | Internet egress, NAT, load balancer, CDN, lưu lượng giữa các Region |
| Dự phòng | Hạ tầng thêm ở AZ/Region dự phòng, đồng bộ dữ liệu và diễn tập |
| Vận hành | Quan sát, cảnh báo, công cụ bảo mật, chi phí di trú và công sức đội ngũ |

Ví dụ tổng chi phí tháng theo mô hình quy ước:

~~~text
TCO_tháng = compute + database + storage + backup
          + public_egress + cross_region_transfer + CDN
          + monitoring + security + disaster_recovery
~~~

Đây là công thức phân loại, không phải công thức hóa đơn chính thức. Các hạng mục có thể được tính theo nhiều đơn vị, chính sách miễn phí hoặc gói riêng. Nên lập ít nhất hai kịch bản tải **bình thường** và **cao điểm**, cập nhật giá thực tế tại trang giá/console của Region và theo dõi hóa đơn sau triển khai.

## 9. Quy trình ra quyết định có thể kiểm chứng

1. **Xác định phạm vi workload:** lưu lượng, nhóm người dùng, loại dữ liệu, dịch vụ, RTO/RPO và ngân sách.
2. **Lập danh sách Region ứng viên:** chọn theo vị trí người dùng và sự sẵn có của dịch vụ; tra danh sách Region/AZ hiện hành.
3. **Áp dụng điều kiện bắt buộc:** dữ liệu, pháp lý, hợp đồng, tính năng tối thiểu và giới hạn dịch vụ; loại ứng viên không đạt.
4. **Kiểm tra kỹ thuật:** triển khai môi trường đo tương đương, thu p95/p99, tỷ lệ lỗi, tương tác API và database.
5. **Thiết kế HA/DR:** chọn AZ và sơ đồ sao lưu/replication trong những vị trí được phép.
6. **Ước tính TCO:** bao gồm hạ tầng, lưu lượng, khả năng mở rộng, DR và vận hành.
7. **Chấm điểm các ứng viên còn hợp lệ:** dùng trọng số thống nhất, công bố số liệu giả định và độ tin cậy.
8. **Lưu quyết định và đặt ngày xem xét lại:** khi người dùng phân bố khác, luật/hợp đồng thay đổi, chi phí tăng hoặc Alibaba Cloud mở thêm tính năng.

Ví dụ chấm điểm **giả định** theo thang 1–5 (5 là tốt nhất). Chỉ các Region đã qua bước lọc bắt buộc mới xuất hiện:

| Tiêu chí | Trọng số | Singapore | Bangkok | Jakarta |
| --- | ---: | ---: | ---: | ---: |
| Độ trễ đo từ người dùng mục tiêu | 30% | 4 | 5 | 3 |
| Tính năng và quota phù hợp | 25% | 5 | 3 | 4 |
| HA/DR khả thi | 20% | 5 | 4 | 4 |
| TCO phù hợp ngân sách | 15% | 3 | 4 | 4 |
| Mức thuận tiện vận hành | 10% | 4 | 3 | 3 |
| **Tổng điểm có trọng số** | **100%** | **4,30** | **3,95** | **3,60** |

Cách tính: tổng điểm = tổng của (điểm tiêu chí × trọng số). Trong dữ liệu **minh họa này**, Singapore cao nhất. Kết quả không chứng minh Singapore luôn nhanh hơn, rẻ hơn hoặc có nhiều dịch vụ hơn; điểm phải được thay bằng số liệu đo, catalogue và báo giá thật. Các tiêu chí pháp lý bắt buộc đã được lọc riêng nên không xuất hiện như điểm cộng/trừ.

## 10. Tình huống thực hành: ứng dụng thương mại điện tử tại Việt Nam

**Bối cảnh giả định:** một cửa hàng có đa số người dùng tại Việt Nam, một phần tại Thái Lan và Indonesia. Backend dùng ECS hoặc ACK, RDS MySQL cho đơn hàng, OSS cho ảnh sản phẩm; ảnh sản phẩm có thể phân phối qua CDN. Đội ngũ cần mở rộng theo đợt khuyến mãi. Pháp chế chưa xác nhận dữ liệu cá nhân được phép lưu hoặc chuyển đến nước nào.

**Bước A – Không chốt Region khi điều kiện dữ liệu chưa rõ.** Phân loại thông tin khách hàng, đơn hàng, địa chỉ, thanh toán, log và backup; yêu cầu xác nhận các Region được phép. Nếu có ràng buộc bắt buộc lưu tại một quốc gia mà Alibaba Cloud không cung cấp Region phù hợp, cần thay đổi phương án dữ liệu/hạ tầng.

**Bước B – Khảo sát ứng viên còn hợp lệ.** Nếu Singapore, Bangkok và Jakarta được duyệt về dữ liệu, kiểm tra thực tế ECS, RDS, OSS, ACK, quota, chi phí và đo đường mạng từ những ISP đại diện. Đo các API đăng nhập, tìm sản phẩm, tạo đơn, không chỉ file tĩnh.

**Bước C – Chọn mô hình.** Nếu Singapore thắng ở dữ liệu khảo sát (giống ví dụ điểm giả định), đặt ứng dụng và RDS cùng Region, phân tán ứng dụng qua nhiều AZ khả dụng; kiểm tra mô hình HA của RDS. Lưu ảnh trong OSS ở Region đã duyệt. Cho phép CDN cache **chỉ các ảnh công khai đã phân loại** theo chính sách; không cache hồ sơ hoặc phản hồi đơn hàng của từng người.

**Bước D – Thiết kế dự phòng.** Sao lưu và thử khôi phục trong phạm vi được cho phép; nếu yêu cầu DR xuyên Region, lựa chọn đích DR phải được xác nhận về dữ liệu và khả năng dịch vụ trước khi bật replication.

**Bước E – Đưa vào vận hành.** Theo dõi p95 API, lỗi theo ISP, độ trễ database, tỷ lệ cache hit, chi phí egress và chi phí backup/DR. Đặt ngưỡng đánh giá lại Region khi thị trường người dùng thay đổi.

Sơ đồ lựa chọn đơn giản:

~~~mermaid
flowchart TD
    A["Nhập yêu cầu người dùng và dữ liệu"] --> B{"Region đáp ứng ràng buộc dữ liệu?"}
    B -->|Không| X["Loại ứng viên / xem lại phương án"]
    B -->|Có| C{"Đủ dịch vụ, quota và HA?"}
    C -->|Không| X
    C -->|Có| D["Đo p95/p99 và chi phí"]
    D --> E["So sánh ứng viên hợp lệ"]
    E --> F["Quyết định + bằng chứng + lịch xem lại"]
~~~

## 11. Ghi nhận quyết định dưới dạng ADR

Kiến trúc nên lưu một bản ghi quyết định (Architecture Decision Record – ADR) ngắn, được phê duyệt bởi người phụ trách hệ thống và dữ liệu:

~~~yaml
# Ví dụ minh họa; không phải cấu hình Alibaba Cloud để triển khai trực tiếp.
decision_id: ADR-REGION-001
workload: ecommerce-api
users:
  primary_market: Viet_Nam
  measurement: "p95 API từ ISP đại diện; đính kèm báo cáo đo"
data:
  classes: [customer_profile, orders, public_product_images, logs, backups]
  allowed_regions: ["Chỉ điền sau khi pháp chế/tuân thủ xác nhận"]
required_services: [ECS, RDS, OSS]
availability:
  target_rto: "2h"
  target_rpo: "15m"
  topology: "multi-AZ nếu hỗ trợ; DR theo Region được phép"
decision:
  selected_region: "Chưa chốt trước bước duyệt dữ liệu"
  alternatives: [ap-southeast-1, ap-southeast-7, ap-southeast-5]
  evidence: "kiểm tra dịch vụ + đo mạng + TCO + duyệt dữ liệu"
review_trigger: "thay đổi luật/hợp đồng, phân bố user, giá, tính năng, SLO"
~~~

Không lưu một lựa chọn Region như sự thật vĩnh viễn. ADR cho phép nhóm sau này biết **vì sao** đã chọn, giả định nào có thể thay đổi và điều kiện nào kích hoạt xem xét lại.

## 12. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chọn Region theo quốc gia gần nhất trên bản đồ | Độ trễ thực tế có thể kém do tuyến mạng/ISP | Đo p95/p99 từ các mạng người dùng đại diện |
| Chỉ kiểm tra nơi đặt database | Log, backup, CDN hoặc replication có thể đưa dữ liệu ra ngoài vùng cho phép | Lập sơ đồ và kiểm kê mọi đường đi dữ liệu |
| Cho rằng mọi Region có đủ mọi sản phẩm | Không tạo được cấu hình ECS/RDS/ACK cần thiết | Kiểm tra catalogue, tính năng, AZ và quota |
| Chạy ứng dụng và database phân tán tùy ý qua Region | Độ trễ cao, phức tạp mạng và tốn truyền dữ liệu | Ưu tiên cùng Region cho các thành phần phụ thuộc chặt |
| Xem multi-AZ là DR toàn Region | Không có phương án trước sự cố Region | Chọn mức chịu lỗi theo RTO/RPO và diễn tập |
| Bật sao chép xuyên Region theo mặc định | Vi phạm phạm vi dữ liệu hoặc tăng chi phí | Phê duyệt vị trí đích, đo độ trễ đồng bộ và RPO |
| Chỉ so sánh giá ECS | Bỏ sót egress, backup, CDN, DR và vận hành | Dự toán TCO theo tải thực tế |
| Coi Region là có thể đổi trong một cú nhấp | Phát sinh di trú, chuyển DNS, đồng bộ và thời gian dừng | Tài liệu hóa quyết định từ trước khi tạo tài nguyên |

## 13. Bài tập áp dụng

Một hệ thống hỗ trợ khách hàng có 60% người dùng ở Việt Nam, 25% ở Thái Lan và 15% ở Singapore; API cần p95 dưới 250 ms khi tải bình thường. Hệ thống sử dụng RDS, OSS, container và giám sát. Một nhóm dữ liệu có yêu cầu chỉ lưu trong phạm vi được phê duyệt, nhưng danh sách Region được phép vẫn chưa được xác nhận.

**Nhiệm vụ:**

1. Lập bảng loại dữ liệu và điểm lưu/xử lý, kể cả log, backup và CDN.
2. Nêu những thông tin phải được pháp chế xác nhận trước khi chốt Region.
3. Chọn 2–3 Region ứng viên để khảo sát, nêu rõ vì sao đây mới là ứng viên.
4. Thiết kế phép đo p95 từ ít nhất ba loại mạng/địa điểm và cách đối chiếu dịch vụ/quota.
5. Đề xuất một sơ đồ multi-AZ và một phương án DR có điều kiện; chỉ ra RPO/RTO cần kiểm thử.
6. Viết ADR tối đa một trang với Region được chọn **sau** khi có bằng chứng, hoặc ghi rõ quyết định đang chờ điều kiện nào.

**Tiêu chí đạt:** không chọn Region vi phạm ràng buộc dữ liệu; không nhầm Region với AZ; đánh giá được độ trễ, dịch vụ và TCO; mô tả được dữ liệu và các bản sao đi đâu; ghi lại lý do cùng điều kiện xem xét lại.

## 14. Tài liệu tham khảo

Các tài liệu chính thức sau là điểm đối chiếu khi triển khai thực tế; danh sách Region, AZ, dịch vụ, quota và giá có thể thay đổi:

- [Alibaba Cloud ECS – Regions and zones](https://www.alibabacloud.com/help/en/ecs/user-guide/regions-and-zones): danh sách Region/AZ và yếu tố chọn Region.
- [Alibaba Cloud – Regions and zones (Beginner's Guide)](https://www.alibabacloud.com/help/en/cloud-migration-guide-for-beginners/latest/regions-and-zones): phạm vi Region, AZ và kết nối.
- [Alibaba Cloud OSS – Create a bucket](https://www.alibabacloud.com/help/en/oss/user-guide/create-a-bucket-4): cách chọn Region cho bucket và lưu ý sau khi tạo.
- [Alibaba Cloud OSS – Data replication](https://www.alibabacloud.com/help/en/oss/user-guide/data-replication-2/): SRR, CRR và tình huống dữ liệu.
- [Alibaba Cloud RDS – FAQ about regions and zones](https://www.alibabacloud.com/help/en/rds/support/faq-about-regions-and-zones): phạm vi Region/AZ và di trú RDS.
- [Alibaba Cloud CDN – Key concepts](https://www.alibabacloud.com/help/en/cdn/product-overview/terms): origin, điểm biên và cache.

Khi chuyển sang bước triển khai hạ tầng, hãy tra lại tài liệu và console cho **đúng sản phẩm, Region, AZ, thời điểm và tài khoản** dự kiến sử dụng. Bài học cung cấp phương pháp ra quyết định; các điểm số, dữ liệu ví dụ và RTO/RPO minh họa không thay thế kiểm chứng thực tế.
