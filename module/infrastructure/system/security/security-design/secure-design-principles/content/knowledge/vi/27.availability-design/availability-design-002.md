# Resource limit và quota

**Resource limit** (giới hạn tài nguyên) và **quota** (hạn mức sử dụng) là những cơ chế giúp dịch vụ tiếp tục phục vụ các yêu cầu hợp lệ khi có lưu lượng tăng đột biến, lỗi lập trình, lạm dụng API hoặc một người dùng tiêu thụ tài nguyên quá mức. Thiết kế tốt không chỉ chặn số request: nó còn giới hạn **CPU, bộ nhớ, kết nối, thời gian xử lý, kích thước dữ liệu, công việc trong hàng đợi, dung lượng lưu trữ và chi phí gọi dịch vụ phụ thuộc**.

Trong chương **Availability design** của module **Secure Design Principles**, mục tiêu là duy trì tính sẵn sàng bằng các nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ hệ thống**. Một endpoint có xác thực và phân quyền đúng vẫn có thể bị gây gián đoạn nếu nó cho phép tạo vô hạn job, thực hiện truy vấn đắt tiền hoặc giữ kết nối quá lâu.

> Quy tắc thiết kế: mỗi công việc được nhận phải có **phạm vi, ngân sách tài nguyên và thời hạn hữu hạn**; khi vượt ngân sách, hệ thống cần từ chối, xếp hàng có giới hạn hoặc giảm chức năng theo một chính sách được kiểm chứng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **rate limit**, **quota**, **concurrency limit**, **size/time limit**, **capacity** và **backpressure**.
2. Xác định những điểm có thể bị cạn kiệt tài nguyên qua API, worker, queue, database, cache, object storage và dịch vụ bên thứ ba.
3. Thiết kế hạn mức theo người dùng, workload, tenant, loại tác vụ và tài nguyên; bảo đảm công bằng mà vẫn có khả năng phục vụ công việc quan trọng.
4. Chọn thuật toán giới hạn phù hợp, tính toán ngân sách sơ bộ, và kiểm soát cuộc đua đồng thời trong môi trường nhiều instance.
5. Xử lý đúng request bị chặn, timeout, dependency overload, retry và sự cố hệ thống giới hạn; kiểm thử khả năng hoạt động dưới tải cao.

## 1. Những khái niệm dễ bị nhầm lẫn

| Khái niệm | Giới hạn cái gì? | Ví dụ | Giải quyết vấn đề nào? |
|---|---|---|---|
| **Rate limit** | Tốc độ đến trong một khoảng ngắn | Tối đa 60 yêu cầu/phút/user | Chặn burst, bot hoặc luồng gọi lỗi quá nhanh |
| **Quota** | Tổng lượng sử dụng trong một kỳ | 20.000 lượt export/tháng/tenant; 100 GB lưu trữ | Phân bổ tài nguyên theo gói hoặc ngân sách |
| **Concurrency limit** | Số tác vụ đang chạy cùng lúc | 8 truy vấn báo cáo nặng trên một worker pool | Tránh chiếm hết connection, thread, CPU hoặc bộ nhớ |
| **Request size/depth limit** | Độ lớn hoặc độ phức tạp một yêu cầu | JSON tối đa 1 MiB; truy vấn tối đa 5 cấp | Ngăn yêu cầu đơn lẻ gây cạn tài nguyên |
| **Time limit/deadline** | Thời gian được phép tiêu thụ | Truy vấn tối đa 3 giây; job tối đa 10 phút | Tránh giữ tài nguyên vô thời hạn |
| **Backpressure** | Tốc độ nhận thêm công việc so với khả năng tiêu thụ | Queue gần đầy thì không nhận job mới | Ngăn backlog tăng không giới hạn |
| **Resource isolation** | Phạm vi tài nguyên một thành phần được dùng | Container memory limit; DB pool tách riêng | Giảm ảnh hưởng lan truyền giữa workload/tenant |

Các cơ chế này **bổ sung cho nhau**. Rate limit 100 request/phút không ngăn một request duy nhất giải nén tệp nhiều gigabyte hoặc chạy truy vấn mất hàng giờ. Ngược lại, giới hạn CPU của container không đảm bảo công bằng giữa các tenant nếu cùng dùng một hàng đợi và một database.

### 1.1. Ví dụ một hệ thống tưởng như đã có rate limiting

Ứng dụng cho phép tải báo cáo tại `POST /reports/export`. Gateway chặn mỗi tài khoản sau 20 request/phút, nhưng mỗi request có thể yêu cầu một báo cáo 10 triệu bản ghi. Người dùng mở 15 job đồng thời; worker tạo file lớn, database quá tải, disk đầy, các yêu cầu bình thường bị timeout.

Nguyên nhân nằm ở **chi phí mỗi yêu cầu và số tác vụ đang chạy**, không chỉ tốc độ gửi. Một thiết kế tốt có thể đồng thời quy định:

- Mỗi user tối đa **2 job export đồng thời** và mỗi tenant tối đa **6 job**.
- Mỗi job chỉ đọc phạm vi tenant đã được xác thực, giới hạn cột, hàng và dung lượng xuất theo policy.
- Tổng số hàng/byte xuất mỗi tenant theo ngày được tính vào quota.
- Worker pool, DB connection pool và hàng đợi có giới hạn rõ ràng; job chờ quá lâu có thể bị hủy.
- File tạm và file đầu ra có thời hạn lưu, dung lượng tối đa và chính sách dọn dẹp.

Các con số trên **chỉ minh họa**. Ngưỡng sản xuất phải được xác lập bằng profiling, kiểm thử tải, yêu cầu nghiệp vụ và khả năng phụ thuộc.

## 2. Nhận diện tài nguyên và ranh giới tin cậy

Để xác định nơi cần giới hạn, vẽ đường đi của một request từ Internet tới hệ thống phụ thuộc:

```mermaid
flowchart LR
    U[Client / Internet] --> G[Gateway / Edge]
    G --> A[Application API]
    A --> P[Worker pool]
    A --> C[(Cache)]
    A --> D[(Database)]
    P --> Q[(Bounded queue)]
    Q --> W[Background workers]
    W --> D
    W --> S[(Object storage)]
    W --> E[External provider]

    classDef boundary fill:#e9f2ff,stroke:#426aa0,color:#162c4b;
    class G,A,P,Q,W boundary;
```

Mỗi thành phần có một loại tài nguyên có thể cạn kiệt:

| Điểm xử lý | Nguy cơ | Kiểm soát đề xuất |
|---|---|---|
| Edge/Gateway | Nhiều kết nối, request lớn, request chậm | Connection limit, timeout, body/header limit, rate limit |
| API | Request phức tạp, đệ quy sâu, tạo nhiều object | Schema, giới hạn độ sâu, danh sách trường, cost budget |
| Worker pool | CPU/thread/memory bão hòa | Concurrency, timeout, per-job memory/CPU, hàng đợi có giới hạn |
| Database | Pool hết kết nối, query chậm, quá nhiều rows | Statement timeout, pool cap, giới hạn truy vấn, index và filter |
| Queue | Backlog vô hạn, chi phí lưu tăng, xử lý chậm | Max depth/age, quota tạo job, admission control, DLQ phù hợp |
| Cache | Key cardinality cao, bị evict dữ liệu quan trọng | Bộ nhớ tối đa, TTL, giới hạn key/value và chống cache stampede |
| Object storage | Upload vô hạn, file tạm bị bỏ quên | Size/quota, storage class, TTL, lifecycle cleanup |
| Dịch vụ bên thứ ba | Quota/API cost bị tiêu hết, cascade timeout | Budget per tenant, semaphore, timeout, retry budget và circuit breaker |

**Ranh giới tin cậy** quan trọng vì khóa tính quota (*quota key*) cũng có thể bị giả mạo. Nếu client tự gửi `X-Tenant-Id: enterprise` hoặc `X-Rate-Limit-Key: other-user` và server tin trực tiếp, kẻ gọi có thể né hạn mức hoặc làm cạn quota của người khác.

Khóa quota người dùng hoặc tenant phải được dẫn xuất từ **principal đã xác thực**, thông tin subscription/policy tin cậy và endpoint thực tế. Địa chỉ IP có thể là tín hiệu bổ sung ở tầng edge, nhưng dễ thay đổi, nhiều người dùng có thể cùng chia sẻ IP và `X-Forwarded-For` từ mạng không tin cậy không phải nguồn xác thực độc lập.

## 3. Từ threat model đến ngân sách tài nguyên

Trước khi chọn số lượng request/phút, hãy hỏi **mỗi request tốn bao nhiêu tài nguyên trong trường hợp bình thường và xấu nhất**.

Ví dụ một API tìm kiếm:

| Loại chi phí | Dữ liệu đo lường | Giới hạn kỹ thuật cần cân nhắc |
|---|---|---|
| Request | RPS, body/header size, số trường | Request/sec theo principal; kích thước tối đa |
| CPU | Millisecond CPU, độ phức tạp regex/filter | Query cost, số phép tính hoặc deadline |
| RAM | Peak heap/request, kích thước kết quả trung gian | Max result rows, streaming, memory cap |
| DB | Query time, số row scan, số connection | Pool, statement timeout, index, phân trang |
| Dịch vụ ngoài | Số lời gọi và chi phí mỗi lời gọi | Call budget, retry budget, circuit breaker |
| Kết quả | Số item, số byte, thời gian stream | Limit/pagination, output size và timeout |

### 3.1. Quy tắc giới hạn ở ba cấp

1. **Giới hạn theo một yêu cầu:** số byte body, số item trong batch, độ sâu cây truy vấn, số hàng truy xuất, thời gian chạy, CPU và memory tiêu thụ.
2. **Giới hạn theo chủ thể:** user, service account, API client, tenant, kế hoạch sử dụng hoặc loại hành động; áp dụng tổng lượng và số tác vụ song song.
3. **Giới hạn bảo vệ hệ thống:** sức chứa toàn cụm, connection pool, worker pool, queue, disk, số job đang chạy, tổng chi phí phụ thuộc.

Một thao tác chỉ được nhận khi **tất cả ràng buộc liên quan đều đạt**. Tenant còn quota không có nghĩa cluster còn năng lực; cluster còn năng lực không có nghĩa caller được phép dùng phần còn lại của tenant khác.

### 3.2. Ràng buộc chiều sâu và độ phức tạp

Giới hạn số byte không ngăn được toàn bộ yêu cầu tốn nhiều CPU. Ví dụ:

- **GraphQL:** một request có độ sâu lớn, nhiều alias, truy vấn lồng nhau hoặc fan-out tới nhiều resolver. Cần giới hạn depth, breadth, số field, pagination và *query cost* thực tế; giới hạn kích thước chuỗi query không đủ.
- **Regex / parser:** input có thể gây backtracking tốn CPU hoặc parser đệ quy quá sâu. Dùng thư viện/biểu thức được đánh giá an toàn và timeout hoặc giới hạn công việc.
- **Upload/nén/giải nén:** một file nén nhỏ có thể nở ra rất lớn; cần giới hạn **cả kích thước nén và kích thước sau giải nén**, số file entry và mức lồng nhau.
- **Batch API:** giới hạn số phần tử, kích thước từng phần tử và tổng chi phí. Không để batch một triệu item đi qua vì chỉ tính là “1 request”.
- **Export / streaming:** giới hạn số hàng, tổng byte, tốc độ/timeout truyền, số luồng đồng thời và số bản sao tạm.
- **AI inference hoặc truy vấn đắt tiền:** định nghĩa ngân sách theo token, thời gian chạy, GPU/CPU seconds, số bước công cụ hoặc đơn vị chi phí phù hợp; RPS không đại diện đủ cho mức tiêu thụ.

## 4. Phân biệt rate limit và quota theo kỳ

**Rate limit** bảo vệ tốc độ ngắn hạn. **Quota** bảo vệ tổng mức sử dụng trong một chu kỳ hoặc một ngân sách tài nguyên.

Ví dụ một tenant có:

- Rate limit: 30 yêu cầu phân tích/phút.
- Quota: tối đa 100.000 đơn vị tính toán/tháng.
- Concurrency: tối đa 4 tác vụ phân tích cùng lúc.
- Request limit: tối đa 5.000 bản ghi/lần.

Một request có thể đồng thời bị từ chối do vượt concurrency dù vẫn còn quota tháng; một request khác có thể bị từ chối vì hết quota dù cluster đang rảnh.

### 4.1. Chọn đúng khóa giới hạn

| Khóa | Mục tiêu | Rủi ro khi thiết kế |
|---|---|---|
| IP hoặc subnet | Giảm bão request vô danh tại edge | NAT/proxy chia sẻ IP; spoof IP nếu tin header sai; client đổi IP |
| User ID | Bảo vệ tài khoản, bảo đảm công bằng giữa người dùng | Tạo nhiều account để né quota nếu không có giới hạn tenant |
| Tenant/organization | Không để một khách hàng làm ảnh hưởng khách hàng khác | User trong cùng tenant tranh giành quota; cần quyền ưu tiên nội bộ |
| Service/workload identity | Quản lý truy cập service-to-service | Một workload có thể làm cạn shared pool nếu chỉ giới hạn user cuối |
| Action/resource class | Cân đối chi phí tác vụ khác nhau | Không phân biệt thao tác nhẹ và nặng sẽ cấp quota không phù hợp |
| Tổng cụm/dependency | Bảo vệ năng lực thực tế của nền tảng | Có thể từ chối toàn bộ nhóm nếu không có điều phối công bằng |

**Hạn mức phân cấp** (*hierarchical quotas*) áp dụng đồng thời, ví dụ `tenant:alpha` tối đa 100 RPS, từng user trong tenant tối đa 20 RPS và endpoint export tối đa 3 tác vụ đang chạy. Cách này giảm tác động của một account hoặc một tenant có lưu lượng lớn.

Tài khoản mới, chưa đăng nhập hoặc không xác định được danh tính nên có mức cho phép **thận trọng hơn**, không được hưởng “quota không giới hạn” do thiếu subject.

### 4.2. Tránh phân biệt bất công và tránh quota bị chiếm dụng

Một giới hạn toàn cụm duy nhất có thể để tenant ồn ào chiếm hết worker; người dùng bình thường bị timeout trước cả khi tới điểm thực thi. Đối với hệ thống đa tenant, cân nhắc:

- Chia pool hoặc **quota tối thiểu bảo đảm** cho các nhóm nghiệp vụ quan trọng khi cần.
- Áp dụng admission control theo tenant trước khi enqueue tác vụ.
- Dùng fair queue/weighted fair queue để không luôn phục vụ tenant gửi nhiều request nhất.
- Duy trì ngân sách hệ thống dự phòng cho health check, điều hành, phục hồi và công việc tối quan trọng, với chính sách và quyền riêng.
- Tách workload nặng, có thể trì hoãn, khỏi đường request tương tác.

Ưu tiên tác vụ không có nghĩa người dùng có role cao được vượt mọi giới hạn: cần policy rõ ràng, giới hạn cứng và audit đối với mọi ngoại lệ.

## 5. Các thuật toán giới hạn tốc độ

Một số lựa chọn phổ biến:

| Thuật toán | Nguyên lý | Điểm mạnh | Giới hạn |
|---|---|---|---|
| **Fixed window counter** | Đếm request trong khoảng thời gian cố định | Đơn giản, dễ vận hành | Có thể có burst ở ranh giới hai cửa sổ |
| **Sliding window log/counter** | Xét lịch sử trong cửa sổ trượt | Công bằng hơn tại thời điểm chuyển cửa sổ | Đòi bộ nhớ/độ chính xác hoặc xấp xỉ |
| **Token bucket** | Token nạp theo tốc độ; request tiêu token | Cho phép burst có kiểm soát; thích hợp theo cost | Cần cấu hình dung lượng bucket và tốc độ nạp |
| **Leaky bucket / paced queue** | Phục vụ yêu cầu theo tốc độ đều | Làm mượt đầu ra | Tăng thời gian chờ; phải giới hạn queue |
| **Concurrency semaphore** | Chỉ cho tối đa N tác vụ đang chạy | Bảo vệ tài nguyên đang bị chiếm | Không hạn chế tổng lượng trong ngày/tháng |

### 5.1. Token bucket với chi phí có trọng số

Gọi:

- `B` là dung lượng bucket (số token tối đa);
- `r` là tốc độ nạp token/giây;
- `t` là thời gian trôi qua tính bằng giây;
- `c` là số token tiêu thụ cho một yêu cầu.

Trước khi xét request, cập nhật:

```text
available = min(B, previousTokens + r * elapsedSeconds)
allow     = (available >= c)
newTokens = allow ? available - c : available
```

Ví dụ `B = 20` token và `r = 2` token/giây. Một request nhẹ tốn 1 token; truy vấn nặng tốn 5 token. Bucket đầy có thể nhận 4 truy vấn nặng liên tiếp, sau đó phải chờ token hồi phục. Với workload có chi phí rất khác nhau, cách tính trọng số gần với chi phí thực tế hơn đếm từng HTTP request như nhau.

**Lưu ý:** công thức mô tả thuật toán tại một thời điểm. Trong môi trường nhiều instance, phép **kiểm tra + trừ token phải nguyên tử** trong kho giới hạn chung hoặc cơ chế phân bổ quota được thiết kế trước; không đọc số dư rồi ghi lại bằng hai thao tác độc lập.

### 5.2. Khi nào không chỉ dùng token bucket?

Token bucket không ngăn được tác vụ giữ kết nối hàng giờ nếu mỗi tác vụ chỉ tiêu một token khi bắt đầu. Với workload tiêu thụ lâu, cần **giới hạn concurrency** và **deadline** song song. Với ngân sách theo tháng, cần **bộ đếm quota bền vững** hoặc reservation/settlement cho đơn vị chi phí; không nên mô phỏng chính xác hóa đơn theo tháng chỉ bằng bucket ở RAM.

## 6. Admission control và backpressure

**Admission control** quyết định có nhận công việc mới hay không **trước khi** tiêu tốn nguồn lực đắt giá. **Backpressure** giúp hệ thống báo với upstream rằng nó chưa thể tiếp nhận thêm công việc ở tốc độ hiện tại.

```mermaid
flowchart TD
    A[Request đến] --> B{Xác thực và phân quyền hợp lệ?}
    B -->|Không| X[Từ chối]
    B -->|Có| C{Size / depth / cost trong giới hạn?}
    C -->|Không| X
    C -->|Có| D{User / tenant quota còn?}
    D -->|Không| R[429 hoặc thông báo quota]
    D -->|Có| E{Global capacity và concurrency còn?}
    E -->|Không| S[503 / backpressure / queue có giới hạn]
    E -->|Có| F[Đặt chỗ ngân sách và permit]
    F --> G[Thực thi với deadline]
    G --> H[Commit usage, giải phóng permit, audit]
```

Tại các nút có đánh giá song song, cần làm rõ **thứ tự đặt chỗ và rollback**. Nếu tiêu quota thành công nhưng không lấy được slot concurrency thì phải hoàn/điều chỉnh reservation theo hợp đồng, nếu không quota sẽ bị trừ oan khi overload.

### 6.1. Giới hạn hàng đợi

Một queue không giới hạn chỉ **chuyển overload sang tương lai**: việc đến nhanh hơn xử lý sẽ làm backlog lớn dần, tăng bộ nhớ, chi phí và độ trễ. Nên giới hạn:

- **Độ dài:** số message/job đang chờ tối đa theo tenant và toàn hệ thống.
- **Độ tuổi:** công việc chờ quá hạn hoặc đã mất giá trị thì hủy theo chính sách.
- **Tác vụ đang chạy:** worker concurrency tối đa để tránh làm DB/đối tác quá tải.
- **Retry:** số lần thử, backoff, jitter và ngân sách tổng retry; tránh vòng lặp vô hạn.
- **Dead-letter queue:** nơi phân tích job lỗi có kiểm soát retention, quyền và dữ liệu nhạy cảm; DLQ không phải kho dữ liệu không giới hạn.

Với yêu cầu tương tác, nếu hàng đợi đã quá dài, trả lỗi quá tải sớm thường tốt hơn giữ request chờ rồi timeout. Với job bất đồng bộ, có thể trả `202 Accepted` **chỉ sau khi ghi nhận job bền vững**, đồng thời kiểm tra chỗ trống/quotas; không trả 202 cho công việc chưa được nhận thực sự.

### 6.2. Deadline phải đi xuyên qua dependency

Giả sử API có hạn xử lý 2 giây nhưng DB timeout 30 giây và mỗi retry lại chờ 30 giây. Request đến bị giữ tài nguyên lâu hơn mức định trước, làm đầy pool khi lưu lượng tăng.

Cần giới hạn:

1. Deadline tổng của request (từ khi nhận đến khi hết hạn).
2. Timeout từng lời gọi downstream nhỏ hơn ngân sách còn lại.
3. Số lần retry và tổng thời gian thử lại, kèm *jitter* để tránh retry đồng loạt.
4. Hủy tác vụ/câu truy vấn khi request đã hết hạn nếu công nghệ hỗ trợ.

Khi caller hủy hoặc timeout, server phải xác định được công việc đã chạy tới đâu; đặc biệt, **không retry mù lệnh thay đổi dữ liệu** nếu thiếu idempotency.

## 7. Ước lượng concurrency và sức chứa

Một công thức sơ bộ từ định luật Little cho hệ thống ổn định là:

\[
L = \lambda W
\]

Trong đó `L` là số công việc trung bình đang ở hệ thống, `λ` là tốc độ tới/xử lý trung bình và `W` là thời gian một công việc tồn tại trong hệ thống.

**Ví dụ:** một service có trung bình 150 request/giây và thời gian từ lúc bắt đầu đến lúc hoàn thành khoảng 0,2 giây. Số request đồng thời trung bình xấp xỉ:

\[
150 \times 0.2 = 30
\]

Nếu thời gian xử lý tăng lên 2 giây mà lưu lượng vẫn 150 request/giây, số công việc đồng thời để duy trì trạng thái ổn định sẽ là:

\[
150 \times 2 = 300
\]

Nếu hệ thống chỉ xử lý được 60 tác vụ đang chạy, lưu lượng vượt năng lực có thể tích tụ trong queue, gây timeout dây chuyền. Đây là lý do giới hạn concurrency và backpressure cần kết hợp với mục tiêu độ trễ.

**Lưu ý khi áp dụng:** công thức dùng giá trị trung bình trong hệ thống ổn định, không trực tiếp cho biết ngưỡng an toàn của CPU, database hoặc peak latency. Ngưỡng thực tế cần dựa trên **đo tải, profile tài nguyên, độ trễ p95/p99, nguồn lực dự phòng, và khả năng suy giảm khi dependency chậm**.

### 7.1. Thiết lập giới hạn theo dependency yếu nhất

Ví dụ:

- API có 200 worker thread nhưng database chỉ có 40 connection hữu dụng.
- Mỗi truy vấn nặng giữ một connection 4 giây.
- Một tenant gọi 100 truy vấn đồng thời.

Nếu không có semaphore riêng cho truy vấn nặng, pool DB sẽ đầy, làm các endpoint nhẹ cũng bị chặn. Giải pháp là giới hạn concurrency **trước khi** lấy DB connection, có thể tách pool cho tác vụ nặng và dành capacity cho các thao tác thiết yếu.

Giới hạn phải bảo vệ **nguồn lực thực sự khan hiếm**, không chỉ số instance ở tầng API. Auto-scaling thêm API replica có thể khiến tổng số kết nối hoặc lời gọi tới downstream tăng nhanh hơn sức chứa database.

## 8. Mã giả: kết hợp quyền, quota, cost và concurrency

Đoạn mã sau minh họa luồng áp dụng kiểm soát **trước khi** chạy truy vấn. Các API như `quotaService.reserve` và `limiter.acquire` là thành phần giả định cần triển khai nguyên tử, có timeout và giao thức trạng thái rõ ràng.

```typescript
async function searchOrders(request) {
  const principal = await requireVerifiedPrincipal(request);
  const input = validateSearchRequest(request.body, {
    maxPayloadBytes: 128 * 1024,
    maxFilters: 12,
    maxPageSize: 100
  });

  // Ước lượng cost từ hình dạng truy vấn và policy phía server,
  // tuyệt đối không lấy cost tự khai làm căn cứ duy nhất.
  const cost = estimateServerSideQueryCost(input);
  if (cost > 100) return http422({ code: "QUERY_TOO_COMPLEX" });

  await authorize(principal, "orders.search", {
    tenantId: principal.tenantId
  });

  // Reserve phải nguyên tử theo user/tenant/action và có hạn sử dụng.
  const reservation = await quotaService.reserve({
    tenantId: principal.tenantId,
    userId: principal.id,
    action: "orders.search",
    units: cost,
    idempotencyKey: request.idempotencyKey
  });
  if (!reservation.allowed) {
    return http429({ code: "QUOTA_EXCEEDED" }, reservation.retryAfter);
  }

  let permit = null;
  let completed = false;
  try {
    // Semaphore chung bảo vệ pool DB; trả overload nếu không có slot kịp.
    permit = await dbSearchLimiter.acquire({
      tenantId: principal.tenantId,
      deadlineMs: 100
    });
    if (!permit) return http503({ code: "CAPACITY_BUSY" });

    const rows = await orderRepository.query({
      tenantId: principal.tenantId,
      approvedFilters: input.filters,
      limit: input.pageSize,
      statementTimeoutMs: 1500
    });

    completed = true;
    return http200(rows);
  } finally {
    if (permit) await permit.release();
    await quotaService.settle(reservation, {
      outcome: completed ? "COMPLETED" : "NOT_COMPLETED"
    });
  }
}
```

**Điểm cần hoàn thiện khi triển khai thực tế:**

- Mã chỉ minh họa, không thể chạy độc lập. Phải định nghĩa rõ việc quota tính theo **yêu cầu được nhận**, **dữ liệu đã xử lý** hay **mức sử dụng thực tế**, và cách quyết toán khi trả lỗi/timeout/hủy.
- `settle` phải **idempotent**, tránh hoàn tiền quota hai lần, không để reservation treo khi worker chết; có TTL/reconciliation.
- Nếu không lấy được permit, chính sách phải xử lý reservation tương ứng. Không được âm thầm mất quota vì lỗi hạ tầng nếu hợp đồng quy định chỉ tính khi đã chạy.
- Tránh chờ quá lâu trong `finally` hoặc để lỗi audit/quota che lấp trạng thái tài nguyên; cần thiết kế xác nhận, retry an toàn và ghi nhận nghĩa vụ còn tồn đọng.
- Các công cụ giới hạn chỉ tin chủ thể/tenant đã được xác thực; không dùng `request.body.tenantId` làm nguồn quyền.
- Quyết định phân quyền vẫn phải bao gồm tài nguyên thật hoặc điều kiện quyền theo bản ghi; quota **không thay thế authorization**.

### 8.1. Cập nhật quota nguyên tử

Với quota số job hoạt động, cách **đọc count → so sánh → insert** có race condition: hai request cùng đọc count bằng 3 khi giới hạn 4, rồi cả hai đều tạo job thứ tư và thứ năm.

Thiết kế cần:

- Giao dịch hoặc primitive nguyên tử cho **check-and-reserve** trên cùng key.
- Idempotency key để retry không trừ quota nhiều lần.
- Lease/TTL hoặc reconciliation cho reservation bị bỏ quên khi worker chết.
- Quy tắc rõ khi job `FAILED`, `CANCELLED`, `READY` hoặc `EXPIRED` thì chiếm quota concurrency đến lúc nào.
- Kiểm tra quota **cấp tenant và cấp hệ thống** trước khi mở rộng công việc đắt tiền.

Không nên coi một bộ đếm trong RAM của từng instance là giới hạn toàn cụm, trừ khi ngân sách đã được phân mảnh rõ và có cơ chế điều phối số token/slot.

## 9. Hệ thống nhiều instance và độ chính xác quota

Trong môi trường phân tán, một khóa quota có thể được cập nhật cùng lúc bởi nhiều Gateway/worker.

| Cách thực hiện | Ưu điểm | Rủi ro |
|---|---|---|
| Bộ đếm nội bộ từng instance | Độ trễ thấp, độc lập dịch vụ ngoài | Tổng giới hạn thay đổi theo số replica, dễ vượt quota |
| Kho chia sẻ với thao tác nguyên tử | Giới hạn toàn cụm chính xác hơn | Tăng phụ thuộc latency/availability, hotspot key |
| Phân bổ trước ngân sách cục bộ cho từng node | Vẫn phục vụ nhanh khi kho chung chậm | Có thể lãng phí phần quota chưa dùng; cần cấp phát và thu hồi |
| Giới hạn hai tầng: edge + service + dependency | Phòng vệ chiều sâu, bảo vệ từng loại tài nguyên | Phải định nghĩa rõ ownership, thứ tự và phản hồi lỗi |

### 9.1. Fixed window và đột biến ở biên

Giả sử giới hạn 100 request/phút tính theo từng phút lịch. Caller gửi 100 request vào giây 59 và 100 request vào giây 00 kế tiếp. Trong khoảng hai giây, 200 request có thể được nhận mà vẫn tuân thủ giới hạn của từng cửa sổ. Nếu khả năng backend không chịu nổi burst, cần thêm giới hạn ngắn hạn, sliding window hoặc token bucket với dung lượng burst phù hợp.

### 9.2. Kho quota không khả dụng thì làm gì?

Đây là quyết định **an toàn và sẵn sàng** cần được thiết kế có chủ đích:

- Với thao tác gây chi phí cao, xuất dữ liệu nhạy cảm hoặc tác động tài chính: thường **không nhận thêm công việc** khi không thể xác định quota/ủy quyền bắt buộc.
- Với đọc dữ liệu rủi ro thấp, có thể sử dụng **giới hạn cục bộ bảo thủ đã được phê duyệt**, có TTL, capacity cap và tín hiệu giám sát, nếu policy cho phép.
- Dù chọn chế độ nào, **giới hạn bảo vệ tài nguyên cuối** như connection pool, CPU/memory cap, timeout và queue depth phải tiếp tục có hiệu lực.
- Ghi nhận trạng thái suy giảm, phục hồi và thống nhất lại quota khi dependency hoạt động bình thường.

Không thiết kế một cơ chế “khi Redis lỗi thì toàn bộ request đều qua không giới hạn”; đây là biến sự cố hạ tầng thành nguy cơ cạn kiệt tài nguyên. Ngược lại, fail closed mọi loại request có thể gây gián đoạn diện rộng: nên phân biệt theo rủi ro và yêu cầu kinh doanh, nhưng **không bao giờ bỏ các giới hạn tài nguyên cứng**.

## 10. Resource isolation và phòng vệ chiều sâu

Hạn mức ở tầng API cần kết hợp với cơ chế giới hạn tài nguyên thật:

### 10.1. Container/host

- Thiết lập CPU, memory và ephemeral storage phù hợp cho container/pod, cùng cảnh báo và eviction policy khi gần ngưỡng.
- Phân biệt **resource request** để điều phối chỗ chạy và **resource limit** để giới hạn mức tiêu thụ, phù hợp với công nghệ triển khai.
- Giới hạn số process/thread/file descriptor và kết nối khi cần; một container bị OOM có thể bị khởi động lại, làm mất công việc chưa được lưu an toàn.
- Không dựa hoàn toàn vào auto-scaling: scale ngang không giải quyết database hoặc bên thứ ba là nút thắt chung.

### 10.2. Database và kho lưu trữ

- Connection pool có kích thước hữu hạn và timeout chờ; query timeout và giới hạn số hàng/chi phí truy vấn.
- Phân biệt đường đọc nhẹ, báo cáo nặng và tác vụ quản trị; kiểm soát quyền truy cập DB theo workload.
- Storage quota phải tính cả file tạm, retry upload, snapshot, log và backup nếu chúng dùng chung ngân sách.
- Khi disk gần đầy, cần giữ headroom cho nhật ký, compaction, replication và vận hành phục hồi; không cho job bình thường chiếm đến byte cuối cùng.

### 10.3. Quota cho tài nguyên bên thứ ba

Khi gọi thanh toán, email, bản đồ hoặc hệ thống inference, quota phải xét **giới hạn được nhà cung cấp cấp**, chi phí tiền, giới hạn theo key/project và sức chịu của chính dịch vụ mình. Giới hạn retry giúp tránh khuếch đại lưu lượng khi provider trả lỗi. Có thể tách ngân sách cho các tác vụ khẩn cấp hoặc có giá trị cao theo chính sách.

## 11. Phản hồi HTTP và trải nghiệm khi bị giới hạn

| Tình huống | Phản hồi tham khảo | Ý nghĩa cho caller |
|---|---|---|
| Vượt rate limit hoặc hạn mức áp dụng tại API | `429 Too Many Requests` | Giảm tốc độ; dùng `Retry-After` khi có thời điểm có thể thử lại |
| Hết quota tháng/ngày không thể tự hồi ngay | `429` hoặc mã lỗi nghiệp vụ được định nghĩa rõ | Hiển thị kỳ hạn và cách xử lý; không retry liên tục |
| Body quá lớn | `413 Content Too Large` | Chia hoặc giảm payload |
| Query/batch quá phức tạp | `400` hoặc `422` tùy hợp đồng | Điều chỉnh yêu cầu |
| Backend không còn capacity/đang bảo trì | `503 Service Unavailable` | Backoff, retry có giới hạn; không tăng tải |
| Timeout xử lý | `504 Gateway Timeout` ở gateway hoặc lỗi timeout tương ứng | Kiểm tra trạng thái nếu lệnh không idempotent |
| Không có quyền truy cập | `401/403` tùy nguyên nhân | Quota không làm thay đổi quyết định phân quyền |

Thông tin hạn mức nên đủ để client điều chỉnh: loại giới hạn, thời gian có thể thử lại, request/job ID và thông điệp ngắn. Không tiết lộ số liệu sức chứa nội bộ nhạy cảm hoặc quota của tenant khác. `Retry-After` chỉ nên được phát khi có ước lượng hợp lý; không cam kết thời điểm thành công nếu capacity phụ thuộc tình trạng tải.

Client hợp lệ cần:

- Hạn chế concurrency phía client, dùng exponential backoff có jitter khi gặp `429`/`503`.
- Tôn trọng `Retry-After` và ngừng khi hết ngân sách retry hoặc deadline.
- Không tự đổi API key/định danh để vượt quota.
- Với job có thay đổi dữ liệu, dùng idempotency key và API tra trạng thái trước khi retry.

### 11.1. Khi giới hạn có thể bị dùng để gây gián đoạn cho người khác

Một attacker có thể cố làm cạn quota của tenant hoặc IP dùng chung để từ chối phục vụ người hợp lệ. Vì thế:

- Đừng chỉ dựa vào một khóa IP cho nhóm người dùng sau NAT.
- Áp dụng quota phân cấp, công bằng giữa user/tenant và nhận diện bot phù hợp.
- Chỉ tính quota theo hành động đã xác thực; không để client tự gắn yêu cầu vào tenant khác.
- Định nghĩa cách tính phí/quota cho request bị lỗi hoặc bị từ chối để tránh kẻ xấu tiêu hết quota bằng payload sai.
- Giữ riêng capacity hợp lý cho đăng nhập, khôi phục tài khoản, health check và hoạt động an toàn cốt lõi nếu mô hình đe dọa yêu cầu.

## 12. Theo dõi, cảnh báo và hiệu chỉnh

Không có con số giới hạn cố định nào phù hợp mọi tải. Cần giám sát để điều chỉnh và phát hiện lỗ hổng của chính sách.

| Nhóm tín hiệu | Chỉ số đáng quan sát |
|---|---|
| Lưu lượng | RPS, burst, request size, phân bố endpoint/action |
| Chặn/thừa tải | Tỉ lệ `429`, `503`, lý do bị từ chối, quota utilization |
| Độ trễ | p50/p95/p99 latency, thời gian chờ permit/pool/queue |
| Worker/queue | Concurrency hiện tại, backlog depth/age, retry count, DLQ, job timeout |
| Phụ thuộc | DB connection utilization, query time, provider throttling, failure/circuit state |
| Tài nguyên | CPU, RAM, OOM, disk fill, file descriptor, cache eviction |
| Công bằng | Top tenant/user theo chi phí, mức ảnh hưởng đến tenant khác, số job bị chờ |

Sử dụng ID hoặc nhóm được chuẩn hóa trong metric để tránh **high cardinality** (ví dụ không tạo nhãn metric duy nhất cho từng request ID). Log và trace cần đủ cho chẩn đoán nhưng không lưu token, dữ liệu khách hàng hay bí mật.

Một quy trình hiệu chỉnh:

1. Thu thập baseline trên lưu lượng đại diện và các kiểu request khác nhau.
2. Đo mốc độ trễ, CPU/memory, DB pool, chi phí downstream và điểm bão hòa.
3. Đặt hạn mức ban đầu có headroom; thử các trường hợp burst và dependency chậm.
4. Quan sát false positive: người dùng hợp lệ bị chặn ở tác vụ nào; cân nhắc phân bổ quota hoặc chia workload.
5. Thử chế độ thiếu dependency quota, hủy request, worker crash, retry storm và phục hồi.
6. Chỉnh policy bằng cấu hình có version, review và rollback, không tăng tất cả giới hạn chỉ để che một nút thắt.

## 13. Tình huống thực hành: xuất báo cáo trong SaaS đa tenant

**Bối cảnh:** nền tảng có ba tenant. Tenant `alpha` có 200 người dùng, `beta` có 20 người dùng và `gamma` chạy một job tổng hợp hằng đêm. API có hai thao tác:

- `GET /orders`: đọc danh sách đơn hàng, tối đa 100 bản ghi mỗi trang.
- `POST /reports/export`: xuất file dữ liệu, có thể dùng nhiều CPU và truy vấn database lâu.

Nền tảng có 16 worker, DB pool 24 connection và bucket lưu tệp tạm dung lượng hữu hạn. Khi `alpha` yêu cầu 100 report đồng thời, `beta` không thể xem danh sách đơn hàng. Đây là thất bại về **isolation, admission control và giới hạn tài nguyên**, dù mỗi request đều đã xác thực.

### 13.1. Phương án thiết kế

1. **Tại Gateway:** giới hạn kết nối/body/header, rate limit theo principal và chặn request quá kích thước; chỉ tin identity/tenant từ cơ chế xác thực hợp lệ.
2. **Tại service:** phân quyền `orders.read` và `reports.export` riêng, validate filter, pagination, field allowlist và giới hạn chi phí theo hành động.
3. **Khi tạo export job:** áp dụng quota ngày/tenant, tối đa job đang chờ, job đồng thời/user/tenant; chỉ nhận job khi đã reserve thành công và queue có chỗ.
4. **Tại worker:** giới hạn global concurrency cho export; dùng pool/query timeout bảo vệ DB, giới hạn hàng và dung lượng, hủy job quá hạn.
5. **Tại storage:** quota tệp tạm, TTL và cleanup; không để object không có owner hoặc job đã lỗi chiếm dung lượng vô thời hạn.
6. **Công bằng:** tách tài nguyên cho endpoint đọc nhanh và worker export, tránh để tenant `alpha` chiếm toàn bộ DB pool.
7. **Suy giảm an toàn:** khi DB chậm hoặc quota service lỗi, không nhận thêm export đắt tiền; phản hồi lỗi quá tải chính xác, không retry storm.

Ví dụ **chỉ mang tính bài tập**, chưa phải số liệu vận hành đã được kiểm chứng:

| Giới hạn | Giá trị minh họa |
|---|---|
| GET orders | 120 request/phút/user; tối đa 100 rows/trang |
| Export tạo job | 10 job/giờ/user, 100 job/ngày/tenant |
| Export đang chạy | 2 job/user; 4 job/tenant; 8 job toàn cụm |
| Export đang chờ | 20 job/tenant; 60 job toàn cụm |
| Mỗi export | 100.000 hàng, tối đa 100 MiB, deadline 5 phút |
| Storage tạm | TTL 24 giờ; cleanup với job lỗi/hết hạn |

Giới hạn toàn cụm 8 job ở trên cần được đo với DB và worker thật: nếu mỗi job dùng quá nhiều RAM, giá trị an toàn phải nhỏ hơn; nếu query tối ưu hơn và DB có capacity dự phòng, có thể điều chỉnh. Một cấu hình hợp lý trên giấy vẫn có thể sai nếu không load test.

### 13.2. Đánh giá các phương án sai

| Phương án | Vì sao không đủ? |
|---|---|
| Chỉ cho mỗi IP 100 request/phút | NAT và nhiều người dùng; mỗi request export có chi phí khác nhau |
| Chỉ giới hạn mỗi tenant 4 job đang chạy | Job chờ vẫn có thể tích tụ vô hạn và chiếm storage |
| Mỗi instance có semaphore 8 job | Khi scale lên 10 replica, tổng concurrency có thể thành 80 |
| Tăng số worker gấp đôi khi DB chậm | Có thể làm DB chậm hơn và gây cascade failure |
| Trả `202` rồi bỏ job khi queue đầy | Caller tin công việc đã được nhận; mất tính nhất quán |
| Khi quota store lỗi, cho mọi request đi qua | Cửa hậu gây cạn kiệt tài nguyên đúng lúc hệ thống suy yếu |
| Chặn tất cả người dùng vì tenant lớn quá tải | Không bảo đảm công bằng và tách quyền sử dụng |

## 14. Bộ kiểm thử bảo mật và tính sẵn sàng

| Ca kiểm thử | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| Rate burst | 200 request trong một giây với ngưỡng thấp hơn | Phần vượt bị chặn; backend không nhận vượt capacity |
| Biên cửa sổ | Request dồn cuối phút và đầu phút sau | Burst vẫn bị kiểm soát bằng giới hạn phù hợp |
| Quota tenant | Hai user cùng tenant dùng gần hết quota | Tổng quota không bị vượt vì race |
| Giả mạo tenant | Client tự điền `X-Tenant-Id` của tenant khác | Không né quota hoặc tiêu quota của tenant khác |
| IP dùng chung | Nhiều user qua cùng NAT | Hạn mức theo danh tính hoạt động đúng, giới hạn edge không làm hỏng hoàn toàn dịch vụ |
| Payload lớn | JSON vượt max body | Từ chối trước khi parse/allocate quá nhiều |
| Nén bất thường | File nén nhỏ giải ra rất lớn | Dừng khi vượt giới hạn sau giải nén |
| Query phức tạp | GraphQL nhiều alias/depth hoặc filter đắt tiền | Bị chặn bằng cost/depth/deadline |
| Concurrency | 100 export cùng lúc | Chỉ số job được phép chạy; phần còn lại xếp hàng hữu hạn hoặc bị từ chối |
| Queue đầy | Worker chậm trong thời gian dài | API không tiếp tục nhận job vượt giới hạn |
| DB chậm | Query tăng từ 200 ms lên 10 giây | Deadline, DB pool và semaphore giữ được giới hạn |
| Retry storm | Provider trả 429/503 liên tục | Retry có backoff/jitter/budget; không khuếch đại tải |
| Quota service lỗi | Kho quota bị timeout | Chính sách suy giảm an toàn, không mở vô hạn |
| Reservation thất lạc | Worker crash sau khi reserve | Reservation được dọn hoặc đối soát; không trừ quota mãi |
| Multi-instance race | Hai node nhận request cùng một thời điểm | Bộ đếm hoặc slot giới hạn toàn cụm đúng theo hợp đồng |
| Client hủy request | Caller ngắt kết nối giữa tác vụ nặng | Cancellation/deadline giải phóng tài nguyên hợp lý |
| Tenant ồn ào | Tenant A tạo liên tục job nặng | Tenant B và endpoint thiết yếu vẫn đạt SLO được thiết kế |
| Disk gần đầy | File tạm, cache và log tăng nhanh | Dừng job không cần thiết; không chiếm hết dung lượng dành cho vận hành |
| Kiểm toán | Trạng thái từ chối/overload được ghi | Có chỉ số và trace phù hợp, không lộ token/dữ liệu |

### 14.1. Câu hỏi phản biện kiến trúc

- Request đắt nhất có thể tiêu thụ bao nhiêu CPU, bộ nhớ, connection, I/O và thời gian?
- Khi một tenant dùng hết quota, tenant khác còn sử dụng được dịch vụ thiết yếu không?
- Từng instance có giới hạn riêng hay giới hạn được bảo đảm trên toàn cụm?
- Quota key có thể bị client giả mạo hoặc gây cạn quota người khác không?
- Nếu queue đầy, dependency chậm, limiter lỗi hoặc job bị hủy, ai giải phóng permit và reservation?
- Số liệu limit lấy từ đo tải nào, còn headroom nào khi một replica chết?
- Có con đường thay thế như GraphQL, batch, admin, export hoặc background job bỏ qua giới hạn API không?
- Lưu lượng bị từ chối có tạo thêm tải qua retry, log quá nhiều hoặc tính quota không chính xác không?

## 15. Checklist trước khi triển khai

- [ ] Đã liệt kê tất cả tài nguyên có thể bị cạn kiệt: CPU, RAM, DB, network, thread, disk, queue, bên thứ ba.
- [ ] Đã tách rõ rate limit, quota theo kỳ, concurrency, request cost, timeout, storage limit.
- [ ] Có giới hạn **một yêu cầu** theo body/depth/batch/rows/bytes và chi phí tính toán.
- [ ] Có quota theo danh tính đã xác thực, tenant, workload và hành động; không tin khóa tự khai.
- [ ] Có giới hạn toàn hệ thống và tại dependency; bảo đảm công bằng và dự phòng cho luồng quan trọng.
- [ ] Check-and-reserve quota/permit nguyên tử; có idempotency, TTL, settle và cleanup khi crash.
- [ ] Queue hữu hạn, deadline, cancellation và retry budget; không nhận job mà không có khả năng ghi nhận bền vững.
- [ ] Các giới hạn còn hiệu lực khi tăng replica hoặc quota store gặp lỗi.
- [ ] Có phản hồi 429/503/413 phù hợp, retry thông minh và không làm lộ dữ liệu nội bộ.
- [ ] Có phân tách pool và giới hạn CPU/memory/disk cho các workload tốn tài nguyên.
- [ ] Có metric về rejected, saturation, p95/p99, backlog, retry và độ công bằng giữa tenant.
- [ ] Đã kiểm thử burst, yêu cầu đắt tiền, multi-instance race, dependency chậm, queue đầy và phục hồi.

## Ghi nhớ

**Resource limit và quota** là các chốt bảo vệ tính sẵn sàng ở nhiều tầng. Rate limit giữ tốc độ, quota phân bổ mức sử dụng, concurrency bảo vệ tài nguyên đang chiếm, deadline ngăn tác vụ kéo dài, còn backpressure chặn backlog vô hạn. Chỉ giới hạn số request ở Gateway chưa đủ: phải kiểm tra quyền và chi phí thực tế, áp dụng giới hạn cho từng tenant và hệ thống, chống race khi cấp phát quota, và thiết kế phương án suy giảm an toàn khi phụ thuộc lỗi. Đây là cách biến nguyên tắc mặc định an toàn và phòng vệ chiều sâu thành năng lực chịu tải và chống cạn kiệt tài nguyên có thể kiểm chứng.
