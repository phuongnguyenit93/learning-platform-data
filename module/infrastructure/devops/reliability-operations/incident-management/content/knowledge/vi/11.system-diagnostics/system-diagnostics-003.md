# Ưu tiên phép kiểm tra theo tác động, thời gian và độ an toàn

## Mục tiêu học tập

Sau bài học, người học có thể:

- Ưu tiên phép kiểm tra khi chẩn đoán sự cố dựa trên **tác động đến người dùng**, **thời gian để có thông tin giúp ra quyết định** và **độ an toàn đối với hệ thống đang suy giảm**.
- Phân biệt hành động **thu thập bằng chứng**, **kiểm định giả thuyết** và **giảm thiểu/phục hồi**; biết khi nào các luồng này nên diễn ra song song.
- Sàng lọc phép kiểm tra theo rủi ro: tải hệ thống, tính toàn vẹn dữ liệu, phạm vi ảnh hưởng, khả năng hoàn tác, quyền vận hành và nguy cơ khiến sự cố nặng hơn.
- Lập thứ tự thử nghiệm có dự đoán, điều kiện dừng, bằng chứng đối chiếu và người phụ trách; đánh giá lại ưu tiên khi phạm vi sự cố hoặc mức độ chắc chắn thay đổi.
- Áp dụng phương pháp trong **Incident Command**, cập nhật truyền thông khẩn cấp, xác nhận khôi phục và ghi nhận bài học cho postmortem không đổ lỗi, runbook và diễn tập ứng phó.

## 1. Vì sao không thể kiểm tra mọi giả thuyết theo thứ tự ngẫu nhiên?

Khi dịch vụ đang lỗi, danh sách khả năng có thể rất dài: DNS, CDN, phiên bản mới, database, cache, message broker, network, một API bên ngoài, hay chính client. Mỗi phép kiểm tra tiêu tốn thời gian và tài nguyên; một số thao tác còn có thể làm tăng tải hoặc thay đổi dữ liệu. Trong lúc đó, người dùng tiếp tục chịu ảnh hưởng.

Giả sử đơn hàng không được xác nhận. Đội có các lựa chọn: xem tỷ lệ hoàn thành hành trình (2 phút), kiểm tra consumer lag trên dashboard (3 phút), đọc log lỗi của worker (5 phút), truy vấn toàn bộ bảng đơn hàng trên production (30 phút và có nguy cơ gây tải), hay phát lại hàng nghìn message từ dead-letter queue (nguy cơ xử lý trùng). Nếu chọn theo sở thích hoặc sự quen tay của người trực, đội có thể bỏ lỡ tín hiệu mạnh và thực hiện một bước rủi ro trước khi hiểu tác động.

Trong phạm vi **DEVOPS_INCIDENT_MANAGEMENT**, chẩn đoán phục vụ mục tiêu lớn hơn: phát hiện và phân cấp sự cố, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục và truyền thông. Vì thế, **phép kiểm tra tốt nhất không nhất thiết là phép kiểm tra chi tiết nhất**. Đó là phép kiểm tra giúp đội đưa ra **quyết định có ích** sớm, với **rủi ro được kiểm soát** và phù hợp với mức tác động đang xảy ra.

> **Nguyên tắc:** Chọn câu hỏi cần trả lời trước, xác định bằng chứng nào sẽ đổi quyết định, rồi mới chọn công cụ và cách thu thập. Không kéo dài tác động đến người dùng chỉ để đạt sự chắc chắn tuyệt đối về nguyên nhân gốc.

### 1.1. Ba hoạt động có thể phối hợp nhưng phải gọi đúng tên

| Hoạt động | Mục tiêu | Ví dụ | Cách đánh giá |
| --- | --- | --- | --- |
| **Quan sát/thu thập bằng chứng** | Đo triệu chứng, phạm vi, sự biến đổi hoặc điểm nghẽn | Xem metric consumer lag theo topic | Dữ liệu có trả lời câu hỏi và đủ tin cậy không? |
| **Kiểm định giả thuyết** | Phân biệt các cơ chế nhân quả cạnh tranh | So sánh queue lag, worker error và lịch sử cấu hình | Dự đoán nào được ủng hộ/bác bỏ? |
| **Giảm thiểu/khôi phục** | Giảm tác động đến người dùng, phục hồi hành trình | Rollback bản worker lỗi theo runbook | Tỷ lệ hoàn thành và tính đúng đắn nghiệp vụ có phục hồi không? |

Rollback có thể đồng thời đem lại bằng chứng về một thay đổi liên quan, nhưng **khôi phục sau rollback không tự động chứng minh nguyên nhân gốc duy nhất**. Với incident nghiêm trọng, Incident Commander có thể ưu tiên biện pháp giảm thiểu đã biết an toàn trước khi hoàn thành mọi bước chẩn đoán.

## 2. Ba tiêu chí ưu tiên: tác động, thời gian và độ an toàn

### 2.1. Tác động: phép kiểm tra có giúp xử lý điều đang làm hại người dùng?

Trước khi xem dashboard kỹ thuật, xác định:

1. **Hành trình hỏng:** người dùng không đăng nhập, không thanh toán, không nhận xác nhận đơn, hay không truy cập được sản phẩm?
2. **Mức độ và phạm vi:** bao nhiêu người dùng, request hoặc giao dịch bị ảnh hưởng; kênh, khu vực, tenant, tính năng nào?
3. **Mức độ khẩn cấp:** sự cố đang lan rộng, gây rủi ro mất dữ liệu, sai lệch giao dịch, an toàn thông tin hay vi phạm mục tiêu dịch vụ?
4. **Khả năng đổi quyết định:** kết quả phép kiểm tra có giúp phân cấp severity, chọn giảm thiểu hoặc xác nhận phục hồi không?

Tác động phải được đo bằng kết quả người dùng, không chỉ bởi một CPU graph. Ví dụ, API trả HTTP `202 Accepted` nhưng hàng nghìn đơn hàng nằm ở trạng thái `pending` vẫn là một vấn đề nghiệp vụ nghiêm trọng. Ngược lại, CPU tăng trong khi hành trình và SLI ổn định có thể cần điều tra nhưng không nhất thiết là incident cùng mức ưu tiên.

Mức severity và ngưỡng kích hoạt Incident Command **phụ thuộc chính sách của tổ chức**. Không tự gán SEV1 hay SEV2 chỉ dựa trên một ngưỡng phần trăm phổ quát.

**Tác động của chính phép kiểm tra** cũng cần xét: truy vấn log quá rộng có thể đẩy tải lên observability backend; chạy thử một payment transaction thật có thể phát sinh tiền hoặc trạng thái trùng. Một phép thử tưởng nhỏ vẫn có thể gây ảnh hưởng lớn nếu nó vượt qua ranh giới nghiệp vụ nhạy cảm.

### 2.2. Thời gian: tính đến thời điểm có thể ra quyết định

Tổng thời gian cần thiết không chỉ là thời gian gõ câu lệnh:

```text
Thời gian đến quyết định
  = chuẩn bị + chờ quyền truy cập/phối hợp
  + chạy phép kiểm tra + chờ telemetry cập nhật
  + đọc/đối chiếu kết quả + quyết định bước tiếp
```

Ví dụ giả định: một truy vấn metrics có thể chạy trong 10 giây nhưng cần thêm 3 phút để cửa sổ đo ổn định; một cuộc kiểm tra cấu hình có thể mất 2 phút nếu dashboard sẵn có, hoặc lâu hơn nếu chưa xác định owner. Hãy ước tính **thời gian để có thông tin đủ hành động**, không quảng bá thời gian thực thi lệnh như toàn bộ thời gian chẩn đoán.

Ba khái niệm quan trọng:

- **Time to evidence:** bao lâu có được tín hiệu có thể kiểm chứng?
- **Time to mitigation:** bao lâu có thể giảm tác động sau khi có tín hiệu?
- **Opportunity cost:** trong lúc kiểm tra, có bao nhiêu người dùng/giao dịch tiếp tục bị ảnh hưởng, và có bỏ lỡ hành động giảm thiểu rõ ràng hơn không?

Nếu một phép đo thụ động 2 phút giúp phân biệt database với hàng đợi, nó thường đáng làm trước phép kiểm tra cấu hình mất 20 phút. Nhưng nếu nhiều giao dịch đang thất bại và có rollback an toàn đã được chuẩn hóa, giảm thiểu có thể được ưu tiên **song song** với đọc metrics, thay vì chờ tất cả dữ liệu.

### 2.3. Độ an toàn: hỏi “nếu phép kiểm tra sai thì chuyện gì xảy ra?”

Đánh giá độ an toàn theo các chiều:

| Chiều rủi ro | Câu hỏi trước khi làm |
| --- | --- |
| **Tải và độ ổn định** | Phép thử làm tăng CPU, I/O, kết nối, log volume, queue depth hoặc request rate bao nhiêu? |
| **Tính toàn vẹn dữ liệu** | Có tạo đơn, thu tiền, gửi thông báo, thay đổi trạng thái hay tạo side effect khó hoàn tác không? |
| **Blast radius** | Một instance/cohort nhỏ hay toàn bộ production, nhiều khu vực và khách hàng? |
| **Reversibility** | Có rollback/abort được không? Việc hoàn tác có khôi phục dữ liệu và trạng thái nghiệp vụ không? |
| **Quyền hạn và phối hợp** | Ai có quyền thao tác, ai chịu trách nhiệm, Incident Commander có biết không? |
| **Bảo mật và riêng tư** | Dữ liệu thu thập có lộ token, thông tin cá nhân, chi tiết thanh toán hoặc bí mật không? |
| **Khả năng quan sát** | Có metric/guardrail đủ nhanh để phát hiện tác dụng phụ và dừng kịp thời không? |

**Read-only không đồng nghĩa zero-risk.** Một truy vấn `SELECT` không giới hạn trên bảng lớn vẫn có thể chiếm CPU, I/O và kết nối; bật debug logging cho mọi request có thể làm đầy ổ đĩa hoặc tăng độ trễ. Do đó, kể cả quan sát thụ động cũng nên giới hạn thời gian, số mẫu và phạm vi.

### 2.4. Điều kiện an toàn là cổng bắt buộc, không phải điểm trừ nhỏ

Một phép thử hứa hẹn nhiều thông tin nhưng có thể thu tiền thật hai lần, làm mất dữ liệu hoặc tăng tải lên hệ thống đã bão hòa **không được phép đứng đầu chỉ vì “rất nhanh”**. Trước khi so sánh lợi ích và thời gian, phải loại hoặc hoãn những thao tác vượt quá mức rủi ro chấp nhận được.

Ví dụ không nên tự thực hiện trong incident:

- Phát lại toàn bộ message tồn mà chưa xác minh idempotency và giới hạn tốc độ.
- Tăng lưu lượng kiểm thử lên dịch vụ đang bão hòa hoặc chủ động cắt mạng để “xem có tái hiện không”.
- Chạy migration, xóa cache toàn vùng, sửa dữ liệu trực tiếp để kiểm định suy đoán.
- Truy vấn dữ liệu nhạy cảm ngoài phạm vi cần thiết, chia sẻ trace chứa credential trong kênh chung.

Khi thực sự cần thao tác trên production, chỉ dùng thủ tục đã được đánh giá, quyền hạn phù hợp, người thực hiện rõ ràng, giám sát và điều kiện dừng. Những thử nghiệm chủ động có tác động lớn phù hợp hơn với **staging hoặc diễn tập đã thiết kế an toàn** sau incident.

## 3. Khung chọn phép kiểm tra có thể dùng trên cầu incident

### Bước 1. Đặt câu hỏi gắn với quyết định

Không bắt đầu bằng “Tôi biết một lệnh để xem database”. Hãy hỏi: “Kết quả nào quyết định chúng ta nên rollback worker hay chuyển nguồn lực sang điều tra queue?”

Một câu hỏi tốt mô tả hai hoặc nhiều hướng quyết định khác nhau:

> Nếu consumer đã ngừng xử lý, cần kiểm tra trạng thái worker và khả năng rollback. Nếu consumer vẫn xử lý bình thường nhưng queue nhập nhanh hơn đầu ra, cần xem tải, tốc độ xử lý, downstream và giới hạn capacity.

Câu hỏi đó cho thấy **consumer throughput, lag và error** có giá trị thông tin cao. Còn cấu hình DNS của frontend không trực tiếp phân biệt hai hướng trên nếu hành trình đặt đơn đã vào API thành công.

### Bước 2. Liệt kê giả thuyết và dự đoán phân biệt

Không cần một danh sách vô hạn. Với mỗi giả thuyết cạnh tranh, ghi *nếu đúng sẽ thấy gì* và *điều gì làm yếu nó*.

| Giả thuyết | Dự đoán quan sát được | Phép kiểm tra ứng viên |
| --- | --- | --- |
| Worker không chạy sau rollout | Số consumer active giảm, deployment có restart/crash tăng, enqueue vẫn có | Dashboard consumer, trạng thái rollout, log worker |
| Downstream của worker chậm | Consumer active vẫn có, spans chờ downstream dài, throughput giảm | Traces và latency/error của downstream |
| Producer phát message quá nhiều | Enqueue rate tăng đột biến, consumer throughput có thể giữ nguyên | Producer rate, queue depth theo thời gian |
| Chỉ dashboard sai | SLI nghiệp vụ và order state vẫn hoàn thành, chỉ metric hoặc nhãn thay đổi | Đối chiếu một nguồn quan sát độc lập |

Một phép kiểm tra **phân biệt được nhiều giả thuyết** thường đáng ưu tiên hơn phép kiểm tra chỉ trả lời một câu hỏi hiếm, nếu độ an toàn tương đương.

### Bước 3. Loại thao tác không đủ an toàn

Xác định tác động tiềm tàng, yêu cầu phê duyệt, reversibility, dữ liệu có thể bị ảnh hưởng và guardrails. Nếu rủi ro vượt ngưỡng cho phép, chọn cách quan sát an toàn hơn hoặc hoãn sang môi trường riêng. Không cộng điểm “thông tin” để vượt qua cổng an toàn này.

### Bước 4. Xếp hạng những phép kiểm tra còn lại

Có thể dùng một bảng gọn trên incident channel:

| Phép kiểm tra | Quyết định được hỗ trợ | Thời gian giả định | Độ an toàn | Ưu tiên lý giải |
| --- | --- | --- | --- | --- |
| Dashboard tỷ lệ hoàn thành đơn và queue lag | Xác định ảnh hưởng thực và điểm nghẽn bất đồng bộ | 2–3 phút | Cao khi dashboard sẵn có | **Đầu tiên:** tác động trực tiếp, nhanh, không thay đổi production |
| Quan sát consumer throughput/restart theo phiên bản | Phân biệt worker dừng, thiếu capacity và lỗi xử lý | 3–5 phút | Cao khi dùng telemetry sẵn có | **Tiếp theo:** giúp chọn nhánh điều tra |
| Lọc log lỗi có giới hạn theo thời gian và worker | Tìm lỗi cấu hình, kết nối hoặc dữ liệu đầu vào | 4–6 phút | Cao nếu truy vấn được giới hạn | **Tiếp theo:** kiểm chứng cơ chế |
| Đối chiếu bản release và config | Xem thay đổi nào liên quan, chuẩn bị giảm thiểu | 5–8 phút | Cao nếu chỉ đọc cấu hình | **Song song:** hữu ích khi lỗi bắt đầu gần rollout |
| Rollback worker theo runbook | Giảm thiểu ảnh hưởng nếu có bằng chứng phù hợp | Tùy hệ thống | Cần đánh giá rủi ro và quyền hạn | **Hành động khôi phục:** IC quyết định theo tác động; theo dõi kết quả |
| Quét toàn bộ bảng order trên primary DB | Tìm order pending bằng truy vấn rộng | Khó dự đoán | Có thể gây tải | **Hoãn:** ưu tiên dashboard, replica hoặc truy vấn có giới hạn |
| Replay toàn bộ dead-letter queue | Thử tăng số đơn hoàn thành | Khó dự đoán | Nguy cơ xử lý trùng và quá tải | **Không dùng để chẩn đoán trực tiếp:** chỉ làm theo quy trình phục hồi an toàn |

**Các khoảng thời gian là ví dụ giả định để luyện cách xếp hạng, không phải SLO hoặc thời gian thao tác chuẩn.** Thứ tự có thể đổi nếu telemetry không đáng tin, sự cố lan rộng, hay có biện pháp giảm thiểu khẩn cấp tốt hơn.

### Bước 5. Ghi kết quả, dừng đúng lúc và xếp hạng lại

Một phép kiểm tra cần có **điều kiện kết thúc** trước khi bắt đầu. Ví dụ: “Trong tối đa 5 phút, lấy được consumer lag và restart count. Nếu nguồn metric bị trễ hoặc thiếu, chuyển sang log đã giới hạn và trạng thái deployment; không tiếp tục truy vấn vô hạn.”

Sau mỗi kết quả, ghi:

1. **Quan sát thực tế** kèm nguồn, mốc thời gian, tập dữ liệu và chất lượng.
2. **Giả thuyết được ủng hộ/bị làm yếu** và phần vẫn chưa biết.
3. **Quyết định hoặc bước tiếp theo**; ai chịu trách nhiệm.
4. **Tác động mới** đối với người dùng và hệ thống, có cần thay severity không.

Các phép kiểm tra cũ không mặc nhiên giữ ưu tiên. Nếu phát hiện mất dữ liệu, cần đổi hướng từ tối ưu latency sang bảo toàn tính nhất quán; nếu rollback đã phục hồi luồng chính, có thể chuyển các phân tích chuyên sâu sang postmortem.

## 4. Quy tắc ra quyết định nhanh dưới áp lực thời gian

Một cách nhớ hữu ích là **An toàn → Tác động → Thông tin → Thời gian → Quyết định**.

```mermaid
flowchart TD
    A[Quan sát incident và đo tác động người dùng] --> B{Có nguy cơ đang lan rộng hoặc mất dữ liệu?}
    B -- Có --> C[IC ưu tiên giảm thiểu và bảo toàn dữ liệu theo runbook]
    B -- Chưa rõ/Không --> D[Viết câu hỏi quyết định và giả thuyết cạnh tranh]
    C --> D
    D --> E[Liệt kê phép kiểm tra và dấu hiệu phân biệt]
    E --> F{Đủ an toàn và trong quyền hạn?}
    F -- Không --> G[Hoãn, thay bằng quan sát an toàn hoặc diễn tập sau]
    F -- Có --> H[Ưu tiên tác động, giá trị thông tin và thời gian]
    G --> H
    H --> I[Chạy phép kiểm tra có giới hạn và owner]
    I --> J{Dữ liệu có đủ tin cậy?}
    J -- Không --> K[Ghi điểm mù, đổi nguồn đo]
    K --> H
    J -- Có --> L[Đưa ra quyết định, giảm thiểu nếu phù hợp]
    L --> M[Đo phục hồi end-to-end và cập nhật ưu tiên]
```

### 4.1. Tránh “chấm điểm khoa học giả”

Một bảng số có thể giúp so sánh nhiều lựa chọn, nhưng điểm số như 8,2/10 thường tạo ấn tượng chính xác mà chưa có dữ liệu. Trong incident, ưu tiên cách xếp hạng định tính minh bạch: **nguy cơ không chấp nhận được** (loại), **trả lời quyết định hiện tại hay không**, **nhanh/chậm**, **giá trị phân biệt cao/thấp**.

Nếu tổ chức có khung điểm riêng, có thể dùng **ma trận quyết định** với quy tắc và trọng số đã nhất trí trước, nhưng phải công bố giả định. Ví dụ, một phép kiểm tra kéo dài 1 phút nhưng chỉ cho biết “CPU cao” có thể kém hữu ích hơn phép kiểm tra 3 phút cho biết “worker không chạy từ sau rollout”; giá trị nằm ở **quyết định được hỗ trợ**, không chỉ tốc độ.

### 4.2. Khi nào làm song song, khi nào làm tuần tự?

**Làm song song** các thao tác quan sát độc lập, giới hạn tải và không làm thay đổi hệ thống, ví dụ:

- Investigator A đo tỷ lệ hoàn thành hành trình và queue lag.
- Investigator B kiểm tra release/config timeline.
- Investigator C xem log worker đã lọc theo thời gian và phiên bản.

**Làm tuần tự có điều phối** với các thay đổi có thể xung đột, ví dụ rollback service, tăng replica, chuyển lưu lượng, bật tắt feature flag, chỉnh policy timeout. Nếu làm cùng lúc, khó biết thay đổi nào có tác dụng và tăng nguy cơ sự cố phụ. Incident Commander cần nhìn thấy thay đổi nào đang thực hiện và điều kiện dừng.

Một đội nhỏ có thể cùng một người làm nhiều vai trò; điều quan trọng là **một nguồn sự thật về quyết định** và tránh thao tác không rõ người sở hữu.

## 5. Phân loại phép kiểm tra theo rủi ro thực tế

| Nhóm kiểm tra | Ví dụ | Điều kiện để phù hợp |
| --- | --- | --- |
| **Quan sát đã có sẵn** | SLI, error budget, latency, consumer lag, traces đã lấy mẫu, log chuẩn | Đầu tiên trong đa số sự cố; xác minh dữ liệu đủ mới và đúng nhãn |
| **Đọc có giới hạn** | Lọc log theo trace ID, xem config diff, kiểm tra một số order mẫu đã ẩn dữ liệu | Giới hạn cửa sổ, kích thước truy vấn, quyền truy cập và dữ liệu nhạy cảm |
| **Synthetic/kiểm tra đầu-cuối đã chuẩn hóa** | Transaction trên sandbox, probe đã được thiết kế không tạo side effect | Chỉ dùng dữ liệu thử, tốc độ giới hạn và kết quả không làm hỏng nghiệp vụ |
| **Thay đổi có thể hoàn tác** | Rollback phiên bản, tắt feature flag, chuyển traffic theo runbook | Có owner, IC phối hợp, guardrails và kế hoạch khôi phục/trở lại |
| **Thay đổi dữ liệu hoặc tạo tải chủ động** | Replay message, sửa order state, load test trên production | Rủi ro cao; cần quy trình phục hồi/diễn tập riêng, đánh giá idempotency và khả năng ảnh hưởng |

Bảng không phải “cấp quyền” mặc định. Độ an toàn phụ thuộc hạ tầng thật, ví dụ một truy vấn nhỏ nhưng thiếu index vẫn có thể quét toàn bộ bảng; hoặc rollback có thể gây lệch schema. Luôn kiểm tra giới hạn của môi trường trước khi áp dụng.

### 5.1. Một số câu hỏi kỹ thuật cụ thể

**Metrics có đủ để hành động?** Nếu metric cho thấy consumer count về 0 ngay sau rollout và order backlog tăng, đó là tín hiệu mạnh để kiểm tra worker health; chưa đủ để quy kết lỗi do rollout.

**Traces có đại diện không?** Tracing thường lấy mẫu. Một trace có lỗi downstream không chứng minh đó là cơ chế cho toàn bộ sự cố. Đối chiếu số lượng tổng thể và các nhóm request.

**Logs có thể bị trễ không?** Có. So thời điểm sự kiện với thời điểm ingest; “chưa thấy log” chỉ thành phản chứng khi đường logging thực sự đủ bao phủ.

**Truy vấn DB có cần thiết?** Chỉ khi câu hỏi nghiệp vụ không thể trả lời từ các nguồn ít tác động hơn. Ưu tiên truy vấn có index, giới hạn row/cửa sổ, replica được phép sử dụng hoặc báo cáo đã chuẩn hóa. Không tự đoán rằng replica luôn nhất quán tức thời.

**Rollback có đồng nghĩa an toàn?** Không luôn. Cần xem tính tương thích schema, hợp đồng message, trạng thái đang xử lý, thay đổi dữ liệu, bộ nhớ đệm, phiên bản client và khả năng rollback từng phần.

## 6. Ca thực hành: API trả thành công nhưng đơn hàng không được xác nhận

> **Toàn bộ số liệu, tên hệ thống và mốc thời gian trong ca này đều giả định**, dùng để minh họa việc ưu tiên phép kiểm tra trong một incident.

### 6.1. Bối cảnh và tác động

Một nền tảng thương mại điện tử có chuỗi xử lý:

```mermaid
flowchart LR
    U[Khách hàng] --> A[POST /orders]
    A --> D[(order-db)]
    A --> Q[[order-events queue]]
    Q --> W[order-worker]
    W --> P[payment-status service]
    W --> D
    W --> N[Notification service]
    N --> U
```

API trả `202 Accepted` sau khi ghi nhận yêu cầu và đưa sự kiện vào queue. **Thành công nghiệp vụ** chỉ được xác nhận khi worker xử lý xong, trạng thái đơn hợp lệ và khách hàng nhận xác nhận phù hợp.

Lúc **14:06**, bộ phận hỗ trợ báo nhiều đơn vẫn ở trạng thái `pending`. Tỷ lệ đơn được hoàn tất trong khung theo dõi 5 phút giảm từ khoảng **99,2% xuống 76%**, trong khi HTTP `202` của `POST /orders` không tăng lỗi. Queue lag tăng nhanh. Một bản phát hành `order-worker` đã bắt đầu lúc **14:00**.

Người điều phối chưa biết sự cố do worker dừng, do downstream chậm hay do producer gửi message tăng. Một số kỹ sư đề xuất phát lại queue, người khác muốn truy vấn toàn bộ cơ sở dữ liệu.

### 6.2. Ưu tiên ban đầu

Nhóm lập bảng trước khi thao tác:

| Thứ tự | Phép kiểm tra | Lý do về tác động – thời gian – an toàn |
| --- | --- | --- |
| **1** | Đối chiếu order completion SLI, enqueue rate, consume rate và queue lag trên dashboard hiện có | Kiểm tra ngay ảnh hưởng người dùng và vị trí nghẽn; nhanh, không chạm dữ liệu |
| **2** | Kiểm tra consumer active, restart/ready và deploy timeline của `order-worker` | Phân biệt worker dừng với backlog do tải; ít rủi ro |
| **3** | Lọc log lỗi worker trong 10 phút gần sự cố, lấy mẫu vài trace/correlation ID | Kiểm chứng cơ chế; giới hạn tải truy vấn và dữ liệu |
| **4** | Kiểm tra cấu hình mới so với bản trước và điều kiện rollback | Chuẩn bị giảm thiểu khi có bằng chứng; chỉ đọc |
| **Hoãn** | Full scan `order-db` để đếm mọi trạng thái | Nặng trên production, có thể không cần để phân biệt nguyên nhân ban đầu |
| **Không thử trực tiếp** | Replay toàn bộ DLQ hoặc sửa trạng thái `pending` hàng loạt | Có nguy cơ xử lý trùng, thu tiền lặp và làm tải xấu đi |

Không có phép kiểm tra nào được mặc định “chắc chắn chỉ mất 2 phút”. Người điều phối đánh giá lại theo nguồn telemetry sẵn có và lưu lượng thực.

### 6.3. Kết quả và lần xếp hạng thứ hai

**14:09:** Dashboard cho thấy enqueue rate vẫn gần **200 message/phút**, consume rate giảm xuống gần **0**, consumer active từ **4 xuống 0**. Điều này làm giả thuyết “producer tăng lưu lượng” yếu đi và hướng điều tra sang consumer.

**14:11:** Trạng thái deployment cho thấy các pod worker mới liên tục không đạt readiness. Log có cấu trúc của worker ghi lỗi khởi tạo vì thiếu biến cấu hình `PAYMENT_STATUS_ENDPOINT` trong phiên bản mới. Bản cấu hình trước có giá trị tương ứng; phạm vi thay đổi khớp với thời điểm consumer ngừng hoạt động. Giả thuyết “worker không chạy sau rollout” được ủng hộ mạnh, nhưng vẫn cần kiểm tra rằng thiếu cấu hình chính là cơ chế khiến process không ready.

**14:12:** Vì số đơn pending tăng, Incident Commander chọn một biện pháp **rollback worker về phiên bản/cấu hình đã biết tương thích**, theo quy trình đã kiểm chứng. Người vận hành kiểm tra schema/message compatibility và thông số triển khai trước khi thực hiện. Nhóm khác tiếp tục đo tác động người dùng; việc đọc traces chuyên sâu không còn ở đầu danh sách, vì đã có quyết định giảm thiểu rõ ràng.

**14:19:** Consumer active trở lại, consume rate tăng và queue lag bắt đầu giảm; tỷ lệ hoàn tất đơn cũng cải thiện. Tuy nhiên, còn những đơn `pending` và có khả năng message đang retry. Đội **chưa tuyên bố phục hồi hoàn toàn**.

**14:30:** Sau một khoảng theo dõi phù hợp với lưu lượng, backlog được xử lý có kiểm soát. Đội đối soát trạng thái đơn và lịch sử xử lý, kiểm tra idempotency, các giao dịch chưa rõ kết quả và khách hàng chưa nhận xác nhận. Chỉ sau khi kết quả nghiệp vụ ổn định và các trường hợp tồn được xử lý theo runbook, đội mới xác nhận mức độ khôi phục.

### 6.4. Vì sao thứ tự này hiệu quả?

Các phép kiểm tra đầu tiên trả lời **có cần hành động ngay không**, **chuỗi xử lý dừng ở đâu**, và **cơ chế nào được ủng hộ**, trong khi không làm xấu thêm backlog. Truy vấn DB rộng hoặc replay toàn bộ queue không giúp quyết định rollback nhanh bằng consumer metrics và lỗi khởi tạo, lại có rủi ro lớn hơn.

Bằng chứng trước/sau rollback hỗ trợ kết luận rằng thiếu cấu hình là **yếu tố trực tiếp làm worker không ready** trong ví dụ. Phần điều tra sâu sau incident vẫn cần trả lời: tại sao pipeline không phát hiện cấu hình thiếu, vì sao không có cảnh báo consumer count/queue lag sớm hơn, và liệu runbook có hướng dẫn kiểm tra compatibility trước rollback hay không.

## 7. Mẫu đánh giá phép kiểm tra trên thực tế

Ghi ngắn cho mỗi candidate, đủ để người trực khác hiểu tại sao nên thực hiện:

```yaml
# Ví dụ bản ghi trong sổ incident; không phải cấu hình production
test_id: T-03
question: "Consumer dừng do rollout hay bị chậm vì downstream?"
hypotheses: ["worker không ready", "downstream chậm"]
predicted_signal: >
  Nếu worker không ready, active consumers giảm,
  restart/readiness lỗi và logs có startup errors.
source: "Dashboard worker health + log đã lọc theo service/time"
impact_relevance: "Cao: liên quan trực tiếp đến order completion"
time_to_decision: "Khoảng vài phút nếu telemetry sẵn có"
production_risk: "Thấp, truy vấn quan sát có giới hạn"
safety_conditions:
  - "Không bật debug logging toàn bộ"
  - "Lọc thời gian, số mẫu và che dữ liệu nhạy cảm"
stop_condition: "Đủ bằng chứng phân biệt hoặc nguồn dữ liệu không đáng tin"
owner: "Investigator A"
next_decision: "Xem điều kiện rollback nếu worker không ready"
```

Mẫu có thể rút gọn trong incident gấp. Điều cốt lõi là mỗi phép kiểm tra có một **câu hỏi quyết định**, **dự đoán**, **rủi ro được nhận biết**, **điểm dừng** và **người chịu trách nhiệm**.

### 7.1. Ví dụ truy vấn đọc metrics có mục tiêu

Giả sử metric Prometheus có tên và nhãn như bên dưới. Đây là **truy vấn minh họa**, cần điều chỉnh theo loại metric, instrumentation, đơn vị và nhãn của hệ thống thật:

```promql
# Rate message được producer đưa vào queue trong 5 phút
sum(rate(queue_messages_published_total{
  queue="order-events"
}[5m]))
```

```promql
# Rate message consumer xử lý thành công
sum(rate(queue_messages_processed_total{
  queue="order-events", result="success"
}[5m]))
```

```promql
# Số message chờ xử lý (giả định gauge có sẵn)
sum(queue_messages_ready{
  queue="order-events"
})
```

Đừng dùng phép trừ published rate và successful processed rate như phép đo tuyệt đối số message đang tồn nếu hệ thống còn retry, requeue, dead-letter, message trùng, batch hoặc số liệu bị trễ. Cần hiểu ngữ nghĩa của broker và định nghĩa metric; ở một số hệ thống, message `in-flight` không nằm trong `ready` nhưng vẫn đang chờ hoàn thành.

Nếu dashboard metrics bị gián đoạn, có thể dùng log/telemetry của broker và worker với phạm vi truy vấn nhỏ. Nếu cả hai thiếu, ghi “chưa biết” và cập nhật mức tin cậy thay vì khẳng định consumer đã ngừng chỉ vì không thấy metric.

## 8. Ưu tiên trong Incident Command và truyền thông

Trong sự cố nghiêm trọng, có thể phân vai:

| Vai trò | Trách nhiệm về thứ tự kiểm tra |
| --- | --- |
| **Incident Commander (IC)** | Giữ ưu tiên theo tác động người dùng, phân công người, quyết định hướng giảm thiểu, tránh thay đổi xung đột. |
| **Investigator** | Đề xuất giả thuyết, lựa chọn phép kiểm tra có giá trị phân biệt, báo mức chắc chắn và dữ kiện thiếu. |
| **Operations/Remediation lead** | Xem rủi ro, quyền hạn, compatibility, thực thi thay đổi theo runbook, giám sát guardrails và đường rollback. |
| **Communications lead** | Thông báo tác động, hành động, điều đã biết/chưa biết, cập nhật định kỳ mà không phóng đại nguyên nhân. |
| **Scribe** | Lưu timeline, phép đo, quyết định chọn/hoãn phép kiểm tra, thời điểm thay đổi và kết quả trước/sau. |

Khi ít người, một cá nhân có thể kiêm vai trò. Vẫn cần chỉ rõ **ai được thay đổi production** và **ai quyết định khi phép kiểm tra hoặc biện pháp giảm thiểu phải dừng**.

Ví dụ thông báo lúc đang phân loại:

> **14:10 – Đang điều tra và giảm thiểu:** Người dùng có thể nhận xác nhận đơn chậm từ khoảng 14:06, dù API tạo đơn vẫn phản hồi. Dữ liệu cho thấy tốc độ xử lý hàng đợi giảm rõ rệt; đội đang kiểm tra trạng thái consumer và các thay đổi triển khai gần đây. Chưa có kết luận nguyên nhân gốc. Đội ưu tiên khôi phục luồng xử lý đơn an toàn và sẽ tiếp tục cập nhật tình trạng giao dịch đang chờ.

Ví dụ sau giảm thiểu:

> **14:21 – Đang xác nhận khôi phục:** Consumer đã hoạt động trở lại sau biện pháp rollback, backlog bắt đầu giảm và tỷ lệ hoàn tất đơn cải thiện. Một số giao dịch còn chờ đối soát; đội tiếp tục theo dõi trạng thái cuối và đảm bảo không xử lý trùng trước khi công bố phục hồi hoàn toàn.

Mục tiêu truyền thông là để các bên hiểu **ảnh hưởng**, **việc đang làm**, **mức độ chắc chắn** và **bước xác nhận tiếp theo**. Không công bố “đã sửa xong” chỉ vì health check xanh nếu người dùng vẫn chưa hoàn thành hành trình.

## 9. Điều gì khiến thứ tự ưu tiên phải thay đổi?

Thứ tự kiểm tra cần được làm mới khi xuất hiện một trong các tín hiệu:

- **Tác động đổi mức:** tỷ lệ lỗi tăng nhanh, thêm nhóm khách hàng bị ảnh hưởng, xuất hiện khả năng thất thoát dữ liệu hoặc sai lệch giao dịch.
- **Thời gian kéo dài:** phép thử chờ quá lâu, không đủ mẫu, metric pipeline trễ hoặc một hướng có lợi ích quyết định thấp.
- **Rủi ro thay đổi:** hệ thống gần mức bão hòa; một truy vấn trước đó an toàn giờ có thể tạo tải không chấp nhận được.
- **Có biện pháp giảm thiểu tốt hơn:** một rollback/traffic switch đã được chuẩn hóa có thể giảm tác động nhanh hơn tiếp tục điều tra toàn diện.
- **Bằng chứng trái dự đoán:** một giả thuyết yếu đi và hướng mới có độ phân biệt cao hơn.
- **Đã khôi phục phần lớn:** chuyển trọng tâm sang backlog, trạng thái giao dịch, tính nhất quán và phân tích sâu sau sự cố.

Với mỗi lần đổi ưu tiên, lưu lý do và người ra quyết định. Điều này vừa giảm nhầm lẫn trên bridge call, vừa giúp postmortem sau đó xem đội đã có thông tin gì ở từng thời điểm.

### 9.1. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chọn phép thử theo công cụ quen tay | Bỏ qua dữ liệu tác động trực tiếp, mất thời gian vào vùng không liên quan | Bắt đầu với hành trình người dùng và câu hỏi cần quyết định |
| Ưu tiên phép thử nhanh nhất | Có kết quả sớm nhưng không đổi hành động | Xem giá trị phân biệt và thời gian đến quyết định |
| Xem thử nghiệm chủ động là bằng chứng tốt hơn | Gây thêm lỗi và biến nhiều điều kiện cùng lúc | Ưu tiên metrics, traces, logs và config diff trước |
| Tin rằng “read-only” luôn vô hại | Tăng tải DB/observability, lộ dữ liệu | Giới hạn truy vấn, phân quyền và xem tác dụng phụ |
| Chạy nhiều thay đổi sản xuất cùng lúc | Khó quy kết tác dụng, tăng rủi ro chồng chéo | Phối hợp qua IC, một thay đổi có owner và timeline rõ |
| Chọn một trace để đại diện toàn bộ incident | Sai lệch do sampling, route và vùng | Đối chiếu metric và đủ nhóm request |
| Tập trung tìm root cause khi ảnh hưởng đang tăng | Phục hồi chậm dù có biện pháp đã biết an toàn | Giảm thiểu song song với điều tra theo severity |
| Xem dashboard xanh là đã phục hồi | Bỏ sót backlog, giao dịch đang treo và lỗi nghiệp vụ | Đo SLI đầu-cuối, đối soát dữ liệu và theo dõi ổn định |

## 10. Checklist trực on-call

Trước khi thực hiện một phép kiểm tra hoặc biện pháp giảm thiểu:

- [ ] Đã mô tả **hành trình người dùng bị ảnh hưởng**, phạm vi, thời điểm và severity theo quy trình của tổ chức.
- [ ] Đã nêu rõ **quyết định nào phụ thuộc kết quả** phép kiểm tra.
- [ ] Đã viết giả thuyết, dự đoán và bằng chứng có thể ủng hộ hoặc làm yếu giả thuyết.
- [ ] Đã xem phép kiểm tra giúp phân biệt những giả thuyết nào, hay chỉ cung cấp thêm dữ liệu không hành động được.
- [ ] Đã ước tính thời gian đến **quyết định**, bao gồm chuẩn bị, telemetry lag và đánh giá kết quả.
- [ ] Đã rà rủi ro về tải, dữ liệu, blast radius, privacy, quyền hạn và khả năng rollback; **không vượt cổng an toàn**.
- [ ] Đã chọn phép kiểm tra có phạm vi hẹp nhất đủ trả lời câu hỏi; có owner và điều kiện dừng.
- [ ] Các phép quan sát độc lập được phân công song song khi phù hợp; các thay đổi production được điều phối.
- [ ] Đã cập nhật bảng bằng chứng và thứ tự ưu tiên khi tác động, thời gian hoặc độ chắc chắn thay đổi.
- [ ] Sau giảm thiểu, đã xác nhận **kết quả nghiệp vụ đầu-cuối**, backlog, giao dịch tồn và độ ổn định trong khoảng quan sát phù hợp.
- [ ] Đã ghi timeline, phép kiểm tra bị hoãn, nguyên nhân hoãn, giới hạn telemetry và cải tiến cần đưa vào runbook/postmortem.

## 11. Bài tập thực hành và gợi ý

**Bài 1 – Chọn phép kiểm tra đầu tiên.** Một API báo lỗi 2% nhưng khách hàng không thể hoàn tất thanh toán trên mobile. Bạn có 5 phút để xác định phạm vi. Chọn giữa: đọc CPU toàn cluster, xem funnel thanh toán theo mobile/web và HTTP/transaction state, hoặc stress test payment gateway.

**Gợi ý:** Ưu tiên funnel và trạng thái giao dịch để định vị tác động đầu-cuối; so mobile/web để giới hạn phạm vi. Stress test có rủi ro cao khi chưa biết tình hình, CPU cluster tổng hợp ít phân biệt lỗi nghiệp vụ.

**Bài 2 – Phép kiểm tra nhanh nhưng không hữu ích.** Một truy vấn có thể trả về 10.000 log trong 30 giây, còn một dashboard mất 3 phút để phân biệt queue consumer dừng và downstream chậm. Chọn gì?

**Gợi ý:** Nếu dashboard có dữ liệu đủ tin cậy và giúp đổi quyết định, nó có thể có giá trị cao hơn. Truy vấn log rộng dễ tạo nhiễu và tải; giới hạn truy vấn vào thời gian, service, error type và correlation ID khi cần.

**Bài 3 – An toàn là cổng bắt buộc.** Để xác định retry có gây backlog hay không, một người đề xuất replay toàn bộ message từ DLQ trên production. Có nên làm ngay?

**Gợi ý:** Không. Replay có thể tạo side effect trùng và đẩy tải lên hệ thống đang suy giảm. Đầu tiên kiểm tra attempts, enqueue/consume rate, log retry và idempotency. Chỉ replay phục hồi theo runbook có giới hạn, quan sát, quyền hạn và điều kiện dừng, nếu thật sự cần thiết.

**Bài 4 – Ưu tiên sau rollback.** Sau rollback worker, consume rate tăng nhưng hàng nghìn đơn vẫn `pending`. Nên tiếp tục điều tra config diff sâu hay xác nhận trạng thái đơn?

**Gợi ý:** Với mục tiêu phục hồi, trước hết theo dõi backlog drain và hoàn thành trạng thái nghiệp vụ, đối soát giao dịch chưa chắc chắn. Phân tích chi tiết tại sao config bị thiếu có thể triển khai sau khi người dùng được bảo vệ; ghi rõ cả hai luồng công việc.

**Bài 5 – Thay đổi mức độ tác động.** Ban đầu chỉ 0,2% request lỗi; trong khi đang đọc log, có bằng chứng mất dữ liệu ở một nhóm khách hàng. Điều gì phải đổi?

**Gợi ý:** Báo IC, đánh giá lại severity và đặt mục tiêu bảo toàn dữ liệu lên trước. Tạm dừng các phép thử có nguy cơ ghi thêm, cô lập theo runbook nếu phù hợp, thu thập bằng chứng thiết yếu và mở hướng khôi phục theo chính sách hiện hành.

---

**Ghi nhớ:** Khi chẩn đoán hệ thống, hãy chọn phép kiểm tra theo **tác động mà nó giúp xử lý**, **thời gian để ra quyết định** và **độ an toàn đối với dịch vụ đang suy giảm**. Loại các thao tác vượt rủi ro cho phép, ưu tiên thông tin phân biệt được giả thuyết, điều phối thay đổi qua Incident Command và liên tục cập nhật ưu tiên theo tình trạng người dùng. Chỉ xác nhận khôi phục khi kết quả nghiệp vụ đã ổn định; giữ lại bằng chứng và quyết định để cải tiến runbook, postmortem không đổ lỗi và diễn tập ứng phó.

