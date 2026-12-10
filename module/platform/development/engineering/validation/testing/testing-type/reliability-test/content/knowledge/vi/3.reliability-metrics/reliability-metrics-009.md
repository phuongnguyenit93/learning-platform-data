# Độ trễ đuôi, dữ liệu sai và các lỗi bị che bởi tỷ lệ thành công tổng hợp

Một dịch vụ có thể báo tỷ lệ request thành công rất cao nhưng người dùng vẫn gặp trải nghiệm kém: một nhóm request phải chờ nhiều giây, một tenant bị lỗi liên tục, hoặc hệ thống trả HTTP 200 nhưng nội dung đã cũ hay sai. Những vấn đề này thường biến mất khi nhóm chỉ nhìn vào số trung bình hoặc một tỷ lệ thành công tổng hợp.

Trong kiểm thử độ tin cậy, cần quan sát phân phối độ trễ, các request ở phần đuôi, kết quả nghiệp vụ và tính đúng đắn của dữ liệu. Bài học thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, nơi các chỉ số được dùng để đánh giá SLI/SLO, phát hiện suy giảm khi chạy dài hạn, kiểm tra lỗi dependency, quá tải, failover và bằng chứng phục hồi theo RTO/RPO.

## 1. Vì sao tỷ lệ thành công tổng hợp có thể gây hiểu nhầm

Một chỉ số tổng hợp nén nhiều nhóm người dùng, endpoint, vùng triển khai và loại giao dịch thành một con số. Việc tổng hợp hữu ích để theo dõi xu hướng chung, nhưng có thể che khuất một nhóm nhỏ đang chịu lỗi nghiêm trọng.

Ví dụ, trong một cửa sổ có 100.000 request, 99.900 request thành công và 100 request thất bại. Tỷ lệ thành công tổng thể là 99,9%. Nếu cả 100 request lỗi đều thuộc một tenant có khối lượng thấp nhưng luồng nghiệp vụ quan trọng, tenant đó có thể đang mất dịch vụ hoàn toàn trong khi dashboard tổng vẫn xanh. Tương tự, nếu tất cả request đều trả mã 2xx nhưng một nhóm người dùng nhận dữ liệu sai, tỷ lệ HTTP thành công không phát hiện được vấn đề.

Các nguyên nhân thường gặp khiến chỉ số tổng hợp đánh giá thấp rủi ro:

- **Lệch phân bố tải:** lưu lượng lớn từ một endpoint hoặc tenant che lấp lỗi ở endpoint hoặc tenant khác.
- **Dùng trung bình:** nhiều request rất nhanh kéo trung bình xuống dù một nhóm nhỏ có độ trễ rất cao.
- **Chỉ đếm mã phản hồi:** HTTP 200 không chứng minh thao tác nghiệp vụ hoàn tất đúng hoặc dữ liệu trả về còn mới.
- **Loại bỏ request lỗi khỏi mẫu latency:** timeout hoặc request bị hủy có thể không được đưa vào phân phối độ trễ, khiến percentile trông tốt hơn thực tế.
- **Retry che lỗi ban đầu:** lần thử cuối thành công khiến dashboard ghi nhận thành công, trong khi người dùng phải chờ lâu và hệ thống chịu thêm tải.
- **Gộp nhiều phạm vi:** kết quả tốt ở vùng này có thể bù cho vùng khác đang suy giảm nghiêm trọng.

Vì vậy, một SLI đáng tin cậy phải trả lời được hai câu hỏi: dịch vụ có hoàn thành đúng hành trình người dùng không, và chất lượng của hành trình đó phân bố ra sao giữa các request, người dùng, tenant và vùng?

## 2. Hiểu độ trễ đuôi và các percentile

Độ trễ của request thường không phân bố đều. Phần lớn request có thể hoàn tất nhanh, nhưng một số ít phải chờ lâu do tranh chấp tài nguyên, hàng đợi, garbage collection, I/O, mạng hoặc dependency chậm. Các request chậm ở phần cuối phân phối được gọi là **tail latency** (độ trễ đuôi).

Các percentile phổ biến:

| Chỉ số | Cách hiểu | Câu hỏi vận hành |
|---|---|---|
| p50 | 50% quan sát có độ trễ bằng hoặc thấp hơn giá trị này | Trải nghiệm điển hình ở mức trung vị ra sao? |
| p90 | 90% quan sát bằng hoặc thấp hơn giá trị này | Nhóm chậm hơn mức phổ biến có đang tăng không? |
| p95 | 95% quan sát bằng hoặc thấp hơn giá trị này | Độ trễ của nhóm 5% chậm nhất đang ở mức nào? |
| p99 | 99% quan sát bằng hoặc thấp hơn giá trị này | Nhóm 1% chậm nhất có vượt ngưỡng trải nghiệm không? |
| p99.9 | 99,9% quan sát bằng hoặc thấp hơn giá trị này | Có những đợt chậm rất hiếm nhưng gây ảnh hưởng lớn không? |

Giả sử p50 là 80 ms, p95 là 250 ms và p99 là 2.400 ms. Phần lớn request phản hồi nhanh, nhưng 1% request chậm hơn khoảng 2,4 giây. Nếu hành trình đó là xác nhận thanh toán hoặc lưu biểu mẫu, nhóm người dùng rơi vào phần đuôi có thể cảm nhận dịch vụ bị treo.

Percentile không phải tỷ lệ thành công. p99 bằng 2.400 ms có nghĩa là 99% mẫu nằm ở hoặc dưới mức đó theo cách tính percentile được chọn; nó không nói rằng 99% request hoàn tất đúng. Cần đọc percentile cùng số lượng mẫu, tỷ lệ lỗi, timeout và kết quả nghiệp vụ. Ở lưu lượng thấp, một vài quan sát có thể làm p99 biến động mạnh; vì vậy phải ghi rõ cửa sổ thời gian và số mẫu tối thiểu.

Không nên chỉ theo dõi p50. Median có thể giữ ổn định trong lúc p99 tăng nhanh do hàng đợi hoặc một dependency bị nghẽn. Ngược lại, một p99 đơn lẻ ở lưu lượng rất thấp cũng không đủ để kết luận hệ thống đã suy giảm kéo dài. Cần xem phân phối theo thời gian và theo từng nhóm request.

## 3. Độ trễ đuôi lan truyền qua các dependency

Trong hệ thống phân tán, một request người dùng có thể gọi nhiều dịch vụ. Độ trễ của các bước tuần tự được cộng dồn; với các lời gọi song song, thời gian hoàn tất thường phụ thuộc vào lời gọi chậm nhất. Vì vậy, một dependency có phần đuôi chậm có thể làm độ trễ của toàn bộ hành trình tăng mạnh.

Ví dụ, trang tổng quan gọi song song 20 dịch vụ để lấy các thành phần dữ liệu. Nếu mỗi dịch vụ có 99% khả năng hoàn tất trong ngưỡng mục tiêu và các độ trễ độc lập, xác suất tất cả 20 lời gọi cùng nằm trong ngưỡng chỉ khoảng `0,99^20`, tức xấp xỉ 81,8%. Xác suất có ít nhất một lời gọi vượt ngưỡng là khoảng 18,2%. Đây là ví dụ toán học minh họa giả định độc lập; trong thực tế các lỗi có thể tương quan do cùng phụ thuộc hạ tầng hoặc tải.

```mermaid
flowchart TD
    U[Request của người dùng] --> G[API tổng hợp]
    G --> A[Dịch vụ A: nhanh]
    G --> B[Dịch vụ B: nhanh]
    G --> C[Dịch vụ C: chậm ở phần đuôi]
    G --> D[Dịch vụ D: nhanh]
    A --> R[Phản hồi tổng hợp]
    B --> R
    C --> R
    D --> R
    C -. giữ request chờ lâu .-> R
```

Một số nguồn tail latency thường gặp:

- Hàng đợi tăng khi tốc độ đến cao hơn khả năng xử lý trong một khoảng thời gian.
- Connection pool hoặc thread pool cạn khiến request phải chờ tài nguyên.
- Garbage collection, page fault, disk I/O hoặc tác vụ nền tạo ra khoảng dừng không đều.
- Một node có cấu hình hoặc tải khác biệt trở thành điểm nóng.
- Retry đồng loạt làm tăng số lần gọi đúng lúc dependency đang suy giảm.
- Fan-out nhiều lời gọi khiến xác suất gặp ít nhất một lời gọi chậm tăng lên.
- Network retransmission, DNS, TLS handshake hoặc kết nối mới làm một số request chậm bất thường.

Khi điều tra, hãy lần theo trace từ hành trình người dùng đến từng span. So sánh thời gian chờ trong queue, thời gian xử lý tại service và thời gian chờ dependency. Một endpoint chậm không nhất thiết xử lý chậm bên trong; nó có thể dành phần lớn thời gian chờ một thành phần khác.

## 4. Những sai lệch thường gặp khi đo latency

Số liệu chỉ có ích nếu cách thu thập không loại bỏ chính những request cần quan sát.

**Chỉ dùng trung bình.** Trung bình cộng có thể che phần đuôi. Hãy lưu histogram hoặc phân phối đủ chi tiết để tính p50, p95, p99 theo cửa sổ và theo nhóm. Không lấy trung bình các percentile của từng instance để tạo percentile toàn hệ thống; percentile không có tính cộng gộp theo cách đó. Nên gộp histogram tương thích hoặc dữ liệu quan sát gốc rồi tính percentile trên tập hợp phù hợp.

**Bỏ qua timeout và request bị hủy.** Nếu chỉ tính latency của request hoàn tất, các request chờ đến timeout có thể biến mất khỏi mẫu. Khi đó p99 của request hoàn tất có thể giảm đúng lúc trải nghiệm đang tệ hơn. Hãy đo riêng số lượng và tỷ lệ timeout, cancellation, deadline exceeded; tính chúng là kết quả không đạt theo định nghĩa SLI phù hợp. Có thể ghi nhận thời gian đến timeout như một quan sát bị kiểm duyệt, nhưng không được diễn giải nó như một request thành công có latency thấp.

**Dùng load test kiểu đóng mà không kiểm tra coordinated omission.** Một bộ tạo tải kiểu closed-loop gửi request tiếp theo sau khi request trước hoàn tất. Khi hệ thống chậm, tốc độ gửi tự giảm; bộ tạo tải vì thế không tạo đủ request trong thời gian hệ thống đang nghẽn và đánh giá thấp thời gian chờ mà tải đến liên tục sẽ gặp. Đây là hiện tượng thường gọi là *coordinated omission*. Với mục tiêu mô phỏng lưu lượng đến độc lập, dùng lịch gửi open-loop hoặc tốc độ đến cố định, ghi lại độ trễ từ thời điểm request đáng lẽ được gửi, đồng thời theo dõi request bị trễ ngay ở phía bộ tạo tải.

**Đo từ bên trong nhưng bỏ qua thời gian người dùng chờ.** Thời gian xử lý trong server có thể thấp hơn nhiều so với thời gian từ lúc người dùng gửi thao tác đến khi nhận kết quả. Cần phân biệt end-to-end latency, server processing time, queue wait và dependency time.

**Lấy mẫu trace quá thưa.** Sampling có thể bỏ lỡ các request hiếm nhưng rất chậm. Metrics histogram nên giữ được phân phối ở quy mô lớn; trace có thể được lấy mẫu có ưu tiên cho request lỗi, chậm hoặc vượt ngưỡng để hỗ trợ điều tra. Cần ghi rõ sampling policy vì trace mẫu không đại diện đầy đủ cho toàn bộ phân phối.

**Gộp cửa sổ quá dài.** Một giờ số liệu có thể làm mờ một đợt suy giảm kéo dài năm phút. Theo dõi các cửa sổ ngắn để phát hiện sự cố nhanh và cửa sổ dài để đánh giá SLO; luôn hiển thị số mẫu và phạm vi thời gian.

## 5. Tỷ lệ thành công có thể che lỗi nghiệp vụ và dữ liệu sai

Một response thành công ở tầng giao thức không đồng nghĩa kết quả đúng ở tầng nghiệp vụ. Dịch vụ có thể trả HTTP 200 nhưng dữ liệu bị cũ, thiếu, trùng, sai thứ tự hoặc thuộc sai phạm vi người dùng. Những lỗi này thường không tạo exception và khó phát hiện nếu chỉ đếm mã phản hồi.

| Dạng sai lệch | Ví dụ | Tác động có thể xảy ra | Cách xác minh |
|---|---|---|---|
| Dữ liệu cũ (stale) | Replica hoặc cache chưa nhận cập nhật mới | Người dùng thấy trạng thái cũ, ra quyết định dựa trên dữ liệu lỗi thời | Đo tuổi dữ liệu, replication lag, kiểm tra read-after-write |
| Dữ liệu thiếu | Một phần kết quả bị bỏ khi dependency lỗi nhưng API vẫn trả 200 | Báo cáo hoặc màn hình không phản ánh đủ bản ghi | Đối chiếu số lượng, tổng kiểm soát và completeness rule |
| Dữ liệu trùng | Retry tạo hai đơn hoặc hai giao dịch | Tính tiền hoặc xử lý nghiệp vụ hai lần | Đối soát khóa nghiệp vụ, idempotency key và unique constraint |
| Sai thứ tự | Event đến muộn ghi đè trạng thái mới | Trạng thái quay lùi hoặc luồng xử lý sai | Kiểm tra sequence/version và quy tắc cập nhật đơn điệu |
| Dữ liệu bị biến đổi sai | Làm tròn, chuyển đổi đơn vị hoặc mapping sai | Số tiền, số lượng hoặc kết quả tính toán không đúng | Kiểm tra invariant, checksum hoặc đối chiếu nguồn chuẩn |
| Sai phạm vi truy cập | Cache dùng chung khóa không chứa tenant hoặc quyền | Người dùng thấy dữ liệu không thuộc mình | Kiểm thử cách ly tenant và authorization ở cả đường fallback |
| Ghi nhận không bền vững | API ACK trước khi dữ liệu được lưu an toàn | Bản ghi biến mất sau restart hoặc failover | Đối chiếu các thao tác đã ACK với dữ liệu sau phục hồi |

Tính đúng đắn phải được kiểm tra bằng quy tắc nghiệp vụ và invariant, không chỉ bằng schema hoặc mã HTTP. Ví dụ, một đơn hàng có thể hợp lệ về cấu trúc JSON nhưng tổng tiền không bằng tổng các dòng hàng; một trạng thái giao dịch có thể đúng enum nhưng không có bản ghi thanh toán tương ứng.

Với hệ thống eventual consistency, dữ liệu có thể tạm thời khác nhau giữa các replica theo thiết kế. Điều cần xác định là giới hạn được phép: loại dữ liệu nào có thể trễ, độ trễ tối đa, thao tác nào cần read-after-write, và điều kiện nào buộc phải đọc từ nguồn có thẩm quyền. Một bài kiểm thử cần phân biệt độ trễ nhất quán được cho phép với sai lệch không thể tự hội tụ.

## 6. Thiết kế SLI nhiều chiều

Không có một chỉ số đơn lẻ mô tả đầy đủ độ tin cậy. Một nhóm SLI nên kết hợp khả năng hoàn thành hành trình, độ trễ, tính đúng đắn, độ mới dữ liệu và độ bền của thao tác ghi.

| Chiều đo | Ví dụ định nghĩa SLI | Lỗi bị bỏ sót nếu không đo |
|---|---|---|
| Kết quả nghiệp vụ | Tỷ lệ thao tác hợp lệ hoàn tất đúng kết quả | HTTP 2xx nhưng thao tác không hoàn thành |
| Tail latency | p95/p99 end-to-end của hành trình, kèm timeout | Nhóm nhỏ người dùng phải chờ rất lâu |
| Tính đúng đắn | Tỷ lệ kết quả vượt qua invariant và đối soát | Dữ liệu sai nhưng phản hồi vẫn thành công |
| Độ mới dữ liệu | Phân phối tuổi dữ liệu hoặc replication lag | Cache/replica phục vụ dữ liệu cũ |
| Độ bền | Tỷ lệ ghi đã ACK còn tồn tại sau phục hồi | Mất dữ liệu sau restart hoặc failover |
| Phạm vi ảnh hưởng | SLI phân theo tenant, region, endpoint và phiên bản | Một nhóm nhỏ bị lỗi bị số liệu tổng che lấp |

Một SLI phải có tử số, mẫu số, đơn vị, cửa sổ thời gian, bộ lọc request hợp lệ và chính sách xử lý timeout. Ví dụ, “tỷ lệ checkout thành công” cần định nghĩa rõ một checkout được coi là thành công khi nào: chỉ khi API trả 2xx, khi đơn hàng được tạo, hay khi đơn hàng và giao dịch thanh toán đã khớp? Định nghĩa khác nhau sẽ cho kết quả khác nhau.

SLO được đặt cho từng SLI trong một cửa sổ cụ thể. Có thể đặt mục tiêu cho tỷ lệ hành trình hoàn tất đúng, p99 latency và giới hạn độ mới dữ liệu. Những yêu cầu không thể thỏa hiệp như cách ly tenant hoặc không mất ghi đã xác nhận nên được mô tả thành invariant/điều kiện bắt buộc, không nên chỉ biểu diễn bằng một percentile cho phép một tỷ lệ nhỏ dữ liệu sai.

Phân tích theo nhiều chiều giúp tìm nhóm bị ảnh hưởng: endpoint, tenant, vùng, loại thiết bị, phiên bản ứng dụng, node, dependency và loại thao tác. Tuy nhiên, tránh tạo quá nhiều chiều không có mục đích vì cardinality cao có thể làm hệ thống metrics tốn tài nguyên. Chọn các chiều có khả năng dẫn đến hành động điều tra hoặc bảo vệ người dùng.

## 7. Quy trình kiểm thử độ trễ đuôi và lỗi bị che khuất

Một quy trình kiểm thử có thể thực hiện theo các bước sau:

1. **Chọn hành trình và hợp đồng.** Xác định thao tác người dùng, kết quả đúng, timeout, ngưỡng latency, độ mới dữ liệu và các invariant. Ghi lại SLO hiện hành và phạm vi người dùng cần quan sát.
2. **Thiết lập baseline.** Chạy tải đại diện trong điều kiện ổn định; thu histogram latency, tỷ lệ timeout, kết quả nghiệp vụ, replication lag và phân bố theo tenant/region. Lưu số mẫu và cấu hình đo.
3. **Tạo tải có kiểm soát.** Dùng tốc độ đến gần với mô hình thực tế; tăng dần tải và quan sát lúc p95/p99 bắt đầu tăng, queue hình thành hoặc error budget tiêu thụ nhanh. Kiểm tra cả tải đều và burst.
4. **Tạo điều kiện gây tail latency.** Làm chậm một dependency, giới hạn connection pool, tạo contention hoặc tăng độ trễ mạng ở môi trường thử nghiệm. Theo dõi thời gian chờ tại từng span và ảnh hưởng lên hành trình end-to-end.
5. **Kiểm tra lỗi bị che.** Tiêm timeout, retry, partial response hoặc replica lag; xác minh request bị lỗi không biến mất khỏi SLI, retry không che latency người dùng và response 2xx vẫn được kiểm tra tính đúng đắn.
6. **Kiểm tra kéo dài và phục hồi.** Duy trì tải đủ lâu để quan sát xu hướng tích lũy, sau đó loại bỏ fault. Đo thời gian SLI trở lại ngưỡng, queue drain, dữ liệu hội tụ và đối soát bản ghi.
7. **Lưu bằng chứng.** Giữ cấu hình workload, timestamp, histogram, trace mẫu, log có correlation ID, trạng thái dependency, dữ liệu đối soát và kết luận pass/fail theo tiêu chí đã định.

Không nên thay đổi nhiều yếu tố cùng lúc trong lượt đầu nếu mục tiêu là tìm nguyên nhân. Sau khi hiểu từng cơ chế, có thể kết hợp tải cao với dependency chậm hoặc failover để kiểm tra tương tác. Mọi thử nghiệm cần có phạm vi, điều kiện dừng và quy trình phục hồi được xác định trước.

## 8. Ví dụ thực hành: dashboard có p99 cao và dữ liệu cũ

Giả sử một dashboard gọi nhiều dịch vụ để tổng hợp số dư, đơn hàng và số liệu sử dụng. Dashboard thường trả về trong 300 ms, nhưng một số phiên mất 5 giây. Đồng thời, người dùng phản ánh số dư đôi lúc không phản ánh giao dịch vừa hoàn tất. Dashboard giám sát hiện hiển thị tỷ lệ HTTP 2xx là 99,99%.

Điều tra cho thấy hai vấn đề riêng biệt:

- Một dịch vụ báo cáo có hàng đợi tăng khi batch job chạy. Các lời gọi tổng hợp phải chờ dịch vụ này, làm p99 end-to-end tăng dù p50 gần như không đổi.
- Một số request đọc từ replica có replication lag. API vẫn trả 200 với dữ liệu hợp lệ về cấu trúc nhưng chưa phản ánh giao dịch mới.

Thiết kế kiểm thử:

1. Ghi baseline p50/p95/p99, tỷ lệ timeout, độ sâu queue và tuổi dữ liệu theo từng nguồn.
2. Chạy tải dashboard ổn định rồi kích hoạt batch job để quan sát tác động lên queue và tail latency.
3. Tăng replication lag có kiểm soát, tạo một giao dịch có version xác định và đo thời gian đến khi dashboard nhìn thấy version đó.
4. So sánh phản hồi API với nguồn dữ liệu có thẩm quyền; xác minh dashboard không hiển thị trạng thái mới hơn dữ liệu thực hoặc gắn nhãn thời điểm cập nhật không đúng.
5. Khôi phục dependency, chờ queue giảm và replica hội tụ; đo thời gian đến khi p99 và độ mới dữ liệu trở lại SLO.

Tiêu chí pass cần bao gồm cả latency lẫn correctness. Nếu p99 đạt ngưỡng nhưng dashboard vẫn hiển thị số dư cũ quá giới hạn, bài test vẫn fail. Nếu dữ liệu hội tụ nhưng một tenant tiếp tục có p99 vượt ngưỡng, kết quả cũng chưa đạt.

## 9. Mẫu định nghĩa SLI và bằng chứng

Mẫu dưới đây minh họa cách ghi rõ một chỉ số để có thể tái sử dụng trong dashboard và test. Các giá trị ngưỡng phải được chủ dịch vụ phê duyệt theo cam kết thực tế.

```yaml
reliability_sli:
  journey: account-dashboard
  population:
    request_class: valid-user-requests
    dimensions:
      - region
      - tenant_tier
      - application_version
  outcome:
    success_condition: business_result_matches_authoritative_state
    timeouts_count_as: unsuccessful
  latency:
    measurement: end_to_end
    percentiles:
      - p50
      - p95
      - p99
    histogram_buckets: approved_latency_boundaries
  data_quality:
    max_data_age: approved_limit
    required_invariants:
      - tenant_isolation
      - confirmed_write_is_preserved
  objective:
    success_rate: approved_slo
    p99_limit: approved_latency_target
    evaluation_window: approved_window
  evidence:
    - request_metrics_and_timeouts
    - distributed_traces
    - replication_lag
    - business_data_reconciliation
```

Khi báo cáo kết quả, nên nêu cả giá trị tổng thể lẫn phân nhóm quan trọng. Ví dụ: “p99 toàn hệ thống là 900 ms, nhưng tenant nhóm B có p99 là 4,2 giây trong 12 phút; 0,4% request của nhóm này timeout. Các request 2xx được đối soát và không phát hiện sai lệch dữ liệu.” Cách báo cáo này cho thấy rõ phạm vi, thời lượng và loại ảnh hưởng hơn một câu “99,9% thành công”.

## 10. Đọc kết quả và tránh kết luận sai

- **p99 thấp nghĩa là mọi người dùng đều nhanh.** Percentile vẫn cho phép một phần quan sát nằm ngoài ngưỡng; cần kiểm tra nhóm nhỏ, tenant và vùng riêng.
- **Tỷ lệ HTTP 2xx cao nghĩa là nghiệp vụ thành công.** Phải kiểm tra kết quả cuối, invariant và dữ liệu có thẩm quyền.
- **Request timeout không xuất hiện trong histogram nên không ảnh hưởng latency.** Timeout là kết quả không đạt và cần được theo dõi riêng hoặc tích hợp vào định nghĩa SLI.
- **Retry thành công nghĩa là không có sự cố.** Retry có thể che lỗi lần đầu, tăng latency end-to-end và khuếch đại tải; hãy đo số lần thử và thời gian tổng.
- **Có thể lấy trung bình p99 của các node.** Percentile không cộng gộp theo cách đó; hãy gộp histogram hoặc dữ liệu quan sát phù hợp.
- **Một trace chậm đại diện cho toàn bộ hệ thống.** Trace giúp giải thích nguyên nhân, nhưng cần metrics và số lượng mẫu để xác định phạm vi.
- **Dữ liệu hợp lệ về schema là dữ liệu đúng.** Cần kiểm tra quan hệ nghiệp vụ, độ mới, thứ tự, tính duy nhất và quyền truy cập.
- **Endpoint đã khỏe lại nghĩa là phục hồi hoàn tất.** Phải xác minh p95/p99, tỷ lệ lỗi, queue, replica lag và đối soát dữ liệu trở lại mục tiêu.

Kết quả reliability testing có giá trị khi chỉ ra được ai bị ảnh hưởng, hành trình nào chậm hoặc sai, vấn đề xuất hiện trong điều kiện nào, mức độ và thời lượng ra sao, cùng bằng chứng cho thấy hệ thống đã phục hồi. Kết hợp tail latency, kết quả nghiệp vụ và chất lượng dữ liệu giúp phát hiện các lỗi mà tỷ lệ thành công tổng hợp thường che khuất, từ đó đặt SLI/SLO và tiêu chí kiểm thử sát với trải nghiệm thực tế.
