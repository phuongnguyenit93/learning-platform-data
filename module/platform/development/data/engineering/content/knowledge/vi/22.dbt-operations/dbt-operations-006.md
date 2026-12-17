# Kiểm soát chạy đồng thời và tranh chấp trên dữ liệu đích

Một dự án dbt có thể cần chạy nhiều model song song để hoàn thành đúng lịch. Đồng thời, job định kỳ, backfill, full refresh và thao tác thủ công có thể cùng tìm cách sửa một bảng đích. Tăng số thread chỉ giải quyết một phần bài toán tốc độ; nó không tự giải quyết quyền ghi, thứ tự dữ liệu hoặc sự nhất quán giữa các lần chạy.

Kiểm soát chạy đồng thời cần trả lời ba câu hỏi: những công việc nào thực sự độc lập, công việc nào phải đợi nhau và dữ liệu của job nào được phép trở thành phiên bản phục vụ. Database có thể bảo vệ cấu trúc giao dịch nhưng vẫn chấp nhận hai lần ghi tuần tự theo thứ tự không phù hợp với yêu cầu nghiệp vụ.

Bài học thuộc chương **Vận hành dbt** của module **DATA_ENGINEERING**. Nội dung liên hệ với điều phối tác vụ, chất lượng, lineage và vận hành warehouse/lakehouse. Khi dbt cùng ghi dữ liệu với Spark, ingestion hoặc công cụ DataOps khác, hợp đồng chạy đồng thời phải bao quát mọi writer liên quan, không chỉ các lệnh dbt nhìn thấy trong một DAG.

Sau bài học, người học có thể:

- Phân biệt concurrency trong một invocation, giữa các job và tại nền tảng dữ liệu.
- Nhận diện tài nguyên ghi thực tế kể cả khi model, project hoặc target có tên khác nhau.
- Chọn phạm vi khóa, điều phối hoặc cách công bố phù hợp với full refresh, incremental và backfill.
- Hiểu giới hạn của transaction, advisory lock, lease và retry.
- Theo dõi lock wait, lỗi tranh chấp và trạng thái dữ liệu để xử lý sự cố có bằng chứng.

> Mọi cấu hình, SQL, mã giả, lệnh, lịch biểu và số liệu trong bài đều là ví dụ học tập, chưa được thực thi. Các ví dụ CLI dùng cách làm quen thuộc của dbt Core 1.x; ví dụ khóa SQL ghi rõ PostgreSQL. Không áp trực tiếp cơ chế khóa hoặc ngữ nghĩa transaction đó cho mọi adapter. Những tính năng điều phối của dbt platform, dbt engine và định dạng bảng lakehouse cần được đối chiếu với phiên bản/cấu hình thực tế.

## 1. Có nhiều tầng chạy đồng thời

| Tầng | Ví dụ | Ai quản lý chủ yếu? | Điều không tự bảo đảm |
|---|---|---|---|
| Trong một invocation dbt | Nhiều model độc lập cùng chạy | Bộ lập lịch DAG và cấu hình thread của dbt | Không phối hợp mọi invocation ngoài tiến trình đó |
| Giữa các invocation/job | Job hourly và backfill cùng chạy | Orchestrator, scheduler, admission control | Không biết các đích trùng nếu chỉ dựa trên tên job |
| Tại database/warehouse | Nhiều câu DML/DDL cạnh tranh tài nguyên | Engine dữ liệu, transaction và lock manager | Không tự biết nguồn nào mới hơn theo nghĩa nghiệp vụ |
| Tại table format/storage | Nhiều commit và thao tác file | Transaction log/catalog và tính năng định dạng bảng | Không tự tạo một transaction chung cho nhiều bảng |
| Tại bước công bố | Hai bản dữ liệu tranh quyền phục vụ | Cơ chế release, pointer hoặc consumer contract | Bản hoàn tất sau chưa chắc là bản được phép phục vụ |
| Tại máy chạy | Hai invocation dùng chung thư mục | Runtime và hệ thống điều phối | Không ngăn ghi đè artifact chỉ vì database khác nhau |

Một giới hạn ở tầng này không thay thế một giới hạn ở tầng khác. Ví dụ giảm `threads` từ 8 xuống 1 làm một invocation bớt song song, nhưng hai job mỗi job một thread vẫn có thể cùng sửa một bảng.

### 1.1 Thread tuân theo DAG trong phạm vi invocation

Đoạn profile minh họa:

```yaml
# Đoạn cấu hình target, không phải profile kết nối đầy đủ
threads: 4
```

Ví dụ override khi chạy, chưa thực thi:

```sh
dbt build --target qa --threads 2
```

Trong cách dùng Core 1.x được giả định, số thread là giới hạn công việc song song mà invocation có thể xử lý theo đồ thị và các phụ thuộc đã khai báo. Nếu DAG chỉ còn một model sẵn sàng, nhiều thread hơn không tạo thêm tính độc lập. Kho dữ liệu cũng có giới hạn connection, query slot và tài nguyên riêng. Tài liệu [Using threads](https://docs.getdbt.com/docs/running-a-dbt-project/using-threads) phân biệt giới hạn thread với tải và khả năng của nền tảng; hành vi tối ưu thread của các engine mới hơn cần đọc theo phiên bản tương ứng.

DAG chỉ phản ánh phụ thuộc mà dự án khai báo hoặc dbt có thể xác định. Nếu một hook ghi vào một bảng audit chung nhưng model không biểu diễn quan hệ đó, nhìn hai nhánh tách rời trên DAG chưa đủ để kết luận chúng không tranh chấp.

### 1.2 Một process hay nhiều process là một câu hỏi khác

Khi nhúng dbt vào một ứng dụng, chạy nhiều invocation trong cùng một process có các giới hạn riêng về trạng thái runtime. Tài liệu [Programmatic invocations](https://docs.getdbt.com/reference/programmatic-invocations) nêu hạn chế và cách tổ chức tiến trình phù hợp theo engine.

Tách thành nhiều process có thể giải quyết xung đột bộ nhớ/runtime, nhưng hai process vẫn có thể trỏ cùng relation đích, cùng thư mục artifact hoặc cùng storage path. Không coi việc đã dùng subprocess là bằng chứng an toàn về dữ liệu.

### 1.3 Scheduler của một dịch vụ có phạm vi quản lý riêng

Một scheduler có thể xếp hàng các lần chạy của cùng job, còn job khác vẫn được chạy song song. Một cơ chế khác có thể quản lý tới cấp model. Tài liệu [Job scheduler](https://docs.getdbt.com/docs/deploy/job-scheduler) và [state-aware orchestration](https://docs.getdbt.com/docs/deploy/state-aware-about) mô tả các phạm vi này cho dbt platform theo tính năng tương ứng.

Khi áp dụng, cần xác minh phạm vi bảo vệ thực tế: cùng job hay nhiều job, cùng environment hay nhiều environment, có bao gồm lệnh từ CLI ngoài scheduler hay không. Một job thủ công hoặc Spark writer không tự tham gia cơ chế chỉ được cấu hình cho deployment job trong một dịch vụ.

## 2. Tài nguyên trùng phải nhận diện bằng đích thực tế

### 2.1 Tên logic không đủ làm khóa đồng bộ

Các trường hợp sau có thể cùng ghi một đích:

- Hai model có tên khác nhưng cấu hình cùng alias, database và schema.
- Hai project khác nhau đều xây bảng `analytics.fct_orders`.
- Hai target khác tên nhưng resolve tới cùng account/database/schema.
- Một job dbt và một job Spark cùng sửa một bảng hoặc cùng storage location.
- Model chính và một hook cùng cập nhật bảng watermark hoặc audit dùng chung.
- Hai bảng external có tên catalog khác nhau nhưng trỏ cùng vùng file vật lý.

Khóa điều phối cần đại diện cho tài nguyên mà thao tác thực sự chạm tới. Với PostgreSQL, có thể là cluster/instance, database, schema và relation. Với nền tảng khác, cần account/project, catalog/dataset và các cấp tương ứng. Nếu thao tác thay file ngoài catalog, phải xét cả identity của storage location và transaction log.

### 2.2 Namespace riêng giúp giảm va chạm

Dev và CI nên có vùng ghi riêng theo người dùng hoặc attempt khi phù hợp. Nhưng phải kiểm tra quy tắc schema cuối cùng, alias và quyền, không chỉ `target.name`. Một macro bỏ tiền tố target schema có thể làm nhiều vùng ghi nhập lại thành một schema nghiệp vụ chung.

Namespace riêng không tự tách compute, dữ liệu nhạy cảm hoặc nguồn đọc. Nó chủ yếu giải quyết nhóm va chạm vào đối tượng đích đã được tách. Nếu hai job vẫn dùng chung bảng checkpoint hoặc artifact path, còn cần ranh giới tương ứng cho những tài nguyên đó.

### 2.3 Bản đồ tác động của một invocation

Một kế hoạch concurrency nên liệt kê:

| Nhóm tài nguyên | Ví dụ cần kiểm tra |
|---|---|
| Đích chính | Model table/incremental, seed, snapshot |
| Đích phụ | Bảng failure, audit, control table, watermark |
| Đối tượng DDL | Index, constraint, grant, view/pointer phục vụ |
| Không gian tạm | Temporary/intermediate/backup relation của materialization |
| Storage | External location, file hoặc transaction log |
| Bằng chứng | Manifest, run results, log, cache và checkpoint cục bộ |

Các tên relation tạm không nên được giả định luôn có invocation ID hay luôn dùng temporary table chỉ riêng session. Tùy adapter/materialization, có thể có đối tượng trung gian có tên ổn định trong schema. Cần xem cách materialization thực tế hoạt động để biết hai invocation có va chạm trước cả lúc thay đích chính hay không.

## 3. Tình huống xuyên suốt: hai writer và hai snapshot

### 3.1 Dữ kiện nguồn

Dự án học tập `orders_concurrency` có một fact `analytics.fct_orders` và mart ngày `analytics.mart_daily_orders`. Mỗi order_id có một dòng trong fact. Cả hai snapshot dưới đây chỉ có đơn COMPLETED; mart nhóm theo order_date, đếm đơn và cộng net_amount.

`order_date` là kiểu date, theo quy ước ngày UTC. `net_amount` dùng **training_amount_unit**, không phải tiền tệ thực. Không có thông tin thanh toán, hoàn tiền hay doanh thu hạch toán. Revision tính toán giữ nguyên **R51** trong toàn bộ tình huống, để chỉ xét nguồn và thứ tự ghi.

Snapshot **S51** đã cố định tại mốc học tập 2026-07-02 02:00:00 UTC:

| `order_id` | `order_date` | `source_version` của dòng | `net_amount` |
|---|---|---:|---:|
| O901 | 2026-07-01 | 1 | 100 |
| O902 | 2026-07-01 | 1 | 60 |

Snapshot **S52** đã cố định tại 2026-07-02 02:10:00 UTC:

| `order_id` | `order_date` | `source_version` của dòng | `net_amount` |
|---|---|---:|---:|
| O901 | 2026-07-01 | 2 | 130 |
| O902 | 2026-07-01 | 1 | 60 |
| O903 | 2026-07-02 | 1 | 40 |

S51/S52 là snapshot ID do bài đặt; không mặc định chúng là trường bắt buộc của dbt. Trong fixture, hệ thống nguồn xác nhận S52 là trạng thái thay thế mới hơn S51 theo một thứ tự đã biết. `source_version` là phiên bản tăng có ý nghĩa trong từng order_id, không phải một timestamp hay một global watermark áp cho mọi khóa. Không có hard delete hoặc thay đổi order_date trong tình huống này.

### 3.2 Trạng thái đầu và trạng thái cần phục vụ

Đích ban đầu T51 phản ánh S51: 2 dòng, tổng net 160. Mart có một dòng ngày 2026-07-01, count 2 và net 160.

Theo yêu cầu học tập, đầu ra sau hoàn tất phải phản ánh S52:

| Ngày | Số đơn | Net |
|---|---:|---:|
| 2026-07-01 | 2 | 190 |
| 2026-07-02 | 1 | 40 |

Fact cần 3 dòng và tổng 230. O901 phải có source_version 2, net 130; O903 phải xuất hiện một lần. Đạt số dòng 3 mà O901 còn 100 vẫn là sai.

### 3.3 Hai job không có hợp đồng chung

- **Job A** là job cập nhật, đọc S52 và muốn đưa đích tới trạng thái mới.
- **Job B** là một thao tác thủ công đã lấy S51 trước đó, vẫn muốn ghi dữ liệu cũ.

Xét một lịch minh họa trong đó B chuẩn bị dữ liệu cũ, A ghi S52 thành công, rồi B thực hiện một lần thay toàn bộ đích từ S51 thành công. Trạng thái cuối có thể quay về 2 dòng và tổng 160, dù cả hai lần ghi đều hợp lệ về mặt transaction và không có ghi vật lý hỏng.

Đây là một lịch giả định có thứ tự cụ thể, không phải tuyên bố rằng mọi adapter chắc chắn thực thi hai full refresh theo lịch đó. Nền tảng khác có thể cho đợi, báo lỗi hoặc xử lý khác. Điểm cần thấy là **một thứ tự commit hợp lệ vẫn có thể đưa dữ liệu cũ thành bản cuối** nếu chính sách công bố không từ chối nguồn cũ.

Nếu B chỉ upsert hai khóa từ S51 sau A và ghi đè giá trị mà không so version, O903 có thể vẫn được giữ nhưng O901 quay về 100. Fact khi đó có 3 dòng, tổng 200; mart ngày 1 là 160 và ngày 2 là 40. Đây là trạng thái trộn: không đúng S51 cũng không đúng S52.

Hai phương án thay toàn bộ và upsert trên là các kịch bản độc lập. Không cộng dồn chúng để tính một trạng thái thứ ba.

### 3.4 Chỉ thêm mutex chưa đủ

Một mutex có thể bảo đảm A và B không cùng nằm trong vùng ghi. Nếu A được chạy trước rồi B nguồn cũ được chạy sau, lỗi dữ liệu lùi vẫn xảy ra. Mutual exclusion giải quyết sự chồng lấn; chính sách nhận việc và công bố mới quyết định nguồn/revision nào được phép trở thành hiện trạng.

Một hợp đồng phù hợp cho fixture có thể yêu cầu:

1. Mỗi thời điểm chỉ một writer được phép sửa fact hiện hành.
2. Sau khi S52 được chấp nhận, một yêu cầu thay toàn bộ bằng S51 bị từ chối, trừ quy trình rollback có chủ đích.
3. Nếu upsert theo dòng dùng source_version, không thay phiên bản cao bằng phiên bản thấp; trường hợp cùng version khác payload phải được phát hiện.
4. Mart chỉ được công bố với ngữ cảnh nguồn đã kiểm tra, không lấy bằng chứng từ một phiên bản fact khác.

Mục 3 cần cơ chế ghi/đối chiếu thực tế hỗ trợ, không tự xuất hiện chỉ vì đặt `unique_key='order_id'` trong dbt. Một MERGE cập nhật mọi cột khi khóa khớp thường cần logic bổ sung nếu muốn áp quy tắc so version như vậy.
## 4. Phân tích công việc nào được phép song song

### 4.1 Dùng tập đọc và tập ghi

Đặt `R(A)` là tập tài nguyên A đọc và `W(A)` là tập A có thể thay đổi. Với một công việc khác B, những giao nhau cần xem xét gồm:

```text
W(A) ∩ W(B): hai công việc có thể sửa cùng tài nguyên
W(A) ∩ R(B): A có thể đổi dữ liệu B đang hoặc sắp đọc
R(A) ∩ W(B): B có thể đổi dữ liệu A đang hoặc sắp đọc
```

Các phép kiểm tra này là công cụ phân tích, không phải quy tắc duy nhất quyết định engine sẽ cho chạy hay không. Đọc và ghi cùng bảng có thể được engine hỗ trợ bằng snapshot phù hợp. Hai thao tác không trùng khóa logic vẫn có thể tranh metadata, file, index, nguồn lực hoặc đối tượng tạm.

Nếu hai job chỉ đọc cùng một nguồn và ghi vào hai namespace độc lập, chúng có thể là ứng viên chạy song song. Vẫn cần giới hạn tài nguyên và bảo đảm đầu vào đúng, nhưng không nhất thiết khóa toàn môi trường chỉ vì cùng dùng một bảng raw.

### 4.2 Đồ thị trong một job không xếp thứ tự cho job khác

Giả sử A có `fct_orders -> mart_daily_orders`. Trong A, mart đợi fact của A theo DAG. Trong lúc đó, B có thể thay fact giữa hai bước nếu không có điều phối liên job.

Một lịch có thể là:

```text
A xây fact từ S52
B thay fact bằng S51
A tính mart từ fact hiện hành S51
A kết thúc
```

A đã tuân thứ tự nội bộ nhưng mart không phản ánh S52 như mục tiêu. Kiểm tra chỉ unique/not null cũng có thể không phát hiện sự lùi này. Cần kiểm tra nguồn/phiên bản và một cách giữ liên kết giữa fact được kiểm tra với mart được công bố.

Không nhất thiết phải giữ một khóa toàn hệ thống suốt DAG. Có thể dùng bảng phiên bản riêng, snapshot nhất quán, lineage về phiên bản dữ liệu hoặc khóa một nhóm đầu ra đủ nhỏ. Điểm quan trọng là hợp đồng phải ngăn sự thay đổi không được chấp nhận ở giữa các bước phụ thuộc.

### 4.3 Tài nguyên vật lý có thể rộng hơn phạm vi ngày

Hai backfill chọn ngày khác nhau có thể không trùng dòng nguồn, nhưng MERGE có thể đọc đích rộng, thao tác có thể sửa cùng file hoặc DDL có thể tác động toàn bảng. Một chiến lược thay partition còn cần đầu vào đầy đủ cho partition, không chỉ những dòng mới phát sinh.

Chỉ cho chạy theo partition khi đã biết:

- Cách ánh xạ điều kiện nguồn sang tập khóa và phạm vi đích.
- Những file/partition/đối tượng vật lý mà chiến lược ghi có thể chạm tới.
- Cách xử lý khóa chuyển ngày, hard delete, batch rỗng và metadata change.
- Khả năng nền tảng hỗ trợ thao tác song song theo phạm vi đó.
- Các downstream có bị tính từ trạng thái trung gian hoặc tập đầu vào trộn không.

Nếu chưa có bằng chứng này, khóa ở cấp relation có thể là một điểm bắt đầu dễ giải thích hơn. Nó giảm concurrency nhưng tạo ranh giới rõ để đo và cải tiến sau đó.

## 5. Chọn phạm vi điều phối

| Cấp kiểm soát | Trường hợp phù hợp | Đánh đổi |
|---|---|---|
| Toàn môi trường | Vận hành đơn giản, thao tác có phạm vi khó phân tách | Chặn cả những job độc lập |
| Nhóm dữ liệu hoặc nhánh phục vụ | Fact và mart cần được cập nhật theo một hợp đồng chung | Phải xác định đúng thành viên và điểm công bố |
| Relation | Nhiều job có thể cùng ghi một bảng | Đơn giản hơn partition nhưng hạn chế xử lý độc lập |
| Partition/tập khóa | Đã chứng minh phạm vi ghi tách biệt | Quản lý phức tạp, cần xử lý thao tác toàn bảng |
| Phiên bản công bố | Xây độc lập rồi tranh quyền chuyển bản phục vụ | Cần cơ chế publish và quản lý phiên bản |

Không có một cấp luôn tối ưu. Cần bắt đầu từ yêu cầu đúng dữ liệu, sau đó đo thời gian đợi và tải để chọn mức song song phù hợp. Không làm hẹp khóa chỉ vì muốn tăng throughput khi chưa xác định được các tài nguyên phụ có thể va chạm.

### 5.1 Khóa theo tài nguyên, không chỉ theo tên job

Nếu A dùng khóa `hourly-orders` còn B dùng khóa `manual-backfill`, hai khóa không xung đột dù cùng ghi fact. Hãy ánh xạ cả hai về một định danh chung của fact hoặc nhóm dữ liệu được bảo vệ.

Một key mô tả có thể là:

```text
warehouse=training-pg-cluster
 database=dbt_prod
 schema=analytics
 relation=fct_orders
 scope=writer
```

Đây là identity logic của bài. Hệ thống lock có thể mã hóa thành một số, chuỗi hoặc ID registry, nhưng mọi writer phải dùng cùng ánh xạ. Không dùng các cách chuẩn hóa hoa/thường, alias hoặc hash không thống nhất giữa hai ứng dụng.

Với hash, va chạm có thể làm khóa quá rộng hoặc khiến việc truy vết khó hiểu. Một registry định danh tường minh giúp điều tra, nhưng bản thân registry cũng phải có cách tạo ID nhất quán. Không tự sinh key khác nhau ở mỗi attempt cho cùng một resource; attempt ID thuộc metadata chủ sở hữu, không phải phần làm mất xung đột của key.

### 5.2 Khóa partition cần một hàng rào cho thao tác toàn bảng

Giả sử hai backfill chỉ khóa `fct_orders/2026-07-01` và `fct_orders/2026-07-02`. Một full refresh khóa `fct_orders/all` sẽ không tự xung đột với hai key kia nếu lock service chỉ hiểu chuỗi độc lập.

Một protocol có thể được thiết kế như sau:

```text
Ghi một partition:
    lấy shared lock của cổng toàn relation
    lấy exclusive lock của partition cần ghi
    thực hiện và hoàn tất vùng được bảo vệ
    nhả khóa theo protocol

Thay toàn relation / đổi schema:
    lấy exclusive lock của cổng toàn relation
    thực hiện và hoàn tất vùng được bảo vệ
    nhả khóa theo protocol
```

Shared/exclusive ở đây là chế độ do cơ chế đồng bộ phải thực sự hỗ trợ. Protocol chỉ đúng khi mọi thao tác liên quan đều tuân theo, luôn lấy cổng relation trước và không có writer đi vòng. Nếu công cụ hiện tại chỉ có mutex đơn giản, không giả lập hierarchy bằng tên key; có thể dùng một mutex relation cho cả hai loại thao tác đến khi có giải pháp đã kiểm chứng.

Một thao tác nhiều partition cần tập key ổn định và thứ tự lấy khóa thống nhất. Đừng vừa giữ partition thứ nhất vừa tùy ý phát hiện thêm partition thứ hai nếu điều đó tạo chu kỳ chờ với job khác. Cần một cách đặt trước tập tài nguyên hoặc một protocol tăng phạm vi có kiểm soát.

### 5.3 Khoảng thời gian giữ khóa

Giữ khóa quá ngắn có thể bảo vệ câu ghi nhưng bỏ hở bước kiểm tra hoặc publish. Ví dụ A nhả khóa fact rồi chạy test, B thay fact, test của A pass trên dữ liệu B; bằng chứng đó không xác nhận bản A vừa tạo.

Có hai hướng rõ ràng:

- Giữ phạm vi bảo vệ đủ lâu cho các kiểm tra và công bố cần đọc chính bản đã ghi.
- Tạo một phiên bản bất biến/định danh snapshot để kiểm tra và công bố mà không phụ thuộc tên relation mutable.

Giữ khóa suốt một loạt phép kiểm tra rất dài có thể giảm khả năng phục vụ. Cách phiên bản hóa cần nhiều tài nguyên và quản lý hơn. Chọn dựa trên hợp đồng nhất quán mà consumer cần, không chỉ thời gian một câu MERGE.

## 6. Database lock, transaction và isolation bảo vệ điều gì?

### 6.1 Không có ghi hỏng chưa chắc đã đúng nghiệp vụ

Trong fixture, A commit S52 rồi B commit S51 là một thứ tự tuần tự. Một cơ chế serializable không có nhiệm vụ suy rằng S51 bị cấm vì cũ hơn; điều kiện đó phải được đưa vào logic giao dịch hoặc protocol công bố. Serializable cũng không có nghĩa engine luôn chọn thứ tự theo thời gian dữ liệu nguồn.

Isolation là hợp đồng về các tương tác quan sát được của transaction. Nó không tự nâng mọi thao tác của nhiều model/dbt invocation thành một transaction chung. Tài liệu [PostgreSQL transaction isolation](https://www.postgresql.org/docs/18/transaction-iso.html) giải thích các cấp isolation và việc một số cấp có thể yêu cầu retry khi engine không thể chấp nhận lịch đồng thời.

Một snapshot đọc nhất quán cho một câu truy vấn không tự bảo đảm ba câu truy vấn khác nhau của ba model đều đọc cùng một trạng thái nguồn. Nếu yêu cầu cần bộ đầu ra cùng snapshot, phải thiết kế cách giữ snapshot/phiên bản hoặc thứ tự phù hợp.

### 6.2 Lock wait khác deadlock

**Lock wait** xảy ra khi công việc đợi tài nguyên đang bị giữ theo một điều kiện xung đột. Chờ có thể hợp lệ nếu thời gian hữu hạn và đúng chủ đích.

**Deadlock** có một chu kỳ phụ thuộc: A giữ tài nguyên X và đợi Y, B giữ Y và đợi X. Nền tảng có thể phát hiện và hủy một transaction để phá chu kỳ. Không phải mọi câu truy vấn chạy lâu đều là deadlock; có thể nó đang quét dữ liệu, đợi compute, đợi I/O hoặc chờ một holder không nằm trong chu kỳ.

Các biện pháp thiết kế gồm thống nhất thứ tự lấy khóa, tránh giữ transaction mở khi không làm việc, giảm vùng bảo vệ và đặt giới hạn chờ phù hợp. Với khóa ở nhiều hệ thống khác nhau, cần xem cả chu kỳ xuyên scheduler, lock service và warehouse, không chỉ lock manager của một database.

### 6.3 Advisory lock là protocol hợp tác

PostgreSQL có advisory lock ở cấp session và transaction, với vòng đời khác nhau. Nó chỉ có tác dụng đối với các bên cùng dùng đúng key; một câu ghi thông thường không tự bị chặn chỉ vì một ứng dụng đã lấy advisory lock cho resource đó. Tham khảo [Explicit locking](https://www.postgresql.org/docs/18/explicit-locking.html).

Ví dụ SQL khái niệm sau phải chạy trong **cùng một connection và transaction** với những thao tác được bảo vệ. Nó chưa thực thi và phần thao tác dữ liệu được lược bỏ có chủ đích:

```sql
begin;
set local lock_timeout = '5s';

-- Key (7100, 51) được registry của ví dụ dành cho writer của fact này.
select pg_advisory_xact_lock(7100, 51);

-- Các thao tác đọc/ghi/kiểm tra cùng transaction được đặt ở đây.
-- Đây không phải một model dbt hoàn chỉnh hoặc custom materialization.

commit;
```

Định nghĩa hàm và các chế độ thử lấy khóa có trong [PostgreSQL advisory lock functions](https://www.postgresql.org/docs/18/functions-admin.html#FUNCTIONS-ADVISORY-LOCKS). Key ví dụ chỉ có ý nghĩa trong protocol/database của nó; không coi hai database khác nhau tự được đồng bộ nhờ cùng cặp số.

Không chạy đoạn lấy transaction lock trong một `dbt run-operation` rồi giả định nó giữ khóa cho một lệnh `dbt build` khác sau đó. Connection/transaction của bước lấy khóa có thể đã kết thúc, còn model được chạy ở connection khác. Một pre-hook và post-hook cũng không tự tạo khóa đúng phạm vi cho cả DAG; phải kiểm tra vòng đời connection/transaction và hành vi adapter thực tế.

### 6.4 Session lock bằng connection giám sát cũng có điểm yếu

Một wrapper có thể giữ session lock trên một connection riêng trong lúc dbt chạy. Cách đó có thể điều phối các wrapper cùng tuân thủ, nhưng nếu connection giữ khóa mất mà query ghi của dbt vẫn tiếp tục, resource có thể bị mở cho writer mới trong lúc writer cũ còn hoạt động.

Do đó cần kiểm soát mất quyền sở hữu, hủy/đối chiếu query và cách ngăn writer cũ công bố. Không chỉ đặt một lệnh unlock vào finally rồi kết luận không còn writer chồng lấn. Session lock cũng cần một đường thoát và quyền quan sát để phát hiện chủ sở hữu treo.

Bài chỉ minh họa các điểm thiết kế; không cung cấp macro khóa chung cho mọi adapter. Một macro có vẻ chạy được trên một database chưa đủ chứng minh đã bảo vệ đúng phạm vi của pipeline đa connection.
## 7. Khóa phân tán, lease và writer đã mất quyền

### 7.1 Bản ghi “running” không tự là một mutex

Một cách triển khai dễ lỗi là A và B cùng đọc bảng control, cùng thấy không có job running, rồi mỗi bên insert một dòng running. Phép “kiểm tra rồi ghi” tách rời không bảo đảm chỉ một bên thắng.

Cần một thao tác lấy quyền có tính nguyên tử ở nơi làm authority, chẳng hạn conditional write, compare-and-set hoặc cơ chế mutex do nền tảng hỗ trợ. Đăng ký resource và giành quyền phải có hợp đồng xung đột rõ; chỉ ghi log sau khi đã bắt đầu không phải admission control.

Metadata chủ sở hữu cần đủ phân biệt hai attempt của cùng job. Khi nhả khóa, phải xác minh khóa vẫn thuộc owner/token của chính attempt đó. Một attempt cũ không được xóa khóa mới chỉ vì resource key giống nhau.

### 7.2 TTL không chứng minh writer đã dừng

Một lease có thời hạn giúp tránh giữ khóa vô hạn khi owner chết. Owner thường cần gia hạn trong lúc làm việc. Tuy vậy, owner có thể bị tạm ngừng, mất mạng với lock service hoặc không gửi heartbeat kịp trong khi query warehouse vẫn chạy.

Lịch minh họa, với các số chỉ phục vụ bài học:

```text
00s: A nhận lease trong 120 giây
80s: A mất kết nối với lock service; query warehouse chưa dừng
120s: lease hết hạn theo authority
125s: B nhận lease mới và bắt đầu
130s: query cũ của A vẫn có khả năng commit
```

Tăng TTL không loại bỏ nguyên lý này; nó chỉ thay đổi thời gian chờ và xác suất quan sát lỗi. Khi mất lease, wrapper cần dừng gửi công việc mới, tìm cách hủy/đối chiếu công việc đang chạy và ngăn công bố trái quyền. Nếu chưa xác minh server đã kết thúc, không được tuyên bố “client đã thoát nên tài nguyên chắc chắn rảnh”.

### 7.3 Fencing phải được nơi nhận ghi thực thi

Fencing token thường là một số tăng theo lần cấp quyền cho cùng resource. Nếu A có token 41 và B được cấp token 42, nơi nhận ghi có thể từ chối thao tác từ token cũ theo protocol đã định.

Chỉ log token 42 trong artifact không làm câu MERGE token 41 tự bị chặn. Kiểm tra token phải được thực thi ở điểm có quyền quyết định ghi/công bố và không có khoảng hở cho writer cũ vượt qua. Một phép “đọc token còn hợp lệ” trước câu ghi, nhưng không ràng buộc nguyên tử với câu ghi hoặc quyết định publish, vẫn có thể gặp race.

Trong thiết kế direct writer, muốn dựa vào fencing phải bảo đảm mọi thay đổi liên quan được bảo vệ ở resource/transaction phù hợp. Nếu chỉ fence bước publish mà A và B vẫn sửa cùng bảng mutable trước publish, dữ liệu đã có thể bị tác động. Khi nền tảng không hỗ trợ fencing cho đường ghi trực tiếp, cần cách điều phối/khóa thực sự giữ hiệu lực hoặc chuyển sang xây phiên bản riêng với đường publish được bảo vệ.

Một token ngẫu nhiên định danh owner giúp so đúng chủ sở hữu khi release, nhưng không tự cung cấp thứ tự tăng như fencing token. Hai mục tiêu này cần được tách rõ trong thiết kế.

### 7.4 Fencing token và phiên bản nguồn là hai trục khác nhau

Token cao hơn nói rằng một attempt mới được cấp quyền sau attempt trước trong hệ thống lock. Nó không nói dữ liệu nguồn của attempt đó mới hơn. Job B dùng S51 có thể nhận token sau A dùng S52.

Vì vậy fixture cần cả:

- Quyền sở hữu thao tác vẫn còn hiệu lực.
- Nguồn/revision của candidate đáp ứng chính sách phiên bản được phép công bố.

Không dùng thứ tự token thay cho source_version, timestamp dữ liệu hoặc release revision. Cũng không dùng thời gian hoàn tất job làm đại diện cho độ mới của nguồn.

## 8. Ngăn phiên bản cũ ghi đè bằng protocol dữ liệu

### 8.1 Từ chối yêu cầu cũ ở thời điểm phù hợp

Với fixture, hệ thống có thể ghi trạng thái phục vụ hiện tại cùng snapshot ID đã được xác nhận thứ tự. Khi nhận một yêu cầu từ S51 sau khi S52 đã được chấp nhận, admission/publish policy từ chối yêu cầu đó, trừ khi đây là rollback có chủ đích với một đường vận hành riêng.

Việc so “S51 < S52” trong bài dựa trên thứ tự nguồn được cung cấp. Trong production, không đoán thứ tự bằng chuỗi ID, tên file hay timestamp client nếu nguồn không bảo đảm. Một snapshot từ hai nguồn khác nhau có thể không so được bằng một con số đơn; cần hợp đồng phiên bản hoặc cutoff của dataset đó.

Nếu candidate đã được chuẩn bị trước khi lấy khóa, sau khi lấy quyền vẫn phải kiểm tra trạng thái hiện tại. Nếu kiểm tra một lần lúc bắt đầu rồi chờ 20 phút, đến lúc ghi có thể không còn đúng điều kiện ban đầu.

### 8.2 Upsert có kiểm soát version theo khóa

Trong fixture, O901 version 2 phải không bị version 1 ghi lùi. Một câu SQL PostgreSQL khái niệm có thể biểu diễn điều kiện cập nhật như sau, với giả định bảng có constraint phù hợp cho `ON CONFLICT` và batch đã đạt kiểm tra khóa:

```sql
-- Minh họa ngữ nghĩa theo dòng, chưa thực thi.
insert into analytics.fct_orders as current_row
    (order_id, order_date, source_version, net_amount)
select order_id, order_date, source_version, net_amount
from candidate_orders
on conflict (order_id) do update
set order_date = excluded.order_date,
    source_version = excluded.source_version,
    net_amount = excluded.net_amount
where excluded.source_version > current_row.source_version;
```

Đây không phải SQL mặc định mà dbt chắc chắn sinh ra từ `unique_key`, cũng không phải custom materialization hoàn chỉnh. Nó chỉ minh họa chính sách “chỉ cập nhật version lớn hơn” cho từng khóa. Cần kiểm tra adapter, constraint, transaction và phạm vi thao tác thực tế trước khi triển khai kiểu logic này.

Nếu cùng source_version nhưng net khác nhau, điều kiện trên không cập nhật, nhưng cũng không tự báo lỗi dữ liệu xung đột. Hệ thống phải phát hiện riêng trường hợp “cùng version, khác payload” theo hợp đồng nguồn. Nếu có hard delete, cần tombstone hoặc chính sách xóa thích hợp; việc bản ghi vắng trong candidate không tự xóa dòng cũ.

Version theo dòng cũng không áp dụng trực tiếp cho thay toàn bảng. Một full refresh từ S51 có thể dựng lại cả bảng mà không đi qua điều kiện cập nhật từng dòng; vì vậy cần policy ở cấp dataset cho đường đó.

### 8.3 Hai bảng có thể cần cùng một generation dữ liệu

Nếu fact phản ánh S52 còn mart phản ánh S51, từng bảng có thể có khóa duy nhất và không có lỗi transaction, nhưng bộ phục vụ không nhất quán với yêu cầu. Cần biết mart được tạo từ phiên bản fact nào và có được phép phục vụ cùng phiên bản fact hiện tại hay không.

Một cách là giữ ownership của nhóm fact/mart trong vùng cập nhật và kiểm tra. Một cách khác là xây candidate fact/mart trong namespace riêng, ghi lineage về cùng snapshot rồi chuyển consumer sang một generation đã kiểm tra. Không mặc định một timestamp chạy gần nhau đủ chứng minh cùng generation.

Bộ dữ liệu có thể chấp nhận eventual consistency theo SLA. Khi đó phải nêu rõ phạm vi lệch và thời hạn cho phép, thay vì trình bày mọi thời điểm đều là một snapshot đồng nhất.

## 9. Xây riêng rồi công bố bằng compare-and-set

### 9.1 Giảm thời gian giữ khóa trên tên phục vụ

Trong thiết kế phiên bản, A và B xây candidate riêng như:

```text
candidate_A: revision R51, source S52, namespace riêng của attempt A
candidate_B: revision R51, source S51, namespace riêng của attempt B
```

Chúng không được sửa cùng relation tạm, bảng control hoặc artifact path. Sau kiểm tra, candidate mới đi qua bước tranh quyền công bố. Điều này có thể cho phép compute song song mà chỉ tuần tự hóa đoạn thay bản phục vụ.

Đường publish có thể là đổi view, cập nhật một con trỏ phiên bản hoặc cơ chế nền tảng khác. Tính nguyên tử và cách consumer đọc phải được kiểm chứng; không phải mọi warehouse/lakehouse đều có cùng khả năng.

### 9.2 Ví dụ generation và điều kiện công bố

Giả sử bản phục vụ hiện tại có:

```text
generation = 8
source = S51
revision = R51
```

A và B đều đã đọc generation 8 lúc chuẩn bị. A có candidate S52, được policy chấp nhận và publish thành generation 9 bằng compare-and-set trên trạng thái phục vụ.

Sau đó B cố publish với điều kiện “generation hiện tại vẫn bằng 8”. Điều kiện thất bại. B phải đọc lại trạng thái và đánh giá lại policy; không được tự đổi expected generation thành 9 rồi ghi đè bằng S51 chỉ để qua CAS.

Ngay cả khi B đọc generation 9 từ đầu, nguồn S51 của nó vẫn bị policy độ mới từ chối. CAS phát hiện trạng thái đã đổi so với kỳ vọng; kiểm tra phiên bản nguồn quyết định candidate có hợp lệ để thay thế hay không. Hai phép kiểm tra giải quyết hai phần khác nhau.

Mã giả minh họa điểm quyết định:

```text
current = read_serving_state()
candidate = load_validated_candidate()

require candidate.revision thuộc release được chấp nhận
require candidate.source đáp ứng policy so với current.source
require attempt còn quyền publish theo protocol

published = atomic_publish_if_current_generation_matches(
    expected_generation = current.generation,
    candidate = candidate
)

if not published:
    ghi nhận xung đột
    đọc lại trạng thái và đánh giá lại toàn bộ điều kiện
    không mặc định publish candidate cũ
```

Hàm `atomic_publish_if_current_generation_matches` là một yêu cầu kiến trúc cần được thực hiện đúng ở nền tảng, không phải API built-in dbt. Nếu pointer và metadata generation ở hai nơi không có một giao dịch chung, cần thiết kế cách chúng nhất quán khi lỗi giữa chừng.

### 9.3 Consumer không được mất liên kết phiên bản

Nếu consumer đọc một pointer mới cho mỗi câu truy vấn, hai câu liên tiếp có thể đi qua hai generation. Nếu sản phẩm cần một bộ truy vấn cùng snapshot, consumer hoặc lớp phục vụ cần giữ generation/snapshot tương ứng.

Candidate cũ chỉ được dọn khi không còn cần phục hồi hoặc có consumer đang giữ phiên bản đó, theo chính sách lưu. Cleanup cũng là writer có thể tranh với build/publish; nó phải kiểm tra ownership và trạng thái sử dụng, không drop mọi schema khớp tiền tố.

## 10. Optimistic concurrency trong lakehouse

Một table format có transaction log có thể cho nhiều writer chuẩn bị thay đổi rồi kiểm tra xung đột khi commit. Nếu có xung đột, một thao tác có thể bị từ chối thay vì làm hỏng trạng thái bảng. Việc job gặp lỗi concurrency vì thế có thể là dấu hiệu engine đang bảo vệ hợp đồng, không tự chứng minh dữ liệu bị hỏng.

Tài liệu [Delta Lake concurrency control](https://docs.delta.io/concurrency-control/) mô tả cơ chế optimistic concurrency và việc các phạm vi đọc/ghi, file và metadata ảnh hưởng xung đột. Khi dùng Spark/Delta hoặc định dạng khác, cần kiểm tra đúng tính năng, phiên bản, isolation và loại thao tác của runtime thực tế.

Từ đó, trong thiết kế dbt cần lưu ý:

- Chọn ngày nguồn khác nhau chưa chắc đủ nếu MERGE đọc hoặc sửa phạm vi đích rộng hơn.
- Đổi schema, protocol hoặc metadata có thể có phạm vi rộng hơn một partition.
- Một commit hợp lệ của từng bảng chưa tự giải quyết sự nhất quán giữa fact, mart và pointer phục vụ.
- Việc nền tảng cho phép hai append đồng thời không chứng minh chúng không tạo bản ghi nghiệp vụ trùng.

Không áp một ma trận xung đột của Delta cho mọi Iceberg, Hudi hoặc bảng Parquet. Nếu chỉ ghi file trực tiếp mà không đi qua cơ chế transaction đúng của định dạng, những bảo đảm của transaction log có thể không còn áp dụng cho đường ghi đó.

## 11. Retry khi tranh chấp: có giới hạn và phải đánh giá lại

### 11.1 Phân loại trước khi chạy lại

| Hiện tượng | Cần xác định | Hướng xử lý điển hình |
|---|---|---|
| Không lấy được mutex/slot | Chủ sở hữu, thời hạn chờ, policy hàng đợi | Chờ hoặc bỏ yêu cầu theo chính sách rõ |
| Lock timeout | Query holder, vùng khóa và giao dịch | Tìm nguyên nhân, giảm vùng giữ hoặc điều chỉnh lịch |
| Deadlock | Chu kỳ và thứ tự lấy tài nguyên | Sửa protocol thứ tự, retry transaction phù hợp |
| Serialization/commit conflict | Snapshot và phạm vi thao tác | Đọc lại trạng thái, tính lại nếu cần rồi thử có giới hạn |
| Mất kết nối sau khi gửi ghi | Query đã commit hay chưa | Đối chiếu trạng thái server trước khi kết luận |
| Candidate bị từ chối vì nguồn cũ | Candidate không còn hợp lệ | Không retry mù cùng candidate để ép công bố |
| Lỗi dữ liệu hoặc SQL | Không phải lỗi chờ tài nguyên | Sửa nguyên nhân trước khi chạy lại |

Backoff có jitter có thể làm các attempt không va nhau ngay cùng một nhịp. Nó không làm phép ghi trở nên idempotent, không sửa payload cũ và không tăng tính đúng của snapshot. Cần giới hạn số lần, tổng thời gian và điều kiện được thử lại.

### 11.2 Thử lại cả đơn vị có hợp đồng transaction

Nếu một transaction bị engine hủy vì xung đột, cần chạy lại đơn vị transaction theo hợp đồng nền tảng. Chỉ chạy lại câu cuối sau khi bỏ qua trạng thái transaction có thể sai. Nếu model có nhiều bước hoặc side effect ngoài transaction, phải biết những bước nào đã tồn tại và bước nào cần đối chiếu.

Một attempt mới cần đọc lại điều kiện đã thay đổi, chẳng hạn source/serving generation, thay vì tiếp tục dùng kế hoạch stale. Tuy nhiên, không tự đổi snapshot nguồn của một backfill mà vẫn ghi nhận như cùng bộ đầu vào; phải lưu rõ lần thử đã dùng dữ kiện nào.

Idempotence nghĩa là chạy lặp cùng yêu cầu theo hợp đồng không tạo thêm tác động ngoài dự kiến. Append không có chống trùng, hàm ngẫu nhiên, timestamp hiện tại và tác vụ gọi API bên ngoài có thể phá hợp đồng đó. Status `error` ở client không đủ để biết attempt trước chưa có tác động.

### 11.3 Hủy process không luôn hủy query đang chạy

Khi timeout ở orchestrator, cần biết remote query còn chạy hay đã kết thúc. Nếu chỉ kill process rồi lập tức cấp slot cho attempt mới, hai writer có thể chồng trên warehouse dù scheduler chỉ hiển thị một task active.

Một trạng thái `indeterminate` hoặc “chưa xác minh kết thúc” hữu ích cho vận hành. Trong trạng thái đó, cần query ID, session ID và cơ chế cancel/đối chiếu được nền tảng hỗ trợ. Không tự mở khóa chỉ vì một log heartbeat ngừng xuất hiện.

### 11.4 Mã giả cho wrapper điều phối

```text
plan = resolve_resources_revision_and_input(request)
require plan được policy cho phép

ownership = acquire_atomically(plan.resource_set, bounded_wait)
if không lấy được:
    ghi WAIT_TIMEOUT hoặc SKIPPED_BY_POLICY
    kết thúc theo chính sách, không giả là dữ liệu đã cập nhật

try:
    verify_ownership_and_current_serving_policy(ownership, plan)
    start_dbt_in_isolated_runtime(plan)
    monitor_queries_and_renew_ownership_if_needed()
    verify_remote_operations_terminal()
    validate_data_and_artifacts_for_this_attempt()
    publish_only_if_ownership_and_version_conditions_hold()
finally:
    lưu evidence và trạng thái đã biết/chưa biết
    nếu remote work đã kết thúc hoặc protocol fencing bảo đảm an toàn:
        release_only_if_still_owned_by_this_attempt()
    nếu còn trạng thái không xác định:
        dùng đường xử lý mất ownership/cancel/fencing đã thiết kế
```

Đây là mã giả mô tả trách nhiệm, chưa phải lock client để triển khai. Nếu lease đã hết, wrapper không thể tiếp tục “giữ” quyền chỉ bằng một trạng thái trong bộ nhớ; protocol phải ngăn writer cũ có tác động trái quyền tại nơi thực sự nhận ghi/publish.
## 12. Quan sát tranh chấp bằng dữ liệu vận hành

### 12.1 Định danh đủ để nối các tầng

Một lần chạy cần liên kết được job/attempt, invocation, principal, query/session ID và resource key. Nếu chỉ có tên model, rất khó biết một query đang chặn thuộc lần hourly, backfill hay thao tác thủ công nào.

Metadata hữu ích gồm:

| Nhóm | Ví dụ trường cần lưu |
|---|---|
| Yêu cầu | Job ID, trigger, scheduled time, request ID |
| Attempt | Attempt ID, invocation ID, revision, input snapshot |
| Quyền sở hữu | Resource key, owner ID, token/generation, thời điểm lấy/gia hạn/nhả |
| Warehouse | Principal, database/catalog, query ID, session ID |
| Phạm vi | Relation/partition/khóa dự kiến, chế độ full refresh hay incremental |
| Kết quả | Chờ, đang chạy, ghi xong, kiểm tra đạt, publish, bị từ chối, không xác định |
| Thời gian | Queue wait, lock wait, execute, validate, publish, tổng end-to-end |

Token và snapshot trong metadata hỗ trợ điều tra, nhưng như đã nêu, ghi chúng vào log không thực thi fencing hoặc policy độ mới. Cần xem cả nơi quyết định quyền ghi/publish.

Không đưa credential vào thông tin định danh. Query text và message lỗi cũng có thể chứa SQL hoặc dữ liệu nghiệp vụ; quyền quan sát nên đủ cho nhiệm vụ và phù hợp với nội dung được lưu.

### 12.2 Một truy vấn quan sát PostgreSQL

Truy vấn minh họa sau chỉ đọc metadata trạng thái hiện tại, chưa được thực thi:

```sql
select
    pid,
    datname,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) as blocking_pids
from pg_stat_activity
where datname = current_database()
  and pid <> pg_backend_pid();
```

`pg_stat_activity` hỗ trợ quan sát hoạt động, còn `pg_blocking_pids` hỗ trợ nhận diện session chặn một yêu cầu lock. Một số trường có thể không hiển thị đầy đủ theo quyền của người đọc. Nguồn đối chiếu là [PostgreSQL monitoring statistics](https://www.postgresql.org/docs/18/monitoring-stats.html) và [system information functions](https://www.postgresql.org/docs/18/functions-info.html).

Đây là một ảnh chụp tại thời điểm truy vấn, không phải lịch sử đầy đủ. Danh sách blocker rỗng cũng không tự chứng minh query nhanh hay không có tranh tài nguyên; nó có thể đợi compute, I/O hoặc một loại điều kiện khác. Cần ghép với query history và log của job để hiểu chuỗi sự kiện.

Không tự động hủy mọi session được trả về từ một truy vấn quan sát. Trước thao tác hủy cần xác định chủ sở hữu, tác động, trạng thái transaction và đường phục hồi. Session đang giữ lock có thể thuộc một thao tác hợp lệ đang gần hoàn tất.

### 12.3 Phân biệt các loại thời gian đợi

Một job chậm có thể dành 10 phút trong hàng đợi orchestrator, 2 phút chờ khóa và 3 phút thực thi. Giảm thời gian một model từ 3 phút xuống 2 phút chưa giải quyết hết 12 phút đợi phía trước.

Các chỉ số hữu ích gồm độ dài hàng đợi, tuổi yêu cầu lâu nhất, p95 thời gian chờ theo resource, thời gian giữ khóa, tỷ lệ timeout, số conflict retry, số yêu cầu nguồn cũ bị từ chối và số attempt không xác minh được trạng thái cuối.

Không cộng các thời gian node chạy đồng thời rồi gọi đó là thời gian toàn job. Cũng không xem một job bị skipped theo policy là “dữ liệu đã cập nhật trong 0 giây”. Dashboard cần giữ riêng kết quả xử lý yêu cầu và độ mới thực tế của đầu ra phục vụ.

## 13. Hàng đợi, công suất và chính sách bỏ/gộp yêu cầu

### 13.1 Tuần tự hóa có thể làm hàng đợi tăng mãi

Giả sử một resource chỉ có một writer, mỗi job giữ vùng bảo vệ đúng 20 phút, lịch tạo yêu cầu mỗi 15 phút. Không có retry, ưu tiên hay thời gian chuẩn bị khác trong ví dụ.

| Yêu cầu | Mốc lịch | Bắt đầu | Kết thúc | Thời gian đợi |
|---|---:|---:|---:|---:|
| J1 | 0 | 0 | 20 | 0 |
| J2 | 15 | 20 | 40 | 5 |
| J3 | 30 | 40 | 60 | 10 |
| J4 | 45 | 60 | 80 | 15 |

Đơn vị là phút tính từ mốc đầu. Khóa đã ngăn writer chồng, nhưng thời gian chờ tăng thêm 5 phút ở mỗi yêu cầu theo giả định này. Đây là vấn đề công suất/lịch, không phải bằng chứng nên bỏ khóa.

Có thể giảm thời gian giữ vùng bảo vệ, tối ưu model, đổi lịch, tăng năng lực đúng nút thắt, phân vùng an toàn hoặc chọn cách xây riêng rồi publish ngắn hơn. Tăng số thread khi warehouse đang quá tải có thể làm tình hình tệ hơn; cần đo giới hạn thực tế.

### 13.2 Bỏ một lần chạy có thể đúng hoặc làm mất dữ liệu

Nếu job đọc một snapshot đầy đủ mới nhất và mục tiêu chỉ là phục vụ trạng thái gần hiện tại, có thể thiết kế gộp các yêu cầu đang đợi thành một yêu cầu mới phù hợp. Nhưng phải xác nhận snapshot mới bao phủ phần công việc của yêu cầu bị bỏ và những side effect cần thiết không bị mất.

Nếu mỗi job xử lý một cửa sổ dữ liệu riêng, bỏ yêu cầu ngày cũ có thể tạo lỗ hổng lịch sử. Khi đó cần catch-up/backfill hoặc một queue giữ đủ phạm vi, không chỉ giữ yêu cầu mới nhất.

Policy cần trả lời rõ:

- Yêu cầu đang chạy có được thay bằng yêu cầu mới không, hay chỉ gộp các yêu cầu chưa bắt đầu?
- Phạm vi dữ liệu của các yêu cầu được hợp/gộp thế nào?
- Snapshot/revision nào được dùng sau gộp?
- Làm sao kiểm tra những cửa sổ bị bỏ đã thực sự được bao phủ?
- SLA freshness và lịch sử cần giữ là gì?

Một status như `SKIPPED_BY_POLICY` cần có lý do và yêu cầu thay thế nếu có. Không trình bày nó như `success` của model chưa chạy.

### 13.3 Ưu tiên và tránh bỏ đói

Backfill dài có thể chiếm resource khiến job phục vụ gần thời gian thực phải chờ. Ngược lại, nếu mọi yêu cầu nhỏ luôn được ưu tiên, backfill có thể không bao giờ hoàn tất.

Có thể chia backfill thành các cửa sổ an toàn, đặt lịch bảo trì, dùng queue theo lớp dịch vụ hoặc dành một phần công suất phù hợp. Cần tránh giữ một khóa thô trong lúc chỉ chờ tài nguyên không liên quan. Tuy vậy, không nhả rồi lấy lại giữa các bước nếu điều đó phá hợp đồng nhất quán của dataset.

Fairness và ưu tiên thuộc policy vận hành. Một mutex tự thân không cam kết mọi yêu cầu sẽ được phục vụ theo FIFO hoặc trong một thời hạn, trừ khi cơ chế cụ thể bảo đảm điều đó.

## 14. Tránh va chạm ở runtime và artifact

### 14.1 Thư mục làm việc riêng cho từng attempt

Hai invocation ghi cùng `target/manifest.json`, `target/run_results.json` hoặc log path có thể làm bộ bằng chứng bị trộn dù các bảng warehouse tách biệt. Cache parsing hoặc thư mục package cũng cần được xem xét nếu nhiều process có thể sửa cùng lúc.

Một cách tổ chức là mỗi attempt có checkout/runtime hoặc các đường output đã tách rõ, dependency được chuẩn bị phù hợp rồi dùng như dữ liệu không đổi trong lúc chạy. Cần chọn cách làm theo công cụ triển khai thực tế, không giả định mọi cờ path đều tồn tại và giống nhau giữa các engine.

Ví dụ cấu trúc logic:

```text
runtime/
  hourly-orders-attempt-7/
    project-or-checkout/
    artifacts/
    logs/
  backfill-orders-attempt-2/
    project-or-checkout/
    artifacts/
    logs/
```

Tên thư mục giúp tổ chức; metadata bên trong vẫn cần chứng minh đúng invocation, target, revision và snapshot. Đường dẫn khác nhau không xác thực nội dung tệp.

### 14.2 Tách cả tài nguyên phụ ngoài bảng chính

Hai model độc lập cùng insert vào audit table có thể phù hợp nếu audit được thiết kế append với event ID chống trùng hoặc ngữ nghĩa phù hợp. Nhưng hai model cùng dùng một dòng “last_success” làm watermark có thể ghi đè trạng thái của nhau.

Một checkpoint dùng chung giữa hai stream/job cũng có thể làm sai tiến độ hoặc tạo xung đột, tùy engine. Cần biết checkpoint đại diện cho nguồn/consumer nào và ai sở hữu quyền thay đổi nó.

Các hoạt động maintenance như compaction, schema migration, VACUUM theo nghĩa nền tảng, cleanup hoặc thay quyền phải được đưa vào kế hoạch concurrency khi có thể xung đột. Chỉ quản lý job build mà bỏ qua maintenance có thể để lại một writer đi vòng protocol.

## 15. Quy trình xử lý một sự cố tranh chấp

### Bước 1: Xác định có tranh chấp thật hay không

Thu thập mốc thời gian, resource thực tế, query/session ID và trạng thái đợi. Phân biệt thiếu query slot, lock wait, deadlock, commit conflict, query chậm và lỗi dữ liệu. Đừng hủy hàng loạt job chỉ vì cùng thời điểm thấy runtime tăng.

### Bước 2: Giữ bằng chứng và giới hạn writer mới

Lưu artifact/log của các attempt và thông tin source/revision. Ngăn yêu cầu mới tiếp tục tác động vào cùng phạm vi theo cơ chế vận hành đã thiết kế. Phải tìm cả thao tác thủ công và tác vụ ngoài dbt.

Không xóa ngay khóa hoặc control row chỉ vì thấy owner không còn heartbeat. Cần biết lease đã hết hay còn hiệu lực, remote query có chạy không và protocol xử lý writer cũ là gì.

### Bước 3: Xác minh trạng thái thực tại warehouse

Dùng query history, lock manager và dữ liệu đích để biết thao tác nào đã commit, còn chạy hoặc bị hủy. Nếu mất phản hồi, giữ trạng thái chưa xác định cho đến khi có đủ bằng chứng. Một exit code lỗi của client không chứng minh không có ghi.

Với fixture, kiểm tra cụ thể O901 và O903: O901=100, O903 còn tồn tại tạo tổng 200 là dấu hiệu trạng thái trộn của kịch bản upsert cũ; 2 dòng tổng 160 là trạng thái S51 của kịch bản thay toàn bộ. Các mẫu số này chỉ đúng với dữ kiện fixture, không phải một bộ suy luận tự động cho production.

### Bước 4: Chọn bản dữ liệu cần đạt

Xác định source/revision được phép phục vụ, cách đối chiếu và phạm vi downstream. Nếu cần trở về S52, phải có nguồn S52 hoặc khả năng tái tạo hợp lệ; không chạy lại B từ S51 chỉ vì B là job cuối bị lỗi.

Nếu phát hiện dữ liệu mới hơn đã được công bố hợp lệ, có thể không cần ghi lại từ một candidate cũ. “Hoàn tất yêu cầu” có thể là từ chối nó vì stale theo policy, với bằng chứng rõ ràng.

### Bước 5: Sửa trong phạm vi có kiểm soát

Thực hiện rebuild/backfill/restore theo kế hoạch đã xác minh, kiểm soát writer và giữ đường quay lui phù hợp. Kiểm tra dữ liệu theo khóa/hạt, phiên bản nguồn và downstream trước khi publish.

Nếu đã thay đổi protocol lock hoặc source policy, cần bảo đảm các writer khác cũng áp dụng. Một wrapper mới chỉ cho job A không bảo vệ khỏi job B vẫn chạy đường cũ.

### Bước 6: Tiếp tục lịch và sửa nguyên nhân

Xác minh không còn remote query cũ có thể ghi muộn, trạng thái lock/lease được thu hồi đúng owner và checkpoint phản ánh dữ liệu đã chấp nhận. Bật lại lịch theo công suất và policy queue đã quyết định.

Nguyên nhân có thể là overlap ngoài ý muốn, key điều phối sai, thiếu barrier full refresh, token chỉ được log, source policy chưa có hoặc output path dùng chung. Hồ sơ sự cố cần nêu nguyên nhân ở đúng tầng để lần sửa không chỉ làm giảm triệu chứng tạm thời.

## 16. Kiểm chứng thiết kế chạy đồng thời

Một bài kiểm thử concurrency cần tạo một thứ tự xen kẽ có chủ đích để quan sát invariant, thay vì chỉ chạy hai job rồi hy vọng chúng va nhau đúng lúc. Có thể dùng barrier/điểm dừng trong môi trường thử phù hợp và quan sát server, với quyền cùng phạm vi đã tách biệt.

Các kịch bản cần cân nhắc theo thiết kế:

| Kịch bản | Invariant cần quan sát |
|---|---|
| Hai yêu cầu cùng resource | Chỉ một bên được vào vùng ghi theo protocol |
| Hai yêu cầu resource độc lập | Không bị chặn bởi một khóa quá rộng ngoài chủ đích |
| Partition writer và full refresh | Hàng rào toàn bảng thực sự ngăn overlap không được phép |
| Owner mất lease khi query còn chạy | Writer cũ không được tác động trái quyền/publish sau takeover |
| Candidate cũ hoàn tất sau candidate mới | Nguồn cũ bị từ chối theo policy |
| Retry sau mất phản hồi commit | Không nhân đôi hoặc âm thầm bỏ sót công việc |
| Cùng version nhưng khác payload | Có phát hiện xung đột dữ liệu theo hợp đồng |
| Hai attempt cùng hoàn tất | Artifact và owner metadata không bị trộn |
| Cleanup gặp candidate đang dùng | Không xóa phiên bản/tài nguyên còn được bảo vệ |

Đây là gợi ý thiết kế kiểm chứng, chưa có kịch bản nào được thực thi trong bài. Việc hai lần chạy thử không thấy lỗi chưa đủ chứng minh an toàn với mọi lịch xen kẽ, mất mạng hay sự cố. Cần lập luận từ các invariant và khả năng thực thi của cơ chế, rồi dùng kiểm thử để tìm các đường phá vỡ chúng.

## 17. Các cách làm dễ tạo cảm giác an toàn giả

| Cách làm | Vì sao chưa đủ | Cần bổ sung |
|---|---|---|
| Mọi job đặt threads=1 | Vẫn có nhiều job ghi cùng bảng | Điều phối giữa invocation theo đích thực tế |
| Đổi tên target hoặc job | Tên khác có thể resolve cùng relation | Mapping canonical của nguồn/đích và quyền |
| Chỉ tránh lịch trùng theo giờ | Runtime có thể kéo dài, có trigger thủ công | Admission control ở lúc thực thi |
| Thêm sleep cố định | Không chứng minh job trước đã kết thúc | Điều kiện/lock/state có nguồn tin cậy |
| Tạo control row sau khi bắt đầu | Hai bên có thể cùng qua bước kiểm tra | Phép lấy quyền nguyên tử |
| Dùng advisory lock ở một command khác | Lock có thể hết trước lúc model chạy | Vòng đời connection/transaction đúng phạm vi |
| Lease hết thì mặc định worker chết | Remote query có thể còn chạy | Protocol mất quyền và fencing/cancel phù hợp |
| Mọi writer dùng key khác theo job | Khóa không đại diện cùng tài nguyên | Chung key/protocol cho cùng resource |
| Retry mọi conflict ngay lập tức | Tạo bão tải, có thể dùng nguồn stale | Phân loại, đánh giá lại, backoff và giới hạn |
| Bản hoàn tất sau luôn là bản mới nhất | Thời gian hoàn tất khác độ mới nguồn | Policy revision/source và publish có điều kiện |

## 18. Bài tập tự thực hành

Các bài dùng fixture S51/S52 và các protocol được nêu, trừ nơi đề ghi một tình huống riêng. Không cần chạy dbt, tạo khóa hoặc thao tác vào hệ thống thật. Hãy ghi rõ điều được chứng minh và điều còn cần xác minh.

### Bài 1: Thread và nhiều job

Job A và B cùng có `threads: 1`, cùng ghi `analytics.fct_orders`. Người vận hành cho rằng không còn concurrency vì mỗi job chỉ có một thread.

Nhận định đó đúng không? Cần thêm lớp kiểm soát nào để ngăn hai job cùng vào vùng ghi? Có cần mọi model độc lập ở hai namespace khác nhau cũng dùng cùng một mutex toàn hệ thống không?

### Bài 2: Tính các trạng thái của fixture

Đích bắt đầu phản ánh S51. Xét hai kịch bản độc lập:

1. A thay đích thành S52, sau đó B thay toàn bộ đích bằng S51.
2. A ghi đủ S52, sau đó B upsert hai khóa S51, ghi đè mọi cột của khóa khớp mà không so version; khóa không có trong B được giữ.

Hãy tính số dòng và tổng net của fact ở cuối mỗi kịch bản. So với trạng thái S52 mong muốn, khóa nào hoặc dòng nào chưa đúng?

### Bài 3: Mutex nhưng dữ liệu vẫn lùi

A dùng S52 được cấp mutex trước và hoàn tất. B dùng S51 được cấp mutex sau và thay toàn bộ bảng. Không có thời điểm hai job cùng giữ mutex.

Mutual exclusion có bị vi phạm không? Vì sao trạng thái phục vụ vẫn có thể sai? Nêu hai điều kiện riêng cần kiểm tra ngoài quyền sở hữu mutex.

### Bài 4: Partition và full refresh

Một job khóa `orders/day-1`, một job khóa `orders/day-2`, còn full refresh khóa `orders/all`. Lock service chỉ có mutex theo chuỗi key và không biết hierarchy.

Có thể kết luận full refresh sẽ chờ hai job ngày không? Hãy mô tả một protocol barrier có ngữ nghĩa rõ hoặc một phương án thô hơn nếu công cụ chỉ hỗ trợ mutex đơn.

### Bài 5: Lease hết khi query chưa dừng

A có lease token 41; lease hết sau khi A mất mạng với lock service. Query A vẫn chạy trên warehouse. B nhận token 42. Hệ thống chỉ ghi token vào log, không kiểm tra token tại đường ghi hoặc publish.

Token 42 có tự ngăn A commit không? Cần thiết kế những gì để bảo đảm writer cũ không tiếp tục gây tác động trái quyền?

### Bài 6: Candidate và CAS

Generation phục vụ ban đầu là 8, nguồn S51. A và B cùng chuẩn bị trên generation 8; A có S52, B có S51. A publish thành generation 9. B thất bại CAS do expected generation 8.

Có nên để B đổi expected generation thành 9 rồi thử lại nguyên candidate không? Hãy tách vai trò của CAS với vai trò của kiểm tra độ mới nguồn.

### Bài 7: Hàng đợi

Một resource chỉ cho một writer. Mỗi yêu cầu giữ vùng bảo vệ 20 phút; yêu cầu tới tại các mốc 0, 15, 30 và 45 phút. Không có overhead hay lỗi.

Tính thời điểm bắt đầu và thời gian đợi của bốn yêu cầu. Giảm số thread có chắc sửa được tình trạng hàng đợi tăng không? Khi nào gộp các yêu cầu có thể phù hợp, khi nào có thể làm mất một cửa sổ dữ liệu?

### Bài 8: Kiểm tra xong sai phiên bản

A ghi fact từ S52 rồi nhả khóa. B thay fact bằng S51. A tiếp tục chạy test unique/not null và đều pass, sau đó công bố mart với nhãn S52.

Các test đã chứng minh điều gì? Còn thiếu liên kết nào giữa dữ liệu được kiểm tra và dữ liệu được công bố? Hãy nêu hai hướng thiết kế khắc phục.

## 19. Gợi ý tự đối chiếu

### Đáp án 1

Nhận định sai. Một thread giới hạn concurrency bên trong mỗi invocation, không giới hạn số invocation cùng chạy. Cần admission control/khóa hoặc cơ chế công bố có protocol đúng theo tài nguyên thực tế, cùng quyền phía nền tảng và kiểm soát mọi writer liên quan.

Model ở namespace độc lập không nhất thiết cần chung mutex toàn hệ thống. Cần kiểm tra tài nguyên phụ và công suất, rồi cho phép concurrency nếu các invariant phù hợp đã được xác định. Khóa quá rộng có thể làm chậm công việc vốn độc lập.

### Đáp án 2

Kịch bản thay toàn bộ cuối cùng phản ánh S51: 2 dòng, O901=100 và O902=60, tổng 160. Nó thiếu O903 và giữ version/net cũ của O901 so với S52.

Kịch bản upsert cũ giữ O903=40 nhưng đưa O901 về 100, O902 vẫn 60: 3 dòng và tổng 200. Đây là trạng thái trộn, chưa đúng tổng 230 và O901 version 2/net 130 cần có. Hai kịch bản không cộng dồn.

### Đáp án 3

Mutex vẫn có thể hoạt động đúng: mỗi thời điểm chỉ một job trong vùng được bảo vệ. Lỗi là policy cho phép nguồn cũ thay dữ liệu mới sau khi A hoàn tất.

Cần kiểm tra candidate thuộc revision/release được chấp nhận và nguồn của candidate không vi phạm thứ tự/độ mới so với trạng thái phục vụ. Nếu có rollback có chủ đích, cần một đường quyết định riêng; không coi một job cũ chạy muộn là rollback được ngầm cho phép.

### Đáp án 4

Không. Ba chuỗi key độc lập không tự tạo quan hệ cha/con. Một protocol có thể yêu cầu writer partition lấy shared gate của relation rồi exclusive key partition, còn full refresh lấy exclusive gate của relation. Cần cùng thứ tự và tất cả writer tuân thủ.

Nếu chỉ có mutex đơn, dùng chung một mutex relation cho cả backfill ngày và full refresh là phương án thô nhưng rõ. Chỉ nới concurrency khi có một cơ chế và phạm vi vật lý đã được kiểm chứng.

### Đáp án 5

Không. Token trong log chỉ là thông tin. Cần nơi nhận ghi/publish thực thi điều kiện fencing hoặc một cơ chế điều phối thật sự ngăn writer cũ tiếp tục gây tác động. Wrapper phải dừng gửi việc khi mất quyền và hủy/đối chiếu query đang chạy.

Nếu chỉ fence publish, các writer không nên được tự do sửa cùng bảng mutable trước publish; có thể cần candidate riêng hoặc fencing ở đường ghi. Cần xử lý remote query chưa xác minh đã kết thúc, thay vì coi lease hết là bằng chứng query đã chết.

### Đáp án 6

Không tự đổi rồi thử lại. B phải đọc generation hiện tại và đánh giá lại candidate theo policy. Vì S52 đã được chấp nhận, S51 bị từ chối theo yêu cầu fixture.

CAS phát hiện trạng thái thay đổi so với kỳ vọng; policy nguồn xác định thay thế có hợp lệ hay không. B đọc generation 9 ngay từ đầu cũng không làm S51 trở thành một candidate mới hơn. Token/generation của control plane không thay cho phiên bản dữ liệu nguồn.

### Đáp án 7

Các mốc bắt đầu là 0, 20, 40, 60; thời gian đợi là 0, 5, 10, 15 phút. Mỗi yêu cầu cần 20 phút trong khi lịch tạo yêu cầu mỗi 15 phút, nên backlog tăng theo các giả định đã cho.

Giảm thread không chắc sửa được và có thể làm thời gian giữ tăng. Cần đo nút thắt, tối ưu hoặc thay lịch/protocol phù hợp. Gộp có thể hợp lý khi snapshot mới đầy đủ và bao phủ yêu cầu cũ theo hợp đồng; nếu mỗi yêu cầu là một cửa sổ độc lập, bỏ nó có thể tạo thiếu lịch sử và phải có catch-up rõ ràng.

### Đáp án 8

Unique/not null chỉ xác nhận những điều kiện đó trên dữ liệu mà test thực sự đọc, có thể là S51 của B. Chúng không chứng minh đó là bản fact S52 của A hoặc mart phản ánh đúng snapshot gắn nhãn.

Có thể giữ vùng bảo vệ đủ lâu cho kiểm tra/công bố của nhóm dữ liệu, hoặc kiểm tra candidate phiên bản riêng có lineage tới S52 rồi publish có điều kiện. Trong cả hai hướng, cần bảo đảm consumer đọc bản đã được chấp nhận chứ không chỉ một tên relation có thể thay đổi giữa các bước.

## 20. Áp dụng một hợp đồng chạy đồng thời rõ ràng

Với mỗi nhóm đầu ra, hãy ghi ai được phép ghi, resource nào được bảo vệ, quyền sở hữu được cấp và thu hồi ra sao, dữ liệu nguồn/revision nào được chấp nhận và bằng chứng nào cho phép công bố. Sau đó chọn mức song song phù hợp với những điều kiện đó.

Một hệ thống vận hành được cần giải thích được vì sao một job được chạy, vì sao nó phải chờ, vì sao candidate bị từ chối và trạng thái dữ liệu nào đang phục vụ. Khi các câu trả lời gắn với tài nguyên thực tế, phiên bản dữ liệu và protocol có hiệu lực, concurrency trở thành một năng lực có thể kiểm soát thay vì chỉ là số thread được tăng thêm.