# Thực thi theo lô, tăng dần và phản ứng khi dữ liệu thay đổi

Một đặc tả khai báo mô tả kết quả, quan hệ hoặc trạng thái cần đạt. Sau khi có đặc tả, hệ thống còn phải quyết định **khi nào và trên phần dữ liệu nào sẽ thực thi đặc tả đó**. Có hệ thống chờ đủ một tập dữ liệu rồi xử lý một lần; có hệ thống cập nhật kết quả khi dữ liệu mới đến; có hệ thống phản ứng với sự kiện hoặc thay đổi trạng thái để tiếp tục xử lý.

Ba cách tổ chức thường gặp là **thực thi theo lô** (*batch*), **thực thi tăng dần** (*incremental*) và **thực thi phản ứng theo thay đổi** (*reactive/change-driven*). Chúng có thể kết hợp trong cùng một ứng dụng. Chọn cách nào phụ thuộc vào độ trễ chấp nhận được, tốc độ thay đổi dữ liệu, yêu cầu nhất quán, chi phí tính toán và cách xử lý sự kiện đến muộn hoặc bị lặp.

Ví dụ, một cửa hàng cần tính doanh thu theo ngày. Có thể chạy truy vấn vào cuối ngày trên toàn bộ đơn hàng; cập nhật tổng doanh thu mỗi khi đơn hàng thay đổi; hoặc phát sự kiện mỗi khi đơn được tạo, thanh toán, hoàn tiền hay hủy để các thành phần liên quan phản ứng. Cả ba cách đều có thể tạo ra báo cáo doanh thu, nhưng khác nhau về thời điểm tính, lượng dữ liệu phải xử lý và cách sửa kết quả khi thông tin cũ thay đổi.

## 1. Ba cách tổ chức thực thi

### 1.1. Thực thi theo lô: xử lý một tập dữ liệu tại một thời điểm

Trong mô hình batch, hệ thống thu thập hoặc xác định một tập dữ liệu, sau đó chạy phép xử lý trên tập đó. Công việc thường được kích hoạt theo lịch, theo kỳ kế toán, khi tệp đầu vào sẵn sàng hoặc khi người vận hành yêu cầu.

Ví dụ, mỗi đêm hệ thống tổng hợp số đơn và doanh thu trong ngày:

```sql
SELECT
    CAST(paid_at AS DATE) AS sales_date,
    COUNT(*) AS paid_order_count,
    SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY CAST(paid_at AS DATE);
```

Truy vấn mô tả nhóm kết quả cần lấy. Hệ quản trị cơ sở dữ liệu chọn cách đọc và tổng hợp dữ liệu. Nếu chạy lại truy vấn trên cùng một ảnh chụp dữ liệu và cùng ngữ nghĩa, hệ thống có thể tính lại kết quả từ đầu.

Batch phù hợp khi:

- Dữ liệu được thu thập theo kỳ hoặc có ranh giới đầu vào rõ ràng.
- Kết quả không cần cập nhật ngay sau mỗi thay đổi.
- Có thể tận dụng xử lý tuần tự hoặc song song trên một tập dữ liệu lớn.
- Cần khả năng chạy lại toàn bộ một kỳ để đối chiếu hoặc khôi phục.

Đổi lại, dữ liệu mới có thể phải chờ đến lần chạy tiếp theo. Một batch lớn cũng có thể tiêu tốn nhiều tài nguyên trong thời gian ngắn; nếu chạy lại toàn bộ cho mỗi thay đổi nhỏ, công việc bị lặp lại không cần thiết.

### 1.2. Thực thi tăng dần: chỉ xử lý phần thay đổi có liên quan

Trong mô hình incremental, hệ thống giữ một kết quả hoặc trạng thái đã tính trước đó. Khi đầu vào thay đổi, nó cập nhật phần kết quả bị ảnh hưởng thay vì tính lại toàn bộ.

Gọi (D_t) là dữ liệu tại thời điểm (t), (Q) là đặc tả truy vấn và (R_t = Q(D_t)) là kết quả đúng tại thời điểm đó. Cách tính lại toàn bộ là:

\[
R_t = Q(D_t)
\]

Nếu dữ liệu thay đổi một lượng ΔD, cách tăng dần tìm một phép cập nhật phù hợp:

\[
R_t = \operatorname{update}(R_{t-1}, \Delta D)
\]

Mục tiêu là để kết quả sau cập nhật tương đương với kết quả nếu chạy lại đặc tả trên dữ liệu mới:

\[
\operatorname{update}(Q(D_{t-1}), \Delta D) = Q(D_t)
\]

Đẳng thức này là yêu cầu đúng đắn quan trọng của xử lý tăng dần. Nó chỉ đúng nếu thuật toán cập nhật xử lý đủ mọi loại thay đổi có thể xảy ra, bao gồm thêm, sửa và xóa dữ liệu.

Ví dụ, khi một đơn hàng đã thanh toán được thêm vào doanh thu ngày, hệ thống có thể tăng số đơn và tổng tiền của ngày đó. Nếu đơn bị hoàn tiền hoặc sửa số tiền, hệ thống phải điều chỉnh giảm hoặc tính lại phần bị ảnh hưởng. Chỉ cộng thêm sự kiện mới mà không xử lý sửa/xóa sẽ khiến kết quả lệch khỏi dữ liệu nguồn.

Incremental phù hợp khi dữ liệu thay đổi thường xuyên, kết quả cần mới hơn batch nhưng không nhất thiết phải phản ứng ngay tức thì, và hệ thống có thể xác định chính xác phần kết quả bị ảnh hưởng. Chi phí tăng dần thường thấp hơn tính lại toàn bộ khi thay đổi nhỏ, nhưng việc duy trì trạng thái, xử lý thay đổi ngược và phục hồi lỗi làm thiết kế phức tạp hơn.

### 1.3. Thực thi phản ứng: thay đổi kích hoạt công việc

Trong mô hình reactive hoặc change-driven, một sự kiện, thông báo hoặc thay đổi trạng thái kích hoạt một phản ứng. Ví dụ, khi đơn hàng chuyển sang `PAID`, hệ thống phát sự kiện để dịch vụ hóa đơn, báo cáo và thông báo khách hàng xử lý phần việc của chúng.

```mermaid
flowchart TD
    A[Đơn hàng thay đổi] --> B[Phát sự kiện hoặc thông báo]
    B --> C[Thành phần đăng ký nhận thay đổi]
    C --> D[Đọc dữ liệu liên quan]
    D --> E[Cập nhật trạng thái hoặc kết quả]
    E --> F[Quan sát và xử lý lỗi]
```

Phản ứng theo thay đổi có thể giúp độ trễ thấp và giảm việc kiểm tra liên tục. Tuy nhiên, sự kiện thường chỉ báo rằng có điều gì đó đã xảy ra; thành phần nhận vẫn cần biết cách diễn giải sự kiện, xác định dữ liệu có liên quan và cập nhật trạng thái an toàn.

Không phải hệ thống reactive nào cũng xử lý từng bản ghi ngay lập tức. Bộ điều khiển có thể gom nhiều thông báo, xử lý theo cửa sổ thời gian hoặc định kỳ đối soát lại trạng thái. Một ứng dụng cũng có thể vừa phát sự kiện để phản ứng nhanh, vừa chạy batch để kiểm tra và sửa sai lệch.

## 2. Phân biệt batch, incremental và reactive

| Tiêu chí | Batch | Incremental | Reactive / change-driven |
|---|---|---|---|
| Điều kiện kích hoạt | Lịch, tập dữ liệu sẵn sàng hoặc lệnh chạy | Có phần dữ liệu thay đổi cần cập nhật | Sự kiện, thông báo hoặc thay đổi trạng thái |
| Phạm vi tính toán | Thường là toàn bộ tập hoặc một phân vùng | Phần kết quả bị ảnh hưởng | Phần việc gắn với sự kiện; có thể mở rộng sang trạng thái liên quan |
| Trạng thái trung gian | Có thể không cần giữ lâu dài | Thường phải giữ kết quả/trạng thái đã tính | Tùy mô hình; thường có hàng đợi, checkpoint hoặc trạng thái tiêu thụ |
| Độ trễ thường gặp | Theo chu kỳ chạy | Từ thấp đến trung bình | Có thể thấp, phụ thuộc đường truyền và xử lý |
| Khôi phục | Chạy lại batch trên đầu vào xác định | Phục hồi checkpoint hoặc tính lại vùng ảnh hưởng | Phát lại sự kiện, xử lý lại thông điệp hoặc đối soát |
| Thách thức chính | Kích thước batch, thời gian chạy, dữ liệu đầu vào | Tính đúng của delta, sửa/xóa, đồng bộ trạng thái | Sự kiện lặp/đến muộn, thứ tự, backpressure và lỗi phân tán |

Các thuật ngữ này mô tả những chiều khác nhau. Batch nói về cách gom đầu vào và thời điểm chạy. Incremental nói về cách giảm phạm vi tính toán bằng việc tái sử dụng kết quả trước. Reactive nói về cơ chế kích hoạt khi có thay đổi. Một pipeline streaming có thể xử lý tăng dần; một controller reactive có thể dùng batch nhỏ; một hệ thống batch có thể dùng incremental materialized view bên trong cơ sở dữ liệu.

## 3. Một ví dụ xuyên suốt: doanh thu đơn hàng

Giả sử báo cáo cần hiển thị số đơn đã thanh toán và tổng tiền theo ngày. Trạng thái nghiệp vụ của đơn hàng có thể thay đổi:

- Đơn mới được tạo ở trạng thái `PENDING`.
- Thanh toán thành công, đơn chuyển sang `PAID`.
- Một khoản hoàn tiền được ghi nhận.
- Đơn bị hủy hoặc giao dịch thanh toán bị đảo ngược.
- Số tiền đơn hàng được điều chỉnh do sai dữ liệu.

### 3.1. Cách batch tính lại

Một truy vấn chạy theo lịch tính lại báo cáo từ bảng đơn hàng:

```sql
SELECT
    CAST(paid_at AS DATE) AS sales_date,
    COUNT(*) AS order_count,
    SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY CAST(paid_at AS DATE);
```

Khi đơn hàng được hoàn tiền, truy vấn chạy lại sẽ phản ánh trạng thái hiện tại nếu mô hình dữ liệu và điều kiện truy vấn định nghĩa doanh thu đúng với nghiệp vụ. Có thể tính lại một ngày hoặc một phân vùng thay vì toàn bộ lịch sử.

Ưu điểm là quy tắc báo cáo tập trung trong truy vấn, dễ đối chiếu với dữ liệu nguồn. Nhược điểm là báo cáo chỉ mới đến lần chạy gần nhất, và tính lại một khoảng dữ liệu lớn có thể tốn tài nguyên.

### 3.2. Cách incremental cập nhật tổng

Hệ thống có thể duy trì một bảng tổng hợp theo ngày:

```sql
CREATE TABLE daily_sales (
    sales_date DATE PRIMARY KEY,
    order_count BIGINT NOT NULL,
    revenue DECIMAL(18, 2) NOT NULL
);
```

Khi một đơn chuyển từ `PENDING` sang `PAID`, hệ thống tăng `order_count` và cộng số tiền vào `revenue`. Khi đơn bị đảo trạng thái, nó phải trừ lại số lượng và số tiền tương ứng. Khi số tiền được sửa, phần chênh lệch phải được áp dụng cho đúng ngày và đúng tổng.

Một sự kiện cập nhật nên chứa đủ thông tin để xác định thay đổi trước và sau, hoặc hệ thống phải đọc được trạng thái cũ từ nguồn đáng tin cậy. Nếu chỉ nhận sự kiện “đơn hàng đã cập nhật” mà không biết trạng thái cũ, việc tính delta có thể không chính xác.

### 3.3. Cách reactive phát sự kiện

Khi trạng thái đơn thay đổi, dịch vụ đơn hàng có thể phát sự kiện như:

```json
{
  "eventId": "evt-901",
  "eventType": "OrderPaid",
  "orderId": "ord-42",
  "occurredAt": "2026-12-09T09:15:00Z",
  "amount": 1250000,
  "currency": "VND"
}
```

Consumer báo cáo nhận sự kiện và cập nhật tổng. Consumer hóa đơn có thể tạo hóa đơn; consumer thông báo có thể gửi thông báo. Mỗi consumer có tiến độ và cơ chế lỗi riêng. Một consumer bị chậm không nhất thiết ngăn các consumer khác xử lý, nhưng hệ thống phải quan sát độ trễ và có cách phát lại sự kiện khi cần.

Sự kiện `OrderPaid` chỉ ghi nhận một chuyển đổi nghiệp vụ. Nếu sau đó có sự kiện hoàn tiền, báo cáo phải hiểu đó là một thay đổi tiếp theo và điều chỉnh kết quả theo quy tắc doanh thu. Không nên giả định một sự kiện thanh toán là kết quả cuối cùng của vòng đời đơn hàng.

## 4. Incremental view maintenance: cập nhật kết quả truy vấn

Một dạng incremental quan trọng là duy trì kết quả truy vấn hoặc materialized view. Thay vì chạy lại truy vấn trên toàn bộ bảng mỗi lần, hệ thống tính phần thay đổi của kết quả từ phần thay đổi của dữ liệu nguồn.

Với phép đếm đơn hàng theo khách hàng, khi thêm một đơn hàng của khách `C42`, kết quả nhóm của `C42` tăng một. Khi xóa đơn, kết quả giảm một. Với phép tổng, cần cộng hoặc trừ giá trị tương ứng. Với phép join, thêm một hàng ở một phía có thể tạo ra nhiều hàng kết quả nếu phía còn lại có nhiều hàng khớp.

### 4.1. Thay đổi dương và thay đổi âm

Có thể mô tả delta bằng hai loại thay đổi:

- **Insert / positive delta:** một phần tử mới được thêm vào kết quả.
- **Retract / negative delta:** một phần tử trước đó không còn thuộc kết quả.

Một bản ghi nguồn có thể chuyển từ trạng thái không thỏa điều kiện sang thỏa điều kiện, tạo ra insert trong kết quả. Nếu nó chuyển từ thỏa sang không thỏa, cần retract. Nếu chỉ thay đổi một trường được chiếu ra, kết quả có thể được biểu diễn như retract giá trị cũ và insert giá trị mới.

Điều này đặc biệt quan trọng với các phép toán không đơn điệu. Với truy vấn chỉ thêm điều kiện tích cực, việc thêm dữ liệu thường chỉ mở rộng kết quả. Nhưng với `NOT EXISTS`, phép trừ tập, điều kiện phủ định hoặc một số phép tổng hợp, thêm dữ liệu có thể làm một kết quả cũ biến mất hoặc thay đổi. Hệ thống incremental phải hỗ trợ các thay đổi ngược hoặc tính lại phần bị ảnh hưởng.

### 4.2. Không phải mọi truy vấn đều có delta rẻ

Lọc một hàng và cập nhật bộ đếm thường dễ tăng dần. Các truy vấn có `DISTINCT`, `ORDER BY`/top-N, phép join phức tạp, cửa sổ, phủ định hoặc tổng hợp nhạy với dữ liệu có thể cần giữ thêm trạng thái. Một thay đổi nhỏ có thể ảnh hưởng đến nhiều kết quả.

Ví dụ, nếu báo cáo chỉ hiển thị 10 đơn hàng có giá trị cao nhất, một đơn mới có thể đẩy một đơn cũ ra khỏi top 10. Khi đơn hàng trong top 10 bị sửa hoặc xóa, hệ thống có thể phải tìm lại ứng viên kế tiếp trong phần dữ liệu còn lại. Chỉ giữ đúng 10 hàng hiện tại có thể chưa đủ thông tin để cập nhật chính xác.

Vì vậy, incremental không có nghĩa là “chỉ xử lý đúng một bản ghi mới”. Nó có nghĩa là tận dụng trạng thái trước đó và tính toán phần ảnh hưởng cần thiết. Phạm vi ảnh hưởng đôi khi vẫn lớn.

## 5. Streaming và phản ứng theo sự kiện

Một luồng (*stream*) là chuỗi phần tử hoặc sự kiện đến theo thời gian. Khác với một tập dữ liệu hữu hạn đã có sẵn, luồng có thể tiếp tục mãi hoặc chưa biết trước điểm kết thúc. Hệ thống streaming xử lý các phần tử khi chúng đến, thường duy trì trạng thái giữa các phần tử.

Ví dụ, tính số giao dịch trong mỗi cửa sổ 5 phút:

```text
Mỗi sự kiện PaymentReceived:
    xác định cửa sổ thời gian của sự kiện
    tăng bộ đếm của cửa sổ
    phát kết quả cập nhật khi có thay đổi hoặc khi cửa sổ hoàn tất
```

Streaming thường là một hình thức xử lý tăng dần theo thời gian. Nhưng streaming và reactive không hoàn toàn đồng nghĩa. Streaming nhấn mạnh dữ liệu đến liên tục và cách xử lý luồng; reactive nhấn mạnh hệ thống phản ứng với tín hiệu hoặc thay đổi. Một hệ thống có thể phản ứng với thông báo trạng thái mà không xử lý luồng dữ liệu vô hạn.

### 5.1. Event time và processing time

Trong xử lý luồng, cần phân biệt:

- **Event time:** thời điểm sự kiện thực sự xảy ra trong miền nghiệp vụ, thường do nguồn phát ghi nhận.
- **Processing time:** thời điểm hệ thống nhận hoặc xử lý sự kiện.

Hai thời điểm có thể khác nhau vì mạng chậm, thiết bị ngoại tuyến, hàng đợi bị nghẽn hoặc sự kiện được phát lại. Ví dụ, một giao dịch xảy ra lúc 10:02 nhưng đến hệ thống lúc 10:07. Nếu báo cáo nhóm theo processing time, giao dịch có thể rơi vào cửa sổ 10:05; nếu nhóm theo event time, nó thuộc cửa sổ 10:00.

Khi nghiệp vụ cần thống kê theo thời điểm sự kiện, phải dùng event time và có chính sách cho dữ liệu đến muộn. Nếu dùng processing time, kết quả phản ánh lúc hệ thống xử lý, phù hợp hơn với một số mục tiêu vận hành như đo tải hoặc độ trễ.

### 5.2. Window và watermark

Một luồng vô hạn không thể giữ mọi dữ liệu trong bộ nhớ mãi mãi để tính tổng. Hệ thống thường chia dữ liệu thành các cửa sổ:

- **Tumbling window:** các cửa sổ cố định, không chồng lấn, ví dụ mỗi 5 phút.
- **Sliding window:** các cửa sổ có thể chồng lấn, ví dụ thống kê 10 phút gần nhất và cập nhật mỗi phút.
- **Session window:** nhóm các sự kiện gần nhau theo khoảng thời gian không hoạt động, phù hợp với phiên người dùng.

Watermark là một ước lượng tiến độ event time mà hệ thống dùng để quyết định khi nào có thể xem một cửa sổ là đủ hoàn chỉnh theo chính sách độ trễ. Watermark không chứng minh rằng sẽ không bao giờ có sự kiện cũ hơn xuất hiện. Sự kiện đến sau watermark có thể bị bỏ qua, đưa vào kết quả cập nhật muộn hoặc xử lý theo một nhánh sửa dữ liệu tùy cấu hình.

Do đó, cần xác định rõ báo cáo là kết quả tạm thời hay kết quả đã chốt, cho phép dữ liệu đến muộn trong bao lâu, và cách phát hành điều chỉnh sau khi đã chốt.

## 6. Giao nhận sự kiện, thứ tự và xử lý lặp

Trong hệ thống phân tán, gửi một sự kiện không đồng nghĩa chắc chắn consumer xử lý đúng một lần. Mạng có thể ngắt sau khi consumer đã cập nhật trạng thái nhưng trước khi xác nhận thông điệp. Broker có thể gửi lại sự kiện vì chưa nhận được xác nhận. Consumer có thể khởi động lại và đọc lại từ checkpoint cũ.

Các mô hình giao nhận phổ biến có đặc điểm:

| Mô hình | Ý nghĩa | Điều consumer cần lưu ý |
|---|---|---|
| At-most-once | Thông điệp có thể bị mất nhưng không được giao lặp theo cơ chế đó | Chấp nhận khả năng bỏ sót hoặc có cơ chế bù |
| At-least-once | Thông điệp được giao lại cho đến khi xác nhận theo chính sách | Có thể nhận trùng; cần xử lý lặp an toàn |
| Exactly-once (trong phạm vi được bảo đảm) | Tác động được tính đúng một lần trong một ranh giới giao dịch/hệ thống xác định | Phải hiểu rõ phạm vi bảo đảm; tác động ra hệ thống ngoài có thể cần cơ chế riêng |

Không nên hiểu “exactly-once” là mọi tác động bên ngoài đều chắc chắn xảy ra đúng một lần. Một nền tảng có thể bảo đảm xử lý trạng thái nội bộ và checkpoint nhất quán, nhưng gọi API thanh toán bên ngoài vẫn có thể bị lặp nếu phản hồi bị mất. Cần dùng idempotency key, mã giao dịch duy nhất hoặc giao thức phối hợp phù hợp.

### 6.1. Idempotency và nhận diện sự kiện trùng

Một thao tác idempotent có thể được thực hiện nhiều lần mà kết quả cuối vẫn tương đương với thực hiện một lần. Ví dụ, đặt trạng thái đơn hàng thành `PAID` có thể idempotent nếu cập nhật chỉ thiết lập trạng thái. Cộng thêm 1 vào bộ đếm doanh thu thì không idempotent: nhận cùng sự kiện hai lần sẽ cộng hai lần.

Một consumer có thể lưu `eventId` đã xử lý trong cùng ranh giới giao dịch với việc cập nhật kết quả:

```text
begin transaction
    nếu eventId đã được xử lý:
        bỏ qua sự kiện
    nếu chưa:
        cập nhật bảng tổng hợp
        ghi eventId vào bảng processed_events
commit transaction
```

Việc cập nhật kết quả và ghi dấu sự kiện cần nguyên tử trong cùng cơ sở dữ liệu. Nếu chỉ ghi dấu trước khi cập nhật, lỗi giữa chừng có thể làm mất tác động; nếu chỉ cập nhật trước rồi mới ghi dấu, lỗi có thể khiến sự kiện được áp dụng lại. Với nhiều hệ thống độc lập, cần thiết kế outbox/inbox, giao dịch phân tán hoặc cơ chế đối soát tùy yêu cầu.

### 6.2. Thứ tự sự kiện và cập nhật cũ

Hai sự kiện của cùng một đơn hàng có thể đến sai thứ tự. Ví dụ, `OrderPaid` được phát trước `OrderRefunded`, nhưng consumer nhận sự kiện hoàn tiền trước. Nếu consumer chỉ áp dụng lần lượt theo thời gian nhận, trạng thái cuối có thể sai.

Có thể giảm rủi ro bằng cách:

- Gắn số phiên bản hoặc sequence number cho trạng thái của từng thực thể.
- Bỏ qua sự kiện cũ hơn phiên bản đã xử lý.
- Phân vùng thông điệp theo khóa thực thể để giữ thứ tự trong phạm vi cần thiết.
- Đọc lại trạng thái hiện tại từ nguồn có thẩm quyền khi phát hiện khoảng trống hoặc sự kiện không hợp lệ.

Không phải lúc nào thứ tự toàn cục cũng cần thiết. Thường chỉ cần bảo đảm thứ tự cho các thay đổi cùng một đơn hàng, tài khoản hoặc khóa nghiệp vụ. Yêu cầu thứ tự càng rộng thì khả năng song song và thông lượng càng bị giới hạn.

## 7. Backpressure và kiểm soát tốc độ

Một hệ thống phản ứng theo sự kiện cần xử lý tốc độ đầu vào có thể thay đổi. Nếu producer phát nhanh hơn consumer có thể xử lý, hàng đợi sẽ tăng, độ trễ tăng và tài nguyên có thể cạn.

**Backpressure** là cơ chế để thành phần tiêu thụ báo cho thành phần phát hoặc tầng trung gian biết khả năng tiếp nhận hiện tại. Tùy nền tảng, hệ thống có thể giảm tốc độ phát, giới hạn số thông điệp đang chờ, gom lô, điều chỉnh số consumer hoặc từ chối tạm thời.

Một hệ thống không có giới hạn hàng đợi rõ ràng có thể chuyển một đợt tăng tải ngắn thành sự cố kéo dài. Thiết kế cần xác định:

- Dung lượng tối đa của hàng đợi và hành vi khi đầy.
- Có thể tạm dừng, giảm tốc, bỏ dữ liệu hay phải lưu bền vững.
- Sự kiện nào có thể gom lô hoặc gộp lại theo khóa.
- Độ trễ tối đa chấp nhận được và cách cảnh báo khi vượt ngưỡng.
- Cách phục hồi sau khi consumer dừng hoặc xử lý chậm.

Nếu sự kiện biểu diễn trạng thái mới nhất của cùng một thực thể, một số hệ thống có thể gộp nhiều cập nhật trung gian và chỉ xử lý trạng thái mới nhất. Nhưng nếu mỗi sự kiện là một giao dịch nghiệp vụ cần kiểm toán, không được tùy tiện loại bỏ các sự kiện trung gian.

## 8. Vai trò của các mô hình trong những công nghệ khai báo

Các công nghệ khai báo có thể được vận hành theo batch, incremental hoặc reactive tùy engine và cách tích hợp.

| Công nghệ / mô hình | Batch | Incremental | Reactive / thay đổi |
|---|---|---|---|
| SQL | Chạy truy vấn trên ảnh chụp dữ liệu hoặc theo lịch | Materialized view, cập nhật delta, xử lý theo phân vùng | Trigger, CDC hoặc thông báo thay đổi từ hệ quản trị |
| Java Stream | Xử lý một nguồn hữu hạn trong một pipeline | Tự duy trì trạng thái giữa các lần chạy cần mã bổ sung | Kết hợp `Flow`/Reactive Streams hoặc thư viện stream chuyên dụng |
| Logic | Chạy truy vấn suy diễn trên cơ sở dữ kiện hiện tại | Duy trì kết quả suy diễn khi sự kiện thêm/bớt | Cập nhật cơ sở dữ kiện và kích hoạt truy vấn/quy tắc liên quan |
| Constraint | Giải một mô hình với tập dữ liệu đã xác định | Tái sử dụng nghiệm hoặc cấu trúc tìm kiếm khi mô hình thay đổi nếu solver hỗ trợ | Thêm/xóa ràng buộc hoặc biến theo sự kiện rồi giải lại phần liên quan |
| DSL / desired state | Áp dụng cấu hình theo đợt | Chỉ điều chỉnh tài nguyên sai khác | Controller nhận thông báo và chạy vòng lặp đối soát |

### 8.1. SQL và thay đổi dữ liệu

SQL thường mô tả truy vấn trên một trạng thái dữ liệu được hệ quản trị cung cấp. Một truy vấn `SELECT` thông thường không tự động trở thành luồng reactive. Để phản ứng với thay đổi, ứng dụng có thể dùng trigger, change data capture (CDC), thông báo từ hệ quản trị hoặc một dịch vụ đọc transaction log.

Materialized view lưu kết quả truy vấn để đọc nhanh. Tùy hệ quản trị và loại view, việc refresh có thể tính lại toàn bộ hoặc cập nhật tăng dần. Không nên giả định mọi materialized view đều được cập nhật ngay khi bảng nguồn thay đổi; phải kiểm tra tính năng và chính sách refresh của hệ quản trị đang dùng.

### 8.2. Java Stream và Reactive Streams

Java Stream thường mô tả phép biến đổi trên nguồn dữ liệu, thường là hữu hạn. Pipeline có các thao tác trung gian và một thao tác kết thúc; nó không tự giữ một luồng sự kiện vô hạn để phản ứng với thay đổi tương lai.

Reactive Streams/Flow API hướng đến trao đổi phần tử bất đồng bộ giữa publisher và subscriber, có cơ chế điều tiết nhu cầu để hỗ trợ backpressure. Đây là mô hình xử lý luồng khác với pipeline `java.util.stream.Stream`. Việc chọn API phụ thuộc vào nguồn dữ liệu, yêu cầu bất đồng bộ và cách quản lý vòng đời subscription.

### 8.3. Logic và constraint khi dữ liệu thay đổi

Trong hệ thống logic, một sự kiện mới có thể bổ sung hoặc rút lại một sự kiện cơ sở, làm thay đổi các kết luận suy ra. Nếu engine hỗ trợ incremental reasoning, nó có thể cập nhật các kết luận phụ thuộc. Nếu không, có thể phải chạy lại truy vấn hoặc tính lại một phần cơ sở tri thức.

Với solver ràng buộc, một thay đổi về dữ liệu hoặc ràng buộc có thể làm nghiệm trước đó không còn hợp lệ. Có thể khởi động lại việc giải, tái sử dụng cấu trúc hoặc nghiệm gần nhất nếu solver hỗ trợ. Không được tiếp tục dùng nghiệm cũ mà không xác minh nó còn thỏa mô hình mới.

### 8.4. Desired state và reconciliation loop

Controller trong hệ thống desired state thường hoạt động theo vòng lặp:

1. Quan sát trạng thái hiện tại.
2. Đọc trạng thái mong muốn.
3. Tính sai khác.
4. Thực hiện thay đổi để giảm sai khác.
5. Quan sát lại và tiếp tục nếu cần.

Thông báo thay đổi có thể kích hoạt vòng lặp sớm hơn, nhưng controller vẫn phải so sánh trạng thái thực tế với trạng thái mong muốn. Vì sự kiện có thể bị lặp hoặc bỏ lỡ, vòng lặp đối soát định kỳ giúp hệ thống hội tụ ngay cả khi một thông báo không đến được.

Một thao tác reconcile nên idempotent hoặc có thể phát hiện trạng thái đã đạt để tránh tạo thêm tài nguyên mỗi lần chạy. Mục tiêu là đưa hệ thống về trạng thái đích, không phải lặp lại mù quáng cùng một chuỗi hành động.

## 9. Nhất quán, snapshot và phục hồi

Batch, incremental và reactive có thể quan sát dữ liệu ở những thời điểm khác nhau. Nếu nhiều bảng được cập nhật trong một giao dịch, batch chạy trên snapshot nhất quán có thể thấy trạng thái trước hoặc sau giao dịch, tùy mức cô lập. Một consumer sự kiện có thể nhận thông báo sau khi giao dịch đã commit. Một phép incremental có thể đang cập nhật bảng tổng hợp trong khi dữ liệu nguồn tiếp tục thay đổi.

Khi thiết kế, cần xác định:

- **Snapshot:** một lần tính đọc dữ liệu tại thời điểm nào? Các phần của dữ liệu có cùng một phiên bản nhất quán không?
- **Độ trễ nhất quán:** kết quả có thể chậm hơn dữ liệu nguồn bao lâu?
- **Checkpoint:** trạng thái xử lý và vị trí đọc sự kiện được lưu như thế nào?
- **Replay:** có thể phát lại đầu vào để tái tạo kết quả không? Dữ liệu đầu vào và phiên bản quy tắc có được giữ lại không?
- **Reconciliation:** có cách so sánh kết quả duy trì với kết quả tính lại để phát hiện sai lệch không?

Một hệ thống incremental hoặc reactive nên có đường khôi phục đáng tin cậy. Có thể định kỳ chạy batch trên một khoảng dữ liệu và so sánh với trạng thái duy trì; nếu sai lệch, tính lại phân vùng bị ảnh hưởng hoặc dựng lại bảng tổng hợp. Cách này kết hợp độ mới của cập nhật tăng dần với khả năng kiểm chứng của batch.

## 10. Tác dụng phụ và ranh giới giao dịch

Một pipeline xử lý sự kiện có thể tạo ra tác dụng phụ: gửi email, ghi sổ kế toán, thu tiền, cấp quyền hoặc gọi API bên ngoài. Nếu consumer chạy lại, tác dụng phụ có thể xảy ra lặp. Việc cập nhật một bảng nội bộ và gửi một thông điệp ra ngoài thường không nằm trong cùng một giao dịch ACID.

Một số nguyên tắc thiết kế:

- Xác định rõ thao tác nào chỉ tính toán và thao tác nào thay đổi hệ thống bên ngoài.
- Dùng khóa idempotency cho yêu cầu có thể gửi lại.
- Ghi nhận ý định phát sự kiện cùng giao dịch cập nhật dữ liệu nguồn, ví dụ bằng transactional outbox.
- Thiết kế consumer có thể nhận lại thông điệp mà không lặp tác động nghiệp vụ.
- Có cơ chế bù trừ hoặc quy trình xử lý thủ công cho thao tác không thể hoàn tác.
- Ghi log theo định danh nghiệp vụ và event ID để truy vết toàn bộ vòng đời xử lý.

Không nên đánh đồng “xử lý tăng dần” với “chỉ có tác dụng phụ nhỏ”. Một sự kiện nhỏ có thể kích hoạt thay đổi lớn. Phạm vi tác động phải được xác định từ ngữ nghĩa nghiệp vụ và quyền mà consumer đang sở hữu.

## 11. Kiểm thử và quan sát ba mô hình

### 11.1. Kiểm thử batch

- Dùng tập dữ liệu cố định, bao gồm dữ liệu rỗng, biên, trùng và không hợp lệ.
- Chạy lại cùng batch để xác minh tính lặp lại và khả năng tái tạo kết quả.
- Kiểm tra ranh giới kỳ, múi giờ, thời điểm chốt và dữ liệu đến sau khi batch đã chạy.
- Đo thời gian, bộ nhớ, lượng dữ liệu đọc và khả năng chia phân vùng.

### 11.2. Kiểm thử incremental

- Tạo dữ liệu ban đầu và tính kết quả đầy đủ (Q(D_0)).
- Áp dụng lần lượt các delta thêm, sửa và xóa.
- So sánh kết quả duy trì sau mỗi delta với kết quả tính lại toàn bộ trên dữ liệu tương ứng.
- Kiểm tra nhiều thay đổi cùng khóa, thay đổi đồng thời, thay đổi đảo ngược và thay đổi ảnh hưởng nhiều nhóm.
- Kiểm tra phục hồi từ checkpoint và khả năng dựng lại trạng thái khi checkpoint hỏng.

Một thuộc tính kiểm thử cốt lõi là:

\[
R_{incremental}(D_t) = Q(D_t)
\]

Kết quả incremental phải tương đương với kết quả tham chiếu được tính lại từ dữ liệu hiện tại. Với kết quả không có thứ tự, so sánh theo tập hoặc đa tập thay vì so sánh thứ tự tình cờ.

### 11.3. Kiểm thử reactive/streaming

- Gửi cùng một sự kiện nhiều lần để xác minh xử lý trùng.
- Đảo thứ tự các sự kiện cùng thực thể và kiểm tra phiên bản/trạng thái cuối.
- Gửi sự kiện đến muộn, sự kiện thiếu và sự kiện không hợp lệ.
- Ngắt consumer sau khi cập nhật nhưng trước khi xác nhận thông điệp để kiểm tra replay.
- Tạo tải đầu vào vượt khả năng xử lý để kiểm tra backpressure, hàng đợi và cảnh báo.
- Kiểm tra cửa sổ thời gian, watermark và kết quả điều chỉnh sau khi cửa sổ đã phát kết quả tạm thời.

### 11.4. Quan sát trong vận hành

Các chỉ số hữu ích gồm:

- Độ trễ từ lúc sự kiện xảy ra đến lúc kết quả được cập nhật.
- Số sự kiện đầu vào, số sự kiện đã xử lý, số sự kiện lỗi hoặc bị bỏ qua.
- Độ dài hàng đợi, tuổi của thông điệp cũ nhất và tốc độ tiêu thụ.
- Số lần retry, số sự kiện trùng, số sự kiện đến muộn.
- Kích thước trạng thái, thời gian checkpoint và thời gian phục hồi.
- Sai lệch giữa kết quả duy trì và kết quả tính lại.

Không chỉ đo thông lượng. Một hệ thống có thể xử lý rất nhiều sự kiện nhưng kết quả bị chậm, sai thứ tự hoặc chưa hội tụ. Chỉ số cần gắn với hợp đồng nghiệp vụ: báo cáo được phép trễ bao lâu, giao dịch phải được phản ánh trong thời gian nào và sai lệch tối đa chấp nhận được là bao nhiêu.

## 12. Chọn mô hình thực thi phù hợp

Có thể dùng các câu hỏi sau để lựa chọn:

| Câu hỏi | Gợi ý lựa chọn |
|---|---|
| Kết quả chỉ cần theo giờ, ngày hoặc kỳ kế toán? | Batch thường đơn giản và dễ đối chiếu |
| Kết quả cần cập nhật thường xuyên nhưng có thể chấp nhận độ trễ ngắn? | Incremental hoặc micro-batch |
| Hành động cần được kích hoạt khi một sự kiện nghiệp vụ xảy ra? | Reactive/change-driven |
| Dữ liệu đến liên tục, không có điểm kết thúc rõ ràng? | Streaming với trạng thái và chính sách thời gian |
| Có thể tính lại toàn bộ dễ dàng và dữ liệu không quá lớn? | Batch có thể là lựa chọn dễ vận hành |
| Tính lại toàn bộ quá tốn kém nhưng thay đổi thường nhỏ? | Incremental có thể giảm chi phí |
| Thông điệp có thể lặp, đến muộn hoặc sai thứ tự? | Cần idempotency, versioning, replay và reconciliation |
| Có tác dụng phụ bên ngoài? | Cần ranh giới giao dịch, outbox/inbox và xử lý bù |

Không nhất thiết phải chọn duy nhất một mô hình. Một kiến trúc có thể nhận sự kiện reactive để cập nhật nhanh, dùng incremental để duy trì báo cáo, rồi chạy batch định kỳ để đối chiếu và sửa sai lệch. Điều quan trọng là mỗi đường xử lý phải có cùng cách hiểu về trạng thái nghiệp vụ và có quy tắc rõ ràng khi kết quả tạm thời khác kết quả đã chốt.

## 13. Checklist khi thiết kế thực thi theo thay đổi

1. Đầu vào là tập hữu hạn theo kỳ hay luồng sự kiện liên tục?
2. Kết quả cần được cập nhật trong bao lâu sau khi dữ liệu thay đổi?
3. Có thể tính lại toàn bộ hay phải duy trì trạng thái và delta?
4. Dữ liệu có thể được thêm, sửa, xóa hoặc đảo trạng thái không?
5. Sự kiện có thể lặp, đến muộn, mất hoặc sai thứ tự không?
6. Dùng event time hay processing time; cửa sổ và watermark được định nghĩa thế nào?
7. Consumer cần backpressure, giới hạn hàng đợi và cơ chế retry nào?
8. Tác dụng phụ nào có thể xảy ra, và thao tác có idempotent không?
9. Checkpoint, replay và reconciliation giúp phục hồi và kiểm tra đúng đắn ra sao?
10. Có thể so sánh kết quả incremental/reactive với kết quả batch tham chiếu không?

Lập trình khai báo giúp mô tả điều kiện của kết quả; batch, incremental và reactive quyết định cách hệ thống tổ chức việc tính kết quả khi dữ liệu có sẵn hoặc tiếp tục thay đổi. Khi hiểu rõ cả hai phần, ta có thể chọn cách thực thi đáp ứng độ trễ, chi phí và tính đúng đắn của nghiệp vụ, đồng thời kiểm soát được sự kiện lặp, thay đổi muộn và tác dụng phụ.
