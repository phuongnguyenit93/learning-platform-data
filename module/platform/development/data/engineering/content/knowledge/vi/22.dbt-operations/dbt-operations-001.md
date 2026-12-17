# Tách môi trường phát triển, kiểm thử và sản xuất

Một dự án dbt có thể dùng cùng mã SQL để tạo bảng cho cá nhân phát triển, kiểm tra một thay đổi và cập nhật dữ liệu phục vụ người dùng. Nếu ba hoạt động đó dùng chung tài khoản, vùng ghi hoặc đầu vào mà không có ranh giới rõ ràng, một lệnh thử nghiệm có thể thay đổi dữ liệu sản xuất; ngược lại, một lần kiểm thử có thể báo thành công dù chưa hề kiểm tra cấu hình sẽ được triển khai.

Tách môi trường là thiết kế các ranh giới về kết nối, quyền, dữ liệu, nơi ghi kết quả và cách phát hành. Tên target như `dev`, `qa` hay `prod` giúp chọn cấu hình, nhưng tên đó không tự tạo ra các ranh giới này.

Bài học thuộc chương **Vận hành dbt** của module **DATA_ENGINEERING**. Nội dung gắn với việc vận hành luồng biến đổi trong kho dữ liệu và lakehouse, quản lý chất lượng, điều phối và nguồn gốc thay đổi. Khi dbt chạy trên một nền tảng có Spark hoặc cùng các tác vụ DataOps khác, việc tách môi trường còn phải thống nhất với catalog, storage, compute và tài khoản mà những tác vụ đó sử dụng.

Sau bài học, người học có thể:

- Xác định tài nguyên và quyền cần tách giữa phát triển, kiểm thử và sản xuất.
- Cấu hình profile/target, nguồn và schema mà không đặt credential vào mã nguồn.
- Dự đoán tên relation với quy tắc schema mặc định của dbt.
- Thiết kế kiểm thử có đầu vào rõ ràng và quy trình phát hành cùng một revision mã nguồn.
- Nhận diện các trường hợp target khác tên nhưng vẫn chạm cùng dữ liệu hoặc cùng vùng ghi.

> Các cấu hình, câu SQL, macro, lệnh và số liệu trong bài là ví dụ học tập, chưa được thực thi. Ví dụ cú pháp profile sử dụng cách cấu hình quen thuộc của dbt Core 1.x với adapter PostgreSQL; không phải hướng dẫn nâng cấp hay tuyên bố về phiên bản mới nhất. Khi dùng dbt platform, dbt engine khác hoặc adapter cho Spark/Databricks, Snowflake, BigQuery, cần đối chiếu đúng tài liệu và trường kết nối của môi trường đó.

## 1. Môi trường gồm nhiều ranh giới

Một môi trường không chỉ là một bản sao thư mục Git. Nó có ít nhất các thành phần sau:

| Thành phần | Câu hỏi phải trả lời | Ví dụ rủi ro khi bỏ sót |
|---|---|---|
| Mã và dependency | Revision, package và macro nào đang chạy? | QA kiểm tra mã cũ nhưng job sản xuất chạy mã mới |
| Danh tính kết nối | Principal hoặc service account nào thực thi? | Máy phát triển giữ credential có quyền sửa production |
| Phạm vi đọc | Đọc nguồn nào, có dữ liệu nhạy cảm không? | Dev ghi riêng nhưng vẫn sao chép dữ liệu cá nhân sang vùng không phù hợp |
| Phạm vi ghi | Tạo, sửa, drop relation ở đâu? | Hai developer cùng ghi `finance.fct_orders` |
| Compute và storage | Tác vụ dùng cụm, warehouse, bucket hoặc location nào? | Thử full refresh làm cạn tài nguyên của job phục vụ báo cáo |
| Tham số chạy | Target, selector, biến, cờ, timezone và lịch nào? | Kiểm thử chỉ chạy một phần nhưng báo đã kiểm tra cả dự án |
| Công bố và tiêu thụ | Khi nào dữ liệu được xem là sẵn sàng, ai đọc? | Dashboard đọc bảng vừa xây trước khi test hoàn tất |
| Bằng chứng vận hành | Artifact, log và kết quả thuộc lần chạy nào? | Kết quả CI bị nhầm là kết quả sản xuất |

Không phải hệ thống nào cũng cần ba account đám mây riêng. Một hệ thống nhỏ có thể dùng chung một account nhưng tách database/schema và quyền đủ chặt. Hệ thống có yêu cầu cao hơn có thể tách cả account, project, mạng, compute và kho lưu. Mức tách phù hợp phụ thuộc độ nhạy dữ liệu, phạm vi lỗi chấp nhận được, đặc điểm adapter và cách tổ chức vận hành.

Dù chọn mức nào, cần chứng minh hai điều: thao tác thử nghiệm có phạm vi tác động hữu hạn, và kiểm thử vẫn đại diện đủ cho thay đổi chuẩn bị phát hành. Chỉ tăng số môi trường không bảo đảm đạt hai mục tiêu này.

## 2. Vai trò của dev, kiểm thử và production

### 2.1 Phát triển: phản hồi nhanh và không đụng nhau

Môi trường dev phục vụ viết SQL, thay đổi model, khám phá dữ liệu và sửa lỗi. Người phát triển cần vùng ghi riêng để có thể thay đổi cấu trúc mà không làm mất công việc của người khác.

Tách theo cá nhân hoặc nhánh giúp tránh ghi đè, nhưng có vòng đời: tài nguyên không dùng nữa phải được dọn theo quy trình có kiểm tra phạm vi. Một schema có tiền tố tên cá nhân không phải vùng an toàn nếu tài khoản đó còn được phép ghi sang schema production.

Dữ liệu dev có thể là fixture, dữ liệu đã che thông tin nhạy cảm hoặc một tập con được cho phép. Nếu dùng tập con, cần hiểu những trường hợp nào bị mất: khóa tham chiếu, trạng thái hiếm, đơn hàng đến muộn, lịch sử đủ dài cho incremental, hoặc biên thời gian. “Chạy nhanh” là một thuộc tính vận hành; nó chưa chứng minh kết quả đủ đại diện.

### 2.2 Kiểm thử: bằng chứng cho một thay đổi xác định

Môi trường kiểm thử cần trả lời một câu hỏi cụ thể, chẳng hạn “revision R31 có tạo đúng mart từ fixture F31 không?” hoặc “thay đổi này có tương thích schema nguồn hiện tại không?”. Câu hỏi quyết định dữ liệu đầu vào, phạm vi chạy và tiêu chí đạt.

Có thể có nhiều hình thức kiểm thử:

- CI theo pull request, tạo vùng ghi riêng và ngắn hạn.
- QA dùng fixture cố định để kiểm tra kỳ vọng có thể tính trước.
- Staging dùng dữ liệu và cấu hình gần production để phát hiện vấn đề tích hợp, hiệu năng hoặc quyền.

Ba hình thức có thể dùng chung hoặc tách tài nguyên tùy hệ thống. Không nên gọi mọi kết quả ở môi trường `qa` là bằng chứng tương đương nhau: fixture nhỏ và dữ liệu gần production trả lời những câu hỏi khác nhau.

### 2.3 Sản xuất: ổn định và có trách nhiệm vận hành

Production tạo dữ liệu phục vụ người dùng hoặc hệ thống downstream theo một lịch và tiêu chí chất lượng đã thống nhất. Nơi này cần một danh tính triển khai được quản lý, một đường phát hành rõ ràng và khả năng truy vết revision, cấu hình cùng lần chạy.

Credential production không nên trở thành credential mặc định trên mọi máy cá nhân. Tác vụ sản xuất cần quyền cần thiết để xây dựng dữ liệu, nhưng không tự động cần quyền quản trị toàn account hoặc toàn database. Các thao tác có phạm vi rộng như full refresh, thay đổi quyền hay dọn schema cần đi qua đường vận hành tương ứng với tác động thực tế.

Một mô hình quan hệ đơn giản:

```mermaid
flowchart LR
    G["Mã nguồn và dependency được quản lý"] --> D["Dev: vùng ghi cá nhân"]
    G --> Q["CI/QA: vùng ghi theo lần kiểm thử"]
    G --> P["Production: job triển khai"]
    F["Fixture / dữ liệu được phép"] --> D
    F --> Q
    S["Nguồn sản xuất"] --> P
    Q --> E["Bằng chứng kiểm thử của revision"]
    E --> R["Quyết định phát hành"]
    R --> P
    P --> C["Dữ liệu đã được công bố cho bên tiêu thụ"]
```

Mũi tên từ kiểm thử đến quyết định phát hành thể hiện luồng bằng chứng. Nó không yêu cầu chép bảng QA sang production, và cũng không tự tạo cơ chế công bố nguyên tử.

## 3. Tình huống xuyên suốt: dự án `orders_platform`

Ví dụ học tập dùng dự án `orders_platform` để tạo staging, fact và mart đơn hàng. Revision cần phát hành có mã **R31**. Fixture kiểm thử có mã **F31**. Các tên này là định danh học tập, không phải giá trị sinh tự động của dbt.

Ba môi trường PostgreSQL được giả định như sau:

| Thuộc tính | Dev của Lan | QA theo lần thử | Production |
|---|---|---|---|
| Target name | `dev` | `qa` | `prod` |
| Database kết nối | `dbt_dev` | `dbt_qa` | `dbt_prod` |
| Target schema | `dev_lan` | `qa_pr42_a2` | `analytics` |
| Principal thực thi | `dbt_dev_lan` | `dbt_ci_pr42_a2` | `dbt_prod_job` |
| Schema nguồn cục bộ | `raw_masked` | `raw_fixture` | `raw_erp` |
| Vùng ghi được cấp | Các schema đã cấp cho Lan | Các schema đã cấp cho attempt này | Các schema triển khai đã cấp |
| Dữ liệu dùng trong bài | Một tập con F31 được nêu bên dưới | Toàn bộ F31 | Không có số liệu production được cung cấp |

Nguồn nằm trong chính database mà từng profile kết nối. Bài không giả định PostgreSQL có thể đọc một database khác bằng tên ba phần như một số nền tảng khác. Nếu cần sao chép, liên kết hay truy vấn liên database, phải có cơ chế nền tảng phù hợp và kiểm soát quyền riêng; không tự coi đó là chức năng do `source()` cung cấp.

Hai nhóm schema được cấu hình trong dự án:

- Staging có custom schema `staging`.
- Fact và mart có custom schema `finance`.

Bài dùng quy tắc sinh schema mặc định và không giả định đã có macro override. Các phần sau sẽ tính tên relation từ quy tắc này thay vì nhìn tên target rồi đoán.

### 3.1 Dữ kiện F31

Fixture là một snapshot đầy đủ cho chính bài tập này, mỗi dòng một đơn hàng. `order_date` là kiểu date, đã theo quy ước ngày UTC của dữ liệu học tập. `net_amount` dùng đơn vị **training_amount_unit**, không phải một đồng tiền thực.

| `order_id` | `order_date` | `status` | `net_amount` |
|---|---|---|---:|
| O701 | 2026-06-01 | COMPLETED | 100 |
| O702 | 2026-06-01 | CANCELLED | 80 |
| O703 | 2026-06-02 | COMPLETED | 60 |
| O704 | 2026-06-02 | OPEN | 40 |

Model fact của ví dụ giữ cả bốn đơn hàng hiện có và có hạt một dòng mỗi `order_id` trong F31. Mart chỉ giữ COMPLETED, nhóm theo `order_date`, tính số đơn và tổng net amount. Fixture không có sự kiện thanh toán, thuế, hoàn tiền hoặc dữ liệu hạch toán; tên tổng tiền không được tự đổi thành doanh thu kế toán.

Dev trong bài chỉ dùng hai dòng O701 và O704 của F31. Đây là một tập con học tập, không phải lời khuyên đưa LIMIT tùy ý vào SQL sản xuất. QA dùng đầy đủ bốn dòng. Production có dữ liệu riêng chưa được cung cấp, nên không có kỳ vọng tổng tiền cụ thể cho production trong bài.

### 3.2 Kỳ vọng có thể tính trước

Với QA và F31 đầy đủ:

- Fact có 4 dòng, tổng net amount 280.
- Có 2 đơn COMPLETED, tổng net amount 160.
- Mart có hai dòng: ngày 2026-06-01 có 1 đơn và net amount 100; ngày 2026-06-02 có 1 đơn và net amount 60.

Với dev và tập O701, O704:

- Fact có 2 dòng, tổng net amount 140.
- Mart chỉ có ngày 2026-06-01, 1 đơn COMPLETED và net amount 100.
- Không có dòng mart cho ngày 2026-06-02 theo chính sách nhóm hiện tại, vì ngày đó không có COMPLETED trong tập dev.

Sự khác nhau này đến từ tập đầu vào đã công bố. Nó không tự chứng minh logic SQL khác nhau. Nếu QA và dev cùng dùng F31 đầy đủ, cùng mã và cùng cấu hình nghiệp vụ mà vẫn cho mart khác nhau, đó mới là tín hiệu cần điều tra thêm.

## 4. Target chọn cấu hình, quyền thực thi tạo ranh giới

Trong cách dùng dbt Core qua CLI, `dbt_project.yml` trỏ đến tên profile, profile chứa các output/target và một target mặc định. Cờ `--target` chọn một output khác trong profile. Tài liệu [About profiles.yml](https://docs.getdbt.com/docs/local/profiles.yml) và [About target variables](https://docs.getdbt.com/reference/dbt-jinja-functions/target) mô tả vai trò này.

Ví dụ đoạn dự án:

```yaml
# dbt_project.yml — đoạn minh họa trong một dự án giả định
name: orders_platform
version: '1.0.0'
config-version: 2
profile: orders_platform_pg

models:
  orders_platform:
    staging:
      +schema: staging
      +materialized: view
    marts:
      +schema: finance
      +materialized: table
```

Cấu hình trên giả định các model tương ứng nằm trong `models/staging/` và `models/marts/`. Custom schema là thuộc tính của nhóm model; nó chưa cho biết schema cuối cùng nếu chưa biết target schema và quy tắc sinh tên.

Một profile cá nhân chỉ chứa output dev:

```yaml
# profiles.yml — ví dụ cho máy phát triển, không chứa credential thật
orders_platform_pg:
  target: dev
  outputs:
    dev:
      type: postgres
      host: "{{ env_var('DBT_DEV_HOST') }}"
      port: "{{ env_var('DBT_DEV_PORT', '5432') | int }}"
      user: "{{ env_var('DBT_DEV_USER') }}"
      password: "{{ env_var('DBT_ENV_SECRET_DEV_PASSWORD') }}"
      dbname: dbt_dev
      schema: dev_lan
      threads: 4
```

`orders_platform_pg` ở hai nơi phải khớp nhau. Profile này cố ý không định nghĩa output prod; profile của job QA và production được cấp trong runtime tương ứng, dùng cùng tên profile nhưng credential và output phù hợp. Không cần nhét mọi credential môi trường vào một profile cá nhân để chứng minh rằng dự án có ba môi trường.

Các giá trị môi trường trong ví dụ phải được cung cấp bởi shell hoặc hệ thống cấp cấu hình phù hợp với phiên bản đang chạy. Đừng giả định một phiên bản dbt bất kỳ sẽ tự đọc tệp `.env`. Đường dẫn profile được job chọn một cách rõ ràng, ví dụ qua `--profiles-dir`, cần được ghi nhận cùng lệnh vận hành.

Đổi dòng `target: dev` thành `target: prod` chưa tạo ra quyền production nếu output prod không tồn tại hoặc principal không có quyền tại database đó. Ngược lại, một output tên dev nhưng trỏ database production với credential mạnh vẫn có thể chạm production. Ranh giới cuối cùng nằm ở kết nối thực tế và quyền phía nền tảng, cùng các thao tác mà mã dự án thực hiện.
## 5. Tính tên schema và relation trước khi chạy

### 5.1 Quy tắc mặc định

Khi chưa override macro sinh schema, logic mặc định của dbt có dạng:

```text
không có custom schema -> target.schema
có custom schema       -> target.schema + "_" + custom_schema
```

Quy tắc này giữ phần namespace của target khi tổ chức model vào các schema nghiệp vụ. Tài liệu [Custom schemas](https://docs.getdbt.com/docs/build/custom-schemas) giải thích lý do giữ target schema để tránh các developer ghi đè lẫn nhau.

Với dữ kiện bài, schema cuối cùng là:

| Target | `target.schema` | Custom schema | Schema cuối cùng |
|---|---|---|---|
| Dev Lan | `dev_lan` | `staging` | `dev_lan_staging` |
| Dev Lan | `dev_lan` | `finance` | `dev_lan_finance` |
| QA attempt 2 | `qa_pr42_a2` | `staging` | `qa_pr42_a2_staging` |
| QA attempt 2 | `qa_pr42_a2` | `finance` | `qa_pr42_a2_finance` |
| Production | `analytics` | `staging` | `analytics_staging` |
| Production | `analytics` | `finance` | `analytics_finance` |

Giả sử không đặt alias khác, tên relation của fact là:

```text
dev:   database dbt_dev,  schema dev_lan_finance,  relation fct_orders
qa:    database dbt_qa,   schema qa_pr42_a2_finance, relation fct_orders
prod:  database dbt_prod, schema analytics_finance, relation fct_orders
```

Các dòng trên là cách mô tả địa chỉ logic. Với PostgreSQL trong bài, kết nối đã chọn một database; SQL tham chiếu relation trong database đó theo schema và tên đối tượng. Không chuyển máy móc mọi địa chỉ logic thành tên SQL ba phần cho tất cả adapter.

### 5.2 Vì sao `+schema: finance` không đồng nghĩa ghi vào `finance`

Nếu chỉ đọc cấu hình dự án, người vận hành dễ tưởng model sẽ vào `finance.fct_orders`. Với quy tắc mặc định, dev ghi vào `dev_lan_finance.fct_orders`, production ghi vào `analytics_finance.fct_orders`.

Sai khác tưởng nhỏ này có thể dẫn đến cấp quyền sai, consumer trỏ sai hoặc tác vụ dọn nhầm. Thiết kế cần ghi rõ cả target schema và schema sinh ra, đặc biệt khi custom schema được cấu hình ở nhiều nhóm model, trong package hoặc trong từng model.

Một nhóm có thể chủ động dùng quy tắc production chỉ giữ schema nghiệp vụ, còn dev giữ tiền tố cá nhân. Đó là một thay đổi thiết kế, cần xem toàn bộ nhóm target, test, package và quyền. Không nên sửa macro chỉ để tên production ngắn hơn rồi vô tình làm mọi dev cùng ghi `finance`.

Bài giữ quy tắc mặc định để các phép tính nhất quán. Nếu dự án thực tế đã override `generate_schema_name`, phải đọc và đánh giá override trong phạm vi được giao của dự án đó; không áp kết quả bảng trên như một sự thật độc lập với macro.

### 5.3 Tên khác nhau có thể vẫn trùng sau chuẩn hóa

Một nền tảng có thể giới hạn độ dài identifier, chuyển hoa/thường hoặc có quy tắc ký tự riêng. Hai tên nhánh khác nhau có thể bị rút gọn thành cùng một schema. Vì vậy tên schema dùng cho CI nên được tạo bởi một bộ sinh có giới hạn rõ: ký tự cho phép, độ dài tối đa, định danh job hoặc attempt và cách tránh trùng.

Không ghép nguyên văn tên nhánh người dùng vào SQL DDL. Một tên nhánh có dấu gạch, dấu cách hoặc ký tự đặc biệt không tự trở thành identifier an toàn. Việc escape identifier và cấp quyền vẫn do công cụ provision cùng adapter xử lý.

Trong ví dụ, `qa_pr42_a2` là tên đã được chọn trước theo quy ước của bài. Nếu PR 42 có hai attempt chạy đồng thời, attempt sau phải có namespace hoặc cơ chế khóa phù hợp; dùng lại cùng `qa_pr42` có thể khiến hai build tác động vào nhau.

### 5.4 Namespace không chỉ là schema của model

Ngoài model, còn cần xét:

- Seed: nạp dữ liệu vào relation nào, có cùng phạm vi ghi được cấp không?
- Snapshot: giữ lịch sử ở đâu, có bị nhiều môi trường cùng cập nhật không?
- Bảng failure do data test lưu: schema và quyền có nằm ngoài vùng dự kiến không?
- Hook, macro vận hành và custom materialization: có câu SQL hoặc API ghi trực tiếp ra ngoài namespace không?
- Grant và ownership: ai sở hữu đối tượng mới, quyền nào được cấp sau khi tạo?
- Artifact, log và cache: hai task có dùng cùng thư mục cục bộ không?

Một profile có schema dev không ngăn một hook chứa tên schema production cố định. `ref()` giải quyết tham chiếu model, không kiểm soát mọi câu SQL hoặc tác dụng phụ trong dự án. Quyền phía nền tảng là lớp giới hạn bắt buộc ngay cả khi quy tắc đặt tên đã hợp lý.

## 6. Thiết kế quyền theo phạm vi thao tác

### 6.1 Tách danh tính thay vì chia sẻ một tài khoản mạnh

Trong ví dụ, ba principal khác nhau có trách nhiệm khác nhau:

| Principal | Được đọc | Được ghi | Ngoài phạm vi |
|---|---|---|---|
| `dbt_dev_lan` | Nguồn được phép trong `dbt_dev.raw_masked` | Các schema dev của Lan đã cấp | Không có quyền ghi vào database production |
| `dbt_ci_pr42_a2` | Fixture được cấp trong `dbt_qa.raw_fixture` | Hai schema QA của attempt 2 và tài nguyên đã duyệt | Không ghi đè attempt khác hoặc production |
| `dbt_prod_job` | Nguồn sản xuất đã cấp trong `dbt_prod.raw_erp` | Các schema triển khai production đã cấp | Không mặc nhiên quản trị toàn hệ thống |
| Consumer báo cáo | Các relation đã công bố | Không cần quyền tạo/sửa model | Không đọc fixture hoặc vùng phát triển theo mặc định |

Bảng diễn đạt mục tiêu quyền, không phải câu lệnh GRANT đầy đủ cho PostgreSQL. Quyền tạo/drop/alter, quyền đối với schema, ownership, role membership và default privileges phải được thiết kế cho materialization thực tế. Nếu dbt cần thay thế bảng do một principal khác sở hữu, chỉ cấp quyền đọc/ghi dữ liệu có thể chưa đủ.

Một pattern dễ quản lý là bộ phận provision tạo trước namespace và gán ownership/phạm vi cần thiết, rồi job dbt chỉ thao tác trong namespace đó. Một pattern khác cho phép service principal tạo schema trong phạm vi được kiểm soát. Chọn pattern nào cũng cần tránh dùng role quản trị chung làm lối tắt cho mọi môi trường.

### 6.2 Cấp đọc và cấp ghi là hai quyết định khác nhau

Cho phép dev đọc một bản dữ liệu production đã che thông tin nhạy cảm không đồng nghĩa cho phép dev cập nhật production. Ngược lại, cấm ghi production không đủ để bảo vệ dữ liệu nếu dev có thể đọc toàn bộ dữ liệu nhạy cảm rồi ghi sang một vùng ít kiểm soát hơn.

Cần ghi rõ phạm vi đọc được cho phép, dạng masking/tokenization, mục đích sử dụng và nơi dữ liệu sao chép được lưu. Việc thay host hoặc đổi tên schema không tự ẩn dữ liệu cá nhân. Nếu cần bảo toàn quan hệ khóa sau masking, cùng một khóa logic phải được xử lý nhất quán theo thiết kế dữ liệu kiểm thử.

Không thể kết luận “đã tách môi trường an toàn” chỉ từ một ảnh chụp profile. Cần xem principal thực tế, role kế thừa, quyền sở hữu đối tượng, network và các credential khác mà task có thể sử dụng.

### 6.3 Đường triển khai production phải có chủ thể rõ

Job production nên lấy credential từ runtime được quản lý cho job. Nhân sự xem log hoặc sửa SQL không tự động cần biết giá trị bí mật. Danh tính dịch vụ, quyền trigger job và quyền thay cấu hình triển khai là các mặt cần được phân công rõ.

Nếu một thay đổi cấu hình có thể đổi đích từ dev sang production, việc bảo vệ tệp và biến cấu hình triển khai quan trọng tương tự bảo vệ mã model. Một macro kiểm tra target giúp phát hiện nhầm lẫn, nhưng người có thể sửa macro và vẫn dùng credential mạnh có thể vượt qua macro đó; nền tảng vẫn cần hạn chế quyền.

## 7. Chọn nguồn theo môi trường mà giữ nguyên logic model

### 7.1 Dùng tên nguồn logic ổn định

Trong dự án giả định, tên nguồn logic là `erp.orders`; schema vật lý do runtime cung cấp:

```yaml
# models/sources.yml — đoạn minh họa
version: 2

sources:
  - name: erp
    schema: "{{ env_var('DBT_RAW_SCHEMA') }}"
    tables:
      - name: orders
        description: >-
          Snapshot đơn hàng mà môi trường hiện tại được phép đọc.
          Với QA F31, mỗi dòng là một order_id và net_amount dùng
          training_amount_unit.
```

Không đặt fallback của `DBT_RAW_SCHEMA` là `raw_erp`. Nếu thiếu giá trị, một lỗi cấu hình dễ nhận biết thường tốt hơn việc môi trường thử nghiệm âm thầm đọc nguồn production. Những giá trị schema trong bảng môi trường được orchestrator hoặc shell cấp trước invocation.

Không khai báo trường database ở ví dụ này: nguồn PostgreSQL được giả định nằm trong database của kết nối hiện tại. Với adapter có catalog/database/project riêng, cần khai báo đúng các cấp tên và quyền của nền tảng. Một environment variable chỉ cung cấp giá trị; nó không xác nhận giá trị đó nằm trong danh sách cho phép.

### 7.2 Model dùng `source()` và `ref()`

Staging giả định nguồn đã có kiểu dữ liệu tương thích như F31:

```sql
-- models/staging/stg_orders.sql
select
    order_id,
    order_date,
    status,
    net_amount
from {{ source('erp', 'orders') }}
```

Fact:

```sql
-- models/marts/fct_orders.sql
select
    order_id,
    order_date,
    status,
    net_amount
from {{ ref('stg_orders') }}
```

Mart:

```sql
-- models/marts/mart_daily_completed_orders.sql
select
    order_date,
    count(*) as completed_order_count,
    sum(net_amount) as completed_net_amount
from {{ ref('fct_orders') }}
where status = 'COMPLETED'
group by order_date
```

Mã mart giống nhau ở cả ba môi trường. Sự khác nhau nằm ở cấu hình kết nối, schema, nguồn được cấp và dữ liệu thực tế. `ref()` cho phép dbt giải quyết quan hệ tới model tương ứng với ngữ cảnh chạy; tài liệu [About ref function](https://docs.getdbt.com/reference/dbt-jinja-functions/ref) mô tả cơ chế tham chiếu này.

Nếu thay `ref('fct_orders')` bằng tên cố định như `analytics_finance.fct_orders`, mart QA có thể đọc fact production khi quyền và cách kết nối cho phép. Mart được ghi vào schema QA vẫn có thể chứa dữ liệu từ sai đầu vào. Cần kiểm tra cả đường đọc và đường ghi.

### 7.3 Chọn dữ liệu dev ở lớp cấp dữ liệu

Dev trong F31 dùng O701 và O704. Cách rõ ràng trong bài là cấp một nguồn `raw_masked.orders` chứa đúng hai dòng đó. Không cần thêm nhánh SQL “nếu target.name là dev thì LIMIT 2” vào model nghiệp vụ.

LIMIT không có quy tắc sắp xếp không tạo một tập con ổn định. Ngay cả LIMIT có thứ tự cũng có thể làm mất quan hệ tham chiếu hoặc trường hợp biên. Nếu cần giảm dữ liệu, hãy thiết kế một cohort, khoảng thời gian hoặc snapshot có định nghĩa, và chọn cách giữ các bảng phụ thuộc phù hợp.

QA fixture nhỏ giúp kiểm tra công thức; một bài kiểm thử hiệu năng hoặc incremental cần dữ liệu khác có độ lớn và lịch sử phù hợp. Không dùng thành công trên bốn dòng để kết luận job production đủ nhanh hoặc xử lý đúng tất cả tình huống đến muộn.

## 8. Quản lý biến và bí mật

### 8.1 Chia cấu hình theo ý nghĩa

| Nhóm cấu hình | Ví dụ | Nơi quản lý phù hợp |
|---|---|---|
| Thông tin kết nối không bí mật | Tên database, target schema, số thread | Cấu hình runtime có kiểm soát và lịch sử thay đổi |
| Bí mật xác thực | Password, token, private key | Secret manager hoặc cơ chế credential của nền tảng |
| Tham số nghiệp vụ | Ngày chốt, quy tắc miền dữ liệu | Hợp đồng tham số được kiểm soát và ghi nhận cùng lần chạy |
| Cấu hình kiểm thử | Mã fixture, tập tài nguyên cần kiểm tra | Kế hoạch kiểm thử cho đúng revision |
| Metadata vận hành | Release ID, job ID, environment | Log/artifact hoặc envelope do hệ thống điều phối quản lý |

Environment variable không mặc nhiên là secret và secret cũng không nên đi vào mọi chỗ có thể render Jinja. Profile là nơi dùng thông tin xác thực; model và artifact cần được giữ khỏi các giá trị đó.

Trong ví dụ profile, `DBT_ENV_SECRET_DEV_PASSWORD` được dùng nguyên giá trị trong cấu hình credential. Theo [About env_var function](https://docs.getdbt.com/reference/dbt-jinja-functions/env_var), prefix secret có phạm vi sử dụng và cơ chế che log riêng; không dùng nó làm biến nghiệp vụ trong SQL. Biến môi trường thông thường là chuỗi, nên port trong ví dụ được chuyển sang số bằng `int`.

Không in toàn bộ environment, profile đã render hoặc connection string để chẩn đoán một lỗi kết nối. Có thể ghi tên target, database và principal không bí mật theo chính sách, rồi xác minh secret có được cấp đúng mà không lộ giá trị.

### 8.2 Biến không được có fallback nguy hiểm

Các giá trị dùng chọn đích đọc/ghi cần một mặc định có chủ đích hoặc bắt buộc khai báo. Một cấu hình như “không có DBT_RAW_SCHEMA thì dùng raw_erp” có thể biến lỗi cấp biến thành đọc nhầm dữ liệu. Tương tự, thiếu schema CI không nên tự rơi về schema production.

Với tham số nghiệp vụ, fallback cũng phải được giải thích. Nếu dev mặc định một ngày cũ còn production lấy ngày hiện tại, QA cần ghi rõ ngày đã kiểm tra. Không gắn một kỳ vọng fixture 160 vào mọi invocation mà không xác định fixture, bởi production không có tổng 160 đã biết trong bài.

### 8.3 Giới hạn của `target.name`

`target.name` hữu ích để chọn hành vi hoặc kiểm tra cấu hình. Nhưng nó là nhãn do profile chọn, không phải bằng chứng đáng tin cậy về loại tài khoản hoặc mức quyền. Một output tên `qa` vẫn có thể trỏ `dbt_prod`; một output tên `prod` có thể trỏ sandbox.

Nên có ánh xạ triển khai được quản lý giữa target, database/account, principal và vùng nguồn/đích được phép. Cổng kiểm tra có thể so cấu hình đã resolve với ánh xạ này trước bước ghi, đồng thời nền tảng vẫn từ chối các thao tác ngoài quyền được cấp.
## 9. Kiểm tra đích thực tế trước thao tác ghi

Một quy trình vận hành nên giải quyết lỗi cấu hình càng sớm càng tốt. Cần biết rõ bước nào chỉ đọc cấu hình, bước nào có thể kết nối warehouse và bước nào xây dựng dữ liệu.

### 9.1 Xác minh runtime được chọn

Trước invocation, job cần ghi nhận các giá trị không bí mật:

- Revision và dependency đã resolve.
- Tên profile, target và nơi lấy profile.
- Database/account/project hoặc catalog đang kết nối.
- Principal thực tế và namespace đích dự kiến.
- Nguồn đọc, phạm vi model/test và các tham số nghiệp vụ.
- Thư mục artifact, job ID và attempt.

Không chỉ lưu dòng lệnh mà bỏ qua biến runtime. Hai lần cùng lệnh `dbt build --target qa` có thể đi đến hai database khác nhau nếu profile được cấp khác nhau.

Với PostgreSQL, một truy vấn chẩn đoán đọc được để xác nhận ngữ cảnh kết nối là:

```sql
-- Chỉ minh họa, chưa thực thi
select
    current_database() as connected_database,
    current_user as effective_principal;
```

Truy vấn này cho thông tin về phiên kết nối, không tự chứng minh đầy đủ tập quyền. Một principal có thể là thành viên của role mạnh hơn hoặc có ownership ngoài dự kiến. Việc đánh giá quyền cần dựa trên mô hình role của nền tảng, không chỉ so tên người dùng.

### 9.2 Dùng `dbt debug` đúng kỳ vọng

Lệnh minh họa cho profile dev:

```sh
dbt debug --target dev --profiles-dir runtime/dev-profile
```

Thư mục `runtime/dev-profile` là vị trí giả định chứa profile được cấp, không phải tệp đã được tạo trong bài. Kết quả debug hỗ trợ kiểm tra cấu hình và kết nối theo [About dbt debug command](https://docs.getdbt.com/reference/commands/debug); nó không xác nhận mọi model sẽ ghi đúng namespace, mọi hook an toàn hay principal không có quyền vượt phạm vi.

Một lần kết nối thành công có thể vẫn thiếu quyền tạo bảng, thay thế view, truy cập sequence hoặc thay đổi ownership mà materialization cần. Ngược lại, kết nối thành công với tài khoản quá mạnh cũng không phải một cấu hình đạt mục tiêu tách môi trường.

### 9.3 Resolve cấu hình model và kiểm tra tham chiếu

Cần kiểm tra relation đã được dbt giải quyết từ cấu hình thực tế: database/catalog, schema, alias, materialization và các source phụ thuộc. Artifact manifest có thể hỗ trợ tự động hóa bước này sau khi project được phân tích, nhưng phải bảo đảm artifact đúng revision, target và invocation dùng cho kiểm tra.

Không nên tìm chuỗi `prod` trong SQL rồi coi đó là phép kiểm tra đầy đủ. Tên production có thể không chứa chuỗi đó; macro có thể sinh tên động; nguồn ngoài có thể được truy cập qua view hoặc connector. Danh sách đích cho phép cần dựa trên cấu hình và quyền thực tế.

`dbt parse` phục vụ đọc và phân tích dự án mà không cần kết nối warehouse trong quy trình thông thường; nó không thực thi model để kiểm tra dữ liệu. `dbt compile` có thể kết nối để lấy metadata và thực hiện truy vấn introspection, nên không được coi compile là một lần chạy hoàn toàn offline. Tài liệu [About dbt compile command](https://docs.getdbt.com/reference/commands/compile) phân biệt hai mục tiêu này. Các bước xử lý mã dự án không phải một security sandbox cho mã không tin cậy; credential runtime vẫn cần bị giới hạn và logic có tác dụng phụ phải được xem xét trong đường phát hành.

### 9.4 Phát hiện cấu hình không khớp bằng kiểm tra sớm

Một macro giả định chỉ cho ví dụ PostgreSQL có thể bắt một số nhầm lẫn rõ ràng:

```sql
-- macros/assert_training_target.sql — ví dụ, chưa thực thi
{% macro assert_training_target() %}
    {% set allowed = {
        'dev': {'database': 'dbt_dev', 'schema': 'dev_lan'},
        'qa': {'database': 'dbt_qa', 'schema': 'qa_pr42_a2'},
        'prod': {'database': 'dbt_prod', 'schema': 'analytics'}
    } %}

    {% if target.name not in allowed %}
        {{ exceptions.raise_compiler_error('Target ngoài cấu hình của ví dụ') }}
    {% endif %}

    {% set expected = allowed[target.name] %}
    {% if target.database != expected['database']
          or target.schema != expected['schema'] %}
        {{ exceptions.raise_compiler_error('Database/schema không khớp target') }}
    {% endif %}
{% endmacro %}
```

Để dùng trong dự án giả định, macro cần được gọi ở điểm kiểm tra phù hợp, chẳng hạn một on-run-start hook theo phiên bản đang dùng. Chỉ định nghĩa macro không làm nó tự chạy. Mapping trên cố định cho Lan và attempt 2; triển khai nhiều người dùng hoặc nhiều attempt cần một cơ chế cấu hình có quản lý thay vì sao chép nguyên bảng này.

Đây là lớp phát hiện lỗi cấu hình, không phải cơ chế phân quyền. Nó chưa kiểm tra principal thực tế, source schema, từng custom schema, hook khác, alias, storage location hoặc các lệnh SQL cố định. Nó cũng không thay thế kiểm tra trước khi kết nối hay ngăn người có quyền sửa cấu hình và macro cùng lúc.

## 10. Kiểm thử điều gì ở từng môi trường?

### 10.1 Một thay đổi cần nhiều loại bằng chứng

| Loại bằng chứng | Câu hỏi | Nơi thường thực hiện |
|---|---|---|
| Phân tích và biên dịch | Tham chiếu, cấu hình và SQL render có phù hợp không? | Dev và CI với quyền giới hạn |
| Kiểm thử logic trên fixture | Công thức có cho kết quả đã biết không? | QA/CI với dữ liệu kiểm soát |
| Data test trên đầu ra | Các điều kiện dữ liệu được khai báo có đạt không? | QA và production theo phạm vi chính sách |
| Tích hợp quyền và nguồn | Job thật có đọc/ghi đúng đối tượng và đủ quyền không? | Môi trường đại diện cho triển khai |
| Incremental và dữ liệu đến muộn | Lần chạy sau cập nhật lịch sử và khóa đúng không? | Kiểm thử nhiều bước có trạng thái |
| Hiệu năng và vận hành | Khối lượng, lịch và tài nguyên có đáp ứng không? | Môi trường có dữ liệu và compute đủ đại diện |
| Công bố cho consumer | Người đọc có thấy phiên bản đã được chấp nhận không? | Kiểm tra đường phát hành thực tế |

Một `dbt build` có thể kết hợp xây dựng tài nguyên và test thuộc phạm vi chọn, nhưng không tự làm tất cả các loại kiểm thử trong bảng. Những bước như cấp nguồn, xác nhận quyền, thử chuỗi incremental hoặc công bố cho consumer cần được thiết kế riêng.

### 10.2 Data test dùng được giữa các môi trường

Với F31, mỗi order_id phải không null và duy nhất trong fact. Một khai báo minh họa:

```yaml
# models/marts/orders.yml — đoạn minh họa
version: 2

models:
  - name: fct_orders
    columns:
      - name: order_id
        data_tests:
          - not_null
          - unique
  - name: mart_daily_completed_orders
    columns:
      - name: order_date
        data_tests:
          - not_null
          - unique
```

Các điều kiện này có thể là bất biến nghiệp vụ được kiểm tra ở nhiều môi trường nếu đúng hạt dữ liệu của hệ thống thực tế. Ví dụ bài giả định `order_id` là khóa đủ trong phạm vi nguồn duy nhất F31. Hệ thống có nhiều nguồn cần khóa kết hợp thích hợp; không áp `unique` cho riêng order_id nếu hợp đồng dữ liệu không bảo đảm điều đó.

Test not null và unique không kiểm tra đủ công thức tổng tiền. Một mart có mỗi ngày một dòng nhưng chọn sai trạng thái vẫn có thể pass cả hai test đó.

### 10.3 Kiểm thử kỳ vọng riêng của F31

Để đối chiếu mart QA với F31, có thể dùng một truy vấn phân tích trả về các dòng không khớp. Đoạn SQL sau dùng cú pháp PostgreSQL và Jinja tham chiếu model; nó chỉ là ví dụ cho QA F31 đã xác minh, chưa được gắn vào một test suite mặc định:

```sql
with expected as (
    select *
    from (
        values
            (date '2026-06-01', 1, 100::numeric),
            (date '2026-06-02', 1,  60::numeric)
    ) as e(order_date, completed_order_count, completed_net_amount)
),
actual as (
    select
        order_date,
        completed_order_count,
        completed_net_amount
    from {{ ref('mart_daily_completed_orders') }}
)
select
    e.order_date as expected_date,
    a.order_date as actual_date,
    e.completed_order_count as expected_count,
    a.completed_order_count as actual_count,
    e.completed_net_amount as expected_amount,
    a.completed_net_amount as actual_amount
from expected e
full outer join actual a on a.order_date = e.order_date
where e.order_date is null
   or a.order_date is null
   or a.completed_order_count is distinct from e.completed_order_count
   or a.completed_net_amount is distinct from e.completed_net_amount
```

Kỳ vọng là truy vấn không trả dòng khác biệt, đồng thời các test về hạt và null đã đạt. FULL OUTER JOIN giúp giữ cả ngày kỳ vọng bị thiếu lẫn ngày thừa trong actual. Việc kiểm tra duy nhất của order_date vẫn cần thiết: phép so sánh từng dòng không tự phát hiện mọi trường hợp bản ghi trùng nếu hai bản ghi có cùng giá trị mong đợi.

Nếu đưa truy vấn vào một singular test, cần đặt nó trong phạm vi kiểm thử F31 và bảo đảm chỉ chạy khi bộ dữ liệu F31 được cấp đúng. Một nhãn target `qa` không chứng minh fixture đang là F31. Không đưa kỳ vọng hai ngày và tổng 160 vào test production mặc định.

### 10.4 Không so tổng dev với QA khi tập dữ liệu khác

Dev có O701 và O704 nên mart có tổng 100. QA đủ F31 nên mart có tổng 160. Báo cáo “dev lệch QA 60 nên có lỗi” chưa xét khác biệt đầu vào.

Để so kết quả logic giữa môi trường, có thể cấp cùng fixture, khóa revision và tham số nghiệp vụ, rồi so theo hạt và chính sách null/decimal đã xác định. Nếu dữ liệu đầu vào khác nhau, dùng các bất biến hoặc phép đối chiếu có điều kiện phù hợp thay vì một tổng tuyệt đối chung.

Không cần ép mọi môi trường có cùng khối lượng dữ liệu. Cần biết mỗi kết quả kiểm thử bao phủ điều gì và điều gì vẫn chưa có bằng chứng.

## 11. Phát hành cùng một thay đổi qua các môi trường

### 11.1 Đơn vị phát hành phải định danh được

Với ví dụ, R31 là revision mã nguồn cần được kiểm tra và triển khai. Hồ sơ phát hành còn cần dependency, phiên bản dbt/adapter, cấu hình nghiệp vụ, phạm vi chạy và artifact của các bước liên quan. Chỉ ghi tên nhánh như `main` chưa đủ, vì nội dung nhánh có thể thay đổi giữa hai thời điểm.

Một quy trình có thể là:

1. Developer tạo thay đổi trên nhánh và kiểm tra trong vùng dev riêng.
2. CI lấy revision R31 cùng dependency đã cố định, provision namespace QA cho attempt.
3. QA cấp F31, xác minh kết nối/nguồn/đích rồi build phạm vi đã xác định và kiểm tra kỳ vọng.
4. Các kiểm tra tích hợp bổ sung chạy trên dữ liệu hoặc cấu hình đại diện nếu thay đổi cần đến chúng.
5. Hệ thống ghi nhận bằng chứng của R31 và quyết định phát hành theo chính sách dự án.
6. Job production lấy đúng R31 cùng bộ cấu hình production được quản lý, kiểm tra đích rồi thực thi.
7. Dữ liệu chỉ được công bố theo cơ chế đã thiết kế sau các kiểm tra production cần thiết.

Mỗi lần chạy có invocation và artifact riêng. “Cùng revision” không có nghĩa mọi artifact phải có cùng invocation, cũng không có nghĩa kết quả dữ liệu phải bằng nhau khi nguồn khác nhau.

### 11.2 Ví dụ lệnh cho bước QA

Một job QA giả định có profile output `qa`, namespace `qa_pr42_a2` và F31 đã cấp đúng. Lệnh minh họa:

```sh
dbt build --target qa --profiles-dir runtime/qa-profile --select "+mart_daily_completed_orders"
```

Cần kiểm tra cách chọn model upstream và data test của đúng phiên bản/chính sách lựa chọn đang dùng. Bài không coi một chuỗi selector là bằng chứng tự thân rằng tất cả test mong muốn đã chạy. Job cần lưu tập dự kiến và kiểm tra kết quả thực tế, gồm cả skipped hoặc test lỗi.

Production dùng profile của job production và target phù hợp, không dùng lại credential QA rồi sửa nhanh database bằng tay. Mọi biến làm thay đổi đích triển khai phải đi qua cấu hình được quản lý.

### 11.3 Đưa mã và cấu hình sang production, không mặc định chép bảng QA

F31 là dữ liệu học tập. Chép mart QA sang production sẽ đưa số 100 và 60 của fixture vào vùng consumer thật, không biến fixture thành dữ liệu sản xuất.

Thông thường bước được phát hành là revision và cấu hình đã được chấp nhận; production chạy với nguồn và quyền production. Một số kiến trúc dùng clone, promote relation hoặc chuyển con trỏ dữ liệu sau kiểm thử. Những cách đó cần thiết kế riêng về nguồn dữ liệu, quyền, tính nguyên tử và snapshot; không được coi mọi thao tác “promote” đều có cùng ý nghĩa.

Không sửa model trực tiếp trên máy chạy production để chữa cháy mà không đưa thay đổi trở lại đường mã nguồn. Nếu có quy trình ứng cứu cho hotfix, vẫn cần lưu đúng revision và ngữ cảnh để các lần triển khai sau không quay về một trạng thái không biết.

### 11.4 Phát hành mã không tự bảo đảm rollback dữ liệu

Nếu R31 đã ghi một phần dữ liệu rồi lỗi, quay lại revision trước không chắc khôi phục được bảng cũ. Full refresh, schema migration, incremental merge hoặc snapshot có thể đã thay đổi trạng thái vật lý.

Cần lập phương án phục hồi theo adapter và mức tác động: giữ bản trước, backup, time travel, rebuild có kiểm soát hoặc cơ chế công bố phiên bản. Lựa chọn nào cũng cần kiểm tra tính phù hợp với dữ liệu và chính sách lưu trữ. Chỉ đổi target hoặc chạy lại Git revision cũ không phải một kế hoạch rollback đầy đủ.

## 12. Những khác biệt giữa môi trường cần được quản lý

### 12.1 Cấu hình kỹ thuật có thể khác, nghĩa nghiệp vụ cần rõ

Số thread, kích thước compute, timeout hay lịch chạy có thể khác vì tải và chi phí. Việc dùng view ở dev và table/incremental ở production có thể tăng tốc thử nghiệm, nhưng cũng tạo thêm khác biệt cần kiểm thử.

Ví dụ một model chỉ chạy thành công khi tạo mới không chứng minh incremental merge sẽ xử lý update và late-arriving data đúng. Nếu production dùng incremental, nên có kiểm thử chuỗi nhiều lần với trạng thái trước/sau, thay vì chỉ chạy full refresh một lần trong QA.

Nhánh Jinja theo target làm thay đổi điều kiện nghiệp vụ, chẳng hạn production lọc COMPLETED nhưng QA giữ mọi trạng thái, làm yếu giá trị của kiểm thử QA. Nếu cần một biến thể nghiệp vụ có chủ đích, hãy nêu rõ hợp đồng và kiểm thử từng biến thể. Không dùng tên môi trường để che một thay đổi định nghĩa chỉ số.

### 12.2 Schema drift và migration

Nguồn dev có thể thiếu cột mới; QA có thể được tạo lại hàng ngày; production có lịch sử lâu và constraint khác. Một model pass trong QA mới dựng chưa chứng minh nó tương thích với bảng incremental production hiện có.

Cần ghi nhận các thay đổi như thêm/bỏ cột, đổi kiểu, đổi khóa hoặc đổi hạt. Kế hoạch triển khai phải xét cả khả năng của adapter, cấu hình xử lý schema change, downstream và trạng thái dữ liệu cũ. Không dùng full refresh như một thao tác mặc định để bỏ qua mọi vấn đề migration nếu chưa xét chi phí và tác động.

### 12.3 Timezone, decimal và collation

Hai môi trường có thể cùng SQL nhưng khác cách diễn giải timestamp, cast, so sánh chuỗi hoặc precision nếu cấu hình nền tảng khác. F31 dùng order_date kiểu date và numeric để giảm các khác biệt đó trong bài, nhưng dữ liệu thực cần quy ước rõ.

Kiểm thử biên thời gian nên dùng timestamp và timezone cụ thể; kiểm thử tiền tệ nên ghi rõ đơn vị, scale và quy tắc làm tròn. Không gán mọi sai lệch kết quả cho “dữ liệu khác nhau” trước khi kiểm tra những cấu hình có thể làm thay đổi nghĩa truy vấn.
## 13. Trường hợp dùng chung tài nguyên và môi trường hỗn hợp

### 13.1 Dùng chung database có thể phù hợp nếu quyền đủ rõ

Không phải bài toán nào cũng cần ba database riêng như ví dụ. Một hệ thống có thể dùng cùng database, nguồn được cấp đọc và schema ghi riêng cho từng dev/CI. Khi đó cần chú ý quyền tạo schema, quyền kế thừa, ownership và quy tắc sinh tên; một user có CREATE rộng và quyền sửa mọi schema sẽ làm yếu ranh giới dự kiến.

Các job production và thử nghiệm dùng chung compute còn có thể cạnh tranh tài nguyên dù không ghi cùng bảng. Cần có cách giới hạn concurrency, ngân sách, hàng đợi hoặc workload isolation theo khả năng nền tảng. Một truy vấn chỉ đọc rất nặng vẫn có thể gây ảnh hưởng vận hành.

Việc lựa chọn dùng chung cần có lý do và tiêu chí đánh giá rõ: dữ liệu nào có thể thấy, thao tác nào có thể làm, tác động tải tối đa chấp nhận được và bằng chứng nào cho biết các giới hạn đang được thực thi.

### 13.2 Defer có thể tạo một đường đọc qua nhiều môi trường

Một chiến lược CI có thể chỉ xây model thay đổi và dùng model upstream từ một trạng thái đã triển khai. Với tính năng defer, một số `ref()` có thể được giải quyết theo manifest trạng thái trong các điều kiện của engine thay vì relation được xây mới ở target hiện tại. Điều này tiết kiệm công việc nhưng làm đầu vào của kiểm thử có thể gồm nhiều môi trường. Tài liệu [Defer](https://docs.getdbt.com/reference/node-selection/defer) mô tả cơ chế và lưu ý về tham chiếu chéo môi trường.

Nếu dùng chiến lược này, cần công bố rõ model nào được xây trong CI, model nào được đọc từ trạng thái ngoài, quyền đọc nào được cấp và baseline đến từ lần triển khai nào. Test có nhiều parent có thể nhìn những tập dữ liệu không đồng thời nếu một phía là tập dev nhỏ còn phía kia là dữ liệu production đầy đủ.

Ví dụ PostgreSQL của bài tách database và không cấu hình cơ chế đọc liên database. Không được thêm cờ defer rồi cho rằng `dbt_qa` tự đọc được relation trong `dbt_prod`. Tính khả thi phụ thuộc adapter và kết nối thực tế, bên cạnh ngữ nghĩa của dbt.

Defer cũng không sao chép hay che dữ liệu nhạy cảm. Một model ghi ở CI nhưng đọc upstream production vẫn là một đường truy cập dữ liệu production cần được cho phép và theo dõi. Thành công của đường kiểm thử hỗn hợp không được trình bày như đã xây và kiểm thử toàn bộ DAG mới trong một môi trường cô lập.

### 13.3 Clone hoặc sao chép dữ liệu cần quản lý vòng đời riêng

Clone/snapshot dữ liệu có thể giúp tạo một đầu vào kiểm thử đại diện hơn, tùy nền tảng. Cần xác định snapshot tại thời điểm nào, metadata quyền có được sao chép hay không, tài nguyên nào thật sự độc lập và chi phí phát sinh khi ghi thay đổi.

Không phải nền tảng nào cũng có zero-copy clone; không phải clone nào cũng che dữ liệu hoặc độc lập hoàn toàn với vòng đời nguồn. Hãy dùng đúng thuật ngữ và kiểm tra khả năng của adapter thay vì coi một mẫu kiến trúc là tính năng chung của mọi warehouse/lakehouse.

Với F31, bài chỉ yêu cầu fixture đã biết, không cần clone production. Khi bài toán chuyển sang kiểm thử hiệu năng hay tương thích lịch sử, có thể cần một kế hoạch dữ liệu khác với quyền và phạm vi tương ứng.

## 14. Áp dụng trong lakehouse và hệ thống có Spark

Tên gọi database, schema, catalog, project và dataset khác nhau theo nền tảng. Cần ánh xạ ranh giới theo đối tượng thực tế thay vì giữ nguyên tên trường PostgreSQL trong mọi profile.

| Lớp cần tách | Câu hỏi trong warehouse/lakehouse |
|---|---|
| Catalog hoặc project | Môi trường nào có quyền khám phá và tạo đối tượng ở cấp này? |
| Schema/dataset/namespace | Relation dev và production có địa chỉ khác nhau và quyền phù hợp không? |
| Storage vật lý | Managed location, external location hoặc đường dẫn object storage có thật sự tách không? |
| Compute | Job thử nghiệm có dùng chung cluster/SQL warehouse và tài nguyên với production không? |
| Principal | Identity nào đọc metadata, ghi bảng và truy cập file? |
| Tác vụ ngoài dbt | Ingestion, Spark job, compaction và cleanup có tuân theo cùng phạm vi không? |

Hai catalog khác tên nhưng cùng trỏ một external location có thể chưa tạo ra mức độc lập mong muốn. Một Spark job dùng credential trực tiếp tới bucket cũng có thể tác động dữ liệu ngoài schema mà dbt profile ghi nhận. Khi tách môi trường, cần xét toàn tuyến đọc/ghi từ ingestion đến bảng phục vụ.

Trường profile như `dbname`, `schema`, account hay warehouse là chi tiết adapter. Hãy chọn cấu hình theo tài liệu đúng nền tảng; không đổi `type: postgres` thành một tên adapter khác rồi giữ mọi trường và SQL như thể tương đương.

Quyền truy cập storage và quyền truy cập catalog có thể là hai lớp riêng. Job chỉ bị giới hạn ở catalog dev nhưng vẫn giữ credential ghi vào storage production là một lỗ hổng trong thiết kế môi trường. Các identity và đường dẫn bên ngoài dbt cần được quản lý cùng với cấu hình của dbt.

## 15. Dọn tài nguyên mà không làm mất bằng chứng hoặc dữ liệu cần giữ

Môi trường CI ngắn hạn giúp tránh tích tụ tài nguyên, nhưng cleanup cũng là một thao tác có phạm vi tác động. Không nên suy “schema có tiền tố qa” thành “được phép drop mọi schema khớp chuỗi đó”.

Quy trình dọn cần dựa trên registry tài nguyên đã provision cho job/attempt, với database/account cụ thể, tên namespace chính xác, owner và thời điểm hết hạn. Cần kiểm tra job không còn chạy và không có consumer đang dùng dữ liệu đó trước khi tác động.

Mã giả cho một bộ dọn có kiểm soát, chưa thực thi:

```text
input: resource_record do provisioner tạo

verify record thuộc môi trường kiểm thử được quản lý
verify account/database chính xác trong allowlist kiểm thử
verify namespace và owner khớp registry của task attempt
verify task đã kết thúc và tài nguyên đã hết thời hạn giữ
archive artifact, log và metadata cần điều tra
remove đúng tài nguyên đã xác minh bằng API phù hợp nền tảng
record kết quả dọn và tài nguyên chưa dọn được
```

Không dọn snapshot lịch sử như một bảng scratch nếu nó là bằng chứng duy nhất của một chuỗi thay đổi dữ liệu. Không xóa artifact ngay khi drop namespace nếu còn cần giải thích một kết quả CI. Artifact có thể không chứa dữ liệu đầy đủ, nhưng vẫn có thông tin SQL và nghiệp vụ cần quyền lưu phù hợp.

Đối với dev cá nhân, nên có quy ước về thời hạn không hoạt động, quyền sở hữu và cách thông báo qua đường vận hành đã được tổ chức cho phép. Mục tiêu là tài nguyên có vòng đời rõ, không phải một script xóa diện rộng chạy theo phỏng đoán từ tên schema.

## 16. Ghi nhận đủ ngữ cảnh để điều tra

Khi có phản ánh “QA đúng nhưng production sai”, các câu hỏi đầu tiên nên là về những gì đã chạy và những gì đã đọc:

| Nhóm bằng chứng | Cần biết |
|---|---|
| Mã | Hai môi trường có cùng revision, macro và dependency không? |
| Runtime | Phiên bản dbt/adapter, target, principal và đích đã resolve là gì? |
| Nguồn | Cùng snapshot hay khác snapshot, cùng tập dữ liệu hay khác cohort? |
| Trạng thái trước đó | Có bảng incremental, snapshot hoặc relation dev cũ được dùng lại không? |
| Phạm vi | Model và test nào thực sự có kết quả, có skipped hoặc thiếu bằng chứng không? |
| Cấu hình | Ngày chạy, timezone, materialization, schema rule hoặc biến nghiệp vụ có khác không? |
| Công bố | Consumer đang đọc relation nào, phiên bản nào và thời điểm nào? |

Manifest, run results và log cần được lưu riêng theo môi trường, task, attempt và invocation. Không dùng một thư mục artifact chung cho các job chạy đồng thời. Đừng lấy “run results mới nhất” của job khác để lấp vào lần production bị thiếu tệp.

Một bản ghi vận hành rút gọn cho bước QA có thể là:

```json
{
  "release_id": "R31",
  "environment": "qa",
  "target": "qa",
  "database": "dbt_qa",
  "target_schema": "qa_pr42_a2",
  "source_schema": "raw_fixture",
  "fixture_id": "F31",
  "task_attempt": "pr42-attempt-2",
  "expected_models": [
    "stg_orders",
    "fct_orders",
    "mart_daily_completed_orders"
  ]
}
```

Đây là metadata do hệ thống điều phối tự quản lý, không phải cấu trúc artifact bắt buộc của dbt. Nó cần được bổ sung định danh invocation thực tế, kết quả, vị trí artifact và phiên bản chính sách khi triển khai thật. Bản ghi không chứa password hoặc token.

Nếu có một test fail và một model skipped, nên giữ cả hai sự kiện. Chỉ báo “job có 2 model success” sẽ bỏ mất tác động ở đầu ra mà consumer cần. Một môi trường được tách tốt vẫn có thể cho kết quả chất lượng chưa đạt; tách môi trường giúp giới hạn tác động và làm bằng chứng dễ hiểu hơn.

## 17. Các tình huống dễ chẩn đoán nhầm

### Tình huống A: Hai developer cùng sửa fact

Lan có target schema `dev_lan`, Minh có `dev_minh`. Cả hai dùng custom schema `finance`. Với quy tắc mặc định, họ ghi vào `dev_lan_finance` và `dev_minh_finance`.

Nếu macro bị đổi để luôn trả đúng `finance`, hai vùng ghi có thể nhập lại. Cần sửa quy tắc đặt tên và quyền theo namespace; đổi target name cho mỗi người mà bỏ qua schema sinh ra không giải quyết được vấn đề.

### Tình huống B: CI ghi riêng nhưng đọc sai nguồn

CI ghi vào `qa_pr42_a2_finance`, song `DBT_RAW_SCHEMA` bị đặt thành `raw_erp` trong một database có cả nguồn fixture và nguồn thật. Mart CI có số dòng lớn hơn dự kiến. Việc sửa kỳ vọng fixture để cho test pass sẽ che lỗi cấp nguồn.

Cần xác minh nguồn đã resolve, đối chiếu với kế hoạch F31 và sửa cấu hình nguồn. Nếu quyền đọc nguồn thật không thuộc phạm vi CI, cần sửa cả quyền; một cảnh báo Jinja đơn lẻ chưa giải quyết được ranh giới truy cập.

### Tình huống C: Production dùng đúng mã nhưng khác trạng thái bảng

QA tạo bảng mới từ F31 và pass. Production dùng incremental, bảng cũ có cấu trúc từ revision trước và dữ liệu lịch sử. Lỗi có thể nằm ở migration hoặc xử lý incremental chứ không phải do tách database sai.

Cần kiểm thử đường cập nhật có trạng thái và lập kế hoạch migration. Không kết luận “QA đã pass nên chỉ cần retry production” trước khi xem thay đổi cấu trúc, khóa và trạng thái dữ liệu.

### Tình huống D: Debug thành công nhưng build lỗi quyền

Tài khoản kết nối được và đọc nguồn được, nhưng không thay thế được relation đã có do ownership hoặc quyền còn thiếu. Đây là lỗi khả năng thực thi trong namespace, không phải bằng chứng nên cấp admin toàn hệ thống.

Cần xác định thao tác mà materialization thực sự cần, cấp hoặc điều chỉnh ownership đúng phạm vi, rồi xác minh lại qua đường kiểm thử được quản lý. Một lệnh GRANT rộng cho mọi schema có thể làm build chạy được nhưng phá mục tiêu tách môi trường.

### Tình huống E: Bảng dev bị trống sau cleanup

Cleanup lấy mọi schema có tên bắt đầu `dev_`, không đối chiếu registry hoặc owner, và tác động cả một vùng vẫn đang được sử dụng. Lỗi ở thiết kế vòng đời và phạm vi dọn, không tự giải quyết bằng việc nhắc developer chọn target cẩn thận hơn.

Cần lưu danh sách tài nguyên do provisioner tạo, xác minh đúng database và định danh tài nguyên, đồng thời giữ bằng chứng về thao tác dọn. Không dùng tên gần giống làm điều kiện duy nhất cho thao tác phá hủy.

## 18. Bài tập tự thực hành

Các bài dưới đây chỉ cần dữ kiện trong bài. Không cần chạy dbt, tạo database hay sửa quyền để trả lời. Mỗi tình huống độc lập; không cộng dồn các thay đổi giữa các bài nếu đề không yêu cầu.

### Bài 1: Tính schema và đích của fact

Dùng quy tắc mặc định, model `fct_orders` có custom schema `finance` và không có alias riêng. Hãy ghi database, schema và tên relation cho dev Lan, QA attempt 2 và production.

Nếu một model không có custom schema, schema của model đó ở production là gì?

### Bài 2: So kết quả fixture

Với QA dùng toàn bộ F31, hãy tính:

1. Số dòng và tổng net amount của fact.
2. Hai dòng mong đợi của mart.
3. Tổng completed net amount của toàn mart.

Dev chỉ dùng O701 và O704. Tổng mart dev bằng 100 có tự chứng minh SQL dev sai vì QA bằng 160 không? Hãy giải thích dựa trên dữ liệu đầu vào.

### Bài 3: Tên target có đủ không?

Một profile có output tên `qa`, nhưng kết nối `dbt_prod` bằng `dbt_prod_job` và target schema `analytics`. Người viết job cho rằng an toàn vì dòng lệnh dùng `--target qa`.

Hãy chỉ ra ít nhất ba thành phần cần kiểm tra hoặc sửa. Có nên chỉ thêm điều kiện `target.name != 'prod'` rồi tiếp tục dùng credential đó cho CI không?

### Bài 4: Macro bỏ target schema

Giả sử database dev dùng chung cho Lan và Minh. Một macro mới luôn trả custom schema `finance`, bỏ phần target schema của cá nhân.

Điều gì có thể xảy ra nếu cả hai tạo `fct_orders`? Cần sửa nguyên tắc nào về namespace và quyền?

### Bài 5: Kiểm thử nào được dùng trong production?

Hãy phân biệt hai nhóm:

- Test order_id không null và duy nhất, đúng theo hợp đồng hạt dữ liệu.
- Kiểm tra mart chỉ có hai ngày 2026-06-01, 2026-06-02 với tổng 160 từ F31.

Nhóm nào có thể là kiểm tra chung giữa môi trường, nhóm nào cần giới hạn vào kế hoạch fixture? Tại sao không dùng tên target `qa` làm bằng chứng duy nhất cho fixture?

### Bài 6: QA pass nhưng production chưa có bằng chứng

QA R31 dùng F31 mới tạo và materialization table, mọi kiểm tra của fixture đều đạt. Production dùng incremental với lịch sử sẵn có; nguồn có thêm dữ liệu đến muộn.

Nêu ít nhất ba điều chưa được kết quả QA trên chứng minh. Đề xuất loại kiểm thử hoặc kế hoạch bổ sung tương ứng.

### Bài 7: Thiết kế lần CI song song

PR 42 attempt 2 và attempt 3 chạy đồng thời. Cả hai đang dùng cùng target schema `qa_pr42`, cùng credential có quyền rộng và cùng thư mục artifact.

Hãy chỉ ra ba nhóm va chạm. Đề xuất cách tách tài nguyên mà vẫn lưu được quan hệ giữa các attempt của cùng PR.

## 19. Gợi ý tự đối chiếu

### Đáp án 1

| Môi trường | Database | Schema | Relation |
|---|---|---|---|
| Dev Lan | `dbt_dev` | `dev_lan_finance` | `fct_orders` |
| QA attempt 2 | `dbt_qa` | `qa_pr42_a2_finance` | `fct_orders` |
| Production | `dbt_prod` | `analytics_finance` | `fct_orders` |

Model không có custom schema ở production dùng `analytics` theo giả định quy tắc mặc định. Địa chỉ logic trên không thay thế quy tắc cú pháp tên relation của adapter khi viết SQL.

### Đáp án 2

Fact QA có 4 dòng, tổng 100 + 80 + 60 + 40 = 280 training_amount_unit. Mart chỉ giữ COMPLETED: ngày 2026-06-01 có 1 đơn, tổng 100; ngày 2026-06-02 có 1 đơn, tổng 60. Tổng toàn mart là 160.

Dev chỉ có O701 COMPLETED 100 và O704 OPEN 40. Mart dev giữ O701 nên tổng 100; O704 không tạo một dòng ngày có số 0 theo chính sách nhóm hiện tại. Hai tổng khác nhau là phù hợp với hai tập đầu vào đã nêu. Muốn so trực tiếp logic giữa môi trường, cần cùng fixture hoặc một phép đối chiếu có định nghĩa phù hợp.

### Đáp án 3

Cần xác minh và sửa database/account thực tế, principal/credential, target schema và custom schema sinh ra, nguồn được đọc, quyền được cấp cùng đường cấu hình job. Với mapping của bài, cấu hình qa trỏ dbt_prod/analytics là mismatch cần chặn.

Điều kiện chỉ dựa trên target.name không đủ. Nó có thể cho qua output tên qa dù quyền và đích đều là production. CI cần credential có phạm vi riêng và đích kiểm thử đúng thiết kế, bên cạnh kiểm tra cấu hình sớm.

### Đáp án 4

Nếu cùng database và cả hai có quyền tại finance, hai developer có thể ghi đè cùng `finance.fct_orders`, làm kết quả của người này thay đổi theo lần chạy của người kia. Cần giữ namespace riêng trong schema cuối cùng hoặc một cách tách có hiệu lực tương đương, và cấp quyền chỉ trong vùng tương ứng. Không dựa riêng vào tên target hay tên nhánh để ngăn va chạm.

### Đáp án 5

Not null và unique có thể là bất biến chung nếu đúng hợp đồng khóa ở mỗi môi trường; cần giữ nguyên hạt và phạm vi nguồn đã xác định. Kỳ vọng hai ngày và tổng 160 chỉ đúng với F31 đầy đủ trong bài, nên thuộc kế hoạch kiểm thử fixture.

Một target qa có thể được cấp một fixture khác, một bản dữ liệu gần production hoặc nguồn sai do biến runtime. Cần xác minh dữ liệu/snapshot và metadata kế hoạch, không chỉ nhãn target.

### Đáp án 6

QA fixture chưa chứng minh incremental cập nhật được bảng lịch sử production, xử lý đúng bản ghi đến muộn, tương thích schema/ownership hiện có, có đủ quyền ở runtime production hay đáp ứng hiệu năng trên khối lượng thật.

Có thể bổ sung kiểm thử chuỗi nhiều lần cho incremental và late-arriving data, kiểm thử migration từ cấu trúc cũ, xác minh quyền/materialization trong vùng đại diện, cùng đo tải trên dữ liệu đủ đại diện khi thay đổi có rủi ro hiệu năng. Không có một tổng fixture nhỏ nào thay thế tất cả các bằng chứng này.

### Đáp án 7

Va chạm có thể xảy ra ở relation/schema ghi, quyền cho phép hai attempt sửa tài nguyên của nhau và thư mục artifact/log bị ghi đè. Cần namespace theo attempt như `qa_pr42_a2` và `qa_pr42_a3`, identity hoặc quyền có phạm vi tương ứng, cùng thư mục artifact riêng theo task/attempt/invocation.

Registry có thể giữ PR ID chung và attempt ID riêng để tổng hợp lịch sử. Cleanup đối chiếu đúng bản ghi tài nguyên từng attempt, không drop chung mọi schema của PR trong khi một attempt khác còn chạy.

## 20. Áp dụng vào một dự án thực tế

Trước khi thêm nhiều nhánh Jinja theo môi trường, hãy viết rõ ma trận kết nối, danh tính, nguồn đọc và vùng ghi. Từ ma trận đó, xác định quy tắc schema, quyền được cấp, dữ liệu kiểm thử và thông tin phải lưu cho mỗi lần chạy.

Một cấu hình có thể kiểm chứng được khi người vận hành trả lời cụ thể: revision nào chạy, bằng principal nào, đọc snapshot nào, xây relation nào, kiểm tra điều kiện gì và consumer được thấy dữ liệu vào lúc nào. Dev, kiểm thử và production khi đó có vai trò rõ ràng trong cùng một đường phát hành, đồng thời mỗi kết quả vẫn được giới hạn bởi đúng phạm vi bằng chứng của nó.