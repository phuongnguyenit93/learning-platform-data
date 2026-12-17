# Xử lý phân trang, rate limit, retry và timeout của API

Một API trả trang đầu thành công chưa chứng minh có thể thu đủ lịch sử trong cửa sổ phục vụ. Dữ liệu có thể thay đổi giữa các trang; hạn mức có thể dùng chung với luồng khác; một request timeout có thể đã được server xử lý; còn retry không giới hạn có thể khiến cả nguồn và pipeline chậm hơn.

Trong Data Engineering, client API là một phần của pipeline dữ liệu có trạng thái và khả năng phục hồi. Đầu ra cần được đưa vào kho dữ liệu hoặc lakehouse với schema, phạm vi và metadata rõ ràng để Spark, các mô hình dbt và các bước downstream sử dụng được. Điều phối, kiểm tra chất lượng, lineage và DataOps phải quản lý cả tiến độ trang, ngân sách request và điều kiện công bố hoàn tất.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt offset, keyset và cursor pagination cùng những giới hạn về nhất quán.
- Thiết kế điều kiện tiếp tục/kết thúc theo hợp đồng API.
- Điều tiết request theo hạn mức được phân bổ và phạm vi dùng chung.
- Phân loại lỗi để quyết định retry, làm rõ hoặc dừng có kiểm soát.
- Kết hợp backoff, jitter, Retry-After, timeout và deadline toàn lô.
- Giữ tiến độ bền để thử lại không bỏ trang hoặc nhân dữ liệu nghiệp vụ.

## 2. Bắt đầu bằng hợp đồng API

| Nội dung | Cần xác định |
|---|---|
| Phạm vi | Endpoint, bộ lọc, tài khoản/tenant và trường cần lấy |
| Dữ liệu | Grain, khóa, bản sao, cập nhật/xóa và schema version |
| Phân trang | Loại cursor/offset, thứ tự, page size, next token và điều kiện hết |
| Nhất quán | Có snapshot token, bộ dữ liệu cố định hoặc semantics khác không? |
| Hạn mức | Tính theo tài khoản, token, IP, endpoint hay phạm vi khác; dùng chung với ai? |
| Thời gian | Thời hạn cursor/export, timeout, deadline và cửa sổ phục vụ |
| Retry | Lỗi nào có thể thử lại, request có tác động hay không, có idempotency key không? |
| Metadata | Request/capture id, vị trí nguồn, phản hồi và bằng chứng hoàn tất |
| Quyền | Thông tin xác thực, mục đích, trường được phép và retention |

Không suy hợp đồng chỉ từ một phản hồi mẫu. Trường `total` có thể là ước lượng, thuộc snapshot khác hoặc đổi theo dữ liệu nguồn. Một trang rỗng cũng chỉ là điều kiện hết nếu giao diện quy định như vậy.

Nếu một thông tin bắt buộc chưa rõ, ghi giới hạn và chủ sở hữu làm rõ. Không bù phần thiếu bằng giả định “API thường hoạt động như thế”.

## 3. Phân trang và tính nhất quán

### 3.1. Offset pagination

Client yêu cầu các đoạn như `offset=0`, `offset=100`, `offset=200`. Cách này dễ biểu đạt nhưng tập dữ liệu biến động có thể làm vị trí đổi.

Giả sử đã đọc 100 dòng đầu. Một dòng được thêm vào đầu trước trang sau; offset 100 có thể đọc lại một dòng. Nếu một dòng bị xóa trước offset, một dòng chưa đọc có thể bị đẩy qua ranh giới và bị bỏ.

Sắp xếp ổn định là cần thiết cho nhiều giao diện nhưng chưa đủ để đóng băng dữ liệu. Cần snapshot, phạm vi hữu hạn được nguồn bảo đảm hoặc một phương án khác phù hợp semantics API.

### 3.2. Keyset pagination

Client yêu cầu dữ liệu sau khóa cuối theo thứ tự đã quy định. Nếu khóa sắp là duy nhất, không đổi và phạm vi đủ ổn định, nó có thể tránh một số vấn đề dịch vị trí của offset.

Nhưng keyset không tự thu mọi cập nhật cũ. Một khách có ID nhỏ được sửa hôm nay vẫn có thể nằm trước mốc ID đã đi qua. Nếu dùng timestamp cùng ID, phải hiểu commit muộn, độ chính xác và những đường sửa timestamp.

Không tự thiết kế keyset bằng một cột API chưa cam kết thứ tự hoặc phép lọc tương ứng.

### 3.3. Cursor pagination

Server trả token để lấy trang kế tiếp. Cursor có thể che các chi tiết phân trang và gắn với một snapshot, nhưng cũng có thể chỉ là một vị trí trong tập biến động.

Cần biết:

- Token có thời hạn và có dùng lại được không?
- Nó có gắn với bộ lọc, page size, tài khoản hoặc snapshot không?
- Thay tham số trong lúc dùng token có hợp lệ không?
- Token có được coi là thông tin cần hạn chế quyền/log không?
- Khi token hết hạn, nguồn cho tiếp tục hoặc khởi động lại thế nào?

Không giải mã rồi tự sửa token nếu giao diện không hỗ trợ. Nó là giá trị có semantics của nguồn, không phải số trang để đoán.

### 3.4. Snapshot và dữ liệu lịch sử

Một snapshot token hợp lệ có thể giúp mọi trang cùng phản ánh một phạm vi. Cần giữ metadata snapshot và hoàn tất trước thời hạn của nó hoặc có kế hoạch tiếp tục được hỗ trợ.

Nếu token hết hạn và phải tạo snapshot mới, không âm thầm ghép các trang snapshot mới vào capture cũ rồi tuyên bố cùng trạng thái. Có thể cần hủy capture dở, bắt đầu phiên bản mới và xử lý lại có kiểm soát.

## 4. Điều kiện tiếp tục và kết thúc

### 4.1. Theo đúng giao thức

Các cơ chế thường gặp là có/không next cursor, trang cuối được đánh dấu, manifest export hoàn tất hoặc một quy tắc page size cụ thể. Chỉ sử dụng điều kiện mà nguồn cam kết.

Một trang ít hơn page size không tự là cuối nếu nguồn có thể trả trang ngắn kèm next token. Một trang rỗng có next token có thể vẫn cần tiếp tục nếu hợp đồng cho phép.

### 4.2. Phát hiện vòng lặp

Nếu sau một trang đã xử lý thành công, next token trỏ trở lại một vị trí đã hoàn tất mà không có semantics cho phép, client có thể lặp vô hạn. Cần phát hiện không tiến, giới hạn số trang hoặc thời gian và lưu bằng chứng để điều tra.

Phải phân biệt retry cùng token của một trang chưa hoàn tất với next token lặp sau một bước đã hoàn tất. Retry có chủ đích không nên bị gắn nhầm là vòng lặp phân trang.

### 4.3. Giữ tham số capture ổn định

Bộ lọc, trường, schema, snapshot và các tham số ảnh hưởng tập dữ liệu cần được quản lý theo capture. Đổi page size hoặc sắp xếp giữa chừng chỉ hợp lệ nếu API cho phép và semantics vẫn được giữ.

Khi API trả next link, client dùng theo giao thức và trong phạm vi nguồn được cấu hình. Không biến một link trong payload thành quyền tự mở rộng thu thập sang nguồn khác.

## 5. Rate limit: giới hạn theo phạm vi thực tế

### 5.1. Hạn mức công bố và phần được phân bổ

Nếu tài khoản có 300 request/phút nhưng pipeline chỉ được phân bổ 60, không thiết kế theo toàn bộ 300. Những workload khác cũng có thể dùng hạn mức chung.

Cần biết giới hạn request, đồng thời, byte, thời gian CPU hoặc số export nếu nguồn áp nhiều chiều. Đạt giới hạn request chưa chắc bảo đảm không vượt giới hạn đồng thời.

### 5.2. Cửa sổ và burst

Nguồn có thể dùng cửa sổ cố định, cửa sổ trượt, token bucket hoặc cơ chế khác. Một mức trung bình 60/phút không tự cho phép gửi 60 request cùng lúc.

Client có thể dùng limiter tương ứng hoặc bảo thủ hơn theo hợp đồng. Cần quản lý burst, thời gian và danh tính được tính quota. Không chọn một sleep cố định rồi coi đó là bằng chứng luôn tuân hạn mức.

### 5.3. Nhiều worker cần điều tiết dùng chung

Mỗi worker giới hạn 60/phút nhưng có 10 worker có thể tạo 600/phút. Nếu quota dùng chung, limiter hoặc điều phối phải chia sẻ/ngăn tổng vượt phân bổ.

Có thể chia quota cố định hoặc dùng bộ điều tiết chung theo kiến trúc. Phải tính cả retry, refresh liên quan nếu nó thuộc quota và các request kiểm tra trạng thái/export.

Tăng concurrency không tạo quota mới. Nó có thể giúp lấp thời gian chờ phản hồi trong phạm vi cho phép, nhưng có thể làm burst và số request đang chạy tăng.

### 5.4. 429 và Retry-After

HTTP 429 thường biểu thị vượt giới hạn request theo điều kiện dịch vụ. Nếu phản hồi có Retry-After, giá trị có thể là số giây đợi hoặc một mốc ngày giờ HTTP; client cần parse theo giao thức và xử lý chênh lệch đồng hồ phù hợp.

Khi nguồn yêu cầu đợi ít nhất một khoảng, không giảm khoảng đó chỉ vì client có backoff cap thấp hơn. Nếu chờ làm vượt deadline, dừng/hoãn có kiểm soát thay vì gửi sớm để cố hoàn tất.

Phạm vi điều tiết sau 429 phải phù hợp quota chung. Chỉ cho một worker chờ trong khi chín worker khác tiếp tục dồn request có thể không giải quyết được nguyên nhân.

## 6. Retry: chọn theo lỗi và tác động request

### 6.1. Phân loại thay vì lặp mọi lỗi

| Tình huống | Hướng xử lý cần xem xét |
|---|---|
| Mạng gián đoạn hoặc một số timeout | Có thể retry nếu thao tác và trạng thái cho phép |
| 429 | Tôn trọng điều tiết và Retry-After/chính sách nguồn |
| 502, 503, 504 trong giao diện cho phép retry | Thử lại có giới hạn, backoff và deadline |
| 401 | Xử lý thông tin xác thực/refresh theo giao thức; không lặp vô hạn |
| 403 | Kiểm tra quyền/phạm vi, thường cần sửa nguyên nhân |
| 400/422 do yêu cầu không hợp lệ | Sửa request/schema, không tăng retry để che lỗi |
| 404 | Phân tích tài nguyên, endpoint, export hoặc snapshot; không mặc định mọi 404 là tạm |
| Phản hồi 2xx nhưng sai cấu trúc | Lỗi hợp đồng/dữ liệu; áp quy trình riêng |
| Cursor hết hạn | Theo cơ chế phục hồi capture, không chỉ retry token cũ mãi |

Bảng là khung phân loại, không ghi đè hợp đồng của một API cụ thể. Không mặc định mọi mã 5xx đều retry được; một lỗi không hỗ trợ chức năng có thể không thay đổi sau nhiều lần gọi.

### 6.2. Timeout không chứng minh server chưa làm gì

Một request có thể được server nhận và thực hiện nhưng phản hồi bị mất. Với GET đọc một snapshot ổn định, thử lại có thể trả lại cùng phần theo hợp đồng. Với request tạo export hoặc tác động hệ thống, thử lại có thể tạo thêm công việc nếu thiếu cơ chế nhận diện.

Cần idempotency key hoặc cách truy vấn trạng thái bằng định danh ổn định nếu nguồn hỗ trợ. Giữ khóa đó qua retry của cùng thao tác, không sinh khóa mới mỗi lần rồi hy vọng nguồn nhận ra chúng giống nhau.

### 6.3. Retry cùng trang, không tự tiến cursor

Nếu trang P3 lỗi hoặc chưa được lưu bền, không lấy next token suy đoán để sang P4. Giữ request token và snapshot cho đến khi hoàn tất phần đó theo giao thức.

Nếu phản hồi đã được lưu bền mà client lỗi trước cập nhật trạng thái, lần tiếp tục cần nhận ra trang đã có hoặc ghi lại idempotent. Chỉ nhớ token trong bộ nhớ không đủ cho phục hồi sau khi tiến trình mất.

## 7. Backoff, jitter và ngân sách retry

### 7.1. Backoff có giới hạn

Một mô hình backoff tăng dần có thể dùng:

```text
delay_ceiling(k) = min(client_cap, base × 2^k)
client_delay(k) = giá trị ngẫu nhiên trong [0, delay_ceiling(k)]
```

`k` là số lần thử lại đã được định nghĩa trong mã. Đây là một biến thể full jitter minh họa, không phải công thức bắt buộc. Dùng jitter giúp các client không luôn thử lại đồng thời sau cùng một sự cố.

Phải giới hạn phép tăng, số lần thử và thời gian toàn bộ. Không để phép tính số mũ hoặc sleep dài vượt điều kiện vận hành đã đặt.

### 7.2. Kết hợp thời điểm sẵn sàng

Thay vì cộng máy móc tất cả khoảng chờ, có thể xác định thời điểm sớm nhất được gửi:

```text
earliest_next_attempt = max(
    thời điểm limiter cho phép,
    thời điểm hết backoff client,
    thời điểm Retry-After của nguồn cho phép
)
```

Cách này áp dụng khi các điều kiện là các mốc sớm nhất độc lập của cùng lần thử. Nếu API có quy tắc khác, dùng đúng quy tắc của nó.

Mọi chờ và request còn phải nằm trong deadline. Không cho jitter làm request sớm hơn mốc tối thiểu nguồn yêu cầu.

### 7.3. Hai mức ngân sách

- Theo trang/thao tác: tối đa bao nhiêu attempt, trong đó lần đầu có được tính không?
- Toàn capture/workload: tổng retry, request, thời gian hoặc tài nguyên được dùng là bao nhiêu?

Ví dụ “3 attempt/trang, gồm lần đầu” cho phép tối đa 2 lần thử lại trang đó. Ghi rõ để tránh hai nhóm hiểu “3 retry” theo nghĩa khác.

Nhiều trang cùng lỗi có thể tiêu thụ quota dù mỗi trang chưa vượt giới hạn riêng. Cần ngân sách toàn cục và điều kiện ngắt/hoãn khi nguồn đang gặp sự cố lớn.

### 7.4. Tránh retry lồng nhiều tầng

HTTP client, SDK, connector và bộ điều phối có thể cùng retry. Nếu mỗi tầng thử nhiều lần, số request thực tế có thể tăng mạnh ngoài dự toán.

Xác định tầng nào sở hữu retry cho từng lỗi, số lần đã dùng và cách truyền trạng thái. Một lần “retry task” của orchestrator không chỉ là một request nếu bên trong client đã thử lại toàn bộ nhiều trang.

## 8. Timeout và deadline

| Giới hạn | Vai trò | Điều cần làm rõ |
|---|---|---|
| Kết nối | Giới hạn giai đoạn thiết lập kết nối theo client | Có bao gồm phân giải tên hoặc TLS không? |
| Đọc/ghi | Giới hạn chờ dữ liệu theo cơ chế client | Là timeout giữa các byte hay toàn body? |
| Tổng request | Giới hạn một attempt hoàn chỉnh nếu client hỗ trợ | Các giai đoạn và streaming body có được bao gồm không? |
| Deadline capture | Giới hạn toàn lô gồm chờ limiter, retry, request và các bước liên quan | Khi hết thì giữ tiến độ và hoãn/cảnh báo ra sao? |

Không giả định `read_timeout=30` nghĩa request chắc chắn kết thúc sau 30 giây ở mọi thư viện. Cần kiểm tra đúng định nghĩa và cách hủy thao tác.

Dùng đồng hồ đơn điệu cho đo thời lượng/deadline nội bộ khi môi trường hỗ trợ; dùng thời gian lịch khi giao thức cần mốc tuyệt đối như Retry-After dạng ngày giờ. Không trộn chúng mà thiếu bước chuyển có kiểm soát.

Trước attempt, kiểm tra thời gian còn lại. Giới hạn attempt phù hợp phần còn lại, hoặc dừng nếu không còn đủ điều kiện tiếp tục. Một sleep hết deadline rồi vẫn gửi request không giữ được mục tiêu toàn lô.

## 9. State machine cho một capture API

```mermaid
flowchart TD
    A[Tạo/khôi phục capture và snapshot] --> B[Chọn request token chưa hoàn tất]
    B --> C[Kiểm tra ngân sách và chờ limiter]
    C --> D[Gửi attempt có timeout]
    D --> E{Kết quả?}
    E -->|Lỗi tạm trong ngân sách| F[Lập lịch retry cùng token]
    F --> C
    E -->|Lỗi không tiếp tục được| Q[Giữ tiến độ và trạng thái lỗi]
    E -->|Phản hồi đọc được| G[Kiểm tra payload và ngữ cảnh]
    G --> H[Lưu bền trang và metadata]
    H --> I[Đăng ký trang đã hoàn tất và next token]
    I --> J{Còn next theo hợp đồng?}
    J -->|Có| B
    J -->|Không| K[Đối soát và công bố capture]
```

### 9.1. Mã giả khái quát

```text
load capture_state
while capture_state chưa hoàn tất:
    giữ nguyên snapshot và request_token của trang cần đọc
    kiểm tra deadline và ngân sách
    lấy lịch cho phép từ limiter dùng chung
    thực hiện attempt với timeout phù hợp

    nếu lỗi được phép retry:
        cập nhật attempt/metric
        đặt thời điểm sớm nhất mới
        tiếp tục cùng request_token

    nếu lỗi không thể tiếp tục hoặc hết ngân sách:
        lưu trạng thái và bằng chứng phù hợp
        kết thúc/hoãn theo chính sách

    nếu phản hồi đạt điều kiện trang:
        lưu bền payload, metadata và định danh trang ổn định
        xác nhận hoặc tra lại việc lưu khi trạng thái chưa chắc chắn
        cập nhật ledger trang + next token bằng cơ chế phục hồi được
        chỉ chuyển sang token tiếp theo sau ranh giới đó

khi nguồn báo kết thúc:
    kiểm tra phạm vi, đầy đủ và chất lượng bắt buộc
    công bố capture theo giao thức được hỗ trợ
```

Đây là state machine, không phải mã client hoàn chỉnh cho mọi API. Cần triển khai theo driver, kho tiến độ và semantics nguồn cụ thể.

### 9.2. Ledger trang và dữ liệu raw

Một bản ghi tiến độ có thể gồm capture id, snapshot id, dấu nhận diện request token, trạng thái trang, tham chiếu payload, checksum, next token, attempt count và thời điểm liên quan. Quyền/retention áp dụng vì token hoặc payload có thể nhạy cảm.

Có thể giữ token nguyên bản trong nơi bảo vệ để tiếp tục; log thường chỉ cần định danh hoặc biểu diễn đã hạn chế phù hợp. Không in header xác thực vào log lỗi.

### 9.3. Không nhầm trang với sự kiện

Một sự kiện có thể xuất hiện trong nhiều trang/capture theo semantics nguồn. Idempotency lưu trang ngăn một phần kỹ thuật bị đăng ký lại, nhưng không tự chống trùng sự kiện nghiệp vụ.

Downstream cần khóa sự kiện hoặc thực thể/phiên bản phù hợp. Một mã capture mới cho mỗi lần restart không được dùng như bằng chứng mọi dòng đều là thông tin mới.

## 10. Ví dụ thời tuyến phối hợp limiter và retry

### 10.1. Các giả định học tập

Xét bốn trang P1–P4 thuộc một snapshot cố định, mỗi trang có next token đúng hợp đồng. Client có:

- Một request hoạt động tại một thời điểm.
- Hai lần bắt đầu request phải cách nhau ít nhất **2 giây**, tính trên mọi attempt, gồm retry.
- Deadline tuyệt đối của capture là **t = 20 giây** trong mô hình này.
- Phản hồi thành công và phản hồi 429 là tức thời để đơn giản hóa.
- P2 attempt đầu trả 429 tại t = 2 với Retry-After 5 giây.
- P3 attempt đầu bắt đầu t = 9, timeout sau đúng 3 giây, tức t = 12.
- Sau timeout P3, client delay được chọn là 4 giây từ lúc thất bại. Đây là giá trị đã chọn của ví dụ, không thêm jitter ngoài dữ kiện.
- Không có lỗi khác và bỏ qua thời gian lưu/kiểm tra để tính thời tuyến.

### 10.2. Các mốc thực hiện

| Mốc | Thao tác | Kết quả hoặc điều kiện tiếp theo |
|---:|---|---|
| 0 | P1 attempt 1 | Thành công; limiter cho request tiếp từ t = 2 |
| 2 | P2 attempt 1 | 429; nguồn cho thử từ t = 7 |
| 7 | P2 attempt 2 | Thành công; limiter cho tiếp từ t = 9 |
| 9 | P3 attempt 1 | Bắt đầu chờ; timeout tại t = 12 |
| 12 | Phân loại timeout | Backoff client cho thử từ t = 16 |
| 16 | P3 attempt 2 | Thành công; limiter cho tiếp từ t = 18 |
| 18 | P4 attempt 1 | Thành công, hết trang theo hợp đồng |

Sau P2 thất bại, limiter riêng đã cho phép từ t = 4 nhưng Retry-After yêu cầu tới t = 7, nên chọn max là 7. Sau timeout P3, limiter đã cho từ t = 11, nhưng backoff từ t = 12 yêu cầu tới 16.

Có **6 attempt**: 4 lần thành công và 2 lần lỗi. Tất cả đều phải tính vào giới hạn request theo giả định quota của bài. Không lấy số trang 4 làm số request đã phát.

### 10.3. Deadline khác

Nếu deadline là t = 15, không được thực hiện P3 attempt 2 ở t = 16. Cần lưu trạng thái đã hoàn tất P1/P2, giữ trạng thái P3 và hoãn/dừng theo chính sách; không công bố capture đủ bốn trang.

Nếu lưu dữ liệu và kiểm tra cần thời gian trong hệ thống thật, thời gian đó còn phải được tính. Hoàn tất request cuối trước deadline chưa tự chứng minh đầu ra đã công bố đúng hạn.

## 11. Số đo và kiểm tra vận hành

| Số đo | Ý nghĩa |
|---|---|
| Trang đã lưu bền/hoàn tất | Tiến độ kỹ thuật theo capture |
| Request theo trạng thái và attempt | Tải thực, lỗi và chi phí retry |
| Thời gian chờ limiter/Retry-After | Quota có đang chi phối cửa sổ thu thập không? |
| Phân vị thời gian request và timeout | Tín hiệu độ trễ và lựa chọn giới hạn |
| Thời gian còn của cursor/snapshot | Có nguy cơ mất cơ sở tiếp tục không? |
| Số bản ghi nhận và duy nhất | Bản sao và grain nghiệp vụ |
| Capture dở, tuổi capture và backlog | Khả năng theo kịp lịch phục vụ |
| Lỗi schema/miền và dữ liệu cách ly | Phạm vi dữ liệu chưa được sử dụng |
| Độ trễ đầu cuối | Mức phục vụ người dùng sau toàn bộ đường xử lý |

Không dùng tỷ lệ HTTP 2xx làm tỷ lệ dữ liệu đúng hoặc đầy đủ. Một trang 2xx có thể thiếu trường, sai loại dữ liệu hoặc chứa một thông báo lỗi trong body theo giao diện cụ thể.

Các kiểm tra nên gồm snapshot cố định, token lặp, trang ngắn/rỗng có next, cursor hết hạn, 429, timeout, lỗi sau lưu trước checkpoint, payload sai schema và dữ liệu gửi lại. Mỗi phép thử cần trạng thái tiến độ và kết quả dữ liệu kỳ vọng.

## 12. Phối hợp điều phối, Spark, dbt và DataOps

Không phân tán việc gọi API tới rất nhiều task Spark trước khi hiểu quota và snapshot. Có thể thu thập có kiểm soát vào raw rồi dùng Spark để xử lý phân tán phần đã lưu, nếu phù hợp yêu cầu và kiến trúc.

Nếu connector thực hiện API bên trong, cần biết retry, phân trang, đồng thời và timeout của nó. Một lớp bọc không làm mất các giới hạn nguồn; retry lồng có thể vẫn cần được tắt hoặc điều chỉnh có chủ đích.

Bộ điều phối quản lý capture, ngân sách và tiếp tục phạm vi. Các mô hình dbt downstream nên đọc đầu vào đã công bố hoặc giao diện có trạng thái rõ; không coi thư mục đang nhận trang là một lô hoàn chỉnh.

DataOps phiên bản hóa client, schema, cấu hình retry/timeout, quota phân bổ và runbook. Lineage liên kết đầu ra với snapshot/capture và phạm vi API; metadata giữ được cách bắt đầu lại hoặc giải thích thiếu dữ liệu.

## 13. Bài tập thực hành

### 13.1. Đề bài

Dùng đúng thời tuyến ở phần 10. Trả lời:

1. Vì sao P2 không được retry ở t = 4 dù limiter đã cho phép?
2. Vì sao P3 retry tại t = 16 thay vì t = 11 hoặc t = 13?
3. Có bao nhiêu request attempt và bao nhiêu trang hoàn tất ở deadline t = 20 theo giả định?
4. Nếu deadline đổi sang t = 15, capture có hoàn tất không và nên giữ trạng thái gì?
5. Nếu P2 attempt 2 đã lưu payload nhưng lỗi trước cập nhật ledger, điều gì phải được bảo đảm khi tiếp tục?
6. API trả trang rỗng có next token; có được dừng ngay không?
7. Nếu endpoint tạo export có tác động mà timeout, vì sao không tự gửi lại một request với idempotency key mới?
8. Nêu ba trường hợp mà retry không sửa được nguyên nhân.

### 13.2. Phần tự đối chiếu

**Câu 1:** Retry-After yêu cầu 5 giây sau phản hồi t = 2, tức t = 7. Phải thỏa cả limiter và mốc nguồn, chọn thời điểm không sớm hơn 7.

**Câu 2:** P3 chưa được xác định timeout cho tới t = 12; backoff client 4 giây tính từ đó cho mốc 16. Limiter đã hết chờ không có nghĩa backoff hết. Không cộng tùy ý một giây hoặc dùng mốc bắt đầu request thay mốc thất bại khi quy tắc đã nói khác.

**Câu 3:** Có 6 attempt, 4 trang hoàn tất theo các giả định bỏ qua thời gian lưu/kiểm tra. P4 thành công lúc t = 18. Đánh giá sản xuất phải tính những phần thời gian bị bỏ khỏi mô hình.

**Câu 4:** Chưa hoàn tất. Không thử P3 lúc 16 sau deadline 15. P1/P2 đã có dữ liệu/trạng thái hoàn tất theo mô hình; P3 chưa hoàn tất và P4 chưa đọc. Lưu đủ thông tin tiếp tục hoặc khởi động lại capture theo semantics snapshot; không tự công bố phạm vi đủ.

**Câu 5:** Tra hoặc ghi lại cùng định danh trang theo cơ chế phục hồi để không bỏ trang và không đăng ký/cộng dữ liệu hai lần. Chỉ tiến cursor khi phần đó đã được xác nhận lưu bền và ledger có thể phục hồi. Downstream vẫn cần chống bản sao nghiệp vụ nếu chúng xuất hiện ở nhiều trang/capture.

**Câu 6:** Chỉ dừng nếu hợp đồng nói trang đó là cuối. Nếu next token vẫn có nghĩa còn tiếp, phải tiếp tục theo giao thức, đồng thời kiểm soát không tiến/vòng lặp và deadline. Không tự chọn điều kiện page-size thay nguồn.

**Câu 7:** Server có thể đã tạo export trước khi phản hồi mất. Khóa mới có thể bị coi là thao tác mới và tạo thêm export. Cần dùng định danh ổn định hoặc cách tra trạng thái theo giao thức hỗ trợ cho cùng thao tác.

**Câu 8:** Quyền không đủ, endpoint/tham số không hợp lệ, schema đổi, cursor đã hết hạn không thể dùng lại hoặc dữ liệu ngoài miền nghiệp vụ. Cần sửa/định tuyến/làm rõ nguyên nhân; không lặp request vô hạn để làm task tiếp tục.

## 14. Câu hỏi tự kiểm tra

- Vì sao cursor pagination chưa tự chứng minh snapshot nhất quán?
- Hạn mức theo tài khoản làm thay đổi thiết kế nhiều worker như thế nào?
- Tổng request thực tế có thể khác số trang thành công vì những lớp retry nào?
- Đặt timeout riêng cho kết nối/đọc đã đủ giới hạn thời gian toàn lô chưa?
- Khi nào một trang lưu bền nhưng chưa công bố vẫn có thể được phục hồi mà không đọc lại nguồn?
- Cần giữ bằng chứng gì để từ một bảng cuối truy về snapshot, trang và schema API đã dùng?

Client API đáng tin cần quản lý đồng thời dữ liệu, tiến độ và thời gian. Khi phân trang theo đúng phạm vi, quota được điều tiết chung, retry có ngân sách và checkpoint giữ được dữ liệu bền, nhóm có thể thu thập có kiểm soát, phục hồi sau lỗi và công bố đầu vào với bằng chứng rõ ràng.