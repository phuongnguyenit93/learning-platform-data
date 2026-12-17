# Đối soát số lượng và kiểm tra tính đầy đủ sau thu thập

Nguồn có một triệu dòng, đích cũng có một triệu dòng, nhưng vẫn có thể thiếu một nhóm khách hàng và thừa một nhóm khác. Một checksum tệp đúng cũng không chứng minh mọi tệp của lô đã tới. Đối soát cần xác định tập dữ liệu kỳ vọng, grain và các bằng chứng phù hợp trước khi kết luận lô hoàn chỉnh.

Trong Data Engineering, việc này bảo vệ ranh giới giữa thu thập và công bố đầu vào cho kho dữ liệu hoặc lakehouse. Spark có thể thực hiện so khóa trên khối lượng lớn; dbt có thể kiểm tra các bảng được quản lý; bộ điều phối, lineage và DataOps giữ phạm vi, kết quả kiểm tra và hành vi khi không đạt. Một pipeline xanh chưa thay thế được bằng chứng dữ liệu đã đủ.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Xác định đối soát cùng phạm vi nguồn, mốc chốt và mức chi tiết.
- Phân biệt số dòng, số khóa duy nhất, số phiên bản và số sự kiện nhận.
- Tìm khóa thiếu, khóa thừa, bản sao và payload xung đột.
- Đo tỷ lệ đầy đủ với mẫu số có căn cứ và nêu giới hạn phép đo.
- Chọn kiểm tra cấp capture, tệp/chunk và dữ liệu nghiệp vụ phù hợp.
- Thiết kế trạng thái công bố, phục hồi và bằng chứng sau khi sửa lô.

## 2. Tính đầy đủ là một phát biểu có phạm vi

“Đủ dữ liệu” cần trả lời: đủ **cái gì**, **trong phạm vi nào**, **theo mốc nào**, **so với tham chiếu nào**?

Ví dụ có nghĩa rõ:

> Trong snapshot S42 của nguồn web, mọi khóa đơn thuộc ngày nghiệp vụ được chỉ định và còn trong phạm vi xuất phải xuất hiện đúng một lần ở bảng staging công bố, với phiên bản yêu cầu và các trường bắt buộc được kiểm tra.

Phát biểu khác là:

> Đã nhận đủ mọi tệp trong manifest M42 và nội dung byte khớp tham chiếu của manifest.

Phát biểu thứ hai chứng minh hoàn tất giao tệp theo manifest, nhưng chưa tự chứng minh manifest nguồn đã bao phủ mọi đơn nghiệp vụ. Cần giữ ranh giới của từng bằng chứng, không gộp thành một tỷ lệ “đầy đủ” duy nhất không giải thích được.

### 2.1. Những mức đối soát

| Mức | Câu hỏi | Bằng chứng điển hình |
|---|---|---|
| Truyền/tiếp nhận | Đã nhận đủ thành phần được giao chưa? | Danh sách tệp, chunk, trang/cursor và tín hiệu hoàn tất |
| Toàn vẹn | Nội dung nhận có khớp tham chiếu byte không? | Checksum có thuật toán và ranh giới rõ |
| Cấu trúc | Bản ghi có đọc được theo hợp đồng không? | Schema, parse, kiểu và lỗi cách ly |
| Khóa/phiên bản | Đã có đúng tập đối tượng và trạng thái kỳ vọng chưa? | Đối chiếu khóa, phiên bản, bản sao và xóa |
| Giá trị | Những đại lượng quan trọng có khớp không? | Amount, trạng thái, đơn vị và tổng kiểm soát |
| Phục vụ | Phạm vi đủ/đúng đã được công bố đúng lúc chưa? | Snapshot/commit đích, kiểm tra và SLI đầu cuối |

Không phải mọi nguồn cung cấp mọi bằng chứng. Khi thiếu tham chiếu đáng tin, phải công bố giới hạn thay vì suy ra mức đầy đủ tuyệt đối.

## 3. Giữ các điều kiện so sánh giống nhau

### 3.1. Cùng thời điểm hoặc snapshot

So nguồn lúc 10:00 với đích chỉ xử lý đến 09:30 có thể thấy chênh do tiến độ bình thường. Ngược lại, nguồn đã xóa hoặc sửa dữ liệu trước lúc đối soát có thể làm một lô đúng theo snapshot cũ trông có vẻ sai.

Cần snapshot, manifest, vị trí thay đổi hoặc cơ chế chốt nguồn phù hợp. Đích cũng cần phiên bản được xác định, không phải bảng đang bị nhiều writer thay đổi trong lúc kiểm tra.

Nhãn `capture_id` do client đặt chưa tự tạo snapshot nguồn. Phải có semantics hoặc giới hạn nhất quán được ghi rõ.

### 3.2. Cùng bộ lọc và namespace

Tenant, nguồn, trạng thái, kỳ, vùng và điều kiện xóa phải tương ứng. Mã đơn chỉ duy nhất trong từng nguồn thì đối soát theo `(source_system, order_id)`, không riêng `order_id`.

Không dùng khác biệt hợp đồng để tự bỏ những dòng khó giải thích. Nếu phạm vi đối soát thay đổi, cần phiên bản và lý do.

### 3.3. Cùng grain

Một nguồn CDC có nhiều thay đổi/đơn không thể so trực tiếp số dòng với bảng một dòng/đơn hiện tại. Raw giữ lần nhận có thể nhiều hơn sổ sự kiện duy nhất; dữ liệu chuẩn hóa có thể tách một dòng thành nhiều dòng chi tiết.

Cần mô tả quan hệ kỳ vọng giữa các grain. Chênh lệch có thể đúng nhưng phải giải thích được bằng quy tắc và metadata.

### 3.4. Cùng nghĩa giá trị

Amount cần cùng đơn vị, loại tiền, thành phần và quy tắc làm tròn. Ngày cần cùng múi giờ và quy tắc gán kỳ. Trạng thái chuẩn hóa cần mapping phiên bản đúng.

Hai tổng số giống nhau theo đơn vị khác nhau không phải đối soát đạt. Một điều kiện schema không phát hiện hết thay đổi nghĩa.

## 4. Những số đếm cần tách riêng

| Số đo | Nghĩa |
|---|---|
| Số dòng nhận | Tổng lần xuất hiện ở ranh giới tiếp nhận |
| Số dòng parse được | Phần đọc được theo parser/schema đã dùng |
| Số sự kiện duy nhất | Theo event ID và namespace được xác nhận |
| Số thực thể duy nhất | Theo khóa đơn/khách hoặc đối tượng |
| Số phiên bản | Các thay đổi trạng thái hợp lệ theo hợp đồng |
| Số dòng công bố | Theo grain sản phẩm đầu ra |
| Số dòng cách ly/bị loại | Phần không được sử dụng và lý do |

Một phương trình kiểm soát có thể nối các bước, nhưng phải tránh đếm chồng. Nếu một dòng có hai lỗi, số lỗi không bằng số dòng lỗi.

Ví dụ với quy trình có các tập trạng thái loại trừ nhau và đã được định nghĩa:

```text
Dòng nhận
= dòng chấp nhận
+ dòng gửi lại được phân loại
+ dòng cách ly
```

Không áp phương trình đó nếu quy trình tách một dòng thành nhiều sự kiện, hoặc một dòng được tính đồng thời ở nhiều nhóm. Cần kiểm chứng cách phân loại trước khi dùng như bất biến.

## 5. Một số lượng bằng nhau có thể che điều gì?

### 5.1. Thiếu và thừa bù nhau

Nguồn có A/B/C, đích có A/B/D: cùng 3 dòng nhưng thiếu C và thừa D. So tổng đếm không biết thành viên của tập.

### 5.2. Bản sao bù một khóa thiếu

Nguồn có A/B/C, đích có A/B/B: số dòng đều 3, nhưng chỉ 2 khóa khác nhau. Một dòng trùng không thay thế đối tượng đã mất.

### 5.3. Đúng khóa nhưng sai phiên bản

Đích có đủ mã đơn nhưng còn trạng thái cũ. Nếu nguồn yêu cầu phiên bản 3 mà đích mới có phiên bản 2, độ đầy đủ theo khóa đạt chưa đủ để nói đồng bộ tới mốc yêu cầu.

### 5.4. Đúng tổng tiền nhưng sai từng dòng

Một đơn tăng 20, đơn khác giảm 20 có thể giữ tổng. Cần đối chiếu theo khóa hoặc nhóm có khả năng phát hiện lỗi, không chỉ một tổng toàn bộ.

Checksum hoặc hash có thể bổ sung kiểm soát nhưng cần thuật toán, canonicalization, ranh giới và đánh giá va chạm. Không thay một phép so có ngữ nghĩa bằng một chuỗi hash không biết đã được tính ra sao.

## 6. Ví dụ xuyên suốt: sáu đơn trong snapshot S42

### 6.1. Dữ kiện nguồn

Nguồn web có snapshot S42, grain một dòng/đơn với phiên bản đã chốt. Các khóa không null, amount là giá trị đầy đủ của đơn trong **đơn vị giả định của bài**. Không có xóa hay cập nhật trong phép đối chiếu này.

| Đơn kỳ vọng | Amount |
|---|---:|
| O1 | 80 |
| O2 | 20 |
| O3 | 50 |
| O4 | 100 |
| O5 | 40 |
| O6 | 10 |

Có 6 khóa, tổng amount 300. Tham chiếu kỳ vọng được lấy cùng S42 và cùng phạm vi với capture cần công bố.

### 6.2. Staging chưa được công bố

Staging có hợp đồng dự kiến một dòng/đơn nhưng sau thu thập đang có:

| Dòng | Đơn | Amount |
|---:|---|---:|
| 1 | O1 | 80 |
| 2 | O2 | 20 |
| 3 | O3 | 50 |
| 4 | O4 | 100 |
| 5 | O4 | 100 |
| 6 | O7 | 40 |

Hai dòng O4 là bản sao cùng payload trong tình huống. O7 không thuộc tập kỳ vọng S42. Đây là dữ liệu cần kiểm tra, chưa được công bố như lô đã đạt.

Nếu raw có hợp đồng giữ mọi lần nhận, nhiều dòng O4 có thể hợp lệ ở raw. Nhưng bảng staging dự kiến một dòng/đơn phải xử lý và chứng minh grain trước công bố. Không đánh giá mọi lớp bằng cùng một số đếm.

### 6.3. Các số đo đối chiếu

```text
Số dòng nguồn kỳ vọng:     6
Số dòng staging:           6
Khóa staging khác nhau:   5
Khóa kỳ vọng đã có:        4 → O1/O2/O3/O4
Khóa kỳ vọng bị thiếu:     2 → O5/O6
Khóa ngoài phạm vi:        1 → O7
Dòng dư do bản sao:        1 → lần O4 thứ hai
```

Tỷ lệ bao phủ khóa kỳ vọng:

```text
4 / 6 × 100% ≈ 66,67%
```

Không lấy 5/6 vì một trong 5 khóa staging là O7 ngoài phạm vi. Không lấy 6/6 vì số dòng bao gồm bản sao và khóa ngoài phạm vi.

Tỷ lệ này chỉ đo bao phủ khóa, không tự bao gồm đúng phiên bản, amount hoặc mọi khía cạnh chất lượng.

### 6.4. Đối soát amount

```text
Nguồn:   80 + 20 + 50 + 100 + 40 + 10 = 300
Staging: 80 + 20 + 50 + 100 + 100 + 40 = 390
Chênh:   +90
```

Một cách giải thích chênh theo đúng dữ kiện:

```text
+100 do O4 gửi lại
+ 40 do O7 ngoài phạm vi
- 40 do thiếu O5
- 10 do thiếu O6
= +90
```

Tổng chênh 90 có nhiều thành phần; chỉ bỏ một dòng sao O4 làm staging còn 290, vẫn chưa đúng. Cần xử lý cả thiếu, thừa và nguyên nhân phạm vi.

## 7. SQL tìm bản sao, thiếu và thừa

Các ví dụ dùng PostgreSQL, với `source_manifest_orders` chứa tham chiếu S42 và `staging_orders` chứa đúng capture đang xét. Để ngắn, giả sử hai bảng đã được giới hạn tới đúng snapshot/capture và có cột `source_system`, `order_id`, `amount`.

### 7.1. Đếm dòng theo khóa đầy đủ

```sql
SELECT
    source_system,
    order_id,
    COUNT(*) AS row_count
FROM staging_orders
GROUP BY source_system, order_id
HAVING COUNT(*) > 1;
```

Trả O4 với row_count 2 trong fixture. Cần kiểm tra riêng thành phần khóa null vì group được null không tự chứng minh khóa hợp lệ.

### 7.2. Tìm khóa kỳ vọng chưa có

```sql
SELECT
    e.source_system,
    e.order_id
FROM source_manifest_orders AS e
WHERE NOT EXISTS (
    SELECT 1
    FROM staging_orders AS t
    WHERE t.source_system = e.source_system
      AND t.order_id = e.order_id
);
```

Trả O5/O6. `EXISTS` không nhân dòng nguồn nếu staging có bản sao O4.

### 7.3. Tìm khóa ngoài phạm vi

```sql
SELECT DISTINCT
    t.source_system,
    t.order_id
FROM staging_orders AS t
WHERE NOT EXISTS (
    SELECT 1
    FROM source_manifest_orders AS e
    WHERE e.source_system = t.source_system
      AND e.order_id = t.order_id
);
```

Trả O7. `DISTINCT` ở đây chủ đích tạo danh sách khóa thừa duy nhất, không phải chữa mọi lỗi dữ liệu của staging.

### 7.4. Đo bao phủ với mẫu số kỳ vọng

```sql
SELECT
    COUNT(*) AS expected_key_count,
    COUNT(t.order_id) AS covered_expected_key_count
FROM source_manifest_orders AS e
LEFT JOIN (
    SELECT DISTINCT source_system, order_id
    FROM staging_orders
) AS t
    ON t.source_system = e.source_system
   AND t.order_id = e.order_id;
```

Kỳ vọng là 6 và 4 trong fixture. Phép tính dựa trên manifest có khóa duy nhất và không null; bản thân tham chiếu cũng phải được kiểm tra, không coi nó đúng chỉ vì tên có chữ manifest.

Nếu mẫu số 0, cần chính sách cho một phạm vi thật sự không có dữ liệu. Không tự chia hoặc gán 100% khi chưa xác minh nguồn đã hoàn tất và tập kỳ vọng thực sự rỗng.

## 8. So giá trị và phiên bản sau kiểm tra grain

### 8.1. Không join nhiều dòng rồi kết luận giá trị khớp

Trước khi so một-một, xác định bản sao là cùng payload hay xung đột. Nếu cùng khóa có amount khác nhau, không dùng `MIN(amount)` hoặc chọn dòng đầu tùy ý để có một giá trị đem so.

Có thể kiểm tra payload xung đột theo các cột nghiệp vụ cần thiết, cùng chính sách null. Một hash payload chỉ có nghĩa khi cách tạo đã được định nghĩa và giữ đủ provenance để điều tra.

### 8.2. So giá trị theo khóa khi đầu vào đã duy nhất

Giả sử `validated_unique_staging` đã có một dòng/khóa được chấp nhận và không bỏ mất xung đột. Có thể kiểm tra:

```sql
SELECT
    e.source_system,
    e.order_id,
    e.amount AS expected_amount,
    t.amount AS actual_amount
FROM source_manifest_orders AS e
JOIN validated_unique_staging AS t
    ON t.source_system = e.source_system
   AND t.order_id = e.order_id
WHERE e.amount IS DISTINCT FROM t.amount;
```

`IS DISTINCT FROM` trong PostgreSQL so null theo quy tắc rõ. Nếu amount bắt buộc không null, null còn là lỗi hợp đồng riêng. Với số thực xấp xỉ, sai số chấp nhận phải có căn cứ và cách đo; không đặt dung sai tùy ý để che lệch tiền hoặc đơn vị.

### 8.3. Đúng khóa chưa đủ đúng trạng thái

Nếu có `source_version`, đối soát phiên bản hoặc tiến độ thay đổi yêu cầu. Một bản ghi có khóa nhưng chưa áp thao tác xóa hoặc bản sửa vẫn chưa đồng bộ đủ tới mốc đã công bố.

Nếu nguồn chỉ cung cấp count mà không có khóa/phiên bản, ghi rõ bằng chứng yếu hơn. Không nâng một phép so count thành kết luận mức bản ghi chưa được kiểm tra.

## 9. Kiểm tra theo nhóm và phạm vi lớn

### 9.1. Tổng theo nhóm giúp khoanh vùng

Đối soát theo nguồn, tenant, ngày, trạng thái hoặc partition có thể tìm khu vực chênh. Tổng toàn bảng khớp có thể che nhóm A thiếu và nhóm B thừa.

Chọn nhóm có nghĩa và cùng quy tắc thời gian. Không tạo quá nhiều tổ hợp chỉ để có nhiều metric mà không có người dùng hoặc hành động.

### 9.2. Hash tổng hợp và lấy mẫu

Hash/checksum logic có thể hỗ trợ phát hiện khác biệt trên phạm vi lớn, nhưng cần kiểu, chuẩn hóa, null, thứ tự và thuật toán rõ. Một tổng hash đơn giản có thể có khả năng va chạm hoặc triệt tiêu; không coi nó là bằng chứng tuyệt đối cho mọi giá trị.

Lấy mẫu giúp điều tra hoặc kiểm tra một số tính chất, nhưng không chứng minh mọi khóa đã đầy đủ nếu phép đo cần toàn bộ tập. Một lỗi tập trung ở nhóm nhỏ có thể bị mẫu bỏ sót.

### 9.3. Cân đối chi phí đối soát nguồn

Không quét toàn cơ sở dữ liệu vận hành nhiều lần chỉ để lấy count theo mọi chiều nếu ảnh hưởng ứng dụng. Có thể dùng manifest/export nguồn, thống kê được xác nhận, phạm vi snapshot hoặc cơ chế đối soát tăng dần phù hợp.

Thống kê ước lượng có thể hữu ích về quy mô nhưng không tự là count chính xác dùng cho điều kiện hoàn tất. Ghi nguồn số đo và mức chắc chắn.

### 9.4. Đầy đủ của pipeline nhiều bảng

Đủ bảng đơn chưa tự đủ quan hệ với dòng hàng, khách hoặc thanh toán. Nếu sản phẩm cần tham chiếu, kiểm tra cả khóa liên quan và thứ tự đến.

Dimension đến muộn có thể có đường chờ/placeholder theo thiết kế, nhưng phải thể hiện trạng thái. Loại fact chưa khớp bằng inner join có thể làm kết quả trông sạch mà thiếu dữ liệu.

## 10. Dữ liệu đến muộn và kỳ chốt

Một đối soát lúc 08:00 phải xác định “mọi dữ liệu thuộc ngày hôm qua” hay “mọi dữ liệu nguồn xác nhận tới mốc K”. Nếu nguồn chưa bảo đảm hoàn tất, kỳ có thể vẫn là tạm thời.

Một bản ghi nhận sau mốc chốt có thể làm kết quả thay đổi theo chính sách. Không sửa tập kỳ vọng cũ bằng dữ liệu mới rồi dùng nó để kết luận lô cũ sai mà không phân biệt mốc biết.

Có thể cần:

- Giữ phiên bản đối soát của lần công bố ban đầu.
- Chạy đối soát điều chỉnh với mốc nguồn mới.
- Xác định khóa, kỳ và chỉ số thay đổi.
- Tính lại downstream và phát hành phiên bản theo hợp đồng.

Một nguồn không phát sinh bản ghi mới không tự là lỗi; cần tín hiệu nguồn hoàn tất hoặc heartbeat/tiến độ phù hợp để phân biệt im lặng hợp lệ với pipeline dừng.

## 11. Quyết định công bố và xử lý chênh lệch

### 11.1. Phân loại thay vì tự sửa mọi chênh

```mermaid
flowchart LR
    A[Tham chiếu nguồn và capture đích] --> B[Kiểm tra cùng phạm vi]
    B --> C[So tệp/chunk, khóa, phiên bản và giá trị]
    C --> D{Có chênh?}
    D -->|Không theo các kiểm tra bắt buộc| E[Công bố kèm bằng chứng]
    D -->|Có| F[Phân loại nguyên nhân và ảnh hưởng]
    F --> G[Đọc bù, sửa mapping, chống trùng hoặc làm rõ nguồn]
    G --> H[Đối soát lại phiên bản ứng viên]
    H --> E
```

Có thể có những khác biệt được chấp nhận theo hợp đồng, nhưng chúng cần được ghi và có nghĩa cụ thể. Không thay ngưỡng sau khi thấy lỗi chỉ để lô đạt.

### 11.2. Hành vi khi không đạt

Có thể chặn công bố, giữ phiên bản trước, đánh dấu tạm hoặc công bố phần được phép cùng trạng thái. Lựa chọn tùy sản phẩm và hậu quả lỗi.

Giữ phiên bản cũ giúp đọc được nhưng có thể vi phạm độ mới. Công bố một phần có thể giữ tính kịp thời nhưng không đạt đầy đủ. Người dùng cần biết điều kiện nào còn thiếu; không gọi mọi phương án là sẵn sàng hoàn toàn.

### 11.3. Sửa phải giữ idempotency

Đọc bù O5/O6 không được nạp lại O1–O4 thành đơn mới. Loại O7 phải theo bằng chứng nó ngoài phạm vi, không xóa một dữ liệu hợp lệ của capture khác.

Thay phạm vi hoặc merge theo khóa/phiên bản cần dùng giao thức được đích hỗ trợ. Chạy sửa lại phải không tạo hiệu ứng thêm. Sau sửa, đối soát trên phiên bản ứng viên hoặc snapshot đúng, không trên một bảng đang thay đổi không kiểm soát.

## 12. Bằng chứng và số đo vận hành

Một bản ghi đối soát nên liên kết được:

```text
source_snapshot / source_manifest / source_range
capture_id
 target_snapshot hoặc phiên bản công bố
scope_filters và grain
expected_count, actual_count, covered/missing/unexpected keys
 duplicate/conflict counts
control totals và quy tắc kiểu/đơn vị
validation_version
result, exceptions và hành động xử lý
```

Không cần đưa danh sách khóa nhạy cảm đầy đủ vào log phổ thông. Có thể giữ chi tiết trong nơi được bảo vệ và log tham chiếu để điều tra.

Metric nên tách count thiếu, thừa, trùng, xung đột, không parse và chưa đối soát. Một tỷ lệ đẹp có thể che số tuyệt đối lớn khi dữ liệu tăng. Ngược lại, một vài dòng thiếu có thể rất quan trọng nếu chúng thuộc nhóm có tác động lớn.

Giữ lịch sử kết quả giúp nhận ra xu hướng và điều tra lúc nguồn/logic đổi. Nhưng chính sách lưu giữ áp dụng cho cả báo cáo đối soát và dữ liệu chi tiết của nó.

## 13. Triển khai với Spark, dbt và DataOps

Spark có thể thực hiện anti-join và tổng hợp theo khóa trên dữ liệu lớn. Cần kiểm tra shuffle, skew và số bản ghi đi qua từng bước, đồng thời giữ snapshot/phiên bản đầu vào.

Các kiểm tra dbt có thể kiểm soát duy nhất, không null, quan hệ và truy vấn đối soát được thiết kế. Một test duy nhất hoặc số test đạt không tự chứng minh đầy đủ nếu không có tập kỳ vọng.

Bộ điều phối phải dùng kết quả kiểm tra như điều kiện công bố khi hợp đồng yêu cầu. Chạy kiểm tra rồi bỏ qua các dòng vi phạm chỉ tạo thêm log, chưa bảo vệ sản phẩm.

DataOps quản lý phiên bản kiểm tra, nguồn tham chiếu, ngưỡng và hành vi lỗi. Lineage giúp tìm downstream bị ảnh hưởng, còn metadata phạm vi giúp biết kỳ nào cần tính lại. Khi đổi grain hoặc mapping, các phương trình đối soát cũng cần được xem lại.

## 14. Bài tập thực hành

### 14.1. Đề bài

Dùng đúng S42 và staging ở phần 6. Các câu hỏi:

1. Tính số dòng mỗi bên, số khóa staging duy nhất, tập thiếu, tập thừa và bản sao.
2. Tính tỷ lệ bao phủ khóa kỳ vọng. Vì sao 5/6 và 6/6 đều không đúng cho số đo đó?
3. Tính tổng amount và phân rã chênh lệch.
4. Nếu chỉ bỏ bản sao O4, staging có đạt chưa?
5. Nêu cách sửa phù hợp và số liệu sau sửa, không tự tạo thêm đơn ngoài dữ kiện.
6. Nếu cùng sáu khóa nhưng O1 amount tăng 10 và O2 amount giảm 10, so tổng có phát hiện được không?
7. Nêu ít nhất năm metadata/bằng chứng cần giữ cho lần công bố.
8. Nếu nguồn hiện tại đã khác S42, có được dùng count hiện tại để kết luận capture S42 sai không?

### 14.2. Phần tự đối chiếu

**Câu 1:** Mỗi bên có 6 dòng. Staging có 5 khóa duy nhất. Khóa kỳ vọng đã có O1/O2/O3/O4; thiếu O5/O6; thừa O7; O4 có một dòng dư so grain một dòng/đơn.

**Câu 2:** `4/6 ≈ 66,67%`. 5 khóa staging gồm O7 không kỳ vọng; 6 dòng staging gồm cả bản sao. Mẫu số là 6 khóa nguồn đúng snapshot/phạm vi, tử số là 4 khóa kỳ vọng đã được bao phủ.

**Câu 3:** Nguồn 300, staging 390, chênh +90. Phân rã `+100 O4 duplicate +40 O7 -40 O5 -10 O6 = +90`.

**Câu 4:** Chưa. Bỏ dòng sao O4 còn 5 dòng duy nhất, tổng 290 nhưng vẫn có O7 và thiếu O5/O6. Cả count và tổng còn chưa phản ánh đúng tập kỳ vọng.

**Câu 5:** Theo bằng chứng của fixture, giữ một O4, loại O7 khỏi phạm vi ứng viên S42 và đọc bù O5/O6 từ nguồn/snapshot phù hợp. Kết quả có đúng O1–O6, 6 dòng, tổng 300. Thao tác sửa cần idempotent và kiểm chứng, không tự xóa O7 khỏi mọi sản phẩm khác nếu nó có thể hợp lệ ở phạm vi khác.

**Câu 6:** Không. Tổng chênh bằng 0 nhưng hai giá trị sai. Cần so theo khóa/giá trị hoặc kiểm soát bổ sung có sức phân biệt phù hợp.

**Câu 7:** Snapshot/manifest S42, capture và snapshot đích, bộ lọc/grain/khóa, số lượng và tập chênh, tổng kiểm soát cùng đơn vị, phiên bản validator/logic, kết quả sửa/kiểm tra và mốc công bố. Chi tiết nhạy cảm giữ trong nơi được bảo vệ phù hợp.

**Câu 8:** Không trực tiếp. Phải so cùng S42 hoặc một tham chiếu có cùng nghĩa. Nếu đối soát điều chỉnh với mốc mới, lưu nó thành lần đánh giá khác và giải thích thay đổi, không trộn các mốc.

## 15. Câu hỏi tự kiểm tra

- Một tệp có checksum đúng có thể vẫn thuộc một lô chưa hoàn chỉnh thế nào?
- Số dòng raw và số dòng bảng trạng thái khác nhau có nhất thiết là lỗi không?
- Đúng tập khóa nhưng sai phiên bản cần những kiểm tra nào ngoài count?
- Khi mẫu số kỳ vọng bằng 0, cần chứng minh điều gì trước khi coi lô đầy đủ?
- Lấy mẫu và tổng hash hỗ trợ điều tra ra sao nhưng có những giới hạn nào?
- Vì sao công bố dữ liệu cách ly hoặc phần bị loại vẫn là một quyết định sản phẩm cần trách nhiệm rõ?

Đối soát đáng tin bắt đầu từ tập kỳ vọng và phạm vi so sánh có thể giải thích. Khi số dòng, khóa, phiên bản, giá trị và điều kiện hoàn tất được kiểm tra đúng grain, nhóm có thể tìm nguyên nhân chênh lệch, sửa dữ liệu an toàn và công bố đầu vào với bằng chứng đủ cho mức bảo đảm đã chọn.