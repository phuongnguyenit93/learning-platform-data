# Thiết kế vùng tiếp nhận, vùng xử lý và dữ liệu sẵn sàng phân tích

Trong **Business Intelligence (BI)**, dữ liệu từ POS, CRM, ERP, bảng tính và dịch vụ đám mây thường khác nhau về cấu trúc, cách định danh, thời gian cập nhật và quy tắc nghiệp vụ. Đưa tất cả nguồn thẳng vào một dashboard khiến việc đối soát, tái xử lý, quản lý thay đổi và thống nhất KPI trở nên khó khăn. Một kiến trúc tích hợp phù hợp sẽ tổ chức dữ liệu theo các vùng có **mục đích, tiêu chí chất lượng và trách nhiệm rõ ràng**.

Bài học thuộc phần **Tích hợp dữ liệu**, hướng dẫn thiết kế ba vùng chính:

1. **Vùng tiếp nhận (landing/raw):** lưu và truy vết dữ liệu đã nhận từ nguồn, với biến đổi tối thiểu.
2. **Vùng xử lý (staging/standardized):** kiểm tra, chuẩn hóa, làm sạch, xác định khóa và xử lý thay đổi.
3. **Vùng sẵn sàng phân tích (curated/serving/data mart):** cung cấp bảng sự kiện, chiều phân tích, quy tắc KPI và dữ liệu được nghiệm thu cho Excel, Power BI, Tableau hoặc Looker.

Tên gọi của các vùng có thể khác nhau giữa các nền tảng. Điều quan trọng là **trách nhiệm của từng vùng**, điều kiện được chuyển dữ liệu sang bước tiếp theo và cách truy ngược số liệu từ báo cáo về nguồn.

## 1. Vì sao cần tách vùng dữ liệu?

Giả sử doanh nghiệp bán lẻ nhận dữ liệu từ ba hệ thống:

- **POS:** đơn hàng, dòng bán, hoàn tiền, thời điểm thanh toán và cửa hàng.
- **Tệp danh mục sản phẩm:** mã sản phẩm, tên, nhóm hàng, đơn vị tính; có thể được cập nhật bởi bộ phận sản phẩm.
- **CRM API:** thông tin khách hàng, mã CRM và phân khúc hiện tại.

Báo cáo cần **doanh thu bán, giá trị hoàn và doanh thu thuần theo ngày, cửa hàng và nhóm sản phẩm**, phát hành vào sáng ngày hôm sau. Nếu trực tiếp JOIN bảng dòng bán với danh mục sản phẩm chưa kiểm tra khóa, một mã sản phẩm bị trùng trong tệp có thể làm doanh thu bị nhân đôi. Nếu chỉ giữ bản đã làm sạch mà xóa mọi dữ liệu gốc, khi xuất hiện sai lệch sẽ không còn bằng chứng để xác định nguồn gây lỗi.

Tách vùng giúp trả lời các câu hỏi khác nhau:

| Câu hỏi | Vùng chịu trách nhiệm chính |
|---|---|
| Nguồn thực sự đã gửi gì, vào lúc nào, phiên bản nào? | Tiếp nhận |
| Dữ liệu có hợp lệ, chuẩn kiểu, trùng khóa hoặc sai ánh xạ không? | Xử lý |
| Những bản ghi nào được tính vào KPI, theo grain và công thức nào? | Sẵn sàng phân tích |
| Số trên dashboard khác POS vì sao? | Truy vết qua cả ba vùng |
| Khi công thức hoặc nguồn thay đổi, có tính lại được lịch sử không? | Vùng tiếp nhận và xử lý có lưu dấu vết, vùng phân tích có phiên bản |

**Ba vùng không nhất thiết là ba hệ thống hay ba cơ sở dữ liệu riêng.** Với quy mô nhỏ, chúng có thể là ba schema trong một database hoặc các bước Power Query được tổ chức rõ. Với quy mô lớn, chúng có thể nằm trong object storage, lakehouse và warehouse. Kiến trúc phải tương xứng với độ phức tạp dữ liệu, yêu cầu bảo mật, thời gian cập nhật và khả năng vận hành.

## 2. Luồng tích hợp tổng thể

~~~text
 POS Database         CSV/XLSX sản phẩm          CRM API
      |                       |                     |
      +-----------------------+---------------------+
                              |
                     Thu thập có kiểm soát
                              |
                              v
                 [1. LANDING / RAW]
          Dữ liệu nhận nguyên dạng, dấu thời gian,
                 nguồn, phiên bản, mã lần nạp
                              |
                       Kiểm tra ban đầu
                              |
                              v
                 [2. STAGING / STANDARDIZED]
          Chuẩn kiểu, mã, UTC/ngày nghiệp vụ;
          khóa, deduplicate, kiểm tra lỗi, xử lý
                    dữ liệu đến muộn
                              |
                     Kiểm tra và đối soát
                              |
                              v
                  [3. CURATED / SERVING]
            Fact + Dimension + định nghĩa KPI
            phân quyền, lịch sử, bảng tổng hợp
                              |
                              v
              Excel / Power BI / Tableau / Looker
                              |
                     Báo cáo và quyết định
~~~

Một bản ghi nên có khả năng được lần theo từ **dòng dashboard → dòng fact → dòng staging → bản ghi/tệp API/nguồn đã nhận**, thông qua mã nguồn, khóa nghiệp vụ, mã lần nạp và thông tin phiên bản. Cơ chế truy vết này được gọi là **data lineage**.

## 3. Thiết kế vùng tiếp nhận (landing/raw)

### 3.1. Mục đích

Vùng tiếp nhận lưu **dữ liệu như hệ thống nguồn cung cấp**, kèm metadata để phân biệt lần nhận, phạm vi và tình trạng tải. Vai trò chính là **làm bằng chứng, kiểm tra đầu vào và hỗ trợ nạp lại khi lỗi**.

Các nguyên tắc:

- Giữ bản nhận **gần với nguyên gốc nhất có thể**, hạn chế đổi kiểu, cắt cột hoặc sửa giá trị tại đây.
- Không đánh dấu dữ liệu “đã đúng nghiệp vụ” chỉ vì nhận thành công. Một tệp CSV đọc được vẫn có thể có mã thiếu hoặc số tiền sai.
- Ghi metadata kỹ thuật: nguồn, tên tệp/endpoint, mã lần chạy, thời điểm nhận, khoảng dữ liệu truy xuất, số dòng, checksum nếu phù hợp, phiên bản schema.
- Tránh ghi đè dữ liệu đã nhận khi cần lưu vết; có thể lưu theo lần nhận và chính sách lưu giữ. Nếu pháp luật hoặc chính sách yêu cầu xóa dữ liệu cá nhân, phải áp dụng quy trình xóa tương ứng ở mọi vùng, không viện lý do “raw bất biến” để giữ mãi.
- Tách rõ **bản tải thành công** với bản tải thiếu/trục trặc; việc có file trong thư mục chưa chứng minh lô dữ liệu hoàn chỉnh.

### 3.2. Ví dụ cấu trúc lưu trữ

~~~text
landing/
  pos/
    sales_line/ingest_date=2026-11-07/run_id=R001/
    return_line/ingest_date=2026-11-07/run_id=R001/
  product_catalog/
    file_date=2026-11-06/run_id=R002/
  crm/
    customers/ingest_date=2026-11-07/run_id=R003/
~~~

Các đường dẫn chỉ minh họa cách tổ chức. Nên tách **ngày nạp (ingest_date)** khỏi **ngày nghiệp vụ** của bản ghi: giao dịch của ngày 06/11 có thể được nhận vào ngày 07/11 vì nguồn xử lý chậm. Nếu chỉ phân vùng raw theo ngày kinh doanh, sẽ khó quan sát bản ghi đến muộn và các lần gửi lại.

Một bảng/manifest đi kèm có thể có:

| Trường metadata | Ý nghĩa |
|---|---|
| source_system | Nguồn dữ liệu, ví dụ POS, CRM, product_catalog |
| source_object | Bảng, endpoint hoặc tên tệp nguồn |
| run_id | Mã duy nhất của lượt thu thập |
| received_at_utc | Thời điểm hệ thống tích hợp nhận xong dữ liệu |
| source_snapshot_at | Mốc snapshot do nguồn xác nhận, nếu có |
| extraction_from / extraction_to | Khoảng đồng bộ; phải ghi rõ là thời gian gì |
| schema_version | Phiên bản cấu trúc nguồn, nếu có |
| record_count | Số bản ghi/đối tượng đã nhận |
| source_checksum | Mã kiểm tra nội dung nếu khả thi |
| ingest_status | RECEIVED, FAILED, QUARANTINED hoặc trạng thái đã quy định |

Một lô tải cần được đánh dấu **sẵn sàng cho xử lý** chỉ sau khi xác nhận đủ trang API, đủ phần tệp và các kiểm tra nhận dữ liệu cơ bản. Nếu tệp vẫn đang được ghi, không được đọc như bản hoàn chỉnh.

### 3.3. Điều kiện đầu vào theo loại nguồn

| Loại nguồn | Việc cần kiểm soát tại landing |
|---|---|
| Database | Quyền chỉ đọc, khoảng trích xuất, snapshot nhất quán, khóa, thời điểm bắt đầu/kết thúc và khả năng nguồn cập nhật bản ghi sau khi lấy |
| CSV/XLSX | Encoding, sheet/vùng dữ liệu, tên cột, số dòng, mốc snapshot, tín hiệu file đã ghi xong, phiên bản và cách phân biệt file gửi lại |
| API | Token/quyền truy cập, phân trang, mã lỗi, quota, checkpoint, retry có giới hạn, bản ghi bị xóa hoặc sửa ngược kỳ |
| Cloud storage/warehouse | Dataset/schema nguồn, snapshot hoặc partition nhận, vị trí dữ liệu, phiên bản và quyền truy xuất |

**Không coi việc lấy được một trang API là hoàn tất lượt nạp.** Chỉ xác nhận checkpoint sau khi toàn bộ trang thuộc lượt đã được lưu thành công. Khi nhận lại trang đã lưu, sử dụng khóa định danh hoặc checksum phù hợp để tránh bản sao không chủ ý.

## 4. Thiết kế vùng xử lý (staging/standardized)

### 4.1. Mục đích

Staging biến dữ liệu nguồn đa dạng thành **cấu trúc chuẩn hóa và có thể kiểm thử**. Đây là nơi giải quyết khác biệt kỹ thuật và kiểm tra chất lượng có thể áp dụng trước khi dữ liệu vào mô hình báo cáo.

Công việc thường gặp:

1. **Chuẩn kiểu:** chuỗi, ngày giờ, số thập phân, số lượng, mã có số 0 đầu; chuyển đổi có kiểm soát, không tự suy giá trị không hợp lệ.
2. **Chuẩn đơn vị:** tiền tệ, đơn vị sản phẩm, múi giờ; lưu đơn vị gốc và cách chuyển đổi khi cần.
3. **Chuẩn hóa khóa:** áp dụng mã nguồn và ánh xạ các mã sản phẩm, cửa hàng, khách hàng. Không ghép hai mã cùng tên mà chưa có quy tắc nhận dạng.
4. **Chống trùng và xử lý cập nhật:** xác định khóa nghiệp vụ, phiên bản bản ghi, cột thời gian cập nhật hay CDC; không xóa mọi bản ghi giống nhau vì có thể là giao dịch hợp lệ khác nhau.
5. **Xác định grain và quan hệ:** mỗi dòng staging đại diện cho một loại sự kiện cụ thể; không gộp dòng đơn với khoản thanh toán khiến số tiền bị nhân khi JOIN.
6. **Kiểm tra ngoại lệ:** NULL, khóa trùng, số âm không hợp lệ, mã không tra được, công thức sai, dữ liệu đến muộn.
7. **Lưu kết quả kiểm tra:** trạng thái pass/fail, bản ghi lỗi, quy tắc lỗi, thời gian xử lý và số liệu đối soát.

### 4.2. Hợp đồng dữ liệu cho các bảng staging

Ví dụ một số bảng có thể tạo sau khi xử lý:

| Bảng | Grain | Khóa minh họa | Ý nghĩa |
|---|---|---|---|
| stg_sales_line | Một dòng sản phẩm trong một đơn bán hợp lệ | source_system + order_id + line_no | Số lượng bán, giá, chiết khấu, thời điểm xác nhận bán |
| stg_return_line | Một dòng sản phẩm được hoàn trong một giao dịch hoàn | source_system + return_id + return_line_no | Số lượng và tiền hoàn, mã dòng bán gốc |
| stg_product | Một sản phẩm hoặc một phiên bản danh mục theo thời gian | source_system + product_id + version | Mã, tên, nhóm hàng và thời gian hiệu lực |
| stg_customer | Một khách hàng/phiên bản thuộc tính tùy nguồn | source_system + customer_id + version | Ánh xạ mã, phân khúc hoặc trạng thái khách hàng |

Định nghĩa khóa phải được điều chỉnh theo nguồn thực tế. Nếu **order_id** chỉ duy nhất trong từng cửa hàng, khóa còn cần **store_id**. Nếu API gửi cùng giao dịch nhiều lần với cùng khóa nhưng nội dung cập nhật, cần chọn bản ghi hợp lệ theo **quy tắc phiên bản và thứ tự sự kiện**, không chỉ giữ dòng cuối theo thứ tự đến.

### 4.3. Các trạng thái xử lý cần tách biệt

| Trạng thái | Xử lý |
|---|---|
| VALID | Đạt mọi kiểm tra bắt buộc và được chuyển sang lớp curated |
| WARNING | Có vấn đề được quy định là không chặn, ví dụ thuộc tính mô tả tùy chọn trống; có thể chuyển tiếp kèm cờ |
| QUARANTINED | Thiếu khóa, tiền sai hoặc không bảo đảm grain; cách ly khỏi KPI chính thức |
| RETRYABLE | Lỗi tạm thời do phụ thuộc/khóa danh mục chưa đồng bộ, cho phép thử lại theo quy trình |
| REJECTED | Bản ghi ngoài phạm vi hoặc không thể dùng theo quy tắc đã duyệt; phải lưu lý do hoặc dấu vết theo chính sách |

**Không biến dữ liệu sai thành đúng bằng cách tùy tiện điền 0, nối tên gần giống hoặc bỏ dòng không có thông báo.** Hành động xử lý ngoại lệ ảnh hưởng KPI phải có quy tắc được chủ nghiệp vụ chấp thuận.

## 5. Vùng sẵn sàng phân tích (curated/serving/data mart)

### 5.1. Mục đích

Đây là vùng dữ liệu đã đáp ứng tiêu chí chất lượng và được thiết kế theo **câu hỏi, chiều phân tích và chỉ số kinh doanh**. Dữ liệu ở đây có thể là bảng fact/dimension ở mức chi tiết, bảng tổng hợp, materialized view hoặc mô hình semantic; **không bắt buộc đã được cộng gộp**.

Các nguyên tắc thiết kế:

- **Nêu grain của fact:** một dòng bán/hoàn, một giao dịch thanh toán, hoặc một snapshot tồn kho. Một fact không được đổi grain âm thầm.
- **Tách chiều phân tích:** ngày, sản phẩm, cửa hàng, khách hàng; mỗi khóa dimension phải xác định được bản ghi phù hợp.
- **Định nghĩa KPI tại một nơi:** ví dụ giá trị bán, tiền hoàn, doanh thu thuần, số đơn. Định nghĩa phải ghi phạm vi, thời điểm ghi nhận, tiền tệ, trạng thái và phép cộng.
- **Quản lý lịch sử:** thuộc tính sản phẩm thay đổi thì cần quyết định phân tích theo nhóm hàng hiện tại hay nhóm tại thời điểm giao dịch.
- **Công bố chất lượng và thời điểm bao phủ:** người xem cần biết dữ liệu đã cập nhật đến đâu và bản có chính thức hay còn sơ bộ.
- **Phân quyền:** cột hay dòng nhạy cảm được giới hạn trước khi công cụ báo cáo truy vấn.

Ví dụ mô hình hình sao:

~~~text
              dim_date
                 |
dim_product -- fact_sales_event -- dim_store
                 |
             dim_customer
                 |
       Measures / KPI dùng chung
                 |
             Dashboard
~~~

Bảng **fact_sales_event** có thể lưu giá trị có dấu: số dương cho bán, số âm cho hoàn; mỗi bản ghi chỉ đại diện cho **một dòng sự kiện**. Trong một số doanh nghiệp, nên giữ **fact_sales_line** và **fact_return_line** tách riêng rồi tạo view hoặc measure kết hợp. Chọn cách nào cũng phải ghi grain và khóa, không được nối trực tiếp hai fact có quan hệ một-nhiều rồi cộng giá trị mà không kiểm tra.

### 5.2. Từ raw đến curated phải truy ngược được

Ví dụ các cột lineage trong fact:

| Cột | Công dụng |
|---|---|
| sales_event_key | Khóa dòng sự kiện ở lớp phân tích |
| source_system | Xác định hệ thống gốc |
| source_event_id / source_line_key | Truy ngược bản ghi gốc |
| ingest_run_id | Truy đến lần nhận dữ liệu |
| transform_run_id | Truy đến phiên bản xử lý |
| business_date | Ngày phục vụ KPI theo múi giờ được duyệt |
| model_version | Phiên bản logic hoặc cấu trúc khi công bố |
| published_at_utc | Thời điểm phiên bản dữ liệu được cung cấp |

Các cột có thể lưu trong bảng fact, bảng audit hoặc metadata của pipeline; không nhất thiết hiển thị hết cho người dùng dashboard.

## 6. Ví dụ xuyên suốt: từ dữ liệu bán hàng đến KPI

Tình huống **giả định**: một cửa hàng bán sản phẩm và nhận hoàn một phần. Các số liệu dưới đây dùng **VND, chưa tính thuế và phí vận chuyển**, chiết khấu được phân bổ đều theo đơn vị hàng cùng một dòng, thời điểm hoàn ghi theo ngày **phát sinh hoàn**.

### 6.1. Dữ liệu nguồn được nhận vào landing

**Dòng bán từ POS:**

| order_id | line_no | product_id | store_id | paid_at_utc | quantity | unit_price_vnd | discount_vnd |
|---|---:|---|---|---|---:|---:|---:|
| O101 | 1 | P01 | CH01 | 2026-11-05 18:30:00Z | 2 | 120.000 | 20.000 |
| O102 | 1 | P02 | CH01 | 2026-11-06 03:00:00Z | 1 | 300.000 | 0 |

**Dòng hoàn từ POS:** giao dịch hoàn R201 cho **1 sản phẩm P01 thuộc đơn O101**, lúc **2026-11-07 04:00:00Z**, số tiền hoàn **110.000 VND**.

**Danh mục sản phẩm từ tệp:** P01 là Bình nước, nhóm Phụ kiện; P02 là Áo khoác, nhóm Thời trang. Dữ liệu từ CRM có thể dùng để gắn thuộc tính khách hàng khi có khóa ánh xạ được xác nhận; ví dụ KPI doanh thu theo sản phẩm ở đây **không cần** JOIN CRM nên không được để tình trạng API CRM ảnh hưởng không cần thiết đến việc phát hành doanh thu.

Raw giữ nguyên các dòng, mốc thời gian, danh mục/tệp và metadata nguồn. Giá trị tiền hay ngày kinh doanh **chưa được tự sửa** trong vùng tiếp nhận.

### 6.2. Chuẩn hóa tại staging

Quy tắc đã thống nhất:

- **Giá trị dòng bán sau chiết khấu** = quantity × unit_price_vnd − discount_vnd.
- **Ngày kinh doanh** = ngày địa phương theo **Asia/Ho_Chi_Minh**, chuyển từ dấu thời gian UTC của sự kiện.
- **Giá trị hoàn** được ghi như một sự kiện riêng, gắn với dòng bán gốc và sử dụng ngày phát sinh hoàn.
- Dữ liệu hợp lệ khi khóa dòng bán/hoàn duy nhất; mã sản phẩm và cửa hàng có thể ánh xạ; số lượng hợp lệ; chiết khấu không âm và không vượt giá trị trước chiết khấu.

Kết quả chuẩn hóa:

| Sự kiện | Ngày theo giờ Việt Nam | Mã sản phẩm | Số lượng có dấu | Giá trị có dấu (VND) |
|---|---|---|---:|---:|
| Bán O101-1 | 06/11/2026 | P01 | +2 | +220.000 |
| Bán O102-1 | 06/11/2026 | P02 | +1 | +300.000 |
| Hoàn R201-1 | 07/11/2026 | P01 | −1 | −110.000 |

Lưu ý: **18:30 UTC ngày 05/11 = 01:30 ngày 06/11** tại Việt Nam. Nếu dùng ngày UTC để nhóm báo cáo, O101 sẽ xuất hiện sai kỳ kinh doanh.

Giải thích phép tính:

- O101: 2 × 120.000 − 20.000 = **220.000 VND**.
- O102: 1 × 300.000 − 0 = **300.000 VND**.
- Hoàn một bình thuộc O101: 120.000 − 10.000 chiết khấu phân bổ = **110.000 VND**.
- Giá trị bán hai dòng = 220.000 + 300.000 = **520.000 VND**.
- Bán ròng sau hoàn trên **cả hai ngày** = 520.000 − 110.000 = **410.000 VND**.

Bản ghi hoàn tham chiếu dòng bán gốc để đối soát, nhưng không được suy rằng sự kiện hoàn là **đơn bán thứ ba**.

### 6.3. Curated fact và báo cáo

Sau khi kiểm tra, có thể công bố bảng fact_sales_event với các trường ví dụ:

| Trường | Ý nghĩa |
|---|---|
| event_key | Khóa duy nhất của một dòng sự kiện bán hoặc hoàn |
| event_type | SALE hoặc RETURN |
| business_date | Ngày kinh doanh của sự kiện theo giờ Việt Nam |
| product_key / store_key | Khóa liên kết tới dimension phù hợp |
| source_event_key | Khóa sự kiện tại nguồn để truy vết |
| quantity_signed | Dương khi bán, âm khi hoàn |
| net_amount_vnd | Dương khi bán, âm khi hoàn |
| ingest_run_id | Mã lần nạp dữ liệu |

Truy vấn tổng hợp giả định bảng fact đã có **business_date**, các khóa ánh xạ đã hợp lệ, **không trùng dòng** và giá trị hoàn đã mang dấu âm:

~~~sql
SELECT
    business_date,
    SUM(CASE WHEN event_type = 'SALE'
             THEN net_amount_vnd ELSE 0 END) AS sales_vnd,
    SUM(CASE WHEN event_type = 'RETURN'
             THEN -net_amount_vnd ELSE 0 END) AS refunds_vnd,
    SUM(net_amount_vnd) AS net_revenue_vnd,
    SUM(quantity_signed) AS net_quantity
FROM fact_sales_event
WHERE business_date >= DATE '2026-11-06'
  AND business_date < DATE '2026-11-08'
GROUP BY business_date
ORDER BY business_date;
~~~

Kết quả kỳ vọng:

| Ngày kinh doanh | Giá trị bán (VND) | Giá trị hoàn (VND) | Doanh thu thuần (VND) | Số lượng thuần |
|---|---:|---:|---:|---:|
| 06/11/2026 | 520.000 | 0 | 520.000 | 3 |
| 07/11/2026 | 0 | 110.000 | −110.000 | −1 |
| **Tổng** | **520.000** | **110.000** | **410.000** | **2** |

**Đối soát:** 520.000 − 110.000 = **410.000 VND**. Số **đơn bán** là 2 (O101, O102); không dùng COUNT(*) trên fact vì fact có cả sự kiện hoàn. Nếu doanh nghiệp ghi nhận hoàn về kỳ bán thay vì ngày hoàn, kết quả **theo ngày** sẽ khác; quy tắc của bài chỉ là giả định đã nêu.

Câu SQL minh họa cú pháp quen thuộc; việc viết literal DATE hoặc hàm xử lý múi giờ có thể khác nhau giữa hệ quản trị, Power Query và công cụ BI. Mỗi sản phẩm hoặc cửa hàng cần được JOIN vào **đúng một dimension record phù hợp với thời điểm sự kiện** để tránh nhân doanh thu.

## 7. Định nghĩa hợp đồng giữa các vùng

Một kiến trúc tốt nên mô tả rõ **đầu vào, đầu ra, điều kiện đạt và người chịu trách nhiệm** ở ranh giới mỗi vùng.

| Giao diện | Điều kiện chuyển dữ liệu | Kết quả cần lưu |
|---|---|---|
| Nguồn → landing | Kết nối được cấp quyền; lô tải đầy đủ, checksum/count hoặc checkpoint đạt | Dữ liệu gốc, mã lần nạp, thời gian, thông tin nguồn |
| Landing → staging | Đọc được cấu trúc; đáp ứng các cột bắt buộc; schema hợp lệ hoặc có phương án xử lý thay đổi | Dữ liệu chuẩn kiểu, bản ghi lỗi, kết quả kiểm tra |
| Staging → curated | Khóa/grain đúng; quy tắc KPI và ánh xạ được duyệt; đối soát bắt buộc đạt | Fact/dimension, số liệu kiểm soát, phiên bản logic |
| Curated → báo cáo | Dữ liệu đạt kiểm tra, đúng quyền, đủ phạm vi, đáp ứng mốc cập nhật và hạn công bố | Báo cáo/mô hình semantic, thời điểm phát hành, trạng thái chất lượng |

Ví dụ: một bản ghi bán bị thiếu **product_id** không tự động bị xóa khỏi tổng doanh thu. Tùy chính sách, có thể cách ly đến khi sửa, hoặc gắn dimension “Chưa xác định” để giữ tổng tiền nhưng phát cảnh báo tỷ lệ phân loại thiếu. **Quyết định này phải được chốt trước** vì ảnh hưởng đến tổng giá trị theo nhóm hàng và thời hạn phát hành.

### Ai phê duyệt?

- **Chủ dữ liệu nguồn:** giải thích sự kiện, lịch xuất dữ liệu và các trường gốc.
- **Chủ nghiệp vụ/KPI:** duyệt định nghĩa doanh thu, hoàn, điều kiện hợp lệ, mức độ chấp nhận ngoại lệ.
- **Đội tích hợp dữ liệu:** chịu trách nhiệm ingestion, biến đổi, kiểm tra, lịch chạy, nạp lại và lineage.
- **Đội BI/phân tích:** thiết kế fact/dimension, semantic model, dashboard, đối soát kết quả và trải nghiệm sử dụng.
- **Nhóm bảo mật/quản trị dữ liệu:** xác nhận phân quyền, dữ liệu cá nhân và quy tắc lưu trữ/xóa phù hợp.

Trong tổ chức nhỏ, một người có thể kiêm nhiều vai trò nhưng vẫn phải xác định **ai chịu trách nhiệm với từng quyết định**.

## 8. Thiết kế incremental, CDC và xử lý dữ liệu đến muộn

Dữ liệu giao dịch có thể tiếp tục thay đổi sau khi được nhận: một đơn cập nhật trạng thái, một giao dịch hoàn đến trễ, hoặc tệp danh mục được sửa lại. Thiết kế tích hợp phải xử lý được các thay đổi này.

### 8.1. Full load, incremental và CDC

| Cách nạp | Khi nào phù hợp | Rủi ro chính |
|---|---|---|
| **Full load** | Dataset nhỏ, thay đổi ít, có thể tải lại trong thời hạn | Tốn thời gian/tài nguyên khi dữ liệu lớn; khó phát hiện bản bị xóa khi chỉ append |
| **Incremental theo updated_at** | Nguồn có mốc sửa đáng tin và khóa ổn định | Trùng timestamp, cập nhật đến muộn, xóa vật lý, thay đổi không cập nhật timestamp |
| **CDC** | Nguồn cung cấp nhật ký INSERT/UPDATE/DELETE để đồng bộ biến động | Vận hành offset, thứ tự sự kiện, retry, thay đổi schema, phục hồi |
| **Snapshot theo mốc** | Tồn kho hoặc trạng thái cần lưu tại những thời điểm cụ thể | Không tái dựng được mọi biến động giữa hai snapshot nếu thiếu lịch sử |

Nếu dùng incremental, watermark không nên chỉ dựa trên **MAX(updated_at)** một cách mù quáng. Có thể cần cặp **(updated_at, khóa)**, cửa sổ lấy lại dữ liệu có chồng lấn và phép **upsert theo khóa nguồn**. Việc đồng bộ lại cùng lô phải cho kết quả tương đương một lần đồng bộ: **idempotency**.

### 8.2. Ví dụ bản ghi đến muộn

Giả sử sự kiện hoàn lúc **11:00 ngày 07/11** chỉ được API POS cung cấp vào **09:00 ngày 08/11**, sau khi báo cáo ngày 07/11 đã xuất bản lúc 08:00.

Cần thỏa thuận một trong các cách:

1. **Bản ngày 07/11 là sơ bộ:** ghi rõ “dữ liệu có thể điều chỉnh”, công bố mốc nguồn và phát hành lại khi nhận sự kiện.
2. **Bản chính thức chỉ phát hành sau chốt nguồn:** thay đổi thời hạn hoặc quy trình nguồn, bảo đảm hoàn tất dữ liệu theo nguyên tắc chốt.
3. **Điều chỉnh theo kỳ phát hiện:** chỉ khi nghiệp vụ đã phê duyệt chính sách này; không tự chuyển ngày sự kiện thành ngày nhận để che trễ.

Cần lưu **event_time**, **source_updated_at**, **ingested_at**, **published_at** và phiên bản báo cáo khi các giá trị có thể khác nhau. Nếu tính KPI theo thời điểm nghiệp vụ, bản ghi đến muộn có thể làm thay đổi một kỳ lịch sử; các bản dashboard cần có cách giải thích chênh lệch.

### 8.3. Replay và nạp lại

Khi thay đổi công thức chiết khấu hoặc sửa lỗi JOIN, đội dữ liệu có thể phải xử lý lại từ landing để tạo lại staging và curated. Một quy trình replay an toàn cần:

- Xác định phạm vi nguồn/kỳ/phiên bản cần làm lại.
- Sử dụng cùng khóa ổn định và quy tắc chống trùng.
- Có cách chạy thử kết quả trong vùng cách ly trước khi thay bản chính thức.
- Đối soát số dòng, khóa và tiền giữa bản cũ/bản mới; ghi lý do chênh lệch.
- Công bố phiên bản mới theo quy trình duyệt, tránh dashboard thấy trạng thái nửa cũ nửa mới.

**Không xóa hoặc ghi đè tùy tiện dữ liệu lịch sử để “sửa cho khớp”** khi chưa lưu dấu vết và được phép theo chính sách lưu trữ.

## 9. Chất lượng dữ liệu theo từng vùng

Quy tắc kiểm tra cần được phân lớp. Một số lỗi chặn từ landing; một số chỉ nhận diện được sau khi chuẩn hóa hoặc tính KPI.

| Vùng | Kiểm tra tối thiểu | Ví dụ phản ứng |
|---|---|---|
| Landing | Lô nhận đầy đủ; file đọc được; schema nhận diện; số dòng và checksum nếu có | Giữ lô FAILED/QUARANTINED, không tiếp tục công bố |
| Staging | Khóa duy nhất, kiểu hợp lệ, NULL bắt buộc, mã tham chiếu, thời gian, số lượng và số tiền | Cách ly dòng lỗi, có nhật ký và ngưỡng phê duyệt |
| Curated | Grain/join cardinality, KPI đúng công thức, tổng nguồn–đích, đủ dimension, không lặp sự kiện | Chặn phát hành nếu kiểm tra trọng yếu không đạt |
| Báo cáo | Quyền xem, số liệu theo bộ lọc, cập nhật đúng hạn, nhãn kỳ và thời điểm dữ liệu | Cảnh báo hoặc ẩn bản chưa đủ chất lượng |

**Ví dụ kiểm tra cardinality:** nếu một dòng bán liên kết với hai phiên bản sản phẩm cùng hiệu lực, JOIN sẽ tạo hai dòng fact và nhân doanh thu. Cần kiểm tra dimension không có khoảng hiệu lực chồng lấn đối với cùng business key và mỗi fact phải khớp **đúng một** phiên bản theo quy tắc.

### 9.1. Minh họa kiểm tra khóa trùng

~~~sql
SELECT
    source_system,
    order_id,
    line_no,
    COUNT(*) AS so_lan_xuat_hien
FROM stg_sales_line
GROUP BY source_system, order_id, line_no
HAVING COUNT(*) > 1;
~~~

Kết quả kỳ vọng **không có dòng**, với giả định khóa trên xác định duy nhất dòng bán trong phạm vi nguồn. Nếu người dùng cần lưu nhiều phiên bản của cùng dòng trong staging, phải có bảng lịch sử riêng hoặc quy tắc chọn bản hiện hành để điều kiện này có ý nghĩa.

### 9.2. Đối soát nhiều chiều, không chỉ một tổng

Với ví dụ ở mục 6, kiểm tra tối thiểu:

- **Số dòng bán hợp lệ:** 2; **số dòng hoàn:** 1.
- **Số đơn bán duy nhất:** 2 trong phạm vi POS minh họa.
- **Giá trị bán sau chiết khấu:** 520.000 VND.
- **Giá trị hoàn:** 110.000 VND.
- **Doanh thu thuần qua 06–07/11:** 410.000 VND.
- **Số lượng ròng:** 3 − 1 = 2 đơn vị (chỉ tổng số lượng khi cùng đơn vị đo hoặc đã quy đổi hợp lệ).
- **Số dòng không ánh xạ danh mục:** 0 theo dữ kiện minh họa.

Hai tổng tiền có thể bằng nhau do **một dòng bị mất và một dòng bị nhân đôi bù trừ**. Vì vậy cần thêm kiểm tra tập khóa, bản ghi ngoại lệ, số lượng và độ đầy đủ của từng ngày/cửa hàng.

## 10. Thiết kế quản lý lịch sử của dữ liệu chủ

Một sản phẩm có thể đổi tên hoặc chuyển nhóm hàng. Nếu vùng curated chỉ JOIN fact với **danh mục hiện tại**, báo cáo doanh thu quá khứ có thể thay đổi dù không có giao dịch mới. Doanh nghiệp cần chọn rõ:

- **Phân tích theo thuộc tính hiện tại:** toàn bộ lịch sử được xem lại theo nhóm hiện hành.
- **Phân tích theo thuộc tính tại thời điểm giao dịch:** dimension lưu phiên bản có hiệu lực, chẳng hạn **Slowly Changing Dimension Type 2 (SCD2)**, hoặc fact chụp thuộc tính lịch sử đã duyệt.

Ví dụ P01 chuyển từ **Phụ kiện** sang **Đồ gia dụng** vào **01/12/2026**. Nếu muốn doanh thu tháng 11 vẫn thuộc Phụ kiện, dimension có thể có hai phiên bản:

| product_key | product_id | category | valid_from | valid_to |
|---|---|---|---|---|
| 101 | P01 | Phụ kiện | 2026-01-01 | 2026-12-01 |
| 205 | P01 | Đồ gia dụng | 2026-12-01 | NULL |

Quy ước khoảng hiệu lực **[valid_from, valid_to)**: có hiệu lực từ mốc đầu, **không bao gồm** mốc cuối; valid_to = NULL là chưa có ngày kết thúc. Fact bán ngày 06/11 phải khớp phiên bản khóa 101, không phải 205. Nếu danh mục chỉ có ngày hiệu lực nhưng giao dịch dùng timestamp, cần chuẩn hóa cách diễn giải mốc ngày và múi giờ.

SCD2 giải quyết lịch sử thuộc tính khi nguồn cung cấp đủ thông tin hoặc hệ thống tích hợp theo dõi các thay đổi từ thời điểm phù hợp. **Không thể tự tái dựng chính xác lịch sử trước thời điểm bắt đầu theo dõi** nếu nguồn không có dữ liệu quá khứ.

## 11. Theo dõi pipeline, độ mới và lịch phát hành

Một pipeline có thể chạy thành công nhưng nguồn chưa gửi đủ dữ liệu. Cần theo dõi **trạng thái chạy** và **mốc bao phủ dữ liệu** như hai điều riêng.

Các mốc nên lưu:

~~~text
run_id
source_system
extraction_started_at_utc
extraction_completed_at_utc
source_snapshot_at_utc
covered_through_at_utc
staging_completed_at_utc
curated_completed_at_utc
quality_status
published_at_utc
reporting_period
record_count_raw
record_count_valid
record_count_quarantined
pipeline_status
~~~

**covered_through_at_utc** là mốc cuối của phạm vi nguồn đã được xác nhận xử lý đầy đủ theo quy ước; không nên mặc định bằng MAX(event_time) vì có thể thiếu các bản ghi cũ hơn nhưng đến trễ.

Ví dụ báo cáo ngày D có hạn **08:00 D+1** theo giờ Việt Nam:

| Mốc | Công việc |
|---|---|
| 01:30 D+1 | POS xác nhận snapshot đầy đủ đến hết ngày D |
| 02:00 D+1 | Landing nhận và đánh dấu lô đầy đủ |
| 04:00 D+1 | Staging và curated xử lý/đối soát đạt |
| 07:30 D+1 | Mô hình BI được phát hành và người dùng có quyền truy cập |
| 08:00 D+1 | Hạn cung cấp báo cáo chính thức |

Các thời điểm này chỉ là **giả định để thiết kế**. Nếu đối soát chưa đạt, pipeline phải có cơ chế **chặn phát hành hoặc gắn nhãn sơ bộ theo quy định**, thông báo chủ báo cáo và ghi sự cố. Tăng tần suất refresh dashboard không làm dữ liệu nguồn đến sớm hơn.

## 12. Quản trị, bảo mật và chi phí ở ba vùng

### 12.1. Phân quyền theo nhu cầu

| Vùng | Phạm vi truy cập thường phù hợp |
|---|---|
| Landing | Hạn chế cho đội tích hợp/quản trị, vì còn dữ liệu nguyên gốc và có thể chứa thông tin nhạy cảm |
| Staging | Đội xử lý và kiểm thử; hạn chế cột cá nhân, truy cập có ghi nhận |
| Curated | Chỉ công bố cột, hàng và mức chi tiết phục vụ KPI; áp dụng phân quyền theo vai trò hoặc phạm vi kinh doanh |
| Báo cáo | Người dùng cuối được xem theo vai trò; dữ liệu cá nhân chỉ hiển thị khi có mục đích và quyền hợp lệ |

Nếu không cần tên/địa chỉ khách hàng để tổng hợp doanh thu theo nhóm hàng, không nên đưa thông tin đó vào bảng tổng hợp chỉ vì nguồn có sẵn. Lưu ý khi xóa hoặc sửa dữ liệu theo nghĩa vụ quản trị, phải xem xét bản sao trong raw, staging, curated, cache và backup theo chính sách.

### 12.2. Chi phí và hiệu năng

- Lưu trữ raw giúp replay nhưng cần **thời hạn lưu, nén và phân vùng** phù hợp.
- Full refresh mọi bảng hằng giờ có thể tốn hơn incremental có kiểm soát; incremental lại đòi hỏi khóa, watermark và giám sát.
- Chạy dashboard trực tiếp trên POS có thể ảnh hưởng giao dịch; cân nhắc read replica hoặc warehouse.
- Materialized view hoặc bảng tổng hợp tăng tốc nhưng phải **cập nhật lại khi fact hoặc KPI đổi**.
- Tránh tạo quá nhiều bản sao curated không có người sở hữu; mỗi bản sao tăng rủi ro lệch định nghĩa.

Chi phí không chỉ là lưu trữ và truy vấn: còn là **thời gian phát hiện sai lệch, sửa, nạp lại, đối soát và giải thích số liệu**.

## 13. Quy trình triển khai từng bước

Một trình tự thực tế cho nhóm BI:

1. **Thu thập yêu cầu:** báo cáo dùng cho quyết định nào, KPI và grain gì, dữ liệu bao lâu, hạn cập nhật và mức độ chính xác nào?
2. **Khảo sát nguồn:** bảng/tệp/API, chủ nguồn, định nghĩa trường, khóa, trạng thái, lịch xuất, tỷ lệ dữ liệu muộn, quyền truy cập.
3. **Thiết kế landing:** cách nhận dữ liệu, cấu trúc lưu, metadata run_id, checkpoint, lưu bản gốc, kiểm tra lô hoàn chỉnh.
4. **Thiết kế staging:** sơ đồ chuẩn hóa, từ điển dữ liệu, quy tắc UTC/ngày kinh doanh, chống trùng, mapping và các trạng thái ngoại lệ.
5. **Thiết kế curated:** star schema, grain fact, dimension lịch sử, semantic KPI, quyền và điều kiện công bố.
6. **Xây kiểm thử và đối soát:** khóa, NULL, kiểu, công thức, số dòng, số đơn, tổng bán/hoàn, cửa hàng/ngày bị thiếu.
7. **Thử quy trình chạy lại:** nạp lại cùng lô, dữ liệu đến muộn, lỗi giữa chừng, đổi schema hoặc đổi danh mục; xác minh không nhân bản dữ liệu.
8. **Chạy thử nhiều kỳ:** so thời gian nguồn sẵn sàng với thời hạn báo cáo, kiểm tra đúng quyền trên Excel/Power BI/Tableau/Looker.
9. **Phê duyệt và vận hành:** chủ nghiệp vụ xác nhận KPI, chủ nguồn xác nhận dữ liệu, đội dữ liệu ghi lịch, cảnh báo, chính sách điều chỉnh và version.

### Mẫu đặc tả bàn giao

| Mục | Thông tin cần mô tả |
|---|---|
| Dataset / báo cáo | Tên, mục đích nghiệp vụ, người sử dụng |
| Nguồn | Hệ thống, bảng/tệp/endpoint, chủ dữ liệu |
| Landing | Cấu trúc nhận, run_id, snapshot, retention, quyền |
| Staging | Grain, khóa, kiểu, mapping, quy tắc làm sạch, lỗi/quarantine |
| Curated | Fact/dimension, khóa, lịch sử, KPI, semantic model |
| Thời gian | Event time, timezone, lịch refresh, độ trễ, hạn xuất bản |
| Đối soát | Tổng kiểm soát, số dòng, số khóa, ngưỡng chấp nhận |
| Bảo mật | Loại thông tin, quyền cột/hàng, lưu giữ và xóa |
| Vận hành | Chủ xử lý lỗi, kênh cảnh báo, cách replay, lịch sử phiên bản |
| Nghiệm thu | Ca thử và bằng chứng kết quả theo nguồn và KPI |

## 14. Các lỗi kiến trúc thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| BI kết nối thẳng vào nhiều nguồn, không có mô hình chuẩn | KPI cùng tên nhưng công thức khác nhau giữa dashboard | Định nghĩa KPI và lớp dữ liệu phục vụ dùng chung khi cần |
| Ghi đè toàn bộ raw sau mỗi lần nạp | Không truy vết được sự kiện sửa hoặc phục hồi lỗi | Lưu metadata và phiên bản/lượt nhận theo chính sách |
| Dùng ngày nạp làm ngày doanh thu | Giao dịch đến muộn lệch kỳ | Giữ event time và định nghĩa business_date riêng |
| Loại trùng theo toàn bộ nội dung dòng | Có thể xóa các giao dịch khác nhau nhưng giống giá trị | Dựa trên khóa nguồn/phiên bản và quy tắc dedup |
| Không kiểm tra JOIN vào dimension | Nhân dòng hoặc thiếu nhóm hàng | Kiểm tra khóa và tính duy nhất của phiên bản hiệu lực |
| Đổi NULL thành 0 để báo cáo “đẹp” | Che giấu lỗi và làm giảm/sai chỉ số | Chỉ thay khi có ngữ nghĩa nghiệp vụ được duyệt |
| Incremental không xử lý UPDATE/DELETE | Dữ liệu curated không phản ánh nguồn | CDC, upsert, kiểm tra lại cửa sổ lịch sử |
| Tăng lịch refresh nhưng không đo freshness | Giao diện mới nhưng số liệu nguồn vẫn cũ | Đo mốc dữ liệu bao phủ được xác nhận |
| Không thiết kế replay | Sửa logic phải nhập tay hoặc mất lịch sử | Giữ raw có kiểm soát, version transform, test idempotency |
| Cho người dùng xem raw chứa thông tin cá nhân | Rủi ro truy cập vượt mục đích | Phân quyền vùng, che/mã hóa trường và giới hạn curated |

## 15. Bài tập thực hành

### Bài 1 — Chỉ định trách nhiệm của từng vùng

Nhóm tích hợp nhận tệp sản phẩm CSV, phát hiện **P01 xuất hiện hai lần** với hai nhóm hàng khác nhau, trong khi POS có 500 dòng bán đang tham chiếu P01.

Hãy trả lời: (a) vùng nào cần giữ tệp gốc; (b) vùng nào phát hiện và quản lý bản ghi trùng; (c) điều kiện nào phải được kiểm tra trước khi công bố doanh thu theo nhóm; (d) vì sao không nên tự chọn dòng danh mục “ở dưới cùng của tệp”?

### Bài 2 — Tính KPI và phân biệt thời gian

Dùng ba sự kiện tại mục 6 và quy tắc **ngày phát sinh nghiệp vụ theo Asia/Ho_Chi_Minh**:

1. Ngày kinh doanh của đơn O101 là ngày nào?
2. Giá trị bán sau chiết khấu của O101 và O102 là bao nhiêu?
3. Doanh thu thuần ngày 06/11 và ngày 07/11 lần lượt là bao nhiêu?
4. Doanh thu thuần cộng gộp hai ngày là bao nhiêu?
5. Nếu sự kiện R201 chỉ đồng bộ vào ngày 08/11, có thể tự đổi ngày hoàn sang 08/11 để giữ nguyên báo cáo cũ không? Giải thích.

### Bài 3 — Đánh giá khả năng chạy lại

Một pipeline nhận cùng lô 200 dòng bán **hai lần** do gặp lỗi kết nối. Sau chạy lần đầu, curated có 200 dòng. Sau chạy lại, curated có 400 dòng và doanh thu tăng gấp đôi.

Hãy xác định tính chất thiết kế bị vi phạm, đề xuất khóa chống trùng thích hợp và nêu hai phép kiểm tra để đảm bảo nạp lại không làm thay đổi tổng khi nguồn không đổi.

### Bài 4 — Chọn cách quản lý lịch sử

P01 thuộc nhóm **Phụ kiện** đến hết tháng 11 và chuyển sang **Đồ gia dụng** từ 01/12/2026. Ban kinh doanh muốn báo cáo doanh thu tháng 11 theo **nhóm hàng tại thời điểm bán**.

Hãy mô tả cách vùng curated lựa chọn phiên bản sản phẩm và điều gì xảy ra nếu chỉ JOIN với danh mục hiện tại.

### Đáp án/gợi ý tự đối chiếu

- **Bài 1:** (a) Landing giữ tệp nguồn và metadata; (b) staging kiểm tra trùng, cách ly hoặc xử lý theo quy tắc version/hiệu lực; (c) xác minh mã và khoảng hiệu lực ánh xạ duy nhất hoặc được xử lý ngoại lệ; (d) thứ tự dòng tệp không phải bằng chứng bản ghi nào có hiệu lực.
- **Bài 2:** (1) O101: **06/11/2026** ở Việt Nam; (2) **220.000 VND** và **300.000 VND**; (3) **520.000 VND** ngày 06/11 và **−110.000 VND** ngày 07/11; (4) **410.000 VND**; (5) không, vì ngày đồng bộ khác ngày sự kiện; phải xử lý theo quy tắc bản ghi muộn và phiên bản công bố.
- **Bài 3:** Vi phạm **idempotency** và/hoặc quy tắc khóa duy nhất. Dùng khóa nguồn gồm source_system + order_id + line_no (thêm store_id nếu mã đơn chỉ duy nhất theo cửa hàng), hoặc khóa sự kiện thực tế tương đương; upsert/dedup theo phiên bản đúng. Kiểm tra COUNT theo khóa và tổng giá trị sau replay bằng trước replay, đồng thời kiểm tra log run_id để xác định bản nhận lặp.
- **Bài 4:** Lưu phiên bản dimension với khoảng hiệu lực không chồng lấn và liên kết fact tháng 11 tới phiên bản **Phụ kiện** theo thời gian sự kiện; nếu dùng danh mục hiện tại, doanh thu tháng 11 có thể bị phân lại sang **Đồ gia dụng**.

**Ghi nhớ:** Vùng **tiếp nhận** trả lời “nguồn đã gửi gì”; vùng **xử lý** trả lời “dữ liệu đã được chuẩn hóa và kiểm tra như thế nào”; vùng **sẵn sàng phân tích** trả lời “số liệu nào đã đủ điều kiện dùng cho quyết định kinh doanh”. Chất lượng của hệ thống BI phụ thuộc vào **grain, khóa, thời gian, KPI, lineage, khả năng chạy lại và trách nhiệm vận hành** xuyên suốt cả ba vùng, không chỉ vào công cụ làm dashboard.
