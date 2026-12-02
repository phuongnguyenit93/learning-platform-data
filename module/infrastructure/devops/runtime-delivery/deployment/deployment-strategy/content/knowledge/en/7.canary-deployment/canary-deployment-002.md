# Chọn nhóm đối chứng và nhóm thử nghiệm có ý nghĩa vận hành

> **Chương:** Triển khai Canary  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của **nhóm đối chứng (control/stable)** và **nhóm thử nghiệm (treatment/canary)** trong một đợt phát hành Canary.
2. Chọn đơn vị phân nhóm phù hợp: request, session, người dùng, tenant, vùng, partition hoặc nhóm worker.
3. Thiết kế nhóm thử nghiệm đủ đại diện cho hành vi và tải thực tế, đồng thời giới hạn phạm vi ảnh hưởng khi bản mới có lỗi.
4. Dùng phân tầng, phân bổ ngẫu nhiên hoặc định tuyến ổn định để tránh sai lệch khi so sánh hai nhóm.
5. Chọn chỉ số sức khỏe, chỉ số nghiệp vụ, mẫu số và khoảng quan sát phù hợp.
6. Phân biệt Canary phục vụ an toàn phát hành với A/B testing phục vụ đánh giá thay đổi sản phẩm.
7. Xây dựng kế hoạch tăng tỷ lệ, dừng, rollback hoặc mở rộng phát hành dựa trên bằng chứng.

## 1. Vì sao cần nhóm đối chứng và nhóm thử nghiệm?

Canary là cách đưa phiên bản mới đến một phần traffic hoặc workload trước khi mở rộng cho toàn bộ hệ thống. Trong thời gian đó, phiên bản ổn định tiếp tục phục vụ phần còn lại. Việc chạy đồng thời tạo cơ hội so sánh hành vi của hai phiên bản trong cùng điều kiện vận hành.

Ví dụ, một API tìm kiếm đang chạy phiên bản v1. Nhóm phát triển phát hành v2 với thay đổi thuật toán xếp hạng và truy vấn database. Nếu chỉ nhìn tổng error rate toàn hệ thống, lỗi tăng ở v2 có thể bị che khuất bởi phần lớn request vẫn đi vào v1. Nếu chỉ kiểm tra một vài request thủ công, nhóm vận hành có thể bỏ qua tải cao, dữ liệu hiếm hoặc thiết bị có hành vi khác biệt.

Canary cần hai nhóm được xác định rõ:

- **Nhóm đối chứng (control/stable):** traffic hoặc workload tiếp tục chạy phiên bản đang ổn định, cung cấp mốc so sánh trong cùng thời gian.
- **Nhóm thử nghiệm (treatment/canary):** nhóm được định tuyến tới phiên bản mới, nơi nhóm phát hành quan sát lỗi, độ trễ, tài nguyên và kết quả nghiệp vụ.

Sơ đồ khái quát:

```mermaid
flowchart TD
    A[Traffic đủ điều kiện] --> B[Quy tắc phân nhóm]
    B --> C[Nhóm đối chứng]
    B --> D[Nhóm thử nghiệm]
    C --> E[Stable version]
    D --> F[Canary version]
    E --> G[Metrics theo nhóm]
    F --> G
    G --> H[So sánh cùng cửa sổ thời gian]
    H --> I{Đạt guardrails?}
    I -->|Có| J[Tăng tỷ lệ canary]
    I -->|Không| K[Pause / đưa traffic về stable]
    J --> L[Quan sát lại]
    L --> I
```

**Điều quan trọng:** control và canary phải có thể so sánh được. Nếu canary chỉ nhận request nhẹ, ít người dùng hoặc traffic nội bộ trong khi control nhận tải production phức tạp, chênh lệch metrics không thể hiện chính xác chất lượng phiên bản mới.

## 2. Phân biệt Canary với A/B testing

Hai phương pháp có thể dùng chung kỹ thuật chia traffic, nhưng câu hỏi và tiêu chí thành công khác nhau.

| Khía cạnh | Canary release | A/B testing |
|---|---|---|
| Câu hỏi chính | Bản mới có an toàn và vận hành ổn định để mở rộng không? | Thay đổi sản phẩm nào tạo kết quả tốt hơn cho mục tiêu đã chọn? |
| Nhóm đối chứng | Phiên bản stable đang phục vụ | Trải nghiệm/control hiện tại |
| Nhóm thử nghiệm | Phiên bản candidate mới | Trải nghiệm/treatment mới |
| Mục tiêu ưu tiên | Error, latency, saturation, dependency và nghiệp vụ không bị suy giảm | Conversion, engagement, retention hoặc chỉ số sản phẩm |
| Thời gian | Theo giai đoạn rollout, có thể ngắn nếu đủ tín hiệu | Theo thời gian cần thiết để đạt mẫu và quan sát hành vi |
| Quyết định | Tiếp tục, pause, rollback hoặc forward fix | Chọn phương án, thử nghiệm tiếp hoặc không kết luận |
| Rủi ro | Giới hạn ảnh hưởng của lỗi release | Tránh kết luận sai về tác động của thay đổi |

Một Canary có thể theo dõi conversion, nhưng không nên chỉ dựa vào conversion để quyết định an toàn. Bản mới có thể tăng conversion trong khi tỷ lệ thanh toán lỗi, độ trễ hoặc chi phí hạ tầng cũng tăng nguy hiểm.

A/B testing có thể cần ngẫu nhiên hóa, power thống kê và thời gian chạy dài hơn. Canary tập trung vào an toàn vận hành và có thể dừng ngay khi vượt ngưỡng bảo vệ. Không nên diễn giải một Canary ngắn với ít mẫu như một kết luận thống kê chắc chắn về tác động sản phẩm.

## 3. Chọn đơn vị phân nhóm trước khi chọn tỷ lệ

Đơn vị phân nhóm (assignment unit) quyết định nhóm nào nhận phiên bản mới. Đây là lựa chọn quan trọng vì nó ảnh hưởng tính ổn định của trải nghiệm, khả năng so sánh và cách kiểm soát tác dụng phụ.

### 3.1. Phân nhóm theo request

Mỗi request được định tuyến độc lập đến stable hoặc canary, ví dụ 95%/5%.

**Phù hợp khi:**

- Request tương đối độc lập.
- Không cần giữ một người dùng ở cùng phiên bản.
- Dịch vụ stateless hoặc trạng thái được lưu ngoài và tương thích giữa các version.
- Mục tiêu chính là kiểm tra khả năng xử lý request, latency, error và capacity.

**Rủi ro:**

- Cùng một người dùng có thể nhận v1 ở request này và v2 ở request tiếp theo.
- Cache key, cookie, session hoặc response format có thể khác giữa phiên bản.
- Kết nối dài/WebSocket/gRPC stream có thể gắn với một backend lâu hơn dự kiến.
- Request không độc lập có thể tạo sai lệch nếu một thao tác gồm nhiều bước.

**Ví dụ:** gateway API stateless, request tìm kiếm độc lập, endpoint đọc catalog.

### 3.2. Phân nhóm theo session

Một session được gắn cố định với stable hoặc canary trong thời gian sống của session.

**Phù hợp khi:**

- Một hành trình người dùng gồm nhiều request liên quan.
- Cần giữ trải nghiệm nhất quán trong một phiên.
- Có session identifier ổn định và cơ chế định tuyến hỗ trợ affinity.

**Rủi ro:**

- Session có thể sống lâu hơn thời gian rollout.
- Cookie hoặc session store có thể bị xóa, hết hạn hoặc thay đổi.
- Sticky routing có thể tạo phân bố tải không đều.
- Một người dùng mở nhiều session có thể vào cả hai nhóm.

**Ví dụ:** quy trình checkout gồm xem giỏ hàng, áp mã giảm giá và thanh toán; phiên tương tác nhiều bước.

### 3.3. Phân nhóm theo người dùng hoặc tenant

Một user hoặc tenant luôn được gán cùng một phiên bản trong một giai đoạn thử nghiệm.

**Phù hợp khi:**

- Cần trải nghiệm nhất quán qua nhiều session.
- Có thể dùng user ID hoặc tenant ID để gán cohort.
- Muốn giới hạn Canary theo nhóm khách hàng hoặc tổ chức.
- Cần đối chiếu hành vi theo cohort.

**Rủi ro:**

- Tenant lớn có thể tạo phần lớn tải Canary dù số tenant được chọn ít.
- Nhóm người dùng có hành vi khác nhau có thể gây selection bias.
- Một tenant có thể có nhiều ứng dụng/client hoặc workload dùng chung dữ liệu.
- User ID không phải lúc nào cũng có sẵn ở tầng ingress trước khi định tuyến.

**Ví dụ:** thử phiên bản API mới cho 2% tenant, hoặc một nhóm tài khoản nội bộ đã được chọn trước.

### 3.4. Phân nhóm theo vùng, cluster hoặc partition

Định tuyến theo vùng địa lý, cluster, shard, queue partition hoặc nhóm worker.

**Phù hợp khi:**

- Muốn cô lập phạm vi triển khai theo topology.
- Có thể kiểm soát vùng hoặc partition độc lập.
- Muốn kiểm tra dependency, network và capacity ở một vùng trước khi mở rộng.

**Rủi ro:**

- Vùng Canary có thể có tải, dữ liệu hoặc hành vi khác vùng control.
- Một partition có thể chứa dữ liệu nóng hoặc tenant lớn.
- Sự cố vùng/cluster có thể bị nhầm với lỗi phiên bản.
- Thay đổi consumer group/partition assignment có thể làm mất cân bằng hoặc xử lý trùng.

**Ví dụ:** phát hành trước ở một region có traffic vừa phải nhưng đủ đại diện, hoặc một nhóm partition được chọn ngẫu nhiên từ nhiều mức tải.

### 3.5. Bảng chọn đơn vị phân nhóm

| Đơn vị | Giữ phiên bản ổn định? | Ưu điểm | Điều cần kiểm soát |
|---|---|---|---|
| Request | Không đảm bảo qua nhiều request | Dễ chia tỷ lệ traffic | Request độc lập, session/cache và connection |
| Session | Trong một session | Giữ trải nghiệm của một hành trình | Session lifetime, sticky routing |
| User | Qua nhiều session | So sánh cohort người dùng rõ hơn | Identity, nhiều thiết bị, selection bias |
| Tenant | Trong phạm vi tổ chức | Giới hạn ảnh hưởng theo khách hàng | Kích thước tenant và phân bố tải |
| Region/cluster | Theo vùng/cụm | Cô lập topology và hạ tầng | Khác biệt vùng, dữ liệu, network |
| Partition/queue | Theo luồng hoặc shard | Phù hợp consumer và stream | Ordering, ownership, replay, skew |

Không có đơn vị tốt nhất cho mọi hệ thống. Chọn đơn vị nhỏ nhất vẫn giữ được ngữ nghĩa nghiệp vụ và khả năng quan sát. Nếu một người dùng cần trải nghiệm nhất quán, không nên randomize từng request chỉ vì cấu hình router dễ hơn.

## 4. Tiêu chí chọn nhóm thử nghiệm có ý nghĩa vận hành

Một nhóm Canary tốt cần đồng thời **giới hạn rủi ro** và **đủ đại diện**. Nếu chỉ chọn traffic rất nhỏ nhưng khác biệt hoàn toàn với production, nhóm có thể bỏ lỡ lỗi. Nếu chọn nhóm quá lớn hoặc có dữ liệu/tác dụng phụ nhạy cảm, lỗi có thể gây thiệt hại đáng kể.

### 4.1. Tính đại diện của traffic và hành vi

Đánh giá nhóm Canary có bao phủ những đặc tính quan trọng không:

- Loại request và endpoint thường dùng.
- Kích thước payload, số bản ghi, độ phức tạp truy vấn.
- Người dùng mới/cũ, tenant nhỏ/lớn, quyền và loại tài khoản.
- Web/mobile/API client và các phiên bản client đang hỗ trợ.
- Vùng, timezone, ngôn ngữ và network condition.
- Traffic giờ cao điểm, giờ thấp điểm và các đợt burst.
- Luồng thành công, lỗi, retry, timeout và dữ liệu biên.

Không nhất thiết đưa mọi trường hợp hiếm vào Canary đầu tiên. Nhưng cần biết nhóm thử nghiệm có bỏ sót loại traffic nào quan trọng và lên kế hoạch kiểm tra riêng cho các loại đó.

### 4.2. Giới hạn bán kính ảnh hưởng

Trước khi chọn nhóm, xác định hậu quả nếu bản mới lỗi:

- Có thể gây mất request hay chỉ làm chậm?
- Có ghi dữ liệu, trừ tiền, gửi email hoặc phát webhook không?
- Một lỗi có ảnh hưởng một request, một user, một tenant hay toàn bộ partition?
- Có thể đảo traffic ngay không?
- Dữ liệu đã ghi có thể được phiên bản cũ đọc không?
- Có giới hạn quota hoặc rate limit cho nhóm Canary không?

Với nghiệp vụ nhạy cảm, bắt đầu bằng nhóm nhỏ, ít tác dụng phụ hoặc dùng chế độ shadow/dry-run nếu phù hợp. Tuy nhiên, traffic shadow phải ngăn ghi dữ liệu và gọi tác dụng phụ thật; nếu không, nó có thể nhân đôi giao dịch.

### 4.3. Đủ lượng mẫu để quan sát

Một nhóm Canary quá nhỏ có thể không tạo đủ request để phát hiện lỗi hiếm hoặc đo latency ổn định. Một nhóm lớn hơn làm tăng khả năng quan sát nhưng tăng phạm vi ảnh hưởng.

Cần xét:

- Request/giây hoặc số job trong cửa sổ quan sát.
- Tần suất lỗi nền và mức tăng lỗi cần phát hiện.
- Độ biến động latency.
- Tỷ lệ request thành công của từng loại nghiệp vụ.
- Thời gian xử lý job và thời gian hoàn thành một hành trình.
- Số lượng user/tenant độc lập, không chỉ số request.

10.000 request từ một tenant lớn không tương đương 10.000 người dùng độc lập. Nếu đơn vị phân nhóm là tenant, số tenant và phân bố quy mô tenant mới là yếu tố quan trọng.

### 4.4. Khả năng định tuyến và nhận diện

Một nhóm chỉ có ý nghĩa nếu router xác định đúng ai thuộc nhóm nào và hệ thống ghi nhận được version đã phục vụ.

Xác nhận:

- Có khóa phân nhóm ổn định (user/session/tenant/partition ID) không?
- Quy tắc hash/bucket có đồng nhất giữa các gateway không?
- Có thể giữ một cohort trong cùng version khi restart router hoặc thay cấu hình không?
- Có thể nhận biết version ở log, trace, metric và response metadata không?
- Có thể loại trừ health check, bot, synthetic monitoring hoặc internal traffic khỏi mẫu phân tích không?
- Có thể đưa một cohort về stable ngay khi cần không?

Không dùng dữ liệu cá nhân nhạy cảm trực tiếp làm routing key. Dùng ID nội bộ hoặc hash có kiểm soát, tránh ghi định danh người dùng vào metric label gây rò rỉ dữ liệu và cardinality tăng cao.

## 5. Chọn control group tương đương với treatment group

### 5.1. So sánh đồng thời

Control và treatment nên được quan sát trong cùng khoảng thời gian để giảm ảnh hưởng của:

- Thay đổi traffic theo giờ.
- Chiến dịch marketing hoặc sự kiện bất thường.
- Sự cố dependency xảy ra đồng thời.
- Thay đổi giá, nội dung, cấu hình hoặc dữ liệu.
- Tải hệ thống và tình trạng cluster.

Nếu so sánh canary buổi sáng với stable của ngày hôm trước, chênh lệch có thể do thời gian hoặc tải, không phải do phiên bản.

### 5.2. Phân bổ ngẫu nhiên hoặc hash ổn định

Khi các đơn vị có thể so sánh, phân bổ ngẫu nhiên giúp giảm thiên lệch chọn mẫu. Trong hệ thống phân tán, thường dùng hash ổn định từ một ID đã chọn:

```text
bucket = hash(experiment_key + assignment_id) mod 10000

if bucket < canary_basis_points:
    route_to_canary()
else:
    route_to_stable()
```

Ví dụ 500 basis points tương ứng 5%. Cần dùng cùng một thuật toán, cùng salt/version của quy tắc và cùng assignment ID ở mọi gateway. Không thay salt trong lúc thử nghiệm nếu muốn cohort ổn định.

**Không hash theo request ID** nếu mục tiêu là giữ một user hoặc session nhất quán; mỗi request sẽ có thể rơi vào nhóm khác nhau.

### 5.3. Phân tầng để tránh lệch mẫu

Nếu traffic có nhiều loại khác nhau, chia thành các tầng (strata) trước khi phân nhóm:

- Region: Bắc/Nam hoặc từng region cloud.
- Client: web, iOS, Android, API partner.
- User type: mới/cũ, free/paid hoặc tier nghiệp vụ.
- Tenant size: nhỏ/vừa/lớn.
- Request class: read/write, endpoint phổ biến/hiếm.
- Traffic class: giờ cao điểm/thấp điểm.

Sau đó chọn control và canary trong từng tầng theo tỷ lệ phù hợp. Ví dụ không để toàn bộ Canary đến từ web trong khi control có cả mobile và partner API.

Phân tầng không có nghĩa là mọi tầng phải có cùng số lượng. Tỷ lệ có thể phản ánh phân bố production, hoặc cố ý oversample một nhóm rủi ro cao nhưng phải phân tích riêng và không gộp kết quả một cách sai lệch.

### 5.4. Kiểm tra cân bằng trước khi kết luận

So sánh các đặc điểm nền của hai nhóm:

| Đặc điểm | Control | Canary | Câu hỏi |
|---|---:|---:|---|
| Request theo endpoint | Ghi nhận | Ghi nhận | Có cùng cơ cấu endpoint không? |
| Region | Ghi nhận | Ghi nhận | Một nhóm có tập trung ở vùng riêng không? |
| Client version | Ghi nhận | Ghi nhận | Canary có nhận client mới hơn không? |
| Tenant size | Ghi nhận | Ghi nhận | Một tenant lớn có chi phối kết quả không? |
| Payload size | Ghi nhận | Ghi nhận | Có cùng phân bố kích thước không? |
| Read/write mix | Ghi nhận | Ghi nhận | Tỷ lệ ghi có cân bằng không? |
| Traffic rate | Ghi nhận | Ghi nhận | Nhóm nào chịu burst hoặc tải khác? |

Nếu nhóm lệch đáng kể, hãy phân tầng lại, điều chỉnh cách gán cohort hoặc so sánh trong từng tầng. Không cố gắng “sửa” kết quả bằng cách chỉ nhìn một metric tổng hợp.

## 6. Chọn kích thước nhóm và tỷ lệ Canary

### 6.1. Tỷ lệ khởi đầu là giới hạn phơi nhiễm, không phải công thức cố định

Một kế hoạch thường tăng theo các bước như:

| Giai đoạn | Tỷ lệ traffic candidate minh họa | Mục tiêu |
|---|---:|---|
| Smoke / internal | 0.1–1% hoặc nhóm nội bộ được kiểm soát | Xác nhận startup, route, dependency và lỗi nghiêm trọng |
| Canary nhỏ | 1–5% | Quan sát lỗi, latency, saturation và nghiệp vụ |
| Canary mở rộng | 10–25% | Kiểm tra thêm loại traffic và mức tải |
| Gần toàn tải | 50% | Đánh giá khả năng chịu tải và hành vi khi hai version cùng chạy |
| Promote | 100% | Hoàn tất phát hành, tiếp tục theo dõi sau rollout |

Các mức trên chỉ là ví dụ. Với dịch vụ có tải lớn, 1% có thể vẫn là hàng nghìn request mỗi giây; với dịch vụ ít traffic, 1% có thể không đủ mẫu trong nhiều giờ. Chọn theo request rate, số cohort, rủi ro và mục tiêu phát hiện lỗi.

### 6.2. Cân bằng giữa mẫu và rủi ro

Cần xác định hai giới hạn:

- **Mức tối thiểu có ý nghĩa:** số request/user/job đủ để quan sát tín hiệu mục tiêu.
- **Mức tối đa chấp nhận được:** số request/user/job và tác động nghiệp vụ có thể chịu nếu candidate lỗi.

Nếu mức tối thiểu lớn hơn mức tối đa, không nên đơn giản tăng Canary. Hãy giảm tác dụng phụ, dùng shadow traffic an toàn, kiểm thử synthetic, chọn một luồng ít rủi ro hơn hoặc cải thiện instrumentation.

### 6.3. Thời gian quan sát phải theo chu kỳ nghiệp vụ

Không chỉ đặt thời gian theo phút:

- API đồng bộ có thể phát hiện lỗi kỹ thuật trong vài phút nếu đủ traffic.
- Checkout có thể cần theo dõi đến khi đơn hàng hoàn tất và đối soát.
- Worker có thể cần chờ một chu kỳ job hoặc đủ số thông điệp.
- Batch ban đêm cần chờ dữ liệu đầu ra và đối chiếu.
- Tác vụ định kỳ hàng tuần có thể cần môi trường thử nghiệm riêng để không chờ cả tuần mới có tín hiệu.

Không mở rộng khi chưa quan sát hết luồng nghiệp vụ quan trọng. Nếu không thể chờ hết chu kỳ, cần ghi rõ phần chưa được kiểm chứng và dùng biện pháp kiểm thử bù.

### 6.4. Mẫu và ý nghĩa thống kê

Với chỉ số tỷ lệ như lỗi hoặc conversion, một vài trường hợp thành công/thất bại không đủ để kết luận. Cần xác định:

- Baseline của control.
- Mức suy giảm tối đa chấp nhận được (non-inferiority margin hoặc guardrail).
- Số mẫu và độ biến động.
- Mức tin cậy/power nếu cần kết luận thống kê.
- Cách xử lý kiểm tra nhiều lần khi xem kết quả liên tục.

Canary vận hành thường dùng ngưỡng an toàn và phát hiện bất thường, không nhất thiết là thử nghiệm thống kê đầy đủ. Nếu mục tiêu là tuyên bố thay đổi làm tăng conversion, cần thiết kế A/B test đúng phương pháp thay vì kết luận từ một Canary nhỏ.

## 7. Metrics cần thu thập theo nhóm

### 7.1. Kỹ thuật và vận hành

| Nhóm metric | Ví dụ | Dùng để |
|---|---|---|
| Availability | Ready/Available, request success | Xác định candidate có phục vụ ổn định |
| Error | 4xx/5xx, exception, timeout, retry | Phát hiện lỗi mới hoặc lỗi tăng |
| Latency | p50/p95/p99, duration theo endpoint | Nhận biết regression hiệu năng |
| Saturation | CPU, memory, throttling, connection pool | Phát hiện thiếu tài nguyên |
| Dependency | DB latency, cache miss, queue lag | Phát hiện áp lực lan sang hệ thống phụ thuộc |
| Runtime | Restart, OOMKilled, probe failure | Phát hiện bất ổn ở Pod |
| Cost | CPU-seconds, memory, request cost | Nhận biết candidate tăng chi phí |

### 7.2. Business metrics và tính đúng đắn

Tùy nghiệp vụ, có thể theo dõi:

- Tỷ lệ checkout hoàn tất.
- Tỷ lệ thanh toán thành công và số giao dịch cần đối soát.
- Số đơn tạo trùng hoặc mất trạng thái.
- Tỷ lệ tìm kiếm không có kết quả, kết quả lỗi hoặc sai định dạng.
- Tỷ lệ job hoàn thành, retry và dead-letter.
- Tỷ lệ webhook được xác nhận.
- Tính toàn vẹn dữ liệu, số bản ghi chênh lệch hoặc lỗi schema.

Metric nghiệp vụ cần có **mẫu số** rõ. Ví dụ “10 thanh toán lỗi” không thể diễn giải nếu không biết tổng số lần thanh toán của từng nhóm.

### 7.3. Gắn nhãn version và cohort

Log/trace/metrics nên nhận diện tối thiểu:

- Service và release version.
- Stable/canary cohort hoặc route.
- Region/cluster khi cần.
- Endpoint/request class.
- Kết quả nghiệp vụ và trạng thái lỗi.

Không đưa user ID, email, số điện thoại hoặc dữ liệu nhạy cảm vào label metric. Label có cardinality cao có thể làm hệ thống monitoring tốn tài nguyên và khó truy vấn. Dùng trace/log có kiểm soát để điều tra chi tiết, metric chỉ giữ chiều phân nhóm có cardinality phù hợp.

### 7.4. So sánh với baseline và control

Đừng chỉ so canary với ngưỡng tuyệt đối. Ví dụ p95 latency 300 ms có thể bình thường ở một endpoint nhưng rất xấu ở endpoint khác.

Đánh giá theo:

1. Control và canary trong cùng cửa sổ thời gian.
2. Baseline trước phát hành ở tải tương đương.
3. Chênh lệch tuyệt đối và tương đối.
4. Từng endpoint/cohort quan trọng, không chỉ tổng hợp.
5. Tác động lên dependency và các dịch vụ liên quan.

Nếu cả control và canary cùng tăng lỗi, có thể là sự cố dependency hoặc traffic chung. Nếu chỉ canary xấu hơn, khả năng liên quan version tăng lên nhưng vẫn cần kiểm tra sai lệch cohort, node placement và route.

## 8. Định tuyến cohort ổn định trên Kubernetes hoặc cloud

Kubernetes Service cơ bản phân phối kết nối đến các endpoint đủ điều kiện; nó không tự cung cấp một chính sách Canary theo user/tenant với cohort ổn định. Cần chọn cơ chế routing phù hợp.

### 8.1. Hai Deployment và hai Service

Mẫu triển khai thường có hai Deployment:

- Stable: chạy image đang phục vụ.
- Canary: chạy image candidate.

Mỗi Deployment có Service riêng hoặc được quản lý bởi một rollout controller. Ingress, gateway, service mesh hoặc progressive delivery controller chịu trách nhiệm điều hướng.

Ví dụ hai Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-stable
spec:
  selector:
    app: catalog-api
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-canary
spec:
  selector:
    app: catalog-api
    track: canary
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Hai Service tách endpoint stable và canary. Việc phân chia tỷ lệ traffic và cohort phải do lớp routing phía trước thực hiện.

### 8.2. Chia traffic theo tỷ lệ ở lớp gateway

Ví dụ cấu hình Istio VirtualService minh họa tỷ lệ 95/5:

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: catalog-api
spec:
  hosts:
    - catalog.example.com
  http:
    - route:
        - destination:
            host: catalog-stable
          weight: 95
        - destination:
            host: catalog-canary
          weight: 5
```

Đây là ví dụ weighted routing ở mức request. Tùy cấu hình gateway, connection reuse và routing policy, tỷ lệ quan sát thực tế có thể lệch khỏi tỷ lệ cấu hình. Nó không tự bảo đảm cùng một user luôn ở cùng nhóm.

### 8.3. Định tuyến theo user hoặc tenant ổn định

Nếu cần giữ cohort, gateway có thể dùng header/cookie đã được xác thực hoặc một khóa định danh nội bộ để gán nhóm. Quy tắc hash cần:

- Cùng một user/tenant luôn nhận cùng bucket trong thời gian thử nghiệm.
- Stable/canary được chọn theo bucket có thể kiểm tra và tái lập.
- Không tin header do client tùy ý gửi nếu header đó có thể tự đưa người dùng vào Canary.
- Có cách loại trừ nhân viên/test traffic và cách kiểm soát quyền truy cập.
- Có thể đổi tỷ lệ mà không làm cohort dao động ngoài kế hoạch.

Ví dụ logic giả mã:

```text
assignment_id = verified_tenant_id
bucket = stable_hash(experiment_salt, assignment_id) % 10000

if bucket < 500:
    route = "canary"
else:
    route = "stable"

record_release_cohort(route, release_version)
```

Ở ví dụ này, 500/10.000 bucket là 5%. Hash cần được triển khai nhất quán ở gateway; không dùng salt ngẫu nhiên mới mỗi request. Nếu thay salt giữa chừng, user có thể đổi nhóm và làm nhiễu kết quả.

### 8.4. Canary với Argo Rollouts

Argo Rollouts có thể quản lý các bước traffic weight và pause giữa các bước thông qua traffic router được tích hợp. Ví dụ rút gọn:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: catalog-api
spec:
  replicas: 10
  selector:
    matchLabels:
      app: catalog-api
  strategy:
    canary:
      canaryService: catalog-canary
      stableService: catalog-stable
      steps:
        - setWeight: 5
        - pause:
            duration: 5m
        - setWeight: 10
        - pause: {}
        - setWeight: 25
        - pause:
            duration: 10m
```

Đây là cấu trúc minh họa. Cần cấu hình traffic router (ví dụ Istio/NGINX/ALB tùy integration), Service, selector, analysis và quyền controller theo tài liệu phiên bản đang dùng. Pause không tự tạo ra kết luận tốt/xấu; nhóm vận hành hoặc AnalysisTemplate cần đánh giá metrics trước khi promotion.

## 9. Thiết kế nhóm cho các loại workload

### 9.1. Stateless API

Có thể phân nhóm theo request, session hoặc user:

- Request-level phù hợp endpoint độc lập, stateless và có metrics theo version.
- Session/user-level phù hợp hành trình nhiều bước hoặc trải nghiệm phải nhất quán.
- Chia theo endpoint có thể kiểm tra một nhóm chức năng trước, nhưng không đại diện nếu chỉ chọn endpoint ít tải.

Kiểm tra API contract, response schema, cache key và session compatibility khi stable và canary cùng hoạt động.

### 9.2. Stateful service và database

Không nên tùy tiện chia một phần thao tác ghi vào database phiên bản mới nếu hai version không tương thích schema/protocol.

Các lựa chọn an toàn hơn tùy kiến trúc:

- Canary client/reader trước, giữ writer ổn định.
- Thử trên replica/read-only workload nếu replication và consistency cho phép.
- Dùng shadow query không ghi để so sánh kết quả.
- Thử với dữ liệu tổng hợp hoặc tenant cô lập.
- Triển khai schema expand tương thích trước khi đưa code mới vào nhóm ghi.

Nếu canary database node có role riêng, cần theo dõi replication, quorum, lag và failover theo hướng dẫn của hệ quản trị. Canary traffic không thay thế quy trình nâng cấp stateful.

### 9.3. Queue worker và background job

Đơn vị phân nhóm có thể là queue, partition, consumer group hoặc một phần message được gán cohort.

Cần kiểm tra:

- Message schema tương thích giữa producer/consumer cũ và mới.
- Ordering và partition ownership có được giữ không?
- Retry có tạo duplicate side effect không?
- ACK/offset commit chỉ sau khi xử lý bền vững.
- Canary không chiếm toàn bộ partition nóng hoặc tenant lớn.
- Có thể dừng consumer mới mà không mất message và có thể replay an toàn.

Không coi 5% số Pod là 5% số message. Phân bố message có thể lệch do partition, consumer concurrency và key skew.

### 9.4. Batch và scheduled job

Với batch job, có thể chọn subset dữ liệu hoặc một nhóm tenant để chạy thử:

- Chọn dữ liệu đại diện về kích thước, kiểu, trạng thái và quan hệ.
- Chạy dry-run nếu ứng dụng hỗ trợ.
- Ghi output vào namespace/path cô lập để đối chiếu.
- Chỉ cho phép một job tạo tác dụng phụ thật nếu chưa có idempotency.
- Xác nhận thời gian chạy, memory, retry, checkpoint và tính đầy đủ kết quả.

Một batch thử nghiệm trên dữ liệu quá sạch có thể bỏ lỡ lỗi production. Nên có dataset đã masking nhưng giữ phân bố và các trường hợp biên.

## 10. Ví dụ thực hành: chọn control và canary cho API catalog

### 10.1. Bối cảnh

Một hệ thống catalog có:

- 70% request từ web, 20% từ mobile và 10% từ partner API.
- 60% request là đọc; 40% có thao tác ghi hoặc cập nhật trạng thái.
- Tenant nhỏ và tenant lớn có mức tải rất khác nhau.
- v2 thay đổi truy vấn tìm kiếm và cách cache kết quả.
- Một số client cũ vẫn sử dụng response schema hiện tại.

Mục tiêu: kiểm tra v2 có làm tăng latency, lỗi API hoặc sai kết quả tìm kiếm trước khi mở rộng.

### 10.2. Chọn đơn vị và phân tầng

Chọn tenant ID làm assignment unit để người dùng trong cùng tenant không đổi version liên tục. Trong mỗi nhóm tenant size và client mix, hash tenant ID vào bucket. Bắt đầu với 5% bucket Canary, 95% stable.

Không chỉ chọn 5% tenant đầu tiên theo thứ tự ID; điều đó có thể tạo cohort không đại diện. Phân tầng theo quy mô tenant, loại client và region, sau đó chọn tenant trong từng tầng.

Với tenant rất lớn hoặc partner có traffic đặc biệt, quyết định riêng: có thể đưa một tenant vào nhóm pilot có giám sát, hoặc giữ ngoài Canary đầu tiên và kiểm thử hợp đồng API bằng test suite.

### 10.3. Xác định metrics

Guardrails:

- HTTP 5xx và timeout theo endpoint/client.
- p95/p99 latency theo endpoint.
- Cache error/miss và database query latency.
- CPU/memory, connection pool và saturation.
- Tỷ lệ tìm kiếm không có kết quả bất thường.
- Tỷ lệ response schema validation failure.
- Business metric liên quan đến thao tác catalog.

So sánh stable và canary cùng thời gian, cùng strata. Nếu canary có nhiều tenant lớn hơn, phân tích riêng theo tầng thay vì gộp trực tiếp.

### 10.4. Quy tắc dừng và mở rộng

- Bắt đầu 5% cohort và quan sát đủ số request/tenant đại diện.
- Nếu error/latency vượt guardrail hoặc có sai lệch kết quả, pause tăng traffic và đưa cohort mới về stable theo cơ chế router.
- Nếu một tầng có lỗi riêng, giữ tầng đó ở stable và điều tra; không để metric tổng che khuất.
- Khi tất cả guardrail đạt và mẫu đủ, tăng lên 10%, 25%, 50% theo kế hoạch.
- Sau khi promote 100%, tiếp tục theo dõi vì tải và cohort mới có thể làm xuất hiện lỗi chưa thấy ở giai đoạn nhỏ.

Không mở rộng chỉ vì 5 phút đầu không có lỗi. Thời gian và lượng mẫu phải phù hợp tần suất nghiệp vụ và mức rủi ro.

## 11. Những sai lệch thường gặp khi chọn nhóm

### 11.1. Selection bias

Chọn nhóm canary từ nhân viên nội bộ hoặc người dùng kỹ thuật có thể tạo kết quả quá tích cực: họ dùng thiết bị mới, ít dữ liệu cũ, ít luồng phức tạp và có cách thao tác khác khách hàng thật.

Internal cohort phù hợp cho smoke test ban đầu, nhưng không đại diện cho toàn bộ production. Sau smoke test cần mở sang cohort production có chọn lọc.

### 11.2. Survivorship bias

Nếu chỉ phân tích người dùng hoàn thành hành trình, những người gặp lỗi và bỏ cuộc có thể biến mất khỏi mẫu. Cần tính cả request/session thất bại, timeout và abandon theo định nghĩa rõ ràng.

### 11.3. Traffic không cân bằng

Canary có thể nhận ít request ghi, ít payload lớn hoặc ít tenant lớn hơn stable. Tổng latency có thể trông tốt dù candidate tệ hơn ở một nhóm quan trọng. Hãy phân tầng và phân tích theo endpoint/tenant/client.

### 11.4. Thay đổi nhiều yếu tố cùng lúc

Nếu cùng lúc thay image, config, schema, feature flag và routing, rất khó xác định nguyên nhân khi metrics xấu. Giữ phạm vi thay đổi có thể giải thích được, ghi lại từng revision và tách migration nếu cần.

### 11.5. Nhiễm chéo giữa hai nhóm

Nhiễm chéo xảy ra khi control bị ảnh hưởng bởi treatment hoặc ngược lại:

- Hai version ghi cùng cache key nhưng dùng format khác nhau.
- Canary tạo message mà consumer stable không hiểu.
- User thuộc control nhưng đọc dữ liệu đã được candidate thay đổi.
- Hai nhóm cùng gọi một dependency đang bị candidate làm quá tải.
- Một request bắt đầu ở stable nhưng callback hoặc job tiếp tục ở canary.

Cần đánh giá shared state, cache, queue, database, event và downstream side effect. Nếu không thể cô lập hoàn toàn, thiết kế compatibility và quan sát ảnh hưởng chéo.

### 11.6. Nhìn tỷ lệ cấu hình thay cho tỷ lệ thực tế

Router cấu hình 5% nhưng request thực tế có thể là 2% hoặc 15% vì connection reuse, sticky session, tenant skew hoặc endpoint distribution. Luôn đo số request và số đơn vị phân nhóm thực sự được phục vụ bởi từng version.

## 12. Runbook Canary: từ chọn nhóm đến quyết định

### Trước khi bắt đầu

- Ghi release ID, image digest, config revision và schema version.
- Chọn assignment unit và giải thích lý do.
- Định nghĩa control/treatment, cohort key, hash/bucket và salt.
- Ghi rõ strata, nhóm loại trừ và cách xử lý tenant lớn.
- Xác nhận router có thể định tuyến, nhận diện version và đưa traffic về stable.
- Xác định guardrails, business metrics, mẫu số và cửa sổ quan sát.
- Xác nhận compatibility khi hai version cùng chạy và shared state.
- Có người trực, dashboard, alert và runbook rollback.

### Trong Canary

1. Xác nhận tỷ lệ traffic thực tế và số cohort.
2. Kiểm tra control/canary có cơ cấu tương đương.
3. Theo dõi health, errors, latency, saturation và business outcomes.
4. Kiểm tra theo từng endpoint, region, client và tenant size.
5. Ghi checkpoint, thời gian quan sát và quyết định.
6. Pause hoặc giảm tỷ lệ khi vượt guardrail.
7. Không mở rộng khi chưa đủ mẫu hoặc có chỉ số chưa giải thích.

### Khi promote

- Tăng tỷ lệ theo các bước đã định.
- Mỗi bước đều xác nhận routing và metrics.
- Khi đạt 100%, giữ dashboard và alert trong thời gian theo dõi hậu phát hành.
- Lưu kết quả, sai khác, quyết định và owner vào release record.
- Sau thời gian ổn định, dọn cấu hình canary và revision cũ theo retention policy.

### Khi rollback

- Dừng cấp thêm traffic cho candidate hoặc đưa weight về 0.
- Xác nhận stable còn khỏe và đủ capacity nhận toàn bộ traffic.
- Xác minh route, session affinity và connection draining.
- Đối soát request/job đã vào candidate và tác dụng phụ đã tạo.
- Kiểm tra dữ liệu/schema/message có tương thích với stable.
- Ghi nhận nguyên nhân, phạm vi cohort, thời điểm và bằng chứng phục hồi.

## 13. Checklist đánh giá một thiết kế cohort

| Câu hỏi | Đạt khi |
|---|---|
| Đơn vị phân nhóm đã rõ chưa? | Có assignment unit phù hợp ngữ nghĩa nghiệp vụ |
| Cohort có ổn định không? | Cùng user/session/tenant giữ đúng version theo thiết kế |
| Có đại diện production không? | Bao phủ các strata và traffic class quan trọng |
| Rủi ro có giới hạn không? | Có giới hạn cohort, tác dụng phụ và khả năng đưa về stable |
| Control có so sánh được không? | Chạy đồng thời và có cơ cấu tương đương |
| Có đủ mẫu không? | Có request/user/job đủ để đánh giá mục tiêu |
| Có metrics theo version không? | Log/trace/metric nhận diện stable/canary rõ ràng |
| Có business guardrails không? | Có mẫu số, SLO và chỉ số tính đúng đắn |
| Có xử lý shared state không? | Schema/cache/queue/event tương thích hoặc cô lập |
| Có quyết định rõ không? | Có tiêu chí continue, pause, promote và rollback |
| Có bằng chứng không? | Dashboard, release record, routing report và checkpoint |

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao không nên chọn nhóm Canary chỉ gồm nhân viên nội bộ rồi kết luận phiên bản mới an toàn cho khách hàng?

*Gợi ý trả lời:* Nhân viên nội bộ có hành vi, thiết bị, dữ liệu và luồng sử dụng khác khách hàng thật. Nhóm này phù hợp smoke test nhưng không đủ đại diện production; cần mở rộng sang cohort có phân tầng.

**Câu 2.** Một API có checkout gồm nhiều request liên tiếp. Nên randomize từng request hay gán theo session/user?

*Gợi ý trả lời:* Thường nên gán theo session hoặc user để giữ trải nghiệm và trạng thái nhất quán. Request-level chỉ phù hợp khi request độc lập và hệ thống tương thích khi chuyển version.

**Câu 3.** Router cấu hình 5% Canary nhưng metrics cho thấy 18% request vào candidate. Điều gì cần kiểm tra?

*Gợi ý trả lời:* Sticky session, tenant skew, connection routing, bucket assignment, endpoint mix và cách tính mẫu số. Cần đo traffic thực tế theo version thay vì tin tỷ lệ cấu hình.

**Câu 4.** Control và Canary cùng tăng lỗi database trong cùng thời điểm. Có thể kết luận bản mới là nguyên nhân không?

*Gợi ý trả lời:* Chưa. Có thể dependency hoặc tải chung gặp sự cố. So sánh mức tăng theo version, query mix, connection pool và node/region; tìm bằng chứng candidate gây ảnh hưởng lan truyền.

**Câu 5.** Vì sao cần phân tầng theo tenant size hoặc client version?

*Gợi ý trả lời:* Các nhóm này có tải và hành vi khác nhau. Phân tầng giúp tránh một cohort bị lệch, phát hiện lỗi chỉ xảy ra ở nhóm đặc thù và so sánh công bằng hơn.

**Câu 6.** Canary 1% không có lỗi trong vài phút. Có đủ cơ sở promote lên 100% không?

*Gợi ý trả lời:* Không nhất thiết. Cần đủ lượng mẫu, chu kỳ nghiệp vụ, traffic class quan trọng và guardrails. Tỷ lệ nhỏ có thể không gặp lỗi hiếm hoặc tải cao.

**Câu 7.** Có thể shadow traffic sang candidate để kiểm tra không?

*Gợi ý trả lời:* Có thể nếu candidate không phát sinh side effect thật, không ghi dữ liệu dùng chung ngoài ý muốn và kết quả được so sánh an toàn. Shadow không tương đương phục vụ người dùng thật.

## Kết luận

Một Canary có giá trị khi **nhóm đối chứng và nhóm thử nghiệm được chọn theo đơn vị phân nhóm đúng, có tính đại diện, so sánh được và giới hạn rủi ro**. Hãy xác định user/session/tenant/request/partition nào cần giữ ổn định; phân tầng khi traffic đa dạng; đo tỷ lệ thực tế; và gắn metrics kỹ thuật lẫn nghiệp vụ theo version.

Tăng tỷ lệ chỉ khi đủ mẫu và các guardrail đạt. Khi có bất thường, giữ cohort trong trạng thái kiểm soát, xác định ảnh hưởng của shared state và đưa traffic về stable theo runbook. Canary không chỉ là chia một tỷ lệ request; đó là một phép kiểm chứng có thiết kế, có quan sát và có quyết định dựa trên bằng chứng.

