# Lựa chọn materialization dạng view, table, incremental và ephemeral

## 1. Materialization là quyết định về cách phục vụ dữ liệu

Một model dbt định nghĩa phép biến đổi, còn materialization quy định cách dbt tạo hoặc duy trì kết quả của model trên nền tảng dữ liệu. Cùng một phép tính có thể được thực hiện lúc người dùng truy vấn, được tính trước thành bảng hoặc được cập nhật từng phần. Quyết định này ảnh hưởng đến độ mới, thời gian chờ, chi phí và cách phục hồi khi dữ liệu thay đổi.

Sau bài học, bạn có thể:

- So sánh `view`, `table`, `incremental` và `ephemeral` theo hành vi và tình huống sử dụng.
- Chọn materialization dựa trên tải đọc, tải cập nhật, yêu cầu độ mới và khả năng vận hành.
- Giải thích vì sao `unique_key` hoặc một bộ lọc thời gian chưa đủ chứng minh incremental đầy đủ.
- Kiểm chứng incremental qua nhiều trạng thái: lần đầu, cập nhật, chạy lại và dữ liệu đến muộn.
- Lập kế hoạch đổi materialization và dựng lại lịch sử với phạm vi rõ ràng.

Trong Data Engineering, materialization là một phần của thiết kế warehouse/lakehouse. Nó không thay ingestion, không tự tạo lịch chạy và không tự bảo đảm hợp đồng chất lượng dữ liệu. Một bảng được cập nhật nhanh nhưng bỏ sót đơn hàng vẫn không đáp ứng yêu cầu của tầng phục vụ.

Bài tập trung vào bốn dạng trong tiêu đề. dbt còn hỗ trợ các dạng khác và materialization tùy chỉnh; việc một nền tảng có materialized view không làm nó đồng nghĩa với `view` thông thường hoặc incremental của dbt. Cần xem đúng adapter và phiên bản khi mở rộng phạm vi.

Ví dụ dùng **dbt Core v1, mốc minh họa 1.10.13, `dbt-postgres` 1.9.1 và SQL PostgreSQL**. Đây là bộ phiên bản để xác định phạm vi bài, không phải tuyên bố về bản mới nhất hay bộ công cụ đã chạy trên máy của bạn. Tài nguyên kết nối được giả định đã chuẩn bị trong vùng phát triển; các lệnh và kết quả kỳ vọng dưới đây chưa phải log thực thi thật.

## 2. So sánh nhanh bốn lựa chọn

| Dạng | Đối tượng dữ liệu riêng | Thời điểm tính phần biến đổi | Cách duy trì chính |
|---|---|---|---|
| `view` | View có tên | Khi query sử dụng view, theo kế hoạch của engine | dbt cập nhật định nghĩa view khi chạy |
| `table` | Bảng chứa kết quả | Khi dựng model | Tính lại kết quả truy vấn model để xây bảng |
| `incremental` | Bảng chứa trạng thái tích lũy | Khi khởi tạo và khi cập nhật từng phần | Chọn dữ liệu cần xử lý rồi áp dụng chiến lược cập nhật |
| `ephemeral` | Không tạo relation riêng cho model | Trong SQL của node sử dụng nó | dbt chèn logic dưới dạng CTE vào SQL phụ thuộc |

Cấu hình được đặt bằng `materialized`; adapter triển khai các thao tác cụ thể. Tham chiếu [Materializations](https://docs.getdbt.com/docs/build/materializations) và [materialized config](https://docs.getdbt.com/reference/resource-configs/materialized).

Một bảng incremental nhìn từ công cụ BI vẫn là bảng. Khác biệt quan trọng với `table` ở đây là cách duy trì nội dung qua các lần chạy, không phải một loại bảng nghiệp vụ tự bảo đảm chính xác hơn.

Một model ephemeral vẫn là node logic trong DAG và được tham chiếu bằng `ref()`. Tuy nhiên, nó không trở thành một bảng trung gian dùng chung để mọi consumer cùng đọc kết quả đã tính. Sự tái sử dụng mã và sự tái sử dụng kết quả tính toán là hai chuyện cần phân biệt.

```mermaid
flowchart LR
    S[Nguồn dữ liệu] --> V[View<br/>lưu định nghĩa]
    S --> T[Table<br/>tính lại khi dựng]
    S --> I[Incremental<br/>duy trì trạng thái]
    S --> E[Ephemeral<br/>logic được chèn]
    V --> Q[Truy vấn hoặc model downstream]
    T --> Q
    I --> Q
    E --> Q
```

Sơ đồ mô tả các lựa chọn, không yêu cầu tạo đồng thời cả bốn bản của mọi model. Trong thực tế, mỗi node cần một quyết định có lý do và bằng chứng phù hợp tải của nó.

## 3. Khi nào view là điểm xuất phát hợp lý?

Giả sử một nguồn đơn hàng đã ở warehouse. Một model chỉ đổi tên `order_no` thành `order_id`, ép kiểu ngày và chọn vài cột. Nếu query nhẹ, số consumer ít và cần thấy trạng thái nguồn hiện tại, view là một lựa chọn dễ thử nghiệm.

Cần hiểu đúng độ mới: view phản ánh dữ liệu mà các đối tượng đầu vào của nó cung cấp tại thời điểm đọc theo ngữ nghĩa của engine. Nếu đầu vào là một bảng dbt chỉ cập nhật mỗi đêm, view phía trên không làm dữ liệu đó mới lên từng phút. Nếu ingestion bị trễ, view cũng không sửa được độ trễ ingestion.

Một phép đổi tên nhỏ có thể phù hợp view, nhưng một view chứa join nhiều bảng lớn và tính window phức tạp có thể làm mỗi lần dashboard đọc đều phải xử lý nhiều công việc. Chuỗi view nhiều tầng còn làm khó giải thích tải. Dùng view không có nghĩa chi phí bằng 0; chi phí chủ yếu có thể chuyển từ lịch dựng sang truy vấn của consumer.

Ví dụ suy luận:

- Dashboard chỉ đọc một lần mỗi tuần, phép biến đổi nhẹ: việc tính trước một bảng nhiều lần mỗi ngày có thể chưa đem lại lợi ích.
- Dashboard có nhiều lượt đọc liên tục, cùng phép tổng hợp nặng: cần đo xem có nên tính trước kết quả thành bảng.
- Nguồn vẫn thay đổi, cần các lần đọc nhất quán cho một kỳ báo cáo: ngoài materialization, cần xác định mốc dữ liệu hoặc snapshot thích hợp.

Đo thời gian và chi phí query đại diện trước khi thay. Các cache, tối ưu view và pushdown của engine có thể làm kết quả khác dự đoán đơn giản. Không chọn chỉ từ số dòng hoặc tên thư mục `staging`.

## 4. Table phù hợp khi lợi ích của tính trước lớn hơn chi phí dựng lại

Một model có thể mất thời gian xây dựng nhưng tạo ra kết quả gọn cho hàng nghìn truy vấn downstream. Ví dụ, tổng hợp đơn hàng theo ngày từ một bảng chi tiết lớn giúp các lượt đọc lặp lại dùng dữ liệu đã tính trước.

Với `table`, dữ liệu nguồn mới không tự xuất hiện trong kết quả đã lưu chỉ vì nguồn thay đổi. Độ mới phụ thuộc lần dựng thành công và dữ liệu đầu vào lúc dựng. Nếu job lỗi hoặc chưa chạy, người đọc có thể vẫn thấy trạng thái cũ tùy cơ chế thay bảng và nền tảng.

Khi đánh giá, cần tính cả thời gian dựng, lịch dựng, dung lượng, tải I/O và việc các consumer dùng chung kết quả. Dựng lại toàn bộ có thể vẫn là lựa chọn tốt nếu hoàn thành trong ngân sách và đơn giản hơn việc duy trì trạng thái incremental.

Một bảng nhỏ được tạo từ một truy vấn rất nặng vẫn có thể tốn nhiều công sức dựng. Ngược lại, một bảng tương đối lớn nhưng phép biến đổi đơn giản trên nền tảng thích hợp có thể dựng lại đủ nhanh. Kích thước kết quả không đại diện hoàn toàn cho chi phí truy vấn đầu vào.

Lưu kết quả thành table cũng tạo ranh giới quan sát hữu ích: có thể truy vấn, đối soát và kiểm tra dữ liệu trung gian tại một trạng thái đã dựng. Nhưng bảng trung gian cần chủ sở hữu, thời hạn và lịch cập nhật; không nên tạo hàng loạt chỉ để dễ xem mà thiếu người vận hành.

Các gợi ý về view cho phép biến đổi nhẹ và table cho kết quả được đọc nhiều cần được dùng như giả thuyết ban đầu, rồi kiểm chứng với tải thật. Xem [Best practices for materializations](https://docs.getdbt.com/best-practices/materializations/5-best-practices).

## 5. Ephemeral tái sử dụng logic mà không tạo bảng trung gian

Ephemeral phù hợp một phép biến đổi nhỏ, dùng ở ít node downstream và không cần một endpoint SQL riêng. Chẳng hạn chuẩn hóa tên cột hoặc tách một bước làm sạch ngắn khỏi model chính để người đọc dễ hiểu.

Ví dụ:

```jinja
-- models/int_orders_clean.sql
{{ config(materialized='ephemeral') }}

select order_id, cast(amount as numeric(12, 2)) as amount
from {{ ref('stg_orders') }}
```

Một model downstream dùng `ref('int_orders_clean')`; dbt chèn phần logic liên quan thành CTE, thường có tiền tố nhận diện `__dbt__cte__`. Không có relation độc lập để BI truy vấn trực tiếp. Xem [Ephemeral materialization](https://docs.getdbt.com/docs/build/materializations#ephemeral).

Ba câu hỏi giúp chọn:

1. Consumer có cần tự truy vấn bước này từ công cụ ngoài dbt không?
2. Logic có nặng và được nhiều model dùng lại không?
3. Khi lỗi, việc đọc SQL đã được chèn nhiều tầng có còn dễ kiểm tra không?

Nếu một phép join nặng được chèn vào mười model materialized, mỗi model có thể thực hiện công việc tương tự trong invocation của nó. Không có bảo đảm dbt tính đúng một lần rồi chia sẻ kết quả giữa mười model. Việc engine tối ưu trong một query cũng không tạo một cache kết quả dùng chung giữa các query độc lập.

Ephemeral không đồng nghĩa không tốn compute. Nó giảm số đối tượng được lưu riêng, nhưng chi phí thực thi và độ dài SQL chuyển sang consumer. Khi cần đo thời gian hay chẩn đoán, theo SQL compiled của consumer chứa logic đó; không tìm một bảng ephemeral không tồn tại.

Không chọn ephemeral cho một giao diện dữ liệu cần người dùng truy cập ổn định. Nếu yêu cầu bàn giao là “cung cấp bảng sạch cho nhiều nhóm tự truy vấn”, table hoặc view có tên thường phù hợp giao diện hơn.

## 6. Incremental là thiết kế trạng thái qua nhiều lần chạy

Incremental nên được xem như một thuật toán cập nhật bảng. Cần thiết kế ít nhất:

- Grain và khóa của mỗi dòng kết quả.
- Cách nhận biết những dòng hoặc vùng dữ liệu phải tính lại.
- Cách áp dụng kết quả mới vào dữ liệu đích đã có.
- Cách xử lý cập nhật, dữ liệu đến muộn, xóa và chạy lại.
- Cách khôi phục hoặc dựng lại khi logic/lược đồ thay đổi.

`is_incremental()` trả true trong ngữ cảnh thích hợp khi model được cấu hình incremental, relation đích đã tồn tại dưới dạng bảng và không ở đường đi full refresh. SQL phải hợp lệ cho cả nhánh khởi tạo và nhánh cập nhật. Xem [Configure incremental models](https://docs.getdbt.com/docs/build/incremental-models).

```jinja
select ...
from {{ ref('stg_orders') }}
{% if is_incremental() %}
where ... -- chi ap dung o nhanh cap nhat
{% endif %}
```

Việc thêm cấu hình `materialized='incremental'` chưa tự quyết định bộ lọc. Nếu model luôn đọc toàn bộ nguồn rồi cập nhật lại toàn bộ đích, lợi ích mong đợi có thể không có. Nếu lọc quá hẹp, job có thể chạy rất nhanh nhưng thiếu dữ liệu.

`{{ this }}` tham chiếu relation của model hiện tại. Khi dùng nó để đọc watermark ở đích, phải xử lý cả bảng rỗng và hiểu watermark biểu diễn điều gì. Một timestamp lớn nhất ở một cột nghiệp vụ không tự chứng minh tất cả các bản ghi trước mốc đó đã đến hoặc đã được xử lý.

## 7. Khóa cập nhật và incremental strategy là hai phần của hợp đồng

Giả sử grain là một dòng cho mỗi `order_id`. Khi số tiền của đơn 102 thay đổi, yêu cầu là thay trạng thái đơn đó, không thêm một dòng thứ hai rồi để BI cộng cả hai.

Một số chiến lược thường gặp:

| Chiến lược | Ý tưởng duy trì đích | Cần kiểm tra |
|---|---|---|
| `append` | Thêm các dòng được chọn | Dữ liệu thực sự bất biến? Chạy lại có thêm trùng không? |
| `delete+insert` | Xóa phần đích khớp khóa của dữ liệu đang xử lý, rồi chèn kết quả | Khóa, tính đầy đủ của phần thay thế và giao dịch |
| `merge` | Ghép theo điều kiện, cập nhật dòng khớp và chèn dòng mới theo triển khai | Hỗ trợ adapter/engine và các trường hợp nhiều dòng cùng khóa |
| `insert_overwrite` | Thay vùng/partition theo cơ chế được hỗ trợ | Mỗi partition thay thế đã có dữ liệu đầy đủ chưa? |

Khả năng hỗ trợ phụ thuộc adapter và phiên bản. Không sao chép `merge` hay `insert_overwrite` từ nền tảng khác rồi mặc định có cùng hành vi. Xem [Incremental strategy](https://docs.getdbt.com/docs/build/incremental-strategy).

`unique_key='order_id'` cung cấp khóa dùng cho cơ chế đối sánh phù hợp. Nó không tự khai báo một ràng buộc database ngăn mọi dữ liệu trùng, không tự sửa null và không làm hai dòng đầu vào cùng khóa thành một dòng đúng. Phải kiểm tra đầu vào và đầu ra theo grain. Xem [unique_key](https://docs.getdbt.com/reference/resource-configs/unique_key).

Nếu nguồn chứa nhiều phiên bản của một đơn, cần quy tắc chọn phiên bản trước khi cập nhật. `row_number()` theo timestamp chỉ đủ khi có thứ tự xác định cho trường hợp bằng timestamp; có thể cần thêm sequence hoặc khóa sự kiện. Không để engine tùy ý chọn một dòng rồi gọi đó là trạng thái mới nhất.

Trong lab, nguồn ở mỗi phiên bản chỉ có một dòng cho mỗi đơn, khóa không null. Bài chỉ định rõ `delete+insert` trên nhánh PostgreSQL, thay vì dựa vào default của adapter. Tài liệu [Postgres configurations](https://docs.getdbt.com/reference/resource-configs/postgres-configs) mô tả những chiến lược của adapter; ví dụ không yêu cầu một lệnh MERGE phụ thuộc phiên bản máy chủ.

## 8. Chọn theo tổng tải, không chỉ thời gian một job

Một mô hình ước lượng đơn giản trong một kỳ quan sát:

```text
View:        Q × C_view_query
Table:       R × C_rebuild + Q × C_table_query + C_storage
Incremental: R × C_update + Q × C_table_query + C_storage + C_operations
```

Trong đó Q là số lượt đọc, R là số lần cập nhật, còn C là các chi phí quy đổi về cùng đơn vị đánh giá. Đây là mô hình suy luận, không phải công thức tính phí của một nhà cung cấp. Cần tính thêm lần dựng đầu và full refresh nếu chúng nằm trong kỳ đánh giá.

Ví dụ hoàn toàn giả định, tạm bỏ storage và chi phí vận hành để thấy phép so sánh:

| Đại lượng | Giá trị giả định |
|---|---|
| Số query mỗi ngày | 200 |
| Số lần dựng/cập nhật mỗi ngày | 24 |
| Chi phí một query qua view | 50 đơn vị |
| Chi phí một query đọc bảng đã tính | 2 đơn vị |
| Chi phí dựng lại table một lần | 300 đơn vị |
| Chi phí incremental update một lần | 20 đơn vị |

Từ các giả định đó:

- View: `200 × 50 = 10.000` đơn vị/ngày.
- Table: `24 × 300 + 200 × 2 = 7.600` đơn vị/ngày.
- Incremental: `24 × 20 + 200 × 2 = 880` đơn vị/ngày, trước các chi phí bị bỏ qua.

Không suy ra incremental luôn thắng. Con số 20 chỉ có ý nghĩa nếu phạm vi thay đổi nhỏ, điều kiện lọc hiệu quả và thuật toán tạo kết quả đúng. Với ít lượt đọc, view có thể hợp lý hơn; với dữ liệu biến động lớn, C_update có thể gần hoặc vượt C_rebuild. Nếu phải thường xuyên điều tra sai lệch lịch sử, chi phí vận hành cũng không thể coi là 0.

Một chỉ tiêu chi phí thấp hơn nhưng sai hợp đồng không phải phương án hợp lệ để tối ưu. Trước hết phải đáp ứng tính đúng, độ mới và khả năng phục hồi; sau đó mới so chi phí của các phương án đạt yêu cầu.

Khi đo thật, dùng tải đại diện và cùng kết quả nghiệp vụ. Ghi cả thời gian dựng, thời gian đọc, mức dữ liệu quét, dung lượng, tải dùng chung và tỷ lệ lỗi. Không dùng fixture vài dòng của bài để kết luận tốc độ warehouse ở quy mô lớn.

## 9. Ma trận lựa chọn theo yêu cầu

| Câu hỏi | Hướng xem xét ban đầu | Điều phải kiểm chứng |
|---|---|---|
| Logic nhẹ, cần giao diện SQL có tên? | View | Chi phí đọc và độ mới thực của upstream |
| Kết quả nặng, được nhiều consumer đọc? | Table | Ngân sách dựng lại và lịch cập nhật |
| Dựng lại toàn bộ không đạt ngân sách, có hợp đồng thay đổi đáng tin? | Incremental | Lọc thay đổi, cập nhật/xóa, chạy lại và phục hồi |
| Chỉ tách bước logic nhỏ, ít consumer, không cần query trực tiếp? | Ephemeral | SQL downstream, tải tính lặp và khả năng chẩn đoán |
| Không biết cách nhận biết thay đổi? | Đánh giá lại trước khi chọn incremental | Tính đầy đủ của nguồn, watermark hoặc change feed |
| Cần giao diện để BI/người dùng tự truy vấn? | View hoặc bảng có tên | Quyền, schema và hợp đồng đầu ra |

Các hướng trên là một quy trình ra quyết định, không phải nhãn bắt buộc cho từng tầng. Không có quy tắc mọi staging đều phải view, mọi intermediate phải ephemeral hay mọi fact lớn phải incremental.

Có thể ghi một quyết định ngắn cho mỗi model:

```text
Model: fct_orders
Grain: một dòng cho mỗi order_id
Yêu cầu độ mới: tối đa 1 giờ theo hợp đồng vận hành
Tải đọc: nhiều dashboard dùng chung
Phương án ban đầu: table
Điều kiện xem xét incremental: dựng lại vượt ngân sách và đã xác minh được thay đổi nguồn
Bằng chứng phải có: cập nhật, đến muộn, chạy lại, xóa và đối soát lịch sử
```

Những giá trị trên là mẫu quyết định giả định. Quyết định thật phải có chủ sở hữu, dữ kiện đo và phạm vi áp dụng. Khi yêu cầu thay đổi, cập nhật quyết định thay vì để cấu hình cũ trở thành một mặc định không ai giải thích được.

## 10. Cấu hình materialization và phạm vi áp dụng

Có thể cấu hình ở dự án, YAML thuộc tính hoặc `config()` của model. Một mặc định ở cấp dự án giúp giảm lặp; cấu hình riêng nên xuất hiện khi node có lý do khác biệt.

Trong lab, dùng dự án `de_materialization_lab`:

```yaml
# dbt_project.yml
name: de_materialization_lab
version: '1.0.0'
config-version: 2
profile: de_materialization_lab
require-dbt-version: '==1.10.13'
model-paths: ['models']
test-paths: ['tests']
vars:
  fixture_version: 1
models:
  de_materialization_lab:
    +materialized: view
```

Cấu hình trong các model phía sau chỉ rõ những node cần ephemeral/table/incremental. Tệp nguồn có `config()` materialized cụ thể có thể ghi đè mặc định dự án; phải kiểm tra cấu hình đã được giải quyết khi chẩn đoán, không chỉ nhìn mặc định ở gốc.

Giả định profile `de_materialization_lab` có output `dev`, kết nối tới database `analytics_lab`, schema riêng `dbt_lan`. Tài khoản được cấp quyền phù hợp để tạo, cập nhật và dựng lại các đối tượng lab của chính mình. Profile thực tế ở `config/profiles.yml`, credential do cơ chế được chấp thuận cung cấp; không commit secret. Không chạy ví dụ trạng thái này vào schema có dữ liệu nghiệp vụ.

Cấu trúc cần tạo cho bài thực hành:

```text
de_materialization_lab/
├── dbt_project.yml
├── config/profiles.yml
├── models/
│   ├── stg_orders_fixture.sql
│   ├── int_orders_clean.sql
│   ├── fct_orders_table.sql
│   ├── fct_orders_incremental.sql
│   └── orders_properties.yml
└── tests/
    └── assert_orders_materialization_parity.sql
```

Không có package, seed hay bảng nguồn bên ngoài cần tải. Runtime/adapter/kết nối đã được chuẩn bị riêng; bài tập tập trung vào khác biệt materialization và trạng thái dữ liệu.

## 11. Fixture: ba trạng thái nguồn hiện tại

Nguồn giả định biểu diễn trạng thái hiện tại của từng đơn, không phải log cộng dồn mọi phiên bản. Mọi số tiền dùng cùng một đơn vị quy ước. `updated_at` là timestamp nguồn, được quy ước UTC trong lab; cột dùng kiểu timestamp không timezone để giữ SQL ngắn. Đây không phải thời điểm warehouse tiếp nhận dữ liệu.

| Phiên bản nguồn | order_id | order_date | amount | updated_at |
|---|---|---|---|---|
| 1 | 101 | 2026-11-01 | 100 | 2026-11-01 10:00 |
| 1 | 102 | 2026-11-01 | 200 | 2026-11-01 11:00 |
| 1 | 103 | 2026-11-02 | 300 | 2026-11-02 09:00 |
| 2 | 101 | 2026-11-01 | 100 | 2026-11-01 10:00 |
| 2 | 102 | 2026-11-01 | 180 | 2026-11-03 08:00 |
| 2 | 103 | 2026-11-02 | 300 | 2026-11-02 09:00 |
| 2 | 104 | 2026-11-01 | 50 | 2026-11-03 09:00 |
| 3 | 101 | 2026-11-01 | 100 | 2026-11-01 10:00 |
| 3 | 102 | 2026-11-01 | 180 | 2026-11-03 08:00 |
| 3 | 103 | 2026-11-02 | 300 | 2026-11-02 09:00 |
| 3 | 104 | 2026-11-01 | 50 | 2026-11-03 09:00 |
| 3 | 105 | 2026-10-30 | 70 | 2026-10-31 08:00 |

Phiên bản 2 sửa đơn 102 và bổ sung đơn 104 có ngày nghiệp vụ cũ nhưng timestamp cập nhật mới. Phiên bản 3 bổ sung đơn 105 mà timestamp nguồn cũng đã cũ; dòng này chỉ trở nên sẵn có sau khi ta đã xử lý phiên bản 2. Điều này mô phỏng việc tới muộn mà `updated_at` không phản ánh thời điểm tiếp nhận.

Ba phiên bản là ba trạng thái kế tiếp. Không cộng cả bảng thành một tập 12 đơn. Mỗi lần thực hành chỉ chọn đúng một phiên bản nguồn bằng `fixture_version`.

Tạo `models/stg_orders_fixture.sql`:

```jinja
{{ config(materialized='view') }}
{% set fixture_version = var('fixture_version', 1) %}
{% if fixture_version is not integer or fixture_version not in [1, 2, 3] %}
    {% do exceptions.raise_compiler_error('fixture_version phai la so nguyen 1, 2 hoac 3') %}
{% endif %}

with versions(fixture_version, order_id, order_date, amount, updated_at) as (
    values
        (1, 101, date '2026-11-01', 100, timestamp '2026-11-01 10:00:00'),
        (1, 102, date '2026-11-01', 200, timestamp '2026-11-01 11:00:00'),
        (1, 103, date '2026-11-02', 300, timestamp '2026-11-02 09:00:00'),
        (2, 101, date '2026-11-01', 100, timestamp '2026-11-01 10:00:00'),
        (2, 102, date '2026-11-01', 180, timestamp '2026-11-03 08:00:00'),
        (2, 103, date '2026-11-02', 300, timestamp '2026-11-02 09:00:00'),
        (2, 104, date '2026-11-01', 50, timestamp '2026-11-03 09:00:00'),
        (3, 101, date '2026-11-01', 100, timestamp '2026-11-01 10:00:00'),
        (3, 102, date '2026-11-01', 180, timestamp '2026-11-03 08:00:00'),
        (3, 103, date '2026-11-02', 300, timestamp '2026-11-02 09:00:00'),
        (3, 104, date '2026-11-01', 50, timestamp '2026-11-03 09:00:00'),
        (3, 105, date '2026-10-30', 70, timestamp '2026-10-31 08:00:00')
)

select order_id, order_date, amount, updated_at
from versions
where fixture_version = {{ fixture_version }}
```

Vì giá trị được nhúng vào định nghĩa view lúc dbt dựng model, đổi `--vars` ở một lệnh downstream không tự sửa view staging đã tồn tại. Muốn chuyển phiên bản nguồn trong lab phải chạy lại `stg_orders_fixture` với bộ biến tương ứng. Đây là cách điều khiển fixture, không phải một change feed thật.

## 12. Hai cách duy trì cùng một kết quả nghiệp vụ

### 12.1. Bước làm sạch ephemeral

Tạo `models/int_orders_clean.sql`:

```jinja
{{ config(materialized='ephemeral') }}

select
    order_id,
    order_date,
    cast(amount as numeric(12, 2)) as amount,
    updated_at
from {{ ref('stg_orders_fixture') }}
```

Bước này chỉ ép kiểu, phù hợp mục tiêu minh họa ephemeral nhẹ. Khi xem compiled của hai model phía dưới, bạn sẽ thấy logic làm sạch được chèn vào SQL tương ứng. Không mong đợi một bảng `int_orders_clean` trong schema.

### 12.2. Bản dựng lại toàn bộ bằng table

Tạo `models/fct_orders_table.sql`:

```jinja
{{ config(materialized='table') }}

select order_id, order_date, amount, updated_at
from {{ ref('int_orders_clean') }}
```

Với fixture, bản table được dùng làm đối chiếu kết quả hiện tại sau mỗi lần dựng. Nó không phải một nguồn chân lý độc lập về nghiệp vụ; hai bản cùng sai phép biến đổi vẫn có thể bằng nhau. Vì vậy, bài còn có các số dòng và tổng tiền tính tay từ dữ kiện nguồn.

### 12.3. Bản incremental đọc lại hai ngày theo timestamp nguồn

Tạo `models/fct_orders_incremental.sql`:

```jinja
{{ config(
    materialized='incremental',
    unique_key='order_id',
    incremental_strategy='delete+insert',
    on_schema_change='fail'
) }}

select order_id, order_date, amount, updated_at
from {{ ref('int_orders_clean') }}
{% if is_incremental() %}
where updated_at >= (
    select coalesce(max(updated_at), timestamp '1900-01-01 00:00:00')
           - interval '2 days'
    from {{ this }}
)
{% endif %}
```

Trong nhánh cập nhật, model chọn những dòng có `updated_at` từ watermark ở đích lùi lại hai ngày. Vùng đọc chồng giúp xử lý lại một phần dữ liệu; `delete+insert` theo `order_id` thay trạng thái tương ứng thay vì nối thêm các bản sao của cùng đơn.

Hai ngày là giả định của bài, không phải bảo đảm cho mọi nguồn. Việc đọc chồng có thể giảm sai lệch do đến muộn trong một vùng, nhưng không bắt được mọi dòng có timestamp cũ hơn vùng đó. Cần phân biệt ngày nghiệp vụ `order_date`, timestamp nguồn `updated_at` và thời điểm tiếp nhận dữ liệu. Tham chiếu thảo luận về late-arriving data tại [Incremental models in-depth](https://docs.getdbt.com/best-practices/materializations/4-incremental-models).

Bộ lọc không loại trực tiếp theo `order_date`, nên đơn 104 có ngày nghiệp vụ cũ vẫn được xử lý nếu timestamp cập nhật của nó đủ mới. Ngược lại, đơn 105 sẽ chứng minh giới hạn của việc chỉ dựa vào `updated_at`.

`coalesce` giúp bảng đích rỗng không làm mốc lọc trở thành null. Nó chưa giải quyết timestamp null ở nguồn, timestamp sai ở tương lai hoặc nguồn thay đổi đồng hồ. Các trường hợp này cần hợp đồng và kiểm tra riêng.

### 12.4. Các kiểm tra khóa và đối chiếu hai bản

Tạo `models/orders_properties.yml`:

```yaml
version: 2
models:
  - name: stg_orders_fixture
    columns:
      - name: order_id
        data_tests: [not_null, unique]
      - name: updated_at
        data_tests: [not_null]
  - name: fct_orders_table
    columns:
      - name: order_id
        data_tests: [not_null, unique]
  - name: fct_orders_incremental
    columns:
      - name: order_id
        data_tests: [not_null, unique]
```

Tạo `tests/assert_orders_materialization_parity.sql`:

```sql
select
    coalesce(t.order_id, i.order_id) as order_id,
    t.amount as table_amount,
    i.amount as incremental_amount
from {{ ref('fct_orders_table') }} t
full outer join {{ ref('fct_orders_incremental') }} i
    on t.order_id = i.order_id
where t.order_id is null
   or i.order_id is null
   or t.order_date is distinct from i.order_date
   or t.amount is distinct from i.amount
   or t.updated_at is distinct from i.updated_at
```

Singular data test trả về các dòng khác nhau giữa hai bản; không trả dòng vi phạm khi chúng bằng nhau theo các cột đã nêu. Kiểm tra khóa riêng cần thiết vì một phép join đối chiếu không tự thay thế việc bảo đảm grain.

Test `unique` hoặc `not_null` chỉ kiểm tra thuộc tính đã khai báo. Một bảng thiếu đơn 105 vẫn có thể không trùng khóa và không có null. Phép đối chiếu table/incremental cùng số liệu tính tay cung cấp bằng chứng về tính đầy đủ trong fixture này.

## 13. Lần khởi tạo, cập nhật và chạy lại

### 13.1. Thiết lập lệnh và mốc ban đầu

Mở PowerShell ở gốc dự án. Các lệnh giả định executable đã ở `.venv` và profile được cấp cho vùng lab:

```powershell
$dbt = (Resolve-Path -LiteralPath '.\.venv\Scripts\dbt.exe').Path
$projectDir = (Get-Location).Path
$profilesDir = (Resolve-Path -LiteralPath '.\config').Path
$common = @(
    '--project-dir', $projectDir,
    '--profiles-dir', $profilesDir,
    '--profile', 'de_materialization_lab',
    '--target', 'dev'
)
$versionOne = '{fixture_version: 1}'
$versionTwo = '{fixture_version: 2}'
$versionThree = '{fixture_version: 3}'
```

Trước khi dựng, xác nhận đúng schema lab và các model không đè lên tài nguyên đang được dùng. `--target-path` bên dưới tách artifact theo bước, không tạo schema dữ liệu mới.

```powershell
& $dbt debug @common
if ($LASTEXITCODE -ne 0) { throw 'Ket noi lab chua dat' }

& $dbt run @common --vars $versionOne --select stg_orders_fixture --target-path target/v1_source
if ($LASTEXITCODE -ne 0) { throw 'Chua dung duoc nguon phien ban 1' }

& $dbt run @common --vars $versionOne --select 'fct_orders_table fct_orders_incremental' --full-refresh --target-path target/v1_baseline
if ($LASTEXITCODE -ne 0) { throw 'Chua dung duoc moc ban dau' }
```

Full refresh ở bước này chủ đích khởi tạo lại **hai model fixture được chọn trong lab**, để không dùng nhầm trạng thái còn lại từ lần thực hành trước. Nếu đích incremental chưa tồn tại, lần tạo đầu cũng phải đọc toàn bộ phạm vi nguồn mà model định nghĩa. Không áp lệnh này lên bảng nghiệp vụ chỉ để bắt chước ví dụ.

Sau bước này, staging có 3 dòng; cả table và incremental kỳ vọng có 3 dòng, tổng amount `100 + 200 + 300 = 600`. Không có bảng ephemeral riêng.

Có thể quan sát ở SQL client kết nối đúng database:

```sql
select 'view' as model_kind, count(*) as row_count, sum(amount) as total_amount
from dbt_lan.stg_orders_fixture
union all
select 'table', count(*), sum(amount)
from dbt_lan.fct_orders_table
union all
select 'incremental', count(*), sum(amount)
from dbt_lan.fct_orders_incremental;
```

Nếu schema thực tế khác `dbt_lan`, dùng tên đã xác nhận trong môi trường. Không chỉnh profile sang một đích khác rồi tiếp tục đối chiếu bảng cũ trong client.

### 13.2. Thay nguồn sang phiên bản 2 trước khi cập nhật đích

```powershell
& $dbt run @common --vars $versionTwo --select stg_orders_fixture --target-path target/v2_source
if ($LASTEXITCODE -ne 0) { throw 'Chua dung duoc nguon phien ban 2' }
```

Lúc này, staging view dùng fixture phiên bản 2: 4 dòng, tổng 630. Hai bảng đầu ra chưa được cập nhật nên vẫn 3 dòng và tổng 600. Đây là bằng chứng để phân biệt việc đổi định nghĩa nguồn view với việc cập nhật bảng downstream.

Tiếp tục:

```powershell
& $dbt run @common --vars $versionTwo --select 'fct_orders_table fct_orders_incremental' --target-path target/v2_update
if ($LASTEXITCODE -ne 0) { throw 'Cap nhat phien ban 2 that bai' }

& $dbt test @common --vars $versionTwo --target-path target/v2_test
if ($LASTEXITCODE -ne 0) { throw 'Kiem tra phien ban 2 chua dat' }
```

Lệnh test không có selector ở đây chỉ phù hợp dự án tối thiểu đã nêu; nếu thêm tài nguyên khác, phải chọn lại phạm vi. Trong fixture, cả hai bản kỳ vọng có:

| order_id | amount |
|---|---|
| 101 | 100 |
| 102 | 180 |
| 103 | 300 |
| 104 | 50 |

Tổng là `100 + 180 + 300 + 50 = 630`. Đơn 102 được thay trạng thái; đơn 104 được thêm dù có `order_date` là 1/11.

### 13.3. Chạy lại cùng đầu vào

```powershell
& $dbt run @common --vars $versionTwo --select fct_orders_incremental --target-path target/v2_repeat
if ($LASTEXITCODE -ne 0) { throw 'Chay lai incremental that bai' }

& $dbt test @common --vars $versionTwo --target-path target/v2_repeat_test
if ($LASTEXITCODE -ne 0) { throw 'Kiem tra sau chay lai chua dat' }
```

Sau chạy lại, kỳ vọng incremental vẫn 4 dòng, tổng 630. Phép kiểm tra này đánh giá tính ổn định khi xử lý lại cùng trạng thái đầu vào của lab. Nó không chứng minh mọi pipeline có hook hoặc thao tác ngoài model đều an toàn khi retry.

Nếu dùng append cho những dòng được đọc chồng mà không có cơ chế tránh trùng phù hợp, việc chạy lại có thể chèn lại các đơn đã có. Vùng đọc lại và cơ chế cập nhật phải được thiết kế cùng nhau.

## 14. Dữ liệu đến muộn ngoài vùng đọc lại

Sau phiên bản 2, `max(updated_at)` ở incremental là `2026-11-03 09:00`. Vùng hai ngày bắt đầu ở `2026-11-01 09:00`.

Chuyển nguồn sang phiên bản 3 và dựng lại hai đích như bình thường:

```powershell
& $dbt run @common --vars $versionThree --select stg_orders_fixture --target-path target/v3_source
if ($LASTEXITCODE -ne 0) { throw 'Chua dung duoc nguon phien ban 3' }

& $dbt run @common --vars $versionThree --select 'fct_orders_table fct_orders_incremental' --target-path target/v3_update
if ($LASTEXITCODE -ne 0) { throw 'Lenh cap nhat phien ban 3 that bai' }
```

Đơn 105 mới xuất hiện nhưng có `updated_at = 2026-10-31 08:00`, cũ hơn ngưỡng lọc. Không có gì trong `unique_key` khiến một dòng bị bộ lọc loại bỏ tự trở lại luồng xử lý.

Kết quả kỳ vọng:

| Bản | Số dòng | Tổng amount | Tình trạng đơn 105 |
|---|---|---|---|
| View nguồn | 5 | 700 | Có trong trạng thái nguồn |
| Table sau dựng | 5 | 700 | Được đọc khi tính lại toàn bộ |
| Incremental sau cập nhật thường | 4 | 630 | Bị loại khỏi phần được xử lý |

Lệnh run có thể hoàn tất không lỗi database trong cả hai model. Tuy nhiên, incremental sai yêu cầu đầy đủ của fixture. Chạy phép đối chiếu:

```powershell
& $dbt test @common --vars $versionThree --select assert_orders_materialization_parity --target-path target/v3_parity
$parityExitCode = $LASTEXITCODE
if ($parityExitCode -eq 0) { throw 'Khong thay sai lech du kien; can doi chieu trang thai lab' }
```

Kỳ vọng test trả vi phạm liên quan đơn 105. Mã khác 0 tự nó chưa chứng minh đã gặp đúng lỗi dữ liệu; phải xem result và SQL test để phân biệt test phát hiện sai lệch với lỗi quyền/cú pháp/kết nối. Không đổi kỳ vọng test thành 630 chỉ để làm nó đạt.

Có thể kiểm tra riêng nguyên nhân bằng phép đối chiếu SQL ở phần 12.4 hoặc xem đơn 105 trong staging và đích. Nếu kết quả thực tế không giống kỳ vọng, đối chiếu lại trạng thái ban đầu, phiên bản view nguồn, watermark, bộ lọc và việc có chạy full refresh ngoài kế hoạch hay không.

Trong lab nhỏ này, một cách khôi phục là dựng lại riêng incremental từ nguồn phiên bản 3 còn đầy đủ:

```powershell
& $dbt run @common --vars $versionThree --select fct_orders_incremental --full-refresh --target-path target/v3_rebuild
if ($LASTEXITCODE -ne 0) { throw 'Dung lai incremental chua dat' }

& $dbt test @common --vars $versionThree --target-path target/v3_rebuild_test
if ($LASTEXITCODE -ne 0) { throw 'Doi soat sau dung lai chua dat' }
```

Sau dựng lại, kỳ vọng cả hai bảng có 5 dòng, tổng 700. Điều này khôi phục kết quả của fixture; nó chưa sửa cơ chế gây bỏ sót ở các lần tới muộn tương tự. Một thiết kế vận hành cần watermark tiếp nhận đáng tin, change feed, vùng backfill hoặc cơ chế đối soát/phục hồi phù hợp hợp đồng nguồn.

Không có một cửa sổ lookback hữu hạn tự bảo đảm bắt được dữ liệu trễ không giới hạn. Chọn độ dài cửa sổ cần dựa trên hợp đồng, phân bố trễ quan sát và cơ chế xử lý phần vượt ngưỡng, không chỉ tăng từ hai ngày lên một số lớn tùy ý.

## 15. Những trường hợp incremental còn phải giải quyết

### 15.1. Xóa nguồn không tự trở thành xóa đích

Trong cơ chế delete+insert của lab, phần xóa dựa trên các khóa có trong tập dữ liệu đang xử lý. Nó không phải phép đồng bộ toàn bộ đích theo sự vắng mặt ở nguồn. Nếu một đơn biến mất khỏi nguồn và không có dấu hiệu thay đổi nào được gửi vào tập xử lý, dòng cũ có thể vẫn ở đích.

Nếu nguồn có soft delete, hãy xác định cách đưa khóa và trạng thái xóa vào luồng xử lý. Lọc bỏ ngay `is_deleted = true` trước khi cơ chế cập nhật thấy khóa có thể làm mất tín hiệu cần loại trạng thái cũ. Cần thiết kế giữ cờ xóa trong trạng thái, thao tác xóa riêng hoặc chiến lược đồng bộ phù hợp; không tự thêm một hook xóa rộng chỉ để xử lý mọi trường hợp.

Nếu không có dấu hiệu xóa đáng tin và nguồn thật sự là snapshot đầy đủ, việc đối soát khóa có thể là một phần của thiết kế. Phải biết snapshot có đầy đủ không: một lần trích xuất lỗi chỉ chứa một phần dữ liệu không được diễn giải thành lệnh xóa toàn bộ phần còn lại.

### 15.2. Tổng hợp yêu cầu tính đủ vùng bị ảnh hưởng

Giả sử grain chuyển thành một dòng doanh thu mỗi ngày. Đơn 102 thay amount thì cần tính lại tổng của ngày 1/11 từ đầy đủ các đơn liên quan, không chỉ lấy amount của đơn mới cập nhật làm tổng mới của ngày đó.

Nếu một đơn đổi `order_date`, cả nhóm ngày cũ và nhóm ngày mới có thể bị ảnh hưởng. Chỉ nhìn trạng thái hiện tại của đơn để tính nhóm ngày mới có thể để lại tổng cũ sai. Thiết kế cần xác định các nhóm bị ảnh hưởng hoặc dữ liệu thay đổi đủ thông tin trước/sau.

Khóa incremental khi tổng hợp phải theo grain đầu ra, chẳng hạn `order_date`, không giữ `order_id` chỉ vì nguồn có cột đó. Nếu grain là ngày và thị trường, khóa cũng phải biểu diễn cả hai thành phần theo cơ chế adapter hỗ trợ.

### 15.3. Join với dữ liệu tham chiếu thay đổi

Nếu amount được quy đổi bằng bảng tỷ giá hoặc gán phân loại từ dimension, thay đổi ở bảng tham chiếu có thể làm kết quả của các đơn cũ phải tính lại dù `updated_at` trên đơn không thay đổi. Một watermark chỉ theo bảng đơn không bao phủ tự động mọi phụ thuộc trong DAG.

Hãy liệt kê điều kiện làm đầu ra thay đổi cho mỗi nguồn tham gia. Có thể cần tái tính vùng dữ liệu rộng hơn, dùng phiên bản dimension thích hợp hoặc dựng lại toàn bộ. Không coi việc dbt biết quan hệ `ref()` là nó đã tự phát hiện mọi dòng lịch sử cần cập nhật.

### 15.4. Chạy đồng thời và retry

Hai invocation cùng ghi một bảng incremental có thể tranh chấp hoặc làm trạng thái khó giải thích. Giao dịch và khóa cụ thể phụ thuộc engine/adapter; cần thiết kế điều phối đồng thời, đích riêng hoặc cơ chế tuần tự phù hợp.

Phép chạy lại phiên bản 2 của lab chứng minh một trường hợp cụ thể không làm trùng dữ liệu với đầu vào ổn định. Nếu hook gọi dịch vụ ngoài, đầu vào biến động hoặc job bị ngắt giữa nhiều thao tác, tính an toàn khi chạy lại phải được đánh giá thêm. Một test đạt không phải chứng nhận “exactly once” cho toàn bộ pipeline.

## 16. Đổi logic, lược đồ và materialization

Khi đổi công thức amount trong một model table, lần dựng toàn bộ tiếp theo áp dụng công thức mới cho phạm vi nguồn được đọc. Với incremental, các dòng không được chọn xử lý lại có thể giữ công thức cũ. Cùng một bảng có thể chứa hai cách tính nếu không có kế hoạch chuyển đổi lịch sử.

Phân biệt ba loại thay đổi:

| Thay đổi | Ví dụ | Cần quyết định |
|---|---|---|
| Lược đồ | Thêm cột `currency` | Đích có cột không, kiểu gì, dữ liệu cũ lấy giá trị ở đâu? |
| Logic | Sửa công thức amount | Những dòng lịch sử nào cần tính lại? |
| Cách lưu/duy trì | View sang table; table sang incremental | Khởi tạo trạng thái, quyền, downtime và rollback ra sao? |

`on_schema_change` hỗ trợ kiểm soát một số thay đổi cột trong incremental; nó không tự backfill giá trị cho dữ liệu cũ. Lab chọn `fail` để sự khác biệt lược đồ không âm thầm trôi qua, còn một dự án thật cần quyết định hành vi theo hợp đồng. Tham chiếu [Schema changes in incremental models](https://docs.getdbt.com/docs/build/incremental-models#what-if-the-columns-of-my-incremental-model-change).

Full refresh có thể dựng lại incremental theo truy vấn đầy đủ, nhưng “đầy đủ” vẫn chỉ là phạm vi mà model và nguồn hiện tại cho phép. Nếu ingestion đã xóa lịch sử quá hạn, dựng lại không tự phục hồi dữ liệu đã mất. Nếu có một filter ngày viết ngoài nhánh `is_incremental()`, filter đó vẫn có thể giới hạn lần dựng lại.

Cấu hình `full_refresh` ở tài nguyên có thể ghi đè hành vi của cờ dòng lệnh. Khi lập kế hoạch phải kiểm tra cấu hình cuối cùng và phạm vi model được chọn; không chỉ thấy chữ `--full-refresh` rồi kết luận mọi lịch sử đã được tính lại. Xem [full_refresh config](https://docs.getdbt.com/reference/resource-configs/full_refresh).

Một kế hoạch đổi materialization nên có trình tự cụ thể:

1. Ghi nhận logic, grain, nguồn, dữ liệu đích và các consumer đang dùng.
2. Xác minh adapter hỗ trợ cách tạo mới và các quyền cần thiết.
3. Dựng phương án ở vùng thử nghiệm với dữ liệu đại diện, giữ bản đối chiếu.
4. Kiểm chứng số liệu, độ mới, tải đọc/ghi và những trạng thái incremental liên quan.
5. Xác định cách chuyển consumer, giữ quyền và xử lý đối tượng phụ thuộc.
6. Theo dõi sau chuyển và giữ phương án phục hồi phù hợp retention thực tế.

Việc đổi view sang table có thể làm đổi mốc dữ liệu người dùng nhìn thấy. Việc đổi table sang incremental tạo thêm trách nhiệm theo dõi trạng thái. Đừng coi thay một từ trong `config()` là toàn bộ công việc chuyển đổi vận hành.

## 17. Bằng chứng cần có trước khi chốt lựa chọn

| Nhóm | Cần ghi nhận | Ví dụ từ lab |
|---|---|---|
| Hợp đồng đầu ra | Grain, khóa, cột, ý nghĩa số liệu | Một dòng/đơn, amount cùng đơn vị quy ước |
| Hợp đồng thay đổi | Tạo mới, sửa, tới muộn, xóa | Phiên bản 2 sửa 102, thêm 104; phiên bản 3 tới muộn 105 |
| Cấu hình thực thi | Runtime/adapter, target, materialization/strategy | PostgreSQL, dev, delete+insert theo order_id |
| Trạng thái trước/sau | Relation tồn tại hay không, watermark và dữ liệu | Sau v2 watermark là 3/11 lúc 09:00 |
| Đối soát | Khóa, cột, số dòng, tổng và trường hợp lệch | V3 table 700, incremental 630 trước rebuild |
| Hiệu năng | Dựng đầu, cập nhật, đọc và phục hồi | Chưa đo tải đại diện bằng fixture nhỏ |
| Vận hành | Chủ sở hữu, lịch, retry, đồng thời, retention | Phải thiết kế thêm cho pipeline thật |

Kết quả kỳ vọng của chuỗi thực hành:

| Mốc | Table: dòng/tổng | Incremental: dòng/tổng | Ý nghĩa |
|---|---|---|---|
| Khởi tạo v1 | 3 / 600 | 3 / 600 | Lần đọc toàn bộ ban đầu |
| Cập nhật v2 | 4 / 630 | 4 / 630 | Nhận sửa đổi và đơn có ngày nghiệp vụ cũ |
| Chạy lại v2 | 4 / 630 | 4 / 630 | Không thêm trùng trong trường hợp này |
| Cập nhật thường v3 | 5 / 700 | 4 / 630 | Phơi bày giới hạn watermark/lookback |
| Dựng lại incremental ở v3 | 5 / 700 | 5 / 700 | Khôi phục fixture từ nguồn còn đầy đủ |

Đây là bảng kỳ vọng suy ra từ dữ kiện, không phải kết quả đã chạy. Khi thực hành, thêm kết quả thật và định danh invocation; nếu khác kỳ vọng, giữ bằng chứng để điều tra.

Trong CI, chỉ kiểm tra một lần trên schema trống chủ yếu đi qua đường tạo ban đầu. Để kiểm tra incremental, cần giữ trạng thái qua các bước có chủ đích hoặc tạo trạng thái kiểm thử tương đương. Tách đích CI theo job giúp tránh những lần chạy khác làm thay watermark trong lúc kiểm tra.

Artifact riêng giúp giữ manifest, SQL và run results theo từng bước. Nó không tự tách trạng thái database; các lệnh của lab vẫn ghi vào cùng hai bảng để mô phỏng tiến trình. Ghi rõ sự khác biệt này trong báo cáo để người đọc không nhầm `target/v3_update` là schema dữ liệu mới.

## 18. Bài tập lựa chọn và kiểm chứng

### Bài A — Chọn một phương án ban đầu

Bốn ca dưới đây độc lập:

1. Một bước chỉ đổi tên và ép kiểu vài cột của nguồn nhỏ. Hai model dùng nó; không ai cần query bước này từ BI. Logic được giữ ở SQL dbt để dễ đọc.
2. Một mart tính tổng hợp nặng, được nhiều dashboard đọc. Dựng lại toàn bộ mỗi giờ đang hoàn thành đủ nhanh và có đối soát tốt.
3. Một bảng sự kiện lớn, mới chủ yếu được thêm; dựng lại toàn bộ vượt ngân sách. Nhóm đã có định danh ổn định, mốc tiếp nhận đáng tin và cơ chế xử lý bản sửa/xóa theo hợp đồng.
4. Một giao diện SQL có tên cho nhóm phân tích, phép biến đổi nhẹ; cần quan sát nguồn đang sẵn có và tải truy vấn hiện tại thấp.

Với mỗi ca, chọn phương án ban đầu trong bốn dạng, nêu một lý do và một điều kiện khiến bạn xem xét lại. Không chọn chỉ theo tên tầng dữ liệu.

### Bài B — Tính trạng thái incremental

Dùng đúng fixture và code của bài, không thêm dòng ngoài đề:

1. Sau v1, `max(updated_at)` là mốc nào?
2. Tại lần cập nhật v2, mốc bắt đầu đọc lại là gì? Đơn 104 có được chọn không, dù `order_date` cũ?
3. Vì sao đơn 102 không tạo thêm một dòng thứ hai theo chiến lược và khóa của lab?
4. Sau v2, mốc đọc lại của v3 là gì? Đơn nào bị bỏ sót và tổng lệch bao nhiêu?
5. Khóa không null và không trùng ở đích có đủ phát hiện phần bỏ sót này không?

### Bài C — Thay strategy và mục đích kiểm tra

Giả sử một phiên bản thử nghiệm dùng append cho tập đọc chồng và không có cơ chế tránh trùng khác.

1. Có được kỳ vọng việc chạy lại v2 giữ nguyên một dòng/đơn không?
2. Việc đặt một kiểm tra `unique` sau chạy có ngăn trước thao tác chèn trùng không?
3. Nếu chọn delete+insert nhưng tập nguồn đang xử lý có hai dòng cùng order_id, có nên mặc định đầu ra sẽ được deduplicate đúng không?
4. Nêu phép kiểm tra nguồn cần có trước khi cập nhật một model yêu cầu một dòng/đơn.

### Bài D — Đánh giá chi phí theo giả định

Dùng các chi phí ở phần 8, vẫn bỏ qua storage và vận hành. Giữ 24 lần cập nhật/ngày, nhưng giảm số query xuống 20/ngày.

1. Chi phí view và table là bao nhiêu?
2. Kết quả đó có đủ khẳng định view sẽ rẻ hơn trong một warehouse thật không?
3. Vì sao không chọn incremental chỉ từ con số tính được nếu chưa biết cách xử lý dữ liệu tới muộn?

### Bài E — Lập kế hoạch chuyển đổi

Một nhóm đang có table dựng lại hàng đêm. Nhóm muốn đổi sang incremental vì bảng lớn hơn, nhưng chưa biết:

- `updated_at` có luôn đổi khi bản ghi sửa hay không.
- Nguồn thể hiện xóa bằng cách nào.
- Dữ liệu tới muộn tối đa bao lâu.
- Nguồn còn giữ đủ lịch sử để dựng lại không.

Hãy viết các bước khảo sát/kiểm chứng cần hoàn thành và một phương án tiếp tục phục vụ trong khi các thông tin đó chưa được xác minh. Chỉ rõ bằng chứng nào cần trước khi thay cách duy trì bảng hiện tại.

## 19. Gợi ý tự đối chiếu

### Đối chiếu bài A

1. Ephemeral là một phương án ban đầu hợp lý vì bước nhẹ, ít consumer và không cần endpoint riêng. Xem lại nếu logic nặng lên, số consumer tăng hoặc người dùng cần query trực tiếp.
2. Table có lý do rõ ràng: tính trước phục vụ nhiều lượt đọc, dựng lại vẫn trong ngân sách và dễ đối soát. Chỉ cân nhắc incremental khi có bằng chứng cần tối ưu và đã thiết kế tính đúng của việc cập nhật từng phần.
3. Incremental là ứng viên, với strategy cụ thể theo tính chất dữ liệu và adapter. Mốc tiếp nhận/định danh là điều kiện hỗ trợ, chưa thay cho kiểm chứng retry, sửa/xóa và phục hồi.
4. View là một phương án hợp lý cho giao diện có tên và logic nhẹ. Xem lại khi query chậm, chi phí đọc tăng hoặc yêu cầu là dữ liệu cố định theo kỳ chứ không phải trạng thái nguồn tại lúc đọc.

Đáp án có thể có phương án khác nếu thêm ràng buộc hợp lý và nêu bằng chứng cần lấy. Không có sự đảm bảo hiệu năng chỉ từ bốn nhãn trên.

### Đối chiếu bài B

1. Mốc sau v1 là `2026-11-02 09:00`.
2. Lùi hai ngày cho ngưỡng `2026-10-31 09:00`. Đơn 104 có `updated_at = 2026-11-03 09:00`, nên được chọn. Bộ lọc không dựa vào `order_date`.
3. Trong dữ liệu lab khóa nguồn duy nhất; chiến lược delete+insert loại trạng thái cũ theo khóa được xử lý rồi chèn trạng thái hiện tại. Phải kiểm tra đầu ra, không coi cấu hình khóa là ràng buộc chống trùng tự động.
4. Sau v2 watermark là `2026-11-03 09:00`; ngưỡng v3 là `2026-11-01 09:00`. Đơn 105 có timestamp `2026-10-31 08:00` nên bị loại, làm incremental thiếu 70 so với tổng 700.
5. Không. Tập còn lại vẫn có bốn khóa khác nhau, không null. Cần kiểm tra tính đầy đủ hoặc đối chiếu phù hợp ngoài kiểm tra khóa.

### Đối chiếu bài C

Append trên vùng đọc chồng có thể thêm lại các đơn cũ. Test chạy sau có thể phát hiện trùng nhưng không tự ngăn dữ liệu trùng được ghi trước đó. Nếu cần chặn trước, thiết kế kiểm tra đầu vào/phạm vi điều phối và ràng buộc phù hợp với nền tảng; vẫn phải có cách xử lý lại khi lỗi.

Delete+insert không phải một thuật toán chọn phiên bản nghiệp vụ trong tập nguồn có trùng khóa. Cần kiểm tra null/duy nhất theo grain, rồi chuẩn hóa nhiều phiên bản bằng quy tắc thứ tự xác định khi nguồn cho phép. Nếu không có dữ kiện để xác định bản đúng, phải làm rõ hợp đồng nguồn thay vì chọn tùy ý.

### Đối chiếu bài D

View: `20 × 50 = 1.000` đơn vị/ngày. Table: `24 × 300 + 20 × 2 = 7.240` đơn vị/ngày.

Đây chỉ là hệ quả của các giả định đã cho. Chi phí thật còn phụ thuộc engine, cache, phạm vi dữ liệu quét, storage, lịch cập nhật và tải dùng chung. Incremental chỉ là phương án hợp lệ nếu đáp ứng cùng hợp đồng dữ liệu; chi phí giả định thấp không bù cho việc bỏ sót dữ liệu.

### Đối chiếu bài E

Cần xác minh hợp đồng thay đổi nguồn bằng dữ kiện: cập nhật có đổi marker không, marker có thứ tự/độ đầy đủ ra sao, cách nhận biết xóa, phân bố và giới hạn trễ, retention và khả năng dựng lại. Xác định grain/khóa, strategy được adapter hỗ trợ và các dependency có thể làm đầu ra cũ thay đổi.

Tiếp theo dựng một bản thử nghiệm riêng; kiểm tra khởi tạo, cập nhật, dữ liệu tới muộn trong/ngoài vùng, chạy lại, xóa, đổi logic và đối soát với một phạm vi có kết quả đáng tin. Đo cả tải cập nhật và tải phục hồi. Giữ cơ chế table hiện hành nếu nó còn đáp ứng phục vụ trong giai đoạn khảo sát; nếu không, cần điều chỉnh lịch/tài nguyên/phạm vi theo yêu cầu được thống nhất, không đổi sang một incremental chưa biết tính đầy đủ.

Trước khi chuyển, phải có cách xử lý trường hợp vượt giả định và kế hoạch phục hồi dựa trên dữ liệu còn giữ. Một bản thử nghiệm chạy nhanh trên schema trống không đủ thay thế các bằng chứng đó.

## 20. Tiêu chí bàn giao lựa chọn materialization

Một lựa chọn có thể được bàn giao khi người nhận hiểu được:

- Vì sao model cần hoặc không cần một relation có tên và kết quả tính trước.
- Độ mới thực tế đến từ nguồn, lịch dựng và các tầng lưu kết quả nào.
- Chi phí nào đã đo, trên tải nào, và những giả định nào còn chưa kiểm chứng.
- Với incremental: grain, khóa, tập xử lý, strategy và cách đối phó với thay đổi lịch sử.
- Các kiểm tra tính đúng, khả năng chạy lại và phương án phục hồi đã có bằng chứng đến đâu.
- Chủ sở hữu và kế hoạch xem xét lại khi tải, hợp đồng nguồn hoặc logic thay đổi.

Fixture của bài cho thấy bốn dạng phục vụ những mục tiêu khác nhau. View theo trạng thái đầu vào, table tính lại kết quả, ephemeral tách logic trong SQL downstream, còn incremental duy trì trạng thái qua các lần chạy. Việc lựa chọn trong warehouse hoặc lakehouse cần nối đặc điểm đó với hợp đồng dữ liệu và bằng chứng vận hành; không chỉ với mong muốn làm một job chạy nhanh hơn.