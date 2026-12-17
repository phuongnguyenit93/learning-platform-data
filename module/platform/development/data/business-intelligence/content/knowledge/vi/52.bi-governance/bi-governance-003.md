# Quản lý danh mục dữ liệu, báo cáo và quan hệ phụ thuộc

## 1. Vì sao cần danh mục BI?

Trong một tổ chức, cùng một chỉ tiêu doanh thu có thể xuất hiện trong nhiều dashboard, spreadsheet và báo cáo định kỳ. Các báo cáo có thể lấy dữ liệu từ những bảng khác nhau, dùng công thức khác nhau hoặc được cập nhật vào các thời điểm khác nhau. Khi người dùng không biết nguồn nào là chính thức, họ dễ chọn nhầm báo cáo, đối chiếu những con số không cùng định nghĩa hoặc tiếp tục dùng một bảng đã lỗi thời.

Danh mục BI (BI catalog) là nơi tập hợp thông tin có cấu trúc về tài sản dữ liệu và tài sản báo cáo: chúng là gì, phục vụ ai, ai chịu trách nhiệm, lấy dữ liệu từ đâu, được cập nhật khi nào, có mức độ nhạy cảm nào và phụ thuộc vào thành phần nào. Danh mục giúp người dùng tìm đúng tài sản, giúp đội BI quản lý vòng đời và giúp nhóm kỹ thuật đánh giá tác động khi thay đổi.

Trong module **BUSINESS_INTELLIGENCE**, quản trị danh mục là nền tảng để chuẩn hóa chỉ số, tổ chức mô hình dữ liệu, phân phối báo cáo và duy trì chất lượng. Danh mục có giá trị khi metadata được cập nhật, có owner rõ ràng và quan hệ phụ thuộc đủ chính xác để dùng trong công việc hằng ngày.

Sau bài học, bạn có thể:

- Phân biệt data catalog, report catalog, business glossary và data dictionary.
- Xác định loại tài sản BI cần được đăng ký.
- Thiết kế bộ metadata tối thiểu cho bảng dữ liệu, KPI, semantic model và dashboard.
- Gán owner, steward, trạng thái và mức độ nhạy cảm.
- Mô tả lineage và quan hệ phụ thuộc trực tiếp/gián tiếp.
- Truy vết nguồn gốc của một chỉ số và xác định báo cáo bị ảnh hưởng.
- Tổ chức quy trình đăng ký, chứng nhận, thay đổi và ngừng sử dụng tài sản.
- Xây dựng tiêu chí đánh giá mức độ đầy đủ và hữu ích của catalog.

## 2. Phân biệt các khái niệm

Các khái niệm sau liên quan nhưng phục vụ những câu hỏi khác nhau:

| Khái niệm | Câu hỏi trả lời | Nội dung điển hình |
|---|---|---|
| Data catalog | Tổ chức đang có những tài sản dữ liệu nào? | Bảng, view, file, pipeline, model, nguồn và metadata |
| Report catalog | Có những báo cáo nào và ai sử dụng? | Dashboard, workbook, report, owner, audience, trạng thái |
| Business glossary | Thuật ngữ nghiệp vụ có nghĩa thống nhất là gì? | Doanh thu thuần, khách hàng hoạt động, đơn hợp lệ |
| Data dictionary | Trường dữ liệu cụ thể có kiểu và ý nghĩa gì? | Column, data type, nullable, mô tả, khóa |
| Data lineage | Dữ liệu đi qua những bước nào để tạo ra đầu ra? | Source → transform → mart → semantic model → report |
| Dependency map | Thành phần nào phụ thuộc vào thành phần nào? | Upstream/downstream, quan hệ trực tiếp và gián tiếp |

Data catalog thường bao gồm hoặc liên kết đến business glossary, data dictionary và lineage. Report catalog tập trung vào sản phẩm phân tích mà người dùng nhìn thấy. Một nền tảng có thể cung cấp nhiều khả năng trong cùng giao diện; điều quan trọng là metadata và mối quan hệ được định nghĩa nhất quán.

## 3. Phạm vi tài sản cần đưa vào catalog

Không nhất thiết đăng ký mọi file tạm hoặc bảng trung gian dùng một lần. Hãy ưu tiên tài sản có người dùng, có ảnh hưởng đến KPI, có dữ liệu nhạy cảm hoặc là mắt xích quan trọng trong pipeline.

| Nhóm tài sản | Ví dụ | Vì sao cần đăng ký |
|---|---|---|
| Data source | CRM, ERP, Ads platform | Xác định hệ thống có thẩm quyền và chủ sở hữu |
| Raw/staging table | raw_orders, stg_orders | Theo dõi nguồn, schema và chất lượng |
| Data mart | fct_sales, dim_customer | Dùng lại trong nhiều phân tích |
| Semantic model | Sales model, Finance model | Chứa dimension, measure và quan hệ |
| KPI/metric | Net Revenue, Order Count, AOV | Cần định nghĩa và owner thống nhất |
| Dashboard/report | Sales Overview, Finance Close | Có người dùng và tác động quyết định |
| Spreadsheet | Forecast workbook, monthly pack | Có thể chứa công thức và logic riêng |
| Pipeline/job | daily_sales_refresh | Quyết định freshness và phụ thuộc vận hành |
| Data extract/file | monthly_target.csv | Có thể là đầu vào hoặc đầu ra quan trọng |
| Access policy | Region scope, Finance access | Ảnh hưởng ai được xem tài sản |

Một tài sản nên có mã định danh ổn định. Tên hiển thị có thể thay đổi nhưng asset ID cần được giữ hoặc có mapping từ ID cũ sang ID mới.

## 4. Luồng dữ liệu mẫu dùng xuyên suốt bài

Giả sử doanh nghiệp có quy trình báo cáo bán hàng:

~~~mermaid
flowchart TD
    A["CRM: orders"] --> B["stg_orders"]
    C["ERP: returns"] --> D["stg_returns"]
    B --> E["mart.fct_sales"]
    D --> E
    F["master.dim_org"] --> E
    E --> G["Sales semantic model"]
    G --> H["Sales Overview dashboard"]
    G --> I["Regional Sales report"]
    E --> J["Finance semantic model"]
    J --> K["Monthly Finance pack"]
~~~

Trong ví dụ:

- CRM cung cấp đơn hàng.
- ERP cung cấp hàng trả lại.
- Danh mục tổ chức cung cấp mã vùng/đơn vị.
- Mart hợp nhất dữ liệu để phân tích.
- Sales semantic model phục vụ dashboard bán hàng.
- Finance semantic model phục vụ báo cáo chốt sổ.

Nếu trường org_unit trong master data thay đổi, có thể ảnh hưởng cả Sales Overview, Regional Sales và Monthly Finance pack. Nếu chỉ nhìn danh sách dashboard mà không có quan hệ upstream/downstream, nhóm vận hành khó phát hiện đầy đủ tác động.

## 5. Thiết kế metadata cho mỗi tài sản

Metadata nên được chia thành các nhóm để dễ tìm, dễ quản lý và dễ kiểm tra.

### 5.1. Metadata định danh và mô tả

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| asset_id | ID ổn định | mart.fct_sales |
| asset_name | Tên hiển thị | Fact Sales |
| asset_type | Loại tài sản | table, metric, dashboard |
| domain | Miền nghiệp vụ | Sales |
| description | Mô tả ngắn, rõ | Dữ liệu giao dịch bán hàng đã chuẩn hóa |
| tags | Từ khóa tìm kiếm | revenue, sales, daily |
| business_terms | Thuật ngữ liên quan | Net Revenue, Order |

### 5.2. Metadata kỹ thuật

- Hệ thống, project, database, schema và đường dẫn tài sản.
- Tên bảng, view, file hoặc report ID.
- Grain và khóa chính.
- Các trường quan trọng, kiểu dữ liệu và quy tắc NULL.
- Nguồn upstream và đối tượng downstream.
- Công nghệ hoặc connector đang sử dụng.
- Phiên bản schema/model nếu có.

### 5.3. Metadata vận hành

- Lịch refresh dự kiến.
- Last successful refresh.
- Source watermark hoặc data as of.
- SLA freshness.
- Trạng thái pipeline.
- Số dòng hoặc control total kiểm soát.
- Runbook và kênh xử lý sự cố.

### 5.4. Metadata quản trị

- Business owner.
- Technical owner.
- Data steward.
- Người phê duyệt định nghĩa KPI.
- Phân loại nhạy cảm.
- Nhóm người dùng được phép truy cập.
- Trạng thái: Draft, In Review, Certified, Deprecated hoặc Retired.
- Ngày tạo, ngày cập nhật và kỳ rà soát tiếp theo.

Không yêu cầu mọi trường đều có giá trị với mọi loại tài sản. Ví dụ, dashboard có audience và report owner; bảng dữ liệu có grain, schema và data steward. Có thể thiết kế bộ trường bắt buộc theo asset type.

## 6. Vai trò và trách nhiệm

Catalog cần có người chịu trách nhiệm về ý nghĩa nghiệp vụ và người chịu trách nhiệm về vận hành kỹ thuật.

| Vai trò | Trách nhiệm |
|---|---|
| Business owner | Xác nhận mục đích, người dùng và ý nghĩa nghiệp vụ |
| Data owner | Chịu trách nhiệm về dữ liệu trong domain |
| Data steward | Duy trì mô tả, glossary, phân loại và chất lượng metadata |
| Technical owner | Quản lý pipeline, model, kết nối và vận hành |
| Report owner | Xác nhận nội dung, audience và vòng đời dashboard |
| Metric owner | Phê duyệt định nghĩa, công thức và thay đổi KPI |
| BI platform admin | Quản lý workspace, quyền và cấu hình catalog |
| Consumer | Tìm kiếm, phản hồi và báo lỗi metadata/tài sản |

Một người có thể đảm nhiệm nhiều vai trò trong tổ chức nhỏ, nhưng trách nhiệm phê duyệt phải rõ. Người tự sửa metric không nên là người duy nhất xác nhận thay đổi đó đúng nghiệp vụ.

### 6.1. RACI rút gọn

| Hoạt động | Business owner | Data steward | Technical owner | Report owner |
|---|---|---|---|---|
| Định nghĩa thuật ngữ | A | R | C | C |
| Đăng ký bảng và lineage | C | R | A/R | I |
| Đăng ký dashboard | C | C | C | A/R |
| Phân loại dữ liệu | A | R | C | C |
| Chứng nhận KPI | A | R | C | C |
| Ngừng sử dụng report | C | I | C | A/R |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Mỗi hoạt động nên có một vai trò Accountable rõ ràng.

## 7. Business glossary và định nghĩa KPI

Business glossary giúp các nhóm dùng cùng một ngôn ngữ. Một thuật ngữ nên có định nghĩa, phạm vi, đơn vị, owner và liên kết đến metric hoặc report sử dụng nó.

Ví dụ:

| Thuật ngữ | Định nghĩa chuẩn | Lưu ý |
|---|---|---|
| Gross Revenue | Tổng giá trị bán trước chiết khấu và trả hàng | Theo chính sách kế toán |
| Net Revenue | Gross Revenue trừ Discount và Return được ghi nhận | Chỉ tính đơn hợp lệ theo contract |
| Order Count | Số order ID duy nhất trong phạm vi đã chọn | Trạng thái được quy định rõ |
| AOV | Net Revenue / Order Count | Không lấy trung bình AOV theo dòng |
| Active Customer | Khách hàng có hoạt động theo tiêu chí và cửa sổ thời gian đã thống nhất | Cần ghi rõ sự kiện hoạt động |

Không dùng một định nghĩa chỉ có tên KPI mà thiếu công thức hoặc phạm vi. Nếu Sales và Finance có định nghĩa doanh thu khác nhau, đăng ký thành hai metric riêng có tên và mô tả rõ; không ép chúng dùng chung một nhãn.

### 7.1. Metadata cho một metric

Ví dụ metric Net Revenue:

~~~yaml
metric_id: sales.net_revenue
display_name: Net Revenue
definition: Gross Revenue minus eligible discounts and returns
grain: order
formula: gross_amount - discount_amount - return_amount
filter:
  order_status: PAID
unit: VND
time_dimension: accounting_date
owner: finance_owner
certification: certified
~~~

Đây là ví dụ mô tả, không phải schema bắt buộc của một sản phẩm cụ thể. Tổ chức cần thống nhất cấu trúc metadata và cách liên kết metric với semantic model.

## 8. Data dictionary và grain

Data dictionary mô tả các trường ở cấp kỹ thuật. Nó giúp người dùng hiểu cột nào có thể dùng làm dimension, measure, join key hoặc filter.

Ví dụ dictionary cho mart.fct_sales:

| Column | Type | Grain/role | Nullable | Mô tả |
|---|---|---|---|---|
| order_id | STRING | Business key | No | Mã đơn hàng |
| accounting_date | DATE | Time dimension | No | Ngày ghi nhận kế toán |
| org_unit_key | STRING | Dimension/key | No | Mã đơn vị chuẩn |
| gross_amount | DECIMAL | Measure | No | Giá trị trước giảm trừ |
| discount_amount | DECIMAL | Measure | No | Giá trị chiết khấu |
| return_amount | DECIMAL | Measure | No | Giá trị hàng trả lại |
| net_revenue | DECIMAL | Derived measure | No | Doanh thu thuần |

Grain phải được mô tả bằng câu dễ hiểu, ví dụ “một dòng cho mỗi order_id” hoặc “một dòng cho mỗi order_id và order_line_id”. Không chỉ ghi “daily table” vì daily có thể có nhiều dòng theo sản phẩm, kênh hoặc đơn vị.

Nếu grain không rõ, người dùng có thể cộng measure sai hoặc join tạo fanout. Catalog nên liên kết dictionary với model và test kiểm tra uniqueness.

## 9. Trạng thái và mức độ tin cậy của tài sản

Không phải tài sản nào có trong catalog cũng được khuyến nghị sử dụng cho báo cáo chính thức.

| Trạng thái | Ý nghĩa | Hướng dẫn |
|---|---|---|
| Draft | Đang phát triển | Chưa dùng cho quyết định chính thức |
| In Review | Chờ kiểm tra/phê duyệt | Có thể dùng thử trong phạm vi kiểm soát |
| Certified | Đã qua kiểm tra và có owner phê duyệt | Được khuyến nghị sử dụng theo phạm vi mô tả |
| Deprecated | Đang thay thế | Hạn chế tạo phụ thuộc mới, thông báo ngày ngừng |
| Retired | Đã ngừng sử dụng | Chỉ giữ để tra cứu/audit theo chính sách |

Certification không phải nhãn trang trí. Cần tiêu chí cụ thể:

- Có owner và mô tả nghiệp vụ.
- Metric contract hoặc data dictionary đầy đủ.
- Lineage được ghi nhận ở mức phù hợp.
- Data quality và regression test đạt.
- Quyền truy cập đã được rà soát.
- Refresh đáp ứng SLA.
- Có ngày rà soát và quy trình xử lý lỗi.

Certified không có nghĩa dữ liệu luôn đúng trong mọi ngữ cảnh. Người dùng vẫn phải xem phạm vi, thời điểm cập nhật, đơn vị và giới hạn sử dụng.

## 10. Phân loại dữ liệu và quyền truy cập

Catalog cần cho biết dữ liệu có nhạy cảm hay không để người dùng hiểu cách sử dụng và chia sẻ.

Ví dụ các mức phân loại:

| Mức | Ví dụ | Hướng dẫn |
|---|---|---|
| Public/Internal | Chỉ số tổng hợp đã được duyệt chia sẻ | Dùng theo chính sách nội bộ |
| Confidential | Doanh thu chi tiết, hiệu quả chi nhánh | Chỉ cấp cho nhóm công việc phù hợp |
| Restricted | Thông tin khách hàng định danh, dữ liệu nhân sự nhạy cảm | Cần quyền đặc biệt và kiểm soát chặt |

Phân loại metadata không tự bảo vệ dữ liệu. Quyền truy cập phải được thực thi ở warehouse, BI platform, workspace, report và file phân phối. Không đưa dữ liệu nhạy cảm vào mô tả catalog, tag hoặc release note rộng rãi.

Catalog nên ghi:

- Mức phân loại.
- Data owner phê duyệt.
- Nhóm hoặc vai trò được phép truy cập.
- Có chứa PII hoặc dữ liệu nhạy cảm không.
- Quy tắc download/export/chia sẻ.
- Link đến chính sách hoặc quy trình yêu cầu quyền.

Không đăng ký credential, token, mật khẩu hoặc chuỗi kết nối có bí mật vào catalog.

## 11. Lineage và dependency

Hai khái niệm này thường được dùng gần nhau:

- **Lineage** mô tả đường đi và quá trình biến đổi dữ liệu từ nguồn đến đầu ra.
- **Dependency** mô tả quan hệ phụ thuộc: nếu một tài sản đổi hoặc ngừng, tài sản khác có thể bị ảnh hưởng.

Ví dụ:

CRM orders → staging orders → fact sales → Sales semantic model → Sales Overview.

Đường này cho biết nguồn gốc của KPI và những thành phần cần kiểm tra khi nguồn thay đổi.

### 11.1. Upstream và downstream

- Upstream: tài sản cung cấp dữ liệu hoặc logic cho tài sản đang xét.
- Downstream: tài sản sử dụng dữ liệu hoặc logic từ tài sản đang xét.

Nếu đang xem dashboard Sales Overview:

- Upstream gồm semantic model, mart, staging và nguồn CRM/ERP.
- Downstream có thể là file export, báo cáo họp hoặc ứng dụng nhúng lấy kết quả từ dashboard/model.

Khi thay đổi nguồn CRM, cần tìm downstream. Khi một dashboard sai số, cần truy ngược upstream để tìm nguồn lỗi.

### 11.2. Dependency trực tiếp và gián tiếp

Giả sử:

- A = crm.orders
- B = stg.orders
- C = mart.fct_sales
- D = sales.semantic_model
- E = sales.overview
- F = finance.monthly_pack

Quan hệ:

- A → B
- B → C
- C → D
- D → E
- C → F

Nếu A thay đổi schema, E và F đều có thể bị ảnh hưởng gián tiếp qua các bước trung gian. Nếu chỉ đăng ký A → B mà không ghi các cạnh còn lại, catalog không thể xác định đầy đủ tác động.

## 12. Xây dựng dependency map có chất lượng

Mỗi cạnh dependency nên có metadata riêng:

| Trường | Mô tả |
|---|---|
| upstream_asset_id | ID tài sản đầu vào |
| downstream_asset_id | ID tài sản phụ thuộc |
| dependency_type | Data, semantic, schedule, access hoặc delivery |
| transformation | Mô tả phép biến đổi/logic liên quan |
| key_or_field | Trường hoặc khóa kết nối nếu phù hợp |
| criticality | Mức độ quan trọng |
| valid_from / valid_to | Thời gian hiệu lực của quan hệ |
| verified_at | Lần gần nhất quan hệ được xác minh |
| evidence | SQL, job config, model file hoặc nguồn xác nhận |

Không ghi dependency chỉ dựa vào tên giống nhau. Xác minh bằng SQL, pipeline config, semantic model, connector hoặc tài liệu có owner xác nhận.

### 12.1. Các loại quan hệ

- Data flow: bảng/view được tạo từ bảng/view khác.
- Semantic dependency: measure hoặc dimension sử dụng field/model nào.
- Report dependency: chart/dashboard dùng semantic model hoặc data source nào.
- Operational dependency: job phải hoàn tất trước job khác.
- Access dependency: report sử dụng policy hoặc nhóm quyền nào.
- Delivery dependency: subscription, export hoặc ứng dụng nhúng dùng report nào.

Một report có thể phụ thuộc đồng thời vào nhiều model và nguồn. Catalog cần cho phép nhiều upstream, không ép mỗi tài sản chỉ có một nguồn.

## 13. Truy vấn tác động từ dependency graph

Nếu catalog được lưu dưới dạng bảng quan hệ, có thể dùng recursive CTE để tìm downstream hoặc upstream. Cú pháp có thể cần điều chỉnh theo warehouse.

### 13.1. Tìm tài sản downstream

Ví dụ tìm mọi tài sản phụ thuộc trực tiếp hoặc gián tiếp vào mart.fct_sales:

~~~sql
WITH RECURSIVE downstream AS (
  SELECT
    upstream_asset_id,
    downstream_asset_id,
    1 AS depth
  FROM catalog.asset_dependencies
  WHERE upstream_asset_id = 'mart.fct_sales'

  UNION ALL

  SELECT
    d.upstream_asset_id,
    d.downstream_asset_id,
    x.depth + 1
  FROM catalog.asset_dependencies d
  JOIN downstream x
    ON d.upstream_asset_id = x.downstream_asset_id
  WHERE x.depth < 20
)
SELECT DISTINCT
  downstream_asset_id,
  MIN(depth) AS shortest_depth
FROM downstream
GROUP BY downstream_asset_id
ORDER BY shortest_depth, downstream_asset_id;
~~~

Kết quả ví dụ phải bao gồm sales.semantic_model, sales.overview và finance.monthly_pack. Giới hạn depth giúp tránh truy vấn không dừng nếu metadata có vòng lặp; hệ thống catalog cũng cần kiểm tra và xử lý dependency cycle.

### 13.2. Truy ngược upstream của một report

~~~sql
WITH RECURSIVE upstream AS (
  SELECT
    upstream_asset_id,
    downstream_asset_id,
    1 AS depth
  FROM catalog.asset_dependencies
  WHERE downstream_asset_id = 'sales.overview'

  UNION ALL

  SELECT
    d.upstream_asset_id,
    d.downstream_asset_id,
    x.depth + 1
  FROM catalog.asset_dependencies d
  JOIN upstream x
    ON d.downstream_asset_id = x.upstream_asset_id
  WHERE x.depth < 20
)
SELECT DISTINCT
  upstream_asset_id,
  MIN(depth) AS shortest_depth
FROM upstream
GROUP BY upstream_asset_id
ORDER BY shortest_depth, upstream_asset_id;
~~~

Kết quả có thể truy về sales.semantic_model, mart.fct_sales, stg.orders và crm.orders. Nếu dashboard còn dùng ERP returns và master.dim_org, các nhánh đó cũng phải được đăng ký.

## 14. Impact analysis khi thay đổi tài sản

Impact analysis là đánh giá những tài sản, KPI, quy trình và người dùng có thể bị ảnh hưởng trước khi thay đổi được triển khai.

Ví dụ đội dữ liệu muốn đổi tên hoặc thay logic của mart.fct_sales:

1. Tìm mọi downstream trực tiếp và gián tiếp.
2. Xác định field/measure bị ảnh hưởng.
3. Liệt kê dashboard, workbook, API và lịch gửi phụ thuộc.
4. Xác định owner và audience của từng tài sản.
5. Phân loại thay đổi tương thích hay breaking.
6. Xác định test cần chạy và expected result.
7. Lập kế hoạch thông báo, migration và rollback.

### 14.1. Ma trận impact

| Tài sản bị ảnh hưởng | Quan hệ | Tác động có thể có | Owner cần tham gia |
|---|---|---|---|
| Sales semantic model | Direct downstream | Field/measure có thể đổi | BI model owner |
| Sales Overview | Indirect downstream | KPI hoặc chart thay đổi | Sales report owner |
| Regional Sales | Indirect downstream | Số liệu theo vùng thay đổi | Regional business owner |
| Monthly Finance pack | Direct downstream từ mart | Đối soát tài chính thay đổi | Finance owner |

Đừng chỉ thông báo cho người tạo dashboard. Người nhận lịch gửi, người dùng spreadsheet và nhóm ra quyết định có thể là consumer quan trọng dù không sở hữu tài sản.

### 14.2. Thay đổi field và lineage cấp cột

Dataset-level lineage cho biết bảng nào phụ thuộc bảng nào. Khi đổi một cột, cần lineage cấp field nếu hệ thống hỗ trợ:

- gross_amount được lấy từ cột nào của CRM/ERP?
- net_revenue được tạo từ gross, discount và return nào?
- Chart doanh thu theo vùng sử dụng org_unit_key từ bảng nào?

Nếu chưa có field-level lineage tự động, có thể ghi mapping cho các KPI và field trọng yếu. Không tuyên bố lineage đầy đủ nếu chỉ có quan hệ ở cấp bảng.

## 15. Quy trình đăng ký và duy trì catalog

Một quy trình vận hành có thể gồm:

1. **Đề xuất tài sản:** người tạo hoặc owner yêu cầu đăng ký.
2. **Xác định loại và domain:** table, metric, model, report hoặc pipeline.
3. **Bổ sung metadata:** mô tả, grain, owner, sensitivity, freshness.
4. **Khai báo dependency:** upstream/downstream và bằng chứng.
5. **Rà soát:** steward và technical owner kiểm tra tính chính xác.
6. **Chứng nhận:** owner phê duyệt trạng thái Certified nếu đủ tiêu chí.
7. **Công bố:** tài sản xuất hiện trong catalog và có hướng dẫn truy cập.
8. **Rà soát định kỳ:** cập nhật metadata, owner, lineage và trạng thái.
9. **Ngừng sử dụng:** đánh dấu Deprecated, thông báo và chuyển consumer.
10. **Lưu trữ:** chuyển Retired theo chính sách lưu giữ.

### 15.1. Khi tạo report mới

Trước khi phát hành dashboard:

- Đăng ký report ID và tên hiển thị.
- Ghi mục đích, audience, owner và domain.
- Liên kết data source, semantic model và metric.
- Ghi date dimension, refresh frequency và data as of.
- Ghi mức phân loại và quyền truy cập.
- Lưu test run và sign-off.
- Đặt trạng thái Draft/In Review/Certified theo tiêu chí.

Không gắn Certified chỉ vì dashboard đã được publish. Phát hành kỹ thuật và chứng nhận nghiệp vụ là hai trạng thái cần được phân biệt.

### 15.2. Rà soát định kỳ

Tần suất rà soát phụ thuộc criticality:

- Tài sản phục vụ chốt sổ hoặc quyết định điều hành: rà soát thường xuyên hơn.
- Tài sản ít dùng, không trọng yếu: có thể rà soát theo chu kỳ dài hơn.
- Tài sản có owner rời tổ chức hoặc pipeline thay đổi: rà soát ngay khi sự kiện xảy ra.

Các câu hỏi rà soát:

- Owner còn đúng không?
- Tài sản có người sử dụng không?
- Metadata và lineage còn khớp thực tế không?
- SLA refresh có được đáp ứng không?
- Certification còn hiệu lực không?
- Có report trùng lặp hoặc có thể hợp nhất không?

## 16. Vòng đời và ngừng sử dụng tài sản

Không xóa report hoặc bảng chỉ vì thấy ít truy cập. Trước khi retire, kiểm tra dependency, lịch gửi, file xuất và quy trình nghiệp vụ.

Quy trình deprecation:

1. Xác định lý do và tài sản thay thế.
2. Kiểm tra downstream dependency.
3. Xác định owner và consumer.
4. Thông báo ngày ngừng sử dụng.
5. Hướng dẫn chuyển sang tài sản thay thế.
6. Theo dõi consumer đã chuyển.
7. Ngừng refresh hoặc quyền truy cập theo kế hoạch.
8. Lưu metadata và lịch sử theo chính sách.

Nếu còn downstream chưa chuyển, không retire tự động. Owner cần quyết định giữ lại, sửa dependency hoặc chấp nhận rủi ro có ghi nhận.

## 17. Đo lường chất lượng catalog

Catalog cần có chỉ số đo chất lượng, không chỉ đo số lượng tài sản đã đăng ký.

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Metadata completeness | Tỷ lệ tài sản có đủ trường bắt buộc | Mức đầy đủ thông tin |
| Ownership coverage | Tỷ lệ tài sản có owner hợp lệ | Khả năng chịu trách nhiệm |
| Lineage coverage | Tỷ lệ tài sản trọng yếu có upstream/downstream được xác minh | Khả năng impact analysis |
| Certified asset ratio | Tỷ lệ tài sản được chứng nhận | Mức độ chuẩn hóa |
| Stale metadata rate | Tỷ lệ metadata quá hạn rà soát | Rủi ro thông tin lỗi thời |
| Orphan asset count | Tài sản không có owner hoặc dependency cần thiết | Điểm cần xử lý |
| Duplicate report rate | Báo cáo trùng mục đích/KPI | Cơ hội hợp nhất |
| Search success | Tỷ lệ tìm được tài sản phù hợp | Khả năng khám phá |

Không đặt mục tiêu 100% certification cho mọi tài sản. Tài sản thử nghiệm hoặc tạm thời có thể không cần chứng nhận; điều quan trọng là trạng thái và giới hạn sử dụng được ghi rõ.

## 18. Mẫu cấu trúc catalog tối thiểu

Một mô hình logic đơn giản có thể gồm các bảng:

~~~text
catalog_assets
  asset_id
  asset_name
  asset_type
  domain
  description
  owner_id
  steward_id
  sensitivity
  certification_status
  lifecycle_status
  last_verified_at

asset_dependencies
  upstream_asset_id
  downstream_asset_id
  dependency_type
  transformation_ref
  verified_at

asset_fields
  asset_id
  field_name
  data_type
  nullable
  description
  business_term_id

business_terms
  term_id
  term_name
  definition
  owner_id
  status

asset_events
  asset_id
  event_type
  event_at
  actor_id
  change_reference
~~~

Đây là mô hình khái niệm để hiểu các thực thể và quan hệ, không phải DDL hoàn chỉnh. Có thể bổ sung version, access policy, refresh SLA, tags, certification evidence và effective date tùy nhu cầu.

### 18.1. Quy tắc toàn vẹn

- asset_id phải duy nhất và ổn định.
- Dependency phải tham chiếu đến asset tồn tại.
- Không tạo dependency tự tham chiếu.
- Phát hiện chu trình dependency không hợp lệ.
- Owner/steward phải là danh tính còn hiệu lực.
- Trạng thái lifecycle và certification phải thuộc danh mục cho phép.
- Khi asset đổi tên, giữ mapping ID hoặc alias để tìm kiếm lịch sử.
- Khi dependency thay đổi, lưu thời điểm hiệu lực và bằng chứng.

## 19. Các lỗi quản trị thường gặp

| Vấn đề | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ lưu tên report | Không biết KPI và nguồn nào được dùng | Bổ sung mô tả, owner, metric và lineage |
| Nhiều report cùng tên | Người dùng chọn nhầm | Dùng ID, domain, audience và trạng thái |
| Không có owner | Không ai phê duyệt hoặc sửa metadata | Gán owner trước khi công bố |
| Lineage chỉ ghi một bước | Impact analysis bỏ sót consumer | Ghi các cạnh trực tiếp và kiểm tra đường gián tiếp |
| Dependency không được xác minh | Dự báo tác động sai | Lưu evidence và verified_at |
| Gắn Certified quá dễ | Người dùng tin vào tài sản chưa kiểm tra | Áp tiêu chí và quy trình phê duyệt |
| Metadata lỗi thời | Tìm kiếm và quyết định sai | Rà soát theo criticality và tự cảnh báo |
| Retire không kiểm tra downstream | Dashboard hoặc lịch gửi bị hỏng | Impact analysis trước khi ngừng |
| Ghi thông tin bí mật vào catalog | Lộ credential hoặc dữ liệu nhạy cảm | Dùng link đến kho bí mật có kiểm soát |
| Nhầm tag sensitivity với security | Người dùng vẫn truy cập được dữ liệu | Thực thi quyền ở hệ thống nguồn và BI |

## 20. Bài tập thực hành

Một tổ chức có luồng dữ liệu:

- crm.orders → stg.orders
- erp.returns → stg.returns
- stg.orders và stg.returns → mart.fct_sales
- mart.fct_sales → sales.semantic_model
- sales.semantic_model → sales.overview
- mart.fct_sales → finance.monthly_pack

Tài sản mart.fct_sales có grain một dòng mỗi order_id, chứa order_id, accounting_date, org_unit_key, gross_amount, discount_amount, return_amount và net_revenue. Dashboard sales.overview được Sales và Ban điều hành sử dụng; finance.monthly_pack được Finance dùng để đối soát.

Yêu cầu:

1. Chọn các tài sản cần đăng ký trong catalog.
2. Xác định metadata tối thiểu cho mart.fct_sales và sales.overview.
3. Gán vai trò owner, steward và technical owner.
4. Nêu business glossary terms cần chuẩn hóa.
5. Mô tả upstream và downstream của mart.fct_sales.
6. Nếu erp.returns đổi schema, xác định những tài sản và nhóm người dùng cần impact analysis.
7. Đề xuất tiêu chí để chứng nhận sales.overview.
8. Nêu cách deprecate một dashboard cũ đang được lịch email sử dụng.
9. Chọn ít nhất bốn chỉ số để đo chất lượng catalog.
10. Nêu cách lưu bằng chứng xác minh dependency.

### Đáp án tự đối chiếu

| Hạng mục | Kết quả gợi ý |
|---|---|
| Assets | crm.orders, erp.returns, stg.orders, stg.returns, mart.fct_sales, sales.semantic_model, sales.overview, finance.monthly_pack |
| mart grain | Một dòng mỗi order_id |
| mart owner | Data owner thuộc domain Sales/Finance theo phân công |
| Report owner | Sales BI owner hoặc business owner được chỉ định |
| Glossary | Gross Revenue, Discount, Return, Net Revenue, Order Count, Accounting Date |
| mart upstream | stg.orders, stg.returns và các dimension liên quan |
| mart downstream | sales.semantic_model, sales.overview qua model và finance.monthly_pack |
| Schema change | Rà soát staging returns, mart, semantic model, dashboard và Finance pack |
| Certification | Owner, định nghĩa KPI, lineage, test, quyền và refresh SLA đạt |
| Deprecation | Kiểm tra subscription, thông báo consumer, chuyển lịch gửi rồi mới retire |
| Catalog metrics | Completeness, ownership coverage, lineage coverage, stale metadata rate |
| Dependency evidence | SQL/job config/model reference, verified_at và người xác nhận |

## 21. Checklist và ghi nhớ

- [ ] Đã xác định phạm vi asset cần đăng ký.
- [ ] Mỗi asset có ID ổn định, tên và mô tả dễ hiểu.
- [ ] Có business owner, technical owner và steward phù hợp.
- [ ] Glossary thống nhất định nghĩa KPI trọng yếu.
- [ ] Data dictionary ghi rõ field, type, grain và nullability.
- [ ] Có lineage upstream/downstream được xác minh.
- [ ] Dependency trực tiếp và gián tiếp được ghi nhận.
- [ ] Phân loại sensitivity và quyền truy cập được quản lý riêng.
- [ ] Certification có tiêu chí và bằng chứng.
- [ ] Thay đổi có impact analysis và consumer mapping.
- [ ] Deprecation kiểm tra report, subscription và downstream.
- [ ] Metadata có lịch rà soát và người chịu trách nhiệm.
- [ ] Có chỉ số theo dõi completeness, ownership và lineage.
- [ ] Catalog không chứa credential hoặc dữ liệu nhạy cảm không cần thiết.

Danh mục BI giúp tổ chức biết tài sản dữ liệu và báo cáo nào đang tồn tại, chúng có ý nghĩa gì, ai chịu trách nhiệm và phụ thuộc vào thành phần nào. Hãy chuẩn hóa asset ID và metadata, gắn owner/steward, liên kết glossary với data dictionary, ghi lineage có bằng chứng và dùng dependency graph để phân tích tác động. Duy trì catalog qua quy trình đăng ký, chứng nhận, rà soát và deprecation; chất lượng catalog được đo bằng mức đầy đủ, độ chính xác và khả năng hỗ trợ người dùng tìm đúng tài sản.
