# Điều tra sự cố độ tươi hoặc sai lệch số liệu từ nguồn đến báo cáo

## 1. Mục tiêu của bài thực hành tổng hợp

Trong kỹ thuật dữ liệu, một bảng điều khiển có thể vừa **cũ** vừa **sai**. Làm cho tác vụ chạy lại không chứng minh rằng số liệu đã đúng; sửa được phép tính cũng không chứng minh rằng dữ liệu mới đã tới người dùng.

Bài capstone này nối các kỹ năng của DATA_ENGINEERING: thiết kế kho dữ liệu và lakehouse, thu thập dữ liệu, xử lý theo lô hoặc thời gian thực, điều phối, kiểm tra chất lượng, theo dõi nguồn gốc và vận hành bằng tư duy DataOps. Bạn sẽ đi từ triệu chứng trên báo cáo về nguồn, khoanh vùng bằng bằng chứng, đề xuất khôi phục có kiểm soát và thiết kế biện pháp ngăn tái diễn.

Sau bài học, bạn cần có khả năng:

- Phân biệt độ tươi dữ liệu, độ trễ xử lý, tính đầy đủ và tính đúng đắn.
- Chốt định nghĩa chỉ số, cửa sổ thời gian và mốc dữ liệu trước khi đối soát.
- Tìm ranh giới đầu tiên bị chậm hoặc phát sinh sai lệch qua từng tầng.
- Nhận diện lỗi CDC, bản ghi đến muộn, nhân bản do phép nối và bộ nhớ đệm BI.
- Lập kế hoạch phát lại, backfill và chuyển phiên bản mà không phá khả năng phục hồi.
- Viết báo cáo sự cố có kết luận kiểm chứng được, thay vì chỉ nêu tên một tác vụ lỗi.

Toàn bộ doanh nghiệp, dữ liệu, log và thời điểm dưới đây là **tình huống mô phỏng do bài học đặt ra**. Không cần tài khoản dịch vụ hay thao tác trên hạ tầng thật.

## 2. Hệ thống và hợp đồng dữ liệu cần điều tra

### 2.1. Luồng dữ liệu

Một cửa hàng trực tuyến dùng luồng sau:

~~~text
Cơ sở dữ liệu giao dịch
    │  CDC: khóa đơn hàng, phiên bản, sự kiện, vị trí nguồn
    ▼
Bronze trên lakehouse: lưu sự kiện gốc và metadata thu thập
    │  Spark: kiểm tra lược đồ, hợp nhất thay đổi, xử lý xóa
    ▼
Silver: trạng thái đơn hàng chuẩn hóa, một dòng mỗi order_id
    │  dbt: mô hình tài chính, kiểm tra khóa và phép tính
    ▼
Kho dữ liệu / mart doanh thu
    │  semantic model, extract hoặc cache
    ▼
Báo cáo BI mà bộ phận kinh doanh thực sự nhìn thấy
~~~

Bộ điều phối nối các bước, nhưng trạng thái của bộ điều phối không thay thế bằng chứng về dữ liệu đã công bố. Một lần chạy có thể đã được kích hoạt, đã tạo tệp tạm, hoặc đã thành công ở bước tính toán mà chưa chuyển phiên bản cho BI.

Trong hệ thống thực tế, Bronze và Silver có thể là các bảng lakehouse, còn mart nằm trong kho dữ liệu riêng. Khi đó cần giữ cả phiên bản bảng lakehouse lẫn mã lần tải vào kho. Không giả định có một giao dịch nguyên tử bao trùm mọi hệ thống.

### 2.2. Định nghĩa chỉ số

Trước khi kiểm tra SQL, nhóm kinh doanh và nhóm tài chính thống nhất:

| Thuộc tính | Quy ước của tình huống |
|---|---|
| Phạm vi | Một cửa hàng; order_id duy nhất trong phạm vi này |
| Ngày báo cáo D | Ngày 14/06/2026 theo Asia/Ho_Chi_Minh |
| Đối tượng | Các đơn đã thanh toán trong D, trạng thái thanh toán hợp lệ tại mốc đối soát |
| Grain chuẩn | Một dòng cho mỗi order_id |
| Tiền tệ | VND; các số tiền trong bài là số nguyên VND |
| Doanh thu thuần | Tổng tiền hàng trước giảm giá trừ giảm giá trừ hoàn tiền |
| Phí và thuế | Không nằm trong ba đại lượng trên |
| Hoàn tiền | Tổng hoàn tiền của nhóm đơn đó tính đến mốc đối soát |
| Mốc đối soát C | 15/06/2026 01:20:00 UTC |
| Mục tiêu độ tươi | Ít nhất 99% thay đổi hợp lệ tới được BI trong vòng 20 phút, đo trong cửa sổ 24 giờ |

Đây là chỉ số **doanh thu của nhóm đơn thanh toán trong ngày D, xét tại C**, không phải chỉ số dòng tiền ghi sổ trong D. Một khoản hoàn tiền phát sinh sau D nhưng trước C làm thay đổi giá trị của nhóm đơn D. Nếu phòng tài chính dùng ngày hạch toán hoàn tiền, cần một phép đối soát khác, không tự sửa SQL để làm hai chỉ số khác nhau trông bằng nhau.

Mốc C chỉ có ý nghĩa khi đi kèm snapshot nguồn và bộ vị trí CDC nhất quán. Với nhiều partition, bộ vị trí là một ánh xạ partition → offset, không phải một số offset toàn cục. Nếu đơn hàng, thanh toán và hoàn tiền ở nhiều bảng, phải lấy snapshot phối hợp hoặc một cơ chế cắt nhất quán tương đương.

Ngày D được ánh xạ thành khoảng nửa mở theo UTC:

~~~text
[2026-06-13 17:00:00 UTC, 2026-06-14 17:00:00 UTC)
~~~

Cận đầu được tính, cận cuối không được tính. Cách này tránh đếm hai lần bản ghi ở ranh giới hai ngày và không phụ thuộc độ chính xác phần thập phân của timestamp.

## 3. Hồ sơ sự cố mô phỏng

### 3.1. Triệu chứng tại thời điểm phát hiện

Lúc 15/06/2026 01:10 UTC, người dùng báo rằng doanh thu không cập nhật dù nguồn vẫn có giao dịch. Một người khác cho rằng tổng doanh thu trên BI khác số tài chính.

Đừng coi hai lời báo này là cùng một nguyên nhân. Cũng chưa thể gọi chênh lệch với tài chính là lỗi nếu hai bên chưa cùng định nghĩa chỉ số và mốc dữ liệu.

Các bằng chứng vận hành đã được lưu như sau:

| Tầng | Bằng chứng tại 01:10 UTC |
|---|---|
| Nguồn | Có thay đổi mới đến 01:09 UTC |
| Bronze | Các vị trí CDC theo partition đã được xác nhận đầy đủ đến mốc cắt 01:08 UTC |
| Silver | Phiên bản công bố gần nhất chứa thay đổi nguồn đến 00:05 UTC |
| Mart | Lần công bố gold-0012 hoàn tất lúc 00:12 UTC, đọc đúng phiên bản Silver có mốc cắt 00:05 UTC |
| BI | Lần refresh thành công gần nhất lúc 00:15 UTC, đang đọc gold-0012 |
| Bộ điều phối | Các lần chạy Silver từ 00:15 UTC trở đi thất bại; lần gần nhất là silver-0100 |
| Cảnh báo cũ | Chỉ kiểm tra lần ghi Bronze và lần refresh BI, không kiểm tra tiến độ dữ liệu đã công bố |

“Mốc cắt đầy đủ” ở bảng này là kết luận từ snapshot/vị trí nguồn và kiểm tra tính liên tục, không phải suy ra bằng hàm MAX trên timestamp.

Thông tin bổ sung:

- Silver công bố thành công lần cuối lúc 00:05 UTC.
- Một thay đổi hợp đồng ở nguồn bắt đầu lúc 00:06 UTC.
- Lần chạy Silver đầu tiên thất bại lúc 00:15 UTC.
- Sự cố được nhận biết lúc 01:10 UTC.
- Chưa có thời điểm khôi phục được xác nhận trong hồ sơ ban đầu.

Log lỗi đã lược bỏ mọi dữ liệu cá nhân:

~~~text
run_id=silver-0100
stage=normalize_order_amount
field=discount_amount
raw_value="15,000"
expected=integer_vnd_without_group_separator
result=FAILED_BEFORE_PUBLISH
published_snapshot_unchanged=true
~~~

Bản ghi trước thay đổi dùng giá trị số 15000; bản ghi sau thay đổi dùng chuỗi hiển thị "15,000". Hợp đồng cũ không cho phép dấu phân nhóm, và bộ xử lý đã dừng trước khi công bố. Bronze vẫn giữ nguyên payload gốc.

Đây là bằng chứng về một điểm gãy lược đồ. Nó chưa chứng minh mọi bản ghi dạng chuỗi đều có thể chuyển đổi an toàn, cũng chưa giải thích được toàn bộ chênh lệch doanh thu.

### 3.2. Bộ số liệu đối soát tại cùng mốc C

Nhóm điều tra tạo một môi trường khôi phục biệt lập, khắc phục bước chuẩn hóa và tái dựng dữ liệu đến đúng C. Kết quả mart dưới đây được đo trên bản dựng kiểm soát đó, chưa phải bằng chứng đã chuyển BI sản xuất sang phiên bản đúng.

Hai phía đều dùng cùng ngày D, cùng tập trạng thái, cùng VND và cùng snapshot nguồn:

| Chỉ tiêu | Tham chiếu nguồn tại C | Mart kiểm soát tại C trước khi sửa phép nối |
|---|---:|---:|
| Số order_id phân biệt | 1.000 | 1.000 |
| Số dòng mức đơn hàng | 1.000 | 1.050 |
| Tổng tiền hàng trước giảm giá | 600.000.000 | 630.000.000 |
| Tổng giảm giá | 40.000.000 | 42.000.000 |
| Tổng hoàn tiền | 10.000.000 | 10.500.000 |
| Doanh thu thuần | 550.000.000 | 577.500.000 |

Bảng nhãn marketing có quan hệ nhiều nhãn cho một đơn:

- 950 đơn có đúng một nhãn.
- 50 đơn có đúng hai nhãn.
- Không có đơn không có nhãn trong bộ dữ liệu này.
- 50 đơn có hai nhãn mang tổng tiền hàng 30.000.000 VND, giảm giá 2.000.000 VND và hoàn tiền 500.000 VND.
- Chỉ số tổng doanh thu đang điều tra không yêu cầu lọc hay phân bổ theo nhãn.

Mô hình mart đã nối trực tiếp các đơn hàng với bảng nhãn trước khi tổng hợp. Bộ dữ kiện này đủ để bạn định lượng sai lệch mà không cần truy cập nguồn bên ngoài.

## 4. Phân biệt đúng các loại độ trễ và sai lệch

### 4.1. “Refresh thành công” không có nghĩa là dữ liệu mới

Các thời điểm cần theo dõi gồm:

- **Thời gian nghiệp vụ:** lúc đơn được thanh toán, dùng để chọn ngày báo cáo.
- **Thời gian thay đổi được commit ở nguồn:** dùng để tính độ trễ của cập nhật.
- **Thời gian thu thập:** lúc sự kiện vào Bronze.
- **Thời gian xử lý:** lúc tác vụ đọc hoặc biến đổi sự kiện.
- **Thời gian công bố:** lúc phiên bản mới trở thành phiên bản phục vụ truy vấn.
- **Thời gian BI nhìn thấy:** lúc dữ liệu có thể được người dùng quan sát sau refresh/cache.

Độ trễ đầu-cuối của một thay đổi hợp lệ là thời gian BI nhìn thấy thay đổi đó trừ thời gian commit tại nguồn. Một tác vụ chạy lại hôm nay trên dữ liệu hôm qua vẫn có thời gian chạy rất mới.

Tại 01:10 UTC:

- Mốc cắt công bố của Silver/Mart/BI đang cách thời điểm quan sát 65 phút.
- Lần refresh BI gần nhất cách thời điểm quan sát 55 phút.
- Bronze có tiến độ đến 01:08 UTC, cách thời điểm quan sát 2 phút.

Các số này giúp khoanh vùng. Chúng không có nghĩa là mọi bản ghi đều trễ đúng 65 phút. Dữ liệu có nhiều partition, khóa và lịch xử lý khác nhau; phải đo trên thay đổi cụ thể hoặc heartbeat có đường đi đại diện.

### 4.2. Không dùng MAX(event_time) để kết luận đầy đủ

Một partition vẫn có thể bị kẹt dù partition khác chứa sự kiện rất mới. Một bản ghi có đồng hồ lệch về tương lai còn có thể làm MAX trông tốt hơn thực tế.

Cần kết hợp:

1. Tiến độ CDC và backlog theo từng partition hoặc shard.
2. Snapshot nguồn và các vị trí đã xử lý liên tục.
3. Heartbeat đi qua cùng đường xử lý quan trọng với dữ liệu nghiệp vụ.
4. Độ trễ của thay đổi hợp lệ đã nhìn thấy và tuổi của thay đổi còn chờ.
5. Đối soát số lượng, khóa và tổng số tiền trên cùng lát dữ liệu.

Watermark trong xử lý thời gian sự kiện thường phục vụ chính sách xử lý dữ liệu đến muộn. Nó không tự chứng minh rằng mọi thay đổi nguồn đã tới kho dữ liệu. Heartbeat cũng không đủ nếu đi theo luồng tắt, bỏ qua parser hoặc mô hình đang lỗi.

### 4.3. Độ tươi, đầy đủ, duy nhất và đúng nghĩa là các câu hỏi khác nhau

| Câu hỏi | Kiểm tra minh họa |
|---|---|
| Có mới không? | Thay đổi nguồn gần đây đã nhìn thấy ở BI chưa? |
| Có đủ không? | Có partition, offset hoặc khóa nào bị thiếu không? |
| Có bị trùng không? | Một order_id có nhiều hơn một dòng ở fact không? |
| Có đúng giá trị không? | Số tiền từng đơn có khớp snapshot tham chiếu không? |
| Có đúng nghĩa không? | Ngày thanh toán, ngày hoàn tiền và quy tắc trạng thái có thống nhất không? |

Một bảng đủ 1.000 khóa nhưng có 1.050 dòng không vượt qua kiểm tra grain. COUNT(DISTINCT order_id) đúng không làm SUM(doanh_thu) tự đúng.

## 5. Quy trình điều tra từ báo cáo ngược về nguồn

### Bước 1: Chốt phạm vi và tác động

Ghi lại:

- Báo cáo, chỉ số và khoảng ngày bị ảnh hưởng.
- Nhóm người dùng và quyết định có thể bị ảnh hưởng.
- Thời điểm quan sát, bộ lọc, múi giờ và mã phiên bản đang phục vụ.
- Triệu chứng là cũ, sai hay cả hai.
- Chính sách tạm thời: gắn nhãn dữ liệu cũ, giữ phiên bản tốt cuối cùng hoặc tạm dừng công bố.

Không tắt thu thập Bronze chỉ vì mart sai. Nếu nguồn có giới hạn giữ log, việc dừng thu thập có thể biến lỗi xử lý thành mất khả năng phát lại. Tạm dừng công bố và tạm dừng thu thập là hai quyết định khác nhau.

### Bước 2: Bảo toàn bằng chứng

Lưu manifest điều tra gồm snapshot, run_id, phiên bản mã, cấu hình liên quan, mốc dữ liệu, truy vấn đối soát và kết quả. Giữ log lỗi ở mức đủ chẩn đoán, che thông tin cá nhân và không chép token hay chuỗi kết nối vào báo cáo.

Ưu tiên môi trường điều tra chỉ đọc và bản dựng biệt lập. Không xóa checkpoint, sửa trực tiếp payload Bronze hoặc ghi đè bảng phục vụ để “thử xem có hết không”. Những hành động đó có thể làm mất dấu nguyên nhân và phá ngữ nghĩa xử lý lại.

### Bước 3: Xác minh lớp BI trước khi suy luận về pipeline

Kiểm tra:

- BI đang dùng kết nối, môi trường và mart nào?
- Truy vấn có bộ lọc ngầm, quyền truy cập theo hàng hay chuyển đổi múi giờ không?
- Báo cáo dùng truy vấn trực tiếp hay bản extract?
- Cache có khóa theo ngày, người dùng hoặc mô hình không?
- Lần refresh đã đọc đúng phiên bản nào, có hoàn tất chuyển bản hay chỉ gửi yêu cầu?

Chạy truy vấn tương đương trực tiếp trên đúng mart. Nếu mart đã đúng nhưng BI vẫn cũ, tập trung vào cache, extract, semantic model hoặc cấu hình kết nối. Nếu cả hai cùng sai, tiếp tục ngược về mô hình dữ liệu.

### Bước 4: Tìm ranh giới đầu tiên sai hoặc chậm

Lập bảng theo từng cạnh của lineage:

| Cạnh | Bằng chứng cần có | Câu hỏi |
|---|---|---|
| Nguồn → Bronze | Snapshot, vị trí CDC, backlog, lỗi kết nối | Thu thập đã theo kịp chưa? |
| Bronze → Silver | Phiên bản đầu vào, checkpoint, lỗi parser, trạng thái công bố | Sự kiện có được chuẩn hóa và hợp nhất không? |
| Silver → Mart | Grain, phép nối, lọc, lịch tăng dần, kiểm tra chất lượng | Biến đổi có đổi số dòng hoặc giá trị ngoài dự kiến không? |
| Mart → BI | Mã bản dựng, truy vấn, refresh, cache | Người dùng đang nhìn đúng phiên bản chưa? |

Trong tình huống này, Bronze tiến đến 01:08 nhưng Silver chỉ đến 00:05. Đây là ranh giới đầu tiên bị chậm đã có bằng chứng. Không có cơ sở ưu tiên khởi động lại connector trước khi điều tra bước chuẩn hóa Silver.

Sau khi dựng lại đến C, nguồn và Silver khớp nhưng mart có 1.050 dòng cho 1.000 đơn. Đây là ranh giới sai lệch khác, ở phép nối khi tạo mart.

### Bước 5: Chốt giả thuyết bằng phép thử phân biệt

Một giả thuyết tốt dự đoán được quan sát mà các giả thuyết khác không dự đoán được.

| Giả thuyết | Phép thử có sức phân biệt |
|---|---|
| CDC bị kẹt | Đối chiếu vị trí nguồn và Bronze theo partition; tìm sự kiện cụ thể chưa tới |
| Silver lỗi lược đồ | Tái hiện parser trên payload đã che dữ liệu nhạy cảm trong môi trường biệt lập |
| Ngày bị lệch múi giờ | Chạy hai phía bằng cùng cận UTC, kiểm tra mẫu sát ranh giới ngày |
| Lỗi nối một-nhiều | So cardinality trước/sau join và đóng góp của khóa có nhiều bản ghi khớp |
| Thiếu cập nhật đến muộn | Chọn các khóa có ngày nghiệp vụ cũ nhưng source_commit_at mới |
| Cache BI cũ | So phiên bản mart mà BI đang dùng với phiên bản truy vấn trực tiếp |

Không thử bằng cách thay nhiều thứ cùng lúc. Nếu vừa sửa parser, vừa thay bộ lọc, vừa xóa cache thì kết quả tốt lên cũng không cho biết thay đổi nào giải quyết nguyên nhân nào.

## 6. Đối soát có thể tái lập bằng SQL

Các ví dụ sau dùng cú pháp PostgreSQL để minh họa. Tên bảng là giả định của bài học, không phải lệnh đã được chạy. Khi áp dụng ở kho khác, điều chỉnh kiểu timestamp và cú pháp nhưng giữ nguyên hợp đồng đối soát.

### 6.1. Tạo tập tham chiếu có mốc cố định

Giả sử source_orders_at_c đã được chụp nhất quán ở C, gồm trạng thái đơn, thanh toán và tổng hoàn tiền tại C:

~~~sql
SELECT
    order_id,
    gross_amount_vnd - discount_amount_vnd - refunded_amount_vnd
        AS net_revenue_vnd
FROM source_orders_at_c
WHERE payment_status = 'PAID'
  AND order_paid_at >= TIMESTAMPTZ '2026-06-13 17:00:00+00'
  AND order_paid_at <  TIMESTAMPTZ '2026-06-14 17:00:00+00';
~~~

Lưu kết quả thành source_reference cho cuộc điều tra. Việc đặt tên bảng có hậu tố at_c không đủ: manifest phải chỉ ra snapshot thật, cách lấy snapshot và mốc/vị trí nguồn tương ứng.

Các cột tiền ở đây bắt buộc không NULL theo hợp đồng. Không tự dùng COALESCE về 0 để che việc thiếu dữ liệu. Các trường hợp hoàn tiền một phần, toàn phần hoặc đổi trạng thái phải được xử lý theo cùng định nghĩa ở cả hai phía.

### 6.2. Kiểm tra grain trước khi so tổng

~~~sql
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS distinct_orders
FROM mart_order_finance_at_c
WHERE business_date = DATE '2026-06-14';

SELECT order_id, COUNT(*) AS rows_per_order
FROM mart_order_finance_at_c
WHERE business_date = DATE '2026-06-14'
GROUP BY order_id
HAVING COUNT(*) <> 1;
~~~

Cũng phải kiểm tra order_id không NULL. COUNT(DISTINCT ...) thường bỏ qua NULL nên không thay thế được kiểm tra khóa bắt buộc.

Nếu bảng là snapshot trạng thái đơn hàng thì grain một dòng mỗi đơn là hợp lý. Nếu bảng là fact sự kiện thanh toán hoặc fact từng dòng hàng, nhiều dòng mỗi đơn có thể đúng; khi đó phải tổng hợp theo grain đã công bố trước khi đối chiếu.

### 6.3. Tìm khóa thiếu, thừa và sai giá trị

Trong bài, mart_order_finance_at_c lưu dữ liệu mức đơn trước tổng hợp cuối. Gom nó theo đơn để phơi bày cả nhân bản lẫn lệch tiền:

~~~sql
WITH s AS (
    SELECT order_id, net_revenue_vnd
    FROM source_reference
),
m AS (
    SELECT
        order_id,
        COUNT(*) AS row_count,
        SUM(net_revenue_vnd) AS net_revenue_vnd
    FROM mart_order_finance_at_c
    WHERE business_date = DATE '2026-06-14'
    GROUP BY order_id
)
SELECT
    COALESCE(s.order_id, m.order_id) AS order_id,
    s.net_revenue_vnd AS source_net_vnd,
    m.net_revenue_vnd AS mart_net_vnd,
    m.row_count
FROM s
FULL OUTER JOIN m ON s.order_id = m.order_id
WHERE s.order_id IS NULL
   OR m.order_id IS NULL
   OR m.row_count <> 1
   OR s.net_revenue_vnd IS DISTINCT FROM m.net_revenue_vnd;
~~~

Điều kiện tiên quyết: source_reference đã vượt qua kiểm tra không NULL và duy nhất của order_id. Nếu khóa thực tế gồm tenant_id và order_id, phải dùng đủ khóa ở mọi phép nhóm, nối và hợp nhất.

Sau khi tìm các khóa lệch, phân đoạn theo nguồn, partition, thời điểm cập nhật, trạng thái và phiên bản mô hình. Bắt đầu bằng nhóm nhỏ gây ra chênh lệch lớn, thay vì xuất toàn bộ dữ liệu giao dịch ra máy cá nhân.

### 6.4. Phát hiện phép nối làm nhân dòng

~~~sql
SELECT
    o.order_id,
    COUNT(*) AS joined_rows
FROM canonical_orders_at_c AS o
JOIN order_marketing_tags_at_c AS t
  ON o.order_id = t.order_id
WHERE o.payment_status = 'PAID'
  AND o.order_paid_at >= TIMESTAMPTZ '2026-06-13 17:00:00+00'
  AND o.order_paid_at <  TIMESTAMPTZ '2026-06-14 17:00:00+00'
GROUP BY o.order_id
HAVING COUNT(*) > 1;
~~~

Phép nối với bảng bridge nhiều-nhiều không nhất thiết sai. Sai ở đây là đem số tiền thuộc grain đơn hàng sang grain đơn-nhãn rồi cộng lại mà không có quy tắc phân bổ.

Với chỉ số tổng doanh thu không lọc nhãn, không cần phép nối đó. Nếu người dùng yêu cầu lọc đơn có một nhãn cụ thể, có thể dùng EXISTS để kiểm tra sự tồn tại mà không nhân dòng. Nếu cần doanh thu theo từng nhãn và một đơn có nhiều nhãn, phải công bố quy tắc phân bổ; không tự chia đều khi nghiệp vụ chưa thống nhất.

Không sửa bằng SUM(DISTINCT net_revenue_vnd): hai đơn hợp lệ có thể cùng số tiền và bị gộp nhầm. SELECT DISTINCT cũng không phải thuốc chữa chung nếu các cột nhãn khác nhau hoặc chỉ che một phần sai lệch.

## 7. Kiểm tra CDC, dữ liệu đến muộn và logic tăng dần

### 7.1. Đọc đúng trạng thái mới nhất

Trong tình huống, mỗi sự kiện có event_id, order_id, source_version, operation, source_commit_at và vị trí nguồn. source_version tăng đơn điệu trong từng order_id.

Để dựng trạng thái tại C:

1. Chỉ lấy sự kiện thuộc snapshot/vị trí nguồn đã chốt ở C.
2. Loại bản phát lại trùng theo event_id.
3. Kiểm tra xung đột khi cùng khóa và source_version có payload khác nhau.
4. Chọn phiên bản mới nhất của từng khóa theo thứ tự nguồn được bảo đảm.
5. Áp dụng ngữ nghĩa xóa và quy tắc trạng thái.
6. Kiểm tra grain và đối soát với snapshot tham chiếu.

Không sắp xếp trạng thái bằng thời điểm thu thập: một sự kiện cũ có thể được thu thập muộn hơn sự kiện mới. Cũng không lọc bỏ DELETE trước khi chọn phiên bản mới nhất, vì có thể làm sống lại trạng thái trước khi xóa.

Nếu nguồn không có source_version đáng tin cậy, cần dùng thứ tự log/transaction phù hợp với connector và phạm vi khóa. Không tạo một quy tắc phá hòa ngẫu nhiên rồi gọi đó là trạng thái đúng.

### 7.2. Chọn đúng phạm vi phát lại

Cửa sổ commit bị ảnh hưởng bắt đầu sau 00:05 UTC nhưng các đơn bị sửa có thể thuộc ngày nghiệp vụ 14/06 hoặc sớm hơn. Vì vậy:

- Phát lại theo vị trí nguồn hoặc source_commit_at để tìm thay đổi bị bỏ lỡ.
- Dùng tập order_id bị ảnh hưởng để xác định các partition ngày nghiệp vụ cần tính lại.
- Tái dựng các mô hình downstream có phụ thuộc vào các khóa/ngày đó.
- Kiểm tra cả hoàn tiền và thay đổi trạng thái đến muộn.

Một mô hình tăng dần chỉ đọc business_date = hôm nay có thể bỏ qua đơn cũ vừa được hoàn tiền. Cửa sổ nhìn lại cố định cũng không bảo đảm bắt được mọi điều chỉnh; cần chính sách cho dữ liệu muộn ngoài cửa sổ, chẳng hạn phát hiện khóa thay đổi và backfill có mục tiêu.

### 7.3. Idempotency phải kiểm tra ở kết quả phục vụ

Chạy lại cùng đầu vào không được làm tăng số đơn hay doanh thu. Khóa hợp nhất cần phản ánh grain đích:

- Bronze có thể giữ sự kiện gốc và metadata phát lại theo thiết kế.
- Silver trạng thái đơn hợp nhất theo khóa đơn và thứ tự nguồn.
- Fact sự kiện dùng khóa sự kiện, không dùng khóa đơn để ghi đè mọi lịch sử.
- Mart ngày được thay thế hoặc hợp nhất theo grain đã thiết kế, không cộng nối vô điều kiện.

Cơ chế xử lý “exactly once” ở một thành phần không tự bảo đảm báo cáo đầu-cuối không trùng. Sai grain trong phép nối vẫn có thể làm doanh thu bị nhân lên dù thu thập CDC không trùng sự kiện nào.

## 8. Kế hoạch khôi phục an toàn

### 8.1. Khoanh vùng ảnh hưởng trước khi thay đổi

Giữ phiên bản tốt cuối cùng và thông báo rõ mốc dữ liệu cho người dùng. Nếu báo cáo có rủi ro dẫn đến quyết định sai, ưu tiên tạm dừng công bố số mới thay vì để báo cáo trông như đang cập nhật bình thường.

Xác định owner cho nguồn, Spark/Silver, mô hình dbt và BI. Một người điều phối sự cố giữ timeline và danh sách giả thuyết; các nhóm không tự phát lại đồng thời vào cùng bảng đích.

### 8.2. Sửa hợp đồng/parser trong môi trường biệt lập

Với lỗi chuỗi "15,000", cần xác nhận phía nguồn thực sự quy định dấu phẩy là dấu phân nhóm và số tiền vẫn là số nguyên VND. Không suy luận điều đó chỉ từ một mẫu.

Bộ chuyển đổi được sửa phải:

- Giữ payload gốc và giá trị đã chuẩn hóa để truy vết.
- Chấp nhận đúng các định dạng đã được thống nhất.
- Từ chối hoặc cách ly định dạng không rõ nghĩa, giá trị thiếu và số ngoài miền hợp lệ.
- Kiểm tra trường hợp hợp lệ, sai định dạng, số âm nếu nghiệp vụ cho phép, và tràn miền số.
- Không mặc định giá trị không parse được thành 0.

Chọn chặn cả batch hay cách ly một phần cần theo hợp đồng dữ liệu. Nếu cách ly bản ghi, báo cáo phải thể hiện thiếu dữ liệu và có đối soát; không đánh dấu toàn bộ phạm vi là đầy đủ.

### 8.3. Sửa phép nối ở mart

Giữ fact tài chính một dòng mỗi đơn trước khi tổng hợp. Loại phép nối nhãn khỏi chỉ số không cần nhãn, hoặc chuyển việc lọc sang kiểm tra tồn tại. Bổ sung kiểm tra grain sau các phép nối quan trọng.

Trong dbt, các kiểm tra khóa duy nhất, không NULL và quan hệ khóa là cần thiết nhưng chưa đủ. Một quan hệ khóa ngoại hợp lệ vẫn có thể là một-nhiều và gây nhân số tiền. Cần thêm kiểm tra cardinality và đối soát tổng tài chính.

### 8.4. Phát lại và chuyển phiên bản có kiểm soát

Thứ tự đề xuất:

1. Chốt phiên bản mã sửa, snapshot đầu vào và phạm vi khóa/ngày bị ảnh hưởng.
2. Tạo bản dựng khôi phục riêng, không ghi đè ngay bảng phục vụ.
3. Chạy Spark đến mốc C và kiểm tra số sự kiện, trạng thái, lỗi cách ly.
4. Chạy các mô hình dbt downstream tương ứng và toàn bộ kiểm tra bắt buộc.
5. Đối soát theo khóa và tổng tại C; phát lại cùng đầu vào lần nữa để kiểm tra idempotency.
6. Kiểm thử trên một báo cáo canary, xác minh cả nội dung lẫn phiên bản dữ liệu.
7. Công bố bằng cơ chế chuyển phiên bản có kiểm soát; giữ khả năng quay về phiên bản trước.
8. Làm mới extract/cache đúng phạm vi, rồi đọc lại như người dùng được phân quyền thực tế.
9. Theo dõi pipeline tiếp tục theo kịp nguồn đang thay đổi, không chỉ dừng ở bản dựng tĩnh C.

Snapshot C phục vụ đối soát, không phải mục tiêu vận hành cuối cùng. Nếu lúc công bố đã muộn hơn C nhiều giờ thì bản dựng đúng ở C vẫn có thể không đạt mục tiêu độ tươi.

Giữ checkpoint cũ cho đến khi kế hoạch phục hồi được xác minh. Nếu bắt buộc tạo checkpoint mới, phải có mốc nguồn khởi đầu, phạm vi phát lại và cơ chế chống trùng rõ ràng. Không coi xóa checkpoint là bước mặc định.

## 9. Tiêu chí xác nhận đã khôi phục

Sự cố chỉ được xem là khôi phục khi có bằng chứng ở cả dữ liệu lẫn đường phục vụ:

| Nhóm | Điều kiện kiểm chứng |
|---|---|
| Tính đầy đủ | Không thiếu vị trí nguồn đã cam kết; bản ghi cách ly được giải thích và xử lý theo hợp đồng |
| Grain | Tại C có 1.000 dòng mức đơn, 1.000 khóa phân biệt, không khóa NULL |
| Giá trị | Tại C đạt 600.000.000 tiền hàng, 40.000.000 giảm giá, 10.000.000 hoàn tiền và 550.000.000 doanh thu thuần |
| Đối soát theo khóa | Không có khóa thiếu/thừa hoặc sai giá trị chưa được giải thích |
| Tính lặp lại | Phát lại cùng đầu vào không đổi kết quả logic |
| BI | Đúng phiên bản, đúng bộ lọc, đúng quyền xem, không còn cache phiên bản lỗi |
| Vận hành | Pipeline tiếp tục tiến tới nguồn hiện tại và các phép đo độ trễ trở lại ngưỡng |
| Phục hồi | Phiên bản trước và hướng quay lui vẫn sử dụng được |

Các tổng ở bảng chỉ là tiêu chí cho snapshot C. Dữ liệu hiện tại có thể đổi do giao dịch mới; không ép mọi lần chạy sau phải bằng các con số này.

Một lần refresh tốt hoặc một heartbeat đúng không đủ chứng minh SLO 99% trên 24 giờ. Cần phân biệt tín hiệu phục hồi tức thời, khoảng quan sát ổn định được nhóm vận hành thống nhất, và kết quả tuân thủ SLO trên toàn cửa sổ.

## 10. Cảnh báo và DataOps để ngăn tái diễn

### 10.1. Thiết kế cảnh báo theo kết quả người dùng nhận được

Không chỉ báo “tác vụ thất bại”. Theo dõi ít nhất:

- Tuổi mốc dữ liệu đã công bố theo luồng và partition quan trọng.
- Độ trễ từ commit nguồn tới BI nhìn thấy thay đổi hợp lệ.
- Tuổi backlog chưa xử lý và lỗi liên tiếp.
- Lược đồ không tương thích, tỷ lệ lỗi parse và dữ liệu cách ly.
- Khóa trùng, khóa NULL, cardinality qua phép nối và chênh lệch tiền.
- Chênh lệch giữa phiên bản mart mới nhất và phiên bản BI đang dùng.

Ví dụ một ngưỡng vận hành của bài: cảnh báo sớm khi heartbeat hợp lệ chưa tới BI sau 10 phút; báo sự cố khi vượt 20 phút hoặc dữ liệu tài chính sai bất kỳ số VND nào trong phạm vi đối soát đã chốt. Đây là chính sách mô phỏng, không phải ngưỡng áp dụng cho mọi doanh nghiệp.

Với tiền nguyên VND và cùng snapshot, không cần dung sai phần trăm để bỏ qua chênh lệch. Trong hệ thống có tỷ giá, làm tròn hoặc ước tính, dung sai phải được định nghĩa theo từng chỉ số và giải thích rõ.

Không tính tỷ lệ đúng hạn chỉ trên các sự kiện đã hoàn tất: sự kiện bị kẹt sẽ bị loại khỏi mẫu và làm chỉ số đẹp giả. Khi đo cửa sổ, những thay đổi đã quá hạn nhưng chưa xuất hiện phải được ghi nhận là trễ; những thay đổi chưa hết thời hạn cần được xử lý nhất quán theo quy tắc đo.

### 10.2. Lưu lineage và dấu vết phiên bản

Mỗi bản dựng nên truy ra được:

~~~text
report_version
  → mart_run_id + model/code_version
  → silver_snapshot_id + transform_version
  → bronze_snapshot_id + source_position_manifest
  → source_snapshot/cutoff
~~~

Kèm theo định nghĩa chỉ số, múi giờ, bộ lọc và danh sách kiểm tra đã chạy. Với luồng streaming, ghi nhận cả checkpoint/batch hoặc phiên bản giao dịch đầu ra phù hợp, không chỉ tên ứng dụng.

Trong CI, bổ sung dữ liệu kiểm thử nhỏ nhưng có sức phân biệt:

- Một đơn có hai nhãn.
- Hai đơn khác nhau có cùng số tiền.
- Một bản ghi CDC được phát lại.
- Một sự kiện cũ đến sau sự kiện mới.
- Một DELETE là phiên bản cuối.
- Một hoàn tiền đến muộn cho đơn thuộc ngày cũ.
- Hai thời điểm sát ranh giới ngày theo múi giờ báo cáo.
- Một giá trị tiền đúng định dạng mới và một giá trị không rõ nghĩa.

Hợp đồng lược đồ cần có owner và quy trình thay đổi tương thích. Mẫu dữ liệu từ nguồn phải được đưa vào kiểm thử parser trước khi triển khai. Lịch điều phối nên kiểm tra đầu vào đã công bố đạt yêu cầu, không chỉ dựa vào việc tác vụ trước đó đã được kích hoạt.

## 11. Đề bài capstone và sản phẩm cần nộp

Phần này là yêu cầu thực hành. Hãy tự làm trước khi đọc phần tự đối chiếu.

### Nhiệm vụ A: Khoanh vùng sự cố độ tươi

1. Vẽ lineage từ nguồn đến BI, ghi loại bằng chứng trên từng cạnh.
2. Tính tuổi mốc dữ liệu và tuổi refresh tại 01:10 UTC.
3. Chỉ ra ranh giới đầu tiên bị chậm và ba bằng chứng hỗ trợ.
4. Giải thích vì sao khởi động lại connector hoặc xóa cache chưa phải phương án sửa gốc.
5. Tính thời gian từ lần chạy thất bại đầu tiên đến lúc phát hiện; nêu thông tin còn thiếu để tính thời gian khôi phục.

### Nhiệm vụ B: Giải thích chênh lệch doanh thu

1. Chốt định nghĩa chỉ số và chuyển ngày D sang cận UTC.
2. Tính chênh lệch tuyệt đối, tỷ lệ chênh lệch so với nguồn và đóng góp của 50 đơn nhiều nhãn.
3. Viết truy vấn kiểm tra grain và đối soát theo order_id.
4. Đề xuất sửa mô hình mà không dùng SUM(DISTINCT amount).
5. Nêu vì sao sửa độ tươi không tự sửa được lỗi doanh thu.

### Nhiệm vụ C: Thiết kế khôi phục và phòng ngừa

1. Lập kế hoạch sửa parser, phát lại và tính lại các ngày bị ảnh hưởng.
2. Định nghĩa cổng kiểm tra trước khi công bố, cách chuyển phiên bản và quay lui.
3. Thiết kế một kiểm tra idempotency, một kiểm tra dữ liệu đến muộn và một kiểm tra nhân dòng.
4. Đề xuất cảnh báo độ tươi đầu-cuối có xử lý cả sự kiện còn chờ.
5. Viết một bản thông báo nội bộ phân biệt điều đã biết, điều đang giả thuyết và điều chưa xác nhận.

### Bộ hồ sơ nộp

- Báo cáo sự cố: phạm vi, tác động, timeline UTC, nguyên nhân và bằng chứng.
- Manifest đối soát: C, ngày nghiệp vụ, snapshot, vị trí nguồn, phiên bản mã và truy vấn.
- Kết quả kiểm tra trước/sau, bao gồm đối soát theo khóa.
- Kế hoạch phục hồi và quay lui, không phải nhật ký giả lập một lần khôi phục thành công.
- Danh sách hành động phòng ngừa với owner theo vai trò và tiêu chí nghiệm thu.

Gợi ý chấm điểm: hợp đồng đối soát 20 điểm; khoanh vùng có bằng chứng 25 điểm; giải thích và sửa sai lệch 25 điểm; khôi phục an toàn 20 điểm; giám sát và báo cáo 10 điểm. Không đạt yêu cầu nếu chỉ so tổng mà không kiểm tra grain, hoặc tuyên bố đã khôi phục khi chưa xác minh BI.

## 12. Tự đối chiếu

### 12.1. Kết luận về độ tươi

Silver là ranh giới đầu tiên bị chậm có bằng chứng: Bronze đã đầy đủ đến 01:08, Silver chỉ công bố đến 00:05, và parser thất bại trước bước publish sau thay đổi định dạng trường tiền.

Tuổi mốc dữ liệu đang phục vụ là 65 phút; tuổi refresh BI là 55 phút. Thời gian từ lần chạy thất bại đầu tiên lúc 00:15 tới phát hiện lúc 01:10 là **55 phút**, theo định nghĩa đo đã chọn. Nếu lấy lúc thay đổi nguồn bắt đầu 00:06 làm mốc bắt đầu ảnh hưởng thì khoảng đó là 64 phút, một đại lượng khác cần ghi rõ tên.

Chưa có thời điểm phục hồi được kiểm chứng nên chưa tính được thời gian khôi phục. Không lấy thời điểm bản dựng kiểm soát hoàn tất làm thời điểm người dùng nhận được dữ liệu đúng và mới.

### 12.2. Kết luận về doanh thu

Nguồn tham chiếu:

~~~text
600.000.000 - 40.000.000 - 10.000.000 = 550.000.000 VND
~~~

Mart lỗi:

~~~text
630.000.000 - 42.000.000 - 10.500.000 = 577.500.000 VND
~~~

Phần cộng thừa:

~~~text
577.500.000 - 550.000.000 = 27.500.000 VND
27.500.000 / 550.000.000 = 5%

30.000.000 - 2.000.000 - 500.000 = 27.500.000 VND
~~~

950 đơn một nhãn đóng góp 950 dòng; 50 đơn hai nhãn đóng góp 100 dòng. Tổng cộng 1.050 dòng, tức 50 dòng thừa. Phần doanh thu của đúng nhóm 50 đơn bị cộng thêm một lần, giải thích toàn bộ chênh lệch trong bộ dữ liệu đã chốt.

Kết luận này mạnh hơn việc thấy hai tổng tình cờ khớp sau sửa: có bằng chứng theo khóa, cardinality và phần đóng góp tài chính.

### 12.3. Phân biệt nguyên nhân, yếu tố góp phần và lỗ hổng phát hiện

| Nhóm | Nhận định trong tình huống |
|---|---|
| Nguyên nhân trực tiếp của dữ liệu cũ | Thay đổi định dạng tiền không tương thích làm bước chuẩn hóa Silver thất bại trước khi công bố |
| Nguyên nhân trực tiếp của sai tiền | Phép nối đơn-nhãn làm tăng grain nhưng mô hình vẫn cộng tiền như ở grain đơn |
| Yếu tố góp phần | Thiếu kiểm thử hợp đồng/parser và kiểm tra cardinality sau join |
| Lỗ hổng phát hiện | Theo dõi hoạt động thu thập/refresh thay vì độ tươi dữ liệu đã phục vụ và đối soát tài chính |
| Điều không được suy diễn | Không có bằng chứng nguồn mất giao dịch, CDC hỏng hoặc BI tự tính sai số tiền |

Một báo cáo RCA tốt còn phân biệt biện pháp xử lý tức thời với hành động hệ thống dài hạn. “Chạy lại job” là hành động, không phải lời giải thích nguyên nhân.

## 13. Mẫu báo cáo ngắn

~~~text
Tóm tắt:
Báo cáo doanh thu đang phục vụ dữ liệu cũ và có lỗi nhân dòng ở mô hình mart.

Đã xác nhận:
- Tại 01:10 UTC, dữ liệu đã công bố chỉ tiến đến 00:05 UTC.
- Bronze đầy đủ đến 01:08 UTC; bước chuẩn hóa Silver thất bại trước publish.
- Trong bản dựng kiểm soát tại C, mart thừa 50 dòng và 27.500.000 VND.
- Sai lệch được giải thích bởi 50 đơn có hai nhãn marketing.

Đang thực hiện / đề xuất:
- Xác nhận hợp đồng định dạng tiền, kiểm thử adapter và phát lại biệt lập.
- Sửa grain mô hình mart và đối soát theo khóa trước khi công bố.
- Xác minh đường phục vụ BI và độ trễ tới nguồn hiện tại.

Chưa xác nhận:
- Thời điểm khôi phục cuối cùng và phạm vi ảnh hưởng ngoài lát dữ liệu đã kiểm tra.
~~~

Chỉ chuyển các mục “đề xuất” sang “đã hoàn tất” khi có kết quả thực tế. Giới hạn trung thực của bằng chứng là một phần chất lượng vận hành, không phải dấu hiệu báo cáo chưa đủ quyết đoán.

## 14. Ghi nhớ

Bắt đầu bằng hợp đồng chỉ số và mốc đối soát; tìm ranh giới đầu tiên sai bằng lineage; sửa từng nguyên nhân; phát lại có kiểm soát; xác minh đến tận màn hình người dùng.

Pipeline xanh không bảo đảm dữ liệu mới. Dữ liệu mới không bảo đảm số liệu đúng. Chỉ khi độ tươi, tính đầy đủ, grain, giá trị và phiên bản phục vụ cùng được kiểm chứng, sự cố mới thực sự được giải quyết.

