# Nhận diện thay đổi tracking, schema và quy trình thu thập

## Mục tiêu học tập

Trong chương **Nguồn dữ liệu** của module **DATA_ANALYTICS**, một câu hỏi kinh doanh chỉ được trả lời đáng tin cậy khi người phân tích hiểu **dữ liệu đã được tạo ra, truyền đi, lưu trữ và biến đổi như thế nào**. Một đợt cập nhật ứng dụng có thể làm số sự kiện giảm mạnh trên dashboard ngay cả khi hành vi người dùng không thay đổi.

Sau bài này, bạn có thể:

1. Phân biệt **thay đổi tracking** (ghi nhận sự kiện), **thay đổi schema** (cấu trúc/kiểu/ý nghĩa dữ liệu) và **thay đổi quy trình thu thập** (đường đi, lịch, nguồn và quy tắc nạp dữ liệu).
2. Nhận diện các dấu hiệu bất thường ở số sự kiện, độ phủ, tỷ lệ giá trị thiếu, bản ghi trùng, độ trễ, phiên bản ứng dụng và tỷ lệ nối bảng.
3. Đối chiếu trước/sau một thay đổi mà không nhầm lỗi đo lường với thay đổi thực sự của KPI.
4. Dùng SQL và Python/R để tạo các kiểm tra chất lượng có thể tái lập, đồng thời hiểu giới hạn của từng phép kiểm tra.
5. Lập một quy trình kiểm soát thay đổi để việc khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo vẫn dựa trên bằng chứng nhất quán.

## 1. Từ hành vi kinh doanh đến một dòng dữ liệu

Giả sử người dùng nhấn nút tìm kiếm chỗ ở. Hệ thống có thể ghi nhận sự kiện **search_submitted** với thời gian, người dùng, phiên ứng dụng và bộ lọc tìm kiếm. Nhưng một sự kiện nhìn thấy trong kho dữ liệu là kết quả của nhiều khâu:

~~~mermaid
flowchart LR
    A["Hành vi thực tế"] --> B["Mã tracking / SDK"]
    B --> C["Gửi sự kiện"]
    C --> D["Collector / hàng đợi"]
    D --> E["Lưu sự kiện thô"]
    E --> F["Biến đổi / chuẩn hóa"]
    F --> G["Bảng phân tích"]
    G --> H["KPI / thử nghiệm / dự báo"]
~~~

Một thay đổi tại bất cứ khâu nào đều có thể thay đổi dữ liệu đầu ra. Ví dụ:

- **Hành vi thật thay đổi:** ít người thực hiện tìm kiếm hơn.
- **Tracking thay đổi:** mã mới gửi sự kiện tên khác, hoặc không gửi trên một hệ điều hành.
- **Schema thay đổi:** trường thời gian từ giây sang mili giây, hoặc tên trường user_id thành actor_id.
- **Thu thập thay đổi:** collector bị lỗi, nạp chậm 24 giờ, hoặc nạp lại một lô hai lần.
- **Biến đổi thay đổi:** câu truy vấn lọc theo tên sự kiện cũ, join thiếu khóa mới hoặc thay quy tắc loại trùng.

Nếu chỉ nhìn biểu đồ KPI, các tình huống trên có thể trông giống nhau. **Đối tượng cần kiểm tra đầu tiên là chuỗi tạo dữ liệu (data lineage), không phải lập tức kết luận thị trường hay sản phẩm biến động.**

### Một bản ghi sự kiện tối thiểu

Ví dụ các cột thường hữu ích trong một bảng raw event:

| Cột | Ý nghĩa | Rủi ro cần kiểm tra |
| --- | --- | --- |
| event_id | Định danh duy nhất cho lần phát sinh sự kiện theo hợp đồng | Retry có thể tạo dòng trùng hoặc event_id không ổn định |
| event_name | Tên hành động được ghi nhận | Rename, sai chính tả, thay ý nghĩa |
| user_id, session_id | Định danh người/phiên theo quy tắc sản phẩm | Người chưa đăng nhập, đổi cơ chế identity, giá trị thiếu |
| occurred_at | Thời điểm hành động diễn ra tại nguồn | Múi giờ, đồng hồ thiết bị sai, đơn vị giây/mili giây |
| received_at | Thời điểm hệ thống tiếp nhận | Nạp muộn, gửi lại, mạng gián đoạn |
| platform, app_version, sdk_version | Nguồn và phiên bản ghi nhận | Chỉ một phiên bản/thiết bị bị mất sự kiện |
| schema_version | Phiên bản cấu trúc/ý nghĩa của payload | Phần mềm đọc sai phiên bản |
| properties | Dữ liệu nghiệp vụ đi kèm sự kiện | Field đổi tên, null, type, đơn vị tiền |
| ingest_batch_id | Lô thu thập/nạp dữ liệu | Nạp lại một lô, thiếu lô, sự cố pipeline |

Không phải mọi hệ thống đều có đủ trường trên. Nếu thiếu trường thiết yếu, hãy ghi lại **giới hạn có thể kiểm chứng** và đề xuất bổ sung instrumentation phù hợp.

## 2. Ba loại thay đổi cần phân biệt

| Loại | Ví dụ | Dấu hiệu thường thấy | Tác động đến phân tích |
| --- | --- | --- | --- |
| **Tracking/instrumentation** | search_submitted được đổi thành search_submitted_v2; một SDK không gửi trên Android | Số sự kiện cũ giảm, sự kiện mới tăng; lệch theo app_version | KPI/funnel giả giảm; số lần hành động trên một người bị thay đổi |
| **Schema/data contract** | listing_id từ số sang chuỗi; amount từ VND sang đơn vị nhỏ hơn; thuộc tính country chuyển vào context | Lỗi parse, tăng null, số giá trị không hợp lệ, thay số cột | Join sai, tổng tiền sai theo bội số, phân khúc rỗng |
| **Quy trình thu thập/ingestion** | Đổi batch ngày sang streaming; đổi nguồn client sang server; đổi lịch nạp hoặc cơ chế retry | Độ trễ biến động, trùng event, thiếu partition, backfill | Báo cáo chưa đủ dữ liệu, nhầm sự kiện trùng thành nhiều chuyển đổi |

Một thay đổi có thể thuộc **nhiều loại**. Ví dụ, chuyển tracking giao dịch từ client sang server vừa thay đổi nguồn thu thập, vừa thay đổi thời điểm phát sinh và có thể thay đổi schema.

Phải xem **ý nghĩa nghiệp vụ (semantics)**, không chỉ tên trường hay kiểu dữ liệu. Hai event cùng tên nhưng một bản được phát khi người dùng **nhấn nút**, bản kia phát khi hệ thống **trả kết quả thành công**, có thể biểu diễn hai hành vi khác nhau.

### Các câu hỏi trước khi coi hai sự kiện là tương đương

- Cùng **điểm phát sinh** trong luồng người dùng không?
- Một hành động được ghi **một lần hay nhiều lần**, có retry hoặc gửi từ cả client lẫn server không?
- Cùng **đơn vị quan sát** (người, session, booking, request) không?
- Cùng **quần thể đủ điều kiện** và điều kiện thiết bị/ứng dụng không?
- Cùng **thời điểm** và **điều kiện thành công/thất bại** không?
- Có khác biệt về **thu thập khi offline**, quyền riêng tư hoặc quy tắc đồng ý theo dõi không?

Nếu chưa xác nhận những điểm này, **không cộng hoặc thay thế hai sự kiện trong KPI chỉ vì tên có vẻ giống nhau**.

## 3. Tình huống: KPI giảm mạnh sau khi đổi tên sự kiện

**Dữ liệu sau đây hoàn toàn giả lập để học tập.**

Một nền tảng cho thuê đo **tỷ lệ người dùng đủ điều kiện gửi ít nhất một yêu cầu tìm kiếm trong kỳ 7 ngày**. Thử nghiệm phát hành phiên bản ứng dụng mới bắt đầu ngày **08/10/2026**. Trước đó, ứng dụng gửi event **search_submitted**; phiên bản mới gửi **search_submitted_v2**.

Đội tracking đã xác nhận về mặt **hợp đồng nghiệp vụ** rằng hai tên sự kiện cùng biểu diễn hành động người dùng *gửi yêu cầu tìm kiếm*. Một số người dùng sử dụng nhiều thiết bị hoặc phiên bản ứng dụng nên có thể xuất hiện dưới cả hai tên trong cùng kỳ.

| Chỉ số | Trước đổi (01–07/10/2026) | Sau đổi (08–14/10/2026) |
| --- | ---: | ---: |
| Người dùng đủ điều kiện, không trùng trong kỳ | 10.000 | 10.000 |
| Người có ít nhất một search_submitted | 6.000 | 1.000 |
| Người có ít nhất một search_submitted_v2 | 0 | 5.200 |
| Người xuất hiện trong **cả hai** nhóm event | 0 | 200 |

Câu hỏi: **Tỷ lệ người thực sự gửi tìm kiếm có giảm từ 60% xuống 10% không?**

### 3.1. Sai số khi chỉ lọc tên event cũ

Nếu truy vấn vẫn chỉ tính **search_submitted**:

\[
p_{\mathrm{cũ,trước}}=\frac{6.000}{10.000}=60\%,\qquad
p_{\mathrm{cũ,sau}}=\frac{1.000}{10.000}=10\%.
\]

Báo cáo sẽ thể hiện mức giảm **50 điểm phần trăm**, nhưng đang đo **độ phủ của tên tracking cũ**, không còn đo đầy đủ hành vi tìm kiếm.

### 3.2. Sai số khi cộng hai số người mà không loại trùng

Nếu cộng 1.000 người của event cũ với 5.200 người của event mới, ta có **6.200 người** và báo cáo **62%**. Tuy nhiên, **200 người được đếm hai lần**.

Tỷ lệ người có ít nhất một trong hai event phải dùng **hợp** của hai tập:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Sau thay đổi:

\[
|A\cup B|=1.000+5.200-200=6.000,\qquad
p_{\mathrm{hợp}}=\frac{6.000}{10.000}=60\%.
\]

Trong bộ số liệu giả lập, tỷ lệ sau chuẩn hóa **bằng 60% ở cả hai kỳ**, còn tỷ lệ tracking cũ đơn lẻ giảm mạnh. Điều này là **bằng chứng về thay đổi cách ghi nhận**; nó **không chứng minh** hành vi thực tế chắc chắn không đổi. Phải kiểm tra sự tương đương semantics, độ đầy đủ của dữ liệu, độ phủ thiết bị và cấu trúc quần thể trước khi kết luận.

**Chú ý:** Hai tập người đủ điều kiện ở hai kỳ có thể không gồm đúng cùng một danh sách cá nhân. Sự giống nhau về tổng số 10.000 không chứng minh cơ cấu người dùng giống nhau. Muốn giải thích biến động kinh doanh, cần xem thêm nền tảng thiết bị, nguồn truy cập, phân khúc và mùa vụ.

## 4. Phân biệt thay đổi thật và thay đổi đo lường

Một cách điều tra hữu ích là **không nhìn riêng một tổng số event**, mà tạo “hồ sơ sự cố” theo những chiều độc lập.

| Dấu hiệu | Câu hỏi kiểm tra | Nguồn đối chiếu |
| --- | --- | --- |
| Event cũ giảm đúng ngày release | Có event mới tăng tương ứng không? | Lịch triển khai, event catalog, SDK version |
| Giảm tập trung ở một nhóm | Có lỗi tracking trên Android/iOS/web không? | Bảng tỷ lệ theo platform và app_version |
| Tổng người dùng hoạt động ổn, event hành động giảm | Sản phẩm thật thay đổi hay tracking bị mất? | Server log, request thành công, chỉ số phụ |
| Event tăng gấp đôi sau chuyển client/server | Có hai nguồn gửi cùng một hành động không? | event_id, order_id, source, collection path |
| Thiếu dữ liệu chủ yếu ở kỳ gần nhất | Sự kiện đến muộn hoặc job chưa chạy hết? | received_at, ingest_batch_id, lịch pipeline |
| Giá trị tiền tăng 100 hoặc 1000 lần | Có đổi tiền tệ hay đơn vị không? | Schema contract, ví dụ payload trước/sau |
| Tỷ lệ join đơn hàng–khách giảm | ID đổi kiểu, format hoặc quyền truy cập? | Khóa nguồn, tỉ lệ unmatched, schema versions |

### 4.1. Phải phân tích **tử số và mẫu số**

Nếu KPI là tỷ lệ gửi tìm kiếm:

\[
\mathrm{SearchSubmitRate}=
\frac{\text{số người đủ điều kiện có ít nhất một hành động gửi tìm kiếm}}
{\text{số người dùng đủ điều kiện}}.
\]

Một thay đổi ở **cách xác định người đủ điều kiện** cũng khiến tỷ lệ thay đổi, ngay cả khi mọi event vẫn được gửi đúng. Ví dụ, đổi logic từ “người mở trang tìm kiếm” sang “mọi người mở ứng dụng” sẽ làm mẫu số tăng.

Khi điều tra, phải xem:

1. **Số người đủ điều kiện** theo ngày và kênh.
2. **Số người phát sinh event** theo từng event name/phiên bản.
3. **Tỷ lệ** trên cùng mẫu số đã định nghĩa.
4. **Tỷ lệ thiếu user_id** và tình trạng một người bị tách thành nhiều ID.
5. **Tỷ lệ event trùng, dữ liệu đến muộn, không ghép được dimension**.

### 4.2. Chuẩn hóa theo mức tiếp xúc

Tổng số event thường phụ thuộc quy mô người dùng. Vì vậy cần so sánh thêm:

- Event trên **1.000 người đủ điều kiện**.
- **Người dùng duy nhất** có event / người đủ điều kiện.
- Event trên **session**, nếu session có định nghĩa nhất quán.
- Event trên **request server thành công**, nếu hai dữ liệu phản ánh cùng hành động và độ trễ cho phép so sánh.

Mỗi phép đo trả lời một câu hỏi khác nhau. Ví dụ, tỷ lệ người dùng có ít nhất một event có thể ổn định trong khi **số event trên mỗi người** tăng do tracker gửi trùng. Không được thay chỉ số định nghĩa sẵn bằng một chỉ số thuận tiện mà không ghi chú.

## 5. Kiểm tra thay đổi schema: cấu trúc và ý nghĩa

**Schema** không chỉ là danh sách tên cột. Một **data contract** đáng dùng trong phân tích cần mô tả tên, kiểu, nullability, định dạng, đơn vị, quy tắc duy nhất, phạm vi giá trị và ý nghĩa nghiệp vụ của trường.

### 5.1. Ví dụ các thay đổi không giống nhau về rủi ro

| Thay đổi | Ví dụ | Phân tích rủi ro |
| --- | --- | --- |
| Thêm field tùy chọn | Thêm device_language | Thường có thể tương thích với consumer biết bỏ qua field lạ, nhưng vẫn cần kiểm tra |
| Đổi tên field | customer_id → actor_id | Truy vấn cũ có thể nhận NULL, mất join hoặc lỗi parse |
| Đổi kiểu | listing_id từ integer sang string | Có thể làm lỗi join; phải giữ số 0 đầu định danh nếu có |
| Đổi đơn vị | price_vnd → price_minor_units | Tổng tiền có thể sai hàng trăm lần nếu không đổi công thức |
| Đổi ngữ nghĩa | checkout_completed từ “xác nhận client” thành “thanh toán được server chấp nhận” | Không thể gộp chuỗi thời gian như cùng một KPI |
| Đổi nullability | experiment_group từ bắt buộc sang có thể NULL | Tỷ lệ phân nhóm không xác định tăng, ảnh hưởng phân tích A/B |
| Đổi cấu trúc nested | properties.listing_id → context.listing_id | Flatten/JSON path cũ có thể tạo nhiều NULL |
| Đổi timestamp | occurred_at từ epoch giây sang epoch mili giây | Ngày sai hoàn toàn nếu dùng sai đơn vị |
| Đổi khóa | Một event_id theo request thành một event_id theo retry | Đếm trùng và quy tắc dedup thay đổi |

Một thay đổi thêm field đôi khi **tương thích về mặt cấu trúc**, nhưng không mặc nhiên tương thích về **nghiệp vụ hoặc chất lượng**. Ngược lại, đổi kiểu có thể được xử lý bằng chuyển đổi nếu có quy tắc rõ ràng và thử nghiệm dữ liệu trước/sau.

### 5.2. Thực hành kiểm tra schema trước/sau

Trước release, lưu một bảng mô tả ít nhất:

| Thuộc tính | Schema v1 | Schema v2 | Quy tắc chuyển đổi |
| --- | --- | --- | --- |
| event_name | search_submitted | search_submitted_v2 | Cùng hành động theo hợp đồng đã xác minh |
| user_id | STRING, có thể thiếu với khách ẩn danh | STRING, có thể thiếu | Chỉ tính KPI ở quần thể đủ điều kiện có định danh đã chốt |
| listing_id | INTEGER | STRING | So sánh trên dạng chuỗi chuẩn được nguồn xác nhận |
| occurred_at | ISO 8601 có timezone | Epoch mili giây UTC | Chuyển đúng đơn vị và múi giờ trước khi nhóm theo ngày |
| query_length | INTEGER, đơn vị ký tự | INTEGER, đơn vị ký tự | Không thay đổi nếu kiểm tra tương thích thành công |

Các giá trị trong bảng chỉ là **ví dụ**. Đối với dữ liệu thật, thông tin phải lấy từ hợp đồng tracking/schema của đội sở hữu nguồn; không được suy ra từ tên cột.

**Lưu ý múi giờ:** timestamp UTC khi phân nhóm theo ngày nghiệp vụ ở Việt Nam cần chuyển sang **Asia/Ho_Chi_Minh** tại bước tính ngày. Không lấy ngày UTC rồi gán nhãn “ngày Việt Nam” nếu hai mốc ngày không trùng.

### 5.3. Phân biệt lỗi parser và thay đổi phân phối

Sau đổi schema, có thể thấy tỷ lệ null của trường mới tăng đột biến. Cần xác minh:

- Field **thật sự bị thiếu** trong payload hay parser chỉ đang đọc sai JSON path?
- Chỉ xuất hiện trên **app_version** mới hay cả bản cũ?
- Null là **giá trị hợp lệ** cho một nhóm người dùng mới hay lỗi tracking?
- Bảng chuẩn hóa có dùng phép ép kiểu **an toàn nhưng trả NULL** khi chuyển đổi thất bại không?

Kết luận “khách không còn chọn bộ lọc” từ việc trường filter_type chuyển thành NULL có thể hoàn toàn sai nếu dữ liệu đã chuyển từ properties.filter_type sang context.filter_type.

## 6. Kiểm tra quy trình thu thập: đầy đủ, trùng và đến muộn

Một pipeline có thể nhận event qua client SDK, API backend, message queue và lô ETL. Từng đường đi có **ngữ nghĩa retry**, độ trễ và cách phát hiện mất dữ liệu khác nhau.

### 6.1. Phân biệt ba thời điểm

- **occurred_at:** lúc hành động được ghi nhận tại nguồn.
- **received_at:** lúc collector nhận được sự kiện.
- **processed_at/loaded_at:** lúc bản ghi được nạp vào tầng phân tích.

Ví dụ, một event xảy ra **23:55 ngày 14/10**, thiết bị mất mạng và chỉ gửi vào **08:00 ngày 15/10**. Nếu nhóm theo received_at, event thuộc ngày 15; nếu nhóm theo occurred_at, event thuộc ngày 14. Hai phép tổng hợp đo hai thứ khác nhau.

Thông thường KPI hành vi dùng **ngày xảy ra hành động** sau chuẩn hóa múi giờ và theo quy tắc hợp đồng. Tuy nhiên, phải chốt **độ trễ được chấp nhận** và **ngày chốt dữ liệu**: nếu snapshot chạy lúc nửa đêm mà có event đến sau đó 8 giờ, số liệu có thể thay đổi khi nạp lại.

### 6.2. Retry và trùng dữ liệu

Nhiều hệ thống truyền sự kiện có thể giao **ít nhất một lần (at-least-once)**. Khi client gửi lại hoặc job nạp lại lô, một hành động xuất hiện nhiều lần trong bảng thô. Không nên giả định event tự nhiên là **exactly-once**.

**Quy tắc loại trùng phải phản ánh khóa nghiệp vụ:**

- Với event có **event_id ổn định qua retry**, có thể dedup theo event_id, chọn bản ghi hợp lệ theo quy tắc ngày nhận/phiên bản.
- Nếu cùng hành động được ghi cả ở client và server, event_id có thể **khác nhau**. Cần định danh nghiệp vụ như booking_id + trạng thái/sự kiện, nhưng phải xác định liệu một booking có thể hợp lệ trải qua trạng thái đó nhiều lần không.
- Không dedup chỉ theo **user_id** nếu người dùng có thể tìm kiếm nhiều lần; làm vậy sẽ phá metric tổng số lần tìm kiếm.
- Khi tính tỷ lệ **người có ít nhất một event**, phép đếm duy nhất user_id giúp giảm ảnh hưởng số dòng trùng, nhưng **không sửa được** sự kiện bị mất, sai user_id hoặc nhầm nghĩa hành động.

### 6.3. Backfill: cập nhật lại kỳ cũ

Khi sửa pipeline, có thể phải **backfill** dữ liệu lịch sử. Nếu dashboard dùng snapshot ngày trước khi backfill mà notebook lại đọc bảng sau backfill, hai người có thể báo hai KPI khác nhau dù cùng công thức.

Mỗi báo cáo nên có:

- **Event-time window:** khoảng thời gian hành vi cần phân tích.
- **Data cutoff:** thời điểm muộn nhất được phép nhận/nạp sự kiện cho phiên bản số liệu.
- **Phiên bản chuyển đổi/schema mapping:** cách chuẩn hóa dữ liệu.
- **Dấu vết backfill:** lô nào thay đổi, kỳ nào được tính lại, có cập nhật dashboard không.

Không tự kết luận “KPI tăng” chỉ vì kỳ cũ được nạp thêm dữ liệu thiếu từ trước.

## 7. SQL: phát hiện rename và kiểm tra tỷ lệ theo quần thể

Giả định có hai bảng:

- **analytics.eligible_search_users(period, user_id):** một dòng/người đủ điều kiện trong từng kỳ 7 ngày **pre** hoặc **post**, theo một định nghĩa nhất quán. Một người có thể có mặt ở cả hai kỳ nhưng chỉ được tính một lần trong từng kỳ.
- **raw.search_events(event_name, user_id, occurred_at, received_at, ...):** dữ liệu sự kiện thô đã bảo toàn lịch sử. Event xảy ra trong khoảng đã nêu; received_at ghi thời điểm collector tiếp nhận. Tất cả timestamp đã được chuẩn hóa về UTC và các mốc SQL cũng dùng UTC để minh họa; nếu KPI dùng ngày Việt Nam, cần đổi đúng mốc theo múi giờ nghiệp vụ.

Ví dụ truy vấn **PostgreSQL**:

~~~sql
WITH eligible AS (
    SELECT period, user_id
    FROM analytics.eligible_search_users
    WHERE period IN ('pre', 'post')
    GROUP BY period, user_id
), flags AS (
    SELECT
        u.period,
        u.user_id,
        MAX(
            CASE WHEN e.event_name = 'search_submitted'
                 THEN 1 ELSE 0 END
        ) AS old_flag,
        MAX(
            CASE WHEN e.event_name = 'search_submitted_v2'
                 THEN 1 ELSE 0 END
        ) AS new_flag
    FROM eligible AS u
    LEFT JOIN raw.search_events AS e
      ON e.user_id = u.user_id
     AND e.event_name IN ('search_submitted', 'search_submitted_v2')
     AND e.received_at < TIMESTAMP '2026-10-16 00:00:00'
     AND (
           (u.period = 'pre'
            AND e.occurred_at >= TIMESTAMP '2026-10-01 00:00:00'
            AND e.occurred_at <  TIMESTAMP '2026-10-08 00:00:00')
        OR (u.period = 'post'
            AND e.occurred_at >= TIMESTAMP '2026-10-08 00:00:00'
            AND e.occurred_at <  TIMESTAMP '2026-10-15 00:00:00')
     )
    GROUP BY u.period, u.user_id
)
SELECT
    period,
    COUNT(*) AS eligible_users,
    SUM(old_flag) AS users_old_event,
    SUM(new_flag) AS users_new_event,
    SUM(CASE WHEN old_flag = 1 AND new_flag = 1
             THEN 1 ELSE 0 END) AS users_both,
    SUM(CASE WHEN old_flag = 1 OR new_flag = 1
             THEN 1 ELSE 0 END) AS users_any_search,
    ROUND(
        SUM(CASE WHEN old_flag = 1 OR new_flag = 1
                 THEN 1 ELSE 0 END)::numeric
        / NULLIF(COUNT(*), 0),
        4
    ) AS search_submit_rate
FROM flags
GROUP BY period
ORDER BY CASE period WHEN 'pre' THEN 1 ELSE 2 END;
~~~

**Ý nghĩa kỹ thuật của truy vấn:**

1. Bắt đầu từ **tập đủ điều kiện** và LEFT JOIN event để giữ cả người không phát sinh tìm kiếm trong mẫu số.
2. Gộp về **một dòng/người/kỳ**, không đếm số dòng event làm số người chuyển đổi.
3. Giữ hai cờ cho hai phiên bản event và có cờ **giao** để loại trùng khi tính **hợp**.
4. Khóa khoảng sự kiện bằng **occurred_at**, đồng thời đặt **data cutoff** bằng received_at để các lần chạy so sánh cùng snapshot.
5. Chỉ dùng việc gộp event cũ/mới sau khi hợp đồng tracking đã xác nhận chúng cùng nghĩa.

Với bảng giả lập ở mục 3, truy vấn lý tưởng trả **10.000 người đủ điều kiện**, **6.000 người có tìm kiếm**, tỷ lệ **0,6000** cho mỗi kỳ. Đây là một **mẫu truy vấn**: dữ liệu thực tế còn cần kiểm tra lost events, khả năng spoof timestamp, thiếu user_id và độ trễ không đồng đều.

Không nên để tên bảng **eligible_search_users** gây hiểu nhầm rằng đã có hành vi tìm kiếm. Nó phải biểu diễn **người đủ điều kiện có cơ hội tìm kiếm**, bao gồm cả người **chưa gửi** event, theo định nghĩa nghiệp vụ cụ thể.

## 8. Python và R: đối chiếu chỉ số, phát hiện lỗi trước khi kết luận

### 8.1. Python kiểm tra số đếm giữa hai kỳ

Đoạn mã dưới đây dùng chính dữ liệu tổng hợp giả lập; nó minh họa cách kiểm tra **tính hợp lệ của hợp hai tập** trước khi tạo biểu đồ:

~~~python
periods = {
    "pre":  {"eligible": 10_000, "old": 6000, "new": 0,    "both": 0},
    "post": {"eligible": 10_000, "old": 1000, "new": 5200, "both": 200},
}

for period, values in periods.items():
    n = values["eligible"]
    old = values["old"]
    new = values["new"]
    both = values["both"]

    assert n > 0
    assert 0 <= both <= min(old, new)
    assert 0 <= old <= n and 0 <= new <= n

    any_search = old + new - both
    assert 0 <= any_search <= n

    print(
        f"{period}: old={old/n:.1%}, "
        f"combined={any_search/n:.1%}, "
        f"overlap={both}, users={any_search}"
    )
~~~

Kết quả dự kiến:

~~~text
pre: old=60.0%, combined=60.0%, overlap=0, users=6000
post: old=10.0%, combined=60.0%, overlap=200, users=6000
~~~

Nếu một dòng có số người ở hợp vượt quá mẫu số, số đếm **không thể đồng thời đúng** dưới các định nghĩa đã nêu. Có thể do đếm theo các quần thể khác nhau, giá trị overlap sai hoặc nhận dạng người không nhất quán.

### 8.2. Python kiểm tra dữ liệu thô theo ngày và phiên bản

Giả sử có tệp CSV sự kiện với các cột **event_id**, **event_name**, **user_id**, **occurred_at**, **received_at**, **platform**, **app_version**. Tệp là dữ liệu đã cho phép truy cập để phân tích và không chứa thông tin định danh vượt nhu cầu.

~~~python
import pandas as pd

events = pd.read_csv(
    "events_sample.csv",
    dtype={
        "event_id": "string",
        "event_name": "string",
        "user_id": "string",
        "platform": "string",
        "app_version": "string",
    },
)

for column in ["occurred_at", "received_at"]:
    events[column] = pd.to_datetime(
        events[column], utc=True, errors="coerce"
    )

if events["occurred_at"].isna().any():
    raise ValueError("Có thời điểm xảy ra event không hợp lệ")

# Chỉ kiểm tra duplicate event_id khi hợp đồng cam kết
# một event_id đại diện cho một hành động gốc.
duplicate_ids = events["event_id"].duplicated(keep=False).sum()
missing_users = events["user_id"].isna().mean()

events["event_day_utc"] = events["occurred_at"].dt.date
daily = (
    events.groupby(
        ["event_day_utc", "platform", "app_version", "event_name"],
        dropna=False
    )
    .agg(
        event_rows=("event_name", "size"),
        unique_users=("user_id", "nunique"),
    )
    .reset_index()
)

events["lag_hours"] = (
    events["received_at"] - events["occurred_at"]
).dt.total_seconds() / 3600

print("Số dòng có event_id lặp:", duplicate_ids)
print("Tỷ lệ dòng thiếu user_id:", f"{missing_users:.2%}")
print("Tỷ lệ nhận chậm trên 24h:",
      f"{(events['lag_hours'] > 24).mean():.2%}")
print(daily.tail(20))
~~~

Khi vận hành, nên thêm kiểm tra **event_id rỗng**, **received_at không hợp lệ**, clock skew (received_at nhỏ hơn occurred_at), độ dài thời gian bất thường và biến động số lượng theo từng nhóm có mẫu đủ lớn. Không dùng **số dòng trùng event_id** để kết luận có hai hành động giống nhau nếu hợp đồng event_id vốn không duy nhất.

**Nên phân biệt kiểm tra kỹ thuật với kiểm tra nghiệp vụ**: timestamp parse được chưa chắc nằm trong khoảng có ý nghĩa; event_name hợp lệ chưa chắc biểu diễn cùng hành động với tên cũ.

### 8.3. R kiểm tra tỷ lệ đã chuẩn hóa

Có thể làm cùng phép đối chiếu bằng base R:

~~~r
periods <- data.frame(
  period = c("pre", "post"),
  eligible = c(10000, 10000),
  old = c(6000, 1000),
  new = c(0, 5200),
  both = c(0, 200)
)

stopifnot(all(periods$eligible > 0))
stopifnot(all(periods$both >= 0))
stopifnot(all(periods$both <= pmin(periods$old, periods$new)))

periods$any_search <- (
  periods$old + periods$new - periods$both
)
stopifnot(all(periods$any_search <= periods$eligible))

periods$rate_old <- periods$old / periods$eligible
periods$rate_combined <- periods$any_search / periods$eligible

print(periods[, c("period", "rate_old",
                  "rate_combined", "any_search")])
~~~

R và Python phải cho cùng kết luận về phép tính nếu dùng cùng dữ liệu đầu vào và định nghĩa. Trường hợp khác nhau cần truy lỗi ở **tập lọc, kiểu dữ liệu, khử trùng, cửa sổ thời gian và mapping schema** trước khi giải thích bằng thống kê.

## 9. Thiết kế giám sát để phát hiện thay đổi sớm

Một hệ thống kiểm soát dữ liệu nên kết hợp **các phép kiểm tra cứng** (bất biến, hợp đồng) với **giám sát thống kê** (biến động phân phối).

| Lớp giám sát | Chỉ số ví dụ | Hành động nếu bất thường |
| --- | --- | --- |
| **Sẵn sàng nguồn** | Lô/ngày còn thiếu, số partition chưa nạp, thời gian cập nhật gần nhất | Dừng công bố báo cáo chưa đầy đủ, kiểm tra pipeline |
| **Dòng dữ liệu** | Event rows, event_id duy nhất, nhận chậm >24h, lag phân vị 95 | Kiểm tra retry, queue, collector và backfill |
| **Hợp đồng schema** | Kiểu cột, field bắt buộc, giá trị không hợp lệ, schema_version | Kiểm tra migration, parser và khả năng tương thích |
| **Nhận diện người dùng** | Tỷ lệ thiếu user_id, số ID trên mỗi người theo nguồn được phép | Kiểm tra SDK identity, ẩn danh, đăng nhập, quyền đồng ý |
| **Ngữ nghĩa event** | Tỷ lệ old/new version, sự kiện tương quan server/client | Xác minh nơi phát và thời điểm phát sự kiện |
| **Chất lượng join** | Tỷ lệ event ghép được user/booking/listing | Kiểm tra khóa, loại dữ liệu và độ cập nhật dimension |
| **KPI cuối** | Tử số, mẫu số, tỷ lệ, phân khúc, chênh lệch trước/sau | Phân tích xem lỗi đo lường hay thay đổi hành vi |

### Ngưỡng cảnh báo: cố định hay theo lịch sử?

**Kiểm tra cứng:** tỷ lệ field bắt buộc thiếu không được vượt ngưỡng do hợp đồng định nghĩa; schema_version chưa hỗ trợ phải bị cách ly hoặc báo lỗi; một khóa nghiệp vụ duy nhất không được nhân bản trái hợp đồng.

**Kiểm tra theo lịch sử:** số event/1.000 người đủ điều kiện giảm trên 30% so với mức nền tương ứng trong nhiều ngày, tỷ lệ error hoặc độ trễ tăng nhiều lần. Ngưỡng **30% chỉ là ví dụ**, không phải chuẩn phổ quát; cần hiệu chỉnh theo ngày trong tuần, mùa vụ, lưu lượng và rủi ro phát hiện sai.

Một cảnh báo thống kê chỉ nói rằng dữ liệu **khác thường theo phép kiểm tra**, không tự chứng minh nguồn hay sản phẩm bị lỗi. Cần bước điều tra và người chịu trách nhiệm.

### Kết hợp release calendar và dashboard annotations

Ghi rõ trên dashboard:

- Thời điểm deploy ứng dụng/backend/SDK, phiên bản, phần trăm rollout.
- Event hoặc field nào bị đổi và từ ngày nào mapping có hiệu lực.
- Kỳ dữ liệu nào được backfill hoặc chuyển ngày chốt.
- Có đứt chuỗi so sánh hay chưa; ai đã xác minh sự tương đương.

Khi đồ thị thay đổi ngay sau một release, annotation giúp khoanh vùng kiểm tra nhanh hơn và tránh đưa ra khuyến nghị kinh doanh dựa vào lỗi dữ liệu.

## 10. Quy trình phản ứng khi phát hiện điểm gãy dữ liệu

Một quy trình thực tế có thể triển khai theo thứ tự:

1. **Xác nhận phạm vi:** chỉ số nào lệch, từ khi nào, nhóm thiết bị/phiên bản/khu vực nào; có ảnh hưởng quyết định đang chờ không?
2. **Kiểm tra nguồn thô:** so sánh số dòng, tên event, schema_version, null, khóa, timestamps và độ trễ trước/sau.
3. **Đối chiếu lịch thay đổi:** tìm release ứng dụng, SDK, API, schema, cấu hình collector, lịch ETL và những đợt backfill.
4. **Xác minh semantics cùng chủ sở hữu tracking:** cả điều kiện phát event, số lần phát, đơn vị và người dùng được bao phủ.
5. **Tái tạo KPI ở cấp đúng:** đối chiếu tử số/mẫu số và định danh duy nhất; tạo mapping phiên bản có thời điểm hiệu lực.
6. **Đánh giá mức độ ảnh hưởng:** xác định từ ngày nào dữ liệu thiếu/sai, báo cáo/đợt thử nghiệm/mô hình nào bị tác động.
7. **Sửa có kiểm soát:** cập nhật data contract và transformation, có kiểm tra hồi quy, backfill nếu có đủ nguồn; giữ raw data và ghi lại phiên bản.
8. **Thông báo cho người ra quyết định trong báo cáo:** ghi rõ kỳ dữ liệu nào chưa đáng tin, số nào được tính lại, giới hạn còn lại và quyết định có thể tạm hoãn hoặc cần bằng chứng bổ sung.
9. **Theo dõi sau sửa:** so sánh chỉ số kỹ thuật và KPI trong vài chu kỳ cập nhật để xác nhận không còn điểm gãy ngoài dự kiến.

**Không xóa hoặc ghi đè raw events để làm đường biểu đồ “trông bình thường”.** Thay vào đó, nên lưu dữ liệu gốc bất biến trong giới hạn quản trị dữ liệu, xây bảng chuẩn hóa có phiên bản và giữ dấu vết biến đổi để tái lập kết quả.

### Mẫu nhật ký thay đổi

| Trường | Ví dụ điền |
| --- | --- |
| Thời điểm | 08/10/2026, thời điểm rollout đã xác minh |
| Thành phần | Mobile tracking SDK, event tìm kiếm |
| Trước → sau | search_submitted → search_submitted_v2 |
| Ảnh hưởng dự kiến | Truy vấn chỉ lọc tên cũ sẽ thiếu hành vi ở phiên bản mới |
| Đối tượng liên quan | KPI tìm kiếm, funnel, dashboard sản phẩm, mô hình đặc trưng theo tần suất tìm |
| Kế hoạch chuyển tiếp | Hai event tồn tại cùng lúc khi rollout, mapping có effective date |
| Bằng chứng tương đương | Test event tại điểm gửi tìm kiếm, đối chiếu server request và cohort |
| Theo dõi | Độ phủ theo version, tỷ lệ thiếu user_id, số người có ít nhất một event |
| Chủ sở hữu và trạng thái | Đội tracking xác minh, người phụ trách data pipeline cập nhật mapping |
| Phiên bản báo cáo | Dashboard từ ngày ..., kết quả đã backfill đến data cutoff ... |

Trường cuối chỉ được điền bằng **thời điểm và phiên bản thực tế đã xác minh**. Trong sản xuất không được coi nội dung minh họa là thông tin deploy thật.

## 11. Tác động đối với kiểm định, phân khúc và dự báo

### 11.1. Thử nghiệm A/B và kiểm định giả thuyết

Nếu biến kết quả là **người dùng hoàn tất tìm kiếm trong 7 ngày**, nhưng nhóm B được phân phiên bản ứng dụng mới và nhóm A vẫn dùng tracking cũ, một báo cáo chỉ dựa trên event cũ có thể đánh giá nhóm B kém hơn **do cách đo khác nhau**, không do giao diện.

Trước khi tính chênh lệch và khoảng tin cậy:

- Xác định **estimand** và đơn vị ngẫu nhiên (người dùng, session hay cửa hàng).
- Kiểm tra **tracking coverage** và tỷ lệ thiếu event **theo nhóm thử nghiệm**.
- Giữ người dùng được phân nhóm ban đầu trong mẫu số nếu phân tích ITT, không lọc chỉ người phát ra event.
- Xác nhận hai biến thể có cùng định nghĩa kết quả, cùng cửa sổ theo dõi và data cutoff.
- Nếu dữ liệu kết quả bị thiếu khác nhau giữa nhóm A/B, ghi giới hạn và cân nhắc kiểm tra độ nhạy; không “vá” bằng cách tự đổi người thiếu event thành người không chuyển đổi nếu thiếu log chưa được loại trừ.

Ngay cả một p-value rất nhỏ cũng không khắc phục được **sai lệch đo lường có hệ thống**.

### 11.2. Phân khúc người dùng

Phân khúc theo “người tìm kiếm thường xuyên” có thể chia sai khách sử dụng phiên bản mới nếu chỉ đếm search_submitted. Tương tự, thay đổi định danh user_id hoặc quy tắc gộp session có thể làm tần suất trên mỗi người thay đổi giả tạo.

Khi dựng đặc trưng để phân khúc, nên giữ:

- Phiên bản mapping sự kiện và khoảng hiệu lực.
- Mức độ quan sát được trên từng nhóm thiết bị/phiên bản.
- Quy tắc khử trùng nhất quán.
- Tỷ lệ thiếu dữ liệu để loại bỏ hoặc đánh dấu các phân khúc không đủ độ tin cậy.

Không dùng phân khúc bị thay đổi bởi tracking làm cơ sở kết luận rằng hành vi khách đã đổi.

### 11.3. Dự báo chuỗi thời gian

Một điểm gãy vì đổi schema hoặc pipeline có thể khiến mô hình dự báo “học” một xu hướng giả. Ví dụ, chuỗi tìm kiếm đột ngột giảm 50 điểm phần trăm sau 08/10 không đại diện cho nhu cầu nếu một phần sự kiện được chuyển tên.

Hướng xử lý có thể là chuẩn hóa chuỗi bằng mapping được xác minh, bổ sung cờ về **giai đoạn đổi tracking**, hoặc **loại khoảng dữ liệu không đủ chất lượng** và ghi rõ giới hạn. Sau đó kiểm tra trên các giai đoạn thời gian nằm sau tập huấn luyện, so với mô hình cơ sở. Không tự nội suy số sự kiện bị mất rồi coi là dữ liệu quan sát thật khi chưa có cơ sở.

### 11.4. Khi nào kết luận “có thay đổi kinh doanh”?

Chỉ cân nhắc kết luận sau khi:

1. Quần thể, tử số và mẫu số của KPI được giữ nhất quán.
2. Chất lượng tracking/schema/thu thập đạt yêu cầu hoặc ảnh hưởng còn lại được định lượng.
3. Có nguồn đối chiếu độc lập khi khả thi, ví dụ server request, booking hoàn tất.
4. Các khác biệt theo thời gian, mùa vụ, kênh, phiên bản ứng dụng hoặc chiến dịch đã được xem xét.
5. Mức độ bất định và giới hạn suy luận được trình bày đầy đủ.

Một **thay đổi đồng thời với release** là manh mối đáng điều tra, **không phải chứng minh quan hệ nhân quả**.

## 12. Bài tập thực hành

### Đề bài

**Bài 1 — Nhận diện loại thay đổi.** Hãy phân loại và nêu rủi ro phân tích trong ba trường hợp: (a) sự kiện checkout_completed đổi thành order_paid sau khi backend xác nhận thanh toán; (b) trường amount từ VND chuyển sang đơn vị nhỏ hơn 100 lần; (c) pipeline đổi từ nạp theo giờ sang streaming và có cơ chế retry.

**Bài 2 — Tính tỷ lệ đúng.** Trong kỳ post có 10.000 người đủ điều kiện, 1.000 người có event cũ, 5.200 người có event mới và 200 người xuất hiện ở cả hai. Tính tỷ lệ theo tên cũ, tỷ lệ nếu cộng thiếu loại trùng và tỷ lệ hợp. Điều kiện gì phải được xác minh trước khi gộp hai tên event?

**Bài 3 — Timestamp và độ trễ.** Một event xảy ra lúc 23:55 ngày 14/10 UTC, đến collector lúc 08:00 ngày 15/10 UTC. Nếu báo cáo theo **ngày xảy ra sự kiện UTC**, event thuộc ngày nào? Nếu theo **ngày Việt Nam**, event thuộc ngày nào? Vì sao hai cách đếm có thể khác?

**Bài 4 — Trùng event.** Sau khi chuyển từ client sang server, một booking có hai dòng hoàn tất: một từ client với event_id A và một từ server với event_id B. Tại sao chỉ dedup theo event_id có thể vẫn sai? Nêu những điều cần hỏi trước khi chọn khóa nghiệp vụ.

**Bài 5 — Quyết định phân tích.** Sau một đợt triển khai SDK, tỷ lệ người hoàn tất thanh toán trên dashboard giảm, nhưng số đơn hàng server xác nhận gần như giữ nguyên. Viết kế hoạch điều tra ngắn gồm nguồn dữ liệu, các nhóm cần so sánh, chỉ số chất lượng và cách trình bày kết quả với người ra quyết định.

### Gợi ý tự đối chiếu

1. **Bài 1:** (a) cả tracking và **ngữ nghĩa**: checkout hoàn tất giao diện có thể khác thanh toán thực sự thành công, không tự gộp; (b) schema/đơn vị: tổng tiền có thể lệch 100 lần; (c) thu thập: độ trễ tốt hơn nhưng có nguy cơ nhân bản event do retry.
2. **Bài 2:** Tỷ lệ chỉ tên cũ \(1.000/10.000=10\%\); cộng thiếu loại trùng \(6.200/10.000=62\%\); hợp \((1.000+5.200-200)/10.000=60\%\). Phải xác minh hai event có cùng điều kiện phát, đơn vị người dùng, cửa sổ và nghĩa nghiệp vụ; event cũ/mới có thể được ghi đồng thời ở một người.
3. **Bài 3:** Ngày UTC là **14/10**. Việt Nam UTC+7 nên event xảy ra lúc **06:55 ngày 15/10** theo giờ Việt Nam và thuộc ngày **15/10**. received_at còn phản ánh thời điểm collector nhận, không phải hành vi; phải thống nhất thời gian nghiệp vụ và data cutoff.
4. **Bài 4:** Hai event_id khác nhau có thể biểu diễn **cùng một lần hoàn tất**. Cần biết một booking có thể hoàn tất nhiều lần hay không, trạng thái server có là nguồn chuẩn không, thời điểm ghi, retry, hoàn tiền/đảo trạng thái và khả năng ghép client–server theo booking_id hay correlation_id. Không dedup máy móc theo user_id.
5. **Bài 5:** Kiểm tra release/version/platform/nhóm thử nghiệm, event cũ–mới, tình trạng schema và payload, missing user_id, duplicate IDs, lag, data cutoff, số đơn hàng có đối chiếu được server. So sánh KPI theo tử số/mẫu số và các nhóm; báo cáo điểm gãy nghi do đo lường, kỳ dữ liệu chưa đáng tin, trạng thái sửa và giới hạn kết luận, không tuyên bố tỷ lệ thanh toán thực sự giảm trước khi xác minh.

## Kết luận

Thay đổi **tracking**, **schema** hoặc **quy trình thu thập** có thể tạo ra điểm gãy trong dữ liệu giống hệt một biến động kinh doanh. Cách xử lý có căn cứ là theo dõi nguồn gốc dữ liệu, định nghĩa nhất quán đơn vị và KPI, kiểm tra event cũ/mới theo quần thể, thời gian, phiên bản và đối chiếu nguồn độc lập khi có thể.

Trong **DATA_ANALYTICS**, những kiểm tra này giúp tránh dùng dữ liệu không tương thích để khám phá, kiểm định, phân tích thử nghiệm, phân khúc hay dự báo. Chỉ khi chất lượng và ý nghĩa của phép đo được xác minh, khuyến nghị kinh doanh mới có cơ sở đáng tin.
