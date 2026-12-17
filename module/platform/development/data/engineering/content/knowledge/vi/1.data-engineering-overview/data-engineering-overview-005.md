# Phân biệt ETL, ELT và các mô hình xử lý kết hợp

Một pipeline dữ liệu có thể đọc đơn hàng từ hệ thống bán hàng, chuẩn hóa tiền tệ, loại bỏ bản ghi trùng và tạo bảng doanh thu. Nếu mọi pipeline đều làm những việc đó, tại sao có kiến trúc gọi là ETL, có kiến trúc gọi là ELT?

Khác biệt cốt lõi nằm ở **thời điểm biến đổi so với lúc nạp vào hệ thống đích đang xét**, và **nơi thực thi phần biến đổi đó**. Khác biệt này ảnh hưởng đến khả năng lưu dữ liệu gốc, bảo vệ thông tin nhạy cảm, xử lý lại lịch sử, sử dụng tài nguyên và cách vận hành. Trong một nền tảng thực tế, nhiều đoạn ETL và ELT thường cùng tồn tại.

Bài học đặt các lựa chọn đó trong công việc kỹ thuật dữ liệu: thiết kế warehouse hoặc lakehouse, tiếp nhận theo lô hoặc liên tục, biến đổi bằng SQL, dbt, Spark và vận hành bằng quy trình DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích ba bước Extract, Transform, Load bằng một luồng dữ liệu cụ thể.
- Phân biệt ETL và ELT khi đã xác định rõ hệ thống đích và ranh giới pipeline.
- Nhận diện những kiến trúc kết hợp có biến đổi trước và sau khi nạp.
- Đánh giá lựa chọn theo yêu cầu dữ liệu, khả năng xử lý lại, giới hạn tài nguyên và kiểm soát truy cập.
- Phác thảo một pipeline có kiểm tra chất lượng, quản lý thay đổi, theo dõi nguồn gốc và cơ chế khôi phục.

## 2. Extract, Transform và Load thực sự làm gì?

### 2.1. Extract — đọc dữ liệu từ nguồn

Extract là lấy dữ liệu từ nguồn theo một cơ chế đã xác định. Nguồn có thể là cơ sở dữ liệu giao dịch, API, tệp, sự kiện ứng dụng hoặc hệ thống đối tác.

Các hình thức lấy dữ liệu thường gặp:

| Hình thức | Cách làm | Điều cần lưu ý |
|---|---|---|
| Trích xuất đầy đủ | Đọc toàn bộ tập dữ liệu trong phạm vi | Chi phí đọc, tính nhất quán của ảnh chụp, thời gian hoàn thành |
| Trích xuất tăng dần | Đọc phần mới hoặc thay đổi dựa trên mốc theo dõi | Cập nhật muộn, mốc trùng nhau, bản ghi xóa, cách khởi động lại |
| CDC — Change Data Capture | Thu nhận thay đổi như thêm, sửa, xóa từ nguồn | Snapshot ban đầu, vị trí đọc, thứ tự, phát lại và schema |
| Nhận sự kiện nghiệp vụ | Tiếp nhận sự kiện như đặt hàng, thanh toán, hoàn tiền | Hợp đồng sự kiện, tính đầy đủ và quan hệ với trạng thái nguồn |

Extract không nhất thiết là một bản sao nguyên xi không có xử lý. Ngay khi đọc nguồn, pipeline có thể chọn cột, lọc phạm vi hoặc chuyển đổi kiểu biểu diễn. Tuy vậy, cần ghi rõ các thay đổi đó thay vì dùng nhãn “raw” để che khuất việc đã loại bỏ thông tin.

Trích xuất tăng dần bằng `updated_at` thường đơn giản, nhưng không tự bao phủ xóa vật lý. Nó cũng có thể bỏ sót khi timestamp không phản ánh đúng mọi thay đổi hoặc khi nhiều bản ghi dùng chung một mốc mà điều kiện phân trang không được thiết kế cẩn thận.

### 2.2. Transform — thay đổi cấu trúc, giá trị hoặc ý nghĩa phục vụ sử dụng

Biến đổi có thể rất nhẹ hoặc rất sâu:

- Đổi kiểu ngày giờ, chuẩn hóa mã quốc gia, đổi tên cột.
- Kiểm tra định dạng, cách ly bản ghi lỗi và loại trùng theo quy tắc.
- Che hoặc thay thế định danh nhạy cảm theo thiết kế kiểm soát dữ liệu.
- Kết hợp đơn hàng, thanh toán và hoàn tiền.
- Áp dụng định nghĩa doanh thu, xây bảng chiều và bảng sự kiện.
- Tính đặc trưng cho mô hình hoặc tổng hợp dữ liệu theo cửa sổ thời gian.

Một phép biến đổi đúng cần nêu rõ đầu vào, đầu ra, grain — mỗi dòng đại diện cho điều gì — và quy tắc xử lý ngoại lệ. “Làm sạch dữ liệu” là mô tả quá rộng để triển khai hoặc kiểm tra.

Ví dụ, quy tắc “loại đơn hàng trùng” phải xác định trùng theo `order_id`, theo mã sự kiện hay theo toàn bộ nội dung. Hai phiên bản của cùng một đơn hàng có thể là hai thay đổi hợp lệ, không phải hai bản sao cần xóa.

### 2.3. Load — ghi dữ liệu vào hệ thống đích

Load là đưa dữ liệu vào đích của một đoạn pipeline. Đích có thể là bảng warehouse, bảng lakehouse, vùng tệp trên object storage hoặc hệ thống phục vụ ứng dụng.

Các cách ghi có những ý nghĩa khác nhau:

| Cách ghi | Ý nghĩa | Rủi ro nếu chọn sai |
|---|---|---|
| Append | Thêm dữ liệu mới | Nhân đôi nếu đọc lại hoặc chạy lại không an toàn |
| Upsert hoặc merge | Thêm mới hoặc cập nhật theo khóa và quy tắc | Bản ghi cũ ghi đè bản ghi mới, nhiều dòng cùng khóa |
| Replace partition | Thay toàn bộ một phạm vi phân vùng | Xóa nhầm dữ liệu ngoài phạm vi hoặc công bố dữ liệu chưa đủ |
| Full refresh | Xây lại toàn bộ tập đích | Tốn tài nguyên, mất lịch sử không còn ở nguồn, ảnh hưởng người dùng |

Nạp thành công cần được hiểu cùng điều kiện công bố. Nếu người dùng có thể đọc bảng giữa lúc nó mới được ghi một nửa, pipeline chưa tạo ra một ảnh dữ liệu đáng tin cậy. Tùy nền tảng, có thể cần ghi vào bảng tạm rồi công bố, giao dịch bảng hoặc cơ chế thay thế có tính nguyên tử phù hợp.

## 3. ETL: biến đổi trước khi nạp vào đích phân tích

ETL là **Extract → Transform → Load**. Trong mô hình điển hình, dữ liệu được đọc từ nguồn, xử lý trong một môi trường trung gian rồi nạp kết quả đã biến đổi vào warehouse hoặc một đích phục vụ phân tích.

```mermaid
flowchart LR
    A[Nguồn nghiệp vụ] --> B[Extract]
    B --> C[Transform trong môi trường xử lý]
    C --> D[Load]
    D --> E[(Đích phân tích)]
```

Ví dụ:

1. Đọc các thanh toán phát sinh từ nguồn.
2. Trong môi trường xử lý, kiểm tra khóa, chuẩn hóa đơn vị tiền, loại bản sao và áp dụng quy tắc phân loại.
3. Nạp bảng thanh toán chuẩn hóa vào warehouse.

Môi trường biến đổi có thể dùng một dịch vụ ETL, mã ứng dụng, SQL trên một hệ thống trung gian hoặc Spark. Spark không đồng nghĩa với ETL; nó chỉ đóng vai trò ETL trong ví dụ này vì phép biến đổi diễn ra trước lần nạp vào đích đã chọn.

### 3.1. Khi nào cách tổ chức này hữu ích?

ETL phù hợp khi có lý do thực tế để xử lý trước khi dữ liệu vào đích, chẳng hạn:

- Đích không có năng lực biến đổi cần thiết hoặc tài nguyên xử lý bị giới hạn.
- Chỉ một phần dữ liệu nguồn được phép xuất hiện ở đích phân tích.
- Cần giảm đáng kể khối lượng nạp bằng cách lọc hoặc tổng hợp sớm.
- Phép biến đổi cần thư viện, định dạng hoặc môi trường thực thi nằm ngoài đích.
- Nhiều nguồn cần được chuẩn hóa qua một cửa kiểm soát trước khi công bố.

Ví dụ, một kho phục vụ báo cáo chỉ được nhận dữ liệu giao dịch đã thay thế một số định danh. Việc xử lý trước khi nạp giúp thực thi ranh giới đó. Tuy nhiên, môi trường ETL tạm thời vẫn có thể nhìn thấy dữ liệu gốc và phải có kiểm soát tương ứng.

### 3.2. Những đánh đổi phải chấp nhận

Nếu chỉ giữ đầu ra đã biến đổi, một lỗi logic có thể làm mất khả năng tái tạo từ dữ liệu ban đầu. Khi thay đổi định nghĩa, bạn có thể phải trích xuất lại nguồn; điều này không khả thi nếu nguồn đã xóa lịch sử hoặc không cho đọc lại.

ETL cũng cần vận hành môi trường xử lý trung gian. Tài nguyên, thư viện, quyền truy cập, nhật ký và cơ chế retry của môi trường đó đều là thành phần của chi phí toàn hệ thống.

Giảm số dòng trước khi nạp không bảo đảm tổng chi phí thấp hơn. Phép biến đổi trước nạp có thể tốn thời gian hoặc làm tăng vận chuyển dữ liệu. Cần đo chi phí cả chuỗi và xem việc tổng hợp sớm có làm mất chi tiết cần cho câu hỏi tương lai hay không.

## 4. ELT: nạp trước, biến đổi trong nền tảng đích

ELT là **Extract → Load → Transform**. Dữ liệu được đưa vào nền tảng đích trước, thường ở một lớp tiếp nhận hoặc lớp nguồn có kiểm soát, rồi được biến đổi thành các bảng phù hợp cho phân tích.

```mermaid
flowchart LR
    A[Nguồn nghiệp vụ] --> B[Extract]
    B --> C[Load]
    C --> D[(Lớp dữ liệu tiếp nhận ở đích)]
    D --> E[Transform bằng năng lực xử lý của nền tảng]
    E --> F[(Bảng chuẩn hóa và bảng phục vụ)]
```

Ví dụ:

1. Nạp thay đổi đơn hàng, thanh toán và hoàn tiền vào các bảng tiếp nhận trong warehouse.
2. Dùng SQL để chuẩn hóa schema, xác định phiên bản hợp lệ và xây các mô hình trung gian.
3. Dùng các mô hình tiếp theo để tạo bảng doanh thu và tập dữ liệu phân tích.

dbt thường tham gia bước biến đổi khi nó biên dịch và thực thi các mô hình trên nền tảng dữ liệu được hỗ trợ. Trong kiến trúc đó, dbt không tự đảm nhiệm toàn bộ quá trình lấy dữ liệu từ nguồn nghiệp vụ vào warehouse chỉ vì nó quản lý mô hình và phụ thuộc biến đổi.

### 4.1. Điểm mạnh của cách tổ chức này

- Có thể giữ dữ liệu chi tiết đã tiếp nhận để xây thêm mô hình hoặc sửa logic về sau.
- Dùng năng lực xử lý của warehouse hoặc nền tảng lakehouse để biến đổi gần nơi lưu dữ liệu.
- Nhiều nhóm có thể dùng cùng lớp đầu vào với các mô hình có quyền sở hữu rõ ràng.
- Các phép biến đổi SQL có thể được quản lý phiên bản, kiểm tra và tạo tài liệu theo quy trình phát triển.

Lưu được dữ liệu ban đầu giúp xử lý lại thuận tiện, nhưng chỉ trong phạm vi dữ liệu và lịch sử thật sự được giữ. Nếu lớp tiếp nhận chỉ cập nhật trạng thái hiện tại bằng upsert, nó không tự trở thành nhật ký lịch sử đầy đủ.

### 4.2. Rủi ro và giới hạn

Đưa dữ liệu vào nền tảng trước không có nghĩa mọi người dùng được phép đọc nó. Lớp tiếp nhận cần chính sách truy cập, kiểm soát trường nhạy cảm, thời hạn lưu và khả năng đáp ứng các yêu cầu quản trị thực tế.

Biến đổi nặng có thể cạnh tranh tài nguyên với truy vấn của người dùng. Cần xem xét lịch chạy, giới hạn tài nguyên, cách cô lập compute và chi phí quét dữ liệu. Khả năng mở rộng không đồng nghĩa với chi phí không giới hạn.

Dữ liệu tiếp nhận chưa được chuẩn hóa cũng có thể làm người dùng hiểu sai nếu được công bố như một bảng chính thức. Cần phân biệt rõ lớp dữ liệu nguồn có hạn chế với các bảng đã đáp ứng hợp đồng phục vụ.

## 5. Xác định ranh giới trước khi gọi tên kiến trúc

Từ “Load” chỉ có ý nghĩa khi biết **nạp vào đâu**.

Xét luồng:

```text
Cơ sở dữ liệu nguồn
→ lưu tệp gốc vào object storage
→ Spark làm sạch
→ nạp bảng chuẩn hóa vào warehouse
→ SQL tạo bảng doanh thu
```

Nếu xét từ nguồn đến bảng chuẩn hóa trong warehouse, phần làm sạch bằng Spark là biến đổi trước nạp: một đoạn ETL. Nếu xét object storage là nền tảng đích tiếp nhận, dữ liệu đã được nạp trước bước Spark: một đoạn có thứ tự ELT. Từ bảng warehouse đến bảng doanh thu lại có thêm bước biến đổi trong đích.

Vì vậy, việc chỉ tranh luận pipeline “là ETL hay ELT” có thể bỏ qua thiết kế thực sự. Một mô tả tốt hơn là:

> Dữ liệu gốc được lưu trong vùng tiếp nhận hạn chế truy cập; Spark chuẩn hóa trước khi nạp vào warehouse; các mô hình SQL tạo bảng phục vụ bên trong warehouse.

Mô tả này cho biết vị trí dữ liệu, ranh giới xử lý và trách nhiệm vận hành. Nhãn ETL hoặc ELT chỉ là cách tóm tắt sau đó.

### 5.1. Không gắn nhãn kiến trúc chỉ từ một công cụ

| Nhận định vội | Cách đánh giá đúng hơn |
|---|---|
| Dùng Spark nghĩa là ETL | Xem Spark đọc từ đâu, biến đổi trước hay sau khi nạp vào đích đang xét |
| Dùng dbt nghĩa là toàn bộ pipeline là ELT | Xem dữ liệu vào nền tảng bằng cách nào và có biến đổi trước đó không |
| Có kho dữ liệu gốc nghĩa là luôn xử lý lại được | Xem lịch sử giữ lại, phiên bản schema, dữ liệu xóa và logic có tái tạo được không |
| Dùng lakehouse nghĩa là không còn Load | Vẫn có các lần ghi dữ liệu vào lớp tiếp nhận, bảng chuẩn hóa hoặc lớp phục vụ |
| ELT nghĩa là dữ liệu hoàn toàn không biến đổi trước nạp | Vẫn có thể lọc cột, chuyển định dạng hoặc kiểm soát thông tin trước nạp |

## 6. Mô hình kết hợp: biến đổi ở nơi phù hợp

Nhiều nền tảng sử dụng **Extract → Transform nhẹ → Load → Transform sâu**. Cách viết này thường được gọi là mô hình kết hợp, đôi khi được mô tả bằng chuỗi ETLT. Tên gọi không thay thế việc mô tả rõ từng bước.

### 6.1. Biến đổi tối thiểu trước nạp, biến đổi nghiệp vụ sau nạp

Một pipeline có thể:

1. Đọc dữ liệu nguồn.
2. Loại bỏ các trường không được phép vào nền tảng phân tích, chuẩn hóa lớp bao sự kiện và thêm metadata tiếp nhận.
3. Nạp vào vùng tiếp nhận có quyền truy cập hạn chế.
4. Chuẩn hóa trạng thái, loại trùng và áp dụng lịch sử thay đổi.
5. Tạo mô hình nghiệp vụ và bảng phục vụ bằng SQL.

Biến đổi trước nạp nên có mục đích và khả năng kiểm tra rõ ràng. Nếu bước này vô tình đổi ý nghĩa trạng thái hoặc tổng hợp mất chi tiết, các lớp sau không thể khôi phục chỉ bằng việc “giữ raw”.

### 6.2. Kết hợp xử lý theo lô và xử lý luồng

ETL/ELT và batch/streaming mô tả hai trục khác nhau:

| Trục | Câu hỏi mà nó trả lời |
|---|---|
| ETL so với ELT | Biến đổi nằm trước hay sau lần nạp vào đích đang xét, và chạy ở đâu? |
| Theo lô so với xử lý luồng | Dữ liệu được xử lý theo các tập hữu hạn hoặc lịch chạy, hay được xử lý liên tục khi đến? |

Một luồng sự kiện có thể được chuẩn hóa và loại trùng trước khi ghi vào bảng đích: biến đổi trước nạp. Một pipeline theo lô có thể nạp tệp nguyên bản mỗi đêm rồi chạy SQL: nạp trước biến đổi. Không nên coi ETL là đồng nghĩa với theo lô, hoặc ELT là đồng nghĩa với thời gian thực.

Một kiến trúc kết hợp có thể cập nhật nhanh bảng trạng thái phục vụ vận hành từ sự kiện, đồng thời chạy theo lô để đối soát và sửa dữ liệu đến muộn. Khi có hai đường xử lý, cần tránh hai định nghĩa nghiệp vụ khác nhau và cần biết đường nào có thẩm quyền cho từng đầu ra.

### 6.3. Các lớp dữ liệu không bắt buộc tương ứng với sản phẩm riêng

Các tên như raw/clean/serving hoặc bronze/silver/gold thường diễn tả mức độ xử lý và mức sẵn sàng sử dụng. Chúng không tự quyết định pipeline là ETL hay ELT, cũng không bảo đảm rằng dữ liệu ở lớp cuối đã đúng.

Một nền tảng có thể triển khai tất cả các lớp trên cùng hệ thống lưu trữ. Một nền tảng khác dùng object storage, công cụ xử lý phân tán và warehouse tách biệt. Điều cần giữ là hợp đồng giữa các lớp, cách công bố dữ liệu và khả năng lần theo nguồn gốc.

## 7. Ví dụ xuyên suốt: xây dữ liệu doanh thu

Giả sử một doanh nghiệp có ba nguồn độc lập về mặt dữ liệu:

```text
orders: order_id, customer_id, order_created_at, status
payments: payment_id, order_id, paid_at, amount_minor, currency, status
refunds: refund_id, payment_id, refunded_at, amount_minor, currency, status
```

Trong ví dụ, `amount_minor` lưu bằng đơn vị tiền nhỏ nhất theo quy ước của nguồn. Quy tắc đổi sang đơn vị hiển thị phải dựa vào tiền tệ và hợp đồng nguồn; không được mặc định mọi tiền tệ đều chia cho 100. Để tập trung vào kiến trúc, giả sử báo cáo chỉ xét một tiền tệ đã được thống nhất và không cần quy đổi tỷ giá.

Yêu cầu báo cáo là:

- Ghi nhận tiền thu tại ngày thanh toán thành công.
- Ghi nhận khoản hoàn tại ngày hoàn tiền thành công.
- Giữ được định danh từng sự kiện để đối soát.
- Công bố số liệu mới trong vòng 30 phút theo SLO đầu cuối đã thống nhất.

Đây là chỉ tiêu dòng tiền thuần theo sự kiện thanh toán và hoàn tiền, không tự đồng nghĩa với doanh thu kế toán của mọi doanh nghiệp.

### 7.1. Thiết kế theo hướng ETL

Một tác vụ ngoài warehouse lấy các thay đổi, chuẩn hóa trạng thái và tạo các dòng sổ sự kiện:

```text
event_key          event_date    amount_minor    event_type
PAY:p100           2026-05-10    500000          PAYMENT
REF:r900           2026-05-12   -100000          REFUND
```

`PAY:` và `REF:` tạo namespace để tránh nhầm khóa giữa hai nguồn. Ngày sự kiện được xác định theo múi giờ báo cáo đã thống nhất. Số tiền hoàn được quy ước mang dấu âm trong lớp chuẩn hóa.

Tác vụ nạp bảng đã chuẩn hóa vào warehouse. SQL bên trong warehouse có thể tổng hợp ngày từ bảng này. Kiến trúc vì vậy vẫn có thể gồm đoạn ETL trước bảng chuẩn hóa và đoạn biến đổi sau nạp cho bảng phục vụ.

Ưu điểm là đích chỉ nhận cấu trúc được kiểm soát. Đánh đổi là nếu logic chọn trạng thái sai và nguồn không giữ đủ lịch sử, việc sửa có thể cần dữ liệu gốc đã lưu ở nơi khác.

### 7.2. Thiết kế theo hướng ELT

Một bộ tiếp nhận nạp thay đổi của từng nguồn vào lớp tiếp nhận của warehouse hoặc lakehouse. Sau đó, các mô hình biến đổi:

1. Xác định phiên bản hợp lệ của mỗi thanh toán và hoàn tiền theo hợp đồng nguồn.
2. Chọn những sự kiện đạt trạng thái được tính.
3. Chuẩn hóa thời gian và đơn vị.
4. Tạo bảng sự kiện dòng tiền với grain là một thanh toán hoặc một khoản hoàn.
5. Tổng hợp thành bảng theo ngày.

SQL minh họa dưới đây chỉ áp dụng sau khi đã xử lý phiên bản, loại trùng và chuẩn hóa ngày:

```sql
WITH cash_events AS (
    SELECT
        payment_event_key AS event_key,
        paid_date AS event_date,
        amount_minor AS signed_amount_minor
    FROM clean_successful_payments

    UNION ALL

    SELECT
        refund_event_key AS event_key,
        refunded_date AS event_date,
        -amount_minor AS signed_amount_minor
    FROM clean_successful_refunds
)
SELECT
    event_date,
    SUM(signed_amount_minor) AS net_cash_minor
FROM cash_events
GROUP BY event_date;
```

Dùng `UNION ALL` ở đây giữ từng sự kiện theo grain đã xác định; nó không có chức năng tự xử lý bản sao. Nếu đầu vào còn lặp do phát lại CDC, tổng vẫn sai. Cần loại trùng hoặc áp dụng thay đổi ở lớp trước theo định danh và phiên bản phù hợp.

Với hai dòng ví dụ, ngày 10/05 có `+500000`, ngày 12/05 có `-100000`. Không đưa khoản hoàn về ngày 10/05 nếu hợp đồng đang đo dòng tiền theo ngày xảy ra sự kiện.

### 7.3. Thiết kế kết hợp

Nguồn có thể chứa định danh không cần cho báo cáo. Pipeline loại bỏ trường đó trước khi nạp, giữ những khóa đối soát được phép, rồi thực hiện phần lớn biến đổi nghiệp vụ trong đích.

Kết quả cuối có thể giống thiết kế ELT, nhưng ranh giới bảo vệ dữ liệu nằm sớm hơn. Khi đánh giá khả năng xử lý lại, phải ghi rõ những trường đã bị loại bỏ và dữ liệu lịch sử nào còn giữ được.

## 8. Những quyết định quan trọng hơn nhãn ETL hay ELT

### 8.1. Tính lặp an toàn khi chạy lại

Một bước có tính **idempotent**, hay xử lý lặp an toàn theo nghĩa đang xét, khi chạy lại cùng đầu vào không tạo thêm hiệu ứng ngoài ý muốn ở đầu ra.

Ví dụ, append nguyên lô thanh toán một lần nữa thường nhân đôi số tiền. Nạp lại vào phạm vi được thay thế an toàn, hoặc upsert theo khóa và phiên bản hợp lệ, có thể giúp tránh lỗi đó.

Tuy nhiên, upsert theo khóa đơn thuần chưa đủ. Nếu một sự kiện cũ đến sau sự kiện mới và được ghi đè vô điều kiện, bảng trạng thái sẽ quay về quá khứ. Cần quy tắc thứ tự dựa trên phiên bản, vị trí nguồn hoặc metadata đáng tin cậy. Khi một lô có nhiều dòng cùng khóa, thường phải xác định phiên bản cần áp dụng trước khi thực hiện merge theo khả năng của nền tảng.

### 8.2. Ranh giới checkpoint và công bố

Giả sử tác vụ đã ghi dữ liệu đích nhưng chưa lưu checkpoint thì bị dừng. Sau khởi động lại, nó có thể đọc lại cùng dữ liệu. Nếu checkpoint được lưu trước khi ghi đích thành công, dữ liệu lại có thể bị bỏ qua.

Thiết kế cần xác định cách phối hợp checkpoint với lần ghi đích và cách phục hồi khi chỉ một phần thành công. Đây là một lý do không thể suy từ một bảo đảm của công cụ trung gian thành bảo đảm đúng một lần cho cả pipeline.

### 8.3. Cập nhật, xóa và lịch sử

Một bảng nguồn có thể sửa số tiền, đổi trạng thái hoặc xóa bản ghi. Pipeline phải biết đầu ra cần phản ánh:

- Trạng thái hiện tại của đối tượng.
- Mọi phiên bản lịch sử.
- Sự kiện nghiệp vụ bất biến.
- Hay nhiều loại đầu ra với các mục tiêu khác nhau.

Không thể lấy một snapshot hiện tại rồi suy ra đầy đủ mọi trạng thái trước đó. Tương tự, xóa ở nguồn không tự lan sang các bản sao dữ liệu hoặc bảng phục vụ. Cần thiết kế đường xử lý xóa và kiểm tra phạm vi ảnh hưởng theo yêu cầu quản trị đã xác định.

### 8.4. Thay đổi schema

Thêm một cột tùy chọn, đổi kiểu dữ liệu và đổi ý nghĩa một mã trạng thái có mức ảnh hưởng khác nhau. Chấp nhận schema mới một cách tự động có thể giúp tiếp nhận liên tục, nhưng cũng có thể làm bảng phục vụ nhận dữ liệu sai mà không có tín hiệu rõ ràng.

Một thiết kế có thể giữ payload gốc trong vùng hạn chế, phát hiện thay đổi, cách ly dữ liệu không tương thích và chỉ công bố sau khi quy tắc biến đổi được cập nhật. Khi chấp nhận cột mới, vẫn cần kiểm soát quyền truy cập và khả năng xuất hiện thông tin ngoài dự kiến.

### 8.5. Backfill và tái tạo kết quả

Backfill là xử lý lại một phạm vi dữ liệu quá khứ, ví dụ xây lại hai tháng báo cáo sau khi sửa logic hoàn tiền. Để làm được, cần:

- Dữ liệu đầu vào hoặc lịch sử phù hợp với phạm vi cần dựng lại.
- Phiên bản code và schema tương thích.
- Cách ghi đích không tạo trùng hoặc ghi nhầm phạm vi.
- Tài nguyên đủ cho backfill mà vẫn đáp ứng tải thông thường.
- Cách kiểm tra và công bố kết quả thay thế.

Giữ raw là điều kiện hữu ích, nhưng khả năng tái lập còn phụ thuộc dữ liệu tham chiếu, tỷ giá, múi giờ, thư viện và các yếu tố có thể thay đổi theo thời gian. Khi cần tái hiện kết quả quá khứ, phải giữ hoặc xác định được đúng phiên bản liên quan.

## 9. Chất lượng dữ liệu phải xuất hiện ở nhiều điểm

Một mô hình thực tế không nên đẩy toàn bộ kiểm tra đến cuối pipeline.

| Điểm kiểm tra | Câu hỏi | Ví dụ phản ứng khi lỗi |
|---|---|---|
| Trước hoặc khi tiếp nhận | Nguồn có đúng định dạng, đủ phạm vi và được phép đi vào không? | Từ chối cột không được phép, lưu lỗi vào khu vực hạn chế, cảnh báo |
| Sau nạp lớp nguồn | Số lượng, khóa và độ mới có hợp lý không? | Dừng công bố bảng phụ thuộc hoặc đánh dấu dữ liệu chưa hoàn tất |
| Sau chuẩn hóa | Kiểu, khóa, quan hệ và quy tắc phiên bản có đúng không? | Cách ly trường hợp lỗi, đối soát, sửa logic |
| Trước công bố bảng phục vụ | Chỉ tiêu có đúng hợp đồng và đủ dữ liệu không? | Giữ phiên bản phục vụ trước đó, thông báo trạng thái cập nhật |
| Sau công bố | Người dùng có nhận dữ liệu mới và hợp lệ không? | Cảnh báo, khôi phục hoặc triển khai sửa có kiểm soát |

Cách ly bản ghi lỗi cần tránh biến thành “âm thầm bỏ dữ liệu”. Cần đếm số lượng, giữ nguyên nhân, xác định người xử lý và biết phần bị loại ảnh hưởng bao nhiêu đến chỉ tiêu.

Các kiểm tra như khóa không rỗng hoặc khóa duy nhất rất hữu ích, nhưng không thay thế kiểm tra ngữ nghĩa. Bảng doanh thu có thể không có khóa trùng mà vẫn sai vì dùng nhầm ngày ghi nhận hoặc nhầm đơn vị tiền.

## 10. Vận hành pipeline với điều phối và DataOps

### 10.1. Điều phối là quản lý phụ thuộc và trạng thái

Một luồng phụ thuộc có thể là:

```mermaid
flowchart TD
    A[Tiếp nhận thanh toán] --> C[Chuẩn hóa thanh toán]
    B[Tiếp nhận hoàn tiền] --> D[Chuẩn hóa hoàn tiền]
    C --> E[Kiểm tra và tạo sự kiện dòng tiền]
    D --> E
    E --> F[Đối soát theo phạm vi dữ liệu]
    F --> G[Công bố bảng báo cáo]
```

“Bước trước hoàn tất” phải gắn với phạm vi dữ liệu cụ thể. Một lần nạp hoàn tiền thành công cho hôm qua không có nghĩa nó đáp ứng phụ thuộc cho kỳ hôm nay. Bộ điều phối cần truyền hoặc theo dõi kỳ xử lý, checkpoint, phiên bản đầu vào và điều kiện hoàn tất.

Retry chỉ phù hợp khi đã hiểu tính lặp an toàn. Tự thử lại một lần nạp append có thể làm lỗi nặng hơn nếu lần đầu đã ghi một phần dữ liệu.

### 10.2. Đo độ mới đầu cuối

Chạy mỗi 15 phút không tự bảo đảm đầu ra chậm tối đa 15 phút. Độ trễ còn gồm thời gian nguồn xuất bản, chờ tiếp nhận, chờ tài nguyên, biến đổi, kiểm tra và công bố.

Cần định nghĩa SLO từ một mốc nguồn có ý nghĩa đến lúc dữ liệu khả dụng cho người dùng. Với ví dụ doanh thu, một SLO minh họa có thể đo tỷ lệ sự kiện đã cam kết ở nguồn xuất hiện đúng trong bảng phục vụ trong 30 phút. Sự kiện bị thiếu hoàn toàn phải được nhận diện bằng cơ chế đối soát, thay vì biến mất khỏi phép đo.

### 10.3. Theo dõi nguồn gốc và thay đổi

Tối thiểu, một lần chạy nên có định danh, phạm vi đầu vào, phiên bản code, thời gian, số lượng đọc/ghi, kết quả kiểm tra và vị trí đầu ra. Lineage nối bảng phục vụ về các mô hình trung gian và nguồn liên quan.

Trong quy trình DataOps, thay đổi định nghĩa chỉ tiêu hoặc schema nên đi qua quản lý phiên bản, kiểm tra phù hợp và quy trình triển khai. Môi trường phát triển cũng cần quyền truy cập phù hợp; sao chép dữ liệu nhạy cảm sang đó không tự trở nên hợp lệ chỉ vì mục tiêu là kiểm thử.

Việc đổi từ ETL sang ELT không phải chỉ chuyển code từ Spark sang SQL. Nó còn thay đổi vị trí dữ liệu gốc, ranh giới quyền truy cập, nơi tính chi phí và cách ứng phó khi bước biến đổi thất bại.

## 11. Khung lựa chọn kiến trúc

Hãy trả lời các câu hỏi theo thứ tự sau:

1. **Đầu ra phục vụ ai và cần dữ liệu gì?** Xác định grain, độ mới, lịch sử, quy tắc nghiệp vụ và kỳ vọng phục vụ.
2. **Dữ liệu nào được phép đi vào từng vùng?** Quyết định các trường cần loại bỏ, thay thế hoặc giới hạn truy cập trước khi nạp.
3. **Đích có thể xử lý gì với chi phí chấp nhận được?** Đánh giá kiểu biến đổi, tài nguyên, cô lập tải và vận hành.
4. **Khi logic sai, có thể đọc lại từ đâu?** Xác định lịch sử cần lưu, thời hạn lưu và ranh giới xử lý lại.
5. **Khi dữ liệu trùng, muộn, sửa hoặc xóa thì làm gì?** Thiết kế khóa, thứ tự, checkpoint và cách ghi đích.
6. **Khi thất bại, người dùng nhìn thấy gì?** Xác định điều kiện công bố, cảnh báo, khôi phục và trách nhiệm xử lý.

Bảng dưới đây giúp định hướng, không phải quy tắc chọn tự động:

| Điều kiện nổi bật | Hướng có thể cân nhắc | Điều vẫn phải kiểm tra |
|---|---|---|
| Một số dữ liệu không được vào đích phân tích | Biến đổi hoặc loại bỏ trước nạp | Vùng tạm, nhật ký và bản sao của môi trường xử lý |
| Đích xử lý SQL tốt, cần nhiều mô hình nghiệp vụ | ELT với các lớp và hợp đồng rõ ràng | Chi phí quét, quyền truy cập dữ liệu nguồn, tải đồng thời |
| Biến đổi cần thư viện hoặc xử lý phân tán ngoài đích | ETL hoặc kết hợp | Vận chuyển dữ liệu, vận hành compute, khả năng chạy lại |
| Muốn giữ dữ liệu chi tiết để sửa logic và xây đầu ra mới | Lớp tiếp nhận có lịch sử phù hợp trước biến đổi sâu | Dữ liệu thật sự giữ được gì và có thể truy xuất lại không |
| Cần dữ liệu rất mới cùng lịch sử dài | Kết hợp đường liên tục và xử lý lại theo lô nếu cần | Tính thống nhất định nghĩa, dữ liệu đến muộn và backfill |

Một giải pháp tốt có thể rất đơn giản: trích xuất tăng dần, nạp vào vài bảng có kiểm soát rồi biến đổi bằng SQL. Chỉ bổ sung các thành phần mới khi có yêu cầu hoặc bằng chứng vận hành cho thấy cần chúng.

## 12. Bài tập tự kiểm tra

Các tình huống sau độc lập, dùng dữ kiện minh họa.

### Bài 1: Gọi tên đúng với ranh giới đã chọn

Luồng dữ liệu là:

```text
API đối tác → tệp tiếp nhận trên object storage
→ Spark chuẩn hóa → bảng lakehouse chuẩn hóa
→ SQL tạo bảng theo khách hàng
```

Hãy mô tả thứ tự Extract, Load và Transform nếu đích đang xét là:

- Vùng tệp tiếp nhận.
- Bảng lakehouse chuẩn hóa.

Sau đó viết một câu mô tả kiến trúc đủ rõ mà không phụ thuộc vào nhãn ETL hay ELT.

### Bài 2: Chọn ranh giới biến đổi

Một nhóm cần phân tích chi tiết giao dịch trong hai năm. Nguồn chỉ cho đọc lại 30 ngày. Nền tảng đích hỗ trợ SQL tốt, nhưng một trường định danh không được phép vào vùng phân tích. Báo cáo cần cập nhật trong vòng một giờ.

Hãy đề xuất vị trí xử lý trường định danh, nơi lưu lịch sử được phép và vị trí biến đổi nghiệp vụ. Nêu thêm ít nhất ba điều phải thiết kế để giải pháp có thể chạy lại an toàn.

### Bài 3: Nhận diện lỗi chạy lại

Một lần chạy đọc 1.000 sự kiện thanh toán, đã append 600 sự kiện vào đích rồi bị dừng. Checkpoint chưa được cập nhật. Khi retry, tác vụ đọc lại đủ 1.000 sự kiện và append toàn bộ.

Nếu đích ban đầu rỗng, tổng số dòng sau retry là bao nhiêu? Vì sao phép đếm dòng đó chưa cho biết chính xác sai số tiền? Hãy đề xuất một cách ghi đích phù hợp hơn và điều kiện cần để cách đó đúng.

### Bài 4: Đánh giá khả năng tái tạo

Một lớp tiếp nhận luôn upsert theo `customer_id` và chỉ giữ trạng thái mới nhất. Nhóm gọi lớp đó là “raw” và cho rằng có thể tái tạo mọi báo cáo phân nhóm khách hàng trong quá khứ.

Nhận định này có đủ cơ sở không? Nếu cần biết nhóm khách tại thời điểm mua hàng, cần bổ sung loại dữ liệu lịch sử nào?

## 13. Gợi ý tự đối chiếu

**Bài 1:** Với vùng tệp tiếp nhận là đích, dữ liệu được lấy rồi nạp trước khi có bước chuẩn hóa tiếp theo; nếu xét cả quá trình xử lý sau nạp trên nền tảng lưu trữ đó, ta có thứ tự nạp rồi biến đổi. Với bảng chuẩn hóa là đích, Spark biến đổi trước lần ghi bảng đó. Câu mô tả rõ hơn là: “API được lưu vào vùng tiếp nhận, Spark xây bảng lakehouse chuẩn hóa, sau đó SQL tạo bảng theo khách hàng”. Cần chỉ rõ phạm vi pipeline để tránh coi riêng một thao tác tiếp nhận chưa có biến đổi là toàn bộ ELT.

**Bài 2:** Có thể loại bỏ hoặc thay thế trường bị hạn chế trước khi vào vùng phân tích, đồng thời kiểm soát dữ liệu ở vùng tạm và nhật ký. Lưu hai năm dữ liệu chi tiết được phép cùng metadata cần thiết để xử lý lại, thay vì dựa vào khả năng đọc lại nguồn 30 ngày. Dùng năng lực SQL của đích cho phần lớn biến đổi nghiệp vụ nếu phù hợp. Những phần cần thiết kế gồm khóa và phiên bản sự kiện, cơ chế xử lý lặp an toàn, checkpoint, cập nhật/xóa, thay đổi schema, phạm vi backfill và điều kiện công bố. Đây là một mô hình kết hợp có lý do rõ ràng.

**Bài 3:** Có 1.600 dòng: 600 dòng từ lần đầu và 1.000 dòng từ retry. Sai số tiền phụ thuộc giá trị và loại của 600 sự kiện bị lặp, không thể tính chỉ từ số dòng. Một cách là nạp vào vùng trung gian rồi áp dụng theo khóa sự kiện ổn định để không tạo thêm hiệu ứng cho sự kiện đã có; hoặc thay thế an toàn đúng phạm vi lô nếu có đủ dữ liệu và cơ chế công bố phù hợp. Cần biết khóa có duy nhất không, có phiên bản sửa đổi không và những lần chạy đồng thời tương tác thế nào.

**Bài 4:** Không đủ cơ sở. Tên lớp không tạo ra lịch sử; upsert có thể đã ghi đè nhóm khách cũ. Có thể cần nhật ký thay đổi, snapshot theo thời gian hoặc bảng lịch sử có khoảng hiệu lực, tùy yêu cầu. Khi nối giao dịch với nhóm khách, phải dùng thời điểm nghiệp vụ và quy tắc lịch sử đã định nghĩa, thay vì lấy nhóm hiện tại cho mọi giao dịch quá khứ.

## 14. Ghi nhớ

ETL đặt biến đổi trước lần nạp vào đích đang xét; ELT đặt phần biến đổi sau lần nạp đó. Mô hình kết hợp phân bố các phép biến đổi ở nhiều điểm để đáp ứng ranh giới dữ liệu, khả năng xử lý và yêu cầu phục vụ.

Thiết kế đáng tin cậy cần nêu rõ hơn ba chữ viết tắt: dữ liệu được lấy như thế nào, biến đổi ở đâu, lịch sử nào được giữ, chạy lại có an toàn không, khi nào đầu ra được công bố và ai chịu trách nhiệm khi chất lượng giảm. Các câu trả lời đó mới quyết định warehouse, lakehouse, dbt, Spark và các công cụ DataOps phối hợp ra sao trong một nền tảng kỹ thuật dữ liệu.