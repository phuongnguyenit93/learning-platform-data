# Quản lý unique key, dữ liệu trễ và thay đổi schema khi chạy tăng dần

Một incremental model trong dbt phải quyết định ít nhất ba việc: hàng nguồn nào cần đọc, hàng đích nào được thay và cấu trúc đầu ra được thay đổi thế nào. `unique_key`, bộ lọc tăng dần và `on_schema_change` hỗ trợ các phần khác nhau của bài toán; không có một cấu hình đơn lẻ tự giải quyết cả ba.

Một model có thể ghi đúng theo unique key nhưng bỏ mất sự kiện có ngày nghiệp vụ cũ. Nó cũng có thể thêm cột mới vào bảng đích mà không tính lại giá trị cột đó cho lịch sử. Khi retry hoặc có hai writer, một bản cũ còn có thể ghi đè phiên bản mới nếu phép ghi không kiểm tra thẩm quyền dữ liệu.

Bài học thiết kế một model tăng dần từ log thay đổi có version, sau đó phân tích dữ liệu đến muộn và một lần mở rộng schema. Các bảng, SQL và cấu hình là ví dụ học tập, không phải dự án đã được tạo hoặc các thao tác dbt đã thực thi. Ví dụ giả định adapter và nền tảng hỗ trợ chiến lược merge cùng các cấu hình được nêu; phải xác nhận khả năng thực tế của tổ hợp sử dụng trước khi áp dụng.

## 1. Tách các trách nhiệm trong một incremental model

| Thành phần | Vai trò | Điều nó không tự chứng minh |
|---|---|---|
| Grain | Một hàng đích đại diện cho gì | Khóa nguồn đã đủ hoặc dữ liệu không lặp |
| `unique_key` | Khóa dùng để khớp hàng theo chiến lược incremental hỗ trợ | Database có unique constraint hoặc version mới luôn thắng |
| Bộ lọc nguồn | Phạm vi thay đổi được model đọc trong lần chạy | Mọi dữ liệu muộn/xóa ngoài phạm vi đều được phát hiện |
| Version và quy tắc payload | Bản trạng thái nào được phép thay đích | Phép kiểm tra và ghi đã nguyên tử khi có cạnh tranh |
| `on_schema_change` | Cách xử lý khác biệt schema đầu ra theo khả năng adapter | Dữ liệu lịch sử đã được backfill hoặc ý nghĩa metric vẫn giữ nguyên |
| Giao thức run/công bố | Khi nào đầu ra và tiến độ được coi hoàn tất | Mọi consumer đã đọc cùng một snapshot nếu chưa có cơ chế tương ứng |

Thiết kế nên ghi rõ từng trách nhiệm thay vì chỉ có một đoạn config đầu file. Khi kết quả sai, cách phân tách này giúp biết cần sửa phạm vi đọc, key, version hay kế hoạch migration.

### 1.1. Grain quyết định ý nghĩa unique key

Một bảng sự kiện bất biến có thể dùng `(source_system, event_id)` để giữ một sự kiện logic. Một bảng trạng thái đơn hàng hiện tại có thể dùng `(source_system, order_id)`. Một aggregate ngày cần các chiều nhóm và ngày theo định nghĩa metric.

Cùng tên ID không có nghĩa cùng grain. Nếu bảng cần giữ mọi phiên bản của một sự kiện, key chỉ có Event ID sẽ làm các phiên bản ghi đè nhau. Nếu bảng chỉ cần trạng thái mới nhất mà thêm version vào unique key, mỗi phiên bản có thể thành một hàng đích riêng thay vì cập nhật hàng cũ.

Trong bài, grain đích là **một ảnh giá trị có thẩm quyền hiện tại cho mỗi source/Event ID**. Version được lưu để so mới/cũ, nhưng không nằm trong unique key của bảng current-state này.

### 1.2. Khóa phải ổn định và không thiếu

Nếu Event ID chỉ duy nhất trong từng nguồn, giữ source namespace. Nếu thành phần key null, phép khớp có thể không hoạt động như mong muốn và tạo thêm hàng ở một số chiến lược/nền tảng.

Không đổi key theo attempt ID, thời điểm xử lý hoặc run ID. Một retry cùng sự kiện không được biến thành một business key mới.

Nếu dùng surrogate key từ các cột, cần cách chuẩn hóa và mã hóa rõ, phân biệt null/chuỗi rỗng và không tạo va chạm do nối chuỗi nhập nhằng. Băm không thay việc hiểu grain hoặc xử lý xung đột payload.

### 1.3. Cấu hình không tự cưỡng chế dữ liệu duy nhất

`unique_key` phục vụ logic khớp của materialization/strategy sử dụng nó. Nó không tự có nghĩa database tạo primary key hoặc unique constraint trên mọi nền tảng.

Candidate vẫn cần tối đa một quyết định cho mỗi key trước khi ghi. Target cũng cần được kiểm uniqueness; nếu đã có hai hàng cùng key, merge có thể lỗi hoặc tạo kết quả không tương ứng hợp đồng.

Không xem việc model chạy xong là bằng chứng key duy nhất. Cần kiểm tra khóa bắt buộc, trùng và tập key thiếu/thừa theo phạm vi được công bố.

## 2. Bộ dữ liệu thực hành

Nguồn `checkout` có log thay đổi bất biến với `change_seq`. Bài cho bảo đảm: end position được xác nhận đánh dấu một prefix đầy đủ, không có seq thấp hơn end xuất hiện muộn sau đó. Không suy bảo đảm này chỉ từ việc một cột database tự tăng.

Mỗi sự kiện có `event_version` số nguyên tăng theo `(source_system, event_id)`. Mỗi hàng là ảnh thay thế của sự kiện, không phải delta amount. Cùng key/version phải có cùng nội dung nghiệp vụ; payload khác là xung đột cần giải quyết.

Mọi ngày nghiệp vụ là ngày UTC năm 2026. Amount có kiểu số chính xác, dùng một đơn vị học tập chung và không chỉ định loại tiền. Không có delete, hoàn tiền hoặc đổi ngày nghiệp vụ trong fixture chính.

### 2.1. Target trước lần chạy

Bảng đích đang có:

| Event | Version | Event date UTC | Amount | Change seq đã áp dụng |
|---|---:|---|---:|---:|
| E1 | 1 | 2026-05-01 | 100 | 10 |
| E2 | 1 | 2026-05-02 | 60 | 11 |
| E3 | 1 | 2026-05-03 | 40 | 12 |

Source system của cả ba là checkout. Tổng amount hiện tại là 200. Tiến độ đọc kế tiếp đã xác nhận là 13.

Schema target cũ chưa có `sales_channel`. Ba bản khởi tạo seq 10–12 vẫn được giữ trong kho log đầy đủ của bài, nên có thể dựng lại target từ đầu khi cần đối chiếu full refresh.

### 2.2. Thay đổi mới và schema v2

Chốt lần chạy tại end position 20, nên đọc `[13,20)`:

| Seq | Event | Version | Event date UTC | Amount | Sales channel | Schema nguồn |
|---:|---|---:|---|---:|---|---|
| 13 | E4 | 1 | 2026-05-01 | 30 | Chưa cung cấp | v1 |
| 14 | E2 | 2 | 2026-05-02 | 70 | Chưa cung cấp | v1 |
| 15 | E4 | 1 | 2026-05-01 | 30 | Chưa cung cấp | v1 |
| 16 | E1 | 2 | 2026-05-01 | 90 | Chưa cung cấp | v1 |
| 17 | E2 | 1 | 2026-05-02 | 60 | Chưa cung cấp | v1 |
| 18 | E5 | 1 | 2026-05-04 | 50 | APP | v2 |
| 19 | E3 | 2 | 2026-05-03 | 45 | WEB | v2 |

Seq 15 lặp cùng trạng thái E4 ở seq 13. Seq 17 ở vị trí log mới nhưng mang version cũ của E2. Không được lấy dòng cuối theo seq làm state mới nhất nếu thẩm quyền đã được xác định bằng version nghiệp vụ.

Schema v2 bổ sung thuộc tính nullable `sales_channel`. Staging của ví dụ đã được nâng cấp để tạo cột typed này: bản v1 không có trường được biểu diễn null, bản v2 trả giá trị nguồn đã cung cấp. Không suy APP/WEB cho những sự kiện cũ chưa có dữ kiện.

Việc thay staging/reader để hiểu v1/v2 là một trách nhiệm riêng. `on_schema_change` của model đích không tự sửa một câu SELECT nguồn đang tham chiếu cột chưa tồn tại hoặc một parser chưa hiểu schema mới.

### 2.3. Đề tự thực hành

Trước khi xem các phần đối chiếu, hãy:

1. Xác định grain/unique key và tập Event ID bị ảnh hưởng.
2. Chọn version có thẩm quyền của mỗi key trong batch, kiểm tra cùng version/cùng payload trước khi rút gọn.
3. Tính state cuối, số hàng và tổng amount theo từng event date.
4. Chỉ ra thay đổi nào bị bỏ nếu chỉ quét ngày từ 2026-05-02 trở đi.
5. Nêu kế hoạch thêm sales_channel mà không tuyên bố lịch sử đã được điền đầy đủ.
6. Phân tích retry sau khi target đã ghi nhưng tiến độ vẫn 13.

Input snapshot, version logic và reference dependencies cần được giữ cố định khi so kết quả incremental với full refresh. Không cộng output của hai phép tính cùng phạm vi như hai tập sự kiện độc lập.

## 3. Dùng is_incremental đúng ý nghĩa

### 3.1. Hai nhánh phải đều tạo SQL hợp lệ

Trong cách dùng thông dụng, `is_incremental()` nhận biết ngữ cảnh chạy incremental khi model được cấu hình incremental, relation đích phù hợp đã tồn tại và lần chạy không yêu cầu full refresh. Cần xem thêm cấu hình/override và hành vi của môi trường cụ thể khi triển khai.

Hàm này hỗ trợ chọn nhánh SQL, không tự cung cấp một cursor đúng, version hoặc policy dữ liệu muộn.

```sql
SELECT ...
FROM {{ ref('stg_checkout__event_changes') }}
WHERE change_seq < {{ var('source_end_next_seq') }}
{% if is_incremental() %}
  AND change_seq >= {{ var('source_start_next_seq') }}
{% endif %}
```

Ví dụ giả định hai var là số nguyên hợp lệ từ manifest điều phối được kiểm soát, không phải chuỗi SQL tùy ý. Trong lần incremental, start/end là 13 và 20. Nhánh dựng lại bỏ điều kiện start để đọc đủ log đang được giữ trước cùng end 20.

Không đặt một tham chiếu vô điều kiện tới `{{ this }}` nếu relation chưa tồn tại ở lần tạo đầu. Cũng không để bỏ một khối Jinja làm SQL thiếu WHERE hoặc còn AND không có điều kiện phía trước.

### 3.2. Mốc nguồn khác event time

`change_seq` tìm thay đổi mới được nguồn cung cấp; `event_date` quyết định ngày nghiệp vụ. E4 và bản sửa E1 thuộc ngày 01-05 nhưng mới với lần đọc `[13,20)`.

Lọc theo max event date của target không thể chứng minh những sự kiện cũ về nghiệp vụ đã được nhận hết. Một lookback có thể giảm rủi ro trong phạm vi giới hạn, nhưng không thay bảo đảm của nguồn về những thay đổi tới muộn ngoài cửa sổ đó.

Nếu nguồn không có log/prefix ổn định như fixture, cần thiết kế cursor tương ứng, gồm timestamp bằng nhau, commit muộn, xóa và snapshot nhất quán. Không đổi tên `updated_at` thành change_seq rồi áp nguyên kết luận của bài.

### 3.3. Biên được chốt ở đâu?

Manifest điều phối giữ start/end và trạng thái run. Không tự lấy MAX(change_seq) từ các hàng vừa ghi làm bằng chứng mọi phần trước đó đã được giải quyết: model có thể bỏ bản cũ không tạo hàng, hoặc ghi thất bại một phần.

Mốc 20 chỉ được xác nhận sau các trách nhiệm bắt buộc đã được bảo vệ theo giao thức. Nếu raw và serving có tiến độ riêng, đặt tên và cơ chế chuyển trách nhiệm rõ thay vì dùng một watermark chung cho mọi stage.
## 4. Chuẩn bị candidate có một hàng mỗi unique key

### 4.1. Kiểm tra xung đột trước khi rank

Trong staging, kiểm tra key/version bắt buộc, kiểu event date/amount và miền sales_channel theo source contract. Sau đó xác nhận cùng source/Event ID/version chỉ có một payload nghiệp vụ.

SQL minh họa cho kiểm tra biến thể payload:

```sql
WITH variants AS (
    SELECT
        source_system,
        event_id,
        event_version,
        event_date,
        amount,
        sales_channel
    FROM {{ ref('stg_checkout__event_changes') }}
    WHERE change_seq >= {{ var('source_start_next_seq') }}
      AND change_seq < {{ var('source_end_next_seq') }}
    GROUP BY
        source_system, event_id, event_version,
        event_date, amount, sales_channel
)
SELECT
    source_system,
    event_id,
    event_version,
    COUNT(*) AS payload_variant_count
FROM variants
GROUP BY source_system, event_id, event_version
HAVING COUNT(*) > 1
```

Với fixture, query không có hàng vi phạm. E4 v1 xuất hiện hai lần nhưng cùng event date, amount và channel chưa được cung cấp, nên chỉ là một biến thể nội dung.

Metadata seq hoặc run ID không thuộc payload nghiệp vụ để xác định bản sao. Ngược lại, nếu same key/version có amount khác, không thêm `ORDER BY change_seq DESC` để âm thầm chọn một hàng làm đúng.

Còn cần kiểm cùng version với state đã có tại đích. Một batch tự nhất quán vẫn có thể chứa một payload khác target ở cùng version. Các kiểm tra này phải có hiệu lực trước bước ghi/công bố theo quality gate; một test chỉ báo lỗi sau khi ghi không tự làm mọi tác động quay lại.

### 4.2. Rút gọn theo version thay vì vị trí log cuối

Trong `[13,20)`, các quyết định đại diện là:

| Key | Version cao nhất trong batch | Amount | Channel | Seq đại diện |
|---|---:|---:|---|---:|
| checkout/E1 | 2 | 90 | Chưa cung cấp | 16 |
| checkout/E2 | 2 | 70 | Chưa cung cấp | 14 |
| checkout/E3 | 2 | 45 | WEB | 19 |
| checkout/E4 | 1 | 30 | Chưa cung cấp | 15 |
| checkout/E5 | 1 | 50 | APP | 18 |

Seq 15 được chọn làm lineage đại diện cho E4 giữa hai lần giao cùng payload. Nó không tạo một version nghiệp vụ mới. E2 chọn seq 14 vì v2 cao hơn v1 ở seq 17.

Mô hình ảnh thay thế hiện tại cho phép rút gọn như vậy. Nếu nguồn là delta hoặc mỗi bước có tác động bắt buộc, không được lấy một ảnh cuối rồi bỏ mọi bước trung gian mà chưa chứng minh tính đúng theo mô hình đó.

## 5. Mẫu incremental model cho môi trường có merge

Ví dụ sau giả định:

```text
Adapter hỗ trợ merge, composite unique key và append_new_columns đang dùng.
Đã chấp nhận migration thêm sales_channel nullable vào target.
Staging có cùng schema chuẩn hóa cho v1/v2.
Candidate và target không có key null/trùng hoặc xung đột payload chưa giải quyết.
Chỉ một writer có quyền cập nhật phạm vi trong lúc model thực thi.
Nguồn và các vars của run được chốt theo manifest.
```

Đây là những điều kiện phải được hiện thực/kiểm chứng, không phải bảo đảm tự xuất hiện từ đoạn SQL.

```sql
{{
    config(
        materialized='incremental',
        unique_key=['source_system', 'event_id'],
        incremental_strategy='merge',
        on_schema_change='append_new_columns'
    )
}}

WITH scoped_changes AS (
    SELECT
        source_system,
        event_id,
        event_version,
        event_date,
        amount,
        sales_channel,
        change_seq
    FROM {{ ref('stg_checkout__event_changes') }}
    WHERE change_seq < {{ var('source_end_next_seq') }}
    {% if is_incremental() %}
      AND change_seq >= {{ var('source_start_next_seq') }}
    {% endif %}
), ranked_changes AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, event_id
            ORDER BY event_version DESC, change_seq DESC
        ) AS version_rank
    FROM scoped_changes
), candidate AS (
    SELECT
        source_system,
        event_id,
        event_version,
        event_date,
        amount,
        sales_channel,
        change_seq AS representative_change_seq
    FROM ranked_changes
    WHERE version_rank = 1
)
SELECT
    c.source_system,
    c.event_id,
    c.event_version,
    c.event_date,
    c.amount,
    c.sales_channel,
    c.representative_change_seq
FROM candidate c
{% if is_incremental() %}
LEFT JOIN {{ this }} t
    ON c.source_system = t.source_system
   AND c.event_id = t.event_id
WHERE t.event_id IS NULL
   OR c.event_version > t.event_version
{% endif %}
```

`{{ this }}` là relation của model theo ngữ cảnh target. Nhánh đọc target chỉ xuất hiện trong ngữ cảnh incremental, tránh yêu cầu một bảng chưa tồn tại khi dựng lần đầu.

### 5.1. Lọc cùng version không được che xung đột

SQL chỉ gửi key mới hoặc version cao hơn tới merge. Cùng version/cùng payload không cần ghi lại. Version thấp bị bỏ tác động.

Cùng version/khác payload **không được phép đi qua như một bản trùng**. Nó phải được cổng kiểm tra phát hiện trước khi điều kiện `c.event_version > t.event_version` loại hàng khỏi candidate ghi. Nếu target cũ chưa có channel, bước so payload phải dùng projection schema tương thích theo migration đã xác định; không tham chiếu vô điều kiện cột chưa tồn tại trong một precheck.

Đoạn model không chứa một hệ thống điều phối/quality gate đầy đủ. Khi hiện thực, không bỏ các precondition rồi coi phép lọc là cách giải quyết mọi xung đột.

### 5.2. Merge theo key chưa tự bảo vệ version

Chiến lược merge dùng unique key để khớp, nhưng không mặc định biết rằng version 1 phải thua version 2. Một candidate chưa rút gọn có nhiều hàng cùng key hoặc một payload cũ có thể tạo lỗi hoặc cập nhật sai tùy nền tảng/cấu hình.

Mẫu đã lọc version so target để minh họa trong điều kiện một writer có quyền và target không đổi giữa kiểm tra với ghi. Nếu hai job cạnh tranh, writer khác có thể nâng version sau lúc SELECT đọc target nhưng trước merge. Lúc đó, source-side filter chưa đủ bảo đảm nguyên tử.

Cần điều phối writer hoặc một phép cập nhật có điều kiện version được cưỡng chế tại đích, bằng khả năng materialization/merge phù hợp và được kiểm chứng. Không tự thêm một cấu hình chưa được adapter hỗ trợ rồi kỳ vọng nó biến thành `WHEN MATCHED AND incoming.version > target.version`.

### 5.3. Nhánh full refresh cần đủ nguồn

Khi nhánh tăng dần không áp dụng, mẫu đọc toàn log đang giữ trước end 20 và chọn version cao nhất. Với archive của fixture gồm seq 10–19, nó có đủ dữ liệu để dựng lại năm sự kiện.

Nếu nguồn chỉ còn `[13,20)`, một key cũ không xuất hiện trong batch có thể bị mất khi thay toàn target. Không bật full refresh để chữa schema mà chưa xác nhận phạm vi nguồn, logic, quyền ghi và cách công bố.

Một lệnh rebuild không hồi sinh dữ liệu nguồn đã hết hạn. Có thể cần snapshot đầy đủ, raw lâu dài hoặc một kế hoạch backfill riêng trước khi dựng lại.

## 6. Dữ liệu trễ: nhận đủ nguồn rồi cập nhật đúng lịch sử

### 6.1. Phân biệt insert cũ ngày với update hồi tố

Seq 13/15 là một sự kiện E4 mới với event date 01-05. Seq 16 sửa E1 cũng thuộc ngày 01-05. Cả hai mới với cursor nguồn nhưng đều cũ về ngày nghiệp vụ so với E5 ngày 04-05.

Dữ liệu trễ không chỉ là một INSERT cũ ngày. Nó có thể sửa amount, đổi ngày/chiều nhóm hoặc xóa dữ liệu đã được tính. Thiết kế cần biết các thao tác nguồn thực sự có thể xảy ra.

### 6.2. Một bộ lọc ngày có thể bỏ cả thêm và sửa

Xét tình huống độc lập chỉ đọc các thay đổi có `event_date >= 2026-05-02` trong run này. E4 ngày 01-05 và bản sửa E1 ngày 01-05 bị bỏ.

Target khi đó có E1 cũ 100, E2 mới 70, E3 mới 45, E5 mới 50, nhưng thiếu E4. Tổng là 265 với bốn key, thay vì năm key/tổng 285. Phần chênh lệch ròng 20 gồm bỏ một insert +30 và bỏ một update giảm 10.

Một tổng gần expected không cho biết loại sai lệch. Cần so theo key/version/amount, không chỉ tăng lookback tới khi một tổng vừa khớp trên bộ mẫu.

### 6.3. Lookback là một bảo đảm hữu hạn

Nếu nguồn chỉ cho phép quét theo ngày/timestamp, có thể đọc chồng một khoảng và áp dụng lặp an toàn theo key/version. Điều đó chỉ bắt được thay đổi nằm trong cửa sổ và thỏa hợp đồng timestamp của nguồn.

Một sửa đổi có hiệu lực rất xa hoặc updated timestamp không phản ánh commit mới vẫn có thể bị bỏ. Cần giới hạn được công bố và đối soát/backfill cho phần ngoài phạm vi, hoặc một nguồn change log đủ khả năng phát hiện.

Không lấy `CURRENT_DATE` của máy chạy làm ngày chốt cho một backfill lịch sử nếu work manifest đã có mốc khác. Retry cùng công việc cần giữ phạm vi đã định hoặc ghi nhận một công việc mới khi chủ đích mở rộng input.

### 6.4. Predicate giới hạn target cũng có thể phá phép khớp

Một tối ưu merge có thể chỉ cho target tham gia khớp nếu target.event_date nằm trong khoảng gần đây. Nếu E1 cũ ở ngày 01-05 bị loại khỏi điều kiện khớp, incoming E1 có thể bị coi là chưa tồn tại và được insert thành hàng thứ hai.

Unique key vẫn đúng tên, nhưng phép ON hiệu lực không còn xét mọi hàng cần khớp. Nếu nền tảng không cưỡng chế unique constraint, lỗi này có thể tạo duplicate thay vì báo lỗi.

Vì vậy, mọi predicate giảm quét phía target cần bằng chứng rằng tất cả hàng có thể được sửa trong batch đều nằm trong phần target được xét. Ngày nghiệp vụ của incoming mới không tự chứng minh vị trí cũ của hàng cũng ở cùng partition, nhất là khi cho phép đổi ngày.

Tối ưu phạm vi đọc không được đánh đổi ngầm tính đúng. Xem compiled SQL/phép merge và kiểm chứng key sau các ca dữ liệu trễ, thay vì chỉ xem thời gian query giảm.

## 7. Tự đối chiếu state cuối và retry

Sau khi xử lý đủ `[13,20)` theo version:

| Event | Version | Event date UTC | Amount | Sales channel |
|---|---:|---|---:|---|
| E1 | 2 | 2026-05-01 | 90 | Chưa cung cấp |
| E2 | 2 | 2026-05-02 | 70 | Chưa cung cấp |
| E3 | 2 | 2026-05-03 | 45 | WEB |
| E4 | 1 | 2026-05-01 | 30 | Chưa cung cấp |
| E5 | 1 | 2026-05-04 | 50 | APP |

Có năm key, tổng amount 285. Seq 17 không hạ E2 về 60; E4 không được tạo hai hàng do seq 13/15.

| Ngày UTC | Event count | Amount sum |
|---|---:|---:|
| 2026-05-01 | 2 | 120 |
| 2026-05-02 | 1 | 70 |
| 2026-05-03 | 1 | 45 |
| 2026-05-04 | 1 | 50 |

Nếu target đã đạt state này nhưng tiến độ vẫn 13, retry cùng khoảng không làm tăng thêm amount hoặc count. Các candidate bằng version/nội dung được coi đã có, bản thấp version không tạo tác động mới. Sau khi xác nhận các đầu ra bắt buộc và commit theo giao thức, mốc đọc tiếp được lưu là 20.

Metric theo ngày cần cập nhật các ngày 01-05 tới 04-05 trong fixture. Khi tính lại cả nhóm ở hệ thật, đọc đủ các key không đổi vẫn thuộc nhóm đó; không dùng riêng batch mới để ghi đè toàn nhóm và mất phần cũ.

Nếu một candidate aggregate cũ tới sau bản được tính từ nguồn mới hơn, cùng unique key ngày không tự ngăn nó ghi đè số mới. Phạm vi input, phiên bản kết quả và quyền công bố vẫn cần được điều phối ngoài việc cập nhật fact theo version.
## 8. Thay đổi schema không tự là backfill dữ liệu

### 8.1. Phân loại thay đổi trước khi chọn cấu hình

| Thay đổi | Câu hỏi cần giải quyết |
|---|---|
| Thêm sales_channel nullable | Được phép chưa biết trong lịch sử không, consumer xử lý null thế nào? |
| Xóa hoặc đổi tên một cột | Consumer nào còn dùng, cần giai đoạn tương thích hay relation/version mới không? |
| Đổi kiểu amount | Chuyển đổi có mất độ chính xác, overflow hoặc thay cách so/tổng không? |
| Đổi thành phần unique key | Key cũ ánh xạ ra sao, có null/trùng sau chuyển đổi không? |
| Đổi ý nghĩa một trường | Có phải tính lại dữ liệu cũ và đổi định nghĩa metric không? |
| Thay field trong cấu trúc lồng | Reader/adapter phát hiện và thay schema ở cấp nào? |

Một thay đổi chỉ thêm cột về hình thức vẫn có thể là thay đổi nghiệp vụ lớn. Ví dụ thêm discount rồi đổi amount từ giá gốc sang giá sau giảm cần một định nghĩa và phạm vi tính lại rõ; không chỉ một DDL add column.

Ngược lại, sales_channel của fixture là thuộc tính bổ sung nullable không thay công thức tổng amount. Nó vẫn cần hợp đồng chất lượng và consumer, nhưng không yêu cầu đoán giá trị lịch sử để giữ metric amount cũ.

### 8.2. Vai trò của on_schema_change

Các giá trị thường dùng trong môi trường hỗ trợ cơ chế này:

| Giá trị | Ý định xử lý | Giới hạn cần kiểm tra |
|---|---|---|
| `ignore` | Không tự đồng bộ toàn bộ thay đổi schema đầu ra vào target | Không có nghĩa mọi kiểu thêm/xóa/đổi cột đều chạy được; query hoặc ghi vẫn có thể lỗi |
| `fail` | Dừng khi phát hiện khác biệt schema thuộc phạm vi cơ chế kiểm tra | Phạm vi phát hiện phụ thuộc adapter/cấu trúc; chưa thay một schema contract đầy đủ |
| `append_new_columns` | Thêm các cột mới vào target theo khả năng hỗ trợ | Không tự xóa cột cũ hoặc điền lại mọi giá trị lịch sử |
| `sync_all_columns` | Đồng bộ thêm/bỏ cột và các thay đổi kiểu được hỗ trợ | Có thể có chi phí lớn, giới hạn hoặc tác động consumer; không làm dữ liệu/semantics tự đúng |

Cần xác nhận hành vi trên đúng dbt/adapter/engine, cả với cột phẳng lẫn trường lồng. Không coi một policy là bộ quản lý schema evolution chung cho tất cả nguồn, file, struct và bảng phụ thuộc.

`on_schema_change` không thay reader nguồn, không định nghĩa version nghiệp vụ và không tự xử lý hard delete. Nó giải quyết một phần khác biệt cấu trúc model output/target trong vòng đời được materialization hỗ trợ.

### 8.3. Thêm cột không tự tính lại những hàng không được chọn

Nếu model chỉ đọc delta hiện tại, các key không nằm trong candidate không được tính lại chỉ vì target vừa có sales_channel. Giá trị cột mới ở lịch sử có thể vẫn chưa biết/null theo cách migration được triển khai.

Ngay cả key được đọc lại cũng chưa chắc được ghi nếu mẫu chỉ nhận version cao hơn. Retry một hàng cùng version để điền thêm thuộc tính phải được định nghĩa như backfill/migration có thẩm quyền, không âm thầm bỏ quy tắc xung đột hoặc giả tăng version nguồn.

Trong fixture sau run, E3 có WEB và E5 có APP. E1/E2/E4 không có dữ kiện channel, nên null là giới hạn thông tin, không phải lỗi cần đổi thành WEB hoặc APP cho match rate đạt 100%.

Nếu giao diện muốn một nhãn hiển thị UNKNOWN, cần ghi rõ đó là chưa có thông tin và vẫn giữ khả năng phân biệt với một code UNKNOWN thật do nguồn phát. Nhãn hiển thị không bổ sung bằng chứng lịch sử.

### 8.4. Bổ sung cột vào bảng dùng merge cần xem cả phép update

Cần kiểm tra schema target và danh sách cột thực sự được insert/update. Một cấu hình chỉ cập nhật một tập cột có thể làm sales_channel được ghi cho key mới nhưng không được sửa cho matched key như E3.

Cột có tên trong SELECT chưa chứng minh nó đã được ghi cho cả hai nhánh. Xem compiled/generated DML và đối chiếu hàng mới/hàng cập nhật trên target thử.

Đồng thời kiểm schema downstream, view, contract và quyền đọc cột mới. Column chứa dữ liệu nhạy cảm không tự được phép công khai chỉ vì mart đã có quyền đọc các cột cũ.

## 9. Kế hoạch migration cho sales_channel

Một trình tự có thể review trong phạm vi fixture:

1. **Chốt hợp đồng.** Cột string nullable, APP/WEB là các giá trị nguồn của v2; v1 không có trường thì chưa biết. Không đổi metric amount.
2. **Nâng adapter dữ liệu/staging.** Đọc được cả v1/v2, giữ raw/schema reference và tạo sales_channel typed. Kiểm schema ở nguồn thực, không giả cột đã tự xuất hiện.
3. **Chuẩn bị candidate và target thử.** Dùng đúng biên `[13,20)`, key/version hợp lệ và schema target giống trước migration để kiểm lần chuyển đổi thật.
4. **Áp policy schema đã duyệt.** Mẫu dùng append_new_columns trong môi trường hỗ trợ. Một dự án có thể chọn fail rồi migration tường minh; cả hai cần xác nhận kết quả DDL/DML.
5. **Kiểm cả dữ liệu cũ và mới.** E3 matched key cần lên v2/45/WEB, E5 key mới có APP; các key chưa có thông tin không được tự gán channel.
6. **Đối soát và công bố.** Xác nhận năm key/tổng 285, schema đúng và consumer hiểu null. Ghi input coverage, logic/schema version và publication reference.
7. **Đánh giá nhu cầu backfill riêng.** Chỉ thực hiện khi có nguồn channel lịch sử có thẩm quyền, với phạm vi, quyền ghi và kiểm chứng. Không bịa giá trị từ dữ liệu hiện tại.

Các bước là kế hoạch thực hành, không phải migration đã được thực thi. Nếu một bước thất bại, giữ bằng chứng về target schema và dữ liệu đã đổi trước khi quyết định tiếp tục hoặc phục hồi.

### 9.1. Đổi tên hoặc đổi kiểu không luôn có đường quay lại đơn giản

Một cơ chế đồng bộ có thể hiểu đổi tên là bỏ cột cũ và thêm cột mới, không tự di chuyển giá trị giữa hai tên theo ý nghĩa nghiệp vụ. Cần mapping/migration rõ nếu muốn bảo toàn dữ liệu.

Đổi kiểu ID từ string sang số có thể làm `001` và `1` trở thành cùng key dù nguồn phân biệt chúng. Đổi amount sang kiểu hẹp có thể làm mất precision hoặc không chứa được miền giá trị. Phải kiểm trước khi ghi và không dùng TRY/SAFE cast tạo null rồi gọi migration thành công nếu key bắt buộc đã mất.

Quay lại code cũ không tự hoàn tác DDL, dữ liệu mới, snapshot hoặc các lần đọc của consumer. Cần đánh giá bản cũ có đọc được target hiện tại không và có nguồn/snapshot nào để khôi phục theo đúng hợp đồng.

### 9.2. Khi nào cần backfill hoặc dựng lại?

Có thể cần tính lại một phạm vi nếu cột mới được suy từ dữ liệu raw đã giữ, công thức thay đổi hoặc cột hiện có bị tính sai trong lịch sử. Phạm vi đó có thể là key, partition nghiệp vụ hoặc toàn bảng, tùy dữ kiện.

Backfill vào candidate riêng giúp so với output đang dùng trước công bố. Một full refresh có thể phù hợp nếu archive đầy đủ và chi phí/khả năng phục hồi đáp ứng; nó không phải cách thay thế cho việc hiểu nguồn đã giữ những gì.

Nếu chỉ còn source current-state hoặc raw thiếu field lịch sử, dựng lại toàn bộ cũng không tự tạo thông tin đã mất. Ghi rõ phần chưa biết và các quyết định nghiệp vụ cần bổ sung.

### 9.3. Chặn job cũ ghi sau migration

Một job cũ có thể không biết cột mới, dùng schema khác hoặc công bố aggregate từ prefix cũ. Khi triển khai, điều phối quyền writer, mốc bàn giao và compatibility của consumer.

Không chỉ đổi file model rồi cho hai version cùng chạy lên một target không có giao thức. Source-side version filter giảm một số ghi lùi nhưng không tự bảo vệ một race giữa SELECT và merge hoặc hai candidate aggregate tranh công bố.

Có thể cần một writer có thẩm quyền cho phạm vi, token/fencing tại nơi ghi hoặc conditional publication theo thiết kế. Cơ chế phải thực sự được nền tảng/runtime thực thi; một run ID trong log không ngăn request cũ.

## 10. Xử lý thay đổi ngoài fixture

### 10.1. Delete không được phát hiện chỉ bằng sự vắng mặt trong delta

Fixture không có delete, nên SQL mẫu không phải một triển khai CDC delete hoàn chỉnh. Nếu nguồn có delete, cần tín hiệu, version và cách giữ marker khi dữ liệu cũ có thể quay lại.

Không xóa mọi key target không có trong `[13,20)`: key không xuất hiện có thể chỉ không thay đổi. Chỉ so thiếu khóa để suy xóa khi nguồn tham chiếu đầy đủ cho phạm vi và đã được xác nhận nhất quán.

Xóa một key khỏi fact có thể làm nhóm ngày trở thành rỗng. Mart phải xóa/ghi 0 hoặc thay đúng phạm vi theo contract, không chỉ upsert các nhóm còn xuất hiện trong candidate.

### 10.2. Event date hoặc chiều nhóm đổi

Nếu một revision mới đổi event date từ D1 sang D2, cần loại đóng góp cũ ở D1 và thêm vào D2. Phạm vi bị ảnh hưởng gồm cả hai ngày, không chỉ ngày mới trong payload.

Lấy unique key theo `(event_id, event_date)` trong một bảng current-state mà ngày có thể sửa sẽ làm revision mới thành key khác và để hàng cũ tồn tại, trừ khi có giao thức di chuyển/xóa tương ứng. Key phải phản ánh grain thật, không chỉ chọn cho thuận tiện partition pruning.

Nếu cần một bảng lịch sử nhiều ngày/phiên bản, đó là grain khác và phải đặt tên/contract khác. Không trộn lịch sử với current state rồi dùng SUM như thể mỗi key chỉ đóng góp một lần.

### 10.3. Schema của reference hoặc logic downstream đổi

Một dimension, seed mapping hoặc công thức mới có thể làm đầu ra thay đổi mà không có seq nguồn mới. Chỉ chạy incremental trên `[L,U)` mới không tự cập nhật những key cũ phụ thuộc logic đó.

Cần kế hoạch tính lại theo dependency/phiên bản, chốt reference và kiểm chứng output. Cột mới xuất hiện ở mart không tự chứng minh mọi nhóm được tính bằng cùng công thức mới.

## 11. Kiểm chứng theo ba trục: key, phạm vi và schema

### 11.1. Key và nội dung

Ví dụ kiểm uniqueness target theo grain:

```sql
SELECT
    source_system,
    event_id,
    COUNT(*) AS row_count
FROM {{ ref('fct_events_current') }}
GROUP BY source_system, event_id
HAVING COUNT(*) > 1
```

Cần kiểm key null riêng, cùng các kiểm tra version/payload trước khi ghi. Kết quả query uniqueness rỗng không chứng minh đủ key hoặc amount/version đúng.

Expected cuối của fixture gồm E1 v2/90, E2 v2/70, E3 v2/45/WEB, E4 v1/30 và E5 v1/50/APP. So theo từng key ngoài count 5 và sum 285 để tránh lỗi bù trừ.

### 11.2. Phạm vi đọc và đầu ra chịu ảnh hưởng

Kiểm manifest đã giữ start 13/end 20, staging bao phủ đủ bảy lần giao, batch rút gọn thành năm key theo version và không mất bản ngày cũ do filter không được khai báo.

Đối chiếu output theo từng ngày với expected 120, 70, 45, 50. Không chỉ so tổng toàn kỳ, và không gắn tên metric giao dịch cho snapshot amount hiện tại.

Cần xác nhận target và mart đều đã được bảo vệ trước khi coi tiến độ phục vụ hoàn tất. Nếu extract/raw có mốc riêng, báo trạng thái của chúng tách với current state và publication.

### 11.3. Schema và coverage của cột mới

Xác nhận tên/kiểu sales_channel đúng, key/type cũ không đổi ngoài mục tiêu và các cột bị bỏ/đổi không gây mất dữ liệu. Kiểm E3 ở nhánh matched và E5 ở nhánh insert đều có giá trị đúng.

Có hai key có channel được nguồn cung cấp, ba key chưa có thông tin. Không áp kiểm non-null sales_channel cho toàn lịch sử nếu contract đã cho phép v1 thiếu; cũng không bỏ mọi kiểm tra giá trị ở các record v2 chỉ vì cột nullable.

Một kiểm tra schema cấp bảng không tự đánh giá chất lượng field trong payload lồng hoặc các giá trị parse thành null. Cần kiểm cả cấp dữ liệu được consumer dùng.

### 11.4. So với full refresh cùng input

Dựng lại trên archive seq 10–19, cùng schema-normalization và contract version, cần hội tụ về state năm key như incremental. Hai đường phải cùng input end 20 và reference/logic version.

Một full refresh đọc nguồn mới hơn không phải oracle cùng phạm vi. Hai đường dùng chung lỗi chọn hàng cuối theo seq cũng có thể khớp nhau nhưng sai E2; expected tính tay theo version của fixture là lớp kiểm chứng độc lập.

Nếu schema target được nâng bằng incremental nhưng full refresh tạo kiểu khác theo phép suy kiểu, cần xem contract schema cùng kết quả dữ liệu. Tương đương số học chưa đủ nếu consumer phụ thuộc kiểu hoặc key cụ thể.
## 12. Diễn tập những ranh giới dễ sai

Các tình huống sau có giá trị trong môi trường phát triển:

| Tình huống | Điều cần xác nhận |
|---|---|
| Nhiều dòng cùng key trong batch | Một quyết định có thẩm quyền trước merge; xung đột không bị rank che |
| Seq mới mang version cũ | Cursor tiến qua bản ghi, state không bị hạ version |
| Insert/update thuộc ngày cũ | Không bỏ khỏi nguồn chỉ vì event date cũ hơn target max |
| Predicate target quá hẹp | Không tạo duplicate vì hàng cũ không tham gia khớp |
| Target chưa tồn tại | Nhánh tạo đầu biên dịch/chạy với đủ input, không đọc relation chưa có |
| Thêm cột trên target đã tồn tại | DDL và DML đúng ở cả insert lẫn matched update |
| Retry sau sink commit, trước lưu tiến độ | Count/amount không tăng thêm, version không lùi |
| Cùng version khác payload | Chặn/phân giải theo policy, không coi là bản sao thành công |
| Đổi kiểu/key hoặc cột lồng | Phát hiện và xử lý theo khả năng thực, không chỉ xem tên cột |
| Writer cũ hoặc backfill chạy chồng | Không để state/aggregate cũ thay bản có thẩm quyền mới |

Đây là các kiểm chứng được đề xuất, không phải kết quả dbt/test đã được chạy trong bài. Expected phải gắn với input, schema và phạm vi thật; không sao chép các số fixture làm ngưỡng cố định cho mọi run sản xuất.

Một cột mới có thể làm test cũ không còn đủ: test chỉ SUM amount không kiểm channel, còn test chỉ schema không kiểm payload. Thay đổi contract cần cập nhật bộ kiểm chứng đúng trách nhiệm, không thêm test hình thức lặp nguyên implementation.

## 13. Quan sát incremental model sau triển khai

Có thể lưu hoặc đo:

```text
Manifest:
    input start/end hoặc vector theo partition, raw/staging snapshot
    unique key, logic/schema/reference versions

Quyết định:
    lần giao đọc được, key candidate, version mới/bằng/cũ
    xung đột chưa giải quyết và phần dữ liệu ngoài lookback

Đích:
    key null/trùng/thiếu/thừa, schema hiệu lực
    số key/cột được cập nhật, commit/publication reference

Downstream:
    nhóm nghiệp vụ bị refresh, metric diff
    độ mới bản đang phục vụ, trạng thái cổng chất lượng
```

Số hàng adapter báo affected không nhất thiết bằng số sự kiện nghiệp vụ mới. Một lần merge, schema change hoặc retry có thể được báo theo cách khác nhau giữa các engine; cần hiểu chỉ số trước khi dùng như invariant.

Theo dõi null ở sales_channel theo schema nguồn hoặc phạm vi lịch sử thay vì chỉ toàn bảng. Ba null của fixture là chưa có dữ kiện v1; một APP bị parser làm thành null ở một record v2 là vấn đề khác.

Khi target đã đúng nhưng mart chưa công bố, báo trạng thái tách biệt. Không dùng thời gian invocation mới nhất để gắn nhãn mart cũ như vừa được xác nhận.

Nếu phát hiện diff, giữ manifest, target/candidate reference và trạng thái schema trước khi sửa. Đừng xóa target hoặc reset cursor chỉ để job chạy lại mà chưa biết nguồn còn đủ dữ liệu hay sink sẽ xử lý phần đã có như thế nào.

## 14. Bài tập củng cố

Dùng đúng target đầu và log `[13,20)` của fixture. Các tình huống ngoài fixture là độc lập, không cộng thêm sự kiện vào expected chính.

### Bài 1: Unique key và version

Grain đích là một ảnh hiện tại mỗi source/Event ID. Nên đặt unique key thế nào, và vì sao không thêm event_version vào key chỉ để hết trùng? Cấu hình unique_key có tự tạo primary key hoặc chọn version cao nhất trên mọi adapter không?

### Bài 2: Rút gọn batch

Tìm năm quyết định đại diện theo key và version. Vì sao E2 phải chọn seq 14 thay vì seq 17? E4 seq 13/15 khác nhau về vị trí log có khiến chúng là hai trạng thái nghiệp vụ cần lưu ở current-state target không?

### Bài 3: Dữ liệu trễ

Nếu chỉ đọc event_date từ 2026-05-02, những thay đổi nào bị bỏ? Tính số key/tổng amount sai so với target đúng. Vì sao lookback hữu hạn không tự là bảo đảm bắt mọi sửa đổi hồi tố?

### Bài 4: Source filter và target predicate

Một phép merge chỉ xét các hàng target có event_date từ 02-05. Incoming E1 cũ ngày có key đã tồn tại ở 01-05. Điều kiện khớp hẹp có thể dẫn tới chuyện gì dù unique key vẫn ghi đúng tên cột? Trước tối ưu cần chứng minh điều gì?

### Bài 5: Retry và cạnh tranh

Target đã có state cuối, tiến độ vẫn 13. Retry cùng khoảng phải giữ count/sum thế nào? Source-side SELECT đã lọc version cao hơn target có đủ chống writer khác chen vào giữa SELECT và merge không?

### Bài 6: Thêm cột không tự điền lịch sử

Mẫu chọn append_new_columns cho sales_channel. E3/E5 phải có giá trị nào và ba key còn lại được hiểu ra sao? Nếu một hàng không nằm trong candidate, cấu hình này có tự tính lại nó không? Đã có cột nullable có đồng nghĩa parser v1/v2 của nguồn hoạt động đúng không?

### Bài 7: Schema khác ngoài thêm cột

Phân biệt mục đích của fail, append_new_columns và sync_all_columns ở mức trách nhiệm. Vì sao đổi tên cột hoặc đổi ID string sang số cần kế hoạch riêng? Một Git revert có tự hoàn tác dữ liệu/DDL đã ghi không?

### Bài 8: Full refresh

Mẫu bỏ biên start khi không ở ngữ cảnh incremental. Với archive đầy đủ seq 10–19, expected là gì? Nếu source chỉ còn delta `[13,20)`, có đủ cơ sở thay toàn target không? Cùng output giữa hai đường có tự chứng minh chúng không dùng chung lỗi không?

### Bài 9: Delete và downstream

Fixture không có delete. Nếu mở rộng nguồn, có được xóa mọi target key không xuất hiện trong batch mới không? Nếu một revision đổi event date từ D1 sang D2, phạm vi mart cần làm mới và lựa chọn key phải được xem lại thế nào?

### Bài 10: Tiêu chí công bố

Ngoài tổng 285, cần những bằng chứng nào để báo incremental model sau migration đạt? Khi nào có thể lưu mốc đọc tiếp 20? Nếu chỉ raw đã bền vững mà serving chưa xong, một mốc extract có thay kết luận phục vụ được không?

## 15. Tự đối chiếu

**Bài 1.** Dùng cặp source_system/event_id cho grain hiện tại. Thêm version vào key biến mỗi phiên bản thành hàng riêng và không còn tự cập nhật một current-state row. Unique key là đầu vào của chiến lược khớp, không tự là database constraint hay quy tắc thẩm quyền version. Candidate/target vẫn cần key hợp lệ, uniqueness và so payload/version.

**Bài 2.** E1 v2/90, E2 v2/70, E3 v2/45/WEB, E4 v1/30 và E5 v1/50/APP. E2 seq 17 mang v1 thấp hơn v2 của seq 14 nên không thắng. E4 cùng version/nội dung chỉ là hai lần ghi/giao của cùng trạng thái; có thể chọn một lineage đại diện nhưng không tạo hai current-state hàng.

**Bài 3.** Bỏ E4 ngày 01-05 và bản sửa E1 ngày 01-05. Target còn bốn key với E1 cũ 100, E2 70, E3 45, E5 50, tổng 265 thay vì năm key/285. Lookback chỉ phủ khoảng đã chọn và còn phụ thuộc ngữ nghĩa timestamp nguồn; sửa ngoài khoảng vẫn cần change log hoặc đối soát/backfill phù hợp.

**Bài 4.** Hàng E1 cũ không tham gia khớp có thể khiến incoming bị coi là key mới, dẫn tới insert trùng hoặc lỗi theo ràng buộc đích. Phải chứng minh mọi target row có thể được cập nhật trong batch đều nằm trong predicate và xem DML hiệu lực; key cấu hình đúng không bù được điều kiện ON loại sai hàng cần khớp.

**Bài 5.** Giữ năm key và tổng 285, không hạ E2 hoặc thêm một E4 nữa. Cùng version/cùng payload đã có không tạo thêm tác động. SELECT filter không tự bảo đảm nguyên tử nếu target đổi trước merge; cần điều phối một writer có quyền hoặc conditional update/version check tại ranh giới sink với khả năng thực sự được hỗ trợ.

**Bài 6.** E3 có WEB, E5 có APP; E1/E2/E4 chưa có thông tin channel từ v1. Thêm cột không tự tính lại các hàng ngoài candidate, và việc model không ghi cùng version còn cần một backfill/repair được định nghĩa riêng nếu muốn bổ sung lịch sử. On-schema-change không nâng reader nguồn; staging v1/v2 phải được xử lý/kiểm chứng trước.

**Bài 7.** Fail dừng khi phát hiện thay đổi trong phạm vi hỗ trợ; append thêm cột mới; sync hướng tới đồng bộ các khác biệt được adapter hỗ trợ, nhưng không tự backfill hoặc giữ contract nghiệp vụ. Rename có thể bị coi là drop/add; cast ID có thể gộp `001` với `1` dù nguồn phân biệt. Revert code không tự phục hồi DDL, dữ liệu hoặc bản đã được consumer đọc; cần kế hoạch compatibility và nguồn/snapshot phục hồi.

**Bài 8.** Cùng archive/mốc end/logic phải tạo state năm key, tổng 285 và các nhóm ngày 120, 70, 45, 50. Delta không chứa mọi key/lịch sử cần giữ của một hệ lớn hơn, nên không tự là đầu vào đủ cho full refresh. Hai đường cùng lấy seq cuối có thể cùng sai; expected độc lập theo version cần kiểm cả kết quả tham chiếu.

**Bài 9.** Không, vắng trong batch thường chỉ nghĩa không thay đổi. Delete cần nguồn tín hiệu hoặc snapshot tham chiếu đầy đủ theo contract và marker phù hợp. Đổi ngày cần cập nhật cả D1/D2; nếu ngày nằm trong unique key của bảng current-state thì có thể để lại hàng cũ, nên cần key ổn định hoặc giao thức di chuyển/xóa rõ.

**Bài 10.** Cần cùng input coverage, key không null/trùng/thiếu/thừa, version/payload từng key, expected theo ngày, schema/kiểu cột và E3 matched/E5 insert đúng channel, cùng kết quả quality gate/commit/publication. Mốc 20 chỉ xác nhận khi các trách nhiệm của nó đã được bảo vệ. Nếu extract có mốc riêng sau raw, các stage sau phải có tiến độ/work record riêng; extract mới không tự là serving đã hoàn tất.

## 16. Hợp đồng incremental model có thể review

Một bản thiết kế nên ghi được:

```text
Grain/key:
    một source/Event ID hiện tại; key ổn định, không null, candidate duy nhất

Thẩm quyền:
    event_version tăng theo key; cùng version phải cùng payload
    bản cũ bỏ tác động, xung đột giữ bằng chứng/phân giải

Input:
    log/prefix hoặc cursor có hợp đồng; start/end cố định
    event time không bị dùng thay cursor để bỏ dữ liệu muộn

Target:
    strategy và adapter hỗ trợ, DML/điều kiện khớp thực tế
    quyền writer và ranh giới retry/commit có thể phục hồi

Schema:
    ý nghĩa thay đổi, chính sách on_schema_change đã chọn
    reader/staging, null lịch sử, backfill và consumer contract

Output:
    key/nhóm nghiệp vụ cũ và mới bị ảnh hưởng
    candidate đầy đủ, input coverage và publication có thẩm quyền

Bằng chứng:
    expected từng key/ngày, full refresh cùng phạm vi
    kiểm nhánh tạo đầu, incremental, schema migration và retry có ý nghĩa
```

Trong fixture, unique key giữ một hàng mỗi sự kiện, version ngăn seq 17 làm lùi E2, còn cursor log giúp nhận E4 và bản sửa E1 dù ngày nghiệp vụ cũ. Migration thêm sales_channel mở rộng cấu trúc nhưng không tạo thông tin chưa có của v1. Các quyết định đó cùng tạo kết quả năm key/tổng 285, với một phạm vi công bố và khôi phục có thể giải thích.

Một incremental model đáng tin cần quản lý danh tính, dữ liệu đến muộn và schema như ba phần phối hợp của cùng hợp đồng. Khi từng phần được mô tả và kiểm chứng đúng ranh giới, tối ưu tải tăng dần mới giữ được ý nghĩa dữ liệu qua retry, nâng cấp và tính lại lịch sử.