# Xử lý thuộc tính thay đổi bằng các chiến lược SCD phù hợp

Khách hàng đổi phân khúc, sản phẩm chuyển nhóm, cửa hàng được phân lại vùng. Nếu ghi đè mọi thuộc tính, báo cáo quá khứ có thể tự đổi khi dimension được cập nhật. Nếu giữ một phiên bản mới cho mọi lần sửa khoảng trắng, dữ liệu lại có nhiều lịch sử không mang thêm nghĩa nghiệp vụ.

**Slowly Changing Dimension — SCD** là các chiến lược quản lý thay đổi thuộc tính dimension theo nhu cầu sử dụng. “Slowly” không phải một điều kiện rằng dữ liệu chỉ được phép đổi hiếm; câu hỏi chính là cần giữ và diễn giải lịch sử như thế nào. Trong Data Engineering, lựa chọn SCD ảnh hưởng tới fact, khóa, luồng biến đổi, kiểm tra chất lượng và khả năng tính lại trong kho dữ liệu hoặc lakehouse. dbt, Spark và DataOps hỗ trợ thực thi, nhưng chính sách phải bắt đầu từ nghĩa của từng thuộc tính.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Chọn chiến lược giữ nguyên, ghi đè, tạo phiên bản hoặc giữ một số giá trị trước đó.
- Phân biệt lịch sử thuộc tính với lịch sử mọi sự kiện thay đổi.
- Thiết kế Type 2 với khóa phiên bản và khoảng hiệu lực nửa mở.
- Liên kết fact với phiên bản đúng theo yêu cầu thời gian.
- Xử lý thử lại, dữ liệu đến muộn, sửa hồi tố và xóa theo quy tắc rõ ràng.
- Kiểm chứng mô hình SCD bằng bất biến về khóa, khoảng thời gian và giá trị.

## 2. Bắt đầu từ câu hỏi phân tích

Với thuộc tính vùng của khách hàng, có ít nhất hai câu hỏi:

1. Tổng giá trị bán quá khứ theo **vùng hiện tại** của khách hàng là bao nhiêu?
2. Tổng giá trị bán theo **vùng có hiệu lực tại thời điểm bán** là bao nhiêu?

Câu thứ nhất chủ đích diễn giải quá khứ theo phân loại hiện tại. Câu thứ hai cần lịch sử hiệu lực. Không có câu nào tự đúng cho mọi sản phẩm; cần đặt tên, tài liệu và thiết kế phù hợp.

Còn một câu hỏi khác: “Tại lần báo cáo tháng trước, nền tảng đã biết khách hàng thuộc vùng nào?”. Muốn trả lời, có thể cần thêm lịch sử thời điểm ghi nhận hoặc bản công bố, ngoài thời gian hiệu lực nghiệp vụ.

SCD không nên được chọn chỉ bằng tiêu chí “giữ lịch sử là tốt hơn”. Giữ lịch sử có chi phí về lưu trữ, join, xử lý hồi tố và quản lý dữ liệu. Chọn những gì thực sự cần trả lời và được phép giữ.

## 3. Các chiến lược cốt lõi

| Chiến lược | Cách xử lý | Phù hợp khi | Giới hạn chính |
|---|---|---|---|
| Type 0 | Giữ nguyên giá trị đã xác định theo chính sách | Thuộc tính cần bảo toàn như giá trị ban đầu | Không phản ánh thay đổi sau đó trong cùng thuộc tính |
| Type 1 | Ghi đè bằng giá trị được chấp nhận mới | Chỉ cần cách nhìn hiện tại hoặc sửa dữ liệu không cần lịch sử tại lớp này | Không tự giữ giá trị cũ để phân tích |
| Type 2 | Tạo dòng phiên bản với hiệu lực | Cần thuộc tính tại thời điểm nghiệp vụ | Cần khóa phiên bản, join thời gian và xử lý khoảng hiệu lực |
| Type 3 | Giữ một số giá trị trước ở các cột riêng | Cần so sánh hiện tại với một mức lịch sử hữu hạn được định nghĩa | Không giữ lịch sử tùy ý nhiều lần thay đổi |

Có thể kết hợp chiến lược cho các thuộc tính khác nhau. Một dimension giữ `first_registered_at` theo Type 0, tên hiển thị theo Type 1 và vùng/phân khúc theo Type 2.

Ngoài các dạng trên còn có những thiết kế kết hợp và các cách đánh số mở rộng trong tài liệu. Khi trao đổi dự án, cần mô tả chính xác hành vi thay vì chỉ dùng một số Type rồi giả định mọi người hiểu giống nhau.

## 4. Type 0: bảo toàn giá trị theo chính sách

Type 0 phù hợp khi muốn giữ một thuộc tính gốc, chẳng hạn ngày đăng ký ban đầu hoặc kênh tiếp cận đầu tiên được xác nhận. Giá trị sau đó không bị thay bằng trạng thái hiện tại.

Tuy nhiên, “giữ nguyên” và “sửa lỗi dữ liệu gốc” là hai nhu cầu khác nhau. Nếu phát hiện ngày đăng ký ban đầu bị nhập sai, phải có chính sách sửa được phê duyệt cho sản phẩm, thay vì để Type 0 trở thành lý do giữ một lỗi đã biết mãi mãi.

Có thể giữ cả giá trị ban đầu và giá trị được xác nhận lại với tên rõ nếu nhu cầu yêu cầu. Không dùng một cột vừa nghĩa “đầu tiên quan sát được” vừa nghĩa “đầu tiên thực sự xảy ra” mà không nói rõ.

## 5. Type 1: ghi đè có chủ đích

### 5.1. Khi nào phù hợp?

Một lỗi chính tả tên hiển thị có thể được sửa trực tiếp nếu người dùng không cần phân tích theo tên viết sai. Một thuộc tính chỉ phục vụ tra cứu hiện tại cũng có thể dùng Type 1.

Ví dụ:

```text
Trước: customer_name = 'Nguyen Anx'
Sau:   customer_name = 'Nguyen An'
```

Nếu lớp này chỉ giữ Type 1, không thể tự tái hiện tên cũ từ chính cột đó. Có thể vẫn có dữ liệu nguồn, audit hoặc phiên bản công bố ở nơi khác theo chính sách; cần nói rõ phạm vi giữ lịch sử.

### 5.2. Cẩn trọng khi Type 1 nằm trong dimension có nhiều phiên bản

Giả sử vùng là Type 2 nhưng tên là Type 1. Khi tên được sửa, có thể cần cập nhật tên trên mọi dòng phiên bản của cùng thực thể nếu hợp đồng muốn mọi báo cáo dùng tên được sửa hiện tại.

Chỉ cập nhật dòng đang mở có thể khiến tên cũ còn xuất hiện khi fact join với phiên bản lịch sử. Điều đó có thể là chủ đích khác, nhưng không phải tự nhiên là Type 1 trên toàn thực thể. Phải xác định thuộc tính được diễn giải hiện tại hay theo phiên bản.

### 5.3. Ghi đè có thể thay đổi báo cáo quá khứ

Nếu ghi đè vùng từ North sang South, mọi fact join tới cùng dòng khách hàng có thể được nhóm lại thành South. Đây là hành vi phù hợp khi muốn cách nhìn hiện tại, nhưng sai với yêu cầu vùng tại lúc bán.

Không đánh dấu Type 1 là “đơn giản nên dùng mặc định” trước khi xác nhận nhu cầu lịch sử.

## 6. Type 2: giữ phiên bản có hiệu lực

### 6.1. Grain và các khóa

Dimension Type 2 có grain:

> Một dòng cho mỗi phiên bản thuộc tính được theo dõi của một thực thể trong một phạm vi hiệu lực.

Cần phân biệt:

- Khóa nghiệp vụ nguồn, chẳng hạn `(source_system, customer_id)`.
- Định danh thực thể chuẩn nếu có liên kết nhiều nguồn.
- Khóa thay thế nhận diện riêng từng phiên bản dimension.
- Mốc bắt đầu và kết thúc hiệu lực.

Fact thường tham chiếu khóa phiên bản phù hợp khi cần thuộc tính tại lúc sự kiện. Nhiều phiên bản dùng cùng mã khách hàng là đúng; nhiều dòng dùng cùng khóa phiên bản là sai.

### 6.2. Khoảng nửa mở

Một cách biểu diễn phổ biến là:

```text
[valid_from, valid_to)
```

Giữ điểm bắt đầu, loại điểm kết thúc. Với dòng mở, `valid_to` có thể null theo quy ước.

Hai phiên bản liền nhau có:

```text
Phiên bản A: [01/01 00:00, 10/03 00:00)
Phiên bản B: [10/03 00:00, ...)
```

Sự kiện đúng lúc 10/03 00:00 chỉ thuộc B. Không cần đặt thời điểm cuối của A là `23:59:59` rồi lo bỏ sót phần giây lẻ.

Một giá trị cuối rất xa trong tương lai cũng có thể được dùng theo quy ước nền tảng, nhưng cần thống nhất kiểu, độ chính xác và mọi truy vấn. Không trộn null và ngày cuối giả mà không có quy tắc.

### 6.3. Ví dụ dimension khách hàng

Toàn bộ thời điểm của ví dụ dùng `Asia/Ho_Chi_Minh` và năm 2025. Nguồn xác nhận ba trạng thái có hiệu lực:

| Khóa phiên bản | Khách nguồn | Vùng | Phân khúc | `valid_from` | `valid_to` |
|---:|---|---|---|---|---|
| 301 | C7 | North | standard | 01/01 00:00 | 10/03 00:00 |
| 302 | C7 | North | premium | 10/03 00:00 | 01/04 00:00 |
| 303 | C7 | South | premium | 01/04 00:00 | NULL |

Một thay đổi ở phân khúc tạo phiên bản mới dù vùng không đổi. Một thay đổi vùng sau đó lại tạo phiên bản. Mỗi dòng mô tả cả tổ hợp thuộc tính được theo dõi trong khoảng đó.

### 6.4. Fact chọn phiên bản nào?

| Đơn | Thời điểm bán | Khóa phiên bản phù hợp | Vùng/phân khúc |
|---|---|---:|---|
| O1 | 05/03 10:00 | 301 | North / standard |
| O2 | 15/03 10:00 | 302 | North / premium |
| O3 | 05/04 10:00 | 303 | South / premium |

Nếu join fact với mọi dòng có `customer_id = C7`, mỗi đơn khớp ba phiên bản và số liệu bị nhân. Cần chọn theo hiệu lực trong bước nạp fact hoặc dùng khóa phiên bản đã gán đúng.

## 7. Mô hình và truy vấn Type 2 minh họa

### 7.1. Cấu trúc bảng

DDL dưới đây dùng PostgreSQL và tập trung vào những thành phần của Type 2. Quyền truy cập, metadata nạp và quy trình thay đổi cần bổ sung theo dự án.

```sql
CREATE TABLE dim_customer_version (
    customer_version_key BIGINT
        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_system VARCHAR(50) NOT NULL,
    customer_id VARCHAR(100) NOT NULL,
    customer_name VARCHAR(200),
    region_code VARCHAR(30) NOT NULL,
    segment_code VARCHAR(30) NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    UNIQUE (source_system, customer_id, valid_from),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
```

Khóa duy nhất trên mốc bắt đầu chưa ngăn các khoảng khác mốc bắt đầu chồng lấn. Cần thêm kiểm tra hoặc cơ chế cưỡng chế phù hợp với hệ thống.

Không có `is_current` trong ví dụ để tránh phải duy trì một cột dư thừa. Nếu thêm cột đó, cần quy định nó nghĩa là dòng chưa có kết thúc hay dòng có hiệu lực tại thời điểm hiện tại. Một phiên bản được hẹn cho tương lai có thể làm hai khái niệm khác nhau.

### 7.2. Liên kết theo thời điểm bán

```sql
SELECT
    f.source_system,
    f.order_id,
    f.sold_at,
    d.customer_version_key,
    d.region_code,
    d.segment_code
FROM source_sales AS f
LEFT JOIN dim_customer_version AS d
    ON d.source_system = f.source_system
   AND d.customer_id = f.customer_id
   AND f.sold_at >= d.valid_from
   AND (d.valid_to IS NULL OR f.sold_at < d.valid_to);
```

Kỳ vọng mỗi fact có đúng một phiên bản, hoặc một trạng thái chưa liên kết được quản lý theo chính sách. Nếu có nhiều khớp, phải tìm khoảng chồng lấn; không dùng `DISTINCT` để che lỗi.

Nếu đã lưu `customer_version_key` vào fact, truy vấn phân tích thường join bằng khóa đó. Khi lịch sử dimension bị sửa hồi tố, cần xác định fact đã gán khóa có cần được cập nhật không.

### 7.3. Đọc thuộc tính hiện tại là một nhu cầu khác

Muốn phân tích theo vùng hiện tại của thực thể có thể cần một giao diện dimension hiện tại hoặc một liên kết qua định danh thực thể. Không đổi mọi khóa phiên bản fact sang dòng hiện tại chỉ để thuận tiện, vì sẽ mất ý nghĩa “tại lúc bán” đã công bố.

Có thể cung cấp hai góc nhìn với tên rõ: vùng tại lúc bán và vùng hiện tại. Chúng không được trộn dưới cùng một chỉ số không có giải thích.

## 8. Nạp Type 2 khi thay đổi đến đúng thứ tự

### 8.1. Điều kiện của quy trình đơn giản

Giả sử thay đổi mới có thời điểm hiệu lực sau mốc bắt đầu của dòng đang mở; nguồn chưa gửi lại, không có phiên bản tương lai và không có hồi tố. Một quy trình có thể:

```text
1. Chuẩn hóa đầu vào theo quy tắc thuộc tính.
2. Nhận diện thực thể bằng khóa nguồn đầy đủ.
3. Kiểm tra định danh thay đổi và thứ tự nguồn.
4. So những thuộc tính được phân loại Type 2.
5. Nếu không đổi: không tạo phiên bản Type 2 mới.
6. Nếu đổi: đóng dòng trước tại t_effective,
   tạo dòng mới bắt đầu tại t_effective.
7. Áp thay đổi Type 1 theo phạm vi đã thống nhất.
8. Kiểm tra khoảng hiệu lực, khóa và kết quả trước công bố.
```

Đóng và mở phiên bản phải nhất quán. Nếu đóng xong rồi lỗi trước khi thêm dòng mới, mô hình có thể có khoảng trống. Cần giao dịch hoặc cơ chế công bố tương ứng của nền tảng, cùng xử lý đồng thời và thử lại.

### 8.2. Không tạo phiên bản chỉ vì nhận một dòng mới

Một bản gửi lại không phải thay đổi thuộc tính mới. Một cập nhật chỉ vào trường kỹ thuật như thời điểm trích xuất cũng không nên tạo Type 2 nếu trường đó không thuộc tập theo dõi.

Có thể dùng hash của các thuộc tính theo dõi để hỗ trợ so sánh, nhưng phải quy định cách biểu diễn null, kiểu và chuẩn hóa. Hash khác cho biết biểu diễn đầu vào khác theo cơ chế đang dùng; nó không tự chứng minh thay đổi có ý nghĩa nghiệp vụ. Cũng cần đánh giá va chạm và giữ dữ liệu đủ để điều tra theo chính sách.

### 8.3. Null và chuỗi rỗng cần quy tắc

`NULL` có thể là chưa biết, không áp dụng hoặc bị nguồn làm mất; chuỗi rỗng có thể có nghĩa khác. Không dùng phép so `<>` thông thường rồi bỏ qua null: kết quả logic có thể không phát hiện thay đổi mong đợi.

Cần phép so null-safe hoặc biểu thức tương đương của engine. Trong PostgreSQL có `IS DISTINCT FROM`; engine khác cần kiểm tra cú pháp và semantics phù hợp.

## 9. Dữ liệu đến muộn và chỉnh sửa hồi tố

### 9.1. Thời điểm nhận khác thời điểm hiệu lực

Một thay đổi hiệu lực 10/03 có thể được nền tảng nhận 12/03. Nếu yêu cầu là thuộc tính tại lúc bán, dùng 12/03 làm `valid_from` sẽ gán sai các giao dịch từ 10/03 đến trước lúc nhận.

Nếu nguồn không cung cấp hiệu lực thực, nền tảng có thể chỉ giữ lịch sử “từ khi quan sát thấy”. Đây là giới hạn phải công bố, không được gọi đó là lịch sử hiệu lực nghiệp vụ đầy đủ.

### 9.2. Hồi tố có thể phải chia lại khoảng

Quay lại ví dụ C7. Ngày 01/05 nguồn xác nhận chuyển vùng South thực ra có hiệu lực từ 20/03, thay vì 01/04.

Lịch sử đúng theo hiểu biết mới cần phản ánh:

- North / standard từ 01/01 đến trước 10/03.
- North / premium từ 10/03 đến trước 20/03.
- South / premium từ 20/03 trở đi theo dữ kiện đã cho.

Không thể đơn giản đóng dòng đang mở ở ngày 01/05 rồi tạo dòng South mới. Cần điều chỉnh đoạn lịch sử và xác định fact từ 20/03 đến trước 01/04 đã được gán khác trước đó.

Có thể thiết kế lại một đoạn lịch sử thành các phiên bản mới hoặc điều chỉnh các khoảng theo cơ chế quản lý khóa đã chọn. Nếu gộp các khoảng cùng thuộc tính, cần xem các fact đang tham chiếu khóa cũ. Không xóa khóa phiên bản đang được tham chiếu mà không có kế hoạch sửa liên kết.

### 9.3. Lưu vết hiểu biết cũ khi có yêu cầu

Sau chỉnh sửa, mô hình Type 2 chỉ theo thời gian hiệu lực có thể thể hiện lịch sử đã sửa. Nó chưa tự trả lời “trước ngày 01/05, báo cáo đã tin vùng nào cho ngày 25/03?”.

Muốn giữ câu trả lời đó, có thể cần thời gian ghi nhận, bảng audit, snapshot công bố hoặc mô hình hai trục thời gian phù hợp. Chọn mức cần thiết theo nhu cầu tái hiện, không mặc định Type 2 giải quyết mọi dạng lịch sử.

### 9.4. Fact và tổng hợp downstream

Nếu fact giữ khóa phiên bản, cần tính lại liên kết bị ảnh hưởng. Tổng theo vùng, cửa sổ trượt và báo cáo đã xuất có thể cần làm mới. Dùng lineage để tìm phụ thuộc, đồng thời dùng semantics khoảng để xác định phạm vi ngày chính xác.

Chỉ sửa dimension mà không xét fact đã gán khóa có thể để báo cáo tiếp tục dùng vùng cũ. Ngược lại, một truy vấn động theo khoảng có thể lập tức đổi kết quả quá khứ sau khi dimension được sửa; việc công bố cần phản ánh chính sách này.

## 10. Type 3 và các thiết kế kết hợp

### 10.1. Giữ một giá trị trước đó

Ví dụ Type 3 có các cột:

```text
customer_id
current_region
previous_region
region_changed_at
```

Nó có thể trả lời so sánh hiện tại với vùng trước gần nhất theo quy tắc. Sau nhiều lần chuyển, nó không tự giữ toàn bộ chuỗi vùng và khoảng hiệu lực.

Cần xác định “previous” là lần trước gần nhất, vùng đầu năm hay một mốc cố định khác. Không dùng cùng tên cho những nghĩa khác nhau.

### 10.2. Chọn theo thuộc tính

| Thuộc tính ví dụ | Nhu cầu | Hướng cân nhắc |
|---|---|---|
| Thời điểm đăng ký đầu tiên | Giữ giá trị gốc đã xác nhận | Type 0, cùng quy trình sửa lỗi nếu cần |
| Tên hiển thị bị sửa chính tả | Dùng cách viết đúng hiện tại | Type 1 nếu không có yêu cầu lịch sử ở lớp này |
| Vùng tại thời điểm bán | Phân tích theo hiệu lực | Type 2 với nguồn hiệu lực phù hợp |
| Vùng hiện tại và vùng trước gần nhất | So sánh hữu hạn hai trạng thái | Type 3 nếu đủ yêu cầu |
| Điểm thay đổi liên tục theo phút | Có thể cần chuỗi đo riêng | Cân nhắc fact/snapshot thay vì tạo dimension rất nhiều phiên bản |

Không có chiến lược duy nhất đúng cho cả dimension. Cũng không nên đưa mọi thuộc tính thay đổi nhanh vào Type 2 nếu grain và khối lượng tạo ra không phù hợp nhu cầu phân tích.

### 10.3. Xóa và ngừng hiệu lực

Nguồn không trả một khách hàng trong một ảnh chụp chưa tự chứng minh khách hàng bị xóa; ảnh chụp có thể thiếu. Cần tín hiệu xóa hoặc xác nhận đầy đủ theo hợp đồng.

Nếu thực thể ngừng hoạt động, có thể kết thúc hiệu lực hoặc giữ thuộc tính trạng thái theo yêu cầu. Nếu có yêu cầu xóa dữ liệu theo chính sách, không mặc định giữ bản cũ trong Type 2 là đủ hoặc được phép. Phải áp dụng quy trình lưu giữ và bảo vệ cho cả lịch sử, bản sao và đầu ra dẫn xuất trong phạm vi liên quan.

## 11. Các bất biến cần kiểm tra

### 11.1. Khóa và khoảng

- Khóa phiên bản không rỗng và duy nhất.
- Khóa nguồn có đủ namespace.
- `valid_to` sau `valid_from` nếu có.
- Không có khoảng chồng lấn cho cùng thực thể ngoài mô hình cho phép.
- Số dòng mở đúng chính sách; không tự buộc đúng một dòng mở cho thực thể đã kết thúc.
- Không có khoảng trống ngoài mong đợi trong phạm vi được hứa bao phủ.

Khoảng trống không phải lúc nào cũng lỗi: một thực thể có thể có giai đoạn không hiệu lực. Cần kiểm tra theo hợp đồng, không áp điều kiện liên tục cho mọi mô hình.

### 11.2. Truy vấn phát hiện chồng lấn

```sql
SELECT
    a.customer_version_key AS version_a,
    b.customer_version_key AS version_b
FROM dim_customer_version AS a
JOIN dim_customer_version AS b
    ON a.source_system = b.source_system
   AND a.customer_id = b.customer_id
   AND a.customer_version_key < b.customer_version_key
   AND (b.valid_to IS NULL OR a.valid_from < b.valid_to)
   AND (a.valid_to IS NULL OR b.valid_from < a.valid_to);
```

Kết quả kỳ vọng không có cặp vi phạm trong mô hình mỗi thực thể chỉ có một trạng thái ở một thời điểm. Các khoảng tiếp giáp đúng một mốc không bị tính chồng lấn.

### 11.3. Kiểm tra thay đổi và liên kết fact

| Tình huống thử | Kết quả cần kiểm chứng |
|---|---|
| Gửi lại cùng thay đổi | Không tạo thêm phiên bản nghiệp vụ |
| Chỉ thay thuộc tính Type 1 | Không tạo Type 2 ngoài chính sách; phạm vi ghi đè đúng |
| Đổi thuộc tính Type 2 | Đóng/mở đúng mốc, giữ đủ trạng thái trước/sau |
| Fact đúng mốc chuyển | Chỉ khớp phiên bản bắt đầu tại mốc đó |
| Dimension đến sau fact | Có đường xử lý và cập nhật liên kết phù hợp |
| Thay đổi hồi tố | Sửa đúng đoạn, không phá khoảng không liên quan |
| Lỗi giữa đóng và mở | Phục hồi không để trạng thái công bố dở dang |
| Hai bên ghi đồng thời | Không tạo hai phiên bản hiện tại xung đột |

Không chỉ so số dòng. Một phiên bản bị mất và một phiên bản khác bị nhân có thể giữ nguyên tổng đếm nhưng làm sai lịch sử.

## 12. Triển khai với công cụ và vận hành

### 12.1. dbt và phát hiện thay đổi

Các mô hình và cơ chế snapshot có thể giúp theo dõi thay đổi theo cấu hình, nhưng phải kiểm tra chúng dùng mốc cập nhật nào và lưu lịch sử theo nghĩa gì. Lịch sử được quan sát từ khi triển khai không tự tạo lại những thay đổi trước đó mà nguồn không cung cấp.

Cần định nghĩa khóa duy nhất, tập thuộc tính, null, xóa và dữ liệu đến muộn. Đừng suy khả năng hồi tố hoặc hai trục thời gian chỉ từ nhãn Type 2 của một tính năng.

### 12.2. Spark và hợp nhất lịch sử

Spark có thể chuẩn bị thay đổi, so thuộc tính và hợp nhất vào lớp bảng phù hợp. Nguồn hợp nhất phải có grain rõ, xử lý nhiều phiên bản cùng thực thể và có cách ngăn bản cũ ghi đè mới.

Trên lakehouse, dùng cơ chế commit bảng được hỗ trợ thay vì sửa tệp ngoài giao thức. Trên warehouse, kiểm tra giao dịch, ràng buộc và tranh chấp thực tế. Một câu `MERGE` không tự giải quyết lịch sử chồng lấn hoặc thứ tự nguồn chưa xác định.

### 12.3. DataOps và khả năng truy vết

Giữ phiên bản mã, chính sách thuộc tính, dữ liệu đầu vào cần thiết, kết quả kiểm tra và mốc công bố. Theo dõi số phiên bản mới, xung đột, chưa liên kết và thay đổi hồi tố theo nguồn.

Khi một thuộc tính đổi từ Type 1 sang Type 2, không thể tự khôi phục lịch sử đã bị ghi đè nếu không có nguồn khác. Cần xác định mốc bắt đầu bảo đảm, kế hoạch backfill nếu có dữ liệu và thông báo giới hạn của sản phẩm.

## 13. Bài tập lựa chọn chiến lược

### 13.1. Đề bài

Dùng ví dụ C7 ở phần 6. Nhu cầu bổ sung:

- Tên hiển thị chỉ cần cách viết đúng hiện tại.
- Vùng và phân khúc cần phân tích tại lúc bán.
- Thời điểm đăng ký đầu tiên được giữ theo giá trị đã xác nhận; lỗi của giá trị gốc được xử lý qua quy trình riêng.
- Ngày 01/05 nhận sửa hiệu lực vùng South từ 01/04 về 20/03.
- Có fact O4 bán lúc 25/03 10:00, đã gán phiên bản 302 trước khi nhận sửa.

Hãy:

1. Chọn chiến lược cho ba nhóm thuộc tính.
2. Xác định phiên bản của O1, O2, O3 trước chỉnh sửa.
3. Giải thích O4 cần thuộc vùng nào sau chỉnh sửa theo hiểu biết mới.
4. Nếu O4 giữ khóa phiên bản cũ và dimension chỉ được thêm một dòng mới từ 01/05, báo cáo có đúng không?
5. Nêu điều cần giữ để biết báo cáo trước ngày 01/05 đã phân loại O4 thế nào.
6. Nêu ít nhất ba kiểm tra cần có sau thay đổi hồi tố.

### 13.2. Phần tự đối chiếu

**Câu 1:** Tên có thể Type 1; vùng/phân khúc dùng Type 2 với hiệu lực phù hợp; thời điểm đăng ký đầu tiên theo Type 0 và chính sách sửa lỗi đã nêu. Phải ghi rõ Type 1 trên tên áp cho những phiên bản nào để không vô tình giữ cách viết cũ ở các dòng lịch sử.

**Câu 2:** O1 ngày 05/03 dùng 301; O2 ngày 15/03 dùng 302; O3 ngày 05/04 dùng 303 theo lịch sử ban đầu.

**Câu 3:** O4 ngày 25/03 thuộc South / premium theo thông tin hiệu lực đã sửa. Phiên bản khóa cụ thể sau tái cấu trúc phụ thuộc phương án quản lý khóa; không được mặc định một mã mới khi đề chưa quy định.

**Câu 4:** Không. Thêm từ 01/05 phản ánh thời điểm nhận thay vì hiệu lực 20/03. Nếu fact vẫn gán 302 với thuộc tính North cho toàn khoảng cũ, báo cáo tại lúc bán của O4 vẫn sai. Cần điều chỉnh lịch sử và liên kết fact hoặc giao diện truy vấn theo chính sách.

**Câu 5:** Cần lịch sử thời điểm biết, audit hoặc phiên bản công bố cùng đầu vào và logic đủ để giải thích kết quả cũ. Type 2 chỉ theo hiệu lực sau sửa không tự cung cấp toàn bộ câu trả lời.

**Câu 6:** Kiểm tra các khoảng mới không chồng lấn hoặc có khoảng trống ngoài mong đợi; O4 khớp đúng phiên bản South; O1/O2 không bị đổi ngoài phạm vi; fact không nhân dòng; tổng theo vùng trước/sau có chênh lệch giải thích được; chạy lại không tạo thêm phiên bản. Lineage giúp làm mới tổng hợp và báo cáo liên quan.

## 14. Câu hỏi tự kiểm tra

- Vì sao giữ lịch sử không luôn là lựa chọn phù hợp cho mọi thuộc tính?
- Type 1 trên một thuộc tính có thể tác động mọi phiên bản Type 2 như thế nào?
- Một khóa phiên bản dimension khác mã khách hàng chuẩn ở điểm nào?
- Tại sao thời điểm phát hiện thay đổi không tự là thời điểm hiệu lực?
- Khi nào một cờ `is_current` có thể gây hiểu nhầm với dữ liệu hiệu lực tương lai?
- Những gì phải được xem lại khi đổi chính sách SCD của một thuộc tính đang được sử dụng?

Chiến lược SCD phù hợp xuất phát từ cách người dùng cần hiểu hiện tại và quá khứ. Khi thuộc tính, khóa, hiệu lực, thời điểm biết và chính sách sửa được định nghĩa rõ, Data Engineer có thể giữ lịch sử cần thiết, liên kết fact đúng và vận hành thay đổi mà vẫn giải thích được kết quả.