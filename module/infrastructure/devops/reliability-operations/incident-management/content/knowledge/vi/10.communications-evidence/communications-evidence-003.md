# Phân biệt sự kiện quan sát được với suy đoán về nguyên nhân

Trong một sự cố dịch vụ, đội ứng phó có thể cùng lúc nghe những phát biểu như “HTTP 5xx đang tăng”, “lỗi xuất hiện sau lần triển khai mới”, “chắc chắn bản triển khai gây ra lỗi” và “cần rollback ngay”. Bốn câu này có **bản chất khác nhau**: quan sát từ số liệu, nhận xét về thứ tự thời gian, giả thuyết nhân quả và đề xuất hành động. Nếu chúng bị ghi chung thành một “sự thật”, người trực có thể bỏ qua một nguyên nhân khác, chọn sai cách giảm thiểu và khiến thông báo sự cố hoặc postmortem thiếu căn cứ.

Bài học thuộc chương **Thông tin và bằng chứng** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun hướng tới năng lực phát hiện và phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, viết postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Xuyên suốt các hoạt động đó, việc phân biệt **đã quan sát**, **được báo cáo**, **được suy ra**, **đang giả định** và **được kết luận với mức bằng chứng xác định** là điều kiện để ra quyết định có trách nhiệm.

> **Nguyên tắc trọng tâm:** Ghi đúng **những gì nguồn dữ liệu thực sự cho thấy** trước khi diễn giải. Một sự kiện xảy ra trước sự kiện khác có thể gợi ý giả thuyết, nhưng **thứ tự thời gian và tương quan không tự chứng minh quan hệ nhân quả**. Khi chưa biết nguyên nhân, vẫn có thể thực hiện biện pháp giảm tác động có kiểm soát.

## 1. Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

1. Phân loại câu nói trong phòng xử lý sự cố thành quan sát, lời báo cáo, suy luận, giả thuyết, hành động/đề xuất và kết luận đã được kiểm chứng.
2. Viết một phát biểu kỹ thuật có **thời điểm, phạm vi, nguồn, phép đo, độ bất định**; không khẳng định hơn mức dữ liệu cho phép.
3. Chuyển từ quan sát sang những giả thuyết **có thể bị bác bỏ** bằng dự đoán và bài kiểm tra phân biệt.
4. Nhận diện các bẫy như “sau triển khai nên do triển khai”, chọn bằng chứng thuận chiều, suy diễn từ dashboard tổng hợp và nhầm tác dụng rollback với chứng minh nguyên nhân gốc.
5. Ghi chép timeline, evidence log, hypothesis log và decision log để mọi thành viên Incident Command có cùng trạng thái hiểu biết.
6. Truyền thông ảnh hưởng và cách giảm thiểu một cách rõ ràng ngay cả khi nguyên nhân còn chưa xác nhận.
7. Đưa bằng chứng, dữ kiện phản bác và các câu hỏi chưa trả lời vào postmortem không đổ lỗi.

## 2. Khung tư duy: “Thấy gì?” khác “Vì sao xảy ra?”

Khi nghe câu “dịch vụ A lỗi vì database B quá tải”, người điều tra nên tách ít nhất ba lớp:

- **Quan sát:** tỷ lệ lỗi của A tăng; ở cùng khoảng thời gian, độ trễ truy vấn của B hoặc số kết nối tới B có thay đổi.
- **Diễn giải:** biểu hiện đó *phù hợp với* tình huống A phải chờ B, nhưng chưa loại trừ cache miss, mạng, tăng lưu lượng hoặc thay đổi cách đo.
- **Giả thuyết nhân quả:** tình trạng tài nguyên hoặc truy vấn ở B là cơ chế gây timeout ở A; cần có dự đoán và phép kiểm chứng.

Có thể hình dung chuỗi tư duy:

~~~mermaid
flowchart TD
    A["Tín hiệu gốc: log, metric, trace, ticket"] --> B["Quan sát có nguồn, thời gian và phạm vi"]
    B --> C["Đặt câu hỏi và lập giả thuyết có thể kiểm tra"]
    C --> D["Dự đoán: nếu giả thuyết đúng, phải thấy gì?"]
    D --> E["Tìm bằng chứng ủng hộ và phản bác"]
    E --> F{"Đủ căn cứ để kết luận?"}
    F -- "Chưa" --> G["Giữ giả thuyết mở, điều tra tiếp"]
    G --> C
    F -- "Có" --> H["Ghi kết luận có phạm vi và giới hạn"]
    B --> I["Đánh giá tác động và giảm thiểu an toàn"]
    I --> J["Đo kết quả, điều chỉnh ứng phó"]
    J --> E
~~~

Đường **giảm thiểu** và đường **kết luận nguyên nhân** có thể chạy song song. Đội không cần xác định root cause trước khi bảo vệ người dùng. Tuy nhiên, khi chọn rollback, chuyển lưu lượng hoặc bật circuit breaker, vẫn phải ghi quyết định đó dựa trên dữ kiện nào, rủi ro nào và đo thế nào để biết biện pháp có hiệu quả.

### 2.1. Cùng một chủ đề, sáu kiểu phát biểu

| Kiểu phát biểu | Ví dụ trong sự cố checkout | Tính chất và cách ghi |
| --- | --- | --- |
| **Quan sát đo được** | “Trong 10:08–10:13 UTC, tỷ lệ phản hồi HTTP 5xx ở route `POST /checkout`, vùng `sg`, đạt 24%, theo dashboard D1.” | Có thể kiểm tra lại với nguồn, bộ lọc và cửa sổ thời gian; chưa nói vì sao |
| **Báo cáo từ con người** | “Bộ phận hỗ trợ nhận 18 ticket báo không thanh toán được từ 10:10 UTC.” | Có người báo và hệ thống ghi nhận; cần xác minh mẫu ticket và tránh xem ticket là tổng số khách hàng ảnh hưởng |
| **Suy luận từ dữ kiện** | “Sự cố có thể tập trung ở luồng thanh toán của vùng `sg` vì chưa thấy 5xx tăng ở các vùng có đủ dữ liệu.” | Là nhận định có điều kiện; cần chỉ ra giới hạn quan sát |
| **Giả thuyết nguyên nhân** | “Phiên bản gateway mới có thể gây timeout khi gọi nhà cung cấp thanh toán.” | Cần dự đoán kiểm chứng và bằng chứng phản bác |
| **Quyết định hoặc hành động** | “IC phê duyệt chuyển một phần lưu lượng sang tuyến thanh toán dự phòng.” | Ghi người phê duyệt, thời điểm, tác động dự kiến, rủi ro và phép đo; không tự coi là bằng chứng nguyên nhân |
| **Kết luận điều tra** | “Các bằng chứng A, B, C ủng hộ cơ chế X gây timeout; giả thuyết Y không phù hợp với kết quả thử.” | Phải nêu được chuỗi lập luận, phạm vi, dữ liệu còn thiếu và mức độ chắc chắn |

**Quan sát không có nghĩa là chân lý tuyệt đối.** Một dashboard có thể đo sai vì lệch giờ, sampling, retry, mất dữ liệu hoặc cấu hình lọc. Câu “dashboard hiển thị 24%” có thể được xác nhận đúng như nội dung dashboard, trong khi câu “24% người dùng thất bại” lại sai: một người có thể gửi nhiều request, retry làm méo số lượng, và mẫu truy vấn có thể không bao gồm toàn bộ hành trình.

### 2.2. Sự kiện, phép đo và cách diễn giải

Cần phân biệt giữa:

- **Sự kiện (event):** một request nhận 503, một job deploy hoàn tất, IC phê duyệt rollback. Sự kiện có định danh hoặc dấu thời gian từ nguồn.
- **Chỉ số tổng hợp (measurement):** tỷ lệ 5xx trung bình trong năm phút, p95 latency theo một tuyến, số queue message còn chờ. Kết quả phụ thuộc cách tính, bộ lọc và độ tin cậy nguồn.
- **Nhận định (interpretation):** “checkout đang gặp trục trặc nghiêm trọng”, “đường gọi tới payment provider có thể là nút nghẽn”. Nhận định kết hợp dữ liệu và bối cảnh.
- **Nguyên nhân (causal claim):** một cơ chế cụ thể đã làm phát sinh tác động. Đây là loại khẳng định đòi hỏi nhiều bằng chứng hơn một biểu đồ tương quan.

Khi đưa vào tài liệu sự cố, ưu tiên lưu **dữ liệu quan sát có thể kiểm chứng** và tách riêng phần diễn giải. Các giả thuyết có thể thay đổi theo thời gian; dữ kiện gốc không nên bị sửa âm thầm cho phù hợp giả thuyết mới.

## 3. Mức độ chắc chắn phải được ghi rõ

Một hệ thống phân loại đơn giản cho bản ghi trong sự cố:

| Nhãn gợi ý | Được phép diễn đạt thế nào | Điều phải làm tiếp |
| --- | --- | --- |
| `OBSERVED` | “Nguồn D1 hiển thị tỷ lệ lỗi 24% trong khung X.” | Kiểm tra chất lượng phép đo và phạm vi |
| `REPORTED` | “Support báo có khách hàng không hoàn tất thanh toán.” | Thu thập ticket, xác nhận mẫu và đối chiếu telemetry |
| `INFERRED` | “Có dấu hiệu tác động chủ yếu ở vùng sg.” | Chỉ ra dữ liệu hỗ trợ, điều kiện loại trừ và giới hạn |
| `HYPOTHESIS` | “Có thể do pool kết nối của dependency cạn.” | Đề ra kiểm tra có khả năng bác bỏ |
| `CONFIRMED_FINDING` | “Trace đã đối chiếu cho thấy request timeout ở bước gọi dependency X.” | Làm rõ **điều đã chứng minh**, không tự mở rộng sang root cause |
| `UNKNOWN` hoặc `DISPUTED` | “Chưa xác định thời điểm bắt đầu ảnh hưởng” hoặc “hai nguồn đang mâu thuẫn”. | Giao người kiểm tra, cập nhật khi có chứng cứ |

Các nhãn này chỉ là **quy ước đề xuất** để đội vận hành dùng nhất quán, không phải chuẩn chung bắt buộc của mọi công cụ. Khi sử dụng `CONFIRMED`, phải kèm đối tượng cụ thể: xác nhận *lỗi timeout trên trace* khác với xác nhận *nguyên nhân gốc tạo ra timeout*. Không nên đặt nhãn `ROOT_CAUSE_CONFIRMED` chỉ bởi một cá nhân có cảm giác rất chắc chắn.

Mức tin cậy định tính như “thấp / trung bình / cao” có thể hỗ trợ ưu tiên điều tra, nhưng đó không phải xác suất thống kê. Người ghi cần bổ sung câu **vì sao** mức tin cậy thay đổi và phép kiểm tra nào có thể làm đảo ngược nhận định.

## 4. Viết quan sát đủ chính xác để người khác kiểm tra lại

Một quan sát tốt trả lời ít nhất sáu câu hỏi:

1. **Đo cái gì?** Tên metric, log event, trường trace hoặc hành vi người dùng.
2. **Ở đâu?** Dịch vụ, route, vùng, cluster, tenant hoặc nhóm đối tượng.
3. **Khi nào?** Cửa sổ sự kiện, múi giờ có offset; phân biệt lúc sự kiện xảy ra với lúc được ghi vào tài liệu.
4. **Bao nhiêu?** Giá trị, đơn vị, mẫu số, phương pháp aggregate, và độ phân giải của nguồn khi cần.
5. **Nguồn nào?** URL truy vấn có bộ lọc, alert ID, trace ID, deployment job, ticket hoặc người báo.
6. **Giới hạn nào?** Dữ liệu đến muộn, sampling, alert noise, clock skew, phạm vi chưa có số liệu hoặc quan sát chỉ mang tính tạm thời.

So sánh hai cách viết:

**Thiếu căn cứ:**

> “Payment bị sập vì bản mới; tất cả khách hàng đều lỗi.”

**Có thể kiểm chứng:**

> “10:08–10:13 UTC ngày 14/10/2026, dashboard D1 hiển thị HTTP 5xx của `POST /checkout` tại `region=sg` trung bình 24% trên khoảng 12.000 request. Số người dùng riêng biệt bị ảnh hưởng và các vùng khác **chưa được xác nhận**. Log deploy L1 ghi nhận phiên bản `gateway v4.8.2` hoàn tất lúc 10:05 UTC. Mối quan hệ nhân quả giữa triển khai và lỗi đang được điều tra.”

Cách viết thứ hai vẫn hỗ trợ phân cấp severity nếu ảnh hưởng đủ lớn theo chính sách, dù chưa biết nguyên nhân. Phạm vi ảnh hưởng nên được điều chỉnh dựa trên số liệu mới, không kéo theo thay đổi tự động ở nhận định nguyên nhân.

### 4.1. “Có số liệu” vẫn chưa đủ

| Tình huống | Điều dễ hiểu sai | Cách kiểm tra |
| --- | --- | --- |
| Dashboard cho thấy 30% request lỗi | “30% người dùng đều không thanh toán được” | Phân biệt request, session, người dùng, retry và sample |
| p95 latency tăng | “Mọi request đều chậm” | Xem phân bố, phân đoạn vùng/route, p50/p99 và lưu lượng |
| 5xx giảm sau chuyển tuyến | “Tuyến cũ chắc chắn là root cause” | Xem thay đổi đồng thời, chọn mẫu lưu lượng, tỷ lệ thành công toàn luồng |
| Không có log lỗi từ service B | “B không có vấn đề” | Kiểm tra độ bao phủ logging, sampling, pipeline, độ trễ ingest |
| Alert xuất hiện 10:09 | “Tác động bắt đầu đúng 10:09” | Xác minh event time, aggregation window và tín hiệu trước alert |
| Một trace lỗi gọi dependency X | “Tất cả lỗi đều từ X” | Lấy mẫu đủ đại diện, xem tần suất lỗi theo loại và tuyến |

Không có bằng chứng quan sát được trong dữ liệu hiện tại **không đồng nghĩa** với bằng chứng cho thấy vấn đề không xảy ra. Khả năng quan sát của hệ thống quyết định mức độ mà một kết luận phủ định có thể đáng tin.

## 5. Tương quan, thứ tự thời gian và nhân quả

Giả sử dashboard cho thấy tỷ lệ lỗi tăng ngay sau deploy. Ta có:

- **Bằng chứng thời gian:** deploy xảy ra trước khi lỗi được quan sát.
- **Bằng chứng tương quan:** hai hiện tượng xuất hiện gần nhau.
- **Giả thuyết nhân quả:** deploy làm thay đổi hành vi hệ thống và gây lỗi.

Từ hai nhận định đầu **chưa đủ** suy ra nhận định thứ ba. Cùng thời điểm có thể xảy ra traffic spike, phụ thuộc bên ngoài chậm, cache hết hạn, thay đổi cấu hình, autoscaling hoặc sự cố mạng.

### 5.1. Những loại bằng chứng làm giả thuyết mạnh hơn

| Loại bằng chứng | Câu hỏi kiểm tra | Giới hạn |
| --- | --- | --- |
| **Trình tự thời gian** | Nguyên nhân được đề xuất xảy ra trước tác động? | Cần thiết với nhiều giả thuyết, nhưng không đủ |
| **Cơ chế kỹ thuật** | Có trace, stack, config hoặc quy trình cho thấy thay đổi dẫn tới lỗi qua bước nào? | Một trace đơn lẻ có thể không đại diện toàn bộ lỗi |
| **So sánh phạm vi** | Bản mới/lưu lượng bị ảnh hưởng có khác nhóm chưa dùng bản mới? | Nhóm có thể khác về tải, vùng, khách hàng hoặc dependency |
| **Đối chiếu thay đổi** | Các thay đổi khác cùng thời điểm có được kiểm tra? | Khó quan sát đầy đủ mọi yếu tố ẩn |
| **Kiểm tra can thiệp** | Khi thay đổi một điều kiện, dấu hiệu có đổi theo dự đoán? | Trong sự cố, can thiệp thường không ngẫu nhiên và có yếu tố đồng thời |
| **Bằng chứng phản bác** | Có kết quả nào trái với dự đoán của giả thuyết? | Có thể do phép đo chưa đủ hoặc giả thuyết chưa mô tả đúng phạm vi |
| **Lặp lại/đối chứng** | Cơ chế có xuất hiện trong staging, canary, test hoặc phân tích sau sự cố? | Môi trường có thể khác sản xuất; không nên tái tạo sự cố nguy hiểm trên production |

Quan hệ nhân quả trong hệ thống phân tán có thể gồm **nhiều yếu tố đồng thời**, ví dụ timeout của dependency chỉ gây lỗi nghiêm trọng khi hệ thống thiếu circuit breaker và retry đồng loạt làm cạn tài nguyên. Đừng ép mọi sự cố thành một “thủ phạm duy nhất” nếu bằng chứng cho thấy chuỗi cơ chế và điều kiện góp phần.

### 5.2. Phân biệt cơ chế trực tiếp với nguyên nhân nền

- **Triệu chứng:** người dùng không hoàn tất thanh toán; `POST /checkout` trả 503.
- **Cơ chế lỗi gần nhất:** gateway timeout khi gọi dependency thanh toán.
- **Điều kiện kích hoạt có thể có:** dependency phản hồi chậm hoặc pool kết nối thiếu dung lượng.
- **Yếu tố góp phần có thể có:** timeout quá dài, retry không có giới hạn, thiếu cách ly lưu lượng, quan sát hệ thống không đủ.
- **Nguyên nhân gốc được phân tích sau cùng:** kết luận có hệ thống, được hỗ trợ bằng bằng chứng và có thể bao gồm nhiều điều kiện.

Trên đường ứng phó, việc biết “timeout ở bước gọi X” có thể đủ để chọn tuyến dự phòng, nhưng **chưa đủ** kết luận bên X là nguồn gốc cuối cùng của mọi lỗi. Root cause analysis đòi hỏi kiểm tra ngữ cảnh hệ thống, cấu hình, lưu lượng và điều kiện góp phần.

### 5.3. Rollback làm lỗi giảm không tự chứng minh deploy gây lỗi

Giả sử lỗi giảm sau rollback. Cần hỏi:

- Các chỉ số đã về ngưỡng **trước hay sau** khi bản cũ thực sự phục vụ lưu lượng?
- Có thao tác khác cùng lúc như failover, restart, scale up, xóa cache hoặc rate limiting?
- Những instance không rollback có biểu hiện khác không?
- Số lượng request, phân đoạn khách hàng và dependency có thay đổi?
- Xu hướng hồi phục đã xuất hiện trước rollback chưa?

Rollback có thể là **biện pháp giảm thiểu đúng** ngay cả khi không chứng minh được root cause. Nhật ký quyết định nên ghi: “biện pháp này làm giảm tác động theo phép đo X trong khung Y; quan hệ nhân quả đang tiếp tục đánh giá”, thay vì “đã xác nhận phiên bản mới có lỗi”.

## 6. Quản lý giả thuyết có thể kiểm tra

Không cần đợi tìm ra giả thuyết hoàn hảo. Khi điều tra, hãy duy trì một **hypothesis log** ngắn với các lựa chọn cạnh tranh và bài kiểm tra có sức phân biệt.

Một giả thuyết hữu ích có thể diễn đạt theo khuôn:

> **Nếu** cơ chế H gây lỗi, **thì** trong điều kiện C ta dự đoán thấy dấu hiệu P; **nếu không thấy P** khi dữ liệu đủ tốt, độ tin cậy của H sẽ giảm.

| Trường | Ý nghĩa |
| --- | --- |
| `hypothesis_id` | Mã ổn định như `H1`, để liên kết timeline và quyết định |
| Mệnh đề | Một cơ chế cụ thể, có phạm vi và điều kiện; tránh “do hệ thống” |
| Bằng chứng ủng hộ | Dữ kiện thật sự phù hợp với dự đoán |
| Bằng chứng phản bác | Dữ kiện không phù hợp hoặc kết quả kiểm tra âm tính |
| Dự đoán phân biệt | Quan sát giúp H khác với giả thuyết cạnh tranh |
| Kiểm tra tiếp theo | Công việc cụ thể, ít rủi ro, có owner và thời gian |
| Độ tin cậy và trạng thái | `OPEN`, `WEAKENED`, `SUPPORTED`, `REJECTED` hoặc `UNRESOLVED` |
| Cập nhật | Ai cập nhật, khi nào, vì kết quả nào |

Tránh dùng “không bác bỏ được” như cách tự động xác nhận một giả thuyết. Bài kiểm tra cần **có khả năng làm nhận định sai đi** nếu cơ chế thật sự không tồn tại.

### 6.1. Thí dụ với ba giả thuyết cạnh tranh

| Giả thuyết | Dự đoán nếu đúng | Kiểm tra có sức phân biệt | Dấu hiệu phản bác đáng chú ý |
| --- | --- | --- | --- |
| **H1 — Bản gateway mới gây lỗi** | Lỗi tập trung ở instance chạy `v4.8.2` hoặc biến thể cấu hình mới | So sánh lỗi theo version, trace canary và thời điểm roll out | Instance chưa dùng bản mới nhưng cùng luồng vẫn lỗi tương tự |
| **H2 — Dependency thanh toán bị chậm/bất ổn** | Timeout xuất hiện ở nhiều caller dùng chung dependency, kể cả service không deploy | So sánh trace, upstream latency, status của dependency và caller độc lập | Dependency có thời gian phản hồi bình thường trong mẫu đủ đại diện |
| **H3 — Gateway quá tải vì tăng lưu lượng** | Queue depth, CPU, thread/connection pool saturation và latency tăng theo tải | Đối chiếu RPS, utilization, hàng đợi; so sánh vùng ít tải | Nguồn lực còn dư, lỗi tập trung ở một điểm gọi phụ thuộc bất kể tải |

Điểm tốt của bảng là mọi giả thuyết đều có **dự đoán kiểm tra được**. Người trực không bị kẹt ở câu “có thể do mạng” mà không biết phải xem metric nào. Không cần cố định một con số độ tin cậy chính xác; sự thay đổi mức tin cậy nên gắn với kết quả quan sát.

### 6.2. Ưu tiên kiểm tra theo giá trị thông tin và rủi ro

Trong lúc người dùng đang chịu ảnh hưởng, đội không thể chạy mọi thí nghiệm. Một cách ưu tiên thực dụng:

1. **Kiểm tra có rủi ro thấp và phân biệt mạnh:** đọc log, nhóm trace theo lỗi, so sánh phiên bản, kiểm tra phụ thuộc từ caller khác.
2. **Kiểm tra cần thao tác hạn chế:** canary hoặc chuyển một phần lưu lượng khi có phê duyệt, rollback theo runbook, quan sát trước/sau cùng phương pháp đo.
3. **Kiểm tra gây biến động lớn:** bật/tắt dependency toàn vùng hoặc tạo tải lớn không phù hợp để làm thí nghiệm tùy tiện trong khi đang có sự cố. Cần đánh giá tác động, kế hoạch đảo ngược và phê duyệt.

Luôn ưu tiên giảm ảnh hưởng an toàn, nhưng **giữ dấu vết đủ để biết điều gì vừa thay đổi**. Nếu thực hiện đồng thời rollback và failover, khó biết bước nào tác động tới lỗi; khi không thể tách, ghi rõ đó là giới hạn của kết luận.

## 7. Tổ chức thông tin trong tài liệu sự cố

Trong chương “Thông tin và bằng chứng”, một tài liệu trung tâm nên có ít nhất **bốn nơi ghi khác nhau**:

| Thành phần | Lưu loại thông tin nào | Không nên chứa |
| --- | --- | --- |
| **Current status** | Tác động đã xác nhận, trạng thái, rủi ro, việc đang làm, lần cập nhật kế tiếp | Câu khẳng định root cause chưa đủ chứng cứ |
| **Timeline & evidence log** | Sự kiện gốc, nguồn, thời gian, phạm vi và đính chính | Nhận định suy đoán không dán nhãn |
| **Hypothesis log** | Các cơ chế có thể có, dự đoán, kiểm tra, dữ kiện thuận/nghịch | Chỉ một giả thuyết được mặc định là đúng |
| **Decision & action log** | Quyết định của IC, người thực hiện, lý do, rủi ro, điều kiện thành công | Dùng việc hoàn tất thao tác như bằng chứng tự động đã hồi phục |

### 7.1. Mẫu bản ghi cho một quan sát

~~~yaml
evidence_id: E-014
kind: OBSERVATION
observed_at_utc: "2026-10-14T10:13:00Z"
event_window_utc: "2026-10-14T10:08:00Z/2026-10-14T10:13:00Z"
recorded_at_utc: "2026-10-14T10:14:00Z"
service: checkout-api
scope: "region=sg; route=POST /checkout"
measurement: "HTTP 5xx responses / all HTTP responses"
value: "24%"
sample_size: "12000 requests"
source_ref: "D1: dashboard URL kèm query và time range"
confidence: CONFIRMED_AS_REPORTED_BY_SOURCE
limitations:
  - "Retry và nhiều request của cùng một khách có thể làm sai lệch tỷ lệ người dùng"
  - "Các vùng ngoài sg chưa được kiểm tra trong cửa sổ này"
recorded_by: incident-scribe
~~~

Đây là **mẫu minh họa trong bài học**, không phải schema bắt buộc của nền tảng cụ thể. Trường `CONFIRMED_AS_REPORTED_BY_SOURCE` nhấn mạnh rằng “dashboard thật sự hiện số đó” khác với “phạm vi người dùng thực tế đã được đo chính xác”. Nếu không biết `sample_size`, không được tự điền số giả; ghi `UNKNOWN`.

### 7.2. Mẫu bảng giả thuyết

~~~markdown
| ID | Mệnh đề | Ủng hộ | Phản bác/giới hạn | Kiểm tra tiếp | Owner | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| H1 | Gateway v4.8.2 gây lỗi | Deploy trước khi lỗi tăng | Chưa so sánh với instance v4.8.1 | Lỗi theo version | TL | OPEN |
| H2 | Dependency X chậm khiến checkout timeout | Trace lỗi chờ X | Chưa biết các caller khác có lỗi không | Tra trace caller độc lập | SME-X | OPEN |
~~~

Nên giữ phiên bản cũ và lịch sử thay đổi trạng thái, ví dụ `H1: OPEN → WEAKENED` khi phép đo làm giảm khả năng H1. Nếu giả thuyết bị bác bỏ, vẫn nên giữ dòng cùng căn cứ: đó là tri thức quan trọng cho hậu kiểm và cho phép người mới hiểu vì sao đội không lặp lại kiểm tra cũ.

### 7.3. Ghi phát biểu và nguồn con người

Một câu nói trong war room như “tôi thấy có vẻ do database” được ghi **như lời nhận định của người nói**, không tự biến thành sự kiện đo được:

> “10:16 UTC — Database SME nêu giả thuyết kết nối bị giới hạn; chưa có số liệu pool. Hành động A07: kiểm tra pool saturation và connection errors, owner SME, dự kiến phản hồi 10:21 UTC.”

Scribe giúp biến suy đoán thành nhiệm vụ kiểm tra. Trách nhiệm của người nêu giả thuyết là cung cấp bối cảnh, **không phải chịu quy lỗi nếu giả thuyết sai**. Trong sự cố, đưa ra và bác bỏ giả thuyết là một phần bình thường của điều tra.

## 8. Tình huống xuyên suốt: checkout lỗi sau triển khai

Tình huống sau là **giả định phục vụ học tập**, không phải sự cố có thật. Checkout API tại vùng Singapore bắt đầu ghi nhận nhiều HTTP 5xx. Đội vừa triển khai `gateway v4.8.2`, nên giả thuyết “do deploy” xuất hiện trước. Đội tổ chức Incident Command, ghi rõ các giả thuyết cạnh tranh và giảm thiểu bằng tuyến thanh toán dự phòng sau khi kiểm chứng có điều kiện.

### 8.1. Quan sát ban đầu và cách diễn giải chưa hợp lý

| Thời điểm UTC, 14/10/2026 | Dữ kiện thực tế trong mô phỏng | Điều **chưa** thể kết luận |
| --- | --- | --- |
| 10:05 | Job deploy L1 xác nhận gateway v4.8.2 hoàn tất | Version mới đã gây lỗi |
| 10:08–10:13 | Dashboard D1 ghi 5xx checkout vùng sg trung bình 24% trên khoảng 12.000 request | 24% khách hàng riêng biệt không thanh toán được |
| 10:10 | Alert A1 kích hoạt điều kiện tỷ lệ lỗi vượt ngưỡng | 10:10 chính xác là lúc ảnh hưởng bắt đầu |
| 10:12 | On-call xác nhận đã nhận alert | Đội đã biết đầy đủ phạm vi và nguyên nhân |
| 10:14 | IC khai báo SEV-2 tạm thời và chỉ định Scribe | Severity là mức tin cậy về root cause |
| 10:16 | Trace E2 của một mẫu request lỗi cho thấy timeout ở bước gọi payment provider P | P là nguyên nhân nền duy nhất |

Giả sử ai đó nói “deployment vừa xong nên chắc chắn bản mới làm checkout hỏng”. Scribe nên ghi lại là **H1 — giả thuyết**, không viết vào phần “nguyên nhân đã xác nhận”.

### 8.2. Nhật ký giả thuyết diễn tiến

**Tại 10:17 UTC**, nhóm có ba giả thuyết:

| ID | Trạng thái | Lý do có thể đúng | Kiểm tra được giao |
| --- | --- | --- | --- |
| H1 | `OPEN` | Lỗi tăng sau deploy gateway | So sánh tỷ lệ lỗi theo version; rollback có kiểm soát nếu IC duyệt |
| H2 | `OPEN` | Trace cho thấy timeout ở provider P | Xem caller độc lập và độ trễ/response từ P |
| H3 | `OPEN` | Có thể gặp saturation khi lưu lượng tăng | Kiểm tra traffic, CPU, connection pool, queue depth |

**Tại 10:19 UTC**, nhóm phát hiện service `refund-api`, không sử dụng bản gateway mới, cũng có timeout trên đường gọi provider P từ khoảng 10:09. Đây là **bằng chứng ủng hộ H2** và **làm yếu phiên bản đơn giản của H1** (“chỉ bản v4.8.2 mới gây lỗi”). Tuy nhiên, không được suy rằng provider P chắc chắn sai: một thay đổi mạng chung hoặc tình trạng từ phía client có thể ảnh hưởng cả hai caller.

**Tại 10:22 UTC**, rollback gateway về v4.8.1 đã hoàn tất. Trong các cửa sổ đo liền sau đó, tỷ lệ 5xx của checkout vẫn cao tương đương trước rollback, dù có dao động tự nhiên. Kết quả này **không ủng hộ** dự đoán “chỉ cần bỏ v4.8.2 là lỗi sẽ hết”; H1 chuyển thành `WEAKENED` chứ chưa thể khẳng định mọi loại lỗi version đã bị loại trừ. IC cập nhật bản tóm tắt:

> “Rollback hoàn tất; chưa quan sát thấy cải thiện bền vững của 5xx. Đội tiếp tục kiểm tra timeout trên đường gọi provider P và các dependency liên quan. Chưa xác nhận nguyên nhân gốc.”

**Tại 10:26 UTC**, sau khi kiểm tra khả năng hoạt động của tuyến dự phòng và đánh giá rủi ro đối với giao dịch, IC cho chuyển một phần lưu lượng sang provider Q theo runbook. Metrics theo từng tuyến cho thấy nhóm request đi qua Q có tỷ lệ thành công tốt hơn trong cửa sổ so sánh. Sau khi mở rộng tuyến Q một cách kiểm soát, tỷ lệ lỗi toàn dịch vụ giảm. Điều này củng cố giả thuyết rằng **đường gọi qua P có liên quan tới tác động**, nhưng vẫn chưa chứng minh hệ thống của chính nhà cung cấp P có lỗi gốc.

**Tại 10:42 UTC**, các chỉ số mục tiêu và kiểm thử thanh toán đầu cuối đạt tiêu chí ổn định được quy định trong bài mô phỏng, backlog không còn bất thường. IC xác nhận chuyển từ theo dõi sang kết thúc ứng phó chủ động. Điều tra vì sao đường gọi qua P bị timeout được giao cho postmortem, bao gồm dữ liệu phía client, mạng, DNS, TLS, cấu hình timeout và lịch sử thay đổi của P nếu có quyền truy cập.

### 8.3. Timeline có phân loại và không lẫn nguyên nhân

| Event time (UTC) | Loại | Nội dung có thể xác nhận | Bằng chứng / giới hạn |
| --- | --- | --- | --- |
| 10:05 | `ACTION` | Deploy gateway v4.8.2 hoàn tất | L1; chưa chứng minh gây lỗi |
| 10:10 | `ALERT` | Cảnh báo 5xx checkout kích hoạt | A1; không thay cho impact start |
| 10:14 | `DECISION` | IC khai báo SEV-2 tạm thời | D01; theo tiêu chí ảnh hưởng giả định |
| 10:16 | `OBSERVATION` | Trace lỗi chờ gọi provider P rồi timeout | E2; mẫu trace có giới hạn |
| 10:17 | `HYPOTHESIS` | Nhóm ghi H1/H2/H3 và phân công kiểm tra | Hypothesis log |
| 10:19 | `OBSERVATION` | Caller độc lập `refund-api` cũng timeout khi gọi P | E3; hỗ trợ H2, không khẳng định root cause |
| 10:22 | `ACTION` | Rollback về v4.8.1 hoàn tất | L2; 5xx chưa cải thiện bền vững |
| 10:26 | `DECISION` | IC phê duyệt chuyển một phần lưu lượng qua Q | D02; có kiểm tra tương thích/rủi ro |
| 10:32 | `OBSERVATION` | Đã quan sát tỷ lệ thành công tăng ở tuyến Q; lỗi toàn dịch vụ giảm | E4; cần theo dõi và kiểm tra khác biệt lưu lượng |
| 10:42 | `DECISION` | IC xác nhận kết thúc ứng phó chủ động theo tiêu chí mô phỏng | D03; điều tra cơ chế gốc tiếp tục |

Không cần đưa H1 vào bảng như một “sự kiện kỹ thuật đã xảy ra”. Sự kiện lúc 10:17 là **nhóm tạo giả thuyết**, còn nội dung H1 thuộc hypothesis log và có thể thay đổi. Khi đọc timeline, người nhận ca biết **lúc nào một dữ kiện trở nên sẵn có** và lúc nào đội đã quyết định dựa trên dữ kiện đó.

### 8.4. Vì sao đây chưa phải root cause analysis hoàn chỉnh?

Có ít nhất ba cách giải thích khác nhau cùng phù hợp với nhiều quan sát:

1. Provider P thực sự gặp suy giảm trong một thành phần của họ.
2. Đường mạng, DNS hoặc kết nối TLS từ môi trường hiện tại tới P gặp sự cố, trong khi Q dùng đường khác.
3. Cấu hình gọi P chung cho nhiều client có vấn đề, và chuyển sang Q chỉ bỏ qua cấu hình đó.

Kết quả chuyển tuyến **hỗ trợ việc cô lập đường gọi P để giảm thiểu**, nhưng chưa phân biệt hoàn toàn ba cơ chế. Một postmortem tốt sẽ liệt kê bằng chứng cần thu thập và các yếu tố góp phần, không quy trách nhiệm cho nhà cung cấp hay cá nhân trước khi chứng minh.

### 8.5. Điều chỉnh severity và trạng thái có cần chờ biết nguyên nhân không?

Không. **Severity** chủ yếu phản ánh tác động, độ khẩn cấp và yêu cầu phối hợp theo chính sách của tổ chức; còn mức chắc chắn về nguyên nhân là một trục riêng. Đội có thể khai báo `SEV-2` khi tỷ lệ thanh toán thất bại cao, dù chưa biết vì sao. IC có thể duyệt một phương án giảm thiểu nếu rủi ro được đánh giá và có phép đo kết quả, dù các giả thuyết vẫn mở.

Tương tự, trạng thái `RESOLVED` trong ví dụ có nghĩa **tác động vận hành đã được xác nhận khắc phục theo tiêu chí**; nó không có nghĩa root cause đã được phân tích xong. Nếu còn giao dịch cần đối soát hoặc hậu quả chưa được xử lý, phải nêu rõ phạm vi và owner trước khi tuyên bố hết tác động.

## 9. Giao thức đối thoại trong war room: hỏi để kiểm chứng

Các câu hỏi ngắn có thể ngăn nhóm đi từ quan sát sang kết luận quá nhanh.

| Khi nghe phát biểu | Câu hỏi nên đặt | Kết quả mong muốn |
| --- | --- | --- |
| “Lỗi bắt đầu ngay sau deploy.” | “Mốc bắt đầu lỗi lấy từ metric nào, cùng timezone chưa, có quan sát trước deploy không?” | Cửa sổ thời gian và nguồn xác thực |
| “Chắc chắn là database.” | “Có trace lỗi tại DB, số liệu saturation và bằng chứng phản bác nào?” | Chuyển câu khẳng định thành giả thuyết kiểm tra được |
| “Các vùng khác đều tốt.” | “Có dashboard từng vùng, cùng traffic và độ trễ ingest không?” | Tránh suy luận từ dữ liệu thiếu |
| “Rollback đã chữa xong.” | “Rollback xong lúc nào; 5xx, latency, synthetic và backlog trước/sau ra sao?” | Phân biệt hoàn tất thao tác và phục hồi |
| “Provider P gây lỗi.” | “Ta xác định được timeout trên đường gọi P hay có bằng chứng sự cố từ phía P?” | Định đúng phạm vi kết luận |
| “Khách hàng đã dùng bình thường.” | “Kiểm tra trên luồng nào, vùng nào, trong bao lâu, bằng dữ liệu gì?” | Đưa điều kiện xác nhận khôi phục vào tài liệu |

Scribe có thể dùng cách viết ngắn gọn sau:

> “Tôi ghi câu này là giả thuyết H2. Bằng chứng hiện có là trace E2, chưa xác minh root cause. Technical Lead sẽ đối chiếu các caller và báo lại lúc 10:21 UTC.”

Cách này không phủ nhận ý kiến kỹ sư; nó giúp nhóm ưu tiên phép kiểm chứng và giữ nguyên chất lượng thông tin.

## 10. Truyền thông khi chưa biết nguyên nhân

Thông báo tốt không bắt buộc phải nêu nguyên nhân. Nó phải trung thực về **ảnh hưởng**, **hành động đang tiến hành** và **mốc cập nhật tiếp theo**.

### 10.1. Ví dụ thông báo nội bộ

> **10:20 UTC — INCIDENT SEV-2, checkout vùng sg:** Tỷ lệ HTTP 5xx của luồng checkout đang tăng; D1 đo 24% trong cửa sổ 10:08–10:13 UTC, phạm vi người dùng chính xác đang xác minh. Trace mẫu ghi nhận timeout trên đường gọi thanh toán. Có một lần deploy gần thời điểm lỗi tăng, **chưa xác nhận liên hệ nhân quả**. Đội đang so sánh các caller và chuẩn bị biện pháp giảm thiểu; IC cập nhật tiếp lúc 10:30 UTC. Tài liệu chuẩn: [liên kết nội bộ].

Thông điệp có thể chứa chi tiết kỹ thuật vì đối tượng nội bộ cần phối hợp. Nhưng vẫn nên tránh khẳng định “nhà cung cấp lỗi” nếu chưa có chứng cứ.

### 10.2. Ví dụ thông báo tới khách hàng

> “Chúng tôi đang điều tra tình trạng một số giao dịch thanh toán không hoàn tất tại khu vực bị ảnh hưởng. Nhóm vận hành đang triển khai biện pháp giảm tác động và theo dõi khả năng hoàn tất giao dịch. Chúng tôi sẽ cập nhật tiếp vào 10:30 UTC hoặc sớm hơn nếu có thay đổi quan trọng.”

Không đưa tỷ lệ chính xác nếu phép đo chưa phản ánh tác động tới người dùng, không nêu nguyên nhân chưa được xác nhận và không đưa ETA khôi phục như một cam kết khi chưa có cơ sở. Việc phát hành theo quy trình phê duyệt và trách nhiệm của Communications Lead; mỗi phiên bản đã gửi phải có dấu thời gian và đường dẫn trong communications log.

### 10.3. Giao tiếp khi bằng chứng thay đổi

Giả sử lúc 10:17 đội từng nghĩ deploy là nguyên nhân, đến 10:22 rollback không đem lại cải thiện. Bản cập nhật tiếp theo có thể viết:

> “Đội đã hoàn tất rollback có kiểm soát. Trong cửa sổ quan sát sau thao tác, các chỉ số lỗi chưa cải thiện bền vững. Chúng tôi tiếp tục kiểm tra đường gọi thanh toán và phương án định tuyến dự phòng. Nguyên nhân vẫn đang điều tra.”

Không cần che giấu việc giả thuyết ban đầu giảm độ tin cậy. Ghi lại điều chỉnh là dấu hiệu của quá trình điều tra có kỷ luật, không phải bằng chứng đội kém năng lực.

## 11. Các thiên kiến thường gặp khi điều tra sự cố

| Thiên kiến/bẫy | Biểu hiện | Cách hạn chế |
| --- | --- | --- |
| **Post hoc** (sau đó nên do đó) | “Deploy trước lỗi, vậy deploy gây lỗi” | Đòi hỏi cơ chế, bằng chứng phân biệt và xem xét thay đổi đồng thời |
| **Confirmation bias** | Chỉ tìm trace ủng hộ giả thuyết mình chọn | Đặt trước một phép thử có thể bác bỏ; ghi cả dữ kiện trái chiều |
| **Anchoring** | Cả phòng bám mãi vào chẩn đoán đầu tiên | Duy trì hai hoặc ba giả thuyết cạnh tranh; xem lại khi có dữ kiện mới |
| **Availability bias** | Người vừa sửa DB mặc định vấn đề do DB | Dựa trên nguồn đo và phạm vi, không chỉ ký ức sự cố gần nhất |
| **Outcome bias / hindsight bias** | Vì failover thành công nên cho rằng đội từ đầu phải biết root cause | Đánh giá quyết định theo dữ kiện sẵn có **tại thời điểm ra quyết định** |
| **Survivorship/sampling bias** | Xem vài request thành công trên canary rồi kết luận mọi khách hàng ổn | Kiểm tra nhóm thất bại, tỷ lệ mẫu, vùng, khách hàng và hành trình đầy đủ |
| **Base-rate neglect** | Xem một lỗi hiếm mà không xét mức thường gặp | So với đường cơ sở của cùng route, thời điểm, lưu lượng và điều kiện |
| **Goodhart/metric fixation** | Tối ưu mỗi 5xx mà bỏ sót giao dịch bị chậm, mất hoặc cần đối soát | Dùng nhiều tín hiệu và kiểm tra trải nghiệm người dùng cuối |

Những bẫy này không phải “lỗi của một cá nhân”. Tình huống khẩn cấp, giới hạn thời gian và quan sát không đầy đủ khiến mọi đội dễ rơi vào chúng. Runbook, biểu mẫu hypothesis log và vai trò Scribe giúp giảm rủi ro có hệ thống.

## 12. Quy trình áp dụng từ phát hiện tới hậu kiểm

### Giai đoạn A — Phát hiện và phân loại ảnh hưởng

1. Tạo Incident ID và tài liệu chuẩn khi đạt ngưỡng khai báo.
2. Ghi các quan sát ban đầu với nguồn, thời gian UTC, phạm vi và mức độ chưa chắc chắn.
3. IC phân cấp mức ảnh hưởng dựa trên dịch vụ và người dùng bị tác động; **không đợi biết root cause**.
4. Đặt lịch cập nhật tiếp theo để các bên liên quan không chờ tin vô thời hạn.

### Giai đoạn B — Điều tra có cấu trúc

1. Phân loại mọi khẳng định thành `OBSERVED` / `REPORTED` / `INFERRED` / `HYPOTHESIS` / `DECISION`.
2. Đặt tên hai hoặc ba giả thuyết cụ thể có dự đoán khác nhau.
3. Giao người kiểm tra và ghi dấu thời gian, nguồn; tìm cả bằng chứng thuận chiều và phản bác.
4. Đánh giá chất lượng nguồn: time range, sampling, clock skew, quyền truy cập và độ trễ ingest.
5. Ghi kết quả âm tính và lý do cập nhật độ tin cậy, tránh lặp lại vòng điều tra cũ.

### Giai đoạn C — Giảm thiểu an toàn và xác nhận kết quả

1. Ưu tiên phương án giảm tác động có thể kiểm soát theo runbook, đánh giá rủi ro và phê duyệt.
2. Ghi **đề xuất, quyết định, bắt đầu thao tác, hoàn tất thao tác** thành các mốc khác nhau.
3. Đo trước/sau theo cùng bộ lọc, để ý thao tác hoặc biến số thay đổi cùng lúc.
4. Xác nhận hành trình người dùng, lỗi, độ trễ, queue/backlog và thời gian ổn định phù hợp SLO.
5. Chỉ chuyển trạng thái khôi phục khi tiêu chí được đáp ứng và IC/người có thẩm quyền xác nhận.

### Giai đoạn D — Truyền thông, bàn giao và postmortem

1. Dùng quan sát đã xác nhận để thông báo tác động và tiến độ, nói rõ phần nguyên nhân còn chưa biết.
2. Bàn giao trạng thái giả thuyết, phép kiểm tra tiếp, owner, bằng chứng và những điều đã bị bác bỏ.
3. Lưu timeline và lịch sử thay đổi nhận định, kể cả khi các kết luận sau sự cố khác nhận định ban đầu.
4. Trong postmortem, tìm cơ chế, điều kiện góp phần và hạn chế của hệ thống; tránh quy kết cá nhân từ một hành động riêng lẻ.
5. Chuyển phát hiện thành cải tiến runbook, cảnh báo, khả năng quan sát, guardrail triển khai và tình huống diễn tập.

### 12.1. Khi nào được viết “đã xác định nguyên nhân”?

Không có một ngưỡng bằng chứng chung áp dụng cho mọi tổ chức. Tối thiểu cần chứng minh **một cơ chế được định nghĩa cụ thể**, có nguồn đáng tin, phù hợp trình tự thời gian, giải thích các triệu chứng chính và đã xem xét những phương án thay thế quan trọng. Một thao tác giảm thiểu thành công có thể làm tăng độ tin cậy, nhưng không thay thế phân tích các yếu tố đồng thời. Nếu vẫn còn khoảng trống, viết:

> “Bằng chứng hiện có **ủng hộ mạnh** cơ chế X dẫn tới triệu chứng Y trong phạm vi Z; các điều kiện góp phần A/B và nguyên nhân nền của X còn được điều tra.”

Khi bằng chứng chỉ đủ xác nhận **một mắt xích** của chuỗi lỗi, nêu rõ mắt xích đó. Không nhất thiết phải chọn nhãn nhị phân “đã tìm được / chưa tìm được” cho toàn bộ hệ thống.

## 13. Thực hành: phân loại và thiết kế phép kiểm chứng

### 13.1. Bài tập 1 — Phân loại phát biểu

Trong một incident cache, nhóm nhận những câu sau:

1. “Dashboard hiện cache hit ratio giảm từ khoảng 93% xuống 41% trong cửa sổ 09:00–09:05 UTC, vùng `ap-southeast-1`.”
2. “Tôi nghĩ deploy lúc 08:55 làm thay đổi key format.”
3. “Support báo một số người dùng phải tải lại trang nhiều lần.”
4. “Chúng ta nên rollback bản deploy, nhưng cần xem tác động lên schema.”
5. “Redis chắc chắn hỏng vì latency ứng dụng tăng cùng lúc.”
6. “Log ghi nhận nhiều request đi qua nhánh fallback; chưa rõ tỷ lệ toàn bộ lưu lượng.”

**Yêu cầu:** gắn nhãn, tìm chỗ vượt quá dữ liệu và viết lại câu số 5 theo hướng kiểm chứng được.

**Đáp án gợi ý:**

| Câu | Loại phù hợp | Ghi chú |
| --- | --- | --- |
| 1 | `OBSERVED` | Cần link truy vấn và định nghĩa metric; số “93%” có thể là baseline |
| 2 | `HYPOTHESIS` | Dự đoán phải tìm thay đổi key format và miss theo version |
| 3 | `REPORTED` | Là phản hồi khách hàng, chưa biết tổng số người bị ảnh hưởng |
| 4 | `PROPOSED_ACTION` | Chưa phải quyết định đã phê duyệt hay thao tác hoàn thành |
| 5 | Giả thuyết nhân quả **bị viết như kết luận** | Chưa có bằng chứng trực tiếp Redis hỏng |
| 6 | `OBSERVED` kèm giới hạn | Cần tỷ lệ fallback trên mẫu đại diện |

Viết lại câu 5:

> “Latency của ứng dụng tăng trong cùng khoảng thời gian cache hit ratio giảm. Một giả thuyết là truy cập Redis chậm hoặc cache miss tăng gây tăng đường đi fallback. Cần kiểm tra Redis latency, error rate, miss theo key/version và phân bố trace trước khi kết luận.”

### 13.2. Bài tập 2 — Chọn phép kiểm tra phân biệt

Trong một đợt checkout 503 sau deploy, có hai giả thuyết:

- H1: một feature flag mới khiến request đi qua nhánh lỗi trong ứng dụng.
- H2: provider thanh toán P phản hồi chậm độc lập với feature flag.

Hãy đề xuất **một phép kiểm tra ít rủi ro** cho mỗi giả thuyết, kèm điều kiện làm giả thuyết yếu đi.

**Gợi ý:**

| Giả thuyết | Phép kiểm tra | Điều làm giảm độ tin cậy |
| --- | --- | --- |
| H1 | Đối chiếu trace và tỷ lệ lỗi theo `flag_on/flag_off` trên tập có đủ cỡ mẫu, cùng route/vùng; xem nơi trả 503 | Lỗi tương tự ở cả nhóm `flag_off` và không đi qua nhánh flag, sau khi kiểm tra được nhiễu |
| H2 | Đối chiếu timeout khi gọi P ở các service/caller độc lập, upstream response time và dấu thời gian lỗi | Đường gọi P ổn định trong nhóm trace đại diện, lỗi phát sinh trước bước gọi P |

Kết quả khác nhau giữa hai nhóm cần kiểm tra sự khác biệt về traffic, vùng, retry và lựa chọn mẫu. Phép đối chiếu không ngẫu nhiên có thể giúp ưu tiên điều tra nhưng chưa tự bảo đảm nhân quả.

### 13.3. Bài tập 3 — Soạn một bản cập nhật khẩn cấp

Dữ kiện giả định:

~~~text
11:00 UTC: alert checkout 5xx kích hoạt.
11:03 UTC: IC khai báo incident; severity theo tác động đang đánh giá.
11:05 UTC: deployment gần thời điểm lỗi được xác nhận từ release log.
11:07 UTC: Technical Lead phát hiện timeout ở đường gọi một dependency.
11:08 UTC: chưa có đủ số liệu định lượng số người dùng ảnh hưởng.
11:10 UTC: kế hoạch giảm thiểu đang được IC và owner đánh giá, chưa phê duyệt.
~~~

Viết bản cập nhật 4–6 câu cho nội bộ, gồm quan sát có nguồn, mức độ chưa biết, trạng thái hành động và mốc cập nhật tiếp theo. Không được viết “deploy là nguyên nhân” hoặc “đã khắc phục”.

**Một bản trả lời tham khảo:**

> “11:10 UTC — Nhóm đang điều tra HTTP 5xx của checkout sau cảnh báo lúc 11:00 UTC. Release log xác nhận có một thay đổi gần thời điểm lỗi; trace mẫu ghi nhận timeout trên đường gọi dependency, **chưa xác nhận quan hệ nhân quả**. Phạm vi người dùng ảnh hưởng và mức severity cuối cùng đang được đánh giá. Technical Lead tiếp tục thu thập các phép đo theo route/vùng, còn IC đang xem xét phương án giảm thiểu và rủi ro trước khi phê duyệt. Cập nhật tiếp dự kiến 11:20 UTC.”

### 13.4. Tự đánh giá

Một câu trả lời đạt yêu cầu khi:

- Không biến lời báo cáo, tương quan hoặc ý kiến cá nhân thành nguyên nhân đã xác nhận.
- Có nguồn, thời gian, phạm vi và giới hạn quan sát khi thông tin cho phép.
- Mỗi giả thuyết có dự đoán, phép thử và khả năng bị bác bỏ.
- Có người phụ trách và mốc cập nhật cho điều chưa rõ.
- Đề xuất giảm thiểu dựa trên ảnh hưởng và rủi ro, không cần chờ root cause nhưng vẫn đo kết quả.
- Truyền thông phản ánh chính xác trạng thái “đang điều tra / đang giảm thiểu / đã kiểm chứng khôi phục”.

## 14. Checklist áp dụng ngay trong sự cố

Trước khi chốt một nội dung vào tài liệu chuẩn hoặc phát thông báo, tự hỏi:

- **Nguồn:** Có log, metric, trace, ticket hoặc người báo cụ thể không? Truy vấn có thể mở lại?
- **Thời gian:** Dữ liệu có cửa sổ và timezone rõ ràng? Thời điểm quan sát khác thời điểm nhập tài liệu không?
- **Phạm vi:** Đang nói về request, người dùng, vùng, service hay toàn hệ thống? Có mẫu số và giới hạn đo?
- **Loại phát biểu:** Đây là sự kiện/quan sát, suy luận, giả thuyết, đề xuất, quyết định hay kết luận?
- **Nhân quả:** Có cơ chế và bằng chứng phân biệt với giả thuyết khác, hay chỉ là tương quan theo thời gian?
- **Độ bất định:** Điều gì chưa biết, nguồn có thể sai ở đâu và ai sẽ kiểm tra tiếp?
- **Giảm thiểu:** Quyết định được phê duyệt chưa, rủi ro/rollback plan là gì, đo hiệu lực bằng gì?
- **Khôi phục:** Có kiểm tra hành trình người dùng và hậu quả tồn đọng, thay vì chỉ nhìn job hoàn tất?
- **Truyền thông:** Nội dung cho từng đối tượng có nêu đúng điều đã xác nhận và lịch cập nhật?
- **Hậu kiểm:** Có giữ lại giả thuyết đã bị bác bỏ, đính chính và bối cảnh quyết định để học hỏi không đổ lỗi?

**Ghi nhớ:** trong Incident Command, **sự thật quan sát được là đầu vào cho quyết định; giả thuyết là công cụ để tìm thêm bằng chứng; kết luận nguyên nhân là kết quả của kiểm chứng**. Giữ ba lớp này tách bạch giúp đội ứng phó nhanh mà không đánh đổi tính chính xác, đồng thời tạo nền tảng cho truyền thông đáng tin cậy, khôi phục có chứng cứ, postmortem không đổ lỗi và cải tiến runbook qua mỗi lần diễn tập.
