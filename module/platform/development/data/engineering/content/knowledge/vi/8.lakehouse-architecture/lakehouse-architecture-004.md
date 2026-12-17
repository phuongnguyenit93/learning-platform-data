# Thiết kế insert, update, delete, merge và upsert

Một dòng thay đổi đến hai lần không nên tạo hai đơn. Một bản cập nhật cũ đến sau thao tác xóa không nên làm đơn sống lại. Một lô dữ liệu tăng dần không có một khóa không có nghĩa khóa đó đã bị xóa ở nguồn. Những vấn đề này cần được giải quyết trong thiết kế ghi dữ liệu, trước khi chọn câu lệnh SQL.

Trong lakehouse, các thao tác insert, update, delete, merge và upsert được thực hiện qua engine cùng giao thức bảng. Cách ghi tệp, thông tin xóa, snapshot và commit phụ thuộc nền tảng. Trong Data Engineering, cần kết hợp chúng với semantics nguồn, grain, kiểm tra chất lượng, lineage và vận hành. Spark, các engine được dbt sử dụng, bộ điều phối và DataOps phải giữ cùng quy tắc khi nạp theo lô, theo luồng và thử lại.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Phân biệt chức năng của insert, update, delete, merge và upsert.
- Chuẩn bị đầu vào có đúng grain và thứ tự phiên bản trước khi ghi.
- Thiết kế thao tác idempotent cho dữ liệu được gửi lại hoặc đến sai thứ tự.
- Xử lý xóa mà không làm mất cơ sở ngăn dữ liệu cũ ghi trở lại.
- Phân biệt bản trạng thái đầy đủ, cập nhật từng trường và số gia.
- Kiểm chứng đồng thời, tính đúng và chi phí thực thi của thao tác ghi.

## 2. Ý nghĩa của từng thao tác

| Thao tác | Vai trò khái quát | Điều không tự được bảo đảm |
|---|---|---|
| Insert | Thêm dòng mới vào phạm vi đích | Không tự chống trùng nghiệp vụ nếu thiếu khóa/cơ chế phù hợp |
| Update | Sửa dòng đã tồn tại theo điều kiện | Không tự biết phiên bản nào mới hơn hoặc null nghĩa gì |
| Delete | Loại dòng khỏi kết quả logic theo điều kiện | Không tự xóa ngay mọi byte, lịch sử hoặc bản sao |
| Upsert | Thêm nếu chưa có, cập nhật nếu đã có theo khóa/quy tắc | Không tự bao gồm xử lý xóa hoặc lịch sử |
| Merge | Áp các hành vi theo điều kiện khớp giữa nguồn và đích | Không tự giải quyết nguồn nhiều dòng cùng khóa hoặc mọi tranh chấp |

Tên và cú pháp cụ thể khác nhau giữa các engine. Một thao tác được hỗ trợ trong một định dạng/connector chưa chắc được hỗ trợ giống hệt trong engine khác đọc cùng dữ liệu.

Đầu tiên phải chọn mô hình đích: sổ sự kiện thêm nối tiếp, bảng trạng thái mới nhất, bảng lịch sử hay một phạm vi tổng hợp được thay thế. Một câu `MERGE` không thay quyết định grain đó.

## 3. Hợp đồng nguồn quyết định cách ghi

### 3.1. Khóa và namespace

Nếu `order_id` chỉ duy nhất trong từng nguồn, khóa đích phải gồm `source_system`. Nếu còn tenant hoặc vùng trong phạm vi định danh, cần giữ đủ thành phần.

Join hoặc upsert theo riêng mã thiếu namespace có thể cập nhật nhầm đối tượng của nguồn khác. Một khóa thay thế tự tăng không sửa được lỗi này nếu đầu vào được đối sánh sai trước khi cấp khóa.

### 3.2. Thứ tự phiên bản

Cần một cách xác định thay đổi nào mới hơn cho cùng khóa: phiên bản nguồn, thứ tự sự kiện, vị trí thay đổi hoặc cơ chế được xác nhận khác. Timestamp nhận không tự phản ánh thứ tự nghiệp vụ.

Thứ tự có thể chỉ có nghĩa trong một partition hoặc một phạm vi nguồn. Không so hai số vị trí từ hai phạm vi không tương đương như thể chúng cùng một thứ tự toàn cục.

### 3.3. Trạng thái đầy đủ, cập nhật từng trường và số gia

| Dạng thông điệp | Ví dụ | Cách xử lý cần hiểu |
|---|---|---|
| Trạng thái đầy đủ | Đơn hiện có amount 120 | Có thể thay trạng thái cũ bằng phiên bản mới |
| Cập nhật từng trường | Chỉ đổi địa chỉ, không gửi amount | Trường vắng mặt không đồng nghĩa đặt null |
| Số gia | Cộng thêm 20 vào số dư | Thử lại phải không áp cùng số gia hai lần |
| Xóa | Khóa và phiên bản thao tác xóa | Cần loại khỏi tập hoạt động và bảo vệ trước dữ liệu cũ |

`COALESCE(incoming_value, old_value)` không giải quyết mọi cập nhật từng trường: null có thể là yêu cầu xóa giá trị, không phải “không gửi”. Có thể cần cờ hiện diện trường, danh sách trường thay đổi hoặc schema thông điệp rõ.

Với số gia, lặp lại `amount = amount + 20` làm tăng hai lần. Cần định danh sự kiện đã áp hoặc một cơ chế giao dịch tương ứng, không chỉ chọn phiên bản cuối như với trạng thái đầy đủ.

## 4. Chuẩn hóa đầu vào trước merge/upsert

### 4.1. Một pipeline ghi đáng tin

```mermaid
flowchart LR
    A[Thay đổi nguồn] --> B[Chuẩn hóa và kiểm tra hợp đồng]
    B --> C[Chống bản gửi lại]
    C --> D[Xử lý phiên bản và xung đột]
    D --> E[Nguồn ghi có grain rõ]
    E --> F[Commit vào bảng]
    F --> G[Kiểm tra và công bố]
```

Đầu vào ghi vào bảng trạng thái thường cần tối đa một ứng viên cho mỗi khóa trong một lần thực thi, theo điều kiện của engine và quy tắc đã chọn. Không mặc định engine tự biết chọn dòng nào trong nhiều dòng nguồn cùng khớp một đích.

### 4.2. Chọn phiên bản mới nhất không phải luôn đúng cho mọi nhu cầu

Nếu nguồn gửi trạng thái đầy đủ và đích chỉ cần trạng thái cuối, có thể chọn phiên bản cao nhất theo từng khóa sau kiểm tra. Nếu cần lịch sử mọi lần thay đổi, các phiên bản trung gian vẫn phải được giữ ở một lớp phù hợp.

Nếu mỗi sự kiện gây tác động nghiệp vụ riêng, bỏ phiên bản trung gian có thể làm mất thông tin. Cần tách sổ sự kiện khỏi bảng trạng thái được dẫn xuất từ nó.

### 4.3. Xung đột cùng phiên bản phải được nhìn thấy

Cùng khóa và cùng phiên bản nhưng amount khác nhau là xung đột nếu nguồn bảo đảm phiên bản duy nhất. Không nên chọn theo mã ngẫu nhiên hoặc thứ tự chữ để job tiếp tục.

Cần kiểm tra trong batch, giữa batch với trạng thái đích và trong quy trình nguồn/đồng thời phù hợp. Nếu nhiều writer có thể đồng thời đưa cùng phiên bản với payload xung đột, một kiểm tra trước ghi trên snapshot cũ chưa đủ; phải có quy tắc và cơ chế quản lý tranh chấp hoặc phát hiện sau đó đủ mạnh cho yêu cầu.

## 5. Ví dụ xuyên suốt: bảng đơn trạng thái mới nhất

### 5.1. Quy tắc ví dụ

- Một dòng đích cho mỗi `(source_system, order_id)`.
- Nguồn trong bài là `training`; không có tenant bổ sung.
- `source_version` tăng theo từng đơn và áp dụng cho cả thêm, sửa, xóa.
- `I` và `U` mang trạng thái đầy đủ với amount; `D` mang khóa và phiên bản xóa.
- Amount dùng đơn vị giả định của bài, không tự gán loại tiền.
- Giữ dấu xóa logic và phiên bản để ngăn trạng thái cũ ghi trở lại.
- Bản gửi lại cùng event id có cùng payload; xung đột phải chặn theo chính sách.

### 5.2. Trạng thái đích ban đầu

| Đơn | Phiên bản | Đã xóa? | Amount |
|---|---:|---|---:|
| O1 | 5 | false | 100 |
| O2 | 3 | false | 200 |

### 5.3. Batch nhận

| Event | Đơn | Phiên bản | Thao tác | Amount | Ghi chú |
|---|---|---:|---|---:|---|
| E1 | O1 | 6 | U | 120 | Cập nhật mới |
| E1 | O1 | 6 | U | 120 | Bản gửi lại |
| E2 | O1 | 4 | U | 90 | Phiên bản cũ đến trễ |
| E3 | O2 | 4 | D | NULL | Xóa mới hơn trạng thái đích |
| E4 | O3 | 1 | I | 50 | Đơn mới |
| E5 | O4 | 7 | D | NULL | Nhận xóa trước khi có trạng thái đích |

Sau chống trùng và chọn phiên bản cao nhất cho mô hình trạng thái, nguồn ghi có bốn ứng viên: O1 v6, O2 v4, O3 v1 và O4 v7.

Không cộng 120 và 90 cho O1; chúng là trạng thái của cùng đơn, không phải hai giao dịch độc lập. E2 vẫn có thể được giữ trong lớp raw/lịch sử theo hợp đồng dù không được dùng để ghi lùi bảng hiện tại.

### 5.4. Kết quả mong đợi

| Đơn | Phiên bản | Đã xóa? | Amount được giữ trong bảng ví dụ |
|---|---:|---|---:|
| O1 | 6 | false | 120 |
| O2 | 4 | true | NULL |
| O3 | 1 | false | 50 |
| O4 | 7 | true | NULL |

Có 4 trạng thái khóa, nhưng chỉ **2 đơn hoạt động**, tổng amount hoạt động **170**.

Bản O4 là tombstone — dấu trạng thái xóa — dù trước đó chưa có dòng O4 ở đích. Nó giúp một bản O4 v6 đến muộn không được coi là đơn mới hợp lệ để chèn vào bảng hoạt động.

## 6. Upsert có điều kiện phiên bản: ví dụ PostgreSQL

Các đoạn SQL trong phần này minh họa semantics bằng PostgreSQL, không phải cú pháp lakehouse chung. Khi áp dụng trên engine khác, phải chuyển sang giao diện được hỗ trợ và kiểm chứng bảo đảm.

### 6.1. Bảng trạng thái

```sql
CREATE TABLE orders_state (
    source_system VARCHAR(50) NOT NULL,
    order_id VARCHAR(100) NOT NULL,
    source_version BIGINT NOT NULL,
    is_deleted BOOLEAN NOT NULL,
    amount NUMERIC,
    PRIMARY KEY (source_system, order_id),
    CHECK (source_version >= 0),
    CHECK (is_deleted OR amount IS NOT NULL)
);
```

Bảng cho phép tombstone không giữ amount. Các kiểm tra miền giá trị khác cần được thêm theo nghiệp vụ; ví dụ không tự đặt amount phải dương vì đề chỉ muốn mô tả cập nhật và xóa.

### 6.2. Ghi nguồn đã chuẩn bị

Giả sử `prepared_order_changes` đã đạt hợp đồng: một dòng ứng viên mỗi khóa, op hợp lệ, phiên bản xác định và không có xung đột payload cùng phiên bản.

```sql
INSERT INTO orders_state AS target (
    source_system,
    order_id,
    source_version,
    is_deleted,
    amount
)
SELECT
    source_system,
    order_id,
    source_version,
    operation = 'D' AS is_deleted,
    CASE
        WHEN operation = 'D' THEN NULL
        ELSE amount
    END AS amount
FROM prepared_order_changes
ON CONFLICT (source_system, order_id)
DO UPDATE SET
    source_version = EXCLUDED.source_version,
    is_deleted = EXCLUDED.is_deleted,
    amount = EXCLUDED.amount
WHERE EXCLUDED.source_version > target.source_version;
```

Một ứng viên cũ hơn không ghi đè mới hơn. Ứng viên cùng phiên bản không tạo thay đổi trong đoạn này. Điều đó hỗ trợ thử lại cùng payload nhưng **không tự báo lỗi payload xung đột** cùng phiên bản; kiểm tra và chính sách đó vẫn cần được thực thi.

Tombstone cho khóa chưa có được chèn để giữ phiên bản xóa. Nếu không muốn lưu tombstone ngay trong bảng này, cần một nơi khác giữ đủ trạng thái phiên bản cao nhất để tránh tái sinh dữ liệu cũ.

### 6.3. Giao diện chỉ lấy đơn hoạt động

```sql
CREATE VIEW active_orders AS
SELECT
    source_system,
    order_id,
    source_version,
    amount
FROM orders_state
WHERE NOT is_deleted;
```

Với ví dụ, đọc `active_orders` có O1/O3 và tổng 170. Một truy vấn đếm mọi dòng `orders_state` rồi gọi là số đơn hoạt động sẽ sai vì bảng có cả tombstone.

## 7. Merge: tách điều kiện nhận diện khỏi điều kiện cập nhật

### 7.1. ON cần nhận diện đúng khóa

Dạng logic nên rõ:

```text
ON: khóa nguồn = khóa đích

WHEN MATCHED:
    xét phiên bản, thao tác và các điều kiện cập nhật/xóa

WHEN NOT MATCHED:
    thêm trạng thái hoặc tombstone theo chính sách
```

Nếu đặt `source.version > target.version` ngay trong điều kiện khớp khóa, một bản cũ có thể bị coi là “không khớp”, rồi rơi vào nhánh insert. Tùy engine, nó có thể gây lỗi khóa hoặc tạo bản sao nếu khóa không được cưỡng chế.

Điều kiện nhận diện thực thể và điều kiện có được thay đổi thực thể là hai phần cần phân biệt.

### 7.2. Thuật toán merge cho fixture

```text
Với từng khóa trong prepared changes:

Nếu khóa đã có ở đích:
  Nếu phiên bản nguồn < phiên bản đích: giữ đích.
  Nếu bằng phiên bản:
    - cùng payload: coi là gửi lại;
    - khác payload: xử lý xung đột, không chọn tùy ý.
  Nếu phiên bản nguồn > phiên bản đích:
    - I/U: cập nhật trạng thái đầy đủ, bỏ dấu xóa theo quy tắc nguồn;
    - D: ghi dấu xóa và phiên bản mới, bỏ payload không cần giữ.

Nếu khóa chưa có:
  I/U: thêm trạng thái đầy đủ.
  D: giữ tombstone hoặc trạng thái phiên bản tương đương.
```

Cú pháp các nhánh, thứ tự đánh giá và hỗ trợ delete/insert/update của `MERGE` khác nhau theo engine. Cần thử đúng phiên bản engine/connector, không biến thuật toán trên thành một câu SQL được cho là chạy chung mọi nơi.

### 7.3. Dữ liệu nguồn nhiều dòng cùng khóa

Một engine có thể từ chối hoặc có giới hạn khi nhiều dòng nguồn tác động cùng dòng đích. Đừng dựa vào thứ tự vật lý của input để hy vọng phiên bản mới được áp sau cùng.

Chuẩn bị nguồn một dòng/khóa cho mô hình trạng thái, hoặc dùng một quy trình có semantics rõ cho chuỗi thay đổi. Nếu cần cập nhật từng trường phụ thuộc thứ tự, chọn mỗi phiên bản cuối chưa chắc đủ vì thông điệp cuối có thể không mang mọi trường.

## 8. Delete: xóa logic, xóa vật lý và lịch sử

### 8.1. Xóa logic khỏi bảng hoạt động

Một thao tác delete loại bản ghi khỏi kết quả logic theo điều kiện. Trong lakehouse, engine có thể ghi lại tệp, giữ thông tin xóa hoặc dùng cơ chế khác theo định dạng.

Vì vậy, xóa trong truy vấn hiện tại không tự đồng nghĩa byte đã biến mất ngay khỏi lịch sử, tệp cũ, cache hoặc bản sao. Chính sách lưu giữ và xóa cần xét toàn bộ phạm vi liên quan bằng cơ chế phù hợp.

### 8.2. Tombstone chống tái sinh dữ liệu cũ

Sau O2 v4 bị xóa, nếu chỉ xóa hẳn dòng và không giữ phiên bản ở đâu, một O2 v3 đến trễ có thể được nhánh insert coi như khóa chưa có. Giữ tombstone hoặc ledger phiên bản giúp từ chối bản cũ.

Tombstone không cần giữ payload nhạy cảm không còn cần thiết. Tuy nhiên, định danh và metadata vẫn có thể là dữ liệu cần quản trị. Thời hạn giữ chúng phải theo nhu cầu chống phát lại, semantics nguồn và chính sách áp dụng.

### 8.3. Khi nào có thể bỏ tombstone?

Cần biết bản cũ còn có thể xuất hiện từ đâu: retry, replay raw, consumer chậm hay nguồn cấp lại mã. Nếu bỏ quá sớm, khả năng tái sinh có thể quay lại.

Có thể cần một mốc tiến độ, phạm vi phiên bản đã xử lý hoặc quy tắc nguồn đủ để chứng minh bản cũ không được tái chèn. Không chọn một số ngày chung cho mọi hệ thống mà không có căn cứ.

### 8.4. Không thấy trong batch không có nghĩa đã xóa

Batch tăng dần chỉ chứa những thay đổi mới. Nếu O5 không xuất hiện, không thể suy O5 đã bị xóa.

Nhánh kiểu “không còn trong nguồn thì xóa” chỉ phù hợp khi nguồn là snapshot đầy đủ, phạm vi được chốt rõ và có bằng chứng hoàn tất. Phải giới hạn đúng namespace, kỳ hoặc đối tượng đang thay thế; snapshot thiếu hoặc rỗng do lỗi không được biến thành xóa hàng loạt ngoài chính sách.

## 9. Update và upsert với cập nhật từng trường

Giả sử một thông điệp chỉ gửi `address`, không có `amount`. Nếu chuyển trường vắng thành null rồi cập nhật cả hàng, amount có thể bị mất.

Cần biết:

- Trường có hiện diện trong thông điệp không?
- Nếu hiện diện và null, đó có phải yêu cầu xóa giá trị không?
- Phiên bản áp dụng cho toàn thực thể hay từng thuộc tính?
- Nếu nhiều cập nhật khác trường đến sai thứ tự, quy tắc hợp nhất là gì?

Một phiên bản toàn thực thể cùng thông điệp chỉ có một trường có thể đòi hỏi tích lũy các thay đổi trước khi tạo trạng thái đầy đủ. Chọn duy nhất thông điệp phiên bản cao nhất rồi bỏ các thông điệp thấp hơn có thể làm mất trường cần cập nhật.

Có thể chuẩn hóa chuỗi cập nhật thành trạng thái đầy đủ ở lớp tích hợp nếu nguồn và lịch sử đủ. Nếu không đủ, phải quản lý semantics cập nhật từng trường, không tự dùng công thức chung cho mọi dữ liệu.

## 10. Cập nhật bảng trên lakehouse có chi phí vật lý

### 10.1. Thao tác logic và tệp vật lý

Sửa một dòng logic có thể yêu cầu ghi lại một phần tệp, thêm thông tin thay đổi/xóa hoặc công việc khác. Đặc điểm đọc/ghi phụ thuộc định dạng và engine.

Một lệnh merge tác động ít khóa vẫn có thể đọc phạm vi lớn nếu điều kiện và tổ chức dữ liệu không giúp chọn tệp. Cần xem kế hoạch, số tệp, byte đọc/ghi, shuffle và thời gian commit.

### 10.2. Phạm vi và bố cục

Lọc nguồn đúng phạm vi và có điều kiện khớp đầy đủ giúp kiểm soát công việc. Phân vùng hoặc clustering có thể hỗ trợ một số tải, nhưng không thêm điều kiện sai để giảm scan.

Ví dụ, nếu khóa có thể đổi ngày nghiệp vụ hoặc cập nhật đơn cũ, chỉ giới hạn đích vào ngày hiện tại có thể làm không khớp dòng cũ và tạo bản sao. Mọi điều kiện tối ưu phải giữ đúng phạm vi đối tượng cần tác động.

### 10.3. Tệp nhỏ và bảo trì

Vi lô quá nhỏ hoặc nhiều thay đổi có thể tạo tệp/metadata cần compaction. Bảo trì phải qua giao thức bảng, giữ snapshot và không làm mất thay đổi đồng thời.

Compaction không tự sửa bản sao nghiệp vụ do merge sai khóa. Giảm tệp và sửa dữ liệu là những mục tiêu cần kiểm chứng riêng.

## 11. Đồng thời, thử lại và công bố

### 11.1. Hai writer cùng khóa

Ngay cả khi mỗi batch có một dòng/khóa, hai batch vẫn có thể tác động cùng khóa. Cần biết mức cô lập, kiểm soát xung đột, thứ tự phiên bản và chính sách thử lại.

Nếu xung đột được phát hiện, có thể cần đọc lại trạng thái và lập kế hoạch lại. Không ép ghi đè để làm job hoàn tất. Một payload cũ hơn phải tiếp tục bị chặn sau retry.

### 11.2. Lỗi sau ghi nhưng trước xác nhận tiến độ

Khi đầu ra đã commit mà xác nhận nguồn thất bại, cùng sự kiện có thể được giao lại. Upsert có phiên bản hoặc ledger sự kiện cần nhận ra nó đã được áp trong phạm vi thiết kế.

Một bảng có giao dịch không tự tạo giao dịch với nguồn ngoài. Cần phối hợp cơ chế giao nhận, checkpoint và đích; đặc biệt với số gia hoặc tác động như gửi thông báo.

### 11.3. Nhiều bảng và báo cáo downstream

Cập nhật bảng trạng thái có thể yêu cầu làm mới fact, dimension, tổng hợp hoặc cache. Một giao dịch một bảng chưa bảo đảm mọi đầu ra đồng thời cùng phiên bản.

Cần quy trình công bố và metadata về phạm vi, phiên bản nguồn, logic và kiểm tra. Nếu một mô hình dbt downstream chỉ xử lý ngày mới, phải xem cách nhận thay đổi cũ; lineage cho biết phụ thuộc nhưng vẫn cần xác định phạm vi nghiệp vụ.

## 12. Các kiểm tra cần có

| Nhóm | Kiểm tra điển hình |
|---|---|
| Khóa | Không thiếu namespace; grain đích duy nhất |
| Nguồn | Op hợp lệ, kiểu đúng, payload đủ theo từng loại thông điệp |
| Phiên bản | Thứ tự nguồn có nghĩa; phát hiện payload khác cùng phiên bản |
| Chống trùng | Bản gửi lại không tạo thực thể hoặc tác động mới |
| Xóa | Bản cũ không làm sống lại; khóa chưa có vẫn xử lý D đúng chính sách |
| Cập nhật từng trường | Phân biệt trường vắng, null và giá trị thực |
| Snapshot đầy đủ | Chỉ áp xóa không khớp sau khi xác nhận phạm vi hoàn chỉnh |
| Đồng thời | Không ghi lùi hoặc bỏ mất thay đổi được chấp nhận |
| Tính đúng | So trạng thái và chỉ số theo khóa, không chỉ số dòng |
| Hiệu năng | Byte/tệp đọc ghi, shuffle, commit và mức phục vụ |

Fixture nên có bản sao, phiên bản cũ đến sau, cùng phiên bản xung đột, xóa trước insert, null và lỗi giữa chừng. Mỗi kiểm tra cần có kết quả kỳ vọng từ ngữ nghĩa, không chỉ sao chép logic của câu merge để tự đối chiếu.

## 13. Bài tập thực hành

### 13.1. Đề bài

Dùng đúng trạng thái và batch ở phần 5. Các biến thể sau độc lập:

1. Nạp lại nguyên batch sau khi lần đầu đã commit.
2. Nhận O2 phiên bản 3, thao tác U, amount 200 sau khi đã có tombstone v4.
3. Nhận O1 phiên bản 6 nhưng amount 130 thay vì 120.
4. Một batch tăng dần không có O3; kỹ sư muốn xóa O3 vì “không còn trong source của merge”.
5. Một thông điệp U chỉ có địa chỉ, không gửi amount; writer dùng null cho mọi trường không có.

Hãy:

- Viết trạng thái đích sau batch gốc và tổng amount hoạt động.
- Nêu hành vi đúng cho từng biến thể.
- Phân biệt kiểm tra hỗ trợ idempotency với kiểm tra phát hiện xung đột.
- Nêu ít nhất ba bằng chứng cần có để nghiệm thu thao tác ghi.

### 13.2. Phần tự đối chiếu

Sau batch gốc: O1 v6 amount 120 và O3 v1 amount 50 hoạt động; O2 v4, O4 v7 là tombstone. Có 4 khóa trạng thái, 2 đơn hoạt động, tổng 170.

**Biến thể 1:** Trạng thái nghiệp vụ không đổi. Log lần thử có thể tăng riêng. Không tạo O3 thứ hai hoặc phiên bản nghiệp vụ mới chỉ vì retry.

**Biến thể 2:** Giữ O2 v4 đã xóa vì 3 < 4. Nếu đã xóa hết dấu phiên bản, cần cơ chế tương đương khác; nếu không có, thiết kế chưa bảo vệ trước tái sinh bản cũ.

**Biến thể 3:** Cùng phiên bản nhưng payload khác là xung đột theo hợp đồng. Không coi như gửi lại bình thường và không chọn tùy ý 120 hay 130. Cần áp quy trình xác minh/nguồn có trách nhiệm.

**Biến thể 4:** Không xóa chỉ vì O3 vắng trong batch tăng dần. Cần tín hiệu D hoặc một snapshot đầy đủ có phạm vi và điều kiện hoàn tất đúng. Đề không cung cấp điều kiện đó.

**Biến thể 5:** Không được tự xóa amount. Cần phân biệt trường vắng với trường được gửi null, cùng semantics cập nhật từng trường. Đoạn upsert trạng thái đầy đủ của bài không được áp nguyên xi cho loại thông điệp khác.

Điều kiện phiên bản và cơ chế ghi giúp retry không tác động lại. Kiểm tra payload cùng phiên bản phát hiện xung đột mà điều kiện `version > old_version` có thể chỉ bỏ qua. Nghiệm thu cần so trạng thái kỳ vọng theo khóa, thử lại/lỗi giữa chừng, kiểm tra bản cũ sau xóa, đồng thời, phạm vi scan và metadata commit.

## 14. Câu hỏi tự kiểm tra

- Vì sao merge theo khóa đúng vẫn có thể sai nếu nguồn có nhiều ứng viên cùng khóa?
- Điều kiện phiên bản nên được phân biệt thế nào với điều kiện nhận diện thực thể?
- Upsert trạng thái đầy đủ khác áp số gia ra sao khi thử lại?
- Một thao tác xóa đã khỏi truy vấn hiện tại còn để lại những phần nào cần quản lý vòng đời?
- Khi nào bỏ tombstone là an toàn và cần bằng chứng gì?
- Một lệnh ghi thành công cần thêm kiểm chứng gì để kết luận sản phẩm dữ liệu đầu cuối đúng?

Thiết kế insert, update, delete, merge và upsert bắt đầu từ grain cùng semantics thay đổi của nguồn. Khi khóa, phiên bản, bản gửi lại, dấu xóa và phạm vi công bố được quản lý rõ, nhóm có thể ghi dữ liệu vào lakehouse một cách kiểm chứng được, thử lại an toàn và giữ khả năng sửa lịch sử.