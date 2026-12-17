# Thống nhất hợp đồng dữ liệu và thông báo thay đổi cấu trúc

## Mục tiêu bài học

Trong một hệ thống **Business Intelligence (BI)**, nguồn dữ liệu có thể đến từ ERP, CRM, hệ thống bán hàng, tệp Excel, API hoặc kho dữ liệu. Nếu bên cung cấp đổi tên cột, kiểu dữ liệu, ý nghĩa chỉ số hay thời gian cập nhật mà không thông báo, báo cáo có thể lỗi ngay lập tức — hoặc nguy hiểm hơn, vẫn chạy nhưng đưa ra **số liệu sai**.

Bài học thuộc chủ đề **Nguồn dữ liệu** và tập trung vào hai năng lực liên quan chặt chẽ:

1. **Hợp đồng dữ liệu (data contract):** Thống nhất kỳ vọng giữa bên cung cấp và bên sử dụng về cấu trúc, ý nghĩa, chất lượng, thời điểm cung cấp và cách thay đổi dữ liệu.
2. **Thông báo thay đổi cấu trúc (schema change notification):** Phát hiện, đánh giá tác động, thông báo, kiểm thử và chuyển đổi khi giao diện dữ liệu được sửa.

Sau bài này, bạn có thể:

- Diễn giải các thành phần bắt buộc của hợp đồng dữ liệu cho một nguồn phục vụ báo cáo.
- Phân biệt thay đổi tương thích có điều kiện với thay đổi phá vỡ hợp đồng; nhận ra cả thay đổi **ngữ nghĩa** dù tên cột không đổi.
- Thiết kế thông báo thay đổi có người chịu trách nhiệm, thời hạn, mức độ tác động và kế hoạch chuyển đổi.
- Đặt kiểm tra tự động và đối soát KPI trước/sau thay đổi để bảo vệ Excel, Power BI, Tableau và Looker.
- Phản ứng có hệ thống với thay đổi khẩn cấp mà vẫn truy vết được phiên bản và số liệu.

> **Phạm vi:** Tên nguồn, bảng dữ liệu, trường, số tiền, lịch và người chịu trách nhiệm trong các ví dụ dưới đây đều **giả định phục vụ học tập**. Không coi chúng là dữ liệu hay quy định thực tế của doanh nghiệp.

## 1. Vấn đề kinh doanh: một thay đổi ở nguồn, nhiều báo cáo bị ảnh hưởng

Hãy tưởng tượng nhóm bán hàng vận hành bảng dữ liệu đơn hàng **sales_orders**. Nhóm BI dùng bảng này để tính doanh thu đặt hàng theo kênh và xây dashboard cho giám đốc kinh doanh.

Một ngày, nhóm vận hành đổi:

- Tên cột **net_amount_vnd** thành **order_total_vnd**.
- Trường **order_status** bổ sung trạng thái **PARTIALLY_REFUNDED**.
- Luồng đồng bộ từ mỗi giờ thành một lần/ngày.

Các tác động có thể khác nhau:

- Một truy vấn SQL hoặc bước Power Query tham chiếu **net_amount_vnd** sẽ không còn tìm thấy cột.
- Dashboard chỉ tính **CONFIRMED** có thể bỏ sót các đơn bị hoàn một phần; kết quả phụ thuộc định nghĩa KPI được phê duyệt.
- Báo cáo cập nhật chậm hơn khiến quản lý ra quyết định dựa vào dữ liệu cũ, dù biểu đồ vẫn hiển thị bình thường.

**Vấn đề gốc** không chỉ là thay đổi kỹ thuật. Đó là việc **giao diện dữ liệu và kỳ vọng nghiệp vụ không được quản lý cùng nhau**.

## 2. Hợp đồng dữ liệu là gì?

**Hợp đồng dữ liệu** là một thỏa thuận có thể đọc, kiểm thử và quản lý phiên bản giữa **bên xuất bản dữ liệu** và **bên sử dụng dữ liệu**. Hợp đồng mô tả bên cung cấp cam kết điều gì, bên sử dụng được phép kỳ vọng điều gì, ai chịu trách nhiệm và cách xử lý khi cam kết thay đổi.

Một hợp đồng tốt trả lời:

- **Đây là dữ liệu gì?** Tên, mục đích, phạm vi, nguồn chuẩn, địa chỉ truy cập.
- **Một dòng biểu thị gì?** Độ hạt dữ liệu (**grain**) và khóa định danh.
- **Các cột có nghĩa gì?** Kiểu dữ liệu, đơn vị, khả năng nhận giá trị rỗng, danh mục giá trị, điều kiện lọc.
- **Số liệu được cập nhật thế nào?** Full snapshot, append hay upsert; tần suất; độ trễ; xử lý sửa bản ghi cũ.
- **Chất lượng phải đạt mức nào?** Tính duy nhất, đầy đủ, hợp lệ, đối soát và ngưỡng cảnh báo.
- **Ai được xem và sử dụng?** Quyền truy cập, phân loại dữ liệu nhạy cảm, yêu cầu ẩn hoặc tổng hợp.
- **Đổi dữ liệu ra sao?** Chính sách phiên bản, cảnh báo trước, thử nghiệm, thời gian hỗ trợ phiên bản cũ, đầu mối xử lý sự cố.

Có thể biểu diễn quan hệ giữa các bên như sau:

~~~mermaid
flowchart LR
    S["Hệ thống nghiệp vụ / Nguồn"] --> P["Nhà cung cấp dữ liệu"]
    P --> C["Hợp đồng dữ liệu: schema + semantics + quality + delivery"]
    C --> M["Bảng/mô hình chuẩn BI"]
    M --> R["Báo cáo Excel / Power BI / Tableau / Looker"]
    C --> V["Kiểm thử & giám sát"]
    V --> N["Cảnh báo / xử lý sự cố"]
    N --> P
~~~

**Hợp đồng dữ liệu không đồng nghĩa với sơ đồ bảng SQL.** Sơ đồ chỉ phản ánh một phần cấu trúc. Hợp đồng còn cần ngữ nghĩa nghiệp vụ, chất lượng, lịch cung cấp và trách nhiệm thay đổi. Ngược lại, tài liệu mô tả suông mà không có người sở hữu hoặc kiểm tra thực thi cũng khó bảo vệ hệ thống báo cáo.

### Phân biệt một số khái niệm gần nhau

| Khái niệm | Vai trò |
|---|---|
| **Schema** | Tên trường, kiểu dữ liệu, cấu trúc bảng/JSON và ràng buộc kỹ thuật. |
| **Data dictionary** | Giải thích ý nghĩa từng trường, đơn vị, danh mục giá trị và ví dụ. |
| **Data contract** | Thỏa thuận về schema, ngữ nghĩa, chất lượng, cung cấp, sở hữu và thay đổi. |
| **Data catalog** | Giúp tìm, mô tả, phân loại và khám phá tài sản dữ liệu; có thể trỏ tới hợp đồng. |
| **Data lineage** | Cho thấy dữ liệu đi từ nguồn nào qua biến đổi nào đến KPI/báo cáo nào. |
| **Service level objective (SLO)** | Mục tiêu đo được như độ mới, khả dụng hoặc chất lượng dữ liệu. |
| **Schema registry** | Công cụ quản lý/kiểm tra schema và quy tắc tương thích, nếu kiến trúc có dùng. |

Những thành phần này có thể tích hợp, nhưng không thay thế hoàn toàn cho nhau.

## 3. Những thành phần cần có của hợp đồng dữ liệu

### 3.1. Định danh và phạm vi

Mỗi hợp đồng nên xác định **dataset_id**, tên hiển thị, mô tả nghiệp vụ, hệ thống nguồn, môi trường áp dụng, người sở hữu nghiệp vụ và người chịu trách nhiệm kỹ thuật.

Ví dụ: **sales_orders** chứa trạng thái hiện tại của đơn bán hàng để theo dõi đơn được xác nhận. Không dùng bảng này để tự suy ra doanh thu kế toán nếu chính sách ghi nhận doanh thu sử dụng nguồn hoặc ngày ghi nhận khác.

Nên mô tả rõ dữ liệu bao gồm những chi nhánh, kênh, thị trường nào; từ thời điểm nào; có bao gồm đơn thử nghiệm, đơn hoàn trả, đơn hủy hay không.

### 3.2. Grain và khóa

**Grain** xác định mỗi hàng đại diện cho một thực thể hoặc sự kiện gì:

- **Một dòng/đơn hàng:** Có thể dùng **order_id** làm khóa duy nhất trong bảng trạng thái mới nhất.
- **Một dòng/mặt hàng trong đơn:** Cần khóa kết hợp như **order_id + line_id**.
- **Một dòng/sự kiện trạng thái:** Một đơn có nhiều lần thay đổi, cần **event_id** hoặc khóa phù hợp.
- **Một dòng/đơn hàng/ngày chụp:** Cần **order_id + snapshot_date**, không thể coi order_id duy nhất toàn bảng.

Nếu không chốt grain, JOIN có thể nhân dòng và làm tăng giả doanh thu. Kiểm tra **số dòng, số khóa phân biệt và tổng KPI** trước/sau JOIN phải dựa trên grain đã cam kết.

### 3.3. Schema và từ điển trường

Với mỗi trường, ghi tối thiểu:

| Thông tin | Ví dụ | Vì sao cần |
|---|---|---|
| Tên kỹ thuật | net_amount_vnd | Để hệ thống tham chiếu ổn định |
| Kiểu dữ liệu | DECIMAL(18,0) | Tránh lỗi ép kiểu và làm tròn tiền |
| Bắt buộc/rỗng | NOT NULL | Bảo đảm dữ liệu đầu vào cho KPI |
| Ý nghĩa | Giá trị đơn sau giảm giá, trước VAT và không gồm phí giao hàng | Tránh đổi nghĩa mà không phát hiện |
| Đơn vị | VND | Tránh cộng VND với nghìn VND hoặc ngoại tệ |
| Phạm vi giá trị | Giá trị >= 0 trong ví dụ | Phát hiện giá trị bất thường |
| Thời điểm | confirmed_at_utc ở UTC | Xác định ngày nghiệp vụ |
| Danh mục | CREATED, CONFIRMED, CANCELLED | Giúp kiểm tra logic lọc |

Không nên dùng kiểu **FLOAT** cho số tiền nếu cần phép đối soát chính xác theo đơn vị tiền. Dùng kiểu thập phân phù hợp với độ lớn và độ chính xác nghiệp vụ; với dữ liệu nhiều loại tiền cần thêm mã tiền và chính sách quy đổi.

### 3.4. Quy tắc nghiệp vụ và KPI

Một hợp đồng phải làm rõ **ý nghĩa dữ liệu nguồn**, nhưng không nhất thiết ghi tất cả công thức KPI của từng phòng ban. Chỉ số ở lớp BI vẫn cần chủ sở hữu và định nghĩa dùng chung.

Ví dụ:

- **Giá trị đơn được xác nhận** = tổng **net_amount_vnd** của bản ghi có **order_status = CONFIRMED**, theo **confirmed_at_utc** sau khi quy đổi về múi giờ báo cáo được duyệt.
- Đây **không tự động là doanh thu ghi nhận**; doanh thu kế toán có thể có quy tắc ghi nhận, thuế, hoàn trả và thời điểm riêng.
- Khi trạng thái đơn được bổ sung, người sở hữu KPI phải quyết định trạng thái nào đi vào phép tính thay vì mặc định thêm vào danh sách.

### 3.5. Chất lượng và lịch cung cấp

Các kỳ vọng cần đo được, không chỉ ghi “dữ liệu phải sạch”:

- **Uniqueness:** Mỗi **order_id** xuất hiện đúng một lần trong bảng snapshot hiện tại.
- **Completeness:** Các trường bắt buộc không null; đối với trường tùy chọn, theo dõi tỷ lệ thiếu.
- **Validity:** Số tiền đúng kiểu và miền giá trị; trạng thái nằm trong danh mục đã công bố.
- **Freshness:** Nguồn phản ánh giao dịch đến mốc nào; độ trễ tối đa cho sử dụng được là bao lâu.
- **Reconciliation:** Số đơn và tổng tiền khớp báo cáo đối soát nguồn theo cùng thời điểm, phạm vi và điều kiện lọc.
- **Availability:** Bảng hoặc điểm truy cập sẵn sàng ở thời điểm người dùng cần.
- **History:** Khi nguồn sửa trạng thái cũ, quá trình nạp dùng cơ chế nào và có thể tái hiện báo cáo đã chốt không.

Một SLO minh họa: **“Đến 07:00 giờ Việt Nam mỗi ngày, dữ liệu đã chứa các thay đổi phát sinh đến 23:59 ngày trước; nếu không đạt phải hiện cảnh báo.”** Đây chỉ là ngưỡng giả định và phải được xác nhận dựa vào SLA nguồn, thời gian xử lý và nhu cầu ra quyết định.

### 3.6. Bảo mật và truy cập

Hợp đồng nên nêu cột nào có dữ liệu cá nhân, bí mật kinh doanh, phạm vi lưu giữ và nhóm người dùng được phép truy cập. Nếu thay đổi schema bổ sung email hoặc số điện thoại khách hàng, phải đánh giá **quyền truy cập và cách ẩn dữ liệu**, kể cả khi thay đổi kỹ thuật chỉ là thêm cột.

## 4. Hợp đồng dữ liệu mẫu cho nguồn đơn hàng

Ví dụ dưới đây là **bản đặc tả minh họa**, không khẳng định tương thích với trình kiểm tra YAML cụ thể. Quy tắc cập nhật là **upsert** theo **order_id**: khi trạng thái thay đổi, bản ghi cùng khóa được cập nhật; không tạo thêm hàng lịch sử ở bảng hiện tại.

~~~yaml
dataset_id: sales_orders
contract_version: 1.0.0
purpose: Theo dõi trạng thái và giá trị đơn đặt hàng
grain: Một hàng cho trạng thái mới nhất của một order_id
primary_key:
  - order_id
delivery:
  mode: upsert
  cadence: hourly
  timezone_for_reporting: Asia/Ho_Chi_Minh
  late_data_policy: Can update existing order_id; record source_updated_at_utc
owners:
  business: Truong bo phan ban hang
  technical: Nhom quan tri nguon don hang
  consumers: [Nhom BI, Tai chinh, Van hanh]
fields:
  - name: order_id
    type: STRING
    nullable: false
    meaning: Ma don duy nhat trong pham vi dataset
  - name: order_status
    type: STRING
    nullable: false
    allowed_values: [CREATED, CONFIRMED, CANCELLED]
  - name: confirmed_at_utc
    type: TIMESTAMP
    nullable: true
    meaning: Thoi diem xac nhan; null khi chua duoc xac nhan
  - name: net_amount_vnd
    type: DECIMAL(18,0)
    nullable: false
    meaning: Gia tri don sau chiet khau; truoc VAT; khong gom phi giao
    unit: VND
    minimum: 0
  - name: source_updated_at_utc
    type: TIMESTAMP
    nullable: false
quality:
  - order_id unique and not null
  - confirmed_at_utc not null when order_status is CONFIRMED
  - net_amount_vnd nonnegative
change_policy:
  notify_consumers_before_breaking_change: true
  publish_test_dataset: true
  record_deprecation_and_cutover: true
~~~

Đặc tả này cố ý **không** đưa mã khách hàng hay dữ liệu cá nhân vào ví dụ. Trong dự án thật cần thêm địa chỉ nguồn, bảng quyền, thời gian lưu, thời điểm hiệu lực và liên kết tới bộ kiểm thử. Có thể lưu hợp đồng ở kho quản lý phiên bản để thay đổi đi qua review.

### 4.1. Hợp đồng không phải bản sao hoàn toàn của cơ sở dữ liệu

Bảng giao dịch nguồn có thể có hàng trăm cột; một **giao diện dữ liệu được công bố** cho BI chỉ cần những trường phù hợp và ổn định. Bên cung cấp có thể thay đổi bảng nội bộ nhưng giữ đầu ra hợp đồng ổn định bằng một view hoặc lớp biến đổi.

Lợi ích: bên sử dụng không phụ thuộc vào mọi thay đổi kỹ thuật nội bộ. Tuy nhiên, nếu thay đổi ở nguồn làm đổi **ý nghĩa** trường được công bố thì vẫn phải đánh giá và thông báo.

## 5. Thay đổi cấu trúc nào có thể phá vỡ báo cáo?

**Thay đổi phá vỡ hợp đồng (breaking change)** là thay đổi khiến ít nhất một bên sử dụng hợp lệ theo hợp đồng cũ không còn xử lý hoặc diễn giải dữ liệu đúng.

Không có quy tắc “chỉ cần thêm cột thì chắc chắn an toàn” cho mọi hệ thống. Tính tương thích phụ thuộc vào cách dùng: SQL liệt kê cột cụ thể, Power Query, tệp CSV theo vị trí, kiểu JSON nghiêm ngặt, hay BI tự phát hiện schema.

| Thay đổi | Mức rủi ro điển hình | Kiểm tra/biện pháp |
|---|---|---|
| Thêm cột tùy chọn, có thể null | Thường tương thích **có điều kiện** | Kiểm tra người dùng SELECT *, mapping CSV theo vị trí, cách hiển thị null |
| Thêm cột bắt buộc | Có thể phá vỡ hệ thống ghi hoặc lịch sử | Xem cơ chế điền dữ liệu cũ và trách nhiệm tạo giá trị |
| Đổi tên hoặc xóa cột | Thường phá vỡ | Tạo alias/view tương thích và thông báo di trú |
| Đổi STRING thành NUMBER | Có thể phá vỡ | Kiểm tra giá trị không chuyển đổi được và định dạng mã có số 0 đầu |
| Thay độ chính xác kiểu số | Có thể làm tròn hoặc tràn | Kiểm tra miền giá trị, công thức và đích lưu trữ |
| Thêm giá trị enum | Có thể phá vỡ logic nghiệp vụ | Kiểm tra bộ lọc, ánh xạ trạng thái, nhóm “khác” |
| Đổi timezone hoặc định dạng thời gian | Rủi ro cao | Kiểm tra ngày giáp ranh và phép nhóm kỳ |
| Đổi grain một dòng/đơn thành một dòng/mặt hàng | Phá vỡ nhiều phép tổng hợp | Phát hành dataset mới, kiểm thử số đơn và tổng tiền |
| Giữ tên nhưng đổi ý nghĩa trường | **Phá vỡ ngữ nghĩa** | Yêu cầu phê duyệt nghiệp vụ, phiên bản và định nghĩa KPI mới |
| Đổi nhịp làm mới mỗi giờ thành mỗi ngày | Phá vỡ kỳ vọng **freshness**, dù schema giữ nguyên | Đánh giá SLO, nhu cầu điều hành và thông báo |

**Ví dụ đặc biệt nguy hiểm:** Giữ nguyên tên **net_amount_vnd** nhưng từ “sau giảm giá, trước VAT” đổi thành “bao gồm VAT”. Schema có thể không báo lỗi; dashboard vẫn hiển thị nhưng tổng tiền bị thay nghĩa. Thay đổi này phải được xử lý như breaking change.

### Các chiều tương thích

Có thể xét ít nhất:

- **Backward compatibility:** Bên sử dụng theo hợp đồng cũ có còn chạy đúng với dữ liệu phiên bản mới?
- **Forward compatibility:** Bên sử dụng mới có đọc được dữ liệu phiên bản cũ nếu cần?
- **Semantic compatibility:** Cùng một tên chỉ số có còn cùng ý nghĩa và đơn vị?
- **Operational compatibility:** Thời gian cập nhật, quyền truy cập và độ khả dụng có còn đáp ứng quyết định kinh doanh?

Một kiểm tra schema tự động có thể hỗ trợ hai chiều đầu, nhưng thường **không tự chứng minh** ngữ nghĩa và nhu cầu vận hành vẫn đúng.

## 6. Phân vai và xác định bên chịu tác động

Cần có trách nhiệm rõ ràng từ lúc đề xuất đến khi kết thúc thay đổi.

| Vai trò | Trách nhiệm chính |
|---|---|
| **Data producer / owner kỹ thuật** | Quản lý schema đầu ra, cung cấp dữ liệu mẫu, cập nhật tài liệu, công bố lịch đổi |
| **Owner nghiệp vụ** | Xác nhận ngữ nghĩa trường, trạng thái, KPI và chính sách phân kỳ |
| **Data engineer / BI engineer** | Đánh giá ETL/ELT, mapping, mô hình, kiểm thử và triển khai tương thích |
| **Data analyst / report owner** | Kiểm tra KPI, bộ lọc, dashboard và nhu cầu người sử dụng cuối |
| **Consumer owner** | Xác nhận kế hoạch chuyển đổi, kiểm thử chấp nhận và người nhận thông báo |
| **Người phụ trách vận hành** | Theo dõi freshness, cảnh báo, xử lý sự cố và khả năng rollback |

Một thay đổi có thể ảnh hưởng tới nhiều lớp:

~~~mermaid
flowchart LR
    A["Bảng sales_orders"] --> B["ETL / Power Query"]
    B --> C["Mô hình dữ liệu chuẩn"]
    C --> D["KPI: giá trị đơn xác nhận"]
    D --> E["Dashboard ban giám đốc"]
    D --> F["Báo cáo Excel"]
    C --> G["Phân tích chuyên đề"]
~~~

Đánh giá tác động phải đi theo **lineage** từ nguồn qua dữ liệu trung gian đến **KPI và báo cáo cụ thể**. Đừng chỉ hỏi “bảng này dùng ở đâu?” mà bỏ qua các query trong Excel, dữ liệu export hoặc báo cáo gửi định kỳ.

Nếu chưa có công cụ lineage, có thể lập **danh sách tiêu thụ dữ liệu (consumer inventory)** thủ công: tên ứng dụng, chủ sở hữu, dataset sử dụng, chỉ số quan trọng, tần suất chạy và mức độ ảnh hưởng khi lỗi.

## 7. Quy trình quản lý thay đổi hợp đồng

### Bước 1 — Mở yêu cầu thay đổi

Ghi **change_id** duy nhất, người đề xuất, nguồn/dataset, môi trường, nguyên nhân, schema và ngữ nghĩa **trước/sau**, ngày hiệu lực mong muốn, lợi ích, phạm vi ảnh hưởng.

Không chấp thuận yêu cầu chỉ có câu “đổi tên vài trường” mà thiếu danh sách cụ thể.

### Bước 2 — Kiểm tra tác động kỹ thuật và nghiệp vụ

Lập danh sách:

- Cột/kiểu dữ liệu/ràng buộc/enum/grain bị ảnh hưởng.
- Trường có thay **đơn vị, nghĩa, múi giờ, logic bao gồm/loại trừ** không.
- Pipeline, view, bảng trung gian, metric, bảng tính, báo cáo và API downstream.
- Dashboard nào được dùng cho **quyết định có thời hạn**; giờ chạy cần bảo đảm.
- Phân quyền hoặc dữ liệu nhạy cảm mới xuất hiện.
- Điều kiện rollback và cách tái tính báo cáo đã phát hành.

Với thay đổi có ảnh hưởng KPI, cần **chủ sở hữu nghiệp vụ phê duyệt** trước khi công bố là tương thích.

### Bước 3 — Phân loại và chọn chiến lược phiên bản

Một quy ước khả thi, cần được tổ chức xác nhận:

- **PATCH:** Sửa mô tả hoặc vấn đề không làm đổi kết quả hợp đồng đã công bố.
- **MINOR:** Bổ sung có tương thích với toàn bộ consumer được hỗ trợ, ví dụ một trường optional được kiểm thử.
- **MAJOR:** Đổi không tương thích như xóa/đổi tên cột, grain hoặc ý nghĩa KPI.

Cách đánh số **major.minor.patch** gợi ý tư duy kiểm soát tương thích, nhưng **không bảo đảm** rằng mọi công cụ tự động hiểu phiên bản. Phải định nghĩa rõ điểm truy cập, thời gian hỗ trợ, quyền sử dụng bản cũ và cơ chế chọn phiên bản.

### Bước 4 — Thiết kế di trú trước khi thông báo

Với đổi tên cột, có thể dùng **giai đoạn song song**:

1. Cung cấp cột cũ và cột mới có cùng ngữ nghĩa trong thời gian chuyển tiếp.
2. Để bên sử dụng thử nghiệm và sửa tham chiếu.
3. Đối chiếu tổng số và KPI ở hai cách đọc.
4. Theo dõi consumer còn phụ thuộc cột cũ.
5. Chỉ loại bỏ cột cũ khi đã đạt điều kiện cắt chuyển được xác nhận.

Với thay đổi **ngữ nghĩa** (ví dụ thêm VAT vào số tiền), việc giữ cùng tên hoặc tạo alias đơn thuần **không đủ**. Cần cột/metric mới có định nghĩa riêng; kiểm thử số liệu và thông báo rõ rằng các kỳ báo cáo có thể không so sánh trực tiếp.

### Bước 5 — Thông báo đủ sớm cho đúng người

Thông báo nên đến **owner các hệ thống bị ảnh hưởng** qua kênh đã thống nhất (issue tracker, email/nhóm dự án, changelog, catalog), có xác nhận đã tiếp nhận. Thời gian báo trước tùy mức độ rủi ro và lịch triển khai; không tự áp một số ngày cố định nếu chưa được phê duyệt.

Nếu thay đổi khẩn cấp vì sự cố hoặc bảo mật, vẫn cần bản ghi thay đổi, liên hệ người phụ trách, hướng dẫn phục hồi và thông báo sau triển khai nếu không thể thông báo trước.

### Bước 6 — Kiểm thử và triển khai có cổng chặn

Trước khi triển khai vào production, nên kiểm tra:

- Schema khớp hợp đồng.
- Điều kiện unique, null, enum và miền giá trị.
- Dữ liệu thử có bản ghi cận ranh giới kỳ, trùng khóa, hoàn/hủy và bản ghi cập nhật muộn.
- Mô hình BI, dashboard, bộ lọc, Power Query, nguồn xuất Excel chạy không lỗi.
- Tổng KPI trước/sau khớp khi **ngữ nghĩa được cam kết giữ nguyên**.
- Phân quyền, lịch làm mới và cảnh báo độ trễ hoạt động.
- Phương án rollback khả thi hoặc đã có biện pháp bù.

Không dùng điều kiện “job chạy thành công” làm bằng chứng duy nhất: biểu đồ vẫn có thể bị thiếu kênh hoặc sai giá trị.

### Bước 7 — Giám sát, xác nhận và đóng thay đổi

Sau cắt chuyển:

- Theo dõi lỗi pipeline và truy vấn.
- So sánh số dòng, null rate, tổng KPI và thời gian làm mới với mức nền.
- Yêu cầu consumer trọng yếu **xác nhận đã kiểm tra**.
- Lưu lại phiên bản hợp đồng, thời điểm hiệu lực, người phê duyệt và kết quả kiểm thử.
- Chỉ xóa giao diện cũ sau khi hoàn thành điều kiện ngừng hỗ trợ đã công bố.

## 8. Ví dụ xuyên suốt: bổ sung cột và đổi tên cột đơn hàng

Cho bảng **sales_orders v1** với grain **một hàng trên một đơn**, số tiền là **VND**, trạng thái:

| order_id | order_status | net_amount_vnd | confirmed_at (giờ VN) |
|---|---|---:|---|
| O101 | CONFIRMED | 200.000 | 10/01/2027 09:00 |
| O102 | CONFIRMED | 150.000 | 10/01/2027 09:15 |
| O103 | CANCELLED | 120.000 | Không có |
| O104 | CONFIRMED | 50.000 | 10/01/2027 10:00 |
| **Tổng tất cả đơn** | | **520.000** | |

Trong ví dụ, KPI cần tính là **giá trị đơn xác nhận = tổng net_amount_vnd của đơn CONFIRMED**, theo thời điểm xác nhận tại Việt Nam:

~~~text
KPI giá trị đơn xác nhận = 200.000 + 150.000 + 50.000
                         = 400.000 VND

Không cộng đơn O103 vì trạng thái là CANCELLED.
520.000 VND là tổng tất cả bản ghi, không phải KPI nêu trên.
~~~

### 8.1. Thay đổi A — Thêm channel_code tùy chọn

Nhà cung cấp dự định bổ sung **channel_code STRING nullable**, với các mã **WEB**, **MARKETPLACE**, **STORE** hoặc null nếu chưa xác định. Schema cũ không bị xóa cột.

Giả sử dữ liệu mới:

| order_id | channel_code | order_status | net_amount_vnd |
|---|---|---|---:|
| O101 | WEB | CONFIRMED | 200.000 |
| O102 | MARKETPLACE | CONFIRMED | 150.000 |
| O103 | STORE | CANCELLED | 120.000 |
| O104 | NULL | CONFIRMED | 50.000 |

Tổng KPI theo kênh sau khi bổ sung:

| Nhóm kênh | Giá trị đơn xác nhận (VND) |
|---|---:|
| WEB | 200.000 |
| MARKETPLACE | 150.000 |
| STORE | 0 |
| Chưa xác định | 50.000 |
| **Tổng** | **400.000** |

**Cách đối soát:** Tổng của các nhóm kênh, **bao gồm nhóm chưa xác định**, phải bằng **400.000 VND**. Nếu báo cáo chỉ giữ các dòng có channel_code khác null, nó báo **350.000 VND**, thiếu **50.000 VND** (12,5% tổng KPI).

Vì vậy, dù cột mới **nullable**, vẫn phải thông báo ý nghĩa của null, giá trị enum, khả năng hồi tố cho lịch sử và cách nhóm trên báo cáo.

### 8.2. Thay đổi B — Đổi tên net_amount_vnd

Nhà cung cấp muốn đổi **net_amount_vnd** thành **order_total_vnd**, nhưng **giữ nguyên ý nghĩa** (sau giảm giá, trước VAT, không gồm phí giao). Việc chỉ xóa cột cũ là **breaking change** đối với truy vấn hiện tại.

Cách chuyển tiếp khả thi:

- Giai đoạn chuẩn bị: thêm **order_total_vnd** nhưng vẫn giữ **net_amount_vnd**.
- Bảo đảm với mọi đơn, **hai trường có cùng giá trị** và cùng quy tắc null/đơn vị.
- Phát hành dữ liệu thử; các báo cáo sửa tham chiếu sang trường mới.
- Chạy đối chiếu KPI cũ và mới trên **cùng tập dữ liệu và cùng kỳ**.
- Sau khi các consumer được hỗ trợ đã xác nhận, phát hành phiên bản mới và loại trường cũ theo lịch.

**Không được tự giả định hai tên có cùng ngữ nghĩa.** Trường hợp **order_total_vnd** muốn bao gồm VAT thì **không thể dùng làm alias tương đương** cho net_amount_vnd. Phải tách định nghĩa, version và đánh giá lại tất cả KPI liên quan.

### 8.3. Kết quả đạt yêu cầu

Với yêu cầu **giữ nguyên ý nghĩa** và không thay đổi trạng thái, KPI trước/sau đổi tên phải:

~~~text
Tổng trước đổi tên = 400.000 VND
Tổng sau đổi tên   = 400.000 VND
Chênh lệch         = 0 VND
~~~

Tuy nhiên, **khớp một tổng KPI** chưa chứng minh toàn bộ thay đổi an toàn. Cần kiểm tra phân rã theo ngày/kênh, các trạng thái khác, null, kiểu dữ liệu và truy cập của consumer.

## 9. Ví dụ kiểm thử hợp đồng bằng SQL

Ví dụ truy vấn bên dưới dùng tên bảng và cột của dữ liệu giả định. Phải điều chỉnh cú pháp theo hệ quản trị thực tế.

### 9.1. Kiểm tra khóa và bản ghi trùng

~~~sql
SELECT order_id, COUNT(*) AS row_count
FROM sales_orders
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

**Điều kiện đạt:** Không trả về dòng nào nếu hợp đồng cam kết một dòng trên một **order_id**. Nếu dữ liệu chuyển sang bảng lịch sử trạng thái, điều kiện này phải được điều chỉnh theo grain mới, không cố ép bảng lịch sử về grain cũ.

### 9.2. Kiểm tra null, giá trị và trạng thái

~~~sql
SELECT
    SUM(CASE WHEN order_id IS NULL THEN 1 ELSE 0 END) AS missing_id,
    SUM(CASE WHEN net_amount_vnd IS NULL OR net_amount_vnd < 0
             THEN 1 ELSE 0 END) AS invalid_amount,
    SUM(CASE WHEN order_status NOT IN ('CREATED','CONFIRMED','CANCELLED')
                  OR order_status IS NULL
             THEN 1 ELSE 0 END) AS unknown_status,
    SUM(CASE WHEN order_status = 'CONFIRMED'
                  AND confirmed_at_utc IS NULL
             THEN 1 ELSE 0 END) AS missing_confirmed_time
FROM sales_orders;
~~~

**Điều kiện đạt với hợp đồng v1:** Cả bốn số đếm bằng 0. Việc thêm trạng thái mới hợp lệ phải đi kèm **cập nhật hợp đồng và kiểm thử**, không đơn thuần xóa điều kiện báo lỗi.

### 9.3. Kiểm tra tổng KPI và nhóm chưa phân loại

~~~sql
SELECT
    COALESCE(channel_code, 'UNCLASSIFIED') AS channel_group,
    SUM(net_amount_vnd) AS confirmed_order_value_vnd
FROM sales_orders
WHERE order_status = 'CONFIRMED'
GROUP BY COALESCE(channel_code, 'UNCLASSIFIED');
~~~

Đối chiếu tổng các nhóm với KPI 400.000 VND của tập ví dụ. Với dữ liệu production, đối soát phải theo cùng **ngày sự kiện, múi giờ, kỳ, phạm vi đơn hàng và thời điểm cập nhật**.

### 9.4. Kiểm tra hai cột trong giai đoạn song song

~~~sql
SELECT
    COUNT(*) AS mismatched_orders
FROM sales_orders
WHERE
      net_amount_vnd <> order_total_vnd
   OR (net_amount_vnd IS NULL AND order_total_vnd IS NOT NULL)
   OR (net_amount_vnd IS NOT NULL AND order_total_vnd IS NULL);
~~~

Trong giai đoạn hai cột được cam kết cùng ý nghĩa, **mismatched_orders = 0**. Nếu cả hai trường cùng null, phép kiểm tra sẽ không đếm là mismatch; với hợp đồng này vẫn cần kiểm tra **NOT NULL riêng**.

> Không phải mọi hợp đồng đều áp dụng “kiểm tra bằng SQL”. Với API JSON, tệp CSV hoặc luồng sự kiện, có thể dùng kiểm tra schema ở điểm nhận dữ liệu, phép đối soát và bộ dữ liệu thử tương ứng. Quan trọng là kiểm tra đúng **cam kết nghiệp vụ**, không lệ thuộc một cú pháp.

## 10. Nội dung bắt buộc của thông báo thay đổi

Một thông báo có ích phải giúp người nhận **biết điều gì thay đổi, khi nào, ảnh hưởng đến đâu và phải làm gì**.

| Trường thông báo | Cần ghi |
|---|---|
| Change ID / tiêu đề | Mã duy nhất và mô tả ngắn |
| Nguồn và môi trường | Dataset, API, bảng/view, production hoặc staging |
| Lý do thay đổi | Mục tiêu nghiệp vụ hoặc kỹ thuật |
| Trước / sau | Tên cột, kiểu, nullability, enum, grain, ngữ nghĩa và đơn vị |
| Loại tương thích | Additive, breaking hoặc semantic change; nêu giả định |
| Bên bị ảnh hưởng | Pipeline, mô hình, dashboard, Excel export và owner |
| Thời điểm | Phát hành bản thử, ngày hiệu lực, khoảng hỗ trợ song song, ngày ngừng bản cũ; có múi giờ |
| Hành động | Ai cần đổi query, công thức, kiểm thử và xác nhận |
| Tiêu chí chấp nhận | Tổng KPI, null rate, độ mới, kết quả tích hợp, phân quyền |
| Rủi ro và rollback | Cách dừng/khôi phục, ai có quyền quyết định |
| Liên hệ | Owner kỹ thuật, owner nghiệp vụ, kênh hỗ trợ |
| Tài liệu | Hợp đồng phiên bản mới, migration guide, dữ liệu thử, changelog |

### Thông báo mẫu

~~~text
[DATA-CONTRACT CHANGE] CHG-027 — sales_orders: đổi tên cột số tiền

Nguồn: sales_orders / production
Hợp đồng hiện tại: 1.0.0
Hợp đồng mục tiêu: 2.0.0 (ví dụ cách đặt phiên bản)
Loại: Breaking change — đổi tên cột

Trước: net_amount_vnd DECIMAL(18,0) NOT NULL
Sau:   order_total_vnd DECIMAL(18,0) NOT NULL
Ngữ nghĩa: Không đổi — sau giảm giá, trước VAT, không gồm phí giao.
Grain và khóa: Không đổi — một dòng/order_id.

Kế hoạch minh họa (Asia/Ho_Chi_Minh):
- 01/02/2027: Có bản thử với cả hai cột.
- 15/02/2027: Bắt đầu phát hành song song ở production.
- 15/03/2027: Dự kiến ngừng cung cấp cột cũ, sau xác nhận.

Ảnh hưởng: Các query, mô hình BI và Power Query dùng net_amount_vnd.
Hành động: Owner consumer cập nhật mapping và kiểm thử trước 10/03/2027.
Kiểm tra: Giá trị hai cột khớp từng order_id; tổng KPI xác nhận không đổi.
Rollback: Tiếp tục phát hành cột cũ nếu consumer trọng yếu chưa sẵn sàng.
Đầu mối: Owner kỹ thuật dataset và owner nghiệp vụ bán hàng.
Yêu cầu: Trả lời xác nhận đã kiểm thử và trạng thái sẵn sàng chuyển đổi.
~~~

**Những ngày trên chỉ để minh họa nội dung thông báo**, không phải lịch đã được duyệt. Với hệ thống thật, ngày ngừng hỗ trợ phải đi kèm **điều kiện chấp nhận rõ ràng**, thời gian cần thiết và sự đồng thuận của consumer quan trọng.

### Khi nào cần thông báo khẩn cấp?

Nếu schema đã thay đổi ngoài dự kiến hoặc hợp đồng bị vi phạm, dùng luồng xử lý sự cố:

1. Ghi nhận tác động và thời điểm phát hiện.
2. Cảnh báo consumer về độ tin cậy/khả dụng của các báo cáo bị ảnh hưởng.
3. Tạm dừng phát hành hoặc gắn nhãn **“dữ liệu chưa được xác minh”** khi KPI có nguy cơ sai.
4. Khôi phục giao diện cũ, sửa pipeline hoặc triển khai view tương thích nếu khả thi.
5. Đối soát lại KPI và công bố phạm vi thời gian bị ảnh hưởng.
6. Đóng sự cố với nguyên nhân gốc, cách phòng ngừa và bản cập nhật hợp đồng.

Không chỉ gửi “đã sửa xong” nếu chưa kiểm tra số liệu của những kỳ bị ảnh hưởng.

## 11. Vòng đời hợp đồng và kiểm soát vận hành

Một chu trình phù hợp cho dự án BI:

~~~mermaid
flowchart TD
    A["Đề xuất hợp đồng / thay đổi"] --> B["Review schema, ngữ nghĩa và owner"]
    B --> C["Phân tích lineage & consumer"]
    C --> D{"Tương thích với hợp đồng đang hỗ trợ?"}
    D -->|Có điều kiện| E["Thêm trường / cập nhật tài liệu & test"]
    D -->|Không| F["Phiên bản mới + kế hoạch chuyển đổi"]
    E --> G["Thông báo & dữ liệu thử"]
    F --> G
    G --> H["Kiểm thử pipeline, KPI, dashboard, quyền"]
    H --> I{"Đạt tiêu chí chấp nhận?"}
    I -->|Không| J["Sửa / hoãn / rollback"]
    J --> H
    I -->|Có| K["Phát hành & giám sát"]
    K --> L["Consumer xác nhận, đóng thay đổi"]
~~~

Tùy quy mô, các bước có thể diễn ra trong một hệ thống issue tracker, pipeline CI/CD, catalog và công cụ quan sát dữ liệu. Dù công cụ khác nhau, nên giữ **một bản ghi thay đổi thống nhất** thay vì chỉ trao đổi bằng tin nhắn rời rạc.

### 11.1. Cổng chất lượng trước khi đổi production

Nên có các điều kiện chặn tối thiểu:

- Hợp đồng có **owner**, phiên bản, danh sách trường, ý nghĩa và chính sách thay đổi.
- Có kiểm thử schema tự động và bộ kiểm tra chất lượng phù hợp.
- Các thay đổi về **ngữ nghĩa, grain, đơn vị, múi giờ** được chủ sở hữu nghiệp vụ xác nhận.
- Bên sử dụng có thể thử nghiệm trên dữ liệu mẫu hoặc môi trường phù hợp.
- Các báo cáo quan trọng được đối soát, lịch cập nhật và phân quyền không bị phá vỡ.
- Có quyết định triển khai/hoãn/rollback và bằng chứng kiểm thử.

### 11.2. Theo dõi sau phát hành

| Tín hiệu | Ý nghĩa và hành động |
|---|---|
| Schema mismatch | Bắt lỗi cột/kiểu không còn như hợp đồng; kiểm tra thay đổi nguồn |
| Tỷ lệ null tăng | Có thể mất dữ liệu ở cột mới; xác minh chính sách null và mapping |
| Unknown enum | Trạng thái mới chưa được mô hình/BI hỗ trợ |
| Duplicate key | Có nguy cơ nhân số đơn/tổng tiền |
| Freshness quá hạn | Dashboard có thể hiển thị dữ liệu cũ; cảnh báo người xem |
| KPI lệch nguồn | Có thể sai ngữ nghĩa, lọc trạng thái, JOIN hoặc chuyển kỳ |
| Consumer không xác nhận | Chưa đủ bằng chứng an toàn để ngừng phiên bản cũ |

Ngưỡng và hành động cần tương ứng **mức độ quan trọng của báo cáo**. Một dashboard vận hành theo giờ sẽ có yêu cầu độ mới khác báo cáo tài chính đã chốt kỳ.

## 12. Áp dụng cho Excel, Power BI, Tableau và Looker

Các công cụ hiển thị có thể phản ứng khác nhau khi schema nguồn thay đổi. Nên lập bản đồ phụ thuộc tới **tên trường và các bước biến đổi thực tế**.

### Excel và Power Query

- Cột đổi tên có thể làm lỗi bước **Changed Type**, **Removed Columns**, **Renamed Columns** hoặc công thức phụ thuộc tên cột.
- Nếu nhập CSV theo **vị trí cột**, chỉ cần thêm cột ở giữa cũng có thể làm sai mapping dù tên khác không đổi.
- Trước khi đổi nguồn, làm mới bản sao kiểm thử và so sánh tên cột, số dòng, tổng KPI.
- Tránh dùng file xuất Excel như một hợp đồng vô danh; cần nêu version, ngày xuất, delimiter, encoding, cấu trúc header, đơn vị và kiểu dữ liệu.

### Power BI

- Power Query và model có thể lỗi khi cột bị xóa/đổi tên; quan hệ, measures và visual còn phụ thuộc tên trường.
- Thay đổi kiểu dữ liệu có thể tác động DAX và định dạng số; trường mới không tự được hiểu là chiều phân tích hợp lệ.
- Kiểm tra **refresh**, quan hệ, measure, bộ lọc, visual và phân quyền ở môi trường thử nghiệm trước khi đổi semantic model dùng chung.
- Dùng lớp mô hình chuẩn và các measure có owner để giảm số nơi phải sửa.

### Tableau

- Workbook, calculated fields, data source hoặc extracts có thể phụ thuộc vào tên và kiểu cột.
- Cần kiểm tra refresh extract, calculations, filters, joins/relationships và các dashboard sử dụng nguồn sau khi thay đổi.
- Nếu xuất bản nguồn dữ liệu dùng chung, kiểm soát thay đổi ngay ở published data source để hạn chế mỗi workbook định nghĩa khác nhau.

### Looker

- Các view và field định nghĩa trong mô hình có thể tham chiếu tên cột cụ thể; thay đổi bảng nguồn cần đánh giá mô hình, khám phá dữ liệu và dashboard phụ thuộc.
- Kiểm tra logic measures, joins, các phép tổng hợp và bộ lọc khi đổi grain hoặc enum.
- Phát hành qua quy trình kiểm thử và review của dự án, cập nhật định nghĩa field và tài liệu cho bên sử dụng.

**Nguyên tắc chung:** Không có công cụ nào tự bảo đảm KPI đúng chỉ vì kết nối thành công. Sự cố **đổi nghĩa nhưng giữ nguyên schema** đặc biệt cần người hiểu nghiệp vụ kiểm tra.

## 13. Xây dựng thỏa thuận tối thiểu khi nguồn chỉ là tệp Excel/CSV

Không phải mọi dự án có kho dữ liệu hay schema registry. Với nguồn là tệp Excel tải lên hằng tuần, vẫn nên có một **hợp đồng dữ liệu tối thiểu**.

Ví dụ với tệp **weekly_orders.csv**, cần thống nhất:

- Mẫu tên file và cách xác định **tuần áp dụng**; không suy từ ngày người dùng tải tệp.
- Encoding (ví dụ UTF-8), dấu phân cách, dấu thập phân, dòng header.
- Tên cột, thứ tự nếu hệ thống nhập theo vị trí, kiểu dữ liệu và quy tắc null.
- Đơn vị tiền và múi giờ cho ngày/giờ.
- Grain, khóa chống nhập trùng và cách xử lý tệp gửi lại.
- Tần suất, hạn nhận, người gửi, nơi lưu an toàn và cách báo thiếu tệp.
- Quy trình thông báo khi thêm/xóa/đổi cột hoặc thay đổi công thức của sheet nguồn.

Có thể đóng gói thành **mẫu tệp có phiên bản** và bộ kiểm tra trước khi nạp. Mức độ tự động hóa có thể tăng dần; quy tắc vẫn cần rõ ngay từ đầu.

## 14. Checklist dùng khi nhận nguồn dữ liệu mới

Trước khi xây báo cáo, chuyên viên BI nên xác minh:

1. **Nguồn và owner:** Ai xác nhận dữ liệu đúng, ai sửa khi có lỗi?
2. **Mục đích:** Báo cáo hoặc quyết định nào dùng nguồn này; phạm vi nào không được suy ra?
3. **Grain/khóa:** Mỗi hàng là gì, có được cập nhật hoặc trùng không?
4. **Schema:** Tên/kiểu/nullable/ràng buộc/enum có được tài liệu hóa không?
5. **Ngữ nghĩa:** Mỗi số tiền, tỷ lệ, trạng thái có đơn vị và điều kiện ghi nhận không?
6. **Thời gian:** Dùng mốc sự kiện nào, múi giờ nào, cập nhật đến lúc nào?
7. **Chất lượng:** Có kiểm tra unique, completeness, validity, reconciliation và lịch sử chỉnh sửa không?
8. **Cập nhật:** Full load, append hay upsert; xử lý bản ghi muộn và xóa dữ liệu thế nào?
9. **Bảo mật:** Dữ liệu nào cần hạn chế quyền, giữ bao lâu?
10. **Thay đổi:** Có nơi công bố phiên bản, consumer inventory, kênh thông báo và quy trình cutover/rollback chưa?
11. **Chấp nhận:** Có bộ dữ liệu thử và chủ sở hữu ký xác nhận cho KPI quan trọng chưa?
12. **Vận hành:** Có cảnh báo schema drift, độ trễ và đường xử lý sự cố không?

Không nhất thiết mọi dự án nhỏ đều cần tài liệu dài. Tuy nhiên, **mỗi kỳ vọng quan trọng phải được viết rõ, có người sở hữu và có cách kiểm tra phù hợp**.

## 15. Bài tập thực hành

### Bài 1 — Phân loại thay đổi

Với bảng đơn hàng của ví dụ, hãy xác định thay đổi nào **cần đánh giá như breaking change** và giải thích:

1. Thêm cột **marketing_campaign_code STRING NULL**.
2. Xóa cột **net_amount_vnd** đang được dashboard tham chiếu.
3. Giữ tên **net_amount_vnd** nhưng đổi đơn vị từ VND sang nghìn VND.
4. Thêm trạng thái **PARTIALLY_REFUNDED** vào **order_status**.
5. Giữ nguyên mọi cột nhưng đổi làm mới từ mỗi giờ sang một lần/ngày.
6. Sửa câu mô tả một cột, không thay đổi dữ liệu hay ý nghĩa.

### Bài 2 — Viết thông báo thay đổi

Nhà cung cấp muốn đổi tên **net_amount_vnd** thành **order_total_vnd** mà không thay ý nghĩa. Hãy phác thảo thông báo với các mục: thay đổi trước/sau, tác động, thử nghiệm, thời điểm chuyển đổi, người phụ trách, kiểm tra KPI và rollback. Không tự đặt thời hạn bắt buộc nếu chưa có thỏa thuận.

### Bài 3 — Đối soát số liệu

Dùng bốn đơn ở mục 8 và thay đổi thêm **channel_code**:

1. Tính tổng giá trị đơn CONFIRMED.
2. Tính tổng theo kênh, có nhóm NULL.
3. Nếu bỏ nhóm NULL thì số thiếu bao nhiêu và chiếm bao nhiêu phần trăm KPI?
4. Việc tổng vẫn khớp có chứng minh tên cột mới giữ nguyên ngữ nghĩa không? Giải thích.

### Bài 4 — Tìm lỗi hợp đồng

Một bảng **sales_order_events** có nhiều dòng cho một **order_id** vì mỗi lần chuyển trạng thái tạo một sự kiện. Một chuyên viên BI JOIN bảng sự kiện với bảng đơn hàng, sau đó **SUM(net_amount_vnd)** mà không kiểm soát số dòng. KPI tăng mạnh sau khi hệ thống bắt đầu ghi nhiều sự kiện hơn cho mỗi đơn.

Hãy nêu **hai giả thuyết nguyên nhân**, **hai kiểm tra cần chạy** và một cách khắc phục ở mô hình dữ liệu.

### Bài 5 — Xử lý sự cố thực tế

Dashboard doanh thu vẫn hiển thị, nhưng sau bản phát hành của nguồn, tỷ lệ đơn **CONFIRMED** giảm và số đơn thuộc trạng thái chưa biết tăng. Người cung cấp cho biết đã thêm trạng thái mới mà không thông báo.

Hãy mô tả trình tự xử lý để bảo vệ quyết định kinh doanh trước khi chốt lại KPI.

### Gợi ý tự đối chiếu

**Bài 1:**

| Trường hợp | Kết luận |
|---|---|
| (1) Thêm cột NULL | Thường có thể tương thích **có điều kiện**; kiểm thử consumer đọc theo vị trí và ý nghĩa null |
| (2) Xóa cột | Breaking change trực tiếp |
| (3) Đổi đơn vị ngầm | Breaking change **ngữ nghĩa**, dễ tạo sai số gấp 1.000 lần |
| (4) Thêm enum | Có nguy cơ breaking ở logic KPI/lọc trạng thái |
| (5) Giảm nhịp cập nhật | Có thể vi phạm cam kết **freshness**, dù schema không đổi |
| (6) Sửa mô tả không đổi nghĩa | Thường không phá vỡ hợp đồng; vẫn lưu lịch sử tài liệu |

**Bài 2:** Một thông báo đạt yêu cầu phải có **dataset**, **trước/sau và ngữ nghĩa**, **ngày thử và ngày cắt chuyển có múi giờ**, **consumer/owner**, **đường dẫn dữ liệu thử**, **hành động cập nhật**, **đối soát hai cột và KPI**, **điều kiện ngừng cột cũ/rollback**.

**Bài 3:** Tổng KPI là **400.000 VND**. Phân rã: WEB **200.000**, MARKETPLACE **150.000**, STORE **0**, NULL/chưa xác định **50.000**. Nếu bỏ NULL, tổng còn **350.000**, thiếu **50.000 VND = 12,5%** KPI. **Tổng khớp không chứng minh ngữ nghĩa tương đương**; cần kiểm tra định nghĩa, mức chi tiết và trường hợp biên.

**Bài 4:** Giả thuyết: (i) bảng sự kiện có **nhiều dòng/đơn** làm nhân bản tiền khi JOIN; (ii) nguồn thay đổi grain hoặc thiếu điều kiện lấy sự kiện mới nhất. Kiểm tra số dòng/COUNT DISTINCT order_id trước–sau JOIN và số lần sự kiện trên mỗi đơn; đối chiếu SUM tiền với nguồn theo đúng grain. Khắc phục bằng cách **lấy một trạng thái hiện tại/đơn trước khi JOIN** hoặc tổng hợp tiền ở bảng đơn phù hợp.

**Bài 5:** Gắn nhãn dữ liệu/KPI **chưa xác minh** và thông báo người dùng; xác định enum mới, thời điểm hiệu lực và nhóm KPI chịu tác động; yêu cầu owner nghiệp vụ quyết định xử lý trạng thái; cập nhật hợp đồng/logic và kiểm thử trên dữ liệu mẫu; đối soát theo ngày/kênh; phát hành lại kèm thông tin về khoảng thời gian đã ảnh hưởng; cập nhật quy trình thông báo để ngăn lặp lại.

## Ghi nhớ để áp dụng

**Hợp đồng dữ liệu** giúp nhiều bên dùng cùng nguồn theo cùng kỳ vọng về **cấu trúc, ý nghĩa, chất lượng, thời điểm và trách nhiệm**. **Thông báo thay đổi** là phần thiết yếu của hợp đồng: có phát hiện, phân loại tác động, phiên bản, dữ liệu thử, người nhận, thời hạn, kiểm tra và phương án chuyển đổi.

Trước khi tin một báo cáo BI sau thay đổi nguồn, hãy xác minh ba điều: **schema còn đúng**, **ngữ nghĩa KPI còn đúng** và **dữ liệu đến đủ mới, đủ chính xác để ra quyết định**. Cùng một tổng số sau thay đổi là dấu hiệu tốt, nhưng chưa thay thế được kiểm thử trên các mức chi tiết và tình huống nghiệp vụ quan trọng.
