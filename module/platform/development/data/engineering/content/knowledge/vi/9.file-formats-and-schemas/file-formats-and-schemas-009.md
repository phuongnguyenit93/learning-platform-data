# Quản lý thay đổi tên trường, kiểu trường và miền giá trị

Đổi tên cột có thể làm truy vấn hỏng ngay. Giữ tên cột nhưng đổi đơn vị lại có thể làm truy vấn tiếp tục chạy với kết quả sai. Thêm một trạng thái mới cũng có thể được parser chấp nhận nhưng bị mã ứng dụng coi nhầm là thành công hoặc thất bại. Quản lý thay đổi cần nhìn cấu trúc và nghĩa của dữ liệu cùng nhau.

Trong Data Engineering, thay đổi đi qua nguồn, thông điệp, tệp, lớp tích hợp, kho dữ liệu hoặc lakehouse và sản phẩm tiêu thụ. Spark, các engine được dbt sử dụng, schema registry, catalog, bộ điều phối, kiểm tra chất lượng và lineage chỉ bảo vệ được những điều chúng thực sự kiểm soát. DataOps giúp quản lý phiên bản, bằng chứng và triển khai theo một kế hoạch có thể kiểm chứng cho cả lô lẫn luồng thời gian thực.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt thay đổi tên, kiểu, miền giá trị và ngữ nghĩa.
- Phân tích tương thích theo từng reader, writer và dữ liệu lịch sử.
- Thiết kế giai đoạn chuyển tiếp không làm hai trường cùng nghĩa lệch nhau.
- Kiểm tra chuyển kiểu trước khi xảy ra tràn hoặc làm tròn ngoài chủ đích.
- Quản lý trạng thái, enum, null và giá trị chưa biết theo chính sách rõ ràng.
- Xây kế hoạch di chuyển, nạp bù, quan sát và kết thúc giao diện cũ.

## 2. Bốn loại thay đổi có liên hệ nhưng không đồng nghĩa

| Loại | Ví dụ | Rủi ro chính |
|---|---|---|
| Tên trường | `amount` thành `order_amount` | Mã đọc theo tên không tìm thấy trường, alias hoặc policy không còn khớp |
| Kiểu trường | `decimal(12,2)` thành `decimal(18,2)` | Một số reader/connector không hỗ trợ, kiểu biểu thức hoặc cast khác |
| Miền giá trị | `paid/canceled` thêm `refunded` | Consumer không có nhánh xử lý hoặc nhóm sai chỉ số |
| Ngữ nghĩa | `amount` đổi từ giá đặt hàng thành tiền thực thu | Cùng cấu trúc nhưng kết quả không còn cùng nghĩa |

Một thay đổi thực tế có thể gồm nhiều loại. Đổi tên `amount` thành `net_amount` không được coi là đổi tên thuần túy nếu đồng thời đổi thành phần từ trước giảm sang sau giảm.

Miền giá trị cũng gồm giới hạn số, đơn vị, định dạng mã, tập trạng thái, tính bắt buộc và quan hệ giữa trường. Một cột chuỗi giữ cùng kiểu nhưng từ không null thành có thể null là thay đổi hợp đồng đáng xem xét.

## 3. Mô tả hợp đồng trước và sau

Trước khi sửa mã, ghi cho mỗi trường:

```text
Tên và định danh logic
Nghĩa, đơn vị và phạm vi
Kiểu trao đổi và kiểu chuẩn hóa
Miền giá trị và điều kiện null
Vai trò trong khóa, join, lọc hoặc partition
Thời điểm hiệu lực của quy tắc
Reader/writer và dữ liệu lịch sử cần hỗ trợ
```

Một hồ sơ thay đổi nên chỉ rõ phần nào giữ nguyên. “Đổi tên, nghĩa và đơn vị không đổi” là một tuyên bố cần xác nhận; không tự suy từ tên mới gần giống tên cũ.

Nếu thiếu định nghĩa cũ, hãy khảo sát mã và dữ liệu, đồng thời làm rõ với chủ sở hữu. Không thiết kế mapping chỉ từ vài bản ghi mẫu rồi coi đó là sự thật toàn nguồn.

## 4. Thay đổi tên trường

### 4.1. Đổi tên vật lý khác đổi giao diện logic

Có thể đổi tên cột qua engine, thêm một view có tên mới, hoặc giữ một lớp adapter ánh xạ trường nguồn tới tên chuẩn. Mỗi cách có phạm vi khác nhau.

Một định dạng bảng hoặc ngôn ngữ schema có thể giữ định danh trường hoặc alias để hỗ trợ đổi tên trong những điều kiện cụ thể. Các reader/writer phải cùng hỗ trợ cơ chế đó. Chỉ sửa metadata hiển thị hoặc tên tệp không chứng minh dữ liệu cũ được ánh xạ đúng.

Không chuyển quy tắc alias của một định dạng sang định dạng khác một cách máy móc. Một registry báo tương thích cũng không bảo đảm những truy vấn SQL tham chiếu tên cũ đã được chuyển.

### 4.2. Chuyển tiếp bằng hai trường hoặc hai giao diện

Một kế hoạch có thể là:

1. Thêm giao diện tên mới có cùng nghĩa được xác nhận.
2. Trong giai đoạn chuyển tiếp, duy trì tên cũ cho consumer chưa đổi.
3. Kiểm tra giá trị giữa các biểu diễn theo quy tắc đã công bố.
4. Chuyển consumer và theo dõi việc sử dụng tên cũ.
5. Ngừng ghi/đọc giao diện cũ theo kế hoạch và retention phù hợp.

Không bắt buộc luôn tạo hai cột vật lý. Một view hoặc mapping có thể đủ và giảm nguy cơ hai cột lệch. Nếu hai writer độc lập cập nhật hai cột, cần nguồn tham chiếu và cơ chế đồng bộ rõ.

### 4.3. COALESCE không tự xử lý xung đột

```sql
COALESCE(new_amount, old_amount)
```

Biểu thức này chọn trường mới khi có giá trị, nhưng không báo nếu cả hai có mặt và khác nhau. Nó cũng có thể che producer mới không gửi trường bắt buộc nếu cứ lấy giá trị cũ thay thế.

Chọn trường theo phiên bản hợp đồng, kiểm tra tính bắt buộc tương ứng và so hai trường khi chúng cùng có mặt. Giá trị null có thể là một yêu cầu xóa hoặc trạng thái chưa biết, nên quy tắc fallback phải có chủ đích.

### 4.4. Đổi tên còn tác động tới quyền và tài liệu

Policy cột, masking, export, dashboard, kiểm tra, bảng mapping và mô hình ít chạy có thể tham chiếu tên cũ. Lineage giúp tìm phụ thuộc nhưng không tự sửa mọi tham chiếu trong ứng dụng ngoài hệ thống.

Nếu dùng tên mới cho cùng nội dung nhạy cảm, phân loại và quyền phải được giữ đúng. Đổi tên không được vô tình tạo một cột chưa được policy bao phủ.

## 5. Thay đổi kiểu trường

### 5.1. Mở rộng miền không bảo đảm mọi thành phần đọc được

`DECIMAL(12,2)` sang `DECIMAL(18,2)` tăng khả năng chứa phần nguyên trong thiết kế thông thường, nhưng cần xem engine, connector, định dạng tệp, schema registry và consumer có chấp nhận không.

Một chương trình đã đưa số vào kiểu nhỏ hơn hoặc biến số thành float có thể vẫn mất chính xác dù bảng đích rộng hơn. Đường chuyển kiểu phải được kiểm chứng ở mọi ranh giới liên quan.

### 5.2. Những câu hỏi theo nhóm chuyển đổi

| Chuyển đổi | Cần kiểm tra |
|---|---|
| Số nguyên sang kiểu nguyên rộng | Dấu, giới hạn, kiểu driver và phép tính downstream |
| Decimal tăng precision | Miền mới, định dạng vật lý, kiểu biểu thức và consumer |
| Decimal đổi scale | Làm tròn, giá trị cũ và tính lại chỉ số |
| Chuỗi sang số | Giá trị không hợp lệ, số 0 đầu, tràn và locale |
| Số sang chuỗi | Thứ tự sort, join, phép toán và định dạng ổn định |
| Timestamp đổi kiểu | Instant hay giờ địa phương, múi giờ, độ chính xác |
| Struct/mảng đổi cấu trúc | Trường vắng, phần tử null, cách mở mảng và grain |

“Rộng hơn” theo cách lưu không tự đồng nghĩa tương thích hai chiều. Writer mới có thể tạo giá trị mà reader cũ không chứa được, dù reader mới đọc dữ liệu cũ tốt.

### 5.3. Kiểm tra trước chuyển đổi có thể mất thông tin

Nếu không cho phép hơn hai chữ số phần lẻ, cần kiểm tra biểu diễn nguồn hoặc tính chất giá trị trước khi cast vào scale 2. Cast có thể làm tròn, trả null hoặc lỗi theo engine/cấu hình.

Một phép cast thành công không tự chứng minh chuyển đổi không mất dữ liệu. Cần kiểm tra miền và đối chiếu giá trị kỳ vọng, đặc biệt số sát giới hạn, âm, null và điểm làm tròn.

### 5.4. Kiểu đúng nhưng đơn vị sai

`duration` dạng integer đổi từ mili giây sang giây vẫn là integer. Amount đổi từ đơn vị nhỏ nhất sang đơn vị lớn nhất vẫn có thể là decimal. Các thay đổi đó cần hợp đồng và quy đổi riêng.

Không chọn một tên cột chung rồi để consumer đoán đơn vị bằng độ lớn. Nếu không thể giữ giao diện cũ bằng chuyển đổi đúng, cần giao diện hoặc phiên bản mới được công bố.

## 6. Thay đổi miền giá trị

### 6.1. Thêm trạng thái không phải chỉ thêm một chuỗi

Giả sử V1 cho phép `paid` và `canceled`. V2 thêm `refunded`. Parser string có thể đọc được cả ba, nhưng consumer sau đây xử lý sai:

```text
Nếu status = canceled: loại.
Ngược lại: tính như paid.
```

`refunded` rơi vào nhánh còn lại dù chưa có quy tắc được chấp nhận cho chỉ số. Cần xử lý tường minh những trạng thái đã định nghĩa và có hành vi cho giá trị chưa biết.

Không gán `refunded` thành `canceled` chỉ vì cả hai không phải paid. Chúng có thể biểu diễn những quá trình khác nhau và ảnh hưởng những chỉ số khác nhau.

### 6.2. Enum và chuỗi đều có đánh đổi

Enum có thể giúp phát hiện giá trị ngoài tập ở một số giao diện, nhưng mở tập có thể làm reader cũ không hỗ trợ. Chuỗi linh hoạt hơn về cấu trúc nhưng cần validator miền giá trị riêng.

Khả năng cụ thể phụ thuộc ngôn ngữ schema, engine và serializer. Không suy cứ dùng string thì thay đổi nào cũng tương thích, hoặc cứ dùng enum thì khỏi kiểm tra nghiệp vụ.

### 6.3. Unknown, other và không áp dụng

- **Unknown:** chưa biết hoặc chưa giải thích được giá trị.
- **Other:** có ý nghĩa đã được phân loại nhưng nằm ngoài những nhóm hiển thị riêng.
- **Không áp dụng:** thuộc tính không có nghĩa cho đối tượng đó.

Ba trạng thái không nên tự gộp thành một null nếu sản phẩm cần phân biệt. Một mã nguồn mới chưa được ánh xạ không tự là “other” hợp lệ.

Cần theo dõi giá trị chưa biết và quyết định chặn, cách ly hay công bố tạm theo tác động. Không tính tỷ lệ đạt chỉ trên phần còn lại rồi bỏ quên dữ liệu bị loại.

### 6.4. Mở hoặc thu hẹp miền số

Một lượng cho phép từ 0 đến 100 được mở tới 1.000 có thể làm quy tắc giao diện, biểu đồ hoặc kiểu downstream không còn phù hợp. Thu hẹp miền cần kiểm tra dữ liệu đang tồn tại và lịch sử.

Một `CHECK` mới có thể được áp theo cơ chế cụ thể của engine nhưng không tạo lại giá trị đúng cho dữ liệu cũ. Cần kế hoạch xử lý những bản ghi không còn đạt, không tự sửa hoặc bỏ chúng mà không giữ dấu vết.

## 7. Ví dụ xuyên suốt: đổi tên amount và thêm trạng thái

### 7.1. Hợp đồng trước và sau

Một nguồn đơn hàng dùng amount ở một đơn vị giả định đã được thống nhất. Bài không tự gán loại tiền. Grain là một sự kiện trạng thái đơn có định danh riêng; ví dụ này chỉ xét chuẩn hóa từng sự kiện, chưa hợp nhất trạng thái đơn hiện tại.

| Nội dung | V1 | V2 |
|---|---|---|
| Mã hợp đồng | `orders.v1` | `orders.v2` |
| Mã đơn | Chuỗi, giữ số 0 đầu | Không đổi |
| Tên amount chuẩn | `amount` | `order_amount` |
| Miền số chuẩn hóa | Decimal(12,2) | Decimal(18,2) |
| Nghĩa và đơn vị amount | Giá trị đặt hàng theo hợp đồng | Không đổi trong ví dụ |
| Trạng thái | `paid`, `canceled` | Thêm `refunded` ở nguồn |

Trong giai đoạn chuyển tiếp, V2 có thể gửi cả tên cũ và mới để đối chiếu, nhưng tên mới là bắt buộc theo hợp đồng V2 của bài. V1 vẫn đọc từ tên cũ. Nếu hai tên cùng xuất hiện, phải cùng giá trị.

Nền tảng đã triển khai validator cho cấu trúc V2 nhưng chủ sở hữu chỉ số chưa chấp nhận quy tắc xử lý `refunded`. Vì vậy giá trị đó được giữ có dấu vết, chưa tự đưa vào sản phẩm nghiệp vụ hiện tại.

### 7.2. Fixture chuyển tiếp

Các giá trị amount dưới đây là biểu diễn chuỗi ở ranh giới tiếp nhận để kiểm tra trước cast. Dấu gạch ngang nghĩa trường vắng trong thông điệp, không phải chuỗi `-`.

| Event | Hợp đồng | Mã đơn | `amount` cũ | `order_amount` mới | Status |
|---|---|---|---|---|---|
| E1 | V2 | 0017 | `100.00` | `100.00` | paid |
| E2 | V1 | 0018 | `200.00` | — | canceled |
| E3 | V2 | 0019 | `100.00` | `1.00` | paid |
| E4 | V2 | 0020 | — | `10.005` | paid |
| E5 | V2 | 0021 | — | `50.00` | refunded |

Đây là năm sự kiện độc lập, không phải năm phiên bản cần chọn một dòng cuối. Không tự lấy tổng mọi amount để gọi là doanh thu hoặc tổng đơn hoạt động.

### 7.3. Kết quả xử lý mong đợi

| Event | Kết quả |
|---|---|
| E1 | Đạt chuyển đổi; amount chuẩn 100,00; hai tên cùng giá trị |
| E2 | Đạt nhánh V1; amount chuẩn 200,00; không bắt V1 gửi tên V2 |
| E3 | Xung đột alias; không tự chọn 1,00 hoặc 100,00 |
| E4 | Vượt scale được chấp nhận; không tự làm tròn thành 10,01 |
| E5 | Cấu trúc/amount đọc được nhưng trạng thái chưa được quy tắc nghiệp vụ chấp nhận |

Phần E5 cần một trạng thái lỗi hoặc chờ xử lý khác với byte không parse được. Nó có thể là thay đổi nguồn hợp lệ nhưng sản phẩm downstream chưa sẵn sàng.

Nếu chỉ đếm bản đạt chuẩn hóa nghiệp vụ hiện tại, E1/E2 là hai sự kiện đạt. Điều đó chưa chứng minh đủ dữ liệu cho báo cáo; E3/E4/E5 vẫn thuộc phạm vi ảnh hưởng cần được thể hiện theo chính sách công bố.

## 8. Kiểm tra chuyển tiếp bằng SQL

### 8.1. Kiểm tra amount trước cast

Ví dụ dùng PostgreSQL. Giả sử bảng tiếp nhận giữ chuỗi nguồn trong `old_amount_text`, `new_amount_text`; cấu trúc wire, tính hiện diện và phiên bản đã được kiểm tra riêng.

```sql
WITH checked AS (
    SELECT
        event_id,
        contract_version,
        old_amount_text,
        new_amount_text,
        old_amount_text ~ '^[0-9]{1,16}(\.[0-9]{1,2})?$'
            AS old_shape_valid,
        new_amount_text ~ '^[0-9]{1,16}(\.[0-9]{1,2})?$'
            AS new_shape_valid
    FROM incoming_orders
),
converted AS (
    SELECT
        *,
        CASE WHEN old_shape_valid
            THEN old_amount_text::decimal(18,2)
        END AS old_amount,
        CASE WHEN new_shape_valid
            THEN new_amount_text::decimal(18,2)
        END AS new_amount
    FROM checked
)
SELECT
    event_id,
    CASE
        WHEN contract_version = 'orders.v1' THEN old_amount
        WHEN contract_version = 'orders.v2' THEN new_amount
        ELSE NULL
    END AS candidate_order_amount,
    old_amount,
    new_amount
FROM converted;
```

Biểu thức trên chỉ minh họa kiểm tra hình thức và chuyển sang kiểu chuẩn chung. Nó **chưa là validator hoàn chỉnh**: V1 còn phải được kiểm tra miền Decimal(12,2), trường bắt buộc, phiên bản hợp lệ, trạng thái, null, wire type và xung đột alias. Mã ví dụ cố ý không gọi cột kết quả là dữ liệu đã được phê duyệt.

Một regular expression quy định biểu diễn cụ thể: không âm, không dấu phân tách nghìn và không dạng số mũ trong bài. Nếu nguồn cho phép biểu diễn khác, phải thay hợp đồng có kiểm chứng; không áp quy tắc này như quy tắc số chung.

### 8.2. Phát hiện hai biểu diễn lệch nhau

Sau khi từng trường có mặt đã parse và đạt miền tương ứng, có thể so bằng kiểu chính xác:

```sql
SELECT event_id
FROM normalized_transition
WHERE old_field_present
  AND new_field_present
  AND old_amount IS DISTINCT FROM new_amount;
```

`IS DISTINCT FROM` là phép so có xử lý null rõ trong PostgreSQL. Các cờ hiện diện phải được giữ hoặc xác định từ cấu trúc nguồn, không suy sau khi parser đã biến cả thiếu trường lẫn lỗi parse thành null.

Nếu null được phép, cần chính sách alias có cùng nghĩa null hay không. Trong hợp đồng amount bắt buộc của ví dụ, null là một lỗi riêng phải được phát hiện trước khi công bố.

### 8.3. Không chỉ dựa vào tổng

E3 có chênh 99 đơn vị giữa hai biểu diễn, nhưng ngay cả khi một dòng khác bù đúng 99 thì mapping vẫn sai. So theo khóa sự kiện và giá trị, không chỉ tổng toàn lô.

Cũng cần kiểm tra một sự kiện chỉ xuất hiện một lần theo grain đầu ra. Nạp song song hai nhánh V1/V2 mà không có định danh ổn định có thể ghi cùng sự kiện hai lần dù cả hai đều parse đúng.

## 9. Kế hoạch mở rộng–chuyển đổi–thu gọn

### Giai đoạn 1: Chuẩn bị hợp đồng và phụ thuộc

Nêu nghĩa giữ nguyên, tên mới, kiểu, miền, cách xử lý lịch sử và phạm vi trạng thái. Tìm reader/writer, BI, export, job nạp bù, policy và kiểm tra liên quan.

Đối với thay đổi phá vỡ, có thể cần bảng/view hoặc kênh phiên bản riêng. Không bắt mọi consumer đổi cùng một thời điểm nếu hệ thống không có cơ chế đó.

### Giai đoạn 2: Mở rộng giao diện tương thích

Đưa adapter, schema hoặc view mới vào môi trường phù hợp. Hỗ trợ nhánh V1 còn cần thiết và nhánh V2 theo hợp đồng. Thử các tổ hợp reader–writer cũ/mới thực sự sẽ cùng tồn tại.

Việc thêm trường có default có thể giúp giải mã trong một số ngôn ngữ schema nhưng không tự lấp dữ liệu lịch sử có nghĩa. Cần phân biệt giải mã với chất lượng và đủ dữ liệu.

### Giai đoạn 3: Chuyển writer và dữ liệu

Triển khai writer mới, kiểm tra hai trường nếu dual-write và theo dõi lỗi. Nếu cần backfill, xác định nguồn, phạm vi, logic và cơ chế ghi idempotent.

Không viết lại toàn bộ lịch sử chỉ vì tên cột đổi nếu một mapping hoặc view được hỗ trợ đã đáp ứng yêu cầu. Nếu phải viết lại kiểu/biểu diễn, tính chi phí, đồng thời và khả năng phục hồi.

### Giai đoạn 4: Chuyển consumer

Đổi truy vấn, mapping, API và policy liên quan. Xác nhận consumer đang đọc đúng giao diện, không chỉ mã đã merge vào kho mã nguồn.

Một job tháng hoặc quý có thể chưa được quan sát trong vài ngày. Dùng kiểm thử chủ động và danh sách sở hữu để đánh giá thay vì kết luận “không ai dùng” chỉ vì log ngắn không có truy cập.

### Giai đoạn 5: Kết thúc tên hoặc kiểu cũ

Xác định điều kiện ngừng, giữ schema cần replay và thời hạn bảo đảm. Thu hồi đường ghi cũ theo kế hoạch, cập nhật tài liệu và kiểm tra không còn hai nguồn nghĩa cạnh tranh.

Ngừng giao diện hiện tại không tự xóa dữ liệu trong snapshot lịch sử hoặc bản xuất. Nếu có yêu cầu vòng đời, xử lý theo chính sách và cơ chế thực tế của các lớp liên quan.

## 10. Dữ liệu lịch sử và sửa hồi tố

### 10.1. Đổi tên thuần túy

Nếu nghĩa và giá trị giữ nguyên, dữ liệu cũ có thể được cung cấp qua mapping tương thích. Cần metadata để biết trường nguồn nào đã tạo ra cột chuẩn.

Không đổi timestamp tiếp nhận gốc thành thời gian migration. Có thể thêm `migrated_at`, nhưng giữ các mốc gốc cần thiết cho truy vết và tái hiện.

### 10.2. Đổi quy tắc nghiệp vụ

Nếu đổi cách tính amount hoặc ánh xạ status, phải quyết định có restate lịch sử không, áp từ kỳ nào và giữ bản công bố cũ ra sao. SCD, bảng lịch sử hoặc snapshot cần được chọn theo câu hỏi sử dụng.

Một trạng thái mới xuất hiện ngày hôm nay có thể có hiệu lực cho giao dịch tháng trước. Chỉ làm mới ngày nhận sẽ không tự sửa tổng hợp của kỳ cũ.

### 10.3. Lịch sử schema không tạo lại lịch sử giá trị

Giữ mọi schema giúp đọc cấu trúc cũ, nhưng không khôi phục các giá trị đã bị ghi đè hoặc đã mất chính xác. Cần đầu vào hoặc snapshot phù hợp trong thời hạn được phép lưu.

Nếu cột cũ đã đi qua float và mất chữ số, chuyển đích thành decimal rộng hơn không sửa được phần mất. Phải dùng nguồn còn chính xác hoặc công bố giới hạn và phương án xử lý.

## 11. Quản lý miền giá trị qua bảng mapping

Một bảng ánh xạ trạng thái có thể giữ mã nguồn, phiên bản/hiệu lực, trạng thái chuẩn, cách xử lý và chủ sở hữu. Cần khóa cùng khoảng hiệu lực để mỗi bản ghi nguồn khớp đúng một quy tắc theo chính sách.

Không để mapping nhiều dòng cùng hiệu lực làm nhân sự kiện. Nếu `refunded` chưa có quy tắc, nên có trạng thái chưa được chấp nhận và chủ sở hữu làm rõ, thay vì mặc định thành paid hoặc canceled.

Có thể phân biệt:

```text
Nguồn đã công bố giá trị mới
→ schema/wire có đọc được không?
→ lớp tích hợp có giữ được nghĩa không?
→ quy tắc sản phẩm đã chấp nhận chưa?
→ dữ liệu được công bố với trạng thái gì?
```

Bảng mapping là dữ liệu tham chiếu có phiên bản và cần được kiểm tra. Sửa một dòng mapping có thể làm thay đổi nhiều kết quả lịch sử, nên phải đánh giá phạm vi downstream và cách giữ bằng chứng.

## 12. Kiểm chứng trước khi triển khai

| Phạm vi | Trường hợp thử |
|---|---|
| Tên và alias | Chỉ tên cũ, chỉ tên mới, cả hai giống/khác, cả hai vắng |
| Kiểu | Biên miền, số lớn, phần lẻ vượt scale, âm/null theo hợp đồng |
| Miền | Giá trị cũ, mới, chưa biết, sai chính tả và không áp dụng |
| Thời gian | Múi giờ, đơn vị epoch, phần giây và kỳ lịch sử |
| Reader/writer | Phiên bản cũ/mới cùng tồn tại theo kế hoạch |
| Quyền | Tên mới và bảng/view mới vẫn áp đúng chính sách |
| Lịch sử | Đọc dữ liệu cũ và replay với writer schema đúng |
| Đồng thời/retry | Không nhân dữ liệu, không ghi lùi hoặc mất thay đổi |
| Công bố | Đầu ra và downstream nhận cùng phiên bản được chấp nhận |

Fixture nên có giá trị kỳ vọng độc lập. Một validator chỉ lặp lại cùng logic cast của producer có thể cùng bỏ qua một lỗi.

Đối chiếu round-trip qua đúng định dạng, connector và engine. Một phép cast đúng trong phiên SQL không chứng minh API hoặc công cụ BI giữ đúng giá trị sau chuyển đổi.

## 13. Vận hành và DataOps

Giữ phiên bản hợp đồng, schema, mapping, mã, policy và tham số. Registry hỗ trợ kiểm tra cấu trúc thông điệp; catalog quản lý giao diện bảng và quyền; hai lớp cần liên kết chứ không tự đồng bộ hoàn toàn.

Các mô hình dbt có thể phụ thuộc tên và kiểu ở nhiều cấp. Job Spark có thể có schema cố định, UDF, kiểu nội bộ hoặc writer riêng. Cần đánh giá những đường này cùng job nạp bù và export, không chỉ các dashboard thường dùng.

Metric hữu ích gồm tỷ lệ giao diện cũ/mới, trường bắt buộc bị thiếu, alias lệch, cast lỗi, miền lạ, bản ghi cách ly và độ mới sản phẩm. Mỗi tín hiệu cần có chủ sở hữu và cách hành động.

Lineage giúp tìm đầu ra bị ảnh hưởng; metadata về phiên bản đầu vào và lần công bố giúp đối chiếu chính xác. Khi rollback, nhớ rằng những thông điệp hoặc tệp V2 đã ghi vẫn tồn tại. Quay lại mã cũ không tự làm chúng biến thành dữ liệu V1.

## 14. Bài tập quản lý thay đổi

### 14.1. Đề bài

Dùng E1–E5 và hợp đồng ở phần 7. Các câu hỏi:

1. Phân loại ba thay đổi: tên amount, decimal rộng hơn và trạng thái refunded.
2. Liệt kê sự kiện đạt chuẩn hóa nghiệp vụ hiện tại và lý do của những sự kiện còn lại.
3. Nếu dùng `COALESCE(new_amount, old_amount)`, lỗi E3 có tự bị phát hiện không?
4. Cast E4 về decimal scale 2 trước kiểm tra có thể che điều gì?
5. Vì sao E5 không nên được gán canceled chỉ để query hiện tại tiếp tục chạy?
6. Nêu kế hoạch chuyển consumer cũ và điều kiện ngừng tên `amount`.
7. Liệt kê ít nhất bốn phép thử và ba metadata cần lưu cho replay/đối chiếu.

### 14.2. Phần tự đối chiếu

Tên amount sang order_amount là đổi tên với tuyên bố nghĩa không đổi trong ví dụ; decimal(12,2) sang decimal(18,2) là thay đổi kiểu/miền số; thêm refunded là mở miền trạng thái và đòi hỏi xử lý nghiệp vụ mới. Không coi cả ba là một thao tác rename.

E1 đạt với 100,00; E2 đạt nhánh V1 với 200,00. E3 xung đột hai tên; E4 có ba chữ số phần lẻ không được hợp đồng chấp nhận; E5 có amount đọc được nhưng trạng thái mới chưa được sản phẩm chấp nhận. Không lấy tổng hai sự kiện đạt để tuyên bố đầy đủ toàn bộ nguồn.

`COALESCE` có thể chọn 1,00 của E3 và bỏ qua 100,00, nên không thay kiểm tra alias. Cast E4 có thể làm tròn hoặc xử lý lỗi tùy cấu hình; nếu đã bỏ chuỗi nguồn, dấu hiệu vượt scale có thể mất. Cần kiểm tra trước chuyển đổi có thể mất thông tin.

Refunded và canceled chưa được xác nhận tương đương. Gộp chúng có thể làm sai chỉ số, đối soát và lịch sử. Giữ trạng thái cùng provenance để làm rõ và xử lý lại theo chính sách, thay vì tự đổi nghĩa.

Kế hoạch chuyển gồm giao diện tương thích, thử reader/writer, kiểm tra/quan sát dual-write nếu dùng, chuyển consumer, xác nhận đường ít chạy/replay và kết thúc giao diện cũ có điều kiện. Cần giữ schema cần thiết cho lịch sử trong phạm vi bảo đảm, không xóa chỉ vì producer mới đã hoạt động.

Phép thử có thể là alias giống/khác, thiếu trường theo từng phiên bản, decimal biên/phần lẻ, status mới, quyền cột mới, retry và replay dữ liệu cũ. Metadata gồm định danh sự kiện/nguồn, phiên bản hợp đồng/schema, tham chiếu raw/snapshot, phiên bản mapping/logic, mốc chốt và kết quả kiểm tra/công bố.

## 15. Câu hỏi tự kiểm tra

- Đổi tên không đổi nghĩa có thể vẫn phá những phụ thuộc nào ngoài SQL?
- Vì sao mở rộng kiểu không tự bảo đảm reader cũ đọc được mọi dữ liệu mới?
- Khi nào trường vắng và null phải được giữ khác nhau trong giai đoạn chuyển tiếp?
- Một giá trị trạng thái mới hợp lệ ở nguồn có thể chưa hợp lệ cho sản phẩm downstream như thế nào?
- Nếu hai alias đều tồn tại, cần quy tắc nào để tránh chúng trở thành hai nguồn sự thật?
- Khi kết thúc giao diện cũ, những dữ liệu và consumer lịch sử nào vẫn cần được hỗ trợ?

Quản lý thay đổi cần bảo toàn cả tên gọi, giá trị và nghĩa theo một hợp đồng có phiên bản. Khi kiểm tra rõ từng loại thay đổi, hỗ trợ chuyển tiếp có thời hạn và giữ bằng chứng đầu vào/công bố, Data Engineer có thể phát triển schema mà không làm consumer hoặc số liệu đổi âm thầm ngoài chủ đích.