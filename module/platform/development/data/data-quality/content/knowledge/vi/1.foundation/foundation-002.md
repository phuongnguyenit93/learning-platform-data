# Dữ liệu kém chất lượng ảnh hưởng thế nào đến nghiệp vụ và hệ thống

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao dữ liệu **đúng định dạng** vẫn có thể gây thiệt hại cho nghiệp vụ.
- Phân tích tác động của dữ liệu thiếu, không hợp lệ, không chính xác, không nhất quán, trùng lặp hoặc đến muộn lên quy trình vận hành, báo cáo và hệ thống phần mềm.
- Lần theo đường đi của một lỗi dữ liệu từ nguồn phát sinh đến các dịch vụ, kho dữ liệu và quyết định sử dụng dữ liệu đó.
- Ước lượng chi phí trực tiếp của lỗi dữ liệu bằng những giả định và đơn vị đo rõ ràng.
- Đề xuất phép đo, điểm kiểm soát và cách xử lý lỗi phù hợp với mức độ ảnh hưởng nghiệp vụ.

**Bối cảnh:** Trong module **DATA_QUALITY**, chất lượng dữ liệu được đánh giá theo sáu khía cạnh: **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Kiểm tra cú pháp hoặc kiểu dữ liệu chỉ là một phần nhỏ. Các kỹ thuật data profiling, quy tắc nghiệp vụ, SQL/Java, xử lý bản ghi lỗi và giám sát pipeline cần phục vụ mục tiêu cuối cùng: các quyết định và hoạt động dựa trên dữ liệu phải đáng tin cậy.

## 1. Khi nào dữ liệu trở thành một vấn đề kinh doanh?

Dữ liệu có chất lượng tốt khi nó **phù hợp với mục đích sử dụng đã xác định**. Một giá trị có thể hợp lệ về mặt kỹ thuật nhưng sai về mặt nghiệp vụ:

- `amount_vnd = 50000000` là số dương, đúng kiểu `NUMERIC`, nhưng có thể sai nếu giao dịch thực tế chỉ có `500000` đồng.
- `status = 'PAID'` nằm trong danh sách trạng thái cho phép, nhưng không chính xác nếu cổng thanh toán ghi nhận giao dịch thất bại.
- `shipping_address = NULL` có thể chấp nhận được với đơn nhận tại cửa hàng; với đơn cần giao tận nơi, nó làm quy trình giao hàng bị dừng.
- Hai dòng cùng `customer_id` có thể là hai sự kiện mua hàng hợp lệ; hai bản ghi *trạng thái hiện tại* cùng `order_id` trong bảng yêu cầu một dòng cho mỗi đơn có thể là lỗi trùng lặp.
- Bản ghi bán hàng đầy đủ và chính xác nhưng chỉ xuất hiện trên dashboard sau thời điểm chốt tồn kho vẫn có thể dẫn đến quyết định sai.

Vì vậy, không thể kết luận chất lượng chỉ từ việc chạy thành công câu lệnh `INSERT`, parse được JSON hay đáp ứng kiểu dữ liệu. Phải biết dữ liệu mô tả **thực thể hoặc sự kiện nào**, phục vụ **quyết định hoặc quy trình nào**, và mức sai lệch nào thực sự có hậu quả.

Một chuỗi tác động phổ biến là:

> Lỗi tại nguồn → lỗi đi qua bước xử lý hoặc phép nối dữ liệu → kết quả sai ở hệ thống tiêu thụ → hành động nghiệp vụ sai hoặc bị trì hoãn → phát sinh chi phí, rủi ro và mất niềm tin.

Không phải mọi lỗi đều gây tổn thất như nhau. Sai dấu cách ở một trường mô tả nội bộ thường ít nghiêm trọng hơn sai tài khoản hoàn tiền; sai lệch tồn kho năm phút có thể chấp nhận được với báo cáo tháng nhưng không phù hợp với dịch vụ kiểm tra hàng còn trước khi đặt mua.

## 2. Sáu khía cạnh chất lượng và hậu quả điển hình

| Khía cạnh | Biểu hiện | Tác động nghiệp vụ | Tác động hệ thống |
| --- | --- | --- | --- |
| **Đầy đủ (Completeness)** | Đơn đã thanh toán nhưng thiếu địa chỉ giao hàng bắt buộc | Nhân viên phải bổ sung thủ công, chậm giao, tăng yêu cầu hỗ trợ | Bản ghi không qua được bước tạo vận đơn; hàng đợi xử lý ngoại lệ tăng |
| **Hợp lệ (Validity)** | `amount_vnd = -50000` trong loại đơn quy định số tiền phải dương; trạng thái không thuộc tập cho phép | Quy trình đối soát, tính phí hoặc lập hóa đơn không thực hiện được | Ràng buộc dữ liệu bị vi phạm, job lỗi, API trả lỗi hoặc bản ghi bị loại |
| **Chính xác (Accuracy)** | Tổng tiền lưu là 5 triệu thay vì 500 nghìn dù vẫn là số dương hợp lệ | Hạch toán, hoàn tiền, ưu đãi và báo cáo doanh thu sai | Hệ thống tự động xử lý theo giá trị sai; việc so sánh cần nguồn chuẩn độc lập |
| **Nhất quán (Consistency)** | Dịch vụ đơn hàng ghi `PAID`, sổ giao dịch đã chuyển `REFUNDED` nhưng bản báo cáo chưa cập nhật | Bộ phận tài chính và vận hành nhìn thấy hai bức tranh khác nhau | Đồng bộ chéo hệ thống, quy tắc trạng thái và các phép `JOIN` cho kết quả mâu thuẫn |
| **Duy nhất (Uniqueness)** | Cùng một đơn xuất hiện hai lần trong bảng chỉ được có một dòng cho mỗi `order_id` | Đếm dư số đơn hoặc doanh thu; có thể xử lý vận đơn hai lần nếu thiếu cơ chế chống lặp | `JOIN` nhân bản dòng, tổng hợp bị phóng đại, tài nguyên xử lý tăng |
| **Kịp thời (Timeliness)** | Sự kiện thanh toán đến kho dữ liệu sau 3 giờ trong khi nghiệp vụ cần cập nhật trong 15 phút | Phân bổ tồn kho, chăm sóc khách hoặc điều hành chiến dịch dựa trên thông tin cũ | Pipeline trễ, cửa sổ tính toán thiếu sự kiện, phải điều chỉnh hoặc tính lại kết quả |

Các khía cạnh có thể cùng bị vi phạm. Một đơn vừa thiếu `customer_id`, vừa đến muộn, vừa bị ghi lặp không nên chỉ nhận một nhãn “dữ liệu bẩn”. Cần giữ lại **các mã lỗi riêng biệt** để xác định nguyên nhân và cách xử lý. Ngược lại, tổng số lỗi theo từng quy tắc có thể lớn hơn số bản ghi lỗi vì một bản ghi vi phạm nhiều quy tắc.

### Phân biệt những khái niệm dễ nhầm

**Hợp lệ không đồng nghĩa với chính xác.** Regex có thể xác nhận số điện thoại có đủ chữ số, nhưng không chứng minh đó là số của khách hàng. `amount_vnd > 0` không chứng minh số tiền bằng giao dịch thực tế; muốn xác minh cần đối chiếu chứng từ, cổng thanh toán hoặc nguồn được xác định là chuẩn.

**Đầy đủ phụ thuộc ngữ cảnh.** Không nên xem tất cả giá trị `NULL` là lỗi. Điều kiện “phải có địa chỉ” chỉ nên áp dụng khi `delivery_method = 'SHIP'` và đơn đang ở trạng thái cần giao. Tỷ lệ đầy đủ phải tính trên **nhóm bản ghi buộc phải có trường đó**, không phải toàn bộ bản ghi bất kể nghiệp vụ.

**Duy nhất phải gắn với khóa nghiệp vụ và hạt dữ liệu (*grain*).** Trong bảng sự kiện, nhiều dòng cho một `order_id` có thể biểu diễn các lần thay đổi trạng thái. Trong bảng snapshot quy định một đơn chỉ có một dòng, chính những dòng đó lại có thể là lỗi. Quy tắc trùng lặp vì thế cần xác định rõ *một dòng đại diện cho điều gì*.

**Kịp thời khác với mới nhất theo đồng hồ.** Một bản ghi cũ có thể hoàn toàn đúng trong bảng lịch sử. Điều cần đo là độ trễ giữa thời điểm sự kiện xảy ra, thời điểm dữ liệu sẵn sàng cho người dùng và **hạn chót của nghiệp vụ**. Không được tự động đánh dấu mọi đơn được tạo từ hôm qua là “dữ liệu lỗi thời”.

## 3. Lỗi dữ liệu lan truyền như thế nào?

Xét luồng xử lý đơn hàng minh họa sau:

```mermaid
flowchart LR
    A["Ứng dụng đặt hàng"] --> B["Sự kiện / dữ liệu nguồn"]
    B --> C{"Cổng kiểm soát chất lượng"}
    C -->|Đạt quy tắc| D["Dữ liệu đã chuẩn hóa"]
    C -->|Không đạt| Q["Vùng cách ly + mã lỗi"]
    D --> E["Dịch vụ giao hàng"]
    D --> F["Kho dữ liệu & dashboard"]
    D --> G["Đối soát thanh toán"]
    Q --> H["Xác minh / sửa / nạp lại"]
    H --> C
```

Nếu dữ liệu sai lọt qua cổng kiểm soát, một lỗi ban đầu có thể xuất hiện ở nhiều hệ thống:

1. **Nguồn:** Người dùng nhập sai địa chỉ; ứng dụng cho phép lưu vì trường không được kiểm tra theo phương thức giao hàng.
2. **Tiếp nhận:** Sự kiện được nhận thành công và có JSON hợp lệ; hệ thống ghi log “ingestion success”, dù địa chỉ không dùng được.
3. **Biến đổi:** Job chuẩn hóa chỉ kiểm tra kiểu dữ liệu và ghi đơn vào bảng dùng chung.
4. **Tiêu thụ:** Dịch vụ giao hàng không tạo được vận đơn. Báo cáo vẫn đếm đơn này là “đủ điều kiện giao”, làm sai tỷ lệ hoàn thành đơn.
5. **Khắc phục:** Nhân viên liên hệ khách, cập nhật bản ghi, nạp lại dữ liệu; nếu quá trình nạp lại thiếu tính *idempotent*, một lỗi trùng đơn mới có thể xuất hiện.

Tác động ở đây không chỉ nằm ở bản ghi đầu vào. Nó còn phụ thuộc vào **số lượng hệ thống sử dụng bản ghi**, **mức độ tự động hóa** và **thời gian phát hiện lỗi**. Càng phát hiện muộn, phạm vi kết quả cần kiểm tra và sửa lại thường càng rộng.

### Tại sao hệ thống chạy “xanh” vẫn có thể tạo dữ liệu xấu?

Trạng thái kỹ thuật như HTTP `200`, job `SUCCESS` hoặc không có exception chỉ cho biết thao tác tương ứng đã hoàn tất theo điều kiện kỹ thuật. Nó không xác nhận rằng:

- Số lượng bản ghi nhận được bằng số lượng bản ghi đáng lẽ phải có.
- Dữ liệu phản ánh đúng giao dịch ngoài đời thực.
- Bản ghi không bị nhân đôi qua các lần thử lại hoặc phép nối bảng.
- Dữ liệu được cập nhật trước thời điểm quyết định.
- Các hệ thống dùng cùng định nghĩa chỉ số và cùng phiên bản trạng thái.

Do đó, giám sát tính sẵn sàng của pipeline và giám sát **chất lượng đầu ra** là hai loại kiểm soát bổ sung cho nhau.

## 4. Tác động trực tiếp lên nghiệp vụ

### 4.1. Vận hành và trải nghiệm khách hàng

Thiếu mã khách hàng, địa chỉ giao hàng không dùng được hoặc mã sản phẩm không khớp danh mục có thể làm quy trình tự động bị dừng. Hệ quả là phát sinh hàng đợi xử lý ngoại lệ, thao tác nhập lại, cuộc gọi xác minh và đơn hàng giao chậm. Cùng một lỗi có thể làm người dùng phải nhập lại thông tin nhiều lần và mất niềm tin vào dịch vụ.

Trường hợp nghiêm trọng hơn xảy ra khi hệ thống **không dừng** mà tiếp tục dùng dữ liệu sai: giao đến địa chỉ không đúng, gửi thông báo tới sai người nhận hoặc phân bổ số lượng hàng vượt tồn kho thực tế.

### 4.2. Tài chính và kiểm soát

Các lỗi về số tiền, tiền tệ, trạng thái giao dịch hoặc bản ghi trùng có thể làm sai doanh thu, công nợ, tính thuế, hoàn tiền và đối soát. Một báo cáo cộng tổng `amount_vnd` từ bảng có bản ghi trùng sẽ sai dù câu lệnh `SUM` chạy hoàn toàn bình thường.

Ví dụ, nếu 10 đơn có giá trị 300.000 đồng bị ghi thêm một bản sao trong báo cáo và câu lệnh cộng tổng không loại bản sao, doanh thu hiển thị sẽ cao hơn **3.000.000 đồng**. Tuy nhiên, không thể suy ra tự động rằng tiền thực nhận hoặc sổ cái cũng sai: điều đó phụ thuộc vào việc hệ thống thanh toán và kế toán có cùng dùng tập dữ liệu bị lặp hay không.

### 4.3. Ra quyết định và phân tích

Dữ liệu sai có thể thay đổi mẫu số của tỷ lệ chuyển đổi, che khuất doanh thu bị hoàn hoặc tạo ấn tượng rằng một khu vực bán hàng hiệu quả hơn thực tế. Dữ liệu đến muộn gây ra “sự thật thay đổi theo thời gian”: dashboard 9 giờ sáng và báo cáo chốt ngày có số khác nhau, dù chúng được tạo từ cùng một nguồn.

Nếu người xem không biết thời điểm cập nhật, mức độ đầy đủ và quy tắc tính, họ có thể đưa ra quyết định nhập hàng, phân bổ ngân sách hoặc đánh giá nhân viên trên kết quả sai lệch. Dần dần, các nhóm tự tạo bảng riêng để đối chiếu, dẫn đến nhiều “nguồn sự thật” không thống nhất.

### 4.4. Rủi ro, tuân thủ và danh tiếng

Thông tin định danh không chính xác hoặc phân loại khách hàng sai có thể gây khó khăn cho kiểm toán, xử lý khiếu nại, thực hiện quyền của chủ thể dữ liệu hoặc chứng minh nguồn gốc số liệu. Lỗi liên kết giữa khách hàng và giao dịch còn có nguy cơ tiết lộ thông tin cho sai người nhận. Mức độ tác động phụ thuộc vào loại dữ liệu, quy định áp dụng và cách hệ thống sử dụng dữ liệu; không phải mọi lỗi đều mặc nhiên là vi phạm pháp luật.

## 5. Tác động lên kiến trúc và vận hành hệ thống

| Thành phần | Cơ chế gây lỗi | Hậu quả cần quan sát |
| --- | --- | --- |
| **API và dịch vụ giao dịch** | Giá trị thiếu hoặc trái quy tắc đến bước xử lý muộn | Lỗi 4xx/5xx, retry, giao dịch bị treo, hành động sai nếu hệ thống ngầm dùng giá trị mặc định |
| **Cơ sở dữ liệu giao dịch** | Thiếu khóa duy nhất, khóa ngoại hoặc kiểm tra điều kiện | Bản ghi mồ côi, dữ liệu trùng, thay đổi trạng thái không hợp lệ |
| **ETL/ELT và message consumer** | Bản ghi không parse được, schema thay đổi, event đến muộn hoặc phát lại | Job thất bại, dữ liệu cách ly tăng, xử lý lại, lệch watermark |
| **Kho dữ liệu / BI** | Ghép bảng sai cấp độ, trùng khóa, khác định nghĩa KPI | `JOIN` nhân số dòng, đếm dư, báo cáo các nhóm không khớp nhau |
| **Tìm kiếm, gợi ý, mô hình học máy** | Thuộc tính thiếu/sai, nhãn không chính xác, dữ liệu huấn luyện lệch phân bố | Kết quả tìm kiếm, phân khúc và dự báo kém tin cậy; phải điều tra chất lượng tập dữ liệu |
| **Giám sát và vận hành** | Chỉ có chỉ số uptime, thiếu kiểm tra dữ liệu | Sự cố âm thầm kéo dài dù các job vẫn báo thành công |

Một cơ chế đặc biệt cần chú ý là **nhân bản số dòng khi nối bảng**. Giả sử đơn `O-7` có 3 dòng hàng và 2 sự kiện thanh toán. Nếu nối trực tiếp cả hai bảng chi tiết theo `order_id`, kết quả có thể chứa `3 × 2 = 6` dòng. Khi đó cộng lại `order_amount` ở cấp đơn sẽ phóng đại doanh thu. Giải pháp là xác định rõ *grain*, tổng hợp mỗi tập dữ liệu về cùng cấp độ trước khi nối, hoặc chọn đúng bản ghi có hiệu lực theo quy tắc đã thống nhất.

Một cơ chế khác là **retry thiếu idempotency**: cùng một sự kiện được xử lý lại sau timeout và tạo thêm bản ghi hoặc hành động nghiệp vụ. Có thể bảo vệ bằng khóa sự kiện/khóa nghiệp vụ và chiến lược upsert hoặc ghi nhận idempotency phù hợp. Việc nhìn thấy hai event giống nhau trong log chưa đủ để kết luận đã có hai giao dịch thực.

## 6. Định lượng mức ảnh hưởng bằng một tình huống cụ thể

Giả sử một doanh nghiệp có **10.000 đơn hàng phải giao mỗi tháng**. Qua profiling, nhóm dữ liệu phát hiện **2% đơn thiếu địa chỉ bắt buộc**. Mỗi đơn cần trung bình **15 phút** xử lý thủ công. Chi phí nhân công quy đổi là **60.000 đồng/giờ**.

| Bước tính | Công thức | Kết quả |
| --- | --- | --- |
| Số đơn phải xử lý | `10.000 × 2%` | **200 đơn/tháng** |
| Thời gian xử lý lại | `200 × 15 phút` | **3.000 phút = 50 giờ/tháng** |
| Chi phí nhân công trực tiếp | `50 giờ × 60.000 đồng/giờ` | **3.000.000 đồng/tháng** |

Đây là **ước tính minh họa**, dựa trên giả định tất cả 200 đơn đều phải sửa và thời gian, đơn giá bình quân đúng như đã nêu. Chưa bao gồm phí giao lại, chi phí hỗ trợ khách hàng, hoàn đơn hoặc mất doanh thu; không nên tự cộng các khoản đó khi chưa có dữ liệu đo lường.

Để đo mức ảnh hưởng thật, cần nối kết **lỗi dữ liệu** với **kết quả nghiệp vụ** theo cùng thực thể và khoảng thời gian, chẳng hạn: đơn bị thiếu địa chỉ có tỷ lệ giao trễ bao nhiêu, chậm bao lâu, chi phí xử lý lại được ghi nhận thế nào. Chỉ số tương quan không tự chứng minh quan hệ nhân quả; nên kiểm tra thêm các yếu tố như hãng vận chuyển, khu vực, ngày cao điểm và thay đổi quy trình.

Một mô hình đơn giản để phân loại chi phí là:

\[
\text{Chi phí ước tính} = \text{Số trường hợp bị ảnh hưởng} \times \text{Chi phí xử lý tăng thêm mỗi trường hợp}
\]

Với những ảnh hưởng khó quy tiền (độ trễ báo cáo, suy giảm niềm tin, rủi ro tuân thủ), có thể sử dụng các chỉ số trực tiếp như số giờ gián đoạn, số báo cáo phải phát hành lại, tỷ lệ giao hàng đúng hạn hoặc số lần đối soát không khớp.

## 7. Đo chất lượng dữ liệu bằng SQL và liên hệ với tác động

Ví dụ sau giả định một bảng PostgreSQL `staging_orders` dùng để tiếp nhận **một snapshot trạng thái cho mỗi đơn**. Bảng có các cột:

```text
order_id TEXT, customer_id TEXT, status TEXT,
amount_vnd NUMERIC, shipping_address TEXT,
event_at TIMESTAMPTZ, ingested_at TIMESTAMPTZ
```

Trong ví dụ, mọi đơn `PAID` đều cần giao tận nơi; `amount_vnd` phải lớn hơn 0; trạng thái hợp lệ là `PAID`, `CANCELLED`, `REFUNDED`; dữ liệu dự kiến sẵn sàng trong **15 phút** từ thời điểm sự kiện, cho phép đồng hồ nguồn lệch sớm tối đa **5 phút**. Đây là **quy tắc giả định của hệ thống ví dụ**, không phải ngưỡng áp dụng chung cho mọi sản phẩm.

```sql
-- PostgreSQL: profiling các dòng được tiếp nhận trong 24 giờ gần nhất.
WITH batch AS (
    SELECT order_id, customer_id, status, amount_vnd,
           shipping_address, event_at, ingested_at
    FROM staging_orders
    WHERE ingested_at >= NOW() - INTERVAL '24 hours'
),
duplicate_ids AS (
    SELECT order_id
    FROM batch
    WHERE order_id IS NOT NULL
    GROUP BY order_id
    HAVING COUNT(*) > 1
),
flags AS (
    SELECT b.*,
           (order_id IS NULL OR BTRIM(order_id) = '')
               AS missing_order_id,
           (status = 'PAID' AND
                (shipping_address IS NULL OR BTRIM(shipping_address) = ''))
               AS paid_missing_address,
           (amount_vnd IS NULL OR amount_vnd <= 0)
               AS invalid_amount,
           (status IS NULL OR
                status NOT IN ('PAID', 'CANCELLED', 'REFUNDED'))
               AS invalid_status,
           (event_at IS NULL OR
                ingested_at < event_at - INTERVAL '5 minutes' OR
                ingested_at - event_at > INTERVAL '15 minutes')
               AS event_latency_issue
    FROM batch b
)
SELECT COUNT(*) AS total_rows,
       COUNT(*) FILTER (WHERE missing_order_id)
           AS rows_missing_order_id,
       COUNT(*) FILTER (WHERE paid_missing_address)
           AS paid_rows_missing_address,
       ROUND(
           100.0 * COUNT(*) FILTER (WHERE paid_missing_address)
           / NULLIF(COUNT(*) FILTER (WHERE status = 'PAID'), 0), 2
       ) AS paid_missing_address_pct,
       COUNT(*) FILTER (WHERE invalid_amount)
           AS rows_invalid_amount,
       COUNT(*) FILTER (WHERE invalid_status)
           AS rows_invalid_status,
       COUNT(*) FILTER (
           WHERE order_id IN (SELECT order_id FROM duplicate_ids)
       ) AS rows_with_duplicate_id,
       COUNT(*) FILTER (WHERE event_latency_issue)
           AS rows_outside_latency_rule
FROM flags;
```

**Cách đọc và giới hạn của kết quả:**

- `paid_missing_address_pct` có mẫu số là các dòng `PAID`, vì địa chỉ chỉ bắt buộc trong nhóm này. Khi bảng có bản ghi trùng, cần xử lý hoặc báo cáo riêng ảnh hưởng của bản ghi trùng trước khi diễn giải tỷ lệ theo **số đơn duy nhất**.
- `rows_with_duplicate_id` đếm **các dòng thuộc nhóm khóa trùng** trong batch, không phải số bản ghi dư hay số đơn đã bị giao hai lần. Quy tắc này chỉ đúng vì *grain* của bảng ví dụ là một dòng cho một đơn; ở bảng event log cần thiết kế quy tắc khác.
- `rows_outside_latency_rule` đo độ trễ tiếp nhận theo `event_at` và `ingested_at`, không chứng minh toàn bộ dashboard đã cập nhật đúng hạn. Muốn kiểm tra thời gian dữ liệu thực sự có thể sử dụng, cần thêm timestamp của lần xử lý/commit thành công ở hệ thống đích.
- Batch dùng `ingested_at` trong 24 giờ; các dòng chưa bao giờ được tiếp nhận sẽ **không xuất hiện trong truy vấn**. Để phát hiện **thiếu sự kiện**, phải đối chiếu số lượng hoặc định danh từ nguồn, log vận chuyển hay sổ giao dịch chuẩn.
- Kết quả `NULL` ở tỷ lệ phần trăm có thể có nghĩa là **không có đơn `PAID` trong batch**, không đồng nghĩa tỷ lệ lỗi bằng 0.

Để theo dõi độ mới của toàn bộ luồng, có thể đo thời gian từ lần tiếp nhận cuối cùng:

```sql
SELECT EXTRACT(EPOCH FROM (NOW() - MAX(ingested_at))) / 60.0
           AS minutes_since_latest_ingestion
FROM staging_orders;
```

Chỉ số trên có ý nghĩa khi nguồn **được kỳ vọng tiếp tục phát sinh dữ liệu** theo lịch đã biết. Một nguồn theo lô chạy mỗi đêm không nên bị cảnh báo chỉ vì không có sự kiện trong 15 phút gần nhất.

### Phân biệt phép đo chất lượng với phép đo hậu quả

| Chỉ số chất lượng | Chỉ số hậu quả nghiệp vụ cần theo dõi cùng |
| --- | --- |
| Tỷ lệ đơn giao hàng thiếu địa chỉ | Số đơn cần liên hệ bổ sung, thời gian tạo vận đơn, tỷ lệ giao đúng hạn |
| Số bản ghi trùng khóa đơn | Chênh lệch số đơn và doanh thu khi đối chiếu với nguồn giao dịch chuẩn |
| Tỷ lệ số tiền sai khi đối soát | Số giao dịch đối soát lệch, thời gian đóng sổ, tiền phải điều chỉnh |
| Độ trễ p95 từ sự kiện đến dữ liệu có thể dùng | Số quyết định hoặc báo cáo không đáp ứng hạn chót cập nhật |
| Số quan hệ đơn–khách hàng không tìm thấy khóa tham chiếu | Số đơn không thể chăm sóc/định tuyến tự động |

Không nên tổng hợp sáu khía cạnh thành một “điểm chất lượng” duy nhất rồi bỏ qua ngữ cảnh. Một hệ thống đạt 99,9% bản ghi hợp lệ vẫn có thể không đáp ứng được nghiệp vụ nếu 0,1% còn lại là các giao dịch thanh toán giá trị cao hoặc dữ liệu cần dùng trong quyết định thời gian thực.

## 8. Kiểm soát sớm bằng Java: báo lỗi có cấu trúc

SQL thích hợp để profiling một tập dữ liệu; kiểm tra ngay tại điểm tiếp nhận cũng giúp tránh truyền lỗi đi xa. Ví dụ Java 17+ dưới đây gom **nhiều lỗi trên một bản ghi** và trả về mã lỗi thay vì chỉ ném exception chung:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public class OrderQuality {
    record Order(String orderId, String status,
                 BigDecimal amountVnd, String shippingAddress) {}

    static List<String> validate(Order order) {
        List<String> errors = new ArrayList<>();

        if (order.orderId() == null || order.orderId().isBlank()) {
            errors.add("MISSING_ORDER_ID");
        }
        if (order.amountVnd() == null || order.amountVnd().signum() <= 0) {
            errors.add("INVALID_AMOUNT");
        }
        if (order.status() == null ||
                !Set.of("PAID", "CANCELLED", "REFUNDED")
                    .contains(order.status())) {
            errors.add("INVALID_STATUS");
        }
        if ("PAID".equals(order.status()) &&
                (order.shippingAddress() == null ||
                 order.shippingAddress().isBlank())) {
            errors.add("MISSING_SHIPPING_ADDRESS");
        }

        return List.copyOf(errors);
    }
}
```

Tầng tiếp nhận có thể lưu bản ghi bị lỗi vào **quarantine** kèm mã lỗi, thời điểm, nguồn và phiên bản quy tắc; gửi cảnh báo phù hợp và chỉ cho luồng chính xử lý bản ghi đạt điều kiện. Trong thực tế cần bảo vệ dữ liệu cá nhân trong log/vùng cách ly và quản lý thời hạn lưu trữ. Ví dụ Java trên **không** kiểm tra tính chính xác của số tiền với cổng thanh toán hay phát hiện trùng khóa xuyên nhiều bản ghi; các kiểm tra đó cần nguồn chuẩn hoặc trạng thái lưu trữ và ràng buộc phù hợp.

Không phải lỗi nào cũng nên chặn giao dịch. Ví dụ bản ghi thanh toán quan trọng thiếu `order_id` có thể cần cách ly ngay; một trường mô tả tùy chọn sai chính tả có thể được chấp nhận, gắn cờ và sửa sau. Việc chặn quá mức cũng có thể gây sự cố sẵn sàng dịch vụ, vì vậy mức nghiêm trọng phải gắn với hậu quả cụ thể.

## 9. Ưu tiên sửa và ngăn lỗi lặp lại

Một quy trình thực tế có thể đi theo các bước sau:

1. **Xác định triệu chứng và mức ảnh hưởng.** Ghi quy tắc bị vi phạm, số dòng/số thực thể ảnh hưởng, nhóm khách hàng, hệ thống tiêu thụ, thời điểm bắt đầu và những quyết định có thể sai.
2. **Giới hạn phạm vi lan truyền.** Cách ly dữ liệu hỏng, chặn tác vụ nguy hiểm hoặc tạm gắn cờ báo cáo chưa đáng tin cậy, theo yêu cầu vận hành của hệ thống. Không mặc định xóa dữ liệu gốc.
3. **Truy nguyên bằng lineage và đối chiếu nguồn.** Kiểm tra dữ liệu ban đầu, lịch sử biến đổi, mã nguồn quy tắc, lần retry, khóa join, thời điểm event/ingestion/processing và hệ thống chuẩn chịu trách nhiệm.
4. **Khôi phục bằng cách có thể kiểm chứng.** Sửa tại nguồn hoặc theo quy tắc được phê duyệt, ghi nhận lịch sử thay đổi; nạp lại/backfill với cơ chế idempotent để tránh phát sinh bản sao.
5. **Đo lại đầu ra và tác động.** Chạy profiling, đối soát tổng tiền/định danh và kiểm tra dashboard, dịch vụ giao hàng hoặc sổ kế toán đã thực sự nhất quán sau sửa.
6. **Ngăn tái diễn.** Bổ sung ràng buộc ở API/cơ sở dữ liệu, contract test, kiểm tra SQL trong pipeline, cảnh báo theo ngưỡng và người sở hữu quy tắc.

Để ưu tiên, hãy hỏi: lỗi này có thể dẫn đến **hành động không thể đảo ngược** (ví dụ hoàn tiền sai) không, đang ảnh hưởng bao nhiêu giao dịch, phát hiện sau bao lâu, có thể sửa tự động hay cần xác minh, và đã lan đến những hệ thống nào? Tỷ lệ lỗi nhỏ không có nghĩa là ưu tiên thấp nếu tác động nghiêm trọng.

### Theo dõi liên tục

Một bộ giám sát phù hợp thường kết hợp:

- **Chất lượng theo quy tắc:** tỷ lệ đầy đủ có điều kiện, tỷ lệ vi phạm miền giá trị, bản ghi trùng khóa, đối soát nguồn chuẩn, khóa tham chiếu mồ côi.
- **Sức khỏe luồng:** số dòng vào/ra, tỷ lệ bản ghi bị cách ly, độ trễ event-to-availability, số lần retry/backfill và thời điểm commit thành công cuối cùng.
- **Kết quả nghiệp vụ:** tỷ lệ giao đúng hạn, số giao dịch đối soát lệch, thời gian xử lý ngoại lệ, số báo cáo phải phát hành lại.

Ngưỡng cảnh báo phải xuất phát từ **SLA/SLO nghiệp vụ và đặc điểm phân phối dữ liệu**. Chẳng hạn, nguồn cập nhật theo giờ không thể dùng cùng ngưỡng freshness với stream thời gian thực. Cần phân biệt sự cố cần báo động tức thì với xu hướng suy giảm nên đưa vào báo cáo định kỳ; đồng thời lưu phiên bản quy tắc để giải thích vì sao một bản ghi hôm nay bị gắn cờ khác hôm qua.

## 10. Tình huống thực hành tổng hợp

Nhóm vận hành phản ánh: “Dashboard doanh thu cao hơn số đã đối soát, trong khi một số đơn trả tiền vẫn chưa tạo được vận đơn.” Nhóm kỹ thuật quan sát thấy các job ingest và transform đều `SUCCESS`.

Thay vì chỉ kiểm tra định dạng, cần làm rõ ba tuyến điều tra:

| Câu hỏi | Phép kiểm tra phù hợp | Điều có thể kết luận |
| --- | --- | --- |
| Có đơn bị nhân đôi trong bảng dùng để tính doanh thu? | Profiling `order_id` theo *grain*; kiểm tra lịch sử retry/upsert; đối soát với đơn chuẩn | Xác định vị trí và số bản ghi trùng, sau đó mới tính mức doanh thu bị cộng dư |
| Đơn `PAID` không thể giao có thiếu dữ liệu bắt buộc? | Tỷ lệ địa chỉ thiếu **trong nhóm phải giao hàng**; đối chiếu lỗi tạo vận đơn | Phân loại số đơn bị chặn và lượng công việc xử lý lại |
| Trạng thái thanh toán hoặc đơn hàng có đến muộn, không nhất quán? | So sánh event time, ingestion time, thời điểm dữ liệu sẵn sàng, trạng thái ở nguồn chuẩn | Phát hiện độ trễ/chênh trạng thái và xác định báo cáo nào cần được tính lại |

Chỉ khi có kết quả đối chiếu mới quyết định nên sửa mã nguồn phát sự kiện, bổ sung khóa chống lặp, điều chỉnh quy tắc nhập liệu, thay đổi phép nối bảng hay backfill các partition bị ảnh hưởng. **Job chạy thành công là một tín hiệu vận hành; chất lượng dữ liệu và mức đúng của quyết định cần bằng chứng riêng.**

## Ghi nhớ

Chất lượng dữ liệu là vấn đề **nghiệp vụ lẫn kỹ thuật**. Cùng một lỗi có thể làm chậm xử lý đơn, tăng chi phí hỗ trợ, làm sai KPI, gây bất nhất giữa các dịch vụ và kéo dài thời gian khôi phục khi pipeline phải chạy lại. Muốn đánh giá đúng tác động, luôn xác định **mục đích sử dụng, quy tắc nghiệp vụ, grain của bảng, nguồn chuẩn, thời hạn cần dữ liệu và hệ thống tiêu thụ**. Dùng SQL/Java để đo và chặn lỗi, nhưng chỉ coi việc khắc phục hoàn tất khi kết quả nghiệp vụ và dữ liệu downstream đã được xác minh.
