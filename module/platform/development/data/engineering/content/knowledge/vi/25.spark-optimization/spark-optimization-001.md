# Đọc logical plan, physical plan và thông tin runtime

## 1. Bắt đầu tối ưu từ một câu hỏi có thể kiểm chứng

Một truy vấn Spark chậm có thể do quét phạm vi lớn, join làm nhân dòng, shuffle nhiều, task lệch, một UDF khó tối ưu hoặc sink ghi chậm. Nhìn thấy một toán tử Exchange hay Sort chưa đủ để quyết định phải xóa nó.

Một cách điều tra có căn cứ cần ba lớp:

| Lớp | Trả lời câu hỏi | Giới hạn |
|---|---|---|
| Logical plan | Công việc có nghĩa gì, cột và điều kiện được hiểu ra sao? | Chưa phải số đo tài nguyên đã dùng |
| Physical plan | Engine dự định dùng scan, join, aggregate và phân bố nào? | Có thể thay đổi khi adaptive execution hoạt động |
| Runtime | Thực tế có bao nhiêu dòng/byte/task, chậm hoặc lỗi ở đâu? | Cần định nghĩa metric, scope và bằng chứng đầy đủ |

Tối ưu cần nối ba lớp với một hợp đồng kết quả. Nếu một bản sửa chạy nhanh vì lọc mất giao dịch bắt buộc, nó đã đổi bài toán chứ chưa giải quyết hiệu năng.

Bài dùng một báo cáo doanh số giả lập tự chứa, phù hợp bối cảnh biến đổi dữ liệu và vận hành kho dữ liệu/lakehouse. Plan và telemetry được rút gọn để học; code chưa được chạy trên cluster thật trong quá trình viết.

## 2. Trước khi đọc plan, chốt đúng truy vấn và input

### 2.1. Một truy vấn có thể được dùng cho nhiều action

Một DataFrame report có thể được dùng bởi:

```python
report.count()
report.collect()
report.write.parquet(output_path)
```

Ba lời gọi yêu cầu kết quả khác nhau. count chỉ cần số dòng report; write cần tính dữ liệu output và thực hiện ghi/commit theo connector.

Không xem plan của count rồi gọi đó là kế hoạch đầy đủ của write. Một số cột/biểu thức có thể không cần cho count và được bỏ khỏi đường thực thi tương ứng.

Tên biến giống nhau cũng không bảo đảm đã dùng lại dữ liệu materialize: nếu chưa có cache/persist hoặc cơ chế reuse phù hợp, các action có thể tính lại phần cần thiết.

### 2.2. Thông tin tối thiểu để so hai lần chạy

Giữ:

- Code revision và câu query/logic cần điều tra.
- Input snapshot/cutoff, selector/phạm vi ngày và loại workload.
- Spark version, connector/table format và schema.
- Cấu hình liên quan như AQE, shuffle, join hints, timezone/ANSI nếu ảnh hưởng.
- Tài nguyên yêu cầu và executor thực sự có trong khoảng đo.
- Action cuối, trạng thái cache và đích output.
- Application/attempt, SQL execution, stage/task attempt liên quan.
- Các kiểm tra tính đúng và publication.

Không chọn baseline chỉ theo app name hoặc query text gần giống. Hai run cùng SQL có thể đọc input/metadata hoặc chạy với tài nguyên khác.

### 2.3. Plan là cây phụ thuộc, không phải nhật ký theo thứ tự dòng code

Tìm các leaf nguồn và đi theo dữ liệu lên output. Nhánh join có thể chạy song song/đan xen. Engine có thể kết hợp hoặc sắp xếp lại các phép toán hợp lệ về ngữ nghĩa.

Các ID như a#17, plan_id hoặc codegen ID giúp liên kết trong ngữ cảnh nhưng có thể đổi qua lần compile. Đừng so text plan từng ký tự rồi kết luận truy vấn đã đổi nghĩa chỉ vì số ID khác.

## 3. Đọc logical plan qua bốn mức

### 3.1. Parsed logical plan: ý định còn chưa được phân giải hết

Khi đọc SQL, parser tạo cây từ cú pháp. Ở giai đoạn này, tên table/cột và một số biểu thức còn chưa được gắn đầy đủ với schema.

Sơ đồ học tập:

```text
'Aggregate ['a.region], [sum('s.net_minor)]
└─ 'Filter [ngày, trạng thái, active]
   └─ 'Join [s.account_id = a.account_id]
      ├─ 'sales s
      └─ 'accounts a
```

Dấu nháy/kiểu in unresolved có thể khác theo engine. Điều cần đọc là tên nào chưa được giải và cây có diễn đạt đúng cấu trúc query không.

Parsed plan không chứng minh table tồn tại, cột đúng kiểu hoặc join có cardinality như mong muốn.

### 3.2. Analyzed logical plan: tên và kiểu đã được gắn với schema

Analyzer kiểm tra tài nguyên/cột, giải alias và kiểu theo quy tắc của runtime.

Các câu hỏi:

- s.account_id và a.account_id thật sự trỏ tới cột nào?
- Điều kiện so ngày dùng DATE hay string/timestamp?
- net_minor và SUM trả kiểu gì?
- Có implicit cast bất ngờ giữa hai khóa join không?
- Sau join, cột trùng tên đã được phân biệt chưa?

Một analyzed plan hợp lệ chưa chứng minh dữ liệu đúng nghiệp vụ. account_id có thể trùng ở dimension hoặc net_minor sai đơn vị dù kiểu hợp lệ.

### 3.3. Optimized logical plan: các phép biến đổi giữ nghĩa

Optimizer áp dụng các quy tắc để tạo cách diễn đạt phù hợp hơn, chẳng hạn bỏ cột không dùng hoặc đưa điều kiện tới nhánh hợp lệ.

Sơ đồ ví dụ:

```text
Aggregate [region], [SUM(net_minor)]
└─ Project [region, net_minor]
   └─ Inner Join [account_id]
      ├─ Project [account_id, net_minor]
      │  └─ Filter [sale_date=ngày, status=settled]
      │     └─ sales
      └─ Project [account_id, region]
         └─ Filter [active=true]
            └─ accounts
```

Đây là schematic, không phải output bảo đảm từ mọi runtime. Sự di chuyển filter trong một inner join không cho phép người viết tùy ý di chuyển filter của mọi outer join.

Chỉ gọi đó là tối ưu giữ nghĩa khi hợp đồng truy vấn không thay đổi. Nếu người sửa thêm active=true mà query cũ cần cả inactive, đó là thay yêu cầu nghiệp vụ.

### 3.4. Physical plan: cây thực thi được chọn

Physical plan có thể có FileScan, HashAggregate, SortMergeJoin, BroadcastHashJoin hoặc Exchange. Nó hiện thực logical operations theo chiến lược cụ thể.

EXPLAIN EXTENDED hiển thị nhiều mức parsed/analyzed/optimized/physical; FORMATTED giúp tách dàn ý vật lý và chi tiết. COST hiển thị statistics khi có, không phải thời gian hoặc hóa đơn thực tế. [Các chế độ EXPLAIN](https://spark.apache.org/docs/latest/sql-ref-syntax-qry-explain.html).

Một logical aggregate có thể thành partial aggregate, exchange và final aggregate. Không đếm hai HashAggregate rồi kết luận dữ liệu bị cộng hai lần: chúng có thể là hai bước của cùng phép tổng hợp phân tán.

### 3.5. Gọi explain đúng mục đích

```python
report.explain(mode="extended")
report.explain(mode="formatted")
report.explain(mode="cost")
```

report là DataFrame đã được định nghĩa; từng mode dùng để trả lời câu hỏi khác nhau. explain không thực hiện phép ghi output hay xác minh mọi dòng dữ liệu. [API DataFrame.explain](https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.explain.html).

SQL tương ứng có thể dùng EXPLAIN FORMATTED trước SELECT cần phân tích.

Không gọi EXPLAIN COST rồi đọc sizeInBytes như “số bytes tính phí”. Đó là ước lượng/kích thước theo statistics của plan, khác usage/billing và có thể chưa đúng với thực tế.

## 4. Đọc physical plan bằng yêu cầu dữ liệu

### 4.1. Scan: nguồn, phạm vi và cột

Ở một file/table scan, tìm:

- Nguồn/snapshot/table cụ thể.
- Các cột cần đọc.
- Điều kiện partition/file và predicate được đẩy xuống nếu nguồn hỗ trợ.
- Điều kiện còn được giữ để Spark áp dụng.
- Statistics và nguồn thông tin dùng để chọn plan.
- Batch/columnar behavior nếu output thể hiện.

Các mục như ReadSchema, PartitionFilters, PushedFilters, DataFilters có thể xuất hiện khác theo source V1/V2/runtime.

ReadSchema ít cột là bằng chứng về cột được yêu cầu; chưa tự là metric bytes đã đọc. PushedFilters không chứng minh mọi file không cần đã bị bỏ hoàn toàn.

### 4.2. Filter và Project: tìm nơi dữ liệu giảm

Với bảng sales rộng, chỉ cần account_id/net_minor sau khi lọc ngày/trạng thái. Nếu plan vẫn đưa payload lớn không dùng qua shuffle, đó là điều đáng điều tra.

Ngược lại, một Project lặp trong text plan chưa tự là một lần ghi/đọc bảng trung gian. Nó có thể được kết hợp trong execution.

Hỏi đúng phạm vi: filter giảm bao nhiêu dòng ở source/engine, và những dòng bị bỏ có đúng yêu cầu không?

### 4.3. Exchange: chi phí để thỏa phân bố

Exchange có thể phục vụ:

- Phân phối hai nhánh join theo khóa.
- Gom dữ liệu cùng group để tổng hợp.
- Thỏa yêu cầu partition/order của bước sau.
- Broadcast một nhánh theo chiến lược tương ứng.

Có Exchange không tự là lỗi. Muốn giảm nó phải giữ được yêu cầu của phép tính hoặc chọn một kế hoạch hợp lệ khác.

Một mục hashpartitioning(account_id,400) không có nghĩa có 400 executor. Nó nói về phân vùng theo kế hoạch tại ranh giới đó; số task thực còn cần đọc runtime/AQE.

### 4.4. Join strategy cần đọc cùng điều kiện

Với mỗi join:

```text
Loại join là gì?
Khóa và cast có đúng không?
Build/probe side nếu có là bên nào?
Kích thước và cardinality hai nhánh trước join?
Có sort/exchange để đáp ứng điều kiện không?
Output rows có phù hợp hợp đồng không?
```

SortMergeJoin có thể hợp lý cho hai nhánh lớn cần phân phối. BroadcastHashJoin có thể phù hợp với một nhánh đủ nhỏ theo điều kiện tài nguyên/kiểu join. Không dùng tên strategy làm bảng xếp hạng “tốt/xấu” cho mọi input.

Một broadcast hint không làm dữ liệu lớn trở nên nhỏ và không loại bỏ nhu cầu memory/timeout theo nền tảng.

### 4.5. Sort, codegen và chuyển biểu diễn

Sort có thể phục vụ join hoặc yêu cầu thứ tự; nó không nhất thiết do code gọi orderBy cho output.

Whole-stage code generation có thể kết hợp nhiều toán tử. Các ký hiệu như *(2) hoặc codegen id không phải stage ID trong Jobs/Stages UI.

ColumnarToRow hoặc các ranh giới object/Python cho biết một bước chuyển biểu diễn theo kế hoạch. Đừng cộng mỗi node này thành một “job riêng”; cần xem execution mapping.

Những dấu hiệu đó là nơi đặt câu hỏi về chi phí, không phải lệnh xóa toán tử bằng mọi giá.


## 5. Fixture lớn: nối query, plan và runtime

### 5.1. Hợp đồng của báo cáo

Tình huống giả lập là báo cáo giao dịch đã chốt theo vùng, cho ngày `2026-11-20`. Mỗi run đọc cùng hai snapshot bất biến:

| Input | Quy mô và quy tắc |
|---|---|
| `sales_snapshot_s17` | 60.000.000 giao dịch của nhiều ngày; `sale_id` duy nhất; phân vùng theo `sale_date` |
| Phân vùng ngày đích | 4.000.000 dòng trước điều kiện trạng thái |
| `accounts_snapshot_a9` | 50.000 tài khoản; mỗi `account_id` xuất hiện đúng một lần |
| Tài khoản active | 10.000 dòng; `region` thuộc north/south/east/west |
| Đơn vị tiền | `net_minor` là số nguyên theo đơn vị tiền nhỏ nhất; không chuyển sang float |

Khóa join, ngày, trạng thái, vùng và số tiền trong fixture đều không null. Tổng tiền nằm trong miền biểu diễn của kiểu tổng được dùng. Tính duy nhất và các điều kiện này là giả định đã được xác nhận cho snapshot, không được suy ra chỉ từ plan.

Yêu cầu nghiệp vụ là chỉ lấy giao dịch `settled` thuộc tài khoản active tại snapshot `a9`. Đây là tra cứu theo snapshot đó, không phải tra cứu lịch sử hiệu lực theo thời điểm giao dịch.

Query học tập:

```sql
SELECT
    a.region,
    COUNT(*) AS sale_count,
    SUM(s.net_minor) AS net_total_minor
FROM sales_snapshot_s17 AS s
INNER JOIN accounts_snapshot_a9 AS a
    ON s.account_id = a.account_id
WHERE s.sale_date = DATE '2026-11-20'
  AND s.status = 'settled'
  AND a.active = TRUE
GROUP BY a.region
```

Action đo là `collect` của kết quả bốn vùng, không thêm `ORDER BY` trong Spark. Nhờ số vùng bị giới hạn và đã biết, kết quả đưa về driver rất nhỏ. Không áp dụng cách collect này cho bảng chi tiết hàng triệu giao dịch.

Đối chiếu kết quả kỳ vọng:

| region | sale_count | net_total_minor |
|---|---:|---:|
| north | 1.200.000 | 30.000.000 |
| south | 900.000 | 18.000.000 |
| east | 600.000 | 12.000.000 |
| west | 540.000 | 12.000.000 |
| Tổng để đối chiếu | 3.240.000 | 72.000.000 |

Không cộng thêm dòng “Tổng” vào output query: đó chỉ là dòng kiểm tra của tài liệu.

### 5.2. Đường đi của cardinality

Số dòng theo các ranh giới ngữ nghĩa:

```text
sales toàn snapshot                       60.000.000
  └─ chọn sale_date                       4.000.000
      └─ status = settled                 3.600.000
          └─ inner join active accounts   3.240.000
              └─ group by region                  4
```

Các số là kết quả fixture, không phải mọi node trong UI đều sẽ hiện đúng một metric riêng tương ứng. Connector có thể thực hiện một phần filter; một số ranh giới đã được engine hợp nhất.

Ta tính được:

- Phân vùng ngày đích chứa `4.000.000 / 60.000.000 ≈ 6,67%` số dòng snapshot.
- Filter trạng thái giữ `3.600.000 / 4.000.000 = 90%` dòng ngày đích.
- Join giữ `3.240.000 / 3.600.000 = 90%` dòng sau trạng thái.
- Có `360.000` giao dịch settled không khớp tài khoản active. Chúng bị loại đúng hợp đồng.

Tỷ lệ số dòng không đồng nghĩa tỷ lệ bytes hoặc thời gian. Một tập nhỏ dòng có thể chứa giá trị rộng hơn; còn metadata, mở file và scheduling có chi phí riêng.

Nếu dimension không còn duy nhất theo khóa, một sale có thể khớp nhiều dòng và làm tổng bị nhân. Phải kiểm tra điều này trước khi giải thích join output tăng là “Spark đọc nhiều lần”.

### 5.3. Bối cảnh execution R0

Các tên/ID dưới đây chỉ là nhãn fixture, không trỏ đến môi trường thật:

```text
run                  R0
application          app-plan-lab-01
application attempt  0
SQL execution        42
input                s17 + a9
action               report.collect()
available cores      24 trong khoảng đo
AQE                  bật
shuffle partitions   400 trước adaptive
broadcast threshold  16 MiB cho planning và adaptive trong fixture
cache                chưa materialize input
failed/speculative   không có attempt lỗi hoặc speculative
wall time            120 giây, từ bắt đầu action đến nhận đủ kết quả
```

Đây là cấu hình chọn cho bài, không phải danh sách default cần chép vào production.

Ở thời điểm compile R0, ước lượng nhánh active accounts là `512 MiB`, trong khi dữ liệu nhánh này khi materialize nhỏ hơn nhiều. R0 không có join hint. Kế hoạch ban đầu được ghi nhận là SortMergeJoin.

Việc estimate cao là một bằng chứng cần điều tra. Chưa nên kết luận “chỉ cần cập nhật stats là nhanh hơn đúng X giây” trước khi có run so sánh.

### 5.4. Physical plan ban đầu

Dưới đây là sơ đồ rút gọn, bỏ expression ID, cast không liên quan và wrapper. Không sao chép nó để yêu cầu mọi bản Spark phải in giống hệt.

```text
AdaptiveSparkPlan isFinalPlan=false
└─ HashAggregate final [region], [count, sum]
   └─ Exchange hashpartitioning(region, 400)
      └─ HashAggregate partial [region], [partial_count, partial_sum]
         └─ Project [region, net_minor]
            └─ SortMergeJoin [account_id], [account_id], Inner
               ├─ Sort [account_id]
               │  └─ Exchange hashpartitioning(account_id, 400)
               │     └─ Filter [status=settled]
               │        └─ Scan sales [ngày đích; các cột cần thiết]
               └─ Sort [account_id]
                  └─ Exchange hashpartitioning(account_id, 400)
                     └─ Filter [active=true]
                        └─ Scan accounts [account_id, region, active]
```

Đọc được ba yêu cầu phân bố: hai nhánh chuẩn bị cho join, rồi kết quả partial aggregate chuẩn bị cho final aggregate.

Sơ đồ không khẳng định mọi Sort đã thực sự chạy. Đây là plan trước khi adaptive có đầy đủ số đo.

### 5.5. Physical plan cuối của R0

Trong fixture, AQE quan sát nhánh phải nhỏ và chọn broadcast hash join. Fact shuffle đã materialize trước quyết định này.

```text
AdaptiveSparkPlan isFinalPlan=true
└─ HashAggregate final [region], [count, sum]
   └─ AQEShuffleRead coalesced [1 read partition]
      └─ ShuffleQueryStage 2
         └─ Exchange hashpartitioning(region, 400)
            └─ HashAggregate partial [region], [partial_count, partial_sum]
               └─ Project [region, net_minor]
                  └─ BroadcastHashJoin [account_id], Inner, BuildRight
                     ├─ AQEShuffleRead local
                     │  └─ ShuffleQueryStage 0
                     │     └─ Exchange hashpartitioning(account_id, 400)
                     │        └─ Filter [status=settled]
                     │           └─ Scan sales [ngày đích]
                     └─ BroadcastQueryStage 3
                        └─ BroadcastExchange [hashed account_id]
                           └─ AQEShuffleRead local
                              └─ ShuffleQueryStage 1
                                 └─ Exchange hashpartitioning(account_id, 400)
                                    └─ Filter [active=true]
                                       └─ Scan accounts
```

AQE có thể dùng runtime statistics để đổi join strategy, gộp các shuffle partition nhỏ và chọn local shuffle reader khi phù hợp. Khả năng và cấu hình cần được đối chiếu với phiên bản triển khai. [AQE trong Spark 3.5.7](https://spark.apache.org/docs/3.5.7/sql-performance-tuning.html#adaptive-query-execution).

Có bốn điều cần đọc từ chính fixture:

1. `BuildRight` là nhánh active accounts, không phải sales.
2. Hai Sort của initial plan không còn nằm trên đường join cuối.
3. Fact vẫn đi qua kết quả shuffle đã tạo. Đổi join sau đó không thu hồi được thời gian và bytes đã ghi.
4. Exchange aggregate vẫn ghi mô tả `400`, nhưng reader cuối dùng một read partition sau coalesce. Không mâu thuẫn giữa hai thông tin này.

`ShuffleQueryStage 0` không có nghĩa là scheduler `Stage 0`. Query stage là cấu trúc trong adaptive plan; scheduler stage/attempt phải lấy từ UI hoặc event log liên quan. Không nối ID bằng cách trùng số.

Nếu explain trước action hiện `isFinalPlan=false`, đó chưa phải bằng chứng AQE “không hoạt động”. Cần kiểm tra execution đã hoàn thành và plan cuối của chính action đó. Nếu chỉ có initial plan, ghi rõ chưa biết final strategy.

### 5.6. Runtime của R0

Tất cả số đo ở đây được tạo cho bài học. `MiB = 1.048.576 bytes`; `KiB = 1.024 bytes`. Bytes ở scan, shuffle và broadcast mô tả các dạng biểu diễn khác nhau; không lấy chênh lệch giữa chúng làm số byte dữ liệu bị mất.

| Phạm vi | Metric trong fixture | Giá trị |
|---|---|---:|
| Sales source | Input bytes của các task đọc ngày đích | 768 MiB |
| Accounts source | Input bytes của các task đọc snapshot | 24 MiB |
| Sales sau filter | Dòng đi vào fact Exchange | 3.600.000 |
| Fact Exchange | Shuffle bytes written | 240 MiB |
| Dimension Exchange | Shuffle bytes written | 768 KiB |
| BroadcastExchange | Data size được ghi nhận | 2 MiB |
| Join | Number of output rows | 3.240.000 |
| Partial aggregate | Tổng số dòng trạng thái đi ra | 192 |
| Region Exchange | Shuffle records written | 192 |
| Region Exchange | Shuffle bytes written | 12 KiB |
| Final aggregate | Number of output rows | 4 |

`192` là trạng thái tổng hợp trung gian: fixture có 48 task xử lý nhánh fact và mỗi task phát ra đủ bốn vùng. Vì thế `48 × 4 = 192`. Mỗi trạng thái giữ count/sum cục bộ, không phải một giao dịch mới.

Metric SQL của từng operator dùng để nối plan với số đo; chi tiết stage/task giúp thấy phân bố công việc. SQL UI và Jobs/Stages UI có liên kết phục vụ việc đối chiếu này. [Spark Web UI](https://spark.apache.org/docs/latest/web-ui.html#sql-tab).

Bản ghi scheduler rút gọn:

| Stage attempt | Khoảng thời gian so với bắt đầu action | Công việc được liên kết |
|---|---|---|
| `10.0` | 0–72 giây | 48 task scan/filter sales và ghi fact shuffle |
| `11.0` | 0–6 giây | 4 task scan/filter accounts và ghi dimension shuffle |
| `12.0` | 6–9 giây | Đọc nhánh dimension đã shuffle để tạo dữ liệu broadcast |
| `13.0` | 74–116 giây | 48 task đọc fact shuffle, probe join và partial aggregate |
| `14.0` | 117–119 giây | 1 task đọc region shuffle, final aggregate |
| Phần còn lại | Các khoảng ngoài stage | Planning, điều phối, chuyển kết quả về driver trong phạm vi đo |

Stage `10.0` và `11.0` chạy chồng thời gian. Nếu cộng duration của mọi stage rồi so với 120 giây, ta sẽ đếm trùng khoảng chạy song song.

Riêng stage `13.0`:

| Metric | Giá trị |
|---|---:|
| Wall duration | 42 giây |
| Tổng executor run time của 48 task thành công | 960 giây-task |
| Task duration p50 / p95 / max | 19 / 29 / 36 giây |
| Shuffle read local | 232 MiB |
| Shuffle read remote | 8 MiB |
| Tổng shuffle read | 240 MiB |
| Tổng fetch wait theo task | 48 giây-task |
| Shuffle spill memory / disk | 0 / 0 |

Tổng thời gian task `960` lớn hơn wall `42` là bình thường vì nhiều task chạy đồng thời. Nó không tự chứng minh CPU dùng đủ 24 core.

Remote read chiếm `8 / 240 ≈ 3,33%` bytes của stage này. Không cộng thêm remote read vào tổng 240 MiB; remote và local đã là hai phần của tổng đó.

p95/max duration cùng bảng bytes theo task giúp tìm tail. Chỉ bảng tổng ở trên chưa chứng minh có hot key hay một executor hỏng; cần task-level evidence.

## 6. Statistics: ước lượng để chọn kế hoạch và số đo để đối chiếu

### 6.1. Tách estimate khỏi observation

Statistics có thể đến từ nguồn dữ liệu, catalog hoặc runtime. Thiếu hoặc sai statistics có thể làm lựa chọn plan kém phù hợp. `EXPLAIN COST` cho góc nhìn estimate; runtime statistics là lớp bằng chứng khác. [Statistics phục vụ tối ưu](https://spark.apache.org/docs/latest/sql-performance-tuning.html#leveraging-statistics).

Bảng điều tra của R0:

| Nhánh/phép tính | Estimate trước chạy | Observation của fixture | Điều còn phải hỏi |
|---|---|---|---|
| Active accounts | 512 MiB | 768 KiB shuffle; 2 MiB broadcast | Estimate thuộc snapshot/filter nào? Hai dạng bytes có cùng định nghĩa không? |
| Sales sau status | Không có rowCount đáng tin | 3.600.000 dòng | Optimizer có biết độ chọn lọc ngày/trạng thái không? |
| Join | Không ghi estimate ở hồ sơ này | 3.240.000 dòng | Có kiểm chứng uniqueness và unmatched không? |
| Final aggregate | Không dùng estimate để xác nhận | 4 vùng | Có đủ các vùng theo hợp đồng không? |

Không chia `512 MiB / 2 MiB` rồi gọi đó là “sai đúng 256 lần” nếu một bên là estimated relation size và bên kia là broadcast data size với biểu diễn khác.

Cũng không điền số runtime bằng 0 khi không thấy estimate. “Không biết” và “bằng không” dẫn tới quyết định khác nhau.

### 6.2. Kiểm tra stats trong đúng ngữ cảnh

Với table/catalog hỗ trợ, người vận hành có thể xem metadata/statistics và sử dụng quy trình thu thập stats của nền tảng. Trước khi đề xuất cập nhật, ghi rõ:

- Table và snapshot/partition mà query thực sự đọc.
- Thời điểm stats được thu thập.
- Stats toàn bảng hay theo partition/cột.
- Quyền thực hiện và chi phí đọc dữ liệu để thu thập.
- Runtime/connector có dùng loại stats đó cho lựa chọn đang xét không.

Không coi một lệnh ANALYZE là thuốc chung cho mọi DataFrame, temporary view hay connector. Nếu nguồn không cung cấp rowCount, hãy ghi giới hạn và dùng số đo phù hợp.

Trong fixture, nhóm điều tra xác nhận estimate của nhánh accounts không đại diện snapshot đang đọc. Họ chuẩn bị candidate để planner có thông tin phù hợp hơn, rồi quan sát lại initial plan và runtime. Kết quả so sánh nằm ở phần 9; việc thấy stats thay đổi mới chỉ là bước trung gian.

## 7. Runtime: đọc đúng grain, đơn vị và trạng thái

### 7.1. Bắt đầu từ SQL execution rồi đi tới stage/task

Một application có thể chạy nhiều query; một query có thể liên quan nhiều job và stage. Cách lần vết:

```text
application + attempt
    → SQL execution / action cần điều tra
        → initial plan + final plan + operator metrics
            → associated jobs
                → stage ID + stage attempt
                    → task index + task attempt + executor
```

Đọc SQL UI để biết operator nào tạo/tiêu thụ dữ liệu; đọc task distribution và log để hiểu một nhóm task chậm như thế nào.

Khi application đã kết thúc, History Server cần event log phù hợp để tái dựng thông tin. Việc lưu và giữ event log phải được chuẩn bị từ trước; không có log thì không thể giả định mọi chi tiết sẽ truy xuất lại được. [Theo dõi application sau khi chạy](https://spark.apache.org/docs/3.5.7/monitoring.html#viewing-after-the-fact).

### 7.2. Dòng ở operator nào?

Đọc tên metric cùng node:

| Metric nhìn thấy | Nghĩa trong ngữ cảnh | Cách hiểu sai |
|---|---|---|
| Scan output | Dòng do scan phát ra theo cơ chế nguồn/runtime | Luôn bằng số dòng toàn bộ table |
| Filter output | Dòng vượt qua filter tại node đó | Số dòng đã được ghi vào sink |
| Join output | Dòng sau điều kiện join | Số khóa phân biệt |
| Partial aggregate output | Trạng thái/tổ hợp nhóm cục bộ | Giao dịch nghiệp vụ |
| Final aggregate output | Dòng kết quả nhóm | Tổng số input đã cộng |

Ở R0, `3.240.000` join rows, `192` partial rows và `4` final rows đều có thể đúng đồng thời.

Một scan có filter được đẩy xuống có thể đã phát ra dữ liệu sau phần lọc. Không lấy số dòng ở Filter cha chia cho một số dòng toàn table không cùng scope rồi gắn nhãn “selectivity của operator”.

### 7.3. Thời gian task không phải các miếng rời của một chiếc bánh

Duration, executor run time, CPU time, GC time, fetch wait, serialization và scheduler delay cần đọc theo định nghĩa của công cụ.

GC hay wait có thể nằm trong khoảng thời gian rộng hơn; nhiều task còn dùng chung executor/JVM. Không cộng tất cả cột rồi gọi tổng là thời gian end-to-end.

Ví dụ của R0: `48` giây-task fetch wait không có nghĩa query dành đúng 48 giây wall để chờ mạng. Task chờ có thể trùng thời gian với task khác đang tính toán.

Phân tích được hỗ trợ tốt hơn khi có:

- Timeline của task và executor.
- Phân bố duration/bytes/records thay vì chỉ mean.
- Executor loss, retry và log liên quan.
- Dữ liệu CPU, GC và I/O theo đúng phạm vi đo.
- Khoảng chưa được giải thích trong wall time.

Nếu UI không cho đủ bằng chứng để quy nguyên nhân, kết luận hợp lệ là “đã khoanh vùng stage, chưa xác định nguyên nhân gốc”.

### 7.4. Shuffle bytes, spill và memory

Total shuffle read gồm dữ liệu đọc local và remote. Spill memory mô tả kích thước dạng trong bộ nhớ, còn spill disk mô tả dạng được ghi xuống đĩa; chúng không nhất thiết bằng nhau. [Định nghĩa metric theo task](https://spark.apache.org/docs/3.5.7/monitoring.html#executor-task-metrics).

Hệ quả khi điều tra:

- Remote bytes là một phần của total read, không phải khoản cộng thêm.
- Bytes written và bytes read có thể khác scope, attempt hoặc representation; xác minh trước khi cân đối.
- Spill memory 1 GiB và spill disk 256 MiB không tự chứng minh mất 768 MiB dữ liệu.
- Peak execution memory của operator/task không phải tổng RSS của executor.
- Cộng peak của mọi task không tạo ra peak đồng thời của application.
- Broadcast data size nhỏ chưa bảo đảm mọi executor đủ headroom khi nhiều query cùng chạy.

Ở fixture R0, spill bằng 0 trong stage probe không có nghĩa toàn ứng dụng luôn không thể gặp áp lực memory. Nó chỉ giới hạn bằng chứng trong stage và run đã đo.

### 7.5. Attempt, reuse và dữ liệu quan sát thiếu

Một stage retry hoặc task speculative có thể thực hiện công việc nhiều lần. Cần chọn mục tiêu trước khi tổng hợp:

- Để kiểm tra kết quả logic: xác nhận output được chấp nhận/commit, tránh đếm attempt thất bại như dòng nghiệp vụ.
- Để đo tài nguyên đã tốn: tính cả công việc lỗi/thừa theo định nghĩa hệ đo, không chỉ successful attempts.
- Để so tốc độ xử lý phân vùng: giữ task index và attempt, tránh trộn các attempt thành nhiều partition độc lập.

Nếu một stage được reuse/skipped, đừng cộng lại như toàn bộ scan/shuffle đã chạy lần nữa cho query hiện tại. Ngược lại, cũng không coi reuse là miễn phí trong mọi mô hình phân bổ chi phí.

Metric thiếu có thể do execution chưa kết thúc, log không còn đầy đủ, quyền truy cập, cơ chế connector hoặc metric không được công bố. Ghi `unknown/not observed` và scope thiếu. Không tự sửa thành số 0.

### 7.6. Dấu hiệu và bằng chứng cần thêm

| Dấu hiệu | Giả thuyết ban đầu | Bằng chứng cần lấy trước khi sửa |
|---|---|---|
| Một vài task đọc nhiều hơn hẳn | Skew hoặc chia partition không đều | Records/bytes theo partition/task, phân bố khóa |
| Nhiều task nhỏ, duration gần chi phí scheduling | Quá nhiều partition/file nhỏ | Kích thước file, task timeline, final AQE read partitions |
| Join output tăng đột biến | Dimension trùng khóa hoặc điều kiện join sai | Uniqueness, matched multiplicity, sample khóa có kiểm soát |
| Input bytes lớn dù filter ngày hẹp | Pruning chưa hiệu quả hoặc source đọc rộng | Scan details, layout, file metrics, kiểu/cast ở predicate |
| Task duration lớn, bytes tương tự nhau | CPU, GC, I/O hay executor contention | CPU/GC/log/timeline, executor liên quan |
| Query chờ sau khi task gần xong | Driver, collect, metadata hoặc commit | Action thực, driver log, sink/commit metric nếu là write |

Bảng chỉ giúp chọn bước điều tra, chưa gán nguyên nhân. Tăng memory, ép broadcast hoặc giảm partition trước khi biết dữ kiện có thể chuyển bottleneck sang nơi khác.


## 8. Thực hành nhỏ bằng PySpark

### 8.1. Phạm vi và dữ liệu đầy đủ

Ví dụ sau là một bộ dữ liệu khác, chỉ có 10 sale và 5 account. Không gán các metric 60 triệu dòng, 240 MiB hay 120 giây của fixture lớn cho chương trình này.

Chạy trong môi trường PySpark classic đã được cài sẵn, có Java tương thích; dùng process/session lab riêng. Code tạo dữ liệu trong bộ nhớ và temporary view, không đọc bảng thật và không ghi file. Cấu hình `local[2]` chỉ dành cho bài thực hành.

| sale_id | account_id | net_minor | status | sale_date |
|---:|---|---:|---|---|
| 1 | A | 100 | settled | 2026-11-20 |
| 2 | A | 200 | settled | 2026-11-20 |
| 3 | B | 50 | settled | 2026-11-20 |
| 4 | C | 300 | settled | 2026-11-20 |
| 5 | D | 40 | settled | 2026-11-20 |
| 6 | X | 90 | settled | 2026-11-20 |
| 7 | B | 60 | pending | 2026-11-20 |
| 8 | A | 80 | settled | 2026-11-19 |
| 9 | C | 20 | settled | 2026-11-20 |
| 10 | E | 70 | settled | 2026-11-20 |

| account_id | region | active |
|---|---|---|
| A | north | true |
| B | south | true |
| C | north | true |
| D | west | true |
| E | east | false |

Tài khoản X không tồn tại trong dimension. E tồn tại nhưng inactive. Các giá trị tiền là số nguyên cùng một đơn vị; không có null và không có khóa dimension trùng.

### 8.2. Chương trình

```python
from datetime import date

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType, StructField,
    LongType, StringType, DateType, BooleanType,
)

spark = (
    SparkSession.builder
    .master("local[2]")
    .appName("lesson-read-spark-plans")
    .config("spark.sql.shuffle.partitions", "8")
    .config("spark.sql.adaptive.enabled", "true")
    .getOrCreate()
)

sales_schema = StructType([
    StructField("sale_id", LongType(), False),
    StructField("account_id", StringType(), False),
    StructField("net_minor", LongType(), False),
    StructField("status", StringType(), False),
    StructField("sale_date", DateType(), False),
])

accounts_schema = StructType([
    StructField("account_id", StringType(), False),
    StructField("region", StringType(), False),
    StructField("active", BooleanType(), False),
])

target_day = date(2026, 11, 20)
previous_day = date(2026, 11, 19)

sales_rows = [
    (1, "A", 100, "settled", target_day),
    (2, "A", 200, "settled", target_day),
    (3, "B", 50, "settled", target_day),
    (4, "C", 300, "settled", target_day),
    (5, "D", 40, "settled", target_day),
    (6, "X", 90, "settled", target_day),
    (7, "B", 60, "pending", target_day),
    (8, "A", 80, "settled", previous_day),
    (9, "C", 20, "settled", target_day),
    (10, "E", 70, "settled", target_day),
]

accounts_rows = [
    ("A", "north", True),
    ("B", "south", True),
    ("C", "north", True),
    ("D", "west", True),
    ("E", "east", False),
]

sales = spark.createDataFrame(sales_rows, sales_schema)
accounts = spark.createDataFrame(accounts_rows, accounts_schema)

sales.createOrReplaceTempView("lesson_sales")
accounts.createOrReplaceTempView("lesson_accounts")

report = spark.sql("""
    SELECT
        a.region,
        COUNT(*) AS sale_count,
        SUM(s.net_minor) AS net_total_minor
    FROM lesson_sales AS s
    INNER JOIN lesson_accounts AS a
        ON s.account_id = a.account_id
    WHERE s.sale_date = DATE '2026-11-20'
      AND s.status = 'settled'
      AND a.active = TRUE
    GROUP BY a.region
""")

print("Spark version:", spark.version)
print("AQE:", spark.conf.get("spark.sql.adaptive.enabled"))
print("Shuffle partitions:",
      spark.conf.get("spark.sql.shuffle.partitions"))

print("=== Logical and initial physical evidence ===")
report.explain(mode="extended")

print("=== Estimates, if available ===")
report.explain(mode="cost")

print("=== Formatted before action ===")
report.explain(mode="formatted")

# Có tối đa vài vùng trong input đã khai báo, nên collect này bị chặn
# bởi miền giá trị nhỏ của chính fixture, không thu dữ liệu chi tiết.
result_rows = report.collect()

# Sắp xếp trên driver chỉ để in/đối chiếu ổn định.
# Không thêm Spark orderBy vào truy vấn đang quan sát.
actual = sorted(
    (r["region"], r["sale_count"], r["net_total_minor"])
    for r in result_rows
)
print(actual)

expected = [
    ("north", 4, 620),
    ("south", 1, 50),
    ("west", 1, 40),
]
assert actual == expected

print("=== Formatted after the action ===")
report.explain(mode="formatted")
```

Code và output kỳ vọng được cung cấp để người học tự chạy; bài không tuyên bố đã đo được plan hay thời gian của chương trình trên một Spark installation cụ thể.

Không gọi thêm count/show/write trước rồi gán toàn bộ execution phát sinh cho một lần collect. Khi muốn thử action khác, ghi lại đó là execution riêng.

### 8.3. Những gì cần quan sát

Ở extended plan, lần theo:

1. Alias s/a được giải tới cột đúng.
2. Điều kiện ngày có kiểu ngày tương ứng.
3. Filter active thuộc nhánh accounts.
4. Chỉ các cột cần thiết đi tiếp tới join/aggregate.
5. Aggregate có count/sum và group theo region.

Ở formatted plan, tìm join strategy thực tế, ranh giới Exchange và các bước aggregate. Với input tạo từ Python, đừng mong thấy FileScan/PartitionFilters của bảng Parquet: chương trình không đọc file phân vùng.

Ở cost plan, thống kê có thể không đầy đủ cho temporary view từ dữ liệu local. Không có rowCount đáng tin không ngăn người học kiểm tra output bằng input hữu hạn đã cho.

Sau collect, classic runtime có thể hiển thị final adaptive plan của DataFrame đã thực thi. Nếu môi trường chỉ cung cấp plan ở một thời điểm hoặc cơ chế explain khác, dùng SQL execution UI tương ứng để tìm bản cuối. Ghi lại version và hành vi quan sát được.

Không ép hai người học phải thấy cùng join strategy. Statistics, phiên bản, config/session đang có và cơ chế thực thi đều có thể làm plan khác nhau. Tiêu chí đầu tiên là cùng ngữ nghĩa và cùng output.

### 8.4. Đối chiếu bằng tay

Các sale hợp lệ là `1, 2, 3, 4, 5, 9`:

- North: `100 + 200 + 300 + 20 = 620`, bốn sale.
- South: `50`, một sale.
- West: `40`, một sale.
- Tổng: sáu sale và `710` đơn vị tiền nhỏ nhất.

Ngày đích có chín sale; sau status còn tám; join active còn sáu. Có ba vùng output, vì east chỉ có account inactive.

Nếu nhận total 780, một khả năng là đã lấy cả sale 10 của E. Nếu nhận 800, một khả năng là đã lấy sale 6 của X mà không áp dụng đúng join. Các số này chỉ gợi ý để kiểm tra code; không thay thế việc truy vết từng dòng.

Việc đổi strategy hợp lệ giữa sort-merge và broadcast không được làm các số trên thay đổi.

## 9. Từ bằng chứng đến một thử nghiệm có kiểm soát

### 9.1. Viết giả thuyết có thể bác bỏ

Từ R0, một giả thuyết phù hợp là:

> Planner chưa biết nhánh active accounts nhỏ ở thời điểm compile. Nếu nhánh này được ước lượng phù hợp và broadcast hash join được chọn ngay từ đầu, có thể tránh fact shuffle chuẩn bị cho sort-merge join, trong khi giữ đúng bốn dòng báo cáo.

Giả thuyết nói rõ cơ chế mong đợi. Nó có thể bị bác bỏ nếu initial plan vẫn giữ fact Exchange, runtime không giảm công việc đó, memory không đáp ứng hoặc kết quả sai.

Đừng thay bằng “bật AQE để nhanh”: R0 đã bật AQE. Cũng đừng hứa giảm wall đúng bằng duration của fact shuffle; scan và các phần computation có thể được kết hợp lại trong candidate.

### 9.2. Chọn một thay đổi và giữ các điều kiện so sánh

Candidate R1 của fixture được lập sau khi cung cấp statistics phù hợp hơn cho nhánh dimension. Không đổi query nghiệp vụ và không thêm join hint.

Hồ sơ giữ nguyên:

- Snapshot `s17/a9`, predicate ngày và định nghĩa active.
- Cùng code tính báo cáo và action collect bốn vùng.
- Cùng Spark/runtime/connector và cấu hình liên quan.
- Cùng tài nguyên sẵn có trong khoảng đo.
- Cùng trạng thái input cache chưa materialize.
- Cùng phạm vi thời gian từ bắt đầu action đến nhận đủ kết quả.

Trong vận hành, “cache lạnh” còn cần nói rõ cache Spark hay cache nguồn/hệ điều hành. Không thể chỉ unpersist rồi khẳng định tất cả cache ở mọi tầng đã giống nhau.

Thay đổi stats cần được ghi riêng, cùng thời điểm/đối tượng mà nó tác động. Không đồng thời đổi layout file, tăng executor và ép broadcast rồi quy toàn bộ kết quả cho stats.

### 9.3. Plan và số đo R1 trong fixture

Initial plan R1 đã là broadcast hash join. Nhánh sales không có Exchange theo account_id để chuẩn bị cho join:

```text
HashAggregate final [region]
└─ adaptive read của region shuffle
   └─ Exchange theo region
      └─ HashAggregate partial [region]
         └─ BroadcastHashJoin Inner, BuildRight
            ├─ Filter/Scan sales ngày đích
            └─ BroadcastExchange
               └─ Filter/Scan active accounts
```

Region Exchange vẫn cần cho aggregate phân tán của plan này. Không diễn đạt R1 là “không còn shuffle”.

Kết quả một cặp run giả lập:

| Chỉ tiêu cùng scope | R0 | R1 |
|---|---:|---:|
| Wall action | 120 giây | 84 giây |
| Sales source input bytes | 768 MiB | 768 MiB |
| Accounts source input bytes | 24 MiB | 24 MiB |
| Fact shuffle bytes written cho join | 240 MiB | 0 |
| Dimension shuffle trước adaptive join | 768 KiB | 0 |
| Broadcast data size | 2 MiB | 2 MiB |
| Region shuffle records | 192 | 192 |
| Region shuffle bytes | 12 KiB | 12 KiB |
| Join output rows | 3.240.000 | 3.240.000 |
| Final rows | 4 | 4 |
| Tổng sale_count | 3.240.000 | 3.240.000 |
| Tổng net_total_minor | 72.000.000 | 72.000.000 |
| Failed/speculative attempts | 0 | 0 |

Mức giảm wall là `(120 - 84) / 120 = 30%`. Speedup là `120 / 84 ≈ 1,43 lần`. Hai cách biểu diễn khác nhau; không viết “nhanh hơn 43%” mà không nói rõ đang dùng tỷ lệ nào.

Fact scan bytes không giảm trong fixture. Bằng chứng hỗ trợ cơ chế tránh fact shuffle, không hỗ trợ kết luận “R1 đọc ít nguồn hơn 30%”.

Số đo broadcast 2 MiB chưa đủ để xác nhận peak memory của toàn application hay độ an toàn khi dimension tăng. Một cặp run cũng chưa cho phân bố hiệu năng, p95 end-to-end hoặc kết luận chi phí tiền tệ.

### 9.4. Đối chiếu đúng trước khi chấp nhận candidate

Với chỉ bốn vùng, so trực tiếp từng bộ `(region, sale_count, net_total_minor)` sau khi chuẩn hóa thứ tự. Hai tổng toàn cục bằng nhau chưa đủ: tiền có thể bị chuyển nhầm từ vùng này sang vùng khác.

Trong pipeline thật còn kiểm tra:

- Schema/kiểu, null và uniqueness theo hợp đồng.
- Phạm vi input, số sale được chọn và bị loại.
- Kết quả theo khóa/nhóm và quy tắc làm tròn nếu có.
- Khả năng retry, output/commit và publication nếu action là write.
- Memory, timeout, kích thước dimension có thể tăng và concurrent workloads.

Với output lớn, chọn kiểm chứng phân tán phù hợp, đối chiếu số dòng/phân bố/aggregate và các khác biệt theo khóa; một checksum đơn lẻ không chứng minh mọi dòng giống nhau.

Nếu sau này đổi action sang write, đo lại write và kiểm tra sink/commit. Kết quả collect của R1 không tự đại diện end-to-end pipeline ghi bảng.

### 9.5. Kết luận điều tra nên có phạm vi rõ

Một kết luận tốt cho fixture là:

> Trên cùng snapshot và điều kiện đã ghi, R1 giữ đúng output theo từng vùng, chọn broadcast hash join từ initial plan và không ghi 240 MiB fact shuffle của R0. Wall action của cặp run giảm từ 120 xuống 84 giây. Cần chạy các cặp so sánh lặp lại và kiểm tra memory/concurrency trước khi khái quát sang workload vận hành.

Nếu chạy lặp, chọn số lần và lịch thực nghiệm theo mức biến động quan sát được, đồng thời lưu các run thất bại. Không chọn duy nhất run nhanh nhất của candidate và chậm nhất của baseline.

## 10. Bài tập tự làm

Dùng fixture lớn ở phần 5 cho bài 1–5 và 7–8; dùng dữ liệu nhỏ ở phần 8 cho bài 6. Các dữ kiện bổ sung trong đề là giả lập và chỉ áp dụng cho bài đó.

### Bài 1 — Phân loại bằng chứng

Phân loại từng phát biểu vào logical plan, physical plan, runtime hoặc chưa được chứng minh:

1. Query là inner join theo account_id và group theo region.
2. Initial plan có SortMergeJoin.
3. Fact Exchange đã ghi 240 MiB ở R0.
4. Có hashpartitioning 400 nên application có 400 executor.
5. Kết quả đúng hợp đồng chỉ vì final plan hợp lệ.
6. Final plan của R0 dùng BroadcastHashJoin BuildRight.

Giải thích ngắn vì sao hai kết luận không hợp lệ.

### Bài 2 — Cardinality và chất lượng dimension

Tính số sale bị filter trạng thái loại và số sale settled bị join loại trong fixture lớn.

Một snapshot dimension khác có hai dòng active cho cùng một account_id. Một sale khớp hai dòng đó. Điều gì có thể xảy ra với COUNT/SUM? Có thể sửa bằng cách đổi join strategy không?

### Bài 3 — Initial và final plan

Một đồng nghiệp chỉ nhìn final plan R0 rồi báo:

> Không còn SortMergeJoin nên R0 không có fact shuffle. Stage 0 trong Stages UI chính là ShuffleQueryStage 0. Aggregate vẫn ghi 400 nên final task count phải là 400.

Chỉ ra ba chỗ suy luận chưa đúng và nêu loại bằng chứng cần dùng.

### Bài 4 — Đơn vị và phép cộng metric

Từ stage 13.0:

1. Tổng executor run time 960 giây-task có mâu thuẫn với wall 42 giây không?
2. Remote read chiếm bao nhiêu phần trăm total shuffle read?
3. Có nên cộng 240 MiB total read và 8 MiB remote read thành 248 MiB không?
4. Có thể lấy 48 giây-task fetch wait trừ khỏi 42 giây wall để tính thời gian CPU không?

Giải thích theo grain của từng metric.

### Bài 5 — Đánh giá R1

Tính mức giảm wall và speedup của R1. Viết hai câu kết luận, trong đó có cơ chế được plan/runtime hỗ trợ và một giới hạn của bằng chứng.

Có được suy ra tiền cloud bill giảm 30% không? Vì sao?

### Bài 6 — Kiểm tra ngữ nghĩa trên input nhỏ

Không chạy code, hãy xác định:

1. Sale ID nào đi vào aggregate?
2. Output theo vùng và tổng tiền?
3. Nếu bỏ điều kiện active nhưng vẫn giữ inner join, kết quả thay đổi thế nào?
4. Nếu thêm một dòng dimension `("A", "north", True)` giống dòng A đang có, output thay đổi thế nào?

Không sửa dữ liệu bằng dropDuplicates trước khi trả lời tác động của join.

### Bài 7 — Thiết kế một bước điều tra tiếp theo

Trong một execution mới, task p50 là 3 giây, p95 là 6 giây, max là 80 giây. Max task đọc 600 MiB trong khi median read là 4 MiB. Chưa có phân bố khóa và chưa có log executor.

Hãy đưa ra một giả thuyết, hai bằng chứng cần lấy tiếp và một lý do chưa nên kết luận phải tăng memory.

### Bài 8 — Attempt và hồ sơ thiếu

Một stage có 10 task index. Có một failed attempt chạy lại; cuối cùng đủ 10 task thành công. Báo cáo metric có 11 bản ghi attempt. Người phân tích cộng output rows của cả 11 rồi so với số sale nghiệp vụ.

Nêu vấn đề của cách tính. Nếu mục tiêu chuyển sang đo tài nguyên đã tốn, cách giữ attempt sẽ khác thế nào?

Cuối cùng, nếu chỉ lưu initial plan và tổng wall nhưng không có final plan/operator metrics, có thể kết luận chắc AQE đã đổi join không?

## 11. Hướng dẫn tự đối chiếu

### Bài 1

| Phát biểu | Phân loại |
|---|---|
| Inner join/account_id/group region | Ngữ nghĩa ở logical plan |
| Initial SortMergeJoin | Physical plan ban đầu |
| Đã ghi 240 MiB | Runtime của fact Exchange, cần đúng execution |
| 400 executor | Không được chứng minh; số partition không phải số executor |
| Đúng nghiệp vụ vì plan hợp lệ | Không được chứng minh; cần hợp đồng và đối chiếu dữ liệu |
| Final BroadcastHashJoin BuildRight | Physical plan cuối của R0 |

Một plan có thể thực hiện rất đúng một query viết sai nghiệp vụ. Số phân vùng cũng không quy định cách cluster cấp executor.

### Bài 2

Filter trạng thái loại `4.000.000 - 3.600.000 = 400.000` sale. Join loại `3.600.000 - 3.240.000 = 360.000` sale.

Nếu một sale có hai match dimension, join có thể tạo hai output rows cho sale đó. COUNT tăng thêm một, và SUM cộng thêm số tiền của sale thêm một lần; vùng nào nhận tiền phụ thuộc region của hai match.

Đổi SortMergeJoin thành BroadcastHashJoin không sửa cardinality sai do dữ liệu/điều kiện join. Cần giải quyết hợp đồng khóa, phiên bản dimension hoặc điều kiện hiệu lực phù hợp trước khi tối ưu.

### Bài 3

1. Final BHJ vẫn đọc ShuffleQueryStage của sales trong R0; fact Exchange đã materialize. Runtime 240 MiB xác nhận khoản ghi đó.
2. Query stage ID thuộc adaptive plan, scheduler stage ID/attempt thuộc scheduler. Phải dùng mapping execution/jobs/stages trong UI/log.
3. 400 mô tả số partition của Exchange trước adaptive; final reader đã coalesce thành một read partition và fixture có một task final aggregate.

Tên node ở plan cho biết cấu trúc; task count thực tế phải đối chiếu runtime.

### Bài 4

Không mâu thuẫn: nhiều task chạy đồng thời, nên tổng executor run time có thể vượt wall. Đây không phải phép đo CPU utilization.

Remote share là `8 / 240 × 100 ≈ 3,33%`. Tổng read đã là `232 + 8 = 240 MiB`; cộng thêm 8 sẽ đếm trùng.

Không trừ 48 giây-task khỏi 42 giây wall. Chúng khác grain, và fetch wait không phải phần thời gian tách rời để suy ra CPU như phép trừ đó.

### Bài 5

Giảm wall `36 / 120 = 30%`; speedup `120 / 84 ≈ 1,43 lần`.

Ví dụ kết luận: “R1 chọn BHJ ngay từ initial plan và không ghi fact shuffle 240 MiB của R0, trong khi output từng vùng giữ đúng. Cặp run giảm wall 30%, nhưng chưa đủ để kết luận p95 hoặc hành vi khi dimension/concurrency tăng.”

Không suy ra bill giảm 30%. Bill phụ thuộc tài nguyên cấp phát, thời gian billing, workload khác, storage/network và mô hình dịch vụ. Fixture không cung cấp usage hoặc giá để tính tiền.

### Bài 6

Sale đi vào aggregate: `1, 2, 3, 4, 5, 9`.

Output:

| region | sale_count | net_total_minor |
|---|---:|---:|
| north | 4 | 620 |
| south | 1 | 50 |
| west | 1 | 40 |

Tổng sáu sale, 710 đơn vị.

Nếu bỏ active, sale 10 khớp E và bổ sung east một sale/70. Tổng thành bảy sale/780; X vẫn không có match nên sale 6 vẫn bị loại.

Nếu thêm dòng A active trùng, sale 1 và 2 mỗi sale có hai match. North tăng thêm hai output rows và `100 + 200 = 300` đơn vị, thành `6` sale-count/`920`. South và west giữ nguyên; tổng thành tám join rows/`1.010` đơn vị. COUNT lúc này đếm join rows chứ không còn một lần cho mỗi sale duy nhất.

Đáp án trùng khóa chỉ áp dụng thay đổi dimension đó; không cộng dồn với biến thể bỏ active ở câu trước.

### Bài 7

Giả thuyết hợp lý là phân bố dữ liệu theo task lệch, có thể do khóa nóng hoặc partition lớn. Chưa có đủ bằng chứng phân biệt hai khả năng này.

Có thể lấy phân bố records/bytes theo partition và tần suất khóa tại nhánh trước Exchange; đồng thời kiểm tra task attempt, executor log/timeline của task 80 giây.

Tăng memory chưa chắc xử lý nguyên nhân. Task lớn có thể mất thời gian vì đọc nhiều hơn, contention hay skew; đề chưa cho spill/OOM/GC chứng minh giới hạn memory.

### Bài 8

11 bản ghi là attempt, không phải 11 partition nghiệp vụ độc lập. Failed attempt có thể đã xử lý một phần dữ liệu trước khi chạy lại. Cộng output rows không phân biệt trạng thái có thể đếm lại công việc.

Để xác minh output, chọn phạm vi được chấp nhận và kiểm tra kết quả cuối theo execution/commit semantics. Để đo tài nguyên tiêu tốn, giữ cả phần việc failed/retried khi metric có ghi nhận; gắn trạng thái/attempt và công bố coverage, không tự xóa chi phí retry.

Chỉ initial plan và wall không chứng minh adaptive join conversion. Kết luận đúng là chưa quan sát được final strategy. Cần final adaptive plan/operator evidence hoặc log tương ứng.

## 12. Hồ sơ đọc plan dùng lại được

Một ghi chú điều tra ngắn nên có đủ chuỗi liên kết sau:

```text
Câu hỏi:
Hợp đồng output và đơn vị:
Code/query revision:
Input snapshot và phạm vi:
Runtime/connector/config/tài nguyên:
Action, cache và ranh giới wall time:
Application/attempt + SQL execution:

Logical:
  - filter/join/aggregate nào được yêu cầu?
  - khóa, kiểu, null và uniqueness nào quan trọng?

Physical:
  - initial plan:
  - final plan hoặc lý do chưa có:
  - scan/exchange/join/aggregate cần kiểm tra:
  - mapping tới scheduler stage/attempt:

Runtime:
  - rows/bytes tại node liên quan:
  - task distribution và tail:
  - attempt/reuse/missing coverage:
  - metric definition và đơn vị:

Giả thuyết:
Thay đổi duy nhất:
Kiểm tra đúng:
So sánh đo được:
Điều chưa chứng minh:
Bước tiếp theo:
```

Hồ sơ giúp một người khác kiểm tra lại kết luận mà không cần đoán từ ảnh chụp plan. Với Spark trong pipeline dữ liệu, mục tiêu là chọn một thay đổi có bằng chứng, giữ đúng dữ liệu và xác nhận tác động trong action vận hành thực tế.
