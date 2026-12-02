# Đối chiếu trạng thái giữa các vùng, khách hàng và phiên bản

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao **trạng thái phục hồi toàn dịch vụ** có thể che lấp một vùng, một nhóm khách hàng hoặc một phiên bản đang suy giảm; phân biệt kiểm tra tổng hợp với kiểm tra **giao điểm nhiều chiều**.
- Xây dựng **ma trận region × customer cohort/tenant tier × version/feature exposure** cùng với hành trình nghiệp vụ, role và nguồn dữ liệu cần xác minh; tránh so sánh hai nhóm có tải hoặc đặc tính không tương đương.
- Định nghĩa **business SLI theo logical operation**, tử số/mẫu số, deadline, thời điểm cấu hình thực sự có hiệu lực và cửa sổ kết quả đã trưởng thành; nhận diện rủi ro của traffic mix, retries, missing telemetry và nhóm quá ít mẫu.
- Tính tỷ lệ **có trọng số**, chênh lệch theo nhóm, phát hiện hiện tượng **Simpson's paradox** và diễn giải canary–stable hoặc trước–sau với các điều kiện về đối chứng, spillover và yếu tố gây nhiễu.
- Đặt **recovery gates theo phạm vi tác động**, dữ liệu đúng/đủ mới, tính năng được phép sử dụng và an toàn; đánh giá các trạng thái HEALTHY, DEGRADED, UNKNOWN, DISABLED hay đang RECOVERING mà không đánh đồng HTTP 2xx với user success.
- Thực hiện đối chiếu sau rollback, chuyển vùng, failover, feature-flag và triển khai từng nấc trong **Incident Command**; truyền thông về phần đã và chưa khôi phục, bàn giao giao dịch tồn, viết postmortem không đổ lỗi và cải tiến runbook/game day.

## 1. Vì sao cần so sánh theo vùng, khách hàng và phiên bản?

Một incident ở dịch vụ checkout được giảm thiểu. Dashboard báo tỷ lệ hoàn tất toàn hệ thống **99,44%**, vượt một ngưỡng khôi phục ví dụ **99,0%**. Các pods đã `Ready`, số 5xx thấp, CPU bình thường. Incident Commander có thể muốn công bố “đã phục hồi”.

Nhưng kết quả chia theo **region A**, **khách doanh nghiệp (enterprise)** và **phiên bản v5.1** cho thấy chỉ **84,0%** logical checkouts hoàn tất đúng hạn. Nhóm này chiếm phần nhỏ traffic tổng nên bị che lấp trong dashboard chung. Region B, khách tiêu chuẩn và bản stable v5.0 vẫn gần bình thường.

Trong chương **Phục hồi dịch vụ** thuộc **DEVOPS_INCIDENT_MANAGEMENT**, nhiệm vụ của đội không chỉ là làm một biểu đồ chuyển từ đỏ sang xanh. Đội phải xác nhận những người dùng bị ảnh hưởng **thực sự hoàn tất được hành trình** theo cam kết, trên các vùng, nhóm khách hàng, phiên bản và vai trò quan trọng; đồng thời bảo vệ dữ liệu, xử lý tồn đọng và nói đúng phạm vi khôi phục.

> **Nguyên tắc:** Một số liệu gộp cao không chứng minh tất cả phân nhóm khỏe. Ngược lại, một phân nhóm lỗi nhỏ không tự chứng minh mọi vùng đều hỏng. **Tình trạng phục hồi luôn cần được gắn với phạm vi, hành trình, thời gian và nguồn chứng cứ**.

### 1.1. Những câu hỏi phải được trả lời

1. **Ở đâu?** Region, zone, POP, site, route hoặc cụm phụ thuộc nào đang phục vụ user journey?
2. **Ai?** Tenant/tier, tổ chức, quyền hoặc client group nào chịu tác động? Có khách trọng yếu ít traffic không?
3. **Đang dùng bản nào?** App/client version, API version, worker build, database schema, feature flag hay cấu hình nào **thực sự có hiệu lực** với từng logical operation?
4. **Làm việc gì?** Checkout, hoàn tiền, đăng nhập, xuất hóa đơn, tìm kiếm, tra cứu trạng thái?
5. **Kết quả cuối ra sao?** Thành công đúng hạn, trễ, thất bại, không rõ outcome, dữ liệu cũ/sai hoặc sai quyền?
6. **Tại thời điểm nào?** Trước incident, lúc bị ảnh hưởng, sau giảm thiểu, sau khi outcome đã đủ thời gian trưởng thành?
7. **Nguồn đo có đáng tin?** Denominator, số mẫu, sampling, clock/ingest lag, retry và cohort assignment có giữ nguyên ý nghĩa không?

Không nhất thiết mọi dịch vụ đều có cùng các chiều phân nhóm. Chỉ chọn các chiều liên quan **cơ chế và tác động**, tránh tạo hàng nghìn phân nhóm vô nghĩa rồi đánh dấu “không có lỗi” ở nhóm không có mẫu.

## 2. Phân biệt phạm vi hạ tầng, phạm vi người dùng và phạm vi dữ liệu

### 2.1. Một region có nhiều đường đi

| Chiều | Ví dụ | Điều cần lưu ý |
| --- | --- | --- |
| **Ingress region** | Edge nhận checkout ở A | Request có thể gọi backend tại region B |
| **Execution region** | Order API thực sự xử lý ở B | Region từ client header không nhất thiết là nơi chạy |
| **Data home region** | Tenant có order ledger ở A | Người ở B vẫn phụ thuộc DB A |
| **Dependency region** | Payment adapter gọi provider tại một vùng riêng | Failover API không chuyển được payment provider |
| **Read region** | App đọc trạng thái từ replica gần nhất | Writer khỏe nhưng replica gần user còn lag |
| **Recovery region** | Traffic được chuyển A → B để giảm thiểu | B có thể đầy tải; cohort và latency thay đổi |

Khi nói “region A đã khỏe”, phải chỉ ra **đang xét region nào**: nơi khách vào, nơi request chạy, nơi dữ liệu đặt, hay nơi dependency gặp lỗi. Một user journey có thể xuyên nhiều vùng; hãy ghi ít nhất **đường chính và đường phụ thuộc** trong incident notes.

### 2.2. “Khách hàng” không đơn thuần là một ID

Các cohort hữu ích có thể là:

- **Tenant tier:** enterprise/standard/free hoặc nhóm cam kết SLO khác nhau.
- **Loại nghiệp vụ:** đơn hàng định kỳ, đơn lớn, người dùng có bước phê duyệt.
- **Vai trò:** buyer, seller, support, finance; một tổ chức có nhiều vai trò.
- **Client/channel:** web, iOS, Android, SDK partner, phiên bản cũ còn hỗ trợ.
- **Phụ thuộc/provider:** payment method, shipping partner, IdP, webhook integration.
- **Cấu hình/exposure:** feature flag, canary assignment, rollout wave.
- **Cohort bị ảnh hưởng:** định nghĩa bằng **thuộc tính có trước outcome**, không chọn riêng người đã thất bại.

Không gắn raw tenant ID, user ID, email, order ID hoặc correlation ID làm label Prometheus vì **cardinality, riêng tư và chi phí**. Metrics gộp nên dùng phân loại có kiểm soát; khi cần điều tra một khách cụ thể, dùng audit/log/traces có phân quyền và bảo vệ dữ liệu theo chính sách.

### 2.3. “Phiên bản” là một vector, không chỉ một tag

Một giao dịch có thể gồm:

| Thành phần | Phiên bản/cấu hình có thể khác | Rủi ro |
| --- | --- | --- |
| Browser/app/SDK | v2.3, v2.4 | Client cũ dùng contract khác, cache policy khác |
| Gateway/edge | Build g7, rule r12 | Header/routing/auth khác theo region |
| API | Stable v5.0, canary v5.1 | Một số cohort mới nhận code mới |
| Worker bất đồng bộ | Worker w14 hoặc w15 | Job tạo ở v5.0 có thể được xử lý bằng w15 |
| Database/schema | Migration m42 | Rollback app không tự rollback dữ liệu |
| Feature flag | Flag ON/OFF, policy revision | Cùng binary version nhưng khác hành vi |
| Config/dependency | Retry, timeout, region target, pool | Cùng v5.1 nhưng A và B khác cấu hình |

Vì vậy, “lỗi ở version v5.1” có thể thực chất là **sự tương tác giữa v5.1 và cấu hình vùng A áp dụng cho tenant enterprise**. Muốn suy cơ chế, phải kiểm tra **binary version, effective config và đường phụ thuộc**, không chỉ tên release ở dashboard.

### 2.4. Ghi phiên bản tại thời điểm nào?

Một **logical checkout** được khởi tạo lúc 09:12 bằng API v5.1 có thể hoàn tất lúc 09:15 bởi worker v5.0 sau rollback, rồi người dùng xem trạng thái qua web client v3.4. Nếu gắn toàn bộ giao dịch với “version đang chạy lúc hoàn tất”, dữ liệu sẽ bị dịch nhãn và tạo ra ảo giác rằng phiên bản mới đã hết lỗi.

Cần ghi riêng:

- `entry_version_at_start`: phiên bản nhận logical intent ban đầu.
- `cohort_assignment_at_start`: quy tắc phân nhóm trước khi biết kết quả.
- `feature_exposure_at_start` và **effective configuration**, nếu là giả thuyết.
- `worker_version_at_processing` và `read_path_version_at_observation`.
- `T_apply` và `T_effective` của thay đổi; request đang in-flight có thể qua nhiều trạng thái.

Trong phép so trước–sau, cần định nghĩa rõ dùng **phiên bản tại lúc bắt đầu** hay **phiên bản thực sự xử lý bước nghi ngờ**. Không âm thầm thay định nghĩa giữa các cửa sổ.

## 3. Lập ma trận trạng thái để không bỏ sót giao điểm

### 3.1. Mô hình ma trận đa chiều

```mermaid
flowchart TD
    J[Hành trình: checkout -> xác nhận] --> R{Vùng chịu ảnh hưởng}
    R --> A[Region A]
    R --> B[Region B]
    A --> T1{Tenant tier}
    B --> T2{Tenant tier}
    T1 --> AE[Enterprise A]
    T1 --> AS[Standard A]
    T2 --> BE[Enterprise B]
    T2 --> BS[Standard B]
    AE --> V1[v5.0 stable / v5.1 canary]
    AS --> V2[v5.0 stable / v5.1 canary]
    BE --> V3[v5.0 stable / v5.1 canary]
    BS --> V4[v5.0 stable / v5.1 canary]
    V1 --> E[Đối chiếu business SLI, safety và số mẫu]
    V2 --> E
    V3 --> E
    V4 --> E
```

Mỗi **ô** là một giao điểm: ví dụ `region=A, tier=enterprise, entry_version=v5.1`. Có thể bổ sung role, payment method hoặc client version nếu bằng chứng cho thấy chúng ảnh hưởng tới cùng journey. Mục đích không phải lập đầy đủ tích Descartes trong mọi outage mà là **bao phủ những nhóm đã bị ảnh hưởng, nhóm đối chứng hợp lý và các nhóm rủi ro cao**.

### 3.2. Trạng thái phải tách kết quả với chất lượng bằng chứng

| Trạng thái ô | Nghĩa vận hành | Bằng chứng cần |
| --- | --- | --- |
| **HEALTHY** | User journey đạt gate theo cohort đủ hạn và an toàn | Count/denominator, outcome, stability, hard gates |
| **DEGRADED** | Có kết quả nhưng dưới ngưỡng hoặc chậm hơn cam kết | SLI/latency, phạm vi tác động |
| **FAILED** | Không thực hiện được một hành trình trọng yếu | Errors, timeouts, business states |
| **RECOVERING** | Chỉ số đang cải thiện, chưa đủ cửa sổ hoặc còn tác động | Trend, backlog, data safety |
| **DISABLED** | Chức năng/route bị chủ động tắt để bảo vệ | Effective feature flag/routing và ảnh hưởng user |
| **UNKNOWN/UNVERIFIED** | Mẫu ít, nguồn đo thiếu hoặc chưa thử đường đó | Coverage, freshness, lý do thiếu chứng cứ |
| **UNSAFE** | Có bằng chứng lỗi phân quyền, dữ liệu/trạng thái hoặc side effect nguy hiểm | Audit, incident security/data escalation |

Một ô **không có traffic** không được tự đặt HEALTHY vì không có lỗi; có thể cần synthetic an toàn hoặc một trạng thái **UNVERIFIED**. Một ô có tỷ lệ thành công cao nhưng xuất hiện **unauthorized access/duplicate charge** vẫn **không đạt hard safety gate**.

### 3.3. Mẫu bảng điều hành

| Region | Tenant/tier | Exposure | Hành trình | Trạng thái | Lý do và việc tiếp theo |
| --- | --- | --- | --- | --- | --- |
| A | Enterprise | v5.1 + flag X | Checkout confirmation | DEGRADED | Chỉ 84%; kiểm tra đường đọc trạng thái |
| A | Enterprise | v5.0 stable | Checkout confirmation | HEALTHY | Đủ ngưỡng; theo dõi shared dependency |
| A | Standard | v5.1 | Checkout confirmation | HEALTHY | Đối chứng theo cùng vùng nhưng khác tier |
| B | Enterprise | v5.1 | Checkout confirmation | HEALTHY | Đối chứng theo cùng tier/version nhưng khác vùng |
| B | Standard | v5.0 | Checkout confirmation | HEALTHY | Đối chứng nền, không chứng minh mọi đường đều khỏe |
| A | Enterprise | Mobile legacy | Invoice download | UNVERIFIED | Chưa có synthetic/real-user sample đủ tin |

Bảng chỉ minh họa. **Trạng thái là thuộc tính của một hành trình trong một phạm vi tại một cửa sổ**, không phải nhãn vĩnh viễn của một tenant hay bản phát hành. Nếu kết quả thay đổi, lưu snapshot với mốc thời gian và lý do.

## 4. SLI theo logical operation thay vì tỷ lệ HTTP gộp

### 4.1. Định nghĩa success trước khi nhìn dashboard

Ví dụ journey checkout: một logical order được xác nhận ở nguồn nghiệp vụ và **người mua nhìn thấy trạng thái CONFIRMED trong 2 phút** kể từ khi khởi tạo. HTTP `202 Accepted` hoặc broker ACK **chưa đủ**.

```text
Checkout end-to-end on-time SLI cho mỗi ô
  = logical checkouts hợp lệ đã được xác minh CONFIRMED
    và hiển thị đúng hạn
    / logical checkouts hợp lệ khởi tạo trong cohort,
      đã đủ 2 phút để đánh giá

Ví dụ ô A / Enterprise / v5.1:
  168 / 200 = 84,0%
```

Tử số và mẫu số phải dựa trên **logical operation ID**, không đếm mỗi retry thành một đơn mới. Nếu outcome chưa xác định vì audit/ingest lỗi, ghi **UNKNOWN**, không loại khỏi mẫu số chỉ để cải thiện tỷ lệ. Nếu business rule từ chối đơn hợp lệ như “hết hàng” theo hợp đồng, phải phân biệt **kết quả nghiệp vụ hợp lệ** với **lỗi của dịch vụ** theo định nghĩa SLI được phê duyệt.

### 4.2. Thời gian trưởng thành của outcome

Với deadline 2 phút, muốn đánh giá toàn bộ cohort bắt đầu **09:35–09:45**, phải chờ ít nhất **09:47**; nếu audit ingest chậm tối đa 2 phút trong hệ đo giả định, có thể cần đến **09:49** mới chốt. Trong khi chờ, có thể theo dõi các tín hiệu sớm để phản ứng với rủi ro, nhưng **không lấy những order chưa đủ hạn làm tỷ lệ phục hồi cuối**.

Cần ghi:

- `T0`: user journey bắt đầu lệch baseline.
- `T_detect`: cảnh báo/đội trực nhận biết.
- `T_decide/T_apply/T_effective`: quyết định, thao tác, traffic **thực sự** nhận thay đổi.
- `T_window_end`, `T_mature`, `T_evaluate`: kết thúc cohort, đủ deadline/ingest, đánh giá.
- `T_recovered`: IC xác nhận theo tiêu chí đã thống nhất.

Nếu version rollback lúc 09:21, các operation khởi tạo trước đó có thể hoàn tất sau 09:21. Không gắn tất cả lỗi tại 09:22 cho binary mới bằng cách nhìn “current deployment version”.

### 4.3. SLI theo nhóm phải có denominator và độ tin cậy

Trong báo cáo, tối thiểu có:

| Thuộc tính | Vì sao cần |
| --- | --- |
| Tập logical operations đủ điều kiện | Không trộn retries, synthetic với real users hoặc dữ liệu sai loại |
| Cohort frozen tại thời điểm bắt đầu | Không tạo nhóm dựa trên outcome |
| Numerator, denominator và số UNKNOWN | Đánh giá tỉ lệ mà không che missingness |
| Source and event time | Biết số liệu đo từ đâu, không nhầm event/ingest |
| Deadline và maturity | Không gán premature success/failure |
| Client/API/worker/config exposure | Không gắn nhãn version sai |
| Traffic/load, request mix | Có đối chiếu tương đương khi suy nguyên nhân |
| Business/data safety | Không bỏ qua trạng thái trùng hoặc sai quyền |
| Chất lượng đo và sample size | Không coi 1/1 hoặc no-data là bằng chứng khỏe toàn nhóm |

Với nhóm ít traffic như doanh nghiệp lớn chỉ thực hiện một tác vụ hiếm trong một giờ, tỷ lệ 1/1 thành công **không chứng minh** hệ thống ổn định ở peak. Có thể dùng synthetic được phê duyệt, mở rộng cửa sổ hoặc giữ UNVERIFIED và ghi rủi ro theo policy; không tạo giao dịch thật chỉ để đủ mẫu.

## 5. Toán học của việc đối chiếu: tỷ lệ gộp có thể đánh lừa

### 5.1. Tỷ lệ đúng phải dùng tổng tử số chia tổng mẫu số

Giả sử **dữ liệu giả định** từ một cửa sổ 10 phút:

| Nhóm | Thành công đúng hạn | Tổng operations | Tỷ lệ |
| --- | ---: | ---: | ---: |
| Region A, nhóm bị ảnh hưởng | 120 | 200 | **60,0%** |
| Region B, nhóm còn lại | 9.790 | 9.800 | **≈ 99,90%** |
| Toàn bộ | **9.910** | **10.000** | **99,10%** |

Tỷ lệ gộp **99,10%** có thể vượt một ngưỡng giả định **99,0%** dù một nhóm người dùng vẫn chỉ thành công **60%**. Sai lầm không nằm ở phép chia 9.910/10.000: nó là **phép gộp đúng toán học nhưng không đủ để quyết định khôi phục theo impact**.

Nếu dùng trung bình không trọng số của 60,0% và 99,90%, ta được khoảng 79,95%, **không phải tỷ lệ toàn dịch vụ** khi số lượng requests chênh nhau. Trong báo cáo, phải ghi **cả tỷ lệ có trọng số** lẫn trạng thái các **nhóm trọng yếu**.

### 5.2. Simpson's paradox: cùng hướng trong từng vùng, hướng ngược khi gộp

Một ví dụ khái niệm khác, **không phải dữ liệu thực**:

| Vùng | Canary success | Stable success | So trong vùng |
| --- | ---: | ---: | --- |
| A – workload khó | 81/90 = **90,0%** | 8/10 = **80,0%** | Canary cao hơn |
| B – workload dễ | 10/10 = **100,0%** | 85/90 = **94,44%** | Canary cao hơn |
| **Gộp hai vùng** | 91/100 = **91,0%** | 93/100 = **93,0%** | Canary thấp hơn |

Trong **mỗi vùng**, canary tốt hơn stable; nhưng khi gộp, canary nhìn **thấp hơn** vì có tới 90% traffic canary ở vùng A khó, trong khi stable tập trung ở vùng B dễ. Đây là một dạng của **Simpson's paradox**: kết luận từ dữ liệu gộp có thể đảo chiều khi xét cấu trúc nhóm.

**Không suy từ ví dụ rằng canary thật sự cải thiện hệ thống.** Các nhóm có số mẫu nhỏ, cách assignment không ngẫu nhiên và còn khác request mix; phép tính chỉ minh họa vì sao **trọng số và biến gây nhiễu** quan trọng. Muốn đánh giá tác động release cần cohort tương đương, cùng thời gian, version exposure rõ, kiểm soát shared dependencies và đủ mẫu.

### 5.3. Chênh lệch trước–sau, canary–stable và chênh lệch của chênh lệch

Giả sử cùng vùng và tenant tier, tỷ lệ thành công canary giảm từ 99,4% xuống 92,0%, stable từ 99,5% xuống 98,8%:

```text
Canary trước -> sau: 92,0 - 99,4 = -7,4 điểm %
Stable trước -> sau: 98,8 - 99,5 = -0,7 điểm %

Difference-in-differences (mô tả)
  = (-7,4) - (-0,7)
  = -6,7 điểm phần trăm
```

Đây là **sự khác biệt của hai mức thay đổi quan sát**, không phải ước lượng nhân quả được bảo đảm. Muốn diễn giải sâu phải xem các giả định **xu hướng song song nếu không can thiệp, cohort ổn định, không có thay đổi đồng thời đặc thù và không có spillover**. Trong hệ thống phân tán, canary và stable có thể dùng chung DB, queue, provider; lỗi từ canary đôi khi làm stable suy giảm.

### 5.4. Cách đọc “không khác biệt” cũng phải thận trọng

Canary và stable cùng suy giảm có thể do:

- Một shared dependency lỗi, không liên quan code.
- Canary tăng tải DB chung khiến stable cùng chịu lỗi.
- Rollout đã lan sang stable vì gắn nhãn version sai hoặc flag ở gateway.
- Cả hai nhóm đều dùng SDK lỗi hoặc backend worker mới.
- Metric đã mất nhãn, sampling thay đổi hoặc quá ít mẫu.
- Traffic mix khác nhau làm sự khác biệt bị che.

Không đủ cơ sở nói “bản mới vô can” chỉ vì hai tỷ lệ bằng nhau. Phải so **cơ chế, phạm vi thực tế và nguồn độc lập**.

## 6. Một phương pháp đối chiếu có thể tái sử dụng

### Bước 1. Xác nhận user impact và những nhóm không được bỏ sót

Trong Incident Command, bắt đầu bằng câu: **“Ai không hoàn tất được hành trình nào và từ lúc nào?”**. Ghi severity theo chính sách, số logical operations ảnh hưởng, mất chức năng/latency/data impact, tổ chức/vùng/role có rủi ro cao. Không chọn vùng chỉ vì dashboard của đội đặt mặc định ở vùng đó.

### Bước 2. Vẽ đường đi thực của một logical operation

Ghi ingress → API → queue/worker → DB/ledger → read model → client, kèm region, tenant home, binary version, flag revision và dependencies. Với đa vùng, kiểm tra hoạt động failover và data sovereignty/isolation theo chính sách; không tự route khách qua vùng khác khi chưa bảo đảm ràng buộc dữ liệu.

### Bước 3. Chọn chiều phân nhóm nhỏ nhưng có tác dụng phân biệt

Tối thiểu xem:

- Affected region và vùng không bị ảnh hưởng.
- Affected tier/tenant/role và một cohort tương đương.
- Stable/canary hoặc phiên bản/client/flag exposure liên quan.
- Hành trình/route chủ yếu; không trộn checkout với xem catalog.

Nếu một ô ít mẫu nhưng rủi ro cao, **không bỏ ô**; đánh dấu UNVERIFIED, dùng synthetic an toàn và owner để xác minh.

### Bước 4. Cố định định nghĩa cohort và SLI

Định nghĩa logical operation, started-at cohort, success đúng hạn, unknown và các loại trừ hợp lệ trước khi đọc số liệu. Đối chiếu denominator giữa ingress/audit/ledger nếu pipeline gặp lỗi. Ghi cả cấu hình **tại lúc exposure thực** và version ở các bước sau nếu khác nhau.

### Bước 5. Đo baseline và cửa sổ incident

Tìm baseline hợp lý theo cùng giờ, weekday, load và route, nhưng không trì hoãn giảm thiểu để có baseline hoàn hảo. So theo cả chiều **within-region** (canary vs stable trong A), **within-tier** (enterprise A vs B), **within-version** (v5.1 ở A vs B) và **within-journey**; đừng chỉ so A-v5.1 với B-v5.0 rồi kết luận release.

### Bước 6. Đánh giá sai lệch và giả thuyết cạnh tranh

Viết dự đoán có thể bác bỏ:

- **Bug riêng v5.1:** v5.1 ở cả A/B hoặc các tier liên quan sẽ suy giảm tương tự khi cùng đường code.
- **Vấn đề region A chung:** stable và canary ở A cùng suy giảm, ít phụ thuộc tier.
- **Quy tắc enterprise riêng:** enterprise ở cả hai vùng có thể chịu ảnh hưởng, trừ khi policy chỉ áp dụng tại A.
- **Tương tác A × enterprise × v5.1:** chính ô này suy giảm, các ô lân cận khỏe.
- **Telemetry sai:** audit/source độc lập không thấy suy giảm, chỉ query dashboard lệch.

Các giả thuyết có thể cùng đúng; thứ tự kiểm tra ưu tiên **giá trị phân biệt, impact, thời gian và an toàn**.

### Bước 7. Chọn giảm thiểu được kiểm soát và ghi mốc hiệu lực

IC có thể rollback, tắt flag, giới hạn cohort hoặc chuyển traffic có rào chắn; giữ audit owner, phạm vi, rollback và guardrails. **Không trì hoãn biện pháp giảm thiểu an toàn khi user impact lớn chỉ để giữ thí nghiệm hoàn hảo**. Nếu nhiều thay đổi đồng thời, ghi rõ không tách được hiệu quả riêng của mỗi thay đổi.

### Bước 8. Đánh giá tất cả ô trọng yếu sau can thiệp

Kiểm tra:

- Cửa sổ đủ hạn outcome theo logic và ingest lag.
- Success/error/latency từng ô và tổng số mẫu.
- Tính năng không bị tắt ẩn, data freshness và authorization gates.
- Backlog, retry/DLQ, operations cũ đang pending và unknown.
- Tác động lan vùng hoặc shared dependency/saturation.
- Tính ổn định qua cửa sổ/tải đại diện, không chỉ khi traffic giảm.

### Bước 9. Công bố trạng thái theo phạm vi đã xác minh

Nếu A-enterprise-v5.1 chưa khỏe, không nói “toàn dịch vụ recovered”. Có thể báo “checkout stable ở đa số vùng; nhóm enterprise tại A trên v5.1 vẫn suy giảm” với số liệu được kiểm chứng và kế hoạch cập nhật. Khi tất cả **critical scope gates** đạt, IC có thể xác nhận theo chính sách và bàn giao tồn đọng có owner.

```mermaid
flowchart TD
    A[User journey suy giảm] --> B[Chốt region x tenant x version và T0]
    B --> C[Định nghĩa logical SLI, count, denominator, cohort]
    C --> D[So baseline, canary/stable, affected/unaffected]
    D --> E{Dữ liệu đủ tin và phép so tương đương?}
    E -- Không --> F[Đánh dấu UNVERIFIED, tìm nguồn độc lập]
    F --> D
    E -- Có --> G[Đặt giả thuyết có phản chứng]
    G --> H[IC chọn giảm thiểu an toàn với guardrails]
    H --> I[Đo sau T_effective qua cửa sổ trưởng thành]
    I --> J{Mọi ô critical, safety, data gates đạt?}
    J -- Chưa --> K[DEGRADED/RECOVERING, xử lý cohort còn lỗi]
    K --> G
    J -- Đạt --> L[IC xác nhận recovered theo scope, giám sát và bàn giao]
```

## 7. Đối chiếu sau failover, routing, rollback và feature flag

### 7.1. Failover không đồng nghĩa mỗi vùng đã phục hồi

Khi chuyển traffic từ A sang B, phải theo dõi đồng thời:

| Nhóm | Trước | Sau | Câu hỏi |
| --- | --- | --- | --- |
| Khách vốn ở A, hiện phục vụ tại B | A suy giảm | B tiếp nhận | B có đủ capacity và quyền dữ liệu của khách A không? |
| Khách vốn ở B | B khỏe | B nhận thêm traffic | Có bị spillover do tải mới không? |
| Tenant có dữ liệu đặt ở A | Đọc/ghi tại A | Có thể cross-region | RPO/RTO, residency, data consistency và latency ra sao? |
| Client/session cũ | Endpoint cũ ở A | Cache DNS/session stickiness có thể còn | Có nhóm vẫn bị route về A không? |
| Async jobs | Worker ở A | Worker ở B có thể xử lý job A | Version/schema/idempotency có tương thích không? |

Không đánh giá chỉ bằng `new_requests_success_B` khi **khách A chưa tới B vì DNS TTL/session pinning**. Hãy theo **original affected cohort** và đường xử lý thực. Việc chuyển vùng phải tuân quyền, compliance, replication safety và capacity guardrails.

### 7.2. Rollback canary: version cũ có thể phải xử lý state mới

Rollback API v5.1 về v5.0 có thể phục hồi HTTP nhưng:

- Database migration/schema chưa rollback hoặc không thể rollback an toàn.
- Queue chứa message do v5.1 tạo, được worker v5.0 nhận.
- Client v5.1 vẫn đang chạy ở người dùng.
- Feature flag của region A vẫn bật hành vi mới.
- Cache/session có config mới dù pod binary đã cũ.

Vì vậy cần đo **version exposure ở từng bước** và compatibility, không kết luận “hết v5.1” từ deployment list. Không replay message thanh toán chỉ để kiểm tra rollback.

### 7.3. Feature flag: assignment và trạng thái có hiệu lực

Một flag có thể ON cho `enterprise region A` nhưng OFF ở B, hoặc được cache theo user trong nhiều phút. Ghi:

- Flag name, revision, rule, segment và tỷ lệ exposure.
- Actual flag evaluation trong request/operation, không chỉ console state.
- Rule precedence, tenant override, session stickiness.
- T_effective tại từng region/pod/client nếu có.
- Rollback flag có tác động tới operation in-flight hay chỉ operation mới.

Trong đối chiếu, so **những người thực sự nhận thay đổi** và **những người được phân vào cohort**; hai nhóm có thể khác khi propagation chậm. Phải nêu rõ đang dùng cách phân tích nào để tránh làm sai mẫu số.

### 7.4. Ở vùng dự phòng, telemetry cũng có thể khác

Prometheus scrape labels, log pipeline, tracing sample rate, OTEL collector, time sync và retention có thể khác giữa A/B. Một vùng ít logs lỗi hơn **không chắc** khỏe hơn nếu log sampling thấp hoặc series missing. So business ledger/ingress và nguồn audit có ngữ nghĩa chung; ghi những chỗ không so sánh được.

## 8. Truy vấn minh họa: từ dashboard tới chứng cứ theo cohort

**Tất cả metric, label, table và query dưới đây là minh họa.** Hệ thống thật cần kiểm tra tên, units, sample policy, quyền truy cập, index và khả năng chịu tải trước khi dùng, nhất là khi đang incident. Không chạy full scan dữ liệu lớn hay truy vấn log rộng quá mức.

### 8.1. HTTP 5xx theo region, tier và version

```promql
# Giả định labels: region, tenant_tier, api_version.
# Đây là HTTP SLI, KHÔNG thay thế checkout business SLI.
sum by (region, tenant_tier, api_version) (
  rate(http_server_requests_total{
    service="checkout-api",
    route="/checkout",
    status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region, tenant_tier, api_version) (
    rate(http_server_requests_total{
      service="checkout-api",
      route="/checkout"
    }[5m])
  ),
  1e-6
)
```

Một chuỗi 5xx không tồn tại có thể khiến biểu thức **không trả series**, không tự động là 0%; kiểm tra mẫu số và freshness của telemetry. `api_version` phải là **version thực nhận request**, không phải latest deployment ở region. Label `tenant_tier` phải là phân loại có cardinality thấp và không lộ dữ liệu.

### 8.2. Xem số requests, không chỉ tỷ lệ

```promql
sum by (region, tenant_tier, api_version) (
  increase(http_server_requests_total{
    service="checkout-api",
    route="/checkout"
  }[10m])
)
```

Đây là **số HTTP requests ước lượng từ counter** trong khoảng, không tự là số logical checkouts: retries có thể làm nhiều requests trên một operation. Cần business audit hoặc counter dedupe theo operation để tính recovery SLI.

### 8.3. Kiểm tra khác biệt giữa logical arrival và retry amplification

```promql
# Giả định mỗi logical checkout chỉ được đếm 1 lần tại entrypoint.
sum by (region, tenant_tier) (
  rate(checkout_logical_started_total[5m])
)
```

```promql
# Giả định outbound attempts được instrument theo dependency.
sum by (region, tenant_tier, dependency) (
  rate(checkout_dependency_attempts_total[5m])
)
```

Nếu retries tăng, tổng HTTP requests hoặc dependency attempts có thể tăng trong khi số logical operations **không đổi**. Không diễn giải tổng requests tăng thành “nhiều khách hơn” hoặc thành sự phục hồi khả năng tiếp nhận.

### 8.4. Truy vấn theo started-at cohort từ business audit

Giả định bảng `checkout_journey_audit` có **một row cho mỗi logical checkout**, với các thuộc tính tại thời điểm bắt đầu đã được xác thực/đóng băng và kết quả audit đủ kiểm chứng:

```sql
-- PostgreSQL-like, các tham số phải được bind.
-- :window_start, :window_end, :as_of_time, :allowed_scope
-- Giả định deadline cố định 2 phút và ingest safety 2 phút.
SELECT
    entry_region,
    tenant_tier_at_start,
    api_version_at_start,
    COUNT(*) AS eligible_logical_checkouts,
    COUNT(*) FILTER (
      WHERE business_outcome = 'VERIFIED_ON_TIME_SUCCESS'
    ) AS verified_on_time,
    COUNT(*) FILTER (
      WHERE business_outcome = 'UNKNOWN'
    ) AS unknown_outcomes
FROM checkout_journey_audit
WHERE approved_scope = :allowed_scope
  AND is_eligible = TRUE
  AND started_at >= :window_start
  AND started_at < :window_end
  AND started_at <= :as_of_time
                    - INTERVAL '2 minutes'
                    - INTERVAL '2 minutes'
GROUP BY entry_region, tenant_tier_at_start, api_version_at_start
ORDER BY entry_region, tenant_tier_at_start, api_version_at_start;
```

Yêu cầu chặt chẽ của schema giả định:

- `business_outcome` là **trạng thái đánh giá theo deadline từ audit**, không phải current order state vừa bị thay đổi sau khi quá hạn.
- `VERIFIED_ON_TIME_SUCCESS` và `UNKNOWN` **loại trừ nhau**; known late/failed không nằm trong tử số.
- `entry_region` là vùng gán tại intent, **không tự đồng nghĩa** execution region; nếu cần xác minh failover phải có thêm trường thực tế.
- `api_version_at_start` không tự chứng minh worker/read path cùng version; audit phiên bản đa hop riêng.
- `approved_scope` là một scope được kiểm soát quyền, không phải giá trị truyền từ client mà không xác thực.
- Mẫu số audit phải đủ độc lập và đầy đủ; nếu mất ingress records, con số “eligible” có thể thiếu.
- Truy vấn có thể phải dùng materialized aggregates/thống kê đã chuẩn bị để không làm DB quá tải.

Cách trừ thêm 2 phút ingest chỉ là **đệm thời gian minh họa**. Trong hệ thống thật phải có bằng chứng về **high watermark/audit completeness**, không mặc định đệm cố định luôn giải quyết mọi delayed records.

### 8.5. Ma trận kiểm tra bằng một bảng thay vì hàng chục biểu đồ

Một bản ghi kết quả đủ tái hiện nên có:

```text
incident / user_journey / source / time_window:
region_at_entry, execution_region, data_home_region:
tenant_tier, role_class, client_version, assignment:
api_version_at_start, worker_version, feature_flag_revision:
T_apply / T_effective / outcome_deadline / audit_mature_at:
eligible_count / verified_on_time / known_not_on_time / unknown:
SLI rate hoặc logical bounds khi có UNKNOWN:
business data correctness, freshness, authorized accessibility:
shared dependencies, queue/backlog, retry, DLQ:
quality: sampler/coverage/clock/ingest lag:
state: HEALTHY/DEGRADED/UNKNOWN/RECOVERING/UNSAFE:
owner, evidence link, decision, next review:
```

Không bắt buộc thu mọi trường với độ chi tiết per-user trong một dashboard chung. Ghi đủ để **đối chiếu đúng câu hỏi**, bảo vệ quyền truy cập vào logs/traces và tránh làm tăng cardinality metrics.

## 9. Case study giả định: một giao điểm nhỏ bị che bởi tỷ lệ toàn dịch vụ

> **Toàn bộ tên release, mốc giờ, config, số mẫu, ngưỡng và quyết định của ca này là giả định đào tạo.** Không coi các con số là SLO, policy canary hoặc đề xuất cấu hình sẵn áp dụng production.

### 9.1. Hành trình và giới hạn phục hồi

Một hệ thống checkout hỗ trợ hai vùng **A và B**, hai nhóm khách **Enterprise và Standard**, và hai API releases **v5.0 stable và v5.1 canary**. Version không nói gì về client hay worker nếu chưa có audit riêng.

Hành trình được đo: một **logical checkout** hợp lệ được ghi trạng thái cuối `CONFIRMED` tại nguồn và **người dùng nhìn thấy xác nhận đúng trong 2 phút**. Điều kiện dữ liệu:

- Không có duplicate payment/charge hoặc mất order.
- Không trả state của tenant khác, không làm sai quyền đọc.
- Độ mới của read model phù hợp contract xác nhận trong 2 phút.
- Pending/unknown cũ được đối soát hoặc có kế hoạch xử lý theo chính sách.
- Recovery gates ví dụ: **mỗi ô trọng yếu ≥ 99,0% trong hai started-at cohorts 10 phút liên tiếp đã đủ hạn**, telemetry đáng tin, đủ mẫu theo policy và safety gates đạt.

Các thời hạn, ngưỡng và số mẫu này là **mẫu đào tạo**. Một tổ chức thật cần xác định nhóm nào quan trọng, kích thước mẫu nào đủ, và có được kết thúc incident khi tồn residual operations hay không.

### 9.2. Kiến trúc có thể gây tương tác ba chiều

```mermaid
flowchart LR
    U[Buyer: A/B, Enterprise/Standard] --> G[Region-aware Gateway]
    G --> C[Checkout API v5.0 / v5.1]
    C --> W[(Canonical Order Writer)]
    W --> Q[[Order Events]]
    Q --> K[Order Worker]
    K --> W
    W --> R[(Region-specific Read Model)]
    R --> S[Order Status API]
    S --> U
    F[Feature flag rule theo region/tier/version] -.-> C
    F -.-> S
```

Một rule mới `status_read_path_v2` áp dụng ở **region A + tenant Enterprise + v5.1**. Vì một khác biệt cấu hình giả định, đường đọc trạng thái cho giao điểm này dùng read model chưa bắt kịp revision sau checkout. Các orders vẫn được canonical writer ghi an toàn; nhiều người dùng không thấy `CONFIRMED` trong 2 phút. Đây là **freshness/user-visibility failure**, không mặc định là lỗi thanh toán.

Các nhóm lân cận dùng đường đọc khác:

- **A + Enterprise + v5.0:** binary stable không bật đường mới.
- **A + Standard + v5.1:** rule không áp dụng Standard.
- **B + Enterprise + v5.1:** có phiên bản v5.1 nhưng config region B dùng read model đủ mới.

Đây là trường hợp tương tác **region × tier × version/config**, không phải “mọi khách tại A lỗi” hoặc “mọi v5.1 lỗi”.

### 9.3. Timeline theo đúng hiệu lực và ảnh hưởng

| Mốc UTC giả định | Sự kiện | Điều có thể kết luận |
| --- | --- | --- |
| 08:40–08:50 | Các nhóm ổn định gần baseline | Cửa sổ so sánh |
| 09:02 | Rule v5.1 cho Enterprise tại A có hiệu lực | Ứng viên thay đổi, không tự là kết luận |
| 09:04 | User-visible checkout completion bắt đầu suy giảm tại giao điểm | **T0 tác động người dùng** |
| 09:07 | Alert về biến động SLI và phản ánh hỗ trợ tới đội trực, dù tỷ lệ gộp vẫn trên ngưỡng phục hồi minh họa | T_detect; sau T0 |
| 09:10 | IC mở bridge, phân công theo region/tier/version và data read path | Điều phối |
| 09:10–09:20 | Cửa sổ incident cho từng ô | Chưa chốt kết quả khi chưa đủ hạn |
| 09:14 | Đối chiếu A Enterprise v5.1 với ba cohort lân cận, xem phiên bản config | Giả thuyết tương tác được ưu tiên |
| 09:18 | IC chấp thuận đưa read path của ô ảnh hưởng về tuyến đã xác minh, có guardrails capacity | Quyết định giảm thiểu |
| 09:21 | Flag evaluation xác minh route mới có hiệu lực cho operations mới | T_effective |
| 09:25–09:35 | Verify cohort 1 | Đợi deadline 2 phút + ingest |
| 09:35–09:45 | Verify cohort 2 | Không chốt tại 09:45 |
| 09:49 | Hai cohort đủ hạn, audit có dữ liệu; kiểm tra safety, queue và capacity | Có cơ sở xét phục hồi |
| 09:52 | IC xác nhận recovered trong phạm vi theo policy giả định | T_recovered |
| Sau 09:52 | Giám sát luồng cũ, tổng kết config/read model | Theo dõi và postmortem |

Lúc 09:14 chưa có **kết quả hoàn chỉnh của cửa sổ kết thúc 09:20**. Đội dùng tín hiệu thực tế đã trưởng thành trước 09:14, traces và flag evaluation để ưu tiên giả thuyết; bảng tổng 09:10–09:20 chỉ được chốt **sau 09:24** với ingest margin giả định. Không đưa bảng hoàn chỉnh vào timeline tại thời điểm đội chưa có thể biết.

### 9.4. Dữ liệu giả định theo tám giao điểm

Bảng sau giả định lưu lượng của mỗi ô tương đối ổn định giữa ba cửa sổ, đủ mẫu theo **chính sách của case**, tất cả cohorts đã đủ 2 phút và đã được đối soát. **Mỗi ô ghi confirmed-and-visible-on-time / eligible logical checkouts**; không phải số HTTP requests. Các con số minh họa cố ý để một ô rất kém có thể bị tổng gộp che lấp.

| Region | Tier | API tại lúc bắt đầu | n/cửa sổ | Incident 09:10–09:20 | Verify 1 09:25–09:35 | Verify 2 09:35–09:45 |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| **A** | **Enterprise** | **v5.1** | **200** | **168/200 = 84,0%** | **198/200 = 99,0%** | **199/200 = 99,5%** |
| A | Enterprise | v5.0 | 300 | 298/300 = 99,33% | 298/300 = 99,33% | 299/300 = 99,67% |
| A | Standard | v5.1 | 800 | 797/800 = 99,63% | 797/800 = 99,63% | 798/800 = 99,75% |
| A | Standard | v5.0 | 1.700 | 1.695/1.700 = 99,71% | 1.696/1.700 = 99,76% | 1.696/1.700 = 99,76% |
| B | Enterprise | v5.1 | 500 | 498/500 = 99,60% | 498/500 = 99,60% | 498/500 = 99,60% |
| B | Enterprise | v5.0 | 500 | 498/500 = 99,60% | 499/500 = 99,80% | 498/500 = 99,60% |
| B | Standard | v5.1 | 2.000 | 1.996/2.000 = 99,80% | 1.996/2.000 = 99,80% | 1.997/2.000 = 99,85% |
| B | Standard | v5.0 | 4.000 | 3.994/4.000 = 99,85% | 3.994/4.000 = 99,85% | 3.995/4.000 = 99,88% |
| **Tổng** | — | — | **10.000** | **9.944/10.000 = 99,44%** | **9.976/10.000 = 99,76%** | **9.980/10.000 = 99,80%** |

**Diễn giải số liệu:**

1. **Tổng 99,44% trong incident** vẫn vượt ngưỡng gộp 99,0% giả định, nhưng giao điểm **A–Enterprise–v5.1 chỉ 84,0%**; không thể gọi toàn dịch vụ đã phục hồi.
2. Trong cùng **region A + Enterprise**, stable v5.0 đạt 99,33% trong khi v5.1 đạt 84,0%; gợi ý yếu tố exposure/version nhưng chưa đủ chứng minh binary có bug.
3. Trong cùng **region A + v5.1**, Standard đạt 99,63%; nhóm Enterprise chịu khác biệt rõ.
4. Trong cùng **Enterprise + v5.1**, region B đạt 99,60%; yếu tố vùng hoặc config theo vùng quan trọng.
5. Verify 1 và Verify 2 đều có **tất cả tám ô đạt ngưỡng tỷ lệ ≥ 99,0%** theo dữ liệu giả định; cải thiện mạnh nhất ở ô từng lỗi.
6. Những kết quả này **ủng hộ** giả thuyết rule/đường đọc tương tác ba chiều, không chứng minh mọi thay đổi cùng lúc đều vô can hoặc mọi dữ liệu cũ đã được xử lý.

Kiểm tra lại tổng một cách minh bạch:

```text
Incident successes:
  168 + 298 + 797 + 1695 + 498 + 498 + 1996 + 3994
= 9.944 trên 10.000 = 99,44%

Verify 1 successes:
  198 + 298 + 797 + 1696 + 498 + 499 + 1996 + 3994
= 9.976 trên 10.000 = 99,76%

Verify 2 successes:
  199 + 299 + 798 + 1696 + 498 + 498 + 1997 + 3995
= 9.980 trên 10.000 = 99,80%
```

**Không** đọc tỷ lệ gộp tăng +0,32 điểm phần trăm từ incident tới Verify 1 như một thay thế cho việc ô A–Enterprise–v5.1 tăng **+15,0 điểm phần trăm**. Phân nhóm cho thấy **ai** đã được phục hồi, tổng gộp chỉ nói bức tranh lưu lượng có trọng số.

Ngưỡng **phát hiện sự cố** và ngưỡng **xác nhận phục hồi** không nhất thiết trùng nhau: một cảnh báo có thể dựa vào độ lệch so baseline, tốc độ suy giảm hoặc SLI của phân nhóm trọng yếu, trong khi quyết định recovered còn yêu cầu nhiều cửa sổ trưởng thành và hard gates. Không suy rằng vì tổng trên 99,0% nên alert lúc 09:07 là sai.

### 9.5. SLI đạt chưa đủ: những gate còn cần kiểm tra

Ở 09:49, IC cùng các SME xác minh:

- **Correctness:** canonical order ledger và payment outcomes khớp; không phát sinh duplicate charge, order sai state.
- **Freshness:** read path của A–Enterprise–v5.1 thấy revision nguồn trong budget; không chỉ 200 hoặc replica “connected”.
- **Accessibility:** buyer đúng tenant được xem đúng order, người sai tenant bị từ chối; client/web và session đã tồn được kiểm tra phù hợp.
- **Capacity/Spillover:** đưa đường đọc về tuyến cũ không làm source/region khác quá tải khi traffic bình thường trở lại.
- **Backlog:** các order bắt đầu trước T_effective, pending/unknown/late outcomes và DLQ được phân loại, đối soát hoặc bàn giao có owner.
- **Telemetry:** không có sampling change, missing denominator hoặc collector loss làm số 99% cao giả.
- **Phiên bản đa hop:** flag và read route có hiệu lực với cả request mới/đang xử lý theo hợp đồng; không chỉ thay console state.

Ca giả định chỉ được công bố recovered sau khi các điều kiện này đạt theo chính sách. Nếu có một duplicate payment hoặc cross-tenant response, **hard safety gate không đạt**, dù cả tám tỷ lệ đều trên 99%.

### 9.6. Có nhóm nào vẫn cần theo dõi sau mốc recovered?

Giả sử còn **12 logical orders** khởi tạo trong incident đã hoàn tất muộn và **3 operations** có vấn đề hiển thị cần nhân viên hỗ trợ đối chiếu. Số này **thuộc cohort trước giảm thiểu**, không tự cộng vào 10.000 operations ở Verify 1/2.

Nếu chính sách cho phép recovered với residual có owner, đội ghi rõ danh sách, mức rủi ro, lịch đối soát và kênh hỗ trợ. Nếu policy yêu cầu **zero unknown** trước recovered, IC phải hoãn xác nhận. **Không sửa SLI hoặc chuyển unknown thành success** chỉ để đạt mốc thời gian.

### 9.7. Truyền thông theo đúng nhóm chịu ảnh hưởng

**09:13 — Đang điều tra:**

> Một phần checkout ở region A đang không hiển thị trạng thái xác nhận đúng hạn, tập trung ở một nhóm khách doanh nghiệp trên phiên bản triển khai mới. Hệ thống vẫn tiếp nhận nhiều yêu cầu thành công, nhưng số liệu toàn dịch vụ chưa phản ánh đầy đủ ảnh hưởng của nhóm này. Incident Commander đang điều phối kiểm tra phiên bản, cấu hình theo vùng và đường đọc dữ liệu.

**09:24 — Đã giảm thiểu, chưa xác nhận phục hồi:**

> Đội đã đưa đường đọc trạng thái của nhóm bị ảnh hưởng về tuyến đã được kiểm tra an toàn. Dấu hiệu hiển thị trạng thái đang cải thiện; chúng tôi tiếp tục đối chiếu kết quả đơn hàng, quyền truy cập và các nhóm khác trước khi xác nhận phục hồi. Những giao dịch bắt đầu trước thay đổi vẫn được theo dõi riêng.

**09:52 — Xác nhận theo policy giả định:**

> Các hành trình checkout trong phạm vi ảnh hưởng đã đáp ứng tiêu chí hoàn tất và hiển thị xác nhận đúng hạn qua các cửa sổ quan sát đầy đủ. Các kiểm tra dữ liệu và quyền truy cập theo phạm vi đã duyệt không phát hiện lỗi mới; phần tồn đọng đã được xử lý hoặc bàn giao có trách nhiệm. Chúng tôi tiếp tục giám sát sau phục hồi và sẽ cập nhật nếu có dấu hiệu tái phát.

Không đưa tenant ID, order IDs, thông tin tài chính hoặc chi tiết cấu hình nhạy cảm vào thông báo công khai. Khi chưa đủ bằng chứng, dùng **“đang phục hồi”** thay vì **“toàn bộ đã bình thường”**.

## 10. Những sai lệch đặc biệt dễ gặp khi so ba chiều

### 10.1. Gộp theo một chiều che tương tác

Nếu chỉ so A vs B, hiệu ứng của nhóm Enterprise v5.1 ở A bị pha loãng bởi hàng nghìn Standard stable. Nếu chỉ so v5.1 vs v5.0 toàn hệ thống, v5.1 ở B có thể khiến bản mới nhìn bình thường. Nếu chỉ so Enterprise vs Standard, doanh nghiệp ở B che nhóm doanh nghiệp ở A. **Giao điểm có ý nghĩa kỹ thuật** mới là đơn vị cần kiểm tra.

### 10.2. Dùng phiên bản hiện tại để gắn nhãn giao dịch lịch sử

Khi rollout/rollback, cùng một operation qua nhiều build. Nếu dashboard join business events với **current pod version**, lỗi xảy ra trước rollback bị chuyển sang nhóm stable sau rollback. Cần version/config snapshot tại entrypoint và log các bước xử lý riêng, kèm event time.

### 10.3. Dữ liệu thiếu có tính chọn lọc

Nếu collector rớt nhiều traces ở A–Enterprise–v5.1 vì timeout dài, dashboard chỉ còn request khỏe; SLI tăng giả. Cần đo coverage/drop/ingest lag và nguồn business audit không phụ thuộc cùng pipeline.

### 10.4. Cohort drift vì routing/session stickiness

Một user Enterprise được chuyển sang B sau failover nhưng vẫn nằm trong mẫu “vùng A” theo thông tin lúc signup. So A/B sẽ sai nếu không ghi **original region** lẫn **execution region**. Similarly, canary percentage 10% trong console không bằng 10% operations thực nhận flag nếu stickiness hoặc cache tác động.

### 10.5. Biến động traffic làm ngưỡng gộp “khỏe” giả

Nếu 90% khách vùng A bị load shedding, traffic còn lại là các request nhẹ ở B, tỷ lệ chung có thể cải thiện dù nhóm A thực chất **không còn khả năng bắt đầu journey**. Phải đo rejected intents, offered logical load, availability của entrypoint và số người dùng không được phục vụ.

### 10.6. Một nhóm quá nhỏ sinh tỷ lệ cực đoan

Nhóm có 1/1 thành công trông 100% nhưng không cho phép suy dưới tải đại diện. Ghi count, confidence theo phương pháp được phê duyệt nếu có, synthetic coverage và trạng thái UNVERIFIED. **Không đánh đồng “0 lỗi được ghi” với “đủ bằng chứng không có lỗi”**.

### 10.7. Shared dependency tạo spillover

Canary tại A có thể tăng tải DB dùng chung khiến stable cũng chậm. Khi giảm canary, cả hai cải thiện; không được kết luận stable là đối chứng hoàn toàn độc lập hoặc loại trừ canary. Ghi các phụ thuộc dùng chung và đo attempts/logical operation, pool wait, queue age.

### 10.8. Sai ngữ nghĩa version/tenant khi quan sát async

Worker xử lý order vào vài phút sau API. Tenant tier có thể đổi, session role cập nhật, client version khác. Dùng snapshot theo **logical intent** cho so impact, thêm các attributes khi xử lý để tìm cơ chế. Không lấy `role` từ một log worker thiếu context để suy quyền actor lúc bắt đầu.

### 10.9. Đồng hồ và cửa sổ không tương đương

Vùng A UTC timestamp có drift, vùng B logs ingest chậm; nếu so trên cùng màn hình mà không chuẩn hóa event/ingest time, timeline có thể đảo thứ tự. Khi outcome deadline 2 phút, cần chờ window trưởng thành cho cả hai vùng, tránh so A đã đủ hạn với B còn pending.

### 10.10. Kết quả kỹ thuật đẹp nhưng data/role không an toàn

Một canary sửa latency nhưng làm trả sai order của tenant khác không được tính recovered. Không dùng truy cập admin token để thay thế các positive/negative tests của buyer hoặc seller đúng scope.

## 11. Incident Command: điều phối điều tra, quyết định và truyền thông

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander (IC)** | Chốt mức impact/severity, affected scopes, recovery gates, quyết định giảm thiểu và trạng thái recovered |
| **Business/Functional owner** | Xác định hành trình trọng yếu, cohort khách hàng và điều kiện success đúng nghĩa |
| **Investigator / SRE** | Lập ma trận và đối chứng, phân tích tỷ lệ/denominator, kiểm tra version exposure và traffic mix |
| **Regional/Infrastructure SME** | Giải thích ingress/execution/data regions, failover, capacity và routing |
| **Release/Feature SME** | Xác nhận binary/config/flag revision thật, rollback/propagation, client/session compatibility |
| **Data/Payment/Security SME** | Đối soát state, replication, idempotency, tenant isolation, authorized access |
| **Remediation lead** | Thực hiện thay đổi có quyền hạn, guardrails, effective time và rollback |
| **Communications lead** | Thông báo trạng thái theo nhóm chịu ảnh hưởng, giới hạn và các bước tiếp |
| **Scribe/Timeline owner** | Giữ cohort matrix, hành động, nguồn evidence, điểm chưa chắc, residual owners |

Trong nhóm nhỏ, một người có thể kiêm nhiều vai, nhưng **nguồn bằng chứng, người quyết định và người chịu trách nhiệm an toàn** phải rõ. Không buộc các đội chờ đủ mọi so sánh nếu severity cao; IC có thể chọn rollback hay điều tiết có kiểm soát để giảm tác động trước, rồi ghi giới hạn suy luận.

### 11.1. Năm câu hỏi dùng ngay trong incident bridge

1. Tỷ lệ gộp xanh, **nhóm nào vẫn đỏ** nếu chia theo region/tier/version?
2. Các nhóm được so có cùng **journey, deadline, request mix, exposure và dữ liệu** không?
3. Đã thấy **version/flag thực sự có hiệu lực** trên operations chưa, hay chỉ biết deployment completed?
4. Các nhóm ít sample, không traffic hoặc telemetry thiếu đang ở trạng thái **UNVERIFIED** hay bị vẽ thành 100%?
5. Nếu quyết định recovered, có **hard safety/data gates**, residual owners và bằng chứng hai cửa sổ đã trưởng thành không?

### 11.2. Ưu tiên phục hồi thay vì tối ưu biểu đồ

Có lúc giữ một nhóm “stable” làm đối chứng có thể khiến người dùng tiếp tục thất bại. **Không trì hoãn giảm thiểu khẩn cấp** chỉ để phục vụ đo A/B. Khi can thiệp nhiều vùng cùng lúc là lựa chọn an toàn, ghi rõ từng thay đổi, phạm vi và thời điểm hiệu lực, không khẳng định đã phân rã hiệu quả từng hành động.

Đội vẫn cần xác nhận sau can thiệp theo user journey và từng cohort trọng yếu. Tắt hoàn toàn một tính năng ở A có thể làm tỷ lệ lỗi route giảm, nhưng **không** có nghĩa chức năng ở A đã được phục hồi.

## 12. Mẫu runbook “region × tenant × version” có thể dùng lại

Mẫu YAML này là **tài liệu đào tạo**, không phải cấu hình production hay chính sách chung cho mọi dịch vụ:

```yaml
service: checkout-platform
purpose: TRAINING_ONLY
journey: "Logical checkout -> visible CONFIRMED"
scope:
  regions: ["A", "B"]
  tenant_tiers: ["enterprise", "standard"]
  api_versions: ["v5.0", "v5.1"]
  other_dimensions_if_relevant: ["client", "role", "feature_flag"]
cohort_contract:
  unit: logical_checkout
  assignment: "frozen at intent start"
  region_field: "entry region, plus actual execution region"
  version_field: "entry API version, plus worker/read path version"
  exclude: "only policy-approved non-eligible operations"
measurement:
  success: "correctly CONFIRMED and visible to authorized buyer"
  deadline: "2 minutes"
  denominator: "eligible started-at operations already mature"
  unknown: "separate, not silently removed"
  evidence:
    - business_ledger
    - user_visible_status_audit
    - ingress_and_exposure_logs
    - read_model_watermark
  data_quality: "coverage, event time, ingest lag, stable labels"
gates:
  each_critical_cell:
    min_on_time: "99.0%"
    mature_windows: "2 consecutive 10-minute cohorts"
    sample_requirements: "service-specific approved rule"
  safety:
    - "no new duplicate charge or incorrect order state"
    - "authorized user sees own order only"
    - "unknown payment outcomes safely reconciled"
  stability:
    - "no spillover to other cohorts or dependencies"
    - "healthy under representative offered load"
  residual:
    - "old pending, retries and DLQ reconciled or owned by policy"
    - "no false recovered from disabled features or no data"
actions:
  approver: "Incident Commander under local policy"
  change_log: "who, what, where, when effective, rollback"
  if_failed: "DEGRADED / RECOVERING / UNVERIFIED with owner"
  if_passed: "recovered in explicitly verified scope"
  after_recovery: "enhanced monitoring and postmortem"
```

Các giá trị 99,0%, hai cửa sổ 10 phút, các tên version và đường xử lý **chỉ minh họa**. Trong hệ thống thật, từng nhóm có thể có SLO/độ trễ khác nhau, giới hạn ít mẫu và các yêu cầu pháp lý không được đánh đổi. Một tài liệu runbook tốt phải ghi **owner và nguồn chứng cứ**, không chỉ liệt kê lệnh rollback.

## 13. Postmortem không đổ lỗi: ghi cả kết quả tổng và ngoại lệ

Một bản hồi cứu chỉ có câu “toàn dịch vụ đã trở lại 99% sau rollback” sẽ bỏ qua câu hỏi **ai** tiếp tục chịu lỗi và vì sao đội không phát hiện sớm. Cần mô tả bối cảnh dữ liệu có tại thời điểm quyết định, các phép đo đã dùng, cấu hình theo vùng/tenant và giới hạn điều tra.

### 13.1. Mẫu ghi hồi cứu

```text
Incident / severity / user journey:
T0 theo từng cohort, T_detect, T_mitigate, T_recovered:
Affected/unaffected regions, tenant tiers, versions:
Ingress/execution/data-home regions and shared dependencies:
Binary version, feature/config rules and T_effective:
Logical operation SLI, numerator, denominator, maturity:
Combined rate and per-cell rate; sample sizes, unknown:
Baseline, controls, traffic mix, possible Simpson effect:
Data correctness/freshness, role/tenant safety gates:
Rollout/rollback/failover actions, owner and guardrails:
Backlog, unknown outcomes and residual follow-up:
Evidence supporting and weakening hypotheses:
Communication snapshots and limitations:
Action items, owners, validation and game day:
```

Không viết “người trực nhìn nhầm số nên đóng sớm” như kết luận duy nhất. Viết cụ thể **dashboard mặc định chỉ hiển thị aggregate**, release label không ghi flag/region tier và incident template không yêu cầu kiểm tra các ô trọng yếu. Những điểm này dẫn tới **cải tiến quan sát và quy trình**, thay vì quy trách nhiệm cá nhân.

### 13.2. Các hành động cải tiến có thể kiểm tra

| Lỗ hổng đã nhận thấy | Cải tiến | Phép kiểm định |
| --- | --- | --- |
| Tỷ lệ tổng che một nhóm khách nhỏ | Dashboard SLI region×tier×version có count/denominator, alert theo affected critical cells | Game day tạo lỗi trong ô nhỏ nhưng tổng vẫn xanh |
| Không biết phiên bản thực của request | Instrument actual API/worker/read-path version và flag evaluation | Canary+rollback drill kiểm tra nhãn ở từng hop |
| So nhóm có request mix khác nhau | Cohort assignment và mô tả workload/region dependencies trong runbook | Diễn tập Simpson's paradox với số mẫu không cân |
| API 202 xanh khi read model stale | User-visible confirmation SLI, CDC watermark và ledger | Dừng read model ở một vùng, kiểm tra alert theo cohort |
| Failover gây spillover sang B | Headroom theo region, traffic shift guardrails, capacity plan | Test failover staging với traffic đại diện |
| Tenant tier thay đổi sau khi tạo operation | Frozen-at-start dimensions trong business audit | Integration test đổi tier khi job đang chờ |
| Collector mất đúng lúc lỗi | No-data/coverage/ingest lag alerts, nguồn audit độc lập | Diễn tập mất một collector, vẫn tìm cohort bị ảnh hưởng |
| Tắt feature làm tỷ lệ 5xx giảm giả | Dashboard feature availability + rejected intent SLI | Game day disable feature và đo impact |
| Backlog sau rollback không có owner | Residual reconciliation checklist theo logical operation | Bài tập late/unknown jobs và DLQ không replay mù |

### 13.3. Game day theo ba chiều

Một diễn tập an toàn trong sandbox hoặc môi trường được phép:

1. Tạo hai regions, hai tenant tiers và hai API releases với **ma trận traffic cố ý không cân**.
2. Giữ global HTTP success cao, làm riêng **A–Enterprise–v5.1** trả trạng thái đơn cũ sau 202.
3. Đội chỉ nhìn aggregate dashboard ở đầu bài; yêu cầu phát hiện nhóm bị che.
4. Buộc ghi baseline, count/denominator, nguồn business SLI và T0 theo cohort.
5. Cho một nhóm bản stable cùng region và một nhóm canary cùng tier tại B để luyện phản chứng.
6. Thêm một client session tiếp tục dùng flag cũ sau thay đổi, kiểm tra actual exposure.
7. Thực hiện giảm thiểu scoped theo runbook, có guardrails data correctness, capacity và rollback.
8. Yêu cầu chờ outcome trưởng thành qua hai cửa sổ, đối soát old pending, không tuyên bố phục hồi sớm.
9. Tạo một ô ít traffic và một collector no-data để luyện trạng thái UNVERIFIED.
10. Viết cập nhật stakeholder nêu rõ phạm vi, kết quả và điều chưa chắc; tổng kết action items có owner.

**Không** gây lỗi trên production chưa được ủy quyền, gửi thanh toán thật, chuyển vùng trái chính sách dữ liệu hoặc replay events thiếu idempotency chỉ để có phép đo.

## 14. Checklist trực on-call trước khi xác nhận phục hồi đa vùng/đa cohort

- [ ] Đã xác định hành trình và **business outcome**, không chỉ HTTP 2xx hoặc readiness.
- [ ] Có phân nhóm theo **region/tier/version** phù hợp với giả thuyết và impact.
- [ ] Phân biệt ingress region, execution region, data home và vùng phụ thuộc.
- [ ] Ghi **actual version/feature exposure** chứ không chỉ release mới nhất.
- [ ] Cohort được gán bằng thuộc tính **trước outcome**, có snapshot khi bắt đầu.
- [ ] Tử số/mẫu số dựa trên logical operations, không đếm retries như khách mới.
- [ ] Có số mẫu, unknown, chất lượng telemetry và mốc event/ingest time.
- [ ] Có baseline/đối chứng tương đương hoặc ghi rõ giới hạn khi không có.
- [ ] Đã so trong cùng vùng, cùng tier, cùng version và các giao điểm trọng yếu.
- [ ] Tỷ lệ gộp được **tính có trọng số** và không che ô dưới ngưỡng.
- [ ] Các nhóm không traffic hoặc thiếu dữ liệu được đánh dấu **UNVERIFIED**, không coi healthy.
- [ ] Đã xét Simpson's paradox, traffic mix, cohort drift và shared dependency spillover.
- [ ] Mọi thay đổi có owner, phạm vi, T_apply, T_effective, guardrails và rollback.
- [ ] Không tuyên bố thành công từ các cohorts chưa đủ deadline/ingest lag.
- [ ] Đã kiểm tra version/flag/session cũ, worker job cũ và compatibility sau rollback.
- [ ] Không có duplicate payment/order, sai quyền, stale data vượt contract hoặc side effect nguy hiểm.
- [ ] Kiểm tra load shedding, traffic shift và headroom ở vùng dự phòng.
- [ ] New journeys và legacy pending/backlog/DLQ/unknown đều có bằng chứng hoặc owner theo policy.
- [ ] Các critical cells đạt recovery gates qua stability windows đã được phê duyệt.
- [ ] IC đã xác nhận trạng thái, truyền thông rõ **phạm vi đã phục hồi và nhóm còn bị ảnh hưởng**.
- [ ] Đã lên kế hoạch giám sát sau phục hồi, điều kiện tái mở và postmortem không đổ lỗi.

## 15. Bài tập tự kiểm tra và gợi ý đáp án

**Bài 1 – Tổng khỏe, nhóm đỏ.** Region A có 120/200 operations thành công; region B có 9.790/9.800. Tỷ lệ toàn dịch vụ là bao nhiêu, có thể tuyên bố recovered chỉ từ tổng không?

**Gợi ý:** Tổng = (120+9.790)/(200+9.800) = **99,10%**. Không thể tuyên bố phục hồi toàn phạm vi nếu region A còn 60,0%, trừ khi chính sách đã chấp thuận phạm vi công bố khác và mô tả rõ hạn chế.

**Bài 2 – Không tính trung bình tỉ lệ tùy tiện.** Với số liệu Bài 1, trung bình không trọng số của 60,0% và khoảng 99,90% có phải SLI tổng không?

**Gợi ý:** Không. SLI tổng phải dùng **tổng successes chia tổng eligible logical operations**; trung bình không trọng số không phản ánh chênh lệch traffic.

**Bài 3 – Giao điểm ba chiều.** Chỉ A–Enterprise–v5.1 suy giảm; A–Enterprise–v5.0, A–Standard–v5.1 và B–Enterprise–v5.1 đều khỏe. Điều gì hợp lý nhất để kiểm tra?

**Gợi ý:** Cấu hình/feature rule hoặc read path có sự tương tác giữa **region A × Enterprise × v5.1**. Chưa chứng minh binary v5.1 có bug chung; cần actual flag evaluation, dependency và source/read-model freshness.

**Bài 4 – Simpson's paradox.** Trong A, canary 81/90 > stable 8/10; trong B, canary 10/10 > stable 85/90; nhưng gộp canary 91/100 < stable 93/100. Vì sao?

**Gợi ý:** Phân bố lưu lượng khác nhau: canary chủ yếu ở A khó hơn, stable chủ yếu ở B dễ hơn. Cần so trong nhóm tương đương, không dùng aggregate để kết luận release tốt/xấu.

**Bài 5 – Tính sự cải thiện theo đúng nhóm.** Trong ca chính, A–Enterprise–v5.1 từ 168/200 lên 198/200. Thay đổi bao nhiêu điểm phần trăm?

**Gợi ý:** Từ 84,0% lên 99,0%, tăng **15,0 điểm phần trăm**. Điều này lớn hơn mức tăng chỉ **0,32 điểm phần trăm** ở aggregate (99,44% → 99,76%).

**Bài 6 – Kiểm tra tổng.** Hãy cộng tám successes ở Verify 2: 199, 299, 798, 1.696, 498, 498, 1.997, 3.995.

**Gợi ý:** Tổng **9.980/10.000 = 99,80%**. Quan trọng hơn: từng ô critical đều đạt ngưỡng minh họa 99,0%; hard data/security gates vẫn phải kiểm tra riêng.

**Bài 7 – Cửa sổ chưa trưởng thành.** Deadline checkout 2 phút, ingest lag được kiểm chứng 2 phút. Cohort 09:35–09:45 có thể kết luận đầy đủ lúc 09:45 không?

**Gợi ý:** Không. Các operations gần 09:45 đủ hạn 09:47 và audit có thể đủ khoảng 09:49. Guardrails nguy hiểm cần theo dõi ngay, không chờ tới lúc chốt tỷ lệ.

**Bài 8 – Phiên bản thay giữa hành trình.** Checkout khởi tạo bằng v5.1, nhưng worker hoàn tất sau rollback trên v5.0. Nên gắn toàn bộ operation với version nào?

**Gợi ý:** Để đối chiếu impact theo **entry exposure**, dùng v5.1 tại lúc bắt đầu; đồng thời ghi **worker version v5.0** tại lúc xử lý. Không ghi đè một nhãn duy nhất lên mọi bước.

**Bài 9 – Flag 10% không bằng exposure 10%.** Console hiển thị canary 10% nhưng actual request traces cho thấy 5%. Nêu ba nguyên nhân cần kiểm tra.

**Gợi ý:** Stickiness/session caching, rule precedence/tenant overrides, replication/propagation lag, region routing hoặc denominator khác logical operations vs requests.

**Bài 10 – Stable cũng lỗi.** Cả canary và stable tại region A cùng timeout. Có đủ cơ sở nói version mới vô can không?

**Gợi ý:** Chưa. Canary có thể tăng tải dependency chung làm stable bị spillover; hoặc cả hai cùng dùng một worker mới/config. Kiểm tra calls/operation, dependency metrics và actual exposure.

**Bài 11 – Vùng sau failover.** Khách vùng A được chuyển sang B; B success tăng nhưng lượng khách A được phục vụ giảm mạnh vì DNS cache trỏ về A. Có recovered cho khách A chưa?

**Gợi ý:** Chưa thể kết luận từ B success. Cần theo original affected cohort, ingress reachability, DNS/session behavior và khả năng bắt đầu journey. Traffic không tới B không được biến thành “0 lỗi”.

**Bài 12 – Không có telemetry.** Ô A–Enterprise–v5.1 mất logs/metrics 8 phút, dashboard hiển thị 0 errors. Có thể coi ô đó HEALTHY không?

**Gợi ý:** Không. No-data không phải zero. Kiểm tra coverage, collector drops, audit nguồn độc lập và synthetic an toàn; đánh dấu UNVERIFIED nếu chưa đủ chứng cứ.

**Bài 13 – Feature bị tắt.** Route refund tại một tenant có 0 request và 0 lỗi vì flag OFF. Đây có phải phục hồi chức năng?

**Gợi ý:** Không. Function bị DISABLED; phải đo khả năng khởi tạo intent và kết quả hợp đồng, không gọi 0/0 là 100% success.

**Bài 14 – Business và security.** Cả tám ô checkout đạt 99,0% nhưng một synthetic cho thấy Buyer-B xem được đơn Buyer-A. Có thể công bố recovered không?

**Gợi ý:** Không. Tenant isolation là hard safety gate. Cần kiểm soát ảnh hưởng, kiểm tra audit và rủi ro data access; tỷ lệ cao không bù được vi phạm quyền.

**Bài 15 – Unknown không được biến mất.** Cohort có 200 logical operations: 198 success đã xác minh, 1 known failed và 1 UNKNOWN. Khoảng success-on-time logic là gì?

**Gợi ý:** Lower = 198/200 = **99,0%**, upper = 199/200 = **99,5%**. Đây là giới hạn logic, không phải confidence interval. Unknown vẫn cần đối soát và gate an toàn riêng.

**Bài 16 – Sai lầm dùng một endpoint.** API checkout 202 gần 100% nhưng trạng thái order confirmation của canary tại A bị trễ. SLI nào cần bổ sung?

**Gợi ý:** Logical checkout được xác nhận đúng và **hiển thị cho user đúng hạn**, phân theo region/tier/version, có số mẫu, thời gian đủ hạn, nguồn ledger và user-visible audit.

**Bài 17 – Kết luận từ rollback.** IC rollback v5.1 và cùng lúc CDC read model tự bắt kịp. Tỷ lệ success tăng. Có thể gán toàn bộ cải thiện cho rollback không?

**Gợi ý:** Không. Có hai thay đổi/sự kiện cùng lúc, chưa tách được đóng góp nếu không có đối chứng/cơ chế phù hợp. Ghi T_effective, watermark, cohorts và mức bất định; ưu tiên khôi phục an toàn.

**Bài 18 – Truyền thông.** Hãy sửa câu “Mọi khu vực đã hoàn toàn bình thường” khi chỉ A–Enterprise–v5.1 chưa đạt ngưỡng.

**Gợi ý:** “Phần lớn hành trình checkout đã hoạt động ở mức phục vụ mục tiêu. Một nhóm khách doanh nghiệp tại region A sử dụng đường xử lý v5.1 vẫn gặp chậm xác nhận; đội đang giảm thiểu theo phạm vi và theo dõi dữ liệu nghiệp vụ trước khi xác nhận phục hồi toàn bộ.”

**Bài 19 – Postmortem.** Đề xuất hai action items giúp lần sau không bỏ sót giao điểm nhỏ và không gắn nhãn version sai.

**Gợi ý:** Dashboard/alert business SLI theo region×tier×actual exposure với numerator/denominator/unknown và no-data coverage; audit actual entry API version + worker/read path version/flag revision với T_effective, kiểm chứng bằng rollout–rollback game day.

---

**Ghi nhớ:** **Đối chiếu trạng thái giữa các vùng, khách hàng và phiên bản** là cách tránh tuyên bố phục hồi từ một con số gộp. Hãy dùng **ma trận region × cohort × actual version/flag exposure**, đo **logical user journey** trên cửa sổ đã đủ hạn, xem **tử số/mẫu số và các ô ít mẫu**, xét traffic mix, Simpson's paradox, shared dependencies, failover và cohort drift. Sau giảm thiểu, Incident Commander xác nhận từng nhóm trọng yếu cùng các **hard gates về dữ liệu và quyền truy cập**, không che UNKNOWN hay chức năng DISABLED. Các giới hạn còn lại phải được truyền thông, bàn giao và đưa vào runbook, diễn tập, postmortem không đổ lỗi.

