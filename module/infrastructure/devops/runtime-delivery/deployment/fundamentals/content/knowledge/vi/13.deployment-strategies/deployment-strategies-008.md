# Chọn nhóm quan sát, tăng tỷ lệ và điều kiện dừng canary

Canary release đưa phiên bản mới đến một phần nhỏ người dùng hoặc lưu lượng trước khi mở rộng cho toàn bộ hệ thống. Mục tiêu là phát hiện vấn đề trong điều kiện sử dụng thực tế, đồng thời giới hạn số người và giao dịch có thể bị ảnh hưởng. Tuy nhiên, canary chỉ tạo ra bằng chứng hữu ích khi nhóm được chọn phù hợp, dữ liệu được phân tích riêng theo phiên bản và quyết định tăng tỷ lệ dựa trên tiêu chí đã thống nhất.

Một tỷ lệ nhỏ không tự động đồng nghĩa với rủi ro thấp. Nếu nhóm canary chứa toàn bộ giao dịch có giá trị cao, một khu vực quan trọng hoặc một tenant lớn, tác động vẫn có thể nghiêm trọng. Tương tự, nếu traffic quá ít hoặc chỉ quan sát vài phút, đội ngũ có thể không phát hiện lỗi chỉ xuất hiện theo giờ cao điểm, theo một phương thức thanh toán hoặc sau một chuỗi thao tác dài.

Quy trình canary cần trả lời ba câu hỏi: **ai hoặc request nào được đưa vào nhóm thử nghiệm, khi nào có đủ bằng chứng để tăng tỷ lệ, và điều kiện nào buộc phải dừng hoặc quay lại phiên bản ổn định**.

## 1. Canary hoạt động như thế nào?

Trong canary, phiên bản ổn định tiếp tục phục vụ phần lớn người dùng. Phiên bản mới được mở cho một nhóm nhỏ, sau đó tỷ lệ hoặc phạm vi được tăng dần nếu các tiêu chí kỹ thuật và nghiệp vụ đạt.

Một chu trình đơn giản:

~~~text
Phiên bản ổn định phục vụ 100%
          |
          v
Triển khai candidate và kiểm tra readiness
          |
          v
Mở canary cho nhóm nhỏ
          |
          v
Quan sát metric, hành trình và dữ liệu
          |
          v
Đạt guardrail? ---- Không ----> Dừng / chuyển traffic về / điều tra
          |
         Có
          |
          v
Tăng phạm vi canary theo từng bước
          |
          v
Xác minh toàn bộ rollout
~~~

Canary là một chiến lược rollout theo mức độ tiếp xúc. Nó có thể dùng traffic percentage, nhóm tenant, khu vực, tài khoản nội bộ hoặc một tập request được chọn theo quy tắc. Việc chọn nhóm phụ thuộc vào cách ứng dụng định tuyến, trạng thái người dùng và mục tiêu cần kiểm chứng.

Cần phân biệt canary với kiểm thử trong staging. Staging giúp kiểm tra candidate trong môi trường kiểm soát; canary bổ sung bằng chứng từ traffic thực hoặc gần thực tế. Canary không thay thế unit test, integration test, security scan, migration rehearsal hay smoke test trước release.

## 2. Xác định giả thuyết trước khi chọn nhóm

Trước khi mở canary, hãy ghi rõ thay đổi cần kiểm chứng và rủi ro cần phát hiện. Nếu không có giả thuyết, đội ngũ dễ quan sát nhiều dashboard nhưng không biết tín hiệu nào có ý nghĩa đối với quyết định rollout.

Một giả thuyết tốt nêu:

- Phiên bản mới thay đổi thành phần hoặc hành vi nào?
- Người dùng, request hoặc quy trình nào có thể bị ảnh hưởng?
- Kết quả nào cần cải thiện hoặc phải được giữ nguyên?
- Những lỗi nào có thể xảy ra dù health check vẫn đạt?
- Metric và nguồn dữ liệu nào có thể xác nhận hoặc bác bỏ giả thuyết?
- Cần bao nhiêu traffic hoặc thời gian để có bằng chứng đủ tin cậy?

Ví dụ: “Phiên bản mới thay đổi cách tính phí giao hàng. Với các đơn hàng trong ba khu vực được chọn, tổng phí phải khớp bảng giá đã duyệt; tỷ lệ tạo đơn thành công không suy giảm đáng kể; p95 latency và tỷ lệ lỗi không vượt guardrail.”

Giả thuyết nên tách mục tiêu cải thiện khỏi điều kiện bảo vệ. Nếu thay đổi nhằm giảm latency, latency là outcome metric; tỷ lệ lỗi, tính đúng dữ liệu và payment success là guardrail. Không nên chấp nhận latency tốt hơn nếu kết quả nghiệp vụ sai.

## 3. Chọn nhóm canary phù hợp

Nhóm canary phải đại diện cho các tình huống quan trọng mà phiên bản mới cần hỗ trợ. Cách chọn phụ thuộc mục tiêu và mức độ rủi ro.

Các cách chọn thường gặp:

- **Nhân viên nội bộ hoặc tài khoản thử nghiệm:** phù hợp với giai đoạn đầu để xác minh hành trình cơ bản. Nhóm này thường không đại diện đầy đủ cho hành vi khách hàng.
- **Một tỷ lệ ngẫu nhiên của người dùng hoặc request:** phù hợp khi muốn đo trên traffic thực và nhóm có phân bố tương đối đại diện.
- **Một nhóm tenant:** hữu ích với sản phẩm B2B hoặc hệ thống đa tenant; cần cân nhắc quy mô và mức độ quan trọng của tenant.
- **Một khu vực hoặc vùng triển khai:** giúp kiểm tra điều kiện mạng, cấu hình và phụ thuộc theo địa lý.
- **Một phân khúc theo loại tài khoản hoặc phương thức sử dụng:** phù hợp khi thay đổi chỉ tác động đến một nhóm hành vi cụ thể.
- **Một nhóm thiết bị hoặc client version:** hữu ích khi thay đổi API, giao thức hoặc khả năng tương thích.

Không nên chọn nhóm chỉ vì dễ tiếp cận. Nếu canary chỉ có người dùng nội bộ, nó có thể bỏ sót hành vi thanh toán thật, lưu lượng lớn, cấu hình tenant riêng hoặc client cũ. Nếu chỉ chọn một khu vực có hạ tầng khác biệt, kết quả có thể không đại diện cho các khu vực còn lại.

### Tính đại diện và phân tầng

Hãy so sánh nhóm canary với tổng thể người dùng theo các thuộc tính có liên quan:

- Loại tài khoản hoặc tenant.
- Khu vực, vùng mạng hoặc điểm hiện diện.
- Client version, thiết bị và hệ điều hành.
- Loại giao dịch, giá trị đơn hàng hoặc phương thức thanh toán.
- Tần suất sử dụng và mức tải.
- Quyền, gói dịch vụ và cấu hình riêng.

Nếu một thuộc tính có thể ảnh hưởng đến lỗi, cần bảo đảm nhóm canary có đủ trường hợp đại diện hoặc chủ động tạo cohort riêng để kiểm tra. Ví dụ, một thay đổi thanh toán cần có giao dịch qua các phương thức chính, nhưng không nhất thiết mở canary cho toàn bộ nhóm giao dịch giá trị lớn ngay từ đầu.

Với hệ thống đa tenant, nên cân nhắc chọn tenant có quy mô vừa và hành vi đại diện trước. Tenant lớn hoặc có tích hợp đặc biệt có thể được đưa vào giai đoạn riêng sau khi đã có bằng chứng ban đầu và có phương án hỗ trợ.

## 4. Chọn cách phân bổ traffic

Có hai cách tiếp cận thường dùng:

**Phân bổ theo request:** một tỷ lệ request được định tuyến đến phiên bản mới. Cách này dễ áp dụng với request độc lập, stateless. Tuy nhiên, các request liên quan của cùng một người dùng có thể đi qua nhiều phiên bản.

**Phân bổ theo người dùng hoặc session:** một người dùng được gán ổn định vào phiên bản cũ hoặc mới trong một khoảng thời gian. Cách này phù hợp với hành trình nhiều bước, nhưng cần cơ chế assignment ổn định và xử lý trường hợp session thay đổi.

Các cơ chế định tuyến có thể gồm weighted routing ở load balancer/ingress, header hoặc cookie, hash theo user/tenant ID, service mesh routing hoặc feature flag. Mỗi cơ chế có đặc tính và giới hạn riêng.

| Cách phân bổ | Phù hợp khi | Rủi ro cần lưu ý |
|---|---|---|
| Random theo request | Request độc lập, stateless | Một workflow có thể đi qua nhiều version |
| Sticky theo session | Hành trình nhiều bước hoặc session cần ổn định | Session mất hoặc thay đổi có thể đổi cohort |
| Hash theo user/tenant | Cần assignment lặp lại và dễ phân tích | Phân bố có thể lệch nếu khóa hash không tốt |
| Theo header/cookie | Cần kiểm soát nhóm thử nghiệm rõ | Client có thể sửa hoặc mất thuộc tính định tuyến |
| Theo khu vực | Cần kiểm tra hạ tầng và phụ thuộc địa lý | Kết quả chịu ảnh hưởng khác biệt vùng |
| Theo feature flag | Bật hành vi theo user/tenant | Mã cũ và mới vẫn có thể cùng chạy trong một process |

Tỷ lệ routing là tỷ lệ mục tiêu, không phải bảo đảm chính xác số lượng request trong mọi khoảng thời gian. Với traffic thấp, số request thực tế có thể lệch nhiều. Cần theo dõi tỷ lệ thực tế theo version thay vì chỉ tin cấu hình router.

Không dùng sticky routing để thay thế tính tương thích giữa các phiên bản. Request retry có thể được chuyển sang instance khác; client có thể reconnect; một instance có thể bị loại khỏi backend pool. Dữ liệu, idempotency record và API contract cần hoạt động an toàn xuyên version.

## 5. Thiết kế các bước tăng tỷ lệ

Tăng tỷ lệ theo từng bước cho phép đội ngũ kiểm tra sau mỗi lần mở rộng. Ví dụ:

~~~text
0% -> 1% -> 5% -> 10% -> 25% -> 50% -> 100%
~~~

Đây chỉ là một lịch minh họa. Mức tăng phải dựa trên traffic, mức rủi ro, độ nhạy của metric, khả năng phục hồi và thời gian cần để thu thập đủ dữ liệu. Thay đổi ít rủi ro có thể tăng nhanh hơn; thay đổi ảnh hưởng đến thanh toán hoặc dữ liệu quan trọng nên mở rộng thận trọng hơn.

Mỗi bước nên có:

1. Tỷ lệ hoặc cohort mục tiêu.
2. Số request, người dùng hoặc giao dịch tối thiểu cần quan sát.
3. Cửa sổ thời gian tối thiểu.
4. Metric outcome và guardrail.
5. Ngưỡng tiếp tục, tạm dừng và dừng khẩn cấp.
6. Người hoặc hệ thống chịu trách nhiệm quyết định.
7. Cách chuyển traffic về nếu phát hiện lỗi.

Không tăng tỷ lệ chỉ vì hết một khoảng thời gian đã định. Nếu traffic thấp, chưa đủ mẫu hoặc chưa xuất hiện loại giao dịch cần kiểm tra, trạng thái phù hợp là “chưa đủ bằng chứng”. Có thể giữ nguyên tỷ lệ, kéo dài quan sát hoặc bổ sung cohort có kiểm soát.

## 6. Xác định baseline và nhóm đối chứng

Để biết canary có khác biệt hay không, cần có mốc so sánh. Baseline có thể là phiên bản ổn định trong cùng khoảng thời gian hoặc dữ liệu lịch sử được điều chỉnh theo chu kỳ hoạt động.

Khi có thể, hãy duy trì nhóm đối chứng chạy phiên bản ổn định trong cùng thời gian. Điều này giúp giảm ảnh hưởng của các yếu tố bên ngoài như giờ cao điểm, chiến dịch marketing, ngày nghỉ hoặc thay đổi traffic theo khu vực.

Cần so sánh:

- Cùng loại request hoặc hành trình.
- Cùng khoảng thời gian và điều kiện tải tương đương.
- Cùng phân khúc người dùng hoặc tenant.
- Cùng cách tính metric và cùng nguồn dữ liệu.
- Phiên bản và cấu hình thực tế đang phục vụ.

Không so sánh tỷ lệ lỗi tổng thể của canary với baseline của toàn hệ thống nếu hai nhóm có cơ cấu traffic khác nhau. Ví dụ, canary có nhiều giao dịch phức tạp hơn có thể có latency cao hơn dù code mới không phải nguyên nhân. Hãy phân tầng metric theo loại request và nhóm người dùng quan trọng.

Nếu không thể có nhóm đối chứng đồng thời, cần ghi rõ giới hạn của baseline lịch sử và các yếu tố gây nhiễu. Không diễn giải chênh lệch quan sát được như quan hệ nhân quả khi chưa kiểm soát được các yếu tố đó.

## 7. Chọn metric kỹ thuật và nghiệp vụ

Canary cần cả metric kỹ thuật lẫn metric nghiệp vụ. Metric kỹ thuật cho biết phiên bản có vận hành ổn định; metric nghiệp vụ cho biết người dùng có nhận kết quả đúng.

### Metric kỹ thuật

- Tỷ lệ HTTP 5xx, timeout và connection reset.
- p50, p95, p99 latency theo endpoint hoặc loại request.
- CPU, memory, thread pool và connection pool saturation.
- Restart count, readiness failure và startup duration.
- Queue lag, consumer error và retry count.
- Database connection error, lock wait và query latency.
- Network error, packet loss hoặc lỗi upstream.

### Metric nghiệp vụ

- Tỷ lệ hoàn thành hành trình người dùng.
- Tỷ lệ tạo đơn hàng hoặc thanh toán thành công.
- Số giao dịch trùng hoặc trạng thái giao dịch không hợp lệ.
- Độ chính xác của giá, phí, thuế hoặc số dư.
- Tỷ lệ hủy, hoàn tiền, khiếu nại hoặc liên hệ hỗ trợ.
- Thời gian hoàn tất quy trình đầu-cuối.
- Tỷ lệ tác vụ thành công theo tenant, khu vực hoặc client version.

### Chọn metric theo giả thuyết

Không cần theo dõi mọi metric với cùng mức ưu tiên. Mỗi thay đổi nên có một tập metric nhỏ đủ để quyết định:

| Loại thay đổi | Outcome metric | Guardrail quan trọng |
|---|---|---|
| Tối ưu API | p95/p99 latency, throughput | 5xx, timeout, saturation |
| Thay đổi thanh toán | Payment success, transaction correctness | Duplicate charge, timeout, reconciliation mismatch |
| Thay đổi đăng nhập | Login completion, authentication latency | Unauthorized spike, lockout, session failure |
| Thay đổi worker | Job completion, processing delay | Redelivery, duplicate effect, queue lag |
| Thay đổi schema | Data correctness, migration progress | Error rate, replication lag, old-version compatibility |
| Thay đổi cache | Hit ratio, request latency | Stale data, miss storm, database load |

Không dùng HTTP 2xx làm bằng chứng duy nhất cho thành công nghiệp vụ. Một endpoint có thể trả 200 nhưng ghi sai dữ liệu hoặc bỏ qua một bước quan trọng trong workflow.

## 8. Đặt guardrail và điều kiện dừng

Guardrail là giới hạn bảo vệ người dùng và chất lượng dịch vụ trong khi canary chạy. Điều kiện dừng quy định khi nào phải tạm dừng mở rộng hoặc chuyển traffic về phiên bản ổn định.

Có thể chia thành ba nhóm:

- **Hard stop:** lỗi nghiêm trọng cần dừng ngay, như ghi sai số tiền, mất dữ liệu, vi phạm quyền truy cập hoặc phát hiện side effect trùng.
- **Threshold breach:** metric vượt ngưỡng trong số lần hoặc khoảng thời gian đã định, ví dụ 5xx tăng mạnh hoặc p99 latency vượt giới hạn.
- **Insufficient evidence:** chưa đủ traffic, mẫu hoặc thời gian để kết luận; giữ nguyên tỷ lệ và thu thập thêm dữ liệu.

Guardrail nên định nghĩa cả ngưỡng tuyệt đối và mức thay đổi so với baseline. Ví dụ: 5xx không vượt 1% và không tăng quá 0,3 điểm phần trăm so với nhóm đối chứng. Ngưỡng cần dựa trên SLO, baseline và mức độ rủi ro của dịch vụ; các con số minh họa không phải giá trị áp dụng chung.

Một bảng guardrail cần nêu rõ:

| Trường | Nội dung |
|---|---|
| Metric | Tên và định nghĩa chính xác |
| Phạm vi | Version, route, cohort hoặc tenant |
| Baseline | Giá trị hoặc nhóm đối chứng |
| Ngưỡng | Mức tuyệt đối và/hoặc độ lệch cho phép |
| Cửa sổ | Khoảng thời gian đánh giá |
| Số mẫu tối thiểu | Lượng request/giao dịch cần có |
| Hành động | Tiếp tục, giữ nguyên, dừng hoặc rollback |
| Owner | Người chịu trách nhiệm xác nhận |

Một số điều kiện dừng nên được áp dụng ngay mà không chờ đủ mẫu, đặc biệt với tính toàn vẹn dữ liệu, bảo mật và giao dịch tài chính. Các metric thống kê như latency hoặc conversion có thể cần cửa sổ quan sát và số mẫu tối thiểu để tránh phản ứng với nhiễu ngẫu nhiên.

## 9. Cửa sổ quan sát và lượng mẫu tối thiểu

Canary cần đủ dữ liệu để phát hiện thay đổi có ý nghĩa. Chỉ đặt “quan sát 10 phút” là chưa đủ nếu dịch vụ chỉ có vài request trong thời gian đó. Ngược lại, với hệ thống có traffic lớn, có thể đạt lượng mẫu cần thiết trong thời gian ngắn.

Cửa sổ quan sát nên xét:

- Lưu lượng trung bình và biến động theo giờ.
- Tần suất xuất hiện của loại giao dịch quan trọng.
- Thời gian hoàn thành workflow nhiều bước.
- Chu kỳ xử lý batch hoặc scheduler.
- Độ trễ của metric và pipeline phân tích.
- Thời gian cần để phát hiện lỗi dữ liệu hoặc side effect trễ.
- Độ trễ của hệ thống ngoài như payment provider hoặc message broker.

Với metric tỷ lệ như conversion hoặc payment success, cần lượng mẫu đủ lớn để phân biệt thay đổi thực với biến động ngẫu nhiên. Nếu sự kiện hiếm, tỷ lệ canary 1% có thể không tạo đủ giao dịch để đánh giá trong một khoảng thời gian hợp lý.

Không nên chọn ngưỡng số mẫu tùy tiện. Hãy dựa trên baseline, mức thay đổi tối thiểu cần phát hiện, mức sai số chấp nhận được và mức tin cậy phù hợp. Với thử nghiệm có ảnh hưởng lớn, có thể cần hỗ trợ từ phân tích thống kê hoặc nhóm dữ liệu để xác định thiết kế mẫu.

Khi chưa đủ mẫu, có thể tăng thời gian quan sát hoặc mở rộng cohort có kiểm soát. Không tăng tỷ lệ chỉ để “có dữ liệu nhanh hơn” nếu điều đó làm tăng rủi ro vượt quá mức được phép.

## 10. Phân tích sai lệch và tránh kết luận nhầm

Metric canary có thể bị ảnh hưởng bởi nhiều yếu tố ngoài phiên bản mới. Các nguồn sai lệch thường gặp:

- Cohort canary khác nhóm đối chứng về hành vi hoặc mức độ sử dụng.
- Traffic phân phối không đều giữa vùng hoặc tenant.
- Một chiến dịch hoặc sự kiện làm thay đổi cơ cấu request.
- Cache warm-up khiến latency ban đầu cao.
- Batch job hoặc tác vụ nền chưa chạy trong cửa sổ quan sát.
- Metric pipeline cập nhật chậm hoặc mất một phần dữ liệu.
- Một số request retry được tính nhiều lần.
- Sample quá nhỏ làm tỷ lệ dao động mạnh.

Nên phân tích theo version, endpoint, cohort và loại giao dịch. Dùng cùng định nghĩa metric và cùng khoảng thời gian. Kiểm tra mẫu số: tỷ lệ lỗi cần chia cho số request phù hợp; conversion cần xác định rõ người dùng hoặc session nào đủ điều kiện.

Nếu một metric xấu đi, hãy kiểm tra trace và log trước khi kết luận. Nếu metric tổng thể tốt nhưng một cohort quan trọng suy giảm, cần xem đó là tín hiệu có ý nghĩa thay vì để kết quả tổng hợp che khuất.

Không thay đổi ngưỡng sau khi đã nhìn thấy kết quả chỉ để canary được pass. Nếu cần điều chỉnh do giả định ban đầu sai, ghi lại lý do, người phê duyệt và chạy lại đánh giá theo tiêu chí mới.

## 11. Quyết định tăng tỷ lệ, giữ nguyên hay dừng

Mỗi checkpoint cần đưa ra một trong các quyết định rõ ràng:

- **Promote:** tăng tỷ lệ hoặc mở rộng cohort vì tiêu chí đã đạt và đủ bằng chứng.
- **Hold:** giữ nguyên tỷ lệ vì cần thêm dữ liệu hoặc đang điều tra tín hiệu chưa rõ.
- **Stop:** dừng đưa thêm traffic vào candidate.
- **Rollback/shift back:** chuyển traffic về phiên bản ổn định hoặc tắt hành vi mới.
- **Fix forward:** triển khai bản sửa khi rollback không an toàn hoặc không khắc phục được trạng thái dữ liệu.

Ma trận gợi ý:

| Kết quả quan sát | Quyết định |
|---|---|
| Health và business guardrail đạt, đủ mẫu | Tăng tỷ lệ theo kế hoạch |
| Metric kỹ thuật đạt nhưng chưa đủ giao dịch nghiệp vụ | Giữ tỷ lệ, chờ đủ mẫu hoặc bổ sung cohort |
| Một metric dao động nhẹ nhưng chưa vượt ngưỡng | Tiếp tục quan sát theo cửa sổ đã định |
| Guardrail vượt ngưỡng có xác nhận | Dừng mở rộng và điều tra |
| Lỗi dữ liệu, bảo mật hoặc side effect nghiêm trọng | Dừng ngay, giảm tác động và kích hoạt phục hồi |
| Kết quả không rõ do telemetry thiếu | Hold; khôi phục khả năng quan sát trước khi tiếp tục |
| Lỗi được xác định và bản sửa đã kiểm thử | Tạo candidate mới và chạy lại release gate |

Không tăng tỷ lệ tự động chỉ vì pipeline không báo lỗi. Việc promote cần dựa trên dữ liệu đủ đại diện, các guardrail đạt và người hoặc cơ chế được ủy quyền xác nhận.

## 12. Tự động hóa quyết định canary

Progressive delivery controller có thể tự động đọc metric và quyết định tiếp tục hoặc dừng rollout. Tự động hóa giúp phản ứng nhanh và nhất quán, nhưng chỉ đáng tin khi metric, phạm vi và ngưỡng được cấu hình chính xác.

Một policy tự động nên quy định:

- Metric nào được đọc và từ nguồn nào.
- Label nào xác định version và cohort.
- Cửa sổ truy vấn, số mẫu tối thiểu và cách xử lý dữ liệu thiếu.
- Ngưỡng hard stop và threshold breach.
- Số lần đánh giá liên tiếp cần vượt ngưỡng trước khi dừng.
- Hành động khi metric backend không truy cập được.
- Quyền override và cách ghi audit.
- Cách chuyển traffic hoặc tắt feature flag khi policy thất bại.

Khi hệ thống quan sát mất dữ liệu, trạng thái không nên tự động được xem là đạt. Có thể cấu hình fail closed đối với release gate quan trọng: giữ nguyên hoặc dừng mở rộng cho đến khi metric sẵn sàng. Với lỗi telemetry tạm thời, policy cần tránh rollback sai do một lần truy vấn thất bại; có thể yêu cầu retry truy vấn trong giới hạn rồi chuyển sang trạng thái hold.

Tự động hóa không thay thế runbook. Đội ngũ vẫn cần biết cách dừng rollout, chuyển traffic, tắt flag, xác minh dữ liệu và liên hệ người chịu trách nhiệm khi hành động tự động không hoàn tất.

## 13. Dữ liệu dùng chung và tác động không thể đảo ngược

Canary thường dùng chung database, queue hoặc dịch vụ ngoài với phiên bản ổn định. Điều này giúp thử nghiệm gần thực tế nhưng cũng có nghĩa candidate có thể tạo dữ liệu hoặc side effect ảnh hưởng đến toàn hệ thống.

Trước khi mở canary, cần xác minh:

- Schema tương thích với cả phiên bản cũ và mới.
- Hai phiên bản hiểu được record hoặc message do phiên bản còn lại tạo.
- Idempotency key và deduplication hoạt động xuyên version.
- Feature flag không làm mất tính nhất quán giữa các bước workflow.
- Side effect như thanh toán, email, webhook và phát message có thể kiểm soát.
- Có cách đối soát và xử lý dữ liệu sai nếu candidate đã ghi.

Nếu canary thay đổi schema, dùng expand-and-contract hoặc một giai đoạn migration tương thích. Không xóa cột hoặc thay đổi kiểu dữ liệu mà phiên bản ổn định vẫn cần đọc. Nếu thay đổi logic tính phí, cần có dữ liệu thử và quy tắc đối soát; rollback binary không tự hoàn tác giao dịch đã ghi.

Với tính năng chưa sẵn sàng tạo side effect thật, có thể dùng sandbox, shadow mode hoặc adapter chặn ghi. Cần xác định rõ dữ liệu nào được phép tạo và cách dọn dẹp sau thử nghiệm.

## 14. Ví dụ: canary cho thay đổi tính phí đơn hàng

Giả sử Orders API thay đổi cách tính phí giao hàng theo khu vực. Phiên bản ổn định tiếp tục phục vụ toàn bộ traffic ban đầu. Candidate mới được mở cho một nhóm nhỏ tenant có cấu hình đại diện.

**Giả thuyết:** phí giao hàng của phiên bản mới khớp bảng giá đã duyệt; tỷ lệ tạo đơn và thanh toán thành công không suy giảm; latency không vượt SLO.

**Thiết kế cohort:**

- Bắt đầu bằng tài khoản nội bộ và dữ liệu sandbox.
- Mở 1% traffic của các tenant đại diện, tránh đưa ngay tenant có giao dịch đặc biệt vào nhóm đầu.
- Giữ assignment ổn định theo tenant hoặc user trong hành trình đặt hàng.
- Sau khi đủ mẫu, bổ sung các khu vực và phương thức giao hàng khác.

**Metric và guardrail:**

| Metric | Mục đích | Hành động nếu vi phạm |
|---|---|---|
| Readiness và 5xx | Xác minh vận hành | Dừng mở rộng nếu vượt ngưỡng |
| p95 latency | Kiểm soát hiệu năng | Hold hoặc stop theo guardrail |
| Sai lệch phí so với bảng giá | Xác minh nghiệp vụ | Hard stop khi có sai lệch được xác nhận |
| Tỷ lệ tạo đơn | Kiểm tra hành trình | Hold/stop nếu suy giảm vượt ngưỡng |
| Payment success | Kiểm tra tác động đầu-cuối | Dừng và điều tra |
| Duplicate order/event | Bảo vệ dữ liệu | Hard stop và đối soát |

**Các checkpoint:** 1% → 5% → 10% → 25% → 50% → 100%. Chỉ tăng sau khi đạt số lượng giao dịch tối thiểu và cửa sổ quan sát phù hợp. Nếu metric kỹ thuật tốt nhưng chưa có đủ đơn hàng ở một khu vực, giữ tỷ lệ và chờ thêm mẫu.

Nếu phát hiện tính phí sai, dừng mở rộng, tắt flag hoặc chuyển traffic về phiên bản ổn định theo kế hoạch. Đối soát các đơn đã tạo để xác định có cần điều chỉnh nghiệp vụ. Chỉ tiếp tục khi candidate sửa lỗi đã qua kiểm tra và guardrail đạt.

## 15. Ghi nhận quyết định và bằng chứng canary

Một release record nên cho phép người khác hiểu vì sao đội ngũ tăng tỷ lệ, giữ nguyên hoặc dừng.

Thông tin nên lưu:

- Artifact digest, version và config revision.
- Cohort rule, nhóm tenant/user/region và tỷ lệ mục tiêu.
- Tỷ lệ traffic thực tế theo từng version.
- Thời điểm bắt đầu/kết thúc mỗi checkpoint.
- Metric baseline, metric canary, số mẫu và cửa sổ đánh giá.
- Guardrail, threshold và stop condition đã áp dụng.
- Kết quả smoke test và business verification.
- Quyết định promote/hold/stop/rollback cùng người hoặc controller đưa ra.
- Sự cố, ngoại lệ, hành động phục hồi và kết quả đối soát.

Không lưu token, password, dữ liệu thanh toán hoặc payload nhạy cảm trong release record. Chỉ ghi định danh đã bảo vệ và metadata cần thiết để truy xuất bằng hệ thống có phân quyền.

## 16. Checklist chọn nhóm, tăng tỷ lệ và dừng canary

Trước và trong canary, hãy xác nhận:

- [ ] Giả thuyết và mục tiêu của candidate được mô tả rõ.
- [ ] Cohort đại diện cho các trường hợp cần kiểm chứng và có phạm vi rủi ro chấp nhận được.
- [ ] Cách phân bổ traffic phù hợp với request, session hoặc tenant.
- [ ] Assignment đủ ổn định cho workflow nhiều bước.
- [ ] Baseline hoặc nhóm đối chứng có thể so sánh.
- [ ] Metric kỹ thuật và nghiệp vụ được chọn theo giả thuyết.
- [ ] Guardrail có ngưỡng, cửa sổ, mẫu tối thiểu và hành động rõ ràng.
- [ ] Hard stop cho lỗi dữ liệu, bảo mật và side effect nghiêm trọng.
- [ ] Các bước tăng tỷ lệ và điều kiện promote đã được định nghĩa trước.
- [ ] Thiếu dữ liệu dẫn đến hold, không tự động pass.
- [ ] Phiên bản cũ và mới tương thích với dữ liệu, API, message và idempotency.
- [ ] Có cách dừng, chuyển traffic về hoặc tắt flag đã được kiểm chứng.
- [ ] Dashboard phân tách theo version, cohort, route và loại giao dịch.
- [ ] Quyết định và bằng chứng của từng checkpoint được lưu lại.

Canary có giá trị khi mỗi bước mở rộng được hỗ trợ bởi bằng chứng phù hợp. Chọn đúng nhóm giúp thử nghiệm phản ánh các tình huống quan trọng; tăng tỷ lệ theo lượng mẫu và cửa sổ quan sát giúp giảm kết luận vội; guardrail và điều kiện dừng giới hạn tác động khi lỗi xuất hiện. Khi dữ liệu chưa đủ hoặc telemetry không đáng tin, giữ nguyên phạm vi là một quyết định hợp lệ. Chỉ mở rộng đến 100% khi candidate đã vượt qua các kiểm tra kỹ thuật, nghiệp vụ và điều kiện phục hồi đã xác định.

