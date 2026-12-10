# Fault, error và failure trong chuỗi phát sinh sự cố

*Chương: Mô hình lỗi*

Trong mô-đun `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, kiểm thử độ tin cậy đánh giá cách dịch vụ duy trì chất lượng khi gặp tải cao, lỗi dependency, gián đoạn hạ tầng hoặc sự cố dữ liệu. Nhóm cần biết cách mô hình hóa tình huống lỗi, chủ động tạo điều kiện kiểm thử, quan sát failover và xác minh phục hồi theo RTO/RPO. Để thiết kế các bài kiểm thử đó, trước hết cần phân biệt ba khái niệm nền tảng: **fault**, **error** và **failure**.

Ba khái niệm này mô tả các điểm khác nhau trong một chuỗi nhân quả. Fault là nguyên nhân có khả năng làm hệ thống sai lệch; error là trạng thái nội bộ không còn đúng; failure là hành vi dịch vụ quan sát được đã lệch khỏi đặc tả. Phân biệt đúng giúp nhóm tìm nguyên nhân, xác định ranh giới ảnh hưởng và chọn bằng chứng phù hợp khi đánh giá độ tin cậy.

## 1. Phân biệt fault, error và failure

### 1.1. Fault — nguyên nhân gây sai lệch

**Fault** là khiếm khuyết hoặc điều kiện bất thường có khả năng làm một thành phần hoạt động sai. Fault có thể xuất phát từ thiết kế, mã nguồn, cấu hình, phần cứng, môi trường, dependency hoặc thao tác vận hành.

Ví dụ:

- Một nhánh code xử lý sai trường hợp dữ liệu rỗng.
- Cấu hình timeout của client lớn hơn thời hạn request mà gateway cho phép.
- Một ổ đĩa bắt đầu phát sinh lỗi đọc/ghi.
- Database bị giới hạn connection thấp hơn nhu cầu thực tế.
- Đồng hồ giữa hai node lệch nhau khiến kiểm tra thời hạn token không nhất quán.
- Một thay đổi cấu hình định tuyến gửi traffic đến endpoint cũ.

Fault có thể tồn tại nhưng chưa gây ảnh hưởng. Một nhánh code lỗi chỉ được gọi khi dữ liệu có hình dạng đặc biệt là fault tiềm ẩn. Một replica có cấu hình sai nhưng chưa được chọn làm leader cũng có thể chưa tạo ra biểu hiện quan sát được.

Trong phân tích sự cố, fault thường là đối tượng cần tìm khi truy nguyên nguyên nhân. Tuy nhiên, một incident có thể có nhiều fault cùng góp phần: ví dụ một dependency chậm kết hợp với retry không giới hạn và connection pool nhỏ.

### 1.2. Error — trạng thái nội bộ sai

**Error** là trạng thái của hệ thống hoặc một phần hệ thống đã lệch khỏi trạng thái đúng mà đặc tả yêu cầu. Error có thể được tạo ra khi fault được kích hoạt và tác động đến quá trình xử lý.

Ví dụ:

- Bộ đếm tồn kho trong bộ nhớ khác với giá trị đã lưu trong database.
- Replica đọc dữ liệu cũ hơn mức nhất quán mà ứng dụng yêu cầu.
- Message đã được xử lý nhưng offset chưa được commit, khiến consumer có thể xử lý lại.
- Một request vẫn giữ connection sau khi deadline đã hết.
- Cache lưu một trạng thái đơn hàng không còn đúng.
- Hàng đợi tích tụ khiến tuổi message vượt quá giới hạn nghiệp vụ.

Error có thể chỉ tồn tại bên trong một thành phần và chưa làm người dùng nhận kết quả sai. Ví dụ, replica bị trễ nhưng request tiếp theo được định tuyến đến primary nên người dùng vẫn nhận dữ liệu mới nhất. Trong trường hợp này, error đã xuất hiện nhưng được cơ chế dự phòng hoặc điều phối che chắn trước khi trở thành failure ở ranh giới dịch vụ.

### 1.3. Failure — dịch vụ cung cấp hành vi sai

**Failure** là sự kiện mà dịch vụ cung cấp cho bên sử dụng một hành vi khác với hành vi được đặc tả. Ranh giới đánh giá có thể là API, message contract, giao dịch nghiệp vụ hoặc trải nghiệm người dùng.

Ví dụ:

- API trả timeout hoặc lỗi máy chủ trong khi hợp đồng yêu cầu xử lý thành công.
- Hệ thống xác nhận thanh toán nhưng giao dịch không được ghi bền vững.
- Một đơn hàng được tạo hai lần dù client chỉ gửi một yêu cầu hợp lệ.
- Kết quả tìm kiếm trả về dữ liệu cũ vượt quá giới hạn nhất quán đã cam kết.
- Dịch vụ phản hồi sau deadline khiến kết quả không còn hữu ích.
- Hệ thống không tiếp tục phục vụ khi một node gặp sự cố, dù yêu cầu có cam kết failover.

Failure được xác định dựa trên đặc tả dịch vụ và điều người dùng phụ thuộc. HTTP 200 không tự động có nghĩa là không có failure. Nếu response báo thành công nhưng trạng thái nghiệp vụ chưa được lưu, dịch vụ vẫn có thể đã thất bại.

### 1.4. Chuỗi fault → error → failure

Một chuỗi điển hình có thể mô tả như sau:

~~~mermaid
flowchart TD
    A["Fault: cấu hình pool quá nhỏ"] --> B["Error: request chờ connection"]
    B --> C{"Có được phát hiện và kiểm soát?"}
    C -->|Có| D["Giới hạn tải / chuyển hướng / phục hồi"]
    D --> E["Failure được ngăn chặn hoặc giảm phạm vi"]
    C -->|Không| F["Queue tăng, request hết deadline"]
    F --> G["Failure: API timeout"]
    G --> H["Người dùng không hoàn thành giao dịch"]
~~~

Chuỗi này là mô hình giải thích, không phải quy luật bắt buộc trong mọi tình huống:

- Fault có thể không được kích hoạt nên chưa tạo error.
- Error có thể được phát hiện và sửa trước khi chạm ranh giới dịch vụ.
- Error có thể được cơ chế dự phòng che chắn, vì vậy người dùng chưa thấy failure.
- Failure có thể xuất hiện từ một chuỗi nhiều fault và error cùng tác động.
- Một failure quan sát được không đủ để kết luận ngay fault gốc nằm ở đâu.

Do đó, khi kiểm thử độ tin cậy, cần ghi nhận riêng điều kiện được tạo ra, trạng thái nội bộ thay đổi và hành vi dịch vụ bên ngoài.

## 2. Vì sao ba khái niệm này quan trọng trong phân tích sự cố?

Nếu nhóm chỉ nhìn failure, chẳng hạn tỷ lệ HTTP 5xx tăng, họ biết người dùng đang bị ảnh hưởng nhưng chưa hiểu nguyên nhân. Nếu chỉ nhìn fault, chẳng hạn một node có cấu hình khác, họ chưa biết fault đó đã tạo ra trạng thái sai hay ảnh hưởng dịch vụ chưa.

Phân biệt ba lớp giúp đặt câu hỏi đúng:

| Lớp | Câu hỏi cần trả lời | Ví dụ bằng chứng |
|---|---|---|
| Fault | Điều kiện hoặc khiếm khuyết nào có thể gây sai lệch? | Thay đổi cấu hình, lỗi phần cứng, dependency timeout, commit code |
| Error | Trạng thái nội bộ nào đã trở nên sai? | Queue lag, replica lag, dữ liệu không khớp, pool cạn |
| Failure | Hành vi nào của dịch vụ đã vi phạm hợp đồng? | Request lỗi, kết quả sai, giao dịch mất/trùng, response quá hạn |

### 2.1. Phân biệt failure với incident

**Failure** mô tả hành vi dịch vụ bị sai. **Incident** là sự kiện vận hành cần được phát hiện, điều phối và xử lý theo quy trình của tổ chức. Hai khái niệm có liên quan nhưng không đồng nghĩa.

- Một failure đơn lẻ có thể được tự động retry và không cần mở incident nếu không vượt ngưỡng tác động đã định.
- Nhiều failure nhỏ có thể tích lũy thành incident khi SLO hoặc error budget bị ảnh hưởng đáng kể.
- Một incident có thể gồm nhiều failure ở nhiều dịch vụ, cùng một fault gốc hoặc nhiều nguyên nhân kết hợp.
- Một sự cố bảo mật hoặc nguy cơ mất dữ liệu có thể cần xử lý như incident ngay cả khi failure chưa được người dùng quan sát.

Khi lập timeline, hãy ghi thời điểm fault được tạo hoặc bắt đầu, thời điểm error xuất hiện, thời điểm failure đầu tiên được quan sát, thời điểm phát hiện incident, thời điểm giảm tác động và thời điểm phục hồi. Các mốc này giúp đo thời gian phát hiện, thời gian phản ứng và thời gian phục hồi một cách nhất quán.

### 2.2. Failure theo đặc tả và theo góc nhìn người dùng

Một hệ thống có thể hoạt động đúng ở cấp thành phần nhưng vẫn thất bại ở cấp nghiệp vụ. Ví dụ, message broker nhận và lưu message thành công, nhưng consumer xử lý chậm đến mức đơn hàng không được xác nhận trong thời hạn người dùng chấp nhận.

Ngược lại, một thành phần có error nội bộ nhưng dịch vụ vẫn giữ đúng hợp đồng nhờ replication hoặc fallback. Điều đó không có nghĩa có thể bỏ qua error; error có thể tích lũy và trở thành failure nếu cơ chế dự phòng cạn hoặc điều kiện tải thay đổi.

Đặc tả cần nêu rõ:

- Kết quả nghiệp vụ được xem là thành công.
- Thời hạn phản hồi hoặc thời hạn hoàn thành xử lý bất đồng bộ.
- Mức nhất quán dữ liệu mà người dùng được cam kết.
- Hành vi khi dependency không sẵn sàng.
- Mức suy giảm dịch vụ được chấp nhận.
- Điều kiện phục hồi và bằng chứng xác nhận dữ liệu đúng.

## 3. Phân loại fault để xây dựng mô hình kiểm thử

Mô hình lỗi là tập hợp giả định có chủ đích về loại fault có thể xảy ra, nơi phát sinh, cách kích hoạt và cách chúng lan truyền. Phân loại giúp nhóm chọn tình huống kiểm thử có độ bao phủ rõ ràng thay vì tạo lỗi ngẫu nhiên mà không biết đang xác minh điều gì.

### 3.1. Theo nguồn gốc

| Nhóm fault | Ví dụ | Hướng kiểm thử |
|---|---|---|
| Thiết kế hoặc logic | Điều kiện biên sai, thuật toán xử lý sai, race condition | Dữ liệu biên, concurrency, kiểm thử bất biến |
| Cấu hình | Timeout, quota, pool size, route hoặc feature flag sai | Kiểm tra cấu hình và thay đổi có kiểm soát |
| Phần cứng/hạ tầng | Node dừng, disk lỗi, network mất gói | Mô phỏng node failure, storage hoặc network fault |
| Dependency | Database chậm, API ngoài trả lỗi, broker mất kết nối | Fault injection tại ranh giới phụ thuộc |
| Tài nguyên/quá tải | CPU, bộ nhớ, file descriptor hoặc connection cạn | Load/stress test và kiểm tra saturation |
| Dữ liệu | Bản ghi thiếu, sai schema, dữ liệu trùng hoặc hỏng | Đối soát, kiểm tra schema và phục hồi |
| Thời gian/đồng bộ | Clock skew, lease hết hạn, scheduler chạy trễ | Mô phỏng lệch thời gian và tác vụ định kỳ |
| Con người/quy trình | Triển khai nhầm, thao tác vận hành sai, rollback thiếu bước | Diễn tập runbook và kiểm soát thay đổi |

Một fault có thể thuộc nhiều nhóm. Ví dụ, cấu hình retry sai là fault cấu hình nhưng có thể kích hoạt quá tải tài nguyên, làm connection pool cạn và gây failure ở API.

### 3.2. Theo thời gian tồn tại

- **Permanent fault:** tồn tại liên tục cho đến khi được sửa hoặc thay thế. Ví dụ một cấu hình sai được giữ nguyên sau mỗi lần restart.
- **Transient fault:** xuất hiện trong một khoảng ngắn rồi biến mất. Ví dụ network packet loss trong một đợt gián đoạn.
- **Intermittent fault:** xuất hiện và biến mất lặp lại, khó tái hiện. Ví dụ một node chỉ timeout khi nhiệt độ hoặc tải đạt một điều kiện nhất định.

Phân loại này ảnh hưởng đến cách chạy thử. Fault transient cần quan sát đủ tần suất và thời điểm. Fault intermittent cần ghi lại seed, điều kiện kích hoạt, node và dấu thời gian để có thể tái lập. Fault permanent cần kiểm tra cả khả năng phát hiện lẫn cách khôi phục sau khi sửa.

### 3.3. Theo kiểu hành vi

Một số kiểu fault thường dùng khi mô hình hóa hệ thống phân tán:

- **Omission:** một thành phần không gửi, không nhận hoặc không xử lý thông điệp như yêu cầu.
- **Timing:** phản hồi quá sớm, quá muộn hoặc không đáp ứng deadline.
- **Value:** phản hồi có giá trị sai, thiếu trường hoặc không đúng schema.
- **Commission:** thành phần thực hiện hành động không được yêu cầu, chẳng hạn gửi message trùng hoặc phát sinh thao tác ngoài dự kiến.
- **Byzantine/arbitrary:** thành phần có hành vi tùy ý, có thể gửi các kết quả mâu thuẫn cho các bên khác nhau. Đây là mô hình mạnh, thường liên quan đến hệ thống cần chịu lỗi Byzantine; không nên mặc định mọi ứng dụng thông thường phải kiểm thử đầy đủ loại fault này.

Các kiểu trên mô tả hành vi có thể quan sát ở ranh giới giao tiếp. Một lỗi thực tế có thể kết hợp nhiều kiểu, chẳng hạn một dependency vừa trả phản hồi sai vừa phản hồi chậm.

### 3.4. Theo phạm vi ảnh hưởng

- **Component fault:** chỉ một tiến trình, container, node hoặc thành phần gặp lỗi.
- **Zone/region fault:** một vùng triển khai hoặc nhóm hạ tầng bị ảnh hưởng.
- **Shared dependency fault:** nhiều dịch vụ cùng phụ thuộc vào một thành phần gặp sự cố.
- **Common-cause fault:** một nguyên nhân chung làm hỏng nhiều bản sao tưởng như độc lập, ví dụ cùng một cấu hình sai được triển khai đồng loạt.
- **Cascading fault:** lỗi ban đầu lan truyền qua các dependency và làm nhiều thành phần lần lượt suy giảm.

Không nên giả định nhiều replica luôn bảo đảm sẵn sàng cao. Nếu tất cả replica cùng dùng một database, một DNS resolver hoặc một cấu hình lỗi, một fault chung có thể làm mất tác dụng của replication.

## 4. Phân loại failure theo biểu hiện của dịch vụ

Failure nên được phân loại theo hành vi quan sát được, vì cùng một fault có thể tạo ra các biểu hiện khác nhau tùy cơ chế xử lý.

| Failure mode | Biểu hiện | Ví dụ |
|---|---|---|
| Crash failure | Thành phần dừng hoạt động hoặc không còn phản hồi | Process thoát, node mất kết nối |
| Omission failure | Không thực hiện hoặc không gửi kết quả cần thiết | Message không được consumer xử lý |
| Timing failure | Kết quả đến quá muộn hoặc deadline bị vi phạm | API trả lời sau thời hạn nghiệp vụ |
| Response/value failure | Có phản hồi nhưng giá trị hoặc trạng thái sai | API báo thanh toán thành công khi giao dịch chưa ghi |
| State consistency failure | Các bản sao hoặc thành phần nhìn thấy trạng thái không nhất quán | Replica trả dữ liệu cũ ngoài mức cho phép |
| Partial failure | Một phần hệ thống lỗi trong khi phần khác vẫn hoạt động | Chức năng đọc còn dùng được nhưng chức năng ghi không hoạt động |
| Recovery failure | Hệ thống không trở về trạng thái phục vụ đúng sau khi lỗi đã được loại bỏ | Queue không xả, replica không bắt kịp, dữ liệu còn sai |

**Crash failure** thường dễ nhận biết qua health check hoặc trạng thái tiến trình. **Timing failure** khó phát hiện hơn nếu chỉ kiểm tra mã phản hồi, vì request cuối cùng vẫn có thể trả 200 nhưng đã quá muộn. **Response failure** cần xác minh nội dung và hậu quả nghiệp vụ. **Partial failure** đòi hỏi phân đoạn theo chức năng hoặc dependency để không bị che khuất trong chỉ số tổng hợp.

Trong hệ thống phân tán, failure có thể không rõ ràng. Một node im lặng có thể đã chết, bị phân vùng mạng hoặc chỉ đang quá tải. Hệ thống khác thường phải suy luận từ timeout và heartbeat. Vì vậy, mô hình kiểm thử cần tính đến sự không chắc chắn trong phát hiện lỗi, thời gian phát hiện và nguy cơ hai node cùng tin rằng mình là leader.

## 5. Cách fault lan truyền thành failure

Fault ban đầu thường không trực tiếp làm toàn bộ dịch vụ dừng. Failure lớn có thể xuất hiện qua chuỗi khuếch đại:

1. Dependency phản hồi chậm hơn bình thường.
2. Request giữ connection và thread lâu hơn.
3. Pool dần cạn, request mới phải chờ.
4. Client timeout và retry làm số request tăng thêm.
5. Queue và tài nguyên tiếp tục tăng, ảnh hưởng cả luồng không liên quan.
6. API trả lỗi hoặc phản hồi trễ, tạo failure quan sát được.
7. Nếu thao tác ghi không idempotent, retry có thể tạo dữ liệu trùng.
8. Sau khi dependency phục hồi, backlog vẫn có thể tiếp tục gây quá tải.

~~~mermaid
flowchart TD
    A["Fault: dependency tăng latency"] --> B["Error: request chờ lâu, pool bị chiếm"]
    B --> C["Timeout và retry"]
    C --> D["Tăng lưu lượng và queue"]
    D --> E["Saturation ở service chính"]
    E --> F["Failure: lỗi hoặc response quá hạn"]
    F --> G["Ảnh hưởng giao dịch và SLO"]
    D --> H["Backlog còn tồn sau khi dependency hồi phục"]
    H --> I["Recovery kéo dài"]
~~~

Chuỗi trên cho thấy vì sao cần quan sát cả dependency lẫn dịch vụ chính. Nếu chỉ xem lỗi ở API, nhóm có thể bỏ qua nguyên nhân là latency của database. Nếu chỉ xem database, nhóm có thể bỏ qua retry storm ở client đang làm sự cố nghiêm trọng hơn.

### 5.1. Các cơ chế hạn chế lan truyền

| Cơ chế | Vai trò | Điều cần kiểm chứng |
|---|---|---|
| Deadline và timeout | Giới hạn thời gian chờ của request | Timeout có nhất quán giữa gateway, service và dependency không? |
| Bounded retry | Giới hạn số lần thử lại và khoảng chờ | Retry có làm tăng tải quá mức hoặc nhân đôi thao tác không? |
| Idempotency | Cho phép lặp lại thao tác mà không tạo tác dụng phụ trùng | Cùng một idempotency key có tạo đúng một kết quả không? |
| Circuit breaker | Tạm ngừng gọi dependency đang lỗi | Breaker có mở đúng điều kiện và phục hồi có kiểm soát không? |
| Bulkhead | Cô lập pool hoặc tài nguyên giữa các luồng | Một dependency lỗi có làm cạn tài nguyên của luồng khác không? |
| Queue và backpressure | Điều tiết tốc độ tiếp nhận/xử lý | Queue có giới hạn, có từ chối hoặc làm chậm khi đầy không? |
| Fallback/degraded mode | Cung cấp chức năng thay thế hoặc mức dịch vụ giảm | Dữ liệu fallback có được đánh dấu rõ và không gây hiểu nhầm không? |
| Replication/failover | Duy trì phục vụ khi một bản sao hoặc vùng lỗi | Chuyển đổi có tránh split-brain và mất dữ liệu vượt RPO không? |

Các cơ chế này không xóa fault. Chúng giới hạn khả năng fault biến thành error lan rộng hoặc failure mà người dùng nhìn thấy. Cơ chế dự phòng cũng có thể tạo thêm fault mới nếu cấu hình sai, vì vậy cần kiểm thử cả đường phục hồi và trạng thái sau khi chuyển đổi.

## 6. Ví dụ phân tích từ fault đến failure

### Ví dụ 1: Database chậm làm API tạo đơn hàng timeout

**Bối cảnh:** API tạo đơn hàng ghi dữ liệu vào database chính. Khi database tăng latency, request giữ connection lâu hơn. Client tự retry khi không nhận phản hồi kịp thời.

| Lớp | Diễn biến |
|---|---|
| Fault | Database bị chậm do truy vấn nặng hoặc tài nguyên I/O bão hòa |
| Error | Connection bị giữ lâu, pool gần cạn, request tồn đọng |
| Failure | API timeout; một số client không biết giao dịch đã commit hay chưa |
| Rủi ro thứ cấp | Retry có thể tạo đơn trùng nếu thao tác thiếu idempotency |
| Bằng chứng | DB latency, pool utilization, request trace, timeout rate, đối soát đơn hàng |

**Cách kiểm thử:** trong môi trường thử nghiệm, tăng latency database theo mức và thời lượng đã định. Tạo tải có kiểm soát, theo dõi pool, queue, timeout, retry và kết quả ghi. Xác minh circuit breaker hoặc giới hạn concurrency hoạt động đúng, request retry không tạo đơn trùng, và backlog được xử lý sau khi database phục hồi.

### Ví dụ 2: Replica bị trễ làm kết quả đọc sai

**Bối cảnh:** Sau khi cập nhật địa chỉ giao hàng, API đọc truy vấn từ replica. Replica chưa nhận kịp bản ghi mới.

| Lớp | Diễn biến |
|---|---|
| Fault | Replication bị chậm do network hoặc tải ghi tăng |
| Error | Trạng thái replica cũ hơn primary |
| Failure | Người dùng đọc lại vẫn thấy địa chỉ cũ, vượt mức nhất quán đã cam kết |
| Rủi ro thứ cấp | Một thao tác tiếp theo có thể dùng dữ liệu cũ để xử lý |
| Bằng chứng | Replication lag, commit timestamp, read-after-write result, đối soát primary/replica |

**Cách kiểm thử:** tạo tải ghi và tăng replication lag trong môi trường cô lập. Gửi chuỗi write rồi read theo cùng một khóa nghiệp vụ. Xác minh hệ thống định tuyến đọc sang primary, chờ replica bắt kịp hoặc trả trạng thái chưa sẵn sàng theo hợp đồng. Không chấp nhận việc âm thầm trả dữ liệu cũ nếu SLO/contract yêu cầu read-after-write consistency.

### Ví dụ 3: Một node lỗi và failover không hoàn tất

**Bối cảnh:** Dịch vụ chạy nhiều replica. Khi node đang giữ vai trò leader gặp sự cố, hệ thống cần bầu hoặc chọn leader mới.

| Lớp | Diễn biến |
|---|---|
| Fault | Node leader mất kết nối hoặc dừng đột ngột |
| Error | Trạng thái điều phối chưa xác định, heartbeat bị mất, một số request đang dang dở |
| Failure | Request ghi không được phục vụ trong thời gian chuyển đổi hoặc bị ghi ở hai nơi |
| Rủi ro thứ cấp | Split-brain, mất bản ghi hoặc giao dịch trùng |
| Bằng chứng | Leader election timeline, health check, write result, replication position, dữ liệu đối soát |

**Cách kiểm thử:** dừng một node theo kịch bản đã định, quan sát thời gian phát hiện và failover. Xác minh chỉ có một writer hợp lệ, request trong lúc chuyển đổi được xử lý theo hợp đồng, dữ liệu không mất vượt RPO và dịch vụ trở lại trong RTO. Sau đó khôi phục node cũ và kiểm tra nó đồng bộ đúng trước khi tham gia phục vụ.

## 7. Xây dựng failure model trước khi fault injection

Trước khi tạo lỗi, nhóm cần viết một mô hình đủ cụ thể để người khác có thể lặp lại và đánh giá kết quả.

Một failure model nên bao gồm:

1. **Phạm vi:** dịch vụ, component, dependency, region và luồng nghiệp vụ liên quan.
2. **Fault giả định:** nguyên nhân được mô phỏng, chẳng hạn latency, packet loss, process crash hoặc sai cấu hình.
3. **Điều kiện kích hoạt:** mức tải, thời điểm, tỷ lệ request, node hoặc loại dữ liệu.
4. **Error dự kiến:** trạng thái nội bộ nào sẽ thay đổi, ví dụ pool cạn, queue tăng hoặc replica lag.
5. **Failure có thể quan sát:** hành vi nào được phép, hành vi nào vi phạm hợp đồng.
6. **Cơ chế bảo vệ:** timeout, retry, circuit breaker, failover, fallback hoặc backpressure.
7. **Phạm vi và thời gian:** giới hạn tác động, thời lượng inject và điều kiện dừng.
8. **Phục hồi:** cách gỡ fault, thời gian chờ, kiểm tra dữ liệu và tiêu chí trở lại bình thường.
9. **Bằng chứng:** metric, log, trace, sự kiện điều phối và đối soát dữ liệu.

### 7.1. Mẫu failure model

~~~yaml
scenario:
  id: "dependency-latency-001"
  service: "<service-name>"
  business_flow: "<luồng nghiệp vụ>"
  environment: "<môi trường cô lập>"

fault:
  type: "timing"
  component: "<dependency>"
  injection: "add latency"
  magnitude: "<độ trễ được mô phỏng>"
  duration: "<thời lượng>"
  trigger_condition: "<mức tải hoặc điều kiện bắt đầu>"

expected_error:
  - "<pool utilization tăng>"
  - "<request queue tăng>"
  - "<dependency call vượt timeout>"

expected_service_behavior:
  allowed:
    - "<fallback hoặc degraded response theo hợp đồng>"
  forbidden:
    - "<giao dịch bị mất hoặc tạo trùng>"
    - "<response thành công giả>"
    - "<ảnh hưởng lan sang luồng độc lập>"

protection:
  timeout: "<deadline>"
  retry_limit: "<số lần retry tối đa>"
  circuit_breaker: "<điều kiện mở/đóng>"
  idempotency: "<quy tắc bảo vệ thao tác lặp>"

recovery:
  fault_removal: "<cách dừng inject>"
  rto_target: "<mục tiêu phục hồi>"
  rpo_target: "<mục tiêu dữ liệu>"
  backlog_clearance: "<tiêu chí xử lý hết backlog>"

evidence:
  metrics: ["<metric>"]
  logs_traces: ["<log hoặc trace>"]
  data_reconciliation: "<quy tắc đối soát>"
~~~

Mẫu này là điểm bắt đầu. Thay các placeholder bằng giá trị thực và bổ sung ngưỡng đo, người vận hành, điều kiện hủy thử nghiệm cùng mã phiên chạy.

## 8. Quy trình kiểm thử chuỗi fault → error → failure

### Bước 1: Xác định failure cần ngăn chặn

Bắt đầu từ điều người dùng hoặc hệ thống phụ thuộc cần nhận được. Ví dụ: “Một giao dịch thanh toán hợp lệ chỉ được ghi nhận một lần và phải có trạng thái xác định trong thời hạn 3 giây.” Từ yêu cầu đó, xác định SLI, SLO và điều kiện dữ liệu đúng.

### Bước 2: Liệt kê fault có thể dẫn đến failure

Dùng sơ đồ dependency, lịch sử incident, FMEA hoặc phân tích cây lỗi để tìm các nguyên nhân hợp lý. Ưu tiên fault có ảnh hưởng lớn, có khả năng xảy ra hoặc khó phát hiện. Không cần inject tất cả fault cùng lúc; mỗi thử nghiệm nên có giả thuyết rõ.

### Bước 3: Xác định error trung gian

Dự đoán trạng thái sai có thể xuất hiện: queue tăng, replica lag, pool cạn, dữ liệu cache cũ, lease hết hạn hoặc trạng thái giao dịch không xác định. Xác định metric hoặc trace có thể quan sát từng trạng thái.

### Bước 4: Thiết kế fault injection có giới hạn

Chọn điểm inject, cường độ, thời gian và phạm vi. Chạy baseline trước, sau đó chỉ thay đổi điều kiện đã định. Có sẵn cách dừng injection, giới hạn tải và người giám sát. Không để một lỗi thử nghiệm lan sang hệ thống ngoài phạm vi.

### Bước 5: Quan sát failure ở ranh giới dịch vụ

Kiểm tra kết quả người dùng, mã phản hồi, latency, tính đúng đắn dữ liệu và hành vi của các luồng liên quan. Đối chiếu với hợp đồng để phân loại pass/fail. Không dùng trạng thái process “healthy” làm bằng chứng duy nhất.

### Bước 6: Kiểm tra khả năng phục hồi

Loại bỏ fault, quan sát error có được sửa hoặc loại bỏ không, queue có giảm, replica có bắt kịp, pool có được giải phóng và chức năng có hoạt động lại đúng không. Đo RTO/RPO theo định nghĩa đã thống nhất và đối soát dữ liệu sau khôi phục.

### Bước 7: Lưu bằng chứng và kết luận

Lưu cấu hình, phiên bản, tải, fault injection timeline, metric, log, trace, kết quả nghiệp vụ và dữ liệu đối soát. Kết luận riêng về fault đã được tạo, error đã xuất hiện, failure có xảy ra hay được ngăn chặn, và cơ chế phục hồi có đạt mục tiêu không.

## 9. Chỉ số và bằng chứng cần theo dõi

| Mục tiêu | Chỉ số/bằng chứng | Ý nghĩa |
|---|---|---|
| Phát hiện fault | Health check, heartbeat, lỗi kết nối, sự kiện hạ tầng | Biết hệ thống phát hiện điều kiện bất thường nhanh đến đâu |
| Phát hiện error | Pool usage, queue lag, replica lag, invariant violation | Nhận biết trạng thái nội bộ sai trước khi lan rộng |
| Đo failure | SLI, error rate, latency percentile, kết quả nghiệp vụ | Định lượng ảnh hưởng tại ranh giới dịch vụ |
| Đo lan truyền | Retry rate, saturation, dependency latency, lỗi liên dịch vụ | Xác định mức khuếch đại và phạm vi ảnh hưởng |
| Đo failover | Thời điểm phát hiện, chuyển vai trò, phục vụ lại | Xác minh chuyển đổi có đúng và kịp thời |
| Đo phục hồi | RTO, RPO, backlog clearance, dữ liệu đối soát | Chứng minh hệ thống trở lại trạng thái đúng |
| Đo ngân sách | Error budget consumed, burn rate | Đánh giá tác động của failure lên mục tiêu dịch vụ |

Dữ liệu cần đồng bộ thời gian giữa bộ tạo tải, service, dependency và hệ thống quan sát. Mỗi sự kiện fault injection nên có mã định danh để lọc trace và log đúng khoảng thời gian. Nếu telemetry bị mất hoặc máy phát tải bị nghẽn, đánh dấu kết quả là chưa đủ bằng chứng thay vì kết luận hệ thống không có failure.

## 10. Những sai lầm thường gặp

- **Đồng nhất fault với failure:** nhìn thấy cấu hình sai rồi kết luận dịch vụ đã thất bại. Hãy xác minh error trung gian và hành vi tại ranh giới dịch vụ.
- **Chỉ quan sát lỗi HTTP:** bỏ qua response thành công giả, dữ liệu sai hoặc giao dịch trùng. Hãy kiểm tra kết quả nghiệp vụ và đối soát dữ liệu.
- **Chỉ inject lỗi mà không có giả thuyết:** không biết trạng thái nào cần quan sát. Hãy ghi rõ fault, error dự kiến, failure cần ngăn và tiêu chí đạt.
- **Inject nhiều fault cùng lúc:** khó xác định nguyên nhân của kết quả. Hãy bắt đầu với một fault, sau đó mới kiểm tra tương tác giữa các fault.
- **Không kiểm tra sau khi gỡ lỗi:** thấy dịch vụ phản hồi lại rồi kết thúc thử nghiệm. Hãy kiểm tra backlog, replica, dữ liệu và tài nguyên sau phục hồi.
- **Cho rằng replica độc lập:** bỏ qua common-cause fault như cấu hình, DNS hoặc dependency dùng chung. Hãy kiểm tra miền lỗi thực tế.
- **Retry không giới hạn:** làm fault ban đầu biến thành quá tải diện rộng. Hãy giới hạn retry, dùng backoff và bảo vệ thao tác bằng idempotency.
- **Không ghi timeline:** không thể nối nguyên nhân với biểu hiện. Hãy lưu thời điểm fault, error, failure, phát hiện, mitigation và recovery.

## 11. Checklist đánh giá một failure model

Trước khi chạy bài kiểm thử, xác nhận:

- [ ] Failure cần ngăn chặn đã được mô tả theo hợp đồng dịch vụ.
- [ ] Fault giả định có nguồn gốc và điều kiện kích hoạt rõ ràng.
- [ ] Error trung gian có thể quan sát được bằng metric, log hoặc trace.
- [ ] Failure được đánh giá tại ranh giới dịch vụ và theo kết quả nghiệp vụ.
- [ ] Các cơ chế timeout, retry, isolation, fallback hoặc failover có tiêu chí xác minh.
- [ ] Phạm vi inject lỗi, thời lượng, giới hạn và điều kiện dừng đã được xác định.
- [ ] Có baseline để so sánh trước và trong thử nghiệm.
- [ ] Có tiêu chí phục hồi, RTO/RPO và đối soát dữ liệu.
- [ ] Timeline, cấu hình và bằng chứng được lưu đủ để tái lập.
- [ ] Kết luận phân biệt rõ lỗi đã được ngăn chặn, failure đã xảy ra và phần chưa đủ bằng chứng.

Khi tách fault, error và failure thành ba lớp, nhóm kiểm thử có thể mô tả rõ nguyên nhân, trạng thái sai và ảnh hưởng thực tế. Một failure model tốt nối được giả thuyết fault với error có thể quan sát, failure cần kiểm soát và bằng chứng phục hồi. Đây là nền tảng để thiết kế fault injection, đánh giá failover và cải thiện độ tin cậy dựa trên hành vi đã được xác minh.
