# Theo dõi tồn kho, vòng quay, thiếu hàng và hiệu quả cung ứng

Một doanh nghiệp có thể báo cáo tổng giá trị tồn kho đang tăng hoặc giảm, nhưng con số tổng không cho biết hàng có nằm đúng nơi, đúng thời điểm và đúng chủng loại hay không. Kho có thể đầy hàng chậm luân chuyển trong khi sản phẩm bán chạy lại thiếu; nhà cung cấp có thể giao đủ số lượng nhưng trễ so với lịch; tỷ lệ đáp ứng đơn hàng có thể giảm dù tổng tồn kho vẫn cao.

Business Intelligence giúp kết nối dữ liệu tồn kho, bán hàng, mua hàng, điều chuyển và giao nhận để trả lời các câu hỏi vận hành: đang có bao nhiêu hàng thực sự khả dụng, hàng quay vòng nhanh hay chậm, mặt hàng nào có nguy cơ thiếu, nhà cung cấp nào giao đúng hẹn và cần hành động gì để cân bằng mức phục vụ với vốn lưu động.

Bài học thuộc chương **Ứng dụng nghiệp vụ** của mô-đun **BUSINESS_INTELLIGENCE**. Nội dung hướng dẫn xây dựng mô hình và chỉ số tồn kho, theo dõi inventory turnover, days of inventory, stockout, fill rate, OTIF, lead time và hiệu quả cung ứng; thiết kế dashboard, kiểm tra chất lượng dữ liệu và sử dụng Excel, Power BI, Tableau hoặc Looker để hỗ trợ quyết định bổ sung, điều chuyển, giảm tồn và đánh giá nhà cung cấp.

Sau khi hoàn thành, người học có thể:

1. Phân biệt on-hand, available, reserved, allocated và in-transit inventory.
2. Xác định grain và nguồn dữ liệu cho mô hình phân tích tồn kho.
3. Tính inventory turnover, days inventory, days of cover và aging.
4. Đo stockout, fill rate, service level và OTIF với mẫu số rõ ràng.
5. Phân tích lead time, supplier reliability, purchase order và inbound performance.
6. Phân nhóm ABC/XYZ và xác định mặt hàng cần ưu tiên kiểm soát.
7. Thiết kế dashboard và cảnh báo cho replenishment, excess stock và supplier performance.
8. Đối soát dữ liệu, tránh lỗi tổng hợp và chuyển insight thành hành động vận hành.

## 1. Tồn kho là một bài toán cân bằng

### 1.1. Mục tiêu quản trị tồn kho

Quản trị tồn kho cần cân bằng ba mục tiêu:

- **Availability:** có hàng để đáp ứng nhu cầu khi khách hàng hoặc bộ phận vận hành cần.
- **Inventory investment:** không giữ quá nhiều vốn trong hàng hóa, kho bãi và bảo quản.
- **Operational risk:** hạn chế hàng hết hạn, hư hỏng, lỗi thời, thất thoát và gián đoạn cung ứng.

Giảm tồn kho không phải lúc nào cũng tốt. Nếu tồn kho giảm vì thiếu hàng, doanh nghiệp có thể mất doanh thu và làm giảm mức phục vụ. Tăng tồn kho cũng không tự động cải thiện hiệu quả nếu hàng tăng tập trung vào mặt hàng ít nhu cầu.

BI cần giúp người dùng xem đồng thời mức tồn, nhu cầu, khả năng cung ứng, thời gian bổ sung và mức độ quan trọng của từng SKU.

### 1.2. Những câu hỏi nghiệp vụ thường gặp

| Câu hỏi | Phân tích cần có | Quyết định có thể phát sinh |
|---|---|---|
| Kho đang giữ bao nhiêu hàng? | On-hand, reserved, available, in-transit | Xác nhận khả năng đáp ứng |
| Hàng có quay vòng đủ nhanh không? | Inventory turnover, days inventory, aging | Giảm mua, chuyển hàng hoặc xử lý tồn lâu |
| SKU nào sắp thiếu? | Demand, stock cover, lead time, safety stock | Replenish hoặc điều chuyển |
| Vì sao có stockout? | Forecast, purchase order, supplier lead time, inventory accuracy | Sửa mức đặt hàng hoặc xử lý nhà cung cấp |
| Nhà cung cấp nào giao kém? | Lead time, OTIF, fill rate, defect rate | Điều chỉnh kế hoạch hoặc đánh giá nguồn cung |
| Kho nào dư, kho nào thiếu? | Stock by location, demand by location, transfer lead time | Điều chuyển hàng |
| Tồn kho có bị ghi sai? | Physical count, book quantity, movement reconciliation | Kiểm kê và điều chỉnh theo phê duyệt |

### 1.3. Phân biệt tồn kho cao với tồn kho hữu ích

Tồn kho có giá trị khi nó đáp ứng nhu cầu trong thời gian cần thiết. Một mặt hàng có lượng tồn cao nhưng không có nhu cầu, đã lỗi thời hoặc nằm ở sai địa điểm có thể làm tăng chi phí mà không cải thiện khả năng phục vụ.

Khi đọc một chỉ số tồn kho, luôn xem cùng:

- SKU và nhóm sản phẩm.
- Kho/cửa hàng/vị trí.
- Thời gian và mùa vụ.
- Tình trạng chất lượng hoặc hạn sử dụng.
- Nhu cầu thực tế và dự báo.
- Hàng đã đặt, đang vận chuyển hoặc bị giữ.
- Lead time và độ tin cậy của nguồn cung.

## 2. Hiểu đúng các trạng thái tồn kho

### 2.1. On-hand inventory

On-hand là số lượng vật lý hoặc số lượng ghi nhận đang nằm tại một địa điểm ở một thời điểm. Cần thống nhất có tính hàng hỏng, hàng cách ly, hàng chờ kiểm tra hoặc hàng ký gửi hay không.

On-hand không đồng nghĩa với lượng có thể bán hoặc sử dụng ngay.

### 2.2. Reserved và allocated inventory

- **Reserved:** hàng đã được giữ cho đơn hàng, khách hàng hoặc nhu cầu cụ thể.
- **Allocated:** hàng đã được phân bổ theo quy tắc cấp phát; cách sử dụng thuật ngữ có thể khác giữa ERP/WMS.

Không trừ reserved hoặc allocated hai lần khi tính khả dụng. Phải hiểu trạng thái đơn và quy tắc allocation của hệ thống nguồn.

### 2.3. Available inventory

Một công thức đơn giản thường gặp:

**Available = On-hand − Reserved − Quality hold**

Tùy hệ thống, cần xem thêm hàng đã allocate, hàng bị khóa, hàng chờ kiểm kê hoặc hàng không đủ điều kiện bán.

Ví dụ:

- On-hand: 500 đơn vị.
- Reserved: 80 đơn vị.
- Quality hold: 20 đơn vị.
- Available: 500 − 80 − 20 = 400 đơn vị.

Công thức thực tế cần khớp với chính sách và trường trạng thái của ERP/WMS. Không tự cộng hàng đang vận chuyển vào available tại kho hiện tại.

### 2.4. In-transit và inbound inventory

- **Inbound:** hàng đã được đặt hoặc xác nhận sẽ đến.
- **In-transit:** hàng đã rời điểm gửi và đang di chuyển.
- **Expected receipt:** lượng hàng dự kiến nhận theo lịch.
- **Received:** lượng thực tế đã nhận và được ghi nhận.

Inbound không phải lúc nào cũng chắc chắn. Một PO có thể chưa được nhà cung cấp xác nhận, bị hoãn, giao thiếu hoặc bị hủy. Dashboard cần phân biệt trạng thái và ngày dự kiến.

### 2.5. Inventory snapshot và inventory movement

Hai loại dữ liệu này phục vụ hai mục đích khác nhau:

- **Snapshot:** số dư tồn kho tại một thời điểm, thường theo ngày, SKU và địa điểm.
- **Movement:** giao dịch làm thay đổi tồn kho, như nhập, xuất, bán, hoàn trả, điều chuyển, điều chỉnh và hủy.

Snapshot hỗ trợ xem trạng thái và tính tồn bình quân. Movement hỗ trợ giải thích vì sao số dư thay đổi và đối soát lịch sử.

Không cộng các snapshot của nhiều ngày với nhau để tính tổng tồn trong kỳ. Đó là số dư tại các thời điểm khác nhau, không phải các giao dịch độc lập.

## 3. Xây dựng mô hình dữ liệu phân tích tồn kho

### 3.1. Xác định grain

Grain phải được ghi rõ cho từng fact:

| Fact | Grain gợi ý | Mục đích |
|---|---|---|
| Inventory Daily Snapshot | Một SKU × location × ngày × trạng thái tồn | Số dư theo ngày |
| Inventory Movement | Một dòng giao dịch kho | Giải thích biến động |
| Sales Order Line | Một dòng SKU trong đơn bán | Nhu cầu/đơn hàng |
| Purchase Order Line | Một dòng SKU trong PO | Đặt hàng và nhận hàng |
| Receipt Line | Một dòng SKU được nhận | Số lượng và thời điểm nhận |
| Transfer Line | Một dòng SKU trong lệnh điều chuyển | Hàng chuyển giữa địa điểm |
| Forecast | Một SKU × location × kỳ forecast × version | Nhu cầu dự báo |
| Supplier Delivery Event | Một lần giao/nhận theo PO line hoặc shipment | Lead time và OTIF |

Nếu một dòng PO có nhiều lần giao, grain của receipt event cần thể hiện từng lần nhận. Nếu gộp thành một dòng duy nhất, không thể phân tích giao thiếu hoặc giao nhiều đợt chính xác.

### 3.2. Dimension thường dùng

- DimDate: ngày, tuần, tháng, fiscal period, ngày làm việc.
- DimProduct: SKU, category, brand, unit, shelf life.
- DimLocation: warehouse, store, region, zone.
- DimSupplier: supplier, contract, tier, payment terms.
- DimCustomer hoặc sales channel nếu được phép và cần thiết.
- DimInventoryStatus: sellable, reserved, quality hold, damaged.
- DimMovementType: receipt, issue, sale, return, transfer, adjustment.
- DimPurchaseOrderStatus.
- DimForecastVersion.

### 3.3. Mô hình dạng sao

~~~mermaid
flowchart TD
    Date["Dim Date"] --> Snapshot["Fact Inventory Snapshot"]
    Product["Dim Product"] --> Snapshot
    Location["Dim Location"] --> Snapshot
    Status["Dim Inventory Status"] --> Snapshot
    Date --> Movement["Fact Inventory Movement"]
    Product --> Movement
    Location --> Movement
    Supplier["Dim Supplier"] --> PO["Fact Purchase Order Line"]
    Product --> PO
    Location --> PO
    Date --> PO
    Product --> Sales["Fact Sales Order Line"]
    Location --> Sales
    Date --> Sales
    Supplier --> Receipt["Fact Supplier Receipt"]
    Product --> Receipt
    Location --> Receipt
    Date --> Receipt
~~~

Đây là mô hình khái niệm. Trong mô hình thực tế, cần quản lý role-playing date như order date, promised date, ship date, receipt date; đồng thời xử lý quan hệ giữa PO line và nhiều receipt event.

### 3.4. Các khóa và thuộc tính cần giữ

- Business key của SKU và location.
- Surrogate key trong warehouse nếu có.
- Transaction ID và line ID.
- PO ID, PO line ID, shipment ID, receipt ID.
- Movement type và status.
- Event timestamp và load timestamp.
- Quantity, unit of measure và conversion factor.
- Unit cost, currency và valuation method.
- Source system và batch ID.
- Record validity hoặc effective date nếu dimension thay đổi theo thời gian.

Cần giữ cả thời điểm nghiệp vụ và thời điểm nạp dữ liệu để xử lý late-arriving data và truy vết.

### 3.5. Không trộn các grain trong một phép join

Một SKU có thể có nhiều sales lines, nhiều PO lines, nhiều movement lines và nhiều snapshot dates. Nếu join trực tiếp tất cả fact vào nhau theo SKU, tổng quantity hoặc amount có thể bị nhân bản.

Cách làm an toàn:

1. Xác định grain đầu ra.
2. Tổng hợp từng fact về cùng grain trước khi kết hợp.
3. Dùng dimension chung và quan hệ phù hợp.
4. Kiểm tra số dòng và control total trước/sau join.
5. Không dùng DISTINCT như cách chữa mặc định cho fan-out.

## 4. Các chỉ số cơ bản về mức tồn kho

### 4.1. On-hand quantity

Tổng số lượng đang ghi nhận tại thời điểm snapshot:

**On-hand quantity = SUM(On-hand units)**

Chỉ cộng các dòng ở cùng thời điểm và đúng phạm vi location/status. Nếu báo cáo nhiều ngày, cần chọn snapshot date hoặc dùng measure lấy số dư tại ngày cuối kỳ theo quy tắc đã duyệt.

### 4.2. Available quantity

**Available quantity = On-hand − Reserved − Non-sellable hold**

Đây là dạng tổng quát; cần điều chỉnh theo trạng thái và logic allocation của hệ thống nguồn.

### 4.3. Inventory value

Giá trị tồn kho thường được tính từ quantity và unit cost theo phương pháp định giá đã được Finance duyệt:

**Inventory value = Σ(Valuation quantity × Valuation unit cost)**

Phương pháp giá vốn có thể là FIFO, weighted average hoặc phương pháp được áp dụng theo chính sách kế toán. Không lấy giá bán nhân số lượng để gọi là inventory value theo giá vốn.

### 4.4. Average inventory

Để tính vòng quay, cần tồn kho bình quân trong cùng kỳ:

**Average inventory = (Beginning inventory value + Ending inventory value) / 2**

Đây là cách ước lượng đơn giản. Với biến động lớn theo mùa hoặc theo ngày, dùng bình quân nhiều snapshot:

**Average inventory = Average(daily inventory value over period)**

Đảm bảo giá trị tồn và COGS dùng cùng cơ sở định giá, currency và kỳ.

### 4.5. Inventory turnover

Inventory turnover cho biết giá vốn hàng bán trong kỳ tương đương bao nhiêu lần mức tồn kho bình quân:

**Inventory turnover = COGS during period / Average inventory at cost**

Ví dụ:

- COGS quý: 3,6 tỷ VND.
- Tồn kho đầu quý: 1,0 tỷ VND.
- Tồn kho cuối quý: 1,4 tỷ VND.
- Tồn bình quân đơn giản: 1,2 tỷ VND.
- Inventory turnover = 3,6 / 1,2 = 3 vòng/quý.

Không so sánh trực tiếp turnover quý với turnover năm nếu chưa chuẩn hóa kỳ. Annualized turnover có thể được ước tính bằng cách nhân tỷ lệ kỳ với hệ số quy đổi phù hợp, nhưng cần nêu rõ giả định mùa vụ.

### 4.6. Days inventory on hand (DIO)

DIO ước lượng số ngày tồn kho tương đương với tốc độ tiêu thụ giá vốn:

**DIO = Average inventory at cost / COGS during period × Number of days in period**

Với ví dụ trên:

- Average inventory = 1,2 tỷ VND.
- COGS quý = 3,6 tỷ VND.
- Số ngày kỳ = 90.
- DIO = 1,2 / 3,6 × 90 = 30 ngày.

DIO thấp thường cho thấy vốn tồn kho quay nhanh hơn, nhưng nếu quá thấp có thể tăng nguy cơ stockout. DIO cao có thể phản ánh tồn dư, mùa vụ hoặc chính sách dự trữ có chủ đích.

### 4.7. Days of cover

Days of cover thường dùng lượng tồn khả dụng so với nhu cầu bình quân theo ngày:

**Days of cover = Available quantity / Average daily demand**

Ví dụ:

- Available quantity: 400 đơn vị.
- Nhu cầu bình quân: 20 đơn vị/ngày.
- Days of cover = 400 / 20 = 20 ngày.

Nếu demand thay đổi theo mùa hoặc có forecast đáng tin cậy, nên dùng forecast demand theo các ngày tới thay cho trung bình lịch sử đơn giản.

DIO và days of cover không giống nhau: DIO thường dùng giá trị tồn và COGS; days of cover thường dùng số lượng tồn và nhu cầu đơn vị/ngày.

## 5. Theo dõi aging và tồn kho chậm luân chuyển

### 5.1. Inventory aging

Aging phân nhóm hàng theo thời gian kể từ khi nhập, sản xuất hoặc lần cuối có hoạt động phù hợp với chính sách.

Ví dụ các bucket:

- 0–30 ngày.
- 31–60 ngày.
- 61–90 ngày.
- 91–180 ngày.
- Trên 180 ngày.

Bucket phải phù hợp chu kỳ sản phẩm. Hàng tươi sống có thể cần bucket theo giờ/ngày; phụ tùng công nghiệp có thể có vòng đời dài hơn.

### 5.2. Slow-moving và non-moving

Cần định nghĩa rõ:

- **Slow-moving:** tốc độ xuất/bán thấp hơn ngưỡng trong một khoảng thời gian.
- **Non-moving:** không có giao dịch tiêu thụ trong khoảng thời gian được quy định.
- **Obsolete:** không còn khả năng sử dụng hoặc bán theo đánh giá nghiệp vụ.
- **Excess:** lượng tồn vượt nhu cầu hoặc policy stock target.

Không kết luận hàng không luân chuyển chỉ vì không có giao dịch bán nếu mặt hàng là phụ tùng dự phòng hoặc tồn chiến lược.

### 5.3. Chỉ số aging

Có thể theo dõi:

**Aged inventory value = Σ(Inventory value for items older than threshold)**

**Aged inventory share = Aged inventory value / Total inventory value × 100%**

Nên xem theo category, location, supplier, batch và expiry date. Với hàng có hạn sử dụng, cần theo dõi remaining shelf life thay vì chỉ tuổi tồn.

### 5.4. Quyết định xử lý hàng lâu ngày

Các lựa chọn có thể gồm:

- Điều chuyển tới địa điểm có nhu cầu.
- Giảm mua mới cho SKU tương ứng.
- Khuyến mại hoặc giảm giá nếu được phê duyệt.
- Trả hàng nhà cung cấp theo điều khoản.
- Sử dụng cho mục đích nội bộ.
- Thanh lý hoặc ghi giảm theo quy trình Finance.

Dashboard nên hiển thị giá trị, lượng tồn, tuổi hàng, nhu cầu dự kiến và owner chịu trách nhiệm xử lý.

## 6. Đo thiếu hàng và mức phục vụ

### 6.1. Stockout

Stockout xảy ra khi nhu cầu cần được đáp ứng nhưng lượng hàng có thể cấp phát không đủ tại thời điểm cần. Cần phân biệt stockout vật lý với stockout trên hệ thống do dữ liệu tồn không chính xác.

Một số cách đo:

- **Stockout SKU-location-day rate:** số SKU-location-day có available quantity bằng 0 trong số SKU-location-day được theo dõi.
- **Stockout event count:** số sự kiện thiếu hàng.
- **Stockout duration:** tổng thời gian thiếu hàng.
- **Lost sales estimate:** doanh số ước tính bị mất do không có hàng, cần mô hình giả định rõ.

Ví dụ stockout rate theo SKU-location-day:

**Stockout rate = Stockout SKU-location-days / Eligible SKU-location-days × 100%**

Không dùng mọi SKU trong danh mục làm mẫu số nếu một số SKU không được bán ở location đó hoặc đã ngừng kinh doanh.

### 6.2. Stockout không đồng nghĩa doanh số bằng 0

Doanh số bằng 0 có thể do:

- Không có nhu cầu.
- Cửa hàng đóng cửa.
- Sản phẩm chưa được phân phối.
- Lỗi dữ liệu bán hàng.
- Hết hàng.
- Sản phẩm bị khóa hoặc ngừng bán.

Để xác định stockout, cần kết hợp tồn khả dụng, trạng thái assortment, giờ hoạt động, đơn hàng bị từ chối hoặc backorder và nhu cầu.

### 6.3. Fill rate

Fill rate đo tỷ lệ nhu cầu hoặc đơn hàng được đáp ứng. Phải nêu rõ định nghĩa:

**Unit fill rate:**

**Unit fill rate = Units fulfilled immediately / Units ordered × 100%**

**Order fill rate:**

**Order fill rate = Orders fulfilled completely / Eligible orders × 100%**

**Line fill rate:**

**Line fill rate = Order lines fulfilled completely / Eligible order lines × 100%**

Ba chỉ số có thể khác nhau. Một đơn hàng thiếu một trong nhiều SKU có thể làm order fill rate thất bại dù unit fill rate vẫn cao.

### 6.4. Service level

Service level là thuật ngữ rộng, có thể chỉ tỷ lệ nhu cầu được đáp ứng hoặc xác suất không stockout trong chu kỳ bổ sung. Phải ghi định nghĩa cụ thể trong metric registry.

Không nhầm service level với fill rate nếu công thức và thời điểm đo khác nhau.

### 6.5. Backorder và lost sales

- **Backorder:** nhu cầu đã được ghi nhận nhưng chưa được giao đủ.
- **Lost sales:** nhu cầu không được chuyển thành đơn do không có hàng hoặc khách hàng bỏ đi.
- **Substitution:** khách chuyển sang SKU thay thế.

Lost sales thường khó đo trực tiếp vì không phải mọi khách không mua đều để lại dấu vết. Ước lượng cần nêu mô hình, giả định và độ tin cậy; không trình bày như số giao dịch thực tế.

## 7. Phân tích hiệu quả cung ứng và nhà cung cấp

### 7.1. Supplier lead time

Lead time là thời gian từ một mốc bắt đầu đến mốc kết thúc đã thống nhất.

Các cách định nghĩa:

- PO release → supplier ship.
- PO release → warehouse receipt.
- Supplier ship → warehouse receipt.
- PO confirmation → receipt complete.

Đối với replenishment, thường quan tâm lead time từ lúc phát hành PO tới lúc hàng có thể sử dụng. Nếu hàng cần kiểm tra chất lượng sau khi nhận, receipt date và available date có thể khác nhau.

Nên theo dõi median và P90 bên cạnh average vì một số đơn trễ dài có thể bị che khuất bởi trung bình.

### 7.2. On-time delivery

**On-time delivery rate = Deliveries received on or before agreed date / Eligible deliveries × 100%**

Cần xác định agreed date là ngày ban đầu hay ngày đã được hai bên xác nhận thay đổi. Nếu ngày hứa giao bị sửa sau khi trễ, lưu cả original promise date và revised promise date để tránh làm đẹp số liệu.

### 7.3. OTIF — On Time In Full

OTIF đo tỷ lệ đơn giao đúng hạn và đủ số lượng:

**OTIF = Orders delivered on time and in full / Eligible orders due × 100%**

Ví dụ:

- 100 PO line hoặc shipment đủ điều kiện đến hạn.
- 86 đơn giao đúng hạn và đủ lượng.
- OTIF = 86 / 100 × 100% = 86%.

Định nghĩa OTIF khác nhau giữa tổ chức: tính theo PO, shipment, line hay delivery appointment. Chọn một grain và giữ nhất quán.

### 7.4. Supplier fill rate

**Supplier fill rate = Quantity received / Quantity ordered and due × 100%**

Nếu nhà cung cấp giao thiếu, cần ghi nhận phần thiếu theo PO line và kỳ hạn. Không cộng lượng chưa đến hạn vào mẫu số.

### 7.5. Chất lượng nhà cung cấp

Có thể theo dõi:

- Defect rate.
- Rejected quantity.
- Damage rate.
- Documentation compliance.
- Invoice discrepancy.
- Response time.
- Lead time variability.
- OTIF và fill rate.

Không xếp hạng supplier chỉ bằng OTIF. Một nhà cung cấp có thể giao đúng hạn nhưng tỷ lệ lỗi chất lượng cao, hoặc giao trễ nhưng có nguyên nhân ngoại lệ đã được thống nhất.

### 7.6. Phân tích nguyên nhân trễ

Phân tích theo:

- Supplier.
- Product/category.
- PO type.
- Transport mode.
- Lane/route.
- Warehouse.
- Season.
- Original promised date và revised promised date.
- Receiving capacity và quality inspection time.

Mục tiêu là xác định nguyên nhân có thể hành động, không chỉ lập bảng xếp hạng nhà cung cấp.

## 8. Phân loại ABC và XYZ

### 8.1. ABC theo giá trị tiêu thụ

ABC thường phân loại SKU theo annual consumption value:

**Annual consumption value = Annual demand quantity × Unit cost**

Sắp xếp giảm dần theo giá trị tiêu thụ và tính tỷ trọng lũy kế.

Một quy ước minh họa:

- A: nhóm SKU đóng góp phần lớn giá trị tiêu thụ.
- B: nhóm đóng góp trung bình.
- C: nhóm đóng góp thấp.

Các ngưỡng 70–80% cho A, tiếp theo cho B và phần còn lại cho C chỉ là điểm khởi đầu; tổ chức cần chọn ngưỡng phù hợp.

ABC giúp ưu tiên kiểm soát vốn và công sức quản lý. Nó không đo trực tiếp mức độ quan trọng chiến lược hoặc rủi ro stockout.

### 8.2. XYZ theo độ biến động nhu cầu

XYZ phân nhóm theo độ ổn định của nhu cầu. Một thước đo thường dùng là coefficient of variation (CV):

**CV = Standard deviation of demand / Average demand**

Ví dụ phân loại có thể là:

- X: nhu cầu tương đối ổn định.
- Y: biến động vừa hoặc có mùa vụ.
- Z: biến động cao hoặc gián đoạn.

Ngưỡng CV tùy doanh nghiệp và tần suất dữ liệu. Với nhu cầu trung bình bằng 0 hoặc rất thấp, CV không ổn định; cần quy tắc riêng cho intermittent demand.

### 8.3. Kết hợp ABC/XYZ

| Nhóm | Đặc điểm | Cách quản lý tham khảo |
|---|---|---|
| AX | Giá trị cao, nhu cầu ổn định | Forecast chặt, replenishment thường xuyên |
| AZ | Giá trị cao, nhu cầu biến động | Review chuyên sâu, đặt hàng thận trọng |
| CX | Giá trị thấp, nhu cầu ổn định | Có thể tự động hóa replenishment |
| CZ | Giá trị thấp, nhu cầu khó đoán | Hạn chế tồn dư, xem xét đặt theo nhu cầu |

Không áp dụng một policy cho mọi SKU trong cùng nhóm mà bỏ qua shelf life, lead time, strategic importance và mức phục vụ cam kết.

## 9. Replenishment, reorder point và safety stock

### 9.1. Reorder point

Reorder point (ROP) là mức tồn kích hoạt đề nghị bổ sung:

**ROP = Expected demand during lead time + Safety stock**

Với nhu cầu bình quân mỗi ngày là d và lead time là L ngày:

**ROP = d × L + Safety stock**

Ví dụ:

- Nhu cầu bình quân: 20 đơn vị/ngày.
- Lead time: 5 ngày.
- Safety stock: 30 đơn vị.
- ROP = 20 × 5 + 30 = 130 đơn vị.

Khi inventory position giảm xuống ngưỡng này, hệ thống có thể đề nghị replenishment. Cần dùng inventory position phù hợp, bao gồm on-hand, inbound, reserved và backorder theo policy.

### 9.2. Safety stock

Safety stock là lượng đệm để bảo vệ trước biến động nhu cầu hoặc lead time.

Một công thức đơn giản khi lead time cố định và nhu cầu ngày biến động độc lập:

**Safety stock = z × σd × √L**

Trong đó:

- z: hệ số theo service target giả định phân phối phù hợp.
- σd: độ lệch chuẩn nhu cầu mỗi ngày.
- L: lead time tính bằng ngày.

Công thức này có giả định. Nếu lead time cũng biến động, nhu cầu có mùa vụ hoặc phân phối không phù hợp, cần mô hình khác hoặc mô phỏng.

### 9.3. Inventory position

Inventory position có thể được định nghĩa:

**Inventory position = On-hand + Confirmed inbound − Reserved − Backorders**

Cần thống nhất cách tính với ERP và replenishment policy. Không cộng PO chưa xác nhận như nguồn cung chắc chắn.

### 9.4. Replenishment dashboard

Một bảng replenishment nên có:

- SKU, location và ABC/XYZ.
- On-hand, available và inventory position.
- Forecast demand và days of cover.
- Lead time và supplier variability.
- Safety stock, ROP và target stock.
- Confirmed inbound và expected receipt date.
- Suggested order quantity.
- Exception reason.
- Buyer/owner và due date.

Suggested order là khuyến nghị dựa trên dữ liệu và policy; người có thẩm quyền vẫn cần xem MOQ, pack size, budget, capacity và ràng buộc nhà cung cấp.

## 10. Thiết kế dashboard tồn kho

### 10.1. Trang tổng quan

Một trang tổng quan cho quản lý có thể gồm:

- Inventory value.
- Available inventory value.
- Inventory turnover.
- DIO.
- Stockout rate.
- Unit/order fill rate.
- Aged/excess inventory value.
- OTIF và supplier fill rate.
- Freshness timestamp và trạng thái dữ liệu.

KPI phải có định nghĩa, kỳ đo, currency và phạm vi hiển thị.

### 10.2. Trang tồn kho và vòng quay

Nội dung:

- Inventory value theo category/location.
- Inventory turnover theo tháng/quý.
- DIO theo nhóm.
- Aging buckets.
- Slow-moving/non-moving SKU.
- Top SKU có excess value.
- Tồn kho theo trạng thái sellable/hold/damaged.

### 10.3. Trang thiếu hàng và replenishment

Nội dung:

- SKU-location dưới ROP.
- Days of cover.
- Forecast demand trong lead time.
- Backorder và lost sales estimate.
- Inbound PO và expected receipt.
- Safety stock breach.
- Suggested transfer/replenishment.
- Exception age và action owner.

### 10.4. Trang hiệu quả nhà cung cấp

Nội dung:

- OTIF.
- Supplier fill rate.
- Median/P90 lead time.
- Lead time variability.
- Defect/rejection rate.
- PO lines overdue.
- Quantity short.
- Trend theo supplier, category và route.

### 10.5. Bộ lọc và drill-down

Bộ lọc hữu ích:

- Snapshot date.
- Region/location/warehouse.
- SKU/category/brand.
- Supplier.
- Inventory status.
- ABC/XYZ.
- PO status.
- Order channel.

Drill path có thể đi từ company → region → warehouse/store → category → SKU → movement/PO/receipt. Chỉ mở chi tiết người dùng được phép xem.

### 10.6. Thiết kế cảnh báo

Ví dụ cảnh báo:

- Available dưới safety stock.
- Days of cover nhỏ hơn lead time.
- PO overdue.
- OTIF giảm dưới ngưỡng.
- Aged inventory value tăng bất thường.
- Snapshot không cập nhật.
- Inventory reconciliation variance vượt tolerance.

Mỗi cảnh báo cần có owner, severity, thời điểm phát hiện và hành động tiếp theo. Tránh cảnh báo mọi SKU có tồn thấp nếu SKU đó đã ngừng bán hoặc không còn nhu cầu.

## 11. Kiểm soát chất lượng và đối soát tồn kho

### 11.1. Reconciliation số dư

Một phép đối soát cơ bản:

**Closing on-hand = Opening on-hand + Receipts + Returns + Transfers in − Issues − Sales − Transfers out ± Adjustments**

Công thức cần điều chỉnh theo hệ thống, movement type và thời điểm ghi nhận. Tránh tính một giao dịch bán vừa là sales issue vừa là warehouse issue hai lần.

### 11.2. Inventory record accuracy

Có thể đo theo nhiều cách:

- Tỷ lệ SKU-location khớp giữa hệ thống và kiểm kê.
- Tỷ lệ dòng kiểm kê trong tolerance.
- Absolute quantity variance.
- Value variance.

Ví dụ:

**Count accuracy = Count lines within approved tolerance / Total count lines × 100%**

Nếu cần đánh giá giá trị rủi ro, theo dõi thêm:

**Inventory value variance = Σ |System value − Count value|**

Không dùng một tỷ lệ dòng khớp để che giấu sai lệch giá trị lớn ở một vài SKU.

### 11.3. Kiểm tra dữ liệu

Một số rule:

- SKU và location phải tồn tại trong master data.
- Unit of measure phải có conversion hợp lệ.
- Movement phải có transaction ID duy nhất theo nguồn.
- Quantity âm phải thuộc loại nghiệp vụ được phép.
- Receipt không vượt PO quantity nếu không có lý do được duyệt.
- Receipt date không trước PO release date nếu không phải dữ liệu chuyển đổi đặc biệt.
- Snapshot có đủ SKU-location trong phạm vi dự kiến.
- Reserved quantity không vượt quy tắc allocation.
- Không có duplicate movement do nạp lại batch.
- Tổng movement khớp thay đổi snapshot theo tolerance.

### 11.4. Xử lý snapshot và movement khác thời điểm

Snapshot cuối ngày có thể được tạo trước khi tất cả movement trong ngày được ghi nhận. Cần xác định cutoff, timezone và late-arriving transaction.

Khi đối soát, dùng cùng cutoff và trạng thái transaction. Nếu movement đến muộn, ghi nhận điều chỉnh và cập nhật lại lịch sử theo chính sách.

### 11.5. Đơn vị đo và currency

Một SKU có thể được mua theo thùng, lưu theo hộp và bán theo đơn vị. Cần có conversion factor theo effective date nếu thay đổi.

Không cộng trực tiếp các quantity khác đơn vị. Inventory value cần dùng unit cost và currency conversion theo chính sách Finance; lưu tỷ giá, ngày tỷ giá và phương pháp định giá để có thể truy vết.

## 12. Phân tích nguyên nhân tồn dư và thiếu hàng

### 12.1. Nguyên nhân tồn dư

- Forecast cao hơn nhu cầu thực tế.
- MOQ hoặc batch size lớn.
- Lead time dài dẫn tới đặt sớm và quá nhiều.
- Nhu cầu giảm hoặc sản phẩm lỗi thời.
- Phân bổ sai địa điểm.
- PO trùng hoặc không hủy khi kế hoạch đổi.
- Mùa vụ kết thúc.
- Hàng trả về không được xử lý đúng trạng thái.

### 12.2. Nguyên nhân stockout

- Forecast thấp.
- Reorder point hoặc safety stock không phù hợp.
- Supplier lead time trễ hoặc biến động.
- PO phát hành muộn.
- Receipt/quality inspection kéo dài.
- Inventory record sai.
- Allocation ưu tiên sai.
- Điều chuyển không kịp.
- Nhu cầu tăng đột biến hoặc khuyến mại không được phối hợp với cung ứng.

### 12.3. Dùng phân tích driver

Có thể phân rã stockout theo:

- Demand variance.
- Forecast bias.
- Supplier delay.
- Internal processing delay.
- Inventory accuracy.
- Allocation rule.
- Transfer lead time.

Một phân tích tốt phân biệt nguyên nhân trực tiếp với nguyên nhân gốc. Ví dụ stockout trực tiếp do available bằng 0, nhưng nguyên nhân gốc có thể là PO phát hành trễ hoặc forecast bias kéo dài.

## 13. Thực hành theo các quyết định tồn kho

### 13.1. Quyết định bổ sung hàng

Câu hỏi:

- SKU nào dưới ROP?
- Demand trong lead time là bao nhiêu?
- Safety stock có phù hợp không?
- Inbound nào đã được xác nhận?
- MOQ, pack size và budget có đáp ứng không?

Đầu ra: đề nghị mua, số lượng, supplier, ngày cần hàng và người phê duyệt.

### 13.2. Quyết định điều chuyển

Câu hỏi:

- Kho nào thiếu và kho nào dư?
- Hàng có thể bán/điều chuyển được không?
- Chi phí và thời gian vận chuyển?
- Sau điều chuyển, kho gửi còn đủ safety stock không?
- Có hạn sử dụng hoặc ràng buộc lô hàng không?

Đầu ra: nguồn gửi, đích nhận, SKU, quantity, ETA và người chịu trách nhiệm.

### 13.3. Quyết định giảm tồn

Câu hỏi:

- SKU nào có aging hoặc excess value cao?
- Nhu cầu tương lai có đủ hấp thụ không?
- Có thể trả supplier, chuyển location hay giảm giá?
- Tác động tới margin và service level?
- Có cần ghi giảm hoặc hủy theo policy?

Đầu ra: danh sách SKU, phương án, mức giảm mục tiêu, owner và ngày review.

### 13.4. Quyết định đánh giá supplier

Câu hỏi:

- Supplier nào có OTIF và fill rate thấp?
- Lead time biến động ở tuyến hoặc SKU nào?
- Có lỗi chất lượng hoặc giao thiếu?
- Nguyên nhân thuộc supplier hay receiving process?
- Có nguồn thay thế và rủi ro chuyển đổi?

Đầu ra: corrective action, review contract, buffer tạm thời hoặc phân bổ lại đơn hàng.

## 14. Áp dụng bằng công cụ BI và bảng tính

### 14.1. Excel

Excel phù hợp để:

- Đối soát snapshot và movement.
- Dùng PivotTable phân tích tồn theo SKU/location.
- Dùng SUMIFS, XLOOKUP hoặc Power Query để kết hợp bảng.
- Tạo aging bucket và exception list.
- Xây mẫu replenishment cho nhóm nhỏ.

Khi dữ liệu lớn hoặc nhiều người cùng dùng, cần kiểm soát nguồn, version và logic; tránh để mỗi analyst có một workbook với công thức khác nhau.

### 14.2. Power BI

Power BI phù hợp để:

- Xây semantic model dùng chung.
- Tạo measure inventory value, turnover, DIO, cover, stockout và OTIF.
- Dùng date table và snapshot logic để phân tích theo thời gian.
- Dùng RLS theo region/warehouse khi cần.
- Theo dõi refresh và chất lượng dữ liệu.

Với snapshot, cần thiết kế measure lấy số dư đúng ngày hoặc cuối kỳ, không cộng tất cả ngày. Measure average inventory cần xác định rõ cách bình quân theo ngày hoặc đầu/cuối kỳ.

### 14.3. Tableau

Tableau có thể dùng để:

- Phân tích aging và supplier performance.
- Dùng calculated fields cho days of cover và variance.
- Dùng parameters để chuyển metric hoặc kỳ phân tích.
- Dùng LOD phù hợp khi cần tính ở grain SKU-location.
- Tạo dashboard exception và drill-down.

Cần kiểm tra filter order và level of detail để tránh tính turnover hoặc stockout trên sai grain.

### 14.4. Looker

Looker có thể dùng để:

- Định nghĩa dimension, measure và Explore theo semantic layer.
- Chuẩn hóa inventory snapshot, movement, PO và receipt.
- Dùng derived table hoặc aggregate awareness phù hợp với quy mô.
- Tạo dashboard theo role và domain.
- Quản lý metric definition trong LookML và version control.

Cần xác định measure type đúng; không dùng sum cho số dư snapshot qua nhiều ngày.

### 14.5. Google Sheets và cộng tác

Google Sheets có thể phù hợp với action register hoặc danh sách ngoại lệ quy mô nhỏ. Không nên biến một bảng cộng tác thủ công thành nguồn chuẩn duy nhất cho inventory ledger. Quyền chỉnh sửa, lịch sử thay đổi và owner phải rõ.

## 15. Lỗi phân tích thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
|---|---|---|
| Cộng snapshot nhiều ngày | Đếm lặp số dư theo thời điểm | Chọn snapshot date hoặc tính average |
| Dùng on-hand làm available | Bỏ qua reserved/hold | Xác định trạng thái và công thức khả dụng |
| Dùng sales units làm COGS | Sai cơ sở giá trị cho turnover | Dùng COGS và inventory value theo cost |
| So sánh turnover khác kỳ | Không chuẩn hóa thời lượng và mùa vụ | Chuẩn hóa kỳ hoặc annualize có ghi giả định |
| Dùng stockout khi sales = 0 | Không phân biệt thiếu nhu cầu với hết hàng | Kết hợp stock, assortment, hours và demand |
| Tính fill rate không nêu mẫu số | Các nhóm dùng định nghĩa khác nhau | Chọn unit/order/line fill rate |
| OTIF theo revised date duy nhất | Có thể che trễ so với cam kết ban đầu | Lưu original và revised promise date |
| Join nhiều fact theo SKU | Gây fan-out và nhân bản quantity | Tổng hợp về grain chung trước join |
| Cộng quantity khác UOM | Đơn vị không tương thích | Chuẩn hóa conversion factor |
| Xếp hạng supplier chỉ theo average lead time | Bỏ qua biến động và chất lượng | Xem median, P90, OTIF, fill và defect |
| Đánh dấu hàng chậm chỉ theo tuổi | Không xét nhu cầu và tính chiến lược | Kết hợp aging, forecast và policy |
| Dùng forecast như nhu cầu chắc chắn | Bỏ qua sai số và bias | Theo dõi forecast accuracy/bias và scenario |

## 16. Checklist xây dựng báo cáo tồn kho

### 16.1. Dữ liệu và mô hình

- [ ] Grain của snapshot, movement, sales, PO và receipt được ghi rõ.
- [ ] SKU, location, supplier và date dimension có khóa ổn định.
- [ ] Quantity có UOM và conversion factor.
- [ ] Unit cost, currency và valuation method được thống nhất.
- [ ] Event time và load time được lưu.
- [ ] Quan hệ fact không gây fan-out.
- [ ] Late-arriving data và duplicate có quy tắc xử lý.

### 16.2. Chỉ số và phân tích

- [ ] On-hand, reserved, hold và available được phân biệt.
- [ ] Inventory value dùng cơ sở giá vốn phù hợp.
- [ ] Turnover và DIO dùng cùng kỳ và cơ sở cost.
- [ ] Days of cover dùng demand unit/day rõ ràng.
- [ ] Aging bucket và non-moving policy được định nghĩa.
- [ ] Stockout có eligible denominator.
- [ ] Fill rate ghi rõ unit/order/line.
- [ ] OTIF có grain và promised date rõ.
- [ ] Lead time theo dõi cả average/median/P90 khi cần.
- [ ] ABC/XYZ có ngưỡng và kỳ tính được công bố.

### 16.3. Dashboard và vận hành

- [ ] Có tổng quan, vòng quay, thiếu hàng và supplier performance.
- [ ] Có filter theo thời gian, SKU, category, location và supplier.
- [ ] Có freshness timestamp và trạng thái dữ liệu.
- [ ] Cảnh báo có owner, severity và action.
- [ ] Có đối soát inventory movement với snapshot.
- [ ] Quyền truy cập theo domain/location được kiểm tra.
- [ ] Metric definition và nguồn dữ liệu có thể truy vết.

## 17. Bài tập thực hành

Một doanh nghiệp bán lẻ có hai kho và nhiều cửa hàng. Nhóm BI được giao xây dashboard để giảm thiếu hàng nhưng không làm tăng tồn kho quá mức. Các số liệu dưới đây là giả định độc lập cho từng bài.

### Bài 1 — Phân biệt trạng thái tồn

Một SKU tại kho có:
- On-hand: 500 đơn vị.
- Reserved: 80 đơn vị.
- Quality hold: 20 đơn vị.
- Inbound đã xác nhận: 150 đơn vị.

Tính available tại thời điểm hiện tại và nêu lượng nào có thể được xem là nguồn cung tương lai.

### Bài 2 — Tính inventory turnover và DIO

Trong quý:
- COGS: 3,6 tỷ VND.
- Tồn kho đầu quý: 1,0 tỷ VND.
- Tồn kho cuối quý: 1,4 tỷ VND.
- Số ngày kỳ: 90.

Tính average inventory, turnover và DIO theo phương pháp bình quân đầu/cuối kỳ.

### Bài 3 — Tính days of cover và ROP

Một SKU có:
- Available: 400 đơn vị.
- Nhu cầu bình quân: 20 đơn vị/ngày.
- Lead time: 5 ngày.
- Safety stock: 30 đơn vị.

Tính days of cover và reorder point. Nêu tín hiệu nào cho thấy cần xem xét đặt hàng.

### Bài 4 — Tính fill rate và OTIF

Trong kỳ có 100 đơn hàng đến hạn:
- 86 đơn giao đúng hạn và đủ lượng.
- 92 đơn giao đủ lượng nhưng 6 đơn trong số này trễ.
- Tổng số lượng đặt: 10.000 đơn vị.
- Số lượng được giao ngay theo cam kết: 9.300 đơn vị.

Tính order OTIF và unit fill rate. Giải thích vì sao hai chỉ số khác nhau.

### Bài 5 — Đánh giá tồn kho chậm luân chuyển

Một category có tổng inventory value 2 tỷ VND, trong đó hàng trên 90 ngày có giá trị 500 triệu VND. Tính aged inventory share. Nêu dữ liệu bổ sung cần có trước khi đề nghị giảm giá hoặc thanh lý.

### Bài 6 — Đánh giá supplier performance

Một supplier có 50 delivery đủ điều kiện:
- 42 delivery đúng hạn.
- 45 delivery đủ số lượng.
- 39 delivery vừa đúng hạn vừa đủ lượng.

Tính on-time rate, supplier fill/order-complete rate theo định nghĩa được nêu và OTIF. Nêu các phân tích tiếp theo cần thực hiện.

### Bài 7 — Phát hiện lỗi mô hình dữ liệu

Một analyst join Inventory Snapshot theo SKU với Sales Order Lines theo SKU và ngày, sau đó cộng inventory quantity trên kết quả. Hãy giải thích nguy cơ fan-out và đề xuất cách sửa để tính tồn cuối ngày và doanh số đúng.

### Bài 8 — Thiết kế dashboard và hành động

Đề xuất bốn trang dashboard: tổng quan, inventory health, replenishment/stockout và supplier performance. Với mỗi trang, nêu KPI, bộ lọc, cảnh báo và người nhận hành động.

## 18. Gợi ý tự đối chiếu

### Bài 1

- Available = 500 − 80 − 20 = 400 đơn vị.
- Inbound đã xác nhận = 150 đơn vị, là nguồn cung tương lai theo trạng thái PO/shipment.
- Không cộng inbound vào available hiện tại tại kho; hiển thị riêng expected/inbound quantity và ngày dự kiến nhận.

Cần kiểm tra inbound đã được supplier xác nhận chưa, ngày nhận có đáng tin cậy không và hàng có phải qua quality inspection hay không.

### Bài 2

- Average inventory = (1,0 + 1,4) / 2 = 1,2 tỷ VND.
- Inventory turnover = 3,6 / 1,2 = 3 vòng/quý.
- DIO = 1,2 / 3,6 × 90 = 30 ngày.

Kết quả sử dụng tồn kho bình quân đầu/cuối kỳ. Nếu tồn biến động mạnh, nên tính average từ daily snapshots.

### Bài 3

- Days of cover = 400 / 20 = 20 ngày.
- Demand during lead time = 20 × 5 = 100 đơn vị.
- ROP = 100 + 30 = 130 đơn vị.

Inventory position cần được tính theo policy. Nếu inventory position giảm tới 130 đơn vị hoặc thấp hơn, cần xem xét replenishment; quyết định cuối còn phụ thuộc inbound, MOQ, budget và forecast.

### Bài 4

- Order OTIF = 86 / 100 × 100% = 86%.
- Unit fill rate = 9.300 / 10.000 × 100% = 93%.

OTIF yêu cầu đồng thời đúng hạn và đủ lượng ở cấp đơn. Unit fill rate đo tỷ lệ số lượng được đáp ứng. Một số đơn giao đủ nhưng trễ vẫn đóng góp vào unit fill rate, nhưng không được tính là OTIF.

### Bài 5

- Aged inventory share = 500 triệu / 2 tỷ × 100% = 25%.

Trước khi giảm giá hoặc thanh lý, cần xem SKU-level demand, forecast, margin, expiry/shelf life, strategic spare requirement, location, supplier return terms và khả năng điều chuyển. Hàng trên 90 ngày không tự động là hàng lỗi thời.

### Bài 6

- On-time rate = 42 / 50 × 100% = 84%.
- Order-complete rate = 45 / 50 × 100% = 90%.
- OTIF = 39 / 50 × 100% = 78%.

Cần phân tích delivery trễ, giao thiếu, supplier, SKU, route, original/revised promise date và lỗi chất lượng. Nếu mẫu số theo delivery nhưng tổ chức đo OTIF theo PO line, phải tính lại ở grain được quy định.

### Bài 7

Một SKU có nhiều snapshot rows và nhiều sales order lines. Khi join theo SKU và ngày, mỗi snapshot row có thể lặp theo số sales lines; cộng inventory sau join sẽ bị nhân lên.

Cách sửa:

1. Tổng hợp inventory về một dòng theo SKU-location-snapshot date.
2. Tổng hợp sales về một dòng theo SKU-location-order date.
3. Kết hợp hai tập đã aggregate ở grain chung hoặc dùng các fact riêng trong semantic model.
4. Dùng measure lấy snapshot cuối kỳ cho closing stock.
5. Kiểm tra control total trước và sau join.

### Bài 8

Một thiết kế tham khảo:

| Trang | KPI | Bộ lọc | Cảnh báo | Người nhận |
|---|---|---|---|---|
| Tổng quan | Inventory value, turnover, DIO, stockout, OTIF | Date, region, category | KPI lệch ngưỡng | Supply Chain Manager |
| Inventory health | Aging, excess value, available, inventory accuracy | SKU, location, status, ABC/XYZ | Aged/excess tăng | Inventory Planner |
| Replenishment | Days of cover, ROP, safety stock, backorder | SKU, store, supplier | Cover dưới lead time | Buyer/Store Operations |
| Supplier performance | OTIF, fill rate, lead time P90, defect rate | Supplier, route, category | PO overdue, OTIF thấp | Procurement/Supplier Manager |

Mỗi cảnh báo cần ghi điều kiện, mức độ ưu tiên, owner, due date và link tới chi tiết. Dashboard giúp phát hiện và phân tích; lệnh mua hoặc điều chuyển vẫn cần theo quy trình phê duyệt.

**Ghi nhớ:** Phân tích tồn kho phải kết hợp số dư, nhu cầu, giao dịch, đơn mua và thời gian cung ứng. Inventory turnover và DIO mô tả hiệu quả sử dụng vốn; days of cover và ROP hỗ trợ quyết định bổ sung; stockout, fill rate và OTIF phản ánh mức phục vụ; aging và supplier performance chỉ ra rủi ro cần xử lý. Chỉ số đáng tin cậy khi grain, mẫu số, trạng thái tồn và nguồn dữ liệu được định nghĩa rõ, sau đó chuyển thành hành động có owner và thời hạn.

