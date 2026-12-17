# Làm sạch bản ghi thiếu, lỗi và không nhất quán

Một phép CAST chạy được chưa chắc tạo ra dữ liệu đúng. Thay amount thiếu bằng 0 có thể làm tổng thấp hơn thực tế; loại mọi dòng thiếu customer có thể xóa các giao dịch khách vãng lai hợp lệ; chọn một trong hai giá trị mâu thuẫn theo thời điểm nhận có thể biến sự không chắc chắn thành một dữ kiện giả.

Làm sạch dữ liệu cần xác định nghĩa của field, nguyên nhân chưa dùng được và quyền sửa. Kết quả không chỉ là một bảng “không còn null”, mà là dữ liệu có trạng thái chất lượng, lineage và đường xử lý lại rõ. Bài này trình bày cách xây dựng quy trình đó cho dữ liệu batch/streaming vào warehouse hoặc lakehouse, với Spark, dbt và thực hành DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt missing, null, không áp dụng, lỗi parse, lỗi miền giá trị và xung đột.
- Đặt quy tắc làm sạch theo grain/key cùng hợp đồng nghiệp vụ.
- Chuẩn hóa kiểu, đơn vị, mã và thời gian mà không đoán nghĩa.
- Chọn giữ null, cách ly, sửa theo nguồn hoặc impute trong phạm vi phù hợp.
- Đối soát count, tổng phần hợp lệ và mẫu số chất lượng mà không che dữ liệu thiếu.
- Thiết kế replay/correction cùng output identity để không nhân hoặc hạ dữ liệu sau khi sửa.

Dữ liệu và tên rule trong bài là giả định học tập tự chứa. Không có kết quả chạy benchmark hoặc kiểm thử hạ tầng thật được báo cáo trong các bảng tham chiếu.

## 2. Bắt đầu từ grain, key và hợp đồng field

### 2.1. Biết một dòng đại diện điều gì

Một dòng có thể là một dòng hàng bán, một phiên bản đơn hàng, một event thanh toán hoặc một ảnh chụp trạng thái. Cùng cột amount có thể là giá trị thay thế, delta hoặc số tiền phát sinh độc lập.

Trước khi xóa duplicate hoặc cộng tổng, phải xác định grain và key. Hai dòng cùng order_id có thể là hai dòng hàng hợp lệ; dedup theo order_id sẽ làm mất dữ liệu.

### 2.2. Hợp đồng cần hơn một kiểu dữ liệu

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Identity/grain | Key duy nhất trong source/tenant/phạm vi nào? |
| Kiểu | Field là chuỗi mã, số nguyên, decimal, timestamp hay enum? |
| Đơn vị | Amount theo currency/đơn vị nào; duration theo giây hay mili giây? |
| Required/conditional | Field bắt buộc khi nào; trường hợp nào không áp dụng? |
| Miền giá trị | Dấu, range, enum và precision hợp lệ là gì? |
| Quan hệ field | Các trường cần khớp theo phương trình hoặc trạng thái nào? |
| Thẩm quyền | Nguồn nào có quyền xác nhận hoặc sửa giá trị? |
| Thời gian | Timestamp/lookup/version nào quyết định hiệu lực? |
| Output | Dòng lỗi/pending và dòng được sửa được công bố thế nào? |

Nếu hợp đồng chưa rõ, một thao tác có thể giảm số null nhưng làm sai dữ liệu nghiệp vụ. Ghi phần chưa xác định và tìm owner phù hợp thay vì tự chọn một giá trị hợp lý về hình thức.

### 2.3. Phân loại trước khi chọn cách chữa

```text
Raw → đọc/giữ identity → kiểm tra cấu trúc và kiểu
    → kiểm tra miền/quan hệ/tham chiếu
    → quyết định chấp nhận, pending, cách ly hoặc sửa có thẩm quyền
    → ghi output cùng trạng thái/lineage
```

Không nhất thiết mỗi mũi tên là một job riêng. Nhưng các quyết định cần có lý do, version và evidence để tái lập.

## 3. Các loại thiếu và lỗi không có cùng nghĩa

### 3.1. Missing và null

Missing có thể là field không được gửi, bản schema cũ chưa có hoặc patch không thay trường đó. Null có thể là chưa biết, không áp dụng hoặc chủ ý xóa theo hợp đồng.

Chuỗi rỗng, chuỗi toàn khoảng trắng, giá trị `"NULL"`, số 0 và timestamp rỗng không tự tương đương. Cần quy tắc nguồn để chuyển chúng thành một biểu diễn chung khi được phép.

### 3.2. Không áp dụng khác chưa biết

Một giao dịch khách vãng lai có thể không có customer_id theo hợp đồng, nhưng vẫn có amount hợp lệ. Một khách đã đăng ký thiếu customer_id lại có thể là lỗi identity bắt buộc.

Giữ reason hoặc status thích hợp để phân biệt. Không gán cùng một customer ID giả cho tất cả trường hợp; điều đó có thể làm join/segment hiểu hàng nghìn người là một thực thể.

### 3.3. Parse lỗi khác giá trị không có

Chuỗi amount `abc` có dữ liệu đầu vào nhưng không đọc được theo kiểu yêu cầu. Nếu safe parser trả null, cần giữ parse status và raw value; không gọi nó đơn giản là “nguồn không gửi amount”.

Nếu không tách hai loại, owner có thể sửa nhầm quy trình: thiếu dữ liệu cần bổ sung từ nguồn, còn lỗi format có thể cần xác minh schema/parser.

### 3.4. Đúng kiểu nhưng sai miền

Quantity = -1 có thể là số nguyên parse được nhưng không hợp lệ cho event SALE theo hợp đồng đang xét. Nó có thể hợp lệ ở một loại return khác, nhưng không được tự đổi loại operation để vượt kiểm tra.

Tương tự, một mã enum đọc được thành chuỗi chưa tự là giá trị được hỗ trợ. Một timestamp parse được vẫn có thể thuộc thời điểm không hợp lý hoặc không đúng trục thời gian sản phẩm.

### 3.5. Từng field đúng vẫn có thể mâu thuẫn

Quantity 3, unit price 20000 và reported total 50000 đều là số đọc được. Nhưng trong một hợp đồng không có discount/tax/fee và total phải bằng tích, chúng không nhất quán.

Không tự chọn tổng tính được hoặc tổng nguồn làm đúng nếu chưa biết trường nào có thẩm quyền. Tính toán giúp phát hiện mâu thuẫn, không tự xác nhận nguyên nhân.

## 4. Chuẩn hóa an toàn theo hợp đồng

### 4.1. Mã và chuỗi

Trim/uppercase có thể phù hợp cho enum được công bố không phân biệt hoa thường. Nó không mặc định phù hợp cho mọi ID. Mã `0012` không tự là số 12; hai chuỗi khác case có thể là hai key khác nếu nguồn quy định như vậy.

Khi chuẩn hóa Unicode hoặc khoảng trắng, phải giữ raw và quy tắc đủ rõ, đặc biệt với business key. Một phép làm đẹp có thể gộp hai danh tính ngoài ý muốn.

### 4.2. Số, decimal và currency

Chỉ đọc dấu phân cách theo định dạng nguồn đã xác nhận. `30,000` có thể được dùng theo các quy ước khác nhau; không suy từ giao diện máy chạy hoặc thư mục dự án.

Giữ precision/scale và đơn vị phù hợp. Không đưa ID/version số nguyên lớn qua kiểu làm mất độ chính xác; không dùng số thực gần đúng để giả một phép đối soát tiền nguyên chính xác.

Không SUM currency khác nhau chỉ vì đã chuẩn hóa tên cột amount. Quy đổi cần nguồn tỷ giá, thời điểm và quy tắc làm tròn riêng.

### 4.3. Thời gian

Định dạng timestamp cần có ngữ cảnh múi giờ/offset theo hợp đồng. Một chuỗi ngày/giờ địa phương thiếu offset không tự thuộc múi giờ của consumer.

Không thay timestamp lỗi bằng thời điểm ingest hoặc now mà vẫn gọi đó là event time gốc. Nếu fallback được phép, giữ trường đã chọn, reason và cờ chất lượng.

Chuyển biểu diễn về UTC phải giữ đúng thời điểm và quy tắc ngày nghiệp vụ. Lấy thẳng ngày UTC có thể khác kỳ báo cáo theo vùng nghiệp vụ.

### 4.4. Enum và placeholder

Một bảng mapping mã có thể đổi ` north ` thành NORTH nếu hợp đồng cho phép trim/case-insensitive. Mã chưa biết cần trạng thái unknown/pending hoặc lỗi, không tự chọn một enum hợp lệ gần giống.

Placeholder của nguồn như `N/A`, `UNKNOWN` hoặc `-999` cần được giải thích theo source contract. Không gộp chúng với số 0 hay dữ kiện không áp dụng chỉ vì cùng gây khó cho query.

### 4.5. Giữ raw và giá trị chuẩn hóa riêng

Một record nên truy vết được raw input, parser/rule version, trạng thái và giá trị đã chọn. Không overwrite raw để lịch sử trông sạch.

Khi rule được sửa hoặc có correction, có thể tái xử lý affected scope và giải thích kết quả mới. Raw giữ bằng chứng, không tự là dữ kiện đã hợp lệ để tính nghiệp vụ.

## 5. Chọn cách xử lý giá trị thiếu

### 5.1. Giữ null có nghĩa

Nếu field optional hoặc không áp dụng theo hợp đồng, giữ null với reason có thể là kết quả đúng. Mục tiêu không phải làm null count về 0 bằng mọi cách.

Một field hợp lệ bị null không cần bị biến thành một key giả. Downstream cần hiểu khi nào lookup/aggregate vẫn được phép và khi nào phải giữ pending.

### 5.2. Cách ly hoặc pending

Quarantine phù hợp khi record không đạt điều kiện bắt buộc và cần điều tra/sửa. Pending có thể diễn tả một phụ thuộc chưa tới, như reference record hoặc dữ kiện được hứa bổ sung.

Cần identity/raw reference, reason, owner và đường redrive. “Bỏ khỏi output” không tự giải quyết tính đầy đủ của sản phẩm.

### 5.3. Default chỉ đúng khi được định nghĩa

Quantity mặc định 1 có thể hợp lệ ở một nguồn có hợp đồng rõ, nhưng không được áp cho mọi dòng thiếu quantity. Amount 0 có thể là một giá trị thật; dùng nó cho unknown sẽ làm mất khác biệt.

Nếu một fallback được phép, lưu reason/method/version và original missing state. Người dùng cần biết con số đến từ nguồn hay chính sách điền.

### 5.4. Imputation cho phân tích có mục tiêu riêng

Trong một dataset phân tích/mô hình, có thể có chính sách impute theo thống kê hoặc nhóm phù hợp. Cần nêu mục đích, phương pháp, dữ liệu dùng để ước lượng, cờ imputed và ảnh hưởng phân bố.

Không tự dùng trung bình/median để tạo số tiền giao dịch nguồn mà hệ thống nghiệp vụ chưa xác nhận. Với mô hình học máy, việc fit quy tắc điền cũng cần tránh dùng dữ kiện tương lai hoặc ngoài tập được phép.

### 5.5. Forward fill cần tính đúng thời gian và key

Một thuộc tính trạng thái có thể được carry-forward trong phạm vi hợp đồng, nhưng phải giữ key, thứ tự/hiệu lực và giới hạn thời gian. Không forward fill amount của một giao dịch trước sang giao dịch khác chỉ vì hàng liền nhau.

Nếu lịch sử có delete, patch hoặc correction, phương pháp điền phải tôn trọng nghĩa đó. Dataframe không còn null chưa là bằng chứng dữ liệu được phục hồi đúng.
## 6. Bộ dữ liệu giả định có missing, lỗi và mâu thuẫn

### 6.1. Hợp đồng của tình huống

Có một nguồn SHOP_A, tenant T01. Mỗi business record là một dòng bán hàng ở một lần chụp đã xác định, key gồm source, tenant và line_id. Không có update/delete hoặc nhiều version nghiệp vụ trong bộ chuẩn.

Quy tắc:

- Quantity là số nguyên dương, bắt buộc.
- Unit price là chuỗi chữ số biểu diễn VND nguyên không âm; giá 0 được phép nếu các điều kiện khác đúng.
- Reported total đọc được là số nguyên và dùng đối chiếu với `quantity × unit_price` khi các thành phần hợp lệ. Không có discount, tax hoặc fee trong bộ này.
- Currency được quy ước trim/uppercase và chỉ chấp nhận VND; không thực hiện FX.
- Event time phải theo định dạng ISO có offset, parse được theo hợp đồng của nguồn.
- Customer_id được phép thiếu chỉ khi is_guest = true; giữ trạng thái không áp dụng thay vì tạo customer giả.
- Region là enum NORTH/SOUTH, được phép trim/uppercase.
- Reported total không được dùng như một nguồn thẩm quyền thay cho quantity/price bị thiếu hoặc lỗi.

Các giá trị và ngày giờ đều là dữ kiện hư cấu của bài, không phải hồ sơ giao dịch thật.

### 6.2. Raw fields liên quan số tiền

Dấu `""` là chuỗi rỗng ở nguồn; dấu phẩy trong `"30,000"` là một phần raw value.

| Delivery | Line ID | Quantity raw | Unit price raw | Reported total raw | Currency raw |
|---|---|---|---|---|---|
| D1 | L101 | "2" | "50000" | "100000" | "VND" |
| D2 | L102 | "" | "75000" | "75000" | "VND" |
| D3 | L103 | "1" | "120000" | "120000" | "VND" |
| D4 | L104 | "-1" | "30000" | "-30000" | "VND" |
| D5 | L105 | "1" | "30,000" | "30000" | "VND" |
| D6 | L106 | "3" | "20000" | "60000" | "vnd" |
| D7 | L107 | "3" | "20000" | "50000" | "VND" |
| D8 | L101 | "2" | "50000" | "100000" | "VND" |

D8 lặp lại đúng nội dung nguồn của D1; chỉ metadata delivery khác. Trong scope một lần chụp này, nó không là một dòng bán mới.

### 6.3. Các field còn lại theo line

D8 dùng cùng thuộc tính với L101:

| Line ID | Customer raw | Is guest | Event time raw | Region raw |
|---|---|---|---|---|
| L101 | C1 | false | 2026-06-15T10:00:00+07:00 | " north " |
| L102 | C2 | false | 2026-06-15T10:01:00+07:00 | NORTH |
| L103 | "" | true | 2026-06-15T10:02:00+07:00 | NORTH |
| L104 | C4 | false | 2026-06-15T10:03:00+07:00 | SOUTH |
| L105 | C5 | false | 15/06/2026 10:04 | SOUTH |
| L106 | C6 | false | 2026-06-15T10:05:00+07:00 | south |
| L107 | C7 | false | 2026-06-15T10:06:00+07:00 | SOUTH |

Bộ dữ liệu không cung cấp customer master để xác minh khách ngoài đời có tồn tại hay không. Bài chỉ kiểm tra presence có điều kiện và các quy tắc đã nêu, không tự khẳng định mọi tham chiếu đã được đối soát với hệ thống khác.

## 7. Xây dựng rule và trạng thái kiểm tra

### 7.1. Ví dụ nhóm rule

| Rule | Điều kiểm tra | Cách ghi trạng thái |
|---|---|---|
| KEY_VALID | Key đủ theo scope/grain | Thiếu key không được gom như một key null chung |
| QTY_REQUIRED | Quantity được cung cấp | Raw rỗng → missing bắt buộc |
| QTY_POSITIVE_INTEGER | Quantity parse được, nguyên và > 0 | Chạy sau kiểm tra required/parse thích hợp |
| PRICE_FORMAT | Unit price theo chuỗi chữ số không âm | Không tự đoán dấu phân cách |
| EVENT_TIME_CONTRACT | Timestamp theo định dạng/offset đã quy định | Lỗi format/ngữ cảnh được giữ reason |
| TOTAL_MATCH | Reported total = quantity × unit_price | Chỉ đánh giá khi thành phần cần đã hợp lệ |
| CUSTOMER_CONDITIONAL | Customer bắt buộc nếu không phải guest | Guest thiếu customer là NOT_APPLICABLE |
| CURRENCY_SUPPORTED | Canonical currency là VND | Currency khác không tự quy đổi |
| REGION_ENUM | Canonical region thuộc tập được hỗ trợ | Unknown không tự chọn một vùng hợp lệ |

Thêm kiểm tra parse cho reported total theo schema. Trong bộ này, mọi reported total đều đọc được là integer; lỗi của L107 là quan hệ field, không phải parse.

### 7.2. PASS, FAIL và NOT_EVALUATED

Một rule phụ thuộc quantity không nên báo thêm lỗi “total sai” chỉ vì quantity đang thiếu. Có thể ghi NOT_EVALUATED cùng dependency reason để không nhân các lỗi suy ra từ một nguyên nhân.

NOT_EVALUATED không là PASS toàn record. Nếu dependency bắt buộc đã fail, record vẫn chưa đủ điều kiện chấp nhận.

Với L104, quantity parse được là -1 nhưng không qua rule dương; không chạy TOTAL_MATCH như bằng chứng cho phép bán âm. Với L105, price không parse theo hợp đồng nên không tự tính total từ một giả định dấu phẩy.

### 7.3. Phân loại duplicate trước khi tính mẫu số grain

Vì key hợp lệ và D8 đúng nội dung nguồn của D1 trong cùng snapshot scope, có thể gộp phần business record thành một L101. Raw vẫn giữ D8 để quan sát delivery lặp.

Nếu cùng key khác nội dung, cần xử lý conflict theo hợp đồng nguồn/version/cutoff, không chọn bản mới nhận hơn một cách tùy ý. Nếu key thiếu, không nhóm mọi record thiếu key thành một duplicate duy nhất.

### 7.4. Error list và record status

Một record có thể có nhiều error reason. Giữ danh sách reason hoặc bảng lỗi liên kết tới record key, nhưng record status cần có định nghĩa tổng hợp rõ.

Trong ví dụ: ACCEPTED khi đạt mọi điều kiện bắt buộc; QUARANTINED khi còn lỗi bắt buộc. Missing customer của guest được ghi reason NOT_APPLICABLE_GUEST và vẫn có thể ACCEPTED.

Đừng để mỗi reason row trở thành một dòng fact mới. Join bảng error một-nhiều vào business table rồi SUM có thể nhân amount.

## 8. Oracle làm sạch của bộ dữ liệu

### 8.1. Quyết định từng line

| Line | Kết quả | Reason/chuyển đổi cần thấy | Amount được chấp nhận |
|---|---|---|---:|
| L101 | ACCEPTED | Quantity 2; price 50000; region NORTH | 100000 |
| L102 | QUARANTINED | Quantity bắt buộc bị thiếu; không tự điền 1 | Chưa chấp nhận |
| L103 | ACCEPTED | Guest hợp lệ; customer NULL với reason không áp dụng | 120000 |
| L104 | QUARANTINED | Quantity -1 không hợp lệ cho SALE | Chưa chấp nhận |
| L105 | QUARANTINED | Price format chưa hợp lệ; event time thiếu định dạng/offset theo hợp đồng | Chưa chấp nhận |
| L106 | ACCEPTED | Currency VND và region SOUTH được canonical hóa | 60000 |
| L107 | QUARANTINED | 3 × 20000 = 60000 khác reported 50000 | Chưa chấp nhận |
| D8 của L101 | Duplicate delivery | Không tạo business record/amount mới | Không cộng thêm |

L104 không được chuyển thành return chỉ vì quantity âm. L107 không được sửa total thành 60000 chỉ vì phép nhân ra số đó; quantity, price hoặc total có thể là trường cần nguồn xác nhận lại.

### 8.2. Output business được chấp nhận

| Line ID | Quantity | Unit price, VND | Calculated total, VND | Customer | Region |
|---|---:|---:|---:|---|---|
| L101 | 2 | 50000 | 100000 | C1 | NORTH |
| L103 | 1 | 120000 | 120000 | NULL, guest hợp lệ | NORTH |
| L106 | 3 | 20000 | 60000 | C6 | SOUTH |

Tổng phần được chấp nhận là `100000 + 120000 + 60000 = 280000 VND`, count ba dòng bán hàng. NORTH là 220000, SOUTH là 60000 trong phần này.

Đây không là tổng đầy đủ của cả bảy business record trong scope. Bốn line còn quarantine; reported totals raw của chúng không tự là số đã được xác nhận để cộng vào tổng business.

### 8.3. Thời gian chuẩn hóa của các line đã nhận

Nếu chọn UTC làm biểu diễn so sánh, L101 tương ứng 03:00Z, L103 03:02Z và L106 03:05Z cùng ngày 15/06/2026. Có thể giữ raw timestamp và offset/metadata cần cho ngày nghiệp vụ.

L105 chưa có ngữ cảnh đạt hợp đồng nên không được gán 03:04Z chỉ bằng suy luận các dòng lân cận dùng +07:00. Một bổ sung từ nguồn có thẩm quyền có thể giải quyết, nhưng đó là một bước sửa có evidence.

### 8.4. Missing customer của L103 không phải một lỗi bắt buộc

Chuẩn hóa raw rỗng thành customer NULL ở L103 là đúng theo is_guest = true. Cần giữ reason `NOT_APPLICABLE_GUEST` để không trộn với registered customer thiếu mã.

Không tạo customer_id = 0 hoặc UNKNOWN rồi join vào một customer thật. Nếu downstream cần phân tích guest, có thể dùng cờ/nhóm được định nghĩa, không giả một danh tính cá nhân chung.

## 9. Đo chất lượng với đúng mẫu số

### 9.1. Count theo delivery và theo grain

Trong bộ gốc:

```text
Raw deliveries: 8
Business keys duy nhất trong scope: 7
Delivery lặp bổ sung của L101: 1
ACCEPTED business records: 3
QUARANTINED business records: 4
```

Tỷ lệ delivery lặp bổ sung theo định nghĩa này là 1/8 = 12,5%. Đây không phải tỷ lệ lỗi field của business record.

Theo grain duy nhất, acceptance là 3/7 ≈ 42,86%, quarantine là 4/7 ≈ 57,14%. Nếu dùng tám delivery làm mẫu số chất lượng mà không giải thích, một retry có thể làm tỷ lệ thay đổi dù dữ liệu nghiệp vụ không đổi.

### 9.2. Record lỗi khác rule-hit count

Với thứ tự/rule đã nêu, bốn record quarantine có năm reason chính:

```text
L102: quantity required
L104: quantity positive
L105: price format; event-time contract
L107: total mismatch
```

Năm rule hits không phải năm record lỗi. L105 có hai reason. Những rule phụ thuộc không được đánh giá cần được tách để không phát sinh một loạt lỗi giả do parser đã thất bại.

### 9.3. Completeness có điều kiện

Quantity bắt buộc cho cả bảy line; một line thiếu, nên raw required-quantity missing rate là 1/7 ≈ 14,29% trong scope này.

Customer chỉ bắt buộc với sáu line không guest; cả sáu có mã, nên presence completeness theo điều kiện này là 6/6 = 100%. Điều đó không chứng minh customer master hợp lệ hoặc mọi field khác đều tốt.

Đếm một customer null của guest là một lỗi identity bắt buộc sẽ báo sai chất lượng. Mẫu số phải theo quy tắc áp dụng field, không chỉ theo số row bảng.

### 9.4. Tổng phần hợp lệ không là tổng nguồn

280000 là sum của phần ACCEPTED. Không thêm 0 cho mỗi quarantine rồi gọi là tổng đầy đủ, cũng không bỏ bốn line khỏi mẫu số và báo dữ liệu đạt 100% mà không nêu scope đã lọc.

Có thể báo known accepted total, số record lỗi và những ảnh hưởng còn chưa xác định. Một raw total parse được vẫn có thể không đáng tin khi phương trình hoặc các field khác mâu thuẫn.

## 10. Mã giả cho một đường làm sạch có lineage

```text
Giữ raw cùng source/batch/delivery identity
Xác định schema và scope
Đọc key theo grain; thiếu key đi đường lỗi có raw reference
Phân biệt duplicate cùng nội dung với conflict cùng key

Cho từng business record cần đánh giá:
  giữ raw presence/format flags
  parse từng field theo hợp đồng, ghi status và reason
  canonical hóa những enum/đơn vị được phép
  đánh giá domain rules
  đánh giá cross-field/reference rules khi dependencies hợp lệ
  tổng hợp record status và error list

Nếu ACCEPTED:
  ghi business output theo key/revision và cơ chế chịu retry
Nếu QUARANTINED/PENDING:
  giữ reason, owner, raw và dữ kiện cần để redrive

Ghi rule/schema/correction version và evidence tiến độ
Công bố theo phạm vi đủ/chưa đủ đã định nghĩa
```

Không có một hàm fill-null hoặc drop-invalid nào thay toàn bộ logic này. Engine có thể tối ưu/kết hợp stage nhưng vẫn cần giữ nghĩa và evidence.

Khi parse trả null, vẫn giữ được raw thiếu hay parse lỗi. Khi cùng record có nhiều reason, output business không bị nhân theo số reason.

## 11. Sửa có thẩm quyền và xử lý lại

### 11.1. Một nhánh sửa riêng cho L102

Sau bộ gốc, giả sử owner nguồn cung cấp correction có reference rõ, xác nhận quantity của L102 là 1; unit price 75000 và reported total 75000 được giữ. Đây là dữ kiện bổ sung của nhánh minh họa, không phải điều đã có trong raw ban đầu.

Re-evaluate L102 theo rule: `1 × 75000 = 75000`, các field khác đã hợp lệ. Nếu ghi output thành công, phần accepted có thêm L102 75000, count bốn và tổng 355000 VND.

Ba line L104/L105/L107 vẫn chưa được giải quyết. Tổng 355000 vẫn là phần đã chấp nhận, không tự hoàn tất toàn scope.

### 11.2. Nguồn gốc sửa quyết định tính hợp lệ

Điền quantity = 1 do suy đoán cũng có thể tạo cùng con số 75000, nhưng không có evidence mà hợp đồng yêu cầu. Giá trị số trùng nhau không thay quyền xác nhận dữ kiện.

Giữ original missing state, correction reference, người/cơ chế có thẩm quyền, thời điểm tiếp nhận và rule/output revision. Không sửa raw để nhìn như nguồn đã gửi quantity ngay từ đầu.

### 11.3. Reprocessing không là một giao dịch mới

L102 vẫn là cùng grain dòng bán hàng; correction là revision dữ liệu theo hợp đồng, không phải dòng bán thứ tám. Output key/version và sink phải ngăn cùng correction được redrive nhiều lần thành nhiều khoản 75000.

Một ledger chỉ ghi “đã thấy L102” có thể làm record bị skip mãi dù trước đó chỉ quarantine. Cần trạng thái theo stage/revision, không coi seen là DONE business.

### 11.4. Rule mới khác dữ kiện nguồn mới

Nếu chỉ đổi parser để đọc `30,000`, cần xác nhận format nguồn có nghĩa gì, phiên bản áp dụng và scope ảnh hưởng. Rule mới không tự cho phép đoán offset thời gian của L105 hoặc tự chọn reported total của L107.

Một correction nguồn, một parser change và một model imputation cần lineage khác nhau để downstream hiểu mức tin cậy. Không gộp tất cả thành cờ `cleaned = true`.

## 12. Tránh biến làm sạch thành thiên lệch hoặc mất dữ liệu

### 12.1. Loại dòng có thể đổi phân bố

Nếu missing/error tập trung ở một store, vùng, source hoặc thời kỳ, output sau lọc có thể không còn đại diện scope ban đầu. Không giả lỗi rơi ngẫu nhiên chỉ vì tỷ lệ tổng nhỏ.

Theo dõi chất lượng theo các lát cắt phù hợp và xem nguyên nhân upstream. Báo tổng phần hợp lệ cùng coverage/limits giúp người dùng tránh diễn giải như toàn bộ dân số dữ liệu.

### 12.2. Default có thể che một thay đổi hệ thống

Một deployment nguồn quên gửi quantity sẽ làm missing tăng. Nếu pipeline tự điền 1 mà không giữ flag/metric, lỗi nguồn có thể bị che và tổng sai kéo dài.

Giữ raw missing rate, fallback/imputation rate và lý do theo version/source. “Không còn null ở bảng cuối” không tự chứng minh chất lượng đã tốt hơn.

### 12.3. Không gộp những nghĩa khác nhau vào UNKNOWN

Unknown reference, not applicable guest, source not provided và parse error có thể cần hành động khác. Có thể có một representation chung cho NULL ở storage, nhưng cần status/reason để bảo toàn khác biệt.

Downstream không nên join tất cả chúng vào cùng một entity giả hoặc dùng chung một default numeric như dữ kiện thật.

### 12.4. Đối soát ở nhiều cấp

Kiểm tra count/key, field/domain, cross-field, reference/time và tổng theo phạm vi. Tổng toàn cục khớp chưa loại việc gán nhầm vùng, nhân join hoặc thiếu/thừa bù nhau.

Làm sạch cần bằng chứng về quyết định, không chỉ một biểu đồ null count giảm.
## 13. Schema đầu ra giữ được chất lượng và lineage

### 13.1. Không chỉ có các cột đã cast

Một lớp chuẩn hóa có thể cần những nhóm field sau:

```text
Business key/source/tenant và grain
Giá trị chuẩn hóa theo kiểu/đơn vị đã công bố
Raw reference và delivery/input revision liên quan
Field presence/parse/domain status cần thiết
Record quality status và error/warning reasons
Rule/schema/reference/correction version
Thời điểm đánh giá và output revision
Phạm vi completeness/publication liên quan
```

Không cần đưa tất cả metadata vào mọi bảng phục vụ nếu không hữu ích cho consumer. Nhưng phải còn đường truy vết từ output về quyết định và raw tương ứng.

### 13.2. Ví dụ accepted L103

JSON dưới là một cách biểu diễn minh họa, không phải schema bắt buộc:

```json
{
  "source_system": "SHOP_A",
  "tenant_id": "T01",
  "line_id": "L103",
  "quantity": 1,
  "unit_price_vnd": 120000,
  "reported_total_vnd": 120000,
  "calculated_total_vnd": 120000,
  "currency": "VND",
  "customer_id": null,
  "is_guest": true,
  "customer_status": "NOT_APPLICABLE_GUEST",
  "event_at_utc": "2026-06-15T03:02:00Z",
  "region": "NORTH",
  "quality_status": "ACCEPTED",
  "ruleset_version": "clean-v1",
  "error_codes": [],
  "raw_reference": "<reference-to-D3-raw-artifact>"
}
```

Customer NULL không làm record thất bại vì hợp đồng có điều kiện. Giữ source timestamp trong raw/lineage để có thể giải thích phép đổi sang UTC.

### 13.3. Typed null của lỗi parse cần status đi kèm

Với L105, một staging table có thể chưa có `unit_price_vnd` hoặc `event_at_utc` hợp lệ. Nếu lưu null ở cột typed, còn phải giữ được:

```text
unit_price raw = "30,000"
unit_price status = FORMAT_ERROR
raw unit_price was provided = true

event time raw = "15/06/2026 10:04"
event time status = CONTRACT_ERROR

TOTAL_MATCH = NOT_EVALUATED do dependency không hợp lệ
record status = QUARANTINED
```

Không làm L105 trông như hai field chưa từng được nguồn gửi. Error code và raw evidence giúp owner xác minh đúng format/timezone trước khi sửa.

### 13.4. Quarantine cần resolution history

Khi L102 được sửa và chấp nhận, giữ sự kiện resolution/correction và assessment version. Không xóa toàn bộ dấu vết missing ban đầu để dashboard lịch sử trông như chưa từng có lỗi.

Có thể có bảng current quality state và bảng lịch sử đánh giá/correction. Consumer phải biết đang đọc ảnh hiện tại hay mọi revision để không nhân record.

## 14. SQL đối soát phần đã xử lý

### 14.1. Một row assessment cho một grain ở một version

Giả sử `record_quality_assessment` có đúng một ảnh assessment hiện hành cho mỗi business key trong batch/ruleset đang chọn. Error list được lưu riêng hoặc ở field không làm nhân row.

SQL mô tả ý tưởng:

```sql
SELECT
    COUNT(*) AS unique_business_records,
    SUM(CASE
        WHEN quality_status = 'ACCEPTED' THEN 1
        ELSE 0
    END) AS accepted_records,
    SUM(CASE
        WHEN quality_status = 'QUARANTINED' THEN 1
        ELSE 0
    END) AS quarantined_records,
    SUM(CASE
        WHEN quality_status = 'ACCEPTED' THEN calculated_total_vnd
        ELSE 0
    END) AS accepted_partial_total_vnd
FROM record_quality_assessment
WHERE batch_id = 'demo-original'
  AND ruleset_version = 'clean-v1';
```

Kỳ vọng của bộ gốc là 7, 3, 4 và 280000. Các bảng/cột là quy ước minh họa; truy vấn không tự tạo parser hoặc dedup.

`ELSE 0` ở phép tổng này chỉ tính đóng góp của phần ACCEPTED, không sửa amount lỗi thành 0 trong dữ liệu. Tên `accepted_partial_total` giữ rõ giới hạn của kết quả.

### 14.2. Không SUM sau khi nhân row bởi reason

Nếu L105 có hai reason, một join assessment → error rows có thể tạo hai bản L105. Với những bảng khác, một record nhiều warning cũng có thể nhân amount dù nó accepted.

Tính record metrics ở grain một dòng/record hoặc dùng cách đếm duy nhất phù hợp. Rule-hit metrics có grain khác, cần query/report riêng. Đừng thêm DISTINCT tùy ý vào SUM để che lỗi join; hai giao dịch thật có thể cùng amount.

### 14.3. Đối chiếu theo nhóm

Với phần accepted gốc, NORTH 220000/count 2 và SOUTH 60000/count 1. Đối chiếu tổng nhóm với 280000 giúp phát hiện lỗi phân loại/nhân bản, nhưng vẫn cần kiểm tra key và mapping.

Khi có correction L102, dùng assessment/output revision mới và expected tương ứng. Không trộn ảnh `demo-original` với ảnh sau sửa rồi gọi sự chênh là lỗi engine.

### 14.4. Chọn grain của lịch sử sửa

Một correction có thể thêm một bản lịch sử nhưng không thêm một dòng bán hiện hành. Nếu báo số lần sửa, đếm correction records; nếu báo dòng bán, chọn business grain/revision theo hợp đồng.

Số lượng raw, normalized, accepted và correction có thể khác nhau hợp lệ. Cần phương trình đối soát theo từng scope thay vì buộc mọi bảng có cùng row count.

## 15. Vận hành quy trình làm sạch

### 15.1. Rule có owner và version

Mỗi rule cần mô tả, phạm vi, severity, dependency và cách xử lý khi fail. Một parser format có thể thuộc owner source contract; mâu thuẫn total cần nguồn nghiệp vụ xác nhận; lỗi reference cần owner master data.

Không để mọi lỗi cùng chảy về một queue không người chịu trách nhiệm. Record được cách ly mà không có đường sửa/redrive vẫn là một phần dữ liệu chưa hoàn tất.

### 15.2. Tách profiling với quyết định chấp nhận

Profiling giúp tìm pattern mới, phân bố, range, cardinality hoặc nguồn lỗi. Một sample có thể gợi ý rule nhưng không tự chứng minh toàn bộ dữ liệu thỏa điều kiện bắt buộc.

Các kiểm tra cần để accept từng record/phạm vi phải được hiện thực theo hợp đồng. Quy tắc thống kê/outlier cũng không tự chứng minh giá trị cực trị là sai; có thể là sự kiện thật cần xác minh.

### 15.3. Quan sát chất lượng theo thời gian và scope

Theo dõi missing/parse/domain/cross-field/conflict rates, accepted/quarantine/pending counts, tuổi pending, correction/redrive progress và output completeness.

Giữ mẫu số, batch/source/ruleset và thời điểm lấy metric. Một tỷ lệ tăng có thể do nguồn thay format, thay scope hoặc retry tăng; cần evidence để phân biệt.

Nếu metric thiếu hoặc quá cũ, thể hiện không biết trạng thái. Không thay missing metric bằng 0 errors rồi công bố dữ liệu như đã đạt kiểm tra.

### 15.4. Performance không được đổi nghĩa lỗi

Có thể kiểm tra required/format rẻ trước, chạy domain và cross-field theo dependency, cache reference có version hoặc xử lý theo batch. Không tối ưu bằng cách skip mọi lỗi mà không giữ trạng thái.

Trong bộ gốc, cần giữ cả hai lỗi độc lập của L105 để ra diagnostics đã nêu. Một chế độ fail-fast có thể phù hợp với mục tiêu khác, nhưng phải ghi rõ mức completeness của error reporting, không so rule-hit count giữa hai chế độ như cùng nghĩa.

### 15.5. Bảo vệ raw và dữ liệu điều tra

Lưu đủ evidence để sửa, đồng thời giới hạn dữ liệu nhạy cảm trong log/cảnh báo và quyền truy cập raw theo phạm vi cần dùng. Raw reference thường hữu ích hơn việc lặp toàn payload ở mọi nơi.

Retention cần phục vụ replay/correction/đối soát đã được xác định. Không dọn bản gốc hoặc resolution metadata khi còn đường rebuild/điều tra cần đến chúng, cũng không giữ mọi bản sao vô hạn vì chưa có policy.

## 16. Spark, dbt, lakehouse và DataOps

### 16.1. Spark và parser/schema

Trong Spark hoặc engine khác, chọn schema/kiểu rõ và kiểm chứng cách parser xử lý malformed values, null, timestamp, precision và locale ở cấu hình thực tế.

Một API có thể trả null hoặc làm batch fail theo chế độ; application cần giữ reason đúng. Không suy một chế độ tolerant có nghĩa dữ liệu đã hợp lệ, hay một CAST không lỗi chứng minh nghĩa amount/key đúng.

Đường streaming còn cần identity/checkpoint/sink chịu retry. Một record quarantine được redrive có thể đã ingest từ trước, nên phạm vi xử lý không chỉ là timestamp input mới nhất.

### 16.2. dbt và các lớp mô hình

Một lớp staging có thể giữ raw-normalized fields cùng quality status; lớp business chỉ dùng phần đạt hợp đồng hoặc thể hiện coverage rõ. Các kiểm tra model cần đúng grain/key và ngữ nghĩa dữ liệu.

Không dùng một WHERE loại null rồi coi mọi dòng còn lại chứng minh nguồn hoàn chỉnh. Với conditional missing như guest, cũng không đặt một kiểm tra not-null toàn bộ customer nếu hợp đồng cho phép thiếu.

Incremental model phải nhận correction/revision và thay đóng góp cũ phù hợp. Append một assessment mới rồi SUM mọi revision có thể nhân L102 khi redrive.

### 16.3. Lakehouse và trạng thái dữ liệu

Giữ raw, lịch sử assessment/correction và ảnh business current theo semantics rõ. Ghi qua engine/giao thức bảng/catalog tương thích cho append, merge và delete/retraction khi cần.

Nếu cùng một correction được gửi lại sau crash, output identity/version/operation ledger cần giữ hiệu ứng đúng. Một MERGE có biểu thức cộng delta vẫn có thể cộng lại nếu không được bảo vệ.

Nhiều bảng quality/business/audit không tự commit nguyên tử cùng nhau. Nếu sản phẩm cần cùng cutoff, cần transaction phù hợp hoặc cơ chế staging/publication với trạng thái đầy đủ được thiết kế.

### 16.4. DataOps nối chất lượng với sản phẩm

Lưu contract/ruleset/parser/reference/correction version và owner. Lineage nối số liệu cuối với raw và quyết định làm sạch giúp giải thích vì sao một line bị loại hoặc sửa.

Điều phối live/backfill/redrive để không ghi đè nhau hoặc làm mọi lỗi cũ bị skip bởi một ledger seen-only. Capture progress, business completeness và publication phải có ranh giới riêng.

Automation có thể phát hiện, phân công và áp những rule đã được phép. Không tự sửa số tiền, suy missing thành 0/1 hoặc bỏ record bắt buộc chỉ để đạt tỷ lệ chất lượng đẹp.

## 17. Tình huống nghiệm thu

Các ca dưới là kế hoạch kiểm tra trên môi trường phù hợp, không phải kết quả thực nghiệm đã chạy. Mỗi ca cần input, ruleset, trạng thái đầu, kỳ vọng và cách đối soát.

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Chuỗi rỗng/null/field vắng | Phân loại presence theo source contract, không gộp mọi nghĩa |
| L103 guest thiếu customer | Được accept với reason không áp dụng, không tạo customer giả |
| Registered customer thiếu ID | Đi đúng đường lỗi/pending bắt buộc theo hợp đồng |
| Quantity thiếu | Không tự điền 1 hoặc lấy total chia price khi chưa được phép |
| Quantity âm của SALE | Không dùng ABS hoặc đổi thành return tùy ý |
| Unit price có dấu phân cách chưa xác nhận | Giữ format error và raw, không đoán locale |
| Unit price 0 hợp lệ theo contract | Không tự coi 0 là missing |
| Timestamp thiếu offset/ngữ cảnh | Không thay ingest/now mà vẫn gọi event time gốc |
| L107 đúng kiểu nhưng sai phương trình | Phát hiện inconsistency, không tự chọn một field làm đúng |
| D8 cùng nội dung L101 | Không tạo thêm business record/amount |
| Cùng key khác nội dung | Conflict hoặc source-version resolution theo hợp đồng, không last-arrival tùy ý |
| L105 có hai lỗi độc lập | Record error count và rule hits không bị nhầm |
| Correction L102 được xác nhận | Output 75000 một lần, partial total 355000 với revision đúng |
| Correction retry sau output commit | Không append thêm dòng bán hoặc giữ ledger khiến pending không được xử lý |
| Join assessment với error list | Không nhân business amounts theo số reason |
| Metric thiếu/source scope đổi | Không báo zero errors hoặc so tỷ lệ khác mẫu số như cùng định nghĩa |

Bộ gốc cần bảy grain duy nhất, ba accepted tổng 280000 và bốn quarantine với reasons đã nêu; raw có tám delivery. Nhánh sửa L102 có count accepted bốn, partial total 355000 và ba line vẫn chưa giải quyết.

Các scope/nhánh phải tách rõ. Không cộng expected của bộ gốc và bộ sau sửa thành một tổng nghiệp vụ mới. Kiểm thử hữu hạn không thay bảo đảm engine/sink hoặc chứng minh mọi lịch lỗi/đồng thời đều an toàn.

## 18. Bài tập tự kiểm tra

### Bài 1: Phân loại missing/lỗi

L102, L103, L104, L105 và L107 khác nhau về loại vấn đề thế nào? Vì sao L103 thiếu customer không cùng nghĩa với L102 thiếu quantity?

Nếu parser biến price `30,000` thành null, cần giữ thêm thông tin gì để không nhầm với source không gửi giá?

### Bài 2: Tính phần hợp lệ

Liệt kê các line accepted gốc, total mỗi line và tổng/count. Tính tổng theo NORTH/SOUTH.

Có được gọi tổng 280000 là tổng đầy đủ của bảy business record hoặc thêm 0 cho bốn quarantine để tạo một tổng toàn nguồn không?

### Bài 3: Mẫu số chất lượng

Có bao nhiêu delivery và bao nhiêu grain duy nhất? Theo định nghĩa delivery lặp bổ sung của bài, tỷ lệ duplicate là bao nhiêu?

Acceptance/quarantine rate theo grain là bao nhiêu? Vì sao năm reason chính không đồng nghĩa năm record lỗi?

### Bài 4: Completeness có điều kiện

Quantity missing rate là bao nhiêu trong bộ? Customer presence completeness của những dòng bắt buộc là bao nhiêu?

Con số customer 100% có chứng minh customer master tồn tại hoặc các field khác đều đúng không?

### Bài 5: Mâu thuẫn và sửa có nguồn

L107 có quantity 3, price 20000 và total 50000. Phép tính nào phát hiện vấn đề? Có đủ thẩm quyền tự đổi reported total thành 60000 không?

Khi nguồn xác nhận quantity L102 = 1, phần accepted đổi thế nào? Vì sao không xem correction là một dòng bán mới và không sửa raw thiếu ban đầu thành đầy đủ?

### Bài 6: Chuẩn hóa và imputation

Vì sao có thể trim/uppercase region/currency của bộ mà không mặc định làm vậy với mọi business key? `0012` có tự là số 12 không?

Khi nào giữ null/default/impute có thể hợp lệ, và cần metadata gì? Vì sao không dùng mean/median để tự tạo amount giao dịch nguồn?

### Bài 7: Replay và reporting

Một record seen trong raw nhưng quarantine có nên bị skip như DONE mãi khi có correction không? Nếu output đã commit rồi progress lỗi, retry cần được bảo vệ thế nào?

Một dashboard SUM amount sau join với nhiều error rows có thể sai ra sao? Cần grain/metadata nào để báo phần hợp lệ và chất lượng đúng?

## 19. Gợi ý tự đối chiếu

**Bài 1:** L102 thiếu quantity bắt buộc; L103 thiếu customer hợp lệ do guest; L104 parse được nhưng quantity sai miền SALE; L105 lỗi format price và time contract; L107 đúng kiểu nhưng mâu thuẫn cross-field. Giữ raw presence/value, parse status, reason và ruleset để typed null của parser không xóa mất nguyên nhân.

**Bài 2:** Accepted là L101 100000, L103 120000 và L106 60000, tổng 280000 VND/count 3. NORTH 220000/count 2, SOUTH 60000/count 1. Bốn line chưa đạt hợp đồng nên tổng toàn scope chưa được xác nhận; gán đóng góp unknown bằng 0 không làm nó thành tổng đầy đủ.

**Bài 3:** Tám delivery, bảy grain; một delivery lặp bổ sung, rate 1/8 = 12,5% theo định nghĩa đã nêu. Acceptance 3/7 ≈ 42,86%, quarantine 4/7 ≈ 57,14%. L105 có hai reason nên năm rule hits chỉ liên quan bốn record lỗi, không được đổi mẫu số hoặc nhân record theo reason.

**Bài 4:** Quantity bắt buộc cho bảy line, thiếu một nên 1/7 ≈ 14,29%. Customer bắt buộc cho sáu non-guest và cả sáu có mã, completeness presence 100%. Bộ không có customer master để chứng minh tồn tại và tỷ lệ một field không thay kiểm tra field/quan hệ khác.

**Bài 5:** 3 × 20000 = 60000 khác 50000, nhưng chưa biết quantity, price hay reported total là nguồn cần sửa nên không tự chọn. Correction có xác nhận quantity L102 = 1 làm nó hợp lệ 75000; accepted count thành 4, partial total 355000. Giữ cùng grain và correction/output revision, raw ban đầu vẫn là evidence missing; ba line khác vẫn quarantine.

**Bài 6:** Hợp đồng của enum trong bộ cho phép trim/case-insensitive; identity của key có thể phân biệt case/khoảng trắng/số 0 đầu. `0012` không tự là số 12. Giữ null khi có nghĩa, default/impute khi đúng mục đích và được phép, kèm original state, method/reason/version/lineage. Một phép thống kê không xác nhận amount nghiệp vụ đã thực sự phát sinh.

**Bài 7:** Seen/raw-durable khác business DONE. Correction phải vào đường re-evaluate affected scope thay vì bị ledger skip; replay output cần key/revision/idempotency hoặc commit protocol phù hợp. Join error một-nhiều có thể nhân rows và amount, nên tính record/business metrics ở grain một ảnh hiện hành/record và rule-hit metrics riêng, giữ batch/source/ruleset/output revision cùng mẫu số/completeness.

## 20. Ghi nhớ

Làm sạch dữ liệu là giữ đúng nghĩa và nguồn gốc của quyết định, không chỉ giảm null hoặc làm CAST thành công. Missing hợp lệ, lỗi parse, lỗi miền và mâu thuẫn cần cách xử lý khác nhau.

Giữ raw, grain/key, trạng thái chất lượng, rule/correction version và đường redrive. Công bố tổng phần hợp lệ cùng coverage rõ để dữ liệu bị cách ly hoặc được điền không âm thầm trở thành một khẳng định sai về toàn nguồn.