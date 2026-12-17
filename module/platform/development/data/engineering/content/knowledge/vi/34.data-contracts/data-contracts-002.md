# Khai báo schema, ý nghĩa, khóa và các quy tắc bắt buộc

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết một **data contract** có thể kiểm tra được giữa đội tạo dữ liệu (producer) và đội sử dụng dữ liệu (consumer), thay vì chỉ ghi danh sách tên cột.
2. Khai báo **schema vật lý**, **ngữ nghĩa nghiệp vụ**, **độ hạt dữ liệu**, **khóa**, quan hệ tham chiếu và **bất biến bắt buộc** cho một bảng trong kho dữ liệu/lakehouse.
3. Phân biệt quy tắc ràng buộc theo từng bản ghi, toàn bộ tập dữ liệu, quan hệ giữa các bảng và mức dịch vụ về thời gian/chất lượng.
4. Chuyển khai kiểm tra hợp đồng vào pipeline Spark/dbt, xác định cách xử lý dữ liệu vi phạm và quản lý thay đổi phiên bản hợp đồng.

Trong **Data Engineering**, một bảng có thể được nạp từ luồng sự kiện gần thời gian thực, biến đổi bằng Spark, mô hình hóa bằng dbt rồi dùng cho dashboard, API hoặc mô hình học máy. Nếu producer âm thầm đổi tên cột, đổi cách tính giá trị hoặc làm mất tính duy nhất của khóa, consumer có thể nhận kết quả sai dù job vẫn chạy thành công. **Hợp đồng dữ liệu** là tập cam kết rõ ràng và có thể kiểm chứng về hình dạng, ý nghĩa, tính hợp lệ, quyền sở hữu và cách vận hành của dữ liệu được công bố.

> Phạm vi bài này tập trung vào **khai báo schema, ý nghĩa, khóa và quy tắc bắt buộc**. Ví dụ định dạng YAML được thiết kế để minh họa nội dung một hợp đồng, không phải schema cấu hình chuẩn của một sản phẩm cụ thể. Khi đưa vào hệ thống, cần ánh xạ sang schema registry, dbt, catalog, công cụ kiểm tra chất lượng và policy engine đang sử dụng.

## 1. Data contract khác gì một danh sách cột?

Giả sử một nhóm phân tích tài chính cần bảng **lakehouse.prod.silver.orders** để thống kê số đơn đã thanh toán. Producer chỉ công bố:

~~~text
order_id STRING
customer_id STRING
order_status STRING
order_amount_vnd DECIMAL(18,2)
ordered_at_utc TIMESTAMP
~~~

Danh sách này không trả lời được: một đơn có thể có nhiều dòng không, trạng thái nào được chấp nhận, số tiền là trước hay sau hoàn trả, timestamp thuộc múi giờ nào, ai chịu trách nhiệm nếu một bản ghi lỗi và producer được phép đổi schema vào lúc nào?

Một hợp đồng hữu ích cần ít nhất bốn lớp:

| Lớp cam kết | Nội dung | Ví dụ |
| --- | --- | --- |
| **Cấu trúc (schema)** | Tên, kiểu, tính bắt buộc, độ chính xác và khả năng thay đổi của trường | `order_id STRING NOT NULL`; `order_amount_vnd DECIMAL(18,2)` |
| **Ngữ nghĩa (semantics)** | Ý nghĩa kinh doanh, độ hạt, đơn vị, múi giờ, cách tính, tập trạng thái | Một dòng là trạng thái hiện tại của một đơn; tiền tính bằng VND |
| **Tính toàn vẹn (integrity)** | Khóa duy nhất, quan hệ tham chiếu, domain, các điều kiện chéo cột | `order_id` duy nhất; trạng thái CANCELLED phải có thời điểm hủy |
| **Cam kết vận hành (operations)** | Owner, lịch công bố, độ mới, xử lý lỗi, giám sát, phiên bản và chính sách thay đổi | Bản ngày D-1 sẵn sàng trước 07:00 ngày D; lỗi nghiêm trọng chặn phát hành |

Phân biệt **hợp đồng** với **tài liệu mô tả**: tài liệu có thể nói “mỗi đơn chỉ có một dòng”; hợp đồng phải chỉ rõ phép kiểm tra `COUNT(*) GROUP BY order_id` và hành động khi kết quả vi phạm. Đồng thời, phân biệt **hợp đồng** với **bài kiểm thử đơn lẻ**: một bài test `NOT NULL` không chứa định nghĩa kinh doanh, owner hay cách thông báo thay đổi.

### 1.1. Ai tham gia cam kết?

- **Producer** (chủ hệ thống nguồn hoặc pipeline tạo bảng): công bố contract, duy trì dữ liệu tương thích và cung cấp bằng chứng kiểm tra.
- **Consumer** (BI, analytics, ML, downstream pipeline): xác nhận những trường và giả định nghiệp vụ đang phụ thuộc; chạy kiểm tra tương thích khi có thay đổi.
- **Data owner/steward**: phê duyệt định nghĩa, độ nhạy cảm, chất lượng và quy trình xử lý tranh chấp.
- **Data platform/DataOps**: triển khai cơ chế kiểm tra, cảnh báo, versioning, lineage, phân quyền và cách đóng/mở phát hành.

Không phải tất cả quy tắc đều do một bên tự quyết định. Ví dụ owner có quyền xác nhận nghĩa của “đơn đã thanh toán”, nhưng consumer cần xác nhận liệu một thay đổi ngữ nghĩa có phá báo cáo đang sử dụng trường đó hay không.

## 2. Chọn dữ liệu và độ hạt trước khi viết schema

Ta xây dựng hợp đồng minh họa cho bảng **lakehouse.prod.silver.orders**. Bảng này cung cấp **trạng thái hiện tại của mỗi đơn hàng**, phục vụ số lượng đơn theo ngày, theo trạng thái và giá trị đơn hàng. Đây là bảng Silver đã chuẩn hóa từ sự kiện nguồn; không phải bảng ghi lại mọi lần thay đổi trạng thái.

**Các giả định nghiệp vụ của ví dụ:**

- Một `order_id` tương ứng **đúng một dòng** tại một thời điểm công bố dữ liệu; các sự kiện cập nhật cùng đơn phải được hợp nhất về bản ghi mới nhất.
- `order_amount_vnd` là **giá trị đơn sau giảm giá nhưng trước hoàn tiền**, đơn vị VND; trường này **không phải doanh thu thuần**. Giao dịch hoàn tiền thuộc luồng dữ liệu khác.
- `ordered_at_utc` và các trường timestamp khác biểu diễn thời điểm theo UTC; `business_date` được tính theo múi giờ **Asia/Ho_Chi_Minh**.
- Tập trạng thái hợp lệ ở phiên bản ví dụ là `CREATED`, `PAID`, `CANCELLED`. Với `CANCELLED` phải có `cancelled_at_utc`; với hai trạng thái còn lại trường này rỗng.
- `customer_id` định danh khách hàng trong hệ thống nguồn; không suy ra rằng mã định danh là dữ liệu vô danh. Bảng được phân loại **Confidential**.

Vì vậy, **grain** của bảng phải viết tường minh:

> *Mỗi dòng biểu diễn trạng thái hiện tại của một đơn hàng được định danh bằng `order_id`, sau khi đối soát các sự kiện cập nhật đã nhận đến thời điểm chốt bản xuất.*

Grain quyết định thiết kế khóa và quy tắc duy nhất. Nếu ta cần phân tích toàn bộ lịch sử trạng thái, phải thiết kế **bảng sự kiện** hoặc **bảng snapshot lịch sử** riêng; không được dùng lại khẳng định “một dòng trên một đơn” cho bảng lịch sử.

### 2.1. Bản khai báo cột

| Cột | Kiểu dữ liệu | Null? | Nghĩa và quy tắc cơ bản |
| --- | --- | --- | --- |
| `order_id` | STRING | Không | Mã định danh đơn; không rỗng/khoảng trắng; khóa duy nhất |
| `customer_id` | STRING | Không | Mã khách hàng; cần đối soát với danh mục khách hàng theo cửa sổ dữ liệu phù hợp |
| `ordered_at_utc` | TIMESTAMP | Không | Thời điểm tạo đơn theo UTC |
| `business_date` | DATE | Không | Ngày địa phương suy ra từ `ordered_at_utc` tại Asia/Ho_Chi_Minh |
| `order_status` | STRING | Không | Một trong CREATED, PAID, CANCELLED |
| `order_amount_vnd` | DECIMAL(18,2) | Không | Giá trị sau giảm giá, trước hoàn; không âm |
| `cancelled_at_utc` | TIMESTAMP | Có | Chỉ có giá trị khi trạng thái CANCELLED; không trước thời điểm tạo |
| `updated_at_utc` | TIMESTAMP | Không | Thời điểm trạng thái đơn được cập nhật tại nguồn; dùng chọn bản ghi mới nhất |
| `ingested_at_utc` | TIMESTAMP | Không | Thời điểm hệ thống nhận dữ liệu, phục vụ theo dõi độ trễ |
| `source_system` | STRING | Không | Nguồn phát sinh, ví dụ app hoặc backoffice |

**Kiểu vật lý không thay thế ngữ nghĩa.** `DECIMAL(18,2)` giới hạn cách biểu diễn số, nhưng không cho biết đó là VND hay USD, có bao gồm hoàn tiền hay không, và nên cộng trên cấp độ nào. `TIMESTAMP` không tự nói timezone. `STRING NOT NULL` vẫn có thể chứa `""` hoặc `"   "`.

### 2.2. Phân biệt nullable, optional và default

Ba khái niệm thường bị trộn lẫn:

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Field presence** | Bản tin hoặc row có bắt buộc chứa trường này? | Event schema yêu cầu có key `order_status` |
| **Nullable** | Giá trị trong trường có được là `NULL`? | `cancelled_at_utc` được null |
| **Default** | Khi trường bị thiếu, có thể suy ra giá trị an toàn không? | Trường mới `sales_channel` có thể có default `UNKNOWN` nếu nghiệp vụ chấp nhận |

Trong bảng SQL, mỗi dòng thường có cột theo schema dù giá trị là null; trong JSON/event, một trường có thể **không xuất hiện**. Một trường thiếu không đương nhiên được coi như null, và default không nên bịa ra giá trị kinh doanh quan trọng. Đặc biệt, không dùng `0` để thay `NULL` cho số tiền nếu `NULL` thực sự mang nghĩa “chưa biết”.

## 3. Khai báo hợp đồng bằng YAML: ví dụ tự chứa

Dưới đây là **DSL YAML minh họa**. Trong dự án thật cần xác định phiên bản DSL, schema validation cho chính tệp hợp đồng và bộ ánh xạ sang công cụ thực thi; không thể nạp nguyên tệp này vào dbt hay Schema Registry rồi mặc định được bảo đảm.

~~~yaml
contractId: commerce.orders.current
version: "1.0.0"
asset:
  qualifiedName: lakehouse.prod.silver.orders
  type: table
  environment: prod
  layer: silver
  grain: one_current_row_per_order_id

governance:
  owner: commerce-data-owner
  producer: commerce-data-engineering
  consumers:
    - analytics-finance
    - sales-reporting
  classification: confidential
  accessPolicyRef: policy/commerce-orders-read

semantics:
  description: Trang thai hien tai cua moi don hang
  businessTimezone: Asia/Ho_Chi_Minh
  moneyUnit: VND
  amountDefinition: Gia tri don sau giam gia, truoc hoan tien
  notEquivalentTo: doanh_thu_thuan
  acceptedStatuses: [CREATED, PAID, CANCELLED]

schema:
  - name: order_id
    type: string
    nullable: false
    description: Ma don duy nhat
  - name: customer_id
    type: string
    nullable: false
    classification: confidential
  - name: ordered_at_utc
    type: timestamp
    timezone: UTC
    nullable: false
  - name: business_date
    type: date
    nullable: false
    derivedFrom: ordered_at_utc
    timezone: Asia/Ho_Chi_Minh
  - name: order_status
    type: string
    nullable: false
    enum: [CREATED, PAID, CANCELLED]
  - name: order_amount_vnd
    type: decimal(18,2)
    nullable: false
    minInclusive: 0
  - name: cancelled_at_utc
    type: timestamp
    timezone: UTC
    nullable: true
  - name: updated_at_utc
    type: timestamp
    timezone: UTC
    nullable: false
  - name: ingested_at_utc
    type: timestamp
    timezone: UTC
    nullable: false
  - name: source_system
    type: string
    nullable: false
    enum: [app, backoffice]

keys:
  primary:
    columns: [order_id]
    enforcedBy: pipeline_validation
  relationships:
    - localColumns: [customer_id]
      referencedAsset: lakehouse.prod.silver.customers
      referencedColumns: [customer_id]
      checkAfter: upstream_customer_snapshot_ready

invariants:
  - id: nonblank_identifiers
    rule: trim(order_id) <> '' AND trim(customer_id) <> ''
    severity: error
  - id: valid_cancellation_timestamp
    rule: >
      (order_status = 'CANCELLED'
       AND cancelled_at_utc IS NOT NULL
       AND cancelled_at_utc >= ordered_at_utc)
      OR
      (order_status <> 'CANCELLED'
       AND cancelled_at_utc IS NULL)
    severity: error
  - id: valid_update_timestamp
    rule: updated_at_utc >= ordered_at_utc
    severity: error
  - id: valid_order_date
    rule: >
      business_date = local_date(ordered_at_utc, 'Asia/Ho_Chi_Minh')
    severity: error

delivery:
  schedule: daily
  timezone: Asia/Ho_Chi_Minh
  initialPublication: "D+1 before 07:00"
  lateArrivalCorrectionWindowHours: 48
  lateArrivalPolicy: publish_versioned_corrections
  qualityGate:
    prohibitInvalidPublishedRows: true
    maxQuarantineFractionPerBatch: 0.001
    onExceeded: block_publication_and_alert

evolution:
  compatibility: consumer_review_required_for_breaking_changes
  deprecationNoticeDays: 30
~~~

Ở đây `severity: error` được hiểu là **điều kiện phải đúng với mọi bản ghi được công bố**. Một bản ghi vi phạm sẽ không được đưa vào bảng phục vụ; có thể chuyển vào vùng cách ly (quarantine) để điều tra. `maxQuarantineFractionPerBatch: 0.001` (0,1%) là ví dụ về ngưỡng **kích hoạt chặn phát hành và cảnh báo cả batch**, không phải cho phép 0,1% dòng sai lọt vào bảng. Quy tắc kinh doanh thực tế có thể cần ngưỡng bằng 0.

`D+1 before 07:00` trong ví dụ nghĩa là phiên bản **ban đầu** cho ngày nghiệp vụ D được công bố trước 07:00 ngày hôm sau theo giờ Việt Nam. Dữ liệu đến muộn có thể được sửa và công bố lại trong cửa sổ 48 giờ; consumer cần biết kết quả trước khi hết cửa sổ có thể còn biến động. Đây là **giả định SLA để học thiết kế**, không phải cam kết của một hệ thống có thật.

## 4. Khai báo ngữ nghĩa để tránh dữ liệu “đúng kiểu, sai nghĩa”

Một data contract phải trả lời đủ các câu hỏi bên dưới.

### 4.1. Độ hạt, thời gian và đơn vị

**Độ hạt (grain):** một dòng là **một đơn hiện tại**, không phải một giao dịch thanh toán, một sản phẩm trong đơn hay một trạng thái lịch sử. Nếu `order_id` bị nhân đôi sau JOIN với bảng chi tiết sản phẩm, phép cộng `order_amount_vnd` sẽ bị phóng đại.

**Thời gian:** `ordered_at_utc` là event time; `ingested_at_utc` là thời điểm hệ thống tiếp nhận; `updated_at_utc` là thời điểm trạng thái được sửa ở nguồn. Ba trường này phục vụ ba câu hỏi khác nhau:

- *Đơn xảy ra khi nào?* → `ordered_at_utc`.
- *Dữ liệu đến pipeline muộn bao lâu?* → `ingested_at_utc - ordered_at_utc`.
- *Bản cập nhật nào đại diện trạng thái mới nhất?* → `updated_at_utc`, kết hợp thứ tự sự kiện/phiên bản nguồn nếu có để xử lý tie.

**Ngày nghiệp vụ:** `business_date` lấy từ thời điểm UTC sau khi chuyển sang `Asia/Ho_Chi_Minh`. Ví dụ `2026-12-15T18:30:00Z` tương ứng **01:30 ngày 16/12/2026 ở Việt Nam**, nên `business_date = 2026-12-16`. Nếu cắt ngày trực tiếp theo UTC sẽ đếm nhầm đơn sang ngày 15.

**Đơn vị và công thức:** `order_amount_vnd` dùng VND, đã trừ giảm giá, chưa trừ hoàn tiền. Không đặt tên `revenue` khi ý nghĩa thực chỉ là số tiền đặt hàng; consumer cần chỉ số doanh thu thuần phải kết hợp thêm nghiệp vụ hoàn tiền và điều kiện ghi nhận phù hợp.

### 4.2. Domain, vòng đời và trường hợp ngoại lệ

Kiểu `STRING` của trạng thái cho phép vô số giá trị; hợp đồng buộc giá trị thuộc domain đã định nghĩa. Nhưng **enum** vẫn chưa đủ nếu logic phụ thuộc trạng thái:

| Điều kiện | Đúng | Sai |
| --- | --- | --- |
| `order_status` thuộc CREATED, PAID, CANCELLED | PAID | SHIPPED ở contract v1.0.0 |
| `order_amount_vnd >= 0` | 125000.00 | -20000.00 |
| CANCELLED có thời gian hủy không trước thời gian tạo | Hủy lúc 10:00, tạo lúc 09:00 | Hủy lúc 08:00, tạo lúc 09:00 |
| CREATED/PAID không có `cancelled_at_utc` | `NULL` | Có timestamp hủy |
| `business_date` khớp ngày địa phương | UTC 18:30 → ngày sau ở Việt Nam | Giữ nguyên ngày UTC |

Các trường hợp ngoại lệ phải được bàn với owner. Chẳng hạn nếu nghiệp vụ cho phép hủy sau thanh toán và lưu thêm `refund_status`, cần một hợp đồng mở rộng; không tự bổ sung trạng thái hoặc cách tính cho “đủ dùng”.

### 4.3. Ngữ nghĩa dùng chung cần gắn với glossary

Trong catalog, mô tả của `order_amount_vnd` nên liên kết tới glossary về **giá trị đơn hàng** và nêu rõ khác **doanh thu thuần**. Khi đổi định nghĩa, thay đổi đó cần qua phê duyệt như thay schema, vì báo cáo có thể sai dù kiểu dữ liệu không đổi. Đối với cột nhạy cảm, khai báo classification ở mức bảng/cột để công cụ điều khiển truy cập có thể thực hiện masking, filtering và audit.

## 5. Khóa và các loại quan hệ toàn vẹn

### 5.1. Khóa chính và tính duy nhất

Trong ví dụ, **khóa logic** là `order_id`; mỗi giá trị phải có đúng một bản ghi trong phiên bản bảng được công bố. Kiểm tra cả `NOT NULL`, **không rỗng** và **UNIQUE**.

~~~sql
-- Truy vấn phải trả về 0 dòng nếu hợp đồng khóa được thỏa mãn.
SELECT order_id, COUNT(*) AS occurrences
FROM lakehouse.prod.silver.orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Nếu `order_id = NULL`, `GROUP BY` có thể gom các bản ghi đó lại; tuy nhiên **một dòng NULL duy nhất vẫn không phải khóa hợp lệ**, vì vậy phải có test riêng cho `NOT NULL`. Không đồng nhất `PRIMARY KEY` khai báo trong catalog với ràng buộc **được database cưỡng chế**: nhiều bảng lakehouse định dạng mở hoặc query engine chỉ lưu metadata khóa, không bảo đảm từ chối INSERT trùng.

Với bảng snapshot lịch sử, khóa có thể là **(`order_id`, `valid_from_utc`)** hoặc mã phiên bản bản ghi; ngoài UNIQUE còn phải kiểm tra khoảng thời gian hiệu lực không chồng nhau. Đó là một hợp đồng khác với bảng current-state đang học.

### 5.2. Khóa ngoại và dữ liệu đến muộn

`customer_id` tham chiếu `lakehouse.prod.silver.customers.customer_id`. Cần xét:

1. **Quan hệ logic:** giá trị phải tồn tại ở bảng khách hàng tại phạm vi dữ liệu đã được chốt.
2. **Thứ tự cập nhật:** nếu đơn hàng đến trước event tạo khách hàng, kiểm tra tham chiếu ngay lập tức có thể báo lỗi giả.
3. **Đường xử lý:** đợi snapshot khách hàng sẵn sàng, dùng cửa sổ chờ có giới hạn hoặc cách ly bản ghi; không tùy tiện tạo “khách hàng giả” để qua test.

~~~sql
-- Chạy sau khi cả hai snapshot đã sẵn sàng trong cùng kỳ kiểm tra.
SELECT o.order_id, o.customer_id
FROM lakehouse.prod.silver.orders AS o
LEFT JOIN lakehouse.prod.silver.customers AS c
  ON o.customer_id = c.customer_id
WHERE c.customer_id IS NULL;
~~~

Query phải trả 0 dòng đối với các bản ghi đã đến hạn đối soát. Nếu hệ thống cho phép late-arriving dimensions, **điều kiện “đến hạn” phải được ghi cụ thể** trong hợp đồng/kiểm thử: watermark nào, cửa sổ bao lâu, ai chịu trách nhiệm sửa. Chỉ dựa trên một `LEFT JOIN` thời điểm bất kỳ là chưa đủ.

### 5.3. Khóa tự nhiên, khóa thay thế và CDC

**Business/natural key** như `order_id` có nghĩa bên ngoài pipeline; **surrogate key** như `order_sk` thường phát sinh trong kho dữ liệu phục vụ JOIN/slowly changing dimensions. Việc thêm surrogate key không làm mất nghĩa duy nhất của `order_id` ở bảng trạng thái hiện tại.

Với CDC hoặc event stream, cùng một đơn có thể phát nhiều event. Pipeline phải chọn đúng bản cập nhật mới nhất bằng `updated_at_utc` cùng **sequence/offset/event ID** đáng tin khi timestamp bằng nhau, tránh chọn ngẫu nhiên. Khi deduplicate, nên ghi lại nguồn, số lượng event gộp và những trường hợp xung đột để tra soát.

## 6. Phân loại quy tắc bắt buộc và cách kiểm tra

Một contract tốt ghi rõ **điều kiện**, **phạm vi**, **mức nghiêm trọng**, **thời điểm đánh giá**, **hành động khi sai** và **bằng chứng thực thi**.

| Loại quy tắc | Ví dụ | Kiểm tra ở đâu? |
| --- | --- | --- |
| **Schema/type** | Có đủ các trường bắt buộc; số tiền DECIMAL(18,2) | Schema registry, validator đầu vào, engine/dbt contract |
| **Completeness** | `order_id`, `customer_id`, `ordered_at_utc` không null/rỗng | Hàng nhập và bảng staging |
| **Domain/range** | Status trong enum; tiền không âm | Validator theo dòng, SQL/Spark tests |
| **Cross-field** | CANCELLED bắt buộc có timestamp hủy phù hợp | SQL/Spark expression |
| **Uniqueness/grain** | Một `order_id` một dòng | Test toàn tập sau dedup/merge |
| **Referential integrity** | `customer_id` tồn tại trong snapshot khách hàng phù hợp | Kiểm tra nhiều bảng sau đồng bộ |
| **Temporal** | `business_date` đúng timezone; `updated_at_utc >= ordered_at_utc` | Test biến đổi, test cột |
| **Freshness/availability** | Bản D-1 xuất hiện trước 07:00 ngày D | Sự kiện publish, orchestrator, quan sát độ trễ |
| **Semantic stability** | “Giá trị đơn” giữ cùng cách tính sau deploy | Golden examples, consumer tests, đối chiếu định nghĩa |
| **Governance/security** | `customer_id` phân loại Confidential và truy cập đúng policy | Catalog, IAM/query engine, kiểm thử quyền |

Không phải loại nào cũng biểu diễn bằng một biểu thức `CHECK`. Ví dụ freshness cần đo thời gian công bố và thời điểm dữ liệu; bảo mật cần kiểm tra đường truy cập; quy tắc kinh doanh cần owner ký xác nhận.

### 6.1. Các phép kiểm tra SQL cơ bản

Trước tiên kiểm tra null, dữ liệu rỗng, domain, khoảng giá trị và điều kiện chéo cột. Cú pháp minh họa dưới đây dùng SQL phổ biến; tên hàm, xử lý timestamp và kiểu dữ liệu cần điều chỉnh theo engine.

~~~sql
-- Vi phạm theo từng bản ghi. Kết quả hợp lệ: 0 dòng.
SELECT *
FROM lakehouse.prod.silver.orders
WHERE order_id IS NULL
   OR TRIM(order_id) = ''
   OR customer_id IS NULL
   OR TRIM(customer_id) = ''
   OR ordered_at_utc IS NULL
   OR business_date IS NULL
   OR order_status IS NULL
   OR order_status NOT IN ('CREATED', 'PAID', 'CANCELLED')
   OR order_amount_vnd IS NULL
   OR order_amount_vnd < 0
   OR updated_at_utc IS NULL
   OR updated_at_utc < ordered_at_utc
   OR ingested_at_utc IS NULL
   OR source_system IS NULL
   OR source_system NOT IN ('app', 'backoffice')
   OR (
       order_status = 'CANCELLED'
       AND (
           cancelled_at_utc IS NULL
           OR cancelled_at_utc < ordered_at_utc
       )
   )
   OR (
       order_status <> 'CANCELLED'
       AND cancelled_at_utc IS NOT NULL
   );
~~~

**Lưu ý về logic ba giá trị trong SQL:** `NULL` không luôn khiến `WHERE condition` trở thành `TRUE`. Do đó test phải có các vế `IS NULL` tường minh. Nếu muốn xác nhận `business_date`, thêm phép chuyển UTC → ngày địa phương đúng với kiểu timestamp và timezone của engine.

Ví dụ **Spark SQL** khi cột `ordered_at_utc` đã được chuẩn hóa thành timestamp biểu diễn UTC **và session timezone đặt UTC**:

~~~sql
-- Điều kiện giả định: session timezone = UTC;
-- kiểm thử trên mẫu gần nửa đêm để tránh sai ngày.
SELECT order_id, ordered_at_utc, business_date
FROM lakehouse.prod.silver.orders
WHERE business_date IS NULL
   OR business_date <>
      TO_DATE(FROM_UTC_TIMESTAMP(ordered_at_utc, 'Asia/Ho_Chi_Minh'));
~~~

Đối với Spark TIMESTAMP_LTZ/TIMESTAMP_NTZ, parsing input có offset, session timezone và phép chuyển múi giờ có ảnh hưởng khác nhau. Hãy chuẩn hóa kiểu timestamp ở đầu pipeline, cố định session timezone trong job và dùng test dữ liệu tại ranh giới ngày để xác nhận không dịch UTC hai lần.

### 6.2. Kiểm tra phát hành theo batch

Giả sử một batch nhận **100.000 dòng**, có **40 dòng** không đạt quy tắc hàng và bị cách ly, không có lỗi khóa hay tham chiếu sau đối soát. Tỷ lệ quarantine:

\[
\frac{40}{100\,000} = 0{,}0004 = 0{,}04\%.
\]

Với ngưỡng minh họa **0,1%**, batch chưa vượt ngưỡng cảnh báo chặn toàn batch; **40 dòng lỗi vẫn không được phát hành**. Nếu có **150 dòng lỗi**, tỷ lệ là **0,15%**, vượt ngưỡng, phải chặn phát hành và thông báo producer theo policy ví dụ. Nếu xuất hiện lỗi khiến toàn bộ bảng sai grain hoặc cách tính tiền sai hệ thống, vẫn cần chặn dù số dòng đếm được ít: mức nghiêm trọng không chỉ phụ thuộc tỷ lệ.

Một bản ghi kiểm tra nên lưu `contract_id`, `contract_version`, `batch_id`, `test_id`, số dòng kiểm tra, số dòng sai, mức nghiêm trọng, timestamp, đường dẫn bằng chứng và quyết định publish/block/quarantine. Tránh ghi nguyên dữ liệu cá nhân hoặc bí mật vào log.

### 6.3. Ánh xạ vào dbt và Spark

Với model dbt, có thể mô tả cột và bật **model contract** cho những adapter/version hỗ trợ:

~~~yaml
# Minh họa cấu hình dbt; cú pháp/khả năng enforce tùy phiên bản và adapter.
version: 2
models:
  - name: orders
    description: Trang thai hien tai cua moi don hang
    config:
      contract:
        enforced: true
    columns:
      - name: order_id
        data_type: string
        constraints:
          - type: not_null
        data_tests:
          - not_null
          - unique
      - name: order_status
        data_type: string
        data_tests:
          - not_null
          - accepted_values:
              arguments:
                values: ["CREATED", "PAID", "CANCELLED"]
      - name: order_amount_vnd
        data_type: decimal(18,2)
        data_tests:
          - not_null
      - name: business_date
        data_type: date
        data_tests:
          - not_null
~~~

**Giới hạn quan trọng:** `contract.enforced: true` trong dbt chủ yếu kiểm tra sự khớp cột và kiểu khi xây dựng model, với khả năng triển khai constraint khác nhau tùy adapter. Không coi điều đó tương đương tự động cưỡng chế mọi `unique`, `accepted_values`, quan hệ khóa ngoại hay quy tắc kinh doanh. Các `data_tests` chạy ở bước kiểm tra riêng; điều kiện cross-field/range, date conversion và referential integrity phải bổ sung test phù hợp. Cách viết `accepted_values.arguments` cũng phụ thuộc phiên bản dbt; cần đối chiếu cú pháp với phiên bản dự án.

Với **Spark batch/Structured Streaming**, có thể dùng quy trình:

1. Parse và xác nhận schema đầu vào, không ép kiểu sai thành null rồi bỏ qua lặng lẽ.
2. Chuẩn hóa timezone, mã trạng thái, đơn vị, định danh và timestamp; gắn mã nguồn/batch.
3. Kiểm tra các bất biến theo dòng bằng biểu thức Spark; đưa dòng lỗi vào quarantine kèm mã vi phạm.
4. Gom cập nhật theo `order_id` với thứ tự sự kiện tin cậy; chạy test **UNIQUE** trên ảnh chụp dữ liệu sẽ công bố.
5. Khi snapshot dimension đã chốt, kiểm tra quan hệ `customer_id`; xem xét late arrival đúng policy.
6. Chỉ promote staging → bảng Silver được consumer đọc khi các quality gates đạt; gửi kết quả tới orchestrator, catalog và hệ thống cảnh báo.

Một batch thành công về mặt thực thi Spark **chưa chắc** đạt contract. Tín hiệu job success và contract validation success cần là hai điều kiện riêng của bước phát hành.

## 7. Thiết kế cổng kiểm tra trong pipeline DataOps

~~~mermaid
flowchart TD
    A["Dữ liệu nguồn / CDC / batch"] --> B["Kiểm tra schema & parse"]
    B --> C["Chuẩn hóa và xác minh quy tắc từng dòng"]
    C --> D{"Bản ghi hợp lệ?"}
    D -->|Không| E["Quarantine + mã lỗi + audit"]
    D -->|Có| F["Staging / dedup theo order_id"]
    E --> G["Tính ngưỡng lỗi trên batch"]
    F --> H["Kiểm tra UNIQUE, FK, thời gian, semantics"]
    G --> I{"Quality gate đạt?"}
    H --> I
    I -->|Không| J["Chặn publish + cảnh báo owner"]
    I -->|Có| K["Publish phiên bản bảng được chấp nhận"]
    K --> L["Cập nhật catalog, lineage, metrics"]
    J --> M["Sửa nguồn / replay / tái kiểm tra"]
    M --> B
~~~

**Thời điểm kiểm tra có ý nghĩa:** schema check nên diễn ra càng gần đầu vào càng tốt; uniqueness và FK cần đánh giá trên tập dữ liệu đã chuẩn hóa và đồng bộ; freshness cần quan sát tại cổng công bố. Nếu mô hình vừa đọc vừa ghi vào bảng mà consumer đang query, bước kiểm tra cuối phải bảo đảm không có trạng thái trung gian sai đang lộ ra. Có thể dùng staging + atomic swap/transaction/phiên bản snapshot tùy khả năng engine và định dạng bảng.

Phân biệt ba quyết định:

- **Quarantine:** cách ly những dòng riêng lẻ sai; có lý do và khả năng sửa/replay; không làm chúng xuất hiện như bản ghi hợp lệ.
- **Block publication:** ngừng công bố phiên bản mới khi quy tắc toàn tập hoặc ngưỡng đã bị vi phạm. Consumer có thể tiếp tục đọc snapshot hợp lệ trước đó **nếu chính sách cho phép** và phải thấy cảnh báo stale.
- **Warn:** dùng với tín hiệu không bắt buộc (ví dụ mô tả bổ sung chưa đầy đủ), không dùng để lặng lẽ bỏ qua bất biến bắt buộc.

### 7.1. Contract phải gắn vào điểm kiểm soát thay đổi

Trong CI/CD DataOps, một pull request thay đổi source schema, dbt model hoặc Spark transformation cần:

1. Parse/validate chính tệp contract và so sánh với phiên bản đang công bố.
2. Chạy **compatibility check** dựa trên các trường và ngữ nghĩa mà consumer phụ thuộc.
3. Chạy test trên dữ liệu mẫu có ca hợp lệ, ca null, trùng khóa, giá trị biên và dữ liệu đến muộn.
4. Yêu cầu owner/consumer phê duyệt nếu có thay đổi phá vỡ cam kết.
5. Sau deploy, đo quality, freshness và phát cảnh báo khi không còn đáp ứng; cập nhật metadata/lineage trong catalog.

Không phụ thuộc vào việc người vận hành nhớ chạy test thủ công. Nếu phần kiểm tra bắt buộc không chạy hoặc không có kết quả do lỗi hệ thống, trạng thái nên là **unknown/failed gate**, không tự gán PASS.

## 8. Thay đổi schema và ngữ nghĩa mà không phá consumer

Data contract nên có **version**, lịch sử thay đổi và quy tắc tương thích. Một quy ước thường dùng là **semantic versioning**:

| Thay đổi dự kiến | Tác động có thể có | Cách xử lý |
| --- | --- | --- |
| Thêm cột nullable, consumer bỏ qua cột chưa biết | Thường tương thích về phía đọc bảng | Có thể tăng MINOR, nhưng xác minh consumer có kiểm tra schema exact hay không |
| Bổ sung mô tả hoặc sửa lỗi chính tả không đổi ý nghĩa | Không đổi dữ liệu hay ràng buộc | PATCH nếu quy ước nội bộ cho phép |
| Đổi tên/xóa `order_id` | Phá khóa và truy vấn đang dùng | MAJOR; chuẩn bị migration, duy trì bản cũ có thời hạn |
| Đổi `order_amount_vnd` từ “trước hoàn” thành “sau hoàn” | Phá ý nghĩa dù kiểu DECIMAL không đổi | MAJOR hoặc xuất bản chỉ tiêu mới kèm giao tiếp rõ ràng |
| Thêm giá trị `PARTIALLY_PAID` vào status | Consumer xử lý `CASE` có thể thiếu nhánh | Xem là potentially breaking; phối hợp consumer, test và version |
| Tăng precision DECIMAL(18,2) → DECIMAL(20,2) | Phụ thuộc engine/serializer và consumer | Kiểm tra tương thích thực tế trước khi đánh dấu MINOR |
| Thay đổi múi giờ tính `business_date` | Dịch ngày thống kê tại ranh giới | Breaking về ngữ nghĩa; cần migrate/đối chiếu |

Không có bảng quy tắc nào bảo đảm **backward compatibility** cho mọi nền tảng. Với Avro/Protobuf/JSON Schema của event stream, các chế độ backward/forward/full và giá trị mặc định cần được xác minh bằng công cụ schema registry cụ thể; với bảng SQL/lakehouse, phải kiểm tra trực tiếp dbt model, SQL downstream và logic BI.

### 8.1. Quy trình thay đổi có kiểm soát

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant C as Consumer
    participant CI as CI / Contract tests
    participant D as Data platform
    P->>C: Đề xuất thay đổi & tác động
    P->>CI: Contract mới + dữ liệu mẫu
    CI-->>P: Kết quả schema / semantic / consumer tests
    C-->>P: Xác nhận hoặc yêu cầu điều chỉnh
    P->>D: Phát hành phiên bản được phê duyệt
    D-->>C: Thông báo version, hạn dùng bản cũ
    D->>D: Theo dõi contract violations
~~~

Với thay đổi breaking, chiến lược an toàn thường là **expand → migrate → contract**: công bố song song schema/field mới, hỗ trợ consumer chuyển đổi và xác nhận, sau đó mới bỏ đường cũ theo thời hạn đã thống nhất. Khi sửa dữ liệu lịch sử (backfill), phải nêu rõ phần thời gian bị ảnh hưởng và cách consumer xác định phiên bản dữ liệu đã nhận.

## 9. Ví dụ kết hợp: ba bản ghi và cách đánh giá

Xét ba bản ghi đã parse theo schema, với thời điểm UTC:

| Bản ghi | `order_id` | `order_status` | `order_amount_vnd` | `ordered_at_utc` | `business_date` | `cancelled_at_utc` |
| --- | --- | --- | ---: | --- | --- | --- |
| A | O-101 | PAID | 150000.00 | 2026-12-15 18:30Z | 2026-12-16 | NULL |
| B | O-102 | CANCELLED | 80000.00 | 2026-12-15 08:00Z | 2026-12-15 | NULL |
| C | O-101 | PAID | 150000.00 | 2026-12-15 18:30Z | 2026-12-16 | NULL |

Giả sử các trường còn lại (`customer_id`, `updated_at_utc`, `ingested_at_utc`, `source_system`) đều hợp lệ và phép đối soát khách hàng đã đạt.

**Phân tích:**

- A thỏa ví dụ kiểm tra từng dòng; ngày nghiệp vụ đúng vì UTC 18:30 là 01:30 ngày kế tiếp tại Việt Nam.
- B vi phạm **điều kiện chéo cột**: trạng thái CANCELLED nhưng không có thời gian hủy.
- C giống A về `order_id`; nếu cả A và C đều nằm trong snapshot cuối, chúng vi phạm **UNIQUE(order_id)** dù từng dòng riêng lẻ không sai. Pipeline phải xác minh chúng là event lặp có thể dedup an toàn hay là hai bản ghi mâu thuẫn cần điều tra.

Nếu C là event phát lại với cùng event ID và cùng phiên bản nguồn, có thể bỏ bản lặp một cách xác định trước khi publish. Nếu A và C mang giá trị khác nhau nhưng không có sequence đáng tin, không nên tùy ý giữ “dòng cuối được đọc”; phải xử lý xung đột theo chính sách dữ liệu.

### 9.1. Những thông tin contract giúp trả lời khi có lỗi

| Khi xảy ra | Thông tin cần tra | Hành động |
| --- | --- | --- |
| Consumer thấy số đơn bị nhân đôi | Grain, khóa, batch/version, kết quả unique check | Đối soát event và snapshot, chặn bản không đạt |
| Lệch số lượng đơn theo ngày | Business timezone, cách parse UTC, dữ liệu đến muộn | Kiểm tra ranh giới ngày, correction window và backfill |
| Xuất hiện trạng thái mới | Accepted values, version policy, consumer dependency | Đánh giá breaking change, cập nhật hợp đồng và test |
| Nhiều `customer_id` thiếu tham chiếu | FK readiness, watermark, ngày chốt hai bảng | Khoanh vùng late dimension hoặc lỗi đồng bộ nguồn |
| Pipeline chạy thành công nhưng bảng chưa đúng giờ | Delivery SLA, thời điểm publish, orchestration metrics | Đánh dấu breach và cảnh báo theo owner/SLO |

## 10. Checklist trước khi công bố một hợp đồng dữ liệu

Một hợp đồng nên được coi là đủ điều kiện triển khai khi trả lời **có** cho các câu hỏi sau:

1. **Danh tính và trách nhiệm:** tài sản nào, môi trường nào, producer/owner/consumer là ai, nơi đọc định nghĩa chính thức ở đâu?
2. **Độ hạt:** một dòng biểu diễn gì, khóa nào định danh, xử lý event trùng và cập nhật muộn thế nào?
3. **Schema:** trường nào bắt buộc, nullable, có default, cần precision/scale/timezone nào?
4. **Ý nghĩa:** đơn vị, công thức, ngày nghiệp vụ, enum, hạn chế và các trường hợp ngoại lệ đã được xác nhận?
5. **Toàn vẹn:** có test null, nonblank, range, conditional, uniqueness, FK và quality gate thích hợp?
6. **Vận hành:** thời gian publish, cửa sổ chốt/sửa dữ liệu, cách quarantine, block, retry và audit có rõ?
7. **Tương thích:** version và thay đổi breaking được kiểm tra với consumer trước khi deploy?
8. **Bảo mật:** classification và quyền truy cập được thực thi tại nền tảng lưu trữ/truy vấn, không chỉ hiện trên catalog?

## 11. Bài tập thực hành và gợi ý tự đối chiếu

**Bối cảnh.** Nhóm Data Engineering dùng Spark để xử lý event đơn hàng theo lô; dbt tạo các bảng Silver/Gold và orchestrator điều phối theo ngày. Consumer xây dashboard số đơn và tổng giá trị đơn đã thanh toán. Bảng Silver dự kiến có các cột trong mục 2, mỗi `order_id` là một dòng trạng thái hiện tại. Ngày kinh doanh dùng **Asia/Ho_Chi_Minh**, đơn vị tiền **VND**, các trạng thái cho phép là CREATED, PAID, CANCELLED.

**Yêu cầu:**

1. Viết khai báo ngắn cho `order_id`, `business_date`, `order_status`, `order_amount_vnd` và `cancelled_at_utc`: kiểu, nullability và ý nghĩa.
2. Xác định một khóa logic, hai quy tắc từng dòng, một quy tắc chéo cột, một quy tắc toàn bảng và một quy tắc quan hệ với bảng khách hàng.
3. Với event tạo đơn tại `2026-12-15T18:30:00Z`, xác định `business_date`. Giải thích tại sao lấy ngày trực tiếp từ UTC là sai trong ví dụ này.
4. Giả sử có **200.000 dòng đầu vào**, **250 dòng** sai bắt buộc được quarantine. Tính tỷ lệ lỗi và quyết định có chặn phát hành toàn batch với ngưỡng **0,1%** ở mục 3 hay không. Nêu rõ dòng sai có được xuất bản không.
5. Producer muốn bổ sung trạng thái `PARTIALLY_PAID` nhưng chưa hỏi consumer. Đề xuất những bước kiểm tra và xử lý phiên bản trước deploy.

**Gợi ý tự đối chiếu (đọc sau khi làm):**

- `order_id` không null/không trắng/duy nhất; `business_date` DATE không null sinh theo ngày Việt Nam; `order_status` STRING có enum; `order_amount_vnd` DECIMAL(18,2) không âm, sau giảm giá trước hoàn; `cancelled_at_utc` TIMESTAMP nullable nhưng bắt buộc khi CANCELLED.
- Quy tắc từng dòng có thể là `order_amount_vnd >= 0` và `order_status IN (...)`; quy tắc chéo cột là thời gian hủy; toàn bảng `UNIQUE(order_id)`; quan hệ là `customer_id` phải xuất hiện ở snapshot `silver.customers` phù hợp.
- `2026-12-15 18:30Z` = **2026-12-16 01:30** tại Asia/Ho_Chi_Minh; vậy `business_date = 2026-12-16`.
- `250/200000 = 0,00125 = 0,125%`, lớn hơn **0,1%**: chặn phát hành theo quality gate minh họa. Các dòng bị quarantine **không bao giờ** được đưa vào bản công bố như dòng hợp lệ.
- Bổ sung enum có thể phá `CASE` trong BI và test downstream. Producer nên nâng phiên bản phù hợp, kiểm tra compatibility, thông báo và lấy xác nhận consumer, cập nhật test và thực hiện migration nếu cần.

**Điểm cần ghi nhớ:** schema mô tả dữ liệu trông như thế nào; ngữ nghĩa giải thích nó có nghĩa gì; grain và khóa bảo đảm một hàng đại diện đúng một thực thể; các quy tắc bắt buộc cho phép máy phát hiện vi phạm. Khi được kiểm tra ngay trong Spark/dbt và cổng DataOps, data contract trở thành cam kết vận hành có bằng chứng, giúp kho dữ liệu và lakehouse ổn định khi producer và consumer cùng thay đổi.
