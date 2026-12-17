# Lập kế hoạch tải dimension, fact và kiểm tra toàn vẹn tham chiếu

Một kế hoạch tải kho dữ liệu không chỉ là “nạp dimension trước rồi nạp fact”. Dimension có thể thiếu lịch sử, fact có thể đến muộn, một lần retry có thể gặp dữ liệu đã ghi một phần, và bảng tổng hợp có thể chưa cùng phiên bản với bảng chi tiết. Nếu chỉ dựa vào thứ tự job, kho vẫn có thể chứa khóa mồ côi, fact trùng hoặc báo cáo bị thiếu mà các tác vụ đều báo thành công.

Kế hoạch tải cần mô tả phạm vi đầu vào, phụ thuộc, cách ghi, quy tắc gắn khóa chiều, điều kiện kiểm tra và ranh giới công bố. Bài này trình bày cách tổ chức các phần đó cho warehouse hoặc lakehouse, với các mô hình SQL/dbt, tác vụ Spark, bộ điều phối và quy trình DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Xây đồ thị tải dựa trên phụ thuộc dữ liệu và phạm vi xử lý.
- Lập thứ tự nạp danh mục, dimension, fact và bảng tổng hợp có điều kiện hoàn tất rõ ràng.
- Thiết kế gắn khóa kỹ thuật đúng danh tính và phiên bản lịch sử.
- Phân biệt khóa tham chiếu tồn tại với quan hệ tham chiếu đúng ngữ nghĩa.
- Xử lý bản ghi trùng, cập nhật, dimension đến muộn và lần chạy lại mà không nhân fact.
- Xác định kiểm tra trước ghi, sau ghi và trước công bố, cùng cách phục hồi khi một bước thất bại.

## 2. Xác định đơn vị công việc của một lần tải

Trước khi vẽ lịch, cần biết một lần tải đang xử lý tập dữ liệu nào. Một đơn vị công việc có thể là:

- Một manifest tệp đã được nguồn xác nhận.
- Một khoảng vị trí CDC hoặc offset theo nguồn.
- Một snapshot có định danh và thời điểm nhất quán được nguồn hỗ trợ.
- Một kỳ nghiệp vụ được xây lại từ dữ liệu đã giữ.
- Một tập thực thể bị ảnh hưởng bởi thay đổi dimension.

Ngày chạy không nhất thiết bằng ngày nghiệp vụ. Tác vụ chạy ngày 05/05 có thể nhận fact của ngày 02/05 và phải cập nhật phân vùng cũ.

### 2.1. Metadata điều khiển tối thiểu

Một bản ghi điều khiển tham khảo:

```text
load_run_id
source_system và source_scope
input_manifest hoặc source_position_range
business_scope nếu đã xác định
code_version và schema_version liên quan
started_at, finished_at
status của các bước
row_counts và validation_results
published_product_version nếu có
```

Không bắt buộc phải dùng đúng tên cột hoặc một bảng duy nhất. Điều cần có là lần chạy có thể được nhận diện, đối soát và phục hồi mà không phải đoán từ tên tệp log.

### 2.2. Đọc đúng phạm vi và đủ dữ liệu là hai điều riêng

Một tác vụ đọc thành công một tệp không chứng minh toàn bộ tập tệp của nguồn đã đến. Một nguồn có dữ liệu mới không chứng minh các nguồn khác của cùng báo cáo đã đủ.

Cần manifest, tập khóa hoặc điều kiện tiến độ phù hợp để xác định đầu vào đã hoàn tất trong phạm vi cam kết. Nếu nguồn không cung cấp bằng chứng đủ, phải ghi giả định và giới hạn thay vì gắn nhãn dữ liệu đã chốt.

## 3. Vẽ đồ thị phụ thuộc thay vì một chuỗi cố định

Ví dụ một sản phẩm dữ liệu bán hàng:

```mermaid
flowchart TD
    A[Tiếp nhận nguồn và xác định phạm vi] --> B[Kiểm tra staging]
    B --> C[Tải danh mục và chiều độc lập]
    B --> D[Chuẩn hóa danh tính và lịch sử khách]
    C --> E[Tải dimension phụ thuộc]
    D --> E
    B --> F[Chuẩn hóa fact nguồn]
    E --> G[Gắn khóa dimension]
    F --> G
    G --> H[Tải fact và kiểm tra tham chiếu]
    H --> I[Xây bảng tổng hợp]
    I --> J[Đối soát và kiểm tra điều kiện công bố]
    J --> K[Công bố phiên bản]
    G --> P[Hàng chờ hoặc xung đột cần xử lý]
    P --> G
```

Các nhánh độc lập có thể chạy đồng thời nếu không gây tranh chấp hoặc vi phạm điều kiện. Không cần tuần tự hóa mọi dimension chỉ vì chúng cùng thuộc một kho.

### 3.1. Thứ tự cần dựa vào quan hệ thật

Một dimension khách có thể phụ thuộc vào ánh xạ định danh và danh mục khu vực. Fact bán phụ thuộc dimension khách, sản phẩm và ngày theo hợp đồng. Bảng tổng hợp phụ thuộc fact cùng những thuộc tính cần nhóm.

Nếu một dimension có quan hệ tự tham chiếu hoặc vòng phụ thuộc, có thể cần tải nhiều giai đoạn, một thành viên chưa xác định được quản lý hoặc thiết kế lại quan hệ. Không nên tạo thứ tự tùy ý rồi cho rằng mọi khóa sẽ tự đầy đủ.

### 3.2. Hoàn tất phải gắn với kỳ hoặc phạm vi

“Job dimension thành công” có thể chỉ là lần chạy cho một nguồn hoặc ngày khác. Fact của phạm vi hiện tại cần những phiên bản dimension phù hợp với chính dữ liệu của nó.

Bộ điều phối nên truyền hoặc truy xuất thông tin phạm vi đầu vào, phiên bản công bố và điều kiện kiểm tra. Phụ thuộc theo tên job chưa đủ để bảo đảm phụ thuộc theo dữ liệu.

## 4. Chuẩn bị staging trước khi ghi vào mô hình chính

### 4.1. Kiểm tra cấu trúc và hợp đồng nguồn

Những kiểm tra thường cần:

- Schema và các trường bắt buộc.
- Kiểu, đơn vị tiền, tiền tệ và múi giờ.
- Khóa nguồn, namespace và phiên bản thay đổi.
- Tập trạng thái được phép.
- Phạm vi kỳ hoặc manifest.
- Dữ liệu xóa, cập nhật và gửi lại được biểu diễn đúng theo nguồn.

Không đổi mọi giá trị sai kiểu thành 0 hoặc chuỗi rỗng chỉ để nạp được. Dữ liệu lỗi phải có trạng thái và nguyên nhân, cùng quy tắc tác động đến công bố.

### 4.2. Phân biệt gửi lại với xung đột

Nếu hai thông điệp có cùng khóa nghiệp vụ và cùng phiên bản:

- Nội dung nghiệp vụ giống nhau có thể là gửi lại hợp lệ.
- Nội dung khác nhau là xung đột, trừ khi nguồn có hợp đồng khác đã xác định rõ.

Loại trùng theo `DISTINCT` trên mọi cột có thể không loại được lần gửi lại có metadata nhận khác nhau. Loại trùng theo khóa rồi chọn dòng tùy ý lại có thể che xung đột. Cần định nghĩa những trường nào tạo thành nội dung nghiệp vụ và những trường nào chỉ mô tả lần nhận.

### 4.3. Chuẩn hóa nhiều phiên bản trước khi merge

Một lô có thể chứa nhiều thay đổi của cùng thực thể. Trước khi ghi trạng thái hiện tại, cần xác định phiên bản được áp dụng và những phiên bản phải giữ cho lịch sử.

Không mặc định câu `MERGE` sẽ tự chọn đúng khi nhiều dòng nguồn cùng khớp một dòng đích. Hành vi và khả năng hỗ trợ phụ thuộc engine/loại bảng, và vẫn cần quy tắc dữ liệu rõ ràng.

## 5. Lập kế hoạch tải dimension

### 5.1. Xác định chiến lược cho từng nhóm thuộc tính

| Kiểu xử lý | Khi phù hợp về ý nghĩa | Điều cần bảo vệ |
|---|---|---|
| Thay giá trị hiện tại | Sửa hoặc cập nhật thuộc tính mà không cần giữ cách nhìn lịch sử đó | Phạm vi ảnh hưởng và các bản sao dẫn xuất |
| Giữ phiên bản lịch sử | Phân tích thuộc tính theo thời điểm nghiệp vụ | Khoảng hiệu lực, khóa phiên bản, gắn fact đúng thời điểm |
| Không đổi thuộc tính theo hợp đồng | Thuộc tính phải ổn định sau khi tạo | Phát hiện thay đổi ngoài dự kiến |
| Thành viên chưa biết/inferred | Thiếu dữ liệu mô tả trong điều kiện cho phép | Lý do, danh tính, tuổi phần chờ và phân giải lại |

Có thể một dimension áp dụng nhiều cách cho các thuộc tính khác nhau. Tên “SCD Type 1” hoặc “Type 2” chỉ là tóm tắt; hợp đồng của thuộc tính, nguồn và cách nhìn lịch sử mới quyết định thao tác cụ thể.

### 5.2. Cấp khóa kỹ thuật ổn định

Khóa kỹ thuật phải được tạo theo cơ chế phù hợp nền tảng, có kiểm soát đồng thời và khả năng chạy lại. Tránh tự dùng `MAX(key) + 1` trong các tác vụ có thể chạy chồng.

Nếu dùng khóa xác định từ dữ liệu, cần chuẩn hóa đầu vào, phạm vi namespace, thuật toán và xử lý xung đột phù hợp. Một giá trị băm không tự bảo đảm không va chạm hoặc không chứa khả năng liên kết dữ liệu nhạy cảm.

Không tái sử dụng khóa phiên bản đã được fact tham chiếu cho một thực thể khác. Nếu cần tái tạo dimension, phải giữ hoặc ánh xạ lại các khóa một cách có kiểm soát, không làm fact trỏ sang ý nghĩa mới.

### 5.3. Với lịch sử, kiểm tra cả trước và sau ghi

Các điều kiện thường gồm:

- Khóa phiên bản duy nhất và không thiếu.
- Danh tính tự nhiên đúng phạm vi.
- `valid_to > valid_from` khi có mốc kết thúc.
- Không chồng lấn ngoài thiết kế của lịch sử.
- Quy tắc phiên bản hiện hành và khoảng trống được tuân thủ.
- Thay đổi muộn không âm thầm xóa mất khoảng cần để gắn fact.

Đối với mô hình lịch sử hai trục thời gian, tính duy nhất và chồng lấn cần xét thêm trục hệ thống. Không dùng nguyên kiểm tra một trục rồi loại những phiên bản đang được lưu đúng để tái dựng điều đã biết trong quá khứ.

### 5.4. Tải dimension xong chưa có nghĩa mọi fact đều gắn được

Có thể chiều chưa có khách mới, thiếu lịch sử, hoặc khóa nguồn fact sai. Cần bước phân giải và phân loại kết quả, không suy từ trạng thái thành công của job dimension.

## 6. Lập kế hoạch tải fact

### 6.1. Chốt grain và khóa hiện hành

Ví dụ:

```text
fct_sale_line_current
grain: một dòng bán ở phiên bản hiện hành được áp dụng
business key: (source_system, sale_line_id)
source_version: thứ tự thay đổi của dòng bán theo hợp đồng nguồn
```

Nếu giữ lịch sử mọi phiên bản fact, cần grain và khóa khác, chẳng hạn thêm source_version, cùng cách người dùng chọn trạng thái. Không để người dùng cộng cả bản cũ và mới như hai giao dịch độc lập.

### 6.2. Gắn khóa theo danh tính và thời điểm

Một fact phải khớp dimension theo đúng quan hệ và mốc thời gian. Với khách có lịch sử, thường cần khóa nguồn đã tích hợp cùng ngày/giờ nghiệp vụ được chọn.

Phân loại ít nhất:

```text
Khớp đúng một phiên bản → đủ điều kiện gắn khóa
Không khớp → kiểm tra thiếu thành viên, thiếu lịch sử hoặc khóa sai
Khớp nhiều → xung đột cần xử lý, không chọn tùy ý
Không áp dụng/ẩn danh hợp lệ → thành viên hoặc trạng thái riêng theo hợp đồng
```

Không dùng phiên bản hiện tại cho mọi fact quá khứ chỉ để loại `NULL` khỏi khóa chiều.

### 6.3. Chọn chính sách cho phần chưa phân giải

Có thể giữ fact trong vùng chờ, công bố tạm với special member hoặc tạo inferred member theo danh tính đã biết. Mỗi cách cần có lý do, metadata phân giải, quyền và thời hạn xử lý.

Kế hoạch tải phải nói rõ:

- Phần chưa phân giải có được tính trong tổng tạm không?
- Báo cáo theo chiều hiển thị phần đó thế nào?
- Điều kiện nào chặn công bố chính thức?
- Khi dimension đến, fact cũ được tìm và cập nhật ra sao?

Một dòng unknown có thể làm khóa ngoại hợp lệ về cấu trúc, nhưng không làm thuộc tính chiều trở nên đầy đủ về ngữ nghĩa.

### 6.4. Áp dụng cập nhật theo phiên bản nguồn

Nếu nguồn bảo đảm source_version tăng theo một dòng bán, bản cũ gửi lại không được ghi đè bản mới đã áp dụng. Cần kiểm tra cùng phiên bản khác nội dung và kiểm soát lần chạy chồng.

Khi ngày nghiệp vụ hoặc khóa chiều đổi, các bảng tổng hợp ở cả phạm vi cũ và mới có thể bị ảnh hưởng. Chỉ cập nhật bản fact mà không sửa đầu ra dẫn xuất sẽ làm báo cáo không nhất quán.

## 7. Tình huống xuyên suốt: hai lần tải bán hàng

Tất cả dữ kiện sau là giả định học tập. Số tiền là **VND nguyên**, ngày dùng năm **2026**, múi giờ **Asia/Ho_Chi_Minh**. Nguồn SHOP_A bảo đảm khóa dòng bán ổn định và `source_version` tăng cho mọi sửa đổi của dòng đó.

### 7.1. Lần tải B1

B1 chạy ngày 03/05, nhận các phiên bản fact sau:

| sale_line_id | source_version | customer_id | sale_date | amount_vnd |
|---|---:|---|---|---:|
| F1 | 1 | C1 | 2026-05-01 | 100000 |
| F2 | 1 | C1 | 2026-05-02 | 200000 |
| F3 | 1 | C2 | 2026-05-02 | 50000 |

Dimension khả dụng trong B1:

| customer_version_key | customer_id | region | valid_from | valid_to |
|---:|---|---|---|---|
| 101 | C1 | SOUTH | 2026-05-01 | 2026-05-02 |
| 102 | C1 | NORTH | 2026-05-02 | NULL |

Các khoảng đã được nguồn xác nhận và dùng quy tắc nửa mở. C2 chưa có dimension trong B1; không có khách ẩn danh hoặc khóa không áp dụng trong bộ bài.

Chính sách ví dụ:

- Giữ cả ba fact hợp lệ trong lớp chuẩn bị và tổng tạm.
- Fact chưa gắn được khách có trạng thái PENDING và xuất hiện trong nhóm chưa phân loại nếu có báo cáo tạm.
- Báo cáo chính thức chỉ công bố khi mọi fact của phạm vi đã có đúng một phiên bản khách và các kiểm tra khác đạt.

Kết quả B1:

| Fact | Khóa khách | Trạng thái |
|---|---:|---|
| F1 | 101 | RESOLVED |
| F2 | 102 | RESOLVED |
| F3 | Chưa có | PENDING_CUSTOMER |

Tổng tạm là **350000**: SOUTH 100000, NORTH 200000, chờ khách 50000. Báo cáo chính thức chưa đủ điều kiện theo chính sách này, dù nguồn fact đã có đủ ba dòng.

### 7.2. Lần tải B2

B2 chạy ngày 04/05, nhận một thành viên chiều:

| customer_version_key | customer_id | region | valid_from | valid_to |
|---:|---|---|---|---|
| 201 | C2 | CENTRAL | 2026-05-01 | NULL |

Fact nguồn mới trong B2:

| sale_line_id | source_version | customer_id | sale_date | amount_vnd | Ý nghĩa |
|---|---:|---|---|---:|---|
| F2 | 1 | C1 | 2026-05-02 | 200000 | Gửi lại cùng phiên bản và nội dung |
| F1 | 2 | C1 | 2026-05-01 | 120000 | Sửa số tiền của F1 |

B2 cần xử lý **cả F3 đang chờ từ B1**, dù F3 không nằm trong hai dòng fact nguồn mới.

### 7.3. Trạng thái đúng sau B2

| Fact hiện hành | Phiên bản nguồn | Khóa khách | Khu vực | Tiền, VND |
|---|---:|---:|---|---:|
| F1 | 2 | 101 | SOUTH | 120000 |
| F2 | 1 | 102 | NORTH | 200000 |
| F3 | 1 | 201 | CENTRAL | 50000 |

Có **ba fact hiện hành**, tổng **370000**. Bản gửi lại F2 không tạo thêm tiền. F1 tăng 20000; F3 đổi từ chờ sang CENTRAL nhưng số tiền 50000 không đổi.

Theo ngày bán, 01/05 là 120000; 02/05 là 250000. Không chuyển phần sửa của F1 sang ngày chạy 04/05, vì hợp đồng đang báo cáo giá trị dòng bán theo sale_date đã hiệu chỉnh.

Nếu cần lưu bằng chứng giá trị 100000 từng được công bố hoặc dùng trước đó, phải có lịch sử/phiên bản phù hợp. Bảng hiện hành không tự giữ được mọi trạng thái cũ.

## 8. Kế hoạch chạy cho tình huống

### 8.1. Các bước và điều kiện hoàn tất

| Bước | Đầu vào | Thao tác chính | Điều kiện hoàn tất |
|---|---|---|---|
| 1. Tiếp nhận | Manifest/vị trí nguồn của B1 hoặc B2 | Giữ dữ liệu được phép và metadata | Phạm vi nhận được xác định, không bỏ sót không giải thích |
| 2. Kiểm tra staging | Dữ liệu tiếp nhận | Schema, khóa, kiểu, phiên bản, xung đột | Lỗi được phân loại, phần đủ điều kiện rõ |
| 3. Tải dimension | Thay đổi khách và lịch sử | Áp dụng đúng phiên bản/hiệu lực | Khóa và khoảng lịch sử đạt kiểm tra |
| 4. Chọn tập fact cần xử lý | Fact mới, pending và phạm vi chiều thay đổi | Xác định phiên bản hiện hành và khóa bị ảnh hưởng | Tập làm việc có khóa rõ, không bỏ F3 |
| 5. Gắn khóa | Tập fact cùng dimension | Đếm ứng viên, phân giải hoặc giữ chờ | Không tự chọn từ nhiều ứng viên; trạng thái được lưu |
| 6. Ghi fact | Kết quả đã kiểm tra | Ghi theo khóa/phiên bản, xử lý lặp an toàn | Không nhân F2, không giữ F1 cũ như fact hiện hành thứ hai |
| 7. Kiểm tra sau ghi | Dimension và fact đích | Khóa, tham chiếu, hiệu lực, tổng và phiên bản | Đạt các bất biến của phạm vi |
| 8. Xây đầu ra | Fact và chiều đủ điều kiện | Cập nhật tổng theo các kỳ/nhóm bị ảnh hưởng | Chi tiết và tổng hợp khớp |
| 9. Công bố | Kết quả kiểm tra và trạng thái nguồn | Đưa phiên bản đủ điều kiện cho người dùng | Đúng chính sách chính thức/tạm và quyền truy cập |

Từng bước cần có trạng thái và dấu vết đủ để tìm điểm phục hồi. Không nhất thiết tất cả nằm trong một câu lệnh hoặc một giao dịch.

### 8.2. Những việc có thể song song

Có thể chuẩn hóa fact nguồn trong khi một nhánh độc lập chuẩn hóa dimension, nếu bước gắn khóa đợi đúng đầu ra. Có thể nạp dimension sản phẩm và khách song song khi không có phụ thuộc và tài nguyên cho phép.

Không cho hai tác vụ độc lập cấp khóa cho cùng danh tính hoặc cập nhật cùng phạm vi fact nếu chưa có cơ chế phối hợp. Tăng song song cần bảo vệ tính đúng và giới hạn tải lên nguồn, catalog và storage.

## 9. Kiểm tra toàn vẹn tham chiếu ở nhiều mức

### 9.1. Mức tồn tại của khóa

SQL minh họa, sau khi các bảng đã được tạo theo schema bài:

```sql
SELECT
    f.source_system,
    f.sale_line_id,
    f.customer_version_key
FROM fct_sale_line_current AS f
LEFT JOIN dim_customer_version AS d
    ON d.customer_version_key = f.customer_version_key
WHERE f.resolution_status = 'RESOLVED'
  AND d.customer_version_key IS NULL;
```

Kết quả mong đợi là không có dòng. Cần kiểm tra customer_version_key bắt buộc không NULL khi status là RESOLVED; phép join một mình không diễn giải hết mọi trạng thái.

### 9.2. Mức danh tính và hiệu lực

```sql
SELECT
    f.source_system,
    f.sale_line_id,
    f.customer_id,
    f.sale_date,
    f.customer_version_key
FROM fct_sale_line_current AS f
JOIN dim_customer_version AS d
    ON d.customer_version_key = f.customer_version_key
WHERE f.resolution_status = 'RESOLVED'
  AND (
      f.source_system <> d.source_system
      OR f.customer_id <> d.customer_id
      OR f.sale_date < d.valid_from
      OR (d.valid_to IS NOT NULL AND f.sale_date >= d.valid_to)
  );
```

Truy vấn giả định source_system/customer_id đã được kiểm tra bắt buộc và không thiếu trong bộ bài. Nếu các trường này có thể NULL, cần biểu thức so sánh phù hợp để không bỏ sót lỗi do logic ba giá trị.

Nếu kho dùng danh tính tích hợp qua nhiều nguồn, thay điều kiện cùng source bằng quy tắc ánh xạ đã xác nhận. Không áp một điều kiện namespace sai chỉ để làm mọi nguồn giống nhau.

Ví dụ gán F1 vào 102 sẽ vượt kiểm tra tồn tại nhưng thất bại kiểm tra hiệu lực, vì ngày 01/05 nằm trước valid_from của 102.

### 9.3. Mức cardinality của dimension

```sql
SELECT
    customer_version_key,
    COUNT(*) AS row_count
FROM dim_customer_version
GROUP BY customer_version_key
HAVING COUNT(*) > 1;
```

Khóa dimension bị lặp có thể nhân fact khi join. Cần thêm kiểm tra lịch sử không chồng lấn theo customer_id và phạm vi danh tính, vì hai key khác nhau vẫn có thể cùng hiệu lực tại một mốc.

### 9.4. Mức đầy đủ phân giải

```sql
SELECT
    resolution_status,
    COUNT(*) AS fact_count,
    SUM(amount_vnd) AS amount_vnd
FROM fct_sale_line_current
GROUP BY resolution_status;
```

B1 có hai RESOLVED tổng 300000 và một PENDING_CUSTOMER tổng 50000. B2 có ba RESOLVED tổng 370000, không còn pending trong phạm vi.

Cần kiểm tra với tập fact kỳ vọng từ nguồn, không chỉ đếm những fact đã lọt vào bảng đích. Nếu một F3 bị bỏ ngay ở inner join trước ghi, truy vấn trạng thái trên đích có thể trông hoàn hảo nhưng nguồn vẫn thiếu một giao dịch.

### 9.5. Mức bảo toàn và đối soát nghiệp vụ

Bộ chuẩn cần chứng minh:

```text
Sau B1: 3 khóa fact hiện hành, tổng 350000
Sau B2: vẫn 3 khóa, tổng 370000
Chạy lại B2: vẫn 3 khóa, tổng 370000
F2 không đổi phiên bản hoặc số tiền do gửi lại
F3 không đổi tiền khi phân giải dimension
F1 chỉ có một phiên bản hiện hành, là version 2
```

Tổng theo ngày, khu vực và các khóa quan trọng cũng phải khớp. Hai lỗi bù nhau có thể giữ tổng toàn kỳ nên tổng không phải bằng chứng duy nhất.

## 10. Không dựa hoàn toàn vào khai báo ràng buộc

Các engine và loại bảng có mức hỗ trợ khóa chính, khóa ngoại, `UNIQUE`, `CHECK` và giao dịch khác nhau. Có nơi ràng buộc được thực thi, có nơi chỉ ghi như metadata hoặc không hỗ trợ một số thao tác.

Cần xác minh trên cấu hình thực tế:

- Khóa được cưỡng chế ở lúc ghi hay chỉ được tài liệu hóa?
- Có thể ghi NULL hoặc bản sao không?
- Optimizer có dùng giả định từ ràng buộc được khai báo không?
- Các engine khác cùng truy cập có tuân thủ cùng bảo đảm không?
- Cơ chế merge và ghi đồng thời có bảo vệ quy tắc dự kiến không?

Nếu engine không thực thi, pipeline cần kiểm tra và điều kiện công bố phù hợp. Nếu engine thực thi, vẫn cần kiểm tra ngữ nghĩa như lịch sử, danh tính và độ đầy đủ nguồn.

Một foreign key hợp lệ không chứng minh F1 dùng đúng khu vực tại ngày bán, hoặc bảng tổng hợp đã cùng phiên bản với fact.

## 11. Retry, checkpoint và ranh giới commit

### 11.1. Các điểm lỗi cần mô tả trước

Một tác vụ có thể:

1. Ghi dimension thành công rồi lỗi trước fact.
2. Ghi một phần staging hoặc fact rồi bị dừng.
3. Ghi fact xong nhưng chưa lưu checkpoint.
4. Lưu checkpoint quá sớm trước khi đầu ra bền vững.
5. Xây fact mới nhưng bảng tổng hợp hoặc công bố thất bại.

Kế hoạch phải biết khi retry đọc lại gì, ghi vào đâu và dữ liệu nào đã có hiệu lực. Không suy rằng bật retry trong bộ điều phối đã tạo tính lặp an toàn.

### 11.2. Dùng khóa và phiên bản để chạy lại an toàn

Ở B2, F2 cùng phiên bản/nội dung phải là không tạo thêm hiệu ứng. F1 version 2 được áp dụng một lần; chạy lại không được tạo thêm bản hiện hành.

Phải ngăn bản cũ từ B1 chạy lại sau B2 ghi đè F1 version 2 bằng version 1. Quy tắc phiên bản nguồn, kiểm soát đồng thời và cách ghi đích cần phối hợp.

Nếu cần giữ mọi phiên bản nguồn cho lịch sử, giữ chúng trong mô hình có khóa/grain tương ứng, rồi dẫn xuất hiện hành bằng quy tắc rõ. Không trộn lịch sử và hiện hành trong một bảng mà người dùng không biết cách lọc.

### 11.3. Không mặc định giao dịch bao phủ mọi thành phần

Một giao dịch bảng có thể bảo vệ một phạm vi ghi nhất định. Nó không tự bao phủ việc đọc API, ghi nhiều hệ thống, cập nhật dashboard và lưu trạng thái bộ điều phối.

Khi không có giao dịch phù hợp cho cả sản phẩm, có thể xây các bảng/phiên bản chuẩn bị, kiểm tra rồi công bố một tập phiên bản đã xác định. Cơ chế cụ thể phụ thuộc nền tảng.

Không cho người dùng đọc bảng ghi dở chỉ để rút ngắn pipeline. Ranh giới công bố phải là một phần thiết kế.

## 12. Kiểm tra trước ghi, sau ghi và trước công bố

| Điểm | Trọng tâm | Ví dụ phản ứng |
|---|---|---|
| Trước ghi dimension | Khóa nguồn, loại thay đổi, lịch sử và schema | Chặn khoảng sai hoặc xung đột, giữ nguyên phiên bản đã công bố |
| Sau ghi dimension | Khóa và khoảng thực tế ở đích | Không tiếp tục gắn fact nếu xuất hiện chồng lấn |
| Trước ghi fact | Grain, phiên bản, số ứng viên chiều, kiểu/giá trị | Phân loại pending/conflict, không chọn tùy ý |
| Sau ghi fact | Khóa hiện hành, tham chiếu, hiệu lực, bảo toàn tổng | Phát hiện nhân/mất/ghi đè ngoài ý muốn |
| Trước công bố | Đủ nguồn, đủ phân giải, tổng hợp khớp, quyền/hạn | Công bố chính thức, tạm hoặc giữ phiên bản trước theo hợp đồng |

Dữ liệu cách ly cần được tính vào báo cáo chất lượng và có người xử lý. Không để nó biến khỏi mẫu số rồi nói tỷ lệ thành công là 100% trên phần còn lại.

Các kiểm tra cần có giới hạn ảnh hưởng và thông báo phù hợp. Một lỗi ở đầu ra này không nhất thiết phải dừng mọi sản phẩm độc lập, nhưng phải biết các bảng phụ thuộc nào không còn đủ điều kiện.

## 13. Phối hợp dbt, Spark và bộ điều phối

### 13.1. dbt quản lý phụ thuộc mô hình trong phạm vi phù hợp

Có thể dùng dbt để tổ chức dimension, fact và tổng hợp trên engine được hỗ trợ, kèm kiểm tra và tài liệu. Đồ thị mô hình cần phản ánh đúng phụ thuộc đọc dữ liệu.

Tuy nhiên, dimension đến muộn có thể làm fact cũ cần cập nhật dù fact nguồn không mới. Mô hình incremental phải xét tập pending và phạm vi dimension thay đổi, không chỉ một điều kiện timestamp của nguồn fact.

Chọn materialization và chiến lược ghi theo khả năng adapter/engine thực tế. Cùng tên `incremental` không chứng minh hành vi merge, xử lý schema và transaction giống nhau ở mọi môi trường.

### 13.2. Spark hiện thực các bước xử lý ở quy mô cần thiết

Với Spark, theo dõi schema, cardinality join, partition, shuffle và dữ liệu lệch. Nhiều nguồn cùng khớp một khóa có thể tạo fanout và tốn tài nguyên trước khi người dùng nhận ra tổng sai.

Range join vào dimension lịch sử cần đủ dữ liệu và kiểm tra số ứng viên. Không dùng loại trùng không có thứ tự như cách sửa chung cho lịch sử chồng lấn.

Khi ghi lakehouse, dùng giao thức bảng, catalog và tính năng đọc/ghi tương thích. Khả năng đọc cùng tệp không đủ để nhiều engine tự cập nhật bảng một cách an toàn.

### 13.3. Bộ điều phối quản lý phạm vi và trạng thái đầu cuối

Bộ điều phối có thể quản lý lịch, phụ thuộc bên ngoài, retry, backfill và công bố. Bên trong một nhóm mô hình, dbt hoặc engine có thể quản lý phụ thuộc riêng.

Cần chốt ai có thẩm quyền lên lịch và retry ở từng cấp, tránh hai bộ lịch cùng chạy chồng một phạm vi mà không phối hợp. Tham số run/scope phải được truyền nhất quán qua các bước.

### 13.4. DataOps quản lý thay đổi hợp đồng

Lưu phiên bản code, schema, quy tắc SCD, ánh xạ, kiểm tra và cấu hình quyền. Khi thêm thuộc tính hoặc đổi khóa, dùng lineage để xác định fact/mart cần xây lại.

Runbook cần mô tả lỗi thường gặp, cách kiểm tra phần đã commit, cách tiếp tục hoặc xây lại phạm vi và điều kiện công bố sau phục hồi. Một lệnh “xóa tất cả rồi chạy lại” không thay thế kế hoạch phục hồi cho dữ liệu đang được sử dụng.

## 14. Bộ tình huống nghiệm thu kế hoạch tải

| Tình huống độc lập | Điều cần chứng minh |
|---|---|
| Gửi lại cùng phiên bản | Không tạo thêm fact hoặc đổi số tiền |
| Cùng khóa/phiên bản khác nội dung | Phát hiện xung đột, không chọn tùy ý |
| Bản cũ đến sau bản mới | Hiện hành không quay về phiên bản cũ |
| Dimension thiếu | Fact được giữ và đo theo chính sách, không mất khỏi đối soát |
| Dimension lịch sử đến sau | Fact cũ được phân giải đúng dù không có fact nguồn mới |
| Khoảng chiều chồng lấn | Phát hiện khớp nhiều trước công bố |
| Fact đổi ngày/khách | Cập nhật đúng các phạm vi tổng hợp cũ/mới |
| Dừng giữa ghi và checkpoint | Retry không nhân/mất dữ liệu theo hợp đồng |
| Fact mới, tổng hợp cũ | Sản phẩm chưa bị công bố như một phiên bản nhất quán |
| Chạy lại một lô cũ | Không ghi đè trạng thái mới ngoài quy tắc |
| Quyền đọc không đủ hoặc quá rộng | Đường phục vụ được kiểm chứng bằng danh tính tương ứng |

Dùng môi trường và dữ liệu thử có phạm vi rõ. Mỗi ca cần đầu vào, trạng thái trước chạy, kỳ vọng và cách khởi tạo lại. Không cộng thêm các ca lỗi vào bộ chuẩn rồi tiếp tục đối chiếu ba fact/370000.

## 15. Bài tập tự kiểm tra

### Bài 1: Vì sao dimension trước fact chưa đủ?

Một job dimension báo thành công. Fact F1 thuộc ngày 01/05 cần khách C1, nhưng dimension chỉ có phiên bản hiện tại từ 02/05.

Nên gắn F1 thế nào? Cần giữ thông tin gì nếu chưa phân giải? Vì sao khóa ngoại tồn tại chưa chứng minh đúng lịch sử?

### Bài 2: Lập tập làm việc cho B2

Dùng tình huống của bài. B2 có hai thông điệp fact mới F2/F1 và một thành viên dimension C2.

Nếu pipeline chỉ xử lý hai thông điệp fact mới, điều gì bị bỏ sót? Tập fact cần xem xét phải gồm những nguồn thông tin nào?

### Bài 3: Tính kết quả sau tải

Sau B1, tổng tạm và phần chờ là bao nhiêu? Sau B2, có bao nhiêu fact hiện hành và tổng tiền là bao nhiêu? Chạy lại B2 phải tạo ra kết quả gì?

Hãy nêu kiểm tra để phát hiện F2 bị nhân đôi hoặc F1 cũ vẫn bị tính cùng F1 mới.

### Bài 4: Phân biệt toàn vẹn cấu trúc và ngữ nghĩa

F1 được gán nhầm customer_version_key 102. Khóa 102 có tồn tại và không trùng.

Phép kiểm tra khóa ngoại có báo lỗi không? Cần kiểm tra thêm thuộc tính/thời gian nào để phát hiện? Kết quả theo khu vực sẽ sai ra sao trong B2?

### Bài 5: Phục hồi sau lỗi công bố

Dimension và fact B2 đã ghi xong, nhưng xây bảng tổng hợp lỗi. Checkpoint nguồn đã ghi nhận B2. Báo cáo đang phục vụ phiên bản trước.

Cần biết những trạng thái và phạm vi nào để phục hồi? Vì sao đọc lại nguồn từ sau B2 rồi tiếp tục có thể không đủ? Có nên công bố fact mới với bảng tổng hợp cũ như đã hoàn tất không?

## 16. Gợi ý tự đối chiếu

**Bài 1:** Không gắn phiên bản 02/05 nếu hợp đồng yêu cầu thuộc tính tại ngày bán 01/05. Giữ khóa fact, danh tính khách/phạm vi nguồn, ngày nghiệp vụ, lý do chờ và metadata xử lý. Cần lịch sử có căn cứ hoặc chính sách unknown/inferred phù hợp, cùng điều kiện công bố. Tồn tại khóa chỉ là một lớp toàn vẹn.

**Bài 2:** F3 đang chờ C2 từ B1 sẽ không được phân giải. Tập làm việc cần xét fact mới, pending và fact bị ảnh hưởng bởi các thay đổi dimension/lịch sử. Phạm vi cụ thể phụ thuộc trạng thái và hợp đồng, không chỉ ngày tiếp nhận của nguồn fact.

**Bài 3:** B1 có ba fact, tổng 350000; phần chờ F3 là 50000. B2 vẫn ba fact, tổng 370000, tất cả phân giải trong bộ bài. Chạy lại phải giữ kết quả đó. Kiểm tra khóa fact hiện hành duy nhất, phiên bản được áp dụng, tập khóa và tiền từng fact; không chỉ nhìn tổng vì các lỗi có thể bù nhau.

**Bài 4:** Kiểm tra tồn tại không báo lỗi. Cần so danh tính và kiểm tra sale_date thuộc khoảng hiệu lực. Trong B2, F1 120000 bị chuyển sang NORTH, làm NORTH thành 320000 và SOUTH mất 120000, còn CENTRAL 50000. Tổng 370000 vẫn đúng nên đối chiếu theo khu vực và thời gian rất cần thiết.

**Bài 5:** Cần run/scope B2, trạng thái các lần ghi/commit, phiên bản fact/dimension, phần tổng hợp lỗi và phiên bản đang phục vụ. Có thể phục hồi/xây lại đầu ra dẫn xuất từ dữ liệu đã ghi nếu chúng đủ và có thể truy vết, rồi kiểm tra/công bố. Đọc chỉ dữ liệu nguồn sau B2 không tự tái tạo phần tổng hợp bị bỏ. Không tuyên bố tập fact mới/tổng hợp cũ là một phiên bản hoàn tất nếu hợp đồng yêu cầu nhất quán; giữ trạng thái phục vụ phù hợp và dấu vết chờ công bố.

## 17. Ghi nhớ

Kế hoạch tải kho dữ liệu cần xác định phạm vi đầu vào, phụ thuộc, khóa, lịch sử, cách ghi và điều kiện công bố. Thứ tự dimension trước fact là một phần của kế hoạch, không thay thế phân giải tham chiếu và xử lý dữ liệu muộn.

Kiểm tra cả khóa tồn tại, đúng danh tính, đúng hiệu lực, độ đầy đủ nguồn và bảo toàn fact/tổng tiền. Khi retry, pending, backfill và phiên bản công bố được thiết kế rõ, dbt, Spark, warehouse hoặc lakehouse mới có thể phối hợp trong quy trình DataOps có thể phục hồi và giải thích được.