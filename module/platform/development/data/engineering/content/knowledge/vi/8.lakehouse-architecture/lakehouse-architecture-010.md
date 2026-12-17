# Đánh giá tương thích đọc ghi giữa nhiều engine

Một bảng lakehouse có thể được Spark ghi, một engine SQL khác đọc và một tác vụ thứ ba bảo trì. Việc tất cả cùng mở được một bảng append đơn giản chưa chứng minh chúng phối hợp đúng sau update, delete, đổi schema hoặc bật một tính năng mới.

Tương thích cần được đánh giá cho **một tổ hợp engine, connector, phiên bản bảng, feature, catalog, lưu trữ và cấu hình cụ thể**. Nó còn phải giữ đúng kiểu dữ liệu, trạng thái đọc, quy tắc ghi và quyền. Đây là một hợp đồng có phạm vi, không phải một nhãn chung “hỗ trợ định dạng”.

Trong chương kiến trúc lakehouse của mô-đun kỹ thuật dữ liệu, bài này giúp bạn:

- Tách các mức tương thích từ đọc tệp đến ghi và vận hành bảng.
- Lập ma trận có hướng writer-reader và hồ sơ phiên bản.
- Kiểm tra kiểu, schema, xóa, lịch sử và dữ liệu thay đổi.
- Xác định tác động của catalog, cache, quyền và nhiều writer.
- Xây bộ thử nghiệm nhỏ có kết quả chính xác trước khi đo tải.
- Đưa kiểm chứng vào quy trình phát hành và DataOps.

Các engine được nêu làm ví dụ vai trò, không khẳng định mọi phiên bản của chúng hỗ trợ cùng tính năng. Khi áp dụng, phải đối chiếu tài liệu đúng phiên bản và kiểm tra tổ hợp thực tế.

## 1. Các mức tương thích khác nhau

| Mức | Điều cần chứng minh | Điều chưa thể kết luận |
| --- | --- | --- |
| Truy cập lưu trữ | Đọc được object hoặc tệp theo quyền | Hiểu trạng thái hợp lệ của bảng |
| Đọc định dạng tệp | Giải mã được những kiểu và cấu trúc bên trong | Áp dụng được delete, log hoặc metadata bảng |
| Đọc bảng | Hiểu schema, phiên bản và thay đổi được dùng | Ghi được mọi thao tác |
| Ghi bảng | Tạo dữ liệu và commit theo protocol | Phối hợp đúng với mọi writer khác |
| Ngữ nghĩa | Đọc và ghi giữ được giá trị, thời gian, grain và quy tắc | Đạt mục tiêu hiệu năng hoặc quyền |
| Vận hành | Cache, bảo trì, phục hồi và quyền đáp ứng hợp đồng | Mọi thay đổi tương lai sẽ tương thích |

Một reader Parquet có thể đọc được dòng đã bị bảng đánh dấu xóa. Một client tạo tệp đúng nhưng không dùng cơ chế commit phù hợp có thể không trở thành writer hợp lệ của bảng.

Phải kiểm tra tới mức mà sản phẩm cần, không dừng ở mức đầu tiên thành công.

## 2. Lập hồ sơ từng đường sử dụng

Với mỗi đường, ghi ít nhất:

- Engine và phiên bản chính xác.
- Connector, thư viện runtime cùng phiên bản.
- Định dạng bảng, phiên bản hoặc protocol và feature đang bật.
- Catalog, namespace, định danh bảng và cơ chế commit.
- Loại lưu trữ cùng cấu hình truy cập cần thiết.
- Vai trò reader, writer, consumer hay maintenance.
- Cấu hình ảnh hưởng kiểu, múi giờ, schema, retry hoặc isolation.
- Danh tính thực thi và phạm vi quyền.
- Ngày kiểm chứng, trường hợp kiểm tra và bằng chứng.

Một cấu hình có cùng tên engine nhưng khác connector có thể có khả năng khác. Một client mới hơn có thể ghi ra feature mà client khác chưa hiểu.

Tài liệu [Delta Lake feature compatibility](https://docs.delta.io/versioning/) là ví dụ về việc phải xét riêng yêu cầu reader, writer và các tính năng được khai báo trên bảng. Không nên lấy một số phiên bản thư viện duy nhất làm đại diện cho mọi đường sử dụng.

### 2.1. Phân biệt tài liệu hỗ trợ với bằng chứng đã thử

Có thể dùng các trạng thái nội bộ:

| Trạng thái | Ý nghĩa |
| --- | --- |
| Theo tài liệu có hỗ trợ | Có cơ sở để đưa vào thử nghiệm, chưa chứng minh cấu hình dự án |
| Đã kiểm chứng | Đạt những trường hợp và cấu hình được ghi rõ |
| Có điều kiện | Chỉ đạt khi có giới hạn hoặc cấu hình được nêu |
| Không hỗ trợ theo tài liệu | Không đưa vào như một khả năng sẵn có trong phạm vi đó |
| Thử nghiệm không đạt | Có kết quả lỗi hoặc sai cần phân tích |
| Chưa kiểm chứng | Chưa có đủ bằng chứng, không đồng nghĩa đã đạt hoặc chắc chắn không có khả năng |

Không chuyển một ô chưa kiểm chứng thành dấu đạt chỉ vì một engine khác đã làm được.

## 3. Tương thích là quan hệ có hướng

Giả sử hệ thống dự kiến có hai writer W1 và W2, hai reader R1 và R2. Với mỗi thao tác được yêu cầu, cần kiểm chứng những cặp liên quan:

| Writer tạo thay đổi | Reader quan sát | Điều cần thử |
| --- | --- | --- |
| W1 | R1 | Đọc dữ liệu sau thao tác theo cùng mốc |
| W1 | R2 | Tương tự, qua connector và quyền của R2 |
| W2 | R1 | Dữ liệu W2 tạo vẫn giữ ngữ nghĩa ở R1 |
| W2 | R2 | Đọc đúng trạng thái và feature W2 sử dụng |

W1 có thể là Spark, R2 có thể là một engine SQL phục vụ BI; W2 có thể là một đường ingestion khác nếu tổ hợp đó được hỗ trợ. Tên vai trò không bảo đảm khả năng thực tế.

Cần thêm những chuỗi ghi liên tiếp, như W1 tạo bảng, W2 cập nhật, rồi R1 và R2 đọc. Từng writer tự ghi một bảng riêng thành công chưa chứng minh chúng có thể ghi chung bảng.

### 3.1. Không suy ra đối xứng hoặc bắc cầu

W1 ghi và R2 đọc được không chứng minh R2 có thể ghi. A làm việc được với B, B làm việc được với C cũng không tự chứng minh mọi đầu ra hoặc feature của A đều phù hợp C.

Phải xét đúng hướng, thao tác và trạng thái của bảng sau thao tác.

## 4. Catalog và định danh bảng phải cùng một thực thể

Hai engine cùng nhìn tên `sales.orders` chưa chắc đang đọc cùng bảng. Chúng có thể dùng catalog khác, vị trí khác hoặc một bản metadata được đăng ký ở mốc cũ.

Cần kiểm tra:

- Tên đầy đủ và định danh bảng mà nền tảng cung cấp.
- Vị trí dữ liệu cùng metadata nguồn có thẩm quyền.
- Snapshot, commit hoặc version mà mỗi truy vấn đã dùng.
- Nhánh hoặc tham chiếu nếu kiến trúc sử dụng.
- Cấu hình ánh xạ môi trường và tên.

```mermaid
flowchart TB
    W1[Writer W1] --> C[Catalog và giao thức commit đã xác định]
    W2[Writer W2 nếu được hỗ trợ] --> C
    C --> T[Cùng bảng và lịch sử hợp lệ]
    R1[Reader R1] --> C
    R2[Reader R2] --> C
    T --> S[Lưu trữ cùng metadata và tệp liên quan]
```

Nếu hai hệ thống tự quản hai lịch sử metadata độc lập trên cùng tập tệp, việc nhìn chung vị trí không tự tạo ra phối hợp giao dịch. Phải có kiến trúc được hỗ trợ về nguồn metadata và quyền ghi.

### 4.1. Cache không phải lúc nào cũng là lỗi định dạng

Một reader có thể giữ metadata hoặc kết quả đã cache. Sau commit, nó có thể chưa thấy bản mới theo cách cấu hình của môi trường.

Trước khi kết luận dữ liệu bị mất, cần biết truy vấn yêu cầu snapshot cố định hay trạng thái mới nhất, mốc nào đã được dùng và độ trễ phản ánh được chấp nhận. Không ép refresh hoặc thay cấu hình tùy ý trước khi ghi nhận tình huống cần chẩn đoán.

Một kết quả từ snapshot cũ có thể nhất quán nhưng không đáp ứng hợp đồng độ mới. Tính đúng của snapshot và độ mới đầu cuối là hai điều kiện khác nhau.

## 5. Đọc cùng dữ liệu phải cùng ngữ nghĩa

Cần phân biệt:

- Schema nhìn thấy được.
- Giá trị và kiểu thực tế.
- Trạng thái bảng được chọn.
- Công thức SQL được thực hiện.
- Phạm vi quyền và dữ liệu đầu vào.

Hai truy vấn khác kết quả có thể do khác snapshot, filter hoặc quyền, không nhất thiết do connector giải mã sai. Ngược lại, hai kết quả tổng bằng nhau chưa chứng minh mọi dòng cùng giá trị.

Tài liệu [Trino Iceberg connector — Type mapping](https://trino.io/docs/current/connector/iceberg.html#type-mapping) cho thấy một tích hợp có những ánh xạ kiểu cụ thể và có thể không đối xứng giữa hai hướng. Đây là lý do cần đọc bảng ánh xạ của từng connector thay vì chỉ so tên kiểu.

### 5.1. Những kiểu và biểu diễn cần ưu tiên

| Nhóm | Điều cần kiểm tra |
| --- | --- |
| Số nguyên | Phạm vi, dấu, tràn và chuyển qua định dạng trung gian |
| Decimal | Precision, scale, làm tròn, phép tính và ghi lại |
| Số gần đúng | Dung sai, giá trị đặc biệt nếu sản phẩm cho phép |
| Chuỗi | Unicode, khoảng trắng, chuỗi rỗng, hoa-thường và số 0 đầu mã |
| Date/timestamp | Múi giờ, ý nghĩa instant hay giờ địa phương, độ chính xác |
| NULL | Khác chuỗi rỗng, mặc định và giá trị không áp dụng |
| Cấu trúc lồng | Trường con, thứ tự, map key, array và schema evolution |
| Binary hoặc định dạng chuyên biệt | Encoding và khả năng đọc, ghi hai hướng |

Chỉ cần những nhóm có trong hợp đồng thực tế, nhưng phải có trường hợp biên phù hợp. Một mẫu chỉ có số nguyên nhỏ và chuỗi ASCII dễ che mất lỗi quan trọng.

### 5.2. Round-trip

Một kiểm tra round-trip có thể là:

```text
W1 ghi dữ liệu chuẩn
    -> R2 đọc và đối chiếu
    -> đường writer W2 được hỗ trợ ghi lại vào bảng thử riêng
    -> R1 đọc và đối chiếu với dữ liệu chuẩn
```

Bảng thử riêng giúp quan sát chuyển kiểu mà không trộn với cập nhật bảng gốc. Cần ghi rõ thao tác sao chép có thay đổi schema hoặc default không.

Đọc không lỗi nhưng ghi lại làm mất phần thập phân vẫn không đáp ứng hợp đồng round-trip.

## 6. Timestamp và ngày nghiệp vụ

Một giá trị biểu thị instant UTC và một giá trị giờ địa phương không có múi giờ là hai ý nghĩa khác nhau. Cùng cách hiển thị văn bản chưa chứng minh cùng instant; cùng instant cũng có thể hiển thị khác theo cấu hình phiên.

Ví dụ:

```text
Instant: 2026-02-28 18:30:00 UTC
Tại Asia/Ho_Chi_Minh: 2026-03-01 01:30:00
Ngày nghiệp vụ theo múi giờ đó: 2026-03-01
Ngày theo UTC: 2026-02-28
```

Nếu một engine lấy ngày UTC còn engine kia lấy ngày nghiệp vụ, báo cáo có thể lệch kỳ dù đều đọc đúng timestamp theo cấu hình riêng.

Cần xác định:

- Cột lưu instant hay một giá trị giờ địa phương.
- Quy tắc chuyển và múi giờ nghiệp vụ.
- Độ chính xác phải được giữ.
- Cách truyền timestamp qua API, file và SQL.
- Có dùng một cột ngày đã chuẩn hóa hay suy lại khi truy vấn.

Tên `_utc` là cam kết được writer thực hiện và reader hiểu đúng, không tự chuyển dữ liệu sang UTC.

## 7. Schema evolution phải được thử qua các reader cũ

Những thao tác cần xét theo nhu cầu:

| Thay đổi | Tình huống cần kiểm tra |
| --- | --- |
| Thêm cột nullable | Dòng cũ có NULL theo hợp đồng, dòng mới đọc đúng |
| Đổi tên | Reader hiểu định danh cột và metadata tương ứng, không nhầm với cột khác |
| Thay thứ tự | Reader không ánh xạ sai theo vị trí khi hợp đồng không cho phép |
| Đổi kiểu được hỗ trợ | Không mất miền giá trị, độ chính xác hoặc làm client không đọc được |
| Đổi cấu trúc lồng | Trường con cùng những client liên quan vẫn đúng |
| Bỏ rồi thêm tên giống cũ | Không nhầm dữ liệu thế hệ cũ thành thuộc tính mới |

Không tự coi đổi tên là drop rồi add một cột cùng dữ liệu. Những định dạng có định danh trường cần writer và reader tôn trọng đúng cơ chế.

Tính năng mới có thể thay yêu cầu protocol hoặc format version. Một engine nâng cấp và ghi thành công chưa chứng minh các reader chưa nâng cấp còn hoạt động.

### 7.1. Default và cột sinh tự động

Nếu một engine tự điền default hoặc tính cột dẫn xuất, còn engine khác không thực hiện tương đương, hai đường ghi có thể tạo dữ liệu khác nghĩa. Cần biết trách nhiệm đó thuộc protocol, engine hay logic ứng dụng.

Không dùng một constraint chỉ được metadata ghi nhận như bằng chứng mọi writer đều cưỡng chế. Kiểm tra phải đưa dữ liệu vi phạm phù hợp và xác định hành vi được yêu cầu: từ chối, chuẩn hóa hay xử lý qua nhánh khác.

## 8. Update và delete phải được đọc đúng ở mọi đường bắt buộc

Một reader chỉ hỗ trợ dữ liệu append có thể không đáp ứng bảng sử dụng delete file, deletion vector hoặc log chưa hợp nhất. Cùng đọc được tệp cơ sở không phải bằng chứng đúng sau xóa.

Cần thử:

- Update một dòng trong tệp có các dòng không bị tác động.
- Delete một khóa, không chỉ xóa toàn partition.
- Insert và update sau một lần delete theo hợp đồng.
- Một loại biểu diễn xóa mà writer thực tế tạo.
- Reader trước và sau compaction hoặc rewrite.

Nếu client không hiểu một feature, hành vi phù hợp phải theo hợp đồng và khả năng được hỗ trợ; không được coi đọc phần cơ sở bỏ qua feature là một cách tương thích đúng.

### 8.1. Ghi theo phiên bản nguồn vẫn là trách nhiệm pipeline

Có merge hoặc upsert không tự giải quyết một bản ghi cũ đến sau bản mới. Cần khóa, thứ tự nguồn và điều kiện cập nhật.

Khả năng commit của định dạng và việc chọn đúng phiên bản nghiệp vụ là hai trách nhiệm khác nhau. Bộ kiểm tra cần đánh giá cả hai, không quy mọi lỗi cho connector hoặc coi định dạng tự làm dữ liệu nguồn đúng.

## 9. Kiểu đọc hiện hành, lịch sử và thay đổi

Một yêu cầu “đọc được bảng” cần nêu đó là:

- Snapshot hiện hành theo một mốc.
- Snapshot quá khứ còn được hỗ trợ.
- Trạng thái đã được hợp nhất ở một mức riêng.
- Các khóa đã thay đổi với giá trị cuối.
- Dòng thay đổi có thao tác hoặc ảnh trước/sau.

Hudi mô tả sự khác nhau giữa snapshot, read-optimized, incremental latest-state và CDC tại [Table & Query Types](https://hudi.apache.org/docs/table_types/). Không so hai kiểu đọc khác ngữ nghĩa rồi kết luận một engine sai chỉ vì chúng không cùng kết quả hoặc độ mới.

### 9.1. Mốc và ranh giới của feed

Cần ghi:

- Điểm đầu và cuối là gì, có được bao gồm không?
- Mốc của hai engine có cùng nghĩa không?
- Consumer mới nhận snapshot ban đầu hay chỉ thay đổi?
- Retry bắt đầu lại có tạo lặp không?
- Nếu hết dữ liệu lịch sử thì lỗi hay khởi tạo lại theo cơ chế nào?
- Schema dùng cho từng khoảng thay đổi là schema nào?

Một feed của bảng không tự giữ mọi sự kiện nguồn nếu pipeline đã rút gọn trước khi ghi. Muốn mọi lần chuyển trạng thái, phải kiểm chứng cả nơi thông tin được giữ, không chỉ API đọc.

## 10. Bộ dữ liệu nhỏ để kiểm chứng ngữ nghĩa

Dữ liệu dưới đây là giả định học tập. Grain là một dòng mỗi đơn hiện hành; mã đơn và khách là chuỗi. `amount` có kiểu decimal hai chữ số thập phân, đơn vị thống nhất trong phạm vi ví dụ nhưng không tự gắn tiền tệ.

| order_id | source_version | customer_id | amount | status | created_at_utc | note |
| --- | ---: | --- | ---: | --- | --- | --- |
| 0001 | 1 | 0012 | 123,45 | PAID | 2026-02-28 18:30:00Z | Cà phê |
| 0002 | 1 | NULL | NULL | CREATED | 2026-03-01 00:00:00Z | Chuỗi rỗng |
| 0003 | 1 | 0013 | 200,00 | PAID | 2026-03-01 02:00:00Z | NULL |

“Chuỗi rỗng” trong bảng mô tả giá trị có độ dài 0, không phải chữ `Chuỗi rỗng` cần được nạp. Các số trong cột amount dùng dấu phẩy để trình bày; khi tạo fixture phải dùng biểu diễn decimal đúng của môi trường, không đưa qua số gần đúng ngoài ý muốn.

Những điều phải giữ:

- Mã `0001` không trở thành `1`; khách `0012` không thành `12`.
- 123,45 và 200,00 giữ đúng độ chính xác theo hợp đồng.
- Chuỗi Unicode đọc đúng và không bị cắt.
- Chuỗi rỗng của đơn 0002 khác NULL ở note của 0003.
- customer_id và amount của 0002 vẫn là giá trị thiếu, không tự điền mã hoặc 0.
- Timestamp 0001 biểu thị đúng instant và được phân ngày theo quy tắc đã chọn.

Kết quả cơ sở:

```text
Số đơn = 3
Số amount đã biết = 2
Số amount thiếu = 1
Tổng amount đã biết = 323,45
Số đơn PAID = 2
```

Tổng đã biết không được mô tả là tổng đầy đủ mọi amount khi còn một giá trị thiếu.

### 10.1. Truy vấn kiểm tra cơ sở

```sql
SELECT
    COUNT(*) AS order_count,
    COUNT(amount) AS known_amount_count,
    COUNT(CASE WHEN amount IS NULL THEN 1 END)
        AS missing_amount_count,
    SUM(amount) AS known_amount_sum,
    COUNT(CASE WHEN status = 'PAID' THEN 1 END)
        AS paid_order_count
FROM test_orders;
```

Truy vấn chỉ là một phần bộ kiểm tra. Cần đọc chi tiết theo khóa để xác nhận không có hai lỗi bù trừ trong tổng. Không dựa vào thứ tự dòng đầu ra khi chưa có `ORDER BY`.

## 11. Chuỗi thao tác và kết quả kỳ vọng

Dùng bảng thử cùng lịch sử có thể truy vết:

| Bước | Thao tác | Số đơn | Amount đã biết | Tổng đã biết |
| --- | --- | ---: | ---: | ---: |
| S0 | Nạp dữ liệu cơ sở | 3 | 2 | 323,45 |
| S1 | Cập nhật 0001 lên phiên bản 2, amount 130,00 | 3 | 2 | 330,00 |
| S2 | Xóa 0003 khỏi trạng thái hiện hành | 2 | 1 | 130,00 |
| S3 | Thêm 0004 phiên bản 1, amount 50,50, trạng thái PAID | 3 | 2 | 180,50 |
| S4 | Nhận lại cùng thay đổi ở S3 theo giao thức pipeline | 3 | 2 | 180,50 |

Ở S3, những khóa hiện hành phải là 0001, 0002 và 0004. Giữ nguyên các thuộc tính khác của những dòng chưa được yêu cầu đổi trong chuỗi thử.

Sau mỗi bước:

1. Ghi version hoặc snapshot đã commit.
2. Yêu cầu mỗi reader đọc đúng mốc cần so.
3. Đối chiếu schema, khóa và giá trị chi tiết.
4. Đối chiếu kiểm tra tổng hợp.
5. Ghi lỗi, thời điểm thấy dữ liệu và cấu hình liên quan.

### 11.1. Không so những mốc khác nhau

Nếu R1 đọc S2 trong khi R2 đã đọc S3, tổng 130,00 và 180,50 đều có thể đúng cho snapshot của chúng. Để so tương thích, cần pin cùng mốc hoặc có bằng chứng chúng đang quan sát cùng trạng thái đã yêu cầu.

Nếu hợp đồng là “thấy mới nhất trong một giới hạn”, cần đo thời gian phản ánh thay đổi và kiểm tra cache. Không thay yêu cầu đó bằng việc một lần cuối cùng đã thấy đúng.

### 11.2. Bổ sung schema và dữ liệu biên

Sau chuỗi cơ sở, có thể thêm một cột nullable hoặc kiểm tra rename theo khả năng cần dùng, rồi đọc lại cả dữ liệu trước và sau thay đổi. Cần giữ kỳ vọng về cột cũ, giá trị NULL của dòng cũ và feature được bật.

Với workload thật, bổ sung decimal ở gần giới hạn, timestamp có phần lẻ cần giữ, cấu trúc lồng hoặc mã có ký tự đặc biệt khi chúng nằm trong hợp đồng. Không cần thêm mọi kiểu mà sản phẩm không dùng.

## 12. Nhiều writer phải dùng cơ chế phối hợp phù hợp

Một bộ thử nghiệm nhiều writer cần gồm:

- Hai writer ghi phạm vi rời nhau.
- Hai writer sửa cùng khóa hoặc tệp theo cơ chế được hỗ trợ.
- Một writer mới trong lúc backfill đang chạy.
- Writer hoạt động đồng thời với maintenance.
- Lỗi trước commit, sau commit nhưng trước xác nhận và retry.

Cần biết cơ chế commit, validation, lock hoặc retry được dùng trong tổ hợp đó. Không tự coi các writer dùng cùng object storage đã có chung giao dịch.

### 12.1. Kết quả hợp lệ không chỉ có một kiểu trạng thái tác vụ

Một xung đột có thể được retry hoặc trả lỗi đúng thiết kế thay vì cả hai tác vụ đều thành công ngay. Cần đối chiếu với mục tiêu cùng cơ chế được hỗ trợ.

Điều quan trọng là không mất thay đổi ngoài hợp đồng, không tạo trạng thái nửa vời và có thể tiếp tục hoặc xử lý lỗi trong phạm vi vận hành. Cả hai tác vụ trả thành công nhưng kết quả mất dữ liệu là lỗi nghiêm trọng hơn một xung đột được báo rõ.

### 12.2. Giao dịch một bảng không tự bao phủ nhiều bảng

Bảng đơn cùng bảng tổng hợp có thể được ghi ở hai commit khác nhau. Nếu người dùng cần chúng cùng một bản công bố, phải có cơ chế phối hợp hoặc giao diện phản ánh trạng thái đó.

Tương tự, checkpoint nguồn và thông báo tới downstream không tự nằm trong cùng giao dịch bảng. Tương thích engine không thay thế thiết kế đầu cuối của pipeline.

## 13. Maintenance có thể thay đổi điều reader phải xử lý

Compaction, rewrite, đổi cách tổ chức, đổi spec, tạo checkpoint metadata hoặc những hoạt động khác có thể tạo trạng thái bảng khác về vật lý. Cần kiểm tra reader trước và sau những công việc nằm trong vận hành thật.

Những tình huống quan trọng:

- Sau hợp nhất, kết quả hiện hành không đổi ngoài yêu cầu.
- Reader hiểu những cấu trúc mà tác vụ bảo trì tạo.
- Reader hoặc stream đang dùng không bị mất tệp cần thiết ngoài cam kết.
- Dữ liệu lịch sử còn trong cửa sổ vẫn đọc được đúng.
- Sau dọn theo chính sách, giới hạn đọc lịch sử và phục hồi được thể hiện rõ.

Không cho hai công cụ maintenance tự dọn theo những chính sách không biết nhau. Cần nguồn thẩm quyền về phiên bản được giữ và cơ chế bảng phù hợp.

Một công việc chạy thành công trong engine bảo trì vẫn cần được đối soát bằng reader phục vụ; đó mới là đầu ra người dùng quan sát.

## 14. Quyền và danh tính là một phần của tương thích vận hành

Hai engine có thể dùng hai mô hình quyền hoặc danh tính thực thi khác nhau. Kết quả khác nhau do một bên chỉ thấy vùng Bắc, bên kia thấy toàn bộ dữ liệu không phải một phép so ngữ nghĩa hợp lệ nếu chưa kiểm soát phạm vi.

Cần xác định:

- Chủ thể được đánh giá là người dùng hay vai trò dịch vụ.
- Quyền metadata, bảng, cột, dòng và object liên quan.
- Cách truyền hoặc ánh xạ danh tính.
- Những đường đọc trực tiếp có thể bỏ qua lớp hạn chế.
- Quyền ghi, đổi schema, bật feature và dọn dữ liệu.

Kiểm tra cả trường hợp được phép và bị từ chối. Một engine đọc đúng số liệu nhưng mở rộng phạm vi người dùng ngoài chính sách vẫn chưa đáp ứng hợp đồng hệ thống.

Việc đăng ký cùng một bảng vào công cụ thứ hai cũng cần xem quyền vị trí và khả năng quản lý metadata. Không tự cấp quyền object rộng chỉ để vượt một lỗi tích hợp chưa được phân tích.

## 15. So sánh kết quả và chẩn đoán khác biệt

Một trình tự chẩn đoán có thể là:

1. Xác nhận cùng dataset, catalog, môi trường và phạm vi quyền.
2. Xác nhận snapshot, commit hoặc mốc dữ liệu được dùng.
3. So schema cùng ánh xạ kiểu, cấu hình phiên và múi giờ.
4. So khóa và từng dòng, không phụ thuộc thứ tự ngẫu nhiên.
5. Xem feature update/delete và những tệp hoặc log reader đã áp dụng.
6. Xem SQL có cùng công thức, filter và chính sách NULL không.
7. Kiểm tra cache, độ trễ đồng bộ và metadata hiện có.
8. Thu nhỏ thành trường hợp có thể lặp lại rồi xác định trách nhiệm sửa.

### 15.1. Quy tắc đối soát

Số đếm và decimal cần đáp ứng độ chính xác đã quy định. Với số gần đúng, dùng dung sai có cơ sở; không áp một dung sai rộng cho mọi chỉ số để làm hai kết quả giống nhau.

Nếu so bằng fingerprint hoặc hash, phải có biểu diễn chuẩn, quy tắc NULL, thời gian và kiểu rõ. Hash do hai engine sinh có thể khác vì thuật toán hoặc cách serialize, dù giá trị nghiệp vụ giống nhau.

Một fingerprint khớp có thể là công cụ hỗ trợ, nhưng cần biết phạm vi và giới hạn trước khi thay mọi kiểm tra nội dung bằng nó.

### 15.2. Phân loại lỗi

| Nhóm khác biệt | Ví dụ hướng điều tra |
| --- | --- |
| Không cùng phạm vi | Catalog, quyền, ngày hoặc snapshot khác |
| Không cùng kiểu | Decimal bị đổi, timestamp bị giảm độ chính xác |
| Không cùng feature | Reader chưa hỗ trợ biểu diễn xóa được writer tạo |
| Không cùng ngữ nghĩa truy vấn | Khác xử lý ngày, NULL hoặc kiểu đọc |
| Không cùng trạng thái metadata | Cache hoặc tham chiếu chưa được cập nhật |
| Không cùng cơ chế ghi | Writer không phối hợp đúng hoặc dùng đường tệp ngoài giao thức |

Phân loại giúp sửa đúng lớp. Không mặc định mọi sai lệch đều được giải quyết bằng nâng engine hoặc xóa cache.

## 16. Hiệu năng chỉ được so sau khi tính đúng đã rõ

Reader nhanh hơn vì bỏ qua log hoặc delete marker không đáp ứng cùng câu hỏi. Một writer nhanh hơn vì bỏ kiểm tra hoặc tạo feature không tương thích cũng không hoàn thành cùng hợp đồng.

Sau khi các đường đạt tính đúng, có thể đo:

- Độ trễ đọc và độ trễ phản ánh commit.
- Byte đọc, ghi và chuyển.
- Mức đồng thời, bộ nhớ, spill cùng phần việc lập kế hoạch.
- Số tệp, kích thước và metadata.
- Thời gian maintenance và phục hồi.
- Tài nguyên của retry và các giới hạn cần vận hành.

Giữ dữ liệu, cấu hình, tải và cache đủ tương đồng cho mục đích so sánh. Nếu có khác biệt bắt buộc, phải ghi rõ thay vì gán toàn bộ kết quả cho tên engine.

Một ma trận có thể kết luận một đường tương thích đúng nhưng chưa đạt hiệu năng, hoặc đạt có điều kiện chỉ cho read-only. Không nên gộp mọi kết quả thành một ô “có hỗ trợ”.

## 17. Đưa kiểm chứng vào phát hành và DataOps

Những thay đổi có thể kích hoạt kiểm tra lại gồm:

- Nâng engine, connector hoặc thư viện bảng.
- Bật table feature, đổi format/protocol hoặc chế độ ghi.
- Đổi catalog, cơ chế commit, lưu trữ hoặc quyền.
- Đổi schema, partition, kiểu đọc hoặc logic hợp nhất.
- Thêm một writer, reader hoặc công cụ bảo trì.
- Thay chính sách dọn và lịch sử.

Một quy trình tham khảo:

```text
Kiểm kê client và hợp đồng hiện hành
    -> xác định đường bị ảnh hưởng
    -> thử trên bảng riêng cùng bộ dữ liệu chuẩn
    -> thử tải và phục hồi cần thiết
    -> ghi kết quả cùng giới hạn
    -> triển khai theo phạm vi đã chấp nhận
    -> quan sát và cập nhật hồ sơ tương thích
```

Trong dbt, cần ghi adapter và engine thực thi SQL cùng cấu hình lưu. Trong Spark, cần ghi runtime và connector thực tế, không chỉ phiên bản mã ứng dụng. DataOps liên kết thay đổi với test, runbook, lineage và chủ sở hữu.

Quay lại mã cũ không tự hạ được feature hoặc khôi phục mọi metadata đã thay. Kế hoạch khôi phục phải xem trạng thái dữ liệu và giao thức, không chỉ gói triển khai.

## 18. Kết luận đánh giá có phạm vi rõ

Một báo cáo tốt có thể nêu:

> Tổ hợp được kiểm chứng cho các reader và writer được liệt kê, trên schema cùng feature đã ghi, đạt insert/update/delete, đọc đúng mốc, các kiểm tra kiểu và những tình huống vận hành đã thực hiện. Những đường hoặc feature chưa thử được giữ ở trạng thái chưa kiểm chứng.

Cần kèm:

1. Ma trận có hướng và phiên bản đầy đủ.
2. Bảng, schema, feature, catalog cùng cấu hình.
3. Bộ dữ liệu cùng những kết quả mong đợi.
4. Mốc commit hoặc phiên bản của mỗi bước.
5. Kết quả đối soát, lỗi, hiệu năng và giới hạn.
6. Quyền, vận hành, điều kiện bảo trì và phục hồi.
7. Chủ sở hữu và điều kiện kiểm tra lại.

Đây là kết luận về một phạm vi, không phải cam kết mọi bảng tương lai đều đọc ghi được giữa mọi engine.

## 19. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu phù hợp hơn |
| --- | --- |
| Cùng Parquet nên cùng bảng | Trạng thái còn phụ thuộc metadata và feature |
| SELECT thành công chứng minh mọi thao tác | Cần update, delete, schema, lịch sử và vận hành theo nhu cầu |
| Read support suy ra write support | Đây là các hướng và năng lực khác nhau |
| Cùng tên bảng là cùng thực thể | Phải xác minh catalog, định danh và version |
| Tổng giống nhau là mọi dữ liệu đúng | Cần khóa, kiểu và giá trị chi tiết |
| Timestamp hiển thị khác nghĩa là instant khác | Có thể do múi giờ; cũng cần phát hiện chuyển đổi sai thật sự |
| Writer mới tự tương thích mọi reader cũ | Feature mới có thể đổi yêu cầu reader |
| Latest-state tương đương mọi thay đổi | Nó có thể chỉ giữ giá trị cuối của khóa đã đổi |
| Cache là nguyên nhân mặc định khi khác số | Cần kiểm tra phạm vi, version, kiểu và ngữ nghĩa trước |
| Nâng lại mã cũ là khôi phục toàn bộ | Feature, schema và dữ liệu có thể đã thay đổi |

## 20. Bài tập tự đánh giá

Một nhóm dùng engine A để merge đơn, engine B để phục vụ BI và engine C để compaction. A vừa được nâng cấp và bật cách biểu diễn xóa mới. B vẫn đọc được schema nhưng tổng số tiền cao hơn A. C chưa được kiểm tra với feature mới. Notebook của nhà phân tích còn đọc trực tiếp tệp Parquet. Nhóm chỉ so tổng và không ghi snapshot của từng truy vấn.

Hãy thực hiện:

1. Liệt kê những thông tin phiên bản và cấu hình cần thu thập.
2. Vẽ những cặp hoặc chuỗi tương thích cần kiểm chứng.
3. Nêu các nguyên nhân có thể làm tổng khác mà chưa vội kết luận.
4. Đề xuất bộ dữ liệu nhỏ kiểm tra update/delete và kiểu dữ liệu.
5. Giải thích vì sao notebook không là bằng chứng đối soát đúng của bảng.
6. Nêu điều kiện trước khi mở rộng feature mới cho toàn bộ workload.

**Gợi ý tự đối chiếu:** cần biết engine, connector, table feature/protocol, catalog, quyền, kiểu đọc và snapshot của từng đường. Phải thử A ghi-B đọc, C bảo trì rồi A/B đọc, cùng các đường writer và reader bắt buộc khác. Khác biệt có thể do mốc, quyền, kiểu, công thức, cache hoặc B không áp dụng biểu diễn xóa. Reader Parquet trực tiếp có thể nhìn dòng đã bị loại logic. Cần dữ liệu có update một khóa, delete một khóa, retry, decimal, NULL và timestamp có quy tắc ngày rõ. Feature chỉ được mở trong phạm vi có bằng chứng tính đúng, tương thích, vận hành và nguồn lực phù hợp; schema còn hiện không đủ để kết luận reader đã hiểu đầy đủ bảng.
