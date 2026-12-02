# Chẩn đoán theo giả thuyết: thu bằng chứng, cô lập lớp lỗi và kiểm chứng

Khi một hệ thống chậm, trả lỗi hoặc ngừng phản hồi, biểu hiện người dùng nhìn thấy thường chỉ là điểm cuối của một chuỗi nguyên nhân. Một yêu cầu web hết thời gian chờ có thể bắt nguồn từ ứng dụng xử lý lâu, luồng bị kẹt, hàng đợi quá tải, kết nối mạng không ổn định, bộ nhớ cạn hoặc dịch vụ phụ thuộc phản hồi chậm. Khởi động lại thành phần đang báo lỗi đôi khi làm triệu chứng biến mất, nhưng cũng có thể xóa dấu vết cần thiết để tìm nguyên nhân.

Chẩn đoán theo giả thuyết là cách điều tra có trình tự: mô tả chính xác triệu chứng, đưa ra một giả thuyết có thể kiểm tra, thu thập bằng chứng ở các lớp liên quan, loại trừ những khả năng không phù hợp và thực hiện phép kiểm chứng. Cách làm này biến hoạt động xử lý sự cố từ việc thử nhiều thao tác theo cảm tính thành quá trình suy luận dựa trên dữ liệu.

## 1. Phân biệt triệu chứng, giả thuyết và nguyên nhân

Ba khái niệm này có vai trò khác nhau:

- **Triệu chứng** là điều quan sát được, chẳng hạn tỷ lệ yêu cầu lỗi tăng, độ trễ p95 tăng hoặc một tiến trình thường xuyên bị dừng.
- **Giả thuyết** là lời giải thích tạm thời có thể kiểm tra, chẳng hạn hàng đợi kết nối cơ sở dữ liệu đã đầy khiến yêu cầu phải chờ.
- **Nguyên nhân gốc** là điều kiện hoặc cơ chế thực sự tạo ra sự cố, được xác nhận bằng bằng chứng và phép kiểm chứng phù hợp.

Một giả thuyết tốt phải dự đoán được điều gì sẽ xuất hiện nếu nó đúng. Ví dụ: nếu hàng đợi kết nối cơ sở dữ liệu là nút thắt, thời gian chờ lấy kết nối sẽ tăng cùng lúc với độ trễ yêu cầu; số kết nối đang sử dụng sẽ tiến gần giới hạn; trong khi thời gian thực thi truy vấn có thể vẫn bình thường. Nếu các quan sát này không xuất hiện, cần điều chỉnh hoặc loại bỏ giả thuyết.

Không nên xem hai sự kiện xảy ra cùng thời điểm là bằng chứng đủ để kết luận quan hệ nhân quả. Một đợt triển khai mới và một đợt tăng độ trễ có thể liên quan, nhưng cũng có thể cùng chịu ảnh hưởng từ lưu lượng tăng hoặc một dịch vụ phụ thuộc gặp vấn đề. Chẩn đoán cần tìm được cơ chế giải thích mối liên hệ đó.

## 2. Dùng tín hiệu quan sát để tạo bức tranh về hệ thống

Observability là khả năng suy luận trạng thái bên trong của hệ thống từ những dữ liệu mà hệ thống phát ra. Ba nhóm tín hiệu thường dùng là metrics, logs và traces. Sự kiện vận hành như triển khai phiên bản mới, thay đổi cấu hình, khởi động lại hoặc chuyển vùng cũng cung cấp mốc thời gian quan trọng.

| Tín hiệu | Trả lời câu hỏi | Ví dụ sử dụng |
|---|---|---|
| Metrics (chỉ số) | Điều gì đang thay đổi, thay đổi bao nhiêu và kéo dài bao lâu? | Độ trễ p50/p95/p99, thông lượng, tỷ lệ lỗi, CPU, bộ nhớ, độ dài hàng đợi |
| Logs (nhật ký) | Thành phần đã ghi nhận sự kiện hoặc lỗi cụ thể nào? | Lỗi kết nối, thời gian chờ, mã lỗi, trạng thái xử lý một yêu cầu |
| Traces (dấu vết phân tán) | Một yêu cầu đi qua những thành phần nào và mất thời gian ở đâu? | Thời gian tại gateway, ứng dụng, truy vấn cơ sở dữ liệu và dịch vụ bên ngoài |
| Events (sự kiện) | Có thay đổi vận hành nào trùng với thời điểm triệu chứng xuất hiện? | Deploy, đổi cấu hình, autoscaling, failover, restart |

Metrics cho thấy xu hướng và phạm vi ảnh hưởng. Với độ trễ, giá trị trung bình có thể che khuất nhóm yêu cầu chậm; vì vậy cần xem thêm các phân vị như p95 hoặc p99. Khi đọc biểu đồ, phải xét cả khoảng thời gian, số lượng mẫu và lưu lượng: một tỷ lệ lỗi tăng từ 1% lên 10% có ý nghĩa khác nhau nếu số yêu cầu lần lượt là 10 và 100.000.

Logs bổ sung chi tiết của từng sự kiện. Nhật ký có cấu trúc giúp lọc theo thời gian, thành phần, mức độ nghiêm trọng và mã tương quan. Một bản ghi hữu ích thường có timestamp, tên dịch vụ, môi trường, loại sự kiện, kết quả và `trace_id` hoặc `request_id` khi có thể liên kết với một yêu cầu. Không ghi mật khẩu, token, khóa bí mật hoặc dữ liệu cá nhân không cần thiết vào log.

Traces nối các thao tác thành một đường đi của yêu cầu. Mỗi span biểu diễn một công đoạn và có thể chứa thời gian bắt đầu, thời lượng, trạng thái cùng quan hệ cha-con. Trace giúp phân biệt thời gian ứng dụng thực thi với thời gian chờ mạng, chờ khóa, chờ lấy kết nối hoặc chờ dịch vụ phụ thuộc. Nếu trace không được truyền xuyên suốt các dịch vụ, cần ghi nhận khoảng trống đó thay vì kết luận rằng thành phần không xuất hiện trong trace là không có vấn đề.

Các tín hiệu chỉ có giá trị khi đặt trong ngữ cảnh. Cần biết phiên bản phần mềm, cấu hình, môi trường, vùng triển khai, tải thực tế và mốc thời gian. Đồng hồ giữa các máy lệch nhau có thể làm sai thứ tự sự kiện; hệ thống phân tán cần đồng bộ thời gian và vẫn phải thận trọng khi so sánh timestamp giữa các nút.

Một log có cấu trúc có thể trông như sau:

```json
{
  "timestamp": "2026-11-29T10:15:32.418Z",
  "service": "checkout-api",
  "level": "WARN",
  "event": "connection_acquire_slow",
  "wait_ms": 1840,
  "pool_in_use": 40,
  "pool_limit": 40,
  "trace_id": "8f2a..."
}
```

Đây là ví dụ minh họa cho cách biểu diễn sự kiện; giá trị trong log cần được đối chiếu với metrics và trace trước khi kết luận. Không nên đưa `trace_id`, `request_id` hoặc mã người dùng có số lượng giá trị rất lớn thành nhãn của metrics, vì điều đó làm tăng cardinality và có thể khiến hệ thống giám sát tốn nhiều bộ nhớ, dung lượng lưu trữ.

## 3. Chuyển triệu chứng thành giả thuyết có thể kiểm tra

Trước khi tìm nguyên nhân, hãy mô tả sự cố bằng những thuộc tính có thể quan sát:

1. **Điều gì xảy ra?** Nêu chỉ số hoặc hành vi cụ thể, ví dụ p95 tăng từ 300 ms lên 2 giây, thay vì chỉ ghi “dịch vụ chậm”.
2. **Ảnh hưởng đến đâu?** Xác định dịch vụ, endpoint, nhóm người dùng, vùng, máy hoặc phiên bản bị ảnh hưởng; tìm một nhóm tương tự nhưng không bị ảnh hưởng để đối chiếu.
3. **Bắt đầu khi nào?** Xác định thời điểm đầu tiên có bằng chứng, diễn biến trước và sau đó, cùng các thay đổi vận hành gần thời điểm này.
4. **Điều kiện nào có thể giải thích triệu chứng?** Viết giả thuyết theo dạng “Nếu X là nguyên nhân, ta sẽ quan sát thấy Y”.
5. **Bằng chứng nào có thể bác bỏ giả thuyết?** Xác định trước dấu hiệu khiến giả thuyết không còn phù hợp.

Ví dụ, thay vì ghi “CPU gây chậm”, hãy viết: “Nếu CPU bão hòa trên các máy chạy phiên bản mới là nguyên nhân, mức sử dụng CPU và thời gian chờ lập lịch sẽ tăng trên các máy đó trong cùng khoảng thời gian độ trễ tăng; các máy chạy phiên bản cũ với tải tương đương sẽ ít bị ảnh hưởng hơn”. Cách diễn đạt này xác định dữ liệu cần thu và điều kiện để bác bỏ nhận định.

Nên giữ một số giả thuyết cạnh tranh, sau đó ưu tiên kiểm tra những giả thuyết có khả năng giải thích phạm vi ảnh hưởng, có bằng chứng ban đầu và có thể kiểm tra với chi phí hoặc rủi ro thấp. Không nên kiểm tra quá nhiều thay đổi cùng lúc, vì khi triệu chứng biến mất sẽ khó biết yếu tố nào tạo ra kết quả.

## 4. Thu bằng chứng theo thời gian và theo từng lớp

Thu thập bằng chứng cần có trật tự để tránh bỏ sót ranh giới nơi lỗi phát sinh:

1. **Xác nhận triệu chứng.** Kiểm tra bằng phép đo độc lập hoặc tái hiện có kiểm soát. Ghi lại thời điểm, điều kiện tải, yêu cầu bị ảnh hưởng và kết quả mong đợi.
2. **Khoanh vùng phạm vi.** So sánh endpoint, vùng, máy, phiên bản, nhóm người dùng và loại yêu cầu. Sự cố chỉ xuất hiện ở một vùng thường gợi ý hướng điều tra khác với sự cố đồng thời trên mọi vùng.
3. **Chọn cửa sổ thời gian.** Xem dữ liệu trước, trong và sau thời điểm bắt đầu. Đưa các mốc deploy, thay đổi cấu hình, tăng tải, failover và restart lên cùng dòng thời gian.
4. **Theo dấu một yêu cầu cụ thể.** Dùng `trace_id` hoặc mã tương quan để nối trace với log, sau đó đối chiếu thời lượng span với metrics tổng thể.
5. **Kiểm tra từng ranh giới.** Xác định thành phần nào nhận yêu cầu, thành phần nào chuyển tiếp, nơi nào bắt đầu chờ hoặc trả lỗi. Kiểm tra cả tài nguyên cục bộ và dịch vụ phụ thuộc.
6. **Ghi lại quan sát và độ tin cậy.** Phân biệt dữ liệu đo trực tiếp, suy luận và thông tin còn thiếu. Một dashboard trống có thể là thiếu telemetry hoặc lỗi thu thập dữ liệu, không đồng nghĩa hệ thống đang khỏe.

Bảng dưới đây gợi ý câu hỏi ở các lớp thường gặp trong một hệ thống máy tính:

| Lớp cần kiểm tra | Câu hỏi chẩn đoán | Bằng chứng có thể thu |
|---|---|---|
| Client và điểm vào | Yêu cầu có được gửi đúng và nhận phản hồi không? | Mã trạng thái, thời gian DNS/TLS, thời gian chờ, log gateway |
| Mạng | Kết nối có mất gói, reset hoặc định tuyến bất thường không? | Thời gian kết nối, retransmission, lỗi socket, thống kê mạng |
| Ứng dụng và runtime | Mã xử lý có chậm, ném lỗi hoặc chờ tài nguyên không? | Trace span, log lỗi, độ trễ theo endpoint, trạng thái thread/event loop |
| Tiến trình và hệ điều hành | Tiến trình có bị dừng, thiếu CPU, bộ nhớ hoặc file descriptor không? | CPU, RSS, swap, OOM event, số tiến trình, giới hạn tài nguyên |
| Container và máy ảo | Giới hạn tài nguyên hoặc lớp host có ảnh hưởng không? | CPU throttling, memory limit, restart count, trạng thái host/hypervisor |
| Lưu trữ | Đọc/ghi có bị chậm hoặc hàng đợi thiết bị tăng không? | IOPS, throughput, latency, queue depth, lỗi thiết bị |
| Dịch vụ phụ thuộc | Cơ sở dữ liệu, cache hoặc API khác có phản hồi chậm không? | Thời lượng span, connection pool, hàng đợi, tỷ lệ lỗi và metrics của dịch vụ phụ thuộc |

Không nhất thiết thu mọi chỉ số ở mọi lớp trong mọi sự cố. Hãy đi theo đường đi thực tế của yêu cầu và mở rộng phạm vi khi bằng chứng chỉ ra ranh giới tiếp theo. Ví dụ, nếu gateway chưa nhận được phản hồi từ ứng dụng, việc phân tích truy vấn cơ sở dữ liệu quá sớm có thể làm mất thời gian.

## 5. Cô lập lớp lỗi bằng cách so sánh và chia nhỏ đường đi

Sau khi có dữ liệu ban đầu, hãy xác định ranh giới giữa nơi hoạt động bình thường và nơi bắt đầu bất thường. Có thể dùng ba cách kết hợp:

- **So sánh trước và sau:** đối chiếu cùng chỉ số ở thời điểm bình thường và thời điểm xảy ra sự cố, với lưu lượng và điều kiện gần tương đương.
- **So sánh nhóm bị ảnh hưởng và nhóm đối chứng:** ví dụ cùng endpoint trên hai vùng hoặc hai phiên bản. Nhóm đối chứng giúp phát hiện khác biệt, nhưng cần kiểm tra xem tải và cấu hình có thực sự tương đương không.
- **Chia nhỏ đường đi:** đi từ client qua gateway, ứng dụng, runtime, hệ điều hành, mạng và dịch vụ phụ thuộc; tìm span hoặc ranh giới đầu tiên có thời lượng, lỗi hoặc trạng thái khác thường.

Khi một giả thuyết được hỗ trợ, chọn phép kiểm tra có thể phân biệt nó với các khả năng cạnh tranh. Ưu tiên phép đo chỉ đọc hoặc tái hiện trong môi trường kiểm soát. Nếu cần thay đổi cấu hình hay hành vi của hệ thống đang phục vụ người dùng, phải thực hiện theo quy trình vận hành phù hợp và quan sát tác động của thay đổi.

Quy trình suy luận có thể mô tả như sau:

```mermaid
flowchart TD
    A[Phát hiện và mô tả triệu chứng] --> B[Khoanh vùng thời gian và phạm vi]
    B --> C[Đề xuất giả thuyết có thể kiểm tra]
    C --> D[Thu metrics, logs, traces và events]
    D --> E{Bằng chứng có phù hợp?}
    E -- Không --> F[Điều chỉnh hoặc loại bỏ giả thuyết]
    F --> C
    E -- Có --> G[Cô lập ranh giới hoặc lớp lỗi]
    G --> H[Thực hiện phép kiểm chứng có kiểm soát]
    H --> I{Kết quả đúng như dự đoán?}
    I -- Không --> F
    I -- Có --> J[Xác nhận nguyên nhân và đánh giá phạm vi]
    J --> K[Khắc phục, theo dõi và ghi lại bài học]
```

Sơ đồ thể hiện vòng lặp điều tra. Một giả thuyết không phù hợp là kết quả hữu ích: nó thu hẹp không gian tìm kiếm và giúp tránh lặp lại những phép kiểm tra không có giá trị.

## 6. Ví dụ: độ trễ tăng do phải chờ kết nối cơ sở dữ liệu

Giả sử sau một lần triển khai, p95 của endpoint thanh toán tăng từ khoảng 300 ms lên 2 giây. Tỷ lệ lỗi chưa tăng đáng kể. Chỉ nhìn dashboard tổng thể chưa đủ để kết luận ứng dụng hay cơ sở dữ liệu có vấn đề.

**Bước 1 — Mô tả và khoanh vùng.** Xác nhận độ trễ tăng bắt đầu sau thời điểm triển khai, tập trung ở endpoint thanh toán và chủ yếu trên các instance chạy phiên bản mới. Kiểm tra xem lưu lượng có tăng tương ứng hay không để tránh nhầm tác động của tải.

**Bước 2 — Đặt giả thuyết.** Một giả thuyết là yêu cầu phải chờ lấy kết nối từ connection pool. Nếu đúng, trace sẽ cho thấy span chờ lấy kết nối chiếm phần lớn thời gian; số kết nối đang sử dụng sẽ gần giới hạn; thời gian thực thi truy vấn sau khi có kết nối có thể vẫn bình thường.

**Bước 3 — Thu bằng chứng.** Chọn một số trace chậm và trace bình thường trong cùng khoảng thời gian. Đối chiếu thời gian chờ lấy kết nối, thời gian truy vấn, số kết nối đang dùng, giới hạn pool và log timeout. Đồng thời xem CPU, bộ nhớ và metrics của cơ sở dữ liệu để kiểm tra các giả thuyết cạnh tranh như truy vấn chậm hoặc máy chủ cơ sở dữ liệu quá tải.

**Bước 4 — Cô lập.** Giả sử dữ liệu cho thấy thời gian chờ lấy kết nối tăng mạnh, pool thường xuyên chạm giới hạn, nhưng truy vấn thực thi nhanh và CPU cơ sở dữ liệu không tăng tương ứng. Bằng chứng này làm giả thuyết “truy vấn SQL chậm” kém phù hợp và củng cố hướng điều tra việc giữ hoặc giải phóng kết nối trong ứng dụng.

**Bước 5 — Kiểm chứng.** Kiểm tra đường đi mã xử lý của phiên bản mới để tìm đoạn giữ kết nối trong lúc chờ một thao tác khác. Sau khi xác định được điểm nghi vấn, thử điều chỉnh trong môi trường kiểm soát hoặc trên một phạm vi triển khai nhỏ theo quy trình vận hành. Nếu thời gian chờ lấy kết nối và p95 giảm về mức dự kiến trong khi tải tương đương, giả thuyết được hỗ trợ mạnh hơn. Nếu không, quay lại xem xét các nguyên nhân khác.

Ví dụ này cho thấy trace giúp tách thời gian chờ lấy tài nguyên khỏi thời gian truy vấn. Chỉ nhìn thời gian phản hồi tổng thể có thể dẫn đến việc tối ưu truy vấn dù truy vấn không phải phần gây chậm.

## 7. Kiểm chứng kết quả và kết thúc điều tra

Một thay đổi được triển khai sau khi tìm thấy dấu hiệu bất thường chưa tự động chứng minh nguyên nhân đã được xử lý. Cần xác định trước kết quả mong đợi, sau đó đo lại trong điều kiện có thể so sánh:

- Triệu chứng ban đầu có giảm theo dự đoán không? Xem cả phân vị độ trễ, tỷ lệ lỗi và thông lượng.
- Chỉ số ở lớp được cho là nguyên nhân có thay đổi tương ứng không? Ví dụ hàng đợi giảm, CPU throttling biến mất hoặc thời gian chờ kết nối ngắn lại.
- Kết quả có duy trì đủ lâu và trên phạm vi đại diện không? Một yêu cầu thành công đơn lẻ chưa chứng minh sự cố đã hết.
- Có tác dụng phụ nào xuất hiện không? Theo dõi tài nguyên, lỗi ở dịch vụ phụ thuộc và các nhóm người dùng khác.
- Có thể lặp lại phép đo hoặc so sánh với nhóm đối chứng không? Kết quả lặp lại giúp tăng độ tin cậy của kết luận.

Khi kết thúc, ghi lại dòng thời gian, phạm vi ảnh hưởng, triệu chứng, giả thuyết đã kiểm tra, bằng chứng ủng hộ hoặc bác bỏ, nguyên nhân được xác nhận, hành động khắc phục và cách kiểm chứng. Nếu chưa đủ dữ liệu, ghi rõ điều chưa biết và bước thu thập tiếp theo. Báo cáo trung thực về mức độ chắc chắn giúp người xử lý sau không xem một suy đoán là kết luận.

Kết quả điều tra cũng có thể cải thiện khả năng quan sát: bổ sung trace cho đoạn đang thiếu, thêm log có cấu trúc tại ranh giới quan trọng, tạo dashboard cho chỉ số phản ánh trải nghiệm người dùng hoặc điều chỉnh cảnh báo theo triệu chứng và mức bão hòa. Cảnh báo nên giúp phát hiện vấn đề có ý nghĩa; quá nhiều cảnh báo nhiễu khiến người vận hành bỏ qua tín hiệu thật.

## 8. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Khởi động lại ngay khi thấy lỗi | Có thể xóa trạng thái và dấu vết của sự cố | Thu thập log, metrics, trạng thái tiến trình và mốc thời gian trước khi can thiệp, nếu tình huống cho phép |
| Chỉ nhìn giá trị trung bình | Bỏ sót nhóm yêu cầu có độ trễ rất cao | Xem phân vị, phân bố và số lượng mẫu |
| Chỉ tìm chuỗi lỗi trong log | Không biết lỗi ảnh hưởng bao nhiêu yêu cầu hoặc nằm ở đâu trong đường đi | Kết hợp logs với metrics và traces |
| Kết luận từ hai sự kiện trùng thời điểm | Nhầm tương quan với quan hệ nhân quả | Tìm cơ chế giải thích và thực hiện phép kiểm chứng |
| Thay đổi nhiều yếu tố cùng lúc | Không xác định được thay đổi nào tạo ra kết quả | Thay đổi từng yếu tố trong phạm vi kiểm soát |
| Xem dashboard trống là hệ thống khỏe | Có thể bỏ qua lỗi thu thập hoặc mất telemetry | Kiểm tra chính pipeline giám sát và độ đầy đủ dữ liệu |
| Đưa mã định danh riêng lẻ vào nhãn metrics | Cardinality tăng và chi phí giám sát cao | Dùng mã tương quan trong logs/traces; giữ nhãn metrics có tập giá trị hữu hạn |

## 9. Checklist chẩn đoán theo giả thuyết

Trước khi kết luận một sự cố đã được hiểu và xử lý, hãy kiểm tra các câu hỏi sau:

- [ ] Triệu chứng được mô tả bằng chỉ số, hành vi, phạm vi và thời điểm cụ thể.
- [ ] Có dữ liệu nền để so sánh với thời điểm xảy ra sự cố.
- [ ] Giả thuyết đưa ra dự đoán quan sát được và có điều kiện bác bỏ.
- [ ] Metrics, logs, traces và sự kiện vận hành đã được đối chiếu trong cùng cửa sổ thời gian.
- [ ] Đường đi của yêu cầu đã được kiểm tra qua các ranh giới liên quan.
- [ ] Các giả thuyết cạnh tranh quan trọng đã được xem xét.
- [ ] Phép kiểm chứng có kết quả đo được và hạn chế thay đổi ngoài ý muốn.
- [ ] Sau khắc phục, triệu chứng và chỉ số ở lớp nghi vấn đều được theo dõi lại.
- [ ] Báo cáo nêu rõ bằng chứng, kết luận, giới hạn và phần việc còn lại.

Chẩn đoán tốt không phụ thuộc vào việc thu thật nhiều dữ liệu. Nó phụ thuộc vào việc đặt câu hỏi đúng, chọn tín hiệu phù hợp, lần theo ranh giới nơi hành vi thay đổi và kiểm tra xem kết quả có khớp với dự đoán hay không. Khi áp dụng nhất quán, observability giúp người vận hành hiểu cách CPU, bộ nhớ, tiến trình, hệ điều hành, mạng, lưu trữ, container và các dịch vụ phân tán phối hợp để tạo nên hành vi mà người dùng quan sát được.
