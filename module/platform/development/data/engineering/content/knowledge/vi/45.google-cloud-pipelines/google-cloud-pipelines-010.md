# Lập phương án nạp tăng dần với Azure Data Factory và kiểm tra kết quả trên Synapse

## 1. Mục tiêu và phạm vi

Trong chương **Pipeline trên Google Cloud**, bài này là nhánh Azure của tình huống đối chiếu nhiều nền tảng. Ta giữ nguyên nghiệp vụ thanh toán, nhưng thay đường đi dữ liệu bằng Azure Data Factory (ADF), Azure Data Lake Storage Gen2 (ADLS Gen2) và Azure Synapse Analytics. Không suy ra rằng các dịch vụ của ba nhà cung cấp có cùng cơ chế giao dịch hoặc cách tính phí.

Sau bài học, bạn có thể:

- Phân biệt tệp nguồn, trạng thái điều phối, mốc đọc và trạng thái công bố.
- Thiết kế một lần nạp tăng dần có thể phát lại mà không nhân đôi lượt thanh toán.
- Đối soát số lượt, thu, hoàn, phí và thực nhận bằng truy vấn trên Synapse.
- Giải thích cách phục hồi khi dữ liệu đã công bố nhưng ADF không nhận được phản hồi.
- Tách số byte đọc khỏi chi phí lưu trữ, truyền dữ liệu và thời gian máy chạy.

Đây là **bài thiết kế và mô phỏng**, không yêu cầu tạo tài nguyên trả phí. Phương án dưới đây chọn **Synapse dedicated SQL pool** làm kho đích. Không áp dụng nguyên trạng các thao tác ghi bảng nội bộ này cho serverless SQL pool; cần phân biệt hai mô hình trong [bảng khả năng Synapse SQL](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/overview-features).

## 2. Hợp đồng dữ liệu trước khi chọn hoạt động ADF

Tình huống `so-sanh-ba-pipeline` có hai lô của cùng một kỳ thanh toán:

| Lô nguồn | Số lượt | Tổng thu | Tổng hoàn | Tổng phí |
|---|---:|---:|---:|---:|
| A | 80 | 8.000 | 200 | 80 |
| B | 30 | 600 | 0 | 30 |

B được gửi lại một lần. Khóa một lượt là **`(order_id, attempt_no)`**, tức mã đơn và số lần thử. Không dùng riêng mã đơn: một đơn có thể có nhiều lần thử hợp lệ.

Giả định thiết kế được bổ sung cho bài này:

1. A và B có tập khóa lượt không giao nhau; mỗi lô ban đầu không có khóa trùng.
2. Một lượt đã công bố là bất biến trong bài tập. B phát lại có cùng nội dung nghiệp vụ với B gốc.
3. Thu, hoàn và phí đều là số không âm, cùng đơn vị tiền giả định **U**. Dùng `DECIMAL(18,2)`, không dùng số thực dấu phẩy động. U không được mặc định là VND hoặc USD.
4. Kỳ minh họa là `2026-11`, chỉ để đặt đường dẫn và bộ lọc. Đây không phải thời điểm phát sinh được cung cấp bởi hệ thống thật.
5. Nguồn phát hành tệp hoàn chỉnh, sau đó mới phát hành manifest. Manifest là bản kê tệp của một lần giao; không sửa tệp đã kê mà phải tạo bản mới.
6. Chỉ một tiến trình được phép công bố vào bảng đích tại một thời điểm. Chạy thường, chạy lại và backfill cùng đi qua cơ chế xếp hàng này. Độ đúng của thiết kế không dựa vào giả định rằng các thao tác `NOT EXISTS` tự ngăn được mọi cuộc đua.

Nếu hệ thống thật cho phép sửa lượt cũ, xóa dữ liệu hoặc bổ sung hoàn tiền muộn, cần thêm hợp đồng phiên bản, sự kiện điều chỉnh hoặc CDC. Không tự coi bản đến sau là đúng rồi ghi đè dữ liệu thanh toán.

Một bản ghi tối thiểu có:

| Trường | Ý nghĩa |
|---|---|
| `order_id, attempt_no` | Khóa nghiệp vụ của lượt |
| `settlement_period` | Kỳ đối soát |
| `gross_amount, refund_amount, fee_amount` | Các thành phần tiền |
| `row_payload_hash` | Dấu vân tay các trường nghiệp vụ đã chuẩn hóa |
| `source_batch_id` | Mã lô nguồn ổn định, ví dụ A hoặc B |
| `source_uri, payload_hash` | Vị trí tệp và mã kiểm tra nội dung lô |
| `publication_id, model_version` | Lần công bố và phiên bản logic xử lý |

Hash hàng phải bỏ các trường thay đổi theo lần chạy như thời gian nạp và ADF run ID. Cùng một lượt nhận lại phải cho cùng hash sau chuẩn hóa. Hash lô cần được xác minh theo một quy tắc cố định, chẳng hạn SHA-256 của tệp gốc bất biến; nếu nguồn đóng gói lại tệp thì cần thêm dấu vân tay nội dung chuẩn hóa để nhận biết cùng nghiệp vụ.

## 3. Kiến trúc và nơi giữ trạng thái

```mermaid
flowchart LR
    P["Nguồn thanh toán: A, B, B phát lại"] --> R["ADLS Gen2: raw bất biến và manifest"]
    R --> D["ADF: chọn manifest theo mốc đọc"]
    C["Synapse ctl.checkpoint"] --> D
    D --> CP["Copy activity"]
    CP --> S["Synapse staging: riêng theo run_id"]
    S --> V["Kiểm tra schema, khóa, tiền và hash"]
    V --> T["Thủ tục công bố trong dedicated SQL pool"]
    T --> F["dbo.payment_attempt"]
    T --> L["ctl.batch_publication và ctl.ingestion_receipt"]
    T --> C
    F --> Q["View/truy vấn đối soát theo kỳ"]
    L --> Q
    V --> E["Chặn công bố nếu dữ liệu sai"]
```

Đây là sơ đồ logic của phương án, không phải cam kết rằng ADF tự tạo các bảng điều khiển hoặc tự cung cấp tính đúng một lần.

| Thành phần | Nơi lưu trong phương án | Vai trò |
|---|---|---|
| Tệp nguồn và manifest | ADLS Gen2 | Bằng chứng đầu vào có thể đọc lại |
| Dữ liệu đang nạp | Bảng `stg.payment_attempt` trong dedicated SQL pool | Cách ly lần chạy; chưa cho người dùng đọc |
| Mốc đọc bền vững | `ctl.checkpoint` trong cùng dedicated SQL pool | Số thứ tự manifest đã xử lý liên tục |
| Lịch sử công bố lô | `ctl.batch_publication` trong cùng pool | Lô nào, hash nào và phiên bản nào đã được chấp nhận |
| Biên nhận từng lần giao | `ctl.ingestion_receipt` trong cùng pool | Phân biệt giao mới, phát lại và kết quả công bố |
| Run ID, thời lượng, lỗi hoạt động | Lịch sử chạy ADF và nhật ký vận hành | Chẩn đoán; không thay mốc đọc nghiệp vụ |
| Dữ liệu được tiêu thụ | `dbo.payment_attempt` và view đối soát được cấp quyền | Chỉ đọc dữ liệu đã commit |

Giữ dữ liệu đích, biên nhận và checkpoint trong cùng cơ sở dữ liệu giúp đặt chúng trong một giao dịch công bố. Không cần giả định một giao dịch phân tán bao trùm ADLS, ADF và Synapse.

ADF có thể dùng Copy activity để nạp vào Synapse; connector hỗ trợ nhiều cách nạp, trong đó có COPY statement. Phương án chọn đường nạp phù hợp từ ADLS vào staging, sau khi kiểm tra định dạng và quyền truy cập theo [tài liệu connector Synapse của ADF](https://learn.microsoft.com/en-us/azure/data-factory/connector-azure-sql-data-warehouse). Không ghi thẳng dữ liệu chưa kiểm tra vào bảng phục vụ báo cáo.

## 4. Mốc đọc cho nguồn tệp

Mẫu watermark phổ biến là đọc phần thay đổi giữa mốc cũ và mốc mới, rồi cập nhật mốc sau khi nạp thành công. Đây là mô hình được trình bày trong [hướng dẫn nạp tăng dần của ADF](https://learn.microsoft.com/en-us/azure/data-factory/tutorial-incremental-copy-overview). Với nguồn tệp của bài này, ta **tự thiết kế nhật ký manifest có thứ tự**, không giả định mọi thư mục đều sẵn có watermark đáng tin cậy.

Ví dụ đường dẫn giả định:

```text
abfss://raw@<storage-account>.dfs.core.windows.net/payments/
  settlement_period=2026-11/batch=A/part-000.parquet
  settlement_period=2026-11/batch=B/part-000.parquet
  manifests/source_seq=100.json
  manifests/source_seq=101.json
  manifests/source_seq=102.json
```

Các tên này là ví dụ thiết kế, không phải tài nguyên đã tồn tại. Manifest chứa mã nguồn, số thứ tự, mã lô, danh sách tệp chính xác, hash, schema version và tổng kiểm soát. Không đọc một wildcard bao gồm cả thư mục đang được nguồn ghi tiếp.

| `source_seq` | `source_batch_id` | Nội dung được tham chiếu | Mục đích |
|---:|---|---|---|
| 100 | A | Tệp A, hash A | Giao A lần đầu |
| 101 | B | Tệp B, hash B | Giao B lần đầu |
| 102 | B | Cùng nội dung B, hash B | Một lần phát lại B |

Đặt checkpoint ban đầu là 99. Mỗi lần chạy chốt một cận trên `new_seq` của danh sách manifest đã phát hành đầy đủ, rồi xử lý:

```text
old_seq < source_seq <= new_seq
```

Checkpoint chỉ tăng qua một dải liên tục đã xử lý thành công. Có manifest 102 nhưng thiếu 101 thì chờ hoặc báo lỗi nguồn, không nhảy thẳng lên 102. File của kỳ cũ đến muộn vẫn có manifest mới nên không bị bỏ qua chỉ vì kỳ nghiệp vụ đã cũ.

`LastModified` có thể giúp tìm ứng viên, nhưng không phải bằng chứng rằng đã đọc đủ: tệp có thể đến muộn, bị ghi đè hoặc có cùng dấu thời gian. Nếu nguồn không bảo đảm được nhật ký thứ tự, phải dùng sổ đăng ký tệp kèm định danh nội dung và quét đối chiếu định kỳ, thay vì tự đặt watermark bằng thời gian hiện tại.

## 5. Ba định danh phục vụ ba câu hỏi khác nhau

| Định danh | Câu hỏi trả lời | Vì sao không dùng thay nhau? |
|---|---|---|
| `source_seq` | Đã xử lý đến lần giao nào? | B phát lại có thể là lần giao mới 102 |
| `source_batch_id + payload_hash` | Đây có phải nội dung lô đã nhận? | Giữ B ổn định dù ADF chạy lại bằng run ID khác |
| `order_id + attempt_no` | Lượt nghiệp vụ này đã có trong bảng chưa? | Hai lô khác mã vẫn có thể chứa cùng một lượt |

Khóa tra cứu công bố có thêm phạm vi nguồn và kỳ: `(source_id, settlement_period, source_batch_id)`; hash là giá trị cần so sánh, không phải cách cho phép hai nội dung khác nhau cùng mang mã B. Trong bài này chỉ có một nguồn.

Quy tắc xử lý:

- Cùng mã lô và cùng hash: phát lại, không cộng thêm lượt hoặc tiền.
- Cùng mã lô nhưng khác hash: xung đột, dừng và đối chiếu với nguồn.
- Khác mã lô nhưng cùng khóa lượt, cùng hash hàng: bỏ phần lượt đã có theo chính sách chống trùng.
- Cùng khóa lượt nhưng khác hash hàng: cách ly để xử lý điều chỉnh có chủ đích; không tự chọn hàng cuối.
- Cùng nội dung nhưng run ID mới: vẫn là cùng nghiệp vụ, không trở thành lô mới.

Trong dedicated SQL pool, khai báo khóa chính hoặc UNIQUE có dạng không được thực thi; nó không tự loại bản ghi trùng. Cần kiểm thử tính duy nhất và kiểm soát bên ghi theo [tài liệu ràng buộc bảng của Microsoft](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/sql-data-warehouse-table-constraints). Với bài nhỏ, có thể chưa khai báo các ràng buộc tối ưu hóa này để tránh đưa cho bộ tối ưu một giả định chưa được chứng minh.

## 6. Trình tự một pipeline ADF

### Bước 1: Đọc trạng thái và chọn đầu vào

Dùng Lookup hoặc truy vấn thích hợp để lấy `old_seq` từ `ctl.checkpoint`. Đọc các manifest hoàn chỉnh và chốt `new_seq`. Lưu tập manifest được chọn cùng lần chạy; manifest xuất hiện sau đó thuộc lần chạy sau.

Pipeline nhận các tham số như `source_id`, `target_period`, `model_version` và chế độ kiểm tra. Không lấy run ID thay cho mã lô nguồn.

### Bước 2: Nạp staging có thể làm lại

Copy activity đọc đúng các URI trong manifest. Staging phải có `run_id` hoặc một định danh phiên nạp để không trộn dữ liệu hai lần chạy.

Nếu Copy thất bại giữa chừng, chỉ làm sạch phần staging thuộc phiên đó rồi nạp lại, hoặc tạo phiên staging mới. Không xóa dữ liệu đã công bố. Không giả định retry một hoạt động Copy luôn tự xử lý các hàng đã ghi một phần.

### Bước 3: Kiểm tra trước công bố

Các cổng kiểm tra tối thiểu:

- Đủ tệp, đúng hash và schema version được chấp nhận.
- Không thiếu mã đơn, số lần thử hoặc kỳ.
- Các số tiền chuyển được sang kiểu decimal, không bị âm ngoài hợp đồng.
- Sau chuẩn hóa chỉ còn một hàng hợp lệ trên mỗi khóa lượt.
- Tổng hàng, thu, hoàn và phí khớp tổng kiểm soát của manifest.
- Không có xung đột cùng khóa nhưng khác nội dung với dữ liệu đã công bố.

Nếu staging chứa các bản sao giống nhau do thử nạp lại, có thể rút về một bản theo khóa và hash. Nếu có hai nội dung khác nhau cho cùng khóa, không dùng `DISTINCT` hoặc `ROW_NUMBER` để che lỗi bằng cách chọn tùy ý.

### Bước 4: Công bố theo giao dịch

Thủ tục công bố nhận staging đã được kiểm tra, xử lý từng manifest theo thứ tự. Thuật toán sau là **mã giả**, không phải script T-SQL có thể sao chép để triển khai ngay:

```text
yêu cầu: một writer duy nhất; staging của run đã đóng băng

bắt đầu giao dịch trong dedicated SQL pool
    kiểm tra checkpoint và biên nhận hiện tại

    nếu source_seq đã có biên nhận thành công:
        xác minh hash khớp; trả về kết quả đã có
    ngược lại:
        yêu cầu source_seq là số tiếp theo của checkpoint
        tra batch_publication theo nguồn + kỳ + mã lô

        nếu lô đã công bố:
            hash phải giống; không thêm fact
            ghi receipt loại REPLAY trỏ tới publication cũ
        nếu lô chưa công bố:
            chặn mọi xung đột khóa hoặc hash
            thêm các lượt chưa có vào fact
            ghi batch_publication kèm tổng kiểm soát
            ghi receipt loại NEW trỏ tới publication vừa tạo

        cập nhật checkpoint tới source_seq
commit
```

Bảng staging và bảng điều khiển được chuẩn bị trước; không đặt việc tạo đối tượng vào giao dịch dữ liệu của mã giả. Với lô lớn, cần kiểm tra giới hạn giao dịch theo phân phối và chiến lược công bố theo phiên bản thay vì mặc nhiên gói mọi dữ liệu vào một giao dịch khổng lồ.

Dedicated SQL pool hỗ trợ giao dịch ACID nhưng mặc định dùng READ UNCOMMITTED. Phương án yêu cầu cấu hình READ COMMITTED SNAPSHOT phù hợp để người đọc không thấy dữ liệu chưa commit. Khi giao dịch lỗi, rollback trước khi kiểm tra lại trạng thái. Chi tiết và giới hạn cần đối chiếu trong [hướng dẫn giao dịch dedicated SQL pool](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/develop-transactions).

### Bước 5: Xác minh và kết thúc

Sau commit, đọc lại receipt, checkpoint và bảng đối soát. Ghi ADF run ID, URI nguồn, hash, model version và publication ID vào nhật ký để truy ngược nguồn gốc.

**Mốc nghiệp vụ tăng trong giao dịch công bố**, không phải ngay sau Copy success. ADF có thể vẫn ghi nhận run lỗi nếu mất phản hồi; việc đó không làm dữ liệu đã commit trở thành dữ liệu chưa nạp.

## 7. Truy vấn kiểm tra trên Synapse

Các truy vấn dưới đây giả định bảng đã có các cột nêu trên. Đây là mẫu để chạy trong môi trường học tập được cho phép; bài thiết kế không thực thi chúng trên dịch vụ thật.

### Kiểm tra trùng khóa

```sql
SELECT
    order_id,
    attempt_no,
    COUNT_BIG(*) AS copies
FROM dbo.payment_attempt
GROUP BY order_id, attempt_no
HAVING COUNT_BIG(*) > 1;
```

Kết quả đạt yêu cầu là không có hàng. Kiểm tra cả đích, không chỉ staging.

### Đối soát kỳ đã công bố

```sql
SELECT
    settlement_period,
    COUNT_BIG(*) AS attempt_count,
    SUM(gross_amount) AS gross_amount,
    SUM(refund_amount) AS refund_amount,
    SUM(fee_amount) AS fee_amount,
    SUM(gross_amount - refund_amount - fee_amount) AS net_amount
FROM dbo.payment_attempt
WHERE settlement_period = '2026-11'
GROUP BY settlement_period;
```

Công thức nghiệp vụ là:

```text
thực nhận = tổng thu - tổng hoàn - tổng phí
```

Không lấy số lượt Copy activity báo đã đọc thay cho số lượt nghiệp vụ cuối cùng. Sau phát lại, hệ thống có thể đọc thêm 30 hàng nhưng số lượt trong bảng đích không được tăng.

### Đọc dấu vết công bố

```sql
SELECT
    source_seq,
    source_batch_id,
    receipt_type,
    publication_id,
    payload_hash
FROM ctl.ingestion_receipt
WHERE source_id = 'payments-demo'
ORDER BY source_seq;
```

Receipt 101 và 102 phải cùng trỏ tới lần công bố của B. Truy vấn riêng `ctl.checkpoint` phải cho thấy mốc xử lý đã bao gồm lần giao 102. Các tên bảng điều khiển là thiết kế của bài, không phải bảng hệ thống có sẵn của Synapse.

Một câu truy vấn đối soát duy nhất giúp các chỉ tiêu cùng đọc một trạng thái nhất quán. Nếu dùng nhiều truy vấn độc lập trong lúc có lô mới commit, cần cố định phiên bản kết quả hoặc tạm dừng công bố khi chụp bộ bằng chứng.

## 8. Khi mất phản hồi sau công bố

Giả sử B đã commit, fact có đủ dữ liệu, receipt 101 và checkpoint 101 đã được ghi, nhưng kết nối bị ngắt trước khi ADF nhận phản hồi.

Không kết luận thất bại chỉ từ trạng thái hoạt động. Trình tự phục hồi:

1. Kết nối lại và tra receipt bằng `source_id + source_seq`.
2. Nếu receipt thành công tồn tại và hash đúng, đối chiếu publication, rồi xác nhận lần giao đã hoàn thành. Không append B lần nữa.
3. Nếu chưa có receipt, xác định lệnh cũ đã kết thúc hoặc rollback hoàn toàn. Một lệnh còn chạy không được coi là chưa commit chỉ vì lần đọc kiểm tra chưa thấy kết quả.
4. Khi chắc chắn lệnh cũ đã kết thúc mà không công bố, nạp lại staging nếu cần rồi chạy lại thủ tục với cùng mã lô và hash.
5. Nếu phát hiện trạng thái không khớp giữa fact, ledger và checkpoint, dừng công bố để điều tra, không tự nâng watermark nhằm làm pipeline xanh.

Việc nguồn **gửi B lại dưới manifest 102** khác với ADF **thử lại manifest 101**:

| Trường hợp | Biên nhận | Dữ liệu nghiệp vụ mới | Mốc cuối |
|---|---|---:|---:|
| Thử lại 101 sau commit, mất phản hồi | Dùng lại receipt 101 | 0 lượt | 101 |
| Nguồn giao B lại thành manifest 102 | Tạo receipt 102 loại REPLAY | 0 lượt | 102 |
| 101 chưa commit, đã rollback | Tạo receipt 101 khi chạy lại thành công | 30 lượt nếu B chưa có | 101 |

Mô hình này cho phép thực thi ít nhất một lần nhưng giữ hiệu ứng nghiệp vụ lặp an toàn. Nó không phải lời hứa rằng mạng, ADF và kho dữ liệu cùng cung cấp một cơ chế “exactly once” tự động.

## 9. Vận hành và giới hạn mở rộng

- **Quyền truy cập:** tách quyền đọc raw, ghi staging, công bố và đọc báo cáo. Ưu tiên danh tính được quản lý khi connector hỗ trợ; không nhúng khóa hoặc token vào manifest, mã nguồn hay nhật ký.
- **Chất lượng:** lưu số hàng đầu vào, hợp lệ, bị trùng, xung đột, được thêm và được công bố. Sai lệch tiền phải chặn trước commit.
- **Theo dõi nguồn gốc:** từ một lượt trong fact phải tìm được lô, tệp, hash, phiên bản biến đổi và lần chạy xử lý nó.
- **Cảnh báo:** checkpoint đứng yên, thiếu manifest giữa dải, hash đổi dưới cùng batch ID và dữ liệu xung đột cần có đường xử lý riêng.
- **Backfill:** đọc lại dữ liệu kỳ cũ không được đặt lại checkpoint chạy thường một cách tùy tiện; vẫn phải qua cùng cổng chống trùng và hàng đợi công bố.
- **Lưu giữ:** chỉ dọn staging của run đã xác định kết quả. Giữ raw, manifest và receipt đủ lâu để điều tra, theo chính sách dữ liệu được phê duyệt.
- **DataOps:** kiểm thử hợp đồng và logic đối soát trong quy trình phát hành. Có thể dùng dbt để tổ chức kiểm thử SQL hoặc Spark cho bước chuẩn hóa lớn khi phù hợp, nhưng không lấy checkpoint của một công cụ khác làm thay bằng chứng công bố trong thiết kế này.

Nếu cần nhiều writer đồng thời, phải thiết kế thêm khóa và cơ chế chặn writer cũ ở nơi đích, hoặc thay bằng kiến trúc công bố phiên bản có kiểm soát. Chỉ tăng concurrency của ADF mà giữ thuật toán kiểm tra-rồi-thêm như trên là chưa đủ an toàn.

## 10. Bài tính dung lượng và chi phí

Giữ nguyên số liệu giả lập của tình huống: mỗi truy vấn đọc 12 GiB khi đọc cả kỳ, hoặc 3 GiB khi lọc đúng phân vùng. Có 20 lượt giống nhau:

| Cách đọc giả lập | Một lượt | 20 lượt |
|---|---:|---:|
| Đọc cả kỳ | 12 GiB | 240 GiB |
| Lọc đúng phân vùng | 3 GiB | 60 GiB |
| Chênh lệch | 9 GiB | 180 GiB |

Một GiB là `2^30` byte. Đây là **mức đọc giả lập**, không phải kết quả đã đo trên 110 lượt nhỏ của bộ dữ liệu. Có bộ lọc theo kỳ không tự chứng minh đã giảm đúng số byte này; còn phụ thuộc định dạng, tổ chức dữ liệu và kế hoạch thực thi.

Không dùng chênh lệch trên để suy ra phần trăm giảm hóa đơn. Dedicated SQL pool trong phương án có mô hình compute và storage riêng, không thể lấy đơn giá đọc của serverless SQL pool để tính thay. Tham khảo đúng mục dịch vụ tại [bảng giá Synapse](https://azure.microsoft.com/en-us/pricing/details/synapse-analytics/).

Sổ giả định cho bản thiết kế chưa triển khai:

| Khoản | Giả định hoặc cách ghi |
|---|---|
| Vùng | ADLS, ADF runtime và Synapse cùng Southeast Asia; phải kiểm tra lại khả năng triển khai thực tế |
| Tiền tệ báo giá | USD để so sánh, tách với đơn vị tiền nghiệp vụ U |
| Ngày tham khảo trang giá | 16/12/2026; chưa chốt đơn giá, cấu hình hoặc ưu đãi hợp đồng |
| Dung lượng đọc | 240 và 60 GiB trong bài tính giả lập |
| Truyền giữa vùng | 0 GiB theo giả định cùng vùng, không suy ra mọi phí mạng bằng 0 |
| Dung lượng lưu | Chưa đo; ghi riêng raw, staging, đích và thời gian lưu |
| Thời gian chạy | Chưa đo; ghi thời gian runtime nạp và thời gian pool hoạt động theo cấu hình |
| Các khoản khác | Hoạt động điều phối, số phép lưu trữ, giám sát và mạng theo cấu hình thực tế |

Khi lập dự toán, bổ sung dung lượng lưu theo thời gian và cấu hình compute cụ thể, đồng thời xem [bảng giá Data Factory](https://azure.microsoft.com/en-us/pricing/details/data-factory/data-pipeline/). Không thay “chưa đo” bằng số 0. Không cần bật tài nguyên để hoàn thành bảng giả định.

## 11. Bài thực hành: hoàn thiện nhánh Azure

### Đề bài

Dùng đúng hai lô A, B ở phần 2 và lần phát lại B. Hoàn thiện phần Azure của bộ thiết kế `so-sanh-ba-pipeline`; không cần sao chép lại các sơ đồ Google Cloud và AWS trong bài này.

Nộp:

1. Một sơ đồ Azure thể hiện nguồn tệp, ADLS, các hoạt động ADF, staging, đích truy vấn Synapse và vị trí lưu checkpoint.
2. Hợp đồng manifest có A=100, B=101, B phát lại=102 hoặc một cách đánh số tương đương có giải thích.
3. Bảng đối soát sau A, sau B và sau lần phát lại.
4. Kịch bản mất phản hồi sau commit của B, nêu khóa tra cứu kết quả và điều kiện được phép chạy lại.
5. Bảng dung lượng đọc cùng các giả định vùng, đơn vị, ngày tham khảo giá; ghi riêng truyền giữa vùng, lưu trữ và thời gian máy chạy.

Có thể mô phỏng các bảng trên giấy hoặc bằng công cụ cục bộ. Nếu cần tạo dữ liệu hàng để tự kiểm tra, một fixture hợp lệ là:

- A gồm các mã đơn `A001` đến `A080`, `attempt_no=1`; mỗi hàng thu 100 U, hoàn 2,50 U và phí 1 U.
- B gồm `B001` đến `B030`, `attempt_no=1`; mỗi hàng thu 20 U, hoàn 0 U và phí 1 U.
- B phát lại là bản sao đúng các hàng B, không đổi khóa hoặc số tiền.

Đây chỉ là cách phân bổ giả lập phù hợp tổng đã cho, không phải phân bổ duy nhất hay dữ liệu thanh toán thật.

### Tiêu chí đạt

- Chỉ có 110 khóa lượt sau khi hoàn tất mọi lần giao.
- B phát lại được ghi nhận trong lịch sử xử lý nhưng không làm tăng fact hoặc tiền.
- Checkpoint không tăng nếu kiểm tra dữ liệu thất bại hoặc giao dịch rollback.
- Sau mất phản hồi, người thực hiện tìm được kết quả đã commit trước khi thử ghi lại.
- Có câu truy vấn chứng minh số lượt, tổng tiền và không trùng khóa.
- Không đánh đồng số byte đọc giảm với tỷ lệ hóa đơn giảm.

## 12. Tự đối chiếu sau khi làm

### Kết quả tiền và lượt

| Trạng thái tích lũy đã công bố | Số lượt | Thu | Hoàn | Phí | Thực nhận |
|---|---:|---:|---:|---:|---:|
| Sau A | 80 | 8.000 | 200 | 80 | 7.720 |
| Sau A và B | 110 | 8.600 | 200 | 110 | 8.290 |
| Sau A, B và B phát lại | 110 | 8.600 | 200 | 110 | 8.290 |

Phép tính:

```text
A:             8.000 - 200 - 80 = 7.720 U
B tăng thêm:     600 -   0 - 30 =   570 U
A + B:         7.720 + 570      = 8.290 U
B phát lại:       0 lượt mới,      0 U thực nhận mới
```

Nếu kết quả là 140 lượt hoặc 8.860 U, B đã bị cộng hai lần. Nếu có 110 lượt nhưng số tiền vẫn sai, kiểm tra việc cộng trùng bảng tổng hợp, kiểu dữ liệu tiền và phép nối đã nhân số hàng.

### Kết quả trạng thái

Theo cách đánh số minh họa, checkpoint tiến `99 → 100 → 101 → 102`. Có hai lần công bố lô nghiệp vụ A và B, nhưng ba receipt cho ba lần giao. Receipt 102 trỏ về publication của B và mang loại REPLAY.

Khi chỉ thử lại manifest 101 sau mất phản hồi, không tạo thêm lần công bố B hoặc receipt nghiệp vụ trùng. Nếu dữ liệu và trạng thái được commit cùng nhau, việc tra receipt giúp phân biệt “đã công bố nhưng chưa nhận phản hồi” với “chưa công bố”.

**Điểm cốt lõi:** nạp tăng dần cần một hợp đồng trạng thái bền vững, khóa nghiệp vụ ổn định và bước công bố có thể xác minh. Copy thành công mới là một bước chuyển dữ liệu, chưa đủ chứng minh kết quả đối soát đúng.
